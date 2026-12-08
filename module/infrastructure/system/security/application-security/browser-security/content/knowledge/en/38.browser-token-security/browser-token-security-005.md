# Token Leakage

**Token leakage** occurs when an access token, refresh token, session credential, or authorization code is sent to a place not authorized to receive or store it. With bearer tokens, whoever obtains the token can usually use it like a legitimate client until the token expires or is revoked. A token exposed in a URL, log, browser storage, JavaScript runtime, or monitoring tool can turn into direct access to an API.

Token leakage does not stem from a single programming bug. It can happen via query strings, browser history, the Referer header, redirects, analytics, error tracking, the console, reverse proxies, caches, extensions, XSS, or third-party dependencies. Protection layers must cover the OAuth flow, token storage, transmission methods, logging systems, and revocation processes.

For browser-based applications, **RFC 10017 (OAuth 2.0 for Browser-Based Applications, BCP 212, August 2026)** describes three architectures in decreasing order of protection: Backend for Frontend (BFF), token-mediating backend, and browser-based OAuth client. A BFF keeps access/refresh tokens on the backend and only issues a session cookie to the browser; this is usually the best choice when the product architecture permits.

This lesson belongs to the **Browser token security** chapter in the **Browser Security** module (SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY). The content analyzes the boundary between the browser, origin, cookies, and web applications; focusing on token leak sources, the impact of bearer credentials, OAuth redirects, browser storage, BFF, log redaction, token lifecycles, and verification using a local lab with dummy tokens only.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain token leakage and why exposed bearer tokens can be replayed.
2. Distinguish between an access token, refresh token, ID token, session cookie, and authorization code.
3. Identify leaks via URL queries, fragments, browser history, Referer, and open redirects.
4. Locate where tokens are stored or copied across localStorage, sessionStorage, IndexedDB, memory, Web Workers, and Service Workers.
5. Explain why XSS or third-party same-origin JavaScript can read tokens or use the application as a proxy.
6. Design an OAuth Authorization Code flow with PKCE, state/nonce, exact redirect URIs, and a callback that loads no third-party resources.
7. Compare BFF, token-mediating backend, and browser-only client architectures.
8. Apply HttpOnly, Secure, SameSite cookies and CSRF defenses when the browser uses sessions.
9. Mitigate the impact of exposed tokens with short expiry, narrow scope/audience, refresh token rotation, revocation, and sender-constrained tokens.
10. Design log/telemetry redaction, token exposure detection, and incident response procedures.
11. Use a Node.js lab to observe query tokens in access logs, Referer leakage, and JavaScript's ability to read fragments.

## 2. What Is Token Leakage?

Tokens are credentials that clients use to prove access rights. There are multiple types of tokens, and not all serve the same purpose:

| Type | Purpose | When Exposed |
| --- | --- | --- |
| Access token | Call resource servers/APIs | Anyone obtaining the token can call APIs within the scope allowed by the token |
| Refresh token | Request new access tokens | Can maintain access longer than the access token, depending on rotation/revocation policy |
| ID token | Carry user authentication info in OpenID Connect | Can expose identity data; do not use ID tokens instead of access tokens to call APIs |
| Authorization code | Exchange for tokens at the token endpoint | Can be exchanged for tokens if unused, unexpired, and the attacker bypasses constraints like PKCE |
| Session cookie | Maintain the login session with the application | Can allow session hijacking if the cookie is sent and accepted as a credential |

### 2.1. Bearer Token Means Whoever Holds It Can Use It

A bearer access token does not require the client to prove possession of a corresponding private key. The resource server checks the token, signature/introspection, expiry, scope, and audience; if the token is valid, the request is processed per the token's permissions.

~~~http
GET /api/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer eyJhbGciOi...
~~~

If a token is copied from a request, log, or browser storage, an attacker can resend it from another device. TLS protects the token in transit between TLS endpoints, yet does not prevent the token from being written to logs, extracted from the JavaScript runtime, or exposed after TLS termination at a proxy.

### 2.2. JWTs Are Not Encrypted by Default

JWS-style JWTs typically consist of a Base64URL-encoded header and payload that are then signed. Anyone holding the JWT can decode the payload to read claims without needing the signing secret. The signature verifies integrity and issuer authenticity; it does not conceal the contents.

Do not place passwords, API secrets, unnecessary personal data, or private keys into a JWT payload assuming the signed token keeps contents secret. Only use JWE or appropriate encryption mechanisms when content confidentiality is actually required; even then, still protect the token as a credential.

### 2.3. Leakage and Replay

~~~mermaid
flowchart TD
    A["Token issued to client"] --> B["Token passes through URL, storage, logs, or runtime"]
    B --> C{"Unauthorized party obtains token?"}
    C -->|No| D["Token remains within trust boundary"]
    C -->|Yes| E["Attacker copies token"]
    E --> F["Replay to resource server"]
    F --> G{"Token unexpired and permissions valid?"}
    G -->|Yes| H["API accepts request per scope/audience"]
    G -->|No| I["Request rejected"]
    H --> J["Revoke token/session and investigate impact scope"]
~~~

Actual risk depends on token type, lifetime, scope, audience, sender constraints, and revocation capability. Refresh tokens are typically higher value because they can be exchanged for new access tokens. A one-time authorization code with PKCE is less dangerous than a long-lived bearer access token, but code leaks must still be avoided.

## 3. Common Token Leak Channels

