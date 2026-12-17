# Do Not Embed Secrets or Tokens in Frontend Code

JavaScript, HTML, CSS, and assets downloaded to a browser all reside in an environment that users can observe, copy, and analyze. Consequently, a browser application is a **public client**: it cannot keep a `client_secret`, private key, or credential packaged inside the frontend confidential. Build-time environment variables, configuration files, source maps, and minified bundles do not establish a security boundary either; if a value is sent to the browser, users can extract it.

In OAuth 2.0 and OpenID Connect, a frontend may need to receive an access token in certain SPA architectures, yet that token must be treated as a credential exposed to compromise if JavaScript is breached. Never embed pre-populated access tokens, refresh tokens, ID tokens, or secrets into source code or bundles. Prefer a Backend-for-Frontend (BFF) to keep tokens server-side; if an SPA acts directly as an OAuth client, use Authorization Code + PKCE, minimize token lifetime and scope, avoid durable storage, and defend the application against XSS.

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module. The module focuses on distinguishing OAuth 2.0 used for authorization from OpenID Connect used for authentication, understanding authorization codes, PKCE, scopes, access tokens and ID tokens, token verification, session management, consent, refresh and revocation, and attack defenses applied to web, mobile, and service applications. The content applies at a general protocol and security architecture level without depending on Java, Spring, or specific frameworks.

## 1. Why Can Frontend Code Not Keep Secrets?

When a user opens a browser application, the browser must download all code and data needed to run the app. Users can:

- Inspect HTML, JavaScript, CSS, JSON, and requests in Developer Tools.
- Download bundles locally and search for credential strings.
- Read source maps if exposed publicly or accidentally shipped.
- Inspect runtime variables, network requests, browser storage, and page memory.
- Install extensions with permissions to read or alter page contents.
- Analyze configuration files served alongside the frontend or bundled into it.

Minification, obfuscation, encrypting strings in JavaScript, or cryptic variable names only make analysis less convenient; they do not create confidentiality. If the frontend possesses enough information to decrypt a secret, the user can extract that information too.

### Build-Time Environment Variables Are Not a Secret Store

Many build tools inline environment variables directly into the bundle. Example:

```javascript
const clientSecret = "${PUBLIC_CLIENT_SECRET}";
```

Or configuration:

```text
VITE_CLIENT_SECRET=super-secret-value
REACT_APP_API_TOKEN=long-lived-token-value
NEXT_PUBLIC_PRIVATE_KEY=...
```

Variables with public prefixes or referenced in frontend code get baked into the build output. Even if the variable name does not appear verbatim, its value can still reside inside shipped JavaScript. Safe rule: treat every value sent to the browser as public.

## 2. Public Clients vs. Confidential Clients

OAuth classifies clients by their ability to keep credentials secret:

| Client Type | Can Keep Secrets Safely? | Examples | Appropriate Method |
|---|---|---|---|
| Public client | Cannot be guaranteed | SPAs running directly in browsers, user-distributed native apps, CLIs without an isolated secure environment | Authorization Code + PKCE; no static client secret. |
| Confidential client | Can keep credentials inside a controlled server environment | Web backends, BFFs, service-to-service workloads | Client authentication such as private key JWT, mTLS, or policy-protected secrets. |

An SPA does not become a confidential client simply because its source code is minified or because a client secret was injected during CI/CD. Once the bundle reaches the browser, anyone can extract the value. `client_id` is normally a public identifier for the client and does not require secrecy; `client_secret`, private keys, and client authentication credentials are what must be protected.

Never embed a private key used to sign `private_key_jwt` in frontend code. Attackers can extract the key from the bundle or runtime and impersonate the client. If confidential client authentication is required, perform it on a backend/BFF or workload with a proper key store.

## 3. Never Embed Static Tokens in Source or Bundles

Never place the following values in source code, HTML, JavaScript bundles, public config files, test fixtures, or release artifacts:

- Pre-provisioned access tokens, even “test-only” tokens still valid in live environments.
- Refresh tokens or token families issued for shared accounts.
- User or service-account ID tokens.
- Client secrets, client assertions, private keys, or passwords.
- API keys granting access to real data or billable APIs.
- Session cookies, session IDs, or bearer credentials.

