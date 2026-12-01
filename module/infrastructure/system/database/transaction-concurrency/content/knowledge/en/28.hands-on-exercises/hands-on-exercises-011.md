# Reviewing a Transaction Design Before Going to Production

Before shipping a data-writing workflow to production, you must review how transactions protect business rules when multiple requests run concurrently, when a SQL statement fails, when connections drop, and when the system must retry. A design can pass sequential testing yet still cause lost updates, write skew, deadlocks, duplicate records, or long-open transactions once real load increases.

Reviewing transactions is more than checking whether the code contains `BEGIN`, `COMMIT`, and `ROLLBACK`. You need to understand which invariants must always hold, which rows and tables together form an atomic unit, whether the isolation level protects the reads, in what order locks are acquired, and how the application handles cases where it does not know whether a commit succeeded.

This lesson presents a systematic review approach—from business requirements to SQL, application code, operations, and deployment. The goal is being able to explain what a transaction will do along both the happy path and concurrency/failure paths.

## 1. Start from Business Invariants

An invariant is a data condition that must always hold after every committed transaction. Without stating invariants clearly, it is very hard to choose the right isolation level or locks.

Examples for orders and inventory:

- Inventory quantity must never be negative.
- An order has at most one active reservation for the same booking attempt.
- Total reserved quantity must not exceed sellable quantity.
- An order transitions to `CONFIRMED` only when its reservation succeeds.
- A resubmitted business request does not create an extra order or an extra inventory deduction.

For money transfers:

- Balances must never drop below permitted limits.
- A single transfer must debit the source account and credit the destination account together.
- Total funds across the two accounts are conserved, excluding explicitly defined fees.
- The same operation ID must not execute two transfers.

Express invariants as verifiable conditions. For example:

\[
available\_quantity \geq 0
\]

or:

\[
debit(operation) + credit(operation) = 0
\]

Invariants can span one row, multiple rows, multiple tables, or the entire system. A `CHECK` constraint can protect single-row conditions; unique constraints protect uniqueness; foreign keys protect references; however, multi-row aggregate rules may require transaction protocols, guard rows, exclusion constraints, or Serializable isolation depending on the model and DBMS.

During review, ask the designer: "After the transaction commits, what must strictly be true?" If the answer is merely "all SQL statements ran without errors," the design has not sufficiently specified its requirements.

## 2. Define the Atomic Unit and Transaction Boundaries

A transaction should include the changes that must succeed together or fail together to preserve invariants. Do not lump every task in a request into one long transaction simply because they belong to the same API call.

For example, creating an order might involve:

1. Checking products and prices.
2. Reserving inventory.
3. Creating the order and order lines.
4. Recording the reservation.
5. Recording an event to publish after commit.

If stock reservation, order creation, and recording the reservation must coexist or be cancelled together, they belong in the same database transaction. Calling a shipping service or sending email usually does not belong inside that transaction; emit those requests via an outbox after commit.

Diagram of a sound boundary:

```text
Request
  |
  +-- Read reference data / compute without holding locks
  |
  +-- BEGIN
  |     re-check mutable conditions
  |     conditional inventory update
  |     create order and order lines
  |     create reservation
  |     insert outbox event
  +-- COMMIT
  |
  +-- Worker sends events / calls external services
```

When reviewing, clearly mark:

- Where the transaction starts.
- Which statements run inside.
- Where commit or rollback happens.
- Which operations occur before or after the transaction.
- If a step fails, which changes must be undone.

In particular, never keep a transaction open while waiting on user input, HTTP services, message brokers, file I/O, or any operation with unbounded latency. External wait times prolong lock retention and amplify contention.

## 3. Verify Every Execution Path Terminates the Transaction

For every code branch, determine whether the transaction will commit or roll back. Branches to inspect include:

- Normal success.
- Validation failure after the transaction has begun.
- SQL constraint violation.
- Deadlock or serialization failure.
- Query timeout or user request cancellation.
- Runtime exception mid-processing.
- Connection loss before commit, during commit, or after commit.
- Rollback failure or connection reset failure.

In Java/JDBC, calling `Connection.close()` on a pooled connection typically returns the logical connection to the pool; it is not proof that the transaction rolled back or the physical session closed. The transaction manager/pool must ensure rollback and state reset before reuse. If connection state cannot be confirmed, the connection must be evicted from the pool.

