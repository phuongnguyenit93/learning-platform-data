# Receiving Tokens from Supported Headers or Parameters

> **Chapter:** Reactive CSRF  
> **Focus:** How Spring Security WebFlux reads the actual CSRF token from HTTP headers or form parameters; distinguishing JSON, multipart, raw tokens, and XOR-masked tokens; testing and error handling.

In the `SPRING_SECURITY_HTTP_PROTECTION` module, learners apply Spring Security's HTTP and browser defense layers: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection, for both Servlet and Reactive stacks. This article focuses on **WebFlux/Reactive**: when a `POST`, `PUT`, `PATCH`, or `DELETE` request reaches the application, **where does Spring Security look for the CSRF token**, when are headers vs. form parameters supported, and why can a request containing `_csrf` still receive `403 Forbidden`?

## 1. Why Token Placement in the HTTP Request Matters

When a user is logged in via cookies/sessions, the browser can automatically attach cookies to requests sent to the application even when initiated by a malicious website. To prevent **Cross-Site Request Forgery (CSRF)**, the application requires an additional **token explicitly sent by the client** in a form or header, rather than relying solely on authentication cookies.

Two values must be distinguished:

- **Expected token:** The expected token generated/stored by `ServerCsrfTokenRepository`, typically in `WebSession` or in the `XSRF-TOKEN` cookie when using the cookie repository.
- **Actual token:** The token explicitly submitted by the frontend in an HTTP header or form parameter; `ServerCsrfTokenRequestHandler` extracts this value so `CsrfWebFilter` can compare it against the expected token.

Merely having the `XSRF-TOKEN` cookie on the request **does not mean** the actual token was provided. Cookies are sent automatically by the browser; JavaScript or an HTML form must send the token through a channel supported by the handler. For requests requiring CSRF protection, missing or mismatched tokens are blocked before reaching the controller.

```mermaid
flowchart TD
    A["POST, PUT, PATCH, or DELETE"] --> B["CsrfWebFilter requires CSRF"]
    B --> C["Repository supplies expected token"]
    C --> D["Request handler reads actual token"]
    D --> E{"Token present in header/form?"}
    E -- "No" --> F["403 Forbidden"]
    E -- "Yes" --> G["Decode XOR if applicable"]
    G --> H{"Does actual match expected?"}
    H -- "Yes" --> I["Proceed through security chain"]
    H -- "No" --> F
```

**`CsrfWebFilter` makes the decision to block or allow.** The repository holds the expected token, and the request handler resolves the actual token. HTTP methods such as `GET`, `HEAD`, `OPTIONS`, and `TRACE` do not require a token under the default CSRF matcher, though GET endpoints must genuinely never mutate data.

## 2. Token Resolution API: `ServerCsrfTokenRequestHandler`

In WebFlux, `ServerCsrfTokenRequestHandler` extends `ServerCsrfTokenRequestResolver`; the core contract can be read in abbreviated form:

```java
public interface ServerCsrfTokenRequestResolver {
    Mono<String> resolveCsrfTokenValue(
        ServerWebExchange exchange, CsrfToken expected);
}

public interface ServerCsrfTokenRequestHandler
        extends ServerCsrfTokenRequestResolver {
    void handle(ServerWebExchange exchange, Mono<CsrfToken> token);
}
```

`resolveCsrfTokenValue` returns a `Mono<String>` holding the actual token, or `Mono.empty()` if no valid token can be resolved. `Mono.empty()` does **not** mean CSRF verification passed. `handle` exposes the `Mono<CsrfToken>` publisher to the application/views via an exchange attribute; it does not directly return `403`.

Two built-in handlers to know:

| WebFlux Handler | How It Handles Tokens from Header/Form | Usage |
| --- | --- | --- |
| `ServerCsrfTokenRequestAttributeHandler` | Reads the token from **HTTP headers or form data**, preserving the raw value. | When accepting raw tokens after evaluating the trade-off of disabling masking. |
| `XorServerCsrfTokenRequestAttributeHandler` | Reads header/form and **decodes XOR-masked tokens** into raw tokens. | **Default since Spring Security 6.0**, providing BREACH protection. |