Insecure example:

```javascript
// Do not do this: anyone downloading the bundle can extract the tokens.
const accessToken = "eyJhbGciOi...production-token...";
const refreshToken = "0.Abc123...long-lived-refresh-token...";

fetch("https://api.example.test/v1/profile", {
  headers: { Authorization: `Bearer ${accessToken}` }
});
```

Even with short-lived tokens, static embedding creates risk: anyone downloading the bundle can use the token while it remains valid, and artifacts may linger in caches, CDNs, registries, source control, or backups longer than intended.

### Public Identifiers Are Not Secrets

A frontend may require `client_id`, issuer URL, authorization endpoint, token endpoint, redirect URI, or scope names. These are typically public metadata needed to initiate OAuth/OIDC transactions. Still, ensure endpoints and issuers come from trusted configuration; never take them from untrusted inputs that could send credentials to attacker-controlled domains.

## 4. Preferred Architecture: Backend-for-Frontend (BFF)

A BFF places a frontend-dedicated backend between the browser and the Authorization Server/APIs. The backend is a confidential client and retains access tokens/refresh tokens on the server side. The browser receives only an application session cookie, never refresh tokens.

Overview flow:

1. Browser accesses the BFF and receives a session cookie with appropriate `Secure`, `HttpOnly`, and `SameSite` flags.
2. When login is needed, the BFF starts the Authorization Code Flow, storing `state`, PKCE verifier, and transaction data on the server.
3. Browser redirects to the Authorization Server; user signs in and consents.
4. Authorization Server redirects the browser back to the BFF callback with an authorization code.
5. BFF exchanges the code at the token endpoint, authenticates the client per registered method, and verifies OIDC results if applicable.
6. BFF stores tokens server-side in a protected session/token store.
7. Browser calls the BFF with its session cookie; BFF calls downstream APIs with the appropriate access token.
8. Refresh tokens are sent only by the BFF to the token endpoint; business APIs receive only access tokens.

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant F as BFF
    participant AS as Authorization Server
    participant API as Resource Server
    U->>B: Open application
    B->>F: Request + session cookie
    F-->>B: Redirect to authorization endpoint
    B->>AS: Authorization Code request
    AS-->>B: Redirect callback with code/state
    B->>F: Callback
    F->>AS: Exchange code + PKCE verifier + client authentication
    AS-->>F: Access token + refresh token (+ ID token if OIDC)
    F->>F: Store tokens in server-side store
    F-->>B: HttpOnly/Secure session cookie
    B->>F: API request via BFF + session cookie
    F->>API: Request + access token
    API-->>F: API response
    F-->>B: Necessary data response
```

Advantages of a BFF:

- Refresh tokens and client credentials never enter the browser.
- The backend controls refreshes, rotation, revocation, and token storage.
- The browser does not have to manage access tokens for individual APIs.
- API allowlists, response filtering, and permission checks can be enforced server-side.

A BFF does not remove all risks. XSS can still trigger actions inside the browser session if the page is compromised, even though JavaScript cannot read the `HttpOnly` cookie. The BFF also needs defenses against CSRF, session fixation, open redirects, SSRF, and per-request authorization checks.

## 5. BFF Session Cookies Must Be Configured Securely

With a BFF, the browser typically holds only a random session cookie. The cookie should include:

- `Secure`: transmitted only over HTTPS.
- `HttpOnly`: JavaScript cannot read the cookie value.
- `SameSite=Lax` or `Strict` if navigation flows permit; `None` only when cross-site transmission is truly required and always paired with `Secure`.
- `Path` and `Domain` restricted to the required scope; prefer host-only cookies.
- Lifetime aligned with application session and logout policies.

Example:

```http
Set-Cookie: __Host-app_session=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

The `__Host-` prefix enforces cookie constraints such as `Secure`, `Path=/`, and omitting `Domain`. The server must rotate the session ID after login or privilege elevation to prevent session fixation. The session ID must be random, high-entropy, and contain no tokens or decodable user data.

`HttpOnly` stops JavaScript from reading cookies, but does not inherently prevent CSRF. Because cookies are sent automatically by the browser, the BFF requires CSRF tokens, `Origin`/`Referer` validation per policy, appropriate SameSite, and additional guards on state-changing actions.

