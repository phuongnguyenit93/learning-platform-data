# Concurrency regression tests

An API may thoroughly check permissions, balances, approval states, and idempotency keys when invoked sequentially, yet still violate business rules when multiple requests overlap. Two requests seeing the last single item in stock, two people approving the same version simultaneously, or a webhook redelivered right as a worker restarts can all produce outcomes no single user would be permitted to create.

In the **Testing Strategy** chapter of the Business Logic Security module, concurrency regression tests aim to keep these bugs from returning after code changes, transaction adjustments, query optimizations, or new processing paths. The verification target is the **business invariant after a concurrent execution schedule**, including committed data and side effects, rather than merely the count of successful HTTP responses.

## 1. Learning objectives and scope

After this lesson, you will be able to:

- Translate a business rule into a verifiable condition under overlapping operations.
- Select pairs of operations to test by state, object, and subject permissions.
- Reproduce an interleaving schedule that previously caused a bug using controlled synchronization points.
- Write time-bounded integration tests that capture all errors from worker threads.
- Verify the database, outbox, outcomes sent to external systems, and idempotency mechanisms.
- Distinguish deterministic testing of a dangerous schedule from stress testing and load testing.

The lesson focuses on correctness and resistance to business abuse. Scenarios such as SQL injection or password guessing have their own testing techniques; here, callers may use syntactically valid requests and authenticated accounts to break business limits through overlap.

## 2. Why sequential flows are insufficient

Suppose inventory has only one unit left. Each reservation request runs the logic:

1. Read available stock quantity.
2. If stock remains, create a reservation record.
3. Update available stock quantity.

Two requests can interleave as follows:

| Time | Request A | Request B |
|---|---|---|
| t1 | Reads available = 1 | |
| t2 | | Reads available = 1 |
| t3 | Creates reservation A | |
| t4 | | Creates reservation B |
| t5 | Writes available = 0, commits | |
| t6 | | Writes available = 0, commits |

In the end, inventory is non-negative, yet two reservations exist for one unit of goods. A lone `available >= 0` assertion still passes. In another implementation using separate subtraction, the result might become negative. The test must catch both failure modes using invariants that reflect the true business semantics.

The example assumes write statements lack sufficiency predicates, constraints, or locks preventing this schedule. Exact behavior also depends on the database, isolation level, and update strategy; a specific read/write schedule should not be assumed mandatory across every database engine.

### 2.1. Three concepts often confused

**Race condition**: an outcome depending on the interleaving order of operations. When a condition is checked at one point yet is no longer guaranteed at the moment of use, that is a time-of-check to time-of-use flaw, commonly called TOCTOU.

**Concurrency regression test**: locks down a known risk into a repeatable test. It states the initial state, competing operations, schedule to stress, and invariants that must hold.

**Stress test**: generates many executions to uncover additional failing schedules. It is useful, yet a thousand passing runs do not prove all schedules are safe. Load testing measuring capacity and latency also does not replace business assertions.

## 3. Write invariants before writing concurrent code

A good invariant describes what must always hold at the chosen observation boundary. Do not start with "send 100 requests and see if anything errors".

### 3.1. Example invariants for inventory reservation

In a simple fixture with no restocking, no fulfillment shipments, and no expiring reservations during the test:

```text
initialStock = availableStock + sum(quantity of ACTIVE reservations)
availableStock >= 0
each businessOperationId creates at most one reservation
```

Reservation and inventory updates must commit atomically in this example model. If the real system uses sagas, multiple warehouses, or pending states, define invariants corresponding to each state and a bounded convergence point. Do not apply this simple equation to a model with additional stock movements without accounting for them.

With initial stock equal to 1, two valid operations using **two different operation IDs** compete for the same SKU:

- Only one unit is successfully reserved.
- The other request receives the defined business outcome, such as out of stock.
- The database has exactly one ACTIVE reservation and `available` equals 0.
- There is exactly one corresponding business event in the outbox if the design uses an outbox.

A timeout error must not be treated as "rejected due to out of stock". It does not tell you whether the operation committed.

### 3.2. Other sample invariants

