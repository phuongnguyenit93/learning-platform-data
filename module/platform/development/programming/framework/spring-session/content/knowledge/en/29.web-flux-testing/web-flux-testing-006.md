# Rotating Session ID, Invalidating, and Restoring State on Subsequent Requests

In a Spring WebFlux application using Spring Session, a session is accessed through the `WebSession` API. The session ID is sent via a cookie or another resolver mechanism; session data is persisted in a `ReactiveSessionRepository`, such as reactive Redis. To properly verify the session lifecycle, tests must send sequential HTTP requests: create state, rotate the session ID, read back state with the new ID, invalidate the session, and verify the subsequent request can no longer see the old data.

The key point is that every request has its own lifecycle. Never retain the `WebSession` object from a previous request and reuse it in the next request. The subsequent request must send the session ID via cookie so `WebSessionManager` loads the session from the repository. This proves the data was persisted and can be restored across request boundaries.

## Objectives

After this lesson, you will be able to:

- Explain how WebFlux resolves a session ID and loads `WebSession`.
- Rotate the session ID using `WebSession.changeSessionId()` and verify attributes are preserved.
- Verify the cookie is updated after the ID changes.
- Invalidate a session and confirm the old ID can no longer access the data.
- Distinguish state restored from the repository from an in-memory session object within a request.
- Use `WebTestClient` with a full application context and a real repository to verify the lifecycle.
- Test cookie errors, repository errors, timeouts, and subsequent requests.

## 1. Components in the WebFlux Session Lifecycle

Spring WebFlux uses `WebSession` instead of `HttpSession`. Spring Session integrates into WebFlux through these components:

| Component | Role |
|---|---|
| `WebSession` | Reactive API for attributes, ID, timeout, ID rotation, and invalidation |
| `WebSessionManager` | Retrieves the session for the current request, creates a new session when needed, and coordinates the store/resolver |
| `WebSessionIdResolver` | Reads the session ID from the request and writes or removes the ID on the response |
| `WebSessionStore` | Store contract used by WebFlux to create, retrieve, update, and remove sessions |
| `SpringSessionWebSessionStore` | Adapter connecting `WebSessionStore` to a Spring Session repository |
| `ReactiveSessionRepository` | Reactive contract to create, find, save, and delete `Session` |
| Reactive backend | Where session data is stored; e.g., reactive Redis or a custom reactive repository |

Overview flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant M as WebSessionManager
    participant I as WebSessionIdResolver
    participant W as WebSessionStore
    participant R as ReactiveSessionRepository
    participant D as Shared store
    participant H as WebFlux handler
    C->>M: Request with session ID cookie
    M->>I: Resolve ID
    I-->>M: ID or no ID
    M->>W: retrieveSession(ID)
    W->>R: findById(ID)
    R->>D: Read session
    D-->>R: Session data
    R-->>W: Session or empty
    W-->>M: WebSession
    M->>H: Supply WebSession
    H->>H: Read/write or change ID
    H-->>M: Reactive chain completes
    M->>W: Save/remove changes
    W->>R: save/deleteById
    R->>D: Write changes
    D-->>R: Complete
    M->>I: Update or expire cookie
    I-->>C: Response
~~~

The diagram illustrates responsibility boundaries. When cookies are created, sessions are saved, and cookies are deleted depends on the state of `WebSession`, the resolver, and the repository. Handlers should return `Mono`/`Flux` so WebFlux tracks the entire operation.

## 2. How Is WebSession Created and Restored?

A handler calls `exchange.getSession()` to obtain `Mono<WebSession>`. If the request has a valid cookie and the repository finds the session, the manager returns that session. If there is no ID or the ID is no longer valid, the manager can create a new session when the handler requests it.

Example reading an attribute:

~~~java
@GetMapping("/session/state")
Mono<String> readState(ServerWebExchange exchange) {
    return exchange.getSession()
            .map(session -> {
                String state = session.getAttribute("workflowState");
                return state == null ? "EMPTY" : state;
            });
}
~~~

`getSession()` always provides a `WebSession`, so a request without a cookie may create a new session. This fits handlers intending to start a new session, while tests for "old session not found" should check attributes or session state instead of assuming no session object exists.

Do not call `block()` inside a handler to obtain the session synchronously. Do not call `subscribe()` manually to save attributes and return a response before the work completes. Chain operations into the reactive pipeline and return the publisher to the framework.

## 3. Rotating the Session ID with changeSessionId()

