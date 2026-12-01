# Testing Atomicity at the Exact Key, Document, Partition, or Transaction Scope

A booking application stores available rooms and reserved rooms. On a valid request, it must decrement `available` and increment `reserved` exactly once. When both fields reside in **one document** updated by **one atomic command**, they mutate together within that boundary. Yet if one field lives in an inventory document and the other in a booking document, an atomic command on the first document **does not** automatically make the second document atomic with it.

This is a frequent source of bugs in NoSQL: many engines provide atomic operations, yet the **unit of atomicity** may be a single key, a single document, operations sharing a partition key, or a multi-record transaction under a specific API. A batch sending multiple writes is not automatically all-or-nothing. An atomic operation also does not imply strong isolation, durability across every failure, or automatic protection against client retries duplicating effects.

This lesson belongs to the **Correctness Testing** chapter in the **Database NoSQL** module. We turn atomicity into **scope-accurate test hypotheses, concurrent workloads, fault-injection points, and oracles** across MongoDB, DynamoDB, Cassandra, Redis, Cosmos DB, and other NoSQL systems. It also includes a self-contained Java 17 program demonstrating the difference between two independent writes and a single conditional atomic update.

> **Principle:** Do not merely ask "Is the database atomic?" Ask **"Which operation, on which key/document/partition/transaction, under which preconditions and read mode?"**

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define precisely which set of effects must be all-or-nothing.
2. Identify the atomicity boundary for each NoSQL API and data model.
3. Distinguish atomicity, isolation, linearizability, durability, consistency, and idempotency.
4. Write invariants and test oracles for single-key/single-document updates.
5. Test atomic conditional writes when multiple clients contend.
6. Verify transaction abort/commit behavior under mid-write failures.
7. Classify outcomes into `SUCCESS`, `REJECTED`, `ABORTED`, and `UNKNOWN`.
8. Inject faults before send, before commit, after commit with lost ACK, and during failover.
9. Evaluate the limits of batches, TTLs, replica reads, and external side effects.
10. Design test plans, history logs, evidence reports, and failure-handling runbooks.

## 2. The Concept of Atomicity

An operation `T` consists of effects:

~~~text
Transfer 100 units from A to B
  Effect 1: A.balance -= 100
  Effect 2: B.balance += 100
~~~

If a **true transaction spans both A and B**, the confirmed post-transaction state must be:

- **Commit:** both Effect 1 and Effect 2 take effect.
- **Abort:** neither takes effect.
- **Disallowed:** Effect 1 committed while Effect 2 never committed as the final outcome of that transaction.

\[
CommittedEffects(T)\in\{\varnothing,AllEffects(T)\}
\]

This model does not automatically mean every read on every replica observes the new state simultaneously, nor does it cover payment APIs or emails outside the database.

## 3. Boundaries Must Be Defined First

| Scope | Example | Question to Ask |
| --- | --- | --- |
| Single key | `INCR counter` | Is the command atomic for that key? |
| Single document | Update `status` and `version` | One update or two separate updates? |
| Single item | Conditional inventory decrement | Are predicate and write in one atomic op? |
| Single partition | Mutations across rows in same partition | How far do engine atomicity/isolation extend? |
| Multiple documents | Booking + inventory + outbox | Does a transaction cover all three? |
| Multi-key batch | Bulk puts/deletes | Is the batch actually a transaction? |
| Multiple services | DB booking + external payment | What is the compensation/idempotency mechanism? |

**A NoSQL partition is not automatically a SQL transaction.** Cassandra partitions, DynamoDB partition keys, Cosmos DB logical partitions, and MongoDB shards each carry distinct limits.

## 4. Distinguishing Atomicity from Related Properties

| Term | Testing Question |
| --- | --- |
| Atomicity | Can an operation commit only half of its protected effect set? |
| Isolation | How may concurrent transactions observe or interfere with one another? |
| Consistency (ACID) | Which business invariants are preserved? |
| Durability | After ACK, does state survive failures as promised? |
| Linearizability | Can operations be ordered at single points between invoke and response? |
| Serializability | Is the transaction schedule equivalent to some valid serial execution? |
| Idempotency | Does retrying the same business intent create extra effects? |
| Freshness | How far can a replica or search projection lag behind the source? |

A system with atomic `SET` whose `GET` + `SET` code suffers lost updates **does not prove `SET` is non-atomic**. The defect lies in the concurrency protocol.

## 5. Atomic Update vs. Two Sequential Writes

### Single Document, Single Atomic Update

~~~text
Before:
  available=1, reserved=0, version=7

After:
  available=0, reserved=1, version=8
~~~

An observer reading a **full document image** under an appropriate contract must never observe half of that atomic update—such as `available=0, reserved=0, version=8`.

### Two Document Writes

~~~text
update inventory.available = 0
       |
     CRASH
       |
insert booking B101 never runs
~~~

If the two writes are outside a transaction, half-completed state is **expected to be possible**. Do not write a test demanding all-or-nothing and blame the database.

## 6. Atomicity Alone Does Not Prevent Overselling

History:

~~~text
Client A reads stock=1
Client B reads stock=1
Client A writes stock=0 (atomic)
Client B writes stock=0 (atomic)
Both report successful booking
~~~

Both `SET`s were atomic, yet the application confirmed two bookings. You need a conditional update ("decrement only if stock > 0"), version/CAS, or a proper transaction.

**Two separate tests:**

- Does a single write ever expose a **half-written state**?
- Can two concurrent clients both **win the same condition** when only one slot remains?

## 7. Booking Invariant

An aggregate:

~~~json
{
  "id": "T1/R1/2026-11-20",
  "capacity": 10,
  "available": 7,
  "reserved": 3,
  "version": 12
}
~~~

Invariant:

\[
available+reserved=capacity
\]

\[
0\le available\le capacity,\quad
0\le reserved\le capacity
\]

Reserving one unit:

~~~text
Before: available=7 reserved=3 version=12
After:  available=6 reserved=4 version=13
~~~

Tests must also account for other operations affecting state: cancel, expire, restock, admin adjustments. Never write an oracle assuming only reserves occur while a cancellation worker runs concurrently.

## 8. Testing Atomic Counters Properly

Initialize `counter=0` and submit 100 **atomic increments** with confirmed success evidence:

\[
ExpectedFinalCounter=100
\]

Preconditions:

- Actually invoke an atomic increment primitive, not a hand-rolled read-modify-write.
- No other writers touching the key.
- Operations are confirmed committed.
- Readback uses an appropriate consistency level.
- No integer overflow or TTL expiration.

If 10 requests time out with unknown server commit status, you cannot assert the final counter must be 90. Resolve **UNKNOWN** outcomes via request IDs and evidence.

## 9. Testing Conditional Decrement Under Contention

One unit remains; two clients compete:

~~~text
Initial: available=1
Client A: conditional reserve
Client B: conditional reserve
~~~

Valid:

~~~text
A SUCCESS, B CONDITION_FAILED, available=0
~~~

or A and B swapped.

Invalid under business contract:

~~~text
A SUCCESS, B SUCCESS, 2 bookings for one slot
~~~

Count **verified successful business intents**, not merely HTTP 200 responses: retries or fallbacks can return responses differing from committed state.

## 10. Testing Multiple Fields Within One Document

Booking transitions from:

~~~json
{"id":"B101","status":"PENDING","confirmedAt":null,"version":6}
~~~

to:

~~~json
{"id":"B101","status":"CONFIRMED","confirmedAt":"2026-11-14T09:00:00Z","version":7}
~~~

A writer updates all three fields in one operation while readers poll repeatedly. The oracle forbids `"CONFIRMED" with confirmedAt=null` under the hypothesis that one atomic update protects that invariant.

If a mixed image appears, check first:

1. Did the app genuinely issue **one update**?
2. Did the reader stitch fields from two separate API reads?
3. Is it reading the authority or an async projection?
4. Is another writer bypassing the version protocol?
5. Is there a client type/default mapping bug?

Only after ruling these out should you suspect server behavior.

## 11. Multi-Record Transactions

Account A=500, B=200. Transferring 100 requires both writes.

~~~text
BEGIN TRANSACTION
  A.balance = 400
  B.balance = 300
COMMIT
~~~

After commit:

\[
A.balance+B.balance=700
\]

After abort:

~~~text
A=500, B=200
~~~

An operation expected to be transactionally atomic **must never leave A=400, B=200 as a committed final state** absent other valid writers. Tests must verify clear abort/commit outcomes using compatible read/snapshot semantics.

## 12. Observability Is Not the Same as Commit State

A reader hitting a lagging replica may see the **entire old state**. That is a freshness / read-consistency property, not a partial write.

Likewise, if a reader reads A from replica 1 at 10:00:01 and B from replica 2 at 10:00:03, summing those two reads is not a consistent snapshot. Never treat that sum as proof of a broken atomic commit when the read API does not promise snapshot isolation.

**Separate two test layers:**

- Once data settles: are there any partial committed effects within the transaction scope?
- While transactions execute: what visibility and isolation guarantees do readers actually receive?

## 13. Atomicity Differs from Isolation and Linearizability

A transaction can commit all-or-nothing while another read still observes stale state due to read consistency mode.

**Linearizability** requires operations to appear ordered at instantaneous points respecting real-time order. A history checker inspects invocations, completions, and sequential specs—a stronger test for a different property.

If a DB documents eventual replica reads, a non-linearizable replica-read history **does not prove single-document write atomicity is broken**.

## 14. What Must a Test Contract Record?

~~~yaml
testId: "ATOMIC-BOOKING-01"
engine: "specific product/version"
deployment: "specific cluster/tier/topology"
operation: "conditional-reserve"
scope:
  atomicBoundary: "one document"
  fullKey: "tenant=T1,room=R1,date=2026-11-20"
initial:
  available: 1
  reserved: 0
  version: 7
writers: 2
readPolicy: "authoritative read compatible with contract"
expected:
  acceptedReservationsMax: 1
  availableNeverNegative: true
  noPartialDocumentImages: true
faultModes: ["concurrency", "lost-response"]
~~~

This is a descriptive schema, not a ready-made runner config. **Version, topology, and API operation** must be recorded because guarantees depend on them.

## 15. Scope Matrix Across NoSQL Families

| API / Engine | Valid Scope | Do Not Over-Generalize |
| --- | --- | --- |
| MongoDB `updateOne` | Single document | Two documents automatically atomic |
| MongoDB transactions | Operations inside valid transaction | External HTTP/payments commit atomically with DB |
| DynamoDB conditional `UpdateItem` | Single item | `BatchWriteItem` is all-or-nothing |
| DynamoDB `TransactWriteItems` | Transaction actions within API limits | No quotas or item limits |
| Cassandra CQL mutation / LWT | Per operation, partition, and CQL semantics | Multi-partition batch has SQL isolation |
| Cassandra logged batch | Eventual batch recovery semantics | Instant cross-partition visibility |
| Redis `INCR` / single command | Command execution on instance | Two separate commands form a transaction |
| Redis `MULTI/EXEC` | Non-interleaved execution | Automatic rollback on all runtime errors |
| Redis Lua | Non-interleaved script execution | Script errors automatically undo prior writes |
| Cosmos DB transactional batch | Same logical partition key | General cross-partition atomicity |
| Firestore transaction / batch | Within documented API scope | External services roll back automatically |
| Search bulk | Per-item outcomes | Entire bulk call is one transaction |

This table guides test design and **never replaces official documentation for your engine version, tier, and deployment**. Engines impose specific limits on transaction sizes, keys, and topologies.

## 16. MongoDB: Single-Document Atomic Update

Example:

~~~javascript
db.inventory.updateOne(
  { _id: "T1/R1/2026-11-20", available: { $gt: 0 } },
  { $inc: { available: -1, reserved: 1, version: 1 } }
)
~~~

The predicate `available > 0` and the `$inc` mutations execute together on **one document**.

### Tests

1. Seed `stock=1`.
2. Have two writers invoke the operation concurrently for the same `_id`.
3. Verify at most one update matches and produces a valid booking.
4. Read back the full document under the proper read contract.
5. Verify zero half-updated states.
6. Inject a lost response and resolve the unknown outcome using a stable business ID.

**Never treat two separate `updateOne` calls on two collections as a single transaction.**

## 17. MongoDB Java: Conditional Document Update

