# `CsrfTokenRequestAttributeHandler` and Plain Token Values

In **Spring Security Servlet**, `CsrfTokenRequestAttributeHandler` is the direct way to handle CSRF tokens: the handler places a `CsrfToken` object into an HTTP request attribute and, when the client returns the token, reads the value from an **HTTP header or form parameter** using the configured names. The key distinction of this class is that it uses **plain token values (raw/plain tokens)**; the handler itself does not apply an XOR random masking layer before exposing the token.

This lesson belongs to the **CSRF on Servlet** chapter in the **SPRING_SECURITY_HTTP_PROTECTION** module. The module's scope covers Spring Security's HTTP and browser defense layers—from CSRF, CORS, security headers, CSP, HSTS, and the HTTP firewall to session protection—with Servlet/Reactive configuration exercises and web attack testing. In this lesson, we focus specifically on the **Servlet** API of `CsrfTokenRequestAttributeHandler` and how it works with `CsrfFilter`, `CsrfTokenRepository`, MVC views, and JavaScript. When using WebFlux, switch to the corresponding `ServerCsrfTokenRequestHandler`/`CsrfWebFilter` APIs.

**After this lesson, learners will be able to** explain the two processing directions of a request handler; access `_csrf` on a request; configure the plain handler; send tokens via hidden form fields or headers; distinguish raw vs. masked tokens; test token exposure and resolution; and diagnose `403 Forbidden` without disabling CSRF.

## 1. What Is a "Plain Token"?

Suppose the repository holds the raw CSRF token value `T` for a session or cookie. When using `CsrfTokenRequestAttributeHandler`, the `_csrf` attribute exposed by the handler can return `T` itself via `getToken()`. If the form submits `T` back, the handler likewise returns that same string for `CsrfFilter` to verify.

```text
CsrfTokenRepository
    └── Expected token: T
              │
              ▼
CsrfTokenRequestAttributeHandler.handle(...)
    └── request attribute "_csrf": CsrfToken(getToken() = T)
              │
              ▼
View renders form:
    <input type="hidden" name="_csrf" value="T">
              │
              ▼
Client POST (session cookie and form _csrf=T)
              │
              ▼
CsrfTokenRequestAttributeHandler.resolveCsrfTokenValue(...)
    └── Client-submitted value: T
              │
              ▼
CsrfFilter compares against expected token T
```

`T` is an illustrative symbol; real tokens must be generated from a strong random source. "Plain" here refers solely to **how the token value is represented and resolved**, not that the token is predictable, exempt from verification, or does not need secrecy.

Three components play distinct roles:

| Component | Responsibility | What It Does Not Do |
| --- | --- | --- |
| `CsrfTokenRepository` | Generates, saves, loads, and clears the expected CSRF token | Parse tokens from client forms/headers |
| `CsrfTokenRequestAttributeHandler` | Exposes `CsrfToken` on the request and reads client-submitted values in raw form | Choose URLs/methods requiring CSRF or return `403` itself |
| `CsrfFilter` | Selects requests to verify, fetches expected token, compares, and rejects mismatches | Render HTML forms directly |

`CsrfTokenRequestAttributeHandler` **is not a token store**. It works with both `HttpSessionCsrfTokenRepository` and `CookieCsrfTokenRepository` as long as token issuance and submission are designed consistently.

## 2. Two Core Methods of the Request Handler

In modern versions of Spring Security Servlet, the class lives in package:

```java
org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler
```

It implements the `CsrfTokenRequestHandler` contract with these main methods:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.util.function.Supplier;
import org.springframework.security.web.csrf.CsrfToken;

void handle(
    HttpServletRequest request,
    HttpServletResponse response,
    Supplier<CsrfToken> csrfToken);

String resolveCsrfTokenValue(
    HttpServletRequest request,
    CsrfToken csrfToken);
```

**`handle(...)`** is invoked when a request passes through `CsrfFilter`. It sets up token access on the `HttpServletRequest`, by default under the attribute name `_csrf`. The handler accepts `Supplier<CsrfToken>` so token access can be **deferred until actually needed**, instead of forcing token creation the instant a request enters the filter.

**`resolveCsrfTokenValue(...)`** is used when `CsrfFilter` needs to inspect the client-submitted token. The handler reads the value using the header or parameter name from `CsrfToken`, then returns the received string in **plain/raw** form without performing an XOR unmasking step.

This bidirectional behavior is illustrated below:

```mermaid
flowchart LR
    R["CsrfTokenRepository\n(expected token)"] --> H["handle(request,...,supplier)"]
    H --> A["request attribute _csrf"]
    A --> V["View / controller reads getToken()"]
    V --> C["Client sends token via form or header"]
    C --> G["resolveCsrfTokenValue(request, token)"]
    G --> F["CsrfFilter compares token"]
