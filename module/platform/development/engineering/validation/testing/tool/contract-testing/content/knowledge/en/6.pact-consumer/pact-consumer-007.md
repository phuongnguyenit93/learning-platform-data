# Asserting Data Read by the Client from the Response

## 1. Objective: Not Only Receiving HTTP 200, but Reading the Data Correctly

In *consumer-driven contract testing*, a test may configure the Pact Mock Server to return completely valid JSON and still fail to prove that the application uses that JSON correctly. The HTTP client might send the right request and receive `200 OK`, yet:

- Fail to map `available` into the DTO because a Java field name changed.
- Read `quantity` as `0` because the field was missing and the code used a primitive type with a default value.
- Ignore `currency` and mishandle the monetary amount.
- Confuse `200` with an empty list for resource not found.
- Swallow a parsing error and return an object with default values, causing business logic to make the wrong decision.

Therefore, a Pact consumer test should not stop at “the mock returned the declared response” or “the test did not throw an exception”. It must **call the exact HTTP client used by the application**, receive the decoded or converted result, and **assert the fields and behavior the consumer actually depends on**.

This lesson belongs to the **Pact consumer** section of the `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING` module. The practical context is Java/Spring with Pact JVM, Pact Broker, and Spring Cloud Contract; the focus here is how to write effective assertions in consumer tests, while verifying the real provider and managing versioned contracts are subsequent links in the same workflow.

### Distinguishing three questions when a consumer test runs

| Question | Who/what proves it? | Example |
|---|---|---|
| Did the consumer send a request matching the agreement? | Pact Mock Server and interaction matching mechanism | Client actually sends `GET /v1/inventory/SKU-42` |
| Did the consumer read/decode the response? | HTTP client/JSON mapper code actually invoked by the test | JSON `quantity: 5` becomes Java property `quantity=5` |
| Did the consumer use the data meaningfully? | Assertions on client result or behavior of the layer calling the client | `available=true`, `quantity=5` leads to `canOrder=true` |

These three questions complement one another. Pact checks the request/response at the boundary, while JUnit assertions force consumer code to **actually consume** the result from that boundary.

## 2. A Consistent Example: order-service Reading Inventory

Suppose `order-service` needs to decide whether a SKU can be added to an order. `inventory-service` is the provider, exposing the endpoint:

~~~http
GET /v1/inventory/SKU-42 HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-42",
  "available": true,
  "quantity": 5
}
~~~

Both sides agree preliminarily:

- `sku` is the queried SKU code.
- `available` is a boolean returned by the provider.
- `quantity` is a JSON number with non-negative integer semantics.
- The consumer allows ordering only when the provider reports `available=true` and `quantity > 0`.

To test **data read by the client**, the test should assert the actual result after the HTTP call, rather than pre-building a DTO with `new InventoryDto(...)` and asserting on an object constructed by the test itself.

### Flow of data

~~~mermaid
flowchart TD
    A["Pact DSL defines sample response"] --> B["Pact Mock Server"]
    C["JUnit calls real InventoryClient"] --> D["HTTP GET from consumer code"]
    D --> B
    B --> E["JSON response"]
    E --> F["Spring RestClient + JSON deserializer"]
    F --> G["InventoryDto: sku, available, quantity"]
    G --> H["Logic maps into InventoryView"]
    H --> I["JUnit assertEquals / assertTrue / assertFalse"]
    D --> J["Pact verifies request matches interaction"]
~~~

The critical point lies on the arrows **JSON → DTO → business result**. An assertion written directly against sample JSON inside a test skips both steps, so it does not protect the consumer's mapping and processing.

## 3. Preparing a Java/Spring Client Simple Enough to Test

The example below uses Java records and Spring `RestClient` (Spring Framework 6.1 or later). If your project uses `WebClient`, `RestTemplate`, or Feign, the principle is identical: tests must call the real client code and replace only the provider address with the Pact Mock Server address.

