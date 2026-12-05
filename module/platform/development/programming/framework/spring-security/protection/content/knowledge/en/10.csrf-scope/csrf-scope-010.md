# Evaluating Changes When Switching Token Storage or Adding Browser Clients

> **Chapter:** CSRF Protection Scope  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security, covering CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and sessions in both Servlet and Reactive stacks.  
> **Core Question:** An API previously using bearer tokens may have been exempted from CSRF; what changes when moving tokens to cookies, deploying an SPA, adding a BFF, or letting browsers call that API?

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **where credentials are stored**, **how credentials are attached to requests**, and **which authentication mechanisms the server actually accepts**.
2. Evaluate CSRF risk changes when moving access tokens from headers to cookies, JWTs from memory to `localStorage`, refresh tokens to cookies, or switching to sessions/BFFs.
3. Explain why `HttpOnly`, `Secure`, `SameSite`, CORS, and "the API returns JSON" **do not automatically replace** CSRF tokens.
4. Design clean boundaries between bearer-only APIs and browser-session APIs in Spring Security Servlet and WebFlux, preventing browser requests from entering CSRF-disabled chains.
5. Plan a transition phase where **two authentication methods coexist** without introducing dangerous cookie-fallback branches.
6. Write regression tests for browser cookies, CSRF tokens, bearer headers, login/refresh/logout, preflights, and security chains.
7. Operate controlled rollouts covering cookie flags, CORS, security headers, CSP, session lifecycles, proxies, and rollback procedures.

This lesson sits inside **"CSRF Protection Scope"**: the goal is not choosing one "best" token storage for every app, but **re-evaluating protection policies whenever credential delivery flows change**.

## 2. How Tokens Are Stored Is Not How Tokens Are Sent

When discussing CSRF, three separate questions are often conflated:

- **Where is it stored?** JavaScript memory, `sessionStorage`, `localStorage`, cookies, server sessions, native secure storage, or a BFF.
- **How is it sent?** An `Authorization: Bearer` header explicitly attached by the client, a cookie auto-sent by the browser per cookie policy, or another mechanism like HTTP Basic/client certificates.
- **What does the server trust?** Only bearer headers; only session cookies; JWTs from cookies; or **both**, including falling back when one credential fails.

CSRF primarily arises when state-changing requests are authenticated by the server using **ambient credentials**—credentials the browser can attach automatically to requests targeting that destination without requiring legitimate page code to explicitly attach a token.

### 2.1. Comparison Table: Storage, Transport, and Risk

| Approach | Storage | HTTP Transport | Typical CSRF Risk | Additional Protections Needed |
|---|---|---|---|---|
| Native mobile app | Device secure storage | Explicitly sets bearer header | Browser-style CSRF generally does not apply | Token leakage, expiry, audience, scope |
| SPA keeping access token in memory | JS runtime memory | JS explicitly sets bearer header | Usually no cookie-based CSRF if API **only** accepts bearer | XSS, token exposure, CORS, refresh |
| SPA storing access token in `sessionStorage` | Origin/tab storage | JS explicitly sets bearer header | Similar to memory for CSRF | XSS can read the token |
| SPA storing access token in `localStorage` | Persistent origin storage | JS explicitly sets bearer header | Does not become cookie CSRF merely by being persistent | XSS can read token; longer lifetime |
| JWT in `HttpOnly` cookie | Browser cookie | Browser may auto-send cookie | **Carries CSRF risk** if backend authenticates via cookie | CSRF token, SameSite, XSS, session lifecycle |
| Session ID in cookie | Browser cookie | Browser auto-sends cookie | **Carries CSRF risk** | CSRF token, session fixation, cookie flags |
| Refresh token in cookie, access token in header | Two distinct places | Refresh endpoint receives cookie; other APIs receive bearer header | **Must evaluate each endpoint separately** | Refresh CSRF, token rotation, replay |
| BFF storing access tokens server-side | BFF session/server storage | Browser → BFF via cookie; BFF → API via bearer | **Browser → BFF needs CSRF**; internal API can be bearer-only | XSS, BFF authz, CSRF at outer boundary |
| Browser using cached Basic auth or auto-sent client cert | Browser/OS | May be sent automatically | Must evaluate as ambient credentials | CSRF + other controls |

**Key takeaway:** Switching from `localStorage` to **authentication cookies** changes how credentials enter HTTP requests—it is not merely a storage refactor. Conversely, moving an access token from memory to `localStorage` while **still attaching it solely via bearer headers** generally does not change CSRF scope; however, it changes XSS exposure and requires its own security review.

### 2.2. A JWT Is Not a "Free Pass Out of CSRF"

JWT is a **token format**, not a browser policy:

- A JWT placed in `Authorization: Bearer` and explicitly sent by app code has one threat model.
- That exact same JWT placed in a cookie and read by the server for authentication can be auto-sent by the browser from untrusted cross-site or same-site contexts.
- `HttpOnly` prevents JS from reading the cookie directly, yet does not stop the browser from attaching it.
- `SessionCreationPolicy.STATELESS` does not eliminate CSRF risk if the server still accepts JWT cookies.

Therefore, never cite "the API uses JWT" or "no `HttpSession` is stored" as grounds for `csrf.disable()`.

## 3. Small Changes Can Open New Attack Paths

Suppose an API initially serves only native mobile clients:

```http
POST /api/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json

{"sku":"A42","quantity":1}
```

The server checks only the bearer header and accepts no cookies/sessions. A malicious site cannot fabricate a victim's valid access token in that header. Disabling CSRF on that **bearer-only chain** can be justified.

Later, the product launches an SPA and the team moves tokens into cookies:

```http
POST /api/orders HTTP/1.1
Host: api.example.test
Cookie: ACCESS_TOKEN=<jwt-value>
Content-Type: application/json

{"sku":"A42","quantity":1}
```

Once the backend switches to reading JWTs from cookies, browsers can automatically attach that credential whenever cookie policies permit. A malicious page does not need to read the response to cause side effects. **The original bearer-only assumption is broken.** If the chain still has `csrf.disable()`, the endpoint loses critical protection.

### 3.1. Two Attack Flows and a CORS Misconception

```mermaid
flowchart TD
    A["Attacker-controlled page"] --> B["Causes victim browser to send POST"]
    B --> C{"What does the server authenticate with?"}
    C -- "Auto-sent cookie" --> D["Browser may attach cookie per policy"]
    D --> E{"Does server require CSRF token?"}
    E -- "No" --> F["Risk of unintended side effects"]
    E -- "Yes" --> G["Missing/bad token: rejected"]
    C -- "Bearer header set by legitimate client" --> H["No valid access token"]
    H --> I["Bearer-only API rejects authentication"]
```

CORS is not a filter blocking all cross-site requests. An HTML form can trigger certain cross-site POSTs without JavaScript needing to read responses. CORS restricts certain cross-origin script capabilities—specifically non-simple requests requiring preflight and response reading. Thus, **CORS configuration never replaces CSRF tokens** when the server authenticates via cookies.

Moreover, form/text content types, routes accepting multiple media types, and same-site requests from different subdomains all require evaluation. Never claim an endpoint "only accepts JSON" is immune to CSRF without auditing every condition and credential boundary.

## 4. Assessment Matrix by Change Type

| Change | How CSRF Must Be Re-Evaluated | Mandatory Checks |
|---|---|---|
| Memory bearer → `localStorage` bearer, API still header-only | CSRF scope may stay unchanged | Confirm no cookie fallback; review XSS and token lifetime |
| `localStorage` bearer → JWT cookie read by backend | **Enable/keep CSRF for state-changing cookie requests** | Cookie flags, token repository, CORS, cross-site & cookie-only tests |
| Server session → "stateless" JWT cookie | **Still needs CSRF** if browser auto-sends cookie | Never treat STATELESS as CSRF-exempt; check refresh/logout |
| Native bearer API → SPA bearer header | CSRF can retain bearer-only policy if zero ambient auth exists | CORS, XSS/CSP, token lifecycle, same-origin/cross-origin |
| Native bearer API → SPA using session cookies | **Change CSRF model** on browser path | Split chains, issue/submit tokens, session cookie policy |
| Adding a BFF with browser sessions | CSRF at browser → BFF, even though BFF → API is bearer | BFF routes, authz, SameSite, logout, gateway |
| Access header + refresh cookie | Only bearer APIs can skip; **refresh endpoint is not auto-exempt** | Refresh CSRF, rotation, login/logout, token binding |
| Formerly bearer-only route now also accepts cookies | **Cannot keep old exemption across whole route** | Split paths/chains or protect cookie branch before opening to new clients |
| Moving SPA to another subdomain | Re-audit SameSite, CORS, cookie scope, token delivery | Origin allowlist, preflight, credentials, proxy |
| Adding iframe/embedded app | Re-audit third-party cookie limits and clickjacking defense | Browser SameSite/partitioning, CSP `frame-ancestors`, CSRF |
| Moving browser client to mobile/native | Can split into bearer-only chain once cookies are removed | Prove auth server removed cookie fallback |

A change may leave CSRF unchanged while increasing **XSS** risk. For instance, keeping tokens in `localStorage` rather than memory gives same-origin malicious scripts longer-lived access to read tokens; CSRF and XSS are distinct threat models and require separate reviews.

## 5. Process for Reviewing a Transition

### Step 1 — Capture "Before and After" State at the HTTP Boundary

For each endpoint, document:

| Attribute | Before | After |
|---|---|---|
| Caller | Native mobile | SPA/browser or BFF |
| Token storage | App secure storage | JS memory, cookie, or server session |
| Credential transport | Bearer header | Header or Cookie |
| Backend authenticates via | Bearer header only | Cookie, bearer, or both? |
| Cookies that may auto-attach | Unused for auth | Session/access/refresh cookies? |
| State-changing methods | POST/PUT/PATCH/DELETE | Any changes? |
| Security chain | Bearer-only | Switched to browser chain? |
| CSRF policy | Disabled in bearer chain | Enabled, narrow exemption, or still disabled? |
| Permissions | JWT scopes | Roles/sessions/principals/tenants |
| Origin | Native app | Same-origin, cross-origin, iframe |
| Test target | Valid/invalid tokens | Cookie-only, missing/invalid/valid CSRF, CORS |

Avoid reviewing only frontend diffs. A server-side gateway cookie change or JWT resolver update can change the CSRF model without touching a single line in controllers.

### Step 2 — Test Actual Ambient Credentials

Verify via tests, not client-side promises:

1. Without `Authorization` but with a **valid session cookie**, does the endpoint process the request?
2. With an invalid bearer token and a valid session cookie, does the server fall back to the session?
3. When a JWT sits in a cookie and `Authorization` is absent, does authentication succeed?
4. Can browsers send the cookie from another origin or subdomain under `SameSite`/`Domain`/`Path` rules?
5. Do refresh/login/logout endpoints read their own cookies?
6. Is HTTP Basic, remember-me, a custom filter, or an identity-injecting proxy causing credentials to be sent automatically?

If **any state-changing path accepts ambient credentials**, CSRF policy must protect that path—even if another client on the same endpoint uses only bearer headers.