MongoDB synchronous Java driver example, assuming collection, dependencies, and privileges are configured:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.gt;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;

final class MongoAtomicReserve {
    static boolean reserveOne(
            MongoCollection<Document> inventory,
            String key) {
        UpdateResult result = inventory.updateOne(
            and(eq("_id", key), gt("available", 0)),
            combine(
                inc("available", -1),
                inc("reserved", 1),
                inc("version", 1))
        );
        return result.getModifiedCount() == 1;
    }
}
~~~

### Limitations

- Scope is one document, not a transaction spanning booking and outbox.
- Timeouts can happen after commit; never collapse every exception into condition-failed.
- No idempotency key: retrying an identical call after commit can deduct a second unit if stock remains.
- Account for read/write concerns, replica reads, and retryable-write semantics in your deployment.
- If another writer bypasses the condition/version protocol, invariants still break.

## 18. MongoDB Multi-Document Transactions

A booking workflow:

~~~text
Transaction T101:
  update inventory
  insert booking B101
  insert outbox E101
~~~

If all three effects require all-or-nothing, use a real transaction API on a supporting topology.

### Fault Tests

- Error after updating inventory, before inserting booking.
- Error after inserting booking, before inserting outbox.
- Condition or unique-key failure causing transaction abort.
- Transaction write conflict under contention.
- Lost ACK after commit.

After a **confirmed abort**, zero partial effects may be committed. After a confirmed commit, all three effects must exist per contract and appropriate read mode.

MongoDB drivers retry transient transaction errors and unknown commit results; never execute non-idempotent payment calls inside a retryable transaction callback.

## 19. DynamoDB: Single Item and Conditions

An item keyed by `(pk, sk)`:

~~~text
pk=ROOM#R1
sk=DATE#2026-11-20
available=1
reserved=0
version=7
~~~

`UpdateItem` with condition `available > 0`, updating `available`, `reserved`, and `version`, is atomic on **that single item**.

### Test Oracle

- Two writers competing for `stock=1`: at most one conditional success.
- `ConditionalCheckFailed` means the predicate was not satisfied per API, never counted as a booking success.
- A timeout does not prove failure; reconcile via business intent.
- Eventually consistent reads may return the old item; do not confuse that with a half-applied state.

**`BatchWriteItem` can return `UnprocessedItems` and is not an all-or-nothing batch transaction.**

## 20. DynamoDB: Multi-Item Transactions

`TransactWriteItems` bundles `Put`, `Update`, `Delete`, and `ConditionCheck` actions within service limits.

~~~text
Transaction:
  Update inventory if available > 0
  Put booking if bookingId absent
  Put outbox event if eventId absent
~~~

Note that a transaction request **cannot target the same item with multiple actions** where prohibited by the API; put the inventory predicate directly inside the `Update`'s `ConditionExpression` instead of adding a separate `ConditionCheck` on the same item.

### Tests

1. One condition fails: zero partial transaction effects committed.
2. Concurrent transaction conflicts: verify aborted effects.
3. Transaction exceeding service limits: never split into batches while still claiming atomicity.
4. Client timeout: outcome may be unknown.
5. API client-request tokens have scoped lifetimes; durable business idempotency is still required.

## 21. DynamoDB Java SDK v2: Conditional Update

~~~java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.UpdateItemRequest;
import software.amazon.awssdk.services.dynamodb.model
        .ConditionalCheckFailedException;

final class DynamoAtomicReserve {
    static boolean reserve(
            DynamoDbClient db, String table,
            String pk, String sk) {
        UpdateItemRequest request =
            UpdateItemRequest.builder()
                .tableName(table)
                .key(Map.of(
                    "pk", AttributeValue.builder().s(pk).build(),
                    "sk", AttributeValue.builder().s(sk).build()))
                .conditionExpression("available > :zero")
                .updateExpression(
                    "SET available = available - :one, "
                    + "reserved = reserved + :one, "
                    + "version = version + :one")
                .expressionAttributeValues(Map.of(
                    ":zero", AttributeValue.builder().n("0").build(),
                    ":one", AttributeValue.builder().n("1").build()))
                .build();
        try {
            db.updateItem(request);
            return true;
        } catch (ConditionalCheckFailedException rejected) {
            return false;
        }
    }
}
~~~

This snippet assumes numeric fields already exist, keys match the table schema, and IAM grants `UpdateItem`. Never swallow all exceptions as `false`: throttling, timeouts, and network failures have different semantics. This snippet omits idempotency and illustrates atomic predicate+mutation **on a single item**.

## 22. Cassandra: Operations, Partitions, and LWT

Cassandra should never be summarized as "one partition is a SQL transaction." Distinguish:

- CQL mutations per operation/partition.
- Conditional updates via **lightweight transactions (LWT)** within supported scope.
- Logged batches with batchlogs providing eventual atomicity/recovery of mutations, **not instantaneous cross-partition isolation**.
- Unlogged batches must not be treated as cross-partition transactions.
- Replication consistency and timestamp/tombstone semantics.

### LWT Example

~~~sql
UPDATE inventory
SET available = 0, reserved = 1, version = 8
WHERE room_id = 'R1'
  AND stay_date = '2026-11-20'
IF version = 7;
~~~

When two writers contend on the same version, verify two competing transitions cannot both return `[applied]=true` within LWT guarantees. Never treat a timeout as `[applied]=false`.

## 23. Cassandra Logged Batch: Eventual Atomicity Differs from Isolation

~~~sql
BEGIN BATCH
  INSERT INTO booking_events (tenant_id, event_id, payload)
  VALUES ('T1', 'E101', 'created');
  INSERT INTO audit_events (tenant_id, event_id, payload)
  VALUES ('T1', 'E101', 'recorded');
APPLY BATCH;
~~~

This illustrates syntax; verify actual schemas and partition placement in your model.

A multi-partition logged batch uses the batchlog to ensure mutations eventually apply per contract, yet readers can observe mutations at different times. **Never apply RDBMS snapshot-isolation expectations to claim batchlog atomicity failed.**

### Test Separately

1. What happens if the coordinator crashes before vs. after writing the batchlog?
2. After recovery, do all batch mutations eventually complete per semantics?
3. What isolation guarantees do readers see for single-partition vs. cross-partition batches?
4. How do consistency levels and repair affect observations?
5. Do TTLs or tombstones create overlapping version effects?

