# Distinguishing SQL Statements from Client-Specific Commands

When starting to practice SQL, you may encounter commands that look very different:

```sql
SELECT * FROM khach_hang;
```

```text
\dt
.tables
GO
```

All of them can appear during a database session, yet **they are not processed by the same component**. `SELECT` is an SQL statement sent to the database management system. `\dt` is a command specific to the `psql` CLI program; `.tables` belongs to `sqlite3`; and `GO` is typically interpreted by SQL Server tools as a *batch* terminator. Passing a client-specific command into a JDBC driver or another tool usually causes a syntax error.

This lesson helps you distinguish **SQL**, **DBMS-specific SQL extensions (SQL dialect)**, **client control commands (client command/meta-command)**, and **operating system commands (shell command)**. You will know which commands go to the database server, which are handled where you are typing, and how to adapt when switching practice environments.

## 1. Four Layers Commonly Confused in an SQL Practice Environment

A working session can involve the following layers:

```mermaid
flowchart TD
    A["Terminal / Operating System"] -->|"Runs: psql, mysql, sqlite3..."| B["Client tool: psql, mysql CLI, sqlite3, GUI..."]
    B -->|"Sends SQL over connection/driver"| C["DBMS: PostgreSQL, MySQL, SQLite, SQL Server..."]
    C --> D[("Database: tables, data, indexes...")]
    B -->|"Handles tool-specific commands"| E["Display, file reading, switching connections, result formatting..."]
```

The typical flow is: open a client program from the terminal, the client connects to the DBMS, and then it receives SQL statements and forwards them to the DBMS for processing. Yet **distinct control commands** exist at each layer too.

| Command type | Who understands and executes it? | Example | Purpose |
| --- | --- | --- | --- |
| **SQL** | DBMS/SQL engine | `SELECT id FROM khach_hang;`, `CREATE TABLE ...` | Queries and manages objects and data inside the database. |
| **SQL dialect** | Specific DBMS | MySQL `SHOW TABLES;`; SQLite `PRAGMA table_info(khach_hang);` | SQL extensions or variants supported by a specific DBMS. |
| **Client command / meta-command** | The active client program | `psql`: `\dt`; `sqlite3`: `.tables` | Controls the client session, exports results, inspects info, loads files, or generates helper queries. |
| **Batch separator / script directive** | A tool's script runner | `GO` in `sqlcmd`/SSMS; `:r setup.sql` in SQLCMD mode | Controls how a tool splits or loads SQL statements. |
| **Shell command** | Terminal/operating system | `psql -U learner -d practice`, `sqlite3 practice.db` | Launches tools, passes connection flags, and manipulates files/processes. |

> **Key principle:** Classify a command by **where it is parsed and executed**, not solely by how it looks. A command starting with English words is not necessarily SQL; a command with dots, slashes, or uppercase letters is not necessarily understood by the DBMS.

### 1.1. SQL Is the Language for Sending Requests to the DBMS

With SQL, you describe requests on data or data structures. For example:

```sql
CREATE TABLE khach_hang (
    id INTEGER PRIMARY KEY,
    ho_ten VARCHAR(100) NOT NULL
);

INSERT INTO khach_hang (id, ho_ten)
VALUES (1, 'An'), (2, 'Bình');

SELECT id, ho_ten
FROM khach_hang
WHERE id = 1;

UPDATE khach_hang
SET ho_ten = 'An Nguyễn'
WHERE id = 1;

DELETE FROM khach_hang
WHERE id = 2;
```

These statements are processed according to the syntax and rules of the **database management system**, whether you send them from a terminal, a graphical interface, or a Java program. The same statement can be sent through many tools, as long as the target DBMS and context support that syntax.

Common command groups include `SELECT` for querying, `INSERT`/`UPDATE`/`DELETE` for data manipulation, and `CREATE`/`ALTER`/`DROP` for structural changes.

### 1.2. An SQL Dialect Is Still SQL, but Supported Only by Certain DBMSs

DBMSs do not share one completely identical syntax set. Each DBMS has extensions or differences known as an **SQL dialect**.

For example, in **MySQL**, the following command is processed by the MySQL server:

```sql
SHOW TABLES;
```

