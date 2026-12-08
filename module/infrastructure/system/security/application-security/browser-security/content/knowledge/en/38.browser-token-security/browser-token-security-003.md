# Token Storage: Choosing Where to Store Tokens in the Browser

## 1. What Is Token Storage?

Web applications often use tokens to prove that a request belongs to an authenticated session or identity. A token can be an access token, refresh token, ID token, opaque session identifier, or another short-lived credential issued by the system.

**Token storage** is how an application keeps and uses that credential across requests, page loads, and working sessions. In the browser, the choice of where to store tokens directly impacts resistance to XSS, CSRF, credential theft, session abuse, and data leakage on shared devices.

Commonly considered locations include JavaScript memory, sessionStorage, localStorage, IndexedDB, browser-managed cookies, and Backend-for-Frontend (BFF), where OAuth tokens are kept on the server while the browser only holds a session cookie. Web Crypto or service workers can support certain use cases, but do not by themselves turn the browser into a secret vault.

No single token storage location is completely safe against every type of attack. Application authors must determine whether an attacker can execute same-origin JavaScript, whether devices are shared, whether requests use cookies or bearer tokens, and how long credentials need to persist.

This lesson belongs to the **Browser token security** chapter of the **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** module. The module analyzes security boundaries between the browser, origin, cookies, and web applications; studying Same-Origin Policy, CORS, XSS, CSRF, CSP, Trusted Types, and security headers. This lesson focuses on choosing where to store access tokens, refresh tokens, and session credentials in the browser, token lifecycles, OAuth for public clients, and mitigating risks when credentials are exposed.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish between an access token, refresh token, ID token, and session cookie.
2. Explain why a browser application is a public client and cannot hold a client secret.
3. Compare memory, sessionStorage, localStorage, IndexedDB, and cookies.
4. Analyze XSS risks when tokens can be read or used by JavaScript.
5. Analyze CSRF risks when the browser automatically sends cookies.
6. Choose a BFF or SPA token handling architecture according to the threat model.
7. Apply the Authorization Code Flow with PKCE for browser public clients.
8. Manage access token expiration, refresh rotation, reuse detection, and revocation.
9. Avoid tokens appearing in URLs, logs, telemetry, source maps, and untrusted messages.
10. Understand the limits of client-side encryption, Web Crypto, and service workers.
11. Design logout, multi-tab coordination, and expired session handling.
12. Inspect token storage with DevTools and build a production checklist.

## 2. Distinguishing Token and Credential Types

Not all tokens have the same purpose or lifecycle.

| Type | Purpose | How Used |
| --- | --- | --- |
| Access token | Allows the client to call a resource server within a specific scope | Sent to the appropriate API, typically via Authorization: Bearer. |
| Refresh token | Requests a new access token when the access token expires | Sent only to the authorization server/token endpoint; needs stricter protection than access tokens. |
| ID token | Carries authentication information about the user in OpenID Connect | Validated by the client per OIDC workflow; do not use in place of an access token to call APIs. |
| Opaque session ID | Reference to a server-managed session | Typically placed in an HttpOnly cookie and looked up server-side. |
| CSRF token | Proves a state-changing request came from a legitimate application flow | Sent per the designed CSRF mechanism; not used as an access token. |
| One-time ticket | Short-lived credential for a specific action or connection | Restricted by audience, lifetime, usage count, and permission scope. |

### 2.1. Access Tokens and Refresh Tokens Are Different

Access tokens usually have a short lifetime and permissions restricted by audience, scope, or resource. When expired, the client can request a new token per the granted authorization.

Refresh tokens usually have longer value and can mint new access tokens. If stolen, an attacker can maintain access longer than the current access token. Therefore, refresh tokens need stricter lifetimes, rotation, reuse detection, and revocation mechanisms.

Do not store access tokens and refresh tokens as two equivalent strings of data. Each type requires its own storage and handling policy.

### 2.2. An ID Token Is Not an API Calling Credential

In OpenID Connect, an ID token is an assertion about the user's authentication result intended for the client. It is typically a JWT containing claims such as issuer, subject, audience, expiration, and nonce.

Do not send an ID token to an API as if it were an access token. A resource server needs an access token issued for its audience/resource and must verify the token using the appropriate mechanism.

### 2.3. JWTs Are Not Automatically Secret Data

JWTs typically take the form of a signed JWS whose payload is only Base64URL-encoded, not encrypted. Anyone holding the token can usually decode the header/payload to read claims. The signature verifies integrity according to the configured algorithm/key; it does not conceal the contents.

Do not put passwords, private keys, or unnecessary personal data into claims. Whether a token is opaque or a JWT, treat the credential as sensitive data and do not log its value.

## 3. Browser Applications Are Public Clients

JavaScript running in the browser is downloaded to the user's device. Users can inspect the bundle, set breakpoints, modify variables, and observe requests. Therefore, a browser application cannot keep a client secret embedded in code confidential.

In OAuth, an SPA running directly in the browser is generally considered a **public client**. Do not put client_secret in JavaScript bundles, frontend-built environment variables, public HTML/runtime configs, localStorage, IndexedDB, or source maps.

