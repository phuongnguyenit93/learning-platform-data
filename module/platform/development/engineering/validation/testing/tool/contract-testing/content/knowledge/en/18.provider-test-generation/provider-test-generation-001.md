# Converting Contracts into Test Code

In Java/Spring systems, **Spring Cloud Contract (SCC)** lets you describe interactions between a consumer and a provider as HTTP or messaging contracts. A contract does not stop at documentation: the plugin can read the contract source, interpret requests, responses, and matching rules, and **generate provider-side test code**. The generated Java/JUnit code runs against the real provider application or interface layer to verify that the implementation still satisfies the commitment.

This process is especially useful when multiple services release independently: a provider changes an endpoint, data type, status, or header without realizing a consumer depends on it. Instead of waiting until the integration environment to discover the bug, the provider build can fail immediately when a contract interaction is no longer valid.

This lesson belongs to the **Provider Test Generation** chapter, within the scope of practicing contract testing with Java/Spring, Pact, Pact Broker, and Spring Cloud Contract. The focus here is **how SCC turns contracts into executable test code**: what the inputs are, what the code generator does, how the base class and test data connect, why generated tests differ from generated stubs, and what evidence CI/CD needs to retain. Pact is also contrasted to avoid confusing *generating Java tests* with *verifying Pact at runtime*.

## 1. The big picture: from contract to executable test

Consider Order Service as the consumer and Inventory Service as the provider. Order Service sends:

```http
POST /api/reservations
Content-Type: application/json
Accept: application/json

{
  "orderId": "ord-test-801",
  "sku": "SKU-TEST-801",
  "quantity": 2
}
```

The provider commits to returning:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /api/reservations/res-test-801

{
  "reservationId": "res-test-801",
  "status": "RESERVED",
  "quantity": 2
}
```

SCC needs to turn this commitment into an actual verification operation:

1. Initialize the provider/test environment and required data.
2. Send an HTTP POST with the request body, path, and headers defined in the contract.
3. Observe the provider's response.
4. Compare the status against 201.
5. Compare Content-Type and Location against the declared rules.
6. Compare the JSON body against examples and matchers.
7. Report PASS if all corresponding assertions pass; report FAIL if at least one requirement is not met.

**The contract is the specification; the generated Java test is the program that executes that specification.** The two are related, but they do not replace each other.

## 2. Test code generation pipeline diagram

```mermaid
flowchart TD
    A[Contract source: Groovy / YAML] --> B[Spring Cloud Contract plugin]
    B --> C[Parse and validate contract DSL]
    C --> D[Resolve request/response and matchers]
    D --> E[Generate Java/JUnit provider test source]
    E --> F[Compile generated source + test base]
    F --> G[Start provider test boundary and fixtures]
    G --> H[Execute generated request]
    H --> I[Assert response status / headers / body]
    I --> J{Result}
    J -->|PASS| K[Build can proceed]
    J -->|FAIL| L[Fail test/build and diagnose]
    C --> M[Generate stub mappings separately]
    M --> N[Package versioned stub artifact]
    N --> O[Consumer tests using Stub Runner]
```

Viewed across three layers:

- **Contract layer:** the committed interactions and rules.
- **Generated test layer:** the Java/JUnit code generated to execute requests and assertions.
- **Provider execution layer:** the Spring Boot controller, serialization, authentication, service, and actual test data being invoked.

Task names, output directories, and testing frameworks may vary depending on the SCC version, Gradle/Maven, and project configuration. The diagram describes the *role* of each stage; it does not require every project to use the same task names.

## 3. The generator's input is the contract source

Spring Cloud Contract typically accepts contracts in **Groovy DSL** or **YAML DSL**; other formats/extensions may require a converter or dedicated support.

With Groovy, a contract might live in:

```text
inventory-service/
  src/
    test/
      resources/
        contracts/
          reservations/
            createReservation.groovy
```

The path above is a common layout, not the only path that can be used. If you use a separate contract repository or a custom contracts directory, you must configure the plugin to point to the right source.

A basic HTTP contract:

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Reserve available stock for an order'

    request {
        method POST()
        url '/api/reservations'

        headers {
            contentType(applicationJson())
            accept(applicationJson())
        }

        body(
            orderId: 'ord-test-801',
            sku: 'SKU-TEST-801',
            quantity: 2
        )
    }

    response {
        status CREATED()

        headers {
            contentType(applicationJson())
            header('Location',
                   '/api/reservations/res-test-801')
        }

        body(
            reservationId: 'res-test-801',
            status: 'RESERVED',
            quantity: 2
        )
    }
}
```

This contract is the source from which the generator learns **which request to send** and **which response to expect**. It does not contain code calling the controller or JUnit assertions. That is the part the generator adds.

### 3.1. Contract sources must be independent of production data

The IDs, SKUs, and orders in the example are all synthetic data. They may be written into generated sources, stub mappings, test reports, or artifact repositories. Do not use real tokens, customer emails, or copies of production traffic to create examples.

## 4. What structure does the generator read in a contract?

An HTTP interaction typically has four groups of information:

| Source in DSL | Meaning | How it affects the generated test |
|---|---|---|
| `description`, `name`, and metadata | Scenario description | Test name or metadata aiding identification |
| `request` | Method, path, query, headers, body | Generates the HTTP request sent to the provider |
| `response` | Status, headers, body | Generates assertions on the HTTP response |
| Matchers/dynamic values | Type definitions, regex, dynamic values | Generates flexible comparisons instead of exact literals only |

