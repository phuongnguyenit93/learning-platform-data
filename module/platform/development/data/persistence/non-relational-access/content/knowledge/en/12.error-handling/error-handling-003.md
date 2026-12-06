# Distinguishing Failed Operations from Operations with Unknown Completion Status

## 1. When a Timeout Occurs, Answering "Failed" Can Be Wrong

A Java application receives `POST /shipments/S-101/deliver` to confirm parcel delivery. It sends an update command to the database, waits for a response, and encounters a `SocketTimeoutException`. The controller returns `500` and logs "delivery failed." An operator retries, and the system creates a duplicate bonus record or emits two completion events.

What happened? The database may have **executed and committed** the operation, only for the response packet to be lost on its way back to Java. From the client's perspective, a timeout only means **no confirmation was received within the deadline**—it does not prove the server did nothing.

That is the central theme of **"Distinguishing Failed Operations from Operations with Unknown Completion Status"** in the **Error Handling** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. When Java applications read from and write to **MongoDB** (document), **Redis** (key-value), **Cassandra** (wide-column), and **Neo4j** (graph), drivers differ in how they throw exceptions and handle write acknowledgments, transactions, replication, and retries. Yet the core business principle stays identical:

> **Do not equate the absence of a response with the operation not having executed.**

This lesson builds the capability to:

- Separate **confirmed success**, **definitive failure**, and **indeterminate outcome**.
- Draw precise boundaries between validation errors, business conflicts, communication errors, write timeouts, and commit errors.
- Design `operationId`/`idempotencyKey`, receipts, lookup/reconciliation mechanisms, and safe retries.
- Translate MongoDB, Redis, Cassandra, and Neo4j error semantics into clean Java contracts without losing vital context.
- Test fault timing before and after commit, replication lag, and failover using business invariants rather than merely counting HTTP 200s.

## 2. Three Outcomes That Must Be Expressed Separately

For any operation **with side effects**—placing an order, deducting stock, incrementing points, changing status, or publishing notifications—distinguish at least three outcomes:

| Outcome | Meaning | Supporting Evidence | Application Action |
|---|---|---|---|
| **Confirmed applied** | Operation completed under the declared commit boundary and guarantees | Receipt from authoritative source, committed result record | Return success, retain version/operationId |
| **Definite not applied / rejected** | Evidence confirms the requested effect was not applied | Pre-send validation rejection; write condition definitively rejected within stated scope | Return corresponding error or let user fix input |
| **Indeterminate / unknown outcome** | Request may have been processed by server, but client lacks final proof | Connection lost after sending, commit timeout, or lost response | Look up by operation ID, wait/reconcile, or safely retry **the same intent** |

Classify by **observable business effect**, not merely by HTTP status, exception class, or record presence in a cache.

For example, a conditional `UPDATE` returning `matchedCount=0` confirms **this specific command did not match the condition** per the server's result. Yet if this was a retry of an earlier request that already committed and bumped the version, `matchedCount=0` is insufficient to conclude **the original business intent never succeeded**. Check `operationId` or the prior receipt.

Similarly, a `duplicate key` error may represent a **genuine conflict** or signal that the same request already succeeded on a previous attempt. Never turn every duplicate key into "write failed" without checking the key's semantics.

### 2.1. Transport Failure Differs from Business Failure

Every request raises two independent questions:

1. **Did communication succeed?** Did the client receive a timely response?
2. **Did the effect commit?** Did the authoritative source persist the change?

Common combinations:

| Network Response | Effect at Source | Client Conclusion Without Extra Evidence |
|---|---|---|
| Valid commit confirmation received | Committed per policy | Confirmed success |
| Definitive rejection received | Requested effect not applied | Definitive failure |
| Timeout / connection lost | Not executed | **Indeterminate** from client view |
| Timeout / connection lost | Executed and committed | **Indeterminate** from client view |
| "Accepted for processing" received | Work still running | **Not yet completed**; do not claim committed |

This table shows why a boolean `false` or `Optional.empty()` cannot express the full outcome of a write command.

## 3. Timeline: Lost Response After Server Commit

```mermaid
sequenceDiagram
    participant C as Java client
    participant S as Database server
    participant L as Durable operation log
    C->>S: Deliver shipment (operationId=OP-101)
    S->>L: Commit effect + operation receipt
    L-->>S: Committed
    S--xC: Success response lost by network
    Note over C: Deadline exceeded; outcome UNKNOWN
    C->>S: Look up OP-101 through authoritative path
    S-->>C: APPLIED (receipt/version)
    Note over C: Return prior result; do not apply twice
```

A timeout can occur at several points:

- **Before sending:** validation failure or client unable to construct the request. With proof that nothing was sent or executed, this can be a definitive failure.
- **While sending:** socket drop or stream write error; the client cannot be sure whether the server received all bytes.
- **During server execution:** the client hits its deadline while the server continues toward commit.
- **During commit:** a replica, journal, or coordinator responds slowly; write state across members may differ.
- **After commit, before client receives ACK:** the operation finished, but the acknowledgment was lost.
- **After ACK under a given guarantee level:** failover may affect durability if configuration does not protect writes under that failure model; this is a **durability/recovery** issue, distinct from a lost ACK.

Client-measured timeout duration alone cannot pinpoint which step failed. Server logs, traces, and receipts help reconcile, though business decisions should rely on a **pre-designed lookup mechanism**.

## 4. Error Classification Table at the Repository Boundary

The data access layer should classify driver exceptions by committed semantics rather than leaking raw driver exceptions to controllers or collapsing everything into `RuntimeException`.