### Step 3 — Identify Chains and Matchers

Locate the first chain matching the changed route:

- Servlet: `SecurityFilterChain` with `securityMatcher` and `@Order`.
- Reactive: `SecurityWebFilterChain` with `ServerWebExchangeMatcher` and chain order.
- Inside the chain: default CSRF or custom `requireCsrfProtectionMatcher`? Any `ignoringRequestMatchers` (Servlet) or `csrf.disable()`?
- Any `web.ignoring()`, broad preceding chain, or missing fallback?

An `/api/**` chain with CSRF disabled for bearer-only clients **is no longer safe to serve** cookie-using `/api/web/**` routes. `permitAll`/`authenticated` do not solve this automatically: authentication, authorization, and CSRF are separate decisions.

### Step 4 — Lock Down the New Policy Before Enabling Features

Choose one path with an explicit contract:

- **Stay bearer-only:** Browser clients actively set access tokens in headers; the backend never uses cookies to authenticate that endpoint. Review XSS/CORS and refresh separately.
- **Move browsers to cookies/sessions:** Split browser routes/chains with CSRF tokens, session auth, and authorization. Remove the old CSRF exemption on that branch.
- **Use a BFF:** Browser calls BFF using session cookies with CSRF; BFF calls internal APIs using bearer headers/mTLS. Keep both trust boundaries distinct.
- **Hybrid phase:** Temporarily run separate routes/chains for old and new clients rather than letting one route accept "bearer **or** cookie" with CSRF disabled.

If requirements force a hybrid route, keep CSRF enabled for unsafe methods or rigorously prove an exemption that runs only after strict bearer-only authentication with zero fallback. Never exempt based on client-declared headers.

### Step 5 — Write Regression Tests and a Rollback Path

Add tests prior to rollout. Your rollback plan must never be "turn `csrf.disable()` back on for all APIs to fix 403s." If rolling back the frontend, the server must still reject unintended cookie fallbacks and avoid widening CSRF exemptions.

## 6. Endpoints Commonly Overlooked When Changing Token Storage

A project might move access tokens to bearer headers while keeping cookies elsewhere. Evaluate CSRF **per endpoint**, not per application.

| Endpoint | Notable Credentials | Risks and Requirements |
|---|---|---|
| `POST /auth/login` | May create session/cookie | Protect against login CSRF and session transitions for browsers |
| `POST /auth/logout` | Session cookie / refresh cookie | Needs CSRF protection for authentication state changes |
| `POST /auth/refresh` | Refresh token in `HttpOnly` cookie | Carries CSRF/abuse risk even when access tokens live in headers |
| `POST /api/web/orders` | Session / access JWT in cookie | CSRF token + resource permissions |
| `PATCH /api/web/profile` | Session cookie | CSRF token + ownership/tenant checks |
| `POST /api/m2m/orders` | Bearer header only | May skip CSRF; JWT and scope validation mandatory |
| `POST /integrations/payment-events` | Webhook signature | Exact exemption, HMAC/signature + replay/idempotency |
| `POST /graphql` | Browser cookie + mixed operations | Keep CSRF on POST handling mutations |
| `GET /auth/callback` | OAuth2/OIDC callback | Protect flow via protocol controls like state/nonce; don't equate blindly with webhooks |
| `GET /orders/42/cancel` | Browser cookie | **Broken semantics**: state-changing GET must be redesigned to proper method |
| `POST /upload` | Browser form/multipart | Still needs CSRF if cookies are used |
| WebSocket handshake/messages | Browser cookie or token | Default HTTP CSRF does not replace Origin/authz/message security |

**Refresh-token cookies are a critical boundary.** While access tokens stay in headers so business APIs can be bearer-only, the refresh-cookie endpoint relies on ambient credentials. It requires its own CSRF evaluation or contract-aligned defenses, alongside token rotation and replay protection.

## 7. Cookie Flags and CSRF Tokens: Two Separate Layers

When moving to cookies, design cookie attributes deliberately:

| Attribute | Purpose | What It Does Not Guarantee |
|---|---|---|
| `HttpOnly` | Reduces risk of JavaScript reading cookies directly | **Does not stop browsers from sending cookies**; does not replace CSRF |
| `Secure` | Sends cookies only over secure connections per browser policy | Does not prove user action intent |
| `SameSite=Strict` | Restricts cookies in many cross-site contexts | Does not solve same-site cross-origin scenarios |
| `SameSite=Lax` | Restricts many cross-site requests with navigation exceptions | Does not replace CSRF, especially same-site |
| `SameSite=None; Secure` | Permits cross-site contexts where needed if allowed by browser | Increases need for CSRF and CORS; subject to third-party cookie limits |
| `Domain` | Broadens hosts receiving the cookie | Widens subdomain exposure if set too broadly |
| `Path` | Restricts URL paths receiving the cookie | **Not an authorization boundary** |
| `Max-Age`/`Expires` | Cookie lifetime | Does not revoke already-issued JWTs without server-side checks |
| `__Host-` prefix | Where supported, requires `Secure`, `Path=/`, and no `Domain` | Does not stop CSRF; unsuitable if cookie needs a narrow path |

Evaluate both **same-site** and **same-origin**. For example, `app.example.test` and `api.example.test` are cross-origin yet same-site; a compromised subdomain can initiate requests where relying purely on `SameSite` is unsafe.

**CSRF tokens are distinct from access tokens.** In double-submit cookie or cookie CSRF repository patterns, a CSRF cookie may be readable by JS to copy into a header; that never means access or refresh tokens should be put in JS-readable cookies. CSRF tokens must be generated, verified, and bound using an appropriate repository/request handler.

