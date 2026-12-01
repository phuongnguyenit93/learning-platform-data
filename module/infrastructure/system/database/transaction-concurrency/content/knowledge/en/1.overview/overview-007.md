# Learning Path: From Single Transactions to Concurrent Design and Verification

A database operation may work properly with a single user, yet fail when two requests arrive nearly simultaneously. For instance: one product remains in stock, two customers both read "1 left," and both successfully create an order. Not a single SQL statement necessarily throws an error, yet the system sold two units when only one existed.

This lesson builds a **learning and practice roadmap** to progress from understanding a single transaction to designing concurrency control rules, proving correctness, and testing interleaved execution schedules. Examples use **PostgreSQL** to provide a consistent set of behaviors; when applying to MySQL, SQL Server, or another DBMS, always verify how isolation levels, locking, and conflict handling are implemented.

## 1. The Destination: From "Works Once" to "Correct Under All Valid Schedules"

After completing this roadmap, learners should be able to accomplish five things:

1. **State business invariants** as verifiable conditions, such as non-negative stock, a seat never double-booked, or total funds conserved in an internal transfer.
2. **Distinguish a transaction from individual SQL statements**: know its start point, commit/rollback point, what must be atomic, and which side effects outside the database do not belong to the same transaction.
3. **Construct an interleaved schedule of at least two transactions**, recognizing why an implementation that works sequentially can still fail under concurrency.
4. **Choose appropriate protection mechanisms**: data constraints, conditional updates, locks, version control, isolation levels, and retry handling.
5. **Verify** via two-connection experiments, barrier-synchronized tests, failure observation, and load behavior monitoring.

Core definitions:

- **Transaction:** a unit of work ending with `COMMIT` or `ROLLBACK`. Within a single relational database, the transaction's changes are committed together or not at all.
- **Atomicity** does not automatically guarantee **isolation**. A transaction can commit completely yet combine with another transaction to produce a business-invalid outcome.
- **Execution schedule:** the observable ordering of operations across multiple transactions. Statements can interleave while each transaction preserves its own internal ordering.
- **Serializability:** the property where the outcome of committed transactions is equivalent to some serial execution order, under the isolation model guaranteed by the DBMS. This is a strong standard for reasoning about concurrency, though the system must still encode business invariants properly.

### Roadmap Overview

```mermaid
flowchart TD
    A["0. Single transaction: BEGIN / COMMIT / ROLLBACK"] --> B["1. Invariants and business boundaries"]
    B --> C["2. Two transactions and interleaved schedules"]
    C --> D["3. Anomalies and isolation levels"]
    D --> E["4. Choosing protection mechanisms"]
    E --> F["5. Retries, deadlocks, and external side effects"]
    F --> G["6. Controlled verification"]
    G --> H["7. Measurement and operations"]
    H --> I["Capstone: design + evidence"]
```

| Stage | Question to answer | Learning deliverable |
| --- | --- | --- |
| 0. Foundations | How does a single data-modifying request succeed or fail? | Single transaction with commit, rollback, and constraints |
| 1. Invariants | What exactly must never go wrong? | List of invariants and transaction boundaries |
| 2. Interleaving | If A and B run together, what does each statement see? | Two-session schedule table |
| 3. Isolation | Why can some data still change between two reads? | Analysis of anomalies, snapshots, locks, and isolation levels |
| 4. Design | Which mechanism protects each invariant? | SQL approach, assumptions, and success/failure conditions |
| 5. Recovery | How are conflicts, deadlocks, retries, or external service calls handled? | Retry/idempotency policy and flow diagram |
| 6. Verification | Can we reproduce the old bug schedule and confirm the fix? | Two-connection scenario suite and assertions |
| 7. Operations | Is it correct without bottlenecks or excessive lock waits? | Observable performance metrics and bounds |

Treat each stage's deliverable as input to the next stage. If you haven't written down the invariant yet, picking `SERIALIZABLE` or `SELECT FOR UPDATE` is usually just guesswork.

## 2. Stage 0 — Properly Understanding a Single Transaction

Consider transferring 30 currency units from account 1 to account 2. With initial balances of 100 and 50, expected outcomes are 70 and 80; total funds remain 150.

