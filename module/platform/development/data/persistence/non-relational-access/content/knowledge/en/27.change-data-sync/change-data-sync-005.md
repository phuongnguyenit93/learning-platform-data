# Handling Duplicate Changes and Keeping Consumers Idempotent

## 1. An Event Received Twice: Bug or Normal Behavior?

Suppose a Java order service saves status `PAID` in MongoDB while creating an `OrderPaid` event in an outbox. A consumer receives the event and updates read models in Redis/Cassandra/Neo4j. It writes successfully yet **crashes before ACKing** the broker. Upon restart, the broker redelivers **the exact same event**.

~~~text
10:00:01  MongoDB Order O-42 v8: PAID; outbox e-42 commits
10:00:02  Broker delivers e-42 to consumer
10:00:03  Consumer writes Cassandra timeline successfully
10:00:04  JVM crashes before ACK
10:00:05  Broker redelivers e-42 to another consumer
10:00:06  If handler blind-INSERTs/increments counter → wrong data
~~~

If the consumer **merely updates one record by stable key**, the second run may produce no meaningful change. However, if it **increments a counter**, **creates a node without unique identity**, **inserts a new event with a random ID**, or **sends an email/charges a payment**, the same event can create two business effects.

An **idempotent consumer** is one where reprocessing **the same valid change** creates no additional erroneous effects, even when the broker redelivers, the program retries, an ACK is lost, or multiple workers race. Idempotency does not mean the system receives each event only once; it means **receiving it multiple times does not corrupt the desired result**.

This lesson belongs to the **Change and Data Synchronization** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module: learning how Java applications access and synchronize NoSQL models (MongoDB document, Redis key–value, Cassandra wide-column, Neo4j graph) while weighing drivers, reads/writes, consistency, transactions, scaling, and error handling. The focus is on **handling duplicates, ordering, checkpoints, and correctness of derived projections**, without assuming any single API automatically enforces cross-store exactly-once.

### Learning Outcomes

After this lesson, learners can:

- Explain **at-most-once, at-least-once**, and why **exactly-once business effects** do not emerge automatically from a broker.
- Design event contracts with clear `eventId`, `aggregateId`, `aggregateVersion`, `schemaVersion`, and tenant identity.
- Select **stable keys, conditional writes, version guards, inboxes/receipts**, or snapshot-based handling per projection type.
- Place the **processed marker and write effect** within the **same atomic scope** whenever feasible.
- Handle duplicates, stale events, out-of-order events, missing events, deletes/tombstones, post-commit timeouts, and long-term replays.
- Write Java consumer/persistence adapters for MongoDB, Redis, Cassandra, and Neo4j with explicitly stated consistency boundaries.
- Design checkpoints/ACKs, backfill/snapshot + CDC, reconciliation, observability, and distributed failure tests.

## 2. "Delivering a Message" and "Applying an Effect" Are Not the Same Thing

| Layer | Question | Example |
|---|---|---|
| **Delivery** | How many times did the broker send the event to a consumer? | e-42 delivered twice |
| **Handler execution** | How many times did the Java handler run? | Two requests/threads invoke `handle(e-42)` |
| **Database attempts** | How many commands did the driver send? | MongoDB `updateOne` retried |
| **Database committed effect** | How many changes landed in the database? | Cassandra inserts with the same full key yield one row |
| **Business effect** | How many times was the user charged, awarded points, or emailed? | Redis `INCR` incremented twice |

**At-most-once delivery:** generally does not resend on failure, risking **lost events**.

**At-least-once delivery:** retries delivery to avoid misses, requiring consumers to tolerate **duplicates**.

**Exactly-once processing:** usually marketed within a **specific technical scope**, such as transactions between stream state and Kafka output/topic offsets. That **does not automatically include commits to Redis, Cassandra, Neo4j, MongoDB, or an HTTP payment provider**. To prevent duplicate business effects, enforcement is needed at the **destination of the effect**.

### 2.1. Idempotency Is a Property of a Transformation

For an operation `f` on state `x`, mathematical idempotency is:

\[
f(f(x)) = f(x)
\]

Examples:

- `SET status=PAID` on the right entity and right version can be idempotent on state value.
- `INCR views` is **not** idempotent: applying twice adds two units.
- `INSERT event` with a stable unique `eventId` can be idempotent on row count, **if** duplicates are verified to carry the same payload.
- `MERGE node` on a unique business key avoids duplicate nodes, yet `SET points=points+10` in the same query **can still repeat**.

**"Same final state" does not necessarily mean "same overall business effect".** Writing the same status twice can generate two audit rows, two notifications, or update `updatedAt` twice; define the idempotency scope across **every effect that must be protected**.

## 3. Why Do Duplicate Events Appear Even When Producers Emit Once?

~~~mermaid
sequenceDiagram
    participant O as Order Owner / Outbox
    participant B as Durable Broker
    participant C as Java Consumer
    participant D as Target Database
    O->>B: Publish event e-42
    B->>C: Deliver e-42
    C->>D: Apply projection
    D-->>C: Commit OK
    Note over C: Crash before ACK
    B->>C: Redeliver e-42
    C->>D: Re-apply if unguarded
    D-->>C: May create a second effect
~~~

Common causes:

1. Consumer crash/rebalance after commit but before ACK.
2. Broker never received ACK due to timeout or packet loss.
3. SDK/broker client retries publishing; the same logical event is published again.
4. CDC connector restarts from an older checkpoint and re-emits seen records.
5. Worker retries on read/write timeout even though the server already committed.
6. Manual replay from DLQ, backfill, reindex, or recovery jobs.
7. Two subscriptions/reactive retries on the same cold write pipeline.
8. Multiple instances handling an event during consumer group ownership transfer.

These scenarios are **not necessarily broker bugs**. When an application needs at-least-once delivery, it must be **designed to handle duplicates** rather than expecting a distributed system never to repeat.

### 3.1. "Received" Does Not Mean "Applied"

A consumer may have parsed and logged an event without yet committing to the DB. ACKing at this point risks **losing the event** if the process crashes right after. Conversely, ACKing after commit prevents loss while allowing broker redelivery if the ACK is lost. That is the fundamental reason for idempotent effects.

## 4. Architecture: One Authoritative Source, Multiple Consumers

~~~mermaid
flowchart LR
    API["Java Command API"] --> M[("MongoDB Order source")]
    M --> X[("Outbox in source transaction")]
    X --> CDC["Outbox relay / CDC"]
    CDC --> B["Broker / changelog"]
    B --> R["Redis projector"]
    B --> C["Cassandra timeline consumer"]
    B --> N["Neo4j graph consumer"]
    B --> S["Search index consumer"]
    R --> Monitor["Lag / Inbox / Reconciliation"]
    C --> Monitor
    N --> Monitor
    S --> Monitor
~~~

The Order owner determines business truth; consumers build **derived read models**. Different consumers can apply e-42 at different times. **There is no simultaneous transaction across all four destinations merely because the broker emitted one event.**

### 4.1. Responsibilities of Each Layer

| Component | What It Must Guarantee |
|---|---|
| Command handler | Authentication, invariant checks, stable command/event identity |
| Source database | Commit Order state and outbox event within one suitable atomic boundary |
| Outbox relay/CDC | Replayable; checkpoint/resume; never drop committed events |
| Broker | Store and deliver events per retention/delivery config, with offsets/ACKs |
| Java consumer | Validate contract, idempotent apply, controlled retry/ACK |
| Target store | Stable key/unique/CAS or transactions within destination scope |
| Reconciliation | Detect missing/stale/conflicting projections and repair from source |

Do not offload total responsibility for "exactly once" onto the broker or a single `consumer.ack()` line.

## 5. Event Contract: Change ID Differs from Aggregate Version

A standardized event:

~~~json
{
  "eventId": "evt-T-01-O-42-v8",
  "eventType": "OrderPaid",
  "tenantId": "T-01",
  "aggregateType": "Order",
  "aggregateId": "O-42",
  "aggregateVersion": 8,
  "occurredAt": "2026-11-29T09:00:00Z",
  "schemaVersion": 2,
  "payload": {
    "status": "PAID",
    "customerId": "C-71",
    "totalMinorUnits": 1250000,
    "currency": "VND"
  }
}
~~~

| Field | Role | Warning |
|---|---|---|
| `eventId` | Unique identity for **one logical event**, stable across retries | Never generate a new UUID each time a consumer re-receives it |
| `tenantId` | Partition/security scope and identity | Never trust payload `tenantId` while bypassing authorization/source checks |
| `aggregateId` | Stable business object ID | May only be unique **within a tenant** |
| `aggregateVersion` | Order of changes on **one aggregate** | Never use the Java clock as version |
| `eventType` | Domain/change/delete meaning | Never arbitrarily default unknown types |
| `schemaVersion` | Version of the event structure | Does not replace `aggregateVersion` |
| `occurredAt` | Timestamp when event was recorded | Not a guaranteed transaction sequence |
| `payload` | Data snapshot or delta | Must explicitly declare snapshot vs. patch |

### 5.1. Three Different Types of Versions

- **Aggregate version:** `Order O-42` moves from v7 to v8. Used to drop stale events and detect gaps.
- **Event schema version:** encodes payload format `schemaVersion=2`; changes when adding/removing fields.
- **Projection schema version:** structure of Redis/MongoDB/Search/Neo4j/Cassandra read models; may require rebuilding when changed.

Do not assign a new `sourceVersion` just because a mapper/projection was updated. Reprocessing event v8 with projection schema v3 is still **business change v8**.

### 5.2. IDs in Multi-Tenant Systems

If order IDs are only unique per tenant, receipts should use composite `(consumerName, tenantId, eventId)` or an explicitly constrained canonical ID. Java record example:

~~~java
record DeliveryKey(
    String consumerName,
    String tenantId,
    String eventId
) {
    DeliveryKey {
        if (consumerName == null || consumerName.isBlank()
            || tenantId == null || tenantId.isBlank()
            || eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("Missing identity");
        }
    }
}
~~~

**`consumerName`** matters when an event has multiple independent destinations: the Redis projector and Cassandra projector **must not share the same receipt** to block each other; each destination must confirm **its own effect**. If two versions of the same consumer share receipts yet map differently, use a controlled migration/reset process.

## 6. Three Kinds of Duplicates to Distinguish

| Case | Example | Action |
|---|---|---|
| **Exact replay** | e-42 v8 with identical payload appears twice | `ALREADY_APPLIED`, do not multiply effect |
| **Stale event** | v7 arrives after target is already at v8 | `STALE_EVENT`, do not regress |
| **Identity conflict** | same `eventId` yet different payload | `DATA_CONFLICT`, quarantine/reconcile |

