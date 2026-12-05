# XorServerCsrfTokenRequestAttributeHandler Across Versions

> **Chapter:** Reactive CSRF  
> **Scope:** Spring Security **WebFlux** and changes related to `XorServerCsrfTokenRequestAttributeHandler` from Spring Security 5.8, 6.x through 7.x. Java examples use `ServerHttpSecurity` and `SecurityWebFilterChain`.

In the `SPRING_SECURITY_HTTP_PROTECTION` module, learners implement HTTP and browser defense layers such as CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection for both Servlet and Reactive stacks. This article explains **why Spring Security WebFlux switched the default CSRF handler to XOR in version 6.0**, how tokens exposed to the UI change, common issues when upgrading SPA applications, and how to test and diagnose errors without disabling CSRF.

## 1. The Problem: CSRF Tokens Can Leak via Compression Channels

A WebFlux application using cookies/sessions for login must guard against **Cross-Site Request Forgery (CSRF)**. Browsers can automatically send authentication cookies on requests initiated by a malicious website. Therefore, state-changing requests such as `POST`, `PUT`, `PATCH`, and `DELETE` must carry a **CSRF token** explicitly sent by the legitimate UI in a header or form parameter.

Suppose the repository holds a token `rawToken = "R"` bound to the session. If every HTML page outputs the **exact string R** and the server compresses responses, under certain conditions an attacker can exploit **BREACH**: observing variations in compressed response sizes across controlled requests to gradually deduce secrets embedded in the response body.

**XOR masking** makes the token reflected into the response **differ on every emission**, even though the repository retains the same raw token. This prevents attackers from observing stable size signals to guess the raw string. When the masked token is sent back via a form or header, the request handler decodes it and passes the raw token to `CsrfWebFilter` for comparison against the expected value.

Key distinctions:

| Concept | Meaning |
| --- | --- |
| **Raw token** | The expected CSRF token value generated/stored by `ServerCsrfTokenRepository`; used as the baseline for comparison. |
| **Masked token** | Representation containing a random component produced by `XorServerCsrfTokenRequestAttributeHandler` when exposing the token to views/responses. |
| **Actual token** | The string sent by the client in a header/form; resolved by the handler into the raw token before verification. |
| **BREACH** | Risk of leaking reflected secrets via compressed response size differences under suitable attack conditions. |

XOR masking is **not encryption to keep secrets hidden from same-origin JavaScript**. Legitimate clients can receive and return masked tokens; if an application has XSS, malicious same-origin scripts can typically read tokens as well. Thus HTTPS, CSP/XSS prevention, CORS configuration, and proper cookie/session controls remain essential.

## 2. Spring Security Version Compatibility Matrix

**The most important point of this article:** when a class was introduced and when that class became **the default** are two separate milestones.

| Version Line | `ServerCsrfTokenRequestHandler` / XOR in WebFlux | Default CSRF Token Behavior | Upgrade Action |
| --- | --- | --- | --- |
| **5.7 and earlier** | The new handler classes introduced in 5.8 do not exist yet. | Legacy token handling mechanism; `csrfTokenRequestHandler(...)` from 5.8+ does not apply. | Consult the exact 5.7 API to customize behavior; do not copy newer handler code into old projects. |
| **5.8.x** | Introduces `ServerCsrfTokenRequestAttributeHandler` and **`XorServerCsrfTokenRequestAttributeHandler`**. | **Plain handler** `ServerCsrfTokenRequestAttributeHandler`. XOR is **opt-in**. | Can opt into XOR to prepare for 6.x; clients sending raw tokens must be adjusted. |
| **6.0.x and 6.x releases** | Both handlers remain available. | **XOR handler** becomes the default. | Audit forms/SPAs, especially `CookieServerCsrfTokenRepository` and headers read from cookies. |
| **7.0.x and 7.x docs** | WebFlux API retains `XorServerCsrfTokenRequestAttributeHandler`. | 7.x docs/Javadoc still specify **XOR as default**. | Keep raw/masked tests in place while checking other API changes in the target version. |

