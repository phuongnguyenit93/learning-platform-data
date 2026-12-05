# Testing Token Lifecycle When WebSession Changes

> **Chapter:** Reactive CSRF  
> **Focus:** Testing a CSRF token from when it is issued to a `WebSession`, reused across subsequent HTTP requests, until the session changes its ID, is invalidated, expires, or the token is deleted. Clearly distinguishing the **expected token** in the repository, the **masked token** exposed to the client, and the **session ID**.

In the `SPRING_SECURITY_HTTP_PROTECTION` module, learners apply Spring Security's HTTP and browser defense layers: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection. The module targets both Servlet and Reactive, practicing web attack tests and resolving security conflicts during deployment. This article focuses on **Spring WebFlux** and a frequent question when integrating SPAs or forms: *Why does a freshly loaded form POST successfully, while a form kept open for a long time returns `403`? When the session ID changes, must the CSRF token also change?*

## 1. Three Easily Confused Objects

In Spring Security WebFlux, `CsrfWebFilter` defaults to `WebSessionServerCsrfTokenRepository` to store the **expected token** inside `WebSession`. When the client sends a state-changing request, the server loads the expected token and compares it with the actual token explicitly sent by the client via a header or form parameter.

| Object | Nature | When Does It Change? |
| --- | --- | --- |
| **`WebSession.getId()`** | Session identifier typically referenced by the browser via a session cookie. | When a session is created, its ID is rotated via `changeSessionId()`, the session expires, or the client switches sessions. |
| **Raw CSRF token** | Secret created by `ServerCsrfTokenRepository` and stored as an attribute in `WebSession`. | When no token exists and one must be generated, the token is deleted/revoked, the session is replaced with a new one, or application policy explicitly regenerates it. |
| **Token exposed to view/client** | Value of `CsrfToken.getToken()` after processing by `ServerCsrfTokenRequestHandler`. | Can change between two GET requests **solely due to XOR masking**, even if the raw token did not change. |

**Changing the session ID does not automatically mean deleting the token.** The `WebSession.changeSessionId()` contract rotates the identifier of **the same session** without specifying attribute deletion. By contrast, `WebSession.invalidate()` invalidates the session and clears its stored state. Therefore, test **ID rotation** and **session replacement/invalidation** as two distinct events.

Since Spring Security **6.0**, `XorServerCsrfTokenRequestAttributeHandler` is the default handler to reduce BREACH risk. It can emit a different **masked token** on each call. Merely calling `GET /csrf` twice and seeing different token strings **does not prove** the raw token in `WebSession` changed.

## 2. Standard Token Lifecycle

The ideal flow for a user opening a form and submitting a POST:

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as CsrfWebFilter
    participant R as WebSessionServerCsrfTokenRepository
    participant S as WebSession
    participant A as Controller

    B->>F: GET /csrf (no token yet)
    F->>A: Mono<CsrfToken> in exchange
    A->>A: Consume publisher to build response
    A->>R: Load token, or generate new if absent
    R->>S: Save raw CSRF token as needed
    A-->>B: Masked token + matching session cookie
    B->>F: POST /profile + session cookie + masked token
    F->>R: loadToken(exchange)
    R->>S: Read raw token from WebSession
    R-->>F: Expected raw token
    F->>F: Resolver unmasks XOR; compare actual vs. expected
    F->>A: If matched, allow request to continue
    A-->>B: HTTP 2xx if business logic succeeds