## 24. Redis: One Atomic Command Is Not Multiple Atomic Commands

`INCR counter` is atomic on the executing Redis instance. However:

~~~text
Client A: GET counter → 0
Client B: GET counter → 0
Client A: SET counter 1
Client B: SET counter 1
~~~

Outcome `1` is a lost update from splitting read-modify-write into two commands—not a half-written `SET`.

To execute multiple operations without interleaving, use `MULTI/EXEC` or a Lua script within their documented semantics and limits; never assume SQL-style rollback.

## 25. Redis `MULTI/EXEC` and `WATCH`

~~~text
MULTI
DECR inventory
INCR reserved
EXEC
~~~

Commands inside `EXEC` execute sequentially without interleaving with other clients on that instance, yet **a runtime error in one command does not roll back earlier commands**. Inspect every per-command result.

`WATCH` enables optimistic checks: if a watched key changes before `EXEC`, the transaction aborts per contract.

### Pitfalls

- Do not treat "`EXEC` returned a response" as proof every inner command succeeded.
- Do not expect general rollback on runtime errors where Redis does not promise it.
- Do not equate `EXEC` with distributed commit across multiple nodes.
- Separate command atomicity from durability during replica failover.

## 26. Redis Lua Scripts

Lua example:

~~~lua
local stock = tonumber(redis.call("GET", KEYS[1]) or "0")
if stock <= 0 then
    return 0
end
redis.call("DECR", KEYS[1])
redis.call("INCR", KEYS[2])
return 1
~~~

The script executes without interleaving with other commands, yet **a script can error after performing earlier writes**; Redis does not automatically undo prior writes on error.

Tests:

1. Two clients competing for the last slot.
2. One key holding the wrong data type.
3. Script failing after the first mutation.
4. In Redis Cluster, keys mapping to the same hash slot per multi-key requirements.
5. Replica failover and durability **tested separately**.

If all-or-nothing is required even when types might be wrong, validate preconditions before mutating or pick a store/transaction model that supports rollback.

## 27. Cosmos DB: Logical Partition Is the Transactional Batch Boundary

In Azure Cosmos DB for NoSQL, a transactional batch executes operations atomically **within the same logical partition key** per documented API.

~~~text
Partition key: tenant=T1, booking=B101
  update booking
  update allocation
  create outbox event
~~~

If an item belongs to a different logical partition key, never assume the batch remains a transaction. Tests must verify:

- Exact logical partition key value, not just physical partition placement.
- ETag and conditional constraints.
- Batch item count and payload size limits.
- Aborted transactions leave zero partial committed effects.
- Read consistency and multi-region semantics.

**The logical partition boundary is a data-modeling constraint**, not a minor detail.

## 28. Firestore and Other Transactional Databases

Firestore offers transactions and batched writes with specific atomic guarantees. Verify:

- Which documents participate in the transaction or batch.
- How preconditions are evaluated.
- Conflict retries and whether callbacks re-execute.
- Transaction limits and read-before-write rules.
- External payments/emails still sit outside the transaction.

Never copy MongoDB test expectations directly onto Firestore without checking the product contract.

## 29. Search Bulk Indexing Is Not a Multi-Document Transaction

A search bulk API can return:

~~~text
Item A: successful
Item B: failed
Item C: successful
~~~

Inspect **per-item results** instead of assuming all-or-nothing. Search visibility also depends on refresh and indexing lag. When search is a projection, reconcile from the authoritative source + CDC rather than turning search bulk into a booking transaction.

## 30. Four-Part Test Harness Design

~~~text
Initial data + model
        |
        v
Concurrent workload generator
        |
        v
Fault injector
        |
        v
Operation history + authoritative readback
        |
        v
Oracle / checker
        |
        v
Verdict: PASS / FAIL / INDETERMINATE
~~~

### Essentials

- Clear versioned initial state.
- Reproducible seeds and datasets.
- Full business keys and idempotency IDs.
- Invocation/completion timestamps and error categories.
- Final readback consistent with the contract.
- Check state transitions and invariants, not just error rates.

## 31. Outcomes Must Classify at Least Four Categories

| Outcome | Meaning |
| --- | --- |
| `SUCCESS` | API confirmed success per contract |
| `REJECTED` | Condition or constraint explicitly rejected |
| `ABORTED` | Evidence confirms transaction did not commit |
| `UNKNOWN` | Cannot determine whether the server committed |

Timeouts and network drops often belong in `UNKNOWN`. **Never automatically convert `UNKNOWN` to `ABORTED`.** Especially when a response is lost after commit, the client sees a failure while state has already changed.

## 32. Test History Must Capture Invoke and Completion

~~~json
{
  "runId": "atomic-lab-543",
  "operationId": "op-101",
  "clientId": "writer-A",
  "businessIntent": "reserve-R101",
  "fullKey": "T1/R1/2026-11-20",
  "startedMonoNs": 1000000,
  "completedMonoNs": 2400000,
  "result": "SUCCESS",
  "reportedVersion": 8,
  "faultPhase": null
}
~~~

A timeout entry:

~~~json
{
  "operationId": "op-102",
  "businessIntent": "reserve-R102",
  "result": "UNKNOWN",
  "errorCategory": "RESPONSE_TIMEOUT"
}
~~~

Never log credentials, raw payment details, or tokens in histories.

## 33. Fault Injection by Phase

~~~text
Client                Database
  |
  | (A) before-send
  |-------------------->
  | (B) in-flight
  |     execute
  | (C) before-commit
  |     COMMIT
  | (D) after-commit
  |<------ ACK
      (E) response may be lost
~~~

| Phase | Hypothesis | Expectation |
| --- | --- | --- |
| A | Request never leaves client | Zero effect from that request |
| B | Network drop in flight | `UNKNOWN` may occur |
| C | Transaction aborts before commit | Zero committed partial effects |
| D | Committed then connection drops | Never blindly retry creating a new intent |
| E | ACK lost | Query/reconcile outcome via idempotency key |

A network proxy does not necessarily intercept exact server instructions. State the actual fault-injection boundary; never claim "crashed right before commit" when only simulating a socket reset.

## 34. Concurrency Tests Must Target Contention on the Same Key

