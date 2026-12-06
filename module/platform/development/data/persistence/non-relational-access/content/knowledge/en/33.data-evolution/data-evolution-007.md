# Dual Writes and the Risk of Partial Success

> **Chapter: Data Evolution.** In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications access NoSQL stores such as MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph). When changing data models, migrating stores, or building specialized read models, a single business request may need to update **two or more places**. This lesson analyzes why that operation can partially succeed, how to choose transaction boundaries, and how to design resilient synchronization flows.

## 1. The Problem Appears Even When Every Store Works Properly

Suppose a Java API receives a request to confirm order `O-42`. MongoDB holds the primary order state; Redis caches fast lookups; Cassandra stores event history; Neo4j serves customer–order relationships. A naive initial implementation might look like:

```java
// Illustrates an error-prone implementation, not recommended code.
void confirmOrder(String tenantId, String orderId) {
    mongoOrders.updateStatus(tenantId, orderId, "CONFIRMED");
    redisOrderCache.put(tenantId, orderId, "CONFIRMED");
}
```

MongoDB returns success, but Redis times out. Now the authoritative database stores `CONFIRMED`, while the cache still holds `PENDING`. If Java throws an exception, the client may consider **the entire request failed** and retry. That retry can trigger duplicate side effects if the business flow also issues invoices, increments counters, or sends notifications.

Reversing the order to call Redis before MongoDB does not solve the issue: the cache could hold `CONFIRMED` even though the source database rejects the update. Adding `try/catch` or increasing timeouts likewise does not turn two calls to two separate systems into **an atomic transaction**.

**Dual write** occurs when a single logical action produces write effects in two storage systems or two destinations that can fail independently. This could be MongoDB + Redis, MongoDB + Cassandra, MongoDB + Neo4j, database + event broker, or **old table + new table even within one engine** if transaction scope does not cover both.

**Partial success** happens when at least one effect becomes durable/visible while another effect fails, remains incomplete, or has an unknown outcome. This differs from a simple connection failure and requires an explicit business contract.

### Contract for an Order Confirmation

Before writing code, distinguish three outcomes:

| Aspect | Correctness Condition | Guarantee Scope |
|---|---|---|
| Source state | Order `O-42` transitions from `PENDING` to `CONFIRMED` **once in business terms** | At the authoritative write source |
| Derived data | Cache, event history, and graph eventually reflect the new state | Within the published synchronization budget |
| API response | Client knows whether the request was accepted, rejected, or has an uncertain outcome | Requires idempotency and ambiguous-commit handling |

If requirements demand every system reflect the exact same state *the instant HTTP returns*, the system needs stronger, costlier mechanisms and likely an architectural redesign. Never implicitly turn an **eventual consistency** guarantee into an **atomic consistency** promise merely by calling two APIs sequentially.

## 2. Timeline and Failure Windows

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Java API
    participant M as MongoDB
    participant R as Redis
    C->>A: Confirm O-42
    A->>M: Update order to CONFIRMED
    M-->>A: Commit acknowledged
    Note over A,R: Process may crash here
    A->>R: Update cache
    R--xA: Timeout
    A-->>C: 500 / unknown outcome
    Note over M,R: Source changed, cache may or may not have changed