References: [Spring Security 7.0 – CSRF for WebFlux](https://docs.spring.io/spring-security/reference/7.0/reactive/exploits/csrf.html) (explicitly documents defaults for 5.8 and 6.0+), [XOR 7.x Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/XorServerCsrfTokenRequestAttributeHandler.html) (`Since: 5.8`), and [`CsrfWebFilter` Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/CsrfWebFilter.html).

**Do not infer defaults solely from the Spring Boot version number:** a project may use a BOM or override individual dependencies. When an error occurs only after deployment, verify the **actual runtime versions of `spring-security-web` and `spring-security-config`**, the configured handler class, and the frontend framework version. Not every change in Servlet applies identically to Reactive.

### Distinguishing Servlet and Reactive Class Names

| Servlet | WebFlux |
| --- | --- |
| `XorCsrfTokenRequestAttributeHandler` | **`XorServerCsrfTokenRequestAttributeHandler`** |
| `CsrfTokenRequestAttributeHandler` | `ServerCsrfTokenRequestAttributeHandler` |
| `CsrfTokenRequestHandler` | `ServerCsrfTokenRequestHandler` |
| `HttpServletRequest` | `ServerWebExchange` |
| `HttpSecurity` / `SecurityFilterChain` | **`ServerHttpSecurity` / `SecurityWebFilterChain`** |

Never import `org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler` into a WebFlux configuration. The correct class lives in the `org.springframework.security.web.server.csrf` package.

## 3. At Which Boundary Does XOR Masking Operate?

`XorServerCsrfTokenRequestAttributeHandler` is a `final class` **extending `ServerCsrfTokenRequestAttributeHandler`**, implementing `ServerCsrfTokenRequestHandler` and `ServerCsrfTokenRequestResolver`. It has two key methods:

```java
// Core contract, abbreviated for study.
void handle(ServerWebExchange exchange, Mono<CsrfToken> csrfToken);

Mono<String> resolveCsrfTokenValue(
    ServerWebExchange exchange, CsrfToken expected);
```

**`handle`:** receives the publisher containing the raw token prepared by the filter; attaches `Mono<CsrfToken>` as an exchange attribute under `CsrfToken.class.getName()`. With the XOR handler, `getToken()` on the exposed object yields the **masked** value, while the repository continues storing the raw token.

**`resolveCsrfTokenValue`:** extracts the token submitted in a header or form, **removes masking** to recover the raw token (or emits empty if no valid token exists per the contract), allowing the filter to match against `expected.getToken()`.

Conceptual algorithm model:

1. The repository generates/stores raw token `R`.
2. When exposing the token, the handler generates random bytes `N` using `SecureRandom`.
3. The handler produces an XORed segment from `R` and `N`, packaging them into masked token `M` to send in forms/views/endpoints.
4. The client sends `M` via a header or form parameter.
5. The handler reads `M` and recovers `R`, then the filter compares it against the expected token.

This is a **conceptual mechanism**, not a wire format for applications to encode/decode themselves. Byte-level and encoding details belong to Spring Security; do not split, Base64-decode, and XOR tokens manually in the frontend.

```mermaid
flowchart TD
    A["Repository: raw token R"] --> B["Handler XORs with random N"]
    B --> C["Exposed token M1 for first GET"]
    B --> D["Exposed token M2 for second GET"]
    C --> E["Browser sends M1 via form/header"]
    E --> F["Handler decodes: M1 -> R"]
    F --> G{"Does R match repository token?"}
    G -- "Yes" --> H["CsrfWebFilter allows through"]
    G -- "No" --> I["403 Forbidden"]
    D -. "M1 and M2 can differ" .-> C
```

**M1 differing from M2 does not prove the repository rotated the token.** The response token varies due to the random masking layer. Conversely, the repository token can genuinely change when a session expires, is deleted, or authentication/session state transitions; determining the cause requires checking storage lifecycle rather than comparing two masked strings.

### Every `Mono` Must Be Consumed Properly

`CsrfWebFilter` publishes `Mono<CsrfToken>` in `ServerWebExchange` under `CsrfToken.class.getName()`. Having the attribute present **does not mean the token has already been computed**. When the application renders a form or serves a token endpoint, it must **subscribe** through the WebFlux pipeline to trigger loading/generating/saving the token.

```java
Mono<CsrfToken> tokenPublisher =
    exchange.getAttribute(CsrfToken.class.getName());

// Correct: let the framework subscribe when building the response.
return tokenPublisher.map(token -> token.getToken());

// Avoid block() on the Netty event loop or manual subscribe().
```

The snippet above only illustrates consuming the publisher in a method returning `Mono<String>`; check `tokenPublisher != null` in real code. To display the token, use the value exposed by the handler rather than bypassing the handler to send the raw token directly from the repository.

## 4. Flow from Form GET to POST After Upgrading

```mermaid
sequenceDiagram
    participant Browser as Browser
    participant Filter as CsrfWebFilter
    participant Repo as ServerCsrfTokenRepository
    participant XOR as XorServerCsrfTokenRequestAttributeHandler
    participant View as Controller/View

    Browser->>Filter: GET /profile/edit
    Filter->>XOR: handle(exchange, Mono<CsrfToken>)
    XOR-->>View: exchange attribute Mono<CsrfToken>
    View->>View: Consume Mono to render form
    View->>Repo: Expected token loaded/generated/saved as needed
    Repo-->>XOR: raw token R
    XOR-->>View: masked token M
    View-->>Browser: HTML form containing M + corresponding cookie
    Browser->>Filter: POST /profile + cookie + M
    Filter->>Repo: load expected raw token R
    Filter->>XOR: resolveCsrfTokenValue(exchange, expected)
    XOR-->>Filter: decoded raw token R
    alt Token matches
        Filter->>View: Allow request to continue
    else Missing / wrong / cannot decode token
        Filter-->>Browser: 403 Forbidden
    end
```

Under the default matcher, `GET`, `HEAD`, `OPTIONS`, and `TRACE` do not require a CSRF token; methods like `POST`/`PUT`/`PATCH`/`DELETE` do. However, a GET **that displays a form** still needs to obtain a token to return to the browser. All GET endpoints must preserve **read-only** semantics.

**Note on error reporting:** A `403` can stem from CSRF, authorization, or other configuration. Verify which filter rejected the request before changing handlers; if the request never enters `CsrfWebFilter`, changing the XOR handler will not fix the root cause.

## 5. Configuration by Version Line

### 5.1. Spring Security 5.8: Explicitly Enabling XOR

In 5.8, `ServerCsrfTokenRequestAttributeHandler` is still the default. To prepare for migrating to 6.x, you can declare XOR explicitly:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.csrf.XorServerCsrfTokenRequestAttributeHandler;

@Configuration
@EnableWebFluxSecurity
class CsrfSecurityConfig {

    @Bean
    SecurityWebFilterChain webFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/csrf", "/login").permitAll()
                .anyExchange().authenticated())
            .csrf(csrf -> csrf.csrfTokenRequestHandler(
                new XorServerCsrfTokenRequestAttributeHandler()))
            .build();
    }
}
```

This is a WebFlux configuration for **5.8+**, not valid as-is for 5.7. Other specifics such as form login or OAuth2 must be added according to your application's authentication mechanism. The XOR handler is only part of CSRF protection and does not replace `authorizeExchange`.

### 5.2. Spring Security 6.x/7.x: Keeping the Default XOR

In 6.0 and above, **you do not need to instantiate the XOR handler manually** when using defaults:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class DefaultReactiveCsrfConfig {

    @Bean
    SecurityWebFilterChain webFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/csrf", "/login").permitAll()
                .anyExchange().authenticated())
            .csrf(Customizer.withDefaults())
            .build();
    }
}
```