For example:

```groovy
request {
    method GET()
    url '/api/reservations/res-test-801'
}

response {
    status OK()
    body(reservationId: 'res-test-801')
}
```

Logically, the generator must know how to create a GET to the exact path, then check status 200 and the JSON field `reservationId`.

Distinguish between **a contract being parsed validly** and **a provider satisfying the contract**. Successful parsing only indicates that the DSL is valid for the generator. It does not prove that the controller, database, serializer, and error handler are correct.

## 5. Contract parsing and normalization stage

When the plugin processes a Groovy/YAML contract, it needs to interpret it into an internal model sufficient to generate code:

1. Identify the interaction name/description.
2. Determine the HTTP method and URL/path, query.
3. Determine the request headers, cookies, and body.
4. Determine the response status, headers, and body.
5. Identify matching rules and dynamic expressions.
6. Distinguish data for stub creation from conditions for provider verification.
7. Select the test generation template according to the configured test mode/framework.
8. Generate the test class/method and appropriate assertions.

A contract might lack a valid `response`, use an unsupported matcher, have an invalid JSONPath, or specify the wrong data type. Depending on the error type, the generator may fail when reading the DSL, generating source, compiling, or running the test.

### 5.1. Three types of errors at different stages

| Stage | Error example | Typical outcome |
|---|---|---|
| Parse DSL | Invalid Groovy/YAML syntax, invalid contract structure | Unable to generate source |
| Compile generated tests | Base class does not exist, missing dependency, incompatible imports | Test compilation error |
| Execute generated tests | Actual response differs from described status/header/body | Test fails with assertion mismatch |

Classifying the stage accurately prevents mistakenly modifying the controller when the real cause is generator config, or relaxing matchers when the test fixture is wrong.

## 6. What does the generated Java code look like?

From the reservation creation contract in section 3, the generator can produce a test with semantics equivalent to the following:

```java
// PSEUDOCODE: illustrates generated test logic,
// not byte-for-byte output of a specific SCC version.

class CreateReservationTest extends ContractTestBase {

    @Test
    void shouldCreateReservation() {
        given()
            .contentType("application/json")
            .accept("application/json")
            .body("""
                {
                  "orderId": "ord-test-801",
                  "sku": "SKU-TEST-801",
                  "quantity": 2
                }
                """)
        .when()
            .post("/api/reservations")
        .then()
            .statusCode(201)
            .header("Content-Type", startsWith("application/json"))
            .header("Location",
                    "/api/reservations/res-test-801")
            .body("reservationId", equalTo("res-test-801"))
            .body("status", equalTo("RESERVED"))
            .body("quantity", equalTo(2));
    }
}
```

This is **Rest Assured–style pseudocode** to illustrate the flow, not guaranteed output from the plugin. Actual tests may use RestAssured, RestAssuredMockMvc, WebTestClient, JSONAssert, or other helpers depending on `testMode`, framework, and generator version.

The key point lies not in the generated class or method name, but in the chain:

**Contract request → HTTP call → actual response → assertions per contract.**

### 6.1. A generated test is compilable code, not just a JSON fixture

Generated source must participate in the build's test compilation and test execution. If contracts are parsed but generated tests do not run in the test phase, the pipeline has no provider verification evidence yet.

An important operational check is tracking the count of generated tests and confirming that at least the required interactions executed.

## 7. Test framework and test mode determine the generated code

Spring Cloud Contract can generate tests according to how the provider is invoked for the stack:

- **MockMvc:** exercises the Spring MVC HTTP interface inside the test context without opening a real TCP port.
- **Embedded/mock web test:** mechanisms using WebTestClient for the corresponding stack if configured and supported.
- **Real HTTP over a test port:** sends requests to a provider started in the test environment.
- **Messaging:** message contracts use message triggering/verification mechanisms different from HTTP.

Supported options depend on the SCC version and verifier module. Do not assume every `testMode` name or driver exists in every version.

| Execution mode | What is tested well | What to watch out for |
|---|---|---|
| MockMvc with Spring context | Request mappings, loaded filters, serializers, HTTP response | No real network/proxy/TLS |
| Standalone MockMvc | Configured controller and converters | May miss production security/filters/config |
| Real HTTP with test server | Routing and HTTP stack in the test environment | Slower, requires port and lifecycle management |
| Messaging verifier | Producer message shape/metadata | Requires appropriate trigger/state and serializer |

**Merely calling a controller does not cover the entire system.** Contract tests protect the chosen boundary; database transactions, broker delivery, TLS, retries, and authorization may require separate integration/security tests.

## 8. Configuring the base class for generated tests

Generated tests usually require a **base class** provided by the provider project. The base class is not a contract; it is the connection point between generated tests and the Spring application/test environment.

Example for a provider using Spring MVC, Spring Boot, and MockMvc:

```java
package com.example.inventory.contracts;

import io.restassured.module.mockmvc.RestAssuredMockMvc;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
public abstract class ContractTestBase {

    @Autowired
    private MockMvc mockMvc;

    @BeforeEach
    void configureRestAssuredMockMvc() {
        RestAssuredMockMvc.mockMvc(mockMvc);
    }
}
```

With MockMvc test mode and a correspondingly configured generator, the generated class can `extends ContractTestBase` and use the initialized environment.

Make sure that:

- `ContractTestBase` resides in the provider's test source set.
- The package and fully qualified class name match the plugin configuration.
- The JUnit/RestAssuredMockMvc and Spring Test dependencies are available.
- The base class is not marked `final` if generated tests need to extend it.
- `@SpringBootTest` locates the real application configuration.
- The test context and fixtures are initialized before generated requests run.

The imports/class names above are examples for one library combination; when using WebFlux or a real HTTP server, the base setup and dependencies will differ.

## 9. The base class must not fake the entire provider

An anti-pattern:

```java
@BeforeEach
void setUp() {
    // Wrong goal if mocked to always return the exact contract JSON:
    // when(service.reserve(any()))
    //     .thenReturn(new Reservation("res-test-801"));
}
```

Mocking certain out-of-boundary dependencies can be valid, but if all business behavior and response mapping are hardcoded to match the example, provider verification loses its meaning.

Prefer starting the relevant controller, service mapping, serializer, and validation paths. External dependencies such as a payment gateway/email service can use controlled fakes, but the contract output must still flow through the real provider code being protected.

When provider state requires data, prepare dedicated data in an isolated test database/container or fixture, rather than making the test pass with a canned response.

## 10. Provider state and test data for generated tests

A GET contract requires the reservation to exist:

```groovy
Contract.make {
    description 'Read an existing reservation'

    request {
        method GET()
        url '/api/reservations/res-test-801'
    }

    response {
        status OK()
        headers {
            contentType(applicationJson())
        }
        body(
            reservationId: 'res-test-801',
            status: 'RESERVED'
        )
    }
}
```

The generated test only describes the request and response. **It does not create arbitrary database records on its own**. The provider project must supply the required state before the request executes.

Example in the test base:

```java
@SpringBootTest
@AutoConfigureMockMvc
public abstract class ContractTestBase {

    @Autowired
    MockMvc mockMvc;

    @Autowired
    ReservationRepository reservationRepository;

    @BeforeEach
    void prepare() {
        reservationRepository.deleteAll();
        reservationRepository.save(
            Reservation.reserved(
                "res-test-801",
                "ord-test-801",
                "SKU-TEST-801",
                2
            )
        );
        RestAssuredMockMvc.mockMvc(mockMvc);
    }
}
```

This is a simple fixture example; in a real application, `deleteAll()` should only be called on an **isolated test database** and is not always suitable when multiple tests run in parallel.

Good strategies:

- Each test has its own synthetic namespace/tenant.
- Transaction rollback or deterministic cleanup.
- Testcontainers/disposable database when persistence needs to be tested.
- A fixed clock for time-dependent tests.
- Never call production APIs or use real personal data.
- Never use a shared database where test execution order determines results.

### 10.1. When multiple different states are needed

You might have contracts for `GET existing reservation` and `GET missing reservation`. A base class that always seeds `res-test-801` only serves the existing case. For multiple states, use intentional fixture methods or map base class configurations per test class/contract grouping so cases have independent preconditions.

Do not choose to change a 404 contract to 200 just because the test database contains the wrong record.

## 11. How does the Request DSL turn into a request operation?

The generator must translate each request component:

| DSL | What the generated test does |
|---|---|
| `method GET()/POST()/DELETE()` | Selects the HTTP method |
| `url '/api/...'` or `urlPath(...)` | Selects the path, query |
| `headers {...}` | Includes request headers in the HTTP call |
| `body(...)` | Serializes the request body |
| Request matchers | Used to match suitable requests for stubs; direction of values must be understood |
| Multipart/cookies | Builds the request per contract if supported by the DSL |

For example:

```groovy
request {
    method GET()
    urlPath('/api/reservations') {
        queryParameters {
            parameter 'orderId': 'ord-test-801'
            parameter 'status': 'RESERVED'
        }
    }
    headers {
        accept(applicationJson())
    }
}
```

The generated request must pass the exact query parameters, not simply compare a sample URL string.

If the request has a JSON body, values like `2`, `"2"`, `true`, and `"true"` can lead to different controller validation outcomes. Therefore, the contract source must preserve the exact types the consumer actually sends.

### 11.1. Do not equate request matching with response matching

In a request, the provider verifier usually sends concrete data to exercise the controller. In a response, the verifier compares the actual response against expectations. A matcher used to configure a stub on the consumer side is not necessarily equivalent to an assertion on the provider side. Always read the `consumer(...)`/`producer(...)` direction accurately according to your SCC version.

## 12. How does the Response DSL turn into assertions?

A response:

```groovy
response {
    status CREATED()

    headers {
        contentType(applicationJson())
        header('Location',
               '/api/reservations/res-test-801')
    }

    body(
        reservationId: 'res-test-801',
        status: 'RESERVED',
        quantity: 2
    )
}
```

will generate the corresponding assertion groups:

1. **Status assertion:** must be HTTP 201.
2. **Header assertions:** Content-Type must be JSON per the rule, Location must have the specified value.
3. **Body assertions:** read JSON fields/paths and compare by literal or matcher.
4. **Structural rules:** for example, a field must exist/have the right type, an array must satisfy the chosen matcher.

Do not infer that a valid JSON body means status/headers are also correct. A consumer may use `Location` to query the new resource; missing that header is still a breaking change even if the JSON body contains the ID.

### 12.1. Example of a cross-field mismatch between header and body

The provider returns:

```http
HTTP/1.1 201 Created
Location: /api/reservations/res-test-999
Content-Type: application/json

{"reservationId":"res-test-801","status":"RESERVED"}
```

