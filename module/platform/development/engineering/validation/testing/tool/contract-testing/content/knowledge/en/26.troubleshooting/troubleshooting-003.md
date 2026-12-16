# Consumer Test Passes Green Yet Real Client Was Never Executed

A consumer contract test is only valuable when it actually tests how the application sends requests and processes responses across the integration boundary. In Java/Spring, a test can report PASS even when the real HTTP client was never invoked: the test only declares a Pact interaction, mocks the client bean itself, uses a fake service returning pre-baked results, runs the wrong test source set, or builds a reactive pipeline without subscribing.

When that happens, a green CI build only proves that the test double and internal assertions work. It does not prove that the consumer constructs the right HTTP request, sends the right headers/body, hits the right endpoint, deserializes the response, or translates errors into appropriate business behavior. A contract might be generated from a static example that production code never uses at all.

This lesson belongs to the **Troubleshooting** chapter of the practical Java/Spring contract testing module with Pact, Pact Broker, and Spring Cloud Contract. It focuses on investigating the situation where **a consumer test passes green yet the real client was not executed**: recognizing symptoms, tracing the call flow, removing mocks that hide the client, checking test discovery and asynchronous execution, verifying requests hit the Pact mock server or Stub Runner, and ensuring CI records valid evidence.

## 1. What might a "green test" actually be proving?

A consumer test typically spans multiple layers:

1. The test framework discovers and invokes the test method.
2. The contract/mock server starts with expected interactions.
3. The application builds a request via the HTTP client.
4. The mock server receives and matches the request.
5. The mock server returns a response.
6. The client deserializes the response.
7. The service/controller handles the result.
8. Assertions verify the behavior the consumer relies on.
9. The contract artifact is written or published per workflow.

If the test completes only steps 1, 2, and 8 using a mock service, it can still PASS. All the critical steps in between never happened.

| What the test does | What can be concluded | What cannot be concluded |
|---|---|---|
| Only declares Pact DSL | Interaction is described in code | HTTP client sent a request |
| Mocks service returning DTO | Business code processes mock DTO | HTTP serialization/deserialization is right |
| Mocks HTTP client bean | Caller invokes mock bean | Real client is wired or invoked |
| Calls real client against Pact mock server | Request goes through HTTP client and is handled by mock server | Real provider is compatible |
| Provider verification runs on provider | Provider implementation meets selected Pact | Production deployment is guaranteed safe |
| Broker stores verification result | Evidence attached to version per workflow | Consumer test called client if consumer test never executed |

Key distinction: **consumer tests must call the application's real client; provider verification must call the real provider**. These are two separate directions of verification.

## 2. A valid consumer flow must send requests through the real client

Example of Order Service calling Inventory Service to create a reservation:

```mermaid
sequenceDiagram
    participant T as Consumer test
    participant S as OrderService
    participant C as InventoryHttpClient
    participant P as Pact mock server
    T->>S: Invoke reserveStock use case
    S->>C: reserve(request)
    C->>P: HTTP POST /api/reservations
    P-->>C: HTTP 201 + JSON
    C-->>S: ReservationResponse
    S-->>T: Business result
    T->>T: Assert result and side effects
```

The test can use the Pact mock server or a stub started by Spring Cloud Contract Stub Runner. In both cases, the test must exercise the **production client call path**. If the test instantiates a response DTO directly and passes it into the service, the HTTP client is bypassed.

A meaningful consumer test should verify at least:

- The client builds the right HTTP method and path.
- Query parameters, headers, and body match the contract.
- The client actually sends the request to the mock/stub endpoint.
- The response deserializes into the expected data type.
- Status/errors translate into the right result or exception.
- The HTTP outcome affects application behavior as expected.

## 3. Common causes

| Cause | Why the test still stays green | Diagnostic clue |
|---|---|---|
| Only declared Pact interaction | DSL created but client not invoked | No request on mock server |
| Mocked entire client bean | Service receives result from mock | Mock/Mockito expectation used |
| Mocked service above client | Call path stops before HTTP client | Client bean not injected into test path |
| Direct constructor with fake | Test does not use real Spring wiring | Test constructs service with fake dependency |
| Test method not discovered | Build runs other tests | Report missing test class/method |
| Test disabled/skipped | Runner does not execute test | Report shows skipped/ignored |
| Unsubscribed reactive pipeline | Request only described as a Publisher | No network call |
| Async call not awaited | Test finishes before request runs | Race condition or late request |
| Client uses different base URL | Request goes to wrong host/port | Mock server sees no request |
| Cache/fallback returns canned result | Network call bypassed | Result present yet request journal empty |
| Contract test only asserts fixture | Assertion unbound to HTTP interaction | Test passes even with wrong client URL |
| Build task skips contract tests | Other unit suites still pass | No generated/consumer test report |

Do not start by relaxing matchers or editing the contract. First establish **whether the request leaves the application and reaches the right mock server**.

## 4. Declaring a Pact alone does not mean consumer code ran

A Pact DSL method can define a request/response:

```java
@Pact(consumer = "OrderService", provider = "InventoryService")
RequestResponsePact reserveStock(
        PactDslWithProvider builder) {

    return builder
        .uponReceiving("a request to reserve stock")
        .path("/api/reservations")
        .method("POST")
        .willRespondWith()
        .status(201)
        .headers(Map.of(
            "Content-Type", "application/json"
        ))
        .body(new PactDslJsonBody()
            .stringType("reservationId", "res-test-801")
            .stringValue("status", "RESERVED"))
        .toPact();
}
```

