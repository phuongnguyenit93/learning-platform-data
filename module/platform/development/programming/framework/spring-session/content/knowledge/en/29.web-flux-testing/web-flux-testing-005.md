# Verifying Sessions Are Issued Only When Started

In Spring WebFlux, obtaining a `WebSession` does not mean a new session has been saved or a session cookie has been sent to the browser. WebFlux supports on-demand session creation: a request can call `exchange.getSession()` to read or inspect state, and if it neither starts the session nor adds attributes, no new session needs to be issued. Only when the session is started with `start()` or used in a way that transitions it to the started state does the `WebSession` manager persist the session at response commit and issue a session ID cookie as configured.

This behavior is important to avoid creating unnecessary sessions for read-only requests, public endpoints, or stateless APIs. If tests only check HTTP status without checking `Set-Cookie`, the application can accidentally issue sessions for every request. Conversely, if tests only use `MockWebSession` or mocked repositories, they may miss cookies sent too early or sessions not being saved after starting.

In `SPRING_SESSION`, WebFlux uses `WebSession` and a reactive session repository, distinct from Servlet's `HttpSession`. This lesson covers `WebSession`'s lazy lifecycle, start conditions, save/cookie-issuance timing, testing with `WebTestClient`, and distinguishing session lifecycle tests from Redis/JDBC repository tests.

## 1. `WebSession` Is Created on Demand

In WebFlux, a controller or handler can obtain the session from `ServerWebExchange`:

```java
exchange.getSession()
```

This method returns `Mono<WebSession>`. Because it is a reactive publisher, the session is resolved only when the flow is subscribed to. If the request carries a valid session ID cookie, the `WebSession` manager looks up the existing session via the session store. If there is no cookie or the session is no longer valid, the manager may create a new in-memory `WebSession` for the current request.

A newly created `WebSession` may remain in the unstarted state. Creating the object in memory merely gives the request a temporary place to read/write attributes. It does not necessarily create a Redis/JDBC record yet, nor does it necessarily ask the browser to store a new cookie.

Distinguishing the operations:

| Operation | Meaning | Necessarily issues a cookie for a new session? |
|---|---|---:|
| Calling `exchange.getSession()` | Retrieves or creates a `WebSession` for the exchange | No |
| Reading `session.getAttribute(...)` | Reads an attribute | No |
| Checking `session.isStarted()` | Inspects the started state | No |
| Calling `session.start()` | Explicitly starts the session | Can be saved and issue a cookie on response commit |
| Adding an attribute to `session.getAttributes()` | Starts the session per `WebSession` implementation semantics | Can be saved and issue a cookie on response commit |
| Calling `session.invalidate()` | Cancels the current session | Can cause the cookie to expire/be deleted in the response |

For a new session, merely obtaining the session to inspect it should not issue a session ID. Exact behavior of a specific `WebSession` implementation should be verified via contract and integration tests; `start()` is the explicit way to express that the application truly needs a session.

## 2. Lifecycle: Obtain, Start, Save, and Issue Session ID

A typical flow in WebFlux:

1. A request arrives at a WebFlux handler with or without a session cookie.
2. `WebSessionManager` resolves the session from `ServerWebExchange`.
3. If needed, the manager creates a new, unstarted `WebSession`.
4. The controller/handler reads attributes or decides whether session state is needed.
5. When the application calls `start()` or adds an attribute, the session transitions to started.
6. The request handler finishes and the response reaches the commit phase.
7. The `WebSession` manager invokes session saving via `WebSessionStore`/repository if the session needs to be saved.
8. The session ID resolver adds `Set-Cookie` to the response so the browser sends the ID back on subsequent requests.

```mermaid
sequenceDiagram
    participant B as Browser
    participant W as WebFlux handler
    participant M as WebSessionManager
    participant R as Reactive session repository
    B->>W: Request without session cookie
    W->>M: exchange.getSession()
    M-->>W: New WebSession, not started
    W->>W: Read state, add no attributes
    W-->>B: Response issues no session cookie
    Note over B,R: Another request starts a session
    B->>W: POST /session/start
    W->>M: exchange.getSession()
    M-->>W: New WebSession
    W->>W: session.start(); set attribute
    W-->>M: Handler completes
    M->>R: Save session on response commit
    R-->>M: Save complete
    M-->>B: Response + Set-Cookie session ID
```

