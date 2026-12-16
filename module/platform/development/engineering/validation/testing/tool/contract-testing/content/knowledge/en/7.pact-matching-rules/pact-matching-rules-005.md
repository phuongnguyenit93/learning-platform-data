# Matching Arrays Element-by-Element and Size Bounds

## Lesson Objectives

In contract testing with **Pact**, responses frequently contain lists of products, order lines, permissions, addresses, or search results. If an entire array is compared by fixed value, the contract becomes brittle when data changes legitimately. If tests only check that the response has an array, the contract is too loose and can miss malformed elements or disallowed counts.

After this lesson, you can:

- Distinguish value/position-based array matching from template-based per-element matching.
- Use Pact JVM array matchers such as each-like, min, max, and min-max to express accepted element counts.
- Understand the roles of sample examples, matching rules, and provider states in consumer tests and provider verification.
- Handle empty arrays, nested arrays, ordering, invalid elements, and size boundaries.
- Choose constraints just strict enough to protect actual consumer needs without locking down fluctuating data.

## 1. Why do arrays need separate matching rules?

Suppose the Catalog service provides a product list to Checkout:

~~~http
GET /api/v1/catalog/items HTTP/1.1
Accept: application/json
~~~

The response might look like this:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    {
      "sku": "sku-42",
      "name": "Coffee",
      "priceMinor": 199000,
      "available": true
    },
    {
      "sku": "sku-57",
      "name": "Tea",
      "priceMinor": 89000,
      "available": true
    }
  ]
}
~~~

Checkout needs to know that each element has a SKU, name, price, and availability flag. The actual product count depends on data and filters; today there are two products, tomorrow there may be seven. The contract should protect the **structure and limits the client depends on**, rather than assuming the list always has exactly two sample SKUs.

There are three distinct aspects:

1. **Type and structure:** items must be an array; each element must be an object containing the required fields with appropriate types.
2. **Count (cardinality):** the array may need at least one element, must not exceed a limit, or must fall within a range.
3. **List semantics:** whether order matters, whether duplicate elements are allowed, whether it can be empty, and whether elements share one structure or belong to multiple variants.

A single matcher only addresses the conditions it was designed to check. Data-type matchers do not automatically prove the list is sorted properly, has no duplicate SKUs, or that each product's price satisfies business rules.

## 2. Two ways of viewing arrays in Pact

### 2.1. Fixed matching

When no appropriate matcher is declared, Pact compares the response against the contract's example content. For arrays, element content and position in the example become part of the expectation. This fits when **a concrete list is what the consumer requires**, for instance an API returning two fixed configuration items or an options set with a prescribed order.

Expected response example:

~~~json
{
  "priorityLabels": ["URGENT", "NORMAL"]
}
~~~

If order is a commitment, the provider returning NORMAL before URGENT may be an observable change. Fixed matching helps detect this change. However, if the array contains database records whose list grows and shrinks naturally, locking each element makes tests fail even though the API still serves the consumer.

### 2.2. Per-element template matching

When every element shares the same structure while values vary, use an **each-like** matcher. Meaning: the input example describes the shape of one element; inner matchers are applied to every actual element of the array.

Sample example:

~~~json
{
  "items": [
    {
      "sku": "sku-42",
      "name": "Coffee",
      "priceMinor": 199000,
      "available": true
    }
  ]
}
~~~

The contract can accept one or more elements, provided every element satisfies the declared structure. Actual SKU may be sku-57, name may be Tea, and price may vary; type matchers still check the required fields.

This **does not mean** Pact ignores the whole array. Pact still checks:

- Whether the value at the matcher's path has the declared type or condition.
- Whether fields described in the example appear and match their corresponding matchers.
- Whether the array satisfies any stated size bounds.
- Fields without separate matchers are still handled under Pact's default rules.

For homogeneous arrays, each-like is usually the right choice. For arrays containing elements of different structures (for instance, a result can be a Product or a Bundle), a single template may be too strict or unable to express variants. When using Pact Specification V4, consider the **array-contains** matcher for variants; otherwise, create separate interactions matching the consumer behaviors to test.

## 3. Bounding element counts: min, max, and min-max

