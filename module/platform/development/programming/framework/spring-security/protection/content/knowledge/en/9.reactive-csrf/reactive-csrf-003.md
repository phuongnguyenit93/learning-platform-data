# WebSessionServerCsrfTokenRepository

> **Chapter:** Reactive CSRF  
> **Context:** Spring Security for **Spring WebFlux**; the main APIs in this article belong to the `org.springframework.security.web.server.csrf` package.

In the `SPRING_SECURITY_HTTP_PROTECTION` module, learners apply HTTP and browser defense layers, including CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection. In WebFlux, `WebSessionServerCsrfTokenRepository` is the default component that helps applications store the **expected CSRF token** in `WebSession` so `CsrfWebFilter` can verify requests that may modify data. This lesson dives into how the repository works, its API and configuration, session lifecycle, Reactive testing, and deployment troubleshooting.

## 1. Why Store the CSRF Token in WebSession?

Suppose Lan's browser is logged into `https://shop.example` with a session cookie. A malicious page might try to submit a request `POST https://shop.example/account/email`. Because the browser automatically sends cookies to `shop.example`, a server relying solely on the login cookie could mistake this for an intentional action by Lan.

CSRF protection requires an additional token that the legitimate UI obtains from the server and **explicitly** sends in a header or form field. Under the session-backed model:

- **Server side:** Stores the expected CSRF token as an attribute of the `WebSession` belonging to the user/browser.
- **Browser side:** Typically carries only the **session-identifying** cookie, while the token for forms/headers is embedded in HTML or returned via a same-origin endpoint. An automatically sent session cookie alone is not enough to pass CSRF verification.
- **When sending a POST:** `CsrfWebFilter` retrieves the expected token from the repository and checks the client-submitted token. A missing or mismatched token results in `403 Forbidden` before the controller executes.

CSRF complements authentication, authorization, and session protection. It does not replace SameSite cookies, HTTPS, CORS, or XSS prevention: if XSS exists, malicious scripts on the same origin can typically read valid tokens.

### Distinguishing Servlet and Reactive

| Aspect | Spring MVC/Servlet | Spring WebFlux/Reactive |
| --- | --- | --- |
| Session store | `HttpSession` | `WebSession` |
| Session repository | `HttpSessionCsrfTokenRepository` | **`WebSessionServerCsrfTokenRepository`** |
| Verification filter | `CsrfFilter` | `CsrfWebFilter` |
| Configuration object | `HttpSecurity` | `ServerHttpSecurity` |
| Load/save token | Synchronous API with Servlet request/response | `Mono<CsrfToken>` / `Mono<Void>` with `ServerWebExchange` |

Do not use `HttpSessionCsrfTokenRepository` in a WebFlux `SecurityWebFilterChain`; the two stacks have different request and session types.

## 2. The Default Repository and Three Reactive Methods

Spring Security WebFlux enables CSRF by default and uses `WebSessionServerCsrfTokenRepository` as the expected-token store when you do not select another repository. This class implements `ServerCsrfTokenRepository`:

```java
// Abbreviated contract for understanding, not code you need to redefine.
public interface ServerCsrfTokenRepository {
    Mono<CsrfToken> generateToken(ServerWebExchange exchange);
    Mono<Void> saveToken(ServerWebExchange exchange, CsrfToken token);
    Mono<CsrfToken> loadToken(ServerWebExchange exchange);
}
```

| Method | Function | Notes on `Mono` |
| --- | --- | --- |
| `generateToken(exchange)` | Generates a new `CsrfToken`, containing header name, parameter name, and token value. | **Generating does not mean saving**; it only takes effect in the pipeline when subscribed. |
| `saveToken(exchange, token)` | Stores the token in a `WebSession` attribute. | Returns `Mono<Void>`; must await completion before relying on the token in a later step. |
| `loadToken(exchange)` | Retrieves the saved token from `WebSession`. | If absent, returns `Mono.empty()`; not Java `null`. |
| `saveToken(exchange, null)` | Deletes the saved token. | Does not invalidate the entire session; only requests removing the repository's CSRF attribute. |

In the default implementation, the repository stores the **`CsrfToken` object** in `WebSession`'s attribute map under a dedicated key. `loadToken` looks up that key. By default, the token is generated as a random UUID string; the application does not need to and should not hardcode a fixed token.

**Default names** of the token:

| Property | Default Value |
| --- | --- |
| Form field name | `_csrf` |
| Client header name | `X-CSRF-TOKEN` |
| Session attribute key | Internal key of `WebSessionServerCsrfTokenRepository`, based on the class name and `.CSRF_TOKEN` suffix |

The key stored **in the session** differs from the form field name and HTTP header name. Changing the session attribute name does not automatically change the header name; changing the header name does not change how the session is identified.

## 3. Timeline: From Form GET to Valid POST

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as CsrfWebFilter
    participant R as WebSessionServerCsrfTokenRepository
    participant S as WebSession
    participant H as Handler / Controller

    B->>F: GET /profile/edit
    F-->>H: Publish Mono<CsrfToken> in exchange
    H->>R: Subscribe to token to render form
    R->>S: loadToken(exchange)
    alt No token yet
        R->>R: generateToken(exchange)
        R->>S: saveToken(exchange, token)
    end
    S-->>H: Expected CSRF token
    H-->>B: HTML containing _csrf and session cookie
    B->>F: POST /profile (cookie + _csrf)
    F->>R: loadToken(exchange)
    R->>S: Read expected token
    S-->>F: Saved token
    F->>F: Resolve and match submitted token
    alt Token valid
        F->>H: Allow request to continue
        H-->>B: Operation result
    else Missing or invalid token
        F-->>B: 403 Forbidden
    end
```

### 3.1. GET Does Not Necessarily Trigger Token Generation

`CsrfWebFilter` publishes a `Mono<CsrfToken>` for components that need to display the token. The `Mono` can be loaded **lazily**: if a GET returns static content and nothing consumes the token, there is no need to create a new session token just because CSRF protection is enabled. When a view or token endpoint subscribes to the publisher, the repository executes the load–generate–save path if needed. This reduces unnecessary session work.

`WebSession` also has a notable property: **obtaining the session object does not mean the session has started**. In Spring Framework, a session may start when an attribute is added or `start()` is called. Therefore, calling `exchange.getSession()` alone does not guarantee a session cookie has been issued to the browser; writing the token into the session is an action that can trigger starting the session.

### 3.2. POST Must Preserve the Same Session

Once the token is issued, the client must retain the session cookie returned by the server and include the **current token** in the `_csrf` field or `X-CSRF-TOKEN` header when sending a state-changing request. If the POST does not send the matching session cookie, the repository may load a token from a different session or find no token; sending the exact token string from an old session is also invalid.

With the default CSRF matcher, safe methods such as `GET`, `HEAD`, `OPTIONS`, and `TRACE` are normally exempt from token checks. Methods such as `POST`, `PUT`, `PATCH`, and `DELETE` require a valid token. GET endpoints must never have data-modifying side effects.

### 3.3. Stored Session Value vs. UI-Exposed Value

Since Spring Security 6, the default request handler `XorServerCsrfTokenRequestAttributeHandler` adds an **XOR masking** layer to mitigate BREACH risk. Consequently:

- **Token stored in `WebSession`:** the expected token value managed by the repository.
- **Token exposed in form/endpoint:** may be a *masked* string, different from the raw string in the session.
- **Token sent back in request:** resolved and unmasked (if applicable) by the request handler before comparing against the expected token.

Therefore, do not call `repository.loadToken()` directly and display the raw token if the application uses the XOR handler. Use the publisher that `CsrfWebFilter` places in `ServerWebExchange` to render forms or return tokens to the client. Do not assume that "the displayed token changes on every GET" means the repository is generating a new token each time: the value may only be changing in the **masking layer**.

## 4. Configuring `WebSessionServerCsrfTokenRepository`

### 4.1. Using the Default

Example WebFlux application with form login and an endpoint to read the CSRF token:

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
                .pathMatchers("/assets/**", "/csrf").permitAll()
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .build();
    }
}
```

`csrf(Customizer.withDefaults())` merely clarifies configuration intent: CSRF is already **enabled by default**. Spring Security will use `WebSessionServerCsrfTokenRepository` if no other implementation is selected. `permitAll()` on `GET /csrf` allows the client to fetch a token before logging in, but **does not bypass** CSRF for `POST` requests.

### 4.2. Customizing Header, Form Parameter, and Session Attribute Names

In a system integrating with a legacy frontend, you may need to change the default names. The repository provides three setters: `setHeaderName`, `setParameterName`, and `setSessionAttributeName`.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.csrf.WebSessionServerCsrfTokenRepository;

