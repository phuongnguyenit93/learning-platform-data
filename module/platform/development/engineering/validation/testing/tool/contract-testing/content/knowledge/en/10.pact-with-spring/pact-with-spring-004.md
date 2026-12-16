# WebFlux and WebTestClient Support Scope by Version

In **Java/Spring** projects using Pact, the phrase "WebFlux support" easily leads to an overly broad conclusion: because the application uses `WebFlux` and can be tested with `WebTestClient`, people assume Pact will automatically verify every interaction over `WebTestClient`. In practice, you must distinguish **Spring's reactive programming model**, **Spring's HTTP test utilities**, **Pact consumer tests**, and **Pact provider verification**. They can work together, yet they are neither the same API nor the same guarantee scope.

For example, `order-service` writes a controller returning `Mono<OrderDto>`. Provider verification can start a **real HTTP server** in Spring Boot on a dynamic port and let Pact JVM send HTTP requests to it. Pact does not necessarily need a special `WebTestClient` hook: Pact only needs an HTTP target served by the provider. Conversely, `WebTestClient.bindToApplicationContext(...)` tests controllers in-memory very well, yet **does not by default create or run Pact provider verification**.

The scope of this lesson is to identify the right test path, recognize limitations across **Spring Boot/Spring Framework, Pact JVM, Pact Specification, and test integration versions**, and organize compatibility evidence when publishing Pacts to **Pact Broker** and integrating with CI/CD. Never label a version-support table as "official" without checking release notes and your project's actual dependencies.

## 1. Five Components Often Lumped Together as "WebFlux Testing"

| Component | Actual Role | Should Not Be Mistaken For |
|---|---|---|
| **Spring WebFlux** | Reactive web framework, including annotated controllers, functional routes, and request/response processing | A contract testing library |
| **WebClient** | Reactive HTTP client used by an application to call other services | Pact mock server or verification tool |
| **WebTestClient** | Spring's test HTTP client, which can bind to a real server or in-memory web handlers | An automatic Pact provider verifier |
| **Pact JVM consumer** | Declares interactions, runs consumer against Pact mock server, and generates Pact JSON | Proof that the real provider conforms |
| **Pact JVM provider** | Reads Pacts and verifies interactions against a provider target | A `WebTestClient` assertion or general business logic test |

The same service can be a **consumer** when calling another service's API with `WebClient`, and a **provider** when serving endpoints with WebFlux. These two roles lead to two different Pact strategies.

```mermaid
flowchart TB
  subgraph Consumer["Pact consumer test"]
    S["Application logic"] --> WC["Real WebClient"]
    WC --> PM["Pact mock server"]
    PM --> PJ["Pact JSON"]
  end
  PJ --> PB["Pact Broker"]
  subgraph Provider["Pact provider verification"]
    PV["Pact JVM verifier"] --> HT["HttpTestTarget"]
    HT --> RS["Real Spring Boot HTTP server"]
    RS --> WF["WebFlux handler / controller"]
  end
  PB --> PV
  WT["WebTestClient"] -->|"Separate Spring test<br/>in-memory or HTTP"| WF
```

The arrow from `WebTestClient` illustrates **a complementary Spring test**, not a mandatory bridge from Pact to WebFlux. Only when a specific Pact integration documents and supplies a corresponding adapter for the version in use should an alternative to an HTTP target be considered.

## 2. What Does "WebFlux Support" Mean for Pact?

At least four levels must be separated:

1. **A WebFlux provider can receive HTTP requests:** when Spring Boot starts the server properly and endpoints actually serve HTTP, the verifier can check status, headers, and body against the HTTP contract. This mechanism is largely independent of whether the controller returns `Mono`, `Flux`, or synchronous types.
2. **A `WebClient` consumer can call the Pact mock server:** a real reactive client receives the mock server URL, sends HTTP requests, and deserializes responses. Pact matches requests, while test assertions verify consumer code results.
3. **Pact provides a direct adapter for `WebTestClient` or a WebFlux test slice:** this is a **specialized integration capability**, not something to infer merely because the class name exists in Spring. Check the exact module/library and version documentation.
4. **Deeper reactive characteristics are verified:** backpressure, cancellation, races, scheduler-based retries, unbounded event streams, WebSockets, or Reactor Context are not automatically guaranteed by a standard Pact HTTP interaction.

The first two levels can be designed around a **standard HTTP boundary**, provided the consumer/provider libraries support the Pact interaction type in use. The latter two require version-specific verification or other kinds of tests.

