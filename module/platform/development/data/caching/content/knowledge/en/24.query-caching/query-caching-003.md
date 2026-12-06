# Key Design for Filters, Sorting, and Pagination

## 1. Why Is Query Caching Harder Than Caching by ID?

In the **DATA_CACHING** module, we design caches to reduce latency and origin load while controlling correctness, freshness, and capacity. With `GET /products/42`, a cache key can usually start with tenant and ID. With **query caching** like `GET /products?category=books&status=ACTIVE&sort=price:asc&page=2&size=20`, however, a result simultaneously depends on **the filter set, sort semantics, page position, page size, visible data scope, and query interpretation version**.

Suppose an API receives two requests:

~~~http
GET /api/products?status=ACTIVE&category=books&sort=price:asc&page=0&size=20
GET /api/products?category=books&size=20&page=0&sort=price:asc&status=ACTIVE
~~~

If the application interprets both identically, they should map to **the same normalized key** to raise the hit rate. Yet the next two requests normally **must not** share a key:

~~~http
GET /api/products?category=books&sort=price:asc&page=0&size=20
GET /api/products?category=books&sort=price:desc&page=0&size=20
~~~

Changing `asc` to `desc` alters the result, even though the **product set** is identical. Likewise, page 0 and page 1 are distinct slices.

> **Design invariant:** If two requests can return **two different representations** under the business contract, they must have different cache keys (or an enclosing value model that slices properly). Two requests should share a key only when the application **can prove they are semantically equivalent in output**.

This lesson in the **Query Caching** chapter focuses on filters, sorting, and paging while connecting to TTL, eviction, invalidation, cache stampedes, Redis/Caffeine, Spring Cache, and operational metrics. **A cache key is not an authorization mechanism**: callers must still pass permission and data-scope checks at the application boundary.

## 2. Define an "Equivalent Query" Before Writing Key Formulas

Never use raw URLs as keys before defining a **canonical query contract**. Express the result conceptually as a function:

\[
R = F(D,\ T,\ A,\ P,\ S,\ G,\ V),
\]

where:

| Component | Meaning | Example |
| --- | --- | --- |
| `D` | Dataset/snapshot queried | Published catalog, index generation 27 |
| `T` | Tenant or partition scope | `tenant=t7` |
| `A` | Permission scope and visibility policy | Public, user-specific, or role/version |
| `P` | Filters and value interpretation | Status, category, price range, keyword |
| `S` | Full sort order | `price ASC, id ASC` |
| `G` | Pagination / result bounds | Page 2, size 20; or cursor |
| `V` | Query/representation convention version | `query-v4`, locale, projection |

If changing a component can alter `R`, the key must reflect that change **or be version-gated via dataset generation/guaranteed invalidation paths**.

A well-designed key may carry a *fingerprint* of the canonical query:

~~~text
catalog-search:v4:sha256:<digest-of-canonical-query>
~~~

This is merely a format example. The canonical query content must cover tenant, query type, filters, sort, page or cursor, locale, permission scope, projection, and every factor that genuinely changes results. **Hashing a query missing a dimension is still a broken key**, just harder to spot.

If the API must verify freshness via **`sourceVersion`** or index generation, define where the authoritative version comes from, how it is checked on cache HITs, and how it relates to returned data. Merely placing a field name in the key without verifying versions and consistency boundaries does not prevent stale reads.

## 3. Normalizing Filters: Same Meaning, Same Key

An API may receive several equivalent input forms:

~~~http
GET /products?status=ACTIVE&category=books
GET /products?category=books&status=ACTIVE
GET /products?status=active&category=books
~~~

The three requests yield the same result **only if** the backend defines `status` as case-insensitive. Normalization should occur **once** into a validated `NormalizedQuery`, using **that exact object** to:

1. Build SQL or origin query predicates.
2. Build the cache key.
3. Log/debug with sensitive values redacted.
4. Enforce paging/limit policies.
5. Generate ETag/version or related metadata if needed.

Never let the **key generator normalize differently from the query engine**. If the cache merges two values that the database treats as distinct, stale wrong results will be served repeatedly as cache HITs.

| Data type | Appropriate normalization when contract permits | Do not assume blindly |
| --- | --- | --- |
| Enum/status | Parse enum, emit canonical `ACTIVE` | That every filter is case-insensitive |
| Category ID | Resolve canonical ID, verify tenant | That aliases/category names are always equivalent |
| Boolean | Parse to canonical `true`/`false` | That `missing` and `false` are always identical |
| Decimal | Parse number, normalize `10.0` to `10` if numerically equivalent | Converting currencies or rounding before querying |
| String search | Trim/collapse whitespace per search rules | Stripping Vietnamese diacritics or lowercasing arbitrarily |
| Multi-value OR filter | Deduplicate and sort if order has no effect | That every list filter is unordered |
| Date/time | Parse timezone, convert to canonical instant/range | That local date and instant are identical |
| Null/empty | Distinguish or merge per contract | That `null`, `""`, and omitted params are always identical |

**Principle:** canonicalize only when two inputs produce **the exact same origin filter predicate**. "Equivalence" must be verified by tests, never inferred from string similarity.

## 4. Multi-Value Filters: When Can You Sort the List?

An API receiving a list of statuses combined with **OR**:

~~~http
GET /products?status=ACTIVE&status=DRAFT
GET /products?status=DRAFT&status=ACTIVE
GET /products?status=ACTIVE&status=ACTIVE&status=DRAFT
~~~

If the semantics are `status IN (ACTIVE, DRAFT)`, those three inputs canonicalize to:

~~~json
{"statuses":["ACTIVE","DRAFT"]}
~~~

Because `IN` does not depend on value order and duplicates have no effect. Sorting and deduplicating values when building the key improves cache hit rates.

However, if the input is **a priority pipeline** or weighted list:

~~~http
GET /recommendations?preferred=books&preferred=electronics
GET /recommendations?preferred=electronics&preferred=books
~~~

order may determine ranking; **never sort the `preferred` array**. Nor should you merge distinct AND/OR operators into one key:

~~~text
status=ACTIVE AND category=books
status=ACTIVE OR  category=books
~~~

Filters with complex boolean logic require a **canonical expression tree** (operators and operands normalized by semantics). For commutative operators like AND/OR, child order can be canonicalized **only when certain** the query engine attaches no side effects, scoring, or ordering; for `NOT`, ranges, proximity, and ranking, preserve exact semantics.

### Duplicate parameters in URLs are not always unambiguous

One framework may bind `?status=A&status=B` as a list, while misconfigured binding picks only the first or last element. Before canonicalizing, **define exact repeated-parameter parsing**. If the origin takes only the last status while the key sorts the whole list, the two layers disagree.

## 5. Missing, Null, Empty, and Default: Four Easily Confused Cases

Consider `minPrice`, `q`, and `includeInactive`:

~~~http
GET /products
GET /products?q=
GET /products?includeInactive=false
GET /products?minPrice=0
~~~

These cases can differ:

- **Absent parameter:** applies no filter or uses a default value.
- **Empty string:** may mean no filter **if** the API contract specifies so.
- **`false`:** explicitly disables a feature; may or may not equal the default.
- **`minPrice=0`:** differs from omitting `minPrice` if the origin has negative prices, nulls, or other business rules.

For example, if the API defaults `includeInactive` to `false` and both paths build identical SQL, missing and `false` can normalize to the same value. Conversely, if API defaults vary by tenant or feature flag, the key needs **policy version/tenant setting** to avoid mis-reuse.

**Note on SQL `null` data:** `price >= 0` may exclude rows with `price IS NULL`, whereas omitting the price filter includes them. Never assume `minPrice=0` equals "unfiltered."

## 6. Keyword Search: Normalization Must Match the Search Engine

Text search often undergoes multiple transformations:

~~~text
raw keyword: "  Cà   phê  "
normalized by an example contract: "cà phê"
~~~

If the engine is case-insensitive and collapses whitespace, `trim` and whitespace collapse make sense. If search is diacritic-sensitive for Vietnamese, `ca phe` **is not equivalent to** `cà phê`. If the engine respects exact quoted phrases, collapsing spaces inside quotes can also alter results.

