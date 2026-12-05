# Using @LocalManagementPort when a separate management port is configured

When Spring Boot Actuator runs on a separate management port, integration tests must target that exact port. A request to the business port can return 404 even while the health endpoint works normally on the management server.

`@LocalManagementPort` supplies the management port **allocated when the test runs**. It is especially useful when both business and management ports use value `0` so the operating system picks free ports.

In the **Testing Actuator** chapter, this lesson builds tests using real HTTP, separates the two ports, and verifies both the valid path and unexposed paths. Examples follow Spring Boot 3.5, Java 17, JUnit Jupiter, and a Spring MVC application.

## 1. Distinguish configured port from bound port

| Value | Meaning |
|---|---|
| `server.port` | Configured business port |
| `management.server.port` | Configured management port |
| `local.server.port` | Actually allocated business port |
| `local.management.port` | Actually allocated management port |

If port is configured as `0`, you cannot build a URL calling `localhost:0`. Zero asks the server to choose a free port, not a port for clients to dial.

Two corresponding annotations:

```java
import org.springframework.boot.test.web.server.LocalManagementPort;
import org.springframework.boot.test.web.server.LocalServerPort;
```

`@LocalServerPort` injects the application HTTP port. `@LocalManagementPort` injects the management HTTP port. They are conveniences over the corresponding local properties, not directives to open extra servers. See [LocalServerPort API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/web/server/LocalServerPort.html) and [LocalManagementPort API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/web/server/LocalManagementPort.html).

Do not use annotations to guess desired configuration. First, a management server must actually be started in the test.

## 2. Why use random ports?

Hard-coding 8080 and 8081 can break tests when:

- A developer machine already runs another application.
- Two test suites run in parallel.
- Multiple CI jobs share a host.
- An older process has not released the port yet.

Random ports avoid most conflicts of this kind. The test does not need to know the port number ahead of time; it needs to know the exact port allocated for its context.

Common configuration:

```java
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
        properties = "management.server.port=0")
```

`RANDOM_PORT` sets `server.port=0` for the application server. `management.server.port=0` requests a management server on its own random port. Do not assume both values being `0` means the two servers share a port.

