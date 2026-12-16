# Dynamic Port Discovery and Wiring Clients to the Right Stub

## 1. Purpose and context

In Java/Spring contract testing, consumers generally want to test their real HTTP clients without depending on a live provider, accurate staging data, or inter-service networking. Spring Cloud Contract Stub Runner starts HTTP stubs from provider-published artifacts. Each stub can listen on a **dynamically** allocated port. At test-writing time, you should never assume the port will always be 8080, 8090, or a number observed on a developer machine.

Example: `checkout-service` calls `inventory-service` to check stock. Stub Runner starts the `inventory-service` stub on port 12843 on the first run, and on 12917 on the next run. If `RestClient` still targets `http://localhost:8080`, tests might:

- Accidentally hit a live inventory application running locally;
- Hit a different WireMock instance from another test suite;
- Fail falsely with `Connection refused`;
- Pass by chance on a developer workstation yet fail in parallel CI.

**Core principle:** retrieve the stub address directly from Stub Runner after it starts, identify the stub by the provider's **groupId and artifactId**, and pass that address to the client under test. Never rely on static ports as implicit defaults; never guess ports.

This lesson belongs to the **Stub Runner** chapter of module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**. The module covers Java/Spring contract testing with Pact, Pact Broker, and Spring Cloud Contract, including consumer interactions, provider verification, stub generation, version management, data isolation, and CI/CD. This lesson focuses on dynamic port discovery, wiring HTTP clients, running multiple provider stubs, separating artifact identity from service URLs, and avoiding Spring `TestContext` lifecycle pitfalls.

After this lesson, you will be able to:

1. Explain why Stub Runner uses dynamic ports and how they benefit parallel runs.
2. Declare stub artifacts accurately by Maven coordinates and select the right stub lookup mode.
3. Retrieve URLs/ports using `StubFinder` or framework-supported injection mechanisms.
4. Configure `RestClient`, `WebClient`, `RestTemplate`, and application clients to call the right stub.
5. Distinguish runtime discovery from property resolution during Spring context initialization.
6. Verify requests genuinely reach the intended provider's stub.
7. Diagnose missing stubs, wrong ports, wrong versions, mismatched paths, and CI conflicts.

## 2. Where does Stub Runner sit in the contract testing lifecycle?

A typical Spring Cloud Contract workflow:

~~~text
Provider: inventory-service
  |
  | Author HTTP contracts (Groovy/YAML DSL)
  v
Generate provider-side tests + stub mappings
  |
  | Provider tests verify implementation
  v
Package / publish inventory-service-stubs artifact
  |
  | Maven/Gradle repository or classpath
  v
Consumer test: checkout-service
  |
  | Stub Runner loads/reads stub artifact
  | WireMock HTTP server starts on dynamic port
  v
StubFinder returns URL by provider artifact identity
  |
  v
Real HTTP client of checkout-service
  |
  v
Assert consumer behavior
~~~

In this chain, a **stub artifact** is not the same as a running stub server. The artifact is packaged contract/mapping data; Stub Runner turns that data into a live HTTP endpoint at runtime.

When the provider changes a contract, the consumer can switch to the new stub version to see whether its client code handles the new behavior. Even so, running consumers against stubs never replaces running generated tests against the real provider implementation.

## 3. What does "dynamic port" mean?

An HTTP port is part of the TCP address a client uses to send requests:

~~~text
http://127.0.0.1:12843/api/stocks/SKU-123
       |        |
       |        +--- Port allocated by Stub Runner for the HTTP stub
       +------------ Host running the stub
~~~

On another run, port 12843 may already be bound. Stub Runner finds another free port within its configured range. **Port numbers are runtime data**, not fixed properties of a Pact or contract file.

Advantages of dynamic ports:

- Reduce collisions when tests execute concurrently.
- Avoid forcing the entire team to keep a fixed port free.
- Allow multiple provider stubs to run inside the same suite.
- Simplify isolating runs across CI jobs and test suites.

Dynamic ports do not guarantee complete isolation on their own. Tests can still collide if they share mutable mock state, fixtures, output files, or unintentionally reuse the same stub server.

### Which address is the source of truth?

The source of truth is the actual URL exposed by Stub Runner **after the server starts**. Never infer the address solely from service names, array indices in `ids`, or the Spring Boot application's `server.port`.

## 4. Stub identity and artifact coordinates

In Spring Cloud Contract, a stub JAR is usually identified by Maven coordinates:

~~~text
groupId:artifactId:version:classifier
~~~

Examples:

~~~text
com.acme:inventory-service:1.4.2:stubs
com.acme:pricing-service:2.1.0:stubs
~~~

| Component | Meaning | Example value |
| --- | --- | --- |
| groupId | Maven/Gradle artifact namespace | com.acme |
| artifactId | Provider artifact name | inventory-service |
| version | Stub artifact version | 1.4.2 |
| classifier | Artifact variant holding stubs | stubs |

In practice, stub artifacts typically use classifier `stubs`; physical filenames look like `inventory-service-1.4.2-stubs.jar` in Maven repositories. Never confuse artifact identity with URLs:

~~~text
Artifact identity: com.acme:inventory-service:1.4.2:stubs
Runtime URL:      http://127.0.0.1:12843
~~~

Artifact identity tells Stub Runner **which stub** to start. The URL tells the HTTP client **where the stub is running**. Stub Runner service discovery connects the two—not port guessing.

## 5. Stub ID syntax and port selection

Stub Runner supports explicit ports in ID declarations depending on configuration syntax. Common forms:

~~~text
groupId:artifactId:version:classifier
groupId:artifactId:version:classifier:port
~~~

Example:

~~~text
com.acme:inventory-service:1.4.2:stubs
~~~

When omitting the port, the runner picks a port within its configured range. When fixing a port:

~~~text
com.acme:inventory-service:1.4.2:stubs:8091
~~~

tests must ensure that port is free. With parallel jobs, fixed ports are a frequent source of conflicts.

### When should you specify an exact version?