### DTO reading data from JSON

~~~java
// DTO describing data at the HTTP boundary.
record InventoryDto(
    String sku,
    Boolean available,
    Integer quantity
) {}

// Result actually used by the ordering layer.
record InventoryView(
    String sku,
    boolean canOrder,
    int availableQuantity
) {}
~~~

In the DTO, `Boolean` and `Integer` are used instead of `boolean` and `int` so missing or `null` fields in the response can be detected. If primitive types are used, depending on the mapping mechanism, missing fields may turn into `false` or `0` and mask an unexpected response. When fields are required, client code should check them explicitly.

### Client making the HTTP call and transforming data

~~~java
import org.springframework.web.client.RestClient;

final class InventoryClient {
    private final RestClient http;

    InventoryClient(String baseUrl) {
        this.http = RestClient.builder()
            .baseUrl(baseUrl)
            .build();
    }

    InventoryView lookup(String sku) {
        InventoryDto dto = http.get()
            .uri("/v1/inventory/{sku}", sku)
            .retrieve()
            .body(InventoryDto.class);

        if (dto == null ||
            dto.sku() == null ||
            dto.available() == null ||
            dto.quantity() == null) {
            throw new IllegalStateException("Incomplete inventory response");
        }
        if (dto.quantity() < 0) {
            throw new IllegalStateException("Negative inventory quantity");
        }

        boolean canOrder = dto.available() && dto.quantity() > 0;
        return new InventoryView(dto.sku(), canOrder, dto.quantity());
    }
}
~~~

This is an illustrative client; project code needs the Spring Web dependency, JSON converter (usually Jackson), and appropriate configuration. The `lookup()` method **does not return a hardcoded result**. It executes HTTP, decodes `InventoryDto`, and constructs `InventoryView` using the logic the consumer relies on.

Because `baseUrl` comes from the constructor, the test can point the client at the Mock Server without altering production code or calling a live `inventory-service`. In Spring, you can also inject the base URL or inject `RestClient.Builder` via configuration; what must be ensured is that **tests still go through the same client logic**.

## 4. Defining the Pact Interaction to Produce a Sample Response

Pact JVM consumer DSL describes the expected request and the response returned by the Mock Server. Example:

~~~java
@Pact(consumer = "order-service", provider = "inventory-service")
RequestResponsePact availableInventory(PactDslWithProvider builder) {
    return builder
        .given("SKU-42 is available with five units")
        .uponReceiving("a lookup for available SKU-42")
        .method("GET")
        .path("/v1/inventory/SKU-42")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-42")
            .booleanValue("available", true)
            .integerType("quantity", 5))
        .toPact();
}
~~~

This describes a response **sufficient for the client to read**. `.integerType("quantity", 5)` chooses an example value of `5` and typically configures a matcher checking the **integer type**; that is different from requiring the provider to return **exactly 5** on every verification run. If having exact value `5` is a contract condition for this provider state, select the exact matcher/expectation appropriate for your Pact JVM version or add a provider test checking that business state. **Asserting `quantity == 5` in the consumer test verifies that the client reads the sample response properly; it does not automatically turn a provider-side type matcher into a value-equals-5 check.**

The building blocks in the interaction:

- `given(...)` names the provider state the provider side must prepare during verification; the Mock Server does not need a real database.
- `uponReceiving(...)` describes the scenario so report readers recognize the interaction.
- `method(...)` and `path(...)` protect the request the consumer actually sends.
- `willRespondWith()` describes the sample response and contract expectations.

The Pact DSL automatically verifies the request received by the Mock Server; however, **the test method itself** must assert that the client read and used the data properly after the call.

## 5. Writing Assertions on the Data Returned by the Client

With Pact JVM + JUnit 5, a test class can use the consumer extension. The illustrative snippet below uses the `availableInventory` interaction above and the client just defined:

~~~java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "inventory-service")
class InventoryClientPactTest {

