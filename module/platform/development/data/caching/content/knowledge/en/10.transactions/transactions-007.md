# Post-Commit Event Publishing and Process Crash Limits

## 1. Introduction: The Database Saved It, So Who Tells the Cache to Change?

In the **Transactions** chapter of the **DATA_CACHING** module, a write operation typically must do two things: **change the source of truth** (such as the `products` table in a database) and **notify caches** that old copies are no longer valid.

Suppose the catalog service receives a request to reduce product `P123`'s price from 500,000 VND to 450,000 VND:

1. The database commits the new price.
2. The application emits a `ProductPriceChanged` event.
3. Consumers receive the event and invalidate keys in Redis and Caffeine local caches.
4. Subsequent requests load the new snapshot.

If step 2 happens **before commit**, the cache may be deleted and immediately reloaded with the **old price**; the database could also roll back. If step 2 happens **after commit**, the ordering makes more sense, yet a failure case remains: **the database committed, and the application process terminates before sending the event**. Redis/Caffeine never learn of the change and may keep serving stale data.

Lesson objectives:

1. Understand **post-commit event emission timing** and distinguish it from code running right after `save()` or `flush()`.
2. Identify the **event-loss window on process stop/crash**, even when using Spring `@TransactionalEventListener(AFTER_COMMIT)`.
3. Compare post-commit callbacks, **transactional outbox**, CDC, and fallback approaches.
4. Design producers, relays, and consumers with retries, idempotency, and observability.
5. Apply these patterns to invalidating **Caffeine, Redis, and Spring Cache** without conflating a cache event with a cross-system transaction.
6. Intentionally test process crashes, duplicate deliveries, delays, and out-of-order messages.

DATA_CACHING aims to **reduce latency and origin load while controlling correctness, freshness, and capacity**. A fast cache hit returning an old price due to a lost event misses that goal.

## 2. Three Boundaries to Distinguish: DB Write, Commit, and Event Publication

Milestones associated with an update command:

| Milestone | Meaning | What Can Be Concluded? |
| --- | --- | --- |
| `repository.save(entity)` | Entity is handed to the app/ORM persistence mechanism | **Not certain** SQL has run, much less that the DB committed |
| `flush()` | ORM sends pending changes to the DB inside the transaction | SQL may have executed, yet the transaction can still roll back |
| **DB COMMIT succeeds** | Source of truth confirms the change per transaction contract | Change is durable per DB guarantees, yet broker/cache may not have heard |
| **Broker accepts event** | Transport confirms publish per its configuration | Consumers have not necessarily processed it yet |
| **Consumer processes/ACKs event** | One component applied the action per contract | Other Caffeine instances, CDNs, and in-flight requests may still hold stale copies |

Never say "after `save()`" as though it meant "after commit." In Spring, transactions normally finish **outside the annotated method body** via an interceptor. A transaction callback notified after commit is a different trigger from a line placed at the end of a method.

### A Correctly Ordered Timeline That Is Still Not Reliable Enough

~~~mermaid
sequenceDiagram
    participant U as Client
    participant W as Write service
    participant D as Database
    participant B as Broker
    participant C as Cache consumer
    U->>W: PATCH price P123
    W->>D: BEGIN + UPDATE
    D-->>W: UPDATE succeeded (uncommitted)
    W->>D: COMMIT
    D-->>W: Commit OK
    W->>B: Publish ProductPriceChanged
    B-->>W: Broker ack
    B->>C: Deliver event
    C->>C: Evict Redis/Caffeine within scope
    C-->>B: Consumer ack
~~~

The diagram depicts the **happy path**. Failure paths and per-hop durability must be designed explicitly. DB, broker, Redis, and JVMs do not automatically merge into one atomic transaction just because they appear in the same Java method.

## 3. First Mistake: Emitting Events Before Commit

Suppose the event is sent mid-transaction:

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant D as Database
    participant B as Consumer
    participant R as Redis
    W->>D: UPDATE price (unCOMMITted)
    W->>B: ProductPriceChanged (emitted too early)
    B->>R: DEL product:P123
    B->>D: Reload P123
    D-->>B: Committed old price
    B->>R: SET old price
    W->>D: COMMIT new price
    Note over R: Cache still holds old price
~~~

If the writer rolls back, consumers even receive signals about a change that **never occurred**. Redis may be cleared needlessly, causing cache misses and extra database load. With consumers that proactively reload, the risk is worse because stale data gets repopulated.

Right practice: events represent **committed business changes**, never "the user sent a command" or "the SQL update just executed." If you want an event representing an unprocessed request, that must be a **distinct event type** with different semantics—not confirmation that the source changed.

### Why Calling Publish at the End of a `@Transactional` Method Is Still Wrong