Cookie issuance is typically tied to response commit, not when `getSession()` returns the object. Therefore, tests must wait for the response to complete before reading `Set-Cookie` or querying the repository.

## 3. `start()` and Adding Attributes

`WebSession` has lifecycle methods such as `isStarted()`, `start()`, `save()`, `invalidate()`, and `changeSessionId()`. For a new session, `start()` is the explicit way to request that the session be persisted. Adding an attribute to the attributes map is also a signal of session usage and can cause the session to start under standard implementations.

Example of a handler that only inspects the session without starting it:

```java
@RestController
@RequestMapping("/test/session")
public class SessionTestController {

    @GetMapping("/inspect")
    public Mono<Map<String, Object>> inspect(ServerWebExchange exchange) {
        return exchange.getSession().map(session -> Map.of(
                "started", session.isStarted(),
                "hasMarker", session.getAttributes().containsKey("marker")));
    }
}
```

When a request has no cookie, the endpoint retrieves a new `WebSession` to inspect. It neither calls `start()` nor adds attributes, so no new session needs to be issued.

Example of a handler that explicitly starts the session:

```java
@PostMapping("/start")
public Mono<Map<String, Object>> start(ServerWebExchange exchange) {
    return exchange.getSession().map(session -> {
        session.start();
        session.getAttributes().put("marker", "created");
        return Map.of("started", session.isStarted());
    });
}
```

If an endpoint's purpose is to store state in the session, starting the session and adding attributes must stay inside the returned reactive pipeline. Do not manually call `subscribe()` inside the controller and immediately return the response; doing so can run the write after response commit or outside request lifecycle management.

### 3.1. Adding an Attribute Can Automatically Start the Session

With standard `WebSession` implementations, adding an attribute is one way to start the session. Therefore, if a controller does:

```java
return exchange.getSession().map(session -> {
    session.getAttributes().put("cartId", cartId);
    return "saved";
});
```

then the new session can be saved and issue a cookie at response commit. If it only reads attributes or calls `getSession()` without mutating state, a new session can remain unstarted.

In business code, make intent explicit: if the endpoint truly needs state, set an attribute or call `start()`; if it only checks current session state, do not insert meaningless placeholder data just to obtain a session ID.

### 3.2. Do Not Confuse `start()` with Immediate Saving

`start()` marks the session as started. Persisting to the repository and updating the response cookie are normally coordinated by the `WebSession` manager at commit time. If the application calls `start()` but the response is canceled or the pipeline terminates with an error before commit, do not assume the session was saved successfully and the cookie reached the browser.

`save()` is a separate reactive API operation to save the session; if called directly, its `Mono<Void>` must be composed into the pipeline with error handling. In typical WebFlux applications, letting the `WebSession` manager handle saving in the response lifecycle keeps session persistence and response writing consistently ordered.

## 4. Session Cookies Are Issued Only When Needed

A session ID cookie is identifying data acting as a bearer credential: anyone holding a valid value can be recognized by the server as the same session, depending on authentication state and policy. Do not issue cookies for requests that do not need state because it:

- Creates unnecessary session records in Redis/JDBC.
- Increases key counts and expiration/cleanup work.
- Causes browsers to begin sending cookies on subsequent requests.
- Can affect caching and make responses user-specific.
- Increases CSRF surface if cookies are sent automatically.

When a session has not started, the response to a fresh request does not need a session ID `Set-Cookie`. When a session is started and saved successfully, the response can issue a cookie with attributes governed by `WebSessionIdResolver`/cookie configuration.

The default cookie name is typically `SESSION` in Spring Session WebFlux configurations, though you should check the actual configuration. Do not hard-code the default cookie name in tests if the application configures a different name.

Security attributes to verify separately:

- `Secure`: cookie is sent only over HTTPS.
- `HttpOnly`: JavaScript cannot read the cookie directly.
- `SameSite`: controls cookie sending in cross-site contexts.
- `Path` and `Domain`: restrict hosts/paths receiving the cookie.
- `Max-Age`/`Expires`: browser-side cookie lifetime; not identical to repository session TTL.

Do not treat "not issuing a cookie before start" as a substitute for secure cookie attributes. Once a session is issued, the cookie still needs protection fitting the application's threat model.

