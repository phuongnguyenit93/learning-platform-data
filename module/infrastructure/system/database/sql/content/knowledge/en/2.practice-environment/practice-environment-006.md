# Executing Single Statements, Multiple Statements, and SQL Files

When practicing SQL, you can send a single standalone statement, run multiple statements sequentially in a query window, or save a sequence of operations to a `.sql` file to execute again. All three approaches use SQL, yet they differ in **the unit being sent, how execution order is managed, how results are displayed, and how errors are handled**.

This lesson uses foundational SQL applicable to PostgreSQL, MySQL, and SQLite. Client-specific commands are explicitly identified so they are not confused with database server SQL syntax.

## 1. Understanding the Path of an SQL Statement

A typical practice environment has three components:

1. **SQL client**: the Query Editor window in DBeaver, pgAdmin, MySQL Workbench, or DB Browser for SQLite; or a command-line program such as `psql`, `mysql`, or `sqlite3`.
2. **Connection and context**: the connected database server or file, account, privileges, active database, and current schema (if the DBMS supports schemas).
3. **SQL engine**: receives the statement, checks syntax and permissions, executes it, and returns results or errors to the client.

For example, given the statement:

~~~sql
SELECT 10 + 5 AS ket_qua;
~~~

The client sends the statement to the SQL engine and displays one row with column `ket_qua` and value `15`. With `INSERT` or `UPDATE`, the most visible output is usually the affected row count; with `CREATE TABLE`, the tool typically displays a success message.

**Before pressing Execute, double-check the selected connection name and database.** A valid `UPDATE` statement can alter real data if run against the wrong environment. The examples below should be executed in a test database using an appropriately privileged account.

### Difference Between SQL and Client Commands

Statements like `SELECT ...;` and `INSERT ...;` are SQL. However, `\i` in `psql`, `SOURCE` in the MySQL CLI, and `.read` in the SQLite CLI are **client control commands** whose job is to read a file and send its SQL. They do not run directly in every SQL tool.

Examples for verifying context, depending on the DBMS:

| DBMS | Context check command |
| --- | --- |
| PostgreSQL | `SELECT current_database(), current_schema();` |
| MySQL | `SELECT DATABASE();` |
| SQLite | `PRAGMA database_list;` (list of attached databases/files) |

A database may already exist as provisioned by a class or administrator. The connection examples below assume a PostgreSQL/MySQL database named `sql_lab` and an account `learner` have been prepared; replace these values with your actual environment.

## 2. Executing a **Single Statement**

A statement is one complete SQL unit. For most basic statements, a semicolon `;` marks the end:

~~~sql
SELECT 'SQL da san sang' AS thong_bao;
~~~

In a graphical interface, the common workflow is to open a connection, open an SQL Editor, place the cursor inside the statement (or highlight the exact statement), and choose **Execute statement / Run current statement**. Button labels and keyboard shortcuts vary across tool versions; check the action label in your application.

In a PostgreSQL command window, for example:

~~~text
psql -h localhost -p 5432 -U learner -d sql_lab
~~~

After connecting successfully, enter:

~~~sql
SELECT 2 * 3 AS tich;
~~~

The expected result is one row with `tich = 6`. In `psql`, if you do not end a statement with `;`, the program typically waits for the rest of the statement. Some graphical SQL Editors still run a single statement without `;`, but adding the semicolon makes code easier to transition to multi-statement or file execution mode.

**One statement execution does not necessarily mean one data change.** `SELECT` mainly reads data; `INSERT`, `UPDATE`, and `DELETE` can modify one or many rows; DDL statements such as `CREATE TABLE` modify structure. After running, observe both the results grid and the messages/rows-affected panel.

## 3. Executing **Multiple Statements**

An editor window can contain multiple statements separated by `;`:

~~~sql
SELECT 1 AS buoc_thu_nhat;
SELECT 2 AS buoc_thu_hai;
SELECT 1 + 2 AS tong;
~~~

If you choose **Execute script / Run all / Execute all statements**, the client processes all three statements in order of appearance. Depending on the tool, results may appear across multiple tabs, multiple grids, or one final grid accompanied by an execution log. If you choose **Execute current statement**, usually only the statement at the cursor runs. This is an important distinction when testing a long SQL snippet.

