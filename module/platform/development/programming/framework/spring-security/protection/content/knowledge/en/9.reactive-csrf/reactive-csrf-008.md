# Exposing the Token to Views or Client Responses

> **Chapter:** Reactive CSRF  
> **Scope:** Spring Security for **Spring WebFlux** (Reactive), covering `CsrfWebFilter`, `ServerWebExchange`, `Mono<CsrfToken>`, and `SecurityWebFilterChain`.  
> **Learning Outcome:** Learners can supply CSRF tokens to HTML forms, meta tags, JavaScript/SPAs, and HTTP responses; choose the right approach, preserve the session, and test the full GET → POST flow.

In the `SPRING_SECURITY_HTTP_PROTECTION` module, learners apply Spring Security's HTTP and browser defense layers, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. The module covers both Servlet and Reactive, along with web attack tests and deployment configuration conflicts. This article answers the question: **once Spring Security manages the CSRF token, how do you deliver that token to legitimate clients so state-changing requests are verified?**

## 1. Principle: The Client Must Explicitly Send the Token

An authenticated browser normally attaches session cookies automatically when visiting the matching website. An attacker-controlled page can exploit this to trigger state-changing requests. To prevent **Cross-Site Request Forgery (CSRF)**, the server requires a **token that the client explicitly places into a form parameter or header**; browsers do not add that field automatically like cookies.

Therefore, "exposing the token to a view or client response" is only **the first half** of the verification loop:

1. The server retrieves the CSRF token from `CsrfWebFilter`'s pipeline and **outputs it to the legitimate UI** (form, meta tag, JSON, or response header).
2. The client preserves the associated cookie/session and **includes that exact received token** in `POST`, `PUT`, `PATCH`, or `DELETE` requests.
3. `CsrfWebFilter` uses the repository and request handler to compare the client-submitted token with the expected token; missing or invalid tokens are blocked, typically with `403 Forbidden`.

The browser automatically sending a **session cookie** or **`XSRF-TOKEN` cookie** does not mean it sent the CSRF token in a form/header. A request with cookies but without the explicitly submitted token can still fail with `403`.

| Where Token Is Exposed | How Does the Client Use It? | Best Suited For |
| --- | --- | --- |
| Hidden input in HTML form | Browser submits `_csrf` field with the form POST | Server-rendered pages, Thymeleaf |
| Meta tag in HTML | JavaScript reads meta tag and attaches token to request header | HTML pages making fetch/AJAX calls |
| JSON from `GET /csrf` | JavaScript reads `token` and `headerName` and sends header | SPAs, frontend APIs |
| HTTP response header | Client reads header token and uses it in subsequent requests | Custom clients, header-aware frontends |
| `XSRF-TOKEN` cookie | JavaScript reads cookie and sets `X-XSRF-TOKEN` header | SPAs using cookie repository and compatible request handler |

None of these options replace authentication, authorization, HTTPS, CORS, CSP, or session protection.

## 2. Obtaining the Token from the Right Source in WebFlux

In **WebFlux**, `CsrfWebFilter` provides a **`Mono<CsrfToken>`** publisher via `ServerWebExchange.getAttributes()` under key `CsrfToken.class.getName()`:

```java
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

// Placed in a controller or filter running after CsrfWebFilter.
Mono<CsrfToken> csrfPublisher =
    exchange.getAttribute(CsrfToken.class.getName());
```

This is Reactive's `org.springframework.security.web.server.csrf.CsrfToken`, distinct from Servlet's `org.springframework.security.web.csrf.CsrfToken`. The exchange attribute value is a **`Mono<CsrfToken>`, not an already-computed `CsrfToken`**. If the request bypassed the CSRF filter, was handled by a different chain, or CSRF is disabled, the attribute may be `null`.

`Mono` is **lazy**. On a GET that renders no form, there is no need to subscribe to the token yet. When a view/controller needs the token, you must **wire the publisher into the response pipeline** so WebFlux subscribes: for example, `return csrfPublisher.map(...)` or `return csrfPublisher.then()`. For new tokens, `CsrfWebFilter` is responsible for generating and saving them in the repository upon subscription.