@EnableWebFluxSecurity
class CustomCsrfNamesConfig {
    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        WebSessionServerCsrfTokenRepository repository =
            new WebSessionServerCsrfTokenRepository();

        repository.setHeaderName("X-APP-CSRF");
        repository.setParameterName("_app_csrf");
        repository.setSessionAttributeName("app.security.csrf");

        return http
            .authorizeExchange(exchanges -> exchanges
                .anyExchange().authenticated())
            .csrf(csrf -> csrf.csrfTokenRepository(repository))
            .build();
    }
}
```

This is **an alternative configuration** to the default example above; do not declare both `SecurityWebFilterChain` beans unless intentionally designing multiple chains. The setters must be called during configuration setup, not changed dynamically between requests.

When renaming:

1. Forms must send the hidden input `_app_csrf` and JavaScript must send the header `X-APP-CSRF`. Using `CsrfToken.getParameterName()` / `getHeaderName()` prevents views from hardcoding names.
2. Every instance/node serving the same application must agree on the attribute name `app.security.csrf`; if they differ, one node will not find the token saved by another.
3. Old tokens saved under the previous session attribute name will not be found after changing the key. When rolling out the new configuration, plan for refreshing forms/tokens and handling active sessions.
4. When using the default configuration, you do not need to change names just because the frontend wants to use a header. You can keep `X-CSRF-TOKEN` to reduce complexity.

### 4.3. Returning the Token Properly to the Browser

Example endpoint returning the token after passing through the request handler, compatible with the default configuration and lazy loading:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
class CsrfTokenEndpoint {
    record TokenView(String headerName, String parameterName, String token) {}

    @GetMapping("/csrf")
    Mono<ResponseEntity<TokenView>> csrf(ServerWebExchange exchange) {
        Mono<CsrfToken> csrfToken =
            exchange.getAttribute(CsrfToken.class.getName());

        if (csrfToken == null) {
            return Mono.error(new IllegalStateException("CSRF filter has not been applied"));
        }

        return csrfToken.map(value -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new TokenView(
                value.getHeaderName(),
                value.getParameterName(),
                value.getToken())));
    }
}
```

`Mono.map(...)` ensures the token is computed when the framework subscribes to the publisher returned by the controller. Ensure the endpoint can only be read from trusted origins; do not allow arbitrary websites to read the token via overly permissive CORS rules. Avoid logging tokens in access logs or telemetry. For HTML forms, you can pass the token via model/view and render the hidden field using the parameter name returned by `CsrfToken`.

Same-origin JavaScript client:

```javascript
const response = await fetch("/csrf", {
  credentials: "same-origin",
  cache: "no-store"
});
if (!response.ok) throw new Error("Failed to fetch CSRF token");
const csrf = await response.json();

const result = await fetch("/profile", {
  method: "POST",
  credentials: "same-origin",
  headers: {
    [csrf.headerName]: csrf.token,
    "Content-Type": "application/json"
  },
  body: JSON.stringify({ displayName: "Lan" })
});
if (!result.ok) throw new Error("Update failed");
```

The `GET /csrf` and `POST /profile` requests must share the same valid session cookie. If the application changes authentication mechanisms, domains, or session stores, re-verify this flow.

## 5. Session Lifecycle: Expiration, Token Deletion, and Multiple Nodes

### 5.1. When a Session Expires or Is Invalidated

A token in `WebSession` is tied to the session lifecycle. When the session expires, is invalidated, or the session store becomes inaccessible, the previously saved token is no longer found in the new request context. Submitting a token from a stale form at that point can cause `POST` to return `403`. The client must reload the form page or fetch a fresh token via `GET /csrf`.

Note: **deleting the CSRF token is not equivalent to logging out or clearing authentication**. `saveToken(exchange, null)` only removes the repository's CSRF value. When logging out, use Spring Security's official logout mechanism and ensure the session and security context are handled properly.

### 5.2. When the Session ID Changes

`WebSession` provides `changeSessionId()` to rotate the ID while preserving the session. Some implementations/versions of `WebSessionServerCsrfTokenRepository` also trigger a session ID change within the `saveToken` pipeline. This is an implementation detail that can vary by version; applications should not assume the session ID remains unchanged across CSRF token issuance or deletion. Always use the latest session cookie from the response and test against the actual Spring Security version deployed.

### 5.3. Running Multiple Server Instances

