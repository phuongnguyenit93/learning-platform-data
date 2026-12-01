# Setting Up a Lab Environment with Two Independent Database Sessions

## 1. Why Are Two Sessions Needed?

When multiple users read or modify data concurrently, a database management system (DBMS) must process overlapping *transactions*. A SQL statement that works with a single user may not yield the expected outcome when another transaction is active. To observe this behavior, you need at least **two independent database connections** capable of holding two transactions open simultaneously.

In this lab, we use **PostgreSQL 16** and two terminal windows:

- **Session A**: the first connection, acting as the transaction reading or modifying data.
- **Session B**: the second connection, acting as the transaction contending with A.
- **One shared database**: both A and B must look at the same table and the same data rows to observe their interaction.

"Two independent sessions" here means **two separate connections to the same DBMS and the same database**, not two separate servers or two separate data replicas. Each connection has its own server-side backend process ID, transaction state, and locks.

```text
     Terminal A / psql A                  Terminal B / psql B
      Connection Session A                 Connection Session B
              |                                   |
              +--------------+--------------------+
                             |
                      PostgreSQL 16
                             |
                    concurrency_lab
                             |
                     public.lab_accounts
```

If you type two `BEGIN` commands consecutively inside **the same** `psql` window, you do not create two independent transactions. PostgreSQL is still using one connection, so opening two terminals or two genuine connections is the first prerequisite of this lab.

### Expected Outcomes

After setup, you will be able to:

1. Open and hold a transaction in session A while session B continues executing SQL.
2. Verify that both sessions have different `pg_backend_pid()` values yet connect to the same database.
3. Observe session B reading committed data while A holds uncommitted changes.
4. Observe session B waiting when attempting to update the same row locked by A.
5. Execute `COMMIT` and `ROLLBACK` independently in each session, then reset data to its initial state for further experiments.

## 2. Preparing Tools and the PostgreSQL Server

This example uses **Docker** to spin up a dedicated lab environment, avoiding OS-specific PostgreSQL installation differences. You need Docker Engine or Docker Desktop running, a terminal supporting interactive input (PowerShell, Windows Terminal, macOS Terminal, or Linux shell), and permission to run Docker.

Check Docker:

```powershell
docker --version
docker info
```

Create the PostgreSQL container. You can run the command below in PowerShell, Bash, or an equivalent terminal; the command sits on a single line so it does not depend on OS line-continuation characters:

```powershell
docker run --name tx-concurrency-lab -e POSTGRES_USER=lab_user -e POSTGRES_PASSWORD=lab_pass_123 -e POSTGRES_DB=concurrency_lab -p 127.0.0.1:55432:5432 -d postgres:16
```

Key options:

| Option | Meaning |
| --- | --- |
| `--name tx-concurrency-lab` | Names the container so subsequent commands target the right server |
| `POSTGRES_USER=lab_user` | Creates the user account for the lab |
| `POSTGRES_PASSWORD=lab_pass_123` | Sample password for local lab use only |
| `POSTGRES_DB=concurrency_lab` | Creates the shared database for A and B |
| `-p 127.0.0.1:55432:5432` | Allows local tools on your machine to connect to port `55432` via `localhost` |
| `-d postgres:16` | Runs PostgreSQL 16 in detached background mode |

Check server status:

```powershell
docker ps --filter name=tx-concurrency-lab
docker exec tx-concurrency-lab pg_isready -U lab_user -d concurrency_lab
```

Once the server is ready, `pg_isready` reports *accepting connections*. On first startup, database initialization may take a few moments. To inspect startup logs if needed, run `docker logs tx-concurrency-lab`.

> The username and password in this example are solely for local experimentation on your personal machine. Never use these credentials in production or expose the lab port to a public network.

## 3. Initializing Shared Data

Open **Terminal A** and connect to PostgreSQL inside the container:

```powershell
docker exec -it tx-concurrency-lab psql -X -U lab_user -d concurrency_lab
```

The `-it` flags keep interactive SQL input enabled; `-X` ignores personal `psql` configuration files so the environment stays reproducible. When a prompt similar to `concurrency_lab=#` appears, session A has connected successfully. Subsequent SQL commands are typed **inside `psql`**, not at the PowerShell prompt.

