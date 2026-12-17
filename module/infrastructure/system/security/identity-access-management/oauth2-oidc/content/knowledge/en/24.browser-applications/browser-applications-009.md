# Refresh Tokens in the Browser and Protection Policies

Browser applications often need to maintain a seamless login experience when access tokens expire. OAuth 2.0 provides refresh tokens so clients can request new access tokens at the token endpoint without forcing the user through the full authorization flow every time. However, a refresh token is a high-value credential: if stolen, an attacker can continue obtaining access tokens within the scope of the grant and authorization server policies.

An SPA running entirely in the browser is a **public client**. JavaScript code, memory, and same-origin data can be observed by the user or malicious scripts running on the page. Therefore, an SPA cannot protect a shared client secret as confidential, and no storage location inside the browser is completely immune to XSS. Whenever architecture allows, a Backend for Frontend (BFF) keeps access tokens and refresh tokens on the backend while the browser holds only a session cookie.

If an SPA directly retains refresh tokens, the application must rely on risk-mitigation measures: Authorization Code Flow with PKCE, refresh token rotation or sender constraints per current OAuth practices, lifetime and privilege limits, XSS protection, multi-tab coordination, and revocation handling. This lesson belongs to the SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC module, applies across web platforms, and does not depend on Java, Spring, or Spring Security.

## How Do Refresh Tokens Work in the Browser?

With the Authorization Code Flow, the browser app sends the user to the authorization server, receives an authorization code at the redirect URI, and exchanges the code at the token endpoint. PKCE binds the code to the client-initiated transaction. If the authorization server permits and the client is granted offline access, the token response may include a refresh token.

When the access token is nearing expiration:

1. The client sends the refresh token to the token endpoint over TLS.
2. The authorization server verifies the client, refresh token, grant, consent status, and security constraints.
3. If valid, the server issues a new access token and may issue a replacement refresh token.
4. The client updates tokens per rotation policy and continues calling APIs using the new access token.

Refresh tokens must only be sent to the token endpoint. Never send refresh tokens to resource servers, UserInfo endpoints, analytics, or URLs. CORS only controls whether JavaScript can read cross-origin responses; CORS does not turn a token into a secret and does not replace token protection.

~~~mermaid
sequenceDiagram
    participant U as User
    participant SPA as Browser app
    participant AS as Authorization server
    participant API as Resource server
    U->>SPA: Open application
    SPA->>AS: Authorization Code + PKCE
    AS-->>SPA: Authorization code via redirect
    SPA->>AS: Exchange code with code_verifier
    AS-->>SPA: Access token and refresh token if issued
    SPA->>API: API request with access token
    API-->>SPA: Response
    Note over SPA: When access token nears expiry
    SPA->>AS: Refresh request
    AS-->>SPA: New access token and replacement refresh token if rotated
    SPA->>API: Subsequent request with new access token
~~~

Not every provider issues refresh tokens to SPAs. Issuance depends on client registration, scopes, consent, policies, and authorization server capabilities. A client must not assume that merely adding offline_access guarantees receiving a refresh token.

## Two Models: BFF vs. Direct SPA Token Holding

| Criterion | BFF Holding Tokens | Direct SPA Holding Tokens |
|---|---|---|
| OAuth Client | Backend is a confidential client; browser interacts only with the app | SPA is a public client |
| Where refresh token is kept | Backend or server-side credential store | Browser memory or storage |
| What does the browser receive? | Session cookie holding an opaque session identifier | Typically receives access token and possibly refresh token |
| XSS Risk | XSS can still manipulate the UI and send requests as the user, but JavaScript cannot read HttpOnly session cookies or server-side tokens | XSS can read tokens in storage/memory or invoke tokens through the app |
| CSRF | Must protect endpoints relying on session cookies | Must evaluate how tokens are sent and any cookie-based endpoints; bearer tokens do not eliminate all app CSRF |
| Complexity | Requires backend managing sessions and proxy/API calls | Fewer server components, but the browser must safeguard credentials |