`WebSession.changeSessionId()` returns `Mono<Void>`. Upon completion, the session currently used by the request has a new ID. Session attributes continue to belong to the same logical session; this operation does not mean creating an empty session and discarding old data.

ID rotation is typically needed in situations such as:

- After a user successfully authenticates.
- When elevating privileges or switching to a different security context.
- When the application needs to mitigate session fixation risks.
- When a security workflow requires rotating the session identifier credential.

Handler example:

~~~java
@PostMapping("/session/rotate")
Mono<String> rotateSessionId(ServerWebExchange exchange) {
    return exchange.getSession()
            .flatMap(session ->
                    session.changeSessionId()
                            .then(Mono.fromSupplier(session::getId)));
}
~~~

`then(Mono.fromSupplier(...))` ensures the ID is read only after the ID rotation operation completes. If `session.getId()` is evaluated before the publisher runs, the test or handler could capture the old ID.

Issuing the new ID cookie is coordinated by `WebSessionManager` and `WebSessionIdResolver` during the response lifecycle. Do not set cookies manually in a handler; doing so easily creates mismatches between the ID in the repository and the ID the browser sends.

## 4. Rotating the ID Must Preserve Session State

Suppose a session currently holds:

~~~text
Session ID: old-id
workflowState = "PAYMENT_PENDING"
cartReference = "cart-42"
~~~

After `changeSessionId()`, the expected result is:

~~~text
Session ID: new-id
workflowState = "PAYMENT_PENDING"
cartReference = "cart-42"
~~~

The ID changes while the application state of the same session is preserved. The repository and store are responsible for persisting the session under the new ID according to implementation semantics; the resolver issues the new ID to the client.

Tests must verify both:

1. The cookie in the response changes ID.
2. The next request sending the new cookie reads back the prior attributes.

Merely checking that the ID values differ is not enough. If attributes are lost during ID rotation, the rotation fails its purpose of preserving the login session or workflow.

## 5. What Does Invalidate Mean?

`WebSession.invalidate()` returns `Mono<Void>` and renders the current session no longer valid. Spring Session instructs the store/repository to delete or invalidate session data; the resolver is also coordinated to expire the session ID in the response.

Example:

~~~java
@PostMapping("/session/invalidate")
Mono<Void> invalidate(ServerWebExchange exchange) {
    return exchange.getSession()
            .flatMap(WebSession::invalidate);
}
~~~

Once invalidation completes:

- The old session cannot continue to be used as a valid session.
- Subsequent requests carrying the old ID must not restore old attributes.
- The response may issue an expired cookie so the browser stops sending that ID.
- Subsequent requests may create a new session if the handler calls `getSession()`.

Cookie expiration and session deletion are two separate things. A custom client can still resend an old cookie after the server issues an expire directive. Therefore, the server must reject the invalidated ID even if a client deliberately resends it.

## 6. Test Endpoints for State and Lifecycle

To illustrate, create a small controller in a test fixture or use equivalent business endpoints. Do not ship this debug endpoint to production.

~~~java
@RestController
@RequestMapping("/probe")
class WebSessionProbeController {

    @PostMapping("/state")
    Mono<String> writeState(
            ServerWebExchange exchange,
            @RequestBody String value) {
        return exchange.getSession()
                .map(session -> {
                    session.getAttributes().put("workflowState", value);
                    return "saved";
                });
    }

    @GetMapping("/state")
    Mono<String> readState(ServerWebExchange exchange) {
        return exchange.getSession()
                .map(session -> {
                    String value =
                            session.getAttribute("workflowState");
                    return value == null ? "EMPTY" : value;
                });
    }

    @PostMapping("/rotate")
    Mono<String> rotate(ServerWebExchange exchange) {
        return exchange.getSession()
                .flatMap(session -> session.changeSessionId()
                        .then(Mono.fromSupplier(session::getId)));
    }

    @PostMapping("/invalidate")
    Mono<ResponseEntity<Void>> invalidate(ServerWebExchange exchange) {
        return exchange.getSession()
                .flatMap(session -> session.invalidate()
                        .thenReturn(ResponseEntity.noContent().build()));
    }
}
~~~

The handlers return publishers instead of manually subscribing. When the response finishes, WebFlux/Spring Session manages saving the session per the request lifecycle. In tests with Spring Security, `POST` endpoints must satisfy the application's authentication/CSRF policy.

## 7. Setting Up WebTestClient with a Full Application Context

`WebTestClient` is the WebFlux test client. To verify Spring Session integration, use a configuration that loads the full application context and the reactive filter chain.

