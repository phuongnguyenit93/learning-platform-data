# WebSession and identifier rotation in Reactive applications

> **Chapter:** Sessions and cookies  
> **Scope:** Spring Framework WebFlux and Spring Security Reactive, covering `WebSession`, `WebSessionManager`, `WebSessionIdResolver`, `WebSessionStore`, `WebSessionServerSecurityContextRepository`, and session ID rotation.  
> **Objective:** Distinguish the session ID from session state and the CSRF token; understand `Mono<Void> changeSessionId()` properly; configure secure cookies; and test ID rotation on successful authentication, retention of session attributes, and ensuring the old ID can no longer be used to inherit privileges.

In the `SPRING_SECURITY_HTTP_PROTECTION` module, learners apply Spring Security's HTTP and browser defense layers: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session/cookie protection. The module covers both Servlet and Reactive, while emphasizing web attack testing and diagnosing security conflicts in real deployments. This lesson focuses on **Reactive applications using Spring WebFlux**. Do not use `HttpSession`, `HttpServletRequest.changeSessionId()`, or `HttpSecurity` to configure the Reactive examples below.

## 1. The problem: why must a session rotate its identifier?

An application using cookie-based login keeps authentication state on the server, while the browser sends a **session ID** in a cookie to identify that state. Once logged in, the session ID acts as a **bearer credential**: anyone who presents a valid ID under matching conditions can be mapped to the same session state.

**Session fixation** occurs when an attacker knows or manages to impose a session ID **before the victim logs in**. If the application attaches the authenticated identity to that exact pre-known ID, the attacker can use it to access the elevated session. Whether a browser permits imposing a cookie depends on many factors, yet defending at the authentication boundary remains essential.

The core control is **rotating the session ID from A to B upon elevating authentication state**, and ensuring A **cannot be used to access B's privileges**.

```mermaid
sequenceDiagram
    participant X as Holder of ID A
    participant B as User browser
    participant W as Spring Security WebFlux
    participant S as WebSessionStore
    X-->>B: Attempts to impose cookie ID A before login
    B->>W: POST /login with cookie A, credentials + CSRF token
    W->>W: Authentication succeeds
    W->>S: Save SecurityContext, changeSessionId A -> B
    S-->>W: Session now has ID B
    W-->>B: Set-Cookie SESSION=B
    B->>W: GET /me with cookie B
    W-->>B: Returns authenticated resource
    X->>W: GET /me with cookie A
    W-->>X: Does not receive B's privileges
```

**Do not assert only `A != B`.** A buggy session store/gateway can issue ID B while still leaving A mapped to the authenticated state. Complete testing must use **two clients/cookie jars** and verify that the old ID cannot restore the newly logged-in identity.

## 2. Five components you must distinguish

| Component | Role | Example |
| --- | --- | --- |
| **`WebSession`** | Spring WebFlux's session abstraction, holding ID, attributes, access times, and async operations. | `exchange.getSession()` |
| **Session ID** | Unique identifier of a session in the session store. | `session.getId()` |
| **Session cookie** | How the browser sends the ID over HTTP; default name in `CookieWebSessionIdResolver` is `SESSION`. | `Cookie: SESSION=...` |
| **`SecurityContext`** | Authentication/`Authentication` data stored in the session when using session-based security. | `WebSessionServerSecurityContextRepository` |
| **CSRF token** | Token the frontend must actively send to protect cookie-using requests; may be stored in `WebSession`. | `X-CSRF-TOKEN` header or `_csrf` form field |

These are **five related but distinct components**. Rotating the session ID can **preserve attributes** of the same `WebSession`, meaning the cart and raw CSRF token may remain. Conversely, a CSRF request handler using XOR masking can emit **different rendered token strings across two GETs** without the session ID changing.

### Attributes and identifiers differ in lifecycle

`WebSession.changeSessionId()` does not mean "wipe the session clean." Spring Framework's contract is **generating a new ID, updating storage, and making `getId()` reflect the new ID once the publisher completes**. State in `getAttributes()` stays in the same session unless other components explicitly modify or remove it.

By contrast, `WebSession.invalidate()` **invalidates the session and clears stored state**. Timeout handled by the session store is yet another case: the client might still send the old cookie, but the server no longer finds the old state.

## 3. WebSession architecture: from cookie to store

Spring WebFlux uses the following components:

- `ServerWebExchange.getSession()` returns **`Mono<WebSession>`** for the request.
- `WebSessionManager` retrieves or creates the session corresponding to the exchange.
- `WebSessionIdResolver` reads/writes the session identifier via cookies or an appropriate transport.
- `WebSessionStore` stores, finds, deletes, and updates sessions; Framework defaults to an in-memory store, while Spring Session can connect Redis or another repository.
- `WebSession` is the session state manipulated by handlers/filters.

```mermaid
flowchart TD
    A["HTTP request + Cookie: SESSION=A"] --> B["DefaultWebSessionManager"]
    B --> C["CookieWebSessionIdResolver.resolveSessionIds()"]
    C --> D["WebSessionStore.retrieveSession(A)"]
    D --> E{"Is session A still valid?"}
    E -- "Yes" --> F["WebSession A with attributes"]
    E -- "No" --> G["Create new WebSession (not necessarily started)"]
    F --> H["Handler / Spring Security reads and mutates session"]
    G --> H
    H --> I["Session save before response commit"]
    I --> J["WebSessionIdResolver emits new cookie if needed"]
```

**Receiving `Mono<WebSession>` does not mean a `SESSION` cookie has been sent.** WebFlux can instantiate an unstarted session object. If the session has not started and has no new attributes, saving a stateless session typically does not send an ID to the client; this avoids creating sessions on every read-only GET.

### `WebSession` methods to know

| API | Meaning | Usage notes |
| --- | --- | --- |
| `getId()` | Reads the current ID. | Value changes **after `changeSessionId()` completes**. |
| `getAttributes()` | Accesses the session's attribute map. | Adding an attribute can implicitly start the session. |
| `getAttribute(name)` / `getRequiredAttribute(name)` | Retrieves an attribute by name. | `getRequiredAttribute` throws if missing. |
| `start()` | Explicitly marks the session as started. | Simply calling `getSession()` does not mean the session is started. |
| `isStarted()` | Whether started manually or via attributes. | Useful when testing session cookie emission. |
| `changeSessionId()` | Returns `Mono<Void>` to rotate the ID and update storage. | Must **compose the publisher into the pipeline**. |
| `invalidate()` | Returns `Mono<Void>` to invalidate the session and clear storage. | Not equivalent to `changeSessionId()`. |
| `save()` | Returns `Mono<Void>` to save via the store. | Framework usually calls this **before response commit**; applications should not invoke it arbitrarily. |
| `setMaxIdleTime(Duration)` | Sets maximum idle duration. | Does not immediately expire the store when the setter runs. |
| `getLastAccessTime()`, `getCreationTime()` | Timestamps managed by the session. | Use for controlled diagnostics; do not guess expiry from a standalone cookie. |

