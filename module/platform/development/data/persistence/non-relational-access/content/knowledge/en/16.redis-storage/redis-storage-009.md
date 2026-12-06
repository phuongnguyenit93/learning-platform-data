# Redis Streams for Storing Stream Records and Limits vs. Pub/Sub

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — Java applications accessing document, key-value, wide-column, and graph NoSQL stores using MongoDB, Redis, Cassandra, and Neo4j; designing driver read/write operations alongside evaluating indexes, consistency, transactions, scaling, and failure handling.  
> **Chapter:** Redis Storage. This lesson focuses on **Redis Streams as a structure storing ID-indexed entries for replay and consumer-group processing**, contrasted with **Redis Pub/Sub which only forwards messages to currently listening subscribers**, while analyzing ACKs, pending entries, retention, recovery, and idempotency in Java applications.

An order service needs to emit `OrderCreated` so an email service can send mail and projections can update. If the app calls `PUBLISH orders OrderCreated` while the email worker is disconnected, the worker has no way to replay missed messages from **Redis Pub/Sub itself**. Switching to `XADD orders:events * ...` with consumer groups stores entries in the Stream for later reads; workers can ACK after finishing and recover pending entries after crashes.

Yet **Streams do not automatically turn Redis into a message broker with exactly-once delivery and absolute durability**. Streams can be trimmed, Redis can lose unpersisted writes during failover, entries can redeliver multiple times, and a MongoDB transaction does not commit atomically with `XADD`. Proper design must specify **acceptable loss modes, ACK ordering, sources of truth, entry retention, and duplicate-side-effect protection**.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **ephemeral message delivery** in Redis Pub/Sub from **ID-stored entries** in Redis Streams.
2. Explain `stream key`, entry IDs, field-value pairs, cursors, consumer groups, consumers, **Pending Entries List (PEL)**, and ACKs.
3. Use `XADD`, `XRANGE`, `XREVRANGE`, `XREAD`, `XGROUP CREATE`, `XREADGROUP`, `XACK`, `XPENDING`, `XAUTOCLAIM`, and `XINFO` appropriately.
4. Design Java apps with Lettuce or Spring Data Redis using **receive → process idempotently → ACK**, handling worker crashes, timeouts, poison messages, and redeliveries.
5. Set `MAXLEN`/`MINID`/`XTRIM` schedules that avoid deleting payloads before consumers need them; measure backlogs, lag, PEL, memory, and latency.
6. Distinguish Redis command atomicity, AOF/RDB durability, asynchronous replication, ACK timing, and multi-store transaction boundaries.
7. Evaluate when to pick Pub/Sub, Streams, database event logs, or dedicated brokers rather than choosing by buzzword.

## 2. Redis Pub/Sub and Redis Streams Solve Two Different Problems

### 2.1. Pub/Sub Forwards Only to Active Subscribers

Producer calls:

```redis
PUBLISH orders.notify "order-104-created"
```

Connected, subscribed listener:

```redis
SUBSCRIBE orders.notify
```

Pub/Sub is **direct forwarding**. Redis stores no log for a subscriber restarting minutes later to fetch missed messages. If nobody is subscribed when published, the message is not retained for later delivery. `PUBLISH` returns how many subscribers the server sent to, **not** proof any recipient processed it, wrote to a database, or sent an email.

Redis Pub/Sub is commonly described as **at-most-once delivery** in its channel model: if a subscriber disconnects or falls behind, Redis provides no Stream-style replay or group ACK. Applications can still accidentally publish twice; Pub/Sub's "at-most-once" does not stop producers from calling `PUBLISH` twice.

### 2.2. Streams Store Entries Readable by ID

Producer calls:

```redis
XADD orders:events * eventId evt-104 type OrderCreated orderId ord-104
```

Redis returns an ID like:

```text
1795920000000-0
```

This ID is **illustrative**; with `*`, Redis assigns an ID ordered within the Stream. Consumers can read prior entries via `XRANGE` or `XREAD` with an offset even if zero consumers were connected when added—**as long as the entry remains in the Stream and Redis preserved the data**.

A Stream entry consists of:

```text
Stream key: orders:events

Entry ID:   1795920000000-0
Fields:
  eventId   = evt-104
  type      = OrderCreated
  orderId   = ord-104
  schemaVer = 1
```

Redis entry IDs follow `milliseconds-sequence` to maintain Stream ordering. Never rely on them as proof of **when the business event occurred** or as a global clock across services. When needed, store a separate `occurredAt` field with clear semantics and clock source.

### 2.3. Quick Comparison Table

| Criterion | Redis Pub/Sub | Redis Streams |
| --- | --- | --- |
| Usage model | Forward messages to connected subscribers | Store ID-indexed entries for offset reads |
| Data when nobody listens | Not retained for replay by Pub/Sub | Can remain stored in Stream |
| Reconnecting subscriber | Receives only new messages post-subscribe | Can read from ID if entries were not trimmed/lost |
| Processing confirmation | No `XACK`/PEL | Consumer groups use `XACK` and PEL |
| Delivery to multiple independent groups | Each subscriber gets live publishes | Each consumer group tracks independent progress |
| Load sharing within a group | No Stream-style group ACK/rebalance | Consumers in a group split newly delivered entries |
| History replay | None in Pub/Sub | `XRANGE`/`XREAD`, while payload remains |
| Retention management | No Pub/Sub backlog to trim | `MAXLEN`, `MINID`, `XTRIM`, `XDEL` |
| Resource cost | Light direct fan-out, still affected by slow subscribers | Consumes RAM, group/PEL state, and configured persistence |
| Exactly-once guarantee | No | **Not automatic**; needs idempotency and proper tx boundaries |
| Post-failover recovery | In-flight messages can drop | Depends on persistence, replication, retention, consumer state |

The real conclusion is not "Streams are always better than Pub/Sub," but that **Streams pay extra storage and coordination cost for backlogs/replay/consumer groups**, whereas Pub/Sub suits notifications where misses are acceptable.