| Leak Source | Example | Risk Mitigation |
| --- | --- | --- |
| URL query | /profile?access_token=... | Do not put access/refresh tokens in URLs |
| URL fragment | #access_token=... | Avoid implicit flow; keep callbacks minimal and clean URLs early |
| Browser history | Token/code appears in visited URLs | Authorization Code + PKCE, clean callbacks, never issue tokens in URLs |
| Referer | Callback page loads external images/scripts/links | Referrer-Policy no-referrer, load no third-party resources on callbacks |
| Access/reverse proxy logs | Query string or Authorization header is logged | Redact tokens/cookies/codes across all logging layers |
| Analytics/session replay | URLs, DOM, inputs, or requests are recorded | Exclude callback/auth routes from capture and mask sensitive fields |
| localStorage/sessionStorage/IndexedDB | Same-origin JavaScript reads credentials | Prefer BFF; minimize persistent storage in the browser |
| XSS/dependency compromise | Same-origin scripts read tokens or call APIs as the user | Prevent XSS, CSP, Trusted Types, control dependencies |
| Console/error reporting | console.log(token) or exceptions containing headers | Do not log credentials; filter breadcrumbs and payloads |
| postMessage/BroadcastChannel | Token sent to wrong origin or untrusted listener | Verify origin, schema, and pass minimal data only |
| Cache/Service Worker | Caching responses or requests with credentials | Never cache tokens; audit Cache Storage and service workers |
| Clipboard/screenshots/support tickets | Users copy URLs/tokens into chat or images | Never display credentials; guide redaction and revoke when leaked |
| Browser profile/extensions/malware | Browser data read from profiles or extensions | Restrict extensions, protect devices, and shorten token lifetimes |

## 4. Tokens in URLs: Query and Fragment

### 4.1. Query Strings Are Easily Logged Across Many Layers

Unsafe example:

~~~text
https://app.example.com/api/orders?access_token=eyJhbGciOi...
~~~

Query strings commonly appear in:

- The browser address bar and history.
- Web server HTTP access logs.
- Reverse proxy, CDN, WAF, and load balancer logs.
- APM traces, error reports, and monitoring.
- Analytics events or session replays.
- Copied links sent over chat, email, or tickets.
- The Referer header of requests originating from a page with that URL, depending on Referrer Policy.

RFC 6750 discourages passing bearer tokens in URI query parameters; RFC 9700 requires clients not to transmit access tokens in queries this way. Use the Authorization header for API requests or keep tokens on the backend.

### 4.2. Fragments Are Not Sent in HTTP Requests, Yet Can Still Be Read by JavaScript

Example:

~~~text
https://app.example.com/callback#access_token=demo-token
~~~

The part after # is kept client-side by the browser. It is not sent in the HTTP request target to the server and typically is not sent in the Referer header. However:

- Same-origin JavaScript can read location.hash.
- Tokens can remain in browser history.
- Analytics scripts, tag managers, or dependencies running on the page can read the fragment.
- XSS can read the token and exfiltrate it.
- Certain browser implementation issues have caused fragments to leak during redirect flows; RFC 9700 notes this risk.

Therefore, the fragment is not a safe place to store access tokens. The OAuth implicit grant (response_type=token) is no longer recommended; use the Authorization Code flow with PKCE so access tokens are returned via the token endpoint instead of the authorization response URL.

### 4.3. Authorization Codes in Queries Also Need Protection

The Authorization Code flow usually delivers code and state to the redirect URI via query parameters. While an authorization code is not an access token, it is still a temporary credential that can be exchanged for tokens if an attacker intercepts the code and bypasses constraints.

Mitigate risk by:

- Using PKCE with code_challenge_method=S256.
- Using a random state bound to the transaction/browser session and used only once.
- With OpenID Connect, using nonce and verifying claims in the ID token.
- Registering exact redirect URIs; avoiding wildcards and open redirects.
- Ensuring the authorization server invalidates the code after the first exchange.
- Loading no third-party scripts, images, fonts, ads, or widgets on the callback page.
- Setting a strict Referrer-Policy on the callback.
- Reading code/state into memory and stripping the query from the address bar early using history.replaceState.
- If the architecture allows, considering form_post response mode or having a BFF receive the callback and exchange the code server-side.

Example stripping the query after extracting values to process:

~~~js
const params = new URLSearchParams(location.search);
const code = params.get('code');
const state = params.get('state');

// Read values into memory, then remove query from URL immediately.
history.replaceState(null, document.title, location.pathname);

// Next verify state and exchange the code using PKCE.
await verifyOAuthState(state);
await exchangeAuthorizationCode(code);
~~~

This snippet only illustrates processing order. The application must ensure state is compared against the stored transaction and the code is exchanged with the matching PKCE verifier; never trust state merely because it is present in the query.

### 4.4. history.replaceState Does Not Erase Already Recorded Traces

history.replaceState replaces the current URL in browser history. It cannot erase request URLs that already passed through CDN/proxy/server logs, revoke already copied tokens, or delete already sent analytics data. Thus, URL cleanup reduces exposure duration rather than remediating an already leaked token.

## 5. Referer Leakage and Third-Party Resources

When a page loads resources or navigates to another URL, the browser may send a Referer header on the destination request. The header's content depends on the Referrer Policy and the relationship between the two origins.

Example callback:

~~~text
https://app.example.com/oauth/callback?code=one-time-code&state=random-value
~~~

If the callback page loads an external image, script, iframe, or font, that request can carry the Referer. With the modern default policy strict-origin-when-cross-origin, same-origin requests can send the full URL, while cross-origin requests usually send only the origin. Weak policies like unsafe-url can send the full URL even to other origins.

RFC 9700 recommends that callback/authorization pages contain no third-party resources or external links and use an appropriate Referrer Policy; no-referrer prevents Referer headers on requests originating from that document.

