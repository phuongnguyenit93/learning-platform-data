# Raw Tokens, Masked Tokens, and Resolving Submitted Values

In **Spring Security Servlet**, a CSRF token can appear in **two different representations**: the *raw token* that `CsrfTokenRepository` stores as the expected value, and the *masked token* exposed by `XorCsrfTokenRequestAttributeHandler` to forms or APIs. When the browser sends the token back, `CsrfTokenRequestHandler.resolveCsrfTokenValue(...)` must **interpret the right representation** so `CsrfFilter` can compare it against the raw token. Confusing the two representations is a common reason requests return `403 Forbidden` even when learners see both a CSRF cookie and header present.

This lesson belongs to the **CSRF on Servlet** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. The module covers CSRF, CORS, security headers, CSP, HSTS, the HTTP firewall, and session protection across both Servlet and Reactive stacks, along with testing attack scenarios and diagnosing security conflicts in deployment. This lesson analyzes the token path in **Servlet** (`CsrfFilter`, `CsrfTokenRepository`, `CsrfTokenRequestHandler`, `HttpServletRequest`); WebFlux uses different reactive APIs.

**Target outcomes:** explain raw/masked tokens, read `CsrfToken.getToken()` accurately by context, determine how headers and form parameters are prioritized, know which handler decodes which token, design contracts for forms and SPAs, thoroughly test valid/invalid token requests, and distinguish format mismatches from token lifecycle errors.

## 1. Two Representations of the Same Token

Suppose the repository has saved an expected token `T` for the user's session. The server can deliver the token to the browser in two ways:

- **Raw token:** exposes the exact string `T`. This is typically the value generated/stored by the repository, such as in `HttpSession` or the `XSRF-TOKEN` cookie.
- **Masked token:** transforms `T` into a different string `M` using a random mask, while `M` contains enough information for the request handler to recover `T`.

```text
Expected value stored by repository:     T

Path A – raw/plain:
  Server exposes                    T
  Client sends back                 T
  Plain request handler returns     T
  CsrfFilter compares               T == T → passes CSRF

Path B – XOR/masked:
  Server exposes             M = mask(T, R)
  Client sends back                 M
  XOR request handler decodes       T
  CsrfFilter compares               T == T → passes CSRF
```

`R` is the random data used when creating the masked representation. **A mask is not a new expected token**, because the repository can keep `T` unchanged. Another request can use mask `R2` to expose `M2` differing from `M1` while still recovering `T`.

Conversely, if a client sends `M` to a handler that only understands raw values, the handler returns `M` itself; the check `M == T` fails. If a client sends `T` to a handler expecting only masked values, decoding fails. That is a **representation contract mismatch**, not necessarily a token generation error.

### Why Do We Need Masked Tokens?

If a static raw token appears in multiple **compressed** HTML responses, certain conditions can enable **BREACH** side-channel attacks to infer secrets from compressed response size differences. `XorCsrfTokenRequestAttributeHandler` makes the reflected representation **vary randomly** across exposures to mitigate that risk.

Masking **is not end-to-end encryption**. Someone able to read the full masked representation who knows the algorithm can still recover the raw token because the payload includes the mask data. Masking's value lies in reducing secret leakage via **compression signals**, not hiding tokens from same-origin scripts. Therefore CSP, XSS defenses, HTTPS, `Secure` cookies, and authorization remain essential.

## 2. Components Participating in the Verification Chain

| Component | Responsibility | Data Seen |
| --- | --- | --- |
| `CsrfTokenRepository` | Generates, saves, loads, clears expected token; may load on demand | **Raw token** `T` |
| `CsrfTokenRequestHandler.handle(...)` | Exposes a `CsrfToken` to the request/view | Raw `T` or masked `M` depending on handler |
| HTML/JavaScript client | Receives token representation and sends it back via header/form parameter | Exact value required by contract |
| `CsrfTokenRequestHandler.resolveCsrfTokenValue(...)` | Reads client-submitted token and returns value for verification | Raw `T` after resolution |
| `CsrfFilter` | Selects requests needing CSRF, loads expected token, compares, and rejects invalid requests | Compares resolved value against `T` |

Do not confuse `CsrfTokenRepository` with `CsrfTokenRequestHandler`: the repository **never reads client headers directly**; the request handler **never makes the final accept/reject decision**. `CsrfFilter` enforces the token requirement (by default on unsafe methods) and typically returns HTTP `403` when missing or wrong.

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as CsrfFilter
    participant R as CsrfTokenRepository
    participant H as CsrfTokenRequestHandler
    participant C as MVC Controller/View
    B->>F: GET /account/edit
    F->>R: loadDeferredToken(request, response)
    R-->>F: DeferredCsrfToken
    F->>H: handle(..., Supplier<CsrfToken>)
    F->>C: GET continues
    C->>H: Reads request attribute _csrf
    H->>R: When needed: load or generate/save token T
    H-->>C: Exposes T or mask(T,R)
    C-->>B: HTML with _csrf / JSON returning token
    B->>F: POST /account/edit + cookie + submitted value
    F->>R: Fetch expected raw token T
    F->>H: resolveCsrfTokenValue(request, T)
    H-->>F: Resolved raw value or null
    alt Value equals T
        F->>C: Continue security steps and processing
    else Missing, wrong, or wrong representation
        F-->>B: 403 Forbidden
    end
