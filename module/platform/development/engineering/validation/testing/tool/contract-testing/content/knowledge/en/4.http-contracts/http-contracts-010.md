# Pagination, Filtering, and Sorting Metadata

An endpoint returning a list often looks simple: the consumer calls `GET /orders`, and the provider returns orders. Yet as data grows, integrations start depending on **how records are selected, paginated, and ordered**. If the provider silently switches page numbering from 0-based to 1-based, ignores a filter, or returns unsorted records, the response may still be valid JSON with HTTP 200 while the consumer displays wrong results, duplicates rows, or skips orders.

In contract testing for Java/Spring, Pact and Spring Cloud Contract help turn these expectations into testable interactions. Pact Broker stores and correlates verification evidence across consumer-provider versions prior to deployment. This lesson belongs to the **HTTP Contracts** chapter, focusing on specifying and testing **pagination, filtering, and sorting** across both requests and responses.

## 1. Context: A List Endpoint Carries Many Implicit Commitments

Suppose `order-dashboard` consumes `orders-api`. The dashboard needs to show the two newest confirmed orders and support navigating to the next page:

```http
GET /orders?status=CONFIRMED&page=0&size=2&sort=createdAt,desc HTTP/1.1
Accept: application/json
```

Illustrative response:

```json
{
  "items": [
    {
      "id": "ord-103",
      "status": "CONFIRMED",
      "createdAt": "2026-11-12T10:30:00Z"
    },
    {
      "id": "ord-102",
      "status": "CONFIRMED",
      "createdAt": "2026-11-11T08:00:00Z"
    }
  ],
  "page": 0,
  "size": 2,
  "totalElements": 3,
  "totalPages": 2,
  "hasNext": true,
  "sort": "createdAt,desc"
}
```

In this example, the provider has three matching orders; the first page (0-indexed) contains the two newest orders; the second page has one order. This is an **example API contract**, not a mandatory standard format for every Spring application. A project may use `content` instead of `items`, custom metadata, or `links.next` for pagination links. Contracts must record the exact agreement both applications actually use.

A consumer can depend on several details simultaneously:

| Interface aspect | Example | Meaning to consumer |
|---|---|---|
| Filter | `status=CONFIRMED` | Retrieve only orders matching the requested status |
| Page index | `page=0` | First page is numbered 0 |
| Page size | `size=2` | At most two rows per page |
| Ordering | `sort=createdAt,desc` | Newer orders appear first |
| Page content | `items` | Records matching the filter and ordering |
| Position info | `page`, `size` | Know current page and requested size |
| Continuation info | `hasNext` or `nextCursor` | Decide whether loading more pages is allowed |
| Totals | `totalElements`, `totalPages` | Display page counts, if committed by the API |

An effective contract clearly separates **what is checked in the request**, **what is checked in response data**, and **what constitutes business semantics**. Asserting only HTTP 200 and array type does not prove the provider filtered and sorted properly.

## 2. Designing Request Query Parameters

The query string is part of the HTTP interface alongside method, path, headers, and body. Common parameters:

```text
GET /orders
  ?status=CONFIRMED
  &createdFrom=2026-11-01T00%3A00%3A00Z
  &page=0
  &size=20
  &sort=createdAt%2Cdesc
```

The URI above percent-encodes colons in the timestamp and the comma in the sort value. At the HTTP layer, URIs may appear with equivalent encodings; contracts should protect **decoded parameter values under URL rules**, avoiding brittle checks on raw string representation unless needed.

Agree on a convention table before writing Pacts:

| Parameter | Type/value domain | Example default | Rules to define |
|---|---|---|---|
| `page` | Non-negative integer | `0` | 0-based or 1-based; handling out-of-range pages |
| `size` | Positive integer | `20` | Maximum allowed value and behavior when exceeded |
| `status` | Enum such as `NEW`, `CONFIRMED`, `CANCELLED` | Unfiltered | Case sensitivity; multi-status support |
| `createdFrom` | ISO 8601 timestamp with time zone | No lower bound | Inclusive or exclusive bound |
| `createdTo` | ISO 8601 timestamp with time zone | No upper bound | Inclusive or exclusive bound |
| `sort` | Field name and direction | `createdAt,desc` | Allowed fields; handling invalid values |

Defaults in the table are **illustrative choices**. If the provider currently defaults to `page=1` or `size=50`, the contract must reflect that exact rule. Never rely on implicit framework defaults and expect consumers to guess them.

