# Resending a Cookie or Header from a Previous Response

In a Spring WebFlux application using Spring Session, a request can create a `WebSession`, write attributes, and return a session identifier to the client. With a cookie resolver, the identifier is typically sent via `Set-Cookie`; with a header resolver, the identifier is sent via an application-configured response header. The client must capture that exact value from the previous response and send it back on the next request so the server can restore the same session from the repository.

This is a critical HTTP round-trip to test at the WebFlux layer. Calling two controller methods in the same test or fabricating a session ID yourself does not prove that the cookie/header resolver and repository work. This lesson uses `WebTestClient` to execute two separate requests, extract the credential from the first response, resend it in the second request, and verify that attributes are restored. The scope is reactive Spring Session on WebFlux, backed by a shared store such as Redis; reactive APIs use `Mono`, `Flux`, and `WebSession`.

## 1. WebSession Lifecycle Across Two Requests

### 1.1. The First Request Obtains and Modifies WebSession

In WebFlux, controllers commonly accept `ServerWebExchange` and call `exchange.getSession()`. This method returns `Mono<WebSession>` because retrieving a session may require asynchronous repository access.

```java
return exchange.getSession().map(session -> {
    session.getAttributes().put("workflowMarker", "created-on-first-request");
    return new SessionView("created-on-first-request");
});
```

When an attribute is added, the session is started and Spring Session can save it at the end of the response lifecycle. `WebSessionManager` coordinates with `WebSessionIdResolver` and `ReactiveSessionRepository` to load, save, and issue the session identifier. The client does not need to know whether the session is stored in Redis or another reactive repository.

### 1.2. The First Response Returns the Session Identifier

With a cookie resolver, the response may contain:

```http
HTTP/1.1 200 OK
Set-Cookie: SESSION=<opaque-session-id>; Path=/; HttpOnly; Secure; SameSite=Lax
Content-Type: application/json
```

A common default cookie name is `SESSION`, though it can be configured. The value is an opaque identifier issued by the server. Do not decode, alter, or generate this value on the client.

With a header resolver, the response may contain a header such as `X-Session-Id`. The header name and issuance behavior depend on the configured resolver. A session ID is a bearer credential in both cases; never log raw values.

### 1.3. The Next Request Resends the Exact Value

With cookies, the browser or test client sends:

```http
GET /web-session/current HTTP/1.1
Host: app.example.test
Cookie: SESSION=<opaque-session-id>
Accept: application/json
```

With a header resolver, the client sends the header it received:

```http
GET /web-session/current HTTP/1.1
Host: app.example.test
X-Session-Id: <opaque-session-id>
Accept: application/json
```

The resolver extracts the identifier from the request, `WebSessionManager` asks the repository to look up the session, and WebFlux supplies the restored `WebSession` to the handler. If the session no longer exists or has expired, the server cannot restore the previous state.

### 1.4. Round-Trip Diagram

```mermaid
sequenceDiagram
    participant C as WebTestClient/Browser
    participant W as WebFlux WebSessionManager
    participant R as ReactiveSessionRepository
    participant H as Handler
    C->>W: POST /web-session/start (no identifier yet)
    W->>R: Create new WebSession
    W->>H: ServerWebExchange + WebSession
    H->>H: Write workflowMarker
    H-->>W: Mono<SessionView>
    W->>R: Save session when response commits
    W-->>C: Response + Set-Cookie or session header
    C->>W: GET /web-session/current + old cookie/header
    W->>R: Find session by identifier
    R-->>W: WebSession and attributes
    W->>H: Handler receives restored session
    H-->>C: Response with previous workflowMarker
```

Tests must prove that the first response issues the identifier, the second request resends that identifier, and the previous attribute appears in the second response.

## 2. WebSession Differs from HttpSession

| Characteristic | Servlet `HttpSession` | Reactive `WebSession` |
|---|---|---|
| API | `HttpServletRequest.getSession()` | `ServerWebExchange.getSession()` |
| Return type | Synchronous object | `Mono<WebSession>` |
| Repository | `SessionRepository` | `ReactiveSessionRepository` |
| Filter/lifecycle | `SessionRepositoryFilter` | WebFlux `WebSessionManager` and `WebSessionIdResolver` |
| HTTP testing | MockMvc | WebTestClient |
| Saving changes | According to Servlet repository flush/save mode | Reactive save tied to `WebSession`/response commit lifecycle |