```sql
-- Run in a test database.
CREATE TABLE accounts (
    id bigint PRIMARY KEY,
    balance bigint NOT NULL CHECK (balance >= 0)
);

INSERT INTO accounts(id, balance)
VALUES (1, 100), (2, 50);

BEGIN;

UPDATE accounts
SET balance = balance - 30
WHERE id = 1 AND balance >= 30;

UPDATE accounts
SET balance = balance + 30
WHERE id = 2;

COMMIT;
```

The snippet above illustrates placing two changes inside the same transaction; it is **not yet a complete transfer implementation**. Application code must check that the debit updated exactly one row, the credit updated exactly one row, and both accounts are valid; if any condition fails, `ROLLBACK`. If only one statement succeeds yet `COMMIT` still runs, total funds can become wrong. For real money, you also need appropriate numeric types, limits, ledgers, request identifiers, and business rules.

Basic experiment:

```sql
BEGIN;
UPDATE accounts SET balance = balance + 100 WHERE id = 1;
ROLLBACK;

SELECT id, balance FROM accounts ORDER BY id;
-- The +100 test effect was not persisted.
```

Understand the four ACID concepts in their exact roles:

| Property | Practical meaning | Do not infer |
| --- | --- | --- |
| Atomicity | All changes in a transaction commit or roll back together | Does not stop other transactions from reading/modifying data per active isolation |
| Consistency | A valid transaction moves data from a valid state to a valid state; constraints help enforce it | DB does not automatically understand unmodeled business rules |
| Isolation | Defines how transactions interact and observe each other's changes | Not every isolation level equals serial execution |
| Durability | Committed data is preserved per DB durability guarantees | Does not mean an email, HTTP call, or message succeeded |

**Stage 0 gate:** explain in your own words why keeping both operations in the same transaction matters, what triggers a `ROLLBACK`, and why affected row counts must be checked before `COMMIT`.

## 3. Stage 1 — Write Invariants Before Writing Locks

Concurrency bugs are failures of **rules that must always hold**, not necessarily SQL syntax errors. Before selecting an isolation level, build a table:

| Context | Invariant | Where can it be enforced? |
| --- | --- | --- |
| Sales | `available >= 0` and each stock unit is allocated at most once | `CHECK`, conditional stock deduction update, order-creation transaction |
| Reservations | Each slot in a time window has at most one valid booking | `UNIQUE` for exact keys; exclusion constraint if time intervals can overlap |
| Money transfers | Do not spend past limits; every valid entry has a counterpart | UPDATE conditions, constraints, ledger, and transaction |
| Shift staffing | Always at least one person on call | Multi-row coordination via shared lock/serialization point or `SERIALIZABLE` |
| Payment APIs | One idempotency key produces only one business effect | Unique key constraint, storing status and outcome in the same transaction |

Write four questions alongside every invariant:

1. **Scope:** does the rule cover one row, a group of rows, one table, or multiple systems?
2. **Decision point:** when is it decided—on condition read, on update, or on commit?
3. **Contention target:** same row, different rows, a value range, or the same request ID?
4. **Outcome when condition cannot be satisfied:** reject request, retry, queue, or return business error?

For example, "non-negative stock" and "do not accept two orders for the same last unit" are related yet distinct. Two commands both setting `available = 0` can uphold `CHECK (available >= 0)` while mistakenly approving two orders. Thus, you must guard the **allocation decision itself** inside the same transaction, not merely inspect the final stock number.

**Stage 1 gate:** express invariants with concrete data, describe a violating state, and identify which business step introduces that risk.

## 4. Stage 2 — Think in Two Connections and Execution Schedules

Running A to completion on one connection before running B only tests the serial schedule `A → B`. In a real system, steps can interleave:

```mermaid
sequenceDiagram
    participant A as Transaction A
    participant DB as PostgreSQL
    participant B as Transaction B
    A->>DB: SELECT available (= 1)
    B->>DB: SELECT available (= 1)
    A->>DB: UPDATE available = 0
    A->>DB: COMMIT
    B->>DB: UPDATE available = 0
    B->>DB: COMMIT
    Note over A,B: Both application flows may believe the order succeeded
```

Reproduce this scenario using **two terminals / two connections** in a practice database:

```sql
CREATE TABLE inventory (
    sku text PRIMARY KEY,
    available integer NOT NULL CHECK (available >= 0)
);

INSERT INTO inventory(sku, available) VALUES ('BOOK', 1);
```

