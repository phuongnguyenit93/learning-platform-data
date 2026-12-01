# Configuring Time Zones, Character Encoding, and Autocommit Mode

A reliable SQL practice environment requires more than just a connection to a database. Before creating tables, inserting rows, and testing data-modifying statements, you should know how the DBMS **interprets time**, **reads/writes characters**, and **commits transactions**. These three settings can cause two people running the exact same SQL to see different timestamps, garbled Vietnamese characters, or data saved permanently right after a quick test.

This lesson explains how to understand, verify, and configure these three settings in a **Database SQL practice environment**. The primary hands-on examples use **PostgreSQL with `psql`**; the final section compares MySQL and SQLite so you do not confuse syntax or behavior across DBMSs.

## 1. What Do These Three Configuration Groups Control?

| Group | Question to answer | Easily observable impact |
|---|---|---|
| **Time zone** | Which region is used to interpret and display date-time values? | One instant displays as `09:00 +07` in Vietnam but `02:00 +00` in UTC |
| **Character encoding** | As what bytes do text strings travel from file, application, and connection to the database? | `Nguyễn` displays accurately or turns into garbled characters |
| **Autocommit** | After each data-modifying statement, is the result automatically `COMMIT`ted or does it require manual confirmation? | `ROLLBACK` can still undo the change, or the operation was already committed |

These configuration groups have **different scopes**:

```text
Machine / SQL file / editor
        │  characters in file, OS time zone
        ▼
Application / driver / SQL tool
        │  client encoding, autocommit, connection
        ▼
Connection session (database session)
        │  session time zone, session parameters
        ▼
Database
           encoding set at DB creation, collation, data storage
```

Changing a setting on **one connection session** does not automatically change all other sessions, nor does it reconfigure the entire server. When using a management tool with multiple tabs, each tab may use a separate connection. Therefore, always **check directly on the connection running your exercise**.

## 2. Time Zones: Distinguishing an Instant from Display Wall-Clock Time

### 2.1. Three Concepts to Keep Separate

1. **Instant**: a specific point on the timeline; representable in UTC.
2. **Local date-time**: calendar date and clock time at a location, such as `2026-07-15 09:00` in Ho Chi Minh City.
3. **Time zone**: the rule mapping between an instant and local wall-clock time. An IANA region name, such as `Asia/Ho_Chi_Minh`, captures a region's rules; an offset like `+07:00` only describes the UTC offset at a given moment.

In the July 15, 2026 example:

```text
2026-07-15 02:00:00+00  (UTC)
                │ same instant in time
                ▼
2026-07-15 09:00:00+07  (Asia/Ho_Chi_Minh)
```

Do not equate the **server time zone**, **application time zone**, **SQL session time zone**, and **report reader's desired time zone**. Each can be configured independently.

For systems operating across multiple regions, storing an unambiguous point on the timeline and converting to the user's time zone on display generally prevents confusion. However, data like "the store opens at 08:00 daily" represents *local calendar wall time*, not necessarily a fixed UTC instant.

### 2.2. PostgreSQL: Checking and Changing the Session Time Zone

In `psql` or an SQL editor connected to PostgreSQL:

```sql
-- Check the connection's current setting.
SHOW TIME ZONE;

-- Set Vietnam time zone for the current session.
SET TIME ZONE 'Asia/Ho_Chi_Minh';

-- Verify again.
SHOW TIME ZONE;

-- View current timestamp according to the active session.
SELECT CURRENT_TIMESTAMP AS current_time_in_session;
```

After `SET TIME ZONE`, PostgreSQL uses that time zone when **displaying and interpreting time-zone-aware expressions**. The statement does not bulk-convert stored values and does not change the time zone of other connected users.

You can choose UTC for exercises:

```sql
SET TIME ZONE 'UTC';
SHOW TIME ZONE;
```

To revert to the default configuration applying to the session, run:

```sql
RESET TIME ZONE;
```

`SET` affects only the current connection; when disconnecting and reconnecting, settings are loaded from the database, role, or server defaults. If a learning account truly needs a custom default, an administrator can configure parameters for the role/database, for example:

```sql
-- Administrative example; requires an existing role/database and proper privileges.
ALTER ROLE lab_user IN DATABASE sql_lab
SET TIME ZONE 'Asia/Ho_Chi_Minh';
```

The `ALTER ROLE` statement above is for environment administrators; in ordinary practice sessions, **session-level `SET TIME ZONE`** is sufficient and avoids affecting others.

### 2.3. `TIMESTAMP` and `TIMESTAMPTZ` Do Not Mean the Same Thing

PostgreSQL provides two common types:

| Type | Meaning | Effect of `SET TIME ZONE` |
|---|---|---|
| `TIMESTAMP WITHOUT TIME ZONE` (short form `TIMESTAMP`) | Calendar date and clock time, **without** time zone info | Does not change displayed hour when session time zone changes |
| `TIMESTAMP WITH TIME ZONE` (short form `TIMESTAMPTZ`) | A **specific instant**; PostgreSQL normalizes internally to UTC | Displays the same instant in the session's time zone |

Test with a value carrying an explicit `+07:00` offset:

```sql
SET TIME ZONE 'UTC';
SELECT TIMESTAMPTZ '2026-07-15 09:00:00+07' AS event_at;
-- Displays: 2026-07-15 02:00:00+00

SET TIME ZONE 'Asia/Ho_Chi_Minh';
SELECT TIMESTAMPTZ '2026-07-15 09:00:00+07' AS event_at;
-- Displays: 2026-07-15 09:00:00+07
```

Both results represent **the exact same instant**. Changing the session time zone changes how it is formatted on display, not the underlying instant.

By contrast:

```sql
SELECT TIMESTAMP '2026-07-15 09:00:00' AS local_wall_time;
-- Continues displaying this date and time whether the session is in UTC or +07.
```

The name `TIMESTAMPTZ` is easy to misunderstand: PostgreSQL **does not store the original time zone name** such as `Asia/Ho_Chi_Minh` alongside each value. It stores enough information to identify the instant, then renders it in the session's time zone on read. If you need to know **which region** an event was recorded in, store an additional business time-zone column.

### 2.4. Converting Times for Reports and Filtering by Local Date

Suppose table `events` has column `occurred_at TIMESTAMPTZ`. To display Vietnam local time regardless of session time zone:

```sql
SELECT
    event_id,
    occurred_at,
    occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh' AS vietnam_local_time
FROM events;
```

With `TIMESTAMPTZ AT TIME ZONE 'Asia/Ho_Chi_Minh'`, the result is a **local `TIMESTAMP`** in the chosen region. This is a presentation conversion; it does not update stored data.

To find events that occurred **on July 15, 2026 in the Vietnam calendar**, specify the two local boundaries explicitly:

```sql
SELECT event_id, occurred_at
FROM events
WHERE occurred_at >= (
    TIMESTAMP '2026-07-15 00:00:00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh'
)
AND occurred_at < (
    TIMESTAMP '2026-07-16 00:00:00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh'
);
```

Using `>= start date` and `< next date` avoids guessing the last millisecond of the day. Specifying the time zone explicitly also prevents a report's result set from shifting when a connection runs in UTC instead of Vietnam time.

### 2.5. Notes When Working with Time

- `CURRENT_DATE` and casting a `TIMESTAMPTZ` to a calendar date can depend on the session time zone; an instant near midnight UTC can fall on two different calendar dates in different regions.
- When entering an instant into `TIMESTAMPTZ`, prefer values with an explicit offset, such as `'2026-07-15 09:00:00+07'`, or UTC notation. Values lacking an offset are interpreted using the session time zone.
- Do not hardcode `+07:00` for every region worldwide: many regions observe daylight saving time or historical rule changes. Use IANA region names when business logic requires exact local rules.
- `SET TIME ZONE` does not necessarily control date formatting performed by a driver, application, or user device. Trace the full path from SQL to the UI.
- With pooled connections via a connection pool, settings apply only to the connection that received the command. Consistent defaults at connection creation or explicit reset/set logic on checkout/return are safer than assuming all sessions match.

## 3. Character Encoding: Preserving Vietnamese and Unicode Characters

### 3.1. Distinguishing Unicode, UTF-8, and Collation

**Unicode** defines characters and character code points across many languages. **UTF-8** is a byte encoding of those code points for storage or transmission across systems.