If the authorization server requires confidential client authentication, perform that part on a backend/BFF. Do not pretend to turn an SPA into a confidential client by obfuscating a client secret.

### 3.1. Public Keys and Secret Keys

Some systems have publishable keys or client IDs designed to appear in the browser. They are not private credentials, yet still require limits on permissions, domains, quotas, and usage scope per provider documentation.

Distinguish clearly:
- Client ID/public key: can be public by design.
- Client secret/private key/service credential: kept only in a controlled server environment.
- User access token/refresh token: user session credentials, must be protected even though they are not client secrets.

## 4. Threat Model for Tokens in the Browser

Before choosing storage, identify what an attacker can do.

| Threat | Attacker Goal | Consequence |
| --- | --- | --- |
| Same-origin XSS | Read tokens from storage or use the page's permissions | Send requests as the user, steal tokens if readable. |
| CSRF | Cause the browser to send cookies to the server unintentionally | Perform state-changing requests if the server lacks defenses. |
| Shared device/profile | Access a browser that is still logged in or retains data | Reuse the session or view previous account data. |
| Broad-permission malware/extension | Read or modify page/browser data depending on permissions | Can observe credentials and manipulate the session. |
| Token leak via URL/logs | Harvest credentials from history, proxies, analytics, or tickets | Replay tokens until expiration/revocation. |
| Weak backend/API authorization | Use a valid token to access resources beyond permissions | Data leaks or unauthorized resource modifications. |

No client storage can stop malware that controls the device. The realistic goal is to reduce the ability of malicious scripts to steal credentials, limit token permissions and lifetimes, and enforce all authorization decisions on the server.

### 4.1. XSS and CSRF Are Two Different Risks

XSS allows malicious scripts to run in the application's origin. That script can read localStorage/sessionStorage/IndexedDB accessible to the origin and can send requests in the user's context.

CSRF exploits the browser automatically sending cookies on certain cross-site requests. An attacker may not be able to read the response, yet can still attempt to trigger actions. HttpOnly prevents JavaScript from reading cookies directly, but does not prevent CSRF on its own.

Token storage design must address both threat models, rather than picking a cookie attribute and assuming all risks are solved.

## 5. Comparing Token Storage Locations

| Location | Readable by Same-Origin JavaScript? | Persists After Reload? | Main Risks |
| --- | --- | --- | --- |
| Memory | Yes, when code has a reference | Usually no | XSS can grab or use the token while the page is running. |
| sessionStorage | Yes | Yes within page session | Readable by XSS; persists across reloads and can be abused within the tab. |
| localStorage | Yes | Yes, typically long-term | Readable by XSS; credentials persist long-term on the profile. |
| IndexedDB | Yes via API | Yes | Same-origin XSS can read/write; complex cleanup and lifecycle. |
| HttpOnly cookie | No via document.cookie | Per cookie expiry/session | Browser sends cookie automatically; requires CSRF defense and server-side session protection. |
| BFF session cookie | No via document.cookie if HttpOnly | Per session policy | Reduces OAuth tokens in browser; session cookie still needs CSRF defense. |

This table is a general model. Browser policies, partitioning, private browsing, extensions, and application configuration can change details. The key point is that Web Storage/IndexedDB have no HttpOnly attribute; same-origin JavaScript can access them.

## 6. Storing Tokens in JavaScript Memory

Memory storage keeps tokens in an application variable, closure, or state manager. Example:

~~~js
let accessToken = null;

function setAccessToken(value) {
  accessToken = value;
}

function getAccessToken() {
  return accessToken;
}
~~~

Advantages:
- Tokens are usually lost on reload or when closing the context.
- Prevents credentials from persisting long-term in localStorage.
- Can limit lifetime to a single application run.
- Easy to clear references on logout or session expiration.

Limitations:
- Same-origin JavaScript can access the token if there is a path to the variable/API providing it.
- XSS can use the token directly or send requests in the page context.
- Tokens are lost after reload, requiring a session recovery mechanism or re-login.
- State can be exposed via debuggers, crash dumps, or telemetry if code logs it.

### 6.1. Memory Does Not Mean Safe Against XSS

If XSS runs on the page, it can alter the DOM, call application functions, monkey-patch APIs, or send requests in the current session. Not having the token in localStorage may reduce the chance an attacker retrieves it after the page closes, but does not prevent unauthorized actions while the malicious script is running.

Memory storage is a persistence-reduction measure, not an anti-XSS boundary.

### 6.2. When Is It Suitable?

Memory-only access tokens can suit SPAs with short-lived access tokens that do not need to keep tokens across reloads and have an appropriate re-authentication flow. It must be combined with XSS defenses, narrow token scopes, short expiry, and a purposefully designed refresh strategy.

## 7. sessionStorage

sessionStorage stores string key/value pairs scoped to the origin and page session/browsing context. Data typically survives tab reloads, but is lost when the page session ends per browser behavior.

The example below only illustrates the read/write API; it is not a default recommendation for storing access tokens:

~~~js
sessionStorage.setItem("access_token", accessToken);

const token = sessionStorage.getItem("access_token");
~~~

Advantages:
- Does not persist as long as localStorage in many usage flows.
- Can preserve state across reloads within a tab.
- Easy to clear when ending a flow or logging out.

