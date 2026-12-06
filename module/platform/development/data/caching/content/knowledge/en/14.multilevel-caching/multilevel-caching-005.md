# Propagating Invalidation from the Shared Tier to L1

## 1. The Problem: Redis Deleted the Key, Yet the App Still Serves Stale Data

In the **Multilevel Caching** chapter of **DATA_CACHING**, a familiar topology puts **L1 in each instance's memory** and **L2 shared across the cluster**:

~~~text
                 +--> API pod A --> Caffeine L1 A --+
                 |                                  |
Client / LB -----+--> API pod B --> Caffeine L1 B --+--> Redis L2 --> Database
                 |                                  |
                 +--> API pod C --> Caffeine L1 C --+
~~~

Caffeine L1 serves hot keys without a network hop to Redis. Redis L2 shares loaded copies to cut database queries when a pod misses L1. Yet this creates a consistency hazard:

> **Deleting or updating a key in Redis L2 does not automatically invalidate the same entry in Caffeine L1 on other JVMs.**

Suppose product `P123` is priced at 500,000 VND in the database, Redis, and all three L1 caches. At 09:00, an operator changes the price to 450,000 VND, the database transaction commits, and the writer deletes the Redis key. Pod A still holds 500,000 VND in Caffeine. A request hitting Pod A **hits L1 immediately** without touching Redis; the user receives the stale price even though the Redis delete succeeded.

This lesson shows how to design **invalidation propagation from the shared tier to all relevant L1s** so you can:

1. Identify affected cache keys and the exact set of instances requiring notification.
2. Understand the limits of Redis Pub/Sub, keyspace notifications, durable streams, and consumer groups.
3. Preserve safety when pods go offline, or when events arrive late, duplicated, or out of order.
4. Prevent **in-flight loaders from refilling stale values** after L1 invalidation.
5. Control TTL and data age **across tiers** instead of accidentally extending stale snapshots.
6. Measure commit-to-L1-eviction lag alongside its impact on DB QPS and p99 latency.

DATA_CACHING aims to **reduce latency and source load while controlling correctness, freshness, and capacity**. Therefore, an invalidation solution must safeguard freshness alongside availability and operability—not just fire a message and consider the job done.

## 2. Four Concepts to Distinguish

| Term | Nature | Common Misconception |
| --- | --- | --- |
| **L1 local cache** | In-JVM/process cache such as Caffeine; each pod keeps its own key set | Does not automatically reflect changes in Redis or other pods |
| **L2 shared cache** | Networked Redis/cache queried by multiple pods | A `DEL` removes only L2 data, leaving L1 objects untouched |
| **Invalidation signal** | Notification that a copy is no longer trustworthy; may carry key, revision, epoch | Publishing successfully does not mean every instance has applied it |
| **Freshness budget** | Contractual max data age allowed relative to source | Independent L1 and L2 TTLs do not enforce a global limit |

**Inclusion is not automatic:** even though L1 conceptually holds a subset of L2 keys, when L2 evicts a key due to `maxmemory`, there is no universal rule forcing L1 to evict too. L1 entries can remain valid under their own TTL/freshness bounds. For **business mutations**, we proactively notify L1; for **L2 capacity eviction**, purging all L1s is unnecessary if snapshots still meet freshness contracts.

### 2.1. Distinguish the Cause of Change

- **Business change:** database commits a new price, name, or permission. Affected copies must advance revisions or invalidate per contract.
- **Explicit L2 invalidation:** a service deletes a Redis key/region after a committed change. Must coordinate with L1 if L1 caches the same data.
- **L2 TTL expiration:** Redis key expires due to time. Does not imply the database just mutated; L1 may keep serving within hard freshness deadlines.
- **L2 capacity eviction:** Redis evicts a key under memory pressure. Should not automatically broadcast "data is invalid" to L1.
- **L2 cache refresh:** swaps in a new snapshot; unless L1 is informed, L1 may keep the old copy.

Define **business-meaningful signals**, rather than blindly broadcasting L1 deletes every time a Redis key disappears.

## 3. Failure Timeline When Only L2 Is Deleted

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant D as Database
    participant R as Redis L2
    participant A as Caffeine L1 pod A
    participant B as Caffeine L1 pod B
    participant U as User
    Note over A,B: Both hold price v10 = 500,000
    W->>D: COMMIT price v11 = 450,000
    W->>R: DEL product-price:P123
    R-->>W: Delete succeeded
    U->>A: GET price P123
    A-->>U: HIT v10 = 500,000 (stale)
    U->>B: GET price P123
    B-->>U: HIT v10 = 500,000 (stale)
    Note over A,B: Neither pod knows Redis deleted the key
~~~

A `DEL` returning success only proves the Redis operation finished under Redis semantics. It **does not** prove:

- Every pod received the notification.
- Every pod cleared its local entry.
- In-flight requests do not hold stale snapshots.
- An unfinished loader will not insert the stale copy into L1.
- CDNs or browsers are no longer caching responses.

Therefore, the contract must separate **L2 applied**, **L1 notified**, **L1 applied**, and **observed freshness**.

## 4. Desired Flow: Commit, Invalidate L2, Signal, Apply at L1

An architecture for event-updatable data:

~~~mermaid
flowchart TD
    W["Writer commits new data"] --> E["Domain event with revision"]
    E --> I["Shared invalidator"]
    I --> R["Evict/update Redis L2"]
    I --> F["Publish invalidation to L1"]
    F --> A["Pod A: invalidate Caffeine"]
    F --> B["Pod B: invalidate Caffeine"]
    F --> C["Pod C: invalidate Caffeine"]
    R --> D["Subsequent L2 misses read valid source"]
    A --> M["Subsequent L1 misses query L2"]
    B --> M
    C --> M
    M --> R