This method describes an interaction. It does not call `InventoryHttpClient` by itself. If a test merely constructs the Pact object or checks that the method throws no exception, the production client may never have executed once.

A consumer test must bind the interaction to the Pact test runner and invoke application code inside the test method. Illustrative Pact JVM JUnit 5 example:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "InventoryService")
class InventoryHttpClientPactTest {

    @Pact(consumer = "OrderService")
    RequestResponsePact reserveStock(
            PactDslWithProvider builder) {
        return builder
            .uponReceiving("reserve available stock")
            .path("/api/reservations")
            .method("POST")
            .headers(Map.of(
                "Content-Type", "application/json"
            ))
            .body(new PactDslJsonBody()
                .stringValue("orderId", "ord-test-801")
                .stringValue("sku", "SKU-TEST-801")
                .integerType("quantity", 2))
            .willRespondWith()
            .status(201)
            .headers(Map.of(
                "Content-Type", "application/json"
            ))
            .body(new PactDslJsonBody()
                .stringType("reservationId", "res-test-801")
                .stringValue("status", "RESERVED"))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "reserveStock")
    void sendsRequestAndMapsResponse(MockServer mockServer) {
        InventoryHttpClient client =
            new InventoryHttpClient(
                RestClient.builder()
                    .baseUrl(mockServer.getUrl())
                    .build()
            );

        ReservationResponse response = client.reserve(
            new ReservationRequest(
                "ord-test-801",
                "SKU-TEST-801",
                2
            )
        );

        assertThat(response.reservationId())
            .isEqualTo("res-test-801");
        assertThat(response.status())
            .isEqualTo("RESERVED");
    }
}
```

This follows Pact JVM JUnit 5 style; imports, annotation composition, `MockServer` API, and Pact version must match actual dependencies. The core idea: the test calls `client.reserve(...)`, the client sends HTTP to the Pact-managed mock server, and assertions verify the client processed the response.

If only `reserveStock` exists without a test method invoking the client, there is no evidence the consumer HTTP client executed.

## 5. Mocking the entire client bean is the most common cause

Consider a service:

```java
@Service
class ReservationService {

    private final InventoryHttpClient inventoryClient;

    ReservationService(InventoryHttpClient inventoryClient) {
        this.inventoryClient = inventoryClient;
    }

    ReservationResult reserve(ReservationRequest request) {
        ReservationResponse response =
            inventoryClient.reserve(request);

        return ReservationResult.from(response);
    }
}
```

A test using Mockito:

```java
@ExtendWith(MockitoExtension.class)
class ReservationServiceTest {

    @Mock
    InventoryHttpClient inventoryClient;

    @InjectMocks
    ReservationService service;

    @Test
    void reservesStock() {
        when(inventoryClient.reserve(any()))
            .thenReturn(
                new ReservationResponse(
                    "res-test-801",
                    "RESERVED"
                )
            );

        ReservationResult result =
            service.reserve(testRequest());

        assertThat(result.status()).isEqualTo("RESERVED");
    }
}
```

This test is valid if the goal is to test `ReservationService` mapping logic. But it is **not a consumer HTTP contract test**: `InventoryHttpClient.reserve` was mocked, so no HTTP request was sent.

If this test is named `InventoryContractTest` and reported as consumer contract PASS, the name and conclusion outstrip the actual evidence.

The fix is not to abandon unit tests. Keep unit tests separate for the service; add a consumer contract test at the client boundary using the real `InventoryHttpClient` and Pact mock server/Stub Runner.

## 6. Watch out for @MockBean, @MockitoBean, and test slices

In a Spring test context, a bean can be replaced by a mock through mechanisms such as `@MockBean` in older Spring Boot or `@MockitoBean` in newer Spring Framework versions.

Example:

```java
@SpringBootTest
class InventoryContractTest {

    @MockitoBean
    InventoryHttpClient inventoryClient;

