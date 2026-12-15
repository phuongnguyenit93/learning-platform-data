# Reducing Cache Payloads: Minimizing Cached Data Across the Entire Lifecycle

## 1. Why Must Cache Payloads Be Minimized?

In the **Storage Minimization** chapter, **reducing cache payloads** is the practice of **avoiding storing, minimizing components, and shortening the lifetime of data held in caches** when that data is unnecessary for performance or user experience. Here, "payload" means the **data value stored in a cache**—whether full HTTP responses, JSON objects, query results, files, tokens, images, text strings, or processed content fragments.

Caches are commonly viewed as an optimization: reducing database queries, accelerating APIs, and serving content closer to users. Yet a cache can **duplicate sensitive data** into application memory, Redis, gateway caches, CDNs, browsers, service workers, local disks, snapshots, or backups. Without governance, data tightly restricted in the database reappears in places with **different read permissions, recipient scopes, or retention limits**.

For example, an API displays an order's status to a support agent. If the cache stores the entire `OrderEntity`—including recipient name, phone number, address, purchase history, and free-text notes—when the UI only needs the **order ID and current status**, the cache creates a copy holding far more data than the access purpose justifies. Worse still, if the cache key uses only the order ID, another user or tenant could receive a payload cached for a higher-privileged actor.

Within module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, cache payload reduction connects directly to **inventorying where data resides, sensitivity classification, processing purpose, access control, field/record limits, masking, retention, deletion, and protecting logs, copies, and test data**.

> **Core principle:** Data never placed in a cache cannot leak **from that cache**. When caching is genuinely required, store only **the right data, in the right scope, for authorized readers, for the required duration, and in governable locations**.

### Learning Objectives

After this lesson, learners can:

1. Identify cache payloads and locations creating copies outside the primary database.
2. Distinguish cache data minimization from masking, encryption, TTL, eviction, and deletion.
3. Design caches using **purpose-to-field mapping**, label classification, and threat models.
4. Choose among **no cache**, **metadata cache**, **minimal projection cache**, and **controlled detailed data cache**.
5. Protect cache keys, prevent cross-user/cross-tenant leakage, and handle revoked permissions or modified records.
6. Apply HTTP `Cache-Control`, application/Redis caches, invalidation, and retention with justification.
7. Verify via automated tests, data maps, and operational evidence rather than relying solely on TTL settings.

## 2. How Do Caches Differ From Primary Data Sources, Logs, and Backups?

A **cache** typically stores data to speed up or lower the cost of retrieval, and architecturally **can usually be rebuilt from a more authoritative source**. However, not every caching system holds only simple ephemeral data. Some systems use Redis for sessions, tokens, queues, or critical state; if Redis is the sole source of business information, you cannot apply "clearing cache hurts nothing" without architectural analysis.

| Storage Type | Typical Role | Minimization Checks |
|---|---|---|
| **Source database** | Stores governed business data and state. | Which fields need storage, what purpose, and what retention? |
| **Application in-memory cache** | Holds computed or queried results in process. | Does payload hold personal data, how long does it live, is it permission-isolated? |
| **Distributed cache (Redis, etc.)** | Shares cached results across instances. | Who reads Redis; are there persistence/replicas/backups and sensitive keys? |
| **HTTP cache / reverse proxy / CDN** | Stores responses to distribute or offload traffic. | Which responses could shared caches serve to others? |
| **Browser cache / service worker** | Retains resources or content client-side. | How are shared devices, logout, offline access, and stale data handled? |
| **Logs/tracing** | Diagnoses or audits operations. | Are cache hit/miss payloads, cache keys, or response bodies logged? |
| **Backups/snapshots** | Restores state per recovery plan. | Do they accidentally capture cache payloads longer than primary caches? |
| **Exports/test datasets** | Shares or tests features. | Are copies created from caches carrying excess fields? |

**Caching does not imply harmless data.** A cache entry living only 30 seconds can still cause a serious incident if served to an unauthorized reader. Conversely, caching province-level monthly order counts may carry much lower impact, yet still warrants checking small-group inference risks.

## 3. Paths That Expose Cache Payloads

To minimize payloads in the right places, first trace where data appears:

1. **User or service calls API:** application loads entity from the database.
2. **Service layer creates cache entry:** caches the whole entity or a projection?
3. **Gateway/CDN caches response:** accidentally stores a user-specific response?
4. **Browser/service worker holds response:** readable again on a shared device?
5. **Redis is snapshotted, replicated, or exported:** do copies retain data past TTL?
6. **Logs record cache keys, values, and errors:** does debugging re-persist sensitive info?
7. **Other apps share a namespace:** can keys be guessed or read cross-tenant?
8. **Source data is updated or deleted:** is stale cache data still served?

~~~mermaid
flowchart TD
    U["User / service"] --> G["Gateway / CDN"]
    G --> A["API and authorization check"]
    A --> C[("Application cache")]
    C --> R[("Redis / distributed cache")]
    A --> D[("Source database")]
    D --> A
    A --> H["HTTP response"]
    H --> B[("Browser / service worker")]
    R -. "Replica / persistence" .-> S[("Snapshot / backup")]
    A -. "Telemetry" .-> L[("Log / trace")]
    R -. "Operations" .-> O["Admin / monitoring tools"]
    D --> E["Update / retention / deletion"]
    E --> I["Invalidation + copy reconciliation"]
    I --> C
    I --> R
    I --> G
    I --> B
