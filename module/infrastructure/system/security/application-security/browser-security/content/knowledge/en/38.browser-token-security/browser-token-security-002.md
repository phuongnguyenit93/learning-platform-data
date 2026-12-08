# Refresh Tokens

## Lesson Objectives

After this lesson, you will be able to:

- Explain what a refresh token is used for and distinguish it from an access token, session cookie, and ID token.
- Describe the refresh token lifecycle in OAuth 2.0, including issuance, usage, rotation, expiration, and revocation.
- Understand why browser applications are public clients and the requirements for protecting refresh tokens when running in an SPA.
- Compare storing tokens in memory, Web Storage, cookies, and the Backend for Frontend (BFF) architecture.
- Handle concurrent refreshes across multiple requests or tabs to avoid race conditions and false reuse detection.
- Design logout, refresh failure handling, token revocation, and test token theft scenarios.

## 1. What Is a Refresh Token?

In OAuth 2.0, an access token is the credential a client sends to a resource server to access an API. Access tokens usually have a relatively short lifetime. When an access token expires, the client may need another credential to obtain a new access token without requiring the user to log in again. That credential is the refresh token.

A refresh token is sent to the authorization server/token endpoint, not to business APIs like an access token. The authorization server validates the refresh token, client status, grant policies, and related conditions before issuing a new access token. Depending on configuration, the server may simultaneously issue a new refresh token and invalidate the old one.

| Credential | Purpose | Where Used |
| --- | --- | --- |
| Access token | Grants access to a resource server/API per scope, audience, and lifetime. | Sent to the API, typically via `Authorization: Bearer ...`. |
| Refresh token | Requests a new access token when the access token expires or needs renewal. | Sent to the authorization server/token endpoint. |
| ID token | Carries user authentication information in OpenID Connect. | Used by the client to verify the login result per OIDC rules; not used instead of an access token to call APIs. |
| Session cookie | Maintains the session of the application or BFF. | Automatically sent by the browser to matching host/path per cookie policy. |

Refresh tokens are typically higher value than access tokens because they can be used to mint multiple access tokens over a period of time. If an attacker obtains a valid refresh token, they can maintain access after the initial access token expires. Therefore, refresh tokens must be protected as long-lived credentials with appropriate detection, limits, and revocation mechanisms.

## 2. Refresh Token Lifecycle

A common lifecycle consists of the following steps:

1. The user completes login via the Authorization Code Flow with PKCE.
2. The authorization server issues an access token and, if the client qualifies per policy, a refresh token.
3. The client uses the access token to call the API.
4. When the access token expires or the API reports an expired token, the client calls the token endpoint with `grant_type=refresh_token`.
5. The authorization server verifies the refresh token and client constraints.
6. The server issues a new access token. If rotation is enabled, the server simultaneously issues a new refresh token and invalidates the just-used refresh token.
7. The client atomically replaces the old tokens with the new tokens and continues requests.
8. When the session expires, on logout, when the token is revoked, or when reuse is detected, the client stops refreshing and requires re-authentication.

```mermaid
sequenceDiagram
  participant B as Browser client
  participant AS as Authorization server
  participant API as Resource server
  B->>API: Request with access token A1
  API-->>B: 401 / token expired
  B->>AS: grant_type=refresh_token, RT1
  AS->>AS: Verify RT1 and policy
  AS-->>B: Access token A2 + refresh token RT2
  Note over AS: RT1 is invalidated upon successful rotation
  B->>API: Retry request with access token A2
  API-->>B: Response per granted permissions
```

This is an illustrative flow. An API may return a specific error code for an expired access token; not every `401` means the token expired. The client should not refresh unconditionally on every `401` error, as the error could be due to wrong audience, invalid signature, locked account, or a revoked session.

## 3. Calling the Token Endpoint with a Refresh Token

In OAuth 2.0, a refresh request typically uses `application/x-www-form-urlencoded`:

