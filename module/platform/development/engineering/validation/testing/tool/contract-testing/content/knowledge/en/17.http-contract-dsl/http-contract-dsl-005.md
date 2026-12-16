# Consumer-Side and Producer-Side Values in the Same Contract

An HTTP contract does not merely describe request and response structure. In Spring Cloud Contract (SCC), the same field may also need **two different representations**: one for the consumer when using a stub and one for the producer (provider) when running verification tests against the implementation. This is why the DSL provides `consumer(...)` and `producer(...)` expressions inside `$(...)`.

For example, a consumer is allowed to send any customer code matching the format `cust-123`, while the generated provider test needs **one concrete code** prepared in the database. Conversely, the provider may return a newly generated order ID and only needs to satisfy a pattern, while the stub must return **a fixed sample code** so consumer tests remain reproducible. Both directions use the same contract yet select values according to their respective roles.

This lesson belongs to the **HTTP Contract DSL** chapter of the Java/Spring contract testing module using Pact, Pact Broker, and Spring Cloud Contract. You will learn how to read consumer/producer value pairs, understand the **inversion between request and response**, write Groovy contracts that are sound by design, identify which values generated tests and stub mappings use, and diagnose common errors when the two sides are inconsistent.

## 1. The Problem: One Field, Two Testing Needs

Suppose `orders-api` exposes the endpoint:

```http
POST /v1/orders
Content-Type: application/json

{
  "customerId": "cust-123",
  "amountMinor": 12500
}
```

The provider responds:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{
  "orderId": "ord-4821",
  "status": "CREATED"
}
```

For `customerId`, the two sides have different needs:

- **Consumer test against stub:** the client can send valid codes like `cust-101`, `cust-123`, or `cust-999`. The stub needs to accept values conforming to the contract instead of locking a single ID.
- **Producer verification test:** the generated test must send a deterministic request, such as `cust-123`, so provider state/fixtures can prepare the right customer before the test runs.

For `orderId`, it is the opposite:

- **Consumer test against stub:** the stub should return a stable example `ord-1001` so the consumer can easily assert response parsing, save the ID, or proceed to the next step.
- **Producer verification test:** the real implementation may return `ord-4821`, `ord-5739`, or another ID; the generated test should only require a valid format, such as `ord-` followed by four digits.

Using only one exact value for both directions can make tests overly brittle. Using only an arbitrary matcher can make tests too loose. Two-sided DSL lets you separate **values serving as test data** from **matching rules**.

## 2. Who Are Consumer and Producer?

In Spring Cloud Contract, the terms typically mean:

| Role | Equivalent term | Responsibility |
|---|---|---|
| Consumer | Client, API caller | Sends HTTP request, receives response, relies on contract |
| Producer | Provider, API supplier | Receives request, runs implementation, produces response |

For example, `checkout-service` calls `orders-api`. Checkout is the consumer, Orders is the producer. Even though DSL contracts are stored in the producer repository, the words `consumer` and `producer` still refer to **the roles at both ends of the interaction**; they do not mean "the author of the DSL file".

In Pact, the more common terms are **consumer** and **provider**. For this lesson, `producer` in SCC corresponds in role to `provider` in Pact, though **the syntax and artifacts of the two tools are not alike**.

### 2.1. Two Artifact Types Generated from One SCC Contract

SCC can use the same contract to generate:

1. **Provider verification tests:** run against the producer application and verify real implementation responses.
2. **Stub mappings / stub JAR:** simulate the producer for consumer tests, typically through Spring Cloud Contract Stub Runner or WireMock-compatible mappings.

One side needs **fixed inputs to run real tests**; the other side needs **matchers to accept valid requests**. For responses, the producer side needs **matchers for varying real data**; the consumer side needs **sample responses for the stub to return**.

## 3. Core Rule: Request and Response Directions Invert

This table is the key to the lesson:

| Contract section | `consumer(...)` | `producer(...)` |
|---|---|---|
| **Request** | Condition **the stub uses to match** incoming consumer requests | Concrete value **the generated provider test sends** |
| **Response** | Concrete value **the stub returns** to the consumer | Condition **the generated provider test uses to match** the real response |

You can remember it in two sentences:

**Request flows from consumer to producer:** consumer-side describes allowed requests; producer-side provides a sample request executable against the implementation.

**Response flows from producer to consumer:** producer-side describes allowed real responses; consumer-side provides a stable sample response.

```mermaid
flowchart TD
    A["One SCC HTTP contract"] --> R["Request"]
    A --> S["Response"]
    R --> RC["consumer: matcher for stub"]
    R --> RP["producer: sample request for verifier"]
    S --> SP["producer: matcher for verifier"]
    S --> SC["consumer: sample response from stub"]
    RC --> ST["Consumer test using stub"]
    SC --> ST
    RP --> PV["Generated provider test"]
    SP --> PV