## 5. Checking Session State with WebTestClient

`WebTestClient` is the primary tool for testing WebFlux endpoints reactively. It can send requests, receive responses, assert status/headers/cookies/body, and await completion of reactive exchanges without manually subscribing inside controllers.

A test for a request that only resolves the session:

```java
@SpringBootTest
@AutoConfigureWebTestClient
class WebSessionStartTest {

    @Autowired
    WebTestClient client;

    @Test
    void doesNotIssueCookieWhenSessionIsOnlyInspected() {
        EntityExchangeResult<byte[]> result = client.get()
                .uri("/test/session/inspect")
                .exchange()
                .expectStatus().isOk()
                .expectBody()
                .jsonPath("$.started").isEqualTo(false)
                .jsonPath("$.hasMarker").isEqualTo(false)
                .returnResult();

        assertThat(result.getResponseHeaders()
                .getFirst(HttpHeaders.SET_COOKIE)).isNull();
    }
}
```

Tests must use a client/request carrying no cookies from earlier calls. `WebTestClient` does not automatically keep a cookie jar across independent requests, yet if you use a client with a cookie store or custom filter, create a new client or clear cookies to ensure the test represents a fresh browser. The test above assumes the endpoint issues no other cookies; if the application sets CSRF or tracking cookies, filter `Set-Cookie` headers by the exact session cookie name rather than asserting the entire header is absent.

Test verifying cookie issuance after starting the session:

```java
@Test
void issuesCookieAfterSessionIsStarted() {
    EntityExchangeResult<byte[]> result = client.post()
            .uri("/test/session/start")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .returnResult();

    String responseBody = new String(
            result.getResponseBody(), StandardCharsets.UTF_8);
    assertThat(responseBody).contains("\"started\":true");

    String setCookie = result.getResponseHeaders()
            .getFirst(HttpHeaders.SET_COOKIE);
    assertThat(setCookie).startsWith("SESSION=");
}
```

This test uses `EntityExchangeResult` to check both the body and headers of the same response. Add imports for `StandardCharsets`, `HttpHeaders`, and `EntityExchangeResult` in the test class. The cookie name `SESSION` must match the application's `WebSessionIdResolver`.

## 6. Minimal Test Endpoint Example

A test-only controller can expose three endpoints:

```java
@RestController
@RequestMapping("/test/session")
class WebSessionProbeController {

    @GetMapping("/inspect")
    Mono<Map<String, Object>> inspect(ServerWebExchange exchange) {
        return exchange.getSession().map(session -> Map.of(
                "started", session.isStarted(),
                "hasMarker", session.getAttributes().containsKey("marker")));
    }

    @PostMapping("/start")
    Mono<Map<String, Object>> start(ServerWebExchange exchange) {
        return exchange.getSession().map(session -> {
            session.start();
            session.getAttributes().put("marker", "created");
            return Map.of("started", session.isStarted());
        });
    }

    @GetMapping("/marker")
    Mono<Map<String, Object>> marker(ServerWebExchange exchange) {
        return exchange.getSession().map(session -> {
            Object marker = session.getAttribute("marker");
            return Map.of("marker", marker == null ? "missing" : marker);
        });
    }
}
```

Place these endpoints in a test configuration or test profile; never expose management/test probe endpoints publicly in production. If `POST` is protected by Spring Security CSRF, tests must send a CSRF token or use an intentional test security setup. Do not disable security globally just to test cookies.

## 7. Verifying the Session Is Saved and Read Back via Cookie

Checking `Set-Cookie` only proves the server issued a session ID. To prove the repository actually persisted the session, send that cookie back on the next request and verify the attribute is restored.

Example extracting the cookie from the first response:

```java
@Test
void readsStartedSessionOnNextRequest() {
    EntityExchangeResult<byte[]> result = client.post()
            .uri("/test/session/start")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .returnResult();

    String setCookie = result.getResponseHeaders()
            .getFirst(HttpHeaders.SET_COOKIE);
    assertThat(setCookie).isNotNull();
    assertThat(setCookie).startsWith("SESSION=");

    String cookiePair = setCookie.split(";", 2)[0];
    String sessionId = cookiePair.substring("SESSION=".length());

    client.get()
            .uri("/test/session/marker")
            .cookie("SESSION", sessionId)
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.marker").isEqualTo("created");
}
```

