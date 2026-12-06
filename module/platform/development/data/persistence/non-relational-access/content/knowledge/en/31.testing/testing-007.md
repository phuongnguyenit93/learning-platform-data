# Concurrency Testing to Detect Lost Updates or Duplicate Writes

## 1. Two Requests Both Succeed, Yet the Final State Is Still Wrong

A Java application updates the scan count of a shipment parcel. Two concurrent HTTP requests both read `scanCount=7`, add one, and save `8`. Both API calls may return success, yet the business expectation is `9`.

```text
Initial state: scanCount = 7

Request A                   Request B
---------                   ---------
READ 7                      READ 7
calculate 8                 calculate 8
WRITE 8                     WRITE 8

Final state: 8
Expected: 9
=> Lost update
```

Another failure: the same `payment-confirmed:E450` message is processed twice by consumers after a timeout. Both workers check "record does not exist yet," then both add an amount to total revenue. The primary record key may not duplicate, yet **the business effect executed twice**.

This lesson, **"Concurrency Testing to Detect Lost Updates or Duplicate Writes,"** belongs to the **Testing** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. The module examines Java applications accessing NoSQL across document, key-value, wide-column, and graph models using MongoDB, Redis, Cassandra, and Neo4j, while evaluating indexes, consistency, transactions, scaling, and error handling.

The goal is not merely getting a test to pass several times. The goal is producing **repeatable evidence** that every data access path satisfies its invariants under contention, crashes, retries, and uncertain network communication.

**After this lesson, you can:**

1. Distinguish lost updates, duplicate inserts, duplicate effects, write skew, stale reads, and unknown write outcomes.
2. Write testable invariants for balances, versions, unique business keys, and idempotency receipts.
3. Force controlled interleavings using `CountDownLatch`/`CyclicBarrier` to reproduce races.
4. Understand how `synchronized`, `AtomicInteger`, transactions, optimistic locking, CAS, and unique constraints protect **different scopes**.
5. Test MongoDB atomic document updates/conditional versions, Redis `WATCH`/`MULTI`/Lua, Cassandra `IF NOT EXISTS` LWT, and Neo4j uniqueness/transaction locking.
6. Test unknown outcomes when the server commits but the client loses the ACK; avoid non-idempotent retries.
7. Test message duplicates, reordering, lease expiry, concurrent consumers, and cross-store projections.
8. Design stress/fault-injection matrices, measuring correctness alongside latency/throughput.
9. Build runbooks, checklists, and test evidence to catch regressions before release.

**Core rule:** never use the count of HTTP `200` responses as proof of correct data; inspect **final state and applied effect history** against defined invariants.

## 2. Concurrency Defects Often Conflated Under One Name

| Phenomenon | Example | Broken invariant |
| --- | --- | --- |
| **Lost update** | A and B both read version 3 then write version 4 | Two valid updates accepted, yet only one reflected |
| **Duplicate insert** | Two `find-then-insert` calls create two nodes/records with same business ID | One business key maps to multiple entities |
| **Duplicate effect** | Retry of event E450 runs `INCR` twice | One `operationId` applied more than once |
| **Write skew** | Two transactions read the same set then update two different rows | Cross-row invariant broken despite not overwriting the same row |
| **Dirty/non-repeatable read** | Reading data before transaction completes or reading inconsistent points in time | Read semantics violate contract |
| **Stale read** | Replica/cache returns version 8 when version 9 is expected | Freshness / read-your-writes not met |
| **Reordering** | Event v19 applied before v18, v18 overwrites backward | Final version not monotonic |
| **Check-then-act race** | `exists()` returns false for A and B, then both `create()` | Missing atomic check-and-create |
| **Unknown outcome** | Write committed yet ACK lost | Retry may duplicate effect |
| **Split-brain worker** | Lease expired, old worker still writes alongside new worker | Fencing/ownership violated |
| **Partial batch** | 97/100 writes succeed, checkpoint skips past failed items | Data lost upon resume |
| **Read-modify-write across two stores** | MongoDB update succeeds, Redis update fails | Projection/cross-store fails to converge |

**Not every failure in the table above comes from database isolation.** A unique constraint can block duplicate documents, yet cannot stop two requests from sending duplicate emails; an atomic `INCR` avoids losing counts across two threads, yet still adds **twice for the same event**.

### 2.1. The Unit of Testing Is the Business Effect

For each feature, formulate questions like:
- Do two `increment` commands with **different operation IDs** increment twice?
- Do two commands with the **same operation ID** apply only once?
- Do two concurrent creates for `(tenantId, shipmentId)` produce exactly one entity?
- Does a version 18 update arriving after version 19 regress state?
- If Java receives a timeout, can the outcome be verified from the database/receipt?
- When a worker loses its lease, can it still advance checkpoints or overwrite data?

Never conflate **"each call received one response"** with **"each business intent had exactly one effect"**.

## 3. Define Invariants Before Launching Multiple Threads

A concurrency test is valuable only if its expected state is independent of thread scheduling order.

### 3.1. Counter Invariants

Given `N` valid increment tasks, **each with a distinct operation ID**, starting from `C0`:

\[
C_{\mathrm{final}} = C_0 + N
\]

With retries of those exact same IDs, regardless of attempt count:

\[
C_{\mathrm{final}} = C_0 + |\mathrm{distinctAcceptedOperationIds}|
\]

The first equality catches lost updates; the second equality catches duplicate effects.

### 3.2. Uniqueness Invariants

```text
For all tenantId, shipmentId:
count(businessEntity with tenantId, shipmentId) <= 1

For all jobId, eventId, effectType:
count(applied business effect) <= 1
```

If two clients submit the **same idempotency key with different payloads**, the API must return a conflict or follow a defined policy; never silently treat differing payloads as a valid duplicate.

### 3.3. Version Invariants

```text
Current sourceVersion = 19
Incoming event version = 18
Result must not regress to 18.

Two requests read version=18, both submit version=19:
at most one compare-and-set succeeds;
the loser must reload/reconcile/retry from fresh state.
```

Do not test only that `version` increments—payload can still regress if `version` and `value` are not updated **within the same atomic boundary**.

### 3.4. Cross-Entity Invariants

For example, when transferring 10 credits from A to B:

\[
\mathrm{balance}(A) + \mathrm{balance}(B) = \mathrm{constant}
\]

If A and B live in two stores without a shared transaction, design sagas/outbox/ledgers/receipts and convergence criteria rather than assuming a parallel test can conjure cross-store ACID.

### 3.5. Liveness Differs from Safety

- **Safety:** no lost updates, no duplicate effects, no version regressions.
- **Liveness:** requests finish, retries are bounded, no deadlocks, queues do not explode, and the system keeps progressing after failover.

A `synchronized` lock wrapping the entire service can keep a test free of lost data while still deadlocking, starving, or severely throttling throughput. Test **both**, never trading correctness for infinite test hangs.

## 4. Operation Histories and Linearization Points

To evaluate an operation as atomic, determine whether **it can be treated as taking effect at a single point between invocation and response**, per the contract under test.

```text
A: invoke increment -------- response success
B:     invoke increment ----- response success

Overlap exists: the system may choose order A-then-B or B-then-A,
but once both distinct increments succeed, the net change must be +2.
```

**Linearizability** is stronger than mere "replicas eventually converge." A Redis primary command or MongoDB single-document atomic update is atomic within its documented scope; reads from a secondary under different read preferences/consistencies may not satisfy the same observation timing guarantees.

To check linearizability of a business API:
1. Record **invocation/response timestamps** for every operation.
2. Record key, `operationId`, expected version, and returned outcome.
3. Record operations with **unknown outcomes** separately, never assuming failure.
4. Define the business object's sequential specification.
5. Check whether a valid sequential ordering exists consistent with real-time precedence and observed states.

Never treat every `onError` callback as definitive failure; if a write times out after sending, preserve **`UNKNOWN`** or inspect the receipt.

### 4.1. Illustrative History Table

| Operation | Request | Outcome | Post-check state |
| --- | --- | --- | --- |
| op-A | increment counter | ACK success | Counter increased by 1 |
| op-B | increment counter | ACK success | Counter increased by 1 more |
| op-B retry same ID | increment counter | Duplicate/no-op ACK | Counter unchanged |
| op-C | increment counter | Timeout after send | Must query receipt/reconcile; inconclusive |
| op-D | set version 19 | ACK success | Version 19 and payload 19 |
| op-E | set version 18 | Stale/reject | Remains version 19 |

A history where `op-A` and `op-B` both ACKed yet the counter increased by only 1 is an unmistakable bug, regardless of wall-clock ordering.

## 5. Why "Running 100 Threads" Does Not Prove a Race Was Exercised

The OS scheduler, JIT, network latency, and connection pools can inadvertently serialize operations. A test like:

```java
IntStream.range(0, 100)
    .parallel()
    .forEach(i -> repository.increment("S-101"));
```

can **always pass** on a developer laptop, even though a real race exists whenever two requests read the same version. Likewise, `Thread.sleep(50)` does not guarantee two threads finished reading together.

Two complementary test classes exist:

- **Deterministic interleaving:** place latches/barriers/failpoints at chosen spots, forcing two operations to observe the same state before writing. Reproduces a specific bug reliably.
- **Stress/soak/property-based:** vary keys, workers, random schedules, faults, and versions; uncovers unforeseen interactions. Probabilistic by nature—passing 10,000 runs cannot prove zero races remain.

### 5.1. Distinguish Java Memory Races from Database Races

`AtomicInteger.incrementAndGet()` works inside one JVM yet **does not coordinate multiple pods** writing to MongoDB. A Java mutex does not protect separate processes, tenants, or asynchronous consumers. The database needs atomic operations, constraints, or CAS at the appropriate data scope.