```

Do not memorize mechanically that "consumer is always a matcher" or "producer is always a matcher". **Matcher/value roles flip according to HTTP direction.**

## 4. Basic Syntax of Value Pairs

In Groovy DSL, a field can use the form:

```groovy
$(consumer(<consumer-side expression>), producer(<producer-side expression>))
```

This is a general notation, not verbatim compilable code with descriptive angle brackets. Both expressions can be literal values or matchers using helpers supported by your SCC version.

Request example:

```groovy
customerId: $(consumer(regex('cust-[0-9]{3}')), producer('cust-123'))
```

How to read it:

- Consumer-side: when consumer tests call the stub, `customerId` can be any string matching pattern `cust-[0-9]{3}`.
- Producer-side: the generated test sends `customerId = "cust-123"` to the provider.

Response example:

```groovy
orderId: $(producer(regex('ord-[0-9]{4}')), consumer('ord-1001'))
```

How to read it:

- Producer-side: when generated tests verify the provider, `orderId` from the real application must match `ord-[0-9]{4}`.
- Consumer-side: when the stub returns a response, `orderId` has the sample value `ord-1001`.

An example wishing to keep an exact value in both directions does not necessarily need a pair:

```groovy
status: "CREATED"
```

Here both sides use the literal `"CREATED"`. Only add a two-sided matcher when there is **a genuine difference between the example and the matching rule**.

### 4.1. Extended Syntax and Aliases

Some SCC documentation/versions use different helpers or aliases to describe client-side and server-side values. In practice, check the exact DSL/API of your pinned version. The request/response directional meaning matters more than any specific helper name; do not assume every version supports every matcher identically.

## 5. Complete HTTP Contract Example

Let's describe an order-creation interaction. Consumer is `checkout-service`, producer is `orders-api`.

Illustrative file `src/test/resources/contracts/orders/createOrder.groovy`:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description "create an order with a valid customer ID"

    request {
        method POST()
        urlPath("/v1/orders")
        headers {
            contentType(applicationJson())
        }
        body(
            customerId: $(consumer(regex('cust-[0-9]{3}')),
                          producer('cust-123')),
            amountMinor: 12500
        )
    }

    response {
        status CREATED()
        headers {
            contentType(applicationJson())
        }
        body(
            orderId: $(producer(regex('ord-[0-9]{4}')),
                       consumer('ord-1001')),
            status: "CREATED"
        )
    }
}
```

This is an SCC Groovy DSL example illustrating the two-sided model. With a specific Java/Gradle/Spring Cloud Contract version, choose compatible plugins and dependencies. Provider verification requires a base test class and real fixtures; having only the DSL file is not enough for tests to run green.

### 5.1. Request from the Consumer Test Perspective

The consumer calls the stub:

```http
POST /v1/orders
Content-Type: application/json

{
  "customerId": "cust-987",
  "amountMinor": 12500
}
```

- `cust-987` satisfies pattern `cust-[0-9]{3}`.
- `amountMinor` matches literal 12500.
- Method, URL, and Content-Type match the contract.

The stub can match the interaction and return:

```json
{
  "orderId": "ord-1001",
  "status": "CREATED"
}
```

The consumer test uses this sample response to verify the client parses the order ID, status, and proceeds appropriately.

### 5.2. Request from the Generated Producer Test Perspective

The generated provider verification test uses a deterministic sample request:

```http
POST /v1/orders
Content-Type: application/json

{
  "customerId": "cust-123",
  "amountMinor": 12500
}
```

Provider state/fixtures must ensure customer `cust-123` is available or the endpoint can handle this valid request. Fixed inputs keep tests repeatable.

### 5.3. Response from the Generated Producer Test Perspective

The real provider implementation may generate a different ID:

```json
{
  "orderId": "ord-4821",
  "status": "CREATED"
}
```

The generated test does not require `orderId` to equal `ord-1001`; it verifies the actual value matches `ord-[0-9]{4}`, while `status` equals literal `CREATED`.

### 5.4. If the Provider Returns a Wrong Value

The provider returns:

```json
{
  "orderId": "4821",
  "status": "CREATED"
}
```

The provider test must catch that `orderId` does not match the pattern, even though the JSON type is still string. That is the value of a producer-side matcher when the provider generates dynamic data.

## 6. Four-Value Matrix in the Example

| Field/direction | Data in consumer test | Data in provider verification | Meaning |
|---|---|---|---|
| Request `customerId` | `cust-987` matches regex | `cust-123` fixed | Stub allows valid IDs; provider test needs deterministic fixture |
| Request `amountMinor` | `12500` exact | `12500` exact | Both sides share the same amount |
| Response `orderId` | `ord-1001` from stub | `ord-4821` matches regex | Stub returns sample; provider can generate IDs |
| Response `status` | `CREATED` | `CREATED` | Both sides keep the same status |
| HTTP method | POST | POST | Same method |
| Path | /v1/orders | /v1/orders | Same endpoint |
| Response status | 201 | 201 | Same HTTP semantics |

A contract does not need matchers on every field. Fixed fields — especially status codes, discriminators, enums with business meaning, or scenario-fixed identifiers — should keep exact values when consumers depend on them.

## 7. From DSL to Two Test Execution Workflows

### 7.1. Producer Verification Flow

In a Gradle project using the Spring Cloud Contract plugin:

```text
src/test/resources/contracts/orders/createOrder.groovy
  |
  v
generateContractTests
  |
  v
Generated JUnit test
  |
  +-- Send POST /v1/orders with customerId=cust-123
  |
  +-- Assert HTTP 201 and status=CREATED
  |
  +-- Match real orderId with ord-[0-9]{4}
  |
  v
PASS / FAIL against provider implementation
```

Generated tests usually require a base class defining the Spring Test target and fixture data. Example configuration:

```groovy
contracts {
    testFramework = 'JUNIT5'
    testMode = 'MOCKMVC'
    baseClassForTests =
        'com.example.orders.contract.BaseContractTest'
    contractsDslDir = file('src/test/resources/contracts')
}
```

Appropriate JUnit Platform configuration, SCC verifier dependencies, and Spring test setup are required. Reference commands for learners to run in their own projects:

```bash
./gradlew generateContractTests
./gradlew test
```

Generated test sources are build outputs. When tests do not reflect the right intent, fix the DSL or base class — do not hand-edit generated sources.

### 7.2. Consumer Test Flow with Stub

```text
createOrder.groovy
  |
  v
SCC stub generation / verifierStubsJar
  |
  v
Stub mapping:
  POST /v1/orders
  customerId matches cust-[0-9]{3}
  amountMinor = 12500
  |
  v
Fixed stub response:
  HTTP 201
  orderId = ord-1001
  status = CREATED
  |
  v
Consumer integration test
```

The consumer can use Stub Runner to download the stub JAR, call the mocked endpoint, and verify the adapter/client. The stub **does not run the real implementation** of `orders-api`. Therefore, a PASSing consumer test does not by itself prove the provider implementation returns a valid ID.

### 7.3. Why Verify Both?

If only consumer stub tests run, the provider could change its response and violate the contract while consumer tests stay green because the stub keeps the old sample value.

If only provider tests run, the checkout client could send requests or parse JSON incorrectly without provider tests detecting it.

Both directions are needed:
- Consumer tests verify the client works against the contract.
- Provider verification checks the implementation meets the contract.

## 8. Request Rule: Consumer Matches, Producer Supplies Data

In an HTTP request, the producer needs a **concrete input value** so generated tests can invoke the application. If the consumer is allowed to send many values of the same format, the consumer side can use a matcher.

Example request body containing a coupon code:

```groovy
body(
    couponCode: $(consumer(regex('SAVE-[0-9]{2}')),
                  producer('SAVE-10'))
)
```

The stub accepts `SAVE-20` if the regex matches; the provider test sends `SAVE-10`.

### 8.1. Ensure Sample Values Satisfy the Matcher

The following pair is semantically wrong:

```groovy
body(
    couponCode: $(consumer(regex('SAVE-[0-9]{2}')),
                  producer('WELCOME'))
)
```

`WELCOME` does not match `SAVE-[0-9]{2}`. The consumer stub and provider verification will test two disjoint domains; both passing independently does not ensure a consistent contract. The producer sample value must lie within the request domain accepted by the stub/consumer contract.

### 8.2. Avoid Overly Broad Matchers

Example:

```groovy
customerId: $(consumer(regex('.*')), producer('cust-123'))
```

