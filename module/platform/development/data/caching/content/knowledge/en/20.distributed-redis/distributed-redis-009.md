# Limits of Pub/Sub and Keyspace Notifications

> **Chapter:** Distributed Redis  
> **Module:** DATA_CACHING

A Spring Boot system deploys 20 instances, each with **Caffeine L1** and a shared **Redis L2**. When a product updates, the writing instance deletes the Redis key and runs `PUBLISH` so the remaining JVMs evict their Caffeine copies. Under normal conditions, this is very fast: milliseconds later, nodes receive the message and invalidate. Yet if an instance drops its Redis connection right as an update occurs, it can **miss the notification** and keep serving stale L1 data until TTL or another check intervenes.

Teams can enable **keyspace notifications** so Redis emits events automatically when keys undergo `DEL`, expiration, or eviction. That saves some event-publishing code, yet **never turns Pub/Sub into a durable queue**, never proves a database transaction committed, and never stops an old loader from writing stale data right after key deletion.

This lesson belongs to the **DATA_CACHING** module: designing caches to cut latency and origin load while controlling correctness, freshness, and capacity; practicing cache keys, TTL, eviction, invalidation, stampede prevention, distributed caching, and **Caffeine, Redis, and Spring Cache**, then measuring operational results. In the **Distributed Redis** chapter, we examine **Pub/Sub and keyspace/keyevent notifications**, where they help, limits that must not be misunderstood, and complementary safeguards so caches never serve wrong data.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe `PUBLISH`/`SUBSCRIBE`/`PSUBSCRIBE` and **at-most-once delivery** in Redis Pub/Sub.
2. Distinguish **application-published Pub/Sub** from **Redis-emitted keyspace/keyevent notifications** on key operations.
3. Read `__keyspace@...__` and `__keyevent@...__` channels/payloads accurately and enable required notification types via `notify-keyspace-events`.
4. Detect risks of **lost events** when subscribers go offline, reconnect, fail over, overload, or hit network partitions.
5. Explain why `expired`/`evicted` never confirm database changes, and why `DEL` never auto-clears Caffeine across JVMs.
6. Design invalidation built on **after-commit events, versions/generations, TTL backstops, and reconciliation**.
7. Compare Pub/Sub against **Redis Streams**, transactional outbox/CDC, and **CLIENT TRACKING**.
8. Integrate listeners in Spring Data Redis with proper lifecycles, reconnects, and observability.
9. Test lost messages, duplicate/out-of-order events, Redis Cluster, replica lag, and restarts/failovers.

## 2. Why Do Distributed Caches Need Notifications?

~~~mermaid
flowchart TD
    U[Client updates product] --> W[Writer at App A]
    W --> DB[(Origin database)]
    DB -->|Commit succeeds| E[Change notification]
    E --> R[(Redis Pub/Sub)]
    R --> L1A[Caffeine L1 App A]
    R --> L1B[Caffeine L1 App B]
    R --> L1C[Caffeine L1 App C]
    W --> I[Invalidate Redis L2]
    I --> L2[(Redis L2 key/value)]
~~~

Redis L2 stores shared values, whereas Caffeine L1 lives **in each JVM's RAM**. `DEL product:42` in Redis does not delete `product:42` copied into App B's memory. Hence notifications are needed: "a commit affected product 42; discard local copies."

| Goal | Possible Approach | Guarantee Question |
| --- | --- | --- |
| **Shrink typical stale window** | Fast Pub/Sub invalidation | Can you tolerate missed events until TTL expires? |
| **Read-your-writes after commit** | Version barrier / primary or replica meeting watermark | Pub/Sub alone is **not enough** |
| **Offline consumers still catch every update** | Durable log/stream + retry/reconciliation | Do you have persistence, retention, and replay/ACK? |

**A publisher succeeding in sending a command differs from every consumer finishing invalidation.** Between them sit networks, schedulers, callbacks, permissions, and races.

## 3. How Does Redis Pub/Sub Actually Work?

Redis Pub/Sub forwards messages from publishers to clients **currently subscribed** to matching channels:

~~~redis
# Terminal client 1
SUBSCRIBE cache:invalidate

# Terminal client 2
PUBLISH cache:invalidate '{"tenant":"acme","entity":"product","id":42,"version":19}'
~~~

Pattern subscription:

~~~redis
PSUBSCRIBE cache:invalidate:*
PUBLISH cache:invalidate:product '{"tenant":"acme","id":42,"version":19}'
~~~

Redis keeps no backlog for late subscribers. `SUBSCRIBE` after a message was sent **cannot read the past**.

### At-Most-Once Semantics

Pub/Sub provides **at-most-once delivery**: there is no retry/replay mechanism ensuring subscribers receive missed messages. **Never interpret this as "all subscribers receive exactly once."** A pod restarting right at `PUBLISH` can lose the entire message even while the publisher sees command success.

### Is `PUBLISH`'s Recipient Count a Processing ACK?

No. The returned integer reflects how many clients received the message per Redis/topology semantics, **not** how many JVMs successfully ran `caffeine.invalidate`. Redis Pub/Sub has no business-handler ACK or durable consumer offsets.

## 4. Timeline: An Instance Misses Invalidation

~~~mermaid
sequenceDiagram
    participant W as Writer App A
    participant DB as Database
    participant R as Redis Pub/Sub
    participant B as App B / Caffeine
    Note over B: L1 holds product v18
    B-xR: Subscription connection drops
    W->>DB: COMMIT product v19
    DB-->>W: OK
    W->>R: PUBLISH invalidate v19
    R-->>W: Command succeeds
    Note over R,B: No backlog kept for B
    B->>R: Reconnect + SUBSCRIBE
    B-->>B: L1 HIT can still return v18
~~~

This scenario doesn't require a full Redis outage: network hiccups, rolling restarts, or delayed subscriber registration also create **event delivery gaps**.

Takeaways:

1. **Reconnecting never replays missed Pub/Sub messages.**
2. L1 TTL is a **lifetime cap from fill time** under proper expiry policies, not a promise users see commits immediately.
3. Reconnecting nodes may need to **clear/reconcile L1**, or verify generations/versions before trusting local cache hits.
4. If the origin is a lagging replica, clearing L1 and reloading can still fetch stale data. Source watermarks/primary fallbacks are needed when contracts demand them.

## 5. Capabilities Pub/Sub Does Not Provide

| Capability | Traditional Redis Pub/Sub |
| --- | --- |
| Deliver to currently online subscribers | Yes |
| Store messages for offline subscribers | **No** |
| Durable consumer offsets/cursors | **No** |
| ACKs, retries, pending entries/claims | **No** |
| Historical replay after reconnect | **No** |
| Proof a JVM processed the message successfully | **No** |
| Atomicity with another database's transaction | **No** |
| Auto-generating business events from DB changes | **No** |
| Ensuring source versions, tenants, and derived dependencies | Must be designed by the application |