Learning examples sometimes show wildcard versions like:

~~~text
com.acme:inventory-service:+:stubs
~~~

Wildcards help during experimentation when you want whichever latest version repository resolution returns. **In reproducible CI**, pin versions via dependency management or explicit pipeline inputs. A test passing yesterday that silently pulls a new stub today is much harder to trace than one pinned to a fixed artifact version.

## 6. Choosing the right stub loading mode: CLASSPATH, LOCAL, REMOTE

Stub Runner provides multiple artifact lookup modes, typically called `StubsMode`:

| Mode | Stub source | When helpful | Pitfalls |
| --- | --- | --- | --- |
| CLASSPATH | Stub resources/JAR already on test classpath | Local tests or monorepos with stub dependencies | Missing dependency means mappings won't be found. |
| LOCAL | Local Maven repository | Provider installed prior to consumer tests | Clean CI runners lack the stub artifact. |
| REMOTE | Remote Maven-compatible artifact repository | Multi-repo CI, separate provider/consumer repos | Wrong URL, credentials, connectivity, or version. |

LOCAL example:

~~~java
@AutoConfigureStubRunner(
    ids = {"com.acme:inventory-service:1.4.2:stubs"},
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
~~~

LOCAL **does not mean** Stub Runner starts the real `inventory-service` implementation; it loads the stub artifact from the local repository and spins up a mock server. REMOTE does not mean the client calls a remote provider: remote refers solely to where the artifact is downloaded; the stub HTTP server still normally runs locally beside the tests.

With classpath mode, ensure mappings/resources reside on the test runtime classpath in the layout expected by your SCC version. Do not drop in an arbitrary artifact assuming the runner will auto-detect it.

## 7. Complete example: JUnit 5, Spring Boot, and `StubFinder`

Suppose consumer `checkout-service` uses Spring Boot and needs to test `GET` inventory.

~~~java
package com.acme.checkout.contract;

import java.net.URL;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.cloud.contract.stubrunner.StubFinder;
import org.springframework.cloud.contract.stubrunner.spring.AutoConfigureStubRunner;
import org.springframework.cloud.contract.stubrunner.spring.StubRunnerProperties;
import org.springframework.web.client.RestClient;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.NONE)
@AutoConfigureStubRunner(
    ids = {"com.acme:inventory-service:1.4.2:stubs"},
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
class InventoryClientContractTest {

    @Autowired
    StubFinder stubFinder;

    record StockResponse(String sku, int available) {}

    @Test
    void readsStockFromInventoryStub() {
        URL stubUrl =
            stubFinder.findStubUrl("com.acme", "inventory-service");
        assertNotNull(stubUrl, "Inventory stub must be running");

        RestClient restClient =
            RestClient.create(stubUrl.toExternalForm());

        StockResponse result = restClient.get()
            .uri("/api/stocks/{sku}", "SKU-123")
            .retrieve()
            .body(StockResponse.class);

        assertNotNull(result);
        assertEquals("SKU-123", result.sku());
        assertEquals(7, result.available());
    }
}
~~~

This example assumes the `inventory-service` stub mapping handles `GET /api/stocks/SKU-123` returning HTTP 200 with JSON fields `sku` and `available`. Artifact version `1.4.2` must be available in LOCAL mode before execution.

Key points:

1. **Never hardcode the port** into `RestClient`.
2. `StubFinder` is injected from the Spring test context configured by Stub Runner.
3. `findStubUrl` specifies the provider's exact **groupId + artifactId**.
4. The base URL is retrieved after the runner is ready in the test lifecycle.
5. `RestClient` executes real HTTP calls against the stub and deserializes real JSON.

Imports, APIs, and classifier conventions must match your project's Spring Cloud Contract and Spring Boot versions. `RestClient` arrived in Spring Framework 6.1+ and cannot be used verbatim on older Spring versions.

## 8. What does `findStubUrl` return, and why use the full URL?

`StubFinder` provides lookup by artifact identity. Example:

~~~java
URL inventoryUrl =
    stubFinder.findStubUrl("com.acme", "inventory-service");

String baseUrl = inventoryUrl.toExternalForm();
int port = inventoryUrl.getPort();
String host = inventoryUrl.getHost();
~~~

Typical values:

~~~text
baseUrl = http://127.0.0.1:12843
host    = 127.0.0.1
port    = 12843
~~~

**Prefer passing the entire URL whenever the client accepts a base URL.** Manually concatenating `"http://localhost:" + port` assumes HTTP protocol and localhost hostname. While true for many local Stub Runner runs, passing the full URL makes code less brittle to configuration changes.

If a client library requires separate host and port, extract them from the URL:

~~~java
URI uri = inventoryUrl.toURI();
String hostName = uri.getHost();
int stubPort = uri.getPort();
~~~

Verify the port is a valid positive integer before passing it to the client. If lookup returns `null` or finds no stub, **fail fast**; never fall back to production URLs or `localhost:8080`.

## 9. Retrieving ports via `@StubRunnerPort`

In Spring Cloud Contract versions supporting annotation injection, you can inject the port by stub identity:

~~~java
@StubRunnerPort("com.acme:inventory-service")
int inventoryPort;
~~~

Use the import matching your project's SCC version, usually under `stubrunner.spring`. This annotation helps when code only needs the integer port; however, it does not automatically wire a properly configured client.

### When to prefer `StubFinder`?

- Tests start multiple provider stubs and must look up specific URLs.
- Clients accept a base URL.
- You want to avoid concatenating scheme/host/port manually.
- You want to log non-sensitive URLs during debugging.

### When to use port injection?

- An integration helper needs a raw port to configure a mock endpoint.
- You are calling an API taking only a port number.
- The annotation contract and identity lookup rules have been verified on your framework version.

Never confuse the injected port with `server.port` of `checkout-service` or the real provider. It is the WireMock stub port managed by Stub Runner.

## 10. Place client code behind a configurable abstraction

Production code must call the live `inventory-service`, whereas consumer contract tests must call the stub. A clean design centralizes the base URL as configuration:

~~~java
public final class InventoryHttpClient {
    private final RestClient restClient;

    public InventoryHttpClient(String baseUrl) {
        this.restClient = RestClient.builder()
            .baseUrl(baseUrl)
            .build();
    }

    public StockResponse getStock(String sku) {
        return restClient.get()
            .uri("/api/stocks/{sku}", sku)
            .retrieve()
            .body(StockResponse.class);
    }
}
~~~

In production, inject the URL from service discovery or configuration. In contract tests, pass the URL returned by `StubFinder`:

~~~java
URL url = stubFinder.findStubUrl("com.acme", "inventory-service");
assertNotNull(url);
InventoryHttpClient client =
    new InventoryHttpClient(url.toExternalForm());

StockResponse stock = client.getStock("SKU-123");
assertEquals(7, stock.available());
~~~

Real HTTP client code is reused rather than building a dummy client returning hardcoded DTOs. A test constructing `new StockResponse("SKU-123", 7)` directly fails to test JSON mapping, HTTP paths, headers, URI encoding, and status handling.

At the application level, `InventoryHttpClient` can be registered as a Spring bean via configuration properties; however, watch context initialization timing when injecting dynamic stub URLs, as analyzed below.

## 11. Connecting `WebClient` to a dynamic URL

`WebClient` is Spring WebFlux's reactive client. It also accepts a base URL:

~~~java
URL url = stubFinder.findStubUrl("com.acme", "inventory-service");
assertNotNull(url);

WebClient webClient = WebClient.builder()
    .baseUrl(url.toExternalForm())
    .build();

Mono<StockResponse> stockMono = webClient.get()
    .uri("/api/stocks/{sku}", "SKU-123")
    .retrieve()
    .bodyToMono(StockResponse.class);
~~~

In reactive tests, use `StepVerifier` if `reactor-test` is available:

~~~java
StepVerifier.create(stockMono)
    .assertNext(stock -> {
        assertEquals("SKU-123", stock.sku());
        assertEquals(7, stock.available());
    })
    .verifyComplete();
~~~

Avoid calling `block()` inside reactive application paths merely to simplify tests. When using `block()` at a non-reactive test boundary, understand its timeout and lifecycle implications; for reactive code, `StepVerifier` expresses behavior more cleanly.

For Spring-managed `WebClient` instances, avoid building a brand-new test client whose filters, codecs, or auth differ so much from production that important bugs slip past. Reuse production builder/config while swapping only the base URL.

## 12. Wiring `RestTemplate` and `RestClient` consistently

Legacy `RestTemplate` can still call stubs:

~~~java
URL stubUrl = stubFinder.findStubUrl("com.acme", "inventory-service");
assertNotNull(stubUrl);

RestTemplate template = new RestTemplate();
String endpoint = stubUrl.toExternalForm() +
    "/api/stocks/SKU-123";

StockResponse stock =
    template.getForObject(endpoint, StockResponse.class);

assertNotNull(stock);
~~~

If the application's `RestTemplate` uses interceptors, error handlers, custom serializers, or timeouts, tests should retain those configurations. Change only the target address; never swap all HTTP client behavior for a non-equivalent instance.

With `RestClient`, you can start from the Spring Boot-configured `RestClient.Builder` bean and call `baseUrl(dynamicUrl)` for the test client. Note that `RestClient.Builder` is mutable; when sharing across clients, prefer cloning or creating dedicated builders so one provider's base URL never leaks into another.

## 13. Using OpenFeign: URLs must be ready at bean creation time

A Feign client is typically declared as:

~~~java
@FeignClient(
    name = "inventory-service",
    url = "${inventory.base-url}"
)
public interface InventoryFeignClient {
    @GetMapping("/api/stocks/{sku}")
    StockResponse getStock(@PathVariable("sku") String sku);
}
~~~

Here the placeholder resolves Spring property `inventory.base-url`. Notably, Feign beans are normally created when the `ApplicationContext` starts. If the property resolves to `http://localhost:8080` at startup while Stub Runner starts and publishes its dynamic port afterward, setting the property late inside `@BeforeEach` **does not guarantee the Feign bean updates its endpoint**.

Three approaches work:

1. Use Stub Runner/Spring property injection mechanisms supported in your exact framework version so the URL/port exists before bean creation.
2. Build the Feign client programmatically via builder in the test after fetching the URL from `StubFinder`, keeping production encoders, decoders, and error decoders.
3. Design the application behind a test-configurable abstraction taking runtime stub URLs without mutating global system properties.

Never assume every property key shaped like `stubrunner.runningstubs.*` exists across every version and startup mode. If relying on Stub Runner-exported properties, verify exact key names, precedence, and lifecycle timing against your project's version docs.

## 14. The `@DynamicPropertySource` lifecycle trap

Spring TestContext allows:

~~~java
@DynamicPropertySource
static void registerProperties(DynamicPropertyRegistry registry) {
    registry.add("inventory.base-url", () -> "...runtime URL...");
}
~~~

This works cleanly when a runtime URL is already known **before the Spring context needs the property**, such as a Testcontainers server started in a static field on the test class. However, when Stub Runner runs **inside the Spring ApplicationContext itself**, `StubFinder` is a bean inside that very context.

A static `@DynamicPropertySource` method cannot:

- `@Autowired` `StubFinder` into a test instance that does not exist yet;
- Query a bean from a context currently being built to supply a property required before building that context;
- Call `System.setProperty` after a Feign bean initialized and expect the bean to reconfigure itself.

### Typical mistake

~~~text
Context needs inventory.base-url
      |
      v
DynamicPropertySource tries to call StubFinder bean
      |
      v
StubFinder only exists after context finishes starting
      |
      v
Initialization timing dependency cycle
~~~

**Safe solution for exercises:** fetch the URL inside the test method or a lifecycle phase guaranteed to run after the runner is ready, then pass it to the HTTP client/adapter under test. For deeper application integration, use the property-export/lifecycle integration supported by your SCC version or start Stub Runner outside the context before booting the app.

Do not pick `@DynamicPropertySource` simply because it works well with Testcontainers; startup lifecycles of Stub Runner and static containers are fundamentally different.

## 15. Starting multiple provider stubs concurrently

`checkout-service` may call both `inventory-service` and `pricing-service`:

~~~java
@AutoConfigureStubRunner(
    ids = {
        "com.acme:inventory-service:1.4.2:stubs",
        "com.acme:pricing-service:2.1.0:stubs"
    },
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
~~~

Retrieve each URL by identity:

~~~java
URL inventoryUrl =
    stubFinder.findStubUrl("com.acme", "inventory-service");
URL pricingUrl =
    stubFinder.findStubUrl("com.acme", "pricing-service");

assertNotNull(inventoryUrl);
assertNotNull(pricingUrl);

InventoryHttpClient inventory =
    new InventoryHttpClient(inventoryUrl.toExternalForm());
PricingHttpClient pricing =
    new PricingHttpClient(pricingUrl.toExternalForm());
~~~

The two URLs can use distinct ports that vary across runs:

~~~text
inventory-service -> http://127.0.0.1:12716
pricing-service   -> http://127.0.0.1:12783
~~~

Do not rely on element position in `ids` to infer ports. Never reuse a shared `STUB_PORT` variable across providers. If two artifacts share the same `artifactId` under different `groupId`s, always look up by full `groupId + artifactId` to eliminate ambiguity.

## 16. What is the "right stub" when service names and artifacts differ?

An organization may have:

~~~text
Spring service name: inventory-api
Maven coordinates:   com.acme.platform:inventory-provider:1.4.2:stubs
Feign client name:   inventory-gateway
Docker service:      inventory
~~~

This is not necessarily an error. However, `StubFinder` lookups use the artifact identity managed by the runner; you cannot pass a Feign name, Docker hostname, or Kubernetes service name and expect it to automatically map to the stub.

Example:

~~~java
URL url = stubFinder.findStubUrl(
    "com.acme.platform", "inventory-provider"
);
~~~

Looking up `inventory-api` when `artifactId` is `inventory-provider` may return nothing.

### Helpful convention

Document the mapping explicitly in docs/test configuration:

| Role | Example |
| --- | --- |
| Logical downstream | Inventory |
| Stub groupId | com.acme.platform |
| Stub artifactId | inventory-provider |
| Stub version | 1.4.2 |
| Production service discovery | inventory-api |
| Client property | inventory.base-url |

These values can live centrally in test configuration without altering the provider's artifact identity during lookups.

## 17. Port discovery and version resolution are two separate steps

A subtle bug occurs when tests discover the right host/port for the inventory stub while running **the wrong contract version**. Example:

~~~text
Requested artifact: com.acme:inventory-service:1.4.2:stubs
Resolved artifact:  com.acme:inventory-service:1.4.2:stubs
Runtime server:     http://127.0.0.1:12716
~~~

Port discovery answers which running server to hit. Artifact resolution answers which version of stub contents are loaded. You must control **both**, not just one.

| Check | Goal |
| --- | --- |
| groupId + artifactId | Right provider owning the API |
| version + classifier | Right contract/stub bundle |
| Stub Runner startup | Server started cleanly |
| StubFinder lookup | Runtime URL matches artifact identity |
| HTTP request/response | Mapping actually supports the interaction |
| Consumer behavior assertion | Consumer code reads and handles results properly |

Never treat a listening port as proof that the right stub version loaded. Two versions can return identical responses for one endpoint while hiding stale contracts elsewhere.

## 18. Checking the URL does not guarantee the mapping matches

A server may listen on a dynamic port yet lack a mapping matching the client's request. Example:

~~~text
Stub URL: http://127.0.0.1:12716
Mapping:  GET /api/stocks/SKU-123
Client:   GET /api/stock/SKU-123
~~~

Port discovery succeeded, yet the client gets HTTP 404 because the path differs. The root cause is a **request mismatch against the contract**, not a wrong port.

Similarly, mismatches can stem from:

- HTTP method GET instead of POST;
- URI path with or without `/api` prefix;
- Missing or differently named query parameters;
- `Accept`, `Content-Type`, or `Authorization` headers violating rules;
- JSON body lacking expected fields/matchers;
- Inconsistent trailing slashes, URL encoding, or casing;
- Stub artifact carrying contracts from another version.

### Diagnostic hierarchy

~~~text
Did StubFinder find a URL?
  |
  +-- No --> Check artifact coordinates, mode, version, repository.
  |
  +-- Yes --> Did HTTP client connect over TCP to that URL?
                 |
                 +-- No --> Check host, port, lifecycle, client config.
                 |
                 +-- Yes --> Did request match a WireMock mapping?
                                |
                                +-- No --> Check method/path/header/body.
                                |
                                +-- Yes --> Are consumer assertions semantically right?
                                               |
                                               +-- No --> Fix client/parser/logic.
                                               +-- Yes --> Test passes.
~~~

This ordering prevents wasting time changing ports when requests fail due to path or JSON matcher errors.

## 19. Do not concatenate base URLs carelessly

Suppose `StubFinder` returns:

~~~text
http://127.0.0.1:12716
~~~

And the service endpoint is:

~~~text
/api/stocks/SKU-123
~~~

If code concatenates strings carelessly:

~~~java
String endpoint =
    stubUrl.toExternalForm() + "api/stocks/SKU-123";
~~~

the result becomes an invalid address missing a slash:

~~~text
http://127.0.0.1:12716api/stocks/SKU-123
~~~

Let the client resolve paths cleanly:

~~~java
RestClient client = RestClient.create(
    stubUrl.toExternalForm()
);

StockResponse body = client.get()
    .uri("/api/stocks/{sku}", "SKU-123")
    .retrieve()
    .body(StockResponse.class);
~~~

If the real provider uses a context path, model base URL and resource paths accurately. For example, if Stub Runner returns host/port while production sets base path `/inventory`, losing that prefix makes tests diverge from production. Define clearly what belongs in the base URL vs. the endpoint path, avoiding duplicated `/api` or `/inventory` segments.

### URI templates instead of raw string interpolation

For SKUs containing spaces or special characters, use URI templates so the client handles encoding properly. Never concatenate raw values into paths assuming stub mappings will match cleanly.

## 20. Make tests fail clearly if a stub is missing

An anti-pattern:

~~~java
URL stubUrl = stubFinder.findStubUrl("com.acme", "inventory-service");
String url = stubUrl == null
    ? "http://localhost:8080"
    : stubUrl.toExternalForm();
~~~

This is dangerous. If the runner cannot find the stub, the test may call a real service or an unrelated process bound to port 8080. In CI, it produces flaky results and masks dependency failures.

Fail fast instead:

~~~java
private static URL requireStubUrl(
        StubFinder finder,
        String groupId,
        String artifactId) {

    URL url = finder.findStubUrl(groupId, artifactId);
    if (url == null) {
        throw new IllegalStateException(
            "Stub not running: " + groupId + ":" + artifactId
        );
    }
    return url;
}
~~~

Then:

~~~java
URL inventoryUrl = requireStubUrl(
    stubFinder,
    "com.acme",
    "inventory-service"
);
~~~

If your `StubFinder` implementation/version throws an exception instead of returning `null`, letting that exception surface with identity context is also fail-fast. Never catch all exceptions and fall back to a default URL.

## 21. Distinguishing consumer app, provider, and stub server

In the checkout test:

~~~text
Consumer under test: checkout-service
Real provider:       inventory-service
Provider stub:       inventory-service mappings running on WireMock
Runner:              Stub Runner starts and discovers the server
~~~

The consumer service may run Spring Boot on a test port or skip starting an HTTP server when testing only client beans. The real provider does not need to run.

### The `server.port` mistake

With `@SpringBootTest(webEnvironment = RANDOM_PORT)`, Spring Boot starts the **consumer application** on a random port. You can inject that port with `@LocalServerPort`, but it is **not the provider stub port**.

~~~text
checkout-service test app port:  49652
inventory-service stub port:    12716
~~~

Reading `@LocalServerPort` and pointing the outbound inventory client to it makes the consumer send requests to itself instead of the stub.

### Rule

| Value | Assigned by | Used for |
| --- | --- | --- |
| `@LocalServerPort` | Test app's embedded Spring Boot server | Sending requests into the app under test |
| `StubFinder` URL | Spring Cloud Contract Stub Runner | Sending requests to the provider stub |
| Production `inventory.base-url` | Real environment configuration/service discovery | Calling the live provider |

These addresses are never interchangeable.

## 22. When to read stub ports in the test lifecycle

Simplified Spring Boot test lifecycle:

~~~text
Load test metadata
     |
     v
Build Spring TestContext
     |
     v
Start/configure Stub Runner and its managed stubs
     |
     v
Inject StubFinder/port into test instance
     |
     v
Run @BeforeEach / @Test
     |
     v
Dispose/reuse context per test framework
~~~

This timeline shows **the ordering tests should rely on**, not an exact callback trace across every Stub Runner version. Exact URL availability timing depends on the integration mode.

With `@AutoConfigureStubRunner`, retrieving URLs in `@Test` or `@BeforeEach` after test instance injection is straightforward and clear. Avoid:

~~~java
static final int INVENTORY_STUB_PORT = 8090;
~~~

and avoid:

~~~java
static final String INVENTORY_BASE_URL =
    System.getenv("INVENTORY_BASE_URL");
~~~

when the goal is to test against a Stub Runner-managed server. Environment variables can select **artifact sources**, but dynamic stub endpoints must come from the runner at runtime.

### Separating discovery from test clients

For reuse:

~~~java
@BeforeEach
void setUp() {
    URL stubUrl = requireStubUrl(
        stubFinder, "com.acme", "inventory-service"
    );
    inventoryClient = new InventoryHttpClient(
        stubUrl.toExternalForm()
    );
}
~~~

When tests inside the same class run in parallel, never mutate a shared `inventoryClient` field if the JUnit lifecycle is `PER_CLASS` or code holds non-thread-safe state. Create clients locally per test or use immutable beans/factories.

## 23. Organizing tests when an application uses multiple downstream clients

Suppose checkout executes:

~~~text
CheckoutService.placeOrder()
    |
    +--> InventoryClient.reserve()
    |
    +--> PricingClient.calculate()
    |
    +--> PaymentClient.authorize()
~~~

When testing only the inventory boundary, test `InventoryClient` directly against the inventory stub. When testing checkout orchestration, decide how other downstreams are handled:

- Run multiple independent stubs via Stub Runner;
- Fake/mock unrelated dependencies in unit tests;
- Use an integration environment for real cross-service flows.

Never point all clients at a single stub URL just to save configuration. One server could happen to load mappings for multiple services in a test, but doing so blurs ownership and hides routing bugs.

### Illustrative configuration

~~~text
inventory.base-url = <URL from inventory StubFinder>
pricing.base-url   = <URL from pricing StubFinder>
payment.base-url   = <URL from payment StubFinder>
~~~

Each client needs an isolated base URL; if the application shares a `RestClient.Builder`, create separate client instances with their own `baseUrl` without mutating a shared builder uncontrollably.

## 24. Stub interactions and stateful data

Stub Runner typically serves WireMock mappings packaged from Spring Cloud Contract. Example mapping:

~~~text
GET /api/stocks/SKU-123
    -> 200 {"sku":"SKU-123","available":7}
~~~

It **does not automatically run real business logic**, query provider databases, or track inventory across requests. Consequently, calling `POST reserve` will not automatically decrement `GET stock` from 7 to 5 unless mappings/stateful behavior are built deliberately.

If you need to test data/transaction consistency across multiple calls, integration tests against the real implementation or a stub with an explicit state machine are more appropriate. Contract stubs primarily protect interaction shapes, statuses, headers, and bodies required by consumers.

### Example of wrong expectations

~~~text
1. GET stock -> available 7
2. POST reserve quantity 2 -> 201
3. GET stock -> expects available 5
~~~

When the stub artifact holds only static mappings, step 3 still returns 7. That is not a port discovery bug; it is a boundary limit of static stubs. Do not edit client URLs trying to force the test to pass. Distinguish HTTP contract verification from stateful business flows.

## 25. Stability under parallel execution and context caching

Stub Runner reduces port collisions, yet multiple tests may still share a Spring `TestContext` or WireMock server when the framework reuses contexts. Distinguish:

- **Port allocation:** each server binds a listening port.
- **Stub mapping isolation:** whether mappings are reset/overwritten across tests.
- **Scenario state:** whether WireMock stateful scenarios leak across tests.
- **Application bean state:** whether mutable client config changes between tests.
- **Artifact cache:** whether tests load the intended stub version.

If tests add runtime mappings, reset properly afterward or isolate test contexts. Never treat dynamic ports as an excuse to ignore shared state.

### Do not call `System.setProperty` between tests

~~~java
System.setProperty(
    "inventory.base-url",
    inventoryUrl.toExternalForm()
);
~~~

Mutating global system properties inside a test causes race conditions with other tests in the same JVM and often runs too late for already-initialized beans. Prefer passing URLs via test-scoped constructors/configs or appropriate Spring `TestContext` mechanisms.

## 26. Multi-job CI: keeping versions and endpoints separate

In CI:

~~~text
Job A:
  checkout consumer version: build-A
  inventory stub artifact:  1.4.2
  runner port:              12716

Job B:
  checkout consumer version: build-B
  inventory stub artifact:  1.4.2
  runner port:              12804
~~~

This state is completely valid. Two jobs can validate the same contract artifact while each runs on its own port. Never publish runtime ports into long-lived contract metadata, treat ports as versions, or hardcode them in source control.

### Example consumer CI flow

1. Select compatible JDK, Maven/Gradle, and Spring Cloud Contract versions.
2. Resolve the provider stub artifact at the chosen version.
3. Boot the consumer test suite with `@AutoConfigureStubRunner`.
4. Fetch runtime URLs per provider stub using `StubFinder`.
5. Pass URLs to real HTTP clients and execute assertions.
6. Collect test reports; let the test framework lifecycle tear down the runner.
7. Ensure the build fails on missing artifacts or request mismatches.

### Do not confuse version pinning with dynamic ports

**Stub versions should be explicit and traceable; stub ports should be discovered dynamically.** Pinning a version does not require pinning a port. Conversely, setting port 8090 does not force dependency resolution to pick the right version.

## 27. Running provider stubs from a REMOTE repository

When provider and consumer live in separate repositories, CI can use REMOTE mode to download published stub artifacts:

~~~java
@AutoConfigureStubRunner(
    ids = {"com.acme:inventory-service:1.4.2:stubs"},
    stubsMode = StubRunnerProperties.StubsMode.REMOTE
)
~~~

Alongside `ids` and `mode`, configure repository root, authentication, and resolvers fitting your environment and plugin version. **Never put tokens/passwords into test source code or logs.**

Distinguish:

~~~text
Remote repository:
  https://artifacts.example.test/repository/contracts
  (used to download the stub JAR)

Runtime Stub Runner server:
  http://127.0.0.1:12716
  (HTTP endpoint called by test clients)
~~~

The consumer client never calls the remote Maven repository as if it were the provider API. The repository URL fetches artifacts; the runtime URL mocks the HTTP provider.

If CI cannot download the stub artifact, the error happens during resolution/startup before any HTTP requests run. Do not try fixing endpoint paths when the root cause is bad credentials or a nonexistent version.

## 28. Are Stub Runner and Pact mock server the same?

Both Spring Cloud Contract Stub Runner and Pact consumer mock servers let consumers test against simulated HTTP endpoints, yet they construct and verify contracts differently:

| Feature | Spring Cloud Contract Stub Runner | Pact consumer mock server |
| --- | --- | --- |
| Interaction source | Stub mappings generated from SCC contracts | Pact interactions defined in consumer tests |
| Execution model | Runner launches provider's stub artifact | Pact framework launches mock server for interaction tests |
| Runtime endpoint | Retrieved via `StubFinder`/runner API | Retrieved via Pact mock server API/extension |
| Artifact version | Provider stub artifact version | Consumer version when publishing Pact |
| Real provider evidence | SCC-generated provider tests | Pact provider verification |
| Broker/deployment gate | Not Pact Broker by default | Can use Pact Broker + `can-i-deploy` |

Never use `@StubRunnerPort` to find a Pact mock server's port. Never use Pact `MockServer` APIs to look up a stub artifact launched by Stub Runner. Both share the dynamic-port concept, yet their lifecycles and discovery APIs differ.

In both cases, **clients must use the endpoint provided by the framework**, never a hardcoded `localhost:8080`.

## 29. Stub addresses across Docker and CI containers

When JVM tests run directly on a CI runner, the stub server usually shares the test environment and `StubFinder` URLs connect immediately. However, when test code runs inside one container while Stub Runner runs in another container or host, `localhost` means something different:

~~~text
Container A: checkout integration test
   localhost -> container A

Container B: Stub Runner / WireMock
   localhost -> container B
~~~

Taking `http://127.0.0.1:12716` from container B and passing it unchanged to a client in container A causes the client to call container A itself.

Solutions:

1. Run test JVM and Stub Runner inside the **same container/network namespace** so loopback URLs align.
2. Run the stub as a named service/container on a shared Docker network and give the client a reachable address.
3. Use port publishing/forwarding when Stub Runner and consumer tests sit in separate environments, passing the reachable runtime URL to the client.

**A dynamic port inside a container does not imply that port is published on the host.** When tests run outside the container, use valid host and published ports rather than container-internal ports alone.

This rarely arises when `@AutoConfigureStubRunner` launches stubs in the same test JVM, yet matters critically when CI separates runner and tests into different containers.

## 30. Verifying the client actually calls the stub rather than the real provider

A test using the right URL should provide multi-layered assurance:

- `StubFinder` lookup returns the intended provider artifact identity.
- HTTP requests traverse the production client/adapter.
- Responses match an interaction published in the stub artifact.
- No silent fallback to production hosts exists.

~~~java
@Test
void checkoutReadsInventoryStub() {
    URL url = stubFinder.findStubUrl(
        "com.acme", "inventory-service"
    );
    assertNotNull(url, "Missing inventory stub URL");

    InventoryHttpClient client =
        new InventoryHttpClient(url.toExternalForm());

    StockResponse result = client.getStock("SKU-123");

    assertNotNull(result);
    assertEquals("SKU-123", result.sku());
    assertEquals(7, result.available());
}
~~~

A fixture `SKU-123`/`available=7` alone is not absolute proof no other server returned that payload. Stronger evidence comes from wiring the client directly to `StubFinder`'s URL inside a network-isolated test environment.

If the artifact is missing, tests must fail at resolution/discovery rather than hunting for another endpoint. If requests mismatch, tests must show HTTP failures rather than fabricating DTOs. Tests merely instantiating `new StockResponse(...)` fail to protect HTTP clients, JSON decoders, or URL wiring.

## 31. Multiple interactions on a single runtime URL

One provider stub artifact can hold multiple HTTP mappings:

~~~text
GET /api/stocks/SKU-123      -> 200 {"sku":"SKU-123","available":7}
GET /api/stocks/SKU-MISSING  -> 404 {"code":"STOCK_NOT_FOUND"}
POST /api/reservations       -> 201 or 409 depending on request
~~~

**You do not need a separate port per interaction** for the same provider. Requests are distinguished by method, path, headers, and body. Example:

~~~java
URL url = stubFinder.findStubUrl("com.acme", "inventory-service");
assertNotNull(url);

InventoryHttpClient client =
    new InventoryHttpClient(url.toExternalForm());

StockResponse existing = client.getStock("SKU-123");
assertEquals(7, existing.available());

assertThrows(
    HttpClientErrorException.NotFound.class,
    () -> client.getStock("SKU-MISSING")
);
~~~

Exact exception types depend on `InventoryHttpClient`: if the application converts HTTP 404 into a domain exception, assert that domain exception instead. Do not alter production error handling to match test examples.

With static stub mappings, calling `POST reserve` will not automatically alter subsequent `GET stock` results. Stateful business workflows must be tested at appropriate layers rather than expecting Stub Runner to mimic every provider state transition.

## 32. Symptom-based troubleshooting

| Symptom | Likely cause | What to inspect |
| --- | --- | --- |
| Artifact not found | Wrong groupId/artifactId/version/classifier | Verify artifact coordinates and publish location. |
| LOCAL mode reports missing stub | Local Maven repository lacks stub JAR | Install/publish from provider or switch to REMOTE properly. |
| REMOTE mode download fails | Wrong repository root, token, or connectivity | Check resolution config and secret environment. |
| `StubFinder` returns null/fails lookup | Looked up artifactId mismatches runner `ids` | Compare `groupId + artifactId`. |
| Connection refused | Client uses hardcoded port or server not ready | Retrieve URL safely from `StubFinder` and check lifecycle. |
| Calls checkout app instead of inventory stub | Confused `@LocalServerPort` with stub port | Use `StubFinder`/`@StubRunnerPort`. |
| HTTP 404 despite server running | Request misses mapping, or wrong stub version | Check method, path, query, headers, body. |
| Hits wrong service | Shared base URL across inventory/pricing | Separate clients/configs per provider identity. |
| Feign calls stale port | Property set after bean initialization | Configure before context or build client after discovery. |
| `WebClient` requests go to wrong host | Shared builder mutated | Create separate builders/clients per downstream. |
| Flaky CI | Fixed port collisions or shared state | Use dynamic ports, isolate state, pin versions. |
| Docker container cannot reach localhost | Stub runs in another namespace | Use client-reachable hostname and published port. |
| Test passes when artifact is missing | Fallback to localhost or live provider | Remove fallbacks; fail fast. |
| Test green yet production deployment breaks | Stale stub or provider never verified contract | Inspect provider tests and artifact versions. |

### Minimal debugging workflow

1. Log exact artifact coordinates requested by the test.
2. Identify `StubsMode` and artifact source.
3. Verify Stub Runner started a server for that identity.
4. Read the exact URL via `StubFinder`.
5. Confirm the client uses that exact URL rather than another property.
6. Inspect request path, method, headers, and body.
7. Compare stub mappings/responses against the provider contract.
8. Inspect consumer assertions and error handling.
9. In CI/containers, check network namespaces and port mappings.
10. Pin artifact versions and retry in a clean environment when needed.

Never dump entire environment blocks or system properties. Print only `groupId/artifactId`, version, mode, and credential-free URLs.

## 33. Why not pick a random port manually in tests?

These are two distinct problems:

- **Port allocation**: picking an unused port for the server.
- **Port discovery**: letting the client locate that exact server.

If tests call `Random().nextInt(...)` and treat the number as the port, a race condition exists: the port may be free when checked yet claimed by another process before the server binds. Passing `port=0` lets the OS assign a free port, yet the client still must retrieve **the actual bound port afterward**.

Stub Runner manages lifecycle and provides discovery APIs. Rather than picking random numbers, read the URL of the started server. Never read `server.port` from checkout's `application.properties` assuming it is Stub Runner's port.

## 34. Exercise: two providers with two dynamic ports

`checkout-service` requires:

~~~text
inventory-service: GET /api/stocks/SKU-123 -> available=7
pricing-service:   GET /api/prices/SKU-123 -> amount=125000
~~~

Stub artifacts exist in the local Maven repository:

~~~text
com.acme:inventory-service:1.4.2:stubs
com.acme:pricing-service:2.1.0:stubs
~~~

### Task A — Start both stubs

~~~java
@AutoConfigureStubRunner(
    ids = {
        "com.acme:inventory-service:1.4.2:stubs",
        "com.acme:pricing-service:2.1.0:stubs"
    },
    stubsMode = StubRunnerProperties.StubsMode.LOCAL
)
~~~

Suppose runtime assigns two URLs:

~~~text
inventory -> http://127.0.0.1:13027
pricing   -> http://127.0.0.1:13091
~~~

### Task B — Retrieve exact URLs

~~~java
URL inventoryUrl =
    stubFinder.findStubUrl("com.acme", "inventory-service");
URL pricingUrl =
    stubFinder.findStubUrl("com.acme", "pricing-service");

assertNotNull(inventoryUrl);
assertNotNull(pricingUrl);
~~~

### Task C — Find the bug in the code

~~~java
InventoryHttpClient inventory =
    new InventoryHttpClient(pricingUrl.toExternalForm());

PricingHttpClient pricing =
    new PricingHttpClient(inventoryUrl.toExternalForm());
~~~

**Bug:** the URLs are swapped; both ports may be listening, yet requests go to the wrong provider stub. Often this returns 404 due to missing mappings, though never rely on status codes alone to catch swapped identities.

### Task D — Fix

~~~java
InventoryHttpClient inventory =
    new InventoryHttpClient(inventoryUrl.toExternalForm());

PricingHttpClient pricing =
    new PricingHttpClient(pricingUrl.toExternalForm());
~~~

### Task E — Handle versions

Next day, the local Maven repository receives inventory stub `1.5.0`, yet the pipeline must test `1.4.2`. Why does specifying an exact version still select `1.4.2` even when runtime ports vary? Had wildcard `+` been used, dependency resolution might pull a different build, breaking repeatability against yesterday's artifact input.

### Task F — Handle Docker

JUnit runs inside container `checkout-test` while Stub Runner runs inside container `runner`. Why can `checkout-test` not use `127.0.0.1:13027` directly from `runner`? Propose using a shared network hostname, published port, or colocating tests with the runner.

### Self-check questions

1. Do `artifactId` and runtime port play the same role?
2. Does `StubFinder` locate the real provider or the provider stub?
3. Is checkout's `@LocalServerPort` the same as inventory's `@StubRunnerPort`?
4. Why should you not fall back to `localhost:8080` when lookup fails?
5. Does switching Stub Runner from LOCAL to REMOTE change the client URL to the remote repository URL?
6. For an already-created Feign bean, does calling `System.setProperty` afterward reliably update its endpoint?
7. Why does pinning a stub version not conflict with using dynamic ports?
8. Can one `StubFinder` URL serve both inventory and pricing?

**Answers:** (1) No; one is artifact identity, the other is server address. (2) Provider stub. (3) No. (4) Risk of calling a live service or unrelated process. (5) No; REMOTE specifies artifact download source. (6) No. (7) Version controls contract input; port handles runtime networking. (8) No in a per-provider stub model; each client fetches the URL for its specific artifact.

## 35. Checklist before merging consumer contract tests

- [ ] Stub IDs have accurate `groupId`, `artifactId`, `version`, and `classifier`.
- [ ] `StubsMode` (CLASSPATH/LOCAL/REMOTE) matches the environment.
- [ ] CI can resolve the declared stub artifact version.
- [ ] No unintended wildcard versions used.
- [ ] Stub Runner starts cleanly within the test lifecycle.
- [ ] Provider stub ports are never hardcoded.
- [ ] Uses `StubFinder` or framework port injection.
- [ ] Lookup specifies full provider identity when multiple stubs run.
- [ ] Clients receive runtime stub URLs, never repository URLs.
- [ ] Consumer `@LocalServerPort` is not mistaken for stub port.
- [ ] No fallback to real providers if lookup fails.
- [ ] `RestClient`/`WebClient`/`RestTemplate` preserve production config while swapping base URLs cleanly.
- [ ] For Feign, URLs are available at bean/client creation time.
- [ ] `@DynamicPropertySource` does not attempt to access beans of an uninitialized context.
- [ ] In Docker, stub URLs are reachable from the client's network namespace.
- [ ] Multiple providers do not share a single mutable base URL.
- [ ] Method/path/query/headers/body match stub mappings.
- [ ] Tests cover both success and failure responses the consumer depends on.
- [ ] Tests exercise real HTTP clients rather than instantiating DTOs directly.
- [ ] Static stubs are not assumed to maintain stateful business state.
- [ ] Fixtures/mappings do not leak state across parallel tests.
- [ ] No tokens or credentials logged.
- [ ] Provider verified the contract and published the matching artifact version.
- [ ] CI reports identify both consumer version and stub artifact version.
- [ ] Tests remain reproducible even when runtime ports change.

## 36. Summary

**Stub Runner ports are runtime values, whereas artifact identity/version represents contract identity and contents.** Wiring a client to the right stub requires both: launching the intended artifact and fetching its actual runtime URL once Stub Runner is ready.

~~~text
SCC provider contracts
     |
     v
Provider-generated tests + versioned stub JAR
     |
     v
Consumer @AutoConfigureStubRunner(ids, stubsMode)
     |
     v
Runner starts HTTP stub on available port
     |
     v
StubFinder.findStubUrl(groupId, artifactId)
     |
     v
Production HTTP client with dynamic base URL
     |
     v
Consumer behavior assertions
~~~

Three principles to remember:

1. **Never guess ports.** Retrieve actual URLs or ports via Stub Runner APIs instead of fixed numbers in source.
2. **Never confuse identities.** Each provider stub is identified by artifact coordinates; each HTTP client takes the base URL of its matching provider.
3. **Respect lifecycles.** Dynamic URLs must reach clients when they can consume them; setting properties late will not update already-initialized Feign or Spring beans.

Combining traceable artifact versions, accurate port discovery, and configurable HTTP clients enables Java/Spring teams to run contract tests concurrently locally and in CI, never hit real providers accidentally, and catch integration bugs before deployment.
