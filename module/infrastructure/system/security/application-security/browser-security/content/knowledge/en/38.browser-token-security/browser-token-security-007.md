# Token Expiration: Controlling Token Lifetimes and Login Sessions

Token expiration limits how long a credential is permitted to be used to access resources. In web applications, access tokens typically have a short lifetime; refresh tokens can be used to obtain new access tokens; and application or identity provider login sessions can have separate idle and absolute timeouts.

These milestones are related, yet not identical. An expired access token does not necessarily force the user to log in again if the refresh token and login session remain valid. Conversely, a cookie still sitting in the browser does not mean the server-side token or session is still accepted.

Secure design requires defining who checks expiration, which tokens are renewable, how credentials are revoked, how multiple simultaneously expiring requests are handled, and how the user is notified. The client machine's clock only serves the UI; the server is the authority deciding whether a token is still valid.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish the lifetimes of access tokens, refresh tokens, cookies, and login sessions.
- Explain the `exp`, `iat`, and `nbf` claims in a JWT.
- Distinguish locally verifiable JWTs from opaque tokens requiring server-side lookup.
- Verify signature, issuer, audience, and expiration before accepting a JWT.
- Understand clock skew and how to apply bounded leeway.
- Design short-lived access tokens and refresh tokens with rotation.
- Detect refresh token reuse and handle compromised token families.
- Distinguish expiration from revocation and logout.
- Choose browser storage/cookies appropriate for the threat model.
- Handle concurrent requests or multiple tabs needing a refresh simultaneously.
- Design idle timeouts, absolute timeouts, and re-authentication requirements.
- Test expired tokens, revoked tokens, wrong audiences, and refresh failures.

## 1. What Problem Does Token Expiration Solve?

An access token is a credential a client sends to an API to prove access permissions. If a token is stolen, an attacker can use the token while it remains valid, unless the server has a revocation or additional verification mechanism.

Limiting lifetimes reduces the window during which an exposed token remains usable. However, shorter lifetimes increase refresh frequency and require robust handling when networks drop or multiple requests expire together.

Basic flow:

~~~text
User logs in
       |
       v
Authorization server issues access token
and may issue refresh token
       |
       v
Client calls API with access token
       |
       v
Access token expires
       |
       v
Client sends refresh request
       |
       +---- Valid refresh -> new access token
       |
       +---- Expired/revoked refresh -> require re-login
~~~

Token expiration is not merely a UI countdown timer. The client can predict the timing to avoid failed requests, yet the server must verify the token on every protected request.

### 1.1 Why Not Use Non-Expiring Access Tokens?

Long-lived tokens increase risk when:

- Tokens leak via XSS, logs, extensions, or compromised devices.
- A user logs out yet the token is still accepted.
- User or tenant permissions change.
- A session is revoked or anomalous activity is detected.
- An old credential is copied to another device.

Short lifetimes limit the usability window of an exposed token, yet do not replace storage security, XSS prevention, revocation, or authorization.

### 1.2 There Is No One-Size-Fits-All Lifetime Number

Lifetime depends on:

- Data sensitivity.
- Client type and ability to protect credentials.
- Whether refresh tokens exist.
- Whether fast introspection or revocation exists.
- UX requirements and connectivity.
- Risk level if a token is stolen.
- Compliance and organizational policy requirements.

Do not default every access token to living exactly 5, 15, or 60 minutes. Set lifetimes based on the threat model, then test refresh, logout, and revocation.

## 2. Types of Expiration to Distinguish

| Component | What Expires? | Who Checks It? |
|---|---|---|
| Access token | Permission to use the token to call APIs | Resource server/API |
| Refresh token | Permission to request new access tokens | Authorization server |
| Session cookie | Cookie sent by the browser | Browser and server session |
| Server session | Server-side login session | Application/identity server |
| ID token | Assertion about a user authentication event | OIDC client per ID token purpose |
| Authorization code | Code exchanged for tokens, usually single-use and short-lived | Authorization server |

Do not use an ID token as an access token simply because it is signed and has an `exp` claim. The two token types have different audiences and purposes.

### 2.1 Access Token Expiration

When an access token expires, the resource server must reject requests authenticated with that token. With OAuth Bearer tokens, the API can return HTTP 401 and corresponding `WWW-Authenticate` details, such as the `invalid_token` error.

The client can attempt a refresh if a valid refresh credential remains. If the refresh fails, the user needs to log in again or perform an additional authentication flow.

### 2.2 Refresh Token Expiration

