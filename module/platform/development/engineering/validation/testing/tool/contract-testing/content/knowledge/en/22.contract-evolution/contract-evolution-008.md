# Changing Pagination and Result Ordering

Pagination and sorting are often viewed as presentation details of a list API. Yet for consumers, they are part of the **data and behavior contract**: the same request can return a different subset of records, a different order, a different page count, or a different continuation mechanism after a provider change.

For example, **order-service** calls **catalog-service** to fetch a product list. Initially, the API returns paginated results sorted by **createdAt DESC** by default. After an optimization, the provider switches to cursor pagination and defaults sorting to **name ASC**. The response is still valid JSON and status is still 200, yet the consumer may display items in a different order, skip or duplicate records across pages, fail to understand the new **nextCursor**, miscompute page counts, or construct cache keys that no longer represent the same query.

Therefore, pagination and ordering changes must be evaluated as contract changes. This lesson covers how to specify pagination/sorting, distinguish compatible from breaking changes, design matchers and provider verification with Pact or Spring Cloud Contract in Java/Spring, and strategize API evolution without breaking active consumers.

## 1. Pagination and Sorting Are Part of the Contract

A list API has two responsibilities: selecting the **subset of data** to return and defining a **deterministic order** for that dataset. Pagination without deterministic ordering can return the same record on two pages or skip records between requests. Conversely, a changed default sort order can give consumers different data even though the request has not changed.

Example offset pagination API:

```http
GET /api/products?page=0&size=20&sort=createdAt,desc
Accept: application/json
```

Illustrative response:

```json
{
  "content": [
    {
      "id": "p-101",
      "name": "Keyboard",
      "createdAt": "2026-12-10T09:00:00Z"
    }
  ],
  "page": {
    "number": 0,
    "size": 20,
    "totalElements": 73,
    "totalPages": 4
  },
  "sort": [
    {
      "property": "createdAt",
      "direction": "DESC"
    }
  ]
}
```

Consumers may depend on:
- **content** being an array, even when no records match.
- **page.number** starting at 0.
- **page.size** being the applied page size.
- **totalElements** being total matching elements across the filter, not just the current page count.
- **totalPages** calculated from page size and total elements.
- **sort** reflecting the applied ordering.
- Elements in **content** ordered per the requested sort.

If the provider renames **page.number** to **pageIndex**, changes zero-based indexing to one-based, or returns **content: null** instead of an empty array, consumers can fail even though status remains 200.

**Contracts must express the characteristics the consumer actually uses.** If a consumer only needs the product array sorted by price, do not lock down unrelated metadata. Yet if the consumer builds a "Page 2/4" button, page metadata is a dependency that must be protected.

## 2. Two Sets of Decisions: Pagination and Sorting

### 2.1. Pagination Defines How the Result Set Is Partitioned

| Parameter | Typical meaning | Questions to settle |
|---|---|---|
| **page** | Page index | Zero-based or one-based? |
| **size** | Maximum items per page | What is the provider's maximum cap? |
| **offset** | Starting position | Maximum allowed offset? |
| **limit** | Maximum items | Equivalent to `size`? |
| **cursor** | Continuation marker | Opaque, expiring, or bound to filter/sort? |
| **nextCursor** | Cursor for next query | Null, absent, or empty at end of data? |
| **hasNext** | Whether another page exists | Consistent with `nextCursor`? |
| **totalElements** | Total matching records | Exact or estimated? |

Not every API needs all fields. Contracts should describe the chosen model accurately.

### 2.2. Sorting Defines Record Order

An API may support:
- Single sort field: **sort=price,asc**.
- Multiple sort fields: **sort=category,asc&sort=price,desc**.
- Default ordering when the consumer omits `sort`.
- Null handling rules.
- Case sensitivity or collation rules.
- A tie-breaker field for stable ordering when primary keys tie.

Changing **price ASC** to **price DESC** does not change the JSON schema, yet it alters behavior. It is still a contract change if consumers depend on order.

## 3. Offset Pagination: Simple Yet Sensitive to Data Mutations

Offset pagination typically uses **page** and **size** or **offset** and **limit**.