Pub/Sub isn't "broken" for lacking these; it is designed for **real-time signaling across connected clients**. When the goal is speeding up eventual consistency alongside suitable TTL backstops, it can be a simple fit.

## 6. What Are Keyspace Notifications?

Redis can emit **keyspace notifications** over Pub/Sub when keys undergo operations:

- `SET`, `DEL`, or data-type-specific commands depending on enabled event flags.
- **Expiration:** Redis detects a key expired and removes it from the keyspace.
- **Eviction:** Redis evicts a key due to memory pressure per `maxmemory-policy`.
- Other events depending on Redis version/config.

These are **Redis events**, not database CDC. Redis knows a key was `DEL`eted, yet doesn't know whether a DB transaction committed, which query results depend on it, or whether data satisfies read-your-writes.

Keyspace notifications are typically **disabled by default** in OSS Redis. Enabling broad event flags adds CPU/network cost generating and fanning out messages under heavy writes and expirations.

### Two Channel Types

| Type | Channel | Payload | Meaning |
| --- | --- | --- | --- |
| Keyspace | `__keyspace@0__:product:42` | `del`, `expired` ... | "What happened to this key?" |
| Keyevent | `__keyevent@0__:del` | `product:42` | "Which keys underwent this event?" |

The `0` is the logical DB in the example. Standard Redis Cluster only uses DB 0; do not assume standalone multi-DB behavior.

## 7. Enabling notify-keyspace-events Selectively

In an authorized **test Redis**:

~~~redis
CONFIG GET notify-keyspace-events

# E = keyevent channels, x = expired, e = evicted
CONFIG SET notify-keyspace-events Exe

PSUBSCRIBE __keyevent@0__:expired __keyevent@0__:evicted
~~~

In another terminal:

~~~redis
SET demo:product:42 'value' EX 3
TTL demo:product:42
~~~

When Redis actually removes the expired key, subscribers can receive `expired` with payload `demo:product:42`. **Do not expect the callback at exactly the 3.000-second mark**: Redis combines lazy access-time expiration with periodic background scans.

Common flags:

- `K`: enables keyspace channels `__keyspace@<db>__:<key>`.
- `E`: enables keyevent channels `__keyevent@<db>__:<event>`.
- `x`: expired; `e`: evicted; `g`: generic commands.
- `$`, `h`, `s`, `z` ...: data-type command groups, per Redis version.
- `A`: alias for most common event groups; still requires `K` or `E` to select channel style.

Never enable everything via `KEA` just to watch a couple of events: it burns CPU/network and exposes key names unnecessarily. Check docs for your **exact Redis version**, as flags evolve. `CONFIG SET` is runtime-only and not persistent across restarts by default; managed services may require parameter groups.

## 8. Distinguishing expired, evicted, and del

~~~text
SET k value EX 300
  -> key receives a logical lifetime.

TTL expires, Redis detects and deletes key:
  -> expired event if x is enabled.

Before expiry, Redis lacks RAM and policy picks k:
  -> evicted event if e is enabled.

App explicitly runs DEL k:
  -> del event if corresponding flag is enabled.
~~~

| Event | Why Was Key Removed? | Proves DB Changed? |
| --- | --- | --- |
| `expired` | TTL reached, Redis executed expiration | **No** |
| `evicted` | Memory pressure per policy | **No** |
| `del` | A delete command executed | **No**, could be admin/cleanup |
| Post-commit `ProductChanged` | Authoritative origin wrote a change | **Can**, if emitted from reliable commit/outbox |

Never call every `expired`/`evicted` event a **business invalidation**. They describe **Redis key lifecycles**, carrying no source version, tenant permissions, or derived query dependencies.

If Redis L2 expires after 1 minute while Caffeine L1 is permitted to hold snapshots for a separate hard deadline, listening to `expired` and purging L1 early can **hurt hit rates** without aiding correctness. Conversely, DB changes and explicit Redis `DEL` strongly motivate invalidating L1 when fresh versions are required.

## 9. Keyspace Notifications Are Not an Event Queue

Keyspace/keyevent notifications travel over Redis Pub/Sub and **inherit all its limits**:

1. No durable history for offline subscribers.
2. No ACK/offset proving listeners processed events.
3. No automatic replay after crashes/reconnects.
4. Redis cannot know if an application callback threw an exception.
5. Not atomic with commits in external databases.
6. Failovers/network partitions can drop event segments.
7. `expired`/`evicted` events lack business versions.

### Why keyevent del Is Not Proof of DB Commit

~~~text
T1 Writer begins DB transaction.
T2 Writer DELs Redis key before commit.
T3 Redis emits keyevent del -> App B clears Caffeine.
T4 Reader B misses, reads DB version 8, refills L1.
T5 Writer commits version 9 or rolls back.
T6 Reader B may still retain non-compliant state.
~~~

Redis `DEL` is independent of DB transactions and cannot roll back with them. Emit business events **after commit**, handle loader/invalidation races, and read sufficiently fresh sources.

## 10. Expired Notifications Are Not Precision Timers

Redis uses **passive expiration** on key access and **active expiration** via background sweeps. The TTL deadline can pass before the event fires:

~~~text
10:00:00 SET session:42 EX 60.
10:01:00 TTL deadline reached.
10:01:02 Redis detects/deletes key -> emits expired event.
~~~

Two seconds is illustrative, not a fixed delay. If a key is `DEL`eted or evicted early, no `expired` event occurs for that lifecycle at all.

**Never use keyevent `expired` as the sole timer** for payments, account locks, OTPs, or guaranteed once-off tasks. Business logic checks deadlines/origin state directly; durable scheduled tasks belong in persistent schedulers/queues with retries.

## 11. One Keyevent Cannot Describe Derived Cache Dependencies

Redis holds:

~~~text
product:v3:tenant:acme:id:42
category:v2:tenant:acme:id:7:page:1
search:v2:tenant:acme:q:keyboard:sort:price:page:1
homepage:v4:tenant:acme
~~~

When product 42's price changes, `DEL product:...:42` only emits for that exact key. Redis has no idea:

- Which category pages include product 42?
- Did an INSERT/UPDATE alter query membership?
- Which search pages changed sort order/pagination?
- Which homepages or reports depend on product 42?

Even if zero messages drop, Redis key events **are insufficient** to invalidate all derived results. You need dependency tracking/reverse indexes, group generations, business events naming affected groups, or TTL fallbacks. Item versions inside results do not prove an INSERT/DELETE didn't alter query membership.

## 12. Business Invalidation Event Structure

~~~json
{
  "eventId": "evt-018a",
  "eventType": "ProductChanged",
  "schemaVersion": 2,
  "tenantId": "acme",
  "aggregateType": "product",
  "aggregateId": "42",
  "committedVersion": 19,
  "changedFields": ["price"],
  "affectedGroups": ["product-detail", "category", "pricing"],
  "committedAt": "2026-12-05T10:00:00Z"
}
~~~