**Collation** is the set of rules for **comparing and sorting strings**, such as the ordering of accented names or case sensitivity. Collation is not encoding. Two UTF-8 databases can still sort names in different orders if their collations differ.

```text
UTF-8 SQL file
    │  read bytes accurately
    ▼
SQL editor / terminal
    │  connection client encoding
    ▼
PostgreSQL database encoding
    │  Unicode data stored
    ▼
Results returned via client encoding
    │  application font and rendering support
    ▼
Learner sees: Nguyễn, Đà Nẵng, tiếng Việt
```

Garbled text can occur at **any link** in this chain. Setting only the database to UTF-8 will not rescue a source file saved in the wrong encoding or data corrupted before reaching the server.

### 3.2. PostgreSQL: Checking Database and Connection Encoding

```sql
-- Encoding of the current database: set when the database was created.
SHOW server_encoding;

-- Encoding used to exchange strings with the current connection.
SHOW client_encoding;

-- Set the current connection's encoding to UTF-8.
SET client_encoding TO 'UTF8';

-- Verify.
SHOW client_encoding;

-- Test string with accents and non-ASCII characters.
SELECT 'Tiếng Việt: Nguyễn, Đà Nẵng, cà phê ☕' AS sample_text;
```

In PostgreSQL, the encoding value is written `UTF8`; in filenames and tools it is commonly written `UTF-8`. `server_encoding` belongs to the **database**, not a per-session setting changeable with `SET`. Creating a database with a different encoding must be handled at database creation time while ensuring locale/template compatibility; you cannot rewrite the byte meaning of existing data with a `SET` command.

With `psql`, you can also use the client-specific command:

```text
\encoding UTF8
```

This is a **`psql` meta-command**, not standard SQL to send from arbitrary SQL editors. If an application uses a driver, the driver/connection encoding and how the application reads files must also align.

Check settings affecting string comparison and sorting:

```sql
SHOW lc_collate;
SHOW lc_ctype;
```

In PostgreSQL, `lc_collate` reflects the database's default sorting locale; `lc_ctype` governs character classification. Depending on version and collation setup, individual columns or expressions may specify different collations. Therefore, **do not infer collation solely from encoding**.

### 3.3. Testing a Full Write-and-Read Cycle with Vietnamese Data

A `SELECT '...'` checks string round-trip from client to server and back. To also test storage, use a **temporary table**:

```sql
CREATE TEMP TABLE encoding_lab (
    id INTEGER PRIMARY KEY,
    vietnamese_text TEXT NOT NULL
);

INSERT INTO encoding_lab (id, vietnamese_text)
VALUES (1, 'Nguyễn Thị Ánh – Đà Nẵng, cà phê ☕');

SELECT id, vietnamese_text
FROM encoding_lab;
```

A `TEMP` table in PostgreSQL belongs to the session and disappears automatically when the session ends. This pattern avoids affecting shared data; if a temporary table with the same name already exists in the session, open a new practice session or pick another name.

If text displays incorrectly, locate the first point where corruption occurs:

1. Open the `.sql` file in an editor and verify it is actually saved as UTF-8.
2. Run `SHOW server_encoding` and `SHOW client_encoding` on the exact active connection.
3. Check encoding settings in the SQL client, terminal, and import/export pipeline.
4. Compare the value returned directly by `SELECT` in the SQL editor against what the application/web UI displays.
5. If the source was already turned into question marks `?` or written with corrupted bytes, changing encoding at the final display step usually **cannot recover** lost characters; fix it from the clean original source.

### 3.4. Encoding of CSV Files, Terminals, and Exported Output

Do not assume a CSV file is UTF-8 just because its content "looks fine." A file may have been created in UTF-8, Windows-1258, or another encoding; software opening the file can guess wrong.

In PostgreSQL, client-side import/export operations such as `psql`'s `\copy` require matching file data and connection encoding. With server-side `COPY`, distinguish **files on the server** from **files on the client**, and specify encoding options when needed. A consistent habit in learning environments is: **save SQL scripts and CSVs as UTF-8, verify client encoding via `SHOW client_encoding`, and verify accented data with a follow-up `SELECT` query**.