Both classes live in `org.springframework.security.web.server.csrf`. Never mistakenly import Servlet's `CsrfTokenRequestHandler` or `XorCsrfTokenRequestAttributeHandler`.

### Actually Supported Sources

| Where Token Is Sent | Recognized by Standard Handlers? | Notes |
| --- | --- | --- |
| HTTP header named `csrfToken.getHeaderName()` | **Yes** | Suits `fetch`, JSON, SPAs, and uploads. |
| Form field `csrfToken.getParameterName()` in `application/x-www-form-urlencoded` body | **Yes** | Standard path for HTML form POSTs. |
| Form field in `multipart/form-data` | **Opt-in** | `setTokenFromMultipartDataEnabled(true)`, **disabled by default**. |
| `"_csrf"` property inside a JSON body | **No by default** | Handlers do not parse JSON to find tokens. Use a header. |
| `XSRF-TOKEN` cookie carried automatically on request | **Not an actual token** | Used by the cookie repository as the expected-token source; header/form is still required. |
| Query string `?_csrf=...` | **Not a guaranteed standard form source** | Avoid passing tokens in URLs since they leak into logs, history, and `Referer`. |

Headers and form parameters are **two ways to carry the same logical token value**, not two independent security layers. If both are sent with differing values, do not design your app around an implicit precedence order; pick one consistent token location per client type and test against your exact library version.

## 3. Where Do Header and Parameter Names Come From?

`CsrfToken` provides:

```java
csrfToken.getToken();         // The token value.
csrfToken.getHeaderName();    // The header name the client must send.
csrfToken.getParameterName(); // The field name in forms.
```

| Reactive Repository | Default Header | Default Form Field | Where Expected Token Is Stored |
| --- | --- | --- | --- |
| `WebSessionServerCsrfTokenRepository` (**default**) | `X-CSRF-TOKEN` | `_csrf` | `WebSession` attribute |
| `CookieServerCsrfTokenRepository` | `X-XSRF-TOKEN` | `_csrf` | `XSRF-TOKEN` cookie |

Do not hardcode a header name belonging to a **different** repository than the one configured. For instance, using the session repository while the frontend sends `X-XSRF-TOKEN` will fail with `403` even if the token value looks right, because the resolver is looking for `X-CSRF-TOKEN`.

When customizing:

```java
import org.springframework.security.web.server.csrf.WebSessionServerCsrfTokenRepository;

var repository = new WebSessionServerCsrfTokenRepository();
repository.setHeaderName("X-APP-CSRF");
repository.setParameterName("_app_csrf");

// Inside ServerHttpSecurity builder:
.csrf(csrf -> csrf.csrfTokenRepository(repository))
```

This is a **configuration snippet**, not standalone Java code. After renaming, forms must submit `_app_csrf` and AJAX calls must send `X-APP-CSRF`. Changing the header name does not automatically change the session attribute name storing the token.

## 4. Standard Spring Security WebFlux Configuration

CSRF is enabled by default for WebFlux; the example below makes the configuration and token-issuing endpoint explicit:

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

`csrf(Customizer.withDefaults())` merely states intent explicitly: CSRF is already enabled by default. `permitAll()` on `GET /csrf` lets clients fetch tokens, yet **does not disable CSRF** on `POST /login` or data-modifying requests. Authentication and authorization still operate independently.

In Spring Security 6+, the default configuration uses `WebSessionServerCsrfTokenRepository` and `XorServerCsrfTokenRequestAttributeHandler`. On Spring Security 5.8, the default request handler is the plain handler; keep this difference in mind when upgrading.

## 5. Receiving Tokens from HTTP Headers — The JSON/AJAX Case

For APIs accepting JSON, the CSRF token belongs in a **request header**. `Content-Type: application/json` does not turn a `"_csrf"` property inside a JSON body into a form field for the CSRF resolver.

### 5.1. GET Endpoint Returning the Token in Handler-Exposed Format