Boot handles `0` as dynamic port allocation; logic can be checked in [ManagementPortType](https://raw.githubusercontent.com/spring-projects/spring-boot/3.5.x/spring-boot-project/spring-boot-actuator-autoconfigure/src/main/java/org/springframework/boot/actuate/autoconfigure/web/server/ManagementPortType.java).

## 3. Choose the right web environment

| Mode | Real HTTP server? | Suitable for this lesson? |
|---|---|---|
| MOCK | Does not open embedded server | Does not prove management port |
| RANDOM_PORT | Yes, uses dynamic port | Yes |
| DEFINED_PORT | Yes, uses configured port | Yes, but prone to conflicts |
| NONE | No web environment | No |

MockMvc is useful for testing request mappings and security in a mock web context. It does not prove two real listeners are bound to two different ports.

To verify port boundaries, use `RANDOM_PORT` and a real HTTP client. Modes are documented in [SpringBootTest.WebEnvironment](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/context/SpringBootTest.WebEnvironment.html).

## 4. Dependencies for the example

In a project using Spring Boot dependency management:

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

If the project already includes these dependencies, do not duplicate them. The minimal example omits Spring Security to focus on port separation. In projects with security, keep real policies and send valid credentials; do not drop filters just to get 200.

Tests use `TestRestTemplate` and Jackson `JsonNode` to check JSON field by field rather than comparing entire responses as raw strings.

## 5. Self-contained integration test

The example below declares a minimal application right inside the test:

- Business API `/api/ping`.
- An always-`UP` `HealthIndicator` for testing.
- Health exposed on the management server.
- Management base path `/manage`.
- Both listeners bound to loopback with dynamic ports.

Place this class in the project's test sources:

```java
package com.example.operations;

import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.fasterxml.jackson.databind.JsonNode;
import java.net.URI;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.test.web.server.LocalManagementPort;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootTest(
        classes = SplitManagementPortTest.TestApplication.class,
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
        properties = {
                "server.address=127.0.0.1",
                "server.servlet.context-path=",
                "management.server.port=0",
                "management.server.address=127.0.0.1",
                "management.server.base-path=",
                "management.endpoints.web.base-path=/manage",
                "management.endpoints.web.exposure.include=health",
                "management.health.defaults.enabled=false"
        })
class SplitManagementPortTest {

    @LocalServerPort
    private int applicationPort;

    @LocalManagementPort
    private int managementPort;

    private final TestRestTemplate client = new TestRestTemplate();

    @Test
    void allocatesTwoDifferentRuntimePorts() {
        assertAll(
                () -> assertTrue(applicationPort > 0),
                () -> assertTrue(managementPort > 0),
                () -> assertNotEquals(applicationPort, managementPort)
        );
    }

    @Test
    void servesBusinessApiOnApplicationPort() {
        ResponseEntity<JsonNode> response = client.getForEntity(
                uri(applicationPort, "/api/ping"),
                JsonNode.class);

        assertEquals(HttpStatus.OK, response.getStatusCode());
        assertNotNull(response.getBody());
        assertEquals("pong",
                response.getBody().path("message").asText());
    }

    @Test
    void servesHealthOnManagementPort() {
        ResponseEntity<JsonNode> response = client.getForEntity(
                uri(managementPort, "/manage/health"),
                JsonNode.class);

        assertEquals(HttpStatus.OK, response.getStatusCode());
        assertNotNull(response.getBody());
        assertEquals("UP",
                response.getBody().path("status").asText());
    }

    @Test
    void doesNotServeManagementHealthOnApplicationPort() {
        ResponseEntity<String> response = client.getForEntity(
                uri(applicationPort, "/manage/health"),
                String.class);

        assertEquals(HttpStatus.NOT_FOUND, response.getStatusCode());
    }

    @Test
    void doesNotExposeEnvOnManagementPort() {
        ResponseEntity<String> response = client.getForEntity(
                uri(managementPort, "/manage/env"),
                String.class);

        assertEquals(HttpStatus.NOT_FOUND, response.getStatusCode());
    }

    private static URI uri(int port, String path) {
        return URI.create("http://127.0.0.1:" + port + path);
    }

    @Configuration(proxyBeanMethods = false)
    @EnableAutoConfiguration
    @Import(PingController.class)
    static class TestApplication {

        @Bean
        HealthIndicator sampleHealthIndicator() {
            return () -> Health.up().build();
        }
    }

    @RestController
    static class PingController {

        @GetMapping("/api/ping")
        Map<String, String> ping() {
            return Map.of("message", "pong");
        }
    }
}
```

### Intentional choices

The test specifies `classes` explicitly so it does not accidentally discover another main configuration in the repository. Minimal configuration avoids component-scanning the whole business application.

`management.health.defaults.enabled=false` removes auto-configured health indicators unneeded for this port-separation check. The sample indicator provides a controllable status source. This is not a test evaluating production dependency health.

`TestRestTemplate` in the example is instantiated directly and every request uses an absolute URI. It does not rely on an implicit root URI pointing at the business port.

The 404 assertions apply to this fixture without security or custom colliding mappings. In a real application, adjust according to project security and routing contracts.

## 6. Properly reading the evidence each test provides

| Test | What is proven |
|---|---|
| allocatesTwoDifferentRuntimePorts | Both runtime ports are valid and distinct |
| servesBusinessApiOnApplicationPort | Business API is truly reachable on the application port |
| servesHealthOnManagementPort | Right port, base path, and endpoint return expected health |
| doesNotServeManagementHealthOnApplicationPort | Management health path is not accidentally exposed on business port in fixture |
| doesNotExposeEnvOnManagementPort | Separate management port still honors chosen exposure |

Asserting `managementPort > 0` alone is insufficient: having a listener does not prove the right endpoint works.

Asserting health returns 200 alone is also insufficient: the request could be hitting the application port if the URL was built wrong.

Combining port assertions and two-sided requests catches more real configuration errors.

## 7. Avoiding the relative URL trap

With an auto-configured `TestRestTemplate` injected by Spring Boot, relative requests generally target the test's application server:

```java
client.getForEntity("/manage/health", String.class);
```

Do not assume that because the path contains `/manage`, the client picks `managementPort`. Path and port are two independent pieces.

When calling the management server, be explicit:

```java
URI healthUri = URI.create(
        "http://127.0.0.1:" + managementPort + "/manage/health");

ResponseEntity<String> response =
        client.getForEntity(healthUri, String.class);
```

If you want a separate client with a management base URL, construct it only after the port has been injected. Do not initialize a base URL field from `managementPort` at test object instantiation time, because the `int` field may still be `0` then.

`TestRestTemplate` returns `ResponseEntity` for 4xx/5xx errors instead of throwing exceptions by default, making it suitable for testing unexposed paths. See [TestRestTemplate API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/web/client/TestRestTemplate.html).

## 8. Do not read the runtime port too early

`local.management.port` is meaningful only after the server starts and publishes its bound port.

Places you should not rely on it:

- Static initializers.
- Field values computed prior to injection.
- Production beans needing construction before the management server starts.
- Constructors/helpers running outside the test lifecycle before port injection.
- Configuration files expecting to know the random port ahead of time.

In standard test instances, use a `@LocalManagementPort` field and read it inside `@Test` or a post-injection setup step like `@BeforeEach`.

Do not solve ports by opening a `ServerSocket` to probe a free port, closing it, and hard-coding that number. Another process can claim the port between those two steps. Let the server bind port `0` itself and read the actual port.

## 9. Right port, yet the path can still be wrong

Management URLs consist of several parts:

```text
scheme + host + managementPort
       + management server base path
       + actuator web base path
       + endpoint mapping
```

Example:

```yaml
management:
  server:
    port: 0
    base-path: /ops
  endpoints:
    web:
      base-path: /manage
```

Without other custom mappings:

```text
http://127.0.0.1:<managementPort>/ops/manage/health
```

Do not swap only the port and keep an old path when configuration changed.

When the management server is separate, path composition uses `management.server.base-path` rather than prepending the API's servlet context path. When Actuator shares a port, context-path rules differ. See [Spring Boot: Management endpoint paths](https://docs.spring.io/spring-boot/3.5/reference/actuator/monitoring.html).

If HTTPS is used, the URI must use `https` and the client must trust the fixture's certificate. The annotation supplies a port number; it does not configure TLS, hostnames, or client authentication.

## 10. Testing the real application after the minimal fixture

The fixture above teaches the port-separation mechanism. For a real project, add tests using the application's main configuration:

```java
@SpringBootTest(
        classes = OrdersApplication.class,
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
        properties = "management.server.port=0")
```

`OrdersApplication` is your project's real class, not a class provided by this lesson.

In such tests:

- Use a test profile with controllable dependencies.
- Keep base paths and security matching what needs protection.
- Inject runtime ports.
- Send properly authorized identities when endpoints require authentication.
- Test unauthorized paths with different identities.
- Do not disable all health indicators when the goal is testing real health groups.

Do not replace all configuration with a fixture and claim it proves production security is right. Conversely, do not let basic port-separation tests depend on an unstable external service when irrelevant to the goal.

## 11. A separate management port does not replace security tests

An endpoint on a separate port can still be reached from external networks if bind addresses and firewalls permit it. Local tests verify behavior only within the test environment.

To test security, build a separate matrix:

| Identity | Public health | Protected management endpoint |
|---|---|---|
| Anonymous | Per policy | Rejected per policy |
| Reader | Per policy | Reads only granted items |
| Admin role | Per policy | Acts within granted scope |

All matrix requests must still use `managementPort` when endpoints live there. If a test returns 401 because it hit the right port without credentials, supply the test identity per goal rather than changing expected to 404.

Likewise, 404 on the business port does not prove production networks blocked the management port. Also verify listeners, routes, firewalls, or network policies in the deployment environment.

## 12. Cases without a separate management server

Configurations to distinguish:

| Configuration | Behavior to check |
|---|---|
| `management.server.port` unset | Actuator typically shares the application port |
| Positive separate management port | Dedicated management listener |
| `management.server.port=0` | Management listener chooses a dynamic port |
| `management.server.port=-1` | HTTP management disabled |
| Endpoint not exposed | Listener may exist, yet endpoint URL is unavailable |

Do not assert `applicationPort != managementPort` in a test intentionally sharing ports. Do not require injecting a valid management port when the goal is disabling HTTP management.

In tests covering multiple configurations, use distinct contexts for distinct setups. Do not modify port properties between methods expecting an already-started server to switch ports.

## 13. Context caching, parallel execution, and cleanup

Spring Test can reuse contexts when configurations are compatible. Therefore:

- Do not require every test method to get a brand-new port.
- Do not depend on a specific port number.
- Do not call the shutdown endpoint inside a suite just to clean up listeners.
- Do not add `@DirtiesContext` to every method if tests only perform GETs without mutating state.
- Let the test framework lifecycle close contexts via its managed mechanism.

Random ports reduce listener collisions, yet do not eliminate database, file, queue, or shared-state conflicts. If integration tests hit mutating APIs, provide dedicated cleanup.

HTTP client and server run on different threads. Transactions on test methods do not guarantee rolling back transactions opened by the server handling requests. This is a key limitation of live-server tests. See [Testing Spring Boot Applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html).

## 14. Diagnosing test failures

| Symptom | What to check |
|---|---|
| Cannot resolve `local.management.port` | Is there a real server, Actuator present, management disabled? |
| `managementPort` is 0 in helper | Did the helper run before injection? |
| Both ports are identical | Does configuration actually separate servers? |
| Connection refused | Wrong port, address, scheme, or context not ready |
| Health returns 404 | Path, exposure, access, or calling the business port |
| Health returns 503 | Actual health is DOWN; not necessarily wrong port |
| Returns 401/403 | Security or credentials |
| Fixed-port tests fail intermittently | Listener conflict; use dynamic ports |
| API works yet management health fails | Two listeners may have separate issues |
| JSON body null/unexpected | Check status, Content-Type, and raw body first |
| Passes alone, fails in suite | Context selection, shared state, or external resources |

Do not conclude “Actuator isn't running” simply because a request to the wrong port returned 404.

When diagnosing, log actual URLs and statuses, never printing `Authorization` headers or secrets in test output.

## 15. Running the exercise and scope of conclusions

Example with Maven wrapper on Windows:

```powershell
.\mvnw.cmd "-Dtest=SplitManagementPortTest" test
```

This is a run instruction for a project containing the example code, not a report that the lesson executed tests.

Once passing, the valid conclusion is: under the chosen context and config, both servers received distinct ports, API and health endpoints worked on the tested URLs, and negative paths matched the fixture contract.

You cannot yet conclude anything about production certificates, ingress, real user permissions, or untested endpoints. Tie every conclusion to tested conditions.

## 16. Hands-on exercise

1. Run the fixture and note both actual port numbers.
2. Re-run and verify the test does not rely on keeping fixed port numbers.
3. Intentionally construct the health URI with `applicationPort` and watch the test catch the bug.
4. Change actuator base path from `/manage` to `/operations` and update the URL properly.
5. Add management server base path `/ops` and check path concatenation.
6. Expose only `health` and confirm `env` is not served.
7. Write another test using your project's main configuration and proper credentials.
8. List checks still required in the deployment environment.

Be able to explain:

- Why can't you call `localhost:0`?
- Why doesn't `@LocalServerPort` replace `@LocalManagementPort` when ports are split?
- Why doesn't `MOCK` prove two listeners exist?
- Why can a relative request URL hit the wrong port?
- Why does 503 differ from 404 when diagnosing health?
- Why don't random ports eliminate all resource conflicts?
- Why can context caching keep the same port across multiple methods?

`@LocalManagementPort` keeps tests targeting the actual port assigned to the management server. Pairing it with explicit URLs, a live server, and two-sided assertions reliably guards Spring Boot Actuator port-separation configuration.