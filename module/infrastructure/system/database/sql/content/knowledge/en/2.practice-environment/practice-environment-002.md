# Connecting to a Database Using CLI and GUI Tools

When learning SQL, the first step is **connecting to a database** to send statements and inspect results. You can work through a **command-line tool (CLI)** such as `psql`, or through a **graphical tool (GUI)** such as DBeaver, pgAdmin, or MySQL Workbench. Both approaches have different interfaces, yet they perform the same job: using connection parameters to communicate with a database management system (DBMS).

This lesson uses **PostgreSQL** as the primary practice example, with `psql` on the command line and **DBeaver** in the graphical interface. At the end of the lesson, there is a comparison with MySQL and SQLite. If your lab uses a different DBMS, replace the tools, ports, and syntax accordingly.

## 1. Understanding Connections Before Operating

A database system typically consists of two sides:

- **Database server:** where the DBMS runs, stores tables, executes SQL, and manages users and access privileges.
- **Database client:** software that sends requests to the server. A terminal running `psql` and the DBeaver application are both clients.

```mermaid
flowchart LR
    CLI["Terminal: psql"] -->|"Connect + send SQL"| DB[("PostgreSQL server")]
    GUI["DBeaver"] -->|"Connect + send SQL"| DB
    DB --- DATA["Database sql_practice"]
```

To connect, you typically need the following parameters:

| Parameter | Meaning | Example for PostgreSQL running locally |
|---|---|---|
| **Host** | Machine running the DBMS; hostname or IP address | `127.0.0.1` |
| **Port** | Service port the DBMS listens on | `5432` |
| **Database** | Name of the database to open | `postgres` or `sql_practice` |
| **Username** | DBMS login account | `postgres` or an assigned practice account |
| **Password** | Password for the account above | Password set during installation/account provisioning |
| **SSL/TLS** | Connection encryption and verification settings if required by the server | Per server configuration |

`127.0.0.1` refers to **the same machine running the client tool**. If the DBMS resides on another machine, you must use an accessible hostname/IP. In Docker, `127.0.0.1` on the host machine typically works only when the container port has been published to the host; inside another container, you usually use the service name and internal port.

**Distinction:** installing DBeaver or `psql` does not mean a PostgreSQL server is already running. You need a local server, a started container, or a server you have been granted access to.

## 2. Preparing the Practice Environment

In the following example, assume:

1. A PostgreSQL server is running on your machine and listening on TCP at `127.0.0.1:5432`.
2. You have the `postgres` account and know its password. If your class assigns a different account, substitute that name.
3. Your machine has `psql` and DBeaver. On Windows, the PostgreSQL installer usually includes **SQL Shell (psql)**; if the terminal does not recognize the `psql` command, you can open SQL Shell or add PostgreSQL's `bin` directory to `PATH`.
4. The account being used has permission to create a database for exercises, or an administrator has already created the practice database.

The values `postgres`, `sql_practice`, `127.0.0.1`, and `5432` below are **examples**, not universal credentials for every machine. Do not paste real passwords into documents, source code, or commands that might be saved in terminal history.

## 3. Connecting from the Command Line with `psql`

### 3.1. Verifying the Tool and Opening a Connection

Open Terminal on Linux/macOS, PowerShell on Windows, or SQL Shell (psql), then check the client version:

```bash
psql --version
```

Connect to the default `postgres` database:

```bash
psql -h 127.0.0.1 -p 5432 -U postgres -d postgres -W
```

Meaning of the flags:

| Flag | Effect |
|---|---|
| `-h 127.0.0.1` | Connects via TCP to the server address |
| `-p 5432` | Selects the service port |
| `-U postgres` | Selects the login account |
| `-d postgres` | Selects the target database |
| `-W` | Prompts for the password interactively instead of passing it on the command line |

After entering the correct password, you will enter a prompt such as `postgres=#` (or `postgres=>` depending on privileges). From here, SQL commands are sent to the PostgreSQL server.

Run a test:

```sql
SELECT current_database() AS database_name,
       current_user AS login_user;

SELECT 1 AS connection_ok;
```