Refresh tokens are sent to the authorization server to obtain new access tokens. They can have:

- Absolute lifetime: a fixed expiration timestamp counted from issuance.
- Inactivity/idle lifetime: expires after a period of non-use.
- Rotation: each successful refresh issues a new refresh token and invalidates the old one.
- Revocation: invalidated early due to logout, reuse detection, or security decisions.

Not every system implements all of the above mechanisms. Policies must be defined on the authorization server.

### 2.3 Session Expiration

A login session can remain valid after an access token expires. For example, a browser session stays valid and the server can issue a new token via the refresh endpoint.

Conversely, a session may be revoked while an old JWT access token has not yet reached `exp`. If the API only verifies signature and expiration without a revocation check, the old token can still be accepted until it expires.

### 2.4 Cookie Expiration Is Not Token Revocation

Cookie `Expires` or `Max-Age` determines how long the browser keeps and sends the cookie. It does not remove tokens from the server-side database, nor does it guarantee the server has revoked the session.

Clearing cookies in the browser is necessary for logout UX, yet the server must still invalidate the corresponding session or refresh token.

## 3. Time in JWTs: exp, iat, and nbf

A JWT can contain registered claims describing when the token was created, becomes active, and expires.

### 3.1 exp — Expiration Time

`exp` is a NumericDate: seconds since the Unix epoch in UTC. If the claim is present, the token must not be accepted at or after the expiration time per JWT rules.

Example payload:

~~~json
{
  "iss": "https://identity.example.test/",
  "aud": "api://orders",
  "sub": "user-123",
  "iat": 1795340000,
  "nbf": 1795340000,
  "exp": 1795340900,
  "jti": "token-id-7f3a"
}
~~~

`exp` here is the expiration timestamp, not the lifetime in seconds. `exp - iat` indicates the duration from issuance to expiration if both claims are valid and use NumericDate.

The JWT specification does not mandate every JWT to have `exp`. However, applications using JWTs as access tokens should define a profile/token contract requiring expiration and reject tokens missing that claim.

### 3.2 iat — Issued At

`iat` indicates when the token was issued. The server can use it to:

- Verify the token was not issued too far in the future.
- Bound maximum token age.
- Investigate old tokens or detect tokens issued prior to a security cutoff.
- Support session or credential rotation policies.

`iat` does not automatically expire a token. If a token has `iat` without `exp`, the server cannot infer a lifetime unless the profile explicitly defines that rule.

### 3.3 nbf — Not Before

`nbf` indicates the token must not be accepted before a given time. Before `nbf`, the token is not yet valid; from that time onward, all other verification checks must still pass.

`nbf` is useful when a token is generated ahead of time but permitted for use only after a specific timestamp. Never use it as a substitute for `exp`.

### 3.4 jti — JWT ID

`jti` is a token identifier. It can support:

- Denylists/revocation.
- Detecting replay in certain protocols.
- Correlation in audit logs when handled safely.

`jti` does not revoke a token by itself. The server must store state or use another mechanism to know whether the token has been revoked.

## 4. Validating JWT Expiration Properly

JWT payloads are usually only Base64URL-encoded, not encrypted. Recipients can read claims without needing the secret. Reading the payload alone does not prove the token is valid.

The server must verify the signature or corresponding protection mechanism before trusting claims.

### 4.1 Verification Steps

For JWT access tokens, the resource server typically needs to:

1. Select a trusted key from configuration or controlled JWKS.
2. Allow only configured signing algorithms.
3. Verify the signature.
4. Check `iss` matches the expected issuer.
5. Check `aud` contains the exact resource server.
6. Require `exp` per token profile and check expiration.
7. Check `nbf` if present.
8. Check `iat` and token age per policy.
9. Check token type and required permission claims.
10. Perform authorization for the specific resource/action.

Do not accept an algorithm simply because the token declares it in the `alg` header. Never accept `none` or a mismatched key type.

### 4.2 Example Verification Using the jose Library

Node.js example using the `jose` library. `publicKey` must be obtained from a trusted key source managed per issuer:

~~~js
import { jwtVerify } from "jose";

async function verifyAccessToken(token, publicKey) {
  const { payload, protectedHeader } = await jwtVerify(
    token,
    publicKey,
    {
      algorithms: ["RS256"],
      issuer: "https://identity.example.test/",
      audience: "api://orders",
      requiredClaims: ["exp", "iat", "iss", "aud"],
      clockTolerance: 5
    }
  );

  if (protectedHeader.typ !== "at+jwt") {
    throw new Error("Unexpected token type");
  }

  if (typeof payload.sub !== "string" || !payload.sub) {
    throw new Error("Missing subject");
  }

  return payload;
}
~~~

