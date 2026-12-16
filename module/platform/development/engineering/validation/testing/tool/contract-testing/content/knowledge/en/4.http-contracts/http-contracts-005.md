# Arrays, Element Counts, and Ordering Requirements

In HTTP contract testing, a JSON response may contain an array of orders, a list of products, or processing steps. Having the provider return "the right array type" does not guarantee the consumer works: the consumer may need **at least one element**, **no more than a limit**, **each element having the right structure**, or **elements in a business-meaningful order**.

Conversely, if the consumer only iterates over an arbitrary list of products, locking the entire sample array to exact two products in exact positions makes the contract brittle. The provider could add a valid product and cause provider verification to fail. This lesson belongs to the **HTTP Contracts** chapter, within the scope of automating contract testing with **Pact, Pact Broker, and Spring Cloud Contract** for Java/Spring applications; the goal is choosing array rules that match real consumer needs.

## 1. Running Example: A Response with an Array

Suppose `checkout-web` calls `order-service` over HTTP to retrieve the line items of an order prepared in the test environment:

```http
GET /orders/ORD-42/items HTTP/1.1
Accept: application/json
```

Example response:

```json
{
  "orderId": "ORD-42",
  "items": [
    {
      "lineNo": 1,
      "sku": "SKU-A",
      "quantity": 2
    },
    {
      "lineNo": 2,
      "sku": "SKU-B",
      "quantity": 1
    }
  ]
}
```

From this payload, several different contract **hypotheses** can be drawn:

1. `items` is a **JSON array**, not an object or `null`.
2. Each element must have an integer `lineNo`, a string `sku`, and an integer `quantity`.
3. The array has exactly two elements, or at least one element, or can be empty—depending on API behavior and consumer needs.
4. The element with `lineNo = 1` must precede `lineNo = 2`, or ordering does not matter at all—also depending on agreement.
5. `sku` can be any valid code, while `SKU-A` and `SKU-B` are merely **example values** used for stub generation.

**You cannot infer every rule from a single sample JSON.** To design a contract, turn hypotheses into explicit expectations and determine which ones actually affect the consumer.

## 2. Four Independent Questions When Designing Array Contracts

Separate array specifications into four test axes:

| Axis | Question to answer | Example |
|---|---|---|
| **Type and presence** | Must the field exist and be an array? | `items` must be `[]` or a populated array; not `null` |
| **Element structure** | Which fields and data types does each item need? | `sku` is a string; `quantity` is an integer |
| **Cardinality** | Accept exact N, min N, max N, or any size? | `minItems = 1`; `maxItems = 50` |
| **Ordering** | Is position part of the business commitment? | Sorted ascending by `lineNo`; or order not guaranteed |

The four axes can be combined. A contract stating "a product list with at least one element, each having properly typed `sku` and `quantity`, with no guaranteed stable order" differs starkly from "a list of exactly two steps that must appear in mandatory sequence."

Keep a clear boundary between **compatibility contracts** and **detailed business testing**: a matcher can check that `quantity` is an integer, yet if business logic requires every quantity to exceed 0, add a corresponding constraint; structural checks alone do not guarantee total price calculations are right.

## 3. Understanding Element Count (Cardinality) Properly

In JSON, an array has length `n` where `n >= 0`. Common requirements include:

### 3.1. Exact N elements

Appropriate when the business interface prescribes a fixed size—for instance, a coordinate pair `[latitude, longitude]` must have **exactly two values**, or an API genuinely commits to returning exactly three price tiers corresponding to three defined brackets.

```json
{
  "coordinates": [10.75, 106.67]
}
```

Here, `coordinates` has exactly two elements and **position** also carries meaning: latitude at index 0, longitude at index 1. Using only an "array of numbers" matcher will not adequately protect the contract.

Do not impose `size == 2` on an order list simply because the fixture happens to contain two orders.

### 3.2. At least N elements

Appropriate when the consumer requires a minimum of one value to perform its function. For example, checkout confirmation requires the cart to have at least one item.

