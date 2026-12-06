# Missing Context in Cache Keys Causes Wrong Data to Be Returned

## Learning Objectives

After this lesson, you will be able to:

- Explain why two requests with the same `productId` or `query` **do not automatically** qualify to share the same cache entry.
- State the key correctness condition: requests sharing a key must be equivalent in **returned value and authorized usage scope**, under the same validity policy.
- List the context dimensions affecting output: tenant, permission/principal, locale, region/currency, units, effective time window, API/schema version, feature flags, filters, ordering, pagination, and source scope.
- Distinguish **missing key dimensions** (*under-keying*) from **excess key dimensions** (*over-keying*) and assess risks to security, correctness, cardinality, TTL, and eviction.
- Build structured, deterministically canonicalized, length-bounded keys for Caffeine, Redis, and Spring Cache.
- Place authorization **before the cache hit point**, preventing `@Cacheable` from bypassing permission checks when returning cached values.
- Coordinate key versions/generations, invalidation, `sourceVersion`, and multi-level caches; understand why short TTLs or `DEL` alone cannot fix a poorly designed key.
- Write paired-context comparison tests, tenant-authorization tests, property-based/metamorphic tests, integration tests, and key-error observability metrics.
- Establish an incident response procedure when a cache key risks returning another user's or tenant's data.

## 1. A Seemingly Minor Bug Can Become a Data Leak

In the **DATA_CACHING** module, caching is used to reduce latency and database load while controlling freshness and capacity. Caffeine (in-JVM), Redis (distributed), and Spring Cache avoid repeatedly loading the same data. Yet a cache works properly only when **the definition of "the same data" is right**.

Consider a multi-tenant B2B e-commerce service:

```text
Request A:
  tenant=t9, product=42, locale=vi, currency=VND
  -> "Bàn gỗ", 2,500,000 VND, custom price for t9

Request B:
  tenant=t10, product=42, locale=en, currency=USD
  -> "Wooden table", 109 USD, custom price for t10

Cache key currently used:
  product:42
```

If A loads the data and puts it under `product:42` first, B can hit **A's price and description**. If the system serves contracts or order records, this stops being a display glitch and becomes **cross-tenant data exposure**.

A Redis lookup hitting an exact key does not mean the result fits the request's context. `hitRate=99%` can coexist with a low **valid hit** ratio; not every cache hit deserves to be counted as a win.

**Core focus:** before optimizing TTL, eviction, or stampede protection, solve **key identity** and **authorization boundaries**.

## 2. Stating the Correctness Condition for Cache Keys

Let:

- `x`: the complete authenticated context of a read request, including every parameter affecting the representation.
- `F(x)`: the valid business result the authoritative source would produce at the same source point/version and freshness contract.
- `K(x)`: the cache key produced by the application.
- `A(x)`: the set of permissions and constraints permitting the corresponding result to be served.

The minimum condition for **sharing an entry** is:

\[
K(x_1)=K(x_2)
\Longrightarrow
F(x_1)\equiv F(x_2)
\quad \text{and the cached value can be validly served in both contexts.}
\]

Here `\equiv` means **equivalent under the business contract**, not necessarily byte-for-byte identical if irrelevant fields exist. Source version, schema, time validity, and permissions must all be considered.

Counterexample:

```text
K(t9, product42) = "product42"
K(t10, product42) = "product42"

F(t9, product42) != F(t10, product42)
=> The key-sharing condition is violated.
```

**Still insufficient:** distinct keys alone do not prove a user is authorized; a key is only a cache identifier, not an access control mechanism. A user who guesses `tenant:t10:order:99` **must still be blocked** at application authorization.

### Must Every Request Field Go Into the Key?

No. Include only dimensions that genuinely **affect the value, reusability scope, or validity boundary**.

For instance, a public country-code list identical for every tenant can use a global key `public:country-codes:v2`. Stuffing `userId`, `sessionId`, and `traceId` into that key adds zero correctness—only fragmentation and memory churn.

## 3. Under-Keying vs. Over-Keying

| Design Pitfall | Symptom | Harm |
| --- | --- | --- |
| **Under-keying** | Two non-equivalent contexts produce the same `K` | Wrong data returned; tenant leakage; wrong currency/permissions |
| **Over-keying** | Two equivalent contexts produce different keys | Lower hit ratio, higher memory, repeated source loads |
| **Non-canonical key** | Same context formatted differently across code paths | Misses/duplicates; harder invalidation |
| **Ambiguous encoding** | Multiple input tuples serialize to one string | Logical collisions, beyond hash collisions |
| **Wrong ownership** | Key lacks proper source/domain owner | Cross-service overwrites or deletes |
| **Stale key schema** | New deploy interprets same key under new representation | Deserialization errors, cache poisoning, wrong fields |
| **AuthZ-after-hit** | Permissions checked only inside `@Cacheable` body | Cache hits bypass security checks |
| **Unbounded key dimension** | Raw user agent, free-text, or request ID in key | Key explosion, eviction, and stampedes |

The goal is not "the longest key." The goal is **a key with complete context, deterministic canonicalization, bounded management, and proper lifecycle alignment**.

## 4. Build a Context Ledger Before Writing Code

A practical habit is writing a **context ledger** for each cache namespace:

| Dimension | Affects Value? | Affects Permissions? | Include in Key? |
| --- | --- | --- | --- |
| `environment` / service owner | Separates deployments/sources | Separates operational access | Yes, in namespace or cluster |
| `tenantId` | Tenant-specific pricing/data | Yes | Mandatory if value is tenant-scoped |
| `productId` | Identifies resource | Insufficient by itself for auth | Yes |
| `locale` | Translations/text/date labels | Possibly | Yes if value is localized |
| `currency` | Display amounts/rounding | Possibly | Yes if prices belong to projection |
| `region/taxZone` | Price/tax/sales restrictions | Possibly | Yes if it drives output |
| `userId/role/entitlements` | Personalized values/hidden fields | Yes | Depends on projection; usually check auth outside cache |
| `page/size/cursor` | Returned slice | Not by itself | Yes when caching lists |
| `sort/filter/query` | Result membership/order | Not by itself | Yes after canonicalization |
| `featureFlag/experimentBucket` | Different logic/shapes | Possibly | Yes if output differs |
| `model/schema/apiVersion` | Serializer shape/contract | Possibly | Yes in namespace or projection key |
| `sourceVersion/generation` | Freshness and generation | Possibly | Use in key or envelope/protocol |
| `traceId/requestId` | Observability only | No | Usually **no** |
| `current timestamp` | Not always relevant | Possibly | Never stuff raw `now` per request; use explicit time buckets/validity if needed |

**Process:** ask for each dimension, "If I change only this variable while holding everything else constant, does the valid response change?" If **yes**, either the key/projection must distinguish it, or the cache should store only the **shared invariant base** and transform afterward.

## 5. Analyze Data by Sharing Tier

```mermaid
flowchart TD
    A[Authenticated request] --> B{Shared or context-specific data?}
    B -->|Public / invariant| C[Shared cache: public namespace]
    B -->|Tenant-specific| D[Key includes trusted tenant + variant]
    B -->|Personalized| E{Can shared base be separated?}
    E -->|Yes| F[Cache shared base projection]
    F --> G[Apply per-user policy/format outside cache]
    E -->|No| H[Scope by principal/permission-version or skip cache]
    C --> I[TTL/version/schema guard]
    D --> I
    G --> J[Authorize before serving]
    H --> J
```