Sending 100,000 requests across 100,000 distinct keys rarely exposes conditional-update races.

Instead:

~~~text
1 key, 100 concurrent writers
10 keys, 1000 writers with Zipfian skew
~~~

Use barriers/latches to maximize operation overlap. Run multiple rounds, recording random seeds, timing, transaction outcomes, and final states. Reproducing rare interleavings may require failpoints or test hooks in a safe environment.

**High-QPS load tests do not replace correctness tests with an oracle.**

## 35. Oracle for a Single Document

~~~text
Allowed:
  BEFORE: available=1, reserved=0, version=7
  AFTER:  available=0, reserved=1, version=8

Forbidden mixed:
  available=0, reserved=0, version=8
  available=1, reserved=1, version=8
~~~

If cancel, restock, or expiry workers run concurrently, the oracle must model every valid transition; otherwise tests emit false positives because another legitimate operation changed state.

Reading separate fields from two independent calls and stitching them into a "document image" also produces false positives.

## 36. Oracle for Multi-Document Transactions

Transferring 100 with `A=500, B=200`:

~~~text
Committed: A=400, B=300
Aborted:   A=500, B=200
~~~

With multiple concurrent transfers, the checker must inspect **the full set of operations and history** rather than comparing against just two fixed states.

For concurrent snapshot reads, use a read mode providing snapshot guarantees if the oracle demands consistent cross-document observation. Under independent eventual reads, observing new A alongside old B does not by itself prove a half-committed transaction.

## 37. Unknown Commit Outcomes

~~~text
Client sends transaction T101
Database COMMIT succeeds
Network loses response
Client receives timeout
~~~

Proper handling:

1. Keep the business intent ID stable.
2. Query the transaction/business outcome at the authority per contract.
3. Retry with a bounded budget if idempotent.
4. Never mint a fresh booking or payment ID.
5. Track unresolved unknown outcomes for reconciliation.

A post-commit timeout is not an atomicity violation. A **retry creating two bookings** is an idempotency/orchestration bug, even if each individual transaction was atomic.

## 38. Idempotency Differs from Atomicity

An atomic decrement sent twice legitimately decrements twice.

\[
Atomic(Decrement)\not\Rightarrow Idempotent(Decrement)
\]

To make retries of the same intent safe:

- Stable idempotency key.
- Deduplication record within the same atomic boundary where possible.
- Conditional uniqueness / version checks.
- Durable decision record or query-by-intent lookup.
- Clear distinction between retrying a request and creating a new business intent.

Short-lived API idempotency tokens may not cover the full business lifecycle; never rely solely on short-TTL tokens.

## 39. Failover and Durability Must Be Tested Separately

Scenario:

~~~text
Write ACKed by coordinator
Leader fails
Client reads through another replica
~~~

If the read returns an older version, that may reflect replication/freshness. If an ACKed write vanishes permanently, examine durability guarantees. Only if a single **document image at the same version** displays half-applied fields should you investigate atomicity.

A test evaluating all three must specify:

- Write concern / durability settings.
- Read concern / consistency settings.
- Replica roles and election timing.
- Crash and recovery evidence.
- Assertions separated by guarantee.

## 40. TTLs, Tombstones, and Background Writers

A hold can expire concurrently:

~~~text
Client: CONFIRM hold
TTL worker: EXPIRE hold
~~~

Each operation alone may be atomic, yet both can "succeed" illegally if the state machine lacks conditional transitions.

Similarly:

- Cassandra tombstones and timestamps affect row visibility.
- Redis TTL deletes keys upon expiry.
- DynamoDB TTL deletion runs as an independent background process.
- CDC/search applies events asynchronously.

The test oracle must model **permitted background operations** rather than blaming every unexpected change on the write under test.

## 41. Java 17: Simulating a Broken Two-Write vs. an Atomic Aggregate

This lab connects to no external database. It contrasts two independent writes that can crash mid-way against a `compareAndSet` on **an immutable aggregate** executing an atomic state transition inside one JVM. Create `AtomicityBoundaryLab.java`:

~~~java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicReference;

public final class AtomicityBoundaryLab {
    record State(int available, int reserved,
                 Set<String> processed) {}

    enum Result {
        APPLIED, ALREADY_APPLIED, OUT_OF_STOCK
    }

    static final class BrokenTwoWrites {
        int available = 10;
        int reserved = 0;

        void reserveThenCrash() {
            available--; // first independent write
            throw new IllegalStateException(
                    "crash before second write");
        }

        boolean invariant() {
            return available + reserved == 10;
        }
    }

    static final class AtomicAggregate {
        private final AtomicReference<State> ref =
            new AtomicReference<>(new State(10, 0, Set.of()));

        Result reserve(String id) {
            for (;;) {
                State old = ref.get();
                if (old.processed().contains(id)) {
                    return Result.ALREADY_APPLIED;
                }
                if (old.available() == 0) {
                    return Result.OUT_OF_STOCK;
                }

                Set<String> ids =
                        new HashSet<>(old.processed());
                ids.add(id);

                State next = new State(
                    old.available() - 1,
                    old.reserved() + 1,
                    Set.copyOf(ids));

                if (ref.compareAndSet(old, next)) {
                    return Result.APPLIED;
                }
                // Retry after another writer changed state.
            }
        }

        State read() {
            return ref.get();
        }
    }

    public static void main(String[] args)
            throws Exception {
        BrokenTwoWrites broken = new BrokenTwoWrites();
        try {
            broken.reserveThenCrash();
        } catch (IllegalStateException ignored) {
            System.out.println(
                "Broken invariant=" + broken.invariant());
        }

        AtomicAggregate store = new AtomicAggregate();
        ExecutorService workers =
                Executors.newFixedThreadPool(12);
        CountDownLatch go = new CountDownLatch(1);
        List<Future<Result>> results = new ArrayList<>();

        try {
            for (int i = 0; i < 30; i++) {
                String requestId = "req-" + (i % 20);
                results.add(workers.submit(() -> {
                    go.await();
                    return store.reserve(requestId);
                }));
            }
            go.countDown();

            int applied = 0;
            for (Future<Result> future : results) {
                if (future.get() == Result.APPLIED) {
                    applied++;
                }
            }

            State finalState = store.read();
            boolean valid =
                finalState.available() >= 0
                && finalState.available()
                    + finalState.reserved() == 10
                && finalState.reserved() == applied
                && finalState.processed().size() == applied;

            System.out.println("Applied=" + applied);
            System.out.println(
                "Available=" + finalState.available());
            System.out.println(
                "Reserved=" + finalState.reserved());
            System.out.println("Invariant=" + valid);
        } finally {
            workers.shutdownNow();
        }
    }
}
~~~

