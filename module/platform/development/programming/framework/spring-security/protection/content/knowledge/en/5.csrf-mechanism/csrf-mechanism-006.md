# Transmitting Tokens via Form Fields or HTTP Headers

## Learning Objectives

After this lesson in the **CSRF Mechanism** chapter, learners can:

- Explain why a state-changing request must transmit a **client-initiated CSRF token** in addition to browser-attached authentication cookies.
- Choose between an **HTML form hidden field** and an **HTTP header** for traditional form submissions, `fetch`, Ajax, and JSON-accepting APIs.
- Identify exact **parameter names, header names, and token values** per Spring Security's `CsrfToken`, repository, and request handler configuration.
- Trace the token's path from server to client and back to `CsrfFilter` or `CsrfWebFilter`, including both **raw tokens** and **masked/XOR tokens**.
- Write and verify **Servlet** and **Reactive/WebFlux** configurations while handling invalid tokens, session mismatches, missing headers, expired sessions, or misaligned CORS configurations.
- Test both transport channels, from valid requests to forged ones, and distinguish CSRF errors from authorization/authentication errors.

## 1. Why Must the Token Travel Through an Explicit Channel?

Web applications commonly rely on session cookies or cookies carrying authentication information. When the browser issues a request to the matching server, it can **automatically attach cookies** according to `Domain`, `Path`, `Secure`, `SameSite`, and browser policies. That lets the server identify the session, yet does not prove the user intentionally triggered the operation from a legitimate UI.

For example, an external page can build a POST form:

~~~html
<form action="https://app.example.com/profile/email" method="post">
  <input type="hidden" name="email" value="attacker@example.test">
</form>
<script>
  document.forms[0].submit();
</script>
~~~

If the request carries the victim's session cookie and the server checks only the session, the action may run as if submitted by the victim.

A **CSRF token** provides additional proof. A legitimate page obtains a server-issued token and **actively puts the token into a form field or header**. An external attack page ordinarily cannot read the token inside the target application's content due to the Same-Origin Policy, nor can it make the browser attach a custom header containing a valid token using a plain HTML form.

> **Two distinct channels:** Authentication cookies are automatically attached by the browser to identify the session. A CSRF token is actively sent by the form or application code to prove the request complies with the server's anti-CSRF policy.

Regardless of how the token is transmitted, the server must **validate it against the proper context**. Merely seeing a parameter named `_csrf` or an `X-CSRF-TOKEN` header is not proof that the token is valid.

In the **SPRING_SECURITY_HTTP_PROTECTION** module, CSRF is an HTTP and browser defense layer alongside CORS, security headers, CSP, HSTS, HTTP firewall, and session management. Choosing the token transport channel must account for both **Spring Security Servlet** and **Reactive/WebFlux** applications.

## 2. Diagram of a CSRF-Protected Request

Both a valid form and an API client go through two stages: **receiving the token from the application** and **sending the token back in a state-changing request**.

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser / Legitimate Client
    participant S as Spring Security
    participant R as CSRF Token Repository
    participant C as Controller / Handler

    U->>B: Open edit page
    B->>S: GET /profile/edit
    S->>R: Load or generate expected token when needed
    R-->>S: Token bound to request context
    S-->>B: HTML / data containing usable token
    U->>B: Submit form or trigger Ajax
    alt HTML Form
        B->>S: POST + auth cookie + form _csrf=...
    else Ajax / JSON
        B->>S: POST + auth cookie + header X-CSRF-TOKEN: ...
    end
    S->>R: Retrieve expected token for current context
    S->>S: Resolve submitted token, compare with expected
    alt Valid token
        S->>C: Proceed to permission checks and processing
        C-->>B: Business result
    else Missing or invalid token
        S-->>B: Reject, usually 403
    end
~~~

Depending on configuration, the **expected token** may reside in `HttpSession`/`WebSession` or be loaded by the repository from a CSRF cookie in a double-submit model. The client-submitted token must match the **repository, request handler, and current session/context**. Plain string comparison is sufficient only when the actual token policy warrants it.

### 2.1. Parameter Names and Header Names Are Not Always Identical

A Spring Security `CsrfToken` object exposes:

| Property/Method | Meaning | Common Example |
|---|---|---|
| `getParameterName()` | Form field name for sending the token | `_csrf` |
| `getHeaderName()` | Header name the server expects to read | `X-CSRF-TOKEN` or `X-XSRF-TOKEN` |
| `getToken()` | Token value the client must put in the request per handler | Unpredictable string, possibly masked |
| Token stored by repository | Expected value for verification | May be a raw token differing from HTML representation |

