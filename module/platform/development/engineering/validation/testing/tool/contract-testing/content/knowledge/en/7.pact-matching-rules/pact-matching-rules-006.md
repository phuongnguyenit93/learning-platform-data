# Empty Arrays, Ordering, and Structural Variants

## 1. Objectives and Context of the Lesson

In microservice contract testing, a JSON array is not simply "a list". A consumer may depend on whether the list is **allowed to be empty or required to have elements**, **whether element order is meaningful**, and **whether all elements share one structure or have multiple valid variants**. Writing a sample JSON with two elements and checking equality makes the contract overly strict. Checking only that the data is an array makes the contract overly loose and misses many integration-breaking changes.

This lesson belongs to the **Pact Matching Rules** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING** module. In the Java/Spring contract testing workflow with Pact JVM, Pact Broker, and Spring Cloud Contract, the consumer writes interactions and matchers; the Pact mock server serves consumer tests; provider verification tests the real service against the generated pact. This lesson focuses on **designing matchers for arrays**, connecting with isolated test data, JSON structural changes, and CI/CD.

After this lesson, you can:

1. Distinguish empty arrays, populated arrays, null, absent fields, and no response body.
2. Choose equality, type matchers, element-count matchers, and structural-variant matchers suited to consumer needs.
3. Determine when ordering is an API commitment and when locking order causes false test failures.
4. Write Pact JVM/JUnit 5 examples for empty and non-empty list cases.
5. Recognize the limits of matching rules when verifying sorting, uniqueness, or inter-element relationships.
6. Verify compatibility of JSON array changes when the provider deploys by version.

## 2. Running Scenario: Inventory Listing API

Suppose **checkout-service** calls **inventory-service** to list SKUs in a warehouse:

~~~http
GET /api/stocks?warehouse=HCM-01 HTTP/1.1
Accept: application/json
~~~

A successful response uses an envelope structure:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    {
      "sku": "SKU-123",
      "available": 7,
      "backorder": false
    },
    {
      "sku": "SKU-124",
      "available": 0,
      "backorder": true
    }
  ],
  "totalElements": 2,
  "hasNext": false
}
~~~

Business assumptions of the lesson:

- Checkout renders all elements in **items**.
- When **items** is empty, checkout shows a "No products yet" state, **not treating it as a network error**.
- Each item needs **sku** as a string, **available** as an integer, and **backorder** as a boolean.
- Checkout uses **hasNext** to decide whether to load the next page.
- On the default endpoint, checkout **does not depend on item order**. However, with parameter **sort=available,desc**, results must be ordered by descending available count.
- In an extended API version, a list can contain **physical items** and **virtual items** with different fields; we must decide how to represent item kinds.

These assumptions form the basis for selecting matching rules. Do not apply a single array rule across every endpoint or every provider state.

## 3. Four "no data" states are not equivalent

Consider the following responses:

**A — Field items has an empty array:**

~~~json
{
  "items": [],
  "totalElements": 0,
  "hasNext": false
}
~~~

**B — Field items equals JSON null:**

~~~json
{
  "items": null,
  "totalElements": 0,
  "hasNext": false
}
~~~

**C — Field items is completely absent:**

~~~json
{
  "totalElements": 0,
  "hasNext": false
}
~~~

**D — No HTTP response body:**

~~~http
HTTP/1.1 204 No Content
~~~

In Java/Spring, if the receiving DTO has field **List<StockItem> items**, cases A, B, and C can cause the mapper to produce different results. B can map to null, C can receive a default or null depending on DTO/Jackson configuration, whereas A is a list of **size 0**. D requires the client to handle an HTTP status without a body, rather than reading a regular StockListResponse JSON.

| State | Has JSON Body? | Type at JSON Path $.items | Consumer Test Must Confirm |
| --- | --- | --- | --- |
| A: [] | Yes | Array of length 0 | Consumer reads an empty list and handles the no-products state. |
| B: null | Yes | Null | Valid only if the contract allows nullable and the client handles it. |
| C: absent field | Yes | Does not exist | Valid only if the field is optional and the client understands default rules. |
| D: 204 | No | Not applicable | Client does not attempt to parse JSON; status matches the endpoint. |

**Principle:** Do not arbitrarily turn "200 + []" into "204" simply because neither contains records. That changes the response shape and can break client deserialization. Similarly, an empty array differs from **{}**, JSON literal **null**, and an empty string.