If a product can deploy a BFF, it is usually the stronger choice when refresh tokens carry broad permissions, data is sensitive, or centralized logout/revocation is required. If an SPA must call APIs directly and the provider supports public-client refresh tokens, dedicated protections for that model must be enforced.

## BFF: Keeping Refresh Tokens on the Backend

In the BFF model, the backend performs OAuth/OIDC token exchanges and keeps access tokens and refresh tokens on the server side. The browser never receives those tokens. The browser only receives an opaque session cookie—such as a random session identifier containing no access token or refresh token.

Basic flow:

1. The browser opens the application and is routed to the BFF.
2. The BFF initiates Authorization Code Flow with PKCE and redirects the browser to the OP.
3. The OP authenticates the user, handles consent, and redirects back to the BFF callback.
4. The BFF verifies state, exchanges the code, validates the ID token, and creates a server-side session.
5. The BFF sends a session cookie to the browser with appropriate security attributes.
6. The browser calls the BFF using the session cookie; the BFF uses the access token to call resource servers.
7. When the access token nears expiration, the BFF refreshes it server-side and updates the token in its credential store.

Session cookies should carry these attributes:

| Attribute | Purpose |
|---|---|
| Secure | Send cookie only over HTTPS |
| HttpOnly | Prevent JavaScript from reading the cookie directly |
| SameSite=Lax or Strict | Mitigate automatic cross-site requests carrying cookies; choose per navigation flows |
| Path=/ | Scope cookie to the application structure; __Host- prefixed cookies require Path=/ |
| Omit Domain when possible | Create a host-only cookie, preventing sharing across subdomains |
| __Host- prefix if applicable | Requires Secure, Path=/, and no Domain in supporting browsers |

The cookie must contain only a session identifier, never embedded tokens or sensitive data. The backend must destroy the server-side session upon logout, expiration, or revocation events. Rotate the session ID after login and upon privilege changes to mitigate session fixation.

### BFF Still Requires CSRF Defense

Because the browser automatically attaches session cookies per cookie rules, state-changing BFF endpoints require CSRF protection. Common defenses include:

- Session-bound CSRF tokens validated on state-changing requests.
- Checking Origin or Referer per policy for sensitive requests.
- Configuring SameSite appropriately; never treat SameSite as the sole defense layer.
- Disallowing CORS credentials from arbitrary origins.
- Never using GET for state-changing operations.

HttpOnly prevents JavaScript from reading cookies, yet does not stop XSS from issuing same-origin requests to which the browser attaches cookies. CSP, Trusted Types, output encoding, dependency hygiene, and CSRF defense remain essential.

## Direct SPA Holding Refresh Tokens

In this model, the SPA is a public client. The application uses Authorization Code Flow with PKCE S256 and embeds no client secret. If the authorization server issues refresh tokens, the SPA must satisfy OAuth 2.0 Security Best Current Practice requirements for public clients: refresh tokens must be sender-constrained or use rotation to detect replay.

The SPA must evaluate storage options:

| Location | Characteristics | Risks |
|---|---|---|
| JavaScript memory | Tokens vanish when the page/document is destroyed or reloaded | Active XSS can still read or use tokens |
| sessionStorage | Persists per tab/tab session | Same-origin JavaScript can read it; does not protect against XSS |
| localStorage | Persists across reloads and browser restarts | Same-origin JavaScript can read it; tokens live longer and are easier to steal via XSS |
| IndexedDB | Supports asynchronous storage and large datasets | Same-origin JavaScript still has access; not an XSS-proof secret vault |
| HttpOnly Cookie | JavaScript cannot read the cookie value directly | Storing refresh tokens here demands careful cookie/domain/CSRF design; a BFF pattern is usually better |