## 4. Reactive is asynchronous: `changeSessionId()` must be subscribed

On Servlet, `HttpServletRequest.changeSessionId()` executes synchronously and returns the new ID. On WebFlux:

```java
Mono<Void> rotation = session.changeSessionId();
```

This is a **publisher describing an operation**, not a synchronous fire-and-forget call whose result can be ignored. The right usage is composing `Mono<Void>` into the processing chain that WebFlux subscribes to.

### 4.1. Correct example: composing into the pipeline

```java
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

final class SessionRotationService {

    Mono<Void> rotateAfterPrivilegeElevation(ServerWebExchange exchange) {
        return exchange.getSession()
            .flatMap(session -> session.changeSessionId());
    }
}
```

The authentication/authorization layer must call `rotateAfterPrivilegeElevation` **after verifying privilege elevation succeeded**, and return/chain that publisher before sending the response. **Do not expose a public ID-rotation endpoint just because this service exists**: browser requests require authentication, authorization, CSRF, and proper concurrency control.

### 4.2. Example verifying the ID before/after

```java
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

record SessionRotationObservation(boolean changed) {}

Mono<SessionRotationObservation> rotate(ServerWebExchange exchange) {
    return exchange.getSession().flatMap(session -> {
        String before = session.getId();
        return session.changeSessionId()
            .then(Mono.fromSupplier(() ->
                new SessionRotationObservation(
                    !before.equals(session.getId()))));
    });
}
```

Read `session.getId()` **after** `then(...)` to ensure the ID-rotation operation has finished. The example returns only a **boolean** and never emits raw session IDs to logs, metrics, JSON, or responses. With a real session store, if ID rotation fails, the publisher must propagate the error; never use `onErrorResume` to silently continue an unprotected login.

### 4.3. Reactive anti-patterns

```java
// WRONG: calls and discards publisher; operation is not wired into the response pipeline.
exchange.getSession().doOnNext(session -> session.changeSessionId());

// WRONG: creates an independent subscription, likely running after response commit.
exchange.getSession().subscribe(session -> session.changeSessionId().subscribe());

// WRONG: blocks the event loop, causing BlockHound/IllegalStateException or hurting throughput.
exchange.getSession().block().changeSessionId().block();

// CORRECT: flatMap + return Mono to the processing pipeline.
return exchange.getSession().flatMap(session -> session.changeSessionId());
```

These are **illustrative snippets**, not a standalone Java file. `doOnNext` in the wrong example only creates an inner publisher without consuming it; manual `subscribe()` detaches work from the HTTP lifecycle; `block()` is unsuitable on a Netty event loop. Similarly, when **invalidating a session**, return `exchange.getSession().flatMap(WebSession::invalidate)`.

## 5. When does Spring Security Reactive rotate the session ID automatically?

For default form login using session-based authentication, Spring Security provides `org.springframework.security.web.server.context.WebSessionServerSecurityContextRepository`.

It is an implementation of `ServerSecurityContextRepository` that stores `SecurityContext` in `WebSession`. **The Javadoc confirms: when saving a `SecurityContext`, the repository rotates the session ID to protect against session fixation.**

Repository contract:

```java
Mono<Void> save(ServerWebExchange exchange, SecurityContext context);
Mono<SecurityContext> load(ServerWebExchange exchange);
```

- `save(...)` participates in saving `Authentication`/`SecurityContext` and rotates the ID per the implementation.
- `load(...)` reads back the context; returns `Mono.empty()` when none exists.
- Saving the context is not equivalent to merely calling `ReactiveSecurityContextHolder.withAuthentication(...)` inside a reactive chain. If the security context must **persist across HTTP requests**, it must be saved to the repository properly.
- `SecurityContext` and the session cookie are separate layers: subsequent requests restore the context only if they send the right ID and the session store finds the state.

### 5.1. Typical form login flow

```mermaid
sequenceDiagram
    participant Browser as Browser
    participant Login as AuthenticationWebFilter
    participant Auth as ReactiveAuthenticationManager
    participant Repo as WebSessionServerSecurityContextRepository
    participant Session as WebSession / Store
    Browser->>Login: POST /login + credentials + cookie + CSRF token
    Note over Login: CsrfWebFilter validates token before login
    Login->>Auth: authenticate(credentials)
    alt Authentication fails
        Auth-->>Login: AuthenticationException
        Login-->>Browser: Failure handler, no privilege escalation
    else Authentication succeeds
        Auth-->>Login: Authenticated Authentication
        Login->>Repo: save(exchange, SecurityContext)
        Repo->>Session: Save context + changeSessionId()
        Session-->>Repo: New ID once publisher completes
        Login-->>Browser: Success response + new session cookie
    end
```

Key point: WebFlux **does not use Servlet's `SessionFixationConfigurer`**. Do not copy `http.sessionManagement(session -> session.sessionFixation(...))` from `HttpSecurity` into `ServerHttpSecurity`. Fixation protection for Reactive form login is tied to **saving the security context into `WebSession`**, not a synchronous Servlet `SessionAuthenticationStrategy`.

### 5.2. Does the ID only change after login?

**No.** Per `WebSessionServerSecurityContextRepository`'s contract, **whenever `SecurityContext` is saved**, the ID rotates. Standard form login normally saves the context on fresh authentication success, yet if custom code invokes `save(...)` repeatedly without need, the ID can rotate repeatedly.

Moreover, **another** component can also rotate the ID: `WebSessionServerCsrfTokenRepository` implements `saveToken(...)` by updating attributes and calling `session.changeSessionId()`. Therefore, observing two different `SESSION` cookies is **not enough to conclude the user just logged in**.

Tests should distinguish:

1. **ID rotation from saving security context**: unit-test `WebSessionServerSecurityContextRepository.save(...)` directly.
2. **ID rotation from issuing/revoking a CSRF token**: test `WebSessionServerCsrfTokenRepository.saveToken(...)` when using that repository.
3. **Manual ID rotation**: the application calls `WebSession.changeSessionId()` at a custom privilege-elevation point.
4. **Creating a new session**: invalidation/timeout causes the client to map to a different `WebSession` — not rotating the ID of the same session.