Compile and run:

~~~bash
javac AtomicityBoundaryLab.java
java AtomicityBoundaryLab
~~~

Expected output:

~~~text
Broken invariant=false
Applied=10
Available=0
Reserved=10
Invariant=true
~~~

### Why Does This Fit the Lesson?

- `BrokenTwoWrites` mutates one field and crashes before the second, leaving partial state.
- `AtomicAggregate` uses CAS to transition all fields and processed request IDs in one immutable snapshot.
- Under concurrent writers, when CAS fails the worker **re-reads and re-evaluates preconditions** rather than overwriting based on stale state.
- Stable request IDs block duplicate effects for the same intent once recorded in state.

**Limitation:** This CAS is atomic only within **one JVM** and is not durable across process crashes. It proves nothing about MongoDB, Cassandra, DynamoDB, Redis, or multi-service transactions. Real databases require atomic/transactional primitives at the actual data boundary, proper read/write concerns, fault injection, and history checkers.

## 42. Why Single-JVM Tests Are Not Enough

A single process can keep all state inside `AtomicReference` and pass stress tests, yet production runs:

~~~text
Pod A → DB node 1
Pod B → DB node 2
Pod C → DB node 3
~~~

Applications must rely on **database-side conditions and transactions**, not `synchronized` or local pod locks. When a pod crashes, JVM memory vanishes; when replicas lag, readers observe differing states. This lab is a mental model, not a replacement for end-to-end tests.

## 43. Testing Pre-Commit Failures

In a test environment supporting failpoints:

~~~text
BEGIN TRANSACTION
  write inventory
  FAILPOINT("after-inventory")
  write booking
COMMIT
~~~

If the failpoint aborts the transaction per contract, after verifying authoritative state:

~~~text
inventory unchanged
booking absent
~~~

If the application failed to open a real transaction, `inventory` will have changed. **This test pinpoints boundary bugs in application code**, not necessarily engine bugs.

## 44. Testing Post-Commit, Pre-ACK Failures

~~~text
Client                   Database
  |    Submit T101         |
  |----------------------->|
  |                        | COMMIT
  |<----- response lost --- |
  | Timeout (UNKNOWN)      |
~~~

Requirements:

- Do not treat timeouts as aborts.
- Do not generate a new transaction or business ID.
- Query status via a stable idempotency key or authoritative version.
- Retry within a bounded budget per contract.
- Verify zero double side effects.
- Log unresolved operations for reconciliation.

This is one of the most critical fault cases in distributed systems.

## 45. Runtime Errors Inside a Batch

Do not apply the same oracle to every batch API:

| Batch / API | Behavior to Verify |
| --- | --- |
| Real transaction | All-or-nothing abort/commit within scope |
| `BatchWriteItem` | Per-item successes and `UnprocessedItems` |
| Cassandra logged batch | Eventual recovery semantics, not cross-partition snapshot isolation |
| Cassandra unlogged cross-partition batch | Partial application can occur |
| Redis `MULTI/EXEC` | Sequential execution; runtime errors do not roll back prior commands |
| Redis Lua | Non-interleaved, yet script errors after writes do not undo them |
| Search bulk | Per-item results |

**The word "batch" means grouping operations, not proving a transaction.**

## 46. Testing an Outbox Inside the Booking Transaction

~~~text
Transaction T:
  update inventory
  insert booking
  insert outbox event E101
COMMIT
~~~

Expectations if all three truly share the transaction boundary:

- `T` aborts: zero committed inventory, booking, or outbox effects from `T`.
- `T` commits: all three effects persist in the DB per contract.
- Consumers may publish or deliver the event late or multiple times.

Subsequent emails or payments **sit outside the transaction**. Consumers must be idempotent, events need stable IDs, and ledgers must reconcile.

## 47. When Multi-Record Transactions Are Unavailable

Three design options:

1. **Co-locate tightly coupled fields in one aggregate item/document**, updated via atomic conditional writes. Watch hot keys and item size limits.
2. **State machine + compensation:** keep each step atomic in a narrow scope with explicit `PENDING`/`RESERVED`/`CONFIRMED`/`COMPENSATED` states and reconciliation.
3. **Use a transaction-capable authority** for critical invariants, streaming CDC to search, cache, and analytics projections.

Never use local Java `synchronized` to fake cross-pod/cross-region transactions; it does not span processes or survive crashes.

## 48. Version Guards and Optimistic Concurrency

A CAS pattern:

~~~text
Read version 7
Try update WHERE version=7
If matched:
  write new state, version=8
Else:
  conflict; re-read and re-evaluate
~~~

If the application retries blindly after a conflict without re-evaluating business predicates, it can oversell.

For CAS to protect invariants:

- Every relevant writer must obey the version protocol.
- Versions must advance monotonically per aggregate.
- Predicate and mutation must share one atomic operation.
- Condition failure must never fall back to an unconditional upsert.
- Unknown outcomes and retries must be handled explicitly.

## 49. History-Based Checking

A checker attempts to linearize/order operations against a sequential specification while preserving happens-before relationships from invocations and completions. Tools like Jepsen/Knossos or model-based checkers help here, provided you configure the **exact consistency model and operation semantics**.

### Avoiding False Positives

- An eventual read returning an old version does not prove a partial write.
- A client timeout does not prove an operation aborted.
- A non-linearizable read history does not automatically mean a write was non-atomic.
- A cross-partition batch without an isolation contract cannot be judged against global snapshot isolation.

**`INDETERMINATE` is a valid verdict** when evidence is insufficient to conclude.

## 50. Metrics and Evidence to Retain

