# WebTestClient and WebSession Testing Scope

Spring WebFlux uses `WebSession` to maintain state across requests in reactive applications. When integrated with Spring Session, `WebSession` is persisted through a shared reactive session repository, such as Redis, so multiple instances can restore the same session. `WebTestClient` enables testing WebFlux requests/responses, cookies, filters, controllers, and the `WebSession` lifecycle without writing a separate network client.

The key point when testing is choosing the right scope. A test bound only to a controller may be using the default in-memory `WebSession` store and not going through Spring Session at all. That test is useful for controller logic, but it does not prove that the Redis repository, cookie resolver, or cross-instance consistency works properly. This lesson distinguishes the testing levels, shows how to preserve cookies across requests, tests creating/modifying/expiring/invalidating `WebSession`, and verifies reactive session store integration.

## 1. What Is WebSession in Spring WebFlux?

`WebSession` is Spring WebFlux's session abstraction, in the `org.springframework.web.server` package. It provides per-client state across multiple requests and offers operations such as:

- `getId()`: retrieves the current session identifier.
- `getAttributes()`: reads and modifies session attributes.
- `start()`: marks the session as needing to be created if it does not yet exist.
- `changeSessionId()`: changes the session identifier, returning `Mono<Void>`.
- `invalidate()`: invalidates the session, returning `Mono<Void>`.
- `save()`: requests saving the session, returning `Mono<Void>`.
- `getCreationTime()`, `getLastAccessTime()`, and `getMaxIdleTime()`: inspects lifecycle metadata.
- `setMaxIdleTime(Duration)`: changes the maximum idle time.

`WebSession` is not `javax.servlet.http.HttpSession` or `jakarta.servlet.http.HttpSession`. WebFlux applications use `WebSession` and `WebSessionManager`; Servlet applications use `HttpSession` and the corresponding filter/repository. Do not run a WebFlux test and conclude that `SessionRepositoryFilter`, servlet cookie configuration, or a JDBC Servlet repository has been tested.

In a reactive architecture, Spring Session integrates through `ReactiveSessionRepository` and WebFlux's `WebSessionStore` mechanism. The reactive repository is responsible for reading/writing sessions using reactive publishers. Storage operations must be composed into the Reactor pipeline; do not block the event loop with JDBC blocking calls.

## 2. What Does WebTestClient Test?

`WebTestClient` is an HTTP-modeled test client. It sends requests and allows verifying status, headers, cookies, body, and errors. It can bind to different scopes:

| How the client is created | Scope | What can be verified |
|---|---|---|
| `bindToController(...)` | Selected controller and minimal WebFlux infrastructure | Mappings, responses, and handler logic |
| `bindToRouterFunction(...)` | Functional endpoints | Router functions and handlers |
| `bindToApplicationContext(...)` | WebFlux application context | Handler mappings, `WebFilter`, `WebSessionManager`, and imported configuration |
| `bindToServer()` | Running server | Real HTTP, cookies, proxies, networking, and deployment configuration |
| Spring Boot with `RANDOM_PORT` and `WebTestClient` | Fully started application on a random port | Auto-configuration and a real session repository if configured |

The test scope determines what is proven. `bindToController` is generally suitable for unit/slice tests, but it may use the default in-memory store. To verify a Spring Session reactive repository, bind to an `ApplicationContext` with the repository configured or start the full application with a real test store.

`WebTestClient` can be used in some Spring MVC testing scenarios via `MockMvcWebTestClient`. However, this lesson is about WebFlux and `WebSession`; using `WebTestClient` does not automatically turn `HttpSession` into `WebSession`.

## 3. Choosing a Test Slice or Integration Test?

A sensible strategy divides testing into layers:

1. **Handler/service unit tests:** verify business logic and responses with a mocked session or test store.
2. **WebFlux slice tests:** verify routing, codecs, `WebFilter`, and controllers within the loaded scope.
3. **WebSession integration tests:** load `WebSessionManager` and the Spring Session reactive repository to verify cookie round-trip, save, lookup, invalidate, and expiration.
4. **Multi-instance tests:** start two applications sharing the same store and verify that the second node reads the session created by the first node.
5. **Deployment smoke tests:** send requests through a reverse proxy or ingress to verify cookies, TLS, paths, and headers outside the test environment.

You do not need to run every layer for every change. Modifying controller logic may only require unit/slice tests; changing the session repository, cookie resolver, or serialization requires the corresponding integration test.

### 3.1. Notes on @WebFluxTest