Two events with **different `eventId`s** yet the same `aggregateVersion` also require explanation: the producer may have emitted duplicate logical events or violated the version protocol. Never assume equal version automatically means a valid duplicate if payload/event type differs.

### 6.1. Payload Checksums Must Be Canonicalized

If using checksums, hash a **canonical representation**: field order, Unicode normalization, timezone, decimal units, sorted lists when set semantics are unordered, and `schemaVersion`. Never hash a raw Jackson JSON string if serializer field order/formatting can vary and yield different checksums for identical data.

### 6.2. Processing Outcomes Should Form a Clear Taxonomy

~~~java
enum ApplyOutcome {
    APPLIED,
    ALREADY_APPLIED,
    STALE_EVENT,
    VERSION_GAP,
    DATA_CONFLICT,
    RETRYABLE_FAILURE,
    PERMANENT_FAILURE,
    UNKNOWN_OUTCOME
}
~~~

In production, attach `eventId`/traceId/reasonCode; never log full payloads containing PII. `ALREADY_APPLIED` and `STALE_EVENT` can both be **safely ACKed** in a latest-state projection, whereas in an event-by-event consumer auditing every transition, skipping v7 may be invalid. **The delivery contract must specify this.**

## 7. Anti-Pattern: Checking Duplicate Then Writing in Two Separate Commands

A common approach:

~~~java
// ANTI-PATTERN. Pseudocode only.
if (!inbox.exists(event.eventId())) {
    redis.incr("total-paid-orders");
    inbox.insert(event.eventId());
}
~~~

There are **two failure modes**:

1. **Race:** workers A and B both observe `exists=false`, both execute `INCR`, and then attempt to insert the inbox entry. The inbox unique constraint may reject B, **yet the counter already incremented twice**.
2. **Crash window:** worker A runs `INCR` and crashes before `inbox.insert`; redelivery increments again.

Reversing the order to "write receipt first, write effect second" is also broken: crashing after creating the receipt but before `INCR` marks the event processed while the effect **was never applied**.

### 7.1. Necessary Condition

**If effect and receipt can live within the same atomic scope**, checking/creating the receipt and writing the effect must be **one atomic change**. Examples:

- MongoDB: store receipt and state in the same document atomic update or a multi-document transaction.
- Redis: Lua/Redis Function with prevalidation on valid keys, in the same hash slot if using Cluster.
- Neo4j: create a receipt node with a unique constraint and update the graph in the same transaction.
- Cassandra: use conditional mutations/LWTs within supported partition/model scope; never treat a receipt in partition A and an effect in partition B as a single transaction.

**If the effect lives in another system** (MongoDB and Redis, or an HTTP payment provider), no single local transaction spans both. You need idempotent effects at the **execution target** or workflows/reconciliation.

### 7.2. Inbox Differs from Outbox

| Component | Location | Goal |
|---|---|---|
| **Outbox** | Same source transaction as domain write | Never lose notifications of committed changes |
| **Inbox / processed-events receipt** | At the **destination** or in the same atomic scope as the effect | Never re-apply the same event at the destination |
| **Broker offset/ACK** | Broker/consumer coordination | Manage delivery/progress; does not replace DB receipts |
| **Source version** | Canonical aggregate | Protect state ordering and freshness |

An outbox does not stop a consumer from writing to Redis twice. An inbox in Redis does not replace source versions. A broker offset committed after a MongoDB write also does not make **two commits in two systems** atomic.

## 8. Two Consumer Forms: Snapshot Projectors and Event Ledgers

### 8.1. Projectors Keeping the Latest State

Example Redis cache for Order status:

~~~text
Target key = order-status:{tenant}:{orderId}
Incoming = (status=PAID, aggregateVersion=8)
Current  = (status=PENDING, aggregateVersion=7)
~~~

If the event carries a **self-contained full snapshot**:

- v8 arrives before v7: apply v8, **discard v7 when it arrives later**.
- v8 arrives again: ignore or confirm identical payload.
- v9 arrives before v8: can store v9 directly if no other business effect is skipped.

For a latest-state projector, a **conditional write by version** can suffice; an inbox row per event is not strictly required, though **same version, different payload** must still be handled.

### 8.2. Event Ledgers Must Store Every Valid Event

For example, a Cassandra timeline needs every `OrderCreated`, `OrderPaid`, and `OrderShipped`. When v9 arrives before v8:

- v8 cannot be discarded if the timeline must be complete.
- Events can be written with a **stable `eventId`/full primary key** and sorted by version on read.
- Or buffered/reordered by `aggregateVersion`, detecting gaps and replaying.

**Different problems:** latest-state projections can drop superseded states; audit ledgers must preserve every required business fact, even when events arrive late.

### 8.3. Counters and Notifications Need Dedicated Semantics

An event might increment `paidOrdersCount` or send a notification. Even if the status projection is already at v8, the auxiliary effect **may not have been applied**. Never use "status `sourceVersion >= 8`" to assume an email was sent; maintain receipts per **effect type** or treat counters as rebuildable read models.

## 9. Version Guards: `eventId` Alone Does Not Solve Reordering

~~~text
Source: v7 = PENDING; v8 = PAID
Arrival: consumer receives v8 then v7
~~~

An inbox only blocks **duplicate `eventId`s**. e7 and e8 have different `eventId`s, so an inbox will not stop v7 from overwriting v8. You need a **server-side condition** comparing incoming `aggregateVersion` with stored `sourceVersion`.

### 9.1. Read-Then-Write Is Not CAS

~~~text
Worker A: GET sourceVersion=6
Worker B: GET sourceVersion=6
Worker A: SET version=8
Worker B: SET version=7
Result: version=7 (wrong)
~~~

Version checks must be **atomic with the update**, via MongoDB conditional updates, Redis Lua, Cassandra LWT within supported scope, Neo4j transactions/locks per model, or search-native external versioning.

### 9.2. When Versions Are Equal

- Same normalized payload/hash: `ALREADY_APPLIED`.
- Different payload/hash: `DATA_CONFLICT`; never pick "whichever arrived later".
- If projection schema changed: perform intentional **rebuild/migration**; never bump `aggregateVersion` just to force a write.

### 9.3. On a Version Gap

Current v5, incoming v8:

- **Full snapshot projector:** can apply v8 if state is self-contained.
- **Delta projector:** v8 is `ADD 3` or depends on v7, so it may need v6/v7. Buffer/re-fetch/replay.
- **Audit ledger:** verify e6/e7 were stored if completeness is an invariant.

Never apply one blanket "if incoming is greater, always apply" rule to snapshots, deltas, and counters alike.

## 10. Receipt Retention Must Exceed the Replay Horizon

If `processed:evt-42` in Redis has a 10-minute TTL while the broker retains events for 7 days, a replay a day later **will not see the receipt** and will increment the counter again.

### 10.1. Choose Retention Against the Real Contract

- Retention of the broker, outbox, and DLQ.
- Manual reprocess/backfill window.
- Possibility of clients resending `commandId` days later.
- Whether source version guards can block old events.
- Audit/privacy policies governing receipts themselves.

Financial receipts may require long retention; receipts for latest-state projections can be compacted when backed by a **trustworthy source version watermark**. TTLs do not prevent duplicates forever.

### 10.2. Unbounded Inbox Growth Also Needs a Solution

Storing per-event receipts forever makes row counts grow without bound. You can use **monotonic `sourceVersion`** instead of receipts on latest-state projections where valid, store a **contiguous processed frontier** only under strict ordering, archive by consumer/period, or use a source ledger for out-of-window events. Never delete receipts merely because a job finished.

## 11. MongoDB: Transaction Binding Inbox and Projection Effect

Suppose collection `order_summaries` has one document per `(tenantId,orderId)` with `sourceVersion`, while `consumer_inbox` uses unique `_id` as the delivery key. This applies to a **single MongoDB deployment** supporting transactions.

### 11.1. Workflow

~~~mermaid
flowchart TD
    E["OrderPaid e-42 v8"] --> T["Begin MongoDB transaction"]
    T --> I["INSERT inbox receipt with stable ID"]
    I --> U["UPDATE summary WHERE sourceVersion < 8"]
    U --> Q{"Matched / modified?"}
    Q -- "Yes" --> C["COMMIT receipt + projection"]
    Q -- "No" --> R["ABORT, inspect state and receipt"]
    I -. "Duplicate receipt" .-> R
    C --> A["ACK broker event"]
    R --> V["ALREADY_APPLIED / STALE / GAP / CONFLICT"]
~~~

### 11.2. Java Sync Driver: One Transaction Attempt

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;

record OrderSnapshotEvent(
    String tenantId,
    String orderId,
    String eventId,
    long sourceVersion,
    String status,
    String payloadHash
) {
    String inboxId() {
        return tenantId.length() + ":" + tenantId
            + "|" + eventId.length() + ":" + eventId;
    }
    String projectionId() {
        return tenantId.length() + ":" + tenantId
            + "|" + orderId.length() + ":" + orderId;
    }
}

final class MongoInboxProjector {
    private final MongoClient client;
    private final MongoCollection<Document> summaries;
    private final MongoCollection<Document> inbox;

    MongoInboxProjector(
        MongoClient client,
        MongoCollection<Document> summaries,
        MongoCollection<Document> inbox
    ) {
        this.client = client;
        this.summaries = summaries;
        this.inbox = inbox;
    }

    void applyExisting(OrderSnapshotEvent event) {
        try (var session = client.startSession()) {
            session.withTransaction(() -> {
                inbox.insertOne(session, new Document(
                    "_id", event.inboxId()
                ).append("payloadHash", event.payloadHash())
                 .append("sourceVersion", event.sourceVersion()));

                var result = summaries.updateOne(
                    session,
                    Filters.and(
                        Filters.eq("_id", event.projectionId()),
                        Filters.lt(
                            "sourceVersion", event.sourceVersion()
                        )
                    ),
                    Updates.combine(
                        Updates.set("status", event.status()),
                        Updates.set(
                            "sourceVersion", event.sourceVersion()
                        ),
                        Updates.set(
                            "payloadHash", event.payloadHash()
                        )
                    )
                );
                if (result.getModifiedCount() != 1) {
                    throw new IllegalStateException(
                        "Projection missing, current or newer");
                }
                return null;
            });
        }
    }
}
~~~

**Limitations of this example:** only handles updates on **already-existing** projections where stored `sourceVersion` is a Number and structure is valid. Add tenant validation, version gap handling, and initialization/upsert concurrency. Never just add `upsert(true)` onto a version-guarded update and assume every concurrent key case is safe.