Format is **designed by the application**, not supplied by Redis. Omit full DTOs/PII when invalidation only needs identifiers.

| Field | Purpose |
| --- | --- |
| `eventId` | Correlation/dedup in stateful systems; Pub/Sub still lacks replay |
| `tenantId` | Prevents cross-tenant key/scope mistakes |
| `aggregateId` | Identifies changed origin resource |
| `committedVersion` | Trusted version marker to skip obsolete events |
| `affectedGroups` | Derived caches/namespaces needing refresh |
| `committedAt` | Lag measurement, minding clock skew and semantics |
| `schemaVersion` | Protects consumers from format mismatches during rolling deploys |

Versions must come from the authoritative source **after commit**, never client-invented numbers. Only compare versions within matching domains/meaningful watermarks; never treat a product's version as a search index watermark.

## 13. Post-Commit Publishing Still Has a Gap

A common sequence:

~~~text
1. Begin DB transaction.
2. UPDATE product 42.
3. COMMIT -> version 19.
4. DEL Redis L2.
5. PUBLISH ProductChanged v19.
~~~

Better than pre-commit invalidation, yet a **dual-write gap** remains:

~~~text
T1 DB COMMIT version 19 succeeds.
T2 Process crashes or Redis network drops before PUBLISH.
T3 Redis L2 and JVM L1s never receive the event.
~~~

You cannot roll back the committed DB transaction because `PUBLISH` failed. Conversely, publishing pre-commit risks unnecessary clears or caching uncommitted state if the transaction rolls back.

### Transactional Outbox

When events cannot be lost:

~~~text
Within the SAME DB transaction:
  UPDATE product version 19.
  INSERT outbox(ProductChanged v19, eventId).
  COMMIT.

After commit:
  Outbox relay / CDC reads event.
  Writes to designed durable log/stream or channel.
  Consumers process, retry, and advance checkpoints.
~~~

An outbox ensures row mutation and event record commit atomically **if genuinely inside one DB transaction**. It does not grant consumer-side exactly-once delivery: relays can re-emit, requiring idempotent consumers, log retention, and ACK/replay.

**Crucial note:** an outbox relay merely calling `PUBLISH` onto Pub/Sub still leaves offline listeners **unable to recover past messages**. Full recovery requires durable consumer paths/cursors or reconciliation. An outbox at the producer alone does not prove every Caffeine L1 received notifications.

## 14. Comparing Pub/Sub and Redis Streams

| Criterion | Redis Pub/Sub | Redis Streams |
| --- | --- | --- |
| Core purpose | Live fan-out to online subscribers | Stores entries for reads/replay within retention |
| Offline subscriber | Misses messages | Can read retained entries still in stream |
| Cursor/offset | None | Stream ID |
| Consumer groups/ACK | None | `XREADGROUP`/`XACK` |
| Reprocessing pending items | None | PEL/`XPENDING`/`XAUTOCLAIM` per version |
| Duplicate processing | No built-in retries | Pending items can reprocess; handlers must be idempotent |
| Retention | Stores zero messages | Must manage trimming, persistence, disk/memory |
| Atomicity with external DB | None | **Not automatic** |
| Complexity | Minimal state | Must manage ACKs, reclaiming, dead-letters, lag |

Illustrative Redis commands strictly for experimentation:

~~~redis
# Producer appends event.
XADD cache:events * type ProductChanged tenant acme product 42 version 19

# Create group reading new events from creation time onward.
XGROUP CREATE cache:events cache-workers $ MKSTREAM

# Consumer reads new entries in group.
XREADGROUP GROUP cache-workers worker-a COUNT 10 BLOCK 1000 STREAMS cache:events >

# ACK using the actual ID returned by XREADGROUP.
XACK cache:events cache-workers 1733392800000-0
~~~

The ID in `XACK` is a **format example**, not guaranteed to match live output. Production consumers must use actual returned IDs and ACK only after retry-safe/idempotent handling finishes.

### Trap: One Consumer Group Does Not Fan Out to All JVMs

If **every JVM holding its own Caffeine L1** must receive the same invalidation event, putting 20 consumers into one Redis Streams consumer group **splits messages across consumers** rather than delivering each message to all 20 JVMs. Design **distinct fan-out**, per-pod scopes, or per-JVM version/generation validation with Pub/Sub as a fast path. Never swap `SUBSCRIBE` for `XREADGROUP` assuming broadcasts suddenly became durable.

### How Durable Are Streams?

Streams store entries inside Redis, yet **survival across restarts/failovers** depends on Redis persistence/replication and trimming/retention settings. It never creates an atomic transaction between MySQL/PostgreSQL and Redis. Use outbox/CDC when origins sit outside Redis and events cannot be dropped.

## 15. Choosing Pub/Sub vs. a Durable Event Path

~~~mermaid
flowchart TD
    A{Missed invalidations tolerable up to bounded TTL?} -->|Yes| B[Fast Pub/Sub + TTL backstop]
    A -->|No| C{Must event tie atomically to DB commit?}
    C -->|Yes| D[Outbox or CDC]
    C -->|No| E[Appropriate durable stream/log]
    D --> F[Retry/replay, retention, idempotency]
    E --> F
    B --> G[Reconnect clear/reconcile]
    F --> H[Deliver to all relevant regions/instances]
    G --> H
    H --> I[Version barrier + fresh origin when required]
~~~

Not every invalidation requires Streams/Kafka: public catalogs allowing 30-second staleness can pair Pub/Sub + 30s L1 TTL + clear-on-reconnect. Yet access permissions, read-your-writes, or checkout price/inventory checks need **stronger consistency contracts**, not merely a fast message bus.

## 16. CLIENT TRACKING Differs from Business Pub/Sub and Keyevents

Redis also offers **server-assisted client-side caching** via `CLIENT TRACKING` in supported versions. Redis tracks keys a client read and sends **invalidation pushes** when those keys change so clients update local caches.

Three mechanisms:

| Mechanism | Who Determines Whom to Notify? | Requirement |
| --- | --- | --- |
| App `PUBLISH` | Application determines business events | App must emit after commit with sufficient version |
| Keyspace notifications | Redis determines Redis key events | Enable proper notify flags; Pub/Sub stays ephemeral |
| `CLIENT TRACKING` | Redis tracks read keys or configured tracking mode | Client library handles pushes, reconnects, and lifecycles |

Client-side tracking offers RESP2/RESP3, redirect, broadcast, and selective modes varying by Redis/client version. **It is not a durable log** and cannot detect DB commits if Redis keys were never updated/invalidated. Enabling `CLIENT TRACKING ON` never magically syncs Caffeine across JVMs; clients must handle pushes and invalidate cleanly.

When placing Caffeine ahead of Redis L2, tracking is worth evaluating with capable drivers. Still test disconnects, external origin mutations, failovers, and version barriers.

## 17. Redis Cluster and Pub/Sub: Message Scope