Risks:
- Readable by same-origin JavaScript.
- XSS can read and exfiltrate the token.
- Tokens may persist longer than expected if a tab/session is restored.
- Not a vault or encryption mechanism.
- Does not automatically synchronize securely across tabs.

### 7.1. sessionStorage Is Not XSS Protection

If a malicious script runs in the same origin, it can call sessionStorage.getItem(). Do not place long-lived refresh tokens in sessionStorage just because data is scoped to the tab.

### 7.2. Reasonable Use Cases

sessionStorage can store non-secret state, such as wizard steps or short-lived transaction state. For credentials, use it only when the threat model accepts JavaScript access and appropriate mitigations are in place.

## 8. localStorage

localStorage keeps data per origin across page loads and usually across closing/reopening the browser profile. The example below illustrates the API; storing access tokens in localStorage makes them readable by any same-origin script and is not preferred for sensitive credentials.

~~~js
localStorage.setItem("access_token", accessToken);

const token = localStorage.getItem("access_token");
~~~

The convenience is that all tabs of the same origin can access the data, which is also the risk:
- XSS can read the token.
- Tokens persist longer than a single page session.
- Shared browser profiles may retain credentials after the user leaves the machine.
- Third-party code running in the same origin can access storage.
- Data can be modified or deleted by whoever controls the browser.

### 8.1. Do Not Store Long-Lived Refresh Tokens in localStorage

Refresh tokens typically grant the ability to mint new access tokens and carry high value if stolen. Putting a long-lived refresh token into localStorage creates an easy-to-read target for any same-origin script.

Prefer a BFF keeping refresh tokens on the server, or an authorization provider design with rotation/reuse detection and clear limits. If a product must store tokens in the browser, it must acknowledge the XSS limitation, reduce lifetime/scope, and maintain fast revocation capability.

### 8.2. Deleting a Key Does Not Revoke the Token

~~~js
localStorage.removeItem("access_token");
~~~

This operation only deletes the copy in browser storage. If an attacker already copied the token, it can remain usable until expiration or server/provider revocation. Logout must include appropriate server-side invalidation.

## 9. IndexedDB and Other Stores

IndexedDB suits structured data, large capacities, and asynchronous operations. Applications can store tokens here, but from a security standpoint, IndexedDB is still accessible by same-origin JavaScript.

Cache Storage and OPFS are also not places to hide secret credentials:
- Cache Storage holds Requests/Responses and can retain sensitive data unexpectedly.
- OPFS stores origin-private files, but does not block same-origin scripts with access permissions.
- Service workers can read data accessible to the origin and handle requests in background events.

Do not pick IndexedDB just because it is "harder to see" than localStorage. DevTools can display these stores, and XSS can still access them via their APIs.

### 9.1. Data Partitioning Does Not Replace Authorization

If storing records by user ID or tenant ID, verify the current user before reading/writing. Clients can alter keys, namespaces, or records. The server still enforces permissions on every resource.

### 9.2. Cleanup When Switching Accounts

When logging out or switching users:
- Delete tokens and session data by namespace.
- Clear cached responses containing private data.
- Close related connections/workers if needed.
- Handle unsynced drafts according to a clear policy.
- Do not treat clearing IndexedDB as revoking tokens at the authorization server.

## 10. HttpOnly Cookies and Session Credentials

Cookies are a browser-managed mechanism. The browser automatically sends matching cookies according to domain, path, secure transport, SameSite, and credentials policy.

Example session cookie:

~~~http
Set-Cookie: __Host-session=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Attributes:
- Secure: only send the cookie over secure transport per browser rules.
- HttpOnly: page JavaScript cannot read the cookie via document.cookie.
- SameSite=Lax: restricts certain cross-site requests from carrying cookies; navigation and integration flows must be evaluated.
- __Host- prefix: requires Secure, Path=/, and no Domain attribute in supporting browsers, helping scope the cookie to the host.

The cookie should contain a high-entropy opaque session identifier, not profile info or business data. The server holds session state and can revoke the session.

### 10.1. HttpOnly Reduces Token Reading, Not All XSS

HttpOnly prevents JavaScript from reading the cookie value directly. However, XSS can still call same-origin APIs; the browser will automatically attach the cookie, and the script can read responses the user is permitted to read.

Therefore, HttpOnly reduces the risk of credential exfiltration via document.cookie, but does not replace XSS prevention, CSRF defense, or server authorization.

### 10.2. Cookies and CSRF

Because the browser automatically sends cookies on matching requests, the server must protect state-changing endpoints from CSRF.

Defense layers typically combine:
- Appropriate SameSite cookie attributes.
- CSRF tokens for state-changing requests when the architecture requires them.
- Checking Origin and/or Fetch Metadata on the server.
- Never using GET for state-changing operations.
- Validating content type and schema.
- Backend authentication/authorization.

CORS is not a CSRF defense. A request can reach the server even if the attacker cannot read the response.

### 10.3. Deleting Cookies with the Exact Scope

To expire a cookie, the server sends Set-Cookie with the same name and matching Domain/Path scope, setting Max-Age=0 or Expires in the past:

~~~http
Set-Cookie: __Host-session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
~~~