This regex can allow empty strings, strange characters, and many invalid values. If the API requires `cust-` and three digits, describe that exact format. If the consumer uses UUIDs, choosing the version-appropriate UUID matcher is clearer than an arbitrary pattern.

### 8.3. When Input Must Be Exact

No value pair is needed:

```groovy
body(
    operation: "CREATE",
    currency: "VND",
    amountMinor: 12500
)
```

If the consumer must send an exact literal to trigger behavior, using an exact value protects business semantics better than a type matcher.

## 9. Response Rule: Producer Matches, Consumer Gets Sample

Real responses often contain dynamic data such as:

- Order ID generated after insert.
- Tracking code.
- Request correlation ID.
- Timestamp.
- Transaction reference.
- List of resources with internal IDs.

Example:

```groovy
body(
    orderId: $(producer(regex('ord-[0-9]{4}')),
               consumer('ord-1001')),
    status: "CREATED"
)
```

### 9.1. Why Not Lock Responses to Exact Values?

If the provider generates `ord-4821` and the test only accepts `ord-1001`, verification can fail even though the API works properly. You could work around this by seeding a deterministic ID generator, but that can couple tests too tightly to implementation.

Producer-side matchers check **what the consumer actually requires**, such as order ID format, rather than a random value.

### 9.2. Why Must Stubs Still Have Literal Responses?

Consumer tests usually need a concrete payload to assert:

```java
OrderCreated response = client.createOrder(
    "cust-987",
    12500
);

assertEquals("ord-1001", response.orderId());
assertEquals("CREATED", response.status());
```

If the stub returned a random ID every time, tests could become hard to reproduce. Stable literal consumer-side responses help test client mapping, state persistence, and downstream event handling.

### 9.3. Sample Values Must Satisfy the Matcher

An inconsistent pair:

```groovy
orderId: $(producer(regex('ord-[0-9]{4}')),
           consumer('id-1'))
```

The provider test allows `ord-4821`, yet the consumer stub returns `id-1`. The consumer test may still pass if the client only reads a string; however, the consumer is taught a sample response outside the provider's valid domain. Choose example `ord-1001`, or fix the matcher if the real contract allows both.

## 10. What About Headers and Query Parameters?

Two-sided thinking also applies to HTTP parts where the DSL/version permits matching values. However, not all fields share the same helper API; check the exact syntax of your SCC version.

### 10.1. Request Headers

Suppose the consumer sends `X-Request-Id` with a fixed format whose value changes per request. A provider verification test needs a concrete request ID; the stub should accept pattern-matching IDs. The same rule applies as for request bodies:

- Consumer side: matcher accepting valid request headers.
- Producer side: literal header used in the generated request.

Never put real Authorization tokens into DSL/stub artifacts. Use test tokens, fake principals, or restricted matchers in test contexts. Security behavior must be verified with appropriate tests.

### 10.2. Query Parameters

Example `?page=0&size=20`:

- If the consumer always sends fixed values, use exact values.
- If the consumer sends multiple valid values, query value matchers can be used per DSL/version.
- Generated provider tests still need concrete query values for reproducibility.
- Stubs must distinguish missing, empty, and duplicate query parameters according to API semantics.

Do not treat `page` as an arbitrary string just because Spring can convert it; consider negative numbers, overflow, and limits.

### 10.3. Path Variables

With dynamic paths like `/orders/ord-1234`, matchers must preserve route structure without widening to other endpoints. Generated provider tests need a sample path pointing to a resource prepared by fixtures. If the path variable affects provider state, create the exact row/tenant rather than expecting leftover data from an earlier test.

## 11. Using Matchers for Numeric, Date, and UUID Data

Regex is easy to understand, though not the optimal solution for every data type.

| Data type | Goal | Expression direction |
|---|---|---|
| String identifier | Enforce prefix and length | Tight regex or matching helper |
| Integer | Check JSON number/integer | Appropriate type matcher |
| Decimal money | Check type and business rules | Type matcher + semantic assertions |
| UUID | Check UUID format | Appropriate UUID matcher |
| Instant timestamp | Check ISO format/offset | Date-time matcher + parsing test |
| Enum | Accept only allowed business values | Exact value or intentional value set |
| Boolean | Check boolean type | Boolean matcher if truly dynamic |

SCC provides matcher helpers for many types, though detailed APIs can vary across major versions. When writing production contracts, use helpers supported by your pinned version and inspect generated artifacts.