## 3. Clarify Requirements Before Choosing a Mechanism

"Send a notification when an order is created" lacks a contract. Ask:

1. **What if the recipient is offline?** Must it replay every past event?
2. **How many independent processing groups exist?** Do email and analytics both need every event, or do multiple email workers share the work?
3. **Is duplicate processing acceptable?** Double-sending an email differs sharply from double-crediting reward points.
4. **Latency bounds?** Can backlogs lag 10 seconds or must they stay under 1 minute?
5. **Retention duration?** How long must entries stay to recover from stopped workers?
6. **Redis data-loss tolerance?** Caches rebuild; payment data needs more durable sources of truth.
7. **Long-term history?** Redis Streams do not automatically replace event stores with long retention, complex queries, and compliance demands.
8. **Where does Java get events?** Can an app update a MongoDB order and emit to a Redis Stream atomically? **No**, not without a coordination pattern.

Decision examples:

| Use Case | Potentially Suitable Choice | Conditions |
| --- | --- | --- |
| Notify frontend "someone is online" | Pub/Sub | Tolerates misses while disconnected; UI can reload state |
| Lightweight event-driven cache refresh | Pub/Sub or Stream | If misses leave stale caches too long, pair with TTL/reconciliation or replay |
| Workers emailing for created orders | Stream + consumer group | Needs dedupe, retries, DLQ/quarantine, retention |
| Recording mandatory recoverable financial transactions | Transactional source of truth + outbox; Stream as transport | Never treat Redis Stream as sole transaction proof |
| Event analytics spanning months/years | Dedicated event store/broker; Stream as intermediate tier | Weigh capacity, queries, long replay, auditability |

## 4. Redis Stream Structure: Keys, Entry IDs, and Ordering

A Stream is one Redis key holding multiple entries, each with a **Stream-unique ID** and field-value pairs. One Stream can contain multiple entries sharing the same business `eventId` if a producer publishes twice.

```mermaid
flowchart LR
    P["Java Producer"] -->|XADD| S["Stream orders:events"]
    S --> E1["ID 1000-0"]
    S --> E2["ID 1001-0"]
    S --> E3["ID 1001-1"]
    S --> G1["Group email"]
    S --> G2["Group analytics"]
    G1 --> C1["Worker email-1"]
    G1 --> C2["Worker email-2"]
    G2 --> C3["Worker analytics-1"]
```

### 4.1. First Commands

```redis
XADD orders:events * eventId evt-104 type OrderCreated orderId ord-104
XADD orders:events * eventId evt-105 type OrderPaid orderId ord-104

XLEN orders:events
XRANGE orders:events - +
XREVRANGE orders:events + - COUNT 2
```

- `XADD` appends an entry, usually using `*` for server-generated IDs.
- `XLEN` returns entries currently in the Stream, **not** processed counts or per-group backlogs.
- `XRANGE key - +` reads entries in ascending ID order; use `COUNT` to bound results.
- `XREVRANGE` reads backward, handy for inspecting recent events.
- Avoid unbounded `XRANGE ... - +` on large Streams in HTTP requests; use `COUNT`/cursors.

### 4.2. Never Equate Stream IDs with Business Identity

```text
Redis stream ID:    1795920000000-0
Business eventId:   evt-104
Order ID:           ord-104
Operation ID:       req-54
OccurredAt:         2026-11-29T10:00:00Z
```

Four distinct values:

- **Stream ID:** position inside the Stream, used as offset/read cursor.
- **eventId:** stable business event identifier, used for deduplication.
- **operationId:** business request identifier tying retries, transactions, and outboxes together.
- **occurredAt:** when the source event happened, never inferred from Stream IDs.

Redis auto-generated IDs increase monotonically within the Stream, yet cannot guarantee global business ordering across distributed producers. An earlier payment event can enter the Stream after another notification due to network/retries. If per-aggregate ordering matters, include `aggregateId` and `aggregateVersion` and handle out-of-order arrivals.

### 4.3. Can IDs Be Supplied Manually?

Redis permits explicit valid Stream IDs per its rules, though each new ID must exceed the largest existing ID (barring specialized options/versions). **Never** stuff arbitrary UUIDs or `eventId`s into the ID argument instead of `*` hoping Redis auto-deduplicates. Business-event deduplication must be built separately.

## 5. Reading Streams Directly with `XREAD`

`XREAD` reads entries from one or more Streams starting past a given ID, **creating no PEL and using no `XACK`**. Clients track their own processed positions.

### 5.1. Reading History from the Beginning

```redis
XREAD COUNT 10 STREAMS orders:events 0-0
```

Returns entries with IDs **greater than** the supplied ID. Passing `0-0` reads existing entries from the start of the Stream. To fetch the next page, store the **last processed entry ID** and pass it to the next `XREAD`.

### 5.2. Waiting Only for New Events

```redis
XREAD BLOCK 2000 COUNT 10 STREAMS orders:events $
```

- `BLOCK 2000` waits up to around 2,000 ms if no matching entry exists yet.
- `COUNT 10` caps returned entries per call.
- `$` in `XREAD` captures the **current tail** and waits for new entries, **skipping history**.

**Logical data-loss trap:** passing `$` on every polling loop skips entries arriving between polls. Use `$` only when **deliberately starting from now**; afterward track the **last seen ID**, or use consumer groups for recoverable workloads.

### 5.3. `XREAD` Does Not Create Consumer Groups

Two independent consumers calling `XREAD` from the same offset will both see the same entries. Redis tracks no "worker A finished event 104" state here. Apps must checkpoint offsets themselves, risk losing position on restart, and handle duplicates if checkpointing sits outside the business-effect transaction.

When multiple workers must share a work queue with ACKs and pending recovery, use **consumer groups**, not merely `BLOCK` on `XREAD`.