```http
POST /oauth/token HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=RT1&client_id=browser-app
```

For public clients, do not send a client secret embedded in JavaScript. The Client ID is not a secret. The authorization server needs to know the client is a public client and apply the corresponding refresh token protection requirements. If the token is bound with DPoP or another sender-constraining mechanism, the request must include proof of key possession per the protocol.

If the request includes a `scope` field, the new scope must not exceed the originally granted permissions; omitting this field usually means continuing with the scopes bound to the refresh token/grant per server policy. A client cannot use a refresh token to elevate privileges or arbitrarily change audience.

The response may look like:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Pragma: no-cache
Content-Type: application/json

{
  "access_token": "AT2",
  "token_type": "Bearer",
  "expires_in": 300,
  "refresh_token": "RT2",
  "scope": "profile orders.read"
}
```

The values in the example are placeholders. Token responses must not be cached in the browser or shared caches. The client must read `expires_in`, scope, and required fields per the authorization server's contract; do not infer lifetime from the fact that the token is a JWT or from an unverified claim.

For a browser SPA calling the token endpoint cross-origin, the authorization server must configure appropriate CORS for the SPA's origin. CORS only allows JavaScript to read the response; it does not replace refresh token verification, PKCE from the initial authorization code flow, or rotation policy. If using a BFF, the browser usually does not call the token endpoint directly; the BFF performs this operation on the server.

## 4. Why Do Refresh Tokens Need Rotation or Sender Constraints?

Refresh tokens can be long-lived and mint new access tokens, so simply setting a long lifetime and reusing the same token across all refreshes creates significant risk. For public clients such as SPAs, OAuth Security Best Current Practice requires the authorization server to protect refresh tokens using either a sender-constraining mechanism or refresh token rotation capable of reuse detection.

### 4.1. Refresh Token Rotation

When rotation is enabled, each successful refresh will:

- Accept the current refresh token.
- Issue a new refresh token.
- Invalidate the just-used refresh token.
- Bind the new token to the same token family/grant or corresponding session state.

Example token chain:

```text
RT-1 --refresh--> RT-2 --refresh--> RT-3 --refresh--> RT-4
  |                 |                 |
  invalid           invalid           invalid