Do not build an audit system based on "SESSION cookie changed = login." To detect logins, use reliable **authentication events/hooks** and log only non-sensitive metadata.

## 6. Configuring `SecurityWebFilterChain` for session-based apps

A minimal WebFlux application using form login, a protected endpoint, and CSRF:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveSessionSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(ex -> ex
                .pathMatchers("/login", "/csrf", "/assets/**").permitAll()
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .build();
    }
}
```

`csrf(Customizer.withDefaults())` simply makes intent explicit: CSRF is **enabled by default** in WebFlux. `permitAll()` on `GET /csrf`/`GET /login` does not exempt `POST /login` from CSRF. For form login using cookie sessions, a valid CSRF token must be issued and submitted.

### 6.1. Test user for the following examples

For example, you can add a user in test configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.MapReactiveUserDetailsService;
import org.springframework.security.core.userdetails.ReactiveUserDetailsService;

// Inside a @Configuration class used ONLY for test/dev:
@Bean
ReactiveUserDetailsService testUsers() {
    return new MapReactiveUserDetailsService(
        User.withUsername("alice")
            .password("{noop}test-password")
            .roles("USER")
            .build());
}
```

`{noop}` is **for learning/testing only**; never use plaintext passwords in production. In real systems, use a secure password encoder, secret management, brute-force protection, and appropriate authentication policies.

### 6.2. Custom `ServerSecurityContextRepository`: risk of losing rotation

When customizing authentication, `ServerHttpSecurity.formLogin(...).securityContextRepository(...)` decides where form login **writes the context**; `ServerHttpSecurity.securityContextRepository(...)` relates to where the chain **reads the context**. These components must be aligned.

```java
import org.springframework.security.web.server.context.WebSessionServerSecurityContextRepository;

// Place inside a @Bean SecurityWebFilterChain method that has ServerHttpSecurity http:
var contexts = new WebSessionServerSecurityContextRepository();

return http
    .securityContextRepository(contexts)
    .authorizeExchange(ex -> ex
        .pathMatchers("/login", "/csrf").permitAll()
        .anyExchange().authenticated())
    .formLogin(login -> login.securityContextRepository(contexts))
    .csrf(Customizer.withDefaults())
    .build();
```

This snippet is an **alternative** to the configuration in section 6; do not create two conflicting `SecurityWebFilterChain` beans. Ordinary applications should keep the default; customize only when genuinely necessary.

If a custom `ServerSecurityContextRepository` only saves `SecurityContext` without **rotating the session ID**, you cannot assume the application still prevents fixation by default. If using `NoOpServerSecurityContextRepository` in a fully stateless app, the threat model is bearer-token authentication rather than session cookies; do not use stateless config as a way to disable persistence for an app that still relies on stateful form login.

## 7. When is `WebSession` started and persisted?

This is the source of many "GET accessed session without issuing a cookie" issues in WebFlux. Per Spring Framework's contract:

- `exchange.getSession()` creates/retrieves **a `Mono<WebSession>`**; it may be an unstarted session.
- `session.start()` marks the session for persistence; adding an attribute to `session.getAttributes()` can also implicitly start the session.
- `session.isStarted()` reports that state.
- `session.save()` is called by `WebSessionManager` before response commit; **applications should not call `save()` arbitrarily** in handlers.
- If a new session was never started and has no attributes, `save()` may neither persist state nor issue a cookie to the browser.

### 7.1. Example: explicitly starting a session (only when needed)

```java
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

Mono<Void> ensureSessionStarted(ServerWebExchange exchange) {
    return exchange.getSession().doOnNext(session -> session.start()).then();
}
```

This is only needed when the application **deliberately wants to create a session**. Do not call `start()` on every public request: unnecessary session creation inflates cookies, store capacity, and session management surface.

### 7.2. GET publishing CSRF token: the session can be created by the repository

With `WebSessionServerCsrfTokenRepository`, the token is held in attributes; when generating and saving a token, the repository may implicitly start the session and rotate the session ID. If an endpoint only retrieves `Mono<CsrfToken>` from the exchange without **consuming the publisher**, the token may never be saved or emitted to the client.

Example endpoint serving **the token processed by the request handler**:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

record CsrfView(String headerName, String parameterName, String token) {}

@RestController
class CsrfTokenApi {
    @GetMapping("/csrf")
    Mono<ResponseEntity<CsrfView>> csrf(ServerWebExchange exchange) {
        Mono<CsrfToken> source =
            exchange.getAttribute(CsrfToken.class.getName());

        if (source == null) {
            return Mono.error(new IllegalStateException(
                "CsrfWebFilter has not provided a CSRF token publisher"));
        }

        return source.map(csrf -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new CsrfView(
                csrf.getHeaderName(),
                csrf.getParameterName(),
                csrf.getToken())));
    }
}
```

`map(...)` ensures loading/generating/saving the token occurs inside the response pipeline subscribed to by WebFlux. Spring Security 6+ may XOR-mask the returned token; the frontend must send **the exact published token**, not substitute the raw token from the repository.

## 8. The `SESSION` cookie and `CookieWebSessionIdResolver`

WebFlux normally uses `CookieWebSessionIdResolver` with the default cookie name **`SESSION`**. When the session ID changes, the resolver sends the new ID to the browser in the response. The cookie name, scope, and flags can be customized; when using Spring Session or a gateway, verify the actual `Set-Cookie` response header rather than relying solely on code.

### 8.1. Secure cookie configuration example

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.server.session.CookieWebSessionIdResolver;
import org.springframework.web.server.session.WebSessionIdResolver;

@Configuration
class ReactiveSessionCookieConfiguration {

    @Bean
    WebSessionIdResolver webSessionIdResolver() {
        var resolver = new CookieWebSessionIdResolver();
        resolver.setCookieName("SESSION");
        resolver.addCookieInitializer(cookie -> cookie
            .path("/")
            .httpOnly(true)
            .secure(true)
            .sameSite("Lax"));
        return resolver;
    }
}
```

**Applicability conditions:** This example targets applications deployed over **HTTPS**, where browsers can send `Secure` cookies. If the app runs over plain HTTP in a test environment, `Secure` cookies may not be sent back by the browser. With TLS termination, configure trusted proxy/forwarded headers and verify real cookie behavior in the browser.

### 8.2. Effects and limits of cookie flags

