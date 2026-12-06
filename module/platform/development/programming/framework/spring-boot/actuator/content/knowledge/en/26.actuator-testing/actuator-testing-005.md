# Choosing MockMvc, WebTestClient, or HTTP clients by test target

Testing Actuator is more than picking a convenient assertion API. You must identify which layers a request traverses: endpoints in the Spring context, security filters, the embedded web server, a separate management port, or external proxies.

`MockMvc`, `WebTestClient`, and real HTTP clients can all assert status codes and bodies, yet they produce different evidence. A passing mock test does not prove the management port is open properly; a live-server HTTP test still does not prove deployment network policies are right.

This lesson helps select tools based on the hypothesis under test while keeping test counts lean and boundaries clear. Examples use Spring Boot 3.5.x and JUnit 5 conventions; adjust packages, dependencies, and config if your project uses a different version.

## 1. Decide along two dimensions

There are two independent questions:

1. Does the application use **Servlet/Spring MVC** or **Reactive/Spring WebFlux**?
2. Does the test need requests **in a mock environment** or **over a real HTTP connection**?

| Tool/setup | Request processing infrastructure | Opens a real TCP server? |
|---|---|---|
| `MockMvc` | Servlet/Spring MVC in mock environment | No |
| `WebTestClient` bound to WebFlux context | WebFlux with mock request/response | No |
| `WebTestClient` via `MockMvcWebTestClient` | Spring MVC with server-side MockMvc | No |
| `WebTestClient.bindToServer()` | Server at the specified URL | Connects to server |
| JDK `HttpClient`, `TestRestTemplate`, or equivalent HTTP client | Server at the specified URL | Connects to server |

**The name `WebTestClient` does not prove a test runs over the network or that the server is reactive.** How the client is bound determines scope. Spring Framework supports both mock binding and binding to a live server. [WebTestClient modes](https://docs.spring.io/spring-framework/reference/6.2/testing/webtestclient.html)

Conversely, using a blocking HTTP client does not turn a WebFlux application into Servlet. Client and server stack are separate choices.

## 2. Choose the smallest level sufficient to prove the requirement

| Requirement to protect | Suitable starting choice |
|---|---|
| Health group JSON, status mapping, security on Servlet | Spring Boot context + MockMvc |
| Health group and reactive security chain on WebFlux | Spring Boot reactive context + mock WebTestClient |
| Want unified WebTestClient assertion API for MVC app | MockMvcWebTestClient bridge |
| Management port, connector, real HTTP serialization | RANDOM_PORT + client connecting to server |
| Embedded server TLS | Real server configured for TLS + client with matching trust |
| Gateway route, ingress, or network policy | Smoke test against the target environment's URL |
| Measurements inside `HealthIndicator` | Unit test of the indicator, HTTP not required |
| Graceful shutdown, connection resets, keep-alive | Process/server/runtime test per real lifecycle |

Do not promote every test to end-to-end just because it feels “more real.” Live-server tests are slower and have more moving parts. Keep most of the logic matrix at the appropriate layer, then add smoke tests covering what mocks cannot reach.

Nor should you downgrade a port, TLS, or routing requirement to a mock and consider it done. A fake header or port value inside a mock request is not equivalent to a real listening connector.

## 3. Understand SpringBootTest's webEnvironment

| Value | Core behavior | Suitable scenario |
|---|---|---|
| `MOCK` | Loads context with mock web infrastructure; no embedded server | Testing endpoints/filters in-process |
| `RANDOM_PORT` | Starts a real server on an available port | Socket integration tests avoiding fixed-port conflicts |
| `DEFINED_PORT` | Starts server on the configured port | Cases needing a controlled specific port |
| `NONE` | Creates no web environment | Config or logic tests needing no HTTP |

Spring Boot documents these modes and stack-selection rules from the classpath. When both Spring MVC and WebFlux are present, know which stack the real application is configured to run. [Testing Spring Boot applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html)

Do not switch to reactive just to make a test annotation work if production runs Servlet. Tests should preserve the infrastructure they exist to protect.

If forcing reactive in a project that genuinely intends that stack, `spring.main.web-application-type=reactive` can be used. That changes the application type under test, not a generic switch to “enable WebTestClient.”

## 4. A stable health fixture for the examples

To prevent external dependencies from making tests flaky, create a contributor in test sources:

```java
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;

@TestConfiguration(proxyBeanMethods = false)
public class ActuatorContractFixture {
    @Bean("contractProbe")
    HealthIndicator contractProbe() {
        return () -> Health.up().build();
    }
}
```

The tests below configure the `contract` group with only this contributor. They assume the app permits anonymous callers to read minimal status at `/actuator/health/contract`. If the real contract requires authentication, supply appropriate principals or credentials; do not change production policy to `permitAll` just to run examples.

A stable fixture keeps focus on endpoint processing. It does not prove an indicator calling a real database or gateway works; that logic needs separate tests at the proper boundary.

Examples sit in a package where tests locate the main Spring Boot configuration class. In multi-application repositories, specify `classes=...` to avoid picking the wrong application context.

## 5. Using MockMvc for Actuator on Servlet

Example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.MOCK,
        properties = {
                "management.endpoints.web.exposure.include=health",
                "management.endpoint.health.group.contract.include=contractProbe",
                "management.endpoint.health.group.contract.show-details=never",
                "management.endpoint.health.group.contract.show-components=never"
        })
