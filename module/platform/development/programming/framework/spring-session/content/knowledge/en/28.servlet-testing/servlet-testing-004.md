# Creating a Session via an HTTP Request and Resending the Cookie on the Next Request

In a Spring application running on the Servlet stack, a session typically begins when a request calls `HttpServletRequest.getSession()` or when a component such as Spring Security needs to store state. With Spring Session, `SessionRepositoryFilter` replaces the Servlet container's in-memory session storage with a repository such as Redis or JDBC.

When the first request creates a session, the application writes attributes into `HttpSession`. At the end of the request, Spring Session saves the changes to the repository and sends the session ID cookie to the browser via the `Set-Cookie` header. On the next request, the browser sends back the cookie value in the `Cookie` header; Spring Session uses that ID to load the matching session from the repository. Testing must verify this entire HTTP round-trip, not just that a controller can call `getSession()`.

## 1. Session lifecycle across two HTTP requests

### 1.1. The first request creates the session

A request can create a session with:

```java
HttpSession session = request.getSession();
```

This behaves identically to `request.getSession(true)`: if the request does not already have a valid session, the Servlet API creates a new one. The application can write attributes:

```java
session.setAttribute("cartReference", "cart-42");
```

Spring Session wraps `HttpServletRequest`/`HttpSession` through `SessionRepositoryFilter`. The application still uses the familiar Servlet API, while the repository handles session storage. Depending on `FlushMode` and repository configuration, changes are persisted during processing or when the request finishes/response is committed.

### 1.2. The server sends the cookie using `Set-Cookie`

When a new session is created, Spring Session typically emits a header similar to:

```http
HTTP/1.1 200 OK
Set-Cookie: SESSION=<opaque-session-id>; Path=/; HttpOnly; Secure; SameSite=Lax
Content-Type: application/json
```

The common default cookie name in Spring Session is `SESSION`; the application can rename it using `CookieSerializer`. The value is a server-managed opaque identifier. Clients should not parse, fabricate, or modify this value.

The cookie may also include `Domain`, `Max-Age`, or other attributes depending on configuration. `Secure` instructs the browser to send the cookie only over HTTPS; `HttpOnly` prevents JavaScript from reading the cookie; and `SameSite` controls certain cross-site cookie-sending contexts.

### 1.3. The next request sends back the cookie

The browser does not send back a `Set-Cookie` header. It sends the cookie in the `Cookie` header:

```http
GET /session/current HTTP/1.1
Host: app.example.test
Cookie: SESSION=<opaque-session-id>
Accept: application/json
```

Spring Session uses `HttpSessionIdResolver` to extract the session ID from the request. The default cookie setup uses `CookieHttpSessionIdResolver`; the resolver locates the cookie and passes the ID to `SessionRepositoryFilter`. The repository looks up the session, restores the attributes, and exposes `HttpSession` to the controller and subsequent filters.

### 1.4. Lifecycle diagram

```mermaid
sequenceDiagram
    participant B as Browser/Test client
    participant F as SessionRepositoryFilter
    participant C as Controller
    participant R as Redis/JDBC repository
    B->>F: POST /session/start (no cookie yet)
    F->>C: Request with HttpSession wrapper
    C->>F: getSession(true), setAttribute
    F->>R: Save new session
    F-->>B: Response + Set-Cookie: SESSION=...
    B->>F: GET /session/current + Cookie: SESSION=...
    F->>R: findById(sessionId)
    R-->>F: Session and attributes
    F->>C: Request with restored session
    C-->>B: Response reads old attribute
```

What must be tested is that the attribute written on the first request can be read on the next request after the client resends the cookie. Simply checking `200 OK` statuses for both requests is not enough.

## 2. `getSession()`, `getSession(true)`, and `getSession(false)`

| Call | Behavior | Common use case |
|---|---|---|
| `getSession()` | Gets the current session or creates a new one | Flows that genuinely need to start session state |
| `getSession(true)` | Same as `getSession()` | Making the intent to allow creation explicit |
| `getSession(false)` | Only gets an existing session; returns `null` if absent | Reading optional state or checking if the request already has a session |

Example of an endpoint that only reads an existing session:

```java
@GetMapping("/session/current")
public SessionView current(HttpServletRequest request) {
    HttpSession session = request.getSession(false);
    if (session == null) {
        throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
    }

    String value = (String) session.getAttribute("probeValue");
    return new SessionView(value);
}
```

This endpoint does not create a new session when the cookie is missing or the session has expired. If you used `getSession()` here, a request without a cookie could accidentally create an empty session and hide a missing-cookie bug.

## 3. Example controller that creates and reads a session

The controller below creates a session on POST, stores a test value, and reads it back on GET. In a real application, endpoints must be protected by Spring Security and an appropriate CSRF policy.

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/session")
public class SessionProbeController {

    @PostMapping("/start")
    public SessionView start(HttpServletRequest request) {
        HttpSession session = request.getSession(true);
        session.setAttribute("probeValue", "created-by-first-request");
        session.setAttribute("visitCount", 1);
        return new SessionView("created-by-first-request", 1);
    }

    @GetMapping("/current")
    public SessionView current(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session == null) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
        }

        String value = (String) session.getAttribute("probeValue");
        Integer count = (Integer) session.getAttribute("visitCount");
        return new SessionView(value, count == null ? 0 : count);
    }

    public record SessionView(String value, int visitCount) {
    }
}
```

Do not return the session ID to the client just for testing. You can verify session continuity through the business attributes saved and restored. If internal diagnostics are needed, use a correlation ID or appropriately masked/hashed information, and never write raw session IDs to logs.

## 4. Configuring Spring Session cookies

### 4.1. Using `DefaultCookieSerializer`

You can configure the cookie name and attributes using `CookieSerializer`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieSerializer;
import org.springframework.session.web.http.DefaultCookieSerializer;

@Configuration
public class SessionCookieConfiguration {

    @Bean
    CookieSerializer cookieSerializer() {
        DefaultCookieSerializer serializer = new DefaultCookieSerializer();
        serializer.setCookieName("SESSION");
        serializer.setCookiePath("/");
        serializer.setUseHttpOnlyCookie(true);
        serializer.setUseSecureCookie(true);
        serializer.setSameSite("Lax");
        return serializer;
    }
}
```

`Secure=true` is appropriate when the public application always runs over HTTPS. In local HTTP environments, browsers may refuse to send Secure cookies; you can configure this separately for test/dev profiles without letting weak settings leak into production. If an OIDC flow needs cross-site cookies, check whether `SameSite=None; Secure` is required and test in real browsers.

### 4.2. The cookie name must match the tests

If you change the cookie name to `APP_SESSION`, tests must look for `APP_SESSION` rather than continuing to look for `SESSION`. Do not hardcode the cookie name across many tests; define a test constant or read the shared configuration.

### 4.3. Session cookies and session timeouts are two different things

A browser's session cookie may omit `Max-Age`, while the session in Redis/JDBC still has `maxInactiveInterval`. Conversely, a cookie may remain in the browser after the server has deleted the session. Therefore, a request sending an old cookie may fail to restore a session.

Tests must distinguish:

- No cookie present in the request.
- Cookie present, but the session ID does not exist in the repository.
- Session exists, but its inactivity timeout has elapsed.
- Session exists and is still valid.

## 5. Testing the cookie cycle with MockMvc

### 5.1. Why test through the filter chain?

`MockMvc` sends requests through Spring MVC and the Servlet filters registered in the test context. When Spring Session is properly configured, `SessionRepositoryFilter` participates in request handling, reads cookies, and writes response cookies.

A test that only invokes the controller directly or attaches `MockHttpSession` via `.session(...)` can test controller logic, but does not prove that the cookie serializer, resolver, and repository work. To test the HTTP contract, extract the cookie from the first response and send that exact cookie in the next request.

### 5.2. Test that extracts the cookie from the response and resends it

Example with a Spring Boot test where MockMvc and Spring Session Redis are configured in the application context:

```java
import static org.hamcrest.Matchers.is;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import jakarta.servlet.http.Cookie;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.test.web.servlet.MockMvc;

import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

@SpringBootTest
@AutoConfigureMockMvc
class SessionCookieFlowTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void createsSessionAndRestoresItFromCookieOnNextRequest() throws Exception {
        MvcResult first = this.mockMvc.perform(post("/session/start").with(csrf()))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.visitCount", is(1)))
            .andReturn();

        String setCookie = first.getResponse().getHeader(HttpHeaders.SET_COOKIE);
        assertNotNull(setCookie, "The first response should issue a session cookie");
        assertTrue(setCookie.contains("HttpOnly"));

        Cookie sessionCookie = first.getResponse().getCookie("SESSION");
        assertNotNull(sessionCookie, "The response should contain the configured session cookie");

        this.mockMvc.perform(get("/session/current").cookie(sessionCookie))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.value", is("created-by-first-request")))
            .andExpect(jsonPath("$.visitCount", is(1)));
    }
}
```

The test uses `spring-security-test` to add a CSRF token for POST when CSRF is enabled. If the application uses another cookie name, replace `SESSION` with the configured name. `getCookie` retrieves the cookie from the mock response; its value is sent back verbatim without decoding or fabrication.

### 5.3. Checking cookie headers and attributes

Beyond checking that the cookie exists, you can verify:

- `Path` matches the application.
- `HttpOnly` is enabled.
- `Secure` is present in HTTPS or Secure-configured test environments.
- `SameSite` fits the navigation flow.
- `Domain` is no broader than necessary.

`MockHttpServletResponse` exposes cookies via `getCookie` and the `Set-Cookie` header. Header formatting can differ between Servlet containers and the mock implementation; if you need to verify that browsers actually enforce `Secure`/`SameSite`, you need a browser integration test.

### 5.4. Testing a request without a cookie

```java
@Test
void requestWithoutCookieDoesNotRestorePreviousSession() throws Exception {
    this.mockMvc.perform(get("/session/current"))
        .andExpect(status().isUnauthorized());
}
```

The `current` endpoint uses `getSession(false)`, so it does not create a new session to replace the old one. If the Security filter chain or request cache creates a session before the controller runs, inspect the filter configuration and distinguish sessions created by Security from sessions created by the controller.

## 6. Testing with a real repository and Redis/JDBC

### 6.1. Why include integration tests?

A test using an in-memory repository can verify cookie/filter logic, but it does not prove that Redis serialization, TTL, JDBC schema, indexes, or store connectivity work. Include at least one integration test with a real repository in an isolated environment.

With Redis, Testcontainers can launch an isolated Redis instance for tests:

```java
import org.junit.jupiter.api.Test;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class RedisSessionCookieIntegrationTest {

    @Container
    static final GenericContainer<?> redis =
        new GenericContainer<>(DockerImageName.parse("redis:7.4-alpine"))
            .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.data.redis.host", redis::getHost);
        registry.add("spring.data.redis.port", () -> redis.getMappedPort(6379));
        registry.add("spring.session.redis.namespace", () -> "test:servlet-session");
    }

    // Inject MockMvc and execute the same create-cookie-read cycle.
}
```

The example assumes the project already has the Spring Session Redis, Redis starter, Spring Boot test, and Testcontainers dependencies. Property names must match the Spring Boot version in use. If the project configures via `@EnableRedisHttpSession`, ensure the annotation and properties do not produce two competing repository configurations.

### 6.2. Testing with JDBC

With `JdbcIndexedSessionRepository`, run tests against a database container or an isolated test database with the Spring Session schema applied. The test is similar: create a session, extract the cookie, resend the cookie, and verify attributes are restored. Add cleanup/timeout checks if the test needs to verify the JDBC lifecycle.

Never run tests that generate random sessions against a production database. Use a dedicated schema, disposable seed data, and post-test cleanup.

### 6.3. Inspecting the repository directly for diagnostics

You can inject `SessionRepository` in tests to confirm a session was stored, but do not let repository calls replace HTTP cookie checks. Both layers complement each other:

- HTTP tests prove cookies are issued and resent.
- Repository tests prove session IDs are saved/loaded properly in the store.

Do not include raw session IDs in assertion messages or CI logs if logs may be broadly shared.

## 7. Testing session sharing across multiple instances

### 7.1. Two instances sharing one repository