| Step | Session A | Session B | Observation |
| --- | --- | --- | --- |
| 1 | `BEGIN;` | | A begins |
| 2 | `SELECT available FROM inventory WHERE sku = 'BOOK';` → 1 | | A saves 1 in app memory |
| 3 | | `BEGIN; SELECT available FROM inventory WHERE sku = 'BOOK';` → 1 | B also saves 1 |
| 4 | `UPDATE inventory SET available = 0 WHERE sku = 'BOOK';` | | A writes stock |
| 5 | `COMMIT;` | | A confirms first order |
| 6 | | `UPDATE inventory SET available = 0 WHERE sku = 'BOOK'; COMMIT;` | B also confirms second order |
| 7 | `SELECT available FROM inventory WHERE sku = 'BOOK';` → 0 | | Data shows 0 yet two orders were accepted |

This is a **stale read–modify–write** bug, a form of *application-logic lost update*. Under PostgreSQL `READ COMMITTED`, the second update can write a value computed in the application from an old snapshot. If two `UPDATE` statements contend concurrently, the second may wait on the row lock; waiting on a lock **does not fix stale calculations already done in application memory**.

The goal is not memorizing this exact order, but learning how to construct *interleavings*: pause two flows right at the read step, let both observe the same state, then let them write and commit one after another. Changing the schedule can change the output even with identical application code.

**Stage 2 gate:** draw a timeline for two transactions and pinpoint the exact moment each transaction relies on an assumption that is no longer true.

## 5. Stage 3 — Recognizing Anomalies and Isolation Levels

### 5.1 Names You Must Understand via Schedules

| Anomaly | Brief schedule | Consequence |
| --- | --- | --- |
| Dirty read | A modifies a value without committing; B reads it; A rolls back | B acted on data that was never committed |
| Non-repeatable read | A reads row X; B updates X and commits; A re-reads X and sees a different value | Two reads of the same row in one transaction return different results |
| Phantom read | A queries rows matching a predicate; B inserts/deletes matching rows and commits; A re-queries and sees a different set | Result set of a predicate query shifts |
| Lost update | A and B both read X and write from stale values; one side's change is overwritten | Final state fails to reflect both update intents |
| Write skew | A and B read the same multi-row invariant, then update **two different rows**; both commit | Cross-row invariant breaks despite writing different rows |
| Deadlock | A holds a lock needed by B, while B holds a lock needed by A | At least one transaction must abort to break the wait cycle |

Deadlock is a progress issue caused by locking; the others primarily concern data visibility and correctness guarantees. Two concurrent transactions do not always fail: the key property is **whether a failure-inducing schedule exists**.

### 5.2 Isolation Levels in PostgreSQL

| Isolation level | Helpful mental model for learners | What to watch out for |
| --- | --- | --- |
| `READ COMMITTED` (default) | Each statement sees a snapshot of committed changes as of statement start | Separate SELECTs can see different results; read-then-write logic can break |
| `REPEATABLE READ` | Queries within the transaction share one snapshot in PostgreSQL's model | Prevents non-repeatable reads/phantoms as PostgreSQL implements it, yet **write skew can still occur** |
| `SERIALIZABLE` | DB tracks dependencies so committed transactions match a serial order | May abort a transaction with SQLSTATE `40001`; application must retry the whole transaction |

In PostgreSQL, requesting `READ UNCOMMITTED` behaves like `READ COMMITTED`; classic dirty reads cannot be reproduced using that lower level. PostgreSQL's `REPEATABLE READ` also behaves differently from some minimal SQL standard interpretations. **Do not copy this table verbatim to another DBMS**: test on the actual target engine.

### 5.3 MVCC: Why "Held Locks" Still Allow Reads

**MVCC** (*multi-version concurrency control*) lets sessions read row versions matching their snapshot instead of always forcing readers to wait for writers. Consequences:

- A plain `SELECT` does not imply rows are locked to protect a subsequent business decision.
- Under `READ COMMITTED`, the next `SELECT` may receive a newer snapshot.
- Under `REPEATABLE READ`, a stable snapshot maintains a consistent view, yet two transactions can still update different rows and cause *write skew*.
- `SELECT ... FOR UPDATE` locks selected rows; it requires a transaction spanning the check and subsequent update, and conditions must be verified once locks are held.

Try with two sessions:

```sql
-- Session A
BEGIN ISOLATION LEVEL READ COMMITTED;
SELECT balance FROM accounts WHERE id = 1; -- note the result

-- Session B, executed between A's two SELECTs
BEGIN;
UPDATE accounts SET balance = balance + 10 WHERE id = 1;
COMMIT;

-- Return to session A
SELECT balance FROM accounts WHERE id = 1; -- may increase by 10
COMMIT;
```

