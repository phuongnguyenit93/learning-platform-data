# CSRF Token Missing Because It Was Not Created or Not Loaded

> **Chapter:** Error Diagnostics  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. Learners configure both Servlet and Reactive stacks, test web attack scenarios, and diagnose security conflicts during deployment.

## 1. The Problem: User Can Log In, Yet POST Returns 403

A Spring Boot application has a profile page. A user logs in, opens `GET /profile`, sees the form rendered normally, and clicks **Save**. The browser sends:

~~~http
POST /profile HTTP/1.1
Cookie: JSESSIONID=...
Content-Type: application/x-www-form-urlencoded

displayName=An
~~~

The server responds:

~~~http
HTTP/1.1 403 Forbidden
~~~

The user is logged in and has permission to update the profile, yet the request is still rejected. A common possibility is a **missing Cross-Site Request Forgery (CSRF) token**. Three distinct situations are often lumped together as "the token does not exist":

1. **The token has not been created or stored yet:** Spring Security defers loading/generating the token, and nothing in the page-rendering request asked for the actual value.
2. **The token exists, but the client never received it:** the template failed to render a hidden input, JavaScript never called a bootstrap endpoint, the cookie was not sent/readable, or a cache/CDN served stale content.
3. **The token was sent, but is invalid:** the token belongs to another session, rotated after login/logout, used the wrong header/parameter name, failed masked-token decoding, or came from an incompatible repository/handler pair.

**Status 403 only indicates that the request was rejected; it does not prove a CSRF error by itself.** Authorization, CORS, security chain selection, the HTTP firewall, a reverse proxy, and business logic can also produce 403. This lesson focuses on diagnosing CSRF cases while always keeping the root-cause verification step.

### Learning Objectives

After this lesson, you will be able to:

- Explain why CSRF tokens can be created **deferred/lazily** in modern Spring Security.
- Distinguish the CSRF token repository, how the token is exposed to views/SPAs, and how it is read on POST requests.
- Fix server-rendered forms and SPAs when the token has not been generated or loaded.
- Understand the difference between a **raw** CSRF token value and a **masked** value used to mitigate BREACH.
- Handle cases where the token changes after login/logout or session expiration.
- Configure and test on both **Servlet** and **Reactive/WebFlux** without mixing filters/repositories between the two stacks.
- Verify using DevTools, HTTP clients, MockMvc, WebTestClient, and selective logs without disabling CSRF just to "make 403 go away".

## 2. What Does CSRF Protect Against, and When Does It Apply?

CSRF exploits the browser's behavior of **automatically attaching ambient credentials bound to a session/context**, especially session cookies, to requests triggered by another site. If the server relies solely on cookies to trust state-changing requests, an untrusted website can cause the user's browser to perform unintended actions.

For example:

~~~text
User has a valid session cookie on app.example.com
        ↓
External site triggers a POST to app.example.com/profile
        ↓
Browser may automatically send matching cookies per cookie policy
        ↓
Server must not treat the cookie alone as proof the user intentionally submitted the form
        ↓
A CSRF token or equivalent protection distinguishes legitimate requests
~~~

In Spring Security, default CSRF protection typically checks **unsafe** HTTP methods such as `POST`, `PUT`, `PATCH`, and `DELETE`, while `GET`, `HEAD`, `OPTIONS`, and `TRACE` are normally treated as safe by the default matcher. Applications must be designed so they **never perform important state changes over GET**.

| Scenario | Is CSRF a Concern? | Reason |
|---|---|---|
| Spring MVC with session cookie login | Yes | Browser sends session cookies automatically |
| HTML form POST after logging in | Yes | Cookies may accompany requests initiated from another site |
| Same-origin SPA calling backend with session cookie | Yes | Frontend must send token alongside the session |
| API accepting HTTP Basic where browser caches credentials | Needs evaluation | Browser may attach credentials automatically in some contexts |
| Stateless API only accepting Bearer tokens explicitly added by code in headers | Depends on threat model | Not automatically exempt if cookies or other ambient auth exist |
| Read-only JSON API serving non-mutating GETs | No CSRF token needed for default GET | Does not justify moving state mutations to GET |

**CORS, SameSite cookies, and CSP are complementary layers, not universal replacements for CSRF tokens.** CORS restricts JavaScript from reading cross-origin responses under browser rules; it does not block every way another site can submit a request. SameSite restricts cookies in certain contexts, but follows site/origin rules and has its own deployment requirements.

## 3. CSRF Token Lifecycle in Servlet

In Spring Security Servlet, the primary components are:

- `CsrfFilter`: enforces CSRF protection on protected requests.
- `CsrfTokenRepository`: loads, generates, and persists the token value used for comparison.
- `HttpSessionCsrfTokenRepository`: stores the token in the HTTP session.
- `CookieCsrfTokenRepository`: stores the token in a cookie when appropriate for the frontend model.
- `CsrfTokenRequestHandler`: exposes the token to the request/view and resolves the token submitted by the client; modern Spring Security includes BREACH masking.
- `MissingCsrfTokenException` and `InvalidCsrfTokenException`: common exceptions when a CSRF-protected request lacks a token or carries an invalid token.

Overview model:

~~~mermaid
flowchart TD
    A[GET /profile] --> B[Security chain containing CsrfFilter]
    B --> C[Deferred CsrfToken]
    C --> D{Does view / controller / endpoint access token?}
    D -- Yes --> E[Repository loads token or generates/saves a new one]
    E --> F[Token is rendered into HTML / JSON / appropriate cookie]
    D -- No --> G[Does not necessarily load or create token immediately]
    F --> H[Browser stores session/cookie and receives token]
    H --> I[POST /profile with token]
    I --> J[CsrfFilter loads expected token from repository]
    J --> K{Is submitted token valid?}
    K -- Yes --> L[Proceed to authentication / authorization / controller]
    K -- No --> M[Reject, usually 403]
~~~

This diagram does not imply every system always uses sessions. An application may choose a cookie repository or a custom repository, and other filters still affect the request path. The core point is that **the token must be materialized, delivered to the client, retained in the proper context, and sent back on requests requiring verification**.

### Distinguish Three Separate Operations

| Operation | Component | Evidence |
|---|---|---|
| Generating and storing the expected token | `CsrfTokenRepository` | Session/cookie or appropriate storage holds the token |
| Delivering the token to the frontend | `CsrfTokenRequestHandler`, template, GET `/csrf`, cookie | Hidden input, JSON, or cookie appears |
| Reading and matching the token on POST | `CsrfFilter` + handler + repository | Token is accepted or raises a CSRF error |

**A token stored in the session that never appears in the form still causes 403.** Likewise, an `XSRF-TOKEN` cookie having a value does not prove the POST request sent the right header and handled masking properly.

## 4. Deferred/Lazy Tokens: If Never Accessed, They May Not Be Created

In modern Spring Security versions, loading the CSRF token can be **deferred** (*lazy*) to avoid accessing the HTTP session or persisting tokens unnecessarily on requests that never use them.

This optimization is valuable: a GET to a static page or an endpoint that needs no token does not force session creation simply because CSRF protection is enabled. However, it can confuse developers:

~~~text
GET /profile
  → CsrfFilter prepares the token-loading supplier
  → Controller returns template, but template never reads _csrf
  → Request finishes without materializing the token

POST /profile
  → Browser sends no token
  → CsrfFilter rejects request
  → 403 Forbidden
~~~

**This is not a bug where Spring Security "forgot to generate a token".** The frontend simply never requested loading/rendering the token according to the designed flow.

### Triggering Token Generation/Loading When Actually Needed

Example in MVC:

~~~java
import org.springframework.security.web.csrf.CsrfToken;