~~~

This diagram illustrates a sample architecture; not every system uses every layer. A **real data map** must specify actual cache layers, payload types, owners, readers, refresh mechanics, retention limits, deletion paths, and technical limits. Browsers or external CDNs may **not support active purging of every distributed copy**.

## 4. Evaluating Whether to Cache at All

Do not start by asking "what should the TTL be?" Start by asking **"is caching this value truly necessary?"**.

### Decision Process

1. **Performance purpose:** which expensive query, high load, latency, or resilience issue does caching solve?
2. **Required field set:** which attributes do the recipient and feature actually need?
3. **Exposure impact:** does data contain personal identifiers, secrets, sensitive records, or linkability?
4. **Change frequency:** will results go stale easily, especially permissions and order states?
5. **Storage location and operators:** is the cache per-user session or multi-tenant shared?
6. **Cost of not caching:** can you re-query, precompute aggregates, or improve indexes/queries instead?
7. **Lifecycle bounds:** can entries be purged or invalidated when purposes end or access is revoked?

| Strategy | When Appropriate | Core Conditions |
|---|---|---|
| **Do not cache payload** | Secrets, ultra-sensitive data, rarely accessed data, or rapidly changing permissions. | Accept query cost; optimize via methods that avoid duplicating sensitive data. |
| **Cache non-sensitive metadata only** | General statuses, error codes, availability flags, public configs. | Metadata still requires linkability and permission review. |
| **Cache minimal projection** | UI frequently needs a few fields; source queries are costly. | Purpose-aligned fields/rows; scoped keys; context-appropriate TTL/invalidation. |
| **Cache aggregate results** | Dashboards need totals or ratios. | Do not store granular source tables; check small groups, filters, and metric freshness. |
| **Cache protected detailed data** | Proven performance need with no lighter alternative. | Classification, permissions, encryption where appropriate, isolated keys, short TTL, incident tests. |

**Not caching** is a valid engineering choice. A properly indexed database, SQL projection, or precomputed identifier-free summary can satisfy needs without copying full profiles into a shared cache.

## 5. Reducing Cache Payloads With Field Projection

**Field projection** retrieves and caches only attributes genuinely used for a specific case.

### Bad Example: Caching the Whole OrderEntity

Suppose `OrderEntity` has:

~~~text
order_ref
buyer_name
buyer_email
recipient_name
recipient_phone
delivery_address
item_details
purchase_history
free_text_note
delivery_status
last_updated_at
~~~

The order overview UI only needs **order_ref, delivery_status, and last_updated_at**. Caching the whole `OrderEntity` means a cache bug or overbroad permission leak exposes many fields unrelated to the UI.

### Better Example: Minimal DTO

~~~json
{
  "order_ref": "ORD-DEMO-0042",
  "delivery_status": "IN_TRANSIT",
  "last_updated_at": "2026-11-30T06:00:00Z"
}
~~~

**Distinguish two layers:** caching a minimal DTO **does not remove excess data from the source database**, yet prevents duplicating extra fields into the cache. To minimize at the cache, build the DTO from a query selecting only needed fields instead of loading the full entity and accidentally serializing everything.

### Illustrative SQL Projection

~~~sql
-- Hypothetical table/column names. Real execution must still enforce
-- per-order and tenant authorization in a trusted layer.
SELECT
    order_ref,
    delivery_status,
    last_updated_at
FROM orders
WHERE tenant_ref = :authorized_tenant_ref
  AND order_ref = :authorized_order_ref;
~~~

The result returns only three columns; tenant and order predicates must be verified from trusted identity/permissions—**never trust client-supplied `tenant_ref`**. If caching per varying access levels, assess cache keys and re-authorization on every use.

### Dropping Fields Is Not Enough If Too Many Rows Are Cached

A cache holding only **status** for millions of orders that lets callers guess `order_ref` can still expose business activity. Constrain **row scope**, enumeration risk, and query permissions too.

## 6. Cache-Aside, Read-Through, and Write-Through: Where Excess Data Originates

Different caching patterns dictate when copies are created:

| Pattern | Basic Flow | Excess-Data Risk |
|---|---|---|
| **Cache-aside** | App checks cache; on miss, reads DB and populates cache. | Tempting to cache entire entities for convenience in the service layer. |
| **Read-through** | Cache layer loads data itself on miss. | Loaders may fetch too many fields or lack full authorization context. |
| **Write-through** | Writes pass through cache and source by design. | Easily duplicates full records, increasing deletion/control points. |
| **Write-behind / write-back** | Writes cache first; source updates asynchronously. | Not merely an optimization cache; can hold unpersisted state needing dedicated consistency and protection. |

Never choose a cache deletion policy solely by pattern name. If a layer is the **only copy of unflushed data**, deleting or trimming payloads risks business data loss. Before minimizing, confirm whether **the cache is rebuildable** or doubles as primary storage.

### Safe Action Sequence

1. Identify which layer creates entries and where data is loaded.
2. Assign a purpose to each cache namespace.
3. Build dedicated projections; avoid caching multi-purpose entities.
4. Enforce authorization and scope before loading or serving entries.
5. Define invalidation when source data, labels, or permissions change.
6. Bound TTLs, monitor, and reconcile copies.

## 7. Cache Keys Can Be Sensitive Data Too

Developers often focus only on **cache values**, yet **cache keys** can contain emails, phone numbers, tokens, query-string URLs, addresses, or easily linkable references.