## 4. What problems do Pact array matchers solve?

Pact stores an **example body** for the mock server to return in consumer tests and **matching rules** so the provider verifier knows which parts must match exact or by rule.

| Description Method | What It Protects | Key Limitation |
| --- | --- | --- |
| Concrete array value, no relaxing matcher | Elements, values, and arrangement per example, depending on Pact JSON comparison rules | Easily too strict when IDs, counts, or order are dynamic data. |
| **Type** matcher for array/elements | JSON type structure | Does not guarantee non-empty, uniqueness, or sorting rules. |
| **eachLike** and count variants | Elements must match sample schema; can specify min/max | Does not automatically prove relationships between two elements or business ordering. |
| **minArrayLike** with min > 0 | An array with at least the specified element count and each element matching the template | Unsuitable for verifying an empty state. |
| **arrayContains** or equivalent rule when version supports it | List contains required element variants or examples, without forcing fixed positions | Must check Pact Specification, library, and verifier support. |
| Supplementary business tests | Sorting, uniqueness, total count, sum of values, cross-field relations | Do not automatically appear in a pact just because the body is a JSON array. |

**Version warning:** Pact Specification and Pact JVM have multiple versions; DSL names and matching rule representations for arrays can change. Java snippets in this lesson are Pact JVM-style implementation samples, not a guarantee that every dependency combination shares the exact same API. When choosing **eachLike, minArrayLike, arrayContains, min/max**, or advanced matchers, use versions where both consumer and provider verifier understand the same rules.

## 5. Empty array case: a meaningful separate interaction

Suppose warehouse **HCM-EMPTY** has no items. The contract specifies the response:

~~~http
GET /api/stocks?warehouse=HCM-EMPTY HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [],
  "totalElements": 0,
  "hasNext": false
}
~~~

A Pact interaction can declare a **concrete JSON body** for this exact state:

~~~java
@Pact(consumer = "checkout-service", provider = "inventory-service")
RequestResponsePact emptyWarehousePact(PactDslWithProvider builder) {
    return builder
        .given("Warehouse HCM-EMPTY has no SKUs")
        .uponReceiving("GET empty stock list")
        .path("/api/stocks")
        .query("warehouse=HCM-EMPTY")
        .method("GET")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body("""
            {
              "items": [],
              "totalElements": 0,
              "hasNext": false
            }
            """)
        .toPact();
}
~~~

Here, a JSON body without relaxing matchers is used to express a **case that must genuinely be empty**. That does not mean every GET /api/stocks response for every warehouse must have empty items. This contract is bound to the **empty warehouse provider state**, so the provider verifier checks the exact no-data branch.

If the listing API has no envelope and returns a root array:

~~~json
[]
~~~

then the corresponding interaction can use **[]** directly as the body. Do not describe **{"items":[]}** for a consumer deserializing **List<StockItem>** from a root array.

### Does an empty array protect item types?

**Insufficient.** In an empty array there are no elements to observe the types of **sku**, **available**, or **backorder**. An empty test verifies **shape and behavior when no data exists**. To protect element structure, add an interaction **with at least one item**, using matchers for the fields the consumer reads.

Two distinct interactions complement each other:

- **Empty:** items must be an empty array when the provider state specifies no SKUs.
- **Non-empty:** items must be an array of schema-compliant objects when the provider state specifies data exists.

Having only the empty test can let a bug slip where the provider returns wrong item types. Having only the non-empty test can miss a bug where the client fails to handle empty items.

## 6. Non-empty case: per-element matcher

When a warehouse has at least one SKU, checkout expects a list of objects with the same schema. Rather than hard-coding exactly two SKUs and two stock counts, use **minArrayLike** to express the minimum count and sample schema.

~~~java
@Pact(consumer = "checkout-service", provider = "inventory-service")
RequestResponsePact warehouseHasStockPact(PactDslWithProvider builder) {
    return builder
        .given("Warehouse HCM-01 has at least one SKU")
        .uponReceiving("GET non-empty stock list")
        .path("/api/stocks")
        .query("warehouse=HCM-01")
        .method("GET")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .minArrayLike("items", 1)
                .stringType("sku", "SKU-123")
                .integerType("available", 7)
                .booleanType("backorder", false)
            .closeObject()
            .closeArray()
            .integerType("totalElements", 1)
            .booleanType("hasNext", false))
        .toPact();
}
~~~

Reading the semantics:

- **items** must be an array; depending on the matcher definition in use, **minArrayLike("items", 1)** requires a minimum count of one.
- Every element must follow the object template with **sku as string**, **available as integer**, **backorder as boolean**.
- Example values SKU-123 and 7 help the Pact mock server build a response for the consumer test, without forcing the real provider to always return SKU-123 or 7.
- **totalElements** and **hasNext** are type-checked; type matchers alone **do not guarantee** totalElements equals items length or hasNext matches pagination math.

**Contrasting with empty array:** a matcher with min = 1 must make an **items: []** response fail in the "has at least one SKU" provider state. In the "empty warehouse" state, a separate interaction checks that **items: []** is valid. The two states do not conflict because they describe different conditions.

### Be careful when choosing the minimum count

If the API allows an empty array under normal conditions, applying **minArrayLike with min 1** to every response can be too strict. Conversely, if the consumer calls **items.get(0)** without checking for emptiness, a matcher permitting 0 elements will not protect that assumption.

The right decision must be grounded in behavior and provider state. For example, **GET list by warehouse** can legitimately be empty, whereas **GET delivery options already validated to have at least one option** may need min 1 under specific conditions.

## 7. Testing the Java/Spring client against both cases

DTO definitions:

~~~java
import java.util.List;

public record StockItem(
    String sku,
    int available,
    boolean backorder
) {}

public record StockListResponse(
    List<StockItem> items,
    int totalElements,
    boolean hasNext
) {}
~~~

The HTTP client in checkout-service can use Spring RestClient:

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class InventoryClient {
    private final RestClient rest;

    public InventoryClient(String baseUrl) {
        this.rest = RestClient.builder().baseUrl(baseUrl).build();
    }

    public StockListResponse getStockByWarehouse(String warehouse) {
        return rest.get()
            .uri(builder -> builder
                .path("/api/stocks")
                .queryParam("warehouse", warehouse)
                .build())
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .body(StockListResponse.class);
    }
}
~~~

In the consumer Pact test, launch the mock server and pass **mockServer.getUrl()** to the client. Two illustrative JUnit 5 methods:

~~~java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "inventory-service")
class StockListConsumerPactTest {

    // Place the two @Pact methods emptyWarehousePact(...)
    // and warehouseHasStockPact(...) in the same test class.

    @Test
    @PactTestFor(pactMethod = "emptyWarehousePact")
    void displaysEmptyWarehouse(MockServer mockServer) {
        InventoryClient client = new InventoryClient(mockServer.getUrl());

        StockListResponse response = client.getStockByWarehouse("HCM-EMPTY");

        assertNotNull(response);
        assertNotNull(response.items());
        assertTrue(response.items().isEmpty());
        assertEquals(0, response.totalElements());
        assertFalse(response.hasNext());
    }

    @Test
    @PactTestFor(pactMethod = "warehouseHasStockPact")
    void readsPopulatedArray(MockServer mockServer) {
        InventoryClient client = new InventoryClient(mockServer.getUrl());

        StockListResponse response = client.getStockByWarehouse("HCM-01");

        assertNotNull(response);
        assertNotNull(response.items());
        assertFalse(response.items().isEmpty());
        assertNotNull(response.items().get(0).sku());
    }
}
~~~

This example assumes Pact JVM JUnit 5 imports, JUnit assertions, and the DTOs above are declared, along with Jackson configuration for RestClient. The goal is **calling the real client against the Pact mock server**, not merely comparing two JSON strings in JUnit.

**Two distinct verification layers:**

1. In consumer tests, the example response is returned by the mock server and assertions confirm how the client deserializes/handles it.
2. When provider verification runs, matchers in the pact evaluate the real inventory-service's response under each provider state.

If the response in the Pact mock server is an empty array, the JUnit test only proves the client handles the empty example. **One cannot conclude the real provider returns an empty array** for that warehouse until provider verification has run.

## 8. Cardinality: 0, 1, many elements, and minimum counts

When designing arrays, do not just ask "is this an array?". Identify what counts **the consumer must handle** and what counts **the provider commits to**.

| Required Condition | Typical Scenario | Expression / Test Direction |
| --- | --- | --- |
| Exactly 0 elements | Test warehouse defined as having no SKUs | Separate interaction with items: [] and empty-warehouse state. |
| At least 1 element | State with SKUs; consumer needs data to display | Per-element matcher with min = 1. |
| 0 or more allowed | General listing API | Consumer tests both empty and non-empty; matcher/interaction fits each state. |
| Exactly 1 element | API specifies returning exactly one choice under this condition | Exact count constraint if genuinely a commitment. |
| At most N elements | Pagination page size does not exceed N | Bounded count matcher if supported by version, and/or separate provider test. |

