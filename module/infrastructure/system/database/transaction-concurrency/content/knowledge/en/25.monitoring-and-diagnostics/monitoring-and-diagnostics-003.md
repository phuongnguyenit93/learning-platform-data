# Reading Deadlock Graphs and Aborted Transaction History

A deadlock report indicates that the database engine detected a group of transactions waiting on resources in a cycle and selected at least one transaction to break the cycle. The report typically contains sessions/processes, statements executing at the time of detection, locked resources, held or requested lock modes, and the transaction chosen as the victim.

Reading a report properly requires answering two distinct questions:

1. **How was the cycle formed?** Which transaction was waiting on which transaction, on which resource, and in which lock mode?
2. **What happened to the transactions after the deadlock was detected?** Which transaction was rolled back, which changes were undone, which transaction continued, and did the application retry?

A deadlock graph is usually a snapshot captured at the moment the detector found the cycle. It is not a complete log of every SQL statement across the participating transactions. To reconstruct the full history, combine the graph with database logs, application traces, transaction IDs, request IDs, and business audit records.

## 1. What Does a Deadlock Report Answer?

### 1.1. From a Single SQL Error to a Transaction Cycle

A deadlock error usually surfaces in the application as an exception or error code. A log line may record only the statement that failed, whereas the root cause lies in the lock relationships across multiple transactions.

Example:

~~~text
T1 holds a lock on row A and waits for row B.
T2 holds a lock on row B and waits for row A.

T1 -> T2 -> T1
~~~

The statement in T1 that failed might just be its second `UPDATE`. It was T1's first `UPDATE` that acquired the lock on A. Looking only at the final failing statement hides the full cycle.

The deadlock report identifies the participating transactions and the resources closing the cycle. Transaction history explains why they acquired locks in that order.

### 1.2. Common Components

Field names vary across DBMSs, but reports usually include these groups of information:

| Component | Meaning |
|---|---|
| Victim | Transaction/session chosen to be rolled back or aborted |
| Process/session | Database connection executing or waiting |
| Transaction ID | DBMS-level transaction identifier |
| SQL statement | Statement running at the time of the deadlock |
| Resource | Row, key, page, table, transaction ID, metadata, or other resource |
| Owner | Transaction holding a lock on the resource |
| Waiter | Transaction requesting a lock and waiting |
| Lock mode | Lock mode held or requested |
| Wait duration | Recorded wait time, if included in the report |
| Execution context | Thread, task, worker, or execution context belonging to the session |
| Isolation level | Recorded isolation level, if included in the report |
| Transaction cost | Some DBMSs record work/undo volume to choose a victim |

Not every report includes all fields. Some tools display a simplified graph; others show a resource allocation graph with both transaction and resource nodes.

### 1.3. A Report Is Not a Complete History

A deadlock report typically tells you:

- The participants at the moment the detector ran.
- The resources and lock modes involved.
- The running statement or the statement recorded by the engine.
- The selected victim.
- Partial transaction metadata.

A report typically does not fully tell you:

- Every SQL statement run since the start of the transaction.
- All bind parameter values.
- All data read earlier in the transaction.
- Any side effects outside the database.
- The originating HTTP request or message.
- All prior retry attempts.
- The exact timestamp each lock was acquired if the engine does not log it separately.

Therefore, treat the deadlock report as proof of the cycle, and use other telemetry to reconstruct the business root cause.

## 2. Arrow Conventions and Roles

### 2.1. Wait-for Graph

In a wait-for graph, each node is a transaction. A directed edge points from waiter to blocker:

\[
T_i \rightarrow T_j
\]

meaning $T_i$ is waiting on a resource held by $T_j$ or is blocked by $T_j$ under lock queue rules.

Example:

~~~text
T1 ─────> T2
^         |
|         |
└─────────┘
~~~

T1 waits on T2; T2 waits on T1. There is a cycle, so the two transactions form a deadlock.

Do not invert arrow direction. If a tool draws an edge from T1 to T2 using waiter-to-blocker convention, T1 is the waiter and T2 is the blocker.

### 2.2. Resource Allocation Graph

Some reports represent resources explicitly:

~~~text
T1 --request--> R2 --owned by--> T2
T2 --request--> R1 --owned by--> T1
~~~

T1 requests R2, which is owned by T2. T2 requests R1, which is owned by T1. Collapsing the resource nodes and linking each waiter to its owner produces the wait-for graph.

When reading XML or diagrams, look for owner/waiter pairs on the same resource. Do not rely solely on session names or visual node placement.

### 2.3. One Waiter Can Have Multiple Blockers

An exclusive lock request can conflict with multiple currently held locks. Thus, a single transaction can have multiple outgoing edges:

~~~text
       T2
        ^
        |
T1 -----+
        |
        v
       T3
~~~

T1 is waiting on both T2 and T3. Do not assume each transaction has at most one blocker when building the graph.

### 2.4. Transactions Outside the Cycle

Example:

~~~text
T1 -> T2 -> T3 -> T1

T4 -> T2
T5 -> T4
~~~

The cycle consists of T1, T2, and T3. T4 and T5 are affected by the wait chain, but they are not part of the cycle itself.

When a participant in the cycle is rolled back, locks are released and transactions outside the cycle can proceed. A report may list more processes than the transactions in the core cycle.

### 2.5. A Wait Chain Is Not a Deadlock

~~~text
T1 -> T2 -> T3
~~~

If T3 is not waiting on anyone and can commit, the wait chain can resolve on its own. Only an edge looping back to a node already on the path creates a cycle.

A session with a long wait time or many waiters does not by itself prove a deadlock. Look for a cycle or a deadlock notification recorded by the engine.

## 3. Reading Resources and Lock Modes

### 3.1. What Object Does a Resource Identify?

Depending on the DBMS, a resource may be represented as:

- Database, schema, or object/table.
- Row, tuple, or record.
- Index key or key range.
- Page or partition.
- A transaction ID that another transaction is waiting on.
- Metadata or schema lock.
- Application/advisory lock.
- Internal storage engine resource.

Resource names may be internal IDs rather than human-readable table names. Use metadata catalogs or DBMS tools to map IDs to objects, indexes, and keys whenever possible.