```

`CsrfWebFilter` exposes `Mono<CsrfToken>` in `ServerWebExchange` under key **`CsrfToken.class.getName()`**. A new token only needs to be generated/saved when the publisher is **subscribed** in the pipeline. A read-only GET that does not output a token may not need to create a token. Conversely, a GET rendering a form or `GET /csrf` returning JSON must consume the publisher.

**Two HTTP requests share a session** when the session cookie on the second request points to the exact state stored by the first request. Reusing the same token string **without** sending the matching cookie/session is not a valid test pass.

### State Matrix to Test

| Initial State | Action | Expected Raw Token After Action | Behavior with Old Token |
| --- | --- | --- | --- |
| No token yet | GET issuing token and consuming `Mono` | Created/saved as needed | Next request can submit the newly issued token. |
| Session A has token A | Another GET/POST on **same session A** | Usually remains A | Token is valid if sent in the proper header/form format. |
| Session A has token A | Call `changeSessionId()` on **same session A** | Token attribute usually remains A | Token A still belongs to that session; **update cookie to new ID**. |
| Session A has token A | `saveToken(exchange, null)` | Expected token A is no longer in repository | Token A is no longer valid after revocation. |
| Session A has token A | `invalidate()`, replaced by session B | B does not contain token A | POST using A with session B is rejected by CSRF. |
| Session A expires in session store | Browser sends old cookie | Session store cannot load token A | Token A is rejected; must issue a new token for the new session. |
| User logs out | Logout handler clears token and/or session per config | Old token is no longer the expected token | Stale forms must fetch a new token before writing data. |
| Client calls GET a second time with XOR enabled | Handler applies fresh masking | Raw token may still be A | Masked strings may differ, yet both valid strings resolve to A. |

**Note:** A `POST` with a wrong token may still cause the framework to prepare a new token under the deferred-token mechanism. **Do not treat "no token in session after a failed POST" as a mandatory invariant.** The invariant to verify is that the request must not perform write operations when the actual token is invalid.

## 3. Distinguishing ID Rotation, Token Deletion, Invalidation, and Timeout

### 3.1. `WebSession.changeSessionId()`

`changeSessionId()` creates a **new identifier for the same session**, supporting lifecycle policies such as preventing session fixation. The API does not require clearing all attributes. If the CSRF token is stored in attributes and not revoked by another component, the token can remain valid.

**What to test:** the before and after IDs differ, the repository can still load the raw token, and the browser uses the **new session cookie** on subsequent requests. Do not keep sending the old cookie ID after the server rotated the ID and treat it as a "same session" scenario.

Some repository versions/implementations may rotate the session ID when saving or deleting tokens. Therefore, **do not write an assertion that `saveToken(...)` must keep `WebSession.getId()` unchanged**. A more resilient contract test checks whether the token can be saved/loaded and whether requests with the active session succeed.

### 3.2. `WebSession.invalidate()`

`invalidate()` retires the current session and clears its state. If a client receives a **new** session, `WebSessionServerCsrfTokenRepository.loadToken(...)` cannot load the token from the old session. Knowing the old token string does not make it valid.

**What to test:** the new session B does not contain expected token A; a POST with token A and session B must be rejected by CSRF. A subsequent GET request will generate/save token B when the publisher is consumed.

### 3.3. Expiration via Idle Timeout

A session expires when the session store decides to stop serving it based on elapsed time and TTL/idle policy. In WebFlux, `WebSession.setMaxIdleTime(Duration)` adjusts the session's policy, yet **calling the setter alone does not immediately expire the session**. With real storage, expiration must be exercised through `WebSessionStore`/`WebSessionManager` or Spring Session.

**What to test:** advance store time past the threshold in a controlled way; requests carrying the old cookie do not restore expected token A; POST with token A is blocked. Avoid `Thread.sleep(...)`, which makes CI slow and flaky; use a controllable test clock or a short-TTL store in a dedicated integration test.

### 3.4. Deleting the Token Without Necessarily Destroying the Session

The `ServerCsrfTokenRepository.saveToken(exchange, null)` contract means **delete the token**. The session may remain alive holding other data, while the old CSRF token is no longer the expected token.

In the logout flow, Spring Security includes `CsrfServerLogoutHandler`, which uses the repository to **clear the CSRF token** on logout; other logout handlers may clear the security context or session depending on configuration. With custom logout configurations, verify which handlers remain active. Do not assume a successful login always clears tokens the exact same way as Servlet; authentication policies and session lifecycles can differ depending on WebFlux configuration.

## 4. Application Configuration for Testing

In Spring Security WebFlux, the defaults include the CSRF filter, `WebSessionServerCsrfTokenRepository`, and (from Spring Security 6+) the XOR handler. Example using session login and permitting GET to fetch tokens:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
public class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/csrf", "/login", "/assets/**").permitAll()
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .build();
    }
}
```

`csrf(Customizer.withDefaults())` merely states intent; CSRF is enabled by default. `permitAll()` for `GET /csrf` does not disable CSRF on `POST /login`, `POST /profile`, or `POST /logout`. Users must send a valid token whenever the request uses an unsafe method per the default matcher.

### 4.1. Endpoint Issuing Tokens to Clients

The following controller returns the **token exposed by the request handler**, without accessing the repository's raw token directly:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
class CsrfTokenController {
    record TokenView(String headerName, String parameterName, String token) {}

    @GetMapping("/csrf")
    Mono<ResponseEntity<TokenView>> csrf(ServerWebExchange exchange) {
        Mono<CsrfToken> publisher =
            exchange.getAttribute(CsrfToken.class.getName());

        if (publisher == null) {
            return Mono.error(new IllegalStateException(
                "CsrfWebFilter has not exposed token on exchange"));
        }

        return publisher.map(csrf -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new TokenView(
                csrf.getHeaderName(),
                csrf.getParameterName(),
                csrf.getToken())));
    }
}
```

`map` makes obtaining the token part of the `Mono<ResponseEntity<...>>` that WebFlux subscribes to. Never call `subscribe()` manually, as the response may commit before the new token is saved. `Cache-Control: no-store` prevents accidentally caching session-specific values.

### 4.2. POST Endpoint Used to Verify CSRF

Simple example: an endpoint returning `204` once all security filters allow the request through.

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class ProfileController {
    @PostMapping("/profile")
    Mono<ResponseEntity<Void>> updateProfile() {
        return Mono.just(ResponseEntity.noContent().build());
    }
}
```

