# Including Language, Time Zone, and Access Context in Keys When Needed

## 1. Objectives and Opening Scenario

In the **DATA_CACHING** module, caches are designed to reduce latency and load on data sources while keeping **correctness, freshness, and capacity** under control. One of the most critical decisions is choosing the components that form a **cache key**: two requests with the same key have the chance to receive **the same stored value**. Missing a context dimension that alters the result can make the cache return the wrong language, wrong date/time, or even leak data belonging to another access scope.

Consider `GET /products/42/card`. For the same product `42`, users might receive:

- Vietnamese version: product name "Điện thoại", badge "Còn hàng".
- English version: "Phone", "In stock".
- Sale launch time displayed in `Asia/Ho_Chi_Minh` or `America/New_York`.
- Public view containing only name and description; staff members are allowed to see additional internal fields.

If cached only under `product:42`, the first request's result can be served incorrectly to subsequent requests. Conversely, always adding every header, user ID, and time zone to the key creates many unnecessary copies, lowering hit rate and increasing memory usage.

This lesson in the **Keys and Values** chapter explains how to decide **when language, time zone, and access context must be added to a key**, how to canonicalize them, integrate with Spring Cache/Caffeine/Redis, and verify via correctness tests and operational metrics.

After this lesson, you should be able to do four things: identify which context dimensions genuinely change the value; build stable, collision-free keys; maintain safe access boundaries; and control the cost of key variants.

## 2. Core Rule: Same Key Must Mean Same Shareable Result

Consider two requests `A` and `B` against the same source data state. They may share a cache entry **only if** the returned value is equivalent for the API's purpose **and** both requests are authorized to receive that value.

Think of the key as a function:

~~~text
key = f(
    resource identity,
    cache format version,
    inputs that genuinely change the result,
    authorized sharing scope
)
~~~

Do not mechanically derive keys from the entire request. For example, `User-Agent` may be irrelevant to the result; `Accept-Language` may be merely a hint that the system resolves to an effective locale. Likewise, a `timeZone` field should only become a key component if it changes a calculation, filter, or presentation stored in the cache.

| Input / Context | When to Add to Key? | When Can It Be Omitted? |
| --- | --- | --- |
| Resource ID | When the key represents a specific resource | Never omit if omitting mixes resources |
| Tenant / organization | When resources or access are partitioned by tenant | Data is confirmed public and identical across tenants |
| Effective language / locale | When text, labels, or formatting in the **cached value** vary by locale | Cache stores canonical data only, translated/formatted after lookup |
| Effective time zone | When dates, local times, "today" ranges, or calculations depend on time zone | Cache holds UTC instants or timezone-invariant data |
| Visibility / view scope | When user groups receive **different fields/results** | Every authorized request receives the exact same public projection |
| User ID | When the value is truly personalized per user | Value is identical for a group proven safe to share |
| Schema / cache version | When key/value interpretation changes after a deploy | No need to create new keys on builds that do not affect data |

**Important:** A key is a value-partitioning mechanism, **not a substitute for authentication and authorization**. An unauthorized request must be blocked before returning data, even if the data is already in the cache.

## 3. Language and Locale: Store the Resolved Variant, Not the Raw Header

### 3.1. Distinguishing Requested Language from Effective Locale

Suppose a client sends:

~~~http
GET /products/42/card HTTP/1.1
Accept-Language: fr-CA,fr;q=0.9,en-US;q=0.7
~~~

The system only supports `vi-VN` and `en-US`. After evaluating priority order and applying the fallback policy, the actual locale used to build the response may be `en-US`. In that case, if the response **does not include** the requested locale or other header-dependent metadata, the key should use `en-US` instead of storing the raw `Accept-Language` string.

Design a clear rule for choosing locale, for instance: API-defined locale parameter → account language setting → `Accept-Language` → default `vi-VN`. This order is just an **illustrative policy**; a product must choose and enforce a single consistent policy.

Recommended flow:

1. Determine language sources in the published priority order.
2. Parse the locale per BCP 47 (e.g., `vi-VN`, `en-US`); canonicalize casing/format.
3. Map to the set of actually supported locales with consistent fallback.
4. Use the **effective locale** to build both content and key, if content varies with it.
5. Merge two locales into one key only when **all cached return data**, including metadata, is identical.

Example with product `42`:

| Request | Effective Locale | Cached Data Slice | Logical Key |
| --- | --- | --- | --- |
| User selects `vi-VN` | `vi-VN` | `name = "Điện thoại"` | `product-card:v2:id=42:lang=vi-VN` |
| User selects `en-US` | `en-US` | `name = "Phone"` | `product-card:v2:id=42:lang=en-US` |
| User sends `fr-CA`, fallback `en-US` | `en-US` | `name = "Phone"` | Can use `...:lang=en-US` |
| User selects `en-US` but API returns only ID and SKU | `en-US` | No language-dependent fields | Can use `product-core:v2:id=42` |

If the response returns `requestedLanguage=fr-CA`, then the `fr-CA` and `en-US` responses **are no longer completely equivalent**, even when the product name matches. In that case, split out the invariant data for shared caching, or keep separate variants.

### 3.2. What Else Does Locale Affect Besides Translations?

Locale can affect string collation order, error messages, decimal formats, thousands separators, date formats, or units of measure. However, do not assume locale always dictates **currency**: `en-US` users can still view prices in VND or USD depending on request context. If the API stores **converted prices** in the cache, you must also consider currency, exchange rate/rate version, and refresh policy.

A memory-saving pattern is to cache the **canonical data model** such as IDs, codes, UTC timestamps, quantities, and base currency, then translate text or format at the presentation layer. If translation or rendering is CPU-heavy, you can cache a localized presentation layer after measuring effectiveness.

### 3.3. Avoid Unstable Language Keys

Two equivalent requests may send `VI-vn`, `vi-VN`, or different `Accept-Language` lists. Putting raw input into the key causes cache fragmentation. A canonicalizing resolver must emit **one canonical value** shared by read, write, and invalidation paths.

Do not place raw HTTP headers, free-form query strings, or unbounded client-supplied values into keys without validation and canonicalization. If the server supports only four locales, language variants per resource should stay capped at four unless the product requires otherwise.

## 4. Time Zones: Distinguish Absolute Instants from Local Date/Time

### 4.1. When Time Zone Is **Not Needed** in the Key

A sale event starts at source instant `2026-12-05T02:00:00Z`. If the API returns a UTC timestamp:

~~~json
{
  "productId": 42,
  "saleStartsAt": "2026-12-05T02:00:00Z"
}
~~~

The value does not change with the viewer's location. Caching by `productId` and data version suffices; the client application can convert the timestamp to local time. Adding `Asia/Ho_Chi_Minh` or `Europe/Paris` to the key here only creates redundant duplicates.

### 4.2. When Time Zone **Must Be Considered** in the Key

If the server directly returns pre-converted content:

~~~json
{
  "productId": 42,
  "saleStartsAtLocal": "2026-12-05 09:00",
  "timeZone": "Asia/Ho_Chi_Minh"
}
~~~

Someone in `Europe/Paris` receives a different local time and time zone name. If the entire JSON is cached, you must include the effective time zone in the key, or format the presentation **after** reading shared data.

APIs like `GET /orders/today`, `GET /calendar/daily-summary`, and `GET /store/open-now` also depend on **date and hour boundaries per time zone**. "Today" in Ho Chi Minh City and New York are not necessarily the same UTC interval.

For reports by local calendar date:

~~~java
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
LocalDate localDate = LocalDate.of(2026, 12, 5);

Instant from = localDate.atStartOfDay(zone).toInstant();
Instant to = localDate.plusDays(1).atStartOfDay(zone).toInstant();
// Query interval [from, to) in UTC.
~~~

Use `LocalDate.plusDays(1).atStartOfDay(zone)` instead of manually adding 24 hours: local days in zones with daylight saving time (DST) can be 23 or 25 hours long. Use IANA region IDs like `America/New_York`; an offset like `-05:00` alone cannot fully describe DST transitions.

A key for a report aggregated and formatted by local date can be:

~~~text
orders-day:v2:tenant=t17:date=2026-12-05:zone=Asia%2FHo_Chi_Minh
~~~

If **the result is solely an order count** over a UTC interval, you can canonicalize the key using `fromInstant` and `toInstant` themselves instead of always storing the zone. When the result includes local date labels, rounding rules, or regional business calendars, the zone can still make a difference.

### 4.3. Handling Time Varying with the Current Moment

A key like `dashboard:today` is insufficient: after local midnight in the user's time zone, it can still hold yesterday's data. The key needs the **resolved date for the zone** or an equivalent interval identifier. TTL and refresh schedules must also account for intra-day data changes, not only day rollovers.