```

The diagram shows the overall flow. A `GET` does not have to create a token/session if no component accesses the token; `DeferredCsrfToken` can postpone loading until a view/controller actually needs it.

## 3. The Two Directions of `CsrfTokenRequestHandler`

Servlet interface in Spring Security 6.x:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.util.function.Supplier;
import org.springframework.security.web.csrf.CsrfToken;

public interface CsrfTokenRequestHandler {

    void handle(
        HttpServletRequest request,
        HttpServletResponse response,
        Supplier<CsrfToken> csrfToken);

    String resolveCsrfTokenValue(
        HttpServletRequest request,
        CsrfToken csrfToken);
}
```

**`handle(...)`** implements the server → request/view direction. It exposes a `CsrfToken` object as a request attribute, usually `_csrf`, for views or controllers to access when needed. The exposed object may be a wrapper holding a masked token.

**`resolveCsrfTokenValue(...)`** implements the client → server direction. When a `POST` is protected, `CsrfFilter` calls this method to retrieve the client-submitted value. With the XOR handler, it also unmasks the value to return **the raw token**. Then `CsrfFilter` compares it against the expected raw token from the repository.

Three common methods of `CsrfToken`:

```java
String value = csrfToken.getToken();
String parameter = csrfToken.getParameterName();
String header = csrfToken.getHeaderName();
```

**Context note for `getToken()`:**

- Original `CsrfToken` returned by the repository: `getToken()` is the **expected raw token**.
- `CsrfToken` exposed on the request by `XorCsrfTokenRequestAttributeHandler`: `getToken()` may be a **masked token**.
- Exposed by the plain `CsrfTokenRequestAttributeHandler`: `getToken()` is normally the **raw token**.

Never conclude the raw token changed merely by seeing two different `${_csrf.token}` values in HTML.

## 4. When the Client Submits a Token, Where Does the Handler Look?

A standard handler in the request-attribute family typically looks up the client-submitted value using names from the token:

1. An HTTP header matching `csrfToken.getHeaderName()`, e.g., `X-CSRF-TOKEN` or `X-XSRF-TOKEN`.
2. If no matching header value is present, a request parameter matching `csrfToken.getParameterName()`, usually `_csrf`.

This header-first precedence depends on the handler, though it is the typical behavior in Spring Security Servlet 6.x. If a custom handler alters the order, test against the exact contract written.

| Incoming Request | What the Handler Sees | Expected Outcome |
| --- | --- | --- |
| Correctly named `X-CSRF-TOKEN: <token>` | Header value | Compared after raw/masked resolution |
| `application/x-www-form-urlencoded` form with `_csrf=<token>` | Request parameter | Must use the expected token representation |
| JSON body `{"_csrf":"..."}` with no header | Not automatically treated as a request parameter | Usually missing token at CSRF step |
| Wrong header name, e.g. `X-CSRF-TOKEN` when server expects `X-XSRF-TOKEN` | No matching header | Can appear missing even though browser shows a header |
| Both header and form carry different tokens | Header is typically picked first | Can fail even if the form holds a valid token |

**Header names are not fixed across all repositories.** `HttpSessionCsrfTokenRepository` typically advertises `X-CSRF-TOKEN`; `CookieCsrfTokenRepository` typically advertises `X-XSRF-TOKEN` with the `XSRF-TOKEN` cookie. Use `getHeaderName()`/`getParameterName()` or a verified frontend/backend contract.

When the server rejects a request, open the Network panel to inspect **the actual request sent**, rather than only checking JavaScript variables prepared before `fetch(...)`.

## 5. How Does Resolving Masked Tokens with XOR Work?

`XorCsrfTokenRequestAttributeHandler` uses a random mask when exposing tokens. Conceptual model:

1. The repository stores raw token `T` as bytes of the string.
2. The handler generates random bytes `R` of matching length.
3. The handler computes the XORed part: `X = T XOR R`.
4. A masked string `M` carries both `R` and `X`, encoded into a form safe for HTTP forms/headers.
5. Upon receiving `M`, the handler decodes it, splits `R` and `X`, computes `X XOR R = T`, and returns the raw token to the filter.

```text
Raw token T:  01010101 00110110  ...
Random R:     11110000 10001001  ...
XOR result:   10100101 10111111  ...

Masked M = encode(R || (T XOR R))
Resolve(M) = decode(M) -> R, X -> R XOR X = T
```

The above describes the *idea*, not a byte-format spec, cryptographic API, or Spring Security source code. **Never write your own XOR encoder/decoder for production** based on this simplified sketch: use the library's request handler to avoid subtle bugs with format, UTF-8, encoding, randomness, and malformed input handling.

```mermaid
flowchart LR
    T["Repository stores raw token T"] --> A["XOR handler: mask with R1"]
    T --> B["XOR handler: mask with R2"]
    A --> M1["Form #1 has masked M1"]
    B --> M2["Form #2 has masked M2"]
    M1 --> D["Resolver: remove mask -> T"]
    M2 --> D
    D --> F["CsrfFilter compares T with expected token"]
```

Because `R1` and `R2` are chosen randomly, `M1` generally differs from `M2`, even while raw token `T` stays unchanged. Therefore **never use masked strings to detect whether a session changed**. Inspect the session/cookie and repository state instead.

### What Errors Can Sending Raw to an XOR Handler Cause?

If a client sends `T` instead of `M`, the XOR resolver may fail to decode the expected structure or decode into an invalid value. The resolved token becomes `null` or mismatches `T`, and `CsrfFilter` rejects the request.

Conversely, the plain handler simply reads and returns the received string. If a client sends masked `M` to the plain handler, the result remains `M` rather than `T`; comparison against the repository's raw token fails.