Three common sharing scopes:

1. **Public projection:** identical value for everyone, such as a normalized public product description. Safe to share broadly if free of private fields.
2. **Tenant/segment projection:** names, prices, policies, or entitlements scoped to a tenant or segment; keys must carry the distinguishing dimensions.
3. **Principal-specific projection:** dashboards, personal coupons, order details, or personal recommendations. May need principal/scope/version keys or **skipping shared caches entirely** due to risk.

**Note:** putting `userId` in a key never replaces live permission checks, especially when a user's access to a resource is revoked while an entry still has TTL remaining.

## 6. Wrong Tenant Is Simultaneously a Correctness Bug and a Security Bug

Suppose the database uses compound key `(tenant_id, order_id)`, yet Spring Cache keys only by `orderId`.

```java
@Cacheable(cacheNames = "orders", key = "#orderId")
public OrderView load(String tenantId, long orderId) {
    return repository.findOrder(tenantId, orderId);
}
```

If Tenant A and Tenant B both have order `1001`:

```text
A: load(t9, 1001) => t9 order, cache key "1001"
B: load(t10, 1001) => HIT "1001", returns t9 order
```

Depending on configuration, Spring's default `SimpleKeyGenerator` uses **all parameters** when no custom `key` is specified; in this example, the bug comes from `key="#orderId"` dropping `tenantId`. Another method taking only `orderId` while reading tenant from a `ThreadLocal` or `SecurityContext` inside the body would still fail even with the default key generator.

### Mandatory Rules

- Derive `tenantId` from **verified principal/authority context**, never trusting raw client `X-Tenant-ID` headers prior to authorization.
- Isolate identity at source/repository: queries always filter by tenant alongside resource ID.
- Cache keys must include tenant whenever values are tenant-specific.
- Never let clients specify Redis keys or cache prefixes directly.
- Even after a cache hit, check user access to the resource at the read boundary where domain rules require it.
- Test two tenants **sharing the same resource ID**—this negative test matters more than tests with distinct IDs.

For cross-tenant admin access, policy must explicitly designate which tenant projection an admin identity requests; **never** use a generic key like `admin:order1001` that could hold any tenant.

## 7. Dynamic Permissions and Personalization Are More Than One Role String

Consider a dashboard:

```text
user A, tenant t9:
  role=sales, allowedFields={sku, listPrice}

user B, tenant t9:
  role=finance, allowedFields={sku, listPrice, margin}

Both call GET /products/42
```

If the cache holds **field-filtered responses** under key `t9:product42`, Finance's response caches `margin` and Sales reads it.

Adding `role` to the key looks like a fix, yet risks remain:
- Same role with differing **row-level entitlements**.
- Role changed or revoked while cached response still has TTL.
- Permissions governed by policy versions or feature gates.
- Users operating under delegation or impersonation.
- Field-level masking varying by country, business unit, or contract.

### Two Safe Strategies

**Strategy A — Cache a shared base DTO and apply authorization per request:**

```text
Authorize caller -> read base projection scoped to tenant
                 -> apply current field policy -> response
```

Protect the base projection from unauthorized callers at the application boundary so it is never accidentally serialized straight to HTTP.

**Strategy B — Cache personalized responses within a narrow scope:**

```text
key = tenant + principal/permissionScope + policyVersion
      + resource + representation version
```

Bound TTL, retention, per-user cardinality, and invalidation on policy changes. Even Strategy B still requires **authorization before reading** the cache rather than trusting a key containing the principal.

### Access Decisions Must Not Rely on Stale Cache Grants

For fund transfers, order cancellations, price edits, or immediately revoked access, the AuthZ/owner authority must decide per the freshness contract; cached grants cannot rely on waiting out TTL to enforce access control.

## 8. @Cacheable Can Bypass Authorization Inside the Method Body

A subtle bug:

```java
@Cacheable(
    cacheNames = "orderView",
    key = "#tenantId + ':' + #orderId")
public OrderView readOrder(String tenantId, long orderId) {
    permissions.requireRead(
        SecurityContextHolder.getContext().getAuthentication(),
        tenantId, orderId);
    return repository.load(tenantId, orderId);
}
```

Once the key is populated, Spring cache advice **returns the hit without invoking the method body**; `permissions.requireRead` never executes. **A tenant-scoped key alone does not protect** an order within the same tenant from an unauthorized user.

Better organization: separate the authorization service from the cached bean.

```java
@Service
public class AuthorizedOrderReader {
    private final OrderPermissions permissions;
    private final CachedOrderProjection cached;

    public AuthorizedOrderReader(
            OrderPermissions permissions,
            CachedOrderProjection cached) {
        this.permissions = permissions;
        this.cached = cached;
    }

    public OrderView read(
            Authentication caller, String tenantId, long orderId) {
        permissions.requireCurrentRead(caller, tenantId, orderId);
        return cached.load(tenantId, orderId);
    }
}

@Service
public class CachedOrderProjection {
    private final OrderRepository repository;

    public CachedOrderProjection(OrderRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "orderProjectionV3",
        key = "#tenantId + ':' + #orderId",
        unless = "#result == null")
    public OrderView load(String tenantId, long orderId) {
        return repository.loadProjection(tenantId, orderId);
    }
}
```

Interfaces, DTOs, and imports are illustrative Java/Spring examples, not a ready-to-build app. Calling across **two Spring beans** routes invocations through the AOP proxy in standard proxy mode. `OrderView` must represent a projection **shared by authorized viewers**; if fields vary per user, cache the base and mask after permission checks, or narrow scope and policy.

**Limitation:** checking permissions in the service still leaves a race with revocations after the check (*TOCTOU*). For operations needing strict guarantees, the authority/transaction must decide at the request boundary rather than trusting a cached permission snapshot.

## 9. Public Data Can Still Miss Locale, Currency, or Region

Less sensitive than cross-tenant leaks, yet still damaging financially, legally, or to UX:

```text
GET /product/42?lang=vi&currency=VND -> 2,500,000 ₫
GET /product/42?lang=en&currency=USD -> 109 $
Cache key: product:42
```

When caching at the **formatted representation** layer, keys must separate locale/currency cleanly:
- `vi-VN` differs from `en-US` for localized text.
- `USD` differs from `VND` for amounts, rounding, and tax if computed per currency.
- `region` affects catalog availability, legal labels, tax rules, and shipping eligibility.
- `timezone` shifts displayed dates and calendar ranges.
- `unitSystem` switches km/mi and kg/lb in formatted outputs.
- `Accept-Language` and content-negotiation headers alter HTTP representations; parse and normalize them per policy instead of using arbitrary raw headers.

Caching a **canonical base product** (base amount + base currency + translation map or title ID) and formatting at the request edge can cut key dimensions. Yet any conversion/translation must use versioned sources, accurate FX/policies, and never override the Pricing authority on transactional decisions.

**Contract drives keys:** do not force `currency` into a product-only namespace if that projection never depends on currency. Place required dimensions at the exact **layer of the projection**.

## 10. Query Results Must Include Filters, Ordering, and Pagination

In query caching, the classic mistake is keying solely by `query text` or `categoryId`:

```text
GET /products?category=desk&sort=price_asc&page=0&size=20
GET /products?category=desk&sort=rating_desc&page=0&size=20

Incorrect key:
  catalog:list:desk
```

Both calls may involve the same products yet **in different orders**, returning different items on page 0. SQL/ORM outputs can depend on:

- Tenant, region, and visibility policy.
- Filters: category, brand, price range, stock status, attributes, status.
- Sort field and direction; tie-breakers for deterministic pagination.
- `page`, `size`, or cursor/seek tokens.
- Full-text queries, tokenization, and language/analyzer version.
- Feature flags, personalization, and search ranking model version.
- Projection fields (`expand`/`include`) and schema.
- Data watermark / index refresh version when required by contract.

### Illustrative Query Key

```text
prod:catalog:search:v5:
  tenant=t9
  locale=vi-VN
  filter=(category=desk,brands=[a,b],minPrice=100)
  sort=(price:asc,id:asc)
  page=0
  size=20
  visibility=public
  indexGeneration=g18
```

This is a **human-readable depiction**, not a literal Redis key to copy-paste: production needs canonical encoding free of spaces, commas, or raw JSON. Never collapse every query into `"desk"`.

### Offset Pagination and Cursors

With `OFFSET/LIMIT`, distinguish page/size plus a **deterministic sort order**. Same filter with `page=1` differs from `page=2`.

With keyset pagination, the cursor itself is part of the result context. Raw cursors can leak sensitive identifiers, so use validated, length-bounded opaque encoded tokens and never log raw values. Crucially, cursors tie to a **snapshot/search generation**; if the index updates between reads, an old cursor may no longer represent the same slice.

### Do Not Forget Counts and Aggregates

`totalCount` can be cached separately from page items, provided both bind to the same filter/visibility scope and consistency policy. Storing counts under `categoryId` while results use full filters causes the UI to display wrong totals beside a filtered list.

## 11. Canonicalization: Same Meaning Must Produce the Same Key

One request can be written in multiple equivalent ways:

```text
filters: brand=[A,B] vs brand=[B,A]
sort:   "price_asc" vs "price:asc"
locale: "vi-vn" vs "vi-VN"
page:   omitted vs page=0 (only if default truly is 0)
query:  "desk  lamp" vs "desk lamp" (only if tokenizer treats identically)
```

Canonicalization must follow **official API semantics**:
- If a brand filter list behaves as a set, sort and deduplicate elements.
- If array order carries business meaning (ranking/priority), **never sort arbitrarily**.
- Normalize case **only** on fields confirmed case-insensitive.
- Normalize Unicode (e.g., NFC) per contract; never strip diacritics if source search distinguishes them.
- Resolve default page/size/sort in a single place prior to keying.
- Canonicalize locales per BCP 47 and currencies per accepted ISO codes; reject invalid values.
- Distinguish `null`, empty string, absent, and wildcard if the API gives them distinct meanings.
- Define exact semantics for `minPrice`/`maxPrice`, precision, and currency/tax scope.
- Never rely on raw JSON map iteration order in keys; sort field names deterministically.

### Incorrect Canonicalization Also Causes Collisions

If a system treats searches for `"C#"` and `"c#"` as distinct while a key generator lowercases everything blindly, two distinct queries share an entry against contract. Similarly, collapsing whitespace works for full-text search yet breaks exact-string search.

**Canonicalization is part of the API contract**, not cosmetic key formatting.

## 12. Feature Flags, A/B Tests, and Versioned Rollouts

A Product Detail endpoint may serve two representations during a rollout:

```text
Control:
  ProductView(id, title, listPrice)

Experiment:
  ProductView(id, title, listPrice, membershipDiscount)

Same key: product:42
```

If cached by the experiment cohort and read by control, users see the wrong shape or price.

Dimensions to evaluate:

| Variant | Issue | Key Decision |
| --- | --- | --- |
| API schema v2/v3 | Serializer and field shapes differ | Cache name / namespace version |
| Pricing ruleset v7/v8 | Discount calculation differs | Rule version in projection or guard |
| A/B experiment | Cohort output differs | Bucket/model version if caching final response |
| Search model revision | Ranking results shift | Index/model generation |
| Regional rollout | Rules/features differ | Corresponding region/scope |
| Non-output feature flag | Logging/telemetry only | Omit if output and eligibility stay identical |

**Never include every feature flag in the system in keys.** Include only flags that actually alter output or eligibility; otherwise combinations explode exponentially.

### Less Error-Prone Rollout Practices

- Use explicit `cacheName` or `schema:v3` for incompatible representations.
- When rolling out a new algorithm, isolate a time-bounded namespace/variant for clean rollback.
- Let old entries expire by TTL/cleanup rather than deserializing v2 bytes into v3 DTOs.
- Carry exact schema/generation in invalidation events without deleting legacy namespaces needed for rollback.
- Track hit/miss and value schema errors per version rather than global hit rate alone.

## 13. Temporal Context: When to Use Time Buckets vs. Expiry

The following data can change over time even with identical request inputs:

- Time-windowed promotional prices.
- Ticket/offer eligibility before sales close.
- Timestamped FX rates per currency pair.
- Reports scoped by `asOfDate` or timezone.
- `availableNow` results tied to availability windows.

Wrong approach:

```text
key = "promotion:product42"
value = priceValidUntil10:00

10:05:
  cache key still hits, returning an expired price.
```

Three strategies typically work together:

1. **Key by meaningful query time:** e.g., `asOfDate` or pricing revision window, after timezone canonicalization.
2. **Envelope carrying `validFrom`, `validUntil`, `hardExpiresAt`:** verified on **every read**, not relying on physical TTL alone.
3. **Events/`sourceVersion`:** when rules change ahead of schedule, invalidate/advance generation by version.

Never embed raw `Instant.now()` in keys per request: every request creates a brand-new key, killing reuse. When using time buckets, test bucket boundaries (UTC/day/hour), daylight-saving/timezone transitions, and mid-bucket rule edits.

### TTL Does Not Replace Context

Even with a 5-second TTL, a key shared by Tenant A and Tenant B can leak for 5 seconds. Conversely, putting the right tenant in a key does not keep a revoked price valid until TTL expires. **Key identity and freshness are independent requirements.**

## 14. Collisions From String Concatenation, Not Just Hashing

A dangerous encoder pattern:

```java
String key = tenantId + ":" + productId + ":" + locale;
```

If components may contain the delimiter or lack strict parsing rules, distinct tuples serialize to the same string:

```text
("a:b", "c")    -> "a:b:c"
("a", "b:c")    -> "a:b:c"
```

Even though Redis matches exact key strings, this is a **serializer-design collision**, not a hash collision.

Requirements:
- Unambiguously encoded field boundaries.
- Version and type prefixes preventing cross-domain collisions.
- Consistent UTF-8/Unicode handling.
- Disallow/escape delimiters or length-prefix/base64url-encode each field.
- Explicit `null` vs. empty-string policy.
- Validated, length-bounded inputs.
- Reuse **one key builder** across all services, writers, and readers.
- Never build Redis keys via ad-hoc string concatenation in controllers.

### Namespaces Do Not Cure Missing Context

`prod:catalog:v3:product:42` has a clean namespace yet remains broken if product 42 varies by tenant or locale. A "pretty" key can still omit a decisive dimension.

## 15. Structured Java Key Pattern With Consistent Encoding

