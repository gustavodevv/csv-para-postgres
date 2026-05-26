# Importador de CSVs para PostgreSQL

Aplicação em Python para importar automaticamente todos os arquivos `.csv` de uma pasta para um banco PostgreSQL.

Cada arquivo CSV vira uma tabela no PostgreSQL. Por exemplo:

```text
dados/clientes.csv  ->  public.clientes
dados/vendas.csv    ->  public.vendas
```

O script cria as colunas como `TEXT` para evitar erros comuns com datas, números com vírgula, valores vazios e formatos diferentes entre arquivos.

## O que o projeto faz

- Lê os arquivos `.csv` dentro da pasta `dados/`.
- Detecta automaticamente encoding comum, como `utf-8`, `latin1` e `cp1252`.
- Detecta separadores comuns, como vírgula, ponto e vírgula, pipe e tab.
- Normaliza nomes de tabelas e colunas para um formato seguro no PostgreSQL.
- Cria o schema configurado, caso ele ainda não exista.
- Cria uma tabela para cada CSV.
- Importa os dados usando `COPY`, que é mais rápido para arquivos grandes.

## Estrutura do projeto

```text
importar_csv_postgres/
├── dados/
│   ├── .gitkeep
│   └── README.md
├── .env.example
├── .gitignore
├── importar_csvs.py
├── requirements.txt
├── testar_conexao.py
└── README.md
```

## Pré-requisitos

Antes de usar, você precisa ter instalado:

- Python 3.10 ou superior
- PostgreSQL acessível pela rede ou localmente
- Git, caso vá publicar no GitHub

## Como usar

### 1. Clone ou baixe o projeto

```bash
git clone <url-do-seu-repositorio>
cd importar_csv_postgres
```

Caso ainda não tenha publicado no GitHub, apenas abra esta pasta no VS Code ou no terminal.

### 2. Crie o ambiente virtual

Windows:

```bash
python -m venv .venv
.venv\Scripts\activate
```

Linux/macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Instale as dependências

```bash
pip install -r requirements.txt
```

### 4. Configure o arquivo `.env`

Copie o arquivo de exemplo:

Windows:

```bash
copy .env.example .env
```

Linux/macOS:

```bash
cp .env.example .env
```

Depois edite o `.env` com os dados reais do seu PostgreSQL:

```env
PGHOST=localhost
PGPORT=5432
PGDATABASE=nome_do_banco
PGUSER=usuario_do_banco
PGPASSWORD=sua_senha
PGSCHEMA=public
PGSSLMODE=require
```

Descrição das variáveis:

| Variável | Descrição |
|---|---|
| `PGHOST` | Endereço do servidor PostgreSQL |
| `PGPORT` | Porta do PostgreSQL, normalmente `5432` |
| `PGDATABASE` | Nome do banco de dados |
| `PGUSER` | Usuário do banco |
| `PGPASSWORD` | Senha do usuário |
| `PGSCHEMA` | Schema onde as tabelas serão criadas |
| `PGSSLMODE` | Modo SSL: geralmente `require` ou `disable` |

> O arquivo `.env` está no `.gitignore`, então ele não deve ser enviado ao GitHub.

### 5. Coloque os CSVs na pasta `dados/`

Exemplo:

```text
dados/clientes.csv
dados/vendas.csv
dados/produtos.csv
```

A pasta `dados/` foi mantida vazia no repositório para evitar envio de dados sensíveis ao GitHub.

### 6. Teste a conexão com o banco

```bash
python testar_conexao.py
```

Se estiver tudo certo, será exibida uma mensagem de conexão bem-sucedida.

### 7. Rode a importação

```bash
python importar_csvs.py
```

Ao final, confira as tabelas no PostgreSQL pelo DBeaver, pgAdmin ou outro cliente de banco.

## Comportamento quando a tabela já existe

No arquivo `importar_csvs.py`, existe esta configuração:

```python
IF_TABLE_EXISTS = "replace"
```

Opções disponíveis:

| Opção | Comportamento |
|---|---|
| `replace` | Apaga a tabela existente e recria do zero |
| `append` | Mantém a tabela e adiciona os dados no final |
| `fail` | Interrompe a execução se a tabela já existir |

Por padrão, o projeto está configurado como `replace`.

## Regras de nome das tabelas e colunas

O script normaliza nomes para evitar erros no PostgreSQL:

```text
"Preço R$"       -> preco_r
"Data Cadastro" -> data_cadastro
"123 Cliente"   -> t_123_cliente
```

Se existirem colunas repetidas, ele renomeia automaticamente:

```text
id, id -> id, id_2
```

## Segurança

Nunca envie para o GitHub:

- Arquivo `.env` real
- CSVs com dados sensíveis
- Pasta `.venv`
- Senhas, usuários ou hosts privados dentro do código

Este pacote já foi preparado com:

- `.env.example` no lugar do `.env`
- `.gitignore` protegendo `.env`, `.venv` e CSVs da pasta `dados/`
- Pasta `dados/` limpa

## Observações

- Todas as colunas são criadas como `TEXT` por segurança e compatibilidade.
- Depois da importação, você pode criar views ou tabelas tratadas com os tipos corretos.
- O desempenho depende do tamanho dos CSVs, da rede e do servidor PostgreSQL.