    // Declare @Pact availableInventory(...) here.

    @Test
    @PactTestFor(pactMethod = "availableInventory")
    void readsAndInterpretsAvailableInventory(MockServer mockServer) {
        InventoryClient client = new InventoryClient(mockServer.getUrl());

        // Call through the real HTTP client, do not hand-build DTO.
        InventoryView view = client.lookup("SKU-42");

        assertAll("Inventory fields consumed by order-service",
            () -> assertEquals("SKU-42", view.sku()),
            () -> assertEquals(5, view.availableQuantity()),
            () -> assertTrue(view.canOrder())
        );
    }
}
~~~

This is an illustrative JUnit 5 structure; imports, Pact JVM consumer/JUnit 5 dependencies, and a Pact specification compatible with your project version must be added. In some versions, annotations/configuration need to follow the specific Pact JVM guide. There is no provider verification step in this class: the test only runs the consumer against the mock.

**Why are all three assertions meaningful?**

1. `assertEquals("SKU-42", view.sku())` verifies the SKU code was not mismapped or lost during conversion.
2. `assertEquals(5, view.availableQuantity())` proves the numeric value from JSON passed through the deserializer and client.
3. `assertTrue(view.canOrder())` proves the consumer combines `available` and `quantity` into the right business decision.

If you write only:

~~~java
assertNotNull(client.lookup("SKU-42"));
~~~

the test could pass even if `availableQuantity` was mapped to `0` and `canOrder=false`. It proves an object exists, but does not prove **which data was read**.

### Difference between asserting real data and asserting mocked data

There is no integration verification value if a test writes:

~~~java
// COUNTEREXAMPLE: sends no HTTP request and does not pass through deserializer.
InventoryDto fake = new InventoryDto("SKU-42", true, 5);
assertEquals(5, fake.quantity());
~~~

This snippet only confirms data that the test itself just constructed. It may serve as a unit test example for a pure transformation, but it is not evidence that `InventoryClient` read an HTTP response properly. To test the consumer contract, `client.lookup(...)` must be executed against the Mock Server.

## 6. Asserting the Out-of-Stock Branch, Not Just the In-Stock Happy Path

A client may work properly when `available=true` yet fail when `available=false`. Therefore, if the consumer uses both branches, define two interactions with different provider states and responses.

~~~java
@Pact(consumer = "order-service", provider = "inventory-service")
RequestResponsePact outOfStockInventory(PactDslWithProvider builder) {
    return builder
        .given("SKU-EMPTY exists with zero units")
        .uponReceiving("a lookup for SKU-EMPTY")
        .method("GET")
        .path("/v1/inventory/SKU-EMPTY")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-EMPTY")
            .booleanValue("available", false)
            .integerType("quantity", 0))
        .toPact();
}

@Test
@PactTestFor(pactMethod = "outOfStockInventory")
void readsOutOfStockStatus(MockServer mockServer) {
    InventoryClient client = new InventoryClient(mockServer.getUrl());

    InventoryView view = client.lookup("SKU-EMPTY");

    assertAll(
        () -> assertEquals("SKU-EMPTY", view.sku()),
        () -> assertEquals(0, view.availableQuantity()),
        () -> assertFalse(view.canOrder())
    );
}
~~~

The `@Pact` and test method above belong to the **same test class with the Pact extension** as in the previous section. The goal is not to inflate the number of interactions at all costs, but to protect **both handling branches that the consumer actually uses**.

A subtle bug is writing:

~~~java
boolean canOrder = dto.quantity() >= 0; // WRONG: 0 can still place an order.
~~~

The test for an in-stock SKU (`5`) still passes, whereas the test for an out-of-stock SKU (`0`) fails at `assertFalse(view.canOrder())`. This is the benefit of asserting on **the result interpreted by the consumer**, not just on the `200` status of the response.

### A case to consider: inconsistent data