    @Test
    void reservesStock() {
        when(inventoryClient.reserve(any()))
            .thenReturn(fakeResponse());

        // Test passes green without the real HTTP client being called.
    }
}
```

If the goal is to test the HTTP client, do not replace `InventoryHttpClient` with a mock in that test.

Also watch for:

- `@WebMvcTest` typically builds only the web slice and does not automatically instantiate all outbound clients.
- `@DataJpaTest` focuses on persistence, not HTTP clients.
- `@MockBean`/`@MockitoBean` can replace the very bean the test aims to verify.
- `@Import(TestConfiguration.class)` can register a fake client.
- `@Primary` test beans can be injected instead of the real implementation.
- `@Profile("test")` can inadvertently select an adapter that makes no HTTP calls.
- `@ConditionalOnProperty` can prevent the real client bean from being created.

Read the test configuration and bean wiring of the test class itself. Do not infer the real bean is used merely because the application context started successfully.

## 7. Distinguishing mock client, mock dependency, and mock server

Three kinds of mocks are often lumped together as "mock API":

| Component replaced | Example | Does real client run? |
|---|---|---:|
| HTTP client bean | Mock `InventoryHttpClient` | No |
| Service depending on client | Mock `ReservationService` | May never reach client |
| External HTTP server | Pact mock server/WireMock/SCC stub | Yes, if real client is called |

In a consumer contract test, you usually want to **keep the real client and replace the external provider HTTP endpoint with a mock server**. That exercises serialization, headers, URL construction, HTTP status handling, and deserialization in the client.

If the test replaces the client itself with a mock, it only checks how the caller reacts to fabricated values.

## 8. Verifying whether the mock server received the request

A direct signal is the request journal or interaction verification.

With WireMock:

```java
verify(
    1,
    postRequestedFor(urlEqualTo("/api/reservations"))
        .withHeader(
            "Content-Type",
            containing("application/json")
        )
        .withRequestBody(
            matchingJsonPath(
                "$.quantity",
                equalTo("2")
            )
        )
);
```

If business assertions PASS yet WireMock reports zero requests, investigate because the test may have used a fake, cache, or wrong base URL.

With Pact, the test runner manages the mock server and interactions. Check the Pact test report/logs and confirm the interaction executed within the extension lifecycle. Do not merely see a generated Pact file and conclude the request went through the client; artifact creation must tie to actual test execution.

A test should assert both business outcome **and** signals showing the HTTP response was consumed. You do not always need a separate request-journal assertion when the Pact runner already verifies interactions, but you must know what the runner verifies and confirm the test method executed the client.

## 9. Client calls wrong host/port: mock server waits without receiving requests

A common cause is Pact/WireMock starting on a dynamic port while the application still uses a default configured URL such as `http://inventory-service:8080`.

Incorrect example:

```java
InventoryHttpClient client =
    new InventoryHttpClient(
        RestClient.builder()
            .baseUrl("http://localhost:8080")
            .build()
    );

// Pact mock server is actually running on a different port.
```

The client may hit a wrong local service, fail connection, or get a response from another server. The Pact mock server sees no request.

In the test, inject the URL provided by the mock server:

```java
String providerBaseUrl = mockServer.getUrl();

RestClient restClient = RestClient.builder()
    .baseUrl(providerBaseUrl)
    .build();

InventoryHttpClient client =
    new InventoryHttpClient(restClient);
```

Do not hardcode Pact/WireMock ports. Use the runtime URL/port provided by the test server and ensure the HTTP client uses that exact value.

### 9.1. Checking URL configuration timing

If Spring creates a singleton client bean during application context startup, changing a property after the context is built may not update the base URL inside the bean. Ensure the property is available before the bean is created, or use a test configuration/factory that instantiates the client after the mock server is ready.

Logging the base URL can help, provided redaction is applied if the URL contains userinfo or query tokens. Normally a base URL should contain only scheme/host/port/path, never credentials.

## 10. Tests that only check DTOs without checking the HTTP client

Example:

```java
@Test
void mapsReservation() {
    ReservationResponse response =
        new ReservationResponse(
            "res-test-801",
            "RESERVED"
        );

    assertThat(response.status()).isEqualTo("RESERVED");
}
```

This is purely an object/DTO test. It does not invoke the client, serialize a request, or parse a response.

Another variant:

```java
@Test
void parsesResponse() throws Exception {
    ReservationResponse response =
        objectMapper.readValue(
            """
            {
              "reservationId": "res-test-801",
              "status": "RESERVED"
            }
            """,
            ReservationResponse.class
        );

    assertThat(response.reservationId())
        .isEqualTo("res-test-801");
}
```

This tests Jackson mapping in isolation. It has its own value, yet it does not prove the HTTP client hits the endpoint or has the right message converters configured.

To obtain consumer HTTP evidence, the response must travel through the real HTTP client from the mock server.

## 11. Reactive clients: unsubscribed Mono/Flux means no request

With Spring WebFlux/`WebClient`, many APIs return `Mono` or `Flux`. Reactive streams are typically lazy: creating a publisher does not mean the request was sent.

Misleading example:

```java
@Test
void fetchesReservation() {
    Mono<ReservationResponse> result =
        inventoryClient.getReservation("res-test-801");

    assertThat(result).isNotNull();
}
```

The test PASSES because a publisher object was created, but with no subscription the HTTP request may never execute.

You must subscribe and await the outcome appropriately for the test:

```java
@Test
void fetchesReservationFromProviderMock() {
    ReservationResponse result =
        inventoryClient.getReservation("res-test-801")
            .block(Duration.ofSeconds(3));

    assertThat(result).isNotNull();
    assertThat(result.reservationId())
        .isEqualTo("res-test-801");
}
```

In production reactive code, you should not casually call `block()`; the example above is synchronous test synchronization with a timeout to wait for publisher completion. Alternatively, use Reactor Test `StepVerifier`:

```java
StepVerifier.create(
        inventoryClient.getReservation("res-test-801")
    )
    .assertNext(response ->
        assertThat(response.reservationId())
            .isEqualTo("res-test-801")
    )
    .verifyComplete();
```

`StepVerifier` subscribes to the publisher and awaits terminal signals. That is a crucial difference from merely asserting the publisher is non-null.

### 11.1. Do not use sleep to wait for reactive requests

`Thread.sleep` does not prove a request completed; it only delays the test and can introduce race conditions. Use `block(Duration)` in synchronous tests or `StepVerifier` to control subscription, completion, and timeouts.

## 12. Async execution: test finishes before the client completes

Some clients return `CompletableFuture`, use `@Async`, or dispatch requests via an executor. A test might invoke the method without awaiting the future:

```java
@Test
void createsReservationAsync() {
    CompletableFuture<ReservationResponse> future =
        inventoryClient.reserveAsync(testRequest());

    assertThat(future).isNotNull();
}
```

The future may not have finished; the test exits and the Pact extension tears down the mock server before the request arrives.

Await the result:

```java
@Test
void createsReservationAsync() throws Exception {
    ReservationResponse response =
        inventoryClient.reserveAsync(testRequest())
            .get(3, TimeUnit.SECONDS);

    assertThat(response.status()).isEqualTo("RESERVED");
}
```

If the test uses callbacks/listeners, synchronize on callback completion using a latch/future or suitable test utility. Do not use a fixed sleep as proof the request ran.

With Spring event listeners or message-driven consumers, similarly wait for asynchronous processing to complete before asserting side effects.

## 13. Fallbacks, caches, and circuit breakers can hide HTTP calls

Consumers may use resilience mechanisms:

- A cache returns a prior result.
- A circuit breaker opens and invokes a fallback.
- A retry template decides not to send a request.
- A local adapter returns a stale value.
- A feature flag selects a different implementation.
- Service discovery routes to another endpoint.
- Offline mode uses a local fixture.

A test can PASS because it received a response from a fallback or cached result. If the goal is to verify the HTTP client, design fixtures to guarantee the network path is used:

1. Use a fresh ID not present in the cache.
2. Disable the cache in tests or verify a cache miss.
3. Put the circuit breaker in a state allowing calls.
4. Disable fallbacks only in scenarios testing outbound calls, or assert fallback paths separately.
5. Check the request journal/mock interactions.
6. Assert a unique response value supplied only by the mock server.

Do not disable resilience everywhere across all tests. Separate happy-path outbound call tests from fallback/circuit-breaker tests.

## 14. Response ignored even though the request was sent

Sometimes the client sends the request, yet the application ignores the response:

- A method calls the client and discards the return value.
- An exception is caught and swallowed.
- A reactive chain fails to map the response into the result.
- Retry/fallback replaces the original outcome.
- The test asserts only HTTP request count without asserting business outcomes.

Example:

```java
void reserve(ReservationRequest request) {
    inventoryClient.reserve(request);
    // Response is ignored.
}
```

If the consumer depends on the reservation ID or status, the test must verify those fields reach the business outcome:

```java
ReservationResult result =
    reservationService.reserve(testRequest());

assertThat(result.reservationId())
    .isEqualTo("res-test-801");
assertThat(result.status())
    .isEqualTo("RESERVED");
```

A valid request whose response is discarded can still be a bug. Contract tests should protect behavior the client genuinely relies on, not merely prove network traffic occurred.

## 15. Spring Cloud Contract Stub Runner: stub runs yet consumer client may not have called it

Stub Runner downloads artifacts and launches stubs for consumer tests. The Runner starting successfully only proves the artifact resolved and the server was created. It does not invoke the HTTP client by itself.

Example:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:inventory-service:4.2.0:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class InventoryClientContractTest {

    @Autowired
    InventoryHttpClient inventoryClient;

    @Test
    void loadsReservation() {
        ReservationResponse response =
            inventoryClient.getReservation("res-test-801");

        assertThat(response.reservationId())
            .isEqualTo("res-test-801");
    }
}
```

This example assumes the test context configures the client's base URL to the port assigned by Stub Runner. Adding `@AutoConfigureStubRunner` without wiring the port/service discovery to the client can leave the client calling a default host.

Verify:

- Artifact coordinates/version resolved.
- Which port/service mapping Stub Runner reported.
- HTTP client uses the right host/port.
- Test calls the real client bean.
- Stub response affects the assertion outcome.
- The client bean itself is not mocked in the same test.

### 15.1. Stub Runner is not provider verification

Stub Runner serves consumer tests. Provider verification is a separate test flow running against the provider implementation. A consumer test passing green with Stub Runner does not prove the running provider satisfies the contract.

## 16. Pact mock server does not call the application automatically

The Pact mock server waits for requests. The Pact DSL describes interactions; the JUnit extension manages the server; yet **the test must still invoke consumer code**.

A red flag:

```java
@Test
@PactTestFor(pactMethod = "reserveStock")
void contractExists() {
    assertThat(true).isTrue();
}
```

If the test method makes no HTTP client call, no request is sent. Depending on the extension and version, interaction verification may cause the test to fail when the interaction is unused; even so, do not rely on that instead of reading test reports and verifying the test path. Having a `@Pact` method declared in the class is not evidence the consumer client executed.

Invoke the actual service/use case production uses, then verify the response was consumed by the application.

## 17. Ensure the test uses the bean wired in production

A test can instantiate a client manually and pass, while the Spring production wiring uses a different bean. This matters especially when there are:

- Multiple HTTP clients for multiple providers.
- Distinct qualifiers.
- `RestClient`/`WebClient` builders with dedicated interceptors.
- OAuth token relay.
- Correlation ID propagation.
- Custom timeout/retry configuration.
- Custom Jackson/`ObjectMapper` modules.
- Base URLs injected per profile.

There are two testing levels:

**Client boundary test:** instantiate the exact client class with the mock server's base URL, checking serialization and HTTP interaction.

**Spring wiring integration test:** boot the application context, obtain the production bean injected into the service, and configure the mock endpoint before bean creation.

If you only test a constructor with a manually created `RestClient`, you tested the client class but not necessarily the bean configuration the application actually uses. Document the scope in test names and reports.

## 18. Spring Boot test example with WireMock and a real client

With WireMock, you can start a server and configure the URL for the application context. The example below illustrates this with WireMock JUnit Jupiter; exact APIs depend on the extension version:

```java
@SpringBootTest
@AutoConfigureWireMock(port = 0)
class InventoryClientWiringTest {