### 11.1. Format Matchers Do Not Prove Semantics

For example, two timestamps are both ISO strings, yet one side uses UTC instant while the other uses local time or the wrong offset. Format matchers can PASS despite wrong meaning.

Similarly, an amount field of type number does not prove whether units are major or minor currency units. Contracts should document units, scale, and timezone; add provider/consumer unit tests for conversion. Do not use overly loose matchers to hide semantic breaking changes.

## 12. Asymmetric Request/Response Example with Business State

Suppose endpoint `GET /v1/customers/cust-123/summary` returns a balance.

Provider verification needs a fixed customer so fixtures can prepare the data:

```groovy
Contract.make {
    description "summary for an existing customer"

    request {
        method GET()
        urlPath("/v1/customers/cust-123/summary")
        headers {
            accept(applicationJson())
        }
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            customerId: "cust-123",
            balanceMinor: 25000,
            currency: "VND"
        )
    }
}
```

Here a two-sided pair is unnecessary if both sides use the same values and provider fixtures guarantee the exact response. A case "having dynamic data" does not require adding `consumer`/`producer` if tests can control values via state.

### 12.1. When to Use Two-Sided Instead of Fixed Fixtures?

Consider two-sided when:
- The consumer sends inputs across a broad domain, while provider verification needs one concrete example.
- The provider returns genuinely varying output where the consumer does not depend on exact values.
- Test fixtures should not constrain an implementation-generated ID/timestamp.
- Stubs need a stable payload so consumer tests can assert.

Prefer exact values when:
- The value is a business discriminator/enum.
- The consumer depends on that exact value.
- The contract describes an error/edge case with a fixed response.
- Provider fixtures can determine output without leaking implementation details.

## 13. Provider State: The Link Between Producer Value and Real Data

A producer value in the request does not automatically create a row in the database. If the contract sends `customerId="cust-123"`, the provider test must prepare state containing that customer.

Illustrative Java/Spring skeleton:

```java
@SpringBootTest
@AutoConfigureMockMvc
public abstract class BaseContractTest {

    @Autowired
    protected MockMvc mockMvc;

    @Autowired
    CustomerRepository customers;

    @BeforeEach
    void prepare() {
        customers.deleteAll();
        customers.save(new Customer("cust-123", "ACTIVE"));
    }
}
```

This is an illustrative setup example, not a complete template for every project. If the application uses a relational database with foreign keys, repository cleanup must respect relationships; if running an HTTP server on a separate thread, test transaction rollbacks do not automatically ensure data visibility or proper cleanup.

### 13.1. Why Fixture Mismatches Are Easily Mistaken for DSL Mismatches

The contract request sends `cust-123`, yet the test database only has `cust-999`. The provider returns 404 and the generated test fails. Learners may hastily change the producer-side literal to `cust-999` without understanding why.

Before changing anything, check:
- Which state does the contract intend to describe?
- Does the fixture seed sufficient data?
- Does the producer sample request belong to the consumer-side matcher domain?
- Are the HTTP target and tenant/auth context right?
- Does the provider route actually handle that request?

If the bug is in the fixture, fix the fixture; do not alter the contract just to pass against a database that happens to contain different data.

## 14. Inspecting Generated Artifacts to Understand Two-Sided DSL

When a contract uses differing consumer/producer values, inspect **two separate artifacts** to see how the DSL was materialized.

### 14.1. Provider Generated Test

Look for in the generated test:
- Request method/path.
- Whether the request body has `customerId="cust-123"`.
- Whether expected response `orderId` is matched by regex or exact value.
- Which base class/provider state is used.
- Whether the test actually runs in the JUnit task.

### 14.2. Stub Mapping

Look for in the stub mapping:
- Does the request body matcher accept `cust-987`?
- Does request amount have exact value 12500?
- Does stub response `orderId` return `ord-1001`?
- Are status code, headers, and body media type correct?

Never hand-edit generated tests or stub mappings to patch the DSL. They must remain regenerable from the source contract.

### 14.3. A Reconciliation Table

| What to verify | Generated provider test | Stub mapping |
|---|---|---|
| Request `customerId` | Exact `cust-123` | Regex `cust-[0-9]{3}` |
| Request `amount` | Exact 12500 | Exact 12500 |
| Response `orderId` | Regex `ord-[0-9]{4}` | Exact `ord-1001` |
| Response status | Exact CREATED | Exact CREATED |
| Endpoint | POST /v1/orders | POST /v1/orders |
| Verification evidence | JUnit PASS/FAIL | Consumer client can call stub |

