# Key Design for Search, Sorting, and Pagination

## 1. The Integration Problem: One Query, Many Representations, One Correct Cache Result

In the **Integrated Practice** chapter of **DATA_CACHING**, we apply cache keys to an error-prone feature: **search, sorting, and pagination**. The module's goal is to reduce latency and data source load while controlling **correctness, freshness, and capacity**, so keys must accurately represent query semantics.

A catalog API may receive:

~~~http
GET /products/search?q=keyboard&category=accessories&brand=acme
    &sort=price,asc&sort=name,asc&page=2&size=20
    &locale=vi-VN&currency=VND
~~~

Two requests may be written differently yet mean the exact same thing:

~~~text
Request A:
  q = "  keyboard "
  category = ["accessories", "audio"]
  sort = [price ASC, name ASC]
  page = 2, size = 20

Request B:
  q = "keyboard"
  category = ["audio", "accessories"]
  sort = [price ASC, name ASC]
  page = 2, size = 20
~~~

If category is an unordered OR filter set, A and B are equivalent and should produce the same key after canonicalization. Conversely, if sort order is reversed, page/size differs, locale/currency differs, or tenant differs, results can differ and **must produce different keys**.

### 1.1. Request Flow Diagram

~~~mermaid
flowchart TD
    REQ["HTTP search request"] --> AUTH["Authenticate and authorize"]
    AUTH --> PARSE["Parse typed query"]
    PARSE --> NORM["Normalize only semantics-preserving fields"]
    NORM --> KEY["Build canonical SearchKey"]
    KEY --> CACHE{"Caffeine L1 / Redis L2"}
    CACHE -- HIT --> VALID["Validate scope, revision, freshness"]
    CACHE -- MISS --> SRC["Search DB / search index"]
    SRC --> PAGE["Apply stable sort and pagination"]
    PAGE --> PUT["Populate cache with TTL/version"]
    PUT --> RESP["Return page response"]
    VALID --> RESP
~~~

A key is the **identifier of a reusable result**. It must reflect every input that alters the result or permission to view it. Omitting a dimension causes semantic cache collisions; cramming every unstable detail into the key causes cardinality explosion and near-zero cache HITs.

### 1.2. Practice Objectives

After this lesson, you will be able to:

1. Distinguish request URL, query plan, cache key, and physical Redis key.
2. Normalize queries/filters without altering search semantics.
3. Design keys incorporating tenant, access permissions, locale, currency, sort, and pagination.
4. Guarantee stable sorting using a unique tie-breaker.
5. Choose between offset pagination and cursor/keyset pagination and understand cache-key impacts.
6. Canonicalize maps, sets, nulls, defaults, and data types before serialization.
7. Use hashes/schema versions to create compact, cross-JVM deterministic keys.
8. Apply Spring Cache, Caffeine, and Redis under a unified key contract.
9. Handle invalidation when the source/search index changes.
10. Test equivalence, isolation, pagination stability, cardinality, and stale results.
11. Measure source QPS, hit rate, p95/p99, and memory to evaluate key design.
12. Build a lab that can be implemented, measured, and verified.

## 2. Cache Keys Represent Semantics, Not Raw URL Strings

### 2.1. Four Distinct Layers

| Layer | Example | Role |
| --- | --- | --- |
| HTTP request | Query params, headers, authenticated principal | Client input |
| Normalized query | Typed filters, canonical sort, page/cursor | Parsed query meaning |
| Logical cache key | Tenant + query + filters + sort + page + version | Result identifier |
| Physical cache key | Prefix + hash/canonical encoding | Key stored in Caffeine/Redis |

Do not routinely use raw URLs as keys. URLs vary in parameter order, percent-encoding, whitespace, repeated parameters, defaults, or non-deterministic cursor tokens. Two different URL strings do not guarantee different queries; two identical URLs do not guarantee identical access rights if responses depend on the authenticated principal.

### 2.2. Two Opposite Mistakes

**Under-specified key:**

~~~text
search:keyboard:page=0:size=20
~~~

Without tenant, locale, currency, or sort, distinct queries collide on the same entry.

**Over-specified key:**

~~~text
search:<raw-url-with-random-trace-id-and-request-timestamp>
~~~

Every request generates a unique key despite unchanged query semantics, crushing hit rates and inflating Redis memory. Request IDs, trace IDs, and transport headers that do not alter results do not belong in the key.

### 2.3. Design Principles

A sound cache key must be:

- **Complete:** includes every dimension that can alter results or access permissions.
- **Canonical:** semantically equivalent inputs produce the same representation.
- **Deterministic:** all JVMs/versions authorized to share the cache generate identical keys.
- **Unambiguous:** free of collisions caused by delimiters or ambiguous serialization.
- **Bounded:** query/filter/page sizes are capped to prevent unbounded key/value cardinality.
- **Versioned:** changes to query semantics, analyzers, or schemas isolate namespaces cleanly.
- **Safe:** exposes no secrets/PII via key names, metrics, or logs.

Not every endpoint belongs in a cache. Heavily personalized, high-cardinality, or strongly consistent queries may be poor candidates for full-page result caching.

### 2.4. Query Result Cache vs. Entity Cache

A **search result cache** typically stores a page of results, an ID list, total count, or query projection. An **entity/object cache** stores a single product by ID/revision.

~~~text
Search result:
  key = tenant + query + filters + sort + page/cursor
  value = [product IDs/projections, total, snapshot metadata]

Entity cache:
  key = tenant + product ID + entity revision
  value = Product DTO
~~~

When a product changes, its entity key invalidates easily by ID; however, many search result keys may contain that product, and total counts or sort positions may also shift. Never treat both layers with a single simplistic key scheme.

### 2.5. Cache Each Result Page or the Entire ID Set?

Two strategies exist:

- **Cache per page:** the value holds only one page, total count, and metadata. Keys must include offset/cursor and page size. Individual entries are smaller, though page variants multiply.
- **Cache result set/ordered IDs:** the key holds query/filter/sort/snapshot; pages are sliced from the list. This can cut repeated searches, yet values grow large and risk memory/result-count limits.

A system with millions of matches should not cache all IDs merely to serve page 0. Choose based on cardinality, access patterns, payload size, and source cost.

## 3. Identifying Every Dimension That Changes Results

### 3.1. SearchKey Component Matrix

| Dimension | Example | When Required |
| --- | --- | --- |
| Cache region/schema version | `search-page:v3` | Always include namespace/version |
| Trusted tenant scope | `tenant=t17` | Data/visibility depends on tenant |
| Authorization scope/version | Role/policy epoch | Results differ by permission |
| Locale/language | `vi-VN` | Text, collation, or labels differ |
| Currency/price list | `VND`, contract tier | Displayed prices depend on currency/price list |
| Normalized query | `keyboard` | Text search |
| Filters | category, brand, availability | Every filtering condition |
| Sort specification | price ASC, id ASC | Result ordering |
| Pagination | page/offset/limit or cursor | Returned slice |
| Snapshot/index generation | index generation 482 | Consistency and freshness |
| Search analyzer version | analyzer-v5 | Tokenization/normalization changes |
| Projection/fields | card vs full DTO | Response fields differ |
| Feature/config version | ranking-v2 | Ranking/features affect results |
| Time bucket/timezone | date range, local day | Results depend on time |

Not every key needs every dimension if it does not affect the value. Still, dropping a dimension must be justified by semantics and tests, never by assuming "they are usually the same."

### 3.2. Tenant Must Come from a Trusted Security Context

If an API accepts `tenantId` from a query parameter without checking caller permission for that tenant, putting the parameter in the cache key will not fix the authorization bug. Resolve tenant scope from authenticated context/membership checks and pass it into the key factory as a **trusted scope**.

~~~text
caller token -> authenticate
              -> resolve allowed tenant
              -> authorize requested search
              -> build key with trusted tenant
              -> cache lookup
~~~

Never put the only permission check inside a `@Cacheable` method body that a HIT can bypass. Cache-key isolation is defense-in-depth, not a replacement for authorization.

### 3.3. Authorization Scope: Role, Permission Epoch, or User ID?

If everyone in a tenant sees the same public catalog, tenant scope may suffice. If results are filtered by role/entitlements, include **authorization scope/version** in the key or scope per user when truly necessary.

Example:

~~~text
tenant=t17, policyEpoch=41, roleScope=buyer
tenant=t17, policyEpoch=42, roleScope=buyer
~~~

After permissions change, a new policy epoch creates a fresh namespace or forces revalidation. Keying solely by tenant could leak IDs visible only to broader roles. Keying every query by raw user ID explodes cardinality. An opaque permission-scope fingerprint with an explicit lifecycle can help; fingerprints still do not replace actual permission checks.

### 3.4. Locale, Timezone, and Collation

Locale can alter:

- Text fields being searched.
- Accent/case folding.
- Alphabetical sort/collation.
- Labels and response representations.
- Date rules if a filter means "today" in a local timezone.

If only outer display labels change, locale might stay out of the result-set key while belonging in a projection cache. If the search index uses locale-specific analyzers, include locale/analyzer version in the key. Local date filters should canonicalize into instant ranges per agreed timezone semantics rather than treating `2026-12-05` globally as one identical interval.

### 3.5. Currency and Price List

A query sorted by price can vary by currency, exchange-rate snapshot, tenant contract price list, or VAT rules. Including only `sort=price,asc` is insufficient when prices depend on currency/price lists.

