# Testing Cache Keys by Parameters, Permissions, and Tenants

## Learning Objectives

In the **Testing** chapter of the **DATA_CACHING** module, a cache returning a HIT does not by itself prove correctness. Two requests from different tenants, with different permissions, or with different parameter sets can accidentally share the same key and receive wrong data; conversely, two semantically equivalent requests with different keys reduce hit rate and increase memory usage and source load. That is why key testing is both **correctness and security testing** and testing for latency, TTL, eviction, invalidation, and distributed caching optimization.

This lesson builds a test suite for **local Caffeine, shared Redis, and Spring Cache**, covering canonicalization unit tests, Spring proxy integration, permission checks on HIT, multi-tenant testing, permission revocation testing, concurrency, and fault injection. Code snippets are based on Java 17+, JUnit 5, and standard Spring components; illustrative architectural examples are noted explicitly.

After this lesson, you will be able to:

- Define when two requests are allowed to share a cache entry and when they must be kept distinct.
- Build a test matrix covering **authenticated tenant**, principal/visibility scope, role/ACL, filters, sort, page/cursor, locale/currency, and schema/version.
- Test canonicalization, key immutability, determinism, delimiter collisions, nulls/defaults, and list ordering.
- Implement a key builder using immutable records, input type validation, and never trusting client-supplied inputs as permissions.
- Verify that Spring `@Cacheable` is genuinely intercepted through the proxy and does not skip permission checks on HIT.
- Align `@Cacheable`, `@CachePut`, `@CacheEvict`, `condition`, and `unless` on the same key contract.
- Test different tenants with the same ID, different permissions within the same tenant, permission revocation, `sourceVersion`/`permissionEpoch`, and query membership.
- Distinguish `NOT_FOUND`, `FORBIDDEN`, `TIMEOUT`, cache `MISS`, and cache `ERROR`.
- Use property/metamorphic tests, Redis integration, multi-pod tests, concurrency races, and HTTP/CDN variant tests.
- Put security invariants into CI and measure origin loads and hit/miss rates accurately without logging PII.

## 1. The Cache Key Is Part of the Security Contract

A read request is more than a resource ID:

```text
GET /tenants/t1/catalog/products/123
Caller: Alice
Permission: READ_PRODUCT
Locale: vi-VN
Currency: VND
```

A wrong key:

```text
product:123
```

can collide if tenant `t2` also has product 123, or if another user is only allowed to view a projection with fewer fields. A cache HIT can go straight to the response **without running SQL/RLS** or the method body skipped by `@Cacheable`.

A proper key must reflect the factors that affect what data is permitted to be viewed. For a public catalog inside a tenant, tenant scope may suffice once authorization always runs; for personalized views or per-resource ACLs, the scope must also capture the appropriate audience/principal/permission.

### 1.1. Core Invariant

Let $K(R)$ be the key of request $R$, and $\text{Result}(R,S)$ be the valid representation at source state and policy $S$:

```text
K(R1) == K(R2)
  => Result(R1,S) == Result(R2,S)
     and both callers are permitted to share that representation.
```

The converse helps performance:

```text
R1 is semantically equivalent to R2
  => should canonicalize to the same key.
```

Note: the same key at two different times **does not imply an immutable source**. TTL/`sourceVersion`/invalidation/`permissionEpoch` remain mandatory per the consistency contract.

### 1.2. Two Verification Layers That Must Not Be Merged

- **Key equivalence test:** compare keys of two requests to catch collisions or fragmentation.
- **Application behavior test:** warm the cache with A then call B, inspecting exact **response, authorization, source load count, freshness, and scope**.

Distinct keys do not guarantee the application actually uses them; equal keys can also be valid if the representation has been verified as a common safe view.

## 2. Three Failure Modes to Catch

| Type | Example | Consequence |
| --- | --- | --- |
| Semantic collision | Tenants t1/t2 share key `product:123` | Data leak |
| Fragmentation | Brand sets `A,B` and `B,A` produce different keys despite being a SET | Low hit rate, memory churn |
| Stale scope/version | Permission revoked while cached ALLOW remains active | Unauthorized access |

Add one issue outside the key itself: **proxy/authorization bypass**. The key contains the right tenant, yet the controller lets user B choose tenant `t1` from an unverified header; or a cache HIT skips the body that enforces permissions.

A production test suite must cover **all layers**, not just key strings.

## 3. Designing the Test Target

Running example:

```http
GET /tenants/{tenantId}/catalog/search
  ?category=keyboard
  &brand=A&brand=B
  &minPrice=100000
  &maxPrice=3000000
  &sort=price_asc
  &page=0
  &size=20
  &locale=vi-VN
  &currency=VND
```

The query depends on:

- Verified real tenant from auth.
- Visibility scope: the products, prices, or fields the caller is authorized to see.
- Permission epoch or authorization authority upon revocation.
- Category, brand filter, and price range.
- Sort priority, page/size, or cursor.
- Locale and currency if they alter the response.
- Key schema and query/index revision if required by the domain.
- `SourceVersion`, hard deadline/invalidation to preserve freshness.

A testable specification:

```text
Cache name: catalogSearch
Key: schemaVersion + verifiedTenant + visibilityScope + policyEpoch
     + canonicalFilters + sort + page + size + locale + currency
Value: immutable SearchResult with source/query revision and expiry
Authority: authorization service + authoritative query/index
Not cached: raw auth tokens, security decisions that must be rechecked
Errors: forbidden != not_found != redis_error
```

### 3.1. Do Not Copy the Entire Security Context Into the Key

Do not include raw bearer tokens, emails, password hashes, phone numbers, PII, or unverified role claims in the key. An opaque principal/visibility identifier issued by an authority can be more suitable; keys still require protection policies and log redaction.

## 4. Key Canonicalization Unit Test Matrix

| Scenario | Expectation |
| --- | --- |
| Same tenant/scope/params | Keys equal |
| URL query params in different order | Keys equal |
| `brand=A,B` and `brand=B,A` if brand is a SET | Keys equal |
| Duplicate brands `A,A,B` if brand is a SET | Keys equal |
| Sort `price_asc` vs `price_desc` | Keys differ |
| Page 0 vs page 1 | Keys differ |
| Page size 20 vs 50 | Keys differ |
| Genuinely different category | Keys differ |
| Different min/max price | Keys differ |
| Currency VND vs USD if result differs | Keys differ |
| Locale vi-VN vs en-US if representation differs | Keys differ |
| Tenant t1 vs t2 same ID | Keys differ |
| User A vs B if personalized | Keys differ |
| Same role, different resource ACL | Do not share privileged result |
| Permission epoch 42 vs 43 | Do not reuse old entry per policy |
| Key schema v3 vs v4 | Different namespace |
| null/default/empty | Per explicit business contract |
| Input with delimiters/unusual Unicode | Reject or encode without collision |
| Invalid input: negative page/huge size/non-allowlisted sort | Reject, do not silently default key |

**Avoid asserting only key inequality.** In security cases, warm the cache and assert that response B does not contain A's data.

## 5. Canonicalization: When Are Two Parameters Equivalent?

Example:

```text
?category=keyboard&brand=A&brand=B&sort=price_asc
?brand=B&sort=price_asc&brand=A&category=keyboard
```

If brand is an unordered set, both requests should produce the same key. Using the raw URL string causes fragmentation. However:

```text
?sort=price_asc,name_desc
?sort=name_desc,price_asc
```

have **different sort priority orders**. Alphabetically sorting every list can create collisions.