If the statements return results, you have connected and can execute SQL. `current_database()` reports the **currently active database**, while `current_user` reports the **effective user** in the connection session.

### 3.2. Control Meta-Commands Inside `psql`

`psql` has commands that start with a backslash `\`. They are **`psql`-specific commands**, not universal SQL syntax.

| `psql` command | Function |
|---|---|
| `\conninfo` | Displays information about the current connection |
| `\l` | Lists databases |
| `\c sql_practice` | Switches to the `sql_practice` database |
| `\dt` | Lists visible tables in the current search path |
| `\d practice_students` | Inspects the definition of the `practice_students` table |
| `\q` | Exits `psql` |

For example:

```text
postgres=# \conninfo
postgres=# \l
postgres=# \q
```

SQL statements normally must end with a semicolon `;`; `psql` backslash commands do not need one. If you see a continuation prompt (`postgres-#`), check whether a `;` or a closing quote is missing.

### 3.3. Creating a Practice Database and Table

Reconnect to the `postgres` database using an account with database creation privileges. Run the following SQL statement once:

```sql
CREATE DATABASE sql_practice;
```

The `CREATE DATABASE` command requires appropriate privileges. If the system reports **permission denied**, use the database provided by your instructor/administrator. If the `sql_practice` database already exists, skip the creation step.

Switch the `psql` session to the newly created database:

```text
\c sql_practice
```

Verify the database name and create a small table:

```sql
SELECT current_database();

CREATE TABLE practice_students (
    id INTEGER PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    enrolled_at DATE NOT NULL
);

INSERT INTO practice_students (id, full_name, enrolled_at)
VALUES
    (1, 'An', '2026-11-01'),
    (2, 'Bình', '2026-11-02');

SELECT id, full_name, enrolled_at
FROM practice_students
ORDER BY id;
```

The `SELECT` result should contain two rows for An and Bình. You can use `\dt` to confirm the table appears and `\d practice_students` to inspect column structure, data types, and the primary key. The table creation example should only be run **once** on the same database; running it again when the table already exists produces an error, so check the current state rather than dropping tables carelessly.

In addition to interactive mode, `psql` can execute a single query and exit automatically, which is useful when scripting or testing connectivity:

```bash
psql -h 127.0.0.1 -p 5432 -U postgres -d sql_practice -W -c "SELECT COUNT(*) FROM practice_students;"
```

`-c` accepts an SQL statement from the command line. After the query completes, the program prints the result to the terminal and exits.

## 4. Connecting with the Graphical Tool DBeaver

A GUI is convenient when you want to browse databases, schemas, tables, columns, data, and query history visually. DBeaver supports many DBMSs, so the same application can manage connections to PostgreSQL, MySQL, SQLite, and more.

### 4.1. Creating a PostgreSQL Connection

1. Open DBeaver and select **New Database Connection** (depending on the version, you may see a plug icon or menu **Database → New Database Connection**).
2. Search for and select **PostgreSQL**. If the software prompts to download a **JDBC driver**, allow downloading the appropriate driver when online.
3. Enter the connection parameters matching your actual environment:

   | Field in DBeaver | Value for this example |
   |---|---|
   | Host | `127.0.0.1` |
   | Port | `5432` |
   | Database | `sql_practice` |
   | Username | `postgres` |
   | Password | Enter the configured password |

4. Click **Test Connection**. If it succeeds, click **Finish** to save the connection; if it fails, read the specific error message before editing parameters.
5. In **Database Navigator**, expand the new connection and explore **Databases / Schemas / public / Tables** (displayed group names may vary across versions). Locate the `practice_students` table.

If you have not created `sql_practice` in the command-line section yet, first connect the GUI to the existing `postgres` database. In the SQL editor, an authorized user can run `CREATE DATABASE sql_practice;` separately in auto-commit mode, then create another connection pointing to `sql_practice`. PostgreSQL does not allow running `CREATE DATABASE` inside a transaction block, so do not bundle this statement into a multi-statement transaction.

### 4.2. Sending SQL from the GUI

In Database Navigator, select the `sql_practice` connection, open **SQL Editor → New SQL Script**, and enter:

```sql
SELECT current_database() AS database_name,
       current_user AS login_user;

SELECT id, full_name, enrolled_at
FROM practice_students
ORDER BY id;
```

Use the **Execute SQL Statement** button on the toolbar to run the selected statement or the statement at the cursor. DBeaver commonly supports `Ctrl+Enter`, though shortcuts may vary by operating system and configuration. Results appear in the **Results** panel; when selecting a table in Navigator, tabs such as **Properties** and **Data** let you view structure and rows without typing SQL.

Always verify the **active connection/database selected in the SQL editor** before running statements, especially when both a practice environment and a production/work environment are open simultaneously. An SQL editor may be attached to a different database than the item you just clicked in the navigation tree.

### 4.3. Distinguishing Save, Commit, and Disconnect

- **Save script** saves the SQL text for reuse; this action does **not** execute the SQL or persist data changes.
- **Execute** sends the SQL statement to the DBMS. With `SELECT`, you read data; with `INSERT`, `UPDATE`, and `DELETE`, you can modify data.
- **Commit/Rollback:** if the GUI is in **Auto-commit** mode, changes are usually confirmed automatically when a statement succeeds. If **Auto-commit is off**, you need to explicitly issue `COMMIT` or `ROLLBACK` before closing the connection, depending on your intent.
- **Disconnect** only closes the client session; it does not delete the database or shut down the PostgreSQL server.

Especially in shared environments, verify the host, database, account, and transaction state before modifying data.

## 5. Quick Comparison Between CLI and GUI

| Criterion | Command line, e.g. `psql` | Graphical interface, e.g. DBeaver |
|---|---|---|
| How you interact | Type commands in a terminal | Pick a connection, browse the object tree, open an SQL editor |
| Strengths | Lightweight, works over SSH, easy to repeat in scripts | Easy to explore tables/columns, browse data, and view multiple query results |
| Things to watch out for | Must remember client-specific meta-commands | Must select the right connection, driver, and transaction mode |
| When to use | Quick checks, automation, headless servers | Learning DB structure, writing and inspecting queries, viewing data visually |

Neither interface makes SQL more "powerful": **execution permissions live in the account and the DBMS**, not in whether you use a CLI or a GUI. A read-only account cannot `INSERT` just by switching to DBeaver.

## 6. If the DBMS Is Not PostgreSQL

Connection syntax and client administrative commands are not identical across tools:

| DBMS | Common CLI tool | Common GUI tool | Default port |
|---|---|---|---|
| PostgreSQL | `psql` | DBeaver, pgAdmin | `5432` |
| MySQL / MariaDB | `mysql` or compatible client | MySQL Workbench, DBeaver | `3306` |
| Microsoft SQL Server | `sqlcmd` | SQL Server Management Studio, DBeaver | `1433` when using a default TCP instance configured on this port |
| SQLite | `sqlite3` | DB Browser for SQLite, DBeaver | No default network port; usually opens a file directly |

### MySQL Example

Assume a MySQL server is running locally, the `learner` account has been granted privileges, and the `practice_db` database already exists:

```bash
mysql -h 127.0.0.1 -P 3306 -u learner -p practice_db
```

Uppercase `-P` specifies the **port**, whereas lowercase `-p` prompts for the **password**. After logging in, you can run:

```sql
SHOW DATABASES;
SELECT DATABASE(), USER();
SHOW TABLES;
```

To exit, type `exit` or `quit`. `psql` commands such as `\dt` and `\conninfo` do not work in the MySQL client. In MySQL Workbench or DBeaver, create a connection of type **MySQL**, enter host, port, username, and password, and click **Test Connection** before opening the SQL editor.

### SQLite Example

SQLite typically stores a database in **a single file on disk**, without requiring a PostgreSQL/MySQL server to connect:

```bash
sqlite3 practice.db
```

Inside the SQLite shell:

```text
.databases
.tables
.schema
.quit
```

Note: `sqlite3 practice.db` **can create a new file** if the file does not already exist. When opening an assigned database, check the exact file path to avoid mistaking a newly created empty file for your exercise data. With a GUI such as DB Browser for SQLite, choose **Open Database** and point to the exact `.db` or `.sqlite` file.