| Metric / Field | Purpose |
| --- | --- |
| `test_run_id`, random seed | Reproducibility |
| Operation ID, client ID | Distinguishing requests |
| Business intent ID | Verifying retries / deduplication |
| Full key, partition key | Identifying atomic boundary |
| Invoke / completion timestamps | History analysis |
| Result category | `SUCCESS`/`REJECTED`/`ABORTED`/`UNKNOWN` |
| Before/after version | Verifying transitions |
| Transaction / session ID | Linking writes |
| Fault phase | Pinpointing failure location |
| Read / consistency policy | Preventing stale-read false positives |
| Replica / leader / CDC watermark | Failover context |
| Invariant violation count | Business correctness |
| Unresolved unknown outcomes | Reconciliation backlog |

Keep metric labels low-cardinality and never attach user IDs or secrets to telemetry. Store raw operation histories with proper access controls and retention.

## 51. Runbook When Suspecting a Partial Commit

1. Identify the exact **API operation and documented atomic boundary**.
2. Halt fault tests or isolate traffic if risk of impact exists.
3. Preserve request histories, trace IDs, and initial/final states.
4. Determine whether observations came from the authority or a replica/projection.
5. Verify whether the app truly executed a single atomic operation or transaction.
6. Check for other writers, TTLs, retries, and concurrency.
7. Classify `UNKNOWN` outcomes before counting failures.
8. Select a read mode sufficient for proof, aligned by checkpoint/watermark if needed.
9. Minimize a reproducer, recording engine version, config, and consistency mode.
10. When repairing data, use approved conditional repairs rather than blind overwrites.
11. If evidence still points to a DB contract violation, escalate with evidence to the vendor.
12. Add a regression test before shipping fixes back to production.

An invalid state does not prove a database bug if the application issued two independent writes across two distinct atomic scopes.

## 52. Recommended Fault-Injection Matrix

| ID | Scenario | Boundary | Expected Test Conclusion |
| --- | --- | --- | --- |
| F1 | 100 concurrent atomic increments | Single key | Zero lost confirmed increments |
| F2 | Two conditional reserves on `stock=1` | Single item | At most one accepted |
| F3 | Reader during a single-document update | One document | Zero partial document images |
| F4 | Crash between two independent writes | Two docs | Partial state possible |
| F5 | Abort before commit | Transaction | Zero committed partial effects |
| F6 | Condition fails inside transaction | Transaction | All-or-nothing abort |
| F7 | Lose ACK after commit | Operation / txn | Unknown resolution, zero double intent |
| F8 | Retry same booking request repeatedly | Business intent | One business effect |
| F9 | Concurrent overlapping transactions | Transaction | Conflicts/aborts handled cleanly |
| F10 | Coordinator crash mid-logged batch | Cassandra | Verify eventual batch semantics |
| F11 | Unlogged cross-partition batch fails | Cassandra | Do not expect global atomicity |
| F12 | Lua runtime error after write | Redis | Do not assume rollback |
| F13 | `EXEC` includes failing command | Redis | Inspect per-command effects |
| F14 | `BatchWrite` returns unprocessed items | DynamoDB | Per-item follow-up |
| F15 | Cross-partition transactional batch attempted | Cosmos DB | Scope rejected / not assumed |
| F16 | Bulk indexing fails on one item | Search | Partial per-item results |
| F17 | Stale replica read after commit | Read consistency | Not proof of a partial write |
| F18 | TTL expiry races with confirm | State machine | Zero double release or confirm |
| F19 | Leader failover after ACK | Durability / read | Separate from atomicity |
| F20 | Outbox publish retried | Cross-service | Zero duplicate business side effects |

Never inject destructive faults directly into production without explicit authorization, guardrails, and safe runbooks.

## 53. Practice Exercises

### Exercise 1 — Boundaries

Are two MongoDB `updateOne` calls on two documents a single transaction? When is a multi-document transaction needed?

### Exercise 2 — Lost Updates

Two clients both `GET x=0` and then `SET x=1`. Why does final value `1` not prove `SET` lacks atomicity?

### Exercise 3 — Invariants

Inventory has `capacity=5, available=3, reserved=2`. Write the transition for reserving `1` and the precondition preventing overbooking.

### Exercise 4 — Concurrency

`stock=1`, and 30 clients issue concurrent conditional decrements. What is the maximum expected number of successful intents?

**Hint:** 1, assuming no restocking and all outcomes are verified.

### Exercise 5 — Stale Reads

Primary is at v9 while replica is at v8. When both document images are internally valid, is this necessarily an atomicity violation?

### Exercise 6 — Transfers

Wallets `A=500, B=200`. A transfer of 100 aborts. What state is valid? What is wrong if `A=400, B=200`?

### Exercise 7 — Unknown Outcomes

Commit succeeded, yet the ACK was lost. Why is retrying with a brand-new booking ID dangerous?

### Exercise 8 — Atomicity vs. Idempotency

An atomic decrement is invoked twice. Why can it decrement by two even though both calls were atomic?

### Exercise 9 — MongoDB

Write a single `updateOne` requiring `available > 0` while `$inc`rementing `available`, `reserved`, and `version` together.

### Exercise 10 — MongoDB Transactions

A transaction updates inventory, booking, and outbox. Inject a fault right after the inventory write; what must you verify after abort?

### Exercise 11 — Callback Retries

Why must you never send emails or capture payments directly inside a retryable transaction callback?

### Exercise 12 — DynamoDB

Write a `ConditionExpression` requiring positive stock. Does `ConditionalCheckFailed` mean the system is broken?

### Exercise 13 — DynamoDB Batches

A `BatchWriteItem` returns `UnprocessedItems`. Why should you never call the whole batch atomic?

### Exercise 14 — DynamoDB Transactions

One condition inside `TransactWriteItems` fails. May the remaining writes commit individually?

### Exercise 15 — Cassandra LWT

Two writers both run `IF version=7`. If both observe `[applied]=true` for two competing transitions, what must you investigate?

### Exercise 16 — Cassandra Logged Batches

A reader observes one partition's update before another's. Why must eventual batch recovery be distinguished from isolation?

### Exercise 17 — Cassandra Unlogged Batches

A cross-partition unlogged batch fails midway. Why must you never assume all-or-nothing?

### Exercise 18 — Redis `INCR`

Compare concurrent `INCR` against `GET` followed by `SET`. Which prevents per-key lost updates?

### Exercise 19 — Redis `MULTI/EXEC`

One command fails at runtime inside `EXEC`. Does Redis roll back all prior commands?

