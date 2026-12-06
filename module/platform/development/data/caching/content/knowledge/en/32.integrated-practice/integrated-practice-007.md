# Coordinating Source Transactions with Post-Commit Invalidation Events

## Practice Objectives

This lab solves a core problem of cache-aside: **the data source and the cache do not participate in the same atomic transaction**. An update request can commit successfully to the database while the cache still holds an old snapshot. Conversely, deleting the cache before the transaction commits lets a concurrent read reload and re-cache the old value. If a process crashes after commit but before publishing the invalidation event, other pods can keep serving stale data.

In the **DATA_CACHING** module, we must cut latency and data source load while controlling correctness, freshness, and capacity. Therefore, coordinating transactions and invalidation requires an explicit contract: when events are created, how they are delivered durably, how consumers handle redelivery, how to resist out-of-order events, and how to block old loaders from overwriting newer cache entries.

After this lesson, you will be able to:

- Explain the failure windows when updating a database and invalidating a cache.
- Distinguish pre-commit invalidation, post-commit callbacks, and the transactional outbox.
- Design outbox events written atomically inside the source transaction.
- Build relays delivering at-least-once and idempotent consumers.
- Use monotonic `sourceVersion`/generation to guard against old events and stale loaders.
- Coordinate Redis L2 with Caffeine L1 across multiple pods.
- Distinguish eventual consistency, read-your-writes, and strict freshness.
- Build retries, replay, reconciliation, dead-letter handling, and runbooks.
- Test rollbacks, crash windows, duplicates, out-of-order events, races, and outages.
- Measure outbox backlog, publish/consumer lag, invalidation lag, stale served counts, and origin load.

## 1. Problem Statement: Database Commit Does Not Automatically Clear the Cache

Suppose an application maintains a product detail cache in Redis and Caffeine:

```text
Database:
  product SKU123 = version 41, price 900000

Cache:
  product:SKU123 -> version 41, price 900000
```

An admin changes the price to 1,200,000. The database transaction persists the new data. The cache must be invalidated so the next request loads the new snapshot.

Yet the database and Redis are two independent systems. A SQL transaction cannot automatically roll back a Redis DEL if the DB transaction fails, and a Redis DEL does not join the database's commit protocol.

### 1.1. Two Separate Operations

```text
T1: UPDATE product in database
T2: DELETE/evict product cache key
```

If T1 and T2 are uncoordinated, the system can land in any of these states:

- New database state, stale cache.
- Old database state, cache deleted.
- Database committed, event never emitted.
- Cache deleted, old loader writes back old data.
- One pod invalidated, another pod still serves stale L1.

### 1.2. Contract to Define Up Front

For each data class, answer:

1. **Commit point:** when is a source change considered committed?
2. **Invalidation trigger:** which event signals a committed change?
3. **Delivery guarantee:** can events be lost, duplicated, or reordered?
4. **Freshness SLA:** after commit, how long may the cache stay stale?
5. **Read consistency:** must the writer's own subsequent read see the new data immediately?
6. **Failure policy:** if Redis/broker/consumer fails, do we read source, serve stale, or return a controlled error?
7. **Version rule:** how do we guarantee versions never regress when late events arrive?

You cannot choose a mechanism from annotation names or a DEL command alone. The mechanism must satisfy the freshness contract.

## 2. Failure Window When Invalidating Before Commit

An easy-to-write yet dangerous implementation:

```java
@Transactional
public Product updatePrice(String sku, long newPrice) {
    cache.evict(sku);             // Evict too early
    Product product = repository.findBySku(sku);
    product.changePrice(newPrice);
    return repository.save(product);
}
```

While the transaction remains uncommitted, concurrent request B can read:

```mermaid
sequenceDiagram
    participant A as Writer A
    participant DB as Database
    participant C as Cache
    participant B as Reader B
    A->>C: DEL product:SKU123
    A->>DB: UPDATE price=1200000 (uncommitted)
    B->>C: GET product:SKU123
    C-->>B: MISS
    B->>DB: SELECT product
    DB-->>B: Old committed version 41
    B->>C: SET version 41
    A->>DB: COMMIT version 42
    Note over C: Cache still contains version 41
```

Under standard isolation, Reader B does not see A's uncommitted data, so it can re-cache version 41. When A commits version 42, the recently cleared cache once again holds an outdated snapshot.

**Rule:** never invalidate before commit if a loader can read the old snapshot and republish it.

### 2.1. Minimal Fix: Invalidate After Commit

In Spring, you can use transaction synchronization or an `AFTER_COMMIT` event listener to run invalidation after the transaction commits successfully.

```java
@Transactional
public Product updatePrice(String sku, long newPrice) {
    Product updated = repository.updatePrice(sku, newPrice);

    TransactionSynchronizationManager.registerSynchronization(
        new TransactionSynchronization() {
            @Override
            public void afterCommit() {
                cache.evict(sku);
            }
        });

    return updated;
}
```

This eliminates the "invalidate before commit" window, yet **does not protect against process crashes after commit and before the callback runs**. An in-memory callback is not a durable event.

### 2.2. Post-Commit Callback Is Not a Transactional Outbox

A process can:

1. Commit the database transaction successfully.
2. Be killed by the OS/container right after commit.
3. Never run the callback.
4. Leave the cache holding the old version until TTL or another invalidation.

If the freshness SLA accepts TTL as fallback and crash probability is acceptably low, callbacks may serve as a best-effort optimization. If events cannot be dropped, persist the publish intent inside the source transaction itself.

## 3. Failure Windows When Publishing Before or After Commit

Three common orderings:

| Ordering | Failure | Consequence |
| --- | --- | --- |
| Invalidate before DB commit | Transaction rolls back after cache cleared | Unnecessary misses; loader may re-cache old data |
| Publish event before DB commit | Consumer invalidates and reloads before DB commits | Cache can refill with old snapshot |
| DB commit then publish separately | Process crashes between steps | Update committed yet event lost |

### 3.1. Publishing Before Commit

If a consumer receives the event prematurely, it can clear the cache and trigger a reader to reload old data immediately. Events must represent **committed** changes, not intents that could still roll back.

### 3.2. Publishing After Commit with Two Independent Calls

Code:

```java
@Transactional
public Product update(Product input) {
    Product saved = repository.save(input);
    return saved;
}

// After method:
publisher.publishEvent(new ProductChanged(saved.getId()));
```

A gap remains between commit and publish. When publishing performs a network call after commit, network failures or crashes lose the event. HTTP client retries may duplicate the update without recovering the lost event unless a durable record exists.

### 3.3. There Is No Free Distributed Transaction

Putting DB and Redis/broker calls into the same Java method does not make them an atomic transaction. Distributed transactions/2PC carry heavy trade-offs and require support from every participant; most cache invalidation relies on outbox + eventual delivery instead of trying to commit DB and cache atomically.

## 4. Transactional Outbox: Writing Data and Event Intent in One Commit

**Transactional outbox** inserts the event to publish into an outbox table inside the exact same database transaction as the source mutation.

```mermaid
flowchart TD
    A[Application command] --> B[Begin DB transaction]
    B --> C[Update source row]
    C --> D[Insert outbox event]
    D --> E{Commit}
    E -->|Rollback| F[Neither source update nor event row exists]
    E -->|Commit| G[Source update and outbox row durable]
    G --> H[Outbox relay]
    H --> I[Message broker]
    I --> J[Invalidation consumers]
```

Key property: the database commits or rolls back **both the source mutation and the outbox row**. Relays can run asynchronously and retry repeatedly without ever losing the publish intent.

### 4.1. Minimal Outbox Schema

```sql
CREATE TABLE outbox_event (
    event_id          UUID PRIMARY KEY,
    aggregate_type    VARCHAR(100) NOT NULL,
    aggregate_id      VARCHAR(200) NOT NULL,
    event_type        VARCHAR(150) NOT NULL,
    event_version     INTEGER NOT NULL,
    source_version    BIGINT NOT NULL,
    payload           JSONB NOT NULL,
    occurred_at       TIMESTAMPTZ NOT NULL,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at      TIMESTAMPTZ,
    attempts          INTEGER NOT NULL DEFAULT 0,
    next_attempt_at   TIMESTAMPTZ,
    last_error_code   VARCHAR(100)
);

CREATE INDEX idx_outbox_pending
    ON outbox_event (created_at, event_id)
    WHERE published_at IS NULL;
```

This is a starter schema. Production systems often add lease owner/expiry, partition, trace ID, tenant scope, retry state, dead-letter state, and retention metadata. Never store secrets, access tokens, or sensitive payloads when events only need identifiers/versions for invalidation.

### 4.2. Why Must `sourceVersion` Be Assigned Inside the Transaction?

The event must describe the exact source version just committed. If the version is read before the update or incremented in a separate transaction, the event can mismatch the source state.

Options:

- Domain generation incremented inside the same transaction.
- Database sequence/version column updated alongside the mutation.
- JPA optimistic locking `@Version` if semantics fit, ensuring the version is flushed before building the event payload.
- A dedicated aggregate revision if the DB version does not capture every cache-affecting change.

### 4.3. Omit Full Objects from Events When Only Invalidation Is Needed

A minimal event may look like:

```json
{
  "eventId": "4c3f7c10-6d5d-4a3b-8e75-61e9d1a0d9c0",
  "eventType": "ProductChanged",
  "eventVersion": 1,
  "aggregateType": "Product",
  "aggregateId": "SKU123",
  "tenantId": "t1",
  "sourceVersion": 42,
  "occurredAt": "2026-12-05T04:30:00Z"
}
```

Consumers use aggregate ID and version to invalidate or advance generations. If events carry full snapshots, enforce schema compatibility, privacy rules, ordering, and validation; consumers must never accept payloads older than the current version.
## 5. Writing Source Mutation and Outbox Row in the Same Transaction

Example command updating a product price and advancing cache revision. Both the product table and outbox table must participate in the same database transaction.

### 5.1. Command Service

```java
import java.time.Clock;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductCommandService {
    private final ProductRepository products;
    private final OutboxRepository outbox;
    private final Clock clock;

    public ProductCommandService(
            ProductRepository products,
            OutboxRepository outbox,
            Clock clock) {
        this.products = products;
        this.outbox = outbox;
        this.clock = clock;
    }

    @Transactional
    public Product changePrice(
            String tenantId, String sku, long newPriceMinor) {

        Product product = products.findForUpdate(tenantId, sku)
                .orElseThrow(ProductNotFoundException::new);

        product.changePrice(newPriceMinor);
        long revision = product.advanceCacheRevision();

        OutboxEvent event = OutboxEvent.pending(
                UUID.randomUUID(),
                "Product",
                tenantId + ":" + sku,
                "ProductChanged",
                1,
                revision,
                clock.instant(),
                ProductChangedPayload.invalidateOnly(
                        tenantId, sku, revision));

        outbox.save(event);
        return product;
    }
}
```

Both repositories must enlist in the same Spring transaction. If the outbox resides in a separate database or writes through a non-participating client, atomicity breaks. Never publish directly to the broker inside this method.

### 5.2. Why Advance Revision in the Same Transaction?