Conversely, if a test stubs the repository with a non-thread-safe `HashMap`, it catches bugs in the fake test double **rather than MongoDB**. Keep unit models separate from real-server integration tests.

### 5.2. Control Points to Reproduce Races

```mermaid
sequenceDiagram
    participant T1 as Thread A
    participant T2 as Thread B
    participant DB as Repository
    T1->>DB: read current=7
    T2->>DB: read current=7
    Note over T1,T2: Barrier: both reads must complete
    T1->>DB: write 8
    T2->>DB: write 8
    Note over DB: Final 8 while two unique updates were accepted
```

Placing a barrier **after read, before write** reproduces lost updates far more reliably than 1,000 uncontrolled attempts.

## 6. Java 17 and JUnit 5: Controlled Lost-Update Test

The next example is an **intentionally buggy unit model** illustrating a read-modify-write race; it does not use MongoDB or Redis. Never carry this broken implementation into production.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.BrokenBarrierException;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import org.junit.jupiter.api.Test;

final class DeterministicLostUpdateTest {

    static final class BrokenCounter {
        private volatile int value = 7;
        private final CyclicBarrier bothRead =
            new CyclicBarrier(2);

        void incrementWrongly()
                throws InterruptedException,
                       BrokenBarrierException,
                       TimeoutException {
            int snapshot = value;       // both read 7
            bothRead.await(3, TimeUnit.SECONDS);
            value = snapshot + 1;       // both write 8
        }

        int get() {
            return value;
        }
    }

    @Test
    void demonstratesTheLostUpdateInterleaving()
            throws Exception {
        BrokenCounter counter = new BrokenCounter();
        ExecutorService pool =
            Executors.newFixedThreadPool(2);

        try {
            Future<?> a = pool.submit(() -> {
                counter.incrementWrongly();
                return null;
            });
            Future<?> b = pool.submit(() -> {
                counter.incrementWrongly();
                return null;
            });

            a.get(5, TimeUnit.SECONDS);
            b.get(5, TimeUnit.SECONDS);

            // This intentionally asserts the broken behavior
            // as evidence of the forced interleaving.
            assertEquals(8, counter.get());
            assertNotEquals(9, counter.get());
        } finally {
            pool.shutdownNow();
            assertTrue(
                pool.awaitTermination(5, TimeUnit.SECONDS)
            );
        }
    }
}
```

The `Future.get(timeout)` calls prevent the test from hanging forever; `CyclicBarrier.await(timeout)` turns deadlocks or scheduling stalls into explicit test failures. Never use `assertEquals(8)` as a production business expectation: this is a **negative demonstration** proving the bug. The test for the fix expects **9**.

### 6.1. Switching to Atomic Increment Inside the Same JVM

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

final class LocalAtomicIncrementTest {
    @Test
    void countsTwoDistinctConcurrentOperations()
            throws Exception {
        AtomicInteger counter = new AtomicInteger(7);
        CyclicBarrier start = new CyclicBarrier(2);
        ExecutorService pool =
            Executors.newFixedThreadPool(2);

        try {
            Callable<Integer> task = () -> {
                start.await(3, TimeUnit.SECONDS);
                return counter.incrementAndGet();
            };
            Future<Integer> a = pool.submit(task);
            Future<Integer> b = pool.submit(task);

            a.get(5, TimeUnit.SECONDS);
            b.get(5, TimeUnit.SECONDS);

            assertEquals(9, counter.get());
        } finally {
            pool.shutdownNow();
            assertTrue(
                pool.awaitTermination(5, TimeUnit.SECONDS)
            );
        }
    }
}
```

`AtomicInteger` provides atomicity **within one JVM**, never replacing MongoDB `$inc`, Redis `INCR`, Cassandra LWT, or Neo4j locks across multiple instances. Production tests must use real drivers and verify postconditions from a store with appropriate consistency.

## 7. Testing Uniqueness and Duplicate Effects Are Two Separate Problems

Suppose two requests concurrently create an order:

```text
Request A: exists(tenant=SHOP-A, id=S-101)? false
Request B: exists(tenant=SHOP-A, id=S-101)? false
Request A: insert S-101
Request B: insert S-101
```

Without a **unique constraint** on the business key, both can create records. Even if Java checks `exists` before `insert`, `exists` and `insert` are two separate, non-atomic steps.

Typical solutions are:
- **Unique constraint/index** at the database, scoped properly to `(tenantId, shipmentId)`.
- Database **insert-if-absent/conditional create**.
- Treating duplicate-key/conflict as a defined outcome, never silently treating a differing payload as the same entity.
- For event processing, also using a **stable `operationId`** and receipt to protect **business effects**, not just entity existence.

### 7.1. Exactly One Entity Does Not Prove Credit Was Added Only Once

```text
Both requests call INSERT IF NOT EXISTS(order S-101)
Only one order document remains.

But both requests already called:
  metricsCounter.INCR()
  ledger.addAmount()
  emailService.send()
=> Duplicate effects still possible.
```

To achieve single-execution effects, place **receipt/guard and side effects inside the same atomic boundary where feasible**, or design idempotency at every receiving system. A unique index in MongoDB does not create an atomic transaction with Redis or an email provider.

### 7.2. Tests Should Intentionally Submit the Same ID with Different Payloads

If two requests reuse the same `idempotencyKey` with different amounts, the system must return a conflict instead of unconditionally saying "already processed." Good evidence includes:
1. A receipt carrying a payload digest or business-intent fingerprint.
2. Only one effect applied on matching key/same payload.
3. Rejection/alert on same key/different payload.
4. Receipt retention lasting long enough to cover the entire retry/replay window.

**Never use request timestamps as idempotency IDs** if retries generate fresh timestamps; retries must keep **the exact original ID**.


## 8. MongoDB: Single-Document Atomic Updates and Lost-Update Tests

MongoDB guarantees write operations are **atomic at the single-document level** under the command's filter conditions. For counter fields, the key difference between two approaches is:

```javascript
// Lost-update risk if two clients both read count=7:
const doc = db.scan_counts.findOne({ _id: "SHOP-A:S-101" });
db.scan_counts.updateOne(
  { _id: doc._id },
  { $set: { count: doc.count + 1 } }
);

// Atomic increment executed by MongoDB on the document:
db.scan_counts.updateOne(
  { _id: "SHOP-A:S-101" },
  { $inc: { count: 1 } }
);
```

If two `$inc` commands succeed on the same document, both increments are reflected. Yet if the same event E450 is delivered **twice**, two `$inc`s also increment **twice**: that gives atomicity, **not idempotency**.

### 8.1. Java MongoDB Sync Driver: CAS Based on `sourceVersion`

For versioned state, condition the update on the current version. Only one writer wins when both read `version=7`:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;

import org.bson.Document;

final class VersionedMongoShipmentRepository {
    private final MongoCollection<Document> shipments;

    VersionedMongoShipmentRepository(
        MongoCollection<Document> shipments
    ) {
        this.shipments = shipments;
    }

    boolean updateIfVersion(
        String tenantId,
        String shipmentId,
        long expectedVersion,
        String newStatus
    ) {
        UpdateResult result = shipments.updateOne(
            Filters.and(
                Filters.eq("tenantId", tenantId),
                Filters.eq("shipmentId", shipmentId),
                Filters.eq("version", expectedVersion)
            ),
            Updates.combine(
                Updates.set("status", newStatus),
                Updates.inc("version", 1L)
            )
        );

        return result.getMatchedCount() == 1L;
    }
}
```

Assumes the collection has a unique index `(tenantId, shipmentId)` and the document already exists. `matchedCount=0` does not mean the database errored: either the object does not exist or another writer already incremented the version. The caller must distinguish **not found**, **conflict**, and **I/O error**, reload state, and decide whether to retry the business operation.

Never do this:
1. `findOne` reads version 7.
2. `updateOne` filters only by `shipmentId`, setting status and version 8.
3. Both writers observe `modifiedCount=1` and report success.

Without expected version in the filter, both updates can overwrite each other even though each `updateOne` is individually atomic.

### 8.2. Creating Two Writers Contending on Version

```text
Initial MongoDB document:
  (_id=S-101, version=7, status=CREATED)

Thread A: reads version=7, proposes IN_TRANSIT
Thread B: reads version=7, proposes CANCELLED
Barrier: both reads complete

Thread A and Thread B submit:
  updateOne(filter version=7, set status, inc version)

Expected:
  exactly one matchedCount=1
  exactly one matchedCount=0
  final version=8
  final status is winner's value
  no silent overwrite
