# Caching External Service Call Results

## 1. Why Is Caching External Service Calls a Business Decision?

In the **Business Design** chapter of **DATA_CACHING**, the goal is to reduce latency and source load while controlling **correctness, freshness, and capacity**. Sometimes the data source is not your own database: an e-commerce application also calls supplier catalog APIs, shipping fee calculators, currency exchange services, address lookup APIs, or product classifiers.

Suppose a product detail page requires partner data:

~~~text
GET /products/42
    -> internal service
        -> GET https://partner.example.test/v2/catalog/items/sku-42?market=VN
            -> JSON name, category, availability, revision
~~~

If 500 requests/second ask for the same SKU and every request goes over the network, the system incurs **network RTT, quota consumption, rate limits, per-call charges, and vendor outage risk**. A well-designed cache collapses duplicate calls into one reusable result, cutting both p95/p99 latency and partner request volume.

Yet if the partner changed stock from `AVAILABLE` to `OUT_OF_STOCK` while the cache still claims availability, the system could confirm an invalid order. **A cache HIT does not prove information is still right**; cacheability and staleness bounds must be decided **per data field and business operation**.

### 1.1. Cache-aside flow at the service boundary

~~~mermaid
sequenceDiagram
    participant U as API caller
    participant S as Product Integration Service
    participant C as Cache (Caffeine/Redis)
    participant P as External Partner API
    U->>S: GET product SKU42 (tenant t17, market VN)
    S->>C: GET canonical cache key
    C-->>S: MISS
    S->>P: GET /catalog/items/SKU42?market=VN
    P-->>S: 200 snapshot rev10
    S->>C: PUT normalized snapshot + TTL
    S-->>U: snapshot rev10
    U->>S: GET same context
    S->>C: GET same key
    C-->>S: HIT snapshot rev10
    S-->>U: snapshot rev10, skip partner API
~~~

This diagram shows **cache-aside read-through logic**, not a guarantee that every response element is cacheable. Real flows must also authenticate callers, classify upstream errors, enforce freshness policies, and bound concurrency.

### 1.2. Learning outcomes

1. Identify which external service responses are **cacheable**, uncacheable, or cacheable only within conditional windows.
2. Design keys covering **partner, endpoint/API version, tenant, permissions, locale, market, currency, and parameters** whenever they alter results.
3. Choose TTL, freshness, invalidation, `ETag`/`Last-Modified`, and stale fallbacks matching contracts.
4. Implement in Spring Boot using **Spring Cache, Caffeine, and Redis** without confusing HTTP client caches with ORM caches.
5. Distinguish upstream `200`, `304`, `404`, `401/403`, `429`, `5xx`, timeouts, and cache errors.
6. Curb **cache stampedes**, allocate request quotas, prevent stale fills, and block old loaders.
7. Design metrics, tests, and runbooks for slow vendors, schema changes, rate limits, and outages.
8. Evaluate savings using **upstream calls, quota, latency, error rates, memory, and freshness**, not just hit rates.

## 2. Classify Data Before Deciding to Cache

**There is no universal good TTL for all external endpoints.** Two fields inside the same response may require different policies.

| Data type | Cacheable? | Freshness considerations | Typical sensible decision |
| --- | --- | --- | --- |
| Country codes, reference catalogs | Usually yes | Changes rarely, versioned | Long TTL with invalidation/refresh |
| Public product name/description | Usually yes | Finite update delay acceptable | Tens of seconds/minutes TTL per contract |
| Normalized address suggestions | Conditional | Depends on input and provider license | Canonical key, TTL, and PII protection |
| Display-only FX rates | Conditional | Snapshot timestamp must be explicit | Cache with `asOf`; never default for settlement |
| Route-based shipping quotes | Conditional | Depends on time, weight, account/contract | Full-dimension key, short TTL, or dedicated quote ID |
| Display-only inventory | Conditional | Stale tolerable for display only | Never treat cache as final stock confirmation |
| Inventory reservation/ordering | Usually no at commit step | Requires reservation/atomic validation | Call authoritative API |
| Granted/revoked access rights | Very restricted | May need immediate effect | Fail closed or re-verify source |
| Payment authorization/status | Very restricted | Cannot infer from stale snapshots | Follow payment protocol/authoritative source |
| PII/personal profiles | Only when permitted | Consent, retention, user isolation | Encryption, access controls, TTL/deletion limits |

Timeframes here are **illustrative guidance**, not fixed recommendations. Derive limits from business needs, security rules, vendor contracts, and actual data behavior.

### 2.1. Freshness contracts instead of guessing TTLs

Example for product descriptions:

~~~text
Authoritative source: Partner Catalog API.
Cached data: public product card, revision, fetchedAt.
Max acceptable staleness: 60 seconds after upstream changes.
Update detection: webhook + fallback polling/TTL.
On upstream failure: serve stale up to 5 minutes for reference pages only.
On checkout page: never use stale inventory to commit orders.
~~~

This is strictly an **example contract**. Values like `60 seconds` and `5 minutes` require validation in your actual system, especially when webhooks can be lost and upstreams omit revisions. Without knowing when upstream mutated, you cannot strictly guarantee `staleness from upstream commit` solely via a fetch-time TTL.

### 2.2. Success responses are not always cacheable

`HTTP 200` may contain:

- `Cache-Control: no-store` headers or contractual storage prohibitions.
- Account-authenticated data valid only within that scope.
- Second-by-second changing data, cut-offs, or promo prices.
- A business error payload wrapped in `200` (e.g., `success=false`).
- Single-use pagination cursors/one-time tokens.

Thus **cacheability** depends on **payload semantics, auth scope, and upstream contracts**, not status codes alone. Parsing a response into a DTO does not automatically authorize storing it in Redis.

### 2.3. Respect contracts, storage rights, and retention limits

External APIs often restrict how you store responses, for how long, for what purpose, or require per-customer deletion. HTTP headers express freshness for **HTTP representations**, yet **do not override legal, licensing, or privacy terms** of the provider.

Clarify:

- Maximum allowed storage duration and permitted geographic regions?
- Allowed in shared/distributed caches or restricted per account?
- Must copies be purged upon customer request or access revocation?
- Does the provider prohibit caching specific endpoints or fields?
- Must PII, secrets, tokens, or signed URLs be stripped from payloads?
- Can backups, persistence, logs, and Redis snapshots inadvertently extend retention?

**Never treat `Cache-Control: public` or `200` status alone as permission to share partner data across all tenants.**

## 3. Designing Cache Keys from Upstream Call Semantics

### 3.1. A good key expresses “which requests may share the same output”

Consider a call:

~~~text
Partner: vendor-catalog
API revision: v2
Tenant/partner account: t17/partner-account-08
Product: SKU-42
Market: VN
Currency: VND
Locale: vi-VN
Projection: catalog-card
~~~

An explicit logical key:

~~~text
external:vendor-catalog:v2:
  tenant=t17:
  account=partner-account-08:
  item=SKU-42:
  market=VN:
  currency=VND:
  lang=vi-VN:
  view=catalog-card
~~~

In Redis, use a **single string key with clear namespace/schema version** and no line breaks. You may encode long keys with a stable hash—or obscure IDs to keep them out of logs—while still managing versions and collisions.

### 3.2. Which dimensions are mandatory in the key?

| Input/context | When to include in key | Risk if omitted |
| --- | --- | --- |
| Provider/vendor ID | When distinct sources share item IDs | Mixing two vendors’ data |
| API/schema version | When payloads/logic change | Deserialization errors or incompatible stale results |
| Trusted tenant/account | When upstream output or access depends on account | Leaking data/contracts across tenants |
| Product/resource ID | Looking up different resources | Returning the wrong object |
| Country/market/region | Catalogs/regulations/prices vary by region | Wrong prices or terms |
| Currency | Quotes/prices vary by currency | Wrong amounts or units |
| Locale | Names/descriptions vary by language | Wrong-language text |
| Customer tier/contract | Partner returns negotiated pricing | Exposing another account’s rates |
| Filter/sort/page/cursor | Search/list results | Wrong result set and ordering |
| Time bucket | Only when business semantics partition windows | Cache fragmentation or period drift |
| OAuth access token | **Never use raw tokens as keys** | Secret leak, cardinality, rotation invalidates cache |
| Request/trace ID | Never, unless it genuinely alters output | Nearly every request MISSes |

**Tenant ID must be verified identity**, never blindly pulled from unvalidated client headers. If a partner rotates tokens hourly while permissions and catalogs stay unchanged, keying on raw tokens leaks secrets and keeps the cache cold. Key on **stable auth scope/partner account identity** instead.

### 3.3. Canonicalize before building keys

If upstream treats `sku-42` and `SKU-42` identically per contract, normalize them. If SKUs are case-sensitive, **do not lowercase arbitrarily**.

Example query strings:

~~~text
?market=VN&lang=vi-VN&currency=VND
?currency=VND&lang=vi-VN&market=VN
~~~