This is solely a demo endpoint and persists no data. Production code requires authentication/authorization and validation; `204` merely proves the request passed the configured security layers.

## 5. Repository Unit Tests: Using `MockWebSession` Correctly

To test **session-scoped token storage logic**, use the real `WebSessionServerCsrfTokenRepository` with `MockServerWebExchange.Builder.session(WebSession)` and `MockWebSession`. Crucial rule: **create a new exchange for each new request**, while passing **the same `MockWebSession` instance** when simulating the same session.

Required dependencies: `spring-security-web`, `spring-test`, `reactor-test`, and JUnit 5. The examples below do not start a web server.

### 5.1. Creating a Session-Scoped Exchange Helper

```java
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.mock.web.server.MockWebSession;

// Inside test class:
static MockServerWebExchange getExchange(MockWebSession session) {
    return MockServerWebExchange.builder(
            MockServerHttpRequest.get("/csrf"))
        .session(session)
        .build();
}
```

`MockServerWebExchange.from(request)` is a shortcut for creating an exchange, yet if you call it **twice without passing a session**, do not assume the two exchanges share state. `builder(...).session(session)` makes the test's intent explicit.

### 5.2. Testing That a Saved Token Is Loaded Across New Requests in the Same Session

```java
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.mock.web.server.MockWebSession;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.security.web.server.csrf.WebSessionServerCsrfTokenRepository;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.*;

class WebSessionCsrfLifecycleTest {

    private MockServerWebExchange exchange(MockWebSession session) {
        return MockServerWebExchange.builder(
                MockServerHttpRequest.get("/csrf"))
            .session(session)
            .build();
    }

    @Test
    void sameWebSessionRetainsRawTokenAcrossRequests() {
        var repository = new WebSessionServerCsrfTokenRepository();
        var session = new MockWebSession();
        var firstGet = exchange(session);
        var secondGet = exchange(session); // Different request, same session.
        var generated = new AtomicReference<CsrfToken>();

        StepVerifier.create(repository.generateToken(firstGet)
                .flatMap(token -> repository.saveToken(firstGet, token)
                    .thenReturn(token)))
            .assertNext(generated::set)
            .verifyComplete();

        StepVerifier.create(repository.loadToken(secondGet))
            .assertNext(loaded -> {
                assertEquals(generated.get().getToken(), loaded.getToken());
                assertEquals(generated.get().getHeaderName(),
                    loaded.getHeaderName());
            })
            .verifyComplete();
    }
}
```

Here `generateToken` and `saveToken` are called **manually in the repository test** to verify the standalone contract; production controllers should use `CsrfWebFilter`'s `Mono<CsrfToken>` rather than generating/saving tokens manually.

### 5.3. Testing Session ID Rotation Without Losing the Token

Add the following method to the same `WebSessionCsrfLifecycleTest` class (using the `exchange(...)` helper above):

```java
@Test
void changingSessionIdDoesNotDiscardStoredCsrfToken() {
    var repository = new WebSessionServerCsrfTokenRepository();
    var session = new MockWebSession();
    var before = exchange(session);
    var issued = new AtomicReference<CsrfToken>();

    StepVerifier.create(repository.generateToken(before)
            .flatMap(token -> repository.saveToken(before, token)
                .thenReturn(token)))
        .assertNext(issued::set)
        .verifyComplete();

    // Capture ID right after saving; do not assume saveToken preserves the ID.
    String oldId = session.getId();
    StepVerifier.create(session.changeSessionId()).verifyComplete();
    assertNotEquals(oldId, session.getId());

    StepVerifier.create(repository.loadToken(exchange(session)))
        .assertNext(loaded ->
            assertEquals(issued.get().getToken(), loaded.getToken()))
        .verifyComplete();
}
```

**Key takeaway:** `changeSessionId()` changes the ID, yet `MockWebSession` remains the session holding the token. The test reads back **the repository attribute** instead of comparing masked HTML strings. In real HTTP, the browser must send the new cookie properly; if it keeps sending the old ID after rotation, the request may map to a new session where token A no longer fits.

### 5.4. Testing Token Deletion and That New Sessions Lack Old Tokens