Separate context identity from cache-read logic. Example public catalog product localized **by tenant** and **currency**:

```java
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.util.Base64;
import java.util.Locale;
import java.util.Objects;
import java.util.Currency;

public record ProductCacheKey(
    String tenantId,
    long productId,
    String locale,
    String currency,
    int schemaVersion
) {
    public ProductCacheKey {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(locale);
        Objects.requireNonNull(currency);
        if (tenantId.isBlank() || tenantId.length() > 128
                || productId <= 0 || schemaVersion <= 0) {
            throw new IllegalArgumentException("Invalid key context");
        }
        tenantId = Normalizer.normalize(tenantId, Normalizer.Form.NFC);
        String tag = Locale.forLanguageTag(locale).toLanguageTag();
        if (tag.equals("und")) {
            throw new IllegalArgumentException("Invalid locale");
        }
        locale = tag;
        currency = Currency.getInstance(
            currency.toUpperCase(Locale.ROOT)).getCurrencyCode();
    }

    private static String part(String input) {
        return Base64.getUrlEncoder().withoutPadding().encodeToString(
            input.getBytes(StandardCharsets.UTF_8));
    }

    public String encoded() {
        return "prod:catalog:product:v" + schemaVersion
            + ":tenant:" + part(tenantId)
            + ":id:" + productId
            + ":locale:" + part(locale)
            + ":currency:" + currency;
    }
}
```

Strengths of this example:
- Includes **tenant, productId, locale, currency, and schemaVersion**.
- Encodes tenant/locale as **UTF-8 base64url** to avoid `:` delimiter collisions.
- `schemaVersion` isolates incompatible representations.
- `record` provides proper equality and immutability if used as a key object in Caffeine.
- Keys remain stable across JVMs when every caller uses the same encoder.

**Items still needed for production:**
- `Locale.forLanguageTag` accepts tags your business may not support; use an allowlist of supported locales and resolve fallback locales **before** keying.
- Normalizing `tenantId` is illustrative; real tenant IDs are typically canonical opaque IDs—**never lowercase if your domain is case-sensitive**.
- `Currency.getInstance` throws on invalid input; validate at the API boundary with a clear contract for unsupported currencies.
- Do not assume every Product DTO needs currency: add it only when the value actually depends on currency.
- For very long tenants/queries, cap key bytes and consider stable digests with scope rather than unbounded keys.
- An accurately scoped key **never replaces authorization checks**.

### Testing Encoder Injectivity

```java
@Test
void distinctContextsHaveDistinctKeys() {
    ProductCacheKey vi = new ProductCacheKey(
        "t9", 42, "vi-VN", "VND", 3);
    ProductCacheKey en = new ProductCacheKey(
        "t9", 42, "en-US", "VND", 3);
    ProductCacheKey tenant = new ProductCacheKey(
        "t10", 42, "vi-VN", "VND", 3);
    ProductCacheKey usd = new ProductCacheKey(
        "t9", 42, "vi-VN", "USD", 3);

    assertNotEquals(vi.encoded(), en.encoded());
    assertNotEquals(vi.encoded(), tenant.encoded());
    assertNotEquals(vi.encoded(), usd.encoded());
}
```

Add tests verifying equivalent canonical contexts such as `"vi-vn"` and `"vi-VN"` yield **identical keys** when the domain contract defines them as equivalent.

## 16. Using Spring @Cacheable With Explicit Key Context

A common bug occurs when a service pulls context from `SecurityContextHolder` or a request-scoped bean while cache advice inspects only method arguments. Better practice: **normalize context before entering the cached method**.

```java
@Service
public class AuthorizedProductService {
    private final TenantAccessPolicy tenantPolicy;
    private final CachedProductProjection cached;

    public AuthorizedProductService(
            TenantAccessPolicy tenantPolicy,
            CachedProductProjection cached) {
        this.tenantPolicy = tenantPolicy;
        this.cached = cached;
    }

    public ProductView getProduct(
            Authentication caller, String requestedTenant,
            long productId, String locale, String currency) {
        String authorizedTenant =
            tenantPolicy.requireTenantAccess(caller, requestedTenant);
        ProductCacheKey key = new ProductCacheKey(
            authorizedTenant, productId, locale, currency, 3);
        return cached.load(key);
    }
}

@Service
public class CachedProductProjection {
    private final ProductProjectionRepository repository;

    public CachedProductProjection(ProductProjectionRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "catalogProductV3",
        key = "#p0.encoded()",
        unless = "#result == null")
    public ProductView load(ProductCacheKey key) {
        return repository.fetch(
            key.tenantId(),
            key.productId(),
            key.locale(),
            key.currency());
    }
}
```

This is an architectural pattern; define interfaces, imports, and beans for your project, running under standard Spring Cache proxy mode. `#p0` references the first argument so it does not rely on compiling with `-parameters`.

**Important:**
- `tenantPolicy.requireTenantAccess` must execute on **every request**, outside `@Cacheable`.
- `ProductView` here is assumed shareable among callers authorized for the same tenant and variants. If fields vary by user role or masking, follow Section 7.
- `ProductCacheKey` is canonicalized input; never pass raw unauthenticated request tenants into Redis.
- If the repository reads region-specific sources, include region/source owner in the key or bind namespaces per deployment.
- `@Cacheable` is bypassed on self-invocation; splitting into two beans ensures calls traverse the Spring proxy.
- Verify the actual `CacheManager` and serializer handle `String` key expressions and value schemas cleanly.

## 17. Do Not Automatically Cache Final Per-User Responses

Under heavy personalization, variant counts explode:

```text
100,000 users
× 3 locales
× 2 currencies
× 4 feature buckets
= 2,400,000 possible variants for ONE resource!
```

At 10 KiB per variant, caching all variants for a single resource takes roughly **22.9 GiB** of raw payload (2,400,000 × 10 KiB / 1,048,576 KiB/GiB), excluding key bytes, object/allocator overhead, replication, fragmentation, and TTL churn.

### Split Projections to Shrink Key Cardinality

```mermaid
flowchart LR
    R[Authorized request] --> B[Read base tenant/product projection]
    B --> C[Apply locale translation]
    C --> D[Apply current field-visibility policy]
    D --> E[Build per-request response]
```

Cache only **parts that are stable enough and share access scope**. Translation maps or localized price hints can live in separate caches where appropriate rather than forcing one merged DTO to carry every dimension when clean decomposition exists.

Weigh costs carefully:
- One large lookup with multi-dimensional keys vs. several smaller lookups/projections.
- Actual hit ratio and DB QPS.
- Size distributions, Redis RAM/egress, Caffeine heap/GC.
- Invalidation complexity across split projections.
- Data-leak risk if post-cache authorization is omitted.

## 18. Query Hashing, Key Size, and Privacy

A multi-dimensional search filter can stretch to kilobytes. To cap key length:

```text
canonicalQueryBytes = UTF8(canonicalSerialize(
  tenant, filters, sort, page, size, locale, schemaVersion
))
digest = SHA-256(canonicalQueryBytes)
key = "prod:catalog:search:v5:t:" + encodedTenant
    + ":q:" + hex(digest)
```