Sorting accented names is a separate matter:

```sql
SELECT full_name
FROM people
ORDER BY full_name;
```

If table `people` exists, this statement's ordering depends on the applied collation. SQL does not promise that every UTF-8 database sorts `Â`, `Ă`, `A`, or Vietnamese names identically. When a task requires a specific sort order, define the proper collation and test in the target environment.

## 4. Autocommit Mode

### 4.1. What Unit of Work Is a Transaction?

A **transaction** is a group of data operations processed as a single commit unit:

- `BEGIN` or `START TRANSACTION`: starts an explicit transaction, depending on DBMS syntax.
- `COMMIT`: confirms changes made within the transaction.
- `ROLLBACK`: discards uncommitted changes in the transaction.
- `SAVEPOINT`: sets a marker to partially roll back inside a transaction when supported by the DBMS.

```text
BEGIN
  │
  ├── INSERT / UPDATE / DELETE
  │
  ├── COMMIT   → confirm changes
  │
  └── ROLLBACK → discard uncommitted changes
```

**Autocommit** is typically a **client/driver or connection-session mechanism** deciding whether each statement executed outside an explicit transaction is confirmed automatically. Naming and behavior vary by DBMS; there is no uniform `SHOW AUTOCOMMIT` statement across all databases.

### 4.2. PostgreSQL and `psql`: Auto-Confirming Each Statement by Default

`psql` normally starts with its `AUTOCOMMIT` variable enabled. When enabled, an `INSERT`/`UPDATE`/`DELETE` executed **outside an explicit `BEGIN`** runs in an implicit transaction and commits upon successful completion.

In `psql`, you can inspect and toggle client behavior:

```text
-- These are psql meta-commands, not standard SQL:
\echo :AUTOCOMMIT
\set AUTOCOMMIT on
\set AUTOCOMMIT off
```

`\echo :AUTOCOMMIT` prints the `psql` variable value; `\set AUTOCOMMIT off` makes `psql` automatically open a transaction before applicable statements so the user must manually `COMMIT`/`ROLLBACK`. When autocommit is off, **remember to end the transaction** before closing the connection or starting another exercise.

On the PostgreSQL server, the following syntax is **not** how you control autocommit:

```sql
-- Do not use in PostgreSQL:
-- SHOW AUTOCOMMIT;
-- SET AUTOCOMMIT = OFF;
```

GUI tools like DBeaver or DataGrip have their own Auto-commit toggle/setting; JDBC drivers have `Connection.setAutoCommit(boolean)`. When using tools other than `psql`, check the transaction mode directly inside that tool.

### 4.3. Testing a Data Change Followed by `ROLLBACK`

To practice without touching shared tables, open a new PostgreSQL session and use a temporary table:

```sql
-- When creating the table, ensure the tool has autocommit ON
-- or commit the table creation transaction before running the test below.
CREATE TEMP TABLE transaction_lab (
    id INTEGER PRIMARY KEY,
    description TEXT NOT NULL
);

BEGIN;

INSERT INTO transaction_lab (id, description)
VALUES (1, 'Thử giao dịch – chưa xác nhận');

-- Inside this transaction, you see the newly inserted row.
SELECT * FROM transaction_lab ORDER BY id;

ROLLBACK;

-- After ROLLBACK, row id=1 is no longer in the temporary table.
SELECT * FROM transaction_lab ORDER BY id;
```

If the tool already had manual autocommit turned off beforehand, **commit the table creation transaction first**; otherwise `ROLLBACK` can wipe out the newly created table too. That happens because the table was created *inside the same transaction*, not because of a bug in `ROLLBACK`.

Now test an intentional commit:

```sql
BEGIN;

INSERT INTO transaction_lab (id, description)
VALUES (2, 'Giao dịch đã xác nhận');

COMMIT;

SELECT * FROM transaction_lab ORDER BY id;
-- Row id=2 remains visible for the rest of the session.
```

A `COMMIT` does not mean temporary table data survives after closing the session. Keep two concepts separate:

- **Transaction commit**: row `id=2` can no longer be undone by a subsequent transaction's `ROLLBACK`.
- **Temporary table lifetime**: all of `transaction_lab` is dropped when the PostgreSQL session ends.