This is a simple example for cookie name `SESSION` and a single `Set-Cookie` header. With custom cookies, URL-encoded values, or multiple `Set-Cookie` headers, select the matching cookie by name via `getResponseHeaders().get(HttpHeaders.SET_COOKIE)` and parse cookie attributes carefully. Do not send the entire `Set-Cookie` response header as a `Cookie` request header; send only the name/value pair.

If the response has a cookie but the next request fails to read the marker, check:

- Was the session saved before the response completed?
- Were the cookie name/value sent back accurately?
- Does `WebSessionIdResolver` use the same cookie name/encoding?
- Does the reactive session repository use the right Redis namespace/JDBC tables?
- Can the serializer deserialize the attributes?
- Did the test accidentally target a different application context with a separate client/request?

## 8. Using a Real Spring Session Reactive Repository

WebFlux uses a reactive session abstraction. `WebSessionManager` works with `WebSessionStore`; Spring Session provides integration to store `WebSession` via a reactive session repository, such as Redis. With Redis, configuration typically uses `@EnableRedisWebSession` and a corresponding reactive Redis connection factory. For Spring Session versions supporting reactive JDBC or custom reactive repositories, verify the concrete repository; do not substitute a blocking JDBC repository inside `ReactiveSessionRepository` on the event loop.

Example Redis `WebSession` configuration:

```java
@Configuration
@EnableRedisWebSession(
        redisNamespace = "portal:web-session",
        maxInactiveIntervalInSeconds = 1800)
class ReactiveSessionConfiguration {
}
```

Annotation/attribute names and auto-configuration depend on the Spring Session version. Reactive Spring Session Redis requires a compatible `ReactiveRedisConnectionFactory`. Do not use Servlet configuration `@EnableRedisHttpSession` for WebFlux; that annotation configures `HttpSession` on the Servlet stack.

In tests, you can use Redis Testcontainers to verify:

- An unstarted session creates neither persistent records nor cookies.
- A started session is saved upon response commit.
- A subsequent request with the cookie reads the attributes.
- Invalidating deletes the session and expires the cookie per the resolver.
- Session timeout/TTL is set and expires according to the repository.
- Two application instances sharing the same namespace can read the same session if that is the intended design.

If a test only checks the `WebSession` lifecycle, an in-memory/mock store can suffice. Still, keep at least one integration test against a real repository to verify persistence and serialization behavior.

## 9. Checking the Repository Directly with StepVerifier

Reactive repositories return `Mono`/`Flux`; unit tests should not call `.block()` inside the application's reactive pipeline. In tests, you can use `StepVerifier` to confirm publishers complete and return expected results.

Conceptual example with `ReactiveSessionRepository`; compose create, save, and read into one publisher and run a single `StepVerifier`:

```java
StepVerifier.create(repository.createSession()
        .flatMap(session -> {
            session.setAttribute("test.marker", "ready");
            return repository.save(session)
                    .then(repository.findById(session.getId()));
        }))
    .assertNext(loaded -> assertThat(
            loaded.getAttribute("test.marker")).isEqualTo("ready"))
    .verifyComplete();
```

Generic types and repository APIs must match your Spring Session version. Testing the repository directly does not test whether the `WebSession` manager issues cookies; that is the responsibility of HTTP integration tests.

## 10. Testing That No Cookie Is Issued When Only Resolving the Session

To directly test "issued only when started," use a fresh request without a session cookie hitting an endpoint that only resolves the session:

```java
@Test
void lookupAloneDoesNotCreateSessionCookie() {
    client.get()
            .uri("/test/session/inspect")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().doesNotExist(HttpHeaders.SET_COOKIE);
}
```

You can also assert `started=false` in the body. However, the header assertion directly proves the response does not issue a session cookie. If the application has other cookies such as CSRF or tracking cookies, do not assert the entire `Set-Cookie` header is absent; check the exact session cookie name using `expectCookie().doesNotExist("SESSION")` or filter `Set-Cookie` by name.

Tests must use a clean browser context. If a request carries a cookie from an existing session, the server may recognize the old session and behave differently from a fresh unstarted session. Do not mix "new unstarted session" tests with "read existing session" tests.

## 11. Testing Cookie Issuance After `start()`

To verify that a session is issued only after starting, tests should compare two independent responses:

| Case | Endpoint | What to verify |
|---|---|---|
| Resolve without starting | `GET /test/session/inspect` | `started=false`, no new session cookie |
| Explicit start | `POST /test/session/start` | `started=true`, response contains session cookie |
| Add attribute | Endpoint writes marker to attributes | Session is saved and cookie is issued |
| Read back with cookie | `GET /test/session/marker` with cookie from prior response | Marker is restored |
| Invalidate | Endpoint invalidates session | Session is no longer restored; cookie is expired per resolver |

Example checking cookie by name:

```java
client.post()
        .uri("/test/session/start")
        .exchange()
        .expectStatus().isOk()
        .expectCookie().exists("SESSION");
```

If tests need to verify cookie flags, use the matching cookie assertions or inspect `Set-Cookie` headers to verify `HttpOnly`, `Secure`, `SameSite`, `Path`, and `Max-Age`. Expected attributes must come from the application configuration rather than enforcing identical values across every deployment.

## 12. Testing `save()` and Response Commit

WebFlux is reactive, so invoking a method does not mean the operation has already run. `WebSession.save()` returns `Mono<Void>`. If the application calls it directly, compose that publisher:

```java
return exchange.getSession()
        .flatMap(session -> {
            session.start();
            session.getAttributes().put("marker", "value");
            return session.save();
        })
        .then(ServerResponse.ok().build());
```

In most controllers, calling `save()` manually is unnecessary because the `WebSession` manager saves automatically at response commit. The snippet above illustrates only that explicit `save()` calls must be chained into the reactive pipeline. Never call `session.save().subscribe()` and continue returning the response; doing so detaches saving from the request lifecycle and can cause the response to issue cookies out of sync with persistence.

When testing commit behavior, wait for `.exchange()` to finish before inspecting cookies or the repository. If saving fails, the response may terminate with an error instead of issuing a valid cookie. Add a datastore-unavailable test to confirm the application does not return a false success when a session fails to persist, according to the application's error policy.

## 13. Distinguishing New, Existing, and Invalid Sessions

Three states need separate tests:

1. **No cookie:** the manager may create a new unstarted `WebSession`. If no state is used, no cookie is issued.
2. **Valid cookie:** the manager restores the persisted session. The session is already started; the controller reads attributes. Issuing a new cookie is not strictly required if the ID does not change.
3. **Expired/invalid cookie:** the manager cannot restore a matching session and may create a new `WebSession`. The old cookie must never be treated as valid authentication.

If an endpoint only reads the session, a test with a valid cookie may not receive a new `Set-Cookie` yet still read the existing session. That differs from testing a cookie-less request and a new unstarted session.

Do not rely on "no `Set-Cookie`" as the sole proof that the server created no session object. To verify lazy lifecycle behavior, combine appropriate body/state assertions, cookie assertions, and repository assertions.

## 14. Invalidation and Cookie Expiration

When `session.invalidate()` is called, the session is marked invalid and the repository must delete the session. The session ID resolver may add an expired cookie to the response so the browser stops sending the old ID.

Example endpoint:

```java
@PostMapping("/invalidate")
Mono<Void> invalidate(ServerWebExchange exchange) {
    return exchange.getSession()
            .flatMap(WebSession::invalidate);
}
```

The `invalidate()` API returns `Mono<Void>` in WebFlux. Return this publisher to the framework so session deletion finishes before the response ends.

Tests should verify:

- The invalidate request completes with the expected status.
- The session cookie is deleted/expired with `Max-Age=0` or a past `Expires` per the resolver.
- A subsequent request using the old cookie fails to restore the deleted session.
- If the subsequent request does not start a new session, it does not issue a new session cookie.

Do not require the cookie to be "absent" in a logout response; the standard behavior is usually sending an expiration cookie so the browser removes the stored cookie.

## 15. Testing Session Timeout and TTL

Repository session timeout and cookie lifetime are two related but distinct configurations. `WebSession` has `maxIdleTime`/max inactive interval depending on the API/version; the repository stores the corresponding TTL or expiration. The cookie may be a session cookie with no `Max-Age`, or a persistent cookie with an explicit lifetime.

Timeout tests should:

1. Configure a short idle timeout in the test profile.
2. Start a session and save a marker.
3. Verify the cookie is issued.
4. Wait past the expiration time or drive a controllable clock if the implementation supports it.
5. Send a request with the old cookie.
6. Verify the session is no longer restored and attributes are gone.

