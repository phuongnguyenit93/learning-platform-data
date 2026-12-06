# The Transactional Outbox Pattern for Cache Synchronization Events

> **Chapter:** Transactions  
> **Module:** DATA_CACHING  
> **Focus:** Ensuring *cache synchronization intent is never lost* when source data commits, while designing consumers that tolerate failures, redeliveries, and out-of-order arrivals without letting the cache serve wrong versions.

## Learning Objectives

After this lesson, you will be able to:

1. Explain which gap between database writes and invalidation/refresh event emission the **transactional outbox** solves.
2. Clearly define the **atomic scope of the DB transaction**, write acknowledgment points, and the asynchronous phase that can still lag.
3. Design an outbox table, write business changes and outbox rows in the same database, and publish via polling relay or CDC.
4. Handle **at-least-once** delivery, duplicate events, out-of-order events, retries, poison messages, and disconnected consumers.
5. Design cache events carrying sufficient keys/revisions/dependencies without leaking sensitive data, coordinating across Redis, Caffeine L1, and Spring Cache.
6. Test critical races among writers, loaders, invalidations, and fallbacks; measure end-to-end from DB commit until users stop seeing stale versions.

## 1. Problem: The DB Committed, Yet the Cache Is Still Stale

Suppose a product service keeps authoritative state in PostgreSQL and uses Redis for reads. A rename request executes:

```text
1. UPDATE products ... ; COMMIT
2. redis.del("product:t42:p17")
3. Return result
```

If step 1 succeeds yet the application dies before step 2, the old Redis copy remains. It disappears only when TTL, eviction, or another repair path triggers. For data with strict freshness requirements, this can violate the business contract.

Reversing the order does not solve it either:

```text
1. redis.del("product:t42:p17")
2. UPDATE products ... ; COMMIT
```

Between the two steps, a reader can miss, load the **old** value from the DB, and store it back into the cache. If the DB rolls back, the application also bears the fallout of premature invalidation.

**Core issue:** two independent systems—a SQL database and Redis/broker—do not share an atomic transaction automatically. Calling two APIs sequentially or adding a transaction annotation in application code does not close this gap.

Transactional outbox solves the crucial piece: **if the DB commits the business change, the metadata needed to process the cache event is durably committed inside the same DB transaction**.

It **does not** automatically make cache updates instantaneous, and **does not** create an atomic transaction across PostgreSQL, Redis, and every JVM.

## 2. What Is a Transactional Outbox?

**Transactional outbox** is a design pattern where the writer updates business data and inserts an event record into an *outbox* table **within the same transaction on the authoritative data store**. Another component, commonly called a **relay/publisher**, reads committed records and forwards them to a broker or cache-sync consumer.

```mermaid
flowchart LR
    A["HTTP write request"] --> B["DB transaction"]
    B --> C["Mutate record + INSERT outbox"]
    C --> D["COMMIT"]
    D --> E["Relay: polling or CDC"]
    E --> F["Broker / event consumer"]
    F --> G["Redis L2 invalidate/refresh"]
    G --> H["Caffeine L1 invalidate"]
    E -. "Retry on failure" .-> E
```

Inside the database transaction:

- If the transaction **rolls back**, both the business change and the outbox record roll back together.
- If the transaction **commits**, the outbox record survives for the relay to process once services or networks recover.
- The relay may emit events **multiple times** across timeouts or crashes, so consumers must be idempotent and respect version ordering.

### Comparison with Direct Event Emission

| Approach | If Process Dies After DB Commit, Before Publish | Characteristics |
| --- | --- | --- |
| DB commit then call Redis | Invalidation may be lost | Simple, yet has a dual-write gap |
| Publish event before DB commit | Can emit events for rolled-back changes | Risks reading/loading uncommitted state |
| DB commit then send to broker | Publish may be lost post-commit | Non-atomic between DB and broker |
| **DB update + INSERT outbox in same transaction** | Publish intent persists in DB post-commit | Requires relay/retry/consumer; duplicate delivery is normal |
| Distributed transaction / 2PC | Depends on system support and characteristics | Complex; not natively available across DB, Redis, and broker |

The key shift is moving **event-emission state** inside the transaction boundary controlled by the database, rather than calling Redis synchronously inside SQL transactions.

## 3. Atomic Boundaries and Confirmation Contracts

Suppose the transaction updating a product and writing the outbox commits at `t0`:

```text
t0           DB COMMIT product revision 30 + outbox event
t0 + 20 ms   HTTP returns write success
t0 + 80 ms   Relay picks up event
t0 + 130 ms  Consumer invalidates Redis
t0 + 170 ms  L1 caches receive invalidation
```

Timestamps are illustrative. **At t0, the source changed yet caches can still hold stale copies.**

Distinguish three commitments:

1. **DB committed + event durable:** source mutation and cache-sync intent are durably saved per the DB transaction.
2. **Event delivered/processed:** the relay or consumer acknowledged part of the pipeline. Broker acceptance does not prove every cache updated.
3. **Read-path freshness:** after a defined point, relevant read paths genuinely stop returning old revisions—or bypass/reject when unable to verify.

Transactional outbox directly delivers **level 1**. Achieving levels 2 and 3 also requires consumers, versioning, monitoring, incident handling, and read policies.

### Read-Your-Writes Does Not Appear Automatically