**Key point:** *WebFlux can be the provider implementation called by Pact over HTTP, while `WebTestClient` is just an optional testing tool.* "Pact works with WebFlux APIs" does not mean "Pact natively integrates with every `WebTestClient` mode."

## 3. Three Common Ways `WebTestClient` Binds

`WebTestClient` is a useful Spring tool for reactive APIs because of its clear request/response assertion syntax, yet **the binding mode determines the boundary being tested**.

| Mode | Conceptual Usage | Scope and Limitations |
|---|---|---|
| **Bind to controller/router** | `WebTestClient.bindToController(controller)` or suitable route binding | Tests web handler/controller directly without opening a real HTTP socket |
| **Bind to ApplicationContext** | `WebTestClient.bindToApplicationContext(context)` | Processes through WebFlux handlers in the context, not necessarily real server networking |
| **Bind to running server** | `WebTestClient.bindToServer().baseUrl(url)` | Sends HTTP over the network stack to the specified URL |

Example unit/slice test of a WebFlux controller:

```java
WebTestClient client = WebTestClient
    .bindToController(new OrderController(fakeOrderService))
    .build();

client.get()
    .uri("/v1/orders/ORD-42")
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$.status").isEqualTo("PAID");
```

This is a valuable Spring WebFlux test: it checks the controller with `fakeOrderService`. Yet there is no Pact artifact, no Pact provider state, and no contract reading from a Broker. If this controller runs without the real production security filters/codecs, its scope also differs from provider verification on a real server.

Example calling a **real server**:

```java
WebTestClient client = WebTestClient.bindToServer()
    .baseUrl("http://localhost:" + port)
    .build();

client.get().uri("/v1/orders/ORD-42")
    .exchange()
    .expectStatus().isOk();
```

This snippet merely calls an HTTP endpoint. It does not read Pacts, run Pact matchers, or update verification results. If you want both dedicated Spring tests and Pact provider verification, you need **two test suites or an integration with proven support**.

### 3.1. `WebTestClient` Does Not Replace the Application's `WebClient`

Suppose production has `OrderApiClient` using `WebClient` with custom Jackson codecs and an authentication filter. A test simply calling `WebTestClient.bindToServer()` against the Pact mock server might check a handcrafted request, yet fail to verify:

- URL-building logic inside `OrderApiClient`.
- Filters adding `Authorization`, tenant, or tracing headers.
- JSON serialization of real DTOs.
- Handling of 4xx/5xx responses and deserialization into real classes.
- The reactive chain actually returned by the consumer application.

To build a meaningful **consumer Pact**, invoke the application client using the real `WebClient`; the Pact mock server only stands in for the provider. `WebTestClient` remains suited for **server-side** WebFlux API tests or standalone protocol checks.

## 4. Consumer Pact with `WebClient`: Running the Real Reactive Chain

Suppose `checkout-service` consumes `order-service` via:

```http
GET /v1/orders/ORD-42
Accept: application/json
```

Response needed by the consumer:

```json
{
  "orderId": "ORD-42",
  "status": "PAID",
  "totalCents": 125000
}
```

A minimal reactive client:

```java
final class OrderApiClient {
    private final WebClient webClient;

    OrderApiClient(WebClient webClient) {
        this.webClient = webClient;
    }

    Mono<OrderView> getOrder(String id) {
        return webClient.get()
            .uri("/v1/orders/{id}", id)
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .bodyToMono(OrderView.class);
    }
}
```

`OrderView` is an application-defined DTO, such as a Java record with fields `orderId`, `status`, and `totalCents`. `Mono<OrderView>` is a **lazy publisher**: creating a `Mono` normally does not send an HTTP request yet; a subscription is needed for the pipeline to execute.

A condensed Pact interaction using Pact JVM DSL:

```java
@Pact(consumer = "checkout-service", provider = "order-service")
RequestResponsePact paidOrder(PactDslWithProvider pact) {
    PactDslJsonBody body = new PactDslJsonBody()
        .stringType("orderId", "ORD-42")
        .stringValue("status", "PAID")
        .integerType("totalCents", 125000L);

    return pact
        .given("order ORD-42 is paid")
        .uponReceiving("checkout reads a paid order")
        .path("/v1/orders/ORD-42")
        .method("GET")
        .headers(Map.of("Accept", "application/json"))
        .willRespondWith()
        .status(200)
        .headers(Map.of("Content-Type", "application/json"))
        .body(body)
        .toPact();
}
```

To test real client code, use the Pact mock server and **the same real `WebClient` configuration** if the project has custom codecs/filters. For example:

```java
@ExtendWith(PactConsumerTestExt.class)
class OrderApiClientPactTest {

    // Assumed to be loaded from the application's HTTP client configuration.
    @Autowired
    WebClient configuredWebClient;

    @Test
    @PactTestFor(pactMethod = "paidOrder")
    void usesRealReactiveClient(MockServer mockServer) {
        WebClient testClient = configuredWebClient.mutate()
            .baseUrl(mockServer.getUrl())
            .build();

        OrderApiClient client = new OrderApiClient(testClient);

        StepVerifier.create(client.getOrder("ORD-42"))
            .assertNext(order -> {
                assertThat(order.orderId()).isEqualTo("ORD-42");
                assertThat(order.status()).isEqualTo("PAID");
                assertThat(order.totalCents()).isEqualTo(125000L);
            })
            .verifyComplete();
    }
}
```

**Note:** These two snippets show structural patterns, not a single self-contained compilable file. A real test requires the `paidOrder` method in the same test class or an appropriate Pact fixture, a suitable test context/`WebClient` bean, imports from Pact JVM and Reactor Test, and the `OrderView` DTO. Pact annotations and API names depend on your pinned version. Do not autowire a `WebClient` bean if the project does not define one.

`StepVerifier` performs the subscription so the HTTP request travels to the Pact mock server and the response is decoded through `WebClient`'s actual codecs. `.block(Duration.ofSeconds(5))` can be used on a **test thread** for a simple example, yet never use `.block()` on production Netty event-loops. When testing timing, timeouts, and retry policies, add separate resilience tests rather than treating a Pact interaction's deadline as SLA evidence.

### What Easily Causes a Consumer Test to Pass Falsely

If a Pact test manually writes:

```java
WebTestClient.bindToServer()
    .baseUrl(mockServer.getUrl())
    .build()
    .get().uri("/v1/orders/ORD-42")
    .exchange()
    .expectStatus().isOk();
```

the test exercised a client **different from production `OrderApiClient`**. It does not prove that production code constructs URIs, headers, and body parsing properly. When aiming for a consumer-driven contract, invoke **the method actually used by the application** and assert the DTO/handling branch at the end of the reactive chain.

## 5. Provider Pact: Verifying WebFlux with a Real HTTP Server

For a WebFlux provider, an integration approach largely independent of reactive internals is to have Spring Boot start a real server on a dynamic port and point Pact's `HttpTestTarget` at that port.

Example provider controller:

```java
@RestController
@RequestMapping("/v1/orders")
class OrderController {
    private final OrderQueryService service;

    OrderController(OrderQueryService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    Mono<ResponseEntity<OrderDto>> getOrder(@PathVariable String id) {
        return service.findById(id)
            .map(ResponseEntity::ok)
            .defaultIfEmpty(ResponseEntity.notFound().build());
    }
}
```

`OrderQueryService.findById` here is an illustrative application API returning `Mono<OrderDto>`. Responses remain HTTP `200` or `404`, JSON, and headers observable by Pact over HTTP.

A provider verification class structured as:

```java
@Provider("order-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderProviderPactVerificationTest {

    @LocalServerPort
    int port;

    @Autowired
    OrderStateFixture fixture;

    @BeforeEach
    void setTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @State("order ORD-42 is paid")
    void orderIsPaid() {
        fixture.ensurePaidOrderVisible("ORD-42", 125000L);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Here **Pact sends HTTP requests to the Spring Boot provider**, and Spring WebFlux orchestrates the `Mono`/reactive pipeline to produce responses. The verifier compares HTTP status, headers, and body once the response completes. It does not need to understand every `map`, `flatMap`, or scheduler inside the controller.

`OrderStateFixture` is a provider-defined test helper, not a Pact class. The `@LocalServerPort` import, Pact JUnit 5 API, and HTTP target execution must be chosen according to your project's specific dependencies.

### 5.1. Role of the Dynamic Port

`@SpringBootTest(webEnvironment = RANDOM_PORT)` tells Spring Boot to open the embedded HTTP server on a dynamically assigned port. `@LocalServerPort` exposes the actual port after server startup. The Pact verifier is configured:

```java
context.setTarget(new HttpTestTarget("localhost", port));
```

This helps when running multiple CI jobs or test contexts in parallel, avoiding collisions on `8080`. Test configs should not assume `server.port=0` means sending requests to port `0`: that asks the OS to pick a port **when binding the socket**, not the destination address.

If the verifier and provider run in **two different containers**, `localhost` in the verifier container may not point to the provider. In that case, use the environment's host/service name and port mapping; dynamic ports only solve socket listening, not network routing.

### 5.2. Ensuring the Application Actually Runs WebFlux

When an application has both Spring MVC and WebFlux dependencies, Spring Boot's choice of web application type can diverge from the team's intent for a "reactive application." If Pact verification is designed to run WebFlux endpoints in a reactive environment, check:

- Does `ApplicationContext` actually initialize the expected web stack?
- Are controllers or functional routes registered properly?
- Are codecs, serializers, and validation configured accordingly?
- Is Spring Security WebFlux or a filter enabled if within contract scope?
- Do verifier requests traverse the public API's base path and scheme?

Never add a test configuration that makes the server run on a different stack than production without knowing its impact on scope. Using HTTP `RANDOM_PORT` verifies API behavior, yet ensuring specific Reactor Netty characteristics or event-loop configuration requires testing in an appropriate environment.

## 6. Provider State in Reactive Apps: Subscriptions and Transactions

A reactive-specific pitfall is that data preparation itself may return `Mono<Void>` or `Flux<...>`. If a handler writes:

```java
@State("order ORD-42 is paid")
void prepareOrder() {
    fixture.upsertPaidOrder("ORD-42"); // Returns Mono<Void>
}
```

without anyone **subscribing** to the publisher, the operation may never execute. Pact sends the subsequent request and gets `404` even though the author thought the fixture was seeded.

An illustrative design for a synchronous test handler:

```java
@State("order ORD-42 is paid")
void prepareOrder() {
    fixture.upsertPaidOrder("ORD-42")
        .block(Duration.ofSeconds(5));
}
```

**Condition:** `block` in the example is for the **test setup thread**, not running on the Reactor event loop; and the fixture must ensure write transactions finish before the handler returns. Pact/provider integration libraries may offer different async setup mechanisms depending on version, yet never guess that it awaits a `Mono` returned by a handler unless the callback API contract explicitly states so.

Issues to manage:

- Reactive/R2DBC transactions must commit before the HTTP request reads data.
- Because the test handler and server request handler run on different threads/contexts, uncommitted transactions are not shared by default.
- A dynamic HTTP port does not isolate databases, Redis, caches, or message brokers.
- If `@Transactional` is placed on a test so setup data exists only in an uncommitted transaction, the server may not see it.
- Fixtures must be idempotent, with cleanup or clear namespacing during parallel CI runs.

Provider state names should describe conditions like `order ORD-42 is paid`, **not** "Mono completed" or "WebFlux returns 200." Consumers do not need to know whether the provider uses JPA or R2DBC to set up state.

## 7. How Do `WebTestClient` Tests and Pact Verification Complement Each Other?

Suppose `OrderController` has an endpoint returning `Mono<OrderDto>`. The team wants to ensure the following:

| What You Want to Prove | Appropriate Testing Option |
|---|---|
| Mapping `GET /v1/orders/{id}` and status/body for a state | Pact provider verification via HTTP target |
| WebFlux handler processes validation and exception mapping properly | `WebTestClient` with slice/full context depending on goal |
| Consumer `OrderApiClient` using real `WebClient` sends right request and reads response | Pact consumer test calling client code against Pact mock server |
| Spring provider codecs/deserializers emit accurate JSON | Pact HTTP target; add `WebTestClient` tests when detail is needed |
| `retryWhen`, `timeout`, and fallback operator logic | Reactor Test/`StepVerifier` with virtual time or appropriate auxiliary tests |
| `Flux` cancellation/backpressure | Dedicated tests for publishers, subscribers, and streaming |
| Response under load, Netty event loop unblocked | Performance/load tests or appropriate runtime checks |
| SSE/WebSocket or unbounded streams | Dedicated protocol/stream tests; verify Pact/plugin capabilities before claiming support |
| Provider version P satisfies consumer version C's Pact | Provider verification + publishing results and version tracking in Pact Broker |

Do not treat a green `WebTestClient` result as evidence of **contract compatibility** unless the test is actually wired to the contract source and appropriate matching semantics. Conversely, a passing Pact does not automatically prove non-blocking reactivity or load capacity.

### The Case of `WebTestClient.bindToApplicationContext`

In-memory mode can test many WebFlux components without opening an HTTP server. Yet if you choose it, **a standard Pact provider HTTP target does not automatically use that in-memory context**. Do not configure `HttpTestTarget("localhost", 8080)` hoping it hits a Mock or `WebTestClient` context. If you intend to use an in-memory adapter confirmed by the documentation of a specific Pact JVM version, verify exactly how the adapter behaves; otherwise, the boundary-safe choice is running a real server on a dynamic port.

## 8. Versioning: Why There Is No Single "Pact Supports WebTestClient Since Version X" Answer for Every Project

A Java/Spring project combines multiple independent versions:

1. **Spring Framework / Spring Boot:** determines WebFlux, `WebClient`, `WebTestClient`, test slices, annotations, and embedded server config.
2. **Pact JVM:** determines consumer DSL, provider JUnit integration, target adapters, and Pact reading/verification.
3. **Pact Specification:** rules for interaction formatting, matching rules, and capabilities usable inside artifacts.
4. **Reactor / reactor-test:** affects how `Mono`/`Flux`, `StepVerifier`, and virtual time run.
5. **Java/JUnit/build dependencies:** determines whether packages/APIs load and test environments are compatible.
6. **Pact Broker / plugins if any:** supports Pact distribution, verification storage, and specialized extensions.

**Having the same major version number does not mean versions are equivalent.** For instance, "Pact JVM 4" does not automatically imply "Pact Specification V4"; having `WebTestClient` in Spring Framework does not prove a Pact adapter with the same name exists.

### 8.1. Question Matrix by Spring Generation

| Spring Version Group | Things to Confirm | What Not to Infer |
|---|---|---|
| **Spring Boot 2.x / Spring Framework 5.x** | WebFlux and `WebTestClient` under that generation's APIs; `@LocalServerPort` package; compatible Java/JUnit/Pact JVM | Imports copied from Boot 3 will always work verbatim |
| **Spring Boot 3.x / Spring Framework 6.x** | Compatible Java runtime, `javax` → `jakarta` migration in relevant APIs, test annotation packages, suitable Pact provider dependency | Upgrading Boot means Pact JVM automatically gained a `WebTestClient` adapter |
| **Newer Spring generations** | Current Spring + Pact JVM release notes and compatibility matrix; relocated annotations/plugins/codecs | An example from older Spring/Pact generations will always run |

This table only lists **items to look up and verify**, not a certified compatibility list. For example, in many Boot 3.x projects `@LocalServerPort` resides in `org.springframework.boot.test.web.server.LocalServerPort`, whereas Boot 2.x examples might import `org.springframework.boot.web.server.LocalServerPort`. On newer generations, check documentation for your **pinned versions** rather than guessing from a specific import in this article.

### 8.2. Practical Feature Matrix to Record

A team decision table might look like this; "unverified" is more honest than filling in "supported" by default:

| Feature Needed | Spring Version | Pact JVM Consumer | Pact JVM Provider | Conclusion |
|---|---|---|---|---|
| `WebClient` calling Pact mock server over HTTP | In use | Unverified by interaction | N/A | Tests real request + codec |
| WebFlux provider verified via `HttpTestTarget` | In use | N/A | Unverified in build | Starts server and verifies real response |
| `WebTestClient.bindToController` testing WebFlux | In use | Not default Pact consumer | Not default Pact verifier | Use as separate Spring test |
| Pact-native adapter for `WebTestClient`/in-memory | In use | Unverified | Unverified | Use only when versioned API/docs exist |
| SSE, WebSocket, or advanced streaming | In use | Depends on interaction/plugin | Depends on target/transport | Evaluate separately; do not infer from HTTP JSON |
| Generating/publishing desired Pact Specification | N/A | Inspect generated artifact | Inspect parser/matchers | Both sides must understand the same semantics |

Fill out the table by identifying the **actual artifact versions** of consumer and provider, configuring dependencies, and testing a representative interaction; then record pass/fail scope. Never apply a blanket "WebFlux supported" label to every reactive feature.

### 8.3. Structural Dependency Example

Never copy dependency coordinates from a lesson assuming they fit every project. For Gradle, the categorization idea is:

```kotlin
dependencies {
    // Consumer module:
    // implementation("org.springframework:spring-webflux:<spring-version>")
    // testImplementation("au.com.dius.pact.consumer:junit5:<pact-version>")

    // Provider module:
    // implementation("org.springframework.boot:spring-boot-starter-webflux")
    // testImplementation("au.com.dius.pact.provider:junit5:<pact-version>")

    // If using StepVerifier:
    // testImplementation("io.projectreactor:reactor-test:<reactor-version>")
}
```

This is a **dependency layout** with placeholders, not a verbatim runnable build snippet. In Boot applications, dependency management/BOMs normally govern many Spring/Reactor versions, while Pact JVM must be picked according to docs and compatible runtimes. Never force these libraries to the same version number or accidentally pull test libraries into application runtime scope.

Additional dependencies for Pact provider JUnit integration, Broker configuration, or Spring test adapters may need to be declared depending on the chosen integration. If `ClassNotFoundException` occurs before any interaction runs, that is likely a dependency/test-runtime error, not WebFlux lacking Pact support.

## 9. How to Verify Version Limits Without Guessing

Before adopting a new integration approach, run **a small controlled compatibility experiment** following these design steps:

1. **Pin versions:** record Spring Boot/Framework, Pact JVM consumer/provider, Java, JUnit, Reactor, Pact Specification inside artifacts, and Broker/plugins if any.
2. **Pick a simple interaction:** `GET /v1/orders/ORD-42`, response `200`, field `status = PAID`, `totalCents` as integer.
3. **Consumer test with real `WebClient`:** change base URL to Pact mock server; subscribe to publisher; assert decoded DTO.
4. **Generate and inspect pact artifact:** check that interactions and matchers were recorded as intended.
5. **Provider test with `RANDOM_PORT`:** start real WebFlux provider; `@LocalServerPort` supplies port to `HttpTestTarget`.
6. **Prepare provider state:** data committed before the HTTP request and independent of other tests.
7. **Run both positive and negative cases:** intentionally change `status = PENDING` or turn `totalCents` into a string in a test run to confirm the verifier actually catches mismatches.
8. **Record results and limits:** HTTP JSON is verified; streaming/backpressure or in-memory adapters must not be marked supported if untested.
9. **Publish under exact version:** if using a Broker, results must be attached to the tested provider build; deployment metadata must be complete before applying compatibility gates.

For a `WebTestClient`-specific adapter, if version documentation does not clearly describe the target adapter and how it connects to the Pact matching engine, **do not label a `WebTestClient` test as Pact provider verification**. Using an HTTP target on a real server is an alternative with a clearly documented scope.

### Signs of a "Falsely Green" Test

- Provider test calls `WebTestClient` with sample JSON written inside the test, **never reading the consumer's Pact**.
- Provider Pact test runs, yet zero interactions are selected from the Broker.
- Consumer Pact test crafts requests manually with `WebTestClient`, bypassing production `WebClient` and application codecs.
- Reactive fixture returns a `Mono`, yet test setup never subscribes/waits for completion.
- Verifier mistakenly hits `localhost:8080` of an old service instead of the newly started WebFlux instance.
- Test uses a `@WebFluxTest` slice and claims it verified HTTP transport and production security.
- CI verifies one Pact yet attaches the result to a **different provider version**.

These errors concern test boundaries and versioning, and cannot be solved by changing `Mono` to `Flux` or adding a random annotation.

## 10. WebFlux Response Streaming: Limits of a Standard HTTP Contract

Reactive endpoints do not always return a finite JSON response.

### 10.1. Finite JSON Response

Example:

```java
@GetMapping("/v1/orders/{id}")
Mono<OrderDto> getOrder(@PathVariable String id) {
    return service.findById(id);
}
```

Once the publisher completes and the server returns the HTTP response, Pact can compare status/headers/body against the HTTP interaction's matchers. This verifies the **observable outcome**, not how many internal `onNext` signals the publisher emitted, which scheduler it ran on, or whether hidden blocking calls occurred.

### 10.2. JSON Array Returned from a Finite Flux

A `Flux<OrderDto>` encoded by the framework into a finite JSON array can be an ordinary HTTP response body. Pact can check array structure using matchers supported by **the Pact JVM/specification in use**. Questions to ask:

- When does the response complete, or is the stream never-ending?
- Are element matchers and element-count matchers supported by both sides?
- Does the consumer accept an empty list?
- Does the serializer emit the right content and media type per the Pact?

Do not assume `Flux` is impossible with Pact; equally, do not assume every reactive property is protected by Pact just because the final payload is JSON.

### 10.3. SSE, NDJSON, WebSockets, and Long-Lived Streams

A `text/event-stream` endpoint can keep the connection open and emit multiple events. An HTTP verifier designed to wait for a finite response before comparing the body may be unsuitable for an infinite stream. Similarly, WebSockets have handshakes and bidirectional frames; a regular Pact HTTP interaction is insufficient to prove the full protocol.

For these cases:

- Check **interaction/transport/plugin capabilities** in the Pact Specification and libraries in use before claiming support.
- Use `WebTestClient` or dedicated protocol clients to verify event sequences, headers, subscription cancellation, and stream errors.
- Use `StepVerifier` for operator and publisher semantics at the unit/integration level.
- Use network-fault/performance tests for backpressure, connection close, reconnect, or high load.

If a Pact plugin solution exists for a specific transport, pin the plugin version too and verify both consumer and provider can use it. Never turn an SSE test into a static JSON response and still call it comprehensive stream verification.

## 11. Reactive Context, Codecs, and HTTP Error Handling

A `WebClient` consumer often needs auth headers, correlation IDs, and special codecs. A WebFlux provider may apply `WebFilter`, Spring Security, exception handlers, and content negotiation. Contracts can observe part of that behavior through requests/responses.

| Change | Pact Consumer with Real `WebClient` | Pact Provider HTTP Target | Additional Test |
|---|---|---|---|
| `WebClient` drops `Accept` header | Can fail if required by Pact | N/A on consumer side | Builder/filter unit test if needed |
| Response `orderId` changes from string to number | DTO may fail to decode | Type matcher mismatch | Codec/serialization test |
| WebFlux handler returns `404` instead of `200` | Mock response does not represent real provider | Status mismatch | `WebTestClient` for error branch |
| `WebFilter` strips a header | Client test may record a different request | HTTP target response may expose consequences | Security/filter integration |
| Reactive timeout/retry misconfigured | Single interaction does not verify full policy | Usually outside Pact scope | `StepVerifier` virtual time / fault injection |
| Reactor Context loses trace ID across async boundaries | Observable only if header/body contract depends on it | Observable only if HTTP effect is visible | Reactor context propagation test |
| Blocking operation on event loop | Contract may stay green | Contract may stay green | BlockHound/load test/profiling if appropriate |
| SSE stream ends prematurely | Insufficient with standard HTTP Pact | Insufficient to test full stream | Streaming protocol test |

Evaluate clearly what is an **interface commitment** and what is an **implementation/reactive property**. Pact Broker stores compatibility results of verified interactions, not proof that the app is completely non-blocking.

## 12. Troubleshooting: Version Issue or Testing Approach Issue?

| Symptom | Likely Cause | Resolution |
|---|---|---|
| `@LocalServerPort` import fails | Import belongs to a different Spring Boot generation | Check the package for the Spring Boot version in use |
| `WebTestClient` missing from test classpath | Missing Spring WebFlux/test module or wrong dependency management | Check Spring test dependencies; do not blame Pact |
| `@WebFluxTest` runs yet Pact `HttpTestTarget` reports connection refused | In-memory web slice does not open an HTTP socket | Use `RANDOM_PORT` for HTTP target or an actually supported adapter |
| Consumer test sends no request to mock server | `Mono` publisher not subscribed | Use `StepVerifier` or subscribe/wait in test |
| Provider test returns `404` even though fixture called save | Reactive fixture not executed/committed, or wrong DB | Complete setup, isolate state, and inspect target DB |
| Provider test returns `401` | Security filter requires header/token | Inspect Pact request and test security config |
| Provider verifier does not understand interaction | Incompatible Pact Specification/matching rule/plugin | Check artifact metadata and provider verifier version |
| Passes locally, fails in CI | Different Java/Spring/Pact/plugin/version/network | Pin dependencies and compare CI configuration |
| `Flux` response never terminates and test hangs | Long-lived stream unsuited to finite-body verification | Choose dedicated streaming tests |
| Stub test passes yet provider not verified | Only ran consumer stubs; missing provider verification | Add provider verification job |
| Broker has Pact yet no matching verification | Wrong selector, not run/published, or wrong version | Check Pact source, interaction count, and result version |

Classify issues cleanly: **dependency/runtime**, **`WebTestClient` binding mode**, **HTTP target**, **reactive subscription**, **provider state**, **matching rules**, or **CI versioning**. Avoid "fixing" failures by relaxing matchers or stripping authentication when they protect real integration behavior.

## 13. Relation to Spring Cloud Contract

In the same Java/Spring ecosystem, **Spring Cloud Contract** can use a contract DSL to generate provider tests and stubs for consumers. It does not natively use Pact JSON, `@PactBroker`, or `HttpTestTarget`. If a project uses WebFlux, check whether **the SCC test mode and version** support the intended provider verification approach.

A typical flow:

```text
Versioned SCC contract DSL
    -> generated provider tests
    -> verified provider build
    -> generate and publish stub artifact
    -> consumer runs real client against stub