```java
@Test
void deletingTokenDoesNotRequireReusingOldToken() {
    var repository = new WebSessionServerCsrfTokenRepository();
    var session = new MockWebSession();
    var exchange = exchange(session);

    StepVerifier.create(repository.generateToken(exchange)
            .flatMap(token -> repository.saveToken(exchange, token)))
        .verifyComplete();

    StepVerifier.create(repository.loadToken(exchange(session)))
        .expectNextCount(1)
        .verifyComplete();

    StepVerifier.create(repository.saveToken(exchange, null))
        .verifyComplete();

    // After deletion, loadToken emits no CsrfToken.
    StepVerifier.create(repository.loadToken(exchange(session)))
        .verifyComplete();
}

@Test
void freshSessionDoesNotContainPreviousSessionToken() {
    var repository = new WebSessionServerCsrfTokenRepository();
    var sessionA = new MockWebSession();
    var sessionB = new MockWebSession();

    StepVerifier.create(repository.generateToken(exchange(sessionA))
            .flatMap(token ->
                repository.saveToken(exchange(sessionA), token)))
        .verifyComplete();

    StepVerifier.create(repository.loadToken(exchange(sessionA)))
        .expectNextCount(1)
        .verifyComplete();

    // Never copy A's attributes over to B.
    StepVerifier.create(repository.loadToken(exchange(sessionB)))
        .verifyComplete();
}

@Test
void invalidatingWebSessionRemovesStoredToken() {
    var repository = new WebSessionServerCsrfTokenRepository();
    var session = new MockWebSession();
    var first = exchange(session);

    StepVerifier.create(repository.generateToken(first)
            .flatMap(token -> repository.saveToken(first, token)))
        .verifyComplete();
    assertFalse(session.getAttributes().isEmpty());

    StepVerifier.create(session.invalidate()).verifyComplete();
    assertTrue(session.getAttributes().isEmpty());

    // After invalidation, simulate a fresh session issued by the manager.
    StepVerifier.create(repository.loadToken(exchange(new MockWebSession())))
        .verifyComplete();
}
```

`saveToken(exchange, null)` is the **token deletion** operation under the repository contract. A fresh `MockWebSession` B can represent a new session after expiry/invalidation, though it **does not verify the session store's TTL mechanism itself**. Test real expiration in a separate integration layer.

## 6. Testing `CsrfWebFilter`: Session A's Token Cannot Be Used in Session B

Repository tests prove where tokens are stored; a **filter test** must prove unsafe requests are blocked when the token mismatches the current session. To isolate session boundaries from XOR masking, this example intentionally uses `ServerCsrfTokenRequestAttributeHandler` (plain) **only inside this unit test**.

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.mock.web.server.MockWebSession;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.security.web.server.csrf.CsrfWebFilter;
import org.springframework.security.web.server.csrf.ServerCsrfTokenRequestAttributeHandler;
import org.springframework.security.web.server.csrf.WebSessionServerCsrfTokenRepository;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.*;

class CsrfFilterSessionBoundaryTest {

    @Test
    void oldTokenCannotAuthorizePostInNewSession() {
        var repository = new WebSessionServerCsrfTokenRepository();
        var sessionA = new MockWebSession();
        var sessionB = new MockWebSession();
        var firstGet = MockServerWebExchange.builder(
                MockServerHttpRequest.get("/csrf"))
            .session(sessionA)
            .build();
        var tokenA = new AtomicReference<CsrfToken>();

        StepVerifier.create(repository.generateToken(firstGet)
                .flatMap(token -> repository.saveToken(firstGet, token)
                    .thenReturn(token)))
            .assertNext(tokenA::set)
            .verifyComplete();

        var filter = new CsrfWebFilter();
        filter.setCsrfTokenRepository(repository);
        // Use plain handler to test raw token; production can use XOR.
        filter.setRequestHandler(new ServerCsrfTokenRequestAttributeHandler());

        var hits = new AtomicInteger();
        WebFilterChain protectedController = current -> {
            hits.incrementAndGet();
            return Mono.empty();
        };

        // POST carries token A, yet session B is completely different.
        var wrong = MockServerWebExchange.builder(
                MockServerHttpRequest.post("/profile")
                    .header(tokenA.get().getHeaderName(),
                            tokenA.get().getToken()))
            .session(sessionB)
            .build();

        StepVerifier.create(filter.filter(wrong, protectedController))
            .verifyComplete();
        assertEquals(HttpStatus.FORBIDDEN, wrong.getResponse().getStatusCode());
        assertEquals(0, hits.get()); // Controller was never executed.

        // Same token A, now attached to the matching session A.
        var right = MockServerWebExchange.builder(
                MockServerHttpRequest.post("/profile")
                    .header(tokenA.get().getHeaderName(),
                            tokenA.get().getToken()))
            .session(sessionA)
            .build();

        StepVerifier.create(filter.filter(right, protectedController))
            .verifyComplete();
        assertEquals(1, hits.get());
        assertNotEquals(HttpStatus.FORBIDDEN, right.getResponse().getStatusCode());
    }
}
```

In this test, `hits` increments only if the filter delegates down the chain. A request with a bad token can be rejected by the filter **without throwing an exception to `StepVerifier`**, because `ServerAccessDeniedHandler` translates the error into a `403` response. Therefore, always assert **HTTP status and controller invocation count**, not just `verifyComplete()`.

This test verifies **session isolation** across the repository and filter using a plain token. Real applications using XOR must also test the frontend fetching masked tokens from GET and submitting them back; never switch the production handler to plain just to make a test pass.

## 7. HTTP Testing from Token GET to Same-Session POST

Unit testing the repository with `MockWebSession` **does not** prove session cookies are actually issued and sent back by a browser. To test the full security chain, use `WebTestClient` bound to the application context and **pass cookies from the GET response to the POST request**. Never substitute two HTTP requests that do not share cookies.

### 7.1. Configuring WebTestClient

Example integration test class using Spring Security Test:

```java
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

