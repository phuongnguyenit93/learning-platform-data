# Canonicalizing Parameter Order, Data Types, and Default Values

## 1. Why Does Input Canonicalization Determine Cache Correctness?

In the **Keys and Values** chapter of the **DATA_CACHING** module, a cache key must accurately identify the result that the application can reuse. Two requests with the **same business meaning** should usually share the same key to improve hit ratio; two requests with **potentially different results** must be distinguished to avoid returning wrong data.

Consider a product lookup API:

~~~http
GET /catalog/search?q=ssd&page=0&size=20&inStock=false
GET /catalog/search?size=20&inStock=false&q=ssd&page=0
GET /catalog/search?q=ssd
~~~

Suppose the API applies defaults `page=0`, `size=20`, `inStock=false` and these parameters do not depend on URL order. All three requests are interpreted identically. If the raw query string is used as the key, the system creates three cache entries for one result, reducing efficiency and wasting memory.

The opposite mistake is even more dangerous. If two requests differ only in `tenantId` or price-viewing permissions yet canonicalize to the same key, the cache can return another user's or tenant's result. In that case, a high hit ratio masks bugs in **correctness and data isolation**.

**Core principle:** *Merge two input representations only when the business contract confirms they produce the same result, within the same context and the same logic version.*

Learning objectives:

1. Distinguish **unordered** parameters from parameters where order carries meaning.
2. Semantically canonicalize numbers, strings, booleans, dates/times, lists, and objects.
3. Consistently handle **absent, `null`, empty, and default** values.
4. Build a *canonical representation* before hashing or assembling a cache key.
5. Apply one consistent key rule across **Caffeine, Redis, and Spring Cache**, while verifying effectiveness and correctness.

## 2. A Cache Key Represents a Computation, Not Just a URL

Suppose the result is determined by:

\[
R = f(\text{tenant},\text{access permissions},\text{filters},\text{sorting},\text{pagination},\text{logic version},\text{current data})
\]

The cache stores a copy of `R`. Therefore, the key must include the inputs **that can change the result**. Source data changing over time is handled by TTL, invalidation, or revision/version; you do not always need to put the current timestamp into the key.

Let `N(x)` be the step that produces **effective inputs** and `E(x)` be the canonical encoding step that builds the key. We want:

- If `x` and `y` are genuinely business-equivalent, `E(N(x)) = E(N(y))`.
- If they can produce two different results, their pre-hash representations must differ. Hashing still carries a theoretical collision probability, though with a suitable cryptographic hash function this probability is extremely small.

Do not use "two requests look alike" as the definition of equivalence. Base it on how the service **actually parses, validates, applies defaults, and queries**.

### A Reliable Pipeline

~~~mermaid
flowchart TD
  A["Request / method arguments"] --> B["Parse per schema"]
  B --> C["Validate and determine semantics"]
  C --> D["Apply context-aware defaults"]
  D --> E["Canonicalize types, order, strings"]
  E --> F["Build versioned canonical structure"]
  F --> G["Stable encoding / hash if needed"]
  G --> H["Cache key"]
  H --> I["Caffeine or Redis via Spring Cache / app code"]
~~~

Do not reorder steps arbitrarily: for example, converting every value to a string before type parsing can turn `"false"` into a truthy value in some languages, or cause `"01"` and `1` to be handled contrary to the contract.

## 3. Canonicalizing Parameter Order

### 3.1. Order of Independent Query Parameter Pairs

For APIs where field order does not affect the result:

~~~http
GET /products?category=keyboard&page=2&size=20
GET /products?size=20&category=keyboard&page=2
~~~

Both URLs can become the same canonical structure:

~~~json
{
  "category": "keyboard",
  "page": 2,
  "size": 20
}
~~~

The right pipeline parses into **named fields**, determines the effective data, and then encodes in a fixed order (such as schema order or property-name order). Do not "lexicographically sort the raw URL string" and hope everything works.

Pay special attention to repeated parameters in a URL:

~~~http
GET /products?brand=A&brand=B
~~~

If the parser takes the **first value** or the **last value**, order can affect the outcome. Before canonicalizing, explicitly define which keys may appear multiple times and how they are handled.