This example uses the JWT access token profile with `typ: at+jwt`. If the system uses a different token profile, follow that profile. `clockTolerance: 5` is an example of a 5-second leeway, not a mandatory number for every system.

The library must verify signature, issuer, audience, expiration, and required claims. Never rewrite a JWT verifier using a few splits and Base64 decodes.

### 4.3 Opaque Access Tokens

An opaque token is a string carrying no locally inspectable JWT claims. The resource server typically validates it by:

- Calling the authorization server's introspection endpoint.
- Looking up the token in an internal session/store.
- Using a stateful gateway or middleware.

The authorization server returns status such as `active` along with relevant metadata. When the token expires or is revoked, introspection can reflect the new state depending on caching and design.

Opaque tokens have no `exp` for the client to read directly. Clients typically receive lifetime via the `expires_in` field in the token response.

### 4.4 Do Not Trust the Browser Clock

The browser clock can be inaccurate, changed by the user, or offset by timezones. The server must use synchronized clocks and decide token validity.

The client can use `expires_in` and the response receipt time to proactively refresh early. This is purely a UX optimization; the server remains the authority.

## 5. Clock Skew and Leeway

Machines in a system can drift by a few seconds. If the authorization server and resource server are out of sync, tokens may be rejected prematurely or accepted unexpectedly late.

### 5.1 Bounded Leeway

The server can apply a small tolerance for `exp` and `nbf` to handle clock skew. This margin should be:

- Centrally configured.
- Much smaller than the token lifetime.
- Consistent across APIs.
- Instrumented with metrics to detect clock drift.
- Tested at expiration boundaries.

Do not set leeway to minutes or hours just to hide clock problems. Overly large leeway extends the window during which a token can be accepted.

### 5.2 Use UTC and NumericDate

JWT NumericDate uses seconds since the Unix epoch. In JavaScript, `Date.now()` returns milliseconds.

Example:

~~~js
const nowInSeconds = Math.floor(Date.now() / 1000);
const remainingSeconds = payload.exp - nowInSeconds;

if (remainingSeconds <= 0) {
  console.log("Token has expired per client clock");
}
~~~

This is only a client-side prediction. Never use this check to grant access or replace server-side verification.

### 5.3 Controlled Early Refresh

Clients can refresh shortly before expiration to reduce failed requests due to network latency or clock skew. Do not refresh continuously on every component render.

One approach is keeping `expires_at` in memory based on `expires_in`, using a timer or pre-request check, and refreshing once when needed. When a tab is suspended, timers may fire late; therefore, 401 responses from the server must still be handled.

## 6. Access Token Lifetime and Refresh Token Lifetime

Access tokens typically have a shorter lifetime than refresh tokens. Refresh tokens are protected more strictly and used to obtain new credentials.

~~~text
Access token A
   | used to call API
   | expires
   v
Refresh token R1
   | sent to authorization server
   | valid and unused
   v
Access token B + Refresh token R2
   |
   | R1 is invalidated
   v
Continue calling API with B
~~~

### 6.1 Access Token

An access token should:

- Have an audience restricted to needed resource servers.
- Contain minimal scopes/permissions.
- Have an explicit expiration.
- Contain no unnecessary sensitive data.
- Be transmitted over TLS.
- Never appear in URLs, logs, or analytics.

An access token is a bearer credential if anyone holding it can use it. Therefore, short lifetimes only shrink the exposure window; they do not make a poorly stored or transmitted token safe.

### 6.2 Refresh Token

Refresh tokens carry greater power because they can mint new access tokens. Always:

- Protect them like login credentials.
- Avoid storing them in `localStorage` or `sessionStorage` if avoidable.
- Never put them in URL queries or fragments.
- Use rotation or sender-constrained refresh tokens for public clients per OAuth Security Best Current Practice.
- Enforce absolute lifetimes and inactivity lifetimes.
- Revoke the token family when reuse is detected per policy.
- Bind refresh tokens to the client/session/user and appropriate scope.

### 6.3 The expires_in Field

OAuth token responses typically include `expires_in`, which is the access token's lifetime in seconds from issuance.

Example:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "ACCESS_TOKEN_VALUE",
  "token_type": "Bearer",
  "expires_in": 600,
  "refresh_token": "REFRESH_TOKEN_VALUE"
}
~~~

