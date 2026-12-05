# Testing Config Client with a Real Server or Mock HTTP

Config Client typically loads configuration during Spring Boot startup. Therefore, a test that only calls a service method after the context is already running is not enough to prove the application can connect to Config Server, request the right application/profile/label, and bind remote properties. Both the HTTP protocol used by Config Client and the final result in the Spring Environment and configuration beans must be tested.

There are two complementary testing approaches:

- **Mock HTTP:** use WireMock or MockWebServer to return responses following the Config Server protocol. This approach is fast, deterministic, and suitable for testing request paths, responses, network errors, and edge cases.
- **Real Config Server:** run a test Config Server with a repository fixture. This approach verifies end-to-end integration with the backend and actual `EnvironmentRepository` behavior.

Testing should be layered: property binding, Config Data import, HTTP contract, server/repository integration, and post-deployment smoke tests. Whether using a real or mock server, the ultimate criterion is that the application receives the right configuration for the requested context and handles errors according to the defined policy.

## 1. Testing Architecture

When an application starts with the Config Data API, Config Client reads the `configserver:...` location, sends an HTTP request to Config Server, and converts the property sources in the response into the Spring Environment.

~~~mermaid
flowchart TD
    T[Test] --> A[Start Config Client]
    A --> B[spring.config.import]
    B --> C{Config Server target}
    C -->|Mock HTTP| W[WireMock / MockWebServer]
    C -->|Real integration| S[Config Server test instance]
    S --> R[Test repository]
    W --> J[Environment JSON]
    R --> J
    J --> E[Spring Environment]
    E --> P[ConfigurationProperties binding]
    P --> V[Assertions]
~~~

Layers to verify:

| Layer | What to Verify |
|---|---|
| Config Data | Import location is processed properly during bootstrap |
| HTTP request | URL, application, profile, label, headers, and authentication |
| Environment response | JSON contains properly structured metadata and propertySources |
| Property source | Remote keys appear with the expected precedence order |
| Binding | ConfigurationProperties/Value receive the right types and values |
| Error handling | 404, 401/403, 5xx, timeouts, and invalid responses |
| Refresh | Client reloads configuration and refresh-capable beans receive new values |

## 2. Preparing Testing Dependencies

A Config Client using Maven typically has these dependencies:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-config</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.wiremock</groupId>
        <artifactId>wiremock</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Manage Spring Boot and Spring Cloud versions using a compatible BOM. Choose a WireMock version compatible with the project's Java version and build policies. If using OkHttp MockWebServer instead of WireMock, add the corresponding test dependency; there is no need to install both libraries unless required.

For testing a real Config Server, the test module also needs the Config Server starter and an appropriate backend fixture. For example, you can run the server on a random port with a native test repository or a temporary Git repository created inside the test directory.

## 3. Creating a Property Class to Verify Results

Do not merely confirm Config Client receives HTTP 200. Bind properties into a bean the same way the real application uses them:

~~~java
import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "orders")
public class OrderProperties {

    private Duration timeout;
    private int maxItems;

    public Duration getTimeout() {
        return timeout;
    }

    public void setTimeout(Duration timeout) {
        this.timeout = timeout;
    }

    public int getMaxItems() {
        return maxItems;
    }

    public void setMaxItems(int maxItems) {
        this.maxItems = maxItems;
    }
}
~~~

Register the properties in the application:

~~~java
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.EnableConfigurationProperties;

@SpringBootApplication
@EnableConfigurationProperties(OrderProperties.class)
public class OrdersClientApplication {
}
~~~

In the test, assert directly against the bound bean:

~~~java
assertThat(properties.getTimeout()).isEqualTo(Duration.ofSeconds(3));
assertThat(properties.getMaxItems()).isEqualTo(100);
~~~

Verifying binding catches type mismatches, key typos, and missing required properties. If the application uses validation, test both valid values and out-of-range values.

## 4. Simulating Config Server with WireMock

Config Server returns the Environment as JSON. The response typically includes metadata and a `propertySources` list; each property source contains a source name and a key/value map.

Example condensed response:

~~~json
{
  "name": "orders-service",
  "profiles": ["prod"],
  "label": "release-2026.11",
  "version": "test-commit-001",
  "state": null,
  "propertySources": [
    {
      "name": "mock:orders-service-prod",
      "source": {
        "orders.timeout": "3s",
        "orders.max-items": 100
      }
    }
  ]
}
~~~

Config Client requests an endpoint of the form:

~~~text
/{application}/{profile}/{label}
~~~

For example, with application `orders-service`, profile `prod`, and label `release-2026.11`:

~~~text
/orders-service/prod/release-2026.11
~~~

Paths and request details should be verified against the release train in use, especially if a context path, prefix, discovery-first lookup, or multi-label configuration is involved.

### 4.1. Example Test Using WireMock

The example below boots the client using `SpringApplicationBuilder` after WireMock is ready. This allows setting `spring.config.import` before Config Data is loaded:

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.springframework.boot.WebApplicationType;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.context.ConfigurableApplicationContext;

import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.wireMockConfig;

class ConfigClientWireMockTest {

    private static WireMockServer configServer;

    @BeforeAll
    static void startConfigServer() {
        configServer = new WireMockServer(wireMockConfig().dynamicPort());
        configServer.start();

        configServer.stubFor(get(urlPathEqualTo(
                "/orders-service/prod/release-2026.11"))
            .willReturn(aResponse()
                .withHeader("Content-Type", "application/json")
                .withBody("""
                    {
                      "name": "orders-service",
                      "profiles": ["prod"],
                      "label": "release-2026.11",
                      "version": "test-commit-001",
                      "state": null,
                      "propertySources": [{
                        "name": "mock:orders-service-prod",
                        "source": {
                          "orders.timeout": "3s",
                          "orders.max-items": 100
                        }
                      }]
                    }
                    """)));
    }

    @AfterAll
    static void stopConfigServer() {
        if (configServer != null) {
            configServer.stop();
        }
    }

    @Test
    void loadsRemotePropertiesIntoSpringEnvironment() {
        String importLocation =
                "configserver:http://localhost:" + configServer.port();

        try (ConfigurableApplicationContext context =
                new SpringApplicationBuilder(OrdersClientApplication.class)
                    .web(WebApplicationType.NONE)
                    .properties(
                        "spring.config.import=" + importLocation,
                        "spring.application.name=orders-service",
                        "spring.profiles.active=prod",
                        "spring.cloud.config.label=release-2026.11")
                    .run()) {

            OrderProperties properties =
                    context.getBean(OrderProperties.class);

            assertThat(properties.getTimeout())
                    .isEqualTo(Duration.ofSeconds(3));
            assertThat(properties.getMaxItems()).isEqualTo(100);
        }

        configServer.verify(getRequestedFor(urlPathEqualTo(
                "/orders-service/prod/release-2026.11")));
    }
}
~~~

This example illustrates programmatically building a test context; add imports, logging configuration, and dependencies suitable for your project. Some Config Client versions may append query parameters or call auxiliary endpoints; in those cases, verify requests with a path matcher and inspect actual requests recorded by WireMock.

Crucially, WireMock must be running before `SpringApplication` starts, because Config Data import is processed while preparing the Environment. If using a fixed port, ensure there are no port conflicts and the server starts before the test context is created.

## 5. Using MockWebServer Instead of WireMock

MockWebServer is a good fit if the project already uses OkHttp or you prefer a simple API for enqueuing responses:

~~~java
MockWebServer server = new MockWebServer();
server.start();

server.enqueue(new MockResponse()
        .addHeader("Content-Type", "application/json")
        .setBody(environmentJson));

String importLocation =
        "configserver:" + server.url("/");

try (ConfigurableApplicationContext context =
        new SpringApplicationBuilder(OrdersClientApplication.class)
            .web(WebApplicationType.NONE)
            .properties(
                "spring.config.import=" + importLocation,
                "spring.application.name=orders-service",
                "spring.profiles.active=prod",
                "spring.cloud.config.label=release-2026.11")
            .run()) {

    OrderProperties properties = context.getBean(OrderProperties.class);
    assertThat(properties.getMaxItems()).isEqualTo(100);

    RecordedRequest request = server.takeRequest();
    assertThat(request.getPath())
            .contains("/orders-service/prod/release-2026.11");
} finally {
    server.shutdown();
}
~~~