    @Autowired
    InventoryHttpClient inventoryClient;

    @Test
    void callsConfiguredInventoryEndpoint() {
        stubFor(
            get(urlEqualTo("/api/reservations/res-test-801"))
                .willReturn(
                    okJson("""
                        {
                          "reservationId": "res-test-801",
                          "status": "RESERVED"
                        }
                        """)
                )
        );

        ReservationResponse response =
            inventoryClient.getReservation("res-test-801");

        assertThat(response.status()).isEqualTo("RESERVED");

        verify(
            getRequestedFor(
                urlEqualTo("/api/reservations/res-test-801")
            )
        );
    }
}
```

In this setup, ensure the URL property used by `InventoryHttpClient` is bound to the dynamic WireMock port. Some extensions provide automatic property injection; otherwise, use dynamic property registration or appropriate test configuration.

Do not assume an annotation automatically replaces all outbound URLs in the application. Check the exact property key and bean construction.

## 19. Test slices can exclude outbound clients

`@WebMvcTest` typically loads only the controller and selected MVC components. If the controller calls a service that calls the Inventory client, the slice test may mock the service/client to focus on the controller.

That makes sense for an MVC test, yet it cannot be counted as a consumer HTTP client test.

Layering example:

| Test type | What is mocked? | Real HTTP client needed? |
|---|---|---:|
| Controller MVC slice | Service mock | No |
| Service unit test | Inventory client mock | No |
| Inventory client contract test | Provider HTTP mock server | Yes |
| Full service integration test | Provider stub or test environment | Yes, if outbound is in scope |
| Provider verification | Do not mock provider boundary | Runs real provider |

Do not force a single test slice to do everything. Separating tests by responsibility keeps reports from being misleading.

## 20. A generated contract artifact does not prove a client call

In a Pact workflow, a Pact JSON file might exist from a previous run or remain in build outputs. Seeing that file does not prove the current test sent a request.

Check:

- Was the file generated in the current test run or pulled from cache?
- Does the consumer version match the commit being built?
- Does the test report record the exact Pact test method as executed?
- Did the mock server receive the interaction?
- Did the test method call the real client/service?
- Does artifact publishing run even if tests are skipped?

Do not publish a new Pact simply because an old JSON file remains in the workspace. Builds should output into clean/managed directories and tag metadata with the commit.

With SCC, a stub JAR can also be packaged from contract sources even if consumer tests did not run. The existence of a stub artifact is not evidence that client tests executed.

## 21. Green CI yet tests did not run: check discovery and filters

Several situations cause false-green builds:

- Test class does not match Surefire/Gradle test discovery naming conventions.
- Test sits in the wrong source set or directory.
- JUnit 4/JUnit 5 engine dependencies do not match.
- Test is marked `@Disabled` or fails a condition.
- CI profile excludes the required test tag.
- Maven Surefire/Failsafe excludes the package/class.
- Gradle task runs only unit tests, not the contract test task.
- Release job passes a skip-tests flag.
- Pipeline does not fail when expected test count is zero.

Reports must confirm the test method actually executed, not merely compiled. If a test was skipped, distinguish intentional skips from accidental skips.

### 21.1. Inspect test reports, not just exit codes

Exit code 0 can mean "no tests were selected." Check the report:

- Does the test suite/class appear?
- Are discovered/executed test counts right?
- Is the contract test method status PASS or SKIPPED?
- Did an assumption/condition abort cause the test to skip?
- Was an old report mistakenly read from a prior build?
- Do CI artifacts/reports belong to the right commit?

Do not use a total unit test count to conclude consumer contract tests ran.

## 22. A test might call the wrong endpoint or client

A service can have multiple clients:

```java
class ReservationService {
    private final InventoryHttpClient inventoryClient;
    private final WarehouseAdminClient adminClient;
}
```

A test might mock `inventoryClient` yet inadvertently call `adminClient`; or configure the base URL for a different client. Class/field names alone do not prove the call path.

Tracing steps:

1. Identify the use case the test invokes.
2. Follow the dependencies injected into that use case.
3. Check bean qualifiers/profiles/conditions.
4. Locate the base URL property of the specific client.
5. Confirm the request appears on the corresponding mock server.
6. Assert that a response field unique to that interaction is used.

If multiple provider mock servers run in parallel, use dynamic ports and separate endpoints; avoid shared static URLs that cause tests to hit the wrong server.

## 23. Request is sent yet the matcher fails

Once the real client runs, the test may fail because the request does not match the Pact/WireMock interaction:

- Wrong HTTP method.
- Path has a different prefix/version.
- Query parameter missing or encoded differently.
- `Content-Type`/`Accept` header differs.
- Body field is a string instead of a number.
- Null field dropped from JSON.
- Correlation header added.
- Trailing slash or URL encoding differs.

This is a good sign: the client actually ran and the mock server observed the request, yet the request does not meet the contract. Do not immediately broaden the matcher. Determine whether the difference is acceptable behavior or a breaking change.

Example `quantity`:

```json
{"quantity": 2}
```

differs from:

```json
{"quantity": "2"}
```

The consumer client may serialize the DTO with the wrong type; the contract should catch that bug if the provider requires a number.

## 24. Response returned yet deserialization/mapping fails

A request can match and the server return a response, yet the client still handles it wrongly:

- DTO field name does not match JSON.
- Different Jackson naming strategy.
- Enum does not recognize a new value.
- Empty response body while code always parses JSON.
- Status 204 goes through a decoder requiring a body.
- Error response parsed as success DTO.
- Wrong `Content-Type` prevents converter selection.
- Incorrect numeric/date/time format.
- Exception caught and replaced with a default response.

Consumer contract tests must assert the result actually returned by the client, or the corresponding exception/domain error. Asserting request count alone is insufficient.

## 25. Do not let fallbacks turn tests "green" unknowingly

Example client with fallback:

```java
public ReservationResponse reserve(ReservationRequest request) {
    try {
        return httpClient.reserve(request);
    } catch (RuntimeException ex) {
        return ReservationResponse.pending();
    }
}
```

If the mock server receives no request or the HTTP client fails, the fallback still returns a valid object and the test can PASS if assertions are too loose. To detect this:

- Assert statuses/IDs that only exist in the contract response.
- Assert that no fallback occurs in happy-path scenarios.
- Verify the mock server received the request.
- Keep dedicated tests for fallback when the provider is unavailable.
- Check fallback logs/metrics in tests if that behavior matters.

Do not remove fallbacks from production just to make contract tests pass. Distinguish normal scenarios from resilience scenarios.

## 26. Caches can prevent requests from being sent

If the client uses caching, the first test run may hit the mock server while subsequent runs return cached values without sending requests. Then a request-verification test can fail or be masked if network interactions are not asserted.

Use fresh identifiers per test or reset the cache. If cache behavior is the target, write dedicated tests:

- Cache miss → request is sent.
- Cache hit → request is not sent.
- Cache expiration → request is sent again.
- Whether error responses are cached per policy.

Consumer contract tests for outbound APIs should actively ensure a cache miss when verifying HTTP interactions.

## 27. Diagnosing by symptom

| Symptom | Most likely cause | First check |
|---|---|---|
| Test PASSES, Pact mock server has no interaction | Client never called or test path mocked | Search for mocks/bean replacements and read test method |
| Test PASSES, WireMock request journal empty | Wrong host/port or fallback/cache | Check runtime base URL |
| Pact file exists yet test method did not run | Stale artifact or test only declared DSL | Check timestamp/build report/commit |
| Test only PASSES when using Mockito | Client replaced by mock | Separate unit tests and contract tests |
| WebClient test finishes immediately | Publisher not subscribed | Use `StepVerifier` or await completion |
| Future not completed | Async request not awaited | Await future/callback |
| Request goes to wrong port | Dynamic port not injected | Check property before bean initialization |
| Request matches yet result assertion fails | Response mapping/fallback | Check DTO, converter, exception handling |
| Test green against real provider URL yet no mock request | Test called wrong endpoint | Check service discovery/base URL |
| CI green yet local runs different tests | Different filter/source set/engine | Compare test reports and task config |
| Consumer test PASSES yet provider fails | Consumer expectation not yet met by provider | Run provider verification and classify mismatch |
| Stub Runner starts PASS yet test makes no call | Runner only launched server | Invoke client and verify response |
| Test flaky by execution order | Shared cache/async cleanup | Isolate state and await request completion |

## 28. Ordered diagnostic workflow

When receiving a bug report that "the consumer test is green yet the real client never executed," follow this sequence:

### Step 1 — Confirm the test actually ran

Read the test report for the exact build/commit. Confirm the class and method executed rather than being skipped/ignored.

### Step 2 — Confirm the test uses the contract harness

Verify the Pact extension/mock server or Stub Runner/WireMock was initialized properly and the interaction was selected.

### Step 3 — Find mocked beans

Look for `@Mock`, `@MockBean`, `@MockitoBean`, `@Primary` test configurations, and constructor fakes. Identify which client bean is actually injected.

### Step 4 — Trace the call graph

From the test method, trace through the use case/service to the HTTP client method. Ensure no stubbed service or branch bypasses the call path.

### Step 5 — Verify the endpoint

Inspect the runtime base URL, dynamic port, service discovery, and profile. Ensure the client calls the right mock server.

### Step 6 — Await asynchronous execution

If the client returns `Mono`/`Flux`/`Future` or uses `@Async`, confirm the test subscribes/awaits completion before the mock server shuts down.

### Step 7 — Verify the real request

Check Pact interaction results or the WireMock request journal. Verify method/path/headers/body.

### Step 8 — Verify the response is used

Assert that the domain result/error comes from the contract response. Verify fallbacks/caches did not mask the call path.

### Step 9 — Verify artifacts and CI

Cross-check Pact/stub artifacts against the current test run, version, and commit. Never treat old artifacts as fresh evidence.

### Step 10 — Report the exact scope

Keep consumer tests, provider verification, and broker/deployment compatibility separate. Do not lump them under a single generic PASS label.

## 29. Designing the test suite to prevent recurrence

Separate tests by boundary:

| Test | Dependency | Goal | What not to conclude |
|---|---|---|---|
| `ReservationService` unit test | `InventoryHttpClient` mock | Mapping/fallback logic | HTTP client works |
| `InventoryHttpClient` contract test | Pact mock server | Request/response through real client | Real provider is compatible |
| Spring wiring test | Pact/WireMock server | Production bean configured properly | Real provider or real broker works |
| Provider verification | Provider implementation | Provider meets contract | Deployed consumers compatible in all environments |
| Broker integration test | Real Kafka/RabbitMQ | Messaging transport semantics | All consumer HTTP contracts pass |
| Deployment compatibility check | Broker/version metadata | Version permitted to deploy per policy | Runtime is guaranteed error-free |

A test name should express its boundary, e.g., `InventoryHttpClientPactTest` rather than `InventoryContractTest` if the class only tests the client. Reports should use accurate terminology as well.

## 30. Complete consumer test example at the HTTP client boundary

The following example combines a real client, the Pact mock server, and result assertions:

```java
public record ReservationRequest(
    String orderId,
    String sku,
    int quantity
) {}

