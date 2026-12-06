# Testing Actuator endpoints with @SpringBootTest and live web servers

A test invoking `HealthIndicator.health()` directly can verify status-building logic, yet it cannot verify whether the endpoint is exposed, listens on the right port, returns the right HTTP status, or hides sensitive details from callers. To test Actuator's network contract, you must boot the application with an embedded web server and send real HTTP requests.

`@SpringBootTest(webEnvironment = RANDOM_PORT)` fits this test layer. It loads the Spring Boot application configuration and listens on a runtime-assigned port. This lesson uses Spring Boot 3.5, Spring MVC, JUnit Jupiter, AssertJ, and `TestRestTemplate` as its baseline. If using another Spring Boot version, check matching test clients, dependencies, and packages.

## 1. Choose the right test scope

| Test approach | Real listening server? | What it verifies well |
|---|---|---|
| Unit test of indicator or endpoint | No | Business logic, status, and code-generated details. |
| MockMvc with mock web environment | No | Mappings/filters in a configured mock environment. |
| Default `@SpringBootTest` | No embedded server by default | Full context and loaded components. |
| `@SpringBootTest(RANDOM_PORT)` | Yes | Real HTTP, ports, connectors, serialization, and app config. |
| Testing deployed environment | Yes, outside test process | TLS/proxy, discovery, network policy, deployment credentials. |

`RANDOM_PORT` and `DEFINED_PORT` create a real web environment; `MOCK` is the default and opens no embedded server. Spring Boot recommends random ports for tests running a server to avoid fixed-port collisions. [Spring Boot: Testing Applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html).

You do not need a real web server for every logical branch of an indicator. Keep unit tests for detailed logic, then use targeted integration tests to verify the Actuator contract that unit tests cannot reach.

## 2. Define the contract before writing assertions

An endpoint test should specify:

- Which endpoint and whether it is exposed over HTTP.
- Path, base path, main port or management port.
- Anonymous caller or authorized identity.
- HTTP method and expected status.
- Which fields are required, permitted, or forbidden.
- Which dependencies are real vs. controlled by test doubles.
- Whether it mutates shared state or closes the application context.

Example of a narrow contract:

```text
Health group contract contains only a test-managed indicator.
When indicator UP: GET returns 200 and status UP.
When indicator DOWN: GET returns 503 and status DOWN.
Public response contains no components or diagnostic information.
Endpoint is called on the really started management server.
```

This contract tests HTTP integration without requiring an external database to fail on cue. Nor does it prove all production health checks are configured properly; that requires tests covering real contributors and infrastructure.

## 3. Dependencies and preconditions for the example

The Maven example assumes the project uses a compatible Spring Boot parent or BOM:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

Place the test class in a package where Spring Boot can locate the project's `@SpringBootApplication` configuration. If package layout prevents auto-discovery, point `classes` on `@SpringBootTest` to the real application class.

The HTTP examples below assume security policy permits the test caller to read health per contract. If the application requires authentication, send credentials or tokens over HTTP. Do not disable security just to make endpoint assertions pass.

A full context can still initialize databases, migrations, or remote clients even when the test only calls one health group. Prepare appropriate profiles, test doubles, or test containers for dependencies needed at startup. Isolating a health group does not automatically disable all application dependencies.

## 4. Complete example: controllable health group over real HTTP

The test below opens a random application port and a separate random management port. It calls the management port using an absolute URI:

```java
import java.net.URI;
import java.util.concurrent.atomic.AtomicBoolean;

import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.test.web.server.LocalManagementPort;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
        properties = {
                "management.server.port=0",
                "management.endpoints.web.base-path=/actuator",
                "management.endpoints.web.exposure.include=health",
                "management.endpoint.health.group.contract.include=controlledProbe",
                "management.endpoint.health.show-details=never",
                "management.endpoint.health.show-components=never"
        })
@Import(HealthEndpointHttpTest.ProbeConfiguration.class)
@Execution(ExecutionMode.SAME_THREAD)
class HealthEndpointHttpTest {

    @Autowired
    TestRestTemplate http;

    @Autowired
    ControlledProbeHealthIndicator probe;

    @LocalServerPort
    int applicationPort;

    @LocalManagementPort
    int managementPort;

    @BeforeEach
    void prepareProbe() {
        probe.setUp(true);
    }

    @AfterEach
    void restoreProbe() {
        probe.setUp(true);
    }

    @Test
    void usesSeparateRealPorts() {
        assertThat(applicationPort).isPositive();
        assertThat(managementPort).isPositive();
        assertThat(managementPort).isNotEqualTo(applicationPort);
    }

    @Test
    void returnsUpWithoutInternalDetails() {
        ResponseEntity<JsonNode> response = readContractHealth();

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(response.getBody()).isNotNull();
        assertThat(response.getBody().path("status").asText())
                .isEqualTo("UP");
        assertThat(response.getBody().has("components")).isFalse();
    }

    @Test
    void mapsDownTo503WithoutLeakingDiagnostic() {
        probe.setUp(false);

        ResponseEntity<JsonNode> response = readContractHealth();

        assertThat(response.getStatusCode())
                .isEqualTo(HttpStatus.SERVICE_UNAVAILABLE);
        assertThat(response.getBody()).isNotNull();
        assertThat(response.getBody().path("status").asText())
                .isEqualTo("DOWN");
        assertThat(response.getBody().has("components")).isFalse();
        assertThat(response.getBody().toString())
                .doesNotContain("contract-probe-unavailable");
    }

    private ResponseEntity<JsonNode> readContractHealth() {
        URI endpoint = URI.create("http://127.0.0.1:"
                + managementPort + "/actuator/health/contract");
        return http.getForEntity(endpoint, JsonNode.class);
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class ProbeConfiguration {

        @Bean
        ControlledProbeHealthIndicator controlledProbe() {
            return new ControlledProbeHealthIndicator();
        }
    }

    static final class ControlledProbeHealthIndicator
            implements HealthIndicator {

        private final AtomicBoolean up = new AtomicBoolean(true);

        void setUp(boolean value) {
            up.set(value);
        }

        @Override
        public Health health() {
            if (up.get()) {
                return Health.up().build();
            }
            return Health.down()
                    .withDetail("diagnostic", "contract-probe-unavailable")
                    .build();
        }
    }
}
```

### Why is this structure meaningful?

The bean named `controlledProbe` becomes the contributor selected by the `contract` group. The test double controls only dependency status for the test; HTTP, endpoint, group aggregation, and JSON all run through the real application.

By Actuator's default mapping, `DOWN` and `OUT_OF_SERVICE` map to HTTP 503. If the project customized `HttpCodeStatusMapper` or mapping properties, assertions must reflect the project's intended contract. Do not change expectations to 200 merely because JSON contains `DOWN`. [Spring Boot: Health Information](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.health).

A dedicated group keeps HTTP output independent of random state in other contributors. It still does not skip initializing beans outside the group, so test environment configuration must account for the full context.

`AtomicBoolean` lets the test thread update state that HTTP threads can read. It does not automatically make tests safe if multiple tests write this state concurrently. The pattern runs methods in the same class sequentially and resets state before/after each test.

## 5. Choose the right port and URL

### Management sharing application port

If the application uses a shared port and default paths, an auto-configured `TestRestTemplate` can call a relative URL:

```java
ResponseEntity<JsonNode> response =
        http.getForEntity("/actuator/health", JsonNode.class);
```

The client automatically resolves relative paths against the running application server. `TestRestTemplate` is supplied in tests with an embedded server and lets you read 4xx/5xx responses via `ResponseEntity` instead of throwing exceptions by default for those HTTP statuses. [Spring Boot: TestRestTemplate](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/web/client/TestRestTemplate.html).

### Separate management port

When management port differs from the main port, a relative URL does not magically mean “call the management port.” Use the injected port and an absolute URL as shown in the complete example.

`@LocalManagementPort` injects the runtime-allocated management HTTP port. Do not hard-code 9090 or treat `management.server.port=0` as the port to call. Zero asks the OS to assign an available port. [Spring Boot: LocalManagementPort](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/web/server/LocalManagementPort.html).

Other factors must also enter the URL:

- `management.endpoints.web.base-path`.
- Context path or management base path per topology.
- HTTP vs. HTTPS.
- Additional health group paths on the main port, if configured.

A 404 assertion failure may simply mean calling the wrong server. Verify the URL and response before concluding the endpoint is disabled.

## 6. Assertions should test contracts, not over-lock responses

For health, valuable assertions typically include:

- HTTP status matching health state.
- `status` field matching the specified value.
- Unauthorized readers do not receive internal `details` or `components`.
- Authorized callers receive permitted information.
- Health group depends only on designed contributors.

Avoid comparing full JSON as a raw string when the contract does not require fixed field order or every piece of metadata. A valid new contributor or serialization order change can break such tests even when operational behavior is fine.

Conversely, merely asserting the response is non-empty is too weak. The server might return an HTML login page, error page, or fallback handler JSON while the test passes.

When checking content type, remember Actuator may use vendor JSON media types. Do not force every response to match a literal `application/json` string if the application follows a different valid media type contract.

For endpoints like `/actuator/metrics`, meter names inside the application and names normalized by a registry for a backend are not necessarily identical. Assertions must target the exact data layer the endpoint exposes.

