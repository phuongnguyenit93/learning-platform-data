# Direct SPA and the Backend for Frontend Pattern

Modern web applications often have a user interface running in the browser as a **Single Page Application (SPA)**. When an SPA needs to call an API protected by OAuth 2.0, the architecture must decide whether tokens are held in the browser or on a backend dedicated to serving that interface. Two common patterns are **direct SPA** (a browser-based public client calling the API with an access token) and **Backend for Frontend (BFF)** (the backend holds the tokens, and the browser only holds an application session via a cookie).

An SPA running in the browser is a **public client**: JavaScript code, configuration, and any secrets sent to the browser can be inspected by the user or malicious code. Therefore, an SPA cannot hold a client secret like a confidential client. For user sign-in, the modern choice is the Authorization Code Flow with PKCE, using a registered redirect URI and fully verifying the OIDC response. A BFF can reduce token exposure in the browser by keeping tokens on the server and proxying requests to the API, but it requires managing cookies, CSRF, sessions, and the boundary between the backend and APIs.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, this lesson connects OAuth/OIDC with browser applications, access tokens, ID tokens, PKCE, session management, CORS, and protection against XSS/CSRF. The goal is to choose the appropriate pattern for web apps and SPAs based on risk level, operational capability, and user experience. These principles apply across all platforms and do not depend on Java, Spring, or Spring Security.

## 1. Two Main Architectures

### Direct SPA Calling APIs

In this pattern, the SPA executes the OIDC Authorization Code Flow with PKCE, receives the token response in the browser, and uses the access token to call the resource server. The browser is a public client; there is no trustworthy client secret. The access token is typically held in the application's memory for the duration needed.

```mermaid
sequenceDiagram
    participant U as User / Browser
    participant SPA as SPA
    participant OP as Authorization Server / OP
    participant API as Resource Server
    U->>SPA: Open application
    SPA->>SPA: Generate state, nonce, PKCE verifier/challenge
    SPA->>OP: Redirect Authorization Code + PKCE
    OP->>U: Sign in / consent if needed
    OP-->>SPA: Redirect callback with authorization code + state
    SPA->>SPA: Validate state and transaction
    SPA->>OP: Exchange code + code_verifier (no client secret)
    OP-->>SPA: ID token + access token
    SPA->>SPA: Verify ID token, store token per policy
    SPA->>API: API request with access token
    API->>API: Verify token, audience, scope, and policy
    API-->>SPA: API data
```

A direct SPA is suitable when APIs can be called from the browser, the organization accepts having tokens present in the browser runtime, and it has the capability to mitigate XSS, manage tokens, and handle CORS. It is usually simpler in terms of infrastructure because it does not require a separate backend solely to proxy API calls.

### Backend for Frontend (BFF)

A BFF is a backend dedicated to a single user interface or a group of interfaces. The browser authenticates with the BFF using a session cookie; the BFF performs OIDC, stores the access token/refresh token on the server side, and calls APIs on behalf of that session. The browser does not receive OAuth tokens to call APIs directly.

```mermaid
sequenceDiagram
    participant U as User / Browser
    participant BFF as Backend for Frontend
    participant OP as Authorization Server / OP
    participant API as Resource Server
    U->>BFF: Open application
    BFF-->>U: Redirect to OP
    U->>OP: Sign in / consent
    OP-->>U: Redirect callback to BFF with code + state
    U->>BFF: Callback
    BFF->>BFF: Validate state, nonce, transaction
    BFF->>OP: Exchange code + PKCE verifier, authenticate client if registered
    OP-->>BFF: ID token + access token (+ refresh token if issued)
    BFF->>BFF: Verify ID token, store tokens server-side, create session
    BFF-->>U: Set-Cookie secure session cookie
    U->>BFF: Request with session cookie
    BFF->>BFF: Verify session and CSRF
    BFF->>API: Call API with access token
    API->>API: Verify token and policy
    API-->>BFF: API data
    BFF-->>U: Application response
```

A BFF is suitable when you want to keep access tokens and refresh tokens out of the browser, need to integrate internal APIs, or want to centralize session management, token refresh, auditing, and authorization on the backend. A BFF increases the server components that must be operated and turns the cookie/session into the browser's credential; therefore, CSRF, session fixation, cookies, and proxy endpoints must be protected.