| Server-Side Handler | Client Sends Raw `T` | Client Sends Masked `M` |
| --- | --- | --- |
| `CsrfTokenRequestAttributeHandler` | Reads as `T`, works when repository expects `T` | Reads as `M`, usually mismatches `T` |
| `XorCsrfTokenRequestAttributeHandler` | Not the masked format expected by the handler | Decodes `M` into `T` for verification |
| Custom SPA handler | Depends on resolver branch (raw header, masked form, etc.) | Depends on client contract and resolver branch |

This is why **"the cookie and header have the same value" is not enough** to conclude CSRF must pass: you must check which representation the handler expects.

## 6. MVC Form Flow: Values in HTML Are Typically Masked

In a Spring Security 6.x app using `HttpSessionCsrfTokenRepository` and the XOR handler, controllers/views can access request attribute `_csrf`:

```java
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestAttribute;

@Controller
class AccountPageController {

    @GetMapping("/account/edit")
    String editForm(@RequestAttribute("_csrf") CsrfToken csrfToken) {
        // getToken() triggers the current masked representation when needed.
        String valueForForm = csrfToken.getToken();
        return "account/edit";
    }
}
```

`valueForForm` illustrates when the token is read; templates can reference `_csrf` directly without needing such a local variable.

With Thymeleaf:

```html
<form method="post" action="/account/email">
  <label for="email">New email</label>
  <input id="email" name="email" type="email" required>

  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">

  <button type="submit">Save email</button>
</form>
```

When rendered, `_csrf.token` can be `M`, not the raw `T` stored by the repository. The browser sends `M` verbatim upon submit:

```http
POST /account/email HTTP/1.1
Host: app.example
Cookie: JSESSIONID=<session-that-rendered-form>
Content-Type: application/x-www-form-urlencoded

email=learner%40example.com&_csrf=<masked-token-M>
```

The XOR resolver reads the `_csrf` form parameter and recovers `T`; `CsrfFilter` compares `T` against the session's expected token. JavaScript **does not** need to decode the token inside the HTML form.

Some Thymeleaf/Spring MVC integrations automatically insert the hidden CSRF field when a form uses `th:action`. Inspect the **actual rendered HTML** to avoid inserting two `_csrf` fields or misreading an unprocessed template.

### Can an Older Form Send a Different Masked Token from a Newer Form?

Yes. If two forms were rendered in the same session while raw token `T` was still valid, they can receive two different masked representations, both of which still resolve back to `T`. Only when **the expected token is no longer `T`** (e.g., logout, login, token deletion, or session timeout) does the old masked token fail under the new state.

This helps distinguish:

- **Masked token changed:** merely a different randomized representation; does not affect validity.
- **Expected raw token changed:** the old representation still decodes cleanly to `T`, yet `T` is no longer the current expected value.

## 7. Token-Returning API Flow: Preserve the Server-Issued Representation

An SPA does not necessarily have to read a raw token from a cookie. With a session-backed repository and XOR handler, you can issue **masked tokens** via a JSON endpoint and require the client to return **that exact representation**.

Spring MVC example:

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
    ResponseEntity<CsrfDetails> csrf(
            @RequestAttribute("_csrf") CsrfToken csrfToken) {

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new CsrfDetails(
                csrfToken.getHeaderName(),
                csrfToken.getParameterName(),
                csrfToken.getToken()));
    }

    record CsrfDetails(
        String headerName, String parameterName, String token) {}
}
```

This snippet assumes the request passes through a CSRF-enabled `SecurityFilterChain`, the controller is permitted, and the handler exposes `_csrf`. With the XOR handler, `csrfToken.getToken()` may carry a **masked token**. `Cache-Control: no-store` helps prevent caches from accidentally storing token responses; you still need appropriate access and CORS policies.

Same-origin JavaScript:

```javascript
async function currentCsrf() {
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

async function changeEmail(email) {
  const csrf = await currentCsrf();

  return fetch("/account/email", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      [csrf.headerName]: csrf.token
    },
    body: JSON.stringify({ email })
  });
}
```

The example assumes `/account/email` exists, accepts JSON, and the caller is authenticated/authorized. The client sends back the exact token string issued by the endpoint, without Base64-decoding or XORing it into something else. Server-side `CsrfFilter` and the handler resolve the representation.

**For session-based repositories**, the browser must preserve the session between fetching and submitting the token. If the session cookie is lost between requests, the masked token still decodes to the original raw token, yet no longer matches the current session's expected raw token.

### Can a Header Carry a Masked Token?

Yes. A header is simply **a transport channel for the value**. If the handler uses an XOR resolver for headers, headers can carry server-issued masked tokens. Never assume "headers are always raw and forms are always masked": that is merely a **convention** in certain hybrid SPA setups, not an HTTP or Spring Security rule.

## 8. Cookie–Header Flow: Why Do SPAs Usually Send Raw Tokens?

With `CookieCsrfTokenRepository`, defaults typically look like:

| Location | Common Name | Representation Type |
| --- | --- | --- |
| Response cookie | `Set-Cookie: XSRF-TOKEN=...` | **Raw token** stored by repository |
| Request cookie | `Cookie: XSRF-TOKEN=...` | Expected raw token sent back by browser |
| Request header set by JavaScript | `X-XSRF-TOKEN: ...` | Usually the raw token read from cookie |
| Form parameter | `_csrf` | Can be a masked token if views use the XOR handler |

A typical same-origin SPA request:

```http
POST /api/profile HTTP/1.1
Host: app.example
Cookie: XSRF-TOKEN=<raw-token-T>; JSESSIONID=<session>
X-XSRF-TOKEN: <raw-token-T>
Content-Type: application/json