| Scenario Category | Can Effect Be Determined? | Recommended Representation |
|---|---|---|
| Data rejected before sending | Not applied, provided no attempt was ever sent | `INVALID_INPUT` |
| Unauthorized or business rule definitively rejects | Requested effect not applied within verified scope | `REJECTED` / `FORBIDDEN` |
| Condition/CAS/LWT returns unmet | Check command did not apply a new update | `CONFLICT`; must reconcile against requestId if retrying |
| Database returns valid commit result | Applied per declared ACK level | `APPLIED` with receipt/version |
| Timeout after sending command | Indeterminate | `UNKNOWN_OUTCOME` |
| Disconnection during commit or response | Indeterminate | `UNKNOWN_OUTCOME` |
| Coordinator/writer failover | Depends on command timing | Without proof, `UNKNOWN_OUTCOME` |
| Batch/pipeline error with per-item results | **Partially** applied possible | Per-item results or `PARTIAL/UNKNOWN` status |
| Error reading reconciliation state | **Cannot verify**; does not prove absence | `RECONCILIATION_UNAVAILABLE` |
| `202 Accepted` for async work | Request accepted, not yet complete | `PENDING` with operationId |

Note: `UNAVAILABLE` before sending and `UNAVAILABLE` after sending can have different implications for side effects. Never rely solely on an **error code name** unless the driver or network layer provides solid evidence the operation never reached the server.

### 4.1. Classify by Intent, Not Per Driver Call

Suppose `operationId=OP-101` committed on the first call, but the client lost the ACK. A retry sends `UPDATE ... IF version=7` when the version is now 8, and the server returns `condition not met`.

- **The second retry command:** made no update.
- **Business intent OP-101:** may have **succeeded**.
- **Correct decision:** check OP-101's receipt or state; do not return "delivery failed" simply because the second command didn't match.

This distinction matters far more than choosing between HTTP `409` and `500`.

## 5. Java Contract Expressing Three Outcome Branches

A structured return type ensures application services **never overlook the unknown branch**.

```java
import java.time.Instant;

record OperationId(String value) {}
record ShipmentId(String value) {}
record DeliveryCommand(
    OperationId operationId,
    ShipmentId shipmentId,
    long expectedVersion
) {}

record CommitReceipt(
    OperationId operationId,
    ShipmentId shipmentId,
    long committedVersion,
    Instant committedAt
) {}

enum RejectReason {
    INVALID_INPUT, FORBIDDEN, CONFLICT, NOT_FOUND
}

sealed interface DeliveryOutcome
    permits Applied, Rejected, Indeterminate {}

record Applied(CommitReceipt receipt)
    implements DeliveryOutcome {}

record Rejected(
    OperationId operationId,
    RejectReason reason,
    String publicMessage
) implements DeliveryOutcome {}

record Indeterminate(
    OperationId operationId,
    String statusLocation
) implements DeliveryOutcome {}

interface DeliveryCommandStore {
    // Return Applied only with a receipt from an authoritative source.
    // Must prevent duplicate execution for the same operationId.
    DeliveryOutcome deliver(DeliveryCommand command);

    // Query a sufficiently consistent source; never use a stale cache
    // to conclude an operationId was never committed.
    DeliveryOutcome inspect(OperationId operationId);
}
```

**Crucial point about `inspect`:** not finding the record on a lagging replica does **not** permit fabricating `Rejected(NOT_FOUND)` for the original intent. Without proof the request went unprocessed, `inspect` should return `Indeterminate` or a dedicated "no evidence yet" lookup result. Real systems may use richer state models: `ACCEPTED`, `RUNNING`, `APPLIED`, `REJECTED`, `INDETERMINATE`.

Illustrative application service:

```java
final class DeliveryService {
    private final DeliveryCommandStore store;

    DeliveryService(DeliveryCommandStore store) {
        this.store = store;
    }

    DeliveryOutcome confirm(DeliveryCommand command) {
        // Application layer must check permissions and input before sending.
        DeliveryOutcome result = store.deliver(command);

        if (result instanceof Indeterminate) {
            // Do not assume success, and do not conclude failure.
            // Callers can re-check using operationId.
            return store.inspect(command.operationId());
        }
        return result;
    }
}
```

This pattern only demonstrates the **three-outcome contract**; it omits internal adapter idempotency, timeouts, deadlines, and circuit breakers. Never let `inspect` block indefinitely inside an HTTP request; if verification remains inconclusive, return a pending/unknown status with a follow-up reconciliation path.

### 5.1. Do Not Turn Every Exception into an Arbitrary Result Branch

Flawed approach:

```java
try {
    repository.save(shipment);
    return true;
} catch (Exception ex) {
    return false; // The operation may have committed before the ACK was lost.
}
```

Equally, do not catch every error and label it `UNKNOWN`: application-level validation failures, unauthorized access, or missing required parameters can be definitively resolved before sending.

The adapter layer should track the **request dispatch point**, specific error codes, transaction state, and driver contract. Keep genuinely unknowable cases in `Indeterminate`, and isolate proven rejections so callers do not retry infinitely.

## 6. Idempotency Keys: Reusing the Same Intent Without Creating a New One

When a user clicks "Confirm Delivery," generate a stable identifier for that **intent**. In an HTTP API, for example:

```text
POST /shipments/S-101/deliver
Idempotency-Key: deliv-9d8c7b...
Content-Type: application/json

{"expectedVersion": 7, "proofId": "P-101"}
```

If the response is lost, the client **resends the same key and payload**, rather than generating a fresh key per attempt. The server uses the key to recognize the earlier operation and either replay the committed result or continue reconciliation.

An effective idempotency key requires:

- **Clear scoping:** e.g., by tenant, user, or command type, preventing cross-actor collisions.
- **No silent payload mutation:** same key with a different body must be rejected or handled via an explicit error contract.
- **Unique/atomic guard:** concurrent requests with the same key cannot produce two effects.
- **Informative receipt:** store `operationId`, `requestHash`, status, resulting version, and commit timestamp.
- **Retention policy:** the receipt must outlive the client retry/reconciliation window; high-value business effects may require longer retention.
- **Authoritative backing:** receipts and effects must share a sound recovery path; keeping keys only in an evictable cache is insufficient.
- **Reconciliation support:** on timeout, the caller must be able to query that exact `operationId`'s status without guessing.

