# ServerCsrfTokenRepository and Non-Blocking Operations

> **Chapter:** Reactive CSRF  
> **Goal:** Understand Spring Security WebFlux's CSRF token storage contract, use `Mono` publishers properly, and design a generate–save–load–delete token flow without blocking the request processing thread.

In the `SPRING_SECURITY_HTTP_PROTECTION` module, we protect HTTP and browsers through multiple coordinating mechanisms: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection. The CSRF section for WebFlux has a distinct aspect to grasp: **the token storage source also participates in the Reactive pipeline**. This article focuses on `ServerCsrfTokenRepository` and how to compose non-blocking operations to protect WebFlux applications, test attack scenarios, and diagnose issues when tokens, cookies, and sessions fall out of sync.

## 1. What Role Does the Repository Play in CSRF Protection?

When a browser logs in using cookies/sessions, cookies can automatically travel with HTTP requests to the same website. Therefore, a state-changing `POST` must prove that the client holds a **CSRF token** issued by the legitimate application, rather than relying solely on the login cookie.

In WebFlux, `CsrfWebFilter` decides whether a request must undergo CSRF verification and compares the client-submitted token with the expected token. **`ServerCsrfTokenRepository` is responsible for the lifecycle of the *expected token***: creating new ones, where to store them, and how to retrieve them. The repository does **not** read client headers or return `403` itself; that belongs to the filter and request handler.

An example lifecycle:

1. The user opens a page with a profile update form. The application needs a token to render the form.
2. The repository looks up the token in `WebSession`. If none exists yet, a token is generated and saved.
3. The page sends the token in the `_csrf` hidden field or an appropriate header when the user clicks Save.
4. `CsrfWebFilter` retrieves the expected token from the repository and verifies the client-submitted token. If missing or invalid, it blocks the request before calling the controller.
5. When the token is revoked, the repository must delete it; the next issuance will use a new token.

Do not confuse `ServerCsrfTokenRepository` (Reactive, takes `ServerWebExchange`, returns `Mono`) with Servlet's `CsrfTokenRepository` (takes `HttpServletRequest`/`HttpServletResponse`, synchronous API).

## 2. The Three Methods of `ServerCsrfTokenRepository`

The core contract of `org.springframework.security.web.server.csrf.ServerCsrfTokenRepository`:

```java
public interface ServerCsrfTokenRepository {

    Mono<CsrfToken> generateToken(ServerWebExchange exchange);

    Mono<Void> saveToken(ServerWebExchange exchange, CsrfToken token);

    Mono<CsrfToken> loadToken(ServerWebExchange exchange);
}
```

In `saveToken`, the `token` parameter **can be `null`** to request deleting the token. The abbreviated declaration above shows only the primary signatures for readability; exact nullable annotations depend on the library version.

| Method | Meaning | Reactive Signal to Understand |
| --- | --- | --- |
| `generateToken(exchange)` | Creates a new `CsrfToken`, including header name, form parameter name, and token value. | `Mono<CsrfToken>` emits the token when subscribed; **not necessarily saved yet**. |
| `saveToken(exchange, token)` | Writes the token to the chosen storage mechanism. `token == null` means delete. | `Mono<Void>` completes when the save/delete operation finishes; must be **composed** into the pipeline. |
| `loadToken(exchange)` | Reads the expected token associated with the current exchange/session. | `Mono<CsrfToken>` if found; `Mono.empty()` when absent; storage errors must emit `onError`. |

`CsrfToken` has commonly used getters: `getToken()`, `getHeaderName()`, and `getParameterName()`. The token value must be generated with sufficient randomness and kept secret from other users/sessions. `generateToken()` **is not equivalent to** `loadToken()`: if the application generates a token without saving it, subsequent requests cannot verify against that token.

### `Mono.empty()` Differs from `null` and from Errors

- When `loadToken()` finds no value, it completes with no elements (`Mono.empty()`); it must not emit `null` via `Mono.just(null)`.
- I/O failures such as a disconnected Redis instance must become `Mono.error(...)` so the infrastructure recognizes the failure. Do not swallow errors and treat them as `Mono.empty()`, as that can unintentionally create a new token or hide operational failures.
- `saveToken()` returns `Mono<Void>`, so on a successful save we wait for a **completion** signal, not a value element.