| Business flow | Invariant to verify under concurrency |
|---|---|
| Purchase request approval | A version has at most one valid approval transition; creator does not self-approve if prohibited |
| Checkout pricing | Price is locked to the quote version accepted by the server; no payment against data superseded outside policy |
| Refunds | Total confirmed refunds do not exceed eligible amount; each operation has one business effect |
| Coupon redemption | Usage does not exceed quota; no extra benefit produced on resending the same operation |
| Cancellation vs. fulfillment | Cannot reach two mutually exclusive terminal states; side effects follow the winning state |
| Ownership transfer | Edit permission is determined by version/permission policy at the defined boundary |
| Webhook intake | A valid event is re-processed without producing duplicate business effects |

For money, verify in minor units or the domain's exact decimal type; do not use floating-point tolerances to mask an extra refund.

### 3.3. Defining the validity boundary

"Check permissions before updating" is not precise enough when permissions can change concurrently.

For instance, a system may stipulate that ownership changes and object edits are serialized at conditional update time by `version`. An edit is valid only if the `ownerId/version` pair used for authorization is still valid at write time. If an ownership transfer wins first, the operation using the stale version must fail or re-evaluate permissions against the new state.

Another policy may allow an already accepted request to continue running. In that case, the test must explicitly express the acceptance milestone. Avoid a vague expectation that every permission change must cancel every in-flight request.

For a single object, tests usually expect observable outcomes equivalent to some valid serial order, even when requests overlap. The effective business point may be a conditional update statement, a unique constraint, or the commit of a transaction holding appropriate locks. Do not assume that point is when the HTTP response is returned.

## 4. Building a matrix of competing operations

A test that merely sends the same endpoint repeatedly misses conflicts across different execution paths. List operations that read or modify the same invariant.

| Operation pair | Starting state | Schedule to stress | Outcome to preserve |
|---|---|---|---|
| reserve / reserve | Stock = 1 | Two operations competing for the last unit | Only one unit reserved |
| approve / approve | SUBMITTED, version v | Two people approving the same version | One state transition, one approval event |
| approve / cancel | SUBMITTED | Two operations targeting the same version | One valid terminal state per policy |
| checkout / price edit | Quote version v | Price changes after read step | Locks valid price v or requires re-quoting |
| refund / refund | Remaining refund limit | Two different operation IDs | Total refunded stays within limit |
| process / retry | Operation incomplete | Same key arrives while in progress | One effect; in-progress state handled explicitly |
| change owner / edit data | Owned by A | Ownership change interleaves between auth check and write | No write violating chosen permission policy |
| expire / confirm | Reservation near expiry | Two operations competing for ACTIVE state | Cannot both expire and confirm successfully |

For each row, add the genuinely relevant dimensions:

- Same account, two accounts in the same tenant, and an unauthorized subject.
- Same object, and two independent objects to detect overly broad locking.
- Same key/same payload, same key/different payload, different key/same business target.
- Same instance, and two separate instances if running multiple replicas.
- First run, retry after conflict, and retry when the first run committed but lost its response.

There is no need to take the full Cartesian product of every dimension. Choose based on threatened invariants and paths with prior bugs. Two staff members approving the same request tests contention; an unauthorized staff member additionally tests whether retry logic accidentally bypasses authorization.

## 5. Reproducing interleaving schedules purposefully

### 5.1. Concurrent starting points only create opportunity

A `CountDownLatch` launching two workers close together creates pressure on the database. It **does not guarantee** both read the same stale data. OS scheduling, connection pools, and query speed can still cause every run to execute sequentially.

A test for a known TOCTOU bug should have a test-only synchronization point right in the dangerous window:

```text
A: reads available = 1 -> reaches "after read, before write" hook -> waits
B: reads available = 1 -> reaches "after read, before write" hook -> waits
Test: confirms both reached hook -> releases both to continue
Test: collects results -> reads committed state -> checks invariants
```

In a buggy version performing an unprotected check-then-write, this schedule makes the bug window repeatable. When fixed with an atomic conditional update, the synchronization point must reflect the new execution path; do not keep a hook that forces a correct architecture back into performing the old read pattern.

### 5.2. Do not cause deadlocks with the test hook itself

If A holds a row lock while B must wait for that lock, placing a barrier requiring both A and B to reach a point **after acquiring the lock** will make A wait forever for B. That is a harness bug, not automatically a business bug.

For lock-based fixes:

1. Let A acquire the lock and pause at a hook dedicated only to A.
2. Let B start attempting the operation on the same object.
3. Collect enough signal to know B has entered the execution path; assert it is waiting on the lock only when appropriate evidence is available from the adapter or database.
4. Let A resume and commit.
5. Wait for B to finish, then verify B acts on the valid state left after A.