### 6.1. The Most Important Atomicity Boundary

If storing `processed operationId` and applying the business change are **two separate commands**, failure windows remain:

```text
1. Write marker "OP-101 done"
2. Process crashes
3. Shipment status never updated
```

When the client retries, the marker claims completion even though the main effect never occurred. Reversing the order fails too:

```text
1. Update shipment status
2. Process crashes
3. Never wrote marker OP-101
```

A retry can then repeat the effect. Therefore, for commits that must occur at most once in business terms, **persist the effect and the receipt/idempotency marker within the same atomic boundary**, or use a stateful protocol/workflow with explicit reconciliation when atomicity is unavailable.

This is a **data and transaction design** requirement, not simply adding a UUID to an HTTP header.

### 6.2. When Is a Natural Upsert Safe to Repeat?

Some operations are **naturally data-idempotent**. For example, writing the same fixed value to the same key without updating `updatedAt` to request time or firing extra side effects is generally safer to repeat than `INCR` or "increment delivery count."

Still, check the details:

- `SET status=DELIVERED` may converge on the same final value, yet **emitting an email on every attempt** is not idempotent.
- `INSERT` with the same partition and primary key in Cassandra converges on one row, though timestamps, TTLs, and emitted events may differ.
- `MERGE` in Neo4j can avoid recreating a node under a uniqueness constraint, yet `ON MATCH` clauses or external side effects can still run multiple times.
- MongoDB `upsert` can create a single document by unique key, while multi-document dependencies still require transactions or proper conditions.
- Redis `SET NX` ensures a key is created only when absent, yet cannot make an external bank transfer atomic.

**Field-level idempotency** does not equal **end-to-end workflow exactly-once**.

## 7. HTTP and APIs: "Unknown" Must Not Be Presented as "Failed"

An API contract can separate:

| API Outcome | Illustrative HTTP | Meaning for Client |
|---|---|---|
| Committed with receipt | `200 OK` or `201 Created` by operation type | No need to resend intent |
| Accepted for async processing | `202 Accepted` | Provides `operationId` to poll; **not** declaring completion |
| Definitely invalid input, unexecuted | `400 Bad Request` or `422` per contract | Fix input, do not auto-retry |
| Confirmed conflict | `409 Conflict` | May require re-reading data; check duplicate operation |
| Resource absent at authoritative source | `404 Not Found` per scope | Does not imply a prior write never committed |
| Unavailable / gateway timeout | `503` or `504` per failing layer | **Do not** assume side-effect operations never ran |
| Sent write outcome unverifiable | `202` with `UNKNOWN/PENDING` status, or error carrying operationId | Must provide lookup/reconciliation; do not create a new intent |

`202 Accepted` is meant for requests durably accepted and tracked for asynchronous execution. If a request **was never received** and the server holds no durable receipt/status, never falsely report "accepted" just to hide a timeout. An alternative design returns `503/504` with an `operationId` and lookup instructions; what matters is **accurate semantics and reconcilability**, not forcing a single status code.

Sample response for an API that truly manages operation status:

```json
{
  "operationId": "OP-101",
  "state": "PENDING_VERIFICATION",
  "statusUrl": "/operations/OP-101",
  "retryAfterSeconds": 2
}
```

`GET /operations/OP-101` must require authentication and expose status only to the authorized tenant/user. It should read from a sufficiently consistent source and path, never concluding `FAILED` from a lagging projection. Once commit is confirmed, the response can include `committedVersion`, `resultId`, and the stored business outcome.

## 8. MongoDB: Write Concern Timeouts, Retryable Writes, and Unknown Commits

The MongoDB driver provides multiple distinct signals:

- A successful `insertOne`/`updateOne` under the configured **write concern** confirms the acknowledgment criteria were satisfied at that level.
- `MongoWriteException` with a specific server code indicates command rejection (e.g., validation/unique constraint), though **key semantics** and prior-attempt completion still need checking.
- **Write concern errors/timeouts** can happen when the primary already applied the write but the requested replica/journal acknowledgments failed to arrive within the wait window. **Do not assume the write didn't happen**.
- Socket errors, disconnects, or timeouts after dispatch can leave the outcome unknown.
- Inside transactions, a **commit timeout/lost response** can leave uncertainty about whether the transaction committed. Drivers/specs attach retry and unknown-commit error labels in applicable situations; follow driver-recommended handling and cap retries appropriately.
- In batch/bulk writes, item-level results may exist where some items applied and others failed. Do not treat a single exception as an automatic full-batch rollback.

### 8.1. Java Example: Conditional Updates Are Not Complete Idempotency Receipts

```java
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Updates.*;

final class MongoShipmentStatusAdapter {
    private final MongoCollection<Document> shipments;

    MongoShipmentStatusAdapter(MongoClient client) {
        this.shipments = client.getDatabase("shipping")
            .getCollection("shipments")
            .withWriteConcern(WriteConcern.MAJORITY);
    }

    boolean tryAdvance(String shipmentId, long expectedVersion) {
        UpdateResult result = shipments.updateOne(
            and(eq("_id", shipmentId), eq("version", expectedVersion)),
            combine(
                set("status", "delivered"),
                inc("version", 1)
            )
        );
        return result.getMatchedCount() == 1;
    }
}
```

In this example:

1. **Success with a match** confirms the version condition held; you must still understand the write concern level and stored data.
2. **Matched count 0** confirms this command modified no document. Yet if this is a retry after a prior request already bumped the version, `0` **does not prove the original intent failed**.
3. **Disconnect/timeout:** cannot return `false` to mean "unwritten."
4. Updating `status` still requires enforcing business transition rules, authorization, and data types.

