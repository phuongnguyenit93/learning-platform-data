# Verifying Controllers with MockMvc When Appropriate

**Pact provider verification** answers the question: *does the provider application produce requests/responses matching the contracts consumers depend on?* In Java/Spring, the most direct approach is starting an HTTP server and having Pact send requests through `HttpTestTarget`. Yet in some projects, the goal is only to verify **the Spring MVC layer's contract**: paths, HTTP methods, parameters, validation, status codes, headers, JSON serialization, and how controllers translate service results into responses. In those cases, **MockMvc** can check contracts faster without opening a real network port.

For Pact to use MockMvc, you need a **dedicated test target** for Spring MVC, typically `MockMvcTestTarget` in Pact JVM versions that support it. This lesson belongs to the **Pact with Spring** chapter in the Java/Spring contract testing module using **Pact, Pact Broker, and Spring Cloud Contract**. It focuses on the **"when appropriate"** condition: when MockMvc provides sufficient evidence, when an embedded HTTP server is mandatory, and how to avoid tests turning green because the real behavior needing verification was mocked away.

> **Key point:** Pact remains the contract-matching engine. MockMvc only replaces **how HTTP requests are delivered into Spring MVC**. Using MockMvc does not turn the test into an end-to-end test, nor does it guarantee that mocked dependencies actually work.

## 1. Running Scenario: Consumer Calling an Orders API

Suppose `checkout-service` (consumer) calls `order-service` (provider):

```http
GET /orders/ORD-42 HTTP/1.1
Accept: application/json
```

Response needed by the consumer:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ORD-42",
  "status": "PAID",
  "totalAmount": 125000
}
```

The consumer generates a Pact describing that interaction and publishes it to Pact Broker. The provider must fetch the Pact, prepare the "paid order" scenario, execute the request, and compare the real response.

There are two main directions:

```mermaid
flowchart TD
    P["Pact interaction from consumer"] --> V["Pact JUnit 5 provider verifier"]
    V --> T{"Choose test target"}
    T --> M["MockMvcTestTarget"]
    T --> H["HttpTestTarget / HttpsTestTarget"]
    M --> MVC["Spring MVC DispatcherServlet / Controller"]
    H --> NET["Real HTTP server on host:port"]
    NET --> MVC
    MVC --> R["Generated HTTP response"]
    R --> C["Compare against Pact matching rules"]
```

**Both can check the contract**, yet their execution paths and coverage differ. If the controller depends on a mocked service, MockMvc verification proves the controller/MVC mapping formats sample data properly, **not that the repository, database, or remote service works**.

## 2. What Does MockMvc Actually Do?

`MockMvc` is a testing tool for **Spring MVC without running an HTTP server over a socket**. It builds a simulated servlet-level request, passes it through the configured `DispatcherServlet`, controller, converters, exception handlers, and filters added to the test context, and returns the result for assertion.

When combined with Pact:

1. The Pact verifier reads the request from the interaction.
2. `MockMvcTestTarget` forwards that request to the configured `MockMvc` instance.
3. Spring MVC selects the handler and executes the controller.
4. MockMvc captures response status, headers, and body.
5. Pact compares that response against the contract's matching rules.

Because no real port is opened, MockMvc does not test TCP transport, TLS handshakes, hostnames, ingress, servlet container networking, or real proxy connections. It **can** check security/filter/serialization components **configured inside MockMvc**, yet you should not infer that every production configuration is present.

### Questions MockMvc Is Well-Suited to Answer

- Does Spring MVC map `GET /orders/ORD-42` to the right controller method?
- Are `@PathVariable`, `@RequestParam`, or `@RequestBody` bound as promised by the API?
- Does the controller return `200`, `404`, `400`, `415` appropriately for each interaction?
- Does Jackson serialize the DTO into the exact JSON field names and types the consumer needs?
- Do `@Valid`, `@ControllerAdvice`, message converters, and filters **loaded in the test** handle requests/exceptions properly?

These questions focus on the application's **web adapter**, so MockMvc can be a sensible testing level.

## 3. When to Choose MockMvc, and When Not To

| Criterion | MockMvc + Pact | Real HTTP Provider + Pact |
|---|---|---|
| Primary goal | Verify contract at the Spring MVC/controller layer | Verify contract through a running HTTP endpoint |
| Opens a TCP port? | No | Yes |
| Checks mapping/status/headers/JSON? | Yes, within the created MVC context | Yes, through a real web server |
| Checks Spring Security filters? | If filters/security are configured in the test | If security is enabled on the running app |
| Checks real DB connections? | Only if using real context/dependencies | Depends on how provider and dependencies are started |
| Checks TLS, ingress, gateway? | No | Possible if the target actually passes through those layers |
| Startup cost | Usually low with `@WebMvcTest` | Usually higher with embedded server/full app |
| Major risk | Over-mocking, passing while business behavior is broken | Slow setup, test data/network environment sensitivity |

**Prefer MockMvc** when the interface to protect is controller/MVC behavior, dependencies are replaced intentionally, and separate tests protect the replaced parts.

**Prefer an HTTP target** when the contract must reflect the **full application over the network**, such as verifying the real filter chain, servlet container configuration, request-level database integration, TLS, or proxy path rewriting.

Never judge MockMvc solely by "it's faster." The deciding question is: **are you cutting out the exact implementation responsible for the behavior the consumer depends on?**

## 4. Three Components Not to Confuse

| Component | Role | Where Used |
|---|---|---|
| Pact consumer `MockServer` | Simulates the provider for **consumer tests**, returning sample responses | Consumer side |
| Spring `MockMvc` | Executes requests through the **provider's** MVC layer | Provider side |
| Pact `MockMvcTestTarget` | Bridge between the Pact verifier and Spring MockMvc | Provider verification |

With `HttpTestTarget`, the Pact verifier calls a URL with a real host/port. With `MockMvcTestTarget`, the Pact verifier works through the test-injected `MockMvc`.

**Do not use the consumer's `MockServer` as the provider target**, as the test would merely compare the contract against the stub generated from that contract. And do not start `@SpringBootTest(RANDOM_PORT)` just to look up a port if the test intentionally uses portless `MockMvcTestTarget`.

## 5. Dependencies and Version Conditions

A Spring Boot project can declare the following test dependencies.

Maven (`pom.xml` snippet):

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>au.com.dius.pact.provider</groupId>
        <artifactId>junit5spring</artifactId>
        <version>REPLACE_WITH_PACT_JVM_VERSION</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Gradle Kotlin DSL:

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation(
        "au.com.dius.pact.provider:junit5spring:REPLACE_WITH_PACT_JVM_VERSION"
    )
}

tasks.test {
    useJUnitPlatform()
}
```

