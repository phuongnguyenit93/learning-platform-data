# Preventing CSRF When Browsers Automatically Send Cookies

When an application uses cookies to carry JWTs or session credentials, browsers typically attach matching cookies automatically to requests based on domain, path, scheme, and `SameSite` policy. This convenient behavior introduces **Cross-Site Request Forgery (CSRF)** risk: another website can cause a logged-in user's browser to send a request to the target application. If the server only checks whether the cookie is valid without verifying that the request originated from an authorized interaction flow, an attacker can trigger unintended actions.

This lesson belongs to the **Storage and Transport** chapter of the **Security - JSON Web Token (JWT)** module. It focuses on protecting web applications that use automatically sent credential cookies, applies to JWT security in general, and is independent of any programming language or framework.

## 1. Objectives and Core Principle

After this lesson, the reader will be able to:

1. Explain why cookies containing JWTs remain vulnerable to CSRF even when the JWT has a valid signature.
2. Identify the conditions required for a CSRF request to succeed.
3. Choose and combine `SameSite`, CSRF tokens, `Origin`/`Referer` validation, Fetch Metadata, and CORS.
4. Design a secure Synchronizer Token Pattern or Signed Double-Submit Cookie.
5. Protect state-changing endpoints and login/OAuth flows.
6. Test cross-site, same-site, and differing browser behaviors.

**Core principle:** a JWT signature proves that the token was created by a party holding the corresponding key and that its contents were not altered. The signature does not prove that the user intentionally initiated the current request. If the browser automatically sends cookies, the server needs a CSRF defense suited to how the application transmits credentials.

## 2. What Is CSRF?

CSRF occurs when an attacker causes a victim's browser to send a request carrying valid credentials to an application where the victim is logged in. The browser may attach the authentication cookie automatically, and the server sees a valid cookie and processes the action.

Example:

1. A user logs into `https://bank.example.test`; the browser stores the authentication cookie.
2. The user opens a page controlled by an attacker in another tab.
3. The attacker's page builds a form that sends a request to `https://bank.example.test/transfers`.
4. If the cookie is sent along and the server lacks proper CSRF controls, the request may be processed with the user's privileges.

The attacker usually does not need to read the bank's response. Causing the server to execute an action—such as transferring funds, changing an email, creating an API key, or modifying settings—is already an impact.

~~~mermaid
sequenceDiagram
    participant U as User Browser
    participant B as Target Application
    participant A as Attacker Page
    U->>B: Log in, receive auth cookie
    B-->>U: Set-Cookie: auth=...
    U->>A: Open attacker page
    A->>U: Cross-site form or request
    U->>B: Request with cookie if cookie policy allows
    B->>B: Validates cookie but lacks CSRF validation
    B-->>U: Executes state change
~~~

The Same-Origin Policy normally prevents the attacker's page from reading the target application's response. However, it does not automatically block all requests from being sent. Therefore, "the attacker cannot read the response" does not mean "the attacker cannot trigger actions."

## 3. Conditions for CSRF to Occur

A CSRF scenario typically requires the following conditions:

- **Credentials automatically sent by the browser:** most commonly session cookies or cookies holding JWTs; certain other browser-managed authentication mechanisms can exhibit similar behavior.
- **User is authenticated:** the cookie is still valid and sent to the target endpoint.
- **Attacker induces the browser to send a request:** e.g., an HTML form, navigation, or request permitted by browser CORS/cookie policies.
- **Endpoint causes side effects:** the request modifies data, executes a transaction, or triggers a sensitive action.
- **Server lacks origin checks or anti-CSRF proof:** a valid cookie is treated as sufficient authorization for the action.

CSRF does not require the attacker to know the JWT, secret, or cookie value. This is a key difference between CSRF and token theft.

## 4. Why Doesn't JWT Automatically Prevent CSRF?

JWT is a token format and content/signature protection mechanism. CSRF is an issue of how browsers send credentials and how servers verify request intent. The two sit at different layers.

| JWT Transport Method | Automatically Sent by Browser? | CSRF Risk |
| --- | --- | --- |
| JWT in authentication cookie | Yes, per cookie scope and `SameSite` | Yes; requires CSRF defenses. |
| JWT in `Authorization: Bearer` explicitly attached by JavaScript | Normally not auto-attached to cross-site requests | Classic CSRF is greatly reduced; must still control CORS and XSS. |
| JWT in query string | Can be sent via URL/navigation and leaks easily | Insecure design; avoid bearer tokens in URLs. |
| JWT in form field or hidden field | Depends on how application submits it | Must evaluate how credential is attached; not safe by default. |