For example:

~~~text
daily-sales:v1:tenant=t17:day=2026-12-05:zone=Asia%2FHo_Chi_Minh
~~~

Upon crossing into `2026-12-06`, requests use the new day's key. The old key may remain until TTL expiration without being selected as "today's" result. Cap TTL per source update needs; consider expiring around day boundaries to avoid keeping stale copies longer than necessary.

For `open-now` or minute-by-minute values, adding zone alone to the key is **not enough**: the output also depends on the current instant. You need bounded time buckets, intentionally short TTLs, or to skip caching the dynamic portion.

## 5. Access Context: Protecting Data Sharing Boundaries

### 5.1. Distinguish Authentication, Authorization, and Data Variants

Suppose two accounts view product `42`. The system confirms both are permitted to view the public product. If the response is identical, they **can share a cache entry**. There is no need to put user ID in the key merely because the request is logged in.

However, if a manager account sees cost price, supplier email, or internal notes, the response changes by permission. A public key `product:42` must never hold both response types.

| Response Type | Usable Sharing Scope | Principle |
| --- | --- | --- |
| Public, non-personalized product catalog | System-wide shared | Public fields only |
| Tenant-specific information | Per tenant | Tenant taken from trusted auth context |
| User-specific content | Per user or uncached | Isolated per user; strictly avoid shared cache |
| Content for a "viewer/admin" group | Per group **if truly uniform** | Verify all fields, resource constraints, policies, and versions |
| Dynamic attribute-based access decisions | Usually checked per request | Role alone in key is rarely enough |

**Bug example:** Both tenant A's admin and tenant B's admin have role `ADMIN`. Key `product:42:role=ADMIN` can still leak tenant A's data to tenant B. Keys must include tenant and every condition affecting the response.

**Another bug example:** Two people both have role `MANAGER`, yet only one is assigned to store X. Keying by `MANAGER` is insufficient for store X metrics if ABAC or ownership relationships alter the visible dataset.

### 5.2. Check Permissions Before Every Cache Retrieval

A safe design follows this sequence:

~~~mermaid
flowchart TD
    A[Request] --> B[Authenticate and resolve principal]
    B --> C{Authorized to view resource?}
    C -- No --> D[Return 403 / 404 per policy]
    C -- Yes --> E[Determine projection and trusted context]
    E --> F[Build cache key]
    F --> G{Cache hit?}
    G -- Yes --> H[Return authorized data]
    G -- No --> I[Read source and build projection]
    I --> J[Write cache per TTL/policy]
    J --> H
~~~

Do not accept `tenantId`, `role`, or `visibility` from client query parameters and blindly trust them. Derive or verify them through the principal, resource relationships, and server-side permission policies.

**Permission changes** are a special case: a key carrying an old role or permission version does not detect revoked access unless the application checks current permissions. Enforce access via a trusted check on every request; depending on required consistency, add a policy/permission revision, invalidate on ACL changes, or avoid caching authorization decisions. **TTL is not a security mechanism for immediate permission revocation.**

### 5.3. Do Not Expose Secrets Through Keys

Never use raw access tokens, JWTs, session cookies, emails, phone numbers, or sensitive personal data as keys. Keys can appear in Redis CLI, metrics, logs, traces, and memory dumps. If you must partition by user, prefer opaque internal identifiers with proper storage/observability controls; avoid logging full keys.

**Hashing or Base64 does not solve authorization.** Base64 only changes representation and is easily decoded; ordinary hashing also does not replace authentication or prevent guessing of source values.

## 6. Designing Maintainable Key Conventions

A multi-component key needs **namespace, schema version, identity, and the dimensions that actually affect the value**. Logical example:

~~~text
data-caching:prod:product-card:v3:tenant=t17:id=42:lang=vi-VN:zone=Asia%2FHo_Chi_Minh:view=public
~~~

Here `prod` represents the deployment environment, `v3` is the schema/key version, `tenant` partitions resources, `lang` and `zone` are present only because the response is localized, and `view` represents a verified shared projection. In Redis, Spring Cache may automatically prepend a prefix like `cacheName::key`; inspect the actual configuration to avoid confusing namespaces or collisions between caches.

### 6.1. Engineering Rules for a Stable Key