## 6. Consumer Groups: Independent Progress and Load Sharing

One Stream can have multiple consumer groups. Example:

- `email-workers` sends order confirmation emails.
- `analytics-workers` aggregates metrics.
- Each group has its own progress cursor and PEL.
- Within **each group**, consumers split newly delivered entries; **do not** expect every consumer in the same group to see every entry.

### 6.1. Creating Groups from History Start

```redis
XGROUP CREATE orders:events email-workers 0-0 MKSTREAM
XGROUP CREATE orders:events analytics-workers 0-0 MKSTREAM
```

`0-0` starts the group from the earliest retained entries. `MKSTREAM` creates an empty Stream key if missing. If the group already exists, `CREATE` throws `BUSYGROUP`; initialization code should handle `BUSYGROUP` cleanly and verify configuration rather than destroying and recreating groups on every deploy.

Creating a group with:

```redis
XGROUP CREATE orders:events new-only-workers $ MKSTREAM
```

sets `$` to the Stream tail at creation time: the group **skips existing history** and receives only future entries. This is a major business decision; never pass `$` unthinkingly for workers needing backfill/replay.

### 6.2. Workers Receiving New Entries

```redis
XREADGROUP GROUP email-workers email-1 COUNT 10 BLOCK 2000 STREAMS orders:events >
```

Meaning:

- `email-workers`: group name.
- `email-1`: consumer identity inside the group.
- `>`: requests entries **never yet delivered to this group as new**, not automatically fetching pending entries.
- Delivered entries are tracked as **pending** until acknowledged.
- Entries can redeliver after worker crashes or claims, so handlers must never assume "each event runs once."

Consumer names should stay stable across worker lifecycles and uniquely identify instances, such as `email-01`/`email-02` or observable instance IDs. Generating fresh random names on every restart leaves orphaned pending entries on dead names, requiring claim/recovery workflows.

### 6.3. ACK After Successful Processing

```redis
XACK orders:events email-workers 1795920000000-0
```

`XACK` **removes the entry from the group's PEL**, without deleting the payload from the Stream. If `analytics` has not processed it yet, the entry remains readable for that group.

**Standard design order:**

```text
XREADGROUP receives entry
    -> validate schema/eventId
    -> apply business effect idempotently
    -> commit business effect in target DB
    -> XACK
```

Calling `XACK` **before** committing the business effect means a crash drops retryability inside the group even though the effect failed. Committing the effect and crashing **before `XACK`** leaves the entry pending for redelivery, requiring dedupe/idempotency.

### 6.4. Sequence Diagram: Crash Between Commit and ACK

```mermaid
sequenceDiagram
    participant S as Redis Stream
    participant W as Email worker
    participant D as Database dedupe + effect
    W->>S: XREADGROUP ... >
    S-->>W: Event evt-104 (pending)
    W->>D: Record evt-104 and effect
    D-->>W: Commit succeeded
    Note over W: Worker crashes before XACK
    participant R as Recovery worker
    R->>S: XAUTOCLAIM idle pending
    S-->>R: Event evt-104
    R->>D: Check evt-104
    D-->>R: Already processed; skip effect
    R->>S: XACK evt-104
```

This diagram assumes the business effect and dedupe record commit together at the sink. If the "effect" is **sending an external email**, email delivery and dedupe DB commit cannot always share one atomic boundary; you need a stateful workflow/provider idempotency and may only promise **best-effort / at-least-once attempts** rather than strictly one email.

## 7. Pending Entries List (PEL): What Happens When a Worker Dies?

Redis tracks metadata for entries delivered to a group but not yet ACKed in the **Pending Entries List (PEL)**.

```redis
XPENDING orders:events email-workers
XPENDING orders:events email-workers - + 10
XINFO GROUPS orders:events
XINFO CONSUMERS orders:events email-workers
```

Summary `XPENDING` shows total pending count, min/max IDs, and per-consumer breakdown. Detailed `XPENDING` shows owner, idle time, and delivery count per pending entry (per version capabilities). `XINFO` reports group and consumer state for monitoring backlogs/lag.

### 7.1. Why Does the PEL Persist Across Restarts?

Consumer `email-1` receives an event, starts emailing, and dies before `XACK`. Redis **does not** detect process death and clear pending entries; the PEL retains IDs/owners until ACKed, claimed, or modified by explicit commands. New workers reading only `>` never pick up old pending items. A **recovery branch** is mandatory.

### 7.2. Re-Reading a Consumer's Own Pending Entries

A consumer reusing the same name can read its own pending entries using a historical offset instead of `>`:

```redis
XREADGROUP GROUP email-workers email-1 COUNT 10 STREAMS orders:events 0-0
```

Passing an ID other than `>` to `XREADGROUP` enters **pending-read mode for that consumer**, unlike reading new entries; loop with the returned cursor until pending empties, then switch back to `>`. Never pass `BLOCK` expecting pending mode to wait for brand-new entries.

Beware if **two live instances share the same consumer ID**: both can contend over processing. Design lease/ownership rules or give each instance a distinct ID combined with claiming.

### 7.3. Claiming Another Consumer's Pending Entries via `XAUTOCLAIM`

A recovery worker can claim pending entries idle beyond a threshold:

```redis
XAUTOCLAIM orders:events email-workers email-recovery 60000 0-0 COUNT 20
```

Command breakdown:

- `email-recovery`: consumer receiving ownership of claimed pending entries.
- `60000`: minimum idle time in **milliseconds**.
- `0-0`: PEL scan start position.
- `COUNT 20`: maximum entries claimed per call per command rules.

The response returns the **next cursor** and claimed entries; newer Redis versions also report deleted/trimmed pending IDs whose payloads are gone. Workers must loop using the returned cursor until a full pass completes; **never** assume one call scanned the whole PEL.

`XAUTOCLAIM` exists in supporting Redis versions (starting in 6.2); check server/client versions in production. `XCLAIM` claims explicitly known IDs, while `XAUTOCLAIM` scans idle pending entries without listing IDs manually first.