Reset the data and repeat with session A set to `BEGIN ISOLATION LEVEL REPEATABLE READ;`. A's second read will still use A's snapshot (assuming A established its snapshot before B committed). This experiment tests **data visibility**, not how an update protects an invariant.

### 5.4 Write Skew: A Mandatory Lesson Before Choosing REPEATABLE READ

Suppose at least one doctor must always remain on call. Doctors A and B are both on call, and each wants to go off call if someone else remains.

```sql
CREATE TABLE on_call (
    doctor_id text PRIMARY KEY,
    is_on_call boolean NOT NULL
);

INSERT INTO on_call VALUES ('A', true), ('B', true);
```

Try two sessions under `REPEATABLE READ`:

| Step | Session A | Session B |
| --- | --- | --- |
| 1 | `BEGIN ISOLATION LEVEL REPEATABLE READ;` | `BEGIN ISOLATION LEVEL REPEATABLE READ;` |
| 2 | `SELECT count(*) FROM on_call WHERE is_on_call;` → 2 | |
| 3 | | `SELECT count(*) FROM on_call WHERE is_on_call;` → 2 |
| 4 | `UPDATE on_call SET is_on_call = false WHERE doctor_id = 'A';` | |
| 5 | | `UPDATE on_call SET is_on_call = false WHERE doctor_id = 'B';` |
| 6 | `COMMIT;` | `COMMIT;` |

Because the two transactions update **two different rows**, both can commit, leaving 0 doctors on call. A stable snapshot does not enforce cross-row invariants.

Reset `is_on_call = true` for both and retry using `BEGIN ISOLATION LEVEL SERIALIZABLE;`. With two genuinely overlapping transactions like above, PostgreSQL may abort one due to serialization conflict (`40001`). The application must handle retries; the retried transaction will re-read the new state and disallow the last doctor from leaving.

Another approach is having transactions lock a shared representative row/"guard row" before checking the rule, in consistent order, and re-evaluating locked state. Which option to pick depends on conflict frequency, row count, and business constraints.

**Stage 3 gate:** distinguish *seeing a consistent snapshot* from *protecting an invariant*, and explain why `REPEATABLE READ` is insufficient for the on-call doctor scenario.

## 6. Stage 4 — Designing Protection Mechanisms by Invariant Scope

No single locking command is optimal for every problem. Choose the simplest mechanism you can explain and verify.

### 6.1 DB Constraints: First Line of Defense

When an invariant can be expressed using `PRIMARY KEY`, `UNIQUE`, `CHECK`, `FOREIGN KEY`, or an appropriate constraint mechanism, let the DB enforce it.

```sql
CREATE TABLE seat_reservations (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    flight_id bigint NOT NULL,
    seat_no text NOT NULL,
    UNIQUE (flight_id, seat_no)
);
```

Two requests booking the same seat cannot both commit rows with identical `(flight_id, seat_no)`. The application should translate unique-key violations into a "seat already taken" business response rather than retrying indefinitely. For overlapping time intervals, `UNIQUE (resource_id, start_time)` does not prevent overlaps; PostgreSQL can use an *exclusion constraint* over ranges or a different locking strategy.

Constraints excel because they enforce rules directly where data lives across all write paths. However, invariants like "at least one person on call" cannot be expressed via a single-row `CHECK`.

### 6.2 Conditional Atomic Update: One Resource, One Row

Fix the inventory example with one SQL statement combining **check + update**:

```sql
BEGIN;

UPDATE inventory
SET available = available - 1
WHERE sku = 'BOOK' AND available > 0
RETURNING available;

-- If exactly one row is returned: create the related order in the same transaction,
-- validate remaining steps, then COMMIT.
-- If zero rows: do not allocate stock, ROLLBACK.

COMMIT; -- Execute only on the success branch.
```

Under `READ COMMITTED`, PostgreSQL resolves same-row update contention via locking and re-evaluates the predicate after waiting. Starting from stock 1, only one request can decrement to 0; the other receives **0 updated rows** and must report out-of-stock.

Avoid reading the count, computing `newAvailable = oldAvailable - 1` in the app, and running `UPDATE SET available = newAvailable` without stale-value detection. Do not cite **lock waiting** as proof of safety if the decision still relies on stale data.

