# Event-Driven Cache Invalidation on Business Changes

## 1. Why Invalidate Caches When Business State Changes?

In the **Invalidation** chapter of the **DATA_CACHING** module, we address a core question: **when source data has changed, how does the system stop serving cache copies that are no longer valid?**

Suppose product `P123` costs 500,000 VND, cached in Redis with a 10-minute TTL and in Caffeine across eight application instances with a 30-second TTL. At 09:00, an administrator publishes a new price of 450,000 VND. If you only wait for TTL, some users will still see the old price. If you delete only the Redis key without clearing Caffeine copies, some instances still serve the old price. If you emit the event before the database transaction commits, a consumer may read back the old price and put it into the cache.

**Event-driven invalidation** uses a confirmed business-change signal to **delete, invalidate, or replace** affected copies. It complements TTLs, eviction, cache keys, and loading strategies; it does not by itself turn a cache into a strongly consistent system.

This lesson enables you to:

1. Determine **which business events** invalidate **which cache keys**.
2. Distinguish **evict, update/refresh, versioned keys**, and cases requiring direct reads from the source of truth.
3. Align event emission with **transaction commit**, understand the limits of post-commit callbacks, and apply the **transactional outbox** when reliable delivery is needed.
4. Propagate invalidation to **Caffeine L1, Redis L2, and HTTP/CDN layers** where applicable.
5. Identify races between read–fill and source updates, as well as delayed, duplicate, or lost events.
6. Implement Java/Spring Cache examples, measure propagation lag, and test failure scenarios.

The overarching goal of DATA_CACHING is **reducing latency and data-source load while controlling correctness, freshness, and capacity**. Event-driven invalidation narrows the window during which stale data is served, but requires an explicit contract about what the system actually guarantees.

## 2. Comparing Event-Driven Invalidation With TTL and Eviction

| Mechanism | What Triggers It? | Goal | What Must Not Be Inferred |
| --- | --- | --- | --- |
| **TTL/expiration** | Configured validity period elapsed | Stop reusing a copy past its deadline | That the source did not change during the TTL |
| **Capacity eviction** | Cache full; policy picks entry to drop | Bound memory / working set | That the evicted item was wrong or stale |
| **Explicit invalidation** | Signal or command invalidating an entry | Stop serving a copy that may be wrong | That every tier received the command instantaneously |
| **Event-driven invalidation** | Post-commit business change event | Broadcast invalidation needs to relevant components | That consumers always receive, order, or run race-free |
| **Cache refresh/update** | Proactively loading or writing new version | Reduce misses and stale exposure | That fresh writes are automatically safe from old overwrites |
| **Versioned key** | Key carries data or logic version/revision | Avoid reusing copies from another version | That readers automatically know the new version without a trusted channel |

**TTL is a fallback boundary**, not a business signal. **An event is a change signal**, not an expiration limit. For read-heavy, rarely updated data, a relatively long TTL combined with timely invalidation can reduce database load better than a very short TTL; the choice still depends on allowed staleness and event reliability.

### Timeline Example

~~~text
08:55  Cache stores product:P123, revision 10, TTL 10 minutes.
09:00  DB transaction updates price and commits revision 11.
09:00  ProductPriceChanged(tenant=42, product=P123, revision=11).
09:00  Consumer deletes product:P123 across relevant caches.
09:00  Next request misses and loads revision 11.
09:05  Time when revision 10 would have expired naturally without invalidation.
~~~

The ideal flow above **does not yet address** slow consumers, network errors, multi-JVM Caffeine caches, requests that already read revision 10 before commit, or reads from lagging replicas. Those scenarios are the heart of the design.

## 3. From Business Events to Affected Cache Keys

Not every event requires deleting every cache. The right approach is modeling dependencies across **source of truth, changes, cache values, and keys**.

### 3.1. Catalog Domain Examples

| Committed Event | What Actually Changed | Caches Likely Needing Invalidation | Scope Conditions |
| --- | --- | --- | --- |
| `ProductDescriptionChanged` | Product name, description | Product detail, search results showing name, category page caches | Tenant, locale, product, affected queries |
| `ProductPriceChanged` | Active price or price schedule | Display price, tiered pricing, price-sorted lists | Tenant, currency, price segment, effective window |
| `ProductCategoryChanged` | Category membership | Detail, category lists, product counts | Old **and** new categories, tenant |
| `ProductUnpublished` | Visibility status | Public detail, lists, search results, public CDN responses | Channels/locales that included the product |
| `InventoryAdjusted` | Available quantity | Stock display cards if caching is allowed | SKU, warehouse, shipping region |
| `UserPermissionRevoked` | Access rights | Caches making permission decisions or permission-dependent content | User, role, tenant, effective time; may need immediate source check |

**Do not delete more than necessary without reason**, because full-cache purges slash hit ratios and can trigger cache stampedes. Neither delete too little: a price update can affect both detail pages and price-sorted lists, not only `product:{id}`.

### 3.2. Dependency Mapping