In session A, create the table and two sample rows:

```sql
DROP TABLE IF EXISTS public.lab_accounts;

CREATE TABLE public.lab_accounts (
    account_id INTEGER PRIMARY KEY,
    owner_name TEXT NOT NULL,
    balance INTEGER NOT NULL CHECK (balance >= 0)
);

INSERT INTO public.lab_accounts (account_id, owner_name, balance)
VALUES
    (1, 'An', 1000),
    (2, 'Binh', 1000);

SELECT account_id, owner_name, balance
FROM public.lab_accounts
ORDER BY account_id;
```

Initial result:

| account_id | owner_name | balance |
| ---: | --- | ---: |
| 1 | An | 1000 |
| 2 | Binh | 1000 |

The `lab_accounts` table is practice data, and balance units are arbitrary test numbers. `DROP TABLE IF EXISTS` removes an existing table of the same name in the **lab database**; do not run this setup script against a database containing data you need to keep.

By default, `psql` lets PostgreSQL execute each standalone statement in an automatic transaction when no `BEGIN` is active (*autocommit*). Therefore, after table creation and `INSERT` succeed, other sessions can immediately read the newly inserted rows.

## 4. Opening Session B and Confirming Two Independent Connections

Keeping Terminal A open, open a separate **Terminal B** and run the same connection command:

```powershell
docker exec -it tx-concurrency-lab psql -X -U lab_user -d concurrency_lab
```

In **both** sessions, run:

```sql
SELECT
    current_database() AS db_name,
    current_user AS db_user,
    pg_backend_pid() AS backend_pid,
    current_setting('transaction_isolation') AS isolation_level;
```

Sample output:

| Attribute | Session A | Session B |
| --- | --- | --- |
| `db_name` | `concurrency_lab` | `concurrency_lab` |
| `db_user` | `lab_user` | `lab_user` |
| `backend_pid` | 71 | 84 |
| `isolation_level` | `read committed` | `read committed` |

**The PIDs are illustrative only**; actual numbers on your machine will differ. The critical requirement is that the database name matches and `backend_pid` differs. Different PIDs prove PostgreSQL is serving two separate connection sessions.

In PostgreSQL, the default isolation level is typically `READ COMMITTED`. You can check the server default with:

```sql
SHOW default_transaction_isolation;
```

The experiments below assume both sessions use `READ COMMITTED`. To explicitly set the isolation level for **a single transaction**, use `BEGIN ISOLATION LEVEL READ COMMITTED;` instead of `BEGIN;`.

### Distinguishing Session, Transaction, and Statement

| Concept | Scope | In this lab |
| --- | --- | --- |
| Session/connection | Exists from connecting until exiting `psql` | Terminal A and Terminal B are two sessions |
| Transaction | Starts with `BEGIN`, ends with `COMMIT` or `ROLLBACK` | Each session can hold an open transaction |
| Statement | One SQL command such as `SELECT` or `UPDATE` | Multiple statements can belong to the same transaction |
| Lock | Managed by the DBMS when accessing or modifying resources | Two `UPDATE`s on the same row may have to wait for each other |

Opening two sessions does not automatically mean two transactions are active. To explicitly control when transactions start or end, use `BEGIN`, `COMMIT`, and `ROLLBACK`.

## 5. First Experiment: Reading Data and Lock Contention

Keep **both `psql` windows open** and execute steps strictly in the order below. For comparable results, start with `account_id = 1` having balance `1000`.

### Step 1 — Session A Updates Without Committing

In **session A**:

```sql
BEGIN;

UPDATE public.lab_accounts
SET balance = balance - 100
WHERE account_id = 1
RETURNING account_id, balance;
```

Session A sees the new balance `900` inside its own transaction. **Do not run `COMMIT` or `ROLLBACK` in A yet.** PostgreSQL holds the uncommitted change and holds the corresponding lock on the updated row.

### Step 2 — Session B Reads the Same Row

Switch to **session B**:

```sql
SELECT account_id, balance
FROM public.lab_accounts
WHERE account_id = 1;
```