If a JWT resides in an `HttpOnly` cookie, page JavaScript cannot read the cookie, yet the browser can still send the cookie to the server automatically. `HttpOnly` helps reduce cookie theft via JavaScript XSS; it is **not** a CSRF protection.

Stateless JWTs do not make CSRF disappear either. The server still receives a request with a valid cookie and can verify the signature completely accurately before executing the forged action.

## 5. Types of Cross-Site Requests That Can Be Triggered

Attackers can leverage several browser mechanisms.

### 5.1. HTML Forms

Forms are the classic example because browsers can submit requests without JavaScript reading responses:

~~~html
<form action="https://app.example.test/account/email" method="POST">
  <input type="hidden" name="email" value="attacker@example.test">
  <button type="submit">Continue</button>
</form>
~~~

If the user has an active login cookie and the cookie is sent with the request, the server may process the email change if CSRF validation is absent.

### 5.2. Navigation or Resource Requests

Certain navigation or resource loads can send cookies per browser policy. Therefore, never design state-changing endpoints using GET, for example:

~~~html
<img src="https://app.example.test/account/delete">
~~~

If merely opening a URL modifies data, the endpoint can be triggered unintentionally by links, previews, crawlers, or an attacker's page.

### 5.3. Cross-Origin JavaScript fetch/XHR

An attacker can attempt to issue requests via `fetch` or XHR. CORS may block requests requiring preflight, yet it is not a complete CSRF defense. Certain simple requests can still be dispatched; CORS mainly governs whether scripts can read the response.

Do not build security on the assumption that every cross-origin request triggers a preflight.

## 6. Cookie Attributes: The First Layer of Defense

Authentication cookies should include attributes that restrict scope and usage:

~~~http
Set-Cookie: __Host-auth=<JWT>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

| Attribute | Effect | Notes |
| --- | --- | --- |
| Secure | Sends cookie only over secure HTTPS connections. | Mandatory in production; does not protect against CSRF over HTTPS. |
| HttpOnly | JavaScript cannot read cookie via normal browser APIs. | Reduces cookie theft via XSS; does not prevent browser auto-sending. |
| SameSite=Strict | Restricts sending cookie in cross-site contexts. | May impact flows arriving from external websites or login callbacks. |
| SameSite=Lax | Allows cookie in certain safe top-level navigations, restricts many other cross-site requests. | Does not block all CSRF; understand browser behavior and request methods. |
| SameSite=None | Allows cookie in cross-site contexts. | Must include `Secure`; requires explicit CSRF defenses. |
| Path | Limits cookie path scope. | Not a reliable security boundary against CSRF. |
| Domain | Specifies hosts/domains receiving the cookie. | Omit to create host-only cookies unless subdomain sharing is needed. |

### 6.1. Prefer Host-Only Cookies

If cookies do not need to be shared across subdomains, omit the `Domain` attribute. The cookie is then sent only to the host that created it.

Example:

~~~http
Set-Cookie: __Host-auth=<JWT>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The `__Host-` prefix requires the cookie to be set with `Secure`, `Path=/`, and no `Domain` in browsers enforcing this prefix rule. It helps mitigate certain risks of cookies being overwritten from subdomains.

Host-only cookies do not replace CSRF tokens. Pages at other origins can still cause the browser to send requests to the target host if cookie and request conditions allow.

### 6.2. Do Not Use Path as a Security Isolation Mechanism

Cookie `Path` primarily controls cookie transmission scope. It is not an endpoint authorization mechanism and does not block same-origin attacks. The server must still validate authentication, authorization, and CSRF for every state-changing operation.

## 7. SameSite: Properly Understanding Strict, Lax, and None

`SameSite` is an important attribute for curbing cross-site requests carrying cookies. However, "site" does not equal "origin."

- **Origin** consists of scheme, host, and port.
- **Site** in browser `SameSite` evaluation is based on scheme and registrable domain per browser rules.
- Two subdomains with different origins can still be considered same-site.