```

Here, the two arrows passing through the handler are actually **two distinct phases**: exposing the token to the sender, and later retrieving the value provided by the sender. The repository remains the source of the expected token, and `CsrfFilter` remains where verification takes place.

### What If the Client Sends No Token?

When neither the corresponding header nor parameter is found, `resolveCsrfTokenValue(...)` can return `null`. It neither generates a token on behalf of the client nor calls an error controller itself. For a request subject to CSRF checking, `CsrfFilter` receives that value, compares it against the expected token, and typically returns `403 Forbidden` via `AccessDeniedHandler`.

Similarly, if the client sends a raw token string different from the expected value, the handler still returns that string; **responsibility for deciding validity belongs to the filter**.

## 3. The `_csrf` Request Attribute: An Object, Not a Plain String

A common misconception is thinking `request.getAttribute("_csrf")` returns a `String`. In the standard design, it is a **`CsrfToken` object** providing both the token value and metadata:

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.security.web.csrf.CsrfToken;

CsrfToken token =
    (CsrfToken) request.getAttribute("_csrf");

if (token != null) {
    String value = token.getToken();
    String fieldName = token.getParameterName();
    String headerName = token.getHeaderName();
}
```

With common repositories:

| Repository | Default Form Parameter | Default Header | Source of Expected Token |
| --- | --- | --- | --- |
| `HttpSessionCsrfTokenRepository` | `_csrf` | `X-CSRF-TOKEN` | Server-side `HttpSession` |
| `CookieCsrfTokenRepository` | `_csrf` | `X-XSRF-TOKEN` | `XSRF-TOKEN` cookie from request |

Parameter/header names are placed into the `CsrfToken` object by the repository; clients should read that metadata or adhere to the agreed contract. If an application changes the header name to `X-APP-CSRF`, a frontend still sending `X-CSRF-TOKEN` will not be read properly by the request handler.

In Spring MVC, a controller can receive the attribute via:

```java
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestAttribute;
import org.springframework.web.bind.annotation.RestController;

@RestController
class InspectCsrfController {

    @GetMapping("/csrf-info")
    CsrfInfo current(@RequestAttribute("_csrf") CsrfToken csrfToken) {
        return new CsrfInfo(
            csrfToken.getParameterName(),
            csrfToken.getHeaderName(),
            csrfToken.getToken());
    }

    record CsrfInfo(String parameter, String header, String token) {}
}
```

This is an illustrative endpoint showing the token and metadata clearly. If you expose a token-returning endpoint in a real application, design appropriate access control, prevent accidental caching across sessions, and never log tokens. The controller receives `_csrf` only if the request passes through a CSRF-enabled chain and the request handler exposes that attribute.

### Can You Rename the Request Attribute?

`CsrfTokenRequestAttributeHandler` supports customizing the attribute name via `setCsrfRequestAttributeName(...)`. The name `_csrf` is a convenient convention for Spring MVC templates. If changed to another name, controllers, templates, or framework integrations must also update how they fetch the attribute.

```java
CsrfTokenRequestAttributeHandler handler =
    new CsrfTokenRequestAttributeHandler();

handler.setCsrfRequestAttributeName("_csrf");
```

The snippet keeps the default name and highlights that **the request attribute name** is a separate concept from **the form parameter name** and **the HTTP header name**. Do not rename the attribute just because a client sends the wrong header. With a `null` attribute name or version-specific variants, token loading timing can change; test whenever deviating from defaults.

## 4. Processing Order Inside `CsrfFilter`

In Servlet, requests flow from `DelegatingFilterProxy` through `FilterChainProxy`, then to the matching `SecurityFilterChain`. When the chain enables CSRF, the relevant steps are:

```mermaid
flowchart TD
    A["Request reaches CsrfFilter"] --> B["Repository provides DeferredCsrfToken"]
    B --> C["CsrfTokenRequestAttributeHandler.handle()"]
    C --> D{"Does matcher require CSRF check?"}
    D -- "No" --> I["filterChain.doFilter(...)"]
    D -- "Yes" --> E["Fetch expected token from repository"]
    E --> F["Handler.resolveCsrfTokenValue(...)"]
    F --> G{"Client raw token matches expected token?"}
    G -- "Yes" --> I
    G -- "No" --> H["AccessDeniedHandler - typically HTTP 403"]
    I --> J["Next filters / controller"]
```

With the default matcher, safe methods `GET`, `HEAD`, `TRACE`, and `OPTIONS` do not require a token; `POST`, `PUT`, `PATCH`, `DELETE`, and others require a token. Exempting `GET` from CSRF **never justifies designing a GET endpoint to delete or modify data**.

`handle(...)` can run **even on an exempted `GET`**. Yet that alone does not confirm the repository has loaded and saved a token. The handler can expose a lazy-loading wrapper. Only when a view accesses `_csrf.token`, or when the filter checks a `POST`, does the expected token need to be retrieved.

Because `CsrfFilter` typically runs before `AuthorizationFilter`, a `POST /login` or `POST /register` endpoint with `permitAll()` can still return `403` due to a missing token. `permitAll()` is not an instruction to skip CSRF.

## 5. Configuring the Plain Request Handler in Servlet

An illustrative Spring Security Servlet 6.x configuration using sessions and form login:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;

