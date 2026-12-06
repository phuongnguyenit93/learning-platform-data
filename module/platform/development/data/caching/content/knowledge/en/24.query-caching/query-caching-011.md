# Handling Data Updates Outside the Application or Outside the ORM

> **Module:** DATA_CACHING · **Chapter:** Query Caching
>
> A query cache can return accurate results for thousands of reads and break immediately after a single SQL statement run by an admin tool, ETL job, batch script, or peer service. The reason: many invalidation strategies hook into `save()`, `delete()`, `@Transactional`, or ORM entity lifecycles, while origin data **does not mutate solely through those paths**. When updates bypass those hooks, SQL results change while Caffeine, Redis, and Hibernate query caches keep serving stale snapshots.
>
> This lesson focuses on **detecting, classifying, and handling out-of-application or out-of-ORM updates to protect query-result freshness**. TTLs, capacity bounds, cache keys, stampedes, and observability remain essential, yet you must never mistake "cache hits" for "accurate data."

## 1. Learning Objectives

After this lesson, you will be able to:

1. Enumerate write paths **bypassing business services or the ORM**: manual SQL, migrations, stored procedures/triggers, ETL, data syncs, peer services, native/bulk JPQL/SQL.
2. Explain why `@CacheEvict`, JPA entity listeners, and Hibernate L1/L2/query caches **do not automatically observe external mutations**.
3. Identify **data dependencies of a query-cache entry** and distinguish entity-key eviction from invalidating filters, sorts, pagination, counts, and aggregates.
4. Choose change-detection mechanisms: unified write gateways, outbox/events, DB-log CDC, revision/watermark polling, TTL/hard age, or hybrids.
5. Design invalidation across **multi-JVM Caffeine L1 and Redis L2** with retries, deduplication, ordering, event lag, and offline-subscriber recovery.
6. Prevent stale repopulation from readers started pre-commit putting results post-invalidation; understand revisions/epochs/fencing and TTL limits.
7. Apply Spring Data JPA, Spring Cache, Redis, SQL, and sample code illustrating bulk updates, flush/clear, and domain-versioned query keys.
8. Write tests with external writers, transaction/CDC lag, and races, and track **commit-to-visible**, p95/p99, origin QPS, cache hits, and outbox backlogs.

**Central question:** If the database was just modified by **an actor not running our cache code**, how do all cached query results know they may no longer be valid?

## 2. Why Are Query Caches Especially Vulnerable to Staleness?

An entity cache might store `product:982 -> Product(rev=8)`. A query cache holds **a result set** spanning many rows, multiple tables, and filter predicates:

~~~sql
SELECT p.id, p.name, p.price, c.name AS category_name
FROM products p
JOIN categories c ON c.id = p.category_id
WHERE p.tenant_id = :tenantId
  AND p.status = 'ACTIVE'
  AND p.price BETWEEN :minPrice AND :maxPrice
ORDER BY p.price, p.id
LIMIT :limit OFFSET :offset;
~~~

A valid cache key must reflect `tenantId`, `minPrice`, `maxPrice`, `limit`, `offset`, projections, sort, locale, authorization scope, and schema version whenever they affect results. Yet even with a **100% accurate key**, cached data goes stale when origin tables mutate:

| Origin change | Potentially stale query-cache entries |
| --- | --- |
| `UPDATE products SET price=... WHERE id=982` | Old and new pages when price alters ordering/filters; aggregates/counts |
| `UPDATE products SET status='INACTIVE'` | All ACTIVE lists containing that product; counts; search |
| `INSERT products (...)` | Lists, `COUNT(*)`, top-N, and pagination even if prior queries lacked the new ID |
| `DELETE FROM products WHERE id=982` | Lists containing 982, total counts, page counts |
| `UPDATE categories SET name=...` | Any query projection joining category name |
| ETL updates thousands of products | Broad regions/query keys; per-ID invalidation may fail |
| DB trigger modifies `updated_at`/status | Origin changes even though the app only touched another table |

The hard part: **you cannot merely delete the cache entry keyed by the edited entity ID**, because a row can **enter** a query result where it never appeared before. Moreover, one edit can shift records across pages.

### 2.1. Read paths vs. out-of-app write paths

~~~mermaid
flowchart TD
    API["Spring API GET /products?filter=..."] --> L1["Caffeine L1: query result"]
    L1 -->|"Miss"| L2["Redis L2: query result"]
    L2 -->|"Miss"| DB[("Database / Search index")]
    DB --> L2
    L2 --> L1
    W1["JPA repository.save"] --> DB
    W2["ETL / batch SQL"] --> DB
    W3["DBA / migration / backfill"] --> DB
    W4["Other service / stored procedure"] --> DB
    W5["Native SQL / JPQL bulk DML"] --> DB
    W1 -. "May emit app invalidation" .-> L2
    W2 -. "Bypasses app AOP" .-> L2
    W3 -. "Bypasses app AOP" .-> L2
    W4 -. "Bypasses app AOP" .-> L2
    W5 -. "May not emit domain events" .-> L2
~~~

**The dashed arrows are warnings**, not guarantees: even `repository.save` invalidates only if wired accurately at the right time, and `@CacheEvict` inside one JVM never deletes Caffeine on peer JVMs.

### 2.2. Three forms of staleness

- **Stale value:** entry includes ID 982 with an outdated name or price.
- **Stale membership:** "active products" query still shows an inactivated ID or misses a newly activated/inserted ID.
- **Stale ordering/pagination/aggregate:** `ORDER BY`, `LIMIT/OFFSET`, `COUNT(*)`, `SUM`, or top-N are wrong even if displayed fields on visible rows are current.

Thus, query-cache correctness requires more than fresh entity fields: it demands **accurate membership, ordering, and query semantics**.

## 3. External Update Sources and Observability Scope

| Change source | Passes through Spring Cache interceptor? | Passes through ORM entity lifecycle? | Detection mechanism to consider |
| --- | --- | --- | --- |
| Our service writing via `@Transactional` + listener | Only when invoked via proxy | Yes for managed entity ops | Domain events / after-commit / outbox |
| `@Modifying @Query UPDATE ...` bulk JPQL | Does not invoke `@CacheEvict` on another bean | Bulk DML can skip entity callbacks / persistence context | Explicit evict + flush/clear + revision/events |
| `EntityManager.createNativeQuery("UPDATE ...")` | Does not run eviction code | Bypasses per-entity managed update lifecycle | Explicit invalidation or CDC |
| `JdbcTemplate.update(...)` | Does not trigger Spring Cache eviction | Bypasses JPA entity lifecycle | App outbox/events or CDC |
| ETL jobs via SQL / DB connectors | No | No | CDC or unified write gateway/events/watermarks |
| DBA migrations / backfills | No | No | Controlled dataset/epoch invalidation, CDC, runbooks |
| Peer service sharing the DB | Never touches this app | May use its own ORM, unknown to ours | Event contracts / outbox / CDC |
| DB triggers / stored procedures | No | Entity listeners are not DB triggers | CDC, DB audit/revisions, dependency checks |
| Replication / imports from external systems | Uncertain | Uncertain | Change feeds / watermarks + reconciliation |

**Never conflate:** "Inside a transaction" ≠ "ORM knows every modified row"; "Using an ORM" ≠ "Spring cache invalidated"; "Shared Redis" ≠ "Per-pod Caffeine L1 is fresh."

### 3.1. The core failure scenario

~~~text
t0  Redis query cache: activeProducts(tenant42,page0) = [982, 983, 984].
t1  ETL runs directly: UPDATE products SET status='INACTIVE' WHERE id=982.
t2  DB COMMIT succeeds.
t3  API receives identical query key -> Redis HIT [982, 983, 984].
t4  No Hibernate/Spring write method on the API was ever invoked.
~~~

The result at t3 has broken membership while Redis works fine, TTL remains valid, and hit rates rise. **This is a cache invalidation contract failure**, not an SQL or network bug.

## 4. What Does the ORM Manage, and What Does It Miss?

### 4.1. JPA/Hibernate first-level cache

`EntityManager` / Hibernate `Session` holds a **persistence context (first-level cache)** tracking managed entities inside one unit of work. It preserves identity and dirty checking within the session, yet **does not automatically observe** DB changes committed after an entity was loaded.

~~~java
@Transactional
public void staleManagedEntityExample(Long productId) {
    Product product = entityManager.find(Product.class, productId);
    // Here product.status may be ACTIVE.

    // Suppose another transaction commits status=INACTIVE.
    // Calling entityManager.find for the same ID inside this context
    // may still return the same managed instance.
    Product again = entityManager.find(Product.class, productId);
    // Never assume again.status updated automatically.
}
~~~

To reload values, call `entityManager.refresh(entity)` or `clear()` and re-query appropriately, accounting for transaction isolation and replicas. **`clear()` drops managed state in the persistence context—it does not roll back DB transactions, delete Redis/Caffeine, or fix query caches.**

### 4.2. Hibernate second-level cache (L2)

Hibernate L2 caches entity state by ID across sessions per region/concurrency strategy. DB edits made **outside that Hibernate `SessionFactory`** do not notify the application's L2 automatically. Shared providers can expose key deletions across writers if properly wired, yet **never assume** two apps using Hibernate automatically share compatible invalidation state.

If L2 holds entity rev 7 while the query cache returns current IDs, entity materialization still reads **old fields** from L2. Conversely, updating entity L2 never fixes membership on cached lists/filters/counts.

