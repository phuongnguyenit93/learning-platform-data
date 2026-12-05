# Creating a Session on the First Node, Updating on the Second, and Verifying Again

A key integration test for Spring Session is proving that a session created by one application instance can be read and updated by another instance. This test confirms the application genuinely uses a shared session store such as Redis or JDBC rather than accidentally relying on each servlet container's in-memory session or load balancer sticky sessions.

The scenario has three steps: send a request to create a session on node A, send the same session cookie to node B to update an attribute, then send the cookie back to node A to read and verify the new value. If node A reads node B's change, the data has been shared through the repository.

## 1. Test Objective and Preconditions

Suppose a Spring Session application has two independent instances:

- Node A runs on a first random port.
- Node B runs on a second random port.
- Both connect to the same Redis instance or the same JDBC database/schema.
- Both use the same namespace, serializer, timeout, and cookie/header resolver.
- Each node has its own servlet context and `SessionRepositoryFilter`.

The test must prove data passes through the shared repository. Do not allow the two nodes to share the same `HttpSession` object or the same in-memory servlet container.

Flow:

~~~mermaid
sequenceDiagram
    participant T as Integration test
    participant A as Spring node A
    participant R as Shared Redis/JDBC
    participant B as Spring node B

    T->>A: POST /test/session
    A->>R: Create and save session
    R-->>A: Persist session
    A-->>T: Set-Cookie: SESSION=...
    T->>B: POST /test/session/increment + cookie
    B->>R: Load session by ID
    R-->>B: counter = 1
    B->>R: Save counter = 2
    B-->>T: counter = 2
    T->>A: GET /test/session + same cookie
    A->>R: Load session by ID
    R-->>A: counter = 2
    A-->>T: counter = 2
~~~

The decisive requirement is that the second and third requests carry the same session ID. The test must extract the cookie from the first response and resend that exact cookie; do not fabricate a session ID or call the repository directly in place of the HTTP flow.

## 2. Preparing Dependencies and Configuration

The example below uses Spring Boot Servlet, Spring Session Data Redis, Spring Web, and Testcontainers Redis. Required project dependencies:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.session</groupId>
    <artifactId>spring-session-data-redis</artifactId>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers</artifactId>
    <scope>test</scope>
</dependency>
~~~

Spring Boot must auto-configure the Redis connection factory from the container's host and port. When the Spring Session Data Redis dependency is present and the store is configured appropriately, auto-configuration registers the Redis-backed `SessionRepository` and `SessionRepositoryFilter`.

Example properties used by both nodes:

~~~yaml
spring:
  session:
    store-type: redis
    timeout: 10m
    redis:
      namespace: integration-test:sessions
  data:
    redis:
      host: localhost
      port: 6379
~~~

Host and port here are illustrative values. In a Testcontainers test, pass the dynamic host and mapped port when starting each node. Property names may vary by Spring Boot version; use the exact configuration supported by your project's dependencies.

If the application explicitly declares `@EnableRedisHttpSession`, keep that configuration consistent and avoid accidentally creating a second repository/filter. Tests should boot with the same type of configuration the real application uses.

## 3. Creating Session Test Endpoints

The test endpoints should clearly represent three actions: creating a session, updating an existing session, and reading an existing session. Do not call `getSession()` on update/read endpoints, because that method creates a new session if the cookie is missing or invalid.

~~~java
import java.util.Map;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class SessionTestController {

    @PostMapping("/test/session")
    Map<String, Integer> create(HttpServletRequest request) {
        HttpSession session = request.getSession(true);
        session.setAttribute("counter", 1);
        return Map.of("counter", 1);
    }

    @PostMapping("/test/session/increment")
    ResponseEntity<Map<String, Integer>> increment(
            HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session == null) {
            return ResponseEntity.status(HttpStatus.UNAUTHORIZED).build();
        }

        Object value = session.getAttribute("counter");
        if (!(value instanceof Integer counter)) {
            return ResponseEntity.status(HttpStatus.CONFLICT).build();
        }

        int updated = counter + 1;
        session.setAttribute("counter", updated);
        return ResponseEntity.ok(Map.of("counter", updated));
    }

    @GetMapping("/test/session")
    ResponseEntity<Map<String, Integer>> read(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session == null) {
            return ResponseEntity.status(HttpStatus.UNAUTHORIZED).build();
        }

        Object value = session.getAttribute("counter");
        if (!(value instanceof Integer counter)) {
            return ResponseEntity.status(HttpStatus.NOT_FOUND).build();
        }
        return ResponseEntity.ok(Map.of("counter", counter));
    }
}
~~~