### 3.2. Set-Like Lists: Sortable and Deduplicable

Suppose `brand` is a set filter: select products belonging to **A or B**, regardless of order or repetition:

~~~http
GET /products?brand=B&brand=A
GET /products?brand=A&brand=B&brand=A
~~~

Both can canonicalize to:

~~~json
{"brands":["A","B"]}
~~~

Here we are allowed to **deduplicate and sort** because the service defines `brands` as a *set*. Sort using a deterministic rule, such as canonicalized brand codes compared by Unicode code points or UTF-8 bytes; if multiple languages generate keys, they must use the exact same rule.

If the service uses occurrence count as a weight, or uses the first value as priority, then deduplicating or sorting as above is wrong.

### 3.3. Ordered Lists: Strictly Preserve Order

With multiple sort criteria, position determines priority:

~~~http
GET /products?sort=price:asc&sort=rating:desc
GET /products?sort=rating:desc&sort=price:asc
~~~

The first request prioritizes **price**, while the second prioritizes **rating**. Therefore they require two different keys. Likewise, element order must be preserved in processing pipelines, workflow steps, priority lists, and positional parameters.

| Input Type | Does Order Usually Matter? | When Is Canonicalizing Safe? |
| --- | --- | --- |
| Named object fields | No | Sort field names or write in fixed schema order |
| Filter `brands={A,B}` with set semantics | No | Sort + deduplicate after confirming semantics |
| `sort=[price:asc,rating:desc]` | Yes | Preserve order and encode position |
| Coordinates `[lat, lon]` | Yes | Preserve order, type, and unit |
| Positional function args `find(tenant,id)` | Yes | Bind names per function contract, do not sort by value |
| Repeated keys without a clear contract | Undefined | Parse/validate first; may reject invalid requests |

**Rule:** Sort only **commutative components**; do not sort every array just for "uniformity".

## 4. Type Canonicalization: Understand Business Results First

Converting everything to `String` seems simple yet easily causes logic collisions. `true`, `"true"`, `1`, or `"1"` might be identical in API A and different in API B. Canonicalization should happen after schema-aware parsing.

| Value Group | Common Pitfalls | Canonicalization Approach |
| --- | --- | --- |
| Integers | `"01"`, `1`, `1.0`, `+` sign | Parse to integer **if** schema allows; encode `1` in a single form |
| Decimals | `"1.50"`, `"1,50"`, `1.5`, comma/precision issues | Use exact decimal / minor units for money, define scale and encoding |
| Booleans | `"true"`, `"false"`, `"1"`, `"0"`, `1`, `0` | Accept only API-defined variants, then encode `true`/`false` |
| Strings | Whitespace, case sensitivity, composed/decomposed Unicode | Trim/case-fold/NFC **only when** search logic treats them as equivalent |
| Enums | `"asc"`, `"ASC"`, legacy/new aliases | Validate then map to canonical enum code, version-consistent |
| Dates/times | Time zone, offset, millis/nanos, calendar date | Distinguish `Instant` from `LocalDate`; standardize timezone and precision |
| Arrays/lists | Duplicates, order, element type | Preserve order or sort/dedup per actual semantics |
| Objects/maps | Key order, nested objects, missing properties | Encode recursively and handle missing/null/default cleanly |

### 4.1. Numbers: Avoid Arbitrary Representations

Suppose `page` is a non-negative integer. If the parser accepts both `page=01` and `page=1`, both strings have effective value `1`. After parsing and validating, encode deterministically as `int:1`.

However, if `productCode` is a string identifier, `"00123"` **differs from** `"123"`. Do not convert identifiers to numbers because leading zeros will be lost.

For money, avoid building keys from `double/float` when business logic uses exact decimals. Use `BigDecimal` normalized per business rules, or an integer in minor units:

~~~text
priceMinorUnits:int:150000
currency:enum:VND
~~~

Standardize how `1.0` and `1.00` are handled: treat them as equivalent only if the system also treats their scale as insignificant. Explicitly define handling for negative zero, non-finite values (`NaN`/`Infinity`), and range overflow errors. Avoid formatting with the host machine's locale decimal separator.