A client calling `PUT /products/p17`, getting HTTP 200 right after DB commit, and then calling `GET /products/p17` can still hit cached v29 before the relay runs. If the business requires **immediately seeing one's own write**, add one of these mechanisms:

- Return revision 30 in the write response and require the read path to accept at least revision 30.
- Bypass cache and read the authoritative source during the post-write session.
- Wait for sufficiently scoped invalidation confirmation with an explicit timeout and fallback.
- Use snapshots/versioned keys selected by readers from trusted version metadata.

Never document in API contracts that "synchronous write success means all Redis/Caffeine nodes hold the new version" solely because an outbox exists.

## 4. Architectural Components

| Component | Responsibility | Failures to Observe |
| --- | --- | --- |
| **Write service** | Validate, authorize, update DB, and write outbox in one transaction | Rollbacks, optimistic-lock conflicts, transaction timeouts |
| **DB/business table** | Store official state and source revision | Transaction conflicts, failovers, replica lag |
| **Outbox table** | Persist events needing post-commit processing | Table growth, indexing/retention, write errors |
| **Relay/publisher** | Read committed outbox rows, forward events to broker or consumer | Lag, crashes, duplicate publishes, lease timeouts |
| **Broker** (if used) | Buffer and distribute events per delivery contract | Backlogs, retries, ordering/partitions, disconnects |
| **Cache consumer** | Compute affected keys, invalidate/refresh, and ACK processing | Redis timeouts, stale events, missing dependencies, serializer errors |
| **L1 invalidation** | Remove stale entries in each instance's JVM cache | Offline instances, non-durable events, stale versions |
| **Repair/audit** | Detect and fix drift after incidents or lost events | Origin overload, false positives, writer races |

You can omit the broker and let the relay call the cache consumer directly. Regardless of topology, **where an event is marked processed** must be defined precisely so it is never marked complete before mandatory operations finish.

## 5. Designing Events for Cache Synchronization

Events must carry enough information for consumers to **compute the affected key scope** and **distinguish old vs. new versions**.

Minimal event example:

```json
{
  "eventId": "8e0f0a12-7aa8-4ccc-903b-2ed8c0b3c019",
  "eventType": "PRODUCT_CHANGED",
  "eventSchemaVersion": 1,
  "tenantId": "t42",
  "aggregateType": "PRODUCT",
  "aggregateId": "p17",
  "aggregateRevision": 30,
  "projectionVersion": "product-v3",
  "occurredAt": "2026-12-05T09:00:00Z"
}
```

Field meanings:

- `eventId`: unique event ID for deduplication/retries.
- `eventType`: `CREATED`, `UPDATED`, `DELETED`, or an explicit domain event.
- `tenantId` and `aggregateId`: identify exact data scope; verify worker authorization.
- `aggregateRevision`: version order **issued by the authoritative source** within the aggregate scope.
- `eventSchemaVersion`: schema of the event itself, separate from cache key/value schemas.
- `projectionVersion`: assists routing or invalidation when DTO construction changes.
- `occurredAt`: for observability; **do not** equate with exact commit time if generated prior to commit.

Keep messages as small as possible while preserving semantics. For cache-aside, **events carrying identity + revision for invalidation** are usually safer and easier to evolve than broadcasting full DTOs requiring serializer/schema lockstep across consumers.

Never put passwords, tokens, sensitive user info, or full payloads in events unnecessarily. Brokers, outboxes, logs, and backups often retain events longer than caches retain entries.

### Cache Identifiers and Dependencies

A single product update can affect:

```text
product:v3:t42:p17:vi-VN
product:v3:t42:p17:en-US
catalog-list:v5:t42:category-8:vi-VN
search-results:v4:t42:<filterDigest>
```

A `PRODUCT_CHANGED` event alone does not list every search query containing that product. Design **dependency maps, group generations, or scoped invalidation** rather than assuming deleting the detail key suffices.

## 6. Illustrative PostgreSQL Schema

Suppose products are aggregates with monotonically increasing revisions:

```sql
CREATE TABLE products (
    tenant_id TEXT NOT NULL,
    product_id TEXT NOT NULL,
    name TEXT NOT NULL,
    revision BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, product_id)
);

CREATE TABLE cache_outbox (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_id UUID NOT NULL UNIQUE,
    tenant_id TEXT NOT NULL,
    aggregate_type TEXT NOT NULL,
    aggregate_id TEXT NOT NULL,
    aggregate_revision BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    event_schema_version INT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    -- Example fields for a polling relay:
    available_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    lease_until TIMESTAMPTZ,
    claimed_by TEXT,
    attempts INT NOT NULL DEFAULT 0,
    delivered_at TIMESTAMPTZ
);

CREATE INDEX cache_outbox_pending_idx
    ON cache_outbox (available_at, id)
    WHERE delivered_at IS NULL;
```

In this schema:

- `id` supports pagination/polling. **Monotonic IDs do not prove strict commit order** across concurrent transactions; consumers still need `aggregateRevision`.
- `created_at` is assigned during the transaction, **not a DB-guaranteed commit timestamp**.
- `lease_until/claimed_by/attempts` support multi-worker polling examples.
- `delivered_at` must be interpreted per contract: broker-acknowledged versus directly processed by cache consumer; those two milestones **are not identical**.
- This table lacks partitioning/historical cleanup policies. Production must design retention, archiving, and indexes based on volume.