By default, the repository stores the token in `WebSession`, while **where `WebSession` is actually stored** is determined by `WebSessionManager` and `WebSessionStore`. In a single-node deployment, an in-memory session may suffice for learning or development. With multiple instances behind a load balancer, you must ensure requests in the same session access the same state, for instance by using Spring Session with Reactive support backed by an appropriate distributed store.

`WebSessionServerCsrfTokenRepository` can remain unchanged when the system switches session stores; you generally do not need a custom CSRF repository solely to distribute sessions. Conversely, if each node stores sessions locally and requests bounce between nodes, intermittent CSRF `403` errors will occur.

### 5.4. Two Concurrent Requests Before a Token Exists

If a browser opens multiple tabs or fires multiple initial requests on the same session before a token exists, watch out for the race condition where both **load nothing → each generates a token → one overwrites the other**. The actual outcome depends on the session store and framework coordination. This is one reason to test concurrent request paths, especially with lazily loaded/generated tokens over a distributed infrastructure. Do not assume a single-request test proves correctness under concurrency.

### 5.5. Protecting the Session Also Protects CSRF

- Use HTTPS and configure session cookies with appropriate `Secure`, `HttpOnly`, and `SameSite` attributes; check `Path` and `Domain` when routing through a reverse proxy.
- Never put **session IDs** or raw tokens in URLs, logs, analytics, or error messages.
- For responses containing tokens, avoid shared caching; prefer `Cache-Control: no-store` on token-issuing endpoints.
- Protect the application against XSS: malicious JavaScript running on the same origin can read tokens rendered in pages or responses.
- Diagnose CSRF separately from CORS: an `OPTIONS` preflight request may be blocked by CORS before the actual `POST` request ever runs.

## 6. Unit Testing the Repository with Reactor `StepVerifier`

Testing the repository contract is a good way to verify that tokens are genuinely persisted in the session rather than merely generated per request. With `spring-test`, `spring-security-web`, and `reactor-test`, you can test without starting a network server:

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.csrf.WebSessionServerCsrfTokenRepository;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class WebSessionCsrfRepositoryTest {
    private final WebSessionServerCsrfTokenRepository repository =
        new WebSessionServerCsrfTokenRepository();

    @Test
    void tokenDoesNotExistBeforeItIsSaved() {
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("/form"));

        StepVerifier.create(repository.loadToken(exchange))
            .verifyComplete(); // Does not emit onNext -> Mono.empty()
    }

    @Test
    void savedTokenCanBeLoadedFromSameSession() {
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("/form"));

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
    void passingNullToSaveDeletesCsrfToken() {
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("/form"));

        Mono<Boolean> stillExists = repository.generateToken(exchange)
            .flatMap(token -> repository.saveToken(exchange, token))
            .then(repository.saveToken(exchange, null))
            .then(repository.loadToken(exchange).hasElement());

        StepVerifier.create(stillExists)
            .expectNext(false)
            .verifyComplete();
    }
}
```

**Why use `then(...)`?** `saveToken` returns `Mono<Void>`: success emits only a completion signal. `then(repository.loadToken(...))` forces loading the token to occur **after** the save/delete operation finishes. Do not call `subscribe()` manually and immediately read the session; that creates a race condition and can mask errors.

### Testing That Tokens Are Not Shared Across Sessions

You can create **two** fresh `MockServerWebExchange` instances, generate/save a token for exchange A, and call `loadToken(exchangeB)`. Because the two mocks use separate sessions, B must receive `Mono.empty()`; this is an essential property of the session repository. Note when designing mocks: use two exchanges that **actually have distinct sessions**; creating two different URLs alone is not enough to prove separate sessions.

Beyond repository unit tests, also test the full security flow with `WebTestClient` and `spring-security-test`:

```java
// client is bound to the application context with apply(springSecurity()).
client.mutateWith(mockUser())
    .post().uri("/profile")
    .exchange().expectStatus().isForbidden();

client.mutateWith(mockUser()).mutateWith(csrf())
    .post().uri("/profile")
    .exchange().expectStatus().is2xxSuccessful();
