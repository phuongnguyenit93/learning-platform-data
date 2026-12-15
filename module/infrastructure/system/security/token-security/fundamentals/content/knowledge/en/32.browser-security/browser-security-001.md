# Cookie-based tokens and CSRF in browser security

## 1. The problem: cookies travel automatically with HTTP requests

In OAuth 2.0/OpenID Connect (OIDC), the **Authorization Server** issues an access token and may issue a refresh token; the **Resource Server** (API) validates the token to make access decisions. The browser, however, has its own mechanism: **cookies** are stored by host/domain scope, path, and browser policy, and are then automatically sent on matching requests.

This difference creates an important risk:

- With an `Authorization: Bearer <token>` header actively added by application code, the browser generally does not automatically attach a bearer token to a form from another website.
- With a token or session ID placed in an **authentication cookie**, the browser may automatically send the cookie when the user is directed to a matching URL, even when the request is initiated from another page (depending on `SameSite` and cookie policies).
- If the server sees a valid cookie and immediately performs a data-modifying action, an attacker can cause **Cross-Site Request Forgery (CSRF)** even without reading the cookie.

**CSRF** occurs when an attacker causes a logged-in user's browser to send an unintended request to a trusted application. CSRF primarily exploits **ambient authentication attached automatically to requests**, without requiring the attacker to know the token value.

For example: a user is logged in at `https://bank.example`. Another website causes the browser to send an email change command to `https://bank.example/account/email`. If the browser sends the session cookie and the backend has no CSRF protection, the operation may succeed with the user's privileges.

**Lesson objectives:** understand how cookies are used in token security systems; design `HttpOnly`, `Secure`, `SameSite`, and cookie scoping; prevent CSRF with tokens/origin policies; coordinate OAuth `state`/OIDC `nonce`, PKCE, token storage, refresh token rotation, and `scope`/`aud` validation.

## 2. What is a cookie-based token?

The phrase **cookie-based token** is often used inconsistently. Three architectures must be distinguished:

| Architecture | What does the cookie contain? | Who holds the OAuth tokens? | Benefits | Main risks |
| --- | --- | --- | --- | --- |
| **Server-side session/BFF** | Random session ID, typically `HttpOnly` | Backend/BFF holds access and refresh tokens | Limits OAuth tokens reaching the browser; easier session management | CSRF on the session cookie; XSS can still issue commands within the session; session store must be protected |
| **JWT/access token in cookie** | Access token may be a JWT or opaque token | Browser holds the cookie; server reads the token from the request | May reduce session management work depending on design | Token is auto-sent to matching domain/path, CSRF; token exposure via cookies/logs; offline JWT revocation requires design |
| **Bearer token in JavaScript** | Cookie may contain no API credential | JS holds the access token (e.g., in memory) and sets `Authorization` explicitly | Not automatically attached to cross-site forms | XSS can read/abuse the token; every endpoint must still be protected per threat model |

**A session ID is also a type of bearer credential.** If someone else obtains a valid session ID and the server has no additional binding, they can hijack the session. However, a session ID is **different** from an OAuth access token and **different** from a CSRF token.

A BFF (Backend For Frontend) is often a suitable choice for a web app with a backend: the browser receives a session cookie; the BFF holds the OAuth tokens on the server, performs session/CSRF/authorization checks, and then calls the API on behalf of the browser.

```mermaid
sequenceDiagram
    autonumber
    participant U as Browser
    participant B as BFF / Web Backend
    participant A as Authorization Server / OP
    participant R as Resource Server
    U->>B: Start login
    B->>A: Authorization Code + PKCE, state, nonce (OIDC)
    A-->>B: Callback containing code and state via browser
    B->>A: Exchange code for tokens at token endpoint
    A-->>B: Access token, possibly refresh token/ID Token
    B->>B: Verify tokens, store tokens server-side
    B-->>U: Set-Cookie session ID HttpOnly; Secure; SameSite
    U->>B: POST /orders with cookie + CSRF token
    B->>B: Verify session, CSRF, business authorization
    B->>R: Send access token to API matching aud/scope
    R-->>B: Result
    B-->>U: Application response
```

Key separation point: a **CSRF token** proves that a state-changing request came from an application-authorized interaction flow; an **OAuth access token** grants permission to call an API; an **ID Token** conveys the authentication result to the OIDC client; a **refresh token** is used to obtain new tokens. Do not substitute one value for another.

