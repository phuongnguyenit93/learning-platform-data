# Rollback, Residual Locks, and Ability to Resume New Transactions

## Lesson Objectives

In reliability testing (VALIDATION_TESTING_TYPE_RELIABILITY_TEST), a failed transaction is only considered recovered when the system brings that transaction to a consistent state, releases the resources bound to it, and continues serving new work. A ROLLBACK command returning success is not enough to prove this. The connection may still be in an aborted transaction state, the session may hold an advisory lock, a worker may hold a semaphore, a distributed lease may not have expired, or the connection pool may return an unreset connection. Other transactions therefore remain blocked even after the original failing transaction has ended.

This lesson guides how to test rollback and lock release capability after errors, restarts, or failovers. The focus is on distinguishing transaction locks from session locks and distributed leases; verifying that transactions actually terminate; detecting residual locks, connections, threads, and workers; testing new transactions on both the same data and independent data; and measuring the time it takes the system to return to stable service. Examples use SQL and pseudocode for illustration; specific syntax and lock semantics must be verified against the deployed database, driver, and lock manager.

After this lesson, you will be able to:

- Distinguish a successful rollback, transaction termination, and resource release.
- Explain types of locks that can persist after failure: row/table locks, advisory locks, session locks, application locks, and distributed leases.
- Identify connections left in aborted or idle-in-transaction states.
- Inspect waiting transactions, blockers, deadlocks, lock timeouts, and prepared transactions.
- Design fault injection for pre-commit, during-commit, post-commit, and connection-loss errors.
- Verify the connection pool resets session state before reuse.
- Test lease expiry, fencing tokens, and stale owner risks after failover.
- Prove new transactions can proceed on the same row, table, and independent resources.
- Measure lock release time, transaction recovery time, and business recovery time.
- Collect evidence on data, lock graphs, pools, SLI/SLO, and RTO/RPO.

## 1. What Is Rollback and What Does It Guarantee?

A transaction groups a set of data operations into a unit of commit or rollback according to database semantics. When a transaction commits, changes are confirmed per durability and isolation configuration. When rolling back, uncommitted changes of the transaction are discarded according to the database's mechanism.

Rollback typically handles the atomicity of changes within that transaction. It does not automatically undo every side effect that occurred outside the transaction, nor does it guarantee that every type of lock or resource across all layers has been released.

### 1.1 States to Distinguish

| State | Meaning | What Must Be Verified |
|---|---|---|
| Statement failed | A statement failed | Is the transaction still active or marked aborted? |
| Rollback requested | Application sends rollback command | Did the database receive and complete the rollback? |
| Transaction rolled back | Database discarded uncommitted changes | Has the transaction ID terminated? |
| Transaction closed | Transaction no longer holds execution state | No open transaction remains on the session |
| Transaction locks released | Locks belonging to the transaction were released | Can waiters acquire the lock per rules? |
| Session reset | Connection returned to a safe state for reuse | No leaked session locks, settings, or transaction states |
| Business operation resolved | Business operation has a final outcome or managed unknown state | No invalid side effects or abandoned operations |
| Service recovered | System continues accepting and completing new transactions | SLIs and resources remain stable over a verification window |

An application may log “rollback completed” while the connection sits in the pool with unreset transaction state. Or transaction locks may be released while a session-level advisory lock remains. Therefore, each layer must be observed.

### 1.2 Rollback Is Not Compensation

Rollback can only revert changes inside the transaction boundary managed by the database. For example, if a transaction updates both the orders and inventory tables in the same database, rollback can discard both uncommitted changes.

If the transaction already called a payment provider, sent an email, or published a message to a broker, those side effects typically do not roll back automatically with the database. You need idempotency, transactional outbox/inbox, saga, or compensation.

Example:

1. Service calls the payment provider and the provider authorizes.
2. Service updates the database, but the transaction rolls back.
3. The payment authorization still exists at the provider.
4. The system must look up the operation via idempotency key and void/refund or complete the internal update per rules.

Do not conclude data and business state are restored simply because the database transaction rolled back successfully.

## 2. Types of Locks That Can Persist

The word “lock” can refer to different mechanisms. Each type has its own scope and lifecycle. Before investigating, determine whether the lock is managed by the database, connection/session, application, or a distributed system.

### 2.1 Transaction-Scoped Locks

Row locks, table locks, and many internal locks are typically tied to a transaction. They are held until the transaction commits or rolls back, depending on database semantics.

