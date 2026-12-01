# Recording Execution Schedules, Configuration, and Data Evidence for Reproducibility

A two-session concurrency experiment is only valuable when others can understand exactly what ran, in what order, on what configuration, and in what state the data started. A screenshot showing "query running/waiting" is not enough to explain the cause; an isolated SQL snippet is not enough to reproduce contention between two transactions.

To make an experiment reproducible, record three linked groups of information under a single run identifier:

1. **Execution schedule:** each session's statements, start/finish order, synchronization points, and when transactions are held or released.
2. **Environment configuration:** DBMS and version, storage engine, isolation level, autocommit setting, session variables, schema, indexes, drivers, and how clients execute.
3. **Data evidence:** pre-experiment fixtures, actual parameters, per-step outputs, final row state, lock/wait evidence, execution plans, and relevant logs.

All three groups must connect to one another. When seeing Session B wait, a reader needs to know which statement Session A executed, which lock it still holds, what keys exist in the data, and which isolation levels both sessions use. If any piece is missing, the exact same SQL can produce a different result on the next run.

This guide explains how to document two-session experiments for Database Transaction Concurrency. Examples prioritize MySQL InnoDB while pointing out the corresponding evidence sources in PostgreSQL. Never run prolonged locking experiments in production; use a test database and restorable data.

## 1. Goals of a Reproducible Experiment Record

A solid record must answer the following questions:

- Which hypothesis is the experiment testing?
- What are the DBMS, version, schema, and input data?
- How were Session A, Session B, and the observer session initialized?
- What are the isolation levels, autocommit settings, and timeouts for each session?
- Which statement ran first, which ran next, and where did the operator pause for confirmation?
- Which statement was expected to wait, succeed, fail, or trigger a deadlock?
- Which evidence proves the outcome: row counts, data values, lock records, wait relations, or error codes?
- Did the experiment end via commit, rollback, or session termination?
- How was data verified and restored afterward?

You do not need to collect every conceivable metric. Record the facts capable of changing the outcome and the direct evidence confirming the hypothesis.

## 2. Defining the Hypothesis and Expected Observations

Before opening two sessions, write one testable hypothesis statement. Avoid vague descriptions like "let's see if it locks".

Example:

> When Session A updates row `id = 10` inside an uncommitted transaction, Session B's `UPDATE` on the same row must wait. After A commits, B proceeds and the final value reflects both updates in commit order.

From this hypothesis, derive the required evidence:

| Aspect | Evidence to record |
|---|---|
| A acquired the lock | A's SQL, transaction ID, lock entry on target row/index |
| B requested the same lock | B's SQL, start timestamp, waiting state |
| B was actually blocked | Lock wait relation or process state, wait duration |
| A released the lock | `COMMIT`/`ROLLBACK` timestamp and subsequent transaction state |
| B resumed | Completion timestamp, affected row count, or returned result |
| Final data is accurate | Verification query on the rows after both transactions finish |

If the hypothesis involves a deadlock, prove a wait cycle or save the engine's deadlock report. Simply noting that a session was waiting is insufficient to conclude a deadlock.

## 3. Using a Unique Run ID to Link Evidence

Each run should have its own `run_id`. Example:

```text
run_id: dtc-row274-20261114-001
experiment: same-row-update-blocking
```

Embed this ID in directory names, log filenames, and SQL comments where appropriate:

```sql
/* run=dtc-row274-20261114-001 session=A step=01 */
START TRANSACTION;

/* run=dtc-row274-20261114-001 session=A step=02 */
UPDATE accounts
SET balance = balance - 100
WHERE id = 10;
```

Comments help identify statements in logs or monitoring tools when the system preserves query text. Not every driver, proxy, or log pipeline keeps comments; therefore still record connection IDs/PIDs and timestamps.

Never reuse a `run_id` across different runs. If you repeat an experiment after changing isolation levels or indexes, create a new run ID and note clearly which run is the baseline and which is the variant.

## 4. Recording Environment Details Before Running

Concurrency outcomes depend on database version, engine, session settings, schema, indexes, drivers, and client submission behavior. Record at least:

| Category | Details to record |
|---|---|
| Database | DBMS name, full version, build/distribution if applicable |
| Storage | Table storage engine, transaction/locking settings |
| Session | Isolation level, autocommit, lock timeout, statement timeout |
| Schema | `CREATE TABLE`, primary keys, unique keys, secondary indexes, foreign keys, and relevant triggers |
| Data | Minimal fixture or export reproducing the contention condition |
| Client | Tool/CLI/IDE, version, JDBC driver or data-access library |
| Connection | Connection ID/PID, database, test user, host, and how the session was opened |
| Time | Time zone, timestamp precision, and client machine clock details |
| Application | Code commit/version, transaction manager, and connection pool settings if applicable |

