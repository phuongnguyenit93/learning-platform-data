# Dynamic Port, Base URL, or Reused HTTP Connection Errors

In contract testing, a test can fail even when both the contract and implementation are right simply because the test sends requests to the wrong port, constructs the wrong base URL, or reuses an HTTP connection opened by a previous run. These failures frequently appear when Spring Boot starts on a dynamic port, Stub Runner allocates its own port, Pact verifier targets the provider, or multiple tests run in parallel sharing HTTP client configurations.

The symptoms can mimic API bugs: connection refused, timeouts, 404s, responses from the wrong service, or tests failing only in full-suite runs. Diagnosing them properly requires tracing **the address the test intended to call, the address the server actually listens on, the URL built by the client, and the lifecycle of the connection pool**.

This lesson belongs to the **Troubleshooting** chapter in the practical Java/Spring contract testing module using Pact, Pact Broker, and Spring Cloud Contract. It focuses on resolving dynamic port, base URL, and reused HTTP connection bugs across provider verification, consumer tests with stubs, generated tests, and CI/CD.

## 1. Distinguishing port, base URL, and HTTP connection

These three concepts are related yet not interchangeable.

| Component | Example | Meaning |
|---|---|---|
| Host | `127.0.0.1` or `localhost` | Machine/interface the client connects to |
| Port | `49172` | TCP port the server listens on |
| Scheme | `http` or `https` | Protocol and how the connection is established |
| Base URL | `http://127.0.0.1:49172` | Root address from which the client builds requests |
| Context path | `/inventory` | Deployment prefix of the application |
| Endpoint path | `/api/stock/SKU-42` | Operation path |
| Connection | Held or closed TCP connection | Transport channel an HTTP client may reuse |
| Connection pool | Set of connections managed by the client | Keeps connections per route for reuse |

A complete request might be:

```text
http://127.0.0.1:49172/inventory/api/stock/SKU-42
```

Here the base URL is `http://127.0.0.1:49172`, the context path is `/inventory`, and the endpoint path is `/api/stock/SKU-42`.

If the test omits the context path, the request reaches the right port yet receives 404. If it uses the wrong port, the connection may be refused or reach a different service. If the URL is right yet an old connection is no longer valid, the client may report reset or stale connection errors.

## 2. Why use dynamic ports?

Spring Boot can boot an embedded server on an OS-assigned port via:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class InventoryHttpContractTest {
}
```

Dynamic ports prevent collisions when multiple developers run tests on the same machine, CI runs parallel jobs or forks, a suite starts multiple provider/stub servers, the default port is occupied by another application, or tests spin up multiple independent application contexts.

Do not assume the port is `8080` merely because production usually uses that port. When using `RANDOM_PORT`, tests must obtain the actual port assigned by Spring Boot for the current context.

### Getting the port from Spring Boot

In JUnit 5:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class InventoryHttpContractTest {

    @LocalServerPort
    int port;

    @Test
    void serverHasAnAssignedPort() {
        assertThat(port).isPositive();
    }
}
```

`@LocalServerPort` is injected after the test context's embedded server starts. That value is the port the HTTP client must use.

If using `WebEnvironment.MOCK` or a test slice creating only `MockMvc`, there is no embedded TCP server to inject a port. Do not use `@LocalServerPort` in test modes that do not start a real server.

## 3. Error from hardcoding a fixed port

An older test might write:

```java
RestAssured.baseURI = "http://localhost";
RestAssured.port = 8080;
```

When the suite moves to `RANDOM_PORT`, the server listens on a different port while Rest Assured still sends requests to `8080`.

Symptoms:

- Connection refused if nothing listens on `8080`.
- Test hits an unrelated developer app running on `8080`.
- Test passes locally yet fails on CI.
- Results vary by test order or environment.

Fix by reading the runtime port and passing it directly into the request:

```java
String baseUri = "http://127.0.0.1:" + port;

given()
    .baseUri(baseUri)
.when()
    .get("/api/stock/SKU-42")
.then()
    .statusCode(200);
```

The example uses the Rest Assured DSL. In real projects, you can construct a request specification after the port is injected and reuse it within the test context, provided the target does not change.

Never store dynamic ports in static configuration files or commit a port observed from an earlier run.

## 4. Distinguishing provider dynamic ports from stub dynamic ports

A consumer test may involve multiple servers:

- Consumer application running on one port.
- Inventory stub running on another port.
- Pricing stub running on another port.
- Provider verification starting the provider on its own port.

These ports have independent lifecycles. You cannot use the consumer application's port to call a provider stub, or a stub's port to call the real provider.

Example:

```text
consumer application:  127.0.0.1:49172
inventory stub:        127.0.0.1:49173
pricing stub:          127.0.0.1:49174
provider verification: 127.0.0.1:49175
```

Variable names should express their role clearly:

```java
int consumerPort;
int inventoryStubPort;
int pricingStubPort;
int providerVerificationPort;
```

A generic variable named `port` in a multi-server test is easy to misassign. When logging, print the service name alongside host/port rather than a bare port number.

## 5. Obtaining ports from Spring Cloud Contract Stub Runner

Stub Runner can launch multiple stub servers from configured artifacts. With dynamic ports, use the port-injection mechanism provided by Stub Runner instead of assuming default ports.

Example:

```java
@SpringBootTest
@AutoConfigureStubRunner(
    ids = "com.example.inventory:inventory-service:2.8.0:stubs:0",
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
class OrderInventoryContractTest {

    @StubRunnerPort("inventory-service")
    int inventoryStubPort;
}
```

In this configuration, the trailing `0` requests a dynamic port per the example's Stub Runner syntax. `@StubRunnerPort` retrieves the port of the stub identified by that name. Exact artifact identifier syntax and injection APIs must match your Spring Cloud Contract version.

### Things to verify

- Artifact resolved with the right group, artifact, version, and classifier.
- Stub server started.
- Injected port belongs to the right stub ID.
- Client uses the port after Stub Runner is ready.
- If multiple artifacts share names, use unambiguous identifiers.
- Do not copy ports from logs of a previous run.

If a test has multiple stubs, inject each port separately and bind each HTTP client to its matching provider.

## 6. Obtaining the port for Pact provider verification

With Pact JVM and JUnit 5, provider verification typically boots Spring Boot on a random port and configures the verifier target per invocation.

Example:

```java
@Provider("inventory-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class InventoryPactVerificationTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void configureTarget(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port));
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

Meaning:

1. Spring Boot starts the provider in the test context.
2. `@LocalServerPort` receives the actual port.
3. Before each interaction, the Pact verification context receives the matching host/port target.
4. The verifier sends requests to the running provider.

`HttpTestTarget` constructor/imports and context configuration depend on your Pact JVM version. The essence is that the target must use the runtime port of the right provider instance, not a default port or another service's port.

If the application has a context path, configure the target path according to how the application is mounted. Do not add the path prefix to both the base target and the contract path if that causes the prefix to appear twice.

## 7. MockMvc does not use a TCP port

Another source of confusion is mixing `MockMvc` test mode with a real HTTP server.

```java
@SpringBootTest
@AutoConfigureMockMvc
class InventoryMvcContractTest {

    @Autowired
    MockMvc mockMvc;
}
```

In this mode, requests travel through Spring MVC inside the JVM. The test does not need a TCP host/port. Some generated tests use the Rest Assured MockMvc adapter:

```java
@BeforeEach
void configureMvc() {
    RestAssuredMockMvc.mockMvc(mockMvc);
}
```

If a test uses `MockMvc` yet configures a random HTTP port and sends requests via the Rest Assured HTTP client, it switches to a different execution path than the intended adapter.

Conversely, if tests are configured to run over real HTTP yet only `MockMvc` was initialized, generated requests may lack the expected target.

Identify the test mode explicitly:

| Mode | Target |
|---|---|
| `MockMvc` | `MockMvc` inside Spring context |
| Real HTTP | Host + port of embedded server |
| `WebTestClient` | Client bound to WebFlux/application or server |
| Stub Runner | Host + port of stub server |

Do not configure multiple adapters simultaneously if generated tests use only one type.

## 8. Errors combining base URL and endpoint path

A URL can be assembled from multiple pieces:

```text
scheme://host:port + context-path + endpoint-path + query
```

For example, an app with context path `/inventory` and endpoint `/api/stock/{sku}`. Valid URL:

```text
http://127.0.0.1:49172/inventory/api/stock/SKU-42
```

Common mistakes:

| Constructed URL | Cause |
|---|---|
| `http://127.0.0.1:49172/api/stock/SKU-42` | Missing context path |
| `http://127.0.0.1:49172/inventory/inventory/api/stock/SKU-42` | Context path added twice |
| `http://127.0.0.1:49172inventory/api/stock/SKU-42` | Missing separator slash |
| `http://127.0.0.1:49172//api/stock/SKU-42` | Inconsistent slash concatenation |
| `http://127.0.0.1:49172/api/stock/SKU-42?` | Query builder leaves stray or empty `?` |

Keep base URL and path separate and let the HTTP client/URI builder handle composition. If string concatenation is unavoidable, normalize slashes and never encode path segments with naive string replacements.