### 5.1. Default / Null / Empty

```text
sort omitted
sort=newest
sort=
sort=null (literal)
```

Merge them only when the domain explicitly defines them as equivalent. An empty query filter might mean "no filter", or it might mean "empty value"; tests must state this clearly.

### 5.2. Price, Date, and Timezone

- Prices should use minor units + currency rather than ambiguous strings like `"1.0"` vs `"1.00"`.
- Timestamps should be converted to instants/ranges per the timezone contract; local days across daylight saving transitions are not always 24 hours.
- Locale/collation can change sorting/matching and content.
- Negative page/size, overflow, and precision loss must be rejected.

### 5.3. Unicode and Case Folding

`Keyboard` and `keyboard` may be equivalent **if category IDs are case-insensitive**. Conversely, case-sensitive IDs must be preserved. NFC/NFD, Vietnamese diacritics, emojis, and Unicode supplementary characters need golden tests if accepted by the API.

## 6. Delimiter Collisions and Key Serialization

Naive string concatenation:

```text
tenant + ":" + resource
```

can collide:

```text
("a:b","c") -> "a:b:c"
("a","b:c") -> "a:b:c"
```

Solutions:

- Typed immutable Java record as the Caffeine key.
- Serializer with unambiguous canonical encoding for Redis: length-prefixing, canonical structured bytes, or ID alphabet validation.
- Version the key schema.
- If using a digest/HMAC, compute it **after proper canonicalization**; hashing cannot fix an input missing the tenant.
- Do not use raw tokens/emails as keys or metric labels.

### 6.1. Attack Test Vector Set

```text
":", "|", ",", "/", "\\", "%3A", "%2F"
"  ", "\t", "\n", empty, null
"A" + combining mark, accented characters in NFC/NFD
very long strings, emojis, surrogate pairs
duplicate filters, escaped query parameters
```

If a domain ID permits only `[A-Za-z0-9_-]`, the right assertion is **rejecting out-of-alphabet input**, not trying to support arbitrary characters.

## 7. Java Model: Separating Unverified Input From Authorized Scope

```java
import java.util.List;

public record AuthorizedScope(
        String tenantId,
        String visibilityScopeId,
        long policyEpoch) {}

public record SearchRequest(
        String category,
        List<String> brandIds,
        long minPriceMinor,
        long maxPriceMinor,
        String sort,
        int page,
        int size,
        String locale,
        String currency) {}

public record SearchKey(
        int schemaVersion,
        String tenantId,
        String visibilityScopeId,
        long policyEpoch,
        String category,
        List<String> brands,
        long minPriceMinor,
        long maxPriceMinor,
        String sort,
        int page,
        int size,
        String locale,
        String currency) {}
```

`AuthorizedScope` must be created by a trusted authority **after authorization**, never directly from a client-supplied `tenantId`. A role name does not necessarily represent per-resource ACLs; the visibility scope must accurately describe the audience allowed to see the same result.

### 7.1. An Immutable Record Is Not Necessarily an Immutable Object Graph

`record` makes field references final, yet a `List` inside can still be mutable. `KeyFactory` must make an immutable copy and never retain an input list that a caller could mutate after put; if `hashCode` changes, Map/Caffeine lookups will break.

## 8. KeyFactory: Input Validation and Canonicalization

```java
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Pattern;

public final class SearchKeyFactory {
    private static final int SCHEMA = 3;
    private static final Pattern SAFE_ID =
            Pattern.compile("[A-Za-z0-9_-]{1,80}");
    private static final Set<String> SORTS =
            Set.of("price_asc", "price_desc", "newest");
    private static final Set<String> LOCALES =
            Set.of("vi-VN", "en-US");
    private static final Set<String> CURRENCIES =
            Set.of("VND", "USD");

    public SearchKey create(
            AuthorizedScope scope, SearchRequest request) {
        String tenant = requiredId(scope.tenantId());
        String visibility = requiredId(scope.visibilityScopeId());
        if (scope.policyEpoch() < 0) {
            throw new IllegalArgumentException("epoch");
        }

        String category = request.category() == null
                || request.category().isBlank()
                ? "__all__"
                : requiredId(request.category()
                        .trim().toLowerCase(Locale.ROOT));

        List<String> brands = request.brandIds() == null
                ? List.of()
                : request.brandIds().stream()
                    .map(SearchKeyFactory::requiredId)
                    .distinct().sorted().toList();

        if (request.minPriceMinor() < 0
                || request.maxPriceMinor() < request.minPriceMinor()) {
            throw new IllegalArgumentException("price");
        }

        String sort = request.sort() == null
                ? "newest"
                : request.sort().trim().toLowerCase(Locale.ROOT);

        if (!SORTS.contains(sort)
                || request.page() < 0 || request.page() > 1000
                || request.size() < 1 || request.size() > 100) {
            throw new IllegalArgumentException("sort/page");
        }

        String locale = request.locale() == null
                ? "vi-VN" : request.locale();
        String currency = request.currency() == null
                ? "VND" : request.currency();

        if (!LOCALES.contains(locale)
                || !CURRENCIES.contains(currency)) {
            throw new IllegalArgumentException("locale/currency");
        }

        return new SearchKey(
                SCHEMA, tenant, visibility, scope.policyEpoch(),
                category, brands,
                request.minPriceMinor(), request.maxPriceMinor(),
                sort, request.page(), request.size(),
                locale, currency);
    }

    private static String requiredId(String value) {
        if (value == null || !SAFE_ID.matcher(value).matches()
                || value.equals("__all__")) {
            throw new IllegalArgumentException("invalid ID");
        }
        return value;
    }
}
```

**Limitations of the example:**

- `__all__` is a sentinel for no-category, forbidden in client-supplied IDs.
- Brand is a SET; sorting and deduplicating is valid only if the domain confirms that semantics.
- `policyEpoch` and `visibilityScopeId` **must be issued by an authority**; format validation does not replace authorization.
- Locale is a small allowlist for teaching; real projects need canonical BCP47/currency semantics matching the source.
- The key holds an immutable list (`Stream.toList()`); do not use raw `toString()` as a Redis serialization contract.
- If the query adds availability, geo, owner, or cursor filters, extend the key/tests or choose not to cache.
- Test status/authorization outside the key factory; the key factory does not grant permissions.
- Schema versions require migration and golden serialization tests.

## 9. Unit Test: Canonical SET and Sort Separation

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class SearchKeyFactoryTest {
    private final SearchKeyFactory factory =
            new SearchKeyFactory();
    private final AuthorizedScope scope =
            new AuthorizedScope("t1", "viewerA", 42);

    private SearchRequest query(List<String> brands, String sort) {
        return new SearchRequest(
                "keyboard", brands, 100000, 2000000,
                sort, 0, 20, "vi-VN", "VND");
    }

    @Test
    void brandSetReorderingAndDuplicatesReuseKey() {
        SearchKey a = factory.create(
                scope, query(List.of("A", "B"), "price_asc"));
        SearchKey b = factory.create(
                scope, query(List.of("B", "A", "A"), "price_asc"));

        assertEquals(a, b);
        assertEquals(List.of("A", "B"), a.brands());
    }

    @Test
    void differentSortMeansDifferentKey() {
        SearchKey a = factory.create(
                scope, query(List.of("A"), "price_asc"));
        SearchKey b = factory.create(
                scope, query(List.of("A"), "price_desc"));

        assertNotEquals(a, b);
    }

    @Test
    void brandsAreImmutableAfterKeyConstruction() {
        SearchKey key = factory.create(
                scope, query(List.of("B", "A"), "newest"));
        assertThrows(
                UnsupportedOperationException.class,
                () -> key.brands().add("C"));
    }
}
```

### 9.1. Proving Effectiveness With Behavioral Tests

Beyond `assertEquals(keyA, keyB)`, test:

```text
Search(A) -> repository loads = 1
Search(B equivalent) -> repository loads still = 1
Search(C different sort) -> repository loads = 2
```

If production code does not actually invoke `KeyFactory`, clean key unit tests still fail to prove the system caches properly.

## 10. Unit Test: Tenant, Permission Epoch, and Page/Currency

```java
@Test
void sameQueryDifferentTenantsDifferentKeys() {
    SearchRequest q =
            query(List.of("A"), "price_asc");

    SearchKey a = factory.create(
            new AuthorizedScope("t1", "viewerA", 42), q);
    SearchKey b = factory.create(
            new AuthorizedScope("t2", "viewerA", 42), q);

    assertNotEquals(a, b);
}

