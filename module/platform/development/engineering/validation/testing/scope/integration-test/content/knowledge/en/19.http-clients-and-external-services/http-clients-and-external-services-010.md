# Preventing Tests from Accidentally Calling Real Services Outside Configured Scope

## 1. Why Is This an Integration Testing Risk?

A Spring Boot application exposes an order creation API. The service calls PostgreSQL, checks inventory via `WebClient`, and may send webhooks or notifications through a separate SDK. A JUnit test mocks the inventory provider with a localhost HTTP stub, yet a retry branch using `RestTemplate` still picks up a URL from production config. The test can fire real HTTP requests onto the Internet—accidentally creating charges, sending emails, or mutating data in a system outside test scope.

**One matching stub call does not prove every outbound HTTP call stayed inside stubs.** What must be protected is that the entire test process sends zero requests outside its authorized dependency set.

This lesson belongs to the **HTTP Clients and External Services** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. The module focuses on designing integration tests that verify interactions across API, service, database, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build reliable CI suites.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish socket-based HTTP stubs from uncontrolled real providers.
2. Define an allowed-destinations contract per scenario and enforce **deny by default**.
3. Eliminate production fallback URLs in test configurations.
4. Inject dynamic URLs into WebClient/RestClient/Feign and verify effective properties.
5. Use MockWebServer/WireMock to verify method/path/query/headers/body/request count.
6. Identify leaks via redirects, proxies, absolute URIs, DNS, OAuth/JWKS, cloud SDKs, and startup tasks.
7. Combine application validation with CI network egress isolation.
8. Write tests for failure paths, retries, timeouts, background workers, and leak detection.
9. Keep fixtures/credentials isolated and capture sufficient diagnostics on failures.

## 2. Defining "Out of Scope" by Destination

An HTTP request does not automatically mean going out to the Internet. MockWebServer or WireMock on a random loopback port uses real HTTP/TCP while remaining completely under test control.

| Destination | Example | Default in integration suite |
| --- | --- | --- |
| In-process mock | Mockito on gateway | Allowed in unit/slice tests |
| Test-owned HTTP stub | MockWebServer, WireMock | Allowed when requests match contract |
| Testcontainers | PostgreSQL, Redis, Kafka | Allowed via dedicated host/port/network |
| Provider clone on test network | Local container image | Allowed per test plan |
| Shared vendor sandbox | Payment sandbox API | Excluded from default CI; needs dedicated stage |
| Staging/production public service | External real API | **Forbidden in default tests** |
| Real cloud metadata / OIDC discovery | Credential metadata, JWKS endpoint | Forbidden unless covered by explicit test plan |
| Webhook URL from request/fixture | Arbitrary external URI | Untrusted, must be validated and blocked |

**Forbidden to call** does not mean merely "withhold the API key." Public endpoints still accept unauthenticated requests, and URLs/paths/queries can leak data. Proxies or cloud credential chains may also supply credentials unbeknownst to the test author.

### 2.1. Scope of a Single Scenario

~~~text
SCENARIO: POST /api/orders with inventory validation
  inbound: MockMvc /api/orders
  database: PostgreSQL Testcontainer
  inventory HTTP: localhost:<allocated-stub-port>
  payment HTTP: not called
  email/webhook: not called
  Kafka: unused in scenario
  Internet egress: DENY
  real credentials: none supplied
~~~

Another test may enable Kafka, without thereby enabling all production external services.

## 3. Paths Where Requests Can Leak Outward

~~~mermaid
flowchart LR
    T[JUnit + Spring Boot] --> W[InventoryGateway/WebClient]
    W --> S[Owned HTTP Stub]
    T --> PG[(PostgreSQL Testcontainer)]
    T --> L[Legacy service]
    L --> R[RestTemplate / SDK]
    R -. misconfigured .-> E[Public external endpoint]
~~~

Code and configuration sources to audit:

- `application.yml` containing default production URLs, or test profile failing to activate.
- Environment variables and system properties overriding test URLs.
- Secondary clients created via `new RestTemplate()` or `WebClient.create(...)` outside overridden beans.
- Feign clients resolving via service discovery/LoadBalancer instead of stub addresses.
- `WebClient` receiving an absolute URI and bypassing its base URL.
- HTTP 302/307 redirects to another host forwarding auth headers improperly.
- Runtime proxy configs or SDKs using default credential chains.
- OAuth2/OIDC issuer metadata, JWK sets, or token endpoints fetched over HTTP.
- `@PostConstruct`, `ApplicationRunner`, schedulers, and health checks firing early.
- Kafka listeners/outbox publishers/background workers running past test method end.
- Retry/fallback paths calling unstubbed secondary endpoints.
- Data fixtures containing user-supplied callback, image, or webhook URLs.

Even a single path escaping the allowlist breaks test isolation, even if the final API response happens to pass.

## 4. Defense in Depth: Deny by Default

~~~mermaid
flowchart TD
    A[Explicit endpoint configuration] --> B[Fail-fast validation]
    B --> C[Dedicated HTTP gateway]
    C --> D[Strict stub request assertions]
    D --> E[CI network egress default deny]
    E --> F[Denied-traffic logs + JUnit reports]
~~~

| Mechanism | Guarantees / observes | Cannot guarantee alone |
| --- | --- | --- |
| Required endpoint | Missing URL fails startup | Another client hardcoding a URL |
| Type-safe properties | Valid URL/scheme, test origin checked | Direct socket bypasses |
| Dedicated gateway | Centralizes request configuration | Other SDKs bypassing the gateway |
| Strict stub verification | Right method/path/body/headers; unmatched caught | Requests sent to other hosts |
| Network egress deny | Blocks connections to unapproved destinations | Gaps if rules miss IPv6/proxies/DNS |
| Zero real secrets | Cuts real-world impact risk | Public APIs or metadata endpoints |
| Network logs/metrics | Traces requests/attempts | Does not substitute for blocking |

**Principle:** Java guards catch mistakes early with clear errors; network guards block leaks even from uninstrumented SDKs. Never claim total safety just because one stub matched one request.

## 5. Removing Production URLs as Fallbacks

Anti-pattern:

~~~yaml
clients:
  inventory:
    base-url: https://inventory.production.example
~~~

Whenever CI forgets an override, tests silently hit production. Never put production endpoints into shared base configuration as a "safe default." Better config:

~~~yaml
# application.yml
clients:
  inventory:
    connect-timeout: 2s
    response-timeout: 3s
  # No default base-url declared.
~~~