If exchange-rate changes must appear immediately, include rate revision or avoid long TTLs on prices. If prices are display-only within a freshness window, include price-list version/rate bucket per contract.

### 3.6. Projection and Feature/Ranking Version

If one API returns `ProductCard` and another returns full product details, never share a key when schemas/projections differ. Ranking algorithms or feature flags that reorder results also change the query output. Use finite **projection ID/ranking version** values rather than raw headers or entire request metadata dumps.

### 3.7. Time-Dependent Queries

Queries like `availableNow`, "trending this hour", or "deal ends today" depend on time. Putting exact per-request timestamps into the key destroys HITs; omitting time altogether serves expired deals. Choose a meaningful **time bucket** (e.g., minute/hour) or explicit expiry/freshness rules aligned with business semantics.

### 3.8. Source/Index Revision and Freshness

With asynchronously updated search engines, DB commit rev11 does not guarantee the search index has refreshed. Cache keys can include `indexGeneration` or snapshot IDs to avoid mixing index generations. Advance the generation only after the search backend makes the data visible per consistency contract; advancing too early causes the new key to cache stale results.

## 4. Normalizing Query Text Without Changing Search Semantics

### 4.1. Trim Whitespace Only When Semantics Allow

If the analyzer strips leading/trailing whitespace, `" keyboard "` and `"keyboard"` canonicalize to the same query. Internal whitespace, however, may matter for phrase searches, quoted expressions, or token boundaries. Never strip whitespace or punctuation arbitrarily.

### 4.2. Unicode Normalization and Case Folding Must Match the Search Analyzer

Visually identical strings can have different Unicode code point sequences (e.g., decomposed vs. precomposed diacritics). NFKC/NFC/case folding help canonicalize, yet **apply only transformations the search engine itself uses**. Never strip Vietnamese diacritics if the analyzer distinguishes accents; never rely on the default JVM locale for case folding.

### 4.3. Intentional Canonicalizer Example

~~~java
public final class QueryNormalizer {
    private final Locale searchLocale;

    public QueryNormalizer(Locale searchLocale) {
        this.searchLocale = searchLocale;
    }

    public String normalize(String raw) {
        if (raw == null) {
            return "";
        }
        String unicode = Normalizer.normalize(
            raw, Normalizer.Form.NFC);
        String trimmed = unicode.strip();
        return trimmed.toLowerCase(searchLocale);
    }
}
~~~

This example assumes the search contract confirms **case-insensitivity under that locale** and NFC/strip match the analyzer. Never apply one global canonicalizer across every language or query type. For query syntaxes with quoted phrases, operators, or case-sensitive tokens, parse into an AST/query model before normalizing.

### 4.4. Distinguish Absent, Empty, and Null

These inputs can have distinct semantics:

~~~text
category absent     -> no category filter
category=[]         -> zero categories selected?
category=null       -> client explicitly sent null?
q absent            -> browse/default query
q=""                -> match all or invalid?
q=" "               -> normalized empty?
~~~

The API must specify behavior explicitly. If absent and empty are equivalent, the canonicalizer maps them to one form. If they differ, the key must preserve the distinction. Never let framework binding collapse everything to null and accidentally merge distinct queries.

### 4.5. Numeric/Date Values Need Canonical Forms

- Decimal price filter: `10.0` and `10.00` mean the same if scale doesn't matter; normalize to domain precision.
- Currency: monetary amounts cannot be normalized separately from currency.
- Instant: serialize as UTC ISO-8601 or epoch at a defined precision; prevent host timezone drift.
- Local date: requires timezone when ranges represent local days.
- Range: distinguish inclusive/exclusive bounds; `[10,20]` differs from `(10,20]`.
- Boolean/default: `false` differs from absent if default semantics differ.

### 4.6. Query Length and Syntax Limits

Enforce max query length, filter term count, sort term count, and page size limits. Overly long queries or broad wildcard regexes tax the search engine, inflate key cardinality, and resist caching. Validate query AST/operator allowlists before cache lookup; never splice raw queries into dynamic SQL fragments or sort columns.

### 4.7. Do Not Normalize on Irrelevant Transport Headers

Trace ID, request ID, User-Agent, connection ID, header order, and client timestamps normally do not affect search results. Exclude them from the key. If a header genuinely changes representation (e.g., API version or locale), include the **validated semantic value**, not raw headers.

## 5. Canonicalizing Filters and Collections by Semantics

### 5.1. Filter Maps Need Deterministic Ordering

Two maps with identical entries but different insertion orders must produce the same canonical form if map order does not affect the query:

~~~text
A = {brand=acme, category=audio}
B = {category=audio, brand=acme}
~~~

Never rely on `HashMap.toString()` or map iteration order to build keys. Use sorted maps or explicit field ordering.

### 5.2. Set Filters vs. Ordered Filters

If `category IN (audio, accessories)` is a set, value order is irrelevant:

~~~text
category=[audio, accessories]
category=[accessories, audio]
=> same canonical filter
~~~

However, a filter like "boost brands in priority order" may be an ordered list:

~~~text
boost=[acme, zen]
boost=[zen, acme]
=> different query semantics, different key
~~~

The canonicalizer must know whether each field is **set-valued** or **ordered**. Never sort every list blindly.

### 5.3. Filters Require Typed Operators

Storing `field=value` is not enough. These conditions differ:

~~~text
price > 100
price >= 100
price IN [100, 200]
price BETWEEN [100, 200] inclusive
price BETWEEN (100, 200] exclusive/inclusive
~~~

Keys must capture operator, normalized values, inclusivity, and field type. For nested filters, parse into a structured AST; if AND children commute, canonicalize child order, while preserving OR/priority/ranking semantics. Reorder AST nodes only when proven equivalent under the query engine.

### 5.4. Repeated Query Parameters Have Specific Semantics

HTTP query:

~~~http
?category=audio&category=accessories
~~~

may mean OR in one API, AND in another, or a validation error. Similarly `tag=a,b` may differ from `tag=a&tag=b`. Parse per API contract before building the key; never collapse repeated params into a set if the backend treats them as ordered or AND.

### 5.5. Defaults Must Be Canonicalized Deliberately

If the API defaults to `sort=createdAt,desc` when sort is omitted, an omitted-sort request and an explicit-default request return identical results. Map both to the same typed `SortSpec` before key creation. If the default sort changes across API versions, bump the **key schema/query semantics version** to avoid reading stale entries.

### 5.6. Canonical Filter Model Example

~~~java
enum FilterOperator {
    EQ, IN, GT, GTE, LT, LTE, RANGE
}

record FilterTerm(
    String field,
    FilterOperator operator,
    List<String> canonicalValues,
    boolean lowerInclusive,
    boolean upperInclusive
) {}

record SortTerm(
    String field,
    String direction,
    String nullOrder,
    String collation
) {}
~~~

Strings in the example should be validated and mapped from real enums/allowlists. Never accept arbitrary client-supplied field/operator names to concatenate SQL or search queries. `canonicalValues` must use type-appropriate representations (decimal precision, UTC instant, currency, case policy).

### 5.7. Canonicalization Is a Testable Transformation

| Type | Canonical Form | Failure If Done Wrong |
| --- | --- | --- |
| Set of categories | Unique sorted values | Different keys for same set |
| Ordered ranking list | Original validated order | Merges queries with different priorities |
| Decimal amount | Fixed domain scale + currency | `10.0`/`10.00` mismatch or currency collision |
| Instant | UTC + fixed precision | JVM timezone alters keys |
| Local date | Date + timezone/range semantics | "Today" differs across timezones |
| Boolean | `true`/`false` | Absent and false conflated |
| Range | Operator + bounds + inclusivity | Range semantics collision |
| Enum | Stable external code | Enum rename unintentionally changes keys |

## 6. Sort Specifications Must Be Complete and Deterministically Ordered

### 6.1. Sort Order Is Part of the Result

~~~text
sort=price ASC, name ASC
sort=name ASC, price ASC
~~~

These two queries have different precedence, so keys must differ. Sort terms form an **ordered list**, never sorted alphabetically during canonicalization like set filters.

### 6.2. Allow Only Defined Sort Fields

Clients may send `sort=price,asc`, yet the backend must map from an allowlist:

~~~java
enum ProductSortField {
    PRICE, NAME, CREATED_AT, POPULARITY, PRODUCT_ID
}

enum Direction {
    ASC, DESC
}
~~~

Map enums to fixed database columns/search fields. Never interpolate raw client strings into SQL `ORDER BY`, since parameter binding does not apply to column identifiers. Validate direction/null ordering/collation and reject invalid fields.

### 6.3. A Unique Tie-Breaker Stabilizes Pagination

Sorting by price produces ties when multiple products share the same price. In this query:

~~~sql
ORDER BY price ASC
LIMIT :limit OFFSET :offset
~~~

order among equal-priced rows is unguaranteed without a tie-breaker. One execution may place row X on page 2, another on page 3. Enforce a stable sort:

~~~sql
ORDER BY price ASC, product_id ASC
LIMIT :limit OFFSET :offset
~~~

The key must include the **entire sort tuple**, including tie-breaker and direction. Specify `NULLS FIRST/LAST` for nulls and collation/analyzer for text; never let DB collation upgrades silently alter results without changing keys.