@Test
void permissionEpochDifferenceInvalidatesReuse() {
    SearchRequest q = query(List.of("A"), "newest");

    SearchKey before = factory.create(
            new AuthorizedScope("t1", "viewerA", 42), q);
    SearchKey after = factory.create(
            new AuthorizedScope("t1", "viewerA", 43), q);

    assertNotEquals(before, after);
}
```

These tests use `factory` and `query` from the test class in the previous section.

### 10.1. Additional Variations to Test

| Parameter | Test pairs |
| --- | --- |
| Page | 0 and 1; negative; very deep |
| Size | 20 and 50; 0; >limit |
| Price range | different min/max; min>max |
| Locale | vi-VN and en-US |
| Currency | VND and USD |
| Visibility scope | viewerA and viewerB |
| Category | keyboard and monitor; omitted/default |
| Brand | A and B; duplicates; order |
| Sort | asc/desc; default/newest |
| Key version | v3 vs v4 |
| Policy epoch | 42 vs 43 |

Across different key schemas, test more than distinct `String` values: **old Redis values must not be deserialized/served into the wrong representation**.

### 10.2. Defaults Test

```java
@Test
void omittedSortAndExplicitNewestAreEquivalent() {
    SearchRequest missing = new SearchRequest(
            null, List.of("A"), 0, 1000000,
            null, 0, 20, null, null);
    SearchRequest explicit = new SearchRequest(
            null, List.of("A"), 0, 1000000,
            "newest", 0, 20, "vi-VN", "VND");

    assertEquals(factory.create(scope, missing),
                 factory.create(scope, explicit));
}
```

## 11. Negative Tests and Input Validation

Requests that must be rejected:

```text
tenant="t1:t2"
visibility="a|b"
page=-1
size=0 or size>100
minPrice=-1 or maxPrice<minPrice
sort="price_asc;DROP TABLE..."
unsupported locale
brand containing null, whitespace, or delimiter
policyEpoch<0
```

```java
@Test
void rejectsDelimiterInVerifiedTenantId() {
    AuthorizedScope bad =
            new AuthorizedScope("t1:t2", "viewerA", 42);
    assertThrows(
            IllegalArgumentException.class,
            () -> factory.create(
                    bad, query(List.of("A"), "newest")));
}
```

Note: the factory does not replace HTTP parameter validation or SQL prepared bindings. Unauthorized requests must be handled by auth—never simply reject with `"invalid key"` and fall back to a default tenant.

## 12. Multi-Tenancy: Same ID Across Two Tenants

Suppose:

```text
tenant=t1, product=123 -> Private Product A
tenant=t2, product=123 -> Public Product B
```

A buggy annotation:

```java
@Cacheable(cacheNames = "productById", key = "#p1")
public ProductView get(String tenant, String sku) { ... }
```

uses only SKU as the key and drops the tenant. Test:

1. User A of `t1` warms the cache for `sku=123`.
2. User B of `t2` reads the same SKU.
3. B **must not** receive `t1`'s value.
4. Verify the repository query or expected `t2` value.
5. User of `t1` attempting to request tenant `t2` must get DENY if unauthorized.
6. The cached envelope's `tenantId` must match the authorized request.

Do not rely on `t1` and `t2` having distinct IDs: intentionally use the **same ID** to expose the bug.

### 12.1. Untrusted Tenant From URL/Header

`/tenants/t1` and `X-Tenant-Id: t1` are user-controlled inputs. `AuthorizedScope` must be constructed only after verifying the caller. Otherwise, a `t2` user could set header `t1` and probe `t1`'s cache keys.

### 12.2. Prefixes Are Not Redis ACLs

Key prefix `tenant:t1` prevents collisions in correct code, yet shared Redis credentials can still read `t2`. Separate infrastructure-level access/namespace policies are required; API tests alone do not prove Redis ACLs are correct.

## 13. Roles, Resource ACLs, and Common Safe Projections

Being in the same tenant does not mean having the same permissions.

```text
User A: ADMIN, sees product.internalRisk
User B: MEMBER, sees only product.title
User C: MEMBER, has no permission to view product
```

There are two valid approaches:

- Cache a **common safe DTO** containing only fields all authorized callers may view; auth still runs before HIT.
- Cache representations scoped by a verified **visibility scope/permission epoch** from the authority.

A `tenant+role` key is insufficient if MEMBER A belongs to the finance team and MEMBER B does not. Test **same role, different ACL** and **same resource right after permission grant/revocation**.

### 13.1. Role/Ownership Test Matrix

| Actor | Tenant | Role | ACL | Expectation |
| --- | --- | --- | --- | --- |
| A | t1 | ADMIN | Full | Permitted full/projection |
| B | t1 | MEMBER | Read | Safe view |
| C | t1 | MEMBER | Denied | DENY |
| D | t2 | ADMIN | Resource belongs to t2 | T2 view |
| E | t1 | MEMBER | Revoked after HIT | DENY |
| F | t1 | MEMBER | Newly granted | New view if permitted |

**Never increase hit rate by dropping scope without proving equivalence.**

Example of **same role but different ACL**, where the authorization authority produces two distinct visibility scopes:

```java
@Test
void sameRoleDifferentAclCannotReusePrivilegedView() {
    SearchRequest request = query(
            List.of("A"), "newest");

    AuthorizedScope financeMember =
            new AuthorizedScope("t1", "financeDoc9", 42);
    AuthorizedScope ordinaryMember =
            new AuthorizedScope("t1", "publicDoc9", 42);

    assertNotEquals(
            factory.create(financeMember, request),
            factory.create(ordinaryMember, request));
}
```

This is a key-separation unit test. Use-case security tests must also verify that **a user lacking the ACL is actually DENIED even when the cache is already warm**, not just compare two keys.

## 14. Anti-Pattern: Putting Authorization Inside the `@Cacheable` Body

```java
// Wrong: body may not run on HIT.
@Cacheable(cacheNames = "documents", key = "#p0")
public DocumentView read(String docId, Principal caller) {
    authorization.assertCanRead(caller, docId);
    return repository.load(docId);
}
```

The first call may authorize, while a subsequent HIT skips the body. Another caller could receive `DocumentView` without authorization.

### 14.1. Separating the Use-Case Boundary

```text
Controller
  -> DocumentUseCase.read(caller, tenant, docId)
       -> auth.assertCanRead(...)        // always executes
       -> CachedDocumentReader.read(Key) // may HIT