~~~

This diagram shows the **desired action sequence**, not an atomic transaction across the database, Redis, and every L1. With async messaging, there will be a window where some pods have not invalidated yet.

### 4.1. Four Milestones to Measure

~~~text
t0  Database commits new revision
t1  Redis L2 has evicted/updated relevant keys
t2  Invalidation signal published to fan-out mechanism
t3  Each relevant pod has processed signal or detected new version
t4  Observed requests no longer receive stale data per measurement contract
~~~

For a given event, `t3` varies across pods; an offline pod has no `t3` until recovery. Never treat `t1` or `t2` as proof that **all L1 caches are clean**.

### 4.2. Ordering Correctness

Workflows generally aim to **evict L2 first, then broadcast to L1**, because clearing L1 while Redis remains stale lets an L1 miss immediately reload stale data from L2. Even with this order, races persist:

1. Pod A is currently reading v10 from L2.
2. Invalidation evicts L2, then reaches Pod A.
3. Pod A clears local L1.
4. The earlier read completes late and **puts v10 back into L1**.

No simple sequential ordering eliminates in-flight loader races without **version/epoch/fencing** or equivalent coordination.

## 5. Key Identity: Same Logical Key Across Both Tiers

An invalidation event is useless if consumers cannot reconstruct the exact cache key. Suppose a product varies by tenant, locale, and currency:

~~~text
L1 logical key:
  v4:tenant:42:locale:vi:currency:VND:product:P123

Spring Cache name:
  productDetails

Redis physical key (e.g., with Spring prefix):
  productDetails::v4:tenant:42:locale:vi:currency:VND:product:P123
~~~

Not every `RedisCacheManager` configuration uses identical prefixes or serializers. Define **one unified logical key builder**, letting provider adapters map it to physical keys. Never inspect a `@Cacheable` method string and run `DEL` against a guessed physical key.

### 5.1. Minimum Event Contract

~~~json
{
  "eventId": "b97b3f3c-9bb2-4817-ae53-6ed3a57931c5",
  "type": "ProductChanged",
  "schemaVersion": 1,
  "tenantId": "42",
  "productId": "P123",
  "aggregateRevision": 47,
  "affectedLocales": ["vi", "en"],
  "affectedCurrencies": ["VND"],
  "committedAt": "2026-12-05T02:00:00Z"
}
~~~

This is an illustrative payload. Events can carry **affected dimensions** rather than sensitive payloads. Consumers should:

1. Validate schema and tenant/entity scope.
2. Determine affected cache names and logical keys.
3. Handle revision/event ID per idempotency rules.
4. Evict or update local caches under the chosen versioning scheme.
5. Emit metrics/tracing confirming application or failure.

### 5.2. Never Assume Every Query Cache Can Be Derived from Product ID

A price change can impact:

- `productDetails:{tenant}:{product}`;
- `categoryProducts:{tenant}:{category}:{page}`;
- `search:{tenant}:{query}:{sort}:{filters}`;
- `productRecommendations:{segment}:{region}`.

There is no universal formula turning `productId` into every affected query key. Use **dependency indexes**, **cache region/epoch versioning**, short TTLs for dynamic queries, or skip caching high-cardinality combinations. A category change event may also require both **`oldCategoryId` and `newCategoryId`**.

Purging the entire cache to avoid dependency tracking invites **stampedes** and destroys hit ratios. Conversely, overly narrow eviction exposes stale views. Document exact scope and impact per cache type.

## 6. Where Should Events Originate? L2 Does Not Know When the DB Changes

Notifying L1 from the shared tier involves at least two logical choices: **what emits the change event** and **what channel distributes it to pods**.

### 6.1. Business Producer After Commit

A viable flow:

~~~text
DB transaction COMMIT
    -> committed ProductChanged event
    -> shared invalidator deletes Redis L2
    -> broadcast key/revision to L1s
~~~

Never emit "changed" events before commit, or consumers may evict and reload old prices while the transaction is still uncommitted. Still, calling a broker from an in-process post-commit callback **can drop events** if the process crashes between commit and publish.

For reliable delivery, use a **transactional outbox** (writing the DB change and outbox row in one transaction) plus a relay/CDC after commit. This closes the lost-intent window; idempotent consumers, duplicate/lag handling, and version checks are still needed.

### 6.2. Producer from Redis Key Changes

Redis **does not automatically broadcast a revision-tagged domain event to all Caffeine instances** on `DEL`. You can explicitly `PUBLISH` when the invalidator updates L2, or enable Redis **keyspace notifications** to observe commands/expirations.

Keyspace notifications cannot replace business events: messages lack tenant/revision/dependency context; offline subscribers cannot replay; configuration might be disabled; and an `expired` event does not mean the database changed. Use them for best-effort hints or monitoring where appropriate, never as a durable, complete source for consistency requirements.

### 6.3. Who Owns Confirming L2 and L1 Invalidation?

You can use a **shared invalidation service** performing L2 deletion + publish, or let independent consumers receive domain events and clear their respective tiers. Either way, specify:

- What happens if L2 delete succeeds but fan-out fails?
- What happens if the fan-out hits L1 before L2 delete finishes?
- Who retries, and does `eventId` stay stable?
- When a new pod boots, how does it avoid loading invalid snapshots?
- How do you observe partial application across the cluster?

**Never treat a single command from a writer to Redis as a "distributed transaction" across all caches.**