For example, `https://evil.example.test` and `https://app.example.test` are distinct origins yet typically same-site. If an attacker controls a subdomain, `SameSite` is insufficient to block requests from that subdomain.

### 7.1. SameSite=Strict

The cookie is sent only in same-site contexts per browser rules. This is the most restrictive choice for authentication cookies.

Suitable when:

- The application does not need to preserve logged-in state when users arrive from an external website.
- No cross-site callbacks depend on that cookie.
- Re-authentication or navigation adjustments are acceptable UX trade-offs.

`Strict` still does not replace CSRF tokens/`Origin` validation for all same-site situations, such as untrusted subdomains.

### 7.2. SameSite=Lax

`Lax` typically permits cookies on safe top-level navigations, such as a user clicking a GET link from another site. Cookies are typically withheld on cross-site requests like form POSTs.

This is a common baseline for web login cookies. However:

- It does not make GET safe if the app uses GET to change state.
- It does not stop requests from another origin that is same-site.
- Default and compatibility behavior can vary across browser versions.
- Certain newly-created cookie compatibility exceptions may exhibit special behavior; do not rely on cookie age to protect business logic.

### 7.3. SameSite=None

`None` permits cookies in cross-site contexts and must include `Secure`. It is often necessary in embedded architectures, cross-domain setups, or specialized authentication flows.

If `None` is required:

- Use appropriate CSRF tokens.
- Validate `Origin`/`Referer` on state-changing requests.
- Use Fetch Metadata as an additional defense layer.
- Strictly allowlist CORS credentialed origins.
- Minimize cookie scope and protect sensitive endpoints.

### 7.4. SameSite Is Not the Sole Control

`SameSite` significantly cuts down certain cross-site CSRF vectors, yet it does not replace server-side CSRF validation. It does not fully protect against same-site attackers, XSS, non-compliant clients, or special flows.

## 8. Choosing a CSRF Strategy Matched to Architecture

| Architecture | Auto-Sent Credentials | Typically Appropriate Defenses |
| --- | --- | --- |
| Server-rendered web app using session cookie | Yes | Synchronizer Token Pattern, `SameSite`, `Origin` validation. |
| Same-origin SPA, JWT in `HttpOnly` cookie | Yes | CSRF token via response/bootstrap and custom header, `SameSite`, `Origin`/Fetch Metadata. |
| Cross-origin SPA, cross-site cookie | Yes if cookie policy permits | CSRF token, CORS credentials with exact allowlist, `Origin` validation, `SameSite=None` when truly needed. |
| API accepting only Bearer tokens explicitly attached by client in `Authorization` header | Not auto-sent like cookies | CORS and XSS controls; evaluate CSRF if any other auto-sent credential remains. |
| Webhooks or machine-to-machine | Usually no browser cookies | Request signatures, mTLS, or dedicated credentials; browser CSRF is usually not the primary model. |

Do not apply a single cookie/token configuration to every client. Treat browsers, native apps, service-to-service callers, and webhooks as distinct trust contexts.

## 9. CSRF Tokens: Proving a Request Belongs to a Valid Flow

A CSRF token is an unpredictable value issued by the server to a legitimate client. The client sends this token in a part of the request that an attacker's page cannot read or forge validly under the security model.

A common design:

1. The user authenticates; the server establishes or identifies the session context.
2. The server issues a CSRF token bound to that session.
3. The application page receives the token via HTML or a same-origin API.
4. The client sends the token in a hidden form field or custom header when performing state-changing operations.
5. The server compares the received token against the session-bound token.
6. If missing, incorrect, or not bound to the current session, reject the request before modifying data.

A CSRF token is not an access token and does not replace JWTs. It proves the request holds a value that an attacker's page could not obtain under the Same-Origin Policy and related controls.

### 9.1. Token Requirements

- Generated with a CSPRNG with sufficient entropy (typically at least 128 random bits).
- Bound to a specific session or security context.
- Never placed in URLs, query strings, or fragments.
- Never logged.
- Validated strictly and rejected when missing or mismatched.
- Rotated upon login, logout, session changes, or privilege elevation.
- Can remain stable per session to support multiple tabs; avoid single-use tokens unless concurrent requests are explicitly handled.

Never use `sub`, email, timestamps, or predictable strings as CSRF tokens.

## 10. Synchronizer Token Pattern