### 6.4. The Tie-Breaker Need Not Always Be ID

Use a unique, immutable field with total ordering. It can be composite `(created_at, id)` if `created_at` is non-unique; the final element must uniquely distinguish every row. If the tie-breaker can mutate on updates, cursor/page consistency becomes hard to maintain.

### 6.5. Relevance/Ranking Sorts Need Versions

Search engines sort by score/relevance; scores depend on analyzers, models, feature flags, or index snapshots. Keys should include **ranking algorithm version**, analyzer/index generation, and any tuning parameters that alter ordering. Never reuse a single `sort=relevance` string across model versions.

### 6.6. Permission-Dependent or Sensitive Sort Fields

If users may sort only by fields permitted for their role, validate permissions before querying and caching. Never allow cached sorted IDs from a broader role to be served to a narrower role. Include permission scope/version whenever sort order or result membership depends on permissions.

### 6.7. Sample Sort Normalization

~~~text
Input:
  sort=price,ASC
  sort=productId,asc

Canonical:
  [PRICE:ASC:NULLS_LAST:NUMERIC,
   PRODUCT_ID:ASC:NOT_NULL:IDENTITY]
~~~

Null/collation conventions here are illustrative. Normalize casing of direction/field against allowlists; **never alter term order**. If the system appends `productId ASC` as a tie-breaker, append it before key creation so all callers share the same stable order.

### 6.8. Sort Keys Must Match Query Execution

If the key states `NAME ASC COLLATION vi-VN`, the query engine must actually execute with that collation. Never stamp metadata in the key while running SQL with a different default collation. Test with fixtures containing diacritics, mixed casing, and equal-weight strings.

## 7. Pagination: Offset, Keyset, and Cursor Produce Different Keys

### 7.1. Offset Pagination Requires Page and Size

With zero-based page indexes:

~~~text
page=0, size=20 -> offset=0
page=1, size=20 -> offset=20
page=2, size=20 -> offset=40
~~~

Page number/offset and page size determine the returned slice; **both must appear in the page cache key**. Page 2 size 20 differs from page 2 size 50. Enforce a max page size to block oversized response requests.

### 7.2. Deep Offsets Can Tax the DB Even When Overall Cache HIT Is High

`OFFSET 100000 LIMIT 20` can force the DB/search engine to scan and discard many rows depending on the query plan. Caching helps only if that page is warm; deep pages are rarely requested, causing expensive long-tail MISSes. Measure latency across offset buckets, index/query plans, and source work. Do not cache arbitrary page numbers without bounds.

### 7.3. Keyset Pagination Uses the Sort Tuple

When sorting by `createdAt DESC, productId DESC`, the cursor position may look like:

~~~json
{
  "createdAt": "2026-12-05T03:00:00Z",
  "productId": 4821
}
~~~

Next page query:

~~~sql
WHERE (created_at, product_id) < (:cursorCreatedAt, :cursorId)
ORDER BY created_at DESC, product_id DESC
LIMIT :pageSize
~~~

This illustrates a database supporting row-value comparisons; for nulls, mixed directions, or other dialects, adjust the predicate accordingly. The cursor encodes **all sort fields and the tie-breaker**. Keys must include canonical cursor position and page size, along with query/filter/sort/snapshot context.

### 7.4. An Opaque Cursor Token Is Not Necessarily the Canonical Position

An API might issue a signed token holding sort values, query fingerprint, expiry, and snapshot. Tokens can differ byte-for-byte due to nonces or signature rotation for the exact same position. Validate/decode the token, verify signature and scope, then build the cache key from the **canonicalized semantic cursor state**, not the raw non-deterministic token string.

If cursor tokens act as bearer capabilities, do not log them or put full tokens in metrics. Never accept a cursor belonging to a different tenant/filter/sort.

### 7.5. Bind Cursors to Query and Access Scope

A valid cursor must bind to tenant/auth scope, normalized query and filters, sort tuple/direction/null policy, page size/max window, index/snapshot generation where applicable, plus expiry/version/signature. If a client passes a cursor from `category=audio` to `category=video`, reject it. If a role is revoked, old cursors must not bypass authorization.

### 7.6. Inserts/Deletes Between Pages Cause Duplicates or Skips

Non-snapshot offset pagination shifts when rows are inserted/deleted before the offset. For instance, page 0 returned rows 1–20; a new row inserts at the top before page 1; offset 20 may repeat row 20 or skip row 21 depending on DB ordering. Keyset pagination is more stable across the sort tuple, yet still needs snapshot semantics if updates to sort fields move rows.

When consistent search sessions are required, use snapshot/index generation/point-in-time handles if supported by the backend and include snapshot identity in cursor/key. If eventual pagination is acceptable, document that pages reflect data as of each request.

### 7.7. Page Responses Usually Include Both Items and Total Count

~~~json
{
  "items": ["..."],
  "page": 2,
  "size": 20,
  "totalElements": 4832,
  "hasNext": true,
  "snapshot": "idx-482"
}
~~~

`totalElements` may come from a separate query with its own cost. If page items and total count have different freshness, do not cache them together as one immutable value without revision/snapshot alignment. On an eventual search index, total count may change after a refresh even when a page's IDs remain identical.

### 7.8. Page Size and Total Count Need Guardrails

Enforce maximum page sizes, cap offsets/deep pages or require cursors, limit filter clauses/wildcards, budget exact counts, use approximate counts if API contracts permit, avoid caching unbounded pages for arbitrary cursors, and apply TTL/cardinality controls.

### 7.9. Result-Set Key vs. Page Key

~~~text
result-set key:
  tenant + query + filters + sort + snapshot

page key:
  result-set fingerprint + offset/cursor + pageSize
~~~

A result-set value can store ordered IDs while the page cache slices what is needed, or each page can be cached directly with full query context. Splitting tiers increases reuse yet increases invalidation/metadata complexity; measure value size, page reuse, and total-count freshness.

### 7.10. Cursor Pagination Does Not Simplify Keys If Cursors Keep Changing

Every next-page cursor represents a new position, so a distinct page key is expected. Cursors embedding exact timestamps or random tokens must canonicalize to semantic position/snapshot. Never omit the cursor from the key to "boost HITs"; that would return the same page for every position.

## 8. Canonical Serialization and Physical Cache Keys

### 8.1. Never Concatenate Strings with Arbitrary Delimiters

For example:

~~~text
tenant + ":" + query + ":" + filters
~~~

can collide if values contain `:` or lists share the same delimiter. Never rely on `HashMap.toString()`, `record.toString()`, or object identity. Use typed structured serialization or length/type-delimited encoding.

### 8.2. Canonical JSON Is One Option

A canonical serializer must stabilize property/field order, map key order, enum representation, decimal/date/time formats, null/absent/default semantics, list ordering per query semantics, UTF-8 encoding, and canonicalization/schema version.

Jackson can sort properties and map entries, yet serializer settings cannot know which filter lists are sets and which are ordered. Normalize the query **before serialization**.

### 8.3. Typed SearchKey Model

~~~java
record SearchKey(
    int keySchemaVersion,
    String tenantScopeFingerprint,
    String authorizationEpoch,
    String locale,
    String currency,
    String normalizedQuery,
    SortedMap<String, List<String>> filters,
    List<SortTerm> sort,
    Integer page,
    Integer size,
    String cursorPosition,
    String snapshotId,
    String analyzerVersion,
    String projection
) {}

record SortTerm(
    String field,
    String direction,
    String nullOrder,
    String collation
) {}
~~~

This model is illustrative. Prefer enums/value objects, validate every field, and avoid ambiguous nullable fields. Use page or cursor depending on mode; disallow contradictory values in both. The map is sorted; each filter list is sorted or preserved per semantics. Sort terms always keep precedence order.

### 8.4. Hash the Canonical Representation for Compact Keys

~~~text
canonical SearchKey
       |
       v
canonical UTF-8 bytes
       |
       v
SHA-256
       |
       v
search:v3:<hex digest>
~~~

A full SHA-256 digest is simple and easy to audit. Hashing prevents overly long physical keys and avoids exposing raw queries/tenants in key names, though it **does not encrypt data**: dictionary attacks can guess common queries. Never log canonical plaintext. If your threat model requires offline guessing resistance, consider HMAC with managed/rotated secrets and versioned namespaces.

### 8.5. Java Code to Compute the Digest

~~~java
public final class SearchCacheKeyFactory {
    private final ObjectMapper canonicalMapper;

    public SearchCacheKeyFactory(ObjectMapper canonicalMapper) {
        this.canonicalMapper = canonicalMapper;
    }

    public String redisKey(SearchKey key) {
        try {
            byte[] canonical =
                canonicalMapper.writeValueAsBytes(key);
            byte[] digest = MessageDigest
                .getInstance("SHA-256")
                .digest(canonical);
            return "search:v" + key.keySchemaVersion()
                + ":" + HexFormat.of().formatHex(digest);
        } catch (JsonProcessingException | NoSuchAlgorithmException e) {
            throw new IllegalStateException(
                "Cannot create canonical search key", e);
        }
    }
}
~~~

Imports and bean wiring are omitted. `canonicalMapper` must be configured and tested for determinism; if a default mapper serializes maps/records differently across JVM versions, digests diverge. Never swallow exceptions and return a constant key, as all requests would collide on one entry.

### 8.6. Jackson Configuration Is Part of the Contract