`expires_in` is lifetime metadata. If the access token is a JWT, it may also have `exp`; clients should not assume every access token is a JWT or infer claims when tokens are opaque.

Token responses contain credentials, so they need `Cache-Control: no-store` and must not be written to shared HTTP caches.

## 7. Refresh Token Rotation and Reuse Detection

Refresh token rotation replaces an old refresh token with a new token after every successful use.

The server can manage a token family:

~~~text
Family F
  |
  +-- R1 (used, revoked)
          |
          +-- R2 (used, revoked)
                  |
                  +-- R3 (active)
~~~

If an attacker holds a copy of R1 and reuses it after R1 has been rotated, the server detects reuse. Because the server cannot know for sure who holds the legitimate copy, policy can revoke the token family to block the attacker from continuing to use descendant tokens.

### 7.1 Rotation Workflow

A secure refresh transaction typically performs:

1. Verify the refresh token exists and is not expired.
2. Verify the token has not been revoked or used previously.
3. Verify client/session/user and related constraints.
4. Generate a new access token.
5. Generate a new high-entropy refresh token.
6. Save the new token state and mark the old token used in an atomic transaction.
7. Return the new tokens to the client and send a new refresh cookie if using cookies.

If two requests use the same refresh token concurrently, the server must resolve the race according to a clear policy. Two transactions succeeding with two independent descendants defeats the purpose of rotation.

### 7.2 Reuse Detection

When an already-used refresh token is reused:

- Record a security event.
- Revoke the token family or related session per policy.
- Require re-authentication.
- Notify appropriately if anomalous behavior is detected.
- Never log raw refresh tokens.

Do not merely reject the old token while letting descendant tokens stay active if policy mandates family revocation.

### 7.3 Public Clients and Sender-Constrained Tokens

Browser/mobile applications are typically public clients: they cannot reliably keep a long-lived client secret.

OAuth Security Best Current Practice requires public clients to use refresh token rotation or sender-constrained refresh tokens to detect/prevent replay. DPoP is a sender-constraining mechanism that can bind tokens to client keys; mTLS is typically better suited for clients capable of managing certificates.

Do not embed a client secret in a JavaScript bundle and treat it as confidential. Users can download the bundle and read the value.

## 8. How Does Token Expiration Differ from Revocation?

Expiration is when a token automatically ceases to be valid by policy. Revocation is an active action rendering a token or session no longer accepted before its expiration.

| Mechanism | Impact |
|---|---|
| `exp` | Token expires after the specified timestamp |
| Refresh token rotation | Old token is invalidated when replaced |
| Token revocation | Authorization server marks token invalid |
| Introspection | Resource server queries token status |
| Denylist by `jti` | API rejects revoked token IDs |
| Session invalidation | Terminates server-side login session |
| Signing key rotation | Changes trusted keys; does not necessarily revoke individual tokens immediately |

### 8.1 Stateless JWTs Have Revocation Limits

If an API only verifies signature and `exp`, an issued JWT can remain valid until it expires even after the user logs out.

Options:

- Keep access token lifetimes short to bound the remaining validity window.
- Use a `jti` denylist until the token naturally expires.
- Use introspection or session version checks.
- Use stateful opaque tokens on the server.
- Revoke refresh tokens to prevent issuing new tokens.

Each option has latency, caching, availability, and complexity costs. Never describe a JWT as "immediately revoked" unless the API has a mechanism checking that state.

### 8.2 Logout Must Handle Both Server and Browser

A solid logout flow typically:

1. Sends a logout request to the server.
2. Revokes the refresh token or server session.
3. Clears the refresh cookie using matching cookie name/path/domain attributes.
4. Clears the access token from memory.
5. Clears sensitive UI/cached data as appropriate.
6. Notifies other tabs that the session has ended.
7. Navigates to a signed-out state.

If a JWT access token remains valid and the API does not check revocation, that token may still work until `exp`. Document this limitation clearly in the session design.

## 9. Idle Timeout and Absolute Timeout

Token lifetime is not the entire session policy.

### 9.1 Idle Timeout

An idle timeout ends a session if there is no valid activity for a period of time. The goal is reducing risk when a user leaves a logged-in device unattended.

Define what counts as activity. Do not let background polling or automatic requests extend a session indefinitely if the user is not genuinely interacting.

### 9.2 Absolute Timeout

An absolute timeout limits total session duration since initial authentication, regardless of continuous activity.

Example:

~~~text
Login at T0
  |
  +-- Idle timeout: ends after a period of inactivity
  |
  +-- Absolute timeout: ends at T0 + fixed lifetime