`csrf(Customizer.withDefaults())` states intent explicitly; CSRF is **already enabled by default**. This snippet is an **alternative** to the 5.8 example above; do not register two chain beans matching the same requests without designing ordering/matchers.

### 5.3. When You Must Accept Raw Tokens Like the 5.8 Default

Spring Security 6.x/7.x allows selecting the plain handler again:

```java
import org.springframework.security.web.server.csrf.ServerCsrfTokenRequestAttributeHandler;

// Replace .csrf(Customizer.withDefaults()) in the builder:
.csrf(csrf -> csrf.csrfTokenRequestHandler(
    new ServerCsrfTokenRequestAttributeHandler()))
```

This lets the handler accept **raw tokens** while also **disabling XOR masking against BREACH** wherever that handler exposes tokens. This change carries a security trade-off: evaluate compressed forms/views, SPA compatibility, and how tokens travel in responses. If the frontend can fetch masked tokens from a view or endpoint, keep the XOR handler instead of dropping protection just to avoid `403`.

### 5.4. Do You Need to Change `SecureRandom`?

`XorServerCsrfTokenRequestAttributeHandler` provides `setSecureRandom(SecureRandom)` to swap the source of random bytes used during masking:

```java
import java.security.SecureRandom;
import org.springframework.security.web.server.csrf.XorServerCsrfTokenRequestAttributeHandler;

var handler = new XorServerCsrfTokenRequestAttributeHandler();
handler.setSecureRandom(new SecureRandom());

// Use in .csrf(csrf -> csrf.csrfTokenRequestHandler(handler)).
```