For instance, with `HttpSessionCsrfTokenRepository`, default names are typically **`_csrf`** and **`X-CSRF-TOKEN`**. With `CookieCsrfTokenRepository`, the default header is typically **`X-XSRF-TOKEN`** and the cookie is typically **`XSRF-TOKEN`**. Names can be customized; always use the real values from configuration or `CsrfToken`.

Distinguish clearly between **the cookie named `XSRF-TOKEN`** and **the header `X-XSRF-TOKEN`**: these are two separate transport locations, despite similar names.

## 3. Transmitting Tokens via HTML Form Hidden Fields

### 3.1. Traditional Forms

The most common method for server-rendered form submissions is a hidden field:

~~~html
<form action="/profile/email" method="post">
  <label for="new-email">New email</label>
  <input id="new-email" name="email" type="email" required>

  <input type="hidden" name="_csrf" value="SERVER_ISSUED_TOKEN">

  <button type="submit">Save changes</button>
</form>
~~~

Here `SERVER_ISSUED_TOKEN` is merely an illustrative placeholder, **not a usable constant**. The server must issue a real value for the request and render it into the form. Upon submission, the browser constructs a request like:

~~~http
POST /profile/email HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=SESSION_A
Content-Type: application/x-www-form-urlencoded

email=alice%40example.test&_csrf=SERVER_ISSUED_TOKEN
~~~

The `JSESSIONID` cookie can be attached automatically by the browser. The `_csrf` field appears because **the legitimate page placed it inside the form**. When CSRF protection is active, requests missing `_csrf` or carrying a wrong value are blocked even if the session cookie remains valid.

### 3.2. Attaching Tokens via Spring MVC + Thymeleaf

A Thymeleaf template can pull the parameter name and token value from the `_csrf` request attribute supplied by Spring Security:

~~~html
<!-- templates/profile/edit.html -->
<form action="/profile/email" method="post">
  <label for="email">New email</label>
  <input id="email" name="email" type="email" required>

  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">

  <button type="submit">Update</button>
</form>
~~~

After Thymeleaf renders the view, `th:name`/`th:value` are replaced with the actual name and token.

With Spring MVC/Thymeleaf integrations, using `th:action` can trigger automatic insertion of a hidden CSRF field via framework form integration. Therefore, **inspect the final rendered HTML** to avoid inserting two unnecessary duplicate `_csrf` fields. The snippet above uses a static `action` to clearly demonstrate explicit token rendering.

When using JSP, other template engines, or custom HTML generation, the principle remains the same: the server must **render a real token** into the form, never a static string.

### 3.3. Dynamic Forms and Multiple Forms on One Page

One page may contain several POST/PATCH/DELETE forms. Every protected request must carry a valid token per configuration. If the repository uses a **per-session canonical token**, multiple forms in the same session can ordinarily share the same expected token; masked representations in HTML may differ across renders.

If the application rotates tokens on login/logout, previously opened forms may hold stale tokens. Users must reload the form or acquire a fresh token. Never try to "fix" this by disabling CSRF checks application-wide.

### 3.4. `multipart/form-data` Upload Forms

A file-upload form can still carry a CSRF token via a hidden field:

~~~html
<form action="/documents/upload" method="post"
      enctype="multipart/form-data">
  <input type="file" name="file" required>
  <input type="hidden" name="_csrf" value="SERVER_ISSUED_TOKEN">
  <button type="submit">Upload</button>
</form>
~~~

Detail to watch on **Servlet**: to read a hidden field from a multipart request, the system may need to parse multipart data before `CsrfFilter`. If the multipart parser runs before the CSRF layer, the server could spend resources or buffer temporary uploads for a request that is subsequently rejected. If it runs afterward, the filter may not yet see the form parameter as expected. This is a trade-off between filter/parser ordering and temporary file handling.

For JavaScript-driven upload flows, putting the CSRF token in a **header** avoids depending on filters parsing multipart bodies to extract hidden fields. Never manually set `Content-Type: multipart/form-data` with an incomplete boundary when using `FormData` and `fetch`; let the browser generate the boundary.

## 4. Transmitting Tokens via HTTP Headers in Ajax and JSON APIs

### 4.1. Why Do JSON APIs Usually Use Headers?

Standard form parameters are read from form bodies, whereas a JSON request like:

~~~http
POST /api/profile HTTP/1.1
Content-Type: application/json

{"email":"alice@example.test","_csrf":"something"}
~~~