**What is protected:** inside a committed transaction, the receipt and summary update **succeed or abort together**. If the update fails to match, throwing aborts the receipt. If the receipt is duplicate, the transaction creates no new effect. Still, exceptions outside must be **classified**; do not treat every duplicate or `modifiedCount=0` as `ALREADY_APPLIED`.

### 11.3. Classification After the Transaction

~~~text
Transaction success → APPLIED.
Duplicate inbox ID:
  read receipt and compare payloadHash/sourceVersion
  equal → ALREADY_APPLIED
  different → DATA_CONFLICT
Update condition failed:
  read target document
  target newer → STALE_EVENT for latest-state projection
  target equal + same payload → verify already-applied receipt
  target equal + different payload → DATA_CONFLICT
  target missing → initialize/recover; do not ACK prematurely
Timeout/unknown commit:
  inspect receipt + projection, then retry conditionally
~~~

If the receipt exists yet another writer modified the target improperly outside the transaction, reconcile **the entire invariant**, not just the receipt.

### 11.4. Transaction Callbacks May Re-Execute

Driver `withTransaction` can retry callbacks/commits depending on error labels. `eventId` and `payloadHash` must be computed **before the callback**; never generate random IDs inside. Never send emails, charge money, or increment Redis counters inside the callback expecting MongoDB to roll back external effects.

### 11.5. MongoDB Transactions Do Not Protect Redis Effects

If the receipt lives in MongoDB while the effect lives in Redis, crashing between the two still corrupts data. Place the guard **with the Redis effect** or convert the effect into an idempotent snapshot projection repairable from the source.

## 12. Redis: Lua Protecting Snapshot Updates by `sourceVersion`

Suppose Redis holds only an Order's **latest status**. We want one atomic write that:

1. Compares incoming version with stored version.
2. Rejects stale events.
3. For equal versions, accepts only an identical payload checksum.
4. For newer versions, updates status/version/hash simultaneously.

Never run `HGET` in Java followed by a separate `HSET`: two workers can interleave.

### 12.1. Server-Side Script

~~~lua
-- KEYS[1]: order-status:{T-01}:O-42
-- ARGV[1]: sourceVersion as a safe positive integer
-- ARGV[2]: normalized status
-- ARGV[3]: canonical payload hash

local incoming = tonumber(ARGV[1])
if not incoming or incoming < 1 or
   incoming > 9007199254740991 or
   incoming % 1 ~= 0 then
    return redis.error_reply('INVALID_SOURCE_VERSION')
end
if ARGV[2] == '' or ARGV[3] == '' then
    return redis.error_reply('INVALID_PAYLOAD')
end

local currentRaw = redis.call('HGET', KEYS[1], 'sourceVersion')
if currentRaw then
    local current = tonumber(currentRaw)
    if not current then
        return redis.error_reply('CORRUPTED_VERSION')
    end
    if incoming < current then return 'STALE' end
    if incoming == current then
        local oldHash = redis.call('HGET', KEYS[1], 'payloadHash')
        if oldHash == ARGV[3] then return 'ALREADY_APPLIED' end
        return redis.error_reply('VERSION_PAYLOAD_CONFLICT')
    end
end

redis.call('HSET', KEYS[1],
    'sourceVersion', ARGV[1],
    'status', ARGV[2],
    'payloadHash', ARGV[3])
return 'APPLIED'
~~~

**Guarantee scope:** a script executes without other clients' commands interleaving on the Redis execution path; fields within one hash update together. The script **validates before mutating**; if a script errors **after mutating**, Redis does not roll back mutations before the error. Never call Lua an "ACID transaction with rollback".

Because the example uses `tonumber`, it supports only **integer versions in the JavaScript-safe 53-bit range** to avoid precision loss in Lua implementations using IEEE doubles. If your system uses full 64-bit `long` or timestamp-shaped IDs exceeding this limit, use a compatible representation/comparison such as fixed-width strings under a canonical contract or suitable data/engine primitives; never silently round versions.

### 12.2. Java Redis Adapter with Lettuce

~~~java
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.StatefulRedisConnection;

final class RedisStatusProjector {
    private final StatefulRedisConnection<String, String> connection;

    RedisStatusProjector(
        StatefulRedisConnection<String, String> connection
    ) {
        this.connection = connection;
    }

    String apply(
        String key, long version, String status,
        String canonicalHash, String script
    ) {
        if (version < 1 || version > 9_007_199_254_740_991L) {
            throw new IllegalArgumentException("Bad version");
        }
        return connection.sync().eval(
            script,
            ScriptOutputType.VALUE,
            new String[] {key},
            Long.toString(version),
            status,
            canonicalHash
        );
    }
}
~~~

`script` is the **Lua content above**, loaded/deployed from a trusted config source; never accept script text from HTTP users. Production typically uses `EVALSHA`/driver script management, TLS, auth, and proper pooling/lifecycle. Keys must be derived from **authenticated tenant/aggregate identity**.

Because the script touches **one Redis key**, it needs no cross-slot transaction. If adding a receipt key and a counter key in Redis Cluster, ensure all keys of the atomic operation map to the **same hash slot**.

### 12.3. Redis Counters Need Receipt and Effect in the Same Script

Another variant incrementing a counter once per `eventId`:

~~~text
KEYS[1] = processed:{T-01}:evt-42
KEYS[2] = paid-count:{T-01}
ARGV[1] = checksum

if receipt exists:
    compare checksum; return ALREADY_APPLIED or CONFLICT
validate counter type/overflow before mutation
write receipt, increment counter
return APPLIED
~~~

This is **pseudocode**, not a script tested for all edge cases. Validate value types, overflow, TTL/retention, and restore policies before mutating; keep keys in the same slot. If the counter is only a cache, **recomputing from the source** is often easier to recover than maintaining receipts for every increment.

### 12.4. Redis Is Not the Source of Truth for an Order If Architecture Designates MongoDB

Redis has its own eviction/TTL/restart/persistence policies. If a status hash gets evicted/deleted, replaying event **v7** from a DLQ when the source is at v8 can recreate stale data. Therefore, include a **source snapshot/version check** on rebuild paths or a watermarked replay protocol; never assume Redis keeps `maxVersion` forever.

## 13. Cassandra: Event Ledger by Stable Primary Key

For an append-only timeline, a common fit is writing **one row per event** with a stable full primary key:

~~~sql
CREATE TABLE order_events_by_order (
    tenant_id text,
    order_id text,
    aggregate_version bigint,
    event_id text,
    event_type text,
    payload_hash text,
    occurred_at timestamp,
    PRIMARY KEY (
        (tenant_id, order_id),
        aggregate_version
    )
) WITH CLUSTERING ORDER BY (aggregate_version ASC);
~~~

Correctness depends on the event protocol: **each `aggregateVersion` has exactly one logical event** per order. If the domain allows multiple events per `aggregateVersion`, design an additional clustering key and uniqueness/ordering contract; never cram two events into one row.

### 13.1. Repeating `INSERT` with the Same Full Key Is Not Automatically Completely Safe

Cassandra uses upsert/last-write-wins by primary key. Re-inserting the same full key/same values can yield **the same logical row**, yet timestamps, TTL, concurrent writers, and **same version, different payload** still need handling:

- Retries generating a different client timestamp can rewrite existing data.
- A different `eventId` sharing the same `aggregateVersion` can overwrite the row.
- TTL can reset on replay, altering retention semantics.
- Same version with different payload must be a **conflict**, not resolved arbitrarily by last-write-wins.

### 13.2. LWT `IF NOT EXISTS` to Block Identity Conflicts

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

final class CassandraEventWriter {
    private final CqlSession session;
    private final PreparedStatement insertIfAbsent;

    CassandraEventWriter(CqlSession session) {
        this.session = session;
        this.insertIfAbsent = session.prepare("""
            INSERT INTO order_events_by_order (
                tenant_id, order_id, aggregate_version,
                event_id, event_type, payload_hash, occurred_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            IF NOT EXISTS
            """);
    }

    boolean insertNew(
        String tenantId,
        String orderId,
        long version,
        String eventId,
        String eventType,
        String checksum,
        java.time.Instant occurredAt
    ) {
        return session.execute(insertIfAbsent.bind(
            tenantId, orderId, version, eventId,
            eventType, checksum, occurredAt
        )).wasApplied();
    }
}
~~~

`wasApplied()=true` means the conditional insert succeeded as new. `false` only means **a row already existed at the conditional check**; to distinguish replay from conflict, read back `eventId` and `payload_hash` under your consistency policy rather than blindly ACKing. LWT/Paxos costs more than regular writes; benchmark and bound throughput.

### 13.3. A Receipt in One Partition Does Not Protect an Effect in Another Partition

Suppose a consumer executes:

~~~text
INSERT processed_events_by_tenant(tenantId, eventId) IF NOT EXISTS
INSERT order_events_by_order(tenantId, orderId, version, ...)
~~~

Those two statements do not become an atomic cross-partition transaction merely via Cassandra `LOGGED BATCH`. Crashing after the receipt but before the effect causes replay to skip an unrecorded timeline entry. Better to place **event identity directly on the effect row**, or model receipt/effect in the same partition/invariant under supported Cassandra semantics.

### 13.4. For Latest-State Projections, Use Versioned CAS

If the current row has `source_version=7` and the new event is v8, use an LWT condition on the expected version or appropriate conditional update model:

~~~sql
UPDATE order_latest_by_order
SET status = 'PAID', source_version = 8
WHERE tenant_id = 'T-01' AND order_id = 'O-42'
IF source_version = 7;
~~~

If v8 arrives when current is v6, `source_version = 7` fails: the consumer must check for a **version gap** or switch to full-snapshot logic. When the row does not exist yet, provide an `INSERT ... IF NOT EXISTS`/initialization path. LWT is a **conditional update within Cassandra**, not a cross-store transaction with Redis or Neo4j.

### 13.5. Cassandra Counters Cannot Tolerate Blind Replay

~~~sql
UPDATE product_view_counters
SET views = views + 1
WHERE tenant_id='T-01' AND product_id='BOOK-01';
~~~

Counter increments can duplicate after timeouts. Do not put a receipt in another key/partition and expect guaranteed exactly-once. For critical event statistics, consider storing **individual event IDs** and aggregating idempotently or recomputing counts from an authoritative ledger; approximate counters must be documented as such.

## 14. Neo4j: Unique Receipt + Graph Effect in the Same Transaction

