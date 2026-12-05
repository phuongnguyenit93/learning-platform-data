# Deferred Tokens and the XOR Mechanism in Modern Releases

## 1. Why Do CSRF Tokens Suddenly “Disappear” or “Change” After Upgrading Spring Security?

In the **SPRING_SECURITY_HTTP_PROTECTION** module, learners implement HTTP and browser defenses such as **CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection**, across both **Servlet** and **Reactive/WebFlux**. The topic **“Deferred Tokens and the XOR Mechanism in Modern Releases”** in the **Upgrades and Compatibility** chapter focuses on two key aspects when migrating from Spring Security 5.x to 6.x and newer lines:

- **Deferred CSRF token loading:** loads or generates the CSRF token only when actually needed, rather than touching the repository/session on every request by default.
- **XOR/BREACH protection:** when exposing the CSRF token to HTML/views, the handler produces a representation masked with fresh randomness instead of echoing the same raw token string repeatedly.

These two mechanisms are **independent**: deferred governs **when** the token is loaded; XOR governs **how** the token is presented and resolved.

For example, the platform `https://learn.example.com` has:
1. `GET /account/edit`: Thymeleaf renders a form `POST /account/email` using a session cookie.
2. `GET /app`: a JavaScript SPA frontend reads the `XSRF-TOKEN` cookie and sends the `X-XSRF-TOKEN` header on updates.
3. `GET /api/public/catalog`: a public endpoint that does not need to read a CSRF token.
4. `POST /login` and `POST /logout`: mutate authentication state and token lifecycle.
5. `/api/bearer/**`: a bearer-only API with its own threat model that does not automatically share CSRF policy with web sessions.

After upgrading, common symptoms appear:
- The initial SPA GET does not emit the token cookie → the first POST returns `403`.
- The hidden `_csrf` input differs across two reloads even though the session did not change.
- The raw `XSRF-TOKEN` cookie matches the header sent by the SPA, yet the request still gets `403`.
- Successful login clears the old CSRF cookie; the SPA keeps sending the stale token.
- The team “fixes” it with `csrf.disable()` and accidentally strips CSRF protection from session-backed APIs.

**Goal:** understand the token lifecycle and pick the exact raw/masked protocol rather than treating every `403` as a reason to drop CSRF.

### Learning Outcomes

Learners will be able to:
- Distinguish the repository, deferred loading, request handler, and CSRF filter.
- Accurately describe raw tokens vs. XOR-generated masked tokens.
- Compare defaults across 5.8, 6.x, and convenience APIs available in certain 7.x releases.
- Configure traditional Servlet forms and cookie-based SPAs with token refresh after login/logout.
- Configure and test WebFlux with `CsrfWebFilter` and `Mono<CsrfToken>`.
- Design tests protecting unsafe methods, token representation, deferred behavior, and authorization.

## 2. Threat Model: Why Do Sessions Need CSRF Tokens?

A forged request can be dispatched from an external website while the victim's browser is logged in and **automatically attaches session cookies**. If a state-changing endpoint checks only the session without verifying valid client intent, an attacker can cause the server to update profiles, change emails, or execute unwanted commands.

The **synchronizer token pattern**:
1. The server generates an unpredictable token tied to the session/repository context.
2. Legitimate pages obtain the token under same-origin permissions and policy.
3. For **unsafe** requests such as POST/PUT/PATCH/DELETE, the client explicitly sends the token via header or parameter.
4. The server resolves the client-submitted token, compares it with the repository's expected token, and rejects missing or mismatched tokens.

| Protection layer | Responsibility | Does it replace CSRF? |
| --- | --- | --- |
| Authentication | Who sent the request? | No: an attacker's page can cause the victim's browser to send cookies automatically. |
| Authorization | What is the user allowed to do to the object/tenant? | No: the victim may have permission without intending the action. |
| CSRF token | Is there proof the request originated from a legitimate client? | This is the primary mechanism to test. |
| SameSite cookie | Restricts certain cross-site cookie deliveries | Supplementary defense; same-site differs from same-origin. |
| CORS | Which origins may read responses from JS? | No: failing to read the response still allows side effects. |
| CSP/XSS defense | Restricts untrusted scripts | No: same-origin XSS can read JS-accessible tokens. |
| COOP/COEP/CORP | Window relationships and resource isolation | Not directly related to CSRF validation. |

An API returning JSON or serving an SPA is **not automatically stateless**. If the browser automatically sends session cookies, mutations must still be protected per threat model.

## 3. Servlet Components: Repository, Deferred Token, Handler, and Filter

A Spring Security Servlet request involves the following components:

| Component | Role |
| --- | --- |
| `CsrfFilter` | Coordinates CSRF processing inside the security filter chain. |
| `CsrfTokenRepository` | Generates, stores, and loads the expected/raw token. |
| `HttpSessionCsrfTokenRepository` | Common default Servlet repository storing the token in the session. |
| `CookieCsrfTokenRepository` | Repository that can store the raw token in a cookie, typically named `XSRF-TOKEN`. |
| `DeferredCsrfToken` | Lazy reference to the token from the repository; does not force loading on creation. |
| `CsrfTokenRequestHandler` | Exposes the token as a request attribute and resolves client-supplied tokens. |
| `XorCsrfTokenRequestAttributeHandler` | Masks the token when exposing it; decodes masked values when resolving. |
| `CsrfTokenRequestAttributeHandler` | Plain mechanism (no XOR masking) for request attribute exposure/resolution. |
| `AccessDeniedHandler` | Handles rejection when a token is missing/invalid or access is denied. |

### Overall Flow

```mermaid
flowchart TD
  A["HTTP request"] --> B["CsrfFilter creates DeferredCsrfToken"]
  B --> C["RequestHandler receives Supplier<CsrfToken>"]
  C --> D{"Unsafe method?"}
  D -- "No" --> E{"Does view/endpoint read token?"}
  E -- "No" --> F["Can continue without loading token"]
  E -- "Yes" --> G["Load/generate expected raw token"]
  D -- "Yes" --> G
  G --> H{"Unsafe?"}
  H -- "No" --> I["Expose raw or masked per handler"]
  H -- "Yes" --> J["Resolve client-sent header/parameter"]
  J --> K["Decode XOR if masked protocol"]
  K --> L{"Equals expected raw?"}
  L -- "Yes" --> M["Proceed to authorization/handler"]
  L -- "No" --> N["AccessDenied / CSRF 403 per policy"]
```

**Tokens can still be loaded on GET** if a controller or view renders them. Deferred only means loading is postponed until needed, not “only loaded on POST”.

## 4. Raw Token, Masked Token, and Token Rotation Are Three Different Things

The **raw token** is the value the repository validates against. The **masked token** is the randomized representation the XOR handler generates for presentation; **rotation** is invalidating or replacing the raw token (for example, around authentication/logout).

```text
Session and repository hold raw token R.

GET /account/edit #1:
  random mask M1 → masked token V1

GET /account/edit #2:
  random mask M2 → masked token V2

V1 != V2 (when using XOR)
decode(V1) = decode(V2) = R

Login/logout:
  repo clears R → token R is no longer valid
  when client reloads → new raw token R2
```

