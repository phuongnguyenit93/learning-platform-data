# Distinguishing Stale Index Results from Stale Data in Caches

## 1. The Problem: One Record, Yet Users See Different Versions

In a **Spring Data Couchbase** application, a user just updated an order status from `CREATED` to `PAID`. The order detail API returns `PAID`, while the history screen still shows `CREATED`. The development team turns on `REQUEST_PLUS` for the SQL++ query, yet the screen still does not change. Is the Couchbase Index Service updating slowly?

**You cannot conclude that.** Stale data has at least two very different causes:

1. **Index has not caught up (index lag):** the Query Service is using a secondary index that does not yet reflect the new mutation. The SQL++ query may miss rows, still match old predicates, or have its fetch/covering plan affected.
2. **Cache has not been refreshed (stale cache):** the application, Redis, Caffeine, HTTP gateway/CDN, or browser is returning **the result of a previous read**, possibly without sending a new query to Couchbase at all.

The two causes require two different fixes. Setting `REQUEST_PLUS` helps an SQL++ query actually sent to Couchbase wait for a sufficiently fresh index; **it does not clear cached results and does not force a cache to call the database again**.

This lesson belongs to the **Consistency** chapter of the **SPRING_DATA_COUCHBASE** module, where we build Couchbase access layers using document mapping, Repository, `CouchbaseTemplate`, SQL++, and the Java SDK; while weighing bucket/scope/collection, indexes, TTL, CAS, transactions, reactive APIs, performance, and operability.

**After this lesson, you should be able to:**

- Pinpoint the exact source of stale data: source document, GSI, Search index, cache, or presentation layer.
- Trace read/write paths and identify where lag can arise.
- Diagnose in order: KV source → direct SQL++ execution → service with/without cache → HTTP/UI.
- Explain why `NOT_BOUNDED`, `REQUEST_PLUS`, and `MutationState` do not replace cache invalidation.
- Write Spring Data Repository, SQL++, and Spring Cache examples illustrating cache-aside, eviction, and TTL strategies.
- Avoid bugs such as missing tenant in cache keys, incomplete invalidation, refill race conditions, and Spring self-invocation pitfalls.
- Design integration tests that reproduce stale caches **deterministically**, without forcing indexes to always lag.
- Set separate freshness SLOs for the data source, indexes, and caches.

## 2. The Big Picture: Two Places Where "Stale" Lives in Different Layers

~~~mermaid
flowchart TD
    U["Client / Browser"] --> H["HTTP cache / CDN / reverse proxy"]
    H --> A["Spring Controller"]
    A --> C{"Application cache hit?"}
    C -->|Hit| R["Return cached value"]
    C -->|Miss| S["Service / Repository / Template"]
    S --> KV["KV get by document ID"]
    S --> Q["SQL++ query by field"]
    KV --> D[("Data Service: source document")]
    D --> I[("Index Service: secondary index")]
    I --> Q
    Q --> S
    S --> C
    R --> A
    A --> U
~~~

This diagram is general; depending on the application, caches can sit in the service, shared Redis, gateway, browser, or multiple layers simultaneously. Not every application enables all of these caches.

**The crucial difference:**

- **Index lag:** the SQL++ query **actually ran on Couchbase**, yet the index serving the query had not reflected the mutation at the required bound.
- **Stale cache:** **no new query may have run at all**; a previously saved value was returned based on cache key and expiration/invalidation policy.

Sometimes **both occur together**: a `NOT_BOUNDED` SQL++ query returns unrefreshed results, and then the application cache retains those results for several minutes. In that case, fixing index freshness alone is not enough.

## 3. Running Example: Customer and Order

Suppose the business collection is:

~~~text
Bucket       : shop
Scope        : sales
Collection   : orders
Document ID  : order::o-1001
~~~

Body before payment:

~~~json
{
  "customerId": "c-1001",
  "status": "CREATED",
  "createdAt": "2026-11-25T08:00:00Z",
  "totalVnd": 350000
}
~~~

After payment succeeds, the source data becomes:

~~~json
{
  "customerId": "c-1001",
  "status": "PAID",
  "createdAt": "2026-11-25T08:00:00Z",
  "totalVnd": 350000
}
~~~

The application provides:

1. `GET /orders/o-1001`: reads one Order by ID; may use KV and may be `@Cacheable`.
2. `GET /customers/c-1001/orders?status=PAID`: SQL++ query by fields and index.
3. History page: uses HTTP cache or separate frontend state depending on implementation.
4. A payment endpoint: updates the Order via Repository/SDK with concurrency control.

The same `CREATED → PAID` transition can produce these symptoms:

| Symptom | Cause to suspect |
| --- | --- |
| KV reads Order as PAID, SQL++ filtering `status=PAID` misses Order | Index/query plan/filter/consistency |
| KV reads Order as PAID, direct SQL++ sees PAID, service still returns CREATED | Cache in service/Redis, mapping, or different code path |
| Service returns PAID yet browser HTTP response stays CREATED | Gateway/CDN/browser cache or UI state |
| Service cache misses, initial SQL++ returns CREATED and gets cached | Index lag **combined with** stale cache |
| Two Spring instances return different values for the same URL | Per-instance local cache or mismatched deployment configs |
| SQL++ `REQUEST_PLUS` succeeds yet UI remains stale | Cache/frontend sits **after** SQL++ or no new query was sent |

Always verify the actual data path rather than defaulting to "it's Couchbase".

## 4. Foundational Concept: "Freshness" Is Not a Single Property

At least five layers must be separated:

| Layer | Definition of freshness | Example tools |
| --- | --- | --- |
| **Source document** | Mutation acknowledged and read via exact active KV path | SDK `Collection.get`; `findById` |
| **GSI secondary index** | Up to what watermark the index processed mutations before scanning | SQL++, `QueryScanConsistency` |
| **Application cache** | Whether the cached value was replaced/removed after mutation | Spring Cache, Caffeine, Redis |
| **HTTP/CDN cache** | Whether HTTP responses are cached and valid per headers/policies | `Cache-Control`, `ETag`, gateway |
| **Frontend state** | Whether UI renders a fresh response or a client-stored snapshot | SPA query cache, state store |