Never write passwords, access tokens, connection URLs containing secrets, or real personal data into records. Substitute environment variable names or redacted placeholders.

## 5. Collecting MySQL InnoDB Configuration

Run these queries inside each experiment session because several values are session-scoped:

```sql
SELECT
    VERSION() AS server_version,
    @@version_comment AS distribution,
    @@hostname AS server_host,
    DATABASE() AS current_database,
    CONNECTION_ID() AS connection_id,
    @@session.transaction_isolation AS isolation_level,
    @@session.autocommit AS autocommit_mode,
    @@session.innodb_lock_wait_timeout AS innodb_lock_wait_timeout,
    @@session.lock_wait_timeout AS metadata_lock_wait_timeout,
    @@session.time_zone AS session_time_zone,
    @@system_time_zone AS system_time_zone;
```

Save the verbatim output for Session A and Session B. If sessions come from a connection pool, check after acquiring the connection because the pool or application may override isolation level or autocommit compared to global defaults.

To capture additional variables that may affect the test, query selectively:

```sql
SHOW VARIABLES
WHERE Variable_name IN (
    'transaction_isolation',
    'autocommit',
    'innodb_lock_wait_timeout',
    'lock_wait_timeout',
    'sql_mode',
    'time_zone',
    'transaction_read_only'
);
```

There is no need to dump the entire `SHOW VARIABLES` output if unrelated to the test. Explicitly document which query retrieved the settings.

## 6. Collecting PostgreSQL Configuration for Comparison

In PostgreSQL, record the version and relevant session parameters:

```sql
SELECT
    version() AS server_version,
    current_database() AS database_name,
    current_user AS database_user,
    pg_backend_pid() AS backend_pid,
    current_setting('transaction_isolation') AS isolation_level,
    current_setting('transaction_read_only') AS transaction_read_only,
    current_setting('lock_timeout') AS lock_timeout,
    current_setting('statement_timeout') AS statement_timeout,
    current_setting('idle_in_transaction_session_timeout')
        AS idle_in_transaction_session_timeout,
    current_setting('TimeZone') AS time_zone;
```

Save the results per backend. `SHOW` or `current_setting()` shows the session's active settings, while `pg_settings` also exposes origins and allowed ranges. Never record server defaults in place of the actual session settings used during the experiment.

## 7. Saving Schema, Indexes, and Related Objects

Identical data under different schemas can yield different execution plans and lock footprints. Save table and index definitions before running.

In MySQL:

```sql
SHOW CREATE TABLE accounts;
SHOW INDEX FROM accounts;
```

Record the engine, primary keys, unique indexes, secondary indexes, foreign keys, collations, and triggers if they can participate in the operation. If the experiment involves triggers or cascades, save their definitions too.

In PostgreSQL, save DDL via a schema dump tool or catalog queries. When using `pg_dump --schema-only`, record the `pg_dump` version, flags, and exported schema scope.

Save the execution plan for each key statement. MySQL example:

```sql
EXPLAIN FORMAT=JSON
SELECT id
FROM accounts
WHERE id = 10
FOR UPDATE;
```

An execution plan shows which index/access path the optimizer expects to use. It is not proof of granted locks; pair it with lock instrumentation captured while the transaction is open.

## 8. Building a Small, Deterministic, Restorable Fixture

Experiments should use the minimal data needed to trigger the target phenomenon. Small fixtures help others see which keys are locked and reduce variation from unexpected rows.

Example table:

```sql
CREATE TABLE accounts_lab (
    id BIGINT NOT NULL PRIMARY KEY,
    balance DECIMAL(12,2) NOT NULL,
    status VARCHAR(20) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    KEY ix_accounts_status (status)
) ENGINE = InnoDB;
```

Fixture:

```sql
INSERT INTO accounts_lab (id, balance, status, version) VALUES
(10, 500.00, 'ACTIVE', 1),
(20, 300.00, 'ACTIVE', 1),
(30, 100.00, 'LOCKED', 1);
```

Save the verbatim table-creation and insert statements along with the initial verification query output:

```sql
SELECT id, balance, status, version
FROM accounts_lab
ORDER BY id;
```

Pre-experiment results serve as the baseline. Do not merely write "there were three rows"; save the exact keys and values, since even a minor data difference can shift index selection or predicate matching.

### Fixture Determinism