public record ReservationResponse(
    String reservationId,
    String status
) {}

public class InventoryHttpClient {

    private final RestClient restClient;

    public InventoryHttpClient(RestClient restClient) {
        this.restClient = restClient;
    }

    public ReservationResponse reserve(
            ReservationRequest request) {
        return restClient.post()
            .uri("/api/reservations")
            .contentType(MediaType.APPLICATION_JSON)
            .body(request)
            .retrieve()
            .body(ReservationResponse.class);
    }
}
```

Test using the Pact mock server:

```java
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "InventoryService")
class InventoryHttpClientPactTest {

    @Pact(consumer = "OrderService")
    RequestResponsePact createReservation(
            PactDslWithProvider builder) {
        return builder
            .uponReceiving("a valid reservation request")
            .path("/api/reservations")
            .method("POST")
            .headers(Map.of(
                "Content-Type", "application/json"
            ))
            .body(new PactDslJsonBody()
                .stringValue("orderId", "ord-test-801")
                .stringValue("sku", "SKU-TEST-801")
                .integerType("quantity", 2))
            .willRespondWith()
            .status(201)
            .headers(Map.of(
                "Content-Type", "application/json"
            ))
            .body(new PactDslJsonBody()
                .stringType("reservationId", "res-test-801")
                .stringValue("status", "RESERVED"))
            .toPact();
    }