There are also **replica reads**, **Search/FTS indexes**, cross-cluster sync, and background read models. Each has its own semantics; do not lump them into "SQL++ index lag" simply because symptoms all look like unrefreshed data.

### 4.1. Spring Data Couchbase has no JPA-style persistence context

A read Java entity is not automatically managed with dirty checking by Spring Data Couchbase as in JPA. Mutating a Java object **does not auto-flush to the database**. However, an object **retained by the application in memory/cache** can still become stale. These are two separate issues:

- **`save` was never called:** the database may never have received the mutation.
- **`save` succeeded yet cache was not invalidated:** the database changed while the application keeps returning the old copy.

Do not apply JPA's `EntityManager.refresh` mental model to solve missing invalidation in Spring Cache.

## 5. Timeline A: Stale Data Caused by Secondary Index

~~~text
T0  KV replace Order.status = PAID succeeds
T1  Active KV get(order::o-1001) -> PAID
T2  GSI on status has not applied mutation yet
T3  SQL++ NOT_BOUNDED WHERE status = "PAID"
    -> may not return the newly transitioned Order yet
T4  Index Service catches up with mutation
T5  SQL++ by status -> can return the Order
~~~

Direct observation steps:

- Read KV by metadata ID to verify the source body.
- Run **real SQL++ directly against Couchbase**, bypassing cached services.
- Compare the same query with `NOT_BOUNDED` and `REQUEST_PLUS` if supported by the API.
- Check index online state, generated SQL++, and `EXPLAIN`.

`REQUEST_PLUS` instructs relevant indexes to catch up to mutations up to a bound determined when the query starts, avoiding scans before the index is fresh enough. It may wait on the Index Service and increase latency/timeouts.

**There is no rule that `NOT_BOUNDED` SQL++ is always stale.** On a lightly loaded cluster, the index may update in time before the first query.

## 6. Timeline B: Stale Data Caused by Cache

~~~text
T0  GET /orders/o-1001
    -> cache miss -> KV get status=CREATED
    -> cache stores Order(CREATED)

T1  POST /orders/o-1001/pay
    -> Couchbase writes status=PAID successfully
    -> stale cache entry is NOT removed

T2  GET /orders/o-1001
    -> cache hit -> Order(CREATED)
    -> NO new KV get

T3  Cache TTL expires or entry is evicted
T4  GET /orders/o-1001
    -> cache miss -> KV get status=PAID
~~~

Here no index is involved. Even the strongest `REQUEST_PLUS` on a SQL++ query **has no effect** because the request at T2 is served directly from cache. If the cache entry's data source was a KV read, SQL++ isn't even in this flow.

### 6.1. A dangerous scenario: caching results of an unrefreshed index query

~~~text
T0  Write new Order succeeds
T1  NOT_BOUNDED query (index has not caught up) -> history misses Order
T2  Application cache stores list missing Order (5-minute TTL)
T3  Index catches up with mutation
T4  History still misses Order due to cache hit
T5  After TTL or invalidation, new query fetches different result
~~~

The initial cause was index lag, yet **the duration of wrong results is prolonged by caching**. This is why you must diagnose **both indexes and caches**, rather than treating them as mutually exclusive possibilities.

## 7. Quick Distinction Table During Incident Investigation

| Check | If cause is index lag | If cause is application cache |
| --- | --- | --- |
| Active KV get by ID | May see the new mutation | May also see the new mutation |
| Direct SQL++ query bypassing app cache | Can be stale under NOT_BOUNDED | Usually already fresh if index caught up |
| Direct SQL++ with REQUEST_PLUS | Has mechanism to wait for fresh index | Does not alter cache entries |
| Calling service on cache hit | May not touch Index Service | Can repeatedly return stale value |
| Evict specific cache key then call again | May remain stale if SQL++ has not caught up | Usually shows fresh if source/query is fresh |
| Wait for index to catch up without evicting | Direct query becomes fresh | Service cache may stay stale |
| Two application instances return differently | Not enough to blame only index | Suggests unsynchronized local cache, though code paths still need checking |
| Query Service logs/metrics stay flat on endpoint calls | Unlikely caused by a fresh SQL++ query on that request | Sign that the request was served from cache or an upstream layer |

**A single check is not absolute proof.** For instance, evicting cache and still seeing stale data could be index lag, another HTTP cache layer, wrong collection, or query filters. Combine multiple pieces of evidence.

## 8. Ordered Diagnostic Method

~~~mermaid
flowchart TD
    A["User reports stale data"] --> B{"Was write ACKed?"}
    B -->|Unclear / timeout| C["Check status by key and idempotency"]
    B -->|Yes| D["Read active KV by ID"]
    D --> E{"Does KV reflect new value?"}
    E -->|No| F["Check write path, keyspace, replica, TTL, transaction"]
    E -->|Yes| G["Run SQL++ directly, bypassing app cache"]
    G --> H{"Is direct SQL++ accurate?"}
    H -->|No| I["Inspect index plan, WHERE, REQUEST_PLUS, index lag"]
    H -->|Yes| J["Call service with and without cache"]
    J --> K{"Is service still stale?"}
    K -->|Yes| L["Cache key/eviction/TTL/instance"]
    K -->|No| M["HTTP gateway/CDN/browser/frontend state"]
~~~

### 8.1. Stage 1 — Verify the write

- Did the request truly succeed or was it only optimistic UI?
- Are document ID, bucket, scope, and collection exact?
- Were `save`/`replace` called, or was the Java object only mutated in memory?
- Was there an optimistic locking/CAS conflict or transaction rollback?
- If timed out, is there a chance the write succeeded while the client missed the ACK?