## 9. Context path, servlet path, and reverse proxy prefix

Spring Boot may use:

- `server.servlet.context-path`: prefix of the entire web application.
- Servlet path: prefix used by servlet mapping.
- Reverse proxy/gateway prefix: prefix added or stripped outside the application.

These three prefixes are not necessarily identical.

Example:

```properties
server.servlet.context-path=/inventory
```

If the controller maps `/api/stock/{sku}`, requests to the embedded server must include the context path:

```text
http://localhost:49172/inventory/api/stock/SKU-42
```

Yet when deployed behind a gateway, the public URL might be `https://api.example.com/services/inventory/api/stock/SKU-42`. Tests hitting the embedded server directly do not automatically test the gateway prefix. Determine whether the test verifies the application boundary or the public ingress boundary.

### Do not alter contract paths to compensate for a wrong target

If the contract describes `/api/stock/{sku}` and the app has context path `/inventory`, test target configuration must reflect the context path. Do not inject prefixes into every contract path if the prefix belongs to deployment configuration rather than the operation itself.

## 10. Rest Assured global state can cause tests to hit the wrong server

Rest Assured has shared configurations like `RestAssured.baseURI`, `RestAssured.port`, and `RestAssured.basePath`. If multiple tests mutate these global variables, parallel tests can overwrite each other's configuration.

Risky example:

```java
@BeforeEach
void setUp() {
    RestAssured.port = inventoryStubPort;
}
```

Another test concurrently sets:

```java
@BeforeEach
void setUp() {
    RestAssured.port = pricingStubPort;
}
```

The outcome depends on thread timing when reading/writing global settings. The inventory test might send requests to the pricing stub or vice versa.

### Better approach: dedicated request specifications

```java
RequestSpecification inventoryRequest =
    new RequestSpecBuilder()
        .setBaseUri("http://127.0.0.1")
        .setPort(inventoryStubPort)
        .build();

given()
    .spec(inventoryRequest)
.when()
    .get("/api/stock/SKU-42")
.then()
    .statusCode(200);
```

Local request specifications keep host/port scoped to specific requests. If global Rest Assured configuration must be used in generated tests, ensure the suite does not run in parallel over the same global state, or isolate test execution/contexts appropriately.

## 11. Resetting global HTTP configuration after tests

If a project still modifies global Rest Assured configuration, restore it after tests to avoid leaking into subsequent tests.

Example:

```java
private int originalPort;

@BeforeEach
void configureTarget() {
    originalPort = RestAssured.port;
    RestAssured.port = port;
    RestAssured.baseURI = "http://127.0.0.1";
}

@AfterEach
void restoreTarget() {
    RestAssured.port = originalPort;
    RestAssured.reset();
}
```

This illustrates the concept; saving and restoring full state must account for base URI, base path, authentication, filters, request specifications, and other settings. `RestAssured.reset()` resets many global defaults; invoke it only if the suite does not rely on other preserved global settings.

A more sustainable solution remains dedicated request specifications or injected base-URL adapters. Resetting global state does not make tests thread-safe if parallel tests still mutate global configuration simultaneously.

## 12. Base path added twice

Suppose the contract path already contains `/api/stock/SKU-42`, yet the base class sets:

```java
RestAssured.basePath = "/api";
```

Requests can become:

```text
http://localhost:49172/api/api/stock/SKU-42
```

Then the server returns 404 even though the port is right. Keep rules consistent:

- If contract paths include the context/API prefix, leave `basePath` empty.
- If contract paths contain only resource paths, `basePath` can hold the shared prefix.
- Application context paths must be handled separately from endpoint paths.
- Never allow both reverse proxy prefixes and application context paths to be appended twice.

In provider verification, contracts usually describe paths at the API boundary. Target setup must match how the provider is mounted in the test environment.

## 13. localhost, 127.0.0.1, and IPv4/IPv6

`localhost` can resolve to IPv4 loopback or IPv6 loopback depending on OS and configuration. A server may bind one address while the client connects to another.

Example:

- Server binds `127.0.0.1`.
- Client resolves `localhost` to `::1`.
- Connection fails even though the port is right.

Or a server binds `0.0.0.0` inside a container while the test client uses a hostname unresolvable from its network namespace.

How to investigate:

1. Record the host the server binds to.
2. Record the hostname the client uses.
3. Check what address the hostname resolves to in that exact test environment.
4. Try consistent loopback addresses when client and server share a host.
5. With containers, use the host/port mapping provided by the runtime.

Do not swap hostnames randomly before confirming the server's bind interface. Using `127.0.0.1` is often helpful for same-host tests, yet it is not the right address for every container or remote runner.

