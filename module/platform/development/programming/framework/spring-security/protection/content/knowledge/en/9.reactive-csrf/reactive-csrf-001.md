# CsrfWebFilter and Verification Flow in WebFlux

> **Chapter:** Reactive CSRF  
> **Scope:** Spring Security on Spring WebFlux (Servlet uses `CsrfFilter` and `HttpSecurity`, not the APIs in this article).

In the `SPRING_SECURITY_HTTP_PROTECTION` module, learners build multiple layers of HTTP and browser defense: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection. This article dives into **how `CsrfWebFilter` blocks forged requests in WebFlux**, from the moment the token is placed into `ServerWebExchange` until a state-changing request is allowed through or rejected with `403 Forbidden`. This knowledge applies when configuring Reactive applications, testing web attack scenarios, and diagnosing security issues in deployment.

## 1. The Problem `CsrfWebFilter` Solves

**Cross-Site Request Forgery (CSRF)** occurs when an attacker-controlled page causes a victim's browser to send a request to an application where the victim is already logged in. The browser may **automatically attach session cookies** (or other credentials sent automatically), making the server believe the request came from a legitimate user.

For example: Alice logs into `https://bank.example`, then opens a malicious page. That page creates a form submitting `POST https://bank.example/transfer`; if the server relies solely on the login cookie, the request may be processed even though Alice never intended to transfer money.

The **synchronizer token** solution requires a secret value that legitimate pages obtain from the application and explicitly send in a **header** or **form field**. The browser does not automatically add this field the way it adds cookies. `CsrfWebFilter` compares the token sent by the client with the token expected by the server before letting the request proceed.

**Clearly distinguish three concepts:**

| Concept | Role |
| --- | --- |
| Authentication | Identifies who the caller is, for example via a session cookie. |
| Authorization | Determines whether the caller has permission to perform the action. |
| CSRF protection | Verifies that the request originates from a legitimate UI flow, preventing another site from abusing credentials automatically sent by the browser. |

CSRF protection is especially important for WebFlux applications that use **sessions/cookies** for login, even when endpoints return JSON. APIs that only accept bearer tokens explicitly placed into the `Authorization` header by JavaScript and do not use automatic browser credentials may have a different risk model; how the client authenticates must be evaluated before deciding to disable CSRF.

## 2. Collaborating Components

| Reactive Component | Responsibility |
| --- | --- |
| `SecurityWebFilterChain` | WebFlux security filter chain, built from `ServerHttpSecurity`. |
| `CsrfWebFilter` | Performs CSRF verification for HTTP methods that require protection. |
| `ServerCsrfTokenRepository` | Generates, loads, and saves the expected token; the Reactive API returns a `Mono`. |
| `WebSessionServerCsrfTokenRepository` | Default repository, storing the token server-side in `WebSession`. |
| `CookieServerCsrfTokenRepository` | Optional repository that stores the token in the `XSRF-TOKEN` cookie, suitable for some SPAs. |
| `ServerCsrfTokenRequestHandler` | Exposes the token to the view layer and resolves the token value submitted in the request. |
| `XorServerCsrfTokenRequestAttributeHandler` | Default handler since Spring Security 6, encoding/masking the exposed token value per request to mitigate BREACH risk. |
| `ServerAccessDeniedHandler` | Handles missing/invalid token cases; returns `403 Forbidden` by default. |

**Two tokens in a single check:** the *expected token* provided by the repository and the *actual token* extracted from a header or form parameter. The value rendered by the view may have been XOR-masked; the request handler unmasks it during comparison. Therefore, you should not manually extract two strings from different sources and compare them directly.

## 3. HTTP Request Processing Flow

`CsrfWebFilter` is a `WebFilter` in the Reactive stack. The flow below describes its core responsibilities, omitting internal details that do not affect usage:

```mermaid
flowchart TD
    A["Request enters SecurityWebFilterChain"] --> B["CsrfWebFilter prepares Mono<CsrfToken>"]
    B --> C["Request handler publishes Mono in ServerWebExchange"]
    C --> D{"Does HTTP method require protection?"}
    D -- "No: GET, HEAD, OPTIONS, TRACE" --> E["Proceed through WebFilter chain"]
    D -- "Yes: POST, PUT, PATCH, DELETE..." --> F["Subscribe to Mono: load / generate and save expected token"]
    F --> G["Request handler reads token sent via header or form"]
    G --> H{"Is token valid?"}
    H -- "Yes" --> E
    H -- "No: missing or invalid" --> I["ServerAccessDeniedHandler: 403"]
```

### Step 1: Create the Token Source and Expose It to the Application

In WebFlux, the filter provides a **`Mono<CsrfToken>`** under the attribute key `CsrfToken.class.getName()` (full name `org.springframework.security.web.server.csrf.CsrfToken`) in `ServerWebExchange.getAttributes()`. This is a publisher containing the token, **not an eagerly computed `CsrfToken`**.

The default repository checks for the token in `WebSession`; if none exists yet, it can generate and save a new token. This work happens when the `Mono` is **subscribed**. If a `GET` request only reads data and no view or handler consumes the token, there is normally no need to create a session solely for CSRF. When a page rendering a form or an endpoint returning the token is subscribed, the token must be ready for the client to send on the subsequent `POST`.

### Step 2: Determine Whether the Request Requires CSRF Protection

Under the default matcher, the `GET`, `HEAD`, `OPTIONS`, and `TRACE` methods are not checked for a token; other methods such as `POST`, `PUT`, `PATCH`, and `DELETE` must carry a valid token.

This **is based on the HTTP method, not the URL path**. If an endpoint `GET /delete?id=10` actually deletes data, the default filter does not protect it. Applications must follow the rule that **safe methods are read-only** and do not cause exploitable side effects.

### Step 3: Verify State-Changing Requests

For a `POST` request:

1. The filter retrieves the **expected token** from the repository in the corresponding request/session context.
2. The request handler looks up the **client-submitted token** in an HTTP header or form field. Under the default configuration, the form field is `_csrf` and the header is `X-CSRF-TOKEN`; the cookie repository uses the convention `X-XSRF-TOKEN`.
3. The handler processes the submitted token format (for example, removing the XOR mask if enabled).
4. If the token is missing, malformed, or does not match the expected token, the filter invokes the access denied handler and terminates processing with `403`. If valid, the request continues to subsequent filters and handlers.

**`403` due to CSRF and `401` due to being unauthenticated have different causes.** A request can be blocked by CSRF before controller or business logic runs; do not automatically blame authorization when you see `403`.

### Three Illustrative Scenarios

| Request | Client-Submitted Token | Result at the CSRF Layer |
| --- | --- | --- |
| `GET /profile` | None | Skips CSRF check; other security layers still run. |
| `POST /profile` with session cookie | Missing or invalid | `403 Forbidden`, never reaches profile update logic. |
| `POST /profile` with same cookie/session | Valid token | Passes `CsrfWebFilter`, still must pass authentication and authorization. |

## 4. WebFlux Configuration and Fetching the Token for Clients