Do not conclude "the index has not updated" if the database was never actually **written**.

### 8.2. Stage 2 — Verify source via KV

Use `findById` or Couchbase Java SDK `collection.get(id)` on the **right collection and active path**. If the source still reads CREATED, fix the write path instead of starting by wiping every cache.

### 8.3. Stage 3 — Verify the query index

Execute SQL++ directly with exact parameters and keyspace, inspecting `EXPLAIN` and scan consistency. If `REQUEST_PLUS` succeeds with proper query logic and returns fresh results, SQL++ is not the cause of **the service currently returning stale responses** at that point.

### 8.4. Stage 4 — Bypass each cache layer

In a controlled test/diagnostic environment:

- Call Repository/Template/SDK directly instead of the `@Cacheable` method.
- Compare cache hit/miss and source query timing.
- Evict the **exact key** and retry, checking if another cache wraps further out.
- Probe across individual instances to detect differing local caches.
- Inspect HTTP headers, `304` status, CDN caching, and frontend query caches.
- Never expose a public "bypass cache" switch to arbitrary users if it causes load spikes or data leaks.

## 9. Separating Query Result Discrepancies from Document Body

In SQL++, how the query uses an index shapes discrepancy behavior:

- **Index lacks new insert:** field query may miss the new ID.
- **Index has not applied field update:** query may still/not yet match filter predicates.
- **Index has not applied delete:** index may still hold traces of a removed document.
- **Covering query:** some fields may be returned straight from the index without fetching the body.
- **Non-covering query:** the Query Service may fetch the source body when needed, making observed rows/values differ from reading only the index.

Therefore, **never claim** "index lag means SQL++ always returns the full old JSON". Analyze query plan, field predicates, projections, and fetches.

### 9.1. Distinguish query plan cache from result cache

The fact that Couchbase Query Service can use **prepared statement/plan caching** does not mean it defaults to returning **stale data rows** from a result cache. A prepared plan reuses execution strategy, not stale result sets. Nor do the Java SDK or Repository automatically cache all SQL++ results.

When saying "stale cache", point to **the specific cache actually configured and serving results**, never inferring it from prepared statement usage.

## 10. SQL++ Consistency Levels Only Govern Queries That Actually Run

Couchbase SQL++ typically provides:

| Mode | Goal | Limitation |
| --- | --- | --- |
| `NOT_BOUNDED` | Does not require index to wait for new mutations before scan | May use an index that has not caught up |
| `REQUEST_PLUS` | Waits for relevant indexes to catch up to request bound before scan | Can raise latency; does not fix caches |
| `AT_PLUS` / `consistentWith(state)` | Waits for index to reflect specific mutation tokens | Needs suitable tokens/state; does not fix caches |

What remains true across all three:

- If a query never executes due to a cache hit, **no scan consistency is enforced**.
- A cache sitting **after** the query can store freshly read results and continue serving them after the index changes.
- A row excluded by `WHERE`/`LIMIT` will not appear simply from higher consistency.
- Scan consistency modes do not protect CAS, transactions, or uniqueness.

### 10.1. Why can REQUEST_PLUS be right yet users still see stale data?

Service example:

~~~java
@Cacheable(cacheNames = "order-history", key = "#customerId")
public List<OrderDocument> history(String customerId) {
    // Repository method is annotated with REQUEST_PLUS.
    return orderRepository.findFreshByCustomerId(customerId);
}
~~~

When `customerId` already has a cached entry, Spring Cache returns the result before running the method body, so `findFreshByCustomerId` **is never called**. That is why a consistency annotation on a Repository cannot replace cache policy.

## 11. Spring Data Repository: Creating an Uncached Read Path for Verification

Minimal entity:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("sales")
@Collection("orders")
public class OrderDocument {
    @Id
    private String id;

    @Field
    private String customerId;

    @Field
    private String status;

    @Field
    private String createdAt;

    @Version
    private Long version;

    public OrderDocument() { }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }
    public String getCustomerId() { return customerId; }
    public void setCustomerId(String v) { this.customerId = v; }
    public String getStatus() { return status; }
    public void setStatus(String v) { this.status = v; }
    public String getCreatedAt() { return createdAt; }
    public void setCreatedAt(String v) { this.createdAt = v; }
    public Long getVersion() { return version; }
    public void setVersion(Long v) { this.version = v; }
}
~~~

Repository:

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.couchbase.repository.ScanConsistency;
import com.couchbase.client.java.query.QueryScanConsistency;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String> {

    // Query by field; default usually does not force index catch-up.
    List<OrderDocument> findByCustomerId(String customerId);

    // Separate query requiring high freshness.
    @ScanConsistency(query = QueryScanConsistency.REQUEST_PLUS)
    List<OrderDocument> findByCustomerIdAndStatus(
            String customerId, String status);
}
~~~

- `findById(id)` typically uses KV, needing no secondary index.
- Both field-based derived queries typically run SQL++/index.
- `@ScanConsistency` takes effect **when the query method actually executes**, not over caches sitting ahead of the method.
- `@Version` uses CAS for optimistic locking, not index freshness or cache invalidation.

To prevent production queries from returning unbounded data, add `Pageable`/`Slice`/`Page` or a query with an appropriate `LIMIT`. The code above clarifies paths and annotations rather than a final pagination design.

## 12. SQL++ and Indexes: Diagnose the Query Properly Before Blaming Cache

Example query:

~~~sql
SELECT META(o).id AS documentId,
       o.customerId, o.status, o.createdAt
FROM `shop`.`sales`.`orders` AS o
WHERE o.customerId = $customerId
  AND o.status = $status
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

Starter index:

~~~sql
CREATE INDEX ix_orders_customer_status_date
ON `shop`.`sales`.`orders`(customerId, status, createdAt DESC);
~~~

Verify:

1. Index exists and is online on the right keyspace.
2. SQL++ generated by Spring Data may add a type discriminator; raw SDK queries may differ.
3. `EXPLAIN` shows a sensible index plan; filters/sorts/projections serve the use case.
4. Parameter binding is used, never concatenating arbitrary input into SQL++.
5. Tenant/authorization filters do not inadvertently exclude the Order.
6. `LIMIT 20` does not exclude the expected document due to 20 newer Orders.

A direct `REQUEST_PLUS` query succeeding with the right result is **strong evidence to pivot investigation toward caches** when the service still returns stale content. It does not prove every HTTP request hits the same code path.

## 13. Inspecting Directly via the Java SDK Without Going Through Spring Cache

~~~java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;
import com.couchbase.client.java.query.QueryResult;
import com.couchbase.client.java.query.QueryScanConsistency;

public class DirectCouchbaseDiagnostics {
    private final Cluster cluster;
    private final Collection orders;

    public DirectCouchbaseDiagnostics(Cluster cluster) {
        this.cluster = cluster;
        this.orders = cluster.bucket("shop")
                .scope("sales")
                .collection("orders");
    }

    public JsonObject getById(String id) {
        return orders.get(id).contentAsObject();
    }

    public QueryResult listPaidByCustomer(String customerId) {
        String sql = """
            SELECT META(o).id AS documentId,
                   o.customerId, o.status
            FROM `shop`.`sales`.`orders` AS o
            WHERE o.customerId = $customerId
              AND o.status = "PAID"
            """;

        QueryOptions options = QueryOptions.queryOptions()
                .parameters(JsonObject.create()
                        .put("customerId", customerId))
                .scanConsistency(QueryScanConsistency.REQUEST_PLUS);

        return cluster.query(sql, options);
    }
}
~~~

Here there are **no Spring Cache annotations**, so both methods actually call Couchbase when invoked. The SQL++ query uses an appropriate index and obeys `REQUEST_PLUS` semantics; the KV get uses no secondary index. To prevent information leaks, run diagnostics only in authorized environments and avoid logging full bodies or credentials.

Note: SDK direct queries **do not automatically apply** Spring Data converters and type discriminators. If JSON/schemas differ, Repository and SDK results can differ due to mapping, not just consistency.

## 14. Caching in Spring Applications: The Cache-Aside Mechanism

In Spring Boot, a common pattern enables Spring Cache:

~~~java
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
public class CacheConfiguration {
}
~~~

A detail-reading service:

~~~java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class OrderDetailReadService {
    private final OrderRepository repository;

    public OrderDetailReadService(OrderRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "order-by-id", key = "#documentId")
    public OrderDocument detail(String documentId) {
        return repository.findById(documentId)
                .orElseThrow();
    }
}
~~~

Flow:

- Cache miss → run Repository KV get → cache result by key.
- Cache hit → return stored entry → **Repository is not executed**.
- If another write modifies the Order without evicting/updating the cache, the entry retains the old state.

`@EnableCaching`/`@Cacheable` does not automatically create distributed coherency with Couchbase KV. The cache provider may be an in-JVM cache, Redis, or another configuration. Verify the actual provider and its TTL/eviction policies.

### 14.1. Cache keys must capture sufficient context

Do not merely avoid collisions between two Order IDs. In multi-tenant applications or data with per-user permissions, cache keys must also isolate **tenant, roles/permissions, locale, filters, sorting, and page** across whatever affects results.

Conceptual example:

~~~text
tenantId + customerId + status + pageSize + cursor
~~~

However, **cache keys do not replace authorization**. Enforce access checks before returning data and design caches to prevent data leaks across users/tenants.

## 15. Eviction After Write: A Controlled Example

When updating an Order, you can configure eviction for the detail cache:

~~~java
import org.springframework.cache.annotation.CacheEvict;
import org.springframework.stereotype.Service;

@Service
public class OrderWriteService {
    private final OrderRepository repository;

    public OrderWriteService(OrderRepository repository) {
        this.repository = repository;
    }

    @CacheEvict(cacheNames = "order-by-id", key = "#documentId")
    public OrderDocument changeStatus(
            String documentId, String newStatus) {

        OrderDocument order = repository.findById(documentId)
                .orElseThrow();

        order.setStatus(newStatus);
        return repository.save(order);
    }
}
~~~

With standard Spring Cache annotations, post-method eviction runs once the method completes successfully; if it fails earlier, eviction skips by default. This is safer than clearing the cache **before** the mutation is acknowledged.

Still, this is only a **basic pattern** with clear limits:

1. A write on a **different** code path (SDK, batch job, another service) does not invoke the eviction method.
2. Updating an Order can affect **list caches** by customerId/status, not only the detail cache by Order ID.
3. Multi-document updates inside a transaction require proper **after-commit** eviction, not simply after a Java method returns.
4. Between a cache miss and a cache evict, a race can refill the cache with stale data.
5. If eviction fails after the write committed, a corresponding recovery/retry/TTL mechanism is needed.

Do not use `@CacheEvict` as a substitute for CAS or transactions. `@Version`/CAS protects concurrent updates on documents; cache eviction serves freshness for subsequent reads.

## 16. List Caches Are Harder to Invalidate Than Single-Document Caches

Suppose a cache stores the result of `findByCustomerIdAndStatus("c-1001", "CREATED")`. When the Order moves to `PAID`, the system must consider:

- `CREATED` list: the Order no longer belongs in the result set.
- `PAID` list: the Order now needs to appear.
- Other pages/sorts/filters for the same customer.
- Aggregate/dashboard caches if used by the app.
- Other instances or caches outside the JVM.

Evicting only `order-by-id:order::o-1001` **is not enough** to refresh all lists.

### 16.1. Simple approach for practice exercises

You could evict the entire list cache:

~~~java
@CacheEvict(cacheNames = "order-history", allEntries = true)
public OrderDocument saveOrder(OrderDocument order) {
    return repository.save(order);
}
~~~