## 14. Pitfall of picking a port by probing for a free socket

A common anti-pattern is opening `ServerSocket(0)` to grab a port, closing the socket, and then starting Spring Boot/WireMock on that port.

There is a gap between closing the socket and the server binding. Another process can claim that port. That is a race condition.

Do not:

1. Probe for a free port yourself.
2. Close the socket holding the port.
3. Save the port number in a variable.
4. Start the server later assuming the port is still free.

Let the framework manage random ports:

- Spring Boot `RANDOM_PORT`.
- Stub Runner dynamic ports.
- WireMock dynamic ports.
- Testcontainers mapped ports.

When the framework returns the port after the server has started, use that value. Do not build manual reserve-port schemes unless required by a framework that holds the socket reservation continuously.

## 15. WireMock and dynamic ports

A test using WireMock directly can configure dynamic ports, e.g., via Spring Cloud Contract WireMock integration or the WireMock JUnit extension depending on dependency versions.

Conceptual pattern:

```java
@AutoConfigureWireMock(port = 0)
@SpringBootTest
class InventoryWireMockTest {

    @Value("wiremock.server.port")
    int wireMockPort;
}
```

Exact property names and annotations depend on the integration used. With the WireMock JUnit extension, the API may expose the runtime port through the extension instance. Do not read port properties belonging to a different integration.

If using both Stub Runner and manual WireMock instances, know which service owns which server. Avoid spinning up two stub servers for the same provider so clients are never ambiguous about where to call.

## 16. What is a reused HTTP connection?

HTTP clients usually reuse TCP connections to reduce handshake overhead and improve throughput. A connection can stay in a pool and serve multiple requests to the same route.

Components such as Spring `RestClient` with its underlying request factory, `RestTemplate` using Apache HttpClient or another request factory, `WebClient` using the Reactor Netty connection pool, Apache HttpClient/OkHttp, and Pact/Rest Assured HTTP clients can persist or reuse connections depending on configuration and implementation.

Connection reuse is normal behavior. Problems arise when **the client retains a connection or route configuration that no longer matches the current server**.

Example:

1. A test starts a provider on port `49172`.
2. The HTTP client populates a connection pool to `localhost:49172`.
3. The Spring context closes or the provider server restarts.
4. Another test starts a new server on port `49218`.
5. The old client still holds the old base URL or stale pool state.
6. The next request goes to the old port or tries to write to a closed socket.

## 17. Symptoms of stale connections or old connection pools

Common failures:

| Symptom | Possibility |
|---|---|
| First call PASSES, next resets | Server closed keep-alive connection or pool holds old socket |
| Connection reset by peer | Socket closed by peer while client was using it |
| `NoHttpResponseException` | Client got no valid response from a pooled connection |
| Timeout after server restart | Client waits on old connection or new server is not ready yet |
| Test fails only in full suite | Shared client/global state or context reuse |
| Test hits port from prior run | Base URL/client built from old port |
| Response from wrong instance | Port reused or client points to wrong route |

Not every reset error is a stale connection. Server crashes, request timeouts, TLS mismatches, or proxies closing sockets can also cause resets. Check both server and client logs before concluding.

## 18. Connection pools do not automatically learn a test's new base URL

An HTTP client is typically created with a base URL/configuration at initialization time. If a test later changes ports while retaining the old client, the client will not automatically switch to the new port.

Example:

```java
RestClient client = RestClient.builder()
    .baseUrl("http://localhost:49172")
    .build();

// Server later restarts on port 49218.
// This client is still configured with port 49172.
```

The solution is to build the client from the current runtime port or inject the base URL via test configuration initialized at the right lifecycle phase.

Example:

```java
RestClient clientFor(int port) {
    return RestClient.builder()
        .baseUrl("http://127.0.0.1:" + port)
        .build();
}
```

If the client uses its own connection pool, close/dispose the pool when the test context shuts down. Do not create a brand-new pool on every single request if reuse within a stable context works; manage the lifecycle explicitly.

## 19. Spring TestContext cache and dynamic ports

The Spring TestContext Framework can cache `ApplicationContext` instances so test classes with matching configurations share a context. When a context is cached, its embedded server and port may also remain active.

This has two implications:

- Two test classes sharing a context can observe the same port; that is normal if they hit the same server instance.
- If the context is closed/recreated, the port can change; clients or global state holding the old port will break.

Do not assume every test method always receives a fresh port. Ports belong to the application context/server lifecycle, not an independent random number per method.

### When using @DirtiesContext

```java
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryContextTest {
}
```