To verify that requests can move to another node, run two instances A and B pointing to a shared Redis/JDBC namespace or schema:

1. Send a session-creating request to A.
2. Extract the `SESSION` cookie from A's response.
3. Send the next request to B carrying that exact cookie.
4. Verify B reads the attribute written on A.
5. Update the session on B and send a subsequent request to A to verify changes are shared according to repository semantics.

Do not use two independent in-memory repositories. That test only proves two applications do not share sessions.

### 7.2. Same cookie but different repositories

If A and B use different Redis databases, namespaces, or JDBC schemas, the cookie can have the same name and value yet B will not find the session. The request will be treated as having no valid session. This is a misconfiguration if the goal is failover/session sharing.

If two applications should not share sessions, separate repositories are intentional and cookies should be scoped appropriately. Tests should clearly reflect the intended architecture.

### 7.3. Load balancers and affinity cookies

If sticky sessions are present, distinguish the load balancer's route cookie from Spring Session's `SESSION` cookie. Failover tests should:

- Create a session on node A.
- Retain both the session cookie and the route cookie.
- Mark A unhealthy or stop A.
- Send the next request with the old session cookie.
- Verify the load balancer routes to B and B restores the session.

An affinity cookie must never be treated as authentication evidence and does not replace a shared repository.

## 8. Session ID rotation, logout, and stale cookies

### 8.1. The session ID may change after login

Spring Security protects against session fixation by changing the session ID after authentication, depending on the session authentication strategy. The login response may emit `Set-Cookie` with a new ID. Clients must use the new cookie for subsequent requests.

In login tests, do not hold onto the pre-login cookie and assume it remains the current cookie. Always extract the latest cookie from the login response and resend it.

### 8.2. Logout and clearing the cookie

On logout, Spring Security normally invalidates `HttpSession`; Spring Session removes the data from the repository and the resolver sends an expired cookie. Tests should verify both outcomes:

- The old session ID can no longer be loaded by the repository.
- The logout response contains the appropriate expired cookie.

If you only assert a redirect to the logout success page, you may miss a session that was not deleted.

### 8.3. Stale cookies do not restore deleted sessions

After a session is deleted or expires, a browser may still send the old cookie. Spring Session looks up the ID, but the repository returns no valid session. `getSession(false)` returns `null`; if the endpoint calls `getSession(true)`, it may create a new session with a different ID. Therefore, tests must distinguish the old session no longer existing from a new session being inadvertently created.

## 9. Testing timeouts and cookie policies

### 9.1. Inactivity timeout

`maxInactiveInterval` defines the maximum inactivity duration. You can configure a short timeout in the test profile to verify session expiration without long waits. However, tests relying on `Thread.sleep` are slow and prone to flakiness; prefer a controllable clock if supported by the repository/test harness, or test repository expiry with an ample margin.

### 9.2. Cookie expiration and server-side expiration

Cookie `Max-Age` and session TTL are two separate mechanisms. A browser may discard a cookie before the server expires the session; the server may also delete the session before the cookie expires. Server-side tests should verify that the repository rejects expired session IDs, while browser tests verify cookie policy.

### 9.3. Secure and SameSite

MockMvc sends cookies directly per the test builder; it does not fully emulate browser rules for HTTPS, third-party cookies, SameSite, or domains. Use Selenium/Playwright or browser automation in an integration environment when you need to verify:

- `Secure` cookies are sent only over HTTPS.
- `HttpOnly` cookies are inaccessible from JavaScript.
- `SameSite` works with form POSTs and OIDC redirects/callbacks.
- `Domain`/`Path` do not leak cookies to out-of-scope hosts or applications.

## 10. Common testing pitfalls