~~~mermaid
flowchart LR
    D["Product P123 in database"] --> E["ProductPriceChanged"]
    E --> P["product-price:tenant:42:P123"]
    E --> S["search:tenant:42:price-sort:*"]
    E --> C["category:tenant:42:*"]
    E --> H["HTTP/CDN responses containing price"]
    P --> L["Caffeine L1 + Redis L2"]
    S --> L
    C --> L
~~~

This diagram illustrates an impact model, **not wildcard deletion commands in production Redis**. Key names here show dependencies; actual keys also carry schema versions, locales, currencies, and access partitions per contract.

### 3.3. Many Cache Keys Cannot Be Derived Directly From One Entity

Product details typically have keys deterministic from `productId`. Conversely, one product can appear in thousands of distinct **query-result caches**:

~~~text
search:q=ssd:sort=priceAsc:page=0:locale=vi
search:q=ssd:sort=ratingDesc:page=2:locale=vi
category:storage:page=0:sort=popular
...
~~~

A `ProductPriceChanged` event does not inherently know every query the product participates in. Strategies include:

1. **Narrow cache scope:** cache only popular queries, use shorter TTLs for dynamic queries; avoid trying to invalidate infinite combinations individually.
2. **Dependency/reverse index:** record which query keys depend on an entity, then evict related keys. Added costs include storing/maintaining the index, cleaning expired/evicted keys, and preventing stale index garbage.
3. **Domain version/epoch:** query keys embed a catalog, category, or data-group revision. Bumping the revision creates a new namespace; old queries expire via TTL and are cleaned later.
4. **Region-level invalidation:** clear a cache group when events are rare, miss cost is acceptable, and partitioning is clean.
5. **Accept bounded staleness:** TTL serves as fallback when complete dependency tracking is infeasible; suits display data tolerating delay.

**Trade-off:** catalog-wide versioned keys are easy to manage yet a small edit can cause massive misses. Exact dependency indexes save misses but are harder to operate. Choose based on scale and correctness requirements.

## 4. Events Must Anchor to Committed Changes

### 4.1. Mistake: Publishing Before the Transaction Succeeds

~~~mermaid
sequenceDiagram
    participant W as Write service
    participant D as Database
    participant B as Event consumer
    participant C as Cache
    W->>D: UPDATE product (uncommitted)
    W->>B: ProductPriceChanged (emitted early)
    B->>C: Evict key
    B->>D: Re-read product
    D-->>B: Old committed price
    B->>C: Put old price back
    W->>D: COMMIT new price
    Note over C: Cache may retain old price
~~~

If the transaction rolls back, an early event describes a change that **never actually happened**. Therefore, cache invalidation events should represent **committed business changes**.

However, simply moving the publish call after commit in code leaves a gap: the database commits and the process crashes **before sending the event**, leaving the event unemitted.

### 4.2. Three Emission Approaches and Their Reliability

| Approach | Strength | Gap / Risk |
| --- | --- | --- |
| Call broker directly inside DB transaction | Simple code, early send | Event may be received before commit; DB rolls back yet event persists |
| `AFTER_COMMIT` callback, e.g., `@TransactionalEventListener` | Event runs only after commit in normal execution | Process crash post-commit or callback failure loses the event; no cross-system durability |
| **Transactional outbox** | Writes business change and outbox row in **same DB transaction**, then relays | Needs relay/CDC worker, retries, idempotency, monitoring; can still duplicate or lag |
| CDC from transaction log | Captures committed changes from durable change stream | Requires CDC ops, mapping row changes to business events; transaction ordering/scope must be understood |

`@TransactionalEventListener(phase = AFTER_COMMIT)` works well for internal reactions that can tolerate lost events or have corrective mechanisms. If important change notifications **must not be missed**, an outbox or durable CDC mechanism is worth considering.

### 4.3. Transactional Outbox Conceptually

~~~mermaid
sequenceDiagram
    participant W as Write service
    participant D as Database
    participant O as Outbox table
    participant R as Outbox relay
    participant B as Broker
    participant C as Cache consumer
    W->>D: Begin transaction
    W->>D: Update product, revision 11
    W->>O: Insert ProductPriceChanged revision 11
    W->>D: Commit both change and outbox
    R->>O: Read unpublished events
    R->>B: Publish event
    B->>C: Deliver
    C->>C: Invalidate related keys
    C-->>B: Acknowledge per broker mechanics
    R->>O: Mark published per relay mechanics
~~~

Both writes (**product + outbox**) occur in the **same database transaction**, avoiding a "DB committed without an outbox record" state when transactions and constraints are properly implemented. The relay can crash after publishing an event before marking it sent, causing **duplicate** delivery; consumers must be idempotent.

Outbox does not promise instant arrival: when relay/broker/consumer backlogs grow, stale data can continue being served during the lag. Configure timeouts, retry/backoff, dead-letter handling, backlog alerts, and fallback TTLs when business rules permit.

## 5. Designing Event Contracts With Enough Data to Invalidate Properly

A minimal event might look like:

~~~json
{
  "eventId": "a96d2acb-2fb3-41bd-98b1-5b970fb3e2f4",
  "eventType": "ProductPriceChanged",
  "schemaVersion": 2,
  "aggregateType": "Product",
  "aggregateId": "P123",
  "tenantId": "42",
  "aggregateRevision": 11,
  "occurredAt": "2026-12-05T02:00:00Z",
  "affectedPriceSegments": ["retail", "vip"],
  "affectedCurrencies": ["VND"],
  "traceId": "tr-42-123"
}
~~~

This example is illustrative, not a fixed schema for every domain. Select fields based on what consumers need to locate keys, enforce scope, and handle versions.

| Field | Purpose | Notes |
| --- | --- | --- |
| `eventId` | Deduplication and delivery tracing | Needs stable ID across retries |
| `eventType` | Select appropriate invalidation rule | Distinguish description edit, price change, publish status, permissions |
| `schemaVersion` | Evolve event contract across deployments | Consumers need compatibility/rollback handling |
| `aggregateId`, `tenantId` | Identify entity and key scope | Never trust arbitrary client-supplied tenant |
| `aggregateRevision` | Recognize change ordering for same entity | Needs monotonically increasing revision from trusted source |
| `occurredAt` | Latency measurement, time correlation | Producer clocks can skew; do not substitute for revision |
| `affected...` | Narrow target key set to delete | Include only genuinely needed data; bound PII and cardinality |
| `traceId` | Correlate logs/metrics across producer and consumer | Do not use as cache key or unique change ID |

**Prefer passing invalidation targets over full sensitive payloads** when consumers only need to delete keys. Events carrying new values suit **cache-update** strategies, but then demand stricter version ordering, validation, and data-privacy protections.

### Relationship Changes Need Old + New

If a product moves from category **A** to **B**, consumers may have to delete both:

~~~text
category:A:page:...
category:B:page:...
product:P123
search:... (affected queries)
~~~

Passing only the new category B can miss cached lists for A. Include `oldCategoryId` and `newCategoryId` from the transaction in the event, or use suitable region-level versioning. Event contracts must reflect **changed dependencies**, not only final state.

## 6. Choosing the Consumer Action Upon Receiving an Event

There are three main options, with different consequences:

| Action | Processing Flow | Strengths | Limitations |
| --- | --- | --- | --- |
| **Evict/delete** | Delete key; next request misses and reloads | Simple; avoids copying full payload in event | Cold misses, stampedes, and stale-fill races |
| **Refresh/update** | Reload or write new snapshot | Fewer post-update misses; fresh data ready | Must block out-of-order overwrites and verify source committed |
| **Versioned key/epoch** | Change revision in key or namespace | Prevents new requests from using old-version copies | Requires fetching new revision from trusted source/channel; old keys consume space until expiry/cleanup |

Not every event should update every copy. When new values cannot be determined safely from the event, **evict first, load on demand** is usually simpler. For very hot keys, evict and prewarm the new version in a controlled way, or publish revisioned snapshots.

### 6.1. Evicting the Exact Matching Cache Key

Suppose Spring Cache uses:

~~~java
@Cacheable(
    cacheNames = "productDetails",
    key = "'v4:tenant:' + #tenantId + ':product:' + #productId"
)
public ProductSnapshot findProduct(String tenantId, String productId) {
    return repository.loadSnapshot(tenantId, productId);
}
~~~

The corresponding logical key is:

~~~text
v4:tenant:42:product:P123
~~~

Consumers must compute **the exact same logical key**. With Spring Data Redis, the cache name may prefix the physical Redis key; a raw `DEL v4:tenant:42:product:P123` **is not guaranteed to delete** the actual entry `productDetails::v4:tenant:42:product:P123`. The safe path is deleting via **the same `CacheManager`/Cache API** configured with matching key generators and prefixes, or via a unified adapter explicitly aware of physical keys.

Never run broad pattern deletes on production Redis just because you do not know the actual keys; distinguish prefixes, namespace versions, and tenants.

## 7. Multi-Tier Invalidation: Deleting Redis Does Not Mean Every Instance Cleared

A common read path:

~~~text
Client / CDN
    |
    v
API instance #1 → Caffeine L1 #1
API instance #2 → Caffeine L1 #2
API instance #3 → Caffeine L1 #3
                    |
                    v
                Redis L2
                    |
                    v
              Database (source)
~~~

Redis is a shared cache; Caffeine lives **in each JVM's heap**. Deleting a Redis entry does not remove equivalent objects held across multiple Caffeine caches. Instances that do not receive the event discard old copies only on TTL/eviction or via another revision-check mechanism.

### 7.1. Two Propagation Options

**Option A — Fan out to every instance needing L1 deletion:**

1. Broker delivers event to a shared invalidation handler to clear Redis L2.
2. Each instance with L1 must receive a copy of the signal and delete its local key.
3. Measure how many instances applied it, handle offline instances, and keep a short L1 TTL as fallback.

A **work-sharing consumer group** across instances sends each event to only **one** instance in the group; that is insufficient to clear L1 across **all** instances. Broadcasting requires an appropriate topology (pub/sub, independent per-node subscriptions/groups, or version polling) while understanding disconnected-node limitations.