### 3.2. Distinguishing Object, Index, and Row

A single `UPDATE` operation may touch multiple resources:

1. The row in clustered/heap storage.
2. The key lock on the clustered index.
3. Nonclustered indexes requiring updates.
4. `UNIQUE` constraint checks.
5. `FOREIGN KEY` constraint checks.
6. Associated pages or metadata.

Consequently, a deadlock report may show two transactions waiting on an index key even though application code only updated a single column in a table. Check the index name, resource type, and execution plan.

### 3.3. Lock Modes Explain Conflicts

Common modes include:

- `S` (Shared): reads under locking semantics.
- `X` (Exclusive): writes or modifies a resource.
- `U` (Update): supports read-then-update patterns.
- `IS`/`IX`/`SIX`: higher-level intent locks.
- Key-range locks: protect locked ranges under `SERIALIZABLE`.
- Schema locks such as `Sch-S` and `Sch-M` in SQL Server.

Mode names and compatibility matrices vary by DBMS. Do not infer semantics from just `S` or `X` if the report comes from an engine with specialized modes.

### 3.4. Owner Mode and Waiter Mode

For each resource, record two items:

| Role | What to Record |
|---|---|
| Owner | Which transaction holds it, in which lock mode |
| Waiter | Which transaction requests it, in which lock mode |

Example:

~~~text
Resource: index key K
Owner: T1, mode X
Waiter: T2, mode S
~~~

If the modes are incompatible, T2 must wait on T1. If there are multiple owners, record every owner and mode. If there is a wait queue, check whether an earlier queued request is blocking a subsequent request.

### 3.5. Lock Conversion

A transaction may already hold an `S` lock and request an upgrade to `X`. If two transactions both hold `S` and then both request `X`, they can wait on each other's locks.

Reports may show a conversion lock or indicate that the same transaction is both an owner and a waiter on the resource. This is a signal to review read-then-update patterns and locking hints/reads.

### 3.6. Locks from Index Ranges or Predicates

A deadlock on a range/key can stem from a range scan, `INSERT`, `UPDATE`, or `DELETE`. In InnoDB, record, gap, and next-key locks may be involved. In SQL Server `SERIALIZABLE`, key-range locks can protect predicates.

Do not record only the table name. Record the index, key/range, `WHERE` predicate, and access path to understand the actual lock scope.

## 4. Identifying the Victim and Surviving Transactions

### 4.1. The Victim Is Selected to Break the Cycle

When the detector finds a deadlock, the DBMS usually picks one transaction as the victim. Rolling back that transaction releases its locks and breaks the cycle.

Do not assume the victim is always:

- The newest transaction.
- The transaction with the fewest SQL statements.
- The transaction that has waited the longest.
- The transaction with the fewest modifications.
- The session with the higher ID.

Victim selection policies vary by product and may factor in rollback cost, priority, deadlock priority, or other internal metrics.

### 4.2. The Victim and the Deadlock-Triggering Statement Are Not Always the Same

The final statement whose lock request closes the cycle may belong to a different transaction than the victim. The victim is chosen by engine policy.

When reading a report, separate two questions:

- Which statement requested the lock that closed the cycle?
- Which transaction was selected as the victim?

Do not treat the statement that raised an error in the application as proof that it was the sole cause.

### 4.3. Surviving Transactions

The remaining transaction(s) in the cycle can resume once the victim rolls back and releases its locks. A survivor may finish successfully or encounter another error.

When reconstructing history, note clearly:

- At what time the victim was rolled back.
- When the survivor woke up.
- Whether the survivor acquired the lock.
- Whether the survivor subsequently committed or rolled back.
- Whether waiters outside the cycle resumed.

Not all surviving transactions in a report necessarily commit cleanly after the deadlock is resolved.

### 4.4. Deadlock Victim Rollback Does Not Erase Committed Data

Rolling back the victim undoes uncommitted changes within that transaction according to DBMS semantics. It does not erase previously committed transactions.

If the application already triggered external side effects before the deadlock—such as sending an email or calling a payment provider—database rollback does not automatically undo those external actions. This is why outbox patterns, idempotency, or compensation are needed.

## 5. Reading Transaction History on a Timeline

### 5.1. Building a Unified Timeline

Create a chronological timeline rather than listing logs separately per session.

Example:

~~~text
10:00:00.100  T1 BEGIN
10:00:00.120  T1 UPDATE row A, acquires lock A
10:00:00.150  T2 BEGIN
10:00:00.170  T2 UPDATE row B, acquires lock B
10:00:00.200  T1 UPDATE row B, waits for T2
10:00:00.230  T2 UPDATE row A, waits for T1
10:00:00.240  DB detects deadlock
10:00:00.245  DB selects T2 as victim
10:00:00.260  T2 rolls back, lock B released
10:00:00.270  T1 resumes
10:00:00.310  T1 COMMIT
~~~

These timestamps are illustrative. In real systems, logs may come from different clocks or omit certain events. Normalize timestamps and account for clock skew.

### 5.2. Distinguishing Request Start Time from Transaction Start Time

An HTTP request may begin before acquiring a database connection. The transaction may start even later. A worker might pull a message and wait on a pool before opening a transaction.

Therefore, do not substitute request start time for transaction start time. Record separately:

- Request received.
- Connection acquired.
- Transaction begin.
- Statement start/end.
- Lock wait start/end if observable.
- Commit/rollback start/end.
- Response sent.
- Message ACK or job completion.

### 5.3. Propagating Correlation Identifiers End-to-End

Useful identifiers:

| Identifier | Used to Correlate |
|---|---|
| Request/correlation ID | HTTP requests across services |
| Trace ID/span ID | Distributed calls |
| Application operation ID | A stable business intent |
| Idempotency key | Repeated submissions of the same request |
| DB session/process ID | A specific connection to the database |
| Transaction ID/XID | Database transaction |
| Message/event ID | Message or webhook |
| Business entity ID | Order, payment, reservation |
| Worker/job ID | Background task |

No single ID is guaranteed to exist at every layer. Capture the mapping between request ID, operation ID, session ID, and transaction ID when the transaction begins.

### 5.4. Transaction IDs May Be Reused or Differ by Engine