The rule `minItems = 1` permits arrays with one, two, or more elements. It does **not** automatically verify fields inside elements, guarantee ordering, or prevent duplicate values.

If a search endpoint can return zero results, do not apply `minItems = 1` just because the sample response contains one result. An `items: []` response can be valid and must be handled properly by the consumer.

### 3.3. At most N elements

The rule `maxItems = 50` often appears on endpoints capping results per page. It can be part of the API commitment when the consumer relies on that limit to bound UI components, memory, or pagination behavior.

Distinguish the **current page limit** from the **total number of records across the full dataset**. A paginated response with `pageSize = 20` may contain 0–20 elements; `totalElements` may exceed 20.

### 3.4. Range or arbitrary size

You may need both `minItems = 1` and `maxItems = 50`, or allow empty arrays of any length within what application resources support. Size rules must reflect committed behavior, not a single run's snapshot size.

| Response for `items` | `size = 2` | `minItems = 1` | `0 <= size <= 3` |
|---|---:|---:|---:|
| `[]` | Fail | Fail | Pass |
| One element | Fail | Pass | Pass |
| Two elements | Pass | Pass | Pass |
| Three elements | Fail | Pass | Pass |
| Four elements | Fail | Pass | Fail |
| `null` | Fail | Fail | Fail |

The table considers **element count and array type only**. An element with a mistyped field can still fail the contract if structural matchers are also present.

## 4. Where Does JSON Ordering Matter?

JSON objects and JSON arrays have different properties:

- For **objects**, key appearance order in JSON text normally carries no data meaning. `{"a": 1, "b": 2}` and `{"b": 2, "a": 1}` represent the same attribute pairs, even if raw string comparison would treat them differently.
- For **arrays**, element position is part of the JSON data. `["A", "B"]` and `["B", "A"]` are two distinct arrays. However, **whether the consumer needs that exact order** is a separate contract question.

### 4.1. When ordering is a business commitment

Ordering usually matters for:

- Workflow steps: `[CREATED, APPROVED, PAID]` is not equivalent to `[PAID, CREATED, APPROVED]`.
- Coordinates: `[latitude, longitude]` must not swap to `[longitude, latitude]`.
- Ranked lists: the first element is the highest-scoring match.
- Invoice lines by `lineNo`, when the API commits to ascending order.
- Pagination relying on stable ordering; lists sorted by `createdAt DESC, id ASC`.

If the consumer's UI or algorithm depends on position, include test evidence for that commitment.

### 4.2. When ordering does not matter

Ordering may not be a commitment for sets of `tags`, lists of `roles`, or result lists that the consumer actively sorts before displaying.

For example:

```json
{ "roles": ["READER", "EDITOR"] }
```

and:

```json
{ "roles": ["EDITOR", "READER"] }
```

can be equivalent as a **permission set** if the consumer only checks membership. In that case, a rigid positional expectation causes provider verification to fail unnecessarily.

Yet "order does not matter" does not mean "content checks do not matter." The consumer may still require properly typed elements, a mandatory set of values, a maximum count, or uniqueness. Those conditions must be expressed separately with appropriate matchers and/or supplemental tests.

## 5. Concrete Examples Differ from Array Acceptance Rules

Suppose a stub uses the example:

```json
{
  "items": [
    { "sku": "SKU-A", "quantity": 2 },
    { "sku": "SKU-B", "quantity": 1 }
  ]
}
```

There are three design approaches with vastly different acceptance scopes:

| Definition approach | What the contract may require | Risk when misused |
|---|---|---|
| Match entire array by exact values | Two elements, exact order, exact example values | Breaks when provider adds a valid product |
| List matcher of uniformly structured items | Every item matches structural template; length per matcher | Does not verify ordering or specific membership |
| Array matcher combining size and positional rules | Count, structure, and position per requirements | Overly rigid if consumer does not depend on order |