A **type** matcher on an array or a two-item example does not prove the server obeys page size limits. If the contract requires at most 20 items/page, express it with a count-bounding matcher or verify it in an appropriate provider test layer.

### Are response counts and metadata consistent?

Consider the response:

~~~json
{
  "items": [
    {"sku":"SKU-123","available":7,"backorder":false}
  ],
  "totalElements": 0,
  "hasNext": false
}
~~~

It may be valid or invalid depending on the semantics of **totalElements**: total results across all pages, count on the current page, or another metric? If the API defines totalElements as **the total number of matching records**, the example above is contradictory because it returns at least one item while total is 0.

Matcher **integerType("totalElements", 1)** only ensures type, **not the relationship** between totalElements and items length. Similarly, a boolean matcher on hasNext does not prove hasNext matches remaining pages.

This is an example of a **cross-field constraint**: understand business semantics and supplement with provider tests or integration-test assertions. Do not claim Pact array matchers can express all aggregations.

## 9. Element ordering: when to protect and when to ignore?

A JSON array is an **ordered sequence at the data layer**. Yet an API may **commit to ordering** or **not commit to ordering**. These are different:

**Case without ordering commitment:**

~~~json
{"items":[{"sku":"SKU-123","available":7},{"sku":"SKU-124","available":0}]}
~~~

and

~~~json
{"items":[{"sku":"SKU-124","available":0},{"sku":"SKU-123","available":7}]}
~~~

If checkout uses a map keyed by sku or iterates all items to display and re-sorts, the two responses are semantically equivalent. A pact locking SKU-123 at index 0 is too strict.

**Case with ordering commitment:**

~~~http
GET /api/stocks?warehouse=HCM-01&sort=available,desc
~~~

If the API guarantees **descending available**, response [7, 0] is right while [0, 7] is wrong. The consumer may pick the first item as the priority SKU or render in the provider-sorted order.

| Question | Order-Independent | Order-Dependent |
| --- | --- | --- |
| How does the consumer use the array? | Iterate, filter, group, re-sort. | Take first element, paginate in order, show top-N. |
| May the provider change order? | Yes, if API does not commit to order. | Not arbitrarily; must obey published sort/rank. |
| Is a per-element matcher enough? | May suffice to protect schema if elements share types. | Insufficient to prove sorted relationship. |
| Supplementary test | Verify every item is read; avoid arbitrary index assertions. | Verify order using clearly distinct values and business conditions. |

### Choosing position-independent matchers

For lists with the **same schema**, **eachLike/minArrayLike** usually fits better than a concrete array of values: it checks that every item has the defined fields and types without forcing an ID at a specific index. However, do not assume **every array matcher** is an "order-insensitive" matcher; actual matching rules depend on the matcher type and Pact version.

If the consumer **needs certainty that items with specific codes appear regardless of order**, a matcher only requiring **sku is string** is too loose. Use appropriate membership/variant matching if supported by the library, or a provider test ensuring the ID set for the provider state. **Do not use equality over the entire array and call it order-insensitive.**

### Testing sorting is more than type checking

Example result handled by consumer:

~~~java
List<StockItem> sorted = client.getStockSortedByAvailable("HCM-01");

assertEquals(2, sorted.size());
assertTrue(sorted.get(0).available() >= sorted.get(1).available());
~~~

The assertion above is a **logic test against a mock server sample response**. If the mock returns the written order, a green assertion proves the client reads the example's order. It **does not prove the real provider always sorts descending**. To test the provider, seed fixtures with at least two distinct counts and run verification/provider tests against the real response; if pact matching rules cannot express the mathematical relationship, write a supplementary provider test.

With sorted data, also agree on **tie-break** rules when two elements have equal available counts. If the API does not promise order among equal items, locking their order causes unnecessary red tests.

## 10. Distinguish array ordering from object key ordering

The following two JSON objects are data-equivalent when the client reads by field name:

~~~json
{"sku":"SKU-123","available":7}
~~~

~~~json
{"available":7,"sku":"SKU-123"}
~~~

JSON object key order is generally **not an API commitment**. Consumers deserialize into records or maps by key, and should not require key ordering to match sample JSON strings.