## 2. An SPA Is a Public Client and Cannot Keep a Client Secret

JavaScript sent to the browser runs in a user-controlled environment. Users can inspect the source, bundle, network requests, runtime memory, or configuration. Malicious extensions, XSS, or software on the device can read or use data held by the application.

Therefore:

- Do not embed `client_secret` in bundles, build environment variables, source maps, downloaded configuration files, or browser requests.
- Do not treat obfuscation/minification as a secret protection mechanism.
- Register the SPA as a public client and use an appropriate token endpoint authentication method, typically `none` for a public client.
- Use the Authorization Code Flow with PKCE `S256`; do not use the Implicit Flow for new applications.
- Do not use the Resource Owner Password Credentials Grant to collect user passwords in an SPA.
- Register exact redirect URIs; avoid broad wildcards or dynamic redirects based on untrusted input.
- Only request necessary scopes/resources and validate access tokens at the API.

A Client ID is not a secret; it is the public identifier of the client. Exposing the client ID is not equivalent to leaking a credential, but client registration still needs to restrict redirect URIs, grant types, scopes, and resources.

## 3. SPA Sign-In with Authorization Code Flow + PKCE

The SPA creates a new login transaction before redirecting to the OP:

1. Generate a random, unpredictable `state` and bind it to the current transaction.
2. Generate a random `nonce` if performing OIDC.
3. Generate a random PKCE `code_verifier` with sufficient entropy; compute `code_challenge` using SHA-256 and Base64URL per `S256`.
4. Store the state, nonce, verifier, and transaction metadata in an appropriate browser location with a short lifetime, bound to the tab/request.
5. Send the authorization request with `response_type=code`, `client_id`, the registered redirect URI, scopes including `openid` if OIDC is needed, state, nonce, and PKCE challenge.
6. When the callback returns, verify that `state` matches the transaction and handle any errors before using the authorization code.
7. Send the code along with `code_verifier` to the token endpoint according to the public client configuration; do not send a client secret.
8. Verify the ID token: signature, issuer, audience, expiration, nonce, and required OIDC claims.
9. Only after successful verification should the logged-in state be established in the SPA.

Abbreviated authorization request example:

```http
GET /authorize?
  response_type=code&
  client_id=browser-portal&
  redirect_uri=https%3A%2F%2Fapp.example.org%2Fcallback&
  scope=openid%20profile%20orders.read&
  state=RANDOM_STATE&
  nonce=RANDOM_NONCE&
  code_challenge=BASE64URL_SHA256_CHALLENGE&
  code_challenge_method=S256 HTTP/1.1
Host: id.example.org
```

This is an illustrative example. The client must follow the issuer configuration and client registration. `state`, `nonce`, verifier, and code must not be logged. After the callback is processed, delete the transaction data and clean up the URL so the code does not remain in the address bar or navigation history longer than necessary.

### What Does PKCE Protect?

PKCE binds the authorization code to the client that generated the `code_verifier`. If an attacker intercepts the code without the corresponding verifier, they cannot exchange the code for tokens. PKCE does not protect an access token once it has been extracted from the browser; nor does it replace state, nonce, redirect URI validation, or XSS protection.

## 4. Token Storage in a Direct SPA

After receiving the token response, the SPA must decide where and for how long to keep the tokens. No browser storage location is completely safe from XSS running in the same origin, but exposure duration and surface area can be reduced.

### Runtime Memory

Keeping the access token in application memory typically reduces the risk of tokens persisting long-term in browser storage. When a page reloads or a tab closes, the token may be lost and the application must re-run the appropriate flow. However, malicious scripts running in the same page can still read runtime variables or make requests on behalf of the user.

### `localStorage` and `sessionStorage`

Both storage types can be read by same-origin JavaScript. If XSS occurs, an attacker can extract tokens and exfiltrate them. `sessionStorage` has tab scope and a different lifecycle from `localStorage`, but it is not a secret vault. Do not store long-lived refresh tokens here just because the storage is named “session”.

### IndexedDB and Other Browser Storage Mechanisms

IndexedDB is also accessible to same-origin scripts. Using a Web Worker or encapsulating tokens in an abstraction may reduce some accidental access, but it does not turn the browser into a secret vault immune to XSS or runtime compromise. Evaluate according to the actual threat model.