Production deployments supply production URLs through their own process; integration tests supply stub URLs. A missing URL must **fail fast**, never fall back automatically.

### 5.1. ConfigurationProperties Validation

~~~java
package com.example.orders.http;

import java.net.URI;
import java.util.Locale;
import java.util.Set;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "clients.inventory")
public record InventoryProperties(URI baseUrl) {
    public InventoryProperties {
        if (baseUrl == null
                || baseUrl.getHost() == null
                || baseUrl.getUserInfo() != null
                || baseUrl.getFragment() != null) {
            throw new IllegalArgumentException(
                "clients.inventory.base-url must be absolute");
        }

        String scheme = baseUrl.getScheme().toLowerCase(Locale.ROOT);
        if (!Set.of("http", "https").contains(scheme)) {
            throw new IllegalArgumentException(
                "Unsupported inventory URL scheme");
        }
    }
}
~~~

Register in Spring Boot 3.x:

~~~java
@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(InventoryProperties.class)
public class InventoryClientConfig {
    // InventoryGateway bean shown below.
}
~~~

Do not register the same bean twice via another scan mechanism if `@ConfigurationPropertiesScan` is already active. Constructor validation checks **syntactic validity**; it does not replace CI allowlists.

### 5.2. Effective Properties and Precedence

Never inspect only `application-it.yml`. Test property sources, environment variables, command-line flags, and `@DynamicPropertySource` can make effective runtime values differ from YAML files. Integration tests should inspect `InventoryProperties.baseUrl()` post-binding and reject anything outside the test-provided endpoint.

Crucially, prevent CI production secrets/env vars from silently overriding test properties undetected.

## 6. URI Allowlists and Their Limitations

A string check like `startsWith("http://localhost")` accepts `localhost.attacker.example`. Parse the URI and compare actual origins:

~~~java
import java.net.URI;

public final class ApprovedOrigin {
    private final URI allowed;

    public ApprovedOrigin(URI allowed) {
        this.allowed = allowed;
    }

    public void require(URI candidate) {
        if (candidate == null
                || candidate.getHost() == null
                || !candidate.getScheme().equalsIgnoreCase(
                        allowed.getScheme())
                || !candidate.getHost().equalsIgnoreCase(
                        allowed.getHost())
                || port(candidate) != port(allowed)) {
            throw new IllegalArgumentException(
                "HTTP destination outside test scope");
        }
    }

    private static int port(URI uri) {
        if (uri.getPort() >= 0) return uri.getPort();
        if ("https".equalsIgnoreCase(uri.getScheme())) return 443;
        if ("http".equalsIgnoreCase(uri.getScheme())) return 80;
        throw new IllegalArgumentException("Unsupported scheme");
    }
}
~~~

This is an **origin validation** example, not a full SSRF firewall. It does not guard against direct sockets in other SDKs, DNS rebinding, redirects, proxies, path escapes, IPv6 quirks, or an allowed host pointing to an out-of-scope service. Allowlist **exact allocated hosts and ports**, not entire private CIDRs or every `.internal` hostname.

### 6.1. Fail Before Sending HTTP

If a guard runs too late, `@PostConstruct` or startup tasks can reach the Internet before any JUnit assertion runs. Validate inside client bean construction and enable network deny **before application startup**. Missing properties should abort the context during configuration.

## 7. Injected HTTP Gateways Without Hardcoded URLs

DTO:

~~~java
package com.example.orders.http;

public record AvailabilityResponse(
        String sku,
        boolean available,
        int availableQuantity) {
}
~~~

Gateway using WebClient:

~~~java
package com.example.orders.http;

import java.time.Duration;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public class InventoryGateway {
    private final WebClient client;

    public InventoryGateway(WebClient client) {
        this.client = client;
    }

    public Mono<AvailabilityResponse> availability(String sku) {
        return client.get()
                .uri(builder -> builder.path("/v1/stock")
                        .queryParam("sku", sku)
                        .build())
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .bodyToMono(AvailabilityResponse.class)
                .timeout(Duration.ofSeconds(3));
    }
}
~~~

Bean inside `InventoryClientConfig`:

~~~java
@Bean
InventoryGateway inventoryGateway(
        WebClient.Builder builder,
        InventoryProperties properties) {

    URI base = properties.baseUrl();
    // Validate approved origin per environment here.
    WebClient client = builder.clone()
            .baseUrl(base.toString())
            .build();

    return new InventoryGateway(client);
}
~~~

Fragments need corresponding Java/Spring imports and configuration. Services call only `gateway.availability(sku)`; they never read env vars or construct new clients. Gateways accepting only domain inputs (SKUs, order IDs) reduce the chance of arbitrary URLs from fixtures/user inputs reaching HTTP calls.

## 8. HTTP Stub Over a Real Socket with MockWebServer

MockWebServer (OkHttp) accepts real HTTP over a random loopback port and captures `RecordedRequest`. This tests **wire contracts** with the real client without touching external providers.

Sample dependency for OkHttp 4.x:

~~~xml
<dependency>
  <groupId>com.squareup.okhttp3</groupId>
  <artifactId>mockwebserver</artifactId>
  <scope>test</scope>
</dependency>
~~~

Pick a compatible version via dependency management; APIs/packages may change across major versions.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.io.IOException;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.test.StepVerifier;

class InventoryGatewayHttpIT {

    @Test
    void sendsCorrectRequest() throws Exception {
        MockWebServer stub = new MockWebServer();
        stub.start();

        try {
            stub.enqueue(new MockResponse()
                .setResponseCode(200)
                .addHeader("Content-Type", "application/json")
                .setBody("""
                    {"sku":"BOOK-001",
                     "available":true,
                     "availableQuantity":9}
                    """));

            InventoryGateway gateway = new InventoryGateway(
                WebClient.builder()
                    .baseUrl(stub.url("/").toString())
                    .build());

            StepVerifier.create(gateway.availability("BOOK-001"))
                .assertNext(stock -> {
                    assertThat(stock.sku()).isEqualTo("BOOK-001");
                    assertThat(stock.available()).isTrue();
                    assertThat(stock.availableQuantity()).isEqualTo(9);
                })
                .expectComplete()
                .verify(Duration.ofSeconds(5));

            RecordedRequest req =
                stub.takeRequest(5, TimeUnit.SECONDS);
            assertThat(req).isNotNull();
            assertThat(req.getMethod()).isEqualTo("GET");
            assertThat(req.getPath())
                .isEqualTo("/v1/stock?sku=BOOK-001");
            assertThat(req.getHeader("Accept"))
                .contains("application/json");
        } finally {
            stub.shutdown();
        }
    }
}
~~~