```

This tests **optimistic concurrency conflict**, not which business status takes precedence. If the business requires `CANCELLED` to override `IN_TRANSIT`, define state-transition rules and guard commands by state/version rather than relying on thread scheduling.

### 8.3. Preventing Duplicate Inserts with a Unique Index

```javascript
db.shipments.createIndex(
  { tenantId: 1, shipmentId: 1 },
  { unique: true }
);
```

Have 50 clients concurrently insert `(SHOP-A,S-101)` into an empty collection. When the index exists and requests share the business key, many clients may receive duplicate-key/conflict errors, yet only one valid document is created.

**Do not** test by calling `exists()` before inserting, and never use an indexless collection to evaluate uniqueness. Run tests with production-matching schemas/indexes; verify the index finished building **before** dispatching concurrent requests.

When using `upsert=true`, the filter must be backed by a matching unique index. Otherwise, concurrent upserts can create multiple documents matching the same business predicate; MongoDB recommends unique indexes on identifying fields to prevent multiple upserts.

### 8.4. MongoDB Test Code Using Live Collections Must Isolate Resources

An integration test needs:
- Separate test database/collection/tenant names and fixed-key fixtures.
- Fixture clearing/seeding **before** starting tasks, avoiding `@BeforeEach` collisions across two test classes.
- A shared `MongoClient` (thread-safe per driver contract); do not create a new client per worker.
- Writes acknowledged under the chosen write concern.
- After tasks finish, reading from a source with appropriate consistency/read preference to assert final state.
- On command timeout, never assume the operation failed; re-read version/receipt and record `UNKNOWN` if unresolved.
- Clean up test data only after all tasks stop; never delete while concurrent reads/writes are still running.

### 8.5. Multi-Document Transactions Have Distinct Scopes

If an operation must modify two documents, single-document atomicity is insufficient. MongoDB supports multi-document transactions under appropriate deployments/configs; however:
- Transaction callbacks may retry on transient errors.
- Commits can have **unknown outcomes** when ACKs are lost.
- Long transactions add overhead, lock/write conflicts, and timeouts.
- Never invoke external email/Redis/Neo4j calls inside a retriable callback without idempotency.
- A MongoDB transaction does not make a write in Cassandra or Neo4j atomic.

Tests should inject failpoints before/after commit and assert invariants on both documents, rather than merely checking that `transaction()` was called.

## 9. MongoDB: Duplicate Event Writes and Idempotency Receipts

A `$inc` on `scanCount` prevents lost updates, yet does not protect against duplicate events:

```text
Event E450 delivered twice:
  MongoDB $inc scanCount by 1
  MongoDB $inc scanCount by 1

Final count is increased by 2
=> atomic increments, but duplicate business effect
```

One pattern places **unique event ID + effect + receipt inside one atomic boundary**:
- If the counter lives in the **same document** with a bounded set of IDs, an appropriate atomic conditional update can work, but **never** store an unboundedly growing array of operation IDs in a document.
- If using separate ledger and counter collections in MongoDB, you may need a transaction spanning both receipt and aggregate update, or redesign counting from an immutable ledger rather than mutating a counter.
- If the effect resides in Redis/Neo4j, a MongoDB receipt does not provide atomicity for that target. You need target-side idempotency, outbox, and reconciliation.

### 9.1. Testing Two Concurrent Requests with the Same Operation ID

```text
Input:
  operationId=E450
  payloadDigest=H1
  2 concurrent consumers (A,B)

Expected:
  at most one durable receipt for E450
  effect count for E450 = 1
  both clients receive consistent success/duplicate/conflict policy

Additional:
  operationId=E450 but payloadDigest=H2 != H1
  must be rejected or classified as conflict
```

Asserting only total `scanCount=1` without a receipt might pass by luck on one run while failing to prove safety on future replays. Retain receipts **longer than the maximum event replay horizon**, or use a permanent ledger if business rules require it.

### 9.2. Ordered vs. Unordered Bulk Writes Under Concurrent Clients

MongoDB `bulkWrite` can be ordered or unordered; unordered suits independent operations yet **does not preserve business-state update ordering**. In tests:
1. Submit events v18 and v19 close together.
2. Execute unordered bulk writes for the same ID.
3. Assert final state does not regress to v18 after v19 was applied.
4. Without a version guard, the test can fail depending on interleaving.
5. On partial `bulkWrite` failures, inspect every operation/result rather than treating the whole batch as atomic.

When a batch times out after partial writes with incomplete ACKs, retry with the **same deterministic IDs/versions** rather than blindly incrementing twice.

## 10. Redis: `GET` Then `SET` Can Lose Updates; `INCR` Is Atomic

Two clients concurrently increment a Redis counter:

```redis
GET scan:SHOP-A:S-101        # both clients receive 7
SET scan:SHOP-A:S-101 8      # A
SET scan:SHOP-A:S-101 8      # B
```

Final value is 8—one update lost.

If instead using:

```redis
INCR scan:SHOP-A:S-101       # A
INCR scan:SHOP-A:S-101       # B
```

Two `INCR` commands on the same Redis primary execute as two atomic commands; when both are accepted, the counter increases by two.

**However**, if A and B are two deliveries of the **same message**, `INCR` still increments twice. That is where testing `INCR` under contention alone falls short.

### 10.1. `WATCH`/`MULTI`/`EXEC` for Optimistic Locking

```redis
WATCH scan:SHOP-A:S-101
GET scan:SHOP-A:S-101
MULTI
SET scan:SHOP-A:S-101 8
EXEC
```

If another client modifies the watched key before `EXEC`, Redis aborts the transaction per optimistic locking semantics. The Java worker must detect the aborted `EXEC` and:
1. Discard/clean up any transaction state on the connection.
2. Re-read the value.
3. Recompute the update.
4. Perform a bounded retry with backoff/jitter.

Never treat an aborted `EXEC` as a successful update. `WATCH` is bound to a **connection context**, so test with real independent client connections across workers; never simulate two clients sharing one transaction-scoped connection.

### 10.2. `MULTI/EXEC` Is Not SQL Rollback

Redis transactions execute queued commands sequentially without other clients interleaving; however, **a runtime error on one command does not roll back other commands already executed in `EXEC`**. Therefore:
- Test both command errors and network disconnects.
- Validate inputs/types before mutation.
- Do not confuse Redis pipelines with `MULTI/EXEC`.
- `WATCH` CAS applies only to watched keys and the relevant Redis node/slot.
- Redis replication/persistence/failover carries its own durability semantics; never infer zero cross-node RPO from `EXEC` success.

### 10.3. Optimistic Concurrency Tests Must Have Another Client Mutate the Watched Key

Scenario:
1. A calls `WATCH key` and reads 7.
2. B calls `INCR key`, raising it to 8.
3. A calls `MULTI`, `SET key 8`, `EXEC`.
4. A must observe an abort and must not overwrite B's change.

After aborting, A safely retries by reading 8 and writing 9 when two increments with **distinct IDs** are valid.

If a client calls `GET` then `MULTI/EXEC` **without `WATCH`**, the read-modify-write logic can still overwrite using a stale value.

## 11. Redis Lua: Atomic Check-and-Apply for a Single Event

A pattern creating a receipt and incrementing a counter within the **same Redis instance/cluster slot** can use Lua; Java invokes the script with validated keys and arguments.

```lua
-- KEYS[1]: receipt key for the stable operation ID
-- KEYS[2]: counter key for the business entity
-- ARGV[1]: digest of the business intent
-- ARGV[2]: receipt retention in milliseconds

local existing = redis.call('GET', KEYS[1])
if existing then
  if existing == ARGV[1] then
    return {0, 'DUPLICATE'}
  else
    return {-1, 'PAYLOAD_CONFLICT'}
  end
end

-- Precheck types before mutating; Redis scripts do not
-- provide SQL-style rollback after runtime command errors.
local t = redis.call('TYPE', KEYS[2]).ok
if t ~= 'string' and t ~= 'none' then
  return {-2, 'WRONG_TYPE'}
end

redis.call('INCR', KEYS[2])
redis.call('SET', KEYS[1], ARGV[1], 'PX', ARGV[2])

return {1, 'APPLIED'}
```

**Points to clarify:**
- A Lua script executes atomically relative to other commands on that Redis server/script execution; however, there is no transaction rollback for runtime errors mid-script.
- Keys in Redis Cluster must reside in the **same hash slot**. For instance, `receipt:{S-101}:E450` and `counter:{S-101}` share the same hash tag.
- Receipt TTL must exceed the **maximum retry/replay horizon**; if the receipt expires while an old event can still replay, the counter can double-increment.
- In production, validate that `ARGV[2]` is a valid TTL and `KEYS[2]` holds an integer string **before** mutating, including integer overflow bounds.
- If Redis loses data on failover per its durability/replication policy, a receipt ACK may be lost despite an applied effect or vice versa under the failure model; tests must enforce an explicit RPO contract.
- Never use this script for a payment ledger if Redis persistence/retention fails your durability requirements; use an authoritative ledger or dedicated idempotency store.

### 11.1. Lua Idempotency Test Matrix

| Input | Expected |
| --- | --- |
| Single event E450 | Counter +1, receipt exists |
| Two concurrent E450 with digest H1 | Exactly one `APPLIED`, others `DUPLICATE` |
| E450 H1 and E450 H2 | One applied, one receives `PAYLOAD_CONFLICT` |
| E450 and E451 distinct IDs | Counter +2 |
| Receipt expired by TTL then E450 replayed | **Test exposes duplicate risk**; extend retention or change design |
| Counter contains non-integer | Script must fail/return error before corrupting state |
| Concurrent retries + Redis failover | Do not claim exactly-once from single-node results |
| Redis Cluster cross-slot keys | Script rejected or client must fix key design |

### 11.2. Separate `SET NX` Followed by Separate `INCR` Is Insufficient

```text
SET receipt:E450 1 NX -> SUCCESS
CRASH
INCR counter never executes