| Attribute | Which risk does it reduce? | What does it not replace? |
| --- | --- | --- |
| `Secure` | Reduces the chance of sending session cookies over unencrypted HTTP. | Does not perform post-login ID rotation. |
| `HttpOnly` | Reduces the ability of JavaScript to read the session ID via `document.cookie`. | Does not prevent all forms of session theft/cookie injection. |
| `SameSite=Lax/Strict` | Reduces certain cross-site requests from automatically sending cookies. | **Does not replace CSRF tokens**, especially with complex flows or varying browser policies. |
| `Path=/` | Defines the path scope receiving the cookie. | Does not itself restrict resource access control. |
| Avoiding arbitrary `Domain` | Restricts cookie scope and risk of subdomains causing cookie shadowing/tossing. | Does not replace session ID rotation. |
| Session `Max-Age` | Limits how long the cookie persists in the browser. | Does not destroy server state if store/TTL is managed separately. |

If you want to use the **`__Host-`** cookie name prefix, browsers require `Secure`, `Path=/`, and **no `Domain`**. For instance, you can set `resolver.setCookieName("__Host-SESSION")` when genuinely deployed over HTTPS and satisfying those constraints; update the cookie name accordingly in frontend/tests and clear old cookies during migration.

### 8.3. Avoid multiple simultaneous session ID transports

`CookieWebSessionIdResolver` identifies sessions via cookies. Spring Framework also supports `HeaderWebSessionIdResolver` using headers in suitable architectures. When integrating SPAs/browsers and API clients, do not arbitrarily read session IDs from query strings or custom headers sent by any origin without evaluating the architecture and CORS.

**CSRF's threat model is tied to browser-automatically-sent credentials.** If an API exclusively uses bearer tokens explicitly attached by the client in `Authorization` and never uses cookies to authenticate, its CSRF risk profile differs. However, never use that as an excuse to drop protection on endpoints that **still** rely on session cookies in the same application.

## 9. Login, logout, and session timeout are not the same operation

### 9.1. After successful login

In a WebFlux form login flow using `WebSessionServerSecurityContextRepository`:

1. Browser sends `POST /login` with the current cookie and a valid CSRF token.
2. `ReactiveAuthenticationManager` authenticates the credentials.
3. Authentication filter creates/saves `SecurityContext`.
4. Repository stores the context in `WebSession` and rotates the ID.
5. Response emits the active session ID; browser must send **the new cookie** on subsequent requests.

**Do not assert that the ID can only change at step 4.** If an earlier GET form saved a CSRF token, the CSRF repository may also have rotated the ID, so snapshot the cookie *immediately before POST login* and compare it against the cookie *after login*.

### 9.2. Default logout on WebFlux

Per Spring Security Reactive documentation, the default logout endpoint clears data in `ServerCsrfTokenRepository` and `ServerSecurityContextRepository`, then redirects to the login page. **Invalidating the entire `WebSession`** is an additional option to configure if the application requires it.

Example combining logout handlers:

```java
import org.springframework.security.web.server.authentication.logout.DelegatingServerLogoutHandler;
import org.springframework.security.web.server.authentication.logout.SecurityContextServerLogoutHandler;
import org.springframework.security.web.server.authentication.logout.WebSessionServerLogoutHandler;

// Inside @Bean SecurityWebFilterChain configuration, before return http...:
var logoutHandlers = new DelegatingServerLogoutHandler(
    new SecurityContextServerLogoutHandler(),
    new WebSessionServerLogoutHandler());

// Inside ServerHttpSecurity builder:
.logout(logout -> logout.logoutHandler(logoutHandlers))
```

`SecurityContextServerLogoutHandler` handles the security context, while `WebSessionServerLogoutHandler` invokes invalidation on the current `WebSession`. If replacing the default logout handler with custom handlers, verify that **CSRF cleanup** remains appropriate; invalidating the session clears all session attributes, not just authentication.

This is a **configuration snippet** replacing default logout, not a standalone Java file. On a `POST /logout` request, CSRF protection must still remain active. Never turn logout into a side-effecting GET just to avoid sending a token.

### 9.3. Invalidate and rotating ID solve two different problems

| API/action | Current ID | Attributes | Session state after request |
| --- | --- | --- | --- |
| `changeSessionId()` | Creates new ID for **same session**. | **Preserves** attributes. | Continues the session under the new identifier. |
| `invalidate()` | Old ID is invalidated. | **Clears** attributes. | Old session is unusable; client needs a new session to continue. |
| `maxIdleTime` timeout in store | Old ID is unusable after expiry. | Store no longer serves that state. | Next request may be issued a new session. |
| Clearing `SecurityContext` | ID/session may still exist. | Context removed; other attributes may remain. | Old `Authentication` is gone from context. |
| Clearing CSRF token | ID may rotate depending on repository. | Only CSRF token removed. | New token must be issued before frontend sends unsafe requests. |

**Do not assume every login wipes the entire session; nor assume logout always invalidates the session.** Test actual policies according to the registered handlers/repositories.

### 9.4. Timeout and Spring Session

`WebSession.setMaxIdleTime(Duration)` configures the maximum idle duration for a session; expiration is governed by **the session store and access timestamps**, not merely inspecting an aged cookie. With Spring Session/Redis, TTL, persistence, serialization, multiple nodes, and session cleanup all affect the outcome.

In integration tests, to verify expiry:

- Create session A, obtain cookie A, and store a test context.
- Let session A genuinely expire in the store (using a test clock or short TTL).
- Send old cookie A to a protected endpoint; **must not** restore privileges from the old session.
- Create session B and log in again; verify new tokens/cookies work normally.

Do not replace real TTL tests with excessively long `Thread.sleep(...)` calls in CI if a controllable clock/store is available. `MockWebSession.setMaxIdleTime(...)` alone **does not prove** the real manager/store evicts expired sessions.

## 10. Unit testing `WebSession.changeSessionId()` with StepVerifier

`MockWebSession` from `spring-test` lets you test the session contract in memory. The following tests **do not execute HTTP filters**, only object behavior.

### 10.1. Rotating ID while preserving attributes

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.server.MockWebSession;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.*;

class WebSessionIdentityTest {

    @Test
    void changeSessionIdKeepsAttributes() {
        var session = new MockWebSession();
        session.getAttributes().put("cartId", "cart-42");
        String idBefore = session.getId();

        StepVerifier.create(session.changeSessionId())
            .verifyComplete();

        assertNotEquals(idBefore, session.getId());
        assertEquals("cart-42", session.getAttribute("cartId"));
    }

