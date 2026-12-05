# Token Mismatch Caused by Session, Cookie, or Value Masking

> **Chapter:** Error Diagnostics  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. Learners configure both Servlet and Reactive stacks, test web attack scenarios, and diagnose security conflicts during deployment.

## 1. Symptom: A CSRF Token Is Present, Yet POST Still Returns 403

A user logs in to `https://app.example.com` and opens the profile edit page. The HTML already contains the hidden input:

~~~html
<input type="hidden" name="_csrf" value="MASKED_TOKEN_FROM_SERVER">
~~~

The browser sends:

~~~http
POST /profile HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=SESSION_B
Content-Type: application/x-www-form-urlencoded

displayName=Alice&_csrf=MASKED_TOKEN_FROM_SERVER
~~~

Result:

~~~http
HTTP/1.1 403 Forbidden
~~~

Unlike the case where **the token was never created or never loaded**, here the frontend **did send a value**, yet Spring Security rejected it. Possible causes include:

- The token was issued when the browser held **session A**, while the state-changing request uses **session B**.
- The session expired, was recreated, or the CSRF token was cleared/refreshed after login/logout.
- The session cookie or CSRF cookie was not sent or read properly due to `Domain`, `Path`, `Secure`, `SameSite`, `HttpOnly`, or `credentials` settings.
- The SPA read the **raw CSRF token** from a cookie, while the backend handler expects a **BREACH-masked token**, or vice versa.
- The token was cached, embedded into a page from another session, or altered by a proxy.
- The token-issuing GET request and the verifying POST traversed **different security chains/repositories**.
- The client sent the right token format under the wrong header/parameter name or sent duplicate values.

Crucially: **"Having a `_csrf` field" does not equal "valid token".** A 403 status can also come from CSRF, authorization, CORS, or a proxy/WAF; always confirm which layer rejected the request before applying a fix.

### Objectives

After this lesson, you will be able to:

1. Describe the relationship between **expected token – submitted token – CSRF request handler**.
2. Diagnose failures caused by session mismatches, cookie scope, login/logout transitions, caching, or raw/masked mismatches.
3. Distinguish tokens masked for BREACH mitigation from tokens stored in the repository.
4. Configure and test CSRF strategies for both **Servlet** and **Reactive/WebFlux**.
5. Reproduce mismatches in MockMvc/WebTestClient and the browser without leaking token values.
6. Apply a minimal fix without disabling CSRF, authentication, CORS, or other HTTP defenses to hide the error.

## 2. Diagnostic Model: Three Pieces of Data Must Share the Same Context

For a protected request, the CSRF filter conceptually needs:

1. **Expected token:** the CSRF value loaded by the repository from the session, cookie, or configured store.
2. **Submitted token:** the value accompanying the request, e.g. in `_csrf`, `X-CSRF-TOKEN`, or `X-XSRF-TOKEN`.
3. **Submitted-token processing rule:** `CsrfTokenRequestHandler` (Servlet) or the corresponding Reactive request handler selects where to read from and decodes masked values.

~~~mermaid
flowchart TD
    A[POST /profile] --> B[Effective security chain]
    B --> C[CSRF filter]
    C --> D[Repository loads expected token]
    C --> E[Request handler reads submitted token]
    E --> F[Decode / process masked or raw value]
    D --> G{Processed value matches expected token?}
    F --> G
    G -- No --> H[CSRF rejects, usually HTTP 403]
    G -- Yes --> I[Proceed to authentication / authorization / controller]
~~~

This diagram is a mental model, not a substitute for exact filter ordering in every version/configuration. CSRF can reject a request before authorization runs, and a proxy/container can reject before Spring Security.

| Concept | Where Does It Live? | What Is It Used For? |
|---|---|---|
| Expected token | `CsrfTokenRepository`/`ServerCsrfTokenRepository` | Reference value for comparison |
| Token rendered in HTML | `_csrf.token` after request handler | Provided to forms; may be a **masked token** |
| Raw cookie token | E.g. `XSRF-TOKEN` | Read by SPA when cookie allows and sent in a header |
| Submitted token | POST parameter or request header | Evidence provided by the client |
| Request handler | Servlet/Reactive CSRF handler | Handles name, location, and raw/masked format |
| Session/cookie context | HTTP cookies, session store, domain/path | Determines which expected token the repository loads |

**The goal is not to compare two raw token strings directly in DevTools.** With masking, the displayed string intentionally differs from the raw value. Instead, verify that the request handler accepts the issued token **within the corresponding session context**.

## 3. Confirm It Is Actually a CSRF Error Before Diagnosing a Mismatch

A POST returning 403 is not enough on its own. Gather these signals:

| Outcome or Signal | Investigation Direction |
|---|---|
| `MissingCsrfTokenException` or logged missing-CSRF error | Expected/submitted token absent per the specific flow |
| `InvalidCsrfTokenException` or matching mismatch message | Token was supplied but not accepted |
| 403 with `AccessDeniedException` from authorization | Role, scope, or method security; not necessarily CSRF |
| `OPTIONS` returns 403 and POST never appears | CORS preflight rejected before the real request |
| Network shows no POST; Console reports `connect-src` | HTML CSP likely blocked the request before sending |
| 401 or 302 to login | Authentication/session invalid or entry point invoked |
| `RequestRejectedException` | HTTP firewall rejected the request before normal authorization |
| No application request log while edge returns 403 | WAF/reverse proxy/CDN may be the rejecting layer |

In Spring Security Servlet, `CsrfFilter` and `CsrfTokenRepository` play the central role. In WebFlux, the counterparts are `CsrfWebFilter`, `ServerCsrfTokenRepository`, and `ServerCsrfTokenRequestHandler` implementations.

**Do not infer a fixed HTTP code from an exception alone.** The final status can be customized by handlers or gateways; the best evidence is the selected security chain, the executed exception/handler, and the actual request–response pair.

## 4. Session A / Session B Mismatch

With `HttpSessionCsrfTokenRepository`, the expected CSRF token is typically bound to the HTTP session.

~~~text
GET /profile
  Cookie: JSESSIONID=A
  => Server supplies CSRF token belonging to session A

User opens another tab, logs in again, session changes

POST /profile
  Cookie: JSESSIONID=B
  _csrf: token taken from session A
  => Server loads expected token for session B
  => Mismatch, usually 403
~~~

If session B does not yet have a new token, the error may be reported as a missing expected token rather than an invalid submitted token; the key fact remains that **the client sent a value belonging to an old context**.

### Situations That Create a New Session

- Session timeout due to inactivity.
- Login applying session fixation protection, rotating the session ID or creating a new session per config.
- Logout invalidates the session, clearing/rotating authentication and CSRF state.
- Browser clears cookies or switches profile/incognito context.
- Session cookie is omitted on POST, causing the server to treat it as a different session.
- Load balancer routes POST to a node without the matching session state.
- A custom authentication/session handler explicitly creates a new session.

**Changing the session ID does not always mean all session attributes are lost.** Depending on the session fixation strategy, session attributes may be preserved or migrated. To confirm a CSRF mismatch, inspect the actual token repository and token lifecycle rather than merely noting a session ID change.

### Safe Evidence to Collect

Record the **presence** of cookies, type of session transition, correlation ID, and GET/POST timestamps; never put full session IDs or CSRF tokens into tickets. If you need to correlate multiple requests in a test environment, use truncated session markers or protected temporary IDs in internal telemetry without exposing secrets.

## 5. Stale Token After Login/Logout: Different from Re-Masked Tokens

Spring Security may clear the old CSRF token upon successful authentication or logout. Meanwhile, the browser may still hold a page, form, or JavaScript variable containing the earlier token.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant S as Spring Security
    B->>S: GET /csrf (initial session)
    S-->>B: token A
    B->>S: POST /login with token A
    S-->>B: Login succeeds; old token may be cleared
    B->>S: POST /profile still using token A
    S-->>B: 403 if token A is no longer valid
    B->>S: GET /csrf after login
    S-->>B: token for new context
    B->>S: POST /profile with new token
    S-->>B: Request proceeds to auth/authorization