High-volume systems with millions of events daily should consider partitioning/retention so the outbox does not bottleneck storage or WAL writes. If one domain transaction emits multiple events, define IDs, logical ordering, and per-type deduplication rules.

## 7. Write Path: Two Mutations in One Transaction

Illustrative SQL (parameters bound by the application):

```sql
BEGIN;

UPDATE products
SET name = :new_name,
    revision = revision + 1
WHERE tenant_id = :tenant_id
  AND product_id = :product_id
  AND revision = :expected_revision
RETURNING revision;

-- If UPDATE does not return exactly one row: ROLLBACK, do not write outbox.
-- Assume the retrieved new revision is :new_revision.

INSERT INTO cache_outbox (
    event_id, tenant_id, aggregate_type, aggregate_id,
    aggregate_revision, event_type, event_schema_version, payload
) VALUES (
    :event_id, :tenant_id, 'PRODUCT', :product_id,
    :new_revision, 'PRODUCT_CHANGED', 1, :payload_json
);

COMMIT;
```

**Transactional invariant:**

> A product mutation must never commit **without** its corresponding outbox record for a change needing cache synchronization, provided both execute inside the same successful DB transaction.

If the outbox INSERT fails, the transaction must roll back the product update as well. If the database uses separate datasources or transaction managers for the two tables, that invariant **no longer holds automatically**.

Also test revision conflicts: if two write requests supply the same expected revision, one may succeed while the other must handle an optimistic-lock conflict instead of silently overwriting data and generating out-of-order events.

### Why Not Call Redis Directly Inside the Transaction?

Holding a SQL transaction open while waiting on Redis or a broker:

- Lengthens transactions, holding locks and connections longer.
- Still diverges if Redis succeeds and SQL subsequently rolls back.
- Does not make DB and Redis atomic merely because cache calls sit inside `@Transactional`.

Transactional outbox moves event emission outside the commit critical path, trading immediate calls for **eventual propagation** and explicit monitoring/repair.

## 8. Spring Boot: Writing Business Changes and Outbox in One Transaction

Illustrative code using Spring and `NamedParameterJdbcTemplate`. DTO/result classes and HTTP mapping are defined by the application; the snippet focuses on operation ordering.

```java
import java.util.Map;
import java.util.UUID;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductCommandService {
    private final NamedParameterJdbcTemplate jdbc;

    public ProductCommandService(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public long rename(
            String tenantId, String productId,
            long expectedRevision, String newName) {

        Long newRevision = jdbc.queryForObject(
            """
            UPDATE products
               SET name = :name, revision = revision + 1
             WHERE tenant_id = :tenant
               AND product_id = :product
               AND revision = :expected
             RETURNING revision
            """,
            Map.of(
                "name", newName,
                "tenant", tenantId,
                "product", productId,
                "expected", expectedRevision
            ),
            Long.class
        );
        // If no row matched, queryForObject throws an exception:
        // map optimistic-lock conflicts to HTTP 409 at the API boundary.

        jdbc.update(
            """
            INSERT INTO cache_outbox (
                event_id, tenant_id, aggregate_type, aggregate_id,
                aggregate_revision, event_type,
                event_schema_version, payload
            )
            VALUES (
                :eventId, :tenant, 'PRODUCT', :product,
                :revision, 'PRODUCT_CHANGED', 1,
                CAST(:payload AS jsonb)
            )
            """,
            Map.of(
                "eventId", UUID.randomUUID(),
                "tenant", tenantId,
                "product", productId,
                "revision", newRevision,
                "payload", "{}"
            )
        );
        return newRevision;
    }
}
```

**Requirements when applying this example:**

1. Both statements must enlist in the **same transaction manager and same database**. Connections/transactions must be managed properly by Spring; transactions do not apply across self-invocations under standard proxy configuration.
2. `tenantId`/`productId` must be validated and authorized; keys/tenants must never come from untrusted headers bypassing access controls.
3. Real event payloads should include required metadata or enough context for consumers to look up; here `{}` is a placeholder.
4. `@Transactional` does not enlist Redis or brokers. The relay runs independently **after DB commit**.
5. At the API, responses may return the new revision and a status indicating source data committed; **never** claim "all caches are already synchronized."

### Why Does `@TransactionalEventListener(AFTER_COMMIT)` Not Replace Outbox?

After-commit listeners are useful to **promptly wake up** work, yet if the process dies right after commit and before the listener finishes, emission intent kept solely in memory is lost. Outbox persists the work in the DB so relays recover after restarts. You can use an after-commit callback as a *relay wake-up signal* without treating the callback as the sole source of durability.

## 9. Polling Relay: Reading Committed Events

A polling relay periodically fetches unprocessed outbox events, claims a batch, and forwards them to the broker/consumer.

PostgreSQL example using `FOR UPDATE SKIP LOCKED` so multiple workers do not claim the same rows **at the exact moment of the claim transaction**:

```sql
WITH selected AS (
    SELECT id
      FROM cache_outbox
     WHERE delivered_at IS NULL
       AND available_at <= now()
       AND (lease_until IS NULL OR lease_until < now())
     ORDER BY id
     FOR UPDATE SKIP LOCKED
     LIMIT 100
)
UPDATE cache_outbox AS o
   SET claimed_by = :worker_id,
       lease_until = now() + INTERVAL '30 seconds',
       attempts = attempts + 1
  FROM selected
 WHERE o.id = selected.id
RETURNING
    o.id, o.event_id, o.tenant_id, o.aggregate_id,
    o.aggregate_revision, o.event_type, o.payload;
```