```http
GET /api/orders?page=1&size=10&sort=createdAt,desc
```

If `page` is zero-based, **page=1&size=10** requests elements 10 through 19 of the sorted set.

Advantages:
- Easy to implement and understand.
- Consumers can jump to an arbitrary page.
- Fits UIs with total page counts and direct navigation.
- Easy to express in request/response contracts.

Limitations: if data mutates between two requests, offsets can cause consumers to see duplicates or skipped records. Suppose the first page holds A–J. Before loading the next page, a new record X is inserted at the top of the list. When the provider recomputes offset 10 over the new dataset, the last record from the previous page may reappear or a record may shift past its expected position.

Offset pagination does not automatically guarantee consistent snapshots across requests. If consumers require snapshot consistency, contracts and APIs need extra mechanisms like snapshot tokens, query timestamps, or cursors.

Contracts should settle:
- Zero-based or one-based page indexing.
- Default and maximum page size.
- Behavior when **page** is negative, **size** is 0, or cap is exceeded.
- Whether out-of-range pages return an empty array or an error.
- Whether total count is computed before or after filtering.
- Default sort order and tie-breaker.
- Metadata types, presence, and meanings.

Never leave consumers guessing these rules from a single sample response.

## 4. Cursor Pagination: Resuming from a Stable Position

Cursor pagination typically uses an opaque token to resume after the last record of the current page.

First request:

```http
GET /api/products?limit=20&sort=createdAt,desc
```

Response:

```json
{
  "items": [
    {
      "id": "p-101",
      "name": "Keyboard",
      "createdAt": "2026-12-10T09:00:00Z"
    }
  ],
  "pageInfo": {
    "nextCursor": "opaque-cursor-example",
    "hasNext": true
  }
}
```

Next request passes the cursor unchanged:

```http
GET /api/products?limit=20&cursor=opaque-cursor-example&sort=createdAt,desc
```

The cursor may encode the sort values and tie-breaker. Consumers should not decode or construct cursors if the contract specifies an opaque cursor; they simply pass back the exact token received into the next request.

Contracts must clarify:
- Is the cursor an opaque string or readable structure?
- Is the cursor bound to filter, tenant, sort order, and page size?
- When does the cursor expire?
- Which status/error code does an invalid cursor return?
- At the end of results, is **nextCursor** null, absent, or empty string?
- Is **hasNext** consistent with **nextCursor**?
- May consumers change sort or filter between requests?

If the provider changes cursor encoding while consumers treat it strictly as opaque and pass it verbatim, the change can be compatible. If consumers parse cursor internals, that encoding has become a dependency and changing it can be breaking.

Cursor pagination reduces offset-drift issues, yet does not automatically guarantee snapshot consistency. Records can still be updated, deleted, or have sort keys changed between requests. If business logic requires snapshots, the provider must define and enforce those semantics.

## 5. Stable Ordering: Tie-Breakers Are Required

A subtle bug is sorting by a non-unique field:

```sql
ORDER BY created_at DESC
```

Multiple records can share the same **created_at**. Databases are not obliged to return tied records in a fixed order without an additional sort key. Two identical requests may return different orders, especially when query plans or data change.

To produce deterministic ordering:

```sql
ORDER BY created_at DESC, id DESC
```

Here **id** is a unique tie-breaker. Contracts do not necessarily force consumers to know SQL, yet must define behavior if consumers rely on stability.

Suppose page size is 2 and three records A, B, C share the same timestamp. Without a tie-breaker, fetching page one might return A, B; fetching page two might reorder them as B, C. The consumer receives B twice and misses a record.

Provider tests need fixtures with two or more records sharing the same primary sort key to verify the tie-breaker. A test using distinct timestamps cannot catch a provider dropping the secondary sort rule.

With cursor pagination, the cursor must contain enough of the sort tuple to resume cleanly, such as **(createdAt, id)**, not just **createdAt** if timestamps are non-unique.

## 6. Compatible Changes vs. Breaking Changes

You cannot conclude a pagination change is compatible merely because the JSON schema remains valid. Examine consumer requests, consumer-read responses, and relied-upon semantics.