To avoid deep coupling to locking details, keep one concurrency test at the service boundary and use a dedicated database integration test for lock contention. Every wait point must have a timeout and be released in `finally`.

### 5.3. Rules for synchronization points

- Hooks exist only in test fixtures, adapters, or test dependencies; never expose public endpoints to pause transactions.
- Do not mock away transactions, conditional updates, unique constraints, or permission checks that the test needs to verify.
- If a bug spans two replicas, coordination must cover both; an in-JVM barrier does not synchronize across separate processes.
- The "reached step X" signal must be tied to the real step, never inferred from sleeping for some duration.
- Document clearly which schedule was deterministically forced and which was merely pressured.

`Thread.sleep(100)` slows tests down and still does not guarantee A finished reading before B. Sleep may be used as a bounded polling interval for asynchronous systems, provided the termination condition is an observable state.

## 6. Java example: two requests competing for the last item

The example below uses Java 17 and JUnit 5 to illustrate the structure of an integration test. The fixture types represent contracts to bind to the real application; the snippet omits repositories, database configuration, and HTTP clients.

### 6.1. Helper to launch two tasks and preserve errors

```java
import java.time.Duration;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

final class ConcurrentCalls {
    record Pair<T>(T first, T second) {}

    static <T> Pair<T> runTwo(
            Callable<T> first,
            Callable<T> second,
            Duration timeout) throws Exception {

        if (timeout.isZero() || timeout.isNegative()) {
            throw new IllegalArgumentException("timeout must be positive");
        }

        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch start = new CountDownLatch(1);
        long deadline = System.nanoTime() + timeout.toNanos();
        Future<T> a = null;
        Future<T> b = null;

        try {
            a = pool.submit(gated(first, ready, start, deadline));
            b = pool.submit(gated(second, ready, start, deadline));

            if (!ready.await(remaining(deadline), TimeUnit.NANOSECONDS)) {
                throw new TimeoutException("Workers did not become ready");
            }
            start.countDown();

            T firstResult = a.get(remaining(deadline), TimeUnit.NANOSECONDS);
            T secondResult = b.get(remaining(deadline), TimeUnit.NANOSECONDS);
            return new Pair<>(firstResult, secondResult);
        } finally {
            start.countDown();
            if (a != null) a.cancel(true);
            if (b != null) b.cancel(true);
            pool.shutdownNow();
            if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                        "Workers still running; do not reuse their fixture");
            }
        }
    }

    private static <T> Callable<T> gated(
            Callable<T> action,
            CountDownLatch ready,
            CountDownLatch start,
            long deadline) {

        return () -> {
            ready.countDown();
            if (!start.await(remaining(deadline), TimeUnit.NANOSECONDS)) {
                throw new TimeoutException("Start gate was not released");
            }
            return action.call();
        };
    }

    private static long remaining(long deadline) throws TimeoutException {
        long nanos = deadline - System.nanoTime();
        if (nanos <= 0) {
            throw new TimeoutException("Concurrent test deadline exceeded");
        }
        return nanos;
    }
}
```

This helper waits for both tasks under a shared time budget. Exceptions from workers propagate via `Future.get`; it does not turn arbitrary exceptions into "business failure" results. If full diagnostics of failures on both sides are needed, a real harness can collect outcomes and exceptions from each worker and report them together.

`cancel(true)` only requests thread interruption; it does not guarantee canceling an in-flight JDBC query or server-side request. Add connection, statement, lock, and request timeouts appropriate to the test environment. If a worker does not stop, mark its fixture unusable and isolate resources from that run. Never delete data while a stale task could still commit.

### 6.2. Fixture contract and assertions

Example conventions:

- Two valid buyers in the same tenant, each operating on resources within their permissions.
- Both commands use distinct operation IDs and idempotency keys to genuinely contend for stock.
- `reserve` returns `CREATED` only after the transaction has committed.
- `OUT_OF_STOCK` is the terminal business outcome in the example contract; infrastructure errors must throw exceptions.
- Snapshots are read from the authoritative data source after both calls finish, using a new read transaction.

