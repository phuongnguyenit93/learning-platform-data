# Consistency Under Concurrent Access

In the `CODE_QUALITY_FUNDAMENTALS` module, we study the properties that determine whether source code is **reliable, understandable, and easy to change**. In the **Data and State** chapter, consistency under concurrent access is the ability to keep related data reflecting **a valid state** even when multiple requests, threads, or services can read and update it simultaneously.

Code that behaves properly with a single request is not guaranteed to behave properly when multiple requests arrive together. For instance, two requests both reserve 70 points from a wallet containing only 100 points: if both read the balance before either writes back, both can receive success responses. Even if the final balance is non-negative, the system may still have committed more points than actually available.

To evaluate a design, you must define **data invariants**, **when a change takes effect**, **who may update state**, and **what level of consistency consumers actually need**. Locks, atomic variables, and transactions are tools for enforcing those decisions; on their own, they cannot define business rules.

After this lesson, learners can:

- Distinguish private state, shared state, consistent snapshots, and data that tolerates staleness.
- Recognize lost updates, check-then-act races, inconsistent multi-field reads, and write skew.
- Design atomic operations across multiple fields within a single JVM in Java.
- Determine when conditional updates, versioning, transactions, and database isolation levels are required.
- Build concurrency tests grounded in invariants and observable outcomes.
- Evaluate trade-offs among consistency, latency, availability, and complexity.

## 1. Consistency of What?

**State** is the set of data describing the current situation of a system: balances, reserved points, order statuses, profile versions, or event processing progress. **Shared mutable state** arises when two or more tasks can access the same data and at least one task writes to it.

We cannot evaluate consistency without knowing **what conditions must hold**. For example, a reward wallet has two fields:

- `available`: points not yet committed to any transaction.
- `reserved`: points held for incomplete requests.

If the wallet is initialized with 100 points and this example only supports **reserving** or **releasing reservations** (no spending or top-ups yet), the invariants may be:

\[
available \geq 0,\quad reserved \geq 0,\quad available + reserved = 100
\]

Reserving 70 points must produce the state transition **(100, 0) → (30, 70)**. Releasing 20 points must produce **(30, 70) → (50, 50)**. In both cases, updating both fields and returning success is **a single business decision**.

Once spending, point refunds, or top-ups are added, the sum-equals-100 invariant no longer holds verbatim: it must be redefined using quantities such as total topped up, spent, and refunded. What matters is **writing invariants matching real operations**, rather than copying one example's invariant onto every system.

### Per-Field Validity Is Not Enough for Whole-State Validity

Suppose Task A reserves 70 points by writing `available = 30` first, and only later writes `reserved = 70`. Task B reads both fields in between and sees **(30, 0)**. Both numbers are non-negative, yet their sum is 30, violating the system's invariant.

Conversely, if A writes `reserved = 70` first, Task B can observe **(100, 70)**, summing to 170. Thus consistency is usually a property of **a group of data and its state transitions**, not merely individual variables.

Distinguish two requirements:

1. **Write consistency:** writers uphold invariants before and after committed operations; intermediate steps are never exposed as completed states.
2. **Read consistency:** readers obtain a combination of fields belonging to the same point in time or the same published version under the contract.

Locking only write paths while allowing unsynchronized per-field reads can still return an inconsistent combination.

## 2. Bugs That Emerge When Operations Interleave

### 2.1. Check-Then-Act and Lost Updates

An error-prone approach splits "check sufficient points" and "deduct points" into independent steps:

```java
final class UnsafeWallet {
    long available = 100;
    long reserved = 0;

    boolean reserve(long points) {
        if (points <= 0 || available < points) {
            return false;
        }
        available -= points;
        reserved += points;
        return true;
    }
}
```

Two threads calling `reserve(70)` concurrently can both read `available == 100` and therefore both return `true`. Depending on interleaving, the read–compute–write operations can overwrite each other's updates, produce negative values, or leave a final state inconsistent with the number of confirmed requests. This is a **race condition**, because the outcome depends on how steps interleave across threads.