This is easy to follow yet **can trigger cache stampedes** and hurt hit rates if data is large or write rates are high. Do not treat this as a production-ready default.

### 16.2. Selective approaches

Design keys by customerId/status/filter/page and maintain an auxiliary mapping or key-group strategy to evict affected results. When an Order changes `customerId`, invalidate **both the old and new groups**.

Other options:

- Short TTLs for lag-tolerant lists.
- Cache aggregate results over time windows rather than caching sensitive transaction lists.
- Versioned cache keys or application-maintained namespace versions.
- Post-commit event-driven invalidation, with handling for lost or out-of-order events.
- Skip caching on queries where invalidation overhead outweighs caching benefits.

Do not write a rule "evict by customerId" if actual cache keys also contain tenant, status, and cursor: you must resolve the exact affected entries.

## 17. Cache TTL Differs from Couchbase Document TTL/Expiry

Similar terms belonging to two independent systems.

| Concept | Location | Meaning |
| --- | --- | --- |
| **Couchbase document TTL** | Document metadata/expiry in Data Service | Document expires under storage policy |
| **Cache TTL** | Caffeine/Redis/application cache/HTTP cache | How long a cached copy stays before expiring |
| **JSON field `expiresAt`** | Business data in body | Does not create Couchbase TTL automatically without config/API |
| **HTTP `max-age`** | Response cache-control policy | Clients/proxies may reuse old responses within allowed window |

Example:

~~~text
Couchbase Order remains valid for 10 years
Application cache retains Order copy for 60 seconds
HTTP cache retains response for 30 seconds
~~~

The freshness users see depends on every participating layer. If source data changes right after a cache fill, users may see the old copy until the cache is invalidated/expired. **TTL only bounds lifetime per policy**; it does not guarantee every read-after-write is fresh.

In particular, TTLs for sessions/security tokens must coordinate authoritative source, revocation, and caches; never let a cache accept an expired session simply because the cache entry hasn't expired yet.

## 18. Caffeine/Local Cache vs. Redis/Distributed Cache Have Different Characteristics

| Characteristic | Local cache per JVM | Distributed cache such as Redis |
| --- | --- | --- |
| Scope | Each instance holds its own entries | Multiple instances can share |
| Pros | Very fast access, no network hop | Shared cache state across instances |
| When one instance updates and evicts | Other instances may still hold stale entries | Shared-key eviction easier to coordinate on the same Redis |
| Invalidation difficulty | Needs broadcast or TTL across multiple instances | Must handle races, network errors, and cache operation consistency |
| When cache is unavailable | May fall back to database per design | Must have degradation/fallback policy and timeouts |

Do not assume Redis **automatically guarantees** synchronization with Couchbase. Redis is merely a cache store; the application still must update/evict entries at the right time. Moreover, an instance may run a local cache in front of Redis, adding yet another layer to invalidate.

### 18.1. Signs of unsynchronized local caches

If requests to instance A return `PAID` while instance B returns `CREATED`, check:

- Whether the cache provider is local per instance.
- Whether evictions propagate to all instances.
- Whether the load balancer uses sticky sessions or different routing.
- Whether instances share the same keyspace, version, and schema configuration.
- Whether a rolling deployment causes differing response formats.

Differences across instances are a useful signal, **not sole proof of caching**.

## 19. Caching in HTTP, CDNs, and Browsers

Even when a Spring Service returns the right Order, HTTP responses may be cached per headers:

~~~http
Cache-Control: private, max-age=30
ETag: "order-o-1001-v3"
~~~

This example illustrates syntax only, not a mandatory configuration. For personal or sensitive order data, caching policies must account for authorization, security, and compliance. In many applications, sensitive responses should forbid caching or use tightly controlled private caching.

Mechanisms to know:

- **Browser cache:** responses may be reused before sending a new request.
- **CDN/reverse proxy:** caches responses if configuration allows; separate public and private content.
- **ETag/If-None-Match:** HTTP conditional validation; the server may return `304 Not Modified` when the representation hasn't changed per contract.
- **SPA client query cache:** frontend libraries may hold data and skip refetching even after the server updates.
- **Optimistic UI:** UI updates itself before the write commits; on failure it may fail to roll back cleanly.

### 19.1. How to diagnose

Check developer tools Network tab: was a new request sent, what status code returned, what response headers, does the actual response body hold the new value, and was it served from memory/disk cache or network. Distinguish a valid `304` revalidation from a frontend intentionally retaining stale state.

A SQL++ `REQUEST_PLUS` **cannot force browsers to bypass HTTP caches**. Adjust `Cache-Control`, ETag/revalidation, or frontend refetch policies.

### 19.2. Do not expose personal data in caches carelessly

Cache keys containing tenant/user/permissions may be necessary, yet never write full sensitive data into URLs, logs, or public cache keys. CDN configurations must never serve user A's data to user B. Cache invalidation must never bypass access controls.

## 20. Race Condition Causing Stale Data to Reappear After Eviction

Even when code evicts on write, **stale refill** can still occur:

~~~mermaid
sequenceDiagram
    participant R1 as Read request A
    participant R2 as Write request B
    participant DB as Couchbase
    participant C as Cache
    R1->>C: Cache miss
    R1->>DB: Read Order = CREATED
    DB-->>R1: CREATED
    R2->>DB: Save Order = PAID
    DB-->>R2: ACK
    R2->>C: Evict key
    R1->>C: Put CREATED (completes late)
    Note over C: Cache turns stale again despite eviction
~~~

This is not index lag. It can happen even when A's data source is completely consistent KV at read time.

### 20.1. Risk-reduction strategies

- **Versioned cache keys:** keys include an application-managed version/epoch; new readers do not use old-version entries.
- **Compare CAS/version on cache write:** if supported by provider/design, forbid older versions from overwriting newer entries.
- **Post-commit invalidation + event ordering:** process events in order or drop out-of-date events.
- **Short TTL + fallback:** bound the staleness window if business permits.
- **Do not cache sensitive decision data:** read from the authoritative source when high correctness is required.