**does not guarantee** that `CsrfFilter` or `CsrfWebFilter` will search for and read a `"_csrf"` field inside JSON. When the client sends JSON, the clear choice is placing the token in the **header the request handler expects to read**:

~~~http
POST /api/profile HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=SESSION_A
Content-Type: application/json
X-CSRF-TOKEN: SERVER_ISSUED_TOKEN

{"email":"alice@example.test"}
~~~

The token in the header is the **submitted token**. The authentication cookie identifies the login context and can travel automatically.

### 4.2. Rendering Tokens as Meta Tags for JavaScript

With server-rendered HTML, the application can expose the token and header name via meta tags:

~~~html
<head>
  <meta name="_csrf" th:content="${_csrf.token}">
  <meta name="_csrf_header" th:content="${_csrf.headerName}">
</head>
~~~

JavaScript reads both meta tags and sends the POST:

~~~javascript
const tokenElement = document.querySelector('meta[name="_csrf"]');
const headerElement = document.querySelector('meta[name="_csrf_header"]');

if (!tokenElement?.content || !headerElement?.content) {
  throw new Error("Page does not have a valid CSRF token yet");
}

const response = await fetch("/api/profile", {
  method: "POST",
  credentials: "same-origin",
  headers: {
    [headerElement.content]: tokenElement.content,
    "Content-Type": "application/json"
  },
  body: JSON.stringify({ displayName: "Alice" })
});

if (!response.ok) {
  throw new Error("Update failed: HTTP " + response.status);
}
~~~

Both meta tags must be rendered with real values from `CsrfToken`. When calling `fetch` on a same-origin URL, `credentials: "same-origin"` is already the common default, but stating it explicitly clarifies why the session cookie is sent. The CSRF header is **actively set by application code**, unlike cookies.

If the frontend is a static SPA without server-rendered HTML, you must build a dedicated **secure token-acquisition flow** or use an appropriate cookie repository. Never assume a static `index.html` file automatically contains `_csrf`.

### 4.3. Submitting Forms via Fetch

An HTML form already containing a hidden token can be sent using `FormData`, keeping the token inside the body:

~~~javascript
const form = document.querySelector("#profile-form");
form.addEventListener("submit", async (event) => {
  event.preventDefault();

  const response = await fetch(form.action, {
    method: "POST",
    credentials: "same-origin",
    body: new FormData(form)
  });

  if (!response.ok) {
    throw new Error("Failed to submit form");
  }
});
~~~

With this approach, the browser places form fields (including hidden `_csrf`) into the request body. **No extra CSRF header is needed** if Spring Security receives the properly formatted form parameter and session-valid token. Conversely, when switching to `JSON.stringify(...)`, hidden fields do not travel automatically in the body, so send the token via a header.

### 4.4. Common Errors When Using Headers

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Token appears on the page, yet POST returns `403` | JavaScript did not attach the header to the request | Open DevTools → Network → Request Headers |
| Header contains a token, yet still `403` | Wrong header name, or expired/mismatched session token | Compare `_csrf.headerName`, token repository, and session |
| JSON includes `_csrf`, yet still rejected | Handler does not extract tokens from JSON bodies | Move the token to a supported header |
| Same token works via form but fails via SPA | Header carries raw token while handler expects masked token, or vice versa | Inspect handler and actual transmitted token format |
| Fails only on cross-origin API calls | CORS preflight, cookie `SameSite`, or `credentials` | Separate browser-blocked requests from server `403` responses |
| First request fails right after login | Old token invalidated on authentication | Fetch a fresh token and update client state |

## 5. How Is the Token Delivered to Spring Security?

### 5.1. Expected Token Source

Clearly distinguish two values:

- **Expected token:** supplied by the repository from the session or a trusted source.
- **Submitted token:** read by the request handler from an HTTP request field or header.

Synchronizer token example:

~~~text
Session A:
    expected = T_A

POST /transfer
    Cookie: JSESSIONID=SESSION_A
    Header X-CSRF-TOKEN: T_A

--> submitted == Session A's expected: pass CSRF step
~~~

If the same request sends session B's `T_B`, it must be rejected. The fact that the server once issued `T_B` to another user does not make that token valid for session A.

### 5.2. The Request Handler Resolves the Client-Submitted Value

In Spring Security Servlet, `CsrfTokenRequestHandler` exposes the token as a request attribute and resolves the submitted token from the request. Handlers can differ in how they accept tokens:

- A plain handler reads the **raw** token by header/parameter name.
- `XorCsrfTokenRequestAttributeHandler` masks tokens when rendering forms and decodes masked representations upon submission.