```java
import org.junit.jupiter.api.Test;

import java.time.Duration;
import java.util.List;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;

enum ReserveStatus { CREATED, OUT_OF_STOCK }

record ReserveCommand(
        String buyerId, String sku, String operationId, String idempotencyKey) {}

record ReserveResult(ReserveStatus status, String reservationId) {}

record InventorySnapshot(
        int initialStock,
        int availableStock,
        int activeReservations,
        int activeQuantity,
        int reservationCreatedEvents) {}

interface InventoryFixture extends AutoCloseable {
    String sku();
    String buyerA();
    String buyerB();
    ReserveResult reserve(ReserveCommand command) throws Exception;
    InventorySnapshot committedSnapshot() throws Exception;
    boolean reservationBelongsTo(String reservationId, String buyerId)
            throws Exception;
    @Override void close() throws Exception;
}

abstract class LastItemConcurrencyTest {
    // Application provides subclass and real database integration fixture.
    // Each fixture creates an isolated data namespace with initial stock = 1.
    protected abstract InventoryFixture newFixture() throws Exception;

    @Test
    void twoBuyersCannotReserveTheSameLastUnit() throws Exception {
        try (InventoryFixture fixture = newFixture()) {
            ReserveCommand a = new ReserveCommand(
                    fixture.buyerA(), fixture.sku(),
                    UUID.randomUUID().toString(), UUID.randomUUID().toString());
            ReserveCommand b = new ReserveCommand(
                    fixture.buyerB(), fixture.sku(),
                    UUID.randomUUID().toString(), UUID.randomUUID().toString());

            var pair = ConcurrentCalls.runTwo(
                    () -> fixture.reserve(a),
                    () -> fixture.reserve(b),
                    Duration.ofSeconds(10));

            List<ReserveResult> results = List.of(pair.first(), pair.second());
            assertEquals(1L, results.stream()
                    .filter(r -> r.status() == ReserveStatus.CREATED).count());
            assertEquals(1L, results.stream()
                    .filter(r -> r.status() == ReserveStatus.OUT_OF_STOCK).count());

            InventorySnapshot state = fixture.committedSnapshot();
            assertAll(
                    () -> assertEquals(1, state.initialStock()),
                    () -> assertEquals(0, state.availableStock()),
                    () -> assertEquals(1, state.activeReservations()),
                    () -> assertEquals(1, state.activeQuantity()),
                    () -> assertEquals(
                            state.initialStock(),
                            state.availableStock() + state.activeQuantity()),
                    () -> assertEquals(1, state.reservationCreatedEvents())
            );

            if (pair.first().status() == ReserveStatus.CREATED) {
                assertNotNull(pair.first().reservationId());
                assertTrue(fixture.reservationBelongsTo(
                        pair.first().reservationId(), fixture.buyerA()));
            } else {
                assertNotNull(pair.second().reservationId());
                assertTrue(fixture.reservationBelongsTo(
                        pair.second().reservationId(), fixture.buyerB()));
            }
        }
    }
}
```

`activeReservations` counts records, while `activeQuantity` sums quantities. Both equal 1 in this fixture, yet they are not interchangeable when a reservation has a quantity greater than 1. Ownership verification also catches bugs that return the wrong result between two concurrent requests.

The fixture must map identities to real security contexts for each request. A `buyerId` field inside a command does not by itself prove the caller was authenticated; if the API does not allow clients to pick the buyer directly, the test adapter must not bypass that rule either.

This is a **concurrent start** test, not a deterministic reproduction of the "both read 1" schedule. When regressing that specific bug, add an appropriate hook per Section 5 or add a dedicated database test. Never record a start-gate test as having proven all interleaving schedules.

## 7. Pairing tests with real transactions and protection mechanisms

An inventory reservation implementation in a single database might use a conditional update:

```sql
BEGIN;

UPDATE inventory
SET available = available - :quantity
WHERE tenant_id = :tenant_id
  AND sku = :sku
  AND :quantity > 0
  AND available >= :quantity;

-- Adapter checks affected_rows.
-- If 0: terminate along the appropriate business failure branch.
-- If 1: proceed to create reservation and outbox within the same transaction.

INSERT INTO reservation (
    tenant_id, operation_id, buyer_id, sku, quantity, status
) VALUES (
    :tenant_id, :operation_id, :buyer_id, :sku, :quantity, 'ACTIVE'
);

INSERT INTO outbox (
    tenant_id, event_id, operation_id, event_type
) VALUES (
    :tenant_id, :event_id, :operation_id, 'ReservationCreated'
);

COMMIT;
```