For operations with dependencies, the order must make sense:

~~~sql
CREATE TABLE execution_lab (
    id INTEGER PRIMARY KEY,
    task_name VARCHAR(80) NOT NULL,
    task_status VARCHAR(12) NOT NULL
);

INSERT INTO execution_lab (id, task_name, task_status)
VALUES
    (101, 'Doc du lieu', 'TODO'),
    (102, 'Kiem tra ket qua', 'TODO');

SELECT id, task_name, task_status
FROM execution_lab
ORDER BY id;

UPDATE execution_lab
SET task_status = 'DONE'
WHERE id = 101;

SELECT id, task_name, task_status
FROM execution_lab
ORDER BY id;
~~~

When run **once on a test database that does not yet have the `execution_lab` table**, the sequence above creates the table, inserts two rows, displays the initial state, updates row `101`'s status, and displays the final state. If you run the `INSERT` statement alone before creating the table, you will get a table-does-not-exist error.

Do not blindly rerun the entire sequence above: `CREATE TABLE` will report that the table already exists; `INSERT` with the same IDs will raise a primary key collision. This is a property of the script contents, not a bug in the Execute button. The practice section at the end explains how to prepare a clean rerun.

### What Does `;` Mean?

- A `;` **outside string literals and comments** is the standard statement terminator.
- A `;` inside a string such as `SELECT 'a;b' AS text_value;` does not split the statement mid-string.
- Some clients/DBMSs have special batch or procedural block rules. For example, `GO` in SQL Server tools is a client-handled batch separator; `DELIMITER` in the MySQL CLI changes the delimiter when writing stored procedures or triggers. Do not put them into generic SQL files shared across DBMSs.

## 4. Saving a Sequence of Operations as an **SQL File**

A `.sql` file is a plain text file containing SQL; the extension alone does not make the file self-executable. You need a client to open and execute it.

For example, create `lab_execution.sql` in a text editor, saved as UTF-8, with the contents:

~~~sql
-- lab_execution.sql
-- Run only in the practice database and on the execution_lab table.

CREATE TABLE execution_lab (
    id INTEGER PRIMARY KEY,
    task_name VARCHAR(80) NOT NULL,
    task_status VARCHAR(12) NOT NULL
);

INSERT INTO execution_lab (id, task_name, task_status)
VALUES
    (101, 'Doc du lieu', 'TODO'),
    (102, 'Kiem tra ket qua', 'TODO');

-- View data before updating.
SELECT id, task_name, task_status
FROM execution_lab
ORDER BY id;

UPDATE execution_lab
SET task_status = 'DONE'
WHERE id = 101;

-- View data after updating.
SELECT id, task_name, task_status
FROM execution_lab
ORDER BY id;
~~~

The `--` syntax creates a single-line comment; `/* ... */` creates a block comment. Comments help others understand the purpose, preconditions, and expected results.

A good SQL file should have a descriptive filename, clear statement ordering, complete `;` terminators, comments at key steps, and no passwords. Before running, check the file path, target database, and whether the script is designed to be idempotent or run once.

### How to Run a File by Tool

| Tool | How to run `lab_execution.sql` |
| --- | --- |
| GUIs such as DBeaver, pgAdmin, MySQL Workbench | Open the file in the SQL Editor, verify the connection/database, and choose execute **entire script**; opening steps, shortcuts, and multi-result display depend on the tool. |
| Interactive PostgreSQL `psql` | `\i lab_execution.sql` |
| PostgreSQL from terminal | `psql -X -v ON_ERROR_STOP=1 -h localhost -U learner -d sql_lab -f lab_execution.sql` |
| Interactive MySQL CLI | `SOURCE lab_execution.sql;` |
| Interactive SQLite CLI | `.read lab_execution.sql` |

For example, with SQLite, you can open a practice database file (if it does not exist yet, SQLite usually creates a new file):

~~~text
sqlite3 practice.db
~~~

Then, at the `sqlite>` prompt:

~~~text
.read lab_execution.sql
~~~

Note: `.read` does **not** take a trailing semicolon because it is an SQLite CLI command. `psql`'s `\i` is likewise a client meta-command, not an SQL statement. `SOURCE` is a MySQL CLI command; in other SQL Editors, use the corresponding open/run file feature.