Thus, if the browser sends `_csrf=M1` rendered in HTML, the server may need to **unmask M1 before comparing against canonical token R**. The value in the form does not have to match the raw string in the session verbatim.

Illustration:

~~~text
Repository stores expected raw token: R

Render 1: token in HTML = xorMask(R, random_1) = M1
Render 2: token in HTML = xorMask(R, random_2) = M2

POST with M1 or M2:
    request handler decodes --> R
    filter compares against expected R
~~~

Note: this is **representation masking** to help protect against side channels like BREACH; it does not mean the server generates a new canonical token on every GET. Nor should XOR masking be confused with **HMAC signing**, which is a separate integrity and session-binding verification design.

### 5.3. Conceptual Verification Order

~~~mermaid
flowchart TD
    A[Request arrives at application] --> B{Request in CSRF check scope?}
    B -- No --> G[Continue security chain]
    B -- Yes --> C[Repository loads expected token for request context]
    C --> D[Handler reads submitted token from form/header]
    D --> E[Decode representation if configured]
    E --> F{Expected and submitted valid and matching?}
    F -- No --> X[Reject, usually HTTP 403]
    F -- Yes --> G
    G --> H[Authentication, authorization, validation, business logic]
~~~

In Spring Security, exact filter execution order can affect status codes and authentication flow. The diagram shows **verification conditions**; do not infer that every `403` error originates from CSRF.

### 5.4. Form vs. Header: Quick Comparison

| Criterion | Hidden Field `_csrf` | CSRF HTTP Header |
|---|---|---|
| Best suited for | Traditional HTML form submissions | Ajax, SPAs, JSON APIs |
| Who puts the token into the request? | Rendered HTML form | JavaScript or legitimate HTTP client |
| Example | `_csrf=TOKEN` in form body | `X-CSRF-TOKEN: TOKEN` |
| With JSON | Not automatically read from JSON bodies | Typically the clearest way to transmit tokens |
| With multipart | May require parser to process form fields | Avoids depending on filter multipart field parsing |
| With CORS | Simple forms can submit cross-site without preflight | Custom headers in cross-origin JS typically trigger preflight |
| Key note | Must render real token without duplicate/wrong field names | Correct header name, token format, and refresh when needed |

An application can support **both** channels. What matters is that the token is valid and verified under the right policy, not that both a form parameter and a header must always appear simultaneously.

## 6. Spring Security Servlet: Implementation Examples

### 6.1. Session-Based CSRF Configuration

With Spring MVC and session cookies, `HttpSessionCsrfTokenRepository` stores expected tokens in `HttpSession`. `CsrfFilter` checks tokens for requests in scope; CSRF is typically enabled by default in Spring Security web configurations.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;