The Synchronizer Token Pattern fits applications with server-side sessions or a store holding corresponding CSRF state.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant S as Web Application
    B->>S: GET authenticated page (session/JWT cookie)
    S->>S: Generate/retrieve session-bound CSRF token
    S-->>B: HTML/JSON containing CSRF token
    B->>S: State-changing POST + cookie + CSRF header
    S->>S: Verify cookie and CSRF token
    alt Token valid
        S->>S: Perform operation after authorization
        S-->>B: Success
    else Token missing or invalid
        S-->>B: Reject request
    end
~~~

### 10.1. Storing and Distributing Tokens

The server stores the token in the session or a store keyed by session ID. The token can be embedded in server-rendered HTML or returned via an authenticated JSON bootstrap endpoint.

For same-origin SPAs:

- A bootstrap API returns the CSRF token once the session/cookie is authenticated.
- JavaScript holds the token in memory or application state.
- Every state-changing request sends the token via a custom header, e.g., `X-CSRF-Token`.
- The server compares it with the value bound to the session cookie.

Never put CSRF tokens in URLs because URLs can enter browser history, access logs, analytics, referrers, or screenshots.

### 10.2. Handling Session Rotation

On login or privilege elevation, session identifiers are typically rotated to prevent session fixation. CSRF tokens should be regenerated or bound to the new session. Old tokens should no longer be accepted once the previous session is invalidated.

### 10.3. Can Stateless JWTs Use Synchronizer Tokens?

Yes, though it requires storing CSRF state or a corresponding session context. "Stateless JWT" does not mandate that the entire system remain stateless. If the architecture avoids server-side CSRF token storage, consider the Signed Double-Submit Cookie pattern below.

## 11. Signed Double-Submit Cookie

Double-submit cookies use two copies of the same CSRF token:

- One copy placed in a cookie readable by the application's JavaScript.
- One copy sent back in a custom header or request field.

The server checks that both values match. However, a naive double-submit scheme can be defeated by cookie injection if an attacker controls a subdomain or can plant cookies for a parent domain.

Therefore, prefer a **Signed Double-Submit Cookie**: the token is HMAC-signed and bound to the session context.

### 11.1. General Flow

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant S as Server
    B->>S: Authenticated request via JWT cookie
    S->>S: Generate random nonce and session-bound MAC
    S-->>B: Set-Cookie csrf=<nonce>.<mac>
    Note over B: JavaScript reads CSRF cookie
    B->>S: POST + csrf cookie + X-CSRF-Token header
    S->>S: Compare cookie/header
    S->>S: Verify MAC and session binding
    S-->>B: Accept or reject
~~~

### 11.2. Signed and Session-Bound Token

Conceptual structure:

~~~text
random = CSPRNG(32 bytes)
message = session_binding || "." || random
mac = HMAC(csrf_secret, message)
csrf_token = BASE64URL(random) || "." || BASE64URL(mac)
~~~

Where:

- `csrf_secret` is a server-protected secret dedicated to the CSRF mechanism.
- `session_binding` is a stable session identifier, not a self-asserted request value.
- `random` is a random nonce.
- The server recomputes the MAC and compares in constant time.

This example illustrates structure only; encoding formats and byte handling must be standardized in implementation. Do not reuse the JWT signing key as `csrf_secret`.

### 11.3. Why Is Session Binding Necessary?

If the MAC only signs a nonce without binding to a session, a token could be transferred from one user's session to another in certain cookie injection or token confusion scenarios. Binding limits token validity to its corresponding session.

If the JWT carries a stable session identifier claim, the server can use that value as the binding after the JWT is verified. Do not use `sub` alone if one user can hold multiple independent sessions. Without reliable session binding, use the Synchronizer Token Pattern or add an explicit session context.

### 11.4. Limitations of Naive Double-Submit Cookies

Do not only check:

~~~text
cookie_csrf == request_header_csrf
~~~

An attacker may plant a cookie from a subdomain, via response injection, or due to an overly broad `Domain` configuration. If the attacker controls the cookie value and sends the same value in the request, simple equality does not prove the server issued the token for a valid session.

Signed/session-bound double-submit prevents cookie forgery under this threat model. The CSRF cookie must be readable by JavaScript if using the header pattern; the authentication cookie should remain `HttpOnly`.

## 12. Custom Request Headers and CORS