In most applications, **there is no need to replace the default RNG**. If injecting an RNG for tests, avoid predictable PRNGs in production. Never implement custom XOR "for performance," and never log random seeds/bytes or raw tokens.

## 6. Providing Masked Tokens to the Browser

### 6.1. `GET /csrf` Endpoint Using the Exchange Attribute

Example suitable for Spring Security **5.8 with XOR enabled** and **6.x/7.x by default**:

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
    record TokenPayload(String headerName, String parameterName, String token) {}

    @GetMapping("/csrf")
    Mono<ResponseEntity<TokenPayload>> getToken(ServerWebExchange exchange) {
        Mono<CsrfToken> publisher =
            exchange.getAttribute(CsrfToken.class.getName());

        if (publisher == null) {
            return Mono.error(new IllegalStateException(
                "CsrfWebFilter has not exposed a token for this request"));
        }

        return publisher.map(value -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new TokenPayload(
                value.getHeaderName(),
                value.getParameterName(),
                value.getToken())));
    }
}
```

This endpoint consumes the publisher to ensure the token is prepared within the HTTP lifecycle. The response may return a **masked token**; the browser must send **that exact value** along with the associated cookie/session on the next request. Do not call `repository.loadToken()` directly and return the raw token from this API while the XOR handler is active.

Same-origin frontend:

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
if (!result.ok) throw new Error("Profile update failed");
```

Keep the endpoint within trusted origins; do not configure CORS to let arbitrary websites read the token. For token-bearing responses, prefer `Cache-Control: no-store`; never record tokens in access logs or telemetry.

### 6.2. Rendering HTML Forms

If the view engine does not automatically attach a hidden CSRF field, the controller can place the token in the model:

```java
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@Controller
class ProfilePage {
    @GetMapping("/profile/edit")
    Mono<String> edit(ServerWebExchange exchange, Model model) {
        Mono<CsrfToken> publisher =
            exchange.getAttribute(CsrfToken.class.getName());
        if (publisher == null) {
            return Mono.error(new IllegalStateException("CSRF token missing"));
        }
        return publisher.map(csrf -> {
            model.addAttribute("_csrf", csrf);
            return "profile-edit";
        });
    }
}
```

A Thymeleaf template can use a hidden input (the syntax here is a **template**, not a hardcoded value):

```html
<form action="/profile" method="post">
  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}"/>
  <input type="text" name="displayName"/>
  <button type="submit">Save</button>
</form>
```

With Thymeleaf integration and `RequestDataValueProcessor`, Spring Security can automatically insert the token when `th:action` is used. Choose either manual rendering or view-engine integration consistently to avoid duplicate hidden fields. Because the token placed in the view **has passed through the handler**, it may be masked; do not infer that the session token is replaced on every render.

## 7. SPA Upgrade Scenario: Raw Cookie Meets Default XOR

This is the most frequently noted upgrade issue from 5.8 to 6.0+:

1. The application chooses `CookieServerCsrfTokenRepository.withHttpOnlyFalse()`. The repository writes the **raw token** into the `XSRF-TOKEN` cookie; JavaScript reads the cookie.
2. The SPA puts the raw token in the `X-XSRF-TOKEN` header.
3. In 5.8 with the default plain handler, the raw value is accepted when it matches the cookie.
4. Upon upgrading to 6.0+, the default XOR handler expects a **masked token** emitted by the handler. A raw header can be rejected with `403` even when cookie and header contain the exact same string.

**The bug is not in the cookie name or authentication** if those remain valid. You must align the **token emission strategy** with **how the request handler reads the token**.