This is an illustrative snippet; declare `environmentJson`, import the MockWebServer classes, and ensure the server starts before the client. For retried or multiple requests, enqueue enough responses in order and read each `RecordedRequest` so tests do not depend on non-deterministic ordering.

Do not use HTTP mocks to test Config Server's internal algorithms. Mocks only confirm the client handles the HTTP contract properly; Config Server reading Git/JDBC/Vault must be verified with separate integration tests.

## 6. Verifying Application, Profile, and Label

A common bug is a client starting up while requesting the wrong context. Create separate test cases for:

| Property | Test Value | What to Verify |
|---|---|---|
| spring.application.name | orders-service | Request uses the right application |
| spring.profiles.active | prod | Request sends the right profile |
| spring.cloud.config.label | release-2026.11 | Request selects the right label |
| spring.config.import | configserver URL | Client connects to the right base URL |
| search path or application config name | Per deployment | Server returns the right property sources |

With multiple profiles, verify both the profile string sent by the client and the response returned by the server. For labels with slashes, branches, or special characters, test URL encoding and how any reverse proxy forwards the path.

You can create a WireMock stub per context:

~~~java
configServer.stubFor(get(urlPathEqualTo(
        "/orders-service/staging/release-2026.11"))
    .willReturn(okJson(stagingEnvironmentJson)));

configServer.stubFor(get(urlPathEqualTo(
        "/orders-service/prod/release-2026.11"))
    .willReturn(okJson(productionEnvironmentJson)));
~~~

Then launch two client contexts with different profiles and assert bound values. Ensure each test has independent configuration without letting system properties or the Spring context cache leak profiles from an earlier test.

## 7. Verifying Property Sources and Precedence

Config Client can receive properties from multiple sources: local `application.yml`, Config Server, profile-specific files, environment variables, and command-line arguments. A good test needs to specify which source is expected to win.

For example, mock Config Server returning:

~~~json
{
  "name": "orders-service",
  "profiles": ["prod"],
  "label": "release-2026.11",
  "version": "test-commit-002",
  "propertySources": [{
    "name": "mock:remote",
    "source": {
      "orders.max-items": 100,
      "orders.timeout": "3s"
    }
  }]
}
~~~

In the test, you might set a local default:

~~~yaml
orders:
  max-items: 50
~~~

Then boot with Config Data import and inspect the effective value:

~~~java
assertThat(context.getEnvironment()
        .getProperty("orders.max-items", Integer.class))
        .isEqualTo(100);
~~~

The expected value depends on the property source ordering of Config Data imports and local sources in the Spring Boot/Spring Cloud version in use. Verify this with tests rather than assuming remote always beats local across every import declaration style.

When diagnostics are needed, check property source names and origins without printing secrets:

~~~java
import org.springframework.core.env.PropertySource;

assertThat(context.getEnvironment().getPropertySources())
        .anySatisfy(source ->
                assertThat(source.getName()).contains("configserver"));
~~~

This example uses AssertJ to iterate over `PropertySource` entries. Never dump all property sources into test reports because responses may contain decrypted credentials.

## 8. Verifying Required Configuration and Validation

Client tests should confirm that the application refuses to start when a required property is missing or a value is out of range:

~~~java
import java.time.Duration;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@ConfigurationProperties(prefix = "orders")
@Validated
public class OrderProperties {

    @NotNull
    private Duration timeout;

    @Min(1)
    private int maxItems;

    // getters and setters
}
~~~

The example uses Jakarta Bean Validation for Spring Boot 3; for Spring Boot 2 applications, use the corresponding `javax.validation` package.

Cases to test:

- Required key missing from the response.
- Malformed Duration value.
- Count equal to 0 or negative.
- Value exceeding business bounds.
- Both legacy and new keys present simultaneously with conflicting values.
- Property from a local file accidentally shadowing a remote value.