### 2.1. Distinguishing omitted, empty, and concrete values

The following requests can mean different things:

```text
GET /orders
GET /orders?status=
GET /orders?status=CONFIRMED
GET /orders?status=CONFIRMED&status=CANCELLED
GET /orders?status=CONFIRMED,CANCELLED
```

The provider must define: does omitting `status` mean no filter or an error? Is `status=` a valid empty filter or invalid? Are multiple values sent as repeated parameters or CSV? In Spring MVC `@RequestParam List<String>`, parsing and binding depend on declaration and configuration; never treat repeated parameters and CSV as equivalent without API agreement.

If the consumer supports only one status, Pact should specify exact `status=CONFIRMED` rather than inadvertently permitting all other forms.

### 2.2. Rules for combining filters

When multiple parameters appear, the provider must define combination semantics:

- `status=CONFIRMED&customerId=cus-7`: normally interpreted as an intersection (AND), though this must be stated explicitly.
- Multiple values for the same filter, e.g., two `status` params: normally interpreted as OR; define the convention.
- `createdFrom` and `createdTo`: agree on inclusive vs. exclusive bounds, time zones, and second/millisecond precision.
- Invalid or conflicting values, e.g., `createdFrom` after `createdTo`: return a designed error response rather than silently adjusting the range.

When filters affect pagination, **total record counts and next-page availability must be computed over the filtered dataset**. If filters change while keeping an old cursor, the API must define behavior explicitly (typically requiring pagination reset).

## 3. Offset/Page Pagination: Requests and Metadata

A common pattern is **page/size** or **offset/limit**:

```text
GET /orders?page=0&size=2
GET /orders?offset=0&limit=2
```

With 0-based page numbering, the corresponding offset is usually:

```text
offset = page * size
```

These two styles must not be treated as implicit aliases. If the provider exposes `page/size`, consumers must send those parameters. A backend may support both, yet that is a separate feature requiring documentation and testing.

A page-based response may include:

```json
{
  "items": [
    { "id": "ord-103" },
    { "id": "ord-102" }
  ],
  "page": 0,
  "size": 2,
  "totalElements": 3,
  "totalPages": 2,
  "hasNext": true
}
```

Metadata fields must be defined precisely:

- `page`: actual returned page index or requested index? If `page=100` is out of bounds, does the provider echo `100` or return the last page?
- `size`: **requested** page size or **applied** size after clamping to a maximum?
- `totalElements`: filtered record count at query time or global system count?
- `totalPages`: how is it computed when zero records match? With positive size, the common formula is ceiling division `totalElements / size`, yielding 0 pages when total is 0; agree on the convention.
- `hasNext`: reflects remaining items in the filtered, sorted set or merely compares current page length?

Not every API has exact totals: counting records can be expensive or volatile. APIs may publish only `hasNext`/`next`. If the consumer does not need totals, avoid forcing `totalElements` and `totalPages` commitments by blindly serializing framework objects.

### 3.1. First page, middle page, last page, and empty page

A meaningful interaction set should test:

| Scenario | Request | Illustrative expected response |
|---|---|---|
| First page with next page | `page=0&size=2` | Two records, `hasNext=true` |
| Final page | `page=1&size=2` | One record, `hasNext=false` |
| Empty set after filtering | `status=CANCELLED&page=0&size=2` | `items=[]`, `hasNext=false` |
| Page beyond total pages | `page=20&size=2` | Empty page or error per agreement |
| Negative values | `page=-1&size=2` | Validation error per API policy |
| Exceeding max size | `size=10000` | Error or clamped size per API policy |

No single response applies universally. For instance, Spring Data `Page` has its own structure and metadata; serializing `Page<T>` directly can couple consumers to framework internals. An explicitly designed, versioned response DTO usually keeps contracts far more stable.

### 3.2. Limitations of offsets when data mutates

Page/offset is intuitive yet cannot prevent duplicates or skipped rows if data is inserted or deleted between calls. Suppose a consumer loads page 0 (`ord-103`, `ord-102`), then a new order is inserted before page 1 is fetched. Offsets shift, causing `ord-102` to reappear.

Contract tests verify responses under a **deterministic data state**, yet do not prove multi-request consistency across mutating data. If flows require stable traversal, consider cursor/keyset pagination and supplemental integration or domain tests.

## 4. Cursor Pagination and Continuation Tokens

Instead of page indices, APIs can return a cursor marking the continuation point:

```http
GET /orders?status=CONFIRMED&limit=2&sort=createdAt,desc
```

Illustrative response:

```json
{
  "items": [
    { "id": "ord-103", "createdAt": "2026-11-12T10:30:00Z" },
    { "id": "ord-102", "createdAt": "2026-11-11T08:00:00Z" }
  ],
  "nextCursor": "eyJwYWdlIjoyfQ",
  "hasMore": true
}
```

The consumer passes the cursor on the next request:

```http
GET /orders?status=CONFIRMED&limit=2&sort=createdAt,desc&cursor=eyJwYWdlIjoyfQ
```

The token above is synthetic. In practice, cursors should be treated as **opaque**: consumers store and forward them verbatim without decoding or constructing internal tokens. Tokens may encode filter state, sort direction, snapshots, or expirations; if the provider changes token encoding, consumers must not depend on internal token structure.

The contract must define:

1. **Parameter and response field names:** `cursor`, `nextCursor`, `limit`, `hasMore`.
2. **End-of-list state:** `nextCursor=null`, omitted field, or empty string? Make the convention consistent.
3. **Parameter binding constraints:** may `status`, `limit`, or `sort` change while reusing an older cursor?
4. **Invalid/expired cursors:** which error is returned and how should the consumer recover?
5. **Consistency model:** does the cursor traverse a snapshot or relative positions in a mutating set?

For cursors, contract tests typically check **valid typed tokens usable in scenarios**, rather than locking every request to one random token string. To prove a page-one token actually retrieves page two, multi-step integration tests beyond a single interaction may be required.

### 4.1. Next-page links

An API may alternatively provide:

```json
{
  "items": [
    { "id": "ord-103" }
  ],
  "links": {
    "next": "/orders?status=CONFIRMED&cursor=abc123"
  }
}
```

Consumers can follow `links.next` instead of building queries manually. If that is the agreed behavior, contracts should verify link form (relative vs. absolute URI), preserved query parameters, and end-of-list behavior. Do not verify only `items` and forget `links.next` when the UI relies on that link.

## 5. Filtering: Verifying Effectiveness, Not Just Parameter Parsing

Consider these requests:

```text
GET /orders?status=CONFIRMED
GET /orders?status=CANCELLED
GET /orders?customerId=cus-7&status=CONFIRMED
GET /orders?createdFrom=2026-11-01T00%3A00%3A00Z
```

If the provider parses `status=CONFIRMED` yet still returns `CANCELLED` orders, parameter parsing succeeded while filtering failed. Therefore, contracts should include at least one scenario with a **contrast fixture**:

- Orders matching the filter exist.
- At least one order NOT matching the filter exists.
- The response contains only matching orders on the requested page.

For example, provider state `three confirmed orders and one cancelled order exist` makes clear that the test checks filtering rather than a database that happens to hold only confirmed orders. If every seeded record is confirmed, a provider ignoring filters still passes accidentally.

When filters span multiple conditions, include separate AND and boundary scenarios. For example, `createdFrom` may be inclusive of the start instant; if the consumer depends on that rule, fixtures need records **on the boundary**, **before it**, and **after it**. Never use CI runner wall-clock time as reference data, or tests will drift.

### 5.1. Invalid inputs and response policy

A contract may specify:

```http
GET /orders?status=UNKNOWN&page=-1 HTTP/1.1
Accept: application/json
```

Illustrative error response:

```json
{
  "code": "INVALID_QUERY_PARAMETER",
  "message": "page must be non-negative"
}
```

HTTP 400 may apply here, yet status code and error schema must match the real API agreement. When multiple parameters are invalid, decide whether the provider reports the first error or all errors. Consumers relying on `code` to show messages must assert `code`; avoid locking explanatory `message` prose if only `code` is needed.

## 6. Sorting: Field Names, Direction, and Deterministic Order

A sort parameter is more than "sorting allowed"—it needs deterministic semantics. For example:

```text
sort=createdAt,desc
sort=createdAt,asc
sort=totalAmount,desc
```

Contracts must settle:

- Allowed public field names: `createdAt`, `totalAmount`, `status`... These are **public API names**, not necessarily SQL column names.
- Direction syntax: is `asc`/`desc` case-sensitive; what is the default if direction is omitted?
- Default order when `sort` is omitted.
- Whether multiple sort fields or repeated `sort` parameters are supported.
- Rules for `null` values, accented text, case sensitivity, and time zones.
- Error behavior when an unsupported sort field is requested.