**Principles:**
- Hash **the entire required context**, not just raw search text; keep tenant and schema explicitly bound.
- Canonical serialization must enforce deterministic field ordering and unambiguous structure.
- Never hash random request fields before stripping noise headers/params; that causes over-keying.
- SHA-256 collisions are vanishingly rare yet **not mathematically impossible**; ultra-sensitive workloads can store/verify fingerprint or projection metadata.
- SHA-256 **does not hide low-entropy inputs**: emails, phone numbers, IDs, or search terms can be brute-forced offline from digests. Protect key visibility and consider keyed HMAC with rotation/versioning if threat models demand resistance to dictionary guessing.
- HMAC is not authorization: an "unguessable" digest is never an access token.
- Enforce max lengths, filter counts, and rate limits against key explosion / DoS.
- Define digest encoding, version, and hash algorithm explicitly; never use `Object.hashCode()` or Java default `toString()` in distributed keys.

Hashing bounds key length, yet never repairs missing context: **forgetting tenant before hashing is still forgetting tenant after hashing**.

## 19. Caffeine L1 and Redis L2 Can Both Fail if Keys Follow Different Contracts

A multi-tier design:

```mermaid
flowchart LR
    A[HTTP caller] --> B[Authorized context builder]
    B --> C[Caffeine L1]
    C -->|MISS| D[Redis L2]
    D -->|MISS| E[Authoritative owner]
    E --> D
    D --> C
```

Suppose a Spring service builds L1 keys from `tenantId+productId+locale`, yet queries Redis L2 with only `productId`:

```text
Caffeine L1:
  t9:42:vi  -> MISS

Redis L2:
  product:42 -> HIT returning t10:42:en's value
```

Even though L1 used full context, **the L2 path fetched the wrong value** and may write it back under t9's proper L1 key, keeping wrong data alive longer.

### Multi-Tier Rules

- Feed **one canonical context/key object** into every tier.
- If L1 and L2 use different encodings, both must represent **the exact same equivalence relation** and version scope.
- Validate `tenant/locale/schema/sourceVersion` metadata **upon reading from L2** before populating L1—never trust the key alone.
- L1 TTL must never extend business `validUntil` when promoting an older snapshot from L2.
- Redis serializers may attach prefixes/`cacheName`s differing from Caffeine keys; audit cross-service namespace collisions.
- Never use `toString()` on one tier and a custom hash on another without a stable contract.
- Keep current source/permission checks at the read boundary; tiering never relaxes authorization.

### Wrap Values With Scope Metadata

```java
public record CachedEnvelope<T>(
    String tenantId,
    String locale,
    String currency,
    int schemaVersion,
    long sourceVersion,
    Instant hardExpiresAt,
    T value
) {
    public boolean matches(ProductCacheKey key, Clock clock) {
        return tenantId.equals(key.tenantId())
            && locale.equals(key.locale())
            && currency.equals(key.currency())
            && schemaVersion == key.schemaVersion()
            && clock.instant().isBefore(hardExpiresAt);
    }
}
```

This is an **additional safeguard**; if output also varies by region, visibility, or feature bucket, include and check those in the envelope too. The example checks tenant, locale, currency, and schema without covering every possible projection. When a guard rejects mismatched data, emit a metric instead of blindly treating a Redis HIT as valid.

## 20. HTTP Caching and Vary: The Same Pitfall at Another Layer

If an API varies output by `Accept-Language`, `Accept-Encoding`, `Authorization`, or cookies, browsers, CDNs, and proxies also need matching **cache keys and HTTP response policies**. Redis and Spring are not the only places under-keying happens.

Example:

```http
GET /catalog/42 HTTP/1.1
Accept-Language: vi-VN
```

If a public HTTP cache keys strictly by URL without distinguishing language, an `en-US` request can receive Vietnamese JSON.

A public response approved for shared caching might emit:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60
Vary: Accept-Language, Accept-Encoding
Content-Type: application/json
```

However:
- `Vary` tells HTTP caches how to partition representations by request header; it **does not** fix a Spring/Redis key missing locale.
- Never place sensitive `Authorization` or `Cookie` headers into public cache keys hoping that suffices: use `Cache-Control: private` or `no-store` for private personalized responses per contract.
- CDNs may strip/normalize headers or apply custom cache-key rules; verify actual provider configuration and behavior.
- If tenant lives in URL, hostname, or header, origin and CDN must agree on verification and routing; **never trust spoofable tenant headers**.
- `Vary: *` has specific semantics and is not a shortcut for unbounded personalization.
- Sensitive payloads (tokens, sessions, private orders) require strict response policies and edge testing.

### Example Sensitive Response

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json
```

For internal data cached at the app layer, HTTP `no-store` does not forbid Spring from caching a **protected base projection**; each tier has its own policy and boundary. Nor should private endpoints ever accidentally emit `public, max-age=3600`.

## 21. Full Context Keys Require Full Context Invalidation

Suppose after fixing keys you have:

```text
catalog:product:v3:t9:42:vi:VND
catalog:product:v3:t9:42:en:USD
catalog:product:v3:t10:42:vi:VND
```

A writer updates product 42 for tenant `t9`, yet legacy invalidation only deletes `product:42`. None of the new keys get deleted. Conversely, an operator running wildcard delete `*:42:*` wipes tenant `t10` too.

**Key builders and invalidation planners must share the exact same context and ownership model.**

Practical approaches:
- **Exact variants:** enumerate locales/currencies actually cached per owner policy.
- **Reverse dependency index:** map `product42@t9 -> affected cache keys`, handling missing/stale membership.
- **Namespace generations:** bump generation strictly for the affected tenant/group in Catalog, with readers using the new generation.
- **Bounded `SCAN`+`UNLINK`:** cleanup over approved prefixes; not an atomic consistency protocol.
- **TTL:** bounds retention of legacy versions, never replacing immediate revocation.

### Invalidation Events Must Carry Scope

```json
{
  "eventType": "ProductChanged",
  "tenantId": "t9",
  "productId": 42,
  "sourceVersion": 118,
  "affectedProjections": ["public-detail", "category-list"],
  "occurredAfterCommit": true
}
```

This is an **illustrative payload**—never trust a client-supplied `occurredAfterCommit` flag. Events must originate from the owner post-commit or via a durable outbox, with clear schema identity, idempotency, and authorization.

Verify invalidation **never deletes another tenant's entries**, even on matching product IDs.

## 22. Namespace Versions and Generations: Prevent Key Reuse Across Formats

When changing cached value shape or key structure:

```text
Old: catalog:product:v2:tenant:t9:id:42
New: catalog:product:v3:tenant:t9:id:42:locale:vi-VN
```

During blue/green deploys where both versions hit shared `catalog:product` with incompatible serializers, key collisions trigger data corruption or deserialization failures. Namespace versioning separates v2 and v3 for clean cutovers.

For large query caches:

```text
catalog:list:tenant:t9:g17:filterHash:abc
catalog:list:tenant:t9:g18:filterHash:abc
```

Generation `g18` activates after source commits v118 affecting listings.

**Correctness conditions:**
- `generation` comes from a reliable ordered source/metadata store—never local event arrival counts.
- All L1/L2 writers and readers must track the active generation or reject older versions when contract requires.
- During Redis failover, generation/version floor markers can lag/regress under async replication; add reconciliation or fail closed on strict reads.
- Legacy keys need TTLs/cleanup and capacity headroom; generations do not reclaim bytes automatically.
- Use `minimumSourceVersion` in envelopes/requests for read-your-writes; versioned keys alone do not guarantee the authority stays satisfied.
- Avoid bumping an entire tenant for minor single-resource edits that cause needless cold-cache surges.