**Option B — Use version/revision to validate local copies:**

1. L1 values carry a revision while a trusted metadata store tracks the effective revision.
2. On read, validate the local copy per policy; use it only if its revision is not older than required.
3. Events update the watermark/revision; short TTLs bound staleness if signals lag.

Option B adds revision-check overhead or requires a properly updated revision store; if metadata also sits in L1 and goes stale, it **does not solve** lost events.

### 7.2. CDNs and Browsers Can Also Hold Old Copies

An HTTP response cached at a CDN exists outside Redis and Caffeine. A Redis delete event does not alter previously issued HTTP TTLs. For publish status changes or sensitive information, review:

- Versioned/content-hashed URLs for immutable assets.
- CDN purge/tag invalidation per provider capabilities.
- Proper HTTP `Cache-Control`, `Vary`, and scoped revalidation.
- Never share HTTP caches for personalized or sensitive responses without safe policies.

**Always map every tier serving requests.** Missing one tier leaves backend logs claiming "invalidation succeeded" while users still receive stale data.

## 8. The Hardest Race: Loader Restores Old Copy After Cache Deletion

Call this the **read–invalidate–put** race:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant D as Database
    participant W as Writer B
    participant C as Redis/Caffeine
    A->>C: GET P123 -> miss
    A->>D: Read P123
    D-->>A: revision 10 (read before commit)
    W->>D: Commit revision 11
    W->>C: DEL P123
    Note over C: Key deleted right on time
    A->>C: PUT revision 10 with fresh TTL
    Note over C: Old copy reappears
~~~

`DEL` **does not** stop request A from writing revision 10 afterward. Even if every consumer receives events exactly once, this race still occurs. With a 300-second Redis TTL, refilling stale data can extend the stale window unexpectedly.

### 8.1. Ways to Mitigate or Prevent the Race

1. **Time-bounding:** short TTLs shrink the fallback stale window but do not prove immediate post-commit correctness.
2. **Versioned keys:** requests must obtain the active revision (e.g., `product:P123:rev:11`) before building keys; a revision-10 loader cannot write into the revision-11 key. **Condition:** the revision source must not be stale beyond requirements.
3. **Revision watermark/fencing:** after commit, maintain a **minimum acceptable revision** for the entity. When a loader attempts to publish, an atomic operation at the store rejects snapshots below the watermark and prevents old writes from slipping between check and store.
4. **Store-level version comparison:** prevent older revisions from overwriting newer revisions already in cache. If the key is absent after `DEL`, "comparing against current value" alone is insufficient; pair with watermarks or revisioned namespaces.
5. **Entity-level serialization/invalidation:** coordinate load and update operations per key where needed. Local locks protect only one JVM; distributed locks must also address lease expiry and stale writers.
6. **Re-read source at decision points:** for checkout pricing, balances, revoked permissions, or inventory, never rely on async invalidation to enforce transactional invariants.

**Core lesson:** deleting a key and controlling **who is allowed to write back to that key** are two separate problems.

### 8.2. Atomic Watermark-Checked Sketch

~~~text
Writer after commit:
    publish/record minimumRevision[P123] = 11
    invalidate cached P123

Loader that read snapshot revision = 10:
    attempt publish P123 with revision 10
    atomic check: 10 < minimumRevision[P123] => reject
    reload from an adequately consistent source

Loader that read snapshot revision = 11:
    atomic check: 11 >= minimumRevision[P123] => may publish
    atomic compare with any newer value before replacing
~~~

This is a **design protocol**, not a drop-in Redis pseudo-transaction. Watermark updates, invalidation, and conditional writes must have proven ordering/atomicity in your actual system; late events still leave a window before the watermark arrives. If reading from a lagging replica, loaders should retry/read primary or enforce version checks so stale copies are not published.

## 9. Events Can Be Delayed, Duplicated, Lost, or Out of Order

Event delivery systems vary in semantics; never assume every broker provides "exactly once to every node."

| Scenario | Example | Design Response |
| --- | --- | --- |
| **Duplicate** | Relay sends event, crashes before marking sent, resends | Idempotent consumer; dedup by event ID or safe repeated execution |
| **Out-of-order** | Revision 12 arrives before revision 11 | Compare revisions; never regress values or watermarks |
| **Delay** | Broker backlog of 20 seconds | Measure commit → apply, TTL/freshness budget, or source checks |
| **Lost signal** | Subscriber offline on non-durable pub/sub | Durable subscription/replay, periodic reconciliation, fallback TTL |
| **Poison event** | Schema-invalid payload repeatedly fails consumer | Validate, DLQ/quarantine, alert; never silently ack and drop |
| **Partial fanout** | Redis evicted, 3 of 8 pods missed notice | Track L1/L2 separately, retry/broadcast, version or local TTL |
| **Old writer publishes late** | Revision-10 loader completes after event 11 | Fencing/conditional publish or versioned keys |

### 9.1. True Idempotency