JavaScript cannot delete an HttpOnly cookie directly. The server must send the cookie-clearing response while also revoking the session server-side.

## 11. BFF: Keeping OAuth Tokens on the Backend

**Backend-for-Frontend (BFF)** is a backend dedicated to a frontend. The browser logs in through the BFF and receives a session cookie; the BFF keeps OAuth access tokens/refresh tokens on the server and calls resource APIs on behalf of the browser.

High-level flow:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant F as BFF
    participant A as Authorization Server
    participant R as Resource API
    B->>F: Start login
    F->>A: Authorization Code Flow
    A-->>F: Authorization code
    F->>A: Exchange code + client authentication
    A-->>F: Access token + refresh token
    F-->>B: HttpOnly session cookie
    B->>F: App request + session cookie
    F->>F: Verify session
    F->>R: API request with access token
    R-->>F: Resource response
    F-->>B: Filtered response
~~~

Advantages:
- OAuth access/refresh tokens do not need to be stored in browser JavaScript.
- Client secrets can be kept in a confidential client on the backend.
- The BFF can restrict APIs and filter data before returning it to the browser.
- Token rotation/revocation is centralized on the server.

Costs:
- Requires backend sessions and operational infrastructure.
- The BFF must protect session cookies from CSRF.
- Requires managing session scaling, timeouts, and logout.
- The browser still receives data needed by the UI; a BFF does not hide responses from a user who controls the browser.

### 11.1. Session Cookies Still Need CSRF Defense

A BFF reduces bringing OAuth tokens to the browser, but the session cookie is still sent automatically per policy. The BFF needs appropriate SameSite, CSRF tokens/Origin checks, and secure endpoint design.

### 11.2. When Is a BFF Suitable?

A BFF is often a strong choice for applications with sensitive data, high-value refresh tokens, multiple backend APIs, or centralized session control requirements. It is not mandatory for every SPA, but should be evaluated before choosing to store long-lived refresh tokens in JavaScript storage.

## 12. SPA Directly Calling APIs

An SPA can act as an OAuth public client and call resource APIs directly using an access token. In this model:
- Use the Authorization Code Flow with PKCE.
- No client_secret in the browser.
- Store access tokens in memory if possible.
- Keep access tokens short-lived, with minimal scope/audience.
- Design refresh tokens per provider policy, rotation/reuse detection, and revocation capability.
- Defend seriously against XSS.
- Only send tokens to allowlisted API origins.

Example sending an access token:

~~~js
const response = await fetch("https://api.example.test/profile", {
  headers: {
    Authorization: "Bearer " + accessToken,
    Accept: "application/json"
  }
});
~~~

Do not automatically attach bearer tokens to every URL supplied by components or user input. The interceptor must verify the destination origin before adding the Authorization header.

### 12.1. Do Not Send Tokens to Arbitrary Origins

~~~js
function authorizedApiFetch(input, init = {}) {
  const url = new URL(input, window.location.href);
  const apiOrigin = "https://api.example.test";

  if (url.origin !== apiOrigin || url.protocol !== "https:") {
    throw new TypeError("Refusing to send token to non-allowlisted origin");
  }

  const headers = new Headers(init.headers);
  headers.set("Authorization", "Bearer " + accessToken);

  return fetch(url, { ...init, headers });
}
~~~

This example illustrates allowlisting a single origin. If there are multiple APIs, use an explicit configuration map by audience/resource. Never let URLs from query strings, postMessage, or localStorage decide where tokens are sent.

## 13. OAuth Authorization Code Flow with PKCE

Because an SPA/browser is a public client, modern flows typically use the Authorization Code Flow with PKCE. PKCE binds the authorization code to a verifier that the client holds during authorization, reducing the risk of an intercepted code being exchanged by another client.

High-level flow:
1. The client generates a random code_verifier with sufficient entropy.
2. The client computes the code_challenge (typically S256).
3. The browser navigates to the authorization endpoint with response_type=code, client_id, redirect_uri, scope, state, and code_challenge.
4. The authorization server authenticates the user and handles consent per policy.
5. The server redirects back to redirect_uri with the authorization code and state.
6. The client verifies state, then sends code along with code_verifier to the token endpoint.
7. The authorization server verifies PKCE and issues tokens.

### 13.1. Parameters to Protect

- redirect_uri: exact match to registered URI; avoid broad wildcards.
- state: binds the response to the client-initiated authorization request and prevents login CSRF.
- code_verifier: kept secret during the flow; do not put in URLs/logs.
- code_challenge_method: prefer S256; avoid plain if possible.
- issuer/authorization server: verify the right issuer to mitigate mix-up attacks.
- nonce: used in OpenID Connect when binding the ID token to the authentication request.

PKCE is not a storage mechanism for tokens after receipt. It protects the authorization code exchange. After the callback, access/refresh tokens still need their own storage strategy.

### 13.2. Temporarily Storing state and code_verifier

In an SPA, the browser must preserve state and code_verifier across the navigation to the authorization server and back to the redirect URI. A common option is storing short-lived transaction data in sessionStorage, scoped to the tab and deleted immediately after callback verification:

~~~js
sessionStorage.setItem("oauth_transaction", JSON.stringify({
  state,
  codeVerifier,
  createdAt: Date.now()
}));

// On callback: read transaction, compare state, exchange code using codeVerifier,
// then delete the transaction regardless of success or failure.
const rawTransaction = sessionStorage.getItem("oauth_transaction");
sessionStorage.removeItem("oauth_transaction");
~~~

This is temporary data for a single authorization transaction, not a place for long-term access tokens or refresh tokens. sessionStorage is still readable by same-origin JavaScript; if XSS occurs while the flow is running, the verifier can be exposed. Use a tested OAuth/OIDC library to handle callbacks, state, PKCE verifiers, issuers, and errors consistently; set short timeouts and do not log transactions.

### 13.3. Avoid Implicit Flow for New Applications

The Implicit Flow previously returned access tokens directly via the front-channel. Tokens could appear in the URL fragment and other client surfaces. For new applications, use the Authorization Code Flow with PKCE per OAuth security best practices and authorization server guidance.

Do not pass tokens via query string or fragment for callback convenience. A short-lived authorization code is a different credential from an access token and must be exchanged following the proper flow.

## 14. Access Token Lifetime, Scope, and Audience

Reduce the impact if a token is exposed by restricting:
- Lifetime: appropriately short-lived access tokens.
- Scope: grant only necessary permissions.
- Audience/resource: usable only for the intended API.
- Subject/tenant: bind user and tenant appropriately.
- Token type: verify the right token type.
- Revocation: ability to invalidate when needed.

Do not use a single broad admin access token for the entire frontend. APIs must check issuer, audience, expiration, signature/introspection, and per-endpoint permissions.

### 14.1. Decoding a JWT Is Not Validating It

A client may decode a JWT to read claims for the UI, but cannot rely on decoding to prove the token is valid. The server/resource API needs to verify the signature or introspection, issuer, audience, expiration, not-before, and corresponding policy.

Never allow the client to tamper with role or scope claims and treat them as real permissions.

### 14.2. Do Not Store Excess Claims

JWTs may contain PII or metadata. The payload is usually readable if only signed. Keep claims minimal and avoid putting unnecessary sensitive data in tokens; tokens can appear in various debug/log components if the system mishandles them.

## 15. Refresh Token Rotation and Reuse Detection

If an authorization server issues refresh tokens to a public client, it needs a mechanism to mitigate the risk of copied tokens. A common model is **refresh token rotation**: on every successful refresh, the server issues a new refresh token and invalidates the old token.

If an old token is reused after rotation, the server can detect the reuse signal and revoke the token family/session per policy.

High-level flow:

~~~mermaid
sequenceDiagram
    participant C as Browser client
    participant A as Authorization Server
    C->>A: Refresh token R1
    A->>A: Check R1 and family state
    A-->>C: New access token + refresh token R2
    A->>A: Invalidate R1
    Note over C,A: If R1 is reused, apply reuse detection/revoke policy
~~~

### 15.1. Race Conditions When Multiple Tabs Refresh

If two tabs share a refresh token rotation family, both may send the old token nearly simultaneously. One request succeeds and rotates to a new token; the other may be treated as reuse and revoke the entire family depending on the provider.

Single-flight refresh at an appropriate scope, tab synchronization, or a BFF centralizing refreshes on the server is needed. Do not broadcast raw refresh token values over BroadcastChannel unless truly necessary and evaluated against the threat model.

### 15.2. Rotation Does Not Replace XSS Defense

If XSS runs in the SPA, the script can use active tokens or trigger the refresh flow. Rotation helps detect certain replay scenarios of copied tokens; it does not prevent malicious scripts from acting in the current session.

## 16. Web Crypto and Client-Side Token Encryption

Applications sometimes encrypt tokens before saving to localStorage/IndexedDB. However, if same-origin JavaScript can obtain the key or ask the application to decrypt, XSS can do the same.

The Web Crypto API can generate non-exportable CryptoKeys:

~~~js
const key = await crypto.subtle.generateKey(
  {
    name: "AES-GCM",
    length: 256
  },
  false,
  ["encrypt", "decrypt"]
);
~~~

extractable=false restricts exporting the key as raw/JWK via the API. This is useful for certain threat models, but does not by itself protect against XSS running in an origin that is permitted to use the key to decrypt.

### 16.1. Client-Side Encryption Requires a Specific Threat Model

Encrypting local storage can reduce certain risks when data files are copied offline without the key. But if the key is stored alongside the ciphertext or automatically derived from the same JavaScript context, a same-origin attacker can access the decryption process.

Do not describe encrypting with a key in the bundle as an XSS defense. Protecting data from device owners or malware requires separate key and platform models; standard web browsers have clear limits.

### 16.2. WebAuthn Is Not Token Storage

WebAuthn/passkeys use public-key credentials bound to an authenticator for authentication. It can reduce the need to keep passwords or long-lived secrets, but does not turn localStorage into a vault and does not replace post-login session/access token design.

## 17. Service Workers Are Not Secret Vaults

Service workers run in the origin and can handle fetch/push/background events per the browser lifecycle. They can hold state in memory or use IndexedDB/Cache Storage, yet those stores still belong to the origin and can be accessed by same-origin scripts according to permissions.

