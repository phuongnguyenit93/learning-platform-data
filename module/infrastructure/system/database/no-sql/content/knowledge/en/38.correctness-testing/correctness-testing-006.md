# Testing Conditional Updates, Duplicate Creation, and Concurrent Transactions

In a NoSQL system, multiple requests can read and write the same document concurrently, try to create records with identical business keys, or modify multiple related documents at the same time. An operation passing with a single user does not prove the system stays correct under concurrent requests.

This lesson focuses on three groups of correctness tests:

1. **Conditional updates:** mutate data only if version, status, or quantity preconditions still hold at write time.
2. **Duplicate creation and request retries:** handle repeated creation of the same entity without creating duplicate records or unintended side effects.
3. **Concurrent transactions:** preserve invariants when multiple transactions modify related records simultaneously, including under conflicts, network faults, and retries.

Primary examples use MongoDB with Java and JUnit 5. Similar principles apply to DynamoDB and other NoSQL engines, though you must verify each database's actual consistency guarantees.

## 1. Start from Business Invariants

Suppose an order service accepts orders and deducts inventory across two collections:

```javascript
// products
{
  _id: "sku-01",
  available: 3,
  version: NumberLong(7)
}

// orders
{
  _id: "req-1001",    // Request key, also serving as deduplication key
  sku: "sku-01",
  quantity: 2,
  state: "CONFIRMED"
}
```

We must guarantee:

- **I1 — Never negative inventory:** `products.available >= 0`.
- **I2 — No overwriting stale updates:** under optimistic locking, at most one request may commit from the same initial `version`.
- **I3 — At most one order per request:** each `requestId` corresponds to at most one order; the same key with a different payload must be detected as a conflict.
- **I4 — Order placement is a unified state transition:** an order is confirmed if and only if its corresponding inventory was successfully reserved/deducted.
- **I5 — No lost effects or double deductions on retry:** network errors and resending the same request must never duplicate a confirmed outcome.

If no restocking, cancellations, or external stock changes occur during the test, you can also assert a conservation invariant:

```text
initial_available
    = final_available
    + SUM(quantity of CONFIRMED orders created during the test)
```

Checking the durable final state matters more than counting how many HTTP responses returned success. An error response or timeout can still accompany a committed write.

## 2. Distinguish Three Guarantee Scopes

| Mechanism | What It Protects | What It Does Not Protect Automatically |
|---|---|---|
| Atomic write on **a single document** | Preconditions and updates on that document itself | Consistency across other documents |
| **Unique key** / conditional create | No two records share the constrained key | External side effects, or the same request creating records under different keys |
| **Multi-document transaction** | Participating operations commit or roll back together per DB guarantees | Arbitrary business invariants if transactions do not contend on a shared record; external system side effects |

A classic bug is reading stock first and then updating unconditionally:

```text
T1: reads available = 1
T2: reads available = 1
T1: writes available = 0
T2: writes available = 0
Both T1 and T2 report order placement succeeded
```

Final inventory may still be non-negative, yet **two orders consumed the same single unit of stock**. Checking only `available >= 0` misses this bug; verify total ordered quantity and accepted operations too.

## 3. Testing Conditional Updates (CAS / Optimistic Locking)

### 3.1. Put Preconditions Directly Inside the Write

Instead of separate `find()` then `update()`, issue a single `updateOne()` whose filter encodes the business preconditions:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;
import org.bson.conversions.Bson;

import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Updates.*;