### 7.4. Idle Time Does Not Prove a Worker Died

A message taking 2 minutes to process while `min-idle-time = 30 seconds` can get claimed by another worker **while the first worker is still running**. Both workers can trigger duplicate side effects. Base idle thresholds on real processing durations, timeouts, and heartbeats/progress tracking if needed. Sink-level dedupe remains mandatory.

## 8. Handling Malformed Messages, Retries, and Dead Letters

Not every error warrants infinite retries:

| Error Type | Example | Suggested Handling |
| --- | --- | --- |
| Transient sink outage | Database temporarily unavailable | Keep pending; bounded backoff, claim appropriately |
| Invalid schema/payload | Missing `orderId`, unsupported version | Record to controlled quarantine/DLQ then `XACK` per policy |
| Terminal business state | Order cancelled, email no longer allowed | Record terminal/idempotent outcome and `XACK` |
| Post-effect timeout | Email gateway took request, ACK lost | Check operation ID/provider idempotency, never blindly resend |
| Worker crash | Died between processing and `XACK` | Recovery reads pending and deduplicates |
| Hot poison event | Always fails on identical payload | Cap delivery attempts, alert, DLQ to avoid blocking |
| Stream entry trimmed | Pending ID exists yet payload gone | Cannot replay from Stream; needs canonical source/backup |

### 8.1. Dead-Letter Queues Do Not Exist Automatically in Streams

Redis Streams do not automatically decide "after 5 failures, move to DLQ." Applications must implement it:

```text
Source stream: orders:events
Group: email-workers
Failure policy:
  transient -> retry / pending / claim
  permanent -> XADD orders:events:dlq (eventId, reason, sourceId)
               -> XACK source entry
  monitoring -> alert on aged pending items, DLQ growth
```

If code runs `XADD DLQ` and crashes before `XACK source`, the DLQ can receive **two entries** on retry. If it `XACK`s source before the DLQ write persists, error records can be lost. Use stable `eventId`s, idempotent DLQ consumers, and consider **a Lua script or Redis transaction within the same hash slot** when interleaving between those two Redis ops must be prevented. Even then, Redis persistence/failover limits remain and mid-script runtime errors after writes do not auto-roll back.

### 8.2. Delivery Count Does Not Equal Side-Effect Attempts

PEL delivery count helps inspect how many times Redis delivered/re-read an entry per its rules, yet **does not always equal email/payment attempts executed**. A worker may receive an entry and crash before touching the sink, or finish the sink and lose the Redis `XACK`. Track business attempts/outcomes separately at the business tier.

## 9. Retention, Trimming, and Payload Loss Risks

Streams are **in-memory Redis structures**. Unbounded Streams grow with ingress and retention, driving up RAM, persistence cost, replication load, and restart duration.

### 9.1. Capping by Entry Count

```redis
XADD orders:events MAXLEN ~ 100000 * eventId evt-106 type OrderPaid orderId ord-104

XTRIM orders:events MAXLEN ~ 100000
```

- `MAXLEN` targets an entry count cap.
- `~` selects **approximate** trimming, typically faster while letting counts exceed the cap slightly per internal radix-tree blocks.
- Omitting `~` enforces stricter trimming at higher CPU cost.
- `100,000` here is **not** universally suitable; size it from event rate and maximum tolerable consumer downtime.

### 9.2. Capping by ID / Time

Redis versions supporting `MINID` allow trimming entries below a threshold ID:

```redis
XTRIM orders:events MINID ~ 1795900000000-0
```

This retains by Stream ID, **not guaranteeing exact N days of business event time**. Stream IDs reflect server insertion time rather than source `occurredAt`. Before trimming, account for the slowest consumer group, replay needs, pending entries, and backup policies.

### 9.3. `XDEL` and `XACK` Are Different

```redis
XACK orders:events email-workers 1795920000000-0
XDEL orders:events 1795920000000-0
```

- `XACK` confirms processing for **one group**, clearing the ID from that group's PEL; it **does not delete the entry** from the Stream.
- `XDEL` deletes the entry/payload from the Stream; it does not mean all groups finished.
- `XTRIM` can drop entries even while a group lags or entries sit pending, depending on version/options chosen. Never assume the PEL is an "immortal payload lock."
- Once a payload is deleted, the PEL can still point to the ID; recovery cannot recreate missing payload automatically. Newer Redis versions add safer trimming/ACK options—verify semantics for your exact version.

**Major trap:** `XACK` does not reclaim Stream memory like `XDEL`/`XTRIM`. Conversely, `XDEL` does not replace `XACK` in consumer-group contracts.

### 9.4. Sizing Retention from Ingress Rate and Lag

Suppose:

```text
Ingress:               500 events/second
Max consumer outage:   2 hours
Events during outage:  500 x 7200 = 3,600,000 entries
Current retention:     MAXLEN ~ 100,000
```

At steady load, a 100,000 cap holds only around **200 seconds** of entries before trimming, ignoring bursts and approximation slack. A 2-hour consumer outage risks massive payload loss. Increase retention or keep canonical history elsewhere, plan replay/backfill, and alert **before** lag approaches the trim cap.

Memory consumption is not merely summed field-value bytes: Stream node overhead, group/PEL metadata, allocator overhead, AOF/persistence, and replicas all add up. Measure with `MEMORY USAGE`, live metrics, and ingestion benchmarks rather than multiplying entries by payload bytes.

## 10. How Durable Are Redis Streams Compared to Pub/Sub?

**Streams persist entries in the Redis keyspace**, retaining data for replay across consumer disconnects. Yet survival across restarts/failovers depends on configuration:

| Mechanism | Effect on Streams | What Must Not Be Inferred |
| --- | --- | --- |
| RAM-only Redis | Holds backlog while instance stays up | Survives host loss |
| RDB snapshots | Recovers state as of snapshots | Post-snapshot entries survive crashes |
| AOF `appendfsync everysec` | Logs entries with periodic sync policy | Never loses ACKed entries across power outages |
| AOF `appendfsync always` | Higher local durability, higher cost | Survives full disk and all-replica loss |
| Primary/replica replication | Copies exist on replicas once received | Replicas received every write at primary ACK |
| `WAIT` / suitable replica wait | Can raise confidence writes reached replicas under conditions | Quorum consensus or all-replica fsync |
| Off-host backups | Recovers historical state as of backup | Skips restore drills or removes RPO gaps |
| `MAXLEN`/`XTRIM` | Bounds memory and old entries | Un-ACKed entries stay forever |

This matters deeply if the app treats a Stream as the sole queue for high-value workflows. **A publisher may receive an entry ID back from `XADD`, yet if the primary fails right after before replicas receive it, the event can still vanish** per failure model and config.

### 10.1. No Atomic Transaction Between MongoDB and Redis

Java app creates an order in MongoDB, then calls `XADD`:

```text
MongoDB: insert order -> commit
Java:    crashes before XADD
Redis:   no event exists at all
```

Reversing the order:

```text
Redis:   XADD event -> succeeds
MongoDB: insert order -> fails
Worker:  receives event for non-existent order
```

Neither bug is **fixed merely by switching Pub/Sub to Streams**. When MongoDB is the source of truth, a common pattern is:

1. Write the order and an **outbox record** inside the same MongoDB transaction when multi-document atomicity is needed.
2. A relay worker reads the outbox and calls `XADD` with a stable `eventId`.
3. If `XADD` times out, the worker retries; the Stream may receive **two entries** with the same `eventId`.
4. Consumers store dedupe records by `eventId` alongside business effects at the sink where possible.
5. Mark outbox entries sent only per policy, allowing retries on uncertain outcomes.

This is **at-least-once transport + idempotent processing**, not end-to-end exactly-once across MongoDB–Redis–consumers.

### 10.2. Timeout After `XADD` Risks Duplicate Entries

```text
Producer -> XADD orders:events * eventId evt-104 ...
Redis    -> appends entry 1795920000000-0
Network  -> reply lost
Producer -> times out, never learns ID
Producer -> retries XADD * with same eventId evt-104
Redis    -> may append another entry ID 1795920000100-0
```

`XADD *` does not automatically detect duplicate `eventId`s; every call creates a new Stream entry. Maintain producer-side semantic dedupe/operation ledgers where feasible, plus consumer dedupe. A separate `SETNX` marker next to `XADD` leaves a crash window between commands; Lua over two keys in Redis Cluster requires sharing a hash slot, and failover durability limits remain.

## 11. Java with Lettuce: Producer and Consumer Group

Examples use **Lettuce sync API** in Java. Types/overloads can vary slightly by Lettuce version; adapt to your dependency version. Never hard-code Redis passwords; configure connections, TLS, timeouts, and pools per environment.

### 11.1. Producer: Appending Entries with a Stable `eventId`

```java
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import java.time.Instant;
import java.util.Map;

// connection: managed StatefulRedisConnection<String, String>
// connected to the target Redis.
RedisCommands<String, String> redis = connection.sync();

String stream = "orders:events";
String eventId = "evt-104";

String streamId = redis.xadd(stream, Map.of(
    "eventId", eventId,
    "type", "OrderCreated",
    "orderId", "ord-104",
    "schemaVer", "1",
    "occurredAt", Instant.now().toString()
));

System.out.println("Redis stream ID = " + streamId);
```

`eventId` is the business identifier, independent of the Redis-assigned Stream ID. Calling `xadd` alone does not mean the email worker processed the event or that it survives all failovers. If `xadd` times out, never generate a new `eventId`; reuse the exact same ID on retries so consumers can deduplicate.

### 11.2. Creating the Group via `redis-cli` Before Deploying Workers

```redis
XGROUP CREATE orders:events email-workers 0-0 MKSTREAM
```

In production, this belongs in deployment/migration scripts. Workers must not run `XGROUP DESTROY` and recreate on startup, which wipes progress and pending state. If the group already exists, handle `BUSYGROUP` explicitly per plan rather than ignoring all errors.

### 11.3. Worker: Read, Commit Business Effect, ACK

```java
import io.lettuce.core.Consumer;
import io.lettuce.core.StreamMessage;
import io.lettuce.core.StreamOffset;
import io.lettuce.core.XReadArgs;
import io.lettuce.core.api.sync.RedisCommands;
import java.time.Duration;
import java.util.List;
import java.util.Map;

String stream = "orders:events";
String group = "email-workers";
String consumerName = "email-01";

// Use a dedicated connection for blocking reads; never share
// casually with latency-sensitive commands.
RedisCommands<String, String> redis = connection.sync();

List<StreamMessage<String, String>> batch = redis.xreadgroup(
    Consumer.from(group, consumerName),
    XReadArgs.Builder.count(10).block(Duration.ofSeconds(2)),
    StreamOffset.lastConsumed(stream)
);

if (batch != null) {
    for (StreamMessage<String, String> entry : batch) {
        Map<String, String> fields = entry.getBody();
        String eventId = fields.get("eventId");

        try {
            // App helper: validate schema, tenant, and IDs.
            validateEvent(fields);

            // Must be idempotent by eventId; commit before XACK.
            // If sink is outside Redis, dedupe + effect
            // should share the sink's transaction boundary.
            processingService.applyIdempotently(eventId, fields);

            Long acked = redis.xack(
                stream, group, entry.getId()
            );
            if (acked == null || acked != 1L) {
                recordUnexpectedAck(entry.getId(), acked);
            }
        } catch (Exception error) {
            // Never ACK if effect success is uncertain.
            // Log/record sanitized metrics;
            // recovery will re-read pending appropriately.
            recordProcessingFailure(entry.getId(), error);
        }
    }
}
```