For a graph projector, you can record **each business event** in Neo4j as a receipt node with unique identity and update the graph **within the same managed transaction**.

### 14.1. Constraints to Create via Migration

~~~cypher
CREATE CONSTRAINT applied_event_key IF NOT EXISTS
FOR (e:AppliedEvent)
REQUIRE e.eventKey IS UNIQUE;

CREATE CONSTRAINT projected_order_key IF NOT EXISTS
FOR (o:ProjectedOrder)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;
~~~

Constraint names/syntax must match your deployed Neo4j server version. Receipt `eventKey` carries canonicalized consumer scope + tenant + `eventId`, e.g., `neo4j-order-projector|T-01|evt-42` with collision-safe escaping/encoding.

### 14.2. Java Neo4j Transaction with Two Mutations

~~~java
import java.util.Map;
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;

final class Neo4jOrderEventProjector {
    private final Driver driver;

    Neo4jOrderEventProjector(Driver driver) {
        this.driver = driver;
    }

    void applyNewEvent(
        String eventKey,
        String tenantId,
        String orderId,
        String payloadHash
    ) {
        try (var session = driver.session(
            SessionConfig.forDatabase("neo4j")
        )) {
            session.executeWriteWithoutResult(tx -> {
                tx.run("""
                    CREATE (:AppliedEvent {
                        eventKey: $eventKey,
                        payloadHash: $payloadHash
                    })
                    """, Map.of(
                        "eventKey", eventKey,
                        "payloadHash", payloadHash
                    )).consume();

                tx.run("""
                    MERGE (o:ProjectedOrder {
                        tenantId: $tenantId,
                        orderId: $orderId
                    })
                    MERGE (e:AppliedEvent {eventKey: $eventKey})
                    MERGE (e)-[:APPLIES_TO]->(o)
                    """, Map.of(
                        "tenantId", tenantId,
                        "orderId", orderId,
                        "eventKey", eventKey
                    )).consume();
            });
        }
    }
}
~~~

This snippet builds an **event ledger and relationship**: if a second attempt tries `CREATE` on a receipt with the same `eventKey`, the unique constraint aborts the attempt and the transaction does not add a duplicate relationship. The caller must catch the constraint error **outside** and verify `payloadHash` on the receipt before classifying `ALREADY_APPLIED`/`DATA_CONFLICT`. Never treat every constraint violation as a valid duplicate.

`executeWriteWithoutResult` may retry the transaction callback on transient errors; keep `eventKey` deterministic. Never send emails, increment Redis counters, or charge payments inside the callback.

### 14.3. Receipts Prevent Duplicates, Yet Latest-State Updates Still Need Version Gates

Two events with **different `eventKey`s**, v8 and v7, can both create valid receipts. When concurrently updating `ProjectedOrder.status`, you need **serial processing per aggregate** or a tested sourceVersion check/write under locks/transactions alongside unique constraints. Never assume `MERGE` protects all business transitions; an unconditional `SET o.status=$status` can still regress state.

### 14.4. `MERGE` Is Not Idempotency for Counter Updates

~~~cypher
MERGE (c:Customer {customerId: $customerId})
SET c.totalOrders = coalesce(c.totalOrders, 0) + 1
~~~

Replaying an event increments `totalOrders` again even though `MERGE` does not duplicate Customer nodes. To increment once, bind the increment into a transaction with a unique event receipt **in the same graph database**, or recompute from relationships/events with durable identity.

## 15. Search Index: External Versioning Prevents Old Documents from Overwriting Newer Ones

A search document has a stable `_id` from `(tenantId,orderId)` and `sourceVersion`. In Elasticsearch/OpenSearch versions supporting **external versioning**, the indexer can instruct the engine to accept only versions greater than the current one.

~~~http
PUT /orders-search/_doc/T-01%3A%3AO-42?version=8&version_type=external
Content-Type: application/json

{
  "tenantId": "T-01",
  "orderId": "O-42",
  "status": "PAID",
  "sourceVersion": 8
}
~~~

When v7 arrives later, the engine can return `409 version conflict` instead of overwriting v8. However, **409 does not automatically mean `ALREADY_APPLIED`**: distinguish stale events, same-version replays, and identity conflicts. `external_gte` allows equal versions in some APIs, and should only be used when **the same version always carries the exact same canonical payload**; otherwise replay can overwrite with wrong content.

### 15.1. Deletes and Tombstones Have Lifetimes

A `DELETE` v9 applies, and much later event v8 arrives. A search engine may not keep version metadata for deleted documents indefinitely. Once tombstone/version metadata expires, old events risk **recreating the document**. For strict deletes:

- Keep a durable deletion ledger/tombstone or verify source state before upserting.
- Replay from sources holding reliable `deletedAt`/`deletionVersion`.
- Ensure reindex/rebuilds respect all deletes, including deletes occurring during backfill.
- Do not expose deleted PII via old indices/aliases/snapshots.

### 15.2. Search Is a Read Model, Not an Owner

Even with an idempotent indexer, search still has **refresh lag** and projection lag. Indexing an event successfully does not mean payment settled at the source. For current business state, query the Order owner; never conclude `search hits=0` means an Order does not exist.

## 16. MongoDB Change Streams: Resume Tokens Differ from `eventId`

MongoDB change streams can receive data mutations; each change carries a **resume token** to continue the stream after interruptions while sufficient oplog/history remains. However, a resume token is a **position in the change stream**, not necessarily a business `eventId`.

### 16.1. Two Kinds of Event Sources

| Source | What It Carries | Warning |
|---|---|---|
| **Outbox domain event** | `OrderPaid`, `eventId`, version, contracted payload | Producer must write outbox alongside domain change |
| **Table/collection CDC** | Insert/update/delete and technical metadata | Raw changes must be translated into business meaning if domain events are desired |
| **MongoDB change stream** | Change operation, `documentKey`, cluster metadata, resume token | Update events may carry only deltas; `fullDocument` lookup is not automatically a snapshot at event time |
| **Debezium envelope** | before/after/op/source metadata and connector-specific offsets | Envelope does not replace `eventId`/domain identity |

Do not use `resumeToken.toString()` as a durable business event ID across migrations/connectors without verifying encoding and lifecycle. An event may appear across multiple logs/cursors; **business IDs** must have a clear owner.

### 16.2. Change-Stream Processor Model

~~~mermaid
sequenceDiagram
    participant M as MongoDB Change Stream
    participant R as Java Relay
    participant B as Broker
    participant C as Java Consumer
    participant T as Target Store
    M->>R: Change + resume token
    R->>B: Publish stable event envelope
    B-->>R: Ack publish per durability contract
    R->>R: Persist safe source checkpoint
    B->>C: Deliver event
    C->>T: Idempotent mutation / receipt
    T-->>C: Confirmed or verified
    C->>B: Commit consumer offset / ACK
~~~

If the relay persists the resume token **before** durably publishing to the broker, a crash can **lose changes**. If publish succeeds yet the token checkpoint is unsaved, restart can republish, causing **duplicates** that consumers must tolerate. The same rule holds at the consumer: **safe effect first, offset/ACK after**.

### 16.3. Resume Tokens Are Valid Only Within the Retention Window

Oplog/CDC retention is finite; a worker stopped too long may fail to resume from an old token, requiring a **snapshot/backfill + stream catch-up** strategy. Never re-read the entire source and emit blind mutations if targets already hold newer versions or delete ledgers.

### 16.4. `UpdateDescription` and `fullDocument`

An update event may carry **changed fields** without the full document. If a consumer builds projections from deltas, it needs the right baseline version and gap handling. If the connector fetches `fullDocument` via lookup, the result may reflect the **document at later lookup time**, not necessarily the state of the original update alone. When writing `sourceVersion` to the target, bind the version **of the snapshot actually used**, never tagging newer data with an older envelope's version.

## 17. Kafka and Brokers: Offset Commit Is Not a DB Transaction

A Kafka consumer polls a batch, processes each event, and commits offsets. A dangerous pattern:

~~~text
poll records [offset 10, 11, 12]
commit offset 13 immediately
write records to Redis/Cassandra/Neo4j
crash before record 12
~~~

On restart, the consumer starts from offset 13 and **loses record 12's effect** because the offset jumped past it.

### 17.1. Safer Order

~~~text
poll record at offset 12
validate / idempotent apply to target
confirm commit or verify already applied
commit offset 13 (next offset to consume)
~~~

If crashing between apply and offset commit, the event **will be redelivered**, yet the target must return `ALREADY_APPLIED`/`STALE_EVENT` or handle replay safely. This is the standard at-least-once design.

### 17.2. Understand Auto-Commit Semantics

Enabling automatic offset commits in a workflow running async DB effects lets the auto-commit timer advance **before effects complete**. Manage ACKs/offsets explicitly per your framework (Spring Kafka, Kafka client, Kafka Streams, etc.) and bound concurrency. Never call commit from a thread unaware of which items succeeded.

### 17.3. Per-Partition Contiguous Frontier

If the same partition has offsets 10, 11, 12:

~~~text
offset 10: APPLIED
offset 11: RETRYABLE_FAILURE
offset 12: APPLIED
~~~

Do not commit **next offset 13** while the consumer still needs to handle offset 11 without a separate durable retry mechanism. The **frontier** advances only across safely/contiguously handled offsets; a sparse outcome ledger or durable DLQ workflow must own record 11 before the offset advances.

### 17.4. Rebalances and Multiple Consumer Instances

In a consumer group, partition ownership can shift. An old worker may still finish I/O after its partition moved to a new worker. **Target-side idempotency and version guards** remain essential even though Kafka normally assigns each partition to one consumer at a time. Never treat leases/partition ownership as a distributed transaction with a DB.

## 18. ACK Policy: Which Outcomes May Be Acknowledged?

| Outcome | ACK Immediately? | Condition |
|---|---|---|
| `APPLIED` | Usually yes | Effect committed/confirmed at target |
| `ALREADY_APPLIED` | Yes | Receipt/payload verified as same logical event |
| `STALE_EVENT` | Possibly | On latest-state projectors whose contract permits skipping older versions |
| `VERSION_GAP` | Do not rush | Delta/event ledger needs replay or source snapshot |
| `DATA_CONFLICT` | Never treat as success | Quarantine/alert and durable DLQ mechanism before advancing offset |
| `RETRYABLE_FAILURE` | No, unless durable retry ownership persisted | Bounded retry/backoff |
| `PERMANENT_FAILURE` | Per DLQ policy | ACK only after event is saved in reliable quarantine |
| `UNKNOWN_OUTCOME` | Not before reconciling | Inspect receipt/state; timeout does not prove failure |