In WebFlux, `CsrfWebFilter` exposes `Mono<CsrfToken>` under the exchange attribute key `CsrfToken.class.getName()`. Views/controllers should read **this publisher**, rather than reading the raw token directly from the repository, because the default XOR handler may emit a masked token.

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
    record CsrfView(String headerName, String parameterName, String token) {}

    @GetMapping("/csrf")
    Mono<ResponseEntity<CsrfView>> csrf(ServerWebExchange exchange) {
        Mono<CsrfToken> publisher =
            exchange.getAttribute(CsrfToken.class.getName());
        if (publisher == null) {
            return Mono.error(new IllegalStateException(
                "CSRF filter has not exposed a token on exchange"));
        }

        return publisher.map(token -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new CsrfView(
                token.getHeaderName(),
                token.getParameterName(),
                token.getToken())));
    }
}
```

`map` ensures token loading/generation/saving occurs inside the pipeline subscribed by WebFlux. If a new token must be saved to the session or cookie, that operation participates in the HTTP lifecycle. Never call `publisher.subscribe()` manually and return a response before saving finishes.

### 5.2. Sending JSON via `fetch` with the Token in the Header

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
    "Content-Type": "application/json",
    [csrf.headerName]: csrf.token
  },
  body: JSON.stringify({ displayName: "Lan" })
});
if (!response.ok) throw new Error("Failed to update profile");
```

The matching session/token cookie must be retained across both GET and POST. A CSRF header is not proof that the user is logged in; after passing CSRF, the request is still subject to authentication and authorization.

Example that is **not supported by default** (because the token is only placed inside the JSON body):

```http
POST /profile HTTP/1.1
Content-Type: application/json

{"displayName":"Lan","_csrf":"token-from-server"}
```

`ServerCsrfTokenRequestAttributeHandler` does not parse the JSON `_csrf` field to verify the request. A controller might read JSON **after** the CSRF step; that will not help the request pass the filter. Place the token in a header instead of building a custom resolver that reads the JSON body, which is tricky when the body is a single-consumption Reactive stream.

## 6. Receiving Tokens from Form Parameters

Standard HTML form POSTs send an `application/x-www-form-urlencoded` body. Inside that body, the token field name must match `CsrfToken.getParameterName()`, e.g., `_csrf`.

### 6.1. Controller Providing the Token to Thymeleaf

```java
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@Controller
class ProfileFormController {
    @GetMapping("/profile/edit")
    Mono<String> edit(ServerWebExchange exchange, Model model) {
        Mono<CsrfToken> publisher =
            exchange.getAttribute(CsrfToken.class.getName());
        if (publisher == null) {
            return Mono.error(
                new IllegalStateException("CSRF token publisher not found"));
        }
        return publisher.map(token -> {
            model.addAttribute("_csrf", token);
            return "profile-edit";
        });
    }
}
```

In the `profile-edit.html` template:

```html
<form action="/profile" method="post">
  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}"/>
  <label>Display Name
    <input type="text" name="displayName"/>
  </label>
  <button type="submit">Save</button>
</form>
```

When rendered, an element equivalent to `<input name="_csrf" value="...">` is submitted with the form. The value must come from the handler; **never hardcode a token**. In Spring Security 6+, the value may be a **masked token** decoded by the handler when the POST arrives at the server.

If using Thymeleaf with `th:action`/`CsrfRequestDataValueProcessor`, the framework can **automatically inject** the hidden input. Pick one approach clearly: rely on automatic integration **or** put the token into the model and render the input manually; avoid emitting duplicate `_csrf` fields in the same form.

### 6.2. Form Data Differs from JSON Bodies and Query Strings

| Request | How Token Is Passed | Notes |
| --- | --- | --- |
| `application/x-www-form-urlencoded` | Body contains `_csrf=...` | Supported by handler. |
| HTML form POST with hidden `_csrf` input | Form body | Supported by handler when enctype matches. |
| `application/json` containing `"_csrf"` property | JSON body | Not automatically read by handler. |
| `/profile?_csrf=...` | URL/query | Should not be relied upon; tokens in URLs can leak. |
| `multipart/form-data` containing `_csrf` part | Multipart body | Requires enabling an option to recognize. |