Suppose product revision is 41. The transaction updates the price and advances revision to 42. On rollback, both price and revision roll back, along with the outbox row for revision 42. On commit, all three become visible together.

An explicit business revision is usually clearer than relying on JPA `@Version` timing. With optimistic versions, know when the provider assigns the version (typically on flush) and read the persisted value. Flushing before building the event is not committing; the outbox row remains inside the transaction.

### 5.3. Events Should Carry Only Necessary Data

When consumers only clear caches, events need:

- Unique event ID.
- Aggregate type/ID and tenant scope.
- Revision/generation.
- Event schema version.
- Timestamp/trace metadata.

Do not send entire entities, emails, addresses, or personal data. If consumers need snapshots to update caches directly, payloads require versioned contracts, source versions, and strict validation.

### 5.4. Transaction Rollback

If an exception occurs before commit and the transaction rolls back:

- Source row remains unchanged.
- Cache revision remains unchanged.
- Outbox row does not exist.
- Relay has no event to publish.

Never emit invalidation events for uncommitted changes. If business logic performs external non-transactional side effects (like calling external APIs), isolate them via separate workflows/outboxes rather than treating them as part of the DB transaction.

## 6. Outbox Relay: Delivering Durably While Accepting Duplicates

The relay reads unpublished outbox rows and forwards them to the broker. Implementations use polling or CDC; both must define retries, ordering, and retention.

### 6.1. Simple State Machine

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> CLAIMED: relay claims row
    CLAIMED --> PUBLISHED: broker acknowledges
    CLAIMED --> PENDING: lease expires / retry
    CLAIMED --> DEAD: attempts exhausted
    PUBLISHED --> ARCHIVED: retention cleanup
```

If publishing succeeds yet the relay crashes before marking PUBLISHED, the event is re-sent. This is **at-least-once delivery**. Consumers must be idempotent; never promise exactly-once merely because an event carries a UUID.

### 6.2. Claiming Rows Safely with Multiple Relay Workers

In PostgreSQL, relays can run short transactions claiming batches with `FOR UPDATE SKIP LOCKED`, recording lease owner/expiry, and committing. They then publish to the broker outside the DB transaction without holding row locks across network I/O.

Pseudo SQL:

```sql
BEGIN;

SELECT event_id
FROM outbox_event
WHERE published_at IS NULL
  AND (next_attempt_at IS NULL OR next_attempt_at <= now())
  AND (lease_until IS NULL OR lease_until < now())
ORDER BY created_at, event_id
FOR UPDATE SKIP LOCKED
LIMIT 100;

-- Update selected rows with lease_owner and lease_until.

COMMIT;
```

This is an outline; real UPDATEs should target the exact claimed rows (CTEs/`RETURNING` work cleanly). Leases must outlast reasonable publish timeouts, carry owner tokens, and support renewal. Relays must prevent an old worker from marking a newer worker's lease as published.

### 6.3. Publish Then Mark Delivered

```java
public void deliver(ClaimedOutboxEvent claimed) {
    try {
        broker.publish(
                claimed.eventType(),
                claimed.aggregateKey(),
                claimed.eventId().toString(),
                claimed.payload());

        outbox.markPublished(
                claimed.eventId(), claimed.leaseOwner(), clock.instant());

    } catch (TransientBrokerException ex) {
        outbox.scheduleRetry(
                claimed.eventId(),
                claimed.leaseOwner(),
                retryPolicy.nextAttempt(claimed.attempts()),
                safeErrorCode(ex));
    }
}
```

Never log sensitive payloads. `markPublished` must condition on event ID + current lease owner. If the broker acks and the relay crashes before marking, the event re-delivers; consumers deduplicate by event ID or remain idempotent via revisions.

### 6.4. Retries and Poison Events

- Retry transient errors with exponential backoff + jitter.
- Enforce max attempts or max age per policy.
- Never busy-loop retries.
- Schema/invalid payload errors require quarantine/dead-lettering and alerts.
- Retain unprocessed events for replay once consumers are fixed.
- Never drop events solely for aging out without an explicit recovery decision.
- Clean up published rows per retention and audit policies.

### 6.5. Per-Aggregate Ordering

Multiple relay workers can publish two events for the same product out of order. If g42 and g43 arrive reversed, consumers must apply monotonic revisions/generations (`max`) and ignore older snapshots. If consumers process order-sensitive deltas, partition the broker by aggregate key or serialize per-aggregate execution.

## 7. Idempotent Consumers and Monotonic Generations

Consumers may receive the same event multiple times. Invalidation must be safe under redelivery.

### 7.1. Aggregate Invalidation

```text
ProductChanged(tenant=t1, sku=SKU123, revision=42)
  -> invalidate product detail key
  -> invalidate product projections that depend on price
  -> advance product revision watermark to max(current, 42)
```

A price event can impact:
- Product detail.
- Product lists/filters.
- Search result membership/counts/facets.
- Promotion summaries.
- Tenant-specific read models.

Do not delete only one key when derived caches depend on the same data. Use dependency maps, query generations, or versioned namespaces.

### 7.2. Consumer Handling Duplicates

```java
public void onProductChanged(ProductChanged event) {
    inbox.recordIfAbsent(event.eventId());

    revisionStore.advanceToAtLeast(
            event.tenantId(),
            event.sku(),
            event.sourceVersion());

    localL1.invalidateProduct(
            event.tenantId(), event.sku());

    redisCache.invalidateOlderProductVersions(
            event.tenantId(), event.sku(),
            event.sourceVersion());
}
```

This is pseudocode; `inbox.recordIfAbsent` requires careful transaction/side-effect boundaries. If the inbox row commits before Redis invalidation and the process crashes, retries get deduplicated and skip the Redis operation. Two options:

- Make every side effect idempotent with retries/reconciliation, marking inbox complete only after required steps are confirmed.
- Record a consumer-side outbox/work item in the inbox transaction so a separate worker retries Redis/L1 broadcasts.

Never mark an event complete before durable side effects are recorded.

### 7.3. Atomic Max for Watermarks

Watermarks move forward only:

```text
currentRevision = 43
incoming event revision = 42
newRevision = max(43, 42) = 43