An execution schedule illustrating a **lost update**:

| Step | Request A | Request B | Final stored value |
| --- | --- | --- | --- |
| 1 | Reads `available = 100` | | 100 |
| 2 | | Reads `available = 100` | 100 |
| 3 | Computes new value 30 | | 100 |
| 4 | | Computes new value 30 | 100 |
| 5 | Writes 30 | | 30 |
| 6 | | Writes 30 | 30 |

The system subtracted 70 points only once in the final stored value, yet may have reported **two successful reservations**. Looking solely at the final balance of 30 hides the fact that two business promises were issued.

### 2.2. Reading Field Combinations Across Versions

Reading `available` and then `reserved` in two separate operations can fetch figures from two different points in time. This can happen even when **each individual field** is read/written atomically. Cross-field business conditions require a **consistent snapshot** or a read boundary providing equivalent guarantees.

For example, even a UI displaying only "Total current points" should receive a single result object containing `available`, `reserved`, and `version` from one protected read, rather than assembling fields from separate calls.

### 2.3. Write Skew and Cross-Record Divergence

Another bug does not necessarily overwrite the same field: two transactions both read a condition spanning **multiple records**, and then each transaction updates a different record. For example, the rule "every shift must have at least one staff member on duty" can break when two staff members request leave at once: each transaction sees the other still on duty and updates its own row to off-duty.

Under certain transaction isolation levels or snapshot mechanisms, both updates to two different rows can commit, leaving nobody on the shift. This is **write skew**. It shows that **having no lost updates on a single row** is not enough to protect invariants spanning multiple rows.

### 2.4. Data Lag and Eventual State

In systems with caches, *read replicas*, or search indexes, read data may **lag behind the primary source**. That is not necessarily a bug if the contract permits it: for example, article view counts may lag by a few seconds. However, never use lagging reads as the sole basis for approving financial limits or allocating scarce resources.

| Phenomenon | Symptom | Affected invariant or contract |
| --- | --- | --- |
| Check-then-act | Both requests accepted against the same stale condition | Confirmed requests exceed available resources |
| Lost update | Later write overwrites earlier update | Number of mutations mismatches final stored data |
| Inconsistent read | Fields read from different versions | Field combination is not a valid state |
| Write skew | Multiple transactions update different rows based on the same condition | Multi-row invariant breaks |
| Stale data read | Replica/cache has not yet received the latest write | Reader acts on outdated info |
| Request retry | Timeout causes a command to be sent again | Side effect may run twice |

## 3. Three Technical Questions to Keep Separate

**Atomicity:** are the steps participating in a decision executed as a single non-interleaved unit per contract? For example, checking points and moving points from `available` to `reserved` must be one atomic operation at the wallet boundary.

**Visibility:** when Task A updates data, is Task B guaranteed to observe appropriate results? In Java, *happens-before* relationships through locks or proper synchronization establish visibility and ordering guarantees.

**Ordering:** what may be observed before or after what? With two related fields, guaranteeing each read returns a fresh value does not automatically guarantee both values came from the same state.

These concepts are related yet distinct:

- Declaring a variable `volatile` gives visibility and ordering guarantees, yet **does not** make `if (available >= points) available -= points` atomic.
- `AtomicLong` provides atomic operations on **a single value** and may fit an independent counter. If invariants span `available` and `reserved`, using two separate `AtomicLong`s does not create an atomic transaction across both.
- Two `synchronized` methods on **two objects with different locks** do not automatically protect the same shared state.
- A `final` field prevents reassigning the reference after construction, yet does not make the referenced object immutable if its contents can still be modified.

In the JVM, a *data race* under the Java Memory Model occurs when conflicting accesses (at least one write) are not ordered by a *happens-before* relationship. Code with a data race can behave unpredictably because ordering/visibility are not guaranteed. Yet even when individual operations are synchronized, a **business race condition** can still exist if multiple related steps are not combined into one decision.