If the contract requires Location to be exact `res-test-801`, the generated test will catch the discrepancy. If the contract uses overly broad matchers for Location and ID, each field may match individually without proving they are consistent. When relationships between fields matter, add an assertion/integration test for that invariant.

## 13. Matching rules change the generated assertion code

Exact matching fits fixed business statuses; regex/type matchers fit dynamic IDs or timestamps.

A response using `bodyMatchers`:

```groovy
response {
    status CREATED()

    headers {
        contentType(applicationJson())
    }

    body(
        reservationId: 'res-test-801',
        status: 'RESERVED',
        quantity: 2
    )

    bodyMatchers {
        jsonPath('$.reservationId',
            byRegex('res-[A-Za-z0-9-]+'))
        jsonPath('$.status',
            byRegex('RESERVED'))
        jsonPath('$.quantity',
            byType())
    }
}
```

Expected semantics:

| Path | Rule | What it checks |
|---|---|---|
| `$.reservationId` | Regex | ID has an acceptable format |
| `$.status` | Fixed regex | Status is strictly `RESERVED` |
| `$.quantity` | Type | Has a type compatible with the numeric example |

Be careful: `byType()` for quantity does not by itself prove quantity is positive, matches actual inventory, or relates properly to the request. `byRegex('.*')` for status could accept a new status that the consumer does not yet support. Contracts need to be tight enough to protect real requirements, not merely to avoid test failures.

### 13.1. Matchers do not replace semantic assertions

Certain invariants need additional tests:

- Response `quantity` equals the quantity actually reserved.
- `Location` contains the exact `reservationId` returned.
- `totalAmount` equals the sum of item amounts in a consistent currency unit.
- `expiresAt` is after `createdAt`.
- Event ID remains stable across retries/idempotency.

A JSONPath regex only checks shape; it does not prove business relationships across multiple fields.

## 14. Dynamic values: why are both consumer and producer sides needed?

In SCC, some values used for consumer-side stubs and provider-side assertions should not be identical literals.

For example, the provider generates reservation IDs dynamically. The consumer stub needs a stable example to test the client, while provider verification only needs the ID to match a format:

```groovy
response {
    status CREATED()

    headers {
        contentType(applicationJson())
    }

    body(
        reservationId: $(
            consumer('res-test-801'),
            producer(regex('res-[A-Za-z0-9-]+'))
        ),
        status: 'RESERVED'
    )
}
```

This is an example illustrating a dynamic property in Groovy DSL. The idea:

- **Consumer side of response:** the stub uses a predictable example.
- **Producer side of response:** the provider test uses a matcher instead of forcing the server to generate the exact literal.

The `value(...)`/`$(...)` overloads and matchers may differ across SCC versions; align with what the active generator supports. Another option is to keep static examples in `body` and write `bodyMatchers` for the response.

**In both requests and responses, consumer/producer direction must be read in context.** Do not copy a dynamic rule from a response to a request without understanding which side produces the data and which side verifies it.

## 15. YAML DSL can also generate provider tests

Contracts do not have to be written in Groovy:

```yaml
description: Read a reservation

request:
  method: GET
  url: /api/reservations/res-test-801
  headers:
    Accept: application/json

response:
  status: 200
  headers:
    Content-Type: application/json
  body:
    reservationId: res-test-801
    status: RESERVED
    quantity: 2
```

The plugin reads the YAML and converts it into a contract model to generate the corresponding code. In principle, both formats describing the same interaction should have the same meaning, although **matcher syntax, dynamic values, and feature support** may differ.

YAML is easy to review but has pitfalls:

- Quotes can affect how the parser interprets data types.
- `true`, `false`, `null`, numbers, and strings are not interchangeable.
- Date/time values may be interpreted differently by the parser if not quoted appropriately.
- Indentation determines structure.
- YAML JSONPath/matcher syntax is not Groovy syntax.
- Do not guess an unsupported field and let it be silently ignored.

### 15.1. Matchers in YAML

Example illustrating a common YAML matcher style:

```yaml
response:
  status: 200
  headers:
    Content-Type: application/json
  body:
    reservationId: res-test-801
    status: RESERVED
  matchers:
    body:
      - path: $.reservationId
        type: by_regex
        value: 'res-[A-Za-z0-9-]+'
```

You must verify your actual plugin version's support for `path`, `type`, and `value`. The goal is not forcing a choice between Groovy or YAML, but ensuring **the contract is interpreted and generated tests match expectations**.

## 16. Configuring a Gradle project for generated provider tests

With Gradle, the SCC Gradle plugin must be configured in the provider project. Conceptual example:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot'
    id 'org.springframework.cloud.contract'
}

dependencies {
    testImplementation(
        'org.springframework.cloud:spring-cloud-starter-contract-verifier'
    )
}