```

Even with a single write call, a timeout does not prove the server ignored the write: the server may have committed and lost the response. With two targets, true state is even harder to infer.

| State A (Source) | State B (Target) | Common Scenario | Required Action |
|---|---|---|---|
| Not written | Not written | Validation error or pre-write failure | Return appropriate error; emit no false events |
| Written | Not written | Crash after A commit, network failure to B | Record pending sync work; retry from trusted source |
| Not written | Written | Wrote B first, then A failed | Correct/compensate B per contract; never treat B as truth |
| Written | Written | Both succeeded | Still check write ordering, versions, and validation scope |
| **Unknown** | Unknown/written | Timeout at commit or lost response | Query by idempotency key; never blindly retry |

Additional failure modes not fully captured in the table: B writes only **part of a batch**, events publish twice, consumers process out of order, a replica has not converged, transaction A commits before Java post-commit callbacks execute, or target indexes/schemas are unready so transformation fails.

### No Automatic Rollback Across Two Databases

Spring's `@Transactional` typically spans **one transaction manager** bound to one resource. Placing `@Transactional` on a method calling MongoDB and Redis does not create a joint transaction across both.

MongoDB supports multi-document transactions under suitable deployment/version configurations. Cassandra uses partitions, batches, and lightweight transactions (LWT) with specific guarantees; a `BATCH` does not become an arbitrary multi-store ACID transaction. Redis `MULTI/EXEC` operates strictly within Redis, excluding MongoDB. Neo4j transactions cover the corresponding Neo4j database without co-committing with Redis or Cassandra.

**Two-phase commit (2PC/XA)** is only viable when *every participant and coordinator* genuinely supports the protocol and tolerates its overhead and failure modes. Do not assume the Java NoSQL drivers in this module can join a shared XA transaction. For derived models, committing changes at a single source and syncing under control is simpler and far more reliable.

## 3. Classify Dual Writes Before Choosing a Solution

Not all dual writes should be handled the same way.

| Scenario | Example | Nature | Preferred Approach |
|---|---|---|---|
| Source + cache | MongoDB orders + Redis page cache | Cache is rebuildable; bounded stale reads acceptable | Commit source then invalidate/sync via outbox; manage TTL/version |
| Source + projection | MongoDB orders + Neo4j graph | Graph built from source with bounded lag | Outbox/CDC + idempotent consumer + reconciliation |
| Source + derived history | MongoDB order + Cassandra read model | Replayable if durable events exist | Outbox/CDC, checkpoints, and version rules |
| Two independent authoritative stores | MongoDB order + separate Cassandra payment ledger | Losing either cannot be simply rebuilt | Redefine business boundaries, saga/compensation, audit |
| Old data + new data | `orders_v1` and `orders_v2` collections | Schema/store migration; rollback capability | Expand–migrate–contract, versioned backfill, and shadow reads |
| Database + broker | MongoDB update + event publish | Gap between commit and publish | Transactional outbox or suitable CDC |

**The most critical decision is identifying the "source of truth."** If one store is purely a cache/projection, it can be rebuilt and tolerate convergence within budget. If both are independent sources of truth, you need a **multi-step business workflow** with intermediate states, failure handling, and compensation; records cannot simply substitute for one another.

Store migration example: a Java application wants to move session data from Redis to MongoDB. If sessions exist only in Redis, Redis must remain authoritative until backfill finishes; switching reads to MongoDB prematurely can make uncopied sessions vanish for users.

## 4. Why Synchronous Dual-Write Is Unsafe

An error-handling version may look clean at first glance:

```java
Order updated = mongoOrders.confirm(request);
try {
    neo4jProjection.upsert(updated);
} catch (RuntimeException e) {
    log.warn("Projection update failed for operation {}", request.idempotencyKey());
}
return updated;
```

This decouples the business response from projection failure, yet leaves three problems:

1. If the process dies **after MongoDB commits but before calling Neo4j**, no durable record ensures the projection update will ever run later.
2. Error logs are not durable queues; replaying and verifying coverage of dropped records is fragile.
3. If Neo4j receives and commits the write but the response is lost, uncontrolled retries can duplicate nodes or relationships.

Replacing `log.warn` with `retry(3)` only raises success probability for brief glitches; it does not close the crash window. Synchronous retries also inflate API latency, tie up threads/connections, and can trigger retry storms when the target is overloaded.

If a temporary dual-write is unavoidable during a brief migration, at minimum maintain a per-operation tracking table/collection, idempotency keys, data versions, and a reconciliation job. However, if **sync state** is written separately from the source update, that itself introduces another dual write. Therefore, record synchronization intent **in the same transaction as the source write** whenever possible.

## 5. Transactional Outbox: Committing Source and Sync Intent Together

The **transactional outbox** pattern records both the business change and an event record in **the same transaction at the authoritative source**. A separate publisher reads the outbox, pushes events to a broker or consumer, and marks them sent. Targets handle duplicates safely.

```mermaid
flowchart LR
    C["Client"] --> A["Java command handler"]
    subgraph M["MongoDB transaction"]
      O["orders"]
      X["outbox"]
    end
    A --> O
    A --> X
    X --> P["Publisher / CDC"]
    P --> B["Event stream / broker"]
    B --> R["Redis cache"]
    B --> K["Cassandra history"]
    B --> N["Neo4j projection"]
    R --> Q["Reconciliation"]
    K --> Q
    N --> Q
    Q --> O