PID, SPID, connection ID, and transaction ID are distinct concepts. A session ID may be reused after a connection closes; a transaction ID has its own lifecycle and format.

When correlating logs, match on a combination of session ID, transaction ID, timestamp, database name, application name, and request ID. Never join two logs solely because they share the same PID at different times.

### 5.5. Ordering Logs Across Machines with Clock Skew

In microservices, application logs come from multiple hosts. If clocks drift, a later event can carry an earlier timestamp than a preceding event.

Best practices:

- Synchronize clocks using NTP or the platform's standard mechanism.
- Log timestamps in UTC.
- Record monotonic durations within a process when available.
- Use parent-child trace/span relationships to establish causality.
- Log start/end events with durations.
- Do not infer ordering from timestamps alone when two events are close together and clocks are unreliable.

## 6. Statement History Prior to the Deadlock

### 6.1. Deadlock Graphs Usually Show Only the Current Statement

A report might show T1 executing `UPDATE` on table B and T2 executing `UPDATE` on table A. It does not necessarily show which prior statement in T1 locked A.

To reconstruct the lock acquisition order, you need each transaction's statement history:

~~~text
Transaction T1:
  1. SELECT ... FOR UPDATE on A
  2. UPDATE A
  3. UPDATE B  <-- waiting

Transaction T2:
  1. UPDATE B
  2. SELECT ... FOR UPDATE on B
  3. UPDATE A  <-- waiting
~~~

Distinguish statements that completed before the deadlock from the currently waiting statement and statements that never ran.

### 6.2. Statement Logs May Omit Bind Values

Prepared statement logs may contain only the SQL template:

~~~sql
UPDATE inventory
SET quantity = quantity - ?
WHERE sku = ?
~~~

Without bind values or an equivalent safe trace, it is hard to tell whether two sessions contended on the same SKU or different SKUs.

Avoid enabling logging of full sensitive payloads just to capture parameters. Instead, log masked business keys, stable hashes, resource IDs, or the necessary structured fields.

### 6.3. One SQL Statement Can Lock Multiple Resources

A set-based `UPDATE` can touch multiple rows and indexes depending on its execution plan. Triggers or cascades can run additional SQL inside the same transaction.

History should cover:

- Outer statement.
- Fired triggers.
- Called stored procedures.
- Constraint checks.
- Cascade operations.
- Related index maintenance.
- Locking hints and isolation level.
- Execution plan when access order matters.

Inspecting only the repository method or outermost SQL statement can miss the part that actually created the wait edge.

### 6.4. Execution Plans Help Explain Resources

A plan can reveal:

- Index seek vs. scan.
- Join order.
- Access path for each table.
- Where predicates are applied.
- Estimated vs. actual row counts.
- Sorts, spools, or auxiliary operators.
- Whether two statements used different indexes.

An execution plan is not deadlock history and does not prove exact lock acquisition order in every scenario. Use it alongside the resource list and statement trace.

## 7. Reading Deadlock Reports in SQL Server

### 7.1. Sections of Deadlock XML

A SQL Server deadlock graph typically contains three main sections:

- `victim-list`: process(es) chosen as the victim.
- `process-list`: participating processes, transaction info, and statements.
- `resource-list`: resources along with their `owner-list` and `waiter-list`.

A process entry may contain:

- SPID/session ID.
- ECID or execution context.
- Transaction ID.
- Wait resource and lock mode.
- Input buffer or execution stack.
- Transaction isolation level.
- Deadlock priority and log/undo usage depending on the report.

### 7.2. Querying Deadlock Graphs from system_health

SQL Server typically runs the `system_health` Extended Events session, which captures deadlock graphs. You can query the default event file target:

~~~sql
SELECT
    XEvent.value('(event/@timestamp)[1]', 'datetime2') AS event_time_utc,
    XEvent.query('(event/data/value/deadlock)[1]') AS deadlock_graph
FROM (
    SELECT CAST(event_data AS XML) AS XEvent
    FROM sys.fn_xe_file_target_read_file(
        'system_health*.xel',
        NULL,
        NULL,
        NULL
    )
) AS Data
WHERE XEvent.value('(event/@name)[1]', 'nvarchar(128)')
      = 'xml_deadlock_report'
ORDER BY event_time_utc DESC;
~~~

The actual file path may need to be specified based on the server instance and access permissions. DMVs/functions and target configuration depend on version, privileges, and file locations.

### 7.3. Read victim-list First

Locate the process ID listed in `victim-list`, then cross-reference `process-list` to find the corresponding session and transaction.

Do not confuse the victim process ID in XML directly with the SPID. In the report, the process ID can be an internal node identifier; map it through `process-list`.

### 7.4. Read resource-list

For each resource, identify:

- Database/object/index.
- Resource type: `KEY`, `PAGE`, `OBJECT`, `METADATA`, or another type.
- `owner-list` and lock modes.
- `waiter-list` and lock modes.
- Corresponding process IDs.

From the owner/waiter pairs, draw waiter → owner edges. If there are multiple owners or lock conversions, record all relationships.

### 7.5. Finding SQL Text and Execution Stack

`process-list` may contain `inputbuf` or `executionStack`. The input buffer is usually the batch sent around the time of the report. The execution stack helps identify the stored procedure or module executing.

The statement in the report may not include earlier statements in the transaction. Correlate session ID/transaction ID with Extended Events, Query Store, application logs, or previously captured tracing.

### 7.6. Deadlock Priority and Victim Selection

SQL Server can use `DEADLOCK_PRIORITY` and rollback cost when selecting a victim. A transaction with a lower priority may be chosen first; if priorities are equal, the engine considers cost factors.

Do not assume the transaction with the least work is always chosen. Check the `victim-list` and process metadata in the specific report.

### 7.7. Error Code and Transaction State

SQL Server typically returns error `1205` to a deadlock victim. The victim transaction is rolled back. The application should catch this error, start a new transaction, and retry the entire business unit of work if the operation is safe to retry.

You can capture killed sessions/requests via Extended Events, combined with `sys.dm_exec_requests`, `sys.dm_tran_locks`, and SQL text to inspect live incident state.

## 8. Reading Deadlock Reports in MySQL InnoDB

### 8.1. Getting the Latest Deadlock

