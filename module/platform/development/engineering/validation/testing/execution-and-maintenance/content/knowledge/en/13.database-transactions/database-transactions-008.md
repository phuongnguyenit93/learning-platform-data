# Diagnosing Deadlocks, Connection Leaks, and Transaction Timeouts

When tests or applications interact with a database, a request may hang waiting on a lock, a transaction may abort due to timeout, or a connection pool may run out of idle connections to allocate. On the surface, symptoms often look identical: slow API responses, timed-out tests, hung CI jobs, or bursts of concurrent request failures. However, their root causes and remedies differ. A deadlock is a circular lock-wait cycle; a connection leak occurs when a connection is borrowed and not returned on time; a transaction timeout happens when a transaction exceeds its configured duration limit. In addition, there are lock wait timeouts, statement/query timeouts, and pool acquisition timeouts.

Accurate diagnosis requires correlating evidence from the database, connection pool, application logs, and request traces. Operators must determine **which session is waiting, which session holds the lock, when the transaction started, who currently holds the connection, and which layer triggered the timeout**. Only after gathering evidence should you choose a fix and verify data consistency after rollback or retry.

## 1. Distinguishing the Three Core Problems

| Problem | Nature | Common Symptoms | Priority Inspection Sources |
| --- | --- | --- | --- |
| Deadlock | Two or more transactions form a circular wait on resources/locks | Database detects deadlock and aborts one transaction; error includes deadlock details | Lock wait graph, database error log, transaction/session views |
| Connection leak | Application borrows a connection from the pool without returning it | Active connections rise, idle drops, pending borrowers climb, pool exhausts | Pool metrics, leak detection logs, acquisition stack traces |
| Transaction timeout | Transaction exceeds its configured time limit | Transaction rolls back/aborts or request times out | Transaction manager, database sessions, application logs, and timeout config |

These three issues can interact without being identical. A transaction stalled on a lock holds its connection longer, exhausting the pool. An exhausted pool causes requests to wait for connections and hit acquisition timeouts even when the database has no deadlock. A long transaction can time out due to slow queries, lock waits, or code keeping a transaction open while awaiting an external service.

## 2. Understanding Deadlock Cycles

A deadlock occurs when each transaction holds a resource another transaction needs while simultaneously waiting for a resource held by another. When wait relationships form a cycle, no transaction can proceed unless one yields or is aborted.

Example of two transactions updating two accounts in opposite order:

```mermaid
flowchart LR
    A[Transaction A] -->|Holds lock on Account 1| R1[(Account 1)]
    B[Transaction B] -->|Holds lock on Account 2| R2[(Account 2)]
    A -->|Waits for lock on Account 2| R2
    B -->|Waits for lock on Account 1| R1
```

Sequence of events:

1. Transaction A locks the Account 1 row.
2. Transaction B locks the Account 2 row.
3. A needs Account 2 and waits on B.
4. B needs Account 1 and waits on A.
5. The database detects the cycle and picks one transaction as the deadlock victim to abort/roll back, freeing locks for the remaining transaction.

Databases typically detect deadlocks automatically using engine-specific mechanisms. The victim transaction receives an error such as `deadlock detected` or `deadlock victim`, while the other transaction can proceed. Exact error codes and rollback semantics depend on the database engine, driver, and transaction manager.

### Deadlock vs. Normal Lock Wait

A transaction waiting for a lock is not necessarily a deadlock. If A holds a lock and B waits on A, while A does not wait on B or anything held by B, that is simply blocking or a lock wait. B resumes once A commits or rolls back. A deadlock requires a cycle.

| Scenario | Cycle Exists? | Typical Outcome |
| --- | --- | --- |
| B waits on A; A is running and will commit | No | B proceeds once A releases locks |
| A waits on B and B waits on A | Yes | Database detects cycle and aborts one transaction |
| B waits on A past lock wait limit | Not necessarily | B receives a lock wait timeout |
| Query runs slowly without waiting on locks | No | Likely slow query, missing index, or resource load |

Never declare a deadlock solely because a request hangs. Look for wait-graph evidence or a deadlock message from the database.