@AutoConfigureMockMvc
@Import(ActuatorContractFixture.class)
class ServletActuatorContractTest {
    @Autowired
    MockMvc mvc;

    @Test
    void returnsMinimalHealthStatus() throws Exception {
        mvc.perform(get("/actuator/health/contract"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("UP"))
                .andExpect(jsonPath("$.components").doesNotExist())
                .andExpect(jsonPath("$.details").doesNotExist());
    }
}
```

This test runs through the auto-configured Actuator endpoint in a Servlet context. It is well suited for expanding `UP`/`DOWN` matrices, HTTP mappings, allowed tags/payloads, and access control.

Retain security filters when testing authorization. With `spring-security-test`, you can attach mock principals via `.with(user(...))` to verify roles; mock principals do not prove real password or token authentication paths.

MockMvc opens no TCP port, so it does not prove:

- The management port is bound properly.
- TLS handshakes succeed.
- Low-level servlet container limits and specific connector behavior.
- Proxies forward paths, hosts, or headers properly.
- Stop signals are delivered to the JVM by the runtime.

Putting an `https` URL inside a mock request does not turn those checks into network tests.

## 6. Using mock WebTestClient for WebFlux

For WebFlux applications, use the corresponding reactive context:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.MOCK,
        properties = {
                "management.endpoints.web.exposure.include=health",
                "management.endpoint.health.group.contract.include=contractProbe",
                "management.endpoint.health.group.contract.show-details=never",
                "management.endpoint.health.group.contract.show-components=never"
        })
@AutoConfigureWebTestClient
@Import(ActuatorContractFixture.class)
class ReactiveActuatorContractTest {
    @Autowired
    WebTestClient client;

    @Test
    void returnsMinimalHealthStatus() {
        client.get()
                .uri("/actuator/health/contract")
                .exchange()
                .expectStatus().isOk()
                .expectBody()
                .jsonPath("$.status").isEqualTo("UP")
                .jsonPath("$.components").doesNotExist()
                .jsonPath("$.details").doesNotExist();
    }
}
```

The example assumes test classpath and app already select WebFlux. Merely pasting annotations into an MVC app does not guarantee the same reactive chain.

A small synchronous `HealthIndicator` in the fixture keeps sample tests readable. It is not a recommendation to block event loops with long synchronous operations. When real indicators are asynchronous, use implementations and tests aligned with the app's reactive model.

Mock `WebTestClient` still tests neither sockets nor real Netty connectors. It checks how the reactive application context handles requests within test infrastructure.

## 7. Using WebTestClient backed by MockMvc

If the team wants a uniform assertion style, Servlet apps can still use `WebTestClient` through the bridge:

```java
import org.springframework.test.web.reactive.server.WebTestClient;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.client.MockMvcWebTestClient;

WebTestClient client = MockMvcWebTestClient.bindTo(mockMvc).build();

client.get()
        .uri("/actuator/health/contract")
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.status").isEqualTo("UP");
```

`mockMvc` in this snippet is an already-configured instance, such as injected from the Servlet test. If filters are needed, the bridge must wrap a `MockMvc` instance configured with those filters.

The execution path remains MockMvc. It does not replace the embedded server with Netty, switch the app to WebFlux, or open a real port. The bridge merely lets you use a different client/assertion API over the same test backend. [MockMvcWebTestClient API](https://docs.spring.io/spring-framework/docs/6.0.18/javadoc-api/org/springframework/test/web/servlet/client/MockMvcWebTestClient.html)

Do not bind to a hand-built controller mimicking health responses. Actuator has its own endpoint and auto-configuration mechanisms; a custom controller does not represent those components.

## 8. Using a real server when testing the management port

The following example starts the application server and management server on random ports, then uses the JDK HTTP client to call the live management port:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalManagementPort;
import org.springframework.context.annotation.Import;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
        properties = {
                "management.server.port=0",
                "management.endpoints.web.exposure.include=health",
                "management.endpoint.health.group.contract.include=contractProbe",
                "management.endpoint.health.group.contract.show-details=never",
                "management.endpoint.health.group.contract.show-components=never"
        })
@Import(ActuatorContractFixture.class)
class ManagementPortHttpTest {
    @LocalManagementPort
    int managementPort;

