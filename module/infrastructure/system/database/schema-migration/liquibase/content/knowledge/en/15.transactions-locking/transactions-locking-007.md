# Lock Wait Times, Timeouts, and Resource Limits

## 1. Lesson Objective

When Liquibase deploys a migration, a seemingly simple command such as adding a column, creating an index, or updating data may have to **wait for locks**, consume CPU/I/O, and hold transactions open longer than expected. Meanwhile, a second Liquibase process may be waiting on the **changelog history lock**, which is completely different from the locks the DBMS uses to protect tables and data.

Without distinguishing these two mechanisms, an operator can make the wrong call: raising timeouts indefinitely, manually releasing DATABASECHANGELOGLOCK while another process is still active, or thinking Liquibase is broken when the DDL statement is actually waiting on an application transaction.

This lesson belongs to the **Transactions and Locking** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module's goal is to master managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practice verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. Here, the focus is **lock wait times, timeouts, and resource limits** during verified migration runs.

After completing this lesson, you should be able to:

1. Distinguish Liquibase's coordination lock from DBMS transaction/DDL locks.
2. Identify the different timeout layers: Liquibase lock acquisition, DBMS lock acquisition, SQL execution, JDBC connection, and overall job runtime.
3. Configure, observe, and diagnose lock timeouts on PostgreSQL, while recognizing that other DBMSs have their own mechanisms.
4. Estimate impacts on CPU, memory, I/O, disk, transaction logs, and connection pools.
5. Design short, controlled migrations that avoid holding locks too long or running unnecessarily concurrently.
6. Know when to stop, re-verify state, roll back, forward fix, or escalate to a DBA rather than releasing locks arbitrarily.
7. Integrate time budgets and resource limits into Spring Boot and CI/CD workflows.

The numbers in this lesson are **illustrative examples for a learning environment**, not defaults or universal recommendations for every system. Real thresholds must be established based on the DBMS, workload, data size, and SLO of each service.

## 2. Two Locking Systems to Distinguish

### 2.1. Liquibase's Changelog Coordination Lock

Liquibase typically uses the **DATABASECHANGELOGLOCK** table to coordinate processes attempting to update the same database. The default table contains columns such as ID, LOCKED, LOCKGRANTED, and LOCKEDBY, depending on the DBMS and table/schema naming configuration.

High-level flow:

~~~text
Job A: liquibase update              Job B: liquibase update
           |                                     |
           v                                     v
   Request changelog lock                 Request same lock
           |                                     |
           v                                     v
      Lock acquired                         Not acquired
           |                                     |
           v                                     v
   Run changesets                          Wait / retry
           |
           v
   Update DATABASECHANGELOG
           |
           v
      Release lock
                                                 |
                                                 v
                                    Can proceed after acquiring lock
~~~

This mechanism prevents two Liquibase runs from modifying migration history simultaneously without coordination. It **does not stop an application, DBA, or another tool from running SQL directly**, nor does it replace physical DBMS locks.

**DATABASECHANGELOGLOCK is different from DATABASECHANGELOG**:

- DATABASECHANGELOGLOCK: coordinates Liquibase execution runs.
- DATABASECHANGELOG: records which changesets were processed, execution time, checksums, and execution types.

### 2.2. Locks Placed by the DBMS on Objects/Data

When a changeset executes SQL, the DBMS must still protect data state. For example, PostgreSQL has table-level and row-level lock modes; some DDL statements require strong table locks that can wait on active read/write transactions and subsequently block other transactions.

~~~text
Application opens transaction
          |
          v
Holds lock on app.orders
          |
          v
Liquibase runs ALTER TABLE app.orders ...
          |
          v
Waits for DBMS to grant required lock
          |
       [within timeout?]
          |
     +----+----+
     |         |
    Yes        No
     |         |
     v         v
  Run DDL   Error / canceled per DBMS
~~~

A Liquibase process can **already hold DATABASECHANGELOGLOCK** while still **waiting for a PostgreSQL lock** to execute ALTER TABLE. Meanwhile, other Liquibase processes can simultaneously be blocked by the changelog lock.

### 2.3. Quick Comparison Table

| Characteristic | Liquibase Lock | DBMS Lock |
|---|---|---|
| Purpose | Coordinates changelog update runs | Protects data and SQL objects during concurrent access |
| Where typically observed | DATABASECHANGELOGLOCK, Liquibase lock-check commands | pg_stat_activity, pg_locks, or corresponding DBMS views |
| Source of conflict | Another Liquibase process | Application transactions, DBA SQL, migrations, long queries |
| How it ends | Liquibase process finishes/releases lock properly | Transaction ends, SQL is canceled/errors, DBMS releases lock per rules |
| Risk of mishandling | Releasing Liquibase lock while a real job still runs | Killing the wrong session, losing transactions, or disrupting the app |
| Corresponding timeout | Wait limit to acquire changelog lock | Lock timeout, statement/query timeout, and DBMS policy |

**First diagnostic rule:** identify **which kind of lock** is being waited on before choosing commands or remediation policies.

## 3. Wait-Time Layers in a Migration Run

A pipeline typically goes through multiple steps, each with its own timeout.

~~~text
CI/CD job timeout (entire execution session)
  |
  +-- Connect to database: connect/login timeout
  |
  +-- Wait for Liquibase lock: changelog lock wait limit
  |
  +-- Read changelog and evaluate preconditions
  |
  +-- Each SQL statement:
  |     +-- Wait for DBMS lock: lock timeout
  |     +-- Execute SQL statement: statement/query timeout
  |     +-- Transaction: transaction / idle-in-transaction policy
  |
  +-- Post-deployment schema/data verification
  |
  +-- Write logs, status, and result notifications