~~~java
ObjectMapper canonicalMapper = JsonMapper.builder()
    .enable(MapperFeature.SORT_PROPERTIES_ALPHABETICALLY)
    .enable(SerializationFeature.ORDER_MAP_ENTRIES_BY_KEYS)
    .build();
~~~

API/config names depend on Jackson version. Beyond map/property ordering, the canonicalizer must still sort set-valued filter values, normalize decimals/timezones, preserve sort term order, and represent absent/default semantics accurately. Pin schema versions and maintain **golden test vectors** so all JVMs compute identical digests.

### 8.7. Physical Key Prefixes Separate Regions and Schemas

~~~text
data-cache:search-page:v3:<sha256>
data-cache:search-set:v3:<sha256>
data-cache:product-card:v4:<sha256>
~~~

Prefixes include cache region and key schema version. Keep raw search text, emails, or session tokens out of physical keys. If debugging is needed, log protected fingerprint metadata under retention/access controls; never put canonical plaintext into metrics.

### 8.8. Redis Cluster Hash Tags Only for Atomic Multi-Key Operations

Redis Cluster routes keys by hash slot. When a Lua script/MULTI requires multiple keys on the same slot, you can use:

~~~text
search:{<digest>}:value
search:{<digest>}:generation
~~~

Never use bare tenant ID as a hash tag for all queries of a large tenant, as that concentrates keys onto one shard. Choose hash tags at the smallest **atomicity boundary**. For plain single-key GET/SET, special tags are usually unnecessary.

### 8.9. Hash Collisions and HMAC

Full SHA-256 digests carry negligible collision risk for typical cache keys; do not truncate to 32 bits to save a few bytes. If truncating, analyze collision probability against key count and impact. HMAC prevents users with Redis read access from guessing queries from digests, yet secret rotation changes physical keys and requires a migration/versioning plan. Hash/HMAC never replace Redis ACLs, encryption at rest, or authorization.

### 8.10. Never Put Digests in Metric Labels

`search:v3:<digest>` has cardinality near the number of unique queries. Metrics should use finite labels such as `cache=searchPage`, `tier=redis`, `outcome=hit|miss|error`, `route=/products/search`, `sort_class=price|relevance`. Never attach raw keys, queries, tenant IDs, or cursor tokens to Prometheus labels.

## 9. Spring Cache Integration: Canonicalize Before Proxy, Cache After Authorization

### 9.1. Correct Pipeline Order

~~~text
HTTP request
  -> authenticate caller
  -> resolve trusted tenant and authorization scope
  -> parse/validate filters, sort and pagination
  -> normalize semantics
  -> construct canonical SearchKey
  -> call separate Spring-managed cached bean
       -> @Cacheable proxy
            -> HIT: return cached page
            -> MISS: execute repository/search source
~~~

Authorization must precede cache lookup whenever values are private. Never place the sole permission check inside a `@Cacheable` method body since HITs skip the body.

### 9.2. Key Factory Accepts Trusted Context

~~~java
public SearchKey create(
        AuthenticatedUser caller,
        SearchRequest request,
        SearchContext context) {

    String tenant = authorization.requireSearchTenant(
        caller, request.tenantHint());

    SortedMap<String, List<String>> filters =
        filterCanonicalizer.canonicalize(request.filters());

    List<SortTerm> sort =
        sortCanonicalizer.withStableTieBreaker(
            request.sort(), ProductSortField.PRODUCT_ID);

    String query = queryNormalizer.normalize(
        request.query(), context.locale());

    return new SearchKey(
        3,
        context.opaqueTenantScope(tenant),
        context.authorizationEpoch(caller, tenant),
        context.locale().toLanguageTag(),
        context.currencyCode(),
        query,
        filters,
        sort,
        request.page(),
        request.size(),
        context.canonicalCursor(request.cursor()),
        context.searchSnapshot(),
        context.analyzerVersion(),
        request.projection()
    );
}
~~~

This is Java-like pseudocode omitting constructors/types. `opaqueTenantScope` and `authorizationEpoch` are controlled internal values; never take arbitrary tenant/role strings from requests. `canonicalCursor` must verify signatures/scope before use. The filter canonicalizer must know which fields are set-valued; the sort canonicalizer preserves ordering and appends a unique tie-breaker.

### 9.3. Separating Facade from Cached Loader

~~~java
@Service
public class ProductSearchFacade {
    private final AuthorizationService authorization;
    private final SearchKeyFactory keyFactory;
    private final CachedSearchPage cachedPage;

    public ProductSearchFacade(
            AuthorizationService authorization,
            SearchKeyFactory keyFactory,
            CachedSearchPage cachedPage) {
        this.authorization = authorization;
        this.keyFactory = keyFactory;
        this.cachedPage = cachedPage;
    }

    public SearchPage search(
            AuthenticatedUser caller,
            SearchRequest request) {
        SearchContext context =
            authorization.authorizedSearchContext(caller, request);
        SearchKey key = keyFactory.create(caller, request, context);
        return cachedPage.load(key);
    }
}
~~~

`CachedSearchPage` must be a separate Spring-managed bean so calls traverse the proxy. Never call `this.load()` within the same bean expecting `@Cacheable` to always intercept.

### 9.4. Custom KeyGenerator Returning the Digest

~~~java
@Configuration
public class SearchCacheConfiguration {
    @Bean("searchKeyGenerator")
    KeyGenerator searchKeyGenerator(
            SearchCacheKeyFactory keyFactory) {
        return (target, method, params) -> {
            SearchKey key = (SearchKey) params[0];
            return keyFactory.redisKey(key);
        };
    }
}
~~~

This illustrates a Spring `KeyGenerator` omitting imports. Cached methods must accept a single `SearchKey` or the generator must validate argument types. Never use `SearchKey.toString()` as the key; use only the canonical digest.

### 9.5. Cached Loader and Source Query

~~~java
@Service
public class CachedSearchPage {
    private final ProductSearchRepository repository;

    public CachedSearchPage(ProductSearchRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "searchPage",
        cacheManager = "searchCacheManager",
        keyGenerator = "searchKeyGenerator",
        unless = "#result == null")
    public SearchPage load(SearchKey key) {
        return repository.search(
            key.normalizedQuery(),
            key.filters(),
            key.sort(),
            key.page(),
            key.size(),
            key.cursorPosition(),
            key.snapshotId(),
            key.locale(),
            key.currency()
        );
    }
}
~~~

This illustrates the API; actual bean wiring, repository mapping, and imports are needed. `unless` prevents caching null results but does not automatically handle exceptions. Never cache timeouts/HTTP 5xx as empty pages. If a method returns `Optional`, a reactive publisher, or an async value, verify caching semantics for your Spring version/provider.

### 9.6. Do Not Use Mutable Objects as Cache Keys

Once `SearchKey` is created, all nested collections must be immutable/defensively copied. If a list/map mutates after hashing, the same object could represent different semantics during a cache call. Use `List.copyOf`, unmodifiable sorted maps, or immutable value objects.

### 9.7. @Cacheable Does Not Guarantee Multi-Tier Coherence

`searchCacheManager` might back Redis or a custom Caffeine+Redis tier. Merely declaring `cacheManager` does not keep two tiers mutually invalidated. If Caffeine L1 exists, test local TTLs, invalidation broadcasts, reconnect/revision checks, and measure L1/L2 outcomes separately. An L1 HIT need not touch Redis.

### 9.8. @Cacheable(sync=true) Is Not a Default Distributed Lock

`sync=true` has provider-dependent semantics. It can reduce duplicate loading within its implementation scope, yet cannot be assumed to coordinate across all JVMs. For expensive queries and hot keys, add explicit single-flight/leases or source admission per design, along with fencing/version checks when stale loaders pose risks.

### 9.9. Cache Empty Pages Intentionally

A query returning zero results can be cached short-term to avoid repeated source queries. Still, distinguish verified empty results, invalid filter/query syntax, authorization denied, search backend timeouts, and partial results on shard failure. Cache only **authoritative empty results** with proper scope and TTL; never cache backend errors as empty pages to artificially inflate HIT rates.

### 9.10. Result IDs and Entity Values Can Be Cached Separately

A page can cache ordered product IDs and metadata while `ProductCard` DTOs live in an entity cache. When a product changes name/price, the entity cache and page sort position invalidate differently. If sorting by price/name, a mutation can move a product across pages; updating only the DTO cache without refreshing search result pages leaves pagination wrong.

## 10. Invalidation When Search Data Changes

### 10.1. One Mutation Can Affect Many Search Keys

A price change on a product can alter price-sorted pages, `price < 500000` filter queries, category/availability filters if fields change, total counts, popularity/relevance rankings, and search suggestions/facets/aggregations.

You cannot simply evict `product:42` and assume all related search pages updated. Search result caches face a **fan-out invalidation problem**: one mutation affects countless query combinations whose exact key list is not tracked.

### 10.2. Generation/Version Namespaces Avoid Deleting Every Page Key

One approach embeds search index generation:

~~~text
search:v3:idx-482:<query-digest>
search:v3:idx-483:<query-digest>
~~~

Once the search index finishes refreshing and the new generation is visible, requests generate keys under the new generation. Old entries become unreachable on the read path and expire/clean up via TTL. This avoids scanning/deleting millions of query keys, though both generations coexist temporarily and require memory/retention budgets.