For events that only **evict a key**, calling evict twice is usually safe for content (though it causes extra misses). For events carrying new values, two out-of-order events can regress cache from revision 12 back to 11.

~~~text
on ProductChanged(event):
    validate schema, tenant and aggregate scope
    if update-cache mode:
        publish only when incoming revision is acceptable
    else if eviction mode:
        evict all affected logical keys
    record outcome for retry/observability
~~~

Never skip an event merely because `eventId` was seen before if the earlier attempt **did not succeed across all tiers**. Tie deduplication to a clearly defined completion state, or keep operations idempotent so retries are safe.

### 9.2. Redis Pub/Sub, Streams, and Message Brokers

- **Redis Pub/Sub** suits fast signaling to connected subscribers, yet does not persist for offline consumers to replay; using it for L1 invalidation requires recovery when disconnected.
- **Redis Streams** offers a log and configurable consumption/ACK semantics supporting replay and reprocessing; retention, consumer groups, pending messages, and ordering require explicit operations.
- **Kafka/RabbitMQ or other brokers** provide their own durable delivery/ACK models; you still must design retries, idempotency, partition ordering, and fanout to all L1 instances.

**Do not confuse consumer groups with broadcast:** in a shared consumer group, each event typically goes to **one** group member, not every API instance. If the goal is clearing Caffeine on every instance, the delivery topology must reflect that.

## 10. Java/Spring Example: Writing Business State and Outbox in One Transaction

The example assumes a Spring Boot service using JPA with pre-defined repositories and an outbox table. Types such as `ProductEntity` and `OutboxEvent` are illustrative domain types.

~~~java
import java.time.Instant;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class ProductCommandService {
    private final ProductRepository products;
    private final OutboxRepository outbox;

    ProductCommandService(ProductRepository products, OutboxRepository outbox) {
        this.products = products;
        this.outbox = outbox;
    }

    @Transactional
    public void changePrice(
        String tenantId, String productId, Money newPrice
    ) {
        ProductEntity product =
            products.findForUpdate(tenantId, productId).orElseThrow();

        product.changePrice(newPrice);
        products.flush(); // New revision/version must be reliably resolved.

        outbox.save(new OutboxEvent(
            UUID.randomUUID().toString(),
            "ProductPriceChanged",
            tenantId,
            productId,
            product.getRevision(),
            Instant.now()
        ));
        // Transaction commits both product update and outbox event.
    }
}
~~~

**Example constraints:** `findForUpdate` must provide appropriate concurrency control per your application model; `flush` sends SQL into the transaction, **not a commit**. With JPA `@Version`, ensure the version has incremented and is observed properly for your provider. In real systems, events need stable payload/serialization schemas and outbox constraints, not just a Java object auto-sent to a broker.

A separate outbox relay reads unpublished rows and sends messages to the broker **after transaction commit**, with retries and duplicate protection. The relay must not mark rows complete before broker publish confirmation per contract. If it crashes mid-way, duplicates can occur and consumers must tolerate them.

### 10.1. Minimal Outbox Table Example

~~~sql
CREATE TABLE outbox_events (
    event_id          VARCHAR(64) PRIMARY KEY,
    aggregate_type    VARCHAR(100) NOT NULL,
    aggregate_id      VARCHAR(128) NOT NULL,
    tenant_id         VARCHAR(128) NOT NULL,
    aggregate_revision BIGINT NOT NULL,
    event_type        VARCHAR(128) NOT NULL,
    payload_json      TEXT NOT NULL,
    created_at        TIMESTAMP NOT NULL,
    published_at      TIMESTAMP NULL
);
~~~

This DDL is illustrative and omits indexes, batch claiming, retry states, partitioning, security, and retention. Production implementations must handle concurrent relays, retry/backoff, outbox backlog, and scheduled cleanup of published events.

### 10.2. When Is a Post-Commit Callback Enough?

For small **in-process** cache updates where missed notices are compensated by short TTLs, a listener like:

~~~java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void on(ProductPriceChanged event) {
    localInvalidator.evict(event);
}
~~~

can be helpful. However, an `AFTER_COMMIT` callback **does not** guarantee durable broker delivery: the process may crash after DB commit before or during callback execution. Never assume transactional resources remain writable after commit; if new DB writes are needed, start an appropriate new transaction.

For reliable multi-service flows, outbox/CDC closes the gap of "DB committed without recording intent to emit an event."

## 11. Spring Cache Consumer: Deleting the Right Cache Namespace Across L1/L2

Suppose the application configures two `CacheManager` beans: `localCacheManager` backed by Caffeine and `sharedCacheManager` backed by Redis. A consumer can use the Cache API directly to evict logical keys:

~~~java
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;

@Component
class ProductInvalidationHandler {
    private final CacheManager local;
    private final CacheManager shared;

    ProductInvalidationHandler(
        @Qualifier("localCacheManager") CacheManager local,
        @Qualifier("sharedCacheManager") CacheManager shared
    ) {
        this.local = local;
        this.shared = shared;
    }