## 7. Redis Pub/Sub: Fast, Yet No Replay for Offline Pods

Redis Pub/Sub delivers messages to connected clients currently subscribed to a channel. With each pod maintaining its own subscription, an invalidation reaches all online pods quickly.

~~~mermaid
sequenceDiagram
    participant I as Shared invalidator
    participant R as Redis Pub/Sub
    participant A as Pod A subscriber
    participant B as Pod B subscriber
    participant C as Pod C offline
    I->>R: PUBLISH invalidations Product P123 v47
    R-->>A: Message
    R-->>B: Message
    Note over C: Disconnected, misses message
    A->>A: Evict Caffeine L1
    B->>B: Evict Caffeine L1
    Note over C: No stored history for replay
~~~

**Key properties:**

- Redis Pub/Sub offers **at-most-once delivery**: Redis does not persist messages for disconnected subscribers to replay.
- Subscribed pods receive signals fast; pods starting later or briefly disconnected miss the event.
- The subscriber count returned by `PUBLISH` reflects **active subscriptions at publish time**, **not an acknowledgment that pods evicted their caches**.
- Across 20 pods, each pod needs its own subscription/fan-out path; a listener in one pod cannot evict Caffeine inside the other 19 pods.
- Upon Redis reconnect, the app must verify subscription state and **handle the offline gap** via TTLs, versioning, reconciliation, or a durable channel.

### 7.1. When Is Pub/Sub Enough?

For **product descriptions** permitting bounded staleness alongside an independent short L1 TTL, Pub/Sub serves as a fast path while TTL acts as a **backup cap**. Dropped events expire via TTL; just account for cumulative cross-tier age and loader refill races.

For **immediately revoked permissions** or **checkout prices that must reflect commits**, a non-durable channel without strong read validation is insufficient for correctness.

### 7.2. Keyspace Notifications Are Not "Free"

Redis can emit events like `expired` or `evicted` when configured, yet these are not business event streams:

~~~text
Redis expires key K
  ≠ Database just modified K
  ≠ Every L1 received the signal
  ≠ Key K has a new revision
~~~

Do not enable notifications assuming they automatically solve L2 → L1 propagation for every domain; evaluate payload limits, operational cost, and failure semantics.

## 8. Redis Streams or Durable Brokers: Replay Helps, Fan-Out Gets Harder

A durable event log like **Redis Streams** or a suitable message broker lets offline consumers replay missed events within retention upon recovery. However, delivery topology matters deeply.

### 8.1. A Consumer Group Does Not Broadcast to All Pods

Suppose three API pods join **one consumer group** on a Redis Stream:

~~~text
Stream: cache-invalidation
Group: api-l1-invalidator
Members: pod-A, pod-B, pod-C

Event E47 -> delivered to ONE member of the group
~~~

Work-sharing consumer groups ensure **each event goes to one consumer in the group**, not every member. If only Pod A processes E47, Caffeine on B and C **is not evicted**.

To broadcast via a durable log to every L1, you typically need **per-node subscriptions/cursors** (such as a distinct consumer group per pod/instance) or a separate fan-out tier—which forces you to manage:

- Pod autoscaling and ephemeral identities;
- Retention, offsets/cursors, replay, and backlog;
- Cleanup of groups/subscribers for terminated pods;
- Duplicate events, schema errors, missing ACKs;
- Storage/traffic scaling with L1 subscriber count.

Never assume "we used Redis Streams/Kafka" equals solved fan-out. Prove that events reach **every required L1**, or have the read path verify active revisions directly.

### 8.2. Pragmatic Pattern: Durable Events + Fast Broadcast + TTL/Revision

A topology often easier to operate than per-pod durable cursors:

1. **Durable domain events** via transactional outbox or CDC.
2. A reliable consumer updates/invalidates **Redis L2** and shared **revision/epoch metadata** if used.
3. The shared invalidator broadcasts a **fast signal** to online L1s.
4. Each L1 enforces a **finite TTL**, epoch checks, or post-reconnect reconciliation for tighter freshness.

Here, the durable stream secures shared-state updates while L1 broadcast stays best-effort. Where zero staleness is allowed, enforce source/revision validation at decision reads—do not pretend Pub/Sub becomes strongly consistent merely by placing a broker upstream without changing how L1 reads.

## 9. Choosing a Delivery Guarantee from L2 to L1

| Desired Guarantee | Suitable Implementation | Accepted Limitations |
| --- | --- | --- |
| **Fast, best-effort** | Redis Pub/Sub; each pod evicts L1 by key | Events can drop during disconnects |
| **Replayable events** | Durable stream/broker, consumer replay, event ID | Needs broadcast topology or revision validation; still has lag |
| **Bounded data age** | Short L1 TTL + snapshot absolute deadline | Guarantee depends on source age tracking, other tiers, replica lag |
| **Never regress below known revision** | Local watermark/epoch + atomic publish rules | Until event arrives, pod does not know the newer revision |
| **Reads always verify active revision** | Compare version against consistent metadata store when needed | Extra network RTT/cost; metadata also needs consistency |
| **Strongly consistent transactions** | DB transaction/version/source check at decision point | Cannot rely purely on L1 hits + async events |

Select policies by **blast radius**. Display prices might tolerate a few seconds of staleness, whereas checkout price confirmation must verify against the source of truth. "L1 only caches for 5 seconds" is not equivalent to "revoke access in 0 seconds."

### 9.1. Two Freshness Measurements

- **Propagation lag:** elapsed time from DB commit until instances apply invalidation/revision updates.
- **Served stale age:** how old relative to source time/revision a returned snapshot actually is.

