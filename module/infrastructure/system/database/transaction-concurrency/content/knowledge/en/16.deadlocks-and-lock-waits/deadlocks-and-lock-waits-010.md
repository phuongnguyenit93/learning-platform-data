# Reading Deadlock Evidence to Identify Involved Statements and Resources

When multiple transactions access data concurrently, a transaction may have to wait for a lock held by another transaction. If transactions form a wait cycle where no transaction can proceed, the database management system (DBMS) detects a **deadlock** and typically aborts one transaction as the victim to break the wait cycle.

To address the true cause, you must read the evidence recorded by the DBMS: which transactions participated, which statements were running, which resource each transaction held, which resource each was waiting for, and which transaction the DBMS chose as the victim. Looking solely at a "deadlock detected" message or a wait type name is rarely enough to tell whether the bug lies in a statement, access order, or data design.

This article explains how to read deadlock graphs and lock wait information, and maps them to tools in SQL Server, PostgreSQL, and MySQL/InnoDB. Column names, resource types, and evidence storage vary across DBMSs and versions; always consult the exact diagnostic sources of the running system.

## 1. Distinguishing Lock Waits from Deadlocks

A **lock wait** occurs when a transaction requests a lock that is currently held in an incompatible mode. The waiting transaction can proceed once the lock-holding transaction commits, rolls back, or releases the lock per DBMS rules.

A **deadlock** occurs when a wait cycle exists. Each transaction in the cycle is waiting for a resource held by another transaction in the same cycle. No transaction can make progress on its own to free resources for the next transaction.

Example of two transactions updating two accounts in reverse order:

```text
Transaction A                    Transaction B
     |                                 |
     | locks Account 101 row           |
     |                                 | locks Account 202 row
     | requests lock 202               |
     | must wait for B                 |
     |                                 | requests lock 101
     |                                 | must wait for A
     +------------- DEADLOCK ----------+
```

Wait diagram:

```text
      A  ──waits for lock held by──>  B
      ^                               |
      |                               |
      └──waits for lock held by───────┘
```

A single lock wait is not necessarily a deadlock. If A waits for B, while B waits for no resource held by A and can commit, that is merely a lock wait. If A waits for B, B waits for C, and C waits for A, a wait cycle has formed.

| Indicator | Lock Wait | Deadlock |
|---|---|---|
| Wait relationship | One or more transactions waiting | Closed wait cycle exists |
| Resolves when blocker commits? | Usually yes | Impossible while the cycle remains intact |
| Must DBMS choose a victim? | Not necessarily | Usually yes, to break the cycle |
| Useful evidence | Waiter, blocker, resource, and wait duration | Entire cycle, resources, lock modes, and victim |
| Typical outcome | Statement continues once lock is granted | One transaction rolls back or receives a deadlock error |

The DBMS typically detects deadlocks by tracking the wait-for graph or an equivalent mechanism. Upon detecting a cycle, the system picks one transaction as the victim. Victim selection follows internal policies such as rollback cost, priority, or work performed; do not assume the later-started transaction is always the victim.

## 2. Reading Evidence in a Fixed Sequence

A deadlock report can contain many technical fields. Reading in this sequence helps turn raw telemetry into an actionable fix:

1. **Identify the event:** timestamp, DBMS, database, version, error code, and deadlock type.
2. **Identify the transactions:** session/process IDs, transaction IDs, application, user, and transaction start times.
3. **Identify the victim:** which transaction was chosen to abort and which application received the error.
4. **Read the wait cycle:** which resource held by B is A waiting for; which resource held by A or another transaction is B waiting for.
5. **Find the statements:** identify the waiting statements and the lock-holding statements at the time of the deadlock.
6. **Decode the resources:** table, index, partition, key, page, row, metadata, or other synchronization resource.
7. **Correlate data access paths:** inspect table/index access order, predicates, execution plans, and transaction boundaries.
8. **Propose changes and re-measure:** test under the same workload to verify the cycle disappeared without introducing new bottlenecks.

Do not start by immediately modifying the victim's statement. The victim is simply the transaction the DBMS chose to break the deadlock; the transaction causing the cycle may be another one, and the root cause usually lies in how multiple flows access resources in inconsistent orders.