**Take the token processed by the request handler, not the raw token directly from the repository for display.** Since Spring Security 6, `XorServerCsrfTokenRequestAttributeHandler` is the default, exposing an **XOR-masked** token value to mitigate BREACH risk. The raw token stored in the repository and the displayed token can differ. The client sends back **the exact string exposed by the handler**, and the handler decodes it before the filter compares.

```mermaid
sequenceDiagram
    participant Browser as Browser
    participant Filter as CsrfWebFilter
    participant Repo as ServerCsrfTokenRepository
    participant Handler as ServerCsrfTokenRequestHandler
    participant View as Controller / View

    Browser->>Filter: GET /profile/edit or GET /csrf
    Filter->>Handler: handle(exchange, Mono<CsrfToken>)
    Handler-->>View: Exchange attribute containing Mono<CsrfToken>
    View->>View: Consume publisher in response pipeline
    View->>Repo: Load or generate / save token as needed
    Repo-->>View: Expected token via request handler
    View-->>Browser: HTML / JSON / header containing exposed token
    Browser->>Filter: POST /profile + cookie + client token
    Filter->>Repo: Fetch expected token
    Filter->>Handler: resolveCsrfTokenValue(exchange, expected)
    Handler-->>Filter: Actual token with masking decoded if applicable
    alt Token valid
        Filter->>View: Allow request to continue
    else Missing or invalid
        Filter-->>Browser: 403 Forbidden
    end
```

### Security Configuration Used Throughout This Article

The following sections assume a Spring WebFlux app protecting `POST /profile` while allowing access to token-issuing endpoints:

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
                .pathMatchers("/assets/**", "/login", "/csrf",
                    "/csrf/header", "/csrf/bootstrap")
                    .permitAll()
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .build();
    }
}
```

`csrf(Customizer.withDefaults())` simply makes intent explicit: CSRF is **enabled by default**. With this configuration, the default repository is `WebSessionServerCsrfTokenRepository`. Keep the same session cookie between fetching the token and submitting the POST. The controller examples are presented as alternative integration options; you do not need to enable all of them in one app.

## 3. Option 1 — Thymeleaf Automatically Adds the Token to HTML Forms

When using Thymeleaf with proper Spring Security/WebFlux integration, `RequestDataValueProcessor` / `CsrfRequestDataValueProcessor` can **automatically add a hidden CSRF input** to forms using unsafe HTTP methods. This requires the least code in a server-rendered app.

```java
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;

@Controller
class ProfilePageController {
    @GetMapping("/profile/edit")
    String edit() {
        return "profile-edit"; // Thymeleaf template name.
    }
}
```

`profile-edit.html`:

```html
<form th:action="@{/profile}" method="post">
  <label>Display Name
    <input type="text" name="displayName"/>
  </label>
  <button type="submit">Update</button>
</form>
```

When CSRF integration is active, the **rendered HTML** may include an additional input equivalent to:

```html
<input type="hidden" name="_csrf" value="server-rendered-token"/>
```

The string in the example is **an illustration of rendered HTML**, not a token to hardcode. In Spring Security 6+, the rendered token may be **masked**, so it can change across page loads while remaining valid.

To verify yourself, open Developer Tools → Elements/Network and inspect the actual returned HTML. A template with `th:action` does not guarantee the token will appear if the engine is not properly integrated with Spring Security.

## 4. Option 2 — Explicitly Putting the Token into the Model or Request Attribute

Not every view engine automatically subscribes to `Mono<CsrfToken>` or uses `CsrfRequestDataValueProcessor`. In that case, the controller can **consume the publisher** and place `CsrfToken` into `Model` under key `_csrf`.

```java
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@Controller
class ExplicitCsrfFormController {