```

```java
@Service
public class DocumentUseCase {
    private final AuthorizationService auth;
    private final CachedDocumentReader cached;

    public DocumentUseCase(
            AuthorizationService auth,
            CachedDocumentReader cached) {
        this.auth = auth;
        this.cached = cached;
    }

    public DocumentView read(
            Principal actor, String tenant, String docId) {
        AuthorizedScope scope =
                auth.requireRead(actor, tenant, docId);
        DocumentKey key = new DocumentKey(
                scope.tenantId(), docId,
                scope.visibilityScopeId(), scope.policyEpoch());
        return cached.read(key);
    }
}
```

```java
@Service
public class CachedDocumentReader {
    private final DocumentRepository repository;

    public CachedDocumentReader(DocumentRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "safeDocuments", key = "#p0")
    public DocumentView read(DocumentKey key) {
        return repository.loadSafeView(key);
    }
}
```

`DocumentKey`, `DocumentView`, and repositories are application-specific types. If data safety depends on per-object ACLs beyond the scope, design the repository and authorization accordingly.

### 14.2. Testing Auth-on-HIT

```text
Request 1: Alice authorized, MISS -> auth=1, source=1
Request 2: Alice authorized, HIT  -> auth=2, source=1
Revoke: Alice no longer has permission.
Request 3: Alice denied           -> auth=3, cached content not returned
Request 4: Bob denied             -> cannot read Alice's cached content
```

Verify both **authorization call counts** and **repository call counts**, not just HTTP status.

## 15. Permission Epoch and Revocation

Even a tiny few-byte `ALLOW` can be **security-critical data**.

```text
T0 user A allowed to view doc9, policyEpoch=42.
T1 cache entry exists under epoch42.
T2 admin revokes A, policyEpoch=43.
T3 A requests again.
```

Expectations:

- Authorization at T3 denies if permission was revoked.
- Do not treat an `ALLOW` from epoch42 as proof for epoch43.
- If someone else can still read, the key/visibility must not let A's view be shared across scopes.
- If the epoch managed in Redis is evicted or restarted, never reset it to an older value and resurrect old keys.

### 15.1. Which Version Is for What?

| Metadata | Meaning |
| --- | --- |
| `policyEpoch` | Principal/scope permission state |
| `sourceVersion` | Entity content version |
| `queryRevision` | Query result membership/order/count |
| `keySchemaVersion` | Key format/serializer version |

Content v42 does not prove the user may still view it. User permission does not prove cached query membership is still fresh.

### 15.2. TTL Does Not Replace a Revocation Contract

If the requirement is immediate revocation, a 30-second `ALLOW` TTL still leaves a stale vulnerability window. Tests must enforce an authority/read barrier or SLA-compliant protocol; never treat a cache HIT as valid authorization.

## 16. Spring Cache: Key SpEL, Condition, Unless

Example:

```java
@Cacheable(
    cacheNames = "productById",
    key = "#p0 + ':' + #p1"
)
public ProductView get(String tenant, String sku) { ... }
```

`#p0` and `#p1` refer to positional parameters regardless of Java parameter names. Still, delimiter concatenation is safe only if IDs cannot contain the delimiter or if an encoded key is used.

### 16.1. Default KeyGenerator Does Not Know Security Context

Without `key`, Spring Cache typically uses `SimpleKeyGenerator` based on method arguments. A tenant read from `SecurityContextHolder` outside method arguments **will not automatically appear in the default key**.

### 16.2. Condition vs Unless

```java
@Cacheable(
    cacheNames = "catalogSearch",
    key = "#p0",
    condition = "#p0.size() <= 30",
    unless = "#result == null"
)
public SearchResult search(SearchKey key) { ... }
```

- `condition` is evaluated before the method call to decide whether caching applies.
- `unless` is evaluated on `#result` after the method call to decide whether to store.
- `#result` is not available when constructing the key before the method call.
- Method exceptions are not logical `NOT_FOUND`; do not cache errors as empty.
- Test condition bypass, unless-null, success HIT, and failure separately.

### 16.3. Self-Invocation

`this.cachedMethod()` inside the same Spring bean under normal proxy mode can bypass the cache interceptor. Tests must obtain the Spring-managed bean from the context and invoke it **through the proxy**, not just `new Service(...)`.

## 17. CachePut/CacheEvict Must Share the Same Key Contract

An error-prone pair:

```java
@Cacheable(
    cacheNames = "productById",
    key = "#p0 + ':' + #p1"
)
public ProductView read(String tenant, String sku) { ... }

@CacheEvict(
    cacheNames = "productById",
    key = "#p1"
)
public void update(String tenant, String sku, long newPrice) { ... }
```

`@CacheEvict` has the wrong key because it drops the tenant: the stale entry can remain after the source changes.

Test:

```text
read(t1, SKU123) -> v41 (MISS)
read(t1, SKU123) -> v41 (HIT)
update(t1, SKU123, newPrice), commit
read(t1, SKU123) -> v42 (MISS/reload or correct new value)
read(t2, SKU123) -> unaffected if t2 unchanged
```

`@CachePut` always executes the method and stores the **return value**; an update method returning `void`/`boolean` should not put into the same `ProductView` cache. Test type, value, and `sourceVersion`.

**Transactional caution:** `@Transactional` does not make database and cache atomic. Test rollback, after-commit invalidation, crash-before-event, and late loaders. `@TransactionalEventListener(AFTER_COMMIT)` is not durable across process crashes on its own; use an outbox when needed.

## 18. Query-Result Cache: Membership, Count, and Order

Consider a query:

```text
category=keyboard
price<=1000000
sort=price_asc
page=0
```

At T0 `SKU123` costs 900,000 and is in the page. At T1 its price increases to 1,200,000, so `SKU123` must leave the filter.

Updating only the identity cache `productById` **does not automatically fix**:

- IDs in the query page.
- Permission-based membership.
- Ranking/order.
- Page boundaries/cursors.
- `totalCount` and facets.

Testing a price, role, or tenant-visibility change must compare the query result against the source oracle after commit within SLA, not merely read the updated product detail. `queryRevision`/generation and stale-refill protection may be required to keep an old loader from overwriting with a stale list.

## 19. Spring Proxy Integration: Verifying a Genuine HIT

Unit testing `SearchKeyFactory` does not prove the application uses the factory or Spring interceptor. A proper test must call through the **Spring-managed bean/proxy** with `@EnableCaching`, not `new Service(...)` assuming annotations work.

```text
Request 1, key K:
  repository calls = 1, cache MISS
Request 2, key K:
  repository calls = 1, cache HIT
Request 3, key K' different tenant:
  repository calls = 2, source result isolated by scope
Request 4, key K after invalidation:
  repository calls = 3
```

Inspect response body, auth call count, and the selected `CacheManager`. A fake repository that always returns `"OK"` can hide collisions; the fake should return a synthetic value embedding tenant/visibility/filter.

### 19.1. Self-Invocation and Condition

In normal proxy mode, `this.cachedMethod()` can bypass the cache interceptor. With `@Cacheable(condition="...")`, a false condition runs the method without lookup; `unless` after the method can skip cache PUT. Test HIT, bypass, negative/null, exception, and self-invocation.

### 19.2. Do Not Assert Call Count Alone

If two requests with the same key call the repository once, that **does not prove auth ran twice**. Security tests must measure `authorizationCalls=2` and `repositoryCalls=1` separately, and verify a DENY request after the cache is warm.

## 20. Code Model for a Spring Integration Test

Design:

```text
CatalogUseCase
  -> authorization.authorizeSearch(actor, requestedTenant)
  -> SearchKeyFactory.create(authorizedScope, request)
  -> CachedCatalogReader.read(SearchKey)
       @Cacheable
       -> CatalogRepository.search(SearchKey)
```

### 20.1. Domain and Cached Reader

```java
import java.util.List;

public record Actor(String principalId, String tenantId) {}

public interface AuthorizationGateway {
    AuthorizedScope authorizeSearch(
            Actor actor, String requestedTenant);
}

public interface CatalogRepository {
    SearchResult search(SearchKey key);
}

public record ProductCard(String sku, String title) {}

public record SearchResult(
        List<ProductCard> items, int totalCount) {
    public SearchResult {
        items = List.copyOf(items);
    }
}
```

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class CachedCatalogReader {
    private final CatalogRepository repository;

    public CachedCatalogReader(CatalogRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "catalogSearch",
        key = "#p0",
        unless = "#result == null"
    )
    public SearchResult read(SearchKey key) {
        return repository.search(key);
    }
}
```

```java
import org.springframework.stereotype.Service;

@Service
public class CatalogUseCase {
    private final AuthorizationGateway authorization;
    private final SearchKeyFactory keys;
    private final CachedCatalogReader reader;

    public CatalogUseCase(
            AuthorizationGateway authorization,
            SearchKeyFactory keys,
            CachedCatalogReader reader) {
        this.authorization = authorization;
        this.keys = keys;
        this.reader = reader;
    }

    public SearchResult search(
            Actor actor, String requestedTenant,
            SearchRequest request) {
        AuthorizedScope scope =
                authorization.authorizeSearch(
                        actor, requestedTenant);
        SearchKey key = keys.create(scope, request);
        return reader.read(key);
    }
}
```

### 20.2. Counting Fake Repository

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

public final class CountingCatalogRepository
        implements CatalogRepository {

    private final AtomicInteger calls = new AtomicInteger();

    @Override
    public SearchResult search(SearchKey key) {
        calls.incrementAndGet();
        return new SearchResult(
                List.of(new ProductCard(
                        key.tenantId() + ":" + key.visibilityScopeId(),
                        key.category() + ":" + key.sort())),
                1);
    }

    public int calls() {
        return calls.get();
    }

    public void reset() {
        calls.set(0);
    }
}
```

The fake embeds scope markers for **testing**, not production formatting; never expose raw visibility IDs as public data outside tests.

## 21. Spring/Caffeine Integration Test Configuration

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
class CacheTestConfiguration {
    @Bean
    SearchKeyFactory searchKeyFactory() {
        return new SearchKeyFactory();
    }

    @Bean
    CountingCatalogRepository repository() {
        return new CountingCatalogRepository();
    }

    @Bean
    AuthorizationGateway authorizationGateway() {
        return (actor, tenant) -> {
            if (!actor.tenantId().equals(tenant)) {
                throw new SecurityException("tenant denied");
            }
            // Per-principal scope; conservative test default.
            return new AuthorizedScope(
                    tenant, actor.principalId(), 42);
        };
    }

    @Bean
    CachedCatalogReader reader(CountingCatalogRepository repository) {
        return new CachedCatalogReader(repository);
    }

    @Bean
    CatalogUseCase catalogUseCase(
            AuthorizationGateway authorization,
            SearchKeyFactory keys, CachedCatalogReader reader) {
        return new CatalogUseCase(
                authorization, keys, reader);
    }

    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager =
                new CaffeineCacheManager("catalogSearch");
        manager.setCaffeine(Caffeine.newBuilder()
                .maximumSize(1000)
                .expireAfterWrite(Duration.ofMinutes(1))
                .recordStats());
        return manager;
    }
}
```

The fake authorization only checks tenant; production must check resource ACLs, field visibility, and permission revocation. This test does not replace HTTP/gateway security tests.

### 21.1. JUnit Spring Context Test

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.cache.CacheManager;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(CacheTestConfiguration.class)
class CatalogCacheIntegrationTest {
    @Autowired CatalogUseCase useCase;
    @Autowired CountingCatalogRepository repository;
    @Autowired CacheManager cacheManager;

    SearchRequest request() {
        return new SearchRequest(
                "keyboard", List.of("A"), 0, 2000000,
                "price_asc", 0, 20, "vi-VN", "VND");
    }

    @BeforeEach
    void reset() {
        cacheManager.getCache("catalogSearch").clear();
        repository.reset();
    }

    @Test
    void sameKeyHits() {
        Actor a = new Actor("alice", "t1");
        SearchResult first = useCase.search(a, "t1", request());
        SearchResult again = useCase.search(a, "t1", request());

        assertEquals(first, again);
        assertEquals(1, repository.calls());
    }

    @Test
    void sameFilterDifferentTenantsDoNotShare() {
        Actor a = new Actor("alice", "t1");
        Actor b = new Actor("bob", "t2");

        SearchResult t1 = useCase.search(a, "t1", request());
        SearchResult t2 = useCase.search(b, "t2", request());

        assertNotEquals(t1, t2);
        assertEquals(2, repository.calls());
        assertTrue(t1.items().get(0).sku().startsWith("t1:"));
        assertTrue(t2.items().get(0).sku().startsWith("t2:"));
    }

    @Test
    void cannotSelectAnotherTenant() {
        Actor a = new Actor("alice", "t1");
        useCase.search(a, "t1", request());

        assertThrows(SecurityException.class,
                () -> useCase.search(a, "t2", request()));
        assertEquals(1, repository.calls());
    }
}
```

The test requires matching JUnit 5, Spring Test, Spring Cache, and Caffeine dependencies. If the cache proxy is bypassed, the first test asserting `repository.calls() == 1` after two reads will fail. If the key lacks tenant, the second test will fail or mix `t1`/`t2`.

## 22. Testing Auth-on-HIT and Revocation With Mockito

A good test tracks **two separate counters**:

```text
authorization calls = number of requests requiring permission check
source calls = number of actual authoritative loads
```

After two calls with the same key: `auth=2, source=1`. After revocation, the caller is DENIED even though Caffeine still holds the entry.

### 22.1. Mockito Fragment

```java
when(authorization.authorizeSearch(
        eq(alice), eq("t1")))
    .thenReturn(new AuthorizedScope("t1", "alice", 42));

useCase.search(alice, "t1", request);
useCase.search(alice, "t1", request);

verify(authorization, times(2))
    .authorizeSearch(alice, "t1");
verify(repository, times(1))
    .search(any(SearchKey.class));
```

Upon revocation:

```java
doThrow(new SecurityException("revoked"))
    .when(authorization)
    .authorizeSearch(alice, "t1");

assertThrows(SecurityException.class,
    () -> useCase.search(alice, "t1", request));

verify(authorization, times(3))
    .authorizeSearch(alice, "t1");
verify(repository, times(1))
    .search(any(SearchKey.class));
```

These fragments assume the same test, with mocks **injected into Spring beans** and the cache cleared initially. The source receives no extra call on DENY, while auth still runs.

### 22.2. Revocation by Resource ACL

Still having access to tenant `t1` does not mean still having permission to read `doc9`. Tests must invoke `requireReadResource` or a domain-accurate authorized query. An `ALLOW` permission TTL does not guarantee immediate revocation.

## 23. Testing SpEL Argument Indices and Default KeyGenerator

Spring's `SimpleKeyGenerator` does not automatically pull a tenant from `ThreadLocal` into the key if method arguments omit the tenant. Another method with reordered parameters can also easily diverge between read and write keys.