If a transaction rolls back and the database confirms the transaction has ended, normal transaction-scoped locks must be released. If waiters remain blocked, look for other blockers, other transactions, or longer-scoped locks.

### 2.2 Session-Scoped Locks

Some databases provide advisory or application locks bound to a session. These locks can outlive the transaction and are only released when:

- the application calls the corresponding unlock function;
- the session ends;
- the physical connection is truly closed;
- the database applies a dedicated cleanup mechanism.

With a connection pool, “returning a connection to the pool” does not necessarily close the database session. If a session lock was not released, the next request borrowing that same session may inherit the lock state.

### 2.3 Application Locks

Applications may use mutexes, semaphores, monitors, distributed maps, or lock services to protect resources. Database rollback has no awareness that these locks exist.

If an exception occurs before the unlock block, the lock may be held indefinitely. Use constructs that guarantee release such as try/finally, RAII, or scoped locks appropriate to the language.

### 2.4 Distributed Leases

Distributed locks are commonly implemented as time-bounded leases in Redis, databases, coordination services, or lock managers. A lease may persist after a process dies until its TTL expires or it is explicitly released.

Relying solely on TTL may not be safe enough. An old owner might suffer a long pause, the lease expires, a new owner acquires the lease, and then the old owner resumes and writes data. Fencing tokens or epoch checks allow the system to reject operations from stale owners.

### 2.5 Locks Held by Waiting Transactions

A transaction may still hold locks while waiting on:

- a query or statement;
- a connection from the pool;
- a dependency response;
- a thread or callback;
- an I/O operation;
- another transaction;
- a distributed lease.

If the application does not send a rollback or cancel the transaction on timeout, locks can continue to be held. A client-side timeout does not mean the database aborted the transaction.

### 2.6 Lock Scope and Lifecycle

| Lock Type | Typical Scope | Release Condition to Verify |
|---|---|---|
| Row/table transaction lock | Transaction | Commit/rollback or transaction abort completes |
| Transaction advisory lock | Transaction | Transaction ends |
| Session advisory lock | Session/connection | Explicit unlock or session closed |
| Application mutex | Process/thread/task | finally/RAII or owner termination |
| Distributed lease | Cluster/resource | Release, TTL expiry, and fencing |
| Schema/migration lock | Database/object | Migration completes or lock manager cleanup |
| Prepared transaction lock | Prepared transaction | Commit/rollback of prepared transaction |
| Queue/worker permit | Worker pool | Permit returned in all exit branches |

Do not assume all databases share identical semantics. Verify engine documentation and how the application uses the driver.

## 3. Transaction Lifecycle and Common Leak Points

A transaction typically passes through: acquiring a connection, starting the transaction, reading/writing data, committing or rolling back, resetting the session, and returning the connection to the pool.

Failures can occur at any point. The actual state at each point must be determined.

### 3.1 Before the Transaction Starts

If the application acquires a connection and fails before BEGIN, the connection may still carry session state from its previous use. Verify whether the pool resets transaction isolation, schema, role, search path, timezone, temporary objects, and session locks per contract.

### 3.2 Inside the Transaction

When a statement fails, some databases mark the transaction as aborted. Subsequent statements may be rejected until rollback. If the application catches the exception and continues using the connection without rolling back, the connection can get stuck.

Some errors like deadlocks cause the database to automatically abort a transaction. The application still must recognize the state and safely return the connection to the pool.

### 3.3 During Rollback

Rollback itself takes time and can fail due to network disconnect, process termination, or database failover. If the client receives no response, the rollback outcome may be unknown.

Do not assume “rollback request sent” means “rollback completed.” Check session/transaction state from the database side or open an independent connection to verify.

### 3.4 After Rollback but Before Returning Connection

This is where session state is easily overlooked. Transaction locks may have been released while advisory locks, temporary state, or session variables remain. The pool must reset or evict connections that cannot be safely reset.

### 3.5 During Connection Reuse

If a connection is not reset, subsequent requests may:

- encounter an aborted transaction;
- be blocked by a session lock;
- run under the wrong isolation/role/schema;
- inherit unintended session settings;
- see leftover temporary objects or old state;
- cause cross-tenant or cross-request contamination.

Therefore, tests must inspect not just the failing connection, but also new requests borrowing that connection.

## 4. Designing Safe Rollback in the Application

The application must ensure every exit branch closes the transaction and returns the connection in a safe state.

### 4.1 Always Clean Up in `finally`