In Redis Cluster, distinguish **classic Pub/Sub**, **Sharded Pub/Sub**, and **keyspace notifications**:

| Mechanism | Typical Scope | Caveats to Verify |
| --- | --- | --- |
| Classic `PUBLISH`/`SUBSCRIBE` | Redis Cluster propagates messages cluster-wide per classic Pub/Sub semantics | Inter-node fan-out overhead; provides no durability |
| `SPUBLISH`/`SSUBSCRIBE` (sharded) | Channel hashes to one slot/shard in Redis 7+ | Publishers/subscribers must target matching shard/channel; still no replay |
| Keyspace/keyevent notifications | Scoped to keys/events handled by **each Redis node** | Do not automatically cross-broadcast from all shards to a single-node subscriber |
| CLIENT TRACKING | Scoped to client connections/read keys per mode | Client driver and reconnect/failover handling must match topology |

In sharded Pub/Sub (introduced in Redis 7), relevant commands look like:

~~~redis
# Example sharded Pub/Sub in supported cluster.
SSUBSCRIBE cache:invalidate:{acme}:product
SPUBLISH cache:invalidate:{acme}:product '{"productId":42,"version":19}'
~~~

The hash tag in the channel name binds it to a shard/slot. **Sharded Pub/Sub optimizes shard-level distribution, not durability.** Offline subscribers still drop messages.

### Special Trap with Keyspace Notifications in Cluster

~~~text
Redis Cluster has three primary shards.
Key product:42 lives on primary shard B.
App runs PSUBSCRIBE keyevent only on a connection to shard A.
Shard B executes DEL/expire/eviction on product:42.

Subscriber on shard A does not automatically receive shard B's events.
~~~

Verify whether your Redis client subscribes across **all relevant nodes**, handles resharding, replica promotions, and reconnects; otherwise use a **key-location-independent business event bus**. Never assume one `PSUBSCRIBE __keyevent@0__:*` on a single endpoint covers the entire cluster.

### Pub/Sub Provides No Global Ordering Across Producers

Commands on one connection follow order, yet **multiple producers/shards/regions** lack a global business order matching DB commits. If event v20 arrives before v19, consumers must avoid regressing versions or corrupting generations.

## 18. Spring Data Redis: Listening for Invalidations Actively

Spring Data Redis provides `RedisMessageListenerContainer` to register `MessageListener`s. A service can consume app events on a channel and invalidate local Caffeine:

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.connection.Message;
import org.springframework.data.redis.connection.MessageListener;
import org.springframework.data.redis.listener.ChannelTopic;
import org.springframework.data.redis.listener.RedisMessageListenerContainer;

record ProductKey(String tenantId, long productId) {}
record CacheEnvelope<T>(T value, long sourceVersion) {}
record ProductChangedEvent(String tenantId, long productId,
                           long committedVersion) {}

@Configuration
class CacheNotificationConfig {
    @Bean
    RedisMessageListenerContainer cacheListenerContainer(
            RedisConnectionFactory connectionFactory,
            MessageListener productChangedListener) {
        var container = new RedisMessageListenerContainer();
        container.setConnectionFactory(connectionFactory);
        container.addMessageListener(
            productChangedListener,
            new ChannelTopic("cache:invalidate:product"));
        return container;
    }
}
~~~

Listener processing payloads:

~~~java
final class ProductChangedListener implements MessageListener {
    private final Cache<ProductKey, CacheEnvelope<ProductDto>> l1;
    private final ObjectMapper mapper;

    ProductChangedListener(
            Cache<ProductKey, CacheEnvelope<ProductDto>> l1,
            ObjectMapper mapper) {
        this.l1 = l1;
        this.mapper = mapper;
    }

    @Override
    public void onMessage(Message message, byte[] pattern) {
        try {
            var event = mapper.readValue(
                message.getBody(), ProductChangedEvent.class);
            validateEvent(event);
            l1.invalidate(new ProductKey(
                event.tenantId(), event.productId()));
        } catch (Exception failure) {
            // Never swallow failures silently: alert, mark state unsafe,
            // and clear/reconcile per application policy.
            reportInvalidationFailure(failure);
        }
    }
}
~~~

The Java snippet **illustrates architecture**, not a standalone compilable file: `ProductDto`, `ObjectMapper`, `validateEvent`, `reportInvalidationFailure`, bean wiring, imports/lifecycles, and error policies are supplied by the application. **Never stop at catch-and-log** if L1 serves consistency-sensitive data; flag cache state unsafe or trigger reconciliation/fallbacks.

### Spring Integration Limits

1. Listener containers manage subscriptions/connection lifecycles, **not durable storage for missed messages**.
2. Subscribers must be ready before serving traffic if correctness depends on events; still handle reconnect gaps.
3. Callbacks may run on container-managed threads/executors; never block endlessly on DB calls inside listeners.
4. Deserialize JSON, validate tenant/namespace/schema, and cap payload size before processing.
5. On container reconnects, trigger **Caffeine clear/reconcile policies** rather than merely resuming subscriptions.
6. In Redis Cluster, verify the client/container supports target topology/subscription modes; never assume one connection tracks every node's keyspace.

## 19. Emitting Events from Spring: Post-Commit Still Lacks Durability

A common pattern:

~~~java
@Service
class ProductWriteService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher events;

    @Transactional
    public void changePrice(long productId, long newPrice) {
        long version = repository.updatePrice(productId, newPrice);
        events.publishEvent(
            new ProductChangedEvent("acme", productId, version));
    }
}

@Component
class ProductNotificationPublisher {
    private final StringRedisTemplate redis;

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onProductChanged(ProductChangedEvent event) {
        redis.convertAndSend(
            "cache:invalidate:product", serialize(event));
    }
}
~~~

Dependencies/imports/`serialize` are abbreviated for illustration. Depending on Spring setup, `@TransactionalEventListener` usually fires only inside an active transaction; never rely on it outside transactions without checking `fallbackExecution`. Furthermore, `convertAndSend` **does not guarantee delivery to all subscribers**, and publishing can fail after DB commit.

### When Processes Cannot Lose Data-Change Events

Write to an outbox inside the same transaction:

~~~sql
BEGIN;
UPDATE product
  SET price = 149000, version = version + 1
  WHERE tenant_id = 'acme' AND id = 42;
INSERT INTO outbox_events(event_id, kind, aggregate_id, payload)
  VALUES ('evt-018a', 'ProductChanged', 42, '{...}');
COMMIT;
~~~

This SQL is illustrative; production must handle ID uniqueness, version/readback, tenants, and serialization. Relays/CDC consume outbox rows and push to a distribution channel **supporting replay/retries** if required, rather than ephemeral Pub/Sub alone. Disconnected subscribers still need a way to catch up after recovery.

## 20. Subscriber Recovery: Reconnecting Does Not Mean Synced State

Options when listeners lose connection:

| Policy | Pros | Cons |
| --- | --- | --- |
| **Reconnect and continue normally** | Simple | L1 caches may serve stale entries from missed events |
| **Clear all L1 on reconnect** | Eliminates most pre-gap local entries | Causes miss storms; may reload stale values from lagging replicas or L2 |
| **Epoch/generation checks** | Skips local keys from old generations | Generations must be reliable and checked where fresh results matter |
| **Durable cursor + replay** | Recovers retained events | Needs stream/log retention and proper fan-out scope |
| **Periodic reconciliation** | Detects divergence on dropped events | Introduces lag/origin scanning; must be bounded |
| **Short L1 TTL / hard deadline** | Bounds local copy age under stated conditions | Does not guarantee immediacy right after commit |

### A Safer Reconnection Protocol for L1

~~~text
1. Mark local invalidation state as UNSAFE.
2. While UNSAFE, disallow L1 hits for data needing fresh versions;
   route to sufficiently fresh paths.
3. Re-establish subscriptions and confirm handler health.
4. Clear/reconcile L1 or compare generation with a trusted source.
5. Only once state satisfies contract, mark SAFE and re-enable L1 hits.
~~~

**Watch for races:** right after clearing, an in-flight loader from before the gap can finish and publish a stale snapshot. Reconnection protocols must pair with **generations/fencing**, not `invalidateAll()` alone. If Redis L2 holds stale snapshots, L1 can reload stale data from L2, so inspect L2/origin watermarks too.

## 21. Idempotency and Out-of-Order Events

For notifications that merely **delete keys**, duplicate delivery is usually correctness-safe:

~~~text
invalidate(K) attempt 1 -> entry removed.
invalidate(K) attempt 2 -> still absent.
~~~

Yet excessive invalidations raise misses, origin load, and overhead. For **value-bearing events** or **group generations**, ordering is critical:

~~~text
DB commits product version 19, then version 20.
Event v20 reaches consumer before v19.
Consumer SETs cache v20.
Late consumer SETs cache v19 -> regression.
~~~

Prevention:

- Events carry source versions from a **comparable domain**.
- Store rejects lower versions or stale generations via **atomic** check-and-write when needed.
- Consumers handle events idempotently, anticipating duplicates on durable retries.
- For invalidation-only events, **skip obsolete events** once a newer version is seen; never let late events wipe fresh caches and trigger thundering herds.
- If rotating group generations, never blindly `INCR` on every delivery; duplicates would churn namespaces. Derive deterministic generations from origin or dedup event IDs.

Client-side `GET version` followed by `SET value` is not atomic against concurrent writers; in Redis use appropriate conditional scripts/transactions or versioned key names.

## 22. Stale Repopulation: Even Perfect Invalidation Can Return Wrong Results

~~~mermaid
sequenceDiagram
    participant A as Loader App A
    participant DB as Database
    participant W as Writer
    participant R as Redis L2
    participant B as App B / Caffeine
    A->>DB: Read product v18
    W->>DB: COMMIT product v19
    W->>R: DEL product key
    W->>R: PUBLISH invalidate v19
    R->>B: invalidate v19
    DB-->>A: v18 from old snapshot
    A->>R: SET product v18 EX 300
    B->>R: GET product
    R-->>B: v18 (stale)
~~~

What happened? Zero events dropped, and B's L1 invalidated cleanly. Yet loader A started before commit, finished after invalidation, and **wrote old data back into Redis**. B loads v18 and still violates freshness.

Combined defenses:

1. **Source versions / generations:** loaders record starting markers and publish only if they haven't crossed an invalidation boundary.
2. **Version-aware publication:** never overwrite Redis v19 with v18.
3. **Read-your-writes barriers:** users who committed v19 never receive cached v18.
4. **Primary/replica watermarks:** loaders reading lagging replicas wait within bounds or route to fresher sources.
5. **Post-commit events:** avoid publishing notices from uncommitted transactions.

Coalescing loaders in Caffeine or Redis locks cuts duplicate loads, **yet never prevents this timing race by itself**.

## 23. TTL as a Last Line of Defense: Know Its Exact Limits

A typical eventual-consistency strategy:

~~~text
On commit:
    DEL Redis L2 + PUBLISH invalidation.

On each JVM:
    Caffeine L1 expireAfterWrite(30s).

On reconnect:
    Mark unsafe, clear/reconcile local state.
~~~

If an event drops, an L1 entry with a **30-second TTL from L1 write time** normally won't serve past 30 seconds after that fill, assuming no stale refill or sliding TTL. Still, that **does not ensure staleness stays under 30 seconds from DB commit**:

1. If L1 expires and reloads from Redis L2 holding an old version, staleness continues.
2. If origin loaders hit lagging replicas, cache misses reload stale data.
3. If TTL resets when promoting L2→L1, copies can outlive **hard freshness deadlines**.
4. Using `expireAfterAccess`/`GETEX` lets hot keys endlessly extend idle TTLs.
5. If Pub/Sub drops a permission revocation, any stale window may be unacceptable.

### Hard Deadlines and Versions

Cache envelopes can carry:

~~~json
{
  "sourceVersion": 19,
  "validatedAt": "2026-12-05T10:00:00Z",
  "hardDeadline": "2026-12-05T10:05:00Z",
  "payload": {"id":42,"price":149000}
}
~~~

When copying L2 to L1, **preserve `hardDeadline`** and cap new TTLs to remaining valid lifetime. `validatedAt` marks when the snapshot was verified at the source per contract, never reset on cache hits. With lagging replicas, timestamps alone don't prove latest data; commit positions or versions/watermarks are needed.

### Formula Bounding TTL by Shared Deadline

\[
T_{\mathrm{L1,eff}} =
\max(0,\min(T_{\mathrm{L1,config}},
\mathrm{hardDeadline}-\mathrm{now}-\delta))
\]

`δ` is a safety margin for clock skew/latency. Once no deadline remains, **never cache the snapshot as fresh**, even if the Redis key survives.

## 24. Read-Your-Writes Cannot Rely Solely on Events

A user sends PUT:

~~~text
PUT product 42, DB commits version 19.
PUT response returns committedVersion=19.

Next GET hits App B:
  B's L1 holds version 18 because Pub/Sub hasn't arrived.
  Without a version check, B can return version 18.
~~~

For read-your-writes (RYW), requests in the same session/resource context must observe at least the committed version:

~~~java
boolean canServe(
        CacheEnvelope<ProductDto> cached,
        long requiredVersion,
        Instant now) {
    return cached != null
        && cached.sourceVersion() >= requiredVersion
        && now.isBefore(cached.hardDeadline());
}
~~~

Apply this check across **both L1 and L2**, not just one tier. If caches fall short, load from primary or a replica meeting the watermark, or return a temporary error per contract if no source meets it.

### What Version Barriers Do Not Automatically Protect

