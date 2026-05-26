import csv
import os
import re
import unicodedata
from pathlib import Path

import psycopg
from psycopg import sql
from dotenv import load_dotenv


# =========================
# CONFIGURAÇÕES PRINCIPAIS
# =========================

CSV_FOLDER = Path("dados")

# Opções:
# "replace" = apaga e recria a tabela se ela já existir
# "append"  = mantém a tabela e adiciona os dados
# "fail"    = dá erro se a tabela já existir
IF_TABLE_EXISTS = "replace"

# Tamanho do bloco lido durante COPY
READ_CHUNK_SIZE = 1024 * 1024  # 1 MB

# Encodings que o script vai tentar
ENCODINGS_TO_TRY = ["utf-8-sig", "utf-8", "latin1", "cp1252"]

# Separadores comuns
DELIMITERS_TO_TRY = [",", ";", "|", "\t"]


# =========================
# FUNÇÕES AUXILIARES
# =========================

def normalize_identifier(value: str, fallback: str) -> str:
    """
    Converte nomes de arquivos/colunas para nomes seguros no PostgreSQL.
    Ex:
    'Data Cadastro' -> 'data_cadastro'
    'Preço R$' -> 'preco_r'
    """
    if value is None:
        value = ""

    value = str(value).strip()

    # Remove acentos
    value = unicodedata.normalize("NFKD", value)
    value = "".join(ch for ch in value if not unicodedata.combining(ch))

    # Minúsculas
    value = value.lower()

    # Troca caracteres inválidos por _
    value = re.sub(r"[^a-z0-9_]+", "_", value)

    # Remove underscores duplicados
    value = re.sub(r"_+", "_", value).strip("_")

    if not value:
        value = fallback

    # Evita identificador começando com número
    if value[0].isdigit():
        value = f"t_{value}"

    return value


def make_unique_column_names(columns: list[str]) -> list[str]:
    """
    Garante que não existam colunas repetidas.
    Ex:
    ['id', 'id'] -> ['id', 'id_2']
    """
    seen = {}
    result = []

    for i, col in enumerate(columns, start=1):
        base = normalize_identifier(col, fallback=f"coluna_{i}")

        if base not in seen:
            seen[base] = 1
            result.append(base)
        else:
            seen[base] += 1
            result.append(f"{base}_{seen[base]}")

    return result


def detect_encoding(file_path: Path) -> str:
    """
    Tenta abrir o arquivo com encodings comuns.
    """
    for encoding in ENCODINGS_TO_TRY:
        try:
            with open(file_path, "r", encoding=encoding, newline="") as f:
                f.read(1024 * 256)
            return encoding
        except UnicodeDecodeError:
            continue

    raise ValueError(f"Não foi possível detectar o encoding de {file_path}")


def read_sample(file_path: Path, encoding: str, size: int = 1024 * 256) -> str:
    with open(file_path, "r", encoding=encoding, newline="") as f:
        return f.read(size)


def detect_dialect(sample: str) -> csv.Dialect:
    """
    Detecta delimitador e quotechar do CSV.
    """
    sniffer = csv.Sniffer()

    try:
        dialect = sniffer.sniff(sample, delimiters=DELIMITERS_TO_TRY)
    except csv.Error:
        class DefaultDialect(csv.Dialect):
            delimiter = ","
            quotechar = '"'
            escapechar = None
            doublequote = True
            skipinitialspace = False
            lineterminator = "\n"
            quoting = csv.QUOTE_MINIMAL

        dialect = DefaultDialect

    return dialect


def read_header(file_path: Path, encoding: str, dialect: csv.Dialect) -> list[str]:
    """
    Lê o cabeçalho do CSV.
    """
    with open(file_path, "r", encoding=encoding, newline="") as f:
        reader = csv.reader(f, dialect)
        try:
            header = next(reader)
        except StopIteration:
            raise ValueError(f"O arquivo {file_path} está vazio.")

    if not header:
        raise ValueError(f"O arquivo {file_path} não possui cabeçalho.")

    return header


def get_connection_info() -> str:
    load_dotenv()

    host = os.getenv("PGHOST", "localhost")
    port = os.getenv("PGPORT", "5432")
    dbname = os.getenv("PGDATABASE")
    user = os.getenv("PGUSER")
    password = os.getenv("PGPASSWORD")
    sslmode = os.getenv("PGSSLMODE", "require")

    if not dbname or not user or not password:
        raise ValueError(
            "Verifique o arquivo .env. "
            "PGDATABASE, PGUSER e PGPASSWORD são obrigatórios."
        )

    return (
        f"host={host} "
        f"port={port} "
        f"dbname={dbname} "
        f"user={user} "
        f"password={password} "
        f"sslmode={sslmode} "
        f"connect_timeout=30"
    )


def get_schema_name() -> str:
    load_dotenv()
    return os.getenv("PGSCHEMA", "public")


def create_schema_if_not_exists(conn, schema_name: str):
    with conn.cursor() as cur:
        cur.execute(
            sql.SQL("CREATE SCHEMA IF NOT EXISTS {}")
            .format(sql.Identifier(schema_name))
        )