Generalized Java/JDBC example:

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        updateOrder(connection, orderId);
        reserveInventory(connection, orderId);
        connection.commit();
    } catch (Exception failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
            // Mark this connection unusable; pool should evict it.
            throw new ConnectionCleanupException(failure);
        }
        throw failure;
    }
}
~~~

This is a generalized example. Pool behavior on closing connections, resetting state, and evicting connections depends on the library used. If rollback fails or connection state is indeterminate, that connection should not be returned to the pool as if it were clean.

### 4.2 Do Not Swallow Rollback Errors

If a business statement fails and the rollback also fails, the report must preserve both errors. The rollback failure may be evidence that the transaction did not terminate or the connection was lost.

Do not overwrite the original exception with the rollback exception without preserving the causal link. Log transaction/correlation IDs and connection state for investigation.

### 4.3 Distinguish Connection Close from Transaction Rollback

Closing a connection can cause the database to roll back uncommitted transactions if the session truly terminates, but do not rely on this as the sole cleanup mechanism. With a pool, close usually just returns a proxy connection to the pool; the physical session may remain open.

The application should explicitly roll back before returning the connection. The pool must inspect/reset state and evict broken connections.

### 4.4 Keep Transaction Boundaries Small

Long transactions hold locks longer and increase error probability. Avoid holding transactions open while making HTTP dependency calls or waiting on user input. For multi-step workflows, use a durable state machine, outbox, or saga instead of spanning a single database transaction across multiple systems.

### 4.5 Lock Acquisition Must Have Timeouts

Every lock acquisition should have a time limit aligned with the business deadline. A lock timeout must lead to transaction termination or lock release per policy. A timeout that merely stops the caller from waiting does not necessarily cancel the statement on the database side.

## 5. Connection Pool and Session Reset

A connection pool reuses physical connections to reduce connection setup overhead. It is also where session state can outlive a request or transaction.

### 5.1 States to Verify Before Returning to the Pool

- No open transaction remains.
- No aborted transaction remains.
- No unexpected session-scoped locks remain.
- Auto-commit and isolation level are restored to defaults.
- Read-only flag, schema, role, and search path are correct.
- Session variables and timeouts are reset.
- No open cursors or result sets remain.
- No background statements or queries remain running.
- Connection is not in a broken state.
- No associated threads, semaphores, or application locks are held.

### 5.2 Reset or Evict?

If the pool can completely reset the connection and verify it succeeded, the connection can be reused. If the state is unknown or reset fails, evict the connection and create a new one.

Do not rely solely on a validation query like `SELECT 1`. That query proves the connection can execute a simple statement; it does not prove the session is free of advisory locks or lingering transaction state.

### 5.3 Testing Session Locks

For databases supporting session advisory locks, verify from an independent session:

1. Session A acquires a session-scoped lock.
2. Session A executes a failing operation and rolls back the transaction.
3. Session A returns the connection to the pool.
4. Session B attempts to acquire the same lock.
5. If B remains blocked, determine whether session A is still alive and holding the lock.
6. Verify pool reset/evict behavior and confirm the lock is released.

Use a dedicated test database and controlled lock keys so out-of-scope workloads are unaffected.

### 5.4 Connection Pool Exhaustion

A hung transaction can hold connections until the pool is exhausted. Then new transactions cannot reach the database even though the database is healthy.

Monitor:

- active connections;
- idle connections;
- pending borrowers;
- acquisition latency;
- acquisition timeouts;
- max pool size;
- connection lifetime;
- connection evictions;
- connections marked broken.

Distinguish pool wait from database lock wait. If the pool cannot issue a connection, the transaction has not even entered the database.

## 6. Residual Lock Types and How to Verify Them

### 6.1 Held Row Locks

Another transaction may be holding a row lock on the same record. When a new transaction waits, find the actual blocker. Do not assume the recently rolled-back transaction is still the blocker if it has already terminated.

Inspect transaction ID, session ID, lock mode, wait event, and transaction open duration. If the blocker is a different transaction, address the root cause in that transaction.

### 6.2 Advisory Locks

Application-managed advisory locks are typically not tied directly to rows. Know whether the lock is transaction-scoped or session-scoped. Check lock owner, key, session, and acquisition timestamp.

For session locks, rollback may not release them. Call the appropriate unlock API or close the physical session. When using a pool, verify whether the session is reused before the lock is released.

### 6.3 Prepared Transactions