Conceptual JDBC structure:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        performDatabaseWork(connection);
        connection.commit();
    } catch (Exception error) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            error.addSuppressed(rollbackError);
            // Connection may no longer be safe to reuse.
        }
        throw error;
    }
}
```

This is an illustrative skeleton. Production code must classify errors, handle uncertain commit outcomes, and use transaction manager/pool APIs to mark broken connections for eviction when needed. Never swallow exceptions and continue as if the transaction succeeded.

If using Spring or another transaction framework, review propagation, rollback rules, checked/unchecked exceptions, nested transactions, and how the framework acquires/releases connections. `@Transactional` does not automatically protect every case if an exception is caught without rethrowing, or if a method is invoked in a way that bypasses the transaction proxy.

## 4. Choose Isolation Level Based on Anomalies to Prevent

Do not pick an isolation level merely because a "higher one sounds safer." Identify which anomalies the business cannot tolerate and understand your DBMS's actual semantics.

| Level / strategy | Considerations |
|---|---|
| Read Uncommitted | Can allow dirty reads on some DBMSs; many MVCC engines do not literally read uncommitted data. |
| Read Committed | Each statement may see a different snapshot; watch out for non-repeatable reads and decisions spanning multiple reads. |
| Repeatable Read / Snapshot Isolation | Provides a more stable snapshot, yet some DBMSs still allow write skew or predicate-dependent anomalies. |
| Serializable | Guarantees outcomes equivalent to a serial order per DBMS semantics, though it may block on locks or abort transactions for retry. |

Write skew example: doctors A and B are both on call, and the invariant requires at least one person on call. Two transactions both count two doctors and each turns off a different doctor. Because they update two different rows, Snapshot Isolation can let both commit. Serializable can detect the dangerous dependency and reject one transaction; an explicitly locked guard row can also serialize the decision.

Reviews must ask:

- Are there multiple reads where an earlier read drives a later write decision?
- Can another transaction alter a predicate by inserting new rows?
- Is there an aggregate invariant spanning multiple rows?
- Can the rule be rewritten as a single conditional update statement?
- Are `SELECT ... FOR UPDATE`, a guard row, or Serializable needed?
- If Serializable returns a serialization failure, does the code retry the entire transaction?

Identically named isolation levels across PostgreSQL, MySQL InnoDB, SQL Server, and Oracle do not necessarily share identical implementations. Verify the exact DBMS, version, and configuration running in production.

## 5. Review Read-Then-Write Patterns

An error-prone pattern reads a value, computes in the application, and writes back without protecting the read value:

```sql
SELECT balance
FROM account
WHERE account_id = :id;

-- Application computes new_balance = balance - :amount

UPDATE account
SET balance = :new_balance
WHERE account_id = :id;
```

Two transactions can read the same stale balance and overwrite each other's results. Depending on the goal, use an atomic update:

```sql
UPDATE account
SET balance = balance - :amount
WHERE account_id = :id
  AND balance >= :amount;
```

Then check the affected row count. If you need to read multiple fields and make multiple decisions, lock the row using `FOR UPDATE` or an equivalent mechanism. If the decision depends on a multi-row predicate, locking one specific row may be insufficient.

During review, look for these patterns:

- `SELECT` followed by `UPDATE` based on the read value.
- `COUNT(*)` followed by `INSERT` to enforce a cap.
- Existence check followed by insert.
- Read status followed by status transition.
- Read version followed by write without a version predicate.
- Updating multiple rows in different orders across code paths.

For each pattern, ask whether a concurrent transaction can change data between read and write, and which mechanism prevents it.

## 6. Check Explicit Locks and Lock Ordering

Explicit locks require a concrete reason and scope. Slapping `FOR UPDATE` onto every query reduces throughput and increases wait times. Use weaker locks if they still protect the invariant, or use atomic updates where appropriate.

Two transactions acquiring the same set of locks in opposite orders can deadlock:

```text
T1: locks A -> requests B
T2: locks B -> requests A
```

A global rule may require always locking in ascending ID order:

```text
ids = sort(unique([accountA, accountB]))
BEGIN
  lock ids[0]
  lock ids[1]
  check and write