    @GetMapping("/profile/form")
    Mono<String> form(ServerWebExchange exchange, Model model) {
        Mono<CsrfToken> source =
            exchange.getAttribute(CsrfToken.class.getName());

        if (source == null) {
            return Mono.error(new IllegalStateException(
                "CSRF publisher does not exist in exchange"));
        }

        return source.map(token -> {
            model.addAttribute("_csrf", token);
            return "profile-form";
        });
    }
}
```

`profile-form.html`:

```html
<form action="/profile" method="post">
  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}"/>
  <input type="text" name="displayName"/>
  <button type="submit">Save</button>
</form>
```

Using `csrf.getParameterName()` instead of hardcoding `_csrf` supports repositories configured with a custom parameter name. `source.map(...)` ensures the token is resolved when the framework subscribes and is **present in the model before rendering**.

**Avoid rendering the field twice:** If you declare a manual hidden input, verify whether the view engine also injects an input via `th:action`/`RequestDataValueProcessor`. In this example, the form uses plain `action`; token rendering is directly controlled by the template.

### Using `@ControllerAdvice` for Multiple Views

When many HTML controllers need the token, Spring Security shows how to populate the standard `_csrf` exchange attribute using `@ControllerAdvice` and `@ModelAttribute`:

```java
import org.springframework.security.web.reactive.result.view.CsrfRequestDataValueProcessor;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.ControllerAdvice;
import org.springframework.web.bind.annotation.ModelAttribute;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@ControllerAdvice
class CsrfViewAdvice {

    @ModelAttribute
    Mono<CsrfToken> csrfToken(ServerWebExchange exchange) {
        Mono<CsrfToken> source =
            exchange.getAttribute(CsrfToken.class.getName());

        if (source == null) {
            return Mono.empty();
        }

        return source.doOnNext(token ->
            exchange.getAttributes().put(
                CsrfRequestDataValueProcessor.DEFAULT_CSRF_ATTR_NAME,
                token));
    }
}
```

`doOnNext` merely **attaches an action** to run when the token is emitted; it **does not subscribe itself**. `@ModelAttribute` returns the publisher for Spring WebFlux to resolve during the model/view lifecycle. The `CsrfRequestDataValueProcessor.DEFAULT_CSRF_ATTR_NAME` key corresponds to `_csrf`, used to inject tokens into hidden inputs for matching forms.

Scope the advice to the controllers/views that actually need it: an overly broad advice can cause requests without forms to consume the CSRF publisher, increasing session reads/creations. Do not mix both advice and manual controller token insertion unintentionally.

## 5. Option 3 — Meta Tags: Embedding the Token in HTML for JavaScript

An HTML page that both renders forms and sends `fetch`/AJAX calls can expose the token and **header name** as meta tags. Assuming `_csrf` was placed in the model per Option 2, inside Thymeleaf's `<head>`:

```html
<head>
  <meta name="_csrf" th:content="${_csrf.token}"/>
  <meta name="_csrf_header" th:content="${_csrf.headerName}"/>
</head>
```

Same-origin JavaScript can read those values and attach them to HTTP headers:

```javascript
const token = document.querySelector('meta[name="_csrf"]')?.content;
const headerName = document.querySelector('meta[name="_csrf_header"]')?.content;

if (!token || !headerName) {
  throw new Error("Page was not rendered with CSRF meta tags");
}

const response = await fetch("/profile", {
  method: "POST",
  credentials: "same-origin",
  headers: {
    [headerName]: token,
    "Content-Type": "application/json"
  },
  body: JSON.stringify({ displayName: "Lan" })
});
if (!response.ok) {
  throw new Error("Failed to update profile");
}
```

With the session repository configuration, the session cookie must still accompany the POST. **Meta tags live in the HTML response**; the browser does not read them to add headers automatically. The JavaScript snippet performs that step.

In particular, never put CSRF tokens in URLs or query strings: URLs easily leak into browser history, server logs, analytics, or `Referer` headers. HTML responses containing tokens must also control caching and prevent XSS.

## 6. Option 4 — `GET /csrf` JSON Endpoint for SPAs and API Clients

When the frontend primarily communicates via JSON, you can return the token from a dedicated endpoint. This endpoint lets clients fetch the token **on demand**, without forcing every other GET to create a token.

```java
import java.util.Map;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
class CsrfApiController {