represent the same semantic request if the provider treats parameters as order-independent. Keys should then sort attributes deterministically. However, **never reorder repeated query parameters** when the provider treats parameter order as meaningful.

Safety rules to confirm individually:

- Normalize Unicode/casing only for fields confirmed insensitive.
- Resolve default market, locale, and currency consistently before key generation.
- Distinguish `null`, empty strings, and defaults when upstream distinguishes them.
- Include endpoint/method/projection in namespaces to avoid collisions.
- Never concatenate unescaped segments that can contain delimiters.
- Never let a query parameter excluded from the key still reach upstream and alter output.
- Cap key lengths, payload sizes, and variant counts.

### 3.4. Keys are an API contract requiring tests

Suppose two tenants query `SKU-42` yet receive contracted prices:

~~~text
t17 / SKU-42 -> 129,000 VND
t18 / SKU-42 -> 115,000 VND
~~~

Keying only on `SKU-42` **leaks pricing across tenants**. Conversely, generating keys from `traceId` yields ~0% hit rates. A sound key balances **accurate sharing scope, stability across equivalent calls, and bounded variant counts**.

### 3.5. Keep raw sensitive data out of keys and logs

Cache keys and metadata regularly show up in logs, traces, Redis monitors, and memory dumps. Never embed access tokens, API secrets, emails, home addresses, phones, payment cards, or raw identity documents in keys. When sensitive differentiation is required, use **opaque internal identifiers**, or keyed HMAC hashes with rotation/version strategies where suitable. Hashing never replaces access controls, encryption, and retention rules.

## 4. External-Service Caching Patterns

### 4.1. Cache-aside: explicit control over HIT/MISS/ERROR

~~~mermaid
flowchart TD
    A["Authenticated request"] --> K["Build canonical semantic key"]
    K --> C{"GET cache"}
    C -- Valid HIT --> H["Return snapshot matching scope/freshness"]
    C -- MISS --> U["Call external service within budget"]
    U --> S{"HTTP/upstream outcome"}
    S -- "200 + cacheable value" --> P["Guarded cache PUT + TTL"]
    P --> R["Return value"]
    S -- "Expected 404" --> N["Not found / optional negative marker"]
    S -- "401/403, 429, 5xx, timeout" --> F["Classify error/fallback per policy"]
    C -- Cache ERROR --> E["Circuit breaker/bounded fallback or fail"]
~~~

Cache-aside gives the service explicit control over keys, TTLs, and errors. Still, you must guard concurrent MISSes, failed cache writes, and upstream revision changes.

### 4.2. Local Caffeine, shared Redis, and two-tier

| Topology | Benefits | Risks and usage notes |
| --- | --- | --- |
| Local Caffeine per JVM | Fast GET, zero network RTT | Every JVM fetches from vendor independently; cross-node invalidation is hard |
| Shared Redis across JVMs | Reduces duplicate upstream calls across processes, pooled capacity | Redis RTT/availability, serialization, and consistency |
| Caffeine L1 + Redis L2 | Cuts Redis GET RTT for hot keys | L1 goes stale if JVM misses invalidations |
| Dedicated external-response cache | Isolated keys/TTLs/quotas per vendor | Extra component and operational cost |
| HTTP CDN/proxy cache | Cuts origin hits for public responses | Depends on `Cache-Control`/`Vary`/`Authorization` and vendor rules |

With **20 JVMs**, local Caffeine does not prevent one cache MISS from triggering 20 vendor calls across the fleet. Shared Redis cuts duplicate cold loads once warm, yet **does not provide distributed single-flight** for concurrent same-key requests by default.

### 4.3. Do not mix critical state into Redis cache eviction policies

External API caches are **reconstructable**: if an entry is evicted, refetch it. Redis storing locks, idempotency tokens, or job states carries a different contract. Never let `allkeys-lru` evict critical state markers just to keep an external-response cache from hitting OOM. Separate roles, instances, or quotas properly.

### 4.4. Read-through, refresh-ahead, and stale-while-revalidate

- **Read-through:** the cache adapter invokes the loader on MISS, sharing stampede and failure path risks.
- **Cache-aside:** the service coordinates lookups and upstream calls explicitly.
- **Refresh-ahead:** proactively refreshes hot keys before TTL expiry; must bound upstream quotas and in-flight calls.
- **Stale-while-revalidate:** serves stale snapshots within an accepted stale window while refreshing asynchronously; unsuitable for sensitive decisions.
- **Stale-if-error:** serves stale snapshots when upstream fails, only if contracts/licenses permit and within a maximum staleness cap.

Choose patterns based on business correctness, not shortest framework boilerplate.

## 5. Spring Boot Example: Caching GET Results from a Partner Catalog API

This example shows a Spring Boot app using **RestClient + Spring Cache**, caching only a public catalog DTO **scoped to the authorized partner account**. Assumed partner endpoint:

~~~http
GET /v2/catalog/items/SKU-42?market=VN&locale=vi-VN&currency=VND
Authorization: Bearer <token-for-partner-account>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "item-SKU-42-r10"

{
  "sku": "SKU-42",
  "name": "Keyboard",
  "currency": "VND",
  "priceMinorUnits": 129000,
  "revision": 10
}
~~~

**Learning assumptions:** the provider permits caching this response for up to 30 seconds; every tenant/account has separated keys; price is **display-only**, never used as authoritative checkout pricing. Classes/headers here are illustrative and must match your real provider contract.

### 5.1. DTO and request-scope descriptor

~~~java
public record PartnerCard(
    String sku,
    String name,
    String currency,
    long priceMinorUnits,
    long revision
) {}
~~~

~~~java
public record CatalogLookup(
    String tenantId,
    String partnerAccountId,
    String sku,
    String market,
    String locale,
    String currency
) {
    public String cacheKey() {
        // Readable format for teaching. Production must validate
        // and encode each component to avoid delimiter collisions.
        return "acct=" + partnerAccountId
            + ":tenant=" + tenantId
            + ":sku=" + sku
            + ":market=" + market
            + ":lang=" + locale
            + ":ccy=" + currency;
    }
}
~~~

**Never let clients supply `tenantId` or `partnerAccountId`** to fetch another account’s data. An authenticated boundary (controller/facade) must build `CatalogLookup` from verified security context/contracts and normalize values before calling the cacheable service. `cacheKey()` illustrates structure only; if inputs can include `:` or `=`, encode each segment, use typed immutable keys, or apply keyed hashes. Keep raw tokens/PII out of keys.

### 5.2. HTTP client dedicated to calling the partner

~~~java
@Component
public class PartnerCatalogClient {
    private final RestClient restClient;
    private final PartnerCredentialProvider credentials;

    public PartnerCatalogClient(
            RestClient.Builder builder,
            PartnerCredentialProvider credentials) {
        this.restClient = builder
            .baseUrl("https://partner.example.test")
            .build();
        this.credentials = credentials;
    }

    public PartnerCard fetch(CatalogLookup lookup) {
        PartnerCard card = restClient.get()
            .uri(uri -> uri
                .path("/v2/catalog/items/{sku}")
                .queryParam("market", lookup.market())
                .queryParam("locale", lookup.locale())
                .queryParam("currency", lookup.currency())
                .build(lookup.sku()))
            .headers(h -> h.setBearerAuth(
                credentials.tokenFor(lookup.partnerAccountId())))
            .retrieve()
            .body(PartnerCard.class);

        if (card == null) {
            throw new InvalidPartnerResponseException(
                "Missing partner payload");
        }

        return card;
    }
}
~~~

`PartnerCredentialProvider` and `InvalidPartnerResponseException` are **application-defined** components. This snippet omits imports, error mapping, timeouts, connection/TLS policies, and log redaction. `RestClient` depends on Spring Framework version; do not assume identical APIs across all Spring Boot releases.

The client must map `404`, `401/403`, `429`, `5xx`, and I/O errors into distinct domain failures, **never collapsing all exceptions to `null`**. Connections must have strict deadlines/timeouts so HTTP calls never hang indefinitely. The URL domain is illustrative; never let client inputs choose arbitrary outbound hosts (SSRF).

### 5.3. Cacheable service storing only valid successes

~~~java
@Service
public class PartnerCatalogService {
    private final PartnerCatalogClient client;

    public PartnerCatalogService(PartnerCatalogClient client) {
        this.client = client;
    }

    @Cacheable(
        cacheManager = "externalCacheManager",
        cacheNames = "partnerCatalog",
        key = "#p0.cacheKey()",
        unless = "#result == null"
    )
    public PartnerCard getCard(CatalogLookup lookup) {
        return client.fetch(lookup);
    }
}
~~~

When invoked through a **Spring bean proxy**:

~~~text
getCard(t17/account08/SKU42/VN/vi-VN/VND)
  -> key normalized
  -> Redis/Caffeine GET
  -> HIT: return PartnerCard, skip partner call
  -> MISS: call PartnerCatalogClient.fetch()
  -> 200 with valid body: put PartnerCard with TTL and return
  -> exception: no successful value stored
