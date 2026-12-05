# CookieServerCsrfTokenRepository

> **Chapter:** Reactive CSRF  
> **Focus:** Configuring, operating, and testing `CookieServerCsrfTokenRepository` in Spring Security WebFlux, especially with JavaScript/SPA frontends and the `XSRF-TOKEN` cookie.

In the `SPRING_SECURITY_HTTP_PROTECTION` module, learners apply multiple layers of HTTP and browser defense: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection. This article dives into storing the CSRF token in a **cookie** using `CookieServerCsrfTokenRepository` on **Spring WebFlux**, coordinating with `CsrfWebFilter` and request handlers, testing forged requests, and diagnosing conflicts among cookies, CORS, sessions, and frontend configuration. The examples target the **Reactive** stack (`ServerHttpSecurity`), not Servlet APIs (`HttpSecurity`).

## 1. Why Choose the Cookie Repository?

Applications that use cookies for authentication face **Cross-Site Request Forgery (CSRF)** risks: an attacker's page can cause a browser to send a request to an application where the user is logged in; the browser may automatically attach login cookies. A CSRF token requires the client to **explicitly send an additional value** that a malicious site typically cannot read from the protected origin.

By default, Spring Security WebFlux stores the expected token in `WebSession` via `WebSessionServerCsrfTokenRepository`. `CookieServerCsrfTokenRepository` is an **alternative**: it stores the expected token in the `XSRF-TOKEN` HTTP cookie. This approach is convenient for certain JavaScript applications because the frontend can read the cookie (when permitted) and send the token back in a header.

Both conditions must still hold **simultaneously** when sending a state-changing request:

1. The browser sends the **`XSRF-TOKEN` cookie** so the repository knows the expected token.
2. The client explicitly sends the **`X-XSRF-TOKEN` header** (or `_csrf` form parameter) carrying the actual token for the request handler to match.

**Having only the cookie is not enough to pass CSRF**: if the cookie alone sufficed, a malicious page could exploit the browser automatically attaching cookies to requests, rendering the protection ineffective.

### Comparison with the WebSession Repository

| Criterion | `WebSessionServerCsrfTokenRepository` | `CookieServerCsrfTokenRepository` |
| --- | --- | --- |
| Where the expected token is stored | Attribute in server-side `WebSession` | `XSRF-TOKEN` cookie on the browser |
| Default repository in WebFlux | **Yes** | No, must be declared |
| Default token submission header | `X-CSRF-TOKEN` | **`X-XSRF-TOKEN`** |
| Default form parameter | `_csrf` | `_csrf` |
| Frontend reads token directly from cookie | Not applicable | Yes, if the cookie lacks `HttpOnly` |
| Strength of token binding to session | Token bound to session | Cookie token held by client; can be modified by client |
| Best suited for | Traditional forms/sessions; safer default and easier to control | SPAs intentionally using a cookie + header pattern |

**Do not confuse the CSRF cookie with the login cookie.** The `XSRF-TOKEN` cookie holds **a token used to verify intentional request submission**, not proof that the caller is authenticated. The application must still handle authentication, authorization, session protection, HTTPS, and CORS controls.

## 2. API Contract and Default Conventions

`org.springframework.security.web.server.csrf.CookieServerCsrfTokenRepository` implements `ServerCsrfTokenRepository` with three Reactive methods:

```java
// Abbreviated interface signature: no need to rewrite it yourself.
public interface ServerCsrfTokenRepository {
    Mono<CsrfToken> generateToken(ServerWebExchange exchange);
    Mono<Void> saveToken(ServerWebExchange exchange, CsrfToken token);
    Mono<CsrfToken> loadToken(ServerWebExchange exchange);
}
```

| Method | What Does the Cookie Repository Do? | Notes |
| --- | --- | --- |
| `generateToken(exchange)` | Generates a random token along with header/form parameter names | **Does not save the cookie yet**; requires `saveToken`. |
| `saveToken(exchange, token)` | Adds the `XSRF-TOKEN` cookie to the HTTP **response** via `Set-Cookie` | Returns `Mono<Void>`; must be composed into the pipeline. |
| `loadToken(exchange)` | Reads the `XSRF-TOKEN` cookie present in the HTTP **request** | Returns `Mono<CsrfToken>` or `Mono.empty()` when no valid cookie exists. |
| `saveToken(exchange, null)` | Instructs the browser to delete the cookie via an expired `Set-Cookie` | Must match the `Path`/`Domain` of the existing cookie. |