## 3. How does CSRF happen?

Suppose an application has an email-change endpoint:

```http
POST /account/email HTTP/1.1
Host: bank.example
Cookie: __Host-session=valid-session-id
Content-Type: application/x-www-form-urlencoded

email=new@example.com
```

A malicious page on another origin can contain a form:

```html
<!-- Illustrative example of a forged request on an attacker-controlled website. -->
<form action="https://bank.example/account/email" method="POST">
  <input type="hidden" name="email" value="attacker@example.net">
  <button type="submit">View offer</button>
</form>
```

If the user triggers the form and the browser **is allowed to send** the session cookie to `bank.example`, the server can receive a request carrying a valid identity. The attacker does not necessarily need to read the response: **having the side effect executed is enough to cause harm**.

However, actual cookie policies must be considered. Cookies with `SameSite=Lax` or `Strict` are typically not sent on a standard cross-site POST; cookies with `SameSite=None; Secure` can be sent (still subject to browser third-party cookie policies). Therefore, the example only succeeds if credential-sending conditions are met **and** the server lacks appropriate CSRF defenses.

### Why is CORS not enough?

**CORS** determines when JavaScript on another origin is allowed to read a cross-origin response and, in many cases, whether a request passes a **preflight**. A standard HTML form can send certain types of cross-origin requests without a CORS preflight. CORS is not a server business-authorization enforcer.

Do not conclude that "an API without CORS enabled has no CSRF." The server must protect state-changing requests **even when the attacker cannot read the result**.

### Why is `HttpOnly` not enough?

`HttpOnly` prevents JavaScript from reading the cookie via `document.cookie`, but it does not stop the browser from sending the cookie on matching requests. It reduces the ability to directly extract the token via XSS; it does **not** prove the request was a voluntary user action.

## 4. Understanding cookie attributes properly

Example response setting a session cookie:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=opaque-random-session-id; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
Cache-Control: no-store
```

| Attribute | Role | Limitations to remember |
| --- | --- | --- |
| `Secure` | Sends cookie only over secure connections per browser rules | Does not by itself prevent XSS, CSRF, or server-side cookie leaks; deploy production over HTTPS |
| `HttpOnly` | Prevents standard JavaScript from reading/modifying the cookie via APIs like `document.cookie` | Browser still auto-attaches the cookie to requests; XSS can still issue commands within the session |
| `SameSite=Strict` | Strictly restricts sending the cookie in cross-site contexts | May disrupt navigation flows from the AS/OP or external links back to the application |
| `SameSite=Lax` | Typically allows the cookie on top-level cross-site navigations using safe methods such as GET, restricts cross-site POST | Does not stop **same-site attacks from another subdomain**; GET endpoints with side effects remain dangerous |
| `SameSite=None; Secure` | Allows sending in cross-site contexts when browser support/policy permits | Increases CSRF surface, typically requires anti-CSRF tokens and Origin checks; third-party cookies may be blocked |
| `Domain` omitted | Creates a **host-only cookie**, scoped only to the cookie-setting host | Does not turn Path into a security boundary; subdomains and host must still be controlled |
| `Domain=example.com` | Can share the cookie with matching hosts/subdomains | Broadens the cookie recipient scope, increasing cookie-tossing/subdomain-confusion risk |
| `Path=/` | Path scope for which the browser attaches the cookie | `Path` is a cookie-sending rule, **not a security isolation boundary** between apps on the same origin |
| `Max-Age`/`Expires` | Limits how long the browser stores the cookie | Does not replace server-side session expiration or access token `exp` |
| `__Host-` prefix | On supporting browsers, requires `Secure`, `Path=/`, and **no `Domain`** | Clarifies host ownership; does not automatically prevent CSRF |

**Site differs from origin.** In modern SameSite policy, "site" is typically based on scheme and registrable domain. For example, `https://app.example.com` and `https://evil.example.com` have different **origins** but can still be **same-site**. If an attacker controls a subdomain, `SameSite=Strict`/`Lax` does not automatically protect the application from all requests originating from that subdomain. **Exact Origin checks** and CSRF tokens remain necessary.

Do not rely on "browsers default to Lax" when the `SameSite` attribute is omitted: some browsers have compatibility exceptions, such as a short window right after a cookie is newly set. Set the attribute explicitly and test across the browsers your product supports.