**Changing key schemes** is usually safer than flushing all of Redis to resolve collisions; plan legacy TTLs and backward compatibility deliberately.

## 23. Even Deleting the Right Key Can Suffer Stale Refills

Consider two requests using the proper key `t9:42:vi`:

```mermaid
sequenceDiagram
    participant R as Reader
    participant DB as Source
    participant W as Writer
    participant C as Cache
    R->>C: GET scoped key -> MISS
    R->>DB: Load v117
    DB-->>R: v117
    Note over R: Loader stalls before PUT
    W->>DB: COMMIT v118
    W->>C: DEL scoped key
    R->>C: PUT scoped key v117
    Note over C: Old version reappears
```

Context-complete keys are **necessary**, yet insufficient against concurrency races. Cache-aside designs can add:

- Cache envelopes carrying `sourceVersion`.
- Version floors/tombstones or generations advanced **after commit** and never lowered by late/duplicate events.
- Atomic compare-and-put at Redis sinks; multi-key Lua scripts must respect Redis Cluster hash slots.
- Caffeine L1 rejection/reconciliation when older versions arrive.
- Source retry/load coalescing to curb stampedes, without treating lock TTLs as stale-write guarantees.
- For strict reads, verifying the snapshot satisfies `minimumVersion` right before serving.

**Short TTLs do not cure under-keying or stale refills:** both failures can strike immediately and leak data before TTL expires.

## 24. Is the Source Query Properly Scoped Too?

Even with complete cache keys, a buggy repository query still returns wrong data:

```java
// BAD: database lookup ignores tenant.
OrderEntity order = repository.findById(orderId).orElseThrow();
```

Proper design pairs scope in the source query:

```java
OrderEntity order = repository
    .findByTenantIdAndOrderId(authorizedTenantId, orderId)
    .orElseThrow();
```

Even with composite database keys, verify tenant row-level isolation across ORM and custom queries. Never rely on cache keys to patch a SQL query missing a tenant filter.

### Application Layers Need Two Guards

1. **Source guard:** queries hit the right owner, tenant/scope, authority, and version.
2. **Cache-hit guard:** cached values match tenant, schema, version, `validUntil`, and current user permissions.

Caches can be polluted by legacy builds, import jobs, or Redis admin scripts; **read guards must never blindly trust whatever sits under a key**.

For multi-source projections (Catalog + Pricing + Inventory), track field owners and freshness per source; a key carrying tenant/locale/currency does not automatically make cached pricing quotes or stock hints valid for committing transactions.

## 25. Keep Tokens, PII, and Secrets Out of Keys

Key names regularly surface in:
- Redis `SCAN`, metrics, monitoring, and debug/maintenance commands.
- Stack traces, cache eviction logs, and request traces.
- Snapshots, backups, and incident outputs.
- Unencrypted network traffic.
- CDN/proxy logs or query strings.

Never put raw:
- Access tokens, refresh tokens, API keys, or session cookies.
- Emails, phone numbers, addresses, or sensitive national IDs.
- Private full search queries unless truly necessary.
- Customer financial identifiers or policy secrets.

Solutions:
- Canonical opaque internal IDs within permitted scope.
- Domain-separated hashes/HMACs when masking inputs; protect HMAC keys with rotation/version policies.
- Limit key retention and log/metric access.
- Enforce Redis TLS, namespace ACLs, network segmentation, and data-classified backup policies.
- Use HTTP `no-store` for responses unsuitable for intermediary storage.

**Encrypting or hashing keys does not replace authorization.** If an attacker can `GET` across a broad Redis namespace, hashed keys do not meaningfully block reading cached values. Minimize sensitive data in caches and lock down access.

## 26. Diagnose Under-Keying With Evidence, Not Hit Rate

Suspicious symptoms:

| Observation | Hypothesis to Test |
| --- | --- |
| User switches locale yet sees old language | Key omits locale, or HTTP `Vary` misconfigured |
| Tenant t10 sees t9's price | Key/query lacks trusted tenant or authz bypassed |
| Page 2 shows page 1's items | Key omits page/cursor |
| Sort by price returns old ranking | Key omits sort/model version |
| Revoked role still exposes sensitive fields | Cached personalized projection + authz-after-hit |
| Redis L2 returns variant incompatible with L1 | Codec or scope differs between tiers |
| Hit rate jumps post-deploy alongside wrong-data tickets | New under-keying colliding distinct contexts |
| Invalidations succeed yet values stay stale | Event scope or key scheme out of sync |
| Experiment cohorts mix outputs | Key omits model/bucket |
| Huge number of keys never hit | Over-keying or non-canonical keys |

### Investigating a Reported Issue

1. Capture request context **post-authentication**, not only raw headers.
2. Record namespace, code version, and **redacted** key fingerprints/normalized dimensions.
3. Identify which cache layer served the response: browser/CDN, Caffeine, or Redis.
4. Inspect value envelope metadata (`tenant`/`sourceVersion`/`schema`) without dumping raw PII to logs.
5. Compare against the source owner via an uncached read path, ruling out read-replica lag.
6. Reproduce both contexts hitting the same key in an isolated test.
7. Trace when the key was populated vs. invalidation/permission revocation.
8. Assess blast radius, entry lifetime, and exposed tenants/users.
9. Once evidenced, deploy the key/authz fix and switch namespaces rather than just flushing.

For suspected data leaks, follow your organization's security/incident response policy, preserve evidence, and restrict sensitive details.

## 27. Metrics Needed to Catch Key Bugs

| Metric | Meaning |
| --- | --- |
| `cache_valid_hit_total{namespace,tier}` | Hits passing scope, version, and freshness |
| `cache_physical_hit_total{tier}` | Key existed physically, before eligibility checks |
| `cache_context_mismatch_rejected_total{reason}` | Envelope failed tenant/locale/schema match |
| `cache_authorization_denied_total{namespace}` | Caller denied; not bypassed by cache hit |
| `cache_key_schema_version_distribution` | Request spread across key schemas |
| `cache_miss_total{reason}` | Misses due to absent, TTL, invalidation, scope reject |
| `cache_value_schema_decode_error_total` | Incompatible serializer/schema |
| `cache_stale_version_rejected_total` | Cached `sourceVersion` below `minimumVersion` |
| `cache_key_cardinality_estimate` | Key explosion / over-keying and footprint |
| `cache_eviction_total{cause}` | Capacity, expiry, explicit |
| `cache_l1_l2_context_mismatch_total` | L1/L2 scope inconsistencies |
| `cache_source_recheck_mismatch_total` | Evidence-backed sampled cache/source mismatches |
| `api_p95_p99_latency` & `db_queries_total` | Effectiveness after adding proper key dimensions |

These are **suggested names**, not auto-exported by Micrometer/Redis/Caffeine out of the box. Rising Redis `keyspace_hits` proves nothing about tenant or locale correctness; Caffeine `CacheStats.hitRate()` likewise ignores authorization correctness.

**Prevent cardinality leaks:** limit labels to bounded enums (`namespace`/`tier`/`reason`/`schemaVersion`/`endpointClass`), never raw `tenantId`, `userId`, query strings, cache keys, or per-`productId` labels.

### Place Read-Path Guards to Fail Safe Into Misses