An array may have the right structure yet the wrong count. For example, Checkout displays at most 20 products per page; a response with 200 products can cause heavy load, pagination bugs, or client misbehavior.

Pact JVM provides ways to declare array-like structures with size bounds. Exact API names may vary slightly by Pact JVM version, though common forms include:

| Matcher Form | Meaning | Example Requirement |
| --- | --- | --- |
| each-like / eachLike | Applies element template to each element; by default requires at least one example/element | Every item has sku and price |
| min-array-like / minArrayLike | Sets minimum element count | Result list must have at least 1 item |
| max-array-like / maxArrayLike | Sets maximum element count | A page has at most 20 items |
| min-max-array-like / minMaxArrayLike | Sets both lower and upper bounds | A page has between 1 and 20 items |

### 3.1. Lower bound only

If the consumer needs at least one element, with no upper bound in the contract:

~~~java
new PactDslJsonBody()
    .minArrayLike("items", 1)
        .stringType("sku", "sku-42")
        .stringType("name", "Coffee")
        .numberType("priceMinor", 199000)
    .closeObject()
    .closeArray();
~~~

The sample result contains one item; the min rule states the actual response cannot have fewer than one item. Arrays with more items are still accepted if all elements match the template.

### 3.2. Upper bound only

If the list can be empty yet must not exceed 20 elements, a max-array-like matcher can be used:

~~~java
new PactDslJsonBody()
    .maxArrayLike("items", 20)
        .stringType("sku", "sku-42")
        .numberType("priceMinor", 199000)
    .closeObject()
    .closeArray();
~~~

Check how your Pact JVM version represents an empty array with this matcher. If the specific API or version does not allow a sample example suited to the empty case, describe a separate empty interaction with a fixed empty array, and a non-empty interaction with each-like. Do not infer that a default each-like example automatically accepts an empty array.

### 3.3. Both lower and upper bounds

For paginated APIs, the contract may require 1 to 20 products in a non-empty response:

~~~java
new PactDslJsonBody()
    .minMaxArrayLike("items", 1, 20)
        .stringType("sku", "sku-42")
        .stringType("name", "Coffee")
        .numberType("priceMinor", 199000)
        .booleanType("available", true)
    .closeObject()
    .closeArray();
~~~

Here:

- Response with 1 item: satisfies count bounds.
- Response with 20 items: satisfies count bounds.
- Response with 0 items: violates lower bound.
- Response with 21 items: violates upper bound.
- Even if the count is within range, a single item with invalid structure or field type still makes verification fail.

If **exactly N elements** are needed, min-max with both bounds equal to N can be used if supported by the DSL version, or a fixed array with default matching. Choose the representation so readers clearly see fixed size is an API commitment, not merely the count in example data.

## 4. Complete Pact JVM example for a paginated API

Suppose Catalog has an endpoint fetching the first page, each page containing at most 20 products. Checkout needs a non-empty page and needs fields sku, name, priceMinor, and available.

Example consumer Pact test using Pact JVM JUnit 5 and Java DSL. Imports and dependencies are omitted; check builder APIs against your project's Pact JVM version:

~~~java
@ExtendWith(PactConsumerTestExt.class)
class CatalogContractTest {

    @Pact(consumer = "checkout", provider = "catalog")
    RequestResponsePact catalogPage(PactDslWithProvider builder) {
        PactDslJsonBody response = new PactDslJsonBody()
            .minMaxArrayLike("items", 1, 20)
                .stringType("sku", "sku-42")
                .stringType("name", "Coffee")
                .numberType("priceMinor", 199000)
                .booleanType("available", true)
            .closeObject()
            .closeArray()
            .integerType("page", 0)
            .integerType("pageSize", 20);

        return builder
            .given("catalog has products for the first page")
            .uponReceiving("checkout requests the first catalog page")
            .path("/api/v1/catalog/items?page=0")
            .method("GET")
            .willRespondWith()
            .status(200)
            .headers(Map.of("Content-Type", "application/json"))
            .body(response)
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "catalogPage")
    void checkoutCanReadCatalogPage(MockServer mockServer) {
        // In a real project, configure CatalogClient to use mockServer's
        // base URL to test the production client itself.
        CatalogClient client = new CatalogClient(mockServer.getUrl());

        CatalogPage page = client.getPage(0);

        assertNotNull(page);
        assertFalse(page.items().isEmpty());
        assertTrue(page.items().size() <= 20);
        assertNotNull(page.items().get(0).sku());
    }
}
~~~