UpdateResult reserveIfVersionMatches(
        MongoCollection<Document> products,
        String sku,
        int quantity,
        long expectedVersion) {

    if (quantity <= 0) {
        throw new IllegalArgumentException("quantity must be > 0");
    }

    Bson filter = and(
            eq("_id", sku),
            eq("version", expectedVersion),
            gte("available", quantity)
    );

    Bson change = combine(
            inc("available", -quantity),
            inc("version", 1L)
    );

    return products.updateOne(filter, change);
}
```

MongoDB evaluates the filter and applies the update atomically on **one document**. If two clients both send `expectedVersion = 7`, at most one matches and advances the version to `8`. If only one unit of stock remains and two clients each request one unit, at most one command can deduct it.

Interpreting the result:

- `matchedCount == 1`: preconditions matched and the update was applied.
- `matchedCount == 0`: the document does not exist, the version is stale, or stock is insufficient; to distinguish the reason, re-read state and act per business policy.
- `modifiedCount` is not a general indicator of whether the predicate matched, since setting a field to its existing value matches without modifying data. In the example above, `version` always increments, so modified count normally equals matched count.
- Never enable `upsert` on this inventory-deduction command: creating a document when the SKU is missing violates intent.

**Note:** re-reading after `matchedCount == 0` only explains the cause *at the moment of the re-read*. State may continue changing; never use that read to issue an unconditional write.

### 3.2. Scenarios to Test

| Scenario | Input | Expected Result |
|---|---|---|
| Sufficient stock & matching version | `available=3, version=7, quantity=2, expectedVersion=7` | Matched 1; available 1; version 8 |
| Insufficient stock | `available=1, quantity=2` | Matched 0; data unchanged |
| Stale version | DB is 8, client sends 7 | Matched 0; data unchanged |
| Missing SKU | `_id` absent in DB | Matched 0; no document created |
| Two updates using same version | Both read version 7 | Only one wins; final version 8 |
| Two unversioned updates competing for one unit | `available=1`, both deduct 1 with `gte("available", 1)` | Only one wins; final stock 0 |
| Invalid input | `quantity <= 0` | Rejected before hitting DB |

If business rules allow independent edits to unrelated fields, a single shared `version` increases false conflicts; consider guarding directly on the protected fields or partitioning updates appropriately. Tests must track the exact invariant to preserve rather than assuming every operation contends on one global version.

### 3.3. Using Two Threads to Prove Only One Winner

This JUnit 5 example assumes `products` points to a dedicated MongoDB integration-test collection cleared before each test. Two threads race with the same stale version; `CountDownLatch` ensures both are ready before starting together.

```java
import static org.junit.jupiter.api.Assertions.*;

import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.*;

import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Updates.*;

class ConditionalUpdateIT {

    private MongoCollection<Document> products; // Initialized by MongoDB test fixture

    @Test
    void onlyOneWriterCanUseTheOldVersion() throws Exception {
        products.insertOne(new Document("_id", "sku-race")
                .append("available", 1)
                .append("version", 7L));

        int writers = 2;
        CountDownLatch ready = new CountDownLatch(writers);
        CountDownLatch start = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(writers);

        try {
            List<Future<UpdateResult>> futures = new ArrayList<>();
            for (int i = 0; i < writers; i++) {
                futures.add(pool.submit(() -> {
                    ready.countDown();
                    if (!start.await(5, TimeUnit.SECONDS)) {
                        throw new AssertionError("Timed out waiting for start signal");
                    }
                    return products.updateOne(
                            and(eq("_id", "sku-race"),
                                eq("version", 7L),
                                gte("available", 1)),
                            combine(inc("available", -1),
                                    inc("version", 1L)));
                }));
            }

            assertTrue(ready.await(5, TimeUnit.SECONDS));
            start.countDown();

            long accepted = 0;
            for (Future<UpdateResult> f : futures) {
                accepted += f.get(10, TimeUnit.SECONDS).getMatchedCount();
            }

            Document actual = products.find(eq("_id", "sku-race")).first();
            assertNotNull(actual);
            assertEquals(1L, accepted);
            assertEquals(0, actual.getInteger("available"));
            assertEquals(8L, actual.getLong("version"));
        } finally {
            pool.shutdownNow();
        }
    }
}
```

This is an integration test against real MongoDB; `products` must be wired in the project's test fixture. An in-memory mock or stubbing `updateOne()` cannot faithfully simulate server-side contention. The latch aligns start times without forcing exact lock-step execution; the core value of the test lies in asserting **invariants after both operations finish**.

## 4. Testing Duplicate Creation and Idempotency

### 4.1. Three Distinct Concepts

A **unique constraint** ensures two records cannot share the same unique key. **Idempotency** ensures repeating the same business request yields the same effect as executing it once. **At-most-once acceptance** guarantees at most one creation is recorded; it does not by itself specify what response a retrying client should receive.

Example using a client-generated `requestId` kept stable across retries:

```java
// Simple approach: requestId is _id, which has a built-in unique index.
Document order = new Document("_id", "req-1001")
        .append("sku", "sku-01")
        .append("quantity", 2)
        .append("state", "CONFIRMED");
