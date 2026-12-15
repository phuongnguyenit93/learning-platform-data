# Choosing cookie vs. Authorization header

## 1. Decision goal and scope

When an application needs to send authentication credentials to an API, two common approaches are using cookies or sending an access token in the HTTP Authorization header. This decision directly affects how the browser stores credentials, how requests carry credentials, CSRF/XSS risks, CORS configuration, token revocation capability, and operational complexity.

In the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, the choice must be based on the trust model and token lifecycle: who holds the token, which component validates the token, which audience/resource is called, how long the token is stored, and what happens when the credential is stolen. Cookies and the Authorization header are two credential transport mechanisms; they do not determine whether a token is JWT or opaque, nor do they replace validating issuer, audience, expiry, scope, and resource permissions.

After this lesson, learners can:

- Distinguish session cookies, token-bearing cookies, and Bearer tokens in the Authorization header.
- Evaluate CSRF, XSS, CORS, and browser token storage risks.
- Choose a suitable model for BFF, SPA, mobile apps, and service-to-service.
- Design cookies with appropriate Secure, HttpOnly, SameSite, Path, and Domain attributes.
- Protect Authorization headers and tokens from logs, URLs, storage, and untrusted JavaScript.
- Build tests for authentication, CSRF, CORS, refresh, logout, and revocation.

## 2. First: Cookies and Authorization header are two transport mechanisms

**Cookie** is an HTTP mechanism where the server instructs the browser to store a name/value pair and send it back according to domain, path, expiry, and SameSite rules. The browser automatically attaches matching cookies to requests. A cookie can contain a session identifier, an opaque token, or a JWT; the same storage and cookie-sending policies apply.

**Authorization header** is a header actively sent by the client on each request. For an OAuth 2.0 Bearer token, the common form is:

~~~http
GET /orders HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_PLACEHOLDER
~~~

The browser does not automatically take an access token from local storage and add an Authorization header. A JavaScript application must read the token from storage and attach the header; native/mobile clients or services can also actively add the header using an HTTP client.

The two approaches are not strictly mutually exclusive. A browser application can use a session cookie to authenticate with a Backend for Frontend (BFF), while the BFF sends OAuth access tokens via the Authorization header to internal APIs. In that case, the browser does not need to hold access tokens for downstream APIs.

### 2.1 Distinguishing three models commonly grouped as cookie authentication

| Model | What does the browser send? | How does the server authenticate? |
| --- | --- | --- |
| Session cookie | Random session ID, usually opaque | Look up server-side session, check status and permissions |
| Token cookie | JWT or opaque access token in cookie | Validate JWT or introspect/look up token |
| Authorization Bearer | Access token in Authorization header | Validate JWT or introspect/look up token |

A session cookie is not necessarily an OAuth access token. When using a session cookie, the server can keep access/refresh tokens in server-side storage while the browser holds only the session ID. This approach is often suitable for BFFs or server-rendered web applications.

## 3. Comparing cookie vs. Authorization header

| Criterion | Cookie | Authorization header |
| --- | --- | --- |
| Sending mechanism | Browser automatically sends per cookie rules | Client actively attaches header |
| CSRF | Risk exists because credentials are sent automatically; requires SameSite and/or CSRF defenses | Less susceptible to ambient-cookie CSRF when token is attached to header only by JavaScript/client |
| XSS | HttpOnly prevents JavaScript from reading cookies, but XSS can still send requests on behalf of the user | If token is readable from JavaScript, XSS can steal the token or use it to call APIs |
| Storage | Browser cookie jar manages expiry/domain/path/flags | Application must choose storage, typically memory or secure storage |
| Cross-origin | Requires appropriate credentials, SameSite, and CORS configuration | Requires CORS for Authorization header; usually triggers preflight |
| Native/mobile | Has cookie jar, though managing sessions/cookies across APIs can be complex | Natural with HTTP clients and platform secure storage |
| Service-to-service | Less common for bearer credentials; cookies may appear in some legacy systems | Suitable for access tokens, workload identity, and mTLS |
| Revocation | Session cookies can be invalidated via session store; token cookies require token revocation/expiry | Similar to token cookies for the same token type; the header itself provides no revocation mechanism |
| Scope-limiting capability | Cookie domain/path and SameSite help control where it is sent, but do not replace audience/scope | Token is sent to endpoints chosen by the client; server must check audience/scope |
| Logging risk | Cookie / Cookie header can be logged | Authorization header can be logged |