This example focuses on matcher intent, not a complete CatalogClient class. Builder methods like minMaxArrayLike, closeObject, closeArray, and booleanType must exist in the selected Pact JVM version. If your project version uses different names or overloads, adjust syntax to the corresponding API while keeping min=1, max=20, and per-item matchers.

Crucially, the consumer test must run **Checkout's real client** against the Pact mock server. If a test merely constructs JSON manually and parses it with ObjectMapper, it does not prove the Pact mock server and client integrate properly.

## 5. Nested arrays example

Order responses often have an array of orders and within each order an array of order lines:

~~~json
{
  "orders": [
    {
      "orderId": "ord-100",
      "lines": [
        {
          "sku": "sku-42",
          "quantity": 2
        }
      ]
    }
  ]
}
~~~

If Checkout only processes orders having at least one line and no more than 50 lines, bounds can be expressed at both levels:

~~~java
new PactDslJsonBody()
    .minMaxArrayLike("orders", 1, 10)
        .stringType("orderId", "ord-100")
        .minMaxArrayLike("lines", 1, 50)
            .stringType("sku", "sku-42")
            .numberType("quantity", 2)
        .closeObject()
        .closeArray()
    .closeObject()
    .closeArray();
~~~

Each matcher bounds one array at a different path:

- orders: 1 to 10 orders.
- lines within each order: 1 to 50 lines.
- Each line must have sku as a string and quantity as a number per chosen matchers.

Do not confuse these two bounds with a total line count limit across the entire response. With 10 orders each having up to 50 lines, total lines can reach 500. To bound the total element count, the API needs to express or test that rule at an appropriate level; two nested matchers do not automatically impose an overall sum.

With JSON paths in matching rules, nested arrays are typically described with wildcards at each level, for example:

~~~text
$.orders[*].lines[*].sku
$.orders[*].lines[*].quantity
~~~

Exact paths in the Pact file are generated by the DSL; do not manually edit generated Pact JSON files. When investigating failures, check which array level has the matcher attached and whether child field matchers are bound to the right wildcard path.

## 6. Which elements are checked and what does ordering mean?

### 6.1. Common template for every element

With each-like, one sample element describes the structure required in every actual element. Sample example:

~~~json
{
  "items": [
    {
      "sku": "sku-42",
      "priceMinor": 199000
    }
  ]
}
~~~

The following response can be valid if matchers allow dynamic values and counts:

~~~json
{
  "items": [
    {"sku": "sku-57", "priceMinor": 89000},
    {"sku": "sku-81", "priceMinor": 250000}
  ]
}
~~~

Yet if the second element is missing sku or priceMinor has a string type instead of a number, the per-element matcher will detect the discrepancy.

### 6.2. Each-like is not a sorting matcher

Since every element is compared against the same template, this matcher cannot express conditions like:

- The first element always has the highest price.
- createdAt must descend from first element to last.
- No two items share the same SKU.
- The sum of quantity across all elements equals a value.

These are **inter-element relational constraints** or business rules. Test them with dedicated business/provider tests or consumer tests checking required behavior. If a specific order is part of the interface, use a fixed array example and appropriate matching for that order; do not expect each-like to verify sorting automatically.

### 6.3. Arrays containing multiple element types

For example, an API returns a search result list containing Product and Category, each with a different structure. One each-like template for Product cannot accurately represent Category.

Options:

1. If possible, design the response with a shared element schema having an explicit discriminator/type and stable fields.
2. With Pact Specification V4, consider array-contains to declare required element variants and per-variant rules. Verify support in your language DSL and Pact JVM version before applying.
3. If the consumer cares only about one specific branch, create a separate interaction for that branch so the contract does not have to describe every API variant.

Do not use each-like to make a polymorphic schema overly loose by dropping all distinguishing fields. The consumer needs to know which element types can appear and how to handle new types.

## 7. Empty arrays, null, and missing fields