orders.insertOne(order);
```

If `requestId` is a separate field, create a **real unique index** before accepting writes:

```java
import com.mongodb.client.model.IndexOptions;
import com.mongodb.client.model.Indexes;

orders.createIndex(
        Indexes.ascending("requestId"),
        new IndexOptions().unique(true)
);
```

Verifying the index exists is part of fixture setup; never rely on "read to check if absent, then insert" to prevent races. In sharded deployments, verify unique index rules and shard-key constraints for your MongoDB version.

### 4.2. Response Rules for Repeated Requests

Suppose two requests arrive with the same `requestId`:

| Incoming Request | Meaning | Suggested API Outcome |
|---|---|---|
| New key, valid payload | First-time creation | `201 Created` |
| Existing key, equivalent business payload | Retry of original request | Return existing order result; e.g., `200 OK` or saved replay response |
| Existing key, differing `sku` or `quantity` | Key reused for a different request | `409 Conflict` |
| Existing key, first transaction outcome unclear | Contended / uncertain state | Look up or bounded retry; never generate a new key to "try again" |

In MongoDB, error `E11000` (code `11000`) signals a duplicate-key conflict. Never declare "idempotent success" from the error code alone; read the stored record and compare canonical business fields.

```java
import com.mongodb.MongoWriteException;

import static com.mongodb.client.model.Filters.eq;

String createOrReplay(
        MongoCollection<Document> orders,
        String requestId,
        String sku,
        int quantity) {

    Document intended = new Document("_id", requestId)
            .append("sku", sku)
            .append("quantity", quantity)
            .append("state", "CONFIRMED");

    try {
        orders.insertOne(intended);
        return "CREATED";
    } catch (MongoWriteException e) {
        if (e.getError().getCode() != 11000) {
            throw e;
        }

        Document existing = orders.find(eq("_id", requestId)).first();
        if (existing != null
                && sku.equals(existing.getString("sku"))
                && quantity == existing.getInteger("quantity")) {
            return "REPLAYED";
        }

        throw new IllegalStateException("IDEMPOTENCY_KEY_CONFLICT");
    }
}
```

This snippet illustrates standalone order creation. In production, inventory deduction and order insertion must sit together inside an invariant-preserving design (see transactions below). Furthermore, a record written by a racing transaction may not yet be visible right when duplicate-key occurs; if the record cannot be read immediately, apply bounded re-lookup or return an uncertain status rather than wrongly claiming payload mismatch.

### 4.3. Duplicate-Creation Test Scenarios

1. **Sequential replay:** send the same `requestId` and payload twice; assert one record exists, content is unchanged, and the second call returns the replay outcome per API contract.
2. **Concurrent duplicates:** launch 10–50 concurrent tasks with the same `requestId`; assert one record exists and no task mutates another document a second time.
3. **Key reuse with different payload:** send the same `requestId` with a different payload; assert conflict and verify the original record stays untouched.
4. **Two distinct keys:** send two different `requestId`s with identical payloads; these may be two legitimate distinct orders and must not be blocked just because payloads match.
5. **Lost response after commit:** simulate the server committing the order while the client times out before receiving the response; client retries with the *same key* and retrieves the prior result.
6. **Non-duplicate errors:** connection, permission, or validation errors must be classified properly; never catch every exception and return "already exists."

Structuring a concurrent duplicate test:

```text
given: empty collection; unique index active
when: N tasks wait on a shared start latch
      then INSERT _id = "req-race" with the same payload
then: database-level successful inserts = 1
      documents with _id = "req-race" = 1
      all other requests handled by service per retry contract
      business side effect occurs exactly once