| Symptom | Possible cause | How to inspect |
|---|---|---|
| First request succeeds but no cookie is returned | Session was never created, response was not committed, or filter is not registered | Check `getSession(true)`, `SessionRepositoryFilter`, and `Set-Cookie` |
| Every subsequent request creates a new session | Cookie is not sent, wrong name/path/domain, or resolver fails to read it | Check the `Cookie` request header and `CookieSerializer` |
| Test using `.session(MockHttpSession)` passes but browser fails | Test bypassed the cookie serializer/resolver | Extract the cookie from the first response and resend via `.cookie(...)` |
| Cookie is present but session attributes are null | Session was not saved, different repository, or serializer failure | Check repository, flush mode, serialization logs, and namespace |
| Node B cannot read sessions created by A | The two nodes use different stores/namespaces/schemas | Compare Redis/JDBC and cookie resolver configurations |
| Cookie is ignored by browser | `Secure`, `SameSite`, `Domain`, or `Path` mismatch | Inspect DevTools and HTTPS/proxy settings |
| Old cookie stops working after login | Session ID was rotated | Extract the latest cookie from the login response |
| Logout redirects correctly but session persists | Not invalidated or logout handler did not run | Inspect the repository and expired cookie |
| Test sends no cookie yet still has a session | Security request cache/CSRF or controller creates a session | Check the filter chain and `getSession()` calls |
| Redis test passes but JDBC fails | Schema, index, or repository configuration is incorrect | Run migrations/schema and check the JDBC repository |
| Timeout test is flaky | Sleep sits right on the TTL boundary or cleanup is asynchronous | Increase time margin; test expiry logic separately from physical cleanup |

## 11. Checklist for an HTTP session test

Before considering a test complete, verify:

1. The test context properly registers `SessionRepositoryFilter` and has only one session repository mechanism.
2. The first request genuinely invokes `getSession(true)` or a component that intentionally creates a session.
3. The first response includes `Set-Cookie` with the configured cookie name.
4. The cookie is extracted from the response rather than fabricating a fake session ID.
5. The next request sends the cookie in the `Cookie` header.
6. The controller uses `getSession(false)` when verifying a restored session.
7. Attributes written in the first request are read accurately in the subsequent request.
8. Tests check cookie attributes appropriate to the environment.
9. Integration tests use real Redis/JDBC to verify repository persistence.
10. Multi-node tests pass the cookie from node A to node B sharing a repository.
11. Logout/timeout tests verify the old ID can no longer restore the session.
12. Tests do not log raw cookies or session IDs.

## 12. End-to-end practical workflow

A concise testing workflow can be executed as follows:

1. Configure Spring Session Redis or JDBC and ensure the filter is registered before filters that need `HttpSession`.
2. Create a POST test endpoint that calls `getSession(true)` and writes a small attribute.
3. Send the first request with MockMvc and verify the status and `Set-Cookie` header.
4. Extract the cookie matching the configured name from the response.
5. Send the subsequent GET with `.cookie(sessionCookie)`.
6. Verify the endpoint reads the previous attribute via `getSession(false)`.
7. Send a request to another node sharing the repository and verify the same result.
8. Test missing cookies, stale cookies, logout, session timeouts, and ID rotation.
9. Run browser tests to verify `Secure`, `HttpOnly`, `SameSite`, `Domain`, and `Path`.
10. Run integration tests against isolated Redis/JDBC and verify post-test cleanup.

When the first request creates a session, Spring Session saves it to the repository and issues a cookie via `Set-Cookie`. The client sends the cookie value back in the `Cookie` header on the next request; `SessionRepositoryFilter` uses the resolver and repository to restore the same session. Testing by capturing the real cookie from the response and resending it through MockMvc proves both the HTTP contract and session save/load behavior, especially when the same cookie is passed to another instance sharing Redis or JDBC.

## References

- [Spring Session — HttpSession Integration](https://docs.spring.io/spring-session/reference/http-session.html)
- [Spring Session — Servlet API and SessionRepositoryFilter](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/web/http/SessionRepositoryFilter.html)
- [Spring Session — CookieHttpSessionIdResolver](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/web/http/CookieHttpSessionIdResolver.html)
- [Spring Session — DefaultCookieSerializer](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/web/http/DefaultCookieSerializer.html)
- [Spring Session — Redis Configuration](https://docs.spring.io/spring-session/reference/configuration/redis.html)
- [Spring Session — JDBC Configuration](https://docs.spring.io/spring-session/reference/configuration/jdbc.html)
- [Spring Framework — MockMvc](https://docs.spring.io/spring-framework/reference/testing/mockmvc.html)
- [Spring Security — Testing CSRF](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html)