Avoid long `Thread.sleep` calls in unit tests. Use a controllable clock if supported by the repository, or integration tests with short timeouts and bounded polling. Redis expiration may not be cleaned up at the exact millisecond TTL reaches zero; tests should leave margin and distinguish TTL expiration from key cleanup/notifications.

## 16. Testing WebSession in WebFlux Security

Spring Security WebFlux can store `SecurityContext` in `WebSession` depending on `ServerSecurityContextRepository` and session policy. When using session-based login, an authenticated request can start the session and cause the response to issue a cookie. When configured as stateless, having a `WebSession` does not mean `SecurityContext` is stored in it.

Security tests should distinguish:

- Anonymous request that only resolves `WebSession` without starting it: no new session cookie is issued if no other component initializes a session.
- Successful Form/OIDC login: the security context is stored and a local session cookie is issued.
- Subsequent request with the cookie: the principal is restored.
- Logout: context/session is deleted and the cookie is expired.
- CSRF: `POST` is protected according to the reactive CSRF repository configuration.

Spring Security test support for WebFlux includes `SecurityMockServerConfigurers`, such as `mockUser()` and `csrf()`. These postprocessors synthesize a security context for tests; they do not prove the login protocol or session repository persistence. To test sessions after login, run a real integration flow and use the cookie from the response.

## 17. Testing Reactive Code Properly

Do not call `.block()` or `.subscribe()` inside reactive controllers/services just to make tests easier. Return `Mono`/`Flux` and let WebFlux subscribe at the proper lifecycle point. In unit tests, use `StepVerifier`; in HTTP tests, use `WebTestClient`.

Example checking whether a publisher emits started state:

```java
StepVerifier.create(sessionService.startAndMark())
        .assertNext(state -> assertThat(state.started()).isTrue())
        .verifyComplete();
```

This example assumes the service returns a publisher containing the result. Real tests should avoid accessing sessions via static thread-locals or retaining `WebSession` after the request ends. `WebSession` belongs to the request lifecycle; never use that object on a background thread after response commit.

### 17.1. Do Not Run Blocking Redis/JDBC on the Event Loop

Reactive session repositories require reactive I/O. If a blocking JDBC repository is used on the WebFlux event loop, requests can block and degrade throughput. If a datastore/driver lacks reactive support, run blocking work on an appropriate scheduler and re-evaluate the architecture; never wrap a blocking call in `Mono.just(...)` and treat it as non-blocking.

Unit tests for reactive services can use mock publishers; integration tests must confirm the repository implementation genuinely fits the reactive runtime.

## 18. Distinguishing In-Memory Mocks from Real Repositories

| Approach | What it verifies | What it cannot prove alone |
|---|---|---|
| Unit test with `WebSession`/fake store | Logic deciding start, attributes, and invalidation | Cookie resolver, real Redis/JDBC persistence |
| `MockServerWebExchange` | Handler reading/writing exchange/session per test setup | Full HTTP response cookie lifecycle without wiring a real manager/store |
| `WebTestClient` with application context | WebFlux handlers, `WebSession` manager, and response cookies in test config | Redis durability/cluster behavior if the store is in-memory |
| `WebTestClient` + Redis Testcontainers | Cookies, filters/web handlers, reactive repository persistence | Full production cluster/failover behavior if tests use a single Redis node |
| Multi-instance integration test | Sessions shared across nodes per cookie/repository config | Real IdP/browser behavior without end-to-end browser tests |

A test using a mock session store can verify `start()` was called, but cannot prove Spring Session Redis issues cookies properly. A `WebTestClient` test with an in-memory store can verify the HTTP lifecycle, but cannot prove Redis serialization or TTL.

## 19. Common Pitfalls and How to Fix Them