    @Test
    void invalidateClearsSessionAttributes() {
        var session = new MockWebSession();
        session.getAttributes().put("cartId", "cart-42");

        StepVerifier.create(session.invalidate())
            .verifyComplete();

        assertTrue(session.getAttributes().isEmpty());
    }

    @Test
    void explicitStartMarksNewSessionStarted() {
        var session = new MockWebSession();
        assertFalse(session.isStarted());

        session.start();
        assertTrue(session.isStarted());
    }
}
```

**Test takeaway:** `getId()` changes after subscribing to `changeSessionId()`; `cartId` is not cleared simply because the ID changed. `invalidate()`, by contrast, clears attributes. The `isStarted()` test demonstrates why a session can exist as an object yet still not cause the browser to receive a cookie.

### 10.2. Using `MockServerWebExchange` to share the same session across two requests

```java
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.mock.web.server.MockWebSession;

static MockServerWebExchange exchangeFor(MockWebSession session, String path) {
    return MockServerWebExchange.builder(
            MockServerHttpRequest.get(path))
        .session(session)
        .build();
}
```

This is a **helper** placed inside a test class, not a standalone Java class. `MockServerWebExchange.from(request)` quickly builds an exchange, yet **does not automatically ensure** two exchanges built on separate lines share the same session. `builder(request).session(session)` makes explicit that we are simulating **the same `MockWebSession` object** across requests.

## 11. Unit testing `WebSessionServerSecurityContextRepository`

The central test for this topic is that **saving the context rotates the ID**, not merely calling `changeSessionId()` manually. With `spring-security-web`, `spring-test`, `reactor-test`, and JUnit 5:

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.mock.web.server.MockWebSession;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.AuthorityUtils;
import org.springframework.security.core.context.SecurityContextImpl;
import org.springframework.security.web.server.context.WebSessionServerSecurityContextRepository;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.*;

class WebSessionSecurityContextRotationTest {

    @Test
    void savingContextRotatesIdAndPreservesBusinessAttributes() {
        var session = new MockWebSession();
        session.getAttributes().put("cartId", "cart-42");
        var beforeLogin = MockServerWebExchange.builder(
                MockServerHttpRequest.get("/before-login"))
            .session(session)
            .build();
        String oldId = session.getId();

        var auth = UsernamePasswordAuthenticationToken.authenticated(
            "alice", "N/A",
            AuthorityUtils.createAuthorityList("ROLE_USER"));
        var context = new SecurityContextImpl(auth);

        var repository = new WebSessionServerSecurityContextRepository();
        StepVerifier.create(repository.save(beforeLogin, context))
            .verifyComplete();

        assertNotEquals(oldId, session.getId());
        assertEquals("cart-42", session.getAttribute("cartId"));

        // Different exchange, but the same WebSession is passed explicitly.
        var afterLogin = MockServerWebExchange.builder(
                MockServerHttpRequest.get("/me"))
            .session(session)
            .build();

        StepVerifier.create(repository.load(afterLogin))
            .assertNext(loaded -> {
                assertNotNull(loaded.getAuthentication());
                assertEquals("alice",
                    loaded.getAuthentication().getName());
            })
            .verifyComplete();
    }
}
```

The test proves three things: (1) `repository.save(...)` is subscribed and the ID changes; (2) attributes of the same session remain; (3) `repository.load(...)` retrieves `Authentication` on a new request **using the same session**. It does not prove that a distributed cookie/session store actually deletes the old ID mapping — an HTTP integration test is needed for that.

### 11.1. Why not test using `mockUser()`?

`SecurityMockServerConfigurers.mockUser()` injects a test identity into the request's security context; it **does not necessarily execute a real POST login flow and form login's repository save**. Therefore:

- Use `mockUser()` to test authorization or CSRF in isolated requests.
- Use direct tests of `WebSessionServerSecurityContextRepository.save(...)` to verify the repository contract.
- Use **POST /login with real test credentials** to verify the application rotates the session cookie on successful authentication.

If you replace the default repository with a custom repository, all three test types must be maintained; a custom implementation that saves the context successfully without rotating the ID poses a session fixation risk with cookie auth.

## 12. Unit test: saving a CSRF token can also rotate the session ID

A common trap in Reactive apps is assuming "session ID changed means the user just logged in." Spring Security's `WebSessionServerCsrfTokenRepository` implements `saveToken(...)` by updating the token attribute and **calling `session.changeSessionId()`**.

Standalone test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.mock.web.server.MockWebSession;
import org.springframework.security.web.server.csrf.WebSessionServerCsrfTokenRepository;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.*;

class WebSessionCsrfIdRotationTest {

    @Test
    void savingCsrfTokenMayRotateSessionId() {
        var session = new MockWebSession();
        session.getAttributes().put("cartId", "cart-42");
        var exchange = MockServerWebExchange.builder(
                MockServerHttpRequest.get("/csrf"))
            .session(session)
            .build();
        String idBefore = session.getId();

        var repository = new WebSessionServerCsrfTokenRepository();
        StepVerifier.create(repository.generateToken(exchange)
                .flatMap(token -> repository.saveToken(exchange, token)))
            .verifyComplete();

        // Reflects the Spring Security implementation under test;
        // re-verify when upgrading versions.
        assertNotEquals(idBefore, session.getId());
        assertEquals("cart-42", session.getAttribute("cartId"));
    }
}
```

**Consequence:** If both GET generating a CSRF token and POST login change the session cookie, those are two operations with **distinct causes**. Tests must compare IDs/cookies at the proper checkpoints while checking the session store. Never remove `WebSessionServerCsrfTokenRepository` or disable CSRF just to make the session ID "more stable."

## 13. HTTP integration test with `WebTestClient`: ID A → B after login

Unit tests using `MockWebSession` do not fully simulate the client receiving `Set-Cookie` and the store looking up the session from the cookie. The end-to-end test must:

1. Call `GET /csrf` so the server issues a token and session cookie **A**.
2. Send `POST /login` with cookie A, valid credentials, and the newly received CSRF token.
3. Verify the login response issues cookie **B** and **`A != B`**.
4. Call the authenticated endpoint `GET /me` using B; must retrieve the expected identity.
5. Call `GET /me` using **old A from another client**; must not receive B's authenticated privileges.

### 13.1. User identity endpoint

```java
import java.security.Principal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class IdentityEndpoint {
    @GetMapping("/me")
    Mono<String> me(Mono<Principal> principal) {
        return principal.map(Principal::getName);
    }
}
```

In the `SecurityWebFilterChain` from section 6, `GET /me` falls under `anyExchange().authenticated()`. Unauthenticated browsers must be redirected to login or receive `401` depending on configuration; logged-in users must be able to read their own name.

### 13.2. Creating a WebTestClient wired with the security filter chain

The snippet below assumes the test boots a Spring application context containing security beans, controllers, the test user, and JSON serialization:

```java
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