Conversely, two arrays with values at different indices are two differently ordered sequences. If the API promises sorting, that difference can be a breaking change. **Do not use raw JSON string matching** to check structure; that easily causes false failures due to whitespace or key order.

Pact works with JSON structures and matching rules. Even so, when writing auxiliary or snapshot tests, ensure assertion methods do not turn meaningless serialization details into contract requirements.

## 11. Structural variants: root array, envelope, object, or null

The same set of records can be represented by two API styles:

**Root array:**

~~~json
[
  {"sku":"SKU-123","available":7}
]
~~~

**Envelope:**

~~~json
{
  "items": [
    {"sku":"SKU-123","available":7}
  ],
  "totalElements": 1
}
~~~

If the client deserializes directly into **List<StockItem>**, the provider switching from a root array to an envelope breaks the client's ability to recognize the structure. Conversely, a **StockListResponse** DTO expecting an items field cannot automatically understand a root array.

**Changing only the shape while keeping HTTP 200 can still be a breaking change.** Pact must place matchers at the right JSON path, such as **$.items[*].sku** for an envelope or **$[*].sku** for a root array.

Other important variants:

| Change | Risk |
| --- | --- |
| items: [] → items: null | List becomes null; consumer can crash while iterating. |
| Field items dropped | Consumer lacks required data; default mapping may be wrong. |
| An item object → item string | Wrong schema; DTO fails to deserialize. |
| available integer → "7" string | Can cause type errors or unwanted implicit coercion. |
| Root array → envelope object | Top-level JSON shape change. |
| Field added inside item | Usually compatible if consumer ignores unknown fields, though depends on deserializer config. |
| Rename items → data | Consumer reading the old JSON path no longer finds data. |

JSON **type** matchers protect structure and types, but do not automatically resolve all nullable/optional variants. Clearly define which fields are **always present**, which can be **absent**, which can be **null**, and their types in each case.

### Do not mix schemas with an overly broad matcher

If an API returns **items: []** sometimes and **items: {}** other times merely when there is no data, a matcher like "field items exists" can produce false green tests. Standardize on one clear shape for the consumer to handle, or intentionally define permitted variants.

## 12. Arrays with heterogeneous items

Suppose an API returns a list of two product kinds:

~~~json
{
  "items": [
    {
      "kind": "PHYSICAL",
      "sku": "SKU-123",
      "available": 7,
      "warehouse": "HCM-01"
    },
    {
      "kind": "VIRTUAL",
      "sku": "GIFT-001",
      "available": 9999,
      "activationRegion": "VN"
    }
  ]
}
~~~

The consumer uses **kind** to branch:

- PHYSICAL requires **warehouse**.
- VIRTUAL requires **activationRegion**.
- Both have **sku** and **available**.

An **eachLike** matcher with a PHYSICAL template for every item can be too strict: it demands VIRTUAL items also have warehouse. Conversely, a matcher checking only that sku is a string while ignoring kind is too loose: the consumer may not know which structure to handle.

### Designing contracts for valid variants

You can choose one of these approaches:

1. **Separate endpoints or scenarios** if the API already splits physical/virtual by request, e.g., filter kind=PHYSICAL or kind=VIRTUAL.
2. **Define each variant with discriminator** (kind) and corresponding fields, if the Pact version supports matchers checking presence of multiple variants in an array (such as arrayContains).
3. **Use basic matchers for shared fields** and add provider/consumer tests verifying each variant's constraints; explicitly note that supplementary tests protect what Pact matchers do not express.

These approaches must reflect the **actual API agreement**. If the array can contain only PHYSICAL on one call and only VIRTUAL on another, do not force every response to contain **both kinds** just because the sample fixture does. **arrayContains** with both templates forces both variants to be present in the verified response; that condition fits only when the provider state and API genuinely commit to both being present.

### Variant matchers do not replace parser tests

Even when Pact confirms every item has a valid kind, the consumer still needs tests for converting:

~~~text
kind = PHYSICAL -> PhysicalStockItem (warehouse)
kind = VIRTUAL  -> VirtualStockItem (activationRegion)
kind = UNKNOWN  -> error handling or fallback by design
~~~

If the consumer uses Jackson polymorphic deserialization, test the DTOs, discriminator, and handling of unsupported types. Pact does not automatically guarantee application code parses every subtype accurately just because JSON matching rules pass.

## 13. Arrays with optional fields, nullable fields, and schema versions