**Default values to remember:**

| Component | Default |
| --- | --- |
| Cookie name storing token | `XSRF-TOKEN` |
| Header name carrying client token | `X-XSRF-TOKEN` |
| Form parameter name | `_csrf` |
| `new CookieServerCsrfTokenRepository()` | Cookie has `HttpOnly=true` |
| `CookieServerCsrfTokenRepository.withHttpOnlyFalse()` | Cookie has `HttpOnly=false`, readable by JavaScript |
| Default request handler since Spring Security 6 | `XorServerCsrfTokenRequestAttributeHandler`, with BREACH masking |

The cookie name and header name are **two distinct things**. `XSRF-TOKEN` appears in `Cookie`/`Set-Cookie`; `X-XSRF-TOKEN` is a separate header that JavaScript, a form adapter, or an HTTP client must explicitly attach. Frameworks like Angular can help automate this mapping, though behavior depends on library configuration, origin, and request type.

### Cookies Are Read from the Request and Written to the Response

An easy-to-miss detail when writing unit tests:

- `saveToken(exchange, token)` creates a `Set-Cookie` header on the **current response**.
- `loadToken(exchange)` reads `Cookie` headers from the **current request**.
- If you call `saveToken` and then `loadToken` on **the same exchange that had no incoming cookie**, do not expect `loadToken` to see the cookie just added to the response. The browser only sends that cookie back on the next request.

`Mono.empty()` from `loadToken` means no expected token was found in the request. It is not confirmation that CSRF succeeded. When read/write operations return `Mono`, never call `block()` on the WebFlux event loop or `subscribe()` manually inside a controller; use `flatMap`, `then`, and let the framework manage subscriptions.

## 3. How Cookie + Header Flow Through WebFlux

```mermaid
sequenceDiagram
    participant B as Browser / SPA
    participant F as CsrfWebFilter
    participant R as CookieServerCsrfTokenRepository
    participant C as Cookie jar
    participant H as Controller

    B->>F: GET /csrf/bootstrap
    F-->>H: Provide Mono<CsrfToken> via exchange
    H->>R: Subscribe publisher to issue token
    R->>C: loadToken from request Cookie
    alt No token cookie yet
        R->>R: generateToken
        R-->>B: saveToken -> Set-Cookie XSRF-TOKEN
    end
    B->>B: JavaScript reads cookie if !HttpOnly
    B->>F: POST /profile + Cookie XSRF-TOKEN + X-XSRF-TOKEN
    F->>R: loadToken from POST Cookie
    R-->>F: Expected token
    F->>F: Request handler resolves header token
    alt Valid header
        F->>H: Forward request
        H-->>B: Business response
    else Missing or invalid token
        F-->>B: 403 Forbidden
    end
```

**Breaking down the three operational steps:**

1. **Bootstrap:** The page/SPA issues a GET sufficient for a request handler to subscribe to `Mono<CsrfToken>`. If the repository does not see the cookie in the request, Spring Security can generate and save the token via `Set-Cookie`.
2. **Retain the cookie:** The browser stores `XSRF-TOKEN` according to `Path`, `Domain`, `SameSite`, `Secure`, and `HttpOnly` attributes. The cookie is automatically sent to the server on policy-matching requests.
3. **Explicitly send the token:** For POST/PUT/PATCH/DELETE, the frontend adds the token to a header or form parameter. `CsrfWebFilter` checks the actual token via the request handler against the expected token in the cookie; missing or mismatched tokens return `403`.

Under the default matcher, `GET`, `HEAD`, `OPTIONS`, and `TRACE` do not have to provide a CSRF token. Therefore, **GET must be a safe operation** and must never delete records, transfer money, or modify user state. CORS `OPTIONS` preflight requests lacking a token are normal; CORS errors should be diagnosed independently of POST CSRF failures.