Some databases support prepared transactions/two-phase commit. A prepared transaction can hold locks until the coordinator sends commit or rollback for the prepared transaction. If the coordinator dies, the prepared transaction can persist and block new transactions.

Have a procedure to locate old prepared transactions, obtain the final decision from the coordinator, and resolve them by exact transaction ID. Do not automatically roll back every prepared transaction just because it is old; doing so can cause state divergence across participants.

### 6.4 Metadata/Schema Locks

DDL or migrations can hold metadata locks and block new queries. Rolling back a business transaction does not release locks held by a migration or another session. Track lock owner, object type, and wait duration.

### 6.5 Application Mutexes and Semaphores

If a worker acquires a semaphore and throws an exception, the permit must be returned in `finally`. If the process is alive but a thread hangs, the lock may persist. Track owner thread, acquisition timestamp, waiters, and permits in use.

### 6.6 Distributed Leases

Leases need an owner token, expiration time, and fencing token/epoch. When an old owner loses connectivity, the lease may remain until TTL. Once the lease expires, a new owner can take over. However, the old owner may resume running after a long pause.

All writes must validate a monotonically increasing fencing token or equivalent mechanism. Simply checking “I still think I hold the lock” is insufficient.

## 7. Transaction Timeout, Cancellation, and the UNKNOWN State

An application-side timeout only tells the caller it did not receive a result within the deadline. It does not prove the transaction rolled back.

### 7.1 Three Different Situations

- Server has not committed: the transaction may still be running or may have rolled back.
- Server committed, response lost: the business operation completed, yet the caller sees a timeout.
- Server rolled back, response lost: the caller does not know the outcome without looking it up.

An operation ID or idempotency key is required to determine the outcome before retrying.

### 7.2 Canceling a Statement Is Not Equal to Rollback

Drivers can send a statement cancel request. The database may need time to stop the query and bring the transaction back to a valid state. The application must execute a rollback or close/evict the connection per driver semantics.

Track the time from client timeout until the query actually stops, the transaction terminates, and locks are released. These are distinct milestones.

### 7.3 Retrying After UNKNOWN

Before retrying a write operation:

1. Look up the operation ID/idempotency key.
2. Verify the business record or external side effect.
3. If already committed, return the old result.
4. If confirmed rolled back, retry per policy.
5. If still unknown, retain state and continue reconciliation.

Do not retry with a new key to avoid creating duplicate side effects.

## 8. Testing the Ability to Resume New Transactions

The core objective is to prove that after rollback or recovery, the system can process new transactions along both conflicting and non-conflicting paths.

### 8.1 Testing on the Same Record

If the failing transaction held a row lock on a record, a new transaction updating the same record is a direct test of lock release. Record wait start time, when the old transaction ended, and when the new transaction acquired the lock.

If the new transaction keeps waiting, identify the blocker using database lock views. Do not measure client latency alone.

### 8.2 Testing on Independent Data

A new transaction on a different row or table helps distinguish a database-wide outage from a localized lock. If independent operations are also blocked, the cause may be pool exhaustion, database recovery, a global lock, or a shared resource.

### 8.3 Testing Through the Same Connection Pool

After failure, send new requests through the same pool to test connection reuse. Measure:

- pool acquisition latency;
- connections evicted;
- new connections created;
- transaction begin success;
- query/commit latency;
- session state;
- lock waits.

Test both the path using reset old connections and the path using newly created connections.

### 8.4 Testing Data Correctness

New transactions must not merely execute; they must also observe valid data state. Check invariants, unique constraints, foreign keys, sequences/versions, and side effects. Do not treat “query succeeded” as sufficient if data remains in a partial state.

### 8.5 Testing Multiple Concurrent Transactions

After recovery, gradually increase concurrent new transactions, including transactions contending on the same rows/records. Verify lock fairness, isolation, and throughput. Confirm the old transaction no longer holds locks indefinitely and no waiters suffer starvation.

## 9. Fault Injection Matrix

Fault injection should target different points in the transaction lifecycle. Each run should vary one primary point to isolate causes.