### 6.3 Pessimistic Locking

Use when you must read state, execute multiple dependent steps, and serialize competing requests touching the same resource.

```sql
BEGIN;

SELECT id, balance
FROM accounts
WHERE id IN (1, 2)
ORDER BY id
FOR UPDATE;

-- Application confirms both accounts exist and balance is sufficient.
-- Then writes both updates in the same transaction.

UPDATE accounts SET balance = balance - 30 WHERE id = 1;
UPDATE accounts SET balance = balance + 30 WHERE id = 2;

COMMIT;
```

In production code, apply updates only when all checks pass; otherwise `ROLLBACK`. Consistent lock acquisition order reduces deadlock risk among protocol-compliant transactions. Locks are held until the transaction ends, so avoid HTTP calls, sleeps, or slow operations in between.

Note: locking **existing** rows does not automatically lock rows that may appear later. For invariants like "no record exists in interval X," you may need unique/exclusion constraints, a representative guard row to lock, or `SERIALIZABLE`.

### 6.4 Optimistic Concurrency Control

Use a version column when conflicts are rare and you must avoid holding locks while a user edits a form.

```sql
CREATE TABLE documents (
    id bigint PRIMARY KEY,
    body text NOT NULL,
    version bigint NOT NULL DEFAULT 0
);

-- User read id=7, version=4.
UPDATE documents
SET body = 'Updated content',
    version = version + 1
WHERE id = 7 AND version = 4
RETURNING version;
```

If `RETURNING` yields no rows, another change landed first (or the record does not exist); re-read and let business logic decide whether to merge, retry, or report a conflict. **Never overwrite automatically** with a newer version when doing so could lose user intent. This is *compare-and-swap* at the DB, unlike checking version in application code and then updating unconditionally.

### 6.5 Serializable: Simplify Reasoning, Accept Conflict Retries

`SERIALIZABLE` fits when invariants depend on multiple rows or query predicates difficult to lock thoroughly. In PostgreSQL, SSI (*Serializable Snapshot Isolation*) detects dependency cycles that cannot commit together in a valid serial order.

```sql
BEGIN ISOLATION LEVEL SERIALIZABLE;

-- Read required rows/business rules.
-- Apply changes if conditions hold.

COMMIT;
-- COMMIT may fail with SQLSTATE 40001.
```

The application must **retry the entire transaction from the beginning**, including reads and decisions, up to a bounded limit. Retrying only `COMMIT` or re-running one `UPDATE` derived from the old transaction is flawed. Serializable does not replace constraints and business validation; a single buggy transaction can still commit.

### 6.6 Mechanism Selection Table

| Scenario | Reasonable starting point | Trap to avoid |
| --- | --- | --- |
| One record per seat/identifier | `UNIQUE` or equivalent constraint | Checking "not exists" via SELECT then INSERT without constraint |
| Decrementing a non-negative counter | `UPDATE ... SET n = n - 1 WHERE n > 0` | Reading then writing an absolute number from the app |
| Editing a versioned document | `UPDATE ... WHERE version = old_version` | Blindly overwriting when version changed |
| Transferring value across a few rows | Transaction, lock rows in fixed order, check all conditions | Holding locks during external API calls, ignoring updated row count |
| Invariant spanning many rows or predicate queries | Constraint/guard lock if expressible; consider `SERIALIZABLE` | Believing a stable snapshot equals serializability |
| Multiple workers pulling jobs from a DB queue | `FOR UPDATE SKIP LOCKED` for intentional queue consumption | Using `SKIP LOCKED` to check invariants that must inspect every row |

**Stage 4 gate:** for each invariant, describe the chosen mechanism, which transactions contend, what signal the losing transaction receives, and how the application responds.

## 7. Stage 5 — Deadlocks, Retries, Idempotency, and External Side Effects

### 7.1 Deadlock Is an Operational Error Requiring a Handling Path

If A locks account 1 and waits for account 2 while B locks account 2 and waits for account 1, a cycle forms. PostgreSQL detects the deadlock and aborts one transaction with SQLSTATE `40P01`.

To reduce frequency:

1. Acquire locks on the same set of resources in **a consistent order**, such as ascending `account_id`.
2. Keep transactions short; avoid waiting on network or users while holding locks.
3. Set appropriate timeouts and monitor lock wait times for the environment.
4. Retry the **entire transaction** for recoverable errors, with bounds and backoff.