    @GetMapping("/csrf")
    Mono<ResponseEntity<Map<String, String>>> csrf(ServerWebExchange exchange) {
        Mono<CsrfToken> source =
            exchange.getAttribute(CsrfToken.class.getName());

        if (source == null) {
            return Mono.error(new IllegalStateException(
                "CSRF has not been applied to this request"));
        }

        return source.map(token -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of(
                "token", token.getToken(),
                "headerName", token.getHeaderName(),
                "parameterName", token.getParameterName()
            )));
    }
}
```

Example response:

```json
{
  "token": "token-value-for-next-request",
  "headerName": "X-CSRF-TOKEN",
  "parameterName": "_csrf"
}
```

This is an **example value**; real tokens are generated in the Spring Security pipeline. If the repository is `CookieServerCsrfTokenRepository`, the default header name may be `X-XSRF-TOKEN`. Therefore, use the `headerName` value from the response.

Same-origin client:

```javascript
const tokenResponse = await fetch("/csrf", {
  credentials: "same-origin",
  cache: "no-store"
});
if (!tokenResponse.ok) throw new Error("Failed to load CSRF token");
const csrf = await tokenResponse.json();

const response = await fetch("/profile", {
  method: "POST",
  credentials: "same-origin",
  headers: {
    [csrf.headerName]: csrf.token,
    "Content-Type": "application/json"
  },
  body: JSON.stringify({ displayName: "Lan" })
});
if (!response.ok) throw new Error("Request failed");
```

**Why does `map` matter?** Returning `source.map(...)` ensures the token is resolved within the exact publisher WebFlux uses to produce the response. If a new token must be saved into the session or a cookie, that work has a chance to finish before the response is emitted. Never call `source.subscribe(...)` and return an independent `Mono.just(...)`, because the response could be sent before the token or cookie is ready.

**Note when `GET /csrf` has `permitAll`:** unauthenticated clients can fetch a token for an anonymous session. CSRF tokens are **not authentication secrets**; being allowed to fetch a token grants no authorization to modify data. When authentication or the session changes, the client may need to fetch a new token before the next unsafe request. Never allow untrusted origins to read the JSON token via CORS.

## 7. Option 5 — Exposing the Token in an HTTP Response Header

A client may prefer reading the token directly from the **response header** of a GET endpoint:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
class CsrfHeaderController {

    @GetMapping("/csrf/header")
    Mono<ResponseEntity<Void>> csrfHeader(ServerWebExchange exchange) {
        Mono<CsrfToken> source =
            exchange.getAttribute(CsrfToken.class.getName());

        if (source == null) {
            return Mono.error(new IllegalStateException(
                "CSRF publisher does not exist"));
        }

        return source.map(token -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .header(token.getHeaderName(), token.getToken())
            .<Void>build());
    }
}
```

With `WebSessionServerCsrfTokenRepository`, the response will contain `X-CSRF-TOKEN`; with the cookie repository, the default token header name is `X-XSRF-TOKEN`. You can inspect it in Developer Tools → Network → Response Headers.

Example client knowing the header name in advance:

```javascript
const response = await fetch("/csrf/header", {
  credentials: "same-origin",
  cache: "no-store"
});
if (!response.ok) throw new Error("Failed to get CSRF header");

const csrfToken = response.headers.get("X-CSRF-TOKEN");
if (!csrfToken) throw new Error("CSRF header is missing");

await fetch("/profile", {
  method: "POST",
  credentials: "same-origin",
  headers: { "X-CSRF-TOKEN": csrfToken }
});
```

The final JavaScript snippet assumes the **default session repository** with header name `X-CSRF-TOKEN`. If you change the repository or call `setHeaderName(...)`, update the header name accordingly. For cross-origin frontends, JavaScript can only read custom response headers when CORS configures `Access-Control-Expose-Headers` appropriately. **Only expose tokens to genuinely trusted origins**; control CORS request headers, credentials, and cookies separately.