If practicing on a regular table instead of a temporary table, `COMMIT` confirms the changes on that table so other connections can observe them according to transaction isolation rules.

### 4.4. Autocommit Enabled Does Not Prevent Using Explicit Transactions

Even with autocommit on, you can explicitly group multiple operations into one transaction:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 100000
WHERE account_id = 1;

UPDATE accounts
SET balance = balance + 100000
WHERE account_id = 2;

COMMIT;
```

This is only a **structural example** of two changes that must succeed together, assuming an `accounts` table exists. Real applications must validate accounts, balances, affected row counts, isolation levels, and error handling before `COMMIT`. Key point: **autocommit ON** still allows `BEGIN ... COMMIT` to confirm multiple statements atomically.

If an error occurs between the two operations above and you need to cancel everything, run `ROLLBACK` while the transaction is uncommitted. **You cannot use `ROLLBACK` to undo an `UPDATE` already confirmed earlier by autocommit**; you would need an intentional compensating action if a reversal is truly required.

### 4.5. `SAVEPOINT`: Undoing Only Part of a Transaction

When you want to try one step and roll back to a marker, PostgreSQL supports:

```sql
BEGIN;

INSERT INTO transaction_lab (id, description)
VALUES (3, 'Giữ lại');

SAVEPOINT before_optional_step;

INSERT INTO transaction_lab (id, description)
VALUES (4, 'Sẽ hủy');

ROLLBACK TO SAVEPOINT before_optional_step;

COMMIT;

SELECT * FROM transaction_lab ORDER BY id;
-- id=3 remains; id=4 does not.
```

`ROLLBACK TO SAVEPOINT` does not cancel the entire transaction; it only undoes operations after the marker. You can then continue and `COMMIT` the remaining operations.

### 4.6. Two Connections Can See Different Data

Suppose connection A starts a transaction and updates a row without `COMMIT`. On connection A, `SELECT` sees the change made by transaction A itself. Connection B typically **does not yet see** that uncommitted change under PostgreSQL's default isolation level. Once A runs `COMMIT`, new queries on B can see the change, depending on B's isolation level and when B's read transaction began.

That is why when testing autocommit, you must distinguish:

1. What is visible inside **the session that made the edit**.
2. What **other sessions** are allowed to observe.
3. Whether the state has been **`COMMIT`ted or not**.

Autocommit and **transaction isolation** are related yet distinct topics. Autocommit determines commit boundaries, while isolation governs how concurrent transactions observe one another.

### 4.7. When Should Autocommit Be On or Off in Practice Environments?

| Scenario | Suitable approach | Reason |
|---|---|---|
| Running `SELECT` queries, creating simple sample data | Autocommit ON is usually convenient | Fewer accidentally long-running open transactions |
| Learning `BEGIN`, `COMMIT`, `ROLLBACK` | Keep autocommit ON and write explicit transactions | Transaction boundaries are clearly visible in the script |
| Multi-step edits that must succeed together | Explicit transactions or client manual commit mode | Lets you confirm or cancel the whole sequence |
| Testing `UPDATE`/`DELETE` on important data | Verify conditions, check first, and use intentional transactions | Prevents accidentally confirming changes |
| A script with many DDL commands | Check DBMS-specific semantics | Some systems, especially MySQL, have DDL commands that trigger implicit commits |

Never assume that every DDL statement can be rolled back on every database. PostgreSQL supports transactional DDL for many statements, though exceptions exist; MySQL has DDL statements that implicitly end/commit transactions. Always read your DBMS documentation before running high-impact setup scripts.

## 5. End-to-End Practice Workflow with PostgreSQL

**Goal:** set up a test session with Vietnam time zone, UTF-8, and explicit transaction operations; inspect results both before and after `COMMIT`/`ROLLBACK`.

**Prerequisites:** use a practice database, an account with privileges to create temporary tables, and a working PostgreSQL connection. In `psql`, keep `AUTOCOMMIT` `on` for this script; in another SQL editor, enable Auto-commit for the connection before starting. The `SHOW` and `SET` statements below run on **the same connection**.

### Step 1 — Check Initial State

```sql
SELECT current_database() AS database_name,
       current_user AS connected_user;