    void onProductChanged(ProductChanged event) {
        String key = "v4:tenant:" + event.tenantId()
            + ":product:" + event.productId();

        evict(local, "productDetails", key);
        evict(shared, "productDetails", key);
    }

    private static void evict(CacheManager manager, String cacheName, String key) {
        Cache cache = manager.getCache(cacheName);
        if (cache != null) {
            cache.evict(key);
        } else {
            throw new IllegalStateException("Missing cache: " + cacheName);
        }
    }
}
~~~

This is an **invalidation adapter example** excluding subscriptions, retries, idempotency, version fencing, and transactional outbox relays. `ProductChanged` must be an application-defined event class; Spring configuration must wire both qualified `CacheManager` beans with matching key generation and serialization.

**Two limitations not to overlook:**

1. `evict(local, ...)` clears Caffeine **only in the JVM running the consumer**. Distribute events to every JVM needing local cleanup, or use version validation.
2. `evict(shared, ...)` deletes the Redis entry managed by **that Redis `CacheManager`**; cache name, prefix, and logical key must match actual `@Cacheable` code. Never guess physical Redis keys from method names.

### Do Not Mistake `@CacheEvict` for "Transaction Completed"

~~~java
@CacheEvict(cacheNames = "productDetails", key = "...")
public void updateProduct(...) { ... }
~~~

This annotation typically triggers eviction after the method returns normally via proxy advice. When a method runs inside a transaction, **"method returns" and "DB commit succeeds" do not necessarily coincide** across all interceptor/transaction orderings. Test commit timing, rollbacks, and proxy interactions explicitly; for reliable inter-service propagation, use transaction/outbox events.

## 12. When Invalidation Fails: Recovery and Staleness Bounds

A system relying solely on events carries risk if the delivery channel stalls. Contracts must define **when stale copies may continue to be served and for how long**.

### 12.1. Defense in Depth

| Defense Layer | How It Helps | What to Verify |
| --- | --- | --- |
| **Finite TTL** | Caps entry reuse time by policy when events are lost | Track **source age** across tiers; never extend TTL from old copies |
| **Event retry / DLQ** | Recovers transient failures without silently dropping events | Poison events and backlogs stay bounded |
| **Durable event log / outbox** | Replays when consumers were offline | Cursors, offsets, retention, idempotency |
| **Periodic reconciliation** | Compares cached revisions to source to catch missed events | Load budget and practical scan scope |
| **Version watermark / conditional write** | Blocks old loaders from refilling cache post-invalidation | Atomicity, event ordering, and trusted revision source |
| **Fallback to source** | Fetches fresh version when cache cannot be trusted | Source QPS, timeouts, circuit breakers, capacity |
| **Hard consistency check** | Verifies transactions at source of truth when mandatory | Never bypassed due to a cache hit |

In multi-tier caches, **per-tier TTLs do not simply add up to a clean bound**. If Redis has 1 second left before expiry and Caffeine loads that entry with a fresh 30-second TTL, data can be served well past the source deadline. Under tight freshness budgets, carry `sourceReadAt`/`freshUntil` or revision and compute remaining lifetime across tiers.

### 12.2. Never Turn System Errors Into "Not Found"

If a consumer or loader cannot reach the DB during refresh, never write `notFound` to cache unless a verified **non-existence** answer is returned under a proper negative-caching policy. Timeouts, 5xx errors, and dropped connections do not mean the entity was deleted. Likewise, never return stale copies on security/transaction decision paths where staleness is prohibited.

### 12.3. Recovering From Missed Events

An operational workflow:

1. Detect lagging or disconnected consumers via **event lag**, backlog, retries, and DLQ metrics.
2. Restore subscriptions/offsets and replay within retention limits.
3. Apply events idempotently; enforce revision checks so old events never regress newer data.
4. If the gap exceeds retention, run **reconciliation** by domain or execute a controlled namespace version rotation.
5. Verify data age and source-reconciliation results before declaring recovery complete.

Without a durable log, relying solely on Redis Pub/Sub when pods go offline prevents replaying missed notices. In that case, TTL/reconciliation/versioning serve as the practical recovery line.

## 13. Measuring Invalidation Propagation Lag and Data Freshness

**Successful eviction** is a technical operation; **users stopping seeing stale copies** is the business outcome. Observe both.

### 13.1. Timestamps Worth Recording

~~~text
t0: DB transaction commits new revision
t1: outbox event published by relay
t2: broker delivers to consumer
t3: Redis L2 evicted / revision updated
t4: all L1s applied or expired per policy
t5: request probe confirms no stale copy served
~~~

Latencies to watch:

- **Publish lag:** `t1 - t0` — commit until event hits broker.
- **Consume lag:** `t2 - t1` — broker/consumer queue delay.
- **Apply lag:** `t3 - t2` — Redis invalidation processing time.
- **Propagation lag:** time until **all relevant tiers** stop using old copies.
- **Observed stale window:** time from commit to last sampled stale observation, or copy age when served.

`t4` and `t5` are hard to pinpoint without ACKs/epochs/revisions and full client visibility. Clearly document sampling methods, sample sizes, regions, and uncertainty. When host clocks can drift, prefer timestamps in the same reference frame, measure monotonic durations per hop where possible, or account for skew.