However, PostgreSQL does not use `SHOW TABLES` syntax to list tables. This is **MySQL-specific SQL**, **not a command specific to the `mysql` CLI program**. Even if sent from a Java application connected to MySQL instead of the `mysql` program, this syntax can still be processed by the MySQL server.

Some other examples:

| Syntax | Belongs to | Notes |
| --- | --- | --- |
| `SELECT ... FROM ... WHERE ...` | Standard/common SQL | Basic syntax supported across many DBMSs. |
| `SHOW TABLES;` | MySQL/MariaDB SQL dialect | Not a `mysql` CLI meta-command. |
| `DESCRIBE khach_hang;` | Server-side command supported by MySQL | Do not assume every DBMS supports writing it this way. |
| `PRAGMA table_info('khach_hang');` | SQLite syntax | Parsed by the SQLite engine, unlike `sqlite3` CLI dot-commands. |
| `SELECT current_database();` | SQL with a PostgreSQL-specific function | A `SELECT` statement calling a built-in PostgreSQL function. |
| `USE practice;` | Server-side statement in MySQL/SQL Server | Not how PostgreSQL `psql` switches databases. |

Even the same word can mean different things across environments. For example, `DESCRIBE khach_hang;` is a command supported by the **MySQL server**, whereas `DESC khach_hang` in Oracle's SQL*Plus is a **client tool command**. Therefore, always read documentation for the exact **DBMS and tool** you are using.

### 1.3. Meta-Commands Are Client Tool Commands

Command-line tools often provide shorthand commands for utility tasks: listing tables, switching connections, adjusting display formatting, enabling query timing, or running SQL files.

Examples:

- `\dt`: asks the **psql** program to list tables (per `psql`'s current context and filters).
- `.tables`: asks the **sqlite3** program to list tables.
- `\G`: statement terminator that tells the **mysql CLI** to print results vertically.
- `\timing on`: enables displaying execution time in **psql**.

A meta-command may cause the client program to **generate one or more SQL queries behind the scenes**. That does not make the meta-command valid SQL syntax. What matters is who interprets the line **first**: `psql` or the PostgreSQL server.

### 1.4. Shell Commands Launch Tools or Work with the Operating System

For example, when in a terminal:

```bash
psql -h localhost -U learner -d practice
```

This is a **shell** command used to start the `psql` program and specify connection parameters. It is not an SQL query. Only after `psql` opens successfully do you type SQL or `psql` meta-commands at its prompt.

Distinguish the two command input environments:

```text
Terminal (PowerShell/Bash):
    psql -U learner -d practice

Inside psql after connecting:
    SELECT current_database();
    \dt
```

A command that works in one environment may produce "command not found" or "syntax error" in the other.

## 2. Concrete Example with PostgreSQL and psql

**PostgreSQL** is the database management system; **psql** is the command-line tool commonly used to connect to and work with PostgreSQL. Their names are related, but **they are not the same component**.

### 2.1. Starting psql from the Terminal

Assuming PostgreSQL is running and you have an appropriate account and test database:

```bash
psql -h localhost -U learner -d practice
```

This line must be typed in the **operating system terminal**, not in an SQL query pane. After connecting, the `psql` prompt usually displays the database name and accepts input.

### 2.2. SQL Queries Sent to PostgreSQL

```sql
SELECT current_database();

SELECT
    table_schema,
    table_name
FROM information_schema.tables
WHERE table_schema = 'public'
  AND table_type = 'BASE TABLE'
ORDER BY table_name;
```

Both statements are sent to the **PostgreSQL server**. The first uses a PostgreSQL-specific function to get the current database name. The second queries `information_schema`, a metadata view system supported by many relational DBMSs, to fetch base table names in the `public` schema; filtering on `public` is specific to this PostgreSQL example.

### 2.3. psql-Specific Commands

Inside **psql**, you can enter:

```text
\conninfo
\dt
\d khach_hang
\timing on
\x auto
\?
\h SELECT
```

| psql command | Meaning |
| --- | --- |
| `\conninfo` | Displays current connection information. |
| `\dt` | Lists tables in `psql`'s default scope; accepts name/schema patterns. |
| `\d khach_hang` | Describes a matching table or object: columns, data types, and related details. |
| `\timing on` | Toggles display of statement execution times. |
| `\x auto` | Automatically switches to expanded output when appropriate. |
| `\?` | Displays help for `psql` meta-commands. |
| `\h SELECT` | Displays SQL syntax help provided by `psql` for `SELECT`. |

Note: `\dt` is **not** a PostgreSQL SQL statement. If you send `\dt` to PostgreSQL via JDBC, the server has no matching SQL syntax to parse and will return an error near the `\` character.

### 2.4. Running a File with psql

Inside `psql`:

```text
\i ./setup.sql
```

The `\i` command instructs **psql to read the file** `setup.sql` on the client side, then process its contents as input to `psql`. The file can contain SQL statements and, in a `psql` context, appropriate meta-commands.

This is an important distinction regarding file location. The path in `\i` is resolved on **the machine running psql**, not by default on the PostgreSQL server machine. If `psql` is running inside a container or on a remote host, evaluate the path relative to `psql`'s runtime environment.

### 2.5. Distinguishing `\copy` from `COPY`

Another common source of confusion is exporting data to CSV.

**psql-specific command**:

```text
\copy khach_hang TO './khach_hang.csv' WITH (FORMAT csv, HEADER true)
```

This is a `psql` meta-command. With this form, the CSV file is handled on **the machine running psql**; `psql` exchanges data with PostgreSQL through the COPY protocol.

**PostgreSQL SQL statement**:

```sql
COPY khach_hang
TO '/path/on/database-server/khach_hang.csv'
WITH (FORMAT csv, HEADER true);
```

`COPY ... TO 'file_path'` is SQL processed by the **PostgreSQL server**; the file path resides in the database server's environment and is subject to appropriate permissions checks. The two approaches differ practically in **file paths and access permissions**, so they cannot be swapped mechanically.

## 3. Example with MySQL and the mysql Program

The name **MySQL** usually refers to the database management system. The common command-line client program is also named `mysql`. You must distinguish these two roles by context.

### 3.1. Opening the mysql CLI from the Terminal

```bash
mysql -u learner -p practice
```

This is a **shell command**: it launches the client program and prompts for a password using the tool's mechanism. Do not paste this line into an SQL query box in another interface.

### 3.2. `SHOW TABLES` and `DESCRIBE` Are MySQL Server-Side Commands

After connecting to MySQL, these two statements are valid if the database and table exist:

```sql
SHOW TABLES;

DESCRIBE khach_hang;
```

They are **SQL dialect statements supported by MySQL**. The MySQL server processes them; they do not work only inside the `mysql` CLI.

Conversely, PostgreSQL does not support `SHOW TABLES` with the same syntax. For an equivalent action in PostgreSQL, use `\dt` **inside psql** or an appropriate metadata query **sent to PostgreSQL**.

### 3.3. `\G` Is a mysql CLI Statement Terminator

When wide results with many columns are hard to read horizontally, the `mysql` CLI supports vertical formatting:

```text
SELECT * FROM khach_hang WHERE id = 1\G
```

In this example:

- `SELECT * FROM khach_hang WHERE id = 1` is the SQL query part.
- `\G` is a terminator/formatting directive understood by the **mysql CLI** to print rows vertically.
- Do not include `\G` in an SQL string sent through JDBC or another driver.

### 3.4. `source` and `DELIMITER` Belong to the Tool's Input Processing

Inside the `mysql` CLI:

```text
source ./setup.sql
```

`source` tells the client tool to read commands from a file in the client runtime environment. It is not SQL sent verbatim to the server.

A common case when creating a stored procedure in the `mysql` CLI is changing the statement delimiter:

```sql
DELIMITER $$

CREATE PROCEDURE vi_du()
BEGIN
    SELECT 1 AS gia_tri;
END$$

DELIMITER ;

CALL vi_du();
```

In this snippet, `DELIMITER` is a **directive for the mysql client program**, telling the tool when a block of statements ends. `CREATE PROCEDURE` and `CALL` belong to the MySQL server's SQL dialect. The `$$` after `END` is the delimiter the `mysql` CLI was instructed to look for; it is not part of the SQL body sent to the MySQL server.

A Java application using JDBC does not need to send `DELIMITER $$` before sending a procedure creation statement as a single executable command. Similarly, different SQL editors handle delimiters and scripts in their own ways.

## 4. Example with SQLite and the sqlite3 Program

**SQLite** is an embedded database library with an SQL engine. The **sqlite3** program is a command-line tool for interacting with database files. This tool uses many meta-commands starting with a dot (`.`).

### 4.1. Opening an SQLite Database

From the terminal:

```bash
sqlite3 practice.db
```

Inside the `sqlite3` program, enter:

```text
.databases
.tables
.schema khach_hang
.headers on
.mode column
```

| sqlite3 CLI command | Function |
| --- | --- |
| `.databases` | Lists databases attached to the SQLite connection. |
| `.tables` | Lists table/view names using the tool's formatting. |
| `.schema khach_hang` | Displays the SQL definition of matching objects. |
| `.headers on` | Enables printing column names in output. |
| `.mode column` | Selects columnar result formatting. |
| `.read ./setup.sql` | Reads and executes script contents via the `sqlite3` CLI. |
| `.quit` | Exits the `sqlite3` program. |

Lines starting with a dot are **`sqlite3` CLI commands**, not SQL syntax sent to the SQLite engine. Some dot-commands have their own input and line-splitting rules; use them at the `sqlite3` prompt.

### 4.2. Two Different Ways to Inspect Structure

If using the **`sqlite3` CLI**, you can inspect structure with:

```text
.schema khach_hang
```

Whereas the following statement is **SQLite engine syntax**:

```sql
PRAGMA table_info('khach_hang');
```

`PRAGMA` is an SQLite-specific command mechanism. Although not part of common cross-DBMS SQL syntax, this statement is still **parsed and executed by SQLite**, even when sent from a program using a compatible SQLite library.

You can also query metadata using SQLite SQL:

```sql
SELECT name, type
FROM sqlite_schema
WHERE type IN ('table', 'view')
ORDER BY name;
```

This example illustrates replacing a `.tables` utility command with an SQL query against SQLite metadata. The two approaches do not necessarily produce identical result sets or formatting, because `.tables` applies its own filtering and formatting.

### 4.3. Errors When Switching Environments

At the `sqlite3` prompt, `.tables` is valid. If you paste `.tables` into a Java program and call `executeQuery(".tables")` directly, the SQLite engine will not understand it as an SQL query.

Conversely, `SELECT name FROM sqlite_schema;` can run through the SQLite library without opening the `sqlite3` program.

## 5. Example with SQL Server: `GO` Is Not T-SQL

With Microsoft SQL Server, you may see the following code in SQL Server Management Studio (SSMS) or the `sqlcmd` command-line utility:

```sql
CREATE TABLE demo (
    id INT PRIMARY KEY
);
GO

INSERT INTO demo (id)
VALUES (1);
GO

SELECT * FROM demo;
GO
```

`CREATE TABLE`, `INSERT`, and `SELECT` are statements executed by SQL Server. **`GO` is not a Transact-SQL (T-SQL) statement processed by the SQL Server engine.** In environments that support it, `GO` is a *batch* separator: the tool splits the text into groups of statements and sends each group to the server.

This explains why a script that runs in SSMS can fail when copied verbatim into a JDBC `Statement.execute(...)` call or a driver: drivers do not interpret `GO` the way SSMS does.

Another `sqlcmd` command is:

```text
:r ./setup.sql
```

`:r` instructs the tool to read contents from a file. In SSMS, `:r` directives only work when **SQLCMD Mode** is enabled; a regular SQL editor does not necessarily accept them.

**Further distinction:** `USE practice;` in SQL Server is a T-SQL statement to select a database for the connection context; it is processed by the server. Just because `GO` and `USE` appear near each other in the same script does not mean they are the same kind of command.

## 6. Example with Oracle SQL*Plus

Some other tools use their own syntax that looks very close to SQL. Oracle's SQL*Plus is an example:

| Line entered in SQL*Plus | Command type | Meaning |
| --- | --- | --- |
| `SELECT * FROM khach_hang;` | SQL | Sends a query to Oracle Database. |
| `DESCRIBE khach_hang` | SQL*Plus command | Displays column descriptions for an object in the SQL*Plus interface. |
| `SET LINESIZE 120` | SQL*Plus command | Adjusts output display width in the tool. |
| `@setup.sql` | SQL*Plus command | Loads and executes a script via SQL*Plus. |
| `/` on its own line | SQL*Plus command | Re-executes the SQL/PLSQL currently in SQL*Plus's SQL buffer. |

The `DESCRIBE` keyword in **SQL*Plus** should not be assumed to be the same thing as **MySQL** server-side `DESCRIBE`. The names look alike, yet their responsibilities and parsers differ.

If you run Oracle code in another tool (such as an SQL editor connected to Oracle via JDBC), verify which SQL*Plus directives that tool supports; do not assume every editor connected to Oracle understands `@script.sql` or `SET LINESIZE`.

## 7. Graphical Interfaces Can Blur the Boundary

In applications such as DBeaver, DataGrip, pgAdmin, or SSMS, learners often type everything into an "SQL editor." Yet the interface can perform **many different operations**:

- **Run an SQL statement:** sends a request to the DBMS over the current connection.
- **Run multiple SQL statements as a script:** the tool first splits the text using its own rules, then sends individual statements/batches.
- **Expand the table list in the navigation tree:** the tool fetches metadata itself via an API or internal query; the user did not necessarily execute any SQL in the editor.
- **Export results to CSV:** the tool writes a file on the client machine from queried data; it does not mean the DBMS ran an SQL command writing to that path.
- **Switch connections or select a schema:** sometimes a client-side session setting, sometimes the tool also sends a corresponding SQL statement; rely on documented behavior.

Therefore, the fact that a program has a "Run SQL" button **does not guarantee** it accepts every command from `psql`, `sqlite3`, `mysql` CLI, or `sqlcmd`.

For example, you see a list of tables after typing `\dt` in `psql`. When switching to another SQL editor connected to PostgreSQL, you can:

1. Expand the database/schema/table tree provided by the interface.
2. Run a PostgreSQL-compatible metadata query.
3. Use a table-listing command supported by **the new editor**, if confirmed by its documentation.

Do not copy `\dt` verbatim into a new editor and assume it will work.

## 8. Semicolons and How Tools Split Statements

A major source of confusion is the `;` character. For many SQL clients, a semicolon marks the end of an input statement, yet **how tools parse and dispatch commands varies**.

Consider the script:

```sql
SELECT 1 AS gia_tri;
SELECT 2 AS gia_tri;
```

Some tools split this into two requests sent to the server. Some APIs/drivers accept only a single statement or have special rules for multiple statements. Semicolons can also appear inside string literals or program blocks; a script splitter must understand context rather than splitting blindly on every semicolon.

For example:

```sql
SELECT 'a;b' AS van_ban;
```

The `;` **inside the string** `'a;b'` is not a statement terminator.

Comparison across environments:

| Environment | Common terminator/control | Who processes it? |
| --- | --- | --- |
| psql | `;` ends an SQL statement; `\g` sends the current SQL buffer | `psql` controls when to send; the server parses SQL. |
| sqlite3 CLI | `;` completes SQL; `.tables` is a separate meta-command line | `sqlite3` CLI handles the interface, SQLite engine processes SQL. |
| mysql CLI | `;` or `\G` terminates; `DELIMITER` changes the delimiter for the client | `mysql` CLI handles delimiters, MySQL server processes SQL. |
| SSMS/sqlcmd | `GO` on its own line separates batches | The tool recognizes `GO`, SQL Server processes T-SQL one batch at a time. |
| JDBC | `execute(...)` sends statements to the driver/DBMS per API | Does not automatically understand CLI meta-commands or `GO`. |

### Why Isn't `GO` Like `;`?

`;` serves as a statement terminator in the SQL syntax of many systems (whether required depends on syntax and API). By contrast, `GO` is a **batch-splitting directive of certain tools**. The SQL Server engine does not require `GO` as a T-SQL keyword. A single batch can contain multiple T-SQL statements.

### Why Isn't `DELIMITER` Sent Verbatim to MySQL?

The `mysql` CLI input parser needs to recognize where the entire statement ends, especially when a procedure body contains `;` characters. `DELIMITER` changes the rules of the **client parser**; the actual `CREATE PROCEDURE` statement is what the MySQL server receives. Consequently, when constructing SQL calls from JDBC, you send statements according to the driver's API rather than copying `mysql` CLI script syntax verbatim.

## 9. When Writing a Java/JDBC Program, Which Command Type Should You Send?

A Java program typically interacts with SQL through JDBC: opening a connection, preparing a statement, and executing it. The conceptual example below uses the `khach_hang` table and an already-opened `Connection`:

```java
String sql = "SELECT id, ho_ten FROM khach_hang WHERE id = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setInt(1, 1);

    try (ResultSet rows = statement.executeQuery()) {
        while (rows.next()) {
            System.out.println(rows.getInt("id")
                + " - " + rows.getString("ho_ten"));
        }
    }
}
```

`SELECT ... WHERE id = ?` is a parameterized SQL query following the JDBC API. The `?` is a **parameter marker** handled by the JDBC driver according to the target DBMS's protocol; it is not a CLI meta-command. `PreparedStatement` lets you pass parameter values through the API instead of concatenating data directly into the SQL string.

Conversely, the approaches below are not suitable SQL statements to send directly via JDBC:

```java
// Wrong environment: psql meta-command.
statement.execute("\\dt");