### 4.2. Strings: "Looking Alike" Does Not Guarantee Same Meaning

If the search API *actually* trims keywords, `q=%20ssd%20` and `q=ssd` can become one effective input. If search is case-sensitive, `q=SSD` and `q=ssd` must remain separate.

Unicode can represent the same character with different code point sequences. You may apply Unicode NFC **if** the source processing layer shares the same semantics; applying NFC solely in the cache when the search layer does not will produce wrong keys. Avoid arbitrarily stripping Vietnamese diacritics, changing case, collapsing spaces, or forcing every locale to one value.

For query URLs, parse/percent-decode according to a single defined rule. Some bytes carry specific meaning in signed URLs or paths; double-decoding/encoding or raw URL normalization can alter the resource.

### 4.3. Time: Instants and Calendar Dates Are Two Different Types

Two timestamps:

~~~text
2026-12-05T09:00:00+07:00
2026-12-05T02:00:00Z
~~~

refer to the same instant (*Instant*). If the business looks up events by instant, canonicalize to UTC at a fixed precision. If the filter is a **regional calendar date**, `2026-12-05` in Hanoi and in California are not automatically the same time interval.

Do not arbitrarily truncate milliseconds or round hours if source logic distinguishes that precision. For timezone-dependent data, the effective timezone must be part of the input structure.

## 5. Missing, Null, Empty, and Default Values

This is a frequent cause of missing or duplicate key variants. Four states can mean different things:

| Input | Representation | Possible Interpretation |
| --- | --- | --- |
| `page` omitted | *missing* | Apply current default |
| `page=null` | Protocol/schema `null` value | Could be error, reset, or apply default |
| `page=` | Empty string | Could be parse error or valid empty value |
| `page=0` | Explicit value | First page |

**Never assume** all four cases are identical. For example, in JSON PATCH, **omitting a property** usually means "keep unchanged", whereas `"nickname": null` may mean "delete nickname"; canonicalizing both into one key is wrong.

### 5.1. Merge Only After Applying Actual Defaults

Suppose the `GET /catalog/search` contract specifies:

~~~text
page: missing -> 0
size: missing -> 20
inStock: missing -> false
sort: missing -> [relevance:desc]
q: missing -> ""
~~~

Then:

~~~http
GET /catalog/search?q=ssd
GET /catalog/search?inStock=false&size=20&page=0&sort=relevance:desc&q=ssd
~~~

can share the same key **if** applying defaults in the service yields the exact same query and other conditions such as tenant, locale, and access permissions also match.

An empty string `q=` can be merged with an omitted `q` only if the parser and service explicitly define them as equivalent. `null` may not be permitted by the API at all. Do not "just coalesce everything to empty" merely to save keys.

### 5.2. Defaults Are Not Immutable Constants Over Time

Suppose release v1 defaults to `size=20`, while v2 changes to `size=50`. If keys for requests omitting `size` are built from the *raw request* without recording the effective size, the same key string can refer to two different result sets across releases.

Common solutions:

- **Resolve defaults before generating keys**: the key records `size=20` or `size=50` of the effective request.
- **Version the key schema/logic** when interpretation rules, search algorithms, filter behavior, or serialization change.
- For defaults depending on **tenant, locale, user, time, config, or feature flags**, include the deciding variable in the key **or** use an appropriate revision/invalidation; do not just take a global default.
- Ensure instances share the same rules during a *rolling deployment*, or use separate versioned namespaces.

### 5.3. Context-Dependent Defaults Must Partition Properly

If the default locale comes from `Accept-Language` or account settings, the same URL can return different language content. In that case the key must reflect the **effective locale**, not merely the locale explicitly written in the query.

Similarly, tenant is determined from the authentication context; never blindly trust `tenantId` sent by the client. If prices depend on customer tier, "same SKU" is not enough to share a cache entry. **Key hashing does not replace authorization checks.**

## 6. Canonical Representation: Structured Encoding to Avoid Key Collisions

Once you have effective inputs, the final step requires a **stable, deterministic, unambiguous** serialization. Two different structures must never accidentally collapse into the same string before hashing.

### 6.1. Why Naive String Concatenation Is Dangerous