In a terminal using Bash or Windows Command Prompt, you can also pipe file contents via stdin, such as `mysql -u learner -p sql_lab < lab_execution.sql` or `sqlite3 practice.db < lab_execution.sql`. This `<` redirection syntax is **not supported in PowerShell 5.1 in the same way**; when using PowerShell, you can use the client's built-in file-reading command as shown above.

**File paths are relative to the machine running the client.** If the terminal is in a directory other than the one containing the file, change into the right directory or specify the full path. The database server does not automatically read a `.sql` file on your machine just because you type a filename.

### Why Does Running with `psql -f` Often Include `ON_ERROR_STOP`?

In `psql`, `-v ON_ERROR_STOP=1` tells it to stop processing the script when a statement raises an error. It helps detect failed runs in a terminal or automated tooling. However, **stopping on error does not mean automatically rolling back earlier statements that succeeded**; that depends on transaction mode. `-X` avoids loading the user's `psqlrc` startup config, making examples behave more consistently.

## 5. Do Multiple Statements Automatically Form One Transaction?

**Not by default.** A file containing 10 statements is 10 statements processed by the client according to how the tool and connection are configured. With autocommit enabled, successful changes may already be committed before a later statement hits an error. Fixing the error and rerunning from the top can then cause duplicate rows or table-already-exists errors.

If you want multiple data changes to succeed or be cancelled together, learn about transactions:

~~~sql
BEGIN;

UPDATE execution_lab
SET task_status = 'DONE'
WHERE id = 101;

UPDATE execution_lab
SET task_status = 'DONE'
WHERE id = 102;

COMMIT;
~~~

The example above uses syntax accepted by PostgreSQL and SQLite; in MySQL, you can start a transaction with `START TRANSACTION;`. `COMMIT` confirms changes; `ROLLBACK` cancels uncommitted changes within the transaction when supported by the DBMS and statement type. Do not run `COMMIT` if you intend to inspect and undo changes with `ROLLBACK`.

For example, when working manually:

~~~sql
BEGIN;
UPDATE execution_lab
SET task_status = 'TODO'
WHERE id = 101;

SELECT id, task_status
FROM execution_lab
WHERE id = 101;

ROLLBACK;
~~~

After `ROLLBACK`, the update to `TODO` in this example will no longer be saved. If you run another script while a transaction remains open, results may differ from expectations. Always check your tool's autocommit and transaction state.

**Limitation to remember:** not every DBMS and not every SQL statement type can be rolled back identically. For example, many DDL statements in MySQL trigger an implicit commit; PostgreSQL supports transactions for most DDL, though certain commands cannot run inside a transaction. SQLite, PostgreSQL, and MySQL also differ in storage engines, isolation, and transaction errors. Therefore, never assume that wrapping any SQL file in `BEGIN`/`COMMIT` automatically guarantees atomicity.

With PostgreSQL, if a script does not manage transactions itself and only contains commands allowed inside a transaction, you can use:

~~~text
psql -X -v ON_ERROR_STOP=1 --single-transaction -U learner -d sql_lab -f lab_execution.sql
~~~

The `--single-transaction` option tells `psql` to wrap executing the file in a single transaction. Do not apply this option blindly to files containing statements disallowed inside a transaction or files that already define their own transaction boundaries.

## 6. Reading Output Properly and Troubleshooting Execution Errors

When running one statement or a whole script, watch four kinds of information: which statement is running, the query result, affected row count, and error/transaction messages. A script can display reasonable `SELECT` results and still fail on a subsequent statement.

| Symptom | Common cause | How to check/resolve |
| --- | --- | --- |
| Only seeing one query's result despite multiple statements in the editor | **Run current statement** is selected, or the tool only shows one result set | Choose run script and check result tabs/logs |
| Tool keeps waiting without executing | Missing `;`, or unclosed quote or parenthesis | Check where the statement ends |
| `Table does not exist` or table name not found | `CREATE TABLE` not run yet, wrong database/schema, or typo in name | Verify connection, script order, and table name |
| `Already exists` / duplicate primary key error | Reran a script that creates tables or inserts fixed IDs | Check whether the script is meant to be rerun; clean up only the test data before rerunning |
| Syntax error even though the SQL looks valid | Using syntax from another DBMS or putting a client meta-command in an SQL Editor | Check the SQL dialect and whether the command is SQL or client-specific |
| Some statements succeed while a later one fails | Script is not running in a single transaction or the client did not stop on error | Inspect per-statement logs and check what data was already committed |
| Running a file reports file not found | Relative path is resolved from the client's working directory or the file is unsaved | Check current working directory and full path |
| Vietnamese characters display incorrectly | File, client, or connection encodings do not match | Save as UTF-8 and check tool/database encoding settings |