```

The client needs to replace the old token with the new token immediately after a successful response. If it continues sending RT-1 after RT-1 has been invalidated, the authorization server can detect this as reuse.

### 4.2. Reuse Detection

Suppose an attacker copies RT-1 before the user uses it. The user refreshes first and receives RT-2; RT-1 is invalidated. Later, the attacker uses the copied RT-1. The server detects that an old token was reused and can conclude the token family may have been compromised. A secure policy typically revokes the entire token family or related grant, forcing the user to re-authenticate.

Reuse detection cannot always identify who the attacker is. The server only knows the same refresh token was reused after rotation. Therefore, even a legitimate client can trigger a reuse event if it sends the same token concurrently from multiple tabs or requests. The client must be designed to avoid refresh races, and the server needs a clear policy for retry situations.

### 4.3. Sender-Constrained Refresh Tokens

Sender-constraining binds a token to a key or mechanism proving the client possesses a cryptographic factor. DPoP (Demonstrating Proof of Possession) is a mechanism that can bind a token to a public/private key pair. When refreshing, the client sends an appropriate DPoP proof; the server verifies the proof, key thumbprint, and claims such as HTTP method/URI, timestamp, JWT ID, and nonce if present.

Sender-constraining reduces the value of a standalone copied token because the attacker also needs the corresponding key. However, if XSS running in the same browser context can invoke signing logic or use the key with the application's permissions, the protective benefit still depends on how the key is stored and what signing APIs are exposed. Do not treat DPoP as a replacement for XSS protection, access controls, or rotation policies.

## 5. Refresh Tokens in the Browser: Public Clients and Architectural Choices

An SPA's JavaScript code is downloaded to the user's device. Users can read the bundle, modify the runtime, and observe requests. Therefore, an SPA is a public client: it cannot secretly hold a long-lived client secret. A refresh token that JavaScript can use can also be stolen or abused by same-origin malicious code when XSS occurs.

### 5.1. Keeping Refresh Tokens in Memory

Memory storage holds tokens in JavaScript variables or module state. Upon reload or closing the context, tokens are usually lost from memory. This reduces lifetime and avoids leaving refresh tokens in Web Storage long-term.

Limitations:

- Reloading may require the user to log in again if there is no session recovery mechanism.
- XSS running in the page can read the token if it can access the state or interfere with the refresh flow.
- Multiple tabs do not automatically share memory, so they might concurrently refresh using a token restored from another source or create separate sessions.

Memory is not a security zone against XSS; it only changes storage duration and access scope.

### 5.2. Using localStorage, sessionStorage, or IndexedDB

These APIs are convenient for preserving tokens across reloads or sharing between contexts per each storage's scope. However, same-origin JavaScript can read that data. Stored XSS can grab the refresh token and exfiltrate it, and the token can remain on a shared device after the tab closes.

Do not choose `localStorage` merely because it is easy to implement or because the refresh token is encrypted before saving. If the decryption key is available in JavaScript or the same origin, XSS can call the decryption logic or grab the token after the application uses it. IndexedDB is also not an anti-XSS secret vault.

If the product still stores refresh tokens client-side, it needs a clear threat model, rotation/reuse detection or sender-constraining per authorization server requirements, limited lifetime and scope, CSP/Trusted Types, XSS controls, cleanup on logout, and a revocation process when anomalies are detected. Do not store a client secret alongside the refresh token.

### 5.3. HttpOnly Cookies and Backend for Frontend

A BFF architecture keeps access tokens and refresh tokens on the server side. The browser only holds a BFF session cookie, typically with `Secure`, `HttpOnly`, and appropriate `SameSite`. When the frontend calls the application's API, the BFF validates the session and then uses the server-side access token to call the resource server. When the access token expires, the BFF uses the refresh token on the server to request a new token.

```mermaid
sequenceDiagram
  participant B as Browser SPA
  participant F as BFF
  participant AS as Authorization server
  participant API as Resource API
  B->>F: Request + HttpOnly session cookie
  F->>F: Verify session
  F->>API: Request with access token
  API-->>F: Token expired
  F->>AS: Refresh using server-stored RT
  AS-->>F: New access token + new RT
  F->>F: Securely store new RT
  F->>API: Retry with new access token
  API-->>F: Authorized data
  F-->>B: Response
```

A BFF reduces JavaScript's ability to read OAuth refresh tokens directly. However, XSS can still call BFF endpoints using the user's cookie and perform actions the user is allowed to perform. Automatically sent cookies also create CSRF risk, so the BFF needs CSRF tokens or equivalent defenses, `Origin`/Fetch Metadata checks, and appropriate SameSite settings.

Example BFF session cookie:

```http
Set-Cookie: __Host-app-session=random-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

Refresh tokens are stored in a server-side session store or appropriate secret store, never sent to the browser. When the BFF refreshes successfully with rotation, it must atomically update the new refresh token in the store before processing subsequent refreshes.

### 5.4. Comparing Options

| Architecture | Advantages | Risks / Costs |
| --- | --- | --- |
| SPA keeping tokens in memory | Simple, tokens lost when context ends, no BFF needed for every API. | XSS can still steal/abuse tokens; reloads and multi-tab are complex. |
| SPA keeping refresh tokens in Web Storage | Easy recovery after reload and sharing per storage scope. | Readable by same-origin JavaScript; high exfiltration risk under XSS. |
| BFF keeping tokens server-side | Refresh tokens do not appear in JavaScript; easy to centralize rotation, revocation, and auditing. | Requires backend/session store; must prevent CSRF and protect BFF/session cookies. |
| Cookies managed by authorization server in separate flow | Can leverage IdP session for top-level authentication. | Third-party cookie blocking/partitioning makes silent iframe refresh unreliable; do not assume IdP cookies are always available in an SPA. |