Do not use `HttpSession` or `SessionRepositoryFilter` as the mental model for a purely reactive WebFlux application. The APIs and lifecycles differ even though the goal of sharing sessions via Redis/JDBC is similar.

### 2.1. `WebSession` Is Accessed Asynchronously

`ServerWebExchange.getSession()` returns `Mono<WebSession>`. Controllers must chain operations inside the reactive pipeline:

```java
public Mono<SessionView> current(ServerWebExchange exchange) {
    return exchange.getSession()
        .map(session -> new SessionView(
            (String) session.getAttributes().get("workflowMarker")));
}
```

Do not call `block()` or manually `subscribe()` inside a controller/service to fetch the session. Doing so can block the event loop, detach execution from the request lifecycle, and make errors difficult to translate into a response. Return `Mono`/`Flux` so the framework coordinates subscription.

### 2.2. Sessions Are Usually Created Lazily

Obtaining `WebSession` does not necessarily mean the server emits a cookie immediately. A session typically starts only when modified or explicitly requested to save. A request that modifies no attributes may not issue a new identifier. Therefore, tests that create a session should make an explicit modification and wait for the response to complete before reading the cookie/header.

## 3. Configuring Reactive Spring Session with Redis

### 3.1. Enabling the Redis WebSession Repository

A WebFlux application can enable Spring Session Redis with server-side configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.server.EnableRedisWebSession;

@Configuration
@EnableRedisWebSession(maxInactiveIntervalInSeconds = 1800)
public class ReactiveSessionConfiguration {
}
```

The application needs the Spring Session Data Redis dependency and a compatible `ReactiveRedisConnectionFactory`. In a Spring Boot application, the connection factory is typically configured from the Redis starter and properties. All instances must share the same Redis deployment and the same namespace if they must restore the same sessions.

Do not configure multiple competing reactive repositories simultaneously. Choose one primary session source and verify auto-configuration/annotation settings for your Spring Session version.

### 3.2. Session Identifier via Cookie

Spring Session WebFlux uses `WebSessionIdResolver`. Cookies are the common choice for browsers. You can customize the resolver:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.server.CookieWebSessionIdResolver;
import org.springframework.web.server.session.WebSessionIdResolver;

@Configuration
public class WebSessionCookieConfiguration {

    @Bean
    WebSessionIdResolver webSessionIdResolver() {
        CookieWebSessionIdResolver resolver = new CookieWebSessionIdResolver();
        resolver.setCookieName("SESSION");
        return resolver;
    }
}
```

Package names/APIs must match your project's Spring Session and Spring Framework versions. If using only default cookies, no custom resolver bean is required. When declaring a custom bean, verify that the `@EnableRedisWebSession` setup uses that resolver.

### 3.3. Securing Cookies

Session cookies in production must be protected with HTTPS and appropriate attributes:

- `Secure`: the browser sends the cookie only over HTTPS.
- `HttpOnly`: JavaScript cannot read the cookie.
- `SameSite`: reduces cookie transmission on certain cross-site requests.
- `Path` and `Domain`: restrict which hosts/paths receive the cookie.

Cookie options can be configured via the cookie resolver or a cookie initializer depending on the version's API. If the application uses cross-site OIDC redirects/callbacks, test `SameSite` in real browsers. `WebTestClient` sends whatever cookies the test commands and does not fully emulate browser policies.

## 4. WebFlux Controller Example

The controller below has one endpoint to create a session and another to read stored attributes. The read endpoint does not overwrite previous attributes.

```java
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/web-session")
public class WebSessionProbeController {

    @PostMapping("/start")
    public Mono<SessionView> start(ServerWebExchange exchange) {
        return exchange.getSession().map(session -> {
            session.getAttributes().put(
                "workflowMarker", "created-on-first-request");
            session.getAttributes().put("visitCount", 1);
            return new SessionView("created-on-first-request", 1);
        });
    }

    @GetMapping("/current")
    public Mono<SessionView> current(ServerWebExchange exchange) {
        return exchange.getSession().flatMap(session -> {
            String marker = (String) session.getAttributes().get("workflowMarker");
            Integer count = (Integer) session.getAttributes().get("visitCount");
            if (marker == null) {
                return Mono.error(new ResponseStatusException(
                    HttpStatus.UNAUTHORIZED, "No existing session state"));
            }
            return Mono.just(new SessionView(marker, count == null ? 0 : count));
        });
    }

    public record SessionView(String marker, int visitCount) {
    }
}
```