Do not write the token into HTTP headers on **every** response unnecessarily. Issuing tokens via dedicated endpoints helps limit caching, avoids leaking tokens on unrelated responses, and makes the flow easier to test.

## 8. Option 6 — Cookie for SPAs: Only Use When Client and Handler Are Compatible

`CookieServerCsrfTokenRepository` puts the **expected raw token** into the `XSRF-TOKEN` cookie. Some frontends read that cookie and explicitly send the raw token in the `X-XSRF-TOKEN` header. This differs from JSON/meta/header endpoints that return the token processed by the request handler.

Simple configuration example for an SPA intentionally using a **raw cookie token**:

```java
import org.springframework.security.web.server.csrf.CookieServerCsrfTokenRepository;
import org.springframework.security.web.server.csrf.ServerCsrfTokenRequestAttributeHandler;

// Replace .csrf(Customizer.withDefaults()) in SecurityWebFilterChain with:
.csrf(csrf -> csrf
    .csrfTokenRepository(CookieServerCsrfTokenRepository.withHttpOnlyFalse())
    .csrfTokenRequestHandler(new ServerCsrfTokenRequestAttributeHandler())
)
```

In that configuration:

- `withHttpOnlyFalse()` lets JavaScript read the `XSRF-TOKEN` cookie. When direct cookie reading is unnecessary, keep `HttpOnly`.
- The plain request handler accepts **raw tokens** from headers, but **removes the default XOR masking against BREACH** introduced in Spring Security 6. Weigh this trade-off carefully, especially if the app also renders compressed HTML responses containing tokens.
- The `XSRF-TOKEN` cookie does not automatically create the `X-XSRF-TOKEN` request header. JavaScript or a frontend library must add the header. Never assume automatic cookie transmission skips this step.

If you want to preserve the default XOR behavior, fetch the **masked token** via a view, meta tag, or `GET /csrf` as shown in earlier sections and send that exact value; do not substitute the raw token from the cookie. For apps with both HTML forms and an SPA sending raw cookie headers, you can design a hybrid handler; however, you must clearly specify raw vs. masked headers and test both paths.

**Cookie bootstrap and deferred tokens:** When no token cookie exists yet, Spring Security may only write `Set-Cookie` when the publisher is subscribed. A GET endpoint that simply triggers the publisher:

```java
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
class CsrfCookieBootstrapController {

    @GetMapping("/csrf/bootstrap")
    Mono<Void> bootstrap(ServerWebExchange exchange) {
        Mono<CsrfToken> source =
            exchange.getAttribute(CsrfToken.class.getName());
        if (source == null) {
            return Mono.error(new IllegalStateException("Missing CSRF publisher"));
        }
        return source.then();
    }
}
```

`source.then()` subscribes to the source when WebFlux processes the response and discards the token value; a standalone `Mono.empty()` **does not execute the source's work**. When using this endpoint, permit `GET /csrf/bootstrap` in `authorizeExchange` and ensure cookie `Path`/`Domain`/`SameSite`/`Secure` attributes match your deployment.

## 9. Test Scenarios from GET to POST

### 9.1. Unit Testing the JSON Endpoint with `StepVerifier`

Before testing the full security stack, you can test `CsrfApiController` directly with a mock exchange. This test verifies **reading the right exchange attribute and returning the token in the response**, without replacing `CsrfWebFilter` tests.

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.security.web.server.csrf.DefaultCsrfToken;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.*;

class CsrfApiControllerTest {
    @Test
    void emitsTokenAndHeaderNameWithoutCaching() {
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("/csrf"));

        CsrfToken provided = new DefaultCsrfToken(
            "X-CSRF-TOKEN", "_csrf", "example-token");
        exchange.getAttributes().put(
            CsrfToken.class.getName(), Mono.just(provided));