In real APIs, items may have optional fields:

~~~json
{
  "items": [
    {"sku":"SKU-123","available":7,"promotionCode":"SAVE10"},
    {"sku":"SKU-124","available":0}
  ]
}
~~~

If promotionCode is truly optional, the consumer must handle both **field present** and **field absent**. A matcher requiring promotionCode on **every item** will be too strict. Yet ignoring promotionCode completely can also be too loose if the consumer has a business branch reading this field.

Similarly:

~~~json
{"sku":"SKU-123","promotionCode":null}
~~~

differs from omitting promotionCode. A clear contract schema must specify whether **absent** and **null** are business-equivalent. Do not assume them equivalent just because in Java both can sometimes map to null.

**Testing strategy:** create reproducible interactions or scenarios for an item with promotionCode, an item missing promotionCode, and a null item if the API allows it. Consumer tests verify behavior for each case. Provider verification and matchers must fit the committed forms. Rely on optional/null support in your Pact version rather than replacing them with match-everything regexes.

### Does adding a new field break the contract?

Normally, consumers can ignore a new JSON field in an object. However, Jackson can be configured with **FAIL_ON_UNKNOWN_PROPERTIES**, or the consumer might use strict mapping. Therefore, "adding a field is compatible" holds only when the consumer truly tolerates new fields and the matching tool does not require the entire object to match identically.

This is why Pact consumer tests should use the **application's real HTTP client**, rather than checking the JSON body with a simple parser configured differently from production.

## 14. Pact matching rules are not a validator for all data invariants

Beyond element types and counts, many systems have **relational constraints**:

- No two items share the same SKU on the same page.
- Every item must belong to the requested warehouse.
- **totalElements** must match pagination semantics.
- available values must descend when sort=available,desc.
- If kind=VIRTUAL then activationRegion must exist; if kind=PHYSICAL then warehouse must exist.
- In a cart, the sum of line amounts must equal totalAmount.

Not all of these requirements can be fully expressed with **eachLike, minArrayLike, type, or regex**. A type matcher on sku can accept two items with the same SKU. An integer matcher on available can accept negative numbers if the business contract forbids them.

When matching rules fall short:

1. Clearly identify **what conditions the consumer actually needs**.
2. Keep matching rules protecting the expressible types/shapes.
3. Add **assertions in consumer tests** for how the consumer uses sample data.
4. Add **provider tests/integration tests** for invariants that must hold on real responses and representative fixtures.
5. Never claim the provider was tested for an invariant just because Pact verification turned green with type matchers.

For example, the Pact verifier can confirm an array contains schema-valid objects while **not confirming** the response obeys the sort query if matching rules describe only element types. Evidence scope must be made explicit in tests and contract reviews.

## 15. Provider state: key to testing empty, multi-element, and ordering

Each scenario should have an independent provider state:

| Scenario | Suggested Provider State | Test Data |
| --- | --- | --- |
| Empty list | "Warehouse HCM-EMPTY has no SKUs" | No items for this warehouse. |
| Populated list | "Warehouse HCM-01 has at least one SKU" | Has SKU-123 with integer available. |
| Ordering check | "Warehouse HCM-SORT has SKUs with stock 1, 7, and 3" | Three items with distinct values; descending sort expects 7, 3, 1. |
| Structural variants | "Warehouse HCM-MIX has physical and virtual items" | Contains PHYSICAL and VIRTUAL items with right fields. |
| Optional field | "Warehouse HCM-OPTION has items with and without promotionCode" | Fixture demonstrates both cases. |

When running **Pact consumer tests**, the mock server returns the interaction's example body; it **does not automatically seed records in the provider's database**. During **provider verification**, the state handler prepares real inventory-service fixtures so responses are meaningful.

If the empty test fails because warehouse HCM-EMPTY accidentally has items from another test, that is a **data isolation bug**, not a reason to drop the empty-array matcher. If the sort test passes only because fixtures had two equal values, the fixtures are insufficient to catch sorting bugs.

With Spring applications, use a dedicated test database/schema, transaction rollback, or state-resettable fixtures. Do not use production databases, depend on execution order, or let two tests mutate shared data causing flaky verification.

## 16. Spring Cloud Contract and WireMock: corresponding perspective