### Unsuitable Key Examples

~~~text
customer:nguoimau@example.invalid:profile
phone:0000000000:delivery-status
auth-token:EXAMPLE-TOKEN-VALUE:result
GET:/orders?phone=0000000000&address=...
~~~

Even when values are masked, anyone inspecting key lists, metrics, dumps, or cache logs can see sensitive info. **Never put access tokens or passwords in keys**, even just to "distinguish users."

### Better Design Approaches

- Use **opaque internal references** scoped to the use case, avoiding direct identifiers when unneeded.
- **Namespace** keys by asset group/purpose and schema version.
- In multi-tenant systems, include **tenant scope** in cache identity if data is not shared.
- For permission-dependent results, never share entries across actors with differing access scopes.
- Never log raw keys into logs/metrics if keys link to individuals; record cache type, error codes, and aggregate metrics.
- Avoid keys built from unvalidated user strings, which invite collisions or unbounded cache entry creation.

**Hashing keys does not automatically anonymize data.** Emails/phones have predictable domains, letting plain hashes be brute-forced. When an irreversible identifier representation is needed for an authorized use case, evaluate **keyed HMAC with managed keys**, considering linkability, key rotation, consistency, and obligations. Often the best approach is **not using identifying data in keys at all**.

## 8. Preventing Cross-User and Cross-Tenant Exposure

A severe cache bug occurs when a **cache entry created for a higher-privileged actor is returned to an unauthorized actor**.

### Scenario

An endpoint returns order details:

~~~text
GET /orders/ORD-EXAMPLE-42
~~~

Account A is authorized to view tenant A's order; the backend caches the response keyed solely by **order_ref**. Account B in tenant B requests the same URL and gets a cache hit. If the app **skips authorization on cache hit**, B sees A's data.

### Prevention Principles

1. **Authenticate and authorize on every request** at the proper boundary; never treat a cache hit as authorization.
2. **Reflect reuse scope in keys** (tenant, purpose, data type, version) for non-public entries.
3. **Never cache personalized outputs in shared caches** unless user and permission isolation is proven.
4. **Never let users pick arbitrary keys or tenants** unauthenticated.
5. **On permission revocation**, ensure stale entries cannot bypass checks; invalidation supplements authorization rather than replacing it.
6. **Test with two differently privileged users/tenants**, including colliding fake `order_ref`s and role/permission changes between calls.

### Permission Snapshots Can Go Stale

Never cache `isAuthorized=true` longer than permissions may change and treat it as permanent truth. Policies may require re-checking live authorization sources, controlled permission versions, or ultra-short windows; design depends on the system, but revocation must be tested.

## 9. HTTP Caching: Distinguishing `no-store`, `private`, and `no-cache`

Caches are not just Redis. **Browsers, proxies, and CDNs** can store responses under HTTP caching semantics. For APIs returning personal sensitive data, explicitly control whether and by which layer responses may be cached.

| HTTP Directive | General Meaning | Sensitive-Data Note |
|---|---|---|
| **Cache-Control: no-store** | Instructs compliant caches not to store the response/request per HTTP rules. | Appropriate to request not storing sensitive responses; does not erase previously stored copies or stop screenshots. |
| **Cache-Control: private** | Allows only private caches, forbidding shared caches from storing responses. | **Does not mean do not store**; browser caches may still retain data. |
| **Cache-Control: no-cache** | May be stored, but requires revalidation before reuse. | **Does not mean do not store** the payload. |
| **Cache-Control: max-age=N** | Sets freshness lifetime of N seconds in context. | Use only when response suits the scope and recipients. |
| **Vary: ...** | Separates cached variants by named headers. | Does not replace authorization; never rely solely on `Vary` to isolate private data. |

### Example Sensitive Response That Should Not Be Cached

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"order_ref":"ORD-DEMO-0042","recipient_phone":"0000000000"}
~~~

### Example Public Cacheable Response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=300

{"product_category":"office","display_name":"San pham mau"}
~~~

**These are directional examples**, not blanket defaults. Inspect real responses for personalization, cookies, auth headers, approved labels, and CDN/proxy hops. Caching responses to requests carrying `Authorization` follows specific HTTP rules; never assume one header or global rule secures every endpoint.

### Common Confusions

- **`no-cache` is not `no-store`**: revalidation can still reuse stored data.
- **`private` is not do-not-store**: user browsers can still persist responses.
- **`max-age=0` is not a delete command**: it merely marks responses stale under cache rules.
- **Clearing Redis does not clear browser caches**: separate cache layers have independent lifecycles.
- **Logout does not auto-clear all caches**: especially service workers, offline files, and app-managed storage.

When tightening policy from cacheable to `no-store`, evaluate **already distributed stale entries**. New headers govern subsequent compliant caches/responses, without recalling past copies.

## 10. Browsers and Service Workers: Data Persisting on Devices

A web app may use the HTTP cache, service worker Cache API, IndexedDB, local storage, or custom offline storage. They **do not behave identically**: network `Cache-Control` headers do not automatically govern manual writes to IndexedDB or app storage.

### Inventory Questions to Ask

- Does the app store personalized JSON in the Cache API or IndexedDB?
- Are pages holding contact details cached and shown offline?
- When switching accounts on a shared device, does the prior account's data stay in local cache?
- Does logout clear app-managed temporary data, and what technical limits exist?
- When a user deletes a profile or loses access, does the app still display stale offline copies?
- Do frontend caches hold secrets or tokens the app does not need to keep?