~~~

| Layer | Protects Against | Does Not Guarantee |
|---|---|---|
| JDBC connection/login timeout | Waiting indefinitely to establish a connection | Limiting the duration of a DDL statement already started |
| Liquibase changelog lock wait | Waiting forever when another job holds the changelog lock | Limiting DBMS table locks |
| DBMS lock timeout | Waiting past a threshold to acquire a DBMS lock | Limiting total SQL execution time after the lock is acquired |
| DBMS statement timeout | Bounding statement duration per DBMS mechanism | Guaranteeing the whole job completes within that time |
| Transaction/idle timeout | Preventing hung or overly idle transactions per policy | Replacing rollback plans and data verification |
| Socket/network read timeout | Waiting infinitely for a network response per driver policy | Knowing whether the server-side statement already completed |
| CI/CD job timeout | Halting a job that exceeds overall runtime | Auto-recovering schema or clearing all server locks |

Timeouts **do not simply add up linearly**. For instance, PostgreSQL's `lock_timeout` applies per lock-acquisition attempt; a changeset with multiple SQL statements can hit multiple waits. Statement timeouts can likewise apply per statement. Thus, you need both an **overall job budget** and smaller limits per step.

## 4. Waiting for DATABASECHANGELOGLOCK

### 4.1. When Must a Process Wait?

Common scenarios:

- Two CI/CD jobs run `liquibase update` concurrently against one database.
- Multiple Spring Boot application replicas boot simultaneously and trigger Liquibase.
- A previous job is still executing a very long DDL statement.
- A previous job terminated abnormally and the changelog lock state was not released as expected.
- Jobs sharing the same database lack deployment-order coordination.

Liquibase has wait, retry-acquisition, and timeout-limit mechanisms; **property names, units, and defaults depend on the Liquibase version and CLI/API invocation method**. In some CLI versions, settings such as **changelog lock wait time in minutes** and **changelog lock poll rate** are configurable. Never copy values or option names from documentation for a different version without verifying.

There are two separate operational questions:

1. **Wait at most how long?** Set a limit aligned with release schedules and SLOs.
2. **Retry acquiring the lock how often?** Polling too tightly creates unnecessary check queries; polling too sparsely delays resuming right after the lock is released.

### 4.2. Inspecting the Liquibase Lock

Common CLI command example:

~~~bash
liquibase --defaults-file=liquibase.properties list-locks
~~~

This checks the changelog lock per your CLI version's support. You can also inspect the DATABASECHANGELOGLOCK table with a **read-only** query if policy allows:

~~~sql
SELECT id, locked, lockgranted, lockedby
FROM databasechangeloglock;
~~~

In PostgreSQL, the SQL above uses an unquoted table name; actual table/schema names depend on Liquibase configuration and DBMS identifier rules. If Liquibase uses a separate schema for history tables, query that schema.

**Never infer that a LOCKED = true row is always a stale lock.** A valid process may still be running while the DBMS processes a long DDL statement.

### 4.3. Should You Use release-locks?

Liquibase provides the **release-locks** administrative command for cases where a changelog lock must be cleared after an incident. However:

- First confirm **no Liquibase process is actually still running** against that database.
- Investigate DBMS sessions and any partially applied migration state.
- Ensure proper permissions and incident process; log any manual release action.
- Releasing the changelog lock **does not cancel SQL waiting on DBMS locks** and **does not restore data**.
- Afterward, verify DATABASECHANGELOG, actual schema, and consistency before running update again.

The command can be run once safety is verified:

~~~bash
liquibase --defaults-file=liquibase.properties release-locks
~~~

This is a **conditional remediation command**, not a default step in every pipeline. Never automatically invoke release-locks after every timeout: doing so can break coordination while the real job is still unfinished.

## 5. DBMS Lock Timeout: Avoiding Infinite Table Lock Waits

### 5.1. PostgreSQL Example

PostgreSQL supports the **lock_timeout** parameter. If a statement must wait longer than the threshold to acquire a lock, the statement is aborted with an error.

In an isolated PostgreSQL session for testing:

~~~sql
SHOW lock_timeout;
SHOW statement_timeout;
SHOW idle_in_transaction_session_timeout;
~~~

Example applying limits to **a controlled transaction**:

~~~sql
BEGIN;
SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '2min';

-- Run only on a lab database; confirm app.orders exists.
ALTER TABLE app.orders
    ADD COLUMN note_for_lab VARCHAR(100);

COMMIT;
~~~

Here:

- **SET LOCAL** is scoped to the current transaction.
- If the required lock cannot be acquired within the specified time, PostgreSQL aborts the command and the transaction enters an error state requiring **ROLLBACK** before continuing in the same session.
- If the command exceeds `statement_timeout`, PostgreSQL can abort it for execution timeout; that is a different cause than `lock_timeout`.
- Testing must be confined to a learning database/schema.

**Common pitfall when bringing this into Liquibase:** you cannot put `SET LOCAL` in changeset A and expect it to still apply in changeset B. Liquibase normally manages transactions at the changeset level; once transaction A ends, `SET LOCAL` expires. To apply a timeout policy consistently, determine how it is attached to **the exact session/transaction executing the DDL**, per your Liquibase, JDBC, and DBMS versions.

### 5.2. SET, SET LOCAL, and Role Configuration