        StepVerifier.create(new CsrfApiController().csrf(exchange))
            .assertNext(result -> {
                assertEquals(200, result.getStatusCode().value());
                assertEquals("no-store", result.getHeaders().getCacheControl());
                assertNotNull(result.getBody());
                assertEquals("example-token", result.getBody().get("token"));
                assertEquals(
                    "X-CSRF-TOKEN", result.getBody().get("headerName"));
            })
            .verifyComplete();
    }

    @Test
    void reportsMissingCsrfAttribute() {
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("/csrf"));

        StepVerifier.create(new CsrfApiController().csrf(exchange))
            .expectError(IllegalStateException.class)
            .verify();
    }
}
```

In this test, `example-token` is only mock data. Real masking behavior is governed by `CsrfWebFilter`'s request handler on requests passing through the security chain.

### 9.2. Integration Tests with `WebTestClient`

With `spring-security-test`, `WebTestClient` bound to the real application context with `springSecurity()` lets us test both directions:

```java
// Excerpted test bodies; POST /profile must exist and return 2xx
// when the request is authenticated and CSRF is valid.
// Static imports: SecurityMockServerConfigurers.mockUser, csrf.

client.mutateWith(mockUser())
    .post().uri("/profile")
    .exchange()
    .expectStatus().isForbidden();

client.mutateWith(mockUser()).mutateWith(csrf())
    .post().uri("/profile")
    .exchange()
    .expectStatus().is2xxSuccessful();