- Use explicit primary keys and values rather than auto-increment columns shared with other workloads.
- Never rely on natural row ordering; every verification query must include `ORDER BY` on a deterministic key.
- Choose values so query predicates yield clear boundaries, such as rows both inside and outside a range.
- When testing duplicate keys, gap locks, or phantoms, record the exact keys before, inside, and after the target range.
- When re-running, reset the fixture to its exact initial state via a dedicated script.

## 9. Recording Input Data and Before/After States

For each involved row, record at minimum:

| Time point | Session | Query | Data to record |
|---|---|---|---|
| Before run | Observer | Snapshot fixture | Primary keys, filter/sort columns, business values, and versions |
| After step A | Observer | State check if observable | Whether row is committed or still uncommitted; visibility from observer session |
| While B waits | Observer | Lock/wait query | Transaction ID, connection/PID, object, index, lock mode, wait status |
| After lock release | Observer | Outcome check | Row count, final values, versions, and transaction states |

Do not rely on a single observer query to represent every viewpoint. Under different isolation levels, an observer may use its own snapshot and not see uncommitted changes. Note the observer's isolation level and whether it opened a transaction before observing.

If an experiment depends on sensitive data, use synthetic fixtures or anonymized data. Never place customer details, tokens, real emails, or secret payloads into shared logs.

## 10. Writing a Per-Session Execution Schedule

The execution schedule is the most critical artifact of a two-session experiment. Write each action as a separate step with a step ID, statement, continuation condition, and expected state.

Example for a same-row blocking experiment:

| Order | Session | Step | Action | Expected state |
|---:|---|---|---|---|
| 1 | A | A01 | `START TRANSACTION` | Transaction A is open |
| 2 | A | A02 | `UPDATE accounts_lab ... WHERE id=10` | A updates one row and holds X lock |
| 3 | Observer | O01 | Query transaction/lock metadata | Sees A's lock granted |
| 4 | B | B01 | `START TRANSACTION` | Transaction B is open |
| 5 | B | B02 | `UPDATE accounts_lab ... WHERE id=10` | B waits on A's lock |
| 6 | Observer | O02 | Query lock wait relations | Sees B waiting on A on the relevant row/index |
| 7 | A | A03 | `COMMIT` | A ends and releases locks |
| 8 | B | B02 | Wait for statement completion | B resumes after A commits |
| 9 | B | B03 | `COMMIT` | B ends |
| 10 | Observer | O03 | Read final state | Value reflects both updates in actual order |

In the schedule, specify explicitly when the operator must pause, and never advance to the next step before confirming the current step reached its expected state. For deadlocks, note both where A waits on B and where B waits on A so others can reproduce the cycle.

## 11. Separating Scripts for Session A, Session B, and Observer

Do not lump all SQL into one file and force readers to guess which window runs which line. Split scripts by role:

```text
experiment/
  README.md
  schema.sql
  fixture.sql
  reset.sql
  session-a.sql
  session-b.sql
  observer.sql
  verify.sql
  evidence/
    environment.txt
    schedule.csv
    session-a.log
    session-b.log
    observer.log
    final-state.csv
    notes.md
```

`session-a.sql` contains only A's steps, `session-b.sql` contains only B's steps, and `observer.sql` contains queries reading process lists and lock metadata. `README.md` documents run order, wait points, and clean teardown.

Never automatically chain the reset script inside a session script. Resetting can destroy the exact state under observation; the operator must run it deliberately once all transactions have ended.

## 12. Example Scripts for Two Sessions

### Session A

```sql
/* run=dtc-row274-20261114-001 session=A step=A01 */
SELECT CONNECTION_ID() AS connection_id,
       @@session.transaction_isolation AS isolation_level,
       @@session.autocommit AS autocommit_mode;

/* run=dtc-row274-20261114-001 session=A step=A02 */
START TRANSACTION;

/* run=dtc-row274-20261114-001 session=A step=A03 */
UPDATE accounts_lab
SET balance = balance - 100,
    version = version + 1
WHERE id = 10;

-- Pause here. Run COMMIT only after Observer confirms B is waiting.
```

### Session B

```sql
/* run=dtc-row274-20261114-001 session=B step=B01 */
SELECT CONNECTION_ID() AS connection_id,
       @@session.transaction_isolation AS isolation_level,
       @@session.autocommit AS autocommit_mode;

/* run=dtc-row274-20261114-001 session=B step=B02 */
START TRANSACTION;

/* run=dtc-row274-20261114-001 session=B step=B03 */
UPDATE accounts_lab
SET balance = balance + 50,
    version = version + 1
WHERE id = 10;

-- This statement is expected to wait while A holds the lock.
-- After completion, record affected rows and timing.
```

### Observer