// Wrong environment: sqlite3 CLI dot-command.
statement.execute(".tables");

// Wrong environment: SSMS/sqlcmd batch directive.
statement.execute("SELECT 1; GO");

// Wrong environment: mysql CLI delimiter directive.
statement.execute("DELIMITER $$");
```

The examples above illustrate the **wrong command type**, not executable examples to use. To inspect metadata in a way more independent of SQL dialects, JDBC provides `DatabaseMetaData`, including APIs like `getTables(...)` and `getColumns(...)`; to query actual data, use SQL supported by the connected DBMS.

If an application needs to execute a script file containing many statements, use a migration/script runner that understands the target dialect and statement-splitting rules; do not assume `Statement.execute` understands every terminal script format.

## 10. How to Identify Which Category a Command Belongs To

When encountering an unfamiliar line in documentation, a video, or a terminal, ask in order:

1. **Where is this line typed?** Operating system terminal, `psql`/`mysql`/`sqlite3` prompt, or an SQL editor pane?
2. **Who parses that line?** The shell, client program, script runner, JDBC driver, or DBMS?
3. **What does the command act on?** Data/schema on the server, connection info, display settings, or a local file?
4. **Where is the command documented?** The DBMS SQL reference, the tool's "client commands/meta-commands" section, or terminal documentation?
5. **When switching tools, what is the equivalent?** Metadata SQL, the UI, or standard driver APIs can replace utility functions without keeping the exact same token.

```mermaid
flowchart TD
    A["Encounter an unfamiliar command"] --> B{"Used to launch a program\nfrom the terminal?"}
    B -->|Yes| S["Shell command"]
    B -->|No| C{"Does the client tool intercept it\nbefore sending SQL?"}
    C -->|Yes| K["Client/meta-command\nor script directive"]
    C -->|No| D{"Does the DBMS support\nthis syntax?"}
    D -->|Yes| Q["SQL: standard syntax\nor specific dialect"]
    D -->|No / unclear| R["Check documentation for the exact\nDBMS and exact tool"]