| Symptom | Possible cause | Resolution |
|---|---|---|
| Request only calls `getSession()` yet still issues a cookie | Other code adds an attribute or calls `start()`; a filter/security component starts the session | Search all session mutations and identify which component creates state |
| Session started but response has no cookie | Response errored/canceled before commit, resolver not configured, or save failed | Check the reactive chain, response commit, resolver, and repository logs |
| Cookie present, but next request does not see session | Repository did not save, wrong namespace, cookie not sent, or serializer error | Check `Set-Cookie`, request `Cookie`, repository, and serializer |
| Test always sees cookie even when endpoint does not mutate | Client reuses an old cookie or a fixture created a session | Use a fresh request/browser context and clear cookies before the test |
| Test does not see cookie after `start()` | Different cookie name, response commit incomplete, or session save error | Check cookie configuration and wait for the exchange to finish |
| Attribute not persisted | Code did not re-set object per `SaveMode` or session not started | Add attribute explicitly and verify `isStarted()` |
| `Mono` test never runs | Publisher not subscribed/composed into the response | Return the publisher to WebFlux or use `StepVerifier` in tests |
| Calling `subscribe()` in controller causes flaky tests | Side effect detached from request lifecycle | Compose operations into the chain instead of subscribing manually |
| Logout does not clear cookie | Invalidate publisher not composed or resolver does not expire cookie | Return `session.invalidate()` and check response cookie expiration |
| Flaky timeout tests | Sleep shorter than TTL/Redis cleanup delay | Use short timeout with margin, bounded polling, or test clock |
| WebFlux event loop blocked | Blocking JDBC/repository used on reactive path | Use a reactive repository or isolate blocking work on a proper scheduler |

## 20. Essential Test Matrix

| Scenario | Input | Key assertion |
|---|---|---|
| New request only resolves session | No cookie, call `getSession()` | New session not started; no session `Set-Cookie` |
| Read non-existent attribute | No cookie, only `getAttribute` | Does not start session and issues no cookie |
| Explicit start | No cookie, call `start()` | `isStarted=true`; cookie issued after response commit |
| Add attribute | No cookie, `attributes.put` | Session started, saved, and issues cookie per implementation |
| Cookie round-trip | Resend cookie from start response | Repository restores attribute |
| Existing session read-only | Send valid cookie, read only | Attribute exists; new cookie not required if ID unchanged |
| Invalid cookie | Send non-existent/expired ID | Old session not restored; request treated as new session |
| Invalidate | Valid cookie, call invalidate | Repository deletes session; response expires cookie |
| Save error | Datastore unavailable on commit | Request does not report false success; error handled per policy |
| TTL expiration | Wait past idle timeout | Old cookie fails to restore expired session |
| Security login | Execute login flow | `SecurityContext` saved in local `WebSession` and cookie issued |
| Stateless endpoint | Stateless security, no session mutation | No unintended session cookie issued |
| Two instances | Start on A, read cookie on B | B restores session if sharing reactive repository/namespace |

Tests for "existing session read-only" must distinguish not issuing a new cookie from having no cookie. The browser already sent the cookie in the request; the response may not need to resend `Set-Cookie` if the session ID has not changed.

## 21. Practical Testing Workflow

When verifying that WebFlux issues sessions only after starting:

1. Confirm the application uses WebFlux `WebSession`, not Servlet `HttpSession`.
2. Start the test with a fresh request carrying no session cookie.
3. Create an endpoint/test handler that only calls `exchange.getSession()` and reads `isStarted()`.
4. Verify the response contains no session cookie under the configured cookie name.
5. Create another endpoint that calls `session.start()` or adds an attribute.
6. Wait for response commit via `WebTestClient.exchange()` and confirm the session cookie is issued.
7. Send back that exact cookie on the next request and verify the attribute is restored.
8. Repeat against a real reactive repository like Redis to check persistence/serialization.
9. Test invalidation, cookie expiration, TTL, and datastore save failures.
10. If using Spring Security, test login/logout/CSRF separately; do not infer security behavior from a simple session test.
11. If running multiple instances, create a session on node A and restore it on node B with the same cookie.
12. Inspect response headers and repository state to distinguish start, save, cookie resolver, and datastore errors.

`WebSession` in WebFlux is designed to be created on demand. Merely calling `exchange.getSession()` to read or inspect state should not automatically issue a session cookie for a new, unstarted session. Once the application calls `start()` or adds an attribute, the `WebSession` manager can save the session on response commit and send the session ID to the browser. Proper tests must observe `isStarted()`, `Set-Cookie`, cookie round-trips, and repository state; use `WebTestClient` for the HTTP lifecycle, `StepVerifier` for reactive publishers, and Redis/JDBC integration tests for real persistence.