`REPLACE_WITH_PACT_JVM_VERSION` is only a placeholder. Choose a Pact JVM version compatible with your Java, Spring Boot, Spring Framework, and JUnit Jupiter versions. The `junit5spring` coordinates target Pact provider integration with Spring in releases providing that artifact; **the `MockMvcTestTarget` class/constructor must be checked against your exact chosen version**.

The examples below assume the project has:

- Spring MVC and Jackson for JSON responses.
- JUnit 5/JUnit Platform.
- Pact provider JUnit 5 with Spring integration and `MockMvcTestTarget`.
- A Mockito test bean mechanism matching the Spring generation in use.

Starting with Spring Framework 6.2/Spring Boot 3.4, many projects use Spring Test's `@MockitoBean` to replace a service bean with a Mockito mock. In older Spring Boot versions, `@MockBean` is common; do not copy the new annotation verbatim into an older project lacking the supporting dependency.

## 6. Designing a Production Controller Worth Verifying

We use a controller with clear HTTP mapping logic:

```java
@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderReader orderReader;

    public OrderController(OrderReader orderReader) {
        this.orderReader = orderReader;
    }

    @GetMapping("/{id}")
    public ResponseEntity<OrderView> findById(
            @PathVariable String id) {
        return orderReader.findById(id)
            .map(ResponseEntity::ok)
            .orElseGet(() -> ResponseEntity.notFound().build());
    }
}

public interface OrderReader {
    Optional<OrderView> findById(String id);
}

public record OrderView(
    String id,
    String status,
    long totalAmount
) {}
```

These classes are **illustrative application code** and should be placed in appropriate Java files/packages with corresponding Spring/JDK imports. Core details:

- Controller maps `GET /orders/{id}`.
- `@PathVariable` extracts the ID.
- Controller returns `200` with the DTO when the order is found.
- Controller returns `404` when the order is missing.
- Jackson is responsible for serializing `OrderView` to JSON.

In `@WebMvcTest`, we can replace `OrderReader` with a Mockito mock to focus on the controller's contract. Pact then verifies **MVC behavior based on mocked dependency responses**, without verifying the real DB/query behind `OrderReader`.

## 7. Consumer Pact: Defining the Interaction Before Provider Verification

An example consumer interaction:

```java
@Pact(consumer = "checkout-service", provider = "order-service")
RequestResponsePact paidOrder(PactDslWithProvider builder) {
    PactDslJsonBody body = new PactDslJsonBody()
        .stringValue("id", "ORD-42")
        .stringValue("status", "PAID")
        .integerType("totalAmount", 125000L);

    return builder
        .given("order ORD-42 is paid")
        .uponReceiving("checkout reads a paid order")
        .path("/orders/ORD-42")
        .method("GET")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(body)
        .toPact();
}
```