    @Autowired
    ObjectMapper objectMapper;

    @Test
    void managementConnectorServesHealth() throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        URI uri = URI.create("http://localhost:" + managementPort
                + "/actuator/health/contract");

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        assertThat(response.statusCode()).isEqualTo(200);
        assertThat(response.headers().firstValue("content-type"))
                .hasValueSatisfying(value -> assertThat(value).contains("json"));

        JsonNode body = objectMapper.readTree(response.body());
        assertThat(body.path("status").asText()).isEqualTo("UP");
        assertThat(body.has("components")).isFalse();
        assertThat(body.has("details")).isFalse();
    }
}
```

The example uses Jackson from the sample app's classpath. `management.server.port=0` requests a random management port; do not assemble URLs with `8081` or the default application port.

The HTTP client knows nothing about mock roles from another test. If the endpoint requires authentication, send real test credentials/tokens according to what the server accepts.

Disabling redirect following lets the test catch unexpected login redirects instead of receiving a final HTML page and mistaking it for a health response.

## 9. WebTestClient can also call a live server

The same management-port verification intent can use:

```java
WebTestClient client = WebTestClient.bindToServer()
        .baseUrl("http://localhost:" + managementPort)
        .responseTimeout(Duration.ofSeconds(5))
        .build();

client.get()
        .uri("/actuator/health/contract")
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.status").isEqualTo("UP");
```

This snippet requires suitable transport client dependencies, a running server, and the exact `managementPort`. It is an alternative to the JDK client above; do not rewrite the entire matrix with both clients just to test the same path.

You can use `TestRestTemplate` on supported Spring Boot versions, or another client standardized by your project. Even if a client is auto-configured with the application port's base URL, explicitly switch to the management URL whenever the two ports differ.

Client selection should prioritize protocol fidelity, timeout/trust configuration, and readable assertions. Whether the client is blocking or reactive does not alter what is being verified on the server.

## 10. Keeping the security chain accurate per test style

| Goal | Mock test | Live-server HTTP |
|---|---|---|
| Testing authorization given an existing principal | Can use test user/roles | Must have a mechanism creating a principal on the server |
| Testing HTTP Basic | Send Basic header for configured test user | Send Basic header to server and assert response |
| Testing bearer tokens | Mock authentication for authz logic or configure suitable decoder | Use token accepted by test authentication mechanism |
| Testing CSRF on writes | Use CSRF test support per policy | Send real CSRF mechanism if app requires it |
| Testing TLS/client certs | Mock requests do not prove handshakes | Needs TLS connector and test trust/client certificates |

Request postprocessors or `mockUser()` work only inside their corresponding mock test mechanism. Do not use them to claim a TCP client actually authenticated.

Keep `401`, `403`, and detail-visibility tests whenever they belong to the contract. With Actuator, permission to invoke an endpoint and permission to view details are two distinct policy layers needing separate tests.

If a POST operation returns `403`, inspect CSRF and authorization rather than immediately disabling all filters. A successful health GET does not prove write operations such as changing log levels are properly protected.

## 11. Aligning fixtures and contexts with conclusions

A test loading the whole application context yet replacing all security policies with a test config proves only that replacement policy. Similarly, a fixed indicator fixture does not prove production dependencies work.

Write out the boundaries clearly:

```text
Kept real:
  Actuator endpoint + group configuration + security policy to protect

Controlled by fixture:
  Dependency outcomes outside this test's target

Out of scope:
  Proxies, network policies, and external deployment pipelines