SHOW TIME ZONE;
SHOW server_encoding;
SHOW client_encoding;
SHOW lc_collate;
SHOW lc_ctype;
```

Note the results, especially `TIME ZONE`, `server_encoding`, and `client_encoding`. In `psql`, you can also check `\echo :AUTOCOMMIT` (a meta-command, not SQL).

### Step 2 — Configure Session Settings

```sql
SET TIME ZONE 'Asia/Ho_Chi_Minh';
SET client_encoding TO 'UTF8';

SHOW TIME ZONE;
SHOW client_encoding;
```

Expected results from the two `SHOW` commands are `Asia/Ho_Chi_Minh` and `UTF8`. If the database already has a different `server_encoding`, `SET client_encoding` **does not convert the database's storage encoding**.

### Step 3 — Create a Temporary Table and Test Rollback

```sql
CREATE TEMP TABLE environment_lab (
    id INTEGER PRIMARY KEY,
    student_note TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL
);

BEGIN;

INSERT INTO environment_lab (id, student_note, event_at)
VALUES (
    1,
    'Nguyễn: thử ghi và ROLLBACK',
    TIMESTAMPTZ '2026-07-15 09:00:00+07'
);

SELECT id, student_note, event_at
FROM environment_lab;
-- At this moment, row id=1 is visible inside the current transaction.

ROLLBACK;

SELECT COUNT(*) AS rows_after_rollback
FROM environment_lab;
-- Expected: 0.
```

The time zone displayed for `event_at` reflects the session setting `Asia/Ho_Chi_Minh`. The Vietnamese string helps spot any encoding errors.

### Step 4 — Commit a Transaction and Switch Display Time Zone

```sql
BEGIN;

INSERT INTO environment_lab (id, student_note, event_at)
VALUES (
    2,
    'Đà Nẵng: bản ghi đã COMMIT',
    TIMESTAMPTZ '2026-07-15 09:00:00+07'
);

COMMIT;

SET TIME ZONE 'UTC';

SELECT id, student_note, event_at
FROM environment_lab
ORDER BY id;
-- event_at for id=2 displays around 2026-07-15 02:00:00+00.

SET TIME ZONE 'Asia/Ho_Chi_Minh';

SELECT id, student_note, event_at
FROM environment_lab
ORDER BY id;
-- Same record, event_at displays around 2026-07-15 09:00:00+07.
```

Changing the time zone only changes how the instant is read. The Vietnamese string remains intact. Row `id=1` was cancelled by `ROLLBACK`; row `id=2` was confirmed by `COMMIT` and stays in the temporary table until the session ends.

### Step 5 — Reset Session Settings to Defaults

```sql
RESET TIME ZONE;
RESET client_encoding;

SHOW TIME ZONE;
SHOW client_encoding;
```

The two `RESET` commands restore the parameters to the current session's respective defaults, which are not always `UTC` and `UTF8`. The temporary table drops automatically when the PostgreSQL connection closes.

## 6. Quick Comparison Across PostgreSQL, MySQL, and SQLite

All three DBMSs support SQL, yet **environment configuration syntax and data type behavior are not identical**.

| Topic | PostgreSQL | MySQL | SQLite |
|---|---|---|---|
| View session time zone | `SHOW TIME ZONE;` | `SELECT @@session.time_zone;` | No equivalent SQL session time zone parameter |
| Set time zone | `SET TIME ZONE 'Asia/Ho_Chi_Minh';` | `SET time_zone = '+07:00';` or region name if time zone tables are loaded | Use date/time functions and application environment configuration |
| Database/connection encoding | `SHOW server_encoding;`, `SHOW client_encoding;`, `SET client_encoding TO 'UTF8';` | `SHOW VARIABLES LIKE 'character_set_%';`, `SET NAMES utf8mb4;` | `PRAGMA encoding;`, database typically UTF-8 or UTF-16 |
| Autocommit | `psql`: client variable `AUTOCOMMIT`; SQL transactions: `BEGIN`/`COMMIT` | `SELECT @@session.autocommit;`, `SET SESSION autocommit = 0;` | Usually auto-commits outside explicit transactions; use `BEGIN`/`COMMIT`/`ROLLBACK` |
| Date-time storage types | `TIMESTAMPTZ` distinct from `TIMESTAMP` | `TIMESTAMP` converts via session time zone, `DATETIME` stores date/time without time zone | No separate date-time storage types like the other two; usually stored as TEXT/REAL/INTEGER |

### 6.1. MySQL: Sample Syntax

```sql
-- View session settings.
SELECT
    @@session.time_zone AS session_time_zone,
    @@session.autocommit AS autocommit_mode;