**Conceptually sound workflow:**

1. Claim a batch inside a **short transaction**, committing the lease.
2. Outside the claim transaction, send each event to the broker or run consumers with timeouts/bounded concurrency.
3. Set `delivered_at` only after receiving a **meaningful ACK matching the target guarantee tier**.
4. On failure, schedule `available_at` with retry/backoff, releasing or letting the lease expire cleanly.
5. When a worker dies, the lease expires and another worker picks up the event, producing potential duplicate deliveries.

**Lease race note:** worker A's lease may expire while it is still publishing, even as worker B claims the same event. Hence you need stable event IDs, idempotent consumers, and revision-aware cache actions. Claiming with `SKIP LOCKED` **does not provide exactly-once processing**.

Never keep a DB transaction open across slow broker/Redis network calls; long locks and connection pool pressure can starve writes. Extend leases cleanly if processing runs long, checking owner/lease tokens on ACK so a stalled old worker cannot mis-mark a re-claimed row.

### Proper ACK Timing

When publishing to a broker:

```text
DB outbox -> publish -> broker ACK -> mark delivered_at
```

If the process dies **after broker ACK yet before marking `delivered_at`**, the relay replays the event. That is normal duplicate behavior.

If the relay calls Redis directly, ACK the outbox only after invalidation/repair commands meet acceptance criteria; if Caffeine L1s also need notification, Redis ACK alone does not mean all L1s processed it.

## 10. CDC Relay (Change Data Capture)

Another option uses CDC to read committed changes from the DB transaction log—for instance, a CDC platform forwarding outbox `INSERT` records to a broker.

Potential advantages:

- Avoids continuous application polling on the outbox table.
- Can reduce table query overhead at high event rates and integrates cleanly with streaming ecosystems.
- Uses the commit log to capture committed changes per connector capabilities.

Risks and work still required:

- Connectors, replication slots/log retention, brokers, and event schemas require dedicated operations.
- Failovers/restarts can emit duplicates or replays; idempotency remains mandatory.
- Cross-aggregate, partition, and topic ordering does not automatically give global order.
- If a connector lags far behind, caches stay stale; lag monitoring and bypass/repair paths are required.
- Never equate "CDC saw the commit" with "every reader already sees the new revision."

**Choosing polling vs. CDC:** base it on throughput, operational maturity, target latency, WAL volume, complexity, and replay needs. Both still uphold the core rule: **business update and outbox record commit atomically**.

## 11. Consumers: Invalidate or Refresh?

Upon receiving `PRODUCT_CHANGED(t42, p17, revision 30)`, consumers generally take one of two paths.

### 11.1. Invalidate by Key

Compute affected keys and delete them:

```text
event: PRODUCT_CHANGED(t42,p17,30)
  -> invalidate product detail variants
  -> invalidate category/list dependencies
  -> publish invalidation to L1
  -> next read loads source
```

**Pros:** no need to construct DTOs inside the consumer; avoids writing stale event payloads. Integrates cleanly with cache-aside.

**Limits:** requests right after deletion miss and add origin load; mass deletes need single-flight/rate limits. A loader that read v29 **before** invalidation can still finish late and restore v29 unless guarded by version/generation.

### 11.2. Eager Refresh/Materialize

The consumer reads the source and puts the new revision's payload into cache.

**Pros:** hot keys hit immediately after sync, avoiding some cold misses.

**Limits:** consumers must assemble exact projections, locales, and dependencies; increases DB load immediately on writes. Reading from a lagging read replica can populate an older version; late old events can write backward.

**Usually suitable default:** invalidation is safer by default for complex derived views; refresh requires revision-aware publishing and measuring gains against cost. Either way, align the choice with freshness contracts and the hot-key working set.

## 12. At-Least-Once: Handling Duplicate Events Is Mandatory

Outbox with relay retries effectively provides **at-least-once delivery**, not exactly-once.

Example:

```text
t0  Relay sends event E30 to broker
t1  Broker persists successfully, yet ACK response drops
t2  Relay times out, leaves outbox unmarked
t3  Relay retries E30
t4  Consumer receives E30 a second time
```

A proper consumer must:

1. Attach the **exact same `eventId`** across all retries.
2. Treat repeated `DEL`/invalidations of a key as benign.
3. For auxiliary business logic, avoid non-idempotent side effects on duplicate events.
4. For refreshes, compare `aggregateRevision` so older revisions never overwrite newer ones.
5. If using an inbox/dedup table, enforce uniqueness by event ID and **align the atomic boundary** between recording completion and mutating target state.

If a consumer inserts into `processed_events` first and crashes before invalidating Redis, retries get skipped and the cache stays stale. Design deduplication alongside target state transitions or rely on safely replayable idempotent steps; **"saw ID" does not equal "finished invalidation."**

## 13. Out-of-Order: Newer Revision Arrives Before Older Revision

Suppose the DB commits revision 30 then 31, yet events arrive at the consumer as:

```text
Event E31 -> arrives first
Event E30 -> arrives second (retry/broker partition/slow job)
```