### Safer Design

**Keep sensitive personal data out of offline caches** unless genuinely required by the feature. For justified offline use cases, store minimal projections, isolate per account, bound duration, apply platform protections, and wipe locally on logout/account switch where feasible.

Still, app-level wiping **does not strictly guarantee** removing copies from device snapshots or user-copied files. State control boundaries honestly and never make erasure promises beyond technical capability.

## 11. TTL, Eviction, and Invalidation: Three Distinct Mechanisms

In caching, these concepts **do not substitute for each other**:

| Mechanism | Primary Purpose | What Does It Not Guarantee? |
|---|---|---|
| **TTL (time to live)** | Sets logical validity/lifetime of an entry. | Does not guarantee immediate disappearance from all copies, snapshots, or backups. |
| **Eviction** | Drops entries based on capacity limits/memory policies. | Not a reliable retention schedule; sensitive entries may linger or vanish unpredictably. |
| **Invalidation** | Marks/removes entries when source data, permissions, or logic change. | Does not automatically clear cache layers outside the invalidation scope. |
| **Purge** | Actively clears by key, namespace, or workflow. | Does not prove physical erasure from ungoverned replicas/backups. |
| **Retention/deletion** | Policy governing data when purposes/obligations end. | Not satisfied merely by configuring a single cache TTL. |

### Why Invalidation Matters

An agent updates a recipient's phone number. If stale cache values keep serving, the system may process wrong data or misroute messages. If profile access is revoked, stale caches must not let the revoked user keep reading.

### How to Choose TTL

Choose TTL based on **purpose and acceptable staleness**, sensitivity, change rate, invalidation capability, and re-read cost. No single TTL is universally "safe." A 30-second cache can leak immediately if mis-authorized; a 10-minute cache of public stats may be entirely appropriate.

### Cache Expiration Does Not Equal Secure Deletion

In systems like Redis, TTL-expired entries may be reclaimed actively or lazily with runtime-dependent memory layouts. Persistence files, replicas, snapshots, or backups may have captured content prior to expiry. **TTL is not proof data was erased from the entire infrastructure.**

For policy-driven deletion requests, coordinate cache owners, backups, storage platforms, and recovery workflows. Never promise "wiped from every disk" merely for issuing a key delete.

## 12. Redis and Distributed Caches: Minimize Payloads Before Configuring Persistence

### 12.1. Controls to Review

1. **Namespace by purpose:** never mix order-status caches, public configs, sessions, and temp data.
2. **Value projection:** avoid serializing whole entities or responses unnecessarily.
3. **Keys free of secrets/raw identifiers:** use controlled internal references.
4. **Access control and secure transport:** restrict clients, admin commands, networks, and read rights per need.
5. **TTL/invalidation:** per-namespace schedules; handle data and permission changes.
6. **Persistence/replication:** check whether Redis enables RDB/AOF, replicas, or backups.
7. **Operational visibility:** how much key/value content can dashboards, dumps, slowlogs, tracing, and admin tools see?
8. **Test environments:** never copy production Redis snapshots to unprotected dev/staging.

### 12.2. Why Adding RAM Does Not Solve Minimization

Larger caches holding more objects can boost hit rates while expanding **data stored outside the source database**. Balance performance against exposure impact upon unauthorized cache reads. If hit rate relies on keeping excess personal data, revisit caching logic, projections, and tiering before scaling memory.

### 12.3. Misconceptions to Avoid

- Encryption in transit does not remove excess data in caches.
- Encryption at rest does not grant decryption holders permission to use data for any purpose.
- `maxmemory` + LRU is not an end-of-purpose deletion policy.
- Deleting keys in the primary instance does not prove backups and exports were handled.
- Calling Redis a "cache" does not mean everything in it can be wiped without breaking in-flight transactions.

## 13. Spring Boot Example: Caching Only Required Aggregated Data

Suppose a Spring Boot system displays **monthly on-time deliveries by province**. Caching individual customer lists is unnecessary if the UI uses only counts.

### 13.1. Purpose-Aligned DTO

~~~java
public record DeliveryKpi(
    String provinceCode,
    String month,
    long totalDeliveries,
    long onTimeDeliveries
) {}
~~~

### 13.2. Service Caching Only Aggregated Results

~~~java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class DeliveryKpiService {

    private final DeliveryReportRepository repository;

    public DeliveryKpiService(DeliveryReportRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "deliveryKpi",
        key = "#tenantRef + ':' + #provinceCode + ':' + #month"
    )
    public DeliveryKpi summarize(
        String tenantRef,
        String provinceCode,
        String month
    ) {
        // Parameters must be validated and tenantRef derived from
        // trusted context; never trust arbitrary client-supplied tenants.
        return repository.summarizeForAuthorizedTenant(
            tenantRef, provinceCode, month
        );
    }
}
~~~

**Important note on the example:** Repository and tenant policies are hypothetical; this code illustrates design rather than a standalone complete system. If a caller **lacks permission to view a tenant's report**, authorization must run **before the cacheable method can return a hit**, e.g., at the API/service authorization layer on the call path. Tenant-prefixed keys separate namespaces yet **do not enforce authorization**. If view rights also depend on roles or small-group thresholds, re-evaluate tenant-wide shared caching.

### 13.3. Redis Cache TTL Example

~~~java
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Configuration
public class CacheConfigurationExample {