This is a flow sketch, not a verbatim runnable script: placeholders and affected-row retrieval depend on the adapter. When zero rows are updated, the code must not proceed to the two `INSERT` statements. In a fixture guaranteeing the SKU exists and the caller is valid, insufficient stock may be the expected outcome; in a real system, 0 rows can also result from wrong tenant, missing record, or other predicates.

The conditional update must accompany appropriate constraints for the operation ID and a transaction wrapping all mutations. If inserting the reservation fails, the inventory change must roll back. If a unique constraint prevents duplicates, the unique key scope must match the business identity, such as tenant and operation ID.

Integration tests must preserve:

- The database engine, isolation level, and constraints relevant to the target environment.
- Separate transactions for each concurrent request, accessing the same committed dataset.
- A connection pool large enough for the required workers and coordination connections; two workers sharing one connection cannot represent two independent concurrent transactions.
- Real retry mechanisms for optimistic conflicts, serialization failures, or deadlocks if supported by the application.

Do not wrap the entire test in a parent transaction and assume other workers see uncommitted seed data. Do not share an `EntityManager`, persistence context, or thread-bound transaction across workers. Result inspection must avoid caches or lagging read replicas that skew measurements.

A transaction annotation or high isolation level does not by itself prove the invariant holds. Under serialization failures, the application still needs to handle retries or return the defined outcome. If retrying automatically, it must re-run state reads, authorization checks, and business validation on the new version.

## 8. Testing idempotency under contention

Idempotency answers "does resending the same intent create extra effects?". It does not automatically answer "do two different intents exceed a shared limit?".

For example, two refund requests using two different keys still contend for the same refund limit. Conversely, two requests with the same key may represent the same operation and must return the same result or an in-progress status per contract.

### 8.1. Cases that must be separated

| Case | Submitted inputs | Expectation |
|---|---|---|
| Concurrent retry | Same scope, key, payload | One business effect; same final result or defined in-progress status |
| Improper key reuse | Same scope and key, different meaningful payload | Reject conflict; do not execute second payload |
| Two distinct intents | Different keys, same object | Each intent must still obey shared invariants |
| Key string collision in different scope | Two valid tenants or two operation scopes | Never return one scope's result to another scope |
| Lost response | First run commits, client misses response and retries | No duplicate reservation, refund, or business event created |
| Two instances | Same operation hits two replicas | Does not rely on single-process locks or local memory |

Scope must be clearly defined, such as `tenant + operationType + idempotencyKey`, optionally including principal per contract. The fingerprint should cover business-meaningful fields after canonical normalization per policy. Do not treat every byte difference as a distinct intent, nor ignore quantity, target object, or amount fields.

### 8.2. Test schedule when the first request has not completed

```text
1. A receives key K, authenticates, and begins processing.
2. Pause A at a point where the operation is not yet finished.
3. B submits the same key K and same payload.
4. Let A continue.
5. Collect outcomes from both.
6. If B received an in-progress status, use the permitted lookup/retry path
   to observe the final outcome within the deadline.
7. Verify one operation, one reservation, and one business event.
```

Where to pause depends on design. If the idempotency record sits inside an uncommitted transaction, B may block waiting on a unique constraint instead of reading an "in-progress" state. The test must observe the real mechanism. Do not force both requests past the same point once one side already holds a lock.

Critical assertions include:

- The final outcome references the same business identity and valid payload.
- The operation consumes quota, balance, or stock only once.
- No operation remains stuck in `PROCESSING` in recovery scenarios.
- Idempotency records never hold results from another tenant or user.
- The caller must still hold permission to access the returned result under current policy.

Do not assume both responses must have the same HTTP status. A contract may return the completed result to one side and an in-progress status to the other. Assertions must be strict on business effects and follow the specific API contract.

### 8.3. Committed successfully but response lost

A dedicated regression test should inject a failure **after commit yet before the client receives the response**:

1. Submit a request with key K.
2. Confirm via a reliable internal signal that the transaction committed.
3. Drop or cut the response at the test adapter/proxy.
4. Client resends the same key and payload.
5. Read the final outcome and verify no new effect was created.

Throwing an exception before commit tests rollback, not the situation where the outcome already exists yet the client does not know. For external systems, preserve the same external idempotency key on retry if that protocol is part of the design.

## 9. State machine and object-level authorization regressions

### 9.1. Two people approving simultaneously

Place a request in `SUBMITTED` state, version 7. Two eligible approvers simultaneously submit decisions based on this version.