Neither option is secure solely because of where the credential is placed. You must protect the token, validate the token, and enforce policies at the resource server. With cookies, you must address CSRF; with tokens readable by JavaScript, you must mitigate XSS and token exfiltration.

## 4. CSRF risks when using cookies

Cross-Site Request Forgery (CSRF) occurs when a user's browser automatically sends valid credentials to an application without the user intending to perform that action. Cookies matching a domain/path are typically attached automatically by the browser, so a malicious site can try to cause the browser to send a request to an application where the user is logged in.

For example, suppose a user is logged into `app.example.test`. Another site may attempt to submit a form or navigate the browser to a state-changing endpoint. If the session cookie is sent automatically and the server does not check for CSRF, the request may be processed as a user-initiated action.

### 4.1 Layers of CSRF defense

**SameSite** controls when the browser sends a cookie in cross-site contexts:

- **Strict:** restricts sending cookies in most cross-site navigations/requests; stronger protection but can affect login flows and links from other sites.
- **Lax:** allows cookies in certain safe top-level navigations, often a balanced choice for web sessions.
- **None:** allows cookies in cross-site contexts; requires Secure and is typically needed when the architecture genuinely uses cross-site cookies.

SameSite is one defense layer and should not be treated as the sole CSRF measure for every architecture. For state-changing requests, you can combine:

1. Synchronizer token: the server issues a CSRF token bound to the session; the client sends the token in a header or protected field.
2. Signed double-submit cookie: the server verifies the CSRF cookie value and request token using a signed/session-bound design; avoid naive cookie/header comparison if injection is possible.
3. Checking Origin/Referer against an allowlist where appropriate.
4. Ensuring safe HTTP methods like GET/HEAD/OPTIONS do not produce side effects; never mutate data via GET.
5. Enforcing content type checks and proper CORS rules per contract; do not use CORS as a substitute for CSRF protection.

### 4.2 CORS is not CSRF protection

CORS determines whether JavaScript on another origin is permitted to read a response or perform certain types of requests. A simple HTML form can still send certain cross-site requests without needing permission to read the response. Therefore, configuring CORS alone does not guarantee that cookie-authenticated endpoints are safe from CSRF.

When using credentialed CORS, do not use a wildcard origin. The server must return a specific allowlisted origin and enable `Access-Control-Allow-Credentials` when needed. Never reflect arbitrary `Origin` headers from requests. Preflight can restrict requests with custom headers, but is not a standalone security boundary.

## 5. XSS risks and token storage locations

Cross-Site Scripting (XSS) allows untrusted JavaScript to execute within the application's origin. If an access token resides in `localStorage` or a readable JavaScript variable, XSS can steal the token and exfiltrate it. If the token resides in an `HttpOnly` cookie, JavaScript cannot read the cookie value directly, but XSS can still send requests with the cookie from the victim's browser.

| Storage location | Readable by JavaScript? | Characteristics/risks |
| --- | --- | --- |
| localStorage | Yes | Persists across browser sessions; XSS can read and exfiltrate |
| sessionStorage | Yes | Bound to tab/session; still readable when XSS runs in same origin |
| JavaScript memory | Yes at runtime | Reduces persistence after reload/tab close; running XSS can still access or use it |
| HttpOnly cookie | Not readable by JavaScript | Reduces token theft via cookie reading; still subject to CSRF and XSS request abuse |
| Server-side session/BFF | Token not in browser | Reduces exposure of OAuth tokens; requires protecting session cookie and BFF |
| Native secure storage | Platform/API-dependent | Uses Keychain/Keystore or equivalent secure storage; device and process protection remain important |

No storage location defends against all forms of XSS. XSS defenses include output encoding, avoiding unsafe DOM sinks, context-aware sanitization, Content Security Policy, dependency controls, and minimizing script privileges. `HttpOnly` prevents reading the cookie, but does not make the application immune to XSS.

Never store access tokens or refresh tokens in URL queries, fragments used as transport, analytics events, crash reports, or logs. URLs are frequently recorded in browser history, proxies, referrers, or access logs. Use the Authorization header or cookies according to the chosen architecture.

## 6. When to choose cookies?

Cookies are suitable when the browser is the primary client and the application can control a server-side session or BFF.

### 6.1 Server-rendered web applications

Traditional web applications typically use session cookies:

- The server creates a session after the user authenticates.
- The browser receives a cookie containing a random session identifier.
- The cookie is set with `HttpOnly`, `Secure`, and appropriate `SameSite`.
- The server stores session state and associates it with the authenticated identity.
- Logout or an incident can invalidate the session server-side.

Example header:

~~~http
Set-Cookie: __Host-app_session=RANDOM_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain` attribute per supported browser cookie prefix rules. This keeps the cookie scoped to the host that created it. If not using the prefix, still prefer host-only cookies by omitting `Domain` when sharing across subdomains is unnecessary.

Session cookies still need CSRF defenses for state-changing requests. The server also needs to rotate the session ID after login or privilege changes to mitigate session fixation, set idle/absolute timeouts, and revoke the session upon logout or detected compromise.

### 6.2 SPA using a Backend for Frontend (BFF)

With an SPA, a BFF can hold OAuth access/refresh tokens server-side. The browser holds only an `HttpOnly`/`Secure`/`SameSite` session cookie; the BFF validates the session and then calls downstream APIs using an `Authorization: Bearer` header.

~~~mermaid
sequenceDiagram
    participant B as Browser SPA
    participant F as Backend for Frontend
    participant A as Authorization Server
    participant R as Resource API
    B->>F: Request + HttpOnly session cookie
    F->>F: Validate session and CSRF
    F->>A: Authorization Code + PKCE flow (server side)
    A-->>F: Access/refresh token
    F->>F: Store tokens server-side
    F->>R: Authorization: Bearer access token
    R-->>F: API response
    F-->>B: Application response
~~~

Advantages:

- OAuth tokens do not need to be exposed to browser JavaScript.
- The BFF can hold refresh tokens, perform refresh rotation, and manage logout/revocation.
- The browser only needs a session cookie and CSRF protection.
- Downstream tokens can be restricted in audience/scope per API.

In return, the BFF must manage a session store, scaling, CSRF, cookies, and availability. A BFF does not eliminate XSS; malicious scripts can still send requests through the user's session. Origin/CSRF checks and action restrictions are still needed.

### 6.3 Cookies containing an access token

You can place an access token directly in an `HttpOnly` cookie, but this requires careful evaluation:

- Cookies are automatically sent by the browser per domain/path/SameSite rules, so CSRF remains a risk.
- Cookie sizes are limited and large JWTs can exceed header/cookie limits.
- Overly broad cookie domains can send credentials to multiple subdomains.
- The resource server must validate the token as usual: signature/introspection, issuer, audience, expiry, and scope.
- Logout/revocation must handle issued tokens; deleting a cookie in the browser does not automatically invalidate the token server-side.

If using cookies containing access tokens, you must have CSRF defenses and a clear revocation policy. `HttpOnly` does not replace authorization controls at the API.

## 7. When to choose Authorization header?

The Authorization header is suitable when the client actively controls HTTP requests and has an appropriate place to store credentials.

### 7.1 SPA calling APIs directly

An SPA can obtain an access token via the Authorization Code Flow with PKCE and send:

~~~http
GET /profile HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_PLACEHOLDER
~~~

Because browser JavaScript actively attaches the header, credentials are not automatically sent in cross-site requests like cookies. This reduces ambient-credential CSRF, but requires CORS for allowed origins and headers. XSS can still read the token if it is stored where JavaScript can access it, or call APIs using the token currently in memory.

If the SPA keeps the access token in memory, its lifetime is usually shorter than in `localStorage`, though page reloads may require re-acquiring the token. Do not switch to `localStorage` automatically just to preserve tokens across reloads without evaluating XSS and refresh token risks.

Refresh tokens for public browser clients must follow current protection policies, such as refresh token rotation or sender-constrained tokens where supported, along with reuse detection and time limits. Do not put long-lived refresh tokens in `localStorage` as a default solution.

### 7.2 Native/mobile clients

Mobile apps typically use the Authorization header with an access token:

- Obtain tokens via Authorization Code + PKCE through an external user-agent/browser where appropriate.
- Store refresh tokens in Keychain/Android Keystore or equivalent platform secure storage.
- Keep access tokens in memory if possible and send them only to APIs with the matching audience.
- Never hardcode client secrets in native apps; public clients cannot keep static secrets.
- Use TLS and verify certificates per platform policy.

A cookie jar can be useful in certain webview flows or legacy systems, but requires managing cookie sharing between the browser, webview, and native HTTP stack. The Authorization header is usually easier to control for API calls from mobile apps.

### 7.3 Service-to-service

For workload/service-to-service communication, an Authorization header Bearer token is usually appropriate:

- The workload identity authenticates with the authorization server or STS.
- The token has an audience/resource and scope restricted to the target service.
- The service sends the access token in the Authorization header over TLS.
- The resource server checks issuer, signature/introspection, expiry, audience, and scope.
- This can be combined with mTLS or sender-constrained tokens to reduce stolen bearer token risks.

Do not use user session cookies to replace workload identity without an explicit design. Do not share a single token or client credential across multiple workloads that do not share the same trust boundary.

## 8. Cookie flags and practical configuration

For session cookies or token cookies, consider:

| Attribute | Purpose | Recommendation |
| --- | --- | --- |
| Secure | Send only over HTTPS | Enable in production environments |
| HttpOnly | Prevent JavaScript from reading cookie | Enable for session/access/refresh credentials |
| SameSite | Restrict cross-site cookie sending | Choose Strict/Lax/None per flow; None must have Secure |
| Path | Limit paths receiving cookie | Usually `/` for app-wide sessions; do not treat as a strong security boundary |
| Domain | Share cookie across hosts/subdomains | Omit Domain if sharing is unnecessary; prefer host-only |
| Expires/Max-Age | Cookie lifetime in browser | Align with session/token lifecycle and logout policy |

For example, Spring Boot/Spring Security can configure the session cookie via application properties:

~~~yaml
server:
  servlet:
    session:
      cookie:
        name: __Host-app_session
        http-only: true
        secure: true
        same-site: lax
        path: /
~~~

Confirm that your Spring Boot version and container support the corresponding configuration properties. The `__Host-` cookie prefix requires omitting `Domain`; if framework configuration automatically adds `Domain`, the prefix becomes invalid. Do not copy production configurations to local HTTP because `Secure` cookies require HTTPS to function properly.

For cross-site cookies, `SameSite=None; Secure` is often required, but browser third-party cookie restrictions must be accounted for. Do not design a system that depends on cross-site cookies without testing on target browsers. Prefer same-site deployment or a BFF to reduce reliance on third-party cookies.

## 9. CORS and CSRF per model

| Model | CORS | CSRF |
| --- | --- | --- |
| Same-origin web + session cookie | Usually not needed | Yes; use SameSite and appropriate CSRF token/Origin validation |
| Cross-origin SPA + cookie session | Credentials and specific origin allowlist | Yes; CORS does not replace CSRF defense |
| Cross-origin SPA + Authorization header | Allow origin and Authorization header; preflight usually occurs | Low ambient-cookie CSRF risk; still need XSS defense and token protection |
| Mobile/native + Authorization header | Browser CORS does not apply | Usually no browser CSRF; still need authentication, authorization, and credential protection |
| Same-site BFF + session cookie | Usually no CORS needed between browser and BFF | Yes; BFF must verify CSRF/Origin |

Never enable `Access-Control-Allow-Origin: *` together with `Access-Control-Allow-Credentials: true`. When cookie credentials are needed, return a specific allowlisted origin and appropriate `Vary: Origin`. Never reflect arbitrary `Origin` headers.

If an API only accepts the Authorization header, consider rejecting browser requests that lack the proper authentication header and do not fall back to ambient cookie credentials. If an application supports both cookies and headers simultaneously, define a clear precedence to prevent a request from being authenticated with an unintended credential.

## 10. Decision matrix: choosing by client type

| Context | Typically suitable choice | Rationale/notes |
| --- | --- | --- |
| Server-rendered web, same-origin | Session cookie | Natural browser session; requires CSRF defense and session management |
| SPA + BFF | HttpOnly session cookie to BFF; Bearer header from BFF to API | OAuth tokens stay server-side; browser holds session |
| SPA calling resource APIs directly | Authorization header with short-lived access token | Client actively sends; requires XSS protection for tokens and proper CORS |
| Native/mobile app | Authorization header | Active HTTP client; tokens stored in secure storage |
| Service-to-service | Authorization header Bearer token, optionally with mTLS | Fits workload identity, audience/scope, and automation |
| Legacy app requiring cookie-based SSO | Session cookie | Convenient integration; control CSRF, domain, and logout |
| API accepting both browser and machine clients | Explicitly define each auth mechanism or separate endpoints/clients | Avoid ambiguous fallbacks and credential confusion |

### 10.1 Decision tree

~~~mermaid
flowchart TD
    A[Choose how to send credentials] --> B{Is the client a browser?}
    B -->|No| H[Authorization header]
    B -->|Yes| C{Is there a BFF or server-side session?}
    C -->|Yes| D[HttpOnly Secure session cookie to BFF]
    D --> E[BFF keeps OAuth tokens server-side]
    E --> H
    C -->|No| F{Does SPA call APIs directly?}
    F -->|Yes| G[Bearer token in Authorization header]
    G --> I[In-memory token + XSS/CORS controls]
    F -->|No| J[Session cookie for web app]
    J --> K[CSRF defense + SameSite]
~~~

This is directional guidance, not an absolute rule. Browser constraints, domains, identity providers, API gateways, mobile platforms, compliance, and operational capabilities can alter the choice. The final decision must document the threat model and verification approach.

## 11. Logout, refresh, and token revocation

Deleting a cookie or clearing a token on the client only removes the client's local copy. It does not necessarily revoke already-issued access tokens:

- With a session cookie, the server-side session can be invalidated; the browser-side cookie must also be expired.
- With a token cookie, deleting the cookie does not automatically invalidate the JWT/opaque token at the resource server.
- With an Authorization header, clearing the token in memory/storage stops the client from re-sending it, but a copied token can still be used until it expires or is revoked.
- Refresh tokens require revocation/rotation per issuer policy; logout should handle both the session and the token family if the application stores them.

A logout flow can:

1. Authenticate the current session/client.
2. Call the revocation endpoint for the refresh token or tokens to revoke if the authorization server supports it.
3. Delete server-side tokens and invalidate the session.
4. Send `Set-Cookie` with the same name/path/domain scope and `Max-Age=0`/past `Expires` so the browser deletes the cookie.
5. Clear access tokens from memory in the SPA/mobile app.
6. Confirm logout and handle the IdP session per OIDC requirements if applicable.

Do not claim that logout revokes all access tokens if the system only deletes cookies/local state. For offline-validated JWTs, immediate revocation typically requires a denylist, introspection, token versioning, or short lifetimes combined with an appropriate mechanism.

## 12. Security testing for cookie/header decisions

Tests must cover both valid requests and credential abuse scenarios:

| ID | Scenario | Expected result |
| --- | --- | --- |
| AUTH-01 | Valid session cookie, same-origin request | Authenticated under session |
| AUTH-02 | Missing cookie or expired session | Re-authentication required |
| AUTH-03 | Cookie session missing CSRF token on POST | Rejected |
| AUTH-04 | Wrong CSRF token or belonging to another session | Rejected |
| AUTH-05 | Cross-site request sending cookie under SameSite policy | Cookie sent/blocked accurately per browser and policy |
| AUTH-06 | Non-allowlisted origin in credentialed CORS | CORS access denied |
| AUTH-07 | Valid Authorization Bearer token | Authenticated if issuer/audience/expiry are valid |
| AUTH-08 | Expired Authorization token or invalid signature | 401 per contract |
| AUTH-09 | Bearer token missing scope | 403/insufficient_scope per contract |
| AUTH-10 | Request without Authorization but with cookie not accepted by endpoint | Must not fall back to unintended authentication |
| AUTH-11 | XSS test marker sent in request | Token does not appear in DOM/logs; CSP and output encoding verified |
| AUTH-12 | Authorization/Cookie header passes through logging pipeline | Credentials completely redacted |
| AUTH-13 | Session cookie logout | Server-side session invalidated and browser cookie deleted |
| AUTH-14 | Logout when access token was copied | Old token revoked or valid only within published bounds |
| AUTH-15 | Refresh token rotation and reuse | Token family handled per policy; reuse detected |
| AUTH-16 | Overly broad Cookie Domain or wrong Path | Test catches cookies sent to unexpected hosts/paths |

Browser tests should use automation running on real browsers or target browser engines to confirm SameSite, Secure, CORS, preflight, and cookie behavior. MockMvc can check server-side CSRF/security filters, but does not fully simulate browser cookie rules.

### 12.1 Testing CSRF with Spring Security

MockMvc example for a state-changing endpoint:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Test
void rejectsPostWithoutCsrfToken() throws Exception {
    mockMvc.perform(post("/profile/email")
            .session(validSession))
        .andExpect(status().isForbidden());
}

@Test
void acceptsPostWithValidCsrfToken() throws Exception {
    mockMvc.perform(post("/profile/email")
            .session(validSession)
            .with(csrf()))
        .andExpect(status().isOk());
}
~~~

This snippet assumes the application has Spring Security CSRF enabled and a valid session fixture. The actual status code may be normalized differently by an exception handler. This test verifies server-side CSRF behavior; separate browser tests are needed for SameSite and CORS.

### 12.2 Testing Authorization header

For Bearer APIs, tests must verify:

- Tokens are not accepted from query parameters or out-of-contract request bodies.
- Tokens are properly sent in the Authorization header.
- The resource server validates issuer, signature/introspection, audience, expiry, and scope.
- Headers do not appear in application logs, reverse proxy logs, traces, or error reports.
- CORS only permits required origins and headers.

Do not put real tokens in test fixtures. Use mock tokens or short-lived test tokens from a test authorization server and redact all credentials in test reports.

## 13. Common design mistakes

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Putting access token in cookie without CSRF defense | Browser automatically sends token cross-site | SameSite, CSRF tokens, and Origin validation |
| Using localStorage for long-lived refresh tokens | XSS can steal persistent credentials | BFF/server-side token storage or secure refresh design |
| Thinking HttpOnly blocks all XSS | Malicious scripts can still call APIs using the cookie | CSP, output encoding, CSRF, and authorization |
| Thinking CORS prevents CSRF | Forms/navigations can send requests without reading responses | Independent CSRF protection |
| Setting Cookie Domain too broadly | Credentials sent to multiple subdomains | Host-only cookies, `__Host-` prefix where appropriate |
| `SameSite=None` without `Secure` | Cookie does not meet browser requirements | Enable `Secure` and HTTPS |
| Using wildcard CORS with credentials | Uncontrolled expansion of origin trust | Specific origin allowlist |
| Only deleting cookie on logout | Server-side tokens may remain valid | Invalidate session and revoke tokens per policy |
| API accepts both cookie and header with no precedence | Unintended credential confusion/fallback | Explicitly specify auth mechanism per endpoint |
| Logging full request headers | Tokens/cookies leaked in logs | Redaction allowlist and logging pipeline tests |
| Using ID token to call APIs | Confusing client auth token with access token | Resource APIs only accept appropriate access tokens |

## 14. Decision checklist

- [ ] Identified client type: web browser, SPA, BFF, native/mobile, or workload.
- [ ] Determined whether browser sends credentials automatically or client actively attaches headers.
- [ ] Distinguished session cookies from cookies containing access tokens.
- [ ] If using cookies, configured Secure, HttpOnly, SameSite, and appropriate Domain/Path.
- [ ] Cookie-authenticated state-changing requests have CSRF protection.
- [ ] CORS allows only specific origins; never wildcard with credentials.
- [ ] If using Authorization header, tokens are stored appropriately and not easily stolen via XSS.
- [ ] Tokens are not stored in URLs, logs, analytics, crash reports, or CI output.
- [ ] Resource server validates issuer, signature/introspection, audience, expiry, and scope.
- [ ] BFF does not expose OAuth access/refresh tokens to JavaScript unnecessarily.
- [ ] Refresh token rotation/reuse detection and logout/revocation have clear designs.
- [ ] Tests cover CSRF, XSS-related controls, CORS, SameSite, expiry, scope, logout, and redaction.
- [ ] Threat model documents residual risks and operational response when a token is exposed.

## References

- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** how to pass access tokens in the Authorization header and considerations for protecting bearer credentials.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** current recommendations for protecting OAuth clients, tokens, and flows.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** access tokens, refresh tokens, scopes, and authorization flows.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** protecting authorization code flows for public clients.
- **RFC 6265 — HTTP State Management Mechanism:** cookie storage and cookie attributes; modern browser behavior also depends on user-agent updates and implementations.
- **OWASP Cheat Sheet Series — CSRF Prevention:** measures to prevent Cross-Site Request Forgery.
- **OWASP Cheat Sheet Series — Session Management:** session identifiers, cookie flags, rotation, and logout.

The choice between cookies and the Authorization header must stem from client type and threat model. Cookies fit browser sessions/BFFs when paired with CSRF defenses and proper cookie flags; the Authorization header fits clients that actively send Bearer tokens, such as SPAs calling APIs directly, mobile apps, and service-to-service calls. Whichever you choose, tokens still must be protected, scoped by audience/scope, verified at the resource server, and revoked according to their lifecycle.