## 7. Testing security with credentials sent over HTTP

A real HTTP request executes on the server, typically on a different thread from the test. `@WithMockUser` on a test method does not automatically inject authentication into socket requests sent by `TestRestTemplate`.

If the contract uses HTTP Basic, tests must send Basic credentials, for example:

```java
ResponseEntity<JsonNode> response = http
        .withBasicAuth("test-observer", "test-password")
        .getForEntity(endpoint, JsonNode.class);
```

The account above is illustrative and works only if the test environment provisions a matching account. Do not use production credentials to make this test pass.

With tokens, sessions, or other mechanisms, construct requests using that exact protocol. Test distinct roles separately:

| Identity | Expectation under a protected contract |
|---|---|
| Unauthenticated | Rejected or sees only general health, per policy. |
| Authenticated but insufficient role | Cannot read or modify protected management endpoints. |
| Proper permissions | Can invoke needed operations and receives only granted data. |

Do not use `.isIn(200, 401, 403, 404)` just to avoid test failure. Assert the specific status required by the contract and existing entry point, redirect, or access configuration.

For state-changing operations over POST, PUT, or DELETE, also account for CSRF and lifecycle of mutated data. Do not disable the entire filter chain to avoid handling CSRF and then claim production security was tested.

## 8. Testing exposure and access are distinct goals

An endpoint can be:

- Permitted by Actuator yet not exposed over HTTP.
- Exposed yet blocked by security for a caller.
- Restricted by access policy so the operation is unavailable.
- Available on the management port yet absent on the application port.

Thus, a 404 for an unauthorized caller does not prove the endpoint is unexposed. Security may hide resources or respond before endpoint mapping runs.

To test exposure, use an identity with proper permissions and the right port, then assert the path contract. To test security, keep endpoints exposed per design and vary caller identities.

For different exposure configs, use distinct test classes with explicit property sets. Do not mutate endpoint properties mid-flight inside an already started context expecting auto-configuration and mappings to rebuild immediately.

## 9. Testing readiness in a running application

With probes enabled, you can test the readiness endpoint over real HTTP and update availability via in-app events. The goal is verifying state, health mapping, and HTTP path—not shutting down a shared process.

Suggested steps:

1. Verify initial state satisfies serving conditions.
2. Publish `ReadinessState.REFUSING_TRAFFIC` via `AvailabilityChangeEvent` in the controlled test context.
3. Read the readiness health group via the right port.
4. Assert status and body per chosen mapping.
5. Restore test-owned state afterward.

When waiting on genuine asynchronous updates, use bounded polling with clear failure messages. Avoid long fixed `Thread.sleep` calls masking poorly understood timing.

Changing readiness does not simulate full Pod termination or load balancer draining. Loopback tests also do not prove Kubernetes probes, EndpointSlices, or ingress react properly; deployment-level tests are needed for that scope.

## 10. Metrics and Prometheus need attention to test auto-configuration

Having a `MeterRegistry` in a test does not automatically prove the Prometheus endpoint is present. In Spring Boot 3.5, `@SpringBootTest` suppresses auto-configuring external export registries beyond in-memory compared to normal app runs. When testing export paths, explicitly enable appropriate observability configuration.

Relevant annotation example:

```java
import org.springframework.boot.test.autoconfigure.actuate.observability.AutoConfigureObservability;

@AutoConfigureObservability(metrics = true, tracing = false)
```

This annotation enables metrics reporting configuration in integration tests; behavior in sliced tests differs from full application tests. It does not add the Prometheus dependency or expose the endpoint by itself. [Spring Boot: AutoConfigureObservability](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/autoconfigure/actuate/observability/AutoConfigureObservability.html).

A Prometheus endpoint test may simultaneously require:

- `micrometer-registry-prometheus` dependency.
- Registry enabled in test configuration.
- Endpoint exposed in the selective list.
- HTTP request to the right management port with credentials.
- A registered meter with recorded observations.

Assert that the output contains samples for the checked meter with expected labels and units per contract. Do not merely search for a name in a `HELP` line and conclude samples were exported.

When enabling observability, permit only the exporters targeted by the test. Do not let Datadog or another push registry on the classpath accidentally ship data externally. An endpoint exporting data also does not prove the collector scraped it or the backend stored it.

## 11. Managing external dependencies for full contexts

`@SpringBootTest` runs more of the application than a unit test. Decide clearly which dependencies are part of the goal:

| Goal | Reasonable setup |
|---|---|
| Testing health HTTP mapping and status | Controllable indicator, like the group contract example. |
| Testing indicator logic calling dependency | Unit test or separate client integration test with simulated errors. |
| Testing health against a real database | Isolated test database, such as a managed container. |
| Testing deployment with real network and credentials | Staging environment or authorized system tests. |