If the actual table does not reflect this intent, check DSL matcher syntax, plugin version, and contract generator before concluding the provider or consumer has a bug.

## 15. Common Errors When Inverting Consumer/Producer Directions

### 15.1. Inverting Both Sides in a Request

Wrong:

```groovy
customerId: $(consumer('cust-123'),
              producer(regex('cust-[0-9]{3}')))
```

In a request, the provider generated test needs a **sample input**, not a regex acting as an input matcher. Meanwhile, the stub becomes locked to `cust-123` instead of allowing valid values. This configuration can fail generation or produce unintended artifacts depending on version.

Correct by design:

```groovy
customerId: $(consumer(regex('cust-[0-9]{3}')),
              producer('cust-123'))
```

### 15.2. Inverting Both Sides in a Response

Wrong:

```groovy
orderId: $(consumer(regex('ord-[0-9]{4}')),
           producer('ord-1001'))
```

In a response, the stub needs a **concrete response value**, while the provider test needs a matcher for real generated IDs. Inverting causes the stub to lack a proper example or the verifier to require an unintended value.

Correct:

```groovy
orderId: $(producer(regex('ord-[0-9]{4}')),
           consumer('ord-1001'))
```

### 15.3. Literal Outside the Matcher Domain

Wrong:

```groovy
orderId: $(producer(regex('ord-[0-9]{4}')),
           consumer('transaction-1'))
```

The stub response gives a value outside the domain the provider is allowed to return. Use an illustrative value valid for both the pattern and business rules.

### 15.4. Overly Loose Matcher

`regex('.*')` for an ID can accept empty strings or malformed data. That is not a "flexible contract" if the consumer depends on the ID prefix/length.

### 15.5. Overly Tight Matcher

A real order ID by design might be 8 or 12 digits long, yet the contract regex allows only 4 digits. Provider verification fails even though the new API remains consumer-compatible. Base regexes on the published value domain rather than a coincidental example.

### 15.6. Deterministic Values Yet Non-Deterministic Data State

The test sends `cust-123` while the test dataset has not created that customer; or the producer ID changes every run while the response DSL locks an exact value. These are fixture/test setup errors, not necessarily contract errors.

### 15.7. Using Two-Sided Values to Mask Breaking Changes

The provider changes `amountMinor` to `amountMajor`, yet the DSL only loosens the type matcher; the consumer parses the same number type and miscalculates. Two-sided values do not replace semantics, versioning, or migration.

## 16. Distinguishing Consumer/Producer in SCC from Pact DSL

Both ecosystems serve contract testing, though they build artifacts differently:

| Aspect | Spring Cloud Contract DSL | Pact JVM |
|---|---|---|
| Contract source | Groovy/YAML DSL usually tied to provider/contract repository | Consumer tests generate Pact interactions |
| Two-sided values | Can declare `consumer(...)` and `producer(...)` in the same field | Examples and matching rules in Pact, not SCC syntax |
| Provider verification | Generates JUnit tests from contracts | Pact verifier reads Pact and replays interactions |
| Consumer stub | Stub mappings/JAR from DSL | Pact mock server for consumer tests |
| Distribution | Artifact repository/Stub Runner | Pact Broker stores Pacts and verification records |
| Deployment gate | Requires project policy/evidence | Broker supports `can-i-deploy` using matching records |

Do not copy `$(consumer(...), producer(...))` syntax verbatim into Pact JSON or Pact JVM DSL. With Pact, the consumer creates mock server behavior and matchers when writing Pact tests, and the provider verifier uses Pact contents to verify the provider.

Conversely, an SCC stub JAR published to a Maven repository does not automatically become a Pact in Pact Broker. If a project uses both, specify which APIs use SCC, which use Pact, and clarify compatibility evidence for each stream.

## 17. Testing Strategy: Two-Sided Values Are Not Total Coverage

Two-sided values align **samples and matchers**, yet do not prove every value matching the regex is handled properly by the provider.

For example, the consumer stub accepts `cust-001` through `cust-999` per pattern, while the generated provider test sends only `cust-123`. The provider might handle `cust-123` fine yet fail on `cust-999` due to boundary data or validation.

Therefore, supplement with:

1. **Consumer Pact/Stub Runner tests:** client sends values actually used in production.
2. **Provider generated contract tests:** verify API with representative examples and states.
3. **Provider unit/integration tests:** test validation, boundaries, forbidden/unknown IDs, database constraints.
4. **Semantic tests:** unit/currency/timezone/enum meaning if the API has semantically complex data.
5. **CI compatibility controls:** provider tests really execute; stub artifacts publish only after verification per policy.
6. **Release gate:** evaluate exact deployed versions via Broker mechanisms or the organization's compatibility process.

Do not generate excessive interactions just to test every value of a regex; that belongs more appropriately in unit/property-based tests. Contracts focus on interactions consumers actually depend on.

## 18. Designing Test Data: Sample Values Must Not Cause False Confidence

A subtle bug happens when sample values coincide with special business values:

- Amount `0` fails to expose major/minor currency unit bugs.
- Sample customer ID always exists, hiding missing-customer handling bugs.
- Fixed timestamp at `00:00` fails to expose timezone offset bugs.
- Response status is always `CREATED`, while the provider has an untested `FAILED` branch.

When choosing producer inputs and consumer response examples:
- Use examples representative of the described scenario.
- Choose values that distinguish easily confused semantics.
- Maintain separate fixtures for success and error interactions.
- Never use production PII, secrets, or real accounts.
- Ensure examples belong to the matching domain.
- If responses are dynamic, matchers must reflect API invariants.
- Test boundary behavior with additional tests.

For instance, an API supporting both `CREATED` and `REJECTED` needs two interactions if the consumer uses both outcomes, rather than a single matcher accepting any status.

## 19. Gradle Configuration and Managing Stub Artifacts

A Java/Spring provider can use the Spring Cloud Contract Gradle plugin to generate tests and stubs. Conceptual configuration:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '<boot-version>'
    id 'io.spring.dependency-management' version '<dependency-version>'
    id 'org.springframework.cloud.contract' version '<scc-version>'
}

dependencies {
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.cloud:spring-cloud-starter-contract-verifier'
}