~~~text
key = tenant + ":" + filter
~~~

Two pairs:

~~~text
tenant = "a:b", filter = "c"    -> "a:b:c"
tenant = "a",   filter = "b:c"  -> "a:b:c"
~~~

produce the same key despite being two different inputs. Changing the delimiter from `:` to `|` only moves the problem if the delimiter can appear inside values. Adding empty values, `null`, and nested arrays increases ambiguity further.

Stronger approaches:

1. Use a **schema-defined canonical format with type tags** for all fields, including array length, index, and contract-defined null/missing kinds.
2. Use **length-prefixing** for field and value bytes: `length + bytes`, avoiding reliance on delimiters.
3. If using JSON, do not assume ordinary object stringification across languages is canonical. Fixed rules are needed for property order, numbers, Unicode, null, and arrays; choose a canonical JSON standard followed by both sides.
4. Hash the canonical form with SHA-256 to keep keys compact and avoid placing long strings in the cache. **Fix canonicalization bugs before hashing**; hashing cannot rescue two distinct inputs that serialized identically.

Distinguish two concepts:

- **Semantic collision:** two differently meaning requests canonicalize to the same representation. This is a logic design bug.
- **Hash collision:** two distinct canonical representations happen to produce the same digest. With a sufficiently long cryptographic digest, this probability is very low though not strictly zero.

### 6.2. Sample Canonical Structure

After parsing and applying defaults, the logical content could be:

~~~json
{
  "schema": "catalog-search-key-v3",
  "scope": {
    "tenant": "42",
    "locale": "vi-VN",
    "priceTier": "retail"
  },
  "query": "ssd",
  "page": 0,
  "size": 20,
  "inStock": false,
  "brands": ["A", "B"],
  "sort": [
    {"field": "price", "direction": "asc"},
    {"field": "rating", "direction": "desc"}
  ]
}
~~~

In this example:

- Object properties are encoded in a fixed order or uniform canonical encoding.
- `brands` is a set, so it is sorted first; `sort` is a priority list, so **order is preserved**.
- `page` and `size` are integers; `inStock` is a boolean. Do not serialize everything as raw URL strings.
- `scope` captures the factors that alter the result and the sharing boundary.
- `schema` is the version of the **key rules**, not a TTL or the current time.

The actual key can be:

~~~text
catalog:search:v3:<sha256-of-canonical-bytes>
~~~

The angle-bracketed string is illustrative notation, not an actual digest. If multiple platforms call Redis, they must agree on the **exact canonical bytes and hash algorithm**; agreeing on field names alone is not enough.

## 7. Java Example: Generating Stable Keys for a Search Operation

The example below uses Java 17+. It takes an **`EffectiveSearch` already validated and with defaults resolved**. The code handles only the key-encoding step, since parsers and business contracts must be built per API.

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.List;
import java.util.TreeSet;

record SortRule(String field, String direction) {}

record EffectiveSearch(
    String tenantId, String locale, String priceTier, String query,
    int page, int size, boolean inStock,
    List<String> brandIds, List<SortRule> sort
) {}

final class CacheKeys {
    private CacheKeys() {}

    static String forCatalogSearch(EffectiveSearch x) {
        // Contract: x is non-null, validated, defaults already resolved;
        // tenant, locale, query, enum values and strings already normalized.
        try {
            MessageDigest d = MessageDigest.getInstance("SHA-256");
            part(d, "schema", "catalog-search-key-v3");
            part(d, "tenant:string", x.tenantId());
            part(d, "locale:string", x.locale());
            part(d, "priceTier:enum", x.priceTier());
            part(d, "query:string", x.query());
            part(d, "page:int", Integer.toString(x.page()));
            part(d, "size:int", Integer.toString(x.size()));
            part(d, "inStock:bool", Boolean.toString(x.inStock()));

            // brands are a SET by this endpoint's business contract.
            List<String> brands =
                List.copyOf(new TreeSet<>(x.brandIds()));
            part(d, "brandCount:int", Integer.toString(brands.size()));
            for (int i = 0; i < brands.size(); i++) {
                part(d, "brand[" + i + "]:string", brands.get(i));
            }

            // sort is an ORDERED list; preserve each position.
            part(d, "sortCount:int", Integer.toString(x.sort().size()));
            for (int i = 0; i < x.sort().size(); i++) {
                SortRule rule = x.sort().get(i);
                part(d, "sort[" + i + "].field:enum", rule.field());
                part(d, "sort[" + i + "].direction:enum", rule.direction());
            }
            return "catalog:search:v3:" +
                HexFormat.of().formatHex(d.digest());
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }
    }