This snippet belongs to the **consumer Pact test**; appropriate Pact consumer imports and dependencies are assumed. It states the request, provider state, and expected response. Once the consumer test runs against Pact `MockServer`, the Pact file is generated and can be published to the Broker.

During provider verification, **do not re-run the `@Pact` method as a controller unit test**. The provider reads the Pact published by the consumer, sets up `@State`, and executes the request through the test target.

The matcher `integerType("totalAmount", 125000L)` has an example of 125000, yet expects the provider to return an integer type. Conversely, `status = PAID` is an exact value the consumer relies on in this interaction. Choose matchers based on what the consumer depends on, never relaxing them just to make controller tests pass.

## 8. Provider Verification with `@WebMvcTest` and `MockMvcTestTarget`

The next example focuses on an **MVC slice** of `OrderController`. This is the standard structure for connecting Pact with MockMvc:

```java
import au.com.dius.pact.provider.junit5.PactVerificationContext;
import au.com.dius.pact.provider.junit5.PactVerificationInvocationContextProvider;
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.State;
import au.com.dius.pact.provider.junitsupport.loader.PactFolder;
import au.com.dius.pact.provider.spring.junit5.MockMvcTestTarget;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import java.util.Optional;

import static org.mockito.Mockito.when;

@Provider("order-service")
@PactFolder("pacts")
@WebMvcTest(controllers = OrderController.class)
class OrderControllerPactTest {

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    OrderReader orderReader;

    @BeforeEach
    void setUpTarget(PactVerificationContext context) {
        context.setTarget(new MockMvcTestTarget(mockMvc));
    }

    @State("order ORD-42 is paid")
    void paidOrderExists() {
        when(orderReader.findById("ORD-42"))
            .thenReturn(Optional.of(
                new OrderView("ORD-42", "PAID", 125000L)
            ));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyInteraction(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

**Example assumptions:** The project uses a Spring version supporting `@MockitoBean`; Pact JVM provides `MockMvcTestTarget` and the JUnit 5 classes in the namespaces above; the Pact file resides where `@PactFolder("pacts")` expects it; and no custom authentication policy blocks requests in the example. If the application has security, configure an appropriate test identity or authentication rather than disabling filters arbitrarily.

### Step-by-Step Walkthrough

1. `@WebMvcTest(OrderController.class)` loads an MVC test slice focused on the selected controller.
2. Spring provides a `MockMvc` configured for the slice.
3. `@MockitoBean OrderReader` supplies the controller's dependency without needing a real database.
4. `@Provider("order-service")` identifies the provider name recorded in the Pact.
5. `@PactFolder("pacts")` points the verifier to a local Pact source; replace with `@PactBroker` in Broker-backed projects.
6. `@BeforeEach` calls `context.setTarget(new MockMvcTestTarget(mockMvc))` to route Pact interactions through MockMvc.
7. `@State(...)` prepares what the controller's dependency returns for the scenario.
8. `@TestTemplate` with `PactVerificationInvocationContextProvider` generates one invocation per interaction.
9. `context.verifyInteraction()` runs the verification; annotations alone without calling verify can leave the test checking nothing useful.

**Always inspect the count of executed interactions in test output.** A "BUILD SUCCESS" where no Pacts were found or zero invocations ran is not compatibility evidence.

## 9. Scope of `@WebMvcTest`: Fast by Intentionally Trimming the Context

`@WebMvcTest` loads Spring MVC configuration—typically controllers, MVC infrastructure, serializers, converters, validation, and controller advice/filters matched by scanning/configuration. It **does not load the full application** like `@SpringBootTest`; services, repositories, clients, and many business beans may not be created.

For example, the controller requires `OrderReader`, which `@WebMvcTest` omits, so the test must supply a mock, fake, `@Import`, or suitable test bean configuration.

This creates two possibilities:

- **Helpful:** If you need to protect the controller's HTTP contract and `OrderReader`'s internal behavior is tested separately, you get a fast, isolated provider verification test.
- **Dangerous:** If the consumer relies on how the service queries the database or checks permissions, yet the test mocks that very service, Pact only verifies that the controller received a valid DTO and serialized it.

In other words, **MockMvc provider verification does not automatically mean full-provider verification**. Always make the pipeline's verification scope explicit.

### Typical Scope Table

| Component | `@WebMvcTest` + mocks | `@SpringBootTest` + MockMvc | `@SpringBootTest(RANDOM_PORT)` + HTTP target |
|---|---|---|---|
| Request mapping, JSON serialization | Yes | Yes | Yes |
| Controller advice/validation | If loaded | Usually yes when app is configured properly | Per running app config |
| Real service logic | Usually mocked/not loaded | Can be present | Can be present |
| Real repository/database | Usually no | Depends on test setup | Depends on test setup |
| Filter/security chain | Depends on slice test | Depends on `MockMvc` config | Per started app server |
| Network/embedded HTTP server | No | Not needed with MOCK environment | Yes |
| TLS, servlet container networking, gateway | No | No | Only if test path actually traverses them |

Never judge a test merely by `@WebMvcTest` or `@SpringBootTest`: examine **which beans are replaced with test doubles, which filters are active, and which target receives the request**.

## 10. Provider State: Consumer `given` and Provider `@State`

In the consumer Pact:

```java
.given("order ORD-42 is paid")
```

In the provider `@WebMvcTest`:

```java
@State("order ORD-42 is paid")
void paidOrderExists() {
    when(orderReader.findById("ORD-42"))
        .thenReturn(Optional.of(
            new OrderView("ORD-42", "PAID", 125000L)
        ));
}
```

State names must match. Here, however, **the state handler only configures a Mockito mock**. It does not insert an order into a database. That is acceptable if the goal is **the MVC mapping/response contract**.

In full-context verification, a state handler can replace stubbing with a real fixture:

```java
@State("order ORD-42 is paid")
void paidOrderExists() {
    orderFixture.ensurePaidOrder("ORD-42", 125000L);
}
```

`orderFixture` is an application-defined helper. When using a real database, account for transaction visibility, commit/flush, cleanup, and isolation.

**Do not let a state handler silently "fix" responses by mocking controller methods or bypassing the serializer.** Pact must invoke the actual HTTP controller/serialization path that consumers depend on.

## 11. Provider State for a 404 Error

A contract often includes a not-found branch:

```text
Given: order ORD-404 does not exist
When:  GET /orders/ORD-404
Then:  404 Not Found
```

In an MVC slice, the state handler is:

```java
@State("order ORD-404 does not exist")
void missingOrder() {
    when(orderReader.findById("ORD-404"))
        .thenReturn(Optional.empty());
}
```

The controller returns `ResponseEntity.notFound()` on `Optional.empty()`. The Pact verifier captures the response via `MockMvcTestTarget` and checks status `404`.

This pattern tests **the HTTP mapping decision** when the service returns "not found"; it does not verify that the repository query actually finds the right order or sees committed data.

If the API defines a standard `application/problem+json` error body or custom `ErrorResponse`, include it in the Pact and ensure the relevant `@ControllerAdvice`/exception handler is loaded. Not every app returns the same error format by default.

## 12. Validation, `@RequestBody`, and Converters: Where MockMvc Adds Value

Suppose the provider also has an endpoint:

```http
POST /orders HTTP/1.1
Content-Type: application/json