    @Bean
    public RedisCacheManager redisCacheManager(
        RedisConnectionFactory connectionFactory
    ) {
        RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofMinutes(5))
                .disableCachingNullValues();

        return RedisCacheManager.builder(connectionFactory)
            .cacheDefaults(defaults)
            .build();
    }
}
~~~

**A five-minute TTL is purely illustrative** and should not be applied globally if namespaces need different lifetimes. In practice, check serializers, Redis ACLs, Spring Data Redis version, invalidation hooks, and staleness tolerance. The snippet assumes Spring Cache and Redis configuration exist; it **does not guarantee cross-tenant isolation**, clear backups, or satisfy retention alone.

### 13.4. Actively Disabling HTTP Caching for Sensitive Responses

~~~java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderContactControllerExample {

    private final AuthorizedOrderContactService contactService;

    public OrderContactControllerExample(
        AuthorizedOrderContactService contactService
    ) {
        this.contactService = contactService;
    }

    @GetMapping("/api/orders/{orderRef}/contact")
    public ResponseEntity<OrderContactDto> contact(
        @PathVariable String orderRef
    ) {
        // contactService must verify identity, permissions,
        // tenant, purpose, and data scope per policy.
        OrderContactDto data = contactService.getForCurrentActor(orderRef);
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(data);
    }
}
~~~

**AuthorizedOrderContactService** and **OrderContactDto** are hypothetical components omitted from the full listing. The goal is illustrating **directing HTTP caches not to store contact responses**. This header **does not delete** copies previously or illicitly saved by apps, proxies, or clients, and does not replace authorization.

## 14. Updates, Permission Revocation, and Deletion: Coordinating With Caches

### 14.1. When Source Data Changes

Suppose a recipient phone number or address is edited. If caches hold those fields, implement **event/update invalidation, versioned keys, TTL, or combinations**. Do not rely solely on long TTLs for data needing immediate accuracy.

### 14.2. When Access Permissions Are Revoked

A cache hit **never excuses skipping authorization**. If caching per-user results, plan how to invalidate or reject after role changes. Never let an earlier `ALLOWED` result grant permanent access.

### 14.3. When Data Reaches End of Retention or Deletion Requests

A workflow may include:

1. Identify **asset_ref, purpose, subject/tenant scope**, and where data resides.
2. Disposition source data per approved schedule and conditions.
3. Invalidate/purge organization-controlled caches across relevant namespaces and keys.
4. Update or remove derived copies, search indexes, exports, and offline data within controllable scope.
5. Apply backup/snapshot lifecycle schedules and post-restore handling rules.
6. Record **minimal evidence** of tasks, statuses, errors, and valid exceptions.
7. Audit new cache paths to prevent re-populating data from lingering non-compliant sources.

**Never wipe an entire backup system** to clear one expired entry if doing so breaks recovery architecture or other obligations; use approved plans to restrict expired data use and reconcile after restores.

### 14.4. Subject-Based Deletion Fails When Keys Are Untraceable

If cache keys are unmapped hashes, the organization may be **unable to locate entries linked to a subject**. Balance key minimization with targeted deletion feasibility: use **namespaces, access-restricted reference indexes, or group versioning/purges** when genuinely required. Avoid building a reverse index holding full raw personal data solely to delete caches.

## 15. How Do Cache Payloads Relate to Labels?

A database asset labeled **Confidential** does not automatically guarantee equivalent classification or protection on cache copies. When creating cache values, assess **actual stored content and potential readers**.

| Cache Payload Type | Illustrative Assessment | Controls to Consider |
|---|---|---|
| Approved public product catalog. | Suitable for broad caching with reasonable lifetime. | Ensure correct version and exclude unpublished items. |
| Monthly on-time deliveries by province. | Typically less sensitive than profiles, yet check small groups. | Cache aggregates, bound filters, assess inference risk. |
| Status of a specific order. | Linkable to business activity. | Order/tenant authorization, scoped keys, TTL/invalidation. |
| Customer name, phone, address, and notes. | High privacy impact if exposed. | Prefer not caching; if required, project, authorize, keep brief. |
| Tokens, secret keys, or session credentials. | Severe impact if leaked. | Avoid caching outside dedicated credential stores; omit from keys/logs. |
| Detailed access/audit history. | Reveals user and admin behavior. | Limit copying, restrict access, set retention, check aggregate impact. |

Not all high-label data is banned from caching in every architecture, nor are few-field values automatically low-sensitivity. Weigh **performance purpose, disclosure impact, scale, permissions, and copies**.

## 16. Purpose-Driven Data Minimization in Caches

Suppose an e-commerce system has four use cases:

- **UC1:** public catalog page returning published names, descriptions, prices.
- **UC2:** order status page for authorized actors.
- **UC3:** support view showing delivery contact while handling a specific ticket.
- **UC4:** dashboard showing monthly orders by province.

### Cache Decision Matrix

| Use Case | Needed Payload | Initial Cache Strategy | Conditions |
|---|---|---|---|
| **UC1 – Public catalog** | Published fields. | HTTP/CDN caching with suitable TTL. | Exclude internal prices or personal data from public responses. |
| **UC2 – Order status** | `order_ref`, `status`, `updated_at`. | Short projection cache if truly needed. | Authorize every request, tenant-scope keys, invalidate on update. |
| **UC3 – Delivery contact** | Fields needed for assigned case. | Prefer no cache/shared cache; if needed, isolate and tightly control. | No shared HTTP cache; omit secrets or excess notes. |
| **UC4 – Province/month KPI** | Province code, month, counts. | Cache aggregate results. | Small-group checks, report permissions, freshness, calculation source. |