## 6. When an SPA Directly Acts as an OAuth Public Client

Some SPA architectures call the Authorization Server and Resource Server directly without a BFF. In that case, the browser is a public client. The SPA uses no client secret and should use Authorization Code Flow + PKCE with `S256`.

Basic flow:

1. SPA generates a random `code_verifier` via a CSPRNG and retains it in runtime for the current transaction.
2. SPA computes `code_challenge` using `S256` and directs the browser to the authorization endpoint.
3. Authorization Server authenticates the user and redirects back to the redirect URI with an authorization code.
4. SPA verifies `state`, retrieves the matching `code_verifier`, and exchanges the code at the token endpoint.
5. SPA receives the access token; if OIDC was requested, receives and validates the ID token per appropriate library/profile.
6. SPA sends the access token to APIs with the matching audience.

```mermaid
sequenceDiagram
    participant SPA as SPA in Browser
    participant AS as Authorization Server
    participant API as Resource Server
    SPA->>SPA: Generate code_verifier and S256 code_challenge
    SPA->>AS: Authorization request + code_challenge + state + nonce
    AS-->>SPA: Callback with authorization code
    SPA->>SPA: Verify state
    SPA->>AS: Token request + code_verifier
    AS->>AS: Match PKCE challenge
    AS-->>SPA: Access token (+ ID token if OIDC)
    SPA->>API: API request + access token
    API-->>SPA: API response
```

PKCE protects the authorization code from being exchanged by parties without the verifier. PKCE does not encrypt the access token, does not shield tokens from XSS, and does not turn an SPA into a confidential client. If malicious scripts execute inside the SPA's origin, they can observe runtime data or call APIs on the user's behalf.

## 7. Managing Access Tokens in an SPA

If an SPA holds access tokens directly, assume those tokens can be read by any JavaScript running in the origin. No browser storage turns a token into a secret against XSS.

Risk-reduction practices:

- Keep access tokens in application memory whenever possible rather than persisting them in `localStorage`.
- Avoid `localStorage`, `sessionStorage`, IndexedDB, or Cache Storage for refresh tokens and long-lived credentials; these areas are readable by same-origin JavaScript.
- Keep access token lifetimes short relative to UX and policy; never request broader privileges than needed.
- Never put tokens in URLs, query strings, fragments, browser history, DOM, data attributes, or analytics events.
- Send access tokens only to APIs with matching audience/resources over HTTPS.
- Never log tokens to the console, error messages, crash reports, telemetry, or source maps.
- Clear tokens from state upon logout, account switch, or session expiry; note that client-side deletion does not replace revocation at the Authorization Server.
- Avoid sharing tokens via `postMessage`; if unavoidable, strictly validate exact `origin`, `source`, and message schema, and never use wildcard `*` for sensitive data.

Keeping tokens in memory reduces token persistence after closing a tab or reloading, yet does not stop malicious scripts running during the session. XSS can read memory, intercept fetch functions, or issue API requests as the user. Combine with XSS prevention and consider a BFF if data or privileges are highly sensitive.

## 8. Refresh Tokens in the Browser Require Careful Evaluation

Refresh tokens can mint new access tokens and often have separate lifetimes/rotation rules. Putting refresh tokens into the browser increases impact if XSS or malicious extensions capture the credential.

Prefer a BFF so refresh tokens exist solely on the server. If an SPA must use refresh tokens directly, deploy only when the Authorization Server supports public clients under current policy and enforces measures such as:

- Refresh token rotation, or sender-constrained tokens where supported by the browser/client profile.
- Reuse detection for old tokens and revocation of the token family per policy.
- Bounded absolute lifetime and inactivity lifetime.
- Least-privilege scopes and restricted audience.
- Minimal storage, avoiding localStorage whenever safer options exist.
- Concurrency coordination across tabs and handling crashes/timeouts per provider contract.
- Grant revocation on logout/disconnect and incident procedures for exposed tokens.

Rotation does not make a browser immune to XSS. Malicious scripts can still obtain fresh tokens or use them while the session remains active. Never assume every Authorization Server allows SPAs to receive refresh tokens; verify provider documentation, metadata, and policies.