    @Test
    @PactTestFor(pactMethod = "createReservation")
    void sendsHttpRequestAndUsesResponse(MockServer mockServer) {
        RestClient restClient = RestClient.builder()
            .baseUrl(mockServer.getUrl())
            .build();

        InventoryHttpClient client =
            new InventoryHttpClient(restClient);

        ReservationResponse response = client.reserve(
            new ReservationRequest(
                "ord-test-801",
                "SKU-TEST-801",
                2
            )
        );

        assertThat(response.reservationId())
            .isEqualTo("res-test-801");
        assertThat(response.status())
            .isEqualTo("RESERVED");
    }
}
```

Adjust imports/APIs according to your Pact JVM and Spring Framework versions. In real projects, you can inject the client bean from the Spring context instead of manually constructing the client; in that case, ensure the bean's base URL is configured with the Pact mock server before the context creates the bean.

Key criteria:

- The test method calls `client.reserve`.
- The client is the real implementation, not a Mockito mock.
- Base URL points to the Pact mock server.
- The Pact interaction is bound to the test method.
- Request has body/headers matching the contract.
- Response is deserialized.
- Assertions confirm the response was used.

## 31. Consumer test with SCC Stub Runner

If the provider publishes a stub JAR via Spring Cloud Contract, the consumer can use Stub Runner. Example:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example:inventory-service:4.2.0:stubs",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class InventoryClientStubRunnerTest {

    @Autowired
    InventoryHttpClient inventoryClient;

    @Test
    void usesInventoryClientAgainstVersionedStub() {
        ReservationResponse response =
            inventoryClient.reserve(
                new ReservationRequest(
                    "ord-test-801",
                    "SKU-TEST-801",
                    2
                )
            );

        assertThat(response.status()).isEqualTo("RESERVED");
    }
}
```

This test is only valid when the `InventoryHttpClient` base URL configuration points to the port supplied by Stub Runner. The annotation resolving/starting the stub does not guarantee the client bean knows that endpoint.

If the test mocks `InventoryHttpClient` with `@MockitoBean`, Stub Runner may still boot and the test remain green, yet the HTTP client is never invoked. Verify wiring before concluding.

## 32. Checking async and mock server cleanup

Some bugs appear only when the test finishes:

- Client runs on an executor after the test method returns.
- Pact extension stops the server before the request is sent.
- WireMock resets before the request completes.
- Test uses an event listener without waiting for the handler.
- Future exception is swallowed.
- Reactor chain is built without subscribing.

Synchronize the lifecycle:

1. Start the mock server.
2. Create/inject the client using the server endpoint.
3. Invoke the use case/client.
4. Await response/completion with a timeout.
5. Assert outcomes and interactions.
6. Let the test framework clean up the server after all requests finish.

Do not share a static server across test classes without proper reset/serialization; request journals or scenario state can leak between tests.

## 33. What not to do when fixing false-green tests