## 3. Understanding Deadlock Graph Structure

Many DBMSs provide a deadlock graph or an equivalently structured report. Regardless of format, a graph typically needs to answer four questions:

- Which transactions/processes participated?
- Which transaction owns the lock or resource?
- Which transaction is requesting that lock or resource?
- Which resource creates each wait edge between transactions?

Conceptual graph:

```text
              Resource R1
       owner: Transaction A
       waiter: Transaction B
                    |
                    v
              Transaction B
                    |
                    | waiting for R2
                    v
              Resource R2
       owner: Transaction B
       waiter: Transaction A
                    |
                    v
              Transaction A
```

In real reports, distinguish:

- **Owner/holder:** transaction currently holding the resource in a specific lock mode.
- **Waiter/requester:** transaction requesting the resource that has not yet been granted.
- **Lock mode:** held or requested lock mode, such as shared, update, exclusive, or a DBMS-specific mode.
- **Resource:** locked object or synchronization resource a transaction is waiting on.
- **Victim:** transaction chosen by the DBMS to abort and break the wait cycle.

A single resource can have multiple owners if their lock modes are compatible. Therefore, do not interpret an owner list as "only one transaction holds the resource." Read both the lock modes and the waiter list.

### Victim Does Not Mean Sole Culprit

The victim is the rolled-back transaction. It may simply be the smallest transaction or cheapest to roll back under DBMS policy, not necessarily a badly designed transaction. If you only change the victim's code, the cycle may reappear when the same two flows run concurrently.

Preserve both the victim's statements and the statements of all other participating transactions. Analyze the complete resource acquisition order to find which edge can be eliminated by standardizing access order or shortening lock hold times.

## 4. From Process/Session ID to SQL Statements

Session ID information only identifies the database connection at the time of the event. To understand what the transaction did, link that ID to statements, applications, and transactions.

Notable fields include:

| Field | Investigative Meaning |
|---|---|
| Session/process ID | Identifies the DB session at event time; may be reused afterward |
| Transaction ID | Identifies the transaction, useful when one session runs multiple transactions over time |
| Application name/client app | Identifies the service, worker, batch job, or app version sending the statement |
| Hostname/client address | Identifies the connection origin or worker host |
| Login/user/schema | Identifies execution identity and permission context |
| Transaction start time | Reveals long-open transactions or locks held across many steps |
| Current statement/input buffer | Running statement or most recent batch recorded |
| Execution stack/statement offset | Pinpoints the specific statement inside a batch or procedure |
| Isolation level | Explains read/write locking rules and lock duration |
| Wait type/resource | Shows wait category and the resource requested by the session |

### Current Statement vs. Preceding Statements

A transaction may execute many statements before a deadlock occurs. The statement recorded in the deadlock report is typically the statement executing at detection time, yet the transaction may still hold locks acquired by an earlier statement.

Example:

```sql
BEGIN TRANSACTION;

UPDATE Account
SET balance = balance - 100
WHERE account_id = 101;

-- Some application processing happens here.

UPDATE Account
SET balance = balance + 100
WHERE account_id = 202;

COMMIT;
```

If the transaction is waiting at the second UPDATE, it still holds the lock acquired in the first UPDATE. Looking only at the waiting statement will not reveal all resources held by the transaction. Inspect the execution stack, batch, transaction history, and resource owners in the graph.

Additionally, the recorded statement may be a stored procedure or a large batch. Use statement offsets, execution plans, or application logs to pinpoint the exact sub-statement and actual parameters. Avoid drawing conclusions from a truncated SQL snippet or missing bind values.

## 5. Decoding Locked Resources

Resource names often do not appear directly as table names or business key values. A DBMS may display internal IDs, key hashes, page numbers, partition IDs, or transaction IDs.