To support clean retries, include `operationId` in the evidence model and persist receipts alongside effects in **the same transaction** (where multi-document transactions are supported), or model a single-document aggregate with matching update conditions. A single `lastOperationId` field is also insufficient if subsequent operations overwrite it while an older request retries; retain operation history and lookup capability per your retry window.

### 8.2. Driver Retries Do Not Replace Domain Idempotency

MongoDB `retryWrites=true` supports eligible write operations under compatible driver and deployment settings. It does not generate an `operationId` spanning `create order → deduct stock → send email`, nor guarantee external side effects execute once.

For transactions, error labels such as `UnknownTransactionCommitResult` indicate an uncertain commit outcome requiring dedicated commit-retry handling. Where the driver supports retrying commits, bound it within deadlines and still reconcile against the authoritative source if unresolved. Never catch a commit error and restart an **entire non-idempotent workflow body** without checking receipts.

### 8.3. Never Conclude "Unwritten" Because a Secondary Hasn't Seen It

An immediate `secondaryPreferred` read returning empty after a timeout may simply reflect replica lag. To confirm an outcome, look up `operationId` using an appropriate read policy, understanding read concerns, sessions, and the original write concern. Even finding nothing on a valid read must be interpreted carefully: the request might still be in flight, inside a transaction, or not yet committed.

## 9. Redis: Lost OKs, Non-Idempotent Operations, and Failover

Redis highlights this hazard sharply because commands like `INCRBY`, `LPUSH`, or `XADD` produce cumulative effects when repeated.

```text
INCRBY shipment:delivered-count 1
  -> Server executes increment
  -> ACK lost
  -> Java retries INCRBY 1
  -> Counter increments a second time
```

You cannot fix this by "retrying faster" or simply wrapping in `MULTI/EXEC`. Redis transactions provide Redis-model atomicity guarantees, not SQL-style rollback on every runtime failure; if the client loses the `EXEC` reply, it still may not know whether the transaction ran. Pipelines can likewise leave partial command outcomes when a connection drops.

### 9.1. Lua Script: Idempotent Within a Single Redis Execution

An **illustrative** pattern stores an operation-keyed receipt alongside the counter update in one Lua script:

```lua
-- KEYS[1] = counter, KEYS[2] = operation receipt
-- ARGV[1] = increment amount, already validated positive
local old = redis.call('GET', KEYS[2])
if old then
    return old
end

local total = redis.call('INCRBY', KEYS[1], tonumber(ARGV[1]))
redis.call('SET', KEYS[2], tostring(total))
return tostring(total)
```

Within a single Redis instance, Lua executes atomically relative to other commands per Redis's execution model. If the client retries **the same operation ID**, the script returns the stored receipt instead of incrementing again—**so long as the receipt remains in the same authoritative dataset**.

Practical constraints:

- In **Redis Cluster**, involved keys must map to the same hash slot, e.g., `counter:{tenant-101}` and `receipt:{tenant-101}:OP-101` when one script accesses both.
- This snippet assumes all effects live inside Redis and `ARGV[1]` is pre-validated; external payment APIs cannot participate atomically here.
- Lua scripts prevent interleaving with other commands, yet **do not automatically roll back** earlier writes if a later command in the script errors. Validate types and error conditions before mutating state; this snippet illustrates only the happy path.
- The simplified script omits payload hashing. Production code must detect **same operationId with different payload** and return a conflict rather than replaying an unrelated receipt.
- Receipts must be retained long enough; if deleted via `DEL`, TTL expiration, or eviction while the counter remains, late retries can double-increment.
- Lua atomicity **does not guarantee** both counter and receipt survive crashes/failovers unless persistence and replication meet requirements.
- If the script's ACK is lost, inspect the receipt on a sufficiently consistent source before deciding; a post-failover cache miss does not prove the command never ran.

### 9.2. Sentinel/Cluster Failovers Increase Uncertainty

When an old master executes a command and disconnects before replicating it to the new master, a previously observed result can disappear after failover depending on Redis configuration. That is a **durability-of-ACK** issue, separate from **whether the client received the ACK**. Evaluate AOF/RDB settings, replica ACKs, failover behavior, and recovery policies per data criticality.

Do not assume `WAIT` or `WAITAOF` (where supported) turns every Redis operation into a business-level exactly-once transaction. Those commands govern replication/persistence acknowledgments under specific semantics; they do not bind an HTTP request atomically to another service's side effects.

### 9.3. Redis Cache Differs from a Source of Truth

If Redis only caches order status, failing to find a key after a timeout **proves nothing** about whether a MongoDB write failed. Reconcile against the **authoritative source**. Conversely, when Redis is the primary store for an operation, define durability, TTL, retention, and receipt storage appropriately; never pretend Redis is "just a cache" when it holds the sole record of an outcome.

## 10. Cassandra: Replica ACK Counts Differ from Business Intent State

Cassandra uses a coordinator and replication model; the Java driver sends statements with a **consistency level** such as `LOCAL_ONE` or `LOCAL_QUORUM`. A timed-out write may have been applied on a subset of replicas without gathering enough ACKs for the requested CL, or it may have succeeded with the response lost in transit.

Situations to distinguish:

| Situation | What Can Be Inferred? | What Must Not Be Inferred? |
|---|---|---|
| `Unavailable` when coordinator determines insufficient replicas before valid dispatch | This attempt may be known unexecuted based on specific driver/server details | That prior operations with the same ID never committed |
| `WriteTimeout` | Required replica responses did not arrive within the CL timeout | That zero replicas received or applied the mutation |
| `WriteFailure` | Errors reported during the write path | That all replicas retained old state |
| Statement succeeds at `LOCAL_QUORUM` | Enough replicas acknowledged per CL | That all replicas fsynced under every config or all DCs synced |
| LWT returns `[applied] = false` | This attempt's CAS condition did not hold | That the prior intent failed if this is a retry after a lost ACK |
| Multi-operation batch | Behavior depends on batch type, partitions, and transaction scope | Arbitrary ACID transactions across all partitions and services |