## 4. Configuring the Cookie Repository in SecurityWebFilterChain

### 4.1. Keeping `HttpOnly` and Fetching the Token via Server-Rendered Views or an Endpoint

When JavaScript **does not need to read the cookie directly**, you can keep `HttpOnly=true`. This example swaps the repository while **retaining the default XOR request handler**:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.csrf.CookieServerCsrfTokenRepository;

@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityConfig {
    @Bean
    SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
        CookieServerCsrfTokenRepository repository =
            new CookieServerCsrfTokenRepository();

        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/csrf").permitAll()
                .anyExchange().authenticated())
            .csrf(csrf -> csrf.csrfTokenRepository(repository))
            .build();
    }
}
```

`new CookieServerCsrfTokenRepository()` keeps the token cookie `HttpOnly`. Views or endpoints can obtain the token **processed by the request handler** (which may be XOR-masked) and place it in the header or form field of the next request. This preserves BREACH masking without requiring JavaScript to read the cookie.

Endpoint for same-origin clients to obtain the token via the request handler:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
class CsrfController {
    record CsrfPayload(String headerName, String parameterName, String token) {}

    @GetMapping("/csrf")
    Mono<ResponseEntity<CsrfPayload>> token(ServerWebExchange exchange) {
        Mono<CsrfToken> publisher =
            exchange.getAttribute(CsrfToken.class.getName());

        if (publisher == null) {
            return Mono.error(
                new IllegalStateException("CSRF filter is not applied to request"));
        }

        return publisher.map(csrf -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new CsrfPayload(
                csrf.getHeaderName(),
                csrf.getParameterName(),
                csrf.getToken())));
    }
}
```

The client uses the payload from the endpoint, **not a raw token read from the cookie**:

```javascript
const response = await fetch("/csrf", {
  credentials: "same-origin",
  cache: "no-store"
});
if (!response.ok) throw new Error("Failed to fetch token");
const csrf = await response.json();

const updated = await fetch("/profile", {
  method: "POST",
  credentials: "same-origin",
  headers: {
    [csrf.headerName]: csrf.token,
    "Content-Type": "application/json"
  },
  body: JSON.stringify({ displayName: "Lan" })
});
if (!updated.ok) throw new Error("Update failed");
```

**When `XorServerCsrfTokenRequestAttributeHandler` is active**, the token returned by this endpoint may be the **masked** value, and the handler will decode it when processing the next request. Do not compare this token directly against the raw string in the cookie and expect them to be equal.

### 4.2. SPAs Reading `XSRF-TOKEN` Directly from the Cookie

Many SPAs opt for a cookie readable by JavaScript and copy the raw value into the `X-XSRF-TOKEN` header. Minimum configuration for this pattern in Spring Security 6+:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.csrf.CookieServerCsrfTokenRepository;
import org.springframework.security.web.server.csrf.ServerCsrfTokenRequestAttributeHandler;

@Configuration
@EnableWebFluxSecurity
class SpaRawCsrfConfig {
    @Bean
    SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
        var repository = CookieServerCsrfTokenRepository.withHttpOnlyFalse();

        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/csrf/bootstrap").permitAll()
                .anyExchange().authenticated())
            .csrf(csrf -> csrf
                .csrfTokenRepository(repository)
                .csrfTokenRequestHandler(
                    new ServerCsrfTokenRequestAttributeHandler()))
            .build();
    }
}
```

**Trade-off:** `ServerCsrfTokenRequestAttributeHandler` accepts the **raw token** in the header, but also **disables the default XOR masking against BREACH** when the application writes tokens into compressed HTML/responses. For an SPA primarily calling JSON APIs, this may be an intentional, evaluated choice; if the system also serves server-rendered forms, consider the hybrid handler approach in the next section to keep masking for forms.

The bootstrap GET only needs to **consume the publisher** to trigger cookie issuance:

```java
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
class CsrfBootstrapController {
    @GetMapping("/csrf/bootstrap")
    Mono<Void> bootstrap(ServerWebExchange exchange) {
        Mono<CsrfToken> token =
            exchange.getAttribute(CsrfToken.class.getName());

        if (token == null) {
            return Mono.error(
                new IllegalStateException("CSRF publisher not found"));
        }
        return token.then(); // Do not drop the Mono, do not call subscribe() manually.
    }
}
```

Frontend calls bootstrap before POST:

```javascript
function readCookie(name) {
  const prefix = name + "=";
  const part = document.cookie.split(";")
    .map(item => item.trim())
    .find(item => item.startsWith(prefix));
  return part ? decodeURIComponent(part.slice(prefix.length)) : null;
}

