# `XorCsrfTokenRequestAttributeHandler` and Mitigating BREACH Risk

In Spring Security Servlet, `XorCsrfTokenRequestAttributeHandler` helps **expose the CSRF token as a randomly masked representation (masked token)** instead of repeating the verbatim raw token in every HTML response. When the browser sends that representation back via a form or HTTP header, the handler resolves it back to the raw token for `CsrfFilter` to verify. Spring Security uses this masking mechanism to reduce **BREACH** risk, a side-channel attack that exploits compressed HTTP response sizes.

This lesson belongs to the **CSRF on Servlet** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. The module guides learners through applying HTTP and browser defense layers—such as CSRF, CORS, security headers, CSP, HSTS, the HTTP firewall, and session protection—configuring both Servlet and Reactive stacks, testing web attacks, and diagnosing security conflicts. This lesson dives into the **Servlet** handler (`HttpServletRequest`, `HttpServletResponse`); in WebFlux, the corresponding reactive APIs must be used.

After this lesson, you should be able to explain why BREACH matters for forms with CSRF tokens, distinguish **raw tokens** from **masked tokens**, understand how `handle(...)` and `resolveCsrfTokenValue(...)` work together, configure forms/SPAs appropriately, test token round-trips, and diagnose `403 Forbidden` errors.

## 1. Context: CSRF Tokens Reflected in Compressed Responses

In applications authenticated with cookies, a CSRF token prevents an external site from causing the browser to automatically send state-changing requests without a valid token. In the synchronizer token design, the server holds a **raw token** bound to the session and renders it into a hidden field:

```html
<form method="post" action="/account/email">
  <input type="hidden" name="_csrf" value="RAW_TOKEN_TO_PROTECT">
  <input name="email" type="email">
  <button type="submit">Save</button>
</form>
```

A problem arises when the HTML response is **compressed** (e.g., gzip/Brotli), repeatedly contains the same secret value across loads, and under certain conditions an attacker controls part of the response content or reflected input.

BREACH (*Browser Reconnaissance and Exfiltration via Adaptive Compression of Hypertext*) exploits the relationship between **compressed data length** and **string repetition**. If an attacker can trigger many requests, vary the reflected text, and measure response sizes precisely enough, they can gradually infer secret characters through a side channel.

Conditions diagram:

```mermaid
flowchart TD
    A["Compressed response containing unchanged raw token"] --> B["Attacker influences reflected data"]
    B --> C["Sends many requests with varying probe payloads"]
    C --> D["Observes differences in compressed response size"]
    D --> E["Infers information about token string if exploit conditions hold"]
```

This is **not** a mechanism by which any arbitrary site can automatically read HTTPS response bodies. The attack requires specific preconditions, including the ability to manipulate reflected data, observe a size-correlated measurement channel, and gather sufficient samples in the victim's context. Nonetheless, placing a static raw token directly into compressed content creates a repeatable secret target across responses.

Mitigating BREACH involves multiple layers (response design, avoiding unnecessary secret reflection, compression policies, handling reflected input). **XOR masking** focuses on how the CSRF token is presented: the token's representation **does not stay identical** across responses.

## 2. What Does `XorCsrfTokenRequestAttributeHandler` Solve?

In Spring Security Servlet, three objects carry distinct responsibilities:

| Component | Responsibility |
| --- | --- |
| `CsrfTokenRepository` | Generates, saves, loads, and clears the **expected raw token**, e.g., from `HttpSession` or a cookie |
| `XorCsrfTokenRequestAttributeHandler` | Places a **masked token representation** on the request for views; resolves that representation when the client submits it back |
| `CsrfFilter` | Identifies requests requiring CSRF, retrieves the expected token, compares, and rejects invalid requests |

This handler **does not create authorization rules**, does not change which HTTP methods are checked, and does not send `403` directly. It manages **how the token is represented on the request**. Spring Security Servlet 6.x typically uses `XorCsrfTokenRequestAttributeHandler` as the default request handler when CSRF is enabled, while the default repository is typically `HttpSessionCsrfTokenRepository`.

Comparison with the plain/raw `CsrfTokenRequestAttributeHandler`:

| Property | Plain Handler | XOR Handler |
| --- | --- | --- |
| Value of `_csrf.token` seen by views | Raw token | Masked token representation |
| Two renders with the same raw token | Usually shows the exact same string | Usually shows two different strings |
| Value submitted back from form | Raw token | Masked token resolved back to raw |
| Goal of preventing static token reflection in compressed HTML | Does not provide masking | Mitigates BREACH risk via randomness |
| Fit for SPAs reading only raw token from cookie | Can read raw header directly | Needs a raw-header solution or matching token-issuance design |

**Crucial point:** the raw token held by the repository **does not have to change** just because the `_csrf.token` representation in HTML changes. That is the intended outcome of masking.

## 3. How Does XOR Masking Work?

Conceptually, the handler uses fresh random data to build a different representation for the same token. A conceptual illustration—not Spring Security's exact source code:

1. Convert the raw token `T` into a byte array.
2. Generate a random byte array `R` of the same length using a strong random source.
3. Compute `X = T XOR R` byte-by-byte.
4. Combine `R` and `X` into a single payload and encode it into a string safe for forms/headers (such as URL-safe Base64).
5. Upon receiving the masked string, decode the payload, split the two parts, and compute `X XOR R = T`.