| PostgreSQL Configuration Method | Scope | Notes |
|---|---|---|
| SET lock_timeout = '3s' | Current session | Affects only the connection that actually receives the SET command |
| SET LOCAL lock_timeout = '3s' | Current transaction | Expires when transaction ends; must sit inside an active transaction |
| ALTER ROLE ... SET lock_timeout | New sessions for that role per PostgreSQL rules | Policy persists at DBMS level; requires privileges and impact review for other workloads |
| Connection/session setting on JDBC connect | JDBC session opened with given parameters | Must verify driver syntax, precedence, and that the timeout took effect |

Do not let terminal/psql profiles trick you into thinking timeouts are configured for Liquibase: the CLI may open a completely different JDBC connection. Verify with **SHOW** or an equivalent check **on the exact connection and role running the migration**.

### 5.3. Relationship Between lock_timeout and statement_timeout

In PostgreSQL, `lock_timeout` bounds lock acquisition wait time, while `statement_timeout` bounds overall statement execution time per PostgreSQL rules. If `statement_timeout` is shorter than or equal to `lock_timeout`, the statement may hit `statement_timeout` first, leaving `lock_timeout` unable to provide distinct diagnostics.

Illustrative example:

~~~text
lock_timeout       = 3 seconds
statement_timeout  = 120 seconds
CI job timeout     = 20 minutes
~~~

A DDL statement waiting over 3 seconds for a lock errors before reaching the 120-second limit. Once it acquires the lock, it can still be canceled if execution exceeds 120 seconds. These are illustrative budgets, **not** default settings or values suitable for every migration.

**Note:** `lock_timeout` can apply to multiple lock acquisition attempts within a single statement; it is not necessarily a cumulative lock-wait cap across the entire migration.

## 6. SQL Statement Timeouts and Transaction Timeouts

### 6.1. Statement Timeout

An ALTER TABLE may acquire its lock immediately and then perform a time-consuming table scan, constraint validation, or structure rebuild. **statement_timeout** limits how long a SQL statement can run per database policy.

However:

- Too short a timeout causes valid migrations to abort repeatedly.
- Too long a timeout can leave the application blocked for extended periods or distort CI/CD runtime expectations.
- An aborted statement does not guarantee earlier changes in other changesets were rolled back.
- On DBMSs with auto-committing DDL, post-error state can differ from PostgreSQL.

Test on a data copy matching production size and indexes to pick sensible thresholds rather than guessing timeouts arbitrarily.

### 6.2. Long Transactions and Idle in Transaction

The longer a transaction holds locks, the more likely it creates wait queues. In particular, a PostgreSQL session in the **idle in transaction** state can hold locks even while running no active SQL.

You can use **idle_in_transaction_session_timeout** to mitigate some forgotten transactions, though you must understand its impact on applications, dropped connections, and transaction rollbacks.

A transaction actively running SQL is not idle; idle timeouts do not replace `statement_timeout`. For migrations, avoid complex multi-step changesets and manual pauses while transactions remain open.

### 6.3. runInTransaction in Liquibase

On supporting DBMSs, Liquibase defaults to attempting each changeset inside a transaction per DBMS capability. The **runInTransaction** attribute alters this mechanism when needed.

Annotated configuration example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 021-update-order-state
      author: platform-team
      runInTransaction: true
      changes:
        - sql:
            sql: |
              UPDATE app.orders
              SET status = 'ARCHIVED'
              WHERE status = 'LEGACY';
~~~

**This is solely a syntax example**, not a recommendation to run such a broad UPDATE in production. Updating many rows can hold row locks, generate heavy WAL/redo, and slow application transactions. Evaluate batching, indexes, row counts, service impact, and verification procedures.

**runInTransaction: false** is not a general way to avoid locks. It can leave statements partially applied on error, making recovery harder. Only use it when required by the DBMS for specific operations (e.g., certain online/concurrent DDL) with a cleanup plan for partial states.

## 7. Connection Timeouts and Socket Timeouts Are a Different Issue

Before Liquibase even reads the changelog or requests locks, JDBC must connect to the database. Drivers provide options to bound:

- Time waiting to **open a TCP connection**.
- Time waiting for **login/authentication**.
- Time waiting to **read server responses** over the socket.
- Time waiting to borrow a connection from a **pool** when pooling is used.

These timeouts are not equivalent to `lock_timeout` or `statement_timeout`. For example, if a JDBC socket times out while the database is still processing DDL, you enter a state where **you cannot be sure whether the server-side SQL finished or not**. In that situation, never blindly re-run update out of habit; inspect sessions, DB state, and Liquibase history.

In Spring Boot, HikariCP's **connectionTimeout** (when using HikariCP) primarily controls how long a caller waits for a connection from the pool. It does not set PostgreSQL's `lock_timeout` for DDL. Application-layer transaction settings also do not automatically apply to Liquibase if Liquibase uses a separate connection.

**Principle:** tie each timeout to the exact process, connection, driver, and task it actually governs.

## 8. CI/CD Job Timeouts and Overall Deployment Budgets

A pipeline needs an overall time limit to prevent a hung job from running past maintenance windows. Yet canceling a job externally does not mean the DBMS finished rolling back or closed every session.

Illustrative budget example:

| Item | Illustrative Threshold | Action When Exceeded |
|---|---|---|
| Open connection | 10 seconds | Report connection error; do not retry update indefinitely |
| Wait for changelog lock | 5 minutes | Inspect lock-holding job; do not auto-release |
| Wait for a DBMS lock | 3 seconds | Stop and identify blocker; do not immediately raise timeout |
| Execute a SQL statement | 2 minutes | Inspect SQL, plan, and data scale |
| Entire migration job + post-checks | 20 minutes | Stop orchestration; inspect state before retrying |

These numbers solely illustrate differences across budget tiers. A migration building an index on a huge table may require completely different timing, maintenance windows, and approvals.

Do not treat "5 min changelog wait + 3 sec lock + 2 min statement" as an **absolute job cap**: there may be multiple changesets/SQL statements and multiple waits. Establish both an overall cap, retry counts, backoff intervals, and post-failure verification criteria.

### 8.1. Is Retrying Safe?

Liquibase identifies changesets by id, author, changelog path, and history in DATABASECHANGELOG. This prevents re-running validly completed changesets. However, when DDL fails after partial execution—especially on DBMSs that do not roll back DDL as expected—history may **not fully match** live objects.

Therefore, retry only after you have:

1. Confirmed the prior process terminated.
2. Checked the changelog lock and any remaining active SQL sessions.
3. Inspected affected structures/data.
4. Reconciled pending changesets with DATABASECHANGELOG.
5. Understood the effect of re-executing each statement.

Never auto-retry infinitely after timeouts, deadlocks, or dropped connections.

## 9. Monitoring Lock-Waiting Sessions in PostgreSQL

### 9.1. Observing pg_stat_activity

On PostgreSQL, you can inspect running or waiting sessions:

~~~sql
SELECT
    pid,
    usename,
    application_name,
    state,
    wait_event_type,
    wait_event,
    now() - query_start AS query_age
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY query_start NULLS LAST;
~~~

**query_age is not exact lock wait time.** It measures elapsed time since `query_start` in that session; the statement may have spent time both executing and waiting. `wait_event_type` and `wait_event` show the wait state at sampling time. Viewing full details of other sessions requires appropriate monitoring/admin privileges.

Avoid dumping full query texts indiscriminately into monitoring logs if they may contain sensitive customer data or literals.

### 9.2. Identifying Blocking Sessions

PostgreSQL provides the **pg_blocking_pids** function to identify sessions potentially blocking another session:

~~~sql
SELECT
    a.pid AS waiting_pid,
    a.usename AS waiting_user,
    a.application_name,
    a.wait_event_type,
    a.wait_event,
    pg_blocking_pids(a.pid) AS blocking_pids,
    now() - a.query_start AS query_age
FROM pg_stat_activity AS a
WHERE a.datname = current_database()
  AND cardinality(pg_blocking_pids(a.pid)) > 0
ORDER BY a.query_start NULLS LAST;
~~~

This returns each waiting PID alongside an array of blocking PIDs per PostgreSQL mechanics. Operators can use those PIDs to inspect session state, transaction type, and owning application. Never conclude a session is "at fault" solely because it appears in this list: it may be a legitimate transaction executing business logic.

A blocking chain can form:

~~~text
Transaction A holds lock on app.orders
           |
           +--> Liquibase B waits on ALTER TABLE
                    |
                    +--> Transaction C waits on the same object
~~~

Merely raising the timeout for B can lengthen the wait queue; the root issue lies in transaction A or a deployment plan lacking a safe window.

### 9.3. pg_locks and Metadata

The **pg_locks** view reports lock requests and granted status. It is a DBMS-level diagnostic aid; not every row in `pg_locks` maps trivially to a single locked data row, and row-level locking has distinct visibility mechanics.

To trace blocking chains, usually start with **pg_stat_activity + pg_blocking_pids**, then drill into `pg_locks`, catalogs, and deeper monitoring tools as needed.

### 9.4. Should You Terminate the Blocking Session?

Cancel a query or terminate a session only per DBA/SRE procedure and after verifying:

- Which application/job owns the session.
- What operation the transaction is performing.
- How data might roll back or impact users.
- Whether terminating it will actually release the needed lock.
- How errors will be communicated and recovered if the application fails.

Never automatically terminate backends solely because they hold locks long. Prefer addressing application-level transactions or scheduling migrations appropriately before taking forceful action.

## 10. Distinguishing Timeouts, Deadlocks, and Connection Errors

| Symptom | Typical Nature | What to Inspect |
|---|---|---|
| Liquibase waits on DATABASECHANGELOGLOCK | Another Liquibase holds the lock or abnormal lock state | list-locks, running processes, CI jobs |
| PostgreSQL reports lock timeout | SQL could not acquire DBMS lock within limit | pg_blocking_pids, blocking transactions, lock_timeout |
| PostgreSQL reports statement timeout | A SQL statement exceeded time limit | query plan, data, wait_event, statement_timeout |
| Deadlock detected | Multiple transactions wait on locks in a cycle | Statements and lock order across transactions, retry policy |
| Connection refused/timeout | Network or connection setup failure | host, port, firewall, DB health, driver |
| Socket read timeout | Client did not receive timely response | Server-side query/session state, network, logs |
| Job timeout | Orchestrator killed the job | Whether process/DB session still runs |
| Out of memory/disk full | Insufficient DBMS or runner resources | CPU, memory, temp files, WAL/redo, disk capacity |

On PostgreSQL, timeouts or deadlocks can report distinct SQLSTATE codes, such as **55P03** for lock not available, **57014** for query canceled, and **40P01** for deadlock detected. Exact codes and messages depend on root cause, DBMS, and how the driver surfaces errors; inspect raw messages in logs before deciding to retry.