Run:

~~~sql
SHOW ENGINE INNODB STATUS;
~~~

The `LATEST DETECTED DEADLOCK` section typically describes participating transactions, SQL statements, held locks, waiting locks, and which transaction was rolled back.

This shows only the most recent deadlock stored in InnoDB status output, not a full historical archive. If multiple deadlocks occur, newer reports overwrite previous ones.

### 8.2. Markers in the Report

You will typically see output structured like:

~~~text
TRANSACTION 1:
  ... ACTIVE ...
  query: UPDATE ...
  HOLDS THE LOCK(S):
    RECORD LOCKS ...
  WAITING FOR THIS LOCK TO BE GRANTED:
    RECORD LOCKS ...

TRANSACTION 2:
  ... ACTIVE ...
  query: UPDATE ...
  HOLDS THE LOCK(S):
    RECORD LOCKS ...
  WAITING FOR THIS LOCK TO BE GRANTED:
    RECORD LOCKS ...

WE ROLL BACK TRANSACTION ...
~~~

Read each transaction systematically:

1. Transaction ID and active duration.
2. Currently executing SQL.
3. Index/table to which the record lock belongs.
4. Lock mode and waiting/granted status.
5. Resource held by the transaction.
6. Resource requested by the transaction.
7. Transaction selected for rollback.

### 8.3. Record Locks and Gap/Next-Key Locks

InnoDB uses record locks, gap locks, and next-key locks. If a report mentions index records or gaps, inspect the index and range scan conditions.

An `INSERT` can wait on a gap or duplicate-key check. A `SELECT ... FOR UPDATE` or ranged `UPDATE` can lock many records or index entries. Missing indexes can widen scans and lock ranges far beyond expectations.

### 8.4. Using Performance Schema for Current Lock Waits

These tables help observe live waiter/blocker relationships:

~~~sql
SELECT *
FROM performance_schema.data_lock_waits;
~~~

And granted/waiting locks:

~~~sql
SELECT *
FROM performance_schema.data_locks;
~~~

Specific columns depend on version. Join by engine lock ID and transaction/thread metadata to retrieve SQL text and session info.

Live lock waits may vanish immediately once the deadlock detector rolls back the victim. Therefore, a Performance Schema snapshot does not replace a captured deadlock report.

### 8.5. Victim and Rollback Scope

InnoDB normally rolls back the entire transaction selected as the deadlock victim. Contrast this with lock wait timeout: under common defaults, a lock wait timeout rolls back only the statement, though `innodb_rollback_on_timeout` can alter rollback scope.

The deadlock error code is typically `1213` with `SQLSTATE 40001`. Applications should detect this error accurately and retry in a new transaction if safe.

## 9. Reading Deadlock Logs in PostgreSQL

### 9.1. Deadlock Details in the Server Log

PostgreSQL logs deadlocks upon detection. The log typically includes:

- Process PIDs.
- Resource waited on, often a transaction ID or other lock.
- Blocking process.
- Statements for each process.
- Cycle details.
- Detection timestamp and `SQLSTATE`.

Conceptually, the log message looks like:

~~~text
Process 123 waits for ShareLock on transaction 456;
blocked by process 789.
Process 789 waits for ShareLock on transaction 321;
blocked by process 123.
Process 123: UPDATE ...
Process 789: UPDATE ...
~~~

This is an illustrative example. Read the verbatim server log because resources and modes vary by case.

### 9.2. Understanding "waits for ShareLock on transaction"

In PostgreSQL, a transaction may wait on another transaction's ID to learn whether that change commits or rolls back. Hence, the log may state that a process is waiting for a `ShareLock` on a transaction ID rather than directly naming a lock on row A.

To map this back to tables and rows, inspect the statements, transaction history, relation/index info, and lock views if the state is still present.

### 9.3. Log Settings That Aid Investigation

Commonly useful settings:

~~~sql
SHOW deadlock_timeout;
SHOW log_lock_waits;
SHOW log_line_prefix;
~~~

`deadlock_timeout` defines how long PostgreSQL waits before running deadlock detection. `log_lock_waits` logs lock waits that exceed that threshold. `log_line_prefix` can be configured to include PID, user, database, application name, and transaction ID.

Tune settings according to load and logging policies. Do not set `deadlock_timeout` excessively low merely to log more events if detection and logging overhead are inappropriate.

### 9.4. SQLSTATE and Transaction State

PostgreSQL typically uses `SQLSTATE 40P01` for `deadlock_detected`. After the error, the current transaction enters an aborted state; the application must issue `ROLLBACK` before reusing the connection for a new transaction.

Do not confuse `40P01` with `40001` (`serialization_failure`). Both can lead to full-transaction retries, but their reports and root causes differ.

### 9.5. Current State After Deadlock Resolution

Once the victim is aborted, `pg_stat_activity` may no longer show the old wait chain. Live state cannot reconstruct a graph that has already cleared.

Use server logs with timestamps, PIDs, `application_name`, and transaction IDs to correlate with application tracing. `pg_blocking_pids()` is helpful while an incident is ongoing, not as historical deadlock telemetry.

## 10. Reading Deadlock Traces in Oracle

### 10.1. ORA-00060

Oracle typically raises `ORA-00060: deadlock detected while waiting for resource`. Detailed diagnostics may be written to a trace file, including the deadlock graph, resources, and participating sessions.

The report can show:

- Session ID and serial number.
- Resource type and identifier.
- Held/requested lock modes.
- Row wait or involved object.
- Session SQL statements if captured by the trace.
- Relationships among sessions in the cycle.

### 10.2. Distinguishing Statement Rollback from Transaction Rollback

Oracle typically rolls back the statement that hit the deadlock, rather than automatically rolling back the entire transaction like some other DBMSs. Earlier statements in the transaction may remain intact and the transaction can continue if handled that way by the application.

This makes explicit cleanup design essential. For an atomic business unit of work, the application should usually `ROLLBACK` the entire transaction and retry the full unit in a new transaction, rather than retrying only the failed statement.

Verify behavior against transaction state and application error-handling code; do not apply PostgreSQL, SQL Server, or InnoDB rollback rules to Oracle.

### 10.3. Reading Resources and Row Waits