```

Note: the diagram shows **logical** architecture. A MongoDB transaction covers `orders` and `outbox` when properly configured; it **does not cover** publishing to the broker or writing to target stores.

### 5.1. What Should Outbox Records Carry?

Example outbox document:

```json
{
  "eventId": "a75dfb6b-3e80-45ac-a35f-8252e76f9b6c",
  "tenantId": "T7",
  "aggregateType": "Order",
  "aggregateId": "O-42",
  "aggregateVersion": 8,
  "eventType": "OrderConfirmed",
  "eventSchemaVersion": 2,
  "occurredAt": "2026-11-29T10:00:00Z",
  "payload": {
    "status": "CONFIRMED",
    "customerId": "C42"
  },
  "publishState": "PENDING"
}
```

- `eventId` is an immutable identifier for **one event**, useful for deduplication.
- `tenantId + aggregateId` scopes the entity by tenant; never use `aggregateId` alone if IDs can collide across tenants.
- `aggregateVersion` or sequence lets targets reject regressive writes.
- `eventSchemaVersion` helps consumers read multiple payload versions.
- Timestamp and publish state support retries/observability, not per-aggregate ordering.
- Avoid putting tokens, secrets, or unnecessary personal data inside events.

Events should express changes **committed at the source**. For multi-step updates, a single transaction can encompass domain mutations and multiple outbox entries generated from that source.

### 5.2. Spring Data MongoDB Example (Implementation Skeleton)

The snippet below illustrates transaction structure. `Order`, `OutboxEvent`, and repositories are application types; MongoDB must run in a transaction-capable topology, Spring must declare a `MongoTransactionManager`, and the service must be invoked through a Spring proxy.

```java
import java.time.Instant;
import java.util.UUID;
import org.springframework.data.mongodb.core.MongoTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ConfirmOrderHandler {
    private final MongoTemplate mongoTemplate;
    private final OrderStore orderStore;

    public ConfirmOrderHandler(MongoTemplate mongoTemplate, OrderStore orderStore) {
        this.mongoTemplate = mongoTemplate;
        this.orderStore = orderStore;
    }

    @Transactional(transactionManager = "mongoTransactionManager")
    public ConfirmResult confirm(ConfirmCommand command) {
        // Idempotency and version constraints are enforced by OrderStore at the source.
        Order updated = orderStore.confirmOnce(
            command.tenantId(),
            command.orderId(),
            command.idempotencyKey()
        );

        if (updated.isNewTransition()) {
            OutboxEvent event = new OutboxEvent(
                UUID.randomUUID().toString(),
                updated.tenantId(),
                updated.id(),
                updated.version(),
                "OrderConfirmed",
                2,
                Instant.now(),
                updated.toEventPayload(),
                "PENDING"
            );
            mongoTemplate.insert(event, "outbox");
        }

        return new ConfirmResult(updated.id(), updated.version());
    }
}
```

**Remaining implementation requirements:** `confirmOnce` must handle valid state transitions, idempotency keys, optimistic concurrency/conditional updates, and already-processed requests. Since this lesson does not define the full model, wiring, or error mapping, the snippet is an **intentional skeleton**, not a standalone compilable project. If a transaction retries the whole lambda on transient errors, event creation must align with source idempotency so two events are never produced for one transition.

Suggested indexes to protect IDs:

```javascript
// mongosh example; adjust if aggregateId is not unique per tenant.
db.orders.createIndex(
  { tenantId: 1, orderId: 1 },
  { unique: true }
);
db.outbox.createIndex(
  { eventId: 1 },
  { unique: true }
);
db.outbox.createIndex(
  { publishState: 1, occurredAt: 1 }
);
```

To guard against client retries, add a durable constraint on `tenantId + idempotencyKey` (in a request collection or command log) and store the **operation result** to replay. A unique index on `orderId` alone only stops duplicate order rows; it does not prevent duplicate payment effects or notifications.

### 5.3. Publishers Cannot Completely Avoid Duplicates

Typical publishing steps:

1. Poll `PENDING` outbox entries and claim them with an atomic lease/owner so multiple workers do not push concurrently.
2. Publish the event; wait for broker acknowledgement.
3. Mark sent. If the publisher dies after step 2 but before step 3, the event may be republished.
4. On publish failure, retry with bounded backoff/jitter and record the cause. For unprocessable errors, move to an intervention or dead-letter state per policy; never delete silently.

**Outboxes typically provide at-least-once delivery, not end-to-end exactly-once.** Every consumer must be idempotent. Publishers must also consider **per-aggregate event ordering**: if version 9 arrives before version 8, consumers need version checks and compensation/sync mechanisms to avoid dropping critical transitions.

An alternative is **MongoDB Change Streams/CDC** to capture committed changes. CDC reduces polling code, but requires managing resume tokens, retention/oplog windows, schema changes, restarts, and failure modes. If the stream breaks for too long, snapshot/backfill recovery may be needed; CDC does not eliminate consumer duplicates or idempotency requirements.

## 6. Idempotency: Multiple Retries, Single Business Effect

An **idempotent operation** yields equivalent state when the same intent is applied repeatedly, assuming constraints remain unchanged. In practice, consider external side effects, not only database state.

### 6.1. Idempotency Keys at the API

Commands should carry a stable `Idempotency-Key` per *single* intent, generated by the caller/gateway, scoped to the tenant, and stored durably. On receiving a repeated key:

- Same payload and completed operation: return the stored result.
- In progress: return an appropriate status (or allow polling for result) without starting a new effect.
- Same key but different payload: reject as a conflict; never treat as a new request.
- Unknown commit outcome: look up durably by key before deciding to retry.

For example, `POST /orders/O-42/confirm` called three times with the same key due to client timeouts records one state transition in the database and one corresponding business event in the outbox. Idempotency records need TTL/retention policies longer than the retry window and business constraints; expiring keys too early allows old effects to repeat.

### 6.2. Idempotency at Consumers

Suppose Neo4j receives `OrderConfirmed(version=8)` twice. Write queries should:

- Match nodes by `tenantId, orderId` backed by proper constraints/indexes.
- Avoid creating duplicate relationships via unguarded `CREATE` repeats; use `MERGE` with key constraints and re-verify as needed.
- Update the record only if the incoming version is valid.
- Record `eventId`/inbox markers when protecting side effects that cannot be inferred from target state alone.

Cypher example with business keys and version guard (requires a uniqueness constraint on the property pair):

```cypher
// Illustrates upserting Order state in a Neo4j transaction.
MERGE (o:Order {tenantId: $tenantId, orderId: $orderId})
ON CREATE SET o.version = -1
WITH o
WHERE o.version < $version
SET o.version = $version,
    o.status = $status,
    o.updatedAt = datetime()