These endpoints are for integration testing only and should not be exposed publicly in production. In a real application, business endpoints rely on the same `HttpSession` mechanism illustrated by this controller.

`getSession(true)` creates the session in the first step. The remaining two endpoints use `getSession(false)` to require an existing session. If the request to node B lacks a valid cookie or node B cannot find the session in the repository, the endpoint returns `401` instead of silently creating a new session. This is essential for the test to catch misconfigurations.

## 4. Starting Two Independent Nodes with the Same Redis

Testcontainers can start a shared Redis instance. Then the test starts two separate Spring application contexts, each opening a server on a random port while pointing to the same Redis and namespace.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.WebApplicationType;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.context.WebServerApplicationContext;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.context.annotation.Import;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
class SharedSessionAcrossNodesIT {

    @Container
    static final GenericContainer<?> REDIS =
        new GenericContainer<>(DockerImageName.parse("redis:7-alpine"))
            .withExposedPorts(6379);

    @SpringBootConfiguration
    @EnableAutoConfiguration
    @Import(SessionTestController.class)
    static class SessionNodeApplication {
    }

    private ConfigurableApplicationContext startNode(String namespace) {
        return new SpringApplicationBuilder(SessionNodeApplication.class)
            .web(WebApplicationType.SERVLET)
            .run(
                "--server.port=0",
                "--spring.session.store-type=redis",
                "--spring.session.timeout=10m",
                "--spring.session.redis.namespace=" + namespace,
                "--spring.data.redis.host=" + REDIS.getHost(),
                "--spring.data.redis.port=" + REDIS.getMappedPort(6379)
            );
    }

    private String baseUrl(ConfigurableApplicationContext context) {
        int port = ((WebServerApplicationContext) context)
            .getWebServer()
            .getPort();
        return "http://localhost:" + port;
    }
}
~~~

Each call to `startNode()` creates a separate application context and servlet server. Both nodes use the same Redis container, the same namespace, and the same timeout. Port `0` asks the OS for an available port, preventing conflicts between tests and running processes.

If the project has custom component scanning or security configuration, use a test application class with the matching wiring. Do not let node A and node B accidentally use two different session configurations. If tests include Spring Security, configure the same filter chain, test authentication fixture, and CSRF handling on both nodes.

## 5. Sending the Cookie from Node A to Node B

When calling the session-creation endpoint on node A, Spring Session issues a cookie containing the session ID in the response's `Set-Cookie` header. The test must extract the exact cookie name-value pair and send it in the `Cookie` header of the request to node B.

~~~java
import java.util.List;
import java.util.Map;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestTemplate;
import org.springframework.context.ConfigurableApplicationContext;