If the consumer **blindly overwrites with the event payload** without version checks, v30 can overwrite v31.

### Distinguishing Two Policies

- **Unconditional invalidate:** a late old event causes extra misses by deleting the fresh entry without directly writing the old payload. Still, load races can restore stale data, and repeated deletes add load.
- **Conditional refresh:** publish only if the revision is no older than the current entry in the same domain/version; the check + write must be atomic at the cache.

Example if Redis stores values in a hash with a `revision` field:

```lua
-- KEYS[1] = cache key
-- ARGV[1] = event aggregateRevision
local current = redis.call("HGET", KEYS[1], "revision")
if current == false then
    return 0
end
if tonumber(current) < tonumber(ARGV[1]) then
    return redis.call("UNLINK", KEYS[1])
end
return 0
```

This script illustrates **revision-conditional invalidation**, preventing event v30 from deleting an entry already at v31.

**Mandatory limitations to understand:**

- Redis keys must be hashes containing the `revision` field as assumed; `HGET` does not work on plain string/JSON values.
- Ensure revisions belong to the same aggregate/version domain; list caches spanning multiple entities do not share one simple single-entity revision.
- An "empty key" state cannot retain a minimum revision. An old loader can still put v30 into an empty key; generation/fencing or source checks across all fill paths are needed.
- Version checks and edits must execute inside appropriate atomic operations. Redis Lua scripts do not turn DB and Redis into a single transaction.
- Delete events may need tombstones/delete revisions to stop old events from recreating deleted objects.

## 14. Remaining Race: Old Loader Writes Back After Invalidation

Outbox guarantees events are not dropped when the application crashes after commit, yet **does not stop an in-flight loader**:

```mermaid
sequenceDiagram
    participant R as Reader
    participant DB as DB
    participant W as Writer
    participant O as Outbox consumer
    participant Cache as Cache
    R->>Cache: Miss key K
    R->>DB: Load revision 29
    W->>DB: COMMIT revision 30 + outbox
    O->>Cache: Invalidate K
    Cache-->>O: ACK
    DB-->>R: Result revision 29
    R->>Cache: Put revision 29 with fresh TTL
    Note over Cache: Cache may hold stale data again!
```

Protection belongs on the **read and populate paths**, not solely in the consumer:

- Use source generations/versions to reject puts from old loaders.
- Ensure every cache write path (read-through, refresh, write-through, consumer) obeys the same non-regression rule.
- With versioned-key caches, readers must obtain the **current version** from a trusted source; version pointers themselves become stale if cached with long TTLs.
- For data requiring strong correctness, bypass the cache or verify a minimum revision before returning.

Checking only against a value currently stored in cache falls short whenever eviction or invalidation leaves the slot empty. In those cases, maintain a **current/min revision marker independent of entry lifetime**, or check the source at an appropriate step.

## 15. Deleted Objects, Negative Caches, and CREATE Events

Events must cover the full entity lifecycle:

| Event | What Might Remain in Cache? | What Must Be Handled |
| --- | --- | --- |
| **CREATE revision 1** | Negative `"NOT_FOUND"` entry | Invalidate negative cache; load fresh copy from source |
| **UPDATE revision 30** | Stale detail/list entries | Invalidate/refresh dependent keys accurately |
| **DELETE revision 31** | Revision 30 payload | Invalidate or place versioned tombstone |
| **RECREATE** same ID | Old tombstone or prior-lifecycle entry | Needs identity/generation distinguishing incarnations if revisions reset |

If a record is physically deleted, the source row may no longer exist to issue a revision for the DELETE event. A tombstone/change-sequence table or durable aggregate version registry may be needed. If recreating the same ID resets revision to 1, naive comparison `1 < 31` rejects a valid new record; use a **generation/incarnation ID** or non-reused version rules.

Never cache authorization outcomes as shared negative entries across tenants/users if keys omit access scope. Cache invalidation never replaces authorization.

## 16. When One Event Affects Many Keys

A single price update can stale:

- `product-detail:{tenant}:{id}:{locale}`
- `category-products:{tenant}:{category}:{locale}`
- `search-results:{tenant}:{filterDigest}`
- `cart-preview:{tenant}:{cartId}`
- `recommendations:{tenant}:{segment}:{modelVersion}`

When all affected query keys cannot be enumerated finitely, use:

1. **Group generations:** bump `catalogGeneration` so new requests use a fresh namespace/key.
2. **Dependency index:** track source → cache key relationships if cost and completeness are acceptable.
3. **Freshness-aligned TTLs:** act as a safety net, never pretending to provide strong consistency.
4. **Authoritative source reads** at critical decision points.
5. **Bounded regional invalidation** with stampede controls when exact key mappings do not exist.

Never run `KEYS search:*` on production Redis to clear every search query whenever a product changes. If key scanning is truly needed, use bounded `SCAN`, keeping in mind scanning the keyspace does not give an exact commit-aligned dependency map.

## 17. Redis L2 and Caffeine L1: Which Tiers Does Outbox Synchronize?

System example:

```text
DB + outbox -> broker -> Redis invalidator
                              |
                              +--> invalidation notification
                                      |
                                      +--> App A / Caffeine L1
                                      +--> App B / Caffeine L1
                                      +--> App C / Caffeine L1
```