```text
Raw token:            T = 01001010 11001100 ...
Random mask #1:       R = 10110101 00110011 ...
XOR result:           X = 11111111 11111111 ...

Exposed token #1:     encode(R || X)
Client submits back:  encode(R || X)
Handler resolves:     X XOR R = T

Render #2 with R':    encode(R' || (T XOR R'))
                      -> different string even though T is unchanged
```

```mermaid
flowchart LR
    T["Raw token T from repository"] --> M1["Random mask R1"]
    T --> M2["Random mask R2"]
    M1 --> V1["HTML #1: masked(T, R1)"]
    M2 --> V2["HTML #2: masked(T, R2)"]
    V1 --> D["Handler resolves received token"]
    V2 --> D
    D --> C["CsrfFilter compares against raw token T"]
```

**XOR masking is not cryptographic encryption meant to keep the token secret from someone who already reads the entire masked token.** The payload contains everything needed for the handler to recover the raw token, so anyone able to read the full masked representation can derive the raw token algorithmically. The benefit here is **randomizing the reflected string across responses**, hindering compression-based side channels; masking does not replace the same-origin policy, CSP, XSS defenses, HTTPS, or token unpredictability.

Two important consequences:

- A form rendered now can contain a different masked string from another form, even while both rely on the same valid raw token. Every validly generated masked string resolves back to `T`, as long as the repository still expects `T`.
- Sending a **raw token** to a handler expecting only a **masked token** can be rejected, because the handler cannot decode the expected format. This is a frequent pitfall with SPAs reading the CSRF cookie.

## 4. Servlet API: `handle()` and `resolveCsrfTokenValue()`

The class lives in package:

```java
org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler
```

It extends `CsrfTokenRequestAttributeHandler` and fulfills the `CsrfTokenRequestHandler` interface:

```java
void handle(
    HttpServletRequest request,
    HttpServletResponse response,
    Supplier<CsrfToken> csrfToken);

String resolveCsrfTokenValue(
    HttpServletRequest request,
    CsrfToken csrfToken);
```

**`handle(...)`** exposes a `CsrfToken` object on the request, by default under attribute `_csrf`, where the value returned by `getToken()` on the exposed object **is already masked**. `getParameterName()` and `getHeaderName()` still reflect the field/header names of the raw token supplied by the repository.

**`resolveCsrfTokenValue(...)`** reads the string sent by the client in a header or form parameter, decodes the masked format, and returns the **raw token** to `CsrfFilter`. If the client token is missing, malformed, or cannot be decoded into the format expected by the handler, the result will not match the expected token; `CsrfFilter` will handle the verification failure.

Example access from Spring MVC:

```java
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestAttribute;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CsrfPreviewController {

    @GetMapping("/csrf-preview")
    CsrfView preview(@RequestAttribute("_csrf") CsrfToken csrf) {
        return new CsrfView(
            csrf.getParameterName(),
            csrf.getHeaderName(),
            csrf.getToken()); // Masked representation with XOR handler.
    }

    record CsrfView(String parameter, String header, String token) {}
}
```

This is a **token-exposure** example; if used as a real endpoint, apply access control, CORS, caching, and authentication suited to your application. Never log real token values. Whether `_csrf` exists depends on the request passing through a CSRF-enabled chain whose request handler exposes that attribute.

### `_csrf` Is an Object, Not a `String`

```java
CsrfToken requestCsrf =
    (CsrfToken) request.getAttribute("_csrf");

String visibleValue = requestCsrf.getToken();
String fieldName = requestCsrf.getParameterName();
String headerName = requestCsrf.getHeaderName();
```

In an XOR setup, `visibleValue` is the masked token; the repository still stores the raw token. Distinguish **the request attribute name `_csrf`**, **the form parameter name `_csrf`**, and **the HTTP header name `X-CSRF-TOKEN` or `X-XSRF-TOKEN`**. The header name comes from repository/token metadata, not a constant enforced by the handler across all projects.

## 5. When Does `CsrfFilter` Invoke the Handler?

In Servlet, `DelegatingFilterProxy` hands the request to `FilterChainProxy`, which selects the first matching `SecurityFilterChain` for the URL. When CSRF is enabled on that chain, the general flow is:

```mermaid
flowchart TD
    A["Request arrives at CsrfFilter"] --> B["Repository returns DeferredCsrfToken"]
    B --> C["XOR handler.handle(...) exposes _csrf"]
    C --> D{"Does request require CSRF per matcher?"}
    D -- "No" --> H["Continue filter chain"]
    D -- "Yes" --> E["Fetch expected raw token from repository"]
    E --> F["XOR handler.resolveCsrfTokenValue(...)"]
    F --> G{"Resolved token matches expected value?"}
    G -- "Yes" --> H
    G -- "No" --> I["AccessDeniedHandler: typically HTTP 403"]
    H --> J["Authentication / authorization / controller if permitted"]
```

The default CSRF matcher usually exempts `GET`, `HEAD`, `OPTIONS`, and `TRACE`, and requires a token for `POST`, `PUT`, `PATCH`, `DELETE`, and other non-safe methods. That is why a `POST /login` with `permitAll()` can still be blocked by `CsrfFilter` before authorization runs.