const initialized = await fetch("/csrf/bootstrap", {
  credentials: "same-origin",
  cache: "no-store"
});
if (!initialized.ok) throw new Error("Failed to initialize CSRF");

const rawToken = readCookie("XSRF-TOKEN");
if (!rawToken) throw new Error("XSRF-TOKEN cookie missing or unreadable");

const result = await fetch("/profile", {
  method: "POST",
  credentials: "same-origin",
  headers: {
    "X-XSRF-TOKEN": rawToken,
    "Content-Type": "application/json"
  },
  body: JSON.stringify({ displayName: "Lan" })
});
if (!result.ok) throw new Error("Request rejected");
```

The example assumes frontend and backend share the same origin and the cookie's `Path` covers the current page. For cross-origin frontends, `credentials`, CORS, and cookie scope require dedicated design; never enable `Access-Control-Allow-Origin: *` alongside credentials.

### 4.3. Hybrid Handler: Forms Use XOR, SPA Headers Use Raw Token

If an application serves both HTML forms and an SPA, you can write a custom handler that **preserves masking when rendering forms** while accepting raw tokens from the `X-XSRF-TOKEN` header:

```java
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.security.web.server.csrf.ServerCsrfTokenRequestAttributeHandler;
import org.springframework.security.web.server.csrf.ServerCsrfTokenRequestHandler;
import org.springframework.security.web.server.csrf.XorServerCsrfTokenRequestAttributeHandler;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

final class SpaCsrfTokenRequestHandler
        implements ServerCsrfTokenRequestHandler {

    private final ServerCsrfTokenRequestHandler plain =
        new ServerCsrfTokenRequestAttributeHandler();
    private final ServerCsrfTokenRequestHandler xor =
        new XorServerCsrfTokenRequestAttributeHandler();

    @Override
    public void handle(ServerWebExchange exchange, Mono<CsrfToken> token) {
        xor.handle(exchange, token); // Token exposed to views is masked.
    }

    @Override
    public Mono<String> resolveCsrfTokenValue(
            ServerWebExchange exchange, CsrfToken token) {
        boolean headerPresent = exchange.getRequest().getHeaders()
            .containsKey(token.getHeaderName());
        return headerPresent
            ? plain.resolveCsrfTokenValue(exchange, token)
            : xor.resolveCsrfTokenValue(exchange, token);
    }
}
```

In the `SpaRawCsrfConfig` configuration, replace `new ServerCsrfTokenRequestAttributeHandler()` with `new SpaCsrfTokenRequestHandler()`. The handler reads a **raw token from the header** and a **masked token from the form parameter**. When using this approach, avoid sending a masked token in the header because the header branch expects raw; a client fetching an XOR token from `GET /csrf` should either submit it in a form or use a compatible header strategy. Test both request types to prevent mismatches.

This is a custom example using WebFlux APIs; across Spring Security versions, check the `ServerCsrfTokenRequestHandler` Javadoc and run integration tests before deploying.

## 5. Secure Cookie Customization: Name, Path, HTTPS, and SameSite

`CookieServerCsrfTokenRepository` provides the following setters:

- `setCookieName(String)` changes the cookie name holding the expected token.
- `setHeaderName(String)` changes the header name carrying the client-submitted token.
- `setParameterName(String)` changes the form parameter name.
- `setCookiePath(String)` changes the cookie's `Path`.
- `setCookieCustomizer(Consumer<ResponseCookie.ResponseCookieBuilder>)` customizes cookie attributes right before building the response cookie; available since Spring Security **6.1**.

An example configuration for an SPA running over **HTTPS** at root:

```java
CookieServerCsrfTokenRepository repository =
    CookieServerCsrfTokenRepository.withHttpOnlyFalse();