Factors to include in keys/policy versions:

- Search `analyzer` and tokenizer version.
- Locale, accent sensitivity, stemming, and synonyms.
- Fuzzy search distance, match mode, and searched fields.
- Ranking algorithm/version and scoring weights.
- Searching against an index snapshot/generation when indexing is asynchronous.
- Data contract: full-text queries differ from prefix/substring searches.

If the index updates synonyms or ranking logic while the URL stays unchanged, **old keys can return wrong results or wrong ordering**. Bump `search-policy-vN`, index generation, or invalidate as needed; changing only the hash algorithm without changing canonical semantics is not enough.

## 7. Ranges, Currencies, and Timezones Are Hidden Filter Dimensions

A monetary filter:

~~~http
GET /products?minPrice=10.0&maxPrice=100.00&currency=USD
~~~

can normalize to:

~~~json
{
  "price": {
    "min": "10",
    "max": "100",
    "currency": "USD"
  }
}
~~~

when the origin uses the same unit and equivalent decimal comparison. Never collapse `USD 10` with `VND 10`, or silently use floating point where `10.00` and `9.999999` diverge. For money, `BigDecimal` or minor units (like cents per currency) are generally safer than `double`.

For dates/times:

~~~http
GET /events?from=2026-12-05T00:00:00+07:00
GET /events?from=2026-12-04T17:00:00Z
~~~

These represent the same instant only if the API treats them as instants. They can canonicalize to UTC ISO 8601 after parsing. However:

~~~http
GET /events?day=2026-12-05&timezone=Asia/Ho_Chi_Minh
GET /events?day=2026-12-05&timezone=UTC
~~~

are **two different local day ranges**; never drop timezone from the key. If a `last=24h` filter depends on `now`, a key containing only `"last24h"` will be reused across shifting time windows. Choose one of:

1. Fix an **asOf/snapshot time bucket** in the key if business permits.
2. Use a short TTL accepting a measurable staleness window.
3. Skip caching rolling-`now` queries when real-time accuracy is required.
4. Attach a source watermark/generation for time-series data.

**Never overlook clocks and timezones** when designing keys for daily dashboards, transactions, inventory, or sliding-window data.

## 8. Sorting Is Part of Result Identity

Two requests with different sorts must not share a key by default:

~~~http
GET /products?sort=price,asc&sort=name,asc
GET /products?sort=name,asc&sort=price,asc
~~~

SQL interprets them differently:

~~~sql
ORDER BY price ASC, name ASC
ORDER BY name ASC, price ASC
~~~

**The order of `ORDER BY` terms is significant**, so never sort sort-fields alphabetically when canonicalizing. The canonical representation must be an **ordered list**:

~~~json
{
  "sort": [
    {"field":"price","direction":"ASC"},
    {"field":"name","direction":"ASC"},
    {"field":"id","direction":"ASC"}
  ]
}
~~~

Here `id ASC` acts as an added tie-breaker (where appropriate) to establish a stable total order. If two products share price and name, lacking a tie-breaker lets them swap places across runs, making paginated pages unstable.

Include every option affecting ordering in the key:

- Sort fields and **field priority order**.
- `ASC`/`DESC`.
- `NULLS FIRST`/`NULLS LAST` if supported by engine/policy.
- Collation/locale for string sorting.
- Ranking/search score algorithm/version for search.
- Tie-breakers and duplicate sort-field rules.

**Accept sort fields only from an allowlist** mapped to verified columns/expressions; cache keys do not prevent SQL injection. Never interpolate arbitrary client-supplied column names into SQL.

## 9. Default Sorts and Tie-Breakers: Keys Must Reflect the Post-Normalized Query

Suppose an API defaults to:

~~~text
sort=createdAt:DESC, id:ASC
page=0
size=20
~~~

Two URLs:

~~~http
GET /products?category=books
GET /products?category=books&sort=createdAt,desc&sort=id,asc&page=0&size=20
~~~

can share a key if the application validates and applies identical rules. Yet when the default changes from `createdAt DESC` to `popularity DESC`, **old keys will return stale ordering** unless `queryPolicyVersion` is bumped or deployment invalidation occurs.

### The paging pitfall without deterministic ordering

Suppose 100 products have `price=100` and the query runs:

~~~sql
SELECT id, price
FROM products
ORDER BY price ASC
LIMIT 20 OFFSET 20;
~~~

The database can return the 20 rows within that tied price group in different orders across executions. A pristine cache key **cannot fix a non-deterministic query**. You need:

~~~sql
ORDER BY price ASC, id ASC
LIMIT 20 OFFSET 20;
~~~

Anomalies still occur if data mutates between page 0 and page 1; cursor/snapshot sections cover that next.

## 10. Offset Paging: `pageIndex`, `pageSize`, and Limits Belong in the Key

Common offset paging:

~~~http
GET /products?category=books&sort=price,asc&page=0&size=20
GET /products?category=books&sort=price,asc&page=1&size=20
GET /products?category=books&sort=price,asc&page=0&size=50
~~~

With identical data and sorting, the three requests return **three different subsets**. Keys must include **normalized page index/offset and page size/limit**.

One representation:

~~~json
{
  "filter": {"categoryId":"books"},
  "sort": [{"field":"price","direction":"ASC"},{"field":"id","direction":"ASC"}],
  "paging": {"mode":"OFFSET","pageIndex":1,"pageSize":20}
}
~~~

If an API accepts `offset` and `limit` instead of `page`, you can canonicalize to `offset`/`limit` **when both forms truly share semantics**. If public APIs use 1-based pages while internals use 0-based, normalize after parsing; do not merge page 1 of two distinct contracts merely because the number matches.

### Protecting capacity and origin

- `pageSize` must have a **maximum**, e.g., 100.
- Deep `pageIndex` or `offset` needs caps; offset paging still incurs heavy DB work even for small result slices.
- `size=0` needs an explicit policy: reject or "count-only"—never silently default to 20.
- Reject negative page/offset values; never create cache keys for invalid queries.
- Each distinct `size` produces a distinct key when page sizes differ; users can generate key bloat with rare sizes.

**Do not cache unbounded combinations** of page/size/filter simply because Redis has free RAM. Enforce an admission policy and monitor hit rates by page depth.

## 11. Cursor Paging: A Cursor Is Not an Encoded Page Number

Keyset/cursor paging solves several OFFSET issues by anchoring on **position in sort order**:

~~~sql
SELECT id, created_at
FROM products
WHERE tenant_id = :tenantId
  AND category_id = :categoryId
  AND (
      created_at < :lastCreatedAt
      OR (created_at = :lastCreatedAt AND id < :lastId)
  )
ORDER BY created_at DESC, id DESC
LIMIT :limit;
~~~

First-page query:

~~~http
GET /products?category=books&sort=createdAt,desc&limit=20
~~~

Next page:

~~~http
GET /products?category=books&sort=createdAt,desc&limit=20&cursor=<opaque-token>
~~~

**Never derive a cache key from the cursor alone.** A cursor must be interpreted together with:

- Tenant, authorization scope, and dataset/visibility policy.
- Filters, full sort order, and limit.
- Schema/cursor format version.
- Snapshot/generation if the API promises a consistent snapshot.
- Token expiration and validity.

A solid cursor is typically a **signed/authenticated opaque token** carrying, say, `lastCreatedAt`, `lastId`, sort/query fingerprint, and expiry. The server must verify the token matches the active query/scope rather than base64-decoding and trusting it blindly. If the token holds sensitive details, signing **is not encryption**; encrypt it or use random tokens backed by server-side state.

### Does a cursor guarantee zero skips/duplicates on data changes?

Keyset cursors are more stable than offsets under many workloads, yet **do not by themselves guarantee snapshot isolation** if rows are inserted, deleted, or change sort keys between pages. You need snapshot tokens, `asOf` watermarks, database snapshots, or an explicit eventual-paging contract.

Each cursor-page cache key should include the **canonical filter/sort/scope fingerprint plus cursor position/snapshot**, never treating an unverified user token as authorization. A key carrying only `pageIndex` cannot represent cursor paging.