### 10.3. Advance Generation Only After the Source/Index Has the New Data

Wrong order:

~~~text
DB commit rev11.
Immediately set indexGeneration=483.
Search index still contains rev10.
New key idx-483 loads old rev10 result.
~~~

Advancing the generation does not make the search backend update faster. For asynchronous indexing, advance the watermark only after visibility of the corresponding refresh/commit point is confirmed, or attach explicit source revision/snapshot consistency gates. If the API accepts lag, document the freshness SLO and do not claim stronger read-after-write guarantees than reality supports.

### 10.4. Transactional Outbox Connects DB Mutations to Index Updates

~~~mermaid
sequenceDiagram
    participant API as Writer API
    participant DB as Database
    participant O as Outbox worker
    participant IDX as Search index
    participant GEN as Generation store
    API->>DB: Update Product42 rev11
    API->>DB: Insert ProductChanged event
    API->>DB: Commit transaction
    O->>DB: Read durable event
    O->>IDX: Update document / wait refresh
    IDX-->>O: New revision visible
    O->>GEN: Advance search generation
~~~

Outbox stores the event in the same transaction to reduce the risk of DB commit without indexing intent. Workers may retry/duplicate; handling must be idempotent and generation monotonic. If the worker advances generation before the index is visible, new keys still cache stale data.

### 10.5. Trade-Offs Between Exact Invalidation and Generation Strategies

| Approach | Advantage | Risk/Cost |
| --- | --- | --- |
| Delete individual query keys | Exact if all keys are known | Hard to track every dependent query; huge fan-out |
| Short TTL | Simple to implement | Stale window and MISS load |
| Index generation namespace | No need to enumerate all query keys | Old/new generations coexist; depends on watermark |
| Per-tenant generation | Limits blast radius | Large tenants have hot generation keys |
| Per-category/partition generation | Narrower invalidation | Cross-partition queries complicate atomic composition |
| Source revision check | Stronger freshness gate | May require metadata/source checks on every read |

No universal best strategy exists. Choose based on update rate, query fan-out, freshness contract, Redis capacity, and which source supplies reliable revisions.

### 10.6. Authorization Epoch Is a Separate Invalidation Dimension

When permissions change, keys can include a new authorization epoch so old policy results are never reused. Still, old entries remain and must not be served; authorization must execute before the cache. For immediate revocations, use an authoritative permission source or fail-closed mechanism rather than waiting on TTL.

### 10.7. Sort/Filter Field Updates Must Advance Result-Set Generation

If Product42 moves from category `audio` to `video`, it must leave `audio` results and appear in `video`. If its price changes, it may move from page 1 to page 4. Updating only the entity cache leaves search result pages with stale ordered IDs/counts. Mutation events must advance index/query generation or invalidate sufficiently broad partitions.

### 10.8. Total Count and Facets Are Also Cached Outputs

A search response may include items, total count, facets, and aggregations. They may share a snapshot yet have different query costs. If cached separately, keys must reflect exact aggregation filters/projections; if cached together, payloads grow large. Verify counts/facets after mutations, not just ID lists.

### 10.9. TTL Fallback Must Not Mask Invalidation Failures

If event consumers fail, short TTLs bound staleness for public content, yet invalidation lag/errors must still be recorded and alerted. For permission-sensitive data or checkout-critical search results, stale fallback may be forbidden. Never record `invalidation=success` merely because an outbox row was enqueued; distinguish produced, consumed, index-visible, and generation-advanced.

## 11. Cardinality, TTL, and Cache Stampedes for Search Keys

### 11.1. Search Key Cardinality Grows Very Quickly

A search query can combine 100,000 query strings, dozens of category/brand combinations, multiple sort orders, page sizes and cursor positions, locales/currencies/tenants, plus index/policy/schema generations. The Cartesian product of dimensions is enormous.

Even a semantically accurate canonical key can create **too many unique keys**. A low hit rate does not automatically indicate a canonicalization bug; the workload itself may be too diverse to cache result pages effectively.

### 11.2. Use Cache Admission Instead of Caching Every Query

Strategies to try:

- Cache popular/repeated queries; bypass one-off queries.
- Never cache arbitrary deep offsets or huge page sizes.
- Limit query length, filter counts, and wildcard patterns.
- Vary TTL by class (hot catalog vs. personalized search).
- Cache first pages more aggressively than deep pages if access patterns justify it.
- Admit based on estimated source cost/popularity, not frequency alone.
- Enforce maximum weight/size and eviction policies.

Never skip correctness or authorization when bypassing the cache; bypassed paths enforce the exact same query semantics and validation.

### 11.3. Hashing Keys Does Not Eliminate Cardinality

Hashing shrinks long keys into compact digests, yet each distinct query still occupies a separate cache entry. SHA-256 cuts key-string bytes, **not entry count or value memory**. Monitor entry counts, unique key creation rates, entry size p50/p95/p99, eviction/expiration rates, hit ratio by query class, Redis memory, and fragmentation.

### 11.4. Synchronized TTLs Can Cause a MISS Avalanche

If many pages are populated at once with a fixed TTL, they expire together. Deploys changing schema/index generation also create a cold namespace. Measure MISS/s and source QPS over **short windows**, not just one-hour average hit rates. TTL jitter spreads expirations without exceeding freshness bounds.

### 11.5. Same-Query Stampedes vs. Multi-Query Stampedes

~~~text
Same query:
  500 requests for identical SearchKey -> duplicate search loads

Many queries:
  500 distinct SearchKeys -> 500 different source/search requests
~~~

Per-key single-flight only reduces duplicate loads for the same key; it does not cap 500 distinct searches. Enforce source admission/bulkheads at the search cluster, query complexity budgets, and request deadlines. Distributed leases require owner tokens/expiry/guards and do not by themselves prevent stale loaders from overwriting newer results.

### 11.6. Use Stale-While-Revalidate Only When Business Permits

A search page may serve a brief stale snapshot during background refresh if the public catalog contract allows it. However, the page might show out-of-stock products, outdated prices, or revoked permissions. Distinguish `freshUntil`, `staleUntil`, source/index generation, and response semantics. Never use stale-while-revalidate on private/critical results just to keep HITs high.

### 11.7. Negative Caching and Empty Search Results

Empty results repeat frequently, especially for typos or rare queries. Caching authoritative empty results with a short TTL cuts source load. Yet backend timeouts, partial shard failures, invalid filters, and access denials must never become cached empty pages. Keys need the same tenant/auth scope, query, filters, locale, and generation as other search results.

### 11.8. Memory Budgets Must Account for Page Size and Generations

A page of 100 results × 5 KiB DTO ≈ 500 KiB payload before serialization metadata; 10,000 such entries require ~5 GiB of payload bytes. Add multiple generations/schema versions and replicas, and memory swells quickly. These are illustrative figures; measure real serialized bytes and Redis memory overhead. Consider caching compact IDs/projections, capping page size, and enforcing TTL/eviction.

### 11.9. Never Cache Every Cursor Token

Each cursor position creates a separate key, and random/signed tokens may differ byte-for-byte for the same position. Decode/verify cursors and canonicalize semantic positions. Cache first pages or hot continuation pages based on observed reuse; bypass largely unique cursor pages when source cost is lower than storage/cache churn.

## 12. Observability: Knowing Which Keys Reuse and Which Requests Are Slow

### 12.1. Metrics Must Measure Logical Outcomes

A useful taxonomy:

| Outcome | Meaning |
| --- | --- |
| `hit_valid` | Value decoded and passed scope/freshness validation and was used |
| `miss` | Cache key absent/expired |
| `negative_hit` | Source-confirmed empty result intentionally cached |
| `decode_error` | Bytes existed but failed decoding |
| `stale_rejected` | Stale entry rejected by freshness/revision contract |
| `scope_mismatch` | Tenant/permission scope did not match |
| `io_error` | Redis/network/auth command error |
| `bypass` | Policy intentionally skipped caching the query |
| `source_error` | Search backend/source failed |

Never lump `io_error`, `decode_error`, or `stale_rejected` into `miss` or report inflated hit rates.

### 12.2. Illustrative Metric Names

~~~text
search_cache_lookup_total{cache,tier,outcome,route}
search_cache_lookup_duration_seconds{cache,tier,outcome}
search_cache_key_build_duration_seconds{route}
search_cache_entry_bytes{cache}
search_source_query_total{source,outcome,query_class}
search_source_query_duration_seconds{source,query_class}
search_cache_generation_lag_seconds{index}
search_cache_stale_rejected_total{cache,reason}
search_page_size{route}
search_offset_bucket{route}
~~~

Exact names depend on your Micrometer/Prometheus registry. Labels must have finite cardinality. Never use raw search text, filters, cursor tokens, tenant IDs, cache digests, or SQL literals as labels.

### 12.3. Measure Latency Across Tiers and API Routes

Collect histograms for API p50/p95/p99/p99.9 by route/status; key canonicalization duration; Caffeine L1 lookup; Redis L2 GET, connection pool wait, and bytes; decode/validation; search source query; serialization/response size; and fallback/retry/wait duration.

A slow key factory running canonical JSON + hashing on a 50 KiB query can become a bottleneck even at 100% cache HIT. Measure key construction itself.

### 12.4. Tracing Logical Search Cache and Source Queries