Pseudocode pattern:

```text
function runWithRetry(request):
    for attempt in 1..MAX_ATTEMPTS:
        try:
            return executeWholeTransaction(request)
        catch dbError:
            if sqlState(dbError) not in {"40001", "40P01"}:
                throw dbError
            if attempt == MAX_ATTEMPTS:
                throw dbError
            delay(exponentialBackoffWithJitter(attempt))
```

Separate retryable contention errors from business errors. For instance, `23505` (unique violation) when two people book the same seat usually means "seat already taken," leaving no reason to retry endlessly. If the app uses optimistic versioning, version conflicts also need their own policy.

### 7.2 Retries Can Turn One Request into Multiple Executions

Suppose a client sends an order creation request, the server commits, and the connection drops before returning the response. Retrying without a deduplication identifier can create two orders.

An **idempotency key** represents a single *business intent*, stored alongside request status/outcome under a unique constraint. A typical flow:

1. Client sends a stable key for the same intent; a new intent uses a new key.
2. Server records/claims the key in the DB with a unique constraint; checks payload matches the recorded intent.
3. Updates business data and stores reference outcome in the same transaction.
4. On duplicate request arrival, returns the stored outcome or in-progress status per policy without repeating the effect.
5. Defines key lifecycle and how in-flight/incomplete requests are handled.

Idempotency keys differ from transaction isolation: one protects against repeated requests over the network, while the other protects concurrent transactions inside the DB. Serious payment systems usually require **both**.

### 7.3 Never Assume External Side Effects "Roll Back with the Transaction"

```text
BEGIN DB transaction
  UPDATE orders SET status = 'PAID'
  sendEmail()           <-- email cannot roll back with DB
ROLLBACK DB transaction
```

If the email is sent yet the DB rolls back, the system enters contradictory states. If the email is sent after commit and the process crashes, the email may be lost.

For critical notifications/events, **transactional outbox** is a common choice:

```text
Inside one DB transaction:
  1. Update order
  2. INSERT outbound event into outbox table
  3. COMMIT

Independent worker:
  4. Read outbox and publish event
  5. Mark processed
  6. Consumer uses idempotency to tolerate duplicate delivery
```

This pattern bridges DB state and event publishing intent; it does not turn two systems into one global atomic transaction. A worker may publish an event more than once if it crashes after sending but before marking processed, so consumers must handle duplicates.

**Stage 5 gate:** explain the difference between retries for resolving DB conflicts, idempotency for preventing duplicate requests, and outbox for not losing post-commit side effects.

## 8. Stage 6 — Verification via Deterministic Schedules and Invariants

A test passing 100 times without error does not prove safety: the scheduler may simply never have hit the dangerous interleaving. Verification should have two layers:

- **Deterministic schedule experiments:** deliberately drive two transactions to specific meeting points.
- **Load/stress testing:** exercise many schedules and measure conflicts, latency, and recovery. This adds coverage but does not replace controlled experiments.

### 8.1 Two-Session Experiment Template

For each bug class:

1. **Prepare data** into a reproducible initial state.
2. **Run the unprotected version** in two transactions over two separate connections, holding transactions open at exact points.
3. **Record the actual schedule**: queries, SELECT outputs, updated rows, commit/rollback timing, and SQLSTATEs.
4. **Assert invariants after both transactions**; do not just assert both APIs returned 200.
5. **Apply the chosen protection**, replay the exact schedule, and verify one transaction is rejected, retried, or both succeed while preserving the invariant.

You can use terminals to pause manually between SQL statements. In automated tests, use *barriers/latches* in test code to force two workers to reach the read step together before allowing writes to proceed. Avoid relying purely on `sleep(100ms)` since there is no guarantee the desired schedule will occur.

Pseudocode test example for inventory:

```text
resetDatabase(stock = 1)

A = startWorker()
B = startWorker()

# For buggy version: both A and B SELECT stock=1
awaitBarrier("both-have-read-stock")
releaseBarrier("both-may-update")
awaitAll(A, B)

assert stock("BOOK") == 0
assert successfulOrdersFor("BOOK") <= 1   # Buggy version may violate this

# For conditional UPDATE version:
resetDatabase(stock = 1)
runConcurrentPurchaseRequests(2)

assert stock("BOOK") == 0
assert successfulOrdersFor("BOOK") == 1
assert rejectedOutOfStockRequests() == 1
```