contracts {
    baseClassForTests =
        'com.example.inventory.contracts.ContractTestBase'
}
```

This example intentionally avoids pinning plugin/Boot versions: a real project must use a **compatible** combination of Spring Boot, Spring Cloud Release Train, and the SCC plugin. Additional dependency management and test framework/test mode configuration may be needed.

Typically the plugin provides tasks to generate contract tests, along with wiring into test source sets and the test lifecycle. Task names and how they hook into `test` or `contractTest` depend on the plugin version; check the configuration in use before designing a CI gate. **This lesson does not require running Gradle**; the example serves to explain the code generation workflow.

### 16.1. Contract paths and base class

Identify clearly:

- Which contract source root is being read?
- Which base class is used for generated tests?
- Where does generated source live in build output?
- Which test source set/task do generated tests belong to?
- Does the test runtime use MockMvc, WebTestClient, or real HTTP?
- How many contracts/interactions are discovered?
- Which task fails the build if a generated test fails?

If the generator finds no contracts due to a wrong directory, the build may still pass green without checking a single interaction. Tracking the count is an important operational safeguard.

## 17. Configuring the Maven plugin for the provider

With Maven, the SCC Maven plugin is usually declared alongside the base test class configuration. Illustrative structural example:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.springframework.cloud</groupId>
      <artifactId>spring-cloud-contract-maven-plugin</artifactId>
      <extensions>true</extensions>
      <configuration>
        <baseClassForTests>
          com.example.inventory.contracts.ContractTestBase
        </baseClassForTests>
      </configuration>
    </plugin>
  </plugins>
</build>
```

The plugin version can be configured in `pluginManagement` or declared explicitly per the project's dependency management; do **not** assume Maven automatically supplies a valid version when unconfigured. Plugin executions/goals bound to the Maven lifecycle must also match the SCC version in use.

Provider test dependencies may require the contract verifier starter, test framework, and HTTP test driver:

```xml
<dependency>
  <groupId>org.springframework.cloud</groupId>
  <artifactId>spring-cloud-starter-contract-verifier</artifactId>
  <scope>test</scope>
</dependency>
```

The project must resolve compatible dependency versions through a BOM/parent/dependency management. In a Maven workflow, source is generated and included in test compilation/test execution according to plugin configuration. Packaging the stub artifact is a separate step and does not replace test verification.

### 17.1. Generating code does not mean the code ran

Three distinct outcomes:

1. The plugin reads the contract and writes generated source.
2. Maven/Gradle compiles the generated source.
3. The test runner executes generated tests and checks the provider.

Only step 3 provides evidence of provider behavior. If generated test source exists but the test task is skipped or excludes the class, the provider has not been verified.

## 18. Code is generated into build output, do not edit by hand

Generated test source typically resides in a plugin-managed directory, such as under `build/` or `target/`. Exact names should be checked against your project/plugin configuration; do not treat example paths as an immutable API.

You should not edit generated Java source directly to "fix a test":

- Regeneration can overwrite the edits.
- Another build may produce different output.
- The committed source in Groovy/YAML remains wrong.
- Consumer/provider teams do not see the change in the contract source.

If expectations need to change, edit the contract source under review. If environment setup needs to change, edit the provider-controlled base class/fixture. If the generator is misconfigured, fix the plugin/testMode/version. **Generated source is a build product, not the source of truth.**

### 18.1. When should you inspect generated source?

Even without editing it, developers can inspect generated source when:

- A matcher behaves differently than expected.
- Dynamic `consumer/producer` direction is reversed.
- Header assertions are too strict or too loose.
- Test method/class names are hard to understand.
- Package/base class is not as expected.
- Contracts are parsed but no tests are generated.
- Migrating from Groovy to YAML or upgrading the SCC version.

This is a workflow diagnostic technique, not a reason to maintain a manual copy of generated tests.

## 19. How do generated tests run on a Spring Boot provider?

Suppose the provider has a controller:

```java
@RestController
@RequestMapping("/api/reservations")
class ReservationController {

    private final ReservationService reservationService;

    ReservationController(ReservationService reservationService) {
        this.reservationService = reservationService;
    }

    @PostMapping
    ResponseEntity<ReservationResponse> create(
            @RequestBody CreateReservationRequest request) {

        ReservationResponse created =
            reservationService.reserve(request);

        URI location = URI.create(
            "/api/reservations/" + created.reservationId()
        );

        return ResponseEntity.created(location)
            .body(created);
    }
}
```

The provider test sends POST according to the contract. Spring MVC handles routing and deserialization; the controller invokes the service; the response DTO is serialized to JSON; status and headers are constructed. The generated test observes the result and asserts.

With real REST APIs, note that:

- `@PostMapping` may require matching `consumes`/`produces`.
- Request validation may return 400 before the controller is invoked.
- Security filters may return 401/403 if a test identity is missing.
- Exception handlers may change the error status/body.
- A JSON naming strategy may turn `reservationId` into `reservation_id`.
- Jackson `null` inclusion may cause fields to disappear.
- The `Location` header may be generated as absolute/relative depending on configuration.
- The controller may return 200 instead of 201 if `ResponseEntity.created` is not used.

It is precisely these details that make provider verification more valuable than a unit test that only calls a Java method directly and compares DTOs.

## 20. Contract tests are not E2E tests

Provider-generated contract tests focus on the interaction boundary. They are usually faster than full-system end-to-end tests, but their scope is not the same.

| Test type | What needs to run? | Which bugs does it catch? |
|---|---|---|
| DTO/unit test | Specific class/method | Small mapping/logic bugs |
| Generated provider contract test | Provider boundary and contract assertions | Wrong HTTP method/path/status/header/body |
| Consumer stub test | Real client calling stub | Client mapping, error handling per contract |
| Integration test | Selected database/broker/dependencies | Transactions, serializers, persistence, network |
| E2E test | Multiple real services and workflows | Cross-service integration issues, orchestration |

A passing contract test does not prove that database migrations, message broker delivery, TLS, infrastructure routing, or deployment ordering are correct. Conversely, a passing E2E test for one happy path does not guarantee all consumer-specific contracts are compatible.