RETURN o.orderId, o.version;
```

Note: this Cypher snippet illustrates updating node state only; it does **not** manage all side effects or every graph concurrency scenario. Consumers may need controlled write transactions, constraints, lock/version preconditions, and inbox event IDs. With version gating, if version 9 arrives before version 8, skipping version 8 is valid only when version 9 carries **the complete final state (snapshot)**. If events carry deltas like "add 20 to balance," skipping version 8 loses data.

### 6.3. When the Target Is Redis

With cache-aside, a simple approach is emitting events to **invalidate keys** and letting subsequent requests reload from the source. Still, guard against the race `read stale value → source changes → invalidation → cache fill with stale value`. Use versions or fencing tokens and safe reload flows when freshness matters.

If consumers update cache values from events, store `version` alongside the payload and use **atomic compare-and-update** (such as Lua scripts, suitable transactions, or conditional primitives). Never split `GET version` and `SET payload` into two unprotected commands. Redis Cluster enforces same-hash-slot rules on multi-key atomic commands.

TTLs should derive from the contract's `expiresAt`, rather than resetting full TTL from replay time. A late event arriving after a session expired must not resurrect the session; for deletions, retain tombstones or durable checkpoints/versions so stale events do not recreate deleted objects.

### 6.4. When the Target Is Cassandra

Cassandra fits write models structured around query-driven partition and clustering keys. Consumers must verify:

- Does `PRIMARY KEY` include tenant and appropriate event/aggregate IDs?
- Does inserting the same `eventId` create a new row or overwrite the same key?
- How do `TIMESTAMP`, TTL, tombstones, and last-write-wins conflicts affect ordering/versions?
- When compare-before-write is needed within one partition, is **lightweight transaction (LWT)** overhead acceptable?

A Cassandra `BATCH` does not span MongoDB, brokers, or Neo4j; it does not replace pipeline idempotency. Time-series events can be keyed by `(tenantId, orderId, eventId)` to prevent duplicate rows for one ID, though that alone does not enforce business ordering; sequence numbers and side-effect checks remain necessary.

## 7. Update Ordering, Versions, and Event Semantics

An even subtler bug than partial success is **both writes succeeding, but out of order**.

```text
MongoDB:
  10:00:00  Order v8 = CONFIRMED
  10:00:01  Order v9 = CANCELLED

Consumer:
  10:00:02  Receives v9 event -> caches CANCELLED
  10:00:03  Receives v8 event -> caches CONFIRMED (stale regression)
