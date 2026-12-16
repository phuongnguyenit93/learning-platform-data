# Passing Parameters to Provider States

## 1. The problem: one provider state, many concrete datasets

In contract testing with Pact, the consumer describes the request it sends and the response it needs to read. When provider verification runs, the provider must have **the right data in place before the request executes**. Pact calls this precondition the *provider state*.

For example, `order-service` calls `inventory-service` to check stock:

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

A state could be named `"inventory record exists"`. Yet this name does not clarify **which SKU**, **what quantity**, or **which business case**. If every dataset required a new name such as `"SKU-42 exists with five items"` and `"SKU-91 exists with seven items"`, the provider team would quickly accumulate many nearly identical handlers.

Pact allows attaching **parameters to a provider state**. A state can be described by a stable name together with a parameter map:

~~~json
{
  "name": "inventory record exists",
  "params": {
    "sku": "SKU-42",
    "quantity": 5
  }
}
~~~

The provider receives these parameters to create the exact fixture. For another interaction, the consumer can use the same state name and pass `{"sku":"SKU-91","quantity":7}` without creating a brand-new handler differing only in values.

In the **Provider States** chapter of module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, the goal of this lesson is to understand how parameters flow from the Pact JVM consumer DSL through the Pact file to provider-state handlers in Java/Spring; control data types; keep states isolated and repeatable; and ensure provider verification, Pact Broker, and CI/CD accurately reflect the build under test. These are **parameters for a test condition**, not a new communication channel between two services.

After this lesson, you will be able to:

1. Distinguish provider state name, provider-state parameters, HTTP path/query/body, and sample response values.
2. Declare a parameterized state in a Pact consumer interaction.
3. Read the `providerStates[].params` structure and implement a `@State` handler accepting `Map<String, Object>`.
4. Validate parameter types and bounds before constructing fixtures, avoiding unsafe casts.
5. Keep states and sample requests/responses consistent so tests can rerun or reorder safely.
6. Diagnose errors caused by wrong parameters, wrong fixtures, wrong requests, or wrong matching rules during verification.

## 2. Where do provider state parameters flow?

The starting point is the **consumer test**. The consumer defines an interaction and passes state parameters via the Pact DSL. When the consumer test succeeds, the Pact file stores the state name and parameters. During **provider verification**, Pact JVM locates the handler with the matching name, passes the parameters to the handler, and sends the sample HTTP request to the real provider.

~~~mermaid
flowchart TD
    A["Consumer Pact DSL: given(state, params)"] --> B["Consumer test with Pact Mock Server"]
    B --> C["Pact file: providerStates + params"]
    C --> D["Provider verifier reads pact file/Broker"]
    D --> E["Select interaction and provider state"]
    E --> F["@State handler receives Map params"]
    F --> G["Validate params, prepare fixture"]
    G --> H["Send sample request to Spring provider"]
    H --> I["Verify response against pact"]
    I --> J["Record verification result"]
~~~

Core characteristics:

- The consumer **declares the data needed**, without directly accessing the provider's database.
- Pact Mock Server only simulates responses during consumer tests; it **does not invoke the provider's `@State` handler**.
- `params` are stored as interaction metadata and do not automatically become HTTP headers, query strings, or request bodies.
- Provider verification must run against the right **provider version**, right **provider-state handler**, and right **test database**.
- When using Pact Broker, Pact files and verification results are tagged with versions; the Broker does not automatically build fixtures from `params`.

In short: **the state name specifies what kind of scenario is needed; state params specify the concrete data for that scenario**.

## 3. Distinguishing four commonly confused values

Suppose the sample request is `GET /v1/inventory/SKU-42`:

| Value | Where does it appear? | Who uses it? | Purpose |
|---|---|---|---|
| `"inventory record exists"` | `providerStates[].name` | Pact provider verifier | Locate the state-setup handler |
| `sku="SKU-42"`, `quantity=5` | `providerStates[].params` | Provider-state handler | Build test fixture |
| `/v1/inventory/SKU-42` | `request.path` | HTTP client and provider controller | Describe the actual request |
| `sku="SKU-42"`, `quantity=5` | `response.body` | Consumer client and provider verifier | Returned data and expectation |

Having `SKU-42` in two places **does not mean Pact synchronizes them automatically**. If the consumer declares state param `sku=SKU-91` while `request.path` remains `SKU-42`, the handler may create `SKU-91` in the database while the request for `SKU-42` returns `404`. The test fails because prepared data and request are inconsistent, not necessarily because the controller changed its schema.