currentRevision = 43
incoming event revision = 44
newRevision = max(43, 44) = 44
```

In Redis, use a Lua script/atomic primitive or compare-and-set in an appropriate store for `max` updates. Avoid separate GET then SET calls, as concurrent consumers can overwrite the higher value.

### 7.4. Deduplication and Monotonic Versions Solve Different Problems

- Event ID deduplication cuts redundant processing of identical messages.
- Monotonic revisions/generations reject older events arriving later with different IDs.
- Idempotent invalidation makes retries safe.
- Reconciliation catches lost side effects even after event acks.

All four are needed across multi-pod, multi-tier caches.
## 8. Coordinating Redis L2 and Caffeine L1 Across Multiple Pods

Redis invalidation does not clear Caffeine local caches in every JVM. Nor does an event consumer running on one pod automatically notify all other pods.

### 8.1. Fan-Out vs. Competing Consumers

If 10 pods share **one consumer group** under queue-style distribution, each event usually goes to only one consumer in the group. That is competing-consumer load balancing, not broadcast to 10 local caches.

To ensure invalidations reach every L1, pick an explicit strategy:

- Give each application instance its own subscription/group receiving all invalidation events.
- Have an invalidation service receive durable events and broadcast to every instance.
- Pair Pub/Sub for low-latency signals with durable replay/reconciliation to recover missed events.
- Periodically compare against authoritative generations/watermarks to catch drifting pods.

Never treat ephemeral Redis Pub/Sub as durable delivery. Disconnected pods lose messages; TTL acts only as a fallback when SLAs allow.

### 8.2. Multi-Tier Invalidation Flow

```mermaid
sequenceDiagram
    participant DB as Source DB + Outbox
    participant R as Outbox Relay
    participant B as Durable Broker
    participant C as Consumer
    participant L2 as Redis L2
    participant P1 as Pod A Caffeine
    participant P2 as Pod B Caffeine
    DB->>R: Committed outbox row
    R->>B: Publish event
    B->>C: Deliver event
    C->>L2: Advance watermark / invalidate
    C-->>P1: Broadcast invalidation
    C-->>P2: Broadcast invalidation
    Note over P1,P2: Each pod invalidates matching L1 entries
```

### 8.3. Avoid Flushing the Entire Cache Unnecessarily

When an event identifies an aggregate ID and tenant:

- Invalidate matching product detail keys.
- Invalidate projections depending on changed fields.
- Advance query generation if search/list membership may have shifted.
- Leave unrelated reference caches intact.
- Avoid full-cache clears per event, which trigger cold-start storms.

When exact dependencies are hard to track, versioned namespaces or query generations are cleaner than brittle manual DEL lists.

### 8.4. Reconciliation When Pods Miss Events

Each pod can track the last processed generation watermark. Periodic reconciliation compares against the authoritative generation:

- If local is behind, advance to the new version.
- Invalidate old-namespace entries.
- Record gap and age metrics.
- Never lower the watermark on old events.
- If the authority is unreachable during reconciliation, mark state uncertain and apply freshness-policy fallbacks.

Reconciliation does not replace low-latency durable delivery; it repairs gaps.

## 9. Preventing Stale Loaders from Overwriting After Invalidation

Deleting keys does not prevent an in-flight loader from writing old values back afterward.

```mermaid
sequenceDiagram
    participant A as Loader A
    participant DB as Source
    participant W as Writer
    participant C as Cache
    A->>DB: Read product revision 41
    DB-->>A: Snapshot v41
    Note over A: Loader A pauses
    W->>DB: Commit revision 42 + outbox
    W->>C: Invalidate and advance watermark 42
    A->>C: SET snapshot v41
    Note over C: Unconditional SET may resurrect stale data
```

### 9.1. Versioned Keys

One option embeds revision in the key:

```text
product:k2:tenant:t1:SKU123:rev41
product:k2:tenant:t1:SKU123:rev42
```

Requests aware of revision 42 look up only `rev42`. Old loaders may still finish and write `rev41`, yet new requests never select it. TTL cleanup reclaims old keys.

### 9.2. Recheck Before Returning Responses

A reader starting at revision 41 loads cache/source, then checks current revision before returning. If revision moved to 42, the reader performs a bounded retry or returns a controlled retry. This shrinks race stale windows, limited by the revision provider's consistency.

### 9.3. Compare-and-Publish Against Watermark

If using a fixed key, cache writers enforce an atomic rule:

```text
publish(value.version):
  currentMinimum = watermark(aggregate)

  if value.version < currentMinimum:
      reject stale publish
  else:
      store value and bounded TTL