`exchange.getSession()` creates or retrieves a session according to the WebFlux lifecycle. On `/current`, a newly created session (if any) will not contain `workflowMarker`, so the handler rejects it. For real APIs, combine Spring Security to authenticate the principal and authorize requests; a marker in the session is merely state data and does not by itself prove identity.

## 5. Testing Cookie Round-Trip with WebTestClient

### 5.1. Do Not Assume the Test Client Keeps Cookies Automatically

`WebTestClient` is used to build requests and assert responses. To test the requirement "capture the cookie from the previous response and resend it," explicitly read the cookie from `EntityExchangeResult` and attach it to the next request. This makes it obvious which exact value the test is passing.

### 5.2. Complete Test Example

```java
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.ResponseCookie;
import org.springframework.test.web.reactive.server.EntityExchangeResult;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class WebSessionCookieFlowTest {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void sendsCookieFromFirstResponseOnTheNextRequest() {
        EntityExchangeResult<SessionView> first = this.webTestClient
            .post()
            .uri("/web-session/start")
            .exchange()
            .expectStatus().isOk()
            .expectBody(SessionView.class)
            .returnResult();

        ResponseCookie sessionCookie =
            first.getResponseCookies().getFirst("SESSION");
        assertNotNull(sessionCookie, "First response should issue SESSION cookie");
        assertEquals("created-on-first-request", first.getResponseBody().marker());

        this.webTestClient
            .get()
            .uri("/web-session/current")
            .cookie("SESSION", sessionCookie.getValue())
            .exchange()
            .expectStatus().isOk()
            .expectBody(SessionView.class)
            .value(body -> {
                assertEquals("created-on-first-request", body.marker());
                assertEquals(1, body.visitCount());
            });
    }
}
```

This example assumes the probe endpoint is permitted in the test context and the resolver uses the cookie name `SESSION`. If Spring Security protects `POST` with CSRF, add the appropriate test token, such as `mutateWith(csrf())` from Spring Security WebFlux test support. Do not disable CSRF in production just to make testing easier.

### 5.3. Why Wait for the Response to Complete?

Spring Session persists `WebSession` tied to the reactive response lifecycle. Calling `exchange()` and consuming the response body in `WebTestClient` subscribes to the pipeline and waits for the response to complete. Once `EntityExchangeResult` is returned, the response cookie is ready for inspection.

Do not inspect cookies before response commit or manually `subscribe()` inside a controller to force session saving. Doing so breaks the reactive lifecycle and stops the test from simulating real requests.

### 5.4. Checking Cookie Attributes

Beyond checking that the cookie exists, you can assert:

```java
assertEquals("/", sessionCookie.getPath());
assertEquals(true, sessionCookie.isHttpOnly());
```

Check `Secure`, `SameSite`, and `Domain` according to your test configuration. `ResponseCookie` exposes attributes for assertions; if you need to prove real browsers enforce them, use browser automation over HTTPS.

## 6. Resending a Header from a Previous Response

### 6.1. When to Use a Header Resolver?

Header-based session identifiers can suit native clients or API clients that need to manage credentials explicitly. They are not the default choice for browser sessions because JavaScript and client code can access headers/identifiers, whereas `HttpOnly` cookies restrict script access.

If using headers, enforce TLS, do not log headers, restrict CORS, prevent replay, and consider CSRF based on how credentials are transmitted. A session ID in a header is still a bearer credential; moving it from a cookie to a header does not make it less sensitive.

### 6.2. Configuring `HeaderWebSessionIdResolver`

You can use a header resolver instead of a cookie resolver:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.server.HeaderWebSessionIdResolver;
import org.springframework.web.server.session.WebSessionIdResolver;

@Configuration
public class WebSessionHeaderConfiguration {