```text
read(tenant, sku) key="#p0 + ':' + #p1"
update(sku, tenant, price) copied the exact same expression
=> update key becomes sku:tenant instead of tenant:sku
```

A `read → update → read` test must verify the entry is genuinely invalidated. Across multiple methods, prefer a shared typed domain `KeyFactory` over copy-pasted SpEL.

### 23.1. Testing Cache `condition` and `unless`

```text
condition=false:
  method runs, no provider HIT/MISS

unless=true:
  method may run after MISS, no cache PUT of result

exception:
  never cached as EMPTY/FORBIDDEN

self-invocation:
  in normal proxy mode may bypass the cache interceptor
```

Verify through Spring-managed beans rather than inferring from annotation source code.

## 24. Negative Caching: NOT_FOUND, FORBIDDEN, and ERROR

```text
FOUND           -> cache per scope/TTL
NOT_FOUND       -> may negative cache briefly when source confirms
FORBIDDEN       -> security outcome, not globally equated with NOT_FOUND
TIMEOUT         -> ERROR, never cache as EMPTY
REDIS_ERROR     -> distinct from Redis MISS, budgeted fallback
OVERLOADED      -> never converted to NOT_FOUND
```

| Case | Assertion |
| --- | --- |
| Source returns valid NOT_FOUND | Short negative marker TTL if domain permits |
| CREATE resource after negative HIT | Invalidation or TTL within freshness SLA |
| A gets FORBIDDEN, B is permitted | No shared negative marker hiding data from B |
| Source TIMEOUT | Do not write empty result to cache |
| Redis timeout | ERROR metric, not MISS |
| Permission revoked | Stop returning cached ALLOW |
| Permission restored | Do not retain old DENY beyond SLA |

Negative caching can leak existence via timing; verify response semantics, authorization, and rate limits against the threat model.

## 25. Property-Based and Metamorphic Tests

Use JUnit parameterized tests or generators such as jqwik for invariants:

```text
P1: reorder SET filters => same key
P2: duplicate existing SET member => same key
P3: different verified tenant => different key
P4: different visibility scope => different key
P5: different permission epoch => different key
P6: different sort/page => different key when result differs
P7: mutate original request list => constructed key unchanged
P8: same canonical request => deterministic key across runs
P9: accepted tuples => unambiguous canonical encoding
P10: invalid input => rejected, no silent default
```

### 25.1. Testing Independently of the Factory Under Test

Calling `factory.create(q)` twice and asserting equality only tests weak determinism. Use an **oracle derived from business semantics** or independent golden fixtures to verify equivalence/separation.

### 25.2. Hashing Does Not Fix Missing Scope

An HMAC or cryptographic digest only turns canonical bytes into a digest. If the input lacks tenant/permission, the digest still **collides semantically**. Never claim a test can prove zero collisions for a finite-length digest.

## 26. Golden Tests for Redis Key Serialization

Caffeine can use the `SearchKey` record directly, whereas Redis needs bytes/strings with a well-defined contract. Tests must verify that pods and deployed versions produce the exact same canonical representation for the same logical request.

```text
Fixture:
  tenant=t1; visibility=viewerA; policyEpoch=42
  category=keyboard; brands={A,B}; sort=price_asc
  price=0..2000000; page=0; size=20
  locale=vi-VN; currency=VND; schemaVersion=3

Expected:
  versioned prefix + deterministic canonical encoding
  or digest of canonical bytes
```

**Assertions:**

- Brand SET is serialized in deterministic order.
- Defaults/null/empty, Unicode, and numeric units are consistent.
- Schema v3/v4 namespaces do not collide.
- Old/new pods decode safely or fail-safe without returning the wrong tenant/visibility.
- No raw tokens/emails/PII in keys or logs.
- TTL does not reset source `validUntil` on L2→L1 copy.
- Cross-language services produce identical bytes when sharing a cache.
- Serializer/key format changes have golden vectors and rollback tests.

If HMAC is used, golden tests use a **test secret**; HMAC cannot rescue canonical input lacking tenant/permission. Never use `record.toString()` as a stable serialization protocol.

## 27. Redis Integration: Do Not Substitute a Map Mock for the Real Backend

A Map mock misses Redis serializers, TTL/PTTL, prefixes, networking errors, schema mismatches, and Redis command races. Run an isolated Redis instance in CI using Testcontainers or an equivalent service fixture.

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class RedisFixtureTest {
    @Container
    static final GenericContainer<?> redis =
            new GenericContainer<>("redis:7-alpine")
                    .withExposedPorts(6379);

    @Test
    void hasMappedPort() {
        assertTrue(redis.getMappedPort(6379) > 0);
        // Connect a real Redis client with getHost()/getMappedPort().
        // Verify scoped keys, bytes, TTL, deserialize and errors.
    }
}
```

This is only a **fixture skeleton**, not a full storage test. Real tests must connect a client, SET/GET actual keys, verify values and TTL, and clean up. Pin the image to a project-verified version; never use production Redis.

### 27.1. Minimum Test Matrix

```text
SET t1-key -> t1-view
SET t2-key -> t2-view

GET t1-key == t1-view
GET t2-key == t2-view
DEL t1-key -> only t1 MISSes

Wrong schemaVersion -> reject
Payload tenant mismatch -> reject
Redis timeout -> ERROR, not MISS
Expired value -> not valid HIT
Negative NOT_FOUND scope -> not leaked across principals
```

### 27.2. Multi-Tier Adapters Must Actually Be Multi-Tier

Spring's `CompositeCacheManager` typically looks up a `CacheManager` by name and does not automatically perform per-key L1 MISS→L2 HIT→DB. An integration test must verify:

```text
Pod A: L1 MISS -> L2 MISS -> origin
Pod A: L1 HIT -> no Redis lookup
Pod B: L1 MISS -> L2 HIT -> no origin
Pod B: after invalidation -> no stale beyond SLA
```

## 28. Multi-Pod Invalidation and Source Deadlines

A Redis PUT of v42 on Pod A does not automatically evict Caffeine v41 on Pod B:

```text
T0: A/B hold Caffeine v41.
T1: DB commits v42.
T2: Redis L2 is updated/evicted.
T3: Pod B still holds L1 v41.
```

If the business SLA forbids serving v41 at T3, the design needs event invalidation, a version/generation gate, a hard deadline, or authoritative revalidation.

### 28.1. Do Not Reset TTL

```text
T0: Redis value validUntil = T0+60s
T+55: Pod B loads L2 value into L1
```

If Caffeine gets a full 60s, it can serve stale data until T+115. Test using a fake clock/per-entry expiry:

```text
remaining = max(0, sourceValidUntil - now)
l1Ttl = min(configuredL1Ttl, remaining)
```

Do not use `expireAfterAccess` to enforce a hard source-age deadline.

### 28.2. DB Transaction Failure Windows

Test:

- Commit success → proper invalidation.
- Rollback → do not publish uncommitted state.
- Commit followed by crash before event → retry/reconciliation/outbox.
- Duplicate/out-of-order events → never lower the generation.
- Multi-pod L1 → never serve stale beyond SLA.
- Auth revocation → stricter than catalog browsing if domain demands.

`@TransactionalEventListener(AFTER_COMMIT)` orders work in-process but is not crash-durable; transactional outbox is one strategy.

## 29. Concurrency: Same Key vs Many Keys

Two very different workloads:

**100 callers on the same key:** Caffeine `Cache.get(key, loader)` can coalesce the source load within **one cache instance**; every caller must still authorize. Followers need bounded wait/deadlines and must not hold origin permits just while waiting on the leader.

**100 callers on different keys:** single-flight barely reduces load; you need a global origin concurrency/rate budget, bounded queue, and query admission. Rejection is `OVERLOADED`/`ERROR`, not `NOT_FOUND`.

### 29.1. Forcing Interleaving With Latches

```java
CountDownLatch loaderStarted = new CountDownLatch(1);
CountDownLatch allowComplete = new CountDownLatch(1);