When an envelope fails context checks, refuse to serve it; increment `context_mismatch_rejected` and consider invalidating the **exact key** under a `sourceVersion`/generation guard. Never **unboundedly reload/repopulate from source** if millions of mismatches hit together; enforce bulkheads, single-flight, and incident stop triggers.

## 28. Test Matrix to Catch Missing Context

| Case | Two Requests | What Must Be Proven |
| --- | --- | --- |
| Tenant collision | `(t9,id42)` vs `(t10,id42)` | Never share tenant-specific values |
| Different principal permissions | Finance vs Sales on same product | No unauthorized fields; auth runs on hit too |
| Role revoked | User authorized, then revoked | Hit does not bypass live permission check |
| Locale variant | `vi-VN` vs `en-US` | Separate keys or post-cache formatting per policy |
| Locale canonicalization | `vi-vn` vs `vi-VN` | Same key when canonical locale matches contract |
| Currency variant | `VND` vs `USD` | Never share final-price projections |
| Region/tax policy | `VN` vs `US` | Never return wrong tax/availability |
| Unit variant | `metric` vs `imperial` | Never share pre-formatted responses |
| Timezone | `Asia/Ho_Chi_Minh` vs `UTC` | Date boundaries obey contract |
| Feature cohort | Control vs Experiment | Never leak other cohort's shape/ranking/price |
| API schema | v2 vs v3 | Never deserialize/share cross-schema bytes |
| Search filter | With vs without `brand=A` | Never share query result key |
| Sort | price asc vs rating desc | Never return mis-ordered lists |
| Pagination | page 0 vs page 1 | Never return wrong page results |
| Page size | size 20 vs 100 | Never share page values |
| Cursor | Two distinct cursors | Never return wrong page/seek window |
| Filter order | Brands `[A,B]` vs `[B,A]` | Same key when treated as unordered set |
| Query semantics | Case-sensitive vs lowercased | Canonicalization does not erase distinction |
| Delimiter encoding | `("a:b","c")` vs `("a","b:c")` | Encoder never collides |
| Unicode | NFC vs NFD equivalents | Same key if domain treats equivalent |
| Null/empty | Missing filter vs empty string | Merged only when API semantics match |
| Principal spoofing | Raw `X-Tenant-ID: t10` | Rejected prior to lookup if caller lacks access |
| L1/L2 codec | Full key L1, partial key L2 | Wrong Redis variant never promoted into L1 |
| Scope envelope | Value for t10 stored under t9 key | Physical hit rejected; never served |
| Read replica lag | Redis v118, replica v117 | Never roll back with v117 |
| Invalidation | Product in t9 changes | Deletes t9 variants only, leaves t10 intact |
| Stale refill | Reader v117 puts after commit v118 | Rejected by version floor/generation |
| Auth inside body | `@Cacheable` method hit | Permission check still runs at wrapper |
| HTTP Vary | `vi`/`en` sharing URL | CDN/browser never mixes languages |
| Private HTTP | Order response with token/cookie | Never stored in shared public cache |
| Over-keying | 100 requests differing only by trace ID | Does not create 100 redundant keys |
| Key size | 100 kB search filter | Bounded reject/normalize/digest |
| Hit ratio | Physical hit for wrong tenant | Excluded from valid hits |

**Never test only "two key strings are unequal"**: exercise the real read path with distinct source fixtures and assert **the user response never receives another context's data**. Test both warm-up orders (`t9` before `t10` and `t10` before `t9`) so tests do not pass accidentally due to cold cache.

## 29. Testing Across Encoder, Spring Proxy, and Real Redis

Three complementary layers:

**Layer A — Unit test key generator**

```java
@Test
void sameMeaningHasSameKeyAndDifferentScopeHasDifferentKey() {
    ProductCacheKey first = new ProductCacheKey(
        "t9", 42L, "vi-VN", "VND", 3);
    ProductCacheKey normalized = new ProductCacheKey(
        "t9", 42L, "vi-vn", "vnd", 3);
    ProductCacheKey otherTenant = new ProductCacheKey(
        "t10", 42L, "vi-VN", "VND", 3);

    assertEquals(first.encoded(), normalized.encoded());
    assertNotEquals(first.encoded(), otherTenant.encoded());
}
```

**Layer B — Component test with real cache and fake loader**

```java
@Test
void twoTenantsCannotExchangeCachedProjection() {
    Cache<String, String> cache =
        Caffeine.newBuilder().maximumSize(100).build();

    ProductCacheKey t9 = new ProductCacheKey(
        "t9", 42L, "vi-VN", "VND", 3);
    ProductCacheKey t10 = new ProductCacheKey(
        "t10", 42L, "vi-VN", "VND", 3);

    String fromT9 = cache.get(t9.encoded(), k -> "private-for-t9");
    String fromT10 = cache.get(t10.encoded(), k -> "private-for-t10");

    assertEquals("private-for-t9", fromT9);
    assertEquals("private-for-t10", fromT10);
    assertEquals(2, cache.estimatedSize());

    // Read back to confirm exact cache hits.
    assertEquals("private-for-t9",
        cache.getIfPresent(t9.encoded()));
    assertEquals("private-for-t10",
        cache.getIfPresent(t10.encoded()));
}
```

This tests **Caffeine key isolation** only—not Spring API tenant authorization or Redis serialization. Use synthetic fixtures; never place real PII in test logs.

**Layer C — Real Spring + Redis integration**

1. Boot a real Spring context with `@EnableCaching` and the real `CacheManager`/serializer.
2. Use fake/authenticated principals `t9` and `t10` sharing a product ID in source with distinct projections.
3. Call **`AuthorizedProductService`** through the Spring bean without bypassing the proxy.
4. Assert `t9`'s response has `tenant=t9` and `t10`'s has `tenant=t10`, without coalescing source loads.
5. Call again to verify cache hit while confirming tenant authorization still executes.
6. Change role or revoke tenant access, hit again, and expect denial rather than cached value.
7. For Redis L2, verify exact key prefixes/codecs without cross-namespace collisions.
8. Use an isolated Redis test server/container with proper TTL/schema/ACL—**never** production Redis.
9. Re-run under reversed call order, multiple Spring instances, and across variants.
10. Emit an invalidation event for `t9`; assert `t9`'s variant updates without deleting `t10`.

### Metamorphic / Property-Based Testing

To widen coverage, build generators of valid contexts:

- **Change an output-affecting dimension** ⇒ key or projection must distinguish it, or output transforms post-shared base cache.
- **Change an equivalent representation** ⇒ canonical key stays identical (per contract).
- **Change `traceId`/`requestId`** ⇒ key stays unchanged.
- **Inject delimiters or combining Unicode** ⇒ encodings never collide for distinct tuples.
- **Grant/revoke permissions** ⇒ endpoint authorization re-evaluates even when a cached projection exists.
- **Bump schema/generation** ⇒ legacy entries are ignored across incompatible scopes.

Do not mechanically assert that **every** field change alters the key; logging-only fields or post-cache formatted fields should not fragment keys. Assert the true invariant: **same key ⇒ same authorization eligibility and business result**.

## 30. Hands-On Exercise: Two Tenants, One Product ID, Three Cache Tiers