~~~

Notes:

- `@Cacheable` has no per-result TTL attribute by default; TTL is configured on the cache manager/provider.
- `unless="#result == null"` skips caching null results; **it does not implement negative caching**.
- `@Cacheable` HITs skip executing `getCard`’s body; enforce authorization and scoping outside the cached call.
- Calling `this.getCard(...)` inside the same bean **bypasses proxies** under default Spring proxy mode.
- Never share a single cache name across incompatible DTOs from different partners.
- Display-pricing services still require an authoritative **checkout/price confirmation** path.

### 5.4. RedisCacheManager with explicit TTL and serializer

~~~java
@Configuration
@EnableCaching
public class ExternalCacheConfig {

    @Bean("externalCacheManager")
    RedisCacheManager externalCacheManager(
            RedisConnectionFactory connectionFactory) {

        RedisCacheConfiguration config =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofSeconds(30))
                .disableCachingNullValues()
                .computePrefixWith(
                    name -> "external:vendor-catalog:v2:" + name + "::")
                .serializeValuesWith(
                    RedisSerializationContext.SerializationPair
                        .fromSerializer(
                            new Jackson2JsonRedisSerializer<>(
                                PartnerCard.class)));

        return RedisCacheManager.builder(connectionFactory)
            .withInitialCacheConfigurations(
                Map.of("partnerCatalog", config))
            .disableCreateOnMissingCache()
            .build();
    }
}
~~~

Examples require imports, Redis connection configuration, TLS/auth/secret handling, and serializer checks matching your Spring Data Redis version. `Jackson2JsonRedisSerializer<PartnerCard>` suits regions holding `PartnerCard` only; never apply it blindly across heterogeneous DTOs. Namespace `v2` isolates schemas at the cost of a cold cache on rollout.

**A 30-second Redis TTL does not mean the vendor guarantees responses stay valid for 30 seconds.** TTL measures entry age since write; the partner might update data at second 1. Tighter freshness contracts require invalidation/revisions/conditional reads.

### 5.5. Using local Caffeine instead of Redis

~~~java
CaffeineCacheManager manager =
    new CaffeineCacheManager("partnerCatalog");

manager.setCaffeine(Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .recordStats());
~~~

Fast for single-JVM setups or non-shared public data. Across multiple JVMs, each instance keeps its own cache, causing redundant vendor calls on misses. `maximumSize` caps **entry count**, not heap bytes; large payloads need `maximumWeight`/weighers and JVM GC monitoring.

### 5.6. Why RestClient is not Spring Cache

`RestClient` sends and receives HTTP, whereas `@Cacheable` caches **Java method results**. Vendors may send `Cache-Control`/`ETag` headers, yet **annotations do not parse HTTP headers to adjust TTLs or perform conditional GETs**.

To respect per-response `Cache-Control: max-age` or revalidate with `ETag`, build a response-metadata-aware cache adapter or use a supported HTTP client cache; `RedisCacheManager.entryTtl` above applies a static TTL only.

## 6. HTTP Status and Domain Outcomes: What to Cache vs. Skip

### 6.1. Decision matrix

| Upstream outcome | Cache? | Recommended behavior |
| --- | --- | --- |
| `200 OK` + valid body | Yes if contract allows | Store normalized immutable snapshot with appropriate TTL |
| `204 No Content` | Semantics-dependent | Never blindly equate with `NOT_FOUND` |
| `304 Not Modified` | Refresh metadata on **existing copy** | Never create a new empty entry |
| `404 Not Found` | **Conditional** negative caching | Short scoped marker; invalidate when resource appears |
| `400 Bad Request` | Usually no | Fix input/validation; not cacheable data |
| `401 Unauthorized` | No | Refresh/rotate credentials per policy; verify scope |
| `403 Forbidden` | No | Fail on access rights; never cache denial as global not-found |
| `408/timeout` | Never cache error as value | Bounded retry or permitted stale-if-error |
| `429 Too Many Requests` | Never cache as product | Honor rate budget and `Retry-After` |
| `5xx` / gateway error | No | Circuit breaker/backoff/conditional fallback |
| Body fails schema | No | Report decoder/contract error; never store corrupt objects |
| Business error inside `200` | Depends on business code | Validate contents; never equate all `200`s with success |

Never **collapse client errors, vendor failures, and cache MISSes** into a single `null`. Never turn a `403` into “product not found” inside a cache shared across accounts.

### 6.2. Negative caching for 404

Suppose a non-existent SKU receives 3,000 requests/second. Without a negative marker, every request hits the vendor. You may cache **NOT_FOUND** briefly if:

- `404` genuinely means the resource does not exist, not “permission denied”.
- Keys are separated by tenant/account/market/locale when upstream `404` depends on them.
- Invalidation triggers when partners add products or sync catalogs.
- TTL is short relative to creation frequency and contracts.
- Transient `404`s caused by eventual consistency upstream are not mistaken for permanent absence.

Domain value model:

~~~java
public sealed interface PartnerLookupOutcome
    permits Found, NotFound {}

public record Found(PartnerCard card, Instant fetchedAt)
    implements PartnerLookupOutcome {}

public record NotFound(Instant checkedAt)
    implements PartnerLookupOutcome {}
~~~

A `NotFound` marker should have a **dedicated cache name/TTL** separate from `Found` when policies differ. Two separate cache/adapter paths keep behavior easy to verify. `@Cacheable` does not cache exceptions by default; to negative-cache, convert **only qualifying 404s** into domain markers under explicit policy—never catch arbitrary exceptions into `NotFound`.

### 6.3. 429 and Retry-After are throttling signals, not product data

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 10
~~~

`Retry-After` can be a delay in seconds or an HTTP date. It is an **upstream hint on when to retry**, not a catalog entry’s TTL. On receiving 429:

- Throttle outbound concurrency/rate and honor `Retry-After` per policy.
- Never let hundreds of threads retry at once; prevent thundering herds.
- Track quotas per credential/partner account if the provider enforces quotas that way.
- If an allowed stale snapshot exists, prefer fallback over hammering the vendor.
- Without a valid snapshot, fail or return a clear domain error—never fabricate a `200`.
- Distinguish vendor `429`s from your own API rate-limiting end users.

### 6.4. 401/403 errors can also invalidate stale cached data

If a partner account just lost access, **earlier snapshots may still sit in Redis**. Scoping cache keys by account ID is necessary yet insufficient: the read path must check current access and revocation policies. For immediate revocation requirements, use fail-closed/bypass/authorization versioning and prompt invalidation—never serve stale data just because TTL remains.

## 7. TTL, Upstream Cache-Control, and Multi-Tier Freshness

### 7.1. Internal TTL is not absolute freshness

Suppose:

~~~text
T0: Partner renames item from rev10 to rev11
T1: Application still holds rev10 in cache with 25s TTL remaining
T2: API GET returns HIT rev10
~~~

Even with a 30-second TTL, responses can be stale immediately after an upstream change. If a partner supports only 5-minute polling, you cannot promise 10-second update detection without another signal or version mechanism.

Set **two separate bounds**:

1. **Freshness budget:** how old business data is allowed to be.
2. **Cache residency/retention:** how long RAM/Redis may retain entries per rights, cost, and licensing.

Entries may be **retained longer** than they are **fresh** when safe revalidation or stale-if-error policies exist, provided this behavior is explicitly designed.

### 7.2. Should you take the minimum of all limits?

A conservative rule when vendor metadata is reliable and caching is permitted:

~~~text
effective_fresh_ttl =
    min(
       business_freshness_budget,
       vendor_cacheable_freshness_remaining,
       internal_operational_cap
    )
~~~

Apply only when those limits share semantics and no stricter policy overrides them. For instance, `Cache-Control: no-store` or contractual storage bans are not an optional `TTL=0`: **do not store at all**. For authenticated responses, obey account-level cacheability rules.

Upstream HTTP `Age`, `Date`, and network transit delays affect **remaining freshness**; never reset `max-age=60` when receiving an already 55-second-old cached representation and store it for another 60 seconds.

### 7.3. Per-data-type TTLs and per-result metadata

| Cache | Contents | Illustrative TTL | Rationale |
| --- | --- | --- | --- |
| `partner-catalog-card` | Name, category, description | 30–120 seconds | Read-heavy, moderately stable |
| `partner-quote` | Account/route-specific quote | 5–15 seconds | Prices expire quickly |
| `partner-not-found` | Verified 404 | 2–10 seconds | Avoid blocking newly created resources long |
| `partner-reference` | Region codes/rarely changing data | Minutes/hours | Versioned/refresh contract |
| `partner-inventory` | Display-only snapshot | Very short or uncached | Checkout still confirms at source |

**Numbers are illustrative**, not production defaults. When TTL depends on per-response `quoteExpiresAt` or `validUntil` fields, fixed region-wide manager TTLs fall short; use provider per-entry expiry APIs or validate expiry in the adapter before returning.

### 7.4. Never extend TTL infinitely on HITs