Consumer event ACK does not prove all responses switched versions: in-flight requests may have read stale data prior to the event and returned afterward, or an in-flight loader may refill old values.

## 10. Two Races That Break L1 Invalidation

### 10.1. Race A: Evicting L1 Before L2 Clears Stale Data

~~~mermaid
sequenceDiagram
    participant E as Event handler
    participant L as Caffeine L1
    participant R as Redis L2
    participant U as Reader
    E->>L: Evict P123 (v10)
    U->>L: GET P123 -> miss
    U->>R: GET P123
    R-->>U: v10 (L2 not evicted yet)
    U->>L: Put v10
    E->>R: DEL P123
    Note over L: v10 remains in L1 after L2 DEL
~~~

**Consequence:** even though L2 is eventually cleaned, L1 immediately refilled from the still-stale L2. Thus, active pipelines usually aim to **transition L2 before pods evict L1**. Still, this does not stop Race B.

### 10.2. Race B: Loader Read Stale Data Before Event Arrived

~~~mermaid
sequenceDiagram
    participant U as Reader
    participant L as Caffeine L1
    participant R as Redis L2
    participant E as Invalidation event
    U->>L: Miss P123
    U->>R: GET P123
    R-->>U: v10 (pre-mutation)
    Note over U: Request pauses before put
    E->>R: DEL P123 after DB commit v11
    E->>L: Invalidate P123
    U->>L: Put v10 after invalidation
    Note over L: Old value reappears in L1
~~~

This is the **read–invalidate–put race**. Even if every event reaches every pod in exact order, **it is still insufficient** unless loaders are guarded when publishing into local caches.

### 10.3. Another Mistake: Comparing Version Only Against Existing Entries

If L1 v11 is evicted and loader v10 returns, no local entry remains to compare against. A rule like `if cached == null then put(anySnapshot)` accepts v10. Preventing regression even after invalidation requires a **watermark/epoch living independently of cached entries** while old loaders remain active, or versioned keys paired with a reliable current revision.

**Never treat short TTLs as proof that races vanished.** TTL only caps stale lifetime under normal conditions; if loaders keep refilling, post-put expiration windows keep restarting.

## 11. Protecting L1 with Revisions, Epochs, and Conditional Publish

A useful invalidation message carries:

~~~text
entity = tenant:42:product:P123
minimumRevision = 47
eventId = E47
~~~

Each instance can maintain a **known minimum revision watermark** or a **local invalidation epoch** per key. Upon receiving an event, the instance updates the epoch/revision and invalidates the value. Loaders started before the event are blocked from putting stale snapshots.

### 11.1. Conceptual Protocol

~~~text
On L1 miss:
    oldEpoch = localEpoch[K]
    snapshot = loadFromL2OrSource(K)
    atomically with respect to invalidation(K):
        if localEpoch[K] != oldEpoch:
            reject snapshot / retry bounded
        else if snapshot.revision < minimumRevision[K]:
            reject snapshot / fetch newer from consistent source
        else:
            put snapshot in L1, honoring absolute freshness deadline

On event Invalidated(K, newRevision):
    atomically with respect to L1 publish(K):
        localEpoch[K]++
        minimumRevision[K] = max(minimumRevision[K], newRevision)
        invalidate L1[K]
~~~

**The key phrase is "atomically with respect to invalidation"**: if a loader checks the epoch and later performs a separate put, an event can slip between check and put. You must serialize **check + put** against **increment epoch + evict** for the same logical key inside the JVM, or use an equivalent primitive.

### 11.2. Do Not Evict Watermarks Too Early

Watermarks/epochs generally must outlive cached values and in-flight stale loaders. Deleting all per-key tracking state as soon as L1 evicts allows a slow loader to see an empty slot and refill stale data. When managing memory:

- Never grow an unbounded watermark map for every rare key.
- Define explicit lifecycles, ref-counts, or region-level epochs (*region epoch*).
- Ensure per-key tracking state is not purged while a loader holds a reference.
- Fall back to reading revisions from shared metadata whenever local state cannot be proven valid.

This is a key trade-off between **stale-fill prevention** and **memory footprint**. While L1 is bounded by `maximumSize`, an unbounded auxiliary fencing map becomes a memory leak.

### 11.3. Event-Delivered Watermarks Still Lag

If Pod A has not yet received event revision 47, it still believes minimum revision is 46. Local epochs cannot anticipate unseen mutations. For hard freshness requirements, check revisions at a sufficiently consistent metadata source or bypass L1 at decision points. **Local fencing stops races for already-observed events; it does not replace delivery guarantees.**

## 12. Spring Boot + Caffeine: Consumer Receiving Redis Pub/Sub Signals

A minimal example using Spring Data Redis to fan out from L2 to a **local Caffeine L1**. It demonstrates **exact key deletion and JVM scoping**, omitting durable replay, revision fencing, and full production hardening.

### 12.1. Local Cache and Invalidator

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Component;

record ProductSnapshot(String productId, long revision, String description) {}
record ProductInvalidated(String tenantId, String productId, long revision) {}

@Component
final class ProductL1Cache {
    private final Cache<String, ProductSnapshot> local = Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(15))
        .recordStats()
        .build();

    // Illustrative monotonic watermark; production requires bounded lifecycle
    // and synchronizing check/put with invalidation as explained in Section 11.
    private final ConcurrentHashMap<String, Long> minRevision =
        new ConcurrentHashMap<>();

    String key(String tenantId, String productId) {
        return "v4:tenant:" + tenantId + ":product:" + productId;
    }

    void invalidate(ProductInvalidated event) {
        String key = key(event.tenantId(), event.productId());
        minRevision.merge(key, event.revision(), Math::max);
        local.invalidate(key);
    }

    ProductSnapshot getIfPresent(String key) {
        ProductSnapshot value = local.getIfPresent(key);
        long min = minRevision.getOrDefault(key, 0L);
        return value != null && value.revision() >= min ? value : null;
    }
}
~~~