A conditional update might require:

```sql
UPDATE approval_request
SET status = 'APPROVED',
    approved_by = :reviewer_id,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND id = :request_id
  AND status = 'SUBMITTED'
  AND version = :expected_version;
```

The SQL illustrates state and version control, **not full authorization**. Reviewer permissions, non-self-approval rules, and related attributes must still be checked per policy, protected against concurrent changes if required.

After both calls, the test should verify:

- One transition from `SUBMITTED` to `APPROVED` per the example contract.
- Version incremented once; recorded approver belongs to the valid caller set.
- One `ApprovalGranted` event for that transition.
- Downstream steps such as granting spend authority are not executed twice.
- The losing request receives stale version/conflict, or the already-approved result if allowed by contract.

If the business requires two-level approval, invariants must account for the levels and distinct identities; do not apply the example's "one approver" rule to that process.

### 9.2. Approving vs. editing approved data

A notable bug occurs when a quote or payment request is approved while another request modifies the amount in between.

Scenario:

```text
A reads request version 7, amount 1,000,000, preparing to approve.
B edits amount to 10,000,000 and commits version 8.
A proceeds to approve based on version 7.
```

Expectation may be that A fails due to stale version, or that B's edit invalidates approval and returns the workflow to requiring re-approval. The outcome "10,000,000 approved by a decision that saw only 1,000,000" violates the binding between data and decision.

Tests must inspect the approved data version, current state, and side effects. Checking only `status = APPROVED` does not confirm the right content was approved.

### 9.3. Permission change between check and update

Under a version-bound permission policy as in Section 3:

1. A is the owner of object version 12 and submits an edit command.
2. Pause A's command after reading the state used for authorization.
3. B performs a valid ownership transfer to C, committing version 13.
4. Let A resume.
5. Verify A does not write based on version 12's permissions; if retried, it must re-read and re-authorize.

B must have permission to transfer ownership in the fixture. Do not use an arbitrary caller to create states that the real application cannot produce along the path under test.

When automatic retries exist, add an assertion that the system does not merely refresh `version` and proceed with the stale authorization decision. This is the intersection of optimistic locking and object-level authorization.

## 10. Verifying side effects and asynchronous processing

Preserving invariants in the primary database is insufficient if two workers simultaneously send payment commands or grant a benefit twice in an external system.

Separate counting units clearly:

| Unit | Meaning |
|---|---|
| Input request | May occur multiple times due to user actions or retries |
| Business operation | Intent identified per contract |
| Logical event | Event of a single committed state transition |
| Message delivery | May repeat when broker or publisher retries |
| External effect | Charge/refund, access grant, or mutation at the receiving system |

An outbox event may be delivered multiple times under an at-least-once model. Therefore, "only one HTTP call to the receiver" is not a valid assertion for every design. Verify one stable logical event and one business effect at the receiver through proper deduplication or idempotency.

### 10.1. Failure boundaries to simulate

- Operation-creating transaction rolls back: no committed outbox remains for that operation.
- Operation and outbox commit, publisher has not sent yet: after recovery, event is processed within deadline.
- Publisher sends successfully yet crashes before marking sent: redelivery causes no second effect.
- Two consumers receive the same event concurrently: deduplication and business updates coordinate safely.
- External system executed yet response lost: retry/reconcile produces no additional effect.

Local database rollback cannot automatically undo a network call that already took effect. Tests must reflect the real outbox design, receiver-side idempotency, intermediate states, or compensation mechanisms.

### 10.2. Asserting on convergence conditions

For asynchronous tasks, instead of waiting a fixed two seconds and then checking:

```text
Within deadline:
    read operation status by correlation ID
    read effects at the external system adapter
    if expected terminal state is reached: stop waiting
    if a forbidden error state is observed: fail immediately
    if not yet converged: wait a short polling interval and check again

If deadline expires without convergence: fail and dump operation traces.
```

Reaching a valid value momentarily is not enough if work remains that could create duplicates. Before concluding, drain the initiated worker pool or have evidence that the execution path for the operation reached a terminal state and deduplication took effect. In a test fixture, you can drain queues by correlation ID and then re-verify outcomes.

## 11. From an observed bug to a long-lived regression test

A useful regression test preserves the essence of a bug without coupling tightly to irrelevant details.

### Step 1: Write the bug statement in business language