| Storage Location | Advantages | Risks / Limitations |
|---|---|---|
| Memory | Short lifecycle, does not persist across reload unless restored | XSS can read or use the token in runtime |
| `sessionStorage` | Tied to browser tab/session | Same-origin script can read; data persists across tab reloads |
| `localStorage` | Easy to use, persists across reloads | Same-origin script can read; long-lived tokens in the browser |
| IndexedDB | Supports large data and asynchronous API | Not a secret vault; same-origin XSS can access |
| `HttpOnly` Cookie managed by BFF | JavaScript cannot read the cookie directly | Cookies are sent automatically with requests so CSRF protection is required; the browser can still be driven by XSS |

For a direct SPA, prioritize reducing token lifetime, keeping access tokens in memory when possible, and limiting refresh token storage. If persistent sessions or long-lived refresh tokens are needed, consider a BFF instead of expanding token storage in the browser.

## 5. XSS Is a Major Risk for SPAs

Cross-Site Scripting (XSS) allows malicious code to run within the application's origin. For a direct SPA, XSS can:

- Read access tokens/refresh tokens if they are stored in JavaScript-accessible storage.
- Call APIs with the user's privileges even if the token cannot be read directly.
- Alter the UI to trick users into entering information.
- Read API data already loaded into the DOM or state.
- Inject scripts to monitor behavior and exfiltrate data.

With a BFF, `HttpOnly` prevents JavaScript from reading the session cookie, but XSS can still send same-origin requests through the browser, read responses the page is allowed to access, and perform actions on behalf of the user. A BFF reduces the ability to extract raw OAuth tokens; it does not eliminate XSS.

XSS mitigation measures:

- Encode output according to HTML, attribute, URL, and JavaScript contexts.
- Avoid putting untrusted data into `innerHTML` or dangerous DOM sinks; use safe rendering APIs.
- Use a strict Content Security Policy (CSP), preferring nonces/hashes over broad `unsafe-inline`.
- Consider Trusted Types for supported applications.
- Minimize third-party scripts, tag managers, and unnecessary dependencies.
- Manage dependencies, verify sources, and apply patches.
- Do not place access tokens in URLs, fragments, analytics, crash reports, or logs.
- Restrict API permissions and token lifetimes to limit impact if a token is exposed.

## 6. BFF Holds Tokens on the Server Side

In the BFF pattern, the browser only communicates with the application/BFF origin using a session cookie. The BFF stores OAuth tokens in a server-side session or protected token store. When the browser invokes a feature, the BFF validates the session, checks CSRF, retrieves the appropriate access token, and calls the downstream API.

Benefits:

- Access tokens and refresh tokens do not need to be sent to JavaScript.
- Client secrets (if the BFF is a confidential client) are kept on the server.
- The backend can centrally control audience, scope, token refresh, auditing, and timeouts.
- The browser only needs to manage a session cookie rather than multiple types of OAuth tokens.
- Same-origin endpoints can be used to reduce CORS configuration between the SPA and BFF.

Costs and risks:

- Requires operating a backend, session store, scale-out, and infrastructure protection.
- Cookies are automatically sent with requests, so CSRF must be handled.
- The BFF becomes a centralized point that can access tokens and requires very strict privilege boundaries.
- If the BFF becomes an arbitrary proxy, attackers can abuse it to call APIs outside the intended scope.
- XSS can still act within the user's session even without reading the `HttpOnly` cookie.

### A BFF Is Not an Open Proxy

The BFF should expose specific business endpoints, such as `/api/orders` or `/api/profile`, instead of an endpoint like `/proxy?url=...` that lets the browser specify arbitrary hosts/paths. The BFF must:

- Allowlist downstream services and permitted routes.
- Restrict HTTP methods, resources, and scopes per feature.
- Not forward arbitrary cookies/headers from the browser to downstream services.
- Strip client-supplied identity headers.
- Not become an SSRF proxy capable of reaching metadata endpoints or internal networks.
- Check user permissions on the resource before calling the API.
- Use tokens with the exact API audience and least privilege.

## 7. BFF Session Cookie Management

The browser receives a session cookie from the BFF, not an access token. The cookie is a bearer credential for the application session and must be protected.

Key attributes:

| Attribute | Purpose |
|---|---|
| `Secure` | Only send the cookie over HTTPS |
| `HttpOnly` | Prevent JavaScript from reading the cookie directly |
| `SameSite` | Restrict when the cookie is sent in certain cross-site contexts |
| `Path` | Limit the paths to which the cookie is sent; typically `/` for session cookies |
| `Domain` | Avoid expanding the cookie to unnecessary subdomains; omit this attribute if sharing is not needed |
| `Max-Age`/`Expires` | Control browser-side cookie lifetime |

Host-only cookie example:

```http
Set-Cookie: __Host-app_session=OPAQUE_RANDOM_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
```

The `__Host-` prefix requires the cookie to be set with `Secure`, `Path=/`, and without `Domain` in browsers supporting this rule. The session ID should be a random value containing no user data or tokens. The BFF looks up the session ID in the server-side store.

`SameSite=Lax` is often suitable for many web applications, though the actual choice depends on redirect/login flows and how browsers handle cookies. `Strict` may affect navigation from external sites; `None` requires `Secure` and causes cookies to be sent in appropriate cross-site contexts. Do not rely on `SameSite` as a replacement for CSRF tokens and `Origin` checks on sensitive actions.

### Session Lifecycle

- Generate a new session ID after successful login; do not retain a browser-supplied pre-authentication session ID.
- Rotate the session ID after privilege elevation or step-up authentication when required by policy.
- Enforce idle timeouts and absolute timeouts.
- Revoke the server-side session on logout, account disablement, refresh reuse, or security events per policy.
- Clear the cookie in the browser on logout using matching name, path, and domain attributes.
- Do not place access tokens/refresh tokens in browser cookies just because the cookie has `HttpOnly`.

## 8. CSRF in the BFF Pattern

Cross-Site Request Forgery (CSRF) occurs when the browser automatically sends a session cookie to the BFF while the request is initiated from another site. Because the cookie is automatically attached by the browser, an attacker can cause the user's browser to execute an action if the endpoint lacks CSRF protection.

Commonly combined defenses:

- Synchronizer token: the server creates a CSRF token bound to the session; the browser sends it back in a custom header or request field.
- Double-submit cookie with appropriate signing/binding if the architecture uses this pattern.
- Validate `Origin` and/or `Referer` against an exact origin allowlist for state-changing requests.
- Use `SameSite` as an additional defense layer.
- Do not use GET for data-modifying operations.
- Validate content type and custom headers according to the endpoint contract.
- Restrict CORS and do not allow untrusted origins to use credentials.

Do not treat `SameSite` as the sole solution. Certain valid cross-site flows, older browsers, or cookie configurations can alter assumptions. CSRF tokens must be validated on every endpoint that can change state or perform sensitive actions.

## 9. CORS: Browser Origin Control, Not Authorization

Cross-Origin Resource Sharing (CORS) is a browser mechanism used to decide which origin's JavaScript is allowed to read a cross-origin response. CORS does not authenticate users, does not verify access tokens, and does not replace authorization at the API.

If a direct SPA calls an API at a different origin, the API needs appropriate CORS configuration:

- Exact origin allowlist, e.g., `https://app.example.org`.
- Only allow necessary methods and headers.
- Only enable credentials if cookies are genuinely needed; never combine `Access-Control-Allow-Credentials: true` with wildcard origin `*`.
- Handle `OPTIONS` preflight requests properly.
- Do not arbitrarily reflect the `Origin` value sent by the request.
- Do not treat a request not being blocked by CORS as proof that the caller is authorized.

When the BFF and SPA are deployed on the same origin, most CORS configuration for browser-to-BFF calls can be avoided. When the BFF calls APIs server-to-server, browser CORS does not apply to that backend connection; the BFF must still verify tokens and authorization as usual.

## 10. Comparing Direct SPA and BFF

| Criterion | Direct SPA | Backend for Frontend |
|---|---|---|
| OAuth client | Public client | Typically a confidential client on the server |
| Where access token is kept | Browser runtime | Server-side session/token store |
| Where refresh token is kept | Avoid if possible; if used, requires appropriate rotation/sender constraint policy | Server-side, protected |
| Browser credential | Tokens may reside in JS runtime | Opaque session cookie |
| XSS | Can steal tokens and call APIs | Harder to read cookie/tokens, but can still drive the session and read page data |
| CSRF | Explicitly sending tokens in Authorization header reduces cookie-based CSRF; still requires XSS defense and request checks | Clear cookie-based risk; requires CSRF token/Origin/SameSite |
| CORS | Often needed if API is on a different origin | Can use same-origin for browser-to-BFF |
| Operations | Less backend infrastructure | Requires backend, session store, and proxy policy |
| API integration | Browser calls API directly | BFF calls API server-to-server |
| Best suited for | APIs designed for browsers where the organization accepts tokens in the browser | Applications needing server-side token storage, internal APIs, or centralized session control |