~~~text
HTTP SERVER GET /products/search
  ├─ authorization.check
  ├─ search.key.build
  ├─ cache.lookup [tier=l1, outcome=miss]
  ├─ cache.lookup [tier=l2, outcome=hit]
  │    └─ Redis GET CLIENT
  └─ response.serialize
~~~

On source MISS:

~~~text
HTTP SERVER
  ├─ search.key.build
  ├─ cache.lookup [miss]
  │    └─ Redis GET
  ├─ search.source.query
  │    └─ JDBC SELECT / search HTTP CLIENT
  ├─ cache.populate
  │    └─ Redis SET
  └─ response.serialize
~~~

Instrument cache lookups **around Cache.get/interceptors**, not solely inside `@Cacheable` bodies because bodies skip on HITs. Use sampled traces to inspect critical paths; use metrics to count every lookup/source call.

### 12.5. Never Log Raw Queries or Cursors in Spans or Logs

Search terms can contain personal data or internal info; filters can expose contracts/prices/tenants. Record query class, filter count, sort class, page-size bucket, outcome, and an access-controlled opaque fingerprint if truly needed. Never log cursor bearer tokens, raw keys, or complete request bodies.

### 12.6. Exemplars Link Histograms to Sample Traces

If your backend supports exemplars, you can jump from a p99 histogram bucket to a sample trace. Traces explain a single request: Redis pool wait, query plan, decode, DB wait, or response serialization. Yet exemplars do not represent the full p99 distribution; keep histograms/metrics for measurement and traces for investigation.

### 12.7. Key-Build Determinism as an Explicit Metric/Test

Track key-build errors and cross-version compatibility tests. You do not need per-digest metrics; use golden test vectors to confirm A/B generate identical keys for identical semantic queries. If A/B build different keys due to serializer/version drift, hit rates drop abruptly even when Redis is healthy.

## 13. Testing Key Semantics, Pagination, and Interoperability

### 13.1. Equivalence Tests: Different Syntax, Same Semantics

For example, when category is a set, queries are case-insensitive, and default sort is canonicalized:

~~~text
Request A:
  q="  Keyboard "
  category=[audio, accessories]
  sort omitted
  page=0,size=20

Request B:
  q="keyboard"
  category=[accessories, audio]
  sort=createdAt,DESC (explicit default)
  page=0,size=20

Expected:
  same canonical SearchKey and same digest
~~~

This test is valid only if the search analyzer truly trims outer whitespace, case-folds, and applies that exact default sort. Otherwise, **never force two queries into the same key**.

### 13.2. Non-Equivalence Tests: Changed Dimension Means Changed Key

| Change | Expectation |
| --- | --- |
| Tenant t17 → t18 | Different key |
| Permission epoch 41 → 42 | Different key when results depend on policy |
| Locale vi-VN → en-US | Different key when search/projection/collation differs |
| Currency VND → USD | Different key if prices/responses differ |
| Filter category audio → video | Different key |
| Filter operator GT → GTE | Different key |
| Sort price ASC → DESC | Different key |
| Sort terms order reversed | Different key |
| Page 1 → page 2 | Different page key |
| Size 20 → 50 | Different page key |
| Cursor position changed | Different page key |
| Snapshot/index generation changed | Different key |
| Analyzer/ranking version changed | Different key |
| Trace ID changed | Same key |
| Request ID/User-Agent changed | Same key if representation unaffected |

### 13.3. Property-Based Tests for the Canonicalizer

Generate random requests to verify properties:

- Permuting filter map insertion order → digest unchanged.
- Permuting values of a set-valued filter → digest unchanged.
- Permuting ordered sort terms → digest changes.
- Changing tenant/scope/permission epoch → digest changes.
- Adding/omitting explicit defaults per contract → digest unchanged.
- Changing operator/inclusivity/page size/cursor/snapshot → digest changes.
- Identical SearchKey across interoperable JVMs/builds → identical digest.
- Zero collisions across a generated corpus of distinct semantics.

A finite corpus cannot mathematically prove zero SHA-256 collisions; focus tests on **canonicalization bugs and serialization drift**.

### 13.4. Golden Test Vectors Protect the Key Schema

~~~json
{
  "schemaVersion": 3,
  "locale": "vi-VN",
  "currency": "VND",
  "query": "keyboard",
  "filters": {
    "brand": ["acme"],
    "category": ["accessories", "audio"]
  },
  "sort": [
    {"field":"PRICE","direction":"ASC"},
    {"field":"PRODUCT_ID","direction":"ASC"}
  ],
  "page": 0,
  "size": 20,
  "snapshotId": "idx-482"
}
~~~

Commit expected canonical bytes/digests in version-controlled test fixtures **free of PII/secrets**. When upgrading Jackson/JDK/enums/schemas, tests reveal whether keys shifted. If a change is intentional, bump the key schema version and plan migration; never silently break interoperability.

### 13.5. Cross-JVM Key Determinism Test

Start two app versions/containers permitted to share Redis:

1. Send the same semantic query to A and B.
2. Obtain redacted key fingerprints via a test-only diagnostic or source test hook.
3. Assert canonical digests match.
4. Populate via A; verify B reads the entry if schemas/namespaces are compatible.
5. Vary tenant/sort/page on the same query and verify digests differ.
6. Switch app versions to validate key schema version/serializer migration.

Never expose physical keys or canonical query diagnostics on public production APIs.

### 13.6. Pagination Stability Tests

Use fixtures with multiple rows sharing the same sort value:

~~~text
price=100:
  Product 10
  Product 11
  Product 12

price=200:
  Product 20
  Product 21
~~~

With `price ASC, productId ASC`, page size 2:

~~~text
page 0: 10, 11
page 1: 12, 20
page 2: 21
~~~

Assert zero duplicates/skips on a static dataset. After inserts/deletes/sort-field updates, verify the snapshot contract: either pages hold a single snapshot, or the API documents eventual behavior and clear cursor/snapshot invalidation.

### 13.7. Cursor Binding and Tampering Tests

- Cursor from query A reused with filters B → reject.
- Cursor from tenant t17 used in tenant t18 → reject.
- Cursor for sort ASC used with DESC → reject.
- Cursor with tampered signature byte → reject.
- Expired cursor/retired snapshot → restart pagination or controlled error.
- Cursor with null sort values → verify comparator/continuation predicate.
- Cursor with timestamps/decimals → verify canonical precision causes no duplicates/skips.

Never log tokens in test output; use synthetic fixtures.

### 13.8. Security Scope Tests Before Cache HIT

Warm the cache with tenant t17, then:

~~~text
Request A: authenticated t17, Product42 -> own page/value.
Request B: authenticated t18, Product42 -> only t18 data.
Request C: t17 after permission revoke -> denied/fresh policy.
~~~

Test reverse order too and after both L1 and L2 are warm. Never test cold MISSes only, because authorization bypasses often surface when cache HITs skip method bodies.

### 13.9. Cache Invalidation Tests When Sort/Filter Fields Change

Changing a product's price/category/name can move its page or remove it from results. Test:

1. Warm pages 0, 1, and total count.
2. Update the product to change filter membership/sort position.
3. Wait for index refresh/required generation per contract.
4. Re-read pages through another node.
5. Assert no stale membership/order/count beyond freshness bounds.
6. Measure old-generation retention and new-generation source loads.

### 13.10. Verify Query Failures Are Not Cached as Empty Results

Stub the source to return timeout, partial shard failure, invalid syntax, authoritative empty, and successful page in sequence. Assert only authoritative empty is cached per policy. Backend errors must never become cached empty pages (`total=0`) causing later requests to HIT falsely.

### 13.11. Cardinality/Admission Tests

Generate thousands of one-off queries, deep offsets, and cursor tokens. Verify the admission policy bypasses low-reuse/high-cost requests, cache size/weight stays within budget, TTL/eviction work properly, and the source limiter holds. Ensure metric labels never expand with query strings/digests.

### 13.12. Test TTLs with Appropriate Clocks

Unit tests can use fake clocks for canonicalizers/freshness policies. Redis TTL integration tests use the real server clock and bounded polling; Caffeine tests can use tickers/fake tickers if the provider API supports them. Never expect advancing a JVM clock to expire Redis TTLs. Assert TTL ranges rather than exact milliseconds.

## 14. Common Design Mistakes and How to Avoid Them

### 14.1. Key Contains Only the Query String

**Wrong:** identical text queries with different tenants, filters, sorts, locales, currencies, pages, or authorization scopes collide.

**Fix:** build a typed SearchKey from every dimension affecting results and permissions; verify with non-equivalence tests.

### 14.2. Key Uses the Raw URL

**Wrong:** parameter ordering, percent-encoding, defaults, and cursor tokens split identical semantics across many keys.

**Fix:** parse into a typed request, canonicalize semantics, then serialize/hash.

### 14.3. Sort List Sorted Alphabetically During Canonicalization

**Wrong:** `price ASC, name ASC` gets merged with `name ASC, price ASC`.

**Fix:** preserve sort term order; sort map/set filters only when semantics are unordered.

### 14.4. Missing Stable Tie-Breaker

**Wrong:** equal-priced rows return in non-deterministic order, shifting page boundaries.

**Fix:** append an immutable unique tie-breaker and include it in cursors/keys.

### 14.5. Omitting Page/Cursor from Keys to Boost HITs

**Wrong:** page 0 and page 5 receive the exact same response.