### 5.1. Headers Protecting the Callback

~~~http
Referrer-Policy: no-referrer
Cache-Control: no-store
Pragma: no-cache
Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'
~~~

This is an illustrative baseline for a very minimal callback page. If the callback needs specific endpoints or assets, add exact sources to the CSP after inventorying them. Avoid unsafe-inline, wildcards, or third-party scripts on pages handling authorization responses.

Cache-Control no-store helps prevent HTTP caches from storing the callback response per cache policy. It does not remove URLs from history and does not replace log redaction.

### 5.2. Common Mistakes

- Running a global tag manager on the callback page.
- Embedding analytics before removing code/state from the URL.
- Displaying the callback URL on error pages or in telemetry.
- Redirecting to a URL controlled by a query parameter.
- Allowing open redirects on registered redirect URIs.
- Logging the full location.href for diagnostics.

## 6. Tokens in Browser Storage and JavaScript Runtime

### 6.1. localStorage

localStorage is shared across tabs of the same origin and persists across reloads/browser restarts. Any JavaScript running in the same origin can read it. Under XSS or a compromised third-party dependency, attackers can extract access tokens and refresh tokens stored here.

~~~js
// Easily stolen by any same-origin JavaScript:
localStorage.setItem('access_token', accessToken);
const token = localStorage.getItem('access_token');
~~~

Do not use localStorage as the default store for authentication tokens.

### 6.2. sessionStorage

sessionStorage is generally scoped per tab and persists until the tab/window closes. It reduces duration and sharing scope compared to localStorage, yet remains readable by same-origin JavaScript inside the tab. XSS can still steal the token.

Using sessionStorage instead of localStorage does not fix the root cause: untrusted code running inside the application's execution context.

### 6.3. IndexedDB

IndexedDB stores persistent data and can be used by pages in the same origin as well as Service Workers. It suits large application datasets, yet creates no security boundary against XSS. Malicious same-origin JavaScript can open the database and read records if permissions allow.

Browsers do not guarantee that all data in profiles/storage is encrypted at rest. Malware with profile read access or users with device access can find tokens and session cookies in local storage data. Web applications cannot solve all device-level risks on their own; reduce credential lifetimes and protect endpoints/devices per organizational policy.

### 6.4. In-Memory and Closures

Keeping access tokens in memory instead of persistent storage ensures tokens vanish when the execution context is destroyed. Closures can reduce other code directly reading the token variable:

~~~js
function createApiClient(initialToken) {
  let token = initialToken;

  return {
    async getProfile() {
      return fetch('/api/profile', {
        headers: {
          Authorization: 'Bearer ' + token,
        },
      });
    },
    updateToken(nextToken) {
      token = nextToken;
    },
  };
}
~~~

Closures are not sandboxes. XSS can call legitimate functions to use the token on behalf of the user; in complex JavaScript environments, prototype poisoning or replacing APIs used by the closure can also expose parameters. In-memory storage reduces persistence and some exfiltration vectors, yet does not eliminate malicious code acting inside the browser context.

### 6.5. Web Workers and Service Workers

A Web Worker can hold refresh tokens in memory and only expose needed operations to the main thread. A Service Worker can mediate requests and hold tokens in a separate context. These approaches add a barrier to direct access, yet:

- Workers still belong to the same origin trust boundary.
- XSS can invoke messages/APIs exposed by the application.
- Service Workers have their own lifecycle and request interception privileges, increasing operational complexity.
- Access tokens returned to the main thread can still be captured.
- Workers do not fix vulnerabilities allowing an attacker to execute same-origin code.

RFC 10017 analyzes storage choices and emphasizes that persistent browser storage does not stop same-origin malicious code; in-memory/closures reduce surface area but do not guarantee safety when an attacker controls the execution context.

### 6.6. Quick Comparison

| Token Holding Approach | Persistence | Directly Readable by Same-Origin JS? | Key Limitations |
| --- | --- | --- | --- |
| localStorage | High | Yes | Readable by XSS; shared across tabs |
| sessionStorage | Per tab | Yes | Readable by XSS inside the tab |
| IndexedDB | High | Yes | Same-origin XSS can open the database |
| Memory | Per execution context | Potentially via variables/APIs | Lost on reload; XSS can still use the app as a proxy |
| Closure | Per execution context | Reduces direct access | Not a sandbox; APIs can be overridden or exposed functions called |
| Web Worker | Per worker lifecycle | Worker memory not directly readable from main thread | XSS can message the worker and abuse exposed operations |
| BFF/server-side session | Tokens on backend | Browser lacks access/refresh tokens | Session cookie still needs CSRF defense; BFF must be protected |

OWASP Session Management recommends not storing authentication tokens, session IDs, JWTs, or refresh tokens in localStorage/sessionStorage because same-origin JavaScript can read them; the preferred path is HttpOnly/Secure/SameSite cookies or a BFF.

## 7. XSS and Third-Party JavaScript Are Direct Token Theft Paths

The Same-Origin Policy prevents one origin from arbitrarily reading another origin's data. It does not stop malicious JavaScript already running inside an application's origin from reading that origin's own data.

Sources of code that can execute inside an origin include:

- DOM XSS, reflected XSS, or stored XSS.
- Compromised npm/CDN dependencies.
- Tag managers, analytics, or ads granted script permissions on the page.
- Scripts loaded from hosts sharing the trust boundary without strict governance.
- Browser extensions with page-read permissions.
- Modified same-origin service workers or static assets.

Malicious code can:

1. Read tokens from localStorage/sessionStorage/IndexedDB.
2. Read tokens from URL queries or fragments.
3. Replace fetch/XMLHttpRequest to capture Authorization headers.
4. Call legitimate APIs through the browser and exfiltrate responses.
5. Use the application's refresh flow to obtain new tokens.
6. Read page data and act on behalf of the user even when tokens cannot be extracted.

### 7.1. CSP and Trusted Types Reduce XSS Risk

Example baseline CSP:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-{RANDOM_PER_RESPONSE}'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; connect-src 'self' https://api.example.com
~~~

Generate a random nonce for each response and attach it only to application-trusted scripts. Never reuse a static nonce. Where deployable, prefer nonces/hashes and remove unnecessary inline scripts instead of enabling unsafe-inline.

Trusted Types can require sensitive DOM sinks to accept only policy-processed values:

~~~http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app
~~~

CSP/Trusted Types reduce vectors for injecting malicious code into the execution context. They are not token storage and do not replace dependency governance, output encoding, sanitization, or third-party script reviews.

### 7.2. Reducing Third-Party Script Privileges

- Do not load marketing/analytics scripts on callback pages or pages with tokens in URLs.
- Use only approved vendors and maintain a script inventory.
- Use Subresource Integrity for static CDN resources where appropriate.
- Isolate applications with different trust levels onto separate origins.
- Do not place tokens into global variables or DOM attributes.
- Do not send tokens via postMessage unless there is a strict protocol and targetOrigin check; prefer not passing them at all.
- With BroadcastChannel, send minimal status only; never broadcast bearer credentials.

## 8. Secure OAuth for Browser-Based Applications

### 8.1. Prefer Authorization Code + PKCE

For browser-based OAuth clients, use the Authorization Code flow with PKCE S256. The authorization server returns the authorization code to the redirect URI; the client exchanges the code at the token endpoint using code_verifier. The access token is returned from the token endpoint response, not in the authorization response URL.

~~~mermaid
sequenceDiagram
    participant B as Browser app
    participant AS as Authorization server
    participant API as Resource server
    B->>B: Generate code_verifier and code_challenge S256
    B->>AS: Authorization request + redirect_uri + state + code_challenge
    AS-->>B: Redirect to callback with code + state
    B->>B: Verify state, keep code in memory, and clean URL
    B->>AS: POST token endpoint + code + code_verifier
    AS-->>B: Access token (and possibly refresh token)
    B->>API: HTTPS + Authorization: Bearer
    API-->>B: Protected response
~~~

PKCE binds the authorization code to the client that generated the verifier. It protects the code from being exchanged by a party that only obtained the code; PKCE does not make the issued access token sender-constrained.

### 8.2. Avoid Implicit Grant

The OAuth implicit grant returns the access token in the authorization response URL, typically in the fragment. This increases the risk of tokens appearing in browser history, JavaScript runtime, and redirect/Referer leak channels. RFC 9700 recommends against using implicit grant; choose the authorization code response type so tokens are returned at the token endpoint.

### 8.3. Constrain Redirect URIs

- Use exact registered redirect URIs.
- Never accept arbitrary redirect destinations from query parameters.
- Never allow the callback endpoint to become an open redirect.
- If supporting multiple authorization servers, verify issuer/authorization server binding to prevent mix-up attacks.
- Bind state to the transaction and browser session; use only once.
- With OpenID Connect, verify nonce and ID token claims.

### 8.4. Keep the Callback Page Minimal

The callback page should:

- Load no third-party scripts, analytics, images, fonts, or iframes.
- Have Referrer-Policy no-referrer.
- Have Cache-Control no-store.
- Never log location.href, query, or fragment.
- Read code/state into memory and strip the query from the URL early.
- Verify state before continuing to token exchange.
- Redirect only to allowlisted internal paths.

If a BFF handles the callback, the browser can route the code to the backend; the backend exchanges the code and holds tokens server-side. The browser only receives a session cookie. This avoids exposing access/refresh tokens in the application's JavaScript.

## 9. Choosing a Token Management Architecture

RFC 10017 (BCP 212) describes three patterns for browser-based OAuth applications in decreasing order of protection.

### 9.1. Backend for Frontend (BFF)

The browser communicates with the BFF using a session cookie. The BFF performs the OAuth Authorization Code flow, keeps access/refresh tokens on the server, and attaches access tokens when calling resource servers.

~~~text
Browser -- HttpOnly session cookie --> BFF -- Bearer token --> Resource API
                                      |
                                      +-- Access/refresh token on server
~~~

Advantages:

- Access/refresh tokens are not placed into JavaScript/browser storage.
- The browser does not need to know API bearer tokens.
- The backend can enforce token rotation, revocation, rate limiting, and auditing centrally.

What must be controlled:

- Session cookies are sent automatically by the browser, so the BFF must have CSRF defenses.
- Cookies need Secure, HttpOnly, appropriate SameSite, Path=/, and preferably host-only.
- The BFF must validate Origin/CSRF tokens by design.
- The BFF proxy must only forward to allowlisted backend hosts/paths; do not turn the BFF into an open proxy that leaks tokens.
- The BFF becomes a critical component for availability, privacy, and security.

XSS in the frontend can still call BFF endpoints using the user's session cookie and use the browser as a proxy. A BFF reduces the ability to steal bearer tokens for replay from another device; it does not prevent malicious code running in the page from acting in the current session. XSS prevention, CSRF protection, and backend authorization are still required.

### 9.2. Token-Mediating Backend

The backend handles OAuth and holds refresh tokens, while the browser receives access tokens to call resource servers directly. This reduces the risk of refresh token theft, yet access tokens still reside in the browser and can be stolen.