### 7.1. Issuing CSRF Tokens to SPAs

An SPA using session cookies typically follows this flow:

1. The browser receives an authentication session/cookie via the login flow.
2. The client obtains a CSRF token from an appropriate response or app-issued CSRF cookie.
3. The client explicitly attaches the token to a server-accepted header, such as `X-CSRF-TOKEN` or the name configured on your repository.
4. The server validates the CSRF token against the authentication context before processing unsafe methods.
5. After login/logout or session transitions, the client ensures stale tokens are discarded and fetches a fresh token if needed.

Never assume old tokens remain valid across login/logout. Spring Security can clear or rotate CSRF tokens during authentication or logout flows; test the real lifecycle.

### 7.2. Caution with Spring Security 6.x Cookie CSRF Tokens

Servlet apps can use `CookieCsrfTokenRepository.withHttpOnlyFalse()` so an SPA can read the **CSRF-token cookie** and copy it into a header. However, Spring Security versions include masked/XOR token handling against BREACH and deferred token loading. Configuring only the cookie repository **is not always enough** for an SPA submitting raw cookie values; you may need an appropriate `CsrfTokenRequestHandler` and token-loading trigger when required.

Verify your project's Spring Security version and repository/handler contract. Never assume every SPA needs only `withHttpOnlyFalse()` without testing raw/masked tokens and token lifecycles.

## 8. Servlet: Separating the Browser Chain and Bearer-Only Chain

Suppose an API initially served only mobile clients under `/api/m2m/**`. When adding session-based browser support, the app creates dedicated `/api/web/**` routes rather than widening the bearer-only chain to `/api/**`.

### 8.1. Illustrative Spring Security Servlet Configuration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Bean
@Order(1)
SecurityFilterChain machineApi(HttpSecurity http) throws Exception {
    http
        .securityMatcher("/api/m2m/**")
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .csrf(AbstractHttpConfigurer::disable)
        .oauth2ResourceServer(resource -> resource
            .jwt(Customizer.withDefaults()))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.POST, "/api/m2m/orders")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll());

    return http.build();
}

@Bean
@Order(2)
SecurityFilterChain browser(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/login", "/register").permitAll()
            .requestMatchers(HttpMethod.POST, "/register").permitAll()
            .requestMatchers(HttpMethod.POST, "/api/web/orders")
                .hasAuthority("ROLE_USER")
            .anyRequest().authenticated())
        .formLogin(Customizer.withDefaults())
        .csrf(Customizer.withDefaults());

    // CSRF stays enabled by default in the browser chain.
    return http.build();
}
```

**Interpretation:**

- `@Order(1)` and `securityMatcher("/api/m2m/**")` ensure only machine-to-machine routes enter the CSRF-off chain.
- `STATELESS` restricts HTTP session use for Spring Security's context in the bearer chain, yet **does not stop custom authentication filters from reading cookies**. Run real cookie-only tests.
- Missing/invalid bearer tokens or missing scopes must be rejected even if the browser carries a valid session cookie.
- The browser chain acts as fallback for all other requests with default CSRF enabled; `POST /api/web/orders` with a session cookie requires a valid token.
- `permitAll` on `POST /register` opens authorization for anonymous visitors **without removing CSRF**.
- This example shows structural principles: production still needs a JWT decoder, session cookie policy, auth provider, exception handling, CSRF token delivery, and business authorization.

**If switching to JWTs in cookies:** Do not simply add a cookie resolver to `machineApi` while leaving `csrf.disable()`. Route JWT-cookie requests through a browser chain/policy enforcing CSRF, and review cookie-JWT auth filters, permissions, sessions, and CSRF token repositories separately. A bearer-header resource server does not read JWTs from cookies automatically unless custom code adds that behavior.

### 8.2. Public Forms Still Require Tokens

When a registration page is opened in a browser:

```html
<form method="post" action="/register">
  <input type="hidden" name="_csrf"
         value="SERVER_RENDERED_TOKEN_FOR_REQUEST">
  <input name="email" type="email" required>
  <button type="submit">Create Account</button>
</form>
```

This illustrates the flow; the value must come from a server-generated CSRF token bound to the request/session. Never hard-code a shared token and never treat `permitAll` as a reason for tokenless POSTs. With template engines or SPAs, token rendering/reading/submission must match your repository and handler configuration.

### 8.3. Keeping a Bearer API While Adding a BFF

Another pattern:

```text
Browser (session cookie + CSRF token)
             |
             v