Do not randomly point at a shared developer database to assert health `UP`. Whenever that database is busy or under maintenance, HTTP tests fail for reasons outside the tested contract.

If using containers or dynamic mock servers, supply endpoints via appropriate test config and wait for dependency readiness within a bounded deadline. Do not probe a “free port” beforehand and hold that port assuming no other process claims it.

Test doubles must also sit at the right boundary. Replacing the whole endpoint with a mock stops testing Actuator's real aggregation, status mapper, and serialization.

## 12. Shared state, transactions, and context caching

Spring may reuse contexts across tests with compatible configurations. Changes such as log levels, availability states, counters, or test doubles can therefore leak into subsequent tests.

Ways to handle this:

- Reset test-owned state with guaranteed setup/cleanup.
- Use dedicated names or bounded tags for test measurements when isolating data.
- For shared counters, assert increments from a baseline rather than assuming 0.
- Avoid running tests in parallel if they mutate the same stateful bean without isolation.
- Use `@DirtiesContext` only when discarding the context is truly necessary, as rebuilding full applications is expensive.

A critical property of live web environments is that client and server execute on different threads. `@Transactional` on a test does not automatically roll back database transactions committed by server HTTP requests. You need an explicit cleanup strategy if tested endpoints mutate database state. [Spring Boot: Real Web Environment](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html#testing.spring-boot-applications.testing-with-running-server).

Actuator read tests like health rarely mutate business data, whereas admin operations changing loggers, caches, or schedulers still carry state needing lifecycle restoration.

## 13. Do not close a shared context just to test the shutdown endpoint

Calling the shutdown endpoint inside a `@SpringBootTest` can close the very context that test and subsequent tests share. This easily triggers secondary errors in clients, cleanup, injection, or context caching.

If the goal is testing shutdown behavior, write a test with an isolated lifecycle, such as launching a separate application process, exercising HTTP, and managing process termination. Include deadlines, in-flight request tracking, and resource cleanup even when assertions fail.

Do not slip a shutdown call into routine health smoke tests and sleep waiting for the context to vanish. Testing read endpoints and testing process termination belong to separate scopes.

## 14. Diagnosing test failures in order

| Symptom | Check first |
|---|---|
| Test client cannot be injected | Web dependency present, `RANDOM_PORT`, and version-compatible test client? |
| Connection refused | Actual port, right host/scheme; did server start successfully? |
| 404 | Right port, base path, exposure, access, and mapping? |
| 401/403 or redirect | HTTP identity, entry point, permissions, and CSRF. |
| HTML body instead of JSON | Hit login page, error handler, or fallback? |
| Unexpected health DOWN | Which contributors are in the group; which dependency failed? |
| DOWN yet unexpected HTTP code | Did a custom status mapper or mapping property change the contract? |
| Missing Prometheus endpoint | Dependency, test observability auto-config, registry flag, and exposure. |
| Passes alone, fails in suite | Shared state, context cache, parallel tests, or external resources. |
| Test fails to clean server data | HTTP transactions are outside the test thread's transaction. |

On failure, capture enough response and log context to diagnose, without printing full tokens, authorization headers, or sensitive endpoint contents. Informative assertions reduce re-running entire suites just to understand a status code.

## 15. Check your understanding

**Does writing `@SpringBootTest` alone guarantee a real server opens a port?**

No. The default is a mock web environment. You must choose a web environment like `RANDOM_PORT` to start a real server.

**The app has a separate management port. Why might calling a relative URL return 404?**

The client normally resolves against the application port. Use `@LocalManagementPort` and the exact URL for management endpoints.

**Does a controllable health group prove the production database is healthy?**

No. It verifies the integration contract under deliberately controlled states. Checking real dependencies needs its own scope and environment.

**Does placing `@WithMockUser` authenticate a socket request from `TestRestTemplate`?**

No. The request must carry credentials, tokens, or sessions over HTTP per the tested policy.

**Why shouldn't you assert health JSON with a fixed full string?**

Because it can lock down out-of-contract details like field order or extra contributors. Check required parts and fields that must remain hidden.

**Does an HTTP test annotated with `@Transactional` roll back server database changes?**

No. Client and server run on different threads and transactions; use appropriate isolation and data cleanup.

**If the Prometheus endpoint returns data, is the entire metrics pipeline proven?**

Not yet. It proves part of the app's HTTP export path. Scraping, collectors, final labels, and backend storage belong to subsequent stages.

Testing Actuator over a live web environment is valuable when it verifies a concrete contract: right server, right permissions, right status, and right allowed payload. Choosing controlled dependencies and managing test state makes results reflect application config rather than runtime luck.