No browser storage option guarantees safety when malicious code executes in the same origin. Keeping tokens in memory limits persistence after page closure, but does not prevent malicious code from reading tokens while the app runs. sessionStorage and IndexedDB are not XSS defenses. localStorage is particularly prone to abuse because data persists long-term and is directly readable by JavaScript.

Do not simply move a refresh token into an HttpOnly cookie and claim the SPA has become a BFF. Cookies are sent automatically per browser rules, introduce CSRF obligations, and may clash with the OP's domain/SameSite/CORS policies. If tokens must stay out of JavaScript, build an actual backend that holds tokens and issues session cookies to the browser.

## Refresh Token Rotation and Replay Detection

Rotation replaces the refresh token on every use:

1. The SPA sends the current refresh token R1 to the token endpoint.
2. The authorization server verifies the grant and constraints.
3. The server invalidates R1 and returns a new access token alongside a replacement refresh token R2.
4. The SPA updates state to use only R2.
5. If R1 is submitted again after rotation, the server can detect replay and revoke the token family or associated grant per policy.

~~~mermaid
flowchart TD
    A[SPA holds refresh token R1] --> B[Send R1 to token endpoint]
    B --> C{Is R1 valid and unused?}
    C -- Yes --> D[Invalidate R1]
    D --> E[Issue new access token and R2]
    E --> F[SPA stores R2 and discards R1]
    C -- No --> G[Reject refresh]
    G --> H{Old token reuse detected?}
    H -- Yes --> I[Revoke token family per policy]
    H -- No --> J[Handle grant error]
~~~

Rotation requires the client to persist updated tokens reliably. If the SPA fails to store R2 after the server has already invalidated R1, the app loses refresh capability and must prompt the user to log in again. Never keep using R1 or retry endlessly.

## Synchronizing Refreshes Across Multiple Tabs

A browser app can have multiple tabs open on the same origin. If all tabs share refresh token R1 and try refreshing near the same time, the first tab exchanges R1 for R2; the second tab sending R1 gets flagged as a replay. Under strict rotation policies, this can revoke the entire token family.

The design needs a coordination mechanism:

- Use single-flight execution so only one tab or component performs refresh for a session at a time.
- Use Web Locks API, SharedWorker, or an appropriate coordination primitive if supported by the platform.
- Use BroadcastChannel to announce refresh status or instruct other tabs to read updated state; avoid broadcasting raw tokens across channels unless necessary.
- If using storage events to signal changes, pass minimal signals and version/state markers; never treat localStorage as a secure vault.
- Set timeouts on locks and handle recovery if a lock-holding tab closes abruptly.
- Handle suspended tabs or browser sleep causing delayed refresh requests.

With a BFF, the backend can coordinate refreshes per session/user token record and avoid letting individual tabs refresh independently. The browser only sends a session cookie; the backend guarantees a single refresh operation per token family.

## Sender-Constrained Refresh Tokens in the Browser

Sender constraints bind a refresh token to a key whose possession the client must prove. DPoP is a mechanism usable to generate proofs signed by a private key on token endpoint requests when supported by the authorization server and bound upon issuance.

In browsers, the Web Crypto API can generate non-extractable keys in some environments. This makes extracting the raw private key harder, yet does not solve the full XSS risk: malicious same-origin code can still induce the app to sign proofs using the key or send requests on the user's behalf. Persistent key storage and cross-browser compatibility must also be verified.

DPoP acts as a sender constraint only when the authorization server binds the refresh token to the key and verifies proofs on refresh requests. Adding a DPoP header to a request does not retroactively turn a previously issued bearer refresh token into a key-bound token. For browser apps, evaluate OP, browser, and key-policy support; a BFF can simplify keeping keys on the backend.

## Limiting Refresh Token Lifetimes and Permissions

Refresh tokens must not live indefinitely. Both the authorization server and client must apply appropriate limits:

- **Absolute lifetime**: maximum validity duration from when the token/grant was issued.
- **Idle lifetime**: maximum period a token may remain unused.
- **Rotation**: replace the token after each refresh and invalidate the old one.
- **Replay detection**: detect reuse of previously consumed tokens.
- **Scope/resource restriction**: allow refreshes only within originally granted permissions and resources.
- **Reauthentication**: require user re-authentication after a period or before sensitive actions.
- **Revocation**: allow users or administrators to revoke grants/tokens when no longer needed.

Clients must request only required scopes and resources. Refresh tokens must never be used to arbitrarily expand scopes. If a user needs new permissions, the app must initiate a new authorization request and obtain consent per policy.

Do not confuse refresh token lifetime with application session lifetime or OP SSO session lifetime. A browser session may expire before a refresh token; a refresh token may be revoked while the UI still holds a session cookie. Each layer needs distinct timeouts and logout behavior.

## Handling Refresh Errors

| Error / Situation | SPA or BFF Action |
|---|---|
| invalid_grant | Stop refreshing, delete related token/session credentials, and require the user to sign in/re-authorize |
| invalid_client | Check client registration or backend config; do not retry indefinitely |
| invalid_scope | Verify originally granted scopes; do not request broader permissions automatically |
| Token endpoint timeout / 5xx | Retry with bounded backoff and jitter if safe to retry; avoid concurrent submissions of the same refresh token |
| Refresh token rotation detects replay | Treat as credential incident; halt tasks, require re-authentication, and check active sessions/tabs |
| API returns 401 invalid_token | May refresh once and retry request if safe |
| API returns 403 insufficient_scope | Do not keep refreshing; handle missing permissions or request new consent via proper flow |

Do not automatically refresh on every API error. A new token will not fix a wrong audience, tenant mismatch, or missing scope. For state-modifying requests, retry after refresh only when an idempotency key or mechanism confirms the original request did not execute, preventing duplicate operations.

## Protecting Browser Apps from XSS

XSS is one of the highest risks when a browser app holds tokens directly. If an attacker runs same-origin JavaScript, they can read stored tokens or use tokens via APIs accessible to the app. Mitigations:

- Enforce a strict Content Security Policy (CSP), avoiding unsafe-inline and unsafe-eval where possible; prefer nonces/hashes for needed scripts.
- Use Trusted Types where supported by browsers to mitigate DOM XSS.
- Contextually escape and sanitize data when rendering untrusted content.
- Avoid dangerous DOM APIs when handling user-provided HTML.
- Control dependencies, third-party scripts, tag managers, and CDN-loaded libraries.
- Never place tokens in the DOM, URLs, query strings, fragments, logs, analytics, or error reporting.
- Restrict access token scopes and permissions; use appropriate access token lifetimes.
- Avoid storing long-lived refresh tokens in localStorage when a BFF or safer option is viable.
- Maintain emergency patch procedures if XSS or a compromised dependency is discovered.

HttpOnly cookies in a BFF reduce JavaScript extraction of session identifiers, yet XSS can still issue requests to the BFF using the user's session. Thus CSP, content controls, and CSRF defenses remain required.

## Do Not Depend on Silent Iframes to Refresh Sessions

Some legacy apps use hidden iframes with prompt=none to attempt retrieving authorization responses while an OP session exists. This depends on OP cookies in a third-party context. Modern browsers may block or partition third-party cookies, causing silent authentication to fail even when the user is logged into the OP.

Never treat silent iframes as the primary token refresh mechanism or assume they always succeed. For SPAs, use refresh tokens if supported by the provider and allowed by policy, or prompt user re-interaction when needed. Where architecture permits, a BFF keeps sessions server-side and refreshes tokens on the backend.

## Logout, Revocation, and Browser Token Cleanup

When a user logs out:

1. Prevent the application from issuing new requests using the current session/tokens.
2. If a refresh token exists and the provider supports it, send the token to the revocation endpoint per policy.
3. Clear tokens from memory/storage/caches and stop background tasks.
4. With a BFF, destroy the server-side session first, then clear the browser's session cookie.
5. If the user opts for SSO logout, initiate RP-Initiated Logout at the OP per provider capabilities.
6. Display accurate results; never claim access tokens are instantly blocked if APIs lack introspection, denylists, or stateful checks.

Deleting a refresh token from localStorage or memory removes only the browser's copy. If the token was already copied, it remains usable until revoked at the provider or expired. Revoking a refresh token also does not guarantee already-issued JWT access tokens are immediately rejected by resource servers.

## Example: Calendar Management SPA

An SPA needs to read a user's calendar with a provider supporting refresh token rotation:

1. The SPA is registered as a public client, uses Authorization Code Flow with PKCE S256, and requests only the necessary calendar read scope.
2. The OP authenticates the user and handles consent. If policy allows offline access, the OP may issue a refresh token.
3. The SPA keeps the access token in memory and handles the refresh token per evaluated storage controls; no client secret is embedded.
4. When the access token nears expiry, one tab acquires the refresh lock. Other tabs wait for completion instead of submitting the same refresh token.
5. The SPA sends the current refresh token to the token endpoint. The OP rotates R1 to R2; the SPA persists R2 before allowing subsequent refreshes.
6. If another tab submits R1 again, the OP detects replay and revokes the token family. The app stops token-dependent requests and prompts the user to log in again.
7. When the user logs out, the SPA halts tasks, calls revocation if supported, clears local credentials, and performs OP logout if selected by the user.

If the application moves to a BFF, refresh tokens stay on the backend while the browser holds only a session cookie. The backend coordinates refreshes and enforces API permissions. This is usually easier to govern when protecting long-lived refresh tokens.

## Implementation Checklist

- [ ] Register the SPA as a public client; embed no client secrets.
- [ ] Use Authorization Code Flow with PKCE S256.
- [ ] Evaluate a BFF before introducing long-lived refresh tokens to the browser.
- [ ] If a public browser client receives refresh tokens, use rotation or sender constraints per current security requirements.
- [ ] Enforce absolute lifetime, idle lifetime, and restricted scopes/resources.
- [ ] Never treat localStorage, sessionStorage, or IndexedDB as XSS-proof secret vaults.
- [ ] Coordinate refreshes across multiple tabs to avoid reusing rotated tokens.
- [ ] Never broadcast raw tokens via BroadcastChannel or storage events.
- [ ] Protect browser apps with CSP, Trusted Types, output encoding, and dependency management.
- [ ] With a BFF, keep tokens server-side, use Secure/HttpOnly/SameSite cookies, and enforce CSRF protection.
- [ ] Do not rely on silent iframes/third-party cookies as the sole refresh mechanism.
- [ ] Send refresh tokens only to the token endpoint over TLS.
- [ ] Handle invalid_grant/replay by halting refreshes and requiring re-authentication.
- [ ] Logout must distinguish session deletion, token revocation, and SSO logout.
- [ ] Never record tokens in URLs, console output, logs, analytics, or crash reports.

## Self-Check

1. Why is an SPA a public client unable to protect a client secret?
2. Where does a BFF keep refresh tokens, and what credential does the browser hold?
3. Why do localStorage, sessionStorage, and IndexedDB not protect against XSS?
4. How does refresh token rotation detect reuse of an old token?
5. Why can multiple tabs refreshing the same token concurrently trigger replay detection?
6. What limitations do DPoP sender constraints in the browser face if XSS controls the application?
7. Why do HttpOnly cookies not solve XSS and CSRF by themselves?
8. Why should you not rely on hidden iframes and third-party cookies to maintain sessions?
9. How does revoking a refresh token differ from deleting tokens in the browser?

Learners master this lesson when they can choose between a BFF and direct SPA token holding, explain the risks of storing refresh tokens in the browser, design rotation/multi-tab coordination, enforce lifetime bounds, and implement logout/revocation with accurate scope.