| Fault | Injection Point | Expected Outcome to Verify |
|---|---|---|
| Exception inside transaction | After some writes but before commit | Data rolls back and transaction locks are released |
| Deadlock | Two transactions acquire locks in reverse order | One transaction is aborted; the other proceeds |
| Lock timeout | New transaction waits for a row lock | Times out on schedule and transaction is cleaned up |
| Client disconnect | While statement is running | Query/transaction stops per policy; locks not held indefinitely |
| App process kill | After BEGIN, before COMMIT | Database recovery discards uncommitted transaction |
| Pool return on failure | After rollback but before reuse | Connection is reset or evicted |
| Session lock leak | After transaction rollback | Session lock is unlocked or session is closed |
| Database restart | While transactions are open | Crash recovery, lock cleanup, and new transactions succeed |
| Primary failover | While transaction is processing | Commit outcome determined, fencing works, clients reconnect |
| Coordinator crash | While prepared transaction exists | Prepared transaction resolved per protocol |
| Lease owner pause | After acquiring distributed lease | Old owner is fenced when new owner takes over |
| Worker exception | After acquiring semaphore/application lock | Permit/lock is released in all branches |
| Network partition | Between client and database | No duplicate retries created; old sessions cleaned up |

### 9.1 Safety Prerequisites Before Injecting Faults

- Use an authorized test environment and database.
- Select dedicated test tables, tenants, and data IDs.
- Record baseline row/version and transaction IDs.
- Identify specific lock keys or rows.
- Set timeouts and stop conditions.
- Have a way to verify the fault has been cleared.
- Have cleanup procedures for connections, leases, workers, and test data.

Do not inject faults into production transactions or real data outside the approved scope.

## 10. Detailed Test Scenarios

### 10.1 Rollback After Acquiring a Row Lock

Hypothesis: transaction rollback releases the row lock and a new transaction can update the same record.

1. Create a test record with an initial version.
2. Session A starts a transaction and updates the record.
3. Hold transaction A open at a controlled synchronization point.
4. Session B attempts to update the same record; confirm B is waiting.
5. Trigger an exception or request rollback in A.
6. Verify transaction A terminates.
7. Measure when B acquires the lock and completes.
8. Re-read the record and check version/value.
9. Run transaction C on an independent record to confirm the service is not globally blocked.

Pass criteria: A's changes do not exist on rollback; B completes within target timeout; no blocker remains from A; C proceeds; final data satisfies invariants.

### 10.2 Client Timeout During Ambiguous Commit Outcome

Hypothesis: the system does not create duplicate transactions when the caller loses the response.

1. Send an operation with a unique idempotency key.
2. Inject a network disconnect around commit time.
3. Record caller timeout or connection reset.
4. Do not retry with a new key.
5. Query the operation ledger and business record.
6. Determine whether committed, rolled back, or unknown.
7. If committed, retrying with the same key must return the old result.
8. If rollback is confirmed, retrying with the same key can proceed per policy.
9. Verify the number of side effects equals one.

Pass criteria: outcome is determined or kept under managed UNKNOWN; no duplicate business operations.

### 10.3 Database Restart While Transactions Are Open

Hypothesis: after restart and crash recovery, uncommitted transactions roll back, old locks are released, and new transactions run.

1. Start transaction A and write uncommitted changes.
2. Hold the transaction at the defined point.
3. Restart the database using an authorized test fault mechanism.
4. Wait for the database to report readiness per operational criteria.
5. Connect from a new session and inspect transaction A.
6. Verify uncommitted changes do not appear.
7. Verify lock views contain no locks belonging to transaction A.
8. Send transaction B on the same row and transaction C on an independent row.
9. Measure time until both complete.
10. Reconcile data and application operation state.

Database readiness is not business recovery. Measure until the application reconnects, the pool stabilizes, and new transactions complete.

### 10.4 Session Advisory Lock Held Across Rollback

Hypothesis: transaction rollback does not release session-scoped locks; the pool must unlock or evict the session.

1. Session A acquires a session-scoped advisory lock in the test environment.
2. A begins a transaction and triggers an error.
3. A rolls back the transaction.
4. Return the logical connection to the pool via the normal application flow.
5. Session B attempts to acquire the same lock from an independent connection.
6. If B is blocked, verify session A still holds the lock.
7. Check pool reset hooks and physical connection state.
8. Unlock or evict session A per policy.
9. Confirm B acquires the lock and the new transaction completes.

This scenario distinguishes transaction rollback from session cleanup. Do not use session locks if the application does not require that lock type.

### 10.5 Deadlock and Resumption of Processing

Hypothesis: the database selects one transaction as a deadlock victim, that transaction terminates cleanly, and new transactions are unaffected.