{"displayName":"Learner"}
```

**An auto-sent cookie does not substitute for the header.** The browser may attach the `XSRF-TOKEN` cookie per cookie policy, yet the client must explicitly supply the token via a header or form parameter to pass CSRF.

If the server uses the default XOR handler for headers too, the raw header `T` cannot be decoded in masked format. The request fails with `403` even though cookie and header appear to match. Here the cause is not a missing token, but **a conflict between the representation the client sends and the resolver the server uses**.

There are two architectural choices:

1. **Issue masked tokens to the SPA** via forms/JSON and return them to the XOR handler, keeping the repository/session and verification rules uniform.
2. **Keep using raw cookie–header** while choosing a request handler capable of reading raw headers, optionally keeping XOR for masked forms.

Never fix this by disabling CSRF across an API that uses login cookies.

## 9. Hybrid Handler Setup: XOR for Forms, Raw for SPA Headers

For applications combining HTML forms and cookie-reading JavaScript, you can establish a clear contract:

- **Forms:** receive masked tokens from request attribute `_csrf`, submit via `_csrf` parameter, and resolve with the XOR handler.
- **SPA:** reads raw token from `XSRF-TOKEN` cookie, sends it in `X-XSRF-TOKEN` header, and resolves with the plain handler.
- **Repository:** `CookieCsrfTokenRepository` still generates/saves/reads the expected raw token in the cookie.
- **Filter:** `CsrfFilter` compares the final resolved value against the expected raw token regardless of how it was originally represented.

Servlet implementation (Spring Security 6.x):

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.util.function.Supplier;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;
import org.springframework.security.web.csrf.CsrfTokenRequestHandler;
import org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler;
import org.springframework.util.StringUtils;

public final class SpaCsrfTokenRequestHandler
        implements CsrfTokenRequestHandler {

    private final CsrfTokenRequestHandler raw =
        new CsrfTokenRequestAttributeHandler();

    private final CsrfTokenRequestHandler masked =
        new XorCsrfTokenRequestAttributeHandler();

    @Override
    public void handle(
            HttpServletRequest request,
            HttpServletResponse response,
            Supplier<CsrfToken> csrfToken) {
        // Keep masked token for views/forms.
        masked.handle(request, response, csrfToken);

        // Eagerly load token so the SPA can receive the CSRF cookie when needed.
        csrfToken.get();
    }

    @Override
    public String resolveCsrfTokenValue(
            HttpServletRequest request,
            CsrfToken csrfToken) {
        String headerValue = request.getHeader(
            csrfToken.getHeaderName());

        CsrfTokenRequestHandler resolver =
            StringUtils.hasText(headerValue) ? raw : masked;

        return resolver.resolveCsrfTokenValue(request, csrfToken);
    }
}
```

Branching logic explained:

```mermaid
flowchart TD
    A["POST with client-submitted token"] --> B{"Does X-XSRF-TOKEN header have a value?"}
    B -- "Yes" --> C["Plain resolver reads raw header"]
    B -- "No" --> D["XOR resolver reads masked form"]
    C --> E["Resolved raw value"]
    D --> E
    E --> F{"Does raw value match repository's raw token?"}
    F -- "Yes" --> G["CsrfFilter lets request proceed"]
    F -- "No" --> H["CsrfFilter returns 403"]
```

This is a **specific design convention**, not automatic detection of raw vs. masked tokens. Because any header presence selects the raw branch, a client sending a **masked token in a header** will fail. Supporting multiple client conventions requires another protocol or clearer selection criteria, avoiding heuristic guessing from string contents.

### Integrating into `SecurityFilterChain`

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

@Configuration
class SecurityConfig {