```

Even without exceptions, users observe wrong state. Define a monotonically increasing version **per aggregate** inside the same transaction boundary as the source update; attach that version to every event.

| Mechanism | What It Solves | What It Does Not Automatically Solve |
|---|---|---|
| Event ID + inbox dedupe | Same event delivered multiple times | Two distinct events arriving out of order |
| Aggregate version gate | Prevents state regression | Missing delta events; side effects executed before check |
| Partition/broker key by aggregate | Reduces reordering within one keyed stream | Independent streams, replays, retries, multiple writers |
| Outbox transaction | Prevents losing emit intent once source commits | Exactly-once consumer delivery/processing |
| Reconciliation | Detects lingering divergence | Stale window before scan and immediate correctness |
| System-wide end-to-end transaction | True atomicity if supported and configured | Cost/availability penalties; does not exist by default |

Two event types exist:

- **State-transfer events:** carry the complete latest state at the new version; consumers can replace projections when the incoming version is higher.
- **Delta events:** carry additive/subtractive or partial changes; generally require complete, ordered sequences or a rebuild strategy when sequence numbers are missing.

Do not blindly apply `incomingVersion > currentVersion` to all event types. For delta streams, verify **next version equals current + 1**, buffering or requesting missing events; for deletions, retain tombstones long enough to block resurrection.

## 8. Migrating Data via Expand–Migrate–Contract

Dual-writes frequently arise when migrating from `orders_v1` to `orders_v2`, or from MongoDB to a specialized access model. Effective execution breaks migration into clear phases with convergence measurements.

```mermaid
flowchart TD
  A["Expand: add new schema/target"] --> B["Backfill historical data"]
  B --> C["Catch up from outbox / CDC"]
  C --> D["Shadow read + diff + measure lag"]
  D --> E{"Ready to switch reads?"}
  E -- "Not yet" --> C
  E -- "Ready" --> F["Switch reads via canary/feature flag"]
  F --> G{"Data accurate and SLOs met?"}
  G -- "No" --> H["Roll back read route, fix/replay"]
  H --> C
  G -- "Yes" --> I["Switch write authority per plan"]
  I --> J["Contract: retire old path after rollback window"]
```

### Phase 1 – Expand

Create target schemas, indexes, constraints, driver configs, permissions, and migration versions without immediately altering user read/write flows. Let new code read both old and new formats if historical data exists. In Cassandra, design partition/clustering keys for new queries; in MongoDB, define field types; in Redis, standardize key prefixes/serializers; in Neo4j, define uniqueness constraints and relationship edges.

### Phase 2 – Backfill and Catch-Up

Backfill historical data in checkpointed batches, avoiding unbounded scans or overloading the source. While backfill runs, live data keeps changing, requiring a **cutover watermark** and the ability to replay all post-watermark changes.

A sound strategy:

1. Record a snapshot point / CDC resume token suitable for the source engine.
2. Start durably capturing change events from that boundary.
3. Backfill historical entities with versions; every target write must guard against overwriting newer versions with older snapshots.
4. Replay events and wait until lag drops within threshold; handle deletes/tombstones and schema versions.
5. Run reconciliation before shifting traffic.

The goal is zero **lost-update gap** between backfill and real-time streams. A standalone `SELECT *` or `find()` at one moment does not substitute for snapshot boundaries/cursors and accurate CDC rules.

### Phase 3 – Shadow Reads, Canary, and Cutover

During shadow reads, APIs still serve responses from the old source while sending mirrored queries to the new target to compare outputs. Normalize intentional differences such as unspecified sort order, timestamp precision, or eventual lag before flagging mismatches. Shadow queries must match primary tenant/filter scope without adding heavy load; log diff rates, latency, and sample counts by scale.

Switch reads only when **correctness and performance** meet criteria. If cutover moves write authority to the new store, run a dedicated procedure ensuring **a single authoritative source** at each stage, handling in-flight writes and rollback paths. Read rollback is typically easier than write rollback; once writes hit the new store, switching back to the old store can lose data unless reconciled/reverse-synced.

### Phase 4 – Contract

Remove old write paths, legacy schemas, old indexes, or consumers only after the rollback window closes, zero traffic is verified, and data/offset convergence is proven. Contracting too early eliminates recovery options when edge cases surface. Retain migration rerun procedures and phase verification records.

## 9. Reconciliation: Detecting and Repairing Partial Success

Even with well-designed outbox/CDC pipelines, consumer bugs, stale events, lost checkpoints, schema mismatches, or manual data edits can still occur. Hence, **periodic reconciliation** and repair capabilities are essential.

### 9.1. Key, Version, and Invariant-Based Reconciliation

Example comparing MongoDB source against Neo4j projection:

```text
MongoDB Source:
tenant=T7, order=O-42, version=9, status=CANCELLED