If the trace includes an object ID, file/block/row, or resource identifier, use dictionary views to map it to the object or index. A deadlock may involve row locks, index keys, or other resources.

Do not draw conclusions solely from table names in SQL text while ignoring the actual resource. Triggers, foreign keys, and index maintenance can acquire locks beyond the top-level statement seen in application code.

## 11. Reconstructing Aborted Transaction History

### 11.1. Build a Participant Table

Start with a structured table:

| Participant | Session | Transaction ID | SQL at Deadlock | Role |
|---|---|---|---|---|
| P1 | Session A | TX-A | UPDATE table B | Waiter |
| P2 | Session B | TX-B | UPDATE table A | Waiter |
| P3 | Session C | TX-C | SELECT ... FOR UPDATE | Blocker/other participant |

Populate fields from the report. Never guess missing fields; mark them "not recorded" and look for supplementary sources.

### 11.2. Build a Resource Table

| Resource | Owner | Owner Mode | Waiter | Waiter Mode |
|---|---|---|---|---|
| Index key A | TX-A | X | TX-B | X |
| Index key B | TX-B | X | TX-A | X |

From this table, construct waiter → owner edges. If the report shows multiple owners or a wait queue, add a row for each relationship.

### 11.3. Build a Chronological Event Table per Transaction

| Time | Transaction | Event | Resource | Outcome |
|---|---|---|---|---|
| t1 | TX-A | UPDATE A | Key A | Granted |
| t2 | TX-B | UPDATE B | Key B | Granted |
| t3 | TX-A | UPDATE B | Key B | Waits on TX-B |
| t4 | TX-B | UPDATE A | Key A | Waits on TX-A |
| t5 | DB | Deadlock detected | Cycle A-B-A | Victim TX-B |
| t6 | TX-B | Rollback | TX-B locks | Released |
| t7 | TX-A | Resume | Key B | Granted |
| t8 | TX-A | Commit | Transaction | Completed |

The event table should distinguish timestamps observed directly in logs from timestamps inferred from the graph. Never present an inferred timestamp as exact evidence if no corresponding event exists.

### 11.4. Document What Was Rolled Back

For the victim, determine:

- Which statements the transaction executed.
- Which statements completed before the deadlock.
- Which statement was waiting or aborted.
- DBMS-specific rollback scope.
- Whether savepoints or nested transaction semantics were involved.
- Whether external side effects already occurred.
- Whether the application retried and whether the retry reused the same operation ID.

Uncommitted DB changes may have been undone, yet application logs might still say "request sent" or "provider called". Those are separate events from database commit.

### 11.5. Document What the Survivor Did

After the victim rolled back, the survivor could continue. Look for events showing:

- The waiting statement received its lock.
- The statement completed.
- `COMMIT` succeeded.
- Subsequent `ROLLBACK` or error occurred.
- Response sent or message ACKed.
- Other waiting transactions woke up.

Without commit logs, do not assume the survivor committed solely because the deadlock report shows the victim was aborted.

## 12. Distinguishing Types of Transaction Termination

### 12.1. Deadlock Victim

The detector found a cycle and the DBMS chose a victim. Error code and rollback scope depend on the engine.

### 12.2. Lock Wait Timeout

A lock request waited past its deadline. There is not necessarily a cycle. Rollback scope varies by DBMS and configuration.

### 12.3. Statement Timeout or Query Cancellation

A SQL statement was canceled due to timeout or a cancel request. Depending on the DBMS, the transaction may remain open, enter an aborted state, or be rolled back.

### 12.4. Application Cancellation

The caller stopped waiting or the task was interrupted. This does not prove the database received a cancellation.

### 12.5. Connection Loss

The connection dropped. The database typically rolls back uncommitted transactions upon detecting session termination. If `COMMIT` had already been sent, the client may not know the final outcome.

### 12.6. Explicit Rollback

The application sent `ROLLBACK` and received confirmation. This is clearer evidence of transaction rollback, though note the connection could still drop before the response arrives.

### 12.7. Ambiguous Commit

The application sent `COMMIT` but received no confirmation response. The server may or may not have committed. Reconcile using operation ID / idempotency key.

| Event | Cycle Present? | Transaction Guaranteed Rolled Back? |
|---|---|---|
| Deadlock detected | Yes | DBMS chooses victim and applies rollback per its semantics |
| Lock wait timeout | Not necessarily | Depends on DBMS/configuration and error scope |
| Statement timeout | Not necessarily | Cannot be inferred from timeout alone |
| Caller timeout | Unknown | No |
| Connection loss before COMMIT | Not necessarily | Usually rolled back once server detects lost session |
| Connection loss during COMMIT | Unknown | Outcome may be indeterminate to the client |
| Confirmed rollback | No cycle needed | Yes, for the current transaction as confirmed |
| Confirmed COMMIT | No cycle needed | Transaction committed |

## 13. Linking Deadlocks to Application Traces

### 13.1. Log Transaction Context When Opening a Transaction

When the application acquires a connection and begins a transaction, emit a structured event:

~~~json
{
  "event": "transaction_started",
  "request_id": "req-...",
  "operation_id": "op-...",
  "trace_id": "trace-...",
  "db_session_id": 123,
  "db_transaction_id": "tx-...",
  "application_name": "order-service",
  "isolation_level": "READ COMMITTED"
}
~~~

This structure is illustrative. Field names and ability to read the transaction ID depend on the DBMS and driver. If the transaction ID is unavailable at start, still log the session ID and add the mapping when available.

### 13.2. Log Statements per Transaction

Events should include:

- `statement_started`.
- `statement_completed`.
- `statement_failed`.
- `lock_wait_started`/`ended` if instrumentation is available.
- `transaction_commit_started`.
- `transaction_commit_confirmed`.
- `transaction_rollback_started`.
- `transaction_rollback_confirmed`.
- `connection_invalidated`.

Each event should include request ID, operation ID, session/transaction ID, statement name or query fingerprint, and duration.

### 13.3. Use Application Name

DBMSs typically allow setting an application or module name on the connection. For example, PostgreSQL has `application_name`; SQL Server has application name in connection string/session metadata; Oracle has module/action via `DBMS_APPLICATION_INFO`; MySQL can use connection attributes or session metadata depending on version.