- Clients need trusted tokens/versions bound to the right aggregate/tenant; reject spoofed versions.
- For aggregate queries, product 42's version cannot prove membership of a paginated list; use query/snapshot generations.
- Requests without versions follow separate eventual consistency contracts; never claim the whole system is linearizable just because some flows enforce RYW.
- Versions across distinct aggregates are not inherently comparable.

Pub/Sub makes stale windows **usually shorter**, whereas version barriers enforce guarantees **on consistency-critical requests**.

## 25. Security: Channels and Key Names Can Also Be Sensitive

Redis Pub/Sub isn't publicly open by default, yet any client with matching subscribe permissions reads messages. Keyspace notifications also broadcast **key names**:

~~~text
__keyevent@0__:del
  payload = user:email:somebody@example.com:permissions
~~~

Even without values, **key names can leak PII or business secrets**. Enforce:

1. No secrets/tokens in key namespaces; avoid raw emails/ID numbers in keys.
2. Redis ACLs/permissions scoping subscribe/publish channels and patterns.
3. TLS and private networking, never exposed publicly.
4. Minimal event payloads: tenant, aggregate ID, version, groups — skip sensitive DTOs.
5. Schema validation, message size caps, rejecting malformed payloads.
6. Never let listeners execute privileged actions from fields supplied by untrusted publishers.
7. Strict tenant/region isolation on invalidations in multi-tenant systems.
8. Never log full sensitive messages or put raw keys in metric labels.

### Never Use Pub/Sub as Unvalidated Wildcard Delete Commands

If a subscriber receives:

~~~json
{"key":"*"}
~~~

and treats `*` as a pattern to scan/wipe an entire namespace, a buggy or compromised publisher triggers **mass invalidation** and stampedes. Schemas should allow only validated IDs, whitelisted groups, and bounded operations; never let message inputs drive arbitrary Redis scripts.

## 26. System Load: Event Storms Can Degrade Caching

Suppose 2,000 product writes occur per second, each emitting an invalidation event. Across 30 app instances:

~~~text
2,000 events/s × 30 listeners
= 60,000 event deliveries/s to JVMs (simplified model).
~~~

Those deliveries also require deserialization, routing, key checks, and Caffeine invalidations. If every invalidation forces hot keys to miss and reload from origin, DB QPS can spike **even though Redis Pub/Sub runs fast**.

### Ways to Curb Overhead

- **Coalesce/batch** multiple changes to the same aggregate in brief windows if freshness contracts allow.
- **Version-aware ignore:** ignore events older than already-applied versions instead of evicting fresher data.
- **Group generations** for broad dependent sets instead of scanning millions of keys per update; guard duplicate generation bumps.
- **Selective invalidation:** clear only genuinely dependent keys/groups, never `invalidateAll` on single updates.
- **Consumer backpressure:** never run blocking DB loads inside Pub/Sub callbacks.
- **Rate-limit refreshes/warm-ups** after bulk mutations.
- **Deduplication and idempotency** on replay-capable durable event paths.

Tiny messages can spark thousands of cache misses. Measure **fan-out and downstream work**, not merely message byte sizes.

## 27. Metrics and Alerts for Invalidation Pipelines

| Metric | Useful Definition | Caveat |
| --- | --- | --- |
| `pubsub_publish_attempts_total` | How often producers tried publishing | Does not mean consumers received them |
| `pubsub_publish_errors_total` | Producer Redis/network errors | Does not detect post-crash gaps |
| `subscriber_connection_state` | CONNECTED/DISCONNECTED/RESUBSCRIBING | Exposes event-loss windows |
| `subscriber_disconnect_seconds` | Time listener spent disconnected | Cannot count lost messages without origin logs |
| `invalidation_events_received_total` | Events seen by consumers | Cannot infer zero loss without expected counts |
| `invalidation_events_applied_total` | Local keys cleared/updated | Count received vs. applied separately |
| `invalidation_parse_errors_total` | Schema/payload errors | Requires fail-safe/reconcile policy |
| `commit_to_invalidation_lag_seconds` | Source commit to node handling | Needs trusted timestamps or version correlation |
| `cache_version_rejected_total` | L1/L2 hits below minVersion | Shows read paths aren't blindly trusting caches |
| `reconnect_cache_reconciliation_total` | Clears/reconciles after gaps | Exposes recovery cost |
| `stale_read_detected_total` | Stale reads caught against origin/versions | Needs real verification, not TTL guesses |
| `origin_load_qps` | Origin loads after invalidations/misses | Catches event storms and miss amplification |
| `l1_hit_rate`, `l2_conditional_hit_rate` | Per-tier hits | L2 denominator is L1 misses |
| `consumer_backlog/lag` | For Streams/logs with cursors | Pub/Sub has no backlog to measure |

**You cannot measure "exactly N Pub/Sub events were lost" from consumer receive counts alone**, because offline subscribers lack history of what was published. To detect gaps, use origin sequences/versions or durable logs/outboxes with reconciliation.

### Suggested Alerts

- Listener disconnected longer than published TTL/freshness budget.
- Handler parse/processing errors while cache remains marked SAFE.
- `commit-to-invalidation lag` p99 breaches threshold.
- Frequent reconnects + `invalidateAll` driving origin QPS spikes.
- Durable stream pending/retention nearing loss of replayable events.
- Origin version barrier rejections spiking in a region.
- Redis CPU/network rising after enabling excessive keyspace notification flags.

Keep labels at service, cache group, region, and event/error type levels—never raw users/keys.

## 28. Testing Pub/Sub Disconnects Accurately

An integration test using a test Redis and two app/cache instances:

~~~text
Given:
  App A, App B connected to Redis Pub/Sub.
  Caffeine-B holds product:42 version 18.
When:
  Disconnect B's subscriber without clearing Caffeine-B.
  Writer A commits product:42 version 19.
  A emits Pub/Sub invalidation version 19.
  Reconnect B.
Then:
  Do not assume B receives the missed message.
  B must execute its reconnect/TTL/version check policy.
  GET with minVersion=19 must not return version 18.
~~~

This test matters because testing only while all listeners remain online creates an **illusion that Pub/Sub is completely reliable**.

### Testing Keyspace Notifications

~~~text
Given:
  notify-keyspace-events properly enabled with E + x + e.
  Client subscribed to __keyevent@0__:expired and :evicted.
When:
  Key X SET EX 1; await expiry condition in test.
  Key Y evicted under memory pressure in isolated test Redis.
Then:
  Observe key-name payload when events fire.
  Never assert expired fires at exact t=1,000 ms.
  Never equate DEL, expired, and evicted as the same business event.
~~~

If a key is deleted before TTL, tests **must not demand** `expired` fires. Redis Cluster tests must observe the shard owning the key; subscribing to the wrong shard is not proof the feature is broken.

### Testing Durable Replay

~~~text
Given:
  Stream cache:events holds event v19; consumer B is offline.
When:
  B comes back online before entry trims and storage holds data.
Then:
  B reads unprocessed IDs via its designed cursor/group.
  B handles idempotently and ACKs.
  Redelivery never regresses cache versions.