class CsrfSessionHttpTest {
    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void setup() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }
}
```

This code is an **integration class skeleton**: it requires an application context containing the `SecurityWebFilterChain` from Section 4 and the two example controllers. If the test uses `@SpringBootTest`/`@AutoConfigureWebTestClient`, you can inject the Spring-created `WebTestClient` directly without building a second one.

### 7.2. Scenario: Fetching the Masked Token and Sending It Back with the Matching Cookie

The following example is an **additional method** inside `CsrfSessionHttpTest`. It uses the cookie name `SESSION`, the common default of WebFlux's `CookieWebSessionIdResolver`; if your app changes the session cookie name or uses a custom gateway setup, update the test to match your actual resolver.

```java
import org.junit.jupiter.api.Test;
import org.springframework.http.ResponseCookie;
import org.springframework.test.web.reactive.server.EntityExchangeResult;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

record CsrfPayload(String headerName, String parameterName, String token) {}

// Add the method below inside CsrfSessionHttpTest.
@Test
void csrfFromGetWorksOnPostWithSameSessionCookie() {
    EntityExchangeResult<CsrfPayload> get = client
        .get().uri("/csrf")
        .exchange()
        .expectStatus().isOk()
        .expectBody(CsrfPayload.class)
        .returnResult();

    CsrfPayload payload = get.getResponseBody();
    ResponseCookie sessionCookie =
        get.getResponseCookies().getFirst("SESSION");

    assertNotNull(payload);
    assertNotNull(sessionCookie);
    assertNotNull(payload.token());

    // Real POST sending the header issued by GET.
    // mockUser() only provides authentication for the test; it does not supply a CSRF token.
    client.mutateWith(mockUser())
        .post().uri("/profile")
        .cookie(sessionCookie.getName(), sessionCookie.getValue())
        .header(payload.headerName(), payload.token())
        .exchange()
        .expectStatus().isNoContent();
}
```

**Key point:** `getResponseBody()` retrieves the token **processed by the request handler**, typically a masked token in Spring Security 6+. The POST header sends **that exact value**. The POST cookie comes from the GET response rather than hardcoding a new ID. `mockUser()` only simulates authentication and is **not** the `csrf()` helper; thus the test genuinely exercises the CSRF filter and repository.

If you get `403` despite sending the token, check whether GET emitted `Set-Cookie`, whether the cookie name matches, and whether your test actually sends the same cookie on POST. In apps with real login, test the real authentication/session persistence flow separately rather than relying solely on mock users.

### 7.3. Scenario: Fetching a Token in Session A and Submitting with Session B's Cookie

An additional test can call `GET /csrf` **twice without sending the old cookie** to obtain two independent sessions. Save token A/cookie A and token B/cookie B separately. Then:

```text
GET /csrf (browser A) -> tokenA + cookieA
GET /csrf (browser B, without sending cookieA) -> tokenB + cookieB

POST /profile: cookieA + tokenA -> passes CSRF
POST /profile: cookieB + tokenA -> CSRF 403
POST /profile: cookieB + tokenB -> passes CSRF
POST /profile: missing cookie + tokenA -> CSRF 403
```

This is an **HTTP request matrix**, not standalone runnable code. During testing, keep authentication identical (or use test authentication) so any `403` difference stems from CSRF rather than authorization.

**Never compare `tokenA.token` and `tokenB.token` alone to draw conclusions**: XOR masking makes exposed strings differ even when the raw token in the same session has not changed. The meaningful check is **the combination of token, cookie, and unsafe request outcome**.

### 7.4. When to Use the `csrf()` Test Mutator

With `spring-security-test`, you can quickly test filter enforcement:

```java
// Example inside a test with WebTestClient configured with springSecurity().
client.mutateWith(mockUser())
    .post().uri("/profile")
    .exchange()
    .expectStatus().isForbidden();

client.mutateWith(mockUser()).mutateWith(csrf())
    .post().uri("/profile")
    .exchange()
    .expectStatus().isNoContent();