Test layers should complement one another, not compete to replace each other.

## 21. 200, 201, 204, and error responses produce different assertions

A generator checks more than just JSON bodies. For example:

| Scenario | Contract response | Key assertions |
|---|---|---|
| Successful read | 200 + Content-Type + JSON | Status, format, fields the consumer reads |
| Successful create | 201 + Location + JSON | Status, Location, and identifier |
| Async accepted | 202 + tracking ID | Do not assume the operation is already complete |
| Successful cancel | 204 without body | No response content |
| Validation fail | 400 + error code | Consumer identifies input error |
| Not found | 404 + error code | Consumer distinguishes missing resource |
| Conflict | 409 + business code | Do not confuse with retryable server error |
| Rate limit | 429 + Retry-After if committed | Client knows retry policy |

For each outcome, there is usually a separate interaction and an appropriate fixture. Do not try to create a single "any 2xx status" test when the consumer actually distinguishes 200, 201, 202, and 204.

### 21.1. Example of 204 without body

```groovy
Contract.make {
    description 'Cancel an existing reservation'

    request {
        method DELETE()
        url '/api/reservations/res-test-801'
    }

    response {
        status NO_CONTENT()
    }
}
```

The generated test must guard the corresponding 204 response. The client should not attempt to deserialize a JSON body. This is a real difference between 204 and 200 with a JSON response.

## 22. Generating multiple tests from multiple contract files

A provider typically has many scenarios:

```text
src/test/resources/contracts/
  reservations/
    createReservation.groovy
    invalidQuantity.groovy
    getReservation.groovy
    reservationNotFound.groovy
    cancelReservation.groovy
```

The generator processes supported interactions and creates corresponding tests. Depending on SCC version/configuration, the relationship between files and generated test classes/methods may differ. Do not assume "one file always equals exactly one test class" when designing a count policy.

Practical criteria:

- Every important business scenario must appear in the set discovered by the generator.
- Contract names are easy to trace when a test fails.
- Tests do not depend on execution order.
- Fixtures do not conflict.
- Changes in the number of generated tests are reviewed.
- Do not bypass failures by excluding tests or disabling the plugin.

### 22.1. Name scenarios after behavior

Prefer names like `returns404WhenReservationMissing` or `rejectsInvalidQuantity` over `contract1`. When CI fails, developers need to know which behavior broke without opening every file.

## 23. Stub generation is a parallel branch, not provider evidence

From the same contract source, SCC can generate stub mappings and package a stub artifact for consumer tests.

```mermaid
flowchart LR
    A[SCC Contract DSL] --> B[Generated provider tests]
    A --> C[Generated stub mappings]
    B --> D[Run on real provider boundary]
    C --> E[Stub JAR / Stub Runner]
    E --> F[Consumer client tests]
    D --> G[Provider-side evidence]
    F --> H[Consumer-side evidence]
```

A stub can return the exact `201`, `Location` header, and JSON body because all of it was written in the contract. That does **not** prove the real provider returns the same.