## 12. End-to-End Example: Equivalent vs. Distinct

Suppose an API defines:

- `status` is an uppercase enum accepting multiple OR values.
- `category` is a validated, tenant-scoped ID.
- `minPrice` is a non-negative decimal with fixed currency in query scope.
- Default `sort` is `createdAt DESC, id ASC`; sorting by price always appends `id ASC` as a tie-breaker.
- `page` is 0-based, default 0; `size` default 20, max 100.
- Locale is `vi-VN`; projection is `product-summary-v3`.

| Two requests | Can share a key? | Reason |
| --- | --- | --- |
| `status=ACTIVE&DRAFT` and `status=DRAFT&ACTIVE` | Yes, if parser treats both as an OR set | Reordering an unordered set filter does not change output |
| `status=ACTIVE&status=DRAFT` and `status=DRAFT&status=ACTIVE` | Yes | Identical set of values |
| `minPrice=10.0` and `minPrice=10.00` | Yes under equivalent decimal comparison | Equal numeric value in same currency |
| Omitted sort vs. explicit default sort | Yes | Query engine applies the same `ORDER BY` |
| `sort=price:ASC,name:ASC` and `sort=name:ASC,price:ASC` | **No** | Sort priority order differs |
| `page=0,size=20` and `page=1,size=20` | **No** | Different slices |
| `page=0,size=20` and `page=0,size=50` | **No** | Different result sizes |
| Tenant t7 vs. tenant t8 | **No** | Different origin data and permissions |
| Locale `vi-VN` vs. `en-US` | No if representation/collation differs | Different content or sort order |
| Different cursors on same filter | Normally **no** | Different slice positions |
| Query policy v3 vs. v4 | No if semantics changed | Ranking/defaults/collation changed |

**Practical takeaway:** normalize to **collapse differences that do not affect output**, while strictly separating any difference in row selection, ordering, slicing, access scope, or representation.

## 13. Canonical Query: Defining a Versioned Structure

A **canonical query** is a validated, normalized object—not a raw URL or `Map.toString()`. Field names must be fixed, types explicit, serialization field order deterministic, and no output-affecting dimension omitted.

Example canonical representation:

~~~json
{
  "keySchemaVersion": "qkey-v4",
  "queryPolicyVersion": "catalog-search-v7",
  "tenantId": "t7",
  "visibilityScope": "PUBLIC_PUBLISHED",
  "locale": "vi-VN",
  "projection": "product-summary-v3",
  "keyword": "cà phê",
  "statuses": ["ACTIVE", "DRAFT"],
  "categoryId": "books",
  "minPrice": "10",
  "maxPrice": "100",
  "currency": "USD",
  "sort": [
    "price:ASC",
    "id:ASC"
  ],
  "paging": {
    "mode": "OFFSET",
    "pageIndex": 1,
    "pageSize": 20
  }
}
~~~

Aspects to review:

1. **Key schema version:** bumps when key structure/encoding changes.
2. **Query policy version:** bumps when default filters/sorts, collation, ranking, or projections change.
3. **Tenant and visibility scope:** never merge result sets across different permissions.
4. **Canonical filters:** numeric/enum/list values normalized per origin semantics.
5. **Ordered sort list:** first element has highest priority; includes tie-breaker.
6. **Paging mode and parameters:** OFFSET differs from CURSOR; page/size belong in the key.
7. **Locale/projection:** whenever representation or text collation varies, keys cannot omit them.
8. **Source/snapshot:** when querying an index generation or dataset snapshot, reflect version/generation if required by freshness contracts.

**Never use `HashMap.toString()` as a canonical representation**: iteration order and nested formatting can vary and cause ambiguity. Use strongly typed structures, deterministic serialization, or length-prefixed encoding.

## 14. Separating `RawSearch`, `NormalizedSearch`, and Actual Execution

A processing pipeline can be structured as:

~~~mermaid
flowchart TD
    H["Raw HTTP query params"] --> P["Parse + validation + authorization"]
    P --> N["Normalize into NormalizedSearch"]
    N --> K["Canonical serialization and cache fingerprint"]
    N --> Q["Build SQL/search query from same DTO"]
    K --> C{"Cache GET by key"}
    C -->|"HIT"| R["Return PageResult with right projection"]
    C -->|"MISS"| Q
    Q --> D[("Database / search index")]
    D --> W["Cache PUT key + TTL/version"]
    W --> R
~~~

**Most important rule:** both key generation and actual query execution take parameters from the **same `NormalizedSearch`**. If the controller omits default size from the key while the repository applies default size 50, cached results break.

A minimal Java model:

~~~java
import java.math.BigDecimal;
import java.util.List;

public record SortTerm(String field, String direction) {}

public record NormalizedSearch(
        String tenantId,
        String visibilityScope,
        String localeTag,
        String projectionVersion,
        String queryPolicyVersion,
        String keyword,
        List<String> statuses,
        String categoryId,
        BigDecimal minPrice,
        BigDecimal maxPrice,
        String currency,
        List<SortTerm> sort,
        int pageIndex,
        int pageSize) {
}
~~~

`NormalizedSearch` should be an immutable value object constructed **after** verifying tenant/authorization context, parsing, validating, and applying defaults. Never let callers pass arbitrary `visibilityScope="ADMIN"` via query strings. Permissions and scope must come from the security context, business policy, and trusted sources.

If using Spring Data `Pageable` or `Sort`, normalize the required properties into a stable DTO rather than hashing `Pageable.toString()`; a dedicated key DTO keeps contracts independent of framework `toString()` changes.

## 15. Java: Controlled Normalization of Status, Decimals, Sort, and Paging

Here is a **partial normalizer** example for queries with OR statuses, price ranges, and sorting. It assumes the endpoint treats status enums case-insensitively, trims/collapses keyword whitespace, and validates API page/size bounds. These assumptions **must match the data query logic**.

~~~java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Set;

public final class SearchNormalizer {
    private static final Set<String> SORT_FIELDS =
            Set.of("price", "createdAt", "name", "id");

    private SearchNormalizer() {}

    static List<String> statuses(List<String> rawStatuses) {
        if (rawStatuses == null) return List.of();
        return rawStatuses.stream()
                .map(String::trim)
                .map(x -> x.toUpperCase(Locale.ROOT))
                .peek(x -> {
                    if (!Set.of("ACTIVE", "DRAFT").contains(x)) {
                        throw new IllegalArgumentException(
                                "Unsupported status");
                    }
                })
                .distinct()
                .sorted()
                .toList();
    }

    static String keyword(String raw) {
        if (raw == null) return null;
        String normalized = raw.trim().replaceAll("\\s+", " ");
        return normalized.isEmpty() ? null : normalized;
    }

    static String decimal(BigDecimal raw) {
        if (raw == null) return null;
        BigDecimal value = raw.stripTrailingZeros();
        if (value.signum() == 0) return "0";
        return value.toPlainString();
    }

    static List<SortTerm> sort(List<SortTerm> requested) {
        List<SortTerm> terms =
                requested == null || requested.isEmpty()
                ? new ArrayList<>(List.of(
                        new SortTerm("createdAt", "DESC")))
                : new ArrayList<>(requested);

        Set<String> seen = new java.util.HashSet<>();
        List<SortTerm> canonical = new ArrayList<>();

        for (SortTerm term : terms) {
            if (term == null ||
                    !SORT_FIELDS.contains(term.field())) {
                throw new IllegalArgumentException("Unsupported sort");
            }
            String direction =
                    term.direction().toUpperCase(Locale.ROOT);
            if (!direction.equals("ASC") &&
                    !direction.equals("DESC")) {
                throw new IllegalArgumentException("Invalid direction");
            }
            if (!seen.add(term.field())) {
                throw new IllegalArgumentException(
                        "Duplicate sort field");
            }
            canonical.add(new SortTerm(term.field(), direction));
        }

        if (!seen.contains("id")) {
            canonical.add(new SortTerm("id", "ASC"));
        }
        return List.copyOf(canonical);
    }