With Spring Boot:

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class WebSessionLifecycleIntegrationTest {

    @Autowired
    WebTestClient client;
}
~~~

`RANDOM_PORT` starts a real server in tests so requests flow through the real WebFlux pipeline. If using a mock web environment, ensure `WebTestClient` is bound to the application context and all required WebFlux/Spring Session components are loaded.

Do not use only `WebTestClient.bindToController(...)` for tests that need to verify the repository and cookie resolver. Binding directly to a controller is useful for unit handler tests, but does not automatically load the application's full session configuration.

To test persistence, configure an appropriate test repository:

- A reactive Redis test instance for `ReactiveRedisSessionRepository` or whichever reactive Redis repository is used.
- An in-memory reactive repository for verifying basic wiring and lifecycle within a single application context.
- For cross-instance sharing requirements, two application contexts must share the same backend.

Do not use an in-memory repository to conclude that sessions survive restarts or can be read by another instance.

Note on JDBC: the standard Spring Session JDBC repository serves the Servlet model and blocking storage APIs; it does not directly implement `ReactiveSessionRepository` to drop straight into WebFlux. If a WebFlux application needs to store sessions in a relational database, it needs an appropriate reactive repository, typically based on R2DBC or an explicitly designed adapter. Do not run blocking JDBC directly on the event loop.

## 8. Reading the Session Cookie from the Response

Spring Session WebFlux typically uses the session cookie name `SESSION` by default, though an application can rename it via `WebSessionIdResolver`. Tests must read the cookie matching the actual configuration.

Example capturing the cookie:

~~~java
EntityExchangeResult<String> result = client.post()
        .uri("/probe/state")
        .bodyValue("PAYMENT_PENDING")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class)
        .returnResult();

ResponseCookie cookie =
        result.getResponseCookies().getFirst("SESSION");

assertThat(cookie).isNotNull();
String sessionId = cookie.getValue();
~~~

`getResponseCookies()` returns cookies parsed from the response. If the application uses a different cookie name, replace `SESSION` with the name configured on the resolver. Do not log session ID values in test reports or CI output; keep them only in local test variables.

The next request resends the cookie:

~~~java
client.get()
        .uri("/probe/state")
        .cookie("SESSION", sessionId)
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class)
        .isEqualTo("PAYMENT_PENDING");
~~~

This is the critical request boundary: the test sends only the cookie ID, without keeping the `WebSession` object from the previous request.

## 9. Complete Test: Write State, Rotate ID, and Restore on Next Request

The example below shows a full sequence of requests. Each part can be split into smaller tests if you want to isolate failures.

~~~java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class WebSessionLifecycleIntegrationTest {

    @Autowired
    WebTestClient client;

    @Test
    void rotatesIdAndRestoresStateOnNextRequest() {
        EntityExchangeResult<String> write = client.post()
                .uri("/probe/state")
                .contentType(MediaType.TEXT_PLAIN)
                .bodyValue("PAYMENT_PENDING")
                .exchange()
                .expectStatus().isOk()
                .expectBody(String.class)
                .returnResult();

        ResponseCookie initialCookie =
                write.getResponseCookies().getFirst("SESSION");
        assertThat(initialCookie).isNotNull();
        String oldId = initialCookie.getValue();

        EntityExchangeResult<String> rotate = client.post()
                .uri("/probe/rotate")
                .cookie("SESSION", oldId)
                .exchange()
                .expectStatus().isOk()
                .expectBody(String.class)
                .returnResult();

        String returnedId = rotate.getResponseBody();
        ResponseCookie rotatedCookie =
                rotate.getResponseCookies().getFirst("SESSION");

        assertThat(returnedId).isNotBlank().isNotEqualTo(oldId);
        assertThat(rotatedCookie).isNotNull();
        assertThat(rotatedCookie.getValue()).isEqualTo(returnedId);

        client.get()
                .uri("/probe/state")
                .cookie("SESSION", returnedId)
                .exchange()
                .expectStatus().isOk()
                .expectBody(String.class)
                .isEqualTo("PAYMENT_PENDING");
    }
}
~~~

This is an illustrative pattern; tests need Spring Boot Test, WebFlux test support, and AssertJ/JUnit dependencies per the project's stack. If Spring Security enables CSRF, add reactive CSRF test configuration for `POST` requests, such as `SecurityMockServerConfigurers.csrf()` according to your Spring Security version. If the endpoint requires login, add an appropriate test principal.

Do not inspect only the response body of `/probe/rotate`. The final `GET` step is what proves the previous attribute is restored from the repository using the new session ID.