## 3. What Does "Non-Blocking" Mean in WebFlux?

**Non-blocking** describes how work executes on Reactor/Netty threads. In a proper pipeline, when waiting on I/O, the program yields the thread back to the system and resumes when the result arrives. It **does not mean** skipping the rejection of invalid CSRF requests.

A statement returning `Mono` usually only **describes the work**:

```java
Mono<CsrfToken> mono = repository.loadToken(exchange);
// Cannot infer here that loading has finished.
```

Spring WebFlux and `CsrfWebFilter` will subscribe to the pipeline at the right place. When **writing custom Reactive components**, compose operators rather than executing manually:

| Approach | Assessment | Reason |
| --- | --- | --- |
| `repo.saveToken(exchange, token).thenReturn(token)` | Correct | Emits the token only after saving completes. |
| `repo.loadToken(exchange).switchIfEmpty(...)` | Correct | Branches when no token exists yet. |
| `repo.saveToken(exchange, token).subscribe()` inside a handler | Wrong in normal cases | Detaches the write from the request; results/exceptions may be ignored and the request proceeds before saving finishes. |
| `repo.loadToken(exchange).block()` on the event loop | Wrong | Blocks the Reactive processing thread, risking starvation or errors when blocking on a non-blocking scheduler. |
| `repo.saveToken(exchange, token); return Mono.just(token);` | Wrong | Drops the publisher; the save operation may never execute. |
| Calling **synchronous** Redis/JDBC inside `Mono.fromCallable()` | Not truly non-blocking | Wrapping a call in `Mono` does not make synchronous I/O asynchronous. Prefer Reactive clients, or isolate legacy work on an appropriate scheduler. |

### Composing the Right Order: Load → (Generate → Save) → Return Token

The example below illustrates operator semantics. Spring Security already handles token generation and saving in its filter; **you do not need to call this manually on every production request**.

```java
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.security.web.server.csrf.ServerCsrfTokenRepository;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

final class CsrfTokenFlow {
    private final ServerCsrfTokenRepository repository;

    CsrfTokenFlow(ServerCsrfTokenRepository repository) {
        this.repository = repository;
    }

    Mono<CsrfToken> loadOrCreate(ServerWebExchange exchange) {
        return repository.loadToken(exchange)
            .switchIfEmpty(Mono.defer(() ->
                repository.generateToken(exchange)
                    .flatMap(newToken ->
                        repository.saveToken(exchange, newToken)
                            .thenReturn(newToken))
            ));
    }
}
```

When a token already exists, `switchIfEmpty` does not run the generation branch. If no token exists, `Mono.defer` constructs the generate/save branch **only when requested**. `flatMap` awaits the asynchronous `saveToken` operation; `thenReturn` returns the token only when saving succeeds. If saving fails, the pipeline emits an error instead of returning an unsaved token.

**Note on multiple subscriptions:** A `Mono` may re-execute its work for each subscriber. If you pass a custom generate/save pipeline to multiple places within the **same request**, consider using `.cache()` on the request-scoped publisher or relying on Spring Security's built-in token management. Never use a global cache for tokens bound to different user sessions.

```mermaid
flowchart TD
    A["Subscriber requests token"] --> B["loadToken(exchange)"]
    B --> C{"Does Mono have CsrfToken?"}
    C -- "Yes" --> D["Return existing token"]
    C -- "No: Mono.empty()" --> E["generateToken(exchange)"]
    E --> F["saveToken(exchange, newToken)"]
    F --> G{"Save completed?"}
    G -- "Success" --> H["thenReturn(newToken)"]
    G -- "Failure" --> I["Emit onError, do not return token"]
```

## 4. Choosing a Built-in Repository

Spring Security WebFlux provides two common implementations:

| Criterion | `WebSessionServerCsrfTokenRepository` | `CookieServerCsrfTokenRepository` |
| --- | --- | --- |
| Expected token storage | Attribute in application-side `WebSession`. | `XSRF-TOKEN` cookie in the browser. |
| Used by default | **Yes**. | No, must be explicitly configured. |
| Default header name | `X-CSRF-TOKEN` | `X-XSRF-TOKEN` |
| Default form parameter name | `_csrf` | `_csrf` |
| Strengths | Token is tied to the session, less need to expose stored tokens to JavaScript. | Integrates with some SPAs that read cookies and send headers. |
| Things to watch out for | Maintain consistent cookie/session across requests; session expiration/change invalidates old tokens. | Cookie, header, masking configuration, and domain trust policy; cookies do not automatically become headers. |

### Configuring the Default Repository

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.csrf.WebSessionServerCsrfTokenRepository;

@Configuration
@EnableWebFluxSecurity
class SecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/csrf").permitAll()
                .anyExchange().authenticated())
            .csrf(csrf -> csrf
                .csrfTokenRepository(new WebSessionServerCsrfTokenRepository()))
            .build();
    }
}
```

This is a **Reactive** configuration (`ServerHttpSecurity`/`SecurityWebFilterChain`). The `csrfTokenRepository(...)` line simply states the default repository explicitly; typical applications do not need to reconfigure it. If the application needs form login, add the appropriate authentication configuration. `permitAll()` on the token-issuing endpoint **does not disable** CSRF verification on unsafe requests.

### Cookie Repository When the Frontend Needs the Token

```java
import org.springframework.security.web.server.csrf.CookieServerCsrfTokenRepository;

// Replace the .csrf(...) block in SecurityWebFilterChain with:
.csrf(csrf -> csrf
    .csrfTokenRepository(CookieServerCsrfTokenRepository.withHttpOnlyFalse())
)
```

`withHttpOnlyFalse()` allows JavaScript to read the cookie. This is an intentional relaxation; if JavaScript does not need to read the cookie, prefer a configuration that keeps `HttpOnly`. Use HTTPS and consider `Secure`, `SameSite`, `Path`, and `Domain` so you do not accidentally widen the cookie's trust scope.

**Compatibility with the request handler:** Since Spring Security 6, `XorServerCsrfTokenRequestAttributeHandler` exposes masked tokens by default to reduce BREACH risk. A **raw** token read directly from a cookie may not be interpreted by the default XOR handler the same way as a masked token from a form/view. If the frontend sends a token read from a cookie, the request handler configuration must match that strategy; if keeping XOR, fetch the masked token from a view or token endpoint. Do not disable masking merely to silence `403` errors without evaluating the impact.

## 5. When Do You Need a Custom Repository?

Only write a custom `ServerCsrfTokenRepository` when storage or token lifecycle has special requirements: for example, a Reactive system storing data in Redis, enforcing custom revocation rules, or auditing access across a multi-node infrastructure.

The snippet below illustrates integrating **Spring Data Redis Reactive** (`spring-data-redis` dependency with `ReactiveStringRedisTemplate` configured). The example demonstrates *non-blocking composition* and is not a complete production solution for every session model.

```java
import java.time.Duration;
import java.util.UUID;
import org.springframework.data.redis.core.ReactiveStringRedisTemplate;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.security.web.server.csrf.DefaultCsrfToken;
import org.springframework.security.web.server.csrf.ServerCsrfTokenRepository;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