```sql
/* run=dtc-row274-20261114-001 session=O step=O01 */
SELECT
    trx_id,
    trx_mysql_thread_id AS connection_id,
    trx_started,
    trx_state,
    trx_query
FROM information_schema.innodb_trx
ORDER BY trx_started;

/* run=dtc-row274-20261114-001 session=O step=O02 */
SELECT
    ENGINE_TRANSACTION_ID,
    THREAD_ID,
    OBJECT_SCHEMA,
    OBJECT_NAME,
    INDEX_NAME,
    LOCK_TYPE,
    LOCK_MODE,
    LOCK_STATUS,
    LOCK_DATA
FROM performance_schema.data_locks
WHERE OBJECT_SCHEMA = DATABASE()
  AND OBJECT_NAME = 'accounts_lab';

/* run=dtc-row274-20261114-001 session=O step=O03 */
SELECT *
FROM performance_schema.data_lock_waits;
```

Session B may block immediately inside `UPDATE`, so record its connection ID before executing that statement. If the client shows the query running without returning a prompt, use the Observer to collect evidence; do not send additional SQL over Session B's connection while its statement is still waiting.

## 13. Recording Accurate Timestamps and Event Ordering

Timestamps are useful, yet timestamps across separate machines can drift. When A, B, and Observer run on different hosts, OS clocks are not guaranteed to align to the millisecond.

Record:

- Start and finish timestamps according to the client clock.
- Database timestamps where possible, along with time zone and precision.
- Execution ordering enforced via barriers or manual confirmation.
- Wait duration measured from statement submission to result receipt.
- `COMMIT`/`ROLLBACK` timestamps of the lock-holding transaction.

In MySQL, capture database timestamps with:

```sql
SELECT NOW(6) AS database_time,
       UTC_TIMESTAMP(6) AS database_time_utc,
       CONNECTION_ID() AS connection_id;
```

In PostgreSQL:

```sql
SELECT clock_timestamp() AS wall_clock_time,
       transaction_timestamp() AS transaction_start_time,
       pg_backend_pid() AS backend_pid;
```

In PostgreSQL, `now()`/`transaction_timestamp()` remain fixed at transaction start; `clock_timestamp()` returns the live wall clock at invocation. When logging mid-transaction milestones during a long transaction, distinguish these two functions.

Timestamps do not replace causal order. If A committed before B ran, state that explicitly in the schedule. Never infer execution order solely from two timestamps separated by a tiny margin.

## 14. Recording Bound Parameters and Exact Executed Statements

Prepared statements use placeholders in source code while the database receives distinct bound values. For reproducibility, save both the SQL template and the bound parameters (with sensitive values redacted).

Example:

```text
SQL template:
UPDATE accounts_lab
SET balance = balance - ?, version = version + 1
WHERE id = ?

Bound parameters:
1 = DECIMAL(100.00)
2 = BIGINT(10)
```

Record parameter types if they can influence implicit casts, index usage, or comparisons. A string `'10'` versus an integer `10` can sometimes trigger different conversions depending on column type and database engine.

If statements are ORM-generated, record the emitted SQL, key parameters, flush timing, and transaction boundaries. Recording only a repository method name is insufficient to understand what SQL the database actually ran.

## 15. Saving Per-Step Results

Every statement should have a result tied to its step ID:

| Field | Example |
|---|---|
| `run_id` | `dtc-row274-20261114-001` |
| `session` | `B` |
| `step_id` | `B03` |
| `connection_id` | `812` |
| `started_at` | `2026-11-14T14:30:10.123456Z` |
| `finished_at` | `2026-11-14T14:30:14.987654Z` |
| `statement` | `UPDATE accounts_lab ... WHERE id=10` |
| `parameters` | `id=10`, `delta=+50` |
| `result` | `affected_rows=1` |
| `wait_state` | `Waiting for record lock` |
| `error` | SQLSTATE/vendor code if any |

If a statement is still waiting and unfinished, leave `finished_at` blank until it completes or is canceled. Never fill in an estimated completion time.

Save verbatim error output and error codes. For deadlocks, keep both the client error and the server deadlock report if available. Application-translated or truncated error messages can strip details needed to classify the error.

## 16. Collecting Lock Evidence in MySQL

In MySQL 8.0, `performance_schema.data_locks` shows held or awaited data locks, while `data_lock_waits` links waiting requests to blocking locks.

```sql
SELECT
    ENGINE_TRANSACTION_ID,
    THREAD_ID,
    OBJECT_SCHEMA,
    OBJECT_NAME,
    INDEX_NAME,
    LOCK_TYPE,
    LOCK_MODE,
    LOCK_STATUS,
    LOCK_DATA
FROM performance_schema.data_locks
WHERE OBJECT_SCHEMA = DATABASE()
  AND OBJECT_NAME = 'accounts_lab'
ORDER BY ENGINE_TRANSACTION_ID, INDEX_NAME, LOCK_DATA;
```