| Provider change | Compatibility likelihood | Conditions |
|---|---|---|
| Add optional metadata field | Usually compatible | Consumers ignore unknown fields |
| Add new sort option | Usually compatible | Existing behavior unchanged |
| Keep old sort, add query param alias | Possibly compatible | Alias has identical semantics and no conflict |
| Change default sort | Potentially breaking | Consumers omit sort yet rely on old order |
| Change default sort direction | Potentially breaking | Observed ordering changes |
| Change zero-based to one-based page | Breaking | Consumers send page index under old convention |
| Rename response **content** to **items** | Breaking | Consumers read `content` |
| Remove **totalElements** | Breaking for consumers using total count | Depends on field |
| Switch offset to cursor-only | Usually breaking | Request/response model and navigation change |
| Add **nextCursor** while keeping page/size | Possibly compatible | Old consumers ignore new field |
| Change **nextCursor: null** to omitted field | Potentially breaking | Consumers distinguish null from absent |
| Remove tie-breaker | Potentially breaking behaviorally | Consumers need stable ordering |
| Lower max size | Potentially breaking | Consumers request larger sizes |
| Replace exact total with estimate | Semantically breaking | Consumers need exact counts |

A field can be structurally optional yet behaviorally required by consumers. For example, **sort** is optional in requests, yet consumers rely on a specific default sort. Contracts must protect default behavior as well when it is a dependency.

## 7. Consumer-Driven Contracts for Pagination with Pact

Suppose **search-service** is a consumer of **catalog-service**, needing products sorted by **price ASC** along with page metadata.

Request:

```http
GET /api/products?page=0&size=2&sort=price,asc
```

Expected response:

```json
{
  "content": [
    {"id": "p-2", "price": 100},
    {"id": "p-1", "price": 200}
  ],
  "page": {
    "number": 0,
    "size": 2,
    "totalElements": 3,
    "totalPages": 2
  }
}
```

Illustrative Pact DSL:

```java
@Pact(consumer = "search-service", provider = "catalog-service")
public RequestResponsePact firstProductPage(PactDslWithProvider builder) {
    return builder
        .given("three products are available")
        .uponReceiving("the first page sorted by price ascending")
        .path("/api/products")
        .query("page=0&size=2&sort=price%2Casc")
        .method("GET")
        .willRespondWith()
        .status(200)
        .body(new PactDslJsonBody()
            .minArrayLike("content", 1)
                .stringType("id")
                .integerType("price")
            .closeObject()
            .closeArray()
            .object("page")
                .integerType("number", 0)
                .integerType("size", 2)
                .integerType("totalElements", 3)
                .integerType("totalPages", 2)
            .closeObject())
        .toPact();
}
```

This is an illustrative DSL example for Pact JVM; builder methods/imports and body declarations may differ by version. Integer type matchers verify types and examples without proving elements actually ascend by price. If ordering is a critical dependency, consumer tests must verify client behavior on ordering and provider-side verification must use fixtures with distinguishing values. Never assume JSON type matchers automatically check cross-element relationships in an array.

Consumer tests must call the real client and verify it:
- Sends exact `page`, `size`, and `sort`.
- Maps the response to internal models.
- Preserves ordering if display logic depends on API order.
- Handles empty pages or missing `nextCursor`.
- Does not assume `totalPages` is always present if the contract allows omission.

## 8. Provider Verification Must Have Fixtures That Expose Sort/Page Bugs

A provider test with only one product cannot detect a provider ignoring sorting. Fixtures must be designed so outcomes differ when implementation is wrong.

```text
id   name       price
p-1  Keyboard   200
p-2  Mouse      100
p-3  Monitor    300
```

For request **sort=price,asc**, expected order:

```text
p-2 (100)
p-1 (200)
p-3 (300)
```

If the provider ignores `sort` and returns insertion order, tests can catch the mismatch.

Provider state in Spring Cloud Contract/Pact should seed stable data:

```java
@BeforeEach
void setUpProducts() {
    repository.deleteAll();
    repository.saveAll(List.of(
        new Product("p-1", "Keyboard", 200),
        new Product("p-2", "Mouse", 100),
        new Product("p-3", "Monitor", 300)
    ));
}
```