**ACKing after durable DLQ publish** can make sense when a consumer must keep processing other records; however, DLQ does not mean the event was applied. The system needs owners, alerts, replay tools, and per-item resolution.

### 18.1. Poison Events Must Not Retry Forever

For example, an event with `schemaVersion=99` unknown to the consumer, or an invalid status payload. Retrying immediately 1,000 times will not make the schema compatible. Route to **quarantine with `eventId`, version, `reasonCode`, and redacted metadata**, raise an alert, and fix/redeploy or upcast. Never log full PII.

### 18.2. Do Not ACK Merely Because "The Client Was Called"

`client.update(...)` returns a Future, yet code hasn't awaited it or subscribed to the publisher. ACKing when **merely creating the stage/publisher** loses effects. Await the outcome and classify it, including partial bulk outcomes.

## 19. Concurrent Consumers: The Same Event Can Run in Two Places

~~~mermaid
sequenceDiagram
    participant A as Worker A
    participant B as Worker B
    participant D as Target Store
    A->>D: Read receipt e-42 absent
    B->>D: Read receipt e-42 absent
    A->>D: Write effect
    B->>D: Write effect
    A->>D: Write receipt
    B->>D: Write receipt
    Note over A,B: Check-then-act race if non-atomic
~~~

A JVM lock like `synchronized` protects only **within one process**; multiple pods/instances still compete. Distributed locks with TTLs/leases can also expire while an old worker keeps running. **Unique constraints/conditional writes/transactions at the target** are the necessary safeguard.

### 19.1. One Partition per Aggregate Reduces Reordering, Does Not Replace CAS

A broker key can be `tenantId + orderId` so events for the same aggregate land in one partition (when the broker preserves order per producer/partition contract). This reduces unordered concurrent writes, yet does not prevent retries, DLQ replays, or producers emitting wrong versions. Targets still need **`sourceVersion` guards** when business correctness depends on freshness.

### 19.2. Horizontal Scaling Requires Idempotency Outside JVM Memory

A `ConcurrentHashMap<eventId,Boolean>` or `Mono.cache()` lives in one process only. Restarts, autoscale, leader changes, or rebalances wipe that state. In-memory filters can act as **fast optimizations**, while correctness must rest on durable identity/guards in the proper scope.

## 20. Timeouts, Cancellation, and Unknown Commit Outcomes

~~~mermaid
sequenceDiagram
    participant C as Consumer
    participant D as Target DB
    C->>D: Apply e-42 v8
    D->>D: Commit
    D--xC: Response lost
    Note over C: UNKNOWN_OUTCOME
    C->>D: Read receipt/state by stable ID
    D-->>C: e-42 already applied
    C->>C: Classify ALREADY_APPLIED
    C->>C: ACK safely
~~~

There is no guarantee that "timeout means uncommitted". A reactive `timeout()` or HTTP request cancel may only stop waiting for a response; the DB may still execute it. **Never issue blind compensating/delete commands** merely because the caller stopped waiting.

### 20.1. Recovering from Unknown Outcomes

1. Keep the same `eventId`/`commandId` and normalized payload hash across retries.
2. Read the receipt and target state with suitable consistency.
3. If the same effect already applied: `ALREADY_APPLIED`.
4. If the target version is newer: classify stale/compacted appropriately.
5. If not yet applied at target: conditional retry with bounded deadline/backoff.
6. If indistinguishable: keep `UNKNOWN_OUTCOME` and send to reconciliation rather than reporting fake success.

### 20.2. Multi-Layer Retry Amplification

Drivers have internal retries, Reactor has `retryWhen`, brokers redeliver, and operators run manual DLQ replays. These layers **can multiply attempts**. Configure a shared retry budget, exponential backoff + jitter, global admission control, and circuit breakers/throttling when DBs overload; distinguish **read** retries from **non-idempotent write** retries.

### 20.3. Kafka "Exactly Once" Does Not Guarantee External DB Effects

Kafka transactions/Streams provide specific guarantees for Kafka topics/state/offsets within configured scope. When a consumer sends commands to **MongoDB/Redis/Cassandra/Neo4j outside Kafka transactions**, a window still exists where the DB committed yet the Kafka offset did not. To keep business effects from repeating, use **target-side idempotency** as described.

## 21. Backfill + CDC: Initial Snapshot and Changes During Scanning

When creating a new read model, reading the event stream from "now" is insufficient: you need **previously existing data**. Yet scanning the source can take tens of minutes while data keeps changing during the scan.

~~~text
09:00   Start MongoDB snapshot scan
09:10   Read Order O-42 at version 7
09:11   Source commits O-42 version 8
09:30   Snapshot scan ends
09:31   Activate read model
~~~

Without capturing **change event v8 during the scan**, the read model stalls at v7. "Having scanned the whole collection" does not guarantee a point-in-time consistent snapshot if writes continue.

### 21.1. Watermarked Protocol

~~~mermaid
flowchart TD
    S["Choose CDC offset / resume watermark"] --> B["Start capturing changes from watermark"]
    B --> C["Scan source snapshot in pages"]
    C --> D["Upsert read model with sourceVersion"]
    D --> E["Replay captured changes"]
    E --> F{"Backlog meets SLO and reconciled?"}
    F -- "No" --> E
    F -- "Yes" --> G["Switch read alias/routing to new projection"]
    G --> H["Continue live CDC consumption"]
~~~

Some connectors offer dedicated **snapshot modes and incremental snapshots**; never invent a "read current timestamp then scan" protocol without understanding snapshot consistency boundaries and ordering. Watermarks must tie to the **actual change source** (offset/sequence/resume token), not just the indexer's clock.

### 21.2. Seeing the Same Change Twice Is Normal

For instance, record v8 may be seen **in the snapshot** and again during CDC catch-up. If the projector uses stable IDs and version/payload guards, processing it twice produces the exact same valid state. Using `INSERT ... randomUUID()` turns rebuilds into duplicates.

### 21.3. Scan and Replay Must Share One Identity Contract

A backfill document for Order O-42 using ID `T-01::O-42` while the real-time consumer uses `O-42` creates duplicates. Both snapshot importers and event consumers must share:

- Canonical key encoder.
- Projection `schemaVersion`.
- Timestamp/decimal/string normalization.
- `sourceVersion` and checksum.
- Deleted-state/retention policies.

### 21.4. Switching Traffic Is Not Proof of Correct Data

Before serving the new read model:

1. Compare counts per tenant/status against source watermarks.
2. Sample IDs from source → target, checking versions/hashes.
3. Check for missing, orphan, stale, and deleted documents.
4. Test queries/indexes/ACLs and latency.
5. Confirm CDC lag is within SLO and the stream is advancing.
6. Prepare rollback/catch-up; never treat an alias switch as a data transaction.

## 22. Tombstones: Handling Repeated Deletes and Preventing Resurrection

An `OrderDeleted v9` event arrives when the target is at v8. The projector deletes the record; later `OrderPaid v8` is replayed. If the target kept no **deletionVersion/tombstone** and allows upserts when keys are missing, v8 can **resurrect the deleted Order**.

~~~text
Source: Order v9 = deleted
Target: remove Order document
Delayed consumer: upsert Order v8
Result: stale Order reappears  ❌
~~~

### 22.1. Options Against Resurrection

| Strategy | Idea | Trade-off |
|---|---|---|
| **Soft-delete tombstone** | Store key, `deleted=true`, `sourceVersion=9` | Cannot keep sensitive data indefinitely under erasure mandates |
| **Deletion ledger** | Store durable key + highest `deleteVersion` outside payload | Requires retention, permissions, and synchronization |
| **Authoritative snapshot check** | Before upserting an old event, check source deletion | Extra read/cost; must classify timeouts |
| **Ordered replay + watermark** | Protect source, cursors, and avoid out-of-contract replays | Must handle DLQs/manual replays and retention |
| **Versioned materialization** | Use `maxVersion` and guards for deletes/upserts | Store-dependent; may lack durable tombstones |

### 22.2. Privacy Deletion Is More Than Filtering Results

When a user requests personal data deletion, deletes must propagate to **all managed projections**, snapshots, logs, backups/retention, and reindex procedures per policy. Never keep full PII in tombstones "for dedup" while ignoring erasure requests. Keep **minimal non-PII identifiers/hashes/versions** per policy to stop replays without retaining forbidden payloads.

### 22.3. Handling Repeated Deletes

`DELETE` by stable key is usually idempotent regarding record absence, yet **does not stop retries of older UPSERTs after DELETE**. Delete handling must therefore combine ordering/versions/deletion ledgers; never claim an entire sync pipeline is idempotent simply because running `DELETE` twice does not error.

## 23. Schema Evolution: Replaying Old Data with New Code

A v3 consumer can receive a `schemaVersion 1` event from a DLQ or broker replay. Not every v1 payload has fields required by v3. In that case:

- Provide tested, versioned **upcasters/compatibility transforms**.
- Use default values only when they do not distort business meaning.
- Never coerce unknown enums/`eventType`s into fake safe states.
- A valid v1 event may already have been applied by a v2 mapper; reprocessing to populate a v3 index is a **projection rebuild**, not creating a new business event.
- Converter changes (Money cents ↔ decimal units, date/timezone) must stay consistent with checksums/idempotency.

### 23.1. Java Event Validator and Upcaster Interface

~~~java
record RawChange(
    String eventId,
    int schemaVersion,
    String tenantId,
    String aggregateId,
    long aggregateVersion,
    String eventType,
    String rawPayload
) {}

record CanonicalChange(
    String eventId,
    String tenantId,
    String aggregateId,
    long aggregateVersion,
    String eventType,
    String canonicalPayloadHash
) {}

interface EventUpcaster {
    CanonicalChange validateAndUpcast(RawChange input);
}
~~~

This is an application contract, **not an implemented JSON parser**. In production, parsers must cap payload size/depth, validate schemas, safely reject unknown types, and canonicalize identities and hashes. Never deserialize arbitrary Java class names taken from untrusted payloads.

### 23.2. Source Version Differs from Projection Rebuild Version

If read model schema v3 replaces v2, the same e-42 may need to be applied **once per projection generation**. A receipt keyed solely by `eventId` shared across all versions will cause a v3 rebuild to skip events because v2 processed them. Include **consumer/projection generation** in receipt scope or create a new index/table generation with independent checkpoints.

### 23.3. Delta Patches May Not Be Commutative