COMMIT
```

This rule must apply across every code path that can touch the same resources, including background workers, triggers, stored procedures, FKs, and cascades. SQL order in code does not always reveal the full physical lock order; cross-check deadlock graphs and engine behavior.

During review, list:

- Locked rows or logical resources.
- Order in which tables are accessed.
- Loops updating multiple IDs.
- Advisory/application locks if any.
- Triggers and cascades that may touch additional resources.
- Other code paths using reversed ordering.

## 7. Account for Implicit Locks from Indexes, Constraints, and Triggers

A short SQL statement can trigger far more database work than code visibly shows. Indexes must be maintained; unique constraints coordinate concurrent inserts; foreign keys validate parent rows; cascades update child rows; triggers write audits or update other tables.

Example of updating a child row:

```sql
UPDATE employee
SET department_id = :new_department_id
WHERE employee_id = :employee_id;
```

Beyond the `employee` row, the engine may inspect the `department` row, update FK indexes, and fire triggers. Another transaction deleting a department or writing audit records can touch related resources in a different order.

Before releasing, know:

- Which indexes are maintained by each insert/update/delete.
- Which unique keys may experience contention.
- Which FKs are checked and what their `ON DELETE`/`ON UPDATE` actions are.
- Whether child-side indexes support efficient parent-change checks.
- What secondary SQL triggers, procedures, and ORM flushes emit.
- Whether DDL/migrations can acquire metadata/schema locks.

Never disable constraints or triggers solely to reduce lock waits unless an equivalent mechanism protects the invariant. If triggers are complex, consider set-based operations or a transactional outbox while preserving business semantics.

## 8. Check Deadlocks and Retry Strategy

Deadlocks are a possible outcome in concurrent systems even with well-designed lock ordering. A clear retry policy is mandatory:

1. Identify deadlocks or serialization failures via DBMS/driver SQLSTATE or vendor codes.
2. End the failed transaction via rollback if still open; confirm a clean connection.
3. Wait with bounded backoff and jitter.
4. Start a fresh transaction.
5. Re-read data and re-run the entire logic, not just the last SQL statement.
6. Cap retry attempts and return a temporary error once the limit is reached.

Common error codes:

| DBMS | Deadlock | Serialization/update conflict |
|---|---|---|
| PostgreSQL | `40P01` | `40001` |
| MySQL InnoDB | Error `1213` | May use `40001` for deadlocks; classify by vendor code and actual cause. |
| SQL Server | Error `1205` | Error `3960` for snapshot update conflict. |
| Oracle | `ORA-00060` | `ORA-08177` |

Do not retry every `SQLException`. Unique/FK/check violations are usually data bugs or business conflicts; timeouts may warrant returning busy status; network errors during commit can leave uncertain outcomes. Your database adapter should classify errors by vendor code, SQLSTATE, and transaction state.

## 9. Handling Uncertain Commit Outcomes

An especially dangerous scenario occurs when the client sends `COMMIT`, the database commits, and the response is lost to a network timeout. From the client's perspective, you cannot conclude the transaction failed merely because no response arrived.

```text
Application                    Database
    |                              |
    |----------- COMMIT ---------->|
    |                              | Commit succeeds
    |<------ response lost --------X
    |
    +-- Client sees timeout
```

If the application resends a non-idempotent operation, data can be duplicated. Designs should carry a stable operation ID or idempotency key recorded together with business changes in the same transaction.

Example:

```sql
CREATE TABLE processed_operation (
    operation_id VARCHAR(100) PRIMARY KEY,
    result_reference VARCHAR(200),
    completed_at TIMESTAMP NOT NULL
);
```

When receiving the same operation ID again, the application checks the processed record and returns the stored outcome. If absent, it can re-execute with the same key and the unique constraint still prevents two concurrent executions from duplicating effects.

Never run `SELECT 1` on a new connection to conclude an earlier transaction rolled back. Reconcile durable state by operation ID or an equivalent business mechanism.

## 10. External Side Effects: Outbox or Saga

Sending emails, calling payment APIs, or publishing messages directly inside a transaction creates two failure windows:

- The external side effect happened, yet the database transaction rolled back.
- The database committed, yet the process crashed before sending the external side effect.

A transactional outbox writes the event in the same transaction as business data:

```sql
BEGIN;