This is illustrative code; entity constructors and repositories depend on your project. In practice, proper transaction/commit semantics are essential because HTTP requests may run on another thread. If cleanup/seeding runs inside an uncommitted test transaction, application requests may not see the fixture.

For tie-breakers, fixtures need records sharing the same timestamp with different IDs. For example, if the contract requires **createdAt DESC, id DESC**, the order must be **p-12, p-10, p-11** when the first two share timestamps. A fixture with strictly distinct timestamps cannot detect a dropped tie-breaker.

## 9. Spring Cloud Contract: Describing Pagination Requests and Responses

Spring Cloud Contract typically uses a provider-managed DSL to describe interactions and generate provider tests/stubs.

```groovy
Contract.make {
    description "First product page sorted by price ascending"

    request {
        method GET()
        urlPath("/api/products") {
            queryParameters {
                parameter("page", "0")
                parameter("size", "2")
                parameter("sort", "price,asc")
            }
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            content: [
                [id: "p-2", price: 100],
                [id: "p-1", price: 200]
            ],
            page: [
                number: 0,
                size: 2,
                totalElements: 3,
                totalPages: 2
            ]
        )
    }
}
```

This is an illustrative contract; exact syntax and matcher DSL must match your Spring Cloud Contract version. The provider verifier generates tests to send the request and match the response against the contract.

**A single fixed sample response does not prove general sorting algorithms.** If generated tests happen to seed fixtures in the exact same order and the provider returns the sample, check whether test base/state setup seeds sufficiently distinct data to expose sort failures. Combine contracts with purposeful fixtures or supplemental integration tests.

## 10. Changing Default Sort: Breaking Even Without Request Changes

An API has a default sort:

```text
GET /api/products?page=0&size=20
Default: createdAt DESC
```

The consumer omits `sort`, yet displays "Newest products" relying on default behavior. The provider switches the default to **name ASC**. Request and response schemas stay identical, yet the result has a different meaning.

Consumer contracts can describe a request without the `sort` parameter and expect default behavior. Provider verification runs this interaction against fixtures whose `createdAt` order differs from `name` order so mismatches surface.

Safe path:
- Keep the old default sort and require consumers to send the new sort explicitly.
- Or add a query parameter/versioned endpoint to opt in to the new default.
- Migrate consumers to the new behavior, publish new Pacts, and verify the provider.
- Change the global default only after active consumer versions have switched or accepted the new semantics.

Never silently change a default just because the provider views sorting as an internal detail.

## 11. Switching Offset Pagination to Cursor Pagination

This is typically a major change because request and response models differ.

Before:

```http
GET /api/orders?page=2&size=50
```

After:

```http
GET /api/orders?limit=50&cursor=opaque-token
```

Previous response:

```json
{
  "content": [],
  "page": {
    "number": 2,
    "size": 50,
    "totalPages": 10
  }
}
```

New response:

```json
{
  "items": [],
  "pageInfo": {
    "nextCursor": null,
    "hasNext": false
  }
}
```

This is not merely renaming query parameters. Consumers may rely on jumping to arbitrary pages, total page counts, bookmark URLs, retrying a specific page, cache keys, and loading progress bars. Cursor pagination may lack `totalPages` or random access. If consumers need those features, migration requires business changes on the consumer side.

Transition strategies:
1. **Versioned endpoint:** keep **/api/v1/orders** for offset and add **/api/v2/orders** for cursor.
2. **Parallel support:** temporarily support both `page`/`size` and `cursor`/`limit`, explicitly forbidding mixing both groups or defining conflict precedence.
3. **Consumer-side adapter:** maintain an offset interface for old consumers while honestly handling random-access and total-count limits.

In all three options, Pact/Spring Cloud Contract must describe both old and new contracts during the overlap period.

## 12. Changing Page Size and Maximum Caps

Suppose a consumer sends **size=100**. The provider lowers the maximum size from 100 to 50. The provider may return 400 when `size` exceeds the cap or silently clamp to 50 and return metadata **size=50**. Both approaches can alter consumer behavior: request counts increase, and UIs or batch jobs lose assumptions about batch sizes per fetch.