Experiments must give **each worker its own connection**. Accidentally sharing one connection and one transaction prevents creating real concurrency.

### 8.2 Minimum Verification Matrix

| Scenario | Initial condition and schedule to force | Invariant/result to verify |
| --- | --- | --- |
| Two buyers for last item | `available=1`, both contend to decrement stock | Exactly one order fulfilled, stock = 0, non-negative |
| Two transfers from same source | Balance suffices for only one, interleaved statements | No overdraft; total funds conserved across successful internal transfers |
| Two people book same seat | Two INSERTs for same `(flight_id, seat_no)` | At most one valid booking; the other receives clear business error |
| Two doctors leave shift | Both read "2 doctors on call" | After commits, at least 1 doctor remains on call |
| Two transactions lock in reverse order | A: lock X then Y, B: lock Y then X | No indefinite hang; deadlock detected and losing transaction handled |
| Retry after `40001` | Force conflict under `SERIALIZABLE` | Retry re-reads, re-decides; no repeated side effects |
| Client sends same request twice | Same idempotency key, possibly concurrently | Single business effect; consistent duplicate response |
| Process crashes after commit | Commit data + outbox then kill worker | Event not lost; redelivery does not duplicate consumer effect |

A good assertion checks **final state, count of successful effects, and expected failures**. For instance, checking only "non-negative stock" misses the bug where two orders are accepted while final stock equals 0.

### 8.3 Evidence to Retain

For each experiment, record:

- DB version and isolation level; relevant schema/constraints.
- Initial state and invariants.
- Two-session timeline (synchronization points, statements, row counts, outcomes).
- Which transaction committed, rolled back, or hit `40001`/`40P01`.
- Final state and assertion results.
- Chosen protection mechanism, test limitations, and uncovered schedules.

To raise confidence, add *property-based testing* generating varied operation orderings, transaction history checks, and small-state modeling (e.g., two accounts/resources). A finite test suite proves **tested scenarios passed**, not automatically that the system is correct for every possible schedule.

**Stage 6 gate:** have at least one experiment reproducing the old bug, one fix upholding the invariant, and reproducible observations runnable by others.

## 9. Stage 7 — Operational Observability and Performance Balance

Data safety is mandatory, yet overly broad locking can slow the system down or cause independent requests to wait on each other. Only after correctness is established should you measure cost.

Metrics to record under realistic workloads:

- **Throughput and latency:** requests/second, p50/p95/p99, especially when multiple users contend on the same resource.
- **Lock wait times and waiting connection counts:** which transactions hold locks longest, and whether any transactions sit idle in transaction.
- **Retryable error counts:** `40001`, `40P01`, retry success rate, average attempts, and retry-exhaustion rate.
- **Transaction duration and critical section length:** longer transactions widen the contention window.
- **Legitimate business errors:** out of stock, seat taken, version conflict; separate them from system errors.
- **Outbox/queue overhead:** event publishing lag, duplicate deliveries, and backlog depth.

On PostgreSQL, investigation can start with `pg_stat_activity`, `pg_locks`, `pg_stat_database` counters, and lock-wait/deadlock logging. Logging and timeout settings should fit the environment and load profile.

A worthwhile comparison: run the same benchmark with atomic updates, `SELECT ... FOR UPDATE`, optimistic versioning, and `SERIALIZABLE`. Measure under both low and high contention, because a mechanism efficient under low conflict can suffer heavy retries under dense contention. **Never trade away invariants for attractive throughput numbers.**

## 10. Suggested Study Schedule: Eight Sessions with Deliverables

Each session is about 60–120 minutes; adjust duration based on background. Start each session with a hypothesis ("what could go wrong?"), run experiments, then write down observed evidence.

| Session | Activity | Self-assessment deliverable |
| --- | --- | --- |
| 1 | Create test schema; run commits and rollbacks with money transfers | Distinguish SQL statement success from valid transaction; inspect row counts |
| 2 | Pick 3 domains: inventory, seats, shifts; write invariants | Invariant table, data scope, and failure conditions |
| 3 | Set up two connections, reproduce stale read-then-write bug | Two-session timeline with step-by-step outputs |
| 4 | Test `READ COMMITTED` and `REPEATABLE READ`; reproduce write skew | Explain snapshots and why isolation level alone falls short |
| 5 | Fix stock via atomic UPDATE; fix booking via UNIQUE; test optimistic version | Final state and losing-request outcomes |
| 6 | Test ordered locking, deadlocks, `SERIALIZABLE`, and retries | Bounded full-transaction retry flow |
| 7 | Test duplicate requests and outbox flow; build barrier-based tests | Tests reproducing bug before and verifying after fix |
| 8 | Measure contention, latency, lock waits; complete capstone | Design document and verification log |