If Redis deleted v29 yet App B missed the notification, B's Caffeine can keep serving v29. A single outbox event **does not automatically reach every L1**.

Choose and document the model explicitly:

| Approach | Pros | Limits |
| --- | --- | --- |
| Redis L2 only; skip L1 for sensitive data | Fewer divergence points, simpler | Adds a network hop per hit |
| Redis L2 + short L1 TTL | Fast local reads, partially bounds L1 age | No automatic bounded staleness relative to DB |
| Durable consumer per service group | Better ACK/backlog tracking | Needs groups/partitions and per-replica delivery strategy |
| Broadcast event to L1 instances | Fast reaction while connected | Non-durable broadcasts lose events when instances are offline |
| Version/generation check on read path | Reduces impact of missed L1 events | Needs trusted current-version source and check cost |

**Understand fan-out:** in many message brokers, a shared consumer group delivers each event to **one** group member, not every instance. If every L1 must receive invalidation, use proper broadcasts, per-instance groups with clear lifecycles, or version-checks/resyncs. Never assume "all three apps subscribe to the topic" means every app receives every message.

With Redis Pub/Sub, messages drop for offline subscribers. Pair with generation resyncs or bounded TTL/bypass on instance reconnect. A missed L1 event must never cause unbounded staleness.

## 18. Spring Cache: Outbox Does Not Replace Cache APIs and Vice Versa

Spring Cache provides `@Cacheable`, `@CacheEvict`, `@CachePut`, and `CacheManager` to manipulate caches. It **does not automatically persist outbox events with business transactions**, run relays, or provide atomic DB–Redis transactions.

A consumer receiving an event might call:

```java
public void onProductChanged(ProductChanged event) {
    // Simple key example; production must compute all affected keys.
    String key = event.tenantId() + ":" + event.productId();

    org.springframework.cache.Cache cache =
        cacheManager.getCache("product-details");

    if (cache != null) {
        cache.evict(key);
    }
}
```

This is a sketch omitting full classes/beans. In practice:

- If keys are generated via SpEL/`KeyGenerator`, consumers must reproduce the **exact** format, or an adapter must expose a shared key builder.
- `cache.evict(key)` affects the configured provider. If `CacheManager` is local Caffeine on one instance, it **does not evict other JVMs**.
- Multi-tier caches require coordinating both Redis L2 and Caffeine L1 consistently.
- Define consumer ACK timing, exception handling, and retries.
- Do not confuse `@Transactional`/`@CacheEvict` order with an automatic guarantee of "never losing events post-commit"; outbox ensures DB event durability, while consumer integration still needs proper design.

## 19. Retries, Poison Events, and Dead-Letter Queues

Distinguish three failure categories:

1. **Transient:** Redis timeouts, broker unavailable, database failover. Retry with exponential backoff and jitter.
2. **Invalid/incompatible data:** unrecognized event schema, undecodable payload. Never retry tightly forever; route to quarantine/DLQ for handling.
3. **Logic or consistency errors:** stale-revision event, missing dependencies, invalid tenant/key. Diagnose, skip cleanly if justified, or trigger conditional repair.

One permanently failing event must not block every subsequent event forever. Yet skipping it must not push staleness past business limits. Define per-aggregate/partition policies, allow newer events to supersede when safe, and keep a **read safety fallback** for critical data.

### Marking Success Is a Business Decision

For a consumer invalidating Redis and notifying L1, explicitly distinguish:

- Successful Redis `DEL/UNLINK` = Redis step complete.
- Broker ACK after Redis = broker need not redeliver for Redis, yet L1s may not all be cleared.
- All L1s ACKed or reliable version-checked reads = closer to serving fresh data.
- Verified source/reader staleness within budget = true end-to-end outcome to measure.

If the producer provides *at-least-once delivery* while L1 consumers are eventual, do not name a metric `cache_fully_synced_total` right after Redis ACKs.

## 20. TTL and Eviction Are Defenses, Not Event Delivery Mechanisms

When consumers lag, Redis entries with TTLs eventually expire. That helps, yet:

- TTL is not anchored to DB commit time.
- L1 can reset TTL when loading from stale Redis.
- Read-replica lag can refill stale copies after expiry.
- Slow async loaders can publish after invalidation.
- Negative caches or derived keys may not be covered by processed events.

Hence outbox + TTL does not prove more than "likely eventual convergence" without matching invariants, retries, and read fallbacks.

If the system requires "within 5 seconds after commit, reads see the new version," detect event lag and **stop serving unverified entries** before breaching the limit. A reconciliation job running every 10 minutes cannot enforce a 5-second bound.

### Capacity Impact

An outbox carries storage overhead: pending events, retained sent rows for auditing, retry metadata, indexes, WAL, and backups. If the relay stops, the table can grow rapidly and impact the primary business DB. Monitor backlogs and implement cleanup/partitioning/archiving of processed rows without prematurely deleting unconfirmed pending events.

## 21. SLOs and Practical Measurements

Illustrative operational target:

> 99.9% of committed configuration changes result in all read paths serving the new version within 5 seconds. When freshness cannot be confirmed, requests must bypass the cache or return an error per contract.

This is solely an **illustrative SLO**, not a universal hard guarantee. When business rules require every single request to see changes immediately, stronger consistency designs are mandatory; 99.9% does not replace strict guarantees.