repository.setCookieName("XSRF-TOKEN");
repository.setHeaderName("X-XSRF-TOKEN");
repository.setParameterName("_csrf");
repository.setCookiePath("/");
repository.setCookieCustomizer(builder -> builder
    .secure(true)
    .sameSite("Lax"));

// Pass this repository into .csrf(csrf -> csrf.csrfTokenRepository(repository)).
```

**Policy explanation:**

| Attribute | Effect | Recommendation |
| --- | --- | --- |
| `HttpOnly` | When enabled, prevents regular JavaScript from reading the cookie via `document.cookie` | Keep enabled if the frontend gets the token via an endpoint/view; only disable when an SPA actually reads the cookie. |
| `Secure` | Only sends the cookie over secure connections per browser rules | Enable in HTTPS environments; watch reverse proxies and local HTTP test setups. |
| `SameSite=Lax` | Restricts cookies on many cross-site requests | Defense-in-depth layer; does not replace CSRF tokens; evaluate navigation/OAuth flows. |
| `SameSite=Strict` | Stricter on cross-site navigations | Consider if it does not break legitimate user flows. |
| `SameSite=None` | Supports cross-site scenarios requiring cookies | Use only when truly needed; requires `Secure` and strict CORS. |
| `Path` | Controls which URL paths receive the cookie | Match where the API/SPA operates; `/` lets multiple endpoints share it but widens cookie scope. |
| `Domain` | Controls which hosts/subdomains can receive the cookie | Avoid broadening to all subdomains unless needed; prefer host-only cookies. |
| `Max-Age` | Cookie lifetime | Align with session/token design and deletion/re-initialization logic. |

**Warning when using `setCookieCustomizer`:** The callback runs both when creating the cookie and when **deleting the token**. If you unconditionally set a fixed `maxAge(...)`, you can accidentally overwrite the `Max-Age=0` that the repository sets on deletion, leaving the browser with the old token. The example configuration only sets `Secure`/`SameSite`; if you need to customize `Max-Age`, thoroughly test logout/token-removal responses and verify the deletion cookie uses the same `Name`/`Path`/`Domain`.

**The `XSRF-TOKEN` cookie can be modified by the client**, as it resides in the browser. Prevent untrusted subdomains from setting a cookie with the same name on a parent domain (cookie injection/cookie tossing). Cookie + header CSRF tokens rely on an attacking page being unable to read or write the right token in the target context; origin configuration, subdomain isolation, cookie scope, and XSS prevention all matter. Spring Security notes that storing the token in the session is preferred when there is no need to use a cookie.

## 6. Testing the Repository: Checking `Set-Cookie` and the Subsequent Request

Unit testing `CookieServerCsrfTokenRepository` directly must reflect the cookie flow direction: **response A issues `Set-Cookie`**, then **request B sends `Cookie`**. Do not reuse the same `MockServerWebExchange` expecting the response cookie to appear in the request.

Example using `spring-test`, `spring-security-web`, `reactor-test`, and JUnit 5:

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpCookie;
import org.springframework.http.ResponseCookie;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.csrf.CookieServerCsrfTokenRepository;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.*;

class CookieCsrfRepositoryTest {
    private final CookieServerCsrfTokenRepository repository =
        CookieServerCsrfTokenRepository.withHttpOnlyFalse();

    @Test
    void newlySavedTokenIsSentAsCookieAndReadOnNextRequest() {
        var first = MockServerWebExchange.from(
            MockServerHttpRequest.get("/csrf/bootstrap"));

        AtomicReference<ResponseCookie> saved = new AtomicReference<>();

        StepVerifier.create(repository.generateToken(first)
            .flatMap(token -> repository.saveToken(first, token)
                .thenReturn(token)))
            .assertNext(token -> {
                var responseCookie = first.getResponse().getCookies()
                    .getFirst("XSRF-TOKEN");
                assertNotNull(responseCookie);
                assertEquals(token.getToken(), responseCookie.getValue());
                assertFalse(responseCookie.isHttpOnly());
                saved.set(responseCookie);
            })
            .verifyComplete();

        // Simulate the browser sending the received cookie on the next request.
        var second = MockServerWebExchange.from(
            MockServerHttpRequest.post("/profile").cookie(
                new HttpCookie("XSRF-TOKEN", saved.get().getValue())));

        StepVerifier.create(repository.loadToken(second))
            .assertNext(token ->
                assertEquals(saved.get().getValue(), token.getToken()))
            .verifyComplete();
    }

    @Test
    void removingTokenSendsAnExpiredCookie() {
        var request = MockServerWebExchange.from(
            MockServerHttpRequest.post("/logout"));

        StepVerifier.create(repository.saveToken(request, null))
            .verifyComplete();

        var expired = request.getResponse().getCookies()
            .getFirst("XSRF-TOKEN");
        assertNotNull(expired);
        assertEquals(Duration.ZERO, expired.getMaxAge());
    }
}
```