class ReactiveLoginCookieTest {
    @Autowired
    ApplicationContext context;

    private WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }
}
```

This is a **test class skeleton**; add `@SpringBootTest` and appropriate test configurations/annotations to run it. With `@AutoConfigureWebTestClient`, you can also inject the Spring Boot-provided client. When testing against a **real container/network/session store**, use `WebTestClient.bindToServer()` or a client targeting the port provided by `@SpringBootTest(webEnvironment = RANDOM_PORT)`.

### 13.3. Testing GET issuing cookie A, login issuing B

Add the following test to `ReactiveLoginCookieTest`, using record `CsrfView` from section 7 and user `alice` from section 6:

```java
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseCookie;
import org.springframework.test.web.reactive.server.EntityExchangeResult;
import org.springframework.web.reactive.function.BodyInserters;

import static org.junit.jupiter.api.Assertions.*;

@Test
void loginReplacesSessionIdentifierAndOldIdLosesAccess() {
    EntityExchangeResult<CsrfView> get = client
        .get().uri("/csrf")
        .exchange()
        .expectStatus().isOk()
        .expectBody(CsrfView.class)
        .returnResult();

    CsrfView csrf = get.getResponseBody();
    ResponseCookie cookieA = get.getResponseCookies().getFirst("SESSION");
    assertNotNull(csrf);
    assertNotNull(cookieA);

    var login = client.post().uri("/login")
        .cookie(cookieA.getName(), cookieA.getValue())
        .contentType(MediaType.APPLICATION_FORM_URLENCODED)
        .body(BodyInserters.fromFormData("username", "alice")
            .with("password", "test-password")
            .with(csrf.parameterName(), csrf.token()))
        .exchange()
        .expectStatus().is3xxRedirection()
        .expectBody()
        .returnResult();

    ResponseCookie cookieB = login.getResponseCookies().getFirst("SESSION");
    assertNotNull(cookieB);
    assertNotEquals(cookieA.getValue(), cookieB.getValue());

    client.get().uri("/me")
        .cookie(cookieB.getName(), cookieB.getValue())
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class).isEqualTo("alice");

    // Client intentionally holds old ID A instead of using a cookie jar that auto-updated to B.
    client.get().uri("/me")
        .cookie(cookieA.getName(), cookieA.getValue())
        .exchange()
        .expectStatus().is3xxRedirection(); // Default form login.
}
```

**Preconditions to run:** the app needs `GET /csrf`, `GET /me`, form login with the test user, CSRF, and session cookie named `SESSION`. If the resolver changes the cookie name, update `"SESSION"` in the test. Use the exact token from `GET /csrf`: that token may already be XOR-masked, and `POST /login` sends the verbatim value from the response. Do not use `mockUser()` or the `csrf()` test mutator for this test, as the goal is verifying **real token/cookie generation and authentication flows**.

**Limitation of the final assertion:** On default form login, anonymous requests typically redirect; for an API returning `401`, assert unauthenticated accordingly. **Do not force every app to return 302**. The true invariant is **cookie A must not cause `/me` to return "alice"**.

### 13.4. Why test against a real container/session store?

`WebTestClient.bindToApplicationContext(...)` runs filters using a test mock exchange and session manager; it checks code/security chains very well. However, with Redis/Spring Session and a load balancer, you still need a live integration test:

```text
Client A: GET /csrf             -> token A + session cookie A
Client A: POST /login           -> session cookie B
Client A: GET /me with B        -> alice
Client B: GET /me with old A    -> unauthenticated
Client B: try A on another node -> unauthenticated
```

Test with **two independent cookie jars** and a session store matching the production topology. A system can issue new cookie B yet **still leave A mapped to B's `SecurityContext` due to a store/proxy bug**, which is why asserting `cookieA != cookieB` alone is insufficient.

## 14. Tricky scenarios when the session ID changes

### 14.1. Two tabs in the same browser

Two tabs generally share the `SESSION` cookie. Tab A has an open form holding an older CSRF token; tab B just logged in or logged out, changing the session ID/token. Tab A may send a request with the new cookie and the stale state's token.

The outcome depends on the session repository and CSRF lifecycle:

- **Only rotating the ID of the same session:** a raw CSRF token in attributes may still be retained.
- **CSRF token cleared/revoked separately:** tab A using the old token may receive `403`.
- **Invalidating the session on logout:** tab A loses its authenticated session; it must reload the form/token and may need to log in again.
- **XOR masking:** two GETs showing different rendered tokens **do not prove** the expected token or session changed.

Do not fix a post-login `403` by disabling CSRF or removing session ID rotation. Identify **which session the cookie belongs to, where the expected token lives, and which raw/masked format the request handler expects from the client**.

### 14.2. Concurrent requests while cookie A rotates to B

In real HTTP, request R1 using cookie A may still be in flight when response R2 emits cookie B. A browser may have already dispatched another request with A **before receiving B**. Concurrency testing must avoid assuming strict network ordering.

The security goal is **never letting A continue to be accepted as an authenticated ID once privilege elevation completes**. The system needs an explicit policy for requests started prior to rotation, write operations, and nodes handling the same session.

If the application calls `changeSessionId()` repeatedly merely because context is saved repeatedly, cookies will churn continuously. Audit when `WebSessionServerSecurityContextRepository.save(...)` is called rather than keeping alias A valid to paper over UI errors.

### 14.3. Session fixation and session hijacking are not the same

| Issue | When the attacker knows/controls the ID | Primary defense |
| --- | --- | --- |
| **Session fixation** | **Before the victim authenticates/elevates privileges** | Rotate ID after authentication; revoke privileges of the old ID. |
| **Session hijacking** | Stealing/reusing an ID **that already holds privileges** | HTTPS, cookie flags, XSS mitigation, timeouts, anomaly detection, session revocation, etc. |
| **CSRF** | Browser automatically sends credentials to the server on a forged request | CSRF tokens in headers/forms, cookie policies, appropriate origin checks. |

Rotating the ID after login **cannot prevent every later attack that steals ID B**. It closes the privilege-escalation window from A → B. Combine it with the other HTTP/browser defense layers in `SPRING_SECURITY_HTTP_PROTECTION`.

### 14.4. Never use the ID as application data

Some systems have a habit of storing `session.getId()` in business records or using it as a correlation ID. This both **leaks a sensitive credential** and breaks whenever the ID is legitimately rotated. Use an independent correlation/request ID with an appropriate lifecycle; if session linkage is required for auditing, use a separately protected reference token and never store/display raw session IDs.

## 15. Regression test matrix

| ID | Precondition | Action | Expectation |
| --- | --- | --- | --- |
| R01 | New unstarted WebSession | Only call `exchange.getSession()` | Does not require emitting a session cookie by default. |
| R02 | Unstarted WebSession | Call `session.start()` then complete response | Session is managed as a started session. |
| R03 | Session with `cartId` | Subscribe to `changeSessionId()` | ID changes; `cartId` remains. |
| R04 | Session with attributes | Subscribe to `invalidate()` | Attributes cleared; old session invalidated. |
| R05 | Session with ID A | Call `changeSessionId()` but discard publisher | Test must catch that unsubscribed work cannot be relied on. |
| R06 | Session with ID A | `WebSessionServerSecurityContextRepository.save(context)` | ID changes; `SecurityContext` is readable afterward. |
| R07 | Session A with saved context | New exchange using **same session A with rotated ID** | `load(...)` returns the proper `Authentication`. |
| R08 | Custom context repository | Save/load works without rotation | Test must detect missing fixation protection when using cookie auth. |
| R09 | `GET /csrf` without token | Consume `Mono<CsrfToken>` | Token generated/saved; cookie/ID per repository. |
| R10 | `WebSessionServerCsrfTokenRepository.saveToken` | Save token | Observe possible ID rotation per implementation. |
| R11 | Browser has cookie A/token from GET | POST login with valid credentials, valid CSRF | Login succeeds; cookie B belongs to authenticated session. |
| R12 | Browser has cookie B | GET `/me` | Returns the logged-in user. |
| R13 | Independent browser holding only old A | GET `/me` after login | **Does not** restore B's `Authentication`. |
| R14 | Wrong password | POST /login | No authenticated state created; do not infer rotation from failure. |
| R15 | POST login missing CSRF token | Send cookie without token | Rejected by CSRF protection, absent explicit designed exceptions. |
| R16 | Already logged in | Open form in old tab | Inspect raw/masked token and session/cookie without disabling CSRF. |
| R17 | Has Authentication | Default logout | Security context/CSRF token cleaned per handler; verify session policy. |
| R18 | With `WebSessionServerLogoutHandler` | Valid POST logout | Session invalidated; old cookie B loses privileges. |
| R19 | Session A past idle timeout | Resend A | Does not restore old context; session manager/store enforces expiry. |
| R20 | Multi-node Redis/session store | Login on node 1, try cookie A on node 2 | A has no privileges; B is recognized per policy. |
| R21 | Cookie `Secure`/`HttpOnly`/`SameSite` | GET and login over HTTPS | Flags and scope correct on real `Set-Cookie`. |
| R22 | Custom logout replacing default | Verify cleanup | Must not omit clearing context, CSRF token, or invalidation per policy. |
| R23 | Cross-origin JSON API client | Send credentials + CSRF header | CORS, cookie `SameSite`, and request handler all behave properly. |
| R24 | Two concurrent requests during rotation | Send cookies A/B in controlled order | Must not keep alias A → authenticated state outside safe policy. |

**Sensible execution order:** isolated `WebSession` tests → repository unit tests → security chain via `WebTestClient` → browser E2E → real container/session store. Each layer tests a different contract; mock exchanges **cannot replace** testing Redis, proxies, and real cookie persistence.

### Tips for assertions that do not leak session IDs

```java
assertNotEquals(beforeId, afterId);
assertEquals("cart-42", session.getAttribute("cartId"));