Retry sees receipt exists -> skips increment
=> Effect permanently lost
```

Without a shared atomic boundary for receipt and effect, a crash window remains. Across separate stores, use outbox, at-least-once delivery, per-sink idempotency, and reconciliation rather than promising global exactly-once.


## 12. Cassandra: `IF NOT EXISTS` and `IF version` Differ from Plain Inserts

Cassandra `INSERT` on an existing primary key normally has **upsert** semantics; it does not raise a duplicate-key error like inserting against a unique index in MongoDB.

```sql
CREATE TABLE processed_operations (
    tenant_id text,
    operation_id text,
    payload_digest text,
    PRIMARY KEY ((tenant_id, operation_id))
);
```

Conditional receipt creation:

```sql
INSERT INTO processed_operations (
    tenant_id, operation_id, payload_digest
)
VALUES (?, ?, ?)
IF NOT EXISTS;
```

`IF NOT EXISTS` uses a **lightweight transaction (LWT)**/Paxos to enforce the condition. It carries substantial overhead compared to normal writes. With 20 consumers racing to create the same primary key, assuming calls complete with deterministic responses, tests expect **one conditional insert applied** and the rest returning `[applied]=false`.

### 12.1. Java Cassandra Driver 4.x: Reading the `[applied]` Flag

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

final class CassandraOperationReceipt {
    private final CqlSession session;
    private final PreparedStatement insertIfAbsent;

    CassandraOperationReceipt(CqlSession session) {
        this.session = session;
        this.insertIfAbsent = session.prepare("""
            INSERT INTO processed_operations (
                tenant_id, operation_id, payload_digest
            )
            VALUES (?, ?, ?)
            IF NOT EXISTS
            """);
    }

    boolean claimOnce(
        String tenantId,
        String operationId,
        String payloadDigest
    ) {
        ResultSet result = session.execute(
            insertIfAbsent.bind(
                tenantId, operationId, payloadDigest
            )
        );
        Row row = result.one();
        if (row == null) {
            throw new IllegalStateException(
                "Missing LWT result"
            );
        }
        return row.getBoolean("[applied]");
    }
}
```

**This is only a receipt claim**, not an exactly-once business effect if the effect runs in another write or system. If the receipt commits and the worker dies before incrementing an aggregate, a retry seeing `[applied]=false` and skipping **loses the effect permanently**. Use a shared atomic boundary where possible, a `PENDING/APPLIED` state machine with recovery, or a reconcilable ledger/outbox.

### 12.2. Optimistic Updates by Version

```sql
UPDATE shipment_states
SET status = ?, version = ?
WHERE tenant_id = ?
  AND shipment_id = ?
IF version = ?;
```

Two clients both read `version=7` and attempt to write `version=8`: only one conditional update meeting the condition applies. The loser gets `[applied]=false` and must classify stale/conflict.

However:
- Version and payload must live in the **same conditional mutation**.
- Consistency level, serial consistency, topology, timeouts, and retry policy must be tested per contract.
- LWT is expensive; do not apply it indiscriminately to every event.
- `IF version=?` does not replace a unique `operationId` when the same event retries.
- Cassandra's regular last-write-wins timestamps do not automatically enforce monotonic business versions.

### 12.3. Cassandra Counters and Duplicate Delivery

```sql
UPDATE counters_by_shipment
SET scan_count = scan_count + 1
WHERE tenant_id = ?
  AND shipment_id = ?;
```

Cassandra counters have special semantics: network timeouts and retries can cause **double increments** if the first command applied. You cannot merely run `IF NOT EXISTS` on another table and claim the counter is atomic with the receipt. For exact results, prefer an immutable event ledger with unique operation identity and reconcilable projections, or another verified business design.

### 12.4. `BATCH` Does Not Fix Lost Updates

CQL `BATCH` has specific mutation semantics—not SQL transactions for arbitrary reads/writes or multi-partition rollback. Multi-partition logged batches add batchlog/coordinator overhead and never provide idempotency across MongoDB/Redis/Neo4j.

When the goal is "create one receipt for a single primary key," test LWT/conditional mutations on that key rather than stuffing inserts into a giant batch.

### 12.5. Distinguishing Conflicts from Unknown Outcomes

When LWT returns `[applied]=false`, that is a valid response indicating conflict. If the client times out **after sending**, the outcome is unknown; read the receipt at an appropriate consistency level, compare payload digests, and keep the original operation ID. Never generate a new ID merely because the ACK was lost.

## 13. Neo4j: `MERGE`, Unique Constraints, and Update Locks Have Different Scopes

Creating a node with business identity requires a constraint:

```cypher
CREATE CONSTRAINT shipment_business_identity IF NOT EXISTS
FOR (s:Shipment)
REQUIRE (s.tenantId, s.shipmentId) IS UNIQUE;
```

```cypher
MERGE (s:Shipment {
    tenantId: $tenantId,
    shipmentId: $shipmentId
})
ON CREATE SET
    s.status = $initialStatus,
    s.sourceVersion = $sourceVersion
RETURN s.shipmentId AS shipmentId,
       s.sourceVersion AS version;
```

Have two concurrent transactions create `(tenantId, shipmentId)`; assert **exactly one node** exists at the end. If two requests share an ID with differing payloads, enforce a conflict/digest check rather than assuming identical intent.

### 13.1. `MERGE` Node Differs from `MERGE` Relationship

```cypher
MATCH (s:Shipment {
    tenantId: $tenantId,
    shipmentId: $shipmentId
})
MATCH (h:Hub {
    tenantId: $tenantId,
    hubId: $hubId
})
MERGE (s)-[:CURRENT_AT]->(h);
```

Neo4j takes locks when `MERGE`ing relationships between **already-bound endpoints**, yet you must still enforce domain cardinality. If a shipment may have **at most one `CURRENT_AT` hub**, `MERGE`ing a relationship to a new hub **does not delete the old edge**. You need a replace-relationship operation guarded by a transaction/version check, tested by two writers picking two hubs concurrently.

Use controlled business keys rather than internal `elementId`s as durable business identifiers across restores/migrations.

### 13.2. Lost Updates Also Depend on Cypher Query Shape

Per Neo4j's concurrent data access documentation, for direct property read dependencies, Cypher can acquire a write lock before reading the property to increment it:

```cypher
MATCH (s:Shipment {
    tenantId: $tenantId,
    shipmentId: $shipmentId
})
SET s.scanCount = s.scanCount + 1
RETURN s.scanCount;
```

This differs from two independent Java requests reading 7 then writing 8:

```text
A reads scanCount=7
B reads scanCount=7
A sets scanCount=8
B sets scanCount=8
=> lost update
```

Do not assume adding `WHERE s.sourceVersion=$expected` to **any** Cypher query creates strong CAS: examine locks and predicate evaluation timing in your real query plan and Neo4j version. When versioned updates are needed, design an explicit lock-before-check protocol or verified transaction/CAS with **integration tests using two real sessions**.

### 13.3. Managed Transaction Callbacks Can Be Retried

Neo4j Java Driver's `Session.executeRead()/executeWrite()` can retry callbacks on supported transient errors. Therefore:
- Never invoke external payments/emails or non-idempotent Redis `INCR` inside callbacks.
- Writes inside callbacks must remain safe if the callback reruns per transaction semantics.
- Bound attempts and deadlines, and monitor deadlocks/lock contention.
- On commit timeout, never assume the transaction definitely did not commit; reconcile receipts/versions.
- If a callback generates a fresh operation ID on every run, a retry can be mistaken for a new business action.

### 13.4. Check Relationships, Not Just Node Counts

Seeing `count(:Shipment)=1` is insufficient:
- Two `CURRENT_AT` edges pointing to two hubs could exist.
- A hub could belong to a different tenant.
- Node `sourceVersion` could be v19 while edges remain from v18.
- A retried event could have created an unguarded duplicate path/edge.
- Node constraints do not replace relationship domain cardinality rules.

Tests must verify expected adjacency, scoped identities, relationship versions, and absence of orphan relationships.


## 14. Simulating Lost ACK After Commit: Testing Unknown Outcomes Too

A connection can drop **after the database commits** yet before the client receives an ACK:

```mermaid
sequenceDiagram
    participant C as Java Client
    participant DB as NoSQL Store
    C->>DB: Apply operationId E450
    DB->>DB: Commit effect E450
    DB--xC: ACK lost / timeout
    Note over C: Outcome UNKNOWN
    C->>DB: Retry same operationId E450
    DB-->>C: Already applied / idempotent success
    C->>DB: Read receipt/version to verify
```

If the retry generates a different operation ID, the server treats it as a **new business intent**. If the sink simply runs `INCR` without using the ID as a guard, preserving the same ID on the request is still insufficient.

### 14.1. Test Double Simulating Commit Followed by Lost ACK

```java
import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import java.util.HashSet;
import java.util.Set;
import org.junit.jupiter.api.Test;

final class LostAckAfterCommitTest {

    // In-memory unit model: synchronized represents
    // one artificial atomic boundary inside this JVM.
    // It does NOT implement a distributed transaction.
    static final class ReceiptModel {
        private final Set<String> applied = new HashSet<>();
        private int effectCount;
        private boolean dropFirstAck = true;

        synchronized void apply(String operationId)
                throws IOException {
            if (applied.add(operationId)) {
                effectCount++;
            }

            // Commit already happened in this model;
            // the response is lost on the first call.
            if (dropFirstAck) {
                dropFirstAck = false;
                throw new IOException("Simulated lost ACK");
            }
        }

        synchronized int count() {
            return effectCount;
        }

        synchronized boolean hasReceipt(String id) {
            return applied.contains(id);
        }
    }

    @Test
    void retryUsesSameIdAndDoesNotRepeatEffect()
            throws Exception {
        ReceiptModel model = new ReceiptModel();

        assertThrows(
            IOException.class,
            () -> model.apply("E450")
        );

        // Client saw an error, but the effect is present.
        assertTrue(model.hasReceipt("E450"));
        assertEquals(1, model.count());

        model.apply("E450");
        assertEquals(1, model.count());
    }
}
```

This is a **unit model**; it does not prove Cassandra/Redis/Neo4j make receipts atomic with effects. Production implementations need a mechanism aligned with the target database, or reconciliation/outbox to cover crash windows. Integration tests must inject a failpoint at the adapter/proxy **after commit** and inspect real state.

### 14.2. Fault-Injection Locations That Must Be Distinguished