In **Spring Cloud Contract (SCC)**, the contract DSL can be used to generate provider tests and stubs typically run via **WireMock/Stub Runner**. Example **empty list** response:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name 'warehouse_empty'
    request {
        method 'GET'
        url '/api/stocks?warehouse=HCM-EMPTY'
    }
    response {
        status 200
        headers {
            contentType(applicationJson())
        }
        body(
            items: [],
            totalElements: 0,
            hasNext: false
        )
    }
}
~~~

The contract above describes a **sample response with empty items** for a specific state/request. For populated lists, SCC has bodyMatchers to express types, occurrence counts, or patterns depending on DSL/version; use matchers supported by your project's test generator rather than assuming all matcher variants share the same names as Pact JVM.

Comparison:

| Aspect | Pact | Spring Cloud Contract / WireMock |
| --- | --- | --- |
| Interaction source | Consumer writes Pact DSL and runs mock server. | Contract DSL managed by team, often on provider or shared repo. |
| Stub for consumer | Pact mock server uses sample response from interaction. | Stub generated from contract, often served via WireMock. |
| Provider check | Pact provider verification uses pact file and provider states. | Provider tests generated by SCC from DSL. |
| Empty array | Interaction with body [] or items: []. | Contract response with empty array used in generated tests/stubs. |
| Item type/count | Pact matchers for arrays/elements. | bodyMatchers/matchers per SCC capabilities. |
| Version management | Pact Broker stores pacts and verification results by version. | Contract/stub artifacts versioned in team build/repository. |

**WireMock returning sample JSON does not prove the real provider is compatible.** With Pact, provider verification is needed; with SCC, generated provider tests must run. Never treat a stub JSON with empty items as proof that the real API handles empty cases.

## 17. Compatibility change matrix for JSON arrays

Assume checkout-service depends on the rules described in the lesson:

| Provider Change | Expected Outcome | Explanation |
| --- | --- | --- |
| HCM-EMPTY still returns 200 with items: [] | Pass | Matches provider state and empty structure. |
| HCM-EMPTY returns items: null | Fail | JSON null differs from empty array. |
| HCM-EMPTY drops items field | Fail when field is required | Consumer does not receive list per contract. |
| HCM-EMPTY changes to 204 | Fail if contract is 200 + JSON | Status code and body semantics changed. |
| HCM-01 adds another SKU with same schema | Pass with array matcher allowing multiple items | No need to lock exact count unless consumer depends on fixed count. |
| HCM-01 returns available as "7" | Fail | String differs from integer per matcher and DTO. |
| HCM-01 returns items: [] despite state having SKU | Fail with min 1 | Violates committed cardinality in this state. |
| HCM-01 changes order when API does not commit to order | Should pass if matcher does not lock position | Do not turn arbitrary detail into breaking change. |
| sort=available,desc returns [1, 7, 3] | Must be caught by appropriate order test | Plain type matchers may not detect it. |
| Add category field to each item | Usually compatible | If client ignores unknown fields and matcher does not forbid it. |
| Root array changes to envelope | Breaking for client reading root array | DTO/JSON path no longer matches. |
| VIRTUAL item missing activationRegion | Breaking if consumer needs this field | Variant matcher/type or provider test must detect it. |
| Two items have same SKU | Depends on contract | If uniqueness is required, needs invariant test; type matcher is insufficient. |

Rows marked "should pass" or "usually compatible" hold only under **chosen consumer behavior, provider state, and matchers**. Do not generalize that all libraries share the same unexpected-field handling or array matcher mechanics.

## 18. Integrating matching rules into CI/CD and Pact Broker

A typical Pact workflow includes:

1. **Consumer CI** runs Pact tests with the real Java/Spring HTTP client, generating pact files containing both empty and non-empty interactions with matchers.
2. CI **publishes the pact** to Pact Broker with the corresponding consumer version/commit and branch. If using advanced matchers, ensure the pact specification/toolchain versions in the system support them.
3. **Provider CI** fetches pacts to verify, sets up separate provider states for empty warehouse, populated warehouse, and declared variants; runs provider verification against the real inventory-service.
4. Provider publishes **verification results tagged with provider version**. One green result does not automatically apply to all other provider versions.
5. Before deployment, use **can-i-deploy** to check whether the version combination has compatibility evidence for the target environment.

If the consumer switches from root array to envelope, that is an observable schema change. The new pact must be verified against provider versions eligible for deployment; do not rely solely on green consumer mock tests or verification of old pacts.