Local `expireAfterAccess` can keep a hot entry alive forever under steady traffic. Whenever business rules limit age from fetch time, `expireAfterAccess` **must not be the sole freshness bound**. Enforce absolute expiry/version checks, optionally paired with access eviction to prune cold keys.

### 7.5. Jitter and synchronized expirations

Preloading 100,000 products with an identical 60-second TTL makes them expire together, creating a vendor call spike. Add **bounded TTL jitter within the freshness contract**, stagger refresh jobs, and prewarm hot keys only—never push TTLs past permitted bounds just to smooth bursts.

Per-key TTL jitter is an **operational mechanism**, distinct from choosing the business TTL for a data class. Never let jitter stretch a quote’s `validUntil` past expiry.

### 7.6. Freshness also depends on upstream/downstream layers

~~~text
Vendor -> Redis L2 -> Caffeine L1 -> HTTP CDN -> Browser
~~~

A 30s Redis TTL means little if CDN `s-maxage=120` caches longer, or if Caffeine L1 stays warm after Redis L2 deletes. Map dependencies and invalidation across **every tier**, rather than assuming overall staleness equals the shortest single TTL.

## 8. HTTP ETag, Last-Modified, and Upstream Conditional GETs

### 8.1. Benefits of conditional GET

Many APIs support validators:

~~~http
GET /v2/catalog/items/SKU-42 HTTP/1.1
If-None-Match: "item-SKU-42-r10"
~~~

When the selected representation is unchanged:

~~~http
HTTP/1.1 304 Not Modified
ETag: "item-SKU-42-r10"
Cache-Control: max-age=60
~~~

The app retains the **cached body** and updates metadata/freshness per HTTP semantics, saving bandwidth and JSON parsing. Remember **a 304 is still a vendor call**, often counting against request quotas, billing, and network latency; it saves payload bytes and sometimes source compute.

### 8.2. Entries must store payload and validator in the same scope

~~~text
cache entry:
    identity: partner + account + sku + market + locale + currency
    payload: PartnerCard rev10
    etag: "item-SKU-42-r10"
    fetchedAt: ...
    freshUntil: ...
    staleUntil: ...
    sourceSchemaVersion: v2
~~~

Send `If-None-Match` only when the validator belongs to the **exact same resource/representation variant**; never send a Vietnamese ETag for an English request or another account’s token. `Vary` and HTTP content negotiation (`Accept`/`Accept-Language`) affect validators.

### 8.3. 304 is not NOT_FOUND or an empty response

Upon receiving `304`, the client needs an intact stored payload to reuse. If the cache entry was evicted, invalidated, or dropped, `304` **must not become an empty `PartnerCard`**. Issue a bounded unconditional fetch or fail explicitly per policy.

Never cache a `null`/empty body or reset TTL on a bodyless 304. New cache metadata must apply to the **matching entry** without racing newer updates.

### 8.4. ETags can vary by format or encoding

If a vendor serves distinct payloads by locale, market, scope, API version, or `Content-Encoding`, strong ETags must align with representation bytes per HTTP semantics. Never assume `revision=10` alone acts as a valid strong ETag across all JSON/compressed variants.

`Last-Modified`/`If-Modified-Since` works when provided, though resolution limits apply and it still must match the exact representation. ETag is typically cleaner when reliable version identifiers exist.

### 8.5. When does conditional refresh pay off?

For large, slowly changing payloads, `304` saves bandwidth. If API quotas bill **per request**, frequent revalidation still drains quotas. Measure `200/304` ratios, egress bytes, latency, quota consumption, and source change rates before setting refresh cadences.

## 9. Preventing Cache Stampedes and Respecting Partner Quotas

### 9.1. Shared caches do not automatically coalesce fleet-wide loaders

Suppose Redis just evicted hot key `partner:SKU-42`:

~~~mermaid
sequenceDiagram
    participant A as JVM A
    participant B as JVM B
    participant C as Shared Redis
    participant P as Partner API
    A->>C: GET SKU42
    B->>C: GET SKU42
    C-->>A: MISS
    C-->>B: MISS
    A->>P: GET SKU42
    B->>P: GET SKU42
    P-->>A: 200 rev10
    P-->>B: 200 rev10
    A->>C: PUT rev10
    B->>C: PUT rev10
~~~

Even though both JVMs share **the same Redis**, both still call the partner. When 1,000 requests miss the same key together, a **cache stampede** occurs. Against quota-limited services, a miss wave triggers `429`s, and retries amplify vendor load further.

### 9.2. Per-key single-flight inside a JVM

Coalesce loaders handling the same cache key in one process:

~~~text
inFlightLoads: Map<CanonicalKey, Future<Result>>

onMiss(key):
    if existing future for key:
        await existing future within caller deadline
    else:
        create one future that calls partner
        all concurrent callers wait on same future
        remove entry on completion/failure
~~~

This is pseudocode. Handle cancellations, timeouts, failed futures, map memory bounds, and per-caller error semantics. Caffeine `Cache.get(key, mappingFunction)` performs atomic per-key computation inside **one JVM**. Spring `@Cacheable(sync=true)` depends on provider support; **it does not create distributed locks across JVMs**.

### 9.3. Conditional distributed loader coordination

When many JVMs share one vendor account and hot keys, add load coordination:

~~~text
1. Cache MISS in JVM A.
2. A acquires load lease with owner token.
3. JVM B sees active loader:
   waits within deadline, serves permitted stale, or returns controlled error.
4. A calls vendor and obtains revision/fetchedAt.
5. A PUTs only if generation and load lease remain valid.
6. A publishes result/releases lease matching owner.
~~~

In Redis, lease acquisition can use `SET key token NX PX ...`, **never `SETNX` paired with unconditional delete**. Release must verify the owner token; leases expiring mid-call allow B to start another loader. **Fencing or revision-aware guarded puts** are required if stalled loaders could overwrite newer data. Never confuse Redis locks with ACID transactions across vendor, Redis, and DB.

### 9.4. Single-flight does not bound distinct keys

If **10,000 distinct SKUs** miss together, one loader per key still fires 10,000 outbound calls. You need **global/tenant/vendor quotas**:

| Mechanism | What it bounds | What to avoid |
| --- | --- | --- |
| Semaphore/bulkhead | In-flight outbound requests | Unbounded queues ruining p99 |
| Token bucket/rate limiter | Request rate per API key/tenant | Per-JVM limits ignoring fleet-wide sum across 20 JVMs |
| Bounded queue | Waiting requests | Holding hundreds of thousands of futures in heap |
| Deadline/timeout | Total wait time per request | Per-retry timeouts exceeding API deadline |
| Retry budget | Total extra call attempts | Retry storms during vendor outages |
| Circuit breaker | Cuts calls during vendor downtime | Permanently tripped breakers blocking recovery |
| Early refresh budget | Refilling hot keys before expiry | Prewarming cold keys unnecessarily, burning quota |

When vendors enforce quotas **per partner account**, coordinate budgets across all JVMs sharing that account. A 100 RPS/JVM cap across 20 JVMs **is not** a 100 RPS account cap.

### 9.5. Retries and 429 must work together

Suppose the vendor returns:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
~~~

Never retry immediately in parallel. Feed the signal into your per-account outbound throttle, apply jittered backoff, bound retries, and respect request deadlines. Safe/idempotent `GET`s may retry **if budget remains**. Non-idempotent `POST` reservations/charges must never auto-retry without explicit idempotency contracts and transaction status checks.

### 9.6. Bound both prewarming and background refreshes

Prewarming cold keys wastes quota before user traffic arrives. Prioritize early refreshes for:

- Keys with high request rates and expensive source latency.
- Entries near freshness expiry with active demand.
- Keys free of pending revocation/retention purges.
- Refresh jobs using a quota budget separate from live user traffic.
- Deduplication against on-demand loaders.
- Cancellation when namespace/schema/generation shifts.

Never stretch TTLs indefinitely just to save quota; uphold freshness and licensing rules.

## 10. Timeouts, Circuit Breakers, and Graceful Degradation

### 10.1. Separate three failure sources

~~~text
Application calls GET:
  (A) Redis cache ERROR          -> unknown whether key holds an entry
  (B) Redis cache MISS           -> no valid entry exists
  (C) Partner API ERROR          -> upstream timed out, 429, 5xx...
~~~

Never merge all three into `null`. If Redis fails and every request immediately goes outbound, a Redis outage turns into a **vendor rate-limit storm**.

### 10.2. Define policies by criticality

| Data/operation | Vendor fails, stale snapshot exists | Vendor fails, no snapshot |
| --- | --- | --- |
| Reference product description | Serve stale within published bounds | Clear error/placeholder; never fabricate data |
| Non-binding address hint | Closest permitted hint if allowed | Let user enter manually if UX allows |
| Reference shipping estimate | Show estimate with timestamp | Show unavailable; do not commit price |
| Checkout price | Never use snapshots violating contract | Fail or require authoritative quote |
| Reservation inventory | Never use stale for commitment | Return error or bounded re-check |
| Revoked access rights | Never serve stale unverified | Fail closed |
| Contractually non-storable data | Never serve stale | Follow provider/contract failure rules |