### 6.1. Why secondary tie-breakers prevent duplicate/missing items across pages

If multiple orders share the same `createdAt`, `ORDER BY created_at DESC` does not guarantee relative ordering among tied rows. Fetching `page=0` and `page=1` under non-deterministic ties can duplicate or drop rows.

Safer design enforces total ordering, e.g.:

```sql
ORDER BY created_at DESC, id DESC
```

In that case, `sort=createdAt,desc` carries an **implicit** convention that the provider breaks ties with `id DESC`. Agree on this convention and verify it with tests containing multiple records sharing `createdAt`. You do not need to expose `id` as a public sort key, yet consumers need stable pagination.

When supporting multiple client-specified sort keys, define precedence. For instance, `sort=createdAt,desc&sort=id,asc` is not equivalent to `sort=id,asc&sort=createdAt,desc`. Many servers treat repeated parameters as an ordered list; contracts and tests must follow the official syntax.

### 6.2. Sort echoed in metadata

Providers may return `sort` as a string, object, or list of criteria:

```json
{
  "sort": [
    { "property": "createdAt", "direction": "DESC" },
    { "property": "id", "direction": "DESC" }
  ]
}
```

If the consumer only reads `items` in returned order, detailed sort metadata may stay outside the contract. If the consumer displays a "Newest first" badge driven by response `sort`, that metadata path and value become part of the contract. Never assert metadata simply because Spring Data happens to serialize it.

## 7. Writing Pact Consumer Interactions for Pagination, Filtering, and Sorting

The example below uses Pact JVM with JUnit 5. Fixed response data matches the defined provider state: three `CONFIRMED` orders and one `CANCELLED` order; sorting by `createdAt DESC` produces `ord-103`, `ord-102`, `ord-101`.

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "orders-api")
class OrdersListPactTest {