## 4. Single JVM: Protecting the Entire State Transition

Suppose a reward wallet must maintain **one consistent state** across reads and updates. All three fields—`available`, `reserved`, and `version`—can sit under the same lock on `RewardWallet`:

```java
record WalletSnapshot(long available, long reserved, long version) {}

final class RewardWallet {
    private long available;
    private long reserved;
    private long version;

    RewardWallet(long openingPoints) {
        if (openingPoints < 0) {
            throw new IllegalArgumentException("Negative opening points");
        }
        available = openingPoints;
    }

    synchronized boolean reserve(long points) {
        if (points <= 0) {
            throw new IllegalArgumentException("Points must be positive");
        }
        if (available < points) {
            return false;
        }
        available -= points;
        reserved += points;
        version++;
        return true;
    }

    synchronized void release(long points) {
        if (points <= 0 || reserved < points) {
            throw new IllegalArgumentException("Invalid release");
        }
        reserved -= points;
        available += points;
        version++;
    }

    synchronized WalletSnapshot snapshot() {
        return new WalletSnapshot(available, reserved, version);
    }
}
```

Here, only `RewardWallet`'s methods may read/write internal state, and every method uses the same object lock. Because `openingPoints` is validated non-negative, each `reserve` moves points from `available` to `reserved` only when sufficient, and `release` moves back at most `reserved`, the total-points invariant holds across these operations. Under these constraints, additions stay within the initial `long` value, though adding top-ups or new accumulations later requires checking for overflow.

**Why does `snapshot()` matter?** Readers receive a `record` with primitive fields created inside the same lock region. No update can interleave between reading `available` and `reserved` inside this method. Consumers can verify it directly:

```java
RewardWallet wallet = new RewardWallet(100);
wallet.reserve(70);
WalletSnapshot state = wallet.snapshot();

// state.available() == 30
// state.reserved() == 70
// state.version() == 1
```

If `snapshot()` were replaced by separately synchronized `getAvailable()` and `getReserved()` methods, two calls could still interleave with another request. When the contract requires a snapshot of a group of fields, provide one consistent read call or an equivalent snapshot mechanism.

### Conditions for This Approach to Remain Valid

1. **Do not leak mutable state:** do not expose references to internal collections or provide setters bypassing the lock.
2. **Every write path must respect the same boundary:** if adding `expireReservation`, it must protect related fields under the same rules.
3. **Do not hold locks too long:** calling network APIs, waiting on databases, or running external callbacks inside `synchronized` increases latency and deadlock risk.
4. **Define error-handling rules:** if adding operations that can throw after partially mutating state, ensure half-finished state is never published or is rolled back before exiting.
5. **Valid only within this JVM:** multiple application instances have separate wallet objects that do not share locks. Protecting a shared balance requires an update boundary at the shared data source.

### Using Immutable Snapshots and CAS

To publish a whole group of fields atomically, another option is holding **a single `AtomicReference<WalletSnapshot>`** pointing to an immutable object, swapping the whole object via `compareAndSet`. Every `get()` returns a complete snapshot (representing one version), and every successful write replaces the entire state.

This differs from using **two** separate `AtomicLong`s for `available` and `reserved`: two independent atomic updates still leave a window between them where a reader can observe incompatible versions.

In a CAS loop, if an update fails because another task wrote first, re-read and recompute the new state; the computation function can execute multiple times, so **never put side effects** like sending emails, emitting events, or charging money inside the retryable section.

## 5. Multiple Instances: Place Invariants at the Shared Data Source

Most web applications can run on multiple JVMs, containers, or servers. The lock in `RewardWallet` coordinates only threads accessing **that exact object**. Two instances can construct two objects from the same database balance and both make wrong decisions concurrently if storage lacks contention control.

Suppose the `reward_wallet` table stores one row per wallet:

```sql
CREATE TABLE reward_wallet (
    wallet_id BIGINT PRIMARY KEY,
    available BIGINT NOT NULL CHECK (available >= 0),
    reserved  BIGINT NOT NULL CHECK (reserved >= 0),
    version   BIGINT NOT NULL CHECK (version >= 0)
);
```