`ADD tag=A` and `REMOVE tag=A` cannot be arbitrarily reordered and yield the same result. The same applies to increments/decrements, audit actions, or baseline-dependent state transitions. Under at-least-once/out-of-order delivery, consider:

1. Replacing patches with versioned **authoritative snapshots**.
2. Using per-aggregate ordered streams and gap detection.
3. Expressing events via commutative/idempotent operations where suitable (e.g., set membership with event IDs/CRDTs when genuinely needed).
4. Using a ledger and computing projections in canonical order.

Do not assume every JSON patch is safe to replay.

## 24. Reactive Consumers: Deferred I/O and Resubscription

In Java Reactor/Spring WebFlux, a `Mono<Void>` can be a **cold publisher**. When the consumer framework subscribes, DB I/O starts; a `retryWhen` or consumer redelivery can re-trigger it.

### 24.1. Return Pipelines Instead of Subscribing Directly

~~~java
import reactor.core.publisher.Mono;

interface IdempotentChangeSink {
    Mono<ApplyOutcome> apply(CanonicalChange event);
}

final class ChangeConsumer {
    private final IdempotentChangeSink sink;

    ChangeConsumer(IdempotentChangeSink sink) {
        this.sink = sink;
    }

    Mono<ApplyOutcome> handle(CanonicalChange event) {
        return Mono.defer(() -> sink.apply(event));
    }
}
~~~

The framework/broker adapter **owns the subscription and ACK boundary**; never call `handle(event).subscribe()` and ACK immediately without knowing the outcome. When retrying the same event, `Mono.defer` re-runs the operation; `sink`/target must enforce idempotency.

### 24.2. From Cassandra `CompletableFuture` to `Mono`

~~~java
Mono<com.datastax.oss.driver.api.core.cql.AsyncResultSet> execute =
    Mono.fromCompletionStage(() -> session.executeAsync(statement));
~~~

`session`/`statement` are Cassandra driver session/prepared statement instances. `fromCompletionStage(Supplier)` starts an async operation **per subscription**; two subscriptions send two writes. Conversely, `Mono.fromCompletionStage(existingStage)` wraps an already-started stage, so `retry` on it does not issue a new RPC. Neither replaces `sourceVersion`/receipts.

### 24.3. Do Not ACK in `onNext` Before Transactions Complete

A `Mono<Void>` completes without emitting any `onNext` signal; relying on `doOnNext` to ACK can skip ACKing or ACK at the wrong time. When a transaction must commit, ACK only after the completion signal **per the adapter's confirmation semantics**. `doFinally(CANCEL)` does not prove the effect rolled back.

### 24.4. Bound In-Flight Events

~~~java
Flux.fromIterable(events)
    .flatMap(event -> sink.apply(event), 8);
~~~

`flatMap(...,8)` caps inner subscriptions within **one `Flux` subscription**, not across the process/cluster. If the same aggregate has ordered v7/v8 events, `flatMap` can also reorder them. Use partition keys/`concatMap` per aggregate or version guards; set global in-flight limits, broker prefetch/backpressure, max pages/bytes, and deadlines.

### 24.5. Cached Signals Are Not Durable Inboxes

`Mono.cache()` shares a signal within the lifetime of **that single `Mono` instance**, yet JVM restarts, new requests, or other workers do not share it. Never use Reactor caches, local `Set<eventId>`s, or in-process `synchronized` blocks as cross-process exactly-once guarantees.

## 25. Security in Event/CDC Pipelines

An event can contain addresses, emails, payment metadata, and tenant identifiers. Duplication/replay does not grant every worker permission to read full payloads.

- **Least privilege:** relays read only needed sources/outboxes; consumers write only scoped target projections and inboxes.
- **Tenant isolation:** derive identity from trusted sources; validate `tenantId` when building keys/queries, rejecting forged events from untrusted producers.
- **Transport:** TLS, certificate verification, and auth/rotation across MongoDB, Redis, Cassandra, Neo4j, and brokers.
- **Payload minimalism:** send only fields needed for projections; never copy payment secrets to graphs/caches/logs.
- **DLQ/quarantine:** redact payloads, encrypt/restrict access, enforce retention policies.
- **Replay authorization:** who may replay old events, from which offset, and into which projection generation?
- **Deletion:** privacy deletes/tombstones must apply across rebuilds and data retained in indexes/backups.

### 25.1. Do Not Turn IDs into Metric Labels

Never attach raw `eventId`, `customerId`, email, or `orderId` to Prometheus labels: huge cardinality and PII leakage risks. Use `store`/`consumer`/`eventType`/`outcome`/`tenantTier`; keep event details in access-controlled traces/logs.

## 26. Observability: Knowing Whether Events Replayed and Re-Applied

A useful dashboard does not just count "messages consumed"—it separates **deliveries, attempts, and effects**:

| Suggested Metric | Purpose |
|---|---|
| `consumer_deliveries_total` | Every time broker delivers an event |
| `consumer_apply_attempts_total` | Handler starts target I/O |
| `consumer_applied_total` | Confirmed effects |
| `consumer_already_applied_total` | Verified replays |
| `consumer_stale_event_total` | Older versions skipped |
| `consumer_version_gap_total` | Missing predecessor/baseline |
| `consumer_data_conflict_total` | Same identity/version, different payload |
| `consumer_unknown_outcome_total` | Uncertain commit status |
| `consumer_retry_total` | Bounded retry attempts |
| `consumer_dlq_total` | Events moved to quarantine/DLQ |
| `consumer_lag_seconds` | Delay between source commit and projection apply |
| `consumer_oldest_pending_age_seconds` | Detects stuck backlogs |
| `consumer_inflight_operations` | Load on each target |
| `consumer_checkpoint_frontier` | Contiguously confirmed offset |
| `consumer_reconciliation_mismatches_total` | Source/target drift |
| `consumer_delete_sla_breaches_total` | Deletes lagging past policy |

These are **suggested metric names**, not claims that drivers emit these exact metrics out of the box. Split **lag across source→broker**, **broker→consumer**, and **consumer→target visible** where needed; target commit does not automatically mean search refreshed.

### 26.1. Trace by Logical Event, Not One Network Request

Propagate correlation IDs/baggage across outbox/CDC/brokers to consumers; each delivery/attempt gets its own span while retaining `eventId` in access-controlled logs/traces. When a consumer reports `ALREADY_APPLIED`, operators must be able to find the **initial applying attempt** and target receipt/version.

### 26.2. Do Not Measure Duplicate Ratio Alone

A high duplicate ratio may reflect crashes/rebalances, broker policy, or intentional replays. More important is that **duplicated business effects** stay near zero per invariants, **stale updates** never regress state, **conflicts** have owners, and reconciliation has no unbounded backlog.

## 27. Runbook: Why Was an Event Processed Multiple Times?

~~~mermaid
flowchart TD
    A["Event e-42 processed more than once"] --> B{"Same eventId and same payload?"}
    B -- "No" --> C["DATA_CONFLICT / producer identity bug"]
    B -- "Yes" --> D{"Target receipt/version accurate?"}
    D -- "Yes" --> E["ALREADY_APPLIED: ACK safely"]
    D -- "No" --> F{"Could effect have committed with lost ACK?"}
    F -- "Yes" --> G["Reconcile source/target before retry"]
    F -- "No" --> H{"Schema/permission/gap error?"}
    H -- "Yes" --> I["Quarantine / upcast / replay missing data"]
    H -- "No" --> J["Bounded retry with stable identity"]
    G --> K["Repair drift and inspect consumer offset"]
    J --> K
~~~

### 27.1. Investigation Order

1. Check the authoritative source: is the event genuine, with unique `eventId`/`aggregateVersion` per protocol?
2. Check if outbox/CDC relay republished after losing an ACK/checkpoint.
3. Check broker offsets, consumer group rebalances, DLQ replays, and manual backfills.
4. Check target receipt/`sourceVersion`/hash and read consistency level.
5. Classify exact replay/stale/version gap/identity conflict.
6. After post-write timeouts, reconcile the effect rather than assuming uncommitted.
7. Check multi-layer retries and concurrent workers.
8. Advance offsets/ACKs only after safe handling or durable quarantine.
9. If the projection is missing/stale, repair from source snapshots/change logs via idempotent repair.

### 27.2. A Duplicate Can Signify Healthy Recovery

After a broker rebalance or CDC restart, a few events redelivering is normal. If the target returns `ALREADY_APPLIED` with matching checksum/version and the consumer ACKs safely, **idempotency is working**—there is no need to try "eliminating every duplicate before delivery".

## 28. Unit Test: A Verifiable Idempotency Model

A pure Java test clarifies exactly how **two events with the same identity** behave before integrating databases. This **does not replace MongoDB/Redis/Cassandra/Neo4j transactions/CAS**.

### 28.1. In-Memory Inbox Demo

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

final class FakeInbox {
    private final ConcurrentHashMap<String, String> seen =
        new ConcurrentHashMap<>();
    private final AtomicInteger applied = new AtomicInteger();

    ApplyOutcome apply(
        String eventKey,
        String payloadHash
    ) {
        String existing = seen.putIfAbsent(
            eventKey, payloadHash
        );
        if (existing == null) {
            applied.incrementAndGet();
            return ApplyOutcome.APPLIED;
        }
        return existing.equals(payloadHash)
            ? ApplyOutcome.ALREADY_APPLIED
            : ApplyOutcome.DATA_CONFLICT;
    }

    int appliedCount() {
        return applied.get();
    }
}
~~~

**Critical warning:** This fake violates safety if the JVM crashes **after `seen.putIfAbsent` and before `applied.incrementAndGet`**. In memory, those two operations lack a shared transaction even though `putIfAbsent` is atomic on the map. The test only verifies identity/filtering in one process; production must protect **effect + receipt** in a DB atomic scope.

### 28.2. JUnit Testing Duplicate and Identity Conflict

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class FakeInboxTest {
    @Test
    void replayDoesNotCountTwiceInOneProcess() {
        FakeInbox inbox = new FakeInbox();

        assertEquals(
            ApplyOutcome.APPLIED,
            inbox.apply("T-01|evt-42", "hash-a")
        );
        assertEquals(
            ApplyOutcome.ALREADY_APPLIED,
            inbox.apply("T-01|evt-42", "hash-a")
        );
        assertEquals(
            ApplyOutcome.DATA_CONFLICT,
            inbox.apply("T-01|evt-42", "hash-b")
        );
        assertEquals(1, inbox.appliedCount());
    }
}
~~~

In an integration test, replace `FakeInbox` with a target having unique receipt+effect and **restart the process between two attempts**. A passing in-memory test does not prove at-least-once processing works across crashes/failovers.