~~~

Do not test only happy-path ACKs. Test crashes post-apply/pre-ACK, long backlogs, consumer ownership transfers, retention trimming, and diverged origin snapshots.

## 29. Failure and Chaos Drill Matrix in Distributed Redis

| Scenario | Expectations and Limits to Verify |
| --- | --- |
| Subscriber offline at publish | No Pub/Sub replay; TTL/reconcile/version guards protect |
| Subscriber online, handler throws | Never reports success; alerts and fail-safes local cache |
| Publisher crashes post-DB commit, pre-publish | Outbox/CDC catches undelivered event if contract requires |
| Publisher emits pre-commit then rolls back | Cache never retains uncommitted transaction state |
| Reconnect clears Caffeine | Generations block stale loaders from repopulating |
| Redis L2 `DEL` succeeded, L1 holds value | Never declare all JVMs synced solely because DEL succeeded |
| Lagging read replica after invalidation | Never re-cache snapshots below required version |
| Event v20 arrives before v19 | `SET` v19 never regresses v20 |
| Duplicate events on Streams retries | Idempotent consumer; never endlessly bumps generations |
| Redis Cluster shard switches primary | Subscriptions/keyevent coverage re-established properly |
| Sharded Pub/Sub targets wrong channel/slot | Never assume cluster-wide broadcast |
| `SET EX 1` key delays firing expired | Never use notifications as precision schedulers |
| Key evicted before TTL | Evicted event fires appropriately, not necessarily expired |
| Cache key `DEL` without DB change | Redis event never misread as ProductChanged |
| Keyspace notify configs differ across nodes | Never treat one node as cluster-wide proof |
| Event burst of 10,000 updates/s | Consumer CPU, Redis network, and DB miss budget stay bounded |
| Oversized/malformed subscriber payload | Validated, error counted, never runs arbitrary deletes |
| Cross-tenant wrong-key event | Never deletes/caches across wrong tenants or leaks data |
| Reconnect after outage longer than TTL | Never trust stale L1 objects left unpurged |
| Stream entry trimmed before replay | Gap detection triggers full reconciliation |

### Bounded Chaos Drills

1. Run solely on authorized test/canary environments.
2. Cut **subscriber connections individually** rather than killing shared team Redis.
3. Emit updates with explicit event IDs and versions; verify Pub/Sub **does not replay** to late clients.
4. Exercise reconnect protocol: UNSAFE → resubscribe → reconcile → SAFE.
5. Hold v18 origin loader, commit v19, release v18 loader post-event; verify stale repopulation guard.
6. On durable logs, crash consumers post-apply/pre-ACK; verify idempotency.
7. Simulate controlled event storms within load budgets; measure Redis CPU, Caffeine hits, and origin QPS.
8. Verify stability across scale-ups/downs and replica promotions.

Never run `FLUSHALL`, `FLUSHDB`, millions of test keys, or arbitrary production network cuts. Record trace/event IDs, versions, timestamps, and scopes on every test.

## 30. Case Study: One Missed Notification Keeps Old Prices Alive

**Hypothetical setup:**

~~~text
12-pod application:
  Per-pod Caffeine L1, expireAfterAccess(10 minutes).
  Shared Redis L2, SET EX 5 minutes.
  Each DB commit: DEL Redis + PUBLISH invalidation.
  Read path: return L1 hit immediately without checking source version.
~~~

### Incident

~~~text
10:00 App B loads product version 18 into Caffeine.
10:01 B loses Pub/Sub connection while still serving HTTP.
10:02 DB commits version 19; A DELs Redis + PUBLISHes.
10:02 B misses event, keeps v18.
10:03 B reconnects, merely re-SUBSCRIBEs.
10:09 B still hits v18 because expireAfterAccess
      resets idle TTL on every hot-key read.
~~~

**Why didn't Redis L2's 5-minute TTL save it?** B hit Caffeine L1 without ever querying Redis. Caffeine's `expireAfterAccess` only expires after idle gaps, keeping hot keys alive indefinitely without revalidating origin.

### Root Cause Analysis

1. Treated Pub/Sub as a **delivery guarantee**, despite live-only semantics.
2. Reconnect failed to clear/reconcile local caches.
3. No hard origin freshness deadline or version barrier on L1.
4. L1 used sliding TTLs on data requiring revalidation.
5. Missing metrics for disconnect gaps and per-pod commit-to-invalidation lag.

### Improvements by Guarantee Tier

**Tier 1 — Bounded eventual consistency:** use `expireAfterWrite` or reliable hard deadlines, fast-path events, clear/reconcile on disconnect. Measure stale windows and cap origin load when caches clear simultaneously.

**Tier 2 — Read-your-writes:** PUT returns committed version; session GETs pass `minimumVersion`, skip lower L1/L2 versions, and route to primaries/watermarked replicas when needed.

**Tier 3 — Zero lost events:** outbox/CDC + durable stream/log with replay and idempotent consumers; ensure **fan-out to all cache holders** or generation checks. Still guard against stale loaders, transaction boundaries, and lagging origin replicas.

### Measuring Success

Do not stop at testing "all pods receive events in normal runs." Prove:

- Offline-then-reconnected pods never serve L1 v18 against contract.
- v18 is never republished after v19 commits.
- Origin QPS after clears/reconciliations stays within budget.
- Redis/event-bus CPU and callback latency stay bounded.
- Request p95/p99, stale/version rejects, and per-pod memory meet SLO.

## 31. Scenario Exercises with Solutions

### Exercise A — Can Pub/Sub Replay?

A subscriber disconnects at 10:00, a publisher sends five messages at 10:01, and the subscriber reconnects at 10:02 and re-`SUBSCRIBE`s to the same channel. Does it receive the five old messages?

**Hint:** No. Redis Pub/Sub keeps no backlog. Use retained durable streams/logs or reconcile from origin per contract.

### Exercise B — Keyevent Expired and On-Time Tasks

An app wants to send an email **reliably** right when a Redis key's TTL expires. Should it rely solely on `__keyevent@0__:expired`?

**Hint:** No. Expirations can fire late or drop when subscribers are offline; keys may also vanish by other paths. Use durable schedulers/workflows and authoritative state stores.

### Exercise C — DEL Finished Yet Nodes Serve Stale Data

Writer successfully ran `DEL` on Redis. App B serves Caffeine L1 version 7 while DB holds version 8. Does this contradict Redis?

**Hint:** No. Caffeine L1 in another JVM is an independent copy; invalidation events, version barriers/TTLs/reconciliations are needed.

### Exercise D — Is Outbox Plus Pub/Sub Enough?

A DB transaction updates a row and writes to an outbox. A relay reads the outbox and `PUBLISH`es to Redis. App B is offline during publish. Can we assert B processed the event because the outbox is durable?

**Hint:** No. The outbox protects the producer side, yet Pub/Sub never replays to B. Durable consumer cursors/fan-out or reconciliation are needed.