| Injection location | Did effect occur? | Recovery action |
| --- | --- | --- |
| Before sending command | Definitely not if adapter has proof | Budgeted retry |
| After send, before ACK | **UNKNOWN** | Same ID + receipt/readback |
| After sink ACK, before checkpoint | Effect occurred, checkpoint stale | Idempotent replay |
| After durable checkpoint ACK | Effect + checkpoint confirmed | Resume after checkpoint |
| After lease loss, old worker still running | Stale write possible | Sink-side fencing/version guard |

Never equate `Future.cancel()`, Reactor cancellation, or HTTP disconnect with database rollback.

## 15. Cross-Store Synchronization: Test Replay, Reordering, and Projection Lag

A shipment update workflow includes:
1. MongoDB writes authoritative state.
2. Outbox/Change Stream delivers events to consumers.
3. Redis invalidates/refills cache.
4. Neo4j updates graph relationships.
5. Cassandra appends event history.

If MongoDB succeeds while Redis fails, that is projection lag needing recovery—**not necessarily a lost update in MongoDB**.

Tests separate:
- **Local atomicity:** MongoDB/Redis/Cassandra/Neo4j mutations behave properly within each store.
- **Event delivery:** do consumers replay after crashes?
- **Idempotency:** duplicate event IDs do not create duplicate effects.
- **Ordering:** v18 arriving after v19 does not regress state.
- **Convergence:** sinks catch up to the source watermark within SLO.
- **Safety across retries:** callbacks and network failures never duplicate effects.
- **Isolation:** a Tenant A event never creates Tenant B records.
- **Reconciliation:** stream gaps/retention loss are never hidden.

### 15.1. Transactional Outbox and Crash Points

Inside a MongoDB transaction (when supported by deployment), you can write the source update together with an outbox event. Consumers read the outbox and deliver to targets **at-least-once**.

```text
MongoDB transaction:
  shipment S-101 status=DELIVERED v18
  outbox event E18

Consumer A:
  takes E18
  Neo4j applies graph effect
  crashes before outbox ACK

Consumer B:
  retries E18
  Neo4j must no-op / recognize version 18

Expected:
  a single logical projection v18
  event may be delivered twice
```

Outbox does not enlist Redis/Neo4j/Cassandra into the MongoDB transaction, so it **does not promise system-wide exactly-once execution**.

### 15.2. Concurrent CDC Workers and Reconcilers Can Regress State

```text
Repair worker has source snapshot v18.
CDC worker receives v19.
CDC writes projection v19.
Repair tries to overwrite projection with v18.

Without guard: stale overwrite.
With target-side version guard: keep v19.
```

Tests must run multiple **worker types** concurrently, not just multiple threads of one endpoint. When a sink uses a version predicate, verify both version and properties/edges; advancing the version while writing stale payload is still a bug.

### 15.3. Java Mutexes Do Not Protect Multiple Pods

`synchronized(lock)` coordinates only threads sharing that monitor within one JVM. Across separate pods A and B, each pod has its own lock. Distributed leases require owner epochs/fencing, timeouts, and sink-side version guards. An expired lease **does not automatically cancel a statement already sent** beforehand.

## 16. Synchronization Streams Can Deliver Duplicate, Late, or Out-of-Order Events

Sources may be MongoDB Change Streams, Redis Streams, Cassandra event/outbox tables, or Neo4j CDC. Tokens and retention differ across products, yet consumers must be tested under these scenarios:

| Event sequence | Risk | Required evidence |
| --- | --- | --- |
| Concurrent E450, E450 | Two business effects | Exactly one receipt/effect |
| E19, E18 | Stale version overwrite | Final projection v19 |
| E18 applied then crash before ACK | Replay | Event remains idempotent |
| ACK before effect then crash | Lost event | Protocol test catches and forbids early checkpointing |
| Pending Redis entry reclaimed | Two consumers may process | Same operation ID guard/fencing |
| MongoDB token saved before sink | Resume skips event | Last-applied token written only after ACK |
| Cassandra counter timeout + retry | Double increment | Ledger/receipt or redesign |
| Neo4j `executeWrite` callback retry | Repeated external effect | Zero non-idempotent external actions in callback |
| CDC history past retention | Replay impossible | `GAP`/`NEEDS_REBUILD`, never mark complete |
| Same ID with differing payloads | Identity conflict | Reject/audit, never treat as valid duplicate |

### 16.1. Do Not Assume Total Order Across All Partitions

A `sourceVersion` may increase per shipment; a Redis Stream ID belongs to one stream; a Cassandra sequence lives within one partition. Never assume all events across all tenants share a global total order. Test ordering at the **entity/partition granularity specified by the business contract**.

### 16.2. Stream Tests Must Exercise Real Reclaim/Resume Operations

- Redis Streams: Consumer A reads an event without `XACK`, Consumer B runs `XAUTOCLAIM` after the idle threshold; sink still applies only one effect.
- MongoDB Change Streams: persist resume token **after sink ACK**, crash, then `resumeAfter` token; expired tokens must fail/trigger rebuild.
- Neo4j CDC: change identifiers are scoped by database/edition/retention and do not replace business receipts.
- Cassandra event tables: pagination/sequence/TTL need checkpoints and durable inputs; never treat `PagingState` as an operation receipt.

These tests must run against matching server versions and topologies rather than mocked `Flux.just`.

## 17. Writing Multi-Threaded Test Harnesses with Timeouts, Monitoring, and Cleanup

Concurrency tests often fail by their own hand when:
- Workers share a non-thread-safe connection/session.
- Fixtures are torn down while tasks are still running.
- `Thread.sleep` replaces a barrier and fails to trigger races.
- `Future.get` has no timeout, hanging CI indefinitely.
- Worker exceptions are swallowed so JUnit passes despite errors.
- Database state is never verified after futures complete.
- Multiple parallel test classes share a key and pollute each other's data.
- Async clients are used **without awaiting completion** before asserting.
- DB/clocks/TTLs/topologies are not reset between attempts.

### 17.1. A Start-Gun Harness

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.*;

final class ParallelCalls {

    static <T> List<T> run(
        int parallelism,
        Callable<T> operation
    ) throws Exception {
        ExecutorService pool =
            Executors.newFixedThreadPool(parallelism);

        CountDownLatch ready =
            new CountDownLatch(parallelism);
        CountDownLatch start =
            new CountDownLatch(1);

        List<Future<T>> futures = new ArrayList<>();

        try {
            for (int i = 0; i < parallelism; i++) {
                futures.add(pool.submit(() -> {
                    ready.countDown();
                    if (!start.await(5, TimeUnit.SECONDS)) {
                        throw new TimeoutException(
                            "Start gun was never released"
                        );
                    }
                    return operation.call();
                }));
            }

            if (!ready.await(5, TimeUnit.SECONDS)) {
                throw new TimeoutException(
                    "Workers did not reach start gate"
                );
            }

            start.countDown();

            List<T> results = new ArrayList<>();
            for (Future<T> future : futures) {
                results.add(future.get(10, TimeUnit.SECONDS));
            }
            return List.copyOf(results);
        } finally {
            start.countDown();
            for (Future<T> future : futures) {
                future.cancel(true);
            }
            pool.shutdownNow();
            if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Test workers did not terminate"
                );
            }
        }
    }
}
```

`ParallelCalls.run(20, () -> repo.tryCreateSameKey(...))` starts many calls together, yet **does not guarantee they read the same version**: to reproduce deterministic check-then-act races, insert a failpoint/barrier **inside the adapter between read and write**. This harness drives integration contention; it is not a formal proof across all interleavings.

### 17.2. Do Not Exceed Resource Limits and Mistake Serialization for Safety

If a connection pool has only 4 connections, 20 threads may execute DB writes nearly sequentially. A test may pass even though the code races with a larger pool. Measure **active connections/in-flight DB operations** and test with two genuinely independent clients/sessions.

Conversely, if a pool exhausts connections and most calls time out, never conclude "the unique constraint prevented duplicates": assert how many attempts **reached the DB**, successes, conflicts, and unknown outcome rates.

### 17.3. Teardown and Fixture Isolation

- Give test fixtures random suffixes or unique job IDs; avoid colliding with other environments' business IDs.
- Give every test clear ownership of its test database/schema/namespace.
- Close executors, sessions, and cursors in `try/finally` or `try-with-resources`.
- Never call `dropDatabase` while futures are still running.
- Never run destructive fault injection against production.
- On test timeout, stop/cancel tasks and wait for cleanup before starting the next test.
- Preserve enough logs/metrics and operation traces to debug flakes.


## 18. Layering Tests: Unit, Integration, Stress, and Failure Injection

A unit test with `CountDownLatch` does not prove a real database cluster maintains atomicity. Layer tests cleanly:

| Type | Goal | Limitation |
| --- | --- | --- |
| Unit/model test | Business invariants, versioning, duplicate receipts | Does not verify server consistency |
| Repository integration | CAS/LWT/unique indexes with real driver and schema | May miss rare interleavings |
| Two-client contention | Two separate sessions racing on the same key | Proves one interleaving |
| Many-client stress | Many tenants, keys, retries, and start timings | Probabilistic; passing does not prove zero races |
| Fault injection | Fail after commit, lost ACKs, failovers, lost leases | Requires permitted test environment |
| Soak/endurance | Receipt TTLs, connection leaks, long retry backlogs | Requires time and accurate retention |
| Property-based/model checking | Generate update sequences, check against oracle | Depends on model and sequential spec |
| Security concurrency | Concurrent requests from two tenants/scopes | Guards against cross-tenant leakage |

### 18.1. Tests Must Match Production Schemas and Indexes

- MongoDB needs unique indexes and appropriate read/write concerns; transactions/Change Streams need a supported topology.
- Redis needs genuinely separate connections for `WATCH`, and Cluster tests must verify hash slots and scripts.
- Cassandra needs exact primary keys, LWT/serial consistency, and TTL/tombstone behavior.
- Neo4j needs constraints and transactions/locking matching the target release.
- Java 17/JUnit 5/Testcontainers support integration testing, yet cluster and failover scenarios need suitable environments/resources.

Avoid running multiple test classes concurrently against the same business key unless that cross-class contention is explicitly what you are measuring.

### 18.2. `UNKNOWN` Is Not a Definite Failed Write

If 98 calls ACK, 2 time out, and the final counter rises by 100, do not report "98 writes succeeded, 2 failed." Both timeouts committed. Report separately:
- Confirmed ACKs.
- Conditional conflicts.
- `UNKNOWN` outcomes.
- Unique operation IDs with recorded receipts.
- Final state read under the consistency contract.

Inspect state and receipts **after all attempts cease**; never treat HTTP status as the sole truth.

### 18.3. Capture Evidence to Reproduce Failures

Log random seeds, IDs, start/end timestamps, failpoints, driver/server versions, topologies, read/serial consistencies, pool sizes, error rates, retry histories, and post-checks. Never log PII or secret tokens. A flaky test needs a reproducible schedule—never "fix" it by lengthening `Thread.sleep`.

## 19. Model-Based Tests, Write Skew, and Linearizability

A shipment model might declare:

```text
CREATED -> IN_TRANSIT -> DELIVERED
        -> CANCELLED (per policy)

