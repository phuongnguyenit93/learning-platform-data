# Reading Result Tables, Rows Affected, and Error Messages in SQL

When practicing SQL, writing the statement is only the first step. The next step is **reading the database management system's response accurately**: what the result table is showing, what "3 rows affected" means, and where to start investigating when an error appears.

An SQL tool (such as PostgreSQL's query window, pgAdmin, DBeaver, MySQL Workbench, or an online SQL learning interface) usually displays multiple types of information at once:

- **Result grid / result set**: the columns and rows returned when querying data.
- **Rows affected / row count**: the number of records affected by a write operation, depending on the DBMS and statement type.
- **Execution messages / status**: whether the statement succeeded or failed, execution time, number of rows returned, warnings, or transaction status.
- **Error / diagnostic messages**: error category, position, related object, and error code if provided.

This lesson uses **PostgreSQL** to demonstrate runnable statements. The principles for reading results apply to SQL in general, though message wording, affected-row counting rules, error codes, and UI layout vary across PostgreSQL, MySQL, SQL Server, Oracle, SQLite, and different client applications.

## 1. A Single SQL Statement Can Produce Multiple Types of Feedback

Distinguish three questions:

| Question | Where to look | Example |
|---|---|---|
| **What data did the database return?** | Results / Data / Result Grid tab | Table of names and scores for 3 students |
| **How many rows did the statement affect?** | Status / Messages / status bar | `UPDATE 1`, "1 row affected" |
| **Did the statement execute successfully?** | Messages / Error / execution log | "Query completed", `ERROR: ...` |

Not every statement produces all three types of information:

- `SELECT` typically returns a **result table**; it may include a returned row count and execution time.
- `INSERT`, `UPDATE`, and `DELETE` typically report **rows affected**. If you use PostgreSQL's `RETURNING` clause, they can also return a result table.
- `CREATE TABLE`, `ALTER TABLE`, and `DROP TABLE` usually report only a **completion status** or DDL notice, not a data grid.
- An invalid statement may produce only an **error message**, with no valid command output.

For example, "Query executed successfully" confirms that the statement was processed without a reported error. It **does not prove by itself** that any records were inserted, updated, or deleted. To know the actual impact, read the row count and inspect the data or transaction state as needed.

~~~mermaid
flowchart TD
    A["Execute SQL statement"] --> B{"Error?"}
    B -->|Yes| E["Read error message, error code, position, details"]
    B -->|No| C{"Statement type?"}
    C -->|SELECT| D["Inspect columns, rows, NULL values, returned row count"]
    C -->|INSERT / UPDATE / DELETE| F["Read rows affected; check RETURNING if present"]
    C -->|DDL / transaction| G["Read status and messages"]
    D --> H["Compare against query goal"]
    F --> H
    G --> H
    E --> I["Fix root cause and rerun appropriately"]
~~~

## 2. Preparing a Safe Practice Environment

We will use a temporary table so we do not affect operational data. In PostgreSQL, a `TEMP TABLE` exists for the **current connection session**. Run the statements within the **same connection/session**; if your tool opens a new connection, the temporary table will no longer be visible. If you are working in an SQL learning environment that does not support temporary tables, you can create a regular table in a test database and clean it up afterward.

### 2.1. Creating the Table and Sample Data

Execute the following two statements in order:

~~~sql
CREATE TEMP TABLE doc_ket_qua_demo (
    id INTEGER PRIMARY KEY,
    ten VARCHAR(50) NOT NULL,
    diem INTEGER NOT NULL CHECK (diem BETWEEN 0 AND 100),
    ghi_chu TEXT
);

INSERT INTO doc_ket_qua_demo (id, ten, diem, ghi_chu)
VALUES
    (1, 'An',   80, NULL),
    (2, 'Bình',  0,  ''),
    (3, 'Chi',  90, 'Cần ôn thêm');
~~~

If successful, PostgreSQL responds with output similar to:

~~~text
CREATE TABLE
INSERT 0 3
~~~

Here, `INSERT 0 3` is PostgreSQL's **command tag**: the last number indicates **3 rows inserted**; the `0` in the middle is a historical OID field and **does not mean 0 rows were inserted**. Many graphical tools summarize this as "3 rows affected" or "3 rows inserted."

For `CREATE TABLE`, the "CREATE TABLE" message confirms the table was created successfully. It does not say how many rows the table contains. Before running `INSERT`, a newly created table is empty.

### 2.2. Inspecting the Table with SELECT

~~~sql
SELECT id, ten, diem, ghi_chu
FROM doc_ket_qua_demo
ORDER BY id;
~~~

Expected result table:

| id | ten | diem | ghi_chu |
|---:|---|---:|---|
| 1 | An | 80 | NULL |
| 2 | Bình | 0 | '' (empty string) |
| 3 | Chi | 90 | Cần ôn thêm |

Tools may display `NULL` as the text `NULL`, a blank cell, or a custom symbol. The value `''` can also appear as a blank cell, yet **NULL and an empty string are not the same**. Bình's `diem` column holds the **number 0**, which is also distinct from NULL.

`ORDER BY id` makes the output order deterministic. **Without `ORDER BY`, SQL does not guarantee row order**, even if an interface happens to display rows in insertion order.

## 3. Reading a SELECT Result Table

A result grid must be interpreted across **columns, rows, and values**, not just by glancing at the row count at the bottom of the window.

### 3.1. Columns Show Which Data Is Being Selected

~~~sql
SELECT
    ten AS hoc_vien,
    diem AS diem_hien_tai
FROM doc_ket_qua_demo
ORDER BY diem DESC, id;
~~~

| hoc_vien | diem_hien_tai |
|---|---:|
| Chi | 90 |
| An | 80 |
| Bình | 0 |

`AS` renames **columns in the query result**, not the actual column names in the table. So if you see `hoc_vien` instead of `ten`, check the `SELECT` column list before assuming the table schema changed.

When joining multiple tables, columns may share names like `id` or `name`. Assign clear aliases such as `khach_hang_id` and `don_hang_id` to make results easier to read.

### 3.2. Each Row Represents One Record or One Result Combination

~~~sql
SELECT id, ten
FROM doc_ket_qua_demo
WHERE diem >= 80
ORDER BY id;
~~~

The result has two rows: An and Chi. One row in the result grid here corresponds to **one record matching the condition**. With `JOIN`, `GROUP BY`, or aggregate expressions, one row can represent **a group** or **a combination of multiple records**.

For instance, the query below returns **one row** with the value `3`:

~~~sql
SELECT COUNT(*) AS tong_so_hoc_vien
FROM doc_ket_qua_demo;
~~~

| tong_so_hoc_vien |
|---:|
| 3 |

Common pitfall: the result grid has **1 row**, while the computed value counts **3 records**. Thus, "1 row returned" in the UI does not contradict `COUNT(*) = 3`.

### 3.3. A SELECT Returning Zero Rows Can Still Succeed

~~~sql
SELECT id, ten
FROM doc_ket_qua_demo
WHERE diem > 100;
~~~

Because the constraint only allows scores from 0 to 100, no rows satisfy the condition. Tools typically display the column headers with **0 rows**, "No rows returned", "Empty result set", or an empty grid.

This is **not an SQL error**. The statement is valid and ran cleanly; there simply is no matching data. By contrast:

~~~sql
SELECT COUNT(*) AS so_hoc_vien_diem_tren_100
FROM doc_ket_qua_demo
WHERE diem > 100;
~~~

returns **one row** containing `0`. These two results answer two different questions: the list of matching records versus the count of matching records.

### 3.4. Reading NULL, Empty Strings, and Data Types

To see the difference clearly:

~~~sql
SELECT
    id,
    ten,
    ghi_chu,
    ghi_chu IS NULL AS la_null,
    ghi_chu = '' AS la_chuoi_rong
FROM doc_ket_qua_demo
ORDER BY id;
~~~

| id | ten | ghi_chu | la_null | la_chuoi_rong |
|---:|---|---|---|---|
| 1 | An | NULL | true | NULL |
| 2 | Bình | '' | false | true |
| 3 | Chi | Cần ôn thêm | false | false |

In SQL, ordinary comparisons with NULL can evaluate to the logical value **UNKNOWN**, which interfaces typically render as NULL. To test for NULL, you must use `IS NULL` or `IS NOT NULL`, never `= NULL`.

Depending on the software, results may also automatically format dates, times, decimals, Unicode characters, or Booleans. Whenever a value looks unusual, distinguish the **actual value stored in the database** from **how the UI formats or truncates it for display**.

### 3.5. Visible Rows Are Not Necessarily All Rows in the Table

Some SQL clients only fetch the first page, such as 200 or 500 rows, and load more as you scroll. These four numbers are distinct:

- **Actual rows in the table**: measurable with `SELECT COUNT(*) FROM ten_bang` when needed.
- **Rows matching the query conditions**: depends on `WHERE`, `JOIN`, `GROUP BY`, `DISTINCT`, etc.
- **Rows returned by the query**: may be capped by `LIMIT`/`FETCH`.
- **Rows fetched/displayed by the UI**: may be capped by client-side pagination.

For example:

~~~sql
SELECT id, ten
FROM doc_ket_qua_demo
ORDER BY id
LIMIT 2;
~~~

returns 2 rows, even though the sample table has 3 rows. Because `LIMIT 2` is present, you cannot conclude the table only contains 2 records. If your UI paginates results, check labels like "fetched", "visible", "total", or result-limit settings before drawing conclusions.

### 3.6. Reading Properly When There Are Multiple SELECTs or Result Sets

If you run a multi-statement script:

~~~sql
SELECT COUNT(*) AS tong_so FROM doc_ket_qua_demo;

SELECT ten, diem
FROM doc_ket_qua_demo
ORDER BY id;
~~~

some tools open **two result tabs**; others show only the last result or maintain a per-statement history table. Always check **which statement/tab is currently selected** before evaluating the data.

If you highlight only a portion of SQL and press run, many clients execute only the selection. The row count and result table reflect **what actually ran**, not necessarily all the text visible in the editor.

## 4. Reading Rows Affected

"Rows affected" is normally associated with data-modifying operations:

| Statement | Question the row count answers |
|---|---|
| `INSERT` | How many rows were inserted into the target table? |
| `UPDATE` | How many rows belonged to the updated set according to the DBMS's counting rule? |
| `DELETE` | How many rows were deleted by the statement? |
| `MERGE` / UPSERT | How many rows were inserted or affected across branches, depending on DBMS reporting? |
| `SELECT` | Primarily returns data; "rows returned/fetched" is not the number of modified records |
| `CREATE TABLE` | Typically returns DDL status, not an "updated rows" count like UPDATE |

**Distinguish "rows returned" from "rows affected."** A `SELECT` returning 3 rows does not modify those 3 rows; conversely, an `UPDATE` statement can affect 3 rows without returning any result table.

### 4.1. INSERT: How Many Rows Were Added?

The sample-data `INSERT` created 3 rows and may report:

~~~text
INSERT 0 3
-- Or: 3 rows affected
~~~

If using PostgreSQL's conflict-ignoring clause, the statement can succeed without adding any row:

~~~sql
INSERT INTO doc_ket_qua_demo (id, ten, diem)
VALUES (1, 'An khác', 75)
ON CONFLICT (id) DO NOTHING;
~~~

Because `id = 1` already exists, PostgreSQL responds `INSERT 0 0`. That means **0 rows inserted**, not a failure. `ON CONFLICT` is PostgreSQL syntax; other systems have different UPSERT syntaxes.

### 4.2. UPDATE: How Many Rows Were Updated?

~~~sql
UPDATE doc_ket_qua_demo
SET diem = 85
WHERE id = 1;
~~~

PostgreSQL message:

~~~text
UPDATE 1
~~~

One row matched the condition and was updated. Read it back to see the **new value**:

~~~sql
SELECT id, ten, diem
FROM doc_ket_qua_demo
WHERE id = 1;
~~~

| id | ten | diem |
|---:|---|---:|
| 1 | An | 85 |

For comparison, the following statement is valid yet matches no rows:

~~~sql
UPDATE doc_ket_qua_demo
SET diem = 70
WHERE id = 999;
~~~

The message `UPDATE 0` means **no rows were updated**, not a syntax error. Check the `WHERE` clause, actual data, and `JOIN` conditions (if the `UPDATE` joins tables).

A subtle point: in PostgreSQL, `UPDATE` also counts matched rows whose new value **equals the existing value**:

~~~sql
UPDATE doc_ket_qua_demo
SET diem = diem
WHERE id = 1;
-- PostgreSQL: UPDATE 1
~~~

Therefore, row count **is not proof of how many business values actually changed**. MySQL can distinguish "Rows matched" from "Changed," depending on client and connection settings. Always read the exact label your tool reports.

### 4.3. DELETE: How Many Rows Were Deleted?

~~~sql
DELETE FROM doc_ket_qua_demo
WHERE id = 2;
~~~

Message:

~~~text
DELETE 1
~~~

Bình's record was deleted. Verification query:

~~~sql
SELECT id, ten, diem
FROM doc_ket_qua_demo
ORDER BY id;
~~~

| id | ten | diem |
|---:|---|---:|
| 1 | An | 85 |
| 3 | Chi | 90 |

If `DELETE` reports 0, no matching rows remain. **Omitting `WHERE` in UPDATE/DELETE can affect the entire table**; on real tables, verify conditions and target scope before running.

### 4.4. RETURNING: Write Statements Can Also Produce a Table

PostgreSQL lets you inspect updated records directly:

~~~sql
UPDATE doc_ket_qua_demo
SET diem = 88
WHERE id = 3
RETURNING id, ten, diem;
~~~

This statement updates one row and simultaneously returns a table:

| id | ten | diem |
|---:|---|---:|
| 3 | Chi | 88 |

The tool may show both a result grid and an `UPDATE 1` message. The one-row table here is the **RETURNING data**, while `UPDATE 1` is the **updated row count**; although both equal 1 in this example, the two pieces of information serve different purposes.

`RETURNING` is also useful for `INSERT` and `DELETE` in PostgreSQL. Support or syntax in other DBMSs may differ.

### 4.5. Row Count Has Semantic Limits

Do not assume row count equals "total changes across the entire database." For example, a `DELETE` on a parent table may trigger cascading foreign key deletes or fire triggers. The main statement's message **does not necessarily itemize every indirect change**. Likewise, an error-free update does not mean it has been `COMMIT`ted: the transaction can still be `ROLLBACK`ed.

The accurate reading is: "The tool reports the number of rows affected **according to this statement's and DBMS's counting rules**," followed by verifying the expected outcome.

## 5. Reading Status Messages, Timing, and Warnings

A Messages/Output pane often shows content like:

~~~text
CREATE TABLE
INSERT 0 3
SELECT 2
UPDATE 1
DELETE 1
Query executed successfully. Execution time: 12 ms.
~~~

This is an **example of how some clients summarize output**, not a mandatory universal format. For instance, `psql` normally prints data rows followed by `(2 rows)` instead of showing a "SELECT 2" command tag as some APIs do; graphical tools may combine server execution time with client data-loading time.

When reading status output, watch for:

- **Success**: the command was accepted by the server, though you still need the row count or grid to understand its effect.
- **Execution time**: may include server processing, network transfer, and client rendering/loading; not all tools measure the same interval.
- **Warnings (warning/notice)**: can convey important details even when the statement completes; read details if available.
- **Multiple statements**: each statement can produce its own message; the final line does not summarize earlier statements.
- **COMMIT/ROLLBACK**: transaction messages determine whether changes are persisted or undone.

For `CREATE TABLE` and other DDL commands, never interpret "0 rows affected" as "table creation failed." Check the DDL completion status or query system catalogs when verifying whether an object exists.

## 6. Reading Error Messages Structurally

A helpful error message contains far more facts than a red line of text. For example, attempting to re-insert primary key `id = 1`:

~~~sql
-- Run individually to observe the error, not inside a long transaction.
INSERT INTO doc_ket_qua_demo (id, ten, diem)
VALUES (1, 'An trùng', 75);
~~~

PostgreSQL reports something like:

~~~text
ERROR: duplicate key value violates unique constraint "doc_ket_qua_demo_pkey"
DETAIL: Key (id)=(1) already exists.
SQLSTATE: 23505
~~~

The `SQLSTATE: 23505` line shows the PostgreSQL error code **if the client displays SQLSTATE**. `psql` does not always print this code by default; GUIs or "verbose errors" settings may display it.

Break the message into parts:

| Component | Example | How to interpret |
|---|---|---|
| Error type / message | `duplicate key value violates unique constraint` | Uniqueness rule violated |
| Object/constraint name | `doc_ket_qua_demo_pkey` | Exact constraint that failed |
| Detail | `Key (id)=(1) already exists` | Specific conflicting data value |
| SQLSTATE / error code | `23505` | Classification code, useful for looking up docs |
| Line/column position | `LINE 2`, `Position: 17` | Location flagged by server or client, especially helpful for syntax errors |

Error messages do not always include every field above; some clients show only a summary while full details sit behind a "Details", "Show error", "Log" button, or Output pane.

### 6.1. Syntax Errors: Invalid SQL Grammar

~~~sql
SELEC id, ten FROM doc_ket_qua_demo;
~~~

In PostgreSQL, the error looks like:

~~~text
ERROR: syntax error at or near "SELEC"
SQLSTATE: 42601
~~~

How to fix: look for misspelled keywords, missing commas, parentheses, quotes, or misplaced clauses. The reported position is **where the parser detected the issue**; sometimes the real mistake starts right before that position.

### 6.2. Table or Column Not Found Errors

~~~sql
SELECT * FROM bang_khong_ton_tai;
~~~

Example message:

~~~text
ERROR: relation "bang_khong_ton_tai" does not exist
SQLSTATE: 42P01
~~~

Check the table name, schema, whether quotes affected case sensitivity, the connected database, and the session. In this lesson, **a temporary table disappears once the connection session ends**; opening a new tab that uses a separate connection can trigger this error even after creating the table earlier.

Similarly, column-not-found errors usually stem from a misspelled column name, a wrong alias, or referencing a column absent from the active table. Do not immediately create a new table/column before verifying your connection and schema first.

### 6.3. Constraint Violation Errors

The sample table has the constraint `diem BETWEEN 0 AND 100`:

~~~sql
INSERT INTO doc_ket_qua_demo (id, ten, diem)
VALUES (4, 'Dũng', 150);
~~~

PostgreSQL reports a `CHECK` violation, typically SQLSTATE `23514`. The `id = 4` row **is not inserted** by this failed statement.

Another example:

~~~sql
INSERT INTO doc_ket_qua_demo (id, ten, diem)
VALUES (5, NULL, 70);
~~~

The `ten` column is defined as `NOT NULL`, so the statement is rejected (SQLSTATE `23502` in PostgreSQL). Other common constraints are `FOREIGN KEY` (SQLSTATE `23503` in PostgreSQL) and `UNIQUE` (SQLSTATE `23505`).

When encountering these errors, do not "fix" them by immediately dropping the constraint. Inspect the input data and table rules: the constraint may be doing its job by blocking invalid data.

### 6.4. Data Type or Conversion Errors

~~~sql
SELECT CAST('khong-phai-so' AS INTEGER);
~~~

The server cannot convert this string into an integer; PostgreSQL typically returns SQLSTATE `22P02` (invalid text representation). Read the value being converted, the target data type, and the expression location. Mismatched decimal separators, date/month formats, or string formats in imported files can also cause conversion errors.

### 6.5. Permission, Connection, and Resource Limit Errors

Not all errors come from syntax:

| Error category | Possible symptoms | First things to check |
|---|---|---|
| Missing privileges | "permission denied" | Active login user, SELECT/INSERT/UPDATE/DELETE privileges on the object |
| Connection issues | "connection refused", "database does not exist" | Host, port, database name, service status, and network |
| Timeouts | "statement timeout", "query cancelled" | Whether the query was too slow, user-cancelled, or hit a time limit |
| Deadlocks / locks | "deadlock detected", "lock timeout" | Concurrent transactions competing for data, operation ordering, and lock duration |
| Aborted transaction state | "current transaction is aborted" | An earlier statement in the same transaction failed |

Each of these errors requires different handling. Before retrying a write statement, verify whether the previous attempt was actually rejected or succeeded while the client merely lost connectivity receiving the response. Retrying an `INSERT` without duplicate protection can produce duplicate data or primary key errors.

### 6.6. Do Not Read Only the Last Error Line

One error can trigger a cascade of subsequent errors. For example, when running multiple statements inside a PostgreSQL transaction, if the first fails a constraint check, every following statement reports that the transaction is aborted. In that situation, "current transaction is aborted" is a **consequence**, while the earlier constraint error is the **root cause**. Always read the log starting from the first failure in the sequence.

## 7. Transactions: Rows Affected Does Not Mean Permanently Saved

An `UPDATE 1` statement can succeed and still be undone if it runs inside a transaction that is never `COMMIT`ted.

After the examples in section 4, An's score is 85. Run the following statements sequentially in the **same connection**, with no other transaction open:

~~~sql
BEGIN;

UPDATE doc_ket_qua_demo
SET diem = 60
WHERE id = 1;

SELECT id, ten, diem
FROM doc_ket_qua_demo
WHERE id = 1;

ROLLBACK;

SELECT id, ten, diem
FROM doc_ket_qua_demo
WHERE id = 1;
~~~

Step-by-step response:

1. `BEGIN`: starts a transaction.
2. `UPDATE 1`: updates one row **inside the current transaction**.
3. First `SELECT`: shows `An | 60`, because the same transaction sees its own uncommitted change.
4. `ROLLBACK`: undoes the uncommitted change.
5. Final `SELECT`: shows `An | 85`.

Reading the row count while ignoring `ROLLBACK` leads to the false conclusion that 60 was permanently saved. Use `COMMIT` to persist valid changes; use `ROLLBACK` to discard them.

SQL clients may enable **autocommit** by default (each successful statement commits immediately) or require manual commits. Check your connection mode; if using manual transactions, carefully inspect the client's "pending transaction", "Commit", and "Rollback" status before closing the session.

### 7.1. What Happens When an Error Occurs Inside a Transaction?

In PostgreSQL, an SQL error typically puts the active transaction into an **aborted** state. Subsequent statements continue failing until you `ROLLBACK` (or roll back to an appropriate savepoint).

~~~sql
BEGIN;

-- Intentional error: id = 1 already exists.
INSERT INTO doc_ket_qua_demo (id, ten, diem)
VALUES (1, 'Trùng khóa', 50);

-- If you keep running inside the same transaction, even SELECT reports:
-- current transaction is aborted, commands ignored until end of transaction block

ROLLBACK;
~~~

Once a statement fails inside a transaction, resolve the transaction state before retrying. Testing multiple error examples inside a single large script can make you mistake a later aborted-transaction symptom for a new error.

## 8. A Practical Workflow for Reading SQL Output

Right after clicking Run/Execute, follow this sequence:

**Step 1 — Identify which statement actually ran.** Check the selected SQL snippet, current statement, connection/database, and active result tab. For multi-statement scripts, confirm whether the tool ran one statement or the entire script.

**Step 2 — Determine whether an error occurred.** If there is a red indicator or failure notice, open the details and locate the **first root error**, object, position, and SQLSTATE. Do not draw conclusions from an old result grid still visible on screen.

**Step 3 — If it is a SELECT, read the grid.** Verify column names, data types, returned row count, NULLs, filter conditions, sorting, and pagination. Compare against the question the query was meant to answer.

**Step 4 — If it is an INSERT/UPDATE/DELETE, read rows affected.** "0 rows affected" may be a valid yet surprising outcome; check `WHERE` and constraints. For data-modifying commands, selectively re-read the affected rows or use `RETURNING` when supported.

**Step 5 — Check the transaction state.** Were the changes committed, pending commit, or rolled back? Distinguish statement-level feedback from final persisted state.

**Step 6 — Record practice evidence.** For an exercise, save the SQL statement, key result table or message, row count, and a brief explanation. A screenshot showing only "Success" is usually not enough to prove the data outcome.

Example log note:

~~~text
Goal: increase An's score from 80 to 85
SQL: UPDATE doc_ket_qua_demo SET diem = 85 WHERE id = 1;
Status: succeeded
Rows affected: 1
SELECT check: id=1, ten='An', diem=85
Transaction: committed (if client uses autocommit)
~~~

If the command ran inside an uncommitted transaction, explicitly write "uncommitted" rather than claiming the data is durably saved.

## 9. Commonly Misinterpreted Situations

| What you observe | Common wrong conclusion | Correct interpretation / check |
|---|---|---|
| SELECT reports "3 rows" | 3 rows were updated | These are 3 **result rows returned** |
| SELECT shows an empty table | SQL had an error | The query may have succeeded with no rows matching `WHERE` |
| `COUNT(*)` returns 0 | SELECT returned 0 rows | An aggregate SELECT normally returns **1 row with value 0** |
| UPDATE reports 0 rows affected | UPDATE failed with an error | No rows matched, or DBMS counting rules produced 0 |
| UPDATE reports 1 | The value definitely changed | It may have been set to the same value; check contents and DBMS counting rules |
| INSERT reports `INSERT 0 3` | 0 rows were added | In PostgreSQL, the final number means **3 rows inserted** |
| Result grid shows only 100 rows | The table has exactly 100 rows | The client may only fetch/display the first page |
| Notes cell looks blank | The value is definitely NULL | It might be an empty string or client-specific rendering |
| A SELECT just showed the new value | Saved permanently | It might still be inside an uncommitted transaction that gets rolled back |
| Error "relation does not exist" on TEMP TABLE | Must create a regular table | You may have switched connections, losing the temporary table |
| Multiple consecutive errors in a transaction | Every statement was independently invalid | One initial error likely put the transaction into an aborted state |
| DDL reports 0 rows affected | CREATE TABLE failed | DDL is judged by object creation status, not UPDATE-style row counts |

## 10. Practice Exercises and Solutions

The exercises below assume you have run through the end of section 7 and are using the exact session containing the temporary table. At that point, two rows remain:

| id | ten | diem | ghi_chu |
|---:|---|---:|---|
| 1 | An | 85 | NULL |
| 3 | Chi | 88 | Cần ôn thêm |

If you disconnected or modified the data differently, recreate the temporary table in a new session and adjust the sample rows to match the state above before comparing answers.

### Exercise 1. Distinguish Returned Row Count from Total Record Count

Predict the number of rows displayed by these two statements:

~~~sql
SELECT id
FROM doc_ket_qua_demo
WHERE diem > 90;

SELECT COUNT(*) AS so_hang
FROM doc_ket_qua_demo
WHERE diem > 90;
~~~

**Answer:** The first query returns **0 rows**, while the second returns **1 row with value 0**. Both statements are valid and do not alter the table.

### Exercise 2. Predict Rows Affected

~~~sql
UPDATE doc_ket_qua_demo
SET diem = 95
WHERE id IN (1, 3);
~~~

**Answer:** PostgreSQL reports `UPDATE 2`. Both rows match the condition; reading back `SELECT id, diem FROM doc_ket_qua_demo ORDER BY id` shows both An's and Chi's scores are 95. With autocommit enabled, the change commits immediately; in a manual transaction, you must account for `COMMIT`/`ROLLBACK`.

### Exercise 3. Identify a Constraint Violation

~~~sql
INSERT INTO doc_ket_qua_demo (id, ten, diem)
VALUES (4, 'Dũng', -5);
~~~

**Answer:** The statement is rejected because `diem` violates `CHECK (diem BETWEEN 0 AND 100)`. The outcome is not "inserted 1 row with score -5"; it is an **error**, not a successful INSERT. Read the DETAIL/constraint portion of the message instead of ignoring the error.

### Exercise 4. Distinguish a Syntax Error from an Empty Result

Examine both cases:

~~~sql
-- Case A:
SELECT ten FROM doc_ket_qua_demo WHERE id = 999;

-- Case B (misspelled keyword):
SELEC ten FROM doc_ket_qua_demo WHERE id = 1;
~~~

**Answer:** Case A executes successfully and returns **0 rows**; Case B causes a **syntax error**. You must inspect execution status rather than relying solely on "no name appeared in the result grid."

### Exercise 5. Self-Evaluate Evidence After DELETE

If you run:

~~~sql
BEGIN;
DELETE FROM doc_ket_qua_demo WHERE id = 1;
ROLLBACK;
~~~

you see the message `DELETE 1`. Question: "After the transaction finishes, is An still in the table?"

**Answer:** **Yes.** `DELETE 1` confirms one row was deleted **within the transaction**, yet `ROLLBACK` undid that operation. Reading back with `SELECT` after the rollback still finds An; this is a classic example of why you must never infer final data state solely from rows-affected messages.

## 11. Checklist When Reading SQL Output

SQL feedback only makes sense in the **context of the statement that just ran**.

- For `SELECT`, check **columns, rows, values, and returned row count**; remember to distinguish an empty grid, NULL, and zero.
- For `INSERT`, `UPDATE`, and `DELETE`, read **rows affected**, then compare against your filter conditions and target records.
- For `CREATE TABLE` or other DDL, read the **completion message and inspect the created/altered object**.
- On error, identify the **root error, message, constraint, position, and error code** before rerunning.
- When using transactions, distinguish **executed statements** from **committed changes**.

This habit helps you verify whether an SQL query actually answered the question, understand why "0 rows affected" can be completely valid, and diagnose issues much faster when working with databases.