Application names distinguish services, workers, batches, and admin tools when reading reports.

### 13.4. Do Not Log Sensitive Payloads

Deadlock diagnostics need statements and resources, not necessarily full business payloads. Prefer:

- Query fingerprints.
- Masked or hashed business keys.
- Table/index/resource IDs.
- Tenant ID per logging policy.
- Operation ID.
- Status codes.
- Lock modes and durations.

If bind values are logged, evaluate personal data, financial data, and log access controls.

## 14. What to Preserve from the DBMS

### 14.1. Raw Event/Report

Preserve the raw report in the format provided by the engine:

- SQL Server: deadlock XML/XEL.
- MySQL InnoDB: deadlock status output or corresponding log.
- PostgreSQL: server log with detail/hint/context.
- Oracle: trace file and referenced alert log entries.

Do not save only a screenshot of a diagram. Raw XML/text contains resource IDs and metadata needed for later mapping.

### 14.2. Schema Metadata at Incident Time

Schemas may change after an incident. Save:

- Table/index names.
- Index definitions.
- Foreign keys and constraints.
- Trigger definitions or versions.
- Stored procedure/function versions.
- Database isolation options.
- DBMS version and compatibility level.
- Execution plans if available.

If you investigate after a deployment, the current schema may differ from the schema at the time of the deadlock.

### 14.3. Workload Context

Record:

- Concurrent request count.
- Running batches/workers.
- Connection pool utilization.
- Transaction age.
- CPU, I/O, and memory pressure.
- Lock waits and deadlock rate.
- Retry count.
- Query duration distribution.
- Deployment timestamps or index/configuration changes.

Deadlocks often depend on interleaving. A plan, index, or load change can alter lock acquisition order and hold durations.

### 14.4. Set Appropriate Retention

Deadlock reports may contain SQL text and sensitive data. Configure appropriate retention, access permissions, and data masking. Retain records long enough to link with incidents and regression tests.

## 15. Analyzing a Complete Example

Suppose a system has `Orders` and `Inventory` tables. An order confirmation flow updates `Orders` then `Inventory`; an inventory adjustment flow updates `Inventory` then `Orders`.

### 15.1. Two Transactions

~~~sql
-- Session A: confirm order
BEGIN TRANSACTION;

UPDATE dbo.Orders
SET Status = 'CONFIRMED'
WHERE OrderId = 100;

UPDATE dbo.Inventory
SET Reserved = Reserved + 1
WHERE Sku = 'SKU-A';

COMMIT TRANSACTION;
~~~

~~~sql
-- Session B: adjust inventory and sync order
BEGIN TRANSACTION;

UPDATE dbo.Inventory
SET Available = Available - 1
WHERE Sku = 'SKU-A';

UPDATE dbo.Orders
SET LastInventoryCheck = SYSUTCDATETIME()
WHERE OrderId = 100;

COMMIT TRANSACTION;
~~~

If T1 holds the lock on `Orders` and waits on `Inventory`, while T2 holds `Inventory` and waits on `Orders`, the graph forms a cycle.

### 15.2. Resource Table

| Resource | Owner | Waiter | Meaning |
|---|---|---|---|
| Order 100 | T1 | T2 | T2 needs to update Order held by T1 |
| Inventory key SKU-A | T2 | T1 | T1 needs to update Inventory held by T2 |

Waiter → owner edges:

\[
T1 \rightarrow T2,\quad T2 \rightarrow T1
\]

### 15.3. Reading the Victim

Suppose the report selects T2 as the victim. The DBMS rolls back T2 according to product semantics. T2's lock on `Inventory` is released. T1 resumes, updates `Inventory`, and commits.

You must not assume T2's `Inventory` update committed. Neither should you assume T1 definitely committed without a confirmation log.

### 15.4. History to Locate

Application traces should tell you:

- Which requests initiated Session A and Session B.
- Operation IDs for order confirmation and inventory adjustment.
- When each transaction started.
- Which statements updated `Orders` and `Inventory`.
- Whether T2 called any external service before the deadlock.
- Whether T2 retried.
- Whether T1 committed cleanly or failed later.
- Whether `Orders` and `Inventory` are consistent after the incident.

### 15.5. Cause and Remediation

The direct cause is opposite lock acquisition order. Potential fixes:

- Standardize all flows to lock `Orders` before `Inventory`, or follow a global resource ordering.
- Split operations where feasible to shrink transaction scope.
- Keep transactions short.
- Ensure proper indexes to avoid wide scans.
- Implement retries for deadlock victims.
- Protect external side effects with outbox/idempotency.

After fixing, write a deterministic test forcing both transactions into the exact contention window and verify either that no cycle occurs or that errors are handled per contract.

## 16. Analyzing History with Triggers, Cascades, and Stored Procedures

### 16.1. The Outermost SQL Statement Is Not the Whole Transaction

Example:

~~~sql
UPDATE dbo.Orders
SET Status = 'PAID'
WHERE OrderId = 100;
~~~

This statement might fire triggers updating `PaymentSummary`, `Inventory`, or `Audit`. Triggers can call stored procedures or update other tables.

Another session might follow the reverse order. The deadlock report may display only the outermost statement or a partial execution stack.

### 16.2. Tracing Dependencies

For each participant:

1. Identify the stored procedure or ORM operation.
2. Check triggers on every modified table.
3. Check FK cascades and constraints.
4. Inspect indexes updated by the writes.
5. Cross-reference resources in the deadlock graph.
6. Determine the order of internal operations.
7. Clearly separate facts proven by the report from inferences.

### 16.3. Do Not Blame a Trigger Just Because It Appears

A trigger may acquire additional locks, while the underlying design issue is conflicting access order between two flows. Construct the exact cycle and identify which operation created each edge.

If removing a trigger makes a deadlock vanish in a test, that is useful evidence, yet you still must evaluate business impact and alternative designs.

## 17. Handling Deadlock Victims in the Application

### 17.1. Classifying Errors by DBMS

Common error indicators:

| DBMS | Common Deadlock Indicator |
|---|---|
| SQL Server | Error 1205 |
| MySQL InnoDB | Error 1213, SQLSTATE 40001 |
| PostgreSQL | SQLSTATE 40P01 |
| Oracle | ORA-00060 |