Provider-state parameters also differ from Spring `@PathVariable`:

~~~java
@GetMapping("/v1/inventory/{sku}")
InventoryResponse getInventory(@PathVariable String sku) {
    // sku comes from the real HTTP request.
}
~~~

Meanwhile:

~~~java
@State("inventory record exists")
void prepareInventory(Map<String, Object> params) {
    // params come from Pact metadata, solely for test setup.
}
~~~

The two methods trigger at **different stages**. Production clients do not send `providerStates[].params` over HTTP. Calling the provider-state handler does not mean the controller ran; only the subsequent request sent by the verifier passes through the HTTP endpoint.

## 4. Declaring a parameterized provider state in Pact JVM

In Pact JVM versions supporting `given(String, Map)`, the consumer DSL can declare:

~~~java
@Pact(consumer = "order-service", provider = "inventory-service")
RequestResponsePact availableInventory(PactDslWithProvider builder) {
    return builder
        .given(
            "inventory record exists",
            Map.of("sku", "SKU-42", "quantity", 5)
        )
        .uponReceiving("a request for available SKU-42")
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

This is an **illustrative interaction declaration**, which must be placed inside a real Pact consumer test class with the appropriate JUnit extension, imports, and Pact JVM dependencies. API names and capabilities vary across Pact JVM/Pact Specification versions; use compatible dependencies.

Role of each component:

- `given("inventory record exists", ...)` identifies **the condition the provider needs to prepare**; the map attaches data for that condition.
- `uponReceiving(...)` is the interaction description for readable reports.
- `method("GET")` and `path(...)` are the request **the consumer actually needs to send**.
- `willRespondWith()` defines the response the consumer needs to receive.
- `Map.of(...)` creates a Java map that forbids `null` values; if business logic requires representing null in Pact params, design and handle it explicitly according to serialization support.

The Pact consumer test still needs to **call the real HTTP client via Pact Mock Server** and assert the data read by the client. Declaring `given(...)` and a response body without running the client is insufficient to prove the consumer handles the response properly.

### A second interaction reusing the same state name

Suppose `order-service` also looks up `SKU-91`, which has `7` units in stock. Another interaction can use:

~~~java
.given(
    "inventory record exists",
    Map.of("sku", "SKU-91", "quantity", 7)
)
.uponReceiving("a lookup for available SKU-91")
.method("GET")
.path("/v1/inventory/SKU-91")
// ... illustrative response for SKU-91/quantity 7 ...
~~~

Both interactions request the same **type of precondition**, but with different parameter sets. The provider can use **one `@State` handler** to prepare the corresponding data.

This is not a reason to create hundreds of interactions differing only by ID. Add interactions when the consumer has distinct behaviors/branches to protect. State parameters help **reuse setup**, not increase business coverage by themselves.

## 5. How does the Pact file represent state names and parameters?

A simplified excerpt of a Pact file may look like:

~~~json
{
  "consumer": { "name": "order-service" },
  "provider": { "name": "inventory-service" },
  "interactions": [
    {
      "description": "a request for available SKU-42",
      "providerStates": [
        {
          "name": "inventory record exists",
          "params": {
            "sku": "SKU-42",
            "quantity": 5
          }
        }
      ],
      "request": {
        "method": "GET",
        "path": "/v1/inventory/SKU-42"
      },
      "response": {
        "status": 200,
        "body": {
          "sku": "SKU-42",
          "available": true,
          "quantity": 5
        }
      }
    }
  ],
  "metadata": {
    "pactSpecification": { "version": "3.0.0" }
  }
}
~~~

The example illustrates only the **conceptual shape** of a Pact specification supporting parameterized provider states; real artifacts can also contain headers, matching rules, generators, and other metadata. Do not hand-edit Pact JSON to update `params`. When consumer expectations change, update the consumer test and regenerate/publish a new Pact.

Worth noting:

1. `providerStates` is an **array** of state objects; each object has `name` and optionally `params`.
2. JSON number `5` is not the same as JSON string `"5"`; this affects the value type received by the handler.
3. `request.path` remains a separate URI string. `params.sku` does not automatically replace path placeholders.
4. `response.body.quantity` is interface data. `params.quantity` is **setup** data. The two values were chosen consistently in the example, yet there is no automatic mathematical constraint tying them together.

### When are parameters unnecessary?

Not every provider state needs a map. A stable scenario can declare:

~~~java
.given("inventory service is ready")
~~~

The corresponding provider can have:

~~~java
@State("inventory service is ready")
void ready() {
    // Ensure required environment conditions, if any.
}
~~~

Add parameters only when they genuinely help express varying data; do not turn a simple state into a verbose, hard-to-maintain configuration protocol.

## 6. Receiving `Map<String, Object>` in a `@State` handler

On the provider side, Pact JVM/JUnit 5 can pass the parameter map from the Pact to the `@State`-annotated method. For example:

~~~java
@State("inventory record exists")
void inventoryRecordExists(Map<String, Object> params) {
    String sku = requireSku(params.get("sku"));
    int quantity = requireQuantity(params.get("quantity"));

    inventoryFixture.replaceSku(sku, quantity);
}
~~~

Here `inventoryFixture` is a helper written by the provider team, not a built-in Pact class. Its job is to bring the test database into a known state for the SKU being tested.

Remember: `@State("inventory record exists")` is **matched by state name**; the Java parameter name `params` is not an HTTP variable. In Pact JVM, a state setup method can accept the state's data map; support for other parameter forms or returning values from handlers depends on the Pact version in use.

### Validate parameters right at the setup boundary

Do not cast blindly:

~~~java
// AVOID: can throw ClassCastException if JSON number is not an Integer.
int quantity = (Integer) params.get("quantity");
~~~

Pact files are JSON; values can be deserialized into different Java numeric types depending on library/version. In particular, `5` might be represented as a `Number` subtype other than `Integer`.

A safer helper:

~~~java
static String requireSku(Object raw) {
    if (!(raw instanceof String sku) ||
        !sku.matches("^SKU-[0-9]{1,8}$")) {
        throw new IllegalArgumentException(
            "Provider state requires a valid sku"
        );
    }
    return sku;
}

static int requireQuantity(Object raw) {
    if (!(raw instanceof Number number)) {
        throw new IllegalArgumentException(
            "Provider state quantity must be numeric"
        );
    }

    final int quantity;
    try {
        quantity = new BigDecimal(number.toString()).intValueExact();
    } catch (NumberFormatException | ArithmeticException ex) {
        throw new IllegalArgumentException(
            "Provider state quantity must be a whole int", ex
        );
    }

    if (quantity < 0 || quantity > 1_000_000) {
        throw new IllegalArgumentException(
            "Provider state quantity out of range"
        );
    }
    return quantity;
}
~~~

These helpers assume modern Java with pattern matching for `instanceof`, require imports such as `BigDecimal`, and include illustrative business bounds. They are not built-in Pact rules.

**Why use `intValueExact()`?** If a contract author passes `5.5`, calling `number.intValue()` silently truncates the fractional part to `5` without error; the test would prepare unintended data. Exact conversion catches non-integer or out-of-range numbers.

**Do not coerce `"5"` into `5`** if the contract state agreed that `quantity` is a JSON number. Type errors in metadata should fail loudly so the interaction author fixes them, rather than being masked by permissive conversions.

### Missing keys, `null`, and default values

If `params` is missing `sku`, the handler must fail with a clear message. Avoid:

~~~java
String sku = (String) params.getOrDefault("sku", "SKU-DEFAULT");
~~~

This default can cause the test to send `/SKU-42` while the fixture creates `SKU-DEFAULT`, making mismatch investigation harder. For **required** parameters, the best principle is *fail fast*; use explicit defaults only for well-agreed optional parameters.

## 7. A structurally complete Spring Boot provider verification example

Suppose the service has its own repository and an `InventoryFixture` class built by the provider team providing:

- `replaceSku(sku, quantity)`: deletes/writes the exact state of the SKU in the test database.
- `removeSku(sku)`: ensures the SKU does not exist.
- `resetForInteraction()`: cleans up states that could affect the interaction.

Pact JVM/JUnit 5 skeleton:

~~~java
@Provider("inventory-service")
@PactFolder("pacts")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    InventoryFixture inventoryFixture;

    @BeforeEach
    void before(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("inventory record exists")
    void recordExists(Map<String, Object> params) {
        String sku = requireSku(params.get("sku"));
        int quantity = requireQuantity(params.get("quantity"));

        inventoryFixture.resetForInteraction();
        inventoryFixture.replaceSku(sku, quantity);
    }

    @State("inventory record does not exist")
    void recordMissing(Map<String, Object> params) {
        String sku = requireSku(params.get("sku"));

        inventoryFixture.resetForInteraction();
        inventoryFixture.removeSku(sku);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPactInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }

    // requireSku(...) and requireQuantity(...)
    // are the illustrative helpers from the previous section.
}
~~~

This is a **guidance skeleton**, not a pre-built or runnable Java file. Real implementation requires Pact JVM, JUnit 5, Spring Boot dependencies/imports, an `InventoryFixture` capable of writing to the test DB, matching Pact files, JSON/HTTP target configuration, and the helpers presented.

At the responsibility level:

1. `@Provider` matches the provider name with the Pact.
2. `@PactFolder` specifies a local Pact source in the example; switch to a Pact Broker source via corresponding configuration.
3. `@SpringBootTest(RANDOM_PORT)` starts the real HTTP provider on a random port.
4. `@BeforeEach` configures `HttpTestTarget` so the verifier targets the right address.
5. `@State` is invoked by Pact for setup according to the state name; the map delivers parameters of the current interaction.
6. `@TestTemplate` and the extension generate execution runs matching selected interactions.
7. `verifyInteraction()` sends the request and compares the actual response against the Pact.

Note: if the class contains other non-Pact JUnit tests, injecting `PactVerificationContext` into `@BeforeEach` must be designed to match lifecycle constraints; separate the Pact verification class or follow the guidelines of your Pact JVM version.

## 8. One state handler across multiple interactions

Suppose the consumer has three needs:

| Interaction | State name | State params | Request | Expected behavior |
|---|---|---|---|---|
| SKU has 5 units | `inventory record exists` | `sku=SKU-42, quantity=5` | `GET /v1/inventory/SKU-42` | `200`, in stock |
| SKU out of stock | `inventory record exists` | `sku=SKU-EMPTY, quantity=0` | `GET /v1/inventory/SKU-EMPTY` | `200`, out of stock |
| SKU does not exist | `inventory record does not exist` | `sku=UNKNOWN-SKU` | `GET /v1/inventory/UNKNOWN-SKU` | `404`, agreed error code |

The first two states share `recordExists(...)`, yet for `quantity=0`, the provider returns `available=false` per business rules. The third scenario **differs in condition type**, so it uses a different state name, even though it also takes a `sku`.

### Do not abuse booleans to cram every state into one handler

One might try writing:

~~~json
{
  "name": "some inventory condition",
  "params": {
    "sku": "SKU-42",
    "exists": true,
    "active": true,
    "reserved": false,
    "quantity": 5,
    "errorMode": "NONE"
  }
}
~~~

However, a handler packed with flags creates contradictory combinations and is hard to name in business terms. Instead:

- Use **separate state names** for semantically distinct conditions: exists, does not exist, locked, expired.
- Use **params** for varying data within the same condition type: IDs, quantities, specific expiration dates.
- Limit fields to what is truly needed to prepare the fixture, avoiding passing a mirror of the response into the state.

Rule of thumb: reading the state name and params, a newcomer should immediately picture **what situation the provider will be in before the request**.

## 9. Passing multiple parameter types: strings, numbers, booleans, and dates

In a Pact file, params form a JSON object containing JSON-serializable values. Common types:

~~~json
{
  "name": "a promotion exists",
  "params": {
    "code": "SAVE10",
    "discountPercent": 10,
    "active": true,
    "expiresOn": "2027-01-15"
  }
}
~~~

Handler design must respect type semantics:

| Parameter | JSON type | Appropriate reading in Java | Risk |
|---|---|---|---|
| `code` | string | Validate `String`, format, and length | Invalid code or null |
| `discountPercent` | number | `Number` → exact/decimal conversion per domain | Casting to int drops fractional part |
| `active` | boolean | Explicit `Boolean` check | Confusing `"false"` (string) with `false` |
| `expiresOn` | string | Parse `LocalDate` from ISO date | Valid regex yet invalid calendar date |
| `countryCodes` | array | Validate collection and each element | Mixed types, ordering, empty collection |

If the provider uses Spring DTOs, you can map params via a **test-only** helper class, but do not let Jackson deserialize permissively and silently ignore missing required fields. A plain Map with explicit validation is usually easier to troubleshoot.

### Date example in a provider state

~~~java
Object raw = params.get("expiresOn");
if (!(raw instanceof String text)) {
    throw new IllegalArgumentException("expiresOn must be a string");
}
LocalDate expiresOn = LocalDate.parse(text);
~~~

`LocalDate.parse` validates real calendar dates, which a regex like `^[0-9]{4}-[0-9]{2}-[0-9]{2}$` cannot do. For timestamps with timezones, use an appropriate type like `Instant` and standardize on UTC/zone; avoid depending on the local timezone setting of CI machines.

### Never use `toString()` for every parameter

For example:

~~~java
String code = String.valueOf(params.get("code"));
~~~

If the `code` key is missing, this produces the literal string `"null"` and inserts it into the database. Type errors turn into corrupt fixtures. Check types and non-blank constraints before writing.

## 10. How to ensure parameters match the request and response

An interaction is built from three mechanically independent parts:

~~~text
Provider state: sku = SKU-42, quantity = 5
Request:        GET /v1/inventory/SKU-42
Response:       {"sku":"SKU-42","quantity":5}
~~~

Consistency of examples is **the responsibility of the consumer contract author and provider fixture author**. If the state says `quantity=5` while the response expectation says `quantity=8`, the error surfaces as a response mismatch whose root cause is an example-data mismatch in the Pact.

### A useful design convention

When writing a consumer Pact test:

1. Store shared values in **test variables**: `sku`, `quantity`.
2. Use those variables to build **provider-state parameters**, **request example**, and **response example**.
3. Hardcode only constants that are genuinely part of the agreement, such as endpoint paths or error codes.
4. Run the real client against Pact Mock Server and assert the parsed output.

Illustrative intent:

~~~java
String sku = "SKU-42";
int quantity = 5;

// Inside @Pact method, use sku/quantity consistently when declaring:
//  - given("inventory record exists", params)
//  - path("/v1/inventory/" + sku)
//  - response body sku/quantity
~~~

This is advice on **test data consistency**, not a Pact mechanism that automatically substitutes placeholders. If a state generates dynamic IDs, a different mechanism is needed (see next section).

## 11. When IDs are only known after data creation

Consumer tests do not always know ahead of time which ID the provider test will create. For instance, the database generates `orderId`, or data must be fetched from an auxiliary test system. If the request hardcoded `/orders/ORD-42` while the provider handler created `ORD-783`, verification would request a non-existent ID.

There are two approaches:

### Approach A: use deterministic IDs in test fixtures

If the repository/test database permits, use fixed, isolated, safely replaceable illustrative IDs:

~~~text
State: "order exists", params: {"orderId":"ORD-42"}
Fixture: create/replace ORD-42 in test DB
Request: GET /v1/orders/ORD-42
~~~

Benefits: readable, repeatable, minimal configuration. This is usually the best choice for a pilot.

### Approach B: use provider-state generators/injected values

Some Pact Specification and Pact JVM versions support **provider state generators**: the provider-state handler can supply actual values generated during setup so the verifier applies them to parts of the request/expectation configured with matching generators.

Conceptual example:

~~~text
Consumer Pact:
  Provider state "order exists" with required initial data
  Request path uses generator referencing ID returned by state

Provider verification:
  @State handler creates order in test database
  Handler supplies created orderId
  Verifier applies dynamic value per generator
  Sends HTTP request with real orderId
~~~

**Do not equate passing `params` with generators.** Params are inputs to state setup; generators are a separate mechanism for feeding values from state setup into contract-permitted positions of the request or content. Applicability to path, query, header/body and DSL syntax depend on the Pact JVM/Pact Specification version. Use only after confirming version support and genuine need for dynamic data; if fixed IDs suffice, avoid needless workflow complexity.

### When should you avoid random data generation?

Do not let every verification run pick an arbitrary SKU and hope the Pact example matches:

~~~java
// ANTI-PATTERN: hard to reproduce and drifts from request example.
String sku = "SKU-" + UUID.randomUUID();
fixture.create(sku);
~~~

Without an explicit generator/synchronization, the request will still use `SKU-42`. Moreover, random UUIDs/timestamps make logs harder to compare across runs. Prefer deterministic, isolated data.

## 12. How do parameterized provider states need to be isolated?

Note that **parameterized states** do not automatically isolate state. If the same `recordExists(Map)` handler hits a shared DB, invocations can overwrite one another's data:

- Interaction A creates SKU-42, quantity 5.
- Interaction B creates SKU-42, quantity 0.
- Interaction A reruns or runs in parallel and mistakenly reads quantity 0.

### Isolation levels

| Level | Approach | Limitation |
|---|---|---|
| Per-interaction fixture | Setup resets/upserts exact record before request | Must avoid collisions during parallel tests |
| Dedicated test schema/DB | Each suite has isolated data | Extra management/migration overhead |
| Testcontainers | DB container serving test JVM per config | Still must seed/reset data and requires Docker |
| Test transaction | Wrap changes in appropriate transaction | Separate HTTP server thread may not see uncommitted data |
| Run-scoped identifiers | Deterministic ID prefix per test/suite | Must ensure request example and fixture share the ID |

No single technique fits every system. With `@SpringBootTest(webEnvironment=RANDOM_PORT)`, HTTP requests can execute in a different transaction/thread than setup. If the fixture uses an uncommitted transaction, the provider will not see the record the state handler just inserted. Thus, when real HTTP requests are involved, verify **transaction boundaries and data visibility**.

### Setup idempotence

Provider-state handlers must be safe to rerun:

~~~java
@State("inventory record exists")
void setup(Map<String, Object> params) {
    String sku = requireSku(params.get("sku"));
    int quantity = requireQuantity(params.get("quantity"));

    inventoryFixture.replaceSku(sku, quantity);
}
~~~

`replaceSku(...)` should yield the same state each time it is called with the same parameters, rather than adding 5 to existing stock:

~~~java
// AVOID if the test requires quantity to always equal 5:
inventoryFixture.increaseQuantity(sku, quantity);
~~~

If the test runs twice, that code could produce quantity 10. **Setting up state** is different from **executing the business operation under test**.

### Cleanup and parallel tests

If a handler wipes the entire table with `deleteAll()`, two parallel tests can erase each other's data. Consider:

- Running the verifier sequentially when fixtures share a DB.
- Separating test databases/schemas per suite or worker.
- Scoping cleanup strictly to records owned by the interaction.
- Using namespaced test names/IDs when feasible.
- Never relying on invocation order: whichever interaction runs first must yield the same outcome.

Never assume Pact/JUnit always executes all interactions sequentially or in file order. Design independent setup so that changing parallel execution settings never introduces random failures.

## 13. One state with multiple params vs. one interaction with multiple states

These are two distinct concepts:

**One state with multiple parameters:**

~~~json
{
  "providerStates": [
    {
      "name": "customer has an active subscription",
      "params": {
        "customerId": "C-42",
        "tier": "PREMIUM",
        "monthsRemaining": 3
      }
    }
  ]
}
~~~

A single `@State("customer has an active subscription")` handler receives all data for that condition type.

**Multiple states in one interaction:**

~~~json
{
  "providerStates": [
    {
      "name": "customer exists",
      "params": { "customerId": "C-42" }
    },
    {
      "name": "product is available",
      "params": { "sku": "SKU-42" }
    }
  ]
}
~~~

Support for declaring multiple provider states in a single interaction depends on the Pact specification/DSL version; when supported, the verifier may need to run multiple handlers before the request. Avoid designing handlers whose outcomes depend on an **unspecified execution order**. If two states must create linked relational data, establish a clear setup convention or combine them into a self-contained business state when appropriate.

For states requiring the same `customerId`, ensure parameter consistency; if state A creates customer C-42 while state B assigns a product to C-91, the resulting fixture does not match the request. That is a test data bug that Pact will not fix automatically.

## 14. Parameter names are an interface between two teams

Beyond the HTTP contract, state names and parameter names form a **coordination interface between consumer tests and provider tests**:

~~~text
State name: inventory record exists
Required params:
  sku       : string, format SKU-[0-9]{1,8}
  quantity  : integer, 0..1000000
~~~

If the consumer renames `quantity` to `stockCount` in `params` while the provider-state handler still reads `quantity`, the verifier will fail to set up properly. This is a **change to the test data agreement**, even if the HTTP API has not changed.

Follow these steps when changing a parameter schema:

1. Identify Pacts/consumers currently using that state and key.
2. Agree on the new name or add a compatibility transition period in the handler if needed.
3. Update the consumer Pact DSL and provider-state handler alongside version planning.
4. Run verification across relevant Pacts, not only the latest Pact.
5. Remove reading the old key only when no Pact needing it remains under your version selection policy.

Never put sensitive info such as DB passwords, real access tokens, or real personal data into `params`. Pact files may be published to a Broker visible to many team members. State parameters must be **non-sensitive test data**, using clearly synthetic codes.

## 15. Failure scenarios and root-cause diagnosis

| Symptom | Possible cause | Check first |
|---|---|---|
| Handler not found | `@State` name does not match `providerStates[].name` | Compare state name strings in Pact and provider test |
| `params.get("sku")` is null | Consumer omitted key or misspelled it | Inspect `params` JSON in Pact |
| `ClassCastException` | JSON number deserialized as non-`Integer` `Number` | Check actual type and validate instead of hard casting |
| Fixture creates wrong SKU | Param and example request path mismatch | Compare `params.sku` with `request.path` |
| `404` response despite "exists" state | Data uncommitted, deleted accidentally, wrong DB target | Check transaction, fixture, and repository in use |
| Quantity differs from expectation | Setup accumulates or leftover data from prior test | Use deterministic replace/upsert/cleanup |
| Passes alone, fails in suite | State leak, ID collision, or ordering | Isolate data, check parallel execution |
| Verifier reports value error after setup | Actual response violates Pact matcher or wrong state | Read status/header/body diff and verify fixture |
| Zero invocations | Wrong Pact source/consumer selectors | Confirm selected Pact/interaction list |
| Broker misses verification record | Publish unconfigured or wrong version/provider name | Check pipeline publish config and version metadata |

Helpful setup logs should record only non-sensitive data:

~~~text
[pact-state] inventory record exists: sku=SKU-42, quantity=5
[pact-verify] interaction=available inventory, target=http://localhost:<port>
~~~

This is an illustrative log format, not mandatory Pact JVM output. Logs should suffice to distinguish **passed parameters**, **actual fixture setup**, and **request received by provider**. Never print tokens or user info to logs.

### Do not resolve mismatches by tweaking state arbitrarily

If the real provider returns `{"quantity":4}` when the Pact example is `5`, check:

- Was `params.quantity` equal to `5`?
- Did the fixture really create quantity 5 and commit before the HTTP request?
- Does the endpoint apply another business rule (reservation, expiry, available stock) reducing quantity?
- Is the Pact response matcher **exact value** or only **integer type**?

If the matcher checks only integer type, `4` still satisfies the type contract. To verify exact quantity 5 in a specific state, apply appropriate value constraints or add provider-side business tests. Having param equal 5 **does not automatically** force Pact to compare the response body quantity to 5.

## 16. Designing parameterized states for other business examples

### Orders by status

~~~json
{
  "name": "order exists with status",
  "params": {
    "orderId": "ORD-42",
    "status": "PAID"
  }
}
~~~

The handler prepares an order record with `orderId` and status `PAID`. If the consumer tests the `CANCELLED` branch, another interaction can pass `status="CANCELLED"`. When status enums change, adjust domain validation rather than accepting arbitrary strings.

### Payments with monetary amounts

~~~json
{
  "name": "payment exists",
  "params": {
    "paymentId": "PAY-42",
    "amount": "19.99",
    "currency": "USD"
  }
}
~~~

For money, use decimal strings or minor units with explicit currency. The provider handler can parse `amount` via `BigDecimal` and verify currency/scale, avoiding `double` and silent rounding. This matters when provider verification checks exact monetary responses.

### Expiration dates

~~~json
{
  "name": "promotion has expired",
  "params": {
    "code": "SAVE10",
    "expiresOn": "2026-01-15"
  }
}
~~~

If the provider compares the expiration date against **current time**, tests can become sensitive to CI clocks and environments. Fix the clock by injecting a `Clock` into the test application or choosing stable dates/assumptions per business rules. Avoid computing relative random dates in the consumer Pact expecting the provider to share the exact clock.

## 17. Bringing state parameters into CI/CD and Pact Broker

In an independent release workflow, consumer and provider may build at different times:

~~~mermaid
flowchart TD
    A["Consumer defines interaction with state params"] --> B["Pact Mock Server + client test"]
    B --> C["Publish pact with consumer version/branch"]
    C --> D["Provider CI selects relevant pacts from Broker"]
    D --> E["Pact invokes @State(name) with params"]
    E --> F["Build fixture in isolated test DB"]
    F --> G["verifyInteraction against real Spring provider"]
    G --> H{"Response matches contract?"}
    H -->|No| I["Investigate param/fixture/request/matcher"]
    H -->|Yes| J["Publish verification with provider version"]
    J --> K["Evaluate can-i-deploy"]
~~~

Points to watch:

- **Consumer version:** identifies the build carrying the interaction and `params` set.
- **Provider version:** identifies the application build and test handler used during verification.
- **Pact Broker:** stores Pacts and verification results; does not execute `@State` handlers or create provider DBs.
- **Pact selection:** if a handler renamed keys/states, verify Pacts of consumers that still matter; do not fetch only the most recently created Pact.
- **Deployment evidence:** `can-i-deploy` relies on version/verification/deployment records; it does not replace `verifyInteraction()`.
- **Fixture data:** CI environments must be resettable and never touch production. Testcontainers help isolate DBs but do not solve state-setup logic by themselves.

**A passing provider verification does not automatically prove every possible parameter value is valid.** The verifier runs selected interactions with the concrete values in the Pact; it does not fuzz every `quantity` from 0 to one million. For broad domain logic, add parameterized tests or property-based tests on the provider side.

## 18. Practice exercise

`checkout-service` (consumer) calls `promotion-service` (provider):

~~~http
GET /v1/promotions/SAVE10 HTTP/1.1
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "code": "SAVE10",
  "active": true,
  "discountPercent": 10
}
~~~