```

This decision tree is a checklist of questions when researching an unfamiliar command; not every environment exposes exactly how commands are sent. For instance, a GUI application may run metadata queries behind the scenes without printing SQL to the screen.

### Quick Reference Table by Task

| Need | Environment-appropriate example | Key note |
| --- | --- | --- |
| List tables in psql | `\dt` | **`psql`** meta-command. |
| List tables in PostgreSQL via SQL | `SELECT table_name FROM information_schema.tables WHERE table_schema = 'public';` | Metadata query on **PostgreSQL**. |
| List tables in MySQL | `SHOW TABLES;` | **MySQL server**-side SQL dialect. |
| List tables in sqlite3 CLI | `.tables` | **`sqlite3`** dot-command. |
| List SQLite tables via SQL | `SELECT name FROM sqlite_schema WHERE type = 'table';` | **SQLite engine**-side SQL. |
| Inspect columns via psql | `\d khach_hang` | **`psql`**-side command. |
| Inspect columns via MySQL SQL | `DESCRIBE khach_hang;` | **MySQL server**-side command. |
| Inspect columns via SQLite SQL | `PRAGMA table_info('khach_hang');` | SQLite-specific SQL. |
| Enable timing in psql | `\timing on` | Changes how **`psql`** reports timing. |
| Display vertical output in mysql CLI | `SELECT * FROM khach_hang\G` | `\G` is a **client** formatting terminator. |
| Run a script in psql | `\i ./setup.sql` | Client reads the script file. |
| Run a script in sqlite3 CLI | `.read ./setup.sql` | Client reads the script file. |
| Run a script in sqlcmd | `:r ./setup.sql` | **`sqlcmd`** directive. |
| Split batches in SSMS/sqlcmd | `GO` | Tool batch separator; **not T-SQL**. |

## 11. Common Errors When Copying Commands Between Environments

### Case A: `\dt` fails in a Java application connected to PostgreSQL

**Symptom:** passing `\dt` into a JDBC call produces a syntax error near `\`.

**Cause:** `\dt` is only understood by `psql`. JDBC sends SQL to PostgreSQL and does not process `psql` meta-commands.

**Resolution:** if using `psql`, run `\dt` directly in `psql`. If writing Java, use a PostgreSQL metadata query or JDBC's `DatabaseMetaData`.

### Case B: `SHOW TABLES;` fails on PostgreSQL

**Symptom:** the same command runs on MySQL but fails on PostgreSQL.

**Cause:** `SHOW TABLES` is server-side syntax supported by MySQL, not uniform SQL syntax across DBMSs.

**Resolution:** use the corresponding PostgreSQL metadata query, or `\dt` if inside `psql`.

### Case C: `.tables` fails in an SQL editor connected to SQLite

**Symptom:** the editor sends `.tables` to the SQLite engine and gets a syntax error.

**Cause:** `.tables` belongs to the `sqlite3` CLI, whereas the editor is sending SQL directly.

**Resolution:** use the editor's table browser UI or query `sqlite_schema` with SQL.

### Case D: A script with `GO` fails when run from JDBC

**Symptom:** content copied from SSMS fails near the word `GO`.

**Cause:** `GO` is used by SSMS/sqlcmd to split batches; SQL Server does not parse it as a T-SQL statement.

**Resolution:** split the script into appropriate batches before calling the API, or use a script runner that supports `GO`. Preserve proper batch boundaries if T-SQL statements depend on batch scope.

### Case E: `DELIMITER $$` fails in a MySQL driver

**Symptom:** a stored procedure creation script runs in the `mysql` CLI but fails when sent directly through a driver.

**Cause:** `DELIMITER` is a `mysql` CLI command for reading scripts; the MySQL server does not use this statement.

**Resolution:** send the `CREATE PROCEDURE ...` part as one statement through the appropriate driver/runner; configure the script runner to understand statement splitting if needed.

### Case F: A file-export command includes a path, yet no file appears on your machine

**Symptom:** running `COPY ... TO '/path/file.csv'` on PostgreSQL, yet the file is missing on the machine where the terminal is open.

**Cause:** SQL `COPY` with a file path operates on server-side paths, whereas `psql`'s `\copy` handles files on the client machine.

**Resolution:** identify whether the file belongs on the **server** or **client** machine, check appropriate permissions, and choose the command matching your requirement.

### Case G: Typing `psql -U ...` inside the psql prompt

**Symptom:** the program does not "reconnect" as expected.

**Cause:** `psql -U ...` is a command to **launch the program from a terminal**, not a command inside a `psql` session.

**Resolution:** to launch another session, return to the terminal; to switch connections inside `psql`, check the `\connect` or `\c` meta-command in `psql`.

## 12. Practice Exercise: Classify Correctly to Run Correctly

For each line below, try identifying whether it is: **(A) DBMS-side SQL / SQL dialect**, **(B) client/meta-command or script directive**, or **(C) shell command**.

| No. | Command line | Environment where it appears |
| ---: | --- | --- |
| 1 | `SELECT COUNT(*) FROM khach_hang;` | SQL editor |
| 2 | `\dt` | psql |
| 3 | `SHOW TABLES;` | MySQL |
| 4 | `sqlite3 practice.db` | Terminal |
| 5 | `.schema khach_hang` | sqlite3 CLI |
| 6 | `PRAGMA table_info('khach_hang');` | SQLite |
| 7 | `GO` | sqlcmd/SSMS |
| 8 | `psql -U learner -d practice` | Terminal |
| 9 | `SELECT * FROM khach_hang WHERE id = 1\G` | mysql CLI |
| 10 | `DESCRIBE khach_hang;` | MySQL server |
| 11 | `\i ./setup.sql` | psql |
| 12 | `SELECT current_database();` | PostgreSQL |

**Answers and explanations:**

| No. | Category | Why? |
| ---: | --- | --- |
| 1 | **A** | `SELECT` is processed by the SQL engine. |
| 2 | **B** | `\dt` is understood by `psql`. |
| 3 | **A** | `SHOW TABLES` is MySQL SQL dialect. |
| 4 | **C** | `sqlite3` is launched in the terminal. |
| 5 | **B** | `.schema` is an `sqlite3` CLI dot-command. |
| 6 | **A** | `PRAGMA` is processed by the SQLite engine. |
| 7 | **B** | `GO` is a batch separator of `sqlcmd`/SSMS. |
| 8 | **C** | Shell command to launch `psql`. |
| 9 | **A + B** | `SELECT ...` is SQL; `\G` is the `mysql` CLI terminator/formatter. |
| 10 | **A** | `DESCRIBE` is supported by the MySQL server. |
| 11 | **B** | `\i` instructs `psql` to read a script from a file. |
| 12 | **A** | `SELECT` calls PostgreSQL's `current_database()` function. |

### Real-World Scenario 1: Switching from psql to Java

You used `\dt` to see the `khach_hang` table in `psql`. Now you need to display that table list in a Java application using JDBC.

**Approach:** query metadata with `DatabaseMetaData#getTables(...)`, or run an SQL query against the catalog appropriate for the DBMS. Do not pass `\dt` verbatim to `PreparedStatement`.