UPDATE orders
SET status = 'CONFIRMED'
WHERE order_id = :order_id;

INSERT INTO outbox (event_id, event_type, aggregate_id, payload, status)
VALUES (:event_id, 'ORDER_CONFIRMED', :order_id, :payload, 'PENDING');

COMMIT;
```

A worker reads the outbox and dispatches after commit. Workers/consumers must be idempotent because messages can be redelivered. When a workflow spans multiple services and cannot share a single transaction, consider a saga with clearly defined compensating steps.

During review, identify which side effects can duplicate, be lost, or occur pre-commit; require corresponding operation IDs, deduplication, or an outbox.

## 11. Evaluate Transaction Duration, Timeouts, and Connection Pools

Long transactions increase lock hold times, snapshot retention, and rollback costs. Reviews must measure or estimate:

- Typical and p95/p99 transaction durations.
- Statement count and affected row count.
- Lock wait duration.
- Connection pool acquisition wait time.
- Commit/log-flush latency.
- Time spent in non-database work while holding a connection.

Timeouts serve distinct roles:

| Timeout | What does it protect? |
|---|---|
| Pool acquisition timeout | How long a request waits for a connection. |
| Query/command timeout | How long a SQL statement may run at the client/driver. |
| Lock wait timeout | How long to wait for a lock per DBMS configuration. |
| Transaction/request deadline | Maximum time for the entire unit of work. |
| Cleanup budget | Time reserved for cancelling, rolling back, and returning/discarding the connection. |

Never set HTTP timeouts shorter than query timeouts to the point where the client disconnects while SQL keeps running without cancellation. Reserve budget for rollback and cleanup as well. Pool or session timeouts set on a connection can persist across reuse; reset them properly.

Verify the connection pool has enough capacity for expected concurrency without opening so many connections that it overwhelms the database. Connections held while waiting on external services can exhaust the pool even when database CPU is low.

## 12. Reviewing Transactions in Java and ORMs

For JDBC, inspect `autoCommit`, connection ownership, commit/rollback, savepoints, and returning connections to the pool. For ORMs, inspect actual generated SQL and flush timing.

Key questions:

- Does the transaction start at the service layer or repository layer?
- Do method calls cross the proxy/transaction boundary properly?
- Are `REQUIRED`, `REQUIRES_NEW`, or nested/savepoint propagations used intentionally?
- Which exceptions trigger framework rollback? Are any exceptions caught and ignored?
- Does the ORM flush early before queries or at transaction end?
- Do ORM cascades delete or update extra entities?
- Does optimistic locking via a version column verify affected row counts?
- Can lazy loading accidentally issue queries while a transaction remains open?
- Do N+1 queries prolong transaction duration?

Having a transaction annotation on a service method does not prove all logic runs inside that transaction. Inspect call paths, proxies, propagation, and actual connections used.

## 13. Reviewing Indexes, Query Plans, and Lock Scope

Suitable indexes speed up row lookups and shorten lock hold times. Conversely, adding many indexes makes inserts/updates/deletes more expensive because extra structures must be maintained.

For each critical write statement, check:

- Does the predicate use a suitable index?
- Is there a large gap between estimated and actual rows?
- Does it scan more rows than it needs to update?
- Are range/gap/key-range locks taken under the chosen isolation level?
- Do child-side FKs have indexes supporting parent deletes/updates?
- Do triggers or cascades expand the actual row count touched?
- How much write overhead does a new index add for the read speedup?

Do not infer lock footprint solely from rows matched by `WHERE`. MySQL InnoDB, SQL Server, PostgreSQL, and Oracle have distinct locking mechanisms; execution plans, indexes, and isolation levels change the scope of touched resources.

## 14. Define Behavior on Errors and Cancellation

Reviews need an error-to-action table, not a generic `catch (Exception)`.

| Scenario | Outcome to determine | Suggested action |
|---|---|---|
| Deadlock | Which transaction/statement rolled back per DBMS? | Roll back/clean up and retry entire transaction if safe. |
| Serialization failure | Was the transaction rejected at commit? | Roll back and retry from scratch on a fresh snapshot. |
| Lock timeout/NOWAIT | Did the statement or transaction fail? | Inspect state, roll back as a business unit, or return busy. |
| Constraint violation | Which data violated? | Return business error or handle intentional duplicate. |
| Query cancellation | Did SQL stop, and is the transaction still open? | Cancel, roll back, and confirm a clean connection. |
| Connection loss during commit | Did the commit happen? | Reconcile by operation ID before retrying. |
| Rollback failure | Is the connection still trustworthy? | Discard physical connection and monitor DBMS cleanup. |

Post-error behavior differs by DBMS. For example, PostgreSQL normally marks a transaction aborted after a SQL error inside a transaction block; InnoDB usually rolls back the whole transaction on deadlock yet only the statement on lock timeout by default; SQL Server may require checking `XACT_STATE()`; Oracle often rolls back the failing statement and leaves the transaction open. Never apply one blanket assumption across all engines.

## 15. Check Observability Before Release

When transactions misbehave in production, operators must trace the involved request, session, transaction, SQL statement, and blocker. A good design exposes sufficient signals without leaking sensitive data.

Metrics to include:

- Logical transaction count by operation and outcome.
- Transaction attempt count and retry count by error category.
- Transaction duration histogram: p50, p95, p99.
- Commit latency and rollback latency.
- Pool acquisition latency, active/idle connections, and pool saturation.
- Lock wait duration, deadlock count, and serialization failure count.
- Open transaction count and max transaction age.
- Count of sessions `idle in transaction` or sleeping with open transactions.
- Outbox backlog, oldest event age, and redelivery count.
- CPU, storage/log I/O, replication lag, and worker backlog.

Logs should include operation ID, trace/request ID, transaction attempt, error class, and DB session ID where available. Avoid logging passwords, tokens, sensitive payloads, or unnecessary SQL literals.

Metrics must distinguish logical requests from attempts. One request taking three attempts before succeeding is one logical success and two retries; counting only exceptions misleads dashboards about final failure rates.

## 16. Testing Concurrency and Failures Before Production

Sequential testing is insufficient for transaction designs. Test plausible interleavings using multiple independent connections and controlled checkpoints.

Scenarios to cover:

### 16.1. Lost Update

Two transactions read the same value and update. Confirm the final state loses neither valid change.

### 16.2. Write Skew or Multi-Row Invariants

Two transactions read the same predicate and update two different rows. Confirm constraints, guard locks, or Serializable prevent invalid states.

### 16.3. Unique/FK Races

Two transactions insert the same unique key, or insert a child row concurrently with deleting the parent row. Confirm the database enforces constraints and the application handles errors cleanly.

### 16.4. Deadlocks and Lock Timeouts

Force controlled reversed lock ordering. Confirm error codes, transaction cleanup, retries, and final data.

### 16.5. Worker Crashes and Lease Expiry

A worker dies after claiming or after executing side effects but before marking completion. Confirm the job is reclaimed and idempotency prevents duplicate side effects.

### 16.6. Cancellation and Disconnection

Cancel queries, drop connections before commit, and drop responses during commit. Confirm transaction state, connection pool health, and operation ID reconciliation.

### 16.7. High Load and Long Transactions

Run representative workloads across multiple concurrency levels. Monitor p95/p99, lock waits, deadlocks, pool waits, transaction age, and backlogs.

For concurrency tests, use `CountDownLatch`, `CyclicBarrier`, or equivalent primitives to align transactions at exact checkpoints. Never rely on `Thread.sleep()` as proof that a SQL statement has acquired a lock or finished reading.

## 17. Check Migrations and Schema Compatibility

Transaction code may work on the current schema yet fail when a migration runs alongside live traffic. Reviews must check:

- Does the migration require heavy table or metadata locks?
- Are online/concurrent index builds supported on your DBMS and version?
- Does adding an FK or unique constraint scan old data or block writes for long?
- Can old and new application versions run concurrently during rollout?
- Are column/enum/default changes compatible with running code?
- Can deployment follow expand–migrate–contract?
- Is there a rollback or forward-fix plan if the migration fails partway?

For example, adding a new column can roll out in stages: add a compatible column, deploy code writing both shapes or reading with fallback, backfill in batches, validate data, and only then switch reads completely and drop the old column. Exact steps depend on the DBMS and table scale.

Never run long DDL without evaluating metadata/schema locks and impact on open transactions. A migration blocked behind an old transaction can queue every incoming request behind it.

## 18. Evaluate Load and Capacity

A logically correct design can still be unviable in production if transactions hold locks too long or retry excessively. Benchmarks must use production-like workloads, datasets, and representative hot-key distributions.

Measure at minimum:

| Metric | Purpose |
|---|---|
| Successful TPS | Logical transaction completion capacity. |
| p50/p95/p99 latency | Typical latency and slow tail behavior. |
| Logical success/final failure rate | Share of business requests completing cleanly. |
| Retry/deadlock/serialization rate | Contention cost and concurrency errors. |
| Lock wait | Resource contention level. |
| Pool wait | Application-layer connection queuing. |
| Transaction age | Long-lived snapshots/locks. |
| CPU, I/O, log flush | Database resource saturation. |
| Backlog/in-flight | Whether the system keeps up with arrival rate. |

Never choose an option solely for higher peak TPS. An option with high TPS whose p99, retry rate, or failure rate breaches SLOs is not production-ready. Identify sustainable capacity at a load level maintainable over a representative window while still meeting SLOs.

## 19. Synthesis Review Example: Order Creation and Inventory Reservation

Suppose `POST /orders` receives an `operation_id`, product list, and quantities. The design must enforce non-negative inventory and prevent duplicate orders when clients retry.

### 19.1. Business Questions

- Does one operation ID represent one order placement or one HTTP attempt?
- How must the same operation ID with a different payload be handled?
- Can one order list the same product ID multiple times? If so, are quantities merged before reserving?
- Is the order created only if all products reserve successfully, or are partial orders allowed?
- When payment fails, is the reservation released via a local transaction or a saga?

### 19.2. A Viable Database Transaction

SQL pseudocode:

```sql
BEGIN;