def table_exists(conn, schema_name: str, table_name: str) -> bool:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT EXISTS (
                SELECT 1
                FROM information_schema.tables
                WHERE table_schema = %s
                  AND table_name = %s
            )
            """,
            (schema_name, table_name)
        )
        return cur.fetchone()[0]


def drop_table(conn, schema_name: str, table_name: str):
    with conn.cursor() as cur:
        cur.execute(
            sql.SQL("DROP TABLE IF EXISTS {}.{}")
            .format(
                sql.Identifier(schema_name),
                sql.Identifier(table_name)
            )
        )


def create_table_text_columns(
    conn,
    schema_name: str,
    table_name: str,
    columns: list[str]
):
    """
    Cria tabela com todas as colunas como TEXT.
    """
    column_defs = [
        sql.SQL("{} TEXT").format(sql.Identifier(col))
        for col in columns
    ]

    query = sql.SQL("CREATE TABLE {}.{} ({})").format(
        sql.Identifier(schema_name),
        sql.Identifier(table_name),
        sql.SQL(", ").join(column_defs)
    )

    with conn.cursor() as cur:
        cur.execute(query)


def prepare_table(
    conn,
    schema_name: str,
    table_name: str,
    columns: list[str]
):
    exists = table_exists(conn, schema_name, table_name)

    if IF_TABLE_EXISTS == "replace":
        drop_table(conn, schema_name, table_name)
        create_table_text_columns(conn, schema_name, table_name, columns)
        return

    if IF_TABLE_EXISTS == "append":
        if not exists:
            create_table_text_columns(conn, schema_name, table_name, columns)
        return

    if IF_TABLE_EXISTS == "fail":
        if exists:
            raise ValueError(
                f"A tabela {schema_name}.{table_name} já existe. "
                f"Altere IF_TABLE_EXISTS para 'replace' ou 'append'."
            )
        create_table_text_columns(conn, schema_name, table_name, columns)
        return

    raise ValueError(
        "IF_TABLE_EXISTS inválido. Use 'replace', 'append' ou 'fail'."
    )


def copy_csv_to_table(
    conn,
    file_path: Path,
    schema_name: str,
    table_name: str,
    columns: list[str],
    encoding: str,
    dialect: csv.Dialect
):
    delimiter = dialect.delimiter
    quotechar = dialect.quotechar or '"'

    copy_sql = sql.SQL("""
        COPY {}.{} ({})
        FROM STDIN
        WITH (
            FORMAT CSV,
            HEADER TRUE,
            DELIMITER {},
            QUOTE {},
            ESCAPE {}
        )
    """).format(
        sql.Identifier(schema_name),
        sql.Identifier(table_name),
        sql.SQL(", ").join(sql.Identifier(col) for col in columns),
        sql.Literal(delimiter),
        sql.Literal(quotechar),
        sql.Literal(quotechar)
    )

    with conn.cursor() as cur:
        with cur.copy(copy_sql) as copy:
            with open(file_path, "r", encoding=encoding, newline="") as f:
                while True:
                    data = f.read(READ_CHUNK_SIZE)
                    if not data:
                        break
                    copy.write(data)


def import_one_csv(conn, file_path: Path, schema_name: str):
    table_name = normalize_identifier(file_path.stem, fallback="tabela_csv")

    print("=" * 80)
    print(f"Arquivo: {file_path}")
    print(f"Tabela destino: {schema_name}.{table_name}")

    encoding = detect_encoding(file_path)
    sample = read_sample(file_path, encoding)
    dialect = detect_dialect(sample)
    original_header = read_header(file_path, encoding, dialect)
    columns = make_unique_column_names(original_header)

    print(f"Encoding detectado: {encoding}")
    print(f"Delimitador detectado: {repr(dialect.delimiter)}")
    print(f"Quantidade de colunas: {len(columns)}")

    prepare_table(conn, schema_name, table_name, columns)
    copy_csv_to_table(
        conn=conn,
        file_path=file_path,
        schema_name=schema_name,
        table_name=table_name,
        columns=columns,
        encoding=encoding,
        dialect=dialect
    )

    with conn.cursor() as cur:
        cur.execute(
            sql.SQL("SELECT COUNT(*) FROM {}.{}")
            .format(
                sql.Identifier(schema_name),
                sql.Identifier(table_name)
            )
        )
        total_rows = cur.fetchone()[0]

    print(f"Importado com sucesso. Total de linhas na tabela: {total_rows}")


def main():
    if not CSV_FOLDER.exists():
        raise FileNotFoundError(
            f"A pasta {CSV_FOLDER} não existe. "
            f"Crie a pasta e coloque seus CSVs dentro dela."
        )

    csv_files = sorted(CSV_FOLDER.glob("*.csv"))

    if not csv_files:
        print(f"Nenhum arquivo .csv encontrado na pasta {CSV_FOLDER}.")
        print("Coloque seus arquivos CSV dentro da pasta dados/ e rode novamente.")
        return

    conninfo = get_connection_info()
    schema_name = get_schema_name()

    print(f"CSV folder: {CSV_FOLDER.resolve()}")
    print(f"Schema destino: {schema_name}")
    print(f"Modo se tabela existir: {IF_TABLE_EXISTS}")
    print(f"Arquivos encontrados: {len(csv_files)}")

    with psycopg.connect(conninfo) as conn:
        create_schema_if_not_exists(conn, schema_name)

        for file_path in csv_files:
            try:
                import_one_csv(conn, file_path, schema_name)
                conn.commit()
            except Exception as e:
                conn.rollback()
                print("=" * 80)
                print(f"ERRO ao importar {file_path}")
                print(str(e))
                print("A importação deste arquivo foi desfeita.")
                print("O script continuará para o próximo CSV.")

    print("=" * 80)
    print("Processo finalizado.")


if __name__ == "__main__":
    main()