BFF /api/web/** (validates session, CSRF, user/tenant permissions)
             |
             v
Downstream /api/m2m/** (service-to-service bearer/mTLS)
```

The downstream API may omit CSRF because requests come from the BFF using explicitly attached credentials. **The browser-facing BFF layer still needs CSRF** for state-changing methods; never rely on downstream statelessness to disable CSRF at the BFF. The BFF must also enforce user/tenant authorization, protect tokens server-side, prevent SSRF or improper credential forwarding, and apply appropriate timeouts/retries.

## 9. Reactive WebFlux: Same Principles, Different API from Servlet

WebFlux uses `ServerHttpSecurity`, `SecurityWebFilterChain`, and `CsrfWebFilter`. For browsers using `WebSession` cookies, maintain CSRF; for bearer-only APIs, disable CSRF on a dedicated chain only when no cookie fallback exists.

### 9.1. Two-Chain WebFlux Configuration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.context.NoOpServerSecurityContextRepository;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;

@Bean
@Order(1)
SecurityWebFilterChain machineApi(ServerHttpSecurity http) {
    return http
        .securityMatcher(
            new PathPatternParserServerWebExchangeMatcher("/api/m2m/**"))
        .securityContextRepository(
            NoOpServerSecurityContextRepository.getInstance())
        .csrf(ServerHttpSecurity.CsrfSpec::disable)
        .oauth2ResourceServer(resource -> resource
            .jwt(Customizer.withDefaults()))
        .authorizeExchange(auth -> auth
            .pathMatchers(HttpMethod.POST, "/api/m2m/orders")
                .hasAuthority("SCOPE_orders.write")
            .anyExchange().denyAll())
        .build();
}

@Bean
@Order(2)
SecurityWebFilterChain browser(ServerHttpSecurity http) {
    return http
        .authorizeExchange(auth -> auth
            .pathMatchers(HttpMethod.GET, "/login", "/register").permitAll()
            .pathMatchers(HttpMethod.POST, "/register").permitAll()
            .pathMatchers(HttpMethod.POST, "/api/web/orders")
                .hasAuthority("ROLE_USER")
            .anyExchange().authenticated())
        .formLogin(Customizer.withDefaults())
        .csrf(Customizer.withDefaults())
        .build();
}
```

Here:

- `NoOpServerSecurityContextRepository` neither saves nor reads security contexts from `WebSession` in the machine chain. Still verify no custom `WebFilter` or gateway authenticates via cookies.
- The browser chain omits a restrictive `securityMatcher` to serve as fallback, with CSRF enabled.
- When an SPA with session cookies calls `/api/web/**`, POST requests must retrieve/send CSRF tokens matching the chosen `ServerCsrfTokenRepository`/handler.
- If you add an endpoint and forget its authorization rule, permissions still matter; `csrf.disable()` on the bearer chain does not automatically authorize new routes.

WebFlux is not immune to CSRF simply for being Reactive. Browsers can still send cookies. For WebSocket/SockJS, post-handshake messages require their own protection model—never assume the default HTTP CSRF matcher covers everything.

## 10. Adding Cross-Origin Browsers: CORS and Cookies Are Inseparable

Suppose the SPA runs at `https://app.example.test` and the API at `https://api.example.test`. These two origins are **cross-origin** even though they may be same-site. If the SPA sends auth cookies to the API, evaluate:

1. Do the cookie's `Domain`/`Path`/`SameSite`/`Secure` attributes allow the browser to send it to the API?
2. Does the frontend explicitly enable credentials mode on cross-origin `fetch`/HTTP client calls?
3. Does the backend restrict `Access-Control-Allow-Origin` to genuinely trusted origins without reckless wildcards?
4. Is `Access-Control-Allow-Credentials` enabled only when browser credentials are actually required?
5. Are `OPTIONS` preflights handled ahead of credential-requiring auth layers with valid methods/headers?
6. Is the CSRF token issued and transmitted in the expected header?
7. Could untrusted same-site subdomains initiate unwanted requests?

### 10.1. Example SPA Request

```javascript
// Illustrates an SPA using session cookies and a CSRF token.
// getCsrfToken() must retrieve the server-issued token per the real contract.
const token = await getCsrfToken();

await fetch("https://api.example.test/api/web/orders", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-TOKEN": token
  },
  body: JSON.stringify({ sku: "A42", quantity: 1 })
});
```

This snippet shows only how to **send** the token, not how to obtain it safely or complete CORS configuration. `credentials: "include"` tells the browser to attach policy-eligible cookies on cross-origin requests; it does not supply a CSRF token by itself. If the server expects a different header name, match the actual CSRF repository/handler.

### 10.2. Browser Bearer Headers Also Involve CORS, Not Cookie CSRF

If the SPA continues sending bearer headers, for instance:

```javascript
await fetch("https://api.example.test/api/m2m/orders", {
  method: "POST",
  headers: {
    "Authorization": "Bearer " + accessToken,
    "Content-Type": "application/json"
  },
  body: JSON.stringify({ sku: "A42", quantity: 1 })
});
```

if the backend accepts only bearer headers with no cookie fallback, ambient-cookie CSRF does not appear merely from calling via a browser. However, CORS preflight for `Authorization`/`Content-Type` may need configuration, and JavaScript-accessible access tokens must be defended against XSS and leaks.

**Never let the mere presence of an `Authorization` header waive CSRF on an endpoint that still authenticates via cookies.** The header might be invalid, and a custom filter might fall back to the session.

### 10.3. HSTS, CSP, HTTP Firewall, and Sessions

When opening web clients, evaluate alongside CSRF:

- **HTTPS + HSTS:** protects transport and reduces downgrade attacks; does not verify user intent.
- **CSP:** mitigates certain XSS exploitation paths, crucial when JS holds access tokens; configure explicitly and audit `script-src`/`connect-src`.
- **Security headers:** protect against MIME sniffing, clickjacking, and related risks per policy; different chains may emit different header sets.
- **HTTP firewall:** blocks unusual paths/methods/encodings; test context paths, reverse proxy rewrites, and forwarded-header trust boundaries.
- **Sessions:** manage session fixation, timeouts, logout, CSRF token lifecycles, cookie flags, and BFF/browser login sessions.
- **XSS:** CSRF tokens do not stop malicious same-origin scripts from calling APIs in the user's context. Invest in input/output handling, CSP, and minimizing token exposure.

These layers **complement** one another; none replaces a properly scoped CSRF policy.

## 11. Hybrid Migration Phase: The Hardest Risks to Spot

A typical migration unfolds like this:

1. Initially, the backend accepts only `Authorization: Bearer`.
2. A new web frontend begins setting an `ACCESS_TOKEN` cookie.
3. To keep mobile working, the backend updates its auth resolver to: **use bearer header if present, otherwise try the cookie**.
4. Meanwhile, the security chain keeps CSRF disabled because "the API used to be stateless."

Now, a browser request carrying a cookie without a bearer header authenticates successfully while CSRF remains disabled. If the endpoint mutates state, an attack vector has opened.

### 11.1. Fallback Anti-Pattern

```text
POST /api/orders
  |
  +-- Valid Authorization Bearer --> Authenticated
  |
  +-- Missing or invalid header --> Try ACCESS_TOKEN cookie
                                      |
                                      +-- Valid cookie --> Authenticated
                                                           (CSRF is disabled!)
```

Checking `getHeader("Authorization") != null` inside a CSRF matcher **does not prove** a valid bearer token. Even with a bad header, the server may fall back to the cookie during authentication. Never waive CSRF based on client-supplied headers or labels.

### 11.2. Safer Rollout Sequence

Prefer a **strangler-style migration** with separated routes:

| Phase | Machine-to-Machine API | Browser API | Policy to Enforce |
|---|---|---|---|
| Pre-migration | `/api/m2m/**` bearer-only | None yet | CSRF-off only inside machine chain |
| Preparation | Unchanged | Create `/api/web/**` session/cookie | Browser chain enables CSRF, token delivery, and authz |
| Pilot | Unchanged | Small browser cohort | Regression tests and telemetry for CSRF/CORS |
| Traffic shift | Still bearer-only | Gradually open to web clients | Zero cookie fallback allowed in machine chain |
| Completion | Bearer-only or planned deprecation | Official browser routes | Narrow/remove obsolete exemptions |
| Rollback | Keep bearer-only contract | Pause/revert UI per plan | **Never widen `csrf.disable()`** |

For legacy endpoints forced to accept both credentials, explicitly separate branches and retain CSRF on the cookie path. Splitting URLs/chains is far easier to control than verifying bearer-only auth ahead of conditional CSRF exemption, which is complex and fragile to filter ordering.

### 11.3. Rollback Must Never Lower Protection

If a new browser client hits 403s due to missing CSRF integration, never fix it by applying `csrf.disable()` across `/api/**`. Inspect token repository/header/session config, CORS, frontend requests, and chain selection. A quick workaround that lets browser POSTs succeed by dropping CSRF is a security regression.

## 12. Test Matrix for Storage and Client Changes

Suppose the system has:

- `POST /api/web/orders`: browser using session/cookie, CSRF enabled.
- `POST /api/m2m/orders`: mobile or bearer-only SPA, CSRF-off on dedicated chain.
- `POST /auth/refresh`: browser sending a refresh cookie.
- `POST /integrations/payment-events`: HMAC-signed webhook.

| Test | Input | Expected Outcome |
|---|---|---|
| Browser web POST missing token | **Valid** session cookie, no CSRF | Rejected by CSRF, typically 403 |
| Browser web POST invalid token | Valid session + invalid token | Rejected by CSRF |
| Browser web POST valid token | Valid session + valid token + permissions | Reaches business logic |
| Web POST with fake bearer header | Valid session, fake header, missing CSRF | Still rejected by CSRF if route accepts sessions |
| M2M POST valid bearer | Valid JWT with scope, no CSRF | Processed per permissions |
| M2M POST without bearer | **Valid** web session cookie only | **Rejected**; no cookie fallback |
| M2M POST bad bearer + valid cookie | Bad bearer, valid session | **Rejected**; no fallback |
| M2M POST missing scope | Valid JWT lacking scope | Rejected by authorization |
| Refresh POST missing CSRF | Valid refresh cookie | Rejected if refresh policy requires CSRF; no new token issued |
| Refresh POST valid token | Valid refresh cookie and valid CSRF | Proceeds to rotation/authz |
| Browser login/logout | Flow cookies/session | CSRF and session/token lifecycle verified |
| Webhook POST bad signature | No CSRF token, tampered body/signature | Rejected by verifier; no side effects |
| PUT to POST-only webhook | No CSRF token | Outside POST exemption |
| New web cross-origin call | Allowed origin, needed credentials/headers | Preflight + POST succeed per CORS/CSRF policy |
| Unlisted origin | CORS preflight or response | Denied improper CORS access |
| Path behind proxy/context path | Public URL and mapped app URL | Selects intended chain |
| Cookie JWT on still-CSRF-off chain | Valid cookie, tokenless POST | **Test must catch and block rollout** |

Never infer "CSRF works" from a 403 alone: missing permissions also return 403. Include positive tests with a valid CSRF token, authorized principal, and valid payload, verifying business side effects.

### 12.1. MockMvc: Ensuring the Browser Chain Enforces CSRF

Examples use `spring-security-test`, assuming Spring Security filters are wired into `MockMvc`, user `alice` has role `USER`, and `POST /api/web/orders` returns 201 for valid payloads.

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void browserPostWithoutCsrfIsForbidden() throws Exception {
    mockMvc.perform(post("/api/web/orders")
            .with(user("alice").roles("USER"))
            .contentType("application/json")
            .content("{\"sku\":\"A42\",\"quantity\":1}"))
        .andExpect(status().isForbidden());
}

@Test
void browserPostWithInvalidCsrfIsForbidden() throws Exception {
    mockMvc.perform(post("/api/web/orders")
            .with(user("alice").roles("USER"))
            .with(csrf().useInvalidToken())
            .contentType("application/json")
            .content("{\"sku\":\"A42\",\"quantity\":1}"))
        .andExpect(status().isForbidden());
}

@Test
void browserPostWithValidCsrfCanProceed() throws Exception {
    mockMvc.perform(post("/api/web/orders")
            .with(user("alice").roles("USER"))
            .with(csrf())
            .contentType("application/json")
            .content("{\"sku\":\"A42\",\"quantity\":1}"))
        .andExpect(status().isCreated());
}
```

Here `with(user())` is helpful to isolate CSRF and permissions on the browser chain. **Never use `with(user())` to test cookie fallback**, because it injects mocked authentication instead of testing whether the server reads real cookies.

### 12.2. MockMvc: Testing Bearer-Only Without CSRF Tokens

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;

@Test
void bearerPostWithMockJwtDoesNotNeedCsrf() throws Exception {
    mockMvc.perform(post("/api/m2m/orders")
            .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_orders.write")))
            .contentType("application/json")
            .content("{\"sku\":\"A42\",\"quantity\":1}"))
        .andExpect(status().isCreated());
}
```

`jwt()` is an **authentication-mocking** post-processor; it tests routing/authorization/CSRF, yet **does not prove** your decoder validates signatures, issuer, audience, and expiry. Pair it with integration tests using real signed JWTs or a controlled test issuer.

To prove **zero cookie fallback**:

1. Log in through the real session flow in tests.
2. Verify that session can access an authenticated browser endpoint.
3. POST to `/api/m2m/orders` **with only that valid cookie/session**, no bearer token.
4. Repeat with an invalid bearer token alongside that valid session.
5. Both must fail authentication; no order may be processed.

A random fake cookie proves nothing since it cannot authenticate in any chain.

### 12.3. WebTestClient: Verifying on Reactive

```java
import org.springframework.http.MediaType;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockJwt;

@Test
void reactiveBrowserPostWithoutCsrfIsForbidden() {
    webTestClient.mutateWith(mockUser("alice").roles("USER"))
        .post().uri("/api/web/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue("{\"sku\":\"A42\",\"quantity\":1}")
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void reactiveBrowserPostWithCsrfCanProceed() {
    webTestClient.mutateWith(mockUser("alice").roles("USER"))
        .mutateWith(csrf())
        .post().uri("/api/web/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue("{\"sku\":\"A42\",\"quantity\":1}")
        .exchange()
        .expectStatus().isCreated();
}

@Test
void reactiveBearerPostDoesNotNeedCsrf() {
    webTestClient.mutateWith(mockJwt().authorities(
            new SimpleGrantedAuthority("SCOPE_orders.write")))
        .post().uri("/api/m2m/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue("{\"sku\":\"A42\",\"quantity\":1}")
        .exchange()
        .expectStatus().isCreated();
}
```

Add a test sending a valid browser `WebSession` to the bearer-only route **without a bearer token** to verify `NoOpServerSecurityContextRepository` and custom WebFilters reject cookie fallback. Test invalid/valid CSRF tokens on browser routes, and test login/logout/refresh with real fixtures.

### 12.4. Browser and CORS Testing

Supplement server integration tests with browser testing whenever origins or cookie policies change:

- An SPA from an allowed origin can fetch the CSRF token and POST with a valid token.
- A tokenless POST with a valid session cookie is rejected with zero side effects.
- CORS preflight from an allowed origin works for the required methods/headers.
- Unlisted origins are denied improper CORS read/request privileges.
- Test requests from other origins/subdomains under relevant cookie configurations; do not rely solely on a cookie happening not to be sent in one particular test case.
- Verify login/logout and refresh-token rotation across expired cookies and session transitions.

Run these tests in staging environments with test accounts/data while respecting browser policies. Never test attacks against systems you do not own.

## 13. Diagnosing Issues When Adding Browsers or Changing Storage

### 13.1. New SPA POST Gets 403 "Invalid CSRF token"

If the API now accepts session/access cookies, a 403 may be working defense when the SPA fails to send a token. Check:

1. Did the request enter the **browser chain** or mistakenly hit the bearer chain?
2. Is a valid auth cookie/session present in the request?
3. Where is the CSRF token issued, and does a deferred token repository require loading/initializing it?
4. Is the frontend sending the right header name and raw/masked value matching `CsrfTokenRequestHandler`?
5. Was the token cleared or rotated after login/logout?
6. Does CORS preflight allow the CSRF header?

Never "fix" this with `csrf.disable()` across `/api/**`.

### 13.2. Mobile Worked Before, Now Gets 403 CSRF After Migration

Mobile routes may have been intercepted by the browser fallback ahead of the bearer chain, or matchers shifted when adding the SPA. Inspect `@Order` and `securityMatcher`, post-gateway-rewrite URLs, servlet mappings, and WebFlux base paths. Fix chain selection; never turn off browser CSRF.

### 13.3. Bearer-Using SPA Redirected (302) to Login Form

The request likely hit the form-login chain instead of the resource server, or the bearer decoder/entry point is misconfigured. Inspect tokens, routes, security chains, and authentication entry points. Never add `permitAll` just to suppress redirects.

### 13.4. Cookie-Only Call to Bearer API Succeeds

Critical red flag: a JWT resolver is reading cookies, session fallback is active, or a gateway injects cookie-derived identity. With CSRF off on the bearer chain, browser requests authenticate without a CSRF token. Split routes, strip the fallback, and add regression tests before rollout.

### 13.5. Login or Refresh Fails with CSRF Error Despite Public Form

`permitAll` does not turn off CSRF. If a browser endpoint mutates state, supply a valid CSRF token rather than granting broad exemptions. For refresh cookies, review refresh-endpoint CSRF and token rotation separately.

### 13.6. CORS Fails While curl Still Succeeds

`curl` is not bound by browser CORS. `OPTIONS` preflights and browser rules can fail ahead of the real POST. Check `Access-Control-Allow-Origin`, allowed methods, allowed headers, credential policies, and where CORS is registered. Never treat CORS errors as grounds to disable CSRF.

### 13.7. Cookies Stop Being Sent After Changing Domains

Check `SameSite`, `Secure`, `Domain`, `Path`, scheme, credentials mode, and browser third-party cookie restrictions. Ensure widening cookie scope does not expose other subdomains unintentionally. Even if a browser omits cookies in one test, ensure the API server safely protects cases where cookies **can** be sent.

### 13.8. CSP, HSTS, Headers, or HTTP Firewall Confused with CSRF

CSP and security headers serve distinct goals; HSTS governs HTTPS; the HTTP firewall can block unusual URL encodings ahead of CSRF matchers. A 403 or 400 alone never proves CSRF caused it. Check filters/chains, logs, post-proxy URLs, and valid-token control tests.

## 14. Scenario Exercise: Same API, Adding Browser and BFF

A platform initially has native apps calling:

```text
POST /api/orders
Authorization: Bearer <access-token>
CSRF: disabled in chain /api/**
```

Soon the development team wants:

- An SPA storing access tokens in `localStorage` and attaching bearer headers.
- An admin web app using `HttpOnly` session cookies.
- Certain legacy API routes switched to read JWTs from cookies for integration convenience.
- A BFF storing access tokens server-side, with browsers calling the BFF via cookies.
- Refresh tokens placed in `HttpOnly` cookies.

**Question:** Which cases change CSRF requirements? What routing and tests are needed?

**Answer Analysis:**

1. The SPA storing access tokens in `localStorage` while **still sending bearer headers** to a bearer-only API may not require CSRF for that API. However, audit XSS/CSP and persistent token exposure to malicious scripts.
2. The admin web app using session cookies **must enforce CSRF** on POST/PATCH/DELETE alongside proper admin authorization.
3. Moving JWTs into cookies read by the backend for auth introduces ambient credentials; **CSRF must not stay disabled** merely because the token is still a JWT.
4. The cookie-authenticated browser-facing BFF needs CSRF and session management. Downstream APIs behind the BFF using internal bearer/mTLS may skip CSRF if they truly accept no cookies.
5. `POST /auth/refresh` using refresh cookies needs its own CSRF and token-rotation evaluation; bearer headers on business APIs do not exempt the refresh route.
6. Never keep `/api/**` serving cookie-based web routes with `csrf.disable()`. Split bearer-only `/api/m2m/**` and browser `/api/web/**`, add a CSRF-enabled fallback chain, and use exact method/path matchers for webhooks.
7. Test valid cookie-only rejection on bearer APIs, missing/invalid/valid CSRF on web POSTs, rejection of tokenless cookie-JWT POSTs, cross-origin CORS/preflights, and refresh/logout lifecycles.

**Exercise takeaway:** Any change causing the server to accept **browser-auto-sent credentials** must trigger a CSRF review—even on the same route, same JWT format, or same downstream business service.

## 15. Pre-Merge Change Review Checklist

- [ ] Token storage, HTTP transport, and every server-accepted authentication path are documented.
- [ ] Access tokens, refresh tokens, session cookies, and CSRF tokens are clearly distinguished without mixing terms.
- [ ] Switching bearer header → cookie (session or JWT) enforces CSRF on unsafe methods.
- [ ] JWTs in cookies are never treated as bearer-only merely because the backend is stateless.
- [ ] SPAs using memory/`localStorage`/bearer headers are reviewed separately for XSS/CSP, CORS, and token lifecycles.
- [ ] Cookie-based refresh/login/logout endpoints are audited independently, even when business APIs are bearer-only.
- [ ] BFF browser-facing routes enforce CSRF rather than relying on downstream bearer tokens.
- [ ] The first security chain matching each request is verified, with an appropriate fallback.
- [ ] No cookie-authenticated endpoint hits a `csrf.disable()` chain or ignored matcher.
- [ ] Zero cookie/session/Basic fallback exists in bearer-only chains, backed by negative tests using valid sessions.
- [ ] `SameSite`/`Secure`/`HttpOnly`/`Domain`/`Path` and cookie lifetimes match architecture needs.
- [ ] CSRF repositories and request handlers match the frontend, especially raw/masked tokens and post-login/logout lifecycles.
- [ ] CORS origin allowlists, methods, headers, preflights, and credentials are verified in real browsers.
- [ ] CSP, HSTS, security headers, HTTP firewall, sessions, and reverse proxies are reviewed in their proper roles.
- [ ] Tests cover browser POSTs with missing/invalid/valid CSRF tokens using **valid** sessions/cookies.
- [ ] Tests cover bearer-only valid/invalid/missing-scope JWTs and cookie-only/bad-bearer+cookie cases.
- [ ] Tests cover CSRF on refresh, login/logout, GraphQL mutations, and multipart uploads where applicable.
- [ ] Tests cover lookalike chains/paths, post-proxy paths, and `OPTIONS` preflights.
- [ ] A single 403 is never taken as sole proof; positive tests verify actual business side effects.
- [ ] Migration/rollback plans never rely on disabling CSRF across all APIs to bypass integration errors.
- [ ] Every CSRF exemption has an owner, verifiable rationale, and re-evaluation triggers when clients or storage change.

**Remember:** **CSRF risk changes whenever credentials shift from something clients explicitly attach to something browsers can auto-send and backends accept.** Moving tokens to cookies, adding SPAs/BFFs, or mixing cookies with bearer auth requires re-evaluating **method + route + security chain + token repository + actual authentication behavior**. Keep bearer-only boundaries isolated, enforce CSRF on browser-cookie routes, and test the entire transition across both Servlet and Reactive stacks.