### 28.3. Simulated Atomic Version Guard

~~~java
import java.util.concurrent.atomic.AtomicReference;

record State(long version, String status, String hash) {}

final class FakeLatestState {
    private final AtomicReference<State> current =
        new AtomicReference<>(new State(0, "UNKNOWN", ""));

    ApplyOutcome apply(State incoming) {
        for (;;) {
            State old = current.get();
            if (incoming.version() < old.version()) {
                return ApplyOutcome.STALE_EVENT;
            }
            if (incoming.version() == old.version()) {
                return incoming.hash().equals(old.hash())
                    ? ApplyOutcome.ALREADY_APPLIED
                    : ApplyOutcome.DATA_CONFLICT;
            }
            if (current.compareAndSet(old, incoming)) {
                return ApplyOutcome.APPLIED;
            }
        }
    }

    State snapshot() {
        return current.get();
    }
}
~~~

`AtomicReference.compareAndSet` simulates atomic state transitions within **one JVM**. In production, use **server-side conditional writes/transactions** at the target store; local CAS does not protect across multiple service replicas.

### 28.4. Testing Out-of-Order v8 Then v7

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class LatestStateOrderTest {
    @Test
    void lateOldEventCannotOverwriteNewState() {
        FakeLatestState target = new FakeLatestState();
        assertEquals(
            ApplyOutcome.APPLIED,
            target.apply(new State(8, "PAID", "h8"))
        );
        assertEquals(
            ApplyOutcome.STALE_EVENT,
            target.apply(new State(7, "PENDING", "h7"))
        );
        assertEquals(
            ApplyOutcome.ALREADY_APPLIED,
            target.apply(new State(8, "PAID", "h8"))
        );
        assertEquals(
            ApplyOutcome.DATA_CONFLICT,
            target.apply(new State(8, "CANCELLED", "other"))
        );
        assertEquals(8, target.snapshot().version());
        assertEquals("PAID", target.snapshot().status());
    }
}
~~~

This test verifies **latest snapshot semantics**. It does not apply to an audit ledger required to store every event. Full snapshots may allow version gaps; deltas must add gap tests.

## 29. Integration / Failure-Injection Test Matrix

| Scenario | Sandbox Action | Must Prove |
|---|---|---|
| Exact replay | Send e-42 twice | One effect per contract; second returns `ALREADY_APPLIED` |
| Identity conflict | Same `eventId`, different hash | `DATA_CONFLICT` and state unchanged |
| Out-of-order | Send v8 then v7 | Latest-state target does not revert to v7 |
| Version gap (delta) | Receive only v8 missing v7 | Does not apply delta blindly |
| Two concurrent workers | Send e-42 simultaneously through barrier | Atomic receipt/guard blocks double effect |
| Crash after receipt before effect | Inject kill at risk point | Transaction rolls back or recovers clearly; no false ACK |
| Crash after effect before ACK | Kill consumer after DB commit | Idempotent redelivery |
| Connection reset after commit | Proxy drops response | `UNKNOWN_OUTCOME` reconciled |
| Redis Lua duplicate | Call script twice with same hash | One state update; second returns `ALREADY_APPLIED` |
| Redis Lua hash conflict | Same version, different hash | Payload not overwritten |
| Cassandra LWT | Two inserts same PK | One applied, one false with payload checked |
| Cassandra counter retry | Deliberate retry increment | Exposes double-count risk without receipt |
| Neo4j unique receipt | Two transactions same `eventKey` | No duplicate receipt/graph effects |
| Neo4j v8→v7 | Two valid `eventId`s | Needs version/order guard, not unique receipt alone |
| Source delete v9 then upsert v8 | Replay past tombstone window | Record not resurrected |
| Inbox TTL expired | Replay from broker days later | Guard/retention strategy still holds |
| Early CDC checkpoint | Crash after saving offset before broker publish | Test exposes loss risk and prevention policy |
| Early broker ACK | Crash after ACK before target commit | No event loss in valid implementation |
| Kafka rebalance | Kill worker between DB write and offset commit | Recovery/replay does not multiply business effects |
| Backfill + CDC overlap | Update source during snapshot scan | Captures change and avoids stale output |
| Schema v1 replayed on v3 consumer | Upcast/validation | Does not silently default wrong business state |
| Target unavailable | Redis/Cassandra/Neo4j outage | Backlog/limits/retries; source owner still commits |
| DLQ replay | Fix bug and replay old records | Receipt/generation scope accurate |
| Privacy delete | Delete then rebuild | PII never reappears |

### 29.1. Test What Actually Matters

Do not just assert a handler was called once or `StepVerifier.verifyComplete()`. Read **real database effects**:

- How many documents/nodes/rows remain?
- By how much did the counter increment?
- Are stored `sourceVersion`, checksum, and event IDs accurate?
- Does a receipt exist without an effect, or an effect without a receipt?
- Did the consumer ACK/commit offsets strictly after the effect?

Some DBs have consistency/replication delays; use bounded polling with deadlines/appropriate consistency to avoid flaky tests rather than fixed sleeps.

### 29.2. Test Multiple Concurrent Instances

Use two or more workers/processes with a barrier forcing the same `eventId` to run concurrently. A unit test using `synchronized` in one JVM does not model races across Kubernetes pods. Observe real lock/LWT/unique-constraint behavior of the **deployed database**.

### 29.3. Never Run Fault Injection on Production

Network chaos, process kills, deleting Redis keys, resetting Cassandra clusters, and delete-by-query belong strictly in isolated sandbox/QA environments under approved procedures. While authoring this Knowledge piece, **no tests or tasks were executed against live systems**.

## 30. Case Study Exercises: Writing Safe Change Consumers

**Context:** A Java Commerce Service uses MongoDB as the Order authority, with outbox/CDC pushing `OrderCreated`/`OrderPaid`/`OrderDeleted` through Kafka. Redis holds latest order status, Cassandra stores the timeline, Neo4j maintains Customer–Order–Product relationships, and Elasticsearch/OpenSearch provides full-text search. Producers guarantee monotonically increasing `aggregateVersion` per Order, yet events can arrive **duplicated and out of order**.

### Exercise A — Classifying Duplicates

~~~json
[
  {"eventId":"e8","aggregateId":"O-42","aggregateVersion":8,"status":"PAID","checksum":"h8"},
  {"eventId":"e8","aggregateId":"O-42","aggregateVersion":8,"status":"PAID","checksum":"h8"},
  {"eventId":"e7","aggregateId":"O-42","aggregateVersion":7,"status":"PENDING","checksum":"h7"},
  {"eventId":"e8","aggregateId":"O-42","aggregateVersion":8,"status":"CANCELLED","checksum":"bad"}
]
~~~

If Redis is currently at v7 and messages arrive in the order above, classify `APPLIED`, `ALREADY_APPLIED`, `STALE_EVENT`, and `DATA_CONFLICT`. Can the same `eventId` with a different payload be considered a valid duplicate?

### Exercise B — Reordering Inbox/Effect

A consumer checks an inbox in MongoDB, increments a Redis counter, and then writes the inbox receipt. Two workers run and one crashes between the two operations.

**Task:** trace two schedules causing miscounts, explain why reversing the order still fails, and propose combining effect/receipt in Redis Lua or an event aggregate instead of a cross-database receipt.

### Exercise C — Kafka Offset

Consumer polls offsets 100, 101, 102. After processing:

~~~text
100: APPLIED
101: RETRYABLE_FAILURE
102: APPLIED
~~~

**Task:** may next offset 103 be committed? If 101 is written to a confirmed durable retry topic/queue, what must be stored so events are not lost when the consumer advances its offset?

### Exercise D — MongoDB Inbox Transaction

Write Java Sync Driver code updating `OrderSummary` from v7→v8 and inserting inbox receipt e8 **in the same MongoDB transaction**. Explain what happens if:

1. Receipt insert is duplicate.
2. Version condition does not match.
3. DB commits yet response is lost.
4. Handler is invoked again after broker rebalance.
5. Target summary does not yet exist.

### Exercise E — Redis Version Lua

Apply the script from Section 12 to a Redis hash at v7, then send v8, v8 same hash, v7, and v8 different hash sequentially. **Task:** record outcomes, verify Redis never regresses, and explain why a full-snapshot event v9 can update v7 even if v8 is missing.

### Exercise F — Cassandra Ledger

Design a table partitioned by `(tenant_id,order_id)` and clustered by `aggregate_version`. Two workers both receive e8. **Task:** use `IF NOT EXISTS`, inspect `wasApplied()` and payload; explain why a receipt in another partition does not protect timeline write atomicity.

### Exercise G — Neo4j Projector

A listener executes `MERGE (o:Order {...}) SET o.totalPaid=o.totalPaid+100`. **Task:** show why `MERGE` does not stop duplicate increments, add a unique `AppliedEvent` receipt in the same transaction, and distinguish exact-replay protection from v8/v7 ordering protection.

### Exercise H — Delete, Replay, and Privacy

Order O-42 v9 was deleted from the Search index. Days later, a DLQ consumer re-receives v8. **Task:** explain tombstone expiration risk, propose a deletion ledger/authoritative check, and specify a policy preventing PII re-exposure during reindex.

### Exercise I — Snapshot + CDC

Backfill scans Order v7 at 09:10; source updates v8 at 09:12; job finishes at 09:30. **Task:** pick a source watermark, capture changes concurrently, use version guards for overlap, and verify the index before cutover. What goes wrong if relying solely on Java's `now()` as the CDC cursor?

### Exercise J — Payload Schema Migration

`schemaVersion=1` events have only `amount=12500` (cents), while consumer v3 expects `totalMinorUnits` and `currency`. **Task:** write an upcast/validation policy, handle missing currency, ensure checksums do not drift across retries, and distinguish schema migration from business `aggregateVersion`.

### Exercise K — Timeout After Commit

A consumer writes e8 to MongoDB yet the network drops the ACK. On restart, the same event arrives again. **Task:** explain why you must never blindly issue `delete` to "compensate" or retry incrementing a counter, how to read receipt/version, and when to classify `UNKNOWN_OUTCOME`.

### Exercise L — API Design and Freshness

Order Service returns success right after MongoDB commits, while Redis cache and Neo4j graph update seconds later. **Task:** state which APIs read the source owner for fresh transaction details, which may advertise eventual consistency, and how to monitor projection lag and reconcile.

### Exercise M — Cross-Tenant Attack

A worker receives event e8 of tenant T-02 yet the target key computes to tenant T-01. **Task:** propose source validation, canonical scoped identity, least-privilege auth, collision-free keys, and tests proving zero cross-tenant impact.