@Test
void createsOnFirstNodeUpdatesOnSecondAndReadsOnFirst() {
    String namespace = "it:sessions:" + UUID.randomUUID();
    RestTemplate http = new RestTemplate();

    try (ConfigurableApplicationContext nodeA = startNode(namespace);
         ConfigurableApplicationContext nodeB = startNode(namespace)) {

        String urlA = baseUrl(nodeA);
        String urlB = baseUrl(nodeB);

        ResponseEntity<Map> created = http.exchange(
            urlA + "/test/session",
            HttpMethod.POST,
            HttpEntity.EMPTY,
            Map.class
        );
        assertThat(created.getStatusCode().is2xxSuccessful()).isTrue();
        assertThat(created.getBody()).containsEntry("counter", 1);

        String cookie = extractSessionCookie(created);
        HttpHeaders headers = new HttpHeaders();
        headers.add(HttpHeaders.COOKIE, cookie);
        HttpEntity<Void> withSessionCookie = new HttpEntity<>(headers);

        ResponseEntity<Map> updated = http.exchange(
            urlB + "/test/session/increment",
            HttpMethod.POST,
            withSessionCookie,
            Map.class
        );
        assertThat(updated.getStatusCode().is2xxSuccessful()).isTrue();
        assertThat(updated.getBody()).containsEntry("counter", 2);

        ResponseEntity<Map> readAgain = http.exchange(
            urlA + "/test/session",
            HttpMethod.GET,
            withSessionCookie,
            Map.class
        );
        assertThat(readAgain.getStatusCode().is2xxSuccessful()).isTrue();
        assertThat(readAgain.getBody()).containsEntry("counter", 2);
    }
}

private String extractSessionCookie(ResponseEntity<?> response) {
    List<String> setCookies =
        response.getHeaders().get(HttpHeaders.SET_COOKIE);
    if (setCookies == null) {
        throw new AssertionError("Response did not contain Set-Cookie");
    }

    return setCookies.stream()
        .map(value -> value.split(";", 2)[0])
        .filter(value -> value.startsWith("SESSION="))
        .findFirst()
        .orElseThrow(() ->
            new AssertionError("SESSION cookie was not found"));
}
~~~

This snippet is a test template for a cookie named `SESSION`, which is the typical default name of Spring Session's cookie resolver. If the application changes the cookie name, update the filter predicate to match your configuration. Do not send the entire `Set-Cookie` value as the `Cookie` header: send only the `name=value` pair, stripping attributes like `Path`, `Secure`, `HttpOnly`, `SameSite`, and `Expires`.

The test sends the second request directly to node B's URL and the third request to node A's URL. Therefore, it does not rely on sticky routing. Reading `counter=2` back from A proves B persisted its change to the shared repository.

## 6. Why Read Back on Node A?

If you only inspect node B's response after the update, the test only proves controller B returned the new value within the current request. That value could still reside in request B's local session object without having been persisted properly to the repository.

The third request goes back to node A and reloads the session from the repository. When A reads `counter=2`, the test confirms:

- Node B received the right session ID from the cookie.
- Node B found the session created by node A.
- Node B updated the attribute on the session.
- The change was written to the shared store before the response completed.
- Node A loaded the change on a subsequent request.

This is why the test must wait for the update request to complete before reading back. Do not query the repository directly while request B is still running and has not finished its filter lifecycle.

## 7. Testing the Same Scenario with JDBC

With Spring Session JDBC, the HTTP scenario does not change. Both nodes must use the same database, schema, session tables, and serializer. Illustrative configuration:

~~~yaml
spring:
  session:
    store-type: jdbc
    timeout: 10m
    jdbc:
      initialize-schema: never
      table-name: SPRING_SESSION
  datasource:
    url: jdbc:postgresql://localhost:5432/session_test
    username: session_test
    password: <secret-from-secret-manager>
~~~

In tests, you can use Testcontainers PostgreSQL. Run schema migrations once before starting the two nodes; do not let both nodes run table-creation migrations concurrently. Both nodes must use the same URL, schema, and table name.

After creating the session on A, the JDBC repository writes the session and attributes to the database. Node B reads the same record, updates the attribute, and saves it. The request back to A reads the updated value from the database. If node B uses a different schema or database, the update endpoint will return `401` because the session is not found.

With JDBC, pay attention to transaction commit timing and when the filter saves the session. The test must execute the follow-up request after the update response finishes, not read data from an uncommitted transaction.

## 8. Negative Testing to Prove the Test Detects Misconfigurations

A good test should not only pass when configured properly, but also catch misconfigurations. You can start node B with a different namespace:

~~~text
Node A namespace: it:sessions:shared
Node B namespace: it:sessions:isolated
~~~