### Why Not Share One Cache DTO?

If every endpoint caches **CustomerFullProfile**, UC2 and UC4 inadvertently duplicate emails, addresses, and purchase histories just because UC3 might read some of them. Design **purpose-specific DTOs and cache namespaces** instead of reusing full objects for convenience.

### Balancing Business Correctness and Minimization

For near-real-time dashboards, overly long TTLs lead to decisions on stale numbers. For order statuses, event-driven invalidation may matter more than TTL. **Cache payload reduction must uphold data integrity and freshness**, not merely shrink bytes.

## 17. Logs, Tracing, and Observability: Avoid Turning Cache Debugging Into Another Copy

Cache hits/misses, serialization errors, timeouts, and invalidations require monitoring. However, systems do not need raw payloads to track cache health.

### What Is Enough to Log?

~~~json
{
  "event_type": "CACHE_LOOKUP",
  "cache_namespace": "deliveryKpi",
  "result": "MISS",
  "duration_ms": 8,
  "schema_version": 2,
  "request_ref": "request-demo-901"
}
~~~

Never log **customer_email, tokens, PII-bearing cache keys, JSON values, or request bodies** in routine logs. If investigating a rare bug, use an **authorized, time-bounded, scoped diagnostic escalation** rather than leaving full-payload debugging enabled permanently.

### Unintended Data Sources

- Serializer stack traces embedding value contents inside exception messages.
- Metrics labeled with **`cache_key`** or **`user_id`** creating unauthorized identifier lists.
- Auto-tracing capturing query strings, auth headers, or request/response bodies.
- Redis admin screens or debug commands exposing keys/values to unnecessary viewers.
- Dead-letter queues or process dumps holding in-flight cached objects.

**Restricting access to operational tools** must be part of cache policy. A hit-rate monitoring dashboard does not need permission to read full customer profiles.

## 18. Test and Staging: Fake Caches With Real Conditions

Never take production Redis snapshots containing customer data and use them as dev/staging fixtures. Copies can preserve fields already slated for removal alongside active or expired tokens and historical permissions.

### Appropriate Test Data

- Generate **synthetic orders, customers, tenants, and addresses**, never real info.
- Create two tenants sharing **identical order IDs** to test key isolation and authorization.
- Test users who held permissions and were revoked while cache entries persist.
- Test address/status edits to verify cache invalidation.
- Test responses with synthetic marker strings and search logs, metrics, and snapshots for leaks.
- Test sensitive APIs with mock gateways/browser caches to confirm `Cache-Control`.
- Test Redis TTL and restore flows with fake data without claiming TTL equals physical erasure.
- Test large payloads or new fields to catch accidental whole-entity serialization.

### Technical Test Matrix

| Category | Test Scenario | Expected Outcome |
|---|---|---|
| **Field minimization** | Load fake `OrderEntity` with 11 fields; call API needing 3 fields. | Cached value holds only the 3 allowed fields; no full-entity serialization. |
| **Row scope** | User permitted to view only one assigned order. | Cache prevents querying or enumerating other orders. |
| **Cross-tenant** | Tenants A and B share `order_ref`. | Never serves A's data to B despite cache hit. |
| **Revocation** | Revoke user permissions after entry is cached. | Next request denied per current policy. |
| **Data update** | Update `delivery_status` while prior entry has remaining TTL. | Displayed status meets freshness/invalidation requirements. |
| **Sensitive HTTP response** | Call contact-info endpoint. | Includes appropriate no-store directive; excluded from test shared cache. |
| **Cache key** | Pass fake email/phone inputs through flow. | No raw email/phone/token in keys, logs, or metric names. |
| **Cache miss logging** | Trigger serializer error via fixture. | Logs hold diagnostic metadata only; no payload dump. |
| **TTL** | Wait for fake entry to expire per test config. | Expired entry not served, recognizing this does not prove backup deletion. |
| **Deletion** | Process subject/order whose purpose ended. | Controllable entries invalidated/purged; states and exceptions recorded. |
| **Restore** | Restore snapshot holding fake expired or revoked entries. | Reconciles state; never serves stale permissions/data against policy. |
| **Schema change** | Add `recipient_phone` to entity. | Contract tests block new field from appearing in cache projection. |
| **Logout/offline** | Switch accounts on test device with service worker. | Prior account data not exposed through app cache flows. |
| **UI bypass** | Call API directly for payload. | Authorization enforced independently of UI and cache. |

### Gherkin Acceptance Criteria

~~~gherkin
Feature: Storage minimization for cached payloads

  Scenario: Cache only the fields required for order status
    Given an order contains contact data and delivery history
    And an authenticated user is authorized to see its status
    When the service caches the order status projection
    Then the cached value contains only order reference, status and update time
    And the cached value contains no contact details or purchase history

  Scenario: A cache hit never bypasses authorization
    Given tenant A has a cached order status entry
    And tenant B uses a different authorized identity
    When tenant B requests an order using a colliding reference
    Then the service does not return tenant A data
    And authorization is enforced independently of cache hit or miss

  Scenario: Revocation blocks stale cached access
    Given a user previously had access to an order
    And a cache entry still exists
    When the user's access is revoked
    Then later requests are denied according to current policy
    And any applicable cache invalidation is initiated

  Scenario: Personal contact response is not HTTP cached
    Given a user is authorized to view the contact for an assigned order
    When the API returns the contact response
    Then it includes a Cache-Control no-store directive
    And the application's shared response cache does not store that payload
