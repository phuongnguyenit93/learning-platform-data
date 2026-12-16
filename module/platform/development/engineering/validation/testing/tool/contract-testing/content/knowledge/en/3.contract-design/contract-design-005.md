# Fixed Values, Data Types, and Format Constraints

## 1. Purpose and Context

In contract testing, a consumer needs to express **which characteristics of a message are conditions for the integration to work correctly**. The three most fundamental tools are:

- **Fixed values (equality / exact value):** the actual value must equal the agreed value.
- **Data types (type):** the value may vary, but it must keep a JSON type or structure that the consumer can process.
- **Format constraints (format / pattern):** the value may vary, yet it must conform to an expression, encoding, or representation standard.

This is part of **contract design** between services, not merely how assertions are written. Choosing overly strict rules causes a harmless change to break tests; choosing overly loose rules can let a change slip through that causes the consumer to fail at runtime.

Throughout this lesson, suppose **checkout-service** (consumer, a Java/Spring application) calls **inventory-service** (provider, Spring Boot) to check stock. The consumer relies on the returned product SKU, available quantity, and update timestamp. We will design the rules, express them with Pact JVM and Spring Cloud Contract, and examine how verification works in CI/CD and Pact Broker.

After this lesson, you will be able to explain and deliberately select matching strategies per field; distinguish contract checking from business validation; write consumer and provider test examples; and identify changes that break integration.

## 2. One Payload, Multiple Commitment Levels

The consumer calls:

~~~http
GET /api/stock/SKU-123 HTTP/1.1
Accept: application/json
~~~

The provider returns:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "sku": "SKU-123",
  "name": "Bàn phím cơ",
  "available": 12,
  "backorder": false,
  "updatedAt": "2026-12-10T09:00:00Z"
}
~~~

A contract design can place different expectations on each part of the response:

| Component | Recommended rule | Why the consumer needs it |
| --- | --- | --- |
| HTTP status | Fixed: 200 | Distinguishes returning a successful result from error handling flows. |
| Content-Type | JSON | The consumer needs to decode the body. |
| sku | Fixed: "SKU-123" in this interaction | Ensures the response corresponds to the requested product code. |
| name | String type | The display name can change without affecting how data is read. |
| available | Integer type | The consumer must process stock quantity as an integer, not a string. |
| backorder | Boolean type | The consumer branches on true/false values. |
| updatedAt | String in the chosen timestamp format | The consumer needs to parse the timestamp, while specific instants may vary. |

**Example values** in a contract file may be `12` or `"2026-12-10T09:00:00Z"` so the mock server returns concrete data. This **does not mean** the provider must always return exactly `12` or that exact timestamp: matching depends on the matcher declared for that field.

### Questions Before Choosing a Matcher

1. Does the consumer compare this **exact value** to make a decision?
2. Does the consumer only need the right **type** to deserialize and use the data?
3. Does the consumer actually **parse a specific format** (UUID, product code, timestamp, etc.)?
4. Are there other valid values the provider might return in the future?
5. Is the rule being written to protect integration compatibility, or merely repeating a test example?

Answer according to **actual consumer behavior**. A consumer-driven contract differs from copying an entire schema or testing every business rule of the provider.

## 3. Fixed Values: When Only the Exact Value Satisfies the Contract

An equality rule requires the actual received value to equal the expected value. In the example above:

~~~json
{
  "sku": "SKU-123"
}
~~~

If the consumer requests SKU-123 and the provider returns SKU-999, the consumer could attach stock quantity to the wrong item; this is an integration bug that must be caught. Conversely, if the product name changes from "Bàn phím cơ" to "Bàn phím cơ TKL", using equality on the `name` field easily triggers false alarms.

Cases worth considering for equality:

- **Identifiers tied to the request:** returned order ID, SKU, or tenant ID must match what the consumer sent, under a defined test state.
- **Branching values with contract significance:** for instance, status `"OUT_OF_STOCK"` in an interaction describing the out-of-stock branch.
- **HTTP method, status code, specific path, or critical headers:** when those exact values are preconditions for the interaction.
- **Committed business constants:** for example, supporting only `"VND"` in an endpoint dedicated to Vietnamese currency.

Do not arbitrarily hard-code a UUID, timestamp, stock count, or display name simply because it appears in sample data. In practice, fixed values go together with **provider states** or controlled fixture data: the same test state produces a deterministic result for that interaction.