1. **Canonicalize before key creation:** effective locale, valid IANA zone, server-derived tenant ID, controlled projection. Inputs with the same meaning must yield the same key.
2. **Avoid delimiter ambiguity:** encode each component stably, or use a structure with explicit escaping/length bounds. Key `a:b:c` is unsafe if `a` can contain `:` without escaping.
3. **Define a fixed order:** never iterate over arbitrary map/header ordering.
4. **Version on format changes:** if changing value fields, serializer, or key semantics, bump the schema version and plan expiration of old keys.
5. **Bound cardinality:** permit only validated/canonicalized locales/zones/views; never use arbitrary client strings to spawn unbounded keys.
6. **Align read/delete paths:** during invalidation, compute exact variants or use revisions/namespaces so stale keys become unreachable.

A value must distinguish source data changes over time from schema versions. `v3` in the example is the **cache format version**, not necessarily a product version. To control update races, manage data revisions or another verification mechanism.

### 6.2. Spring Cache Example: Authorize First, Cache Second

The example below separates two beans to enforce permissions before invoking the `@Cacheable` method. Supporting services and domain types belong to the application and are omitted:

~~~java
@Service
public class ProductReadFacade {
    private final AccessService access;
    private final LocaleResolver localeResolver;
    private final ZoneResolver zoneResolver;
    private final CachedProductView cachedProduct;

    public ProductReadFacade(
            AccessService access,
            LocaleResolver localeResolver,
            ZoneResolver zoneResolver,
            CachedProductView cachedProduct) {
        this.access = access;
        this.localeResolver = localeResolver;
        this.zoneResolver = zoneResolver;
        this.cachedProduct = cachedProduct;
    }

    public ProductView get(
            CurrentUser user, long productId,
            Locale requestedLocale, String requestedZone) {

        AccessDecision decision =
            access.requireCanView(user, productId);

        Locale locale = localeResolver.resolveSupported(requestedLocale);
        ZoneId zone = zoneResolver.resolveSupported(requestedZone);

        // viewId is shared only when projections are truly identical.
        String viewId = decision.provenSharedViewId();

        return cachedProduct.load(
            decision.tenantId(), productId, locale, zone, viewId);
    }
}

@Service
public class CachedProductView {
    private final ProductRepository repository;

    public CachedProductView(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productView",
        key = "@productKeyFactory.forView(#p0, #p1, #p2, #p3, #p4)",
        unless = "#result == null"
    )
    public ProductView load(
            String tenantId, long productId,
            Locale locale, ZoneId zone, String viewId) {

        return repository.loadAuthorizedProjection(
            tenantId, productId, locale, zone, viewId);
    }
}
~~~

Assume `AccessService.requireCanView` checks permissions against the **resource and current principal**, and `loadAuthorizedProjection` builds data only for the permitted projection. In a real application, all callers of `CachedProductView` must respect this access boundary; extra checks may be added at service/repository layers. Avoid self-invocation inside the same bean, which prevents Spring's `@Cacheable` proxy from running.

A stable key factory encodes components to avoid delimiter collisions:

~~~java
@Component("productKeyFactory")
public class ProductKeyFactory {
    public String forView(
            String tenantId, long productId,
            Locale locale, ZoneId zone, String viewId) {

        return "v3"
            + "|t=" + encode(tenantId)
            + "|id=" + productId
            + "|lang=" + encode(locale.toLanguageTag())
            + "|zone=" + encode(zone.getId())
            + "|view=" + encode(viewId);
    }

    private String encode(String part) {
        return Base64.getUrlEncoder().withoutPadding()
            .encodeToString(part.getBytes(StandardCharsets.UTF_8));
    }
}
~~~

Java imports are omitted. `encode` is **representation encoding to preserve key boundaries**, not security encryption. Inputs to the factory must be controlled. If `ProductView` contains only UTC instants and no timezone-based presentation, **remove `zone` from both the factory and cache method** after auditing all returned data; this example intentionally keeps zone because `loadAuthorizedProjection` produces localized data.

When Spring Boot uses Caffeine at L1 and Redis at L2, keys at each tier must carry identical semantics and sharing policies; differences in key construction easily lead to wrong data across instances. Declaring multiple `CacheManager` beans alone does not turn Spring Cache into a multi-tier read-through cache. You need an explicit coordinator or supporting library, along with verified TTL and invalidation behavior.

## 7. Reducing Key Variants by Separating Data from Presentation

Suppose there are 50,000 products, 5 locales, 3 display time zones, and 4 projections. Theoretical variant count if all combinations are stored:

~~~text
50,000 × 5 × 3 × 4 = 3,000,000 cache entries
~~~

If an average entry takes ~1 KiB for value and key representation **excluding cache overhead**, raw data alone is roughly 2.9 GiB; actual usage can be significantly higher due to objects/metadata, allocator overhead, and replication. Not every combination is accessed, yet the calculation signals a need to revisit the design.

Three effective patterns:

- **Cache the common core:** store `ProductCore(id, sku, rawPrice, startsAtUtc)` by `tenant + id + schema`; translate labels and format times per request above the cache.
- **Cache the costliest variants:** when translations or projections are expensive to build, store separately by `effectiveLocale` or `view`, adding zone only if the server truly formats by zone.
- **Bound value domains:** support a validated set of locales/zones/views, track generated key counts, and drop fields that do not affect results.

The architecture can be illustrated as:

~~~mermaid
flowchart LR
    R[Request with locale, zone, user] --> A[Authenticate and authorize]
    A --> C[Read cached ProductCore by tenant + ID]
    C --> P[Select allowed translation / projection]
    P --> F[Format by locale and zone]
    F --> O[Response]
~~~

This is not automatically fastest in every case. If formatting is heavy and the same variant is read repeatedly, caching presentation by the required dimensions may make sense. Decide using p95/p99 latency, hit rate, key count, memory, and source read counts.

## 8. TTL, Invalidation, and Context-Changed Data

**Having the right key** is necessary but not sufficient. An entry becomes stale after retranslating a product name, updating sales regions, changing roles, moving a resource across tenants, or editing source data.

| Event | Affected Variants | Handling Approach |
| --- | --- | --- |
| Edit base product name | Potentially all locales using fallback or base name | Evict affected variants or bump content revision |
| Edit Vietnamese translation | Vietnamese keys and locales falling back to it | Evict exact variant set; must know fallback relationships |
| Change UTC sale launch time | All localized-time copies of the event | Evict all relevant zones/views |
| Change projection display config | Keys for that `viewId` | Increment projection version or perform targeted eviction |
| Revoke user permissions | Current access decision and possibly personal keys | Authenticate/authorize every request; invalidation does not replace permission checks |
| Cross local midnight | "Today" endpoints | Switch to new day/interval key; manage old key TTL |

Two common strategies:

1. **Targeted invalidation:** maintain an index or list of permitted variants to delete a group of keys when data changes. Assess cost and avoid scanning all of Redis with `KEYS` under heavy load.
2. **Version/revision in key:** change revision when data/projection changes so new requests read a new namespace; old keys expire via TTL. Manage where revisions are stored so lookup overhead does not erase cache benefits.

With **L1 Caffeine + L2 Redis**, deleting a key in Redis does not automatically remove copies in individual JVMs. Use multi-instance invalidation events, short L1 TTLs, and/or revision checks. Redis Pub/Sub is not a replay queue for messages missed during temporary instance disconnects; the system needs a fallback aligned with staleness bounds.

When a hot key is invalidated, many requests can miss together (**cache stampede**). Use per-key single-flight within each JVM, rate limiting on source calls, TTL jitter, and distributed coordination when needed. `@Cacheable(sync = true)` does not provide a distributed lock across instances and cannot be combined with `unless` on the same annotation. Avoid letting one translation update trigger a simultaneous reload of every localization if the source cannot absorb that load.

## 9. HTTP/CDN Caching Must Also Respect Variants

Spring Cache/Redis keys govern **in-application caches**. When adding a reverse proxy, CDN, or HTTP cache, variant policies must also be defined at the HTTP layer:

- If the **representation genuinely varies** with `Accept-Language`, you can use `Vary: Accept-Language` and an appropriate cache policy. The `Vary` header operates on the raw request header; it does not normalize to an effective locale like application keys do.
- If responses vary with a published time-zone header, the reverse proxy needs a matching key/`Vary` strategy, or timezone formatting should move to the client for shared caching.
- For per-user data, apply `Cache-Control: private` or `no-store` as needed; ensure shared caches never distribute sensitive content to others. `private` allows personal browser caching while forbidding shared caches from storing responses; `no-store` forbids caching altogether.
- **`Vary` is not an access control mechanism.** Always authorize before returning data; never rely on different tokens or roles in headers to protect a shared cache.

Use `public` only for responses explicitly confirmed safe to share. Running internal Redis on the server does not make an HTTP response safe for CDN caching.

## 10. Test Scenarios: Verify Both Right Keys and Right Data