1. Transaction A locks row X then requests row Y.
2. Transaction B locks row Y then requests row X.
3. Confirm the deadlock is detected.
4. Identify the victim and SQL state/error code.
5. Verify the victim transaction rolled back or entered an aborted state per engine.
6. Verify the victim's locks are released.
7. The remaining transaction completes.
8. Send new transactions on X/Y and verify resumption.
9. Verify victim retries use idempotency and attempt limits.

Do not retry deadlock transactions indefinitely with the same lock acquisition order; design consistent lock ordering or retries with jitter and a budget.

### 10.6 Distributed Lease and Stale Owner

Hypothesis: the old owner cannot write after the lease expires and the new owner takes over.

1. Owner A acquires a lease and fencing token N.
2. Pause A longer than the lease TTL or sever its connection.
3. Owner B acquires a new lease with token N+1.
4. Allow A to resume and attempt a write.
5. Verify storage/resource rejects token N.
6. B executes a new transaction and commits.
7. Verify only one valid owner can update state.

Lease TTL alone does not guarantee mutual exclusion when processes can pause and resume. Fencing must be checked where side effects execute.

## 11. Observing Locks, Transactions, and Connections

Collect sufficient metrics and queries to identify who holds locks, who is waiting, and whether transactions have terminated.

### 11.1 Metrics to Collect

- active transaction count;
- idle-in-transaction count;
- transaction age;
- lock wait count and duration;
- deadlock count;
- lock timeout count;
- blocked session count;
- prepared transaction count/age;
- session advisory lock count;
- pool active/idle/pending;
- connection acquisition latency;
- connection eviction/reset count;
- statement cancel latency;
- rollback duration;
- transaction begin/commit success;
- new transaction completion rate;
- business operation pending/unknown.

### 11.2 PostgreSQL: Observing Transactions and Blockers

The queries below are examples for PostgreSQL. Appropriate catalog read permissions are required; view and column names may vary across versions.

~~~sql
SELECT
    pid,
    usename,
    state,
    xact_start,
    query_start,
    wait_event_type,
    wait_event,
    backend_xid,
    left(query, 160) AS query_sample
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
ORDER BY xact_start;
~~~

To view waiting locks and blocker relationships:

~~~sql
SELECT
    a.pid AS waiting_pid,
    a.wait_event_type,
    a.wait_event,
    pg_blocking_pids(a.pid) AS blocking_pids,
    left(a.query, 120) AS waiting_query
FROM pg_stat_activity a
WHERE cardinality(pg_blocking_pids(a.pid)) > 0;
~~~

To view advisory locks:

~~~sql
SELECT
    locktype,
    pid,
    mode,
    granted,
    classid,
    objid,
    objsubid
FROM pg_locks
WHERE locktype = 'advisory'
ORDER BY pid;
~~~

Read these views from an administrative/observability session independent of the suspected connection. Do not run observation queries over a hung connection.

### 11.3 Distinguishing Blockers from Waiters

A session waiting for a lock is not the session holding the lock. Reports must include both:

- waiter ID and wait duration;
- blocker ID and transaction age;
- locked object/row/table or lock key;
- lock mode;
- transaction state;
- timestamp when the blocker ends;
- timestamp when the waiter resumes.

If the blocker has ended yet the waiter still waits, check for other blockers, session locks, pool waits, or application-level locks.

### 11.4 Connection Pool Telemetry

Track pools per instance and datasource. Cluster-wide aggregate metrics can hide a single instance leaking connections. Label by pool/service/instance at appropriate cardinality; do not use transaction IDs or user IDs as high-cardinality metric labels.

Detailed logs should contain trace IDs, operation IDs, and protected connection/session IDs to stitch acquire, begin, rollback, reset, return, and evict events together.

## 12. Measuring Lock Release Time and Transaction Recovery Time

Do not use a single timestamp for all steps. Separate milestones to identify which stage causes delay.

| Milestone | Meaning |
|---|---|
| T_fault | Fault or exception begins |
| T_cancel | Client/driver sends cancel if applicable |
| T_rollback_start | Application/database begins rollback |
| T_tx_end | Database confirms transaction ended |
| T_lock_release | Related locks are no longer held |
| T_connection_reset | Connection is reset or evicted |
| T_pool_ready | Pool has safe connections to issue |
| T_new_begin | New transaction begins successfully |
| T_new_commit | New transaction commits successfully |
| T_business_restored | Business journey meets recovery criteria |

You can calculate:

\[
T_{\text{rollback}} = T_{\text{tx end}} - T_{\text{rollback start}}
\]

\[
T_{\text{lock release}} = T_{\text{lock release}} - T_{\text{fault}}
\]