// Inside a controller handling a request processed by Spring Security:
CsrfToken csrfToken =
    (CsrfToken) request.getAttribute("_csrf");

if (csrfToken == null) {
    throw new IllegalStateException("CSRF attribute not available");
}

String tokenForClient = csrfToken.getToken();
~~~

`getToken()` is the operation needed to obtain the token value for the client; depending on the repository/handler, it resolves and persists the deferred token when required. **Do not call the getter just to log the token** or place it into public headers unnecessarily; a CSRF token is security-sensitive data.

The request attribute name is typically `_csrf`, though exposure can be customized via `CsrfTokenRequestHandler`. Always verify the actual name when using custom configuration.

### Signs of Lazy Loading

- HTML GET returns 200, yet the DOM contains no CSRF hidden input.
- Using a cookie repository, GET does not emit `Set-Cookie: XSRF-TOKEN=...` as expected.
- After adding a GET endpoint that actually reads the token, the cookie/JSON or form contains the token and POST succeeds.
- Logs do not show the token repository being read on GETs that need no CSRF; this may be **a deliberate optimization**, not a bug.

Do not "fix" this by calling `csrf.disable()`. The goal is to **provide the token when the frontend needs it**, not to remove verification.

## 5. Server-Rendered Forms: The Token Must Appear in the Sent HTML

For a form rendered by Spring MVC/Thymeleaf:

~~~html
<form th:action="@{/profile}" method="post">
  <label for="displayName">Display Name</label>
  <input id="displayName" name="displayName" type="text">
  <button type="submit">Save</button>
</form>
~~~

If the application uses Thymeleaf/Spring Security integration and `RequestDataValueProcessor` appropriately configured, the framework can **automatically insert the CSRF hidden input** for properly processed POST forms. Do not assume this feature works automatically with every template engine, custom form tag, or externally rendered HTML.

An explicit insertion (when not auto-inserted):

~~~html
<form action="/profile" method="post">
  <input type="text" name="displayName">
  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">
  <button type="submit">Save</button>
</form>
~~~

In this Thymeleaf example, accessing `_csrf.token` forces the template to evaluate the token value and causes the lazy/deferred token to materialize. **Do not add two duplicate CSRF inputs** if the framework already auto-inserts one; inspect the final HTML and actual POST request.

### How to Inspect with DevTools

1. Open **Network → GET /profile → Response/Preview** and look for the actual hidden input in the HTML.
2. Check both the `name` and `value` of the input, not just attributes in template source files.
3. Submit the form; in **Network → POST /profile → Payload/Form Data**, verify the parameter is sent and the matching session cookie accompanies the request.
4. If POST still returns 403, check whether it is `MissingCsrfTokenException` or `InvalidCsrfTokenException`/handler configuration rather than guessing from the UI.

**With HTML templates using BREACH token masking, the token rendered in the form may differ between GETs** even though the underlying token in the session has not changed. Do not conclude from differing hidden input strings that the session token rotated.

### Errors Caused by HTML Taking the Wrong Path

A form may be:

- Built with Thymeleaf, except a new snippet used static `action` instead of `th:action`.
- Served from a CDN as pre-built HTML, bypassing Spring MVC.
- Rendered by React/Vue/Angular with no `_csrf` request attribute.
- Containing a disabled input, an input outside the `<form>`, or stripped by JavaScript before submit.
- Submitted via `fetch`/XHR where code reads only specific fields and **omits the hidden token**.

In these cases, inspect the **actual sent request**, not just the rendered UI.

## 6. SPA: The Token Does Not Appear Automatically Just Because the User Logged In

A Single Page Application may load HTML/JS from a CDN while Spring Security serves an API using session cookies. Without Thymeleaf rendering forms, the frontend must have an **explicit token retrieval flow**.

Common approach:

1. The browser loads the app and obtains or creates a session via the login mechanism.
2. The SPA calls a backend GET endpoint to **materialize and retrieve the CSRF token**.
3. The SPA sends the token in `POST`/`PUT`/`PATCH`/`DELETE` requests using the **exact header name** and matching session cookie.
4. After login/logout or session/token changes, the SPA fetches a fresh token before making protected requests.

Example backend-provided endpoint:

~~~http
GET /csrf HTTP/1.1
Accept: application/json
Cookie: JSESSIONID=...
~~~

Illustrative response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "parameterName": "_csrf",
  "headerName": "X-CSRF-TOKEN",
  "token": "TOKEN_VALUE_FROM_SERVER"
}
~~~

`TOKEN_VALUE_FROM_SERVER` is a placeholder; never hard-code a fixed token in a real application. The header name may be `X-CSRF-TOKEN` or `X-XSRF-TOKEN` depending on the repository and configuration.

When tokens are stored in the session, the frontend must preserve the same session between retrieving the token and sending POST. For cross-origin APIs with cookies, configure `fetch` credentials, SameSite/Secure, and CORS deliberately; arbitrary websites must not be allowed to read `/csrf`.

## 7. Servlet: A GET /csrf Endpoint Solves Lazy Loading

Example Spring MVC controller providing a CSRF token for an SPA:

~~~java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CsrfTokenController {

    @GetMapping("/csrf")
    public ResponseEntity<CsrfToken> csrf(CsrfToken csrfToken) {
        // CsrfToken is exposed on the request by Spring Security.
        // Serializing the token causes its value to be accessed.
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(csrfToken);
    }
}
~~~

This endpoint **does not replace CsrfFilter**. It merely returns the token to the client while Spring Security continues verifying tokens on protected requests.

Conditions for this to work:

- The `/csrf` route actually passes through a `SecurityFilterChain` with CSRF protection and the corresponding request attribute enabled.
- The authorization rule for `GET /csrf` fits the login/SPA flow: it may allow access before login if the design needs a token prior to form login, subject to auth/CORS/cache review.
- The response must not be publicly cached; never leak the token via analytics, logs, or URL query parameters.
- The serializer must access the configured token value; if using a custom serializer/handler, inspect the actual JSON output.
- When the SPA uses session cookies, the cookie/session must stay consistent between GET token and POST.

### Example SecurityFilterChain

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class WebSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/csrf").permitAll()
            .requestMatchers(HttpMethod.GET, "/profile").authenticated()
            .requestMatchers(HttpMethod.POST, "/profile").authenticated()
            .anyRequest().authenticated()
        );

        http.formLogin(Customizer.withDefaults());
        http.csrf(Customizer.withDefaults());
        return http.build();
    }
}
~~~

This example only illustrates CSRF integration. It does not create users, a database, a profile page, or a complete API. If the project has multiple security chains, verify which chain matches `/csrf` and `/profile`; a `/csrf` route routed into a chain without CSRF may lack the required request attribute.

### JavaScript Fetching the Token and Sending It with POST

~~~javascript
async function loadCsrfToken() {
  const response = await fetch("/csrf", {
    method: "GET",
    credentials: "same-origin",
    cache: "no-store"
  });
  if (!response.ok) {
    throw new Error("Cannot load CSRF token");
  }
  return response.json();
}

async function saveProfile(displayName) {
  const csrf = await loadCsrfToken();

  const response = await fetch("/profile", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      [csrf.headerName]: csrf.token
    },
    body: JSON.stringify({ displayName })
  });

  if (!response.ok) {
    throw new Error("Profile save failed: " + response.status);
  }
}
~~~

`credentials: "same-origin"` fits when the SPA and API share **the same origin**. If the API is on a different origin, an explicit cookie/CORS design is needed; do not switch to `include` indiscriminately or allow every origin to read the token. This JS snippet does not implement validation, authentication, or business error handling; it only illustrates the CSRF token flow.