Invariant:
  accepted update increases sourceVersion
  stale version cannot overwrite a newer value
  one business key maps to one entity
  same operationId has no duplicate logical effect
  invalid state transition is rejected
```

Generate random operation IDs, versions, and requests from a fixed seed; allow overlaps while checking that final state fits a **valid sequential order** per contract. If A ACKed before B started, a linearizable contract forbids B "taking effect before A"; if A and B overlap, multiple valid orders exist.

Reads from eventual replicas must not be asserted against a specification stronger than the API's declared consistency. Define read-your-writes/last-applied watermarks if required by business rules.

### 19.1. Write Skew Is Not a Single-Document Lost Update

```text
Initially:
  doctor A ON_DUTY
  doctor B ON_DUTY

Transaction A reads A,B then sets A OFF_DUTY
Transaction B reads A,B then sets B OFF_DUTY

Each updated a different row.
Both may commit under inadequate isolation.
Final: 0 doctors ON_DUTY -> invariant broken.
```

Atomic single-row updates or unique indexes do not automatically protect **multi-row** invariants. You need appropriate transaction isolation, an aggregate guard document, or serialization. Tests must assert *the aggregate-wide invariant*, not just `matchedCount=1` on individual commands.

### 19.2. Races Can Happen Hours Apart, Not Just Within One Millisecond

If receipt `E450` has a 1-hour TTL yet a message replays two days later, duplicate effects occur once the guard is gone. Test using clock-controlled/expired-receipt scenarios and replay the same operation ID. Guard retention must exceed the **maximum replay horizon**, or switch to a durable ledger.

## 20. Fault Injection at Commit Boundaries and Liveness Checks

```mermaid
flowchart LR
    A[Read current] --> B[Check version / receipt]
    B --> C[Issue write]
    C --> D[Server commit]
    D --> E[Client ACK]
    E --> F[Checkpoint / source ACK]
    F --> G[Response]

    B -. Competing writer .-> B
    D -. Drop network response .-> E
    E -. Kill worker .-> F