- Do not delete request assertions because they are failing.
- Do not replace the real HTTP client with a mock to avoid network mismatches.
- Do not change Pact matchers to overly broad regexes just so interactions match.
- Do not point at a provider production endpoint to "make the test send a request."
- Do not add fixed sleeps instead of awaiting/subscribing.
- Do not publish old Pact/stub artifacts as though freshly tested.
- Do not disable test discovery/filters or mark tests ignored.
- Do not call a test binder/stub runner a broker integration test.
- Do not report provider verification PASS when the consumer only called a mock server.
- Do not edit the contract to reflect a fake response that is not the API agreed upon by consumer and provider.

The goal is to restore the consumer's true execution path, then classify mismatches at their actual origin.

## 34. Hands-on exercise: finding why a green consumer test never ran the client

Suppose Order Service has this test:

```java
@SpringBootTest
class ReservationContractTest {

    @MockitoBean
    InventoryHttpClient inventoryClient;

    @Test
    void createsReservation() {
        when(inventoryClient.reserve(any()))
            .thenReturn(
                new ReservationResponse(
                    "res-test-801",
                    "RESERVED"
                )
            );

        ReservationResult result =
            reservationService().reserve(testRequest());

        assertThat(result.status()).isEqualTo("RESERVED");
    }
}
```

The test PASSES yet the Pact mock server receives no request.

Investigation:

1. Test report confirms `createsReservation` actually ran.
2. `@MockitoBean` replaces the real client bean with a mock.
3. `ReservationService` receives the response from Mockito.
4. No HTTP request is created.
5. The Pact interaction was never executed.
6. Split this test into a service unit test, keeping the mock.
7. Create a new test for `InventoryHttpClient`, removing the client mock and configuring the Pact mock server URL.
8. Call the real client with a synthetic request.
9. Assert response fields and the Pact interaction.
10. If Spring wiring needs verification, add a separate context test with the real client bean and dynamic mock URL.

### 34.1. Variants to self-check

**Variant A — WebClient:** method returns `Mono` yet the test only asserts the publisher is non-null. Fix with `StepVerifier` and verify the interaction.

**Variant B — Wrong port:** Pact server uses a dynamic port yet the client still points to `localhost:8080`. Fix property/base URL before bean initialization.

**Variant C — Fallback:** circuit breaker opens and returns pending result. Create a happy-path test ensuring the request reaches the mock server, while keeping a separate test for fallback.

**Variant D — Stub Runner:** runner starts successfully yet the client is mocked. Remove the mock in the client contract test and verify the request reaches the stub.

**Variant E — Test discovery:** class is not discovered by the runner. Fix source set/filter/engine and check the report.

### 34.2. Passing criteria

- Identify the exact test method that actually ran.
- Pinpoint which bean was mocked/faked.
- Prove the real client was called.
- Prove the request reached the right mock server.
- Response was deserialized and used in business outcomes.
- Distinguish consumer evidence from provider verification.
- CI report marks PASS only for tests that actually executed.

## 35. Checklist before concluding a consumer contract test PASS

- [ ] Test class/method is discovered and executed by the test runner.
- [ ] Test is not unintentionally disabled/skipped/excluded.
- [ ] Pact interaction is bound to the running test method.
- [ ] Test method invokes the real use case/client to be protected.
- [ ] HTTP client bean is not replaced with a Mockito mock.
- [ ] No fake service above bypasses the outbound client.
- [ ] Spring profile/test configuration does not select an unintended adapter.
- [ ] Base URL uses the exact dynamic host/port of the Pact mock server or Stub Runner.
- [ ] Client bean is initialized after the mock endpoint is ready.
- [ ] Reactive publishers are subscribed to and complete.
- [ ] Futures/callbacks/async operations are awaited with a timeout.
- [ ] Caches/fallbacks/circuit breakers do not mask happy-path requests.
- [ ] Mock server receives the exact method/path/query/headers/body.
- [ ] Response is deserialized through the real client.
- [ ] Assertions verify fields/status/errors used by the consumer.
- [ ] Mock server cleanup occurs after all requests finish.
- [ ] Test report belongs to the exact current commit and run.
- [ ] Pact/stub artifacts are not mistakenly taken from an old build.
- [ ] Consumer tests are reported separately from provider verification.
- [ ] Broker/deployment compatibility is not inferred from a mock server PASS.

## 36. Conclusion

A consumer test passing green without executing the real client usually happens because the test only checks DSL/fixtures, mocks the wrong HTTP client, uses the wrong Spring test context, calls the wrong endpoint, or fails to await asynchronous requests. A green result in those cases proves only that test doubles and internal assertions work; it does not prove the consumer constructs valid HTTP requests.

The fix is to trace from the test method to the use case and HTTP client, keep the real client implementation, configure the right Pact mock server/Stub Runner endpoint, await reactive/async execution, verify the request reached the mock server, and check that the response is used in business logic. Unit tests with mocks remain useful, but they must be named accurately and never used as consumer contract evidence.

**A consumer contract test PASSES** when consumer code actually sends the interaction to the contract mock/stub and processes the response as expected. **Provider verification PASSES** only when the provider implementation runs and satisfies the contract. **Broker/deployment compatibility PASSES** is a separate decision based on corresponding versions and evidence. Keeping these three conclusions distinct makes green CI meaningful and stops simulated tests from hiding real integration bugs.