## 8. Session Repository vs. Cookie Repository: Where Does the Token Live?

When diagnosing, first locate **the repository configured in the security chain actually handling the request**.

| Repository | Where Is the Token Stored? | How It Reaches the Frontend | Common Failures |
|---|---|---|---|
| `HttpSessionCsrfTokenRepository` | Server HTTP session | Hidden input or `GET /csrf` endpoint | GET did not materialize, session mismatch, missing session cookie |
| `CookieCsrfTokenRepository` | Server-issued CSRF cookie | JS reads cookie if allowed, or appropriate endpoint | Cookie not created yet, `HttpOnly`, Path/Domain/Secure, wrong header |
| Custom `CsrfTokenRepository` | Application-specific | Per custom contract | Async save/load race, key mismatch, cache, or cluster sync |

**A CSRF cookie does not replace an authentication cookie.** For example, an SPA using session cookie `JSESSIONID` and cookie `XSRF-TOKEN`: the first identifies the session; the second holds the value the frontend must copy into a header to prove the request was not simply triggered by another site.

For session-based repositories, the **expected token** is bound to the session. If GET fetched a token under session A while POST runs under session B, session A's token will not match.

### Symptoms of Out-of-Sync Sessions

~~~text
GET /csrf
  Cookie: JSESSIONID=A
  -> token_A

POST /profile
  Cookie: JSESSIONID=B
  X-CSRF-TOKEN: token_A
  -> expected token_B or no token yet
  -> 403
~~~

This can happen when:

- The browser omits the cookie on POST due to `SameSite`, `Secure`, domain, or Path.
- The SPA fetches the token from an API on a different hostname without proper credentials settings.
- The session expired or was invalidated.
- The session changed after login/logout, while the frontend kept the old token.
- The application runs across multiple nodes with inconsistent session storage.
- A proxy or cache serves HTML/token responses belonging to another session.

Do not assume a syntactically non-empty token string is enough; verify **same context and same repository**.

## 9. CookieCsrfTokenRepository and Cookie/Header Names

For Servlet applications where JavaScript needs to read the token from a cookie, you may consider:

~~~java
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

CookieCsrfTokenRepository repository =
    CookieCsrfTokenRepository.withHttpOnlyFalse();
~~~

A common setup uses:

~~~text
Cookie: XSRF-TOKEN=<token-value>
Request header: X-XSRF-TOKEN: <token-value>
Request parameter: _csrf=<token-value>
~~~

**Why isn't `withHttpOnlyFalse()` the default for every application?** It makes the token in the cookie readable by same-origin JavaScript. This enables the SPA pattern, but removes one barrier preventing JavaScript from accessing the token. If you use server-rendered forms or `GET /csrf` JSON with an `HttpOnly` session cookie, you may not need a JavaScript-readable CSRF cookie at all.

Notes:

1. The CSRF cookie may **not be issued yet** if the deferred token has not been loaded/initialized.
2. Cookie and header names can be customized; do not hard-code `X-CSRF-TOKEN` if the repository expects `X-XSRF-TOKEN`.
3. Check `Path`, `Domain`, `Secure`, `SameSite`, and whether the browser sends/permits reading the cookie in the real environment.
4. Another website must never be allowed to read the CSRF cookie arbitrarily. An overly broad CORS config on the token endpoint can break the protection boundary.
5. If using multiple hosts or subdomains, design cookie domain/path intentionally; do not set `Domain=.example.com` just so "everywhere gets a token".

### Configuring the Repository in Servlet

~~~java
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

// Part of the HttpSecurity config for the chain handling that HTML/API:
http.csrf(csrf -> csrf
    .csrfTokenRepository(CookieCsrfTokenRepository.withHttpOnlyFalse())
);
~~~

**This snippet alone is not a complete SPA solution** in Spring Security when token masking and deferred tokens are enabled: you must also ensure the token is initialized, verify how the request handler decodes header values, and handle refreshing the token after authentication/logout. Do not simply add the repository and assume every SPA framework will work automatically.

## 10. BREACH Masking: HTML Token May Differ from the Repository's Raw Token

To reduce risk from compression side-channel attacks like **BREACH**, modern Spring Security Servlet typically uses `XorCsrfTokenRequestAttributeHandler` to expose a masked token value on the request/view. Each masking step can produce a different string even when the **raw token** stored in the repository stays unchanged.

Distinguish:

| Value | Source | Usage |
|---|---|---|
| Raw token | CSRF repository/session or cookie | Acts as the expected secret/reference |
| Masked token | Request attribute token rendered to HTML | Sent back using a handler capable of decoding it |
| Token in JS-sent header | JSON bootstrap or cookie | Handler must understand raw vs. masked format |

Illustrative example:

~~~text
Expected token in repository:  token_ABC

1st GET /profile:
  hidden _csrf = MASKED_1(token_ABC)

2nd GET /profile:
  hidden _csrf = MASKED_2(token_ABC)

Valid POST:
  Client submits masked token received from form
  Handler unmasks the value and compares against token_ABC
~~~

**Do not strip, mask, or hash tokens manually on the frontend.** Send back the exact value supplied by the server for its corresponding handler/repository. Differing hidden tokens across two responses do not prove CSRF token rotation or a caching bug.

### Pitfall: SPA Reading a Raw Cookie

An SPA reading the `XSRF-TOKEN` cookie usually obtains the **raw token**. If the server uses a handler expecting only a masked token from the request attribute, sending the raw token in a header may fail decoding as expected and produce 403.

This is a **token sent but rejected by the handler** error, distinct from a token not being created. Inspect both the repository and `CsrfTokenRequestHandler`.

### Example Combined Handler for Servlet SPAs and Forms

One approach following modern Spring Security patterns combines:

- `XorCsrfTokenRequestAttributeHandler` to expose/mask tokens for HTML forms.
- `CsrfTokenRequestAttributeHandler` to read raw tokens from headers sent by an SPA reading the cookie.
- Eagerly resolving the deferred token when issuing the cookie for the SPA.

Illustrative class:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.util.function.Supplier;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.CsrfTokenRequestHandler;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;
import org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler;
import org.springframework.util.StringUtils;

public final class SpaCsrfTokenRequestHandler
        implements CsrfTokenRequestHandler {

    private final CsrfTokenRequestAttributeHandler plain =
        new CsrfTokenRequestAttributeHandler();

    private final XorCsrfTokenRequestAttributeHandler xor =
        new XorCsrfTokenRequestAttributeHandler();

    @Override
    public void handle(
            HttpServletRequest request,
            HttpServletResponse response,
            Supplier<CsrfToken> csrfToken) {
        // HTML/forms continue using BREACH-masked values.
        xor.handle(request, response, csrfToken);

        // SPAs needing the cookie must trigger the deferred token.
        csrfToken.get();
    }

    @Override
    public String resolveCsrfTokenValue(
            HttpServletRequest request,
            CsrfToken csrfToken) {
        String headerValue = request.getHeader(csrfToken.getHeaderName());
        if (StringUtils.hasText(headerValue)) {
            // Raw token sent by the SPA from the cookie via header.
            return plain.resolveCsrfTokenValue(request, csrfToken);
        }
        // Token in HTML forms may be masked.
        return xor.resolveCsrfTokenValue(request, csrfToken);
    }
}
~~~

Servlet chain configuration:

~~~java
http.csrf(csrf -> csrf
    .csrfTokenRepository(CookieCsrfTokenRepository.withHttpOnlyFalse())
    .csrfTokenRequestHandler(new SpaCsrfTokenRequestHandler())
);
~~~

**Conditions and limitations:**