Persistent token storage is unnecessary if the browser can use its session cookie to ask the backend for a new access token when needed. Even so, XSS can still call the mediation endpoint to grab tokens or use the current access token.

### 9.3. Browser-Based OAuth Client

The JavaScript application directly performs OAuth and holds access/refresh tokens. This pattern places the most responsibility on the browser side:

- Must choose appropriate storage and reduce persistence.
- Must protect the execution context from XSS/dependency compromise.
- Must manage refresh token rotation or sender constraints.
- Must handle logout, expiry, revocation, and token refresh.
- Must avoid placing tokens in URLs, logs, or third-party scripts.

### 9.4. Comparison Table

| Architecture | Where Are Tokens? | Directly Exposed to JS App? | Points to Protect |
| --- | --- | --- | --- |
| BFF | Backend | No | Session cookies, CSRF, proxy allowlist, BFF security |
| Token-mediating backend | Refresh token on backend; access token in browser | Access token yes | Mediation endpoint, access token storage/use, XSS |
| Browser-only OAuth client | Browser | Yes | XSS, storage, refresh tokens, logging, token lifecycle |

If the system has a backend and can reasonably proxy APIs, evaluate a BFF first. If the browser must hold access tokens, shorten token lifetimes and permissions, avoid persistent storage when possible, and harden the execution context.

## 10. Session Cookies: Avoiding Token Leakage While Defending Against CSRF

HttpOnly cookies prevent JavaScript from reading the cookie value directly. This is a key difference from tokens in localStorage. However, the browser sends cookies automatically per cookie rules, so cookie-based authentication must defend against CSRF.

Example:

~~~http
Set-Cookie: __Host-Http-session=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Strict
~~~

Attributes:

- Secure: only send over HTTPS.
- HttpOnly: prevents JavaScript from reading the cookie.
- SameSite=Strict: restricts cookies to same-site contexts; use only when the product's login and navigation flows are compatible.
- Path=/: cookie applies to the entire host.
- No Domain: host-only cookie.
- The __Host-Http- prefix has strict requirements in supporting browsers; if browser support is not uniform, consider __Host- for compatibility.

CSRF defenses can combine SameSite, synchronizer tokens or appropriate double-submit cookies, Origin/Referer checks, and requiring custom headers for same-origin APIs. HttpOnly does not stop XSS from calling APIs via the browser session; it stops direct cookie reading, reducing the risk of taking the session to another device.

Do not equate a cookie being unreadable by JavaScript with it being unabusable. XSS can still perform requests inside the victim's browser.

## 11. Reducing Impact When a Token Is Exposed

### 11.1. Short-Lived Access Tokens

Access tokens should have a short expiry balancing UX and refresh capability. Short-lived tokens limit the replay window after exposure. Do not pick an arbitrary TTL: consider session duration, API sensitivity, revocation capability, and refresh cost.

### 11.2. Minimal Scope and Audience

- Grant only the scopes needed for current functionality.
- Restrict audience to specific resource servers.
- Do not use one broad-permission token across unrelated APIs.
- Resource servers must verify issuer, audience, expiry, signature/introspection, and permissions on every request.

If a token leaks, narrow scope/audience limits what resources an attacker can access.

### 11.3. Refresh Token Rotation and Reuse Detection

For public clients, refresh tokens require sender constraints or rotation per RFC 9700. With rotation, each refresh issues a new refresh token and invalidates the old one. If the old token is reused, the authorization server can detect signs of token theft and revoke the token family/session per policy.

Do not store refresh tokens in localStorage. If a browser client must manage OAuth directly, evaluate a BFF/token-mediating backend or worker/sender-constraint mechanisms before using persistent browser storage.

### 11.4. Sender-Constrained Tokens and DPoP

DPoP binds access/refresh tokens to a client's public key. The client sends a DPoP proof signed by the corresponding private key; the resource server verifies the proof alongside the token. When an attacker obtains only the bearer token without the private key, the stolen token is hard to replay from another device.

DPoP is defense-in-depth:

- Does not replace HTTPS.
- Does not stop XSS from making requests in the browser context if malicious code can invoke key/signing APIs.
- Non-extractable keys reduce private key extraction, yet same-origin malicious code can still ask the browser to generate proofs while the app runs.
- The server must check proof freshness/replay, URI, HTTP method, token binding, and nonce per configuration.

RFC 9449 defines DPoP and its limits against malicious code running inside the client's execution context.

## 12. Logs, Telemetry, and Caches: Where Tokens Are Often Forgotten

### 12.1. Redact at Every Layer

Application logs are not the only place needing redaction. Audit:

- Web server access logs.
- Reverse proxies, API gateways, CDNs, and WAFs.
- APM distributed traces and request/response capture.
- Error tracking, crash reporting, and breadcrumbs.
- Analytics and session replay.
- WebSocket frame logging.
- Browser console and debug overlays.
- Support bundles, HAR exports, and screenshots.

Fields to mask or strip from logs:

- Authorization.
- Cookie and Set-Cookie.
- access_token, refresh_token, id_token.
- code, code_verifier, state, nonce when transaction protection is needed.
- Query/body fields containing credentials.

Do not log the entire callback URL if it contains code or state. If correlation is needed, use non-credential request IDs or transaction IDs. Keep only minimal metadata, and limit log retention and access permissions.

### 12.2. Cache-Control

For responses containing tokens or sensitive data:

~~~http
Cache-Control: no-store
Pragma: no-cache
~~~