\[
T_{\text{new transaction}} = T_{\text{new commit}} - T_{\text{fault}}
\]

\[
T_{\text{business recovery}} = T_{\text{business restored}} - T_{\text{fault}}
\]

In reports, use unambiguous milestone names and formulas. If locks are released before the pool resets, time to a new transaction may still be dominated by connection acquisition or reconnects.

### 12.1 Defining Steady State

One successful new transaction is not enough. During an observation window, require:

- no unexpected residual transactions/locks;
- lock waits and pool acquisitions returned to baseline ranges;
- transaction begin/commit success rates meet SLO;
- p95/p99 latency meets targets;
- no abnormal spikes in deadlocks/timeouts;
- no overdue pending/unknown operations;
- data satisfies invariants;
- pool does not keep evicting or creating connections abnormally.

Measure under representative workload and for long enough to reveal recurring lock leaks or pool exhaustion.

## 13. Checking Data Integrity After Rollback

A successful rollback must be verified through data, not logs alone.

### 13.1 Checking Uncommitted Changes

Before the test, record a snapshot/version of the record. In transaction A, modify one or more columns without committing. After rollback or restart, read from a new session and confirm the old values remain.

### 13.2 Checking Committed Changes

If commit succeeded while the client lost the response, the record must exist exactly once. Retrying with the same idempotency key must not create a second record or side effect.

### 13.3 Checking Cross-Table Invariants

Example for orders:

- line item counts match total quantities;
- total amount matches line items and fees;
- reservation status matches the order;
- payment ledger matches the external reference;
- outbox event exists if the business transaction committed;
- no orphaned records exist after rollback.

### 13.4 Checking Sequences and Side Effects

Some databases do not revert sequence values when a transaction rolls back. Therefore, gaps in ID sequences do not necessarily indicate data loss. Distinguish valid sequence gaps from missing business records.

For external messages/emails/payments outside the database, verify idempotency keys and provider references. Internal rollback does not erase external side effects.

## 14. SLI/SLO and Reliability Criteria

SLIs must measure both cleanup and the ability to resume new transactions.

Example SLIs:

- ratio of new transactions starting successfully within target time after a fault;
- ratio of new transactions committing within deadline;
- p95/p99 lock wait;
- time from rollback to lock release;
- ratio of connections properly reset or evicted;
- count of idle-in-transaction sessions exceeding threshold;
- residual session lock count;
- ratio of UNKNOWN operations after reconnect;
- duplicate side effect rate;
- time until business journey recovers.

Example test criteria (values must be set according to the actual system):

- Transactions roll back and release locks within the defined deadline.
- New transactions on the same record start and commit within SLO.
- Independent transactions continue running during recovery.
- The pool does not reissue connections with aborted transactions or unexpected session locks.
- No uncommitted data appears after recovery.
- No duplicate side effects occur when commit outcome is ambiguous.
- No residual locks/sessions/leases exist beyond TTL and policy.
- RTO is measured until new business transactions complete, not just database process health.

Do not treat illustrative numbers as universal standards. SLOs must be grounded in business deadlines, normal lock durations, pool capacity, and operational requirements.

## 15. Test Evidence and Reporting

A good report should allow someone else to reconstruct which transaction failed, which locks were held, when they were released, and how new transactions resumed.

Store at minimum:

- test run ID, release/build, and database version;
- schema/migration version;
- datasource/pool configuration;
- transaction ID, session ID, and operation ID;
- locked row/key/object within test scope;
- lock type and lock mode;
- fault type, target, start/end;
- rollback request and database result;
- before/after lock graph;
- pool active/idle/pending/reset/evict counts;
- waiter and blocker timeline;
- new transaction start/commit;
- before/after data and invariants;
- external side effect/idempotency evidence;
- latency, errors, lock wait, and recovery times;
- SLI/SLO, RTO/RPO, and steady-state window;
- log/trace/metric references;
- cleanup and final state.

Do not record credentials, sensitive payloads, or personal data in reports. Use test IDs and references with appropriate access controls.

### 15.1 Timeline Template

| Milestone | Event | Evidence |
|---|---|---|
| T0 | Baseline transactions | Begin/commit latency, pool, lock metrics |
| T1 | Transaction A begins | Transaction/session ID, row/key |
| T2 | Fault injected | Fault ID, interruption point |
| T3 | Rollback/cancel | App logs and database state |
| T4 | Transaction A terminates | Transaction catalog/connection state |
| T5 | Locks released | Lock view and waiter progress |
| T6 | Connection reset/evicted | Pool metrics and physical session |
| T7 | Transaction B begins | New transaction ID |
| T8 | Transaction B commits | Commit result and data invariants |
| T9 | Steady state | SLIs/SLOs and resources over window |