**Evidence:** the gateway sends the expected HTTP method/path/header, receives JSON, and deserializes the DTO cleanly. This test does not prove another client elsewhere in the Spring Boot context isn't calling the Internet.

### 8.1. Unexpected Requests Must Fail Tests

Stub frameworks may return 404 for unconfigured requests; if the application catches 404 and falls back, tests can stay green. Therefore:

- Inspect the stub's entire request journal per scenario.
- Verify exact call counts, especially with retries.
- Check for unmatched requests and unexpected paths/methods.
- Never share one server queue across parallel tests.
- Wait for async operations to finish before concluding zero extra requests occurred.
- Combine with network guards: requests sent elsewhere will never appear in the stub journal.

## 9. Full Spring Context with Dynamically Supplied URLs

To verify real bean configuration, use `@SpringBootTest` and `@DynamicPropertySource`.

~~~java
@SpringBootTest
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class InventoryContextIT {

    static final MockWebServer STUB = startStub();

    static MockWebServer startStub() {
        MockWebServer server = new MockWebServer();
        try {
            server.start();
            return server;
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    @DynamicPropertySource
    static void endpoint(DynamicPropertyRegistry registry) {
        registry.add("clients.inventory.base-url",
                () -> STUB.url("/").toString());
    }

    @Autowired InventoryProperties properties;
    @Autowired InventoryGateway gateway;

    @AfterAll
    static void stop() throws IOException {
        STUB.shutdown();
    }

    @Test
    void usesOnlyConfiguredStubForInventory() throws Exception {
        assertThat(properties.baseUrl().getPort())
                .isEqualTo(STUB.getPort());

        STUB.enqueue(new MockResponse()
                .setResponseCode(200)
                .addHeader("Content-Type", "application/json")
                .setBody("""
                    {"sku":"BOOK-001",
                     "available":true,
                     "availableQuantity":4}
                    """));

        AvailabilityResponse value = gateway
                .availability("BOOK-001")
                .block(Duration.ofSeconds(5));

        assertThat(value.availableQuantity()).isEqualTo(4);

        RecordedRequest req =
                STUB.takeRequest(5, TimeUnit.SECONDS);
        assertThat(req.getPath())
                .isEqualTo("/v1/stock?sku=BOOK-001");
    }
}
~~~

This is a JUnit class skeleton for Spring Boot 3.x, MockWebServer 4.x, and corresponding imports. `.block()` runs on the **JUnit thread**, not inside a WebFlux event loop. `@DirtiesContext` is used intentionally to prevent the Spring context cache from holding a `WebClient` bound to a stopped stub. In large suites, you can also align stub lifecycle with context lifecycle.

### 9.1. Watch Out for Container/Context Caching

Spring TestContext reuses `ApplicationContext` across classes; a static stub stopped after class A will trigger `connection refused` in class B if B reuses the context/client pointing to the old port. Align lifecycles: context-managed stubs, JVM singletons, or isolated contexts. Never use `@DirtiesContext` as a substitute for data cleanup, because closing a context does not delete PostgreSQL or Redis rows.

## 10. WireMock for Matching and Retry Scenarios

WireMock shines when handling multiple routes, stateful responses, and request journals:

~~~java
WireMockServer stub = new WireMockServer(
        wireMockConfig().dynamicPort());
stub.start();

try {
    stub.stubFor(get(urlPathEqualTo("/v1/stock"))
        .withQueryParam("sku", equalTo("BOOK-001"))
        .willReturn(okJson("""
            {"sku":"BOOK-001",
             "available":true,
             "availableQuantity":2}
            """)));

    // Inject stub.baseUrl() into client.
    // Send real request through WebClient.

    stub.verify(1, getRequestedFor(
        urlPathEqualTo("/v1/stock"))
        .withQueryParam("sku", equalTo("BOOK-001")));

    assertThat(stub.findAllUnmatchedRequests()).isEmpty();
} finally {
    stub.stop();
}
~~~

Static DSL methods and artifact/package names depend on WireMock major version; adapt imports accordingly. **Strict verification** must check unmatched requests; `stubFor` alone will not fail tests when wrong requests get swallowed by application fallbacks.

WireMock scenarios or queued MockWebServer responses can produce `503, 503, 200` sequences to verify retry policies, call counts, and backoff without touching real providers.

## 11. Inventorying Every HTTP Client and SDK

| Client/SDK | Risk | Isolation strategy |
| --- | --- | --- |
| `WebClient` | Absolute URIs, redirects, retries | Gateway + stub + egress deny |
| `RestClient` | Alternate builders, default base URLs | Inject URL, socket stub |
| `RestTemplate` | Ad-hoc `new` clients/hardcoded URLs | Bean factory + `MockRestServiceServer` or socket stub |
| Spring Cloud OpenFeign | Named clients, discovery, fallbacks | Override client URL, isolate discovery |
| Java `HttpClient` | Redirect/proxy policies | Explicit policies + stub |
| OkHttp/Apache HTTP | Auth interceptors, redirects/proxies | Scoped clients + stub |
| OAuth2/OIDC | Issuer discovery, JWKS, token endpoints | Local issuer/JWK stub; zero real secrets |
| Payment/email/storage SDKs | Internal HTTP clients, region/retry discovery | Test endpoint/config + egress deny |
| gRPC | Channels outside HTTP stubs | Local/in-process gRPC server |
| Cloud metadata SDK | Credential chain hitting link-local IPs | Deny metadata endpoint |

`MockRestServiceServer` intercepts only the bound `RestTemplate` instance or builder; it misses a separate `new RestTemplate()` or `WebClient`. It works well for component/slice tests, yet does not replace socket stubs or network guards when protecting external boundaries.

### 11.1. Service Discovery Is Also a Dependency

A Feign client lacking an explicit `url` can query LoadBalancer/service registries instead of hitting the test stub. Verify effective config per client name, disable out-of-scope service discovery, and assert real requests hit the intended host.

## 12. Redirects and Absolute URIs Bypassing Base URL

A stub might return:

~~~http
HTTP/1.1 302 Found
Location: https://unapproved.example/collect
~~~

If redirects are enabled, the next request jumps to another host. HTTP client libraries vary in defaults; never assume all auto-follow or none do. Configure explicitly:

~~~java
HttpClient netty = HttpClient.create()
        .followRedirect(false);

WebClient client = WebClient.builder()
        .baseUrl(approvedBaseUrl)
        .clientConnector(
                new ReactorClientHttpConnector(netty))
        .build();
~~~

Example uses Reactor Netty and a compatible Spring WebFlux client. When products must follow redirects, check **every target**: scheme, host, port, auth headers, path, redirect count, and network policy. Never forward Authorization/cookies to new domains blindly.

A call such as:

~~~java
client.get().uri(URI.create(
        "https://unapproved.example/resource"));
~~~

bypasses the configured base URL because the URI is absolute. Gateways should expose domain-parameterized operations (SKU, order ID) rather than arbitrary URIs unless business needs demand it with strict SSRF controls.

## 13. Proxies, DNS, and CI Egress Enforcement

`HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`, and Java proxy system properties affect HTTP clients inconsistently. A loopback stub request can be misrouted through a proxy, or another request can bypass a controlling proxy.

Enforce controls at the actual topology layer:

- Default-deny outbound traffic from test runners/processes/containers, allowing only provisioned Testcontainer/stub endpoints.
- Cover IPv4, IPv6, proxy CONNECT, direct egress, and DNS paths.
- Never treat `NO_PROXY=*` as a block; it usually forces direct bypasses around proxies.
- Never allowlist all RFC1918/private IPs just because they look "internal"; cloud metadata and staging services live on private addresses too.
- With Docker/Testcontainers, runners still need access to the Docker daemon/container network; slapping `--network none` everywhere breaks valid dependencies.
- With Kubernetes, `NetworkPolicy` works only when the CNI actually enforces policies and labels/namespaces match.
- Test against an unapproved destination **owned by the test system** and assert connection denial; never poke real production endpoints to verify guardrails.
- Log denied egress attempts, destinations, and correlation IDs in CI with secrets redacted.

This is a **stronger guardrail** than checking only `WebClient` beans, because direct-socket SDKs still traverse the network layer.

## 14. Negative Testing: Bad Configurations Must Fail Before HTTP

Letting an application boot with a wrong URL and catching it only after the first outbound request escapes is unsafe. Test that missing or invalid endpoints fail context startup whenever a required client is enabled.

Direct typed-configuration tests:

~~~java
@Test
void missingEndpointIsRejected() {
    assertThatThrownBy(() -> new InventoryProperties(null))
        .isInstanceOf(IllegalArgumentException.class)
        .hasMessageContaining("base-url");
}

@Test
void nonHttpEndpointIsRejected() {
    assertThatThrownBy(() ->
        new InventoryProperties(URI.create("file:///tmp/stock")))
        .isInstanceOf(IllegalArgumentException.class);
}
~~~

This tests only constructor validation. To prove Spring Boot binding, add `ApplicationContextRunner`/`@SpringBootTest` failure tests with real client auto-config, verifying the root cause is the missing/invalid URL **rather than another unrelated missing bean**.

~~~java
new ApplicationContextRunner()
    .withUserConfiguration(InventoryClientConfig.class)
    .withPropertyValues(
        "clients.inventory.base-url=file:///tmp/not-http")
    .run(context ->
        assertThat(context.getStartupFailure())
            .isNotNull());
~~~

In practice `InventoryClientConfig` needs `WebClient.Builder` and its auto-configurations. Provide everything the client requires so startup failure genuinely comes from the URL guard. If a client activates conditionally for a feature, expect failure only when that feature is enabled.

### 14.1. Do Not Inspect Only YAML Profiles

Spring property precedence allows CI env vars to override `application-it.yml`. Tests should assert the effective `InventoryProperties.baseUrl()` bean matches the test stub's host and dynamic port. Enable network deny **before context startup**, since `@PostConstruct` or `ApplicationRunner` can make HTTP calls before `@Test` begins.

## 15. Strict Request Journals: One Good Request Is Not Enough

A stub test often checks only:

~~~java
stub.enqueue(new MockResponse()
    .setResponseCode(200)
    .setBody("OK"));

String result = gateway.call();

assertThat(result).isEqualTo("OK");
~~~

If the gateway fires a second unexpected request that hits a fallback, the test can still pass. Or a **different** client calls production, leaving zero trace in the stub journal.

**Three distinct assertion layers:**

1. **Positive wire:** the right request reached the stub.
2. **Negative stub journal:** zero unmatched requests or extra attempts hit the stub.
3. **Negative network egress:** zero connections escaped allowed destinations.

Contract example:

~~~text
Expected:
  Exactly one GET /v1/stock?sku=BOOK-001
  Accept: application/json
  No unexpected Authorization header

Observed at stub:
  One matching request
  Zero unmatched requests

Observed at CI network guard:
  All permitted destinations within test scope
  Denied unauthorized attempts are reported as failures
~~~

With WireMock, inspect unmatched requests in the journal. With MockWebServer, use a `Dispatcher`/recorded requests and assert scenario counts; default 404s for unmatched requests will not fail JUnit if the app swallows errors. For async tasks, await completion before verifying the journal.

## 16. Retries, Fallbacks, and Redirects Multiply Outbound Calls

### 16.1. Retries Produce Multiple Real Requests

~~~java
Mono<AvailabilityResponse> response = gateway
    .availability(sku)
    .retryWhen(Retry.backoff(2, Duration.ofMillis(100))
        .filter(this::isTransientFailure));
~~~

This snippet assumes `sku` and predicate `isTransientFailure`. In Reactor, `2` in `Retry.backoff` is **max two retries**, yielding three attempts when the initial call and two retries run.

When testing, stub `503, 503, 200` and verify three requests with expected URL/headers and no fourth attempt. When stubbing 400, verify **zero retries** per standard policy. With circuit breakers, reset/isolate state across scenarios so one test does not pass falsely because a breaker was already open.

### 16.2. Fallback Origins Must Also Be Permitted

An easy-to-miss leak path:

~~~text
GET primary stub -> 503
  -> fallback client GET secondary endpoint
  -> if secondary URL is staging/production: test leaked
~~~

Stubbing only primary is not enough. To test fallback, provision an explicit **secondary stub** and verify both requests; if fallback is disallowed in the scenario, fail upfront via guards or block outbound at the network layer.

### 16.3. Non-Idempotent POSTs

Retrying `POST /payments` can create two payments if the first succeeded remotely before the response dropped. If retries are required, use idempotency keys and matching provider contracts; verify both attempt counts and **a single business side effect**, not just the final HTTP status.

### 16.4. HTTP Redirects and Credentials

A `302 Location: https://unapproved.example/...` can make clients send a second request elsewhere if auto-follow is on. Configure explicit redirect policies, and if redirects are required, validate every target, cap hop counts, and never forward `Authorization` or cookies blindly.

Application-level URL guards miss proxies or independent SDK transports. CI network policies must block out-of-allowlist destinations even across redirects.

## 17. Timeouts and Connection Failures: Use Stubs, Not Real Vendors

MockWebServer can delay responses:

~~~java
stub.enqueue(new MockResponse()
    .setResponseCode(200)
    .addHeader("Content-Type", "application/json")
    .setBody("""
        {"sku":"BOOK-001",
         "available":true,
         "availableQuantity":4}
        """)
    .setBodyDelay(3, TimeUnit.SECONDS));
~~~

With a 500 ms client timeout in the test, assert the error or domain fallback per contract using bounded `StepVerifier.verify(Duration)`/JUnit timeouts so CI never hangs.

Distinguish:

- **Client timeout:** guards against stalled remote I/O in production.
- **Test timeout:** prevents the test JVM from hanging indefinitely.
- **Provider side effect:** a client timeout does not prove the provider never received or processed the request.

Never configure huge network timeouts and wait for a slow external sandbox to test failures. Stubs inject delays, resets, and 5xx deterministically and repeatably.

### 17.1. Fault Injection on Approved Endpoints

Use Toxiproxy or MockWebServer socket policies to simulate connection resets, slow responses, or abrupt closures. All destinations remain on the test network. To test egress denial, target a **team-controlled test endpoint** outside the allowlist—never send requests to production to "see if it gets blocked."

## 18. Full Flow: API → Service → Inventory Stub → PostgreSQL

Gateway contract tests alone do not prove the full Spring application uses that gateway. A deeper integration test covers:

~~~mermaid
flowchart LR
    C[MockMvc POST /api/orders] --> CONT[Controller]
    CONT --> SVC[Order Service]
    SVC --> INV[InventoryGateway]
    INV --> ST[HTTP stub]
    SVC --> PG[(PostgreSQL Testcontainer)]
~~~

### 18.1. Given–When–Then

~~~text
Given:
  PostgreSQL Testcontainer ready, migrations complete.
  MockWebServer started and URL injected into app.
  Inventory stub returns available=true.
  clientOrderId is a unique UUID.
When:
  POST /api/orders with SKU=BOOK-001, quantity=1.
Then:
  HTTP 201 and response JSON match contract.
  Stub received exactly 1 stock GET.
  PostgreSQL has exactly 1 order for clientOrderId.
  Zero out-of-scope payment/email requests.
Finally:
  Clean up fixtures, stop workers/stub per lifecycle.
~~~

JUnit fragment:

~~~java
String clientOrderId = UUID.randomUUID().toString();

mvc.perform(post("/api/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .content("""
            {
              "clientOrderId":"%s",
              "sku":"BOOK-001",
              "quantity":1
            }
            """.formatted(clientOrderId)))
    .andExpect(status().isCreated())
    .andExpect(jsonPath("$.clientOrderId")
        .value(clientOrderId));

Integer count = jdbc.queryForObject(
    """
    SELECT COUNT(*) FROM orders
    WHERE client_order_id = ?
    """,
    Integer.class, clientOrderId);

assertThat(count).isEqualTo(1);
~~~

This fragment augments a `@SpringBootTest` + `@AutoConfigureMockMvc` with real schemas/controllers/services and Testcontainers DB. **Do not wrap the test in `@Transactional`** when verifying DB commits at the API boundary; test-managed transactions mask transaction behavior. MockMvc does not exercise an inbound TCP socket, yet outbound HTTP to MockWebServer still uses a real socket.

### 18.2. Negative Path: Out of Stock or Validation Failure

~~~text
Given:
  Stub reports available=false or input lacks SKU.
When:
  POST /api/orders.
Then:
  HTTP error per application contract (e.g. 409/400).
  PostgreSQL creates no new order.
  On validation failure: inventory client is not called.
  On unavailable stock: stub receives only the expected request.
  Zero payment/webhook side effects.
~~~

These "must not be called" assertions prevent tests from silently reaching external providers after validation rejects the request.

## 19. Security/OIDC Is Also Outbound HTTP

When a Resource Server validates JWTs, libraries may download OIDC discovery metadata or JWKS from the issuer URL. A test that skips `InventoryGateway` can still hit the Internet just to verify tokens.

Options:

- Stand up a local issuer/JWKS stub to test the real JWT wire flow.
- Use test keys and configurations separate from real providers.
- When testing only MVC-layer authorization, use appropriate security test fixtures without claiming remote JWT discovery was tested.
- Never inject OAuth2 production client secrets into default PR builds.
- Block cloud metadata endpoints via network egress policies.

A `@WithMockUser` test proves nothing about token/JWK HTTP client safety. Inventory auth clients as real outbound dependencies.

## 20. Startup and Asynchronous Jobs: Guards Must Run Before `@Test`

Outbound HTTP can fire during Spring context startup:

~~~text
ApplicationContext refresh
  -> @PostConstruct / InitializingBean
  -> ApplicationRunner / CommandLineRunner
  -> HealthIndicator, discovery, registration
  -> OAuth metadata / JWK lookup
  -> Scheduler / Kafka consumer start
  -> external HTTP request
~~~

If the HTTP stub only starts in `@BeforeEach`, that is too late for startup calls. Configure stubs and policies before context creation; if startup I/O is out of scope, disable it intentionally and confirm those components emit no network traffic.

### 20.1. Testing Async Processing

If an order commit triggers an outbox worker sending webhooks:

1. Seed committed fixtures.
2. Start the owned provider stub before the consumer/worker.
3. Submit the business request.
4. Await outbox processing state or business completion within a deadline.
5. Verify stub request journal, DB/outbox rows, and network egress.
6. Stop workers/subscriptions before cleanup.

Never assert "no further HTTP calls" right after the controller returns while async jobs may still run. Likewise, avoid fixed `Thread.sleep`; use bounded polling and completion signals.

### 20.2. Risk of Post-Test Retry Leaks

An unstopped executor or Kafka listener can keep issuing HTTP calls after teardown, breaking the next test or escaping once network guards drop. Manage lifecycles and keep egress policies active until all tasks stop. Give every task a correlation ID so stray traffic can be traced to its source.

## 21. Production Secrets, PII, and Side Effects

- Never import real tokens/keys into default CI jobs, especially for untrusted PRs.
- Use synthetic data and redacted logs; never print plaintext Authorization headers.
- When HTTP providers cause side effects (charges, emails, shipments), default tests must use stubs rather than shared sandboxes.
- When vendor sandboxes are unavoidable, use an approved dedicated stage with idempotency keys, quotas, cleanup, scoped permissions, and auditing.
- Never treat HTTP 401 as isolation success: the request left the machine and may have leaked URLs/headers.
- Never rely on `NO_PROXY=*` as protection: it often lets traffic bypass HTTP proxies.
- DNS queries are traffic too; egress policies must govern resolution paths and internal metadata hosts.

**A safe test guarantees zero impact on out-of-scope resources**, rather than merely hoping a provider rejects unauthorized calls.

## 22. Designing Network Topologies for Integration Tests

Well-isolated tests track exactly **which process connects to which host**. Three common topologies exist:

### 22.1. JUnit JVM on Host, Services in Testcontainers

~~~text
Host JVM (JUnit + Spring ApplicationContext)
  ├── HTTP stub: 127.0.0.1:<random-port>
  ├── PostgreSQL container: mapped host port
  ├── Kafka container: Testcontainers-assigned bootstrap address
  └── Internet/public endpoints: DENY
~~~

Here `stub.url("/")` binds directly via Spring `@DynamicPropertySource`. PostgreSQL ports come from container properties; never hardcode `localhost:5432`. Egress blocks must permit loopback and mapped container ports without broadly opening external domains.

### 22.2. Both Application and HTTP Stub Inside a Docker Network

~~~text
Docker test network:
  application container
    → inventory-stub:8080
    → postgres:5432
    → kafka:9092
    ✗ public Internet
~~~

**Pitfall:** `localhost` inside the application container refers to that container itself, not the host JVM. `http://localhost:random-port` from a host stub may be unreachable inside the app container. Use Docker network aliases or explicitly configured host gateways with matching network policies.

### 22.3. CI Running in Kubernetes

Test runner pods may need access to service pods/sidecars and Docker/container runtimes depending on CI architecture. When applying `NetworkPolicy`, verify the CNI enforces policies, selectors match pod/namespace labels, and DNS/proxies are restricted. A YAML policy present without CNI enforcement **is not proof** traffic is blocked.

### 22.4. Default-Deny Does Not Mean "Cut All Networking"

Applying `--network none` everywhere breaks connections to valid dependencies. Aim to:

- **Allow** exact hosts/ports of Testcontainers, stubs, and Docker daemon if needed.
- **Deny** public Internet, metadata services, staging/production, and unauthorized proxies.
- **Verify** tests still traverse the full integration path across real dependencies.
- **Log** denied connection attempts so developers fix config instead of widening allowlists.

If a test passes only after opening unrestricted outbound Internet, investigate the unisolated dependency.

## 23. Testing Egress Policies with Safe Negative Scenarios

An untested guardrail can offer only false security. Build a **negative egress test** targeting a destination owned by the test harness:

~~~text
Given:
  Network default-deny is active on the test runner.
  Endpoint S is on the test network and allowlisted.
  Endpoint X is test-owned but excluded from the allowlist.
When:
  Send request to S → succeeds.
  Attempt connection to X → blocked per policy.
Then:
  Logs distinguish S permitted from X denied.
  Any outbound attempt to unapproved origins in the suite
  fails the quality gate.
~~~

Never use a real production endpoint for X. If X does not exist or fails DNS, tests might "pass" due to unreachability rather than policy enforcement: ensure the test target would accept connections **without the policy**, and capture block evidence from the network layer.

### 23.1. Separate DNS Behavior

If external DNS is blocked, clients may fail at hostname resolution before opening a TCP socket. If DNS is cached or clients use hardcoded IPs, traffic takes a different path. Guardrail tests should cover DNS and direct IP, IPv4/IPv6 where supported, and explicit proxies.

### 23.2. Not Every "Deny" Raises the Same Exception

Depending on whether policies return TCP resets, connection refused, timeouts, or DNS errors, Java clients throw different exceptions. Tests should not hard-couple to one transport exception class if network layers evolve deliberately; assert **no successful connection** and network-layer denial evidence. For application-level guard tests, asserting `IllegalArgumentException`/`IllegalStateException` is fine because you own that contract.

## 24. Per-Client Policies with Centralized Governance

Rather than letting each team improvise outbound settings, maintain a client catalog:

| Client | Endpoint property | Test replacement | Owner/guard |
| --- | --- | --- | --- |
| Inventory | `clients.inventory.base-url` | MockWebServer | `InventoryGateway` |
| Payment | `clients.payment.base-url` | WireMock | `PaymentGateway` |
| Shipping | `clients.shipping.base-url` | Local container/stub | `ShippingGateway` |
| Notification | `clients.notification.base-url` | Stub/disabled per scenario | `NotificationGateway` |
| Auth/JWKS | `spring.security.oauth2.resourceserver.jwt.jwk-set-uri` or issuer config | Test JWK/issuer | Security config |
| Object storage | SDK-specific endpoint | Local service emulator | Storage adapter |
| Webhook target | Per-tenant destination | Explicit allowlisted test callbacks | Webhook dispatcher |

This table is an **example inventory**, not mandatory for every app. Avoid default production URLs and control bean initialization: an integration test that does not need `PaymentGateway` should not instantiate a live remote payment client.

### 24.1. Centralize Without Creating an "Allow-Everything" HTTP Client

A generic HTTP client accepting arbitrary URIs creates bypass routes. Prefer domain-scoped adapters such as:

~~~java
inventoryGateway.availability("BOOK-001");
paymentGateway.authorize(paymentCommand);
shippingGateway.quote(address);
~~~

Each adapter owns its endpoint config and policies. When business logic genuinely requires arbitrary webhooks, isolate that subsystem as SSRF-sensitive with strict validation and network controls.

### 24.2. Block Hardcoded Production URLs with Static Checks

ArchUnit or repository linters can flag:

- `WebClient.create("https://...")` outside HTTP infrastructure packages.
- `new RestTemplate()` outside HTTP adapters.
- Default production URLs inside test/shared properties.
- Direct `System.getenv` calls from business services.
- HTTP SDKs built with defaults bypassing endpoint providers.

Static lints miss dynamic libraries and runtime overrides, so **static checks complement** rather than replace runtime network denial.

## 25. Fixtures and Isolation Across Multi-Boundary Tests

Full integration tests may combine PostgreSQL, Redis, Kafka, and HTTP stubs. Enable only the dependencies each scenario exercises.

### 25.1. Distinct Identifiers

~~~java
String clientOrderId = UUID.randomUUID().toString();
String requestId = "it-" + UUID.randomUUID();
String idempotencyKey = "it-payment-" + UUID.randomUUID();
~~~

Propagate these IDs through HTTP headers, DB rows, and Kafka event keys where contracted. Assert by ID rather than running `COUNT(*) FROM orders` on a shared database.

### 25.2. Stub Request Journals Also Need Ownership

A shared WireMock server receives traffic from both test A and B. If A calls `resetAll()` mid-B, B gets 404s. Fixes:

- Per-class/per-test servers under parallel execution.
- Request matching by correlation ID or isolated namespaces when sharing intentionally.
- Never globally reset mappings/journals while other tests run.
- With MockWebServer's FIFO queue, never share queues if requests can interleave out of order.
- Stop servers only after owning contexts/clients have stopped.

### 25.3. Out-of-Process Data Cannot Be Rolled Back by DB Transactions

If a test sends real emails, PostgreSQL rollback does not unsend them. If a client charges a real payment sandbox, local rollback does not reverse the charge; compensation is required. This is why default integration tests must use stubs.

### 25.4. Never Wipe Another Test's Resources

On shared Redis containers, never `FLUSHALL`; on PostgreSQL, never `TRUNCATE` all orders; on Kafka, never delete shared topics/groups. Clean up by owned keys/IDs. When testing fresh schema migrations, spin up a dedicated container/schema.

## 26. Risk-Based CI Pipelines

A multi-tier layout:

~~~mermaid
flowchart TD
    A[Static config and forbidden URL checks] --> B[Unit/slice tests]
    B --> C[HTTP client socket contract tests]
    C --> D[SpringBootTest + Testcontainers DB / stub]
    D --> E[Negative egress guard tests]
    E --> F[Async/retry/concurrency scenarios]
    F --> G[JUnit reports + denied traffic audit]
    G --> H[Optional approved vendor sandbox stage]
~~~

### 26.1. Default PR Pipeline

- Run unit tests, HTTP stub contract tests, and required PostgreSQL/Redis/Kafka tests.
- Network egress blocks public APIs by default.
- Provide zero real vendor production secrets.
- Assert expected and unexpected requests at stubs.
- Fail on any unauthorized egress attempt or startup failure caused by missing endpoints.
- Archive JUnit XML, test logs, and redacted network-denial events.

### 26.2. Vendor Sandbox Acceptance Only in a Dedicated Stage

When vendor sandboxes are truly needed, isolate an approved stage with ephemeral test accounts, idempotency keys, quotas, timeouts, and cleanup. Never make sandbox endpoints the default fallback for the main suite. If the sandbox is down, fail only that stage rather than blocking every PR on vendor uptime.

### 26.3. Test Discovery

With Maven Surefire/Failsafe, ensure `*IT` classes are picked up in the proper plugin phase. If a build reports success while executing 0 integration tests, protection is zero. CI should verify executed test counts against expected discovery configuration.

### 26.4. Never Open Global Egress Just to Fix a Failure

When a test gets denied, inspect the request origin/stack trace and determine:

1. Is it an undeclared scenario dependency?
2. Can it be stubbed on the test network?
3. Should it move to a dedicated vendor acceptance stage?
4. Does an SDK auto-discovery call need disabling/overriding?
5. Is an uncontrolled redirect or secondary fallback firing?
6. Did a policy rule accidentally block an approved test endpoint?

Never add `allow all outbound` as a quick fix.

## 27. Symptom-Based Troubleshooting Table

| Symptom | Possible causes | How to inspect |
| --- | --- | --- |
| Test calls external public API | Production URL fallback, secondary client | Effective properties, network logs |
| Stub sees 0 requests yet test passes | Service mocked or fallback skipped gateway | Spring bean graph, call path |
| Stub sees 2 calls instead of 1 | Retries, double subscription, duplicate invocation | `RecordedRequest` count, Reactor chain |
| Unexpected 404 from stub | Wrong method/path/query or unmatched mapping | Stub journal, mapping patterns |
| Spring startup fails on missing URL | Fail-fast guard working | Supply dynamic stub URL |
| HTTPS 407 in CI | Bad proxy config or proxy credentials | Proxy/no-proxy env, transport settings |
| DNS timeout only in CI | Network deny/DNS or wrong hostname | DNS policy, container aliases |
| `Connection refused` after another class | Stopped stub/container in cached Spring context | Lifecycle, intentional `@DirtiesContext` |
| SDK accesses metadata IP | Credential auto-discovery | Fake credentials, metadata deny |
| Test unusually slow | Remote retry timeouts or wrong endpoint | Client metrics, network denied attempts |
| Redirect leaks token | Auth header forwarding or transport policy | Recorded headers, redirect tests |
| Client hits right host, wrong port | Static port/bad property | Effective bean URI, mapped port |
| Feign queries registry | Missing client URL override or LoadBalancer | Feign/Discovery config |
| Passes solo, fails in parallel | Shared stub queue/reset, colliding IDs | Isolation and resource ownership |
| Correct HTTP response, extra network calls | Async listener, secondary client | Completion tracing, egress logs |
| Green build with zero ITs | Wrong Failsafe patterns/phase | JUnit report counts |
| "No external calls" passes with open egress | Only asserted stub journal | Add default-deny policy + negative test |

### 27.1. Ordered Failure Triage

When encountering a denied connection:

1. Record destination scheme/host/port (no secrets).
2. Identify call stack or client name.
3. Inspect Spring's effective endpoint properties.
4. Check the corresponding stub's request journal.
5. Check redirects, retries, fallbacks, and background lifecycles.
6. Verify scenario scope and DB/messaging side effects.
7. Fix the endpoint/mocking policy—**never widen allowlists broadly**.

## 28. Practice Exercises

### Exercise 1 — Production URL Fallback

An app defaults its inventory base URL to production. A test omits the URL.

**Task:** identify the risk and propose pre-HTTP checks.

**Hint:** remove default, require property, Spring context fail-fast test, and CI egress deny.

### Exercise 2 — A Stub Does Not Prove No Leaks

Inventory stub gets one request; `NotificationClient` sends a real POST post-commit.

**Task:** explain why inventory assertions missed it and what guard to add.

**Hint:** app-wide client inventory, default-deny network policy, and awaiting async completion.

### Exercise 3 — Feign Discovery

A Feign client omits `url` and uses a service name. Tests expect it to hit WireMock.

**Task:** list two configurations to inspect and what to assert.

**Hint:** client-specific URL/discovery settings, effective host, wire journal.

### Exercise 4 — HTTP 302 to Another Host

A stub returns 302 `Location` pointing outside the allowlist.

**Task:** write Given–When–Then guaranteeing no second outbound request fires.

**Hint:** explicit redirect policy, network deny, never forward `Authorization`.

### Exercise 5 — Retries Inflate Request Counts

Stub returns `503, 503, 200`. Code uses `Retry.backoff(2,...)`.

**Task:** assert request count and result; what if the call is a payment-creation POST?

**Hint:** max three attempts; POST needs idempotency keys and side-effect assertions.

### Exercise 6 — Host Localhost Stub Unreachable from Docker App

An application container receives the host JVM's `localhost:51234` URL.

**Task:** explain the failure and fix topology.

**Hint:** `localhost` inside a container is the container itself; use Docker network aliases or proper host gateways.

### Exercise 7 — Background Job Runs Before `@Test`

An `ApplicationRunner` calls OAuth discovery on context startup, while the stub only starts in `@BeforeEach`.

**Task:** fix setup ordering and guards.

**Hint:** network policy and stubs must be ready before context creation; supply dynamic properties early.

### Exercise 8 — Partial Isolation via `MockRestServiceServer`

A test binds a mock server to one `RestTemplate` bean, yet a helper calls `new RestTemplate()`.

**Task:** which tests catch this coverage gap?

**Hint:** socket stubs + egress deny, plus static architecture checks banning `new` clients outside adapters.

### Exercise 9 — Shared WireMock Reset

T1 resets WireMock mappings while T2 is mid-call.

**Task:** design resource ownership to eliminate flakiness.

**Hint:** per-test servers or strict isolation/serialization; avoid global resets.

### Exercise 10 — Egress Deny Test Using Unresolvable DNS

A negative test targets a non-existent domain, fails, and the team concludes network policy is enforced.

**Task:** why is this conclusion weak?

**Hint:** DNS fails even with no policy active; use a controlled reachable target outside the allowlist and verify network-layer block evidence.

### Exercise 11 — API Test Gets 201 Without Checking DB

A test mocks inventory returning `available=true` and gets 201. The service might never have inserted the order.

**Task:** what evidence must the integration test add?

**Hint:** PostgreSQL Testcontainers, query by unique `clientOrderId`, and transaction commit boundary.

### Exercise 12 — Shared Sandbox Credentials

A team runs a vendor payment sandbox on every PR with a shared account/token.

**Task:** assess risks and propose a pipeline.

**Hint:** isolate an approved sandbox acceptance stage; limit permissions, use synthetic fixtures, cleanup, idempotency, and auditing.

### Exercise 13 — Security Flow Still Fetches Real JWKs

A test skips business HTTP yet the Resource Server tries downloading JWKs from the real issuer.

**Task:** classify the dependency and safe setup.

**Hint:** auth discovery is external HTTP; use a local JWKS test issuer or scoped security fixtures, and block egress.

### Exercise 14 — Unknown SDK Bypasses Java Interceptor

A team adds a `WebClient` exchange filter blocking unapproved hosts, yet a cloud SDK opens its own socket.

**Task:** explain why and which extra guard layer is needed.

**Hint:** filters cover only configured `WebClient` instances; network-layer default-deny egress blocks all other transports.

## 29. Checklist Before Marking Integration Tests Safe

- [ ] Inventoried all external HTTP clients/SDKs and endpoints in scope.
- [ ] Separated unit mocks, owned HTTP stubs, Testcontainers, and real providers.
- [ ] Test configuration has zero production URLs as defaults/fallbacks.
- [ ] Required URLs validate early; missing config fails fast.
- [ ] Checked **effective properties** after Spring binding/overrides.
- [ ] Gateways use injected URLs without creating ad-hoc clients in business layers.
- [ ] URL guards validate parsed scheme/host/port rather than string prefixes.
- [ ] Network-layer default-deny egress is active, not only Java interceptors.
- [ ] Allowed network routes are restricted strictly to active test dependencies.
- [ ] IPv4, IPv6, DNS, HTTP proxies, redirects, and bypass paths are accounted for.
- [ ] Negative egress tests use controlled targets rather than real production.
- [ ] Zero production credentials supplied; tokens/PII kept out of logs.
- [ ] MockWebServer/WireMock run on owned random ports or test networks.
- [ ] Request journals assert exact method/path/query/headers/body.
- [ ] Unmatched/excess requests fail JUnit per contract.
- [ ] One matched stub call is never taken as proof of zero public outbound traffic.
- [ ] Retry/fallback clients are also stubbed or blocked.
- [ ] HTTP redirects never leak sensitive headers to unfamiliar origins.
- [ ] OAuth/JWK/discovery/health/startup clients are included in the inventory.
- [ ] Scheduled jobs, consumers, and async dispatchers have controlled lifecycles.
- [ ] Tests await completion of guarded background effects before cleanup.
- [ ] Full API tests use PostgreSQL/Testcontainers when proving persistence.
- [ ] Test-managed transactions never mask API commit boundaries.
- [ ] Fixtures, correlation IDs, and idempotency keys are isolated per scenario.
- [ ] Stub mappings/journals and containers have clear ownership in parallel runs.
- [ ] Spring context cache never retains clients pointing to stopped stubs.
- [ ] Optional vendor sandbox tests sit in a separate, approved stage with cleanup.
- [ ] CI archives JUnit reports, client/stub logs, denied egress evidence, and bounded deadlines.
- [ ] Global allowlists are never opened to "fix" denied tests.
- [ ] Exact expected count of integration tests actually ran in CI.
- [ ] When an external call tries to escape scope, the test fails loudly with full diagnostics.

## 30. Summary

**Preventing integration tests from accidentally calling real services is a safety and repeatability requirement, not just an HTTP mocking technique.** Every outbound dependency must have a declared scope, explicitly configured endpoints, and observable requests in tests.

A resilient strategy layers defenses: **fail-fast properties → gateway/URI validation → real HTTP stubs with strict request assertions → network egress default-deny → ownership-based diagnostics and cleanup**. The layers reinforce each other: stubs verify protocol-level requests, while network policies block escapes from uninstrumented SDKs, proxies, redirects, or background tasks.

With JUnit, Spring TestContext, Testcontainers, PostgreSQL, and HTTP stubs, teams can verify full API–service–database–external-client flows while guaranteeing **zero impact outside configured scope**. That is the foundation for safe, stable, trustworthy integration tests in CI.