    @Bean
    WebSessionIdResolver webSessionIdResolver() {
        return new HeaderWebSessionIdResolver("X-Session-Id");
    }
}
```

Configure only one appropriate resolver for an application/endpoint domain; do not assume a cookie resolver and a header resolver work simultaneously by default. Verify constructor signatures and package names against your Spring Session version.

### 6.3. Testing Resending a Header

```java
@Test
void sendsSessionHeaderFromFirstResponseOnTheNextRequest() {
    EntityExchangeResult<SessionView> first = this.webTestClient
        .post()
        .uri("/web-session/start")
        .exchange()
        .expectStatus().isOk()
        .expectBody(SessionView.class)
        .returnResult();

    String sessionId = first.getResponseHeaders().getFirst("X-Session-Id");
    assertNotNull(sessionId, "First response should return X-Session-Id");

    this.webTestClient
        .get()
        .uri("/web-session/current")
        .header("X-Session-Id", sessionId)
        .exchange()
        .expectStatus().isOk()
        .expectBody(SessionView.class)
        .value(body -> assertEquals("created-on-first-request", body.marker()));
}
```

The test must run with `HeaderWebSessionIdResolver` configured in the application context. Do not use cookie test results to conclude the header resolver works; both identifier transport mechanisms require separate tests.

### 6.4. Do Not Mix Header Session IDs with Bearer Access Tokens

`X-Session-Id` in the example is an identifier to look up `WebSession`, not an OAuth2 access token. Do not name or process it in a way that causes clients to confuse it with `Authorization: Bearer ...`. If an API uses stateless bearer tokens, it typically does not need Spring Session to store `Authentication`.

## 7. Testing Without Resending the Cookie/Header

### 7.1. Missing Identifier

Send a request to `/web-session/current` without a cookie/header. Depending on the lifecycle, the handler receives a new or unstarted session, without `workflowMarker`; the response must reject a request that requires previous state.

```java
@Test
void requestWithoutSessionIdentifierCannotReadPreviousState() {
    this.webTestClient
        .get()
        .uri("/web-session/current")
        .exchange()
        .expectStatus().isUnauthorized();
}
```

### 7.2. Invalid Identifier or Deleted Session

If a non-existent identifier is sent, the repository returns no matching session. The server must not infer identity from that value. The endpoint must require re-authentication or return an unauthenticated status.

Do not use guessable session IDs in tests. You can delete the created session via the repository after the first step, then resend the old cookie to confirm the server does not restore state.

### 7.3. Session Exceeds Inactivity Timeout

A session may still have a cookie in the browser while having exceeded `maxInactiveInterval` on the server. A request sending the old cookie does not restore a valid session. Cookie lifetime and server-side inactivity timeout are two separate mechanisms.

Avoid `Thread.sleep` right at the TTL threshold if possible; timeout tests should use a sufficient margin or a clock/test seam supported by the repository. Redis may clean up physical keys asynchronously relative to the logical expiration time.

## 8. Integration Testing with Reactive Redis

### 8.1. Why Is Real Redis Needed?

`WebTestClient` tests bound to a controller or using a fake repository can verify the HTTP pipeline, but do not prove serialization, Redis TTL, namespaces, and the connection factory work. Keep integration tests in an isolated environment with a dedicated Redis instance.

Testcontainers example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class RedisWebSessionIntegrationTest {

    @Container
    static final GenericContainer<?> redis =
        new GenericContainer<>(DockerImageName.parse("redis:7.4-alpine"))
            .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.data.redis.host", redis::getHost);
        registry.add("spring.data.redis.port", () -> redis.getMappedPort(6379));
        registry.add("spring.session.redis.namespace", () -> "test:webflux-session");
    }

    // Inject WebTestClient and run cookie/header round-trip in tests.
}
```

This example assumes the project has Spring Session reactive Redis, Spring Boot WebFlux test, and Testcontainers dependencies. Property names vary by Spring Boot version; check your project BOM's configuration. If using `@EnableRedisWebSession`, verify the annotation and namespace property do not create duplicate repository configurations.

### 8.2. Inspecting the Reactive Repository Directly

You can inject `ReactiveSessionRepository` to verify saved or deleted sessions:

```java
StepVerifier.create(sessionRepository.findById(sessionId))
    .assertNext(session -> assertEquals(
        "created-on-first-request",
        session.getAttribute("workflowMarker")))
    .verifyComplete();
```

This snippet illustrates repository inspection in tests; `sessionId` must come from a response or a controlled test fixture. `StepVerifier` subscribes to the publisher in the test and verifies the result. In application code, never manually `subscribe()` to force the repository to write data.

### 8.3. Distinguishing HTTP Tests from Repository Tests

- HTTP tests verify that the response issues the identifier and the next request sends back that exact identifier.
- Repository tests verify that session data is saved/loaded via the reactive API.
- Integration tests combine both against real Redis to verify configuration and serialization.

Do not let repository tests replace cookie/header round-trip tests. A repository can work while a misconfigured resolver/cookie name still prevents browsers from restoring sessions.

## 9. Testing Request Transfer Across Multiple Instances

### 9.1. Two Nodes Sharing Redis

To verify failover, run two WebFlux applications A and B sharing the same Redis instance and namespace:

1. Send `POST /web-session/start` to A.
2. Extract the cookie or header identifier from A's response.
3. Send `GET /web-session/current` to B with that exact identifier.
4. Verify B reads the `workflowMarker` written by A.
5. Update the session on B, then send a request to A to verify changes were persisted and shared.

Do not use two separate Redis namespaces if the test goal is sharing sessions. Also do not use separate per-node in-memory repositories.

### 9.2. Testing the Session-Creating Node Stopping Before the Next Request

After the first response completes, stop node A and send a request with the old cookie/header to B. As long as Redis remains running and the session was saved, B must restore the session. If A stops before the response commits, the test may observe lost unsaved changes; that is why waiting for the first response to complete is necessary.

### 9.3. Testing Mismatched Namespaces

Run A and B with different namespaces in a negative test. Even when the client sends A's valid cookie/header identifier, B cannot find A's session. The outcome must be a no-session state, never fabricating an `Authentication` or trusting a client-supplied value.

### 9.4. Headers/Cookies Do Not Replace Authentication

The session identifier only locates the session. The application must still validate a legitimate `SecurityContext`/`Authentication` and resource authorization. Do not treat a client sending a header named `X-Session-Id` as proof that the user is logged in.

## 10. Session Rotation, Logout, and Old Cookies/Headers

### 10.1. Identifiers Can Change

In certain security flows, the session ID is rotated after authentication or a state change. When a response issues a new identifier, the client must switch to the latest value. Tests should not hold onto an old cookie/header across a rotation operation and expect it to keep pointing to the current session.

### 10.2. Invalidating a Session

In WebFlux, `WebSession.invalidate()` returns `Mono<Void>`. Chain the publisher into the processing pipeline:

```java
public Mono<Void> logout(ServerWebExchange exchange) {
    return exchange.getSession()
        .flatMap(WebSession::invalidate);
}
```

After invalidation and response completion, the resolver may emit an expired cookie or clear the header identifier depending on resolver type. The repository no longer returns a valid session for the old ID.

### 10.3. Testing Old Identifiers After Logout

1. Create a session and capture the cookie/header.
2. Call the logout endpoint with that identifier.
3. Consume the logout response.
4. Resend the old identifier to an endpoint requiring a session.
5. Verify old attributes are gone and the application requires re-authentication.

Checking only that the logout response succeeded is not enough; verify the repository or a post-logout request.

## 11. Common Mistakes When Resending Cookies/Headers