In OAuth callbacks:

- Authorization Code Flow using a top-level **GET** navigation callback is typically compatible with `SameSite=Lax` session cookies.
- If using OIDC `response_mode=form_post`, the callback is a cross-site **POST**; a `Lax` cookie may not be sent, breaking lookup of the `state` transaction by session. Design a compatible flow and accurate CSRF defenses rather than disabling protection across the entire application.
- `SameSite=Strict` may not fit all OAuth paths, email links, or external navigations.

## 5. Core CSRF mitigation strategies

### 5.1. Synchronizer token pattern (recommended with server-side sessions)

The server generates a **random, unpredictable** CSRF value and associates it with the login session. The legitimate UI receives that value via HTML content or a protected same-origin endpoint, and sends it back in a form field or request header for protected operations. The server compares the received token against the token bound to the session.

```mermaid
sequenceDiagram
    participant U as Same-origin Browser
    participant S as Session-backed Backend
    participant X as Cross-origin Website
    U->>S: GET /settings with session cookie
    S-->>U: HTML containing session-bound CSRF token
    U->>S: POST /settings + cookie + CSRF token
    S->>S: Verify session, CSRF, and business authorization
    S-->>U: 200 OK
    X->>S: POST /settings (may carry cookie, lacks valid token)
    S-->>X: 403 Forbidden
```

Because an attacker on another website generally cannot read protected same-origin content to obtain the CSRF token, the forged request lacks the required proof. This defense depends on **the same-origin policy, a secure CORS policy, and XSS prevention**: if an attacker has XSS in the application, they can read the CSRF token or issue valid requests.

Implementation requirements:

1. Generate the token using a **CSPRNG**; do not use timestamps, sequential IDs, emails, or predictable strings.
2. Bind the token to the **exact session/authentication context**; rotate or reissue it per policy when the login session changes, and reject tokens from another session.
3. Enforce it on **all state-changing endpoints** using cookie auth, including POST/PUT/PATCH/DELETE, password changes, adding payment methods, logout, and any poorly designed GET endpoint with side effects (fix the GET endpoint).
4. Read the token from a **form field or custom header**; do not treat the mere presence of a token in an auto-sent cookie as sufficient.
5. Missing/invalid/expired token ⇒ **403 or equivalent security error**, without executing the operation.
6. Do not log CSRF tokens in URLs/logs; avoid pages containing tokens being publicly cached.

A CSRF token **is not an access token** and does not need to be sent to a Resource Server as a credential. It validates request legitimacy at the browser → web backend/BFF boundary.

### 5.2. Double-submit cookie pattern

For architectures without a server session store dedicated to CSRF, the application can generate a token value readable by the frontend, have the frontend resend that value in a **separate header**, and have the server verify it. However, a "naive double-submit" that merely compares two client-supplied values can be exploited if an attacker can set or overwrite cookies on a related domain.

A stronger approach is a **signed double-submit token bound to the session** (session-bound, using HMAC with a server key). The server verifies the signature and that the token belongs to the current session; the signing key is never sent to the browser. Do not reuse a JWT signing key or an OAuth bearer token as a CSRF token without explicit design, key separation, and scoping.

### 5.3. Origin, Referer, and Fetch Metadata checks

Apply defense-in-depth layers:

- For state-changing requests, if an `Origin` header is present, verify an **exact origin match** against an allowlist (scheme, hostname, and port). Do not use suffix or substring matching alone.
- If `Origin` is absent and a fallback is needed, check `Referer` under an explicit policy; account for privacy settings, proxies, and missing-header cases. Do not automatically accept every request missing both.
- The `Sec-Fetch-Site` header helps identify `cross-site`, `same-site`, `same-origin`, or `none` sources. Requests marked `cross-site` with side effects outside explicitly permitted flows can be rejected. This header is only an additional defense layer and may be missing in some clients.
- Do not allow all origins via CORS with credentials. When supporting multiple frontends, match against an **explicit origin allowlist** per environment.

Header-check exceptions required by the product (such as OAuth callbacks) must be explicitly designed; do not disable CSRF globally because one endpoint requires special handling.

### 5.4. SameSite and custom headers as defense-in-depth layers

`SameSite` helps browsers restrict sending credentials in many contexts, while requiring a custom header for JSON requests can trigger a preflight on cross-origin calls. **Do not rely solely on these two mechanisms**: browsers differ; an application might inadvertently accept `text/plain`, form POSTs, method overrides, state-changing GET endpoints, or same-site subdomains.