For SPAs, a custom header such as `X-CSRF-Token` or `X-Requested-With` can act as a CSRF signal. Browsers do not allow standard HTML forms to set arbitrary custom headers. Cross-origin requests with custom headers generally require a CORS preflight before dispatching the actual request.

However, custom headers are only effective when the server:

- Requires that header on all state-changing endpoints.
- Validates the token inside the header per the designed mechanism.
- Has no fallback permitting forms or headerless requests to execute the same action.
- Enforces strict CORS configuration.

### 12.1. CORS Does Not Replace CSRF Defenses

CORS primarily governs whether JavaScript at another origin can read responses and, via preflights, whether certain request types may be sent. HTML forms and simple requests can still be sent without preflights; the server may still execute side effects before the browser blocks reading the response.

Consequently:

- Never enable permissive CORS and treat it as CSRF protection.
- Never arbitrarily reflect the `Origin` header into `Access-Control-Allow-Origin`.
- Never combine `Access-Control-Allow-Credentials: true` with a wildcard origin.
- Use an exact origin allowlist covering scheme, host, and port.
- Permit only required methods and headers.
- Include `Vary: Origin` when responses vary by `Origin`.

### 12.2. Credentialed CORS for Cross-Origin SPAs

If an SPA at `https://ui.example.test` calls an API at `https://api.example.test` using cookies:

- The client must send requests with the appropriate credentials mode.
- The API must return `Access-Control-Allow-Origin` matching the specific allowed origin.
- The API must enable `Access-Control-Allow-Credentials: true` when required.
- Cookies must carry attributes suitable for cross-site/same-site deployment.
- The API still needs CSRF tokens and/or `Origin` validation.

Two different hosts can be same-site yet different origins. CORS controls origins; `SameSite` evaluates sites. Do not conflate the two concepts when designing cookies and allowlists.

## 13. Validating Origin and Referer

For state-changing requests, the server can inspect the `Origin` header and use `Referer` as a supplementary signal when needed.

### 13.1. Exact Origin Matching

An origin consists of scheme, host, and port. Compare against a configured allowlist:

~~~text
Allowed:
https://app.example.test

Reject:
http://app.example.test
https://app.example.test.attacker.test
https://app.example.test:8443
https://attacker.example.test
~~~

Do not use loose string checks like `startsWith`, `endsWith`, or unchecked hostname-only comparisons. Never derive the expected origin from request-supplied headers.

### 13.2. When Origin Is Missing or null

Some requests lack `Origin` or carry `Origin: null`, depending on client type, browser, sandboxes, or privacy policies. For sensitive endpoints:

- Prefer rejecting if `Origin` is missing and no designed fallback applies.
- Optionally verify `Referer` if policy permits and the header is present.
- Never accept `null` as a trusted origin by default.
- If non-browser clients must be supported, design a separate authentication path instead of relaxing browser endpoints.

### 13.3. Referer Fallback

If `Origin` is absent, `Referer` can be used to determine the source origin by parsing the URL and comparing scheme/host/port. Avoid arbitrary string matching. `Referer` may be stripped by browsers or `Referrer-Policy`; hence it is a supplementary signal requiring an explicit policy when absent.

`Origin`/`Referer` validation can stop many cross-origin CSRFs, yet is insufficient against same-site attackers if allowlists are overly broad or untrusted subdomains exist.

## 14. Fetch Metadata Headers

Modern browsers can send headers such as:

- `Sec-Fetch-Site`: `same-origin`, `same-site`, `cross-site`, or `none`.
- `Sec-Fetch-Mode`: how the request was initiated, e.g., `navigate`, `cors`, `no-cors`.
- `Sec-Fetch-Dest`: destination of the request, e.g., `document`, `image`, `empty`.

Servers can use them as an extra defense layer:

| Sec-Fetch-Site Value | Reference Handling for State-Changing Endpoints |
| --- | --- |
| `same-origin` | May proceed to validate CSRF token and authorization. |
| `same-site` | Do not trust by default; assess subdomains and trust boundaries. |
| `cross-site` | Typically reject on sensitive endpoints, except explicitly designed cross-site flows. |
| `none` | May be user-initiated navigation; evaluate method and endpoint. |
| Header missing | Fall back to controls like CSRF tokens and `Origin` validation. |