```sql
SELECT
    REQUESTING_ENGINE_TRANSACTION_ID AS waiting_trx,
    BLOCKING_ENGINE_TRANSACTION_ID AS blocking_trx,
    REQUESTING_THREAD_ID AS waiting_thread,
    BLOCKING_THREAD_ID AS blocking_thread,
    REQUESTING_ENGINE_LOCK_ID,
    BLOCKING_ENGINE_LOCK_ID
FROM performance_schema.data_lock_waits;
```

Save even empty results if the query ran at the right moment with no waits; that is evidence too. Record the Observer's timestamp and connection ID so you know when the lock snapshot was captured.

To map threads to connections:

```sql
SELECT
    THREAD_ID,
    PROCESSLIST_ID,
    PROCESSLIST_USER,
    PROCESSLIST_HOST,
    PROCESSLIST_DB,
    PROCESSLIST_STATE,
    PROCESSLIST_TIME,
    PROCESSLIST_INFO
FROM performance_schema.threads
WHERE TYPE = 'FOREGROUND';
```

Column names and states may vary by version. Performance Schema must be enabled and the observer user must have privileges to query these tables.

### Recording Metadata Locks Separately

If the experiment involves DDL or `Waiting for table metadata lock`, also capture `performance_schema.metadata_locks`. Never rely on `data_locks` as the sole evidence for metadata locks.

```sql
SELECT
    OWNER_THREAD_ID,
    OBJECT_TYPE,
    OBJECT_SCHEMA,
    OBJECT_NAME,
    LOCK_TYPE,
    LOCK_DURATION,
    LOCK_STATUS
FROM performance_schema.metadata_locks
WHERE OBJECT_SCHEMA = DATABASE();
```

## 17. Collecting Lock Evidence in PostgreSQL

In PostgreSQL, capture active backends and wait states:

```sql
SELECT
    pid,
    usename,
    application_name,
    state,
    xact_start,
    query_start,
    wait_event_type,
    wait_event,
    backend_xmin,
    left(query, 300) AS query_text
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY xact_start NULLS LAST;
```

Capture blocker relationships:

```sql
SELECT
    waiting.pid AS waiting_pid,
    waiting.query AS waiting_query,
    blocker.pid AS blocking_pid,
    blocker.query AS blocking_query,
    blocker.state AS blocking_state,
    blocker.xact_start AS blocking_xact_start
FROM pg_stat_activity AS waiting
CROSS JOIN LATERAL unnest(pg_blocking_pids(waiting.pid)) AS p(blocking_pid)
JOIN pg_stat_activity AS blocker
  ON blocker.pid = p.blocking_pid;
```

Capture `pg_locks` rows if lock types and objects must be analyzed:

```sql
SELECT
    pid,
    locktype,
    relation::regclass AS relation_name,
    page,
    tuple,
    virtualxid,
    transactionid,
    mode,
    granted,
    fastpath
FROM pg_locks
ORDER BY pid, granted, locktype;
```

`pg_stat_activity`, `pg_locks`, and `pg_blocking_pids()` complement each other. A lock row with `granted = false` is an ungranted request; `pg_blocking_pids()` identifies direct blocking backends. When deadlock details are needed, save the server log containing the deadlock report.

## 18. Recording Deadlock Reports and Client Errors

If an experiment triggers a deadlock, record:

- Client-side error code and SQLSTATE.
- Transaction/session chosen as victim.
- Active waiting statement of each transaction.
- Locks held and locks requested.
- Involved table/index/record or resource.
- Sequence of steps executed before forming the cycle.
- Which transaction rolled back and data state after rollback.

MySQL provides the latest deadlock via:

```sql
SHOW ENGINE INNODB STATUS\G
```

PostgreSQL writes deadlock details to the server log when logging is configured appropriately. `pg_stat_database.deadlocks` gives a counter, but does not replace the full report listing statements and lock resources.

Do not save only a screenshot of a deadlock error. Save the full text so it can be searched, diffed, and parsed for SQLSTATEs and transaction IDs.

## 19. Recording Post-Experiment Data State

After all transactions have committed or rolled back, run a verification query with deterministic ordering:

```sql
SELECT id, balance, status, version
FROM accounts_lab
WHERE id IN (10, 20, 30)
ORDER BY id;
```

Record:

- Pre-experiment values.
- Values after each successful commit, if observable.
- Final values after all sessions have finished.
- Affected row count of each `UPDATE`/`DELETE`.
- Which transaction committed, rolled back, or became a deadlock victim.