    private static void part(MessageDigest d, String name, String value) {
        bytes(d, name);
        bytes(d, value);
    }

    private static void bytes(MessageDigest d, String text) {
        byte[] utf8 = text.getBytes(StandardCharsets.UTF_8);
        // 32-bit signed length, big-endian, followed by exact UTF-8 bytes.
        d.update(ByteBuffer.allocate(4).putInt(utf8.length).array());
        d.update(utf8);
    }
}
~~~

**Key points to understand in the example:**

1. `EffectiveSearch` reflects **effective parameters**, not an arbitrary-order `Map<String,String>` from the HTTP request.
2. Field names carry a **type tag** (`:int`, `:bool`, `:string`, `:enum`); every name and value is encoded with its UTF-8 byte length followed by the content. This eliminates delimiter confusion and preserves data boundaries.
3. `TreeSet` is used for `brandIds` because the contract defines it as a set. Use it only when IDs are already canonicalized, contain no `null`, and natural ordering matches the chosen rule.
4. `sort` is encoded by position; changing order changes the digest.
5. `tenantId`, `locale`, and `priceTier` are included in the digest. In a real system, add any other dimension affecting the result such as authorization, market, or feature/config revision; choosing these dimensions is a business decision.
6. The code does not check for excessive length or invalid values because those must be rejected during prior validation. Bound request size, element count, and field lengths to protect resources.

Because a digest prevents operators from inspecting the key's origin, emit metrics by **cache type**, schema version, and anonymized tenant/segment where needed; do not log full sensitive data. Hashing is generally not a protection mechanism for low-entropy data, since inputs can be guessed.

## 8. Connecting the Key Generator to Caffeine, Redis, and Spring Cache

### 8.1. Caffeine and Redis: Same Rules, Different Storage

~~~java
String key = CacheKeys.forCatalogSearch(effectiveSearch);

// L1 Caffeine: key used within a single JVM.
ProductSearchResult local = caffeineCache.getIfPresent(key);

// L2 Redis: other applications can reuse the same key.
// redisTemplate.opsForValue().get(key);  // illustrative API
~~~

One key-generation function can be reused across both L1 and L2. Yet **using the same key does not automatically guarantee freshness**: when the DB changes, both each instance's Caffeine cache and Redis must follow the designed TTL/invalidation mechanism. If Redis is evicted while Caffeine still holds an old copy, Caffeine can keep serving it until the local entry expires or is evicted.

Adding two cache managers also does not automatically create an L1 → L2 cache. If implementing a multi-tier chain, you must explicitly build/test the lookup flow, cache population, lifetimes, invalidation events, and fallback logic.

### 8.2. Spring Cache: Run Key Generator Only After Resolving Defaults

In Spring Cache, you can provide a custom `KeyGenerator` bean:

~~~java
@Configuration
@EnableCaching
class CachingConfig {
    @Bean("catalogSearchKeyGenerator")
    KeyGenerator catalogSearchKeyGenerator() {
        return (target, method, params) ->
            CacheKeys.forCatalogSearch((EffectiveSearch) params[0]);
    }
}

@Service
class CatalogSearchService {
    @Cacheable(
        cacheNames = "catalogSearch",
        keyGenerator = "catalogSearchKeyGenerator"
    )
    public ProductSearchResult search(EffectiveSearch effectiveSearch) {
        // Compute result from the source of truth on cache miss.
        return fetchFromDatabase(effectiveSearch);
    }
}
~~~

This snippet is condensed and assumes `ProductSearchResult` and `fetchFromDatabase` exist. Add the corresponding Spring imports and configure `CacheManager` for the actual provider. `EffectiveSearch` must be constructed before calling `search(...)`; if defaults are applied **inside the method body** after Spring Cache has already computed the key, the generator will not see the effective values.