Error labels and certainty levels must be interpreted per **driver version, statement type, dispatch evidence, and contract**, rather than applying a blanket rule treating every exception as `UNKNOWN`.

### 10.1. CQL Conditional Update Example

Suppose `shipment_state` stores `shipment_id` and `version` in the same row:

```sql
UPDATE shipment_state
SET status_code = ?, version = ?
WHERE shipment_id = ?
IF version = ?;
```

LWT `IF version = ?` lets the server arbitrate the update condition. The application must inspect `[applied]`. Still, if the first attempt commits and its response drops, retrying with the old expected version yields `[applied] = false`. Verifying whether the original operation succeeded still requires an **operationId-keyed receipt** or reliable reconciliation.

Java illustration:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

final class CassandraConditionalWriter {
    private final CqlSession session;
    private final PreparedStatement update;

    CassandraConditionalWriter(CqlSession session) {
        this.session = session;
        this.update = session.prepare(
            "UPDATE shipment_state "
          + "SET status_code = ?, version = ? "
          + "WHERE shipment_id = ? IF version = ?"
        );
    }

    boolean tryAdvance(String id, long previousVersion) {
        var row = session.execute(update.bind(
            "delivered",
            previousVersion + 1,
            id,
            previousVersion
        )).one();

        if (row == null) {
            throw new IllegalStateException("missing LWT result");
        }
        return row.getBoolean("[applied]");
    }
}
```

This illustrates **a single LWT command**, not a complete idempotency system. If `execute` times out, this method does **not** return `false`: the adapter must classify the thrown exception. To couple a receipt with an update at the same source, verify your data model and actual atomicity boundaries; never assume writing a receipt in a different partition within a batch provides full cross-partition atomicity.

### 10.2. Prevent Counters and TTLs from Turning Retries into Bugs

Cassandra writes are upsert-oriented, yet **not every operation is idempotent**. With counters, a repeated increment adds again. With mutations assigning a fresh TTL or write timestamp per attempt, effects can differ even when primary key and values look identical.

Using an event ID as a clustering key prevents inserting multiple rows on replay, though timestamp/TTL rules and downstream consumer side effects still require attention. An event published twice by the app can still trigger two emails if consumers aren't idempotent.

## 11. Neo4j: Uncertain Commits and Re-Executable Transaction Callbacks

Neo4j Java Driver supports **managed transactions** such as `Session.executeWrite(...)`, which can retry transaction functions on eligible retryable errors per driver policy. When the server commits but the ACK is lost, the application must still account for **unknown commit outcomes** per connection and transaction semantics.

Java example:

```java
import java.util.Map;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

final class Neo4jDeliveryWriter {
    private final Driver driver;

    Neo4jDeliveryWriter(Driver driver) {
        this.driver = driver;
    }

    void markDelivered(String shipmentId) {
        try (Session session = driver.session(
                SessionConfig.forDatabase("neo4j"))) {
            session.executeWrite(tx -> {
                tx.run(
                    "MATCH (s:Shipment {id: $id}) "
                  + "SET s.status = 'delivered'",
                    Map.of("id", shipmentId)
                ).consume();
                return null;
            });
        }
    }
}
```

This is a **state-assignment** operation that repeats cleanly with respect to the property value; the snippet omits versioning, unique constraints, external effects, and receipts. Crucially, **never do this inside the callback**:

```java
session.executeWrite(tx -> {
    tx.run("...").consume();
    externalPaymentGateway.charge(); // Wrong: callback can re-run.
    return null;
});
```

If the callback retries after a transient error, side effects outside Neo4j can execute twice. Persist an event/outbox or operation status inside the **same Neo4j transaction** when Neo4j is the authoritative source, then trigger external effects via an idempotent workflow.

For intents like "create a relationship at most once," combine business identity modeling, uniqueness constraints, and transaction checks. `MERGE` helps, yet does not replace uniqueness constraints or update preconditions under contention.

### 11.1. Bookmarks Are Not Commit Receipts for Other Services

Neo4j bookmarks/causal contexts organize causal reads across clusters and drivers. However, a Neo4j bookmark does not prove an event from MongoDB has been relayed to Neo4j, nor does it make an external HTTP call atomic with the graph transaction.

For projections fed from another source, "new relationship not visible" can simply mean lag; never use an empty projection result as proof that the source operation failed.

## 12. Multiple Stores: One Succeeding Step Does Not Complete the Workflow

A Java workflow may perform:

```text
1. MongoDB: set shipment status = delivered
2. Cassandra: append delivery event
3. Redis: refresh cache
4. Neo4j: update route graph
5. Payment service: disburse partner payout
```

If step 1 commits and step 2 times out, we cannot declare the entire workflow successful. If step 2 wrote but lost its ACK, generating a fresh event ID on retry duplicates the event. If payment succeeds and the app crashes before recording it, another payment call can pay twice.

Define explicit workflow milestones:

| Milestone | Meaning | Evidence |
|---|---|---|
| `ACCEPTED` | System accepted request for processing | Durable command/operation record |
| `SOURCE_COMMITTED` | Change committed at authoritative source | Receipt and committed version |
| `EVENT_PUBLISHED` | Event accepted by broker/transport per guarantee | Outbox/broker acknowledgment |
| `PROJECTION_APPLIED` | Cassandra/Neo4j/Redis replicas processed it | Consumer checkpoint and eventId |
| `EXTERNAL_EFFECT_CONFIRMED` | External system confirmed side effect | Receipt or key-based status lookup |
| `COMPLETED` | All mandatory business steps finished | Workflow state and per-step evidence |

A UI screen may show "delivered" at `SOURCE_COMMITTED` even while projections catch up; a bonus workflow may wait for `EXTERNAL_EFFECT_CONFIRMED`. Document exact conditions rather than letting HTTP 200 mean multiple conflicting things.

### 12.1. Outbox and Idempotent Consumers

When the authoritative store supports transactions, persist the business change and outbox record **within the same atomic boundary**:

```mermaid
flowchart TB
    API[Java business command] --> TX[Atomic state and outbox write]
    TX --> DB[(Authoritative store)]
    DB --> RELAY[Outbox relay]
    RELAY --> BUS[Durable event transport]
    BUS --> C[(Cassandra history)]
    BUS --> N[(Neo4j projection)]
    BUS --> R[(Redis cache invalidation)]
    C --> CHECK[Checkpoint and reconciliation]
    N --> CHECK
    R --> CHECK