When investigating `403`, open the Network tab to confirm whether the browser is sending **Form Data**, **Request Payload**, or a query string; these three locations are **not equivalent** to the CSRF request handler.

## 7. Multipart: An Intentional Limitation

To read a token from a multipart part, the server may have to **parse the upload body before verifying CSRF**. That consumes resources and could let untrusted clients upload large payloads prior to verification. Therefore, reading tokens from multipart bodies is **disabled by default**.

Spring Security WebFlux supports enabling it explicitly:

```java
import org.springframework.security.web.server.csrf.XorServerCsrfTokenRequestAttributeHandler;

var handler = new XorServerCsrfTokenRequestAttributeHandler();
handler.setTokenFromMultipartDataEnabled(true);

// Inside ServerHttpSecurity builder:
.csrf(csrf -> csrf.csrfTokenRequestHandler(handler))
```

This is a customization snippet, not a standalone Java statement. For JavaScript-enabled frontends, **prefer a header** to avoid enabling multipart parsing solely for the token:

```javascript
const csrf = await fetch("/csrf", {
  credentials: "same-origin"
}).then(response => response.json());

const formData = new FormData();
formData.append("avatar", fileInput.files[0]);

const result = await fetch("/profile/avatar", {
  method: "POST",
  credentials: "same-origin",
  headers: { [csrf.headerName]: csrf.token },
  body: formData
});
if (!result.ok) throw new Error("Upload failed");
```

When sending `FormData` with `fetch`, **do not manually set `Content-Type: multipart/form-data`** because the browser needs to append the `boundary` parameter itself. For plain HTML multipart forms without JavaScript, enable `setTokenFromMultipartDataEnabled(true)` only after evaluating upload limits, server resources, and business requirements. Avoid placing CSRF tokens in query strings to dodge parsing.

## 8. Raw Tokens and XOR Masking When Receiving Headers or Forms

Since Spring Security **6.0**, `XorServerCsrfTokenRequestAttributeHandler` is the default in WebFlux. This handler **masks tokens upon emission** to mitigate **BREACH** risk (inferring reflected secrets via compressed response sizes). When the client returns the masked token in a form or header, the handler decodes it back into the **raw token** for `CsrfWebFilter` to match.

| Step | Token |
| --- | --- |
| Repository holds expected token | Raw token `R` |
| GET renders form or returns JSON | Masked token `M1` |
| Second GET | Masked token `M2`, may differ from `M1` |
| Client sends form/header | Issued `M1` or `M2` |
| XOR handler decodes | Raw token `R` |
| `CsrfWebFilter` compares | Matches against `R` from repository |

Do not verify manually by comparing the masked token string from HTML with the raw token stored in the session or cookie. **Different strings do not mean the token is invalid**; random masking causes the exposed value to vary on each GET.

### 8.1. SPAs Reading Raw Cookies and Sending Headers

`CookieServerCsrfTokenRepository.withHttpOnlyFalse()` allows JavaScript to read the `XSRF-TOKEN` cookie and send the raw token in the `X-XSRF-TOKEN` header. However, the default XOR handler expects a **masked token** emitted by the handler; a raw header can receive `403` even when cookie and header contain the exact same string.

There are two strategies:

1. **Keep XOR:** The client fetches a masked token from `GET /csrf` or a view, then sends that exact value in the header/form.
2. **Accept raw cookie tokens:** Configure the plain handler or a hybrid handler that accepts raw headers. With the plain handler, **XOR/BREACH protection is lost** wherever tokens are emitted into responses; evaluate your application's risk profile.

Example plain handler configuration once you decide to use raw cookie tokens:

```java
import org.springframework.security.web.server.csrf.CookieServerCsrfTokenRepository;
import org.springframework.security.web.server.csrf.ServerCsrfTokenRequestAttributeHandler;

// Replace .csrf(...) inside ServerHttpSecurity builder:
.csrf(csrf -> csrf
    .csrfTokenRepository(CookieServerCsrfTokenRepository.withHttpOnlyFalse())
    .csrfTokenRequestHandler(new ServerCsrfTokenRequestAttributeHandler()))
```