Suppose the provider returns `{"available":true,"quantity":0}`. How should the consumer handle it? It could reject ordering as the illustrative client does (since quantity is not positive), report inconsistent data, or apply another rule. The decision belongs to the business contract between the two teams. Do not assume Pact will automatically detect this contradiction when matchers only check data types.

If the system commits to `available=true` if and only if `quantity>0`, provider-side business tests are needed to protect that relationship; consumer tests should also define safe behavior when receiving an unexpected combination.

## 7. Asserting Parsed Data, Not Just Status and Raw Response

Three testing styles are often conflated:

~~~java
// (A) Assert only the HTTP response status.
assertEquals(200, rawResponse.statusCode());

// (B) Assert only the sample body declared in the test.
assertTrue(expectedJson.contains("\"quantity\": 5"));

// (C) Assert values actually returned by client code.
InventoryView view = client.lookup("SKU-42");
assertEquals(5, view.availableQuantity());
assertTrue(view.canOrder());
~~~

Case (A) does not guarantee JSON was decoded; (B) does not even need to run the client and may just check a literal written by the test itself. Case (C) traverses the real processing path and gives the exact signal this lesson aims for.

That **does not mean** you always have to assert every DTO field. Only assert the fields the consumer uses or needs to uphold a rule at the boundary.

| Field in response | Does consumer use it? | Appropriate assertion |
|---|---|---|
| `sku` | Yes, to know which SKU the result corresponds to | Check exact SKU or required format |
| `quantity` | Yes, to decide orderable quantity | Check read value and handling branch |
| `available` | Yes, controls orderability state | Check corresponding `canOrder` behavior |
| `requestId` | Only forwarded to logs | Can check non-empty/format if actually used |
| `internalWarehouseRowId` | No | No need to put in contract or assert |

**Minimal but targeted:** one strong assertion on consumption behavior is worth more than many assertions on fields that do not affect the application.

## 8. Data-Mapping Bugs: Mistakes That Assertions Must Catch

### 8.1. Field renamed in JSON while client still reads old name

Suppose the provider returns:

~~~json
{
  "sku": "SKU-42",
  "inStock": true,
  "quantity": 5
}
~~~

While the DTO still declares `available`. If the client has no mapping for `inStock`, `available` may become `null`; the illustrative client will report missing data. If a primitive boolean is used, this field could be read as `false`, causing the consumer to reject orders even though the provider reported stock available.

A test asserting `canOrder=true` on a response with field `available` protects client code when the **client refactors its DTO**. Provider verification based on the contract containing `available` detects when the **provider changes its schema**. Both sides play distinct roles and cannot replace each other.

### 8.2. JSON number value read as string

~~~json
{"quantity": "5"}
~~~

This differs in type from `{"quantity": 5}`. Some mappers may coerce numeric strings into integers depending on configuration; do not take successful parsing as proof that the contract type is still right. Pact matchers on the provider side must protect the agreed data types. Consumer assertions must protect **the values the code uses**, and validation/serialization tests can protect strict parsing rules if the application requires them.

### 8.3. `null`, missing field, and value 0

~~~json
{"sku": "SKU-42", "available": true, "quantity": 0}
~~~

~~~json
{"sku": "SKU-42", "available": true, "quantity": null}
~~~

~~~json
{"sku": "SKU-42", "available": true}
~~~

These three responses do not share the same meaning. A quantity of `0` may be valid empty stock; `null` and missing fields may be data errors if the contract requires the field. Using wrapper DTOs and explicit validation prevents the consumer from silently turning an error scenario into `quantity=0`.

Additional client tests can feed missing/null responses into mocks/component tests to confirm safe behavior, but do not arbitrarily create Pact interactions that do not represent agreements the provider committed to.

## 9. Asserting Empty Lists and Nested Structures

Not only flat single DTOs need to be read properly. For APIs returning collections, the consumer must distinguish an empty array from an unparsed list:

~~~http
GET /v1/inventory?warehouse=WH-EMPTY HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [],
  "total": 0
}
~~~