Contracts must define:
- Default and maximum values.
- Behavior for negative, zero, or oversized `size`.
- Whether metadata reflects requested size or effective size.
- Whether warnings/headers appear upon clamping.
- Whether consumers may rely on the response `size` value to continue pagination.

An `integerType` matcher checks only that `size` is an integer, without expressing **1 <= size <= 50**. Provider tests are needed for boundary values and negative cases if consumers depend on them.

## 13. Multi-Sort and Precedence Rules

APIs may allow multiple sort keys:

```http
GET /api/products?sort=category,asc&sort=price,desc
```

Meaning:
1. Sort by `category` ascending.
2. Within the same category, sort by `price` descending.
3. If still tied, apply a stable tie-breaker like `id`.

Changing precedence to **price DESC, category ASC** changes results even though both fields and directions remain present. Contracts must show how consumers send multiple sort keys and how providers process them. If Spring binds repeated query parameters, test multi-value binding accurately to avoid accidentally reading only the last value.

Providers should allowlist sort fields. A request like **sort=password,asc** must be rejected or handled per clear policy. Contracts can include interactions for valid sorts and error interactions for unsupported fields. Never let consumers pass arbitrary field names that expose internal attributes or create unsafe queries.

## 14. Null Handling, Collation, and Timezone Affect Ordering

Two providers can both fulfill **sort=lastName,asc** yet produce different orders due to:
- Nulls sorting first vs. last.
- Case-sensitive vs. case-insensitive comparison.
- Locale collation.
- How Vietnamese diacritics are normalized.
- Timestamp timezone conversions or milli/micro/nanosecond precision.
- How strings with whitespace or Unicode are compared.

If consumers depend on specific normalization rules, document semantics explicitly. For instance, an API sorting Vietnamese names may need appropriate collation rather than relying on environment-dependent default database collations.

Consumers generally do not need to know whether the provider uses PostgreSQL `NULLS LAST` or a Java comparator. Yet if they depend on null ordering or collation, contracts should describe observable results without locking down internal provider implementation.

## 15. Empty Pages, Out-of-Range Requests, and Response Envelopes

Edge cases are easily overlooked.

Empty list:

```json
{
  "content": [],
  "page": {
    "number": 0,
    "size": 20,
    "totalElements": 0,
    "totalPages": 0
  }
}
```

Some APIs return `totalPages=1` even with zero items; what matters is consistent, documented semantics understood by consumers.

Out-of-range pages, such as **page=99** when only 4 pages exist, may return **content=[]** with page 99 metadata or return an error. There is no universal default across all APIs; the contract must settle what the provider guarantees.

A cursor API reaching the end may return:

```json
{
  "items": [],
  "pageInfo": {
    "hasNext": false,
    "nextCursor": null
  }
}
```

If consumers distinguish **nextCursor: null** from an absent field, matchers must protect that exact distinction. If consumers check only **hasNext**, avoid creating unnecessary dependencies on how the provider serializes null.

## 16. Total Count Metadata and Query Cost

**totalElements** can be expensive on large datasets. Providers may want to drop exact totals or replace them with **totalCountEstimate**. This is a semantic change, not just a schema change:
- UIs may lose the last page number.
- Batch consumers may use totals to determine whether loading finished.
- Analytics may compare total result counts.
- Consumers may distinguish zero data from an uncomputed total.

If total count must be dropped, introduce a new API/response version or explicit query mode. Keep the old field during transition, or provide **countMode=none|exact|estimate** with clear semantics. Never switch exact values to estimates while keeping the name `totalElements` if consumers treat it as exact.

## 17. Contracts for Pagination Sequences, Not Just Single Pages

A single first-page interaction verifies response structure, yet does not prove consumers paginate properly across pages.

For offset pagination:
1. Request page 0, size 2.
2. Request page 1, size 2.
3. Verify no duplicate records appear in a snapshot fixture.
4. Verify the entire sequence matches the sort order.

For cursor pagination:
1. Send initial request without cursor.
2. Extract `nextCursor`.
3. Send exact cursor in the next request.
4. Verify the next page starts after the previous page's sort tuple.
5. When `hasNext=false`, stop sending follow-up cursor requests.
6. Test invalid/expired cursors per error contract if handled by consumer.