**Important:** this is a **teaching adapter for L1 reads and deletes to illustrate fan-out**, **not** a complete publish protocol. `minRevision.merge(...)` and `local.invalidate(...)` are two separate operations; a loader can interleave between them. `getIfPresent` also does not check versions against the database. To defeat read–invalidate–put, implement the atomic protocol in Section 11 or use versioned keys backed by reliable metadata. The watermark map here must not grow unbounded in production.

### 12.2. Each Pod Opens Its Own Pub/Sub Subscription

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.MessageListener;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.listener.ChannelTopic;
import org.springframework.data.redis.listener.RedisMessageListenerContainer;

@Configuration
class LocalInvalidationSubscription {
    @Bean
    RedisMessageListenerContainer l1InvalidationContainer(
        RedisConnectionFactory factory,
        ProductL1Cache l1,
        ObjectMapper objectMapper
    ) {
        RedisMessageListenerContainer container =
            new RedisMessageListenerContainer();
        container.setConnectionFactory(factory);

        MessageListener listener = (message, pattern) -> {
            try {
                ProductInvalidated event = objectMapper.readValue(
                    message.getBody(), ProductInvalidated.class
                );
                l1.invalidate(event);
            } catch (Exception e) {
                // Production: structured error metric / alert / recovery.
                // Never fake-ACK or silently pretend the message succeeded.
                reportInvalidationFailure(e);
            }
        };
        container.addMessageListener(
            listener, new ChannelTopic("cache:invalidation:v1")
        );
        return container;
    }
}
~~~

`reportInvalidationFailure` is an application-defined monitoring hook. Proper imports/domain wiring are needed; channel name and serializer must **match the producer**. `ObjectMapper` must support Java `record` serialization in your Jackson version. Test subscription startup/reconnect, parse errors, and multi-instance behavior.

**Behavior:** across 10 pods, **each pod runs its own container/subscription** and clears **that JVM's Caffeine cache** upon receiving events. That provides fan-out to live subscribers, **with no replay** for offline pods.

### 12.3. Producer Deletes L2 and Publishes

Conceptual Spring Cache adapter:

~~~java
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.data.redis.core.StringRedisTemplate;

final class SharedCacheInvalidator {
    private final CacheManager redisCacheManager;
    private final StringRedisTemplate redis;
    private final ObjectMapper mapper;

    void invalidate(ProductInvalidated event) throws Exception {
        String key = "v4:tenant:" + event.tenantId()
            + ":product:" + event.productId();

        Cache l2 = redisCacheManager.getCache("productDetails");
        if (l2 == null) throw new IllegalStateException("Missing L2 cache");

        l2.evict(key); // L2 first, using exact logical key/prefix.
        redis.convertAndSend(
            "cache:invalidation:v1",
            mapper.writeValueAsString(event)
        );
    }
}
~~~

This is a skeleton, not a complete class with constructors/DI/imports. `redisCacheManager` must genuinely point to Redis; Spring apps can register multiple CacheManagers. Cache name, key builder, and serializer must match the `@Cacheable` path.

**Unresolved gaps:**

1. Redis `evict` succeeds, then process crashes before `convertAndSend`: L1 receives no notice.
2. Offline pods miss Pub/Sub.
3. An in-flight loader may put stale data after invalidation.
4. Domain events could fire before DB commit if invoked at the wrong lifecycle point.

To close the **in-Redis** gap between `DEL` and `PUBLISH` for one physical key, a Lua script can execute both atomically on a Redis primary:

~~~lua
-- KEYS[1] = verified PHYSICAL Redis data key
-- ARGV[1] = invalidation channel
-- ARGV[2] = serialized event
redis.call("DEL", KEYS[1])
return redis.call("PUBLISH", ARGV[1], ARGV[2])
~~~

**Do not overclaim:** Redis atomicity does not make the DB transaction atomic with publish, does not buffer messages for offline pods, does not confirm subscribers evicted anything, and does not block stale loaders. Under Redis Cluster, respect hash-slot rules and scripting constraints; with Spring Redis Cache, resolve the exact physical key rather than guessing prefixes.

## 13. Preventing Stale-Fill in the JVM: Illustrating Local Epoch Coordination

To implement Section 11 cleanly without disconnected check-then-put steps, use a **per-key gate** synchronizing local invalidation with local publish. Below is pseudo-Java showing atomic ordering—not a production cache library:

~~~java
final class Gate {
    long epoch = 0;
    long minimumRevision = 0;
}

// Registry must return the exact same Gate object for all ops on a logical key
// and must not evict the Gate while any loader is still using it.

ProductSnapshot loadAndMaybePut(String key) {
    Gate gate = gates.getOrCreateStableGate(key);
    long observedEpoch;
    synchronized (gate) {
        observedEpoch = gate.epoch;
        ProductSnapshot existing = l1.getIfPresent(key);
        if (isAcceptable(existing, gate.minimumRevision)) return existing;
    }

    ProductSnapshot loaded = loadFromL2OrSource(key); // I/O outside lock

    synchronized (gate) {
        if (gate.epoch != observedEpoch
                || loaded.revision() < gate.minimumRevision) {
            return retryOrFailWithinDeadline(key); // never put stale copy
        }
        l1.put(key, loaded); // same critical section as invalidation
        return loaded;
    }
}