A solid key test does more than compare key strings. It verifies **actual responses and access permissions**, especially when multiple instances share Redis.

| Case | Expectation | Defect Being Caught |
| --- | --- | --- |
| `vi-VN` and `en-US`, different translations | Do not share localized value | Missing locale in key |
| `VI-vn` and `vi-VN` after canonicalization | Same key when effective locale matches | Key fragmentation from raw input |
| `fr-CA` falling back to `en-US`, identical response | Can share `en-US` key | Redundant copies per raw header |
| Same UTC timestamp, ISO UTC response | Same key across different request time zones | Unnecessary zone dimension |
| Response contains `localTime` in two zones | Different keys or post-cache formatting | Returning wrong local time |
| "Today" report before/after zone midnight | Uses appropriate date/interval | "Today" key stuck across days |
| Same product ID in tenant A and tenant B | Data never mixed | Missing tenant in key |
| User A authorized, user B unauthorized | B is denied despite cache hit | Treating cache as authorization layer |
| Two users with same role but different store scopes | Do not share non-equivalent projections | Relying solely on role |
| Permission revoked after entry creation | New request is blocked | Relying solely on entry TTL |
| Name/translation edited during a miss request | Does not exceed committed staleness bound | Race between reload and invalidation |
| Two instances sharing Redis, one retains stale L1 | Staleness remains within bounds | L2 evicted without updating L1 |

For time zones with DST, add test cases around transition days: local days may not be 24 hours long. For sensitive data, add cross-tenant authorization tests even after the cache has been warmed by a higher-privileged user.

Measure effectiveness in both categories:

**Correctness:** number of responses with wrong locale, wrong date boundary, leaked fields from wrong projection, stale reads exceeding threshold. Target for access-leakage errors must be **0**.

**Performance and cost:** hits/misses by key type, active key count, Redis memory, evictions, Caffeine heap, DB QPS, p50/p95/p99, and context-canonicalization latency. Multi-tier systems should measure L1 hit rate separately from L2 hit rate **over L1-miss requests**.

If a key has a low hit rate even when the same product is accessed frequently, check whether unnecessary locale/zone/view variants are being stored before adding RAM.

## 11. Capstone Exercise

Build two endpoints backed by the same `products` table:

~~~text
GET /products/{id}/core
    -> { id, sku, startsAtUtc }

GET /products/{id}/card?lang=vi-VN&zone=Asia/Ho_Chi_Minh
    -> { id, localizedName, startsAtLocal, visibilityFields }
~~~

**Task A — Data Analysis.** Identify that `core` is locale/zone-independent while `card` depends on language, time zone, and projection. Build a request matrix for tenants A/B, public/manager users, and two zones. State the exact conditions under which two requests may share a result.

**Task B — Implementation.** Use Spring Cache with Caffeine for a single JVM, then test Redis across two instances. Build language and time-zone canonicalization resolvers, enforce permissions before calling the cache layer, and write `CacheKeyFactory` with schema version and stable encoding. If using two tiers, ensure identical key semantics across L1/L2 and design how invalidation reaches every instance.

**Task C — Fault Injection.** Create a new translation, change the sale launch time, revoke a user's permission, and send concurrent requests right after an invalidation. Verify no tenant mixing, no wrong variants returned, no permission bypass, and no violation of the defined staleness window.

**Task D — Cost Measurement.** Compare two options: (1) caching full `card` across all variants vs. (2) caching shared `core` and formatting per request. Keep the workload constant and measure p95, entry count, memory, and DB QPS. Report why the final choice meets speed, correctness, and cache budget goals.

### Self-Assessment Criteria

Before finalizing any new key, answer these questions:

1. **Does the cached value truly vary along this dimension, or does only the response outside the cache vary?**
2. **Have language and time zone been canonicalized into effective values?**
3. **Have two requests with the same key been proven able to share all data and passed authorization?**
4. **How will data, translation, or ACL changes invalidate old keys?**
5. **By how much do key combinations and capacity grow when adding this dimension?**
6. **Have multi-tenant, multi-locale, DST, permission revocation, and multi-instance tests all passed?**

Good cache key design does not mean the longest key. Keys must contain **the exact dimensions needed to distinguish results and sharing scope**, while omitting dimensions that do not alter the data. This is the foundation for applying TTL, eviction, invalidation, Caffeine, Redis, and Spring Cache while maintaining operational efficiency.