Suppose the client returns:

~~~java
record InventoryList(List<InventoryView> items, int total) {}
~~~

The test must assert **the actual object read by the client**:

~~~java
InventoryList list = client.listByWarehouse("WH-EMPTY");

assertAll(
    () -> assertNotNull(list.items()),
    () -> assertTrue(list.items().isEmpty()),
    () -> assertEquals(0, list.total())
);
~~~

`client.listByWarehouse(...)` is a **hypothetical additional method** that needs to be implemented and invoked via a corresponding Pact interaction; the snippet above illustrates the assertions, not complete code runnable with the `InventoryClient` that only has `lookup()` in section 3.

For lists with items, assert the elements the consumer needs:

~~~java
InventoryList list = client.listByWarehouse("WH-HN");

assertEquals(1, list.items().size());
InventoryView first = list.items().get(0);
assertEquals("SKU-42", first.sku());
assertEquals(5, first.availableQuantity());
~~~

If element ordering is **not** guaranteed by the API and the consumer does not rely on order either, avoid writing assertions like “the first element must be SKU-42”. Replace that with lookup by SKU or set-based comparisons. If order is a business commitment, describe and test it explicitly.

### For nested objects

Suppose the response contains `warehouse.id` and `inventory.quantity`. Assertions should traverse the nested DTOs or the domain model converted by the client. Checking only whether the raw JSON string contains `"quantity"` does not prove the client read the relationship between warehouse and quantity correctly; the field might reside in another branch or have the wrong type.

## 10. Testing Errors Meaningful to the Consumer

Clients do not only read `2xx` responses. If the system must distinguish `SKU_NOT_FOUND`, `INSUFFICIENT_STOCK`, or another error, the test must check **how the client converts the error response into a result understood by the calling layer**.

Example agreement for a non-existent SKU:

~~~http
GET /v1/inventory/UNKNOWN HTTP/1.1
Accept: application/json

HTTP/1.1 404 Not Found
Content-Type: application/json

{
  "code": "SKU_NOT_FOUND",
  "message": "SKU does not exist"
}
~~~

With Spring `RestClient.retrieve()`, unless custom handling is configured, `4xx/5xx` statuses typically throw exceptions. The consumer may choose to:

- Translate `404 + SKU_NOT_FOUND` into a domain `NotFound` result.
- Throw a specialized exception containing the error code for the business layer to handle.
- Use a general result type with success/error branches.

Whichever option is chosen must have corresponding assertions. An assertion pattern for a **hypothetical client API** `lookupOutcome()`:

~~~java
// Suppose lookupOutcome() returns a sealed/domain result instead of throwing.
InventoryOutcome outcome = client.lookupOutcome("UNKNOWN");

assertInstanceOf(InventoryOutcome.NotFound.class, outcome);
InventoryOutcome.NotFound missing =
    (InventoryOutcome.NotFound) outcome;
assertEquals("SKU_NOT_FOUND", missing.errorCode());
~~~

This snippet **does not directly use `InventoryClient.lookup()` from section 3**; it represents a client design option when reading error bodies. To run it, implement `InventoryOutcome`, `lookupOutcome()`, and the corresponding `404` Pact interaction. The aim is to illustrate the right kind of assertion: testing **the consumer's interpreted outcome**, not merely checking that the Mock Server was configured to return `404`.

If the real application chooses to throw exceptions, assert the exact exception type and business details provided by the application. `assertThrows(Exception.class, ...)` is too broad: it can pass even when the client throws a parse error or bad URL error instead of the not-found error the user needs handled.

## 11. Currency and Precision: Assertions Must Match Data Types

Suppose a pricing provider returns:

~~~json
{
  "currency": "USD",
  "unitPrice": "19.99",
  "quantity": 3,
  "subtotal": "59.97"
}
~~~