## 9. Do Not Use an ID Token as an Access Token

An OIDC ID token describes the authentication result for the client, typically with `client_id` as its audience. An access token is meant for a Resource Server and carries the audience/resource matching the API. The two tokens are not interchangeable.

- Never send an ID token to an API to access data.
- Never use an access token as proof of UI login without an appropriate profile.
- Never embed static ID tokens in bundles or fixtures.
- Never place ID tokens in URLs or analytics.
- Validate the ID token per OIDC before trusting identity claims.

If an SPA receives an ID token in runtime, it can still be read by same-origin JavaScript. Do not treat ID tokens as secrets that can be safely stored in the frontend. A BFF can validate the ID token server-side and issue only a session cookie to the browser.

## 10. Why “Hiding Secrets” Techniques Fail

| Technique | Why It Does Not Protect |
|---|---|
| Minifying or obfuscating bundles | Users still download the bundle and can search strings or inspect runtime. |
| Encrypting secrets and decrypting in JavaScript | The decryption key or sufficient logic to decrypt also resides in the browser. |
| Putting secrets in `.env` before build | Referenced values get compiled into build artifacts. |
| Putting secrets in public JSON files | The browser downloads the file, so users can read it. |
| Merely hiding buttons in the UI | Users can call APIs directly with crafted requests. |
| Relying on CORS to hide API credentials | CORS governs browser cross-origin response reading; it does not keep bundled secrets confidential or replace API authorization. |
| Using `Referer` or User-Agent for client auth | These headers can be forged and do not prove client identity. |
| Putting tokens inside JavaScript closures | XSS can still invoke functions or inspect runtime state depending on implementation. |
| Using localStorage due to same-origin isolation | Same-origin XSS can read localStorage. |
| Putting tokens in URL fragments | Fragments can appear in browser state, scripts, and history; not a secret store. |

## 11. XSS Is a Critical Risk When Tokens Live in the Frontend

Cross-Site Scripting (XSS) lets untrusted scripts execute in the application's origin. Once present, scripts can:

- Read tokens from localStorage/sessionStorage/IndexedDB.
- Read runtime variables or token objects if any access path exists.
- Call APIs with the user's permissions and read responses exposed to the app.
- Alter page contents to trick users into consenting or confirming actions.
- Exfiltrate data via network requests.

XSS mitigation measures:

1. Avoid inserting untrusted HTML; use safe text rendering and context-aware encoding.
2. Sanitize HTML only when rendering user-supplied rich content is genuinely necessary.
3. Enforce a strict Content Security Policy, preferring nonces/hashes and restricting `unsafe-inline`/`unsafe-eval`.
4. Consider Trusted Types in supported browsers to curb DOM XSS.
5. Control dependencies, lockfiles, package provenance, and library update workflows.
6. Use Subresource Integrity where appropriate for pinned external static assets.
7. Avoid unnecessary third-party scripts on login/callback pages.
8. Disallow arbitrary scripts from CMS/tag managers inside contexts with token access.
9. Test XSS across DOM, reflected, and stored vectors.

CSP and Trusted Types are defense-in-depth, not guarantees against XSS. When a frontend has token access, every same-origin script must be treated as part of the trusted computing base.

## 12. Controlling Dependencies, Source Maps, and Release Pipelines

Secrets can leak unintentionally into artifacts through build pipelines:

- Production environment variables compiled into bundles.
- `.env.production`, JSON configs, or test fixtures packaged into releases.
- Public source maps exposing source code or credential strings.
- Build logs or artifact registries preserving sensitive values.
- CI caches or static hosts still serving older builds with exposed tokens.
- Malicious package dependencies reading runtime state or network requests.

Controls:

- Separate public variables from secrets at the pipeline level; fetch server secrets exclusively from a secret manager.
- Do not pass server secrets into frontend build steps unless strictly unavoidable.
- Scan repositories, artifacts, and source maps for secrets before release.
- Restrict access to source maps; upload only to controlled error monitoring rather than serving them publicly if unnecessary.
- Pin and audit dependencies, minimize third-party scripts, and restrict tag manager permissions.
- If a secret ever appears in an artifact, rotate/revoke the credential at the source; deleting old artifacts does not make an exposed credential safe.
- Purge CDNs/caches to remove artifacts containing exposed credentials per incident response procedures.