    static void validatePaging(int page, int size) {
        if (page < 0 || size < 1 || size > 100) {
            throw new IllegalArgumentException(
                    "Invalid page or page size");
        }
    }
}
~~~

**These are helper methods** used when assembling `NormalizedSearch`, not a complete controller/repository. They deliberately:

- Sort the status list **because it is an OR set**.
- Preserve `SortTerm` ordering in `sort`.
- Use `BigDecimal.stripTrailingZeros()` to unify `10.0`/`10.00`.
- Reject sort fields outside the allowlist, invalid directions, duplicate fields, and out-of-bounds paging.
- Append `id ASC` as a tie-breaker if absent.

**Do not copy this keyword logic to every search engine.** For instance, it neither lowercases nor strips accents: the normalizer must match the origin's exact tokenizer, collation, and phrase matching. Production code must also check `min <= max`, currency, permission scope, locale, category ID, sort NULL semantics, and maximum offset policy.

### A note on style/readability

Using `peek` in a Stream works here to illustrate pre-storage validation, though production code may validate explicitly inside `map` for clarity. What matters is that all raw inputs **are validated before cache lookup**; keys must never be built from invalid inputs.

## 16. Java: Unambiguous Key Generation with Canonical JSON and SHA-256

When canonical representations get long, putting full filter/keyword JSON directly into Redis keys wastes memory, risks leaking sensitive data, and inflates key length. Hash a **fixed-order serialization**:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.Map;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class QueryCacheKeyFactory {
    private final ObjectMapper mapper;

    public QueryCacheKeyFactory(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public String key(NormalizedSearch q) {
        Map<String, Object> canonical = new LinkedHashMap<>();
        canonical.put("keySchema", "qkey-v4");
        canonical.put("policy", q.queryPolicyVersion());
        canonical.put("tenant", q.tenantId());
        canonical.put("scope", q.visibilityScope());
        canonical.put("locale", q.localeTag());
        canonical.put("projection", q.projectionVersion());
        canonical.put("keyword", q.keyword());
        canonical.put("statuses", q.statuses());
        canonical.put("category", q.categoryId());
        canonical.put("minPrice",
                SearchNormalizer.decimal(q.minPrice()));
        canonical.put("maxPrice",
                SearchNormalizer.decimal(q.maxPrice()));
        canonical.put("currency", q.currency());
        canonical.put("sort", q.sort().stream()
                .map(s -> s.field() + ":" + s.direction())
                .toList());
        canonical.put("pagingMode", "OFFSET");
        canonical.put("pageIndex", q.pageIndex());
        canonical.put("pageSize", q.pageSize());

        try {
            byte[] encoded = mapper.writeValueAsBytes(canonical);
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(encoded);
            return "catalog-search:qkey-v4:" +
                    HexFormat.of().formatHex(digest);
        } catch (JsonProcessingException |
                 NoSuchAlgorithmException e) {
            throw new IllegalStateException(
                    "Cannot compute query cache key", e);
        }
    }
}
~~~

Conditions for this example to work properly:

1. **Never pass an unnormalized DTO**: `statuses`, `sort`, `locale`, and decimals must already be canonical.
2. `LinkedHashMap` preserves field order under default Jackson map serialization; **serialization settings must be pinned and tested across versions**.
3. `null` values are inserted intentionally; do not toggle between `null` and omitted fields across deployments if semantics distinguish them.
4. `keySchema` and `policy` are inside the hash input; the prefix lets you target the whole namespace.
5. `SHA-256` shortens keys with very low collision probability, yet **is not security encryption**. An attacker knowing the filter schema can brute-force hashes over small parameter spaces.
6. If the key representation holds guessable sensitive data, consider **HMAC-SHA-256 with properly managed secrets**, never log raw canonical JSON containing sensitive info, and never embed secrets directly in keys.
7. At extreme key counts, 64-hex-character digests carry noticeable overhead. Evaluate length/digest alternatives against your threat model without blindly truncating hashes and ignoring collisions.

**Hashing a flawed canonical query does not fix semantic key collisions.** Missing `pageSize` still gives 20-item and 50-item results identical digests. Provided keys include trusted tenants and valid pages, hashing simply keeps representations compact and avoids exposing raw parameters.

## 17. Spring Cache Integration: Using the Same DTO for Query and Key

With `QueryCacheKeyFactory` registered as a Spring bean, the service shares one `NormalizedSearch` between lookup and SQL:

~~~java
@Configuration
@EnableCaching
public class QueryCacheConfiguration {
    @Bean("queryCacheKeyFactory")
    QueryCacheKeyFactory queryCacheKeyFactory(
            ObjectMapper mapper) {
        return new QueryCacheKeyFactory(mapper);
    }
}

@Service
public class ProductSearchService {
    private final ProductSearchRepository repository;

    public ProductSearchService(
            ProductSearchRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "catalogSearch",
        key = "@queryCacheKeyFactory.key(#p0)",
        unless = "#result == null"
    )
    public SearchPage<ProductSummary> search(
            NormalizedSearch query) {
        return repository.search(query);
    }
}
~~~

This assumes `SearchPage<T>` is an immutable result holding items, page metadata, and version/cursor as needed; `ProductSearchRepository` is an illustrative interface not built into Spring. Define `SearchPage` as a record with `List.copyOf(items)` so callers cannot mutate Caffeine-held payloads.

Requirements:

- Controllers create `NormalizedSearch` **after authorization/validation**, then call the service **through the Spring-managed proxy** rather than internal `this.search(...)`.
- The repository uses the exact normalized `query` and must not silently override default paging/sorting underneath.
- `@Cacheable` targets logical cache `catalogSearch`; configure `CacheManager`, TTL, and serializers properly. An annotation **does not configure TTL on its own**.
- With multiple `CacheManager` beans in Spring Boot, specify `cacheManager="sharedCacheManager"` or an explicit `cacheResolver`; avoid ambiguous routing.
- `@Cacheable(sync=true)` can coalesce loaders for the same key within one cache instance **when supported by the provider**, without creating cross-JVM single-flight.
- `unless="#result == null"` prevents caching `null`; a valid empty page is **non-null** and cacheable per policy.

**A correctness question:** when a product updates, which query cache entries must be evicted? `@Cacheable` cannot answer that. The invalidation/generation strategies in later sections are mandatory to prevent stale search results.

## 18. Redis/Caffeine and Physical Cache Names: Which Key Is Actually Stored?

Using **`RedisCacheManager`**, Spring Data Redis typically constructs physical Redis keys from a cache prefix plus the serialized key:

~~~text
Logical cacheName: catalogSearch
SpEL key: catalog-search:qkey-v4:<digest>
Physical Redis key (example): catalogSearch::catalog-search:qkey-v4:<digest>
~~~

The `::` separator and exact prefix depend on `RedisCacheConfiguration` and the serializer, not an immutable cross-version contract. Check production configuration before running `SCAN`, `DEL`, or building dashboards.

Using **`CaffeineCacheManager`**, `catalogSearch` lives **inside each JVM's heap** keyed by Java `String`. Eight Spring Boot replicas hold eight copies of the same canonical key; RAM/heap overhead scales with JVM count and invalidations do not synchronize automatically.

Example Redis TTL setup for a query cache:

~~~java
RedisCacheConfiguration searchPolicy =
        RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofSeconds(45))
                .disableCachingNullValues();

RedisCacheManager redisManager =
        RedisCacheManager.builder(redisConnectionFactory)
                .cacheDefaults(searchPolicy)
                .withInitialCacheConfigurations(
                        Map.of("catalogSearch", searchPolicy))
                .build();
~~~

This is illustrative; add real imports, serializers/key prefixes, and connection factory. A 45-second TTL **is not a universal optimum**; measure freshness needs, update rates, QPS, and key distributions.

Caffeine supports `maximumSize`, `maximumWeight`, `expireAfterWrite`, and `recordStats`; Redis uses `maxmemory`/eviction policies. **TTLs do not replace capacity bounds**, especially for search queries with massive keyspaces.

## 19. Cache Values: Only Items, or Metadata, Total Count, and Facets Too?

Paginated results usually carry more than an item list:

~~~json
{
  "items": [
    {"id":42,"name":"Study Desk","price":120},
    {"id":43,"name":"Bookshelf","price":150}
  ],
  "pageIndex":1,
  "pageSize":2,
  "totalElements":857,
  "totalPages":429,
  "sort":["price:ASC","id:ASC"],
  "sourceGeneration":27
}
~~~

When caching this result keyed by filter+sort+page+size, ensure **value metadata reflects the same query/snapshot**:

- `items` covers only page 1, size 2.
- `totalElements` is sometimes fetched via a **separate count query**; if count and items come from different snapshots, clients can observe inconsistent totals.
- `totalPages` depends on `totalElements` and `pageSize`.
- Facets (`categoryCounts`, `priceBuckets`) may depend on **filters but not sort/page**; if cached separately, they need their own key contract.
- `nextCursor`, if present, must bind to the query fingerprint/sort/generation; never reuse it across different filters.
- `sourceGeneration` helps reason about consistency only when updated and validated correctly.

### When to separate the count cache?

If `COUNT(*)` is expensive yet shared across many pages, define a separate key:

~~~text
catalog-count:v3:<fingerprint of tenant+scope+filter+datasetVersion>
catalog-page:v4:<fingerprint of tenant+scope+filter+sort+page+size+version>
~~~

**Count keys generally omit sort/page** if count does not depend on them, while retaining **tenant, permission scope, filters, and dataset visibility**. Counts may use a different TTL than page data and reflect a slightly different snapshot; the application must decide if transient mismatches are acceptable.

Never drop `sort` from the page key just because the count key drops it. Those are two **distinct query types** with different value contracts.

## 20. Real Queries Must Bind Parameters, Never Copy Cache Keys into SQL

A repository might execute an SQL query:

~~~sql
SELECT p.id, p.name, p.price, p.created_at
FROM products p
WHERE p.tenant_id = :tenantId
  AND (:categoryId IS NULL OR p.category_id = :categoryId)
  AND (:minPrice IS NULL OR p.price >= :minPrice)
  AND (:maxPrice IS NULL OR p.price <= :maxPrice)
  AND p.status IN (:statuses)
ORDER BY p.price ASC, p.id ASC
LIMIT :limit OFFSET :offset;
~~~

This is an **example for one case where `sort=price ASC` and the status filter has at least one value**; binding an empty list into `IN (:statuses)` varies by driver/query framework and **has no universal SQL semantics**. Real code should construct predicates from the normalized DTO, handle empty status lists explicitly, and pick `ORDER BY` clauses from an allowlist rather than interpolating raw sort fields into SQL.

Invariants:

1. Parameters such as tenant, category, min/max, and limit/offset must be bound/validated, never concatenated from raw user text.
2. Identical canonical queries generate identical `WHERE`/`ORDER BY`/`LIMIT`/`OFFSET`.
3. Dynamic sorts select strictly from a **fixed column/expression allowlist**; cache keys are not SQL-injection defenses.
4. Permission filters are enforced inside SQL/origin against the source of truth, not merely in the cache key.
5. Query engine/search index versions must be tracked if they affect matching/ranking.
6. Schema/default/collation changes require bumping the query policy version or invalidating.

**Never copy user-supplied query keys into SQL as primary clauses.** The key identifies the cached result; executed queries must obey origin constraints and policy validation.

## 21. Errors When Caching "Right-Key" Results from Wrong Data Snapshots

Imagine page 0 filters `status=ACTIVE` sorted by `createdAt DESC, id DESC`. The database inserts a new product at the head of the list after page 0 was cached but before the client requests page 1:

~~~text
T0: Page 0 holds IDs 100..81 (cached).
T1: INSERT product ID 101 at the head of the order.
T2: Page 1 is queried on the new data using OFFSET 20.
T3: ID 81 may reappear on page 1.
~~~

Here each page 0/page 1 key is **structurally valid** and each result was valid at its respective query time, yet pagination traversal exhibits **duplicate/missing rows** due to dataset mutation. Cache keys alone do not guarantee cross-page snapshot consistency.

Three common options:

| Contract | Strategy | Price paid |
| --- | --- | --- |
| Best-effort browsing | OFFSET + TTL, accept drift | Possible duplicates/skips on inserts/deletes |
| Stable keyset paging | Cursor holding last sort tuple + total-order sort | More stable, yet still lacks snapshot guarantees if rows mutate |
| Snapshot-consistent pagination | Keep index generation/`asOf`/snapshot token in request/key | Snapshot/DB isolation and token management cost |

**Never promise "products will never duplicate across pages" just because an `id` tie-breaker exists.** Tie-breakers stabilize order within one snapshot; they do not freeze the dataset across two requests.

## 22. Invalidating One Product Can Affect Many Query Keys

One product changing price or status can affect numerous cache entries:

~~~mermaid
flowchart TD
    U["Product 42 changes price/status in DB"] --> A["Query status=ACTIVE sort=price"]
    U --> B["Query category=books page=0"]
    U --> C["Query price 100..200 page=1"]
    U --> D["Query text='desk' page=3"]
    U --> E["Count category=books"]
    U --> F["Facet count by status/category"]
~~~

Running only `@CacheEvict(cacheNames="productById", key="t7:42")` leaves cached result lists holding product 42 at the old price or failing to remove it when status changes.

This is inherent to **query caching**: one row participates in **many derived results**, and filter/sort/page keys speed up lookups at the cost of making invalidation harder than ID-keyed caches.

Strategies:

1. **Short TTL** for query results when eventual consistency is acceptable; simple, though staleness remains within the TTL window.
2. **Versioned generations** per dataset/search index; keys carry the generation, and writers publish a new generation post-commit/reindex per contract.
3. **Dependency index** mapping entities → affected query keys, though tracking, cleanup, and concurrency overhead are high; a mutated product can also affect pages where it **never previously appeared**.
4. **Category/tenant-scoped invalidation** via key namespaces or tags if supported; do not assume Redis provides CDN-style tag purging out of the box.
5. **Clear entire query cache** when writes are rare and working sets small, though it risks miss avalanches.
6. **Do not cache** ultra-churning queries where invalidation is uneconomical.

**Tracking only the queries currently containing product 42 is insufficient:** when product 42 changes price or status, it can **enter** a page/query that previously excluded it. A simple dependency index tracking only current membership misses cached results that must be invalidated.

## 23. Tenant, Permissions, and Projections: Cannot Cache Only by Public Filters

Two users sending the exact same request:

~~~http
GET /products?status=ACTIVE&sort=name,asc&page=0&size=20
~~~

do not automatically get to see the same data. A system may have:

- Tenants t7 and t8 with separate catalogs.
- Buyer role seeing only published products; editor role seeing drafts too.
- User A allowed to view one branch group, User B another.
- Product visibility varying by market, contract, subscription, or permission policy version.
- Responses exposing different fields between `PUBLIC` and `INTERNAL` projections.

**Cache keys must include every dimension affecting results**, or else separate caches / bypass policies must be used. For example:

~~~text
scope = tenantId:t7 | visibility:PUBLIC_PUBLISHED | policy:v5
scope = tenantId:t7 | visibility:EDITOR_DRAFTS | policy:v5
~~~

When permissions are complex per-user sets, writing `role=EDITOR` alone may **still be wrong**: two editors might hold different row-level access. Options:

1. Cache only **shared public result sets** in Redis while evaluating per-user permission filters accurately at the origin/processing path.
2. Cache by **scope fingerprint** derived from verified permissions, with versioning/invalidation on permission changes; weigh cardinality and data risk.
3. Cache per-user in a private store if truly needed, with short TTLs, capacity caps, and PII protection.
4. **Bypass query caching** for overly sensitive or fast-changing permission policies.

**Adding dimensions to keys does not prove authorization**: even on a cache HIT, the application must verify the request is authorized for that result; never trust client-supplied URL tenant/scope headers as authorization.

If results are also cached at HTTP/browser/CDN layers, configure **`Vary`** for request headers that alter representations (e.g., `Accept-Language`) alongside proper shared/private policies. HTTP `Vary` does not automatically add locale or permission scope to **Redis/Caffeine query keys**; both cache layers need explicit, consistent contracts.