### Metrics to Collect

| Metric | Purpose |
| --- | --- |
| `outbox_pending_events` | Count of undelivered/unACKed events |
| `outbox_oldest_pending_age_seconds` | Age of the oldest pending event |
| `outbox_publish_latency_seconds` | Time for relay to send and receive ACK |
| `outbox_delivery_attempts_total` | Attempts, retries, and duplicates |
| `outbox_dlq_total` | Events quarantined for unrecoverable errors |
| `cache_invalidation_errors_total` | Redis or L1 delete/refresh failures |
| `cache_invalidation_lag_seconds` | Elapsed time from recognized source commit until cache processes it |
| `cache_revision_mismatch_total` | Checked entries showing incorrect revisions |
| `cache_stale_served_total` | Requests actually served stale data relative to source |
| `cache_stale_age_seconds` | Age of served data relative to commit/snapshot reference |
| `cache_hit/miss/eviction` | Cache effectiveness and capacity pressure |
| `db_source_qps, api_latency_p95/p99` | Impact when invalidation increases misses |

**Timestamp caution:** `outbox.created_at` may be set before commit and is not the true commit timestamp. When measuring SLOs from commit, capture commit timing accurately or document error bounds on proxies instead of treating misleading timestamps as exact.

Metrics should break down by event/cache/consumer type using bounded label cardinality. Never use raw `tenantId`, `productId`, or user input as metric labels due to cardinality explosion and exposure risk.

## 22. Failure Scenarios to Rehearse

| Scenario | How to Simulate | Expected Outcome |
| --- | --- | --- |
| Outbox `INSERT` fails | Force write failure for event inside transaction | Business update rolls back; no commit without event |
| DB commit succeeds, app dies | Kill process post-commit before publish | Outbox retains committed intent; relay processes after restart |
| Broker ACK lost | Publish succeeds yet relay times out | Re-emitted safely; consumer handles idempotently |
| Worker lease expires | Pause long between claim and ACK | Another worker re-claims; no lost event |
| Out-of-order events | Deliver E31 then E30 | Cache revision does not regress |
| Consumer sees unknown schema | Inject undecodable payload | Quarantine/DLQ, alert, no infinite retry |
| Redis unavailable | Stop Redis during event handling | Retry/backoff; outbox not falsely ACKed |
| One Caffeine L1 offline | Disconnect invalidation channel on one instance | Resync/version check; never stale past contract |
| Slow old loader finishes late | Load v29; commit v30; invalidate; put v29 | Version/generation blocks reintroducing v29 |
| DB read replica lag | Primary v30, replica v29 | Do not refresh cache with v29 if min revision is 30 |
| Negative cache after CREATE | Cache NOT_FOUND then insert new record | Event clears negative entry |
| DELETE then old update replay | Delete revision 31, redeliver revision 30 event | Deleted entity does not resurrect |
| Multi-hour backlog | Stop relay long then recover | Oldest age tracked, throttling and read safety active |
| Rolling deploy of event schema | New producer emits while old consumer runs | Route/handle by schema version or pause safely |
| Outbox table growth | Accumulate pending rows | DB retains headroom; retention spares unprocessed rows |

For concurrency testing, deliberately drive diverse completion orders instead of sending sequential requests and hoping races happen.

## 23. End-to-End Example: Updating Shipping Rules

A rating service has:

- PostgreSQL storing rules by `tenantId + regionId` and revision.
- Redis L2 caching rules to lower DB load.
- Four Spring Boot replicas with Caffeine L1.
- An outbox consumer processing rule changes post-commit.
- Contract: after an admin's update is confirmed, new rating requests must use the new rule within **5 seconds** max; order checkout must verify authoritative rule/snapshot versions.

### Proposed Design

**Write path:**

1. Validate and authorize the change.
2. In the same PostgreSQL transaction, increment `rulesRevision` and INSERT a `SHIPPING_RULE_CHANGED` event.
3. Commit and return the revision in the response. Never claim caches finished updating on DB commit alone.
4. Relay reads committed outbox rows and publishes events with stable IDs.

**Event consumer:**

1. Verify event schema, tenant, region, and revision.
2. Invalidate or bump the generation of Redis rule caches.
3. Notify L1s; instances missing events rely on resync/version checks.
4. ACK per defined milestone, retry on failures, and prevent old events from overwriting newer revisions.

**Read path:**

1. Build keys covering tenant, region, rule version, and parameters truly affecting computation.
2. If a minimum accepted revision is present, reject entries below it.
3. If cache cannot verify freshness within the 5-second bound, bypass to authoritative source or fail gracefully while limiting origin load.
4. On cache fill, apply generation/version guards against slow old loaders.

**Checkout:** execute an authoritative transaction or verification step for rule version and amount at the decision point. A cache hit right after an outbox event **never replaces** that step.

### Complete Control Flow Diagram

```mermaid
flowchart TD
    A["Admin updates rule"] --> B["DB TX: update + outbox"]
    B --> C{"COMMIT?"}
    C -- "No" --> D["Rollback both"]
    C -- "Yes" --> E["Return source revision"]
    E --> F["Relay publish/retry"]
    F --> G["Consumer invalidates Redis + notifies L1"]
    G --> H["ACK per contract"]
    I["Rating request"] --> J{"Cache meets min revision/freshness?"}
    J -- "Yes" --> K["Use valid value"]
    J -- "No" --> L["Read authoritative source/version"]
    L --> M["Put with generation guard"]
    M --> K
```