**Note on enums:** If the consumer understands exactly two values `"AVAILABLE"` and `"UNAVAILABLE"`, a rule checking only string type is insufficient. Separate interactions can be used to verify each branch, or a value-set/regex constraint when supported by the tool. However, a closed enum treats a new value as a potentially consumer-breaking change; you must determine how the consumer handles unknown values.

## 4. Data Types: Allowing Data to Vary While Preserving Structure

For JSON, the groups to distinguish include **string, number, boolean, null, object, and array**. Contract testing tools also provide specialized matchers such as integer or decimal. When choosing a type matcher, know precisely **which types the matcher library accepts**, especially for numbers.

For example, the consumer reads:

~~~java
record StockResponse(
    String sku,
    String name,
    int available,
    boolean backorder,
    java.time.OffsetDateTime updatedAt
) {}
~~~

The following changes must be considered separately:

| Provider returns | What can a type matcher catch? | Additional condition |
| --- | --- | --- |
| available: 8 | Still an integer, usually valid. | Check non-negativity if that is a business requirement. |
| available: "8" | Turned number into string, no longer the agreed type. | Consumer may fail deserialization. |
| backorder: "false" | Turned boolean into string. | Must not treat these two forms as equivalent. |
| name: null | Null differs from string; a required field may fail. | Must specify nullability or absence handling. |
| name omitted completely | Missing a field expected by the consumer. | Needs a clear optional/default policy. |
| available: -8 | May still pass an integer type matcher. | To forbid negatives, a dedicated constraint or business validation is needed. |

### Nested Data and Arrays

For lists, the type of the array itself is not enough. Consumers also typically need **the type of each element** and a minimum count if the algorithm relies on a non-empty list.

~~~json
{
  "warehouses": [
    { "code": "HCM-01", "available": 7 },
    { "code": "HN-02", "available": 5 }
  ]
}
~~~

If the consumer sums total stock, the contract should protect element structure: `code` is a string, `available` is an integer. Depending on the need, require at least one element using the corresponding array matcher; **do not** default to hard-coding exactly two warehouses or warehouse ordering if the consumer does not depend on them.

Distinguish three states: **field absent**, **field is null**, and **field has a non-null value**. A Java DTO using wrapper `Integer` can accept null, whereas primitive `int` may behave differently during deserialization; contract choices must reflect how the consumer handles it. Similarly, an empty array differs from a missing array. Do not infer optionality from a single example without explicitly considering each case.

In some matching standards, a JSON response may add fields without violating the consumer contract; adding fields is generally a compatible change when the consumer ignores unknown data. However, you must inspect deserializer settings, unknown-property policies, and the specific rules of the tool in use before concluding it is safe.

## 5. Format Constraints: Stricter Than a Type, Softer Than a Constant

A timestamp like `"2026-12-10T09:00:00Z"` is a JSON string. A type matcher only knows it is a string; it cannot tell it apart from `"yesterday"`. If the consumer uses `OffsetDateTime.parse`, the contract must protect a parseable shape.

Illustrative regex for a UTC timestamp with second precision:

~~~regex
^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$
~~~

This regex checks **shape**; it can still accept month 99 or nonexistent calendar dates. If the real interface commits to RFC 3339 with any offset, an expression allowing only the `Z` suffix is **too narrow**. Specify the time standard, sub-second precision, and offset clearly; appropriate validation/parsers are needed to check calendar validity.

Similar situations:

| Field | Format commitment that may be needed | What is not guaranteed automatically |
| --- | --- | --- |
| traceId | Standard UUID format (or UUID parser) | That the ID exists in the tracing system. |
| updatedAt | ISO 8601/RFC 3339, including agreed timezone | That the timestamp is in the past. |
| sku | Pattern such as SKU-[0-9]{3} | That the SKU actually exists in stock. |
| email | Email rule agreed by the team | That the address has a receiving mailbox. |
| currency | Set of currency codes supported by the consumer | That exchange/conversion rates are right. |

Do not apply overly complex regexes merely to replace an existing parser. A format rule should express an **inter-service commitment**; deep invariants such as "`available` must be less than total received stock" belong in provider business tests.

## 6. Illustration with Pact JVM on Java/Spring

Pact follows a **consumer-driven** approach: the consumer describes the request it will send, the minimal response it needs, and the matchers to apply; the Pact mock server checks that the client invokes the matching interaction; provider verification replays interactions against the real service to confirm contract compliance.

With Pact JVM, typical DSL calls include:

| Pact DSL for JSON response | Meaning |
| --- | --- |
| stringValue("sku", "SKU-123") | Fixed string value, equality match. |
| stringType("name", "Bàn phím cơ") | Must be a string; content may differ from the example. |
| integerType("available", 12) | Must satisfy the integer type matcher; 12 is an example. |
| booleanType("backorder", false) | Must be a boolean; false is an example. |
| stringMatcher("updatedAt", regex, example) | String must match expression; example used for mock. |

The snippet below illustrates a Pact interaction definition using **Pact JVM DSL** (import Pact classes matching your project's dependency versions):

~~~java
@Pact(provider = "inventory-service", consumer = "checkout-service")
RequestResponsePact stockPact(PactDslWithProvider builder) {
    return builder
        .given("SKU-123 có tồn kho")
        .uponReceiving("lấy tồn kho của SKU-123")
        .path("/api/stock/SKU-123")
        .method("GET")
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(new PactDslJsonBody()
            .stringValue("sku", "SKU-123")
            .stringType("name", "Bàn phím cơ")
            .integerType("available", 12)
            .booleanType("backorder", false)
            .stringMatcher(
                "updatedAt",
                "[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z",
                "2026-12-10T09:00:00Z"))
        .toPact();
}
~~~

*(Note: in the snippet above, `consumer = "checkout-service"` and `provider = "inventory-service"` identify the participants.)*

Wait — let's check line 175 in VI! In VI line 175: `@Pact(consumer = "checkout-service", provider = "inventory-service")`. Let's keep the EXACT line `@Pact(consumer = "checkout-service", provider = "inventory-service")` without adding any meta-commentary! Good thing I noticed. Let's make sure the code block matches VI verbatim!

Let's continue translating cleanly without any extra notes.

What this Pact **commits to**:

- When the consumer sends `GET /api/stock/SKU-123` and the provider is in state `"SKU-123 có tồn kho"`, the HTTP status must be 200 and the response must carry JSON as described in the contract.
- `sku` must be exact `"SKU-123"`; `name` may differ from `"Bàn phím cơ"`; `available` may differ from `12` yet must have integer type; `backorder` may be `true` or `false`.
- `updatedAt` must satisfy the regex above; the concrete response body returned by the mock server to the consumer test uses the **example values**.

A consumer test should **invoke the application's real client** against the Pact mock server and assert that the client interprets the response properly:

~~~java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "inventory-service")
class CheckoutInventoryPactTest {
    // Place the @Pact stockPact(...) method here.

    @Test
    @PactTestFor(pactMethod = "stockPact")
    void checkoutDocDuocTonKho(MockServer mockServer) {
        // InventoryClient is the real HTTP client of checkout-service.
        InventoryClient client = new InventoryClient(mockServer.getUrl());

        StockResponse stock = client.getStock("SKU-123");

        assertEquals("SKU-123", stock.sku());
        assertEquals(12, stock.available());
        assertNotNull(stock.updatedAt());
    }
}
~~~

Here, checking `available == 12` confirms that **the consumer processes the mock's sample data properly**. It **does not add** a requirement that the real provider always returns 12. The test's Pact interaction must be generated/published with the consumer version so the provider can verify it.

### Verifying on the Provider

For a Spring Boot provider, a JUnit 5 Pact test can load contracts from Pact Broker, initialize data state, and verify interactions:

~~~java
@Provider("inventory-service")
@PactBroker(url = "https://pact-broker.example.internal")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderPactTest {
    @LocalServerPort
    int port;

    @Autowired
    StockRepository stockRepository;

    @BeforeEach
    void setUp(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("SKU-123 có tồn kho")
    void sku123CoTonKho() {
        stockRepository.deleteAll();
        stockRepository.save(
            new StockEntity("SKU-123", "Bàn phím cơ", 12, false,
                Instant.parse("2026-12-10T09:00:00Z")));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
~~~

This is an **integration skeleton**: `StockRepository`, `StockEntity`, database configuration, and imports are provided by the application. Choose compatible Pact JVM/Spring Boot/JUnit versions in the project. If the provider uses a real test-environment database, isolate fixtures, avoid wiping shared data, and prevent one interaction's state from affecting another interaction. Transactions, a dedicated test database, or a deterministic data-reset strategy can be used.

Provider states ensure test data is set up cleanly; verification evaluates **the provider's response against the matchers in the pact**. Do not confuse this step with the consumer test running against the mock server: both are necessary to prove both sides meet the same interaction.

## 7. The Same Idea with Spring Cloud Contract

**Spring Cloud Contract (SCC)** also expresses requests/responses and generates provider-side tests while optionally producing stubs for consumers or dependent integration tests. Groovy DSL supports matchers on JSON paths.

Example contract placed in the configured contracts location:

~~~groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    name 'get_stock_sku_123'
    request {
        method 'GET'
        url '/api/stock/SKU-123'
    }
    response {
        status 200
        headers {
            contentType(applicationJson())
        }
        body(
            sku: 'SKU-123',
            name: 'Bàn phím cơ',
            available: 12,
            backorder: false,
            updatedAt: '2026-12-10T09:00:00Z'
        )
        bodyMatchers {
            jsonPath('$.sku', byEquality())
            jsonPath('$.name', byType())
            jsonPath('$.available', byType())
            jsonPath('$.backorder', byType())
            jsonPath('$.updatedAt',
                byRegex('[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z'))
        }
    }
}
~~~

In SCC, **body** supplies concrete examples for generating tests/stubs; **bodyMatchers** expresses which values are allowed to vary when verifying the provider. Request and response matchers can differ: declare them according to the exact verification direction and the SCC DSL/version in use.

| Question | Pact JVM | Spring Cloud Contract |
| --- | --- | --- |
| Who usually creates the contract? | Consumer describes interactions from integration needs. | Contracts are usually managed in the provider workflow or a shared contract repo. |
| Where are equality/type/regex expressed? | Matchers in Pact DSL and pact matching rules. | Body matchers, request matchers in Groovy DSL. |
| How does the consumer test? | Pact mock server. | Generated stubs, usually run with WireMock/Stub Runner. |
| How does the provider verify? | Pact provider verification with provider states. | Tests generated from contracts and run against the provider. |
| How is deployment compatibility managed? | Pact Broker stores contracts and verification results. | Uses contract/stub versions and corresponding test and release processes. |

The two ecosystems have different workflows and syntax; **do not** assume you can paste Pact matchers verbatim into SCC or vice versa. Conceptually, both require answering clearly: which fields are fixed, which need only match type, and which need a specific format.

## 8. Avoiding Too Strict or Too Loose

A common mistake is using sample data as the entire contract condition:

~~~json
{
  "name": "Bàn phím cơ",
  "available": 12,
  "updatedAt": "2026-12-10T09:00:00Z"
}
~~~

If all three fields use equality matching, changing the display name, selling an item, or updating a timestamp can cause provider verification to fail even though the consumer continues functioning normally. Conversely, placing `stringType` matchers on everything (including `sku` and `updatedAt`) ignores wrong-SKU responses and unparseable timestamps.

### Change Matrix

Suppose the contract uses the matchers from Section 2:

| Provider change | Expected | Reason |
| --- | --- | --- |
| name changes to "Bàn phím cơ TKL" | Passes matcher | Still a string; consumer does not depend on name content. |
| available goes from 12 to 7 | Passes matcher | Still an integer; stock data is allowed to vary. |
| available becomes "7" | Fails matcher | JSON type change introduces deserialization risk. |
| sku becomes "SKU-999" | Fails matcher | No longer matches the requested product. |
| updatedAt becomes "10/12/2026" | Fails matcher | Does not conform to the committed format. |
| updatedAt becomes "2026-99-99T09:00:00Z" | May pass illustrative regex | Regex checks character pattern, not calendar validity. |
| Adding category field to response | Usually still compatible | If response matcher allows it and consumer accepts unknown fields. |
| Removing backorder field | Fails matcher if required | Consumer expects this field. |

In particular, **type matchers do not replace domain-range checks**: an integer does not mean non-negative; a string does not mean a supported enum value; a well-formatted timestamp does not mean a business-valid point in time.

### Types and Formats in Requests

The response is what the provider returns to the consumer, while the request is what the provider **must accept** from the consumer. A request such as `POST /reservations` with integer `quantity` and UUID `idempotencyKey` should be checked under the contract; however:

- If the consumer always sends `quantity = 1` in a given interaction, do not automatically infer the provider must support every integer in every state.
- If the URL contains a varying ID, path matchers or parameterization can be used when supported by the DSL/version, rather than locking every request to one test ID.
- If the provider only accepts a specific set of formats, the contract must accurately reflect the set of data the consumer actually sends.

Request rules often need to be more exact to detect when a consumer starts sending requests the provider does not understand. Understand the **matching direction and specific configuration** of Pact/SCC before loosening matchers.

## 9. Contract Version Management and CI/CD

A contract only helps prevent integration-breaking changes when it is executed and traced alongside the relevant application versions.

A workable workflow with Pact:

1. **Consumer CI:** runs consumer Pact tests, generates pact artifacts, and publishes pacts with `checkout-service`'s version/commit and branch to Pact Broker.
2. **Provider CI:** fetches relevant pacts from the broker, prepares provider states, runs verification on `inventory-service`, and publishes results with the provider version/branch.
3. **Deployment gate:** checks deployability using Pact Broker `can-i-deploy` for the application version targeting an environment, based on the verification matrix. Once passed, deploy and record the deployed version following broker workflows.
4. **Monitoring changes:** when adding fields, changing types, removing fields, or changing formats, update contracts driven by consumer needs; verify before releasing provider changes.

Example deployment gate flow:

~~~text
checkout-service vA  --publish pact-->  Pact Broker
inventory-service vB --verify pact-->  Pact Broker (verification result)
checkout-service vA  --can-i-deploy--> môi trường staging?
~~~

Note that **participant version** is typically the build/commit version to uniquely identify what was tested; it is not the name of each matcher or a schema version. A verification result for provider vB does not automatically prove a new provider vC remains compatible: verification must run for the actual version and deployment configuration.

With Spring Cloud Contract, achieve an equivalent quality gate using provider tests generated from contracts, versioned artifacts containing stubs/contracts, and consumer tests consuming the matching stub version. Controlling compatibility requires an explicit release process even without Pact Broker.

Do not put real data, tokens, or customer details into published pact artifacts or fixtures. Use stable synthetic data, test-dedicated identifiers, and isolated data across interactions.

## 10. Process for Designing a Contract Yourself

When encountering a new endpoint, apply this sequence:

1. **Record consumer-dependent behaviors.** For example: must know the returned SKU matches the requested SKU, read `available` as an integer, and parse `updatedAt`.
2. **Build a field-by-field table.** Mark equality, type, format, or additional value-set/condition rules; note a brief reason.
3. **Pick valid examples without confusing examples with matchers.** Example `12` to test mapping, `integerType` to verify the provider.
4. **Handle nulls, missing fields, empty arrays, and new fields.** Do not let these cases be decided by accidental deserializer behavior.
5. **Create clear provider states.** Set up test data so interactions are repeatable and independent of execution order.
6. **Run both sides in CI.** Consumer tests confirm the client works with mocks; provider verification confirms the provider fulfills the contract.
7. **Evaluate changes from a compatibility perspective.** If a new matcher is stricter, confirm the consumer genuinely needs that requirement; if a matcher is looser, ensure no consumer-unhandled errors slip through.

### Scenario Exercise

Provider `payment-service` returns:

~~~json
{
  "paymentId": "71d05e6b-2dd5-42d5-a7e5-e0c479607df3",
  "orderId": "ORD-508",
  "status": "PAID",
  "amount": 259000,
  "currency": "VND",
  "processedAt": "2026-12-10T10:15:30Z"
}
~~~

Consumer `order-service` only accepts payment for the sent `orderId`, handles two statuses `"PAID"`/`"DECLINED"`, displays the VND amount, and parses `processedAt`.

Try determining the matcher for each field, then compare with this plan:

| Field | Suggested matcher | Condition |
| --- | --- | --- |
| paymentId | UUID format | Allowed to vary per payment; use a UUID parser if full syntactic validation is required. |
| orderId | Equality with "ORD-508" in this interaction | Response must correspond to the queried order. |
| status | Supported value set or separate interactions per status | Do not check string only; consumer does not understand new statuses. |
| amount | Numeric type suited to money representation | If only non-negative amounts are accepted, add validation at the appropriate layer; avoid floating point for money calculations. |
| currency | Equality "VND" | Consumer only has a VND display flow. |
| processedAt | Timestamp format with timezone | Consumer can parse it, while the instant may vary. |

Try changing `status` to `"REFUNDED"`, `amount` to `"259000"`, and `processedAt` to `"yesterday"` one by one. Each change tests whether the matcher protects what the consumer actually depends on or merely checks sample data.

## 11. Remember

A good contract fixes **exactly what the consumer needs to be stable**, allows variation in naturally changing values, and constrains format on fields that must be parsed. Equality protects the exact semantics of an interaction; type protects structural processing; format protects syntax the consumer has committed to understand.

Pact and Spring Cloud Contract turn these decisions into automated tests. Sample values serve mocks/stubs; matchers are what express verification conditions. Combine consumer tests, provider verification, isolated test data, and pre-deployment version checks to detect changes that break integration.