Do not rely solely on Fetch Metadata because older clients, native clients, or intermediaries may omit the headers. Do not trust self-asserted `Sec-*` headers from non-browser clients as sole proof; combine with CSRF tokens, cookie policy, and `Origin` checks.

## 15. Safe Methods and Endpoint Design

Under HTTP semantics, safe methods such as `GET`, `HEAD`, and `OPTIONS` must never be used to trigger business state changes. State-mutating endpoints should use appropriate methods such as `POST`, `PUT`, `PATCH`, or `DELETE` and enforce CSRF protection.

Examples:

| Action | Appropriate Design |
| --- | --- |
| View account details | `GET` |
| Create transaction | `POST` |
| Change email | `PATCH` or `POST` |
| Delete API key | `DELETE` or `POST` per contract |
| Log out | `POST` or CSRF-protected flow |

Do not expose endpoints like `GET /logout`, `GET /transfer?to=...`, or `GET /delete-account`. Crawlers, preview bots, prefetchers, or attacker links can trigger `GET` without user intent to alter state.

CSRF protection must cover all state-changing operations, including logout, security settings updates, adding trusted devices, and creating/revoking credentials.

## 16. Login CSRF and OAuth/OIDC Flows

CSRF can happen even before a user has logged into the target application. **Login CSRF** occurs when an attacker forces a victim's browser to log into an attacker-controlled account or binds a wrong authentication session to the victim's browser.

### 16.1. OAuth state

In the Authorization Code Flow, the client generates an unpredictable `state` value bound to the browser's login transaction and verifies it on callback. This defends against forged callbacks or callbacks mixed up with another authorization request.

`state` must be bound to the pending browser transaction/session; never accept an arbitrary value merely because a `state` parameter appears on the callback.

### 16.2. OpenID Connect nonce

An OIDC `nonce` is generated for an authentication request and verified inside the ID Token to bind the token to that request, mitigating replay and response confusion. `nonce` serves a specific purpose; do not use it in place of API CSRF tokens.

### 16.3. PKCE

PKCE binds an authorization code to a client's code verifier and reduces code interception risks. In certain client configurations, PKCE also offers CSRF protection under the conditions of the OAuth Security BCP. However, `state`/transaction binding must still be designed and verified per profile and threat model; PKCE does not replace CSRF defenses on regular cookie-based web endpoints.

## 17. Combining Defense Layers

Do not depend on a single mechanism. A practical configuration may combine:

1. Authentication cookies with `Secure`, `HttpOnly`, host-only, and `SameSite=Lax` or `Strict` as needed.
2. CSRF tokens on all state-changing requests.
3. Custom headers for SPAs with server-side token validation.
4. `Origin`/`Referer` allowlists for browser requests.
5. Fetch Metadata to reject obvious cross-site requests.
6. Strict CORS allowlists if frontend and API have distinct origins.
7. Never using `GET` for state-changing actions.
8. Authentication and authorization independent of CSRF validation.

~~~mermaid
flowchart TD
    A["Receive request"] --> B["Identify endpoint and method"]
    B --> C{"State-changing?"}
    C -- No --> D["Normal authentication and policy"]
    C -- Yes --> E["Validate cookie/session credential"]
    E --> F["Check Origin / Referer"]
    F --> G["Check Fetch Metadata"]
    G --> H["Check CSRF token / custom header"]
    H --> I{"All checks pass?"}
    I -- No --> X["Reject, log safe reason code"]
    I -- Yes --> J["Verify JWT and authorization"]
    J --> K{"Token and permissions valid?"}
    K -- No --> X
    K -- Yes --> L["Execute side effect"]
~~~

Actual execution order may vary for performance optimization, yet no side effect may execute before completing required authentication, CSRF validation, and authorization. If a token is invalid or a verification dependency is unavailable, fail closed.

## 18. Pseudocode for CSRF Checks on Cookie-Authenticated Requests

General pseudocode:

~~~text
function handleRequest(request):
    route = resolveRoute(request)

    if route.changesState:
        if request.method in ["GET", "HEAD", "OPTIONS"]:
            reject("unsafe state-changing method design")

        session = authenticateCookieCredential(request.cookies)
        if session is invalid:
            rejectAuthentication()

        if not originAllowed(request.origin, configuredOrigins):
            rejectCsrf()

        if fetchMetadataIndicatesCrossSite(request):
            rejectCsrf()

        csrfToken = readCsrfHeaderOrFormField(request)
        if not verifyCsrfToken(session, csrfToken):
            rejectCsrf()

        authorization = authorize(session, route.requiredPermission)
        if authorization is denied:
            rejectForbidden()

        executeStateChange()
        return success()

    return handleReadOnlyRequestWithNormalAuthenticationAndAuthorization()