This structure illustrates a DBMS supporting `CHECK` constraints. Exact data types and constraints must match your actual DBMS. The "non-negative" constraints catch certain invalid states right at the storage source; they **do not yet** express broader rules such as "reserve points for an order only once" or "valid total points across all transaction types."

### 5.1. Single-Row Conditional Update

With `points > 0` already validated at the request layer, the application can run one statement:

```sql
UPDATE reward_wallet
SET available = available - :points,
    reserved  = reserved + :points,
    version   = version + 1
WHERE wallet_id = :walletId
  AND available >= :points;
```

In a suitable relational DBMS, a single-row update executes with write atomicity within the transaction: evaluating `available >= :points` and updating the columns together in one operation, preventing the application from reading an old balance and overwriting the newer value. Always check the **affected row count**:

- **1 row:** the reservation updated the row successfully within the transaction. If inside a larger transaction, still wait for **commit success** before confirming externally.
- **0 rows:** wallet not found or available points insufficient at execution time; do not guess the cause without reading or checking further.
- **Transaction error:** handle lock timeouts, deadlocks, connection drops, or rollbacks per database semantics. Never assume a dropped connection guarantees the transaction did not commit.

This illustrative statement assumes additions do not overflow `BIGINT` and all other operations uphold the invariants. In production systems, enforce bounds, overflow rules, and proper constraints; validate inputs before executing.

**Key point:** you do not need to serialize all application requests globally when the database already coordinates updates on the same row. However, operations spanning **multiple rows or tables** generally need a transaction and a clear isolation strategy.

### 5.2. Optimistic Locking When Users Edit Stale Reads

Not every problem is just "reserve enough points." For example, two administrators open the same profile, each edits a value, and both save. If the system accepts the second save by overwriting the whole profile, the second writer can wipe out the first writer's update.

One detection mechanism is **optimistic locking** with a version column:

```sql
-- Read version = :expectedVersion before editing.
UPDATE customer_profile
SET display_name = :newName,
    version = version + 1
WHERE customer_id = :customerId
  AND version = :expectedVersion;
```

If affected rows equal **0**, the version changed or the profile no longer exists. The application must re-read, distinguish the cause, and decide: ask the user to resolve the conflict, merge changes when safe, or perform bounded retries. **Never** silently overwrite newer data if that destroys another person's decision.

For wallet updates, you can combine the sufficiency check with the version check when you need to verify what the caller observed:

```sql
UPDATE reward_wallet
SET available = available - :points,
    reserved  = reserved + :points,
    version   = version + 1
WHERE wallet_id = :walletId
  AND version = :expectedVersion
  AND available >= :points;
```

When the update fails, re-read the version and balance to decide against the **new state**, avoiding endlessly reusing a decision made on stale state. Incrementing version on every valid update serves as a conflict-detection signal; it does **not automatically** turn multiple rows into one consistent snapshot.

### 5.3. Transactions and Isolation Levels

Relational database isolation levels are widely known, yet **exact behavior can vary by DBMS, configuration, and query type**:

| Isolation level | Expected general meaning | Risks to evaluate |
| --- | --- | --- |
| `READ COMMITTED` | Reads avoid seeing uncommitted data from other transactions | Two reads can see different results; app-level read–check–write is not automatically safe. |
| `REPEATABLE READ` | Aims to keep read values consistent within a transaction per DB implementation | Depending on DB, cross-row invariants like write skew can still break. |
| `SERIALIZABLE` | Committed transactions behave equivalently to some serial execution order | Higher contention, lock waits, or aborted transactions requiring proper retries. |

Never conclude "putting `@Transactional` solves it." That annotation merely opens a transaction boundary per framework settings; it does not pick an isolation level strong enough for every invariant, stop duplicate requests, or make external service calls atomic.