- This example targets Spring Security Servlet environments providing these APIs; check against your exact version.
- Calling `csrfToken.get()` on every request in `handle` may materialize tokens on more GETs than the default lazy design; that is an **intentional trade-off** so the SPA receives the cookie, not a default optimization for every web app.
- Cookie behavior must be tested after login/logout, when the server clears the old token and needs to issue a new one.
- If the frontend receives a **masked token via JSON** and sends that exact token back, handling differs; do not apply a raw-cookie handler to every strategy.
- Do not mix a custom handler that rejects raw tokens with cookie-reading JS and assume the 403 came from authorization.

### When to Prefer GET /csrf Over a Readable Cookie

If frontend and backend share the same origin, a JSON endpoint that explicitly materializes the token with `Cache-Control: no-store` can be easier to reason about than forcing a cookie onto every GET. For systems using forms and sessions, the request-attribute token with Thymeleaf is usually simplest.

**No single repository/handler is optimal for every application.** Choose based on SSR/SPA architecture, cookies/sessions, browser behavior, response compression, and privacy requirements; then test the complete flow.

## 11. After Login/Logout, Old Tokens May No Longer Be Valid

Spring Security may clear or invalidate the previous CSRF token upon successful authentication or logout to prevent reusing a token tied to an outdated security context.

Example SPA scenario:

~~~text
GET /csrf before login
  -> token_A

POST /login with token_A
  -> login succeeds
  -> old token may be cleared/invalidated

SPA still holds token_A in memory/old cookie

POST /profile with token_A
  -> 403 due to new expected token or missing current token
~~~

**Safer flow:**

1. Obtain a CSRF token for the login form or login request per the application's mechanism.
2. Log in; expect that authentication success may rotate the session/token.
3. **Reload the CSRF token after login**, or have the server issue a fresh token via a tested flow.
4. On successful logout, reset frontend token state; if continuing to call CSRF-protected endpoints, fetch a fresh token for the new context.

In an SPA, after login/logout inspect whether `XSRF-TOKEN` was cleared, whether the response sets a new `Set-Cookie`, and when the next token-bootstrap request runs. **Do not store tokens indefinitely in `localStorage` or `sessionStorage`** assuming they remain valid across session changes.

### A Changing Masked Token Does Not Mean the Raw Token Changed

Distinguish two events:

~~~text
1st and 2nd GET /profile:
  masked form tokens differ
  underlying repository token may remain identical

Login/logout:
  expected repository token may be cleared
  must issue/fetch a new token for the current session
~~~

When analyzing a bug, do not cite changing hidden `_csrf` strings across page loads as proof that the session reset. Inspect the repository lifecycle, authentication, and cookie/session state without logging raw tokens.

## 12. Cookies, SameSite, Secure, and the Browser Not Carrying the Right Session

A token can be generated and delivered to the client, yet POST still fails with 403 because the browser does not send the same session:

| Symptom | Common Cause | How to Verify |
|---|---|---|
| GET `/csrf` returns token, POST omits `JSESSIONID` | `SameSite`, `Secure`, Path/Domain, fetch credentials | Inspect request `Cookie` and Application/Cookies in DevTools |
| CSRF cookie exists on API origin, JS cannot read it | `HttpOnly`, different origin, Path | Inspect cookie scope and token delivery method |
| Works on local HTTP, fails behind HTTPS/proxy | Reverse proxy not forwarding scheme, wrong Secure cookie/callback URL | Check TLS termination and trusted forwarded headers |
| Token GET hits node A, POST hits node B and fails | Unshared session storage or misrouted traffic | Check session replication/storage and affinity if used |
| Fails only after idle period | Session timeout, stale token | Check session lifetime and re-bootstrap logic |
| Cross-origin SPA/API: GET token works, POST loses cookie | Wrong `fetch` credentials or cookie policy | Inspect both requests, not just JSON response |
| OPTIONS preflight returns 403 | CORS disallows Origin/method/header | Check preflight before blaming CSRF |

**Site differs from origin.** Two subdomains may be same-site under certain cookie rules while remaining **cross-origin** for SOP/CORS. Do not assume that because cookies are sent, JavaScript is allowed to read `/csrf` from another origin.

If cross-origin credentials are required, CORS must explicitly allow the specific origin, method, and required headers; never use a wildcard origin for credentialed requests. `SameSite=None` normally requires `Secure` in modern browsers, and should only be used with a clear business reason and CSRF/cookie privacy review.

## 13. CORS Can Block Before CSRF Is Ever Checked

When an SPA sends a custom CSRF header to a cross-origin API, the browser may trigger a preflight:

~~~http
OPTIONS /profile HTTP/1.1
Origin: https://frontend.example.net
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

If the CORS configuration does not allow `X-CSRF-TOKEN` or the active origin, the browser may never send the actual POST request. A developer sees the frontend error and assumes the token is missing, when **the POST CSRF filter never ran**.

### Diagnostic Order

1. Inspect **Network → OPTIONS** and the `Access-Control-Request-Headers` header.
2. Check whether the preflight response permits the right origin, method, and CSRF header.
3. Confirm whether the browser actually sends the real POST request.
4. If POST is sent and returns 403, examine CSRF validation, authentication, and authorization separately.
5. If preflight succeeds yet JS cannot read the response, inspect CORS headers on the actual response; do not weaken CSRF.

Configure CORS on the backend API and integrate it properly into the security chain. **`permitAll()` on OPTIONS does not automatically emit CORS headers.** Conversely, permitting CORS does not grant business permissions or attach CSRF tokens to requests.

## 14. The Actual Security Chain Decides Which Repository/Handler Applies

A project has two Servlet chains:

~~~text
API chain: /api/** -> session/API auth, CSRF config A
Web chain: everything else -> form login, CSRF config B
~~~

If `GET /csrf` is served by the web chain while `POST /api/profile` enters an API chain using a different repository, the token obtained from GET may not match POST even within the same application.

Common mistakes:

- `GET /csrf` returns a session token while POST uses a cookie repository.
- `GET /csrf` enters a chain with CSRF disabled, so the request attribute is missing.
- One chain uses `CookieCsrfTokenRepository` while another uses `HttpSessionCsrfTokenRepository`.
- `securityMatcher("/api/**")` omits or shadows the intended route.
- A fallback chain precedes the API chain, causing both routes to use the wrong entry point/repository.
- Bypassing Spring Security with `web.ignoring()` instead of `permitAll()`, preventing token exposure.

**Find the selected chain using logs, matchers, and tests**, then compare repositories/handlers. Do not try to patch it by putting the same static token across every chain.

### PermitAll Does Not Mean Skipping CSRF

~~~java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/public/form").permitAll()
    .anyRequest().authenticated()
);
~~~

If the chain still has CSRF enabled, `POST /public/form` may require a token even though the endpoint is `permitAll()` at authorization. This behavior is **by design**: authorization and CSRF guard against different risks.

### A Truly Stateless Cookie-Free API

If an API **genuinely accepts only Bearer tokens explicitly placed into `Authorization` by JavaScript and never relies on ambient browser credentials**, the team may choose a different CSRF strategy or scope CSRF-protected endpoints with a targeted matcher.

Verify that no session cookies, HTTP Basic/browser auth, or other ambient authentication paths remain. Never copy `csrf.disable()` across the entire application merely because one API returns JSON. In particular, a frontend using cookie credentials still needs CSRF evaluation even if the API returns JSON.

## 15. Reactive/WebFlux: Tokens as Mono and Subscription

In **Spring Security Reactive/WebFlux**, the equivalent mechanism uses components such as:

- `CsrfWebFilter`: enforces CSRF on reactive web exchanges.
- `ServerCsrfTokenRepository`: loads, generates, and saves tokens.
- `WebSessionServerCsrfTokenRepository`: repository backed by web session.
- `CookieServerCsrfTokenRepository`: cookie-backed repository for SPA designs where appropriate.
- `ServerCsrfTokenRequestHandler` implementations governing how token values are exposed and resolved.

**Do not use Servlet `CsrfFilter`, `HttpSessionCsrfTokenRepository`, or `HttpServletRequest` in WebFlux.** Reactor works with publisher streams, so merely having a `Mono<CsrfToken>` does not ensure the token value is computed unless a subscriber consumes it.

### 15.1. Endpoint Materializing the CSRF Token in WebFlux

Spring Security WebFlux may expose a `Mono<CsrfToken>` in `ServerWebExchange` attributes keyed by `CsrfToken.class.getName()`. Illustrative endpoint:

~~~java
import org.springframework.http.CacheControl;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
public class ReactiveCsrfTokenController {

    @GetMapping("/csrf")
    public Mono<CsrfToken> csrf(ServerWebExchange exchange) {
        exchange.getResponse().getHeaders()
            .setCacheControl(CacheControl.noStore());

        Mono<CsrfToken> tokenMono =
            exchange.getAttribute(CsrfToken.class.getName());

        if (tokenMono == null) {
            return Mono.error(new IllegalStateException(
                "No CSRF token attribute: check security chain"
            ));
        }
        return tokenMono;
    }
}
~~~

Returning `Mono<CsrfToken>` for WebFlux serialization causes the publisher to be subscribed during response writing, so the required CSRF token materializes. This example assumes a compatible Spring Security WebFlux version and that the endpoint passes through a `SecurityWebFilterChain` with CSRF configured.

If code merely reads `Mono<CsrfToken>` from the attribute without returning, subscribing to, or handling it properly, the token may **remain uncreated/unloaded** — analogous to deferred loading in Servlet. Do not call `block()` inside a reactive request flow to force the token, as that can block the event loop or break the reactive pipeline.

### 15.2. SecurityWebFilterChain for SPA Flow

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
        http.authorizeExchange(auth -> auth
            .pathMatchers(HttpMethod.GET, "/csrf").permitAll()
            .pathMatchers("/profile").authenticated()
            .anyExchange().authenticated()
        );

        http.csrf(Customizer.withDefaults());
        http.formLogin(Customizer.withDefaults());
        return http.build();
    }
}
~~~

If WebFlux serves only the API while HTML comes from a CDN, the token endpoint belongs to the backend API and must satisfy appropriate CORS/credentials policies. The CSP of **the HTML response** is issued by the frontend, not automatically injected onto CDN pages by enabling CSRF in WebFlux.

### 15.3. Cookie Repository in Reactive

In WebFlux, the cookie repository can be configured via:

~~~java
import org.springframework.security.web.server.csrf.CookieServerCsrfTokenRepository;

http.csrf(csrf -> csrf
    .csrfTokenRepository(
        CookieServerCsrfTokenRepository.withHttpOnlyFalse()
    )
);
~~~

The same concerns as Servlet still apply: deferred tokens, whether the cookie is actually emitted, whether JS can read it, token changes after login/logout, and how the reactive request handler accepts tokens. **Do not assume renaming classes guarantees identical behavior**: verify the actual token format, headers, and WebFlux behavior in your exact version.

## 16. MockMvc: Separating CSRF Filter Tests from Real Token Loading Tests

MockMvc provides helpers from `spring-security-test` to verify the CSRF path. Assume the application has `POST /profile` for authenticated users and the controller returns HTTP 204 on success.

### 16.1. Missing Token → Usually 403

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

mockMvc.perform(post("/profile")
        .with(user("alice").roles("USER"))
        .contentType("application/json")
        .content("{\"displayName\":\"Alice\"}"))
    .andExpect(status().isForbidden());
~~~

**Conditions:** the route belongs to a Servlet security chain with CSRF protection, no matcher exception skips it, and POST reaches the controller when the token is valid. If the app uses a custom denied handler or an external proxy outside MockMvc, status may differ.

### 16.2. Helper-Supplied Token → Passes CSRF Filter

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;

mockMvc.perform(post("/profile")
        .with(user("alice").roles("USER"))
        .with(csrf())
        .contentType("application/json")
        .content("{\"displayName\":\"Alice\"}"))
    .andExpect(status().isNoContent());

mockMvc.perform(post("/profile")
        .with(user("alice").roles("USER"))
        .with(csrf().useInvalidToken())
        .contentType("application/json")
        .content("{\"displayName\":\"Alice\"}"))
    .andExpect(status().isForbidden());
~~~

These two cases verify that the CSRF filter rejects/accepts tokens, but **`with(csrf())` does not prove the frontend actually loaded the token properly**. The helper synthesizes a token for the test, which can mask real-world bugs such as missing hidden inputs or cookies not emitted on GET.

### 16.3. Testing the Real GET /csrf → POST /profile Flow

With the **default `HttpSessionCsrfTokenRepository`** in the illustrative Servlet configuration, you can fetch the token via the real endpoint, retain the same session, and submit POST:

~~~java
import com.jayway.jsonpath.JsonPath;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MvcResult;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

MvcResult bootstrap = mockMvc.perform(get("/csrf"))
    .andExpect(status().isOk())
    .andReturn();

String json = bootstrap.getResponse().getContentAsString();
String token = JsonPath.read(json, "$.token");
String headerName = JsonPath.read(json, "$.headerName");

MockHttpSession session =
    (MockHttpSession) bootstrap.getRequest().getSession(false);
assertNotNull(session, "Expected session from HttpSessionCsrfTokenRepository");

mockMvc.perform(post("/profile")
        .session(session)
        .with(user("alice").roles("USER"))
        .header(headerName, token)
        .contentType("application/json")
        .content("{\"displayName\":\"Alice\"}"))
    .andExpect(status().isNoContent());
~~~

**Scope of this example:** this test assumes the Spring MVC `GET /csrf` endpoint exists, a session repository is used, MockMvc has Spring Security integrated, and `JsonPath` is available in test dependencies. With `CookieCsrfTokenRepository`, pass the emitted cookie to the request instead of assuming a `MockHttpSession` was created.

In addition to a passing POST, the test should include a case omitting the token within **that same session** to confirm 403. When the endpoint returns a masked token, send back the exact value issued by the endpoint and let the request handler process it; **do not decode or slice the string manually** in tests.

### 16.4. Testing Stale Tokens After Login/Logout

A realistic integration test can:

1. Call `GET /csrf` and obtain token A.
2. Complete login using session A via the application's login mechanism.
3. Send POST with token A; observe whether it is invalidated as configured.
4. Call `GET /csrf` after login and obtain the token bound to the current session.
5. Send POST with the new token and confirm the controller is invoked.

Do not use `with(csrf())` for steps 3–5 if the goal is to verify the real repository token lifecycle. Manage authentication/session cookies and security chains explicitly in the test.

## 17. WebTestClient: Reactive CSRF Filter and Limits of Mock Helpers

With Spring Security WebFlux, use the Reactive helpers:

~~~java
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.csrf;

// Authenticated, but POST lacks a CSRF token.
webTestClient.mutateWith(mockUser("alice").roles("USER"))
    .post()
    .uri("/profile")
    .bodyValue("{\"displayName\":\"Alice\"}")
    .exchange()
    .expectStatus().isForbidden();

// Test helper builds a valid request via CSRF test support.
webTestClient.mutateWith(mockUser("alice").roles("USER"))
    .mutateWith(csrf())
    .post()
    .uri("/profile")
    .bodyValue("{\"displayName\":\"Alice\"}")
    .exchange()
    .expectStatus().isNoContent();
~~~

As with Servlet, these cases require the `POST /profile` route and a WebTestClient configured with Spring Security; they assume the controller returns 204 once the request passes CSRF/auth/authorization.

Separately testing the lazy-token endpoint:

~~~java
import static org.hamcrest.Matchers.not;
import static org.hamcrest.Matchers.emptyOrNullString;

webTestClient.get()
    .uri("/csrf")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueMatches("Cache-Control", ".*no-store.*")
    .expectBody()
    .jsonPath("$.token").value(not(emptyOrNullString()))
    .jsonPath("$.headerName").exists();
~~~

This snippet requires the WebFlux controller from section 15 and a working JSON serializer. It tests **that the endpoint materialized a token**, which is not enough to prove the browser preserves the right session/cookie between GET and POST.

To test end-to-end, use WebTestClient against a **real HTTP server with forwarded session/cookies**, or Playwright/browser tests. The mock `csrf()` helpers do not exercise CORS failures, `SameSite` cookies, proxy caching, or whether the frontend actually calls GET token before POST.

## 18. Inspecting with DevTools: Three Requests to View Together

When the frontend reports 403, do not inspect only the single failed POST. Open DevTools → Network and sort chronologically:

<escape>**A. GET HTML/GET /csrf → B. POST /login (if applicable) → C. POST /profile**</escape>

### A. GET Page or GET Token

- Is there a real HTTP 200, rather than a 302 to login or a stale cached response?
- If it is an HTML form, is the proper `_csrf` hidden input present in the returned HTML?
- If it is JSON, are `token`, `headerName`, and `Cache-Control: no-store` present?
- If using a cookie repo, does the response include `Set-Cookie: XSRF-TOKEN=...` when needed?
- Was the session cookie attached properly?
- Did the request enter the right security chain with CSRF enabled?

### B. After Login/Logout

- Did authentication rotate the session or clear the token?
- Did the SPA re-fetch the token after the security context changed?
- Did a response issue a fresh token/cookie after login?
- Did an asynchronous request fire using the old token **before** token refresh finished?

### C. Protected POST

- Did the browser send the right session-identifying `Cookie`?
- Is the right `X-CSRF-TOKEN`/`X-XSRF-TOKEN` header or `_csrf` form parameter present?
- Does the header/parameter name match what the server's repository/handler expects?
- Did the browser send an OPTIONS preflight that got blocked before POST?
- Is the 403 from a CSRF exception or from authorization/HTTP firewall/gateway?

Never share Network screenshots containing raw cookies or tokens. When filing tickets, **redact all secrets**, keeping only header names, presence indicators, and request IDs.

## 19. Safe Diagnostics with Logs

In a controlled dev/staging environment, enable selective logging:

~~~properties
logging.level.org.springframework.security=DEBUG
logging.level.org.springframework.security.web.csrf=DEBUG
logging.level.org.springframework.security.web.server.csrf=DEBUG
~~~

Actual log levels and content depend on your Spring Security version. When needed, enable TRACE **temporarily** on a specific component, but strictly avoid writing raw tokens, cookies, Authorization headers, or personal data to shared logs.

Useful signals:

| Signal | What It Helps Verify |
|---|---|
| `MissingCsrfTokenException` | A request was evaluated as lacking a valid expected CSRF token in filter context |
| `InvalidCsrfTokenException` | Supplied token did not match expected or had wrong representation |
| Selected security chain and matcher path | Which repository/handler applies |
| Presence of `CsrfFilter`/`CsrfWebFilter` in the chain | Whether the request was processed by a CSRF filter |
| Configured CSRF token repository | Session, cookie, or custom |
| HTTP 302 to login or 401 challenge | Likely authentication, not CSRF |
| CORS preflight 403 | POST may never have been sent |
| `RequestRejectedException` or WAF block | Request may have been rejected before CSRF |

**Do not assume there is only one exception type for "missing token".** Spring Security may distinguish a repository lacking an expected token from an existing expected token where the request failed to send or match it. Exact exception names also depend on the filter, repository, and request handler.

### Suggested Logging Workflow

1. Locate the request/correlation ID across app, proxy, and browser.
2. Confirm whether the request reached Spring and which chain handled it.
3. Find the filter or exception that produced the response.
4. Verify the expected token exists in the right repository **without printing token values to logs**.
5. Check whether the client sent a token; if present, classify as session mismatch, wrong name, masked/raw mismatch, or stale token.
6. Reproduce after fixing using POST tests with/without a token and a real browser.

## 20. Symptom-Based Diagnostic Table

| Symptom | Possible Cause | Priority Check | Right Direction to Fix |
|---|---|---|---|
| Form POST 403, HTML lacks `_csrf` input | Template does not materialize token; missing form processor integration | Inspect HTML response and POST Form Data | Use proper template integration or render hidden input |
| SPA lacks `XSRF-TOKEN` cookie after GET | Deferred token never accessed; cookie Path/Domain | Inspect GET response and repository | Explicitly GET token or use appropriate handler |
| `GET /csrf` returns 302 to login | Route not permitted when needed, wrong chain | Check response `Location` and chain | Set auth rule on token endpoint per design |
| `GET /csrf` returns 500 due to null attribute | Endpoint bypasses CSRF-enabled chain | Check filter chain/matcher | Ensure route is processed by CSRF filter |
| `GET /csrf` returns token, POST lacks header | Frontend ignores result or fires before bootstrap | DevTools Initiator, Headers, JS flow | Await token bootstrap and attach correct header |
| POST includes header yet returns 403 | Stale token, wrong session, or raw/masked handler mismatch | Repository/handler and auth session | Sync session, align request handler, refresh token |
| Token changes after login, AJAX uses old value | Old token cleared after authentication | Network login → GET token → POST | Fetch fresh token after login/logout |
| Browser POST omits `JSESSIONID` | Cookie `SameSite`/`Secure`/Path/Domain or credentials | Request Cookies in Network tab | Fix cookie/credentials configuration intentionally |
| Cross-origin POST never appears | CORS OPTIONS rejected | Network preflight, console | Fix API CORS; keep CSRF |
| POST returns 403 with no CSRF exception | Authorization, method security, WAF, firewall, custom handler | Filter trace / correlation ID | Investigate the actual rejecting layer |
| Passes locally, fails in production | CDN caches HTML, proxy rewrite, session cluster, Secure cookie | Compare origin vs. public path | Fix cache/proxy/session; do not open permissions |
| `with(csrf())` passes, browser POST returns 403 | Test helper bypasses frontend token loading | Browser E2E and GET token flow | Fix how token is loaded and sent |
| Hidden form token changes on reload | Token re-masked per response | Compare repo/session and handler | Do not treat as rotation bug if expected token remains valid |
| Servlet test passes, WebFlux test fails | Wrong repository/API or unsubscribed `Mono<CsrfToken>` | Inspect `CsrfWebFilter` and token `Mono` | Use reactive API and properly subscribe endpoint |
| `/csrf` returns token, but edge caches it | Proxy/CDN caches response containing token | Check `Cache-Control`, `Age`, cache status | `no-store` and disable CDN caching |
| Form login POST returns 403 | Login form lacks token; login page does not expose it | Inspect login HTML and login POST | Include CSRF token in login form |
| Logout POST returns 403 | Logout request lacks token or uses expired token | Logout form/fetch and security chain | Send valid CSRF token; do not switch logout to GET |
| Basic/Bearer API GET 401, POST 403 | Authentication and CSRF may reject at different stages | Entry point, auth scheme, CSRF logs | Investigate both causes separately |

A single symptom can have **multiple simultaneous causes**. For example, POST may lack the CSRF header because frontend code forgot to attach it, while the session cookie is also missing; fixing only one issue may not make POST succeed. Re-test the full flow after every change.

## 21. Step-by-Step Investigation Workflow

~~~mermaid
flowchart TD
    A[POST/PUT/PATCH/DELETE fails] --> B{Did real HTTP request reach API?}
    B -- No --> C[Browser CSP/CORS/mixed content/network]
    B -- Yes --> D{Did Spring CSRF filter process request?}
    D -- No --> E[Security chain, proxy/WAF, firewall, auth, controller]
    D -- Yes --> F{Is expected token present in repository?}
    F -- Unclear/No --> G[Deferred loading, GET token/form, session/cookie repository]
    F -- Yes --> H{Did client send token with right name/location?}
    H -- No --> I[Template hidden input / SPA bootstrap / header]
    H -- Yes --> J{Does token match expected via request handler?}
    J -- No --> K[Session mismatch, masking, rotation, stale cookie]
    J -- Yes --> L[Check authorization/controller and business outcome]
    G --> M[Test GET -> POST in same session]
    I --> M
    K --> M
    M --> N[Browser E2E + regression tests]
~~~

**Practical order of steps:**

1. **Confirm request and status:** did the browser send the real POST? Did a preflight error or CSP block occur beforehand?
2. **Identify the chain:** is Servlet `CsrfFilter` or Reactive `CsrfWebFilter` present in the handling chain?
3. **Identify repository/handler:** session, cookie, or custom? Does the handler use masking while reading raw headers?
4. **Verify token GET:** HTML form, `GET /csrf`, or cookie? Was it actually materialized?
5. **Compare session/cookies:** do the expected token and POST request belong to the same active context?
6. **Check timing:** did the request occur right after login/logout/session rotation?
7. **Run controlled tests:** missing token must be rejected; properly loaded token must succeed.
8. **Preserve protections:** fix token delivery, CORS, cookies, handler, or caching — never disable CSRF globally.

Do not write frontend logic like **"if 403, retry POST indefinitely"**. That can trigger duplicate actions, hide the root cause, and cause unintended side effects. For valid flows hit by stale tokens, you may design **controlled** token refresh and retry once you confirm the request was not processed, favoring idempotent operations or deduplication safeguards. Never blindly auto-retry a payment or order creation simply because of 403.

## 22. Checking HTTP with curl and a Cookie Jar

The commands below target **a lab environment you control** and are not required to be run during STEP 4. Assume the server runs at `http://localhost:8080`, `GET /csrf` returns JSON, and `POST /profile` requires valid authentication.

### Step A — Fetch Token and Save Cookies in the Same Request

~~~bash
curl -i -c cookies.txt -b cookies.txt \
  -H 'Accept: application/json' \
  http://localhost:8080/csrf
~~~

When calling this, securely capture the **header name and token** from the JSON; never paste real values into tickets. `cookies.txt` may hold sensitive cookies, so keep it only in an isolated test folder with restricted permissions and delete it securely when finished.

### Step B — POST Without Token as a Control

~~~bash
curl -i -b cookies.txt \
  -X POST http://localhost:8080/profile \
  -H 'Content-Type: application/json' \
  --data '{"displayName":"Demo"}'
~~~

If the request hits CSRF protection without an exemption, it typically returns 403. However, when the endpoint requires authentication, it may also return 401 or 302 depending on the chain/entry point, so check logs rather than treating status as sole proof.

### Step C — POST with the Token Properly Attached

Example **request format**:

~~~http
POST /profile HTTP/1.1
Host: localhost:8080
Cookie: JSESSIONID=<same-session-cookie>
Content-Type: application/json
X-CSRF-TOKEN: <token-obtained-from-GET-csrf>

{"displayName":"Demo"}
~~~

The values in `<...>` are placeholders and must come from the matching session and server response. `X-CSRF-TOKEN` only matches repositories emitting that header name; `CookieCsrfTokenRepository` may use `X-XSRF-TOKEN`.

If you want to send a real token with `curl` without exposing secrets on the command line, use a config file/secrets manager or an HTTP test tool that keeps secret values protected. Never put live tokens directly into commands recorded in shell history or screenshots.

### Checking When a Token Materializes Without a Cookie

If `GET /csrf` returns a token yet the response contains no session cookie, it may mean:

- The repository is a cookie repo or custom storage, not `HttpSession`.
- The HTTP client already held a session cookie from an earlier request, so the server sent no new `Set-Cookie`.
- The token was not actually materialized despite the expected JSON/serializer path.
- The cookie was stripped by a proxy/container or blocked by the browser.

To find the cause, inspect the **entire request/response pair and repository config**, not merely the presence of `Set-Cookie` on one response.

## 23. Scenario A — Thymeleaf Form Lacks Token Because Template Never Accesses It

**Context:** the app already has Spring Security CSRF enabled; controller:

~~~java
@GetMapping("/profile")
public String profile() {
    return "profile";
}
~~~

The new template only has:

~~~html
<form action="/profile" method="post">
  <input type="text" name="displayName">
  <button type="submit">Save</button>
</form>
~~~

On this render path, without auto-insertion integration, the HTML contains no CSRF input. GET still returns 200 because CSRF protection does not require a token on default GETs; POST fails.

**Investigation steps:**

1. Verify whether the GET HTML response contains a hidden CSRF input.
2. Check whether the template engine is configured for automatic token integration.
3. Inspect POST form data to verify whether the token parameter was sent.
4. Add inputs `th:name="${_csrf.parameterName}"` and `th:value="${_csrf.token}"` where needed; avoid duplicating auto-inserted inputs.
5. Resubmit POST with the same session and confirm the controller runs while authorization remains intact.

**Conclusion:** the failure is not necessarily that the repository cannot generate a token. **The template never requested the token**, leaving the browser with nothing to submit.

## 24. Scenario B — SPA Cookie Exists, Yet POST Still Returns 403

**Context:** an SPA at `https://app.example.com` calls a Spring API on the same origin through a gateway. Backend uses `CookieCsrfTokenRepository.withHttpOnlyFalse()`. JS sees the `XSRF-TOKEN` cookie and sends:

~~~http
X-XSRF-TOKEN: <raw-token-from-cookie>
~~~

Yet POST still returns 403.

**Possibilities to distinguish:**

1. Does the cookie have the right Path/Domain? Did the browser attach the cookie on POST?
2. Was the token materialized after login/logout, or does the cookie hold a stale value?
3. Does the header name match `X-XSRF-TOKEN` expected by the repository?
4. Does the server's `CsrfTokenRequestHandler` expect a **masked token** from a form while JS sends the **raw token**?
5. Do the token GET and POST traverse **the same chain/repository**?
6. Did a proxy strip or rewrite `X-XSRF-TOKEN`?

**Intentional fix:** if using the raw-cookie strategy for an SPA, select an appropriate request handler, ensure token materialization, and refetch the token after auth/logout. If a JSON GET token suffices, consider using `/csrf` and sending the value matching your handler instead of exposing an additional readable cookie.

Do not fix this by accepting arbitrary token values, comparing raw tokens in JavaScript and skipping server validation, or disabling `CsrfFilter`.

## 25. Scenario C — POST Fails Only After Login or When Switching Nodes

**Context:** the login page has a valid token and login succeeds, yet the first request to `/profile` returns 403. Locally on a single node it works, while behind a multi-node load balancer it fails intermittently.

Two groups of causes must be separated:

**Group 1 — Token/session state transition after login**

~~~text
GET /csrf (anonymous/session A) -> token A
POST /login -> authentication success, session/token may be cleared/rotated
POST /profile (frontend uses token A) -> mismatch
~~~

Fix by updating CSRF bootstrap after login and awaiting the new token before sending subsequent requests.

**Group 2 — Session stored/loaded inconsistently across the cluster**

~~~text
GET /csrf hits node 1 -> stores token in node 1's session store
POST /profile hits node 2 -> lacks matching expected token
~~~

In practice, inspect session storage and load balancer routing. If using a shared session store, verify nodes actually read/write the same data; if using session affinity, inspect sticky cookies/routing. Do not treat stickiness as a substitute for secure session design or a guarantee for every failure mode.

**Evidence to collect:** request ID, serving node per request, session state (without logging full IDs unnecessarily), login/logout timestamps, and CSRF exception type. If the expected token does not exist on node 2, granting `ROLE_ADMIN` to the user will not solve the problem.

## 26. Safety Rules and Anti-Patterns to Avoid

| Wrong Fix | Why It Is Risky | Better Alternative |
|---|---|---|
| `http.csrf(csrf -> csrf.disable())` globally to stop 403s | Removes CSRF protection on endpoints using cookies/browser credentials | Fix token materialization/delivery flow |
| `permitAll()` to "skip CSRF" | Authorization and CSRF are two separate mechanisms | Keep `permitAll` only per auth design; send token when required |
| Hard-coding a static token in HTML/config | Predictable token unbound to session/context | Use a repository managed by Spring Security |
| Putting the token in a URL query string | Leaks via browser history, logs, and referrers | Use hidden input or appropriate header |
| Logging full CSRF tokens or session cookies | Exposes secrets and user data | Log state, error type, and correlation ID |
| Allowing every origin to read `GET /csrf` | Can expose CSRF secrets in unsuitable threat models | Restrictive CORS, SOP, proper auth/session |
| Issuing a JS-readable cookie for every app | Increases risk of JavaScript accessing the CSRF secret | Use JSON endpoint/hidden input or cookie policy tailored to need |
| Mixing raw cookies with an incompatible XOR handler | Token is rejected even though submitted | Use a matching request handler |
| Publicly caching HTML/JSON containing tokens | Risks serving wrong-session tokens or leaking content | `no-store` and deliberate CDN/cache rules |
| Moving state changes to GET to avoid CSRF | GET can be triggered by third parties, previews, and prefetching | Use unsafe methods with CSRF protection |
| Retrying POST infinitely on 403 | Can cause duplicate actions, mask errors, and alter business state | Controlled refresh after verifying cause |
| Disabling CORS or adding wildcard origins | Opens unintended cross-origin reads | Configure exact Origin/methods/headers |
| Arbitrarily disabling HttpOnly/SameSite/Secure | Weakens cookie/session protection | Only adjust per reviewed threat model |
| Concluding 403 is always CSRF | Authorization, WAF, CORS, and firewall also return 403 | Locate the actual rejecting filter/exception |

## 27. Comprehensive Practice Lab

**Context:** Build a Spring Boot application with a server-rendered profile page and a same-origin SPA client using session cookies. CSRF protection is enabled and the backend provides `GET /csrf`. The goal is to reproduce and resolve missing-token errors **without disabling the defense layer**.

1. **Servlet baseline:** create `POST /profile` for authenticated users returning 204 on update; configure CSRF with the appropriate default repository.
2. Create a POST template **without a hidden token** and without template processor auto-insertion. GET the page then POST; observe 403 and the CSRF exception.
3. Expose the token properly via Thymeleaf; inspect the final HTML and POST Form Data to confirm the token is present and the controller succeeds.
4. Create Servlet `GET /csrf`. Verify the JSON includes `token`/`headerName` and `Cache-Control: no-store`; confirm GET materializes the deferred token.
5. Write an SPA that calls GET token and then sends POST with the dynamic header name. Try firing POST before bootstrap completes to reproduce the failure.
6. Switch to `CookieCsrfTokenRepository.withHttpOnlyFalse()` in the lab environment; observe whether the `XSRF-TOKEN` cookie is actually emitted.
7. Test raw cookies with an incompatible handler to observe the failure, then apply the reviewed combined-handler/JSON-endpoint strategy. Do not print raw tokens to logs.
8. Test login/logout and check whether the old token stays valid; update the frontend to fetch a new token after session changes.
9. Run MockMvc with `with(csrf())` and `useInvalidToken()` to verify the filter; then write an integration test running `GET token → POST` in the same session to verify the **real flow**.
10. Port the exercise to Reactive/WebFlux: configure `CsrfWebFilter`, `GET /csrf` returning `Mono<CsrfToken>`, and WebTestClient tests with CSRF enabled/disabled on requests.
11. Place the SPA and API on two controlled test origins; test preflight with a custom CSRF header and distinguish CORS errors from CSRF errors.
12. Put a reverse proxy/load balancer in front of the app; verify cookies/sessions and confirm token responses are not cached.
13. Compile a results table listing method, URL, security chain, repository, token location, cookies, exception/status, root cause, and fix.

### Self-Assessment Questions

1. Why can an HTML GET return 200 without a token necessarily having been created in modern Spring Security?
2. How does a deferred CSRF token differ from a generated/stored token and a token rendered to the client?
3. How should a server-rendered form provide the token to the browser?
4. When Thymeleaf automatically inserts a hidden CSRF input, should you manually add an identical second input?
5. What role does `GET /csrf` serve for an SPA, and why should that endpoint avoid public caching?
6. Why does a passing `with(csrf())` test not prove the real frontend called GET to load a token?
7. How do `HttpSessionCsrfTokenRepository` and `CookieCsrfTokenRepository` differ?
8. When might `CookieCsrfTokenRepository.withHttpOnlyFalse()` be considered, and what is the risk?
9. How does a raw token in a cookie differ from a masked token in a form for `XorCsrfTokenRequestAttributeHandler`?
10. Why can two hidden tokens across two responses differ even though the repository's expected token did not change?
11. After login/logout, why must an SPA load a fresh token before sending the next POST?
12. If a token is present in the header yet POST still returns 403, what causes are possible besides a misspelled header name?
13. Does a 403 on CORS preflight prove that the POST request's CSRF filter executed?
14. Why does `permitAll()` not disable CSRF protection?
15. Why must `Mono<CsrfToken>` in WebFlux be consumed to ensure lazy token materialization?
16. When multiple security chains use different repositories, how do you verify that token GET and POST share the same chain/policy?
17. Why might single-node local testing pass while CSRF errors happen intermittently behind a load balancer?
18. What signals allow you to distinguish a CSRF 403, an authorization 403, and a WAF 403?

## 28. Key Takeaways

**A missing CSRF token does not always mean Spring Security failed to know how to create one.** With deferred/lazy loading, the token may **not be materialized** until a template, controller, or SPA endpoint actually reads it. A form omitting the hidden input or an SPA failing to call GET token has nothing to send back on POST. When a token was sent yet still yields 403, check the repository, session/cookies, header name, BREACH masking, request handler, login/logout rotation, and actual security chain.

In **Servlet**, focus on `CsrfFilter`, `CsrfTokenRepository`, `CsrfTokenRequestHandler`, and exposing tokens via Thymeleaf or `GET /csrf`. In **Reactive/WebFlux**, pay attention to `CsrfWebFilter`, `ServerCsrfTokenRepository`, and properly consuming `Mono<CsrfToken>`. Use MockMvc/WebTestClient to verify the filter, then test **GET token → POST in the same session** through a browser and proxy; distinguish CSRF from CORS, CSP, authentication, authorization, the HTTP firewall, and caching. The goal of `SPRING_SECURITY_HTTP_PROTECTION` is fixing the right layer while keeping HTTP and session defenses intact.