`@DirtiesContext` marks the context for eviction from the cache at the configured scope. When the context restarts, the port can change. Any client or static configuration relying on the old port must be recreated.

Do not slap `@DirtiesContext` onto tests as a cure-all. It increases startup times and can mask lifecycle or shared-state bugs. Use it only when a test genuinely mutates context state so it cannot be reused.

## 20. Closing response bodies and releasing connections properly

Pooled HTTP clients usually require response bodies to be consumed or closed before connections return to the pool. If response streams are left open, the pool can exhaust connections or fail to reuse them cleanly.

With streaming/low-level clients, close responses in try-with-resources or the corresponding API. With Spring `RestClient`, methods reading bodies into objects/strings normally consume the response during mapping. With `WebClient`, manage subscriptions and body consumption carefully.

Example with Java `HttpClient`:

```java
HttpResponse<String> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofString()
);

assertThat(response.statusCode()).isEqualTo(200);
```

The body handler already reads the body into a `String`. If using an `InputStream` body handler, close the stream after reading.

Do not configure a connection pool smaller than concurrent request count without understanding the impact. If a suite runs many interactions in parallel, pool exhaustion can look like timeouts even when the provider is healthy.

## 21. Keep-alive and server restarts

HTTP/1.1 commonly supports persistent connections. Servers can close connections on idle timeouts, context shutdowns, or resource limits. The client may not notice the closed socket until the next request.

In tests, if the server restarts between interactions:

- Wait for the new server to be ready before sending requests.
- Create a new client/connection pool if the target changes.
- Close old clients/pools according to lifecycle.
- Do not reuse connections across restarts unless guaranteed by the framework.
- Avoid restarting the provider while generated tests are still running.

With HTTP/2, connections multiplex multiple streams; server shutdowns, `GOAWAY` frames, or pool reconfiguration also need management. Never assume all connection-reuse errors are just HTTP/1.1 keep-alive.

## 22. Do not use fixed sleeps to wait for a server

A common workaround:

```java
Thread.sleep(2000);
```

A fixed sleep does not prove the server is ready. On fast machines it wastes time; on slow CI runners two seconds may not be enough.

Use readiness signals instead:

- Spring TestContext starts tests only after the application context and embedded server start successfully.
- Stub Runner manages lifecycle to start stubs; read ports after context creation.
- Testcontainers offers wait strategies.
- For self-managed processes, poll a health endpoint or socket readiness with a bounded timeout.

Readiness checks must hit the exact new host/port. Never check a default port and then point tests at another port.

## 23. Base URL and client retained in a singleton Spring bean

Consumer applications commonly construct an HTTP client bean once:

```java
@Configuration
class InventoryClientConfiguration {

    @Bean
    RestClient inventoryRestClient(
        @Value("inventory.base-url") String baseUrl
    ) {
        return RestClient.builder()
            .baseUrl(baseUrl)
            .build();
    }
}
```

If the test context boots with a default base URL and Stub Runner assigns its port afterward, the already-created bean may still hold the old URL.

Remedies:

- Supply the right property before the client bean is constructed.
- Use dynamic property sources/context customizers matching the lifecycle.
- Or construct the adapter/client in the test after the port is available.
- Do not change a property after a singleton bean has been instantiated and expect the bean to update itself.
- If a test must switch targets across cases, design a factory/provider for the HTTP client instead of holding a stale immutable base URL.

The core rule is **URL configuration timing must precede client creation**.

## 24. DynamicPropertySource and startup order

With Testcontainers or other dynamic resources, Spring needs URLs/ports before creating beans that depend on them.

Conceptual pattern:

```java
@DynamicPropertySource
static void registerProperties(DynamicPropertyRegistry registry) {
    registry.add(
        "inventory.base-url",
        () -> "http://" + inventoryContainer.getHost()
            + ":" + inventoryContainer.getMappedPort(8080)
    );
}
```

This applies to Testcontainers when the container is already started according to the appropriate lifecycle. Do not call `getMappedPort` before the container starts. Container and extension declarations must ensure the container is ready before Spring resolves properties.

With Stub Runner, do not assume `@DynamicPropertySource` can retrieve ports if Stub Runner starts after Spring resolves properties. Pick an SCC-supported integration mechanism or configure the adapter in the appropriate test lifecycle. Avoid circular dependencies: Spring needs the URL to build a bean, yet the URL exists only after the context starts.

## 25. Multiple tests running in parallel sharing targets

When JUnit runs in parallel, shared mutable state causes races:

- `RestAssured.port` or `baseURI` is global.
- A static HTTP client holds a base URL.
- A shared WireMock instance is reset between tests.
- Two tests bind the same fixed port.
- A fixture resets the database while another test is calling the endpoint.
- One context closes while another test still uses its beans/clients.

Countermeasures:

1. Prefer per-test-context request specifications and clients.
2. Use framework-allocated dynamic ports.
3. Never mutate static HTTP configurations in parallel tests.
4. Separate stub instances or data namespaces where needed.
5. Never close shared application contexts while other tests depend on them.
6. If a library only supports global mutable state, disable parallelism for that test group or isolate via JVM/forks.
7. Log target/port per test class for diagnostics.

Do not blindly disable all test parallelism if only one subset relies on global state. Isolate just the contract test group with non-thread-safe setup.

## 26. Grouping errors by symptom

The table below helps quickly distinguish common errors:

| Symptom | Possible cause | Evidence to inspect |
|---|---|---|
| Connection refused | Wrong port, server not started, wrong bind interface | Server startup log, runtime port |
| Connect timeout | Host/network route, firewall, server not accepting | Client connect timeout, socket/listener |
| Read timeout | Server slow, hanging dependency, incomplete response | Server request log, dependency timing |
| 404 | Right port yet wrong path/context path or stub lacks mapping | Actual URL, context path, mapping log |
| 401/403 | Request hit right service yet security failed | Auth header, security log |
| Connection reset | Server closed socket, restart, stale keep-alive | Server lifecycle, pool diagnostics |
| `NoHttpResponseException` | Client pulled invalid connection | Pool state, idle timeout |
| Response from unknown service | Misassigned port or fixed-port collision with another service | PID/listener, response headers |
| Fails only when run in parallel | Global config/port/fixture race | Thread logs, test ordering |
| Fails only after `@DirtiesContext` | Client retained old port/context | Context lifecycle, client creation |
| Stub Runner has no port | Stub artifact failed to start or wrong ID | Stub Runner startup log, resolved coordinates |
| Test PASSES locally, FAILS on CI | Profile, port binding, IPv4/IPv6, cache | Runtime config and resolved target |

Distinguish connect timeout from read timeout: connect timeout happens before the connection is established; read timeout happens after the connection succeeded while the client awaits response data.

## 27. Ordered diagnostic workflow

When a contract test hits a port/base URL/connection reuse failure, do not tweak multiple settings at once. Follow this sequence:

### Step 1: Identify the target server

Record service name, test mode, and lifecycle owner: Spring Boot provider, Stub Runner, WireMock, Testcontainers, or a deployed environment.

### Step 2: Confirm server readiness

Find startup logs or readiness signals. Do not rely on default ports or fixed sleeps.

### Step 3: Capture the actual address

Record the host and port returned by the framework. For containers, use mapped host/port; for Spring Boot, use `@LocalServerPort`; for Stub Runner, use its port injection.

### Step 4: Print the final URL

Log normalized scheme, host, port, context path, base path, endpoint path, and query. Redact tokens or sensitive data.

### Step 5: Verify the request target

Confirm the HTTP client uses that exact URL. For Pact, check verifier target; for SCC generated tests, check adapter/mode; for consumer Stub Runner, check stub port.

### Step 6: Inspect connection lifecycle

If the URL is right yet reset/timeout occurs after the first call, inspect connection pool, keep-alive, response bodies, and server restarts.

### Step 7: Check concurrency and context reuse

Look for static config, singleton clients, parallel tests, or Spring context caching/eviction.

### Step 8: Classify the outcome

- Transport error: does not prove a contract mismatch yet.
- Wrong HTTP status/path: may be routing/config or behavior mismatch.
- Response received yet schema/body differs: investigate contract and implementation.
- Stub mapping mismatch: consumer request may violate contract or load wrong stub version.

Conclude a contract failure only after confirming the request reached the right target and the actual response was captured.

## 28. What to log for diagnostics without leaking sensitive data

A useful diagnostic log records:

```text
testClass=InventoryPactVerificationTest
service=inventory-service
targetHost=127.0.0.1
targetPort=49172
contextPath=/inventory
endpoint=/api/stock/SKU-42
httpClient=RestAssured
testMode=RANDOM_PORT
providerVersion=8f3a1c9d
attempt=1
```

For Stub Runner:

```text
consumer=order-service
stubCoordinate=com.example.inventory:inventory-service:2.8.0:stubs
stubMode=REMOTE
stubHost=127.0.0.1
stubPort=49173
```

Never log `Authorization` headers, access tokens, passwords, private keys, or bodies containing personal data. If correlation IDs are needed, use fake test values.

Logging the normalized request URL usually catches wrong prefixes/ports. If logging queries as well, strip tokens or secrets from query parameters.