Do not rely on this header to protect tokens in JavaScript memory or custom Cache Storage. Audit whether Service Workers automatically save requests/responses and avoid putting tokens into cache keys, cache metadata, or offline responses.

### 12.3. Do Not Log Tokens for Debugging

Avoid:

~~~js
console.log('access token', accessToken);
console.log('request headers', request.headers);
console.log('callback URL', location.href);
~~~

Instead, log:

~~~js
console.info('API request started', {
  requestId,
  endpoint: '/api/orders',
  authenticated: true,
});
~~~

Do not use token prefixes/suffixes for debugging without a clear procedure. With bearer credentials, even part of a token can sometimes help correlate records or assist attacks when combined with other sources.

## 13. Detecting and Responding to Token Exposure

### 13.1. Indicators Requiring Investigation

- Tokens appearing in query strings or browser history.
- Logs/APM containing Authorization, Cookie, or token response bodies.
- Tokens used from unusual IPs, ASNs, devices, or regions.
- Refresh token reuse after rotation.
- APIs called with scopes inconsistent with user behavior.
- OAuth callbacks loading third-party resources.
- New scripts/dependencies appearing on sensitive pages.
- Session replays/error reports containing credential URLs or headers.

Do not conclude a token was abused solely from its appearance in logs; distinguish controlled internal logs from places accessible to unauthorized parties.

### 13.2. Response Procedure

1. **Identify credential type:** access token, refresh token, authorization code, ID token, or session cookie.
2. **Identify leak location:** URL, Referer, logs, browser storage, JavaScript, extension, cache, or third-party script.
3. **Assess lifetime and permissions:** expiry, scope, audience, issuer, user/session, and resource servers.
4. **Revoke:** revoke access/refresh tokens or the token family, close sessions, and require re-login when needed.
5. **Rotate credentials:** rotate refresh tokens, client secrets, or signing keys if they were also exposed; do not arbitrarily rotate unrelated keys.
6. **Prevent recurrence:** log redaction, remove tokens from URLs, fix callbacks, remove malicious scripts, or patch XSS.
7. **Audit access:** review API audit logs, refresh history, session activity, and accessed/modified data.
8. **Clean up traces:** handle logs/telemetry per retention and incident policies; do not assume history.replaceState erased copies.
9. **Notify per procedure:** evaluate obligations to notify users, partners, or regulators per organizational policy.
10. **Verify recovery:** re-test login, token refresh, logout, callback, and logging flows after deployment.

### 13.3. Access Token Revocation Is Not Always Instant

Some resource servers validate JWTs locally and rely only on expiry; signed tokens can remain valid until expiration if there is no denylist/introspection or corresponding revocation mechanism. With refresh token rotation, revoking a token family prevents minting new access tokens, yet does not necessarily invalidate already-issued access tokens immediately.

The design needs to combine short TTLs, introspection/denylists where appropriate, session versions, or key rotation according to risk level. Never promise that logout immediately invalidates all issued access tokens if the infrastructure does not support it.

## 14. Practice: Observing Token Leakage in the Browser

This lab uses **Node.js 18 or higher**, requiring no external packages. Run two HTTP servers on localhost:

- http://localhost:3000: simulated callback page.
- http://localhost:3001: simulated external receiving endpoint.

Use only dummy tokens such as DEMO-QUERY-TOKEN. Never paste real access tokens, refresh tokens, session cookies, or real credentials into the lab.

The lab demonstrates:

- Query tokens appear in the request URL received by the server and recorded in access logs.
- With Referrer-Policy unsafe-url, an image request to another origin can carry the full callback URL in Referer.
- With no-referrer, the simulated request sends no Referer.
- Fragments are not sent in the initial HTTP request, yet same-origin JavaScript can read them.
- A same-origin script can read the fragment and send that value to another endpoint.
- history.replaceState clears the query/fragment from the displayed URL, yet does not erase already recorded access logs.

### 14.1. Create token-leakage-lab.mjs

~~~js
import { createServer } from 'node:http';

function callbackPage(mode) {
  return [
    '<!doctype html>',
    '<html lang="vi"><head><meta charset="utf-8">',
    '<meta name="viewport" content="width=device-width, initial-scale=1">',
    '<title>Token leakage lab</title>',
    '<style>body{font:16px system-ui,sans-serif;max-width:780px;margin:32px auto;padding:0 16px}button{margin:4px;padding:8px 12px}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f2f2f2;padding:12px}</style>',
    '</head><body>',
    '<h1>Token leakage lab</h1>',
    '<p>Mode: <strong>' + mode + '</strong></p>',
    '<p>Use dummy tokens only. Watch the logs of both servers in the terminal.</p>',
    '<pre id="status">Checking URL...</pre>',
    '<button id="send-referrer">Send image request to origin 3001</button>',
    '<button id="send-fragment">Simulate script reading fragment and sending it</button>',
    '<button id="clean">Remove query and fragment from URL</button>',
    '<script>',
    'const status = document.querySelector("#status");',
    'const params = new URLSearchParams(location.search);',
    'const fragment = new URLSearchParams(location.hash.slice(1));',
    'const queryToken = params.get("access_token");',
    'const fragmentToken = fragment.get("access_token");',
    'status.textContent = [',
    '  "query token present: " + Boolean(queryToken),',
    '  "fragment token present: " + Boolean(fragmentToken),',
    '  "full URL is visible to same-origin JavaScript: yes",',
    '  "The server does not receive the URL fragment.",',
    '].join("\\n");',
    'document.querySelector("#send-referrer").addEventListener("click", () => {',
    '  const image = new Image();',
    '  image.src = "http://localhost:3001/capture?case=referer";',
    '  status.textContent += "\\nSent image request to localhost:3001.";',
    '});',
    'document.querySelector("#send-fragment").addEventListener("click", () => {',
    '  const token = new URLSearchParams(location.hash.slice(1)).get("access_token");',
    '  if (!token) {',
    '    status.textContent += "\\nNo fragment token is present.";',
    '    return;',
    '  }',
    '  const image = new Image();',
    '  image.src = "http://localhost:3001/capture?case=fragment&value=" + encodeURIComponent(token);',
    '  status.textContent += "\\nA same-origin script read the fragment and sent a demo value.";',
    '});',
    'document.querySelector("#clean").addEventListener("click", () => {',
    '  history.replaceState(null, document.title, location.pathname);',
    '  status.textContent += "\\nQuery and fragment removed from the visible URL.";',
    '});',
    '</script>',
    '</body></html>',
  ].join('\n');
}