| Common Resource Type | What It Can Represent | Additional Lookup Needed |
|---|---|---|
| KEY / index key | A key in an index structure | Index name, table, key value, or key hash |
| RID / row identifier | Physical row location | Table/heap, file, page, and slot |
| PAGE | Data page or index page | Database, file, page ID, and owning object |
| OBJECT / TABLE | Table object or related structure | Schema, object ID, lock type, and partition |
| HOBT / partition | Internal heap or B-tree/partition in SQL Server | Mapping to partition, index, and object |
| transaction ID | Transaction holding or referenced by a lock | Session owning the transaction and its state |
| relation / tuple / transactionid | Object or row version/transaction in PostgreSQL | `pg_locks`, `pg_class`, `pg_stat_activity` |
| record / gap / next-key | Record or lock range in InnoDB | Schema, table, index, key, and query predicate |
| metadata/schema lock | Object definition or metadata | DDL, transactions using the object, and metadata lock type |

### Row Locks Do Not Always Appear as Row Names

Some DBMSs lock index records instead of directly displaying row values. In PostgreSQL, a transaction waiting on a row lock is often represented as waiting on the `transactionid` lock of the transaction holding the row version, rather than always appearing as an ungranted tuple lock row in `pg_locks`. In InnoDB, `LOCK_DATA` may display the index key value when decodable; otherwise it may be `NULL`.

Therefore, if a report shows `transactionid`, a `KEY` hash, or a page ID, do not jump to concluding that the transaction locked the "entire table." Map internal resources back to table/index metadata and the statements accessing them.

### Lock Mode Matters as Much as Resource Type

Two transactions referencing the same resource do not necessarily conflict if their lock modes are compatible. Conversely, a transaction requesting an exclusive lock may have to wait for multiple held shared locks. Read `granted/requested mode`, `lock mode`, `owner mode`, and `waiter mode` according to the DBMS format.

## 6. SQL Server: Reading XML Deadlock Graphs

SQL Server records deadlock graphs as the Extended Events `xml_deadlock_report` event. On modern versions, the `system_health` system session typically collects this event by default. You can inspect its ring buffer target:

```sql
SELECT
    XEvent.query('(data/value/deadlock)[1]') AS DeadlockGraph
FROM (
    SELECT CAST(t.target_data AS xml) AS TargetData
    FROM sys.dm_xe_session_targets AS t
    INNER JOIN sys.dm_xe_sessions AS s
        ON s.address = t.event_session_address
    WHERE s.name = N'system_health'
      AND t.target_name = N'ring_buffer'
) AS Data
CROSS APPLY Data.TargetData.nodes(
    'RingBufferTarget/event[@name="xml_deadlock_report"]'
) AS XEventData(XEvent);
```

The ring buffer has limited capacity and older data can be overwritten. For systems needing long-term evidence retention, configure Extended Events to write to an event file per operational policy, with appropriate max file size and retention bounds.

### 6.1. Sections Inside an XML Graph

An XML deadlock graph typically has three primary sections:

- `victim-list`: process(es) chosen by SQL Server as the victim.
- `process-list`: details of each participating process, such as `spid`, `waitresource`, `waittime`, `lockMode`, `transactionname`, `lasttranstarted`, `clientapp`, `hostname`, `loginname`, `inputbuf`, and `executionStack`.
- `resource-list`: contended resources and their owner/waiter lists with lock modes.

When reading the graph:

1. Extract `victimProcess/@id` from `victim-list`.
2. Find the process with the matching `@id` in `process-list` to see the victim's session and statements.
3. Inspect the remaining processes to identify lock-holding and waiting transactions.
4. In `resource-list`, cross-reference `owner-list` and `waiter-list` to construct wait edges.
5. Inspect `objectname`, `indexname`, `hobtid`, `associatedObjectId`, `fileid`, and `pageid` where present to identify tables/indexes/partitions.
6. Read `executionStack` and `inputbuf` to identify specific statements; for long batches, check offsets and corresponding SQL text.

For example, if the graph shows process A holding a `KEY` lock on index `IX_Account_CustomerId` and waiting for a `KEY` on `PK_Account`, while process B holds a lock on `PK_Account` and waits for `IX_Account_CustomerId`, check whether the two statements traverse indexes in opposite orders. Knowing merely that both touch the `Account` table is insufficient to understand the cycle.

### 6.2. Inspecting Ongoing Lock Waits

The `sys.dm_exec_requests` DMV helps inspect requests currently waiting on another session:

```sql
SELECT
    r.session_id,
    r.blocking_session_id,
    r.status,
    r.wait_type,
    r.wait_time,
    r.wait_resource,
    DB_NAME(r.database_id) AS database_name,
    s.host_name,
    s.program_name,
    s.login_name,
    txt.text AS batch_text
FROM sys.dm_exec_requests AS r
INNER JOIN sys.dm_exec_sessions AS s
    ON s.session_id = r.session_id
OUTER APPLY sys.dm_exec_sql_text(r.sql_handle) AS txt
WHERE r.blocking_session_id <> 0;
```

This query shows current live state, not a substitute for an already-occurred deadlock graph. Once SQL Server picks a victim and rolls back, the request may disappear before an operator queries the DMV.

You can inspect active locks using `sys.dm_tran_locks`, joined with `sys.partitions`, `sys.objects`, `sys.indexes`, and session info to decode resources. Appropriate DMV permissions are required on your SQL Server version.

### 6.3. Wait Types and Wait Resources

`LCK_M_*` typically indicates a request waiting on a lock. The suffix identifies the requested lock mode, yet wait type alone does not reveal who holds the lock or whether a deadlock exists. Inspect `blocking_session_id`, `wait_resource`, and the deadlock graph.

A deadlock graph can also contain non-data-lock resources, such as `exchangeEvent` involving parallel threads. In that case, do not try to force-explain the entire graph via table locking order; analyze the specific resource type and execution plan.

## 7. PostgreSQL: Deadlock Logs and Lock Views

PostgreSQL logs deadlocks as SQLSTATE `40P01` (`deadlock_detected`). Logs typically include a `DETAIL` section describing which process waited on what lock type, which process held it, and associated statements if log configuration permits.

A typical conceptual message looks like:

```text
ERROR: deadlock detected
DETAIL: Process 123 waits for ShareLock on transaction 456;
        blocked by process 789.
        Process 789 waits for ShareLock on transaction 123;
        blocked by process 123.
CONTEXT: while updating tuple (...) in relation "account"
STATEMENT: UPDATE account SET ... WHERE ...;
```

Exact messages vary by version and resource type. In the example, `ShareLock on transaction` does not mean the statement was reading the table with a normal shared lock; it can be the mechanism for waiting on another transaction to finish in order to determine the updatable row version.

### 7.1. Configuring Logs to Preserve Evidence

Commonly useful parameters:

- `log_lock_waits = on`: logs lock waits exceeding `deadlock_timeout`.
- `deadlock_timeout`: how long PostgreSQL waits before running deadlock checks; this is not an overall transaction timeout.
- `log_line_prefix`: should include PID, user, database, application name, and transaction ID where appropriate to correlate log lines.
- `log_min_error_statement`: controls the severity level at which statements are logged alongside errors; deadlocks are errors, so ensure logging retains statements.

Do not arbitrarily lower `deadlock_timeout` too aggressively in production solely to gather more logs, because more frequent deadlock checks carry overhead. Choose values suited to workload characteristics and diagnostic needs.

### 7.2. Inspecting Current Waiters and Blockers

`pg_stat_activity` provides session and statement information; `pg_blocking_pids()` finds PIDs blocking another PID:

```sql
SELECT
    a.pid,
    a.usename,
    a.application_name,
    a.state,
    a.wait_event_type,
    a.wait_event,
    now() - a.query_start AS query_age,
    pg_blocking_pids(a.pid) AS blocked_by,
    a.query
FROM pg_stat_activity AS a
WHERE cardinality(pg_blocking_pids(a.pid)) > 0;
```

This query shows active lock waits. A deadlock already detected by PostgreSQL has usually already aborted the victim, so you must read logs to reconstruct past events.

To inspect lock resources, query `pg_locks`:

```sql
SELECT
    l.pid,
    l.locktype,
    l.mode,
    l.granted,
    l.relation::regclass AS relation_name,
    l.page,
    l.tuple,
    l.transactionid,
    l.virtualxid,
    a.application_name,
    a.query
FROM pg_locks AS l
LEFT JOIN pg_stat_activity AS a
    ON a.pid = l.pid
WHERE l.granted = false
   OR l.pid IS NOT NULL
ORDER BY l.pid, l.locktype;
```