Under `READ COMMITTED`, B is expected to read `1000`, because A's change to `900` **has not been committed yet**. A plain PostgreSQL `SELECT` query reads a committed data version via MVCC (*Multi-Version Concurrency Control*) while another transaction is modifying that row.

This difference can be summarized as:

| Point in time | Session A | Session B |
| --- | --- | --- |
| Before A updates | 1000 | 1000 |
| A ran `UPDATE`, not yet `COMMIT`ted | 900 | 1000 |

This shows why two independent connections are useful: same table, yet each transaction can observe different data at the same moment.

### Step 3 — Session B Also Attempts to Update the Row Locked by A

In **session B**, execute:

```sql
BEGIN;
SET LOCAL lock_timeout = '15s';

UPDATE public.lab_accounts
SET balance = balance + 50
WHERE account_id = 1
RETURNING account_id, balance;
```

B's `UPDATE` will **wait** because A has not finished the transaction updating the same row. `SET LOCAL lock_timeout = '15s'` caps the lock wait time inside transaction B; if 15 seconds pass without A releasing the lock, PostgreSQL cancels B's statement with an error like:

```text
ERROR: canceling statement due to lock timeout
```

While B is waiting, if you act quickly enough, you can run in **session A**:

```sql
SELECT
    pid,
    state,
    wait_event_type,
    wait_event,
    pg_blocking_pids(pid) AS blocking_pids
FROM pg_stat_activity
WHERE datname = current_database()
  AND pid <> pg_backend_pid();
```

Connection B can show `wait_event_type = 'Lock'`, with `blocking_pids` containing A's PID. If B already timed out before you ran the query, repeat this step with a larger `lock_timeout`. Exact fields and wait values depend on observation timing.

**Note:** When `UPDATE` fails inside `BEGIN`, B's transaction enters an error state (*aborted transaction*). You must run the following in **session B** before continuing:

```sql
ROLLBACK;
```

This command discards B's aborted transaction. It does **not** abort the open transaction in A.

### Step 4 — Session A Commits, Session B Re-Reads and Updates

Switch to **session A**:

```sql
COMMIT;
```

Now B runs:

```sql
SELECT account_id, balance
FROM public.lab_accounts
WHERE account_id = 1;
```

The expected result is `900`, because A's change has committed and B's fresh query under `READ COMMITTED` sees the latest committed state as of statement start.

To confirm B can modify the row once A releases its lock, run in **session B**:

```sql
BEGIN;

UPDATE public.lab_accounts
SET balance = balance + 50
WHERE account_id = 1
RETURNING account_id, balance;

COMMIT;
```

The expected final balance is `950` (started at `1000`, A subtracted `100`, B added `50`). This test confirms B waited earlier because **transaction A still held the lock**, not because B lacked update permission.

### Consolidated Timeline

```text
Time          Session A                       Session B
   t1         BEGIN
   t2         UPDATE account_id=1 -> 900
   t3                                         SELECT -> 1000
   t4                                         BEGIN; UPDATE +50 -> waits for lock
   t5                                         lock_timeout expires -> error
   t6                                         ROLLBACK
   t7         COMMIT
   t8                                         SELECT -> 900
   t9                                         BEGIN; UPDATE +50; COMMIT -> 950
```

On other DBMSs, exact MVCC, locking, and isolation details may differ. The expected values above apply to PostgreSQL under `READ COMMITTED` following this exact sequence of operations.

## 6. Control Experiment: Two Sessions Updating Two Different Rows

To distinguish **accessing the same table** from **contending on the same row**, try another run. First verify neither A nor B still has an open transaction; if the prompt shows an aborted transaction indicator, run `ROLLBACK;`.

In **session A**:

```sql
BEGIN;

UPDATE public.lab_accounts
SET balance = balance - 10
WHERE account_id = 1
RETURNING account_id, balance;
```

Do not commit in A. Immediately, in **session B**:

```sql
BEGIN;

UPDATE public.lab_accounts
SET balance = balance + 10
WHERE account_id = 2
RETURNING account_id, balance;

COMMIT;
```

B normally completes immediately even while A holds its transaction open, because the two `UPDATE` statements touch **two different rows** in the table. Finally, in A run `ROLLBACK;` to discard A's `-10` change. The `+10` change on account 2 persists because B committed independently.