No storage option makes XSS vanish. A BFF changes where credentials are held and reduces the ability to extract tokens; it does not replace XSS prevention, CSRF protection, and authorization.

## 6. Implementing Refresh in an SPA

The following example illustrates a client keeping tokens in memory and calling the token endpoint. This example assumes an authorization server supporting refresh token rotation; endpoint names, CORS, and policies must match the IdP configuration.

```js
let accessToken = null;
let refreshToken = null;
let accessTokenExpiresAt = 0;
let refreshInFlight = null;

function setTokenResponse(tokens) {
  if (!tokens.access_token || !tokens.refresh_token ||
      !Number.isFinite(tokens.expires_in)) {
    throw new Error("Rotation response is missing required token fields.");
  }
  // Rotation mode: replace old token immediately when server issues new token.
  accessToken = tokens.access_token;
  refreshToken = tokens.refresh_token;
  accessTokenExpiresAt = Date.now() + tokens.expires_in * 1000;
}

async function refreshAccessToken() {
  if (refreshInFlight) return refreshInFlight;

  if (!refreshToken) {
    throw new Error("No refresh token is available.");
  }

  refreshInFlight = (async () => {
    const body = new URLSearchParams({
      grant_type: "refresh_token",
      client_id: "browser-app",
      refresh_token: refreshToken
    });

    const response = await fetch("https://id.example.com/oauth/token", {
      method: "POST",
      headers: {
        "Content-Type": "application/x-www-form-urlencoded"
      },
      body,
      cache: "no-store"
    });

    if (!response.ok) {
      throw new Error(`Refresh failed: ${response.status}`);
    }

    const tokens = await response.json();
    setTokenResponse(tokens);
    return accessToken;
  })();

  try {
    return await refreshInFlight;
  } finally {
    refreshInFlight = null;
  }
}
```

`refreshInFlight` prevents multiple requests in the same JavaScript context from refreshing the same token simultaneously. When rotation is enabled, `setTokenResponse()` must replace the old refresh token with the new token before allowing the next refresh. Because the example stores tokens in memory, there is no recovery after reload; a production application needs to handle login state and errors by design.

The example above assumes the authorization server always returns a replacement refresh token upon successful rotation. Some servers have different policies; the client must follow the specific contract and not assume the old token is still usable if the response lacks the field. If the request reached the server but the response was lost due to network interruption, the client does not know whether the server already consumed the old token. Do not automatically retry the old token indefinitely; use an IdP-supported recovery/retry mechanism or end the session and require re-authentication.

Do not refresh solely based on the client clock believing the token has expired. The client can use `expires_in` to proactively refresh slightly ahead of time, but the server remains the authority. Handle clock skew, suspended tabs, and requests arriving at the API after the token has expired.

### 6.1. Retrying API Calls After Refresh

Only retry requests when you know the error is an expired access token and the operation can be safely retried. For requests with side effects, use an idempotency key or appropriate business mechanism to avoid duplicate execution.

```js
async function fetchWithAccessToken(url, options = {}) {
  const send = (token) => fetch(url, {
    ...options,
    headers: {
      ...options.headers,
      Authorization: `Bearer ${token}`
    }
  });

  let response = await send(accessToken);

  if (!isExpiredAccessTokenResponse(response)) {
    return response;
  }

  const newToken = await refreshAccessToken();
  response = await send(newToken);
  return response;
}
```

`isExpiredAccessTokenResponse()` needs to check error codes or `WWW-Authenticate` per the API contract. Do not refresh on `403 Forbidden`, permission errors, wrong audience tokens, or arbitrary network errors. Limit retry counts; if the new token is still rejected, terminate the flow and handle the error rather than creating an infinite refresh loop.