| Symptom | Possible cause | How to check |
|---|---|---|
| First response has no `Set-Cookie` | Session was not started, nothing changed, or a different resolver is active | Write a session attribute and inspect the resolver/context |
| Cookie exists, but next request creates a new session | Test did not send the cookie, wrong cookie name, or cookie dropped by path/domain | Call `getResponseCookies().getFirst(...)` and send `.cookie(...)` |
| Response header exists, but next request does not restore | Header name mismatch or resolver not configured on the server | Inspect `WebSessionIdResolver` and request headers |
| Session attribute is null | Previous response hadn't finished saving, different repository/namespace, or serialization error | Consume the response, inspect Redis and the repository |
| Bind-to-controller test passes, server fails | Test bypasses real `WebSessionManager`/repository | Run `@SpringBootTest` or bind to an application context with full filters/handlers |
| `block()` hangs the test/application | Blocked the event loop or broken reactive composition | Return `Mono` and let `WebTestClient`/`StepVerifier` subscribe |
| `subscribe()` in controller causes missing response data | Work runs outside the request lifecycle | Chain operations with `map`, `flatMap`, `then` |
| Browser ignores cookie | Incorrect `Secure`, `SameSite`, `Domain`, `Path`, or HTTPS proxy setup | Inspect browser DevTools and cookie configuration |
| Header session ID leaks | Logged headers, overly broad CORS, or unsafe client credential storage | Mask logs, enforce TLS, restrict CORS, and consider `HttpOnly` cookies |
| Node B cannot see session created by A | Different Redis namespace/cluster/database | Compare repository configuration across nodes |
| Old cookie stops working after login | Session identifier was rotated | Capture the new identifier from the login response |
| Old session still visible in store after timeout | Physical cleanup can lag behind logical expiration | Check repository semantics and TTL, not just raw keys |

## 12. WebFlux Session Testing Checklist

Before considering round-trip tests complete, verify:

1. The application uses `WebSession` and the proper reactive repository, without confusing Servlet's `HttpSession` API.
2. `WebSessionManager` and `WebSessionIdResolver` are properly configured.
3. The first request actually modifies the session to trigger saving.
4. The test waits for the first response to complete before reading the cookie/header.
5. The identifier is taken from `getResponseCookies()` or `getResponseHeaders()`, never fabricated.
6. The second request sends back the exact extracted cookie or header.
7. The handler reads the attribute written during the first request.
8. Missing identifiers and expired/deleted identifiers are tested.
9. Cookies and headers are tested separately if the application supports both in different environments.
10. Integration tests use real Redis to verify the reactive repository.
11. Multi-node tests pass the identifier from node A to node B sharing the repository.
12. Logout/rotation tests confirm old identifiers do not restore the session.
13. Application code never calls `block()` or manual `subscribe()`.
14. Logs and assertion output never expose raw session IDs.

## 13. Practical Workflow

1. Enable `@EnableRedisWebSession` or configure the appropriate reactive repository.
2. Choose the resolver: cookie for browsers or header for intentional API clients.
3. Create a `POST` endpoint calling `exchange.getSession()` and writing a small attribute.
4. Create a `GET` endpoint reading the attribute via `WebSession`.
5. Write a `WebTestClient` test that sends the first request and consumes the response.
6. Extract `ResponseCookie` from `getResponseCookies()` or the identifier from response headers.
7. Send the second request using `.cookie(name, value)` or `.header(name, value)`.
8. Verify the attribute is restored.
9. Repeat with Redis Testcontainers and the real reactive repository.
10. Send the same identifier to another instance to verify session sharing.
11. Test missing, invalid, expired, logged-out, and rotated identifiers.
12. Verify cookie policy in real browsers and audit logs to protect identifiers.

In WebFlux, `WebSession` is accessed asynchronously via `Mono`. The first request mutates the session, and upon response commit the data is saved and a cookie or header identifier is issued. The client must extract that exact value from the response and send it again on the next request. `WebTestClient` lets you verify this cycle accurately; combining Redis integration tests and cross-instance requests validates the resolver, reactive repository, and Spring Session's state-sharing capabilities.

## References

- [Spring Session — WebSession Integration](https://docs.spring.io/spring-session/reference/web-session.html)
- [Spring Session — Reactive Redis Configuration](https://docs.spring.io/spring-session/reference/configuration/reactive-redis.html)
- [Spring Session API — WebSessionIdResolver](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/web/server/WebSessionIdResolver.html)
- [Spring Session API — CookieWebSessionIdResolver](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/web/server/CookieWebSessionIdResolver.html)
- [Spring Session API — HeaderWebSessionIdResolver](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/web/server/HeaderWebSessionIdResolver.html)
- [Spring Framework — WebTestClient](https://docs.spring.io/spring-framework/reference/testing/webtestclient.html)
- [Spring Framework — WebSession](https://docs.spring.io/spring-framework/reference/web/webflux-websession.html)
- [Project Reactor — Testing with StepVerifier](https://projectreactor.io/docs/core/release/reference/testing.html)