### 4.3. Hibernate query cache is not Spring Cache

| Technology | What does it cache? | Automatically detects external writes? |
| --- | --- | --- |
| JPA persistence context | Managed entities and identity in one session | No general automatic mechanism |
| Hibernate L2 | Entity/collection state per region | Not guaranteed for writers outside Hibernate/provider sync |
| Hibernate query result cache | Query results per params/region (version/provider-dependent) | Not guaranteed to see external SQL/ETL |
| Spring `@Cacheable` + Caffeine | Method outputs/projections per key | No; needs TTL/invalidation/versions |
| Spring `@Cacheable` + Redis | Shared method outputs across instances | Does not observe DB mutations automatically |
| HTTP/CDN cache | GET representations / response metadata | Unaware of DB rows; relies on TTL/validators/purges |

Hibernate query caching relies on query-space/table update metadata (such as update-timestamps regions) to catch stale results when Hibernate **sees** DML. An external SQL job never updates Hibernate's internal timestamp bookkeeping. Hence **never enable Hibernate query caching and assume external ETL is covered**.

### 4.4. Native SQL and synchronized query spaces

Hibernate lets native queries declare synchronized query spaces/tables so the framework handles flush/invalidation along **Hibernate-managed paths**. That aids intra-application consistency without turning DBA SQL run outside the process into Hibernate events.

**Separate two distinct problems:** (a) Hibernate recognizing native/bulk DML executed by **its own application**, versus (b) external updates where zero application Hibernate code participates. Problem (b) requires change signals **outside ORM interceptors**.

## 5. In-App Bulk JPQL/SQL Also Bypasses Entity Lifecycles

Even within Spring Boot, bulk updates bypass per-entity dirty checking and lifecycle callbacks.

~~~java
// ProductJpaRepository.java
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface ProductJpaRepository
        extends JpaRepository<ProductEntity, Long> {

    @Modifying(flushAutomatically = true, clearAutomatically = true)
    @Query("""
        update ProductEntity p
           set p.status = :newStatus
         where p.tenantId = :tenantId
           and p.categoryId = :categoryId
        """)
    int changeStatusForCategory(
            @Param("tenantId") long tenantId,
            @Param("categoryId") long categoryId,
            @Param("newStatus") String newStatus);
}
~~~

### 5.1. How far do `flushAutomatically` and `clearAutomatically` go?

- `flushAutomatically=true` flushes the persistence context prior to the modifying query per Spring Data JPA behavior so managed edits aren't lost.
- `clearAutomatically=true` clears the persistence context after the modifying query so stale managed entities don't linger.
- Neither **triggers `@CacheEvict` on Redis/Caffeine, emits per-row domain events, nor clears all Hibernate query result caches**.
- The returned update count tells how many rows matched per DB/query semantics, not **which filter/page/aggregate keys** to invalidate.

With JPA optimistic locking/versions, bulk DML does not increment `@Version` like managed updates. If relying on revisions/fencing, increment revisions or advance epochs explicitly rather than trusting `@Version` to handle it.

### 5.2. `@Transactional` is not an invalidation policy

~~~java
@Transactional
public void archiveCategory(long tenantId, long categoryId) {
    repository.changeStatusForCategory(
            tenantId, categoryId, "ARCHIVED");
    // Without another mechanism, Spring query-list caches
    // may continue holding the old ACTIVE list.
}
~~~

Adding `@CacheEvict(allEntries=true)` here works only when invoked via the Spring proxy, targeting the right manager/region, and timed appropriately **after DB commit**. If another path updates directly or self-invocation skips the proxy, staleness persists.

### 5.3. Transaction ordering and rollbacks

~~~text
BEGIN transaction
bulk UPDATE products ...
cache.evict(queryKey)      <- if run before COMMIT
Reader misses -> DB reads old state from another tx -> cache puts old rev
COMMIT transaction
=> cache stays stale despite eviction
~~~

Emit or apply evictions **after a successful source commit** for eventual invalidation. Even then, an in-flight reader loading pre-commit data can put post-eviction; guard with epochs/revision fences/hard age when stronger contracts apply.

## 6. Start from the Query Result's Dependency Graph

Before picking invalidation tools, map "mutated table/field → dependent queries."

| Cached query/result | Dependencies | Mutations that cause staleness |
| --- | --- | --- |
| Product by ID | `products(id,name,status,price)` | Entity UPDATE/DELETE, schema/projection changes |
| Active products by category | `products(status,category_id)`; join `categories` if name used | INSERT/DELETE, status/category/name changes |
| Product search page | Price/name/category/ranking/index snapshot | Filter/sort field edits, adds/deletes, search index lag |
| Active product count | Rows matching predicate | INSERT/DELETE, status changes |
| Aggregate revenue report | `orders`, `order_items`, currency rates | Order imports, refunds, bulk status fixes |
| Top-N recommendations | Features, scoring model/version, activity events | Feature ETL, model deploys, score recomputations |

### 6.1. Membership invalidation is harder than by-ID deletion

Filter `status=ACTIVE AND price<100` cached `[A,B]`. A writer lowers C from 101 to 99; **C wasn't in `[A,B]` beforehand**, so a reverse index from cached results to returned IDs misses it. Accurate invalidation requires checking **query predicates** across both old and new values, or invalidating broader dependency/epoch scopes.

### 6.2. Pagination creates cascading ripple effects

~~~text
Page 0: [A, B, C]  ORDER BY price
Page 1: [D, E, F]
External INSERT X with lowest price
New Page 0: [X, A, B]
New Page 1: [C, D, E]
~~~

You cannot invalidate only "the page containing X" since X belonged to no page before. All subsequent pages shift order/membership; keys carrying page indexes stay **syntactically right** while holding stale bodies.

### 6.3. Choose granularity by impact

- **Exact entity keys:** suited for by-ID lookups.
- **Tenant/category/dataset epochs:** suited for lists/filters/sorts/counts over the same dataset.
- **Search-index generations:** suited for queries backed by rebuilt/published indexes.
- **Full region clear:** only when impact is global and miss storms/costs are acceptable.
- **Hard TTL:** bounds staleness if events drop; never provides instant read-after-write alone.

**Principle:** Do not try to "delete every affected query key" when filter/page permutations make enumeration impossible; find **a versioning unit shared across all queries on that dataset**.

## 7. Strategies to Detect External Writes

No single approach fits every system. Choose based on **DB ownership, write paths, freshness SLOs, update frequency, change-feed cost, and reliability needs**.

| Strategy | Detects external writers? | Latency / cost | Key limitations |
| --- | --- | --- | --- |
| **Force all writes through one app service** | Yes if all writers comply | Fast post-commit eviction possible | DBAs/ETL/triggers can bypass; needs governance |
| **Writers emit dedicated events** | Yes for compliant writers | Event latency, broker dependency | Non-atomic with DB commit if emitted separately; missed events |
| **Transactional outbox** | Yes if writer writes outbox in-tx | Worker poll/stream + delivery lag | External SQL skipping outbox **goes unseen** |
| **CDC from WAL/binlog/DB change log** | Usually yes for DB-logged DML | Connector/broker ops, lag | Needs coverage, DB privileges, bootstrap, DDL/schema handling |
| **DB triggers writing change table** | Yes for trigger-covered edits | Transaction + consumer overhead | DDL/disabled triggers, batch slowdowns, ops risk |
| **Polling revision/watermark** | Yes if origin updates revisions reliably | Poll load and stale window | Misses edits skipping markers; timestamp/delete pitfalls |
| **TTL / hard expiry** | No change detection needed | Simple ops, guaranteed stale window | No instant freshness; origin QPS bursts |
| **Bypass cache on sensitive paths** | No cache invalidation needed at decision point | Higher origin load/latency | Use selectively per business contract |

Real systems usually **combine** strategies: events/outbox or CDC to trim staleness fast, versions/epochs to block invalidation races, TTLs as a safety cap, and origin reads where strict accuracy is mandatory.

### 7.1. When you control every writer

If all mutations flow through a single canonical write API, the service can:

~~~text
BEGIN DB transaction
UPDATE affected tables
INSERT outbox event {dataset,tenant,revision,...}
COMMIT
Outbox worker publishes/evicts affected cache scope
~~~

Easy to audit, yet "everyone please call this API" **fails against** DBAs running out-of-band SQL, external migration tools, or legacy jobs. If those exist, enforce process controls or add DB-level change observation.

### 7.2. When multiple systems write to the DB

CDC reads committed changes straight from the **DB transaction log**, rather than hoping every application emits events. On RDBMSs supporting log-based CDC, connectors stream WAL/binlog/redo logs into brokers/consumers. Never mistake CDC for "Hibernate triggers": it operates completely outside the ORM.

### 7.3. Never misuse TTL as proof of freshness

Caffeine `expireAfterWrite(30s)` or Redis `SET EX 30` caps how long an entry lives from its write time (barring refreshes), **not** that all clients see new DB commits within 30 seconds. If a post-expiry loader queries a **lagging replica**, the fresh entry holds stale data for another full TTL. If refreshed continuously or served via HTTP/CDN caches, end-to-end staleness spans all layers combined.

### 7.4. Verify actual coverage, not just "CDC is on"

For every table/collection backing cached queries, confirm:

- Which writers mutate it? Which primary DB and replication topology?
- Does CDC capture all needed INSERT/UPDATE/DELETE/DDL events?
- Do triggers, stored procedures, partition swaps, `TRUNCATE`, ETL bulk loads, or materialized view refreshes evade row-level events?
- Do events carry sufficient old/new fields to target dependency scopes? If not, widen invalidation scopes.
- If the connector pauses, does log retention suffice to resume? If not, **resnapshot + bump epoch**.

## 8. Transactional Outbox: Great for Cooperative Writers, Insufficient for External Writers

### 8.1. Recording invalidation intent in the same DB transaction

~~~sql
BEGIN;

UPDATE products
   SET price = 89.00,
       revision = revision + 1
 WHERE tenant_id = 42 AND id = 982;

INSERT INTO cache_invalidation_outbox (
    event_id, tenant_id, dataset, entity_id, event_type,
    created_at
) VALUES (
    '01J-EXAMPLE-ID', 42, 'product_catalog', 982,
    'PRODUCT_CHANGED', CURRENT_TIMESTAMP
);

COMMIT;
~~~

Illustrative SQL, not verbatim across every RDBMS. Inside one successful DB transaction, **the row update and outbox row commit atomically**; on rollback, neither persists. A worker then reads pending outbox rows and evicts/bumps epochs/publishes events.

~~~mermaid
sequenceDiagram
    participant W as Cooperative Writer
    participant D as Source DB
    participant O as Outbox Worker
    participant C as Caching Tier
    W->>D: BEGIN + UPDATE products
    W->>D: INSERT outbox event
    W->>D: COMMIT
    D-->>W: Commit OK
    O->>D: Poll/stream committed outbox
    D-->>O: Event product changed
    O->>C: Invalidate key/scope + revision
    C-->>O: Applied / retryable error
    O->>D: Mark delivered or checkpoint
~~~

**Do not confuse:** committing to an outbox does not deliver events instantaneously to every pod. Consumers retry, see duplicates, or crash after clearing caches before ACK. Handlers must be **idempotent** with pending-age metrics.

### 8.2. Limitation when ETL bypasses the outbox

~~~text
Service A: UPDATE + INSERT outbox -> consumer observes.
ETL B:     UPDATE products directly -> no outbox INSERT.
~~~

An app outbox **cannot see** ETL B's transaction. Either require ETL to insert change events in-transaction or deploy DB-layer CDC/triggers/revision polling across all writers. Claiming "we use an outbox so caches stay fresh" is a classic blind spot when external SQL exists.

### 8.3. Snapshots and event ordering

If a consumer sees revision 42 before revision 41 due to retries/partitions, never apply them sequentially in a way that rolls readers back to 41. With **pure eviction**, duplicate deletes only add misses, whereas writing version metadata or filling caches can cause regressions. Carry `eventId` and trusted source-revision/commit-order tokens so older events never lower epochs.

**Important:** multi-server wall-clock timestamps are unreliable transaction sequence numbers; for ordering/fencing, use origin-managed revisions/sequences per scope.

## 9. CDC: Observing Changes from the Database Instead of the ORM

CDC (Change Data Capture) reads committed DB changes, streams them through a durable log, and translates them into **invalidation events**.

~~~mermaid
flowchart LR
    A["ETL / SQL script / ORM / Peer service"] --> DB[("DB primary + transaction log")]
    DB --> C["CDC connector"]
    C --> B["Durable change stream"]
    B --> N["Normalizer: table/row -> cache scope"]
    N --> E["Advance revision / invalidate Redis"]
    E --> F["Fan-out / reconcile Caffeine L1"]
    N --> M["Metrics + DLQ + checkpoint"]
~~~

CDC does not care whether an UPDATE came from `repository.save` or `psql`/`mysql` **as long as the DB log captures it within the connector's scope**. However, CDC emits **table/row events**, unaware of cached query dependencies: you still need a **mapper from change events to affected query scopes**.

### 9.1. Handling every mutation type

| DB event | Query-cache impact |
| --- | --- |
| INSERT | May add an entity to filters/lists; changes COUNT, top-N, pages |
| UPDATE price/status/category | May alter membership, order, projected fields, aggregates |
| DELETE | Entity cache plus all lists/counts holding or depending on it |
| Cascade/trigger updates | Must track actually modified tables/rows, not just the app's statement |
| Bulk imports/rebuilds | Emit bursts of events; usually coalesce by dataset/epoch |
| Schema/DDL or partition swaps | Row-level events may omit them; keep an invalidate/rebuild runbook |

Change events may carry partial columns depending on DB log settings, schema, and operation. Lacking **old category** when a product moves categories leaves the mapper unable to target both old and new scopes; widen invalidation to tenant/dataset rather than guessing.

### 9.2. CDC does not guarantee end-to-end exactly-once

Connectors restart and replay; consumers apply changes and crash before checkpointing or process delayed events. Use idempotent invalidations and monotonic source-version advances. Checkpointing on "event received" before "cache applied" risks dropping invalidations permanently.

Resilience design must answer: **what was the last applied event**, how large is the backlog, how does the API behave when CDC lag breaches stale SLOs, and how do you resnapshot when logs age out of retention?

### 9.3. Never push raw PII into invalidation events unnecessarily

Cache invalidation typically needs only `tenantId`, `dataset`, `entityId`, `revision/commit token`, event ID, and affected scopes. Avoid copying full user profiles/orders/payments into brokers. Restrict CDC read privileges, encrypt streams, and redact logs—DB log connectors observe sensitive tables.

## 10. Polling, Revisions, and Watermarks When CDC Is Not Feasible

Without CDC or brokers, periodically poll a dataset **revision/watermark**—especially useful for batch-published data or lenient staleness budgets.

### 10.1. Use dataset revisions rather than blindly trusting `MAX(updated_at)`

~~~sql
CREATE TABLE dataset_revision (
    tenant_id BIGINT NOT NULL,
    dataset_name VARCHAR(80) NOT NULL,
    revision BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, dataset_name)
);
~~~

Each dataset-mutating transaction increments the revision:

~~~sql
BEGIN;
UPDATE products
   SET status = 'INACTIVE'
 WHERE tenant_id = 42 AND id = 982;

UPDATE dataset_revision
   SET revision = revision + 1
 WHERE tenant_id = 42
   AND dataset_name = 'product_catalog';
COMMIT;
~~~

In production, handle missing revision rows, transaction errors, hot-row contention, integer overflow, read isolation, and ensuring **all writers actually obey** the bump. For bulk jobs, bumping once per batch/transaction beats per-row updates if semantics permit.

### 10.2. Polling works only when markers are trustworthy

~~~text
Poll at 10:00:00 -> revision 41
External ETL COMMIT at 10:00:03 -> revision 42
Next poll at 10:00:10 -> sees 42
App rotates cache namespace or evicts.
~~~

With 10-second polling, **detection time** roughly equals poll interval plus metadata read lag, while readers may see stale snapshots longer if L1 caches old revisions, events lag, or loaders hit lagging replicas. Bound the entire end-to-end path.

### 10.3. Why `MAX(updated_at)` frequently misses changes

- `DELETE` on the newest row can make `MAX(updated_at)` **decrease**, while deleting an older row leaves max unchanged.
- ETL edits columns **without touching `updated_at`**.
- Second-granularity timestamps cannot distinguish two writes inside the same second.
- Triggers, migrations, or restores may write backdated timestamps.
- Replica lag causes watermark queries to read older values.
- A joined lookup table changes while the watermark checks only `products`.
- Timezones, clock skew, and transaction commit ordering prevent wall-clock time from being monotonic.

Hence a **transactionally bumped counter or CDC commit token** is far clearer than ad-hoc timestamps. If not all writers update markers, add periodic fallback invalidation, reconciliation, or skip caching sensitive subsets.

### 10.4. Polling trade-offs

| Parameter | Higher poll frequency | Lower poll frequency |
| --- | --- | --- |
| Stale detection latency | Tends lower | Tends higher |
| DB/metadata QPS | Increases | Decreases |
| Multiple pods polling | Risk storm unless coordinated | Longer eventual lag |
| Failure recovery | Detects resumed changes faster | Converges slower |

Never let hundreds of pods hammer `SELECT MAX(updated_at) FROM huge_table` every second. Use indexed revision rows, a single poller distributing events, or bounded metadata caches **with hard refresh deadlines**.

## 11. Epoch/Versioned Query Caches: Rotate Namespaces on Dataset Mutations

Instead of hunting and deleting millions of filter/page keys, embed a **dataset epoch** in query cache keys. Once origin changes commit and the new epoch is published, queries automatically switch namespaces:

~~~text
Before update:
  product-list:v3:tenant42:epoch41:filter-a1b2:page0:size20
  product-list:v3:tenant42:epoch41:filter-c3d4:page1:size20

After external COMMIT + epoch advance:
  product-list:v3:tenant42:epoch42:filter-a1b2:page0:size20
  product-list:v3:tenant42:epoch42:filter-c3d4:page1:size20
~~~

Old `epoch41` entries need not be deleted immediately to prevent stale reads **if all readers switch cleanly to `epoch42`**. TTLs and capacity evictions reclaim old entries over time, carrying a measurable memory cost.

### 11.1. Choosing epoch scope