Define the interaction with state name `"promotion exists"` and parameters:

~~~json
{
  "code": "SAVE10",
  "active": true,
  "discountPercent": 10
}
~~~

**Requirements:**

1. Write Pact DSL `given("promotion exists", params)` and describe the request/response checkout actually uses.
2. Write Spring provider `@State("promotion exists")` accepting `Map<String, Object>`; validate `code` is string, `active` is boolean, and `discountPercent` is a valid number from 0 to 100.
3. Design helper `replacePromotion(...)` so rerunning with the same parameters does not create duplicates or stack discounts.
4. Create another interaction for `code=SAVE20, discountPercent=20` and explain why the handler can be reused if the branch logic is identical.
5. Create interaction `promotion does not exist` with param `code=UNKNOWN`; explain why it should have a different state name.
6. Intentionally mismatch `params.code=SAVE20` while keeping the request at `/SAVE10`. State the observable verification symptom and how to fix the true source.
7. Compare behavior when `discountPercent` is `10` (number), `"10"` (string), and `10.5` (number). Why should you avoid casting directly to `Integer` or using `intValue()`?
8. Propose a test database/transaction strategy so two `promotion exists` runs execute independently.
9. Explain why a response matcher checking only "integer type" is insufficient to prove `discountPercent` is exactly 10 for state `SAVE10`.
10. Describe how to publish the Pact and provider verification with versions in Pact Broker before making a deployment decision.