With `UPDATE` and `DELETE`, always check the `WHERE` clause before running. For example:

~~~sql
-- Only update one row in the practice table.
UPDATE execution_lab
SET task_status = 'DONE'
WHERE id = 101;
~~~

Omitting `WHERE` updates **every** row in the table. In environments with important data, test with `SELECT ... WHERE ...` first to verify the exact target rows before modifying them.

## 7. Self-Verifiable Practice Exercise

The goal is to see all three modes clearly: running one statement, running multiple statements, and running a file.

### Step 1 — Run a Single Statement

Connect to your practice database and run:

~~~sql
SELECT 'Ket noi OK' AS trang_thai;
~~~

Expected result: one row containing `Ket noi OK`. If it fails to run, resolve connectivity before moving on to multi-statement exercises.

### Step 2 — Run Two Statements in the Editor

Enter:

~~~sql
SELECT 100 AS lan_1;
SELECT 200 AS lan_2;
~~~

First, place the cursor on the first statement and use **Run current statement**: verify that only `100` appears. Second, use **Run entire script**: check the log or result sets to confirm both `100` and `200` ran. This lets you identify the difference between the two buttons in your specific tool.

### Step 3 — Run a `.sql` File

Save the code from section 4 as `lab_execution.sql` and run it using one of the methods in the tool table. On the first run, the practice database **must not have an `execution_lab` table** from an earlier attempt. Only if you are certain that table was created by this lab and holds no data you need to keep, you can drop that specific table before rerunning:

~~~sql
DROP TABLE IF EXISTS execution_lab;
~~~

`DROP TABLE` deletes the table and its data; never use it on tables outside this lab's scope. Once you have verified the test environment, run the entire file once.

`SELECT` result before `UPDATE`:

| id | task_name | task_status |
| ---: | --- | --- |
| 101 | Doc du lieu | TODO |
| 102 | Kiem tra ket qua | TODO |

`SELECT` result after `UPDATE`:

| id | task_name | task_status |
| ---: | --- | --- |
| 101 | Doc du lieu | DONE |
| 102 | Kiem tra ket qua | TODO |

If your tool only displays the final result set, run the following query separately to confirm the data state in the database:

~~~sql
SELECT id, task_name, task_status
FROM execution_lab
ORDER BY id;
~~~

### Step 4 — Trigger a Controlled Error

In the test database, after running the file above successfully, try:

~~~sql
INSERT INTO execution_lab (id, task_name, task_status)
VALUES (101, 'Dong trung ID', 'TODO');
~~~

Expected result: a **duplicate primary key** error, because ID `101` already exists. Observe the tool's error message, then run `SELECT` to confirm no new row with ID `101` was added. Do not disable the primary key constraint to "fix" this error: the constraint is working as intended.

## 8. Choosing the Right Execution Mode for Your Goal

| Need | Suitable approach | Points to watch |
| --- | --- | --- |
| Quickly test one calculation or query | Run a single statement | Select the right SQL snippet, inspect a single result set |
| Test a sequence: create table → insert data → query | Run multiple statements in an editor | Execution order and Run statement vs. Run script mode |
| Save an exercise to share or reproduce later | Save a `.sql` file | File path, encoding, target database, rerunnability |
| Run multiple statements with related data changes | Use a transaction when supported by the DBMS | Autocommit, rollback, and DBMS DDL limitations |
| Run a file from a terminal or automated workflow | Use a CLI like `psql -f` or equivalent file-read command | Exit codes, error messages, stop-on-error option |

The key takeaways are: **a single statement** is ideal for observing an isolated effect; **multiple statements** require controlling order and how the tool displays results; **an SQL file** lets you store and rerun a workflow. Before every run, confirm **the right connection, the right statements to run, the right initial data state, and the right transaction expectations**.