The three responses below mean different things:

~~~json
{"items": []}
~~~

~~~json
{"items": null}
~~~

~~~json
{}
~~~

- Empty array: the items field exists and is an array, with zero results.
- null: the field exists, yet the value is not an array.
- Missing field: the provider did not send items.

If the consumer handles these three cases differently, the contract must preserve that distinction. An array matcher does not mean accepting null or missing fields.

For a search API, zero results is valid behavior. A separate interaction can be created:

~~~java
@Pact(consumer = "checkout", provider = "catalog")
RequestResponsePact emptyCatalog(PactDslWithProvider builder) {
    return builder
        .given("no products match the search")
        .uponReceiving("checkout searches for an unknown term")
        .path("/api/v1/catalog/items?q=not-found")
        .method("GET")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .array("items")
                .closeArray())
        .toPact();
}
~~~

This illustrates DSL for a fixed empty array; syntax for constructing empty arrays may vary by Pact JVM version. Non-empty interactions still use each-like and separate min/max bounds. This makes the contract clear: when results are found, what structure each item has; when none are found, the response is an empty array.

Do not declare min=1 for an endpoint that can return empty and then be surprised when provider verification fails. Conversely, do not set min=0 just to make tests green if the consumer needs at least one item to proceed.

## 8. Verifying size bounds on the provider side

The consumer Pact test creates the contract and mock response from examples. **Provider verification** takes that contract and runs interactions against the real provider implementation with matching provider states. When the provider returns an array, Pact applies matchers to check type, element structure, and count bounds.

Provider state example for the Catalog page:

~~~java
@State("catalog has products for the first page")
void firstPageHasProducts() {
    productRepository.deleteAll();
    productRepository.saveAll(List.of(
        product("sku-42", "Coffee", 199000),
        product("sku-57", "Tea", 89000)
    ));
}
~~~

Fixtures must create isolated, repeatable data. If tests share a database with other tests or fail to clear old data, product counts can vary by execution order and cause flaky failures.

### Checking boundaries

For bounds 1 to 20:

| Actual Element Count | Matcher Result | Meaning |
| ---: | --- | --- |
| 0 | FAIL | Below min=1 |
| 1 | PASS | At lower bound |
| 2 | PASS | Inside range |
| 20 | PASS | At upper bound |
| 21 | FAIL | Exceeds max=20 |

A typical provider state might produce a sample response with two items, which does not necessarily test the upper bound. To verify the maximum limit, an interaction/state creating elements near or past the boundary in an appropriate test scenario is needed. If the provider always caps at 20, a 21-item response would be rejected by the matcher; if pagination logic returns more than 20, provider verification must catch it.

Not every min/max pair needs five separate interactions. Pick scenarios giving useful evidence:

- One success interaction with a normal count.
- One interaction near the lower bound if the lower bound has business significance.
- One interaction near the upper bound if the API promises a hard limit.
- A negative test or separate provider test proving the implementation does not return above the limit.
- A separate empty-array interaction if the endpoint permits zero results.

Pact is an interaction contract testing tool, not a performance benchmark tool. Max=20 expresses an interface response limit; it does not prove the endpoint runs fast when the database has millions of records.

## 9. How to choose meaningful bounds for the consumer

Do not set bounds merely because a sample response happens to have a certain count. Identify the source of the number:

| Bound Source | How to Decide | Example |
| --- | --- | --- |
| API pagination | Provider publishes maximum page size | Each page has at most 20 products |
| UI/client capacity | Consumer displays or handles at most N items | Widget supports at most 8 options |
| Business rule | Process disallows fewer/more than a certain element count | A transfer order must have at least one line |
| Batch size | Limit of batch request/response endpoint | At most 100 lookup codes in one request |
| Optionality | List may contain zero elements | Search with no results returns [] |

Distinguish:

- **Provider-committed bounds:** every endpoint response must obey, e.g., pageSize at most 20.
- **Consumer self-imposed bounds:** client chooses to display 8 items while the API may return more. Do not turn a UI cap into an API commitment if the provider has no such obligation.
- **Performance/operational bounds:** max response body or processing time may need checks at another layer; element-count matchers do not replace load tests or byte-size checks.