public final class RedisServerCsrfTokenRepository
        implements ServerCsrfTokenRepository {

    private static final String HEADER = "X-CSRF-TOKEN";
    private static final String PARAMETER = "_csrf";
    private static final Duration TTL = Duration.ofMinutes(30);

    private final ReactiveStringRedisTemplate redis;

    public RedisServerCsrfTokenRepository(ReactiveStringRedisTemplate redis) {
        this.redis = redis;
    }

    private Mono<String> key(ServerWebExchange exchange) {
        // Bind the token to the session; do not use a system-wide shared key.
        return exchange.getSession()
            .map(session -> "csrf:session:" + session.getId());
    }

    @Override
    public Mono<CsrfToken> generateToken(ServerWebExchange exchange) {
        return Mono.fromSupplier(() -> new DefaultCsrfToken(
            HEADER, PARAMETER, UUID.randomUUID().toString()
        ));
    }

    @Override
    public Mono<Void> saveToken(ServerWebExchange exchange, CsrfToken token) {
        return key(exchange)
            .flatMap(key -> token == null
                ? redis.delete(key).then()
                : redis.opsForValue().set(key, token.getToken(), TTL).then()
            )
            .then();
    }

    @Override
    public Mono<CsrfToken> loadToken(ServerWebExchange exchange) {
        return key(exchange)
            .flatMap(key -> redis.opsForValue().get(key))
            .map(value -> new DefaultCsrfToken(HEADER, PARAMETER, value));
    }
}
```

**Key takeaways in this example:** `redis.opsForValue().get/set` and `redis.delete` return asynchronous publishers. `flatMap` awaits their completion; `.then()` converts the result to `Mono<Void>` as required by the contract. There is no `block()`, manual `subscribe()`, or synchronous I/O on the event loop. Generating a UUID is short work inside `Mono.fromSupplier`.

**Items to finalize before production:**

- Align the Redis `TTL` with the session lifetime; define how keys are cleaned up on session termination, session ID change, or logout. If the TTL expires before the session, the token must be reissued.
- Handle concurrent requests within the same session when no token exists yet: a load-then-generate-then-save sequence can race, causing two responses to return different tokens than the stored expected value. You need a per-session single-creation strategy or an appropriate atomic mechanism.
- Account for session ID changes upon login; a token bound to the old key will no longer match. Verify token rotation behavior against the application's security policy.
- Protect Redis with TLS and access controls, never log raw tokens or session IDs, and never share one token across multiple users.
- Register only **one** consistent repository across the filter and token consumers; if a service generates by session while the filter loads from a cookie, verification will fail.

When there are no special requirements, `WebSessionServerCsrfTokenRepository` is the lower-risk choice. If you need to distribute sessions across multiple nodes, use an appropriate Reactive session store while keeping the default repository instead of rolling a custom token mechanism.

## 6. Providing the Token to the UI Without Accessing the Repository Directly

The repository holds the **stored token**. Spring Security also uses `ServerCsrfTokenRequestHandler` to expose the token to the UI, including the masking layer in versions with default BREACH protection. Therefore, an endpoint exposing the token should retrieve `Mono<CsrfToken>` from `ServerWebExchange` rather than calling `repository.loadToken()` directly and returning the raw token.

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
class CsrfEndpoint {

    record CsrfResponse(String headerName, String parameterName, String token) {}

    @GetMapping("/csrf")
    Mono<ResponseEntity<CsrfResponse>> csrf(ServerWebExchange exchange) {
        Mono<CsrfToken> publisher =
            exchange.getAttribute(CsrfToken.class.getName());

        if (publisher == null) {
            return Mono.error(
                new IllegalStateException("CsrfWebFilter is not present in the chain"));
        }

        return publisher.map(token -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new CsrfResponse(
                token.getHeaderName(),
                token.getParameterName(),
                token.getToken()
            )));
    }
}
```

The `GET /csrf` endpoint must only be accessible within a trusted scope (typically same-origin); CORS configuration must never allow untrusted origins to read the token. When the client sends a `POST`, it must use the **same session/cookie** and place the exact token returned by the handler into the returned header name. `Cache-Control: no-store` helps prevent intermediate caching of the token. Do not log the full JSON response of this endpoint.

Same-origin JavaScript example:

```javascript
const csrf = await fetch("/csrf", {
  credentials: "same-origin"
}).then(response => response.json());

await fetch("/profile", {
  method: "POST",
  credentials: "same-origin",
  headers: {
    "Content-Type": "application/json",
    [csrf.headerName]: csrf.token
  },
  body: JSON.stringify({ displayName: "Lan" })
});
```

## 7. Testing the Repository Contract with Reactor Test