~~~java
@Transactional
public void changePrice(String productId, BigDecimal newPrice) {
    ProductEntity p = repository.findById(productId).orElseThrow();
    p.setPrice(newPrice);
    repository.save(p);
    broker.publish(new ProductPriceChanged(productId));
    // Method body ends; transaction interceptor commits only afterward.
}
~~~

This snippet can publish **before commit**, because a Spring proxy-managed transaction typically finishes after the method body returns. Commit can also fail due to optimistic locks, constraints, or DB errors. Never rely on `save()` or `flush()` to conclude an event is safe to emit.

## 4. First Solution: Registering a Post-Commit Callback

Spring provides `@TransactionalEventListener` and `TransactionSynchronization` to tie logic to transaction phases.

### 4.1. Spring `@TransactionalEventListener(AFTER_COMMIT)`

~~~java
import java.math.BigDecimal;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record ProductPriceChanged(
    String tenantId, String productId, long revision
) {}

@Service
class ProductCommandService {
    private final ProductRepository products;
    private final ApplicationEventPublisher publisher;

    ProductCommandService(
        ProductRepository products, ApplicationEventPublisher publisher
    ) {
        this.products = products;
        this.publisher = publisher;
    }

    @Transactional
    public void changePrice(
        String tenantId, String productId, BigDecimal newPrice
    ) {
        ProductEntity p = products.findForUpdate(tenantId, productId)
            .orElseThrow();
        p.changePrice(newPrice);
        products.flush(); // Ensure the revision to emit is obtained accurately.

        // Publish a Spring application event inside the transaction.
        // The AFTER_COMMIT listener does not execute here yet.
        publisher.publishEvent(
            new ProductPriceChanged(tenantId, productId, p.getRevision())
        );
    }
}
~~~

Listener:

~~~java
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class CacheInvalidationEventPublisher {
    private final ExternalEventPublisher broker;

    CacheInvalidationEventPublisher(ExternalEventPublisher broker) {
        this.broker = broker;
    }

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void afterCommit(ProductPriceChanged event) {
        broker.publish(event);
    }
}
~~~

`ProductEntity`, `ProductRepository`, and `ExternalEventPublisher` are illustrative application components. `getRevision()` must return a revision confirmed appropriately by the ORM/DB; with `@Version`, when the version increments also depends on flush/provider behavior. Avoid deriving revisions from client timestamps.

**Behavior to understand:**

- When the event is published **inside an active transaction** and that transaction commits, the `AFTER_COMMIT` listener runs in the corresponding phase.
- If the transaction rolls back, listeners registered only for `AFTER_COMMIT` **do not run** for that change.
- With standard `@TransactionalEventListener`, when **no transaction is active**, events do not reach the listener unless `fallbackExecution = true` is set; never enable this casually for events meaning "committed."
- Broker publishing inside the listener **is not in the same atomic transaction as the DB**. Commit has already completed before the publish callback executes.
- Marking the listener `@Async` can shorten request wait time, yet tasks queued in the executor's memory can be **lost if the process stops**; it does not solve event durability.

### 4.2. `TransactionSynchronization.afterCommit()`

Without Spring application events:

~~~java
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

void registerAfterCommit(Runnable action) {
    if (!TransactionSynchronizationManager.isSynchronizationActive()) {
        throw new IllegalStateException("Transaction synchronization required");
    }

    TransactionSynchronizationManager.registerSynchronization(
        new TransactionSynchronization() {
            @Override
            public void afterCommit() {
                action.run();
            }
        }
    );
}
~~~

This snippet requires active synchronization; in an application, verify a real transaction exists and the interceptor ran. This is still an **in-process** callback. It may run after commit, yet does not become a durable record if the process terminates.

### 4.3. Note on Transaction Resources After Commit

Some transaction resources may remain bound when the post-commit callback executes, even though the main transaction has finished. Never perform additional database writes there **assuming they will commit** as part of the prior transaction. If a new transaction is genuinely needed for auxiliary writes, use a separate proper transaction boundary (such as `REQUIRES_NEW` via proxy) and check semantics; even then, **two transactions do not become one atomic unit**.

In critical cases, rather than opening a second transaction inside the callback, store the event emission intent **inside the business transaction** using an outbox.

## 5. Second Mistake: Assuming an After-Commit Callback Cannot Lose Events

Suppose the code uses `AFTER_COMMIT` properly:

~~~mermaid
sequenceDiagram
    participant W as Application process
    participant D as Database
    participant B as Message broker
    participant C as Cache
    W->>D: COMMIT Product v11
    D-->>W: Commit OK
    Note over W: Process crash / kill -9 / power loss
    Note over W,B: Callback has not published event yet
    Note over B: Never receives ProductChanged v11
    Note over C: Stale cache v10 may still be used
~~~

The `DB commit → broker publish` gap is unprotected by callbacks. A process can stop right there, or:

- The broker is temporarily unreachable after commit.
- A network timeout leaves the producer unsure whether the broker received the event.
- The callback throws an exception after the DB write already committed, so the finished business change cannot roll back.
- An `@Async` task has not run or sits in an in-memory queue during service restart.
- A rolling deployment terminates the pod mid-callback or mid-publish.

Thus **"emit only after commit"** satisfies *do not emit before the change is real*, **it does not satisfy** *every committed change reliably delivers an event*.

### 5.1. Process-Stop Timing Matrix

| Stop Point | Database State | Event State | What Is Needed |
| --- | --- | --- | --- |
| Before DB commit | Transaction rolls back, or commit outcome must be verified if failure hit right at commit | Must not publish a "committed" event for a transaction guaranteed rolled back | Proper transactions, verify commit status when uncertain |
| DB committed, **before callback** | Change exists | In-process callback lost | Outbox/CDC or detection and repair mechanism |
| Callback started, broker unacknowledged | DB committed | Publish may fail or outcome unknown | Retries with durable state and stable event ID |
| Broker received, producer missed ACK | DB committed | Possibly published; retry may duplicate | Idempotent consumers and retry contract |
| Broker received, consumer not yet processed | DB committed | Event queued; may lag | Durable delivery/offsets and lag monitoring |
| Consumer applied cache action, **before ACK** | DB committed | Event may be redelivered | Idempotent handlers, safe re-execution |
| Consumer ACKs before finishing cache action | DB committed | Event risks being falsely treated as done | ACK only after applying per contract |

Crashes are not the only culprit: post-commit network failures also yield an **uncertain outcome**. Never fix timeouts by "immediately sending a new event with a new ID," which can make consumers double-process what looks like two independent business changes.

## 6. Commonly Confused Guarantee Levels

| Concept | Guaranteed Within Contract Scope | What It Does Not Mean |
| --- | --- | --- |
| **After-commit callback** | Code triggers after commit while process/callback mechanism remains alive | Events cannot be lost on process crash |
| **Durable outbox** | Event emission intent persisted in same DB transaction | Broker/consumers already received the event at commit time |
| **At-least-once delivery** | Redeliveries possible until acknowledged per policy | Consumer processes each event strictly once |
| **Idempotent consumer** | Reapplying the same event does not break correctness | Events arrive in order or without delay |
| **Ordered partition** | Ordering within a partition/stream under broker rules | Global system ordering or order matching every DB transaction |
| **Atomic conditional cache write** | A single cache operation checks condition and writes together | DB + cache + broker committed atomically |
| **TTL** | Entry is invalid after the tier's configured policy duration | Data stayed accurate before TTL expired |

A broker offering internal transactions or "exactly-once processing" within its own scope **does not create an atomic commit between an RDBMS and the broker**. Whenever one service coordinates two separate stores, prove boundaries and recovery instead of trusting feature names.

## 7. Transactional Outbox: Writing Change and Emission Intent Together

**Transactional outbox** is a standard pattern to close the lost-event gap: persist an outbox record **in the same database transaction** as the business update. After commit, a relay or CDC worker reads the outbox and publishes messages to the broker.

### 7.1. Atomic Flow at the Source

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant D as Database product
    participant O as Outbox table (same DB)
    participant R as Outbox relay
    participant B as Broker
    participant C as Cache consumer
    W->>D: BEGIN, UPDATE product -> revision 11
    W->>O: INSERT ProductChanged v11 (same transaction)
    W->>D: COMMIT transaction
    D-->>W: Commit OK
    Note over W: Writer may crash from this point onward
    R->>O: Read committed unpublished records
    R->>B: Publish eventId E11
    B-->>R: Ack publish
    R->>O: Mark published per relay mechanism
    B->>C: Deliver event E11
    C->>C: Invalidate / version check
~~~

Inside the DB transaction:

~~~text
COMMIT =
    product change persisted
    AND outbox record persisted

ROLLBACK =
    no product change from that transaction
    AND no outbox record from that transaction
~~~

This holds only when **both tables** are written via the same transaction and same properly guaranteed resource. Placing the outbox in a separate database without a distributed transaction protocol recreates the same gap.

### 7.2. Events Can Still Arrive Late or Duplicate

Outbox solves writer crashes after commit because the event record survives. Yet if the relay:

1. Sends the event successfully to the broker.
2. Crashes before marking the outbox record published.
3. Restarts and sends the same record again.

then **duplicate delivery** occurs. This is expected behavior, not an outbox bug. Consumers must be idempotent, and relays must reuse the **same `eventId`** across retry attempts for a given change.

## 8. Outbox Table Design and Spring Transaction Boundaries

### 8.1. Illustrative DDL