## 24. Generation-Based Invalidation: Rotate Keys Instead of Hunting Every Query

For query caches with huge filter/sort/page combinations, evicting all keys via `SCAN` is expensive and race-prone. One pattern is a **generation token**:

~~~text
catalog-query-generation:t7 = g27

Before update:
    catalog-search:qkey-v4:<digest of tenant t7 + g27 + normalizedQuery>

After origin data/index is ready:
    catalog-query-generation:t7 = g28

New reads:
    catalog-search:qkey-v4:<digest of tenant t7 + g28 + normalizedQuery>
~~~

Old-generation keys can linger until TTL/eviction, while readers observing the new generation **stop reusing them**. A loader that read g27 and paused across the update writes **into the g27 namespace**, never overwriting g28 keys if the code binds the generation at key creation time.

~~~mermaid
sequenceDiagram
    participant A as Reader A
    participant G as Generation source
    participant D as DB/index
    participant R as Redis
    participant B as Writer B
    A->>G: Read generation g27
    A->>D: Query g27 (may pause)
    B->>D: Commit data/index g28
    B->>G: Publish generation g28
    B-->>A: Reader A resumes old request
    A->>R: PUT key with g27, bounded TTL
    Note over R: Does not overwrite key g28
~~~

**Important limitations:**

- **The generation source must be reliable and consistent**, such as a version metadata store published at clean boundaries; if stored in a Redis key susceptible to lost writes on failover, readers could revert to g27 without protection.
- Reading the generation and reading data/index must correspond to a **valid snapshot/generation** when tight consistency is required; bumping a number does not create a DB snapshot.
- If querying an asynchronously updated search index, publish g28 **only after the corresponding index/representation is ready** per contract; otherwise g27 data gets cached under g28.
- If each tenant sees many updates/s, bumping tenant-wide generation on every write destroys hit rates. Partition by category/index shard or use controlled version buckets.
- Old generations require TTLs/eviction and capacity budgets; **never assume bumping a generation frees RAM immediately**.

When read-your-writes is required, pass a **minimum acceptable version** in context so callers never regress to older generations, or bypass the cache to query the origin. Versioned keys are a tool, not proof that all stores have converged.

## 25. TTLs for Query Results, Empty Results, and Paging Metadata

Choose TTLs according to **result-set volatility** and staleness contracts, not merely request frequency.

| Query type | Risk | Policy direction |
| --- | --- | --- |
| Low-churn public product catalog | Stale names/images/display prices | Moderate TTL, events/generation where needed |
| Exact stock for inventory holds | Wrong quantity decisions | Never use cached pages as decision authority |
| Empty search results | "No products found" after new record creation | Short TTL or invalidate on creation |
| Category counts/facets | Counts change on insert/delete/status | Distinct TTL from pages if drift allowed; generation when needed |
| Rarely visited deep pages | Every filter/page creates low-reuse entries | Bypass cache or shorter TTL |
| Time-based trending/ranking | Rankings shift even without row mutations | As-of buckets or ranking policy version |
| "Last 5 minutes" queries | Filter shifts with wall clock | Sliding buckets / short TTL / bypass |

**An empty result is a valid cached value**, not a Redis `nil` or DB error. It helps stop cache penetration on no-match filters; yet because future inserts may satisfy the query, cap its TTL and wire invalidation.

Errors like **DB timeout, HTTP 503, permission denied, or search index unavailable** must never be cached as empty pages, as they do not prove "no results exist."

`totalElements` metadata may warrant a different TTL from `items`; when storing both together, bind them to the same snapshot or document consistency clearly so callers do not mistake totals for exact live counts.

### TTL jitter across many query keys

If a warm-up job populates 5,000 query keys with the exact same 60-second TTL simultaneously, they can expire in unison and hammer the origin. Add small jitter—e.g., randomly 50 to 70 seconds **at write time**—where contracts allow. Jitter spreads expiry waves, yet **does not solve** 100 concurrent requests hitting **one hot query key**.

`CacheResolver`, `@Cacheable`, Redis TTL, and Caffeine `expireAfterWrite` belong to different API layers; configure TTLs on the chosen manager/provider rather than expecting the key factory to control TTL automatically.

## 26. Cardinality: Filters and Pagination Multiply Key Counts Rapidly

Suppose an endpoint observes these options within a TTL window:

| Query dimension | Possible variants in example |
| --- | ---: |
| Category | 10 |
| Status filter sets | 4 |
| Sort mode | 3 |
| Page index | 50 |
| Page size | 2 |

Under a multiplicative model, the maximum combinations are:

\[
10 \times 4 \times 3 \times 50 \times 2 = 12{,}000\ \text{query keys}.
\]

If 30 similar tenants exercise all combinations, totals reach:

\[
12{,}000 \times 30 = 360{,}000\ \text{keys}.
\]

Assuming **an average 8 KiB payload per cached page** (excluding Redis object overhead, keys, serialization, allocator, indexes, and replication), raw payload data alone is:

\[
360{,}000\times 8\ \mathrm{KiB}
=2{,}880{,}000\ \mathrm{KiB}
\approx 2.75\ \mathrm{GiB}.
\]

This is an **upper-bound estimate assuming every variant is cached and alive simultaneously**, not a real usage forecast. Real traffic usually clusters on a few filters and early pages; admission policies keep active entries far smaller. Still, attackers or crawlers hitting rare filter/offset combinations can cause heavy cache churn even when the hot-set hit rate looks high.

**Countermeasures:**

1. Cap `pageSize`, `pageIndex`, and deep offsets.
2. Cache **pages 0–N** with high reuse; do not blindly cache every deep page.
3. Cache queries only after validation; reject nonsensical or oversized filters.
4. Track **unique query fingerprints**, key churn, resident bytes, evictions, and p95/p99.
5. Use short TTLs/weight-based admission for large values, balancing hot vs. cold.
6. Rate-limit users/crawlers by request QPS, not just cache entry count.
7. With Caffeine across multiple JVMs, multiply local cache budgets by instance count; `maximumWeight` is not exact heap bytes.

**A logically canonical key can still be economically terrible.** Canonicalization eliminates synonymous duplicates, not combinatorial explosion.

## 27. Hot Queries, Cache Stampedes, and Query Coalescing

A popular query:

~~~http
GET /products?category=books&status=ACTIVE&sort=popularity,desc&page=0&size=20
~~~

is hit by 1,000 clients concurrently. When the Redis/Caffeine entry expires or is evicted, many requests query the database simultaneously. This is a **cache stampede**, even with perfectly canonical keys.

~~~mermaid
sequenceDiagram
    participant A as JVM A
    participant B as JVM B
    participant R as Redis
    participant D as DB
    A->>R: GET canonicalKey
    B->>R: GET canonicalKey
    R-->>A: MISS
    R-->>B: MISS
    A->>D: Query filter/sort/page
    B->>D: Identical query
    D-->>A: Page result
    D-->>B: Page result
    A->>R: SETEX key result
    B->>R: SETEX key result
~~~

Mitigations according to need:

- Within **one JVM**, Caffeine atomic `cache.get(key, loader)` or `@Cacheable(sync=true)` on supporting providers coalesces callers on the same key.
- Across **multiple JVMs**, local single-flight is not enough; combine shared Redis caching with per-key coordination/leases if duplicate origin call metrics justify it.
- Distributed locks require timeouts, owner tokens, and safe release; if strong correctness is required, stale writers must still be blocked via versioning/fencing at publish time.
- Use bounded origin QPS, queues/bulkheads, and backoff on Redis outages; avoid dumping all simultaneous cache misses onto the DB.
- TTL jitter staggers multi-key expiries, whereas a single hot key still needs coalescing.
- Avoid locking the entire cache, where one slow key blocks unrelated queries.

**Canonical keys enable proper coalescing of identical requests.** Overly broad keys return wrong data; overly granular keys hinder coalescing and spawn too many loaders.

## 28. Multi-Tier Caffeine L1 + Redis L2: Sharing a Key Is Not Enough for Sync