Do not move a refresh token into a service worker and conclude XSS cannot use the token. A service worker can also be replaced via its update lifecycle if the worker delivery path is unprotected.

Use service workers for offline/cache/push as needed; keep credentials according to an evaluated session/BFF architecture or storage strategy.

## 18. Do Not Place Tokens in URLs, DOM, or Logs

Tokens should not appear in query strings, URL fragments, share/redirect target links, HTML attributes, hidden inputs, DOM datasets, console logs, exception messages, analytics, telemetry, crash reports, server/proxy access logs, screenshots, support tickets, postMessage to untrusted origins, or unnecessary response caches.

URLs can be saved in history, Referer headers per policy, proxy logs, and monitoring. If a token has appeared in a URL/log, treat it as a potentially compromised credential and evaluate revocation/rotation.

### 18.1. Do Not Log Authorization

Middleware and observability pipelines need redaction for headers such as Authorization, Cookie, and Set-Cookie. Do not log full requests/responses by default.

Use non-credential request IDs for correlation. If token investigation is needed, use a dedicated token fingerprint/identifier that cannot be used as a credential.

### 18.2. postMessage and Token Handoff

If multiple windows exchange authorization results, verify the exact event.origin, expected event.source, and message schema. Use a specific targetOrigin instead of a wildcard. Do not broadcast tokens to all windows or accept messages containing tokens from arbitrary origins.

## 19. Calling APIs and Protecting Bearer Tokens

When using an access token in an Authorization header:

~~~js
const response = await fetch("https://api.example.test/orders", {
  headers: {
    Authorization: "Bearer " + accessToken
  }
});
~~~

You must:
- Send only over HTTPS.
- Restrict origins/audiences.
- Avoid automatically attaching tokens to all requests.
- Prevent passing tokens across unexpected redirects.
- Redact Authorization in logs/proxies.
- Check scopes and permissions on the resource server.
- Prevent responses from containing other users' data.

CORS is needed for browsers to read cross-origin responses, but CORS does not validate tokens or decide whether a user has permission to access a record. The resource server must verify the token on every request.

### 19.1. Redirects and Credential Leakage

If a request with Authorization is redirected to another origin, do not assume all browsers/clients handle credentials identically. Avoid redirecting APIs to hosts outside the allowlist; design endpoints to return clear responses and inspect redirect chains in DevTools.

Do not automatically follow redirect URLs supplied by servers or user input when the token could be sent to an unintended destination.

## 20. Token Refresh and Handling 401

When an access token expires, the API may return 401. The client needs to distinguish expired access tokens, revoked sessions, invalid audiences/scopes, malformed tokens, or backend authentication errors.

A common strategy:
1. Receive 401 from an authenticated request.
2. Check whether the request is allowed to retry and refresh has not yet been attempted for this request.
3. Perform a single refresh operation if the session is still valid.
4. Store the new token per strategy.
5. Retry the original request at most once if the body is replayable.
6. If refresh fails, clear client state, navigate to login, and handle the server session.
7. Do not retry in a loop if the API continues returning 401.

### 20.1. Do Not Blindly Refresh Non-Idempotent Requests

A POST may have already been processed by the server before the client received a 401 from a proxy layer or abnormal response. Retrying must be based on the API contract, idempotency keys, and body replayability.

### 20.2. Single-Flight Refresh

Within a single tab, use a shared Promise so multiple requests wait for one refresh operation instead of sending parallel refresh tokens. Across multiple tabs, a BFF centralizing refreshes on the server is usually simpler; if an SPA coordinates itself, broadcast only "refreshed" or "logged out" status, avoiding broadcasting tokens unless necessary.

## 21. Logout, Revocation, and Session Expiration

Logout has three distinct parts:

1. **Server-side revoke:** invalidate the session or refresh token per design.
2. **Browser cleanup:** clear tokens in memory/storage and expire cookies via server response.
3. **UI/session coordination:** update other tabs, close WebSockets, and clear sensitive cached data.

Clearing localStorage or closing a tab does not automatically revoke copied tokens. Expiring a cookie does not automatically revoke a refresh token if the authorization server still accepts it.

### 21.1. Logout from All Devices

If the product supports "log out all devices," the backend must manage sessions/token families by user/device and revoke them on the server. Clearing site data in one browser only deletes data in the current profile; it does not affect other devices.

### 21.2. Syncing Logout Across Tabs

BroadcastChannel can be used to signal logout status:

~~~js
const channel = new BroadcastChannel("auth-events");

channel.postMessage({ type: "LOGOUT" });

channel.addEventListener("message", (event) => {
  if (event.data?.type === "LOGOUT") {
    clearInMemoryAuthState();
    showSignedOutUI();
  }
});
~~~

This message is only a UI signal. Receiving tabs must still verify the session/server when needed; do not treat BroadcastChannel as an authentication source.

## 22. CORS, Cookies, and Credentials Mode

When using cookies for cross-origin APIs, Fetch may require credentials: "include" and the server must configure CORS credentials properly:

~~~js
const response = await fetch("https://api.example.test/profile", {
  credentials: "include"
});
~~~