A Java consumer should handle exact monetary amounts using `BigDecimal` or appropriate minor units; do not use `double` for money calculations requiring decimal precision.

If the client API returns `PriceView` containing `currency()` and `subtotal()` as `BigDecimal`, you can assert:

~~~java
PriceView price = pricingClient.fetchPrice("Q-42");

assertEquals("USD", price.currency());
assertEquals(0, price.subtotal().compareTo(new BigDecimal("59.97")));
~~~

`compareTo() == 0` checks mathematical value; if the consumer needs to preserve the exact two-decimal representation `"59.97"`, also assert string formatting at the appropriate layer. Conversely, `BigDecimal.equals()` distinguishes scale between `19.9` and `19.90`, so choose the comparison matching real requirements.

`pricingClient.fetchPrice(...)` is an illustrative method requiring its own Pact interaction and client implementation. Do not take monetary values from the sample response and recompute them inside the test itself **without calling the client**, as that fails to test the JSON → Java → domain path.

## 12. Assertions and Matchers Have Different Responsibilities

A common misconception is thinking `assertEquals(5, view.availableQuantity())` causes provider verification to check that `quantity` equals 5. In reality, the two mechanisms are independent:

| Mechanism | Where does it run? | Goal |
|---|---|---|
| Pact request matching | Consumer test with Mock Server | Client sends request matching agreement |
| JUnit assertion | Consumer test after client receives sample response | Client reads and processes sample data accurately |
| Pact response matching rules | Provider verification with real provider | Real response satisfies rules in the pact |
| Business provider/unit/component tests | Provider test suite | Formulas and business invariants hold under many conditions |

For example, the Pact declares `integerType("quantity", 5)`. The consumer receives `5` from the mock and JUnit asserts `5`; the real provider may return `4`, and the verifier may still accept it because the matcher only checks integer type. If `quantity=5` is something the provider **must** satisfy in that verification state, declare an exact value constraint using the mechanism appropriate for your Pact DSL version or test that invariant on the provider. Do not mistakenly think consumer assertions are automatically saved as response matching rules in the pact file.

Similarly, Pact may describe `available` as a boolean; a consumer assertion `canOrder=true` from an example with `available=true` only proves that logic branch of the client. It does not by itself prove the provider always computes `available` consistently with `quantity` in every situation.

## 13. Bugs Consumer Tests Can Miss If Assertions Are Weak

| Test being written | Bug that can slip through | Stronger assertion/check |
|---|---|---|
| `assertNotNull(view)` | `quantity` mismapped to 0 | Assert `availableQuantity==5` |
| `assertEquals(200, status)` | Client does not parse JSON or maps wrong fields | Call real client and assert domain fields |
| `assertTrue(responseBody.contains("SKU-42"))` | Field in wrong position or code never uses it | Assert `view.sku()` was read accurately |
| `assertNotNull(dto)` with primitive DTO | Missing fields turn into default values | Use wrappers/null checks and assert data |
| Only testing `available=true` | Out-of-stock handling logic is wrong | Add `available=false`, `quantity=0` |
| `assertThrows(Exception.class)` on `404` | Parse error or timeout also passes the test | Assert specific error type/domain status/error code |
| Asserting object built with `new` in test | Never exercises HTTP client | Call client through Pact Mock Server |
| Calling real provider from consumer test | Slow, hard to isolate, unclear which side broke | Replace base URL with Pact Mock Server; verify provider separately |
| Asserting every response field | Brittle when provider adds/changes unused fields | Only protect fields the consumer depends on |
| Asserting only mock values, no provider verification | Provider may not satisfy the pact | Add provider verification and versioned results |

### Beware of overly convenient sample data

If responses always use `quantity=1`, code bugs that accidentally multiply or ignore quantity can be hard to spot. Use samples capable of distinguishing behavior, such as a clear `quantity=5`, `SKU-42`, and an out-of-stock case `quantity=0`. When multiple fields are similar, pick distinct sample values to detect mismapped fields.