Example: "Two independent refund requests concurrently read the same remaining limit and create two refunds exceeding the allowed total."

Minimum information includes the invariant, initial data, subject and permission scope, both operations, and the observed invalid outcome. Do not write merely "race in refund function".

### Step 2: Minimize the fixture

Use a single transaction with 100 units of remaining refund limit and two refund requests of 80 units each, with different operation IDs. Thousands of unrelated transactions are unnecessary to test this invariant.

Both 80-unit refunds succeeding must fail the test. One succeeding and one rejected for exceeding the limit can be a valid outcome. If the system supports automatic partial refunds, adjust expectations to match that policy.

### Step 3: Select the schedule to reproduce

If the bug stemmed from two reads of the same stale limit, use an after-read, before-write hook in the reproduction. State synchronization conditions and timeouts explicitly. For an atomic-update fix, keep the invariant test at the appropriate boundary and add database-level contention checks as needed.

### Step 4: Prove the test can catch the bug

Against the known buggy version or a controlled local variant, the same schedule must fail the invariant. Against the fix, the test must pass with the right business outcome.

Do not edit production code or drop constraints in a shared environment just to prove a test. Running against a buggy version requires an isolated workspace and test database. A test that still passes when the guard is removed may be missing the bug window altogether.

### Step 5: Add meaningful adjacent cases

For instance, following a refund bug, add same-key, different-key, lost-response, and two-instance cases if those paths share the protection mechanism. Avoid turning a small test into an uninterpretable random suite.

### Step 6: Save reproducible traces

Each failure should include:

- Invariant name and scenario ID.
- Random seed if any; operation ID, correlation ID, and fixture namespace.
- Order of pre/post synchronization milestones per worker.
- Outcome or exception for each request, and retry counts.
- Before and after snapshots from authoritative sources.
- Version, affected row count, event ID, and related outbox/dedupe states.

Timestamps across two different processes do not establish a reliable global order. Prefer causal markers such as "B committed before gate A opened", along with local sequences and correlation IDs. Never write tokens, secret keys, or full personal data into test logs.

## 12. Organizing the test suite in CI

A practical structure can combine complementary layers:

| Layer | Purpose | Appropriate run stage |
|---|---|---|
| Unit/domain | Verify invariants and state transitions on a single flow | Every code change |
| Coordinated integration | Reproduce dangerous schedules over real transactions/databases | Relevant changes and integration branches |
| Multi-instance | Verify assumptions about local locks, dedupe, workers | Pipelines with matching environment |
| Seeded stress | Expand schedules and operation orders to find new bugs | Periodically or scoped to sensitive changes |

Exact frequency depends on CI budget and risk level. Once a severe bug has a deterministic test, prioritize putting that scenario on a frequent check path.

### 12.1. Keeping fixtures independent

- Each test uses its own tenant, SKU, operation ID, or schema as supported by the system.
- Clean up only data belonging to that test's namespace.
- Commit seed data before starting workers.
- Ensure the test harness has enough connections for the planned schedule; keep pool-exhaustion tests in separate scenarios.
- Clean up only after confirming related client, server, and worker tasks have stopped or been isolated.
- For expiration scenarios, use controllable clocks across the necessary components; do not rely tightly on wall-clock second boundaries.

Running tests in parallel in CI does not replace intentional concurrency within a single test. If two tests accidentally mutate the same fixture, that is cross-test interference.

### 12.2. Do not turn flaky tests "green"

The following practices destroy regression value:

- Retrying an entire test until it passes without retaining the failure results.
- Catching all exceptions and counting them as valid business rejections.
- Increasing deadlines indefinitely to mask deadlocks.
- Increasing request counts instead of placing proper coordination points.
- Dropping side-effect assertions because HTTP responses look valid.

When a test fails, classify by evidence: broken invariant, infrastructure error, missed coordination schedule, leaked worker, or unexplained timeout. That last group still requires investigation; never automatically mark the business logic safe.

### 12.3. Reproducible stress tests

Beyond deterministic scenarios, you can generate sequences of reserve/cancel/confirm with a seed, bounded worker count, and bounded step count. Save observed execution histories and verify invariants at appropriate checkpoints.

A seed only reproduces data and operation choices; it does not guarantee the scheduler or database reproduces the exact same schedule. When a bug is found, shrink it into a concrete coordinated scenario and add it to the regression suite.