If falling back to a **secondary provider**, never assume identical coverage, currencies, coordinates, rounding, or legal semantics. Map domains/quality explicitly and note provenance.

### 10.3. Stale-if-error requires an absolute age cap

A cache entry can carry:

~~~java
public record CachedPartnerValue<T>(
    T value,
    String sourceRevision,
    Instant fetchedAt,
    Instant freshUntil,
    Instant staleUntil,
    String partnerAccountScope
) {}
~~~

Read policy:

~~~text
If now <= freshUntil:
    use value if scope/authorization valid.
If freshUntil < now <= staleUntil:
    use only via stale-while-revalidate or stale-if-error
    when endpoint permits, within refresh budget.
If now > staleUntil:
    do not serve, even if Redis key still exists.
If upstream returned 401/403/revocation:
    do not apply stale fallback unless security contract explicitly permits.
~~~

This is pseudocode; production needs a **trusted clock**, skew handling across JVMs/regions, and explicit `now==boundary` rules. If the cache evicts entries right at `freshUntil`, no payload survives for stale-if-error; store entries through the **stale window** when retention and licensing permit.

### 10.4. Circuit breakers do not decide correctness

Circuit breakers trip outbound vendor calls when errors spike, protecting thread pools and quotas. Yet breakers **do not grant permission to serve stale data**, detect revoked tokens, or bypass business expiry. Open-breaker branches must still obey domain fallback policies.

### 10.5. End-to-end deadlines instead of piecemeal timeouts

Suppose an API caller has a 250 ms budget:

~~~text
request budget = 250 ms
  cache GET max     = 15 ms
  partner HTTP call = 120 ms
  retry budget      = 0 or one brief retry if time remains
  decode + response = remainder
~~~

Numbers are illustrative. Never configure a 500 ms Redis timeout, 1s vendor timeout, and 3 retries and expect p99 below 250 ms. Propagate deadlines across queues, locks, retries, breakers, and HTTP clients; when budget runs out, start no new attempts.

### 10.6. Cache PUT failures differ from vendor GET failures

~~~text
Cache MISS
  -> Vendor GET 200, valid snapshot received
  -> Redis PUT hits OOM/timeout
~~~

When Redis is strictly a performance cache, **return the valid vendor snapshot** and record the write failure, keeping subsequent misses bounded. When Redis holds required operational state like locks/idempotency, never ignore write failures on mandatory business operations.

**Never swallow cache EVICT errors after revocations/updates:** stale snapshots may remain live across JVMs. Use durable invalidation retries/replays or force read paths to revalidate.

## 11. Invalidation, Webhooks, Polling, and Partner Stale-Fill

### 11.1. Who notifies you when a vendor changes data?

Unlike a local DB inside your own transactions, external sources mutate **without your direct knowledge**. Typical signals:

- Provider `ProductChanged(revision)` webhooks.
- Polling by `updatedSince`/`revision`/`cursor`.
- Conditional GET via `ETag`/`Last-Modified`.
- TTL expiration and on-demand refetch.
- Explicit user action forcing key refresh.
- Scheduled reconciliation when webhook delivery is unreliable.

Each signal carries distinct **cost, lag, and failure modes**. Webhooks arrive fast yet can be delayed, duplicated, reordered, or dropped; polling introduces interval latency and depends on filtering and stable pagination.

### 11.2. Verify webhooks before invalidating

Unauthenticated webhooks let attackers flood invalidations, causing stampedes or price spoofing. Enforce:

- Signature/HMAC verification or vendor-supported auth.
- Timestamp/replay window/event ID checks where supported.
- Binding vendor accounts/tenants to authorized resources.
- Schema/payload validation accepting only known event types.
- Event deduplication, idempotent handling, and retries.
- Rate limits on webhook endpoints and worker queues.
- Never log PII/secrets from payloads.

Never trust an unverified `productId` inside a webhook to wipe caches across arbitrary tenants.

### 11.3. Late webhooks must not overwrite newer versions

~~~text
T0: Cache holds PartnerCard revision 10
T1: Webhook rev12 arrives first; app invalidates/loads rev12
T2: Webhook rev11 arrives late
T3: Blindly running "set rev11" reverts cache to stale data
~~~

Idempotent design:

~~~text
if incomingRevision <= currentKnownRevision:
    ignore stale event
else:
    advance minimumRequiredRevision
    invalidate or schedule refresh for affected keys
~~~

Compare revisions only when the **provider defines trustworthy monotonic ordering per resource/account**. If vendors use random UUIDs or reset revisions on migrations, never sort lexicographically to judge age. Without trustworthy revisions, invalidation-only + conditional refetch/TTL/reconcile is safer than pushing webhook payloads directly into cache.

### 11.4. Stale-fill: an old loader writes after a valid invalidation

~~~mermaid
sequenceDiagram
    participant R as Reader JVM A
    participant V as Vendor API
    participant W as Webhook worker
    participant C as Redis Cache
    R->>C: GET SKU42 -> MISS
    R->>V: GET SKU42
    V-->>R: Snapshot rev10
    Note over R: Paused before cache PUT
    W->>C: Invalidate SKU42, require rev11
    R->>C: PUT rev10
    Note over C: rev10 resurrects if PUT is unguarded
~~~

Calling `cache.evict(key)` on webhooks does not guarantee subsequent reads stay clean: an already running fetch can put afterward.

Protections:

1. Maintain a **generation/epoch** or minimum required revision per key.
2. Loaders capture generation before calling the vendor.
3. When webhooks update resources, advance the generation/required revision.
4. Cache PUT succeeds only if generation **still matches** and loaded revision meets the watermark.
5. On rejected PUTs, the read path retries or returns stale/error per contract—never silently serving rev10.
6. Guarded Redis puts must execute **check + set atomically**; separate reads and SETs still race.

When Redis Lua scripts touch multiple keys on Cluster, keep related keys in **the same hash slot**, balancing hash tags to avoid hotspots. In local Caffeine, per-JVM locks/generations do not coordinate across other JVMs.

### 11.5. Polling and reconciliation when events drop

Scheduled reconciliation task:

~~~text
Every bounded interval:
    fetch vendor changes since checkpoint
    dedupe by vendor/account/resource/revision
    advance checkpoint after durable processing
    invalidate affected cache keys
    record lag, failures, retries
~~~

Never advance checkpoints before durable processing finishes, or crashes lose updates. When cursors expire or retention passes, run controlled full reconciliation/clearing—**never pretend to be caught up**.

### 11.6. Source updates originated by your own app

When calling a partner API to **write** data (e.g., updating a contact address), `202 Accepted` may mean changes are not applied yet. Never invalidate and immediately GET the stale copy as fresh. Understand the vendor’s async consistency model and use status polling, events, expected revisions, or write idempotency workflows.

Side-effecting `POST` reservations/payments are never candidates for “cache API results by request body”. Idempotency keys prevent **duplicate transaction execution**, unlike read-model TTL caching. Never swap transactional guarantees for best-effort result caches.

## 12. Security, Storage Rights, and Cached Entry Lifecycle

### 12.1. Account ID in the key is not enough when permissions change

Suppose `partner-account-08` holds rights to read contract-A pricing at `T0` and responses are cached for 10 minutes. At `T1`, the provider revokes access; at `T2`, the app can still HIT Redis and serve **unauthorized data**.

Design for:

- Checking caller permissions **before cache HITs** and validating upstream account data scope.
- Invalidating all scoped keys on revocation signals; consider authorization-version/generation tracking.
- Using short TTLs or skipping caching for sensitive data lacking reliable revocation channels.
- Never caching one account’s `403` as a shared NOT_FOUND across accounts.
- Failing closed when immediate revocation cannot be verified.

### 12.2. Classify sharing scopes

| Scope | Example | Cache decision |
| --- | --- | --- |
| Global public | Public country codes | Shared cache if license allows |
| Per vendor account | Partner-contracted prices | Isolate account in key and access checks |
| Per tenant | Organization-specific catalogs | Isolate tenant and business rules |
| Per user | Personal recommendations, PII | Avoid shared caches or tightly restrict |
| Per session/request | One-time quotes, signed URLs | Usually uncacheable |
| Per transaction | Payment authorizations | Never treat result caches as transaction/idempotency logs |

Never equate HTTP `GET` with publicness. GET requests carrying OAuth tokens vary by scope, quota, and privileges.

### 12.3. Minimize DTOs; never cache raw responses blindly

~~~json
{
  "sku": "SKU-42",
  "name": "Keyboard",
  "signedDownloadUrl": "https://files.example.test/?signature=secret",
  "customerEmail": "customer@example.test",
  "internalPartnerToken": "sensitive-value"
}
~~~