However, **sample values are not the end goal**. The goal is verifying the handling branches the consumer needs. There is no need to add dozens of examples just to inflate line count if they traverse the same rule and uncover no new class of bugs.

## 14. Designing Tests So Failures Point Directly to the Cause

A test with good assertions should reveal **which value is wrong and at which layer**. Use `assertAll` with multiple independent assertions, test names stating the scenario clearly, and clearly labeled data.

Examples of readable test names:

~~~text
readsSkuQuantityAndAvailabilityFromInventoryResponse
mapsOutOfStockResponseToCannotOrder
mapsNotFoundErrorCodeToDomainNotFound
readsEmptyCollectionWithoutReturningNull
preservesDecimalAmountAndCurrency
~~~

Practical guidelines:

1. **Arrange:** Pact defines the response and request for a meaningful interaction; sample data clearly exhibits what needs checking.
2. **Act:** call the exact client method used by the application, not the JSON mapper directly if the goal is integration between client and response.
3. **Assert:** verify the DTO/domain result that flowed through the client. Prefer assertions describing behavior rather than merely non-null checks.
4. **Do not share test state:** each interaction is self-contained; the mock server has a per-test lifecycle; do not rely on test execution order.
5. **Do not hit real networks:** consumer Pact tests run against mocks; the provider verification environment is a separate step.
6. **Do not mask errors:** avoid catching all exceptions and returning default values that make tests pass falsely.

A test turning red because of a method/path mismatch differs from one turning red because the body decoded quantity as 0. Keeping assertion messages clear helps the team distinguish request contract bugs, client mapping bugs, and business handling bugs.

## 15. When to Supplement with Unit and Component Tests Outside Pact?

Not every client branch needs a Pact interaction:

- **Consumer Pact test:** protects interface examples actually used and verifies the real client reads meaningful responses.
- **Unit tests of mapper/domain logic:** verify many data combinations and invariants without HTTP; e.g., `available=true, quantity=0` must be handled safely.
- **Client component tests:** check timeouts, retries, error handling, strict JSON mapping, and malformed response scenarios if needed; not every network glitch has an HTTP response in a pact.
- **Provider verification:** proves a specific provider version returns responses conforming to published matchers/interactions.
- **End-to-end tests:** verify a few real business flows across multiple services, including constraints not described by pacts.

If the consumer must handle an error response per agreement (such as `404 SKU_NOT_FOUND`), there should be a corresponding Pact interaction and assertion on the domain result. If you want to test an invalid JSON body from a rare network glitch or corrupted data, use dedicated client tests. Do not turn Pact into a random fuzzer for every abnormal edge case.

## 16. Connecting to Provider Verification, Pact Broker, and CI/CD

After the consumer Pact test asserts that the client reads data properly, tooling generates the pact file describing interactions. The pact file can be shared directly or published to Pact Broker with consumer version/branch.

The provider runs verification against the real Spring application, sets up the corresponding provider states, compares responses against the pact's matching rules, and publishes results if using a Broker. The final evidence for a deployment change includes:

~~~mermaid
flowchart TD
    A["Consumer code + Pact Mock Server"] --> B{"Request matches and JUnit assertions pass?"}
    B -->|No| C["Fix request/deserialization/domain handling"]
    B -->|Yes| D["Generate and publish pact with consumer version"]
    D --> E["Provider prepares state and runs verification"]
    E --> F{"Real response satisfies pact?"}
    F -->|No| G["Report mismatch per interaction"]
    F -->|Yes| H["Publish provider verification version/result"]
    H --> I["CI checks compatibility of relevant versions"]
    I --> J["Make release decision per policy"]
~~~

### Example of a breaking change

If the provider renames `available` to `inStock` in the response while the consumer still uses `available`, the consumer Pact test **may still stay green** because the Mock Server returns the old response per the pact. Provider verification will catch it if the pact still requires `available` as agreed. Conversely, if the consumer refactors the client and loses the `quantity` mapping while the pact/mock still returns `quantity=5`, **consumer-side JUnit assertions** will catch the bug.