If checking operation histories against sequential consistency, record invocation/return times and observed effects thoroughly enough to evaluate whether a valid serial order exists. For eventually consistent systems, apply the consistency model defined for that system; do not demand instantaneous consistency for every observation.

## 13. Assertions that create a false sense of security

| Assertion or practice | What is missed | Better verification |
|---|---|---|
| "Stock is non-negative" | Two reservations where the second write overwrites stock | Verify stock conservation and sum of ACTIVE quantities |
| "One successful response" | A request returning an error still committed side effects | Inspect final data and effects per operation |
| "Both requests returned 200" | May have created two operations | Inspect identities and effect counts; interpret per contract |
| "A unique key is enough" | Key scoped wrongly or multiple keys exceed shared limit | Verify both dedupe scope and aggregate invariant |
| "Service-level lock prevents races" | Lock works only within a single process | Run two instances against a shared data store |
| "In-memory database tests passed" | Locking, isolation, constraints differ from target environment | Run integration against the matching database |
| "Retries are safe" | Retry reuses stale price, permission, or state | Force conflict then verify full re-evaluation of conditions |
| "All requests have responded" | Downstream consumers are still creating effects | Wait for terminal state and inspect related pipeline |
| "Timeout counts as losing request" | Request may commit after deadline | Fail, trace state, and isolate still-running tasks |
| "Barriers always make tests deterministic" | Barrier inside a lock deadlocks the test itself | Place sync points according to real schedule and guards |

## 14. Practice exercise: preventing over-limit refunds

Build a fixture with a paid transaction of 100,000 minor units and no refunds yet. Policy does not allow automatic partial refunds; each command either refunds the exact requested amount or is rejected.

### Scenario A: two independent refund intents

Two users authorized to refund simultaneously submit 80,000-unit refund commands using two different operation IDs and two different keys.

Expectations:

- Only one 80,000-unit refund operation takes effect.
- The other operation is rejected for insufficient limit, per contract.
- Confirmed refund total equals 80,000 and does not exceed 100,000.
- The external system has one corresponding refund effect.

If the application reserves limits in a pending state before calling the external system, also check that confirmed plus reserved amounts do not exceed the limit. Summing only confirmed amounts can miss two pending refunds that will both execute.

### Scenario B: the same intent submitted twice

Two requests with the same key and payload request an 80,000-unit refund. One request has its response dropped after the refund takes effect.

Expectations:

- Retry resolves to the old operation and valid final outcome.
- No extra 80,000-unit refund is issued.
- Logical event and dedupe info tie to the right operation.
- If multiple calls reach the external system, all use proper idempotency and create only one effect.

### Scenario C: permissions change during retry

Trigger a version conflict on a refund command, then revoke the caller's permission before the retry evaluates permissions. Define the policy such that every new write attempt must use currently valid permissions.

Expectations:

- The retry does not continue using the stale authorization result.
- No new refund is created after the rejection decision.
- If an effect already occurred earlier, the lookup/old-result path must follow the result-access policy; never create a new operation to "retry".

When completing the exercise, submit the invariant description, concurrent schedule matrix, synchronization placement, data/side-effect assertions, and trace of a failing run on an isolated buggy build. Submitting thread-spawning code alone is not enough to demonstrate business-rule testing.

## 15. Checklist for completing a concurrency regression test

- [ ] Invariants are expressed in observable business data and states.
- [ ] Subject, tenant, object-level permissions, and input versions are clearly established.
- [ ] Resending the same intent is distinguished from two independent intents.
- [ ] The dangerous schedule is described; the guarantee level of the coordination mechanism is accurately stated.
- [ ] Workers use independent requests/transactions and genuinely contend for the target resource.
- [ ] Synchronization points never require one worker to pass through a lock held by another worker.
- [ ] All waits have deadlines; exceptions and timeouts are not converted into business outcomes.
- [ ] Final data is read post-commit from the authoritative source.
- [ ] Counts, total values, versions, owners, and related states are all verified.
- [ ] Outbox, deduplication, and external effects are verified against the real delivery model.
- [ ] Live stray workers or indeterminate requests cause test failure and fixture isolation.
- [ ] The scenario is capable of detecting a known buggy build, not merely sending many requests.

The value of a concurrency regression test lies in turning a concrete logic attack schedule into verifiable evidence: requests may overlap, be resent, or collide, yet business rules, object-level permissions, and final effects remain within defined boundaries.