## 7. Common Connection Errors and How to Identify Causes

| Symptom or message | Possible causes | Appropriate troubleshooting steps |
|---|---|---|
| `psql` is not recognized as a command | Client not installed or executable directory not in `PATH` | Open SQL Shell (psql), install the client, or configure `PATH` properly |
| `connection refused` | Server not running, wrong host/port, or container port not published | Check DBMS status, address, port, and network configuration |
| `connection timed out` | Server unreachable over network/firewall or unresponsive | Check network, DNS, assigned VPN, and access rules with the administrator |
| `password authentication failed` | Wrong username/password or incompatible authentication method | Verify account, re-enter password; if needed, ask an administrator to check auth configuration |
| `database ... does not exist` | Misspelled database name or database not yet created | Check exact name and create it with a sufficiently privileged account if permitted |
| `permission denied` | Account lacks privileges on the database, schema, or table | Use the authorized account; ask an administrator to grant required privileges |
| GUI reports missing driver | Matching driver for the DBMS is missing | Install/download the proper driver in the GUI's driver manager |
| SSL/TLS certificate error | Security settings do not match server requirements | Use the TLS settings and certificates provided by operations; do not disable certificate verification as a workaround in real environments |
| Connected, but tables are not visible | Wrong database/schema selected or Navigator filter hiding tables | Check `current_database()`, schema, filters, and table viewing privileges |

When troubleshooting, check in order: **is the server running → are host/port correct and reachable → does the database exist → are username/password correct → does the account have proper privileges**. If both CLI and GUI fail with the same parameters, look at the server, account, or network; if only one tool fails, inspect that tool's driver and settings.

## 8. Cross-Checking Practice Between Both Tools

After completing sections 3 and 4, perform a quick round-trip test to confirm both clients are talking to the **same database**:

1. In `psql`, run `SELECT current_database(), current_user;` and confirm the database is `sql_practice`.
2. From `psql`, insert a new row:

   ```sql
   INSERT INTO practice_students (id, full_name, enrolled_at)
   VALUES (3, 'Chi', '2026-11-03');
   ```

3. In DBeaver, open an SQL editor attached to the `sql_practice` connection and run:

   ```sql
   SELECT id, full_name, enrolled_at
   FROM practice_students
   WHERE id = 3;
   ```

4. If you see Chi's row, data written by the CLI has been read by the GUI through a separate connection session. If not, check the selected database/schema and verify whether the write operation in the client was **committed**.
5. From DBeaver, run `SELECT COUNT(*) AS total_students FROM practice_students;`. With only this lesson's sample data and no other changes, the returned value is `3`.

You can check your understanding with three questions: (1) Why do both `psql` and DBeaver fail to connect if the server is stopped? (2) Why does `\dt` work in `psql` but is not standard SQL to run in a GUI? (3) Why can connecting to the same host and port with the wrong database hide your exercise tables?

## 9. Safe Habits When Working with Databases

- **Keep credentials secret:** enter passwords via interactive prompts or the GUI password field; never embed passwords directly into commands, shared SQL files, screenshots, or Git repositories. If a GUI supports saving passwords, use that only on trusted machines in accordance with your environment's policy.
- **Use least-privilege accounts:** when practicing queries, a read-only account or an account dedicated to the practice database is safer than a system-wide admin account.
- **Verify the target before modifying data:** confirm host, port, database name, and schema before running `INSERT`, `UPDATE`, `DELETE`, or `DROP`.
- **Prefer encrypted connections for remote servers:** follow TLS, certificate, VPN, or approved tunnel requirements. Do not disable verification just to bypass configuration errors.
- **Pay attention to transaction state:** uncommitted data may not be visible to other sessions; `ROLLBACK` discards uncommitted changes in the current transaction.

Once you can connect with both CLI and GUI tools, you can move on to the next SQL practice lessons: creating tables, querying with `SELECT`, filtering with `WHERE`, combining tables with `JOIN`, and managing transactions. The key takeaway is knowing **where you are connected, which account you are using, and which database your SQL will affect**.