void onInvalidation(String key, long newRevision) {
    Gate gate = gates.getOrCreateStableGate(key);
    synchronized (gate) {
        gate.epoch++;
        gate.minimumRevision = Math.max(gate.minimumRevision, newRevision);
        l1.invalidate(key);
    }
}
~~~

**Race analysis:** if an event runs before the loader enters the final critical section, `epoch` increased, so the loader discards the stale result. If the loader puts first, the event enters afterward and evicts the entry. Because check/put and increment/evict synchronize on the **same Gate**, no event can slip between check and put within the JVM.

Still:

- A request that already read v10 **before the event arrived** can still return v10; this is not cross-network strong consistency.
- A request holding a reference read before the event can still finish responding afterward; strict guarantees require extra checkpoints.
- `retryOrFailWithinDeadline` is a pseudo-call; in real code, avoid unbounded recursion **inside locks**. Return a "retry" signal out of the lock and loop boundedly.
- `Gate` lifecycle, memory budgets, and every path calling local cache must be governed. Any stray `l1.put` bypassing the gate breaks the protocol.
- If snapshots lack revisions or L2 loaded from a lagging replica, add dedicated freshness policies; local epochs only track observed events.

For very large keyspaces, replace per-key gates with fixed-size **striped locks** (trading collision/serialization) or embed epoch/revision directly in cache entries using atomic CAS. Test eviction, slow loaders, key lifecycles, and contention thoroughly rather than copying pseudo-Java verbatim into production.

## 14. Cross-Tier TTL: L1 Can Stretch L2 Copy Age

Suppose Redis L2 loads snapshot v10 at 10:00:00 with a 120-second TTL. Caffeine L1 misses at 10:01:59, fetches the snapshot from Redis **with 1 second remaining**, and sets a fresh 15-second TTL:

~~~text
10:00:00 Redis loads v10, TTL = 120s.
10:01:59 Caffeine loads v10 from Redis, fresh TTL = 15s.
10:02:00 Redis v10 expires.
10:02:14 Caffeine v10 expires.
~~~

Final L1 snapshot age reaches ~**134 seconds**, despite Redis TTL 120s and Caffeine TTL 15s individually. If business rules cap copy age at 120 seconds since source read, L1 must not grant a full 15 seconds.

### 14.1. Carry an Absolute Deadline

Values can carry:

~~~json
{
  "sourceRevision": 47,
  "sourceReadAt": "2026-12-05T02:00:00Z",
  "freshUntil": "2026-12-05T02:02:00Z",
  "payload": {
    "productId": "P123",
    "description": "SSD Drive"
  }
}
~~~

When L1 loads from L2:

~~~text
remainingTtl = freshUntil - trustedNow
effectiveL1Ttl = min(configuredL1Ttl, remainingTtl)
if remainingTtl <= 0:
    treat snapshot as stale; revalidate or fail per policy
~~~

For this policy, `sourceReadAt` and `freshUntil` must come from reliable metadata preserved unchanged across tiers. Account for replication lag, clock skew, CDN/HTTP caches, and any stale-while-revalidate windows.

### 14.2. TTL Does Not Replace Fan-Out; Fan-Out Does Not Replace TTL

- **Fan-out:** shrinks stale windows when mutations are known; fast, yet can lag or drop.
- **TTL / hard deadline:** bounds copy lifetime when events fail, given loader and tier assumptions.
- **Version/epoch:** prevents regressions from out-of-order events or slow loaders.
- **Source check at decision points:** mandatory when zero staleness is tolerated even for seconds.

Do not hunt for a "magic TTL" to avoid designing events and race guards, or assume dropped events are harmless because "caches have TTLs anyway."

## 15. Offline Pods, Restarts, Rolling Deploys, and Cold Starts

Under Kubernetes/autoscaling, pod membership churns constantly. An invalidation at 09:00 can fire while Pod C is offline, restarting, or not yet subscribed.

### 15.1. New Pod Booting with Empty L1

A new pod with an empty Caffeine cache has no stale local entries to delete, yet **can still load stale values from L2** if the shared cache or replica is stale. At startup:

- Verify L2 and revision metadata connectivity/readiness as required.
- Do not populate invalid entries based on missed events.
- Enforce bounded warm-up strategies so deployments do not trigger miss storms.
- Ensure loaders share identical key schemas/versions with existing pods.

### 15.2. Existing Pod Temporarily Disconnects and Reconnects

A pod holding v10 in L1 loses its subscription while v11 is published. On reconnect, Pub/Sub **will not replay v11**. Options:

1. **Invalidate all of L1 upon detecting a broken subscription or reconnect**, accepting controlled cold misses.
2. Reconcile **revision/epoch metadata** from a trusted source before serving affected keys.
3. Use a durable log/cursor to replay missed events if the topology supports it.
4. Rely on short L1 TTLs as a backup when contracts tolerate that staleness window.

If clearing all of L1 on reconnect, prevent hundreds of pods cold-missing simultaneously into a **cache stampede**. Use bounded loaders, Caffeine single-flight, Redis L2, and selective warm-up.

### 15.3. Rolling Deployments with Mixed Schema/Key Versions

A `ProductChanged v1` event may fire while some pods run old code. Ensure:

- Event schema versioning and backward-compatible consumers.
- Versioned prefixes/versions for cache key/value serialization.
- Clean cutover across cache namespaces during deploys/rollbacks.
- Overly broad purge patterns in old consumers do not wipe new keys.