If the API returns metadata such as totalCount, pageSize, and items, understand their relationship. For instance, totalCount might be 500 while items has only the 20 elements of the current page. Do not use matchers to force totalCount to equal the size of items if the two fields mean different things.

## 10. Common matcher mistakes

| Symptom | Cause | Remedy |
| --- | --- | --- |
| Provider returns 5 items yet Pact expects exactly 1 item | Array declared using fixed/equality example | Use each-like if all elements share structure and count may vary |
| Provider returns empty array yet verification fails | each-like/min=1 disallows zero elements | Create separate empty interaction or pick min=0 matcher if supported by version |
| Response with 21 items still passes | No max set or matcher not attached at the right array level | Use max/min-max and verify matching path |
| One element is missing sku yet test passes | Matcher checks only array type, not element structure | Place matchers on every required field in the sample object |
| Second element has different structure yet goes undetected | Overly loose template or checking only common fields | Declare discriminator/variants and matching matchers |
| Tests depend on database order | Non-deterministic fixture or test implicitly checking order | Seed fixtures intentionally; lock order only if it is a commitment |
| Nested arrays exceed total limit while each inner array is valid | Bounds set per level, no total rule | Check total with dedicated business/provider tests |
| Pact test is green yet production API returns too much data | Provider verification uses tiny fixtures never hitting bounds | Add states/interactions testing near-bound and over-bound counts |
| Using each-like for a multi-type item list | One template does not describe variants | Use shared schema, array-contains (V4), or separate interactions |

## 11. Diagnostic workflow when provider verification reports array errors

When Pact verification fails, inspect the error in order:

1. **JSON path:** is the failure at items, items[2].sku, or orders[0].lines? Identify whether the matcher is attached at the array level or a child field.
2. **Actual type:** did the provider return array, object, string, or null? Check serializer and response DTO.
3. **Count:** is actual length below min or above max? Check pagination, filters, and fixtures.
4. **Failing element:** which index is missing a field, has the wrong type, or fails regex/value rules?
5. **Contract source:** which consumer test/version generated the matcher? Are you verifying an old Pact or the wrong provider version?
6. **Provider state:** was data seeded properly, or is leftover data or execution order interfering?

Do not rush to loosen matchers when tests fail. First determine whether the response failed due to an implementation bug, wrong fixture, stale contract, or a matcher describing an outdated limit. If API requirements changed, update the contract through proper versioning/review and verify affected consumers.

## 12. Hands-on exercise

Build a contract for a Catalog endpoint returning a paginated product list:

~~~json
{
  "items": [
    {
      "sku": "sku-42",
      "name": "Coffee",
      "priceMinor": 199000,
      "available": true
    }
  ],
  "page": 0,
  "pageSize": 20
}
~~~

Follow these steps:

1. Write a consumer Pact test for a response containing 1 to 20 products; use an each-like matcher for each item and appropriate matchers for page/pageSize.
2. Change the sku, name, and priceMinor values of the second item in the provider fixture. Confirm the provider still satisfies the contract when types and structure are valid.
3. Remove the sku field on one element or change priceMinor to a string. Confirm provider verification fails.
4. Create a state returning 21 products. Confirm the upper bound of 20 is enforced.
5. Create a search interaction with no results returning items as an empty array. Confirm the empty interaction has its own rule without weakening the non-empty list contract.
6. Try an orders array containing nested lines; set separate limits for order count and lines per order. Document why the two limits are not equivalent to a total-lines limit.
7. If result ordering is a commitment, write a separate test proving order; do not assume each-like checks sort order.

**Acceptance criteria:** the contract accepts valid dynamic data, rejects malformed elements and out-of-bounds counts, distinguishes empty arrays from null/missing fields, and reproduces results via isolated provider states.

## Summary

In Pact, each-like matchers apply a structural template to every element of an array; min-array-like, max-array-like, and min-max-array-like express minimum, maximum, or allowed count ranges. Choose matchers based on real API commitments: which fields are required, what shape each element has, whether the array can be empty, and where size bounds come from. Test boundaries with appropriate provider states, keep fixtures isolated, and use business tests for conditions such as ordering, uniqueness, or total counts that array matchers do not express themselves.