There is no single best choice for every system. The decision depends on data sensitivity, XSS/CSRF threat model, offline requirements, backend operational capability, API types, and IdP policy.

## 11. Refresh Tokens in SPAs and BFFs

Access tokens should have a lifetime commensurate with risk. When a token expires, the client can request a new token using a refresh token if the AS issues one and policy permits. However, a refresh token is a high-value credential, especially when it persists in the browser.

### Direct SPA

If the AS issues a refresh token to a public client, mechanisms per OAuth Security BCP and provider capabilities must be applied, such as refresh token rotation or sender constraints, lifetime limits, and reuse detection. The client must atomically update the new refresh token after each refresh, avoiding two concurrent requests using the same token. If an old token is reused, the AS may revoke the token family and require re-authentication.

Do not store long-lived refresh tokens in `localStorage` just to maintain login across reloads. If the experience requires persistent sessions, evaluate a BFF or the IdP's session mechanism. Do not assume `prompt=none` always works in an iframe because browser privacy controls may block third-party cookies.

### BFF

The BFF stores refresh tokens on the server, coordinates single-flight refreshes, and does not return refresh tokens to the browser. When rotation succeeds, update the token server-side before processing subsequent requests. If refresh fails with `invalid_grant`, delete invalid credentials, invalidate/mark the session as requiring re-authentication, and avoid infinite retries.

### Do Not Confuse Refresh Tokens with Session Cookies

A BFF session cookie identifies the session at the BFF; a refresh token is an OAuth credential sent to the token endpoint. The two have different lifecycles and scopes. Deleting a cookie in the browser does not automatically revoke a refresh token; revoking a refresh token does not necessarily invalidate already-issued JWT access tokens immediately.

## 12. ID Tokens and Access Tokens in Browser Applications

An ID token is used by the client to verify the OIDC sign-in event. An access token is used to call a resource server. Do not send an ID token to an API as a bearer credential. Do not read claims from an unverified access token to make identity decisions on your own.

| Token | Who Uses It? | What Is It Used For? | Where Is It Stored in BFF? |
|---|---|---|---|
| ID token | OIDC client/BFF | Verify issuer, subject, audience, nonce, and authentication event | Necessary claims/session context can be stored; avoid redundant storage |
| Access token | Resource server | Access APIs with the right audience/scope | Server-side token store |
| Refresh token | Client/BFF and token endpoint | Obtain new access tokens per grant | Server-side token store; never sent to browser |
| Session cookie | Browser sent to BFF | Identify the application session | Cookie contains only an opaque session ID, no OAuth tokens |

A direct SPA must verify the ID token per OIDC before creating a logged-in state. The API independently verifies the access token by issuer, audience, signature/status, expiration, and scope. A BFF must perform those checks on the server side as well.

## 13. Callbacks and URL Protection

The authorization code usually returns to the redirect URI in the callback query string. The code is short-lived and single-use, yet it still needs protection against leakage via browser history, referrer headers, logs, and third-party scripts.

Practices:

- Use a minimal callback route that does not load analytics or third-party scripts before processing the code.
- Validate state and transaction before exchanging the code.
- Exchange the code as soon as possible, then strip sensitive query parameters from the URL using appropriate navigation/history replacement.
- Use `Referrer-Policy: no-referrer` or an appropriate policy to reduce sending callback URLs to other origins.
- Do not log full callback URLs, codes, states, nonces, or PKCE verifiers.
- Do not allow wildcard redirect URIs or callback routes that forward to user-specified URLs.
- With a BFF, the callback is usually handled server-side; the browser only receives the session cookie after tokens have been verified.

## 14. Logout and Session Termination

Logout must clearly specify which session the user is ending:

- **SPA local logout:** clears in-memory tokens and application state; does not necessarily end the OP session.
- **BFF logout:** revokes the server-side session, clears the browser cookie, and handles refresh tokens per policy.
- **OP/IdP logout:** ends the session at the OP; may affect SSO for other clients depending on the supported logout mechanism.
- **Token revocation:** sends refresh/access tokens to the revocation endpoint when supported by the AS; impact on access tokens depends on the resource server.
- **RP-initiated/front-channel/back-channel logout:** coordinates session termination between the OP and relying parties according to the deployment profile.

In a BFF, the typical sequence is to mark the session invalid on the server, revoke the refresh token if needed, delete the session store entry, and send an expired cookie. Do not simply delete the cookie and leave the session/tokens active indefinitely. If OP logout is required, use the registered OIDC endpoint and flow, validating `state` and redirect URI.

## 15. Protecting the BFF from Proxy Abuse and SSRF

Because a BFF holds tokens capable of calling multiple APIs, an overly generic proxy endpoint can become a confused deputy or SSRF primitive. Do not let the browser choose arbitrary target URLs. Design the BFF around business operations:

- Fixed routes per function.
- Downstream host/resource allowlist.
- HTTP method allowlist and input validation.
- Distinct audience/scope per API.
- Check subject permissions on the resource before calling downstream.
- Strip browser-sent `Authorization`, `Cookie`, `X-User`, and `X-Role` headers before constructing server-side requests.
- Do not automatically follow redirects from downstream services to untrusted hosts.
- Block access to metadata endpoints, loopback, link-local, and management networks unless they are valid targets.
- Limit request/response sizes, timeouts, rate, and concurrency.
- Audit subject, actor, resource, and outcome without logging tokens.

A BFF must not use its own permissions to do anything the caller asks for. Maintain proper subject, tenant, and authorization context, or use token exchange/delegation per policy.

## 16. Same-Origin Deployment and Trust Boundaries

A common deployment pattern is serving the SPA and BFF under the same origin, e.g., `https://app.example.org` with application APIs under `/api/*`. This can simplify cookies and CORS. However, same-origin does not automatically make every endpoint secure.

- Do not serve untrusted user content from the same origin that has access to read the session.
- Do not use a wildcard subdomain for cookie Domain if subdomains do not share the same trust level.
- Separate origins for uploaded content or user-controlled content when appropriate.
- Apply CSP, HSTS, TLS, dependency controls, and session protection.
- Verify Origin/CSRF for state-changing endpoints.
- Do not trust reverse proxy headers unless the proxy is authenticated and properly configured.
- Restrict the BFF's permissions strictly to the required downstream resources.

If the SPA and BFF are on different origins, configure CORS/credentials carefully, set appropriate cookie SameSite attributes, and enforce CSRF protection. Do not loosen `Access-Control-Allow-Origin` to resolve integration errors without identifying trusted origins.

## 17. Choosing a Pattern by Scenario

| Scenario | Consideration Direction | Rationale |
|---|---|---|
| SPA calling public APIs designed for browsers, short-lived tokens | Direct SPA + Authorization Code/PKCE | Less infrastructure; API validates access tokens directly |
| Enterprise app accessing sensitive internal APIs | BFF | Keeps tokens server-side; centralizes API and session control |
| Browser needs long-lived refresh tokens | Prefer evaluating BFF | Avoids keeping long-lived refresh tokens in JS-accessible storage |
| Multiple internal APIs with different audiences/scopes | BFF or gateway with policy/token exchange | Can obtain resource-specific and downscoped tokens |
| App needs prolonged offline operation | Carefully evaluate direct SPA and refresh policy; may need a native client | Browser storage and XSS increase risk for long-lived tokens |
| API supports strict CORS and org has strong browser protection capabilities | Direct SPA may fit | Browser calls cross-origin API with an exact allowlist |
| Want same-origin session cookies without sending tokens to the browser | BFF | Browser only holds an opaque session cookie |

These are considerations, not rigid rules. Build a threat model and evaluate data, users, browsers, APIs, IdP, and operational capabilities before deciding.

## 18. Common Pitfalls