~~~

This is a conceptual model. Real endpoints must explicitly define methods, cookie scope, `Origin` policies, CSRF token formats, session binding, and protocol exceptions. Never create broad route-wide exemptions just because one endpoint handles cross-site callbacks.

## 19. CSRF Error Handling and Operational Observability

When CSRF validation fails:

- Reject the request before any side effect occurs.
- Return a generic response such as `403 Forbidden` or the API's documented error code.
- Never disclose expected CSRF tokens, session identifiers, or MAC details.
- Log safe internal reason codes such as `CSRF_TOKEN_MISSING`, `CSRF_TOKEN_INVALID`, `CSRF_ORIGIN_REJECTED`, or `CSRF_FETCH_METADATA_REJECTED`.
- Never log authentication cookies, CSRF tokens, or entire request bodies.
- Include a request ID to correlate logs and traces.

Some CSRF failures stem from buggy clients, stale tokens after session rotation, or frontend/API misconfigurations. Monitor error rates by route, client profile, and normalized origin profile. Do not use raw `Origin` values or session IDs as unbounded metric labels.

If CSRF failures spike from an origin or route, investigate potential attacks, CORS configurations, `SameSite` rollouts, and frontend changes. Never automatically relax CSRF validation just to suppress error counts.

## 20. Testing CSRF

Testing must cover cross-site, same-site, browser navigation, and cookie updates.

| Test Case | Expected Result |
| --- | --- |
| Valid POST request from app with valid cookie and CSRF token | Accepted if authentication/authorization succeed. |
| POST request missing CSRF token | Rejected prior to side effects. |
| Incorrect CSRF token or not bound to session | Rejected. |
| Valid auth cookie but request comes from unknown origin | Rejected per `Origin` policy. |
| Cross-site request with `Sec-Fetch-Site: cross-site` | Rejected on sensitive endpoints per policy. |
| Request from untrusted same-site subdomain | Blocked by `Origin`/token policy. |
| `SameSite=Lax` cookie in cross-site form POST | Do not rely solely on cookie behavior; CSRF checks must still protect. |
| `SameSite=None; Secure` cookie | CSRF token and `Origin` validation still enforced. |
| `GET` attempting to mutate data | Endpoint performs no side effects. |
| Session changes after login/privilege elevation | Old CSRF token rejected once binding changes. |
| CORS receives `Origin` outside allowlist | Credentialed CORS permission not granted. |
| Request missing `Origin`/`Referer` | Handled per defined fallback policy, never trusted by default. |
| OAuth callback with mismatched `state` | Transaction rejected. |
| OIDC ID Token with mismatched `nonce` | Authentication response rejected. |

### 20.1. Real Browser Testing

Cookie behavior can vary across browsers, versions, privacy settings, and third-party cookie policies. Test at minimum:

- `SameSite` `Strict`, `Lax`, and `None`.
- Top-level `GET` navigation and cross-site form `POST`.
- Same-origin, same-site different-origin, and cross-site.
- Host-only cookies versus `Domain` cookies.
- Browsers blocking third-party cookies.
- OAuth/OIDC callbacks from identity providers.

Never extrapolate overall security solely from a single test on `localhost` or one browser.

## 21. Anti-Patterns to Avoid