## 3. Common Causes of Deadlocks

Deadlocks typically arise when concurrent transactions access the same dataset in inconsistent orders or hold locks too long:

- Two flows update multiple tables in opposite orders.
- One transaction updates parent then child, while another updates child then parent.
- Queries lock broad row ranges due to missing indexes or unselective predicates.
- Transactions read and update multiple rows without deterministic ordering.
- Background jobs and user requests modify the same set of records concurrently.
- Isolation levels or locking clauses widen lock scopes beyond expectations.
- Transactions hold locks while making HTTP calls, awaiting user input, or performing long work.
- Foreign keys, unique constraints, triggers, or indexes acquire extra locks unnoticed in application code.

A deadlock is not necessarily a database bug. The database is protecting consistency by detecting and breaking the cycle. Root causes usually reside in data access order, transaction length, or query design.

## 4. Reading Deadlock Reports and Lock Wait Graphs

When a deadlock occurs, the database may log participating transactions, active statements, requested locks, held locks, and the victim transaction. This is the primary evidence for tracing the cycle.

When reading a report, identify:

1. Transaction/session ID of each participant.
2. Statements running at the time of deadlock.
3. Locked objects: table, index, row/key, page, or resource depending on the engine.
4. Held lock modes and requested lock modes.
5. Which transaction waits on which transaction.
6. Which transaction was chosen as victim and the error returned to the application.
7. Application name, user, host, request ID, or trace ID if recorded by the database.

Do not inspect only the final SQL statement. A transaction may have acquired a lock in an earlier statement and deadlocked on a later one. Examine the full transaction sequence or sufficient contextual logs.

### Example Access Ordering Causing Deadlock

```text
Flow A                         Flow B
------                         ------
BEGIN                          BEGIN
UPDATE account_1               UPDATE account_2
UPDATE account_2 (waits B)      UPDATE account_1 (waits A)
```

A common fix is standardizing update order by ascending ID or a fixed rule across all code paths. However, check every path and implicit locks from foreign keys/triggers—not just the two visible SQL statements.

## 5. Diagnosing on PostgreSQL

PostgreSQL provides `pg_stat_activity`, `pg_locks`, and `pg_blocking_pids()` to inspect sessions and blocking relationships. Appropriate monitoring privileges are needed; query details from other sessions may be restricted depending on privileges and settings.

### Finding Waiting Sessions and Blockers

```sql
SELECT
    a.pid,
    a.usename,
    a.application_name,
    a.client_addr,
    a.state,
    a.wait_event_type,
    a.wait_event,
    now() - a.xact_start AS transaction_age,
    pg_blocking_pids(a.pid) AS blocking_pids,
    left(a.query, 300) AS query_sample
FROM pg_stat_activity AS a
WHERE a.datname = current_database()
  AND a.pid <> pg_backend_pid()
  AND (
      cardinality(pg_blocking_pids(a.pid)) > 0
      OR a.state = 'idle in transaction'
  )
ORDER BY a.xact_start NULLS LAST;
```

This query helps spot blocked sessions and `idle in transaction` sessions. It is a point-in-time snapshot; a blocker may finish before you review the output. Not every `idle in transaction` session indicates a deadlock, yet such transactions can hold locks and warrant investigation.

### Inspecting Held and Requested Locks

```sql
SELECT
    l.pid,
    a.application_name,
    l.locktype,
    l.mode,
    l.granted,
    l.relation::regclass AS relation_name,
    l.transactionid,
    a.state,
    a.wait_event_type,
    a.wait_event,
    left(a.query, 300) AS query_sample
FROM pg_locks AS l
LEFT JOIN pg_stat_activity AS a ON a.pid = l.pid
WHERE l.database = (
    SELECT oid FROM pg_database WHERE datname = current_database()
)
ORDER BY l.granted, l.pid;
```

`granted = false` indicates a lock not yet granted. A single session can hold multiple locks; not every lock signals an issue. Correlate lock type, relation, transaction ID, and blockers.

### Checking Deadlock Logs