```

Critical test points:
- After read, before write: two workers see the same old version.
- Before sending command: confirm zero effect when proven by adapter.
- After send, before ACK: outcome can be unknown.
- After commit, before response: idempotent retry with same ID.
- After sink ACK, before checkpoint: replay causes no double effect.
- Lease expired while old worker still sends: fencing/version blocks stale writes.
- Inside retried transaction callback: external side effects never fire twice.
- After receipt expiry: check for duplicate replay outside retention.

Alongside **safety**, test liveness: bounded retries, backoff+jitter, timeout cleanup, deadlocks, pool saturation, and eventual progress. A lock that stops lost updates by hanging every request indefinitely fails operational requirements.

**Never run network-breaking chaos, failovers, database kills, or TTL tampering in production** just to test failures. Use controlled, resource-bounded test topologies with post-test restoration.


## 21. Concurrency Test Matrix: From Lost Updates to Duplicate Retries

The matrix below is a **catalog of scenarios to implement for your environment**, not results already executed on a cluster. Every test should record operation IDs, versions, start/end timestamps, and post-check states.

| ID | Scenario | Outcome to verify |
| --- | --- | --- |
| T01 | Two threads both read counter 7 then `set(8)` | Negative test reproducing lost update, final 8 |
| T02 | Two `AtomicInteger.incrementAndGet` calls in one JVM | Final 9, no local lost update |
| T03 | Java mutex across two separate pods | Never treat `synchronized` as a distributed lock |
| T04 | 100 requests starting together | Actual in-flight DB concurrency, not just thread count |
| T05 | Test using `Thread.sleep` instead of barriers | Recognize false confidence and flakiness |
| T06 | Worker Future throws yet test never calls `get` | Test must fail rather than swallowing exceptions |
| T07 | Worker stalls at barrier | Bounded timeout and cleanup |
| T08 | MongoDB two Java reads of version=7, update by ID only | Test catches overwrite/lost update |
| T09 | MongoDB two `updateOne` calls filtering version=7 | Exactly one `matched=1`, final version=8 |
| T10 | MongoDB CAS loser retries from fresh version | No regression, transition policy honored |
| T11 | MongoDB two `$inc`s on same document, distinct IDs | Final counter increases by 2 when both accepted |
| T12 | MongoDB two `$inc`s from same `eventId` | Test catches duplicate effect if receipt missing |
| T13 | MongoDB two `find-then-insert` without unique index | Test reproduces duplicate business entity |
| T14 | MongoDB unique compound index `(tenantId,shipmentId)` | One entity, one create succeeds/others conflict |
| T15 | MongoDB upsert without unique index on filter | Exposes multiple-upsert risk |
| T16 | MongoDB same ID / different payload | Not silently accepted as valid duplicate |
| T17 | MongoDB unordered bulk updating v19 and v18 | Version guard forbids downgrade |
| T18 | MongoDB bulk partial failures | Per-item receipts; never mark whole chunk done |
| T19 | MongoDB transaction callback transient retry | External side effect never duplicated |
| T20 | MongoDB transaction commit ACK lost | Outcome `UNKNOWN`, readback/receipt check |
| T21 | Redis two `GET+SET` calls on same key | Negative test for lost update |
| T22 | Redis two `INCR`s with distinct business IDs | Counter increments by 2 |
| T23 | Redis two `INCR`s for same event ID | Test exposes double effect |
| T24 | Redis `WATCH` key, competing update occurs before `EXEC` | `EXEC` aborts, bounded retry |
| T25 | Redis `MULTI/EXEC` without `WATCH` using stale value | Exposes lost update |
| T26 | Redis runtime command error inside `EXEC` | Never assume full rollback |
| T27 | Redis pipeline severed mid-commands | Unknown/partial outcomes classified accurately |
| T28 | Redis Lua same receipt ID/digest from two clients | One `APPLIED`, duplicate no-op |
| T29 | Redis Lua same ID, different digest | Payload conflict, counter incremented once |
| T30 | Redis Lua receipt and counter in different Cluster slots | Cross-slot error or redesigned keys |
| T31 | Redis receipt TTL shorter than retry horizon | Test catches duplicate after expiry |
| T32 | Redis failover after ACK per persistence policy | Check against RPO; never assume unconditional zero loss |
| T33 | Cassandra plain `INSERT` same primary key from two clients | Not treated as unique insert guard |
| T34 | Cassandra competing `IF NOT EXISTS` on same primary key | One applied, others rejected when deterministic |
| T35 | Cassandra same `operationId` with different digest | Read receipt, report conflict |
| T36 | Cassandra `IF version=7` from two writers | One conditional mutation applies; version/payload match |
| T37 | Cassandra LWT timeout after send | `UNKNOWN`; never assume not-applied |
| T38 | Cassandra differing CL/serial CL requirements | Test visibility/conflict semantics per topology |
| T39 | Cassandra counter timeout then retry | Double increment possible |
| T40 | Cassandra receipt LWT succeeds then crash before other effect | Test catches missing business effect |
| T41 | Cassandra logged cross-partition `BATCH` | Do not infer exactly-once receipt/effect |
| T42 | Neo4j two `MERGE`s on same node business key | Unique constraint preserves one node |
| T43 | Neo4j `MERGE` same key with differing payload | Never silently accept conflicting intents |
| T44 | Neo4j two Cypher direct counter increments | Verify lock behavior per release |
| T45 | Neo4j Java read-then-write `scanCount=8` | Test reproduces overwrite without locks |
| T46 | Neo4j two relationships between same endpoints | No invalid duplicates created |
| T47 | Neo4j one shipment updating `CURRENT_AT` to two hubs | Domain invariant preserves only one current hub |
| T48 | Neo4j cross-tenant relationship | Tenant isolation / graph integrity |
| T49 | Neo4j managed `executeWrite` callback retry | Never duplicates payment/Redis effects |
| T50 | Neo4j deadlock on two nodes with opposite lock order | Bounded retry or clean failure, no hang |
| T51 | Cross-store MongoDB update ACK, Redis invalidate fails | Do not equate projection lag with lost Mongo update |
| T52 | Outbox event committed, consumer crashes before sink | Event is replayed |
| T53 | Neo4j sink commits then crashes before source ACK | Replay causes no double effect |
| T54 | Event v19 arrives before v18 | Final projection never regresses |
| T55 | Reconciler v18 races CDC v19 | Target keeps version 19 |
| T56 | Two consumers same event ID, different threads/pods | One logical effect per operation ID |
| T57 | Lease A expired, B holds new epoch | A cannot regress checkpoint |
| T58 | Worker A lost lease yet still sends sink write | Fencing/version guard blocks stale effect |
| T59 | Checkpoint saves `lastFetched` before sink | Test catches lost items on crash |
| T60 | Sink commits then times out, client retries | Same ID and receipt prevent double effect |
| T61 | Client receives HTTP 500 after write commits | Never conclude rollback; inspect operation status |
| T62 | `Future.cancel(true)` after DB write sent | Never treat cancellation as rollback |
| T63 | Reactor timeout/cancel inside transaction chain | Check resource cleanup and unknown outcome |
| T64 | Global pool exhausted under 100 concurrent requests | Bounded retry/timeout, no flood |
| T65 | Different tenants sharing same `shipmentId` | Zero cross-tenant record/receipt leakage |
| T66 | Non-thread-safe fake `HashMap` test | Distinguish test-double bug from DB backend |
| T67 | Failed test leaves background worker running | Clean up before next test starts |
| T68 | Source read error mapped to absence | Never wrongly delete/replace due to timeout |
| T69 | Two-document invariant (on-duty doctor) | Exposes write skew even when single updates are atomic |
| T70 | Property-based schedule of 1,000 unique IDs with duplicates | Model invariants and operation receipts hold |
| T71 | Event E450 replayed after receipt TTL expires | Exposes retention gap |
| T72 | High contention causing conflict retry storm | Total deadline/backoff/liveness meet requirements |
| T73 | Benchmark adds threads while pool size 1 serializes backend | Do not claim real contention was tested |
| T74 | Metadata `sourceVersion` increments without payload change | Test catches inconsistent version/data atomic boundary |
| T75 | API succeeds while downstream async projection unapplied | Measure watermark/convergence; do not equate API ACK with multi-store completion |
| T76 | Restore/failover loses old checkpoints/receipts | RPO/reconciliation reported and tested |
| T77 | Redis Stream pending reclaimed after consumer crash | Even with redelivery, only one logical effect |
| T78 | MongoDB change token saved before apply then crash | Test catches skipped event |
| T79 | Neo4j node at v19 while relationship at v18 | Check whole projection aggregate revision |
| T80 | Two clients same idempotency key, differing payloads | One conflicts; zero double effects |

### 21.1. Which Tests Are Negative Demonstrations?

Cases like T01, T08 (buggy code variant), T13 (deliberately missing index), T21, T23, T25, T39, and T59 can be used **to prove an existing bug** in samples or regression reproductions. In production validation, expected behavior must be **the defect is prevented** or the request is rejected per policy.

Never leave an intentionally broken test passing and mistake that for production correctness. Clearly label `negative-demo` vs. `safety-regression` in test names and CI scopes.

### 21.2. Which Tests Require a Real Backend?

- MongoDB: T09/T14/T17/T19/T20 on a supported topology.
- Redis: T24/T26/T28/T30/T32 on matching standalone/cluster/persistence.
- Cassandra: T34/T36/T37/T38/T39 under real CL/LWT.
- Neo4j: T42/T44/T46/T47/T49/T50 on matching release/constraints.
- Cross-store: T51..T61/T75/T76 with fault injection and real consumers.

Unit models prove application-code rules; mocks alone can never verify latency, replication lag, server-side locking, or leader failover.

## 22. Runbook When a Concurrency Test Fails

A failure like `"expected count 100, actual 99"` should generate diagnostics covering:
1. **Failure category:** lost update, duplicate effect, version violation, unique conflict, unknown, liveness.
2. **Affected key/scope:** tenant, business key, operation IDs, expected version, target store.
3. **Start/end history:** which operations overlapped, which ACKed before others started.
4. **Atomic boundary:** which DB command/transaction/script/LWT guarded the invariant?
5. **Indexes/constraints:** did they exist and finish building before the test?
6. **Retry path:** did callback/driver/client retry? Did retries keep the same operation ID?
7. **Unknown outcomes:** were there timeouts after send/commit? Were receipts inspected?
8. **Network/cluster:** leader failover, replica lag, pool contention, serial CL, transaction deadlocks.
9. **Data provenance:** `sourceVersion`, `schemaVersion`, graph edge revision, ledger checksum.
10. **Test doubles/fixtures:** are test fakes thread-safe and cleaned up in order?
11. **Cross-store observation:** was the authoritative source right, and was projection lag within SLO?
12. **Reproduction:** seed, barrier point, driver/server versions, and operation trace.
13. **Corrective control:** unique index, CAS, LWT, locks, idempotent receipts, outbox, reconciliation.
14. **Post-fix validation:** deterministic race test, high-contention tests, and fail-after-commit tests.
15. **Operational impact:** p95/p99, throughput, retries, pool waits, RPO/RTO after adding synchronization.

### 22.1. If It Cannot Be Reproduced in CI

Do not drop a test simply because 100 runs passed. Check whether the test truly creates contention:
- Did two sessions read **the same old version before writing**?
- Was the barrier placed right after the read/exists check rather than just at thread start?
- Did the pool have enough connections for two DB operations to overlap?
- Did fixtures reset the same key cleanly between runs?
- Did the driver cache/retry/serialize and alter the path?
- Were all `Future`s awaited and all errors surfaced?
- Is there a dedicated test for a failpoint **after server commit**?

In races where a server cannot easily pause between reads and writes, use adapter failpoints alongside real end-to-end tests without claiming all interleavings were covered.

### 22.2. If a Real Duplicate Business Effect Is Found

Stop blind retries on non-idempotent operations, isolate affected operation IDs, reconcile ledgers/receipts, and apply an approved compensation plan. Never delete a payment, event log, or historical entry just to make counts match without verifying source authority. Afterward, add unique/conditional guards and fail-after-commit tests.

### 22.3. If Adding Locks/CAS Causes Severe Throughput Drop

Correctness controls can increase contention. Measure:
- Conflict/abort rates and retry latency.
- Lock waits and deadlocks.
- Hot key/partition distribution.
- Server CPU/IO and pool saturation.
- End-to-end p95/p99.
- Impact on other tenants.

Contention can be reduced via per-key partitioning, immutable event ledgers, sharded counters where semantics permit, or single-writer-per-entity designs. **Never remove version guards just to regain throughput** if doing so reintroduces lost updates.


## 23. Practice: 100 Requests Concurrently Updating One Shipment

A delivery system uses four stores:
- **MongoDB** holds `Shipment(status, sourceVersion, scanCount)` as authoritative source.
- **Redis** caches counters/tracking status and ingests some commands via Redis Streams.
- **Cassandra** stores event ledgers by shipment/sequence and receipts for certain operations.
- **Neo4j** stores shipment–hub graphs and latest-location projections.
- **Java service** exposes `POST /shipments/{id}/scans` with `operationId`, `eventId`, `tenantId`, and metadata.

Two calls carrying the same scanner event ID may arrive concurrently due to client retries or duplicate delivery. Meanwhile, two different scanners can submit **two independent valid events** for the same shipment.

**Business contract:**
1. Each accepted `(tenantId, shipmentId, eventId)` creates at most **one logical scan event**.
2. Two **distinct** accepted events increment `scanCount` twice.
3. Newer events must not have `sourceVersion`/`currentHub` regressed by older events.
4. Each shipment has at most one current location for the applied version.
5. Redis/Neo4j projections may be eventual yet must converge within SLO.
6. Lost ACK after commit must not cause retries to apply a second effect.
7. If a worker dies after sink commit yet before checkpointing, restarting preserves exact data.

### 23.1. Step-by-Step Tasks

1. List **business invariants** and identify authoritative fields per store.
2. Write a negative unit test using `CyclicBarrier` forcing two threads to both read `scanCount=7` and write `8`.
3. Fix using atomic counters or versioned CAS at the proper storage boundary.
4. Write a test with 100 **unique** concurrent event IDs, asserting count increases by exactly 100.
5. Write a test with 100 attempts carrying **one** event ID, asserting count increases by only 1.
6. Write a test with 50 event IDs, each retried twice, asserting final logical count=50.
7. Write a test with the same operation ID and a differing payload digest; assert conflict.
8. Add a MongoDB unique compound index on `(tenantId,shipmentId)`; confirm it built before the test.
9. Implement `updateOne` filtering expected version; force two writers to read the same version via a barrier.
10. Assert only one version-CAS succeeds while the loser reloads/retries per state-transition policy.
11. Test MongoDB `$inc` with two **distinct** requests; then test a duplicate event to observe why `$inc` alone is insufficient.
12. Use a failpoint so MongoDB commits then drops the response; retry with the same operation ID and verify.
13. For Redis, compare `GET+SET` against `INCR` when two clients contend on one key.
14. Test Redis `WATCH/MULTI/EXEC` with two **connections**; one transaction must abort after a competing write.
15. Write/test a Lua receipt + effect script in one Redis Cluster hash slot with payload/TTL/type validation.
16. Test receipt TTL expiring before message replay and document the duplicate risk.
17. For Cassandra, write `INSERT IF NOT EXISTS` and assert `[applied]=true` counts across 20 contending clients.
18. Write `UPDATE ... IF version=?` in Cassandra and verify stale writers are rejected.
19. Test Cassandra counter timeout/retry and explain why exactly-once cannot be claimed from counter statements alone.
20. For Neo4j, create uniqueness constraints and `MERGE` shipment business keys from two sessions.
21. Test the `CURRENT_AT` graph relationship when two workers concurrently update different hubs; assert cardinality/domain invariants.
22. Place a simulated external side effect inside a retriable callback to reproduce a double effect, then refactor into outbox/receipt.
23. Simulate Consumer A processing E18 and crashing before ACK, with Consumer B replaying E18; assert only one logical target effect.
24. Send v19 before v18 to the projector; assert target remains at v19.
25. Run a repair worker holding snapshot v18 concurrently against CDC v19; the version guard must reject regression.
26. Test Worker A losing its lease, Worker B taking a new epoch, and A still sending an update; the sink must enforce fencing/version guards.
27. Separate tests into unit/integration/fault injection, stating server versions and consistency settings.
28. Log `requestId/operationId` and `SUCCESS/CONFLICT/UNKNOWN` status without storing raw PII.
29. Produce a test evidence table: started, ACK, conflicts, retries, unknowns, unique receipts, final state.
30. Run a bounded-concurrency load test measuring p95/p99, connection pool, and throughput as CAS conflicts rise.
31. Test reading from a lagging replica/cache and distinguish freshness tests from lost-update tests.
32. Write a runbook for real duplicate-effect incidents, including reconciliation and compensation policies.
33. Add deterministic regression tests for fixed bugs without relying on `Thread.sleep`.
34. Compare test results on one hot key against distributed keys to assess contention.
35. Add tenant isolation tests for identical `shipmentId`s across two different `tenantId`s.
36. When a test fails midway, ensure cleanup completes and background tasks never corrupt subsequent tests.

**Pass criteria:** final state reflects **the exact number of unique accepted business operations**, with zero duplicate entities/relationships, zero stale version overwrites, every unknown outcome verified or explicitly reported indeterminate, and tests reliably reproducing interleavings in representative environments.

### 23.2. Example Test Report

```text
Suite: shipment-concurrency-integration
Backend: MongoDB replica set / Redis Cluster / Cassandra / Neo4j
Tenant: TEST-A
Shipment: TEST-A:S-101
Unique event IDs submitted: 100
Duplicate delivery attempts: 200
Expected logical scan effects: 100