**A deadlock is not "waiting too long."** The DBMS detects a wait cycle and actively aborts one transaction. Raising timeouts does not fix the cause of a deadlock; adjust access/locking order or transaction design instead.

## 11. Impact of Migration Type on Lock Duration

| Operation | Primary Risks | Preparation Measures |
|---|---|---|
| ALTER TABLE add column | Can require strong table lock despite brief metadata edit | Test on real DBMS/version; choose low-traffic window |
| ALTER TABLE add NOT NULL/CHECK | May need to scan existing data | Clean/backfill first; measure constraint validation time |
| CREATE INDEX | Uses I/O, CPU, disk; can block writes | Benchmark duration; consider online/concurrent where supported |
| DROP INDEX or DROP CONSTRAINT | DBMS-dependent; can impact queries and FKs | Check dependencies and recovery plans |
| Broad UPDATE/DELETE | Row locks, WAL/redo, vacuum/undo, replication lag | Verified batching, proper indexes, avoid long transactions |
| Data migration / type change | Table rewrites, conversions, heavy logging | Split steps, clean data, test on large data |
| CREATE OR REPLACE VIEW/FUNCTION | Can wait on metadata locks, impact consumers | Check dependencies, column/signature contracts, release timing |
| GRANT/REVOKE | Can affect access immediately | Verify roles, effective privileges, deployment order |
| Add FOREIGN KEY | Can scan data and take locks | Validate data first; use DBMS-appropriate validate strategy |

A change that is "instant" on an empty database can be slow or disruptive on a database with hundreds of millions of rows. **Liquibase describes and coordinates changes; locking behavior and resource cost are ultimately dictated by the DBMS and data state.**

## 12. Resource Limits: More Than Just Time

### 12.1. CPU and Memory

Building indexes, sorting data, scanning tables, and validating constraints can consume substantial CPU and RAM. Some DBMSs allocate memory **per operation** or **per worker**, so overly high settings can cause memory pressure when multiple operations run concurrently.

In PostgreSQL, parameters like `work_mem` or `maintenance_work_mem` govern specific operations, yet **are not hard RAM caps for the whole database**. Never crank them up recklessly just to speed up one migration without evaluating total connections and parallel tasks.

### 12.2. I/O, Temporary Files, and Disk Capacity

Large indexes, sorts/hashes, bulk updates, and transaction logging all drive I/O. If data volumes, temp-file space, or WAL disks fill up, migrations can fail and impact the application too.

Monitor:

- Data volume capacity and space reserved for indexes.
- WAL/redo/transaction log volume and archiving throughput.
- Temporary files, I/O throughput, and storage latency.
- Storage consumed by replicas, backups, and snapshots.
- Replication lag when migrations generate high change rates.

Do not treat `statement_timeout` as a disk-space limit: an operation can consume massive resources well before hitting the timeout.

### 12.3. Connection Counts and Concurrency

A CI pipeline running multiple migration jobs concurrently can cause lock waits even with spare CPU. Multiple Spring Boot replicas starting at once add connections and startup pressure.

Best practices:

- Assign **one migration owner** per database/release.
- Limit concurrency at the orchestration layer rather than relying solely on DATABASECHANGELOGLOCK.
- Size JDBC/pool settings appropriately; separate runtime apps from migration jobs.
- Avoid spawning excess workers to "speed up" DDL when the DBMS serializes operations anyway.
- Set limits per environment, especially production.

### 12.4. CI Runner Resources

Runners also have memory, CPU, lifetime, and log artifact limits. If the CLI process is killed by OOM or job timeout, the database may still retain active sessions/transactions requiring inspection. Never conclude a migration rolled back solely from the runner's exit code.

## 13. Tuning Migrations to Reduce Lock Duration

### 13.1. Phased Changes

The **expand–migrate–contract** strategy reduces heavy lock durations and application conflict risk:

1. **Expand:** create new structures while remaining compatible with the old application.
2. **Migrate:** backfill data per plan, tracking progress and limiting impact.
3. **Verify:** check data, services, query plans, and replication health.
4. **Contract:** drop old structures in a later release once no consumers rely on them.

Do not cram adding columns, backfilling millions of rows, creating constraints, renaming, and dropping old columns into one long transaction just to have one changeset.

### 13.2. Batched Backfills

Instead of a single-transaction full-table UPDATE, plan small batches keyed by a stable column. Batch sizing, stop conditions, repeatability, and checkpoints must be designed explicitly:

- Each batch bounds row count or ID range.
- Criteria confirm rows were processed without gaps.
- Stay consistent with the application concurrently writing new rows.
- Record progress reliably where workflow permits.
- Support safe stopping and resuming after incidents.

**Liquibase does not automatically turn a changeset UPDATE into a multi-transaction batched backfill.** If processing requires many batches/transactions, use a dedicated job or structured migration sequence instead of slapping `runInTransaction: false` onto one huge SQL statement.

### 13.3. Preparing Indexes Before Constraints

Some DBMSs allow creating a less-blocking index first and then backing a constraint with it. This depends on DBMS/version and specific SQL; carefully verify transaction boundaries and privileges.

On PostgreSQL, **CREATE INDEX CONCURRENTLY** reduces some blocking but cannot run inside a regular transaction block. In Liquibase it may need a dedicated changeset with **runInTransaction: false**. If it fails, it can leave an invalid index requiring controlled inspection and cleanup before retrying.

Never assume every `CREATE INDEX` is "online" and zero-impact on applications.