| Anti-Pattern | Risk | Mitigation |
| --- | --- | --- |
| Thinking signed JWTs need no CSRF protection | Cookies are still auto-sent by browsers; attackers need not know the token. | Enforce CSRF defenses for cookie-authenticated state changes. |
| Thinking `HttpOnly` prevents CSRF | Cookies are still transmitted automatically. | Combine `SameSite`, CSRF tokens, and `Origin` checks. |
| Relying solely on `SameSite` | Same-site subdomains, special flows, or differing browsers can leave gaps. | Defense-in-depth. |
| Only comparing CSRF cookie with CSRF header | Cookie injection can forge naive double-submit tokens. | Use synchronizer tokens or signed/session-bound double-submit. |
| Relying solely on CORS | Simple requests/forms can still cause side effects even if responses are unreadable. | CSRF tokens and `Origin` validation. |
| Allowing `GET` to modify state | Links, images, crawlers, or prefetches can trigger actions. | Use unsafe HTTP methods per semantics with CSRF validation. |
| Setting overly broad cookie `Domain` | Subdomains can affect cookies or perform cookie injection. | Prefer host-only cookies and `__Host-` prefix where applicable. |
| Predictable or global CSRF tokens | Attackers can forge or reuse tokens. | Random, session-bound tokens rotated at the right times. |
| Placing CSRF tokens in URLs | Leaks through history, logs, analytics, and referrers. | Send via headers or request bodies. |
| Disabling CSRF across all endpoints due to an OAuth callback | Creates overly broad exemptions. | Protect callbacks with dedicated `state`/transactions while keeping CSRF on other APIs. |
| Using `sub` alone as session binding | Distinct sessions of the same user share the binding. | Use a dedicated session identifier or synchronizer tokens. |
| Reusing the JWT signing secret as the CSRF HMAC secret | Couples two cryptographic domains and expands compromise impact. | Dedicated, purpose-specific CSRF secret. |

## 22. Implementation Checklist

**Cookies and Credentials**

- [ ] Authentication cookies include `Secure` and `HttpOnly`.
- [ ] `SameSite` is selected for actual browser flows; `None` is never used by default.
- [ ] Prefer host-only cookies; avoid broad `Domain` unless required.
- [ ] Use `__Host-` where compatible with `Secure`, `Path=/`, and no `Domain`.
- [ ] Do not transmit bearer tokens in URLs.

**CSRF Validation**

- [ ] All state-changing requests enforce CSRF protection.
- [ ] Use Synchronizer Tokens or session-bound Signed Double-Submit matching the architecture.
- [ ] Tokens are sufficiently random, session-bound, and rotated when sessions change.
- [ ] Do not use naive double-submit lacking cookie-injection protection.
- [ ] Validate `Origin`/`Referer` and Fetch Metadata per policy.
- [ ] Credentialed CORS permits specific origins only.
- [ ] `GET`/`HEAD`/`OPTIONS` perform no side effects.

**JWT and Authentication Flows**

- [ ] JWT cookies still undergo signature, issuer, audience, expiration, and profile verification.
- [ ] CSRF validation is not confused with JWT validation or authorization.
- [ ] OAuth callbacks verify `state` and OIDC checks `nonce` per profile.
- [ ] PKCE is implemented properly and not treated as a replacement for all CSRF defenses.

**Operations and Testing**

- [ ] CSRF failures are rejected prior to side effects.
- [ ] Logs contain no JWTs, cookies, or CSRF tokens.
- [ ] Metrics and alerts are tracked by normalized route/origin profiles.
- [ ] Tested cross-site, same-site, subdomain, and browser behaviors.
- [ ] Runbooks exist for CSRF failure spikes or cookie policy changes.

## 23. Standards References

- [OWASP Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Request_Forgery_Prevention_Cheat_Sheet.html): Synchronizer Token, Double-Submit Cookie, `SameSite`, `Origin`, and Fetch Metadata.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265): cookies, `Domain`, `Path`, and HTTP state management.
- [RFC 6265bis — Cookies: HTTP State Management Mechanism](https://datatracker.ietf.org/doc/draft-ietf-httpbis-rfc6265bis/): modern cookie attributes including `SameSite`; verify specification status when implementing.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): safe method semantics and HTTP semantics.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): `state` parameter in authorization requests/responses.
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636): PKCE and code verifier/challenge.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): protecting authorization flows and CSRF in OAuth.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): `nonce` and ID Token verification.
- [Fetch Metadata Request Headers](https://www.w3.org/TR/fetch-metadata/): `Sec-Fetch-Site`, `Sec-Fetch-Mode`, and `Sec-Fetch-Dest`.

**Key takeaway:** authentication cookies are automatically sent by browsers, so a valid JWT does not prove legitimate request intent. Use `SameSite` as a risk-reduction layer, session-bound CSRF tokens to verify requests, `Origin`/Fetch Metadata to validate request sources, and CORS to restrict cross-origin access. Protect every state-changing operation prior to executing side effects.