~~~

Refresh token rotation should not automatically extend an absolute session indefinitely. The server must retain the initial authentication timestamp or an independent absolute expiry milestone.

### 9.3 Reauthentication for Sensitive Actions

An active session does not mean every action should be permitted without re-authenticating. For high-risk actions such as changing email, changing password, adding an MFA method, creating an API key, or large payments, step-up authentication may be required.

Rely on `auth_time` or appropriate authentication metadata to determine the most recent authentication, not merely the `iat` of a recently refreshed access token.

## 10. Token Expiration in the Browser

How tokens are stored affects theft risk and refresh behavior.

### 10.1 localStorage and sessionStorage

Tokens in Web Storage can be read by same-origin JavaScript. If the application has XSS, malicious code can read access tokens or refresh tokens and exfiltrate them.

`sessionStorage` scopes lifetime per tab in many cases, yet can still be read by same-origin JavaScript. It is not an anti-XSS boundary.

Do not store long-lived refresh tokens in Web Storage just to simplify refreshing.

### 10.2 Memory Storage

Keeping access tokens in memory reduces persistence across reloads and avoids tokens automatically being written to disk via Web Storage. Yet XSS running on the page can still read or use tokens while they remain in memory.

Memory storage reduces storage surface, not absolute protection.

### 10.3 HttpOnly Cookies

Cookies can be set with attributes:

~~~http
Set-Cookie: __Host-refresh=RANDOM_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1209600
~~~

Meaning:

- `Secure`: only sent over secure transport.
- `HttpOnly`: JavaScript cannot read the cookie.
- `SameSite=Lax`: reduces sending cookies in certain cross-site contexts.
- `Path=/`: cookie applies to the host path root.
- `__Host-`: requires Secure, Path=/, and no Domain attribute.

HttpOnly cookies reduce direct token theft via JavaScript, yet XSS can still perform same-origin requests causing the browser to send cookies automatically. Thus, CSP, output encoding, Trusted Types, and XSS defenses are still needed.

### 10.4 Automatically Sent Cookies Require CSRF Protection

Cookie authentication carries CSRF risk because the browser automatically attaches cookies to matching requests.

For cookie-using refresh/logout endpoints, design:

- Appropriate SameSite.
- CSRF tokens or equivalent anti-CSRF mechanisms.
- Server-side Origin/Referer checks per policy.
- Accepting only expected methods and content types.
- Never changing state via GET.
- Never allowing broad arbitrary CORS credentials.

HttpOnly does not prevent CSRF. SameSite is a defense layer, yet site and origin are two different concepts.

### 10.5 Backend for Frontend (BFF)

A BFF holds OAuth access/refresh tokens on the server. The browser only holds a secure session cookie pointing to the BFF.

~~~text
Browser
  |
  | HttpOnly session cookie
  v
BFF / application server
  |
  | Access token + refresh token
  v
Authorization server / API
~~~

Advantages:

- OAuth tokens do not need to appear in JavaScript.
- Refresh tokens are protected in server-side storage.
- The BFF can manage rotation, revocation, and session timeouts.
- The browser uses a familiar session cookie model.

A BFF still requires CSRF protection, session fixation prevention, authorization, and securing the server-side token store.

## 11. Cookie Expiry and Server Token Expiry Must Be Synchronized

Cookie `Max-Age` only controls how long the browser keeps the cookie. The server must check refresh token or session expiry independently.

Example:

~~~http
Set-Cookie: __Host-refresh=...; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=604800
~~~

The browser may delete the cookie after seven days. Yet if the server revoked the refresh token after one day, the lingering cookie will not make a refresh succeed.

Conversely, if the cookie expires before the refresh token, the browser stops sending that credential even though the server-side record remains. This can be desirable behavior to limit how long credentials stay on the device.

### 11.1 Deleting Cookies Must Use the Exact Scope

When deleting a cookie, the response must use the same name and matching Path/Domain scope so the browser removes the right cookie. Cookies with the `__Host-` prefix must have no Domain and must use Path=/.

Example:

~~~http
Set-Cookie: __Host-refresh=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
~~~

Browser-side cookie deletion must accompany server revocation. Never just set an empty cookie and assume the session is revoked.

## 12. Handling Refresh in Browser Applications

An expired access token can cause multiple simultaneous requests to receive 401. If each request refreshes independently, multiple refresh token rotations can run in parallel and trigger unintended reuse detection.

### 12.1 Single-Flight Within One Tab

The client can share a single refresh Promise across requests in the same tab:

~~~js
let refreshPromise = null;

async function refreshAccessToken() {
  if (!refreshPromise) {
    refreshPromise = fetch("/auth/refresh", {
      method: "POST",
      credentials: "same-origin",
      cache: "no-store",
      headers: {
        "X-CSRF-Token": readCsrfToken()
      }
    })
      .then(async response => {
        if (!response.ok) {
          throw new Error("Refresh failed: " + response.status);
        }

        const body = await response.json();
        return body.access_token;
      })
      .finally(() => {
        refreshPromise = null;
      });
  }

  return refreshPromise;
}
~~~

`readCsrfToken()` is an application helper retrieving the anti-CSRF token by design. The example assumes the refresh cookie is HttpOnly and the browser sends same-origin cookies automatically.

New access tokens should be kept only in memory per application policy. Never pass refresh tokens through JavaScript.

### 12.2 Retry Requests Only Once

After an API returns 401 due to an expired access token, the client can refresh and retry the request once. If the request still fails, stop and handle the error. Never create an infinite refresh loop.

Do not refresh automatically on every 401 if the response indicates another credential error or a revoked session. Do not refresh just because of 403; 403 typically means authenticated yet lacking permissions.

For requests with body streams or non-idempotent operations, ensure the request can be safely replayed. Use idempotency keys for operations that create transactions or alter important state.

### 12.3 Multiple Tabs Refreshing Simultaneously

Single-flight only solves concurrency within one JavaScript context. Two tabs may share a single refresh cookie.

The Web Locks API can be used to serialize refreshes within the same origin if supported by the browser, or another coordination mechanism can be designed. `BroadcastChannel` can announce that the session was updated or logged out; never broadcast access tokens or refresh tokens over the channel.

The server must still handle races safely because tabs can be suspended, locks may be unsupported, or duplicate requests may arrive due to network retries.

### 12.4 Do Not Broadcast Tokens Across Tabs

Never send tokens via:

- `BroadcastChannel`.
- `localStorage` events.
- URL queries/fragments.
- `postMessage` to unverified windows.
- Analytics or error tracking.

If tabs need to know the session changed, send only credential-free signals such as `session-updated` or `signed-out`. Tabs receiving the signal call the appropriate API themselves to fetch state.

## 13. API Responses When a Token Expires

With Bearer tokens, APIs typically use HTTP 401 for requests lacking valid credentials. The `WWW-Authenticate` header can describe the error.

Example:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
Content-Type: application/json

{
  "error": "invalid_token"
}
~~~

### 13.1 401 and 403

| Status | Common Meaning | Client Action |
|---|---|---|
| 401 | Missing or invalid/expired credential | Inspect error type; refresh once if eligible |
| 403 | Authenticated but unauthorized | Show permission error; do not refresh infinitely |
| 429 | Rate limited | Respect Retry-After |
| 5xx | Server error | Retry per separate policy, do not treat as token expiry |

APIs may use specific statuses/bodies per contract. Clients should not assume every 401 means an expired access token.

### 13.2 Do Not Cache Token Responses

Token endpoints and refresh endpoints should return `Cache-Control: no-store`. Do not let service workers cache token responses or API responses containing credentials.

If using a service worker, configure the fetch handler to bypass caches for auth/token endpoints and never store responses containing tokens in Cache Storage.

## 14. Logout, Revocation, and Permission Changes

### 14.1 Logout on One Device

The server revokes the corresponding refresh token/session. Still-valid access tokens may remain accepted if the API has no revocation check, so short lifetimes bound the remaining window.

### 14.2 Logout on All Devices

All refresh token families or sessions belonging to the user can be revoked. If JWT access tokens are still verified statelessly, additional mechanisms such as session versions, `jti` denylists, or introspection are needed for immediate effect.

### 14.3 Password Change or Intrusion Detection

Events such as changing passwords, resetting MFA, detecting refresh token reuse, or account compromise may require revoking other sessions.

Policies must clearly define which tokens are revoked, when revocation takes effect, and how APIs detect it. Never just change a password and assume all old access tokens automatically become invalid.

### 14.4 Rotating Signing Keys

Key rotation is an important operational practice, yet is not a way to revoke individual tokens. If resource servers still trust the old public key, JWTs signed with that key can stay valid until `exp`.

When a key is compromised, an emergency procedure is needed to remove the key from the trust set, refresh JWKS/caches, revoke related sessions/refresh tokens, and monitor anomalous requests.

## 15. Common Implementation Mistakes