### Parameterized test setup hint

~~~java
@State("promotion exists")
void promotionExists(Map<String, Object> params) {
    String code = requirePromotionCode(params.get("code"));
    boolean active = requireBoolean(params.get("active"));
    int percent = requirePercent(params.get("discountPercent"));

    promotionFixture.replacePromotion(code, active, percent);
}
~~~

Helpers `requirePromotionCode`, `requireBoolean`, and `requirePercent` are for the learner to implement and test; `promotionFixture` is a provider-side test fixture. Do not assume this illustrative snippet is a complete Pact JVM project.

## 19. Checklist before trusting parameterized states

- [ ] Consumer `given(...)` name matches provider `@State(...)` exactly.
- [ ] `params` contain only setup data, not mixed into HTTP requests.
- [ ] Every required parameter key is checked for presence and exact type.
- [ ] Numeric values are parsed exactly and range-checked without silently truncating decimals.
- [ ] `null` or missing keys are not silently turned into unintended valid defaults.
- [ ] `params`, request example, and response example are semantically consistent.
- [ ] Setup handler is idempotent or paired with cleanup making state reproducible.
- [ ] Interactions do not depend on order or data from prior interactions.
- [ ] Test database/transactions allow real HTTP requests to see setup data.
- [ ] When running in parallel, fixtures do not delete or overwrite each other's data.
- [ ] No production data, secrets, or real tokens are passed into Pacts.
- [ ] Consumer tests call the real client and assert parsed outputs.
- [ ] Provider verifier actually invokes `verifyInteraction()` against the current provider build.
- [ ] When using a Broker, Pacts and verification results carry accurate versions/branches.
- [ ] State parameters are not confused with matching rules, generators, or automatic business assertions.

## 20. Summary

**Passing parameters to provider states** allows expressing structured, reusable preconditions: the consumer picks a state name and `params` values; the Pact stores them as interaction metadata; the provider-state handler receives the map, validates it, and prepares data in the test environment; only then does the verifier send the HTTP request and verify the real response.

In Java/Spring, the most visible entry point is `@State("...")` with `Map<String, Object>`. Writing the handler well goes beyond reading a map: verify string/number/boolean types, align parameters with request examples, control transactions, isolate data, and keep setup repeatable. Paired with Pact JVM consumer tests, provider verification, and versioned Pact Broker flows, state parameters yield **reproducible test evidence** instead of "green" tests tied to accidental environment data.