While any transaction remains uncommitted, data seen by the Observer may differ from data seen inside that transaction. Record when the Observer took its snapshot and at what isolation level. Never declare a final state while an active transaction remains open.

For range/phantom tests, record keys before, inside, and after the interval, not only returned rows. Evidence must be sufficient to prove whether a new row was inserted or blocked.

## 20. Separating Expected Results from Observed Results

A reproducible record needs separate columns for expected and observed outcomes. Never rewrite your hypothesis after seeing the output as if you predicted it from the start.

| Step | Expected | Observed | Evidence reference | Conclusion |
|---|---|---|---|---|
| A02 | A updates 1 row and holds X lock | Record actual row count, lock mode | `observer.log#O01` | Match / mismatch |
| B03 | B waits on A's lock | Record actual wait state and duration | `observer.log#O02` | Match / mismatch |
| A03 | Commit releases lock | Record commit timestamp | `session-a.log#A03` | Match / mismatch |
| B03 | B resumes after A commits | Record completion timestamp and row count | `session-b.log#B03` | Match / mismatch |
| O03 | Final value reflects both updates | Record actual data | `final-state.csv` | Match / mismatch |

If results differ from expectations, do not delete logs or keep re-running until you get what you hoped for. Document the discrepancy, preserve the original evidence, and create a new run after adjusting the hypothesis or test conditions.

## 21. Reproducing via Barriers Instead of Fast Manual Typing

When two people step through manually, it is easy to run out of order or start B before A acquires its lock. Use a simple barrier discipline:

1. Session A runs `START TRANSACTION` and the lock-acquiring statement.
2. Observer confirms A's lock is `GRANTED`.
3. Only after that confirmation does Session B run the competing statement.
4. Observer confirms B is `WAITING`.
5. A commits or rolls back per the scenario.
6. Record whether B resumes or receives an error.

In automated scripts, the barrier can be a signal file, semaphore, coordinator command, or callback in a test harness. Save the script source code, version, and parameters. Never use `sleep(1)` as proof that A definitely acquired its lock; fixed delays depend on machine load and invite race conditions.

When an experiment compares multiple isolation levels, each run should reset the fixture and use the exact same barrier. Vary only one factor at a time to isolate the cause of differences.

## 22. Controlling Variables Across Runs

When comparing configurations, vary one primary variable per pair of runs:

| Run | Isolation | Index | Autocommit | Variable under test |
|---|---|---|---|---|
| R1 | `REPEATABLE READ` | With range index | Explicit | Baseline |
| R2 | `READ COMMITTED` | With range index | Explicit | Isolation level |
| R3 | `REPEATABLE READ` | Without range index | Explicit | Access path/index |
| R4 | `REPEATABLE READ` | With range index | Autocommit | Transaction boundary |

Never change isolation, indexes, data, and autocommit simultaneously and claim to know which factor caused the outcome. If multiple parameters must change to mirror production, document every change and the limits of the comparison.

Keep other variables stable where appropriate: row counts, data distribution, optimizer statistics, query parameters, connection pools, client versions, background load, and run timing.

## 23. Saving Execution Plans and Data Statistics

Execution plans can shift as statistics or data distributions change. Capture the plan close to the experiment time along with row counts and relevant statistics.

In MySQL, save:

- `EXPLAIN FORMAT=JSON` for key statements.
- `SHOW CREATE TABLE` and `SHOW INDEX`.
- Estimated `rows`, `filtered`, access type, and chosen key.
- If using `EXPLAIN ANALYZE`, record the executed statement and environment; never run locking statements casually on live systems.

In PostgreSQL, save `EXPLAIN (FORMAT JSON)`; `EXPLAIN (ANALYZE, BUFFERS)` actually executes the statement and can produce side effects. If the statement writes data or acquires locks, run it only in a test environment with a rollback plan.

Do not save only screenshots of plans. Save raw text or JSON output so runs can be diffed.

## 24. Directory Layout and Evidence Formats

A practical structure:

```text
experiments/
  same-row-blocking/
    README.md
    schema.sql
    fixture.sql
    reset.sql
    session-a.sql
    session-b.sql
    observer-mysql.sql
    verify.sql
    runs/
      dtc-row274-20261114-001/
        environment.txt
        schema-output.sql
        schedule.csv
        explain-a.json
        session-a.log
        session-b.log
        observer-locks.txt
        deadlock-report.txt
        final-state.csv
        conclusion.md
```

Not every file is needed for every run. If no deadlock occurred, note `deadlock-report: not-applicable`; never fabricate placeholder files or imply something was collected when it was not.

### Experiment README Notes

