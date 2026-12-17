# Token Leakage via URL, Logs, Referrer, and Browser Storage

Access tokens, refresh tokens, authorization codes, and ID tokens can all expose access privileges or authentication credentials if written to inappropriate places. A leaked token can be reused by another party, especially when it is a bearer token. Leakage does not only happen when sending tokens over unencrypted networks; tokens can also appear in URLs, server logs, observability systems, HTTP `Referer` headers, browser history, or browser storage.

When designing OAuth 2.0 and OpenID Connect (OIDC), tokens and authorization codes must be treated as sensitive data throughout their entire lifecycle: creating the authorization request, receiving the callback, exchanging the code, storing the session, calling APIs, refreshing tokens, logging out, and handling incidents. This lesson builds a threat model for four common leakage paths, distinguishes the exposure characteristics of query strings versus fragments, and provides mitigations for SPAs, backend-backed web applications, BFFs, and native applications.

## 1. Which Data Needs Protection?

Not every value in an OAuth/OIDC flow carries the same sensitivity level. Data must be classified to know what must never enter logs or URLs and what must be protected against transaction tampering.

| Data | Role | Risk if Exposed |
|---|---|---|
| Access token | Credential to access resource servers | Can be used to call APIs within the token's audience, scopes, and lifetime |
| Refresh token | Credential to obtain new access tokens | Can prolong access; high risk if long-lived or lacking rotation/sender constraints |
| Authorization code | Single-use code to exchange for tokens | Can be exchanged for tokens if an attacker captures the code and bypasses required bindings |
| ID Token | OIDC assertion about the authentication result | Can expose identity claims; if misused, can cause authentication and authorization confusion |
| `code_verifier` | PKCE secret bound to a transaction | If exposed alongside the authorization code, PKCE protection is defeated |
| Client secret/private key | Client authentication credential | Can allow an attacker to impersonate a confidential client or sign/authenticate on its behalf |
| `state` and `nonce` | Values binding transactions and ID tokens | Can aid forgery or replay if exposed and loosely handled; not access credentials replacing tokens |

A useful principle is passing only necessary data across each boundary. APIs typically need access tokens; browsers do not need to know client secrets; operational logs usually only need client ID, correlation ID, outcome, and error code—not token values or authorization codes.

## 2. Threat Model and Data Paths

Identify where credentials are created, where they traverse, where they are stored, and which components can observe them. A typical Authorization Code flow can pass through the browser, authorization server, callback endpoint, reverse proxy, backend, token endpoint, resource server, and telemetry systems.

```text
                 +--------------------------+
                 | Authorization Server     |
                 +--------------------------+
                    | authorization code
                    v
 +-------------+  redirect  +------------------+
 | User-Agent  |----------->| Callback / App   |
 | Browser     |            +------------------+
 +-------------+                    |
       |                            | token request
       | URL/history/Referer        v
       |                    +------------------+
       |                    | Token Endpoint   |
       |                    +------------------+
       |                            |
       |                            | access/refresh token
       |                            v
       |                    +------------------+
       +------------------->| API / Resource   |
                            +------------------+

 URL, proxy, app logs, APM, traces, browser storage, and extensions
 can create additional copies of sensitive data at these boundaries.
```

For each flow, ask:

- **Assets:** which tokens, codes, sessions, or user details require protection?
- **Actors:** could other users on the device, extensions, third-party scripts, XSS attackers, log readers, telemetry services, or network interceptors access the data?
- **Trust boundaries:** browser to app, Internet to reverse proxy, proxy to backend, frontend to storage, backend to log platform, and app to API.
- **Exposure points:** query string, fragment, request body, `Authorization` header, cookies, exceptions, trace attributes, crash reports, local/session storage, IndexedDB, or caches.
- **Impact:** which APIs can the token access, how broad are its scopes, how long does it live, and is it sender-constrained?

A good threat model does not just state "tokens can leak." It pinpoints where copies of the token are created, who can read them, what an attacker can do with those copies, and which controls sever the attack path.

## 3. Tokens in URLs: How Do Query Strings and Fragments Differ?

URLs have multiple components. The query string starts with `?` and is sent in the HTTP request target. The fragment starts with `#` and is not sent in the initial HTTP request to the server. This difference alters where a token may appear, but it does not turn the fragment into a safe credential transport.