This outcome shows that transactions can execute concurrently and complete independently. Row locks are only one part of locking mechanisms; DDL, constraints, table locks, and other isolation levels can introduce additional wait conditions, so do not generalize that all updates on different rows are always non-blocking.

## 7. Resetting Data to Initial State

Before each new experiment, close any unfinished transactions with `COMMIT;` or `ROLLBACK;` according to your test goal. **Never run `COMMIT` just to clear an error:** if you want to discard the test operation, use `ROLLBACK;`.

Once both A and B have ended their transactions, use **one session** to reset data:

```sql
TRUNCATE TABLE public.lab_accounts;

INSERT INTO public.lab_accounts (account_id, owner_name, balance)
VALUES
    (1, 'An', 1000),
    (2, 'Binh', 1000);

SELECT account_id, balance
FROM public.lab_accounts
ORDER BY account_id;
```

Running `TRUNCATE` while another session still holds a transaction or accesses the table can force it to wait on locks. Therefore, finish transactions in **both** sessions before resetting data.

## 8. Common Errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `docker` not recognized | Docker not installed or not in `PATH` | Install/start Docker Desktop or Docker Engine; re-run `docker --version` |
| Container `tx-concurrency-lab` already exists | Ran the lab earlier | Use `docker start tx-concurrency-lab` if stopped; do not create a duplicate-named container |
| `pg_isready` not ready yet | PostgreSQL still starting or failed startup | Check `docker logs tx-concurrency-lab`; retry once server is ready |
| Terminal B does not see the table | B connected to wrong database or A didn't commit setup | Check `current_database()`, then verify table creation succeeded |
| Both checks return the same `backend_pid` | Running inside the same connection/terminal | Open two `psql` processes in two separate terminals and recheck |
| B is not blocked when `UPDATE`ing the same row | A already `COMMIT`/`ROLLBACK`ed or sessions edited different rows | Reset data and repeat in exact order, keeping A open at step 1 |
| `current transaction is aborted` | A statement inside the transaction failed, often after `lock_timeout` | Run `ROLLBACK;` in the exact session showing the error |
| `psql` prompt does not execute statement | Missing `;`, unclosed quote, or multiline input | Check syntax; use `Ctrl+C` to cancel incomplete input |
| GUI tool opens two tabs with no contention | Both tabs share one connection or auto-commit each statement | Create two physical connections, disable autocommit as needed, and check PIDs |

When a command appears "stuck," check whether it is **waiting on a lock** or **waiting for you to finish typing the SQL statement**. In `psql`, a prompt like `concurrency_lab-#` usually means an incomplete statement; a prompt containing `*` indicates you are inside a transaction between `BEGIN` and `COMMIT`/`ROLLBACK`. If a lock wait is suspected, `pg_stat_activity` and `pg_blocking_pids()` help identify the blocking transaction.

## 9. Shutting Down the Lab Environment

Exit each `psql` window with:

```text
\q
```

When finished, stop the container from your OS terminal:

```powershell
docker stop tx-concurrency-lab
```

You can restart it later with `docker start tx-concurrency-lab`. If you want to **permanently delete the lab environment and data inside the container**, run:

```powershell
docker rm tx-concurrency-lab
```

Run `docker rm` only after stopping the container and confirming you no longer need the practice data. This setup does not attach a separate Docker volume, so removing the container also deletes the lab's data.

## 10. From This Setup to Transaction Isolation Experiments

Once both connections operate independently, you can keep the same database to continue studying *repeatable reads*, concurrent updates, lock acquisition ordering, deadlocks, MVCC mechanics, and `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` isolation levels.

For every experiment, record four elements: **statements executed in A, statements executed in B, commit/rollback timing, and the outcome observed by each session**. When comparing isolation levels, set the isolation level before the transaction's first data-access query and reset input data between runs. Some SQL-standard anomalies behave differently across DBMSs—for example, PostgreSQL treats `READ UNCOMMITTED` like `READ COMMITTED`—so always check engine specifics before interpreting results.

The core of this environment is **shared data, two genuinely separate connections, and deliberate control over transaction boundaries**. Those three elements let you reproduce and explain concurrency issues in a verifiable way.