Simply adding `@CacheEvict` does not give **linearizable cache coherence** under arbitrary concurrency. Define your cache's consistency model per requirements.

## 21. Choosing Policies from Freshness SLOs

A requirement saying "data must always be realtime" is insufficient for design choices. Define concrete contracts:

| Use case | Freshness requirement | Suggested read path and caching |
| --- | --- | --- |
| Confirm newly created Order | See ACKed Order | Return saved representation/KV; avoid stale cache |
| Order details during payment | Must not show wrong status affecting decisions | KV and strict cache control or no cache |
| Order history after POST | List must include Order if filters/page match | SQL++ `REQUEST_PLUS` or mutation-based + cache invalidate |
| Normal history list | Tolerates lag per SLO | `NOT_BOUNDED` + suitable cache TTL if beneficial |
| Revenue dashboard | Updates on allowed cadence | Aggregate/read model and timestamped cache |
| Unique email on signup | Must prevent duplicates | Conditional write/transaction, do not rely on queries/caches |
| Active session check | Must reject expired/revoked sessions | KV key + expiry/revocation; avoid stale cache |
| Product search | Freshness per Search SLO | Separate Search index/cache policy |

**Freshness can be lost across multiple layers:** Allowing GSI to lag by some window plus caching for another window can make end-to-end visibility lag longer than either piece alone. Do not add TTLs into a naive mathematical guarantee if refresh, invalidation, and concurrency mechanics are undefined.

### 21.1. Avoid long caching combined with REQUEST_PLUS

If a cache retains a list for 10 minutes while misses query with `REQUEST_PLUS` waiting on the index, users can still see a stale list for 10 minutes after writes. Tuning only the miss path's consistency does not satisfy a read-your-writes contract.

### 21.2. When to skip caching?

No caching can be the right choice when data is small, read volume is low, freshness requirements are strict, or invalidation is overly complex. Before adding a cache, measure query cost, hit rate, memory/network, mutation frequency, and staleness cost.

## 22. Monitoring: Separating Database and Cache Metrics

| Metric group | Examples | Helps diagnose |
| --- | --- | --- |
| KV | Write ACK latency, get latency, CAS conflicts | Source data / write contention |
| Query | SQL++ p50/p95/p99, timeouts, query count | Did query run / is it slow? |
| Index | Mutation backlog/lag, index state, scan load | How well GSI keeps up with source |
| Application cache | Hit/miss/eviction/expiry, entry age, load time | Are responses served from stale cache? |
| Distributed cache | Redis latency/errors, invalidation failures | Is shared cache failing to sync? |
| HTTP | Cache HIT/MISS, `Age`, `ETag`, `304`, CDN status | Did requests reach the backend? |
| Frontend | Query invalidation/refetch, client state age | Did UI receive fresh body yet fail to render? |
| Business | Time from order paid until UI shows paid | True end-to-end freshness |

In tracing, attach correlation IDs and spans showing **cache hit/miss**, repository/SDK calls, and Couchbase query duration. Do not log passwords, bearer tokens, payment details, or full PII.

### 22.1. A sample trace

~~~text
requestId = req-123
endpoint = GET /orders/order::o-1001
cache.name = order-by-id
cache.hit = true
db.kv.get.called = false
response.status = CREATED
~~~

If this trace appears after an ACKed `PAID` write, the issue lies in the **cache path**, so there is no reason to start by tuning the Index Service.

Conversely:

~~~text
cache.hit = false
db.query.called = true
scanConsistency = NOT_BOUNDED
indexLag = observed/high
resultContainsOrder = false
~~~

then index freshness is a hypothesis to verify using `REQUEST_PLUS` and the query plan.

## 23. Test 1: Reproducing a Stale Cache Deterministically

Unlike index lag, **a stale cache can be reproduced intentionally** by skipping entry invalidation when updating the source.

A behavioral test case:

~~~text
1. Seed Order(status=CREATED) via Repository/SDK.
2. Call OrderDetailReadService.detail(id) to populate cache.
3. Mutate Couchbase source directly to status=PAID,
   intentionally going through a code path that does not evict cache.
4. Read KV source by id -> expect PAID.
5. Call OrderDetailReadService.detail(id) -> may still be CREATED
   if the provider stores a separate snapshot/serialized value.
6. Evict the exact cache key.
7. Call OrderDetailReadService.detail(id) -> expect PAID.
~~~

In practice, watch out for provider details:

- Redis caches typically store serialized representations, making stale snapshots easy to reproduce.
- A local cache may hold **the same Java object reference**; if the test mutates that object in-place, the cache "changes" along with it and the test loses meaning. Update the source via a separate SDK call or create distinct objects.
- Spring Cache works via proxies: an internal `this.detail(id)` call within the same bean may **bypass caching advice** under the default proxy model. Tests should invoke the method on the Spring-managed bean from outside.

### 23.1. A minimal verification snippet

~~~java
// Test fixture pseudocode; assumes beans are injected.
OrderDocument original = cachedRead.detail(id);
assertEquals("CREATED", original.getStatus());

// Update Couchbase via a code path that intentionally skips cache eviction.
sdkOrders.mutateIn(id, List.of(
        MutateInSpec.replace("status", "PAID")));

assertEquals("PAID",
        sdkOrders.get(id).contentAsObject().getString("status"));

// If the cache provider keeps an independent snapshot:
assertEquals("CREATED", cachedRead.detail(id).getStatus());

cacheManager.getCache("order-by-id").evict(id);
assertEquals("PAID", cachedRead.detail(id).getStatus());
~~~

This snippet illustrates SDK sub-document operations; import `List`, `MutateInSpec`, prepare the SDK collection, cache provider, test data, fixture cleanup, and handle `@Version`/CAS. Do not copy directly to production. Reference-based caches behave differently from serialized caches, so verify your provider before writing assertions.