### Real-World Scenario 2: Following a MySQL Video While Using PostgreSQL

The tutorial video instructs typing `SHOW TABLES;`; when you run it on PostgreSQL, it raises an error.

**Approach:** recognize that the video is using the MySQL dialect. In `psql`, use `\dt`; in an SQL editor connected to PostgreSQL, run an `information_schema` query or browse the UI's table tree.

### Real-World Scenario 3: Running a Multi-Line SQL File

You receive a `setup.sql` file whose blocks end with `GO`. You plan to use a Java program to execute the file.

**Approach:** recognize that this is likely a script written for SQL Server tools. Choose a script runner that understands `GO`, or split the batches properly according to SQL Server semantics and send each batch; do not send the entire raw text to JDBC expecting SQL Server itself to understand `GO`.

## 13. Choosing the Right Practice Approach

An easy workflow to follow when learning SQL:

1. **Identify the DBMS:** PostgreSQL, MySQL, SQLite, SQL Server, Oracle... Version and dialect affect SQL syntax.
2. **Identify the client tool:** `psql`, `mysql` CLI, `sqlite3` CLI, `sqlcmd`, SQL*Plus, or a GUI SQL editor.
3. **Pick the right input environment:** shell commands in the terminal; meta-commands in the corresponding client program; SQL in the query area sent to the DBMS.
4. **Distinguish the operation's target:** querying data uses SQL; inspecting metadata can use SQL, an API, or the UI; toggling result formatting or reading files is usually a client feature.
5. **When switching environments, translate by function:** if you want to "list tables," look up how the new environment does it rather than copying the old command character-for-character.
6. **When writing applications, prefer APIs and DBMS-supported SQL:** use JDBC metadata or appropriate SQL; for complex scripts, use a script runner with clear parsing rules.

You can remember this with one question: **"Who reads this command first?"** If it is the terminal, it is usually a shell command; if it is `psql`/`sqlite3`/`mysql` CLI, it may be a client-specific command; if the string is sent over the connection for the database engine to parse, it is SQL in the DBMS's dialect.

> **Conclusion:** Within the same database learning environment, you will encounter SQL, SQL dialects, meta-commands, and shell commands. SQL and SQL dialects are executed by the DBMS; meta-commands and script directives are handled by the client tool; shell commands are handled by the operating system. Knowing where each executes helps you read documentation accurately, fix syntax errors faster, and transition smoothly from the terminal to an SQL editor or Java/JDBC.