Neo4j Projection:
tenant=T7, order=O-42, version=8, status=CONFIRMED

Conclusion:
Projection lags by version; wait within allowed lag threshold,
if overdue route to replay/rebuild list.
```

Do not immediately flag every difference as an error: an eventual projection has a valid lag window. Reconciliation reports must record **observed watermarks/lag**, never comparing two stores at totally unrelated moments and declaring inconsistency.

Prefer key- or partition-based pagination, fetch only fields needed for comparison, throttle load, and use appropriate snapshots/cursors. Compare batch counts/digests first and drill down into differing records; **matching counts do not prove identical data**.

### 9.2. Auto-Repair or Manual Intervention?

| Discrepancy | Suggested Handling | Safety Condition |
|---|---|---|
| Redis missing cache key | Rebuild from authoritative source on next request | Key includes tenant, filters, and right serializer |
| Stale Neo4j projection | Replay events or snapshot-upsert by version | Version guard active; never delete independent data |
| Cassandra read model missing event | Replay from offset/checkpoint or key-based backfill | Idempotent event IDs, right partition |
| Target has "orphan" data | Confirm business status/soft-delete/tombstone before cleanup | Never delete independent source records |
| Two independent financial sources conflict | Flag and investigate/adjust with audit trail | Never pick winner automatically via last-write-wins |

Repairs must be idempotent, audited, rate-limited, and scoped strictly to justified tenants and versions. Reconciliation can run as a background batch job while also supporting on-demand execution for incidents. Track lagging record counts, oldest backlog age, and repair success rates to spot systemic issues.

### 9.3. API Semantics for "Not Yet Synced" Results

HTTP semantics should align with **the authoritative source**. If an order committed at the source and projection updates are asynchronous, the API can return success per command contract along with an `operationId` or version for client polling. **Never** return `500` simply because a projection lags when the source command succeeded; conversely, never promise immediate visibility on eventually consistent read screens if unguaranteed.

If the source commit itself times out with an unknown outcome, return the status defined by the API contract, letting clients query by idempotency key or retry with the same key. Never report "rolled back" without proof of an actual rollback. Separate **business rejections** from **delivery lag** and **ambiguous commits** in monitoring.

## 10. Designing Tests for Hard Failure Points

A local test covering only happy paths does not test dual writes. Inject failures **at every window**, especially between source commit and publishing.

### Fault Injection Matrix

| Fault Scenario | Expectation | Evidence |
|---|---|---|
| Source rejects write | No committed change events, no success response | Source state and outbox unchanged |
| Crash before source transaction commit | Neither business write nor standalone outbox exists | Re-read after restart |
| Crash immediately after source commit | Business write + outbox durable; relay recovers | Outbox entry found and published after restart |
| Publisher times out before ACK | Retries; event may duplicate | Consumer effect occurs only once |
| Crash after publish, before mark sent | Event may republish | Target protected by dedupe/version guard |
| Consumer hits transient error | Retries/backoff; queue retains event | Lag shrinks once system recovers |
| Consumer receives v9 before v8 | No state regression; deltas handled in order | Final version + data accurate |
| Cache invalidated before stale fill | No stale value persists past SLO | Final read observes right version |
| Migration backfill overlaps new update | Old snapshot does not overwrite newer event | Target holds latest version |
| Delete event arrives before stale create | Deleted record is not resurrected | Verified tombstone/version |
| Convergence wait times out | Test fails with state/latency evidence, never hangs | Timeout + observed state |
| Two tenants share an ID | Zero cross-tenant reads/writes | Queries and idempotency keys are tenant-scoped |

Use **JUnit 5**, **Testcontainers**, **Toxiproxy**, or an explicit fault-injection layer in tests to drop connections, inject latency, kill relays/consumers, and restart services. Run against real engines whenever guarantees rely on MongoDB transactions, Redis TTL/Lua, Cassandra CL/partitions, or Neo4j constraints; mocks suit only business-branch testing.

### 10.1. Unit Test for Idempotent Behavior

A pure function reducer can verify that older events do not regress a **state-transfer projection**:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

record OrderState(long version, String status) {}
record OrderEvent(long version, String status) {}

class ProjectionRuleTest {
    static OrderState apply(OrderState current, OrderEvent incoming) {
        if (incoming.version() <= current.version()) {
            return current;
        }
        return new OrderState(incoming.version(), incoming.status());
    }

    @Test
    void duplicateAndOlderEventsDoNotOverwriteNewState() {
        OrderState current = new OrderState(8, "CONFIRMED");

        current = apply(current, new OrderEvent(9, "CANCELLED"));
        current = apply(current, new OrderEvent(8, "CONFIRMED"));
        current = apply(current, new OrderEvent(9, "CANCELLED"));

        assertEquals(9, current.version());
        assertEquals("CANCELLED", current.status());
    }
}
```