Pact interactions model individual requests/messages, yet a Pact does not always enforce cross-interaction session state across requests. When sequence properties must be checked, supplement with integration tests or workflow tests using snapshot fixtures.

Anti-duplicate/anti-skip tests should drain all pages from a stable fixture and verify:
- Total received IDs equal fixture ID count.
- Each ID appears exactly once.
- Full ID sequence matches the defined comparator.
- Final page reports no next page.
- No out-of-filter records appear.

## 18. Cache Keys, Links, and Bookmarks Are Often-Forgotten Dependencies

Consumers may cache by URL:

```text
/products?page=1&size=20&sort=price,asc
```

If the provider changes the default sort while consumers omit `sort` from URLs, cache keys no longer reflect actual data order. The same URL can serve data with altered semantics after rollout.

Cursors may also be bound to sort/filter parameters. If a consumer changes filters while reusing an old cursor, the provider may error or return unexpected results. Contracts must specify whether cursors are valid only for the original query.

Some APIs return links:

```json
{
  "links": {
    "self": "/api/products?page=0&size=20",
    "next": "/api/products?page=1&size=20"
  }
}
```

If consumers follow `links` instead of building queries themselves, the structure and meaning of `next` are dependencies. Renaming `next` to `nextPage` or changing relative URLs to absolute URLs can break parsers, proxies, and security policies.

## 19. Spring MVC: Request DTOs and Sort Mapping

A Spring controller can accept `Pageable`:

```java
@GetMapping("/api/products")
public Page<ProductResponse> list(
        @PageableDefault(
            size = 20,
            sort = "createdAt",
            direction = Sort.Direction.DESC
        )
        Pageable pageable) {
    return productService.findProducts(pageable)
        .map(ProductResponse::from);
}
```

This illustrates Spring Data Web usage. Actual behavior depends on resolver configuration, sort property mapping, and project serializers.

Key considerations:
- `Pageable` can apply default page/size/sort.
- Sort fields should map to allowed properties; they do not need to match DB column names.
- `Page` serialization can change across Spring Data/Jackson versions or DTO wrappers.
- Never let default framework serialization become a public contract unintentionally.
- For stable responses, map `Page` into a public DTO with explicit fields.

Example DTO:

```java
public record ProductPageResponse(
    List<ProductItem> content,
    PageMetadata page,
    List<SortMetadata> sort
) {}

public record PageMetadata(
    int number,
    int size,
    long totalElements,
    int totalPages
) {}

public record SortMetadata(
    String property,
    String direction
) {}
```

Explicit DTOs make contracts clearer than returning Spring Data internal objects directly. During framework upgrades, providers are far less likely to alter response envelopes accidentally due to serialization defaults.

### Validating Sort Fields

Do not pass arbitrary sort property names straight into queries without allowlisting. Map public sort keys to domain properties:

```java
private static final Map<String, String> SORT_FIELDS = Map.of(
    "name", "normalizedName",
    "price", "priceMinor",
    "createdAt", "createdAt"
);
```

This only illustrates mapping; validate direction, duplicate sort fields, and fallback/error behavior as well. Public contracts should use stable names without leaking internal persistence property names.

## 20. Evolving Contracts via Expand-and-Migrate

When pagination needs to change, evolve in observable steps:

1. **Survey dependencies:** identify which consumers use page indexes, total counts, default sorts, cursors, or links.
2. **Define the new contract:** request/response shapes, boundary values, ordering, and error semantics.
3. **Expand provider:** support new behavior while maintaining the old contract.
4. **Publish and verify:** consumers publish new Pacts; provider verifies both old and new Pacts, or Spring Cloud Contract retains supported contract versions.
5. **Deploy compatible provider:** roll out provider first when it can serve both old and new consumers.
6. **Migrate consumers:** each consumer moves to the new pagination/sort, publishes corresponding Pacts, and passes compatibility gates.
7. **Monitor deployed versions:** never delete old contracts while old consumer versions remain active.
8. **Retire old behavior:** only after supported consumers have switched and deployment records/telemetry confirm zero remaining dependency.