```

The snippet above shows **illustrative test bodies**; you need static imports for `mockUser`/`csrf` and a `POST /profile` endpoint returning 2xx in the test application. `csrf()` is a mock utility for testing the filter layer; it does not replace real HTTP tests with a cookie jar when you want to confirm sessions are preserved across requests through a reverse proxy or load balancer.

### Recommended Integration Test Matrix

| Scenario | Expected Result |
| --- | --- |
| GET a normal page that does not need a token | Succeeds without forcing creation of a new token. |
| First GET form / `GET /csrf` | Token is issued; session is maintained for subsequent use. |
| POST without token, with session cookie | `403 Forbidden`. |
| POST with wrong token or session B's token sent with session A's cookie | `403 Forbidden`. |
| POST with valid token and matching session | Passes the CSRF layer; still subject to authentication, authorization, and handler logic. |
| POST with old token after session expiration | `403` or appropriate authentication error; client must fetch a new token. |
| Two concurrent initial requests and multiple nodes | Does not break token/session consistency; observe against the actual session store. |

## 7. Diagnosing `403` Errors and Common Misconceptions

| Symptom | Cause to Check | Resolution |
| --- | --- | --- |
| Form displays token, yet POST returns `403` | Session cookie was not sent, changed, or session expired | Compare cookies on both requests and inspect cookie attributes in the Network tab. |
| First GET form has a token, after refresh the **displayed** token changes | XOR masking changes per request | Distinguish the displayed masked token from the raw token stored in the session; do not jump to concluding the repository reset. |
| AJAX sending JSON has no `_csrf` field | JSON bodies are not parsed as form parameters by the handler | Send the token in the header matching `CsrfToken.getHeaderName()`. |
| `X-CSRF-TOKEN` header has a value, yet still returns `403` | Client used a token from another session, sent a raw token when handler expects masked, or header name is wrong | Use the token produced by the request handler and the configured header name, keeping the same session cookie. |
| Access works intermittently after deployment / behind a load balancer | Session store is not shared across nodes, or cookie/session affinity is misconfigured | Check Reactive session storage and load balancer configuration; reproduce requests across nodes. |
| Customized `setSessionAttributeName` and old sessions fail | CSRF storage key in the session changed | Refresh client-side tokens and align configuration across all instances. |
| `Mono<CsrfToken>` exists, yet UI has no token | Pipeline was never subscribed or token was not added to model/response | Ensure the controller/view consumes the publisher and outputs the handler-provided token. |
| Old token stops working after logout/login | Session/token lifecycle changed | Fetch a fresh token from the UI/endpoint for the new session; do not cache old tokens indefinitely. |
| Trying to delete CSRF token by calling `session.invalidate()` | Confusing token removal with ending the entire session | Use `saveToken(exchange, null)` when only removing the CSRF token; use logout/session invalidation when truly ending the session. |

**Workflow for investigating a `403` POST error:** Confirm the request hits the intended `SecurityWebFilterChain` and requires CSRF → verify the session cookie sent back → check the token issued by the request handler → match header/form field names → evaluate session timeout/ID rotation/multi-node behavior → only then diagnose authorization rules. Never include full tokens or session IDs in logs while gathering evidence.

## 8. Key Takeaways and Practice

1. **`WebSessionServerCsrfTokenRepository` is the default repository in Spring Security WebFlux**, storing the expected token in a `WebSession` attribute.
2. `generateToken`, `saveToken`, and `loadToken` are Reactive operations; **generating a token is distinct from saving it**, and `saveToken(exchange, null)` deletes it.
3. The browser needs the **same session** when receiving the token and when sending the POST; an automatically sent session cookie does **not** replace the form/header token.
4. Distinguish the **raw token in the repository** from the **possibly XOR-masked token** exposed to the UI.
5. Session timeouts, ID rotation, multiple nodes, and concurrent requests all affect CSRF reliability.

**Hands-on exercise:** Configure `setHeaderName("X-APP-CSRF")`, create a `GET /csrf` endpoint and a protected `POST /profile` endpoint. Using a client with a cookie jar, test in sequence: POST missing the header, with a fake header, with a valid header, and with another session's header. Record the HTTP status codes and explain the differences. Then test two tabs opened simultaneously and observe behavior when the session expires. Do not include real tokens in your test report.

## References

- [Spring Security — CSRF for WebFlux](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Security API — WebSessionServerCsrfTokenRepository](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/WebSessionServerCsrfTokenRepository.html)
- [Spring Security API — ServerCsrfTokenRepository](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/ServerCsrfTokenRepository.html)
- [Spring Framework API — WebSession](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/server/WebSession.html)
- [Spring Security — Testing with CSRF (Reactive)](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html)