~~~sql
CREATE TABLE outbox_events (
    event_id             VARCHAR(64) PRIMARY KEY,
    aggregate_type       VARCHAR(80) NOT NULL,
    aggregate_id         VARCHAR(120) NOT NULL,
    tenant_id            VARCHAR(120) NOT NULL,
    aggregate_revision   BIGINT NOT NULL,
    event_type           VARCHAR(120) NOT NULL,
    schema_version       INTEGER NOT NULL,
    payload_json         TEXT NOT NULL,
    created_at           TIMESTAMP NOT NULL,
    publish_status       VARCHAR(24) NOT NULL,
    attempts             INTEGER NOT NULL DEFAULT 0,
    next_attempt_at      TIMESTAMP NULL,
    published_at         TIMESTAMP NULL
);
~~~

This DDL is an educational skeleton—it omits indexes, batch-selection fields, claim/lease mechanisms, business constraints, partitioning, retention, and privacy protections. Production systems should minimize PII in payloads, use timezone-aware/UTC-standardized timestamps, and index status/`next_attempt_at` appropriately.

### 8.2. Spring Boot: Business Update and Outbox Insert in One Transaction

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class CatalogCommandService {
    private final ProductRepository products;
    private final OutboxRepository outbox;

    CatalogCommandService(
        ProductRepository products, OutboxRepository outbox
    ) {
        this.products = products;
        this.outbox = outbox;
    }

    @Transactional
    public void changePrice(
        String tenantId, String productId, BigDecimal newPrice
    ) {
        ProductEntity product = products
            .findForUpdate(tenantId, productId)
            .orElseThrow();

        product.changePrice(newPrice);
        products.flush(); // Determine accurate revision per ORM/DB.

        String eventId = UUID.randomUUID().toString();
        outbox.save(new OutboxEvent(
            eventId,
            "ProductPriceChanged",
            tenantId,
            productId,
            product.getRevision(),
            1,
            buildPayload(product),
            Instant.now(),
            "PENDING"
        ));

        // Do not send directly to broker from this method.
        // Commit/rollback applies to product and outbox together.
    }
}
~~~

This is a skeleton: `ProductEntity`, `ProductRepository`, `OutboxRepository`, `OutboxEvent`, and `buildPayload` must be defined by the application; `findForUpdate` must use proper domain concurrency control. `flush()` **is not commit**; if final commit fails, both the change and the outbox record must roll back.

If `@Version` is used on the entity, verify when the ORM increments the version and how `aggregateRevision` is recorded accurately. The transaction must genuinely be activated by Spring (typically via proxy); self-invocation of `@Transactional` methods can bypass the interceptor under default proxy configuration.

### 8.3. What Should the Event Contract Contain?

~~~json
{
  "eventId": "e739117f-b85a-49c4-bd69-b19f87a82a67",
  "eventType": "ProductPriceChanged",
  "schemaVersion": 1,
  "aggregateId": "P123",
  "tenantId": "42",
  "aggregateRevision": 11,
  "committedChange": {
    "priceSegment": "retail",
    "currency": "VND"
  }
}
~~~

This payload example omits the actual price because consumers only need to know **which keys are affected** for invalidation. If choosing to update cache values directly from events, include a new-value schema and revision ordering checks. Fields like `tenantId`, `aggregateId`, and `aggregateRevision` must originate from verified sources rather than trusting unvalidated client input.

## 9. Outbox Relay: Replayable, Must Handle Unknown Outcomes

A relay should not read every row and fire unboundedly. A reasonable loop:

~~~text
loop (coordinated, with concurrency/rate limits):
    claim a batch of due PENDING/RETRY records
        in a short transaction with lease/claim timeout
    for event in batch:
        try:
            publish same eventId to broker
            await publish confirmation per contract
            mark event PUBLISHED (separate transaction)
        catch error or timeout:
            record attempt/backoff + keep retryable
    release/expire abandoned claims so other workers can resume
~~~

**Never mark PUBLISHED before the broker accepts under required criteria**, because if the relay crashes after marking yet the broker never received it, the event can be permanently lost.

Conversely, if the broker received it yet the relay crashed before marking, the record will be resent. Designs must therefore favor **at-least-once + idempotency** over assuming "exactly-once delivery."

### 9.1. Multiple Relays Must Coordinate Claiming Records

In PostgreSQL, a worker can fetch a candidate batch via `FOR UPDATE SKIP LOCKED` **inside a short transaction**, or use an explicit stateful claim/lease mechanism. A relay must not hold a DB transaction open across slow network broker calls.

After claiming, store owner/lease metadata and handle reclaiming records if a process stops. `SKIP LOCKED` alone only takes effect while the row lock is held; **it does not create a durable lease** after transaction commit.

If the broker requires per-aggregate event ordering, the relay must enforce/preserve publish ordering per `tenantId + productId`, or consumers must compare revisions to reject older events. Competing relays can emit v12 before v11 even when outbox rows committed in order.

### 9.2. Backoff, DLQ, and Retention

Guidelines:

- Retry with **exponential backoff + jitter**, deadlines, max attempts, or clear operational escalation.
- Permanent payload/schema errors must go to **quarantine/DLQ + alert**, never swallowing the event or silently marking success.
- Retain sufficient outbox history for replay/audit as needed, paired with safe cleanup jobs.
- Track **oldest pending age**, unpublished event count, retry rate, publish latency, and expired leases.
- Have procedures for prolonged broker outages, including whether the system must throttle business updates when freshness budgets can no longer be met.

## 10. CDC: Replacing Polling Relays with Committed Change Streams

**Change Data Capture (CDC)** tails the database transaction log and emits committed changes—for example, inserts into the outbox table.

~~~text
Writer -> DB transaction:
    UPDATE products
    INSERT outbox_events
    COMMIT

CDC connector -> reads commit log
              -> emits outbox event
              -> broker
              -> cache consumer
~~~

Benefits:

- Avoids continuous application polling on the outbox table.
- Can detect commits and replay from logs per CDC/retention capabilities.
- Retains the benefit of "DB update and outbox record in the same transaction."

Limitations:

- CDC connectors, offsets, replication slots/binlogs, log retention, and broker infrastructure have dedicated operational overhead.
- Initial snapshots, retries, duplicates, and lag still occur; consumers still need idempotency.
- Multi-table changes do not automatically become **meaningful business events** without an outbox model or clear transformation.
- When a connector stays offline longer than log retention, recovery/reconciliation is required; CDC also does not guarantee consumers evicted every tier before the next request runs.

Choose polling relay or CDC based on operational capability, throughput, ordering needs, and latency—not merely the label "real time."

## 11. Idempotent Consumers: Duplicate Delivery Must Not Corrupt Data

A reliable outbox/broker typically delivers **at least once**. Consumers must treat duplicates, delayed events, and out-of-order events as normal.

### 11.1. Evict Can Be Idempotent, Yet Performance Still Matters

~~~text
Event E11 arrives 1st time -> DEL product:P123
Event E11 arrives 2nd time -> DEL product:P123
~~~

Deleting the same key twice usually does not make state wrong, yet can wipe out a freshly loaded snapshot; repeated misses on a hot key add database load. Once a consumer has successfully applied an event, deduplicating by `eventId` avoids wasted work. However, never record "processed" **before** all mandatory actions finish.

### 11.2. Event-Driven Cache Updates Must Check Revisions

~~~text
DB commit order:  Product v11 -> Product v12
Consume order:    Event v12 -> Event v11 -> Event v11 (retry)
~~~

If an event carries a payload and the consumer `SET`s unconditionally, version 11 can overwrite version 12. If **evicting only**, a late old message causes an extra miss, while reading from a valid source reloads the newer version. Choose among:

1. **Evict + lazy load**, protecting the fill path against read–invalidate–put races where required.
2. **Revision-compared atomic publish**, rejecting writes of lower versions.
3. **Versioned keys/epochs** paired with a trusted current-revision source.
4. **Reconciliation** if events lag or copies hold invalid revisions.

### 11.3. Processing Metadata Is Not the Same as Revision

- `eventId`: identifies one message/change for deduplication and tracing.
- `aggregateRevision`: order of valid states **within the same aggregate**.
- `publishedAt`: time the relay published, used for metrics; never substitutes for DB commit order.
- `consumerOffset`: position in stream/partition, not inherently an application version.

For multi-tier cache updates, consumers must verify events reached the **required scope**, not merely that the broker ACKed.

## 12. Caffeine L1, Redis L2: Events Reaching One Node Do Not Clear Every Copy

Read topology:

~~~mermaid
flowchart TD
    W["DB COMMIT + outbox"] --> R["Relay / CDC"]
    R --> B["Broker"]
    B --> S["Redis L2 invalidator"]
    B --> F["Fanout to L1"]
    S --> Redis["Redis shared cache"]
    F --> A["Caffeine pod A"]
    F --> C["Caffeine pod B"]
    F --> D["Caffeine pod C"]
~~~

**Redis** is a shared cache; **Caffeine** keeps objects in **each JVM's** memory. If one consumer clears Redis and Caffeine **on its own pod**, other pods are not cleared automatically.

### 12.1. Consumer Groups Are Not Broadcasts

When a broker distributes events across consumers in a shared group, each event typically reaches **one group member**, not every API instance. If every L1 must clear keys:

- Use an appropriate per-node broadcast/subscription channel, or
- Use revision/epoch validation on the read path, or
- Use short L1 TTLs as fallback when the business allows bounded staleness.

Non-durable pub/sub channels drop events while nodes are offline. Never equate "invalidation published" with "every Caffeine cache is clean"; design reconnect handling, replay, versioning, or TTLs.

### 12.2. Spring Cache Abstraction Does Not Manage the Whole Transaction

`@Cacheable`, `@CachePut`, and `@CacheEvict` provide cache operation APIs, yet:

- They do not automatically create outbox entries on DB commit.
- They do not automatically enforce **ordering between DB commits** and cache writes across concurrent requests to the same key.
- They do not automatically broadcast invalidations to all JVMs when using local Caffeine.
- If an application has multiple `CacheManager`s, verify key generation, namespaces/prefixes, and concrete providers.
- Self-invocation of proxy-annotated methods can skip interception.

Consumer example via Spring `CacheManager`:

~~~java
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.stereotype.Component;

@Component
class ProductCacheInvalidator {
    private final CacheManager sharedRedisCacheManager;

    ProductCacheInvalidator(CacheManager sharedRedisCacheManager) {
        this.sharedRedisCacheManager = sharedRedisCacheManager;
    }

    void on(ProductPriceChanged event) {
        String logicalKey = "v4:tenant:" + event.tenantId()
            + ":product:" + event.productId();

        Cache cache = sharedRedisCacheManager.getCache("productDetails");
        if (cache == null) {
            throw new IllegalStateException("Cache not configured");
        }
        cache.evict(logicalKey);
        // L1 on each JVM needs dedicated fanout or version validation.
    }
}
~~~

This is a skeleton omitting subscriptions, transaction/outbox relays, retries, and idempotency. `ProductPriceChanged` must match your application's event contract. The logical key must **match exactly** the key used by `@Cacheable`. With Spring Data Redis, physical keys may be prefixed by cache name; avoid issuing raw `DEL` commands on guessed physical keys.

### 12.3. Invalidation Order Across Tiers

If Redis was evicted while Caffeine was not, requests can still hit stale L1. If Caffeine was evicted first while Redis stayed stale, an L1 miss can reload stale data from Redis. Tighter freshness requires version/freshness checks, coordination, or an explicitly bounded stale window—rather than debating "evict L1 first or L2 first" as if ordering alone suffices.

## 13. Races Still Occur Even When Events Emit Perfectly After Commit

Suppose:

~~~mermaid
sequenceDiagram
    participant A as Reader A
    participant D as Database
    participant W as Writer
    participant C as Cache
    A->>C: GET K -> miss
    A->>D: Read product
    D-->>A: Snapshot v10 (pre-commit)
    W->>D: COMMIT v11
    W->>C: Invalidate K post-commit
    A->>C: PUT snapshot v10
    Note over C: Old version refilled after deletion
~~~

This is a **read–invalidate–put race**: event delivery worked perfectly, yet a prior request's loader can still write an old snapshot back. A `DEL` command does not abort in-flight loaders.

Solution tiers:

| Mechanism | What It Solves | Limitations |
| --- | --- | --- |
| Short TTL | Caps retention of stale entries under some conditions | Does not stop stale publication |
| Single-flight for hot keys | Reduces duplicate loads when many requests miss | Does not prove the loaded snapshot is fresh |
| Revision compare on cache write | Blocks v10 from overwriting v11 if v11 still exists | After `DEL`, empty key lacks v11 to compare against |
| Durable revision watermark/fencing | Blocks publishing versions below minimum valid revision | Must check and write atomically; watermark must stay reliable |
| Versioned key | v10 loader does not write into v11 key | Read path must know the accurate, sufficiently fresh **current revision** |
| Bypass/revalidate at decision points | Avoids event-lag exposure for critical invariants | Increases origin load; requires proper transactions |

**Transactional outbox solves losing emission intent after DB commit**, not read–invalidate–put races, replica lag, stale L1s, or consumers overwriting newer versions with older ones. Keep these invariants separate during design and testing.

### DB Replica Lag

Even when a consumer receives a post-commit event, it might read from a replica that has not yet applied the new transaction. Proactively refreshing the cache from that replica can reload the old version with a fresh TTL. Know your loader's read consistency, compare minimum revisions, or route to primary per policy when just-committed versions must be visible.

## 14. Fallbacks When Events Are Delayed or Lost

Outbox makes emission intent durable, yet **maximum system staleness** still depends on brokers, consumers, and cache tiers.

| Mechanism | Effect | Trade-off |
| --- | --- | --- |
| **Bounded TTL** | Prevents copies from remaining valid forever at that tier when events lag | Can still be stale within TTL; each tier may extend age |
| **Absolute freshness deadline** | Prevents granting a fresh long TTL to an old snapshot moving Redis → Caffeine | Needs trustworthy `freshUntil`/`sourceReadAt` metadata |
| **Event replay** | Offline consumers catch up if log still retains changes | Requires durable streams, offsets/retention, idempotency |
| **Reconciliation job** | Compares source and cache revisions to catch missed events | Adds I/O; needs rate limits and defined scope |
| **Versioned cache keys** | Stops reading old version namespaces once new source version is known | Old keys linger until TTL/cleanup; version metadata must stay fresh |
| **Source check on critical requests** | Prevents critical decisions from using potentially stale data | Adds latency/origin load; needs resilience controls |
| **Backpressure/write throttling** | Avoids accumulating mutations faster than contracts can propagate | Can reduce write availability during event-infra outages |