| Location | Example | Where It Can Leak |
|---|---|---|
| Query string | `https://app.example/callback?access_token=...` | Web server, reverse proxy, CDN, WAF, access logs, browser history, URL monitoring systems, and `Referer` per browser policy |
| Fragment | `https://app.example/callback#access_token=...` | Same-page JavaScript, browser history, privileged extensions, crash/diagnostic captures, and application code reading the fragment |
| Path segment | `https://api.example/token/ACCESS_TOKEN` | Request logs, proxies, routing telemetry, cache keys, and browser history |

Never put access tokens or refresh tokens in query strings, fragments, or paths. OAuth Bearer Token Usage (RFC 6750) recommends against passing tokens in URI queries due to logging risks. OAuth 2.0 Security Best Current Practice (RFC 9700) also requires avoiding issuing access tokens in front-channel authorization responses.

### Query String

The query string is part of the request target. When the browser requests `GET /callback?code=...`, query values typically pass through reverse proxies, load balancers, WAFs, and web servers and may be recorded in access logs. Many systems log full URLs for debugging, metrics, or attack mitigation.

The Authorization Code Flow still commonly returns the authorization code in a redirect URI query parameter. The code is a sensitive credential even though it is single-use and short-lived. Consequently, the callback endpoint must restrict query logging, exchange the code promptly with PKCE, and clean the URL after extracting required parameters. Never treat an authorization code as public data simply because it is not an access token.

### Fragment

Fragments are not sent in the initial HTTP request, so typical web servers do not receive fragments in callback request access logs. However, JavaScript on the page can read `window.location.hash`. Third-party scripts running in the same origin, code injected via XSS, or extensions with page access can read this value. Fragments can also persist in browser history and appear in screenshots or error reports.

An important distinction: modern browsers usually strip fragments from HTTP `Referer` headers per URL rules, but that does not stop on-page scripts from reading the fragment or stop full URLs from appearing in history/diagnostics. Never use fragments to transport access tokens as a substitute for query strings.

## 4. Leakage via Logs, Telemetry, and Observability Systems

Tokens can be recorded across multiple layers even when the application does not explicitly log them. Common sources include:

- **Reverse proxies / load balancers / CDNs / WAFs:** access logs may store request targets, query strings, headers, or bodies depending on configuration.
- **Web servers and application logs:** middleware logging URLs, requests/responses, exceptions, form fields, or headers for debugging.
- **APM and distributed tracing:** instrumentation collecting HTTP headers, query parameters, bodies, span attributes, or exception contexts.
- **Crash reports and analytics:** applications attaching the current URL, transaction state, storage contents, or screen snapshots.
- **Support and operations systems:** users submitting HAR files, screenshots, console logs, or diagnostic bundles containing credentials.
- **Centralized logs and backups:** logged records forwarded across multiple systems, retained long-term, indexed, and accessible to multiple teams.

`Authorization` headers, session cookies, `access_token`, `refresh_token`, `id_token`, `code`, `code_verifier`, and client credentials must be masked or stripped from telemetry. Do not rely solely on field-name filters: tokens can reside inside encoded URLs, nested JSON, exception messages, or free-form strings.

### Designing Safe Logging

Prefer allowlisting permitted log fields over logging entire requests and attempting to scrub known fields afterward. An OAuth/OIDC event log might typically record:

```json
{
  "event": "oauth.token_exchange",
  "client_id": "web-storefront",
  "issuer_id": "primary-idp",
  "correlation_id": "req-7f31a2",
  "result": "success",
  "http_status": 200,
  "duration_ms": 84
}
```

Do not log tokens, authorization codes, verifiers, private keys, client secrets, or full claims containing personal data. If a specific token must be correlated, use a dedicated event ID or purpose-built fingerprint, not the raw token value. Token hashes should also be treated as sensitive data because they can enable activity correlation across systems.

Apply redaction across layers: application, proxy, APM, trace collectors, and log pipelines. Test using recognizable canary tokens to confirm they never appear in logs, traces, metric labels, crash reports, or exports. Restrict log access permissions, retention periods, and raw data export capabilities.

## 5. Leakage via HTTP `Referer`

The HTTP `Referer` header can inform a destination page of the source page's URL during navigation or resource loading. Depending on browser policy, either the full source URL or only the origin is sent. If the source page contains sensitive data in its query string, that data can be transmitted to another domain in `Referer` when loading images, scripts, iframes, analytics, or navigating away.

For example, a callback page with a query string:

```text
https://app.example.com/callback?code=AUTHORIZATION_CODE&state=RANDOM_STATE
```

If the callback page loads a resource from `analytics.example.net`, the request to that domain can carry a `Referer` containing the source URL, depending on `Referrer-Policy` and browser rules. The authorization code could thus leak to a third party. Therefore, the callback should be a minimal page, load no external resources, and enforce an appropriate referrer policy.

Example header settings:

```http
Referrer-Policy: no-referrer
Cache-Control: no-store
```

`no-referrer` prevents the browser from sending `Referer` on requests originating from that document. `strict-origin-when-cross-origin` is a common default in many modern browsers that sends only the origin on cross-origin requests, yet callbacks carrying sensitive data may require a stricter policy. Policies must be tested across real navigation and integration flows.

`Referrer-Policy` does not replace removing credentials from URLs. If a URL contains an access token, the token can still appear in history, URL-handling layer logs, or same-page JavaScript.

## 6. Leakage via Browser Storage

SPAs can store session data in several places: JavaScript memory, `localStorage`, `sessionStorage`, IndexedDB, Cache Storage, or cookies. Each has different characteristics regarding persistence, access scope, and script readability.

| Storage Location | Characteristics | Primary Risks |
|---|---|---|
| JavaScript memory | Typically cleared when page/process closes or reloads | XSS can read or use tokens while the application is running |
| `localStorage` | Persists across tab close/open and browser restarts | Same-origin scripts can read it; tokens persist long-term and are easily exfiltrated via XSS |
| `sessionStorage` | Typically scoped to a tab and tab session | Same-origin scripts can still read it; not an XSS boundary |
| IndexedDB | Stores structured, persistent data | Same-origin scripts can access it; tokens may reside in records or caches |
| Cache Storage / service worker | Stores responses and offline data | Sensitive responses or tokens can be cached unintentionally if misconfigured |
| `HttpOnly` cookie | JavaScript cannot read the cookie directly | Browser attaches cookies automatically; requires CSRF defenses and strict `Secure`, `SameSite`, domain/path settings |

No single storage option suits every application. For pure SPAs, keeping access tokens in memory reduces long-term persistence compared to `localStorage`, though XSS can still invoke tokens while malicious code runs in the origin. Avoid storing long-lived refresh tokens in browser storage when a BFF or a more appropriate session management model can be used.

### Cookies and BFF

In the BFF model, the browser holds an application session cookie while the backend holds access tokens and refresh tokens. Cookies should typically carry `HttpOnly`, `Secure`, and an appropriate `SameSite` attribute; restrict `Domain` and `Path` to limit transmission scope. The BFF performs token exchanges or calls APIs on behalf of the browser.

`HttpOnly` cookies stop JavaScript from reading cookie values, yet browsers still transmit cookies automatically according to cookie rules. Thus, a BFF must implement CSRF protections such as CSRF tokens, appropriate `Origin`/`Referer` validation, and avoid GET for state-changing operations. `SameSite` is a supporting layer, not the sole defense.

Do not place access tokens or refresh tokens into cookies simply because cookies can carry `HttpOnly`. If a token acts as a bearer credential inside a cookie, you must understand transmission mechanics, CSRF, domain/path scoping, and how the resource server validates it. The BFF pattern typically keeps OAuth tokens on the backend and uses a separate cookie to manage the browser session.

## 7. Callback and URL Hygiene in the Authorization Code Flow

The Authorization Code Flow avoids placing access tokens on the front-channel, yet the authorization code still appears on the redirect URI and requires protection. A secure callback endpoint should:

1. Use an exact registered redirect URI and not be an open redirect.
2. Receive `code` and `state` via the configured response mode; reject duplicate parameters or malformed structures.
3. Verify `state` against a pending transaction, ensuring it is unexpired and single-use.
4. Promptly exchange the code at the token endpoint over HTTPS, supplying the transaction's `code_verifier` when PKCE applies.
5. Load no analytics, pixels, third-party scripts, or unnecessary content on the callback page before completing code processing.
6. After extracting needed parameters, use `history.replaceState` to remove sensitive query parameters from the address bar and current navigation history.
7. Redirect or transition the user to a clean URL upon completion; never put codes or tokens in the destination URL.
8. Set `Referrer-Policy: no-referrer`, `Cache-Control: no-store`, and prevent callback caching.
9. Never write callback request targets or bodies containing codes into logs, traces, or error reports.