The server needs:
- Access-Control-Allow-Origin set to a specific origin, not *.
- Access-Control-Allow-Credentials: true.
- Vary: Origin when the response varies by Origin.
- Appropriate cookie Domain/Path/Secure/SameSite configuration.
- CSRF defenses for state-changing requests.

Third-party cookie restrictions and storage partitioning may still block cookies in some contexts. Do not assume credentials: include guarantees cookies are always sent.

### 22.1. Bearer Tokens and CORS

If an SPA sends an Authorization header to a cross-origin API, the request may trigger a preflight. The server must allow that header via Access-Control-Allow-Headers and the frontend origin via Access-Control-Allow-Origin.

CORS only decides whether the browser shares the response with scripts. It does not replace token validation, authorization, or CSRF defense.

## 23. CSP, Trusted Types, and Reducing XSS Risk

Because same-origin JavaScript can read Web Storage and use tokens in memory, XSS defense is a critical prerequisite for SPA token storage.

Risk reduction layers:
- Context-aware output encoding.
- Use textContent and safe DOM APIs.
- Avoid innerHTML with untrusted data.
- CSP with nonces/hashes and minimal script sources.
- Trusted Types for DOM injection sinks when browsers support them.
- Control dependencies and third-party scripts.
- Avoid eval or dynamic code generation unless necessary.
- Update libraries and audit the supply chain.
- Minimal authorization and scopes at the API.

CSP/Trusted Types reduce certain XSS vectors but do not guarantee zero XSS. Do not use them to justify storing long-lived refresh tokens in localStorage.

### 23.1. HttpOnly and XSS

HttpOnly reduces the ability for scripts to read session cookies. However, malicious scripts can still perform same-origin requests and the browser automatically attaches cookies. Therefore, combine HttpOnly with XSS prevention, CSRF defenses, reauthentication for sensitive actions, and server-side authorization.

## 24. Architectural Decision: Which Approach to Choose?

| Architecture | Where Are Tokens? | When Suitable | Risks / Work to Handle |
| --- | --- | --- | --- |
| BFF + session cookie | OAuth tokens on backend; browser holds opaque HttpOnly cookie | Sensitive applications wanting to keep tokens out of JavaScript | Needs BFF, CSRF defense, session management, and scaling. |
| SPA + memory access token | Access token in JS memory; refresh via suitable flow | Public client SPA, short-lived tokens, acceptable to re-login on reload | XSS can still use runtime tokens; refresh coordination is complex. |
| SPA + sessionStorage | Tokens in tab session | Only when product requirements/threat model accept JS-readable storage | Readable by XSS; session restore and tab lifecycle need evaluation. |
| SPA + localStorage | Tokens persist long-term per origin | Only consider when XSS/persistence risk is accepted with strict controls | High exfiltration and long-persistence risk; not preferred for refresh tokens. |
| SPA + IndexedDB | Tokens in origin database | Offers no anti-XSS advantage over Web Storage | More complex API yet still JS-readable. |

There is no single answer for every application. For applications with sensitive data or high-value refresh tokens, starting by evaluating a BFF is often a worthwhile choice. If choosing a direct SPA, keep short-lived tokens in memory when possible, restrict scope/audience, and invest in XSS defense.

## 25. Inspecting Token Storage with DevTools

In a test environment:
1. Open DevTools → Application/Storage.
2. Inspect Cookies and their HttpOnly, Secure, SameSite, Domain, and Path attributes.
3. Inspect localStorage and sessionStorage.
4. Inspect IndexedDB and Cache Storage.
5. Open Network and inspect Authorization/Cookie headers without copying secret values.
6. Search for tokens in URLs, response bodies, console logs, and source maps.
7. Reload the page and determine which credentials remain.
8. Log out and verify server revocation alongside browser cleanup.
9. Open a second tab to test refresh races and logout coordination.
10. Use test profiles and dummy tokens; never include real credentials in screenshots or tickets.

### 25.1. Testing XSS Impact in the Lab

In a demo application you control, use a benign payload to demonstrate that same-origin scripts can read localStorage/sessionStorage and call test APIs. Then compare with an HttpOnly cookie: the script cannot read the cookie value via document.cookie, yet same-origin requests can still have the browser send the cookie.

Do not test payloads on unauthorized websites or accounts.

### 25.2. Testing Rotation/Reuse

With a staging authorization server:
- Issue a test refresh token.
- Refresh once and receive the new token.
- Attempt to reuse the old token per a provider-permitted lab procedure.
- Observe the reuse detection/revocation event.
- Verify the client handles session invalidation and prompts for re-login.

Do not attempt to replay production refresh tokens. Token reuse tests can revoke the entire session/token family.

## 26. Common Misconceptions