```

An outbox reduces the risk of committing at the source and crashing before publishing an event. Still, the relay may re-publish a message if it sent it yet failed to mark the outbox row sent. Consumers must therefore deduplicate safely by `eventId`, apply only newer versions when appropriate, and persist checkpoints.

An outbox **does not** bring an external payment call outside MongoDB or Neo4j into the local transaction. External side effects require destination-side idempotency and operation-ID reconciliation.

### 12.2. Sagas and Compensations Also Have Indeterminate Outcomes

When transactions cannot span services, a saga coordinates forward steps and compensating actions—for instance, releasing reserved inventory if payment fails.

Releasing inventory is **a new operation** that can itself time out or yield an unknown outcome. Never equate "sent cancellation request" with "compensated"; require receipts and reconciliation. Log both original and compensating operations for auditing.

## 13. Proper Retries: Preserve Intent and Bound Load

A retry is justified only when:

1. The failure falls into a retryable class per the driver and contract.
2. The operation is read-only or safely repeatable via `operationId`.
3. **Overall deadline** and attempt budgets still have room.
4. Backoff, jitter, and concurrency limits prevent retry storms.
5. Every fallback preserves access control, consistency levels, and business correctness.

Illustrative application algorithm:

```text
Given command, stable operationId, deadline, retryBudget:

1. Validate and authorize.
2. Execute using the SAME operationId.
3. If APPLIED with authoritative receipt: return success.
4. If definite REJECTED: return business rejection.
5. If UNKNOWN: inspect SAME operationId.
6. If inspection yields APPLIED: return previous receipt.
7. If inspection proves REJECTED: return rejection.
8. If still UNKNOWN and safe/time remains: retry same command
   using bounded backoff with jitter.
9. On deadline: return UNKNOWN/PENDING with status URL;
   retain the operation for durable reconciliation if supported.
```

Not every unknown command can be retried. If `INCRBY` increments points without an idempotency marker or rollback, retrying risks doubling the effect. When retry safety cannot be proved, **prefer reconciliation and reporting indeterminate status**.

### 13.1. Retry Configuration Does Not Automatically Make an Operation Safe

```java
import java.time.Duration;

record RetryPolicy(
    int maxAttempts,
    Duration initialBackoff,
    Duration deadline
) {
    RetryPolicy {
        if (maxAttempts < 1) throw new IllegalArgumentException("attempts");
        if (initialBackoff.isNegative() || deadline.isNegative()) {
            throw new IllegalArgumentException("duration");
        }
    }
}

final class OutcomeDecisions {
    static boolean terminal(DeliveryOutcome result) {
        return result instanceof Applied
            || result instanceof Rejected;
    }