| Scope | Pros | Cons |
| --- | --- | --- |
| System-wide | Easy to guarantee broad invalidation | Any edit chills all query caches |
| Per tenant | Limits cross-tenant blast radius | Ultra-hot tenants suffer miss bursts |
| Per dataset / table group | Fits queries over cohesive datasets | Cross-dataset joins need version vectors or composite epochs |
| Tenant + category / partition | Fewer keys invalidated | Moving entities across categories must bump both old and new scopes |
| Per query fingerprint | Potentially surgical precision | Tracking keys/dependencies is prohibitively expensive |

**Never make epochs narrower than query dependencies.** A "tenant-wide top 10" query cannot depend solely on category 5's epoch; mutating category 6 affects it too.

### 11.2. Reading epochs is not automatically strongly consistent

~~~text
t0 Pod A caches epoch=41 in Caffeine.
t1 External writer COMMITs and DB epoch=42.
t2 Redis holds epoch=42, yet Pod A hits Caffeine epoch=41.
t3 Pod A queries key epoch41 -> returns stale list.
~~~

Versioned keys are only as fresh as **epoch selection**. Caching epochs in L1 for 30s creates a ~30s staleness window even when Redis updated. Use tight hard TTLs/refresh bounds, CDC push invalidations to pods, client minimum-revision hints, or direct authoritative epoch reads when strict guarantees matter.

### 11.3. Atomicity between external updates and epoch bumps

Ideally, epoch advances **inside the same origin transaction** as DML. If an external writer commits DB changes and advances epoch seconds later, a stale window opens. If epoch advances **before commit**, readers cache old data under the new epoch. When origins lack atomic epoch updates, use staging → commit → active-generation flip protocols, or accept measured eventual lag.

### 11.4. When a slow loader finishes after an epoch flip

A loader starts under `epoch41` and finishes after `epoch42` publishes:

~~~text
Reader A writes to key epoch41: rev41 list
Reader B knowing epoch42 reads only key epoch42
=> A cannot pollute namespace epoch42.
~~~

This beats "`DEL` then `put`": slow loaders cannot inject stale values into **version-rotated keys**. Still, if a reader picks `epoch41` post-commit because of a stale cached epoch, it still reads stale data; versioning isolates namespaces without guaranteeing every reader knows the latest version.

### 11.5. Cleaning up old generations

New epochs multiply live keys in RAM. Enforce TTLs, `maximumSize`/`maximumWeight`, Redis `maxmemory`, and epoch bump rates. If ETL advances epochs dozens of times per second, queries expire before hitting and churn explodes; **coalesce bumps per batch/snapshot** or avoid caching ultra-volatile queries.

## 12. Post-Commit Races: Successful Invalidation Can Still Serve Old Queries

### 12.1. Race: reader repopulates old data

~~~mermaid
sequenceDiagram
    participant R as Reader
    participant C as Redis Query Cache
    participant D as DB Primary
    participant W as External Writer
    R->>C: GET queryKey
    C-->>R: Miss
    R->>D: SELECT active products
    D-->>R: [A,B] (snapshot rev41)
    W->>D: UPDATE + COMMIT rev42
    W->>C: Invalidate queryKey
    C-->>W: Deleted / key absent
    R->>C: SET queryKey=[A,B] (rev41)
    Note over C: Cache holds stale data post-invalidation
~~~

Even "post-commit invalidation" **fails** when an in-flight reader loaded pre-commit data. This race widens on 500 ms aggregate queries, deep pages, and lagging replicas.

### 12.2. Why `SET NX` or comparing against cached values is insufficient

`SET key value NX` checks only key absence. Post-eviction, the key is absent, letting stale `rev41` loaders write freely. Compare-and-set against a revision stored inside the value fails too once eviction wipes the `rev42` entry and its fence. Blocking stale writes strictly requires **persistent fence metadata**, versioned namespaces, or origin revision verification.

### 12.3. Epoch fencing on cache fills

~~~text
Query request:
  1. Resolve current epoch E.
  2. Build query cache key with E.
  3. Cache miss -> read snapshot for E (where supported).
  4. Write result strictly into namespace E.
  5. Caller verifies response satisfies freshness contract.

External writer:
  1. Commit data + advance epoch (in-transaction if possible).
  2. Notify consumers / invalidate cached epoch.
  3. Subsequent requests choose E+1.
~~~

On DBs lacking epoch-pinned snapshot reads, a loader starting at E that reads data after E+1 commits might write **newer data into old key E**. That won't poison namespace E+1, yet multi-query reads outside a single transaction lose snapshot coherence. Align isolation and read models.

### 12.4. Replica lag amplifies staleness

~~~text
T0 DB primary COMMITs revision 42.
T1 CDC event publishes; cache epoch flips to 42.
T2 Reader misses key epoch42, queries DB replica still at rev41.
T3 Cache SETs entry under epoch42 holding rev41 data.
T4 Replica catches up to 42 two seconds later.
T5 Key epoch42 serves rev41 until TTL unless revisions are checked.
~~~

**Having the right epoch on cache keys fails if loaders read lagging origins.** When minimum revisions matter, read primary, wait for replica replay watermarks, or reject cache fills below `minimumEpoch`. Never assume a 60-second TTL caps post-commit staleness if loaders can ingest lagging snapshots.

### 12.5. Out-of-order events and monotonic updates

Suppose `revision=43` arrives followed by late `revision=42`. Consumers **must never regress** epoch 43 back to 42. Enforce atomic monotonic updates in the epoch store while clarifying semantics: is revision monotonic **per tenant/dataset**, can DB restores reset it, and can Redis failovers lose updates?

Conceptual rule:

~~~text
currentEpoch = max(currentEpoch, incomingRevision)
~~~

This states the principle, not a cross-topology DB/Redis transaction. If Redis stores epochs and drops a key on failover, an old event can reinitialize a low epoch. For strict guarantees, anchor canonical epochs in the DB/origin with reliable bootstrap and reconciliation. Never use multi-server client timestamps as fences.

### 12.6. Query caches are never linearizable decision authorities

Search pages tolerate 5–30 seconds of staleness; operations like "sell if stock remains," "approve if role still active," or "transfer if balance suffices" require atomic origin checks/updates. Query caches accelerate UIs rather than replacing DB transactions, isolation, and optimistic locking.

## 13. Spring Example: Caching Queries by Tenant and Dataset Revision

The following illustrates a public product-catalog query. **Important:** versioned query keys stay valid only when `DatasetVersionProvider` reads epochs with matching freshness. These are illustrative application interfaces, not built-in Spring classes.

### 13.1. Models for query keys and results

~~~java
// ProductFilter.java - Java 17
public record ProductFilter(
        long tenantId,
        String category,
        String status,
        long minPriceCents,
        long maxPriceCents,
        String locale,
        int page,
        int size
) {
    public ProductFilter {
        if (tenantId <= 0 || page < 0 || size <= 0 || size > 100) {
            throw new IllegalArgumentException("Invalid query scope/page");
        }
        if (minPriceCents < 0 || maxPriceCents < minPriceCents) {
            throw new IllegalArgumentException("Invalid price range");
        }
    }
}

// ProductCard.java
public record ProductCard(
        long productId,
        String name,
        long priceCents
) {}

// ProductPage.java
import java.util.List;
public record ProductPage(
        List<ProductCard> items,
        long totalCount,
        long sourceRevision
) {}
~~~

`ProductPage` needs a consistent snapshot for both `items` and `totalCount` if the API promises both match one version. Running two separate `SELECT`s across external commits yields mismatched counts and items despite an accurate cache key.

### 13.2. Canonicalizing query fingerprints

Never concatenate filters with `toString()` when strings contain delimiters, Unicode, or locale quirks. Use versioned canonical encoding with fixed field order, normalized values, and collision-safe escaping/hashing.

~~~java
// QueryFingerprint.java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class QueryFingerprint {
    private QueryFingerprint() {}

    public static String hash(ProductFilter filter) {
        String[] parts = {
                "product-query-v3",
                Long.toString(filter.tenantId()),
                filter.category().trim().toLowerCase(java.util.Locale.ROOT),
                filter.status().trim().toUpperCase(java.util.Locale.ROOT),
                Long.toString(filter.minPriceCents()),
                Long.toString(filter.maxPriceCents()),
                filter.locale().trim().toLowerCase(java.util.Locale.ROOT),
                Integer.toString(filter.page()),
                Integer.toString(filter.size())
        };
        StringBuilder canonical = new StringBuilder();
        for (String part : parts) {
            canonical.append(part.length()).append(':').append(part);
        }
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(canonical.toString().getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException(impossible);
        }
    }
}
~~~

This uses **length-prefix encoding** (`length:value`) so strings containing delimiters cannot collide onto identical canonical bytes. Production code still requires null checks, Unicode normalization, currency units, and every output-affecting field; `SHA-256` shortens keys without replacing privacy or authorization. Whenever sort, cursor, projection, currency, or visibility affects output, include them before hashing.

### 13.3. `VersionedQuery` and origin revision thresholds

~~~java
// VersionedQuery.java
public record VersionedQuery(ProductFilter filter, long epoch) {}

// DatasetVersionProvider.java
public interface DatasetVersionProvider {
    // Only promise freshness if epoch source is trustworthy:
    // primary or version service with explicit sync contract.
    long currentCatalogEpoch(long tenantId);
}

// ProductQuerySource.java
public interface ProductQuerySource {
    // Query must read origin fresh enough for minimumEpoch
    // and return items/count from a matching snapshot.
    ProductPage findProducts(ProductFilter filter, long minimumEpoch);
}
~~~