```

This requires static importing `SecurityMockServerConfigurers.csrf`. It works well for testing **missing token vs. valid token** at the filter level. However, `csrf()` injects synthetic test data and **cannot verify `Set-Cookie` issuance or `WebSession` persistence across two requests**. Therefore, this lesson requires adding real HTTP tests like Section 7.2.

## 8. Testing When a Session Expires

**Time-based expiration differs from calling `invalidate()` directly.** A `MockWebSession` passed directly into `MockServerWebExchange.Builder.session(...)` remains the exact object supplied by the test; that test does not simulate `WebSessionManager` reading an old cookie, querying the session store, and discovering the TTL expired.

To test expiration reliably, you need to:

1. Use a real `WebSessionManager`/`WebSessionStore` or **Spring Session Reactive** in an integration test, not just a reused `MockWebSession`.
2. Configure a short idle timeout **for tests only**, or use a controllable clock/store.
3. Send a GET to create session A and token A, capturing the session cookie (without logging the cookie value).
4. Let the store expire A and verify the old session is no longer restored upon receiving cookie A.
5. Send a POST with **old cookie + token A** and assert `403` due to CSRF with zero side effects in the controller.
6. Fetch a new token via GET in the active session, then POST with the new cookie/token to confirm proper recovery.

```mermaid
sequenceDiagram
    participant U as Client
    participant M as WebSessionManager / Store
    participant F as CsrfWebFilter
    participant A as Controller

    U->>M: GET /csrf (initialize session A)
    M-->>U: Session A cookie + token A in response
    Note over M: Session A expires in store
    U->>F: POST /profile + cookie A + token A
    F->>M: Look up WebSession from cookie A
    M-->>F: State of A gone / new session
    F-->>U: 403 CSRF, controller not invoked
    U->>F: GET /csrf in current session
    F-->>U: New token + current session cookie
    U->>F: POST /profile + new cookie/token
    F->>A: Pass through after CSRF check