    @Pact(consumer = "order-dashboard")
    RequestResponsePact firstConfirmedPage(PactDslWithProvider builder) {
        return builder
            .given("three confirmed orders and one cancelled order exist")
            .uponReceiving("dashboard requests first confirmed orders page newest first")
                .method("GET")
                .path("/orders")
                .query("status", "CONFIRMED")
                .query("page", "0")
                .query("size", "2")
                .query("sort", "createdAt,desc")
            .willRespondWith()
                .status(200)
                .headers(Map.of("Content-Type", "application/json"))
                .body("""
                    {
                      "items": [
                        {"id": "ord-103", "status": "CONFIRMED"},
                        {"id": "ord-102", "status": "CONFIRMED"}
                      ],
                      "page": 0,
                      "size": 2,
                      "totalElements": 3,
                      "hasNext": true
                    }
                    """)
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "firstConfirmedPage")
    void showsFirstPageInExpectedOrder(MockServer mockServer) {
        OrdersClient client = new OrdersClient(mockServer.getUrl());

        OrderPage page = client.findOrders("CONFIRMED", 0, 2, "createdAt,desc");

        assertEquals(List.of("ord-103", "ord-102"),
                     page.items().stream().map(OrderItem::id).toList());
        assertEquals(3, page.totalElements());
        assertTrue(page.hasNext());
    }
}
```

This is an illustrative example using Java text blocks (Java 15+) and assuming `OrdersClient`, `OrderPage`, and `OrderItem` exist in the application. Projects must configure Pact JVM and client classes appropriately. Design highlights:

1. `@Pact(consumer = "order-dashboard")` and `@PactTestFor(providerName = "orders-api")` keep participant identities stable.
2. `query(...)` specifies each parameter sent by the consumer. When URIs require percent-encoding, clients should use standard URI builders rather than manual string concatenation.
3. `given(...)` requests a provider state containing both matching and non-matching records.
4. `uponReceiving(...)` clearly states intent: first page, confirmed, newest first.
5. The sample body locks IDs, ordering, and metadata for this fixture—appropriate for a deterministic scenario; avoid locking non-deterministic values from live environments.
6. The test exercises real client code, asserting ordered IDs, total, and next-page flag. It protects both how the consumer constructs queries and how it decodes responses.

Pact offers many matchers for types, values, and arrays. Here, raw JSON highlights a scenario needing **specific page contents and ordering**. For endpoints with dynamic IDs or extensible fields, use matchers for shapes/types of fields the consumer actually reads, while keeping deterministic-fixture interactions or tests to verify filtering and sorting semantics.

### 7.1. Adding final-page and empty-result interactions

Do not assume a first-page interaction covers all logic. Two useful additional interactions:

| Interaction description | Provider state | Query | What to assert |
|---|---|---|---|
| `dashboard requests final confirmed orders page` | Same dataset of three confirmed orders | `page=1&size=2` | Single final order, `hasNext=false` |
| `dashboard filters orders with no matches` | Zero orders in `CANCELLED` state in that fixture | `status=CANCELLED&page=0&size=2` | Empty array, total 0 per protocol |
| `dashboard rejects an invalid page number` | No special data needed | `page=-1` | Validation error with agreed status/schema |

Each interaction needs a consumer test calling the mock server, and the provider must establish the exact matching state during verification. If an interaction description says "no matches" while the fixture still contains matching orders, the test loses its meaning.

### 7.2. Testing how the client builds URLs

In Spring, use `RestClient` or `WebClient` with a URI builder to supply query parameters. Illustrative `RestClient` snippet:

```java
OrderPage findOrders(String status, int page, int size, String sort) {
    return restClient.get()
        .uri(builder -> builder
            .path("/orders")
            .queryParam("status", status)
            .queryParam("page", page)
            .queryParam("size", size)
            .queryParam("sort", sort)
            .build())
        .retrieve()
        .body(OrderPage.class);
}
```

The Pact suite checks whether the client's real HTTP request carries the exact query parameters. For optional filters, the client must distinguish `null` (omit parameter if agreed) from an empty string (send empty parameter); both behave differently. Real client code must reflect the chosen rule.

## 8. Provider Verification: Isolating Fixtures and Verifying Semantics

Pact consumer tests prove the client handles mock responses, **not that the real provider** filters or sorts properly. On the Spring provider side, run verification against the real application and seeded data.

Pact provider test skeleton:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Provider("orders-api")
@PactBroker
class OrdersProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    OrderRepository orders;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("three confirmed orders and one cancelled order exist")
    void ordersForPagingAndSorting() {
        // Operate only on an isolated test database.
        orders.deleteAll();
        orders.saveAll(List.of(
            order("ord-103", "CONFIRMED", "2026-11-12T10:30:00Z"),
            order("ord-102", "CONFIRMED", "2026-11-11T08:00:00Z"),
            order("ord-101", "CONFIRMED", "2026-11-10T07:00:00Z"),
            order("ord-099", "CANCELLED", "2026-11-13T12:00:00Z")
        ));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

`order(...)` is an illustrative fixture factory to define per project entity. Broker URL, credentials, and consumer version selectors must be configured separately in test/CI environments. Spring Boot uses a random port to prevent collisions; the Pact target points to that port.

Notice the fixture deliberately gives the `CANCELLED` order a **newer** `createdAt` than all confirmed orders. If the provider forgets to filter by `status`, `ord-099` lands on page 0 and the test catches it immediately. If the fixture held only confirmed orders, a provider ignoring the filter could pass by sheer luck.

To verify stable tie-breaking, add another fixture with two records sharing `createdAt` yet differing IDs; confirm the agreed secondary sort key. Never use real user data, system wall clocks, or non-deterministic insertion order as the basis for expected responses.

Additional edge cases to control:

- **Totals and page counts:** fixtures must establish exact filtered counts independent of earlier tests.
- **Multi-page traversal:** test different page indices against the same reset dataset.
- **Timestamps:** use fixed UTC timestamps; when filtering ranges, clarify bounds and precision.
- **Nulls and enums:** seed states with null/boundary values if permitted by the API.
- **External dependencies:** if the provider queries an external search service or database, use isolated test resources or suitable test doubles.
- **Execution order:** every interaction must prepare its own state without relying on data created by previous interactions.

## 9. Spring Cloud Contract: Describing Queries, Paged Responses, and Stubs

With Spring Cloud Contract (SCC), the provider team can write contracts in Groovy DSL. The contract below describes the request with filter, page, size, sort, and fixed sample response:

```groovy
Contract.make {
    description "dashboard retrieves first confirmed orders page newest first"

    request {
        method GET()
        urlPath("/orders") {
            queryParameters {
                parameter("status", "CONFIRMED")
                parameter("page", "0")
                parameter("size", "2")
                parameter("sort", "createdAt,desc")
            }
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            items: [
                [id: "ord-103", status: "CONFIRMED"],
                [id: "ord-102", status: "CONFIRMED"]
            ],
            page: 0,
            size: 2,
            totalElements: 3,
            hasNext: true
        )
    }
}
```

This is a Groovy DSL example; real builds require the Spring Cloud Contract Verifier plugin, application startup / test base class setup, and matching library versions. From the contract, SCC generates provider tests and stub artifacts. Consumers use Spring Cloud Contract Stub Runner to test API calls against published stubs.

**Watch out when generating stubs:** contracts sharing method and path yet differing in queries must not produce ambiguous stub mappings. For instance, `GET /orders?status=CONFIRMED` and `GET /orders?status=CANCELLED` must be distinguishable via query parameters or appropriate matchers; filenames and descriptions do not change how the stub server matches requests. If two identical requests expect different responses solely from database state, static stubs require scenario/state mechanisms or distinct test designs.

For dynamic metadata, the DSL supports body matchers—such as using `jsonPath` to check the types of `totalElements` or `hasNext`. Yet when the goal is verifying **which exact page and order** appear under a deterministic fixture, do not loosen matchers until a wrong page passes.

Stub tests alone still do not prove the real provider filters and sorts properly at runtime; that evidence comes from generated provider tests running against the real application. If a consumer relies on an outdated stub version, tests may pass even after the provider changed. Pin stub versions and tie publication to build outcomes.

## 10. Which Semantics Must Contract Tests Protect?

Checking only response schema (`items` is an array, `page` is an integer) can miss critical bugs. Separate **shape checks** from **data-meaning checks**:

| Potential bug | Caught by type/schema check alone? | Expectation to add |
|---|---|---|
| Provider ignores `status=CONFIRMED` | Usually no | Contrast-data fixture; exact item IDs/status |
| Provider uses 1-based `page=1` as first page | Maybe not | Test `page=0`, `page=1`, and matching IDs |
| Provider returns `size=20` despite requesting `size=2` | Maybe not | Meaningful item count and metadata |
| Provider flips `desc` to `asc` | Usually no | Deterministic ID/createdAt order |
| Provider sorts unstably on tied timestamps | Usually no | Fixture with tied values and explicit tie-breaker |
| Provider computes `totalElements` before filtering | No | Exact total over filtered subset |
| Provider reports `hasNext=true` on final page | No | Final-page scenario |
| Provider returns an unusable `nextCursor` | Type check insufficient | Multi-step request/response test using the token |
| Provider renames `items` to `content` | Yes | Contract checks exact field consumer reads |
| Provider changes `totalElements` from number to string | Yes | Numeric type matcher |

Pick assertion depth based on business value. Do not lock every secondary field on every item if the consumer ignores them. Yet when the consumer needs accurate ordering for continuous pagination, never rely solely on an "array of any objects" matcher.

### 10.1. Common mistake when requests share a path with different queries

Two interactions with `GET /orders` and different filters need clear descriptions and provider states. Naming both `get orders` makes diagnosing failures harder. Use names such as:

- `dashboard requests first confirmed orders page newest first`.
- `dashboard requests final confirmed orders page newest first`.
- `dashboard filters cancelled orders with no matches`.
- `dashboard rejects an unsupported sort field`.

These are **behavioral scenarios**, not replacements for request matchers. Distinct descriptions do not make a server return different responses; actual requests and provider states must still express the distinction.

## 11. Which Changes Risk Breaking Consumers?

When the provider modifies query conventions or pagination responses, evaluate impact against active consumers.

| Provider change | Compatibility risk | Migration path |
|---|---|---|
| Default `page=0` becomes `page=1` | Breaking for consumers omitting `page` | Keep old default or release a new interface version |
| Rename `size` to `limit` and drop `size` | Request-breaking | Support both old and new parameters during transition |
| Rename `items` to `content` | Response-breaking | Return both fields temporarily or coordinate consumer upgrade |
| Replace `hasNext` with `nextCursor` | Breaking for consumers navigating via `hasNext` | Add cursor while retaining `hasNext` until migration finishes |
| Change default sort order | Potentially behavior-breaking | Document default clearly, support explicit sort selection |
| Rename sort field `createdAt` to `created_on` | Breaking for clients sending old sort | Accept alias or prepare versioned API |
| Add a new optional filter | Usually compatible | Ensure older requests preserve older behavior |
| Reduce max `size` from 100 to 20 | Potentially breaking | Announce and check consumers currently using large sizes |
| Switch `totalElements` to approximate count | Potentially semantically breaking | Rename metadata field or version explicitly |
| Add `appliedSort` field | Usually compatible | Older consumers must tolerate unknown fields |

A common strategy is **expand and contract**: the provider supports both old and new parameters/fields, consumers upgrade, the provider verifies both old and new pacts, and old paths are removed only after no active consumer depends on them.

With Pact, each consumer publishes pacts for its versions; the provider verifies relevant pacts. Pact Broker answers whether a new provider version can deploy without breaking active consumers. However, filtering and sorting rules must be captured in deterministic interactions; if contracts are overly loose, the Broker merely records evidence too weak to detect regressions.

## 12. Putting Evidence into Pact Broker and CI/CD

A list-endpoint contract testing pipeline can be structured as:

```mermaid
sequenceDiagram
    participant C as Consumer CI
    participant B as Pact Broker
    participant P as Provider CI
    participant D as Deploy
    C->>C: Test query and page decoding against mock server
    C->>B: Publish pact + consumer version
    P->>B: Select relevant pacts
    P->>P: Seed filter, pagination, sorting fixtures
    P->>P: Verify interactions against provider
    P->>B: Publish verification + provider version
    D->>B: can-i-deploy for environment
    B-->>D: Compatibility result