A typical configuration keeping default CSRF settings:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
public class WebFluxSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/assets/**", "/login", "/csrf").permitAll()
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults()) // Enabled by default; written explicitly for clarity.
            .build();
    }
}
```

This uses Reactive's **`ServerHttpSecurity` / `SecurityWebFilterChain`**, not Servlet's `HttpSecurity` / `SecurityFilterChain`. You can omit `.csrf(Customizer.withDefaults())` and CSRF will still be enabled by default.

To see the lazy nature of `Mono`, look at an example endpoint returning the token to a same-origin client:

```java
import java.util.Map;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
class CsrfTokenController {

    @GetMapping("/csrf")
    Mono<Map<String, String>> csrf(ServerWebExchange exchange) {
        Mono<CsrfToken> csrfToken =
            exchange.getAttribute(CsrfToken.class.getName());

        if (csrfToken == null) {
            return Mono.error(new IllegalStateException("CSRF filter has not been applied"));
        }

        // map(...) causes the token to be loaded/generated when the HTTP response is subscribed.
        return csrfToken.map(token -> Map.of(
            "headerName", token.getHeaderName(),
            "token", token.getToken()
        ));
    }
}
```

When using the default session repository, the browser needs to keep the same session cookie across `GET /csrf` and the subsequent `POST`. Example call from **same-origin** JavaScript:

```javascript
const { headerName, token } = await fetch("/csrf", {
  credentials: "same-origin"
}).then(response => response.json());

await fetch("/profile", {
  method: "POST",
  credentials: "same-origin",
  headers: {
    [headerName]: token,
    "Content-Type": "application/json"
  },
  body: JSON.stringify({ displayName: "Alice" })
});
```

Under the default configuration, the `token` returned by the endpoint may be the **masked** value; send that exact value under `headerName`. Do not read the raw token from the repository yourself and pair it with a request handler expecting a masked token.

**For HTML forms using Thymeleaf:** When Spring Security is properly integrated, `RequestDataValueProcessor` can automatically add a hidden input to POST forms. The rendered HTML looks like:

```html
<form action="/profile" method="post">
  <input type="hidden" name="_csrf" value="rendered-token-value">
  <input type="text" name="displayName">
  <button type="submit">Update</button>
</form>
```

The snippet above illustrates **rendered HTML output**; never hardcode the token. With other view engines, ensure `Mono<CsrfToken>` is consumed and the token is output into the appropriate form or meta tag.

## 5. Cookie Repository, SPAs, and the XOR Masking Layer

The cookie option is common when JavaScript frontend code reads `XSRF-TOKEN` and explicitly sends its value in the `X-XSRF-TOKEN` header. Spring Security provides `CookieServerCsrfTokenRepository`; here is how to enable a cookie readable by JavaScript:

```java
import org.springframework.security.web.server.csrf.CookieServerCsrfTokenRepository;
import org.springframework.security.web.server.csrf.ServerCsrfTokenRequestAttributeHandler;

// An alternative configuration snippet replacing .csrf(Customizer.withDefaults()) above:
.csrf(csrf -> csrf
    .csrfTokenRepository(CookieServerCsrfTokenRepository.withHttpOnlyFalse())
    .csrfTokenRequestHandler(new ServerCsrfTokenRequestAttributeHandler())
)
```

Because JavaScript reads the **raw token** from the cookie, this example uses `ServerCsrfTokenRequestAttributeHandler` to accept the raw token in the header. **Switching the handler like this disables the XOR masking layer against BREACH**; this is a security trade-off where you must consider what data is reflected in compressed responses. Keeping the default XOR handler and obtaining the masked value via a page/endpoint like the `GET /csrf` example is an alternative approach.

Notes for SPAs:

- `withHttpOnlyFalse()` is only needed when JavaScript must read the cookie. If JavaScript does not need to read it, prefer an `HttpOnly` cookie.
- A token stored in a cookie **does not automatically appear in a header**: the client must read the cookie and set `X-XSRF-TOKEN` (or use a frontend library with built-in support). Sending the cookie alone will not pass the CSRF check.
- When using lazy token emission, you must **subscribe** to the `Mono` (for example, by calling a token-initialization endpoint) so the cookie/token is reliably sent to the client.
- After re-authentication, logout, token deletion, or session expiration, the client may need to fetch a new token. Avoid caching an old token value indefinitely in SPA memory.
- CSRF protection **does not replace** SameSite, CORS, HTTPS, or XSS prevention. Cookies can be modified by the client; a server-side repository binds the token more tightly to the session in many scenarios.

## 6. Testing CSRF with `WebTestClient`

Assume the application has the following test endpoint that returns `204 No Content` on success:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class ChangeController {
    @PostMapping("/change")
    Mono<ResponseEntity<Void>> change() {
        return Mono.just(ResponseEntity.noContent().build());
    }
}
```

With the `spring-security-test` dependency, `WebTestClient` provides `SecurityMockServerConfigurers.csrf()` to simulate a valid token:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
class ReactiveCsrfTest {
    @Autowired ApplicationContext applicationContext;
    WebTestClient client;

    @BeforeEach
    void setup() {
        client = WebTestClient.bindToApplicationContext(applicationContext)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void postWithoutCsrfIsForbidden() {
        client.mutateWith(mockUser())
            .post().uri("/change")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void postWithValidCsrfIsAccepted() {
        client.mutateWith(mockUser()).mutateWith(csrf())
            .post().uri("/change")
            .exchange()
            .expectStatus().isNoContent();
    }

    @Test
    void postWithInvalidCsrfIsForbidden() {
        client.mutateWith(mockUser())
            .post().uri("/change")
            .header("X-CSRF-TOKEN", "wrong-token")
            .exchange()
            .expectStatus().isForbidden();
    }
}
```

The tests above use a **mock user** to isolate authentication from CSRF behavior. Run `WebTestClient` bound to the test's real application context so the security filters are applied. `mutateWith(csrf())` is a **testing** utility, not production client syntax.

In addition to these tests, you should test `GET` without a token, `POST` with another session's token, an old token after session timeout, and `POST /logout` (if logout is enabled). For CORS requests, distinguish preflight failures (typically `OPTIONS`) from a `403` CSRF failure on the actual request.

## 7. Common Errors and How to Diagnose Them

| Symptom | Cause to Check | Resolution |
| --- | --- | --- |
| Form POST returns `403`, GET still loads | Form does not contain `_csrf` or the value is stale | Inspect the actual HTML, view engine integration, and where `Mono<CsrfToken>` is consumed. |
| Fetch POST returns `403` even when logged in | Only cookie sent, missing CSRF header; or different header name | Check the actual headers in the Network tab and `CsrfToken.getHeaderName()`. |
| SPA reads `XSRF-TOKEN` but POST still fails | Client sends raw token while default handler expects XOR-masked value | Align the token exposure/submission strategy with the request handler; weigh the BREACH trade-off. |
| Works only after page refresh, first POST is blocked | Lazy token has not been subscribed/initialized or session cookie is out of sync | Render/read the token before write operations, keeping the same session. |
| After login or session timeout, POST fails | Token was rotated, client session/cookie/token are out of sync | Fetch a new token; do not reuse old tokens. |
| State-changing endpoint via GET is not blocked by CSRF | GET is excluded by the default matcher | Change the endpoint to POST/PUT/PATCH/DELETE and protect it with CSRF. |
| Request with bearer token is still checked for CSRF | Default matcher inspects HTTP method, does not infer auth mechanism | Design security chains/matchers explicitly based on actual requirements; do not disable everything just to bypass the error. |

**Key operational takeaways:**

1. CSRF is enabled by default in WebFlux; `CsrfWebFilter` is attached to `SecurityWebFilterChain`.
2. Safe requests can proceed without subscribing to the token; unsafe requests require the client-submitted value to match the expected token.
3. `Mono<CsrfToken>` must be consumed when rendering or providing the token to the browser.
4. The default XOR handler and the SPA token emission mechanism must be **compatible** with each other.
5. A CSRF `403` is a signal to verify **HTTP method → session → repository → request handler → header/form** before modifying authorization rules.

## Official Documentation for Further Reference

- [Spring Security — CSRF for WebFlux](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Security — Testing with CSRF (Reactive)](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html)
- [API — CsrfWebFilter](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/CsrfWebFilter.html)
- [API — ServerHttpSecurity.CsrfSpec](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/web/server/ServerHttpSecurity.CsrfSpec.html)