**A two-element example does not mean "always two elements."** Likewise, `SKU-A` appearing before `SKU-B` does not clarify whether order is contracted or merely sample data.

Good design starts with the question: *If the provider changes order or adds/removes elements while keeping valid structure, does the consumer code still work accurately?* If yes, avoid over-constraining the contract. If no, specify tight enough constraints to detect changes.

## 6. Declaring Arrays with Pact JVM in Java

Pact lets the consumer describe HTTP interactions and generate a **Pact file** for provider verification. For JSON bodies, Pact JVM offers DSL helpers to generate examples and matchers for array items, including repeating forms (`eachLike`) and variants requiring minimum counts (`minArrayLike`, depending on the API/version used).

The code below illustrates a Pact DSL for a list with **at least one item**, where each item has typed fields. This is the interaction definition; a real consumer test also needs JUnit, a mock server, and client code invocation.

```java
@Pact(consumer = "checkout-web", provider = "order-service")
RequestResponsePact getOrderItems(PactDslWithProvider builder) {
    PactDslJsonBody response = new PactDslJsonBody()
        .stringValue("orderId", "ORD-42")
        .minArrayLike("items", 1)
            .integerType("lineNo", 1)
            .stringType("sku", "SKU-A")
            .integerType("quantity", 2)
        .closeObject()
        .closeArray();

    return builder
        .given("order ORD-42 contains at least one item")
        .uponReceiving("request order items")
        .path("/orders/ORD-42/items")
        .method("GET")
        .willRespondWith()
        .status(200)
        .body(response)
        .toPact();
}
```

Key takeaways:

1. `"ORD-42"` is the concrete `orderId` value for this fixture interaction.
2. `minArrayLike("items", 1)` requires the list to contain **at least one element** per DSL rules.
3. `integerType` and `stringType` describe **data types** of item fields. Values `1`, `SKU-A`, `2` help the mock provider produce realistic responses.
4. Type matchers on `lineNo`, `sku`, and `quantity` do **not guarantee** ascending `lineNo`, unique `sku`, or `quantity > 0`.

When empty lists are acceptable, do not keep `minArrayLike(..., 1)` simply because sample tests conveniently use one element. Use an array matcher permitting 0 elements or a separate interaction depending on Pact version, and test the `[]` branch in the consumer.

### Does Pact verify array ordering?

There is no single "always yes" answer across all matchers. When matching a **concrete array by value** without relaxing rules, position and element count are typically part of expectations. However, matchers like `eachLike` or `minArrayLike` are designed to validate repeating items sharing a structure, so they **do not automatically prove a business sorting rule**.

For instance, both responses below satisfy "at least one item, each with integer `lineNo` and string `sku`":

```json
{
  "items": [
    { "lineNo": 1, "sku": "SKU-A", "quantity": 2 },
    { "lineNo": 2, "sku": "SKU-B", "quantity": 1 }
  ]
}
```

```json
{
  "items": [
    { "lineNo": 2, "sku": "SKU-B", "quantity": 1 },
    { "lineNo": 1, "sku": "SKU-A", "quantity": 2 }
  ]
}
```

If the consumer requires ascending `lineNo`, a purely structural matcher is insufficient. You can specify exact positions over a fixed fixture in the contract or add provider-side tests covering sorting rules across cases. Avoid claiming Pact verified ascending `lineNo` just because the sample body happens to be sorted.

### Using `eachLike` and `minArrayLike`

Regarding testing intent:

- `eachLike`: expresses that array elements follow a repeating structural template with a default minimum count per helper/version.
- `minArrayLike`: explicitly states a minimum bound; very useful when the consumer cannot handle `[]`.
- Helpers for upper bounds or exact element counts can be used where supported by the library and version; choose the right API rather than guessing from helper names.

Inspect generated matchers inside the Pact file, because **example values**, **sample element counts**, and **cardinality rules** can differ. Consumer tests typically run against example responses from the mock server; provider verification compares real responses against matching rules.

## 7. Spring Cloud Contract: Response Templates and Length Checks