-- 1. Claim operation ID; unique constraint prevents duplicates.
INSERT INTO processed_operation (operation_id, status)
VALUES (:operation_id, 'PROCESSING');

-- 2. Reserve each product in deterministic product_id order.
UPDATE inventory
SET available_quantity = available_quantity - :quantity
WHERE product_id = :product_id
  AND available_quantity >= :quantity;

-- Application must verify exactly one row was updated per product.

-- 3. Create order and order lines.
INSERT INTO orders (...);
INSERT INTO order_line (...);

-- 4. Insert reservation and outbox event.
INSERT INTO reservation (...);
INSERT INTO outbox (...);

-- 5. Persist operation outcome so retries can look it up.
UPDATE processed_operation
SET status = 'COMPLETED', result_reference = :order_id
WHERE operation_id = :operation_id;

COMMIT;
```

This is an illustrative structure; handle duplicate operation IDs before re-running, merge duplicate product lines, roll back everything if any product lacks stock, and adapt syntax to your DBMS. With multiple products, updating in a consistent lock order reduces deadlocks.

### 19.3. Points Reviewers Must Verify

- The unique constraint on `operation_id` is actually enabled.
- Inventory updates include `available_quantity >= quantity`.
- Updated row counts are explicitly checked, not assumed to succeed.
- If one product fails, all earlier changes roll back.
- Order, order lines, reservation, and operation outcome commit together.
- Outbox event is written in the same transaction; a worker dispatches after commit.
- Consumers carry idempotency keys to tolerate duplicate messages.
- Products are reserved in a consistent order.
- Dropped responses during commit are reconciled by operation ID.
- Deadlock/serialization retries re-run the entire transaction with bounded attempts.
- Metrics exist for reservation conflicts, retries, latency, and backlogs.

### 19.4. Failure Matrix

| Failure timing | Desired outcome |
|---|---|
| Before starting transaction | No database changes. |
| After reserving first product, second product is out of stock | Roll back first reservation and all order changes. |
| After writing order but before outbox, SQL errors | Roll back order and reservation together. |
| Deadlock while updating inventory | Roll back attempt, bounded retry of full transaction. |
| Commit succeeds but response is lost | Resubmitting same operation ID returns committed outcome without creating a second order. |
| Worker sends outbox message then dies before marking sent | Message may be redelivered; consumer must be idempotent. |
| Payment service fails after order commits | Run saga/compensation per business state; do not pretend the old database transaction can roll back across services. |

## 20. Layer-by-Layer Review Questions

### Business Layer

- Are invariants clearly written and verifiable?
- Does each logical request carry a stable ID to prevent duplicates?
- Are partial states permitted?
- Do cross-service steps require sagas or compensation?

### Transaction Layer

- Are atomic boundaries right?
- Can any branch exit without committing or rolling back?
- Is any transaction open while waiting on external calls?
- Does the isolation level prevent the target anomalies?
- Are full-transaction retries implemented for appropriate concurrency errors?

### SQL/Schema Layer

- Are there read-then-write races?
- Which indexes and constraints are touched?
- Do FKs, cascades, triggers, or ORMs generate secondary operations?
- Is lock acquisition order consistent across all code paths?
- Do query plans scan too many rows or hold locks too long?

### Java/Framework Layer

- Is connection lifecycle properly managed?
- Does the framework roll back on the right exception types?
- Are propagation and proxy boundaries configured properly?
- Do ORM flushes/cascades emit unexpected SQL?
- Are broken connections evicted rather than returned to the pool?

### Operations Layer

- Are timeouts and cleanup budgets set at every layer?
- Are transaction age, lock waits, retries, and pool waits instrumented?
- Can operators trace from trace ID to DB session and operation ID?
- Are representative load benchmarks and SLOs documented?
- Are runbooks ready for deadlocks, stuck transactions, and unknown commit outcomes?

## 21. Required Documentation Before Release

An important transaction design should have concise documentation sufficient for engineering and operations teams:

1. Business invariants and verification queries/tests.
2. Diagram of transaction boundaries and primary SQL order.
3. Isolation levels, explicit locks, and rationale.
4. Inventory of indexes, constraints, triggers, cascades, and secondary operations.
5. Error mapping, retry policy, idempotency, and unknown-commit handling.
6. Timeouts, connection pool sizing, and transaction duration bounds.
7. Required metrics, logs, traces, and dashboards.
8. Executed concurrency/failure scenarios and correctness results.
9. Benchmarks, target load, SLOs, and sustainable capacity.
10. Migration/rollout/rollback plan and operational runbooks.

Documentation need not describe every line of code. It must help reviewers explain why the design keeps data correct, how it fails, and how operations detect and recover when incidents happen.

## 22. Pre-Production Decision Checklist

- [ ] Business invariants are clearly defined with verification queries/tests.
- [ ] Atomic units and transaction boundaries are documented.
- [ ] Every success/failure branch terminates the transaction explicitly.
- [ ] Isolation levels match target anomalies and actual DBMS semantics.
- [ ] Read-then-write, check-then-insert, and predicate races are addressed.
- [ ] Explicit locks use proper scope and consistent lock ordering.
- [ ] Indexes, unique/FK/check/exclusion constraints, triggers, cascades, and ORM side effects are accounted for.
- [ ] Deadlocks, serialization failures, timeouts, and cancellations are classified separately.
- [ ] Retries re-run the entire transaction with limits, backoff, and jitter.
- [ ] External side effects have appropriate idempotency, outbox, or sagas.
- [ ] Uncertain commit outcomes reconcile via operation ID.
- [ ] Transactions never hold connections/locks while waiting on external services.
- [ ] Pool, query, lock, request, and cleanup timeouts are coordinated.
- [ ] Dirty connections or failed rollbacks are evicted from the pool.
- [ ] Metrics/logs/traces exist to locate transactions, blockers, retries, and transaction age.
- [ ] Concurrency, deadlocks, crashes, cancellations, and connection drops have been tested.
- [ ] Representative workloads have been benchmarked and SLOs/capacity established.
- [ ] Migrations are traffic-compatible with rollback/forward-fix plans.
- [ ] Runbooks document how to investigate and recover from common transaction failures.

## 23. Practical Conclusion

A production-ready transaction design must clearly explain three things: what data must always remain valid, which concurrency mechanism protects it, and how the application reacts when the database rejects or fails to confirm an operation. Start from invariants, define atomic boundaries, choose appropriate isolation and locks, account for indexes/constraints/triggers, and then design retries, idempotency, and side-effect handling.

Finally, verify the design with controlled concurrent schedules and failure scenarios, measure under representative workloads, and equip operations with metrics and runbooks. When a reviewer can trace a single request from operation ID through transaction, SQL, locks, commit, and final state, the design is far easier to evaluate and far safer to run in production.