| Pitfall | Consequence | Prevention |
|---|---|---|
| Embedding client secret in SPA | Secret can be extracted from bundle/runtime | SPA is a public client; use PKCE without a secret |
| Using Implicit Flow for new apps | Tokens appear directly in browser redirects with legacy risks | Authorization Code Flow + PKCE |
| Storing long-lived refresh tokens in localStorage | XSS can steal session-maintaining credentials | Prefer BFF or rotation/sender constraint and appropriate lifetime |
| Assuming `HttpOnly` eliminates XSS | XSS can still send requests and read page data | CSP, output encoding, dependency hygiene, CSRF for BFF |
| Treating SameSite as a replacement for CSRF tokens | Some cross-site requests or configurations remain risky | Combine CSRF token, Origin validation, and SameSite |
| Using CORS as authorization | Requests can still reach API from non-browser clients | API independently validates tokens and permissions |
| BFF proxying arbitrary URLs | SSRF, confused deputy, and token exfiltration | Route/downstream allowlist, policy, and input validation |
| Sending ID token to API | API receives wrong token type/audience | Send only access tokens intended for the resource server |
| Using one access token for all APIs | Token substitution / cross-resource acceptance | Separate audiences, token exchange/downscoping when needed |
| Skipping state/nonce validation | CSRF, login mix-up, or mismatched transaction tokens | Verify state, nonce, issuer, and PKCE transaction |
| Not cleaning callback URL | Code can leak via history/logs/referrer | Process callback promptly and strip sensitive query params |
| Only deleting cookies on logout | Server-side session or refresh token stays active | Revoke server-side session and revoke tokens per policy |
| Concurrent refresh across multiple tabs | Rotation reuse detection may revoke the token family | Single-flight/token broker or centralized BFF session |

## 19. Implementation Checklist

- Is the SPA registered as a public client without any embedded client secret?
- Does the login flow use Authorization Code + PKCE `S256`?
- Are redirect URIs exact, without broad wildcards or open redirects?
- Does the client generate/verify state and nonce, and validate the issuer and ID token?
- Does the SPA keep access tokens in memory where appropriate and avoid long-term storage in browser storage?
- If refresh tokens are issued to the SPA, are rotation or sender constraints, reuse detection, and lifetime limits in place?
- Does the BFF keep tokens server-side so the browser only receives an opaque session ID?
- Do BFF cookies have `Secure`, `HttpOnly`, `SameSite`, and appropriate Domain/Path scoping?
- Is the session ID rotated after login/step-up and configured with idle/absolute timeouts?
- Does the BFF enforce CSRF token/Origin validation for state-changing requests?
- Does CORS have an exact origin allowlist, minimal methods/headers, and no wildcard with credentials?
- Does the API independently validate access tokens, issuer, audience, expiration, and scopes?
- Does the BFF expose business endpoints and downstream allowlists rather than an arbitrary URL proxy?
- Are browser-sent identity headers stripped before constructing trusted context?
- Are CSP, output encoding, dependency hygiene, and third-party script controls enforced?
- Is the callback processed promptly without logging codes/tokens and with URL cleanup?
- Does logout terminate the server-side session, clear cookies, and revoke tokens per policy?
- Are tests covering XSS, CSRF, CORS, session fixation, token theft, refresh races, and proxy abuse?

## 20. Reference Standards

- **OAuth 2.0 – RFC 6749:** authorization code, access token, refresh token, and client registration.
- **Proof Key for Code Exchange (PKCE) – RFC 7636:** binding the authorization code to the client that initiated the transaction.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** recommendations for protecting OAuth clients, redirects, tokens, and refresh tokens.
- **OpenID Connect Core 1.0:** authentication request, ID token, and identity verification.
- **OAuth 2.0 Token Revocation – RFC 7009:** revoking access tokens/refresh tokens at the AS.
- **OAuth 2.0 for Native Apps – RFC 8252:** principles of using external user-agents for native apps; useful when comparing SPAs with mobile apps.
- **OWASP Cross-Site Scripting Prevention Cheat Sheet:** XSS mitigation principles.
- **OWASP Cross-Site Request Forgery Prevention Cheat Sheet:** CSRF defenses for cookie-based applications.
- **OWASP HTML5 Security Cheat Sheet:** risks of browser storage and web applications.

Direct SPA and BFF are two ways of structuring OAuth boundaries in browser applications. Direct SPA is simpler but must protect tokens within the JavaScript environment; BFF keeps tokens on the server while the browser only holds a session cookie, in exchange for managing CSRF, sessions, and proxy policies. Regardless of the chosen pattern, applications still require Authorization Code + PKCE, purpose-appropriate token validation, least-privilege scopes/audiences, and browser protection against XSS.