Thus:
- **Two different hidden values do not prove the raw token changed.**
- **Two identical hidden values do not automatically prove CSRF is disabled**, because a plain handler may be configured.
- **A new token after login/logout** is repository lifecycle management, not merely “XOR adding randomness”.

Never compare a raw cookie value directly against a masked hidden token; decoding must go through the handler.

## 5. Deferred Loading: Benefits and the Cost of Forcing Token Loads

In modern setups, Spring Security defers accessing the repository until the token is required. With `HttpSessionCsrfTokenRepository`, this avoids loading or creating sessions needlessly on GET requests that do not render a token.

| Request | Must the token be loaded? | Reason |
| --- | --- | --- |
| GET `/api/public/catalog` | No, if the handler never touches the token | No mutation or form. |
| GET `/assets/public/app.js` | No, if it passes through the chain without touching the token | Static resources do not inherently need CSRF. |
| GET `/account/edit` | Yes, when the view renders hidden `_csrf` | Must output a token for future POSTs. |
| GET `/csrf` | Yes, if the endpoint returns the token | Client explicitly bootstraps the token. |
| POST `/account/email` | Yes | Must validate the client token. |
| POST `/logout` | Yes, when CSRF is enabled on logout | Requires a token and may clear the token after logout. |

**Do not assume deferred loading guarantees a request creates no session.** Authentication, saved requests, controllers, and other filters may touch the session independently of CSRF.

### Two-Axis Independent Model

| Loading | Representation | Outcome |
| --- | --- | --- |
| Eager + plain | Raw | Familiar from legacy code, but lacks XOR/BREACH protection. |
| Deferred + plain | Raw when needed | Lazy optimization, yet still exposes raw token in responses if views use it. |
| Eager + XOR | Masked | Views safer against compression side channels; may load repository on every GET. |
| Deferred + XOR | Masked when needed | Modern Servlet default direction; cookie SPAs must match the protocol. |

Do not fix a missing SPA cookie by disabling deferred loading app-wide when an explicit bootstrap endpoint can be used.

## 6. XOR and BREACH: What Does It Protect Against, and What Doesn't It?

A **BREACH** attack can exploit compressed response size differences in contexts where an attacker influences data near a repeated secret. If the server repeatedly reflects a **fixed raw CSRF token** inside compressed HTML, response lengths can facilitate a side channel.

`XorCsrfTokenRequestAttributeHandler` mixes fresh randomness every time the token is exposed; the same expected raw token yields different masked representations, reducing the risk of guessing the token via a compression oracle.

Conceptual illustration (not an exact wire/byte specification):

```text
R = raw token
M = random mask
V = encode(M || (M XOR R))

V1 != V2 for M1 != M2
decode(V) = R
```

**XOR masking is not encryption or an HMAC protecting the token.** It produces a representation that the request handler can decode. CSRF defense still requires an unpredictable raw token, sound session/repository binding, server validation, and same-origin boundaries.

### Limitations You Must Understand

- Does not stop **XSS**. If unauthorized script runs in the origin, it can read hidden inputs, meta tags, or non-`HttpOnly` `XSRF-TOKEN` cookies.
- Does not replace HTTPS/HSTS, CSP, output encoding, or authentication/authorization.
- Does not rotate the raw token on every GET; the mask changes, while the raw token may stay the same.
- Does not prevent CSRF tokens from entering logs; instrumentation must redact them.
- Does not fix CORS, `SameSite` cookies, or popup/iframe policies.

## 7. Version History 5.x → 6.x → 7.x: Which Milestones Matter?

| Line | Deferred token | Handler/XOR | What to do |
| --- | --- | --- | --- |
| Older Spring Security 5.x | Many apps expect early token loading | Familiar plain handler/token flow | Capture a pre-migration baseline. |
| **5.8** | Transition mechanisms and APIs available | XOR handlers introduced; 5.8 Reactive default is `ServerCsrfTokenRequestAttributeHandler` | Opt in and test on staging. |
| **6.0/6.x** | **Deferred loading is default** per Servlet docs | `XorCsrfTokenRequestAttributeHandler` in Servlet and `XorServerCsrfTokenRequestAttributeHandler` in WebFlux are defaults | Test masked forms, SPA raw cookies, and post-login/logout refresh. |
| **7.x** | Continues lazy token lifecycle | Configure per current version's API | Javadoc notes `csrf.spa()` since **7.0**; 7.1 docs illustrate it, but check exact dependencies. |

**Do not treat the table as a guarantee that every patch release behaves identically.** Lock exact Spring Security/Boot/Framework versions, consult version-matched migration guides/Javadocs, and measure real HTTP behavior. A 7.1 code sample may fail to compile on 6.5.

### Servlet and WebFlux Do Not Share Classes

Servlet uses `Supplier<CsrfToken>`, `HttpServletRequest`, and `CsrfTokenRequestHandler`. WebFlux uses `Mono<CsrfToken>`, `ServerWebExchange`, and `ServerCsrfTokenRequestHandler`. They share principles, not runtime types.

## 8. Server-Rendered Forms: Masked Parameter, Not Raw Cookie

With Spring MVC/Thymeleaf/JSP, views can read the token exposed on the `_csrf` request attribute. The XOR handler produces a masked presentation value; the browser submits that value back via the request parameter.

```html
<form action="/account/email" method="post">
  <input type="email" name="email">
  <input type="hidden" name="_csrf"
         value="MASKED_TOKEN_FROM_SERVER">
  <button type="submit">Save</button>
</form>
```

`MASKED_TOKEN_FROM_SERVER` is a placeholder—never hard-code it. With Thymeleaf, the framework's `RequestDataValueProcessor` integration can inject the token automatically; if writing a hidden input manually:

```html
<form th:action="@{/account/email}" method="post">
  <input type="email" name="email">
  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">
  <button type="submit">Save</button>
</form>
```

**Do not emit duplicate `_csrf` fields** if the template engine already adds one. Inspect the rendered HTML.

### Why Does a Masked Form POST Work?

1. GET renders `_csrf.token` → the token is loaded (if deferred).
2. The XOR handler generates a random mask; the form outputs the masked token.
3. The browser submits the masked token in the `_csrf` parameter.
4. `CsrfTokenRequestHandler` decodes it back into the raw token.
5. `CsrfFilter` compares it against the repository's expected raw token before allowing business logic to run.

If a form holds tokens across multiple tabs before login/logout, old tokens may become invalid after lifecycle changes; the app should surface clear prompts or refresh tokens cleanly.

## 9. Cookie-Based SPAs: Why Can a Raw Cookie Clash with XOR?

An SPA reads the `XSRF-TOKEN` cookie and explicitly sends a header:

```http
POST /account/email HTTP/1.1
Cookie: JSESSIONID=<session>; XSRF-TOKEN=<raw>
X-XSRF-TOKEN: <raw>
Content-Type: application/json

{"email":"user@example.test"}
```

The `<raw>` strings are placeholders only.