### Exercise E — One Streams Group Across 20 JVMs

All 20 JVMs hold local Caffeine. Every JVM joins the **same Redis Streams consumer group**. Does a v19 event reach all 20 JVMs?

**Hint:** Usually no. A consumer group divides entries across consumers; design fan-out or version/generation validation so every local cache stays synced.

### Exercise F — Post-Commit Events and Stale Loaders

Loader A read v18. Writer commits v19, invalidates Redis, and Pub/Subs all JVMs. A then writes v18 to Redis. Did Pub/Sub lose a message?

**Hint:** Zero lost events can still suffer **stale repopulation**. Use generations/fencing, version-aware writes, and fresh origin reads.

### Exercise G — Why Is One PSUBSCRIBE Insufficient in Redis Cluster?

Redis Cluster has three primary shards. You subscribe to `__keyevent@0__:*` via node A while the key resides on B. Are you guaranteed all cluster keyevents?

**Hint:** No. Keyspace notifications bind to the node executing the operation; inspect topology, subscribe across relevant nodes, or emit business events on an independent bus.

### Exercise H — Read-Your-Writes

A user commits product version 19 at A, then GETs at B and sees cached version 18. L1 TTL is 30 seconds and events are normally fast. Is read-your-writes guaranteed?

**Hint:** No. Pass session `minimumVersion=19`, reject cached 18, and read an origin meeting the watermark when needed.

### Exercise I — Multi-Tenant Sessions

Channel `cache:invalidate:*` exposes raw emails in Redis keys while listeners hold overly broad subscribe permissions. What risks arise?

**Hint:** Keyspace notifications leak PII; spoofed events can trigger mass invalidations and tenant data leaks. Enforce ACL/channel scopes, PII-free keys, event schema validation, and tenant isolation.

### Exercise J — Calculating Fan-Out

5,000 business events/second, each processed by 16 JVM subscribers. Ignoring retries, roughly how many event deliveries occur across all JVMs per second? What must be measured?

**Hint:** Roughly **80,000 deliveries/second**. Measure consumer CPU, deserialization errors, local invalidation rates, origin QPS, Redis network, event gaps, and p99.

### Exercise K — Choosing Pub/Sub vs. Streams

Public catalog tolerates 20-second staleness, while access permissions require immediate effect post-commit. Should both share the same Pub/Sub-only policy?

**Hint:** No. Catalogs can use fast-path Pub/Sub + TTL/reconcile; permissions need authoritative consistency/version barriers or fail-closed handling, plus reliable delivery if genuinely event-driven.

### Exercise L — Aggregate Query Snapshots

A search query returns 10 products, all having sourceVersion ≥19. A newly inserted product is absent from the list. Can you conclude the query reached watermark 19?

**Hint:** No. Versions of returned items never prove list membership/sorting/pagination reflects INSERTs. Use index/snapshot/group watermarks and dependency invalidation.

## 32. Production Design and Deployment Checklist

- [ ] Documented that **Pub/Sub is at-most-once** with no ACK/replay in the consistency contract.
- [ ] Separated business `PUBLISH` from Redis's built-in keyspace/keyevent notifications.
- [ ] Never used `expired` as a precision scheduler or `evicted` as proof of DB updates.
- [ ] Enabled minimal `notify-keyspace-events` flags if needed; measured CPU/network and verified on target nodes/versions.
- [ ] Never assumed subscribing on one node receives all Redis Cluster keyspace events.
- [ ] Distinguished classic Pub/Sub and sharded Pub/Sub (Redis 7+), noting neither is durable.
- [ ] Never treated `PUBLISH` reply counts as application invalidation ACKs.
- [ ] Included event ID, schema, tenant/aggregate ID, committedVersion, and affected groups.
- [ ] Emitted business events post-commit; added outbox/CDC if events cannot be dropped on producer crash.
- [ ] If using Streams, defined retention, consumer cursors/ACK/retries, idempotency, and proper **fan-out scope**.
- [ ] Never assumed one load-balancing consumer group delivers every event to every JVM.
- [ ] Verified Spring listener container reconnects, executors, schema validation, and health/readiness.
- [ ] Marked L1 UNSAFE and cleared/reconciled per contract whenever subscribers disconnect.
- [ ] Prevented re-enabling local HITs before guarding against old loaders/lagging origin replicas.
- [ ] Enforced hard caps on L1 and Redis L2 TTLs; never reset source age when copying across tiers.
- [ ] Never used `expireAfterAccess`/`GETEX` as the sole freshness deadline.
- [ ] Enforced version barriers/watermarked origins for read-your-writes rather than Pub/Sub alone.
- [ ] Used source versions/generations and atomic conditional publishing against stale repopulation.
- [ ] Added dependency tracking or group generations for derived caches rather than relying on single keyevents.
- [ ] Invalidated negative/ABSENT caches on INSERT; never cached timeouts as ABSENT.
- [ ] Made listener handlers idempotent, handling duplicates/out-of-order events on durable paths.
- [ ] Kept PII/tokens out of Pub/Sub channels and Redis keys; enforced ACLs, TLS, and tenant isolation.
- [ ] Blocked event payloads from triggering arbitrary wildcard mass deletes.
- [ ] Bounded fan-out, event storms, callback concurrency, and post-invalidation origin loads.
- [ ] Tracked disconnect durations, published/received/applied events, version rejects, reconciliations, and origin QPS.
- [ ] Never inferred lost message counts solely from subscriber counters without origin sequences/logs.
- [ ] Tested offline/reconnect, event gaps, Redis failovers, cluster resharding, TTL expiry, eviction, and stale loaders.
- [ ] Verified exact Redis/Java/Spring versions before adopting features/configs.
- [ ] Maintained runbooks, rollbacks, and safe non-production chaos drills without wiping production caches.

## Summary

**Redis Pub/Sub excels at fast invalidation distribution**, especially when multiple JVMs pair Caffeine L1 with shared Redis L2. Yet Pub/Sub provides **at-most-once delivery, stores zero messages for offline subscribers, and offers no ACKs or replay**, so successful `PUBLISH` **never proves** all nodes cleared local entries. **Keyspace/keyevent notifications** expose `SET`, `DEL`, `expired`, and `evicted` over Pub/Sub; they track **Redis key lifecycles**, not database commits, carry no business versions, and are not precision timers.

To use them properly, treat Pub/Sub as a **fast path** paired with TTLs/hardDeadlines, clear/reconcile-on-reconnect, and version barriers. When zero lost events are required, adopt **transactional outbox/CDC and durable streams/logs with replay, idempotency, and proper fan-out scopes** rather than merely swapping channels. Even with intact delivery, defend against **stale repopulation, lagging read replicas, uncommitted transactions, and query dependencies**. Evaluate success by **commit-to-cache-invalidation lag, actual source versions, subscriber gaps, origin QPS, CPU/network overhead, and API p95/p99**, not message delivery speed alone.