This system uses TTL/eviction for capacity control, outbox to preserve **update intent**, revisions to avoid overly stale copies, and protected read paths to meet business constraints.

## 24. Self-Design Practice Exercise

Given a catalog system:

- 10 application replicas.
- PostgreSQL primary and a read replica lagging up to several seconds.
- Redis L2 plus Caffeine L1 on each replica.
- One million cache keys spanning details, lists, and negative caches.
- When product publication status changes, displayed results must update within 10 seconds.
- The relay uses polling; during an incident, the broker disconnects for 15 minutes.
- Admins can roll back a release within 1 hour; consumers receive duplicate and out-of-order events.

**Questions:**

1. Design the business transaction and outbox table so no events are lost on DB commit.
2. Define the `PRODUCT_PUBLICATION_CHANGED` event payload, distinguishing `eventId` from `aggregateRevision`.
3. Write the claim/lease predicate and explain why lost ACKs produce duplicates.
4. How do you handle `revision 51` arriving before `revision 50`?
5. Which keys are affected when a product transitions from unpublished to published?
6. If Redis invalidation succeeds yet one L1 misses the notification, what happens?
7. During a 15-minute broker outage, can outbox + TTL alone meet the 10-second SLO?
8. Select metrics and fault-injection tests for end-to-end verification.

### Suggested Answers

**1. Transaction:** update the record using optimistic locking/revision and INSERT into outbox within the same DB transaction. If either fails, roll back both.

**2. Event:** unique ID, tenant/product, change state/type, revision, schema version; include only fields consumers need to compute dependencies. Event ID handles dedup; revision enforces ordering and prevents regression.

**3. Delivery:** relay claims via owner/token lease, emits outside the claim transaction, and ACKs only past the target milestone. If publish succeeds yet ACK/mark-delivered fails, the event replays. Never assume exactly-once.

**4. Ordering:** for payload refreshes, reject 50 after 51 via atomic compare-and-publish. For invalidations, avoid needlessly wiping 51 while still protecting against old loaders.

**5. Dependencies:** detail by tenant/locale, category lists, search results, related negative caches, and publish-dependent aggregates. Use generation/dependency indexes when all query filters cannot be enumerated.

**6. L1:** each JVM keeps its own copy. Redis `DEL` does not evict L1s; pair broadcasts with resync/version checks or provably bounded age limits.

**7. Backlog:** no. Outbox preserves events for later processing rather than erasing a 15-minute outage. Read paths must enforce freshness or bypass caches while consumers lag.

**8. Measurements:** elapsed time from commit to last stale read across replicas; oldest pending age, processing lag, retries, DLQ, revision mismatches, cache stale age, Redis errors, p95 latency, DB QPS. Simulate post-commit crashes, dropped ACKs, replica lag, out-of-order events, and slow loaders.

## 25. Checklist for Deploying Transactional Outbox for Caches

- [ ] Business update and outbox `INSERT` share **the same real DB transaction**.
- [ ] If outbox insert fails, the business transaction never commits alone.
- [ ] Events include stable IDs, tenant/aggregate IDs, revisions, and schema versions.
- [ ] Omit unnecessary sensitive payloads from outboxes, brokers, and logs.
- [ ] Relay supports polling/CDC, retries, leases/checkpoints, and clean restarts.
- [ ] ACK scope is explicitly defined: broker accepted, Redis invalidated, or reader safe.
- [ ] Consumers are idempotent; duplicates create no wrong side effects.
- [ ] Out-of-order events never overwrite or resurrect older versions.
- [ ] All loaders, refreshes, and cache writers share version/generation guards where needed.
- [ ] CREATE/UPDATE/DELETE, negative caches, and recreated records are all handled.
- [ ] Dependency maps cover detail, list, search, and important derived results.
- [ ] Redis L2 and Caffeine L1 instances have appropriate sync/resync mechanisms.
- [ ] Read-your-writes / bounded-staleness policies are designed **beyond the outbox**.
- [ ] TTL/eviction exist, without serving as the sole proof of consistency.
- [ ] Have commit-to-fresh, backlog, retry, DLQ, and cache-mismatch SLOs/metrics.
- [ ] Test post-commit crashes, lost ACKs, out-of-order events, Redis failures, and replica lag.
- [ ] Outbox retention/partitioning/archiving never deletes unprocessed events.
- [ ] Runbooks exist for runaway backlogs, poison events, and cache-bypass modes.

## Conclusion

**Transactional outbox ensures that whenever source data commits, the intent to emit cache-synchronization events persists within that same transaction.** It closes the lost-invalidation gap between DB commit and Redis/broker calls, especially across application crashes.

However, outbox does not automatically yield **exactly-once processing, global ordering, read-your-writes, or strong consistency** across PostgreSQL, Redis, and Caffeine. Architectural success depends on reliable relays, idempotent/version-aware consumers, stale-loader prevention, derived-key coverage, multi-tier resyncs, and read-path freshness telemetry.

Paired properly with cache keys, TTLs, eviction, invalidation, stampede prevention, and operational metrics, outbox enables DATA_CACHING systems to lower latency and origin load while recovering verifiably from transactional and distributed failures.