### Exercise N — Reactive Retry

~~~java
Mono<Void> operation = Mono.defer(
    () -> redisTemplate.opsForValue()
        .increment("paidCount")
        .then()
);
return operation.retry(2);
~~~

**Task:** explain how many increments can occur, why `Mono.defer` only defers creation without blocking duplicates, and how to replace it with an idempotent event projection backed by receipts/versions.

## 31. Reference Solutions and Tool Selection by Goal

| Exercise | Target Conclusion |
|---|---|
| A | First v8 `APPLIED`, replay v8 `ALREADY_APPLIED`, v7 `STALE`, same v8 different hash `DATA_CONFLICT` |
| B | Check-then-act and crash windows; receipt/effect must share an atomic scope or effect itself must be idempotent |
| C | Do not commit past 101 without durable retry ownership; advance next offset/frontier properly |
| D | Receipt+effect in same tx; classify duplicate/condition; unknown commit requires readback |
| E | Lua checks version+hash atomically; full snapshots may jump versions per policy |
| F | Stable primary key and LWT; inspect payload on `false` rather than confusing with network error |
| G | `MERGE` node does not block additions; unique receipt transaction handles exact replay, version guard handles ordering |
| H | Durable deletion ledger/source tombstones and privacy policy during rebuilds |
| I | CDC watermark + snapshot + catch-up + reconciliation; never use local clocks as cursors |
| J | Rule-based upcast, never guess missing currency, canonical checksum, and separate `schemaVersion` |
| K | `UNKNOWN_OUTCOME`; read receipt/state, never blindly compensate/delete or retry non-idempotent effects |
| L | Details/commands query owner; cache/graph/search track lag and metrics |
| M | Tenant scope in identity, authorization, isolation tests, and validation |
| N | Cold source resubscription sends new requests; Redis increments must dedup or recompute from source |

### 31.1. Choosing the Right Tool per Effect

| Destination and Goal | Preferred Approach | Avoid |
|---|---|---|
| MongoDB latest summary | Conditional update by `sourceVersion`, transaction inbox if multi-doc | `find` then `save` without CAS |
| MongoDB audit event | Stable `_id`/unique index and payload check | Random ID per replay |
| Redis latest state | Lua/Function version+hash or idempotent `SET` snapshot | `INCR` to recompute status |
| Redis paid count | Receipt + effect in same Lua/same slot or derive from source | Separate `GET` receipt → `INCR` → `SET` receipt |
| Cassandra timeline | Stable full primary key, LWT if conflict checks needed | Counter batches or generated timestamps replacing event IDs |
| Cassandra latest state | Conditional LWT by version/same partition | Blind last-write-wins writes of old snapshots |
| Neo4j graph fact | Unique event receipt + graph change in one transaction | `MERGE` + unguarded increment |
| Search document | Stable `_id`, `sourceVersion`/external version, deletion policy | Unconditional indexing of old events |
| Multi-store read models | Outbox/CDC + idempotent consumers | Imaginary cross-store single transaction |

### 31.2. Three Questions in Every Code Review

1. **Identity:** no matter how many times a logical event arrives, does it retain the exact same identity/payload contract?
2. **Atomic boundary:** is the dedup check/receipt bound to the **real effect**, and which database defines that boundary?
3. **Recovery:** after crashes, lost ACKs, gaps, deletes, or long-term replays, how is the target verified/repaired from the source?

If you cannot answer these, an in-JVM "processed IDs" cache or a broker flag named "exactly-once" has not solved consumer correctness.

## 32. Production Checklist for Idempotent Change Consumers

1. **Ownership:** authoritative source for every aggregate and effect clearly identified?
2. **Consumer purpose:** is this a latest-state projection, audit ledger, counter, notification, or command?
3. **Delivery semantics:** broker/CDC at-least-once, checkpoint/ACK/rebalance contracts clear?
4. **Event ID:** each logical event has a stable `eventId` unchanged across retries/replays?
5. **Aggregate identity:** `tenantId + aggregateId` canonicalized with zero tenant collisions/crossovers?
6. **Consumer scope:** receipts never improperly shared across Redis, Cassandra, Neo4j, and search projectors?
7. **Source version:** per-aggregate monotonic version or authoritative ordering exists?
8. **Schema version:** separated from `aggregateVersion` and projection-generation version?
9. **Payload:** validated/upcast without dangerously defaulting unknown values?
10. **Payload hash:** canonicalization stable across retries, Java versions, and schema migrations?
11. **Duplicates:** exact-event replay verified by payload, not ID alone?
12. **Conflicts:** same `eventId`/version with different payload yields `DATA_CONFLICT` rather than picking arbitrarily?
13. **Ordering:** late v7 cannot overwrite v8 on latest-state projections?
14. **Gaps:** deltas needing predecessors are not blindly applied when v7 is missing?
15. **Effect scope:** receipt and effect live in the same atomic scope whenever feasible?
16. **MongoDB:** transaction receipt+projection shares the same session, with unique constraints/conditional updates?
17. **MongoDB callbacks:** no external side effects inside callbacks that may retry?
18. **Redis:** snapshot Lua/Functions compare `sourceVersion` + hash atomically?
19. **Redis counters:** receipt and increment not split into two separate writes?
20. **Redis Cluster:** multi-key scripts/receipts share a hash slot when needed?
21. **Redis TTL:** receipts do not expire before the replay horizon unless another guard exists?
22. **Cassandra:** ledgers use stable partition/clustering keys and never blindly overwrite differing payloads?
23. **Cassandra LWT:** `wasApplied=false` classified properly, not treated as a network error?
24. **Cassandra counters:** avoid blind retry of counter increments?
25. **Neo4j:** unique event receipt + graph mutation inside the same transaction?
26. **Neo4j MERGE:** never assume `MERGE` node guarantees once-only increments?
27. **Search:** stable document IDs/versions; version conflicts not blindly treated as success?
28. **Deletion:** late upserts cannot resurrect deleted records?
29. **Privacy:** reindexes/backups/receipts obey deletion/retention policies?
30. **CDC:** resume tokens/offsets checkpointed after durable publish?
31. **Snapshot:** backfill and CDC overlap have proper watermarks without losing changes?
32. **Broker:** ACK offsets only after confirmed/already-applied target effects or durable quarantine?
33. **Frontier:** parallel processing never commits past gaps lacking durable ownership?
34. **Multi-instance:** unique/CAS/transactions protect races across pods, not just JVM `synchronized`?
35. **Unknown outcomes:** timeouts/cancellations reconciled by stable IDs before retrying?
36. **Retry policy:** backoff/jitter/deadlines, SDK retries, and broker redelivery budgets accounted for?
37. **Backpressure:** in-flight work, batch sizes, memory, partition fan-out, and queue retention bounded?
38. **DLQ:** has owners, alerts, replay procedures, and PII restrictions in quarantine?
39. **Reconciliation:** mechanism to compare source vs. target by ID/version/hash and repair safely?
40. **Metrics:** deliveries, attempts, applied, replays, stale, gaps, conflicts, unknowns, and lag measured separately?
41. **Tenant auth:** only process events from trusted sources, with tenant-scoped keys/queries?
42. **Testing:** integration tests cover post-commit pre-ACK crash, two concurrent workers, version gaps, delete/rebuild?
43. **Deployment:** schemas/indexes/unique constraints created before consumer code, with a migration plan?
44. **Rollback:** projection generation/receipt scoping enables rollback/rebuild without losing or multiplying events?
45. **Documentation:** APIs publish freshness/eventual consistency SLAs and how to query source for immediate truth?

## 33. Takeaways

**Receiving an event multiple times is normal in systems with retries and at-least-once delivery.** The practical goal is not "prevent every network duplicate", but **ensure every re-execution of the same change preserves business invariants**.

Use a **stable `eventId`** to identify one logical event, **`aggregateVersion`** to handle out-of-order changes, and a **payload checksum** to catch identity conflicts. For latest-state projections, use **server-side version guards**; for audit ledgers, use **stable event record identities**; for counters/notifications, use receipts or rebuildable effects.

**Receipts and effects are safe only when an atomic scope genuinely covers both.** MongoDB transactions can write an inbox alongside the projection; Redis Lua can check versions and update a hash in one server-side execution; Cassandra LWTs guard conditional mutations within supported scopes; Neo4j can create a unique receipt node and graph effect in one transaction. **None of these automatically protects an effect in another database.**

With CDC/brokers, **commit source/outbox first, publish/checkpoint safely, apply/verify target first, ACK consumer after**. If a commit succeeds yet the ACK is lost, reprocessing must return `ALREADY_APPLIED` or reconcile—never increment counters or charge payments again. When building projections from snapshots + change streams, enforce watermarks and version guards to survive overlaps, gaps, and replays.

**Idempotency does not solve everything.** It does not replace ordering, transaction isolation, authorization, deletion/privacy, retention, backpressure, capacity, schema compatibility, or data quality. A production consumer needs **identification → conditional application → verification → ACK → monitoring → drift repair** proven through fault-injection tests.

### Official References for API and Version Verification

- [MongoDB — Change Streams](https://www.mongodb.com/docs/manual/changeStreams/)
- [MongoDB — Transactions](https://www.mongodb.com/docs/manual/core/transactions/)
- [MongoDB — Atomicity of Write Operations](https://www.mongodb.com/docs/manual/core/write-operations-atomicity/)
- [MongoDB — watch() / resume tokens](https://www.mongodb.com/docs/manual/reference/method/db.collection.watch/)
- [Redis — Lua Scripting](https://redis.io/docs/latest/develop/programmability/eval-intro/)
- [Redis — Transactions and WATCH](https://redis.io/docs/latest/develop/using-commands/transactions/)
- [Apache Cassandra — CQL Data Manipulation](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html)
- [Apache Cassandra Java Driver — Async Programming](https://apache.github.io/cassandra-java-driver/4.18.0/core/async/)
- [Neo4j Java Driver — Transactions](https://neo4j.com/docs/java-manual/current/transactions/)
- [Neo4j — Constraints](https://neo4j.com/docs/cypher-manual/current/constraints/)
- [Apache Kafka — Documentation and message delivery semantics](https://kafka.apache.org/documentation/)
- [Debezium — MongoDB Connector](https://debezium.io/documentation/reference/stable/connectors/mongodb.html)
- [Elasticsearch — Index API and external versioning](https://www.elastic.co/docs/api/elasticsearch/operation/operation-index)
- [Project Reactor — Error handling and retry](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html)