## 7. Rotation and Handling Concurrent Refreshes

Rotation introduces a concurrency problem: the same refresh token should only be used once. Within a single tab, multiple requests may simultaneously receive an expired access token error. Across multiple tabs, each tab may hold a copy of the old token if tokens are stored in storage.

Example race condition:

```text
Tab A                  Authorization server             Tab B
  |---- refresh RT-1 -------->|                              |
  |                           |<--------- refresh RT-1 ------|
  |<--- AT-2 + RT-2 ----------|                              |
  |                           |---- reuse detected --------->|
  |                           |<--- request rejected ---------|
```

The outcome depends on processing order and server policy. One request may succeed while the other is treated as reuse. If the server revokes the entire token family, even the newly received valid refresh token can be invalidated. The client needs to coordinate so only one refresh runs at a time for the same token family.

### 7.1. Single-Flight Within One Tab

Use a shared promise like the example above so all requests in the same context wait for a single refresh. Only after the promise completes should queued requests be resent. If the refresh fails, all requests must receive the shared error and the client transitions to a re-login required state.

### 7.2. Multi-Tab Coordination

Possible approaches:

- `navigator.locks` to require a single tab to hold a lock during refresh if supported by the browser.
- `BroadcastChannel` to signal that a refresh completed or the session expired.
- A SharedWorker or single service layer to manage tokens across multiple tabs.
- A BFF to centralize refresh tokens on the server, where per-session transactions/locks can be used.

Do not send refresh tokens over `BroadcastChannel` just to synchronize. A same-origin channel is not a secret channel against XSS or malicious scripts. If using Web Storage as a signal, only store status/version or notifications without credentials.

Example notification without tokens:

```js
const authChannel = new BroadcastChannel("app-auth");

authChannel.addEventListener("message", ({ data }) => {
  if (data?.type === "session-ended") {
    clearInMemoryTokens();
    showSignedOutState();
  }

  if (data?.type === "tokens-updated") {
    // This tab needs to retrieve token state from the secure manager,
    // do not receive refresh tokens via BroadcastChannel.
    reloadAuthStateFromCoordinator();
  }
});
```

This snippet is only a notification protocol. `reloadAuthStateFromCoordinator()` must fetch state from the designed BFF/worker or manager. If each tab holds its own tokens in memory, a `tokens-updated` message alone does not give the other tab the new refresh token; the architecture must have a real coordinator or force the other tab to re-authenticate.

### 7.3. Server-Side Locking

With a BFF or server holding refresh tokens, use locks or transactions per session/token family so only one worker refreshes at a time. Update the new refresh token and old state in the same transaction if the datastore supports it. Other requests wait for the new result instead of sending the old token again.

Do not handle races by accepting all old token reuses for a long period. An overly wide grace window reduces the effectiveness of detecting stolen tokens. If the authorization server has a specific retry/idempotency policy, the client must follow that exact contract.

## 8. Expiration, Revocation, and Refresh Errors

A refresh token can become invalid for several reasons:

| Case | Meaning | Client Action |
| --- | --- | --- |
| `invalid_grant` | Refresh token is wrong, expired, already used, revoked, or no longer valid per policy. | Stop refreshing, clear local credentials, and prompt for re-login. |
| `invalid_client` | Client is unrecognized or misconfigured. | Do not retry indefinitely; log configuration error and escalate to operations handling. |
| `unauthorized_client` | Client is not allowed to use this grant or refresh flow. | Stop flow and fix authorization server configuration. |
| `invalid_scope` | Requested scope is invalid or exceeds granted permissions. | Do not self-expand scope; request a new authorization flow if the product permits. |
| `temporarily_unavailable` / network error | Authorization server temporarily unavailable or network failure. | Retry with bounded backoff/jitter if session is still valid; do not immediately delete tokens on transient errors. |
| `429` or rate limit | Client sent too many refresh requests. | Respect `Retry-After` if present, reduce frequency, and coordinate refreshes. |