Spring Cloud Contract (SCC) lets you define contracts in Groovy DSL or YAML, then **generate provider tests** and **stubs** for consumer testing. For an array response, you can start from a simple template:

```groovy
Contract.make {
    request {
        method GET()
        urlPath('/orders/ORD-42/items')
    }
    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: 'ORD-42',
            items: [
                [lineNo: 1, sku: 'SKU-A', quantity: 2],
                [lineNo: 2, sku: 'SKU-B', quantity: 1]
            ]
        )
    }
}
```

The snippet defines a **concrete** response; without adding appropriate matchers, values and positions may be checked too rigidly. When `items` is a variable-length list, declaring rules by **element type** and **cardinality** is usually better.

In SCC Groovy DSL, one form of cardinality matcher can be expressed as follows (combine with element matchers and verify syntax for your project's SCC version):

```groovy
bodyMatchers {
    jsonPath('$.items', byType {
        minOccurrence(1)
    })
}
```

Here, `minOccurrence(1)` expresses a minimum occurrence count at the JSONPath within an appropriate matcher context. It **does not automatically verify order** or every field/type of all elements. Body templates and matchers must be designed consistently for response checking: generated provider tests must accept valid responses the consumer can handle, while stubs still need concrete example payloads.

If the API may return `[]`, such as a search page with no matches, design contracts/tests for that case; do not impose a minimum of 1 merely because the sample response has data.

## 8. Testing Ordering by Contract Without Making Tests Brittle

Suppose the API states:

> `GET /orders/ORD-42/items?sort=lineNo,asc` returns line items in ascending `lineNo` order.

If the UI renders and numbers lines in the order returned by the provider, that dependency needs protection. However, testing strategies can depend on data:

### Approach A: fix positions over a small fixture

When provider state seeds exactly three lines with `lineNo` = 3, 1, 2, expected response is:

```json
{
  "items": [
    { "lineNo": 1 },
    { "lineNo": 2 },
    { "lineNo": 3 }
  ]
}
```

In this interaction, positions at indices 0, 1, 2 and element count can be checked strictly, provided the fixture guarantees deterministic data. This conveniently demonstrates a concrete scenario, though it does not replace testing the sorting algorithm across diverse datasets.

### Approach B: test sorting semantics on the provider

The provider can add component tests running against the real Spring application:

```java
@Test
void sortsOrderItemsByLineNumberAscending() {
    // Test fixture creates line items with lineNo: 3, 1, 2.
    List<OrderItemDto> items = orderApiClient.getItems(
        "ORD-42", "lineNo,asc"
    );

    assertThat(items)
        .extracting(OrderItemDto::lineNo)
        .containsExactly(1, 2, 3);
}
```

`orderApiClient` and `OrderItemDto` above are illustrative application classes. The provider is responsible for preparing fixtures and verifying sorting. If the contract uses flexible array matchers, **this component test protects the ordering semantics that shape-only matchers miss**.

Do not claim provider verification covers sorting completely if the contract only uses `eachLike`; CI should run both interface tests and sorting tests when ordering is an important commitment.

### Approach C: consumer sorts proactively

If the contract **does not commit to ordering**, the consumer can sort by `lineNo` before display. Then contract tests only verify required structure, while consumer unit/component tests verify the sort algorithm. This reduces coupling to the provider, though the consumer takes responsibility for handling unsorted data.

**Do not automatically sort the response inside assertions** when the very goal is verifying provider-committed ordering: doing so hides real sorting bugs.

## 9. Distinguishing Ordering from Uniqueness and Set Semantics

Two arrays can contain the same codes in different orders:

```json
["SKU-A", "SKU-B"]
```

```json
["SKU-B", "SKU-A"]
```

If the consumer only cares that both SKUs appear, ordering does not matter. Yet this raises two other questions:

- **Are duplicates allowed?** `["SKU-A", "SKU-A"]` has two elements yet only one distinct code.
- **Which specific elements must be present?** An array of two strings does not guarantee containing both `SKU-A` and `SKU-B`.

We can distinguish:

| Check type | Expectation | Array `["A", "A"]` |
|---|---|---|
| Cardinality | Exactly 2 elements | Pass |
| Type | Every element is a string | Pass |
| Uniqueness | No duplicate elements | Fail |
| Membership | Contains both `A` and `B` | Fail |
| Exact order | Exactly `["A", "B"]` | Fail |

A repeating typed-element matcher does not automatically check uniqueness or required set membership. If the consumer needs those conditions, express them via supported matchers or appropriate tests. Do not conflate "order-insensitive array" with "any array of the same length is equivalent."

For order-insensitive collections, consumer unit tests may convert to a `Set` to check membership **only when** business logic allows ignoring multiplicity. Converting a list to a `Set` discards duplicate counts, so do not apply it when occurrence count matters.

## 10. Empty Arrays, Missing Fields, and `null`

Examine four responses:

```json
{ "items": [] }
```

```json
{ "items": null }
```

```json
{}
```

```json
{ "items": {} }
```

They are not equivalent:

- `[]`: field is present and is an empty array. A Java DTO may map it to `List.of()` or an empty list depending on type and configuration.
- `null`: field is present without an array value; code accessing the list without null checks may throw.
- Missing `items`: depending on deserializer, the field may retain a default, become `null`, or be rejected.
- `{}`: a JSON object, wrong type if the interface requires an array.

If the API allows empty lists, the contract should document `[]` as valid. The consumer must test its "no data" display branch or equivalent handling.

If the API commits to **always returning at least one element**, provider verification should reject `[]`. Do not rely on the sample body happening to contain one item to prove that rule.

Note that a generic collection type matcher may accept an empty array depending on configuration. To enforce "elements required," use explicit matchers/cardinality rules.

## 11. Pagination: Page Element Count Is Not Total Results

A realistic endpoint often serves:

```http
GET /orders?status=PAID&page=1&size=2&sort=createdAt,desc
```

Response:

```json
{
  "items": [
    { "id": "ORD-20", "createdAt": "2026-12-12T10:00:00Z" },
    { "id": "ORD-19", "createdAt": "2026-12-11T10:00:00Z" }
  ],
  "page": 1,
  "size": 2,
  "totalElements": 9
}
```

In this example:

- `items.length = 2` is the record count on the **current page**.
- `size = 2` is the requested page size or limit returned by the API; this depends on the specific contract.
- `totalElements = 9` is the total matching records for the filter, **not** the length of `items`.
- A final page or out-of-range page may have fewer than two items or be empty, if the API permits.
- `createdAt DESC` is an ordering commitment if specified; a secondary tie-breaker rule must be defined when two records share the same `createdAt`.

### Rules to distinguish

| Requirement | Example interpretation |
|---|---|
| Page bound | `0 <= items.length <= size` |
| Total records | `totalElements` is non-negative; can exceed `items.length` |
| Order stability | Use `createdAt DESC` and optionally `id ASC` as a tie-breaker |
| Empty page | Do not automatically treat `items: []` as an error |
| No duplicates across pages | Requires proper pagination mechanics and integration tests, not inferred from an array type matcher |

One source of flakiness is data being inserted, deleted, or updated while fetching multiple pages. **Offset pagination** over changing data can shift records across pages; having a stable tie-breaker resolves ambiguity among tied items, yet does not stop data from shifting between two requests. Stronger consistency requirements may call for cursor pagination, snapshots, or an appropriate consistency policy.

For contract tests, use deterministic fixture data. Verify multi-page global invariants with separate integration/component tests when a single interaction cannot prove them.

## 12. Ordering, Internal Fields, and Temporal Data

Not every sorting requirement is simple:

### 12.1. Sorting by creation date

If the provider commits to `createdAt DESC`, two timestamps may be identical. Without a tie-breaker, the order of tied elements can vary between runs. When the consumer truly needs deterministic order, both sides should agree on a secondary criterion, e.g., `createdAt DESC, id ASC`.

### 12.2. Sorting by a numeric value

If `lineNo` is an integer, tests must ensure client and provider share the same type understanding. Sorting strings `"10"` and `"2"` lexicographically differs from sorting numbers `2`, `10`.

### 12.3. Parent–child or workflow ordering

For an array `steps` containing dependent stages, checking an ascending index may be insufficient if logic requires "APPROVED can only be followed by PAID." In that case ordering carries stronger business meaning than structural matchers; select tests capable of catching swapped or skipped steps.

### 12.4. Database-returned ordering

A SQL query without `ORDER BY` does not guarantee stable result ordering. If the API does not publish an ordering guarantee, the consumer must not rely on an order observed in test environments. If the API does publish an order, the provider must enforce it explicitly in the query or sorting logic.

## 13. Data Isolation and Provider State for Array Testing

Arrays are especially prone to flaky tests when length depends on shared data. For instance, one test expects exactly two line items while another test inserts a third item onto the same order `ORD-42`.

With Pact, the consumer can declare state:

```text
given: "order ORD-42 has three items in unsorted insertion order"
request: GET /orders/ORD-42/items?sort=lineNo,asc
expected: items sorted by lineNo
```

The provider is responsible for implementing the state handler preparing the fixture. With Spring Boot, use test repositories or fixtures while ensuring:

1. Delete and recreate relevant data before each interaction, or use an isolated data store.
2. Seed items with deliberate `lineNo` such as `3, 1, 2` so sorting bugs surface.
3. Do not rely on database insertion order as "correct order"; verify the HTTP output.
4. Ensure cleanup/rollback fits request flows processed on separate threads or processes.
5. When tests run in parallel, use distinct IDs or schemas so fixtures do not contend.

If the consumer cares only about structure and not exact counts, you do not have to lock fixtures to always have three elements. Yet when testing a sorting commitment with a deterministic scenario, fixtures with distinct unsorted inputs catch order-reversal bugs.

## 14. Consumer, Provider, and CI/CD Responsibilities

In the Pact consumer-driven model:

1. **Consumer** defines interaction contracts, including array expectations, item matchers, cardinality, and ordering if genuinely depended upon. Consumer tests run against the mock provider, verifying client handling of sample responses.
2. **Consumer** publishes Pacts with an **explicit consumer version** to Pact Broker.
3. **Provider** starts the real application in a test environment, prepares provider state, and runs provider verification against relevant contracts.
4. **Provider** publishes verification results tagged with an **explicit provider version**.
5. **CI/CD** evaluates deployability of version combinations, e.g., via `can-i-deploy` when Pact Broker holds appropriate version, deployment, and verification data.

In Spring Cloud Contract, contracts can be managed close to the provider; SCC generates provider tests and consumer stubs. Regardless of where contracts live, **a stub returning a sample list successfully does not mean the real provider returns the right length or order**. You must run corresponding provider tests and supplemental tests for business rules matchers do not cover.

Changing `minItems = 0` to `minItems = 1`, or changing an unordered list to a fixed order, **changes the set of accepted responses** even if the example JSON looks identical. Therefore, array matcher changes require review, versioning, and verification just like path or key field changes.

### Breaking change scenario

Suppose the consumer receives `steps` in order `[CREATED, APPROVED, PAID]` to render payment progress. The provider changes it to `[PAID, APPROVED, CREATED]` while all elements remain properly typed.

- If the contract only uses an "array of strings" matcher, provider verification may **pass** even though the consumer renders incorrectly.
- If the contract expresses appropriate positional or ordering rules, provider verification can catch the change.
- If complex ordering requirements cannot be expressed by current matchers, the provider needs supplemental business/component sorting tests, and both teams must agree on how that evidence enters the pipeline.

Do not interpret "green contract test" as absolute proof of a rule never encoded into test expectations.

## 15. Common Pitfalls and Fixes

| Mistake | Consequence | Better approach |
|---|---|---|
| Comparing full example JSON array when data varies | Adding valid items breaks tests | Use structural and cardinality matchers |
| Using `minItems = 1` on a search API that can be empty | Marks a valid response as wrong | Allow `[]` and test the no-results branch |
| Using element-type matchers and assuming sorting is tested | Misses out-of-order results | Add positional commitments or separate sorting tests |
| Failing to distinguish `[]`, `null`, and missing field | Consumer may hit NullPointerException | Specify type and nullability/absence explicitly |
| Using set `contains` when duplicates matter | Misses repeated elements or loses counts | Check multiplicity/uniqueness separately |
| Equating page `size` with `totalElements` | Fails on multi-page datasets | Distinguish page size, page content, and total records |
| Using fixtures already inserted in sorted order | Broken sorting still passes | Seed deliberately unsorted input data |
| Running tests only against mocks/stubs | Unaware that real provider changed | Run versioned provider verification |
| Comparing only JSON metadata while ignoring sort URL/query | Fails to verify requested sort mode | Specify `sort` request and committed output |
| Treating DB order without `ORDER BY` as contracted | Results shift across runs | Agree upon and implement explicit sorting |

## 16. Contract Design Exercise

An API provides:

```http
GET /products?category=book&page=0&size=3&sort=price,asc
```

Sample response:

```json
{
  "items": [
    { "id": "BK-1", "price": 80000 },
    { "id": "BK-3", "price": 95000 }
  ],
  "page": 0,
  "size": 3,
  "totalElements": 2
}
```

Agreed requirements: results may be empty; each product has string `id` and non-negative integer `price`; each page holds at most three products; the list must be sorted by `price` ascending, with ties broken by `id` ascending. The consumer does not require always returning exactly two products.

**Determine on your own:**

1. Should `minItems = 1` be used because the example has two products?
2. Should `items.length = totalElements` be required?
3. Are array type and `price` type checks enough to protect `sort=price,asc`?
4. What provider state helps a sort test catch bugs?
5. If the provider adds a new book while preserving page bounds and ordering, is it necessarily a breaking change?

**Suggested answers:**

1. **No.** The API permits empty pages, so `items: []` must be valid.
2. **No.** `totalElements` is the total filtered record count; page item count is bounded by `size`.
3. **No.** Type matchers do not prove ascending prices. Positional expectations or provider component tests verifying ordering and tie-breaking are needed.
4. Seed at least three books with deliberately unsorted prices during insertion, including two books with equal prices and distinct IDs, to verify both `price ASC` and `id ASC`.
5. **Not necessarily.** The change can be compatible if the consumer accepts variable result counts and the API upholds all committed constraints.

## 17. Checklist Before Finalizing Array Contracts

- [ ] Clearly state that the field must be an array, and whether `null` or absence is permitted.
- [ ] Separate **item structure** from **element count**; do not infer both from a single example.
- [ ] Use exact size only when business logic requires it; for variable lists, consider appropriate min/max bounds.
- [ ] Include tests for `[]` if empty is allowed; test `null`/missing when distinctions matter.
- [ ] When ordering matters, document sort key, direction, and tie-breaker; ensure tests actually prove the rule.
- [ ] When ordering does not matter, avoid depending on incidental positions in sample responses.
- [ ] Do not confuse cardinality with uniqueness, membership, or business correctness.
- [ ] For paginated APIs, separate page limit, page element count, total count, and order stability commitments.
- [ ] Keep provider states independent, deterministic, parallel-safe, and properly cleaned up.
- [ ] Include both consumer mock/stub tests and provider verification in CI/CD, tied to exact contract and application versions.

**Takeaway:** A good array contract clarifies **which items are valid, how many items are accepted, and whether order is a commitment**. A JSON response provides only an example; matching rules and supplemental tests express the true compatibility boundary the consumer relies on. In Pact and Spring Cloud Contract, choosing the right rules reduces brittle tests while catching changes that can break Java/Spring integrations.