The `README.md` should cover:

- Goal and hypothesis.
- Environment prerequisites and test database setup.
- How to run schema and fixture scripts.
- How to open Session A, Session B, and Observer.
- Step order and synchronization checkpoints.
- Expected outcomes and verification queries.
- How to terminate transactions and reset data.
- Known limitations of the experiment.

## 25. Saving Verbatim Output and Preserving Integrity

When tools emit output, save it verbatim rather than paraphrasing conclusions in prose. Outputs need provenance and timing:

- Which file came from Session A, B, or Observer?
- Which command generated the output?
- Was it collected before or after commit?
- Was anything truncated, hidden, or row-filtered?
- Did the client reformat time zones or numbers?

If sensitive values must be masked, keep an original in controlled storage per internal policy and generate a sanitized copy for sharing. Document which fields were masked; never alter keys in ways that break cross-table relationships needed for reproduction.

For critical fixtures and logs, store checksums (such as SHA-256) to detect post-collection file tampering. A checksum proves the current file matches the recorded digest; it does not prove the original content was accurate or that the experiment ran as described.

## 26. Cleanup and Restoration After Experiments

A locking experiment can leave open transactions, waiting connections, or modified data. Tear down cleanly:

1. Capture final evidence before releasing locks.
2. Commit or roll back Session A per the planned scenario.
3. Wait for Session B to finish or cancel the statement as documented.
4. Commit/roll back Session B; never return connections to a pool with open transactions.
5. Confirm zero leftover test transactions or lock waits remain.
6. Verify final data.
7. Run `reset.sql` or recreate the fixture database to restore initial state.
8. Save output confirming the reset succeeded.

If a session hangs, verify its exact connection ID/PID before running `KILL` or terminating it. Record the intervention command and result. Never terminate another application's connection by mistake.

## 27. Copyable Run Record Template

The template below can go into each run's `README.md` or `conclusion.md`:

```markdown
# Experiment run

## Identity
- Run ID:
- Experiment name:
- Hypothesis:
- Date/time (UTC):
- Operator:

## Environment
- Database/version:
- Storage engine:
- Client/driver version:
- Host/database:
- Session A connection ID:
- Session B connection ID:
- Observer connection ID:
- Isolation level per session:
- Autocommit per session:
- Lock/statement timeouts:
- Time zone:

## Schema and fixture
- Schema file:
- Fixture file:
- Index definitions:
- Initial data evidence:
- Reset procedure:

## Schedule
- Step A01:
- Step A02:
- Step B01:
- Step B02:
- Observer checkpoints:
- Commit/rollback order:

## Evidence
- Session A log:
- Session B log:
- Observer lock output:
- Wait/blocker output:
- Execution plan:
- Deadlock report:
- Final data output:

## Expected vs observed
- Expected:
- Observed:
- Differences:
- Conclusion:

## Cleanup
- Transactions closed:
- Connections closed/reset:
- Fixture restored:
- Remaining artifacts:

## Limitations
- Load/background activity:
- Version-specific behavior:
- Missing evidence:
```

For easy comparison, keep the same structure across all runs and vary `run_id`, configuration, or the experimental variable. If a field does not apply, write `N/A` with a reason rather than leaving it blank unexplained.

## 28. Sample Schedule CSV

CSV is convenient when filtering and comparing multiple runs:

```csv
run_id,sequence,session,step_id,connection_id,action,started_at,finished_at,expected_state,observed_state,evidence_file
dtc-row274-001,1,A,A01,812,START TRANSACTION,2026-11-14T14:30:00.000Z,2026-11-14T14:30:00.002Z,transaction_open,transaction_open,session-a.log
dtc-row274-001,2,A,A02,812,UPDATE id=10,2026-11-14T14:30:01.000Z,2026-11-14T14:30:01.005Z,lock_granted,lock_granted,session-a.log
dtc-row274-001,3,B,B01,813,START TRANSACTION,2026-11-14T14:30:02.000Z,2026-11-14T14:30:02.001Z,transaction_open,transaction_open,session-b.log
dtc-row274-001,4,B,B02,813,UPDATE id=10,2026-11-14T14:30:03.000Z,,waiting,waiting,observer-locks.txt
dtc-row274-001,5,A,A03,812,COMMIT,2026-11-14T14:30:05.000Z,2026-11-14T14:30:05.004Z,lock_released,lock_released,session-a.log
```

The timestamps in this example illustrate format only, not real experimental measurements. In actual runs, fill in measured timings and never leave assumed outcomes looking like observed data.

## 29. Mistakes That Make Experiments Non-Reproducible