**Fix:** include page/offset/size or semantic cursor position/size/snapshot.

### 14.6. Treating Raw Cursor Tokens as Semantics

**Wrong:** random/re-signed tokens duplicate cache entries, or old cursors get reused across different queries.

**Fix:** verify signature/scope, decode semantic position, canonicalize, and bind to query/sort/snapshot.

### 14.7. Putting Raw Tenant/User in Keys Without Authorization

**Wrong:** key isolation might look clean while callers still access unauthorized data, or keys trust unverified tenant hints.

**Fix:** authorize before cache lookup, resolve trusted tenant/permission epoch, and test warmed HITs and revocations.

### 14.8. Non-Deterministic Map/List Serialization

**Wrong:** A/B produce different digests from differing HashMap insertion orders, dropping cache HITs.

**Fix:** use canonical sorted maps, typed filters, deterministic JSON/encoding, and golden test vectors.

### 14.9. Failing to Version Keys When Analyzer/Ranking/Schema Changes

**Wrong:** new app versions read page results generated by old query semantics.

**Fix:** include key schema, analyzer, and ranking/projection versions plus a migration/retention plan.

### 14.10. Evicting Entities While Forgetting Search Result Pages

**Wrong:** a product changed price/name/category yet lingers on old pages or in stale total counts.

**Fix:** generation/index refresh, dependency-aware invalidation, and cross-page regression tests.

### 14.11. Advancing Index Generation Before Refresh Is Visible

**Wrong:** new keys cache results from the old index.

**Fix:** advance watermarks only after visibility acknowledgment or enforce explicit consistency gates.

### 14.12. Caching Backend Errors as Empty Pages

**Wrong:** timeouts/partial searches get stored as zero results, producing false negative HITs.

**Fix:** distinguish authoritative empty, validation errors, permission denials, and infrastructure failures.

### 14.13. Caching Every Query and Every Cursor

**Wrong:** unique keys surge, eviction/churn/Redis memory spike, yet hit rates stay low.

**Fix:** admission control, page-size/offset caps, TTL/weight budgets, and bypassing one-off requests.

### 14.14. Using Hit Rate as the Sole Success Metric

**Wrong:** misses key-build cost, Redis RTT, decode, source QPS, API p99, staleness, and authorization.

**Fix:** route/tier/outcome histograms, good-event SLOs, source load/cost, and correctness assertions.

### 14.15. Putting Permission Checks Inside @Cacheable Method Bodies

**Wrong:** Spring caching proxies return HITs without executing the method body.

**Fix:** authorize before the proxy and scope keys properly; test against warmed caches.

### 14.16. Assuming Redis Invalidation Clears Caffeine L1

**Wrong:** other nodes HIT stale local entries without querying Redis.

**Fix:** L1 coherence, event fan-out/reconnect handling, revision validation, and post-invalidation read tests.

### 14.17. Including Too Many Meaningless Dimensions

**Wrong:** request IDs/timestamps/random nonces make every key unique, inflating cardinality and killing reuse.

**Fix:** include only semantic inputs; use bounded time buckets for genuinely time-dependent data.

### 14.18. Leaving Expensive Queries Unbounded

**Wrong:** wildcards/regexes/deep offsets/huge page sizes still crush the source even with proper cache keys.

**Fix:** query complexity budgets, maximum page sizes, offset limits/cursors, timeouts, and source admission.

### 14.19. Runbook When Pages Return Wrong Results or Keys Miss Unexpectedly

1. Record route, app version, cache region, L1/L2 outcomes, and snapshot/index generation; never log raw queries/cursors/tenant secrets.
2. Compare the request's canonical SearchKey fields against golden vectors—especially tenant/policy epoch, normalized filters, ordered sort terms, tie-breaker, page/cursor, locale/currency, and projection.
3. Verify A/B compute identical digests for identical semantics; check Redis endpoints, prefixes, schemas, and serializers.
4. If pages/orders are wrong, inspect the actual source query and sort tuple; verify null ordering, collation, unique tie-breaker, and cursor continuation predicate.
5. If stale after mutations, check outbox produced/consumed, index refresh visibility, generation advances, and L1 invalidation lag.
6. If cross-tenant/scope mismatch occurs, treat as a security incident; verify authorization before cache HIT and stop serving out-of-scope entries.
7. If source QPS spikes, inspect unique-key rate, TTL bursts, deep offsets, cache admission, duplicate loaders, and global source budget.
8. Reproduce deterministically with fixtures/barriers, verify final API responses, and add a regression test before closing the incident.

Never diagnose solely from Redis GET/SET or cache hit ratios; inspect response semantics, source/index state, and access permissions.

## 15. Integrated Practice: Product Catalog Search API

### 15.1. Business Requirements

Design the endpoint:

~~~http
GET /products/search?q=keyboard
    &category=accessories
    &brand=acme
    &sort=price,asc
    &page=0&size=20
    &locale=vi-VN&currency=VND
~~~

The API must return only products the caller is authorized to see within the verified tenant; search queries using the configured analyzer; apply documented filter/sort semantics; sort ascending by price with ascending Product ID tie-breaker; paginate stably over an index snapshot; cache result pages in Redis L2 and optional Caffeine L1; and never cache search backend errors as empty pages.

### 15.2. Typed Request Model

~~~java
record SearchRequest(
    String query,
    List<CategoryId> categories,
    List<BrandId> brands,
    List<SortSpec> sort,
    Integer page,
    Integer size,
    String cursor,
    String locale,
    String currency
) {}

record SortSpec(
    ProductSortField field,
    Direction direction,
    NullOrder nullOrder
) {}
~~~

This model is illustrative. The API parser validates enum values, duplicate filters, page bounds, locale/currency allowlists, and query lengths. Category/brand lists are treated as sets if OR semantics are order-independent; sort is an ordered list.

### 15.3. Search Context from Trusted Server State

~~~text
authenticated principal
    -> authorize tenant membership
    -> resolve trusted tenant scope fingerprint
    -> resolve permission policy epoch
    -> resolve locale/currency policy
    -> read visible search index generation
    -> resolve analyzer/ranking version
~~~

Never let clients supply `policyEpoch`, `indexGeneration`, or trusted tenant scope. Context must come from an authoritative service, and the cache key factory accepts only verified context.

### 15.4. Canonical SearchKey Form

~~~json
{
  "keySchemaVersion": 3,
  "tenantScopeFingerprint": "opaque-tenant-scope",
  "authorizationEpoch": "policy-42",
  "locale": "vi-VN",
  "currency": "VND",
  "normalizedQuery": "keyboard",
  "filters": {
    "brand": ["acme"],
    "category": ["accessories"]
  },
  "sort": [
    {"field":"PRICE","direction":"ASC","nullOrder":"LAST"},
    {"field":"PRODUCT_ID","direction":"ASC","nullOrder":"NOT_NULL"}
  ],
  "page": 0,
  "size": 20,
  "cursorPosition": null,
  "snapshotId": "catalog-index-482",
  "analyzerVersion": "product-analyzer-v5",
  "projection": "product-card-v2"
}
~~~

Values are fixtures only. Filter maps/sets are canonicalized; sort order is preserved; tie-breaker is appended; page size, snapshot, locale/currency, scope, and versions are all resolved before serialization.

### 15.5. Physical Cache Key

~~~text
search-page:v3:<sha256(canonical-search-key)>
~~~

Digest format is illustrative, not computed from the JSON above. Identical canonical SearchKeys must produce identical digests across A/B; changing tenant, filter, sort, page, snapshot, or analyzer version must produce a different digest. Never log canonical JSON/physical keys to public APIs.

### 15.6. Source Queries Must Use Exact Sort and Pagination

Offset variant:

~~~sql
SELECT product_id, name, price_minor_units, currency
FROM product_search_view
WHERE tenant_scope = :trustedTenant
  AND category_id = ANY(:categories)
  AND brand_id = ANY(:brands)
  AND search_document @@ :validatedQuery
ORDER BY price_minor_units ASC, product_id ASC
LIMIT :size OFFSET :offset;
~~~

This SQL illustrates one dialect. Trusted tenant scope comes from authorization; validated query is a typed/parameterized search expression. Never concatenate client strings into SQL identifiers/expressions. Design indexes, row-level security, and query plans for your actual DB.

Keyset variant for an appropriate sort tuple:

~~~sql
SELECT product_id, name, price_minor_units, currency
FROM product_search_view
WHERE tenant_scope = :trustedTenant
  AND category_id = ANY(:categories)
  AND brand_id = ANY(:brands)
  AND search_document @@ :validatedQuery
  AND (price_minor_units, product_id) > (:lastPrice, :lastId)
ORDER BY price_minor_units ASC, product_id ASC
LIMIT :size;
~~~

For nulls, mixed ASC/DESC, or DB dialects lacking row-value comparisons, build an exact per-term continuation predicate. Sign cursors and bind them to query fingerprint/snapshot/tenant.

### 15.7. End-to-End Read Flow

~~~text
1. Authenticate + authorize.
2. Parse request into typed SearchRequest.
3. Canonicalize query/filter/sort/page/cursor.
4. Resolve trusted tenant/policy/index context.
5. Build immutable SearchKey.
6. Compute deterministic SHA-256 physical key.
7. Try Caffeine L1 if enabled.
8. On L1 MISS, try Redis L2.
9. On usable HIT, return cached page after required validation.
10. On MISS, execute parameterized source/search query.
11. Validate page revision/snapshot/scope.
12. Populate Redis/Caffeine with TTL and generation metadata.
13. Serialize response and record route/tier/source metrics.
~~~