```

Distinguish database-level outcomes (one insert succeeds, others hit duplicate-key) from service-level outcomes (all matching-payload requests may receive an idempotent success response).

## 5. Testing Concurrent Multi-Document Transactions

### 5.1. When Is a Transaction Needed?

Placing an order both inserts into `orders` and deducts from `products`. Two uncoordinated writes outside a transaction can leave partial state if the second write fails. In MongoDB, transactions allow committing or rolling back changes across multiple documents together when running on a transaction-capable topology (replica set or sharded cluster).

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Database
    Note over DB: available = 1
    A->>DB: Transaction: insert order A; decrement 1 if available ≥ 1
    B->>DB: Transaction: insert order B; decrement 1 if available ≥ 1
    DB-->>A: One transaction may commit
    DB-->>B: Competing transaction conflicts or sees insufficient stock
    Note over DB: Final: 1 valid order, available = 0
```

Java implementation example with the MongoDB synchronous driver:

```java
import com.mongodb.ReadConcern;
import com.mongodb.WriteConcern;
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.TransactionOptions;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Updates.*;

void placeOrderAtomically(
        MongoClient client,
        MongoCollection<Document> products,
        MongoCollection<Document> orders,
        String requestId,
        String sku,
        int quantity) {

    if (quantity <= 0) {
        throw new IllegalArgumentException("quantity must be > 0");
    }

    TransactionOptions options = TransactionOptions.builder()
            .readConcern(ReadConcern.SNAPSHOT)
            .writeConcern(WriteConcern.MAJORITY)
            .build();

    try (ClientSession session = client.startSession()) {
        session.withTransaction(() -> {
            orders.insertOne(session, new Document("_id", requestId)
                    .append("sku", sku)
                    .append("quantity", quantity)
                    .append("state", "CONFIRMED"));

            UpdateResult result = products.updateOne(
                    session,
                    and(eq("_id", sku), gte("available", quantity)),
                    inc("available", -quantity));

            if (result.getMatchedCount() != 1) {
                throw new IllegalStateException("OUT_OF_STOCK");
            }
            return null;
        }, options);
    }
}
```

Here both writes participate in one transaction. If stock is insufficient, a write error occurs, or the transaction aborts before commit, the inserted order rolls back as well. Using `_id = requestId` prevents committing two orders for the same request key.

MongoDB driver's `withTransaction(...)` automatically retries certain transient transaction and commit errors. Because the callback *may execute multiple times*, never send emails, call payment gateways, or publish external messages directly inside the callback. If post-commit events are needed, use a **transactional outbox** (write the event into an outbox collection inside the same transaction, and have a separate worker publish idempotently).

### 5.2. Concurrency Scenarios to Prove

| Case | Setup | Final Assertions |
|---|---|---|
| Two transactions competing for last unit | `available=1`, two distinct `requestId`s, each ordering 1 | At most one `CONFIRMED` order; stock 0 if one succeeded; never negative |
| Two independent transactions | Two different SKUs, sufficient stock | Both can commit; zero lost updates |
| Same `requestId` | Two transactions creating the same order | Only one order; stock deducted once; retry sees existing order or deterministic conflict |
| Failure after inserting order, before deducting stock | Inject exception mid-callback | Zero new orders; stock unchanged |
| Failure after deducting stock, before commit | Inject exception before commit | Both operations roll back; zero orders, zero stock lost |
| Write conflict | Two transactions modifying the same document | Conflicting transaction retries per policy; final totals preserve invariants |
| Uncertain commit outcome | Disrupt response around commit time | Retrievable via `requestId`; no second order created under a new key |

Do not require "both must succeed" or "there must be exactly one write conflict." Conflict counts, winner order, and retry timing depend on execution schedules. The invariant is that every successful outcome produces valid effects while aborted transactions never leave partial commits.

### 5.3. Transactions Do Not Automatically Replace Business Conditions

Many NoSQL databases offer transactions with snapshot isolation. Testing only "no half-written state" misses **write skew**: two transactions read the same condition across multiple documents and then each updates a *different* document, avoiding a direct write-write conflict on one record.

For example, two staff members are on call under the rule "at least one person must remain on call":

```text
Initial: A.onCall = true, B.onCall = true
T1 reads A,B: sees 2 on call
T2 reads A,B: sees 2 on call
T1 updates A.onCall = false
T2 updates B.onCall = false
Final: nobody on call
```