| Option | Client Sends | Handler Configuration | Trade-off |
| --- | --- | --- | --- |
| **A. Keep XOR, issue token via view/endpoint** | Masked token returned by handler | Default XOR | Preserves BREACH protection; frontend needs a step to fetch the token before write requests. |
| **B. SPA reads raw cookie** | Raw token in `X-XSRF-TOKEN` | Plain handler | Easy compatibility with legacy apps, but loses masking wherever tokens are emitted. |
| **C. Hybrid handler** | Raw header from cookie, masked form | Handler selects resolver based on token source | Can preserve masking for forms; requires a clear convention and testing both paths. |

### Hybrid Handler Pattern for WebFlux 5.8+

In an application with both an SPA and HTML forms, you can use **delegation** between plain and XOR (the XOR class is `final`, so it cannot be subclassed):

```java
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.security.web.server.csrf.ServerCsrfTokenRequestAttributeHandler;
import org.springframework.security.web.server.csrf.ServerCsrfTokenRequestHandler;
import org.springframework.security.web.server.csrf.XorServerCsrfTokenRequestAttributeHandler;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

public final class SpaCsrfTokenRequestHandler
        implements ServerCsrfTokenRequestHandler {

    private final ServerCsrfTokenRequestHandler raw =
        new ServerCsrfTokenRequestAttributeHandler();
    private final ServerCsrfTokenRequestHandler xor =
        new XorServerCsrfTokenRequestAttributeHandler();

    @Override
    public void handle(ServerWebExchange exchange, Mono<CsrfToken> token) {
        xor.handle(exchange, token); // Token exposed via view/attribute is masked.
    }

    @Override
    public Mono<String> resolveCsrfTokenValue(
            ServerWebExchange exchange, CsrfToken token) {
        boolean containsHeader = exchange.getRequest().getHeaders()
            .containsKey(token.getHeaderName());
        return containsHeader
            ? raw.resolveCsrfTokenValue(exchange, token)
            : xor.resolveCsrfTokenValue(exchange, token);
    }
}
```

Wiring it into Spring Security WebFlux:

```java
import org.springframework.security.web.server.csrf.CookieServerCsrfTokenRepository;

// Snippet replacing .csrf(...) in SecurityWebFilterChain:
.csrf(csrf -> csrf
    .csrfTokenRepository(CookieServerCsrfTokenRepository.withHttpOnlyFalse())
    .csrfTokenRequestHandler(new SpaCsrfTokenRequestHandler()))
```

**Contract of this example:** whenever a CSRF header is present, its value is treated as **raw**; when no header is present, the form parameter is treated as **masked**. Therefore, **do not send a masked token from `GET /csrf` in a header** when using this exact hybrid handler. If your application must accept both masked headers and raw cookie headers simultaneously, design distinct header names/sources rather than ambiguously accepting multiple encodings on one header.

With the cookie repository, JavaScript must be able to read `XSRF-TOKEN` for options B and C; `withHttpOnlyFalse()` enables this while increasing the need for XSS protection and `Path`/`Domain` scoping. **Automatically sent cookies do not replace the client explicitly setting the header.**

### What Happens After Login, Logout, and Session Expiration

Tokens can be cleared or rotated when authentication or session lifecycles change. An SPA should not cache a token in memory forever; after login/logout, token revocation, or an expected `403`, the client may need to fetch a fresh token and handle the operation per application policy. Never build infinite retry loops for state-changing requests: prefer surfacing errors and controlling side effects.

## 8. Version-Specific Testing with Reactor `StepVerifier`

To verify the XOR contract without a network stack, test `XorServerCsrfTokenRequestAttributeHandler` directly. Use JUnit 5, `spring-test`, `spring-security-web`, and `reactor-test` (dependency versions matching your Spring stack).

### 8.1. XOR: Exposed Token Is Masked, Decodes Back to Raw on Submission

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.security.web.server.csrf.DefaultCsrfToken;
import org.springframework.security.web.server.csrf.XorServerCsrfTokenRequestAttributeHandler;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.*;

class XorCsrfHandlerTest {
    @Test
    void maskedTokenResolvesBackToExpectedRawToken() {
        CsrfToken expected =
            new DefaultCsrfToken("X-CSRF-TOKEN", "_csrf", "raw-secret-example");
        var handler = new XorServerCsrfTokenRequestAttributeHandler();

        var getExchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("/profile/edit"));
        handler.handle(getExchange, Mono.just(expected));