```

Checking the watermark and issuing SET must be atomic (e.g., Redis Lua script or compare-and-set in an appropriate store). Separate GET watermark and SET calls still race if a writer advances the watermark in between.

### 9.4. Invalidation DEL and Fencing Serve Distinct Purposes

- DEL removes existing cache entries at execution time.
- Watermarks block lower versions from being published/served afterward.
- Versioned keys steer new readers to a new namespace.
- Post-load rechecks prevent old requests from returning superseded snapshots.
- TTLs reclaim old data and cap memory.

Combine mechanisms per consistency contract; never assume a single DEL prevents staleness.

## 10. Spring Transaction Lifecycle and Event Listeners

Spring offers convenient hooks, yet durability boundaries matter.

### 10.1. TransactionalEventListener AFTER_COMMIT

```java
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class LocalCacheInvalidationListener {
    private final LocalProductCache cache;

    public LocalCacheInvalidationListener(LocalProductCache cache) {
        this.cache = cache;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onProductChanged(ProductChanged event) {
        cache.invalidate(event.tenantId(), event.sku());
    }
}
```

Commands can publish Spring application events inside the transaction; `AFTER_COMMIT` listeners run only after commit succeeds. On rollback, they do not execute.

However, the listener runs in the same process. Crashing after DB commit before listener execution still drops local invalidation. Therefore, use this listener as a **best-effort local fast path** while relying on the outbox for durable distributed delivery.

### 10.2. Avoid Writing DB Using the Finished Transaction in Post-Commit Callbacks

After commit, the transaction has closed; subsequent DB writes require an explicit new transaction (e.g., a separate service with `REQUIRES_NEW`) if genuinely needed. Write outbox rows before commit rather than waiting for post-commit callbacks.

### 10.3. Never Publish Synchronously to Brokers Inside Source Transactions

Holding DB transactions open while waiting on brokers:

- Extends lock duration and connection occupancy.
- Lets broker timeouts stall transactions.
- Emits phantom events if the broker succeeds and the DB rolls back.
- Causes duplicates on retries.

Outbox decouples source commits from network publishing while keeping event intent durable.

## 11. Eventual Consistency vs. Read-Your-Writes

Transactional outbox guarantees event intent is not lost on source commit, yet relay/consumer execution remains asynchronous. Thus **outbox does not provide strict immediate invalidation**.

### 11.1. Eventual Consistency

After commit:

1. Outbox row is durable.
2. Relay publishes after some delay.
3. Consumers process and invalidate Redis/L1.
4. Subsequent reads load the fresh source snapshot.

Between commit and consumer completion, caches can stay stale. Freshness SLAs must budget for outbox relay lag, broker lag, consumer lag, and L1 fan-out/reconciliation.

### 11.2. Read-Your-Writes

When writers must see their updates immediately:

- Return the committed representation in the command response.
- Return the new revision in the response/token.
- Attach `minimumRevision` to follow-up reads; if cache lags behind, bypass or read from authoritative source.
- Or wait on a scoped invalidation confirmation barrier.

Never stall the user waiting for the entire cache fleet if only read-your-writes for that caller is needed; match the contract to the use case.

### 11.3. Strict Freshness or Revocation

When business rules forbid any reader from seeing old versions after commit/revocation, asynchronous outbox alone falls short. Use stronger synchronous protocols:

- Authoritative version checks/read barriers on every read.
- Writer waiting for acks across all relevant read paths (difficult with dynamic fleets).
- Cache bypass for strict reads.
- Strongly consistent source/read models.

Short TTLs shrink stale windows but never bring them to zero.

### 11.4. End-to-End Freshness Budget

```text
Maximum stale window includes:
  outbox polling/CDC lag
  + broker delivery lag
  + consumer processing lag
  + L1 fan-out lag
  + any missed-event recovery interval
```

Alert when individual stages or total invalidation lag approach the freshness SLA. Never measure handler execution duration alone.
## 12. Testing Transaction Boundaries and Outbox

Tests must prove source mutations and outbox rows commit or roll back together. Mocked repositories do not test database transaction semantics.

### 12.1. Test Rollback Produces No Event

In Spring integration tests, use `TransactionTemplate` or a real transactional service:

```java
@Test
void rollbackRemovesBothSourceChangeAndOutboxRow() {
    assertThrows(RuntimeException.class, () ->
        transactionTemplate.executeWithoutResult(status -> {
            productService.changePriceInsideTransaction(
                    "t1", "SKU123", 1_200_000);
            throw new RuntimeException("force rollback");
        }));

    assertEquals(900_000,
            productRepository.findPrice("t1", "SKU123"));
    assertEquals(0,
            outboxRepository.countPendingFor("SKU123"));
}
```

Pseudocode test; repositories must query the committed database outside the test's transaction wrapper. If your test framework auto-rolls back tests, verify exact transaction boundaries instead of confusing uncommitted state with committed state.

### 12.2. Test Commit Persists Both

```java
@Test
void commitPersistsSourceAndOutboxTogether() {
    transactionTemplate.executeWithoutResult(status ->
        productService.changePriceInsideTransaction(
                "t1", "SKU123", 1_200_000));

    assertEquals(1_200_000,
            productRepository.findPrice("t1", "SKU123"));

    OutboxEvent event =
            outboxRepository.findLatestFor("SKU123");

    assertNotNull(event);
    assertEquals(42, event.sourceVersion());
    assertEquals("ProductChanged", event.eventType());
}
```

Revision 42 is an illustrative fixture. Real tests should assert the event version matches the committed revision rather than hardcoding across varying fixtures.

### 12.3. Test AFTER_COMMIT Callback Skips on Rollback

If using a local fast-path listener:
- Publish the application event inside a transaction.
- Force rollback.
- Assert the listener did not invalidate.
- Commit another transaction.
- Assert the listener ran after commit.
- Simulate crash/restart to prove listeners are non-durable and the outbox relay still delivers post-restart.

### 12.4. Test Publish Succeeds Yet Mark-Published Fails

Simulate:
1. Broker receives event ID e1.
2. Relay crashes before marking the outbox row published.
3. Relay restarts and re-publishes e1.
4. Consumer yields only one effective invalidation/version transition.

The expectation is **duplicate delivery is tolerated safely**. Never write tests assuming brokers receive events exactly once when DB and broker lack a shared atomic transaction.

## 13. Testing Consumer Idempotency, Ordering, and Races

### 13.1. Duplicate Events

Deliver the same event ID twice. Results:
- Watermark stays unchanged on the second delivery.
- Repeated invalidation causes no errors.
- No unbounded source load triggers.
- Consumer never marks complete before durable side effects finish.

### 13.2. Out-of-Order Events

Deliver revision 43 before revision 42:

```text
Initial watermark = 41
Receive revision 43 -> watermark = 43
Receive revision 42 -> watermark stays 43
```

Assert neither Redis watermarks nor local pod state regress. If events carry non-commutative deltas, enforce broker partitioning or per-aggregate serialization; `max` works only for monotonic version semantics.

### 13.3. Stale Loader Race

Use `CountDownLatch` to enforce ordering:

1. Loader A reads source revision 41 and pauses.
2. Writer commits revision 42 and writes outbox.
3. Consumer advances watermark to 42.
4. Loader A resumes and tries to publish revision 41.
5. Atomic compare-and-publish rejects v41.
6. Subsequent readers return only v42 or a controlled retry.

Run repeatedly and assert the final response, not merely that Redis DEL ran.

### 13.4. Multi-Pod L1 Fan-Out

Start two independent application contexts/cache instances:
- Warm both on revision 41.
- Emit revision 42 event.
- Both L1s must invalidate or switch to the new namespace within SLA.
- Disconnect one pod from broadcast, emit an event, then reconnect.
- Durable replay/reconciliation must catch and fix the stale watermark.

Testing a single Caffeine instance never proves fleet-wide invalidation.

## 14. End-to-End Failure Matrix

| Failure Point | Source / Outbox State | Required Behavior |
| --- | --- | --- |
| DB transaction rolls back | Source and outbox roll back | No event emitted |
| Commit succeeds | Source + outbox durable | Relay will deliver |
| Relay cannot reach broker | Outbox pending | Retry/backoff |
| Broker acks, relay crashes before mark | Event may resend | Idempotent consumer |
| Consumer crashes before side effect | Message unacked/retried | Safe retry |
| Consumer finishes side effect, ack fails | Duplicate delivery | Idempotent |
| Redis invalidation times out | Event incomplete or work item saved | Retry/reconcile |
| One pod misses broadcast | L1 still stale | Replay/reconcile/version check |
| Older event arrives late | Watermark already higher | Never downgrade version |
| Old loader publishes late | Lower source revision | Fencing rejects |
| Poison event/new schema | Consumer cannot parse | Quarantine/DLQ + alert |
| Outbox backlog grows | Event lag climbs | Scale relays/repair broker |
| Redis down | L2 unavailable | Bounded fallback; avoid flooding source |
| Source down | Cannot refill | Serve stale only within grace window |
| Full cache clear | Many concurrent MISSes | Bulkheads/controlled prewarm |

## 15. Observability and SLOs for Invalidation

Hit rate never shows how fast caches pick up invalidations after commit. Instrument the outbox pipeline too.

### 15.1. Metrics

| Metric | Meaning |
| --- | --- |
| `outbox_pending_events` | Unpublished events |
| `outbox_oldest_pending_age_seconds` | Age of oldest pending event |
| `outbox_publish_attempts_total` | Relay publish attempts |
| `outbox_publish_failures_total` | Broker/network failures |
| `outbox_publish_latency_seconds` | Commit/outbox creation to broker ack |
| `consumer_lag_seconds` | Broker event to consumer |
| `cache_invalidation_lag_seconds` | Source commit to cache invalidation |
| `cache_invalidation_duplicates_total` | Duplicate events seen |
| `cache_invalidation_out_of_order_total` | Events below current watermark |
| `cache_stale_publish_rejected_total` | Loaders rejected by fencing |
| `cache_stale_served_total` | Stale responses served inside grace |
| `cache_origin_load_total` | Source loads after MISS/error |

Metric names are examples. Avoid high-cardinality labels like event ID, SKU, tenant ID, or raw keys. Log correlation IDs in structured logs with retention/access controls instead of putting them on metrics.

### 15.2. Invalidation Lag Is a Key Freshness Metric

Definition:

```text
invalidation_lag =
  cache_invalidation_applied_at
  - source_transaction_committed_at
```

Measure p50/p95/p99 and maximum age. When events fail to apply, rely on oldest pending/consumer lag to detect stalls; measuring histograms only on successful applies hides growing backlogs.

### 15.3. Illustrative SLO Example

```text
99% committed catalog changes invalidated across all serving pods
within 10 seconds

No cache response below the observed minimum revision
after a reader has acknowledged that revision

Outbox oldest pending age < 30 seconds
```

Thresholds are illustrative. If the business requires 1-second or strict revocation guarantees, asynchronous outbox alone may not suffice; use stronger synchronous read/write protocols.

### 15.4. Alerts by Symptom and Cause

- Oldest outbox age climbs: relay stalled or broker failing.
- Publish failures climb: broker/network/auth issue.
- Consumer lag climbs: consumer throughput or poison event.
- Invalidation lag climbs while broker lag is low: slow Redis/L1 fan-out.
- Rejected stale publishes climb: slow loaders, replica lag, or races.
- Stale served climbs: outage fallback active; verify hard deadlines/grace.
- Duplicates spike: relay ack/lease churn or consumer restarts.
## 16. Runbook When Post-Commit Invalidation Breaks

### 16.1. Outbox Backlog Grows Continuously

1. Check pending row count and oldest event age.
2. Inspect relay health, expired leases, and worker concurrency.
3. Inspect broker availability, auth, quotas, and publish latency.
4. Separate transient errors from poison/schema errors.
5. Scale relay throughput boundedly; avoid unbounded batch sizes.
6. Check indexes and query plans for the pending scan.
7. Confirm per-aggregate events do not reorder if deltas require order.
8. Keep unpublished rows intact; never delete them just to make dashboards look healthy.
9. After recovery, watch consumer lag and invalidation lag return to normal.

### 16.2. Consumers Process Events Yet One Pod Stays Stale

1. Identify the pod/instance and its observed generation watermark.
2. Check broadcast subscriptions, consumer group semantics, and disconnect windows.
3. Verify whether the event ID/revision was acked by consumers.
4. Check local invalidation metrics and handler errors.
5. Run reconciliation against the authoritative generation.
6. Invalidate exact affected namespaces/keys on the lagging pod.
7. If strict freshness was breached, enable controlled bypass/authoritative reads per incident policy.
8. Avoid wiping all of Redis or the entire L1 fleet when targeted repair suffices.

### 16.3. Cache Turns Stale After Consumer Invalidated

1. Check whether an old loader was still in flight.
2. Compare cached `sourceVersion` against the watermark.
3. Check whether publish paths use atomic fencing or bare DEL + SET.
4. Verify readers recheck generation before returning.
5. Reject stale values and reload within origin budgets.
6. Add a regression test forcing the old loader to finish after the new event.
7. Watch `stale_publish_rejected` and `stale_served` after deploying the fix.

### 16.4. Broker or Redis Outage

- Outbox rows keep accumulating durably in the database.
- Alert on oldest pending age before breaching the freshness SLA.
- Keep the write path available as long as outbox inserts stay inside source transactions and the DB has capacity.
- Cap outbox growth/retention to avoid exhausting disk.
- Never turn Redis errors into unbounded cache MISSes.
- Use local Caffeine only when version/freshness policies allow; never assume stale L1 is safe by default.
- On recovery, replay respecting order/version semantics while throttling consumer throughput.
- Monitor origin load to prevent refill stampedes.

### 16.5. Dead-Letter Queue and Replay

- DLQ entries must keep event ID, aggregate key, sourceVersion, schema version, and safe error codes.
- Never alter historical payloads casually; when consumer schemas evolve, support backward compatibility or versioned transforms.
- Replay must be idempotent and monotonic.
- Before replaying, check if the event is still relevant or already superseded by newer source revisions.
- For old invalidation events, applying watermark `max` is normally safe; for delta events, verify ordering and sequence gaps.
- Audit who triggered replay and its outcome.

## 17. Integrated Scenario: Product Update and Cache Invalidation

A catalog service runs 8 pods. Each pod has Caffeine L1; Redis is L2; PostgreSQL is the source. Product `SKU123` sits at revision 41. An admin updates price and active status.

### 17.1. Assumed Numbers

```text
Write transactions:             80/s peak
Read requests:                4,000/s peak
Caffeine local hit:              88%
Redis hit on L1 misses:           90%
Freshness target:                10 seconds
Outbox relay batch:               100 events
Consumer replicas:                 4
```

These figures are for analytical discussion, not benchmarks or production settings.

### 17.2. Proposed Design

- Product row updates price, active flag, and cache revision 42 inside one transaction.
- Outbox row `ProductChanged` revision 42 inserts inside the same transaction.
- Transaction commit makes both source change and event intent durable together.
- Relay claims pending rows and publishes broker messages keyed by aggregate `SKU123`.
- Consumers advance the minimum watermark to 42 via atomic max.
- Redis/L2 invalidates old projections or switches to revision 42 keys.
- Every pod receives broadcasts/replays and invalidates matching L1 entries.
- Readers that observed revision 42 only serve snapshots at revision 42 or higher.
- Search/query caches advance generation if active status/price alters membership/counts.
- Relay/consumer lag and L1 fan-out must fit inside the 10-second freshness budget.

### 17.3. Discussion Points

1. If the DB commits successfully while the broker is down, should the write API return success?
2. Must the outbox row be written in the same transaction as the product?
3. If the relay publishes successfully yet crashes before marking, how are duplicates handled?
4. If a shared consumer group delivers an event to only one pod, how do the other pods' L1 caches invalidate?
5. If a loader reads revision 41 before the update and publishes after event 42, where is the fence?
6. If the admin's next request needs read-your-writes, must it wait for the entire fleet to invalidate?
7. If the 10-second freshness target is breached, how does the system alert/bypass?
8. If schema v1 events were emitted before consumer v2 rolled out, how is compatibility preserved?

### 17.4. Sample Answers

1. Yes, return success once source + outbox commit if the API contract is eventual consistency and the outbox pipeline is monitored. If the business requires fleet caches updated before acknowledging, build a synchronous barrier; never infer that from outbox alone.
2. Yes. Without sharing one transaction, the post-commit crash window returns.
3. At-least-once is expected; consumers are idempotent on event ID and revision, and side effects support retries/reconciliation.
4. Use true fan-out (per-instance subscriptions/groups or an invalidation service) plus reconciliation. A competing-consumer group does not broadcast to all pods.
5. Atomic compare-and-publish/version watermarks, versioned keys, and post-load generation rechecks.
6. Not necessarily. Return the committed representation directly or attach `minimumRevision` to the writer's next read, bypassing cache if it lags behind that revision.
7. Alert on oldest outbox age/consumer lag/invalidation lag; apply controlled bypass/authoritative reads per policy while respecting origin budgets.
8. Include schema versions on events, support backward compatibility in consumers, follow expand/contract rollouts, DLQ unparseable events, and replay once consumers support them.

## 18. Pre-Production Design Review Checklist

1. Do source mutations and outbox rows share the exact same database transaction?
2. Are events published strictly after commit?
3. Are `AFTER_COMMIT` callbacks ever mistaken for durable delivery?
4. Do outbox relays use safe leases/claims across multiple workers?
5. When broker ack succeeds and mark fails, can consumers handle duplicates idempotently?
6. Are event IDs and aggregate revisions separated?
7. Do consumers ignore older out-of-order events without lowering watermarks?
8. Are Redis watermark updates atomic?
9. Are old loaders fenced before publishing?
10. Do readers validate versions before returning cached values?
11. Are query caches depending on the aggregate invalidated/versioned?
12. Do all L1 pods receive invalidations or reconcile?
13. Does the consumer group topology genuinely broadcast?
14. Are outbox backlog, oldest age, broker lag, and invalidation lag instrumented?
15. Do DLQ/replay/retention have owners and runbooks?
16. Are cache ERROR, source ERROR, and MISS distinguished?
17. Does stale-if-error enforce hard deadlines/grace windows?
18. Do read-your-writes and strict freshness have dedicated contracts?
19. Does outbox DB storage have quotas/indexes/cleanup?
20. Do tests cover rollback, commit, crash, duplicates, reordering, races, and multi-pod?
21. Are canary/rollback plans ready when changing consumer schemas or invalidation paths?
22. Does reconciliation handle missed events or pod restarts?
23. Are event payloads free of unnecessary sensitive data?
24. Can the source load budget absorb replays or cold-cache recovery?

## 19. Self-Practice Questions and Answers

### 19.1. Questions

1. Why can invalidating before commit cause caches to store stale data again?
2. Which failure does an `AFTER_COMMIT` callback solve, and which does it leave unsolved?
3. Why is publishing events before commit dangerous?
4. What atomicity guarantee does a transactional outbox provide?
5. Does an outbox guarantee events are delivered strictly once?
6. Why does a relay crashing after broker publish and before marking create duplicates?
7. Should consumers deduplicate with event ID or `sourceVersion`?
8. Why do we need both event ID deduplication and monotonic watermarks?
9. Does one shared consumer group across 8 pods broadcast to all L1 caches?
10. Why is Redis Pub/Sub insufficient for durable invalidation?
11. How do generation/versioned keys neutralize stale loaders?
12. Why doesn't bare `DEL` stop an old loader from writing stale values back?
13. When is atomic compare-and-publish required?
14. Does an outbox guarantee strict immediate consistency?
15. How can admin read-your-writes be supported?
16. If a consumer commits its inbox record and crashes before Redis DEL, what happens and how do you fix it?
17. Why might query caches require separate generations?
18. Which metrics capture the freshness pipeline better than hit rate?
19. When the broker goes down, what should write transactions do?
20. Why does replaying old events require checking event semantics before applying?

### 19.2. Short Answers

1. Concurrent readers see a MISS pre-commit, read the old committed row, and refill the old value.
2. It prevents callbacks from running on rollbacks; it does not prevent process crashes after commit and before the callback runs.
3. Consumers can invalidate and refill from an uncommitted DB state.
4. Source mutation and event intent/outbox row commit together or roll back together in one DB transaction.
5. No. Relays/brokers typically deliver at-least-once; consumers must tolerate duplicates.
6. The broker received the message, yet the outbox row remains pending, so the relay re-sends it.
7. Event ID identifies duplicate messages; `sourceVersion` guards ordering/freshness. Both are needed.
8. Event ID dedupe does not stop a different-ID older-revision event arriving late from regressing state.
9. No; competing consumers distribute messages across members.
10. Disconnected pods lose messages; there is no built-in durable replay.
11. New readers target the new revision namespace while old loaders write only to old namespaces; reader version checks still apply.
12. Loaders started before `DEL` can still execute `SET` after `DEL`.
13. Whenever publishing values can race with watermark advances and requires atomic check + write.
14. No; outbox makes event intent durable, while relay delivery and consumer application remain asynchronous.
15. Return the committed representation or carry `minimumRevision` and bypass/read authority whenever caches lag behind.
16. Never mark complete early; use idempotent side effects + retries/reconciliation or consumer-side outboxes.
17. Product updates can alter search/list membership, order, counts, and facets—not just entity details.
18. Outbox oldest age, publish/consumer lag, invalidation lag, stale served/rejected, and `sourceVersion` mismatches.
19. Write source and outbox row atomically; once DB/outbox commits, the relay retries when the broker recovers.
20. Invalidation events can apply idempotently via max revision; delta events may require strict ordering and gap detection.

## Key Takeaways

**Coordinating source transactions with post-commit invalidation events** requires separating commit points, event intents, and cache side effects. Invalidating before commit lets concurrent readers refill old snapshots; `AFTER_COMMIT` callbacks avoid that pitfall yet remain vulnerable to process crashes. A transactional outbox writes source mutations and event rows in the same database transaction, and relays deliver at-least-once; consumers must be idempotent, handle duplicate/out-of-order arrivals, and advance versions/generations monotonically. For multi-pod Caffeine L1 caches, use genuine fan-out or reconciliation—competing-consumer groups do not broadcast to every JVM. Because `DEL` cannot block stale loaders from writing back values, pair it with versioned namespaces, watermark fencing, and post-load rechecks. Outboxes deliver eventual consistency, not immediate consistency; read-your-writes and revocations need dedicated contracts/read barriers. Instrument outbox backlogs, oldest pending age, broker/consumer lag, invalidation lag, rejected stale publishes, and stale serves; test rollbacks, commits, crashes, duplicates, races, pod disconnects, and recovery before production.