A stronger design forces both transactions to contend on a shared "guard" document holding `onCallCount` and conditionally update with `onCallCount > 1`, or selects an isolation/locking mechanism suited to the invariant. Tests must force the schedule where both reads occur before either write, then assert `onCallCount >= 1` after commit. In MongoDB, transactions must not be assumed to eliminate all business write skew automatically.

## 6. Testing Failures, Retries, and Uncertain Outcomes

Networks do not guarantee clients always observe write outcomes. After sending a command, a client may time out because:

- The server never received the command: no change occurred.
- The server received it and aborted: no durable change occurred.
- The server committed, yet the response packet was lost: **the change happened**, even though the client timed out.

Therefore, treating `exception == not written` is dangerous. Rules to verify:

1. Assign a stable `requestId` **before** the first attempt and store it alongside the payload.
2. When the outcome is uncertain, query by request key and reconcile committed state. For durable verification, configure appropriate read/write concerns and read preferences; reading from a lagging secondary can miss a just-committed write.
3. If still uncertain, return a queryable/bounded-retryable state instead of minting a fresh `requestId`.
4. Bound conflict retries with backoff/jitter where appropriate, then return a clear business result. Retries can re-run the entire transaction callback; any external side effects must be safe under replay.
5. Monitor conflict, duplicate, retry, and timeout rates, yet **never** rely on exception counts alone as proof of correctness.

Example "post-commit timeout" test:

```text
given: available = 2, no order(req-77)
when: attempt 1 orders 1 item and DB commits successfully
      but response 1 is dropped at the simulated network layer
      attempt 2 retries with exact requestId = req-77
then: exactly one order(req-77) exists
      available = 1
      entire flow reserves only one unit of stock
      service returns the existing created order result
```

To inject faults deterministically, place hooks at the boundary between service and client/DB, or use test failpoints / controlled network proxies. Never simulate "DB committed" by throwing an exception before executing the write—that tests a completely different scenario.

## 7. Designing a Strong, Repeatable Test Suite

### 7.1. Layering Tests

| Layer | Purpose | Example |
|---|---|---|
| Unit tests | Verify error mapping, input validation, retry policies, idempotent payload comparison | Mock service/gateway with deterministic responses |
| Real-DB integration tests | Verify atomic filters, unique indexes, transaction rollbacks, and real concurrency | MongoDB replica set in a test environment |
| Fault-injection tests | Verify pre/post-write faults, dropped responses, uncertain commits | Controlled hooks, failpoints, or network proxies |
| Stress / property-based tests | Exercise many interleavings and input combinations to uncover rare races | Randomized `requestId`s, quantities, and thread counts |

MongoDB transactions require a replica set or sharded cluster; a standalone MongoDB instance does not enforce the same behavior. Use Testcontainers or pre-configured fixtures, ensuring a transaction-capable topology is initialized before running tests.

### 7.2. Given / When / Then Structure

**Given — known initial state:**

- Use an isolated test database/collection; reset cleanly and verify unique indexes exist.
- Seed exact SKUs, inventory counts, versions, and initial orders.
- Give each test distinct `requestId`s to prevent interference across parallel runs.
- When running concurrent transactions, create a separate `ClientSession` per thread; never share one `ClientSession` across threads.

**When — force contention at the target point:**

- Use `CountDownLatch` or `CyclicBarrier` to coordinate start times.
- When reproducing a specific interleaving, place a hook at "snapshot read, before write" in a test-only service; a start barrier alone does not guarantee reproducing write skew.
- Set timeouts on latches and futures so failing tests terminate cleanly; never rely on `Thread.sleep()` for synchronization.

**Then — verify both responses and database state:**

```text
assert available >= 0
assert requestId unique
assert available_initial == available_final + total_confirmed_quantity
assert quantity/time/version match actually committed operations
assert no CONFIRMED order exists without corresponding stock deduction
assert retrying the same requestId does not deduct stock again
```

Once all futures complete, read state with consistency aligned to the contract. For majority-write transactions, configure test reads so you do not accidentally read a stale secondary and draw false conclusions.

### 7.3. Repeat Multiple Schedules, Assert Stable Invariants

For example, with `available = 10` and 30 concurrent single-unit requests:

- After all writes finish, **confirmed order count never exceeds 10**.
- Final inventory equals `10 - confirmed order count`.
- At most one order per `requestId`; retries never inflate total orders.
- If the service retries conflicts to completion without infrastructure errors, expect exactly 10 successful orders; if early conflict/timeout exits are permitted, assert only the guaranteed invariants.

Run multiple iterations with 2, 5, and 20 threads, varied payload distributions, and randomized schedules. Print random seeds, `requestId`s, start/end timestamps, and before/after states on failure to reproduce failing interleavings. Never assert that thread A must beat thread B if the business contract imposes no ordering requirement.

## 8. Mapping to Other NoSQL Engines

| Need | MongoDB | DynamoDB | Redis |
|---|---|---|---|
| Conditional update | `updateOne(filter, update)` combining version and stock predicates | `UpdateItem` with `ConditionExpression`; fails on condition mismatch | Lua script / Redis Function checking and updating atomically |
| Prevent duplicate creation | `_id` or unique index | `PutItem` with `attribute_not_exists(...)` on target key | `SET key value NX` on one key; account for TTL, persistence, and key loss |
| Multi-entity transaction | Multi-document transaction when topology supports it | `TransactWriteItems` within service limits | `MULTI/EXEC` or Lua with distinct semantics; not a drop-in MongoDB multi-collection transaction |
| Contention testing | Test filters, duplicate keys, write conflicts, retries | Test conditional failures, transaction cancellations, idempotency | Test atomic scripts, expirations, crash/failover, and actual durability guarantees |

In DynamoDB, optimistic locking checks `version = :expected` while setting `version = version + :one` inside `UpdateItem`. Create-only uses `attribute_not_exists(pk)`. For multi-item atomic updates, use `TransactWriteItems` and test cancellation behavior when a condition fails.

Redis provides atomicity per command or Lua script within deployment limits, yet `SET ... NX` with a TTL does not equal "one request creates one permanent durable record forever." Duplicate-creation tests must cover TTL expiration, restarts/failovers, and whether a durable primary store retains idempotency history.

## 9. Frequently Overlooked Test Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Checking only HTTP status | Misses duplicate orders or double-deducted stock | Read final DB state and check invariants |
| Checking only non-negative stock | Two transactions both report success for the same unit | Assert total orders and conservation equation |
| Using `find` then `insert` to prevent duplicates | Two clients both see "not found" | DB unique constraint or conditional put |
| Mapping every error to "duplicate" | Hides network, validation, and write-concern errors | Classify error codes and uncertain outcomes |
| Retrying with a new `requestId` | Doubles business effects after timeout | Keep idempotency key stable across all retries |
| Testing transactions on standalone MongoDB | Fails to exercise real transaction behavior | Replica set or sharded test environment |
| Relying on `sleep` to trigger races | Machine-dependent and flaky | Controlled latches/barriers and hooks |
| Asserting exact exception counts | Valid schedules can vary | Assert invariants and durable state |
| Placing external side effects inside retry callbacks | Emails/payments/events can fire multiple times | Outbox or idempotent external effects |
| Assuming transactions stop all write skew | Cross-document rules still break | Guard documents, conditions, or stronger isolation |

## 10. Capstone Exercise

Build a `POST /orders` endpoint accepting:

```json
{
  "requestId": "req-202",
  "sku": "sku-01",
  "quantity": 1
}
```

Functional requirements:

1. `quantity` is a positive integer; the SKU must exist.
2. Each `requestId` creates at most one order; the same key with a different payload returns conflict.
3. Stock never drops below zero.
4. Order creation and stock deduction commit together or roll back together.
5. When a request is retried after a network error, return the prior outcome without deducting stock a second time.

Build tests in progression: single happy-path call; failed conditional update; sequential replay; concurrent duplicate creates; two distinct keys competing for the last unit of stock; mid-transaction exception; lost response after commit; high thread concurrency exceeding total stock.

A test suite passes the bar when it proves **final state after every run** satisfies all stated invariants while cleanly distinguishing business conflicts, valid idempotent replays, retryable infrastructure errors, and uncertain commit outcomes. That is the standard for correctness testing in concurrent NoSQL operations—not merely observing a write call return success.