// Do not:
// System.out.println("Session token is " + session.getId());
// log.info("Cookie: {}", response.getHeaders().getFirst("Set-Cookie"));
```

If an assertion fails, the test framework may print string values automatically; for real session IDs, prefer assertions with static messages or boolean comparisons that report **"session ID was not rotated"** instead of leaking both values into CI logs. Unit test examples use mock IDs, while production integration tests must enforce redaction policies.

## 16. Diagnosing WebSession configuration conflicts

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| GET acquires `Mono<WebSession>` but no cookie appears | Session not `start()`ed and has no attributes | Check `isStarted()`/state at response commit; do not create sessions on pointless GETs. |
| Called `changeSessionId()` yet ID stayed the same | Publisher was never subscribed; called inside `doOnNext` without chaining | Return `Mono<Void>` from `flatMap`; verify with `StepVerifier`. |
| Cookie ID does not change after login | Form login uses a custom non-rotating repository, or test lacked valid session A | Check where `SecurityContext` is saved; inspect real requests/responses. |
| Cookie ID changes right on `GET /csrf` | CSRF repository can call `changeSessionId()` when saving the token | Test `WebSessionServerCsrfTokenRepository.saveToken` separately; do not assume login occurred. |
| Session ID changes on every request | Custom code repeatedly calls `save(SecurityContext)` or `changeSessionId()` | Trace call sites and authentication success timing; never keep old aliases as a workaround. |
| Login returns success but next request is anonymous | Security context wasn't saved, or form login uses a different repository from the reading chain | Check `formLogin.securityContextRepository` and `securityContextRepository`. |
| Cookie B is not sent by the browser | HTTPS/`Secure`/`SameSite`/`Path`/`Domain` or reverse proxy misconfigured | Inspect `Set-Cookie` on login, `Cookie` on next GET, and trusted proxy headers. |
| New session loses shopping cart | App manually invalidated/replaced the session or cleaned business state | Distinguish same-session ID rotation from creating a brand-new session. |
| Form in another tab gets `403` after login/logout | Stale CSRF token, different session, raw/masked token mismatch | Fetch token for the current session; verify header/form and CSRF request handler. |
| Returned CSRF token differs from stored raw token | XOR masking in Spring Security 6+ | Do not compare strings directly; send the exact token published by the handler. |
| Attributes remain after logout | Default logout does not necessarily invalidate the entire `WebSession` | Add `WebSessionServerLogoutHandler` if policy requires destroying the session. |
| Spring Session/Redis lets old A read B's context | Store kept old mapping or race during ID change | Test two cookie jars across nodes; inspect invalidation/aliasing. |
| `WebTestClient` passes but browser fails | Cookie jar, CORS/credentials, TLS, redirects, or real store differ from mocks | Test via HTTP browser/network and a production-like proxy/store. |
| `setMaxIdleTime` called yet session hasn't expired | Timeout is enforced by the session store over time, not an immediate setter | Control test TTL/clock; verify the store evicted A. |
| User has Authentication in unit test without cookie | Used `mockUser()`/mock context, bypassing persistence | Test real login and `ServerSecurityContextRepository`. |

**Investigation sequence:** which chain handles the request → did resolver read the cookie → which session did store return → `isStarted`/attributes → did auth filter save context → did repository rotate ID → does response emit active ID cookie → which cookie does next request send → do CSRF/authorization reject it → do logout/timeout clean up. Never write raw cookies/session IDs, `Authorization`, or CSRF tokens to logs while diagnosing.

### Avoid confusing CSRF `403` with authorization `401/403`

After a session changes, a `POST` missing a CSRF token can return `403` **before reaching the controller**, whereas `GET /me` with an old ID is typically treated as an **unauthenticated** request. Two different responses do not mean session management is contradictory:

- If `GET /me` with old ID A redirects to login/`401`: that signals the old ID has no `Authentication`.
- If `POST /profile` with ID B + wrong token returns `403`: that is a CSRF failure, even though ID B is authenticated.
- If `GET /admin` with B has `Authentication` but lacks authority and gets `403`: that is authorization denied.

Test all three paths separately. Never disable CSRF or authorization just to make a "cookie rotation test" look simpler.

## 17. Hands-on exercises and self-check

**Hands-on exercises in order:**

1. Create a WebFlux app with form login, `GET /csrf`, `GET /me`, and test user `alice`. Keep default context repository and CSRF configurations.
2. Write `StepVerifier` tests for `WebSession.changeSessionId()`: rotates ID A to B while keeping `cartId`; after `invalidate()`, attributes are cleared.
3. Write tests for `WebSessionServerSecurityContextRepository.save/load`: saving `Authentication` rotates the ID; a new exchange using the same `MockWebSession` loads it back.
4. Exercise `WebSessionServerCsrfTokenRepository.saveToken(...)` and note that the ID can rotate even when issuing a token; distinguish this from login success.
5. Use `WebTestClient`: `GET /csrf` to obtain cookie A and token → `POST /login` → cookie B → `GET /me` with B succeeds, while old A is unauthenticated.
6. Add logout (with and without `WebSessionServerLogoutHandler`), session timeout, two tabs, and Spring Session/Redis; verify no authenticated state persists outside policy.
7. Verify `Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain`, and behavior behind an HTTPS reverse proxy. Ensure CSRF tokens in request body/headers are sent properly.

**Self-assessment questions:**

1. Why does merely calling `exchange.getSession()` not guarantee the browser receives a cookie?
2. Why does `changeSessionId()` return `Mono<Void>`, and what bugs occur if you call `subscribe()` manually or discard the publisher?
3. Why does `WebSession.changeSessionId()` differ from `WebSession.invalidate()`?
4. Why can Spring Security WebFlux rotate the ID during `WebSessionServerSecurityContextRepository.save(...)`, and why shouldn't you conclude "cookie changed = login"?
5. If both `GET /csrf` and `POST /login` can affect the ID, at what moment should cookie A be captured?
6. Why do different IDs A and B **still fail to prove** session fixation protection if the store still lets A read `Authentication`?
7. Why can't `HttpSecurity.sessionManagement().sessionFixation()` from Servlet be copied over to Reactive?

## 18. Summary

- **`WebSession` is Spring WebFlux's Reactive session abstraction**; `ServerWebExchange.getSession()` returns `Mono<WebSession>`, and sessions are only persisted/cookie-issued per the start/attributes/save lifecycle.
- **`WebSession.changeSessionId()` returns `Mono<Void>`**, generating a new identifier for the **same session** and updating storage. Compose it into the reactive pipeline; never `block()` or manually `subscribe()`.
- **Saving `SecurityContext` with `WebSessionServerSecurityContextRepository` rotates the session ID** to mitigate fixation, especially in default form login.
- **Saving a CSRF token via `WebSessionServerCsrfTokenRepository` can also rotate the ID**; observing an ID change alone is not independent proof that login occurred.
- **Invalidation/timeout differs from rotation**: invalidation deletes the session, whereas rotating the ID preserves attributes. Default WebFlux logout clears context/CSRF; configure appropriately if you want full session invalidation.
- **Real protection must be tested via cookies A/B and the session store**: B carries the newly authenticated user's privileges, while A must not.
- **Do not neglect the remaining defense layers** in `SPRING_SECURITY_HTTP_PROTECTION`: CSRF, CORS, CSP, HTTPS/HSTS, security headers, cookie flags, and authorization work together to protect sessions.

## Official references

- [Spring Framework — WebSession API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/server/WebSession.html)
- [Spring Framework — DefaultWebSessionManager API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/server/session/DefaultWebSessionManager.html)
- [Spring Framework — WebSessionIdResolver API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/server/session/WebSessionIdResolver.html)
- [Spring Framework — CookieWebSessionIdResolver API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/server/session/CookieWebSessionIdResolver.html)
- [Spring Framework — MockWebSession API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/mock/web/server/MockWebSession.html)
- [Spring Framework — MockServerWebExchange.Builder API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/mock/web/server/MockServerWebExchange.Builder.html)
- [Spring Security — WebSessionServerSecurityContextRepository API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/context/WebSessionServerSecurityContextRepository.html)
- [Spring Security — WebSessionServerCsrfTokenRepository API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/WebSessionServerCsrfTokenRepository.html)
- [Spring Security — ServerSecurityContextRepository API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/context/ServerSecurityContextRepository.html)
- [Spring Security — WebFlux Security Configuration](https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html)
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Security — Reactive Logout](https://docs.spring.io/spring-security/reference/reactive/authentication/logout.html)
- [Spring Security — WebSessionServerLogoutHandler API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/authentication/logout/WebSessionServerLogoutHandler.html)
- [Spring Security — Reactive Web Test Authentication](https://docs.spring.io/spring-security/reference/reactive/test/web/authentication.html)
- [Spring Session — WebFlux Custom Cookie](https://docs.spring.io/spring-session/reference/guides/boot-webflux-custom-cookie.html)
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP — Testing for Session Fixation](https://wstg.owasp.org/latest/10-Session_Management/03-Session_Fixation/)