## 14. Hands-On Example: Simulating Lock Waits in a PostgreSQL Lab

**Perform only on a disposable test database**, never run lock-holding simulations on production.

Prepare the `app.orders` table in a lab database. Open **two separate PostgreSQL sessions**.

### 14.1. Session A: Intentionally Hold a Table Lock

~~~sql
BEGIN;
LOCK TABLE app.orders IN ACCESS EXCLUSIVE MODE;

-- Keep transaction open briefly to test Session B.
-- After testing, finish with COMMIT or ROLLBACK.
~~~

Session A requested a strong lock on `app.orders`. If other transactions are using the table, `LOCK` itself may wait. Use an isolated lab environment away from real workloads.

### 14.2. Session B: Test Lock Wait Limits

~~~sql
BEGIN;
SET LOCAL lock_timeout = '2s';
SET LOCAL statement_timeout = '30s';

ALTER TABLE app.orders
    ADD COLUMN lock_demo_flag BOOLEAN;

-- If ALTER TABLE times out, run ROLLBACK;
-- If it succeeds, COMMIT only if you want to keep the lab change.
~~~

While Session A holds the conflicting lock, Session B fails to acquire the lock and receives a lock timeout error. Once transaction B is in an error state, run:

~~~sql
ROLLBACK;
~~~

Then end transaction A:

~~~sql
COMMIT;
~~~

Before retrying, verify whether `lock_demo_flag` already exists. Never repeat `ALTER TABLE` without checking actual state.

### 14.3. Observe and Explain

While Session B waits, use a separate observer session to run the **pg_blocking_pids** query from section 9. Questions to answer:

- Which session is waiting? Which session holds the lock?
- Why did `lock_timeout` trigger instead of `statement_timeout`?
- If `lock_timeout` were set very high, how could other application requests be affected?
- Does a CI job timeout automatically terminate transaction A?
- Should you run `liquibase release-locks` in this situation?

**Conclusion:** no. This is a **DBMS lock** conflict in the experiment; `release-locks` addresses the **Liquibase changelog lock**, not session A's ACCESS EXCLUSIVE lock.

## 15. Liquibase Example: Checking Timeout Policy Before DDL

A changeset can require that the PostgreSQL session running the migration has a non-zero `lock_timeout`. This example is an **extra configuration guardrail**, not an exact threshold enforcer:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 015-add-order-note
      author: platform-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - dbms:
            type: postgresql
        - tableExists:
            schemaName: app
            tableName: orders
        - sqlCheck:
            expectedResult: "1"
            sql: |
              SELECT CASE
                  WHEN current_setting('lock_timeout') <> '0' THEN 1
                  ELSE 0
              END
      changes:
        - addColumn:
            schemaName: app
            tableName: orders
            columns:
              - column:
                  name: note
                  type: VARCHAR(500)
      rollback:
        - dropColumn:
            schemaName: app
            tableName: orders
            columnName: note
~~~

**Assumptions:** PostgreSQL recognizes `current_setting('lock_timeout')`, the table/column align, and the migration connection already received a timeout policy. In PostgreSQL, **0** disables lock timeout; a non-zero value indicates a limit is set, though it does not prove the value matches your SLO.

Caveats:

- The precondition checks only the evaluating session, **not** all other sessions on the server.
- If a system sets timeout via `SET LOCAL` in a different transaction that already ended, the check may fail.
- If the `note` column already exists while the changeset is absent from DATABASECHANGELOG, `addColumn` can still fail; verify actual schema state too.
- A `dropColumn` rollback can erase data written after the column was created, so it is not automatically safe in production.
- Checking timeouts does not replace evaluating locks, disk, privileges, and DDL duration.

In practice, teams can check **statement_timeout**, DBMS version, account, and target database in a dedicated preflight step. Never tweak a changelog to use a bad timeout value just to "get past" a precondition.

## 16. Spring Boot and Multiple Replicas Starting Simultaneously

In a Spring Boot app with Liquibase integrated, migrations may run during startup. A cluster booting multiple replicas at once causes multiple processes to read/coordinate the same changelog.

Possible effects:

- Replica A acquires DATABASECHANGELOGLOCK and runs migrations.
- Replicas B/C wait for the lock or fail if wait limits are exceeded.
- Orchestrator startup/liveness/readiness policies may restart waiting replicas before the migration finishes.
- While DDL waits on a table lock, old application instances still serve requests and can form a blocking chain.
- If a startup job is killed by timeout, inspect database state before retrying.

**Architectural choice:** if migrations carry long-duration risk, consider having the CI/CD pipeline run Liquibase once in a controlled job, then starting application replicas with production auto-migration disabled. Example Spring Boot property:

~~~yaml
spring:
  liquibase:
    enabled: false
~~~

This is merely **a partial configuration snippet** for cases where a dedicated job owns migrations. For environments intending the app to self-migrate, `enabled` can stay on by design, provided you manage timeouts, readiness, concurrency, and Liquibase datasource privileges.

Do not confuse HTTP request timeouts, connection pool timeouts, or business-code transaction annotations with Liquibase command timeouts. They operate across different execution layers and connections.

## 17. Risk-Bounded CI/CD Workflow

A production pipeline should define **inputs**, **safety thresholds**, and **stop gates**:

1. **Pin artifacts:** changelog commit, Liquibase/Java/JDBC driver versions, and environment config.
2. **Assign one migration owner:** avoid parallel jobs against the same database, especially with multiple services sharing a schema.
3. **Verify target:** actual host, database, schema, user, and privileges. A job named "prod" does not prove the right target.
4. **Inspect lock state:** check running jobs, DATABASECHANGELOGLOCK, and long-waiting DBMS sessions.
5. **Validate changelog:** check syntax, changeset identifiers, and preconditions.
6. **Preview changes:** run `status`, `update-sql`, and review DDL, indexes, backfills, and rollbacks.
7. **Benchmark on representative environment:** test duration, locks, disk, CPU, WAL/redo, and replication lag.
8. **Set layered timeouts:** JDBC connection, Liquibase lock wait, DBMS lock/statement, transaction policy, and total job.
9. **Prepare rollback/forward fix and backups:** confirm step-by-step recoverability and data impact.
10. **Observable execution:** log SQLSTATE or DBMS errors, wait durations, executed changeset count, and blocking sessions.
11. **Post-checks:** DATABASECHANGELOG, schema structure, data, app performance, and replication.
12. **Verified incident closure:** before retrying, confirm prior jobs/sessions finished and DB state is sound.

Illustrative CLI commands:

~~~bash
liquibase --defaults-file=liquibase.properties validate
liquibase --defaults-file=liquibase.properties status --verbose
liquibase --defaults-file=liquibase.properties update-sql
~~~

Only once review passes and approval is granted:

~~~bash
liquibase --defaults-file=liquibase.properties update
~~~

Command syntax and option names vary across Liquibase versions; older docs sometimes use `updateSQL`. **validate does not estimate lock times**, and **update-sql does not guarantee live statements will acquire locks within production budgets**.

## 18. Key Metrics to Observe

| Metric | Signal | Why Monitor |
|---|---|---|
| Time waiting for DATABASECHANGELOGLOCK | Longer than expected wait | Parallel job active or unreleased lock |
| DBMS sessions waiting on locks | Increasing or prolonged | Migration may be blocking or blocked |
| SQL execution duration | Exceeds benchmark | Data volume, plan, or resources changed |
| Active connection count | Near limit | App startup or migration competing for connections |
| CPU, RAM, swap | Abnormal spikes | Query/index build may be too resource-heavy |
| Disk/WAL/redo usage | Rapid growth, near full | Risk of write failures and DBMS outage |
| Temporary files/I/O latency | Spikes during sort/hash/index | Need to adjust method or execution window |
| Replication lag | Prolonged during/after backfill | Replicas falling behind change logs |
| Error count, SQLSTATE, timeout type | Rising above baseline | Diagnose root cause and decide stop gates |
| Post-error migration state | DATABASECHANGELOG vs live schema | Prevent unsafe retries on uncertain state |

A good dashboard distinguishes **waiting on changelog lock**, **waiting on DBMS lock**, and **executing heavy SQL**. Showing only "migration duration = 10 minutes" is not enough to decide the next step.

## 19. Incident Plan When a Migration Exceeds Time Limits

### 19.1. Step 1 — Identify the Bottleneck

Read Liquibase logs and DBMS logs to answer: is it connecting, requesting the changelog lock, waiting on a table lock, or executing SQL? Only then pick the matching inspection tool.

### 19.2. Step 2 — Confirm Whether the Prior Run Still Exists

Check CI jobs, CLI processes, Spring Boot pods, JDBC sessions, and DBA activity. If a job is still running, do not start another job or release the changelog lock merely because "no new logs appeared."

### 19.3. Step 3 — Assess Termination Risk

A statement modifying huge amounts of data may trigger a long rollback. A `CREATE INDEX CONCURRENTLY` may leave a partial index behind. On DBMSs with implicit-commit DDL, part of the changes may already have committed. Consult the recovery runbook for that migration type.

### 19.4. Step 4 — Pause Retries and Inspect Actual State

Compare:

- Is **DATABASECHANGELOGLOCK** still locked?
- Which changesets are recorded in **DATABASECHANGELOG**?
- Do the target columns/tables/indexes/functions already exist?
- Was data partially converted?
- Are users/apps hitting errors or are lock queues growing?
- Are backups, replicas, and transaction logs sufficient to recover?

### 19.5. Step 5 — Choose How to Proceed

Depending on the situation:

- Wait for a valid blocking transaction to finish within the maintenance window.
- Reschedule the migration for a less-contended window.
- Optimize SQL or split the backfill into checkpointed batches.
- Increase timeouts **with verification** if the operation is healthy and simply needs more time.
- Roll back or forward fix if the schema changed unexpectedly.
- Clear a **stale DATABASECHANGELOGLOCK** only after verifying no holder remains.
- Hand off to DBA/SRE to intervene on DBMS sessions when genuinely needed and risk-assessed.

Never assume "bump every timeout to 1 hour" fixes the root cause.

## 20. Common Mistakes