OAuth token endpoints can use HTTP statuses and error codes per the protocol. The client needs to distinguish permanent credential errors from transient errors. Do not log raw request bodies because they contain refresh tokens.

### 8.1. Refresh Token Lifetime

Refresh tokens can have an absolute lifetime, idle lifetime, or activity-based expiration policy. The server should bound lifetime based on risk, client type, sensitivity, and revocation capability. Rotation does not mean refresh tokens live forever; the new token must still obey the lifetime of the grant/token family.

If a user is inactive for a long time, the session can expire even if an access token was refreshed earlier. The server should enforce both absolute lifetime and inactivity timeout where appropriate, while providing clear UX when re-login is needed.

### 8.2. Revocation

The OAuth Token Revocation endpoint allows a client to ask the authorization server to revoke a token. Upon logout or compromise detection, the system can revoke the refresh token and related tokens per policy. With rotation, the server typically needs to revoke the token family/grant to prevent old or new tokens in the same family from continuing to be used.

Revoking a refresh token does not necessarily invalidate already-issued access tokens immediately. If the resource server only verifies JWT signatures offline, the token may remain usable until `exp`. Rapid revocation requires short-lived access tokens, introspection, denylists, or an appropriate session/version check mechanism. The design must explicitly state the remaining validity window after logout/compromise.

### 8.3. Logout

Logout needs to:

1. End the application session on the server/BFF.
2. Revoke the refresh token or token family when the flow requires it and the authorization server supports it.
3. Expire the session cookie via `Set-Cookie` with matching name/path/domain and corresponding attributes.
4. Clear access tokens, refresh tokens, and user state in application-managed memory/storage.
5. Clear private data caches and notify other tabs of logout.
6. Navigate to the logged-out page and handle pending requests.

If the revocation endpoint is temporarily unreachable, the application needs a clear logout policy: it can end the local session immediately while recording a pending revoke state on the server/BFF for safe retry. Do not keep the UI looking logged in just because the revoke endpoint errored. With pure SPAs, if token revocation cannot be guaranteed, document the limitation clearly and rely on short expiration plus IdP revocation capability.

## 9. CSRF and Refresh Tokens in Cookies

If a refresh token is held in a cookie and the browser automatically sends cookies to the token endpoint, the refresh flow can face CSRF risks. An attacker may try to trigger a refresh or change session state via the victim's browser. Risk depends on domain, SameSite, endpoint, method, and credential policy.

For a BFF using session cookies:

- Use cookies with `Secure`, `HttpOnly`, appropriate `SameSite`, and host-only if possible.
- Protect refresh/logout endpoints with CSRF tokens or equivalent anti-CSRF defenses.
- Check `Origin` and Fetch Metadata on state-changing requests.
- Do not use GET to refresh or log out.
- Restrict CORS to specific origins; do not reflect arbitrary origins with credentials.
- Do not rely on CORS to replace CSRF tokens or session verification.

If an SPA sends the refresh token in the body to the token endpoint, the credential is not sent automatically like a cookie; however, the token can still be stolen via XSS, malicious extensions, or a compromised device environment. Each architecture has different risks and must be verified against actual flows.

## 10. XSS, CSP, and Refresh Tokens

XSS is one of the greatest risks to refresh tokens accessible to JavaScript. Stored XSS can wait for the user to reopen the app and steal the token; reflected/DOM XSS can read the token or call refresh logic in the current session.

Mitigations:

- Prefer a BFF when architecture and operations allow so refresh tokens do not appear in browser JavaScript.
- If using a public SPA client, apply rotation or sender-constraining per authorization server requirements.
- Keep access tokens in memory where appropriate; avoid storing long-lived refresh tokens in `localStorage`.
- Use strict CSP with nonces/hashes, `object-src 'none'`, `base-uri 'self'`, and restricted script sources.
- Use Trusted Types for dangerous DOM sinks in supported browsers.
- Encode output contextually, avoid `innerHTML`, and control third-party dependencies/scripts.
- Limit token lifetime, scope, audience, and enforce revocation capability.
- Do not put tokens into URLs, logs, analytics, error tracking, or cross-tab messages.

CSP and Trusted Types reduce XSS vectors but are not absolute guarantees. If a legitimate script or same-origin dependency is compromised, an attacker can still act with the application's permissions. Reducing sensitive data browser-side and limiting token reusability provide additional defense layers.

## 11. Refresh Tokens in Iframes and Silent Authentication

Some SPAs previously used hidden iframes to call the IdP and rely on IdP cookies to obtain new tokens without user interaction. This approach depends on third-party cookies and iframe behavior. Browsers may block or partition third-party cookies, causing silent authentication to fail even though the user is still logged in on another IdP tab.

Do not design refresh token rotation on the assumption that an iframe can always access the IdP's session cookie. Prefer properly issued refresh tokens for public clients with rotation/sender constraints, or a BFF holding tokens server-side. When the IdP requires re-interaction, the application must handle `login_required`, `interaction_required`, or equivalent errors with a clear re-login UX.

If using `postMessage` to exchange results between a popup/iframe and the app, set an exact `targetOrigin`, verify `event.origin`, `event.source`, and schema; do not send refresh tokens over unnecessary channels. Authorization codes and tokens must not be accepted solely because a message is well-formed.

## 12. Monitoring and Detecting Token Abuse

The authorization server/BFF should record necessary events to detect anomalies:

- Refresh token family or grant ID (using internal identifiers, not logging raw tokens).
- Client ID, appropriately pseudonymized user/session ID, and refresh timestamp.
- Success/failure outcome and standardized error codes.
- Reuse detection, revoked refresh tokens, or revoked token families.
- Unusual refresh counts, network addresses/risk signals per privacy policy.
- Device changes or anomalous concurrent refresh activity.

Never log refresh tokens, access tokens, DPoP private keys, session cookies, or full form bodies. When reuse is detected, there should be a workflow to alert, revoke the token family, terminate related sessions, and require the user to re-authenticate. User notifications should avoid disclosing details that help attackers probe the system.

## 13. Testing Refresh Tokens

Perform tests in a lab/staging environment with test accounts. Do not use production tokens or include real tokens in DevTools screenshots.

| Scenario | How to Test | Expected Result |
| --- | --- | --- |
| Normal refresh | Use an expired access token and a valid refresh token. | Token endpoint returns new access token; client updates state. |
| Rotation | Refresh RT-1, then retry RT-1. | RT-1 is rejected; server applies reuse policy to the token family. |
| Stolen token reuse | Simulate two clients holding the same RT-1; one refreshes first. | Subsequent reuse is detected and the grant/token family is handled per policy. |
| Concurrent refresh in one tab | Trigger multiple API requests expiring simultaneously. | Only one refresh executes; other requests await the shared result. |
| Concurrent refresh across tabs | Open multiple tabs sharing session/token source and let access token expire. | Coordinator/lock/BFF prevents sending the same refresh token concurrently. |
| Expired refresh token | Use a token past its absolute/idle lifetime. | Server returns appropriate error; client stops refreshing and prompts re-login. |
| Logout and revoke | Log out and try using the old refresh token. | Refresh token is rejected; local cookie/session is terminated. |
| Access token after revoke | Use an access token issued before the refresh token was revoked. | Behavior matches policy: short expiry, introspection, or denylist; do not assume revoking refresh automatically revokes already-issued JWTs. |
| XSS/storage exposure | Check whether tokens appear in Web Storage, logs, URLs, or analytics. | No tokens outside designed locations; no raw credentials logged. |
| CSRF on BFF refresh | Send a refresh request from a different lab origin. | Request is blocked per CSRF/Origin/Fetch Metadata policy. |
| Network interruption | Cut network between sending refresh and receiving response. | Client handles uncertain state, avoids infinite retries with old token, and recovers per server policy. |
| Rate limiting | Send refresh requests continuously. | Server rate-limits and client respects backoff/Retry-After. |