## 13. APIs Must Still Verify Permissions Independently

Keeping secrets out of the frontend does not mean APIs can trust every request arriving from the browser. `client_id`, origin, or CORS do not prove a user is authorized to access data.

Resource Servers must:

1. Accept only access tokens issued by the right issuer for the right audience/resource.
2. Verify signatures or introspection, expiration, token type, and required claims.
3. Check scopes/delegated permissions or app permissions per token profile.
4. Derive subject/workload and tenant strictly from verified data.
5. Check permissions on each object and action rather than relying on hidden UI controls.
6. Apply appropriate rate limiting, abuse detection, and audit logging.

Never push a high-privilege API key into the browser to “authenticate the app”. If an API requires a secret credential to call another service, keep that credential on the backend and let the backend make the call on the frontend's behalf per policy.

## 14. CORS Is Not a Confidentiality Mechanism

Cross-Origin Resource Sharing (CORS) governs whether a browser allows JavaScript at one origin to read responses from another origin. CORS does not:

- Hide source code or bundles from users.
- Prevent callers from hitting APIs via curl, Postman, or custom programs.
- Make a client secret inside the frontend confidential.
- Replace access token verification or object-level authorization checks.
- Stop all cross-site requests from being sent; some requests can be delivered even when responses cannot be read.

APIs must still authenticate and authorize independently. Configure CORS with exact allowed origins, methods, and headers, never reflecting arbitrary origins alongside credentials. With cookie-based BFFs, pair CORS/Origin policies with CSRF protection and cookie attributes.

## 15. Keep Tokens Out of URLs, Referrers, and Analytics

Never place access tokens, refresh tokens, or ID tokens in query strings or fragments. URLs can be captured in:

- Browser history and bookmarks.
- Referer headers when pages load resources or navigate.
- CDN, reverse proxy, and web server access logs.
- Analytics, tag managers, session replay, and error reporting.
- Screenshots, copy/paste snippets, or support tickets.

Tokens should travel in the Authorization header when calling APIs over HTTPS. For OAuth callbacks, use Authorization Code Flow and clean up the URL after processing; do not load analytics or third-party resources before processing the callback. Set an appropriate Referrer Policy such as `no-referrer` on sensitive pages and scrub query strings across logging layers.

## 16. Logout, Token Cleanup, and Revocation

When a user logs out:

- The BFF destroys the server-side session, deletes the session cookie, and revokes refresh tokens/grants per provider capability.
- The SPA clears tokens from memory and any storage used; if holding a refresh token, calls the revocation endpoint per provider policy.
- Clear user data from client-side state/caches when switching accounts.
- Never log tokens while performing revocation.
- Never assume clearing tokens in the browser revokes tokens at the Authorization Server.

If an access token is a self-contained JWT, it may remain valid until `exp` even after the refresh token is revoked, unless the Resource Server checks status or a denylist. Therefore, design token lifetimes, session lifetimes, and revocation semantics together.

## 17. Pre-Release Repository and Artifact Audit

Review checklist:

- [ ] No `client_secret`, private keys, client assertions, or passwords in frontend source.
- [ ] No static access tokens, refresh tokens, ID tokens, or session cookies in bundles.
- [ ] No secrets in `.env`/config files that are public or compiled into artifacts.
- [ ] `client_id` is treated as a public identifier, not mistaken for a secret.
- [ ] Source maps, build logs, and artifact registries do not expose credentials.
- [ ] No tokens in URLs, queries, fragments, HTML attributes, analytics, or console logs.
- [ ] SPA uses Authorization Code + PKCE; Implicit Flow is not used for new apps.
- [ ] If using a BFF, refresh tokens and client credentials exist solely on the server.
- [ ] If an SPA holds runtime access tokens, lifetimes and scopes are constrained; avoid long-lived storage when better options exist.
- [ ] If the browser receives refresh tokens, the provider supports public clients per policy with appropriate rotation/sender constraints.
- [ ] BFF cookies have Secure, HttpOnly, and appropriate SameSite, with CSRF protection and session rotation.
- [ ] APIs independently verify access tokens, audience, scope, and object authorization.
- [ ] CSP, dependency controls, and XSS tests are in place.
- [ ] Procedures exist to rotate/revoke credentials if secrets or tokens ever appear in artifacts.