```

Do not override the exact property you intend to test and then use the pass to claim production configuration is right. Examples declare a `contract` group to illustrate client selection; when testing real groups, keep real membership and policies.

A fast slice test may need extra imported auto-configuration, yet when management components depend heavily on configuration, a Boot integration context is often clearer than assembling a near-production subset of beans by hand.

## 12. Behaviors requiring a real server or process

Mock requests are insufficient for:

- Management server binding only on desired address/port.
- TLS protocols, trust chains, or client certificates.
- Container error dispatches and connector-specific behavior.
- Connection limits, keep-alive, and certain streaming types.
- Graceful shutdown after stop signals.
- Proxies rewriting paths, forwarded headers, or authentication.
- Network policies permitting scrapers while blocking other clients.

Even local `RANDOM_PORT` proves only the server inside the test process. To verify a real ingress, call the URL traversing that ingress. To verify container stop signals, run stop procedures in a suitable lab environment.

For large payloads or streams, enforce time bounds and cancel reads intentionally. A hung test that never finishes is not proof a stream is handled correctly.

## 13. Managing suite stability

### 13.1. Use random ports when fixed ports are not required

Avoid tests fighting over port `8080` during parallel runs. Inject the actual port rather than guessing from profiles or reading a value before runtime assigns the bound port.

### 13.2. Set meaningful timeouts

Distinguish connect timeout, response timeout, and whole-test deadline. An HTTP test without timeouts can stall the suite if a server or dependency hangs.

Do not set timeouts razor-thin against normal CI latency just to make tests look fast. For real performance bounds, measure in an appropriate environment under proper load.

### 13.3. Do not expect test rollback to cover server threads

With a live server, client and server run on different threads; server-side transactions do not participate in the test method's transaction. Manage test data and cleanup explicitly. [Transaction note with live servers](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html)

### 13.4. Isolate state and external sources

Reset mutable fixtures, understand context caching, and prevent parallel tests from mutating the same state. If eventual consistency is needed, poll with a deadline instead of blind long fixed sleeps.

Never call production services to make a local health group test feel “realistic.” Use stubs or managed integration environments aligned with test goals.

## 14. Reuse content assertions at the right scope

Regardless of client choice, a health test typically checks:

- HTTP status matching health state and access policy.
- Suitable media type, avoiding undetected HTML login pages.
- JSON status matching the group.
- Components/details present only when authorized.
- In-group and out-of-group contributors scoped accurately.

For `/actuator/prometheus`, do not assert JSON like the metrics endpoint. Check exposition format, exported names, and labels per the scrape contract. The same client can read both JSON and text, yet assertions must match what the endpoint actually serves.

You do not need full-response snapshots to guard a few stable fields. Semantic assertions withstand non-contract changes and make failures easier to diagnose.

## 15. Common wrong choices

| Choice or conclusion | Problem | How to adjust |
|---|---|---|
| Using MockMvc to claim a separate management port works | No real socket | Add an HTTP smoke test targeting the management port |
| Using WebTestClient and assuming it is end-to-end | May be bound to mock | State clearly how it is bound and whether a server started |
| Forcing reactive in tests for a Servlet app | Test stack differs from production | Keep real stack; use bridge if only wanting the assertion API |
| Binding a fake controller for health | Bypasses Actuator auto-configuration | Load real endpoints and configuration |
| Disabling filters to avoid 401 | Drops security condition under test | Supply matching principals/credentials |
| Sending mock user over a real server | Creates no TCP authentication | Use auth mechanism supported by the test server |
| Using application port instead of management port | Calling the wrong connector | Inject and build URL with the right port |
| Using a live server for every single case | Slow suite without proportional extra evidence | Keep logic matrix in mocks and separate infra smoke tests |
| Mock tests pass so skip ingress smoke test | Out-of-process layers uncovered | Verify deployed URLs for routing/network requirements |

## 16. Hands-on exercise

Pick an Actuator endpoint and write three claims you want to establish:

1. Content and access permissions are correct in the Spring context.
2. The real management connector serves the right path.
3. The network path from monitoring to the deployed environment works.

For each claim:

- Pick the appropriate client and binding mode.
- List what stays real and what uses fixtures.
- Write assertions for status, media type, and contract body fields.
- State what that test still does not prove.

Only implement levels your system actually requires. When migrating a mock test to a live server, re-verify authentication, URLs, timeouts, and data cleanup rather than merely swapping annotations.

## 17. Completion criteria

After this lesson, you should be able to explain and do the following:

- Distinguish server stack from client/assertion API.
- Identify whether `WebTestClient` is bound to a mock or a live server.
- Use `MockMvc` for Servlet and mock `WebTestClient` for WebFlux in the right context.
- Verify a separate management port over real HTTP with dynamic ports.
- Preserve real security chains and distinguish mock principals from network authentication.
- Choose out-of-process smoke tests when requirements involve TLS, proxies, or network policies.
- Keep suites fast while still producing evidence for critical infrastructure layers.

Good tool selection starts from the layer where bugs can occur. When binding, stack, and scope of conclusions are explicit, each Actuator test guards a concrete behavior rather than merely proving a URL returned something in an ill-defined setup.