`@WebFluxTest` typically loads only a subset of WebFlux configuration and the selected controllers. Spring Session reactive configuration may not be automatically loaded into the slice. When that happens, the test still creates and reads `WebSession`, but uses the default store instead of the repository used in production.

If you want to keep a slice test, explicitly import the relevant session configuration or mock the abstraction the controller depends on. If the goal is to verify the Spring Session repository, prefer testing with a full `ApplicationContext` and a real store. Confirm in the test that the bean/session manager is using the expected implementation; merely checking that the endpoint returns 200 is not enough.

## 4. Configuring WebFlux with Reactive Spring Session

Example using reactive Redis:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.server.EnableRedisWebSession;

@Configuration
@EnableRedisWebSession
public class ReactiveSessionConfiguration {
}
~~~

This annotation enables Spring Session integration for WebFlux and configures a reactive Redis session repository according to the corresponding version. In Spring Boot, you can use auto-configuration and `spring.session.redis` properties instead of manual configuration.

Key prerequisites:

- The application actually runs WebFlux and has a `WebSessionManager`.
- The Spring Session reactive dependency matches the Spring Framework/Spring Boot line.
- The Redis endpoint, credentials, TLS, and namespace are configured for the test environment.
- Nodes use the same namespace and data format.
- The cookie resolver uses the cookie name, path, domain, and security attributes that the test expects.

Do not assume a Spring Session JDBC Servlet repository can be plugged directly into WebFlux. `JdbcIndexedSessionRepository` is a synchronous repository meant for Servlet sessions; `WebSession` requires a reactive repository. If the system must use JDBC, design a controlled reactive adapter or choose a suitable architecture, avoiding blocking JDBC calls directly on the event loop. A custom adapter must address transactions, backpressure, thread scheduling, and `WebSession` semantics.

## 5. Creating a WebSession Test Endpoint

To test sessions across multiple requests, you can create a test-only endpoint that increments a counter in `WebSession`:

~~~java
import java.util.Map;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebSession;

import reactor.core.publisher.Mono;

@RestController
class SessionTestController {

    @GetMapping("/test/session/count")
    Mono<Map<String, Integer>> count(ServerWebExchange exchange) {
        return exchange.getSession().map(session -> {
            session.start();
            Integer previous = (Integer) session.getAttributes().get("count");
            int next = previous == null ? 1 : previous + 1;
            session.getAttributes().put("count", next);
            return Map.of("count", next);
        });
    }

    @PostMapping("/test/session/invalidate")
    Mono<Void> invalidate(ServerWebExchange exchange) {
        return exchange.getSession().flatMap(WebSession::invalidate);
    }
}
~~~

This is a fixture endpoint for testing, not a production API. It explicitly starts the session, updates an attribute, and returns the counter. WebFlux saves `WebSession` according to the response lifecycle; once the response completes, the session manager performs the necessary save and the resolver can write the session cookie to the response.

Do not return the session ID in the body for debugging convenience. Tests can read the cookie from the response and send it back on the next request. If you need to verify rotation, compare the before/after cookies without printing cookie values to logs.

## 6. Preserving Cookies Across WebTestClient Requests

`WebTestClient` should not be treated like a browser with an automatic cookie jar shared across every exchange. In session tests, explicitly extract the cookie from the first response and send it again on the next request. The cookie name must come from the actual configuration; Spring Session WebFlux typically uses `SESSION` by default, though an application may rename it.

Example:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.springframework.beans.factory.annotation.Autowired;
import org.junit.jupiter.api.Test;
import org.springframework.http.ResponseCookie;
import org.springframework.test.web.reactive.server.EntityExchangeResult;

class WebSessionIntegrationTests {

    private static final String SESSION_COOKIE = "SESSION";

    @Autowired
    private WebTestClient client;

    @Test
    void keepsSessionAcrossRequests() {
        EntityExchangeResult<byte[]> first = this.client.get()
            .uri("/test/session/count")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.count").isEqualTo(1)
            .returnResult();

        ResponseCookie cookie =
            first.getResponseCookies().getFirst(SESSION_COOKIE);
        assertThat(cookie).isNotNull();

        this.client.get()
            .uri("/test/session/count")
            .cookie(SESSION_COOKIE, cookie.getValue())
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.count").isEqualTo(2);
    }
}
~~~

This snippet assumes `WebTestClient` is injected and the cookie name matches the configuration. In a real test fixture, you can use constructor injection with the JUnit/Spring extension or field injection depending on the test setup. Do not hard-code `SESSION` if the application has changed the cookie name.