`connection`, `processingService`, `validateEvent`, `recordUnexpectedAck`, and `recordProcessingFailure` are application/observability helpers, not built-in APIs. This shows **one poll iteration**; real workers need lifecycle loops, graceful shutdown, backoff, concurrency caps, and poison-message isolation.

**`XACK` timeout trap:** if the effect committed and `xack` timed out, never re-execute the business effect "just to be sure." When the entry redelivers, `applyIdempotently` sees `eventId` was already handled and the worker retries `XACK`; never assume a timeout means `XACK` did not run.

### 11.4. Idempotent Sink Pattern

Conceptual pseudocode for a MongoDB sink:

```java
void applyIdempotently(String eventId, Map<String, String> event) {
    // Pseudocode: MongoDB transaction or single-document/aggregate
    // atomic design.
    repository.inTransaction(() -> {
        if (repository.processedEvents().exists(eventId)) {
            return; // Event already applied -> no-op.
        }
        repository.applyBusinessEffect(event);
        repository.processedEvents().insertUnique(eventId);
    });
}
```

This is **pseudocode**, not a built-in Spring Data method. **Separately checking `exists` then inserting a marker is unsafe** under concurrent workers; enforce unique constraints, proper transactions/CAS, and duplicate-key handling. If the sink is an external email/payment API, rely on provider idempotency keys or lookup/reconciliation, since external APIs cannot join a MongoDB transaction.

### 11.5. Spring Data Redis Equivalents

When using Spring Data Redis instead of raw Lettuce, equivalents include `RedisTemplate.opsForStream()`, `StreamRecords`, `ReadOffset`, `Consumer`, `StreamReadOptions`, `acknowledge`, and `StreamMessageListenerContainer`. Configure serializers and containers carefully. Never assume `StreamMessageListenerContainer` provides exactly-once effects, dedupe, or cross-MongoDB–Redis transactions; those remain application design responsibilities.

## 12. Reclaiming Pending Entries and Consumer Rebalancing: Operational Flow

A production worker system needs **two paths**:

- **Normal path:** read new entries via `XREADGROUP ... >`.
- **Recovery path:** periodically inspect `XPENDING`, read prior consumer pending items, or call `XAUTOCLAIM` when entries stay idle too long.

```mermaid
flowchart TD
    A["Worker starts"] --> B["Check group + connection"]
    B --> C{"Pending entries to reclaim?"}
    C -->|Yes| D["XAUTOCLAIM with min-idle-time"]
    D --> E["Validate + process idempotently"]
    C -->|No| F["XREADGROUP ... >"]
    F --> E
    E --> G{"Business effect committed?"}
    G -->|Yes| H["XACK"]
    G -->|No / uncertain| I["Keep pending, retry/backoff/quarantine"]
    H --> C
    I --> C
```

### 12.1. Controls Needed During Reclaim

- Choose `min-idle-time` high enough to avoid two live workers executing the same event simultaneously.
- Cap batch `COUNT` and in-flight processing to avoid overloading the recovery worker itself.
- Track delivery attempts, separating transient failures from poison messages.
- Never "claim all pending" assuming every payload remains intact; `XTRIM`/`XDEL` can drop payloads.
- If a single consumer handles both old pending and new entries, balance recovery vs. new reads to prevent starvation under heavy incoming traffic.
- For workloads requiring **strict per-aggregate ordering**, concurrent consumers in one group can finish out of order; partition by key or serialize at the sink.

### 12.2. Delivery Order, Processing Order, and ACK Order

Monotonically increasing Stream IDs do not mean **side effects finish in ascending order**. Worker A may read `1000-0` and stall; worker B reads `1001-0` and finishes first. If business invariants require `OrderCreated` before `OrderPaid`, consumers must check `aggregateVersion`/state, defer out-of-order events, or route/serialize by aggregate. Never let an early-arriving event overwrite newer state backward.

## 13. Monitoring: Backlog, PEL, Lag, Memory, and Failures

Operational commands:

```redis
XLEN orders:events
XINFO STREAM orders:events
XINFO GROUPS orders:events
XINFO CONSUMERS orders:events email-workers
XPENDING orders:events email-workers
MEMORY USAGE orders:events
INFO memory
INFO persistence
```

### 13.1. Never Use `XLEN` to Measure How Much a Group Has Processed

`XLEN` counts entries currently stored in the Stream. A Stream may hold 100,000 entries even after `email-workers` ACKed every one of them; `XLEN` stays high until trimmed. Conversely, a Stream trimmed down to 100 entries can leave `email-workers` holding thousands of orphaned pending IDs without payloads. Read **`XINFO GROUPS`**, **`XPENDING`**, retention settings, and consumer metrics together.

`lag` and `entries-read` in `XINFO GROUPS` (on supporting versions) reflect Redis group tracking state; they can read undefined or shift when history is deleted, group IDs change, or trimming runs. Never present them as "exact unprocessed business event counts" without verifying version semantics.

### 13.2. Useful Java-Layer Metrics

| Metric | Meaning | Caveat |
| --- | --- | --- |
| `producer_xadd_latency_p95/p99` | Client time to append entry | Does not prove worker processed it |
| `consumer_end_to_end_lag` | Time from event occurrence/ingest to effect | Requires synced clocks to avoid skew |
| `pending_count` / `pending_oldest_idle` | Un-ACKed backlog | Does not prove every pending ID still has payload |
| `group_lag` | Group progress gap per Redis | Semantics can vary under trim/delete |
| `processing_attempts` | Worker processing tries | Not identical to PEL delivery count |
| `dedupe_hits` | Events skipped as already applied | Spikes suggest crashes, reclaims, or replays |
| `poison_events` / `dlq_size` | Unprocessable events per policy | Needs alerts and manual triage process |
| `trimmed_unprocessed_risk` | Entries at risk of trimming before processing | Calculated from retention and group speed |
| `redis_memory_used` / `evictions` | RAM pressure and eviction policy | Evaluate eviction strictly if Stream holds vital data |
| `persistence_failures` / `replication_lag` | Recoverability / failover readiness | Cannot ignore when promising zero lost events |