~~~

These scenarios are **requirements to test**, not executed results. Verify actual caches, authorization, serialized contents, and intermediate layers—not merely service return values.

## 19. Measuring Effectiveness: Hit Rate Is Not the Sole Goal

Measuring only **cache hit ratio** incentivizes teams to retain as much data as possible. A minimization design balances performance **with exposure scope and lifecycle controllability**.

| Metric | Tracking Goal | What to Avoid |
|---|---|---|
| **Cache payload bytes / entry** | Detect objects growing from new fields. | Treating byte drops as enough while secrets or ultra-sensitive data stay. |
| **Sensitive-field incidence** | Share of entries holding disallowed-cache field groups. | Collecting raw sensitive values inside metrics to measure. |
| **Namespace purpose coverage** | Namespaces with owners, purposes, labels, TTLs, and invalidation. | Managing only Redis while ignoring browser/CDN/app caches. |
| **Cache hit/miss and latency** | Confirm minimization keeps UX within acceptable limits. | Bloating payloads just to maximize hit rate. |
| **Stale response incidence** | Detect misused stale statuses/permissions. | Assuming short TTLs prevent stale data. |
| **Cross-tenant authorization failures** | Catch isolation and authorization gaps. | Treating low incident counts as absolute safety proof. |
| **Invalidation completion** | Track update, revocation, and deletion propagation. | Treating key deletion as clearing all copies. |
| **Unexpected persistence copies** | Identify namespaces in snapshots/backups/tests. | Ignoring distributed cache persistence configs. |
| **Audit leakage findings** | Spot cache keys/values leaking into logs/traces/tickets. | Re-logging raw data just to "prove" a leak. |

**Good KPIs trigger action:** if payload size grows after a schema change, alert the cache owner to investigate. If a cache group's purpose ends, stop writing new entries, clear scoped copies, and update the inventory.

## 20. Common Mistakes in Reducing Cache Payloads

| Mistake | Why Dangerous | Fix |
|---|---|---|
| Caching whole entities for convenience. | Duplicates fields unrelated to the use case. | Purpose-specific DTOs/projections. |
| Thinking Redis is ephemeral, thus non-sensitive. | Replicas, RDB/AOF, dumps, backups, and admin access exist. | Inventory all storage layers, permissions, and persistence. |
| Using emails/tokens as cache keys. | Keys surface in logs, metrics, dumps, and can be guessed. | Controlled internal references; never use secrets. |
| Putting tenant in key and skipping authorization. | Key namespacing is not access control. | Enforce authorization in trusted layer on every request. |
| Using `no-cache` when intending no storage. | `no-cache` allows storing for revalidation. | Use `no-store` when prohibiting storage. |
| Using `private` and assuming browsers don't store. | Private caches may still persist responses. | Evaluate devices and data; use `no-store` if needed. |
| Treating a 60-second TTL as full erasure. | Data persists in replicas or backups. | TTL + invalidation + retention + backup/restore policy. |
| Treating LRU as a retention schedule. | Eviction does not guarantee deletion when purpose ends. | Configure explicit schedules and deletion hooks. |
| Caching authorization outcomes long-term. | Revoked users keep receiving data. | Check live permissions and invalidation/versioning. |
| Deleting source files while caches persist. | Copies keep serving expired data. | Wire deletion workflows to cache layers and verify. |
| Logging raw keys/values for debugging. | Logs become a secondary sensitive store. | Minimal metadata, permissions, and time-boxed debug. |
| Optimizing only backend Redis. | CDNs, browsers, service workers, gateways still cache responses. | End-to-end data maps across all hops. |
| Copying prod Redis snapshots to staging. | Moves real data to weaker environments. | Generate synthetic fixtures and policy tests. |
| Treating encryption as license to cache anything. | Excess data persists and key holders can read it. | Minimize payloads first, protect next, verify purpose. |
| Downgrading labels because caches hold few fields. | Single fields can still be critical or re-linkable. | Assess impact of actual payload and potential readers. |
| Cutting data and corrupting reports. | Minimization must preserve output integrity. | Define exact minimal data needed for accurate metrics. |

## 21. Practice Exercise: Reducing Cache Payloads in a Booking System

**Context.** A service booking platform has an `Appointment` table with:

- `appointment_ref`, `tenant_ref`, `service_type`, `location_code`, `appointment_time`, `status`;
- `customer_name`, `contact_email`, `contact_phone`, `home_address`, `free_text_note`;
- `created_at`, `updated_at`, and support task details.

Currently:

1. Redis caches the entire `Appointment` keyed by **`appointment_ref`**, 24-hour TTL.
2. API **`/appointments/{ref}/status`** returns JSON containing `customer_name`, `contact_email`, and `free_text_note` even though the UI shows only time and status.
3. The gateway caches HTTP responses under default settings, ignoring personal data.
4. Debug tooling logs the full key and JSON value on every cache miss.
5. When bookings cancel, the source updates while caches are not invalidated.
6. Production Redis snapshots are copied to staging weekly.

### Tasks