SHOW VARIABLES LIKE 'character_set_%';
SHOW VARIABLES LIKE 'collation_%';

-- Set session time zone using fixed +07:00 offset.
SET time_zone = '+07:00';

-- Full Unicode strings, including characters outside the BMP.
SET NAMES utf8mb4;

-- Turn off session autocommit to manually COMMIT/ROLLBACK.
SET SESSION autocommit = 0;
```

In MySQL, `utf8mb4` is the choice for full UTF-8 Unicode. Older systems used the name `utf8` with a more limited meaning; do not treat the two names as identical. `SET NAMES utf8mb4` configures the connection's communication encoding; it **does not convert existing tables/columns** to `utf8mb4`.

To use region names such as `Asia/Ho_Chi_Minh` in MySQL, the server must have time zone tables populated. If they are not loaded, setting a region name fails, whereas `'+07:00'` is a suitable fixed offset for testing in Vietnam. For global applications and regions with daylight saving time, region names and up-to-date time zone data are required.

To return to autocommit mode after finishing an open transaction:

```sql
-- Intentionally finish the current transaction first.
ROLLBACK;
SET SESSION autocommit = 1;
```

Note that switching autocommit from off to on in MySQL **can trigger an implicit commit** of an open transaction; do not re-enable it carelessly while uncommitted operations remain.

### 6.2. SQLite: Does Not Have Full Session Parameters Like PostgreSQL

```sql
-- View the encoding of the current database file.
PRAGMA encoding;