This test is valid only when events carry **full state**. It cannot prove real database transactions/atomicity and does not apply directly to delta events. Integration tests are required to verify the same rules execute atomically under concurrent writers.

### 10.2. Outbox Integration Test – One Source State, One Emit Intent

Example test sequence using a MongoDB replica set (configured for transactions), broker/relay, and a projection:

```text
given
  order O-42 v7, idempotencyKey=req-123 unprocessed
when
  call confirm(req-123), block relay right after source commit
then
  orders O-42 is v8 CONFIRMED
  outbox has OrderConfirmed v8 event
  projection may still be at v7 (temporarily acceptable)
when
  restart relay; simulate lost publish ACK and deliver event twice
then
  projection eventually becomes v8 CONFIRMED within deadline
  zero duplicate business side effects occur
  re-calling confirm(req-123) returns the same v8 result
```

Distinguish **actual event records in the outbox** (one business intent) from **broker delivery attempts** (potentially multiple). Never assert "event delivered exactly once" if the pipeline is designed for at-least-once delivery. Clean up tenant/namespace fixtures after tests and never run destructive network faults against shared clusters.

### 10.3. Testing Convergence with Bounded Waits

```java
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;

await("projection reaches committed order version")
    .pollInterval(Duration.ofMillis(100))
    .atMost(Duration.ofSeconds(5))
    .untilAsserted(() -> {
        ProjectedOrder order = projectionPort.find("T7", "O-42")
            .orElseThrow(() -> new AssertionError("not projected"));
        assertEquals(8L, order.version());
        assertEquals("CONFIRMED", order.status());
    });
```

`ProjectedOrder` and `projectionPort` are integration-test adapters. `5s` is illustrative and should come from the **propagation SLO**; each driver read timeout should be shorter than the overall budget. On failure, log final version, event ID, lag, poll count, outbox/consumer state, and timestamps. Never use fixed `Thread.sleep(5000)` or unbounded waits.

## 11. Operations: Which Metrics Signal Partial Success?

A healthy dual-write pipeline surfaces **unsynchronized states**, not only HTTP 200 rates.

| Signal | Meaning | Action on Threshold Breach |
|---|---|---|
| Outbox pending count | Un-published intents | Check publisher, broker, schema errors |
| Oldest pending age | Age of longest-unemitted event | Alert if exceeding SLO |
| Consumer lag/offset | Target lag behind source | Check backlog, throughput, partitions |
| Retry attempts and DLQ | Processing failures or poison events | Classify retryable vs. non-retryable; fix consumer |
| Divergence by version | Source and projection disagree | Run bounded reconciliation |
| Projection freshness percentile | Distribution of `tVisible - tCommit` | Compare against freshness SLO |
| Deduplication hits | Redelivered events handled safely | Correlate with broker retries to avoid false alarms |
| Write conflicts | Concurrent updates / optimistic locks | Check hot aggregates and retry policy |
| API ambiguous outcomes | Timed-out requests with unknown commit | Inspect idempotency lookups and client messaging |
| Cache stale/invalidations | Stale cache values or races | Inspect keys/versions/TTLs and rebuild flows |

Never attach `orderId`, `tenantId`, raw payloads, or tokens to metric labels, as this explodes cardinality and leaks data. Use low-cardinality labels (store, operation, outcome, event type) and access-controlled correlation/trace IDs in logs. Avoid logging full events containing personal data.

### Incident Runbook: Source Accurate, Projection Lagging