`history.replaceState` only cleans the URL displayed in current history after the application processes the callback. It does not erase copies already written to proxy logs, APM, browser sync, crash reports, or prior logs. Consequently, credential logging must be prevented at the earliest layers.

Example callback pseudocode:

```text
function handleAuthorizationCallback(url):
    params = parseStrictly(url.query)
    transaction = loadPendingTransaction(params.state)
    require(transaction exists and not transaction.used)
    require(constantTimeEqual(params.state, transaction.state))

    cleanCurrentUrlWithoutSensitiveParameters()
    tokens = exchangeCodeAtTrustedTokenEndpoint(
        code = params.code,
        redirectUri = transaction.redirectUri,
        codeVerifier = transaction.codeVerifier
    )
    validateTokens(tokens, transaction.issuer, transaction.nonce)
    markTransactionUsed(transaction)
    establishApplicationSession(tokens)
```

This pseudocode illustrates sequencing. Real implementations must handle error responses, timeouts, already-used codes, invalid `state`, and expired transactions; never establish a session before tokens are fully validated.

## 8. Protecting Tokens by Application Type

### Single-Page Application

- Use Authorization Code + PKCE `S256`; never use Implicit Grant to return access tokens in fragments.
- Use maintained OAuth/OIDC libraries and process callbacks per standards.
- Avoid storing long-lived refresh tokens in `localStorage` or IndexedDB; evaluate a BFF if long sessions are needed.
- Keep access tokens in memory if the SPA architecture requires frontend tokens, while bounding TTL, scopes, and audience.
- Enforce CSP, restrict third-party scripts, govern dependencies, and prevent XSS.
- Never log callback URLs, tokens, verifiers, or storage contents.

### Web Application with Backend

- Perform the Authorization Code Flow on the backend as a confidential client.
- The backend exchanges the code and stores access/refresh tokens server-side; the browser receives an application session cookie.
- Session cookies carry `HttpOnly`, `Secure`, and appropriate `SameSite`; enforce CSRF and fixation protections.
- Do not pass tokens down to JavaScript if the browser does not need to call APIs directly.
- Redact callback queries, `Authorization` headers, and cookies at proxies, applications, and APM.

### Backend for Frontend

- The BFF keeps OAuth tokens on the backend and exposes same-origin APIs to the browser.
- The browser holds only a session cookie; the cookie contains neither access tokens nor refresh tokens.
- The BFF authenticates the session, enforces CSRF checks, restricts which APIs the browser can invoke, and avoids acting as an arbitrary open proxy.
- Store tokens in an appropriate secret store or server-side session store; enforce access control and TTLs.

### Native Application

- Use Authorization Code + PKCE via an external user-agent.
- Never put tokens in callback URLs; callbacks receive only the authorization code and `state`.
- Store tokens in platform secure storage if persistence across restarts is needed; restrict inappropriate backup/sync.
- Never write tokens, codes, or verifiers to console logs, crash reports, or the clipboard.
- Address spoofed callbacks, custom-scheme hijacking by other apps, and device token extraction in a dedicated threat model.

## 9. Controlling XSS and Third-Party Code

Browser storage and in-memory tokens are both exposed if an attacker executes JavaScript within the application's origin. An XSS vulnerability can read `localStorage`, `sessionStorage`, IndexedDB, or invoke APIs using tokens held by the application. Even with `HttpOnly` cookies, malicious scripts can issue same-origin requests carrying the session cookie unless additional protections exist.

Mitigations:

- Enforce Content Security Policy (CSP) restricting external script origins and avoiding `unsafe-inline`/`unsafe-eval` whenever possible.
- Restrict tag managers, analytics, chat widgets, and third-party scripts on callback pages or pages with session access.
- Apply context-aware output encoding, sanitize untrusted HTML, and avoid dangerous DOM sinks.
- Manage frontend dependencies, keep libraries updated, and govern package publishing permissions.
- Apply Trusted Types where suitable to reduce DOM XSS.
- Isolate origins for untrusted content; do not host user-controlled uploads or content on the same origin as the authenticated application.
- Use short token TTLs, minimal scopes, narrow audiences, and sender constraints where appropriate to limit blast radius if tokens are misused.

Never treat CSP or in-memory token storage as a silver bullet. XSS prevention, script privilege reduction, session management, and token scoping must operate together.

## 10. Detecting and Responding to Token Exposure