1. Identify **at least eight sources of over-retention or exposure**, including cache keys and copies.
2. Build a **purpose-to-field mapping** for the status screen, reminder notifications, and support tasks; which fields are truly needed in each?
3. Propose a **minimal status-cache DTO** and decide whether to cache contact numbers.
4. Design tenant/actor-scoped cache keys or a fitting no-cache design; explain why **keys do not enforce authorization**.
5. Propose TTL/invalidation for time updates, cancellations, permission revocations, or deletions, noting TTL limitations.
6. Choose HTTP `Cache-Control` for sensitive endpoints; explain differences among **`no-store`**, **`private`**, and **`no-cache`**.
7. Draw a data map spanning API, Redis, gateway/CDN, browser, logs, snapshots, staging, and backups; mark organization-controlled layers.
8. Design at least **eight tests** covering field projection, two tenants with colliding references, role changes, stale caches, raw payloads in logs, response headers, snapshot restores, and retention.
9. Propose metrics combining **hit rate, payload bytes, cached sensitive data, invalidation, and log scans** without collecting real personal data.
10. Compare two architectures: **(A) cache full profile 24 hours** vs. **(B) short-lived minimal status cache with invalidation**, detailing trade-offs in performance, integrity, and exposure scope.

### Reference Solution Guide

**Key issues:** caching full entities, `appointment_ref`-only keys risking scope collision, endpoints returning excess fields, unreviewed HTTP caching, logs dumping payloads, excessive TTL for mutable state, missing invalidation, production data leaking to staging, and persisting snapshots.

A status DTO may need only **`appointment_ref`, `appointment_time`, `status`, `updated_at`**, plus service/location details if the UI actually displays them. Contact fields used for reminders do not belong in status responses and should not be duplicated in the same cache. Reminder services should use a separate, appropriately permissioned, scoped, and retained flow; whether to cache at all requires use-case evaluation.

Enforce **authorization on every request**, isolate data scopes in keys for shared caches, and invalidate on status changes. Sensitive APIs should block shared HTTP caching via proper headers; when storage must be prevented, apply **`no-store`** in context. Logs record only namespace, hit/miss outcome, duration, and correlation ID. Tests use two synthetic tenants, fake accounts, and non-customer marker strings. Staging snapshots must be replaced by synthetic fixtures or controlled test generators.

### Illustrative Comparison Table

| Factor | A: Cache Full Profile | B: Purpose-Aligned Projection Cache |
|---|---|---|
| **Sensitive data volume in cache** | Many fields irrelevant to the status page. | Only fields needed for display/queries. |
| **Impact if Redis is compromised** | Exposes contacts, addresses, notes, and history. | Typically cuts exposed info; still assess linkability. |
| **Staleness risk** | Long TTL, missing invalidation. | Explicit update hooks and purpose-fit freshness checks. |
| **Performance** | Reusable across screens, yet encourages bloat. | Requires managing distinct projections/namespaces, with clear ownership. |
| **Deletion and governance** | Many fields and copies to track. | Easier to bound scope; still requires backup/restore policies. |

**Never declare B 100% immune.** Misconfigured keys, skipped authorization, log leaks, or inference from projection reports still pose risks. Design B succeeds only when **minimal data scope is genuinely verified and controls operate across every layer**.

## 22. Cache Payload Reduction Checklist

1. **Do you know where caches live?** Inventoried in-memory, Redis, gateways, CDNs, browsers, service workers, snapshots, and staging?
2. **Is the cache purpose clear?** Which latency/load issue does it solve, and is a no-cache option better?
3. **Is the payload minimal?** Caching purpose-fit DTOs/projections instead of whole entities?
4. **Are rows and granularity bounded?** Avoided exposing full customer sets or inferable small groups?
5. **Are cache keys sensitive?** Free of emails, phones, tokens, URL queries, or overly broad linkable IDs?
6. **Are tenants/users/purposes isolated?** Can cache hits leak across boundaries?
7. **Does authorization run properly?** Never treating cache keys or hits as proof of access?
8. **Is HTTP caching explicitly configured?** Distinguished `no-store`, `private`, `no-cache`, and public responses?
9. **Are offline/browser caches managed?** Handled logout, account switching, service workers, and revoked access?
10. **Are TTLs and invalidation tested?** Do permission, status, and content edits avoid stale exposure?
11. **Are persistence and backups understood?** Not mistaking TTL/eviction for erasure from all copies?
12. **Are retention and deletion mapped?** Covered source, cache, indexes, logs, backups/restores, and exports?
13. **Are logs/metrics governed?** Never recording raw keys/values, secrets, contact data, or request bodies?
14. **Do test/staging use synthetic data?** Blocked copying production snapshots out of scope?
15. **Are labels and purposes assessed?** Evaluated confidentiality and aggregate impacts of actual caches?
16. **Is the cache the sole data source?** Avoided blindly wiping caches holding critical operational state?
17. **Do tests cover cross-tenant, revocation, staleness, and restore?** Verified against real caches/responses?
18. **Are owners and metrics defined?** Do payload growth, permission changes, new namespaces, or TTL edits trigger reviews?

**Reducing cache payloads is storage-layer minimization: avoid duplicating what is unneeded, cache only the right data for the right purpose, and bound duration and access.** TTLs, encryption, and classification labels are supporting controls rather than substitutes for **minimizing payloads at the source**. Combining projections, authorization, safe cache keys, HTTP caching rules, invalidation, retention/deletion, and log/backup/test governance lets organizations improve performance without turning caches into secondary sensitive data stores.