Example of a consumer using Stub Runner:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:inventory-service:4.2.0:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class OrderInventoryClientTest {
    // Call the real Inventory client against the stub server.
    // Assert the client reads status, Location, and body correctly.
}
```

The example above assumes Stub Runner dependencies, artifact coordinates, and repository are configured. It describes the stub consumption flow, not generated provider test code.

For reliable releases, both are required:

1. Provider tests verify the implementation against the contract.
2. Consumer tests verify the client works properly with the contract/stub.

## 24. Comparison with Pact: not the same code-generation mechanism

Pact also supports consumer-driven contract testing, but its workflow typically differs from SCC:

- Consumer tests use the Pact DSL and mock server to produce **Pact JSON** describing interactions.
- The consumer publishes the Pact tagged by application version to Pact Broker.
- The provider verifier fetches selected Pacts and **replays the interactions to verify the provider implementation**, usually via a test framework/verification engine.
- Provider CI publishes the verification result tagged by provider application version.
- Deployment gates can use `can-i-deploy` based on evidence stored in the Broker.

**Pact provider verification does not by default generate a Java/JUnit source file per Pact the way the SCC plugin generates tests from Groovy/YAML DSL.** It primarily interprets Pacts and executes verification through the integrated verifier.

| Aspect | Spring Cloud Contract | Pact |
|---|---|---|
| Primary input | Groovy/YAML contract source | Pact JSON produced by consumer tests |
| Generate provider Java tests | Signature mechanism of SCC verifier/generator | Not the default of Pact verification |
| Provider execution | Generated tests via JUnit/test framework | Pact provider verifier |
| Consumer stub | Generated mappings/JAR, Stub Runner | Pact mock server / stub workflow |
| Registry/version evidence | Git/artifact repository and CI governance | Pact Broker with versions and verification results |
| Contract selection | Contract source by project/config | Consumer version selectors/deployment records |
| Compatibility gate | Team builds process around generated tests and artifact versions | Broker `can-i-deploy` when metadata is sufficient |

If an organization uses both, an SCC generated test result must not be called an automatic Pact Broker verification. A separate integration is needed if you want to link the two sources of evidence.

## 25. How is provider test generation different for messaging?

SCC also supports messaging contracts. With HTTP, the generator knows the method/path and HTTP response; with messaging, it needs to know:

- Which trigger causes the producer to emit the message.
- Which channel/destination/topic is used.
- Message payload/headers.
- Consumer/producer expectations for the message.
- How to verify the message was published or received.

For example, a `ReservationCreated` event contract has no HTTP status 201; it needs assertions on event type, payload, and metadata. If the provider side does not emit the message in the test context, a generated messaging test cannot pass merely because the contract file exists.

Therefore, this lesson focuses on HTTP to explain the Java test generation process clearly. The architecture of input → code generation → provider execution → assertions remains similar, but the test driver, trigger, and fixtures differ.

## 26. CI/CD: preserving evidence from source to result

A provider CI pipeline can organize the following stages:

```text
1. Checkout provider source + contract revision.
2. Resolve pinned Spring/SCC toolchain versions.
3. Parse contracts and generate provider tests.
4. Compile generated tests and test base.
5. Start isolated provider test context + fixtures.
6. Execute all generated tests.
7. Fail build on mismatch or missing critical tests.
8. Generate/package stub artifact from same revision.
9. Publish immutable stub version from trusted build.
10. Record build, commit, contract revision and test result.
```

If using Pact in parallel:

```text
Consumer CI → Pact JSON → Pact Broker
Provider CI → selected Pact verification → Broker result
Deployment CI → can-i-deploy → actual deployment record
```

The two pipelines can complement each other, but neither should be assumed to automatically protect interactions that only exist in the other pipeline.

### 26.1. Inputs must be immutable

Verification evidence is meaningful when you know precisely:

- Provider source commit/application version.
- Contract source commit or immutable artifact version.
- SCC plugin and runtime dependencies.
- Generated test runner/framework mode.
- Test environment and fixture data.
- PASS/FAIL result and execution timestamp.
- Stub artifact digest/version if published.

If contract sources are fetched as "latest" from a continuously changing branch, two builds on the same provider commit can generate different tests. Prefer fixed versions/commits in release pipelines.

## 27. Failure scenarios and how to diagnose them

| Symptom | Likely cause | Remediation |
|---|---|---|
| No tests generated | Wrong contract path, source filter, DSL error | Check plugin input path and generated test count |
| Contract parsing fails | Groovy/YAML syntax or unsupported matcher | Check against DSL version and source |
| Generated source fails to compile | Wrong base class package, missing dependency | Check generated extends/imports and test classpath |
| Generated tests do not run | Source set/task skipped/excluded | Check test lifecycle configuration |
| 404 instead of 200 | Test state not seeded, wrong URL | Check fixture and request mapping |
| 401/403 instead of 200 | Test security not configured | Use valid test identity and separate security integration tests |
| 200 instead of 201 | Controller returns wrong status | Check `ResponseEntity` and contract semantics |
| Missing Content-Type | Different converter/produces | Check response serializer/content negotiation |
| JSONPath mismatch | Wrong nesting path or changed response shape | Compare actual JSON and contract path |
| Exact ID mismatch | Dynamically generated ID, literal locked in contract | Use an appropriate matcher |
| 204 has JSON | Controller still returns content | Fix implementation or contract per agreement |
| Passes individually, fails together | Shared fixture, clock, parallelism | Isolate state and time |
| Stub passes but provider fails | Stub reflects contract, provider code is incompatible | Do not treat stub PASS as provider verification |
| Behavior changes after plugin upgrade | Generator/template/DSL compatibility changed | Pin versions and review generated output |

Do not solve issues by disabling generated tests, changing every field's matcher to `.*`, or editing generated Java code directly. Fix the right layer: contract, plugin config, fixture, or implementation.

## 28. Common anti-patterns in test generation

### 28.1. Treating file generation as equivalent to verification

Generated and successfully compiled source might still never execute. Ensure the test runner actually runs them.

### 28.2. Testing only the happy path

A provider may return 201 correctly while returning 400/404/409 incorrectly. Consumers often depend on multiple error branches. Add contracts for realistic scenarios.

### 28.3. Mocking the entire provider to turn generated tests green

If the base class replaces the entire business/serializer path with a mock returning sample JSON, the test does not protect the implementation that needs protection.

### 28.4. Using literals for dynamic data

IDs, timestamps, and synthetic tokens may need matchers or a fixture clock. Unreasonable literals make tests brittle.

### 28.5. Overly broad matchers

`byType()` or regex `.*` does not prove a business enum/value is valid. When consumers branch on values, protect the specific value set.

### 28.6. Skipping security

A generated test running under a `permitAll` configuration may verify response shape but does not prove JWT signature/scope/authorization. Use dedicated security tests without embedding real secrets in contracts.

### 28.7. Letting artifacts contain PII or credentials

Contract response examples get placed into stub mappings or reports. Use synthetic data, test identities, and separate secret injection.

### 28.8. Managing multiple contract sources without an owner

When the same endpoint exists across Pact, SCC, and OpenAPI, choose a source of truth/ownership for each interaction; do not allow silent drift.

### 28.9. Editing generated source

This only treats the symptom; the next generation overwrites the change. Fix the contract source/base/config.

### 28.10. Failing to control generator versions

Upgrading the SCC plugin can change templates, matching behavior, or dependency compatibility. Pin versions, review output on upgrades, and keep build traceability.

## 29. Hands-on exercise: from Groovy contract to JUnit assertion

Suppose Inventory Service has endpoint `GET /api/stock/SKU-TEST-801`. The consumer needs:

- HTTP status 200 when the SKU exists.
- `Content-Type: application/json`.
- `sku` exactly equal to string `SKU-TEST-801`.
- `availableQuantity` is a number.
- `warehouseId` is a string matching `wh-...`.
- A 404 response with a business error code when the SKU does not exist.

### 29.1. First contract: SKU exists

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Read available stock of an existing SKU'

    request {
        method GET()
        url '/api/stock/SKU-TEST-801'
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
            sku: 'SKU-TEST-801',
            availableQuantity: 5,
            warehouseId: 'wh-test-01'
        )
        bodyMatchers {
            jsonPath('$.availableQuantity', byType())
            jsonPath('$.warehouseId',
                     byRegex('wh-[A-Za-z0-9-]+'))
        }
    }
}
```