`minimumEpoch` is an **application contract**, not a built-in SQL or Spring Data feature. When querying read replicas lacking read-at-least-revision, implementations must wait for catch-up, fall back to primary, or fail explicitly rather than caching under-versioned DB snapshots under a newer epoch key.

### 13.4. Spring-proxied bean for query caching

~~~java
// CachedCatalogQueryService.java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class CachedCatalogQueryService {
    private final ProductQuerySource source;

    public CachedCatalogQueryService(ProductQuerySource source) {
        this.source = source;
    }

    @Cacheable(
        cacheNames = "catalogQueries",
        key = "#p0.epoch() + ':' + " +
              "T(com.example.caching.QueryFingerprint).hash(#p0.filter())",
        unless = "#result == null"
    )
    public ProductPage load(VersionedQuery request) {
        ProductPage result = source.findProducts(
                request.filter(), request.epoch());
        if (result.sourceRevision() < request.epoch()) {
            throw new IllegalStateException(
                    "Source is older than requested query epoch");
        }
        return result;
    }
}
~~~

Replace `com.example.caching` with your project package. Java permits constant string concatenation inside annotation SpEL expressions, or a single literal string. Distinguish origin exceptions from NotFound/empty responses; **never cache a fake empty page on DB errors**.

### 13.5. Facade fetches epoch then invokes cache proxy

~~~java
// PublicCatalogFacade.java
import org.springframework.stereotype.Service;

@Service
public class PublicCatalogFacade {
    private final DatasetVersionProvider versions;
    private final CachedCatalogQueryService cached;
    private final CatalogAccessGuard guard;

    public PublicCatalogFacade(
            DatasetVersionProvider versions,
            CachedCatalogQueryService cached,
            CatalogAccessGuard guard) {
        this.versions = versions;
        this.cached = cached;
        this.guard = guard;
    }

    public ProductPage list(ProductFilter filter, UserPrincipal caller) {
        // Runs before cache hit; never place access guards solely
        // inside a @Cacheable method body.
        guard.checkRead(caller, filter.tenantId());
        long epoch = versions.currentCatalogEpoch(filter.tenantId());
        return cached.load(new VersionedQuery(filter, epoch));
    }
}
~~~

`CatalogAccessGuard` and `UserPrincipal` are application abstractions, not built-in Spring classes. Even for unauthenticated public queries, validate tenant scope and input bounds before keying.

**Why two beans?** When `PublicCatalogFacade` invokes the Spring-injected `CachedCatalogQueryService`, the proxy intercepts `@Cacheable`. Calling `this.load(...)` inside the same bean bypasses `@Cacheable` in standard proxy mode. This example manages DTO `ProductPage` caching in Spring Cache, independent of Hibernate's query cache.

### 13.6. Trade-off: fetching epoch from primary per request

If `currentCatalogEpoch` queries the DB primary per request, query caching skips **heavy list queries** while keeping **one cheap metadata read** per request. You can cache epochs for a few seconds, push L1 epoch updates via CDC, or read replica metadata—each adding to the **stale detection budget**.

For strict read-your-writes, bypass cached epochs or propagate committed epoch tokens from the write transaction. Never claim "zero DB QPS on cache hits" if every request runs `SELECT revision`.

## 14. Proper Keys and DTOs Do Not Guarantee Proper Dependencies

### 14.1. Normalize equivalent queries

Two equivalent requests:

~~~text
/products?category=desk&sort=price&page=0&size=20
/products?size=20&page=0&sort=price&category=DESK
~~~

If filters are genuinely case-insensitive and sort defaults match, give them identical canonical fingerprints **per business semantics**. Conversely, `sort=priceAsc` and `sort=priceDesc` must separate keys, as must locale, tenant, and projection. Never collapse inputs the DB treats as distinct.

### 14.2. Mixing two data types under one cache name is risky

Never put both `List<ProductCard>` and `CountResult` under `catalogQueries` if hash keys could collide; Redis fails deserialization or returns wrong types, and Caffeine mixes objects. Separate cache names or embed `queryType/projection/schemaVersion` in fingerprints alongside typed serializers and matching TTLs.

### 14.3. Prevent high cardinality and query-cache pollution

Open search APIs receive millions of filter/pagination combinations. Mostly unique keys kill hit rates and push hot entries out of Redis/Caffeine. Track **unique query fingerprints per window**, reuse frequency, top-N hot keys, and value sizes; consider caching only popular/standard queries, skipping deep pages, or shortening TTLs for ad-hoc queries.

### 14.4. Immutable values and snapshot contents

In Caffeine, storing a mutable `List<ProductCard>` lets callers alter cached lists in place without DB writes. Use immutable DTOs and defensive copies like `List.copyOf(items)`. Never keep references to managed JPA entities with lazy proxies inside caches; store **mapped, detached DTOs**.

### 14.5. Serialization and schema migrations

Redis entries persist across rolling deployments. A v3 pod reading a v2 cached DTO can break. Use key namespaces (`query:v3`), schema-aware serializers, TTL cleanup, and versioned invalidation; never reuse an old key unchanged solely because filter hashes match.

## 15. Caffeine L1, Redis L2, and Multi-Pod Invalidation

Suppose 20 Spring Boot pods run local Caffeine L1 for hot query results backed by shared Redis L2.

~~~mermaid
flowchart TD
    W["External SQL / ETL"] --> DB[("DB primary")]
    DB --> CDC["CDC / revision feed"]
    CDC --> E["DatasetChanged tenant42 epoch42"]
    E --> R["Redis L2 query epoch/state"]
    E --> Q["Event log / fan-out + reconciliation"]
    Q --> A["Pod A: Caffeine L1"]
    Q --> B["Pod B: Caffeine L1"]
    Q --> C["Pod C: Caffeine L1"]
    R --> A
    R --> B
    R --> C
~~~

### 15.1. Deleting Redis does not delete Caffeine

When an external writer commits, clearing Redis L2 still lets Pod B serve hits from Caffeine L1 **without consulting Redis**. Mitigations:

- Keep L1 TTL/hard age tighter than freshness budgets where business permits.
- Stream durable events/outbox/CDC to every pod with checkpoints and catch-up.
- Use Pub/Sub as a low-latency hint **paired with fallbacks** (TTL/revisions/periodic reconciliation), never Pub/Sub alone.
- Read canonical epochs per request when tight guarantees matter, accepting metadata read cost.
- Keep ultra-sensitive queries out of L1 without strong invalidation.

### 15.2. Redis Pub/Sub does not replay missed messages

~~~text
Pod A: online, receives invalidate tenant42 epoch42.
Pod B: disconnected during publish, retains epoch41.
Pod B: reconnects Pub/Sub, never replays epoch42 event.
=> Pod B keeps querying key epoch41.
~~~

"Subscriber reconnected" does not mean missed offline changes were applied. Run **checkpoint/epoch reconciliation** on reconnect or cap exposure with hard TTLs.

### 15.3. Redis keyspace notifications are not DB CDC

Redis keyspace notifications report Redis key `SET`/`DEL`/`EXPIRED`/eviction events; **they never observe SQL `UPDATE`s in the database**. They also share Pub/Sub delivery/replay limitations. Never treat Redis keyspace notifications as primary detection for external DB writes.

### 15.4. `CacheManager` eviction inside one JVM

~~~java
// LocalCatalogInvalidator.java - local cache.
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;

public final class LocalCatalogInvalidator {
    private final CacheManager localCacheManager;

    public LocalCatalogInvalidator(CacheManager localCacheManager) {
        this.localCacheManager = localCacheManager;
    }

    public void invalidateQueryRegion() {
        Cache cache = localCacheManager.getCache("catalogQueries");
        if (cache != null) {
            cache.clear(); // Scoped strictly to this manager.
        }
    }
}
~~~

If `localCacheManager` is Pod A's Caffeine, `clear()` affects **only Pod A**. On a shared Redis manager, clearing an entire region can scan/delete huge keysets non-atomically and trigger origin miss storms. Avoid `allEntries=true` on large query regions for small per-row updates.

### 15.5. Monotonic revision updates from CDC

When change events carry a reliable **per-tenant/dataset monotonic revision**, consumers enforce "never regress":

~~~lua
-- KEYS[1] = redis epoch key for one dataset/tenant
-- ARGV[1] = incoming monotonic epoch from origin
local current = redis.call('GET', KEYS[1])
local incoming = tonumber(ARGV[1])
if incoming == nil then
    return redis.error_reply('Invalid revision')
end
if current == false or incoming > tonumber(current) then
    redis.call('SET', KEYS[1], ARGV[1])
    return 1
end
return 0
~~~

This script is atomic **for one key on one Redis primary**. It does not turn Redis into the canonical source of revisions: Redis failovers can drop recently ACKed writes, CDC events can lag, and Lua's floating-point `tonumber` loses precision on huge integers. Keep revisions in safe integer ranges, bootstrap from the DB authority, and reconcile on state loss. Never use multi-server client timestamps as fences.

### 15.6. One invalidation can turn every pod cold simultaneously

Clearing L1+L2 or bumping a hot dataset's epoch makes thousands of queries miss at once. Guard with per-key Caffeine single-flight per JVM, Redis coordination if justified, origin bulkheads/rate limits, controlled warm-ups, and retry budgets. **Never sacrifice SLA freshness just for hit rate**, yet avoid needlessly broad clears that crash the origin.

## 16. Controlled Workflow for Out-of-ORM Data Mutations