Drivers and frameworks may wrap errors in custom exceptions. Inspect vendor error codes, `SQLSTATE`, and exception cause chains.

### 17.2. Retry the Entire Business Unit of Work

If a transaction was rolled back, data read earlier may no longer be valid. Normally you must:

1. End/roll back the failed transaction per DBMS rules.
2. Clean up or reset the connection properly.
3. Start a new transaction.
4. Re-read the data.
5. Recompute decisions.
6. Re-execute the entire business operation.
7. Cap the maximum number of retries.

Do not simply re-send the final `UPDATE` if it depended on an earlier `SELECT`.

### 17.3. Use Backoff and Jitter

If multiple requests hit deadlocks and retry immediately, they may reproduce the exact same interleaving and amplify contention.

Use exponential backoff, jitter, and a maximum retry limit. Log operation ID, attempt number, error code, and outcome for every attempt.

### 17.4. Retries Must Be Safe with Side Effects

Database rollback does not undo sent emails, HTTP calls, payment captures, or published messages. If a transaction triggers external side effects, use:

- Idempotency keys at the provider.
- Transactional outbox.
- Consumer-side inbox/deduplication.
- Compensation workflows if operations are irreversible.
- Architecture that emits external side effects only after database commit.

### 17.5. Do Not Retry All Errors the Same Way

- Deadlock: usually safe to retry the full transaction.
- Serialization failure/update conflict: retry the full transaction if logic can recompute cleanly.
- Unique constraint violation: usually a business conflict; do not retry blindly.
- Lock timeout: may not involve a cycle; check blockers and timeout policies.
- Connection loss during `COMMIT`: outcome may be unknown; reconcile before retrying.
- Validation/constraint error: usually requires fixing input or handling business rules.

## 18. Checking Whether a Rolled-Back Transaction Left Side Effects

### 18.1. Distinguishing DB Rollback from External Rollback

Example transaction:

1. Update `Order`.
2. Call payment provider.
3. Update `Inventory`.
4. Deadlock.
5. Database rollback.

If the payment provider captured funds in step 2, database rollback does not refund that charge automatically. The system can end up with a succeeded payment while the order remains unconfirmed.

This is not something a deadlock graph resolves by itself. Check external side-effect logs and compensation workflows.

### 18.2. Using Outbox to Decouple Event Publishing

Write business changes and the outbox event in the same transaction. After commit, a worker publishes the event. If a deadlock victim rolls back, neither the business change nor the outbox event is committed.

A worker may still republish an event if it crashes after publishing but before marking the outbox row as sent; consumers must deduplicate.

### 18.3. Reconciling by Operation ID

For payments, orders, or transfers, maintain a stable operation ID to query:

- Does the operation already exist?
- Were any resource IDs created?
- Did the payment provider accept the request?
- Was the ledger entry posted?
- Was the outbox event committed?
- Is the operation `PROCESSING`, `COMPLETED`, or needing reconciliation?

Never generate a new operation ID when retrying the same business intent.

## 19. Deadlock Graph Reading Checklist

When receiving a report, proceed in order:

1. Record timestamp, DBMS, database, and report source.
2. Identify the victim from `victim-list` or the engine's conclusion.
3. List all participants and separate session IDs from transaction IDs.
4. For each resource, record object/index/key/range.
5. Record owner, waiter, and respective lock modes.
6. Draw waiter → blocker edges following consistent convention.
7. Identify the core cycle and any participants outside the cycle.
8. Locate running statements and execution stacks.
9. Link statements to earlier transaction history.
10. Check triggers, cascades, constraints, and index maintenance.
11. Determine the rollback scope applied to the victim transaction.
12. Confirm whether the survivor committed or subsequently failed.
13. Check for external side effects outside the database.
14. Correlate request ID, operation ID, trace ID, and transaction ID.
15. Identify inverted lock ordering or conflicting predicates/ranges.
16. Select a fix and build a deterministic reproducer test.

## 20. Template for Recording a Deadlock Incident

Use a concise template to avoid missing evidence:

~~~text
INCIDENT:
  incident_id:
  detected_at_utc:
  dbms_version:
  database:
  application/service:

VICTIM:
  session_id:
  transaction_id:
  error_code:
  rollback_scope:
  retry_attempt:

PARTICIPANTS:
  - session_id:
    transaction_id:
    request_id:
    operation_id:
    current_statement:
    isolation_level:

RESOURCES:
  - resource:
    object/index:
    owner:
    owner_mode:
    waiter:
    waiter_mode:

CYCLE:
  T1 -> T2 -> T3 -> T1

TRANSACTION HISTORY:
  - timestamp:
    transaction:
    statement/event:
    resource:
    outcome:

OUTCOME:
  victim_rollback_confirmed:
  survivor_commit_confirmed:
  external_side_effects:
  duplicate_or_missing_business_effect:

ROOT CAUSE:
  conflicting_lock_order_or_predicate:
  contributing_index_or_plan:
  trigger_or_constraint:

REMEDIATION:
  code/schema/configuration:
  retry_policy:
  regression_test_id:

EVIDENCE:
  deadlock_report_path:
  application_trace:
  db_log:
  execution_plan:
~~~

If a field lacks evidence, mark it `"unknown"` or `"not captured"`. Never fill gaps with guesses.

## 21. Turning a Deadlock Report into a Regression Test

### 21.1. Extract the Schedule from the Report

From the graph and transaction history, identify:

- Two or more participating transactions.
- Resources each transaction acquires first.
- Subsequent resources requested.
- Wait points.
- Conditions causing different ordering.
- Valid final outcomes after transactions finish.

### 21.2. Create a Deterministic Schedule

Use a separate connection per actor and barriers/latches:

~~~text
T1: lock A
T2: lock B
Barrier
T1: request B
T2: request A
Observer: confirm lock waits
Controller: wait for deadlock or bounded timeout
~~~

Do not use `sleep` hoping transactions hit the right timing window. If testing deadlock detection, the observer should confirm the sessions are actually waiting.

### 21.3. Assert Business Outcomes