contracts {
    testFramework = 'JUNIT5'
    testMode = 'MOCKMVC'
    baseClassForTests = 'com.example.orders.contract.BaseContractTest'
    contractsDslDir = file('src/test/resources/contracts')
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
```

Version placeholders must be replaced with a compatible Spring Boot/Gradle/SCC combination; manage Spring Cloud dependency versions using the appropriate BOM/release train. Real projects may also need `spring-boot-starter-web` and test dependencies.

Common tasks:

```bash
./gradlew generateContractTests
./gradlew test
./gradlew verifierStubsJar
```

Do not treat a built stub JAR as proof that the provider PASSED if the test task was skipped or failed. In CI, verify generated test count, result reports, exact contract sources, and artifact versions. Stub publication should follow verification gates per policy.

### 19.1. Versioned Stubs Must Not Silently Change Contents

If consumer tests use `orders-api:1.4.0:stubs`, no one should overwrite the JAR under the same version with different matching rules. Version/artifact immutability preserves traceability of the contract the consumer used. When DSL request/response semantics change, bump the artifact version and re-run related compatibility workflows.

## 20. Troubleshooting Runbook for Two-Sided Values

| Symptom | Possible cause | Investigation/fix |
|---|---|---|
| Stub matches only one request ID when many should match | Request consumer-side set to literal | Use a matcher for the valid request domain |
| Generated provider test produces non-deterministic request | Request producer-side uses wrong matcher/value | Supply a valid literal example |
| Provider test fails because response ID changes | Response producer-side locked exact value | Use semantically accurate matcher if ID is dynamic |
| Consumer test receives response in wrong format | Wrong response consumer-side example | Pick an example within the matching domain |
| Generated test gets 404 | Fixture lacks producer request value | Seed proper provider state |
| Stub test PASSES yet provider test FAILS | Consumer mapping does not check implementation | Fix provider/fixture/contract; do not infer from stub PASS |
| Provider test PASSES yet consumer fails parsing | Client is not exercised in provider test | Run consumer stub tests with real client |
| Regex accepts empty ID | Overly broad matcher | Constrain prefix/format/length |
| Money has right type yet wrong scale | Semantics unprotected | Add unit/rounding/conversion tests and versioning |
| Generated test has no source | Plugin didn't read DSL or DSL syntax error | Check `contractsDslDir`, plugin version, DSL syntax |
| Stub JAR missing interaction | Generation/packaging error | Inspect stub mappings and task outputs |
| CI green with 0 generated tests | Wrong source set/test discovery | Inspect test reports and task graph |

### 20.1. Debugging Order

```text
Is Contract DSL recognized?
  |
  +-- No -> directory / DSL syntax / plugin version
  |
  +-- Yes -> Does generated test use the right request example?
               |
               +-- No -> request producer-side
               |
               +-- Yes -> Is stub request matcher right?
                            |
                            +-- No -> request consumer-side
                            |
                            +-- Yes -> Is provider response matcher right?
                                         |
                                         +-- No -> response producer-side
                                         |
                                         +-- Yes -> Is stub response example right?
                                                      |
                                                      +-- No -> response consumer-side
                                                      |
                                                      +-- Yes -> fixture / client / provider behavior
```

Separating the four positions avoids flipping roles when fixing errors. If the issue is purely database state, there is no need to alter the consumer matcher.

## 21. Exercises: Reading Consumer and Producer Correctly

### Exercise A — Customer ID

```groovy
customerId: $(consumer(regex('cust-[0-9]{3}')),
              producer('cust-123'))
```

Question: should the stub accept `cust-456`, and what does the generated producer test send?

**Answer:** if remaining request conditions match, the stub accepts `cust-456` because it satisfies the regex. The generated producer test sends `cust-123`.

### Exercise B — Response Order ID

```groovy
orderId: $(producer(regex('ord-[0-9]{4}')),
           consumer('ord-1001'))
```

Question: is the real provider returning `ord-9821` valid? What does the stub return?

**Answer:** the provider response is valid under the matcher; the stub returns `ord-1001` to the consumer.

### Exercise C — Inconsistent Example Pair

```groovy
orderId: $(producer(regex('ord-[0-9]{4}')),
           consumer('x-7'))
```

**Answer:** stub value `x-7` falls outside the provider-side matcher domain. Fix the example or clarify the domain contract if actual formats differ.

### Exercise D — Exact Value

```groovy
status: "CREATED"
```

**Answer:** both provider verification and stub use exact `CREATED` semantics. No two-sided expression is needed unless other requirements exist.

### Exercise E — Fixture Error

The generated test uses `cust-123` while the provider database only contains `cust-987`.

**Answer:** prepare the proper fixture for the producer request value instead of changing the consumer matcher to mask missing test data.

## 22. Checklist Before Publishing a Contract

- [ ] Consumer and producer clearly identified in the integration.
- [ ] Contract accurately describes method, path, query, headers, and body.
- [ ] Request consumer-side matcher distinguished from request producer-side value.
- [ ] Response producer-side matcher distinguished from response consumer-side value.
- [ ] Request producer example lies within the request consumer matcher domain.
- [ ] Response consumer example lies within the response producer matcher domain.
- [ ] No matcher used where exact value is the business requirement.
- [ ] No overly broad regexes for identifiers, enums, or critical data.
- [ ] Dynamic values relaxed only per invariants actually needed by consumers.
- [ ] Provider fixtures prepare sufficient data for request examples.
- [ ] Generated tests actually run against the right Spring Test target.
- [ ] Stub mappings are generated with intended requests/responses.
- [ ] Consumer tests use the real client rather than calling the mock directly with hardcoded requests.
- [ ] Provider tests verify the real implementation, not just stubs.
- [ ] Error interactions and semantic boundaries added when needed by consumers.
- [ ] No secrets/PII committed in contract examples.
- [ ] Do not edit generated artifacts instead of source DSL.
- [ ] CI blocks stub publication when provider verification fails per policy.
- [ ] Stub artifacts are versioned and never silently overwritten.
- [ ] Do not confuse SCC DSL with Pact JVM DSL / Pact Broker evidence.
- [ ] If semantics change, evaluate compatibility/versioning before deploy.

## Conclusion

In a Spring Cloud Contract HTTP contract, `consumer(...)` and `producer(...)` let you express two testing needs for the same field. **In the request**, the consumer side is typically a matcher so the stub accepts valid requests, while the producer side is a concrete value for generated provider tests. **In the response**, the producer side is typically a matcher to check real implementation output, while the consumer side is a stable sample value returned by the stub.

This example/matcher pair must stay consistent: request examples must belong to the allowed request domain, and stub response examples must belong to the provider's allowed response domain. Combining proper DSL, provider state, generated JUnit tests, stub mappings, and consumer tests in Java/Spring lets teams test contracts flexibly enough for dynamic data while still protecting the business requirements consumers truly depend on. SCC two-sided values are a contract-expression tool, not a replacement for semantic boundary testing, versioning, and CI/CD release gates.