Additional notes:

- `@Cacheable` works through a Spring proxy; calling the method directly from the same bean (*self-invocation*) typically bypasses interception.
- When multiple methods in a bean share a generator, define a parameter contract or differentiate by method; the generator above **only works for methods whose first parameter is `EffectiveSearch`**.
- `cacheNames` is a logical namespace; if different methods, result types, or schema versions share a namespace, ensure keys partition them completely.
- `@CacheEvict`, DB commit timing, TTL, and value serialization must be designed consistently with the key. Writing source data and then deleting the cache can still race with a miss request reading an older value.

## 9. Reference Table: Cases That Must Share vs. Separate Keys

Assume the example API contract: `page` defaults to `0`, `size` defaults to `20`, `inStock` defaults to `false`, `sort` defaults to `relevance:desc`, `q` is trimmed, `brands` is a set of canonicalized codes, and `sort` is an ordered list.

| Request A | Request B | Same Key? | Reason |
| --- | --- | --- | --- |
| `?q=ssd&page=0` | `?page=0&q=ssd` | **Yes** | Independent query field order |
| `?q=ssd` | `?q=ssd&size=20&page=0&inStock=false` | **Yes** | Identical effective defaults |
| `?brand=B&brand=A` | `?brand=A&brand=B&brand=A` | **Yes** | `brand` is a set; deduplication is valid |
| `?sort=price:asc&sort=rating:desc` | `?sort=rating:desc&sort=price:asc` | **No** | Different sort priority order |
| `?page=1` | `?page=01` | **Yes**, if parser accepts `01` | Same effective integer `1` |
| `?q=%20ssd%20` | `?q=ssd` | **Yes** | Example API trims `q` |
| `?q=SSD` | `?q=ssd` | **Depends** | Merge only if search is truly case-insensitive |
| `?minPrice=0` | No `minPrice` | **Depends** | Do not merge if "no price filter" differs from "price ≥ 0" |
| Tenant A, same query | Tenant B, same query | **No** | Independent data scopes |
| Same request before/after changing `sort` interpretation | Same raw URL | **Must separate via appropriate revision/version** | Logic differs; old cache entries may no longer be valid |

Do not include every field "just to be safe" if it does not affect the result; doing so increases cardinality and lowers the hit ratio. However, **if two values have not been proven equivalent**, prefer keeping distinct keys until a clear contract is established.

## 10. Testing Canonicalization and Avoiding Wrong Equivalences

A unit test suite for a key generator must verify both directions:

- **Equivalent inputs → same key:** reordering independent query params, explicit vs. omitted defaults, reordering set items, valid integer formats accepted by the parser.
- **Different semantics → different key:** changing tenant, role/segment when it affects output, reordering sort criteria, changing page, changing schema version, changing meaningful values.

Illustrative test pseudocode:

~~~java
// normalizeRequest() must use the SAME parser and default rules as production.
assertEquals(
    key(normalizeRequest("?brand=B&brand=A&page=0")),
    key(normalizeRequest("?brand=A&brand=B&brand=A"))
);

assertNotEquals(
    key(normalizeRequest("?sort=price:asc&sort=rating:desc")),
    key(normalizeRequest("?sort=rating:desc&sort=price:asc"))
);

assertNotEquals(
    key(normalizeRequest("?page=1", tenantA)),
    key(normalizeRequest("?page=1", tenantB))
);
~~~

This illustrates function names at the design level, not runnable Java tests. Add cases that can break the contract:

1. **Missing/null/empty/default:** test rejected inputs too, not only valid ones.
2. **Data types:** `"01"`, max/min integers, decimals, negative signs, boolean aliases, composed and decomposed Unicode strings, locale/timezone.
3. **Nested collections:** set order changes while key stays stable; ordered list position changes producing different keys; large element counts; values with `:`, `|`, Unicode, and empty strings.
4. **Property-based testing:** generate many permutations/variants of the same filter; assert keys remain invariant under allowed transformations.
5. **Cross-language golden vectors:** for the same canonical structure, Java/Go/Node.js produce identical bytes and digests; store fixed vectors to catch UTF-8, numeric, date, enum, or canonical JSON differences.
6. **Integration:** invoke through the real Spring proxy, verify Caffeine/Redis hits, test update behavior, TTL, and cache misses; do not infer end-to-end behavior from key unit tests alone.