A solid mechanism typically combines **session-bound CSRF tokens + sound Origin/Fetch Metadata checks + SameSite + restricted CORS**.

## 6. Java/Spring Security example with session cookies and CSRF

### 6.1. SecurityFilterChain configuration

Spring Security 6+ example for a web application with OAuth2 Login. The CSRF filter is **kept enabled** by default; check your actual configuration because each application has different endpoints and session policies.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SecurityConfig {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/assets/**", "/error").permitAll()
                .anyRequest().authenticated())
            .oauth2Login(Customizer.withDefaults())
            .csrf(Customizer.withDefaults()); // Keep CSRF for state-changing requests

        return http.build();
    }
}
```

Spring Security provides built-in CSRF protection for web sessions. In production systems you must configure the authorization request repository, session fixation protection, cookie policy, and logout handling appropriately; the code above illustrates **not disabling CSRF**.

### 6.2. Server-rendered forms

With a template engine supporting Spring Security, a data-modifying form should submit the CSRF field generated by the framework. Thymeleaf example:

```html
<form th:action="@{/profile/email}" method="post">
  <label>New email
    <input type="email" name="email" required>
  </label>
  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">
  <button type="submit">Save</button>
</form>
```

In some configurations, Thymeleaf/Spring automatically injects the CSRF field into forms; choose **one** proper integration approach so duplicate fields are not emitted. The server must still validate CSRF before performing changes and enforce session-based authorization.

### 6.3. Fetch API sending a CSRF header

For same-origin rendered applications, the server can place the CSRF token into meta elements protected by the same-origin policy:

```html
<meta name="_csrf" th:content="${_csrf.token}">
<meta name="_csrf_header" th:content="${_csrf.headerName}">
<script>
async function updateEmail(newEmail) {
  const token = document.querySelector('meta[name="_csrf"]').content;
  const headerName = document.querySelector('meta[name="_csrf_header"]').content;

  const response = await fetch('/api/profile/email', {
    method: 'POST',
    credentials: 'same-origin',
    headers: {
      'Content-Type': 'application/json',
      [headerName]: token
    },
    body: JSON.stringify({ email: newEmail })
  });

  if (!response.ok) throw new Error('Request rejected');
}
</script>
```

When a token is placed in the DOM, **XSS can read it**. CSRF tokens prevent other websites from sending forged requests; they do not replace XSS prevention. For SPAs and Spring Security versions using XOR/deferred CSRF token protection, use the token retrieval and rotation approach matching the framework integration, especially after login/logout; do not disable CSRF to "fix a 403 error."

### 6.4. Session cookie

Example building a `Set-Cookie` header via Spring's API for a **server-managed random session ID**, not a raw OAuth access token:

```java
import java.time.Duration;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseCookie;
import jakarta.servlet.http.HttpServletResponse;

public void setAppSessionCookie(
        HttpServletResponse response, String serverSessionId) {

    ResponseCookie cookie = ResponseCookie.from("__Host-session", serverSessionId)
        .httpOnly(true)
        .secure(true)
        .sameSite("Lax")
        .path("/")
        .maxAge(Duration.ofMinutes(30))
        .build();

    response.addHeader(HttpHeaders.SET_COOKIE, cookie.toString());
}
```

This is a cookie creation example and **does not replace** complete session management. In a Spring Session or servlet container application, configure cookies through the container/framework mechanism to avoid two parallel session-issuing sources. Server-side session lifetime must be managed independently of the browser's `Max-Age`.

## 7. OAuth/OIDC: application CSRF vs. login CSRF

OAuth/OIDC has dedicated mechanisms to protect authentication redirect flows:

| Mechanism | What question does it answer? | What does it NOT replace? |
| --- | --- | --- |
| OAuth `state` | Does this authorization callback belong to an initiated transaction and browser session? | CSRF tokens for state-changing POST operations inside the application |
| OIDC `nonce` | Was this ID Token issued for the exact initiated authentication request? | `state` and form/API CSRF checks |
| PKCE `code_verifier` | Does the party exchanging the authorization code hold the secret committed via `code_challenge`? | CSRF tokens for cookie auth, or refresh token protection |
| `iss` / `aud` / `exp` / `scope` | Does the token have the right issuer, audience, validity window, and permissions? | Proving that a cookie-backed request was an intentional user action |
| Session cookie + CSRF token | Does the state-changing request carry the right session and anti-CSRF proof? | OAuth token verification, issuer checks, and authorization |

**Login CSRF** can cause a victim to be logged into an attacker-chosen account or complete the wrong transaction. The client must generate a random `state`, bind it to the transaction/session, and **consume it once**; if it does not match, reject the callback before exchanging the code.

Key notes:

- For a `GET /login/oauth2/code/...` callback, `state` validation and OAuth client issuer binding normally apply. This GET endpoint has different characteristics from application data-modifying POST endpoints.
- With OIDC `response_mode=form_post`, the callback can be a cross-site POST. If the CSRF filter cannot accept a standard form token there, configure special handling/an exception **only for the registered callback** and ensure full `state` verification. Avoid global `csrf.disable()`.
- For login/logout using session cookies, account for `SameSite` at every redirect step; misconfigured cookies can prevent finding the session holding the `state` transaction.
- After authentication, rotate the session ID to mitigate **session fixation**; clear used OAuth transactions, and do not place `code`, access tokens, or refresh tokens in return URLs.

## 8. Refresh tokens and cookies: specific risks

A **refresh token** typically lives longer than an access token, so exposure can extend unauthorized access. Placing a refresh token in an `HttpOnly` cookie can reduce direct JavaScript reading, but the browser can still **automatically send the cookie** to a matching refresh endpoint.

If the frontend calls `POST /auth/refresh` relying on a refresh cookie, treat it as a sensitive endpoint:

1. Enforce an appropriate CSRF policy, Origin checks, and a CORS allowlist if called cross-origin.
2. Use refresh token rotation and **reuse detection** per AS capabilities, or sender-constrained refresh tokens where appropriate.
3. Restrict the cookie scope; avoid accidentally sending the refresh token to every API path. When the architecture allows, have the BFF hold the refresh token entirely server-side.
4. Do not log `Cookie`, `Set-Cookie`, refresh tokens, or token responses.
5. On logout, revoke the server-side session and corresponding tokens/grants; clear the browser cookie using the required matching scope attributes.
6. Do not rely on the access token `exp` to infer refresh token protection lifetimes: those are two separate lifecycles.

**Relation to replay:** if a bearer refresh token is stolen, an attacker can request new access tokens. Rotation/reuse detection helps detect some cases, but does not guarantee preventing all uses prior to detection. Sender-constrained tokens (DPoP/mTLS) can require proof of key; if the client machine and key are also compromised, abuse is still possible.

## 9. Cross-origin SPA, CORS, and cookies

A frontend at `https://app.example.com` calling an API at `https://api.example.com` is **cross-origin**, even though the two hostnames may be **same-site**. When authenticating with cookies, evaluate fetch/XHR `credentials`, cookie scoping, and CORS policy.

Example frontend explicitly sending cookies on a cross-origin request:

```javascript
await fetch('https://api.example.com/profile', {
  method: 'POST',
  credentials: 'include',
  headers: {
    'Content-Type': 'application/json',
    'X-CSRF-Token': csrfTokenFromApprovedFlow
  },
  body: JSON.stringify({ displayName: 'New Name' })
});
```

Conditions for this flow to work **and be safe**:

- The API allows the exact origin `https://app.example.com` and returns `Access-Control-Allow-Credentials: true` when required; do not combine credentialed responses with wildcard `Access-Control-Allow-Origin: *`.
- The cookie is set with an appropriate host/domain/path and `SameSite`; if truly cross-site, `SameSite=None; Secure` may be needed, though some browsers restrict third-party cookies.
- The server validates a **CSRF token bound to the exact session**, checks Origin/Fetch Metadata per policy, and enforces operation authorization.
- The frontend retrieves the CSRF token only from a trusted source. Do not assume a token can be read from an `HttpOnly` session cookie.
- If untrusted subdomains exist, the specific origin is a more useful boundary than the same-site concept.

**Preflight is not authentication.** A cross-origin request with a custom header may be preflighted, but the server must still validate authorization/CSRF on the actual request, and must not accept alternative form content types as a bypass on the same sensitive endpoint.

## 10. Token theft, XSS, and CSRF: three related but distinct risks

| Scenario | What the attacker needs | Role of defenses |
| --- | --- | --- |
| **CSRF** | Victim has a session/cookie auto-attached to requests; attacker triggers browser actions | CSRF token + Origin/Fetch Metadata + SameSite; backend authorization |
| **XSS** | Malicious script executes directly inside the application origin | Escaping/sanitization, CSP, dependency hygiene, reduced frontend privilege; CSRF token can be read/abused |
| **Token theft** | Obtains token/session ID/key for reuse | Secure storage, TLS, no token logging, short lifetime, revocation, DPoP/mTLS where appropriate |
| **Session fixation** | Forces victim to use a session ID chosen or known by the attacker | Rotate session ID after login/privilege elevation; reject unissued/invalid IDs |
| **Login CSRF** | Binds an OAuth response from the wrong transaction into the victim's browser | Session/issuer-bound `state`, PKCE, OIDC `nonce` where applicable |
| **Replay after token leak** | Holds a valid bearer token or also possesses the PoP key | Validate `aud`/`scope`/expiry, sender constraint, refresh rotation, and revocation |

Even when a session cookie sets `HttpOnly; Secure; SameSite=Strict`, **XSS can send fetch requests to same-origin endpoints using the existing session**. Therefore, never promise that a cookie attribute completely neutralizes XSS or an attacker who controls the client machine.

## 11. Architecture analysis examples

### Scenario A: Web BFF with a session cookie

An admin application uses OAuth2 Login, the BFF stores access tokens in a server store, and the browser holds a `__Host-session` cookie. The user clicks "add member" via `POST /teams/123/members`.

**Required design:**

- The BFF validates the session and the form/API CSRF token, checks the user's permission on team 123, and only then calls the Resource Server with the appropriate access token.
- The RS checks `iss`, `aud`, `exp`, and `scope`/permission; never use an ID Token in place of an access token.
- Do not place access tokens, refresh tokens, or session IDs in HTML, URLs, or logs.
- Expired/logged-out sessions are invalidated on the backend; refresh tokens are stored/revoked per AS policy.

If an attacker creates a POST form on another site, requests missing a valid CSRF token must be blocked even if the browser sends the cookie.

### Scenario B: Access JWT placed directly in a cookie

The backend reads an `access` cookie containing a JWT and uses it as the API credential.

A request modifying an order may send the JWT automatically in `Cookie`, so CSRF protection is still required due to cookie behavior. In addition, the backend must verify the signature (or use proper profile-compliant token validation), `iss`, `aud`, expiry, scope, and order permissions. `SameSite` is only a supplement and does not replace all CSRF defenses.

If the JWT is leaked, a valid signature does not prove the presenter is the original subject. For offline-verified JWTs, immediate revocation may require a denylist, shorter token lifetimes, or an additional state-checking mechanism.

### Scenario C: SPA using an in-memory bearer token

The SPA keeps the access token in memory and adds `Authorization: Bearer ...` via JavaScript. A cross-site form normally cannot attach that bearer header automatically, so **direct CSRF risk on an API accepting only the bearer header** can be lower. However, XSS on the SPA origin can read the token or issue bearer requests, and any remaining cookie-authenticated endpoints (login session, refresh, logout, account management) still require corresponding protection.

Architectural choices must be based on the actual attack surface, rather than concluding "in-memory SPA is always safer than BFF" or vice versa.

## 12. Practical testing

| Test | Expected result |
| --- | --- |
| State-changing POST without CSRF token | 403, no side effect created |
| POST with another session's token or forged token | 403, no side effect created |
| Valid POST with session + CSRF + sufficient permissions | Succeeds |
| Cookie from another browser with old CSRF token | Rejected |
| Cross-site form POST from disallowed origin | Rejected or lacks cookie per policy; backend still protects |
| Request from same-site but **different** untrusted origin subdomain | Rejected if lacking valid CSRF and origin policy |
| GET `/delete?id=123` or GET with side effects | Must not exist; migrate to a CSRF-protected operation |
| Logout, permission reset, cookie-based refresh token | Requires appropriate protection; rejects forged requests |
| OAuth callback with invalid/missing/reused `state` | Rejected before code exchange/session creation |
| OIDC `form_post` callback under actual cookie policy | Works properly while still checking state/issuer/nonce per flow |
| CORS with unknown origin sending credentials | Does not grant response read access; rejects policy-violating mutations |
| Cookie `Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain` | Matches policy; `__Host-` has no Domain declared |
| CSRF token or raw OAuth token in logs/URLs | Absent |
| Session ID before and after login | Rotated to prevent session fixation |
| Expiry/logout/refresh token reuse | Session and tokens/grants handled per policy |

Spring Security integration tests with `spring-security-test` can verify endpoints with/without CSRF. Illustrative example:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

// Missing CSRF case: assumes an authenticated session is already present.
mockMvc.perform(post("/api/profile/email")
        .with(authenticatedUser())
        .param("email", "new@example.com"))
    .andExpect(status().isForbidden());

// With CSRF case: also verify permissions and that data updates properly.
mockMvc.perform(post("/api/profile/email")
        .with(authenticatedUser())
        .with(csrf())
        .param("email", "new@example.com"))
    .andExpect(status().isOk());
```

`authenticatedUser()` here is a **hypothetical test helper** supplying an authenticated user; it is not a default Spring Security API. In a real project, use `user("alice")`/`oidcLogin()` or the appropriate auth helper and assert the business outcome. Do not write tests that merely mirror configuration; verify that forged requests are rejected **and no data changes occur**.

## 13. Common implementation mistakes

1. **Disabling CSRF globally** because an OAuth POST callback or an API test returned 403. Inspect the specific endpoint, request type, and state/CSRF mechanism.
2. **Putting an access token in a cookie and treating it like an actively sent bearer header.** Cookies are auto-attached by the browser per policy, so a CSRF threat model applies.
3. **Believing `HttpOnly` prevents CSRF.** This attribute only reduces JS's ability to directly read the cookie.
4. **Believing `SameSite=Strict` blocks all untrusted requests.** Same-site cross-origin subdomains remain an attack vector, and site policy does not replace authorization.
5. **Using a global static CSRF token**, or reading the CSRF token from the same cookie an attacker can overwrite and merely comparing the two values.
6. **Allowing `Access-Control-Allow-Origin: *` with credentials**, or reflecting Origin arbitrarily without an allowlist.
7. **Reading JSON while still accepting fallback form-urlencoded/text/plain** for the same sensitive command without CSRF verification.
8. **Blocking only POST** while leaving GET with side effects, or allowing method overrides without rechecking after method conversion.
9. **Using OAuth `state` as the CSRF token for all application requests.** The two values have different scopes and lifecycles.
10. **Believing CSRF tokens protect against XSS.** Scripts in the origin can grab the token or directly drive requests.
11. **Omitting `aud`/`scope` validation on the Resource Server**, assuming an authenticated session cookie suffices for API authorization.
12. **Logging full Cookie/Set-Cookie/Authorization headers** or leaking tokens into analytics, history, or URLs.

## 14. Key takeaways and references

- **Cookie-based authentication** is a browser credential delivery mechanism; cookies can hold a session ID or a token. CSRF risk comes from the browser's ability to **automatically** attach credentials.
- **`HttpOnly` protects against cookie reading via standard JavaScript; `Secure` protects against transmission over insecure connections; `SameSite` reduces certain cross-site requests; `__Host-` constrains cookie scope.** Each mechanism has its own limits.
- **Session-bound CSRF tokens**, Origin/Fetch Metadata checks, and strict CORS policies are protective layers for state-changing requests. Every sensitive action must still undergo authorization checks.
- **OAuth `state` prevents mismatched callback/login CSRF; OIDC `nonce` binds the ID Token; PKCE protects authorization code exchange.** They do not replace CSRF tokens for cookie-backed forms/APIs.
- **Access tokens (JWT/opaque)** are for APIs, **ID Tokens** are for OIDC clients, and **refresh tokens** are for obtaining new tokens. A BFF can keep these tokens server-side and issue only a session cookie to the browser.
- Logout, session revocation, refresh rotation/reuse detection, key management, and protection against token theft/replay must be designed alongside CSRF defenses.

**References:** HTTP State Management Mechanism (RFC 6265 and current cookie updates); OAuth 2.0 (RFC 6749); OAuth 2.0 Security Best Current Practice (RFC 9700); PKCE (RFC 7636); OAuth 2.0 Token Revocation (RFC 7009); OpenID Connect Core 1.0; OWASP Cross-Site Request Forgery Prevention Cheat Sheet; OWASP Session Management Cheat Sheet; Spring Security documentation on CSRF Protection and OAuth2 Login.