    @Bean
    SecurityFilterChain web(HttpSecurity http) throws Exception {
        CookieCsrfTokenRepository repository =
            CookieCsrfTokenRepository.withHttpOnlyFalse();

        repository.setCookieCustomizer(cookie -> cookie
            .path("/")
            .sameSite("Lax")
            .secure(true));

        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/csrf", "/login", "/assets/**")
                    .permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(csrf -> csrf
                .csrfTokenRepository(repository)
                .csrfTokenRequestHandler(
                    new SpaCsrfTokenRequestHandler()));

        return http.build();
    }
}
```

This example fits Spring Security Servlet 6.1+ and **HTTPS** environments (`secure(true)`). In older versions, cookie customization APIs may differ; verify against your project version. `withHttpOnlyFalse()` only makes the **CSRF cookie** readable by JavaScript; it is never a reason to disable `HttpOnly` on login session cookies.

Calling `csrfToken.get()` inside `handle(...)` preloads the token, which helps if the SPA expects the token cookie on initial bootstrap. In exchange, the handler may trigger repository accesses on GET requests that do not need tokens. If you prefer laziness, you can **remove the eager call** and use a `GET /csrf` endpoint that explicitly accesses `_csrf.token` when the SPA needs a token.

### Bootstrap Endpoint with Cookie Repository

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestAttribute;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CsrfCookieController {

    @GetMapping("/csrf")
    ResponseEntity<Void> prepare(
            @RequestAttribute("_csrf") CsrfToken token) {
        token.getToken();
        return ResponseEntity.noContent()
            .cacheControl(CacheControl.noStore())
            .build();
    }
}
```

The endpoint reads the token exposed by the handler to trigger the deferred token when needed. If no cookie exists yet, the repository emits `Set-Cookie: XSRF-TOKEN=...`. If a valid cookie already exists, a new cookie does not always have to be emitted. With this setup, JavaScript reads the raw cookie and sends the raw header; **never send the masked representation from `_csrf` as a raw header**.

## 10. Matrix: Choosing the Right Token Representation and Resolver

| Case | Source Client Receives | Client Submits | Matching Resolver |
| --- | --- | --- | --- |
| Pure MVC form on Spring Security 6.x | `_csrf.token` from XOR handler | Masked `_csrf` parameter | XOR |
| SPA receiving JSON `_csrf.token` from XOR handler | JSON containing masked token | Header with same masked representation | XOR |
| SPA reading `XSRF-TOKEN` cookie | Cookie raw token | Raw `X-XSRF-TOKEN` header | Plain |
| MVC form with plain handler | Raw `_csrf.token` | Raw `_csrf` parameter | Plain |
| Masked forms + raw SPA in same app | Two different sources | Masked form; raw header | Hybrid handler with explicit contract |
| Client invents a token | Not issued by repository | Arbitrary header/form | No resolver makes it valid |
| Client uses token from an old session | Valid token whose lifecycle ended | Old header/form | Even if decoded, mismatches new expected token |

To choose the right setup, answer **three questions in order**:

1. **Where is the expected token stored?** In `HttpSession`, the `XSRF-TOKEN` cookie, or another repository?
2. **Which representation does the client receive?** Raw token from cookie, raw token from plain handler, or masked token exposed by XOR handler?
3. **Through which channel does the client return it?** Form parameter or header, and how does the server pick the corresponding resolver?

Bugs usually arise when step 2's answer conflicts with step 3, or step 1 changed due to session timeout/token deletion.

## 11. Unit Tests: Proving Raw and Masked Resolve Differently

To see the difference without depending on HTTP cookies or sessions, use `spring-test`, `spring-security-web`, and JUnit 5 with a mock raw token:

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;
import org.springframework.security.web.csrf.DefaultCsrfToken;
import org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler;

import static org.junit.jupiter.api.Assertions.*;

class RawMaskedCsrfTokenTest {

    @Test
    void maskedFormResolvesToOriginalToken() {
        CsrfToken stored = new DefaultCsrfToken(
            "X-CSRF-TOKEN", "_csrf", "raw-token-for-test");
        var xor = new XorCsrfTokenRequestAttributeHandler();
        var getRequest = new MockHttpServletRequest("GET", "/form");

        xor.handle(getRequest, new MockHttpServletResponse(), () -> stored);

        CsrfToken published =
            (CsrfToken) getRequest.getAttribute("_csrf");
        assertNotNull(published);
        String maskedValue = published.getToken();
        assertNotEquals(stored.getToken(), maskedValue);

        var post = new MockHttpServletRequest("POST", "/form");
        post.addParameter("_csrf", maskedValue);

        assertEquals(stored.getToken(),
            xor.resolveCsrfTokenValue(post, stored));

        var plain = new CsrfTokenRequestAttributeHandler();
        assertEquals(maskedValue,
            plain.resolveCsrfTokenValue(post, stored));
        assertNotEquals(stored.getToken(),
            plain.resolveCsrfTokenValue(post, stored));
    }
}
```

The test proves: **XOR resolves masked into raw**, whereas plain keeps the masked string untouched. The test does not invoke `CsrfFilter`, so the handler returning a different string does not produce HTTP 403 by itself. The filter performs the comparison and rejection.

### Two Different Masked Tokens Still Resolve to the Same Raw Token

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.DefaultCsrfToken;
import org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler;

import static org.junit.jupiter.api.Assertions.*;

class MultipleMaskedTokensTest {

    @Test
    void differentMasksResolveToSameRawValue() {
        CsrfToken stored = new DefaultCsrfToken(
            "X-CSRF-TOKEN", "_csrf", "same-raw-token");
        var xor = new XorCsrfTokenRequestAttributeHandler();

        var first = new MockHttpServletRequest("GET", "/form");
        xor.handle(first, new MockHttpServletResponse(), () -> stored);
        String masked1 = ((CsrfToken) first.getAttribute("_csrf"))
            .getToken();

        var second = new MockHttpServletRequest("GET", "/form");
        xor.handle(second, new MockHttpServletResponse(), () -> stored);
        String masked2 = ((CsrfToken) second.getAttribute("_csrf"))
            .getToken();

        assertNotEquals(masked1, masked2);

        var post1 = new MockHttpServletRequest("POST", "/form");
        post1.addParameter("_csrf", masked1);
        var post2 = new MockHttpServletRequest("POST", "/form");
        post2.addParameter("_csrf", masked2);

        assertEquals(stored.getToken(),
            xor.resolveCsrfTokenValue(post1, stored));
        assertEquals(stored.getToken(),
            xor.resolveCsrfTokenValue(post2, stored));
    }
}
```

The test observes **representation randomization** with the same raw token. The probability of two random masks colliding is negligible, and the test does not prove the raw token changed (on the contrary, it intentionally reuses the same `stored`).

## 12. Testing the Hybrid Handler: Do Masked Forms and Raw Headers Resolve to the Same Value?

When implementing `SpaCsrfTokenRequestHandler` from section 9, test both resolution branches independently. The JUnit snippet below mocks the expected raw token:

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.DefaultCsrfToken;

import static org.junit.jupiter.api.Assertions.*;

class SpaCsrfResolverTest {

    @Test
    void rawHeaderAndMaskedFormBothResolveToExpectedToken() {
        CsrfToken stored = new DefaultCsrfToken(
            "X-XSRF-TOKEN", "_csrf", "expected-raw-value");

        var handler = new SpaCsrfTokenRequestHandler();
        var initialGet = new MockHttpServletRequest("GET", "/form");
        handler.handle(
            initialGet, new MockHttpServletResponse(), () -> stored);

        CsrfToken exposed =
            (CsrfToken) initialGet.getAttribute("_csrf");
        assertNotNull(exposed);
        String maskedFormValue = exposed.getToken();
        assertNotEquals(stored.getToken(), maskedFormValue);

        var rawHeaderRequest =
            new MockHttpServletRequest("POST", "/api/profile");
        rawHeaderRequest.addHeader(
            stored.getHeaderName(), stored.getToken());

        assertEquals(stored.getToken(),
            handler.resolveCsrfTokenValue(rawHeaderRequest, stored));

        var maskedFormRequest =
            new MockHttpServletRequest("POST", "/account/email");
        maskedFormRequest.addParameter("_csrf", maskedFormValue);

        assertEquals(stored.getToken(),
            handler.resolveCsrfTokenValue(maskedFormRequest, stored));
    }

    @Test
    void wrongRawHeaderDoesNotBecomeValidAutomatically() {
        CsrfToken stored = new DefaultCsrfToken(
            "X-XSRF-TOKEN", "_csrf", "expected-value");
        var handler = new SpaCsrfTokenRequestHandler();
        var request = new MockHttpServletRequest("POST", "/api/save");
        request.addHeader("X-XSRF-TOKEN", "incorrect-value");

        // Resolver reads the wrong value from client.
        assertEquals("incorrect-value",
            handler.resolveCsrfTokenValue(request, stored));
        assertNotEquals(stored.getToken(),
            handler.resolveCsrfTokenValue(request, stored));
        // CsrfFilter, not the handler, will reject this request.
    }
}
```

These checks **do not test authentication or authorization**. They simply verify how values are resolved before the filter compares them. A handler returning whatever string the client sent (even an incorrect one) can still be behaving properly.

### Testing Missing and Malformed Inputs

Add handler-level cases for:

| Input | Expected Observation |
| --- | --- |
| No header and no parameter | Resolver finds no valid value |
| Wrong raw header in hybrid handler | Resolver returns the wrong raw string; filter must reject |
| Truncated or corrupted masked token | XOR resolver cannot recover the original raw token |
| Valid masked token, yet repository rotated the raw token | Decodes to old raw token, yet filter compares against new raw token and rejects |
| Malformed header present alongside valid masked form token | If contract prioritizes raw headers, the bad header can cause the whole request to fail |

Never try to "fix" malformed token strings by guessing byte encodings or trying arbitrary variants in production. Use a handler with a deterministic contract and let the filter reject invalid inputs.

## 13. Integration Test Through `CsrfFilter` and `MockMvc`

Handler unit tests show how a masked token is resolved, but do not prove **repository + filter + session** work across requests. An integration test can:

1. Call `GET /csrf` to obtain the server-issued token representation.
2. Keep the `MockHttpSession` from that request.
3. Call `POST /profile` in the same session without a token → `403`.
4. Call `POST /profile` in the same session with a fake token → `403`.
5. Call `POST /profile` in the same session with the server-issued masked token → proceeds to controller.

Spring Security 6.x Servlet configuration example with session repository and XOR handler:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;
import org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler;

@Configuration
class ServletSecurityConfig {

    @Bean
    SecurityFilterChain web(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/csrf", "/login").permitAll()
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

You can reuse the `GET /csrf` endpoint from section 7 alongside a test controller:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ProfileController {

    @PostMapping("/profile")
    ResponseEntity<Void> save() {
        return ResponseEntity.noContent().build();
    }
}
```

Spring Boot + JUnit 5 + `spring-security-test`:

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
class CsrfRepresentationIntegrationTest {

    @Autowired
    MockMvc mvc;

    @Autowired
    ObjectMapper json;

    @Test
    void validMaskedHeaderCanBeVerifiedAgainstSessionToken()
            throws Exception {

        MvcResult issued = mvc.perform(get("/csrf"))
            .andExpect(status().isOk())
            .andReturn();

        JsonNode body = json.readTree(
            issued.getResponse().getContentAsString());
        String header = body.path("headerName").asText();
        String masked = body.path("token").asText();

        assertFalse(header.isBlank());
        assertFalse(masked.isBlank());

        MockHttpSession session = (MockHttpSession)
            issued.getRequest().getSession(false);
        assertNotNull(session);

        mvc.perform(post("/profile").session(session))
            .andExpect(status().isForbidden());

        mvc.perform(post("/profile").session(session)
                .header(header, "not-a-valid-masked-value"))
            .andExpect(status().isForbidden());

        mvc.perform(post("/profile").session(session)
                .header(header, masked))
            .andExpect(status().isNoContent());

        // Representation from the session above is not valid for a new request.
        mvc.perform(post("/profile").header(header, masked))
            .andExpect(status().isForbidden());
    }
}
```

**Preconditions:** the project has a `GET /csrf` controller returning JSON with `headerName`, `parameterName`, and `token`; `POST /profile` returns `204`; the CSRF chain is enabled; and the test user is authorized. If real rules return a different status, update assertions accordingly.

The test uses `MockHttpSession` to ensure the expected raw token in the session remains the one issued on GET. **Never take a token issued for session A and send it with session B**; even though the masked token decodes to the old raw token, the filter must still compare against the current request's expected raw token.

### What Does `with(csrf())` Test?

In `spring-security-test`, the helper:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;

// Illustrative in a test with a configured MockMvc:
mockMvc.perform(post("/profile").with(csrf()));
mockMvc.perform(post("/profile")
    .with(csrf().useInvalidToken()));
```

conveniently builds requests with valid/invalid tokens for filter testing. However, the helper **does not replace testing the real token issuance cycle**, because it does not prove the server renders masked tokens, JavaScript keeps the right format, or cookies/sessions persist across requests. To test raw/masked bugs, test **GET fetch token → preserve context → POST submit right representation**.

## 14. Distinguishing Format Mismatches from Stale Tokens or Lost State

When a request returns `403`, at least three scenarios must be separated:

**Case A — wrong representation:** the client sends raw `T` in a header while the XOR resolver expects masked `M`. `CsrfTokenRepository` may still store `T` accurately, yet the handler does not return a `T` that passes filter verification.

**Case B — wrong expected token:** the client sends a structurally valid masked `M_old` that decodes to `T_old`; however, the repository has generated a new `T_new` after login/logout, session timeout, or token deletion. `CsrfFilter` compares `T_old != T_new` and rejects.

**Case C — client token not found:** the form lacks `_csrf`, JavaScript omitted the header, or sent the wrong header name; the handler has no value to resolve. If the request falls under CSRF protection, the filter rejects even if the browser still sends the auth cookie.

```text
         Does a client-submitted value exist?
                   |
             +-----+-----+
             |           |
            No          Yes
             |           |
       Missing field/     v
       right header?  Does it match the representation
                      expected by the handler?
                          |
                     +----+----+
                     |         |
                    No        Yes
                     |         |
                Raw/masked      v
                mismatch    Resolves to raw T_client
                                      |
                                      v
                            Compare with repository T_server
                                      |
                                 +----+----+
                                 |         |
                               Match    Different
                                 |         |
                             Pass CSRF    403
```

This is a diagnostic model. An actual **HTTP 403** can also originate from `AuthorizationFilter` or another filter after CSRF passes, so always pinpoint where the error arose.

### When Do `MissingCsrfTokenException` and `InvalidCsrfTokenException` Occur?

In many modern Servlet paths, `CsrfFilter` uses expected-token information loaded from `DeferredCsrfToken` to distinguish **no expected token saved yet** from **client-submitted token mismatch**. The outcome can surface as `MissingCsrfTokenException` or `InvalidCsrfTokenException`.

However, do not assume every "missing HTTP header" error must throw an exception named *Missing*: if the repository **already** holds an expected token yet the client omitted the header, execution can still take the invalid-token branch. Inspect **expected-token context** and the actual exception rather than judging from exception name alone.

### Diagnostic Lookup Table

| Symptom | Likely Cause | Check First |
| --- | --- | --- |
| Hidden field has different tokens after two GETs | XOR generated a new mask | Same session and is the raw token still valid? |
| `XSRF-TOKEN` and `X-XSRF-TOKEN` match yet `403` | Raw header fed to XOR resolver | `CsrfTokenRequestHandler` and resolver selection |
| Form got token from XOR handler yet plain handler runs on POST | Masked token never decoded | Handler config between GET and POST |
| JSON body has `_csrf` yet header is missing | Handler doesn't auto-parse JSON fields | Request headers and form parameters |
| Wrong header name | Repository advertises a different name than client sends | `CsrfToken.getHeaderName()` |
| `POST /login` has `permitAll()` yet still returns `403` | CSRF runs before authorization | Does login form have a valid token field? |
| Old token fails after login/logout | Raw token cleared/rotated | Refresh flow and new cookie/session |
| Form stays open long then `POST` fails | Session timeout or token invalidation | Did GET and POST share the same session? |
| Fails only when switching nodes | Session store not shared | Sticky sessions, replication, routing |
| Header has token, yet `POST` still gets `403` | Could be CSRF or missing permissions | Exception type and blocking filter |
| `OPTIONS` fails before POST | Invalid CORS preflight | Allowed headers, methods, credentials, origin |

A practical investigation workflow:

1. **Identify the chain** handling the URL/method, as multiple `SecurityFilterChain` beans can have different handlers/repositories.
2. **Identify the repository** and whether an expected value exists for the current session/cookie.
3. **Identify the token source:** form `_csrf.token`, JSON response, or raw `XSRF-TOKEN` cookie.
4. **Identify the representation:** raw or masked? Did the client transform or cache an old token?
5. **Identify the channel:** actual header, form parameter, field name, and handler precedence.
6. **Identify the resolver** called by the server and the raw result before comparison (use dummy values in tests; never log real tokens).
7. **Identify the rejecting step:** CSRF, CORS, authentication, authorization, HTTP firewall, or business logic.

Temporary logging can be enabled in development:

```properties
logging.level.org.springframework.security.web.FilterChainProxy=DEBUG
logging.level.org.springframework.security.web.csrf=TRACE
```

Never log real tokens, session IDs, or cookies into shared logs; diagnosing from **presence/absence**, field names, resolver type, and exception suffices in most cases.

## 15. Security Boundaries Beyond Raw/Masked Tokens

Masking reduces BREACH risk when tokens appear in compressed HTML, but does not replace the module's other defense barriers.

| Mechanism | Relationship with Raw/Masked Tokens |
| --- | --- |
| **CSRF token + `CsrfFilter`** | Blocks unsafe requests lacking valid CSRF proof under auto-sent credentials |
| **XOR masking** | Randomizes exposed token representation to mitigate compression side channels |
| **CSP and XSS defenses** | Reduces ability of malicious same-origin scripts to grab/use tokens; masking does not stop XSS |
| **CORS** | Governs certain cross-origin JavaScript interactions; custom CSRF headers can trigger preflight |
| **`SameSite`** | Reduces many cross-site browser cookie transmissions, yet is not a complete replacement for CSRF |
| **HTTPS, HSTS, `Secure` cookie** | Protects transport channel/cookies when configured properly |
| **`HttpOnly` cookie** | Limits JS cookie reading; does not stop browsers from auto-sending cookies and does not replace CSRF checks |
| **HTTP firewall** | Rejects certain malformed requests before deeper processing |
| **Session management** | Defines timeouts/invalidation and how long expected tokens remain valid |

### What If the Website Has XSS?

Malicious JavaScript executing on the **same origin** can steal tokens from HTML or call APIs like a legitimate page script. A masked token contains enough data for the request handler to decode and **is not a mechanism for hiding tokens from same-origin scripts**. Enforce untrusted input control, context-aware encoding, CSP, avoiding dangerous DOM sinks, and endpoint protection.

### What If Frontend and Backend Are Cross-Origin?

A frontend at `https://app.example.com` calling an API at `https://api.example.com` must check:

- Does the browser send session/token cookies to the API per `SameSite`, `Domain`, `Path`, `Secure`, and `credentials`?
- Can frontend JavaScript read the API's `XSRF-TOKEN` cookie? For host-only cookies, usually **no**.
- Is `X-XSRF-TOKEN` listed in CORS allowed headers? Does preflight succeed?
- Does the API serve tokens over JSON with strict CORS if the frontend cannot read cookies?

Never widen cookie `Domain` to every subdomain just so JavaScript can read `XSRF-TOKEN`: that enlarges the trust boundary and can create cookie injection risks for double-submit cookies. Nor should you open CORS permissively just to silence `POST` errors.

### Must Raw Tokens Be Bound to a Session?

`HttpSessionCsrfTokenRepository` stores raw tokens in `HttpSession`; `CookieCsrfTokenRepository` stores raw tokens in cookies under the double-submit pattern. **The two models have different threat models.** Masking does not bind a cookie token to a user identity or defend against cookie injection by an untrusted subdomain. When assessing security, inspect session protection, cookie scope, subdomains, TLS, and your active authentication mechanism.

An API using solely bearer tokens explicitly placed in headers by the client may warrant a different CSRF assessment from an API using auto-sent auth cookies. Never deduce "REST/stateless needs no CSRF" if the browser still automatically sends credentials.

### Servlet and Reactive

`CsrfTokenRequestHandler`, `HttpServletRequest`, and `CsrfFilter` here are **Servlet** APIs. In WebFlux, the corresponding components are `ServerCsrfTokenRequestHandler`, `ServerCsrfTokenRepository`, and `CsrfWebFilter` on reactive streams. Understanding **raw tokens, masked tokens, and resolution before comparison** still helps, yet you must not paste Servlet code into `ServerHttpSecurity`.

## 16. Scenario-Based Practice Exercises

**Scenario A — two forms with different tokens:** Open `GET /account/edit` twice in the same session and note the different `_csrf` strings. Design a test verifying both are decoded by the XOR handler to the same still-valid raw token. Never include real tokens in docs or logs.

**Scenario B — SPA raw header:** The backend uses `CookieCsrfTokenRepository` and the frontend reads `XSRF-TOKEN` and sends `X-XSRF-TOKEN`. If the server applies the XOR resolver to all headers and returns `403`, fix the handler for the raw-header contract while keeping forms masked.

**Scenario C — wrong-session token:** Take a masked token from session A and submit it in a request belonging to session B. Analyze the result after resolution and why `CsrfFilter` must still reject it.

**Scenario D — unread JSON field:** The frontend sends `{"_csrf":"..."}` in a JSON body with no header. Update the frontend to pass the token in the header matching `csrfToken.getHeaderName()`, keeping JSON for business payload.

**Scenario E — failure after logout/login:** An SPA keeps a masked token in memory across a logout and new login. Design a refresh step via the token endpoint while preserving the cookie/session; never solve it with infinite `POST` retries.

## 17. Self-Check Questions

1. How do raw tokens and masked tokens differ in **storage location**, **purpose**, and **usage**?
2. Why can two different masked values both validate against the same raw token?
3. Explain the two directions `handle(...)` and `resolveCsrfTokenValue(...)`. Which step decides to return `403`?
4. If a form sends a masked token to the plain handler, what value does `CsrfFilter` receive for comparison?
5. If an SPA sends a raw token from a cookie to the XOR handler, why can matching cookie and header still be rejected?
6. Must an HTTP header always contain a raw token? Describe a case where a header validly carries a masked token.
7. Why is a token placed in a JSON body not automatically read by the request handler?
8. How do `HttpSessionCsrfTokenRepository` and `CookieCsrfTokenRepository` change how token lifecycle is verified?
9. Why does `permitAll()` not remove CSRF checking for `POST /login`?
10. Write a JUnit test proving the XOR resolver turns a masked token back into raw; write a second test proving the plain resolver does not decode masked tokens.
11. Build a MockMvc test covering `GET /csrf` → `POST /profile` with a valid token, an invalid token, and a token from another session.
12. Which defense layers remain necessary alongside XOR masking to mitigate XSS, cookie leakage, misconfigured CORS, and forged requests?

**Remember:** **The repository stores the expected raw token; the request handler may expose a masked representation, and must then resolve the client-submitted value back to a raw token before `CsrfFilter` compares them.** Raw and masked tokens cannot be swapped arbitrarily. When debugging HTTP 403, trace **token storage → exposure → client channel → resolver → current request's expected token**, while checking session/cookie lifecycle and other HTTP defense layers.