### 15.1 Decoding JWTs and Trusting exp Alone

Payloads can be tampered with if the signature is not verified. Use a standard JWT library and verify the entire token profile.

### 15.2 Not Requiring exp

A JWT can have a valid signature while missing expiration if the profile allows it. The access token contract should require `exp` and the server must reject tokens missing the claim.

### 15.3 Using the Browser Clock to Grant Access

Users can alter their clocks. The server must be the authority deciding expiration.

### 15.4 Overly Large Leeway

Large tolerances prolong token validity. Synchronize clocks instead of increasing leeway indefinitely.

### 15.5 Storing Refresh Tokens in localStorage

XSS can read and steal long-lived refresh tokens. Prefer a BFF or HttpOnly cookies with secure CSRF design.

### 15.6 Clearing Tokens Only Client-Side on Logout

JWTs may still be accepted by APIs. Revoke server-side refresh/sessions and understand the remaining validity window of access tokens.

### 15.7 Unrotated or Unconstrained Refresh Tokens

Stolen long-lived refresh tokens can be used to maintain access. Use rotation or sender-constrained tokens for public clients.

### 15.8 Concurrent Refresh Requests

Rotation can treat a reused refresh token as a sign of compromise. Use single-flight, tab coordination, and atomic server-side transactions.

### 15.9 Refreshing on Every 401/403 Error

Do not refresh when lacking permissions or on other credential errors. Classify responses per the API contract.

### 15.10 Expiring Cookies Without Server Revocation

Cookie expiry is not server-side revocation. Clear the cookie and revoke the session/token.

### 15.11 Missing Absolute Timeout

Continuous refreshing can extend a session forever. Keep the initial authentication timestamp and enforce an independent absolute lifetime.

### 15.12 Tokens Appearing in Logs

Do not log Authorization headers, refresh tokens, cookies, or token responses. Redact before sending telemetry.

## 16. Token Expiration Design Workflow

When designing a system:

1. Inventory credential types: access token, refresh token, session cookie, ID token.
2. Choose opaque or JWT based on verification and revocation needs.
3. Define lifetimes and required claims for each type.
4. Define session idle timeout and absolute timeout.
5. Choose refresh rotation or sender-constrained tokens for public clients.
6. Design reuse detection and token family revocation.
7. Define how logout, password changes, and account compromise revoke tokens.
8. Choose browser storage per threat model: BFF, HttpOnly cookie, or memory.
9. Protect cookies with Secure, HttpOnly, SameSite, and appropriate scope.
10. Protect refresh endpoints from CSRF.
11. Handle concurrent refreshes within tabs, across tabs, and on the server.
12. Define 401/403 responses and retry behavior.
13. Never cache or log token responses.
14. Test clock skew, expiration boundaries, refresh reuse, and logout.
15. Monitor refresh failure, reuse detection, and session expiry metrics without logging credentials.

## 17. Hands-On Exercises

Perform on an authorization server and lab API you control. Use dummy tokens; never include real tokens in logs or documentation.

### Exercise 1: Test JWT exp

Create a lab JWT with `iat`, `nbf`, and `exp`. Call the API before and after the expiration timestamp. Confirm the server accepts before `exp` and rejects at/after `exp`.

### Exercise 2: Test Missing or Invalid Claims

Create tokens missing `exp`, wrong `iss`, wrong `aud`, `nbf` in the future, and invalid signatures. Confirm the verifier rejects each case.

### Exercise 3: Simulate Clock Skew

Configure the verifier's test clock to drift by a few seconds. Compare behavior without leeway versus with small leeway. Confirm leeway does not extend tokens beyond policy.

### Exercise 4: Expired Access Token, Valid Refresh

Issue a short-lifetime access token and a valid refresh token. Confirm the client refreshes once, receives a new access token, and safely retries the original request.

### Exercise 5: Refresh Token Rotation

Use R1 to obtain R2. Attempt to reuse R1. Confirm the server detects reuse and applies the token family revocation policy.

### Exercise 6: Two Concurrent Refresh Requests

Send two refresh requests simultaneously from one tab or two tabs. Confirm the client coordinates requests and the server updates the token family atomically, without creating two active descendant tokens outside policy.

### Exercise 7: Cookies and CSRF

Verify cookies have Secure, HttpOnly, SameSite, and appropriate scope. Attempt a refresh from a cross-site request and confirm the anti-CSRF policy rejects it.

### Exercise 8: Logout and Revocation

Log out a session, attempt to refresh again, and call the API with the old access token. Record the difference between refresh revocation and a still-valid JWT access token.