Node A creates a session and returns a cookie. When sending that cookie to node B, B searches in a different namespace and does not find the session. The update endpoint using `getSession(false)` must return `401`. If the endpoint returns `200` and creates a new session instead, the test fixture is masking bugs because it used `getSession()` or failed to verify session existence.

Other negative checks:

- Node B uses a different Redis host.
- Node B uses a different cookie name and fails to read the ID.
- Node B uses an incompatible serializer.
- Node B has the wrong timeout or namespace.
- The request to B omits the cookie.

Place these invalid configurations in dedicated negative tests. Never make the primary test depend on random ordering or leftover data in Redis.

## 9. Isolating Data Between Test Runs

Multiple tests can run in parallel against the same Redis container. Do not use a single fixed namespace for all tests if they can execute concurrently.

Recommended practices:

- Generate a UUID-based namespace per test or test class.
- Use a fresh cookie per scenario.
- Set a timeout short enough for the test.
- Delete only keys belonging to the test's namespace during cleanup.
- Never call `FLUSHDB` on a shared Redis instance.
- Never use production Redis or a production database as an integration test backend.
- Close both application contexts after each test to release servers, connection pools, and schedulers.

Separate namespaces prevent data collisions but do not replace cleanup. Redis may retain keys until their TTL expires; if tests create many sessions, clean up within a controlled prefix.

## 10. Verifying Cookies and Resolvers

HTTP tests should verify the session ID is transmitted properly:

- The session-creation response contains `Set-Cookie`.
- The cookie name matches configuration.
- The request to node B includes the same cookie `name=value` pair.
- Node B does not issue a replacement session due to failing to find the ID.
- The update response does not unexpectedly drop or rotate the session.
- The read-back request on A still sends the same cookie.

If the application uses `HeaderHttpSessionIdResolver`, replace cookie extraction with reading the response header issued by the resolver and resending that same header in requests to B/A. All nodes must use the same header name and the same rules for reading, writing, and deleting IDs.

Never log cookie values or session headers in test output. When an assertion fails, print only the HTTP status, target node, and request correlation ID; a session ID is a credential and should not appear in CI logs.

## 11. Integrating with Spring Security

In real applications, sessions typically hold `SecurityContext`. Tests can extend the endpoint to return the principal name rather than just a counter:

- Log in via node A.
- Capture the session cookie after authentication.
- Call a protected endpoint on node B.
- Confirm the principal and authorities are restored from the session.
- Update an attribute on node B.
- Return to node A and confirm both the principal and the attribute remain intact.

If using form login, handle CSRF tokens according to your Spring Security configuration. For `POST` endpoints, do not disable CSRF just to simplify tests. You can use a test security configuration or obtain tokens from an appropriate endpoint, while keeping the real filter chain the application needs to verify.

Tests should also cover the logout scenario:

1. Create a session and log in on A.
2. Send a `POST` logout request to B with the same cookie and CSRF token.
3. Resend the old cookie to A.
4. Confirm the protected endpoint rejects the request.

This proves that invalidation on one node takes effect on the other node through the shared repository.

## 12. Testing Timeout and Expiration Across Two Nodes

To confirm consistent timeout handling:

1. Create a session on A with a short timeout in the test profile.
2. Send a valid request to B before expiration to confirm the session is readable.
3. Send no further requests for longer than the idle timeout.
4. Send the old cookie to A or B.
5. Confirm the session is no longer considered valid.

Do not rely on short sleeps with exact wall-clock timing. Use Awaitility or bounded polling to wait until the repository stops returning the session. Redis TTLs and JDBC cleanup tasks may perform physical deletion asynchronously from logical expiration; HTTP tests should verify session behavior first, while backend-specific tests inspect keys/rows.

Both nodes must have the same timeout. If node A and B use different configurations, test outcomes may depend on which node handled the last request.

## 13. Testing Concurrent Updates

A sequential create-then-update scenario proves data sharing between nodes, but does not verify how the repository behaves when two requests update the same session concurrently.

To test concurrency:

- Create a session on A.
- Send two concurrent requests, one to A and one to B.
- Each request updates a separate attribute or the same attribute depending on your chosen policy.
- Synchronize read and write timing with a latch/barrier in the test fixture if needed.
- Read the session back after both responses finish.
- Verify the result matches the repository's concurrency policy.

Spring Session does not automatically provide business-level merge rules for every attribute. If the repository uses last-write-wins, tests should demonstrate potential lost updates. If optimistic locking or per-attribute merging is required, the implementation must provide that mechanism and tests must confirm conflicts are detected or changes are merged.

Do not use a counter across concurrent requests as proof that all increments are preserved unless an atomic operation is in place. For data requiring exactness—such as balances, inventory, or order quantities—use database transactions/locking instead of sessions.

## 14. Common Pitfalls in Multi-Node Testing

| Symptom | Possible cause | How to check |
|---|---|---|
| Node A creates session but B returns `401` | Mismatched Redis/database, namespace, or schema | Print non-sensitive config for each node and verify shared backend |
| B returns `200` but A reads old value | B has not saved changes, wrong save mode, or filter lifecycle issue | Wait for B's response to finish and check repository integration |
| B creates a new session instead of updating | Endpoint uses `getSession()` or cookie is missing/unread | Use `getSession(false)` and inspect `Cookie` header |
| Test passes with sticky sessions enabled but fails when disabled | Both requests hit the same node or local sessions are being used | Target two separate ports directly and verify out-of-process repository |
| Cookie not found in response | Different cookie name or resolver inactive | Check `Set-Cookie` and `SessionRepositoryFilter` |
| Deserialization error on node B | Different serializer or classpath from node A | Align dependencies, serializer, and DTOs |
| Flaky test passes sometimes and fails other times | Shared namespace or leftover stale data | Use UUID namespaces and scoped cleanup |
| Redis container stops before nodes shut down | Incorrect Testcontainers/context lifecycle | Close application contexts before stopping containers |
| Different session timeouts across nodes | Mismatched properties or one node falls back to default | Compare runtime timeouts and property binding |

## 15. Minimum Test Matrix

| Step | Node | Request | Expected result |
|---|---|---|---|
| 1 | A | `POST` create session | `counter = 1`, response includes session cookie |
| 2 | B | `POST` update with cookie from A | Session found, `counter = 2` |
| 3 | A | `GET` read back with same cookie | `counter = 2` |
| 4 | B | `GET` read with invalid or missing cookie | `401`, no new session created |
| 5 | B | Logout with valid cookie | Session invalidated in repository |
| 6 | A | `GET` with old cookie | `401` or re-authentication required |
| 7 | A/B | Request after idle timeout | Session expired on both nodes |

When using JDBC, run the same matrix across two application contexts pointing to the same database/schema. When using Redis, run across two contexts pointing to the same Redis/namespace. Tests should also include a negative configuration with a mismatched namespace to verify the suite truly detects sharing failures.

## 16. Implementation Principles

- Use two independent application contexts/servers to represent two nodes.
- Start both nodes with the same Redis or JDBC repository.
- Align namespace, schema, serializer, timeout, and session ID resolver.
- Create the session over HTTP on node A and extract the cookie/header from the response.
- Send that exact identifier to node B, using `getSession(false)` on update endpoints.
- Wait for the update response to complete before reading back on node A.
- Never use sticky routing or in-memory session objects to make tests pass.
- Use a dedicated namespace per test and never wipe an entire shared data store.
- Add negative, logout, timeout, Spring Security, and concurrency tests as required.
- Never write session IDs/cookies to CI logs.

The scenario of creating a session on node A, updating it on node B, and reading it back on A is direct proof that Spring Session is sharing state through the repository. The test is only meaningful when both nodes are genuinely independent, share the same store and configuration, and forward the exact session cookie or header. Combining negative checks, logout, timeout, and concurrency tests helps catch namespace, resolver, serializer, or session-persistence lifecycle bugs early in multi-instance environments.