## 29. Timeouts and retries must be intentional

A client needs separate timeouts:

- Connect timeout: maximum time to establish the TCP connection.
- Response/read timeout: maximum time waiting for data.
- Pool acquisition timeout: maximum time waiting for a connection from the pool.
- Overall test timeout: upper bound for total test duration.

If timeouts are too short, slow CI runners produce false failures. If too long, wrong server/port bugs hang pipelines needlessly.

Retries also demand care:

- GET requests can usually be retried if policy allows.
- POST/PUT can cause side effects or duplicate operations if the provider processed the request yet the response was lost.
- Contract verification must not retry indefinitely, as that can mask connection lifecycle bugs.
- Retries never fix a wrong base URL or nonexistent port.

When testing against stubs, a retry sends multiple requests and can advance stub scenario/state sequences unexpectedly. Set explicit retry policies and report attempt counts.

## 30. HTTP/HTTPS and TLS mismatches

A wrong scheme in the base URL also triggers connection errors:

- Test server runs HTTP only while client uses HTTPS.
- Server enables TLS while client uses HTTP.
- Test certificate is untrusted.
- Certificate hostname does not match client host.
- Environment proxy injects TLS or unexpected routing.

Check the scheme before investigating matchers. `https://localhost:49172` is not equivalent to `http://localhost:49172`.

In internal tests, use HTTP if the test server is configured for HTTP. If contracts or gateway tests require TLS, configure dedicated test certificates/truststores and keep hostnames/SANs matching. Never disable certificate validation globally just to make tests green.

## 31. Context path and proxy prefix in Pact/SCC

Contracts usually describe endpoint paths according to the API contract. However, a provider may be deployed under a context path, or public traffic may pass through a gateway adding a prefix.

Example:

- Contract path: `/api/stock/{sku}`.
- Embedded provider context path: `/inventory`.
- Public gateway prefix: `/services`.

Direct provider tests may call `/inventory/api/stock/SKU-42`. Gateway tests may call `/services/inventory/api/stock/SKU-42`. Identify which boundary the contract represents.

If the contract describes the post-gateway-rewrite path, a direct provider verifier must configure the target accordingly or test through the gateway. Never alter contract paths just to match a misconfigured test target.

## 32. Configuring clients stably in Spring

A clean approach binds the base URL from a property and builds the client inside the application context:

```java
@Configuration
class InventoryClientConfiguration {

    @Bean
    RestClient inventoryRestClient(
        @Value("inventory.base-url") String baseUrl
    ) {
        return RestClient.builder()
            .baseUrl(baseUrl)
            .build();
    }
}
```

If the test context is created with a default base URL and Stub Runner assigns its port later, the constructed bean may retain the old URL. Supply the right property before client bean creation, use lifecycle-appropriate dynamic property sources/context customizers, or build the adapter/client in the test once the port is known.

Do not change a property after a singleton client is initialized and expect the bean to update. For multiple providers, each client needs its own property such as `inventory.base-url` and `pricing.base-url`.

## 33. Re-checking targets after context reuse

If a Spring context is cached, the server port can stay the same across multiple test classes. If the context is closed and recreated, the port can change.

A test should obtain the port from the current context via injection instead of storing it in:

- Static fields.
- Singletons outside the Spring context.
- Shared temporary files.
- Unreset system properties.
- Global variables in HTTP libraries.

If a client was built in static `@BeforeAll` and the context/port changes between classes, the client can hold an old target. Move client creation to a lifecycle matching the context or use a factory accepting the current port.

## 34. Containers and port mapping

In Docker/Testcontainers, the port inside the container is not necessarily the host port accessed by the test process.

For example, the container listens on port `8080`, mapped by the runtime to host port `49175`. Tests running outside the container must use the host and mapped port:

```java
String baseUrl = "http://"
    + container.getHost()
    + ":"
    + container.getMappedPort(8080);
```

Do not use `localhost:8080` from the host if the port is exposed only via dynamic mapping. Conversely, if consumer and stub share a Docker network, service hostname and container port may be the right address rather than the host-mapped port.

Identify where the test process runs: on the host runner, in a separate container, on the same network as provider/stub, or on a remote CI agent. The right address depends on the network namespace, not merely the port printed in container startup logs.

## 35. Dynamic port errors across multiple forks or Maven/Gradle modules

A multi-module build may run multiple test tasks concurrently. Each module launches its own provider/stub. Avoid:

- Sharing a port file across modules.
- Reading system properties written by another fork.
- Using one static port across multiple test JVMs.
- Sharing a WireMock server while resetting mappings from another module.
- Sharing a container yet stopping it early while another module still uses it.