DBA migrations or large ETL imports should carry a **cache runbook**, not just "run SQL and wait out TTL."

### 16.1. Before running batches/backfills

1. Identify **affected tables/partitions and columns**, including triggers, cascades, search indexes, and materialized views.
2. Build a dependency matrix of query-cache names, tenants, datasets, and public HTTP/CDN caches.
3. Verify CDC/outbox/polling captures the exact operations used (`UPDATE`, `MERGE`, `TRUNCATE`, partition swaps, index rebuilds).
4. Capture baselines: API p95/p99, L1/L2 hits/misses, DB QPS, replica lag, event lag, cache memory, freshness violations.
5. Decide invalidation scope: per-key, tenant/dataset epoch bump, or region clear; estimate post-change miss loads.
6. Test in staging with comparable data scale and pod counts, plus snapshot/rollback/origin recovery plans.

### 16.2. During import

~~~text
ETL starts
  |
  +-- Stage into staging tables / clean transaction boundaries
  +-- Verify CDC/outbox/revision coverage stays active
  +-- For batch-published snapshots, hide partial states from APIs
  +-- Watch replication lag and query/read consistency
  +-- Never wipe entire caches thousands of times per row
  +-- Apply backpressure to CDC consumers and origin fallbacks
~~~

A **staging → validate → publish generation** workflow collapses thousands of row invalidations into one epoch advance once the new generation is ready. If live SQL mutates production tables across many transactions, readers observe **intermediate states**; decide whether business allows that and pick matching snapshot/publish mechanics.

### 16.3. After COMMIT/publish

- Confirm dataset revision / CDC offset reached the target checkpoint—not merely "job exit code = 0."
- Confirm Caffeine L1 and Redis L2 converged across **multiple pods**, not one single-endpoint check.
- Probe representative queries: ID lookups, filtered lists, counts, sorts, page0/pageN, aggregates, cross-tenant isolation.
- Compare query outputs against the committed DB snapshot and async search indexes.
- Watch origin QPS/queues/retries as caches warm; avoid unbounded prewarming.
- Check HTTP/CDN invalidation when cached queries serve as HTTP responses; Redis `DEL` does not clear browser `max-age`.
- Log commit-to-visible lag, schema shifts, event counts, backlog depth, residual stale keys, and recovery actions.

### 16.4. If CDC pauses mid-batch

Never declare caches fresh before confirming the connector caught up. If log retention holds, resume from checkpoint and verify commit watermarks; if logs rotated away or mappings changed, **resnapshot/reconcile/bump generation** per tested runbook. Sensitive APIs should route to the origin or fail closed during resync rather than trusting stale L1.

## 17. Measurement: From External Commit to Accurate Query Result

A query cache can report 99% hits while serving wrong values for 20 minutes. Shift focus from "cache is running" to "**cache honors freshness contracts**."

### 17.1. Defining `commit_to_visible` per query scope

~~~text
T0: External writer COMMITs revision 42 on DB primary.
T1: CDC/outbox/poller detects event.
T2: Consumer bumps epoch / evicts Redis query region.
T3: Pods' Caffeine L1 updates or hits hard age.
T4: Valid GET on every pod returns result >= revision 42.

commit_to_visible = T4 - T0
~~~

**T4 requires a concrete measurement definition.** For query membership, checking one `ProductCard.revision` is insufficient; verify **result set, count, ordering, or materialized snapshot generation** against the dataset revision. When pods receive low traffic, send synthetic probes to measure convergence rather than assuming "zero complaints means zero staleness."

### 17.2. Separate metrics by tier

| Group | Metrics | Issues detected |
| --- | --- | --- |
| External updates | Committed changes/batches, affected tenants/datasets, revisions | Which sources changed and at which checkpoint? |
| CDC/outbox/poller | Commit→observed lag, connector backlog, oldest pending age | Missing, stuck, or lagging events? |
| Invalidation | Events processed, duplicate/old events, failures, target regions | Are consumers targeting right scopes? |
| Epochs | Authoritative vs. per-pod local epoch, regression attempts | Is L1 clinging to old versions? |
| Query cache | Hits/misses, fingerprint reuse, value bytes, entries, evictions | Is caching actually cutting load? |
| Origin | DB query QPS, p95/p99, pool saturation, replica lag | Are miss bursts overloading the origin? |
| Correctness | Sampled query diffs, stale reads, `commit-to-visible`, read-your-writes breaches | Wrong membership/order/counts? |
| Multi-layer | L1→L2→origin route shares, L1 age, Redis errors | Is L1 masking fresher L2 or DB? |
| Application | API p50/p95/p99, timeouts, errors, degraded paths | What is user impact? |
| Memory | Caffeine live heap/GC, Redis memory/keyspace, generation count | Are old epochs bloating RAM? |

**Separate hits from origin load:** L1 misses can hit Redis L2 without touching the DB; 20 concurrent Redis misses on one key can share one loader; background refreshes call the DB even on HTTP hits. Never equate `cache.missCount` with `sourceReads`.

### 17.3. Practical formulas

~~~text
L1 hit ratio  = L1 hits / (L1 hits + L1 misses)
L2 hit ratio  = L2 hits / actual lookups reaching L2
Origin ratio  = DB query executions / API query requests
Event lag     = event applied time - origin commit time
Stale rate    = stale sampled query results / checked sampled queries
~~~

Stale rates must document **sampling methodology** and exact pass criteria: compare against source snapshots/versions rather than hashing arbitrary IDs. Never run full DB queries for 100% of production requests just to monitor; use bounded sampling, canary queries, and synthetic tenant probes.

### 17.4. Impact-driven alerts

- CDC lag exceeding the query-cache region's staleness budget.
- Origin at revision 42 while one or more pods still use cached epoch 41 past hard age.
- Spike in query result mismatches after ETL or schema migrations.
- Unusual miss/origin QPS spikes after epoch bumps or region clears.
- Elevated Redis fill errors or serializer/key-schema errors during rolling deploys.
- Rapid L1/Redis memory growth from accumulating old epoch generations.

Tier alerts by business severity: never treat "catalog UI 10s stale" identically to "revoked access permissions still honored."

### 17.5. Privacy and metric label cardinality

Never place raw SQL, full query filters, `productId`, emails, high-cardinality tenant IDs, or raw cache keys into Prometheus labels. Use `cache_name`, `dataset`, `layer`, `operation`, `event_type`, `error_class`, bounded partition groups, and time buckets. Trace specific keys via access-controlled, redacted, sampled traces with fingerprint hashes.

## 18. Testing: Must Include a Real Writer Bypassing ORM/Invalidation

Unit testing `productService.save()` and asserting `@CacheEvict` **does not prove** resilience against out-of-ORM SQL. Test an update actor that **skips service callbacks**, Spring entity lifecycles, and app outboxes whenever that matches your threat model.

### 18.1. Minimal controlled test

~~~text
Setup:
  DB products: [A(active), B(active), C(inactive)].
  Cached query: ACTIVE -> [A,B].

Step 1: Spring GET ACTIVE -> cache miss -> [A,B].
Step 2: Spring GET ACTIVE -> cache hit -> [A,B].
Step 3: Separate connection/tx runs directly:
        UPDATE products SET status='ACTIVE' WHERE id=C;
        COMMIT;
Step 4: Do NOT invoke Spring repository.save, @CacheEvict, or entity listeners.
Step 5: GET ACTIVE before CDC/revision/TTL -> may see stale [A,B].
Step 6: Let CDC/poller apply new epoch.
Step 7: GET ACTIVE across multiple pods -> accurate [A,B,C].
~~~

This test is crucial because C **was absent from the prior cached result**; invalidating only "IDs already in the list" fails to catch it.

### 18.2. External JDBC update test over a real connection

~~~java
// Concept for integration test with matching DB/container.
// External update uses JdbcTemplate outside ORM services.
import org.springframework.jdbc.core.JdbcTemplate;

public final class ExternalSqlWriter {
    private final JdbcTemplate jdbc;

    public ExternalSqlWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public void activate(long tenantId, long productId) {
        jdbc.update(
                "UPDATE products SET status=? WHERE tenant_id=? AND id=?",
                "ACTIVE", tenantId, productId);
        // Real transaction must COMMIT before verifying external events.
        // This deliberately avoids ProductJpaRepository and @CacheEvict.
    }
}
~~~

`JdbcTemplate` pulls connections from `DataSource`, so inside an uncommitted `@Transactional` test method, external workers/CDC **won't see** the update yet. Use explicit transaction boundaries or separate committed connections in integration tests rather than expecting CDC to see uncommitted updates.

### 18.3. Use Testcontainers / real DBs for CDC

CDC tests require real DB log formats and connectors; H2/in-memory fakes do not simulate WAL/binlogs, CDC retention, replica lag, or transaction ordering. Verify:

1. Events emit **post-commit**, never for rolled-back transactions.
2. INSERT, UPDATE, DELETE, batch updates, relevant triggers/cascades, and DDL changes behave as designed.
3. Consumers handle **duplicates** and out-of-order events without regressing epochs.
4. Consumer crashes post-apply / pre-ACK never reactivate stale snapshots.
5. Paused connectors replay backlogs; log-retention overruns trigger resnapshot/reconciliation.
6. Sensitive fields are not over-exposed into events/logs.

### 18.4. Testing cache keys and origin snapshots