For the "at least one person on shift" invariant: if two transactions read multiple rows and each updates a different row, you need a mechanism protecting the **whole-shift** condition. You can design a contended aggregate row for the shift, apply explicit locking on related records, use `SERIALIZABLE` where appropriate, or remodel business rules so invariants are enforced with reliable constraints.

If using `SELECT ... FOR UPDATE`, verify **which rows** it locks and whether the condition can change due to newly inserted rows. Locking existing rows does not necessarily protect an invariant over a changing set of rows. Locking mechanisms and syntax vary across DBMSs.

### 5.4. Reading Multiple Rows Also Needs a Consistent Snapshot

Suppose a dashboard displays total available points across multiple wallets. If each row is read at a different instant, a point transfer between two wallets can cause the total to temporarily undercount or overcount mid-read.

Reading multiple rows in a single query or inside a transaction with consistent snapshot semantics differs from issuing independent queries outside a transaction. Clarify requirements:

- Financial reports or reconciliation require numbers explainable at a **consistent point in time**.
- Real-time statistics dashboards may tolerate a few seconds of lag, yet should note the approximation.
- Allocation or payment decisions must rely on sources and operations strong enough for the relevant invariants.

## 6. Retried Commands: Consistency Includes Already-Committed Results

Atomic transactions do not prevent a valid request from executing **twice** if a client retries after a timeout. For instance, `reserve(order-42, 70)` committed, yet the client missed the response; the retry may reserve another 70 points if the wallet still has enough.

To prevent duplicate execution, systems usually need a **unique request identifier** (*idempotency key*) and a recorded outcome:

1. The client sends a fixed `requestId` for the same business intent.
2. The server checks or inserts a request record protected by a unique constraint on the right scope, such as `(wallet_id, request_id)`.
3. Recording the request and updating the wallet are coordinated **atomically in the same transaction** at the relevant data store.
4. When a request with the same ID arrives again, the server returns the stored status/result or resumes the in-progress workflow per contract, never subtracting points a second time.
5. If the same ID arrives with a different payload, the system needs an explicit policy to report a conflict rather than treating it as the same request.

When two requests with the same idempotency key arrive concurrently, **a database unique constraint** or equivalent coordinator must arbitrate one winner; pre-checking with `SELECT` before `INSERT` is insufficient without transactional protection.

When a workflow both updates the DB and emits events, distinguish **in-DB consistency** from **cross-system consistency**. A common pattern writes the business change alongside an event record in a *transactional outbox* table within one transaction, then publishes from the outbox and handles redeliveries on the consumer side. This avoids losing events after DB commit, though consumers still need deduplication and ordering logic if business rules depend on order.

## 7. Strong Consistency vs. Eventual Consistency

Not every piece of data requires the same consistency model. Distinguish three perspectives:

| Concept | Meaning scope | Example application |
| --- | --- | --- |
| **Linearizability** | Each operation on an object appears to take effect at a single point in time, respecting real-time order of non-overlapping operations | Quota deduction decisions on a single shared object. |
| **Serializability** | Transaction outcomes match some serial execution order | Budget transactions or invariants spanning multiple rows/tables. |
| **Eventual consistency** | When no new updates occur and components keep communicating under system assumptions, replicas converge to a unified state | Analytics metrics, search indexes, read replicas. |

**Linearizability and serializability are not two names for the same guarantee.** Linearizability focuses on real-time ordering of operations; serializability focuses on serial equivalence of transactions. A system may need both at different scopes. Exact enforcement depends on design and storage capabilities.

For data needing only eventual consistency, key questions are:

- What is the **maximum acceptable lag**, and can readers see the data version or last update timestamp?
- Do users require **read-your-writes** (immediately seeing their own latest edit)?
- If events arrive out of order, are updates resolved via versions, sequences, or merge rules?
- If a replica lags longer than expected, does the UI show staleness or degrade gracefully?
- Who is allowed to **make binding decisions** based on that data?

For example, search UIs can show slightly lagged product details, whereas point deduction should check limits at the write source with appropriate guarantees. A UI screen showing "sufficient points" is **no guarantee** that the final reservation request will succeed, because another request may get there first.