### Exercise 20 — Redis Lua

A script writes key A and errors on key B. What does atomic execution guarantee, and what does it not guarantee?

### Exercise 21 — Cosmos DB

Three items sharing one logical partition key are placed in a transactional batch. Is a fourth item with a different partition key part of that transaction?

### Exercise 22 — Search Bulk

Items A and C succeed while B fails. What is the right way to verify bulk results?

### Exercise 23 — Payments

A DB transaction commits a booking, then the payment API fails. Why does DB ACID not automatically roll back the payment?

### Exercise 24 — Snapshots

A reader fetches A and B from two different replicas. Is that sufficient evidence to claim a partial transaction commit?

### Exercise 25 — Timeouts

A request times out while the DB may have committed. Design a verification flow using intent IDs and read policies.

### Exercise 26 — Java Lab

Run `AtomicityBoundaryLab.java`. Explain why the broken invariant is `false` while the CAS aggregate preserves total capacity `10`.

### Exercise 27 — Extending the Lab

Add conditional `cancel` and `expire`. Which valid transitions must the oracle permit?

### Exercise 28 — Contention

Compare 100 clients contending on 1 key vs. 100 clients across 100 keys. Which induces heavier contention?

### Exercise 29 — Fault Phases

Distinguish failures before send, in flight, before commit, after commit, and lost ACK. Are the outcome classes identical?

### Exercise 30 — History Logs

Design a JSON log capturing invoke/complete timestamps, request IDs, versions, and fault phases. Why is logging exception text alone insufficient?

### Exercise 31 — Linearizability

Explain why a non-linearizable history under eventual reads does not prove writes were half-applied.

### Exercise 32 — TTL

A hold expires at the exact instant a client confirms it. Design state transitions preventing both expire and confirm from winning.

### Exercise 33 — Outbox

If a booking commits while the outbox record is missing, which transaction scope and observations must you check?

### Exercise 34 — Repairs

A test discovers partial state left by two independent writes. Why can repairing via an unconditional upsert overwrite valid newer state?

### Exercise 35 — Capstone

Design correctness tests for a Booking API backed by MongoDB authority, DynamoDB inventory, Redis cache, Cassandra event history, and a search projection:

1. Identify the atomicity boundary for each API.
2. Choose invariants for bookings and inventory.
3. Write tests for last-unit contention and idempotent retries.
4. Verify whether multi-record writes are true transactions or mere batches.
5. Inject a fault after one write and before commit.
6. Inject a lost ACK after commit.
7. Separate stale reads, durability, and atomicity.
8. Verify outbox/CDC side effects do not duplicate.
9. Choose oracles, history formats, and stop conditions.
10. Define pass/fail criteria strictly by **documented guarantees**.

**Hint:** Start from business invariants, draw the true atomic boundaries, and map fault phases and expected states onto each boundary.

## 54. Scope-Accurate Atomicity Checklist

1. Have you documented product, version, deployment, and consistency mode?
2. Have you identified the exact API operation and atomic boundary?
3. Did you distinguish single key, document, logical partition, batch, and transaction?
4. Are full business keys and tenant scopes accurate?
5. Are initial states, invariants, and expected effects explicit?
6. Are concurrent writers tested contending on the same key?
7. Are conditional/version guards used instead of read-then-write?
8. Are pre-commit failures and post-commit lost ACKs tested?
9. Are outcomes classified into `SUCCESS`/`REJECTED`/`ABORTED`/`UNKNOWN`?
10. Do retries carry stable intent/idempotency IDs?
11. Do readers observe consistent single-document images?
12. Do read policies match consistency guarantees?
13. Have you avoided mislabeling stale replica reads as atomicity violations?
14. Are transaction aborts verified to leave zero partial committed effects?
15. Are multi-document transaction API and size limits understood?
16. Are Cassandra LWT, logged, and unlogged batch semantics understood?
17. Is it clear Redis `EXEC`/Lua does not roll back all runtime errors?
18. Is it clear DynamoDB `BatchWrite` is not a transaction?
19. Is Cosmos DB's logical-partition batch scope respected?
20. Are search bulk results checked per item?
21. Do models account for TTL, cancel, expire, and background writers?
22. Are external payments/emails treated as outside the DB transaction boundary?
23. Do history logs retain invoke/completion times, request IDs, and versions?
24. Are repeated runs and fault injections seeded in safe environments?
25. Is `INDETERMINATE` separated from `PASS`/`FAIL`?
26. Do investigation runbooks and conditional repair procedures exist?
27. Are credentials and sensitive data excluded from logs and fixtures?
28. Are regression tests updated whenever schemas, indexes, SDKs, or transaction models change?

## 55. Summary

1. **Atomicity is always scoped.** A single-key or single-document update never automatically spans multiple documents or services.
2. **Operation-level all-or-nothing differs from isolation and linearizability.** A stale replica can return a full older state without indicating a partial write.
3. **Lost updates and oversells are usually concurrency-protocol bugs**, even when individual read/write commands are atomic.
4. **Batches are not automatically transactions.** MongoDB, DynamoDB, Cassandra, Redis, Cosmos DB, and search bulk APIs each define distinct semantics.
5. **Conditional writes/CAS must execute inside one atomic operation**, and every writer must follow the protocol.
6. **Unknown commit outcomes must be handled explicitly**, because timeouts can occur after commit.
7. **Atomicity does not create idempotency:** retrying an atomic decrement can decrement twice.
8. **Fault injection and concurrent histories are central to testing**, not just counting successful requests.
9. **Business invariants and readback scope define the oracle**; never use weak read modes to demand strong guarantees.
10. **Transactions do not cover external side effects.** Payments, emails, and brokers require outbox, sagas, and idempotency.
11. **The Java lab illustrates an in-JVM boundary**, never replacing real database tests with failover and durability.
12. **A credible correctness report includes contracts, histories, evidence, and reproducibility.**

**Practical rule:** Whenever writing a NoSQL correctness test, answer **"Which effects must succeed together?", "Do they truly sit inside the same committed key/document/partition/transaction?", "In which phase did the fault occur?", "Which outcomes are success, abort, or unknown?", and "Which read mode provides sufficient proof?"** Only when all five are answered accurately are you truly **testing atomicity at the exact right scope**.