Validation should run at startup so configuration errors are caught before serving traffic. Tests should assert the appropriate exception type or failure condition, while avoiding coupling to the full stack trace text.

## 9. Testing Against a Real Config Server

Mock HTTP does not test Git cloning, JDBC queries, search paths, or how Config Server merges property sources. For end-to-end verification, run a real Config Server in tests with a reproducible repository fixture.

One test pattern:

1. Create a temporary configuration repository with `application.yml`, `orders-service.yml`, and `orders-service-prod.yml`.
2. Write non-sensitive properties with easily distinguishable values into each file.
3. Start Config Server on a random port with the Git URI pointing to the fixture repository.
4. Wait for the server to be ready and check the health endpoint.
5. Start Config Client with `spring.config.import` pointing to the real server.
6. Assert the Environment, property sources, binding, and precedence values.
7. Modify the fixture repository, fetch/refresh per the backend mechanism, and verify the new label/commit.
8. Close client/server and delete temporary resources in `finally`/cleanup.

With a Git backend, you can create a local Git repository in the test directory using JGit or a fixture script managed by the test harness. Do not depend on public Internet repositories in regular tests; external network calls make tests slow and flaky.

Example launching server and client programmatically:

~~~java
try (ConfigurableApplicationContext server =
        new SpringApplicationBuilder(ConfigServerTestApplication.class)
            .web(WebApplicationType.SERVLET)
            .properties(
                "server.port=0",
                "spring.cloud.config.server.git.uri=" + repositoryUri,
                "spring.cloud.config.server.git.clone-on-start=true")
            .run()) {

    int port = server.getEnvironment()
            .getProperty("local.server.port", Integer.class);

    try (ConfigurableApplicationContext client =
            new SpringApplicationBuilder(OrdersClientApplication.class)
                .web(WebApplicationType.NONE)
                .properties(
                    "spring.config.import=configserver:http://localhost:" + port,
                    "spring.application.name=orders-service",
                    "spring.profiles.active=prod",
                    "spring.cloud.config.label=test-ref")
                .run()) {

        OrderProperties properties =
                client.getBean(OrderProperties.class);
        assertThat(properties.getMaxItems()).isEqualTo(100);
    }
}
~~~

This is a skeleton that must be wired with a Config Server test application annotated with `@EnableConfigServer`, an initialized/committed Git fixture, and the matching dependencies. Random ports prevent conflicts across parallel tests. Ensure you retrieve the actual port published by the web server after startup; if your version or web server does not expose the port in the Environment under that key, retrieve it from `WebServerApplicationContext`.

## 10. Testing Mandatory and Optional Config Data Imports

With a mandatory import:

~~~yaml
spring:
  config:
    import: "configserver:http://localhost:8888"
~~~

If Config Server is unreachable or cannot load required configuration, the application typically fails at startup. Tests should verify startup failure when the server is down or returns an error.

With an optional import:

~~~yaml
spring:
  config:
    import: "optional:configserver:http://localhost:8888"
~~~

The application can continue starting when Config Server is unavailable, provided required properties still have safe values from another source. Tests for optional imports should verify:

- The context starts when the server is absent.
- Fallback properties hold expected values.
- No production secrets or endpoints are replaced by weak defaults.
- Logs/metrics record that Config Server was unreachable.

Do not use `optional:` to mask missing database passwords, signing keys, or mandatory security settings. Tests must reflect the application's actual startup policy.

## 11. Testing HTTP and Connection Errors

Create stubs for common failure modes:

| Scenario | Mock Response | Expectation to Verify |
|---|---|---|
| Application/profile does not exist | 404 or empty Environment per server contract | Client handles according to configured policy |
| Missing/invalid authentication | 401 | Controlled startup/refresh failure |
| Insufficient permissions | 403 | No infinite retries; clear permission error logged |
| Backend error | 500/503 | Retry/timeout/fail-fast as configured |
| Network timeout | No response returned | Client stops or falls back per import policy |
| Malformed JSON | Invalid body | Client reports a clear parse error |
| Missing required property | 200 but source lacks key | Binding/validation fails |
| Non-existent label | 404 or backend-defined response | Client does not silently fall back to the wrong label |