`ResponseCookie` in a test should only be kept in the test's memory. Do not print `cookie.getValue()` to the console, assertion messages, reports, or CI artifacts. Session cookies are access credentials.

### 6.1. Isolating Cookies per Test

Each test should create its own session. Do not reuse a static cookie across the entire test suite because tests may run in parallel or mutate another test's state. If you need a helper, create a small object holding the cookie name and cookie value scoped to a single test method.

When testing against a real store, use a separate namespace per test run or uniquely identified data. Do not flush a shared Redis database or delete all sessions belonging to other integration environments.

## 7. Testing Session Creation and Attributes

Basic assertions:

- The first request creates a session when the handler calls `start()` or adds an attribute.
- The response includes `Set-Cookie` with the configured cookie name.
- The second request sends the cookie back and receives the stored attribute value.
- Two clients that do not share a cookie receive separate session states.
- A removed attribute no longer appears on the next request.

You can check cookie existence with:

~~~java
client.get()
    .uri("/test/session/count")
    .exchange()
    .expectStatus().isOk()
    .expectCookie().exists("SESSION");
~~~

The name `SESSION` is only an example. In real tests, read the cookie name from the same configuration the application uses. If an endpoint does not start a session or modify attributes, the response may not create a new cookie; that is not necessarily an error.

Do not assert the entire cookie value against a fixed string. Session IDs are randomly generated, so every test run produces a different value. Verify cookie presence, security attributes, and that the round-trip works.

## 8. Testing WebSession.invalidate()

Invalidating must ensure the current session can no longer be restored as a valid session. A test should:

1. Call the count endpoint to create a session and capture the cookie.
2. Send the cookie to the invalidate endpoint.
3. Resend the old cookie to the count endpoint.
4. Confirm the server creates a new session and the counter starts over.
5. Verify the cookie/response according to the application's resolver policy.

Example:

~~~java
client.post()
    .uri("/test/session/invalidate")
    .cookie(cookieName, oldCookieValue)
    .exchange()
    .expectStatus().isOk();

client.get()
    .uri("/test/session/count")
    .cookie(cookieName, oldCookieValue)
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$.count").isEqualTo(1);
~~~

This example assumes the invalidate endpoint returns a 200 response and the subsequent request creates a new session. If the application uses a logout endpoint with CSRF, redirects, or a different status, verify against the real API contract.

Some resolvers may send a deletion cookie or replace the cookie in the invalidate response. Do not look only at the response body; verify that the next request with the old cookie cannot access the old data. If the store supports direct lookup, you can inspect the repository in an internal test without logging the session ID.

## 9. Testing Session ID Rotation

`WebSession.changeSessionId()` returns `Mono<Void>`. In tests, you must wait for the publisher to complete before evaluating the response and the new cookie.

A test-only endpoint can call:

~~~java
@PostMapping("/test/session/rotate")
Mono<Void> rotate(ServerWebExchange exchange) {
    return exchange.getSession()
        .flatMap(WebSession::changeSessionId);
}
~~~

The test should verify:

- A new cookie is sent after rotation.
- The new ID differs from the old ID.
- Session attributes are preserved according to the contract.
- The old ID no longer restores the authenticated session.
- Requests sending the new cookie can access the session.
- Other nodes also find the session using the new cookie.

Do not print ID values to logs for comparison. Assertions can compare the two values in memory and report only pass/fail. In production, rely on Spring Security's session fixation protection to perform rotation after authentication rather than calling a custom endpoint.

## 10. Testing Idle Timeout and Expiration

`WebSession` has a max idle time. When the inactivity period is exceeded, the session must be treated as expired when the repository/manager handles the next request. Physical deletion of data in Redis or background cleanup may happen later than the logical expiration time.

To test this:

1. Configure a short timeout in the test profile.
2. Create a session and save the cookie.
3. Send no requests for longer than the timeout.
4. Resend the old cookie.
5. Confirm a new session is created or the request is handled according to application policy.
6. If needed, verify eventual cleanup separately.

Do not use long fixed sleeps across every test. You can use Awaitility or bounded-deadline polling to wait for backend state while keeping test timeouts finite. If using Reactor's virtual time, only publishers/schedulers designed to use the virtual scheduler are controlled; external Redis TTLs do not advance with Reactor virtual time.

Distinguish two assertions:

- **Logical expiration:** the repository does not return the expired session for a request.
- **Physical cleanup:** the key/row has been removed from the store.

They do not have to happen at the exact same millisecond. Repository tests should verify expiration logic; cleanup tests should allow delay according to the backend schedule and configuration.