**Do not rely on "different keys in a few tests" as proof against collisions.** For high-correctness systems, protect with typed schemas, validation, unambiguous serialization, permission isolation, and invariant tests on business logic.

## 11. Operations: Properly Canonicalized Caches Can Still Underperform

Canonicalization improves hit ratio by merging equivalent requests, yet it can hurt the system if canonicalization burns excessive CPU or key cardinality remains huge.

Monitor at least:

| Metric | What to Look For |
| --- | --- |
| Hit/miss ratio by cache, key schema, and endpoint | Are useless input variations splitting one result into many keys? |
| Key count and cardinality distribution by tenant/locale/segment | Are unnecessary dimensions or individual users leaking into keys? |
| Lookup p50/p95/p99 and key generation time | Is parse/normalize/hash overhead erasing caching gains? |
| Redis memory/eviction; Caffeine estimated size, eviction/heap | Do combination counts, value sizes, or TTLs need tighter bounds? |
| Database QPS and query latency on cache miss | Does a higher hit ratio actually reduce source load? |
| Invalidation/stale/error rates | Is a result-changing field missing from the key or eviction flow? |

### Changing Canonicalization in Production

If v2 encodes `brands` in request order while v3 treats `brands` as a set, deploying new code against a shared Redis with old code can cause unexpected misses or invalid reuse. A controllable rollout is to switch the namespace from `catalog:search:v2` to `catalog:search:v3`, monitor hit ratio and cold misses, and let old keys expire via TTL or delete them on schedule.

If one key source feeds multiple tiers, coordinate rollouts across Caffeine, Redis, and Spring Cache. When incrementing versions, old keys do not vanish automatically and keep occupying memory until expiration or eviction. For mutable data, invalidation from the source of truth is still necessary; canonicalization **does not replace TTL, eviction, stampede protection, or consistency mechanisms**.

Keys containing sensitive scope data should be protected from casual logging/debugging. Do not put access tokens, emails, card numbers, or private info into key names unnecessarily; hashing a key does not automatically make data safe. Cached results must still pass authorization checks on every access path.

## 12. Hands-On Exercise: Design a Verifiable Canonicalizer

A ticket search system has inputs:

~~~text
tenantId, origin, destination, departureDate, timezone,
passengers, cabinClass, sort, currency, page, pageSize
~~~

Assumed requirements:

- `origin` and `destination` are strict airport codes; do not strip leading zeros if codes contain digits.
- `departureDate` is a **local date** at the departure region, not a UTC `Instant`.
- `passengers` is a list of travelers with ticket types and ages; the system must determine whether traveler order affects pricing.
- `sort` consists of multiple criteria ordered by priority.
- `pageSize` defaults to `25`; `currency` defaults to account preference.
- `tenantId` comes from the authenticated session.

Work through step by step:

1. Write the data-type schema and **semantics** for each field, especially lists.
2. Specify parsing rules, rejected values, default resolution, and contexts required in the key.
3. Construct `EffectiveSearch`, then encode in a fixed order with schema version and clear value boundaries.
4. Write three pairs of requests that **must share a key** and three pairs that **must produce different keys**, explaining via business outcomes.
5. Integrate that key into a cache layer, test miss/hit, change a default, and roll out a new version; measure hit ratio, p95/p99, and source QPS.

**Self-check questions:** If two requests differ in raw URL yet share effective parameters, when must they still get separate keys? If the default changes from `pageSize=25` to `pageSize=50`, which key component must change? If Spring Cache computes the key *before* the service resolves defaults, what can go wrong?

You have completed the exercise when you can explain **why two inputs may or may not share a cached copy**, implement a verifiable canonical representation, and keep that rule consistent across cache layers. This lays the foundation for high-precision key design, TTL/invalidation control, avoiding redundant load, and measuring operational effectiveness in **DATA_CACHING**.