when(repository.search(any(SearchKey.class)))
    .thenAnswer(invocation -> {
        loaderStarted.countDown();
        if (!allowComplete.await(
                2, java.util.concurrent.TimeUnit.SECONDS)) {
            throw new AssertionError("fixture timeout");
        }
        return fixtureResult;
    });
```

This Mockito snippet assumes an injected mock, immutable `fixtureResult`, and an executor running callers. Release the latch and shut down the executor in `finally` to avoid hangs. Testing 12 pods may yield 12 loaders for the same key if coalescing is per-JVM only.

## 30. Stale Loaders Must Not Overwrite Newer Data

```mermaid
sequenceDiagram
    participant A as Loader A
    participant DB as Source
    participant W as Writer/revoke
    participant C as Redis/Caffeine
    A->>DB: Read v41
    DB-->>A: Snapshot v41
    Note over A: Loader held
    W->>DB: Commit v42 / revoke
    W->>C: Invalidate / put v42
    A->>C: Attempt put v41
    Note over C: Unconditional SET resurrects v41
```

Controlled race test:

1. A reads v41 and is held before publish.
2. W commits v42 and invalidates/publishes.
3. B (if needed) loads v42.
4. Release A so it tries to publish v41.
5. Assert v41 is not served if the consistency contract requires monotonicity.
6. Record metric `publish_rejected{reason="older_version"}`.

### 30.1. When the Key Is Deleted via DEL

If the v42 entry is evicted before A's PUT, comparing only against the version **stored inside the entry** is insufficient. Also test mid-flight eviction/deletion; consider a durable watermark/tombstone/generation or an authoritative barrier.

### 30.2. Permissions and Query Membership Do Not Share One Version

`policyEpoch` protects permissions, `sourceVersion` protects content, and `queryRevision` protects membership/order/count. Test price updates that move an item out of a filter and revocations that alter allowed IDs; rehydrating a single entity does not fix a stale query page.

## 31. HTTP/CDN: Testing Variants and Permissions

A public catalog receives two requests:

```http
GET /public/catalog?currency=VND HTTP/1.1
Accept-Language: vi-VN
```

```http
GET /public/catalog?currency=USD HTTP/1.1
Accept-Language: en-US
```

Test:

- Different currencies/locales return their corresponding payloads.
- CDN cache keys do not drop significant query params.
- `Vary: Accept-Language` when responses depend on the header.
- `ETag`/304 matches the right variant.
- Edge HITs reduce origin requests when policy allows.

### 31.1. Private Responses

```http
GET /me/orders HTTP/1.1
Authorization: Bearer <redacted>
```

When policy forbids storing in HTTP caches:

```http
Cache-Control: no-store
```

`no-cache` allows storage with mandatory revalidation; `private` allows browser storage. Never use `public` for private data. `Vary: Authorization` does not by itself enforce authentication at a CDN.

### 31.2. Two-Account E2E

User A logs in and warms the edge; User B logs in, requests the same URL, and **must not receive A's body**. After revocation/logout, unauthorized responses must not be reused. Verify through the real gateway/CDN route, not just MockMvc.

## 32. Metrics for Key Correctness Testing

Illustrative metric names:

```text
app_cache_lookup_total{cache,tier,result}
app_cache_origin_load_total{source,result}
app_cache_validation_rejected_total{reason}
app_cache_invalidation_total{event}
app_cache_publish_rejected_total{reason}
app_authorization_denied_total{route,reason_class}
```

`result` comes from an enum `HIT`/`MISS`/`STALE`/`ERROR`/`BYPASS`; never attach raw keys, emails, tokens, or principal IDs as labels.

Expected behavior:

```text
Same authorized key twice:
  authCalls=2; repositoryCalls=1

Different tenant:
  t1 data never received by t2

Revoke:
  auth DENY immediately per SLA; cached view not returned

Redis timeout:
  ERROR distinct from MISS

Loader v41 arrives after v42:
  stale publish rejected if invariant requires
```

`MISS` does not always equal `LOAD`: single-flight, batching, retries, refresh, and cancellation produce different counts.

## 33. Test Pyramid and CI Security Gates

| Layer | Test | Suggested cadence |
| --- | --- | --- |
| Unit | `KeyFactory` canonicalization/validation | Every PR |
| Property-based | Equivalence, separation, fuzz | Every PR / periodic |
| Spring integration | Proxy, auth-on-HIT, repo count | Every PR |
| Redis integration | TTL/codec/error/namespace | PRs changing caching |
| Security | Tenant/role/ACL/revoke | All relevant PRs |
| Multi-instance | L1/L2/invalidation | Nightly/staging |
| Concurrency/fault | Stampede/stale loader/outage | Pre-release |
| HTTP/CDN | Vary/private/no-store/cross-account | Before edge rollout |
| Load test | Origin QPS, p95/p99, memory | Canary |

Three mandatory gates:

1. **Cross-tenant with same resource ID:** no cross-tenant values returned.
2. **Revoke-on-HIT:** warm cache then revoke still results in DENY.
3. **Same role, different ACL:** privileged responses are never shared.

Fast unit tests localize bugs; full integration is required to catch proxy, backend, and edge issues. When changing key schemas, keep a safe feature flag/bypass and migration/rollback tests.

## 34. Common Mistakes

| Mistake | Consequence | Test |
| --- | --- | --- |
| Key has SKU only | Cross-tenant leak | T1/T2 same SKU |
| Key has role only | Different ACLs still share | Same role different grant |
| Key is raw URL | Fragmentation | Reorder query params |
| Sort all arrays | Sort priority changes meaning | Ordered sort |
| Mutable List in key | `hashCode` mutates | Immutability |
| Ad-hoc delimiter join | Key collision | Fuzz |
| Token/email in key | Secret exposure | Key/log privacy |
| Auth inside `@Cacheable` | HIT skips body | Revoke-on-HIT |
| Testing `new Service` | Does not test proxy | Spring context |
| Fake always returns constant | Hides collisions | Echo synthetic scope |
| Map mock for Redis | Misses TTL/codec | Real Redis fixture |
| TIMEOUT turned into EMPTY | Wrong data | Error-path |
| Evict key mismatches read key | Stale value | Read-update-read |
| Updating entity cache only | Stale query page | Membership/count |
| TTL replaces revocation | Old ALLOW lingers | Policy epoch/authority |
| Assuming Redis syncs L1 | Stale Pod B | Multi-pod |
| Measuring hit rate only | Wrong HITs still look high | Security assertions |

## 35. PR Review Checklist

1. Are logical identity and cached representation contracts defined?
2. Does tenant come from verified auth rather than just headers/URL?
3. Does visibility sufficiently cover role/principal/ACL/owner?
4. Does authorization/auditing run on HITs as well?
5. Do revocation/permission epochs have SLAs and tests?
6. Does the key include all filters, sort, page, cursor, locale, and currency?
7. Are SETs and ordered lists canonicalized properly?
8. Are nulls/defaults/empty/Unicode/delimiters tested?
9. Is the key immutable, deterministic, and versioned?
10. Are Redis serializers/prefixes stable across pods?
11. Are raw PII/secrets excluded from keys/logs/metrics?
12. Are the Spring proxy and real `CacheManager` tested?
13. Do `@Cacheable`/`@CachePut`/`@CacheEvict` share the key contract?
14. Are `NOT_FOUND`/`FORBIDDEN`/`TIMEOUT` separated?
15. Are query-result membership/order/count invalidated?
16. Are stale loaders/`sourceVersion`/`queryRevision`/`policyEpoch` tested?
17. Do Redis errors and origin concurrency have budgets?
18. Are CDN cache variants/`private`/`no-store` tested?
19. Does CI enforce cross-tenant/revoke/same-role-different-ACL gates?
20. Is there a rollback/bypass if a collision is discovered?

## 36. Comprehensive Scenario Exercise

A SaaS runs 12 Spring Boot pods, Caffeine L1, Redis L2, and PostgreSQL. Product IDs are unique only within a tenant. Product visibility depends on role, team, and ownership.

```http
GET /tenants/{tenantId}/catalog/search
  ?category=keyboard&brand=A&brand=B
  &minPrice=100000&maxPrice=3000000
  &sort=price_asc&page=0&size=20
  &locale=vi-VN&currency=VND