Validation steps follow the contract; not every public DTO needs a source query on HIT. Still, permission, freshness, or snapshot checks must never be skipped when business rules require them.

### 15.8. Mutation and Generation Flow

~~~text
Writer updates Product42 price/category/name.
DB transaction updates row and inserts outbox event.
DB COMMIT.
Indexer consumes event idempotently.
Search document updated.
Search index refresh confirms new revision visible.
Generation store advances from idx-482 to idx-483.
New requests build keys under idx-483.
Old page keys expire/evict by retention policy.
~~~

Never advance generation right after DB commit if the index is not visible yet. If read-after-write stronger than index refresh lag is needed, use an authoritative overlay/revision check or a dedicated query path per contract.

### 15.9. Illustrative Cache TTL/Admission Policy

| Query Class | Admission | Suggested Trial TTL | Notes |
| --- | --- | --- | --- |
| Public catalog first page, popular | Cache | 30–120 s | Index generation/freshness |
| Deep offset, low reuse | Bypass or short TTL | 5–15 s | Source query may be costly |
| Personalized/private search | Scope-specific or bypass | Per policy | Authorization/tenant isolation |
| Empty authoritative result | Conditional cache | Short | Never cache backend errors |
| Relevance ranking | Cache by ranking/index version | Per update cadence | Ranking version |
| Checkout-critical price | Do not finalize with stale search page | N/A | Authoritative price validation |

These TTLs are **experimental hypotheses**, not safe defaults. Choose after measuring update frequency, freshness SLO, source capacity, and Redis memory.

### 15.10. Acceptance Criteria

An implementation passes only when:

- Equivalent requests yield identical canonical keys/digests.
- Requests differing in tenant/filter/sort/page/cursor/snapshot yield distinct keys.
- Stable sorting uses a tie-breaker; pagination has zero duplicates/skips over a snapshot.
- A/B processes generate identical keys for identical semantics and reuse shared Redis.
- Authorization runs before cache HITs; zero cross-tenant leakage.
- Index generation advances only after visibility ACK per contract.
- Updating sort/filter fields does not leave page membership/counts stale beyond bounds.
- Errors/partial searches are never cached as empty results.
- Cardinality, TTL, source QPS, Redis memory, and JVM heap stay within budget.
- API p95/p99/SLO are measured under an equivalent workload.

## 16. Lab Tasks, Exercises, and Self-Assessment

### 16.1. Task A — Build the Canonicalizer

Create typed models for `SearchRequest`, `FilterTerm`, `SortTerm`, `PaginationSpec`, and `SearchContext`. Write a canonicalizer with explicit rules for:

1. Unicode/query normalization matching the analyzer.
2. Set-valued vs. ordered filters.
3. Decimal/date/range values.
4. Default sort and stable tie-breaker.
5. Locale/currency/timezone.
6. Page offset or semantic cursor.
7. Tenant/policy/index/analyzer/projection versions.

Build golden vectors and property-based tests; never use raw request URLs as cache keys.

### 16.2. Task B — Prove Key Equivalence and Non-Equivalence

Prepare at least 20 pairs:

- 10 pairs equivalent after canonicalization.
- 10 pairs with differing semantics that must produce different keys.

Include whitespace/casing (if analyzer permits), filter map order, set order, explicit defaults, sort term order, direction, null ordering, page size, cursor, tenant, locale, currency, authorization epoch, and index generation.

Report each pair, expected result, actual digest equality, and semantic rationale.

### 16.3. Task C — Integrate Spring Cache

1. Build a facade that checks authorization and constructs `SearchKey`.
2. Build a cached loader as a separate bean using `@Cacheable`.
3. Build a custom `KeyGenerator` returning the digest.
4. Configure Redis L2 TTL/serializer and optional Caffeine L1.
5. Verify the Spring proxy actually runs; avoid self-invocation.
6. Verify source counters drop when identical queries repeat.
7. Verify errors are never cached as empty results.

### 16.4. Task D — Sort and Pagination Stability

Create fixtures with ties, nulls, and mid-pagination updates. Test:

- Offset pages 0/1/2 with a unique tie-breaker.
- Deep offsets and query plans.
- Keyset cursors for composite sorts.
- Cursor reuse across mismatched filters/tenants/sorts.
- Inserts/deletes/sort-field updates between pages.
- Snapshot generations and retired cursor behavior.

Measure source latency by offset bucket and page size.

### 16.5. Task E — Post-Update Invalidation

1. Warm page results for category `audio` and price sort.
2. Update a product moving from `audio` to `video` and changing its price.
3. Commit DB + outbox event.
4. Indexer updates the document and confirms refresh.
5. Advance generation.
6. Read from another JVM; verify page membership/order/total.
7. Kill the worker before ACK and replay the event; handling must be idempotent.
8. Never advance generation before index visibility.

### 16.6. Task F — Cardinality and Stampedes

Use a workload mixing hot queries, long-tail queries, many cursor positions, and multiple tenants. Measure unique keys/s, entry bytes, evictions, max in-flight source calls, and p99. Test admission/bypass, TTL jitter, and per-key coalescing. Test global source bulkheads when many distinct SearchKeys MISS together.

### 16.7. Task G — Security and Privacy

- Warm a cached query in tenant A, then issue the same query as tenant B.
- Revoke permissions after a page is warm.
- Test tampered/expired/wrong-snapshot cursors.
- Verify raw queries, tokens, tenant IDs, and physical keys never leak into logs/metric labels.
- Verify HTTP CDN/browser cache policies if the endpoint has public/private variants.

### 16.8. Task H — Measure Effectiveness

Compare three configurations under identical offered load and data distribution:

~~~text
P0: no result cache.
P1: Redis L2 only.
P2: Caffeine L1 + Redis L2.
~~~

Record actual measurements:

| Metric | P0 | P1 | P2 |
| --- | --- | --- | --- |
| API p50/p95/p99/p99.9 | Measure | Measure | Measure |
| Usable L1/L2 HIT | N/A | L2 | L1 + L2 |
| Source queries/s | Measure | Measure | Measure |
| Search query p99 | Measure | Measure | Measure |
| Key build duration p99 | Measure | Measure | Measure |
| Redis bytes/RTT/evictions | N/A | Measure | Measure |
| Caffeine heap/GC | N/A | N/A | Measure |
| Invalidation lag/stale violations | Measure | Measure | Measure |
| Unique keys/entry size | N/A | Measure | Measure |
| Estimated total cost | Measure/estimate | Measure/estimate | Measure/estimate |

Never enter fabricated numbers. Keep query mix, source data, concurrency, JVM count, and freshness contract identical when comparing.

### 16.9. Self-Check Questions

- Why is a raw URL not a canonical cache key?
- When can two filter lists be sorted before hashing?
- Why must sort terms always preserve order?
- Why does `price ASC` need a unique tie-breaker for pagination?
- Must page keys include page size?
- How does a cursor token differ from a semantic cursor position?
- When must locale/timezone/currency be key dimensions?
- Why is a client-supplied tenant hint not a trusted scope?
- Can authorization live solely inside a `@Cacheable` method body?
- Why can map insertion order cause A/B to compute different digests?
- Does SHA-256 reduce key cardinality?
- When is HMAC needed instead of a plain hash?
- Why must key schema/analyzer/ranking versions be versioned?
- How can deep offset pagination remain slow even with a high page cache hit rate?
- Which sort fields must keyset pagination include in the cursor?
- Why do inserts/deletes between pages cause duplicates or skips?
- What role does a snapshot ID play in a page key?
- Why must index generation not advance before search index refresh?
- Which cached pages can be affected when one product changes price?
- What does a transactional outbox solve and what does it not solve?
- When is it safe to cache empty search results?
- Why must timeouts/partial shard failures never be cached as empty results?
- Is per-key single-flight enough to bound source load across many distinct queries?
- Why must TTL jitter never exceed freshness bounds?
- How do you measure cardinality without using raw keys as metric labels?
- Why can cache HITs still spend many Redis RTTs?
- Which test proves canonical keys are deterministic across two JVMs?
- Which test proves tenant isolation on warmed HITs?
- Which metrics are required to compare P0/P1/P2?
- When is a cache key design ready to be declared complete?

**Conclusion:** Key design for **search, sorting, and pagination** begins by defining the exact semantics of a result: trusted tenant/authorization scope, canonicalized query and filters, stable sort tuple, page/cursor, locale/currency, snapshot/index generation, and schema/analyzer versions. Equivalent requests must generate identical keys; any dimension altering the result set, ordering, page slice, or access rights must produce a distinct key. At the same time, keys must be deterministic across JVMs, unambiguously encoded, bounded in cardinality, and explicitly versioned. When integrating Caffeine, Redis, and Spring Cache, authorization must execute before HITs, sorts must include tie-breakers, cursors must bind to query/snapshot, and invalidation must follow index visibility/generation rather than deleting entity keys alone. Only by **measuring source queries, key-build cost, p95/p99, memory, invalidation lag, and correctness** can you verify that your design cuts load and latency while preserving correctness, freshness, and capacity.