The first test verifies that **the token is emitted in the response** and can be read back on **the subsequent request**, rather than merely checking the return value of `generateToken`. The second test checks the cookie-deletion signal; in practice, browsers only delete a cookie whose `Name`/`Path`/`Domain` match the stored cookie.

### Integration Test Matrix via `WebTestClient` or Browser

| Case | CSRF Cookie | Header/Form Token | Expectation |
| --- | --- | --- | --- |
| GET bootstrap with no existing cookie | Absent before request | Not needed | May emit `Set-Cookie: XSRF-TOKEN=...` when `Mono` is consumed. |
| POST with login cookie but no token | May be present | Missing | `403` at the CSRF layer. |
| POST with `XSRF-TOKEN` cookie but missing `X-XSRF-TOKEN` | Present | Missing | `403`; automatically sent cookie alone is not enough. |
| POST with wrong header | Present | Invalid | `403`. |
| POST with valid header only but missing token cookie | Missing | Present | `403` because repository cannot find expected token. |
| POST with both valid cookie and header | Present | Matches request handler | Passes CSRF layer; still subject to authentication and authorization. |
| POST with raw header while keeping default XOR handler | Present | Raw token | May return `403` because token is not properly masked. |
| POST with masked form when using hybrid handler | Present | Masked token in `_csrf` | Passes CSRF layer if token is valid. |
| After logout/token deletion | Cookie deleted | Old token | Must issue a new token before the next unsafe request. |

**Requirements for a reliable test:** the test uses the real `SecurityWebFilterChain`, maintains a cookie jar across HTTP requests, sends frontend headers matching the configured handler, and asserts that the controller **is not invoked** when CSRF fails. The `spring-security-test` `csrf()` utility is great for filter testing, but it does not replace testing real cookie persistence. When an issue appears only in production, compare `Set-Cookie` and `Cookie` across two consecutive requests and inspect reverse proxies.

## 7. Common Deployment Errors

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| GET succeeds, yet `document.cookie` lacks `XSRF-TOKEN` | Cookie is still `HttpOnly`, `Path` differs, or bootstrap did not consume `Mono<CsrfToken>` | Inspect `Set-Cookie`, choose `withHttpOnlyFalse()` if JS must read it, and ensure the token is subscribed. |
| POST returns `403` despite sending the cookie | Missing `X-XSRF-TOKEN`; browsers do not add the header automatically | Read the cookie and add the header with the exact name (or configure a frontend library accordingly). |
| POST with raw header still returns `403` | Default XOR request handler expects a masked token | Use the plain handler or hybrid handler, or send a masked token fetched from an endpoint. |
| Token cookie exists, yet API requests omit the cookie | Incompatible `credentials`, `SameSite`, `Secure`, `Domain`, or `Path` | Inspect the Network tab, origin, and cookie policy; configure HTTPS/CORS accurately. |
| Cookie remains visible after deleting the token | Deletion cookie has a different `Path`/`Domain`, or customizer overwrote `Max-Age=0` | Compare both `Set-Cookie` headers in full; inspect the customizer callback. |
| A new token is generated on every refresh | Cookie is not sent back, or token is deleted/reinitialized | Trace the bootstrap flow, auth/logout lifecycle, and cookie scope. |
| Manually clearing cookies then sending POST returns `403` | Expected token is no longer present in the request | Call GET bootstrap to issue a new cookie/token before unsafe requests. |
| Angular/frontend does not attach the header automatically | Cross-origin request, framework XSRF not configured, or cookie/header names changed | Check your frontend framework version's XSRF policy; do not assume automatic injection for all URLs. |
| CORS preflight fails before POST even happens | Backend has not allowed the origin or `X-XSRF-TOKEN` header | Configure CORS with the proper origin and allowed headers; never disable CSRF to fix CORS. |
| Frontend on a subdomain fails intermittently | Overly broad cookie scope, colliding cookie names, reverse proxy, or multiple domains | Restrict `Domain`, adjust `Path`, check for cookie injection and host-only cookies. |