| Mistake | Why it breaks reproducibility | Fix |
|---|---|---|
| Not recording database version | Optimizer and locking behavior can change across versions | Record full version/build |
| Saving only SQL without fixtures | Different data can change plans or lock behavior | Save schema and minimal fixture |
| Not recording per-session isolation level | Two sessions may use different semantics | Query session settings before running |
| Relying on `sleep()` for synchronization | Machine load alters actual timing order | Use barriers and confirm lock state |
| Saving only screenshots | Hard to search, diff, and spot truncated output | Save raw text/JSON/CSV logs |
| Not saving connection IDs | Cannot map process lists to Session A/B | Record IDs as soon as sessions open |
| Not recording bound parameters | SQL templates cannot reproduce actual inputs | Save parameter values/types with secrets redacted |
| Not saving final data state | Unclear whether business effects persisted | Run a verification query with `ORDER BY` |
| Re-running on dirty modified data | New run starts from different initial conditions | Reset fixtures and assign a new run ID |
| Recording only expected results | Blurs hypothesis with actual observation | Log expected and observed separately |
| Not recording cleanup commands | May leave open transactions or locks behind | Record commit/rollback/terminate and confirmation |

## 30. Safety and Evidence Quality Assurance

Two-session experiments often deliberately hold transactions open to provoke blocking. Always run on a test database, limit lock-hold duration, and prepare release commands before starting.

- Use dedicated test users and schemas.
- Never run experimental `UPDATE`, `DELETE`, `KILL`, or DDL on production data.
- Never place real personal data or secrets into shareable fixtures.
- Set reasonable timeouts so sessions do not wait indefinitely.
- Keep a dedicated Observer connection to collect evidence without perturbing transactions A/B.
- Avoid overly aggressive polling; monitoring queries consume resources and can distort measurements.
- Save empty results and permission errors honestly; never turn "could not collect" into "no locks existed".

If performance claims are needed, run multiple trials under comparable data and load, reporting medians/percentiles and hardware conditions. A single manual run only demonstrates one specific execution schedule, not general throughput.

## 31. Step-by-Step Workflow to Reproduce an Experiment from Scratch

1. Read the hypothesis and identify the single variable under test.
2. Prepare a test database matching the target version and engine.
3. Run `schema.sql`, followed by `fixture.sql`.
4. Run initial data verification queries and save the output.
5. Open Session A, B, and Observer; record each session's connection ID/PID and session settings.
6. Save `SHOW CREATE TABLE`/indexes and execution plans for relevant statements.
7. Step through the schedule, using barriers to confirm synchronization checkpoints.
8. Save statement outputs, row counts, timestamps, lock states, and wait relations at each checkpoint.
9. Commit or roll back per the scenario and save final data verification results.
10. Close transactions, clear any remaining lock waits, and reset the fixture.
11. Compare expected vs. observed outcomes, documenting discrepancies and run limitations.
12. When changing any condition, create a new run ID instead of overwriting prior evidence.

## 32. Self-Check

**Why is saving just the SQL statements of Session A and Session B insufficient?**

Because results also depend on database version, schema/indexes, input data, isolation levels, autocommit settings, bound parameters, step ordering, and commit/rollback timing. All those conditions must be recorded alongside actual evidence.

**Why is each session's connection ID needed?**

Connection IDs link SQL client windows to process lists, transaction metadata, and lock instrumentation. Without IDs, it is hard to tell whether a lock row belongs to A or B.

**How do you prove B was blocked by A?**

Save B's wait status and the lock wait relation showing A's transaction/lock as the blocker, along with the involved object/index/mode. A screenshot of B running slowly is insufficient.

**Can timestamps replace a schedule?**

No. Clocks across hosts can drift and two events may have nearly identical timestamps. A schedule with barriers proves causal order; timestamps supplement it with durations and wall-clock milestones.

**Why must you save data before and after the experiment?**

The fixture proves initial conditions; final state proves which transaction committed or rolled back and what data effect persisted. A prose conclusion alone cannot be audited.

**When changing isolation levels or indexes, should you overwrite the old run?**

No. Create a new run ID and preserve old evidence so the variant can be compared against the baseline.

**If Observer sees no row locks, can you conclude there is no blocking?**

No. You may have sampled at the wrong time, lacked privileges, or queried the wrong lock type. Record query timing, session states, and instrumentation sources; metadata locks, data locks, and other waits each have separate diagnostic views.

A concurrency experiment can only be reproduced by others when its record connects **environment, data, per-session schedule, and observed evidence**. Preserve raw outputs, separate predictions from observations, assign a new run ID to every variant, and finish by verifying both data and transaction states. This discipline turns a manual test into verifiable, comparable, repeatable engineering evidence.