### 13.1. Observing with DevTools

In Network, filter requests to the token endpoint. Check `grant_type`, status, error code, `Cache-Control: no-store`, and whether the response includes a new refresh token when rotation is enabled. Do not copy requests via "Copy as cURL" or share HAR files without stripping tokens and cookies.

In Application/Storage, inspect Local Storage, Session Storage, IndexedDB, and Cookies to confirm refresh tokens do not appear outside the design. `HttpOnly` cookies are visible in DevTools even though JavaScript cannot read them. Across multiple tabs, observe refresh counts and response ordering to spot race conditions.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using a refresh token as an access token | API cannot validate the token per the right audience/semantics. | Only send refresh tokens to the authorization server/token endpoint. |
| Treating refresh tokens as low-sensitivity credentials | A stolen token can mint new access tokens for a long time. | Protect tokens, use rotation/reuse detection or sender-constraining, and set reasonable lifetimes. |
| Embedding a client secret in an SPA | Any user can download and extract the secret. | Register SPA as a public client; do not send client secrets. |
| Storing long-lived refresh tokens in localStorage without a threat model | XSS can read and exfiltrate the token. | Prefer BFF or public client design with rotation/sender constraint and XSS controls. |
| Not replacing the refresh token after rotation | Client sends an invalidated token and may trigger reuse detection. | Update the new token immediately after a successful response. |
| Multiple tabs refreshing the same token | Server may treat the second request as token reuse and revoke the family. | Single-flight, locks, coordinator, or centralize refreshes in a BFF. |
| Refreshing on every 401/403 error | Can cause loops and mask permission/config errors. | Refresh only when the API indicates an expired access token. |
| Assuming revoking a refresh token immediately invalidates JWT access tokens | Already-issued access tokens may stay valid until `exp`. | Design short-lived access tokens or introspection/denylists when fast revocation is needed. |
| Using hidden iframes as a universal refresh solution | Third-party cookie blocking can break silent auth. | Use an appropriate refresh flow or BFF and handle re-login prompts. |
| Sending refresh tokens over BroadcastChannel | Same-origin scripts can observe the channel and steal credentials. | Only broadcast status notifications; coordinate credentials via a secure source. |

## 15. Hands-On Exercise

Build a public client SPA in a test environment with an authorization server supporting refresh token rotation. If a backend is available, also create a BFF to compare the two architectures.

1. Execute the Authorization Code Flow with PKCE and receive an access token and refresh token per the IdP's policy.
2. Call a test API using the access token; set a short access token lifetime to observe refreshing.
3. Implement single-flight within a tab and update the new refresh token after rotation.
4. Open two tabs, make concurrent requests when the access token expires, and observe how the coordinator/lock handles it.
5. Use a copy of an old refresh token in the lab environment to test reuse detection and token family revocation.
6. Log out, call the revocation endpoint per IdP support, and attempt to use the revoked refresh token.
7. Check XSS exposure, Web Storage, URLs, logs, and Network traces; confirm no raw tokens are written outside designed locations.
8. If using a BFF, test session cookies, CSRF protection, and atomic refresh token updates in the BFF.
9. Interrupt the network between the refresh request and response to observe uncertain state handling, retries, and re-login prompts.
10. Document lifetime, rotation policy, reuse response, multi-tab handling, and access token revocation limitations.

You complete the exercise when you can explain how a refresh token mints new access tokens, why rotation requires reuse detection, how the browser protects credentials and coordinates multiple tabs, as well as how long an already-issued access token can remain valid after its refresh token is revoked.