## 24. Test 2: Verifying Index Freshness Without Forcing the Index to Lag

For SQL++ indexes, tests must check **what is promised**, not force the index to be stale.

~~~java
import static com.couchbase.client.java.query.QueryOptions.queryOptions;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.UUID;
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.Collection;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryResult;
import com.couchbase.client.java.query.QueryScanConsistency;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class IndexFreshnessIT {
    @Autowired
    private Cluster cluster;

    @Test
    void requestPlusSeesAcknowledgedInsert() {
        Collection orders = cluster.bucket("shop")
                .scope("sales")
                .collection("orders");

        String id = "order::it-" + UUID.randomUUID();
        String customerId = "c-it-" + UUID.randomUUID();
        boolean acknowledged = false;

        try {
            orders.insert(id, JsonObject.create()
                    .put("customerId", customerId)
                    .put("status", "PAID"));
            acknowledged = true;

            String sql = """
                SELECT META(o).id AS documentId
                FROM `shop`.`sales`.`orders` AS o
                WHERE o.customerId = $customerId
                  AND o.status = "PAID"
                """;

            QueryResult result = cluster.query(
                    sql,
                    queryOptions()
                            .parameters(JsonObject.create()
                                    .put("customerId", customerId))
                            .scanConsistency(
                                    QueryScanConsistency.REQUEST_PLUS));

            assertTrue(result.rowsAsObject().stream()
                    .anyMatch(row ->
                            id.equals(row.getString("documentId"))));
        } finally {
            if (acknowledged) {
                orders.remove(id);
            }
        }
    }
}
~~~

Conditions:

1. Bucket/scope/collection and appropriate index must exist and be online.
2. The query must not filter mistakenly or hit competing mutations.
3. Raw SDK JSON tests do not automatically add Spring Data type discriminators; Repository tests need matching fixture mapping.
4. If the insert was processed by the server yet the client missed the ACK, `acknowledged` may stay false; real suites need independent cleanup for ambiguous mutations.
5. Never run tests against production.

**Flawed test:**

~~~text
Insert Order
Query NOT_BOUNDED immediately
assert Order DOES NOT appear  // Flaky!
~~~

The index may update fast enough. `NOT_BOUNDED` permits unrefreshed results; it does not force them to be stale.

## 25. Test 3: Multiple Cache Layers and Multiple Instances

An integration scenario should test:

| Scenario | Test step | Expected evidence |
| --- | --- | --- |
| Local cache per JVM | Populate cache on A/B, write via A | B may still retain stale entry without broadcast |
| Redis shared cache | Populate shared key, write and evict | Both instances miss/reload when sharing the same key |
| Cache key missing tenant | Two tenants sharing same `customerId` | Test must detect risk of returning wrong tenant's data |
| Stale list cache | Cache history, update status | Affected list caches must be invalidated/refreshed |
| Stale refill race | Coordinate slow read interleaved with write/evict | Prevent cache resurrection with old version if SLO forbids |
| HTTP cache | Write source then call endpoint via proxy | Check `Cache-Control`, `Age`, revalidation |
| Frontend state | Fresh API body yet stale UI | Query invalidation/refetch and correct render |

Cache tests should run against a **real provider** in the integration environment when asserting serialization/TTL/invalidation semantics. Mocking caches can check that a method calls evict, yet does not replace testing races and multi-instance behavior.

## 26. When Both Cache and Index Are Stale: Order of Fixes

Suppose the following sequence happens:

~~~text
1. Save Order(PAID) succeeds.
2. SQL++ NOT_BOUNDED history has not caught up with status yet.
3. Application cache records the list missing the Order.
4. Index catches up.
5. User keeps receiving the list missing the Order from cache.
~~~

Two things must be fixed:

- **Miss/load path:** If the contract requires post-write queries to see changes, use appropriate `REQUEST_PLUS`/`MutationState` or read KV/saved response; do not cache results that do not meet the SLO.
- **Hit/invalidation path:** Evict/update affected cache keys after mutation/commit; design TTLs and handle races. If the cache still hits, no new query runs for `REQUEST_PLUS` to help.

Fixing only one can let the bug recur. Notably, **clearing the entire cache** may offer temporary relief yet spike load on Query Service/Index Service when every request misses at once.

## 27. Notes on Transactions, CAS, Durability, and Access Control

### 27.1. CAS does not auto-update caches

`@Version` in Spring Data Couchbase uses CAS metadata to detect concurrent updates. If a request suffers an optimistic-locking conflict, report the error or retry with controlled business logic; do not evict/update the cache as if the mutation succeeded.

### 27.2. Transactions and invalidation timing

If creating an Order and deducting Inventory inside a transaction, do not publish a cache event claiming "updated" **before the transaction commits successfully**. Check transaction manager/SDK version semantics and use post-commit hooks, outbox, or reliable events. Evicting simply upon Java method return does not guarantee proper ordering across all transaction boundaries.

### 27.3. Durability differs from cache freshness

A mutation with higher durability does not automatically delete entries in Redis/Caffeine/CDN. Conversely, cache eviction does not make a mutation more durable. They are two separate contracts.

### 27.4. Security is a priority boundary

Never use caches or lagging SQL++ indexes as the sole authority deciding whether a token/session is still valid or whether payment has been processed. Use authoritative sources by key/expiry/revocation and enforce authorization at the right time. A stale cache serving another tenant's data is a **security incident**, not just a UX bug.

## 28. Strategy for Choosing Cache and Index Policies in Production