**Contract drift** can happen when consumer tests still use outdated sample responses or provider verification does not run on new builds. Version management and verification status help expose this drift. However, the Broker does not automatically know sorting is broken if no contract/test describes sorting semantics.

## 19. Exercise: properly designing three array cases

An ordering API returns:

~~~http
GET /api/shipping-options?orderId=ORD-508 HTTP/1.1
Accept: application/json
~~~

When no shipping options are available:

~~~json
{"options":[],"currency":"VND"}
~~~

When options are available:

~~~json
{
  "options": [
    {"code":"STANDARD","fee":18000,"etaDays":4},
    {"code":"EXPRESS","fee":35000,"etaDays":1}
  ],
  "currency":"VND"
}
~~~

With parameter **sort=fee,asc**, the API guarantees ascending shipping fees. The consumer uses the first element as the cheapest option.

### Requirements

1. Define one interaction for an empty list and one interaction with options.
2. Choose matchers for code, fee, and etaDays. Should fee be number or integer per agreement? Is a non-negative constraint needed?
3. Explain why using min 1 for all responses is wrong if the API permits empty options.
4. Choose how to verify **sort=fee,asc** without hard-coding fee values to a single fixture.
5. If a new shipping option type has a **pickupPoint** field while older ones do not, how will you handle the schema variant?
6. Write a consumer test confirming **options: []** leads to a "No shipping options available" UI/state, not a JSON error.

### Reference guidance

| Question | Resolution Direction |
| --- | --- |
| Two interactions | State with no options → 200 + []; state with options → 200 + array items matching schema. |
| Matcher for fee | Choose integer if API expresses amounts in smallest VND unit as integers; add domain constraint if consumer needs it. |
| Min 1 | Valid only in a state committed to having options; will reject valid empty state. |
| Order | Seed at least two distinct fee levels, verify real output ascends in provider test; consumer test confirms client preserves sample data. |
| Variants | Use discriminator/type-based interactions or supported variant matcher; test each schema used by consumer. |
| No data | DTO returns empty array/list, not null/exception; UI renders appropriate state. |

### Exercise: spotting an overly loose contract

A pact only checks:

~~~json
{"options":[]}
~~~

List the provider bugs this interaction fails to cover: wrong fee type in populated options, missing etaDays, wrong sort order, duplicate option codes, unparseable new kind, wrong currency. Then propose **which interactions and test layers should be added**, rather than trying to turn the empty interaction into a test of all behaviors.

## 20. Checklist when reviewing array matchers

- [ ] Clearly distinguish root array vs. envelope object.
- [ ] Include an interaction for empty arrays if the consumer must handle that case.
- [ ] Include a non-empty interaction to protect per-item schema.
- [ ] Do not treat [], null, absent field, and empty body as equivalent.
- [ ] Pick appropriate type/equality/regex matchers for fields read by the consumer.
- [ ] Use min/max/cardinality only when count is truly a commitment in the corresponding provider state.
- [ ] Do not lock item indices or order if the API does not promise ordering.
- [ ] If the API promises sorting, include tests with data that distinguishes right from wrong order.
- [ ] If item variants exist, verify the discriminator and each variant's schema.
- [ ] Check optional/nullable per consumer behavior; do not relax everything to any JSON value.
- [ ] Do not treat type matchers as proof of uniqueness, sums, or cross-field relations.
- [ ] Pact consumer tests call the real Java/Spring HTTP client against the Pact mock server.
- [ ] Provider states are built independently during provider verification.
- [ ] Advanced matchers are supported by the same Pact Specification/tooling version on both sides.
- [ ] Pact artifacts and verification results are tagged with exact versions in CI/CD.

## 21. Conclusion

Three questions determine contract quality for JSON arrays: **is the array allowed to be empty, does ordering carry business meaning, and do all elements share the same structure?**

With **Pact JVM**, use empty interactions to protect **[]** responses under the right provider state, per-element template and cardinality matchers for populated lists, and variant matchers when supported by your tooling and required by the API schema. Do not turn a two-SKU example into a fixed list when the consumer only needs structure; equally, do not replace business constraint checks with overly loose type matchers.

In Java/Spring, **consumer tests** must call the real client against the Pact mock server, while **provider verification** must verify the real inventory-service with reproducible states. Constraints like sorting, uniqueness, or aggregate relations may need supplementary tests. When pact files and verification results are version-tagged in Pact Broker and CI/CD, teams gain a basis to catch integration-breaking changes while allowing APIs to evolve in details the consumer does not depend on.