With `reactor-test` and `spring-test` dependencies, `StepVerifier` helps verify signal ordering and token state. The example uses the default implementation to test the lifecycle without spinning up Redis:

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.security.web.server.csrf.WebSessionServerCsrfTokenRepository;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ServerCsrfTokenRepositoryTest {

    private final WebSessionServerCsrfTokenRepository repository =
        new WebSessionServerCsrfTokenRepository();

    @Test
    void generatedTokenCanBeSavedAndLoaded() {
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("/profile"));

        Mono<Boolean> roundTrip = repository.generateToken(exchange)
            .flatMap(created ->
                repository.saveToken(exchange, created)
                    .then(repository.loadToken(exchange))
                    .map(loaded ->
                        created.getToken().equals(loaded.getToken())));

        StepVerifier.create(roundTrip)
            .expectNext(true)
            .verifyComplete();
    }

    @Test
    void missingAndDeletedTokenAreEmpty() {
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("/profile"));

        StepVerifier.create(repository.loadToken(exchange))
            .verifyComplete(); // Nothing saved yet -> Mono.empty().

        Mono<Boolean> afterDelete = repository.generateToken(exchange)
            .flatMap(token -> repository.saveToken(exchange, token))
            .then(repository.saveToken(exchange, null))
            .then(repository.loadToken(exchange).hasElement());

        StepVerifier.create(afterDelete)
            .expectNext(false)
            .verifyComplete();
    }
}
```

The two tests above verify that **the save completes before loading**, a missing token is represented by an empty publisher, and `saveToken(exchange, null)` actually deletes the token. For a custom Redis repository, add tests for connection failures (ensuring errors are not silently turned into `Mono.empty()`), TTL expiration, two isolated sessions, and two concurrent requests in the same session.

To verify real HTTP protection, add `WebTestClient` tests at the `SecurityWebFilterChain` layer: `POST` without a token returns `403`; `POST` with `csrf()` from `spring-security-test` passes through the filter; a token from another session must be rejected. **Passing repository unit tests alone does not prove the entire CSRF configuration is correct**.

## 8. Common Error Diagnosis Table

| Symptom | Possible Cause | How to Check and Fix |
| --- | --- | --- |
| Client receives token, then POST still returns `403` | Token was generated but not saved, or POST uses a different session | Check whether the pipeline has `thenReturn` after `saveToken`; inspect cookies/sessions on both requests. |
| Only the first request after login fails | Old token was revoked, or lazy token has not been re-issued | Fetch a new token after session/auth changes; do not send a stale cached token. |
| Repository returns a random token on every `GET` | Conditional bug in `loadToken` or generating new tokens without checking existing ones | Distinguish `Mono.empty()` from an existing token; save and reuse tokens following the lifecycle. |
| Intermittent failures when two tabs open the form simultaneously | Two tokens generated concurrently, overwriting the active token | Test concurrency; synchronize token creation at the storage layer. |
| Application stalls under load | Calling synchronous Redis/JDBC clients or `block()` in the pipeline | Use Reactive drivers and `flatMap`/`then` operators; inspect threads and tracing. |
| `saveToken` is called but no token appears | `Mono` was never subscribed to, or errors were detached from the request | Return the composed publisher to the framework; avoid manual `subscribe()` calls. |
| `XSRF-TOKEN` cookie exists but request still returns `403` | Cookie does not automatically populate header; raw token mismatches XOR strategy | Inspect request headers and how `ServerCsrfTokenRequestHandler` resolves the token. |
| Different nodes behave inconsistently | Token/session stored locally, or nodes have mismatched repository configs | Use a shared distributed/Reactive session store and consistent repository configuration. |

### Key Takeaways

1. **`ServerCsrfTokenRepository` manages the expected token**, while `CsrfWebFilter` and the request handler verify HTTP requests.
2. `generateToken` creates; `saveToken` stores or deletes; `loadToken` loads. `Mono.empty()` means no token exists yet, not that verification succeeded.
3. **Compose pipelines** with `flatMap`, `switchIfEmpty`, `then`, and `thenReturn` to process sequentially without blocking the event loop.
4. Tokens used in the browser must be compatible with cookies/sessions and the handler's masking mechanism.
5. For custom repositories, also account for TTL, session rotation, concurrent requests, secure storage, and end-to-end flow testing.

## Official References

- [Spring Security — CSRF for WebFlux](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [API — ServerCsrfTokenRepository](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/ServerCsrfTokenRepository.html)
- [API — WebSessionServerCsrfTokenRepository](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/WebSessionServerCsrfTokenRepository.html)
- [API — CookieServerCsrfTokenRepository](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/CookieServerCsrfTokenRepository.html)
- [Project Reactor — Mono](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Mono.html)