```mermaid
flowchart LR
    A["Client 1"] --> C["API instance A"]
    B["Client 2"] --> D["API instance B"]
    C --> E[("DB: source of truth")]
    D --> E
    E --> F["Post-commit events"]
    F --> G[("Read model / cache")]
    H["Statistics page"] --> G
    I["Point reservation decision"] --> E
```

In this architecture, both instances rely on the shared write source when deciding point reservations. Eventually updated read replicas suit display pages, yet must never arbitrarily replace limit checks.

## 8. Testing Consistency: Verify Invariants and Responses

Concurrency tests should assert **what is allowed to happen**, rather than merely checking "no exception thrown." With `RewardWallet` from section 4, two concurrent requests reserving 70 out of 100 points must result in **exactly one request succeeding** and a final snapshot of **(30, 70)**.

JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class RewardWalletConcurrencyTest {
    @Test
    void twoConcurrentReservationsKeepOneConsistentState()
            throws Exception {
        RewardWallet wallet = new RewardWallet(100);
        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch start = new CountDownLatch(1);

        Callable<Boolean> action = () -> {
            start.await();
            return wallet.reserve(70);
        };

        try {
            Future<Boolean> first = pool.submit(action);
            Future<Boolean> second = pool.submit(action);
            start.countDown();

            int successful =
                    (first.get(5, TimeUnit.SECONDS) ? 1 : 0)
                    + (second.get(5, TimeUnit.SECONDS) ? 1 : 0);

            WalletSnapshot snapshot = wallet.snapshot();
            assertEquals(1, successful);
            assertEquals(30L, snapshot.available());
            assertEquals(70L, snapshot.reserved());
            assertEquals(100L,
                    snapshot.available() + snapshot.reserved());
            assertEquals(1L, snapshot.version());
        } finally {
            pool.shutdownNow();
        }
    }
}
```

`CountDownLatch` starts tasks close together, yet does not guarantee exercising every possible interleaving. A passing run **does not prove** race-free code. Combine targeted tests with synchronization design reviews, load tests, and integration tests when state lives outside the JVM.

When expanding the test suite, verify these scenarios:

| Scenario | What to verify |
| --- | --- |
| Reserve exact available points | Accepted; `available=0`, `reserved` increases accordingly. |
| Reserve beyond available points | Rejected; no fields change, version does not increment. |
| Two requests together exceed total points | Confirmed total does not exceed source and final snapshot is valid. |
| Interleaved releases and reservations | Invariants stay true; outcome matches an allowed operation order. |
| Read snapshot mid-updates | No field combinations from two different versions. |
| Two requests update using same version | Same version cannot overwrite two conflicting decisions. |
| Replay same idempotency key | One business outcome recorded; points not held twice. |
| DB committed but response lost | Client can query confirmed status before retrying. |
| Delayed or duplicate emitted events | Read model eventually converges per rules; side effects not doubled. |

For databases, run integration tests against **the exact DBMS, version, and isolation level used in deployment**. Two genuinely competing connections/transactions validate affected row counts, version-conflict handling, rollbacks, deadlocks, and retries. Never infer real database behavior solely from a scripted mock.

## 9. Trade-offs When Designing Consistency

Strict design does not mean locking the entire application. Appropriate synchronization depends on invariant scope, bug severity, and latency targets:

| Approach | Strengths | Limitations to know |
| --- | --- | --- |
| Local state or immutable data | Minimal sharing, less synchronization needed | Unsuitable when multiple tasks must edit the same source of truth. |
| Single-object lock in JVM | Easy to understand, protects multiple fields together | Does not coordinate multiple JVMs; contention when many threads share one lock. |
| `AtomicReference` holding immutable snapshot | Reads a whole version, CAS updates | Retry loops cost CPU under contention; unsuitable for side effects inside the loop. |
| Single thread owning state via queue | Easy to reason about ordering on owned state | Can become a bottleneck; requires queue, backpressure, and lifecycle management. |
| Conditional DB update | Protects a shared row across instances | Cross-row invariants require transactions and suitable mechanisms. |
| Optimistic locking via version | Detects edits on stale reads; good for low contention | High contention causes many conflicts; needs UI or retry handling. |
| Stronger transaction isolation | Protects broader constraints | Higher contention cost, rollback/retry rate, and DB dependence. |
| Read model / eventual consistency | Fast reads, offloads reporting from write path | Data may lag; must separate where it is safe vs. unsafe. |

Do not optimize solely for throughput. A system that writes fast yet occasionally confirms double usage of a limit fails reliability requirements. Conversely, forcing linearizability on every analytics counter adds needless cost.

### Warning Signs to Investigate in Code Reviews

- Using `volatile` or `AtomicLong` when the business decision actually requires updating **multiple fields**.
- A class exposing separate getters for coupled state while callers assemble conclusions themselves.
- Read-first check-later followed by a DB write without contention conditions, versioning, or proper locks/transactions.
- A critical operation having a secondary write path that bypasses the same discipline.
- Two services both treating themselves as the source of truth for the same data.
- Callers automatically retrying after timeouts without a way to check if the previous request committed.
- Cached dashboards used as the basis for allocations, charges, or limit holds.
- Using `@Transactional` without identifying needed invariants and isolation levels.

These signs are starting points for investigation, **not automatic proof that code is broken**. Verify against actual contracts and existing guarantees.

## 10. Practice Exercises

### Exercise 1 — Trace Interleavings

Using `UnsafeWallet` in section 2, describe at least two execution schedules when two threads both reserve 70 points from a 100-point wallet: one producing a *lost update* and one producing a final state violating reservation rules. Show why every method working in single-threaded runs is not enough.

### Exercise 2 — Protecting Snapshots

Extend `RewardWallet` with `consumeReserved(long points)` to spend held points. Redefine the invariants once spending exists, how `version` increments, and the values returned in `WalletSnapshot`. Explain why you must not simply add a direct setter for `reserved`.

### Exercise 3 — Conditional Updates

An application has three instances accessing the same `reward_wallet` row. Write a SQL statement to safely reserve `points`, check the affected row count, and describe steps needed on conflict or aborted transactions. Specify `points > 0` and how commit confirmation is verified.

### Exercise 4 — Avoiding Profile Overwrites

Two people open a profile at `version=7`. A edits the name and saves successfully, bumping version to 8; B edits the address from the stale read and saves later. With `UPDATE ... WHERE version=7`, explain why B gets a conflict. Propose a UI flow letting B reload and confirm how to merge changes.

### Exercise 5 — Cross-Row Invariants

A shift has two staff members and requires at least one person on duty. Two simultaneous leave requests update two different rows. Explain why locking only each updated row may fail to protect the whole-shift rule; propose how to verify against the database and an appropriate isolation/locking mechanism.

### Exercise 6 — Lagging Data and Retries

A client just reserved points successfully in the DB, yet the stats screen still shows the old balance. Distinguish a serious consistency bug from contract-permitted lag. Next, suppose the client timed out before receiving the response: design how to check outcome via `requestId` so points are not held twice.

**Self-assessment criteria:** each solution must state the invariants, read/write boundaries, enforcement within one JVM vs. multiple instances, behavior on conflict, and tests demonstrating the system upholds requirements.

## Key Takeaways

**Consistency under concurrent access** is not merely reading a latest value. It is the ability to uphold **invariants across related data**, publish complete states, and resolve competing operations accurately. In Java, protect both state transitions and read snapshots with a suitable synchronization boundary or atomic replacement. Across multiple instances, push guarantees to the shared data source via conditional updates, versioning, transactions, and isolation levels matching the invariants. Use lagging data only where contracts permit, and prepare reconciliation and deduplication for retried requests. Judge reliability by **the final outcomes delivered to users**, not by individual variables looking valid in isolation.