```

**Avoid fixed sleep durations in CI whenever possible**: `Thread.sleep(...)` makes tests slow and flaky due to schedulers, wall-clock drift, and distributed caches/stores. Depending on the implementation, inject a `Clock` or a controllable fake/session store and trigger expiration via a supported mechanism.

The key point to note is that **the repository cannot find token A attached to the current session**. `CsrfWebFilter` may prepare a new token while verifying the POST, yet that newly created token must never validate token A; the controller must not execute.

## 9. Logout, Login, and Token Revocation Policies

### 9.1. Logout Should Be Tested as an Unsafe Action

Spring Security WebFlux protects **POST /logout** with CSRF by default. `CsrfServerLogoutHandler` is responsible for deleting the CSRF token via `ServerCsrfTokenRepository` on logout; other logout handlers may clear the security context or session depending on configuration.

A test suite should include:

| Step | Request | Expectation |
| --- | --- | --- |
| 1 | GET logout page/form or `/csrf` with session A | Receive token A and cookie A. |
| 2 | POST `/logout` with cookie A, **missing token** | Rejected by CSRF; does not complete logout merely because the cookie is present. |
| 3 | POST `/logout` with cookie A and token A | Passes CSRF and completes the configured logout flow. |
| 4 | Inspect repository/session after logout | Token A was deleted by the logout handler, or all of session A was invalidated. |
| 5 | GET a new page or `/csrf` | Issues a token matching the current session if needed. |
| 6 | POST with **old token A**, even with a new cookie | Rejected since the corresponding expected token was revoked. |

If the application **customizes logout handlers**, verify that the CSRF token-clearing component is still applied. Never change logout to `GET /logout` for convenience: GET is excluded by the default CSRF matcher, making logout vulnerable to forgery.

### 9.2. Login Does Not Mean Every Setup Clears Tokens

CSRF should also protect login requests to prevent login CSRF. After login, an application may rotate the session ID to mitigate session fixation, swap sessions, or update authentication state.

**Do not assert "login always changes the raw CSRF token" as an absolute rule.** In WebFlux, inspect **your authentication config, session manager, repository, and token revocation hooks**. If only the session ID of the same session rotates, the token attribute may remain intact. If a new session replaces it or the token is cleared, forms/SPAs holding old tokens must fetch a fresh one.

A thorough test should verify:

- Login POST **missing a CSRF token** is blocked before authentication (unless an intentional, security-reviewed exception exists).
- Valid login with a CSRF token and valid credentials succeeds.
- Which session does the post-login cookie/session point to? Did the ID rotate while keeping attributes, or was a new session created?
- Fetching a token from `GET /csrf` or a form after login and submitting an unsafe POST with the active cookie/token succeeds.
- Old tokens are rejected only when genuinely revoked or no longer part of expected state. Never infer behavior solely because a masked string or cookie ID changed.

### 9.3. Multiple Tabs, Concurrent Actions, and Race Conditions

When a user opens **two tabs** in the same session, each tab may receive a different masked token due to XOR even though the raw token is identical. If one tab logs out or the session expires, the other tab holding a stale form can no longer send valid requests.

If `changeSessionId` occurs while the browser has parallel requests in flight, old/new cookies may arrive at the server out of the order you expect. End-to-end tests should verify behavior after the new cookie is received, yet **do not assume the session ID always stays unchanged from GET to GET**, especially when repositories or login policies rotate IDs.

For state-changing requests, retry only after establishing clean session/token state and obtaining user confirmation for sensitive operations. Never automatically replay payments or deletions indefinitely upon receiving `403`.

## 10. What Changes When Using CookieServerCsrfTokenRepository?

When configuring `CookieServerCsrfTokenRepository`, the expected token is no longer stored **inside `WebSession` by default**, but in the `XSRF-TOKEN` cookie. Consequently:

| Check | WebSession Repository | Cookie Repository |
| --- | --- | --- |
| Creating expected token | Stored in `WebSession` | Sends `Set-Cookie: XSRF-TOKEN=...` |
| Same-session POST | Needs matching session + header/form token | Needs token cookie + matching header/form token |
| `changeSessionId()` | Not enough to assume token changed | Rotating session ID may leave the separate CSRF cookie untouched |
| Session timeout | Old token disappears with session A | CSRF cookie may outlive the session depending on cookie policy |
| Logout/token revocation | Deletes attribute or invalidates via handler | Must ensure the CSRF cookie is deleted/revoked per policy |
| SPA reading token | Usually fetched from view/`GET /csrf` | Can read cookie if `HttpOnly=false`, with compatible handler |

Do not treat the cookie repository as a trade-off-free "fix" for session timeouts. Client-side token cookies have their own lifecycle and attributes (`Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain`) that do not automatically sync with authentication lifecycles. If JavaScript reads the raw token from the cookie, the default XOR handler may reject raw tokens in headers; configure a suitable plain or hybrid handler and evaluate BREACH exposure.

For this lesson (**"Testing Token Lifecycle When WebSession Changes"**), use `WebSessionServerCsrfTokenRepository` as the primary subject. Switch to the cookie repository only to contrast **testing boundaries**, not as a replacement for the topic.

## 11. Regression Test Suite After Upgrades or Session Store Changes

For applications using cookie authentication, maintain the following matrix across every upgrade to Spring Security, WebFlux, Spring Session/Redis, or gateways:

| ID | Precondition | Action | Verification |
| --- | --- | --- | --- |
| S01 | New session, no token issued yet | GET `/csrf` | Returns token; session stores new expected token when consumed. |
| S02 | Session A has token A | GET then POST with matching cookie/token A | Passes CSRF; controller is invoked. |
| S03 | Session A has token A | POST missing actual token | `403`, controller does not run. |
| S04 | Session A has token A | POST with random token | `403`, no side effects. |
| S05 | Session A has token A | `changeSessionId()` on same session, continue with new cookie | Expected token still verified against actual state; do not confuse new ID with new token. |
| S06 | Session A has token A | `saveToken(exchange, null)` | Repository can no longer load token A. |
| S07 | Session A has token A | Invalidate A → create B | Token A is rejected in B. |
| S08 | Session A expired | POST with old cookie A and token A | Rejected by CSRF, controller does not run. |
| S09 | New session after timeout | GET token B then POST with cookie/token B | Passes CSRF if authentication is valid. |
| S10 | Session with multiple tabs | Two GETs receive different masked tokens, valid POSTs | Do not compare masked strings to conclude raw token changed. |
| S11 | Valid session A | POST logout with token; retry token A | Token revoked / no longer in expected state. |
| S12 | Session A before login | Valid login POST; inspect cookie/attributes/token post-login | Matches specific auth config; do not assume mechanical token rotation rules. |
| S13 | GET and POST have different cookies | Send token A with cookie B | `403` due to CSRF, not confused with authorization. |
| S14 | JSON API | JSON body contains only `"_csrf"`, no header | Rejected by CSRF; client must send header. |
| S15 | Change session store/backend | Use cookie issued on node A at node B | CSRF token preserved if state is properly shared/persisted. |

**Do not assert only HTTP status:** For rejected requests, verify the endpoint **wrote no data**, e.g., via a spy service, mock business repository, or before/after record counts. Conversely, when testing valid tokens, ensure the request passes CSRF while still respecting authentication and authorization.

### Distinguishing Unit Tests vs. Integration Tests

| Test Layer | What It Verifies Well | What It Does **Not** Verify by Itself |
| --- | --- | --- |
| `WebSessionServerCsrfTokenRepository` + `MockWebSession` | Saving, loading, deleting tokens; same vs. different `WebSession`. | Real cookies, store TTL expiration, security chain. |
| `CsrfWebFilter` + `MockServerWebExchange` | Whether valid/invalid token requests pass the filter or get `403`. | Full-chain login/logout, browser cookie jar, proxies. |
| `WebTestClient` + Spring Security | GET → POST token flow, CSRF filter, and endpoints. | Distributed session stores if tests run in-memory only. |
| Tests with Spring Session/Redis or equivalent session store | TTL, persistence, multi-node routing, and stale session cookies. | Does not replace UI/browser/CORS tests. |
| Browser E2E | Forms, fetch headers, cookie policies, redirects, two tabs. | Insufficient to prove repository contract details without lower-level tests. |

## 12. Diagnosing WebSession-Related `403` Errors

| Symptom | Hypothesis to Check | How to Verify |
| --- | --- | --- |
| First POST after `GET /csrf` returns `403` | Session cookie from GET was not sent back; or token was never subscribed/saved | Inspect `Set-Cookie` on GET and `Cookie` on POST; check endpoint returns `Mono`. |
| POST fails only after form stays open a long time | `WebSession` expired; old expected token is gone | Test with controlled timeout; verify store evicted session A. |
| After session ID rotation, token "stops working" | Client keeps sending **old cookie ID**, mapped to a fresh session | Check new response cookies and subsequent requests; do not just compare IDs. |
| After `changeSessionId()`, unit test asserting raw token must change fails | Confused ID rotation with session replacement/token revocation | Read attribute back from repository in the **same session**; token can remain intact. |
| After logout, form in another tab gets `403` | Logout cleared CSRF token or session | Often expected behavior; fetch a fresh token for the current session. |
| After login, token in HTML looks different | XOR masking or token genuinely reissued | Inspect raw token in repository during tests; do not compare masked tokens alone. |
| Same test passes in-memory yet fails with Redis | Session persistence/TTL, cookie resolver, serialization, or cluster routing | Run multi-request/multi-node tests against real store and session cookies. |
| `GET /csrf` emits no session cookie | Publisher not consumed, session not started, early commit, or cookie policy | Ensure `map`/`then` stays in HTTP pipeline and inspect headers. |
| Token header looks right, yet POST returns `403` | XOR handler expects masked token, client sends raw; or cookie mismatch | Check `CsrfToken.getHeaderName()`, token format, and repository. |
| `403` occurs with no specific CSRF failure | Authorization can also return `403` | Separate CSRF and authorization handlers in logs/tests. |
| Session ID changes while saving token | Repository or session strategy may rotate ID | Do not assert immutable IDs; verify active cookie ID and expected token. |

When investigating, follow the order: **security chain → CSRF matcher → GET and POST cookies → actual `WebSession` loaded → repository expected token → raw/masked handler → actual token in header/form → filter/controller result**. Never log raw tokens, full session IDs, cookies, or messages containing secrets. You may log request IDs, route templates, HTTP methods, error categories, and suitably anonymized session-state categories.

## 13. Hands-on Practice

1. Write unit tests with `MockWebSession` as in Section 5: create/save token A, read from a second request on the same session, and verify the raw token is preserved.
2. Call `changeSessionId()` after saving the token; confirm the new session ID differs from the ID immediately prior and the token still loads. Then delete the token with `saveToken(exchange, null)` and confirm `loadToken` is empty.
3. Create a new session B; test that `CsrfWebFilter` rejects POST with token A + session B, while POST with token A + session A passes CSRF.
4. Use `WebTestClient` to execute `GET /csrf` → capture token/cookie → `POST /profile`. Intentionally omit the cookie, swap in another client's cookie, omit the token, and send a wrong token.
5. Test logout and an expired session in the session store; verify requests with the old token trigger no side effects, then GET a new token and POST successfully.
6. Repeat with two tabs, login, and a Spring Session store (if available), recording **states and HTTP statuses**, without recording token values or secret cookies.

**Self-check questions:** Why does `WebSession.changeSessionId()` not necessarily change the CSRF token? Why are `invalidate()` and timeout two ways that lose a session's expected state? Why can two different masked tokens across two GETs still be valid for the same raw token? Why do tests using only `csrf()` not prove the cookie lifecycle?

## 14. Summary

- **By default, the raw CSRF token belongs to `WebSession`** via `WebSessionServerCsrfTokenRepository`; subsequent requests reusing the token must bind to the same session state.
- **`changeSessionId()` is not `invalidate()`**: rotating the ID keeps the active session; invalidation or expiration prevents the old session from serving requests. Do not treat cookie ID strings and tokens as the same value.
- **`saveToken(exchange, null)` deletes the expected token**; logout may revoke the token. Do not assume login always rotates raw tokens; verify your actual configuration.
- **XOR masking can change the exposed token string on every GET**, which does not prove the raw token changed.
- **Layer your tests**: repository + mock session, CSRF filter + mock exchange, `WebTestClient` with GET → POST cookies, and real session stores for timeouts/clusters.
- **CSRF does not replace other layers**: authentication, authorization, CORS, CSP, HTTPS/HSTS, and session protection must continue working together in `SPRING_SECURITY_HTTP_PROTECTION`.

## Official Documentation

- [Spring Security — CSRF in WebFlux](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Security — CsrfWebFilter API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/CsrfWebFilter.html)
- [Spring Security — WebSessionServerCsrfTokenRepository API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/WebSessionServerCsrfTokenRepository.html)
- [Spring Security — ServerCsrfTokenRepository API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/ServerCsrfTokenRepository.html)
- [Spring Security — CsrfServerLogoutHandler API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/CsrfServerLogoutHandler.html)
- [Spring Framework — WebSession API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/server/WebSession.html)
- [Spring Framework — MockWebSession API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/mock/web/server/MockWebSession.html)
- [Spring Framework — MockServerWebExchange.Builder API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/mock/web/server/MockServerWebExchange.Builder.html)
- [Spring Framework — CookieWebSessionIdResolver API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/server/session/CookieWebSessionIdResolver.html)
- [Spring Security — Reactive CSRF Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html)
- [Spring Session — WebSession Integration](https://docs.spring.io/spring-session/reference/web-session.html)