Never put raw `eventId`, `userId`, PII-bearing Redis keys, or payloads into high-cardinality metric labels. Logs can allow lookup by operation ID under strict access controls with PII/credentials masked.

## 14. Redis Cluster, Keys, and Atomicity

### 14.1. Streams in Redis Cluster

One Stream is one Redis key residing in **one hash slot**. Commands on that Stream key route to the node owning that slot; Redis Cluster does not automatically shard **a single Stream key** across the cluster for infinite throughput.

To distribute load, shard across multiple Stream keys:

```text
orders:events:0
orders:events:1
orders:events:2
...
orders:events:15
```

Partition deterministically by `orderId`/`tenantId` to keep one aggregate in one stream when ordering matters. Yet 16 Stream keys multiply consumer groups, worker coordination, and monitoring—with no global ordering across all 16 keys.

### 14.2. Multi-Key Transactions and Hash Tags

If Lua scripts or Redis transactions touch multiple keys, Cluster multi-key rules require **the same hash slot**:

```text
orders:{tenant-a}:events
orders:{tenant-a}:dlq
orders:{tenant-a}:dedupe
```

Curly-brace hash tags place related keys in one slot. However, routing every event of a huge tenant into one slot can create a hotspot; never use hash tags just to bypass cross-slot errors without analyzing load balance.

**Atomicity of a Redis script does not equal atomicity across MongoDB + Redis + Cassandra + Neo4j.** Nor does it auto-roll back prior writes if a trailing script command errors at runtime. Choose transaction boundaries per business invariant.

## 15. Security, Schemas, and Event Lifecycles

Entries carry more than raw values; they carry **a data contract**:

```json
{
  "eventId": "evt-104",
  "type": "OrderPaid",
  "schemaVersion": 2,
  "tenantId": "tenant-a",
  "aggregateId": "ord-104",
  "aggregateVersion": 7,
  "occurredAt": "2026-11-29T10:00:00Z",
  "correlationId": "req-54"
}
```

Rules:

1. **Version schemas:** consumers inspect `schemaVersion` and cleanly handle optional/missing fields and string/number/time parsing.
2. **Never blindly trust message contents as authorized:** if untrusted producers can enqueue, validate tenant, permissions, signatures/sources, and value bounds before executing effects.
3. **Keep PII/secrets out of Streams:** Streams persist across retention windows, get read by multiple groups, and appear in RDB/AOF/backups and logs.
4. **Avoid oversized messages:** huge `XADD` payloads inflate memory, network, replication, and recovery costs; store big payloads in canonical DBs and pass IDs/references.
5. **Enforce ACLs:** producers get append-only access on allowed keys; consumers get group read/ACK permissions within scope; restrict admin commands like `XTRIM`/`XGROUP DESTROY`.
6. **Size retention for the slowest group:** never prune history earlier than agreed backfill or outage recovery windows.
7. **Handle personal data erasure:** deleting a MongoDB record while ignoring Streams, AOF, replicas, backups, and DLQs violates erasure; enforce system-wide retention/erasure policies.
8. **Maintain clear sources of truth:** never make Stream payloads the sole source of balances/orders if Redis retention and durability cannot support it.

## 16. Testing Real Behavior Against Redis

Mocking `RedisCommands` cannot prove delivery guarantees. Test against an authorized Redis test instance/cluster with controlled fault injection.

| Scenario | Test Setup | Expectation |
| --- | --- | --- |
| Pub/Sub with offline subscriber | `PUBLISH` before `SUBSCRIBE` | Subscriber misses prior events |
| Stream with offline consumer | `XADD` before worker starts | Can read historical entries while retained |
| Create group at `0-0` | Stream already holds 10 entries | Group receives retained history |
| Create group at `$` | Stream holds 10 entries before create | Group skips those 10 old entries as new |
| Two consumers in one group | Publish 100 entries | New entries split across consumers, not broadcast to both |
| Two independent groups | `email-workers` and `analytics-workers` | Independent progress and PELs |
| Crash before business commit | Worker receives then dies | Message stays pending for recovery; effect uncommitted |
| Crash after commit, before ACK | Kill worker right before `XACK` | Redelivery + dedupe skips second effect |
| `XACK` before business commit | Anti-pattern test | Processing can be lost; never use this pattern |
| Slow reclaim | Worker A runs longer than `min-idle-time` | Concurrent execution possible; idempotency protects |
| Malformed message | Missing `eventId`/schema | Quarantined/DLQ'd, not retried forever |
| `XADD` timeout post-commit | Block reply in proxy | Two entries can share `eventId`; consumer deduplicates |
| `XACK` timeout | ACK ran on server yet client timed out | No duplicate effect on eventual redelivery |
| Trim while group lags | Build backlog, `XTRIM` before consumed | Detects lost payload; PEL cannot rescue it |
| Pending ID with missing payload | `XDEL`/`XTRIM` pending entry then recover | Handler detects missing payload and backfills |
| Redis primary failover | Write then induce primary loss in staging | Measure entry/PEL/ACK loss per AOF, replica lag, setup |
| TTL/eviction | Configure policy per keyspace | Required Stream does not drop unexpectedly |
| Multi-key in Cluster | Attempt cross-slot multi-key op | Catches `CROSSSLOT`, adjusts topology |
| Throughput and latency | Raise ingress, slow sinks, many groups | PEL/memory/lag stay within SLO budgets |

### 16.1. Typical Fault-Injection Scenario