### 13.2. Minimal Metrics and Dashboards

| Metric | How to Analyze |
| --- | --- |
| Outbox backlog, oldest pending age | Are committed events stuck unpublished? |
| Publish success/retry/failure | Is the relay duplicating, failing, or stalled? |
| Broker lag and consumer processing latency (p50/p95/p99) | Where are events getting delayed? |
| Invalidation success/errors by cache/tier | Are Redis and L1 applying successfully? |
| Duplicate/out-of-order/rejected version events | Are consumer idempotency and version rules working? |
| Keys invalidated per event | Are events triggering overly broad purges and stampedes? |
| Cache hit/miss, reload QPS, load latency | Is invalidation raising DB load or hurting p99? |
| Revision mismatch / stale serve age | Is cache serving stale data past budget? |
| Redis memory/eviction, Caffeine heap/GC | Are refreshes/prewarms bloating footprint and GC? |
| DLQ size, replay attempts, reconciliation drift | Are signals being lost or failing to recover? |

**Never attach `productId`, email, user ID, or individual keys to unbounded-cardinality metric labels.** Use cache group, event type, tenant tier, shard, region, and sampled traces to pinpoint issues.

### 13.3. Sample SLO

For latency-tolerant product descriptions, an **illustrative** SLO might be:

> Post-commit, 99% of `ProductDescriptionChanged` events apply at Redis within 5 seconds; API instances stop serving old revisions within 30 seconds, measured by the defined probe methodology.

This SLO must be validated against business needs and measurement rules. If the requirement is that **zero requests** may read revoked permissions after commit, a 99th-percentile SLO is insufficient; permission decision points must use a stronger consistency check than asynchronous cache invalidation.

## 14. Testing Scenarios That Easily Break Correctness

Do not merely test "whether `evict` was called." Verify **observed API output** and failure paths.

| Scenario | How to Test | Expectation |
| --- | --- | --- |
| Successful update | Commit revision 11 then emit event | Dependent caches evicted or rotated per contract |
| DB rollback | Force failure after editing entity before commit | No "committed" event emitted; uncommitted data not treated as new source |
| Crash after commit before publish | Kill write service right after commit | Outbox retains event and another relay publishes after recovery |
| Duplicate consumer delivery | Deliver same `eventId` two or more times | No cache revision regression or broken side effects |
| Out-of-order | Deliver revision 12 then 11 | Revision 11 snapshot does not overwrite 12 |
| Read–evict–put race | Hold loader with revision 10, commit 11, evict, let loader 10 put | No stale copy persists past policy; fencing/version or clear stale bound holds |
| Consumer network drop | Disconnect one L1 pod during event emission | TTL/version/reconciliation resolves missed event per contract |
| Redis outage | Disconnect L2 cache on invalidation arrival | Retry/backpressure, bounded fallback, never falsely report "complete" |
| Category move A → B | Commit product move from A to B | Keys of both lists A and B updated/evicted |
| Per-tenant price update | Send event for tenant 42, product P123 | Never evict or return another tenant's data |
| Broad query-cache purge | Update a product indexed across many queries | Verify QPS and p99; no thundering herd |
| HTTP/CDN reads | Change edge-cached data | Backend eviction alone is insufficient; CDN policy reflects fresh data too |

### 14.1. Latch-Controlled Race Integration Test

A mental test template:

~~~text
1. Database is at product revision 10.
2. Request A misses cache and starts loading revision 10.
3. Test uses a latch to pause A right before put.
4. Writer B commits revision 11; event invalidates key.
5. Release latch so A attempts to put revision 10.
6. Request C reads the same key.
7. Assert C does not see revision 10 if contract forbids stale.
~~~

If your implementation uses only `cache.evict` without versioning/fencing, this test **can fail** — and that is a valid finding. Do not fix tests with arbitrary sleeps; use latches/synchronization to control race timing explicitly.

### 14.2. Event Fanout Test

With three API instances and shared Redis:

1. Warm the same key in Caffeine on all three instances and Redis.
2. Commit a new revision and emit the event.
3. Verify every instance evicted or rejected the old revision within committed bounds.
4. Disconnect the third instance during event broadcast, then reconnect it.
5. Verify replay/version/TTL avoids serving stale data beyond the permitted limit.

Never extrapolate single-JVM test results to prove distributed correctness.

## 15. Choosing Strategies by Business Risk

### Case A: Product Name Edited a Few Times a Week

**Design direction:** cache product details by tenant/locale with bounded TTL; post-commit `ProductDescriptionChanged` evicts Redis and fans out to Caffeine; query caches use appropriate TTLs/region invalidation. On event failures, TTL limits stale duration within bounds.

**Why:** read-heavy, rarely modified data tolerating brief display lag. Invalidation cuts staleness without requiring transactional guarantees on every read.

### Case B: Promotional Price Effective Exactly at 09:00