This is an alternative configuration; do not register multiple handlers concurrently for the same request path. For apps with both raw-header SPAs and masked server-rendered forms, design a hybrid handler with explicit rules and test both token formats. Never disable CSRF merely to work around raw/masked errors.

## 9. CORS, Cookies, and Permissions: Three Causes Often Confused with CSRF

### 9.1. CORS Preflight with Cross-Origin Frontends

A request carrying a custom `X-CSRF-TOKEN` or `X-XSRF-TOKEN` header from a different origin may trigger an **`OPTIONS` preflight**. If CORS does not allow the matching origin, HTTP method, header, or credentials, the browser may **never send the actual POST**. This failure is distinct from a `403` caused by a CSRF token.

Check separately:

- Is the frontend same-origin or cross-origin?
- Does the server allow the exact CSRF header in `Access-Control-Allow-Headers`?
- When using cookies, do credentials and `Access-Control-Allow-Origin` specify trusted origins without an unsafe wildcard?
- Is the actual `Cookie` header sent on the POST request?

Never disable CSRF to fix a CORS error. CORS governs cross-origin script access; CSRF protects requests carrying browser-attached credentials. The two mechanisms complement each other.

### 9.2. Out-of-Sync Cookies/Sessions

With `WebSessionServerCsrfTokenRepository`, the same client must send the **matching session cookie** on both the token GET and the POST. With the cookie repository, the POST must carry the **`XSRF-TOKEN` cookie** so the repository can load the expected token, and the frontend must still submit the actual token in a header/form.

`SameSite`, `Secure`, `Path`, `Domain`, login redirects, and `fetch`'s `credentials` setting all govern whether cookies travel with requests. A header valid for an old GET response may no longer match a new session/expected token after timeout or login/logout.

### 9.3. CSRF Tokens Do Not Grant Authorization

A CSRF token is not `Authorization: Bearer ...` and does not prove the user is authorized to modify data. A request that passes CSRF can still receive `401 Unauthorized` or `403 Forbidden` due to authentication or authorization. Identify **which filter rejected the request** before changing handlers, repositories, or CORS.

## 10. Testing the Resolver with Reactor StepVerifier

Unit testing the request handler directly verifies that **the token source is recognized**. Examples use `spring-test`, `spring-security-web`, `reactor-test`, and JUnit 5. We intentionally use the plain handler in the first two tests to isolate token location checking from XOR masking; production can still keep the default XOR handler.

### 10.1. Matching Header Name and Missing Token Case

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.security.web.server.csrf.DefaultCsrfToken;
import org.springframework.security.web.server.csrf.ServerCsrfTokenRequestAttributeHandler;
import reactor.test.StepVerifier;

class CsrfHeaderResolverTest {
    private final ServerCsrfTokenRequestAttributeHandler handler =
        new ServerCsrfTokenRequestAttributeHandler();

    private final CsrfToken expected =
        new DefaultCsrfToken("X-CSRF-TOKEN", "_csrf", "test-token");

    @Test
    void readsTokenFromHeader() {
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.post("/profile")
                .header("X-CSRF-TOKEN", "test-token"));

        StepVerifier.create(handler.resolveCsrfTokenValue(exchange, expected))
            .expectNext("test-token")
            .verifyComplete();
    }

    @Test
    void missingHeaderAndFormTokenReturnsEmpty() {
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.post("/profile"));

        StepVerifier.create(handler.resolveCsrfTokenValue(exchange, expected))
            .verifyComplete();
    }
}
```

`Mono.empty()` in the second test shows the resolver found no actual token. It does **not** mean the request passed CSRF; the filter compares and rejects when no valid token is resolved.

### 10.2. URL-Encoded Forms Supported; JSON Properties Not Parsed

```java
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.web.server.csrf.DefaultCsrfToken;
import org.springframework.security.web.server.csrf.ServerCsrfTokenRequestAttributeHandler;
import reactor.test.StepVerifier;

class CsrfFormResolverTest {
    private final ServerCsrfTokenRequestAttributeHandler handler =
        new ServerCsrfTokenRequestAttributeHandler();