| Mistake | Why Dangerous? | Correct Approach |
|---|---|---|
| Seeing Liquibase wait and immediately running release-locks | Can break coordination while job still runs | Verify holder and SQL state first |
| Treating DATABASECHANGELOGLOCK as a DDL table lock | Uses the wrong diagnostic tools | Separate Liquibase lock from DBMS locks |
| Equating lock_timeout with statement_timeout | One bounds lock wait, the other bounds SQL execution | Configure each budget separately |
| Raising timeout during prolonged DBMS blockers | Can lengthen blocking chains and hurt SLOs | Identify blockers and adjust deployment timing |
| Using SET LOCAL in an earlier changeset expecting it to persist | SET LOCAL only lives inside one transaction | Apply policy on the actual session/transaction needed |
| Treating JDBC connection timeout as a DDL timeout | Connecting and executing are separate phases | Check driver, DBMS, and job settings accurately |
| Running a huge backfill in one transaction | Holds locks/logs long, hard to roll back | Use verified batches with idempotency/checkpoints |
| Setting runInTransaction: false to go "faster" | Can leave partially applied state | Use only when required, with a recovery plan |
| Auto-retrying after a socket timeout | Unknown whether server finished the SQL | Inspect sessions, schema, and history before retrying |
| Timing on an empty DB and applying straight to production | Workload, indexes, and data size differ | Test on representative data and DBMS |
| Ignoring disk/WAL/replication lag | Can exhaust resources before timeout hits | Budget I/O and storage |
| Letting multiple services migrate the same DB | Lock contention and hard release coordination | Single migration owner and serialized jobs |
| Using MARK_RAN to skip timeout errors | History can misrepresent schema state | Investigate and fix migration cleanly |

## 21. Scenario Analysis Exercises

**Scenario A — Two Jobs Updating the Same Database**

Pipelines for services A and B run Liquibase concurrently against the same database. Job A is migrating; job B waits on DATABASECHANGELOGLOCK and times out.

**Analysis:** first verify whether A is still active and whether each service's changelog history is properly designed. B must not release A's lock; coordinate jobs, avoid parallel runs, or establish clear database ownership. If A already failed, inspect actual state before letting B retry.

**Scenario B — Small DDL Hitting Lock Timeout**

`ALTER TABLE ADD COLUMN` on PostgreSQL is expected to be a quick metadata change, yet repeatedly fails after 3 seconds.

**Analysis:** many DDL statements still require strong locks and may wait on application transactions holding table locks. Use `pg_blocking_pids` and `pg_stat_activity` to find the blocker. Fixes include resolving long transactions, choosing a maintenance window, or coordinating with apps; raising timeouts is not automatically safe.

**Scenario C — An UPDATE Taking Many Minutes**

A changeset updates several million rows, saturating I/O and spiking replication lag.

**Analysis:** `statement_timeout` only caps runtime; it does not reduce actual workload. Check indexes, row counts, batching, WAL, rollback cost, replication, and off-peak scheduling. Move to a dedicated backfill if a single Liquibase changeset is unsuitable.

**Scenario D — Runner Reports Timeout Yet DBMS Session Remains**

The CI job is killed on timeout; DATABASECHANGELOG has not recorded the new changeset, yet the DBMS still has a session running SQL or partial changes already applied.

**Analysis:** do not retry immediately. Inspect processes/sessions, schema and data changes, transaction status, DATABASECHANGELOG, and DATABASECHANGELOGLOCK. Proceed only once completion level and partial-state handling are clear.

**Scenario E — Simultaneous Startup of Many Spring Boot Replicas**

Five replicas boot with Spring Liquibase enabled. One replica runs a long migration; the other four fail readiness in time and are restarted by the orchestrator.

**Analysis:** review migration ownership, readiness/startup timeouts, and rollout orchestration. For long DDL, a dedicated migration job prior to application deploy is often better. Never raise app startup timeouts indefinitely without measuring impact.

## 22. Checklist Before Running a Lock-Risky Migration

- [ ] I know the target database, schema, role, and DBMS version.
- [ ] I distinguish DATABASECHANGELOGLOCK from DBMS locks.
- [ ] Only one job is authorized to coordinate migrations on the database per release.
- [ ] I inspected Liquibase lock state and DBMS sessions prior to update.
- [ ] Timeouts for connection, changelog wait, DBMS lock wait, SQL statement, and total job are layered explicitly.
- [ ] Timeout policies apply to the actual connection/transaction running Liquibase, not just another terminal.
- [ ] I understand `statement_timeout` does not replace `lock_timeout` and vice versa.
- [ ] Changesets with backfills, indexes, constraints, or long DDL were tested on representative data.
- [ ] CPU, RAM, disk, WAL/redo, I/O, and replication lag metrics exist to inform stop decisions.
- [ ] I reviewed SQL via `validate`, `status`, and `update-sql` for the matching Liquibase version.
- [ ] I know the DBMS's level of DDL transaction support and which changesets use `runInTransaction: false`.
- [ ] I have backups, rollback/forward fixes, and a runbook if SQL aborts mid-run.
- [ ] Responsible operators can identify blocking sessions via DBMS tools and contact owners.
- [ ] No changelog locks are released, DB sessions killed, or retries run while state is unclear.
- [ ] Post-deployment checks cover schema, data, DATABASECHANGELOG, and application logs.
- [ ] No secrets appear in SQL, logs, or CI/CD artifacts.

## 23. Conclusion

**Lock wait times, timeouts, and resource limits** are migration design concerns, not mere emergency knobs to twist after a deployment hangs. Liquibase uses **DATABASECHANGELOGLOCK** to coordinate update runs, while the DBMS applies transaction and DDL locks to objects and data. Each layer has its own timeouts, symptoms, and remedies; a job can hold the Liquibase lock and still wait on a table lock.

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, reliable migration operations require defining **lock-wait budgets**, **SQL statement limits**, **CPU/I/O/disk budgets**, **job concurrency bounds**, **blocking observability**, **rollback or forward-fix capability**, and **retry conditions**. When changes are tested on representative data, deployed sequentially, and monitored across both Liquibase and the DBMS, teams reduce outage risk and keep migration history accurate across dev, test, production, and Spring Boot/CI/CD.