{
  "customerId": "CUS-7",
  "quantity": 2
}
```

Controller:

```java
public record CreateOrderRequest(
    @NotBlank String customerId,
    @Min(1) int quantity
) {}

@PostMapping
ResponseEntity<CreateOrderResponse> create(
        @Valid @RequestBody CreateOrderRequest request) {
    CreateOrderResponse created = service.create(request);
    return ResponseEntity.status(HttpStatus.CREATED)
        .body(created);
}
```

MockMvc can run Spring MVC argument resolution, body conversion, and Bean Validation when configured properly. Things Pact can verify include:

- Is JSON input bound into the DTO per the contract?
- Does a request missing a required field return `400` (or the API's promised status)?
- Is an invalid `Content-Type` rejected appropriately?
- Are the `201` response and JSON fields generated with the right names/types?
- Does controller advice convert exceptions into an error envelope the consumer can parse?

Still, if `service.create(...)` is mocked, the MockMvc Pact test does not prove business validation inside the service. For domain-dependent rules (purchase limits, ownership, stock availability), add component/integration tests or use full-context verification.

## 13. Spring Security: Do Not Strip Filters to Turn Tests Green

A common issue is `@WebMvcTest` returning `401` or `403` even though the Pact expects `200`. The cause may be active Spring Security filters while the contract request lacks valid credentials.

**Do not reflexively fix this with `@AutoConfigureMockMvc(addFilters = false)`**, especially when consumers rely on authentication/authorization behavior. Doing so can omit critical HTTP behavior.

Deliberate approaches:

1. Use a **test identity** fitting the contract's conditions without embedding production tokens in the Pact.
2. Configure Spring Security test support (e.g., Spring Security Test) and a test authentication context for the scenario if architecture permits.
3. Keep filters loaded in MockMvc and verify responses for `401/403` scenarios if the consumer handles them.
4. If contract scope intentionally excludes security, state that boundary explicitly and maintain standalone security tests; do not call it full-stack provider verification evidence.

A `200` assertion is only useful when the request traverses a security configuration representative of what consumers encounter. Some test security contexts bypass over-the-wire token validation; define the exact boundary tested.

## 14. Choosing `@SpringBootTest` + `@AutoConfigureMockMvc` When More Real Beans Are Needed

You do not have to use `@WebMvcTest` to combine Pact and MockMvc. When you want to run more Spring Boot components **still without a real HTTP port**, you can use:

```java
@Provider("order-service")
@PactFolder("pacts")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureMockMvc
class FullContextMockMvcPactTest {