## 10. Verifying the Old ID No Longer Restores the Session

After ID rotation, the client should not keep using the old ID. Tests can send a request with the old cookie and confirm the data is no longer accessible:

~~~java
client.get()
        .uri("/probe/state")
        .cookie("SESSION", oldId)
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class)
        .isEqualTo("EMPTY");
~~~

Because the handler calls `getSession()`, a request with an invalid ID may receive a new session and return `EMPTY`. The response may issue a new cookie for this fresh session; tests should not confuse that new cookie with the old session.

Depending on the repository and implementation semantics, the old ID may be deleted immediately upon rotation or unmapped from the new session. What must be verified at the application layer is that the old ID cannot read the rotated session's data. Avoid asserting directly on internal Redis key names unless necessary.

## 11. Testing Invalidate and Subsequent Requests

Once you have the new ID, send an invalidate request:

~~~java
client.post()
        .uri("/probe/invalidate")
        .cookie("SESSION", newId)
        .exchange()
        .expectStatus().isNoContent();
~~~

The example endpoint explicitly returns `204 No Content` via `ResponseEntity.noContent()`. When testing other endpoints, align status expectations with the actual HTTP contract.

Next, resend the old cookie:

~~~java
client.get()
        .uri("/probe/state")
        .cookie("SESSION", newId)
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class)
        .isEqualTo("EMPTY");
~~~

The `EMPTY` result confirms the invalidated session is not restored. Because `getSession()` may create a new session, the test verifies the old data is gone rather than asserting the server created no new session object.

If you want to verify the response expires the cookie, check that the response cookie has `Max-Age=0` or an expiration date in the past according to the serializer's output. Specific cookie attributes can vary across resolvers and versions; prefer checking expiration semantics rather than comparing the entire header against a rigid string.

## 12. What Does Restoring State on Subsequent Requests Mean?

Two cases must be distinguished:

**After ID rotation:** it is still the same logical session. Attributes such as `workflowState` must be retained, and a subsequent request using the new ID must read the saved value.

**After invalidation:** the old session has been invalidated. A subsequent request may create a new session, yet the old session's data must not be automatically restored. If business requirements call for resuming a workflow after logout or session expiration, load state from an authoritative business source, such as a database by `workflowId`, after verifying access permissions.

Do not use the session repository as durable long-term business storage. Sessions can expire, be invalidated, be deleted, or be lost under operational policies. A workflow that must survive logout, restarts, or multiple days should have its own business record.

## 13. Customizing WebSessionIdResolver and Cookies

`WebSessionIdResolver` determines where the session ID is read from and how it is issued/cleared. With a cookie resolver, you can customize the cookie name and attributes:

~~~java
@Bean
WebSessionIdResolver webSessionIdResolver() {
    CookieWebSessionIdResolver resolver =
            new CookieWebSessionIdResolver();
    resolver.setCookieName("APPSESSION");
    resolver.addCookieInitializer(cookie -> cookie
            .path("/")
            .httpOnly(true)
            .secure(true)
            .sameSite("Lax"));
    return resolver;
}
~~~

Tests must use `APPSESSION` instead of `SESSION`. Also check:

- The new ID cookie is issued after `changeSessionId()`.
- The cookie is expired after `invalidate()`.
- `Path`, `Domain`, `Secure`, `HttpOnly`, and `SameSite` match the environment.
- Reverse proxy TLS termination configures forwarded headers properly so `Secure` cookies are not misissued.

Do not manually set the session cookie in a handler after calling `changeSessionId()`. The resolver is responsible for synchronizing the ID with the HTTP protocol.

## 14. Reactive Repository and Persistence Boundaries

`WebSession` is persisted via a reactive repository. `createSession`, `findById`, `save`, and `deleteById` return publishers. Testing via HTTP helps confirm the framework lifecycle subscribed to and completed the required operations before the response finished according to integration semantics.

Do not write tests that merely call:

~~~java
repository.save(session).subscribe();
~~~

and immediately read back the data. That creates a detached side effect, the test can run before the save finishes, and errors may go unobserved.

If you need to test the repository directly, chain operations with `StepVerifier`:

~~~java
StepVerifier.create(repository.save(session))
        .verifyComplete();

StepVerifier.create(repository.findById(session.getId()))
        .assertNext(saved -> assertThat(saved.getId())
                .isEqualTo(session.getId()))
        .verifyComplete();
~~~

This is a repository-level test; it does not replace HTTP tests through `WebSessionManager`, the resolver, and the store. Both test layers serve different goals.