Each test process should obtain the port from its own server instance and pass it via dependency injection/lifecycle. If a service must be shared across modules, define a test fixture lifecycle with clear ownership and ensure modules do not stop the service prematurely.

## 36. Example: fixing a Pact test using the wrong port

Broken code:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryProviderTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void configure(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", 8080));
    }
}
```

`port` is injected yet never used. The verifier still sends requests to `8080`.

Fix:

```java
@BeforeEach
void configure(PactVerificationContext context) {
    context.setTarget(new HttpTestTarget("localhost", port));
}
```

Then check the context path if applicable and verify the verifier targets the runtime port. Do not rely solely on Spring Boot starting cleanly; confirm Pact requests actually hit the runtime port.

## 37. Example: fixing a consumer test holding an old Stub Runner port

Lifecycle bug:

```java
static RestClient inventoryClient =
    RestClient.create("http://localhost:8080");
```

The test later starts Stub Runner on a dynamic port, yet the static client still calls `8080`.

Fix by building the client from the injected port:

```java
RestClient inventoryClient;

@BeforeEach
void configureClient() {
    inventoryClient = RestClient.builder()
        .baseUrl("http://127.0.0.1:" + inventoryStubPort)
        .build();
}
```

If the client uses an underlying connection pool that needs closing, manage it with the matching lifecycle. Never keep static clients across multiple test contexts if targets can change.

## 38. When to close or recreate an HTTP client?

You do not need to create a new client for every single request. Clients and pools are designed for reuse when routes/servers are stable.

| Scenario | Appropriate action |
|---|---|
| Multiple requests to the same server within one test context | Reuse client/pool |
| Stub/provider gets a new port after restart | Create new client or route config |
| Test context closes | Close resources owned by the context |
| Server stays the same, test only changes paths | Keep client |
| Connection pool goes stale after server restart | Evict/close pool and recreate if needed |
| Parallel tests targeting different servers | Separate client/spec per target |
| Unconsumed response stream | Close/consume response before returning connection |
| Container stopped/recreated | Update host/mapped port and client |

Managing connection pools is the client owner's responsibility. If using a Spring-managed connection factory/pool, let the bean lifecycle close it; if instantiating clients manually in tests, never let resources outlive invalid contexts.

## 39. Quick diagnostic checklist

When a test encounters port or connection errors, confirm step by step:

| Check | Question |
|---|---|
| Server identity | Which provider, consumer, or stub is the test intending to call? |
| Test mode | `MockMvc`, real HTTP, Pact target, or Stub Runner? |
| Server readiness | Has the server started and begun listening? |
| Runtime port | Was the port retrieved from the current instance? |
| Host binding | Do server and client use compatible addresses? |
| Base URL | Are scheme, host, and port right? |
| Context path | Is any prefix missing or duplicated? |
| Endpoint path | Is the contract path duplicated by `basePath`? |
| Port ownership | Does the port belong to the right service? |
| Client lifecycle | Was the client created after obtaining the current URL? |
| Connection pool | Is it holding old sockets after a restart? |
| Response body | Are streams consumed/closed? |
| Parallel tests | Is any global/static configuration racing? |
| Context cache | Is the context reused or recreated? |
| Container mapping | Using host/mapped port vs. container port in the right network? |
| Diagnostics | Do logs include normalized URLs and service identities? |

## 40. Key takeaways

Dynamic port, base URL, and reused HTTP connection errors usually stem from treating components with distinct lifecycles as one static configuration. Spring Boot can allocate fresh ports per application context; Stub Runner assigns ports per stub; Pact verifier must target the exact provider; HTTP clients can retain base URLs and connection pools from prior initializations.

A reliable approach is to:

- Read ports from the current server instance via `@LocalServerPort`, `@StubRunnerPort`, or equivalent APIs.
- Distinguish `MockMvc` from real HTTP; `MockMvc` requires no TCP port.
- Combine scheme, host, port, context path, and endpoint path exactly once.
- Avoid static/global Rest Assured configs in parallel tests unless isolated.
- Create HTTP clients after targets are ready; close pools at server/context teardown.
- Distinguish connect timeouts, read timeouts, 404 routing errors, and stale connections.
- Log normalized URLs/targets without logging credentials.
- Use readiness signals instead of fixed sleeps.

In Java/Spring contract testing, treat **the server instance, target URL, and HTTP client as three related yet distinct-lifecycle resources**. When every test uses the right port of the current server and clients never carry stale routes or sockets, intermittent CI and parallel-run failures become easy to reproduce and resolve.