```text
Given:
  stream = orders:events
  group = email-workers
  eventId = evt-104
  source DB has exactly one OrderCreated evt-104

When:
  Worker A XREADGROUP receives entry E1
  Worker A commits business effect
  Proxy drops XACK reply or kills worker before XACK
  Worker B reclaims E1 after min-idle-time
  Worker B calls applyIdempotently(evt-104)

Then:
  businessEffectCount(evt-104) == 1
  dedupeRecord(evt-104) exists
  E1 is eventually ACKed or clearly flagged
  no silent infinite pending entries remain
  business identity never relies solely on entryId
```

If the effect sends emails via a provider lacking idempotency/reconciliation, never claim "strictly one email" is guaranteed. Tests must match real failure contracts.

## 17. Hands-On Exercise: `OrderCreated` and `OrderPaid` System

**Context:** A Java system persists orders in MongoDB, updates Redis cache, and stores analytics and relationship graphs in Cassandra/Neo4j. Two worker fleets must handle every order event:

- `email-workers` with three instances sharing email delivery.
- `analytics-workers` with two instances sharing metric updates.
- MongoDB is the source of truth for order status and outbox.
- Redis Stream is the transport layer with targeted retention; the app must survive individual worker crashes.

### Exercise A — Choosing Pub/Sub vs. Stream

For "user-online badge notifications," "order confirmation emails," "rebuildable cache invalidation," and "creating a financial ledger," choose Pub/Sub, Stream, or another source of truth/outbox. Explain **how offline subscribers alter the decision** and when Streams remain insufficient.

### Exercise B — Configuring Streams and Groups

Write commands to:

1. `XADD` two events with `eventId` and `schemaVersion`.
2. `XRANGE` to read history and `XREVRANGE` for the three latest events.
3. `XGROUP CREATE` two groups from `0-0`, then explain what changes if `$` is used.
4. `XREADGROUP ... >` for two consumers in `email-workers`; observe entry distribution.
5. `XPENDING` before/after `XACK`, distinguishing `XACK` from `XDEL`.
6. `XAUTOCLAIM` when a consumer dies, handling the returned cursor.

### Exercise C — Java Lettuce and Idempotency

Extend the producer/worker examples:

- Producer keeps `eventId` stable if `XADD` times out.
- Consumer validates payload schema, tenant, and IDs.
- Sink uses unique markers/CAS/transactions so effects never run twice.
- Worker ACKs **after** confirming business effect commit.
- Add recovery job, retry budget, poison-message handling, and DLQ.
- Explain why multi-key Lua/`MULTI` cannot commit MongoDB orders and Redis Streams together.

### Exercise D — Capacity and History Retention

Assuming 800 events/sec ingress and up to 90 minutes of worker outage, calculate **the minimum entries generated in that window** and explain why `MAXLEN ~ 100000` is insufficient. Add burst factors, lagging groups, PEL overhead, RAM limits, failover/backup policies, and pre-trim alerts.

### Exercise E — Testing Lost ACKs and Failover

Design tests for: worker crashes post-commit before `XACK`; producer `XADD` succeeds with lost reply; lagging group hit by trim; Redis failover right after producer ACK. For each test, state **valid data states**, what cannot be strictly guaranteed, and how to reconcile from canonical MongoDB.

**Grading criteria:** solutions must go beyond calling `XADD`/`XREADGROUP` to specify **replay semantics, group progress, retention, pending recovery, idempotency, durability/failover, and business-effect invariants**.

## 18. Production Readiness Checklist for Redis Streams

- [ ] Distinguished direct forwarding in Pub/Sub from ID-stored entries in Streams.
- [ ] Clarified offline replay needs, independent group counts, and per-consumer work sharing.
- [ ] Included `eventId`, `schemaVersion`, `aggregateId`, and metadata in Stream fields; never treated Stream ID as business event ID.
- [ ] Created consumer groups deliberately with `0-0` or `$`; avoided resetting groups casually on deploy.
- [ ] Workers use `XREADGROUP ... >` for new entries plus a dedicated pending/reclaim recovery branch.
- [ ] Business effects commit or verify before `XACK`; redeliveries cause no duplicate side effects.
- [ ] Implemented sink idempotency, handling post-`XADD`/`XACK` timeouts, conflicts, and unknown outcomes.
- [ ] Added `XPENDING`/`XINFO` monitoring and `XAUTOCLAIM` with sensible thresholds; avoided mistaking idle time for dead workers.
- [ ] Built DLQ/quarantine, bounded retries, schema validation, and poison-message alerts.
- [ ] Distinguished `XACK` from `XDEL`/`XTRIM`; prevented trimming unprocessed payloads inside retention targets.
- [ ] Sized retention for ingress, bursts, outage windows, slow groups, and backfills.
- [ ] Verified Redis persistence/AOF/RDB, replica placement, failover, backups/RPO; avoided equating ACK with zero loss.
- [ ] Followed hash-slot rules for Cluster multi-key ops; mitigated hot keys/slots when sharding Streams.
- [ ] Avoided assuming MongoDB/Cassandra/Neo4j transactions commit atomically with Redis `XADD`.
- [ ] Used outboxes/canonical sources and stable `eventId`s for high-value or recoverable events.
- [ ] Monitored publish/processing latency, group lag, PEL, dedupe hits, DLQ, memory, persistence, and replica lag.
- [ ] Kept sensitive data out of unguarded payloads/logs/metrics; enforced ACLs and retention.
- [ ] Tested worker crashes, lost ACKs, publisher timeouts, premature reclaims, entry trimming, and failovers in staging.
- [ ] Avoided assuming processing across multiple consumers preserves business order unless explicitly engineered and tested.

**Completion criteria:** Redis Pub/Sub fits when messages only target active subscribers and **misses are acceptable**. Redis Streams fit when **entry retention, replay, group progress, ACKs, and pending recovery** are needed within Redis's retention scope. Yet a system is truly reliable only when the Java application clearly defines **sources of truth, retention, durability levels, idempotency, ACK boundaries, and disconnect/failover recovery**. Streams enable stateful message processing; they **do not automatically create exactly-once business effects or cross-datastore transactions**.