If business rules **tolerate zero stale window** after permission revocation, order pricing, balance checks, or inventory reservation at decision points, ordinary asynchronous invalidation **is insufficient**. Caches can still assist display or hints, while decisions need proper consistency at the source of truth.

## 15. Observing How Far a Commit Has Propagated

Logging just "DB OK" or "called publish" is not enough. An outbox record and event ID tie together key milestones:

~~~text
t0  DB COMMIT containing business update + outbox event
t1  Relay observes/claims event
t2  Broker acknowledges publish
t3  Consumer begins processing
t4  Redis L2 applies invalidation/version
t5  Affected L1 caches stop serving old revision per policy
t6  Requests observe new version per verification method
~~~

Metrics:

| Metric | Question It Helps Answer |
| --- | --- |
| `outbox_pending_total`, `oldest_pending_age` | Are committed transactions waiting unusually long before emission? |
| Relay attempt/retry/failure | Is the broker unreachable, timing out, or rejecting payloads? |
| `commit_to_publish_latency` p95/p99 | How long from DB commit until broker receives message? |
| Consumer lag, pending/ack time | Are published events piling up in consumption? |
| Duplicate/out-of-order count | Are retries and ordering causing churn or regression risk? |
| `invalidation_apply_latency` by Redis/L1 | Which tier is updating slowly or disconnected? |
| Cache hit/miss, stampede, DB QPS | Do post-update evictions trigger miss storms overloading source? |
| Stale read/revision mismatch | How long after commit do requests still receive old versions? |
| Redis memory/eviction, JVM heap/GC | Do refills and versioned keys consume abnormal capacity? |
| DLQ/replay/reconciliation drift | Are events unprocessable or lost past retention? |

Never use `productId`, emails, or `eventId` as unbounded-cardinality Prometheus labels. Keep IDs in access-controlled traces/logs; group metrics by cache name, event type, service, shard, tier, or tenant tier.

**Watch out for timestamps:** clocks across machines can skew; use a consistent trusted clock source and monotonic durations per hop where possible. That all L1s cleared old entries cannot be inferred from a single Redis ACK.

## 16. Deliberately Testing Process Crash Failures

A basic "update price → consumer deletes key" test proves only the happy path. Test **process termination points**:

| Controlled Stop Point | Expectation with Simple `AFTER_COMMIT` Callback | Expectation with Proper Outbox |
| --- | --- | --- |
| Before COMMIT | Must not emit commit confirmation event | Update and outbox both roll back |
| Right after COMMIT, before listener | **Event can be lost** | Outbox record persists for relay recovery |
| Mid-publish from listener to broker | Uncertain whether broker received it | Relay retries same `eventId`; consumer handles duplicates |
| Relay published, before marking PUBLISHED | N/A for bare callback | Re-publishes after restart; idempotency protects |
| Consumer evicted, before ACK | Message may redeliver depending on broker | Repeated evict is safe; never regresses revision |
| Caffeine pod offline when event arrives | Pod may miss broadcast | Replay/version/TTL handles per contract |
| DB replica lags when consumer refreshes | Can load old snapshot | Version check/source policy blocks stale publish |
| Reader held v10 before v11 commit | Can put v10 after evict | Still needs watermark/versioned keys if stale is forbidden |

### 16.1. Test A: Proving Callbacks Are Not Durable

~~~text
1. Create product P123 at revision 10 and warm cache.
2. Writer commits revision 11.
3. Use fault injection to stop process right after COMMIT,
   before AFTER_COMMIT listener sends to broker.
4. Restart process.
5. Verify no durable record exists to recover the event
   if the system uses only in-memory callbacks.
6. Verify stale v10 persists until TTL/reconciliation absent other mechanisms.
~~~

**Goal:** this test should demonstrate a known design limitation, not an accidental flake. When hooking right into that gap is difficult, use an adapter with deterministic fault injection rather than arbitrary sleeps.

### 16.2. Test B: Proving Outbox Preserves Emission Intent

~~~text
1. Begin transaction: update P123 to v11 + insert outbox E11.
2. Commit.
3. Kill writer before broker.publish is invoked.
4. Start independent relay.
5. Assert: E11 remains in DB; relay publishes E11.
6. Assert: consumer processes E11; cache is invalidated.
7. Compare source revision v11 against fresh read on subsequent request.
~~~

Ensure tests distinguish a DB commit that **truly succeeded** from a disconnect mid-commit leaving an unknown outcome. If the DB rolled back, never emit a "committed" event.

### 16.3. Test C: Broker Accepts, Then Relay Crashes