## 11. Testing Max Idle Time and Attribute Changes

If a handler changes the max idle time, verify that the value is saved and takes effect on subsequent requests. `WebSession` provides `getMaxIdleTime()` and `setMaxIdleTime(Duration)`. Note that some repositories or configurations have their own limits/defaults.

Tests should cover:

- A session using the default timeout.
- A session changing its timeout during a request.
- A session with a very short timeout.
- A session accessed before expiration with its last access time updated.
- A session not being renewed merely because the server sends data to the client.

With reactive Spring Session, `WebSession` changes are persisted via the reactive repository. Do not use a test that only reads the object within the same request to conclude that data was saved; make a new request with the cookie and verify the values after a round-trip.

## 12. Distinguishing Default WebSession from Spring Session Repository

This is a common source of confusion. WebFlux can run with the default in-memory `WebSessionStore`. A test using `bindToController` or a context without Spring Session loaded can still issue cookies and retain attributes across requests, yet the data never goes through the Redis repository.

To prove Spring Session is active:

- Confirm reactive Spring Session configuration is loaded into the `ApplicationContext`.
- Confirm `WebSessionManager` uses the configured store/repository.
- Use a Redis test instance or the corresponding reactive backend.
- Create a session in one application context/instance and read it in another context/instance.
- Restart the node that created the session, then read it again from another node.
- Verify that logout/expiration affects repository data.

Do not rely solely on the cookie name. Both default `WebSession` and Spring Session can use a cookie; the cookie alone does not prove the store type.

## 13. Configuring Integration Tests with Spring Boot

Example test structure:

~~~java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.test.web.reactive.server.WebTestClient;
import org.springframework.beans.factory.annotation.Autowired;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class ReactiveSessionRepositoryIntegrationTests {

    @Autowired
    WebTestClient client;

    // Tests use a real reactive session repository configured for the test profile.
}
~~~

The test profile must configure an isolated store and the appropriate cookie name. If using Redis, you can run a dedicated Redis container for the test suite and supply connection details via `DynamicPropertySource` or the project's test configuration mechanism.

Never let tests accidentally connect to production or shared development Redis. Use a dedicated database/index/namespace and clean up within the proper scope. If tests run in parallel, avoid sharing the same key namespace across suites.

## 14. Testing Two Instances Sharing One Repository

The goal of Spring Session is to let multiple nodes restore sessions from the same store. A multi-instance test can:

1. Start applications A and B with the same reactive repository backend, same namespace, and same cookie policy.
2. Send a session-creating request to A.
3. Extract the cookie from A's response.
4. Send the next request to B with that cookie.
5. Confirm B reads the attributes written at A.
6. Invalidate the session through A, then verify B no longer restores the old state.

Both instances must have compatible configurations for serialization, namespace, session ID resolver, and security context. If each instance uses a different namespace, the test will not prove shared sessions.

Do not use sticky routing in this test, because the objective is to verify that sessions can be read across another node. If a load balancer always routes requests back to the same node, call the two test ports directly or use deterministic routing.

## 15. Testing Spring Security and Authentication

If the application uses Spring Security WebFlux, distinguish authorization testing from testing `SecurityContext` persistence in the session.

- Use mock users or security test support to verify whether routes require roles.
- Use CSRF test support for state-changing endpoints if CSRF is enabled.
- Sign in through the real flow and reuse the cookie to verify that `SecurityContext` is restored from the session repository.
- Log out through the real endpoint and verify that the cookie/session is invalidated.
- Verify session fixation/ID rotation after authentication.

A mock principal helps test authorization filters, but does not necessarily prove that login writes `SecurityContext` to the Spring Session store. To test persistence, go through the authentication flow or an equivalent integration setup.

Do not disable security just to test session persistence if production requires authentication. You can use a separate test profile, but keep the filters and session integration relevant to the behavior under test.

## 16. Testing Errors and Edge Cases

A solid `WebSession` test suite should include:

| Case | Outcome to verify |
|---|---|
| Missing cookie | Creates a new session when the endpoint requires a session |
| Malformed cookie | Does not mistakenly restore a session; handles as an invalid session |
| Cookie pointing to non-existent ID | Creates a new session or returns an error per policy |
| Repository timeout | Error is translated to an appropriate response; does not grant default authorization |
| Redis unavailable | Request fails safely according to application policy |
| Serialization error | Does not use corrupted session data for authentication |
| Invalidate | Old session can no longer be used |
| Rotation | New ID works, old ID is rejected |
| Expiration | Expired session is not restored |
| Two concurrent requests | Does not assume read-modify-write is automatically atomic |
| Node restart | Another node can still read the session while the store remains valid |
| Cookie policy | `Secure`, `HttpOnly`, `SameSite`, `Path`, and `Domain` match configuration |