If tokens or authorization codes are discovered in logs, URLs, traces, or incident reports, treat it as a credential incident. Urgency depends on credential type, lifetime, audience, scope, sender constraints, and whether access to the exposed record can be determined.

Typical response steps include:

1. **Containment:** identify which tokens/codes were exposed and which systems and time windows may be affected. Avoid pasting credentials into tickets or chat.
2. **Prevent continued use:** revoke related refresh tokens or grants; invalidate sessions; revoke access tokens if supported by the authorization server; shorten TTLs or block credentials per policy.
3. **Protect the client:** if a client secret or private key leaked, rotate the credential, update configurations, and verify legitimate workloads/apps.
4. **Clean up copies:** restrict log access, delete or redact records per retention/legal hold procedures; check for copies in APM, traces, crash reports, exports, and backups.
5. **Investigate:** look for anomalous token usage by client, subject, audience, IP, timestamp, and API behavior. Never put raw token values into queries or reports.
6. **Recover:** reissue necessary sessions/tokens, verify clients have updated redaction, and confirm new flows no longer log tokens.
7. **Lessons learned:** update the threat model, logging policy, automated tests, and incident response runbooks.

If only an authorization code leaked, PKCE and single-use/short-lived properties reduce the chance of redemption. Still, check whether `code_verifier` leaked alongside it, whether the code was already exchanged, and whether the authorization server supports reuse detection. Never dismiss a leaked code as harmless merely because it is short-lived.

## 11. Testing to Prove Tokens Are Not Logged or Leaked

Tests should generate recognizable canary credentials—for example, `TEST_ACCESS_TOKEN_DO_NOT_USE`—and execute login, refresh, API call, logout, and error flows. Then search for the canary marker across every potential persistence location.

Verification checklist:

- [ ] Query strings contain neither access tokens nor refresh tokens.
- [ ] Authorization responses do not return access tokens via fragments/front-channel.
- [ ] Authorization code callbacks do not log full URLs in proxies, web servers, application logs, or APM.
- [ ] `Authorization` headers and session cookies are redacted at every telemetry layer.
- [ ] Token endpoint request/response bodies are not captured in logs or traces.
- [ ] `code_verifier`, client secrets, and private keys do not appear in diagnostic bundles.
- [ ] Callback pages load no third-party scripts/analytics before completing code processing.
- [ ] `Referrer-Policy` is configured and tested across cross-origin navigations.
- [ ] URLs are cleaned after callbacks, while upstream layers already block logging.
- [ ] Browser storage holds no long-lived refresh tokens outside the approved design.
- [ ] XSS tests confirm untrusted scripts cannot read session data outside designed boundaries.
- [ ] Log platforms enforce access control, retention, and redaction/deletion procedures for incidents.

## 12. Design Checklist

Before deploying an OAuth/OIDC flow to production, the engineering team should confirm:

- [ ] Access tokens and refresh tokens are never transmitted in any URL component.
- [ ] Authorization Code + PKCE is used for public clients; tokens are never issued via Implicit Grant.
- [ ] Authorization codes are processed promptly, single-use, and bound to client, redirect URI, and PKCE where applicable.
- [ ] Callbacks are minimal, load no third-party resources, and return `Referrer-Policy: no-referrer` and `Cache-Control: no-store`.
- [ ] Callback URLs are cleaned after parameter extraction; logs and telemetry are pre-configured for redaction.
- [ ] `Authorization` headers, cookies, codes, tokens, verifiers, client secrets, and private keys are excluded from logs/traces/crash reports.
- [ ] Allowlist logging is used, with redaction tested across proxies, applications, APM, and log pipelines.
- [ ] Token storage matches application type; prefer BFF for web apps needing server-side token retention when appropriate.
- [ ] Session cookies carry secure attributes and matching CSRF protections.
- [ ] CSP, third-party script controls, XSS prevention, and dependency management are implemented.
- [ ] Tokens have minimal TTL, audience, and scopes; refresh rotation, revocation, or sender constraints are applied as required.
- [ ] Incident response procedures exist for exposed credentials, with periodic canary-token testing.

Token leakage usually happens because duplicate credential copies are created outside the primary authentication path: URLs, logs, `Referer`, browser storage, and observability tools. Secure design minimizes where tokens appear, blocks credential logging at the source, binds authorization codes with PKCE, selects an appropriate session storage model, and prepares revocation procedures when incidents occur.