- `CookieCsrfTokenRepository` stores the **raw token** in the cookie.
- `XorCsrfTokenRequestAttributeHandler` by default expects to resolve a masked token from the parameter/header.
- If the SPA submits the raw cookie value as if it were masked, resolution can fail → `403`.

### Contract to Choose

| Client | Token received | Submission protocol | Matching resolver |
| --- | --- | --- | --- |
| Server-rendered form | Masked token from view | `_csrf` form parameter | XOR. |
| Server-rendered meta tag using XOR | Masked token | Header configured to accept masked values | XOR. |
| SPA reading raw `XSRF-TOKEN` cookie | Raw token | `X-XSRF-TOKEN` | Plain request handler **for the raw header branch**. |
| SPA calling an endpoint returning masked token | Masked token | Header/parameter per masked contract | XOR. |

**Never mix raw and masked values on the same header without an explicit contract.** If the app adopts “header means raw”, endpoints returning masked tokens must use a different protocol or a clearly defined conditional resolver.

## 10. Plain Servlet Forms: Keep Defaults Unless Customization Is Needed

Component-based Servlet example for an app using session form login:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
public class FormSecurityConfig {

    @Bean
    SecurityFilterChain web(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/assets/public/**")
                    .permitAll()
                .anyRequest().authenticated())
            .formLogin(form -> form.permitAll())
            .build();
    }
}
```

When CSRF is not overridden, Spring Security 6.x defaults include CSRF protection on unsafe methods, deferred loading, and the XOR request handler. This sample does not define a user store or object/tenant authorization; Spring Security's `formLogin` is an authentication mechanism, not a substitute for business authorization.

**Never add `csrf.disable()` just to stop form POST errors.**

## 11. Mixed Servlet SPAs: Custom Handler Distinguishing Raw Headers and Masked Forms

In 6.x versions providing `CsrfTokenRequestHandler` and these implementations, a common strategy is:

- **Expose in views** using `XorCsrfTokenRequestAttributeHandler`.
- **If the request carries a token header from a raw SPA cookie**, resolve it with the plain `CsrfTokenRequestAttributeHandler`.
- **If the request carries a masked form parameter**, resolve it with XOR.
- **Force token loading** inside the handler so `XSRF-TOKEN` is emitted when needed (trading off some deferred-loading savings).

```java
import java.util.function.Supplier;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;
import org.springframework.security.web.csrf.CsrfTokenRequestHandler;
import org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler;
import org.springframework.util.StringUtils;

public final class SpaCsrfTokenRequestHandler
        implements CsrfTokenRequestHandler {

    private final CsrfTokenRequestHandler plain =
        new CsrfTokenRequestAttributeHandler();

    private final CsrfTokenRequestHandler xor =
        new XorCsrfTokenRequestAttributeHandler();

    @Override
    public void handle(
            HttpServletRequest request,
            HttpServletResponse response,
            Supplier<CsrfToken> deferredToken) {

        xor.handle(request, response, deferredToken);
        deferredToken.get(); // Eagerly load for cookie-based SPA.
    }

    @Override
    public String resolveCsrfTokenValue(
            HttpServletRequest request,
            CsrfToken expectedToken) {

        String submitted =
            request.getHeader(expectedToken.getHeaderName());

        CsrfTokenRequestHandler chosen =
            StringUtils.hasText(submitted) ? plain : xor;

        return chosen.resolveCsrfTokenValue(
            request, expectedToken);
    }
}
```

### Explaining the Design Choice

- This preserves **XOR masking for forms**.
- Raw `X-XSRF-TOKEN` cookie values submitted by the SPA are handled by the plain resolver.
- Branch selection checks whether **the header has text**; the app must establish that headers carry raw tokens while form parameters carry masked tokens.
- `deferredToken.get()` runs on requests entering the handler/chain, **forfeiting full lazy-loading benefits**. If the app serves many GETs that do not need tokens, consider a bootstrap endpoint instead.
- Do not assume a client sending a masked header works with this handler; it gets routed to the **plain** resolver.

### Cookie Repository Configuration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

@Configuration
@EnableWebSecurity
public class SpaSecurityConfig {

    @Bean
    SecurityFilterChain web(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/app", "/assets/public/**")
                    .permitAll()
                .anyRequest().authenticated())
            .csrf(csrf -> csrf
                .csrfTokenRepository(
                    CookieCsrfTokenRepository.withHttpOnlyFalse())
                .csrfTokenRequestHandler(
                    new SpaCsrfTokenRequestHandler()))
            .formLogin(form -> form.permitAll())
            .build();
    }
}
```

**Use `withHttpOnlyFalse()` only if the frontend genuinely must read the CSRF cookie.** It makes the CSRF cookie readable by JavaScript; the session cookie must still maintain its own protective attributes. Sections 10 and 11 show **two alternatives**—never register duplicate fallback chains.

## 12. SPA DSL in Supported Releases: `csrf.spa()`

Spring Security Javadoc documents the dedicated SPA API `csrf.spa()` starting in **7.0**, and **7.1.x** documentation illustrates its usage:

```java
@Bean
SecurityFilterChain web(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .csrf(csrf -> csrf.spa())
        .build();
}
```

**Use this only when your target version's Javadoc/dependencies provide `spa()`.** Avoid copying this method from 7.1 into a 6.x or unsupported codebase. While this API expresses SPA intent, cookie attributes, token lifecycle policy, and external security settings must still be tested in practice.

| Context | Choice |
| --- | --- |
| Pure server-rendered forms | Default XOR, masked form token. |
| Raw-cookie SPA in 6.x | Custom mixed raw-header/XOR-form handler per contract. |
| SPA in versions with `csrf.spa()` | Use the official API if it meets requirements; avoid stacking arbitrary custom handlers. |
| SPA wanting to preserve lazy benefits | Explicit token bootstrap endpoint loaded only when needed. |
| Separate bearer-only API | Evaluate CSRF via threat model; never let `csrf.disable` leak onto session web routes. |

## 13. Opting Out of Deferred Loading Does Not Mean Disabling XOR

In Servlet, Spring Security documentation shows how to force the token to load on every request:

```java
XorCsrfTokenRequestAttributeHandler handler =
    new XorCsrfTokenRequestAttributeHandler();

handler.setCsrfRequestAttributeName(null);

http.csrf(csrf -> csrf
    .csrfTokenRequestHandler(handler));
```

This is an excerpt inside an `HttpSecurity` builder; import the appropriate classes.

`setCsrfRequestAttributeName(null)` forces the handler to access the token to resolve the attribute name, causing **eager loading**. However, it still uses the **Xor** handler, so masking remains active.

**Trade-off:** increases repository/session loads per request and resource usage. Before enabling it site-wide, check whether calling `/csrf` or a dedicated bootstrap route suffices.

Conversely, switching to the plain handler:

```java
http.csrf(csrf -> csrf
    .csrfTokenRequestHandler(
        new CsrfTokenRequestAttributeHandler()));
```

**opts out of XOR/BREACH masking**, not automatically out of deferred loading. Do this only after a risk review, never as a reflex to silence every `403`.

## 14. On-Demand Token Bootstrap Endpoint

To preserve deferred loading on tokenless GET requests, an explicit GET endpoint can expose the token when the SPA initializes or after login/logout.

### Illustrative Servlet Controller

```java
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CsrfBootstrapController {

    @GetMapping("/csrf")
    public CsrfToken csrf(CsrfToken token) {
        return token;
    }
}
```

When called through the proper Spring Security chain, the `CsrfToken` parameter triggers loading the deferred token; the returned value must be interpreted according to the configured handler (**raw or masked**).

**Mandatory companion rules:**
- `Cache-Control: no-store` on the response and no caching at CDN/proxy.
- Never grant wildcard CORS allowing foreign sites to read the token; keep same-origin unless under a controlled partner contract.
- If tokens are needed before login, add `requestMatchers(HttpMethod.GET, "/csrf").permitAll()` in the **right chain**.
- After login/logout, the SPA must re-bootstrap instead of reusing old tokens.
- The response must carry only necessary token metadata—never session IDs, passwords, or OAuth codes.
- Never log token values in apps, gateways, or test traces.

### Masked Endpoint Protocol

An SPA can submit the endpoint-returned token via a header:

```javascript
let csrf = null;

async function refreshCsrf() {
  const res = await fetch("/csrf", {
    credentials: "same-origin",
    cache: "no-store"
  });
  if (!res.ok) throw new Error("Failed to obtain CSRF token");
  csrf = await res.json();
}

async function updateEmail(email) {
  if (!csrf) await refreshCsrf();

  const res = await fetch("/account/email", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      [csrf.headerName]: csrf.token
    },
    body: JSON.stringify({ email })
  });
  if (!res.ok) throw new Error("Unable to update");
}
```

**This is a masked-token-via-endpoint protocol**, assuming `csrf.token` is exposed by an XOR handler and **the handler accepts masked headers**. Do not combine this verbatim with the handler from section 11, because that handler treats **non-empty headers as raw**. Pick one consistent end-to-end protocol and test it.

When a POST fails, never auto-retry indefinitely or repeat side effects when uncertain whether the prior request succeeded.


## 15. Login and Logout: Old Tokens May Be Cleared After Authentication Success

The token lifecycle is the most frequently overlooked detail when deploying cookie-based SPAs.

In Spring Security, components such as `CsrfAuthenticationStrategy` and `CsrfLogoutHandler` clear tokens at authentication state transitions to prevent reusing tokens from an earlier session state. With deferred loading, **a new token is not necessarily emitted immediately** after clearing the old one if the response never accesses the token.

```mermaid
sequenceDiagram
  participant SPA as Browser SPA
  participant SEC as Spring Security
  participant REPO as CSRF Repository
  SPA->>SEC: GET /app or GET /csrf
  SEC->>REPO: Load/generate when needed
  REPO-->>SEC: Raw A
  SEC-->>SPA: A as cookie or masked response
  SPA->>SEC: POST /login with valid CSRF
  SEC->>SEC: Authentication success
  SEC->>REPO: Clear token A
  SEC-->>SPA: Login succeeded; A no longer trusted
  SPA->>SEC: GET /csrf or SPA token refresh
  SEC->>REPO: Load/generate token B
  SEC-->>SPA: Token B per protocol
  SPA->>SEC: POST /account/email with B
  SEC->>REPO: Resolve and validate B
  SEC-->>SPA: Result after authorization
  SPA->>SEC: POST /logout with valid token
  SEC->>REPO: Clear token B
  SEC-->>SPA: Logout complete
```

### Scenario Causing 403

1. The SPA initializes and fetches token A.
2. Login/OAuth2 success rotates authentication/session and invalidates token A.
3. The client has not yet received token B because deferred loading has not been triggered.
4. The next POST sends A → CSRF validation fails.

**Fix at the right layer:** refresh the CSRF token **after** the new authentication state takes effect. Do not cache raw cookies/tokens indefinitely in a JS store; never disable `CsrfAuthenticationStrategy` or logout handling just to avoid `403`.

### On Logout

With CSRF enabled, `POST /logout` normally requires a valid token. After logout:
- The old token is cleared.
- The old session/security context must no longer grant access.
- If the UI still permits anonymous forms with CSRF, obtain a fresh token for the new state.
- Post-logout redirects must bootstrap cleanly without forcing endless manual reloads.

### Required Business Tests

| Step | Expected outcome |
| --- | --- |
| Form/SPA before login | Has an appropriate token to submit. |
| Login succeeds | Correct security context; old token handled per lifecycle. |
| Submitting pre-login token after login | Rejected if invalidated. |
| Token refreshed after login | Valid POST proceeds to authorization. |
| Logout with valid token | Session/principal no longer authorized. |
| Reusing pre-logout token | Mutations are rejected. |
| Multiple tabs with stale token | Clear message/token reload, never bypassing security. |

Some login flows perform redirects or CSRF rotation at different points; test your application and version's **actual request sequence**, rather than asserting status on a single isolated request.

## 16. CSRF Cookie vs. Session Cookie: Same Browser, Different Responsibilities

With `CookieCsrfTokenRepository.withHttpOnlyFalse()`, the frontend reads `XSRF-TOKEN`. Yet this cookie is **not a session authentication cookie**.

| Cookie | Contents and purpose | Notes |
| --- | --- | --- |
| `JSESSIONID`/container session cookie | Maintains authenticated context. | `HttpOnly`/`Secure`/`SameSite`/`Path`/`Domain` must obey policy. |
| `XSRF-TOKEN` | Raw CSRF token for frontend header submission if required by protocol. | May be `HttpOnly=false` only when JS needs to read it; guard against XSS/logging. |
| Remember-me cookie | Supports persistent authentication | Does not replace CSRF tokens; carries its own risks. |
| OAuth2 state/nonce cookies (if any) | Protects OAuth/OIDC flows per implementation | Not a general-purpose `XSRF-TOKEN` for mutations. |

### 16.1. Cookie Path Can Also Cause Errors

For example, an SPA at `/app` receives `XSRF-TOKEN` with `Path=/app`, yet sends `POST /account/email`. If the browser omits the cookie on that path or JS looks for the cookie on only one path, frontend and backend diverge.

Verify:
- Internal URL paths vs. public paths behind a proxy.
- `Path` and `Domain` of session and CSRF cookies.
- Whether cookies set `Secure` properly for HTTPS.
- Whether `SameSite` and third-party cookie rules interfere.
- Whether cookies are cleared on login/logout and refreshed.

**Never fix everything with `SameSite=None`** without a clear cross-site requirement; never expose the session cookie to JavaScript to “make CSRF easier”.

### 16.2. Do Not Use CSRF Cookies as an ACL

Even when same-origin JS holds a valid token, the server must still verify the user owns `/account/files/{id}`. A valid CSRF token never entitles a user to modify someone else's account.

## 17. Reactive/WebFlux: `CsrfWebFilter`, `Mono`, and Default XOR

In WebFlux, CSRF protection is handled by `CsrfWebFilter` and `ServerCsrfTokenRepository`, commonly defaulting to `WebSessionServerCsrfTokenRepository`.

Differences from Servlet:
- No `HttpServletRequest`/`HttpSession`.
- The token is exposed as **`Mono<CsrfToken>`** via `ServerWebExchange`.
- Views or controllers must **subscribe/compose** the `Mono` to materialize the token.
- The handler interface is `ServerCsrfTokenRequestHandler`.
- **5.8** uses `ServerCsrfTokenRequestAttributeHandler` as the default per documentation.
- Since **6.0**, `XorServerCsrfTokenRequestAttributeHandler` is the default handler protecting against BREACH.

### Basic Reactive Configuration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
public class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain security(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/login", "/csrf").permitAll()
                .anyExchange().authenticated())
            .formLogin(form -> {})
            .build();
    }
}
```

This sample shows only default CSRF and the security chain; add a user store, `/csrf` route, and proper authentication/authorization. Never add `csrf.disable()` when an API uses `WebSession` cookies.

### Explicit XOR in WebFlux When Verifying Configuration

```java
import org.springframework.security.web.server.csrf.XorServerCsrfTokenRequestAttributeHandler;

// Inside ServerHttpSecurity builder:
.csrf(csrf -> csrf
    .csrfTokenRequestHandler(
        new XorServerCsrfTokenRequestAttributeHandler()))
```

This is a **snippet**, not a complete Java file. If XOR is already the default in your running version, re-declaring it is optional.

### Plain Handler in WebFlux

```java
import org.springframework.security.web.server.csrf.ServerCsrfTokenRequestAttributeHandler;

.csrf(csrf -> csrf
    .csrfTokenRequestHandler(
        new ServerCsrfTokenRequestAttributeHandler()))
```

The plain handler **removes XOR/BREACH masking** and is not a default remedy for “fixing” SPA 403s.

## 18. WebFlux: Explicitly Subscribing the `Mono` to Bootstrap Tokens

`CsrfWebFilter` can place a `Mono<CsrfToken>` in exchange attributes. A bootstrap endpoint can return the value once subscribed:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
public class ReactiveCsrfController {

    @GetMapping("/csrf")
    public Mono<ResponseEntity<CsrfToken>> csrf(
            ServerWebExchange exchange) {

        Mono<CsrfToken> token =
            exchange.getAttribute(CsrfToken.class.getName());

        if (token == null) {
            return Mono.error(
                new IllegalStateException("CSRF filter unavailable"));
        }

        return token.map(value ->
            ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(value));
    }
}
```

**Explanation:**
- The exchange attribute key `CsrfToken.class.getName()` follows WebFlux CSRF documentation; verify the contract on your target version.
- Use `Mono.map(...)` instead of `block()` so the event loop is never blocked.
- Subscription occurs when WebFlux writes the response to the subscriber.
- The returned `token` representation depends on `ServerCsrfTokenRequestHandler` (raw or masked per design).
- Enforce same-origin/CORS policy, `no-store`, and never log tokens.

With Thymeleaf/WebFlux, the framework integrates automatically in many setups; with other template engines, ensure the `Mono` is subscribed and exposed under `_csrf`. Never put `Mono.toString()` into a hidden input.

## 19. Reactive SPA Cookies: The Repository Alone Does Not Make Raw Headers XOR-Compatible

`CookieServerCsrfTokenRepository` can be configured in WebFlux:

```java
import org.springframework.security.web.server.csrf.CookieServerCsrfTokenRepository;

// Inside ServerHttpSecurity builder:
.csrf(csrf -> csrf
    .csrfTokenRepository(
        CookieServerCsrfTokenRepository.withHttpOnlyFalse()))
```

Yet **changing the repository does not change the request handler**. In a release using the XOR handler, an SPA reading raw `XSRF-TOKEN` cookies and sending `X-XSRF-TOKEN` still must match how the handler resolves tokens.

There are two paths:
1. **Use the masked-token endpoint protocol**: the frontend obtains the token from `Mono<CsrfToken>` prepared by the handler and submits it per the XOR contract, without assuming raw cookies equal masked values.
2. **Design a dedicated Reactive handler** when raw headers + masked forms are genuinely both needed, using `ServerCsrfTokenRequestHandler` and matching version-accurate resolvers/APIs.

**Do not copy Servlet's `SpaCsrfTokenRequestHandler` into WebFlux:** `HttpServletRequest`, `Supplier<CsrfToken>`, and Servlet repositories do not share lifecycles with `ServerWebExchange`/`Mono`.

### Minimum Tests Required

- GET token bootstrap consumes the `Mono`.
- WebFlux forms render masked tokens when XOR is active.
- POST with a valid token passes CSRF and still enforces business permissions.
- POST with a wrong token or from another `WebSession` is rejected.
- SPA raw cookie/header resolution has no mismatch.
- Login/logout refreshes the token properly and rejects stale tokens.
- Never use `CookieServerCsrfTokenRepository.withHttpOnlyFalse()` unless JavaScript genuinely needs to read the cookie.

## 20. MockMvc: Testing Missing/Invalid/Valid Tokens and Side Effects

`spring-security-test` provides `csrf()` to supply valid or invalid request tokens in Servlet tests:

```java
mockMvc.perform(post("/account/email")
        .with(user("learner"))
        .param("email", "new@example.test"))
    .andExpect(status().isForbidden());

mockMvc.perform(post("/account/email")
        .with(user("learner"))
        .with(csrf().useInvalidToken())
        .param("email", "new@example.test"))
    .andExpect(status().isForbidden());

mockMvc.perform(post("/account/email")
        .with(user("learner"))
        .with(csrf())
        .param("email", "new@example.test"))
    .andExpect(status().is2xxSuccessful());
```

This is a **test body**; it requires `MockMvc`, `spring-security-test`, a controller fixture, static imports, and the matching chain. Controllers may return `204`/`302` instead of `200`; align assertions with the real contract.

**More important than status codes:**
- Missing/invalid tokens must not change the email.
- Valid tokens held by non-owners must still be rejected.
- Only when both CSRF and authorization pass should side effects occur.
- Test using the same `POST` and session to avoid authentication artifacts.

### Limitations of Test Helpers

`with(csrf())` can synthesize a valid token for MockMvc without **proving** an SPA raw-cookie wire protocol, how masked tokens render in HTML, or that tokens refresh after authentication.

Add **real HTTP integration tests** or tests exercising the full filter chain, session cookie jar, and template rendering.

## 21. Testing XOR: Same Raw Token, Different Masked Values

A solid test for an XOR-enabled form:

1. Establish a known session/login context.
2. GET `/account/edit` → extract the hidden `_csrf` parameter as `maskedA`.
3. GET `/account/edit` a second time **in the same session** → `maskedB`.
4. Assert `maskedA` and `maskedB` **differ** when the handler truly uses XOR randomness.
5. Submit `maskedA` in a valid POST within the same session → not rejected for CSRF.
6. Submit `maskedB` in an equivalent POST within the same session → also valid if the repository token has not rotated.
7. After login/logout invalidates the raw token, submit the old masked token → rejected.

| Observed result | Interpretation |
| --- | --- |
| Hidden token differs across two GETs | Consistent with XOR; **does not yet prove** raw rotation. |
| Raw cookie token stays stable within session | Consistent with token persistence if not cleared. |
| Raw token differs from masked form value | Normal when XOR is enabled. |
| Old token rejected after login/logout | Consistent with lifecycle invalidation. |
| Token from another session rejected | Consistent with repository/session binding. |

Avoid testing against HTML fixtures with hard-coded fake tokens: they bypass the XOR handler. If a plain handler is configured, **do not assert `maskedA != maskedB`**.

## 22. Testing Deferred Loading: Measure Repository Calls Instead of Guessing from Cookies

Separate **deferred loading benefits** from authentication/session side effects.

### Tests with an Instrumented Repository

In a test-only environment, an instrumented `CsrfTokenRepository` can count `loadToken`, `generateToken`, and `saveToken` calls without logging token values.

```text
GET /api/public/catalog, handler never reads CsrfToken:
  Deferred config → may avoid load/generate.

GET /account/edit, view reads _csrf.token:
  Deferred config → must load/generate while rendering.

POST /account/email, requires validation:
  Deferred config → must load expected token.

Public GET when handler calls deferredToken.get() every request:
  Repo calls may rise compared to deferred default.
```

**Do not treat “no `Set-Cookie` header” as absolute proof that CSRF is active or inactive**: tokens may live in the session, authentication may create sessions, or proxies may alter cookies.

### Performance Benchmarks

A benchmark test can compare:
- CSRF repository accesses on public GETs.
- New sessions created under the same workload.
- Response latency and system load when using an eager custom handler.
- Percentage of SPA requests needing token bootstrapping.

Measure under equivalent auth/session configurations. Never compare a local setup missing security filters against full staging and attribute the difference to deferred loading.

## 23. Testing SPA Raw Cookie/Header and Login/Logout Rotation

Use an HTTP client/integration framework that **maintains a cookie jar** instead of isolated requests that lose session state:

```mermaid
sequenceDiagram
  participant UI as Test Client
  participant App as Spring Security
  UI->>App: GET /app or GET /csrf
  App-->>UI: Raw cookie A / masked token A
  UI->>App: POST /account/email + token per protocol
  App-->>UI: Succeeds with valid CSRF + permissions
  UI->>App: POST /login with valid CSRF
  App-->>UI: Login succeeds, token A cleared
  UI->>App: POST /account/email with old A
  App-->>UI: Rejected
  UI->>App: GET /csrf or refresh SPA
  App-->>UI: Token B
  UI->>App: POST /account/email with B
  App-->>UI: Proceeds to authz and business logic
```

Required assertions:

| Case | Expectation |
| --- | --- |
| SPA raw header with mixed request handler | Raw token resolves properly. |
| Raw header with XOR-only handler | Negative test demonstrating mismatch, never “auto-pass”. |
| Form masked parameter with XOR handler | Decoded properly within the session. |
| Masked token sent via header reserved for raw | Rejected, or protocol corrected explicitly. |
| Token from another user's session | Rejected. |
| Stale token after login/logout | No longer accepted. |
| After refreshing new token | Request proceeds to authorization and business logic. |
| External origin trying to read bootstrap token | No CORS permission to read response. |

**Never log real tokens** in test reports, request traces, CI artifacts, or browser consoles. Record only presence/absence, format type, status, and side effects.

## 24. WebTestClient: Testing Reactive CSRF

With `spring-security-test` for Reactive:

```java
webTestClient.mutateWith(mockUser("learner"))
    .post().uri("/account/email")
    .bodyValue("email=new@example.test")
    .exchange()
    .expectStatus().isForbidden();

webTestClient.mutateWith(mockUser("learner"))
    .mutateWith(csrf())
    .post().uri("/account/email")
    .bodyValue("email=new@example.test")
    .exchange()
    .expectStatus().is2xxSuccessful();
```

`mockUser` and `csrf()` belong to Reactive `SecurityMockServerConfigurers`. Tests need matching endpoints and body/content-type; `2xx` is an illustrative expectation.

### Testing Real Reactive Token Flows

- GET `/csrf` and subscribe to the `Mono` so the token loads.
- Assert `Cache-Control: no-store` and confirm responses go only to intended clients.
- POST with masked tokens matching the request handler; do not rely solely on the `csrf()` helper.
- POST with an invalid token or a different `WebSession` → rejected with no side effects.
- Verify login/logout transitions and timely token refresh.
- Test server-side cookie `Path`/`SameSite`/`HttpOnly` when using `CookieServerCsrfTokenRepository`.

Never use `MockMvcRequestPostProcessors.csrf()` in WebFlux; that is a Servlet helper.

## 25. Browser E2E: Factors Outside the CSRF Request Handler

Spring may emit valid tokens while the browser fails to send the expected cookie/header because of:
- `Secure` cookies over non-HTTPS HTTP.
- `SameSite` and third-party cookie restrictions.
- Cookie `Path`/`Domain` mismatching the route or host.
- `fetch` missing the proper `credentials` setting.
- Post-login/logout redirects leaving the SPA's in-memory token store stale.
- Reverse proxies altering prefixes, hostnames, or HTTPS forwarding.
- Browser CSP `connect-src` blocking requests or CORS preflight failing.

### Minimal E2E Scenario

1. Navigate to `https://learn.example.com/app`.
2. Obtain the token via the designed protocol (raw cookie or masked endpoint).
3. Complete login and refresh the token afterward.
4. POST an update: valid token + authorized user → succeeds.
5. Attempt a request without a CSRF token → rejected with no side effects.
6. Reload or open another tab and verify token/session validity.
7. Logout via the proper method with a valid token.
8. Attempt to reuse the old token or logged-out session → access denied.
9. Test across another supported browser engine to catch cookie-policy differences.

Playwright/Chromium–Firefox–WebKit is valuable, yet **does not replace real Safari/iOS testing** if committed by the product.

Never store cookies, CSRF tokens, or OAuth codes in unredacted traces/logs. Assert **presence/absence** without printing values.

## 26. Diagnostic Matrix for 403 Errors

| Symptom | Potential cause | Diagnostic step |
| --- | --- | --- |
| SPA GET OK, first POST 403 | Deferred token not yet exposed/bootstrapped | Inspect endpoint/bootstrap/cookie creation. |
| Hidden `_csrf` changes on every GET | Normal XOR masking | Compare expected raw value and test POST; do not compare hidden fields directly. |
| SPA cookie and raw header match yet 403 | XOR-only resolver expects a masked value | Configure mixed/plain-header handler or masked protocol. |
| POST fails immediately after login | Pre-login token was cleared | Refresh token after authentication. |
| Logout POST returns 403 | Client omitted valid CSRF token | Submit valid form/SPA token; do not fall back to unprotected GET logout. |
| GET `/csrf` returns no token | Handler didn't load, wrong chain, missing route, unsubscribed `Mono` | Check matchers, endpoint, repository/handler. |
| POST with valid token still 403 | User lacks permission, wrong session, or token invalidated | Separate AccessDenied/CSRF/authz using token-safe diagnostics. |
| POST redirects to login | Session/security context lost | Inspect persistence, cookies, and entry point. |
| OPTIONS returns 401/302 | CORS processor ran out of order | Check preflight, allowed origins/methods/headers, and security chain. |
| Public GET hits session too often | Handler/advice forcing token load or auth filters | Measure repository calls instead of guessing from response bodies. |
| `with(csrf())` passes yet real SPA fails | Test helper does not simulate raw/masked wire protocol | Run real integration and browser tests. |
| SPA cannot read cookie | `HttpOnly`/path/domain/secure mismatch | Inspect cookie attributes and frontend same-origin setup. |
| Cross-origin POST causes side effects | Misconfigured CSRF ignore/disable or state-changing GET | Test server enforcement; CORS does not replace CSRF. |

**A `403` alone does not prove an XOR bug.** In Servlet, `MissingCsrfTokenException`/`InvalidCsrfTokenException` help distinguish missing vs. invalid tokens (depending on state and framework). Authorization failures can also return `403`; inspect the root cause at the right layer without logging token values.

## 27. Relationship to CORS, Headers, HTTP Firewall, and Sessions

Even when focusing on XOR and deferred loading, keep the broader HTTP protection scope intact:

**CORS:** governs whether cross-origin frontends can read responses; it does not stop CSRF. Never emit `Access-Control-Allow-Origin: *` on a token bootstrap endpoint to share it loosely. Credentialed CORS requires exact origin policies, cookie rules, authorization, and a CSRF threat model.

**CSP and XSS:** XOR masking mitigates compression side channels on reflected tokens; it **does not** stop same-origin malicious JS from reading non-`HttpOnly` cookies. CSP, output encoding, and supply-chain hygiene remain essential.

**HSTS/TLS:** HTTPS/HSTS protects transport and prevents downgrades per browser rules; it does not replace CSRF. Reverse proxies terminating TLS must use trusted forwarding and matching `Secure` cookies.

**HTTP firewall/matchers:** `securityMatcher` decides which chain handles a request. If session-backed `/account/**` routes fall into a `csrf.disable()` chain due to a matcher bug, the impact is far worse than a token mismatch. `ignoringRequestMatchers` must be tightly scoped to threat-modeled webhooks/APIs.

**Session/authentication:** if custom login fails to save `SecurityContext` or session cookies misbehave, subsequent requests redirect to login even with a valid CSRF token. User/tenant/object authorization remains mandatory even when tokens match.

Never call `headers(headers -> headers.disable())`, `csrf.disable()`, or relax `StrictHttpFirewall` to work around an undiagnosed token issue.

## 28. Anti-Patterns to Avoid

1. **Disabling CSRF for the entire SPA/session web app** to stop POST `403`s; removes a critical defense layer.
2. **Disabling XOR globally because of raw cookies**; strips BREACH masking from HTML forms needlessly.
3. **Comparing a masked token to a raw cookie** and calling it a bug; the two representations differ by design.
4. **Assuming the raw token rotates on every GET**; XOR mask rotation is not raw token rotation.
5. **Assuming GET always emits an `XSRF-TOKEN` cookie** even when deferred loading hasn't triggered.
6. **Using plain `CsrfTokenRequestAttributeHandler` to “re-enable” eager loading**; plain vs. XOR controls masking, not load timing.
7. **Forcing token loads on every request while claiming lazy optimization**; measure repo/session calls instead of guessing.
8. **Putting `/csrf` behind public CDN caching or wildcard CORS**; tokens must remain bound to origin and session context.
9. **Logging real token values in logs, CI, or browser traces**, leaking sensitive security material.
10. **Copying 7.x `csrf.spa()` into Spring Security 6.x** without verifying API availability.
11. **Copying Servlet `Supplier<CsrfToken>` handlers to Reactive `Mono<CsrfToken>`**; incompatible runtimes.
12. **Letting a bearer chain skip CSRF while still accepting ambient cookie credentials**; requires an honest threat model.
13. **Treating a valid token as business permission**: CSRF is not a user/tenant ACL.
14. **Retrying mutations indefinitely on 403**; risks duplicate side effects if the error isn't CSRF.
15. **Switching logout to unprotected GET** to dodge token rotation; fix the UI/flow properly instead.

## 29. Evidence-Based Migration Process

1. **Lock versions:** Spring Security/Boot/Framework, Servlet or Reactive, Java, and test dependencies.
2. **Inventory token protocols:** masked forms, raw cookies, meta tags, bootstrap endpoints; list headers/parameters.
3. **Inventory state stores:** `HttpSession`/Cookie/`WebSession`/custom repositories and cookie attributes.
4. **Capture old baseline:** GET/POST behavior, 403s/side effects, login/logout rotation, handler/repository defaults.
5. **Separate the two axes:** deferred loading vs. XOR masking; never break one axis to patch the other.
6. **Pick version-appropriate configuration:** form defaults, 6.x mixed SPA handler, `csrf.spa()` where supported, or a bootstrap endpoint.
7. **Keep CSRF enabled on session flows** and preserve object/tenant authorization.
8. **Wire the refresh flow:** after login/logout and session/token rotation; never reuse stale tokens.
9. **Check CORS, CSP, cookie flags, and reverse proxies** for bootstrap and POST endpoints.
10. **Run MockMvc/WebTestClient tests** for missing/invalid/valid tokens, side effects, and authorization.
11. **Run real wire-format tests:** masked forms, raw cookie headers, deferred loading, and token rotation.
12. **Run browser tests** across supported engines.
13. **Canary + minimal telemetry:** CSRF validation failure rates, bootstrap failures, login loops—never log tokens.
14. **Narrow rollback:** fix the version-specific handler/protocol; never drop CSRF or session protection.

### Sample Change Record

```text
Old Spring Security version: <resolved>
New Spring Security version: <resolved>
Stack: Servlet | Reactive
CSRF repository: HttpSession | Cookie | WebSession | Custom
Loading: deferred | eager
Handler: XOR | plain | custom | SPA DSL
Token transport: masked form | raw cookie header | masked endpoint
Bootstrap: <route and method>
Login/logout refresh: <strategy>
Security chain and matcher: <scope>
CORS/session/cookie owners: <teams>
Positive/negative test IDs: <IDs>
Approved deviations and rollback: <owners>
```

Never record raw or masked token values in the change record.

## 30. Case-Study Exercises

**A — Raw/masked.** Two GETs in the same session yield different hidden `_csrf` values while the repository keeps one raw token. Explain why this is expected and propose a verification test.

**B — SPA 5.x to 6.x.** The `XSRF-TOKEN` cookie and `X-XSRF-TOKEN` header match, yet POST returns `403`. Identify the default handler and the fix that keeps XOR for forms while using plain resolution for raw cookies.

**C — Lazy bootstrap.** GET `/app` emits no CSRF cookie, so the first POST gets `403`. Design a sound `GET /csrf` without forcing token loads on every public GET.

**D — Login rotation.** After `POST /login`, token A is cleared and token B has not yet loaded. When must the client refresh, and how do you test that stale A is rejected?

**E — Purpose of XOR.** Compare BREACH masking and token rotation, clarifying why XOR neither stops XSS nor replaces authorization.

**F — Opting out of deferred.** A team calls `setCsrfRequestAttributeName(null)` thinking it disabled XOR. Explain its true effect and trade-offs.

**G — Bearer API.** An `/api/**` chain disables CSRF while `/api/profile` still accepts session cookies. Explain why the “API” label does not justify skipping token checks.

**H — WebFlux.** `Mono<CsrfToken>` is attached to the exchange, yet the view receives no token. Explain how to subscribe/compose it, where to place the bootstrap endpoint, and which classes differ from Servlet.

**I — Test false positives.** `MockMvc.with(csrf())` passes while the real SPA fails. Propose cookie-jar and browser tests covering raw/masked tokens and login/logout.

**J — Token endpoint CORS.** A team sets `Access-Control-Allow-Origin: *` and public caching on `GET /csrf`. Identify the risks and safe replacement settings.

**K — Multi-tenant.** A user holds a valid CSRF token yet edits another tenant's `/tenants/B/report/42`. What controls and tests must be added?

**L — Version drift.** Documentation shows `csrf.spa()`, yet the IDE on Spring Security 6.x says it does not exist. How do you proceed without disabling CSRF?

### Solution Hints

- **A:** XOR masks change the presentation while the raw token can stay constant; test two GETs and POSTs in the same session.
- **B:** mixed plain-header/XOR-form request handler or official SPI for that version.
- **C:** endpoint explicitly consumes the token, `no-store`, same-origin, bootstrapped after login/logout.
- **D:** refresh after authentication success, reject old tokens, test with shared cookies/session.
- **E:** masking mitigates compression side channels—it is neither encryption nor an ACL.
- **F:** forces loading on every request while keeping XOR if using `XorCsrfTokenRequestAttributeHandler`; increases repository/session overhead.
- **G:** cookies are ambient credentials; session mutations still need CSRF per threat model.
- **H:** WebFlux `CsrfWebFilter`, `ServerWebExchange`, `Mono<CsrfToken>`, and reactive handlers.
- **I:** test actual wire protocols and side effects, not only mock helpers.
- **J:** disallow cross-origin/public caching for tokens; enforce strict CORS and cache controls.
- **K:** server-side owner/tenant authorization independent of CSRF.
- **L:** check exact dependencies/Javadoc; use a compatible custom handler or bootstrap endpoint.

## 31. Acceptance Checklist

| Area | Pass Criteria |
| --- | --- |
| **Version** | Exact Spring Security/Boot/Framework versions verified; code samples match version. |
| **CSRF threat model** | Session/ambient-credential mutations protected; bearer-only exemptions justified. |
| **Repository** | `HttpSession`/Cookie/`WebSession` properly chosen; no unintended storage swap. |
| **Deferred** | Tokenless GETs avoid forced loads; form/bootstrap tokens load when needed. |
| **XOR** | Forms emit masked tokens; handlers decode properly without comparing directly to raw cookies. |
| **SPA protocol** | Raw headers or masked tokens have explicit resolvers without protocol mixing. |
| **Cookie flags** | `HttpOnly`/`Secure`/`SameSite`/`Path`/`Domain` set properly; session cookie hidden from JS. |
| **Token lifecycle** | Auth/logout refreshes tokens and rejects stale tokens. |
| **HTTP tests** | Missing/invalid/valid CSRF tested alongside side effects. |
| **Authorization** | Valid tokens never allow users to bypass object/tenant ACLs. |
| **Reactive** | Uses `Mono`/`WebSession`; no Servlet classes copied. |
| **CORS/CSP/headers** | Token endpoints are not loosely exposed; protective headers remain enabled. |
| **Browser** | Forms/SPA/login/logout/cookies pass real browser tests. |
| **Observability** | No real tokens logged; baseline, canary, and narrow rollback ready. |

## 32. Conclusion

**Deferred tokens and XOR masking are two coordinated yet independent features of modern Spring Security.** Deferred loading postpones fetching or generating the CSRF token until needed, reducing session/repository overhead on GET requests that never touch tokens. XOR presents tokens in responses with **fresh random masks**, mitigating BREACH risks on compressed content; it neither rotates the raw token on every GET nor replaces CSRF validation.

In **Servlet**, server-rendered forms normally submit masked tokens while **SPAs reading `XSRF-TOKEN` cookies receive raw tokens**, requiring an appropriate handler/protocol or a version-supported SPA DSL. After login or logout, previous tokens may be cleared, so frontends must refresh tokens in step with the lifecycle. In **WebFlux**, the same principles operate through `CsrfWebFilter`, `Mono<CsrfToken>`, `ServerCsrfTokenRequestHandler`, and `XorServerCsrfTokenRequestAttributeHandler`.

**Safe migration workflow:** verify versions/repositories → separate deferred loading from XOR masking → choose a tested token transport → keep CSRF and authorization active on session mutations → verify login/logout refresh → test Servlet/Reactive and browsers → roll out with monitoring. Never disable CSRF, CORS, HSTS, or other protections just to stop an SPA from getting `403`.

### Official Reference Documentation

- [Spring Security — CSRF Servlet](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): `CsrfFilter`, deferred tokens, XOR, SPAs, and token lifecycle.
- [Spring Security 6.5 — CSRF Servlet](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/csrf.html): custom `SpaCsrfTokenRequestHandler` code for 6.x.
- [Spring Security 7.1 — CSRF Servlet](https://docs.spring.io/spring-security/reference/7.1/servlet/exploits/csrf.html): `csrf.spa()` example on supported versions.
- [Spring Security — CsrfConfigurer Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/annotation/web/configurers/CsrfConfigurer.html): confirms `spa()` was introduced in 7.0.
- [Spring Security — CSRF Reactive](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): `WebSession`, `Mono<CsrfToken>`, and XOR handlers.
- [Spring Security — Exploit Protection Migration](https://docs.spring.io/spring-security/reference/6.5/migration/servlet/exploits.html): default changes from 5.8→6.x.
- [Spring Security — CsrfTokenRequestHandler API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/csrf/CsrfTokenRequestHandler.html): Servlet SPI.
- [Spring Security — XorServerCsrfTokenRequestAttributeHandler API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/web/server/csrf/XorServerCsrfTokenRequestAttributeHandler.html): masking in WebFlux.
- [Spring Security — MockMvc CSRF testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/csrf.html): test helpers and negative tests.
- [Spring Security — Reactive testing](https://docs.spring.io/spring-security/reference/reactive/test/index.html): `WebTestClient` and Reactive security tests.
- [Spring Security — Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): CORS differs from CSRF.
- [MDN — CSRF](https://developer.mozilla.org/en-US/docs/Web/Security/Attacks/CSRF): threat model and browser defenses.