| Data type | Recommended approach | Trade-off |
| --- | --- | --- |
| Just-written Order details | Saved entity or KV; consider skipping cache | Minimal index reliance; extra KV read if not returning saved |
| Order list with high freshness need | Appropriate SQL++ consistency; limited caching and tight invalidation | Latency/index wait may rise |
| Exploratory list tolerating lag | `NOT_BOUNDED`, cache TTL/refresh per SLO | Data delay must be disclosed/measured |
| Dashboard | Read model/aggregates and timestamped cache | Does not reflect individual mutations immediately |
| Rarely changing customer profile | Cache-aside + post-update eviction, tenant isolation | Hit rate gains; requires race handling |
| Sessions/tokens | Authoritative source + expiry/revocation | Zero tolerance for stale positives |
| Payments/unique constraints | CAS, conditional writes, transactions/idempotency | Never treat caches/queries as write constraints |

**There is no universal cache TTL across all industries and use cases.** Derive TTL from change frequency, freshness SLO, stale-data consequences, hit rate, query cost, and invalidation capability.

## 29. Scenario Exercises

### Exercise A — REQUEST_PLUS yet UI stays stale

The Repository query has `@ScanConsistency(REQUEST_PLUS)`. The wrapping Service has `@Cacheable` and hits the cache.

**Question:** Why is stale data still visible?

**Answer:** The service returns the cached value without calling the Repository. You need proper key invalidation/refresh or a suitable bypass design; `REQUEST_PLUS` only takes effect when SQL++ actually runs.

### Exercise B — Is cache eviction enough?

A service evicts the Order detail cache entry on status change, yet history by customerId/status remains stale.

**Answer:** Not yet. You must invalidate caches for affected lists, covering both old and new status sets, plus pagination/tenant dimensions if present.

### Exercise C — Fresh KV yet stale SQL++

The application does not use Spring Cache. KV get already sees the Order as PAID; `NOT_BOUNDED` SQL++ filtering `status=PAID` returns no row.

**Answer:** Check indexes, generated SQL++, query plan, and consistency. Use `REQUEST_PLUS` to wait for the index up to the request bound if business needs it.

### Exercise D — Two instances return different values

Instance A returns PAID, instance B returns CREATED on the same cluster.

**Answer:** Suspect unsynchronized local caches; also verify deployment version, keyspace, read paths, and upstream proxies/caches.

### Exercise E — Does cache TTL equal Couchbase TTL?

A developer sets a session document's TTL to 30 minutes and assumes the local session cache also auto-expires after 30 minutes.

**Answer:** No. Document TTL and application cache TTL are independent; synchronize appropriate auth/revocation policies.

### Exercise F — Prepared query plan cache

A developer says Couchbase Query Service has a prepared statement cache so SQL++ returns stale rows.

**Answer:** Plan caches are not result caches. Check index freshness and actual result caches present in the application.

### Exercise G — Stale refill

Request A starts reading CREATED; request B writes PAID and evicts; request A finishes late and puts CREATED back in cache.

**Answer:** This is a cache refill race. Use versioning/epoch strategies, compare-and-set caches, or skip caching sensitive data depending on SLOs.

### Exercise H — Cache key missing tenant

Two tenants share the same `customerId`, and the history cache uses only `customerId` as the key.

**Answer:** Risk of tenant A's data leaking to B. Enforce authorization and separate keys by tenant/permission context, rather than only adjusting SQL++ consistency.

### Exercise I — NOT_BOUNDED test

A test demands `NOT_BOUNDED` SQL++ always return a stale row after an insert.

**Answer:** Wrong. The index can update in time. Stale caches can be reproduced deterministically by retaining old entries, whereas index lag must be verified via `REQUEST_PLUS` guarantees and observation under load.

## 30. Stale Data Troubleshooting Checklist

- [ ] Was the write truly ACKed, or was the result a timeout/ambiguous?
- [ ] Verified exact document ID, bucket, scope, and collection?
- [ ] Does the active KV path reflect the new value?
- [ ] Did SQL++ actually execute, or did the service return a cache hit?
- [ ] Does the SQL++ query have correct `WHERE`, `ORDER BY`, `LIMIT`, and tenant/type filters?
- [ ] Is the index online and verified with `EXPLAIN`/scan consistency?
- [ ] Are `REQUEST_PLUS`/`MutationState` used properly when fresh queries are mandatory?
- [ ] Which cache providers are active — local Caffeine, Redis, HTTP, CDN, frontend?
- [ ] Do cache keys include tenant, ID, permissions, filters/page/cursor?
- [ ] Do mutations invalidate all related detail, list, and dashboard caches?
- [ ] Does eviction happen after write/commit succeeds rather than before?
- [ ] Is there potential for stale refill races or lost invalidation events?
- [ ] Are cache TTL, document TTL, and HTTP cache policies kept separate?
- [ ] Avoided confusing prepared plan caches with result caches?
- [ ] Measured cache hit/miss, entry age, query counts, KV latency, and GSI lag?
- [ ] Avoided returning empty lists when Couchbase queries time out?
- [ ] Avoided relying on caches/index lag for uniqueness, payments, or session validity?
- [ ] Are stale cache tests deterministic and index tests free of forced-stale `NOT_BOUNDED` assertions?
- [ ] Is there a safe bypass runbook without exposing public debug endpoints?
- [ ] Are correlation IDs/tracing present without exposing secrets or PII?

## 31. Conclusion

**Stale results from a secondary index and stale data in caches can look identical in the UI while having completely different root causes.** Index lag happens when a SQL++ query actually scans a GSI that has not caught up with a mutation; stale caching happens when a layer ahead of the database returns a stored value without necessarily calling Couchbase.

In the **Spring Data Couchbase** access layer, diagnose from **KV source → direct SQL++ → Spring Cache/Redis → HTTP/CDN/browser**. Choose `REQUEST_PLUS` or `MutationState` when a fresh index is needed, and handle caches with **accurate keys, invalidation, TTLs, versioning, and race control**. Never assume CAS, transactions, document expiry, or durability automatically refresh caches. By keeping each layer distinct, you can guarantee required freshness, keep latency reasonable, and operate the system verifiably.