@Configuration
class WebSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/assets/**").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(csrf -> csrf
                .csrfTokenRepository(new HttpSessionCsrfTokenRepository()))
            .build();
    }
}
~~~

This repository makes explicit that the expected token source is the server session. If no customization is needed, the application can rely on the corresponding default CSRF setup.

Illustrative controller:

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;

@Controller
class ProfileController {

    @GetMapping("/profile/edit")
    String form() {
        return "profile/edit";
    }

    @PostMapping("/profile/email")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    void update(@RequestParam String email) {
        // A real service must identify the current user, check authorization,
        // validate the email, and update the data.
    }
}
~~~

When a POST travels through the security chain, the controller **does not need to manually read and check** `_csrf`. If the token is missing or invalid, `CsrfFilter` blocks the request before the controller runs.

### 6.2. Choosing Transport Based on Client Type

For **MVC forms**: use the `_csrf` hidden field rendered from the request attribute.

For **JavaScript calling MVC APIs**: use the header obtained from `_csrf.headerName`. An `X-CSRF-TOKEN` header carrying a valid token lets the request pass the CSRF step even when the body contains JSON. Endpoints and content types must be implemented appropriately.

Do not confuse state-changing `POST` forms with read-only `GET` requests. By default, Spring Security ignores CSRF tokens for `GET`, `HEAD`, `OPTIONS`, and `TRACE`; state-changing operations must use appropriate HTTP methods.

### 6.3. Using CookieCsrfTokenRepository for SPAs: Raw Tokens and XOR Handlers

For SPAs, an application may choose `CookieCsrfTokenRepository` so a same-origin frontend can read the `XSRF-TOKEN` cookie and send the token in the `X-XSRF-TOKEN` header.

~~~java
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

// Example repository for an SPA reading the token via JavaScript.
CookieCsrfTokenRepository repository =
        CookieCsrfTokenRepository.withHttpOnlyFalse();
~~~

This is a **cookie-based token repository** and does not automatically implement the **session-bound HMAC signed double-submit** variant. When using a cookie repository, evaluate cookie injection, cookie scoping, and the relevant threat model. **Authentication** cookies and **CSRF** cookies serve different roles; normally only the CSRF cookie needs JavaScript readability.

In Spring Security Servlet versions defaulting to `XorCsrfTokenRequestAttributeHandler`, **raw tokens read from a cookie** and sent via header may be incompatible with how the handler decodes masked form tokens. A custom handler can be used to:

- Keep XOR/masking for tokens rendered into HTML/forms.
- Read **raw tokens** from SPA headers.
- Ensure the token cookie is loaded/issued to the client when needed.

Example application handler illustrating this branching:

~~~java
import java.util.function.Supplier;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;
import org.springframework.security.web.csrf.CsrfTokenRequestHandler;
import org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler;
import org.springframework.util.StringUtils;

final class SpaCsrfTokenRequestHandler implements CsrfTokenRequestHandler {
    private final CsrfTokenRequestHandler plain =
            new CsrfTokenRequestAttributeHandler();
    private final CsrfTokenRequestHandler xor =
            new XorCsrfTokenRequestAttributeHandler();

    @Override
    public void handle(
            HttpServletRequest request,
            HttpServletResponse response,
            Supplier<CsrfToken> csrfToken) {

        xor.handle(request, response, csrfToken);
        csrfToken.get(); // Force loading the token so the repository can issue the cookie.
    }

    @Override
    public String resolveCsrfTokenValue(
            HttpServletRequest request, CsrfToken csrfToken) {

        boolean hasHeader = StringUtils.hasText(
                request.getHeader(csrfToken.getHeaderName()));

        return (hasHeader ? plain : xor)
                .resolveCsrfTokenValue(request, csrfToken);
    }
}
~~~

Wire it into the security chain **instead of** the earlier `.csrf(...)` block:

~~~java
.csrf(csrf -> csrf
    .csrfTokenRepository(CookieCsrfTokenRepository.withHttpOnlyFalse())
    .csrfTokenRequestHandler(new SpaCsrfTokenRequestHandler()))
~~~

This is a **custom-defined class** (`SpaCsrfTokenRequestHandler`), not a built-in API class. Check your Spring Security version, cookie scope, token reissuance after login/logout, and XSS exposure. If the application uses only MVC forms with a session repository, this SPA handler is unnecessary.

### 6.4. Frontend Sending Raw Tokens Read from Cookies

With the cookie repository above, the raw token can be read from a same-origin cookie:

~~~javascript
function cookieValue(name) {
  const encodedName = encodeURIComponent(name) + "=";
  const entry = document.cookie
      .split("; ")
      .find(part => part.startsWith(encodedName));

  return entry
      ? decodeURIComponent(entry.substring(encodedName.length))
      : null;
}

const token = cookieValue("XSRF-TOKEN");
if (!token) {
  throw new Error("CSRF cookie not received yet; fetch a new token");
}

await fetch("/api/preferences", {
  method: "POST",
  credentials: "same-origin",
  headers: {
    "Content-Type": "application/json",
    "X-XSRF-TOKEN": token
  },
  body: JSON.stringify({ theme: "dark" })
});
~~~

The server must actually issue the cookie before JavaScript reads it, such as via a token-loading endpoint or page render accessing the token. With **deferred CSRF tokens**, an arbitrary GET does not guarantee the cookie was issued; inspect actual `Set-Cookie` headers. After login/logout, old CSRF tokens may be invalidated and the SPA must fetch a new token.

## 7. Spring Security Reactive/WebFlux: Forms and Headers

On Reactive, `CsrfWebFilter` protects requests and `ServerCsrfTokenRepository` handles generating/storing/loading tokens. For web apps using `WebSession`, the session-backed repository is `WebSessionServerCsrfTokenRepository`.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.csrf.WebSessionServerCsrfTokenRepository;

@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchange -> exchange
                .pathMatchers("/assets/**").permitAll()
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(csrf -> csrf
                .csrfTokenRepository(
                    new WebSessionServerCsrfTokenRepository()))
            .build();
    }
}
~~~

In WebFlux, tokens can be exposed as `Mono<CsrfToken>` inside an exchange attribute for view rendering. Example:

~~~java
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.reactive.result.view.Rendering;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@Controller
class ReactiveProfilePageController {

    @GetMapping("/profile/edit")
    Mono<Rendering> form(ServerWebExchange exchange) {
        Mono<CsrfToken> csrf = exchange.getAttribute(
                CsrfToken.class.getName());

        return csrf.map(token ->
            Rendering.view("profile/edit")
                .modelAttribute("_csrf", token)
                .build());
    }
}
~~~

This example assumes requests traverse `CsrfWebFilter` so the attribute holds `Mono<CsrfToken>`. Resolving the `Mono` to render the view ensures the token is loaded/generated when needed. Depending on version and template integration, views may receive the token automatically; verify real requests rather than generating tokens manually in controllers.

When submitting forms, WebFlux reads submitted tokens from the configured form parameter; when using `fetch`/JSON, use the header matching the active repository/handler. Key requirements remain identical across both stacks:

1. **Exact name** of the form parameter or header.
2. **Exact value and representation** of the token expected by the request handler.
3. **Exact context** (session, cookie repository, or signature verification if implemented).
4. **Requests traversing the security web filter chain**.

WebFlux also provides `CookieServerCsrfTokenRepository` if cookie-based tokens are needed for SPAs. A plain cookie repository does not automatically become signed double-submit; if sending raw tokens from cookies, verify that your Spring Security version's request handler is configured appropriately.

## 8. SameSite, CORS, and Header Channels: Understanding the Boundaries

### 8.1. Cross-Origin Does Not Mean Cross-Site

`https://ui.example.com` and `https://api.example.com` are **two different origins**, yet may belong to the **same site** under scheme-and-registrable-domain classification. `SameSite=Lax`/`Strict` cookies are not necessarily omitted merely because a request travels between two same-site subdomains.

If the frontend and API have different origins, the client must consider both CORS and cookies:

~~~javascript
await fetch("https://api.example.com/profile", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-TOKEN": token
  },
  body: JSON.stringify({ displayName: "Alice" })
});
~~~

This example assumes **the client already holds a valid token**. `credentials: "include"` allows the browser to consider sending credentials in cross-origin requests, yet **does not override** `SameSite`, `Secure`, or third-party cookie-blocking policies.

A cross-origin JavaScript request carrying custom headers typically **requires a CORS preflight**. The server must configure allowed origins, methods, headers, and credentials appropriately. Never use `Access-Control-Allow-Origin: *` for credentialed CORS responses. A failed preflight differs from a POST reaching the server and getting `403` due to CSRF.

### 8.2. Why Is Relying on CORS Alone Still Insufficient?

CORS primarily governs whether JavaScript on another origin may read responses and controls certain requests requiring preflight. Simple HTML forms can trigger cross-site POSTs **without preflight**; if cookies are sent and the server lacks protection, the action can still happen even if the external page cannot read the response.

Therefore, preserve **token verification** for state-changing requests using automatically sent credentials. `SameSite` cookies are a helpful layer, not a full replacement for CSRF tokens, especially with same-site cross-origin flows or poorly designed GET endpoints.

### 8.3. Do Headers Truly Block Attack Pages?

An off-origin HTML form cannot set a custom `X-CSRF-TOKEN` header. For cross-origin JavaScript, requests with such headers are normally constrained by preflight. Nevertheless, if CORS is configured too permissively or an XSS flaw exists in the target origin, an attacker may find additional impact paths. **Headers are only a transport channel**; the token itself must be unpredictable and properly verified by the server.

## 9. How Token Lifecycle Affects Forms and Headers

### 9.1. When Token Issuance Is Deferred

Modern Spring Security versions can **defer** loading/generating tokens until a form or handler actually accesses them. If an SPA waits for the `XSRF-TOKEN` cookie while loading only a static asset, the cookie might not exist yet. Explicitly initialize an appropriate token-issuance flow for the active repository.

### 9.2. After Login or Logout

Tokens may be cleared or rotated at authentication boundaries; an open form or an SPA holding a token in memory may keep sending the stale token.

Refresh tokens whenever authentication state transitions. Never disable CSRF globally just to make stale requests "work". Login and logout flows themselves also need CSRF evaluation because authentication endpoints can be abused.

### 9.3. Session Expiration or Changes Across Tabs

When a session expires, the old session's expected token becomes invalid. Stale forms must be reloaded or the client must fetch a new token once an active session exists. When multiple tabs share the same session, canonical per-session tokens can ordinarily be reused; if an application actively rotates canonical tokens, handle contention across tabs and concurrent requests.

### 9.4. Multiple Instances

If expected tokens reside in `HttpSession`/`WebSession`, all instances handling the same session must access consistent state. If a form GET hits node A while the POST hits node B without seeing the expected token, the request can be rejected. Inspect the session store or routing rather than exempting CSRF due to synchronization errors.

## 10. Testing Form and Header Channels

### 10.1. Test Case Matrix

| Request | Token via Form | Token via Header | Expected Outcome |
|---|---|---|---|
| Valid form POST | Current session's token | Not needed | Passes CSRF check |
| Valid JSON POST | Not needed | Current session's token | Passes CSRF check |
| POST missing token | No | No | Rejected |
| Form POST with wrong token | Wrong token | No | Rejected |
| Header POST with wrong token | No | Wrong token | Rejected |
| POST with session B's token + session A's cookie | Token B | Or token B | Rejected if expected is stored per session |
| POST with valid token, user lacks permission | Valid | Or valid | May pass CSRF, still rejected by authorization |
| Read-only GET | No | No | Normally does not require a CSRF token |
| POST from external page with auto-sent cookie | No valid token | No valid token | Rejected |

When a request carries **both a form token and a header**, source selection depends on the request handler. Avoid sending both unnecessarily; use the single channel suited to the client mechanism.

### 10.2. Spring Security Test for Servlet: Testing Forms and Headers Separately

With a `POST /profile/email` endpoint accepting form data and returning `204 No Content` on success, `MockMvc` can verify both transport channels:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class CsrfTransportTests {

    @Autowired
    MockMvc mvc;

    @Test
    void formFieldTokenIsAccepted() throws Exception {
        mvc.perform(post("/profile/email")
                .with(user("alice"))
                .with(csrf())
                .param("email", "new@example.test"))
            .andExpect(status().isNoContent());
    }

    @Test
    void headerTokenIsAccepted() throws Exception {
        mvc.perform(post("/profile/email")
                .with(user("alice"))
                .with(csrf().asHeader())
                .param("email", "new@example.test"))
            .andExpect(status().isNoContent());
    }

    @Test
    void missingTokenIsRejected() throws Exception {
        mvc.perform(post("/profile/email")
                .with(user("alice"))
                .param("email", "new@example.test"))
            .andExpect(status().isForbidden());
    }

    @Test
    void invalidHeaderTokenIsRejected() throws Exception {
        mvc.perform(post("/profile/email")
                .with(user("alice"))
                .with(csrf().asHeader().useInvalidToken())
                .param("email", "new@example.test"))
            .andExpect(status().isForbidden());
    }
}
~~~

The helpers `csrf()` and `csrf().asHeader()` build test requests carrying valid tokens as a parameter or header without forcing tests to scrape tokens from HTML. These tests assume a `204` controller, an active security filter chain, and an authorized mock user. For custom repositories/handlers, add tests exercising the real token flow rather than treating test helpers as proof that all browser paths work.

To verify session binding, set up **two real sessions** A and B, extract tokens from each session's form, and submit token A alongside session B's cookie. A session-bound token path must reject that swap.

### 10.3. Spring Security Test for Reactive

With `WebTestClient` bound to the Spring Security web filter chain:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

@SpringBootTest
class ReactiveCsrfTransportTests {

    @Autowired
    ApplicationContext context;

    private WebTestClient client() {
        return WebTestClient
            .bindToApplicationContext(context)
            .apply(springSecurity())
            .build();
    }

    @Test
    void postWithoutTokenIsRejected() {
        client().mutateWith(mockUser("alice"))
            .post().uri("/profile/email")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void postWithValidTokenReachesHandler() {
        client().mutateWith(mockUser("alice"))
            .mutateWith(csrf())
            .post().uri("/profile/email")
            .exchange()
            .expectStatus().isNoContent();
    }
}
~~~

This example assumes the WebFlux API exposes an endpoint returning `204`, handles the request body properly, and authorizes the mock user. Here `csrf()` verifies framework-level protection wiring. To specifically test **form parameters** versus **headers**, write HTTP integration tests that fetch real tokens and sessions via GET, send POSTs with cookies on each channel, and inspect requests/responses rather than inferring transport behavior from helper names.

### 10.4. Inspecting with DevTools and HTTP Tools

In an authorized environment:

1. Open the HTML form and confirm hidden `_csrf` exists in the **rendered** HTML with a non-empty value.
2. Submit the form and verify in Network → Request Payload/Form Data that the `_csrf` field has the right name.
3. For SPAs, check Request Headers for the configured `X-CSRF-TOKEN` or `X-XSRF-TOKEN`.
4. Remove the token from the field/header and retry the POST; the operation must not complete.
5. Modify the token or use a token from another session; the request must be rejected when the repository binds to sessions.
6. Log out/re-login and submit an old token; verify token lifecycle rules.
7. For cross-origin requests, separate **blocked CORS preflights**, **unsent cookies**, and **POSTs reaching the server with wrong tokens**.

Tools like cURL/Postman can attach cookies and headers arbitrarily, which helps test server logic. However, an HTTP client manually choosing a `Cookie` header **does not prove** a victim's browser will send that cookie in a cross-site request. Cross-check against real browser behavior and cookie policies.

## 11. Diagnosing HTTP 403 and Common Pitfalls

| Symptom | Questions to Ask | Resolution |
|---|---|---|
| Form looks right, yet POST `403` | Is the token present in final HTML, named `_csrf`, and tied to the right session? | Inspect template, filters, token repository, and actual request |
| SPA sends header, yet still `403` | Do the header name and raw/masked format match the request handler? | Align token channel/handler with current configuration |
| Browser reports CORS error | Was preflight sent and how did the server respond? | Fix CORS for valid origins/methods/headers while keeping CSRF |
| Fails right after login/logout | Was the old token invalidated? | Issue and fetch a fresh token after state transitions |
| Fails only on multipart | Does the parser supply the form parameter before `CsrfFilter` checks? | Review multipart ordering; consider headers for JS uploads |
| Fails on certain nodes | Is the expected token stored/retrieved consistently? | Check session store and routing |
| Header has a value, yet token rejected | Token from another session or injected cookie token? | Inspect expected storage, binding, signature/cookie scope |
| All POSTs work when CSRF is disabled | Was the client failing to send the right token? | Fix token issuance/reading rather than disabling broadly |
| Valid token present, yet still `403` | Is authorization, another matcher, or another defense blocking? | Inspect security chain, failure handlers, and business logic |

On Servlet, you may encounter `MissingCsrfTokenException` or `InvalidCsrfTokenException`; on WebFlux, check `CsrfWebFilter` branches. Never log full CSRF tokens or session IDs to observability systems. Safer diagnostics include **header presence/absence**, token source name, whether the token expired, and which filter made the decision.

## 12. Scenario-Based Self-Check

**Scenario A — form has cookie but missing field.** The user is logged in, the POST form sends a valid `JSESSIONID`, yet omits `_csrf`. **Conclusion:** the request must be rejected if within CSRF scope; authentication cookies do not replace submitted tokens.

**Scenario B — JSON sends `"_csrf"` field.** An SPA sends the token as a JSON property with no header, and the server uses the default request handler. **Conclusion:** do not assume Spring Security reads that JSON property; use the properly configured CSRF header.

**Scenario C — same session, form token changes on refresh.** Two form renders show two different strings, yet both requests succeed. **Conclusion:** the token may be XOR/masked on each render; this does not prove the canonical raw token rotated on every GET.

**Scenario D — header token from another session.** The header carries session B's token while the authentication cookie belongs to session A. **Conclusion:** with session-bound synchronizer tokens, the server must retrieve expected from A and reject token B.

**Scenario E — SPA reads raw cookie and sends header, getting 403.** The app uses `CookieCsrfTokenRepository` and an XOR handler for form tokens. **Conclusion:** check whether the request handler accepts raw headers, verify header name, and confirm the token was issued and refreshed post-login.

**Scenario F — multipart upload.** A file upload form includes a hidden token, yet the CSRF filter misses the parameter because multipart has not been parsed yet. **Conclusion:** review filter/parser ordering or send the token via header when using JavaScript, balancing temporary upload resource costs while maintaining CSRF verification.

## Conclusion

There are two standard channels for sending a **submitted CSRF token**: a **hidden field** inside HTML forms and an **HTTP header** actively attached by JavaScript or legitimate clients. Forms suit server-rendered workflows and traditional submissions; headers suit Ajax/JSON and certain upload flows. In both cases, the token must be application-issued, backed by a trusted **expected token** source, and verified by the server against the active context.

Spring Security **Servlet** uses components such as `CsrfFilter`, `CsrfTokenRepository`, and `CsrfTokenRequestHandler`; **Reactive/WebFlux** uses `CsrfWebFilter` and `ServerCsrfTokenRepository`. Correct configuration and testing must account for parameter/header names, raw vs. masked tokens, post-authentication lifecycles, cookies/sessions, CORS across origins, and `403` diagnostics. CSRF defense works alongside the other HTTP/browser layers of **SPRING_SECURITY_HTTP_PROTECTION**—CORS, CSP, HSTS, security headers, HTTP firewall, and session protection—each addressing a distinct set of risks.