Inspect the PostgreSQL server log around the error timestamp. When configured, logs record `deadlock detected`, participating processes, and involved statements. `log_lock_waits` can log lock waits exceeding `deadlock_timeout`; manage logging settings carefully to avoid leaking sensitive query data or adding excessive load.

Never enable verbose logging arbitrarily in production. Follow operational change procedures, time-box changes, and account for sensitive data in query text.

## 6. Diagnosing on MySQL/InnoDB

For MySQL using InnoDB, inspect transaction and lock wait details via `information_schema.innodb_trx`, `performance_schema`, and `sys` schema views. Exact column/view names and detail levels depend on MySQL version.

### Viewing Active Transactions

```sql
SELECT
    trx_id,
    trx_state,
    trx_started,
    trx_wait_started,
    trx_mysql_thread_id,
    trx_query
FROM information_schema.innodb_trx
ORDER BY trx_started;
```

This query spots long-running and waiting transactions. `trx_query` may be `NULL` when an open transaction has no currently executing statement.

### Viewing Lock Wait Relationships

If the `sys` schema provides the view, inspect `sys.innodb_lock_waits` to locate waiting transactions, blocking transactions, wait duration, and related queries:

```sql
SELECT
    waiting_pid,
    blocking_pid,
    wait_age,
    locked_table,
    locked_index,
    waiting_query,
    blocking_query
FROM sys.innodb_lock_waits;
```

Verify view and column names against your deployed version. Where unavailable, query `performance_schema.data_lock_waits` joined with `data_locks` and `threads` per your MySQL version's schema.

### Viewing the Most Recent Deadlock

```sql
SHOW ENGINE INNODB STATUS;
```

The `LATEST DETECTED DEADLOCK` section typically contains participating transactions, held/requested locks, and the rolled-back victim. Because InnoDB retains only the latest deadlock in this status output, capture it promptly before a subsequent deadlock overwrites it. Server logs can also be configured to record detailed deadlock reports.

## 7. Connection Pools and Connection Leaks

Java applications typically use connection pools to reuse database connections. When code calls `DataSource.getConnection()`, the pool lends an idle connection. Calling `Connection.close()` on a pooled connection normally returns it to the pool rather than immediately closing the underlying socket.

A connection leak occurs when the application borrows a connection and fails to return it promptly. Common causes:

- Failing to close the connection on exception paths.
- Failing to close `ResultSet` or `Statement` objects, retaining references too long.
- Transactions neither committed nor rolled back while keeping the connection held.
- Forgetting to end transactions in `finally` blocks or framework lifecycles.
- Early returns skipping connection release.
- Async tasks retaining connections beyond the originating request.
- Passing connections across multiple layers without clear ownership.

A connection leak differs from a database having many sessions. Pools intentionally retain idle physical connections for reuse. Monitor active/in-use connections, idle connections, pending borrowers, and hold durations.

### Using try-with-resources with JDBC

```java
public Optional<Order> findOrder(long id) throws SQLException {
    String sql = "select id, status from orders where id = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, id);

        try (ResultSet result = statement.executeQuery()) {
            if (!result.next()) {
                return Optional.empty();
            }
            return Optional.of(new Order(
                result.getLong("id"),
                result.getString("status")
            ));
        }
    }
}
```

`try-with-resources` closes `ResultSet` and `PreparedStatement` and returns `Connection` to the pool even on early returns or exceptions. With ORM frameworks, rely on framework-managed transaction/session lifecycles and never manually close framework-owned connections.

### Do Not Accidentally Close Framework-Owned Connections

When a framework manages connections per transaction, repository code must not manually close or commit connections outside the framework's contract. Distinguish connections borrowed directly from `DataSource` from connections injected or managed by a transaction manager. Clear ownership prevents both leaks and double-closes.

## 8. Signs of Pool Exhaustion or Leaks

Key pool metrics include:

| Metric | Meaning | Signs to Investigate |
| --- | --- | --- |
| Active/in-use | Connections currently borrowed | Climbs continuously and never drops after load subsides |
| Idle/available | Connections ready to allocate | Sustained 0 while active sits at max |
| Pending/waiting borrowers | Threads waiting for a connection | Rises alongside acquisition latency or timeouts |
| Total/max | Total connections and pool cap | Pool frequently hits max |
| Acquire latency | Wait time to borrow a connection | Rises even though DB queries aren't correspondingly slow |
| Usage/hold duration | How long connections stay held | Specific connections held abnormally long |
| Leak detection warning | Connection held past warning threshold | Acquisition stack trace needs inspection |

A pool hitting max does not automatically prove a leak. Slow queries, long transactions, undersized pools, or sudden load spikes also drive active connections up. Compare pool metrics against database sessions, query latency, transaction age, and request throughput.

### Leak Detection Is a Warning, Not Automatic Reclamation

Some pools, such as HikariCP, provide a leak detection threshold that logs warnings when a connection stays borrowed too long, typically with the borrowing stack trace. It does not necessarily close the connection, because the operation might legitimately be slow. Too low a threshold causes false positives; too high delays detection.

When a warning fires, check whether the connection was eventually returned, whether the transaction stayed open too long, and which code path matches the stack trace.

## 9. Diagnosing Overly Long Transactions

Long transactions hold row/table locks, snapshots, or connections, increasing blocking and pool pressure. Common causes:

- Opening transactions too early, before validation or pure computation.
- Making HTTP calls, sending emails, or awaiting messages inside a transaction.
- Waiting on users or performing slow file I/O while a transaction stays open.
- Queries missing indexes or scanning too many rows.
- Processing oversized batches inside one transaction.
- Catching exceptions without rolling back or marking the transaction rollback-only.
- Nested transactions/propagation opening independent transactions or holding locks longer than expected.
- Hung threads or async flows failing to finish transactions.

States to distinguish:

- **Active transaction:** currently executing a statement or processing inside the transaction.
- **Idle in transaction:** connection is idle awaiting commands while the transaction stays open.
- **Lock wait:** transaction is blocked waiting for a lock grant.
- **Long-running query:** statement running slowly, possibly unrelated to locks.
- **Connection borrowed:** application still holds the connection even if the DB session appears idle.

`idle in transaction` deserves special scrutiny because the transaction stays open while sending no SQL, holding locks or blocking vacuum/cleanup depending on the engine. Trace which request/thread opened it and why it never committed or rolled back.

## 10. Distinguishing Timeout Types

The word "timeout" can refer to several distinct limits. Reading only a generic message makes it easy to tune the wrong parameter.

| Timeout Type | Duration Being Bounded | Example Symptom | Where to Inspect |
| --- | --- | --- | --- |
| Pool acquisition timeout | Wait to borrow a connection from pool | `getConnection()` fails to obtain a connection in time | Pool config/metrics and thread dumps |
| Lock wait timeout | Wait for a database lock | Statement waits too long for row/table lock | DB lock wait config and session views |
| Statement/query timeout | Execution time of one SQL statement | Query canceled for running too long | JDBC statement, driver, and DB settings |
| Transaction timeout | Total lifetime allowed for a transaction | Transaction manager marks rollback-only or aborts | Framework transaction manager and DB logs |
| Socket/network timeout | Wait for data over the connection | Driver stops receiving DB responses | Driver, network, proxy, and server logs |
| Request timeout | End-to-end request duration | API gateway/client returns timeout | Gateway, app traces, and downstream spans |
| Test timeout | Time limit for test method or suite | Test framework flags test timeout | JUnit/build tool and test logs |

Timeouts can nest. For example: request timeout 10s, pool acquisition timeout 3s, statement timeout 5s, and transaction timeout 7s. A request fails at whichever layer hits its limit first, while other layers continue cleanup or rollback. Record which timeout fired first.

### Never Blindly Increase All Timeouts to Mask Symptoms

Raising timeouts may temporarily suppress errors while letting threads and connections stay held longer, worsening pool exhaustion. Before adjusting limits, measure pool wait, lock wait, query execution, and transaction duration. Optimize queries or narrow transaction boundaries before raising timeouts.

## 11. Reading Timeouts Across Application and Database

When a request times out, align these milestones:

1. Request starts at gateway/client.
2. Application receives request and starts transaction.
3. Thread borrows connection from pool.
4. Database receives statement and starts processing.
5. Statement waits on locks or executes query.
6. Database returns result/error or client cancels request.
7. Application rolls back/commits and returns connection to pool.

If pool acquisition consumed nearly the entire request window, suspect pool exhaustion. If connection acquisition was fast but the statement waited on locks, investigate blockers/deadlocks. If the statement ran slowly with no lock wait, inspect query plans, I/O, CPU, and row counts. If the database finished yet the client timed out, inspect networking, serialization, or downstream work.

Logs should include request ID/trace ID, transaction ID if available, connection pool name, transaction start/end timestamps, and query/operation name. Avoid logging SQL parameters containing sensitive data into uncontrolled logs.

## 12. Ordered Incident Investigation Workflow

When tests or services hit deadlocks, connection leaks, or timeouts, investigate in this order to avoid losing evidence:

1. **Define scope:** environment, database, service, module, run ID, timestamp, and affected request count.
2. **Capture symptoms:** exact error, SQL/vendor code, timeout layer, test ID, and frequency.
3. **Collect pool metrics:** active, idle, pending, max, acquire latency, and leak warnings.
4. **Collect database sessions:** running/waiting sessions, transaction age, wait events, query samples, and application names.
5. **Identify blockers or deadlock graphs:** record session/transaction IDs, objects, and lock modes.
6. **Capture application traces/thread dumps:** identify threads holding connections and their call stacks.
7. **Correlate timelines:** synchronize timestamps across application, database, pool, and test runner.
8. **Pinpoint timeout layer:** pool, lock, statement, transaction, socket, request, or test framework.
9. **Check transaction states:** committed, rolled back, idle-in-transaction, rollback-only, or still holding a connection.
10. **Apply fix:** adjust lock order, queries, transaction scope, resource ownership, or timeout settings.
11. **Verify post-fix:** pool returns to baseline, no hung transactions remain, and data is consistent.

Capture essential evidence before killing sessions or restarting services. Restarting frees connections but destroys critical traces and prevents root-cause analysis.

## 13. Safe Deadlock Mitigation Measures

When the database detects a deadlock, the victim is typically rolled back or the statement/transaction aborted per engine and transaction manager rules. Applications may handle retryable errors, but must safely retry the entire transaction.

Measures:

- Standardize access ordering across multiple rows/tables in every code path.
- Keep transactions short and wrap only operations requiring atomicity.
- Add proper indexes to shrink locked row ranges.
- Lock only necessary rows; avoid overly broad locks.
- Never call external services or await users while holding transactions.
- Review isolation levels and `SELECT ... FOR UPDATE` against consistency needs.
- Split large batches into smaller units when business logic permits.
- Implement bounded retries for recoverable deadlock errors.

### Retries Must Be Bounded and Idempotent

Apply retries only to transactions safe to re-run. After a deadlock, the aborted transaction can be retried from the start. Never retry only the final statement, as earlier statements in the same transaction may have rolled back.

Retry rules:

- Match exact deadlock/serialization error codes per database and driver.
- Retry the entire transactional unit.
- Cap attempts and use backoff with jitter.
- Maintain idempotency for external side effects.
- Never retry validation, permission, or persistent constraint errors.
- Log attempt count, transaction ID, and retry reason.

If a transaction writes to the database and also sends emails or calls a payment provider, blind retries can duplicate external side effects. Use a transactional outbox, idempotency keys, or post-commit dispatch as designed.

### Intentional Session Termination

Only DBAs or authorized operators should cancel queries or terminate sessions after assessing blockers, impact, and ownership. Killing the wrong session can roll back valid work or disrupt users. Before intervening, record session ID, application name, query, transaction age, owner, and reason.

## 14. Mitigating Connection Leaks and Pool Exhaustion

When a pool exhausts, first identify which requests/threads hold connections. If a leak detection stack trace exists, trace back to the borrowing call site. Inspect all exit paths: early returns, exceptions, timeouts, cancellations, and async callbacks.

Measures:

- Close JDBC resources with `try-with-resources`.
- Follow framework transaction manager/ownership contracts.
- Guarantee rollback on exceptions and return connections to the pool.
- Never hold connections across HTTP calls, sleeps, or user waits.
- Close result sets/statements and avoid long-lived cursors.
- Never pass connections across threads unless supported by the framework.
- Monitor active/idle/pending counts and connection hold durations.
- Enable sensible leak detection thresholds in appropriate environments.
- Size pools based on database capacity and total replica counts rather than blindly raising max pool size.

Increasing pool size may reduce pending counts briefly while increasing database sessions and contention. When queries are slow or transactions hold connections too long, larger pools can overload the database. Budget maximum connections as replica count times pool size plus other clients and jobs.

## 15. Mitigating Transaction Timeouts

When transactions time out, identify where time is spent: acquiring connections, waiting on locks, running queries, or application processing. Then narrow transaction scope and optimize the bottleneck.

Measures:

- Begin transactions immediately before operations requiring atomicity, not prematurely.
- Commit/roll back right after database work completes.
- Avoid network calls, file I/O, or user interactions inside transactions whenever possible.
- Optimize queries and indexes; paginate or batch where appropriate.
- Avoid keeping transactions open during heavy in-memory processing.
- Review propagation, nested transactions, and transaction manager timeouts.
- Order statement/lock/transaction/request timeouts coherently.
- Ensure database-tier and framework-tier timeouts do not conflict.

Never raise timeouts merely to make tests pass. If a business process legitimately requires a long transaction, prove that resources, lock contention, and rollback behavior remain under control.

## 16. Designing Tests That Reproduce Deadlocks and Timeouts

Concurrency bugs are hard to reproduce with sequential requests. Tests must orchestrate operation ordering via barriers/latches against a production-compatible database engine.

### Controlled Deadlock Test

An integration test can:

1. Create two records and verify initial state.
2. Open two independent connections/transactions.
3. Have Transaction A lock record 1 and Transaction B lock record 2.
4. Use a barrier so both proceed together to request each other's lock.
5. Verify the database detects a deadlock or one transaction receives the expected error.
6. Verify the surviving transaction completes.
7. Re-read data to confirm no partial updates remain.
8. Clean up fixtures and close all connections on all exit paths.

Never use fixed `sleep()` calls as the primary synchronization mechanism. Use `CountDownLatch`, barriers, or equivalent synchronization primitives for deterministic ordering. Bound test timeouts so CI does not hang if deadlock detection behaves unexpectedly.

### Lock Wait Timeout Test

Have Transaction A hold a lock while Transaction B requests it with a low test-scoped lock wait timeout. Verify B receives the proper timeout error, then A commits/rolls back and the database returns to normal. This verifies blocking timeouts, not deadlocks.

### Connection Leak Test

Run a group of tests repeatedly against a small, controlled pool, verifying after each test that active connections return to baseline and pending borrowers do not climb continuously. Enable leak detection in test environments and inspect logs. Avoid asserting physical connection count equals zero, as pools legitimately keep idle connections.

### Transaction Timeout Test

Create a transaction exceeding its configured limit via a controllable mechanism, verify it rolls back, and verify no partial commits occur. Tests should distinguish transaction timeouts from statement timeouts and request timeouts.

## 17. Example: Transferring Funds Between Two Accounts

Suppose two concurrent requests transfer funds between Account A and Account B. If one flow locks A then B while the other locks B then A, a deadlock can occur.

One mitigation is locking accounts in a consistent ID order:

```java
@Transactional
public void transfer(long fromId, long toId, Money amount) {
    long firstId = Math.min(fromId, toId);
    long secondId = Math.max(fromId, toId);

    Account first = repository.findForUpdate(firstId);
    Account second = repository.findForUpdate(secondId);

    Account source = fromId == firstId ? first : second;
    Account target = toId == firstId ? first : second;

    source.debit(amount);
    target.credit(amount);

    repository.save(source);
    repository.save(target);
}
```

This is an illustrative example; locking clauses and transaction semantics depend on the database and framework. Every code path updating two accounts must follow the same ordering. If another path still locks in reverse order, deadlock risk remains.