That is why both are needed: **consumer assertions** protect the client's data-reading path; **provider verification** protects the real provider's ability to fulfill the consumer-published contract. Pact Broker tracks that compatibility relationship across versions and supports evaluating `can-i-deploy` when verification/deployment records are complete.

### With Spring Cloud Contract

If a project uses Spring Cloud Contract instead of Pact, the provider can publish stubs from the contract DSL. The consumer still needs tests calling the real HTTP client against the stub and asserting the received data or domain outcome; the provider runs tests generated from the contract. **The nature of assertions does not change with the mock/stub tool.** Never conclude the client parses properly just because a stub artifact built successfully.

## 17. Self-Practice Exercise

Suppose `order-service` receives the following hypothetical response from `inventory-service`:

~~~json
{
  "sku": "SKU-91",
  "available": true,
  "quantity": 7,
  "warehouse": {
    "id": "WH-HN",
    "region": "north"
  }
}
~~~

Business requirement: `order-service` allows ordering quantity `3` when `available=true` and `quantity>=3`, saving `warehouse.id` to select the fulfillment warehouse. The consumer **does not use** `warehouse.region`.

Design:

1. A Pact interaction with a request querying `SKU-91` and an appropriate sample response.
2. Java DTOs with appropriate types for `quantity`, `available`, and the `warehouse` object.
3. A client method executing HTTP and returning a domain result containing `canReserve`, `availableQuantity`, and `warehouseId`.
4. Four assertions proving the client read `sku`, `quantity`, `warehouse.id`, and made the right reservation decision.
5. An interaction/experiment with `quantity=2` or `available=false` and asserting `canReserve=false`.
6. One breaking provider change that provider verification will catch, and one client refactor bug that consumer JUnit assertions will catch.

**Expected assertion hint for the domain outcome:**

~~~java
ReservationDecision decision = client.checkReservation("SKU-91", 3);

assertAll(
    () -> assertEquals("SKU-91", decision.sku()),
    () -> assertEquals(7, decision.availableQuantity()),
    () -> assertEquals("WH-HN", decision.warehouseId()),
    () -> assertTrue(decision.canReserve())
);
~~~

`ReservationDecision` and `checkReservation()` are components learners need to design themselves. The exercise succeeds when the test calls the real client against the Pact mock and assertions verify data **that flowed through** HTTP/JSON mapping rather than test-constructed data.

## 18. Checklist and Summary

Before considering a consumer Pact test complete, review:

- [ ] The Pact interaction describes a request/response the consumer genuinely uses.
- [ ] The test actually calls the application's HTTP client using the Pact Mock Server URL.
- [ ] Response data flows through the deserializer/mapper used in the application.
- [ ] Assertions verify meaningful fields, not just `not null` or `HTTP 200`.
- [ ] Assertions verify business outcomes if the client transforms DTOs into domain models.
- [ ] Separate interactions exist for distinct branches the consumer differentiates, e.g., out-of-stock vs. in-stock.
- [ ] Missing/null required fields do not silently turn into valid defaults.
- [ ] Error response tests check the exact error type or error code, not catching all exceptions.
- [ ] Mock example values are not confused with matching rules used in provider verification.
- [ ] Tests are repeatable without a real provider or production data.
- [ ] Pact files and provider verification results are managed with proper versions when integrated into CI/CD.

**Core takeaway:** a Pact consumer test is valuable when it verifies both things: that the client **sent the right request** and that the client **read, transformed, and used the response properly**. The Mock Server supplies contracted responses; JUnit assertions prove meaningful data passed through the client; provider verification confirms the real provider satisfies that contract. Clearly separating these three responsibilities catches JSON mapping errors, wrong business branches, and integration-breaking changes early, rather than having a “green” test on mocked data alone.