**Design direction:** publish price schedules with explicit versions/effective timestamps; ensure caches never serve prices past transition boundaries; handle events and loader-vs-writer races; at order creation, confirm valid price against the source/transaction.

**Why:** events can lag; asynchronous events must never serve as proof that checkout pricing is always accurate.

### Case C: Immediate Access Permission Revocation

**Design direction:** permission decision points consult a consistent source or tokens/revisions/deny-lists with proper guarantees, paired with session invalidation and token policies. Event-driven invalidation can help shorten cache sync lag, yet if zero stale window is tolerated, **never rely solely on events and TTLs**.

**Why:** failure impact outweighs latency optimization. An offline consumer or delayed event must never let a revoked user keep accessing data.

### Case D: Multi-Table Aggregated Dashboards

**Design direction:** use events to mark dashboard groups "dirty" and trigger centralized refresh/precomputation, combined with TTLs and revisions. Avoid purging millions of query keys per update, which triggers DB query storms.

**Why:** high dependency fanout; coalescing events by region and batch-refreshing controls load better than arbitrary per-key eviction.

## 16. Lab Exercise: Designing Event-Driven Invalidation for a Distributed Catalog

Assumed system:

- **Caffeine L1** across six Spring Boot instances; 20-second TTL.
- **Shared Redis L2**; 180-second TTL.
- **PostgreSQL** stores catalog and pricing schedules as the source of truth.
- Detail and search pages are cached by tenant, locale, currency, and price tier.
- Operators change product `P123`'s price at 09:00; products can also move from category A → B.
- Business rules allow **displayed** prices to lag up to 30 seconds, while **checkout** prices must be verified at transaction time.

### Task 1: Build an Impact Table

For each event `ProductPriceChanged`, `ProductCategoryChanged`, and `ProductUnpublished`, fill in:

| Column to Complete | Question to Answer |
| --- | --- |
| Source transaction | Which transaction and when is it considered committed? |
| Event contract | Which event ID, revision, tenant, old/new metadata, and schema must be transmitted? |
| Affected caches | Which detail, query, category, Caffeine, Redis, and CDN caches need invalidation? |
| Logical key | Does the key include tenant/locale/currency/segment and version? |
| Delivery | Which consumer clears Redis and how do all L1 instances receive the signal? |
| Race handling | Can old loaders refill after eviction, and what prevents it? |
| Failure fallback | How are late/lost events, offline consumers, and DB outages handled? |
| Observable outcome | When and by which metrics do you know users stopped seeing old copies? |

### Task 2: Build Outbox + Consumer

1. In one DB transaction, update price and insert an outbox record containing the new revision.
2. Have a relay publish after commit with retry/backoff and safely mark events sent.
3. Consumer evicts Redis L2 by **exact logical key**; Caffeine L1 needs fanout or revision validation.
4. Add handling for duplicates/out-of-order delivery, poison events, DLQ, and replay.
5. If updating snapshots instead of evicting, add atomic revision checks so old versions do not overwrite new ones.

### Task 3: Fault Simulation

- Pause a revision-10 loader before `put`, have the writer commit revision 11 and consumer evict; resume loader and verify cache does not revert to revision 10 outside policy.
- Take one of the six API instances offline during event emission; verify how it discards stale L1 upon return.
- Crash the relay between publish and ack; verify consumers tolerate duplicate events.
- Emit a category-change event with only `newCategoryId`; identify which old-category keys get missed.
- Send 1,000 concurrent misses right after clearing a hot key; measure origin loads and p99 to design single-flight/bounded loading.

### Task 4: Measure Effectiveness

Compare two configurations:

- **TTL only:** L1 20 seconds, L2 180 seconds.
- **TTL + events:** keep fallback TTL, add outbox/consumer invalidation and versioning against stale writes.

Measure **commit → invalidation lag (p95/p99)**, stale reads/revision mismatches, L1/L2 hit ratios, DB QPS, API latency, outbox backlog, consumer errors, Redis memory, and evictions. A good result reduces stale data **without causing uncontrolled origin load or latency**.

### Self-Check Questions

1. Why is deleting Redis L2 insufficient to ensure all Caffeine L1 instances stopped serving old data?
2. Why can `@TransactionalEventListener(AFTER_COMMIT)` still lose events on service crash, and what gap does outbox close?
3. If revision 12 arrives before revision 11, which consumer must check revisions and at what moment?
4. Why can `DEL key` succeed yet a loader still put the old copy right back afterward?
5. When a product moves from category A → B, what bug occurs if you invalidate only category B?
6. Why doesn't a consumer group distributing messages across six pods automatically broadcast invalidation to all six local caches?
7. For permission revocation tolerating zero staleness, why are events + TTLs not enough?

**Completion criteria:** you can describe how **a committed change triggers invalidation on the right keys across the right tiers**, understand event-delivery reliability, race handling, and consistency semantics, and validate results via revisions, data age, propagation lag, and origin load. That is how event-driven invalidation pairs with TTLs, cache keys, Caffeine, Redis, and Spring Cache so a **DATA_CACHING** system stays fast while remaining accurate, fresh, and operable.