        Mono<CsrfToken> exposed =
            getExchange.getAttribute(CsrfToken.class.getName());
        assertNotNull(exposed);

        Mono<String> roundTrip = exposed.flatMap(masked -> {
            assertNotEquals(expected.getToken(), masked.getToken());

            var postExchange = MockServerWebExchange.from(
                MockServerHttpRequest.post("/profile")
                    .header(expected.getHeaderName(), masked.getToken()));

            return handler.resolveCsrfTokenValue(postExchange, expected);
        });

        StepVerifier.create(roundTrip)
            .expectNext(expected.getToken())
            .verifyComplete();
    }
}
```

This test isolates the handler layer: the masked token **differs from raw** and decodes properly back to raw. Do not assert a fixed masked string since it includes randomness. In 5.7, this class does not exist; this test applies only to **5.8+**.

### 8.2. Plain Handler: Same Raw Token Exposed and Accepted

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.security.web.server.csrf.DefaultCsrfToken;
import org.springframework.security.web.server.csrf.ServerCsrfTokenRequestAttributeHandler;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class PlainCsrfHandlerTest {
    @Test
    void acceptsRawHeaderToken() {
        CsrfToken token =
            new DefaultCsrfToken("X-CSRF-TOKEN", "_csrf", "raw-secret-example");
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.post("/profile")
                .header(token.getHeaderName(), token.getToken()));

        var handler = new ServerCsrfTokenRequestAttributeHandler();
        handler.handle(exchange, Mono.just(token));

        StepVerifier.create(
                handler.resolveCsrfTokenValue(exchange, token))
            .expectNext(token.getToken())
            .verifyComplete();
    }
}
```

The two tests above demonstrate **the difference between the two handlers**, but do not confirm that `CsrfWebFilter` is properly wired or that requests are blocked in the live application.

### 8.3. WebFlux Integration Tests with `WebTestClient`

With `spring-security-test` and a `POST /profile` endpoint in the test application context, test the full CSRF path:

```java
// In a test with WebTestClient bound via bindToApplicationContext(...).apply(springSecurity()).
// Static imports: SecurityMockServerConfigurers.mockUser and .csrf.
client.mutateWith(mockUser())
    .post().uri("/profile")
    .exchange()
    .expectStatus().isForbidden();

client.mutateWith(mockUser()).mutateWith(csrf())
    .post().uri("/profile")
    .exchange()
    .expectStatus().is2xxSuccessful();
```

When upgrading 5.8 → 6.x/7.x, **add real HTTP scenarios**: the client calls `GET /csrf` or a form to receive a masked token, retains cookies, and sends a POST with that exact token. Run the same test suite across each supported configuration/version to isolate differences caused by the handler rather than cookies or controllers.

### Recommended Test Scenario Matrix

| Scenario | XOR Handler | Plain Handler |
| --- | --- | --- |
| GET view exposes token | Masked value, can change on every call | Raw token, generally stable while repository holds same value |
| POST missing token | Rejected by CSRF | Rejected by CSRF |
| POST sending valid masked token, matching session/cookie | **Passes CSRF layer** | Not guaranteed; plain does not decode XOR |
| POST sending raw token directly from cookie | Typically **403** due to missing masking | Passes CSRF if token matches repository |
| POST sending another session's token **with WebSession repository** | Rejected | Rejected |
| POST header mismatching cookie token with CookieServerCsrfTokenRepository | Rejected | Rejected |
| Form POST fails after login/logout | Check whether token was revoked and re-fetch | Check whether token was revoked and re-fetch |
| CORS preflight `OPTIONS` | No CSRF token needed by default | No CSRF token needed by default |

## 9. Diagnosing Common Post-Upgrade Errors