~~~java
// JUnit 5 - tests codec/fingerprint only, not full integration.
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ProductFingerprintTest {
    @Test
    void changingFilterOrPageChangesFingerprint() {
        ProductFilter base = new ProductFilter(
                42L, "desk", "ACTIVE", 0, 10_000, "vi", 0, 20);
        ProductFilter nextPage = new ProductFilter(
                42L, "desk", "ACTIVE", 0, 10_000, "vi", 1, 20);
        ProductFilter otherTenant = new ProductFilter(
                43L, "desk", "ACTIVE", 0, 10_000, "vi", 0, 20);

        assertNotEquals(
                QueryFingerprint.hash(base),
                QueryFingerprint.hash(nextPage));
        assertNotEquals(
                QueryFingerprint.hash(base),
                QueryFingerprint.hash(otherTenant));
    }
}
~~~

A single hash test doesn't verify every key dimension: test sort, currency, locale, visibility/projection, defaults, and URL normalization too. Also test that DTOs are immutable and free of JPA proxies/lazy collections in Caffeine/Redis.

### 18.5. Race test: stale fill after external COMMIT

~~~text
Reader A:
  GET queryKey epoch41 -> miss
  DB SELECT snapshot rev41 -> [A,B]
  [Barrier: pause before cache SET]

External Writer:
  INSERT product C ACTIVE
  COMMIT, dataset epoch42
  CDC consumer handles event, bumps epoch or evicts

Reader A:
  [Release barrier]
  attempts PUT [A,B] rev41 into cache

Reader B:
  GET active products with minimum epoch42
  Expect [A,B,C] from snapshot >= rev42.
~~~

Use latches/barriers or controllable fakes to enforce exact ordering—**never rely on `Thread.sleep(100)`** hoping races happen. With versioned keys, assert Reader A writes only to `epoch41` while Reader B ignores that old namespace. With shared-key CAS guards, assert revision fences survive entry deletion.

### 18.6. Multi-pod and event-lag tests

Run at least two instances:

~~~text
Pod A Caffeine L1: cached epoch41.
Pod B Caffeine L1: cached epoch41.
Redis L2: query results epoch41.
External SQL COMMIT: epoch42.
Consumer: Redis L2 evicted / epoch bumped.

Verify:
  Pod A receives durable event and updates L1.
  Pod B goes intentionally offline during publish, then reconnects.
  Pod B catches up or expires via hard TTL within budget.
  GETs on both A and B obey staleness contract.
~~~

With Redis Pub/Sub alone, this test exposes that events missed while Pod B is offline **are not replayed**. Record that behavior to justify adding TTL/reconciliation rather than blaming the test.

### 18.7. Negative cache, DELETE, and aggregate tests

| External operation | Test should verify |
| --- | --- |
| `INSERT` entity ID cached as `NotFound` | Missing marker clears after CREATE within contract |
| `DELETE` entity sitting on page 0 | Lists/counts and page boundaries update accurately |
| `UPDATE` row from outside filter into filter | New member appears despite prior absence from cached list |
| `UPDATE` row out of filter | Old member disappears; count/order stay accurate |
| `UPDATE category name` | Projections joining category stop serving old names |
| Bulk import of thousands of rows | Epoch coalescing, origin load, and memory stay in budget |
| External transaction rollback | Epoch never advances for uncommitted changes |
| Replica lag post-CDC event | Loaders never cache snapshots below minimum revision |
| DB snapshot restore | Epochs never silently regress to reuse stale cached generations |

### 18.8. Separate functional tests from benchmarks

Unit/integration tests lock down races and semantic correctness; benchmarks compare invalidation strategies, TTLs, and capacity on realistic workloads. Low p99 serving stale data beyond contract **is a failure**. Conversely, wiping all caches on every ETL gives freshness at the cost of DB collapse; choose safe, efficient middle ground.

## 19. Practical Scenarios and Diagnostics

### A. DBA updates directly, `@CacheEvict` never runs

An admin runs `UPDATE products SET status='INACTIVE' WHERE id=982` in an SQL client. The API only has `@CacheEvict` on `ProductService.deactivate()`. Redis query cache `activeProducts` still returns ID 982.

**Analysis:** SQL clients never invoke Spring AOP methods. Add CDC/trigger/revision-polling coverage or a mandatory manual-invalidation step for controlled SQL, backed by TTLs. Editing SpEL inside `@CacheEvict` does nothing when the method isn't called.

### B. JPA bulk update runs, same transaction reads stale entity

`@Modifying @Query` updates status for 5,000 products. The `EntityManager` had loaded several entities earlier and keeps returning stale managed state.

**Analysis:** Bulk DML bypasses per-entity tracking. Use `flushAutomatically`/`clearAutomatically` or `EntityManager.clear()/refresh` per contract; post-commit, invalidate Spring/Redis/Caffeine query caches too. Clearing persistence contexts **never** clears outer caches.

### C. Hibernate query cache keeps hitting after ETL commits

Hibernate query caching is on for `ACTIVE` queries while ETL modifies status directly in DB. Hibernate receives zero internal update-timestamp events.

**Analysis:** Hibernate ignores external SQL by default. Wire an external change feed to evict Hibernate query regions, disable query caching on externally mutated queries, or adopt TTL/revision strategies. Never confuse Hibernate query caches with Spring service `@Cacheable`.

### D. Product C drops in price, enters filter, yet stays missing

Query `price < 100` cached `[A,B]`. ETL lowers C from 105 to 90. The invalidation worker deletes by-ID cache for C, yet the cached list never contained C and keeps hitting `[A,B]`.

**Analysis:** Stale **membership**, not stale entity fields. Invalidate by tenant/category/filter dependency scope or bump dataset epoch; always test new filter entrants.

### E. INSERT alters page 0 while page 1 stays stale

A new product lands at the head of `ORDER BY created_at DESC`. Page 0 evicts for the new ID, yet page 1 retains shifted IDs, causing duplicates or missing items during frontend pagination.

**Analysis:** Pagination spans the whole ordered set; invalidate the query/page family, use snapshot/cursor pagination, or version datasets so readers never blend generations. Never patch one page alone.

### F. Using `MAX(updated_at)` misses DELETEs

A poller runs `SELECT MAX(updated_at) FROM products`. ETL deletes an older product; max timestamp stays unchanged, leaving stale count/list caches.

**Analysis:** Max timestamps are not monotonic change tokens covering deletes. Use transactionally updated dataset revisions, CDC DELETE events, or controlled invalidations; test deleting non-latest rows.

### G. CDC active yet a joined table wasn't captured

Query cards join `products` and `categories`. The connector tracks only `products`; a DBA renames `categories.name`. Cached results still serve old category names.

**Analysis:** Map query dependencies to **every table affecting projections**. Expand CDC coverage, adopt snapshot version vectors, or widen invalidation when lookup tables mutate. Audit CDC allowlists after migrations.

### H. Same-tenant CDC events arrive out of order

A consumer gets rev43 then rev42 across partitions/retries. Code blindly executes `SET epoch:tenant42 42`, reverting keys to an older namespace.

**Analysis:** Epochs must rise monotonically; enforce max/compare guards over properly scoped revisions reconciled with the canonical source. Never use multi-writer timestamps. Test duplicates and reordering.

### I. Epoch bumped, yet caches ingest stale snapshots

External writer COMMITs rev42; CDC flips Redis to epoch42. Reader sees epoch42, queries a lagging replica at rev41, and caches it under `epoch42` with a 90-second TTL.

**Analysis:** Fresh cache namespaces don't guarantee fresh read origins. Enforce `minimumEpoch` checks on snapshots; query primary or wait out replica lag per contract. Never cache under-versioned origin results—nor cache replica errors as `NotFound`.

### J. Redis invalidated yet one pod still serves old lists

Pod A receives the event and Redis L2 clears. Pod B missed Pub/Sub while disconnected and keeps serving `epoch41` from Caffeine L1.

**Analysis:** Shared L2 and local L1 have separate lifecycles. Add durable events/replay, periodic canonical epoch checks, or hard TTLs. Inspecting only `redis-cli` hides stale Pod B hits.

### K. Every external row edit clears all caches and crashes the DB

ETL updates 100,000 rows; on every CDC event the consumer triggers `@CacheEvict(allEntries=true)` on Redis. Keys scan/delete nonstop, Redis CPU spikes, and the DB absorbs millions of reloads.

**Analysis:** Coalesce events into dataset/tenant epochs, debounce per transaction/snapshot publish within freshness budgets, and protect the DB with bounded loaders and warm-ups. `allEntries=true` on large Redis regions is neither atomic nor cheap, often triggering heavy key scans/deletions.

### L. Outbox implemented yet ad-hoc script skips outbox

The team says "we implemented transactional outbox," while a DBA script directly runs `UPDATE products` without inserting outbox rows. API serves stale data until TTL expires.

**Analysis:** Outboxes are atomic only inside transactions **that actually write outbox rows**, not external SQL. Require DBAs to use revision/event-aware scripts or move detection to DB-level CDC. Audit write-path coverage on every schema change.

### M. Native UPDATE succeeds yet JPA `@Version` stays unchanged

`JdbcTemplate.update` edits status without bumping entity version. Query/ETag caches keyed by `@Version` keep old tags; conditional HTTP GETs return 304 despite changed representations.

**Analysis:** Manage source revisions across **all write paths** (native/bulk/triggers included), or compute validators from authoritative content/snapshots. JPA `@Version` does not auto-increment outside managed entity state. ETags must cover all representation dependencies too.