Example WireMock returning 503:

~~~java
configServer.stubFor(get(urlPathEqualTo(
        "/orders-service/prod/release-2026.11"))
    .willReturn(aResponse().withStatus(503)));
~~~

For timeouts, use delayed responses or stop the mock server after the client is created. Keep timeouts short in tests so the suite does not drag on. If testing retries, verify request counts and retry intervals as configured rather than sleeping for long arbitrary durations.

## 12. Testing Authentication and TLS

If Config Server is protected with Basic Authentication or OAuth2, mock HTTP tests can verify that the client sends the expected header:

~~~java
configServer.verify(getRequestedFor(urlPathEqualTo(
        "/orders-service/prod/release-2026.11"))
    .withHeader("Authorization", matching("Basic .+")));
~~~

Do not log actual Authorization header values in test output. Use test-only dummy credentials and never reuse production secrets.

For TLS, there should be at least one integration test confirming the truststore/certificate is configured properly. Do not disable certificate validation in tests and treat that as having tested TLS. Use dedicated test certificates and a truststore fixture, while checking hostname/SAN validation.

If using mutual TLS, verify both the client certificate and server trust chain. Manage dedicated test certificate fixtures with clear expiration dates and never use production private keys.

## 13. Testing Refresh After Configuration Changes

Config Client can refresh the Environment via Spring Cloud Context's refresh mechanism. If the application exposes Actuator refresh, expose it only on management networks and test the endpoint with POST.

Example bean that needs updating marked with refresh scope:

~~~java
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.stereotype.Component;

@Component
@RefreshScope
public class OrderPolicy {

    private final OrderProperties properties;

    public OrderPolicy(OrderProperties properties) {
        this.properties = properties;
    }

    public int maxItems() {
        return properties.getMaxItems();
    }
}
~~~

A refresh test should:

1. Have the mock or real Config Server return `max-items = 100`.
2. Start Config Client and verify the bean reads `100`.
3. Change the server response to return `max-items = 150`.
4. Send a refresh request or invoke `ContextRefresher` the way the application operates.
5. Verify the Environment and refresh-scoped bean read `150`.
6. Verify singleton beans that copied the old value do not change automatically.

The refresh endpoint does not automatically guarantee every bean is recreated. Tests must verify the right bean types and actual consumers; across multiple instances, testing Bus refresh is a separate integration test.

In this example, `OrderProperties` must be a bean rebound by Spring Cloud Context when the Environment changes, or itself be in refresh scope. If `OrderProperties` is an ordinary object that is not rebound, recreating `OrderPolicy` alone can still hold a reference to stale data. Verify the lifecycle of both configuration beans and consuming beans.

## 14. Testing Retries and Timeouts

Config Server may be temporarily unavailable when the client starts or refreshes. If the system configures retries, test the retry properties used in the specific Spring Cloud version, such as max attempts, initial interval, and multiplier.

Avoid testing by waiting tens of real seconds if an appropriate clock or test harness can be used. Configure small timeouts, controlled responses, and verify request counts. Also test both the case where the server recovers before retries are exhausted and the case where retries are exhausted while the server still fails.

Retries cannot fix a 401/403 caused by a wrong policy or a 404 caused by a non-existent label. Classify errors before configuring retries to avoid generating unnecessary load on Config Server.

## 15. Testing Multiple Configuration Sources

When Config Client combines local files, Config Server, and Vault, test each source individually as well as combined:

- Config Server serves non-sensitive keys by application/profile/label.
- Vault serves secrets through a separate Config Data location.
- Local files provide sensible defaults for developers.
- Environment variables or command-line arguments override according to deployment policy.

Do not put real secrets into WireMock fixtures, Git fixtures, or test reports. Use dummy values and verify property sources via metadata rather than printing plaintext.

If the same key exists in multiple sources, write tests that make the authoritative source explicit. A change in import ordering can alter the winning value even when every server returns HTTP 200.

## 16. Test Isolation and Suite Stability