| Symptom | What to Check | Resolution |
| --- | --- | --- |
| Only after upgrading 5.8 → 6.x, SPA POST returns `403` | Is the SPA sending a **raw cookie token** against the default XOR handler? | Use masked tokens from a view/endpoint, or adopt a plain/hybrid handler deliberately. |
| Page GET succeeds, POST fails with invalid token | Session cookie, expected token, header name, and raw/masked format mismatch | Use the Network tab to compare header/cookie names and token lifecycle; never log full tokens. |
| View token changes on every refresh, yet POST still works | XOR handler generates random masking per request | Usually expected behavior; do not use masked values to detect session rotation. |
| Reading raw token directly from repository to render form | Bypassed XOR handler; form submits raw token | Read `Mono<CsrfToken>` exposed in `ServerWebExchange`. |
| `CsrfToken.class.getName()` returns `null` | Wrong security chain, imported Servlet class, or filter has not run yet | Check `web.server.csrf` package and `WebFilter` ordering. |
| Form receives no token | `Mono<CsrfToken>` was never consumed | Use `map`/`flatMap`/view integration; avoid manual `subscribe()`. |
| Cookie has raw token, yet header is missing | Browser sends cookies automatically; frontend did not attach header | Configure the client to add `X-XSRF-TOKEN`, or use a masked token from an endpoint. |
| `POST` never reaches server due to preflight | CORS does not allow the header/origin/credentials | Configure CORS separately; `OPTIONS` does not need a CSRF token under the default matcher. |
| Importing XOR class fails to compile on Spring Security 5.7 | WebFlux handler was introduced in 5.8 | Use 5.7-compatible APIs or align dependency BOM before applying examples. |
| Tests pass with `csrf()`, yet browser gets `403` | Mock CSRF does not exercise the full raw/masked/cookie lifecycle | Add real HTTP tests from GET token → POST with cookies/headers. |

**Effective investigation order:** check runtime version → active `SecurityWebFilterChain` → request handler type → repository token source → consumed exchange attribute token → POST header/form + cookie → `CsrfWebFilter` failure handling. Distinguish CSRF `403` from authorization `403`. Never log token values, session IDs, or secret cookie contents.

## 10. Upgrade Lab Exercise

1. In a WebFlux **5.8** setup with the default plain handler, create `GET /csrf` and `POST /profile`. Submit a valid raw token and record the result.
2. Switch the handler to `XorServerCsrfTokenRequestAttributeHandler` on the same 5.8 setup; observe the token from GET changing and verify POST succeeds only when sending the masked form.
3. Compare against the equivalent **6.x/7.x** setup where XOR is the default. Remove the explicit XOR configuration and rerun the scenarios.
4. Add `CookieServerCsrfTokenRepository.withHttpOnlyFalse()`, simulating an SPA sending raw `X-XSRF-TOKEN`. Record the `403` on mismatch, then pick **one** fix strategy: masked endpoint, plain handler, or hybrid handler.
5. Test safe GET, POST without token, POST with another session's token using the WebSession repository, POST header mismatching cookie using the cookie repository, login/logout token refresh, browser cookie policies, and CORS preflight. Summarize results by version, **without** recording real tokens in the report.

**Core takeaways:** `XorServerCsrfTokenRequestAttributeHandler` was introduced in **5.8** and became **the default in 6.0**; 7.x documentation continues using XOR. The token in the exchange is a `Mono<CsrfToken>` and can be masked differently across requests when exposed to views. The handler decodes masked tokens back to raw for `CsrfWebFilter`, whereas an SPA reading raw cookies requires an explicit compatibility strategy. This is one of several HTTP defense layers applied alongside authentication, session protection, CORS, CSP, and security headers.

## Official Documentation

- [Spring Security 7.0 – CSRF for WebFlux, Configure ServerCsrfTokenRequestHandler](https://docs.spring.io/spring-security/reference/7.0/reactive/exploits/csrf.html)
- [Spring Security – XorServerCsrfTokenRequestAttributeHandler Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/XorServerCsrfTokenRequestAttributeHandler.html)
- [Spring Security – ServerCsrfTokenRequestAttributeHandler Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/ServerCsrfTokenRequestAttributeHandler.html)
- [Spring Security – CsrfWebFilter Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/CsrfWebFilter.html)
- [Spring Security 5.8 – Reactive CSRF API](https://docs.spring.io/spring-security/site/docs/5.8.x/api/org/springframework/security/web/server/csrf/package-summary.html)
- [Spring Security 5.7 – ServerHttpSecurity API](https://docs.spring.io/spring-security/site/docs/5.7.0/api/org/springframework/security/config/web/server/ServerHttpSecurity.html)