```

The `csrf()` helper is convenient, yet **it does not test the cookie jar or tokens returned from views/JSON/headers**. For this topic, add a stateful HTTP test: GET `/csrf` → capture token and cookies → send cookies and header in POST `/profile` → assert request succeeds. Then test missing header, wrong header, another session's token, and expired session. Never copy tokens or cookies from production logs to construct tests.

### Test Matrix by Token Delivery Mechanism

| Approach | GET/Response Checks | POST Checks |
| --- | --- | --- |
| Thymeleaf auto-injection | HTML contains valid hidden input | Form submits exact field with session cookie |
| Model + manual hidden input | `_csrf` actually holds token; no duplicate fields | Form field matches token name |
| Meta tags | HTML contains `_csrf` and `_csrf_header` | fetch attaches header with exact name |
| JSON `GET /csrf` | Body has `token`, `headerName`; `Cache-Control: no-store` | Header carries returned token, consistent cookie |
| `GET /csrf/header` | Response header holds token, not shared-cached | Client reads header and sends it back |
| Cookie repository | `Set-Cookie: XSRF-TOKEN=...` after bootstrap; valid cookie path | Browser sends cookie and client explicitly sends compatible raw header |

## 10. Symptoms and How to Diagnose Them

| Symptom | Causes to Check | Resolution |
| --- | --- | --- |
| View has a form, yet lacks `_csrf` input | Missing Thymeleaf/`RequestDataValueProcessor` integration or token publisher was not consumed | Inspect actual rendered HTML; add model/advice or manual input properly. |
| Form has two `_csrf` hidden inputs | Using both auto-injection and manual input simultaneously | Choose one insertion method and verify field values on POST. |
| `exchange.getAttribute(CsrfToken.class.getName())` is `null` | Request hit another chain, CSRF filter skipped, or Servlet class imported by mistake | Inspect `SecurityWebFilterChain` and the `web.server.csrf` package. |
| JSON endpoint returns token, yet POST gets `403` | Client omitted cookie, used another session's token, stale token after login, or raw sent instead of masked | Check same session across GET/POST, header name, and XOR handler. |
| Response sets `XSRF-TOKEN`, yet JavaScript cannot read it | Cookie is `HttpOnly`, or different `Path`/`Domain` | Decide token source: read via endpoint to keep HttpOnly, or configure cookie intentionally. |
| `XSRF-TOKEN` cookie is present, yet POST still gets `403` | Token not placed in `X-XSRF-TOKEN`, or raw cookie mismatches XOR handler | Add the right header; align raw/masked strategy. |
| Cross-origin frontend cannot read custom response header | Response header not exposed via CORS or origin disallowed | Configure `Access-Control-Expose-Headers` for trusted origins, alongside credentials/cookies. |
| `POST` never happens; only `OPTIONS` fails | CORS preflight rejects the CSRF header | Inspect `Access-Control-Allow-Headers` and origin policy; never disable CSRF to fix CORS. |
| After login/logout, form/SPA using old token gets `403` | Token/session was revoked or rotated | Issue a new token for the current session; avoid caching tokens long-term. |
| Form returns token, yet browser redirects before POST | Incompatible `SameSite`/`Secure`/`Path` cookie attributes or auth rotated session | Trace redirect sequence, `Set-Cookie`, and actual sent cookies in Network tab. |
| Token leaked in logs or caches | Token response cached unintentionally | Use `Cache-Control: no-store` on endpoints, avoid logging tokens, and harden caches/proxies. |

**Recommended diagnostic workflow:** verify GET actually outputs the token → whether the token came from the request handler or raw repository → whether the publisher was subscribed → which cookies the response sent → whether POST carries the same cookie/session → whether header/form name and raw/masked format match the handler → whether `403` came from CSRF or authorization. Record HTTP method and status, never token values or session IDs.

## 11. Choosing a Token Delivery Approach by Architecture

| Architecture | Typically Suitable Choice | Reason |
| --- | --- | --- |
| WebFlux + Thymeleaf forms | Let Thymeleaf/Spring Security inject tokens automatically | Minimal boilerplate and standard integration. |
| Other view engine or full form control needed | Consume `Mono` and place `_csrf` into model | Direct control over hidden input name and value. |
| SSR HTML with heavy AJAX | Meta tags using handler-processed token | JavaScript reads header name and token from same-origin HTML. |
| Same-origin JSON SPA | `GET /csrf` returning token + headerName, uncached | Cleanly separates token fetch from unsafe requests; easy to test. |
| HTTP client handling headers directly | GET endpoint returning token in response header | Avoids JSON body, though client must know header name. |
| SPA designed around cookie tokens | `CookieServerCsrfTokenRepository` and compatible handler | Fits frontend libraries reading cookies, but requires explicit raw/XOR and cookie policy choices. |

**Overarching principle:** Expose tokens only to legitimate clients, pick the delivery channel that suits the client type, and keep cookies/sessions and raw/masked format consistent with the request handler. CSRF tokens do not grant permissions; authentication/authorization, XSS prevention, CORS, CSP, HTTPS, HSTS, and session protection must all be configured independently.

## 12. Hands-on Practice

1. Use a WebFlux app with `GET /profile/edit`, `GET /csrf`, and `POST /profile`. Render the token first via Thymeleaf auto-injection and then via manual model injection; inspect the HTML and POST requests.
2. Add meta tags and send a fetch JSON call. Intentionally omit the CSRF header and observe `403`; restore the header to confirm the request passes the filter.
3. Test the JSON and response-header endpoints. Verify `Cache-Control: no-store`, cookie persistence between both requests, and updated header names when customizing the repository.
4. Switch to the cookie repository in a test environment. Compare `Set-Cookie` on GET with `Cookie` on the next request; try sending the cookie without the header and analyze the `403`.
5. On Spring Security 6+, test both the default XOR handler and the plain handler. Observe the exposed token, how the client sends it, and the BREACH protection trade-off; never put real tokens in your report.

After completing this lab, learners should be able to explain **why `Mono<CsrfToken>` must be consumed to emit a token, why `_csrf` in the model differs from the exchange attribute, and why a GET returning a valid token is not enough if the POST does not explicitly send the token in the same session**.

## Official Documentation

- [Spring Security — CSRF for WebFlux, Include the CSRF Token](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Security — CsrfWebFilter API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/CsrfWebFilter.html)
- [Spring Security — ServerCsrfTokenRequestHandler API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/ServerCsrfTokenRequestHandler.html)
- [Spring Security — CsrfRequestDataValueProcessor API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/reactive/result/view/CsrfRequestDataValueProcessor.html)
- [Spring Security — CookieServerCsrfTokenRepository API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/CookieServerCsrfTokenRepository.html)
- [Spring Security — Reactive CSRF testing](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html)