    @Autowired
    MockMvc mockMvc;

    @Autowired
    OrderFixture orderFixture;

    @BeforeEach
    void configure(PactVerificationContext context) {
        context.setTarget(new MockMvcTestTarget(mockMvc));
    }

    @State("order ORD-42 is paid")
    void preparePaidOrder() {
        orderFixture.ensurePaidOrder("ORD-42", 125000L);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

The example assumes `OrderFixture` is defined in test configuration or the application context. `webEnvironment = MOCK` allows Spring MVC to be tested via MockMvc without a socket server.

**Advantage:** More real beans/services are loaded, avoiding mocking out critical behavior.

**Limitation:** Still lacks real TCP/TLS transport. Furthermore, a full context may initialize DB connections, schedulers, message listeners, or environment-dependent clients; isolate and control them. When services open outbound connections during tests, MockMvc does not automatically turn those connections into mocks.

## 15. Switching to `HttpTestTarget` When a Real HTTP Server Is Required

If the goal is provider contract verification over HTTP, use Spring Boot's embedded server with `RANDOM_PORT`:

```java
@Provider("order-service")
@PactFolder("pacts")
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class HttpOrderProviderPactTest {

    @LocalServerPort
    int port;

    @Autowired
    OrderFixture fixture;

    @BeforeEach
    void configure(PactVerificationContext context) {
        context.setTarget(
            new HttpTestTarget("localhost", port, "/")
        );
    }

    @State("order ORD-42 is paid")
    void paidOrder() {
        fixture.ensurePaidOrder("ORD-42", 125000L);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

With an HTTP target, Pact sends requests over a real port, testing the embedded server, filter chain, and application under test configuration. When endpoints require TLS, use an HTTPS target suitable for your **Pact JVM version** and configure certificates/truststores accordingly.

You do not necessarily have to run both MockMvc and HTTP verification for every interaction. Choose the level suited to your risks and existing test suite:

- MockMvc for clear, fast, isolated MVC contracts.
- HTTP target for critical endpoints requiring full wiring verification or transport-level behavior checks.
- Dedicated integration tests for DBs, brokers, gateways, TLS, retries, and properties beyond Pact matchers.

## 16. A Pragmatic Decision for Java/Spring Teams

Consider three tiers:

| Tier | Configuration | Suitable When |
|---|---|---|
| **MVC slice** | `@WebMvcTest` + `MockMvcTestTarget` | Contract depends mainly on mapping, DTOs, validation, and error mapping |
| **Full Spring context without network** | `@SpringBootTest(MOCK)` + `@AutoConfigureMockMvc` + `MockMvcTestTarget` | Want to retain real beans without opening a socket |
| **HTTP provider** | `@SpringBootTest(RANDOM_PORT)` + `HttpTestTarget`/HTTPS target | Contract requires verifying endpoints over a real network stack |

There is no single right choice for every project. A controller returning a simple DTO may fit an MVC slice; an authentication gateway, a service relying on complex serialization, or filter-chain login will need fuller testing.

### Questions Before Choosing MockMvc

1. Which behaviors does the consumer depend on?
2. Does the MockMvc test context include **the exact components producing those behaviors**?
3. Which dependencies are mocked, and do separate tests protect them?
4. Which exact requests/responses does the Pact file verify?
5. Are there any risks that only appear on the HTTP server/ingress?
6. For **what scope** will the published provider verification result serve as evidence?

If the team cannot answer questions 2 and 3, a MockMvc Pact test easily creates a false sense of security.

## 17. The Risk of "Setting Your Own Expectation and Returning It Yourself"

A misleading pattern:

```java
@State("order ORD-42 is paid")
void state() {
    when(orderReader.findById("ORD-42"))
        .thenReturn(Optional.of(
            new OrderView("ORD-42", "PAID", 125000L)
        ));
}
```

Pact also expects those exact fields. A passing test proves:

- Spring MVC routes correctly to the controller.
- The controller calls its dependency with the scenario's ID.
- The DTO is serialized into a response satisfying Pact.

Yet it **does not prove**:

- `OrderReader` actually locates order `ORD-42`.
- The service computes `totalAmount` properly from line items.
- The database schema/query handles production data accurately.
- Service-layer authorization logic works if the service was mocked.

This is not a ban on Mockito; it is a reason to **state the scope of evidence accurately**. If the real risk is "repository mapping drops `totalAmount`," an MVC slice with mocked repositories/services will not catch it, so add tests hitting the real repository or HTTP integration.

## 18. How Do Pact Body Matchers Still Work?

MockMvc and HTTP targets are two ways of **executing requests**. Matching rules in Pact do not vanish just because MockMvc is used.

For example, the consumer declared:

```java
PactDslJsonBody body = new PactDslJsonBody()
    .stringValue("id", "ORD-42")
    .stringValue("status", "PAID")
    .integerType("totalAmount", 125000L);
```

The provider returns:

```json
{
  "id": "ORD-42",
  "status": "PAID",
  "totalAmount": 200000
}
```

With an integer matcher on `totalAmount`, this field alone may still pass because the value is an integer; yet if the consumer depends on the exact amount of a specific order, a type-only matcher fails to protect the business relationship. Use exact values, clear provider states, or additional domain tests as agreed.

If the provider returns:

```json
{
  "id": "ORD-42",
  "status": "CANCELLED",
  "totalAmount": "125000"
}
```

then `status` violates the exact matcher and `totalAmount` violates the JSON integer type. MockMvc can help catch Jackson/DTO bugs that turn `totalAmount` from a number into a string, provided the slice uses the production serializer.

**Never loosen a matching rule just to turn a slice test green** when the provider broke something the consumer needs.

## 19. Headers and Status Codes: Pact Checks MVC-Generated Responses

Beyond JSON bodies, Pact can compare:

- HTTP status `200`, `201`, `400`, `404`, etc.
- `Content-Type` and other headers the consumer depends on.
- Request method, path, query, headers, and request body.
- Error responses with fixed formats or appropriate structural matchers.

For instance, with a controller returning `ResponseEntity.status(HttpStatus.CREATED)`, MockMvc can produce status `201` for Pact to match. If `@RestControllerAdvice` turns `MethodArgumentNotValidException` into an `application/problem+json` body, MockMvc can run that path when the advice is loaded.

However, some headers may be added by a **proxy/gateway/server container** rather than the controller. MockMvc will not generate them automatically. Never write a MockMvc Pact provider test and claim you verified a `Strict-Transport-Security` header added by production ingress. When headers come from infrastructure layers, pick the corresponding test target and environment.

## 20. Common Issues with `@WebMvcTest`

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `NoSuchBeanDefinitionException` for a service | MVC slice does not load service dependencies | Add `@MockitoBean`, fake, or appropriate `@Import` |
| Pact finds no interactions | Wrong `@Provider` or Pact source | Check provider name and Pact source |
| `MockMvcTestTarget` class not found | Wrong artifact, Pact version, or import | Use a compatible Pact provider Spring/JUnit 5 artifact |
| Test starts but runs 0 interactions | Missing `@TestTemplate`/Pact invocation provider or selector | Check test report and Pact source configuration |
| `401` or `403` instead of `200` | Spring Security is active but test lacks credentials | Configure suitable test authentication |
| `404` on all endpoints | Wrong path, controller not loaded, different context path | Check Spring MVC mappings and Pact request |
| `400` on valid consumer JSON body | Binding/validation error or differing DTO format | Check request converters, validation, DTO |
| `415 Unsupported Media Type` | Request `Content-Type` unsupported by controller | Align contract with `consumes`/converters |
| Body missing fields | DTO serialization or service mock | Check `ObjectMapper`, record/getters, and expectations |
| Pact state does not run | `given` differs from `@State` name or handler unregistered | Sync names, inspect extension |
| Error JSON differs from production | Custom `@ControllerAdvice` or `ObjectMapper` not loaded | Import/configure real beans in slice or choose full context |
| MockMvc Pact passes, staging HTTP fails | Different filters/container/gateway/service wiring | Add suitable HTTP integration/provider verification |

With binding errors, distinguish **the controller receiving the wrong request** from **incorrectly configured matching rules**. Do not edit Pact expectations before inspecting the real request produced by the consumer and the real response produced by the provider.

## 21. `@ControllerAdvice`, Custom Jackson, and Filters

An MVC slice can behave differently from production if the project uses customized MVC configuration:

- Custom `ObjectMapper`/Jackson modules, property naming strategies, date/time formats.
- `@ControllerAdvice` or exception resolvers from other packages.
- Custom `HandlerMethodArgumentResolver` or interceptors.
- Security filter chains or CORS filters.
- Custom message converters for XML, protobuf, CSV, or binary.
- Locale/timezone configuration affecting response formatting.
- Custom context paths or servlet paths.

When Pact expectations depend on these components, confirm they are **actually loaded** in the MockMvc target. Use `@Import` or test configurations to bring required config into the slice. If the list of required imports grows too large, `@SpringBootTest` or an HTTP target may be easier to maintain.

**Never create a separate `ObjectMapper` in tests** with settings differing from production just to pass Pact. The goal is to protect the serialization that consumers actually see.

## 22. Multipart, Streaming, and Binary: Consider Before Choosing

MockMvc can test Spring MVC multipart handling and byte responses within servlet mock limits. Yet an upload/download contract may require verifying:

- Multipart boundaries produced by a real HTTP client.
- Maximum request size limits enforced by the servlet container/proxy.
- Streaming/chunked encoding and disconnects.
- Real file storage, temp file handling, and cleanup.
- Range requests, compression, or TLS transport.

Such properties may go unverified by MockMvc, even if `@WebMvcTest` parses parts and the controller returns the right status. For ordinary contracts depending only on **part names, media types, and response status**, MockMvc can help if your Pact target/spec/version handles multipart forwarding properly. For transport behavior, use HTTP integration tests or server-based verification.

Do not assume every Pact JVM version has multipart/binary matchers identical to JSON bodies. Verify matcher and target capabilities before claiming full file upload/download coverage.

## 23. Provider State and Data: Avoiding Race Conditions

`@State` normally prepares a specific scenario prior to a Pact interaction. In an MVC slice, mock stubbing is fast, yet watch state across runs:

- Mockito mocks may be reset per Spring Test lifecycle; do not rely on stubs left over from a previous interaction.
- Never use static/shared stub state across multiple test classes.
- If one Pact interaction expects `PAID` and another expects `PENDING`, stubs must reflect each state accurately.
- When using a real repository/full Spring context, use dedicated fixture IDs/namespaces to prevent contention.
- Never rely on uncontrolled seeded data.
- If HTTP requests on the server thread use a separate transaction, `@Transactional` on the JUnit test does not automatically solve visibility/rollback.

For example, a Pact with two `given` states:

```text
given: "order ORD-42 is paid"
given: "order ORD-404 does not exist"
```

These are **two states for two separate interactions** in this example, not a requirement to run simultaneously inside one interaction. Without isolation, the first state's stub can pollute the second expectation.

State handler names should express business conditions without leaking internal database mechanics. That allows consumers and providers to evolve implementations independently.

## 24. Connecting Pact Broker and Deployment Decisions

A common workflow:

```mermaid
flowchart TD
    C["Consumer test creates Pact"] --> P["Publish Pact + consumer version"]
    P --> B["Pact Broker"]
    X["Provider build + test context"] --> V["Pact JUnit 5 verification"]
    B --> V
    V --> M["MockMvcTestTarget or HttpTestTarget"]
    M --> R["Real response from tested layer"]
    R --> Q["Matching rules"]
    Q --> Y["Publish verification + provider version"]
    Y --> B
    B --> D["Evaluate deployment readiness"]
```

The pipeline needs to:

1. Run consumer tests to produce versioned Pacts.
2. Fetch the right Pacts for the provider build from the Broker or a unified source.
3. Run provider verification with a target matching the verification scope.
4. Confirm **interactions actually ran**; avoid false success from "0 tests."
5. Publish verification under the specific **provider version**.
6. Use Broker data and `can-i-deploy` to evaluate whether a version combination has compatibility evidence.
7. Run other tests for parts omitted by MockMvc tests: repositories, security, message brokers, TLS/gateways.

**Pact Broker does not automatically know which services a MockMvc slice mocked.** Verification results in the Broker must be interpreted accurately by the engineering team. If mocked parts carry significant risk, add tests or upgrade the target to HTTP before trusting deployment results.

## 25. Distinguishing from Spring Cloud Contract

Spring Cloud Contract (SCC) also supports testing providers in Spring MVC/MockMvc, yet uses its own **contract DSL, verifier plugin, and test generation mechanism**. Pact's `MockMvcTestTarget` cannot directly replace the SCC verifier.

| Need | Pact + MockMvc | Spring Cloud Contract |
|---|---|---|
| Contract source | Pact consumer interactions | SCC DSL managed by team workflow |
| Invoking MVC layer | `MockMvcTestTarget` in JUnit 5 provider | Generated tests can use MockMvc per test mode |
| Result validation | Pact matching rules | Matchers/expectations in SCC DSL |
| Stubs for consumer | Pact `MockServer` in consumer tests | Generated SCC Stub Runner/stubs |
| Result tracking across consumer/provider versions | Pact Broker | Versioned artifacts/stubs, team CI and workflow |
| Provider fixtures | Pact `@State` | SCC base-test/fixture configuration |

Both solutions can coexist in an organization, provided boundaries remain clear. Do not use Pact's `@State` to replace SCC test setup without an explicit integration mechanism.

## 26. Exercise: Choosing Targets for Three Cases

### Scenario A — Simple Order Lookup API

The controller returns `OrderView` from `OrderReader`. Lookup/read logic is already tested separately via component tests against a database. Primary contract risks are path, JSON field names, and status codes.

**Appropriate choice:** `@WebMvcTest` + `MockMvcTestTarget` with controlled fakes/mocks. Provider verification stays fast and isolated while explicitly documenting its scope.

### Scenario B — API with JWT Filter and Tenant Authorization

The controller relies on tokens, security filters, a service resolving the tenant, and a real repository. Consumers must distinguish `200`, `401`, and `403`.

**Appropriate choice:** Prefer a fuller configuration with Spring Security and appropriate test auth; full-context MockMvc can be used if filters and authorization logic are truly active. If transport/end-to-end app verification is needed, choose an HTTP target. Never disable filters just to get `200`.

### Scenario C — Downloading a PDF File Through HTTPS Ingress

The application generates a PDF behind a reverse proxy with path rewrites and size limits; clients require a valid PDF body and correct download headers.

**Appropriate choice:** MockMvc can test the controller and response bytes at the component level, yet additional integration/HTTP tests via an appropriate target are needed for TLS, ingress, streaming, proxy-added headers, and real file structure. Do not treat the MockMvc slice as complete evidence.

### Debugging Exercise

Initial code:

```java
@Provider("order-service")
@WebMvcTest(OrderController.class)
class OrderProviderTest {
    @Autowired MockMvc mockMvc;

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

**Missing pieces that may need to be added:**

- Pact source (`@PactFolder` or `@PactBroker` per project).
- `@BeforeEach` registering `new MockMvcTestTarget(mockMvc)`.
- Dependency beans required by the controller; they will not exist by assumption.
- `@State` handlers corresponding to `given` clauses in the Pact.
- Authentication/exception-handler configuration if the controller depends on them.
- Reporting confirming interactions were actually verified.

When adding these, verify responses are produced **through the real controller**, not another HTTP stub.

## 27. Checklist Before Using MockMvc for Provider Contract Verification

- [ ] Clearly defined whether the **scope to prove** is the MVC layer or the full HTTP provider.
- [ ] Pact source and `@Provider` match actual consumer/provider names.
- [ ] Pact provider Spring/JUnit 5 dependency supports `MockMvcTestTarget`.
- [ ] JUnit 5 `@TestTemplate`/`PactVerificationInvocationContextProvider` actually executes.
- [ ] `MockMvc` is injected by Spring or built with proper MVC components; target is registered before `verifyInteraction()`.
- [ ] `@State` handlers mirror `given` clauses and prepare fixtures matching interactions.
- [ ] `@WebMvcTest` includes controllers, advice, converters, filters, and validation the contract depends on.
- [ ] Every mocked dependency has been checked to ensure critical risks are not hidden.
- [ ] Spring Security is not arbitrarily disabled to avoid `401/403`.
- [ ] Consumer `MockServer` is not used as the provider target.
- [ ] MockMvc is not treated as a test of sockets, containers, gateways, HTTPS, or brokers.
- [ ] With full-context MockMvc, external databases/queues/clients and setup/cleanup are controlled.
- [ ] On failure, distinguish missing beans, request mapping, body mismatch, state, and security errors.
- [ ] Actual interaction count, Pact source, provider version, and verification results are recorded.
- [ ] Relevant contracts are verified and results published under the right version if using Pact Broker.
- [ ] Separate tests exist for areas MockMvc does not cover, especially real services/repositories, security, and networking.

**Takeaway:** Verifying controllers with **MockMvc** is a helpful option when contracts focus on **Spring MVC behavior** and the team intentionally controls mocked dependencies. Pact's `MockMvcTestTarget` feeds provider verification requests into MockMvc and compares responses against the Pact without opening a real HTTP port. When consumers depend on service behavior, databases, production filters, TLS, or gateways, expand the test context or switch to `HttpTestTarget`/HTTPS targets and suitable integration tests. Choosing the right verification boundary gives Pact Broker and CI/CD **trustworthy compatibility evidence**, rather than merely a fast green test.