```

For a reactive consumer, the **production `WebClient`** should still be tested against stubs or Pact mock server, rather than querying the stub with a separate HTTP client. For a reactive provider, generated tests must run in a mode matching WebFlux and the chosen SCC version. Never assume Spring's `WebTestClient` capability makes all test modes of SCC and Pact equivalent.

Distinguishing contract sources:

- **Pact:** Pacts are generated from consumer tests, published to Broker, and read by provider verification.
- **Spring Cloud Contract:** DSL is the contract source under the chosen workflow; the tool generates provider tests and stubs.
- **WebTestClient:** an assertion tool in Spring tests; by itself it does not decide which contract is the source of truth.

## 14. Scenario Classification Exercise

A team develops `inventory-service` with WebFlux and wants to integrate with `checkout-service` using `WebClient`. They have four requirements:

1. Consumer must call `GET /v1/inventory/SKU-9` and read `availableQuantity` as an integer.
2. Provider must return `404` for a non-existent SKU.
3. A reactive stream alerting stock changes must emit in order and support subscription cancellation.
4. During concurrent CI runs, ports must not collide and fixture data must not interfere.

Recommended design:

**Requirement 1:** Write a Pact consumer test calling the **real `InventoryClient`** against the Pact mock server. Use production DTO/codecs, subscribe with `StepVerifier`, and assert the returned value. The Pact describes only the request/response the consumer uses.

**Requirement 2:** Write Pact provider verification starting the **WebFlux HTTP server** with `RANDOM_PORT`, obtaining `@LocalServerPort` and configuring Pact `HttpTestTarget`. Use provider state `"SKU-404 does not exist"` so the record is genuinely absent. The provider verifier compares the `404` response and agreed error structure.

**Requirement 3:** Use separate `WebTestClient`/protocol tests or Reactor Test to verify event ordering, completion/cancellation, and backpressure within scope. If intending to use a Pact plugin for streaming, first prove version and transport support. Do not extrapolate from the HTTP JSON Pact tests of requirements 1–2.

**Requirement 4:** Dynamic ports give each server its own port; test fixtures must still isolate databases/caches/message brokers, complete transactions, and clean up safely.

Check your understanding: can `WebTestClient.bindToController(...)` replace the Pact provider HTTP target in Requirement 2? Without a supported adapter running Pact matching, the answer is **no**, even though it remains useful for other Spring WebFlux assertions.

## 15. Version-Based Execution Checklist

Before writing "Pact supports WebFlux/WebTestClient" in project technical docs, verify:

- [ ] Clearly identified whether discussing **Pact consumer**, **Pact provider**, or **Spring `WebTestClient` tests**.
- [ ] Recorded versions of Java, Spring Boot/Framework, Pact JVM consumer/provider, Reactor/JUnit, and artifact Pact Specification.
- [ ] When using Pact consumer, tests invoke the **real production `WebClient` or HTTP adapter**, not a standalone request written in the test.
- [ ] Reactive publishers in consumer tests are subscribed to and deserialized results are asserted.
- [ ] When using Pact provider, the HTTP target points to the actual WebFlux server running in the test.
- [ ] With `RANDOM_PORT`, the actual `@LocalServerPort` is used; `8080` is not hardcoded.
- [ ] Distinguished `WebTestClient.bindToController`, `bindToApplicationContext`, and `bindToServer` by test boundary.
- [ ] Did not claim a Pact-native `WebTestClient` adapter without verifying the exact API in the pinned library.
- [ ] Checked application type, WebFlux routes, codecs, and security/filters actually active in the server test.
- [ ] Reactive provider states complete subscriptions/transactions before Pact sends HTTP requests.
- [ ] Did not use HTTP JSON contract results to claim backpressure, cancellation, or SSE/WebSocket were tested.
- [ ] Verified a negative interaction to ensure matchers/provider verifier actually catch mismatches.
- [ ] Separated Pact JSON, Spring Cloud Contract DSL, and stub artifacts; did not equate both tools' test modes.
- [ ] Pacts and verification results are published with **exact versions**; CI checks relevant versions before deploying.

**Conclusion:** WebFlux is how reactive APIs/clients are built; `WebTestClient` is Spring's testing tool; Pact is the mechanism for describing and verifying integration expectations. For a WebFlux provider, Pact JVM can be structured to verify **a real HTTP server** via `HttpTestTarget` and a dynamic port. For a reactive consumer, Pact can verify the **real application `WebClient`** when the client calls the mock server and the publisher is executed. In-memory/`WebTestClient`-specific integrations, streaming, and advanced Reactor behavior **must be checked against library versions and test scope** rather than inferred from the phrase "WebFlux supported." Once these boundaries are clear, Pact Broker and CI/CD can use verification results as reliable compatibility evidence across service versions.