A **domain event with revision 47** differs from **`schemaVersion 2`**. `schemaVersion` describes message format; aggregate revision tracks product state sequence.

## 16. Dampening Stampedes After Broad Invalidation

Suppose a regional catalog update deletes 40,000 Redis keys while all L1s receive events and evict simultaneously. A "correct" invalidation can slam the entire cluster onto the database.

### 16.1. Protective Controls

| Risk | Mitigation | Limitation |
| --- | --- | --- |
| 1,000 requests miss one hot key together | Per-JVM Caffeine single-flight; L2 miss coordination if needed | Does not guarantee fresh snapshots if events arrive mid-load |
| Many keys expire/invalidate simultaneously | Jitter within freshness budget; paced chunk/batch invalidation | Must not delay past business deadlines |
| Multiple pods load same Redis miss | Per-key lease, bounded wait/recheck, concurrency caps | Redis lease is not a source transaction |
| DB overloaded on cold start | Bulkhead, circuit breaker, timeouts, retry budgets, selective prewarm | Fail/fallback when out of capacity; never retry infinitely |
| Query cache cannot be selectively evicted | Region versions, TTL/epoch, or skip long-tail queries | Versioned namespaces increase memory/key counts |
| Duplicate events | Idempotent invalidation; dedupe where needed | Repeated evictions cause extra misses |

### 16.2. Do Not Treat Locks as Proof of Cache Correctness

Redis distributed locks cut duplicate loaders; they do not block database writers from committing changes while a loader holds a lease. If a loader read v10 before v11 arrived, it can still put v10 after releasing the lease. Separate version/freshness checks are mandatory.

### 16.3. Redis L2 Eviction Does Not Require Purging L1

If Redis drops a key under memory pressure while L1 still holds a valid copy within business deadlines, keeping L1 is beneficial: requests hit locally instead of missing. Never fan out "Redis evicted for capacity" as if it were a mutation event. Separate **correctness invalidation** from **capacity eviction** in both metrics and policy.

## 17. Measuring Propagation Effectiveness with Observability

| Metric | What to Track |
| --- | --- |
| `invalidation_events_published_total` | How many events are emitted per data type? |
| `invalidation_events_received_total` by pod/zone | Which pods receive events; any offline gaps? |
| `l1_invalidation_applied_total` / errors | How many events each instance's Caffeine actually applied? |
| `l2_eviction_applied_total` / errors | Did Redis execute shared invalidation? |
| Commit → L2 evict p95/p99 | Latency to update shared cache state |
| Commit → L1 applied/observed p95/p99 | Are any pods lagging on staleness? |
| L1/L2 hit ratio and source QPS | Does fan-out cause abnormal misses or DB spikes? |
| Cache value revision vs. source revision | Are stale snapshots still served post-commit? |
| L1 stale-fill prevented/rejected | Did local epoch/version guards block old loaders? |
| Pub/Sub reconnects, subscriber lag, replay backlog | Which pods risk missing invalidations? |
| Redis memory/eviction, Caffeine heap/GC | Are metadata/revision costs and cache sizes controlled? |
| Loader concurrency, p95/p99 API latency | Do broad invalidations trigger stampedes? |

**"Sent" is not "applied."** Redis `PUBLISH` returns subscriber count, not delivery ACKs. Even `l1_invalidation_applied_total` does not prove in-flight responses stopped returning old data; sample and compare observed revisions.

### 17.1. Avoid High-Cardinality Labels and Sensitive Data

Never attach raw `productId`, `userId`, cache keys, or `eventId` to Prometheus labels on every call. Use cache name, event type, shard, zone, provider, and deployment version. For per-entity troubleshooting traces/logs, sample, restrict access, and strip secrets.

### 17.2. Illustrative SLO and Measurement Conditions

Example for product descriptions:

> After DB commit, 99.9% of invalidations apply to Redis within 2 seconds; at least 99% of display requests after 15 seconds do not receive a revision lower than the committed revision, under the defined measurement method.

Numbers are **illustrative only** and must reflect business contracts. If the rule is "no request may ever use a revoked permission post-commit," percentile SLOs are inadequate—verify directly against a consistent source at authorization points.

## 18. Fault-Oriented Testing: Do Not Test Only One Pod

### Test A — Normal Update Across Three Pods

~~~text
Given:
  Database, Redis L2, Caffeine L1 A/B/C all hold product P123 revision 10.
When:
  Writer commits revision 11.
  Shared invalidator evicts Redis and publishes event 11.
Then:
  Each L1 receives the event or detects revision 11 per protocol.
  Requests after each pod applies no longer receive v10 from L1
  within defined guarantee bounds.
~~~

Testing only whether Redis lost the key skips the core **L2 → L1** requirement.

### Test B — One Pod Unsubscribed During Event

~~~text
1. Warm L1 A/B/C at v10.
2. Disconnect Pod C's subscription.
3. Commit v11, evict Redis, broadcast.
4. Verify A/B apply; C has no Pub/Sub history to replay.
5. Reconnect C; verify recovery via TTL, clear-on-reconnect,
   durable replay, or epoch validation.
6. Measure how long C could serve v10 without hiding the gap.
~~~

### Test C — Read–Invalidate–Put Race

~~~text
1. Reader A misses L1 and fetches v10 from L2.
2. Pause Reader A before Caffeine put using a latch.
3. Writer commits v11; Redis evicts; Pod A receives invalidation v11.
4. Release Reader A.
5. Assert: v10 loader is rejected by local epoch/revision guard
   when contract forbids stale fills.
~~~

Tests must assert **final cache entries and observed responses**, not just `invalidate()` call counts. Random sleeps cannot reliably trigger races; use latches/barriers or fault injection.