-- Explicit transaction.
BEGIN;
CREATE TABLE example_notes (id INTEGER PRIMARY KEY, note TEXT);
INSERT INTO example_notes (id, note)
VALUES (1, 'Tiếng Việt: Đà Nẵng');
ROLLBACK;
```

In SQLite, `PRAGMA encoding` reflects the encoding of the database file; encoding must be chosen at database creation time rather than used to rewrite already-stored contents. SQLite's date/time functions handle UTC and `localtime` in their own way depending on the runtime environment; there is no per-session `SET TIME ZONE` like PostgreSQL.

SQLite uses autocommit when no explicit transaction is open, though libraries calling SQLite may automatically open transactions depending on connection configuration. Therefore, check library/driver behavior as well, not just the SQL text.

## 7. Common Errors and How to Identify Them

| Symptom | Common cause | Resolution |
|---|---|---|
| `TIMESTAMPTZ` values appear 7 hours apart on two machines | Two sessions have different time zones | Run `SHOW TIME ZONE` in each session; standardize on UTC representation or conversion rules |
| Filtering for "today" returns different results | Calendar date is evaluated using the session time zone | Specify business time zone and explicit filter boundaries |
| `TIMESTAMP` value does not shift after `SET TIME ZONE` | The type carries no time-zone-aware instant semantics | Pick the type matching your data semantics; convert explicitly when needed |
| `Nguyễn` turns into garbled characters | Source file, client, or import/export used the wrong encoding | Check each link in the chain and reload from a clean source |
| Accents display fine, yet `ORDER BY` yields unexpected ordering | Collation differs from expectations | Define the required sorting rules |
| Data remains even after `ROLLBACK` | Previous statements already autocommitted | Check client mode; issue `BEGIN` before operations you want to undo |
| `ROLLBACK` wipes out a newly created test table | The table was created inside the same uncommitted transaction | Separate table-creation transactions from test transactions |
| Running `SHOW AUTOCOMMIT` in PostgreSQL raises an error | Confusing MySQL syntax or client settings with server parameters | In `psql`, check `\echo :AUTOCOMMIT`; in GUIs, check connection settings |
| `SET` succeeds, yet another tab does not change | The other tab uses a separate session/connection | Check and configure each connection or set connection defaults |
| A MySQL script hits DDL and `ROLLBACK` fails to undo as expected | Some DDL statements cause implicit commits | Review the DBMS's transaction boundaries |

## 8. Self-Practice Exercises

The exercises below assume you are practicing on PostgreSQL. For exercises using temporary tables, open a fresh learning connection.

**Exercise 1 — Time zones.** Set the session to `UTC` and query `TIMESTAMPTZ '2026-07-15 09:00:00+07'`; then switch to `Asia/Ho_Chi_Minh` and run it again. Explain why both results display different hours yet represent the same instant.

**Exercise 2 — Encoding.** Check `server_encoding` and `client_encoding`, set the client encoding to `UTF8`, and test reading `'Trường Đại học – Hà Nội ☕'`. List the components to check if characters render incorrectly.

**Exercise 3 — Rollback.** Create a temporary table `practice_tx(id INTEGER PRIMARY KEY, note TEXT)`. Run `BEGIN`, `INSERT` one row, `SELECT`, `ROLLBACK`, and then `SELECT` again. Explain the change in row count.

**Exercise 4 — Commit.** On `practice_tx`, insert another row inside `BEGIN ... COMMIT`. Try calling `ROLLBACK` after `COMMIT` (outside a transaction), then query the inserted row. Explain why a new transaction cannot undo an already-committed transaction.

**Exercise 5 — Scope distinction.** Two SQL tabs connect to the same database; tab A runs `SET TIME ZONE 'UTC'`, while tab B runs `SET TIME ZONE 'Asia/Ho_Chi_Minh'`. Predict `SHOW TIME ZONE` and how a `TIMESTAMPTZ` value displays in each tab. Explain what happens if both tabs accidentally share the same underlying connection.

### Reference Hints

- **Exercise 1:** `02:00 +00` and `09:00 +07` denote the exact same instant; `TIMESTAMPTZ` is rendered using the session time zone.
- **Exercise 2:** File encoding, editor/terminal, client encoding, database encoding, and the rendering layer can all affect output; encoding and collation are separate issues.
- **Exercise 3:** The row is visible inside the transaction before `ROLLBACK`; after rollback, the temporary table returns to 0 rows if initially empty.
- **Exercise 4:** `COMMIT` persisted the row; a subsequent `ROLLBACK` does not reverse the previous transaction. In PostgreSQL, calling `ROLLBACK` with no active transaction only emits a warning and does not delete committed rows.
- **Exercise 5:** Two separate connections have independent session parameters; if the tool reuses the exact same underlying connection, the later `SET` changes display behavior in both places.

## 9. Configuration Note Template for Each Practice Session

Before working on SQL exercises, you can jot down a brief note like this:

```text
DBMS: PostgreSQL (record actual version)
Database / user: <database name> / <practice account>
SQL client: psql or active tool name
Session time zone: Asia/Ho_Chi_Minh (check SHOW TIME ZONE)
Database encoding: output of SHOW server_encoding
Client encoding: UTF8 (check SHOW client_encoding)
Autocommit: ON or OFF per client mode
Transaction discipline: explicit BEGIN ... COMMIT/ROLLBACK when modifying data
```

Recording exact values helps reproduce exercises, explain differences on other machines, and distinguish SQL errors from environment configuration errors.

## 10. Checklist Before Starting the Next SQL Lessons

**Time zones** determine how temporal data is interpreted and displayed; distinguish the instant type (`TIMESTAMPTZ`) from the local wall-time type (`TIMESTAMP`) in PostgreSQL. **Character encoding** governs transmitting and storing text accurately; UTF-8 across file, connection, and database must match, whereas sorting order belongs to collation. **Autocommit** decides when operations are confirmed; when testing changes you may want to undo, deliberately mark transaction boundaries with `BEGIN`, `COMMIT`, and `ROLLBACK`.

The three most helpful initial checks in PostgreSQL are:

```sql
SHOW TIME ZONE;
SHOW server_encoding;
SHOW client_encoding;
```

Combined with confirming the autocommit mode of **the active client tool**, you will have an SQL practice environment that is clearer, reproducible, and safer when running examples with dates/times, Vietnamese text, and data-modifying statements.