Do not assert that the victim is always T1 or always T2. Victim selection policies can change.

Assert instead:

- One transaction aborts with the expected deadlock error.
- The surviving transaction can make progress.
- No partial changes committed from the victim.
- Data invariants hold.
- Retries produce no duplicate side effects.
- Connections and transactions are cleaned up.
- The incident is logged with sufficient context.

### 21.4. Keep Both Pre-Fix and Post-Fix Tests

A reproducer should prove the bug can occur under the old design. The post-fix regression test must prove the same schedule no longer violates invariants or handles deadlocks safely.

Do not delete tests just because the bug reproduces rarely. Keep deterministic schedules and supplement with stress tests where appropriate.

## 22. Common Misconceptions

**"A deadlock report shows every SQL statement executed in the transaction."**

False. Reports usually capture a snapshot of participants, resources, and current statements. You need application traces or statement history for prior operations.

**"The session that got the error is the victim."**

Not necessarily. A SQL statement in a session may report an error; read the `victim-list` or engine conclusion to confirm which transaction was chosen.

**"The last SQL statement caused the entire deadlock."**

False. The cycle typically depends on locks acquired by earlier statements.

**"Every process appearing in the report is part of the cycle."**

False. Waiters or transactions outside the cycle may appear simply because they depend on a cycle participant.

**"Many sessions waiting a long time means a deadlock."**

False. It may simply be a blocking chain. You need a cycle or an engine-confirmed deadlock event.

**"Victim rollback means all side effects were undone."**

False. Rollback applies only to the database transaction per DBMS semantics. External emails, HTTP calls, or payments require separate handling.

**"Deadlock error codes are the same across all DBMSs."**

False. SQL Server, MySQL, PostgreSQL, and Oracle have different error codes, rollback scopes, and reporting formats.

**"After a deadlock, the survivor always commits."**

False. The survivor merely gets a chance to continue after the cycle breaks. Separate commit/rollback logs are required to confirm.

**"Just adding retries eliminates deadlocks."**

False. Retries recover requests; they do not fix lock ordering. If the old interleaving repeats, deadlocks can recur.

**"A post-incident DMV snapshot is enough to reconstruct the graph."**

False. Once the victim rolls back, wait edges may disappear. Capture the deadlock report at detection time.

**"Logs can be correlated using session ID alone."**

Unsafe. Session IDs can be reused. Combine timestamp, transaction ID, database, application name, and request/operation ID.

**"If the victim rolled back, we can create a new request with a new key."**

False. If the original request may have executed side effects or the client lost the outcome, a new key can cause duplicate business actions. Keep the operation/idempotency key stable across retries.

## 23. Investigation Workflow from Alert to Resolution

### Step 1: Preserve Evidence

Save the raw deadlock graph, server logs, timestamps, database version, schema/index metadata, and application traces. Do not keep only a screenshot or a single exception line.

### Step 2: Identify the Victim and Participants

Read `victim-list`, process/session lists, and transaction IDs. Keep session IDs distinct from transaction IDs and request IDs.

### Step 3: Build the Resource Graph

For each resource, record owner, waiter, lock mode, and object/index. Draw waiter → blocker edges and locate the cycle.

### Step 4: Reconstruct Transaction History

Link sessions/transactions with statement logs, request traces, stored procedures, triggers, and batches/workers. Identify prior operations that acquired locks.

### Step 5: Confirm Rollback Scope

Check DBMS semantics and application logs. Confirm whether the victim rolled back the full transaction or only a statement, whether the survivor committed, and whether connections remain usable or were discarded.

### Step 6: Reconcile Business State

Verify committed data, ledgers, payment providers, outbox/inbox tables, webhooks, and external side effects. Look for missing or duplicate operations.

### Step 7: Pinpoint the Direct Cause

Examples:

- Opposite lock acquisition order.
- Conversion deadlock.
- Range/gap/key-range locks.
- FK/UNIQUE/triggers/cascades.
- Wide scans due to missing indexes.
- Overly long transactions.
- Hot rows or guard rows.
- Application locks combined with row locks.

### Step 8: Select a Fix

Options include:

- Standardizing lock acquisition order.
- Using atomic conditional `UPDATE`s.
- Adding appropriate indexes.
- Shrinking transaction scope.
- Using `UPDLOCK`/`HOLDLOCK` or appropriate isolation levels.
- Adjusting data models/constraints.
- Decoupling side effects via outbox.
- Adding idempotency and bounded retries.

### Step 9: Write a Regression Test

Use a deterministic schedule derived from the report. Verify final data, classified errors, rollback behavior, retries, and side effects.

### Step 10: Monitor Post-Deployment

Compare deadlock rates, lock wait durations, query latency, retry counts, transaction age, and business invariants before and after the change.

## 24. Minimum Evidence Checklist

An incident should only be considered understood when you have enough evidence to answer:

- Is the raw deadlock event/report available?
- Which source identifies the victim?
- What are the participants and transaction IDs?
- Which resource and lock mode created each edge?
- What is the exact waiter → blocker cycle?
- Which statements were running at detection?
- Which earlier statements acquired the held locks?
- Were triggers, cascades, FKs, or indexes involved?
- What rollback scope applied to the victim transaction?
- Did the survivor commit or roll back?
- Did any external side effects occur before rollback?
- Which requests/operations need retry or reconciliation?
- Which invariants are at risk of violation?
- Is there a deterministic reproducer for the schedule?
- Are there regression tests and post-fix metrics confirming resolution?

If transaction history is missing, explicitly document the gap. Never infer an entire execution sequence solely from the final statement in a deadlock graph.

## 25. Conclusion

A deadlock graph reveals the dependency structure that trapped transactions: who waited on whom, on which resource, and with which lock mode. Transaction history tells you which operations acquired those locks, which transaction was chosen as the victim, which changes were rolled back, and how the surviving transaction ended.

To investigate accurately, read the raw report, build the resource and wait-for graphs, correlate participants with session/transaction/request IDs, and reconstruct the timeline from statement logs and application traces. Then confirm rollback scope, reconcile external side effects, and turn the failing schedule into a regression test. When reports lack history, state clearly what is unknown and gather further evidence; never treat a single final SQL statement as the whole cause of a deadlock.