~~~

A sound SPA flow:

1. Use the appropriate token to submit the login form/POST login if CSRF protects it.
2. After authentication succeeds and cookies/session stabilize, **fetch a new CSRF token**.
3. Send state-changing requests only after receiving the new token.
4. On logout, reset token state; any subsequent flow must also load a token for the new context.

**Distinction:**

- *Rotating/invalidating the expected token* → the old token can be rejected because the repository changed.
- *Re-masking the token to mitigate BREACH* → the HTML string sent to the browser may change even though the expected token in the repository stayed the same.

Do not conclude "session reset" merely because two hidden inputs have different strings; verify the repository, request handler, and context.

## 6. Which Cookies Exist, and Which Cookies Are Actually Sent?

In a session-based web app, the browser may hold:

~~~http
Cookie: JSESSIONID=SESSION_VALUE; XSRF-TOKEN=RAW_CSRF_VALUE
~~~

The two cookies serve different purposes:

- `JSESSIONID` (or configured session cookie): lets the server restore the authenticated session.
- `XSRF-TOKEN` (if using a cookie repository): stores the CSRF-related value; the SPA may need to copy it into the `X-XSRF-TOKEN` header.

**An XSRF cookie is not automatically a bearer credential**, and merely sending it as a cookie does not satisfy CSRF verification: the server typically requires the **submitted value in a header/parameter** per the request handler.

### Distinguishing Cookie Attributes

| Attribute | Primary Impact | Common Symptom |
|---|---|---|
| `Domain` or host-only cookie | Which hosts receive the cookie | SPA/API on different hostnames lack the same cookie |
| `Path` | Which URLs trigger sending the cookie | GET receives cookie, POST to another path omits it |
| `Secure` | Sends cookie only over secure connections | HTTP lab/proxy scheme mismatch drops the cookie |
| `SameSite=Lax` | Restricts sending cookies in many cross-site contexts | Cross-site fetch/POST omits the cookie |
| `SameSite=Strict` | Stricter restriction in cross-site contexts | Redirects from external sites behave unexpectedly |
| `SameSite=None` | Allows certain cross-site contexts per browser policy | Usually requires `Secure`; still subject to browser policies |
| `HttpOnly` | Blocks JavaScript from reading via `document.cookie` | SPA cannot read raw CSRF cookie |
| `Max-Age`/`Expires` | Cookie lifetime | CSRF cookie remains while session expired, or vice versa |

**Same-site and same-origin are not synonymous.** `https://app.example.com` and `https://api.example.com` are typically **cross-origin** and subject to CORS, even though they may be considered same-site under cookie rules. Domain/Path, CORS, SameSite, Secure, and credentials must all align.

### Is HttpOnly a Bug?

No. With server-rendered forms or a `GET /csrf` endpoint returning JSON tokens, the session cookie—and potentially the CSRF cookie—**does not need to be readable by JavaScript directly**. `HttpOnly` is a valuable defense.

Only when you **deliberately design an SPA to read the raw token from a cookie** does the token cookie need to be JavaScript-readable. For example, `CookieCsrfTokenRepository.withHttpOnlyFalse()` supports that strategy; do not enable it blindly on every application.

## 7. DevTools: GET and POST Must Be Compared in the Same Context

Open browser DevTools → Network and inspect **chronologically**:

| Step | What to Record | Pitfall to Avoid |
|---|---|---|
| Page GET or `GET /csrf` | URL, response, session/cookie scope, token header name, cache | HTTP 200 alone does not prove the token is valid |
| Login/logout (if any) | `Set-Cookie`, redirects, session transition, token refetch | A changed session ID does not prove the token was lost |
| OPTIONS preflight (if cross-origin) | Origin, requested method/headers, CORS status | Preflight 403 is not POST CSRF |
| POST/PATCH/... | Are the right session cookie and token header/parameter present? | Presence of a token does not prove it matches |
| Server logs | CSRF exception, chain, repository/handler | 403 alone does not prove CSRF caused it |

**Never share full tokens or cookies in screenshots/tickets.** For incidents, record presence/absence, header names, cookie attributes, and correlation request IDs; keep secrets inside appropriate secure tooling.

### Sample Comparison Template

~~~text
GET request ID:            req-101
Session cookie present:    yes
Repository:                HttpSessionCsrfTokenRepository
Returned token form:       masked / raw / none
Login or logout occurred:  yes/no
POST request ID:           req-102
Session cookie present:    yes
Submitted token present:   yes
Submitted token location:  _csrf parameter
Handler strategy:          XOR/masked expected
CSRF exception:            InvalidCsrfTokenException
POST status:               403
~~~

This is a diagnostic template, **not real captured log data**. The "Handler strategy" field must be confirmed from runtime configuration rather than guessed from the token string.

## 8. Separating Cookie Errors from Security Chain Errors

Suppose there are two chains:

~~~text
Chain 1: /api/** → CookieCsrfTokenRepository + custom handler
Chain 2: everything else → HttpSessionCsrfTokenRepository + form login
~~~

The SPA executes:

~~~text
GET /csrf          → Chain 2, receives session-backed token
POST /api/profile  → Chain 1, expected token read from cookie
~~~

The GET token and POST's expected token **may not share the same repository or encoding**, leading to 403. Changing user roles cannot fix this.

Check:

1. Which chain do token GET and POST traverse? Are `@Order` and `securityMatcher` right?
2. Which repository and CSRF request handler does each chain use?
3. Does the bootstrap token serve **the right group of endpoints**?
4. Does any `web.ignoring()` rule or proxy route let token GET bypass the Spring Security filter?
5. Is there a difference between the Servlet main app and a WebFlux/management context?

**`permitAll()` does not disable CSRF**: a POST permitted at authorization may still require a CSRF token in that chain. Conversely, if a request bypasses the Spring Security filter chain altogether, that is a security gap to investigate, not a way to fix a token mismatch.

## 9. Raw Token and Masked Token: Two Representations of the Same Secret

In Spring Security Servlet 6.x, the default in many configurations uses `XorCsrfTokenRequestAttributeHandler` to mitigate BREACH risks when writing tokens into compressed responses. The token can be **masked with a fresh random value each time it is exposed**, sending the masked value in HTML.

~~~text
Repository stores raw token R

1st GET /profile:
  _csrf.token is presented as masked value M1(R)

2nd GET /profile:
  _csrf.token is presented as masked value M2(R)

M1(R) ≠ M2(R) can be completely normal.

POST /profile with value M1(R):
  compatible handler unmasks -> R
  compares R against expected token in repository
~~~

**Do not compare `M1` with `R` and declare a token mismatch.** They intentionally have different representations. Only the server-side handler knows how to unmask a masked token and validate it against the expected token.

### Why Does BREACH Matter?

If a static secret appears inside a compressed HTTP response body and an attacker controls part of the input reflected nearby, compression size differences can leak information under certain attack models. Masking the CSRF token per response avoids placing the **exact same static secret** into HTML repeatedly.

This does not replace XSS defenses, CSRF repositories, cookie protections, or response caching controls.

### Byte-Level Illustration Only, Not Implementation Code

~~~text
Raw token:      R
Random mask:    K1
Masked token:   encode(K1 || XOR(K1, R))

Next request:
Random mask:    K2
Masked token:   encode(K2 || XOR(K2, R))
~~~

This sketch only explains "a different representation each time"; never reimplement XOR/Base64 logic on the frontend. Exact structure/encoding depends on the handler and framework version. The client must send back **the exact value issued by the server** without decoding, stripping, hashing, or generating masked tokens itself.

## 10. Signs of a Raw-Cookie vs. XOR Request Handler Mismatch

Suppose you intentionally use a cookie repository for an SPA:

~~~java
CookieCsrfTokenRepository repository =
    CookieCsrfTokenRepository.withHttpOnlyFalse();
~~~

The browser holds the `XSRF-TOKEN` cookie, JavaScript reads the raw value, and sends:

~~~http
POST /api/profile HTTP/1.1
Cookie: JSESSIONID=...; XSRF-TOKEN=RAW_COOKIE_VALUE
X-XSRF-TOKEN: RAW_COOKIE_VALUE
~~~

If the server uses a handler that **unmasks** the received value while the browser sends the **raw token** in the header, the handler may fail to decode it and CSRF validation fails even though the raw cookie token matches what the repository expects.

### Distinguishing This from a Lost Session

| Observation | Primary Suspect |
|---|---|
| Cookies/session are valid and stable; raw header is present yet POST returns 403 | Incompatible raw/masked handler |
 Cookies/session change between GET and POST | Session/rotation/cookie scope |
 HTML hidden token succeeds on POST, while SPA raw header fails | Difference in how handler processes form parameters vs. headers |
 `GET /csrf` returns no value | Token not materialized or wrong chain |
 POST succeeds via JSON endpoint returning masked token, fails when reading raw cookie | Mixed token strategies |

**Never solve this by configuring the server to accept arbitrary values regardless of the expected token.** Pick one clear contract: forms use masked values, SPAs use raw cookies with a matching handler, or SPAs use the token issued by a bootstrap endpoint and handled accordingly.

## 11. Choosing a CSRF Strategy by Application Type

| Architecture | Token Source for Client | Recommended Handling | Pitfalls to Test |
|---|---|---|---|
| Spring MVC + Thymeleaf form | Hidden input from `_csrf` | Spring request handler for form values | Form missing injected input; cached form |
| Same-origin SPA + session | `GET /csrf` returning token/headerName | Send back exact issued token per backend contract | Login rotation; requests firing before bootstrap |
| SPA reading CSRF cookie | Readable `XSRF-TOKEN` cookie | Raw header and compatible request handler | Cookie not issued yet; XOR handler expecting masked token |
| Cross-origin SPA and API | Bootstrap endpoint with controlled CORS credentials | Cookie scope/Origin/CSRF handler designed together | Preflight, SameSite, credentials, third-party-cookie restrictions |
| Stateless Bearer-only Servlet API, no ambient browser credentials | May follow a different threat model | Analyze whether CSRF is needed on specific routes | Assuming every JSON API is exempt from CSRF |
| Server-rendered WebFlux | Token from WebFlux exchange/view | Corresponding reactive handler and session repository | Unconsumed Mono, changing web session |

An application may support multiple frontend styles, but **do not let chains use different token strategies without an explicit contract for each endpoint group**.

### One Golden Rule

If an endpoint **issued a masked token** to the client, send back **that exact string** per the expected handler mechanism. If the frontend reads a **raw token from a cookie**, the backend must support reading raw headers. Never guess based on token length or Base64 characters.

## 12. Servlet: Session Repository and Masked Forms

A Spring MVC application with server-rendered forms can use default CSRF protection and focus on exposing the token properly in templates:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SessionFormSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers("/login", "/css/**").permitAll()
            .requestMatchers("/profile/**").authenticated()
            .anyRequest().authenticated()
        );
        http.formLogin(Customizer.withDefaults());
        http.csrf(Customizer.withDefaults());
        return http.build();
    }
}
~~~

In a Thymeleaf template, when inserting the token explicitly:

~~~html
<form th:action="@{/profile}" method="post">
  <input type="text" name="displayName">
  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">
  <button type="submit">Save</button>
</form>
~~~

Spring MVC/Thymeleaf integration can auto-inject the token for POST forms via form-processing integration. **Inspect the final HTML to avoid inserting two inputs with the same name.** If forms are rendered statically on a CDN or by an SPA framework, the MVC `_csrf` request attribute will not exist automatically in that HTML.

### What Proves a Session Mismatch Error?

A solid experiment has at least two control checks:

1. Obtain form token A and POST using **that same session A** → accepted by the CSRF filter, then subject to auth/authorization/controller.
2. Obtain form token A and POST using **session B which holds token B** → rejected by the CSRF filter.

Merely swapping hidden input A for B within the same session without verifying the expected token does not explain session transitions.

## 13. Servlet: Bootstrap Endpoint Returning a Token the Handler Accepts

One approach for SPAs is a `GET /csrf` endpoint that proactively exposes the token to the browser:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import java.util.Map;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CsrfBootstrapController {

    @GetMapping("/csrf")
    ResponseEntity<Map<String, String>> bootstrap(HttpServletRequest request) {
        CsrfToken token = (CsrfToken) request.getAttribute("_csrf");
        if (token == null) {
            throw new IllegalStateException(
                "No CSRF request attribute; check security chain"
            );
        }

        // getToken() resolves the deferred token if needed.
        Map<String, String> body = Map.of(
            "headerName", token.getHeaderName(),
            "parameterName", token.getParameterName(),
            "token", token.getToken()
        );
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(body);
    }
}
~~~

Conditions for this example:

- `GET /csrf` passes through a **CSRF-enabled chain**, with the request attribute name matching the handler.
- If the handler exposes a **masked token**, the JSON contains that masked form and the client must send it back as the server expects.
- If using a session repository, token GET and POST must keep the **same active session**.
- Never publicly cache responses carrying CSRF tokens; never place tokens in URL queries, logs, or analytics.
- CORS for this endpoint must restrict origins; never let arbitrary third-party sites read tokens while cookie credentials are sent.

Example chain restriction configuration:

~~~java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/csrf").permitAll()
    .requestMatchers("/profile/**").authenticated()
    .anyRequest().authenticated()
);
~~~

`permitAll()` only governs authorization; it **does not bypass the CSRF filter**. It may make sense if the SPA needs a token before logging in, but it must be evaluated alongside session and CORS behavior rather than copied blindly to applications with different security flows.

## 14. SPA Using GET /csrf: Do Not Convert Tokens Between Raw and Masked Manually

JavaScript example for a same-origin SPA and API:

~~~javascript
let csrfState = null;

async function refreshCsrf() {
  const response = await fetch("/csrf", {
    method: "GET",
    credentials: "same-origin",
    cache: "no-store"
  });
  if (!response.ok) {
    throw new Error("CSRF bootstrap failed: " + response.status);
  }
  const body = await response.json();
  if (!body.token || !body.headerName) {
    throw new Error("CSRF bootstrap is missing fields");
  }
  csrfState = body;
  return csrfState;
}

async function saveProfile(displayName) {
  const csrf = csrfState ?? await refreshCsrf();

  const response = await fetch("/profile", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      [csrf.headerName]: csrf.token
    },
    body: JSON.stringify({displayName})
  });

  if (!response.ok) {
    throw new Error("Profile update failed: " + response.status);
  }
  return response;
}

async function onLoginSucceeded() {
  // Do not reuse a token issued before authentication changed state.
  csrfState = null;
  await refreshCsrf();
}
~~~

This JavaScript illustrates the token flow, not complete login orchestration, business error handling, or retry logic. It assumes the API handles JSON and the POST route exists. **If the session expires or the user logs out in another tab**, the cached token still goes stale; the application must design appropriate re-authentication/refresh handling.

Do not build a loop saying **"on every 403, automatically retry POST forever"**. A 403 may come from missing permissions or CSRF; for non-idempotent actions such as payments or orders, uncontrolled retries can cause serious side effects. Confirm the cause, perform controlled refresh, and retry only when request safety is clear.

## 15. Servlet: CSRF Cookie for SPA and Raw/Masked Handler

If you deliberately design an SPA to read the `XSRF-TOKEN` cookie and send the raw value in `X-XSRF-TOKEN`, the backend must guarantee two things:

1. The CSRF cookie is materialized when needed (the deferred token is not skipped).
2. Raw values in headers are processed **differently** by the request handler from masked tokens used by HTML forms.

### Example Combined Handler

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

    private final CsrfTokenRequestHandler plain =
        new CsrfTokenRequestAttributeHandler();

    private final CsrfTokenRequestHandler xor =
        new XorCsrfTokenRequestAttributeHandler();

    @Override
    public void handle(HttpServletRequest request,
                       HttpServletResponse response,
                       Supplier<CsrfToken> csrfToken) {
        // Forms still receive masked tokens to mitigate BREACH risk.
        xor.handle(request, response, csrfToken);

        // With a cookie repo, eagerly materialize the token to issue it to the SPA.
        csrfToken.get();
    }

    @Override
    public String resolveCsrfTokenValue(
            HttpServletRequest request, CsrfToken csrfToken) {
        String header = request.getHeader(csrfToken.getHeaderName());
        return StringUtils.hasText(header)
            ? plain.resolveCsrfTokenValue(request, csrfToken)
            : xor.resolveCsrfTokenValue(request, csrfToken);
    }
}
~~~

Configuration inside the selected Servlet chain:

~~~java
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

http.csrf(csrf -> csrf
    .csrfTokenRepository(CookieCsrfTokenRepository.withHttpOnlyFalse())
    .csrfTokenRequestHandler(new SpaCsrfTokenRequestHandler())
);
~~~

On the frontend, JavaScript can read the raw CSRF cookie **if the cookie permits**, and send that value in the header defined by the repository. Cookie parsing must respect exact names, URL decoding, and cookie scope; do not rely on a naive regex assuming only one cookie instance exists across all paths.

**Limitations of this example:**

- Intended for Spring Security Servlet versions with compatible handler APIs (verify against your active version).
- Do not pair it with another handler that exposes a totally different token format without aligning the contract.
- It may load tokens on more GET requests than the default deferred design; this is an intentional trade-off.
- A JS-readable cookie is only for SPA architectures needing JavaScript cookie access; traditional session forms do not need it.
- Tokens/cookies may be cleared after login/logout and need re-materialization; test that flow explicitly.
- If both header and form parameter are sent together, this handler prefers the header per the code; avoid conflicting token sources in the same request.

**Do not apply this handler mechanically to stateless Bearer-only APIs.** Match it to your threat model, repository, and authentication path.

## 16. Reactive/WebFlux: Similar Causes, Different API from Servlet

In WebFlux, Spring Security uses:

- `CsrfWebFilter` instead of Servlet's `CsrfFilter`.
- `ServerCsrfTokenRepository` instead of Servlet's `CsrfTokenRepository`.
- `WebSessionServerCsrfTokenRepository` or `CookieServerCsrfTokenRepository` for the corresponding storage model.
- `ServerCsrfTokenRequestHandler` for exposing, reading, and resolving submitted tokens reactively.
- `Mono<CsrfToken>`/`ServerWebExchange` instead of `HttpServletRequest` and Servlet request attributes.

**Do not use `HttpSessionCsrfTokenRepository` in WebFlux** and do not use `CookieServerCsrfTokenRepository` in a Servlet chain. The security meaning of 403 is similar, but filter placement, session management, and token materialization differ.

### 16.1. Example WebFlux Security Chain

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class ReactiveSessionSecurity {

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
        http.authorizeExchange(exchanges -> exchanges
            .pathMatchers("/login", "/csrf").permitAll()
            .pathMatchers("/profile/**").authenticated()
            .anyExchange().authenticated()
        );

        http.formLogin(Customizer.withDefaults());
        http.csrf(Customizer.withDefaults());
        return http.build();
    }
}
~~~

This illustrates an application with session/form login. If WebFlux is purely a stateless API or has multiple `SecurityWebFilterChain` beans, define policies matching your actual routes and stack.

### 16.2. Endpoint Returning a Materialized Token in Reactive

WebFlux may place a `Mono<CsrfToken>` in exchange attributes keyed by `CsrfToken.class.getName()`. The endpoint must **return or consume the publisher** for the token to resolve:

~~~java
import java.util.Map;
import org.springframework.http.CacheControl;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
public class ReactiveCsrfBootstrap {

    @GetMapping("/csrf")
    public Mono<Map<String, String>> csrf(ServerWebExchange exchange) {
        exchange.getResponse().getHeaders()
            .setCacheControl(CacheControl.noStore());

        Mono<CsrfToken> mono =
            exchange.getAttribute(CsrfToken.class.getName());
        if (mono == null) {
            return Mono.error(new IllegalStateException(
                "No CSRF token publisher: check security chain"
            ));
        }

        return mono.map(token -> Map.of(
            "headerName", token.getHeaderName(),
            "parameterName", token.getParameterName(),
            "token", token.getToken()
        ));
    }
}
~~~

This example assumes a Spring Security WebFlux version providing the attribute as shown. `mono.map(...)` resolves the token when the response subscribes; merely assigning the publisher to an unused variable leaves lazy materialization unexecuted. **Never call `block()` on a Reactive request thread** to force token resolution.

With a default masking handler, the `token` field in JSON may be masked; the client sends back that exact value per backend behavior. Do not rely on Servlet APIs to unmask inside WebFlux.

### 16.3. Reactive Cookie Repository

~~~java
import org.springframework.security.web.server.csrf.CookieServerCsrfTokenRepository;

http.csrf(csrf -> csrf.csrfTokenRepository(
    CookieServerCsrfTokenRepository.withHttpOnlyFalse()
));
~~~

**Switching the repository alone does not prove the SPA works.** Verify that tokens materialize, cookies have proper scope, headers sent by the frontend match, and your version's `ServerCsrfTokenRequestHandler` handles raw/masked values properly. If the frontend uses a different token strategy, update the full contract rather than tweaking a single config line.

### 16.4. WebFlux WebSession Differs from Servlet HttpSession

Reactive uses `WebSession`. When debugging multi-node errors, inspect WebFlux session storage/configuration or Spring Session Reactive if used. An intact session cookie in the browser does not guarantee the backend node restored the expected token data.

## 17. Cookie Scope, CORS, and Proxies: Three Things Easily Confused

Assume the frontend is at `https://app.example.com` and the API is at `https://api.example.com`. This is **cross-origin**, even if same-site under cookie rules. A fetch call:

~~~javascript
await fetch("https://api.example.com/profile", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-TOKEN": csrfToken
  },
  body: JSON.stringify({displayName: "Alice"})
});
~~~

For this flow to work, check **all of the following simultaneously**:

1. Do session cookie scope and attributes allow sending to the API hostname?
2. Does the API permit the exact Origin, method, and CSRF header in CORS config?
3. Does OPTIONS preflight succeed so the browser sends the real POST?
4. Does the backend return `Access-Control-Allow-Credentials: true` when using credentials with an allowed origin?
5. Does the CSRF repository read the expected token from **the right context**?
6. Does the frontend-sent token header use the right name and raw/masked format?

**Never use `Access-Control-Allow-Origin: *` for credentialed requests.** At the same time, properly configured CORS **does not automatically ensure** valid CSRF tokens; it governs a separate browser policy layer.

### Distinguishing Preflight 403 from POST CSRF 403

~~~http
OPTIONS /profile HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

If OPTIONS is rejected:

~~~text
Browser never sends the subsequent POST
=> POST's CSRF filter never checked the token
~~~

If OPTIONS succeeds yet POST returns 403:

~~~text
Browser sends the actual POST
=> inspect CSRF exception, session, handler, authorization...
~~~

Do not alter the CSRF handler to fix a preflight that POST CSRF never processed.

## 18. Proxies, TLS Termination, and Altered Session Cookies

Internal application address:

~~~text
http://spring-service:8080
~~~

Browser visits:

~~~text
https://app.example.com
~~~

The reverse proxy terminates TLS and can affect related headers:

- `Set-Cookie` and response cookie attributes.
- `Host`, `Forwarded`, `X-Forwarded-Proto`/`X-Forwarded-Host` across trust boundaries.
- Path prefixes (e.g. public `/gateway/profile` vs. internal `/profile`).
- Routing token GET and POST to different services/clusters.
- Caching HTML/JSON/tokens and rewrite rules.

If the server emits cookies with a `Path`, `Domain`, or `Secure` attribute mismatched to the public origin, the browser may **omit the cookie**, leading to a different expected token. Do not fix this by disabling `Secure` or setting an overly broad `Domain`.

### Inspect at Two Checkpoints

| Checkpoint | Questions |
|---|---|
| Spring origin | Which repository/handler ran? Are session and token present? |
| Response through proxy | Was `Set-Cookie` modified or stripped? Are Path/Domain/Secure correct? |
| Browser cookie store | Under what scope was the cookie stored? Was it blocked? |
| Final POST | Which cookies were sent, and did the CSRF header survive intact? |
| Application logs | Which node handled it, which chain was picked, what exception occurred? |

**Never trust arbitrary client-sent forwarded headers by default.** Configure forwarded-header support only for trusted proxies to avoid introducing Host/header spoofing vulnerabilities while fixing cookies.

## 19. Load Balancers and Session Storage: "Only Happens Sometimes" Errors

Consider this topology:

~~~mermaid
flowchart LR
    B[Browser] --> LB[Load balancer]
    LB --> N1[Spring node 1]
    LB --> N2[Spring node 2]
    N1 --> S[(Shared session store?)]
    N2 --> S
~~~

If node 1 stores the expected token in a local session while POST hits node 2 without restoring that session/token:

~~~text
GET /csrf -> node 1
  Session A holds expected token R

POST /profile -> node 2
  Cannot find session A / expected token R
  => usually rejected by CSRF validation
~~~

Possibilities:

- The app has not configured shared sessions in a multi-node deployment.
- Session affinity/sticky routing is not working as expected.
- Nodes use differing cookie paths or session identifiers.
- Session serializers/schemas or TTLs differ across nodes.
- User logs in on node 1, then POST lands on node 2 lacking authentication state.

### Simply "Enabling Sticky Sessions" Is Not Enough

Session affinity can be part of an operational setup, but it does not replace proper session storage design, failover, logout handling, and session security. In multi-node setups, clarify requirements: shared session store, protected affinity with failover, or another architecture. Measure the **same GET token → POST flow** across multiple nodes.

If both authentication and CSRF fail to restore, the request may return 401/302 instead of 403; status is a clue, not a full description of cluster faults.

## 20. Caching and HTML Fragments: Wrong-Session Token Despite Valid Cookie

Another serious hazard: a reverse proxy or CDN caches HTML containing a token:

~~~text
User A's GET /profile:
  HTML contains hidden _csrf for session A
  CDN caches the body

User B's GET /profile:
  CDN serves cached HTML
  Browser B holds session B
  POST submits A's _csrf
  => 403 or unintended behavior
~~~

This is not merely a functional bug. If the response contains personal data, shared caching can cause **data leakage**.

Personalized HTML or JSON CSRF bootstrap endpoints normally require appropriate cache headers, such as:

~~~http
Cache-Control: no-store
~~~

And actual CDN/proxy configuration ensuring those responses are never cached. `Cache-Control` only works when caches obey or match it; test **cache hit and cache miss** behavior rather than trusting one header line.

### ETag/304 and Stale Pages

A conditional GET may return `304 Not Modified`; the browser/cache may reuse an older HTML body alongside updated HTTP caching metadata. If the token/session changed while an old HTML body is reused, the hidden token becomes stale. Do not diagnose solely from an empty-bodied 304 response: determine **which HTML was actually submitted**.

### SPA State Cache Is Also a Cache

Even when CDNs do not cache, the frontend may store a token in a module singleton, state store, or long-lived tab. After login/logout/session expiry, that CSRF state goes stale. Implement deliberate token refresh rather than fixing only HTTP caching.

## 21. MockMvc: Verify the Filter First, Then Verify the Exact Session

In Servlet, `spring-security-test` provides `csrf()` to test the verification path:

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

// Authorized user without token: CSRF rejects.
mockMvc.perform(post("/profile")
        .with(user("alice").roles("USER"))
        .contentType("application/json")
        .content("{\"displayName\":\"Alice\"}"))
    .andExpect(status().isForbidden());

// Test helper adds a valid token per test config.
mockMvc.perform(post("/profile")
        .with(user("alice").roles("USER"))
        .with(csrf())
        .contentType("application/json")
        .content("{\"displayName\":\"Alice\"}"))
    .andExpect(status().isNoContent());

// Helper generates an invalid token to test the rejection path.
mockMvc.perform(post("/profile")
        .with(user("alice").roles("USER"))
        .with(csrf().useInvalidToken())
        .contentType("application/json")
        .content("{\"displayName\":\"Alice\"}"))
    .andExpect(status().isForbidden());
~~~

Example assumptions:

- MockMvc has Spring Security filters integrated.
- Endpoint `POST /profile` exists and allows `ROLE_USER`.
- When reaching the controller, it returns HTTP 204; adjust expectations if your controller returns another status.
- The chain enforces CSRF rather than intentionally excluding CSRF for an API chain.

**A passing `with(csrf())` test does not prove the real frontend retrieves tokens or preserves the right session cookie.** It tests the filter mechanism in a test harness, not bootstrap flows, HTML masking, CORS, or proxies.

### Simple Lab Controller Fixture

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ProfileLabController {

    record ProfileUpdate(String displayName) {}

    @PostMapping("/profile")
    ResponseEntity<Void> update(@RequestBody ProfileUpdate body) {
        // Demo does not perform real data persistence.
        return ResponseEntity.noContent().build();
    }
}
~~~

In a real application, the controller must also enforce per-resource permissions and validate input; CSRF is only one browser-request defense layer.

## 22. MockMvc: Proving Token A from Session A Fails with Session B

This is the most important test for "token present, wrong session". Using the `GET /csrf` endpoint from section 13, a session-based repository, `ObjectMapper`, and Spring Security Test:

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MvcResult;

import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

ObjectMapper objectMapper = new ObjectMapper();

// GET A: materialize CSRF token belonging to session A.
MvcResult bootstrapA = mockMvc.perform(get("/csrf"))
    .andExpect(status().isOk())
    .andReturn();

JsonNode jsonA = objectMapper.readTree(
    bootstrapA.getResponse().getContentAsString()
);
String tokenA = jsonA.path("token").asText();
String headerNameA = jsonA.path("headerName").asText();
MockHttpSession sessionA =
    (MockHttpSession) bootstrapA.getRequest().getSession(false);
assertNotNull(sessionA);

// GET B in a fresh request without A's cookie:
// creates a different token belonging to session B.
MvcResult bootstrapB = mockMvc.perform(get("/csrf"))
    .andExpect(status().isOk())
    .andReturn();

JsonNode jsonB = objectMapper.readTree(
    bootstrapB.getResponse().getContentAsString()
);
String tokenB = jsonB.path("token").asText();
String headerNameB = jsonB.path("headerName").asText();
MockHttpSession sessionB =
    (MockHttpSession) bootstrapB.getRequest().getSession(false);
assertNotNull(sessionB);

// Token A + session A: CSRF validation must accept.
mockMvc.perform(post("/profile")
        .session(sessionA)
        .with(user("alice").roles("USER"))
        .header(headerNameA, tokenA)
        .contentType("application/json")
        .content("{\"displayName\":\"Alice\"}"))
    .andExpect(status().isNoContent());

// Token A + session B: must be rejected.
mockMvc.perform(post("/profile")
        .session(sessionB)
        .with(user("alice").roles("USER"))
        .header(headerNameB, tokenA)
        .contentType("application/json")
        .content("{\"displayName\":\"Alice\"}"))
    .andExpect(status().isForbidden());

// Token B + session B: valid control check.
mockMvc.perform(post("/profile")
        .session(sessionB)
        .with(user("alice").roles("USER"))
        .header(headerNameB, tokenB)
        .contentType("application/json")
        .content("{\"displayName\":\"Alice\"}"))
    .andExpect(status().isNoContent());
~~~

This sample snippet is meant to be **placed inside a test method that already has `MockMvc mockMvc`** and matching controller/config, not compiled as a standalone class. It assumes `HttpSessionCsrfTokenRepository` and a handler accepting the value from the JSON endpoint as-is. With a cookie repository or custom handler, adjust cookie propagation and token comparison accordingly.

### Conclusions You Can Draw

If A+A and B+B succeed while A+B is rejected, the system properly binds expected CSRF tokens to sessions as designed. When similar errors happen in production, find **why the browser submitted token A with session B**.

If A+B unexpectedly succeeds, recheck the test fixture, actual repository, CSRF matcher, security chain, and whether `POST /profile` is actually protected by the CSRF filter. Do not conclude "the framework accepts cross-session tokens" from a context-free assertion.

### Note on Masked Tokens

Two independent GETs may return different token strings **due to masking** even within the same underlying session. The test above separates sessions A and B, so masking still matters. To verify **masking separately**, perform two GETs **in the same session** and confirm the handler accepts both tokens rather than expecting identical strings.

## 23. WebTestClient: Testing Reactive CSRF and Limits of Mock Helpers

In Reactive/WebFlux, basic tests:

~~~java
import org.springframework.http.MediaType;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.csrf;

// CSRF enabled; POST without token.
webTestClient.mutateWith(mockUser("alice").roles("USER"))
    .post()
    .uri("/profile")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue("{\"displayName\":\"Alice\"}")
    .exchange()
    .expectStatus().isForbidden();

// Valid mock CSRF token lets request pass CSRF filter.
webTestClient.mutateWith(mockUser("alice").roles("USER"))
    .mutateWith(csrf())
    .post()
    .uri("/profile")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue("{\"displayName\":\"Alice\"}")
    .exchange()
    .expectStatus().isNoContent();
~~~

The test assumes WebTestClient has Spring Security integrated and the controller returns 204. Setting `Content-Type: application/json` prevents binding failures or 415 Unsupported Media Type on the record-based JSON controller after passing CSRF.

### Testing That the Bootstrap Endpoint Actually Materializes Mono

~~~java
import static org.hamcrest.Matchers.not;
import static org.hamcrest.Matchers.emptyOrNullString;

webTestClient.get()
    .uri("/csrf")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueMatches(
        "Cache-Control", ".*no-store.*"
    )
    .expectBody()
    .jsonPath("$.token").value(not(emptyOrNullString()))
    .jsonPath("$.headerName").exists();
~~~

This test verifies that the WebFlux endpoint from section 16 returns a token without caching, but **does not test whether cookies/sessions travel through the browser and proxy as in production**.

When you need to prove token A/B differ across sessions, use an HTTP integration test with a cookie jar or Playwright with two isolated browser contexts; the mock `csrf()` helper does not exercise real token-loading flows.

## 24. Playwright: Two Browser Contexts to Reproduce a Mismatched Session

Playwright can create **two independent browser contexts**, each with its own cookie jar. A lab test can compare:

~~~text
Context A:
  GET /csrf -> token A, session A
  POST /csrf-lab/submit with token A -> 204

Context B:
  GET /csrf -> token B, session B
  POST /csrf-lab/submit with token A -> 403
  POST /csrf-lab/submit with token B -> 204
~~~

To build a fixture focused purely on CSRF, `/csrf-lab/submit` can be `permitAll()` at authorization **while still passing through the CSRF filter** and returning 204 when valid. That keeps login logic from confounding the result.

Playwright JavaScript example assuming the lab backend provides `GET /csrf` and `POST /csrf-lab/submit`:

~~~javascript
import { test, expect } from "@playwright/test";

test("token from another session is rejected", async ({ browser }) => {
  const contextA = await browser.newContext();
  const contextB = await browser.newContext();

  try {
    const pageA = await contextA.newPage();
    const pageB = await contextB.newPage();
    const base = "http://localhost:8080";

    // Establish a same-origin document so fetch shares the cookie jar.
    await pageA.goto(base + "/csrf-lab");
    await pageB.goto(base + "/csrf-lab");

    async function load(page) {
      return page.evaluate(async () => {
        const response = await fetch("/csrf", {
          credentials: "same-origin",
          cache: "no-store"
        });
        if (!response.ok) throw new Error("Failed to load CSRF");
        return response.json();
      });
    }

    async function submit(page, tokenInfo) {
      return page.evaluate(async csrf => {
        const response = await fetch("/csrf-lab/submit", {
          method: "POST",
          credentials: "same-origin",
          headers: {
            "Content-Type": "application/json",
            [csrf.headerName]: csrf.token
          },
          body: JSON.stringify({value: "demo"})
        });
        return response.status;
      }, tokenInfo);
    }

    const tokenA = await load(pageA);
    const tokenB = await load(pageB);

    expect(await submit(pageA, tokenA)).toBe(204);
    expect(await submit(pageB, tokenA)).toBe(403);
    expect(await submit(pageB, tokenB)).toBe(204);
  } finally {
    await contextA.close();
    await contextB.close();
  }
});
~~~

**Conditions for this example:** `/csrf-lab` exists in the demo app; `/csrf` allows fetching the token and materializes the repository; `/csrf-lab/submit` is permitted by authorization, CSRF remains active, and the controller returns 204. Without those fixtures, the test cannot run verbatim.

Testing with two contexts verifies session isolation and basic browser cookie behavior. To diagnose a **raw/masked cookie handler**, add variants sending the raw cookie alongside variants sending the JSON token, comparing responses/exceptions to separate formatting bugs from session bugs.

## 25. Testing with curl Without Putting Secrets in Shell History

The following commands illustrate two authorized HTTP checks on a test machine:

~~~bash
# GET bootstrap and save cookies.
curl -i -c cookies-A.txt -b cookies-A.txt \
  -H 'Accept: application/json' \
  http://localhost:8080/csrf

# POST without token as a negative control.
curl -i -b cookies-A.txt \
  -H 'Content-Type: application/json' \
  --data '{"displayName":"Demo"}' \
  http://localhost:8080/profile
~~~

In applications requiring login, the POST above may also be rejected by authentication; establish a valid test session or use a CSRF-only fixture. Never paste token values or cookies into tickets, terminal transcripts, or public chats.

To submit a real token in HTTP tests, use a tool supporting **secret variables** or a protected temporary config file, populating the exact `headerName` returned by bootstrap; avoid putting raw CSRF tokens and session cookies directly on the command line. Cookie jars `cookies-A.txt` and `cookies-B.txt` also contain sensitive data: restrict permissions, never commit them, and delete them securely after testing.

### How to Create the Session B Test

1. Create a fresh cookie jar; do not reuse jar A.
2. Call GET token using jar B so session B's expected token materializes.
3. Submit token A together with jar B in your controlled lab environment.
4. Check backend status and exception, then submit token B with jar B as a control.

If both tokens succeed or both fail, inspect the chain, repository, auth, token format, and session cookies before drawing conclusions.

## 26. Diagnostic Logging Without Leaking Tokens

In dev/staging environments, enable selective logging when needed:

~~~properties
logging.level.org.springframework.security=DEBUG
logging.level.org.springframework.security.web.csrf=DEBUG
logging.level.org.springframework.security.web.server.csrf=DEBUG
~~~

In production, avoid broad or long-lived TRACE/DEBUG logging. Security logs can generate high volume; apply access controls, retention limits, and sensitive-data redaction.

What to capture:

| Diagnostic Field | Example Safe Interpretation |
|---|---|
| Request ID/trace ID | Correlates token GET → login → POST |
| Security chain | Session chain, API chain, or reactive chain |
| Repository type | HttpSession, Cookie, WebSession, or custom |
| Token expected present | true/false (never print the value) |
| Submitted token present | true/false |
| Submitted location | header `X-CSRF-TOKEN` or form parameter |
| Token format path | masked form, raw cookie header, JSON bootstrap |
| Session continuity | same/different context safely verified |
| Cookie present/scope | Whether cookie was sent; Path, Domain, Secure, SameSite |
| Authentication transition | login/logout/session recreation happened between requests |
| CSRF error class | Missing/Invalid or framework-specific message |
| Response source | Spring, reverse proxy/WAF, browser preflight |

**Never log:** raw/masked CSRF tokens, session cookies, JWTs, passwords, Authorization headers, or bodies containing private data. For correlation, prefer request IDs and status flags; even hashes/fingerprints of tokens can be sensitive and risk increasing linkability, requiring security review before use.

### Handler Errors Do Not Prove Missing Roles

If logs show `InvalidCsrfTokenException`, granting `ROLE_ADMIN` to the user will not fix the token. If CSRF validation passes and is followed by `AuthorizationDeniedException`/`AccessDeniedException`, then investigate permissions. Identify **which filter rejected first** and fix that exact layer.

## 27. Quick Diagnostic Matrix: Which Clues Point to Which Bug?

| Symptom | Hypothesis to Test | Counter-Evidence & Remediation Direction |
|---|---|---|
| GET token succeeds, POST with token returns 403 after login | Old token cleared/rotated | Re-fetch token after authentication; test in the new session |
| POST fails only after session timeout | Expired session or invalid cookie | Check timeout and refetch flow after re-authentication |
| Fails only on SPA using cookie token; HTML form still works | Raw cookie header vs. XOR-masked handler | Compare request handler handling of headers vs. parameters |
| Two GETs in the same session show different hidden tokens | Masking changes representation | Test both values with the right handler; do not compare strings directly |
| POST lacks `JSESSIONID` while carrying `X-CSRF-TOKEN` | Session mismatch | Check Domain/Path/SameSite/Secure and fetch credentials |
| POST carries cookie, but backend cannot find session | Session storage, cluster, TTL | Inspect nodes and session store; do not look only at the cookie |
| Token GET and POST route through different chains | Incompatible repositories/handlers | Log first-match security chain for both routes |
| CSRF header never reaches backend | Proxy/gateway stripped it or client omitted it | Compare browser Network vs. upstream logs |
| OPTIONS returns 403, no POST sent | CORS preflight | Check Origin/allowed methods/headers; do not edit CSRF |
| Console mentions CSP `connect-src`, no API request | Browser CSP blocked it | Fix CSP on HTML for legitimate origins |
| `XSRF-TOKEN` cookie appears, JS cannot read it | `HttpOnly` or different origin/path | Align strategy; do not disable `HttpOnly` arbitrarily |
| Local HTTP works, HTTPS behind proxy fails | Cookie Secure/forwarded host or gateway rules | Compare origin vs. public responses/cookies |
| Only some users see the error | Edge cache, canary variant, node routing | Compare cache hit/miss, nodes, and policy versions |
| Browser POST 403, `with(csrf())` passes | Broken frontend token loading/session flow | Test real GET token → POST with cookies |
| 403 on admin endpoint while CSRF token is valid | Authorization or method security | Check actual authorities after CSRF validation |
| 400 with `RequestRejectedException` | HTTP firewall rejects the URL shape | Fix URL/request normalization; do not alter tokens |
| 403 shows WAF page, no app log | Edge rejected before Spring | Check WAF rules/traces; do not loosen CSRF repo |
| Token response can be publicly cached | Session leakage or stale session token | Block caching of sensitive responses; assess data impact |

**No single clue proves the entire cause.** Build control tests: same token + right session, wrong-session token, raw cookie vs. masked form, same-origin vs. cross-origin; always verify **which filter actually returned the error**.

## 28. Scenario A — Two Tabs and Session Changed After Re-Login

**Symptom:** Tab 1 opens the profile form. Tab 2 logs out and then logs back in. Returning to Tab 1 and clicking **Save** yields 403 even though the hidden input still contains a token.

~~~text
Tab 1: GET /profile → token A, session A
Tab 2: POST /logout → session/token A cleared
Tab 2: POST /login → session/token B active
Tab 1: POST /profile with token A and cookie B → 403
~~~

**How to verify:**

1. Observe the active session cookie and login/logout timestamps across both tabs.
2. Confirm Tab 1 still holds the hidden token from the older response.
3. Reproduce by fetching a fresh token after login; if the new POST succeeds, you have evidence of a stale token.
4. Confirm the handler and chain stayed unchanged to avoid mistaking it for changed permissions.

**How to fix:** after an authentication transition, refresh the form/token before allowing submission. For apps with long-lived tabs, consider UX prompting that the session changed and reloading data; never blindly auto-resubmit state-changing actions indefinitely.

If the session ID changed yet the token remains valid per the repository, keep investigating other causes instead of jumping to conclusions.

## 29. Scenario B — Thymeleaf Form Succeeds, SPA Cookie Header Returns 403

**Symptom:** on the same Servlet backend, server-rendered form POST succeeds while a `fetch` request from the SPA sending `X-XSRF-TOKEN` from the cookie gets 403.

**Analyzing the difference:**

| SSR Form | SPA Cookie |
|---|---|
| Token exposed via `_csrf.token` | Raw token from `document.cookie` |
| By default may be a masked value | May be the raw repository value |
| Submitted via `_csrf` parameter | Submitted via `X-XSRF-TOKEN` header |
| XOR handler can unmask form values | Must have a handler branch accepting raw headers |

**Test steps:**

1. Confirm both requests use the same authentication session and expected repository.
2. Verify the frontend sends the right header name and raw cookie value (without logging values).
3. Inspect the Spring Security request handler; is it configured only to unmask tokens?
4. Try a `GET /csrf` returning a request-handler-prepared token and send back that exact value.
5. If choosing the raw-cookie strategy, configure the handler to match the contract; re-test both **HTML forms** and the **SPA**.

**Do not** weaken the app to `'unsafe-inline'` CSP, disable CORS, or remove CSRF. Those changes do not fix mismatched token representations.

## 30. Scenario C — Frontend and API on Different Origins, Cookie Not Sent

**Symptom:** SPA at `https://app.example.com` calls `https://api.example.com`. Token GET sometimes succeeds, while POST returns 403 or JavaScript sees only a CORS error.

**Proper investigation order:**

1. On token GET: did the browser send cookie credentials to the API? Did the API allow reading the token under SOP/CORS?
2. On POST: did the browser send the real request, or was OPTIONS preflight rejected?
3. If POST was sent, was the session cookie actually attached? Are `Domain`/`Path`/`SameSite`/`Secure` right?
4. Which repository does the backend use? Are the token header name and raw/masked format right?
5. Do reverse proxy rules alter cookies/paths or strip custom headers?

**Fix the right layer:** if preflight fails, fix CORS; if cookies are missing, fix cookie scope/credentials by design; if tokens mismatch, fix repository/handler/session continuity. Never allow all origins to read tokens and never use wildcard CORS for credentialed requests.

## 31. Scenario D — One Node Succeeds, the Other Node Returns 403

**Symptom:** in single-instance staging, CSRF POST always succeeds. Behind a multi-instance load balancer, POST fails intermittently.

Compare:

~~~text
GET /csrf:     request req-1001 -> node A, session storage SA
POST /profile: request req-1002 -> node B, session storage SB

If node B lacks the expected token for the same session,
the submitted token may be evaluated as missing or mismatched.
~~~

**Checks:**

- Do all nodes share the same session store or a properly designed session affinity strategy?
- Are there CSRF token or session state serialization/deserialization errors?
- Do session TTL, cookie name, Path, or storage keys differ across nodes?
- Do all instances run the same Spring Security version/config/repository?
- Does a CDN cache bootstrap responses containing tokens from another node?

**Fix direction:** synchronize session infrastructure, protect sensitive responses from caching, and deploy consistently; never loosen permissions or disable CSRF to work around a state-distribution bug.

## 32. Handling 403 on the Frontend Without Weakening Security

When receiving 403, the frontend should distinguish **re-authentication needed**, **insufficient permissions**, **stale CSRF token**, and **other blocked requests**. You cannot infer this accurately from a generic HTTP status unless the backend provides an appropriate error contract.

An API can return a structured error body such as:

~~~json
{
  "type": "https://app.example.com/problems/csrf-validation",
  "title": "Request rejected",
  "status": 403,
  "requestId": "req-example"
}
~~~

This is only a **format example**, not a default Spring Security endpoint or contract. Never expose expected tokens, detailed session diagnostics, or sensitive policies in error response bodies.

### Appropriate UX Workflow

1. If the session expired, prompt the user to authenticate again.
2. If a stale token was identified, fetch a new token via the reviewed flow.
3. For forms holding unsaved user input, preserve input safely client-side so the user can confirm resubmission once the session is valid.
4. For non-idempotent or high-impact actions, never auto-retry solely on 403; consider idempotency keys and business state checks.
5. If it is missing permissions, display an access-denied message rather than **repeatedly refreshing the CSRF token**.

For critical systems, the backend should log categorized rejection reasons for operations while returning safe messages to clients. **Do not turn every 403 into "CSRF expired"**: that hides authorization bugs and infrastructure faults.

## 33. Ready-to-Use Investigation Workflow

~~~mermaid
flowchart TD
    A[POST fails] --> B{Did real POST reach Spring?}
    B -- No --> C[CORS preflight / CSP / proxy / network]
    B -- Yes --> D{Did CSRF filter reject?}
    D -- No --> E[Authentication / authorization / firewall / app]
    D -- Yes --> F{Is submitted token present?}
    F -- No --> G[Form, SPA bootstrap, header name]
    F -- Yes --> H{Does repository have expected token?}
    H -- No --> I[Session, cookie, timeout, login/logout, lazy]
    H -- Yes --> J{Did handler accept token format?}
    J -- No --> K[Raw/masked, XOR handler, header/parameter]
    J -- Yes --> L{Do session/token contexts still match?}
    L -- No --> M[Cookie scope, cache, cluster, stale token]
    L -- Yes --> N[Check custom validation/repository and logs]
    G --> O[GET token -> POST same session, control check]
    I --> O
    K --> O
    M --> O
    N --> O
    O --> P[Browser E2E + integration tests + regression]
~~~

**Practical steps:**

1. Capture HTTP method, route, timestamp, request ID, and status; **redact secrets**.
2. Confirm the browser actually sent POST without being blocked beforehand by CORS/CSP.
3. Confirm the right Servlet/Reactive security chain and CSRF filter/repository.
4. Check whether the submitted token **is present, where it sits**, and how the handler treats raw/masked values.
5. Check whether the expected token belongs to the POST's exact session/cookie.
6. Look for login/logout/session timeout, stale tabs, caching, or clustering between GET and POST.
7. Run control tests A+A, A+B, B+B, plus masked-form/raw-SPA variants.
8. Fix only the identified layer; re-run authorization, CSRF, CORS, and browser tests.

## 34. Comprehensive Practice Lab

**Context:** Build a demo Spring Boot app with `GET /csrf`, a `/profile` form page, and an SPA calling `POST /profile` using session cookies. The goal is not "make POST succeed at any cost", but to prove **when the server accepts a token and when it must rightly reject it**.

1. **Servlet baseline:** configure Spring Security, keep CSRF enabled, and add routes for GET token and POST profile returning 204 when allowed.
2. GET a CSRF token in session A; send POST in that same session A with the received token. Verify valid behavior.
3. Create an independent session B and materialize token B; send POST with **token A and session B**. Verify it is rejected.
4. Send POST with token B/session B as a control. Compare results and log the reason.
5. Refresh the HTML form twice in the same session; observe that masked tokens can differ while both remain valid under the handler.
6. Have the SPA read raw `XSRF-TOKEN` and send `X-XSRF-TOKEN` to a backend using the XOR handler. Classify the error, then apply the appropriate raw-header contract.
7. Perform login/logout and submit a request using the pre-transition token. Observe stale-token rejection and refresh after login/logout.
8. Experiment with cookie `Path`/`Domain` or `SameSite` in controlled lab contexts. Use DevTools to prove whether the browser sends the cookie.
9. Test a cross-origin SPA/API setup, observe OPTIONS preflight, and distinguish CORS 403 from POST CSRF 403.
10. Create two browser contexts in Playwright to test session isolation without using real production data/tokens.
11. Run MockMvc with `csrf()` and test `GET token → POST` without the helper; compare the evidence each provides.
12. Port to WebFlux: use `CsrfWebFilter`, `Mono<CsrfToken>`, and WebTestClient; compare `WebSession`/cookie errors.
13. Place a reverse proxy or two test nodes in front of the app; verify cookie attributes, caching, and session persistence.
14. Build a results table containing: request, chain, repository, token presentation, cookie/session continuity, handler, exception, HTTP status, root cause, and fix.

### Self-Assessment Questions

1. When the server sees a token in POST yet still returns 403, what possibilities should you separate first?
2. How do expected token, submitted token, and request handler play distinct roles?
3. Why does a differing hidden token across two HTML responses not necessarily indicate token rotation?
4. How does BREACH masking affect how the frontend should submit tokens?
5. Why can a raw cookie token be rejected by a handler expecting a masked token?
6. How does `HttpSessionCsrfTokenRepository` differ from `CookieCsrfTokenRepository` regarding the expected token?
7. Why does a cookie existing in browser storage not prove it was sent to the API route?
8. How can `SameSite`, `Secure`, `Domain`, and `Path` cause POST to land in a different session?
9. After login/logout, why might an SPA need to re-bootstrap its CSRF token?
10. If the session ID changes yet the CSRF token remains valid, which assumption would be wrong?
11. Does a 403 on CORS preflight prove that POST was rejected by `CsrfFilter`?
12. If the HTTP status is 400 or 302 instead of 403, which layers might have rejected the request before CSRF?
13. Does `permitAll()` skip CSRF? If not, what should you test?
14. When token GET and POST enter two different security chains, what failure can occur?
15. Why does a passing `with(csrf())` test not prove an SPA holds a token for the right session?
16. What does using two separate browser contexts in Playwright help prove?
17. In WebFlux, why must you not use `HttpSessionCsrfTokenRepository`?
18. What misunderstanding about lazy loading can arise from an unconsumed `Mono<CsrfToken>`?
19. When production fails intermittently across multiple nodes, what logs/evidence should you collect without leaking secrets?
20. Why must JSON/HTML responses containing CSRF tokens never be publicly cached?
21. Why should you never automatically retry a payment POST solely because it returned 403?
22. When should you fix CORS, when should you fix the CSRF handler, and when should you fix session/cookies?

## 35. Key Takeaways

**A CSRF token present in a request can still be invalid.** Inspect all three elements: the **expected token** loaded by the repository for the active session/cookie, the **submitted token** sent by the browser via header/parameter, and whether the **request handler** understands the raw/masked format. In Spring Security Servlet 6.x, form tokens may be XOR-masked to mitigate BREACH; an HTML string changing across GETs does not mean the expected token rotated. For SPAs reading the raw `XSRF-TOKEN` cookie, a compatible handler is required to process raw headers.

Session timeouts, login/logout, cookie `Domain`/`Path`/`SameSite`/`Secure`, reverse proxies, clustering, and caching can all cause **token A to be submitted with session B**. In Servlet, inspect `CsrfFilter`, `CsrfTokenRepository`, `CsrfTokenRequestHandler`, and `SecurityFilterChain`; in Reactive/WebFlux, use `CsrfWebFilter`, `ServerCsrfTokenRepository`, `ServerWebExchange`, and `SecurityWebFilterChain`. Use MockMvc/WebTestClient to verify filters, then validate `GET token → POST` in the same session through a real browser and the public path. Never disable CSRF, CORS, the HTTP firewall, or session protection to mask a mismatch in `SPRING_SECURITY_HTTP_PROTECTION`.