A B2B platform runs Spring Boot across 6 JVMs (Caffeine L1), shared Redis L2, and a CDN for the public catalog. Users from tenants `t9` and `t10` can both access `productId=42`. Final prices belong to the Pricing owner; Catalog serves descriptions and reference prices. Endpoint:

```text
GET /api/products/42?lang=vi-VN&currency=VND

Context:
  trustedTenant, principalPermissions,
  productId, locale, currency, region,
  featureBucket, apiSchemaVersion
```

Originally the developer wrote:

```java
@Cacheable(cacheNames = "productDetail", key = "#productId")
public ProductView view(long productId) { ... }
```

After deployment, dashboard hit ratio rose from 75% to 98%, yet `t10` users saw `t9`'s descriptions and prices. Some `en-US` requests returned Vietnamese; users lacking margin permissions saw `margin` from cache. An operator proposed cutting TTL to 5 seconds and running `FLUSHALL`, while the same Redis holds Order Projections and idempotency metadata.

**Tasks:**

1. Identify three independent bugs: missing tenant, missing locale/currency, and authorization bypass on hit.
2. Specify the full input/context set needed to construct `ProductCacheKey` properly.
3. Explain why raw tenant headers must not be trusted and tenant should resolve from the principal.
4. Distinguish cached reference prices from final prices determined by the Pricing authority.
5. Design an API wrapper that authorizes before calling the `@Cacheable` bean.
6. If `margin` depends on live permissions, choose base projection + field mask vs. personalized cache and justify.
7. For category listings, how should filters, sort, page, size, locale, and model version enter query keys?
8. When should `brand=[a,b]` and `brand=[b,a]` yield the same key?
9. Show how `("a:b","c")` and `("a","b:c")` collide under `:` concatenation.
10. Design a `v3`-namespaced key scheme documenting all contributing sources.
11. Explain why dropping TTL from 10 minutes to 5 seconds **does not** eliminate tenant leakage.
12. Why must `FLUSHALL` not be used when Redis is shared with Order/idempotency data?
13. When `t9` product 42 updates from v117 to v118, list affected detail/list/search keys and HTTP layers.
14. Show how to invalidate `t9` accurately without deleting `t10`.
15. Construct the race where a reader loads v117 pre-commit and puts post-invalidation; propose a version floor/generation fix.
16. If L1 keys are complete while Redis L2 omits tenant, what can the system return?
17. For `Accept-Language`, how do `Vary` and CDN policies prevent mixing representations?
18. Design tests reversing call order (`t9->t10` and `t10->t9`) for the same ID.
19. Design a test where a role revoked between requests denies access despite an existing entry.
20. Specify a dashboard tracking `context_mismatch_rejected`, `valid_hit`, `schema_decode_errors`, DB QPS, and p99.
21. Estimate RAM/over-keying waste if `userId` is added to an invariant public projection key.
22. Outline a runbook for suspected cross-tenant leaks covering evidence preservation, read-path protection, namespace remapping, and security escalation.

### Reference Checklist

- Root cause: **reusing one key across contexts with differing values or permissions**. A higher hit rate does not prove a better cache.
- Fix requires both **trusted context → canonical key** and **authorization outside the cached method**.
- Shared Catalog projection keys include tenant/productId/locale/currency/schema/region whenever they affect output—avoid `userId`/`traceId` unless needed.
- Query caching must distinguish filters, sorts, page/cursor, feature models, and visibility scopes.
- Version key schemas and scope invalidation rather than flushing shared Redis out of habit.
- TTL only bounds lifetime; under-keying can leak within the very first second.
- Data subject to revocation must be gated by authoritative policy rather than waiting on key expiry.
- Test **correct responses per authorized request** across L1, L2, and HTTP/CDN—not merely distinct key strings.

## 31. Cache Key Design and Review Checklist

- [ ] Cache namespace and source owner explicitly documented; no key sharing across unrelated contracts.
- [ ] Value classified as public, tenant-specific, or principal-specific.
- [ ] Every dimension affecting value or eligibility listed in a context ledger.
- [ ] Tenant derived from verified identity, never raw untrusted headers.
- [ ] Source queries filter tenant/resource properly; cache keys never substitute for source authorization.
- [ ] Live authorization runs at boundaries before lookup/hit, not solely inside `@Cacheable` bodies.
- [ ] Role/permission revocation handled per freshness contract without trusting stale grants.
- [ ] Locale, currency, region, timezone, and unit-sensitive data have proper variant keys or projections.
- [ ] Filters, sort, page/size/cursor, and visibility scope included in query keys when output depends on them.
- [ ] Feature buckets, rulesets, and model/schema versions included when representations change.
- [ ] Defaults, Unicode, locale tags, and currency codes canonicalized per API contract.
- [ ] Explicit rules for `null`, empty, absent, wildcards, and delimiter encoding.
- [ ] No raw map `toString()` or `Object.hashCode()` used in cross-JVM Redis keys.
- [ ] Key builder produces unique, versioned, length-bounded encodings.
- [ ] No raw passwords, tokens, PII, or `traceId` placed in keys.
- [ ] No over-keying by session/request ID when values do not vary.
- [ ] Caffeine L1 and Redis L2 share identical key semantics without dropping dimensions at L2.
- [ ] Value envelopes enforce tenant, schema, version, and expiry guards matching context.
- [ ] Business hard deadlines and `minimumSourceVersion` checked on the read path.
- [ ] TTL, admission, eviction, and capacity policies sized for variant growth.
- [ ] Invalidation planner shares the exact key scheme/tenant/variant model with read/write paths.
- [ ] Namespace/generation versioning planned for incompatible key/schema rollouts.
- [ ] Version floors, tombstones, or CAS prevent stale refills and out-of-order events.
- [ ] Redis failover and replica lag cannot roll back `sourceVersion` needed for strict reads.
- [ ] HTTP `Cache-Control`/`Vary` and CDN key rules preserve representation isolation.
- [ ] Private responses protected from public/shared caching per policy.
- [ ] Tested same product/order ID across two tenants with distinct data.
- [ ] Tested same tenant with different roles/permissions, including post-cache revocation.
- [ ] Tested locale/currency/filter/sort/page/feature schemas and canonical aliases.
- [ ] Tested delimiter collisions, null/empty, Unicode, and key length caps.
- [ ] Tested through Spring proxy, Caffeine L1, Redis L2, and HTTP/CDN if used.
- [ ] Metrics track context rejections, valid hits, key cardinality, value schema errors, and source QPS.
- [ ] Metric labels and logs avoid raw keys, PII, and high cardinality.
- [ ] Runbook in place for suspected cross-tenant leaks: containment, read-path protection, and security escalation.

## Conclusion

**Missing context in cache keys can turn a fast cache hit into wrong data, wrong prices, or cross-tenant and cross-user leaks.** In DATA_CACHING, never start from a short convenient key string; determine the exact contexts in which a result can be shared, build keys around required **trusted tenant, resource, representation, filters, version, and validity scope**, and canonicalize structurally. Spring `@Cacheable` can skip the method body on cache hits, so **authorization must sit before cache lookup**, never relying solely on a key containing the principal. Caffeine L1, Redis L2, and HTTP/CDN must align on data boundaries; TTL, invalidation, `sourceVersion`/generation, and stale-refill protection govern lifecycles yet **cannot fix an under-keyed design**. Success is measured not by the highest hit ratio, but by ensuring **every cached value served is accurate for its authorized context at sustainable operational cost**.