| Claim | Assessment | Explanation |
| --- | --- | --- |
| "localStorage is safe because only our domain accesses it." | **False** | XSS or third-party scripts running in the same origin can read it. |
| "sessionStorage cannot be stolen by XSS." | **False** | Same-origin JavaScript can still read it. |
| "IndexedDB is safer against XSS than localStorage." | **False** | Both are accessible by same-origin scripts. |
| "Encrypting tokens with a key in the bundle protects them." | **False** | XSS can grab the key or invoke the decryption routine itself. |
| "HttpOnly cookies stop all XSS actions." | **False** | XSS can still call APIs and the browser sends cookies. |
| "SameSite replaces CSRF tokens in every app." | **False** | Site context, browser support, and request design must be evaluated. |
| "CORS prevents CSRF." | **False** | CORS primarily controls reading responses; requests can still be sent. |
| "SPAs can hide client_secret with obfuscation." | **False** | The bundle is downloaded to the browser and can be inspected. |
| "Signed JWT payloads cannot be read by anyone." | **False** | JWS is usually only signed; payloads can be decoded. |
| "ID tokens can be used instead of access tokens." | **False** | The audience and purpose of the two tokens are different. |
| "Deleting a token from storage revokes the token." | **False** | The server/provider must revoke it or wait for expiration. |
| "Refresh token rotation stops all XSS." | **False** | XSS can use tokens within the active session. |
| "Service workers are safe vaults for tokens." | **False** | Workers and their storage still belong to the origin's trust boundary. |
| "Web Crypto non-extractable keys stop all malicious scripts." | **False** | Same-origin scripts can invoke crypto operations permitted to the app. |
| "WSS/HTTPS makes tokens safe if stored in localStorage." | **False** | TLS protects transport, not against XSS reading storage. |
| "BroadcastChannel can be used to authenticate tabs." | **False** | Messages are coordination signals, not proof of a valid session. |
| "Logging out in one tab automatically revokes all devices." | **False** | The backend must manage and revoke sessions/tokens server-side. |

## 27. Token Storage Review Checklist

- [ ] Classify access tokens, refresh tokens, ID tokens, and session identifiers.
- [ ] Identify browser apps as public clients; do not embed client_secret.
- [ ] Evaluate a BFF before putting long-lived refresh tokens in JavaScript storage.
- [ ] If using an SPA, prefer short-lived access tokens in memory where appropriate.
- [ ] Do not treat localStorage, sessionStorage, or IndexedDB as anti-XSS vaults.
- [ ] Do not put tokens in URLs, fragments, DOM, console, telemetry, or source maps.
- [ ] Restrict access tokens by expiry, scope, and audience.
- [ ] Use Authorization Code Flow with PKCE for browser public clients.
- [ ] Verify state, redirect URI, issuer, and nonce per the flow.
- [ ] Use refresh rotation/reuse detection if the provider supports refresh tokens for public clients.
- [ ] Handle refresh races across requests and tabs.
- [ ] Do not infinitely retry POSTs or refreshes.
- [ ] If using cookies, set Secure, HttpOnly, and appropriate SameSite.
- [ ] Consider __Host- cookies with Path=/ and no Domain where appropriate.
- [ ] Protect cookie-authenticated state-changing requests against CSRF.
- [ ] Check Origin/Fetch Metadata on the server per the threat model.
- [ ] Do not treat CORS as authentication, authorization, or CSRF defense.
- [ ] Only send bearer tokens to allowlisted HTTPS origins.
- [ ] Redact Authorization, Cookie, Set-Cookie, and tokens from logs.
- [ ] Defend against XSS with output encoding, safe DOM, CSP, and Trusted Types where appropriate.
- [ ] Do not rely on client-side encryption or service workers to stop XSS.
- [ ] Revoke sessions/tokens server-side upon logout or compromise.
- [ ] Clear client-side credentials and cookies with the exact scope after logout.
- [ ] Sync logout across tabs without broadcasting secrets.
- [ ] Check remaining data in cache, IndexedDB, and Web Storage.
- [ ] Test token expiration, refresh, reuse, revocation, and multi-tab flows.
- [ ] Use DevTools with dummy data and do not store credentials in reports.

## 28. Summary

Token storage is an architectural decision about where credentials live, who can read or use them, and for how long. Memory reduces persistence but does not prevent XSS from using tokens while the page is running. localStorage, sessionStorage, and IndexedDB are all accessible by same-origin JavaScript. HttpOnly cookies reduce the ability to read cookies via scripts, but the browser sends cookies automatically, requiring CSRF defenses.

For sensitive applications, a BFF holding OAuth tokens on the backend and using an HttpOnly session cookie is a strong model to consider. If an SPA calls APIs directly, use Authorization Code Flow with PKCE, short-lived access tokens, minimal scope/audience, intentional storage, and refresh token rotation/reuse detection per provider capabilities. Never embed client secrets in the frontend.

Three principles to remember:

1. **Choose storage based on threat model:** distinguish XSS from CSRF; no Web Storage or IndexedDB creates a boundary against same-origin scripts.
2. **Reduce credential value:** keep tokens short-lived, narrowly scoped, and correctly audienced; protect refresh tokens with rotation, reuse detection, and revocation.
3. **Enforce on the server:** cookies, CORS, CSP, and client state do not replace authentication, authorization, CSRF defenses, or server-side session revocation.

When reviewing token storage, ask: **which tokens are being stored, which JavaScript can read or use them, how long do credentials persist, does the browser automatically send cookies, how are XSS/CSRF handled, do refresh tokens have rotation/reuse detection, and has logout revoked server-side state as well as cleaned browser state?** Answering these questions clearly helps select the right token architecture and reduce impact when the browser context is compromised.