## 15. Testing Errors and Edge Cases

Beyond the happy path, include cases such as:

| Scenario | Expected outcome |
|---|---|
| First request has no cookie | Creates a new session when the handler needs one |
| Cookie contains non-existent ID | Does not restore attributes from another session |
| ID rotation succeeds | New ID differs from old ID; attributes are retained |
| Resend old ID after rotation | Cannot access the new session's data |
| Invalidation succeeds | Old ID can no longer access the session |
| Resend cookie after invalidation | Receives a new session or empty state per handler; does not see old data |
| Repository error on save | Request surfaces an error per error handling; does not report false success |
| Redis timeout on read | Store error is distinguished from "session not found" |
| Session exceeds inactivity timeout | Subsequent request does not restore the expired session |
| Two instances share one repository | Instance B reads state saved by a request on instance A |

Tests with a non-existent ID should verify the handler does not blindly trust the ID value. Do not reflect IDs or sensitive attributes in responses outside test probes.

## 16. Testing with Spring Security

Spring Security can rotate the session ID after authentication to prevent session fixation. With WebFlux, the reactive security filter chain and session authentication repository can participate in storing `SecurityContext`.

When testing login:

1. Send a login request through the real security filter chain.
2. Extract the new session cookie from the response.
3. Verify the session ID changed per the fixation protection policy.
4. Send a protected request with the new cookie.
5. Verify the principal and authorities are restored.
6. Log out, verify the session is invalidated, and verify the next request no longer has authentication.

Do not assume every authentication setup creates a session. Stateless applications may not use sessions to store `SecurityContext`. Tests must reflect the actual policy: stateful `WebSession` or stateless tokens.

With CSRF enabled, `POST`/`DELETE` requests in tests require valid tokens. Keep the security filter chain to test logout and session lifecycle under near-production conditions; do not disable security just to make tests pass easily.

## 17. Common Pitfalls

| Symptom | Possible cause | Resolution |
|---|---|---|
| ID changes but attributes are lost | Test only checked the ID or repository did not persist state properly | Read attributes on the next request using the new cookie |
| Response cookie still holds old ID | Resolver not invoked at the right lifecycle point or test read the wrong header | Inspect `WebSessionManager`, resolver, and response cookies |
| Old ID still reads state | Rotation logic incomplete or test accidentally sent the new cookie | Compare IDs explicitly and test old/new separately |
| Invalidated yet data remains accessible | Did not wait for publisher completion or repository did not delete session | Chain `invalidate()` into reactive pipeline and verify with a subsequent request |
| Next request always creates a new session | Cookie name/path/domain mismatch or ID not sent | Inspect actual cookies and resolver |
| Test passes only in one context | Using a local in-memory repository | Use a shared reactive Redis store for multi-instance tests |
| Test reads before write completes | Called detached `subscribe()` | Wait for response or use `StepVerifier` |
| Session lost after logout yet workflow must continue | Long-lived data stored only in session | Store workflow in database and verify permissions upon restoration |
| Login rotates ID but client still sends old ID | Client did not update cookie from response | Use a cookie jar or send the new cookie from the response |

## 18. WebFlux Session Lifecycle Testing Checklist

- [ ] Use a full WebFlux application context and appropriate `WebTestClient`.
- [ ] Configure a reactive test repository matching the test goal.
- [ ] First request creates a session and receives a session ID cookie.
- [ ] Write an attribute to represent session state.
- [ ] Call `changeSessionId()` and await publisher completion.
- [ ] Confirm the response issues a new ID distinct from the old ID.
- [ ] Send a subsequent request with the new cookie and read back the attribute.
- [ ] Send a request with the old ID and confirm the new session's state cannot be read.
- [ ] Call `invalidate()` and await completion.
- [ ] Verify the cookie expires and the old ID no longer restores data.
- [ ] Distinguish a fresh session after invalidation from restoring an old session.
- [ ] Keep Spring Security/CSRF filter chains active in security tests.
- [ ] Test repository errors, timeouts, and multiple instances when needed.
- [ ] Never log session IDs or sensitive attributes.

`changeSessionId()` changes the identifier of the same `WebSession` and must preserve session attributes; `invalidate()` renders the old session invalid. A reliable way to verify this is using `WebTestClient` to send sequential requests, capturing the cookie from each response, and sending that cookie back on the next request. When rotating IDs, a subsequent request must restore state with the new ID; after invalidation, a request using the old ID must not see old data. For workflows that must outlive a session, restore state from a dedicated business store after verifying permissions.