Definite business success: 100
Duplicate/no-op responses: 200
Version conflicts resolved: 17
Unknown write outcomes: 0 after reconciliation
Final authoritative scan count delta: 100
Unique ledger receipts: 100
Neo4j latest projection version: matches target watermark
Cache version: matches authoritative source after convergence
Assertions: PASS

Note:
Numbers are illustrative, not results of an executed run.
```

If unresolved unknown write outcomes remain, never write `0` to make the report look clean; record `UNKNOWN > 0`, attach evidence, and follow the recovery policy.

## 24. Pre-Release Checklist for Code with Concurrent Writes

1. **Assertable business invariants:** expected state is independent of thread scheduling.
2. **Distinguish lost updates from duplicate effects:** the two defects require different fixes.
3. **Complete identity:** `tenantId`, `businessId`, `operationId`/`payloadDigest`.
4. **Real unique indexes/constraints:** exact fields and scope enforced in the database.
5. **Atomicity at the right granularity:** single document, key, partition, node, or multi-entity boundary.
6. **Never substitute exists-then-insert for a unique constraint.**
7. **Use CAS/conditional updates:** never overwrite a version if it changed.
8. **Atomic increments guard only distinct concurrent increments:** they do not deduplicate events.
9. **Clear authoritative source:** replicas/caches never adjudicate the latest update.
10. **Version and payload change within one boundary:** never bump metadata alone.
11. **Redis `WATCH` on the right connection:** check for aborted `EXEC`.
12. **Redis Lua scripts:** same slot in Cluster; validate before mutating.
13. **Redis scripts have no SQL rollback:** test mid-script errors.
14. **Redis durability:** ACK does not replace write persistence policy/RPO.
15. **Cassandra defaults to upsert:** never rely on `INSERT` as a uniqueness guard.
16. **Cassandra LWT:** test `IF NOT EXISTS` and `IF version` with proper CL/serial CL.
17. **Cassandra counters:** timeout retries risk double increments.
18. **Neo4j `MERGE`:** separate node uniqueness constraints and relationship cardinality rules.
19. **Neo4j lock behavior:** test direct increments and read-then-write per target release.
20. **Neo4j managed tx callbacks:** avoid non-idempotent external effects.
21. **Outbox/CDC:** proper effect-then-ACK order; replays guarded by receipts.
22. **Lost ACK:** post-commit network timeouts must surface `UNKNOWN` outcomes.
23. **Retries preserve `operationId`:** never mint fresh intent on retry.
24. **Idempotency receipt retention:** exceeds replay/retry horizon.
25. **Same ID / different payload:** reject/conflict per business policy.
26. **Never ACK a message before durable sink effect.**
27. **Checkpoints track `lastCompleted`:** never `lastFetched`.
28. **Leases/fencing:** old workers cannot regress state after losing ownership.
29. **Never use Java `synchronized` as a distributed lock.**
30. **Deterministic barrier tests:** never rely solely on sleeps or random threads.
31. **Unit models differ from integration evidence:** never confuse fakes with real DBs.
32. **Await futures/publishers:** surface exceptions to JUnit.
33. **Time limits:** `Future.get`, latches/barriers, and teardowns must have timeouts.
34. **Clean up before the next test:** never drop fixtures while tasks still run.
35. **Two real connections/sessions:** verify contention isn't serialized by a tiny pool.
36. **Measure success/conflict/unknown:** not just final counts.
37. **Match linearizability to contract:** never judge eventual reads as strong reads.
38. **Write skew:** test cross-row/cross-relationship invariants when needed.
39. **Stress and fault injection:** run against permitted test clusters.
40. **Per-tenant isolation:** keys/receipts/metrics never leak across tenants.
41. **Bounded retries:** backoff/jitter, deadlock handling, deadlines.
42. **Post-fix capacity:** CAS/locks can raise p99 and lower throughput.
43. **RPO/restore:** failovers losing receipts require reconciliation, never hiding gaps.
44. **Runbook for real duplicate effects:** never blindly delete critical records.
45. **Regression tests:** historical failures reliably reproduce without the fix.
46. **Never promise cross-store exactly-once:** state exact effect boundaries.

## 25. Product- and Version-Specific References

- [MongoDB — Atomicity and Transactions](https://www.mongodb.com/docs/manual/core/write-operations-atomicity/): atomic single-document writes, update filters, and expected-value conditions.
- [MongoDB — Unique Indexes](https://www.mongodb.com/docs/manual/core/index-unique/): protecting uniqueness of business keys.
- [MongoDB Java Sync Driver](https://www.mongodb.com/docs/drivers/java/sync/current/): `updateOne`, `UpdateResult`, sessions, and transactions.
- [MongoDB — Retryable Writes](https://www.mongodb.com/docs/manual/core/retryable-writes/): scope and limits of driver retries; does not replace business idempotency.
- [Redis — Transactions](https://redis.io/docs/latest/develop/using-commands/transactions/): `WATCH`/`MULTI`/`EXEC`, optimistic locking, and error handling.
- [Redis — INCR](https://redis.io/docs/latest/commands/incr/): atomic increments and counter patterns.
- [Redis — Programmability](https://redis.io/docs/latest/develop/programmability/): Lua/functions and atomic server-side execution.
- [Redis — Streams](https://redis.io/docs/latest/develop/data-types/streams/): consumer groups, pending entries, and ACKs.
- [Apache Cassandra — CQL Data Manipulation](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html): conditional `INSERT`/`UPDATE`, LWT, and `BATCH` semantics.
- [Apache Cassandra Java Driver](https://apache.github.io/cassandra-java-driver/4.18.0/): prepared statements, `ResultSet`, and async execution.
- [Neo4j — MERGE](https://neo4j.com/docs/cypher-manual/current/clauses/merge/): node/relationship merges, constraints, and concurrent behavior.
- [Neo4j — Concurrent Data Access](https://neo4j.com/docs/operations-manual/current/database-internals/concurrent-data-access/): read-committed, locks, lost updates, and deadlocks.
- [Neo4j — Java Driver Transactions](https://neo4j.com/docs/java-manual/current/transactions/): managed transactions and retries.
- [JUnit 5 User Guide](https://docs.junit.org/current/user-guide/): `@Test`, `@RepeatedTest`, and test lifecycles.
- [Java 17 — java.util.concurrent](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/package-summary.html): `CountDownLatch`, `CyclicBarrier`, `Future`, and `ExecutorService`.
- [Testcontainers for Java](https://java.testcontainers.org/): containerized integration tests with proper isolation.

**Note on versions and environments:** locking, CAS, retries, consistency levels, Redis script/Cluster semantics, CDC retention, and transaction behavior depend on release and topology. The Java/Cypher/Lua/CQL examples here illustrate how to **prove correctness under concurrency**; they do not substitute for integration tests executed against your system's exact driver/server versions, nor do they prove every possible interleaving is safe.

**Conclusion:** good concurrency testing does more than spawn many threads and count successful API calls. It starts from **business invariants**, forces critical races with barriers/failpoints, inspects state and receipts across crash windows, and distinguishes lost updates from duplicate business effects. MongoDB CAS/unique constraints, Redis `WATCH`/Lua, Cassandra LWT, and Neo4j locks/constraints each help within their own scope; when coordinating multiple stores, you need idempotency, ordering, outbox, and reconciliation. A system is safe only when **no updates are lost, no duplicate effects occur, and unknown outcomes are never turned into false conclusions**.