```

A developer writes an anti-pattern:

```java
@Cacheable(
    cacheNames = "catalogSearch",
    key = "#p0.category() + ':' + #p0.page()")
public SearchResult search(SearchInput input) {
    authorization.requireRead(input.tenantId());
    return repository.search(input);
}
```

`SearchInput` above assumes tenant comes from the client and is **not the safe `AuthorizedScope` model**. Furthermore, the team:

- Tested only two identical requests on `t1`.
- Never tested MEMBER after ADMIN warmed the cache.
- Used the raw URL as the Redis key.
- Evicted only `productById` after a price update.
- Shared a negative marker for `FORBIDDEN` and `NOT_FOUND`.
- Counted Redis timeout as `MISS` and returned `null`.
- Used CDN `public` for `/me/orders`.
- Set a 30-minute `ALLOW` TTL despite immediate revocation requirements.
- Let a late v41 loader SET after v42.
- Measured only hit rate in CI.

### 36.1. Questions

1. Which at least ten components does the `category+page` key omit?
2. Name three collisions that could leak or return wrong data.
3. Name three equivalent raw URLs that cause fragmentation.
4. Why must client-passed `tenantId` not be trusted?
5. Can two tenants with the same product ID share a key?
6. Can two MEMBERs with the same role but different ACLs share a privileged DTO?
7. When can a common tenant projection be reused?
8. Why is authorization inside the `@Cacheable` body dangerous?
9. What does the right `auth → scope → key → reader` boundary design look like?
10. What should a test assert when ADMIN warms the cache and an unauthorized MEMBER queries?
11. What should a revoke-on-HIT test assert?
12. How do `policyEpoch`, `sourceVersion`, and `queryRevision` differ?
13. Why are `brand=A,B` and `B,A` equivalent when treated as a SET?
14. Why must sort priorities never be reordered?
15. Give an example of a delimiter collision.
16. Besides key inequality, what must be tested for USD/VND?
17. Can query IDs/counts/facets disclose membership?
18. Why does updating the entity cache not automatically fix a query page?
19. What bug does a mutable `List` inside a key cause?
20. What does a Spring proxy test require?
21. How does self-invocation affect annotations?
22. What does Redis integration add beyond a Map mock?
23. What happens when reads key on `tenant:SKU` while evicts key on `SKU` only?
24. Do `NOT_FOUND`, `FORBIDDEN`, and `TIMEOUT` share the same semantics?
25. Should Redis `TIMEOUT` be recorded as `ERROR` or `MISS`?
26. How do you force ordering and assert on loader v41 after v42?
27. If the v42 entry is evicted before A PUTs v41, what is needed?
28. How do you test two accounts against a CDN-public `/me/orders`?
29. Propose five metamorphic properties.
30. Should a test PASS if source call count is right while the response has the wrong tenant?
31. Does a 90% hit rate prove the cache is secure?
32. Name three CI security gates.
33. Can immediate revocation rely purely on a 30s ALLOW TTL?
34. During a Redis outage, may stale ALLOW be served indefinitely?
35. What migration/rollback tests are needed for a key schema v4 rollout?

### 36.2. Suggested Answers

1. Tenant, visibility/principal/ACL, permission epoch, brand, price bounds, sort, size, locale, currency, schema/query revision.
2. T1/T2 same category/page; ADMIN/MEMBER different views; `sort asc/desc` same page.
3. Reordered query params, explicit defaults, reordered brand SET.
4. Client can alter URL/headers; authorize before lookup.
5. No, for tenant-scoped data.
6. No; resource ACLs may differ.
7. When the value is genuinely identical and every caller is authorized on each request.
8. Cache HIT can skip the method body.
9. `UseCase authorize → verified scope → KeyFactory → Spring cachedReader → repository`.
10. Do not return A-only fields; DENY when permission is lacking.
11. After revocation, the request must DENY even though the cache still holds the entry.
12. Permission version, content version, and query membership/order/count revision.
13. A SET is unordered.
14. Sort order changes ranking/results.
15. `("a:b","c")` vs `("a","b:c")` joined with a colon.
16. Currency conversion, minor units, source query, rounding, payload.
17. Yes; IDs/counts/facets can leak a restricted set.
18. Query membership/order/count are independent of entity detail.
19. Hash/equality can change after PUT.
20. Spring context, `@EnableCaching`, bean proxy, verifying source calls.
21. `this.method()` can bypass the proxy interceptor.
22. Real TTL/codec/errors/namespace/multi-instance.
23. Wrong key evicted, stale data remains.
24. No; `FORBIDDEN` pertains to authorization and `TIMEOUT` is infrastructure.
25. `ERROR`.
26. Latch holding A after reading v41, commit v42, release A, assert v41 is not served.
27. Durable watermark/tombstone/generation or authoritative barrier.
28. A warms the CDN; B calling the same URL must not receive A's body.
29. Reordered SET equals; duplicates equal; different tenant/visibility/epoch gives different key; different sort/page gives different key.
30. Critical FAIL.
31. No; hit rate does not measure correctness or security.
32. Cross-tenant same ID, revoke-on-HIT, same-role different ACL.
33. Not with TTL alone; a revocation protocol meeting the SLA is required.
34. No; fail-safe per security policy.
35. Golden bytes, v3/v4 namespaces, old/new decoding, TTL/invalidation, and bypass/rollback without resurrecting old views.

## Key Takeaways

**Testing cache keys is testing semantics, access control, and freshness**, not merely HIT counts. Two requests may share an entry only when they share the same **verified tenant, visibility scope, parameter semantics, and freshness contract**. Canonicalization turns equivalent filters into HITs; omitting tenant, ACL, sort, page, currency, or version leads to **collisions and data leaks**. Always warm the cache and test **different tenants with the same ID, different roles, same role with different ACLs, and revocation after HIT**, verifying that authorization runs on every request. Unit tests must be paired with Spring proxy integration, Redis TTL/codec checks, multi-pod invalidation, HTTP/CDN variant tests, and stale-loader race tests. Measure source loads, HIT/MISS/ERROR/STALE, auth calls, invalidation lag, and version rejections; **a fast HIT with wrong permissions is always a failure**.