### Test D — Misconfigured Consumer Group Fan-Out

~~~text
1. Three pods read the same stream in one consumer group.
2. Emit event E11.
3. Observe only one member handles E11 due to work-sharing semantics.
4. Query L1 on the other two pods.
5. Fix broadcast topology or add revision validation,
   then repeat test.
~~~

### Test E — L1 Loads Nearly Expired L2 Snapshot

~~~text
1. Redis loads v10 with 120s hard deadline from sourceReadAt.
2. Near 120s, Caffeine L1 misses and receives snapshot v10.
3. Verify L1 does not grant a fresh 15s extending past freshUntil.
4. Verify behavior when remainingTtl <= 0.
~~~

### Test F — Broad Invalidation and Hot Key

~~~text
1. 10 pods hold the same hot key set.
2. Evict 10,000 keys from a simulated business event.
3. Fire 1,000 concurrent requests at one key.
4. Measure single-flight, Redis misses, source loaders, DB QPS, and p99.
5. Verify bounded loading/backoff/jitter prevents source storms.
~~~

## 19. Lab Exercise: Completing L2 → L1 Invalidation in Spring Boot

Assumed system:

- **8 Spring Boot pods**, each using Caffeine L1 for catalog data.
- **Shared Redis L2**, PostgreSQL as source of truth.
- Default L1 TTL 15s; Redis L2 TTL 120s.
- Cache keys include tenant, product, locale, currency, and schema version as needed.
- High read QPS on hot keys; campaign price changes at 09:00.
- **Display** prices allow a brief lag; **checkout** prices must verify at transaction time.

### Task 1 — Draw Exact Data Flows

Draw two flows:

1. **Read path:** request → Caffeine L1 → Redis L2 → DB, showing L1 hit, L2 hit, and double miss.
2. **Update path:** DB transaction commit → outbox/event → L2 invalidator → broadcast/revision → all L1s.

Mark where stale reads occur before events arrive, where requests reload stale L2 after L1 eviction, and where old loaders put after events.

### Task 2 — Choose Fan-Out Topology

Build a comparison table:

| Approach | Replay for Offline Pods? | Guaranteed Delivery to All L1s? | Extra Costs / Guarantees Needed |
| --- | --- | --- | --- |
| Per-pod Redis Pub/Sub | No | Only live connected subscribers on successful delivery | TTL / reconnect invalidation / versioning |
| Redis Streams single shared group | Replay within group | **No**, members split work | Broadcast topology or revision validation |
| Durable stream per-node cursor/group | Per retention & config | Possible if per-node subscriptions managed cleanly | Pod lifecycle, backlog, dedupe, cleanup |
| Durable domain event + L2 revision + L1 Pub/Sub | Domain event part durable | L1 Pub/Sub still best-effort | Revision check/reconcile + TTL |
| No L1 on sensitive paths | No L1 fan-out needed | No local copies to clear | Higher RTT / source load |

### Task 3 — Handle Keys and Revisions

1. Define one shared logical key function for readers and invalidators.
2. Verify physical key/prefix in `RedisCacheManager` instead of guessing.
3. Events include `eventId`, `tenantId`, `productId`, `aggregateRevision`, and affected dimensions.
4. Define **atomic** epoch check + local put vs. epoch++ + invalidate.
5. Handle out-of-order/duplicate events; never put lower revisions.
6. Design bounded-memory watermark/epoch cleanup without dropping state for in-flight loaders.

### Task 4 — Prove Correctness via Real Faults

Test six scenarios:

- L2 `DEL` succeeded, yet Pod C missed Pub/Sub.
- L1 evicted before L2 cleared stale copy.
- Loader read v10 from L2, v11 event arrived, loader put v10 late.
- Redis key TTL expired without a business update event.
- Rolling deploy mixing pods with old and new key schemas.
- Clearing all L1s simultaneously causes multi-pod DB cold misses.

Measure commit-to-L1 apply, served revision, L1/L2 hit ratios, Redis memory, JVM heap, DB QPS, loader concurrency, and p95/p99.

### Self-Check Questions

1. Why doesn't a successful Redis L2 delete prove all Caffeine L1s are cleared?
2. What is the difference between a Redis key expiring via TTL and a post-commit `ProductPriceChanged` event?
3. Why is the subscriber count returned by `PUBLISH` not confirmation that every pod evicted?
4. Why does a single Redis Streams consumer group deliver events to one member instead of all L1s?
5. If a pod is offline during Pub/Sub delivery, what mechanisms stop it from serving stale L1 after reconnecting?
6. Why doesn't "evict L2 first, then evict L1" eliminate the read–invalidate–put race?
7. Why is comparing against existing L1 values insufficient once an entry has been evicted?
8. Which races does local epoch/watermark stop, and why does it **not** cover unreceived events?
9. Do L1 15s and L2 120s TTLs guarantee a max snapshot age of 120s?
10. Why can't a product update event trivially derive every affected search key?
11. Why can clearing all of L1 on reconnect trigger a stampede, and what limits are needed?
12. For checkout pricing or revoked permissions, why can't async events and TTL provide strong consistency?

**Completion criteria:** you can design **invalidation propagation from shared Redis L2 to every required Caffeine L1**, know whether channels/topologies broadcast or load-balance, handle offline pods and late events, block stale-fill after invalidation, preserve freshness deadlines across tiers, and validate outcomes using revisions, propagation lag, p99, and Redis/DB QPS. That is the foundation for fast, accurate, fresh, and capacity-controlled multilevel caching in **DATA_CACHING**.