```

Provider pre-deployment gate check:

```bash
pact-broker can-i-deploy \
  --pacticipant orders-api \
  --version "$GIT_SHA" \
  --to-environment production \
  --broker-base-url "$PACT_BROKER_URL" \
  --broker-token "$PACT_BROKER_TOKEN"
```

For this gate to be meaningful:

1. Consumers must actually run Pact tests and publish pacts with exact **participant names, immutable versions, and branches**.
2. Providers must verify the relevant pact set, including pacts of consumer versions deployed/released in protected environments and new pacts needing verification.
3. Provider verification must run on a specific build with reproducible fixtures and publish results under the exact provider version.
4. Pipelines must record deployments after successful releases so the Broker knows which versions run in each environment.
5. When a pact fails, inspect the exact **interaction**, request, response, and provider state; never edit or loosen matchers simply to turn builds green.

With SCC, pipelines generate/run provider tests and publish versioned stub artifacts, while consumers integrate against pinned stub versions. SCC does not automatically replace the versioned consumer-provider matrix Pact Broker provides; deployment workflows must fit your organization's chosen tools and contract source of truth.

## 13. Checklist for Designing Durable List Contracts

- [ ] Every query parameter (`page`, `size`, `sort`, and filters) has documented name, type, and value domain.
- [ ] Agreed on 0-based vs. 1-based page indexing, defaults, and size bounds.
- [ ] Clear rules exist for omitted, empty, repeated, and combined filters.
- [ ] Date/time filters specify time zone, inclusive/exclusive bounds, and precision.
- [ ] Provider distinguishes right vs. wrong filtering via fixtures containing contrast records.
- [ ] Sorting specifies defaults, allowed fields, `asc`/`desc` syntax, and stable tie-breakers.
- [ ] Tests cover at least first page, final page, empty set, and invalid query values.
- [ ] Responses include exact item/metadata fields the consumer actually reads.
- [ ] Rules for `hasNext`, `totalElements`, `totalPages`, or `nextCursor` are explicitly defined.
- [ ] If using cursors, consumers treat tokens as opaque and scenarios cover end-of-list and expired/invalid cursors per API rules.
- [ ] Pact consumer tests verify the actual requests built by the client and how responses are decoded.
- [ ] Provider verification uses isolated states and fixed data, independent of execution order or production environments.
- [ ] Spring Cloud Contract stubs distinguish requests by filter/page/sort when multiple mappings share a path.
- [ ] Contracts go beyond schema checks; critical scenarios verify exact record sets and ordering.
- [ ] Pacts/verification results or stub artifacts are tied to immutable versions; CI/CD checks compatibility before deployment.
- [ ] Query or pagination response changes include migration plans for active consumers.

**Pagination, filtering, and sorting metadata** are part of the HTTP contract, not merely optional query tweaks. Consumers depend on rules governing which data appears, on which page, and in which order. Pact enables writing consumer-driven interactions and verifying them against providers; Spring Cloud Contract generates provider tests and stubs; Pact Broker links evidence to application versions in CI/CD. When queries, metadata, fixtures, and ordering are specified clearly, teams can evolve list APIs while lowering the risk of silent integration bugs.