Keep only needed fields that are **permitted to be stored**. Signed URLs and tokens expire rapidly, and PII carries retention/deletion obligations; never dump whole `200` bodies into Redis out of convenience. When PII storage is permitted and necessary, enforce TLS, ACLs, encryption at rest, retention caps, audits, and cross-cache/backup deletion workflows.

Never log raw partner responses, `Authorization` headers, PII-bearing keys, or secrets in traces/metrics.

### 12.4. Never let user input dictate outbound URLs

Query parameters like `?partnerUrl=http://127.0.0.1/...` passed straight to HTTP clients create **SSRF** vulnerabilities. Lock vendor hosts via configured allowlists, validate DNS/egress/redirects, and never let client headers overwrite `Host` or `Authorization` and poison under-scoped caches.

### 12.5. Cache poisoning from missing dimensions

~~~text
Application cache key: product:SKU42
Vendor body depends on header: X-Market=VN or X-Market=US
App omits market from key.

First call US -> writes US price.
Next call VN  -> wrongly HITs US price.
~~~

Fix this by enumerating every input affecting representations, validating permitted values, and building **canonical semantic keys**. Do not blindly fold every header into keys: tokens/traces/cookies fragment caches and leak data.

### 12.6. Purges must account for all copies

A data deletion request can span:

- Redis L2 and Caffeine L1 across multiple JVMs.
- HTTP/CDN caches when serving public representations.
- Redis snapshots, persistence, backups, and DR copies.
- Event logs/dead-letter queues holding payloads.
- Prewarm jobs that could reload deleted records.
- List/result caches referencing the resource.

Plan delete propagation, tombstones/version watermarks, backup retention limits, and access controls. Deleting one Redis key **does not prove data vanished system-wide**.

## 13. Capacity, Observability, and Cost Math for External Calls

### 13.1. Measure end-to-end, not just cache HITs

| Group | Metrics | Objective |
| --- | --- | --- |
| Own API | request p50/p95/p99, errors, timeouts | Are users actually benefiting? |
| Cache | hit/miss/error by cache name and scope class | Separate cache errors from missing keys |
| Vendor HTTP client | requests/s, response codes, retries | Real reduction in outbound calls |
| Vendor RTT | connect/TTFB/total latency | Pinpoint network vs. source bottlenecks |
| Quota | remaining calls, `429`, `Retry-After`, account usage | Stay within rate limits |
| Cache stampede | in-flight loaders, duplicate source calls | Avoid duplicate MISS storms |
| Payload/region | bytes/entry, entry count, eviction/expiration | Stay inside RAM budgets |
| Redis | GET/SET latency, `used_memory`, `evicted_keys` | Is the cache backend healthy? |
| Caffeine | `estimatedSize`, hit rate, heap/GC | Is local RAM/GC reasonable? |
| Freshness | age-at-serve, revision mismatches | Prevent overly stale serving |
| Invalidation | webhook/CDC lag, polling checkpoints | Are updates arriving on time? |
| Fallback | stale-served, stale-age, fail-closed counts | Are outages masked by bad staleness? |
| Cost | chargeable calls, network bytes, cache infra | Net savings achieved? |

Never use `sku`, `userId`, raw cache keys, request IDs, or tokens as unbounded metric labels. Label by partner, endpoint template, outcome, response class, region, and bounded scope groups.

### 13.2. Example saved-call calculation

Suppose steady **500 requests/second** where previously each request called the vendor once; after caching at 90% HIT rate (ignoring retries, revalidation, and refreshes for the baseline):

~~~text
Baseline outbound calls/day:
    500 × 86,400 = 43,200,000

Cache MISS calls/sec:
    500 × (1 - 0.90) = 50

Cache MISS calls/day:
    50 × 86,400 = 4,320,000

Potential calls avoided/day:
    43,200,000 - 4,320,000 = 38,880,000
~~~

These are **hypothetical teaching numbers**, not real benchmarks. `304` responses may still count against quotas; prewarming, retries, multi-JVM duplicates, and refreshes add real calls.

With per-call fee `c` and extra Redis/cache/ops cost `M` per day:

~~~text
net_savings/day =
    (baseline_chargeable_calls - actual_chargeable_calls) × c
    - M
~~~

Pull **actual partner HTTP calls** from client metrics/billing rather than equating them to cache MISS counts. Pricing tiers, status-code billing, payload fees, and minimum commitments adjust real formulas.

### 13.3. RAM estimates must include metadata and overhead

~~~text
100,000 snapshots × 2 KiB average serialized payload
    = 200,000 KiB
    ≈ 195.3 MiB payload
~~~

Excludes Redis keys, metadata, allocator/fragmentation, replica buffers, and Java object overhead. p99 entry sizes can dwarf averages. Inspect `MEMORY USAGE` on sample Redis keys and profile live JVM heap/GC for Caffeine; never set Redis `maxmemory` equal to bare payload sum.

### 13.4. 98% HITs that are stale still fail

~~~text
Cache HIT: 98%
Average snapshot age: 30 minutes
Allowed freshness: max 60 seconds after upstream update
~~~

High hit rates never excuse broken freshness contracts. Conversely, slashing TTLs aggressively can trigger vendor `429`s and spike API p99. Evaluate latency, rate limits, data age, and correctness together in one test suite.

### 13.5. Measuring staleness when providers omit revisions

When providers give trustworthy revisions:

~~~text
servedRevision < minimumRequiredRevision
    -> stale violation when unpermitted
~~~

When providers **do not** publish update revisions/timestamps, `fetchedAt` records only **when you fetched**, not when source data last changed. Sample periodically to revalidate/poll within budgets and disclose measurement limits; never promise “5-second change detection” without an actual change signal.

### 13.6. High-priority operational alerts

- Rising `429`s, low remaining quota, or vendor calls exceeding budgets.
- Rising outbound retries, open circuit breakers, or upstream timeouts.
- Redis errors causing direct vendor fallback spikes.
- Stampedes from cold starts, duplicate loads, or purges.
- Webhook lag, polling checkpoint lag, or heavy event reordering.
- Cross-tenant cache scope mismatches (security incident).
- Caffeine heap/GC pressure or Redis eviction churn on hot keys.
- Policy-violating stale responses despite high hit rates.

Optimizing external API caches means **cutting calls and latency within correctness and quota budgets**, not chasing one hit-rate gauge.

## 14. Testing External API Caches: From Basic HITs to Multi-JVM Failures

### 14.1. Multi-level test strategy

| Level | Purpose | Limitation |
| --- | --- | --- |
| Canonical key unit tests | All body-affecting params keyed properly | Does not prove Spring proxy or Redis |
| Spring integration tests | `@Cacheable` HIT/MISS via bean, serializer, TTL | Does not prove multi-JVM or real vendor HTTP |
| HTTP mock-server tests | Status/headers/ETag, timeouts, `Retry-After`, decoding | Does not reflect live vendor latency/quotas |
| Redis/Testcontainers integration | Key prefixes, expiry, OOM/error handling, serialization | Does not prove production vendor behavior |
| Multi-process load/fault tests | Stampedes, shared cache, lost events, partitions | Needs controlled load generators and contracts |
| Staging/contract tests | Real API or sandbox, schemas, quotas, webhooks | Consumes quota/cost; requires authorization |

Never mock only `PartnerCatalogClient.fetch` and claim HTTP `429 Retry-After` handling works; test HTTP-layer behavior with a mock HTTP server or controlled sandbox.

### 14.2. Testing @Cacheable through the Spring proxy

Sample integration test (adjust for your Spring Framework version; `@MockitoBean` is available in versions supporting bean overrides):

~~~java
@SpringBootTest
class PartnerCatalogServiceCacheTest {

    @Autowired PartnerCatalogService service;
    @Autowired @Qualifier("externalCacheManager")
    CacheManager cacheManager;

    @MockitoBean
    PartnerCatalogClient client;

    @BeforeEach
    void reset() {
        Cache cache = cacheManager.getCache("partnerCatalog");
        if (cache == null) throw new AssertionError("Missing cache");
        cache.clear(); // Isolated test cache only.
    }

    @Test
    void repeatedLookupSkipsSecondUpstreamCall() {
        CatalogLookup request = new CatalogLookup(
            "t17", "account08", "SKU-42", "VN", "vi-VN", "VND");

        PartnerCard card = new PartnerCard(
            "SKU-42", "Keyboard", "VND", 129000L, 10L);

        Mockito.when(client.fetch(request)).thenReturn(card);

        assertEquals(card, service.getCard(request));
        assertEquals(card, service.getCard(request));

        Mockito.verify(client, Mockito.times(1))
            .fetch(request);
    }
}
~~~

Omits imports, test Spring configuration, and Redis test endpoint setup. Running `new PartnerCatalogService(client)` **bypasses the caching proxy**, causing two client calls even when annotations are right. Always isolate test cache regions/namespaces; **never run `cache.clear()` against production**.

### 14.3. Mandatory key isolation matrix