    @Test
    void readsUrlEncodedFormParameter() {
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.post("/profile")
                .contentType(MediaType.APPLICATION_FORM_URLENCODED)
                .body("_csrf=test-token&displayName=Lan"));

        var expected = new DefaultCsrfToken(
            "X-CSRF-TOKEN", "_csrf", "test-token");

        StepVerifier.create(handler.resolveCsrfTokenValue(exchange, expected))
            .expectNext("test-token")
            .verifyComplete();
    }

    @Test
    void doesNotReadJsonPropertyAsFormData() {
        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.post("/profile")
                .contentType(MediaType.APPLICATION_JSON)
                .body("{\"_csrf\":\"test-token\"}"));

        var expected = new DefaultCsrfToken(
            "X-CSRF-TOKEN", "_csrf", "test-token");

        StepVerifier.create(handler.resolveCsrfTokenValue(exchange, expected))
            .verifyComplete();
    }
}
```

In these tests, `expected` passes **the header name and parameter name** to the resolver; whether the actual token matches the expected value is checked by `CsrfWebFilter` at the integration layer.

### 10.3. XOR Handler Decoding a Masked Token from a Header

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

class CsrfXorResolverTest {
    @Test
    void maskedHeaderResolvesToExpectedRawValue() {
        CsrfToken raw = new DefaultCsrfToken(
            "X-CSRF-TOKEN", "_csrf", "raw-test-token");
        var handler = new XorServerCsrfTokenRequestAttributeHandler();
        var get = MockServerWebExchange.from(
            MockServerHttpRequest.get("/profile/edit"));

        handler.handle(get, Mono.just(raw));
        Mono<CsrfToken> published =
            get.getAttribute(CsrfToken.class.getName());
        assertNotNull(published);

        Mono<String> roundTrip = published.flatMap(masked -> {
            assertNotEquals(raw.getToken(), masked.getToken());
            var post = MockServerWebExchange.from(
                MockServerHttpRequest.post("/profile")
                    .header(raw.getHeaderName(), masked.getToken()));
            return handler.resolveCsrfTokenValue(post, raw);
        });

        StepVerifier.create(roundTrip)
            .expectNext(raw.getToken())
            .verifyComplete();
    }
}
```

The result demonstrates: **the exposed token differs from the raw token, yet is properly recovered by the handler**. Do not snapshot a specific masked value because it contains randomness. These unit tests do not test returning `403` because the handler is not responsible for access-denied decisions.

## 11. Testing the Full WebFlux Flow with WebTestClient

With `spring-security-test`, a `WebTestClient` bound to the application context with `springSecurity()` can verify the filter before the controller executes. With a `POST /profile` endpoint returning 2xx when valid:

```java
// Excerpts of two test bodies; require static imports mockUser() and csrf()
// from SecurityMockServerConfigurers.

client.mutateWith(mockUser())
    .post().uri("/profile")
    .exchange()
    .expectStatus().isForbidden();

client.mutateWith(mockUser()).mutateWith(csrf())
    .post().uri("/profile")
    .exchange()
    .expectStatus().is2xxSuccessful();
```

`csrf()` is a test utility, not a token-issuing mechanism for production browsers. To test **actual HTTP token reception locations**, add a request sequence with a cookie jar:

1. `GET /csrf` or a form page to obtain the handler-processed token.
2. Retain the session/token cookie from the GET response.
3. `POST` with the matching cookie and token in a **header** or **URL-encoded form**.
4. Test missing header/form, wrong header name, JSON body with only a `_csrf` property, another session's cookie, and a raw header against the XOR handler.
5. For uploads, verify headers work while multipart token parsing stays disabled; only enable body parsing when genuinely required.

| POST Scenario | Expectation at CSRF Layer |
| --- | --- |
| Missing both header and form field | `403` |
| Right header name, valid token, and matching session/cookie | Passes CSRF |
| Wrong header name, no form field | `403` |
| URL-encoded body with valid `_csrf` | Passes CSRF |
| JSON body with `_csrf` property but no header | `403` |
| Multipart with hidden part only, default config | Does not rely on part; use header or enable config |
| Raw cookie header when XOR handler expects masked token | Likely `403` |
| `OPTIONS` preflight | Default CSRF matcher requires no token, though CORS may reject |