### Diagnostic Order

1. **GET bootstrap:** Is `Set-Cookie` present? If not, did the endpoint consume `Mono<CsrfToken>`?
2. **Cookie jar:** Did the browser store the cookie with the right `Secure`, `SameSite`, `Path`, and `Domain`? Is `HttpOnly` intentionally enabled or disabled?
3. **POST:** Are both `Cookie: XSRF-TOKEN=...` and the matching `X-XSRF-TOKEN` header present?
4. **Request handler:** Does the header carry a raw or masked token? Which handler (`ServerCsrfTokenRequestAttributeHandler` vs. `XorServerCsrfTokenRequestAttributeHandler`) is active?
5. **Security chain:** Which security filter chain handles the request, is the CSRF filter included, and is the endpoint using an unsafe method?
6. **Infrastructure:** Check CORS, reverse proxies, HTTPS, cookie deletion on logout, and local vs. prod differences; never log real tokens.

## 8. Hands-on Exercise and Key Takeaways

**Exercise:** Build a WebFlux API with `GET /csrf/bootstrap` and `POST /profile`. Configure `CookieServerCsrfTokenRepository.withHttpOnlyFalse()` and a handler accepting raw tokens from the header. From a same-origin frontend, test: POST without bootstrap, POST with cookie only, POST with wrong header, POST with valid cookie + header, then delete the cookie and retry. Use the Network tab to record HTTP statuses and header/cookie **names**; do not include actual tokens in your report. Finally, re-enable the XOR handler and explain why the token format must match.

Key conclusions to remember:

1. **The cookie repository is an optional customization**, whereas `WebSessionServerCsrfTokenRepository` is the WebFlux default.
2. `XSRF-TOKEN` is **the cookie holding the expected token**; `X-XSRF-TOKEN`/`_csrf` is **the client's explicit input**. Both sides are required.
3. `withHttpOnlyFalse()` lets JavaScript read the cookie, increasing the need for strict XSS defenses and cookie scoping. Keep `HttpOnly` if your app can expose the token via views/endpoints.
4. **Raw tokens and XOR-masked tokens differ.** The repository stores the token; the request handler decides how tokens are exposed and resolved. Both sides must agree.
5. `saveToken` writes the cookie to the **response**, `loadToken` reads it from the **request**; the cookie only comes back on the next request. Tests must simulate a browser cookie jar.
6. Cookie CSRF is **one defense layer** alongside authentication, CORS, CSP, security headers, HTTPS, and session protection; never treat it as proof that the caller is authorized.

## Official Documentation

- [Spring Security — CSRF in WebFlux](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Security API — CookieServerCsrfTokenRepository](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/CookieServerCsrfTokenRepository.html)
- [Spring Security API — ServerCsrfTokenRepository](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/ServerCsrfTokenRepository.html)
- [Spring Security API — CsrfWebFilter](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/CsrfWebFilter.html)
- [Spring Security API — ServerCsrfTokenRequestHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/ServerCsrfTokenRequestHandler.html)
- [Spring Security — Testing CSRF for WebFlux](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html)