| Two calls | Reuse expected? | Reason |
| --- | --- | --- |
| Same account, SKU, market, locale, currency | Yes while snapshot fresh | Semantically identical requests |
| Different tenant, same SKU | No if access/value depends on tenant | Scope isolation |
| Different partner account | No | Separate pricing/quotas/contracts |
| Different market | No if catalog/pricing differs | Different business rules |
| Different currency | No when prices change | Avoid wrong monetary units |
| Different locale | No when descriptions localize | Avoid wrong language |
| Rotated OAuth token, same rights/account | Potentially yes | Token rotation does not change output |
| Changed permission revision | Must re-evaluate/invalidate | Account scope may have changed |
| Different raw inputs, same canonical meaning | Yes if vendor contract confirms | Safe fragmentation reduction |
| Output-affecting field omitted from key | **Test must FAIL to catch bug** | Cache poisoning risk |

Assert **upstream call counts and keys**, not just differing return values, and verify authorization cannot be bypassed on cache HITs.

### 14.4. Testing HTTP outcomes with a mock vendor

| HTTP scenario | Expected behavior |
| --- | --- |
| `200` + valid body | Parse DTO, put once, subsequent request hits |
| `200` with `success=false` body | Never cache as success if contract treats as error |
| `200` null/invalid schema | Never cache empty/corrupt payloads |
| Eligible `404` | Short-TTL negative marker in proper scope |
| Transient `404` from upstream lag | Avoid turning into permanent not-found |
| `401/403` | Never store auth denials as product data |
| `429 Retry-After` | Throttle retries per account, never put |
| `503`/timeout | Circuit breaker/policy fallback, bounded retries |
| `304` with valid ETag | Reuse stored body, refresh metadata |
| `304` when body was evicted | Bounded unconditional fetch or clear failure |
| ETag from wrong locale/account | Never reuse another variant’s cached body |
| `no-store` / license-prohibited response | Never store even on `200` |

HTTP client tests checking only status codes without inspecting cache contents and **outbound call counts** miss bugs like “caching `404` forever” or infinite retry loops.

### 14.5. Testing timeouts and quotas with virtual/simulated time

Verify:

1. Overall request deadlines still hold across Redis timeouts plus vendor retries.
2. `429 Retry-After` throttles new calls per account properly.
3. An OPEN circuit breaker does not break valid cache HITs if policy permits serving them.
4. Queues are bounded: when full, fail fast or fall back cleanly without piling requests in heap.
5. Retries apply jitter and never retry `401`/`403` endlessly.
6. Secondary providers preserve equivalent domain semantics if used as fallbacks.

Use virtual/injected clocks for limiters and breakers where supported; never rely on flaky `Thread.sleep` with millisecond assertions.

### 14.6. Controlled race test for stale-fill

~~~java
CountDownLatch oldLoaded = new CountDownLatch(1);
CountDownLatch allowPut = new CountDownLatch(1);

// Inside test adapter, not a built-in Spring Cache API:
long observedGeneration =
    cacheCoordinator.currentGeneration("account08", "SKU-42");

PartnerCard old =
    fakeVendor.loadSnapshot("SKU-42", 10L);

oldLoaded.countDown();

if (!allowPut.await(5, TimeUnit.SECONDS)) {
    throw new AssertionError("Timed out waiting for new revision");
}

boolean accepted = cacheCoordinator.putIfGenerationMatches(
    "account08", "SKU-42", observedGeneration, old);
~~~

The coordinating thread waits on `oldLoaded`, triggers webhook `rev11` to bump generation/required revision and invalidate, then runs `allowPut.countDown()`. Expect `accepted == false`, snapshot `rev10` never resurrects in shared Redis, and subsequent responses meet freshness SLOs.

**`cacheCoordinator` is an application-defined adapter, not a `RedisCacheManager` method.** In Redis, generation check + put must be atomic; distributed race tests need at least two processes to prove safety.

### 14.7. Testing missed webhooks and out-of-order events

~~~text
1. Cache rev10.
2. Pause JVM B's webhook consumer.
3. Vendor updates to rev11; event reaches A while B misses it.
4. Restore B.
5. B must not blindly serve L1 rev10 past freshness bounds.
6. Replay/clear/revision-check per design.

Next:
7. Deliver event rev12 before rev11.
8. Verify late rev11 does not overwrite rev12 snapshot.
9. Redeliver rev12 repeatedly; verify idempotency.
~~~

With Redis Pub/Sub, offline subscribers get no replay. Durable streams/brokers with checkpoints or reconnect clear/revalidate mechanisms belong in acceptance criteria, not “later” polish.

### 14.8. Real multi-JVM testing

Two threads in one Spring context cannot verify shared caching or distributed coordination. Run at least **two processes/JVMs** sharing test Redis and mock vendor:

~~~text
JVM A GET same SKU -> MISS -> partner request #1
JVM B GET same SKU -> Redis HIT -> partner count stays #1

When Redis key is evicted:
  A and B GET concurrently.
  Measure partner duplicate load count against budget.

Webhook rev11:
  B must not serve L1 rev10 past freshness bounds,
  even after A invalidated Redis L2.
~~~

Test Redis restarts, cache PUT OOM, vendor timeouts, 429 quotas, schema mismatches, transient DNS/TLS failures, and account revocations. Fault-inject strictly in authorized sandboxes/staging; **never run `FLUSHALL` or `CONFIG SET maxmemory` on shared/production Redis**.

### 14.9. Comparing configurations on the same workload

~~~text
A. No result caching (direct vendor calls).
B. Local Caffeine per JVM.
C. Shared Redis across JVMs with source limiters.
D. (Advanced) Caffeine L1 + Redis L2 with coherence gate.
~~~

Measure API p50/p95/p99, chargeable vendor calls, 429s/timeouts, Redis requests/RTT, Caffeine heap/GC, memory/evictions, stale serves, correctness, and total cost. Keep traffic mix, JVM count, quotas, and source latency constant across runs before attributing differences to caching.

## 15. Runbook: Diagnosing External API Caches When Latency, Quota, or Freshness Degrades

### 15.1. Confirm symptoms before changing TTL

Seeing `API p99 = 2 seconds` and rising vendor `429`s does not automatically call for a longer TTL. A Redis outage may be turning everything into MISSes, refresh jobs may be flooding calls, or a `requestId` inside keys may keep every lookup cold.

Collect within the **same time window**:

~~~text
API request rate, p95/p99, errors/timeouts
Cache HIT/MISS/ERROR by cache name and tier
Vendor outbound QPS per account, 200/304/404/429/5xx
Retry attempts, Retry-After, rate-limit remaining
In-flight outbound loaders, queue depth, breaker state
Redis used_memory, evicted_keys, GET/SET errors
Webhook/polling lag, served snapshot age, revision mismatches
Cache key cardinality by normalized request dimensions
~~~

Never blame “slow vendor” when threads are stalled on connection pools or client retry loops inside the JVM.

### 15.2. Triage decision tree

~~~mermaid
flowchart TD
    A["Slow API, many 429s or stale data"] --> B{"Cache lookup HIT/MISS/ERROR?"}
    B -- ERROR --> C["Redis connectivity, timeouts, pools, fallback budget"]
    B -- High MISS --> D{"Key/TTL/eviction or invalidation?"}
    D --> E["Key canonicalization, hot set, memory, preloading"]
    B -- HIT yet stale --> F["Freshness/authorization/version/revocation"]
    F --> G["Webhook lag, stale-fill, provider contract, L1/CDN"]
    C --> H{"Are vendor outbound calls rising?"}
    E --> H
    H -- Yes --> I["Per-account limiter, single-flight, breaker, jitter"]
    H -- No --> J["Trace HTTP client, codecs, queues, source latency"]
    G --> K["Bypass/fail closed or invalidation and version guards"]
~~~

This tree merely **prioritizes hypotheses**; cache misses, vendor timeouts, and stale data often overlap.

### 15.3. When the vendor returns widespread 429s

Prioritize:

1. Lower outbound concurrency/rate per quota/credential; pause non-essential prewarming.
2. Honor `Retry-After` and cap retry budgets; eliminate retry storms.
3. Leverage verified valid shared cache hits to suppress outbound calls.
4. Single-flight hot keys while still bounding total **distinct keys** loading concurrently.
5. Without fresh snapshots, serve approved fallbacks or fail per contract—never extend stale prices/authorizations.
6. Verify actual chargeable requests, 429s, p99, and remaining vendor quota post-change.

**Never increase TTLs on checkout prices or permission states** merely to suppress 429s.

### 15.4. When HITs are high yet users see wrong prices or data

Check in order:

- Do cache keys omit tenant, account, market, currency, locale, or permission scope?
- Did the vendor change schema, calculation rules, or licensing without a namespace bump?
- Is the app serving quotes past `validUntil`?
- Are webhooks dropped, reordered, or backed up?
- Did an old loader put after invalidation?
- Are Caffeine L1 or HTTP CDNs holding stale entries after Redis DEL?
- Was an account revoked while authorization sits only inside a `@Cacheable` HIT method?
- Does the source actually supply reliable revisions/`updatedAt`?