### Exercise 9: Idle and Absolute Timeouts

Keep a session continuously active to verify the idle timeout is not extended by background polling outside policy. Confirm the absolute timeout still ends the session.

### Exercise 10: Multiple Tabs and UI State

Open two tabs in the same session. Refresh in one tab, log out in the other tab. Confirm the other tab receives session state signals without exchanging tokens via BroadcastChannel.

## 18. Token Expiration Review Checklist

- [ ] Each token type has a dedicated lifetime and purpose.
- [ ] Access tokens have expiration per token profile.
- [ ] JWT verifier checks signature and permitted algorithms.
- [ ] Issuer, audience, exp, nbf, iat, and token type are verified.
- [ ] JWTs are not trusted merely because the payload decodes.
- [ ] Clock skew is measured and leeway is small and bounded.
- [ ] Opaque tokens are introspected/looked up per design.
- [ ] Refresh tokens have appropriate absolute and inactivity policies.
- [ ] Public clients use refresh rotation or sender-constrained tokens.
- [ ] Refresh rotation updates the token family atomically.
- [ ] Reuse detection and token family handling are implemented.
- [ ] Access/refresh tokens do not appear in URLs or logs.
- [ ] Refresh tokens are not stored in Web Storage if avoidable.
- [ ] Cookies have Secure, HttpOnly, SameSite, and appropriate scope.
- [ ] Refresh/logout endpoints have CSRF protection.
- [ ] Cookie expiry is not confused with server revocation.
- [ ] Logout revokes sessions/refresh tokens server-side.
- [ ] It is understood that old access JWTs may stay valid until exp without revocation checks.
- [ ] Independent idle timeout and absolute timeout exist.
- [ ] Clients refresh only once for eligible expiration errors.
- [ ] No infinite refresh on 401/403.
- [ ] Concurrent refreshes are handled within tabs, across tabs, and server-side.
- [ ] Tokens are not broadcast over BroadcastChannel.
- [ ] Token endpoint responses use Cache-Control: no-store.
- [ ] Expiry boundaries, clock skew, reuse, logout, and multi-tab flows are tested.

## 19. Self-Check Questions

**1. Does access token expiration always force the user to log in again immediately?**

No. If the refresh token and session remain valid, the client can obtain a new access token without prompting the user to re-enter credentials.

**2. What is `exp` in a JWT?**

A NumericDate representing when the token expires. The token must not be accepted at or after that time, subject to small policy-defined leeway.

**3. Does `iat` automatically expire a token?**

No. `iat` is the issuance timestamp; the server can use it to bound token age per its own policy.

**4. What does `nbf` mean?**

The token must not be accepted before the `nbf` timestamp. After that time, all other checks must still pass.

**5. Why can't you just decode a JWT to check exp?**

Payloads are not protected by decoding. The server must verify signature, issuer, audience, and claims before trusting the contents.

**6. How is expiration checked for an opaque token?**

The server looks up state or calls an introspection endpoint; clients usually receive lifetime via `expires_in`.

**7. What does refresh token rotation help with?**

Each refresh issues a new token and invalidates the old one, helping detect when an old token is reused.

**8. Why are both idle timeout and absolute timeout needed?**

Idle timeout ends the session during inactivity; absolute timeout caps total session duration even if the user remains continuously active.

**9. Do HttpOnly cookies prevent CSRF?**

No. HttpOnly stops JavaScript from reading cookies, yet the browser still sends cookies automatically; SameSite and anti-CSRF controls are required.

**10. Does logout always invalidate JWT access tokens immediately?**

No. If the API only verifies signature and exp, old JWTs can remain valid until expiration. Revocation/introspection/denylists or session versions are needed for early enforcement.

## Key Takeaways

Token expiration limits how long credentials can be used, yet access tokens, refresh tokens, cookies, and server sessions have distinct lifecycles. Servers must verify expiration and signatures; refresh tokens need rotation or sender constraints; logout needs server-side revocation; browsers need appropriate storage and CSRF policies. Treat clock skew, concurrent refreshes, idle/absolute timeouts, and session-end UX as parts of the same design.

## References

- [RFC 7519: JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519.html)
- [RFC 9068: JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068.html)
- [RFC 6749: The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html)
- [RFC 6750: OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html)
- [RFC 7009: OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html)
- [RFC 7662: OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html)
- [RFC 9700: Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html)
- [RFC 9449: OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html)
- [MDN: Set-Cookie header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)
- [OWASP: Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP: OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html)