For offset-to-cursor migration, initially the provider supports both:

```text
GET /api/v1/orders?page=0&size=50
GET /api/v2/orders?limit=50&cursor=...
```

Consumer A continues using v1. Consumer B switches to v2. Provider verification must prove both contracts are satisfied during overlap. Once Consumer A is no longer deployed/released per policy, the provider can retire v1.

## 21. How Do Pact Broker and Spring Cloud Contract Support Evolution?

### Pact

- Consumer tests generate Pacts for pagination/sorting interactions.
- Pact Broker stores Pacts by consumer version/branch.
- Provider verification tests API responses against each selected Pact.
- Provider publishes verification results by provider version.
- `can-i-deploy` evaluates the candidate against consumer versions recorded in the environment.

If an old deployed consumer requires `page`/`totalPages` while a new consumer on `main` uses cursors, the provider must support both or use an appropriate rollout/versioning strategy.

### Spring Cloud Contract

- Contract DSL describes pagination and sort requests/responses.
- Contract Verifier generates provider tests.
- Stub artifacts for consumer tests can be published with versions.
- Consumers use Stub Runner to verify clients.
- CI governs compatibility across contract/stub versions per project policy.

Neither tool converts offset to cursor automatically or knows on its own which consumers dropped an old dependency. Teams must define contract versions, rollout order, and retirement criteria.

## 22. Changes That Warrant Separate Contract Tests

| Category | Recommended interaction |
|---|---|
| Default behavior | Omit sort; verify default order |
| Explicit sorting | Send one sort key and direction |
| Multi-sort | Send multiple sort keys, verify precedence |
| Pagination | First page, next page, page size |
| Empty result | Empty array and metadata |
| Out of range | Out-of-bounds page per agreed behavior |
| Invalid page/size | Negative, 0, over-cap values |
| Stable ordering | Records sharing the primary sort key |
| Cursor continuation | Pass `nextCursor` to subsequent request |
| Invalid/expired cursor | Error response if consumer handles it |
| Null/collation | Only when consumers depend on these semantics |
| Total count | Exact/estimate/omitted per contract |
| Filter + sort | Filtering does not break or reorder unexpectedly |
| Backward compatibility | Old behavior during migration |

You do not need to cram everything into one Pact. Split interactions by actual consumer dependencies and keep provider fixtures isolated.

## 23. Common Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Checking only status 200 and schema fields | Fails to detect changed sorting | Order-distinguishing fixtures, verify consumer behavior |
| Sorting by non-unique field | Duplicates/skips across pages | Add stable tie-breaker |
| Silently changing default sort | Consumers see different order with same request | Contract for default behavior, versioning/opt-in |
| Switching offset to cursor without versioning | Old consumers cannot construct new requests | Parallel support or versioned endpoints |
| Assuming cursor is an encoded page number | Consumers parse internals, couple to implementation | Define cursor as opaque if intended |
| Dropping total count while keeping old field name | Consumers misinterpret semantics | Change contract explicitly or add count mode |
| Changing null to absent | Consumers may error on deserialization/logic | Explicit presence/null contracts |
| Testing only one page | Misses duplicates/skips | Test page/cursor sequences and snapshot fixtures |
| Fixtures accidentally ordered like expected sort | Broken sort still PASSES | Seed data in reverse order or with tie values |
| Deleting old contract as soon as `main` migrates | Old production versions break | Track deployed/released consumers |
| Returning framework `Page` directly as API contract | Framework upgrades alter serialization unintentionally | Stable public response DTOs |
| Not validating sort fields | Unwanted queries or leaked internal fields | Allowlist public sort keys |

## 24. Checklist for Reviewing Pagination and Sorting Changes