const appServer = createServer((request, response) => {
  const url = new URL(request.url, 'http://localhost:3000');

  if (url.pathname.startsWith('/callback/')) {
    // Intentionally log the URL to observe the risk; use dummy tokens only in the lab.
    console.log('[APP ACCESS LOG]', request.method, request.url);

    const mode = url.pathname.split('/').pop();
    if (!['unsafe', 'safe', 'fragment'].includes(mode)) {
      response.writeHead(404, {
        'Content-Type': 'text/plain; charset=utf-8',
      });
      response.end('Unknown callback mode');
      return;
    }

    const referrerPolicy = mode === 'unsafe'
      ? 'unsafe-url'
      : 'no-referrer';

    response.writeHead(200, {
      'Content-Type': 'text/html; charset=utf-8',
      'Cache-Control': 'no-store',
      'Referrer-Policy': referrerPolicy,
    });
    response.end(callbackPage(mode));
    return;
  }

  response.writeHead(404, {
    'Content-Type': 'text/plain; charset=utf-8',
  });
  response.end('Not found');
});

const captureServer = createServer((request, response) => {
  const url = new URL(request.url, 'http://localhost:3001');

  if (url.pathname === '/capture') {
    console.log('[CAPTURE SERVER]', {
      case: url.searchParams.get('case'),
      value: url.searchParams.get('value'),
      referer: request.headers.referer ?? '(no Referer header)',
    });

    response.writeHead(200, {
      'Content-Type': 'image/svg+xml',
      'Cache-Control': 'no-store',
    });
    response.end(
      '<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1"></svg>',
    );
    return;
  }

  response.writeHead(404);
  response.end('Not found');
});

appServer.listen(3000, () => {
  console.log('App: http://localhost:3000');
});

captureServer.listen(3001, () => {
  console.log('Capture endpoint: http://localhost:3001/capture');
});
~~~

### 14.2. Run the Lab

~~~bash
node token-leakage-lab.mjs
~~~

### 14.3. Test Query Token and Referer Leakage

Open:

~~~text
http://localhost:3000/callback/unsafe?access_token=DEMO-QUERY-TOKEN
~~~

1. The app server terminal displays the request URL containing access_token.
2. Click **Send image request to origin 3001**.
3. The capture server can receive the full URL in Referer because the response intentionally sets Referrer-Policy unsafe-url.
4. Observe the logs to see the dummy token appearing in both the access log and Referer.

Next open:

~~~text
http://localhost:3000/callback/safe?access_token=DEMO-QUERY-TOKEN
~~~

Click the send image button. The capture server receives no Referer due to the no-referrer policy, yet the app server still receives and logs the query token. This demonstrates that Referrer-Policy cannot fix a token already sent in the URL.

### 14.4. Test Fragment Token

Open:

~~~text
http://localhost:3000/callback/fragment#access_token=DEMO-FRAGMENT-TOKEN
~~~

1. The app server logs the /callback/fragment request without the fragment.
2. The JavaScript page displays fragment token present: true.
3. Click **Send image request to origin 3001**; Referer is blocked by no-referrer.
4. Click **Simulate script reading fragment and sending it**.
5. The capture server receives the demo value in the value query parameter.

The experiment proves that fragments are not sent on the initial request, yet same-origin JavaScript can still read and leak the value.

### 14.5. Test URL Cleanup

On the callback page, click **Remove query and fragment from URL**. The address bar is updated via history.replaceState. Check the terminal: the initial request was already logged by the server before cleanup.

### 14.6. Lab Limitations

- Use dummy tokens only; the server intentionally logs queries and simulated values for learner observation.
- unsafe-url is enabled only on the unsafe route to demonstrate a weak policy; never use it in production.
- no-referrer reduces Referer leakage, yet does not hide queries from the server receiving the initial request.
- The lab does not implement OAuth, a token issuer, APIs with real data, browser storage, or XSS payloads.
- Browsers may apply their own privacy policies; verify actual request headers in DevTools.
- Stop both Node.js servers after finishing and never reuse real credentials in the lab.

## 15. Anti-Token-Leakage Checklist