### Deferred Loading: Exposing the Token Doesn't Guarantee a Session Was Created

Modern Spring Security versions support `DeferredCsrfToken`. `CsrfFilter` prepares token loading/creation via the repository, and the handler receives `Supplier<CsrfToken>`, allowing token loading to be deferred until a view or controller accesses `_csrf.token`.

| Request | Token Loading Behavior |
| --- | --- |
| `GET /health` not using `_csrf` | Can pass through the filter without loading/creating a token |
| `GET /account/edit` rendering `${_csrf.token}` | Token is requested to render into HTML; generated/saved if missing |
| `GET /csrf-preview` returning `csrf.getToken()` | Token is requested to include in JSON |
| `POST /account/email` | Filter must load the expected token and resolve the submitted token to verify |

Never conclude that because `XorCsrfTokenRequestAttributeHandler` ran, a `GET` request must have created an `HttpSession` or issued an `XSRF-TOKEN` cookie. That depends on whether the token was accessed and how the repository stores tokens.

## 6. Configuring the XOR Handler in a Servlet Security Chain

A Spring MVC application using form login and cookie sessions can pair a session-backed repository with the XOR handler. The example below uses Spring Security Servlet 6.x lambda style:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;
import org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler;

@Configuration
class SecurityConfiguration {