**Session advancement rule:** if you cannot reproduce the bug with two sessions yet, do not jump straight to changing isolation or adding locks. If you haven't stated the invariant yet, you cannot tell whether a fix is truly right.

## 11. Capstone — Designing a Resource-Limited Reservation System

**Prompt:** build an API to reserve a seat in an event, handling two customers booking the same seat concurrently; clients may retry on network loss; after successful reservation, emit a `SeatReserved` event. Define hold expiration policy and conditions under which a seat becomes bookable again.

### Functional Requirements

- A seat has at most one **active** hold/booking at a time.
- Two concurrent requests for the same seat never both receive success confirmation.
- Retrying the same intent with the same idempotency key does not create a second booking.
- Events reflect only committed state, and downstream event consumers tolerate duplicate delivery.
- Requests for **different seats** are not unnecessarily serialized broadly.

### Design Decisions You Must Explain

1. **State model:** `AVAILABLE → HELD → CONFIRMED`; to which valid states do expiration/cancellation transition? When does a hold truly expire?
2. **Invariant:** which unique key expresses "one seat has one valid owner"? If booking history is kept, how do historical records differ from current seat ownership records?
3. **Transaction boundary:** do seat status checks, hold assignment, idempotency key persistence, and outbox writes reside in the same transaction?
4. **Contention mechanism:** unique constraint, atomic compare-and-set, row lock, or combination? What signal is returned on loss?
5. **Recovery paths:** client retries, DB `40001`/`40P01`, duplicate-key requests, event publisher worker crashes.
6. **Evidence:** reproduce seat contention, request retries, and post-commit crashes while preserving invariants.
7. **Performance:** demonstrate independent seats process concurrently at an acceptable level.

A complete submission can include `schema.sql`, transaction handling code, state descriptions, 5–8 key test schedules, and a short report covering: assumptions, invariants, mechanism choices, observed results, and remaining limitations.

### Self-Assessment Rubric Before Finishing

| Level | Indicators |
| --- | --- |
| **Not yet passing** | Names isolation levels/locks without being able to construct a concrete failure schedule |
| **Basic** | Reproduces a two-session bug and fixes single-row contention |
| **Proficient** | Chooses right constraints/locks/versions/serializable for varied invariants; handles conflicts cleanly |
| **Solid** | Verifies controlled schedules, full-transaction retries, request deduplication, and explains external side-effect boundaries |
| **Production-ready** | Presents both correctness evidence and contention cost observations, clearly stating assumptions and operations |

## 12. Misconceptions to Self-Check

**"With `BEGIN/COMMIT`, overselling is impossible."** False. Atomicity only keeps changes inside a transaction together. If two transactions both rely on stale conditions and the DB fails to enforce the invariant, both can still commit.

**"`CHECK (stock >= 0)` is enough."** Insufficient when each flow confirms a sale successfully while both write a final value of 0. You must constrain the allocation/order decision itself.

**"`REPEATABLE READ` equals serializable."** False in PostgreSQL: write skew across different rows still happens.

**"`SELECT` read the row, so it's held for me."** SELECT normally uses an MVCC snapshot; locking requires an explicit mechanism. Locking a set of rows must also account for newly inserted rows.

**"Switching the whole system to `SERIALIZABLE` fixes everything."** You still must handle `40001`, manage retries, and validate business logic. External side effects still do not roll back with the transaction.

**"Unlimited retries are fine."** Unbounded retries can overload systems under high traffic or permanent failures. Use bounds, backoff, error classification, and idempotency.

**"Passing many parallel test loops means no race conditions exist."** A dangerous schedule might simply not have occurred. Run at least one schedule-controlled experiment, then supplement with stress tests.

---

**Guiding principle throughout the roadmap:** start with the invariant, find an interleaving schedule that breaks it, select an enforcement mechanism at the decision point, and replay that exact schedule to gather evidence. Once you can complete this full cycle for one row, multiple rows, and a request crossing the network, you have the foundation to design and verify concurrent transactions in production systems.