~~~text
1. Relay sends E11, broker ACKs.
2. Kill relay before marking E11 PUBLISHED.
3. Restart relay: E11 is re-emitted.
4. Assert: consumer does not regress data,
   does not execute business side effects twice.
5. Inspect duplicate metrics and final outbox state.
~~~

### 16.4. Test D: Fanout and Rollback

- Warm three API pods with `ProductSnapshot v10` in Caffeine.
- Commit v11 and publish event from outbox.
- Verify Redis L2 and all three L1s stop serving v10 within committed bounds.
- Take one pod offline during broadcast, then bring it back: verify replay, revision check, or L1 TTL.
- Execute a transaction changing to v12 that **rolls back**: verify no committed v12 outbox entry exists and consumers never process a "v12 exists" event.

Avoid mocking away the whole flow when verifying commit timing, broker ACKs, Redis prefixes, Spring proxies, transactions, and multi-JVM local caches. Integration-test using real components or environments faithfully reproducing needed semantics.

## 17. Practice Exercise: Replacing Callbacks with Outbox for Price Updates

You operate an e-commerce service:

- PostgreSQL stores prices and `version`; **Caffeine L1** runs across six Spring Boot instances; **Redis L2** is shared.
- Redis TTL is 180 seconds; Caffeine TTL is 20 seconds.
- **Display** prices may be stale for at most 30 seconds per contract; **checkout** prices must verify against the source of truth.
- Current code calls `publisher.publishEvent(...)` inside `@Transactional` and uses `@TransactionalEventListener(AFTER_COMMIT)` to send `ProductPriceChanged` to a broker.
- A pod restart right after commit left stale prices in cache. You are tasked with fixing the root cause rather than just dropping TTL to a few seconds.

### Task 1: Gap Analysis

Draw the timeline covering `save/flush/commit → callback → publish → broker ack → consumer → Redis/L1 evict`. Mark where process termination can drop events, cause duplicate deliveries, or keep users seeing old data.

### Task 2: Transaction and Outbox Design

1. Add an outbox table with `eventId`, `aggregateRevision`, `tenantId`, type, schema, payload, and delivery status.
2. Ensure the price update **and** outbox insert share the same DB transaction and rollback rules.
3. Write a relay selecting bounded batches with claim/lease, retry/backoff, and marking published only after broker ACK.
4. Never generate a new `eventId` on relay retries of the same event.
5. Define replay/DLQ, retention, and dashboards to catch stuck events.

### Task 3: Consumer/Cache Protection

1. Compute accurate logical keys by tenant, product, price group, currency, and schema version if it affects values.
2. Delete Redis L2 through the matching `CacheManager`/serializer/prefix; emit fanout or use revision validation across all Caffeine L1s.
3. Test event v12 arriving before v11 and duplicate E11 delivery; cached prices must never regress.
4. Test a reader loading snapshot v10 before writer commits v11 and putting after evict. Evaluate watermarks/versioned keys or stale bounds.
5. When a DB replica lacks v11, never publish v10 as a fresh valid version.

### Task 4: Evaluating Correctness and System Load

Measure before/after metrics:

| Measurement | Expected Output |
| --- | --- |
| Process killed post-commit | Outbox preserves and emits event after restart; bare callback can lose it |
| Commit → broker publish p95/p99 | Alert thresholds on backlog/relay errors |
| Duplicate/out-of-order events | Idempotent consumer handling, zero regressions |
| Commit → L1/L2 stale cleared | Meets freshness budget or documents explicit remaining limits |
| API p95/p99, cache hit ratio, DB QPS | No stampede exceeding origin capacity |
| Redis memory, JVM heap/GC | Capacity within budget and valid TTL/eviction behavior |
| Checkout price | Always verified via source transaction logic, never cache alone |

### Self-Check Questions

1. Why does `publishEvent()` inside a `@Transactional` method not equal post-commit event emission?
2. Which bug does `@TransactionalEventListener(AFTER_COMMIT)` fix, and which gap does it **not** fix?
3. If the process crashes after DB commit before the callback, what data remains for another worker to emit the event?
4. Why can a relay emit the same `eventId` twice even with a properly implemented outbox?
5. Why does `FOR UPDATE SKIP LOCKED` in a short transaction not create a durable lease after commit?
6. If Redis deleted the key yet a Caffeine pod missed the event, what might requests hitting that pod see?
7. Why do event retries and TTLs still not eliminate read–invalidate–put races?
8. For order pricing or permission revocation, when must you read/verify the source of truth instead of relying on invalidation?

**Completion criteria:** you can distinguish **post-commit emission** from **durable post-commit emission**, pinpoint the exact process-crash window between DB and broker, structure outbox/relay/retry/idempotency under a verifiable contract, and measure whether events genuinely invalidate stale copies in Redis, Caffeine, and related tiers. That is how transactions and event-driven invalidation fit into **DATA_CACHING** while balancing latency, origin load, correctness, freshness, and capacity.