Do not let repository errors cause the application to fall back to an empty authenticated session. If the store is unavailable, fail closed for operations requiring authenticated state.

## 17. Testing Cookies Without Exposing Session IDs

Cookie assertions should focus on properties:

- The cookie exists when a session is created.
- `HttpOnly` is enabled if the client does not need to read the cookie from JavaScript.
- `Secure` is enabled in HTTPS environments.
- `SameSite` fits the application's navigation flows and cross-site requests.
- `Path`/`Domain` restricts the cookie to the required scope.
- `Max-Age`/`Expires` matches the session policy.

Do not copy cookie values into logs or test reports. If a test must verify rotation, hold both values in memory and compare them; do not include them in assertion messages that could appear in CI logs.

Cookie names and attributes can differ between test and production environments. Tests should pull configuration from the same property or configuration bean rather than assuming defaults everywhere.

## 18. Common Pitfalls

| Symptom | Possible cause | Resolution |
|---|---|---|
| `WebSession` test passes but Redis has no data | `bindToController` uses the default store or session config is not loaded | Test full `ApplicationContext` with the reactive repository |
| Second request receives `count = 1` | Cookie from the first response was not sent back | Extract `ResponseCookie` and call `cookie()` on the next request |
| Cookie does not appear | Handler did not start a session or modify attributes | Start the session in the fixture and inspect response commit |
| Test passes alone, fails in parallel | Shared cookie or namespace/store key | Use a separate session per test and an isolated namespace |
| `@WebFluxTest` does not see session config | Slice does not import Spring Session configuration | Import the config or use a full integration test |
| JDBC repository called on event loop | Blocking Servlet repository used in WebFlux | Use a reactive repository or an adapter with proper scheduling/transactions |
| Flaky expiration test | Relies on `sleep` or confuses logical expiry with physical cleanup | Use bounded-deadline test timeouts and polling |
| Mock user passes but login persistence fails | Mock principal does not run the real authentication flow | Test real sign-in and cookie round-trip |
| Multi-node test does not see session | Different namespace, serializer, or store config | Align configuration across nodes |
| Cookie missing behind proxy | `Domain`, `Path`, `Secure`, `SameSite`, or headers altered | Inspect responses at each hop and ingress configuration |

## 19. Test Design Workflow

When adding or modifying a feature that uses `WebSession`:

1. Determine whether the endpoint creates or modifies `WebSession`.
2. Choose the test scope: controller, WebFlux slice, application context, or real server.
3. If the target is Spring Session, confirm the reactive repository is loaded.
4. Create the session with the first request and extract the cookie from the response.
5. Explicitly send the cookie again in the next request.
6. Verify attributes, last access, max idle time, and responses.
7. Test invalidation, rotation, and expiration.
8. If running multiple instances, create the session on node A and read/delete it on node B.
9. Isolate the store, namespace, and cookies for each test.
10. Confirm logs and CI artifacts contain no session IDs or tokens.

## 20. Implementation Principles

- Use `WebTestClient` to test WebFlux requests/responses and `WebSession`.
- Distinguish `WebSession` from Servlet `HttpSession`.
- Distinguish the default in-memory store from a Spring Session reactive repository.
- Use `bindToApplicationContext` or a full Spring Boot context when verifying filters, `WebSessionManager`, and the repository.
- Use a reactive repository for WebFlux; do not make blocking JDBC calls on the event loop.
- Extract the cookie from the first response and send it back explicitly in the next request.
- Test creation, attribute persistence, rotation, invalidation, and expiration.
- Separate logical expiration from physical cleanup in the backend.
- Use an isolated store and namespace; do not flush a shared backend.
- Test the real authentication flow when verifying `SecurityContext` persistence.
- Test multiple instances to prove the shared repository works.
- Do not write session IDs, cookies, or tokens to logs, assertion output, or CI artifacts.

`WebTestClient` helps verify `WebSession` from an HTTP perspective, yet a test's value depends on the infrastructure loaded. Controller tests can confirm handler logic; only integration tests using a Spring Session reactive repository prove cookie round-trips, persistence, expiration, and invalidation against a shared store. By choosing the right scope, managing cookies deliberately, and testing across multiple instances, development teams can catch session bugs early before deploying WebFlux to production.