`granted = false` usually indicates a waiting request. Granted locks are also useful when cross-referencing against waiters. Not every held row-level lock appears as a human-readable `tuple` row in `pg_locks`; PostgreSQL may represent waiting on a row update via a transaction ID lock. Combine `DETAIL` logs, `pg_blocking_pids()`, `pg_stat_activity`, and `pg_locks` instead of relying on a single view alone.

### 7.3. From Relation OID to Table and Index

The `relation` column in `pg_locks` is the relation's OID when the lock type pertains to a relation. Casting to `regclass` displays the object name according to the search path. For lock types without a relation, this field can be null; read `locktype`, `transactionid`, `classid`, `objid`, and `objsubid` according to that lock type's semantics.

If logs only record `tuple` or `transactionid`, correlate `CONTEXT` and statements to identify the table/row. Do not infer business key values solely from a PID or transaction ID.

## 8. MySQL/InnoDB: `SHOW ENGINE INNODB STATUS` and Performance Schema

InnoDB detects deadlocks and selects a victim transaction to roll back. You can view the most recently detected deadlock using:

```sql
SHOW ENGINE INNODB STATUS\G
```

In the `LATEST DETECTED DEADLOCK` section, you typically find:

- Two or more participating transactions and their states.
- The most recent SQL statement executed in each transaction.
- Locks held by each transaction (`HOLDS THE LOCK(S)`).
- Locks waited on by each transaction (`WAITING FOR THIS LOCK TO BE GRANTED`).
- Involved table, index, record, or gap.
- Transaction selected as the victim.

This is useful evidence, yet it describes only the most recent deadlock stored in engine status. If multiple deadlocks happen consecutively, older events are overwritten. You can enable `innodb_print_all_deadlocks` to write every deadlock to the error log in line with operational policy.

### 8.1. Reading Record Locks, Gap Locks, and Next-Key Locks

InnoDB can use record locks on index records, gap locks on intervals between index values, and next-key locks combining records and gaps. A deadlock can arise even when two transactions do not update the exact same primary key value, because one transaction may hold or wait on a lock range tied to predicates and the index used.

In reports, details such as `index PRIMARY`, secondary index names, `lock_mode X`, `locks rec but not gap`, `gap before rec`, or `insert intention` clarify which resource type is contended. Correlate them with index scan order and WHERE predicates; table names alone are not enough.

### 8.2. Viewing Current Lock Waits in Performance Schema

On MySQL 8.0, `performance_schema.data_locks` and `performance_schema.data_lock_waits` provide active lock details and waiter/blocker relationships:

```sql
SELECT
    w.REQUESTING_ENGINE_TRANSACTION_ID AS waiting_trx,
    w.BLOCKING_ENGINE_TRANSACTION_ID AS blocking_trx,
    rt.PROCESSLIST_ID AS waiting_connection,
    bt.PROCESSLIST_ID AS blocking_connection,
    r.OBJECT_SCHEMA,
    r.OBJECT_NAME,
    r.INDEX_NAME,
    r.LOCK_TYPE,
    r.LOCK_MODE AS waiting_lock_mode,
    b.LOCK_MODE AS blocking_lock_mode,
    r.LOCK_DATA AS waiting_lock_data,
    b.LOCK_DATA AS blocking_lock_data
FROM performance_schema.data_lock_waits AS w
JOIN performance_schema.data_locks AS r
  ON r.ENGINE_LOCK_ID = w.REQUESTING_ENGINE_LOCK_ID
 AND r.ENGINE = w.ENGINE
JOIN performance_schema.data_locks AS b
  ON b.ENGINE_LOCK_ID = w.BLOCKING_ENGINE_LOCK_ID
 AND b.ENGINE = w.ENGINE
LEFT JOIN performance_schema.threads AS rt
  ON rt.THREAD_ID = w.REQUESTING_THREAD_ID
LEFT JOIN performance_schema.threads AS bt
  ON bt.THREAD_ID = w.BLOCKING_THREAD_ID;
```

This is a snapshot of active lock waits. Once InnoDB rolls back the victim, the deadlock wait dependency is resolved, so the query may no longer show the event that just happened. To investigate historical deadlocks, use the error log or centralized log aggregation.

To locate statements, join `THREAD_ID` with `performance_schema.events_statements_current` or corresponding history tables if instrumentation and consumers are enabled. Verify privileges, Performance Schema configuration, and MySQL version; not all statement history is retained by default.