"Passing CSRF" **does not guarantee a 2xx response**: authentication, authorization, validation, and business logic can still reject the request.

## 12. Diagnosing Token Reception Issues

| Symptom | Causes to Verify | Fix |
| --- | --- | --- |
| Form has hidden `_csrf` yet POST returns `403` | Parameter name mismatch, body not actually URL-encoded, or token belongs to another session | Inspect Form Data and cookies in the Network tab. |
| JSON body contains `_csrf` yet still returns `403` | Handler does not parse JSON fields | Send token in header matching `getHeaderName()`. |
| AJAX sent header yet returns `403` | Wrong header name, raw/masked mismatch, or missing cookie | Check header name from `CsrfToken`, token format, and session. |
| `XSRF-TOKEN` cookie exists yet request still returns `403` | Frontend did not send `X-XSRF-TOKEN`, or XOR handler rejects raw token | Add the header and pick a consistent raw/masked strategy. |
| Multipart upload has token yet is rejected | Reading tokens from multipart parts is disabled by default | Prefer a header; enable `setTokenFromMultipartDataEnabled(true)` only after risk assessment. |
| Only cross-origin frontend fails on POST | CORS blocks preflight or browser policy blocks cookies | Check `OPTIONS`, allowed origins/headers, credentials, and cookie `SameSite`. |
| Token rendered in form differs from repository token | Normal XOR masking | Send the masked token as-is; handler decodes it automatically. |
| GET modifies data without requiring a token | CSRF matcher treats GET as safe | Design mutating endpoints with proper unsafe HTTP methods. |
| Token looks valid yet response is `403` | Authorization or another security filter rejected the request | Separate CSRF access denied from authorization errors. |
| Failures after login/logout | Session/token rotated or cleared; client still uses stale token | Fetch a fresh token from GET/view and retain current cookies. |

**Investigation sequence:** HTTP method and security chain → expected token from repository → plain/XOR request handler → whether actual token is in header or form → cookie/session → CORS if cross-origin → `401`/`403` root cause. Never write raw tokens or session IDs into logs.

## 13. Lab Exercise and Key Takeaways

**Exercise:** Build a WebFlux app with `GET /csrf`, `GET /profile/edit`, and `POST /profile`, using `WebSessionServerCsrfTokenRepository` and the default XOR handler. Test a valid form field, a valid AJAX header, a JSON body with only a `_csrf` field, a wrong header name, a missing session cookie, and a multipart upload sending the token via header. Then switch to `CookieServerCsrfTokenRepository`, observe the raw token in the cookie, and explain why the handler must be aligned. Record status codes and token locations without recording real token values.

**Remember:**

1. **`ServerCsrfTokenRequestAttributeHandler` reads tokens from HTTP headers or form data**; it does not look for a property inside JSON bodies by default.
2. Header names come from **`CsrfToken.getHeaderName()`**; form parameter names come from **`getParameterName()`**. The repository sets defaults and can be customized.
3. **Multipart token parsing is disabled by default**. For uploads with JavaScript, using a header avoids having to parse the body just for CSRF verification.
4. Since Spring Security 6, the XOR handler is the default; **masked** tokens from views/endpoints are decoded back to raw before matching against the expected token.
5. CSRF is one defense layer in `SPRING_SECURITY_HTTP_PROTECTION` and does not replace authentication, authorization, CORS, CSP, HTTPS, HSTS, or session protection.

## Official Documentation

- [Spring Security — CSRF for WebFlux](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [API — ServerCsrfTokenRequestAttributeHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/ServerCsrfTokenRequestAttributeHandler.html)
- [API — ServerCsrfTokenRequestHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/ServerCsrfTokenRequestHandler.html)
- [API — ServerCsrfTokenRequestResolver](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/ServerCsrfTokenRequestResolver.html)
- [API — XorServerCsrfTokenRequestAttributeHandler](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/XorServerCsrfTokenRequestAttributeHandler.html)
- [API — CookieServerCsrfTokenRepository](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/CookieServerCsrfTokenRepository.html)
- [Spring Security — Testing Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html)