1. Confirm an anonymized `tenantId + aggregateId`, source version, and commit window.
2. Check if the outbox has an entry for that version; if **not**, investigate the transaction/source write and event-creation constraints.
3. If the outbox entry exists but is unpublished, inspect leases, retries, oldest pending age, and broker connectivity.
4. If the broker received it, inspect consumer offsets, DLQ, schema versions, idempotency, and version guards.
5. If the consumer reports success yet the target remains wrong, inspect read paths (caches/replicas), tenant keys, serializers, and indexes/constraints.
6. Repair via controlled replay/rebuild; reconcile data and SLOs afterward. Document root cause, blast radius, affected events, and preventive actions.

If both source and target are **authoritative** or handle payments, never replay or adjust balances by guesswork. Use business reconciliation, audits, and verified manual states.

## 12. Capstone Exercise: Migrating Order Reads from MongoDB to Neo4j

**Context:** A Java system stores orders in MongoDB and exposes an API querying orders related to customers. The team wants a Neo4j read model for graph queries with partial Redis caching; Cassandra still holds event history. An older transitional step synchronously called both MongoDB and Neo4j, occasionally returning 500 errors even after the order committed.

**Tasks:**

1. Draw failure timelines for three points: before MongoDB commit, after commit before Neo4j write, and after Neo4j commit before Java receives ACK. List possible states and correct API responses for each.
2. Determine whether MongoDB is the source of truth for orders; if Cassandra holds independent business events, list which fields cannot be rebuilt from MongoDB.
3. Design `OrderCreated/OrderConfirmed/OrderCancelled` outbox documents with `eventId`, `tenantId`, `aggregateVersion`, and `eventSchemaVersion`. Place the domain write and outbox insert in a supported MongoDB transaction.
4. Build an at-least-once publisher and an idempotent Neo4j consumer; add a `(tenantId, orderId)` constraint for `Order`, version guards, and delete/tombstone handling.
5. Backfill historical orders, record watermarks/cursors, and replay post-cutoff events; describe how older version writes are prevented from overwriting newer records.
6. Run shadow reads comparing data by tenant, version, status, and relationships. Enable canary only when mismatches stay within bounds and latency is stable.
7. Inject relay failures plus duplicate and out-of-order events. Use Awaitility to verify projection convergence within deadline, then prove HTTP retries with the same idempotency key create neither duplicate orders nor duplicate side effects.
8. Write a reconciliation report: records compared, mismatches outside eventual window, root causes, repaired records, and convergence time.

### Technical Report Template

```text
Incident / migration ID:
Source and target resources:
Aggregate + tenant (anonymized):
Source of truth, version, recovery point:
Business operation / idempotency key:
Outbox event ID / schema version:
Publish state / broker offset / consumer checkpoint:
Observed source state / projected state:
Failure window and evidence (trace ID):
Retries and deduplication:
TTL / delete / tombstone / ordering considerations:
Reconciliation outcome:
Freshness SLO / actual lag:
Canary / rollback conditions:
Conclusion and action items:
```

## 13. Pre-Production Checklist for Enabling Dual-Writes

- [ ] Explicit owner for each dataset; clear separation between authoritative and rebuildable data.
- [ ] Defined consistency contract and propagation SLO; clients are not promised immediate reads on eventual paths.
- [ ] Zero crash windows where the source commits while sync intent is lost undetectably/unrepairably.
- [ ] Durable idempotency keys on commands/APIs; ambiguous commit timeouts handled properly.
- [ ] Consumers tolerate redelivered, out-of-order, and multi-schema-version events.
- [ ] Accounted for TTLs, deletions, tombstones, tenant isolation, cache-fill races, and non-compensable side effects.
- [ ] Migration includes snapshot boundaries, checkpointed backfill, replay, shadow reads, canary, rollback, and contract window.
- [ ] Fault-injection tests, reconciliation, backlog/lag metrics, DLQs, and divergence runbooks in place.
- [ ] Explicit criteria to retire old paths while maintaining backups and audit trails.

## 14. Expected Learning Outcomes

After completing this lesson, you can explain why two independently succeeding NoSQL writes **do not form a shared transaction**; analyze partial success, lost ACKs, and post-commit crashes; choose transactional outbox/CDC or sagas per data boundaries; implement idempotency and version rules tailored to Redis, MongoDB, Cassandra, and Neo4j; organize migrations via Expand–Migrate–Contract; and verify behavior using fault injection, reconciliation, and real convergence latency.

Key takeaway when evolving data architectures: **consistency does not come from issuing two commands back-to-back**; it comes from establishing a clear source of truth, durably persisting sync intent, and building detection-and-repair mechanisms for when parts of the system fall behind.