Config Client tests are susceptible to shared state issues:

- WireMock server or MockWebServer left running after a test.
- System properties left behind from an earlier run.
- Spring TestContext cache reusing a context with an old Config Server URL.
- Fixed port occupied by another test.
- Multiple tests sharing stubs and request journals.
- Repository fixture modified by tests running in parallel.

To keep the suite stable:

1. Use dynamic random ports and start the server before the client context is created.
2. Close Spring contexts and mock servers in `finally` or lifecycle callbacks.
3. Avoid global system properties if tests may run in parallel; if unavoidable, save and restore prior values.
4. Isolate stubs by path or scenario per test.
5. Use separate repository fixtures or synchronize access if tests mutate shared state.
6. Do not rely on the Internet or public Git remotes in regular tests.
7. Set finite timeouts so the suite does not hang when a mock/server drops.

## 17. Layering Tests in CI/CD

| Test Type | Dependencies | Objective | When to Run |
|---|---|---|---|
| Property binding unit test | No server needed | Data types, validation, and defaults | Every build |
| Config Client + mock HTTP | WireMock/MockWebServer | URLs, payloads, HTTP errors, and bootstrap | Every pull request |
| Config Server integration | Config Server and repository fixture | Git/JDBC/backend, profile, label, and precedence | Pull request or integration pipeline |
| Refresh integration | Config Client, mock/server, and Actuator/ContextRefresher | Environment/bean updates after changes | Integration pipeline |
| Deployment smoke test | Target environment Config Server | TLS, auth, network, and real config release | Post-deploy |

Frequent tests should be deterministic and avoid shared infrastructure dependencies. Live environment tests should use non-sensitive data, clear timeouts, and cleanup to avoid leaving behind test repositories or secret fixtures.

## 18. Common Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Mock server receives no requests | Import location not set before Config Data bootstrap or wrong base URL | Start mock before client and supply import when building `SpringApplication` |
| Client requests wrong application | `spring.application.name` or config name differs from expectation | Assert request path and configure the name explicitly |
| Wrong profile | Active profiles overridden by another test context | Set profile in test properties and inspect requests |
| Wrong label | Missing `spring.cloud.config.label` or incorrect URL path encoding | Verify path and response metadata |
| 200 response but property is null | Malformed JSON schema or keys outside `propertySources.source` | Use Environment JSON matching the expected schema |
| Tests pass but production fails | Mocks do not verify TLS, auth, backend, or server repository | Add integration and deployment smoke tests |
| Flaky test suite | Fixed ports, context caching, or shared stubs | Use dynamic ports and explicit cleanup |
| Refresh returns old value | Bean not refresh-scoped or client did not reload sources | Check Environment, refresh mechanism, and proxies |
| Retry tests take too long | Production timeouts/retries too large for tests | Use test-specific timeouts and verify request counts |

## 19. Config Client Testing Checklist

- [ ] Config Data import is provided before the Spring context starts.
- [ ] Correct application, profile, and label are verified in the request.
- [ ] Mock responses follow the Environment JSON contract.
- [ ] Property sources are loaded into the Spring Environment.
- [ ] `ConfigurationProperties` binds the right types and values.
- [ ] Precedence between local and remote sources is verified.
- [ ] Missing keys and validation failures are tested.
- [ ] Mandatory and optional imports are tested.
- [ ] 401, 403, 404, 5xx, timeouts, and malformed JSON are tested.
- [ ] Authentication headers and TLS are tested when used.
- [ ] Refresh and bean lifecycle are tested if the application supports refresh.
- [ ] Integration tests exist with a real Config Server and repository fixture.
- [ ] Mock servers, contexts, and repository fixtures are cleaned up.
- [ ] Tests use no production secrets and do not depend on the Internet.
- [ ] Deployment smoke tests run after release.

Testing Config Client must verify the entire path from Config Data import to bound properties in the application. Mock HTTP enables fast verification of contracts, request contexts, and errors; a real Config Server verifies the backend and Environment construction. Combining both approaches with validation, precedence, refresh, and post-deployment smoke tests catches configuration mismatches before they affect running services.