### 29.2. Second contract: SKU does not exist

```groovy
import org.springframework.cloud.contract.spec.Contract

Contract.make {
    description 'Return 404 when a SKU is missing'

    request {
        method GET()
        url '/api/stock/SKU-MISSING-801'
    }

    response {
        status NOT_FOUND()
        headers {
            contentType(applicationJson())
        }
        body(
            code: 'SKU_NOT_FOUND',
            sku: 'SKU-MISSING-801'
        )
    }
}
```

### 29.3. Visualizing the generated tests

The test for the existing case must logically:

1. Send GET `/api/stock/SKU-TEST-801` with Accept JSON.
2. Check status 200.
3. Check JSON Content-Type.
4. Check `sku` is exact.
5. Check `availableQuantity` has the appropriate type.
6. Check `warehouseId` matches the regex.

The 404 test must send GET to the missing SKU, then verify status 404 and `code: SKU_NOT_FOUND`.

### 29.4. Preparing the provider test base

The test base creates the data:

- `SKU-TEST-801` exists, quantity 5, warehouse `wh-test-01`.
- `SKU-MISSING-801` does not exist.
- Data is reset between tests.
- Never call the production Inventory Service or use real warehouse/customer records.

### 29.5. Exercise completion criteria

- Contract sources are discovered by the generator.
- Generated test source contains methods/assertions matching both interactions.
- Test base compiles and runs in the proper context.
- Both contracts PASS against the conforming provider implementation.
- If the provider changes from 200 to 201, the GET test case fails.
- If `availableQuantity` changes to a string, the test fails per the rule.
- If `code` is removed from the 404 response, the test fails.
- Stub artifact is generated from the same contract revision and is versioned.
- Consumer client tests via Stub Runner successfully read the matching responses.
- No direct edits to generated Java code are needed.

**Note:** this is a guided practice exercise; running build or test commands is not required while authoring this documentation.

## 30. Operational checklist when using SCC provider test generation

- [ ] Consumer/provider boundary and ownership are finalized.
- [ ] Contracts describe requests/responses according to the semantics the consumer needs.
- [ ] All contract sources are located in a path read by the plugin.
- [ ] Groovy/YAML syntax is supported by the SCC version.
- [ ] Request method/path/query/headers/body are accurately defined.
- [ ] Response status/headers/body adequately protect behavior the consumer uses.
- [ ] Matchers are tight enough without unreasonably locking dynamic data.
- [ ] Responses with `null`, absent fields, empty arrays, and no-body are properly distinguished.
- [ ] Important errors (400/401/403/404/409/429) have interactions if the consumer handles them.
- [ ] Plugin/JDK/Boot/Spring Cloud versions are compatible and pinned.
- [ ] Base test class package/name matches the configuration.
- [ ] Test mode matching the MVC/WebFlux/HTTP boundary is selected.
- [ ] Generated source is included in test compilation.
- [ ] Generated tests actually execute, not skipped/excluded.
- [ ] Expected interaction/test count is checked.
- [ ] Provider tests run against the real implementation of the boundary being protected.
- [ ] Fixtures are independent, synthetic, repeatable, and parallel-safe.
- [ ] No access to production databases/services to seed tests.
- [ ] Authentication is simulated in a controlled manner with separate security tests.
- [ ] Every test failure is classified as parse/compile/runtime mismatch.
- [ ] Never edit generated source or relax matchers just to get a PASS.
- [ ] Stub generation is distinguished from provider verification.
- [ ] Stub JARs and generated reports contain no PII/credentials.
- [ ] Contract revision, provider version, and stub artifact version are traceable.
- [ ] CI fails when provider verification does not pass.
- [ ] Consumer tests fetch the right stub version and invoke the real client.
- [ ] If Pact is used, maintain a separate provider verification/Broker pipeline.
- [ ] Breaking changes are discussed with consumer owners before release.

## 31. Summary: the transformation chain and limits of evidence

The provider test generation process in Spring Cloud Contract can be remembered as the chain:

**Groovy/YAML contract → interaction model → generated Java/JUnit test → compile → set up provider state → invoke provider boundary → status/header/body assertions → CI result.**

Another branch from the same contract source produces **stub mappings/JAR** for consumer testing. Both branches must use the same revision to avoid having the consumer test against one contract while the provider verifies against another.

Keep in mind that **generating test code does not automatically equal successful testing**, and **green stubs do not prove the real provider is correct**. Only when generated provider tests execute against the implementation, with isolated fixtures and tight assertions, does the result serve as compatibility evidence for the described interactions. Combining this practice with versioning, ownership, consumer tests, Pact/Pact Broker where appropriate, and CI/CD gates helps Java/Spring teams catch contract-breaking changes before deployment.