A multi-tier architecture:

~~~mermaid
flowchart TD
    U["HTTP request"] --> L["Caffeine L1 / per JVM"]
    L -->|"MISS"| R[("Redis L2 / shared")]
    R -->|"MISS"| D[("Database / search index")]
    D -->|"Page result with TTL + generation"| R
    R -->|"Promote hot query"| L
~~~

One canonical query key can work across both L1 and L2. Yet the system must still decide:

1. Should **L1 TTL** be shorter or longer than L2? If L2 is already stale, L1 promoting it extends the staleness window.
2. On origin updates, are L2 **and all relevant JVM L1 caches** invalidated?
3. If a JVM was offline during an invalidation event, is there a fallback TTL/version check?
4. When Redis fails over under asynchronous replication, the new primary may lack recent writes; one JVM's L1 can be newer than L2.
5. `CompositeCacheManager` in Spring Cache **does not automatically build** an L1→L2 pipeline with multi-JVM invalidation; use an explicit adapter/service.
6. Caffeine `maximumSize`/`maximumWeight` and Redis `maxmemory` are **two separate budgets**.
7. Tenant/permission query keys must remain consistent across all tiers; never let L1 drop scope that L2 keeps.

For highly diverse queries, adding L1 may simply duplicate low-reuse entries in every JVM's heap without meaningfully lifting hit rates. Measure **conditional hit rates** of L1 and L2, origin QPS, heap GC, and network before adding another tier.

## 29. Measuring Whether Key Design Actually Works

| Metric | Why it matters | Useful breakdowns |
| --- | --- | --- |
| Query cache hit/miss | Do canonical keys drive reuse? | Cache name, endpoint, filter family |
| Unique canonical fingerprints | How many distinct query variants actually appear? | Tenant class, page depth bucket |
| Raw-to-canonical ratio | Are identical queries arriving as varied URLs? | Normalization rule version |
| Key cardinality/churn | Are too many low-reuse entries created? | Page/size/sort bucket |
| P50/P95/P99 query latency | Does caching reduce tail latency? | Cache HIT vs. MISS vs. origin |
| Origin DB/index QPS | Is origin load actually dropping? | Query template, cost bucket |
| Redis `used_memory`/`evicted_keys` | Are keys evicted before TTL? | Cache namespace, node |
| Caffeine heap/GC/evictions | Is L1 pressuring the JVM? | Cache name/instance |
| Stale-read/version mismatch | How long are stale results served after updates? | Query family, generation |
| Invalidations/generation changes | Is churn wiping out hit rates too often? | Category/tenant class |
| Empty-page hit rate | Are missing-item results cached too long? | Query class |
| Authorization isolation failures | Could scopes ever bleed across? | Security tests/alerts |

**Never attach raw keywords, user IDs, cursors, or per-query digests as metric labels**: cardinality explodes and leaks data. Record sampled, privacy-respecting traces/fingerprints keeping only essential details.

### A simple latency/load estimate

Suppose 10,000 search requests/s, cache hit rate \(h=0.75\), and each MISS triggers one origin query without prefetch/batching:

\[
Q_{\mathrm{origin}}\approx 10{,}000(1-0.75)
=2{,}500\ \mathrm{queries/s}.
\]

If canonicalization merges synonymous URLs and raises real hit rate to 0.85, ideal origin QPS drops to:

\[
10{,}000(1-0.85)=1{,}500\ \mathrm{queries/s}.
\]

This simplified model ignores concurrent miss amplification, error retries, stampedes, and invalidation storms. Higher hit rates **mean nothing** if a flawed normalization rule leaks cross-tenant data or returns wrong ordering.

## 30. Testing Keys: Equivalence Must Be a Tested Property

The most important tests do not just assert key string prefixes—they verify **semantically identical queries yield the same key, and queries with potentially different results yield different keys**.

### Scenario matrix

| Test | Input A and B | Expectation |
| --- | --- | --- |
| Filter order | category before status vs. status before category | **Same key** |
| Set filter order | statuses `[DRAFT, ACTIVE]` vs. `[ACTIVE, DRAFT]` | Same key |
| Duplicate OR value | `[ACTIVE, ACTIVE]` vs. `[ACTIVE]` | Same key |
| Decimal text | `minPrice` 10.0 vs. 10.00 | Same key if origin semantics match |
| Default sort | Omitted sort vs. explicit default sort | Same key |
| Sort priority | `price,name` vs. `name,price` | **Different key** |
| Sort direction | `price ASC` vs. `price DESC` | Different key |
| Page index | page 0 vs. page 1 | Different key |
| Page size | size 20 vs. 50 | Different key |
| Locale/collation | vi-VN vs. en-US | Different key when affecting results |
| Tenant/scope | t7 public vs. t8 public | Different key |
| Permission policy | Same tenant under policy v4 vs. v5 | Different key if row visibility changes |
| Projection | summary v3 vs. detail v3 | Different key or cache name |
| Index generation | g27 vs. g28 | Different key if generation is a key dimension |
| Cursor | Different last tuple | Different key |
| Invalid query input | size 1,000, unknown sort field | Rejected before key creation |

### A JUnit example for two core properties

~~~java
@Test
void setOrderDoesNotChangeKey() {
    NormalizedSearch first = baseSearch(
            List.of("DRAFT", "ACTIVE"), 0, 20);
    NormalizedSearch second = baseSearch(
            List.of("ACTIVE", "DRAFT"), 0, 20);

    assertEquals(
            keyFactory.key(withNormalizedStatuses(first)),
            keyFactory.key(withNormalizedStatuses(second)));
}

@Test
void pageSizeChangesKey() {
    NormalizedSearch page20 =
            baseSearch(List.of("ACTIVE"), 0, 20);
    NormalizedSearch page50 =
            baseSearch(List.of("ACTIVE"), 0, 50);

    assertNotEquals(
            keyFactory.key(page20), keyFactory.key(page50));
}
~~~

`baseSearch` and `withNormalizedStatuses` are **illustrative test fixtures**, not built into JUnit. Before running, they must construct a complete `NormalizedSearch` using the normalizer shown earlier. In practice, use **parameterized or property-based tests** to explore broad combinations rather than just two cases.

### Do not test hash equality alone

Add an **oracle/query-equivalence test**: execute both inputs against the repository on a controlled dataset and compare results after normalization. If the normalizer merges two queries into one key while SQL filters them differently, hash equality passes while production breaks.

When testing **query equivalence**, compare **membership, item order, and page metadata**, not merely unordered ID sets. Two queries returning identical rows in different sort orders still produce different pages.

## 31. Testing Integration, Concurrency, and Cross-Page Consistency

1. **Spring proxy:** Invoke `@Cacheable` methods via Spring bean proxies, never self-invocation; verify a genuine HIT skips the second repository call.
2. **Serialization:** Read/write Redis with real `SearchPage` instances, confirming serializer/version compatibility and preserved metadata.
3. **Cross-tenant:** Identical filter/sort/page across different tenants never share keys or leak data.
4. **Visibility changes:** Role/policy changes; queries are invalidated/versioned and never return old-permission pages.
5. **Sort tie-breakers:** Multiple rows sharing price/date; pagination does not arbitrarily reorder within the same snapshot.
6. **Offset mutations:** Insert/delete between page 0 and page 1; document duplicates/skips per best-effort contract.
7. **Cursor context:** Applying query A's token to query B must fail; expired or tampered cursors must fail.
8. **Invalidation:** Product transitions ACTIVE → INACTIVE; affected lists/counts/facets invalidate per policy.
9. **Late loader:** A loads g27 and pauses, B commits/publishes g28, A's PUT must not overwrite g28.
10. **Empty results:** Cache empty pages with short TTLs; after an insert, invalidate or stop serving empty within SLA.
11. **Redis outage:** Cache errors differ from MISS; origin fallback is rate-limited and never turns errors into empty lists.
12. **Stampede:** Multiple JVMs miss a hot query simultaneously; measure duplicate origin loads and verify single-flight.
13. **Cardinality attack:** Send varied random filters/offsets; measure evictions, used memory, and p99.
14. **Version rollout:** Two app versions with different key policies; verify migration/double-memory without reading mismatched representations.
15. **Locale/timezone:** Compare queries across timezones, search diacritics/collations, and verify case-by-case canonicalization.