    static boolean reconcile(DeliveryOutcome result) {
        return result instanceof Indeterminate;
    }
}
```

This is a configuration model, not a complete retry engine. Production engines require monotonic clocks for deadlines, jitter, cancellation, interruption handling, queue bounds, and driver exception classification. Never `Thread.sleep` indefinitely on an HTTP worker thread simply because commit status isn't verified yet.

### 13.2. Read Retries Differ from Write Retries

Pure reads do not mutate state and are easier to retry, yet still require checking scan costs, replica lag, and snapshot expectations. If a cache read returns empty, do not infer the prior write didn't commit. Even an HTTP GET in an app might trigger cache population or external effects; isolate such side effects from auto-retried callbacks.

## 14. Reconciliation: Choosing the Right Evidence and Read Source

After a timeout, the app might call `GET /shipments/S-101`. Seeing `status=delivered` alone does not prove **OP-101** performed it: another request could have produced that state. Conversely, a cache or replica missing the record does not prove OP-101 failed.

Receipts should tie directly to intent:

```text
operationId = OP-101
requestHash = hash(canonical original command)
aggregateId = S-101
state = APPLIED
committedVersion = 8
resultId = delivery-receipt-101
```

Commit receipts within the authoritative boundary so they survive every failure mode the API promises to guard against. Async workflows may add `RUNNING`, `PENDING_RETRY`, `NEEDS_RECONCILIATION`, and `COMPENSATING`.

### 14.1. Not Seeing an Operation Does Not Prove It Never Ran

When `inspect(operationId)` returns empty, possible reasons include:

- The request never reached the server.
- The request is still running or not yet committed.
- The reader hit a lagging replica.
- The receipt was removed by TTL, eviction, or retention cleanup.
- Wrong scope/tenant or mismatched request hash.
- The source was restored to a backup predating execution.

Until these possibilities are ruled out, the accurate result is **insufficient evidence**, never fabricated `Rejected(NOT_FOUND)`.

### 14.2. Rules for Repeated Idempotency Keys

| Case | Response |
|---|---|
| Same key, same payload, already APPLIED | Return stored receipt |
| Same key, same payload, currently RUNNING | Return in-progress status; do not create a second effect |
| Same key, different payload | Explicit conflict; do not execute the new payload |
| Two concurrent requests with same key | Exactly one execution wins within the atomic boundary |
| Old key after receipt expiration | Follow key-retention policy; avoid duplicate side effects |
| After failover | Query authoritative source with appropriate durability and consistency |

An in-JVM `ConcurrentHashMap` fails across restarts and multiple application replicas. If clients may retry hours or days later, operation-record retention must match that window and business impact.

## 15. Unknown Outcomes Differ from Non-Durable Data

Two independent failure modes exist:

- **Lost ACK:** the server may have committed, while Java never learns of it.
- **ACK received, data lost in a crash:** the chosen write concern/replication/persistence settings did not survive the realized failure mode.

For example, Redis returns `SET OK`, then crashes before its scheduled AOF fsync. MongoDB may ACK `w:1` before writes replicate to a majority. Cassandra consistency levels determine replica responses, while commit-log sync follows storage configuration. A Neo4j database commit does not mean an external payment committed.

Idempotency keys **do not replace durability**. If both marker and effect vanish after failover, a prior request may re-execute after the client already received an ACK. Align RPO/RTO, journaling, replication, backups, and external reconciliation.

**Promise only what your actual evidence supports**—never market "command received" as "durable across every disaster."

## 16. Observing and Handling Prolonged Unknown Operations

Returning `UNKNOWN` without lookup paths or reconciliation ownership leaves operations incomplete despite clean theoretical classification. Maintain metrics and investigative runbooks.

| Metric | Meaning |
|---|---|
| `write_applied_total` | Confirmed completed operations by business type |
| `write_rejected_total` | Definitively rejected operations, classified by reason |
| `write_unknown_total` | Calls ending without a definitive client conclusion |
| `pending_reconciliation` | Operations awaiting verification after HTTP request completion |
| `reconciliation_latency_p95/p99` | Time from UNKNOWN to verified outcome |
| `duplicate_request_total` | Repeated encounters of the same idempotency key |
| `payload_key_conflict_total` | Same key reused with differing payloads |
| `retry_attempts_total` | Retry load and failure causes |
| `commit_timeout_total` | Timeouts during commit or write-concern wait |
| `projection_lag` | Replica delay, kept separate from write failures |
| `external_effect_unknown_total` | External side effects with uncertain completion state |

Avoid placing raw `operationId`, `customerId`, monetary amounts, or personal data into high-cardinality metric labels. Store investigative identifiers in access-controlled logs/traces with proper retention; keep aggregate dashboard tags bounded (`command_type`, `error_class`, `adapter`).

### 16.1. Runbook for Long-Stuck Operations

1. Verify `operationId`, tenant, command type, and input hash.
2. Query the persisted operation receipt/ledger at the authoritative source.
3. Inspect dispatch timestamps, driver errors, and failover events.
4. If an APPLIED receipt exists: return the prior result; never re-execute the effect.
5. If REJECTED evidence exists: close with the business rejection reason.
6. If still UNKNOWN: preserve state, set a reconciliation deadline, track in a durable queue, or escalate on expiry.
7. Check outbox and consumers to distinguish committed source state from lagging projections.
8. For external side effects like payments, query the partner by idempotency key before compensating or retrying.
9. Once resolved, record root cause and add regression fault tests.

Never bulk-convert lingering UNKNOWN operations into FAILED at end of day; doing so erases traces of charges, reservations, or events that actually occurred.

## 17. Fault Injection: Intentionally Dropping ACKs After Commit

A "database returns error" test fails to exercise the most dangerous case: **the database commits, and the client loses the ACK**. Test pre-commit, in-commit, and post-commit boundaries.

### 17.1. Test Matrix

| ID | Scenario | Expected Outcome |
|---|---|---|
| E1 | Validation rejects before sending | REJECTED, no effect |
| E2 | Stale version update, condition definitively rejected | Current command unapplied; inspect prior op if retrying |
| E3 | Connection fails before confirming server receipt | Do not guess committed; classify per evidence |
| E4 | Server commits, proxy drops ACK | UNKNOWN, reconciled to APPLIED, no duplicate effect |
| E5 | Timeout waiting for replicas or commit | Do not assume entire write failed |
| E6 | Retry same key and payload | At most one effect, identical receipt |
| E7 | Retry same key with different payload | Conflict; new payload rejected |
| E8 | Two concurrent requests with same operationId | Only one gains execution rights |
| E9 | MongoDB write concern timeout / primary failover | Separate commit uncertainty from condition rejection |
| E10 | Redis `INCRBY` succeeds, ACK lost | Marker-backed retry avoids double increment within durability guarantees |
| E11 | Redis master failover, lagging replica receipt | Missing receipt not treated as unapplied |
| E12 | Cassandra `WriteTimeout` at `LOCAL_QUORUM` | Do not infer zero replicas applied |
| E13 | Cassandra LWT commits, retry sees `[applied]=false` | Do not conclude original intent failed from retry result |
| E14 | Neo4j managed transaction callback re-runs | No duplicate emails or payments |
| E15 | Outbox published, relay crashes before checkpoint | Consumer never applies event twice |
| E16 | Projection lags behind source state | Never return FAILED from a single replica/cache read |
| E17 | UNKNOWN exceeds HTTP deadline | Client receives lookup endpoint and durable reconciliation |
| E18 | Receipt TTL expires earlier than retry window | Test exposes duplicate risk |
| E19 | Source restored from older backup | Reconciliation rules exist against external service effects |
| E20 | Compensating a committed effect | Dedicated compensating op with its own receipt and state |

Perform fault injection only in authorized environments using synthetic data, proxies, or controlled hooks. Never disrupt production databases to practice error handling.

### 17.2. Independent Reconciliation Ledger

Example test tracking log:

```text
operationId  expectedEffect   clientObserved
OP-101       deliver S-101    APPLIED
OP-102       deliver S-102    TIMEOUT
OP-103       deliver S-103    TIMEOUT
OP-104       deliver S-104    REJECTED
```

After recovery, verify:

- How many operations actually committed in the authoritative source?
- How many TIMEOUTs correspond to APPLIED?
- Did any operation cause **two business effects**?
- Was any command marked FAILED due to reading a stale replica?
- Were any operations left unreconciled merely because the HTTP connection closed?
- Which events/projections remain pending and how long until convergence?
- Did inventory, payment, and access-control invariants hold?

Counting HTTP 200 responses is insufficient. Inspect **final source state**, per-operation receipts, and cross-store consistency.

### 17.3. Preventing Retry Storms During Failover

Suppose 500 concurrent requests time out, and each automatically retries three times across multiple layers. A recovering cluster can immediately face thousands of attempts and reconciliation reads.

Enforce end-to-end deadlines, retry caps, backoff/jitter, queues, and bulkheads/circuit breakers where appropriate. When a deadline expires, return an honest status and hand reconciliation to a durable workflow instead of holding HTTP connections open indefinitely.

## 18. Common Anti-Patterns

| Anti-Pattern | Consequence | Fix |
|---|---|---|
| `catch (Exception) { return false; }` | Post-commit timeouts reported as failures | Return APPLIED/REJECTED/INDETERMINATE explicitly |
| Retries generate new requestIds | One intent causes multiple effects | Keep idempotency key and payload stable |
| Storing keys only in JVM memory | Restarts or multiple instances lose state | Persist keys in a suitably durable store |
| Separate commands for marker and effect | Mid-flight crashes cause inconsistency | Same transaction/atomic scope or reconciliation workflow |
| Redis cache GET used to verify MongoDB write | Cache lag causes false failures | Read receipts from the authoritative source |
| Mapping every duplicate key to 409 | Valid retries treated as errors | Check request hash and receipt |
| Treating LWT `[applied]=false` as never committed | Retry after commit returns false | Inspect operation first |
| Blindly retrying Redis `INCR` | Counter increments multiple times | Scripts/idempotency and adequate persistence |
| Calling payments inside Neo4j callbacks | Callback re-runs charge twice | Outbox and payment idempotency |
| Sending email before source commit | Email arrives despite absent data | Commit source first, then publish durable event |
| Returning `202` without persisting the operation | Client cannot reconcile | Durable status record and status endpoint |
| Overly short receipt TTL | Late retries re-execute effects | Align retention with business contract |
| Assuming batches are always all-or-nothing | Applied items get ignored | Reconcile per item/sub-operation |
| Infinite retries on "transient errors" | Retry storms, database congestion | Deadlines, retry budgets, backoff, and load limits |

## 19. Hands-On Exercise: Double Timeout During Delivery Confirmation

A Java service uses MongoDB as the authoritative shipment store; Cassandra stores event history, Redis caches UI state, and Neo4j maintains shipping route graphs. Upon confirming delivery, the service calls an external rewards system.

Sequence of events:

1. An operator submits `operationId=OP-501`, `shipmentId=S-501`, `expectedVersion=12`.
2. MongoDB commits delivery state `version=13`, but the ACK to Java is lost.
3. The user clicks "Confirm" again using the same operationId.
4. Redis still holds `version=12`.
5. The Neo4j consumer has not yet applied the event; Cassandra may have received it.
6. The rewards service may have received the first attempt's call, though its response was also lost.

**Tasks:**

1. Determine the outcome of the first attempt **from Java's perspective**, contrasting it with the committed MongoDB truth.
2. Design an operation record storing `operationId`, request hash, shipment ID, committed version, workflow state, and updated timestamp.
3. Write Java interfaces for `submitDelivery` and `inspectOperation` with explicit outcome branches.
4. Explain how to guarantee two attempts with OP-501 never emit two events or grant rewards twice.
5. Identify the correct source to read for reconciliation; why doesn't Redis version 12 prove the write failed?
6. Design an idempotent outbox/consumer pipeline for Cassandra and Neo4j.
7. Propose an HTTP response when no final conclusion is available yet, alongside an operation lookup mechanism.
8. Design at least eight test cases covering lost ACK, concurrent retry, same key/different payload, failover, projection lag, and rewards gateway failure.
9. If the payment/rewards side already processed the call yet lost its ACK, how do you verify the result using the same idempotency key rather than sending a new command?

**Evaluation criteria:** solutions must separate commit evidence, rejection evidence, and indeterminate state; define atomic boundaries; and specify concrete retry/reconciliation flows instead of guessing from timeouts.

## 20. Checklist for Java Applications Accessing NoSQL

Before deploying commands with side effects, verify:

1. Three distinct outcomes exist: **APPLIED**, **definitive REJECTED**, **UNKNOWN_OUTCOME**.
2. Pre-send validation, conflicts, transport failures, write timeouts, and commit errors are classified by evidence.
3. The same intent always reuses the same `operationId` and payload; mismatched payloads are rejected.
4. Receipts/markers and business effects are guarded by a transaction, atomic scope, or reconcilable workflow.
5. An `operationId` lookup path exists at a consistent source; never infer from replica/cache misses.
6. Team understands MongoDB write concern/commits, Redis commands/persistence, Cassandra CL/LWT, and Neo4j managed transactions.
7. Retries enforce deadlines, attempt limits, backoff/jitter, and overload protections.
8. External non-idempotent side effects never sit inside retryable callbacks.
9. Outbox, consumers, and projections maintain checkpoints, versions, and deduplication.
10. HTTP status reflects reality; `202` is used only for accepted/tracked work, and `504` never asserts non-commit.
11. Logs, metrics, and runbooks exist for prolonged UNKNOWN states.
12. Tests cover **server commit + lost ACK** and concurrent duplicate-key submissions.
13. Receipt retention/durability exceeds the retry window.
14. Business invariants hold across crashes, failovers, replica lag, and backup restores.

**Conclusion:** A failed database call and an unexecuted business operation are **two different things**. Without definitive proof, the accurate status is **unknown completion**, not "failed." Resilient designs preserve intent identifiers, guard effects alongside receipts, reconcile from authoritative sources, and never duplicate business side effects just because a response went missing.