    @Bean
    SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/csrf-preview", "/css/**")
                    .permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(csrf -> csrf
                .csrfTokenRepository(
                    new HttpSessionCsrfTokenRepository())
                .csrfTokenRequestHandler(
                    new XorCsrfTokenRequestAttributeHandler()));

        return http.build();
    }
}
```

Explicit declaration here is for clarity; in standard Spring Security 6.x setups, **CSRF already uses the XOR request handler by default**, and the default repository typically stores tokens in `HttpSession`. For other versions, verify the exact defaults and APIs of the version you deploy.

When running this configuration:

1. `GET /login` can return a rendered form containing a masked token.
2. `POST /login` must submit a valid masked token if the request passes through a CSRF-enabled chain.
3. `XorCsrfTokenRequestAttributeHandler` decodes that representation back to the raw token.
4. `CsrfFilter` compares it against the expected token in the session.
5. Only when CSRF passes does the request continue to login processing; on failure, the filter typically returns `403`.

`permitAll()` only opens access at the authorization layer; it does not disable CSRF. Never turn off CSRF just to make `POST /login` or a form missing a token succeed.

### Configuring the Attribute Name

Because it extends `CsrfTokenRequestAttributeHandler`, the XOR handler supports setting the request attribute name:

```java
XorCsrfTokenRequestAttributeHandler handler =
    new XorCsrfTokenRequestAttributeHandler();
handler.setCsrfRequestAttributeName("_csrf");

http.csrf(csrf -> csrf.csrfTokenRequestHandler(handler));
```

This snippet belongs in the configuration method with `HttpSecurity http`. Changing the attribute name can break templates or controllers looking for `_csrf`. Do not confuse the request attribute name with the hidden form parameter name or the HTTP header name. If you explicitly set the attribute name to `null`, token loading timing and exposed attributes can differ; only change it if you thoroughly understand your version's behavior.

## 7. Rendering HTML Forms: Submit the Masked Token, Don't Convert to Raw Manually

A Thymeleaf form can read the token from the request attribute:

```html
<form action="/account/email" method="post">
  <label for="email">New email</label>
  <input id="email" name="email" type="email" required>

  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">

  <button type="submit">Save email</button>
</form>
```

With the XOR handler, `th:value` receives a **masked token** exposed by the handler. When the form is submitted as `application/x-www-form-urlencoded`, the request may carry:

```http
POST /account/email HTTP/1.1
Host: app.example
Cookie: JSESSIONID=<same-session-that-rendered-form>
Content-Type: application/x-www-form-urlencoded

email=learner%40example.com&_csrf=<masked-value>
```

`XorCsrfTokenRequestAttributeHandler` reads the `_csrf` parameter, decodes the masked token back to the raw value, and `CsrfFilter` verifies it against `HttpSessionCsrfTokenRepository`. With this setup, **no** client-side JavaScript is needed to decode the token in the browser; submit the exact string rendered by the template.

If your project uses a Thymeleaf/Spring MVC integration that automatically injects the hidden CSRF input via form processing (such as when using `th:action`), inspect the **final rendered HTML** before adding a hidden input by hand. Avoid placing two `_csrf` fields with different values in the same form: parameter selection may not behave as intended.

### Can You Send a Masked Token in an HTTP Header?

Yes, provided the client sends **the masked value issued by the server**, and the handler reads the header under the right name. With `HttpSessionCsrfTokenRepository`, the default header name is typically `X-CSRF-TOKEN`:

```http
POST /api/profile HTTP/1.1
Cookie: JSESSIONID=<same-session>
Content-Type: application/json
X-CSRF-TOKEN: <masked-token-from-server>

{"displayName":"Learner"}
```

The handler resolves the masked representation received in the header, then the filter compares it against the raw token in the session. A header does not have to carry a raw token in every architecture: **the header format depends on the contract between the server handler and the client**.

If a client only places `_csrf` inside a JSON body, standard handlers do not parse JSON automatically to look for that property. For JSON APIs, using the properly named header is simple and easy to test.

## 8. SPA Fetching a Masked Token from a JSON Endpoint

A **same-origin** SPA can use `HttpSessionCsrfTokenRepository` without reading an `XSRF-TOKEN` cookie. The server issues the masked representation via an endpoint, the browser maintains the session cookie, and JavaScript sends the masked representation back in a header.

Spring MVC endpoint example:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestAttribute;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CsrfBootstrapController {

    @GetMapping("/csrf")
    ResponseEntity<CsrfPayload> token(
            @RequestAttribute("_csrf") CsrfToken csrfToken) {
        CsrfPayload body = new CsrfPayload(
            csrfToken.getHeaderName(),
            csrfToken.getParameterName(),
            csrfToken.getToken());

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(body);
    }

    record CsrfPayload(String header, String parameter, String token) {}
}
```

Permit `/csrf` in `SecurityFilterChain` if the frontend needs to call this endpoint before logging in; base access rules on your actual authentication flow. Calling `getToken()` triggers token retrieval on demand. If the session lacks a token, the repository can generate and save the raw token; the controller returns only **the representation exposed by the handler**, never pulling the raw value straight out of the session.

JavaScript uses the exact header name returned by the API:

```javascript
async function csrfForCurrentSession() {
  const response = await fetch("/csrf", {
    method: "GET",
    credentials: "same-origin",
    cache: "no-store"
  });

  if (!response.ok) {
    throw new Error("Could not fetch CSRF token");
  }

  return response.json();
}

async function updateProfile(displayName) {
  const csrf = await csrfForCurrentSession();

  const response = await fetch("/api/profile", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      [csrf.header]: csrf.token
    },
    body: JSON.stringify({ displayName })
  });

  if (!response.ok) {
    throw new Error(`POST failed: ${response.status}`);
  }
  return response;
}
```

This example assumes `/api/profile` accepts JSON and the caller is logged in with sufficient permissions. Both requests must share **the same session** so the repository locates the expected token. A masked value issued under another session, or before the raw token was cleared, will no longer match.

The advantage of issuing via JSON is that the frontend can send back the exact **masked token** expected by the default request handler, without switching the whole system to the plain handler. However, the token-issuing endpoint must be properly protected: control origins, authenticate if appropriate, prevent cross-user caching, and never log tokens.

## 9. Why Do SPAs Reading the `XSRF-TOKEN` Cookie Often Hit `403`?

With `CookieCsrfTokenRepository`, the server typically issues an **`XSRF-TOKEN` cookie containing the raw token**, and many frontends follow the convention of reading that cookie and sending an **`X-XSRF-TOKEN` header containing the same raw value**. For example:

```http
Cookie: XSRF-TOKEN=RAW_T
X-XSRF-TOKEN: RAW_T
```

If `CsrfFilter` uses `XorCsrfTokenRequestAttributeHandler` to resolve headers as well, the handler expects a **masked token** yet receives `RAW_T`, so it cannot decode the token in XOR format. The request then fails with `403` even though the header string matches the cookie string.

This error is a **token representation mismatch between the frontend and the request handler**; it does not mean the browser failed to send the cookie or that the repository is necessarily broken.

| Client Flow | Token Sent by Client | Handler That Should Resolve It |
| --- | --- | --- |
| Server-rendered HTML form with `_csrf.token` from XOR handler | Masked token | XOR resolver |
| SPA fetching token from JSON endpoint reflecting XOR handler's `_csrf.token` | Masked token | XOR resolver |
| SPA reading raw token directly from `XSRF-TOKEN` cookie | Raw token | Plain resolver |
| Client inventing a random string not issued by server | No valid value | Filter rejects |

When both forms and an SPA coexist in one application, a common strategy is **exposing masked tokens for HTML while reading raw tokens from SPA headers**, shown below.

## 10. Hybrid Handler: XOR for Forms, Raw for SPA Headers

A dedicated SPA handler can combine `XorCsrfTokenRequestAttributeHandler` and `CsrfTokenRequestAttributeHandler`. Spring Security Servlet 6.1+ style configuration example:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.util.function.Supplier;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;
import org.springframework.security.web.csrf.CsrfTokenRequestHandler;
import org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler;
import org.springframework.util.StringUtils;

final class SpaCsrfTokenRequestHandler
        implements CsrfTokenRequestHandler {

    private final CsrfTokenRequestHandler plain =
        new CsrfTokenRequestAttributeHandler();
    private final CsrfTokenRequestHandler xor =
        new XorCsrfTokenRequestAttributeHandler();

    @Override
    public void handle(
            HttpServletRequest request,
            HttpServletResponse response,
            Supplier<CsrfToken> csrfToken) {
        // Forms/views still see the masked token.
        this.xor.handle(request, response, csrfToken);

        // Deliberately load token so SPA receives cookie when needed.
        csrfToken.get();
    }

    @Override
    public String resolveCsrfTokenValue(
            HttpServletRequest request,
            CsrfToken csrfToken) {
        String rawHeader = request.getHeader(csrfToken.getHeaderName());
        CsrfTokenRequestHandler resolver = StringUtils.hasText(rawHeader)
            ? this.plain
            : this.xor;
        return resolver.resolveCsrfTokenValue(request, csrfToken);
    }
}
```

Configuring the cookie repository and handler:

```java
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

CookieCsrfTokenRepository repository =
    CookieCsrfTokenRepository.withHttpOnlyFalse();

repository.setCookieCustomizer(cookie -> cookie
    .path("/")
    .sameSite("Lax")
    .secure(true));

http.csrf(csrf -> csrf
    .csrfTokenRepository(repository)
    .csrfTokenRequestHandler(new SpaCsrfTokenRequestHandler()));
```

This is a **configuration snippet placed inside the method building `SecurityFilterChain` with `HttpSecurity http`**; in a real project, add the remaining imports and beans. `setCookieCustomizer(...)` belongs to Spring Security 6.1+ APIs; `secure(true)` assumes an HTTPS environment. For plain HTTP development environments, adjust cookie attributes so real browsers send cookies back.

The handler above performs three tasks:

1. Views still receive the masked representation via `_csrf`, aligning with mitigating BREACH risk when tokens appear in HTML.
2. SPAs send `X-XSRF-TOKEN` from the cookie; the plain branch resolves the **raw** value.
3. Forms submit masked `_csrf` without an SPA header; the XOR branch decodes the form token back to raw.

Calling `csrfToken.get()` in `handle(...)` **forces token loading**, which helps when an SPA expects the token cookie to be generated/emitted after a bootstrap request. This can increase token load/save operations on requests that do not need tokens. If your application has a dedicated bootstrap endpoint, consider loading the token at that specific point instead of forcing it on every request.

**Limitation of the example:** any non-empty CSRF header is treated as raw. If a client sends a **masked token in the header**, the plain branch will fail to resolve it properly. Multi-client systems should standardize a contract or design the handler to pick resolvers using clearer criteria.

### The Browser Reads the CSRF Cookie Differently from Login Cookies

`withHttpOnlyFalse()` lets JavaScript read **the CSRF cookie**. Do not therefore disable `HttpOnly` on the session cookie used for authentication. Check `Secure`, `SameSite`, `Path`, `Domain`, CORS, and HTTPS. In particular, widening `Domain` across untrusted subdomains can introduce cookie injection risks for the double-submit cookie pattern. A raw token in a cookie does not inherently guarantee binding to a login session.

With a cross-origin frontend (e.g., `app.example.com` and `api.example.com`), JavaScript generally cannot read the API's host-only cookies, so reading the raw cookie may not work even if the browser sends cookies to the API. In that case, consider delivering tokens through a strictly CORS-protected endpoint, sending a masked token in headers, and keeping a compatible XOR handler.

## 11. Unit Test: Same Raw Token, Two Masked Representations

`spring-test` provides `MockHttpServletRequest` and `MockHttpServletResponse` to test the handler independently of the filter chain. Use `DefaultCsrfToken` to mock the expected value supplied by a repository.

The following JUnit 5 test verifies **both directions of the XOR handler**:

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.DefaultCsrfToken;
import org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler;

import static org.junit.jupiter.api.Assertions.*;

class XorCsrfHandlerUnitTest {

    @Test
    void twoExposedValuesResolveToSameStoredToken() {
        CsrfToken stored = new DefaultCsrfToken(
            "X-CSRF-TOKEN", "_csrf", "secret-for-unit-test");

        var handler = new XorCsrfTokenRequestAttributeHandler();

        var first = new MockHttpServletRequest("GET", "/edit");
        handler.handle(
            first, new MockHttpServletResponse(), () -> stored);
        CsrfToken firstExposed =
            (CsrfToken) first.getAttribute("_csrf");
        assertNotNull(firstExposed);
        String masked1 = firstExposed.getToken();

        var second = new MockHttpServletRequest("GET", "/edit");
        handler.handle(
            second, new MockHttpServletResponse(), () -> stored);
        CsrfToken secondExposed =
            (CsrfToken) second.getAttribute("_csrf");
        assertNotNull(secondExposed);
        String masked2 = secondExposed.getToken();

        assertNotEquals(stored.getToken(), masked1);
        assertNotEquals(stored.getToken(), masked2);
        assertNotEquals(masked1, masked2);

        var post1 = new MockHttpServletRequest("POST", "/edit");
        post1.addParameter("_csrf", masked1);
        assertEquals(stored.getToken(),
            handler.resolveCsrfTokenValue(post1, stored));

        var post2 = new MockHttpServletRequest("POST", "/edit");
        post2.addParameter("_csrf", masked2);
        assertEquals(stored.getToken(),
            handler.resolveCsrfTokenValue(post2, stored));
    }
}
```

The test uses a dummy string and assumes different random masks across masking calls—which has an astronomically low collision probability with a secure random source. It proves that **different exposed representations do not change the expected token**. This test does not yet traverse `CsrfFilter` or a real HTTP session.

### Test Reading Masked Tokens from a Header

The handler can also decode masked tokens in an HTTP header when the header name matches:

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.DefaultCsrfToken;
import org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler;

import static org.junit.jupiter.api.Assertions.*;

class XorCsrfHeaderTest {

    @Test
    void resolvesMaskedHeaderToStoredToken() {
        CsrfToken stored = new DefaultCsrfToken(
            "X-CSRF-TOKEN", "_csrf", "stored-test-token");
        var handler = new XorCsrfTokenRequestAttributeHandler();
        var get = new MockHttpServletRequest("GET", "/csrf");

        handler.handle(
            get, new MockHttpServletResponse(), () -> stored);
        CsrfToken exposed =
            (CsrfToken) get.getAttribute("_csrf");

        var post = new MockHttpServletRequest("POST", "/api/save");
        post.addHeader(stored.getHeaderName(), exposed.getToken());

        assertEquals(stored.getToken(),
            handler.resolveCsrfTokenValue(post, stored));
    }
}
```

There is no need to switch to the plain handler if the client is sending a valid **masked token** in the header. For clients sending a raw token from a cookie, design an appropriate resolver as in section 10.

### Test of Plain vs. XOR Boundary

A small check illustrates why the two value formats cannot be mixed:

```java
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;

// Suppose masked1 is the XOR representation of raw token stored.getToken().
var plain = new CsrfTokenRequestAttributeHandler();
var submitted = new MockHttpServletRequest("POST", "/edit");
submitted.addParameter("_csrf", masked1);

String value = plain.resolveCsrfTokenValue(submitted, stored);
assertEquals(masked1, value);
assertNotEquals(stored.getToken(), value);
```

This is **an illustrative snippet continuing the first test**, not a standalone Java file; it relies on `masked1`, `stored`, and imports from that test. The plain handler returns the masked string verbatim **without decoding**, so `CsrfFilter` sees a value that does not match the raw token. This explains errors when the server changes request handlers while the frontend keeps sending the old representation.

## 12. Integration Test: `GET /csrf` Then `POST` with Masked Token via MockMvc

Unit tests on the handler do not verify the repository/session or `CsrfFilter` position. To observe the full Servlet flow, suppose a Spring Boot app has:

- The `SecurityFilterChain` configuration using `HttpSessionCsrfTokenRepository` and `XorCsrfTokenRequestAttributeHandler` from section 6, also permitting `GET /csrf`.
- The `GET /csrf` endpoint from section 8 returning JSON with `header`, `parameter`, and `token`.
- The sample controller below handling `POST /profile` and returning `204` when authorized.

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ProfileController {

    @PostMapping("/profile")
    ResponseEntity<Void> update() {
        return ResponseEntity.noContent().build();
    }
}
```

Spring Boot + `spring-security-test` test:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@WithMockUser(username = "learner")
class XorCsrfIntegrationTest {

    @Autowired MockMvc mvc;
    @Autowired ObjectMapper json;

    @Test
    void maskedTokenCanBeSubmittedWithTheSameSession()
            throws Exception {
        MvcResult initial = mvc.perform(get("/csrf"))
            .andExpect(status().isOk())
            .andReturn();

        JsonNode payload = json.readTree(
            initial.getResponse().getContentAsString());
        String header = payload.path("header").asText();
        String masked1 = payload.path("token").asText();

        assertFalse(header.isBlank());
        assertFalse(masked1.isBlank());

        MockHttpSession session = (MockHttpSession)
            initial.getRequest().getSession(false);
        assertNotNull(session);

        // No client-supplied token.
        mvc.perform(post("/profile").session(session))
            .andExpect(status().isForbidden());

        // Invalid client-supplied token.
        mvc.perform(post("/profile").session(session)
                .header(header, "invalid-token"))
            .andExpect(status().isForbidden());

        // Valid masked token, same session.
        mvc.perform(post("/profile").session(session)
                .header(header, masked1))
            .andExpect(status().isNoContent());

        // Same raw token: another GET request exposes a new masked token.
        MvcResult second = mvc.perform(get("/csrf").session(session))
            .andExpect(status().isOk())
            .andReturn();
        JsonNode secondPayload = json.readTree(
            second.getResponse().getContentAsString());
        String masked2 = secondPayload.path("token").asText();
        assertNotEquals(masked1, masked2);

        mvc.perform(post("/profile").session(session)
                .header(header, masked2))
            .andExpect(status().isNoContent());
    }
}
```

Here `@WithMockUser` isolates CSRF errors from unauthenticated-user errors. The test preserves `MockHttpSession` between fetching the token and sending `POST`. If `/profile` has different authorization rules or return status, update the test expectations. In real testing, also check whether the browser sends the session cookie with `fetch`, hostname rules, and cookie policies.

### What Are the Limits of Testing with `.with(csrf())`?

`spring-security-test` offers `SecurityMockMvcRequestPostProcessors.csrf()` to quickly test requests with valid or invalid tokens:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;

mockMvc.perform(post("/profile").with(csrf()));
mockMvc.perform(post("/profile")
    .with(csrf().useInvalidToken()));
```

This is an example snippet inside a test that already has `MockMvc` and appropriate imports. The helper tests **the filter's CSRF policy**, yet a passing `.with(csrf())` test does not prove the form rendered a masked token, the repository persisted the right session, the frontend kept the session, or the token was sent in the real client's format. When your goal is verifying masking/BREACH behavior, tests that **issue and resubmit tokens** are far more valuable.

## 13. Diagnosing `403` Errors Related to XOR Masking

Never conclude from a `403` status alone that "the user lacks permissions." In a CSRF-enabled Servlet chain, `CsrfFilter` can reject the request **before** authorization logic or controller execution runs.

| Symptom | Initial Hypothesis | How to Verify |
| --- | --- | --- |
| Two `GET /form` responses show different `_csrf.token` values | XOR masking generated a fresh representation | Keep the same session, submit each valid masked token to verify |
| Form submits raw token yet server uses XOR handler | Cannot decode into expected masked format | Check token source and `CsrfTokenRequestHandler` |
| SPA has `XSRF-TOKEN` cookie and matching `X-XSRF-TOKEN` header yet gets `403` | Raw header processed by XOR resolver | Check SPA handler/plain resolver configuration |
| SPA sends masked token in header yet handler treats headers as raw | Resolver branch mismatches token format | Check header contract and resolver selection logic |
| Form lacks `_csrf` or has wrong field name | View did not expose or submit token | Inspect rendered HTML and request form data |
| `GET /csrf` does not issue a token | Deferred token not accessed or missed the right chain | Check whether endpoint calls `csrf.getToken()` and `_csrf` exists |
| `POST /login` has `permitAll()` yet still returns `403` | `CsrfFilter` checks before authorization | Inspect login form, HTTP method, and token |
| Previously valid token returns `403` after login/logout | Raw token was cleared or rotated | Fetch fresh token, preserve session, check login/logout responses |
| `POST` fails only on certain nodes | Node lacks expected session token | Check shared sessions, sticky sessions, or routing |
| `OPTIONS` preflight fails | CORS or another filter | Check allowed origins, methods, headers, credentials; default CSRF matcher exempts `OPTIONS` |
| Request passes CSRF yet still returns `403` | Authorization or another rule | Identify which exception/filter actually threw the error |

### Practical Debugging Procedure

1. **Confirm the selected chain**: with multiple `SecurityFilterChain` beans, verify which chain with `CsrfFilter` and which handler the request enters.
2. **Confirm the repository**: does the raw token live in `HttpSession`, the `XSRF-TOKEN` cookie, or a custom store? Does it still exist on the unsafe request?
3. **Confirm the exposed token format**: plain or masked? Is the token retrieved via `_csrf`, JSON, response header, or cookie?
4. **Inspect the actual request**: is the CSRF field/header present, does its name match metadata, and did the client send raw or masked? Never copy secret values into shared logs.
5. **Confirm the same session context**: session/CSRF cookies, login/logout, session timeout, and node switching.
6. **Separate post-CSRF errors**: if the token is valid, inspect authentication, authorization, the HTTP firewall, and business logic.

Temporary logging can be enabled in development:

```properties
logging.level.org.springframework.security.web.FilterChainProxy=DEBUG
logging.level.org.springframework.security.web.csrf=TRACE
```

The goal is finding indicators of `MissingCsrfTokenException`, `InvalidCsrfTokenException`, applied chains/filters, or other failures. Never print full tokens, cookies, or real session IDs into logs; restrict sensitive logging in production.

### Example Failure from Changing Handlers During an Upgrade

A legacy application manually renders the **raw CSRF token** into forms. After upgrading and adopting the XOR handler, part of the client still fetches the raw token from the session or cookie in the old way. `POST` requests may then get `403` even though the server still holds the expected raw token. What needs fixing is **the token issuance and submission contract**, not authorization settings.

Conversely, if an app switches from the XOR handler back to the plain handler while forms still submit masked tokens, the plain handler returns the masked string as-is, causing a mismatch against the repository's raw token. Choose one consistent exposure and resolution strategy for each client type.

## 14. Limitations of XOR Masking and Complementary Defenses

The XOR handler has a narrow purpose: **randomizing the CSRF token's representation** to reduce the risk of inferring a static token via compressed response lengths. It does not defend against every HTTP or browser threat.

| Defense Layer | Its Role and Relationship with the XOR Handler |
| --- | --- |
| CSRF token + `CsrfFilter` | Blocks unsafe requests lacking a valid token under the browser auto-sent credentials threat model |
| XOR masking | Reduces stability of token strings reflected in compressed responses |
| XSS defenses and CSP | Restricts malicious same-origin scripts; XSS can grab/use masked tokens and break safety assumptions |
| HTTPS, `Secure` cookie, HSTS | Helps protect connections and cookies when deployed properly |
| `HttpOnly` cookie | Prevents JavaScript from reading cookies, but does not stop browsers from auto-sending credentials and thus does not eliminate CSRF alone |
| `SameSite` cookie | Reduces some cross-site cookie transmission paths; not guaranteed to block all CSRF cases |
| CORS | Controls cross-origin JavaScript interactions and preflight; does not replace CSRF |
| HTTP firewall | Rejects certain malformed requests before deeper processing |
| Session management | Manages timeouts, invalidation, session ID rotation; raw session tokens must follow the right lifecycle |

### Why Is XSS Still Dangerous?

If malicious JavaScript already executes on **the same origin as the application**, it can read page content containing the masked token, interact with forms, and call APIs using the browser's credentials. Masked tokens defend against compression side channels, **not end-to-end cryptography hiding values from same-origin scripts**. Therefore, prevent XSS through context-aware encoding, CSP, avoiding dangerous sinks, and sanitizing untrusted input.

### What If the Application Disables HTML Compression?

Disabling compression on responses reflecting secrets can remove one of BREACH's preconditions, yet that decision carries performance trade-offs and does not replace overall security assessment. Keeping the default masking mechanism in most modern Spring Security apps is a sensible way to avoid placing static raw tokens into compressed HTML, while never treating XOR as the sole measure against secret leakage.

### Does Reactive Use the Servlet Handler Directly?

No. In Spring WebFlux, `CsrfWebFilter` and `ServerCsrfTokenRequestHandler` operate on reactive streams (`ServerWebExchange`, `Mono`); a Servlet implementation based on `HttpServletRequest` cannot be plugged directly into `ServerHttpSecurity`. The concepts of **expected tokens, masked token representations, and client-submitted values** remain useful, but you must use the corresponding Reactive APIs.

## 15. Practice: Three Verification Cases and One Analysis Case

To reinforce this lesson, build a Spring MVC application using sessions and `XorCsrfTokenRequestAttributeHandler`, with an `/account/edit` page, a `POST /account/email` endpoint, and a `GET /csrf` API issuing masked tokens:

1. **Two GETs, same session:** render the form twice; inspect both hidden `_csrf` values. They may differ. Submit each value within the same session and verify both pass the CSRF check.
2. **Switch to the plain request handler:** keep the repository and controller; swap the handler to `CsrfTokenRequestAttributeHandler`. Observe how `_csrf.token` behaves across renders. Use the same form to verify tokens are still checked, though without fresh XOR representations per render.
3. **Submit the wrong format:** with the XOR handler active, send the raw token directly in a header (in a test environment only) and observe the request failing CSRF. Then submit the masked token exposed by the server to prove the root cause is token format.
4. **SPA analysis:** configure `CookieCsrfTokenRepository.withHttpOnlyFalse()` and a frontend reading `XSRF-TOKEN`. Explain why a raw `X-XSRF-TOKEN` header needs a compatible handler; propose how to combine XOR for forms and plain for raw headers.

In every case, keep authentication/authorization checks intact and observe **which filter blocks the request**. Implement these exercises in a test environment with sample accounts/data, never exposing real user tokens for illustration.

## 16. Misconceptions to Avoid

| Misconception | Accurate Understanding |
| --- | --- |
| "A masked token differing from the raw token means it's broken" | A masked token is a valid representation that resolves back to the raw token |
| "A new masked token on each GET means the session changed" | The random mask can change even while the repository holds the exact same raw token |
| "XOR encrypts the token so anyone seeing masked cannot derive raw" | Mask and XOR data sit in the same payload; the benefit is varying representation to hinder compression side channels |
| "Both masked tokens must be stored in the session" | The repository usually stores the expected raw token; the handler exposes/resolves masked tokens |
| "The XOR handler decides which endpoints are allowed" | `CsrfFilter` selects methods/requests and verifies; authorization handles permissions |
| "SPA cookie and header matching is always enough" | A raw header may not be decoded properly by the XOR resolver |
| "Switching entirely to the plain handler is always best" | Can expose a static raw token in compressed HTML; evaluate BREACH |
| "`permitAll()` skips CSRF" | Authorization rules do not replace token verification |
| "CORS or SameSite replaces CSRF" | They serve different roles and must work together per threat model |
| "Passing `.with(csrf())` tests proves XOR masking works" | You must test token representations and GET-to-POST round trips |

## 17. Self-Check Questions

1. Which property of compressed HTTP responses does BREACH exploit? Why can a raw CSRF token appearing repeatedly in HTML become a target?
2. How does XOR masking produce a masked token from a raw token? Why can two masked representations differ yet resolve back to the exact same raw token?
3. How does `XorCsrfTokenRequestAttributeHandler` differ from `CsrfTokenRequestAttributeHandler` in `handle(...)` and `resolveCsrfTokenValue(...)`?
4. When a controller reads `@RequestAttribute("_csrf") CsrfToken`, what does `getToken()` represent in an XOR configuration?
5. If an SPA gets a masked token from `GET /csrf` and sends it back via `X-CSRF-TOKEN`, is a plain resolver strictly required? Explain.
6. Why can an SPA reading a raw token from the `XSRF-TOKEN` cookie get `403` when the server uses the default XOR handler?
7. In a hybrid handler, why pick the plain resolver for raw headers and the XOR resolver for masked forms? What risk arises if a client sends a masked token in a header?
8. How does `DeferredCsrfToken` affect session or cookie creation when a user only visits `GET /health`?
9. Design a test proving two different masked tokens both validate within the same session; which parts of the system should you observe?
10. Why does XOR masking not stop XSS and cannot replace HTTPS, CSP, or authorization checks?

**Remember:** `XorCsrfTokenRequestAttributeHandler` **randomly masks the CSRF token representation when exposing it and decodes that representation back to the raw token upon submission**. This mitigates BREACH risk when tokens appear in compressed HTML; the repository still manages the expected token and `CsrfFilter` still verifies requests. Keep masked form tokens, raw SPA cookie tokens, the request handler, and the session lifecycle consistent to protect properly without causing unintended `403` errors.