Tests should run two concurrent bidirectional transfers and verify:

- Total balance is conserved per business rules.
- Neither account has partial writes.
- Deadlocks do not occur or are safely retried per policy.
- All connections return to the pool.
- No open transactions remain after the test finishes.

## 18. Evidence to Collect During Incidents

To make investigations reproducible, gather multi-layer evidence:

| Category | Information to Capture |
| --- | --- |
| Run context | Run ID, test ID, build/commit, environment, timestamp, and timezone |
| Database session | Session/process ID, transaction ID, user, application name, state, and transaction age |
| Lock | Waiter/blocker, lock type/mode, object/index, deadlock graph or report |
| SQL | Query sample/fingerprint, plan if relevant, statement start/end; avoid leaking sensitive parameters |
| Pool | Active, idle, pending, max, acquire latency, hold duration, and leak warnings |
| Application | Request/trace ID, thread name, stack trace, transaction boundary, and exception chain |
| Timeout | Timeout type, configured value, expiration timestamp, and originating layer |
| Outcome | Commit/rollback, victim transaction, retry count, and post-handling data state |

Timestamps should include timezone or UTC. If application and database clocks drift, note estimated skew and correlate using trace/request IDs. Never collect logs only after restarting or killing sessions; gather evidence before intervening when safe.

## 19. Common Pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Calling every lock wait a deadlock | Misdiagnosis and wrong code changes | Look for blocker/waiter cycles or deadlock reports |
| Immediately raising pool size on pool exhaustion | Can overload the database further | Inspect leaks, query latency, transaction age, and total pool across replicas |
| Raising all timeouts | Threads/connections held longer | Identify timeout layer and fix root cause first |
| Retrying one statement in a rolled-back transaction | Inconsistent data and transaction state | Retry the entire transaction from the start |
| Retrying external side effects without idempotency | Duplicate payments/emails/events | Use idempotency keys or outbox |
| Closing framework-managed connections | Breaks transactions or causes double-close errors | Identify ownership and follow transaction manager contract |
| Swallowing exceptions during cleanup | Leaks continue accumulating | Log errors and verify connections return |
| Reading only the last query in a deadlock | Misses locks acquired earlier | Inspect the full transaction/deadlock graph |
| Using sleeps in concurrency tests | Flaky tests under CI load | Use barriers/latches and explicit timeouts |
| Restarting services before collecting evidence | Loses sessions, stack traces, and deadlock context | Collect pool/session/log data before intervening |

## 20. Diagnosis and Prevention Checklist

When facing deadlocks, connection leaks, or transaction timeouts, confirm:

- [ ] Distinguished deadlocks, blocking, pool exhaustion, and timeout types.
- [ ] Recorded run ID, request/trace ID, database, environment, and timezone-aware timestamps.
- [ ] Captured session/transaction age, wait events, and blockers before intervening.
- [ ] Saved deadlock graphs or database logs where available.
- [ ] Correlated pool active/idle/pending/max and acquisition latency.
- [ ] Located borrowing stack traces and verified all cleanup paths.
- [ ] Identified whether timeout occurred at pool, lock, statement, transaction, socket, or request layer.
- [ ] Ensured transaction boundaries do not wrap network calls or unnecessary waits.
- [ ] Reviewed queries and indexes to minimize lock hold times.
- [ ] Standardized lock acquisition order across multi-resource update flows.
- [ ] Configured bounded retries with backoff and proper idempotency.
- [ ] Concurrency tests use explicit synchronization without fixed sleeps.
- [ ] Post-rollback/retry data consistency is verified.
- [ ] Connections and transactions return to baseline after tests.

Deadlocks, connection leaks, and transaction timeouts must be investigated across both the database and the application. Lock graphs reveal wait dependencies; pool metrics and stack traces reveal who holds connections; transaction ages and timeout configs reveal where time is spent. By collecting this evidence before intervening and fixing transaction scope, lock ordering, resource ownership, and retry policies based on real causes, teams reduce hangs, prevent pool exhaustion, and make concurrency tests reliable in CI/CD.