### N. Search index rebuilds without bumping catalog epoch

Origin DB rows stay unchanged while the search index reindexes with a new tokenizer/ranking model. Cached search queries keep old score ordering.

**Analysis:** Query caches also depend on **search index/model generations**, not just product rows. Embed `indexGeneration`/version in keys or clear search regions when publishing new indexes. Distinguish "origin data unchanged" from "query output unchanged."

### O. DB restored from backup while Redis keeps higher epoch

Redis holds `catalog:epoch104`, while the restored DB snapshot sits at canonical revision 90. One path fails because origin can't satisfy `minimumEpoch=104`; another lowers epoch to 90 and resurrects stale cached keys.

**Analysis:** Maintain a **restore runbook**: rotate dataset incarnation/generation IDs and rebuild/reconcile caches and canonical revisions—never compare monotonic tokens across diverged data lineages. Include source incarnation identity in keys whenever restores or forks can happen.

### P. Post-mutation, users still see stale queries from browser HTTP caches

DB and Redis query caches hold revision 42, yet `/api/products?category=desk` stays fresh in browser/CDN caches for 60 seconds, serving revision 41 without contacting the backend.

**Analysis:** Trace the full chain: DB → Hibernate/Spring/Caffeine/Redis → HTTP/CDN/browser. Backend invalidation never purges already-issued browser caches with `max-age`. Align `Cache-Control`/`ETag`/304/URL versioning with freshness SLOs rather than declaring victory upon Redis `DEL`.

### Q. Origin edited permissions yet query cache exposes another tenant's data

Query keys cover filters and pages while omitting tenant/visibility because "caching only optimizes category browsing." Tenant 84 receives cached results from Tenant 42.

**Analysis:** Data-isolation breach, far worse than staleness. Keys must embed every scope affecting results; run auth/tenant guards **before cache hits**. Never let external invalidation events lacking tenant context clear wrong tenants or mix tenant data. Skip shared caching for permission-sensitive queries lacking strong security policies.

### R. ETL missed CDC events after log retention expired

The CDC connector stayed offline for days; DB logs rotated past its last checkpoint. The team restarts the connector, sees `RUNNING`, and assumes caches are caught up.

**Analysis:** Connector liveness does not mean complete change history. Verify watermark/offset continuity; on gaps, resnapshot/reconcile/advance generations per runbook and restrict stale cache usage on sensitive paths during recovery.

## 20. Checklist for Designing and Operating External-Update-Safe Query Caching

### 20.1. Understand writers and dependencies

- [ ] Enumerated **every write path**: ORM entity ops, bulk JPQL, native SQL, `JdbcTemplate`, ETL, DBA scripts, migrations, triggers, peer services, imports/restores.
- [ ] Never assumed `@Transactional`, JPA listeners, or `@CacheEvict` cover writers that bypass them.
- [ ] Separated JPA persistence context, Hibernate L2, Hibernate query cache, and Spring Cache/Caffeine/Redis along with what invalidates each.
- [ ] Handled bulk DML flush/clear on persistence contexts, entity versioning, and explicit query-region invalidation.
- [ ] Mapped dependency graphs from cached queries → tables/fields/lookups/indexes/model versions affecting outputs.
- [ ] Tested edits moving entities **into** and **out of** filters—not only updating rows already in cached lists.
- [ ] Covered sorts, pagination, COUNT, aggregates, joins, search indexes, and derived projections, not only by-ID lookups.

### 20.2. Reliable detection of external commits

- [ ] Selected strategy—writer events/outbox, CDC, triggers, revision polling, epochs, or TTL—aligned with freshness SLOs.
- [ ] Outbox considered sufficient only when **every relevant writer** writes outbox events inside its transaction.
- [ ] For CDC, confirmed table coverage, INSERT/UPDATE/DELETE/DDL support, checkpoints, and resnapshot plans on retention gaps.
- [ ] Events carry source identity, tenant/dataset, entity/scope, `eventId`, and reliably ordered revisions/tokens.
- [ ] Consumers handle duplicates, reordering, and retries without lowering epochs or dropping pending events.
- [ ] Polling/revisions detect DELETEs and timestamp-bypassing edits rather than relying unguarded on `MAX(updated_at)`.
- [ ] Direct external writers follow runbooks advancing canonical dataset revisions only **after COMMIT**.
- [ ] Measured end-to-end lag origin→CDC/outbox→Redis→L1 with explicit stale bounds.

### 20.3. Cache keys, versioning, and multi-tier coordination

- [ ] Query fingerprints embed tenant, filters, sort, page/cursor, locale, currency, projection, auth scope, and schema version where relevant.
- [ ] Inputs normalize/validate and encode unambiguously; query cardinality explosion is bounded.
- [ ] Cache values use immutable DTOs, never managed JPA entities or mutable lazy collections.
- [ ] Dataset epochs/versioned keys cannot collide after DB restores or lineage changes.
- [ ] Epochs have one canonical authority and never regress on old events or Redis failovers.
- [ ] Selected epochs stay within freshness contracts rather than lingering indefinitely in local Caffeine.
- [ ] Loaders verify snapshots reach `minimumEpoch`, never caching lagging replica state under new epoch keys.
- [ ] Caffeine L1, Redis L2, Hibernate caches, and HTTP/CDN each have explicit invalidation/freshness rules.
- [ ] Old query generations have TTLs/capacity bounds rather than filling heap/Redis forever.

### 20.4. Failures, origin load, and correctness

- [ ] Never convert Redis/CDC timeouts into cache misses and then **authoritative NotFound**; separate infra errors from missing data.
- [ ] Never use cached queries for transactional inventory, payments, or revoked permissions requiring live current state.
- [ ] Origin bulkheads, timeouts, retry budgets, hot-key coalescing, and load shedding protect DBs when epoch bumps chill caches.
- [ ] Cache GET errors fall back to DB within budget; PUT/EVICT errors trigger repair/alerts per business contract.
- [ ] Handled readers loading **pre-commit** stale data and putting **post-invalidation** via versions/fences/epochs/TTLs.
- [ ] Accounted for replica lag, index lag, restore/failover, event gaps, and browser/CDN TTLs in stale budgets.
- [ ] Benchmarked cache clears on Redis Cluster/large regions; avoid frequent full-keyspace scans/deletes per row update.
- [ ] Documented quantitative eventual consistency budgets instead of claiming "staleness heals eventually."

### 20.5. Testing and operations

- [ ] Integration tests include an SQL/JDBC writer **skipping ORM callbacks** with genuine commits.
- [ ] Tested Hibernate persistence contexts holding stale managed entities post-bulk-update and verified flush/clear behavior.
- [ ] Tested CRUD/DDL/ETL CDC coverage, duplicate/reordered events, consumer crashes, replays, and log retention limits.
- [ ] Tested CDC paused + missing outbox + missing poll markers to verify gap detection or safe fallbacks.
- [ ] Tested query membership, pagination, counts, aggregates, and join-dependent edits—not only by-ID lookups.
- [ ] Tested stale repopulation with barriers and replica lag under `minimumEpoch` without relying on `Thread.sleep`.
- [ ] Tested two-pod Caffeine L1 + Redis L2 with an offline Pub/Sub subscriber proving hard TTL/reconciliation recovery.
- [ ] Tested multi-tenancy and permission scopes ensuring zero cross-scope leakage.
- [ ] Tracked per-tier cache hits/misses, origin QPS/p95/p99, key cardinality, heap/Redis memory, and stale-read rates.
- [ ] Dashboards track lag from source COMMIT → event observed → cache applied → query result converged.
- [ ] Maintained runbooks for ETL preflight, epoch publishing, origin fallbacks, warm-ups, rollbacks/restores, and CDC resnapshots.
- [ ] Kept destructive chaos/canary validation safely scoped outside live production data.

### 20.6. Quick decision rules

| Question | Initial choice |
| --- | --- |
| Every writer is controlled and code-modifiable? | Unified write API + transaction/outbox + fallback TTL |
| External SQL/ETL/DBA exists needing fast detection? | CDC/DB-level change feed or reliable triggers/watermarks |
| Queries span thousands of filter/page combos? | Dataset/tenant epochs instead of enumerating cached keys |
| Queries mutate constantly with low reuse? | Consider skipping caching or short TTL + admission/capacity caps |
| Multiple pods run Caffeine L1? | Durable events/replay/reconciliation/hard TTLs, not Redis `DEL` alone |
| Read replicas or indexes lag? | Minimum revision checks, primary/snapshot reads, or bounded staleness |
| Source decides money, permissions, or stock? | Transactional origin reads/writes; cache strictly as UI hint/display |
| CDC stopped and log retention expired? | Resnapshot/reconcile/advance generation—never assume `RUNNING` means converged |

**Takeaway:** **Query caches cannot rely solely on the ORM or `@CacheEvict` when the database mutates outside those paths.** Keeping cached lists, filters, sorts, and counts valid demands **change signals covering all writers**, mapping events to **accurate dependency scopes**, coordinating **revisions/epochs** against post-commit stale fills, and verifying convergence across **Hibernate → Caffeine → Redis → HTTP** within staleness budgets. Well-engineered **DATA_CACHING** cuts latency and origin load **while protecting correctness, freshness, capacity, and access boundaries** whenever out-of-app SQL or ETL modifies the database.