Before merging provider changes:
- [ ] Identified which consumers use `page`/`size`, `offset`/`limit`, or `cursor`.
- [ ] Explicitly documented zero-based/one-based page semantics.
- [ ] Default page size and max size do not change silently.
- [ ] Default sort and direction are protected by tests.
- [ ] Multi-sort ordering and precedence are defined.
- [ ] A tie-breaker exists for deterministic results when sort keys collide.
- [ ] Null handling, collation, and timestamp precision are clear if depended upon.
- [ ] Response envelopes, field names, and null/absent semantics are preserved or versioned.
- [ ] `totalElements`/`totalPages` preserve their meaning or have a migration path.
- [ ] Cursors are defined as opaque/structured with rules for expiry/filter/sort binding.
- [ ] Empty pages, out-of-range, and invalid requests have clear behavior.
- [ ] Consumer Pact tests call the real client and verify request parameters.
- [ ] Provider verification uses fixtures capable of exposing sort/pagination bugs.
- [ ] Multi-page sequence tests exist when preventing duplicates/skips is required.
- [ ] Old contracts remain verified while old consumers are still deployed/released.
- [ ] CI uses accurate consumer/provider versions and compatibility gates.
- [ ] Old behavior is retired only after supported consumer versions have migrated.

## 25. Case Study Exercises

### Scenario A — Changing Default Sort

Previously the API defaulted to **createdAt DESC**. The provider switches to **name ASC** without changing the response schema. The consumer omits `sort` and displays "Newest."

**Analysis:** Behaviorally breaking because the consumer relies on default order. Requires a contract for requests without `sort`, fixtures where `createdAt` and `name` produce different orders, and a consumer migration path if the default must change.

### Scenario B — Dropping totalPages

The provider drops **totalPages** because count queries are expensive. A consumer uses it to display "Page 2/8."

**Analysis:** Breaking for that consumer. Add a count mode, a new endpoint, or cursor UI; do not delete the field while consumers still use it.

### Scenario C — Colliding Sort Keys

The provider sorts by **createdAt DESC**, yet multiple products share the same timestamp. Consumers fetch two pages and receive a duplicate product.

**Analysis:** Needs a unique tie-breaker like **id DESC** and multi-page tests with tied-timestamp fixtures. Single-page contracts asserting only status/body types miss this bug.

### Scenario D — Offset Switched to Cursor

The provider keeps only **limit** and **cursor**, dropping **page** and **totalPages**. An old consumer needs to jump directly to page 5.

**Analysis:** Cursors do not inherently support random access. The consumer needs UI/logic changes or an adapter/versioned endpoint. Verify old contracts while old consumers still run.

### Scenario E — Null Cursor Becomes Absent

Previously the provider returned **nextCursor: null** at the end of results. After serializer tuning, the field is omitted completely. A consumer deserializes into a type requiring presence.

**Analysis:** Potentially breaking even though the field is nullable. Pacts must reflect presence/null dependencies accurately, or consumers must be updated to handle both per policy.

### Scenario F — Page Size Clamped

Consumer requests **size=100**, provider caps at 50 and returns metadata **size=50**. A consumer batch job still assumes each request fetches 100 items.

**Analysis:** Must clearly define requested vs. effective size and verify consumers read actual metadata. Changing max caps can impact request counts, throughput, and timeouts.

### Scenario G — Green Pact Yet Broken Sort

The Pact checks only that `content` is an array and `price` is a number. The provider returns descending order despite ascending requested.

**Analysis:** Type matchers cannot prove order. Consumer tests must verify actual behavior; provider tests need distinguishing fixtures and ordering assertions. Supplement with full-sequence integration tests if needed.

### Scenario H — Old Consumer Still on Release Branch

`main` moved to the cursor API, yet an old consumer from `release/1.x` remains deployed calling `page`/`size`.

**Analysis:** Never delete the offset contract just because `main` Pacts stopped using it. Consider deployed/released versions in the Broker and retire old behavior only after old versions leave support.

## Conclusion

**Pagination and result ordering are API behavior, not merely data presentation.** Changing page indexing, page size, total counts, cursors, default sorts, multi-sorts, null ordering, or tie-breakers can break consumers even when responses stay valid JSON with status 200.

To evolve safely, state semantics clearly in contracts, use Pact consumer tests and provider verification or Spring Cloud Contract Verifier, craft fixtures that expose sort/duplicate/skip bugs, and maintain old contracts while multiple consumer versions coexist. Transition or remove pagination/sorting behavior only with evidence from deployed consumer versions and CI/CD compatibility gates.