Race tests should use **barriers/latches and fake repositories/clocks** to control interleavings rather than random sleeps. In production Redis/Caffeine, inspect real metrics post-canary to verify hit rate, origin QPS, and stale-read budgets.

## 32. Case Study: Multi-Tenant Catalog Search Page

Context: a SaaS platform runs 8 Spring Boot instances with shared Redis caching product-listing pages. The API accepts category, status list, price range, keyword, sort, page/size, and locale. Caffeine handles local UI configs but **does not locally cache all search pages** due to high cardinality.

**Initial incidents:**

- Cache keys used raw URL strings, so reordering query parameters created duplicate entries for identical results.
- Keys omitted `pageSize`, causing page-size-20 requests to sometimes get 50 items or vice versa.
- Keys included `sort=price` without direction, sharing results across asc and desc.
- Default sort used only `price` without an `id` tie-breaker; equally priced items drifted across pages.
- Editors could view drafts, yet cache keys lacked visibility scope.
- After a price update, many cached pages kept old ordering.
- Deep-page requests and random queries churned Redis despite high page-0 hit rates.

**Remediation path:**

1. Build a `RawSearch` parser and immutable `NormalizedSearch`; both origin queries and the key factory consume the same validated DTO.
2. Normalize OR statuses as a set, decimals numerically, and default page/size/sort; cap `size` at 100.
3. Preserve sort priority order and always include a unique ID tie-breaker in actual queries.
4. Add `tenantId`, trusted visibility scope, locale, projection, and `queryPolicyVersion` to the canonical object.
5. Fingerprint stable canonical JSON; never log raw keywords or permission fields.
6. Configure Redis `catalogSearch` with contract-driven TTLs; skip caching low-reuse deep pages or overly broad queries.
7. When origin commits product status/price changes, use reliable events/generations or invalidation scopes; measure convergence lag.
8. Use source versions/generations so stale loaders cannot publish old results into new namespaces.
9. If cursor pagination is needed, bind cursor query fingerprints and snapshot policies; never confuse `cursor` with page numbers.
10. Test correctness across tenants/roles, mid-pagination inserts, Redis errors, concurrent misses, and mixed-version canary deploys.
11. Track raw-to-canonical ratio, unique keys, Redis memory/evictions, origin QPS, p99, and stale-read rates.
12. Only after metrics stabilize, consider Caffeine L1 for **hot canonical queries** rather than copying every search page into every JVM heap.

**Goal:** eliminate synonymous key duplication and cut DB load **without compromising right lists, right ordering, right pages, and right permissions**. Specific TTL/QPS numbers must be validated against real workloads.

## 33. Common Anti-Patterns

| Anti-pattern | Why it is wrong or costly | Fix |
| --- | --- | --- |
| Using raw URLs as keys | Parameter order/defaults create duplicate synonymous keys | Canonical query |
| Hashing `Map.toString()` | Serialization may be unstable/ambiguous | Stable, versioned structure/encoding |
| Omitting `pageSize` from keys | Returns wrong item counts/metadata | Include mode + page + size |
| Including sort field without direction | ASC/DESC collide onto one key | Field, direction, and NULL policy |
| Alphabetically sorting `ORDER BY` lists | Alters sort precedence | Preserve sort order, validate |
| Missing unique tie-breaker | Pages reorder within the same snapshot | Stable total order, unique ID |
| Omitting tenant/permission scope | Data leakage risk | Scope from security context + isolation tests |
| Treating SHA-256 as secret encryption | Queries can be dictionary-guessed | Do not log PII; HMAC where needed |
| Merging null/empty/zero blindly | Query engine may distinguish them | Canonicalize to exact semantics |
| Unconditionally stripping Vietnamese accents | Breaks search matching/collation | Match analyzer and policy version |
| Omitting timezone on date filters | Represents different intervals | Convert to exact instants or keep timezone |
| Long caching on `last24h` | Window slides with `now` | As-of bucket, short TTL, or bypass |
| Invalidating only product-by-id | List/count/facet queries stay stale | Generation / invalidation graph |
| Clearing entire cache on every write | Miss avalanches, origin QPS spikes | TTL / scoped versions / admission |
| Caching all deep pages | High cardinality and overhead | Limit page depth / admission |
| Treating `@Cacheable(sync=true)` as a distributed lock | Multi-JVM still loads concurrently | Local + distributed coordination as needed |
| Adding `version` without checking it on PUT | Stale loaders still overwrite newer versions | Conditional publish / generation |
| Caching DB timeouts as empty pages | Returns false empty results | Separate errors from legitimate empties |
| Assuming `CompositeCacheManager` does L1→L2 | Selects cache by name, does not read-through | Tested multi-tier adapter |
| Lowering p99 by merging different permission scopes | Violates isolation/correctness | Accept higher cardinality or bypass |

## 34. Self-Check Questions

1. Why can `/products?status=A&category=B` and `/products?category=B&status=A` share a cache key?
2. When does changing the letter case of a keyword or status produce different results?
3. For `status IN (A,B)`, why can you sort/deduplicate the status list? What changes if the list expresses priority order?
4. Is `minPrice=0` always equivalent to omitting `minPrice`? Explain the `NULL` case.
5. Why does `ORDER BY price ASC, name ASC` differ from `ORDER BY name ASC, price ASC`?
6. What does an `id ASC` tie-breaker accomplish? Does it guarantee snapshot-consistent paging when data mutates between requests?
7. Distinguish `page=0,size=20` from `page=0,size=50` in keys.
8. What must a cursor token carry and validate so it cannot be replayed against another filter or scope?
9. Can two identical local dates in different timezones yield the same UTC interval? When do they not?
10. Why might `last24h` need a time bucket/`asOf` in the key?
11. For queries sharing filters but differing in sort or page, can they share a count key?
12. Why is `SHA-256` insufficient to hide guessable keywords/tenants?
13. Why does Spring `@Cacheable` neither configure Redis TTLs nor automatically invalidate cached search pages?
14. When a product's price changes, is tracking only cached queries currently holding it enough for invalidation?
15. When should a generation token be published if the search index updates asynchronously?
16. With 10 categories, 4 status sets, 3 sort modes, 50 pages, 2 page sizes, and 30 tenants, what is the maximum key count under the product model?
17. Does `@Cacheable(sync=true)` on Caffeine guarantee only one origin query across 8 JVMs?
18. Why can a high cache HIT rate serving wrong permissions or wrong pages never be considered a success?
19. How do you test that a pair of queries canonicalized to the same key truly yield identical repository results?
20. If a v7 loader writes after a writer publishes generation g28, which key strategy reduces the chance of overwriting the newer result?
21. When should you skip caching deep pages or sliding time-window results?
22. Design a `NormalizedSearch` for a search API with locale, category, price, sort, cursor, and permission scope.

## 35. Conclusion: Get Key Semantics Right Before Optimizing Hit Rate

**Key design for filters, sorting, and pagination is the problem of defining a query result's identity.** Filters must normalize strictly per origin semantics; `ORDER BY` sequence must be preserved with a stable tie-breaker; page index, page size, or cursor/snapshot must match the pagination type. Tenant, permission scope, locale, projection, and query policy version must never be left out if they affect results.

Canonical keys may be hashed for compactness, yet **hashing never fixes missing dimensions, replaces authorization, or guarantees fresh data**. Query caches still require TTLs, capacity bounds, admission policies, invalidation/generations, stampede protection, and race testing under source mutations.

In **DATA_CACHING**, use one validated `NormalizedSearch` as the shared input to **both the repository and key factory**, configure Caffeine/Redis/Spring Cache to explicit contracts, and measure success via **correctness, hits/misses, unique key counts, origin QPS, p95/p99, memory, and stale-read rates**—never raw cache HIT counts alone.

**A good query cache recognizes truly equivalent requests, separates any request that could yield different output, and keeps cost and staleness within measurable bounds.**