@Configuration
class SecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        CsrfTokenRequestAttributeHandler plain =
            new CsrfTokenRequestAttributeHandler();

        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/csrf-info", "/css/**").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(csrf -> csrf
                .csrfTokenRepository(
                    new HttpSessionCsrfTokenRepository())
                .csrfTokenRequestHandler(plain));

        return http.build();
    }
}
```

In this example:

1. `HttpSessionCsrfTokenRepository` holds the expected token in the session.
2. `CsrfTokenRequestAttributeHandler` exposes the raw token and reads back the raw token.
3. `CsrfFilter` still decides whether an unsafe request is valid.
4. `GET /login` is publicly accessible; `POST /login` still requires a token.
5. For `/csrf-info` to work, the corresponding controller must be present.

Declaring both repository and handler makes the example explicit; in many standard Servlet configs, `HttpSessionCsrfTokenRepository` is already the default repository. **The raw/plain handler is an explicit configuration choice**, differing from the masked-token default in modern Spring Security versions; never assume every project uses the plain handler.

### Why Not Switch to the Plain Handler Mechanically?

Raw tokens appearing directly in compressed HTML can increase exposure to **BREACH**, a side-channel attack exploiting compressed response size differences. `XorCsrfTokenRequestAttributeHandler` uses a masked representation to mitigate that risk. Thus, choosing the plain handler should be based on how the application delivers tokens to clients, how tokens are reflected in responses, compression settings, and your threat model; section 9 explores this further.

## 6. HTML Form Example and How Clients Send Raw Tokens

With server-rendered MVC forms, the view reads `_csrf` and generates a hidden input. Thymeleaf example:

```html
<form action="/profile/email" method="post">
  <label for="email">New email</label>
  <input id="email" name="email" type="email" required>

  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">

  <button type="submit">Update</button>
</form>
```

When configured with the plain handler, `th:value` receives **the plain token value**. Submitting the form includes `_csrf=<token>` in the request payload. With `HttpSessionCsrfTokenRepository`, the browser must send **the matching session cookie** so the server can load the expected token.

```http
POST /profile/email HTTP/1.1
Host: app.example
Cookie: JSESSIONID=...
Content-Type: application/x-www-form-urlencoded

email=learner%40example.com&_csrf=<token-from-form>
```

The HTTP example above is simulated. Spring MVC/Thymeleaf integrates `RequestDataValueProcessor`, which can automatically add the CSRF hidden input when using `th:action`; if that mechanism is active, do not add a duplicate field. When debugging, inspect the **rendered** HTML and the **sent** request, not just the source template.

### Header Instead of Form Parameter

With JavaScript or programmatic requests, the token can travel in a header:

```http
POST /profile/email HTTP/1.1
Host: app.example
Cookie: JSESSIONID=...
Content-Type: application/json
X-CSRF-TOKEN: <token-from-server>

{"email":"learner@example.com"}
```

`CsrfTokenRequestAttributeHandler` reads the header name from `CsrfToken.getHeaderName()`, and does not look inside a JSON payload for `_csrf` by default. If a client only puts `{"_csrf":"..."}` in a JSON body without setting the header, standard request handlers **do not automatically parse the JSON body** for the token.

When both header and form parameter are present, resolution typically prioritizes the header; never intentionally send two conflicting values. Ensure the client uses the header name advertised by the repository and never fabricates a token on the frontend.

## 7. Issuing Raw Tokens to JavaScript via an Explicit Endpoint

An SPA can obtain a token via a `GET /csrf` endpoint and store it in memory to send via headers on CSRF-checked requests. This fits a session-backed repository when the application has standardized on using **the plain request handler**.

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
        CsrfDetails details = new CsrfDetails(
            csrfToken.getHeaderName(),
            csrfToken.getParameterName(),
            csrfToken.getToken());

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(details);
    }

    record CsrfDetails(String header, String parameter, String token) {}
}
```

When a client calls this endpoint, `getToken()` forces the token to be retrieved. With `HttpSessionCsrfTokenRepository`, if no token exists yet, one can be created and saved in the session. The response may carry a new session cookie if the container needed to create a session. A `no-store` cache policy helps prevent standard caches from accidentally storing responses containing tokens; the endpoint still requires appropriate access and CORS policies.

A **same-origin** JavaScript client can use the exact header name returned by the server:

```javascript
async function getCsrfDetails() {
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
  const csrf = await getCsrfDetails();

  const response = await fetch("/profile/email", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      [csrf.header]: csrf.token
    },
    body: JSON.stringify({ email })
  });

  if (!response.ok) {
    throw new Error(`Request failed: ${response.status}`);
  }
  return response;
}
```

`credentials: "same-origin"` ensures same-origin requests include relevant cookies per browser policy. The token from JSON must be used within **the same storage context as the expected token**. With a session repository, copying the token to a client lacking the matching session cookie will not get the token accepted.

**Scope limitation of the example:** `/profile/email` must exist, accept JSON, and have matching authorization rules. When the frontend runs on a different origin from the backend, CORS and credentials policies become additional requirements. Never open CORS with credentials to all origins just so a frontend can read tokens.

### Why Never Put Tokens in URLs?

Never use URLs like `GET /csrf?token=...` to store or transmit tokens. URLs can appear in browser history, proxy logs, analytics, and some `Referer` headers. To issue tokens to clients, use response bodies or appropriate view/form mechanisms combined with cache and origin controls.

## 8. `Supplier<CsrfToken>`: Exposing the Token Does Not Mean Creating It Immediately

`handle(...)` does not receive a precomputed token string, but rather **`Supplier<CsrfToken>`**. One reason is that Spring Security can defer loading the token (deferred token loading):

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as CsrfFilter
    participant H as CsrfTokenRequestAttributeHandler
    participant R as CsrfTokenRepository
    participant V as Controller/View
    B->>F: GET /form
    F->>R: loadDeferredToken(...)
    R-->>F: DeferredCsrfToken
    F->>H: handle(..., supplier)
    H-->>V: Expose _csrf on request
    V->>H: Read _csrf.token
    H->>R: Supplier asked to load token
    R-->>V: Expected token (or generate and save if missing)
    V-->>B: HTML with raw token hidden field
```

Read-only requests that never access `_csrf` can pass through `CsrfFilter` without forcing the repository to create a new session or cookie. Conversely, a CSRF-checked `POST` needs the expected token for comparison, so the token is loaded when the filter checks it.

| Scenario | What Happens with Lazy Loading |
| --- | --- |
| `GET /health` not rendering token | No need to load/generate a CSRF token |
| `GET /form` rendering `${_csrf.token}` | Token is retrieved, potentially generated and saved |
| `GET /csrf` returning `csrfToken.getToken()` | Token is retrieved to issue to client |
| `POST` to a CSRF-protected endpoint | Filter loads the expected token to verify |
| Custom handler eagerly calling `supplier.get()` inside `handle()` | Token is requested early, potentially creating sessions or cookies more often than needed |

**Do not try to treat every GET request as an implicit token-issuing step.** If an SPA needs a token before sending state-changing requests, define an explicit endpoint or bootstrap mechanism to control when the token materializes.

When changing `setCsrfRequestAttributeName(...)`, test its impact on lazy loading: some configurations force the handler to retrieve the token early to derive metadata. Consult the documentation/implementation for your Spring Security version whenever altering defaults.

## 9. Comparing the Plain Handler and `XorCsrfTokenRequestAttributeHandler`

In Spring Security 6, the default request handler is typically **`XorCsrfTokenRequestAttributeHandler`**. It creates a randomly masked token representation when exposing it on the request and resolves the masked representation returned by the client. `CsrfTokenRequestAttributeHandler` is the **plain/raw** option when you want to work directly with the raw token.

| Criterion | `CsrfTokenRequestAttributeHandler` | `XorCsrfTokenRequestAttributeHandler` |
| --- | --- | --- |
| Value exposed via `_csrf.token` | Plain (raw) token | Randomly masked token |
| Value accepted from client | Reads and returns raw token | Decodes masked representation per convention |
| Token string across two HTML renders | Usually identical while raw token is unchanged | Can differ on each exposure |
| Consideration with compressed HTML | Raw token can increase BREACH risk | Reduces BREACH exploitability |
| SPA sending raw token from cookie | Fits raw header reading | Needs a compatible SPA handler/config |
| Server-rendered forms | Works if the threat model is accepted | Usually fits modern default configs |

### How Does BREACH Relate to Raw Tokens?

BREACH is a side-channel attack that exploits HTTP response lengths when responses are compressed and contain reflected secrets alongside attacker-influenced content. If the server repeatedly renders **the exact same raw token** in HTML, observing compressed response size variations under certain conditions can leak information.

`XorCsrfTokenRequestAttributeHandler` produces a randomized masked representation at exposure time, causing the same raw token to appear as different strings across responses. When a form submits the masked token, the handler resolves it back to the raw token for filter comparison.

```text
Repository holds raw token: T

Plain handler:
  GET #1 -> HTML contains T
  GET #2 -> HTML contains T

XOR handler:
  GET #1 -> HTML contains masked(T, R1)
  GET #2 -> HTML contains masked(T, R2)
  (R1 and R2 are randomly generated; displayed strings may differ)
```

**Masking does not replace HTTPS, does not replace cryptographically random tokens, and does not prevent XSS.** It addresses a specific risk tied to token representation in responses. When a project uses the default XOR handler, do not switch everything to plain just because JavaScript isn't sending the header properly yet: you can design a handler that reads raw headers for the SPA while still exposing masked tokens in HTML.

### Can a Token Be Both Raw and Masked?

In an application combining MVC forms and an SPA, you can configure a custom request handler to:

- Expose a **masked token** for views/HTML rendering.
- Read a **raw token** when the SPA sends the agreed-upon header.
- Resolve a **masked token** when a form sends the `_csrf` parameter.

The goal is to keep the defense for compressed HTML while still supporting frontends that read tokens from cookies. This differs from **choosing `CsrfTokenRequestAttributeHandler` as the sole handler**. When troubleshooting errors, first identify which format the client is sending.

## 10. Combining `CookieCsrfTokenRepository` with the Plain Handler

`CookieCsrfTokenRepository` stores the expected token in a cookie (usually `XSRF-TOKEN`). A same-origin SPA can read the cookie when `HttpOnly=false` and send the raw value back in a header (usually `X-XSRF-TOKEN`). The plain handler can interpret that value directly:

```java
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;

CookieCsrfTokenRepository repository =
    CookieCsrfTokenRepository.withHttpOnlyFalse();

http.csrf(csrf -> csrf
    .csrfTokenRepository(repository)
    .csrfTokenRequestHandler(
        new CsrfTokenRequestAttributeHandler()));
```

This snippet belongs inside the `HttpSecurity http` setup of `SecurityFilterChain`. If the application **uses only JavaScript and never reflects tokens in HTML bodies**, this configuration can satisfy the technical need for raw headers. If the application also renders tokens into compressed HTML, evaluate BREACH and consider combining an XOR/SPA handler instead of using the plain handler for everything.

With a cookie repository, keep in mind:

1. The browser **automatically attaches** the `XSRF-TOKEN` cookie per cookie policy; JavaScript or a frontend framework must still **explicitly place the token in the header**.
2. `HttpOnly=false` should apply only to the CSRF cookie that JavaScript needs to read; never strip `HttpOnly` from login cookies for that reason.
3. `Path`, `Domain`, `SameSite`, `Secure`, and CORS affect whether the browser keeps/sends cookies and headers.
4. Cookie repository tokens are not inherently cryptographically bound to a login session; the double-submit cookie threat model must account for cookie injection, untrusted subdomains, and XSS.
5. `CsrfTokenRequestAttributeHandler` **does not eagerly force cookie creation** on every `GET`. If an SPA wants the token cookie before sending `POST`, an explicit bootstrap endpoint or eager loading is required.

JavaScript example with a readable CSRF cookie:

```javascript
function cookieValue(name) {
  const prefix = encodeURIComponent(name) + "=";
  const item = document.cookie
    .split("; ")
    .find((part) => part.startsWith(prefix));
  return item ? decodeURIComponent(item.slice(prefix.length)) : null;
}

const token = cookieValue("XSRF-TOKEN");
if (!token) {
  throw new Error("Missing CSRF cookie; token bootstrap required");
}

await fetch("/api/profile", {
  method: "POST",
  credentials: "same-origin",
  headers: {
    "Content-Type": "application/json",
    "X-XSRF-TOKEN": token
  },
  body: JSON.stringify({ displayName: "Student" })
});
```

In modern configurations with the default XOR handler, **do not assume** the JavaScript above will work unless the server is configured to resolve raw headers; identical cookies and headers can still be rejected because the handler expects a masked token.

## 11. Unit Testing `handle()` and `resolveCsrfTokenValue()`

Testing the request handler directly isolates **token exposure and reading** errors without noise from repositories, sessions, CORS, or authorization. These examples use JUnit 5, `spring-test`, and `spring-security-web`.

### Test A: `handle()` Puts `CsrfToken` onto the Request

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;
import org.springframework.security.web.csrf.DefaultCsrfToken;

import static org.junit.jupiter.api.Assertions.*;

class PlainCsrfAttributeTest {

    @Test
    void exposesRawTokenAsRequestAttribute() {
        CsrfToken stored = new DefaultCsrfToken(
            "X-CSRF-TOKEN", "_csrf", "token-from-repository");
        var handler = new CsrfTokenRequestAttributeHandler();
        var request = new MockHttpServletRequest("GET", "/form");
        var response = new MockHttpServletResponse();

        handler.handle(request, response, () -> stored);

        Object attribute = request.getAttribute("_csrf");
        assertInstanceOf(CsrfToken.class, attribute);

        CsrfToken exposed = (CsrfToken) attribute;
        assertEquals(stored.getToken(), exposed.getToken());
        assertEquals("X-CSRF-TOKEN", exposed.getHeaderName());
        assertEquals("_csrf", exposed.getParameterName());
    }
}
```

The test uses `DefaultCsrfToken` to mock repository data so it can focus purely on **the `_csrf` attribute and the raw nature of the exposed value**. `"token-from-repository"` is a test string, not a production-strength token.

### Test B: Reading the Token from a Header or Form Parameter

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;
import org.springframework.security.web.csrf.DefaultCsrfToken;

import static org.junit.jupiter.api.Assertions.*;

class PlainCsrfResolveTest {

    private final CsrfToken token = new DefaultCsrfToken(
        "X-CSRF-TOKEN", "_csrf", "expected-token");

    private final CsrfTokenRequestAttributeHandler handler =
        new CsrfTokenRequestAttributeHandler();

    @Test
    void readsRawTokenFromHeader() {
        var request = new MockHttpServletRequest("POST", "/api/profile");
        request.addHeader("X-CSRF-TOKEN", "sent-by-client");

        assertEquals(
            "sent-by-client",
            handler.resolveCsrfTokenValue(request, token));
    }

    @Test
    void readsRawTokenFromFormParameter() {
        var request = new MockHttpServletRequest("POST", "/profile");
        request.addParameter("_csrf", "sent-by-form");

        assertEquals(
            "sent-by-form",
            handler.resolveCsrfTokenValue(request, token));
    }

    @Test
    void returnsNullWhenTokenIsMissing() {
        var request = new MockHttpServletRequest("POST", "/profile");

        assertNull(handler.resolveCsrfTokenValue(request, token));
    }

    @Test
    void doesNotValidateTokenByItself() {
        var request = new MockHttpServletRequest("POST", "/profile");
        request.addHeader("X-CSRF-TOKEN", "wrong-value");

        // Handler returns the received value; CsrfFilter does the verification.
        assertEquals(
            "wrong-value",
            handler.resolveCsrfTokenValue(request, token));
    }
}
```

The last test illustrates the boundary of responsibility: the plain handler returns the exact submitted value even when it **differs** from the expected token. That is not a bug in the handler; `CsrfFilter` is responsible for rejecting the request.

### Test C: `handle()` Supports On-Demand Token Loading

The following test verifies laziness under the standard attribute-name configuration. The counter is neither a performance benchmark nor a real session measurement; it simply observes when the supplier runs:

```java
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;
import org.springframework.security.web.csrf.DefaultCsrfToken;

import static org.junit.jupiter.api.Assertions.*;

class LazyCsrfAttributeTest {

    @Test
    void doesNotResolveSupplierUntilTokenIsUsed() {
        var calls = new AtomicInteger();
        CsrfToken expected = new DefaultCsrfToken(
            "X-CSRF-TOKEN", "_csrf", "deferred-value");
        var handler = new CsrfTokenRequestAttributeHandler();
        var request = new MockHttpServletRequest("GET", "/form");

        handler.handle(request, new MockHttpServletResponse(), () -> {
            calls.incrementAndGet();
            return expected;
        });

        assertEquals(0, calls.get());

        CsrfToken exposed =
            (CsrfToken) request.getAttribute("_csrf");
        assertNotNull(exposed);

        assertEquals(expected.getToken(), exposed.getToken());
        assertEquals(1, calls.get());
    }
}
```

When a custom handler eagerly invokes the supplier, the result differs. Also distinguish **when the supplier is invoked** from repository session/cookie creation: those are two layers that can be tested independently.

## 12. Integration Testing Raw Tokens with MockMvc and Sessions

To prove that **a token is exposed on a request and sent back via a header within the same session**, test the real path through `CsrfFilter`. The example below assumes a Spring Boot 3.x app already using the plain handler and `HttpSessionCsrfTokenRepository` configuration from section 5.

Add a state-changing controller:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ProfileApiController {

    @PostMapping("/api/profile")
    ResponseEntity<Void> updateProfile() {
        return ResponseEntity.noContent().build();
    }
}
```

Ensure the app also includes the `GET /csrf-info` endpoint from section 3. In that endpoint, calling `getToken()` materializes the token and saves it in the session when needed. The test preserves **the exact `MockHttpSession`** from token retrieval:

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
class PlainCsrfHttpFlowTest {

    @Autowired
    MockMvc mvc;

    @Autowired
    ObjectMapper mapper;

    @Test
    void validRawHeaderWorksOnlyWithMatchingSession()
            throws Exception {
        MvcResult bootstrap = mvc.perform(get("/csrf-info"))
            .andExpect(status().isOk())
            .andReturn();

        JsonNode body = mapper.readTree(
            bootstrap.getResponse().getContentAsString());
        String headerName = body.path("header").asText();
        String rawToken = body.path("token").asText();
        assertFalse(rawToken.isBlank());

        MockHttpSession session = (MockHttpSession)
            bootstrap.getRequest().getSession(false);
        assertNotNull(session);

        // Same session but missing token.
        mvc.perform(post("/api/profile").session(session))
            .andExpect(status().isForbidden());

        // Same session, wrong token sent.
        mvc.perform(post("/api/profile")
                .session(session)
                .header(headerName, "not-the-token"))
            .andExpect(status().isForbidden());

        // Same session, issued raw token sent.
        mvc.perform(post("/api/profile")
                .session(session)
                .header(headerName, rawToken))
            .andExpect(status().isNoContent());

        // Token from the previous session is invalid for a new session.
        mvc.perform(post("/api/profile")
                .header(headerName, rawToken))
            .andExpect(status().isForbidden());
    }
}
```

Example conditions: `/api/profile` exists and returns `204` when authorized; CSRF is configured with `HttpSessionCsrfTokenRepository` and `CsrfTokenRequestAttributeHandler`; `GET /csrf-info` returns JSON with `header` and `token` fields; `spring-security-test` and Spring Boot Test are present. An application returning different statuses must adjust assertions accordingly.

The final case sends the token on a request without the bootstrap session to illustrate binding the token to a session. This test applies to **session repositories**; the exact same expectation cannot be applied to `CookieCsrfTokenRepository` because expected tokens are stored differently.

### When Should You Use `.with(csrf())`?

`spring-security-test` provides a helper for standalone requests:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;

// Illustrative snippet inside a test that already has a MockMvc instance:
mockMvc.perform(post("/api/profile").with(csrf()));
mockMvc.perform(post("/api/profile")
    .with(csrf().useInvalidToken()));
```

This helper is very useful when testing **CSRF rules at the filter layer**. However, if your goal is to prove that the request handler exposed the raw token to the client and the client reused it within the right session, test bootstrap → preserve session → POST as in the full example. Never see `.with(csrf())` pass and assume your frontend token-issuance flow is verified.

## 13. Diagnosing Issues When Using the Plain Request Handler

Not every `403` response stems from a wrong token value. The request may have missed the right `SecurityFilterChain`, the token may not have been exposed, the frontend may have sent the wrong header name, the session may have been lost, or another filter may have rejected the request after CSRF.

| Symptom | Likely Cause | Specific Check |
| --- | --- | --- |
| Controller receives `null` for `_csrf` | Chain lacks CSRF, URL bypassed, or handler changed attribute name | Selected chain and `setCsrfRequestAttributeName(...)` |
| `GET /csrf-info` succeeds yet client gets no token | Endpoint didn't access token, JSON lacks expected property, or bad caching | Actual response body and `getToken()` |
| Form renders yet `POST` returns `403` | Missing hidden input, wrong parameter name, or session cookie not sent back | Rendered HTML, form data, and cookies |
| Client puts `_csrf` in JSON without header | Plain handler does not auto-read fields inside JSON bodies | Actual request header or form parameter |
| Sending `X-CSRF-TOKEN` yet still missing token | Repository configured for another header, e.g., `X-XSRF-TOKEN` | `csrfToken.getHeaderName()` |
| Valid raw token sent yet `403` after timeout | Expected session token expired or cleared | Session cookie and login/logout lifecycle |
| HTML uses masked token yet server reads plain | Token exposure and reading handlers follow mismatched strategies | Compare XOR/raw across both directions |
| SPA sends raw token from cookie yet server uses XOR handler | Resolver expects masked token | Handler configuration for SPA headers |
| `OPTIONS` preflight fails | CORS policy or another filter | Allowed origins, headers, methods, and credentials |
| `POST` with valid token still returns `403` | Authorization or a downstream filter rejected it | Exception and filter producing the response |

### Scenario: `POST /login` Has `permitAll()` Yet Still Returns `403`

Example configuration:

```java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/login").permitAll()
    .anyRequest().authenticated());
```

If the login form uses `POST`, `CsrfFilter` still requires a valid token under the default matcher. When the form lacks the hidden `_csrf` field, the request can be blocked **before** username/password processing runs. Do not fix this by adding roles or broadening `permitAll()`; fix how the CSRF token is issued and submitted.

### Scenario: Frontend Switched to `CookieCsrfTokenRepository` and Started Getting `403`

Suppose the app previously used `HttpSessionCsrfTokenRepository` with header `X-CSRF-TOKEN`, then switched to the cookie repository with header `X-XSRF-TOKEN`. The frontend keeps sending the old name:

```http
Cookie: XSRF-TOKEN=<token>
X-CSRF-TOKEN: <token>
```

When current token metadata specifies `X-XSRF-TOKEN`, the plain handler does not infer the old header as the CSRF token. Re-align the header contract, or configure the repository so server and client agree. **The header name belongs to token metadata, not a hardcoded constant inside every request handler.**

### Scenario: After Login/Logout, the Old Token Fails

Upon authentication or logout, Spring Security can clear tokens via mechanisms like `CsrfAuthenticationStrategy` or `CsrfLogoutHandler`. An SPA keeping a raw token in memory from before login may send the stale token on the next request. Design **a step to fetch a fresh token after authentication state changes**, rather than retrying data-writing operations indefinitely.

### Recommended Investigation Sequence

1. Check URL, method, and selected chain; confirm the request passes through `CsrfFilter`.
2. Check the active repository (`HttpSessionCsrfTokenRepository`, `CookieCsrfTokenRepository`, or custom) and where the expected token is stored.
3. Check the active request handler: plain, XOR, or SPA-specific handler.
4. Observe where the token appears to the client: `_csrf` on views, JSON endpoint, or cookie.
5. Inspect the actual unsafe request: header name/value, form parameter, cookie/session; distinguish raw from masked.
6. Check whether the token was cleared after login/logout, session timeout, or node switching.
7. If CSRF passed yet `403` persists, check authentication, authorization, and other filters.

To identify the filter chain and CSRF root cause, you can enable logging in development:

```properties
logging.level.org.springframework.security.web.FilterChainProxy=DEBUG
logging.level.org.springframework.security.web.csrf=TRACE
```

Never write CSRF token values, session IDs, or secret cookies into shared logs. Avoid leaving overly verbose logging running unchecked in production.

## 14. CORS, CSP, Sessions, and Related Defense Layers

`CsrfTokenRequestAttributeHandler` only solves **how CSRF tokens are exposed and read on requests**. It does not replace other HTTP barriers:

| Defense Layer | Role in the Raw Token Flow |
| --- | --- |
| **CORS** | Governs cross-origin JavaScript access. Sending `X-CSRF-TOKEN`/`X-XSRF-TOKEN` cross-origin may trigger preflight. |
| **CSP and XSS defenses** | Reduces the risk of untrusted scripts running same-origin and reading/using tokens. |
| **Security headers** | Enforces browser protective rules; does not verify CSRF tokens on its own. |
| **HTTPS and HSTS** | Helps protect tokens/cookies in transit when configured and deployed properly. |
| **Cookies `Secure`, `HttpOnly`, `SameSite`** | Affect whether browsers send cookies and whether JS can read them; treat CSRF and auth cookies separately. |
| **HTTP firewall** | Can reject malformed requests before deeper inspection logic runs. |
| **Session management** | Manages session lifecycle, timeouts, logout, and sharing sessions across nodes. |

**CORS is not a substitute for CSRF.** A form submitted from another page can still trigger requests without needing to read the response. `SameSite` helps curb some attack paths relying on automatic browser cookie transmission, but must not be treated as a standalone guarantee for every scenario.

**XSS can undermine CSRF.** If untrusted script runs on the same origin, it can read tokens on the page or perform actions allowed in the page's context. When raw tokens are reflected in HTML, it is even more critical to review XSS controls, CSP, response compression, caching, and JavaScript access scope together.

`HttpSessionCsrfTokenRepository` fits session-based web apps; `CookieCsrfTokenRepository` has its own double-submit cookie threat model. Setting `SessionCreationPolicy.STATELESS` is not enough to conclude CSRF is unnecessary: if the browser still auto-sends an authentication cookie (even one holding a JWT), request forgery risk can still exist.

## 15. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Plain token means the token doesn't need security" | Plain refers only to representation; tokens must still be unpredictable and protected. |
| "`handle()` always creates a session whenever called" | The handler receives a supplier; tokens can be loaded on demand. |
| "`_csrf` on the request is a `String`" | It is normally a `CsrfToken` object with `getToken()`, `getParameterName()`, and `getHeaderName()`. |
| "`resolveCsrfTokenValue()` returning a value means it's valid" | The filter still compares it against the expected token. |
| "The header must always be `X-CSRF-TOKEN`" | The header name comes from token/repository metadata; cookie repositories typically use `X-XSRF-TOKEN`. |
| "Putting a token in the JSON body means the handler reads it automatically" | Standard plain handlers read headers or request parameters, not JSON bodies. |
| "Switching to the plain handler is the best fix for SPA 403s" | Consider raw/masked handling, BREACH risks, and hybrid handlers. |
| "`permitAll()` makes POST skip CSRF" | `permitAll()` is an authorization rule; it does not disable CSRF. |
| "A GET passing through the filter guarantees a token is in the session" | Deferred tokens allow postponing load/creation until used. |
| "MockMvc `.with(csrf())` confirms the frontend sends the right token" | It is a test helper, not a substitute for testing the token issuance → real request cycle. |

## 16. Practice Questions and Exercises

1. How do the responsibilities of `CsrfTokenRequestAttributeHandler` differ from `CsrfTokenRepository` and `CsrfFilter`?
2. Why is `_csrf` treated as a `CsrfToken` request attribute rather than a simple string? Which three methods are commonly used on this object?
3. What need does `handle(...)` address by accepting `Supplier<CsrfToken>`? Why might a `GET /health` request not create a session?
4. Where does `resolveCsrfTokenValue(...)` read tokens from? Does it determine on its own whether the submitted token is valid?
5. When switching from `HttpSessionCsrfTokenRepository` to `CookieCsrfTokenRepository`, why must the frontend pay attention to the header name?
6. What BREACH considerations arise when raw tokens are reflected into compressed HTML? How does the XOR handler reduce that risk?
7. An SPA reads `XSRF-TOKEN` and sends `X-XSRF-TOKEN` yet gets `403`: how do you distinguish a raw/masked token mismatch from cookie/session or CORS issues?
8. Write a test verifying `handle(...)` exposes `_csrf`, then uses `resolveCsrfTokenValue(...)` to read from a header and from a form parameter.
9. Write a MockMvc test covering `GET /csrf` to obtain a raw token, `POST` in the same session with the right token, `POST` in the same session without a token, and `POST` from another session.
10. Why should you never use `permitAll()`, disable CSRF, or open CORS indiscriminately to "fix" a login form token error?

**Remember:** `CsrfTokenRequestAttributeHandler` handles **plain tokens** in two directions: **`handle()` exposes `CsrfToken` onto `HttpServletRequest`, while `resolveCsrfTokenValue()` extracts the client-submitted value from a header or form parameter**. The repository holds the expected token and `CsrfFilter` verifies/rejects requests. When using the plain handler, keep token issuance and submission aligned, manage sessions/cookies carefully, and weigh the risk of reflecting raw tokens in compressed HTML responses.