### 15.2 Outcome Classification

- **PASS:** rollback or recovery verified; locks and resources released per policy; new transactions complete; data is correct; SLIs/RTO met.
- **FAIL:** new transactions remain blocked, connection/session state leaks, data is corrupt, duplicate side effects occur, or recovery exceeds targets.
- **INVALID:** fault did not occur, test used the wrong lock scope, generator/telemetry unreliable, or out-of-scope environment affected.
- **INCONCLUSIVE:** unable to determine commit/rollback or missing lock/data evidence to conclude.

If an old transaction rolled back while a session lock still persists, do not mark PASS based solely on transaction status.

## 16. Common Pitfalls

- **Assuming successful rollback released all locks:** session/advisory/application locks may persist. Check every lock scope.
- **Assuming client timeout means transaction rolled back:** server may still be running or already committed. Look up transaction and operation state.
- **Running only `SELECT 1` to validate pooled connections:** query success does not prove a clean session. Check transactions, locks, and session state.
- **Closing only the logical connection:** the pool may keep the physical session. Verify true reset or eviction.
- **Swallowing rollback errors:** loses evidence of failed cleanup. Preserve both the original exception and rollback failure.
- **Holding transactions while calling dependencies:** locks are held long and failures propagate. Shrink transaction boundaries or use durable workflows.
- **Using TTL without fencing:** old owners can keep writing after lease expiry. Validate fencing tokens where side effects occur.
- **Ignoring prepared transactions:** locks can persist after coordinator death. Establish a procedure to decide commit/rollback for prepared transactions.
- **Measuring recovery via health checks:** database may be healthy while pools and business transactions remain non-functional. Measure through new transaction commits.
- **Not testing the same record:** testing only independent queries misses lingering row locks. Test both the contended resource and independent resources.
- **Retrying with a new idempotency key:** can create duplicate transactions after an UNKNOWN outcome. Look up and reuse the original key.
- **Checking only aggregate lock counts:** obscures who blocks whom. Collect blockers/waiters, lock modes, and transaction ages.
- **Ignoring session state:** reused connections can carry settings or locks from prior requests. Verify the reset contract.
- **Not testing concurrent new transactions:** a single succeeding transaction does not prove throughput and fairness recovered. Run representative load over a steady-state window.

## 17. Completion Checklist

Before concluding that rollback, residual locks, and resumption of new transactions have been verified, confirm:

- [ ] Transaction boundaries and database/lock manager types are identified.
- [ ] Transaction locks, session locks, application locks, and distributed leases are distinguished.
- [ ] Transaction/session/operation IDs exist to link the timeline.
- [ ] Rollback requests and transaction termination are independently verified.
- [ ] No unexpected aborted or idle-in-transaction sessions remain.
- [ ] Row/table/advisory/prepared/schema locks are checked per scope.
- [ ] Connection pool resets or evicts unsafe connections.
- [ ] No residual session state, cursors, statements, or permits remain.
- [ ] Distributed leases have verified expiration and fencing.
- [ ] Pre-commit, during-commit, post-commit, and disconnect faults were tested.
- [ ] Deadlocks, lock timeouts, database restarts, and failovers were tested.
- [ ] New transactions on the same record can start and commit.
- [ ] New transactions on independent resources continue operating.
- [ ] Concurrent new transactions and lock fairness were tested.
- [ ] Data invariants, idempotency, and external side effects were reconciled.
- [ ] Lock release, pool ready, new transaction, and business recovery times were measured separately.
- [ ] SLI/SLO, RTO/RPO, and steady-state windows are defined.
- [ ] Reports include fault timelines, lock graphs, pool metrics, data evidence, and conclusions.

## Conclusion

Rollback is only one step in the recovery process. You must verify that the transaction has terminated, properly scoped locks have been released, connections/sessions are reset or evicted, stale leases no longer hold write authority, and data satisfies invariants. The decisive test is sending new transactions against both the contended resource and independent resources, then confirming they commit properly within targets. By measuring rollback, lock release, pool readiness, and business recovery separately, the team can prove the system truly resumed new transactions after an incident rather than merely reporting that the database or health check came back up.