1. **Never put bearer tokens in URLs:** do not use query strings or fragments as transport channels for access/refresh tokens.
2. **Use Authorization Code + PKCE:** prefer S256; avoid implicit grant.
3. **Protect redirects:** exact redirect URIs, no open redirects, transaction-bound single-use state/nonce.
4. **Keep callbacks clean:** load no third-party resources; no-referrer; no-store; strip code/state from URLs early.
5. **Prefer a BFF:** keep access/refresh tokens on the backend when architecture permits.
6. **Protect session cookies:** Secure, HttpOnly, SameSite, host-only, and CSRF defenses.
7. **Avoid persistent browser token storage:** do not default to localStorage/sessionStorage/IndexedDB for credentials.
8. **Reduce exposure time:** short-lived access tokens, refresh rotation, expiry, and revocation.
9. **Restrict permissions:** minimal scopes, specific audience, and resource server checks on every request.
10. **Consider sender constraints:** DPoP or suitable mechanisms to reduce replay of stolen tokens.
11. **Prevent XSS:** output encoding, sanitization, CSP nonces/hashes, Trusted Types, and dependency controls.
12. **Minimize third-party scripts:** never run analytics/tag managers on callbacks or pages with credentials.
13. **Redact logs:** Authorization, Cookie, Set-Cookie, tokens, codes, verifiers, and callback queries.
14. **Audit telemetry:** analytics, APM, session replay, crash reports, HARs, and support bundles.
15. **Audit caching:** Cache-Control no-store for sensitive responses; check Cache Storage and Service Workers.
16. **Audit messaging:** do not pass tokens via postMessage/BroadcastChannel without a secure protocol.
17. **Maintain an incident playbook:** revoke token families/sessions, rotate compromised credentials, and investigate anomalous access.
18. **Test periodically:** inspect URLs, Referer, history, storage, logs, and network captures in real browsers.

## 16. Common Misconceptions to Avoid

| Misconception | Correct Understanding |
| --- | --- |
| "HTTPS means tokens cannot leak." | HTTPS protects transit; URLs, logs, runtimes, storage, and telemetry can still expose tokens. |
| "A signed JWT has an encrypted payload." | JWS is usually only signed; Base64URL payloads can be decoded. |
| "Fragments aren't sent to the server, so they're safe." | Same-origin JavaScript can read fragments; they can also land in history and be stolen by malicious code. |
| "Referrer-Policy removes tokens from access logs." | It only controls Referer on outgoing requests; the initial request URL still reaches the server. |
| "history.replaceState revokes leaked tokens." | It only edits the URL in current history; it does not erase logs/copies or revoke credentials. |
| "sessionStorage is far safer against XSS than localStorage." | It reduces persistence and tab sharing, yet same-origin JavaScript can still read it. |
| "Closures or Web Workers eliminate XSS." | They reduce direct access; malicious code can still invoke the app/worker to perform actions. |
| "HttpOnly cookies cannot be abused." | JavaScript cannot read the cookie, yet the browser sends it automatically; XSS and CSRF still need handling. |
| "BFFs do not need CSRF protection." | BFFs usually authenticate the browser via cookies, so CSRF defenses are required. |
| "PKCE makes access tokens unstealable." | PKCE protects the authorization code; issued access tokens still require separate protection. |
| "DPoP completely solves XSS." | XSS can use the browser context to generate proofs and call APIs while the app runs. |
| "Expired tokens do not need revocation." | Refresh tokens, sessions, or other access tokens may still be valid; handle the token family and related sessions. |

## 17. Self-Assessment Questions

**Question 1.** Why can an exposed bearer token be replayed?

**Suggested Answer:** Whoever holds the token can resend it to the resource server; bearer tokens do not require proving possession of a private key.

**Question 2.** Why are query strings an unsuitable place to pass access tokens?

**Suggested Answer:** URLs can appear in browser history, access logs, proxies/CDNs, analytics, Referer headers, and diagnostic tools.

**Question 3.** Is a fragment sent in the initial HTTP request?

**Suggested Answer:** No. However, same-origin JavaScript can read the fragment and expose it.

**Question 4.** What does Referrer-Policy no-referrer solve?

**Suggested Answer:** Prevents the browser from sending Referer on requests originating from the document; it does not remove queries from the initial request or server logs.

**Question 5.** Why is Authorization Code + PKCE better than Implicit Grant?

**Suggested Answer:** The access token is returned from the token endpoint rather than the authorization response URL; PKCE binds the code to the client that initiated the transaction.

**Question 6.** Why do localStorage and sessionStorage not protect tokens from XSS?

**Suggested Answer:** JavaScript running in the same origin can read these storage APIs.

**Question 7.** How does a BFF reduce token leakage?

**Suggested Answer:** Access/refresh tokens stay on the backend; the browser only holds a session cookie and sends requests to the BFF.

**Question 8.** What defenses does a BFF still need when using cookies?

**Suggested Answer:** CSRF defenses, cookie flags, Origin/CSRF token validation, and restricting proxy destinations.

**Question 9.** How does DPoP help when an access token leaks?

**Suggested Answer:** The token is bound to a public key; an attacker with only the token but without the private key struggles to replay it from another device. XSS running in the browser can still ask the browser to sign proofs.

**Question 10.** If a token appears in logs, what should be done?

**Suggested Answer:** Identify token type, scope, and duration of exposure; revoke matching tokens/sessions, rotate related credentials, redact logs, and investigate requests that used the token.

## References

- IETF — [RFC 10017: OAuth 2.0 for Browser-Based Applications (BCP 212, August 2026)](https://www.rfc-editor.org/rfc/rfc10017.html).
- IETF — [RFC 9700: Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html).
- IETF — [RFC 6750: OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html).
- IETF — [RFC 7636: Proof Key for Code Exchange by OAuth Public Clients (PKCE)](https://www.rfc-editor.org/rfc/rfc7636.html).
- IETF — [RFC 9449: OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html).
- IETF — [RFC 9110: HTTP Semantics, Referer](https://www.rfc-editor.org/rfc/rfc9110.html).
- OWASP — [Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).
- OWASP — [OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html).
- OWASP — [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).
- W3C — [Referrer Policy](https://www.w3.org/TR/referrer-policy/).