## 18. Test Matrix

| Test Case | Expected Result |
|---|---|
| Search for `client_secret` in frontend bundle | No real secret found. |
| Inspect source maps and public config files | No private keys, secrets, or tokens present. |
| Read public env variables in the browser | Only public metadata such as client ID/issuer; no secret credentials. |
| User downloads and analyzes bundle | Cannot extract client secrets or static tokens. |
| SPA runs Authorization Code + PKCE | No client secret required; code exchanged with valid verifier. |
| Attempt to use stolen code without verifier | Token endpoint rejects per PKCE. |
| XSS attempts to read localStorage | No refresh tokens/long-lived credentials present if BFF or memory strategy is used. |
| XSS attempts to call API in SPA session | Risk recognized; API still bounds permissions and can detect anomalies. |
| Browser sends BFF cookie cross-site | CSRF/Origin/SameSite policies block invalid state-changing requests. |
| API request missing or invalid access token | API rejects; no frontend secret accepted as fallback. |
| Request uses ID token as bearer access token | API rejects wrong token profile/audience. |
| Token appears in URL or analytics | Test fails; telemetry must scrub sensitive data. |
| BFF Logout | Server-side session destroyed, cookie expired, and refresh grant handled per policy. |
| Credential found in old artifact | Credential rotated/revoked; old artifact purged from distribution and caches per procedure. |

## 19. Common Implementation Mistakes

- **Putting client secrets in frontend env variables:** build tools may inline values directly into the bundle.
- **Minifying to hide secrets:** users can still download and analyze the code.
- **Embedding static access tokens:** anyone downloading the app can use the token while valid.
- **Storing refresh tokens in localStorage:** XSS can read and exfiltrate long-lived credentials.
- **Assuming PKCE stops XSS:** PKCE protects authorization code exchange, not tokens once inside browser runtime.
- **Assuming HttpOnly stops all XSS actions:** malicious scripts can still send in-session requests without reading cookies.
- **Using CORS as authorization:** non-browser clients can still call APIs; APIs must validate tokens/permissions themselves.
- **Using ID tokens to call APIs:** wrong audience and wrong token purpose.
- **Sending tokens via URLs:** heightens leakage risk via history, referrers, logs, and analytics.
- **Sharing client credentials across multiple frontends:** compromise affects every app and prevents targeted revocation.
- **Failing to rotate exposed credentials:** removing from source does not invalidate copies already shipped.

## 20. Summary

A frontend running in the browser is a public client and cannot keep a `client_secret`, private key, or static token confidential. Any value sent to the browser—including build-time environment variables, minified bundles, source maps, and public config files—can be extracted. Prefer a BFF to keep access tokens, refresh tokens, and client credentials server-side; the browser holds only a session cookie with appropriate `Secure`, `HttpOnly`, and `SameSite` flags alongside CSRF protection. If an SPA performs OAuth directly, use Authorization Code + PKCE without a client secret, keep runtime access tokens minimal, and avoid durable credential storage in browser storage. PKCE does not stop XSS; CSP, Trusted Types, dependency controls, and API authorization serve as complementary layers. Never send tokens in URLs, analytics, or logs; APIs must always verify access tokens and permissions independently. When credentials are exposed, rotate/revoke them at the Authorization Server and purge shipped artifacts/caches.

## Reference Standards

- RFC 6749 — *The OAuth 2.0 Authorization Framework*, Sections 2.1 Client Types and 2.3 Client Authentication.
- RFC 7636 — *Proof Key for Code Exchange by OAuth Public Clients (PKCE)*.
- RFC 8252 — *OAuth 2.0 for Native Apps* (relevant public client and external user-agent principles).
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*, protecting public clients and refresh tokens.
- RFC 7009 — *OAuth 2.0 Token Revocation*.
- RFC 9068 — *JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens*.
- OWASP Cheat Sheet Series — Cross Site Scripting Prevention, Content Security Policy, and HTML5 Security.
- W3C — Content Security Policy and Trusted Types.