When suspecting cross-tenant leaks or revoked permissions still succeeding, prioritize **stopping bad responses** and security triage over latency optimization.

### 15.5. When Redis runs out of memory or cache PUTs fail

- Rising `evicted_keys`: working set exceeds Redis memory budget or preloading is too aggressive.
- Rising `expired_keys`: normal TTL expiry, distinct from RAM eviction.
- Redis `SET -OOM`: cache writes fail while existing GETs may still HIT.
- Redis process `OOMKilled`/restart: distinct from command-level `-OOM` errors.
- Key prefix/schema rollouts can double memory temporarily while old and new versions coexist.

Measure value sizes, key counts, TTL distributions, Redis RSS/allocator overhead, JVM GC, and DB/vendor fallback load. Never run `FLUSHALL` as a “quick fix” on shared production Redis—it wipes vital state and triggers miss floods.

### 15.6. When webhooks lag or reconciliation falls behind

Inspect event timestamps, checkpoints, processing times, retries/dead-letters, last successful poll, and cursor retention. Once dropped events fall outside retention, **you cannot fake a replay**; run controlled full reconciliation/clearing/bypass within source budgets.

Anchor freshness SLOs on **observable source mutation times** and state signal limitations plainly. For sources lacking events or revisions, polling intervals create unavoidable uncertainty that must either be accepted or handled via authoritative read-through.

### 15.7. Incident recovery and verification

A mitigation counts as effective only when:

- p95/p99 and timeout rates drop under comparable workload.
- 429s/outbound calls stay within vendor budgets.
- Stale-read violations and scope leaks remain zero.
- Redis/Caffeine memory and evictions stabilize.
- Webhook/polling lag returns within tolerances.
- Canaries/rollbacks exist and an entire TTL/refresh cycle passes cleanly.

Never declare victory solely because cache HITs climbed right after bumping a TTL.

## 16. Synthesis Lab: Caching Catalog and Shipping Fees from Two Partners

### 16.1. Context

An e-commerce app runs three Spring Boot JVMs with shared Redis and optional Caffeine L1. Two partners:

~~~text
Vendor Catalog API
  GET /v2/items/{sku}?market={market}&locale={locale}
  -> title, category, displayPrice, revision, ETag
  quota: per partner account

Shipping Quote API
  POST /v1/quotes
  -> quoteId, fee, currency, validUntil
  quota: per merchant account
  quotes expire rapidly
~~~

**Note:** `POST /v1/quotes` may create quotes/resources/side effects. Never blindly cache and skip calls simply because request bodies look alike. Reuse only if the **partner contract guarantees safety and validity of the quote**; otherwise call the authoritative source or manage quote IDs/idempotency workflows explicitly.

### 16.2. Business constraints

- Product descriptions may be cached finitely per vendor license.
- Display prices are indicative only; final checkout prices must be verified via checkout flows.
- Accounts A and B may receive distinct price lists; **never cross-cache**.
- Vendors may return 429, timeouts, 5xx, or out-of-order webhooks.
- Never store access tokens, signed URLs, or unnecessary customer PII.
- When a vendor revokes access, old data must not be served against policy.
- Cache capacity/TTL/refresh must protect RAM, Redis, and outbound quotas alike.
- Freshness/availability rules must be defined separately for catalog vs. quotes.

### 16.3. Practical tasks

1. **Write the data contract:** specify which partner supplies each field, cache eligibility, max staleness, and which fields demand authoritative reads.
2. **Design keys:** include vendor, API/schema version, trusted tenant/account, SKU, market, locale, and currency if prices vary; encode/canonicalize and test collisions.
3. **Configure Spring Cache:** configure `partnerCatalog` via `RedisCacheManager` (or local Caffeine initially) with explicit TTL/capacity/serializer.
4. **HTTP client:** `RestClient` with timeouts/deadlines, TLS, allowlisted hosts, credential scoping, and error mapping.
5. **Success caching:** cache only valid permitted `200` payloads; validate schemas/revisions; never cache exceptions.
6. **Negative 404:** design a separate short-TTL marker/region when vendor `404` genuinely means absent.
7. **Quotas:** per-partner-account limiters, max in-flight, retry budgets, breakers, and `429 Retry-After`.
8. **Stampede:** test 100 requests for one SKU and 100 distinct SKUs; compare local single-flight vs. distributed coordination.
9. **ETag:** store validators per variant, handle `304` against stored payloads, never treat 304 as empty.
10. **Webhooks:** verify signatures, dedupe, handle rev11 arriving after rev12, and retry/reconcile dropped events.
11. **Stale-fill:** reader loads rev10, webhook rev11 arrives, reader puts late; enforce atomic generation/`requiredRevision` guards.
12. **Account revocation:** invalidation scope and read authorization; forbid stale-if-error where contracts prohibit.
13. **Shipping quotes:** separate cached display estimates from valid committable quotes; never swap result caching for idempotency.
14. **Run three JVMs:** prove shared Redis eliminates duplicate vendor calls, and simulate local Caffeine L1 missing an invalidation event.
15. **Fault injection:** Redis timeout/OOM, vendor 429/503, expired ETag, malformed JSON, offline webhook, quota exhaustion—strictly in sandbox/staging.
16. **Report:** API p99, chargeable vendor calls, Redis memory, cache HIT/MISS/ERROR, stale violations, retry load, and net cost.

### 16.4. Measurement reporting table

| Metric | No cache | Per-JVM Caffeine | Shared Redis | L1 + L2 with coherence (advanced) |
| --- | --- | --- | --- | --- |
| API p50/p95/p99 | Measure | Measure | Measure | Measure |
| Chargeable vendor calls/s | Measure | Measure | Measure | Measure |
| 429s, retries, timeouts | Measure | Measure | Measure | Measure |
| Duplicate source calls/key | Measure | Measure | Measure | Measure |
| Cache HIT/MISS/ERROR | N/A | Measure | Measure | Measure per tier |
| Redis GET/SET RTT | N/A | N/A | Measure | Measure |
| JVM heap/GC, Redis memory | Measure JVM | Measure | Measure | Measure |
| Stale served and age | Measure | Measure | Measure | Measure |
| Invalidation lag/replay | N/A | Measure if present | Measure | Measure |
| Data-scope/security failures | Measure | Measure | Measure | Measure |
| Vendor fees + cache cost | Measure | Measure | Measure | Measure |

“Measure” cells are not pre-run benchmarks. Hold traffic mix, quotas, and test duration constant; separate cold starts, warm caches, TTL boundaries, webhook bursts, and provider outages. Never mask timeouts/errors in p99 by measuring only successful responses.

### 16.5. Self-check questions

- Why is caching external vendor calls not merely an SQL optimization?
- Is an upstream `200` always permitted to be cached?
- Why must keys carry partner account and tenant when data is contract-specific?
- Must OAuth token rotation mint a new cache key?
- What bug occurs when a request header changes output yet is missing from the key?
- When is `404` eligible for negative caching vs. treated as an error?
- Why must `401/403` never be cached as global “not found”?
- Is `429 Retry-After` a product’s TTL?
- `304 Not Modified` saves bytes, yet does it reduce all vendor quotas?
- What must happen on `304` when the cached payload is no longer present?
- How should upstream `Cache-Control: no-store` be handled?
- Does Spring `@Cacheable` automatically derive TTL from upstream `max-age`?
- Why must `sync=true` never be treated as a cluster-wide distributed lock?
- When a hot key expires across 20 JVMs, how many uncoordinated loaders can run?
- Does per-key single-flight prevent 10,000 distinct keys from missing simultaneously?
- When a vendor times out, under what conditions is stale-if-error allowed?
- Why does an open circuit breaker not automatically permit serving stale authorization?
- How can an out-of-order webhook overwrite newer data with older data?
- Even with targeted key eviction, what race lets an old loader write back stale data?
- When a vendor exposes no revisions or change events, can TTL alone guarantee absolute staleness bounds from source mutation?
- Does Caffeine L1 on one JVM automatically receive Redis invalidations from another JVM?
- Can `POST` payment/quote creation results be cached solely by request body without an idempotency contract?
- Which metrics prove partner costs dropped without raising errors, scope leaks, or staleness?
- When deleting PII is required, is deleting the Redis key enough across all copies?

**Conclusion:** In **Business Design**, caching external service calls starts from **source contracts and acceptable staleness**, not simply HTTP `200`s or slow APIs. Build **canonical keys scoped by tenant/account and all output-affecting dimensions**, separate success/negative/error outcomes, align TTLs and retention with licenses, bound outbound quotas against **cache stampedes**, and handle ETag/304, webhooks, out-of-order events, and stale-fill via versions/generations when required. Spring Cache, Caffeine, and Redis are implementation tools; they **never enforce permissions, cross-JVM consistency, or external rate limits automatically**. Measure **API p95/p99, vendor calls/429s, cache HIT/MISS, memory, freshness, and cost** together so DATA_CACHING cuts latency and source load while preserving **correctness, freshness, and capacity**.
