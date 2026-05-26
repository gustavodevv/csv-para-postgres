import os
import psycopg
from dotenv import load_dotenv

load_dotenv()

conninfo = (
    f"host={os.getenv('PGHOST')} "
    f"port={os.getenv('PGPORT', '5432')} "
    f"dbname={os.getenv('PGDATABASE')} "
    f"user={os.getenv('PGUSER')} "
    f"password={os.getenv('PGPASSWORD')} "
    f"sslmode={os.getenv('PGSSLMODE', 'require')} "
    f"connect_timeout=30"
)

print("Testando conexão com:")
print(f"Host: {os.getenv('PGHOST')}")
print(f"Porta: {os.getenv('PGPORT')}")
print(f"Banco: {os.getenv('PGDATABASE')}")
print(f"Usuário: {os.getenv('PGUSER')}")
print(f"SSL mode: {os.getenv('PGSSLMODE', 'require')}")

try:
    with psycopg.connect(conninfo) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT current_database(), current_user, version();")
            result = cur.fetchone()

            print("\nConexão OK!")
            print(f"Banco conectado: {result[0]}")
            print(f"Usuário conectado: {result[1]}")
            print(f"Versão PostgreSQL: {result[2]}")

except Exception as e:
    print("\nErro ao conectar:")
    print(e)