## 9. Reading Wait Types Without Jumping to Conclusions

A wait type is a signal for categorizing wait causes, not a complete diagnosis.

| Evidence | Initial Hint | Must Still Verify |
|---|---|---|
| SQL Server `LCK_M_*` | Request waiting on a lock | Blocker, resource, lock mode, and deadlock graph |
| PostgreSQL `wait_event_type = 'Lock'` | Backend waiting on a lock type | `pg_blocking_pids`, `pg_locks`, logs, and transaction owners |
| MySQL/InnoDB `data_lock_waits` | Transaction waiting on an engine lock | Record/index/gap, statements, and holding transaction |
| Metadata lock wait | DDL or query waiting on metadata | Transaction holding metadata lock and involved object |
| Latch/buffer/contention wait | Waiting on internal synchronization or memory | Confirm whether this is a deadlock graph or another wait class |

A system can experience prolonged lock waits without any deadlock. Conversely, a deadlock can be detected and resolved so quickly that by the time an operator queries DMVs, no waiters remain. Therefore, retain logs/event graphs continuously instead of querying only after users report errors.

## 10. Reconstructing a Timeline from Multiple Evidence Sources

A deadlock graph is usually a snapshot at detection time. To understand why a transaction held locks for so long, stitch it together with application logs and statement history.

Example timeline:

| Timestamp | Transaction A | Transaction B |
|---|---|---|
| T1 | Begins transaction | |
| T2 | Updates row 101, holds lock | Begins transaction |
| T3 | | Updates row 202, holds lock |
| T4 | Requests row 202, waits for B | |
| T5 | | Requests row 101, waits for A |
| T6 | DBMS detects cycle and picks victim | DBMS breaks cycle |

Application logs should include request ID, job ID, transaction boundaries, and start/end timestamps. Do not log sensitive fields or full payloads unnecessarily; log SQL templates, masked entity IDs, and non-sensitive parameters.

When stitching sources together, keep in mind that clocks between application servers and database servers can drift. Prefer timestamps from the original event source and use correlation IDs rather than relying solely on displayed clock times.

## 11. From Evidence to Root Cause

Once you have identified the statements and resources, check these root cause categories:

### Inconsistent Resource Access Order

Transaction A updates `Account` then `Ledger`, while transaction B updates `Ledger` then `Account`. Both can hold locks on their first object and wait for the second. Standardizing access order across all flows can eliminate the cycle.

### Transactions Holding Locks Too Long

The application may open a transaction, update a row, and then call an external API or wait for a user before committing. Other transactions wait longer, increasing opportunities for cycles to form. Keep the transactional segment short and move external work out of lock-holding intervals whenever possible.

### Indexes and Predicates Widening Lock Scope

A conditional UPDATE lacking a suitable index may scan many rows or index entries. Under specific isolation levels and DBMSs, the operation may hold more locks than anticipated. Check execution plans, chosen indexes, estimated/actual rows, and predicates.

### Multiple Indexes or Multiple Write Paths

An UPDATE can modify both the data row and multiple indexes. Two statements targeting the same table via different indexes can acquire locks in different orders. Inspect the resources in the graph rather than looking only at the table name.

### Range Locks and Phantoms

Predicates or range scans can create gap/key-range/predicate locks. Two transactions touching overlapping ranges can conflict even without modifying the same existing row. Identify the actual isolation level and indexes used.

### Deadlocks Outside Data Locks

Some graphs involve exchange, worker, metadata, or other synchronization resources. In those cases, simply reordering UPDATE statements may not address the actual cause. Read the resource types and execution plans before proposing fixes.

## 12. Evidence-Based Remediation

There is no one-size-fits-all deadlock fix. Choose changes based on the confirmed cycle and resources:

| Confirmed Root Cause | Remediation Direction to Try |
|---|---|
| Two flows acquire the same lock set in reverse order | Standardize access order across tables, rows, or business keys |
| Transaction holds locks across APIs or slow operations | Shorten transactions; move external effects to outbox or post-commit steps |
| Wide row scans due to missing index | Evaluate indexes/predicates and execution plans; reduce read/written rows |
| Many rows updated inside one long transaction | Split into reasonable batches, committing at safe business units |
| Multiple transactions contending on one hot row | Coalesce updates, serialize via business keys, or revisit data model |
| Deadlocks from gap/key-range or predicates | Inspect isolation, indexes, and business rules; do not lower isolation recklessly |
| Metadata/DDL conflicting with long queries | Schedule DDL, shorten read transactions, and control deploy timing |
| Errors from improper retry handling | Retry entire transaction for retryable error codes, with bounds and backoff |

### Retrying the Victim Properly

The deadlock victim typically receives an error and the transaction rolls back per DBMS rules. The application may retry if the operation is suitable, provided it:

1. Identifies the exact deadlock error code from the driver/DBMS.
2. Ends or rolls back the failed transaction before retrying.
3. Re-runs the entire required business unit, re-reading data and recomputing values.
4. Limits retry attempts and uses backoff/jitter where appropriate.
5. Ensures external side effects do not repeat unintentionally; use idempotency or a transactional outbox when needed.

Do not retry indefinitely and do not retry every SQL error. A constraint violation or data error generally will not disappear just by re-running.

## 13. Common Misconceptions When Reading Deadlock Evidence

| Misconception | Accurate Understanding |
|---|---|
| The victim is the sole buggy transaction. | The victim is just the transaction the DBMS chose to abort; analyze every edge in the cycle. |
| A lock wait equals a deadlock. | A lock wait can end when the blocker commits; a deadlock requires a wait cycle. |
| The table name in logs pinpoints the exact locked row. | The resource may be an index key, page, range, transaction ID, or metadata. |
| The statement in the graph is the whole transaction. | The transaction may have run earlier statements and still hold locks from them. |
| Current DMVs always show the deadlock that just happened. | Once the victim rolls back, wait dependencies vanish; historical logs or event graphs are needed. |
| Simply adding an index eliminates deadlocks. | Indexes can reduce scans but also add index maintenance and different lock orders; re-measure. |
| Lowering isolation is always the fastest fix. | It can break business guarantees or cause data anomalies; understand resources and invariants first. |
| Retrying only the last statement is enough. | You must retry the entire transaction and recompute from fresh data. |

## 14. Template for Recording a Deadlock Incident

When handling an incident, record a technical summary with these fields for future comparison:

```text
Incident ID:
Timestamp / timezone:
DBMS and version:
Database / schema:
Deadlock event ID:
Victim session / transaction:
Other sessions / transactions:
Application / worker / request IDs:

Cycle:
  Transaction A holds:
  Transaction A waits for:
  Transaction B holds:
  Transaction B waits for:

Statements:
  A current statement:
  A preceding statements in transaction:
  B current statement:
  B preceding statements in transaction:

Resources:
  Table / index / partition / key / page / metadata:
  Lock modes held and requested:
  Isolation level:

Root cause hypothesis:
Evidence supporting the hypothesis:
Change applied:
Validation workload and result:
Remaining risk:
```

Store the raw deadlock graph/XML or log excerpt alongside the analysis. Do not save only summarized conclusions, because when new incidents arrive, the operations team may need to cross-check original resource IDs, lock modes, or statements.

## 15. Practical Investigation Workflow

When receiving a deadlock report, follow this order:

1. Collect raw logs or graphs, timestamp, error code, and DBMS version.
2. Identify the victim and all participating transactions.
3. Reconstruct the owner/waiter cycle from the resource list or log details.
4. Link session/process IDs to applications, request/job IDs, and statements.
5. Decode resources into tables, indexes, partitions, keys/ranges, or internal resources.
6. Inspect preceding statements in each transaction to trace where held locks originated.
7. Cross-check execution plans, indexes, and isolation levels.
8. Pick a small change that eliminates a wait edge or shortens resource hold time.
9. Test concurrently with data and operation ordering matching production.
10. Monitor deadlock rate, lock wait duration, retry count, and latency after deployment.

Reading deadlock evidence properly means connecting three layers of information: **which transactions participated, which statements generated the lock requests, and which resources formed the wait cycle**. Once all three layers are clear, fixes to access order, indexes, transaction boundaries, or retry policies will target the concrete root cause. That reduces deadlocks while preserving the concurrency guarantees the business requires.
