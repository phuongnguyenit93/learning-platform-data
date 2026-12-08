# Logout Token

## 1. What Is Logout Token?

**Logout token** is the process of ending a login session and invalidating the authentication credentials used by the browser. In modern web applications, identity may be maintained by session cookies, access tokens, refresh tokens, or a combination of mechanisms. Therefore, logout must properly handle both browser-side state and server-managed authentication state.

Merely deleting an access token from JavaScript memory only stops the current application from using that token instance. If the refresh token remains valid, the client can obtain a new access token. If the server-side session has not been revoked, the old cookie/session identifier can still be used. Conversely, revoking the session on the server without clearing displayed data in the tab can leave private information visible on screen.

Secure logout must clearly define its scope: logging out of the current application, revoking a refresh-token family, ending the session at the Identity Provider (IdP), or logging out of all devices. These scopes are not synonymous and may require multiple steps.

This lesson focuses on the logout lifecycle of browser token security: stopping credential usage, revoking sessions/tokens on the server, clearing application-managed local data, handling multiple tabs and in-flight requests, integrating OAuth/OIDC logout, and verifying outcomes.

### Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish local cleanup, application logout, token revocation, and IdP logout.
2. Build appropriate logout sequences for SPAs and BFFs.
3. Revoke sessions and refresh tokens on the server.
4. Understand revocation limitations for JWT and opaque access tokens.
5. Clear tokens, caches, drafts, and account data per policy.
6. Handle refresh-token rotation, reuse detection, and in-flight requests.
7. Synchronize logout across multiple tabs and devices.
8. Implement OIDC RP-Initiated Logout when supported by the provider.
9. Protect logout endpoints from CSRF and replay.
10. Test logout, revocation, and session recovery in the browser.

## 2. Credential Types and States to Terminate

Before designing logout, identify which credentials the application uses.

| Component | Role | What to Do on Logout? |
| --- | --- | --- |
| Access token | Sent to Resource Server to access APIs | Stop using, delete local copies; revoke if supported and required by the system |
| Refresh token | Requests new access tokens | Revoke the token or entire token family; handle rotation/reuse |
| Session cookie | Sent by browser to app/BFF | Invalidate session server-side and expire cookie with exact scope |
| ID Token | Contains authentication info in OIDC | Do not use as an access token; may need `id_token_hint` for IdP logout |
| CSRF token | Protects cookie-based requests | Invalidate with session or rotate on new session |
| Local user state | Profile, role, permissions, and UI data in memory | Clear from state/cache so it is not shown to the next user |
| Offline data | Drafts, caches, and outbox | Clear, retain, or export per account policy; never send under another session |

### 2.1. Access Tokens and Refresh Tokens

Access tokens usually have a shorter lifetime than refresh tokens. When an access token expires, the client can use the refresh token to obtain a new token. If logout only clears the access token, the remaining refresh token can mint another access token.

Refresh tokens must therefore be managed on the server or authorization server per token family/grant. For browser public clients, refresh tokens must be sender-constrained or use rotation with reuse detection per OAuth security best practices; also restrict lifetime and scope per Authorization Server policy.

### 2.2. Session Cookies

In a BFF model, the browser holds an opaque cookie pointing to a server-side session. Access/refresh tokens are stored on the backend. Logout must invalidate the session record and expire the cookie. Sending an expired cookie without revoking the server-side session can allow a copied session identifier to keep working.

### 2.3. IdP Sessions and Application Sessions

Logging out of an application does not automatically log the user out of the IdP. For example, a user may log out of `app.example.com`, yet their login cookie at `login.example-idp.com` remains. Next time Login is selected, the IdP may authenticate them again automatically.

Conversely, logging out at the IdP does not guarantee every relying party application has cleared its local session unless the system implements appropriate front-channel/back-channel logout mechanisms. Describe the exact logout scope accurately in the UI and product documentation.

## 3. Threat Model and Logout Goals

Logout is typically triggered when a user clicks a button, a session expires, an administrator revokes permissions, or the system detects risk. Scenarios to consider:

- Shared devices or devices about to be handed over to someone else.
- Another browser tab still open and holding user state.
- A refresh request running during logout.
- An access token copied prior to logout.
- A refresh token stolen and still used by an attacker.
- A session cookie replayed after the client clears cookies.
- Service Worker/cache/offline database still retaining account data.
- User logs out of one tab while another tab continues displaying information.
- IdP session still exists after the application session ended.
- Network drops right when the client sends the logout request.

A solid logout design must achieve these goals:

1. The server stops accepting revoked session/refresh credentials per policy.
2. The client immediately stops sending old credentials once logout starts.
3. Late-arriving requests and responses do not restore authenticated state.
4. Private data is no longer displayed in logged-out tabs.
5. Other tabs receive the logout signal and clean up state.
6. Retries do not accidentally create new sessions or replay old refresh tokens.
7. The user is informed if the server has not yet confirmed revocation.
8. A "log out all devices" mechanism exists when business requirements demand it.

### 3.1. Logout Is Not Secure Erase

JavaScript can delete references and application-managed storage keys, yet cannot guarantee physical overwriting of every copy in browser memory, swap, filesystem, backups, or browser profiles. Deleting a token from `localStorage` is not proof the token was never copied.

The realistic objective is invalidating credentials on the server, stopping the application from using those credentials, and minimizing sensitive data left in the browser.

## 4. General Logout Sequence

A sequence applicable across many architectures:

1. Mark the application as logging out to block new authenticated actions.
2. Stop refresh timers and prevent new refresh requests from starting.
3. Abort pending requests where appropriate; mark late responses as stale.
4. Send a logout/revocation request with CSRF protection when using cookies.
5. Server revokes the session or refresh-token family per requested scope.
6. Server expires the session cookie with matching name, Path, Domain, and cookie attributes.
7. Client clears tokens, user state, private caches, IndexedDB/outbox, and UI data per policy.
8. Broadcast the logout signal to other tabs.
9. Navigate to a public/login page and display the resulting status.

Exact ordering depends on architecture. With a BFF, the server can invalidate the session and expire the cookie in the same response. With an SPA holding tokens, the client may need to call the revocation endpoint before deleting the final copy of the token; if the network fails, distinguish local logout from unconfirmed server revocation.

Do not delay local cleanup indefinitely just because the server is unreachable. Clear tokens from the application immediately when logout begins, record that server-side revocation is unconfirmed, and require re-login or attempt revocation per policy when connectivity returns. Never persist an extra copy of a refresh token solely to retry logout if doing so increases credential exposure risk.

## 5. Logout in an SPA

### 5.1. Tokens Stored in Memory

If an SPA keeps access tokens in memory, logout must clear state and all application-managed references. Stop refresh timers, close authenticated WebSockets, cancel subscriptions, and abort in-flight requests.

JavaScript cannot guarantee overwriting every copy of a token string in memory. Therefore, tokens should have short lifetimes, avoid logging, and not be copied across multiple places.

### 5.2. Tokens Stored in Web Storage

If a legacy architecture stores tokens in `localStorage` or `sessionStorage`, delete the specific known keys:

```js
function clearBrowserTokens() {
  const keys = [
    "access_token",
    "refresh_token",
    "id_token"
  ];

  for (const key of keys) {
    try {
      localStorage.removeItem(key);
      sessionStorage.removeItem(key);
    } catch {
      // Storage may be blocked; continue cleaning in-memory state.
    }
  }
}
```

This snippet illustrates local cleanup only. It does not revoke tokens at the Authorization Server. Do not call `localStorage.clear()` if the origin holds data belonging to other features or multiple apps sharing the origin; delete by application-owned namespaces/keys.

### 5.3. Stopping Requests and Refresh Loops

Already-sent requests may complete after the user logs out. Late responses must never overwrite logged-out state or update private data.

An AbortController management pattern:

```js
let authAbortController = new AbortController();
let logoutStarted = false;

function beginAuthenticatedRequest(url) {
  if (logoutStarted) {
    throw new Error("Session is ending.");
  }

  return fetch(url, {
    signal: authAbortController.signal,
    credentials: "same-origin"
  });
}

function stopAuthenticatedRequests() {
  logoutStarted = true;
  authAbortController.abort();
  authAbortController = new AbortController();
}
```

Real applications should use a shared controller or registry to abort active authenticated requests. After logout, do not reuse old controllers and do not automatically refresh tokens to recover aborted requests.

### 5.4. SPA Logout Pattern with Server Confirmation

The example below assumes the application has a same-origin `/session/logout` endpoint protected by a CSRF token. `readCsrfToken()` and `clearPrivateAppState()` are application-specific helpers:

```js
async function logoutSpa() {
  stopAuthenticatedRequests();

  let serverStatus = "unconfirmed";

  try {
    const response = await fetch("/session/logout", {
      method: "POST",
      credentials: "same-origin",
      cache: "no-store",
      headers: {
        "X-CSRF-Token": readCsrfToken()
      }
    });

    if (response.ok || response.status === 401) {
      serverStatus = "confirmed";
    } else {
      serverStatus = "failed";
    }
  } catch {
    serverStatus = "unreachable";
  } finally {
    clearPrivateAppState();
    clearBrowserTokens();
    notifyOtherTabs({ type: "logout" });
    window.location.replace("/logged-out");
  }

  return { serverStatus };
}
```

The application must decide clearly how to handle errors returned by the endpoint. `401` may mean the session has already expired, yet does not prove a refresh token at the Authorization Server was revoked if the system uses separate tokens. Do not display "Logged out of all devices" when only local cleanup succeeded.

## 6. Server-Side Session Logout for BFF

### 6.1. Invalidate Session Before Expiring Cookie

With a BFF, the session cookie is only a handle for the server to look up the session. The server must delete or mark the session record revoked before/simultaneously with expiring the cookie. Once the session is revoked, subsequent requests using the old cookie must be rejected.

Example response:

```http
HTTP/1.1 204 No Content
Set-Cookie: __Host-app-session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

The clearing cookie must match the name and scope of the created cookie. For `__Host-` cookies, `Secure`, `Path=/`, and no `Domain` are required. If the old cookie was created with a different Domain or Path, expiring a cookie in another scope will not delete the old one.

### 6.2. Express Example with Server-Side Sessions

```js
app.post("/session/logout", requireCsrf, async (req, res, next) => {
  try {
    await new Promise((resolve, reject) => {
      req.session.destroy(error => {
        if (error) reject(error);
        else resolve();
      });
    });

    res.clearCookie("__Host-app-session", {
      path: "/",
      secure: true,
      httpOnly: true,
      sameSite: "lax"
    });

    res.set("Cache-Control", "no-store");
    res.sendStatus(204);
  } catch (error) {
    next(error);
  }
});
```

Cookie names in session middleware must be configured to match. `requireCsrf` is the middleware protecting POST logout; never treat logout as harmless merely because it reduces privileges. Logout CSRF can disrupt users or steer them into logging into the wrong account.

If using a session store with asynchronous revocation, wait for that operation to finish before returning a success response. If the store fails, log the event server-side without logging raw session IDs/tokens, and do not report revocation as successful.

If the BFF also holds an Authorization Server refresh token, destroying the application session does not automatically revoke the grant at the IdP. The BFF must call the revocation endpoint per policy before/simultaneously with ending the session. If the IdP is temporarily unreachable, a pending revocation job can be recorded in a protected server-side job store with short retention and controlled retries; never send the refresh token back to the browser to wait for retry.

### 6.3. Cookie Clearing Must Match Attributes

Attributes affecting cookie identity/scope include name, Domain, and Path. `Secure`, `HttpOnly`, and `SameSite` should be repeated consistently when clearing to avoid discrepancies across frameworks/browsers. `HttpOnly` cookies cannot be deleted via `document.cookie`; the server must return an expiring `Set-Cookie`.

## 7. Revoking Access Tokens and Refresh Tokens

### 7.1. Local Deletion Differs from Token Revocation

Deleting tokens in the browser only stops the application from keeping that token copy. If the token was copied, an attacker can still use it until it expires or the server rejects it. Therefore, high-security logout must revoke refresh tokens/grants or sessions at the issuing authority.

### 7.2. Refresh Token Revocation

Refresh tokens are typically long-lived credentials capable of minting new access tokens. Upon logout, the Authorization Server should revoke the current refresh token and optionally revoke the entire token family/grant depending on policy.

If refresh token rotation is enabled, each refresh issues a new token and invalidates the old one. Logout must revoke the current token/family so no refresh path remains. If an old token is reused, the server must apply reuse detection and revoke the family per policy.

### 7.3. JWT Access Tokens

JWT access tokens are typically verified offline by Resource Servers using signatures and claims. Revoking a refresh token does not automatically invalidate already-issued JWT access tokens immediately. They may still be accepted until `exp`, unless the system adds mechanisms such as:

- Short access token lifetimes.
- Denylist/jti revocation checks.
- Token introspection or session/grant state checks.
- User/session version checked by the Resource Server.
- Sender-constrained tokens and corresponding revocation policies.

Choose trade-offs per requirements. Short-lived JWTs narrow the usability window of stolen tokens, yet do not provide immediate revocation.

### 7.4. Opaque Access Tokens

Opaque tokens typically require the Resource Server to call introspection or look up server-side state. The Authorization Server can mark the token inactive upon revocation. Immediacy depends on introspection caching and how the Resource Server validates tokens.

### 7.5. OAuth Token Revocation Endpoint

RFC 7009 defines the revocation endpoint. The client sends the token and an optional type hint:

```http
POST /revoke HTTP/1.1
Host: login.example-idp.com
Content-Type: application/x-www-form-urlencoded

token=REFRESH_TOKEN&
token_type_hint=refresh_token&
client_id=browser-app
```

Endpoint names, client authentication requirements, and CORS depend on the Authorization Server. For public SPA clients, call the revocation endpoint directly only if the provider properly supports public clients/CORS. With a BFF, the backend can call the endpoint using an appropriate client authentication mechanism.

Success responses typically do not reveal whether the token existed or was already revoked, avoiding creating a token-probing oracle. Clients should handle responses per RFC/provider contract and never log transmitted tokens.

### 7.6. Revocation Is Not IdP Logout

Revoking a refresh token or grant does not necessarily clear the user's login cookie at the IdP. The user may be automatically re-authenticated by the IdP next time. If ending the IdP browser session is desired, a separate OIDC logout flow supported by the provider is required.

## 8. Protecting Revocation Requests

Revocation requests contain credentials and must be protected like token exchanges:

- Use HTTPS.
- Send tokens in the POST body, never in URL queries.
- Never log bodies or headers containing tokens.
- Never expose tokens to analytics/telemetry.
- Use client authentication per client type and provider.
- For cookie-based browser requests, apply CSRF defenses.
- Never send tokens to endpoints controlled by user input.
- Only use endpoints belonging to the configured issuer/verified metadata.

If a revoke request fails due to network errors, the client cannot assert the token was revoked. Local state can be cleared immediately while reporting that server-side revocation is unconfirmed; with a BFF, the server can retry using server-held credentials per policy. Never save an extra copy of the refresh token in local storage for retry purposes.

### 8.1. Example Calling the Revocation Endpoint from a Public SPA Client

Use this pattern only when the Authorization Server supports public clients and CORS for the revocation endpoint. Endpoints must come from verified issuer configuration/metadata, never from user-supplied URLs:

```js
async function revokeRefreshToken(revocationEndpoint, refreshToken) {
  const body = new URLSearchParams({
    token: refreshToken,
    token_type_hint: "refresh_token",
    client_id: "browser-app"
  });

  const response = await fetch(revocationEndpoint, {
    method: "POST",
    mode: "cors",
    credentials: "omit",
    cache: "no-store",
    headers: {
      "Content-Type": "application/x-www-form-urlencoded"
    },
    body
  });

  if (!response.ok) {
    throw new Error("Authorization Server did not confirm revocation.");
  }
}
```

Call the function while the refresh token is still in memory, then clear tokens and auth state in the `finally` block. Never put tokens in URLs or logs. Public clients do not send client secrets; if the provider requires another mechanism, use a supported BFF/SDK rather than embedding secrets in the browser.

## 9. OIDC Logout and Ending the Session at the IdP

### 9.1. RP-Initiated Logout

OpenID Connect RP-Initiated Logout allows the Relying Party (application) to navigate the browser to the OpenID Provider's (OP) logout endpoint to request ending the session at the OP. Discovery metadata may advertise `end_session_endpoint`; not all providers support it identically.

A request may contain:

- `id_token_hint`: most recent ID Token of the session to log out, if required or recommended by the provider.
- `post_logout_redirect_uri`: URI returning to the application after the OP handles logout; must be registered/allowlisted per provider.
- `state`: random value linking the returning response to the logout transaction.
- `client_id`: may be required when `id_token_hint` is omitted, depending on provider/spec.

Never send access tokens or refresh tokens in logout URLs. `id_token_hint` is a JWT that may contain identifying claims; avoid logging the URL and do not share it via analytics/referrer. If the provider supports `id_token_hint` via browser redirect, follow the exact contract and limit storage duration.

### 9.1.1. Creating a Logout Request

The example below assumes the endpoint and post-logout callback are configured from trusted settings. The state value is stored temporarily for callback verification:

```js
function createLogoutState() {
  const bytes = crypto.getRandomValues(new Uint8Array(32));
  return Array.from(bytes, byte => byte.toString(16).padStart(2, "0")).join("");
}

function beginProviderLogout({
  endSessionEndpoint,
  idTokenHint,
  postLogoutRedirectUri
}) {
  const state = createLogoutState();
  sessionStorage.setItem("oidc.logout.state", state);

  const logoutUrl = new URL(endSessionEndpoint);
  logoutUrl.searchParams.set("post_logout_redirect_uri", postLogoutRedirectUri);
  logoutUrl.searchParams.set("state", state);

  if (idTokenHint) {
    logoutUrl.searchParams.set("id_token_hint", idTokenHint);
  }

  window.location.assign(logoutUrl);
}

function validateProviderLogoutCallback(returnedState) {
  const expected = sessionStorage.getItem("oidc.logout.state");
  sessionStorage.removeItem("oidc.logout.state");

  if (!expected || !returnedState || returnedState !== expected) {
    throw new Error("OIDC logout response does not match transaction.");
  }
}
```

If the provider does not return state or uses another response mechanism, handle it per the profile/provider contract and do not assume the callback proves logout succeeded. Verify `endSessionEndpoint` belongs to the configured issuer; never allow open redirects via `postLogoutRedirectUri`. Because the ID Token hint can appear in the URL, do not write full URLs to access logs, analytics, or error reports.

### 9.2. RP-Initiated Logout Flow

```mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant RP as App / BFF
    participant OP as OpenID Provider
    U->>B: Select Logout
    B->>RP: POST /session/logout (CSRF protected)
    RP->>RP: Revoke local session
    RP-->>B: Clear app cookie + logout transaction
    B->>OP: Top-level redirect end_session_endpoint
    OP->>OP: End OP session per policy
    OP-->>B: Redirect post_logout_redirect_uri?state=...
    B->>RP: Open logged-out callback
    RP->>RP: Verify transaction state
    RP-->>B: Display logged-out status
```

Local application sessions should be revoked independently so the user is logged out of the application even if the OP is unreachable. RP-Initiated Logout is an additional step to end the IdP session; never make redirecting to the OP the sole condition for local logout.

### 9.3. Registering Post-Logout Redirect URIs

Allow only registered URIs. Never accept an arbitrary `post_logout_redirect_uri` from query strings or forms. Upon return, verify logout transaction `state` if returned by the provider. Do not treat the browser returning to the callback as definitive proof that the OP cleared every session on every device.

If the provider does not support post-logout redirects or does not return state, use appropriate UX per provider documentation; do not infer success from HTTP navigation alone.

### 9.4. Front-Channel and Back-Channel Logout

| Mechanism | How It Works | Limitations |
| --- | --- | --- |
| RP-Initiated Logout | RP navigates browser to OP logout endpoint | Depends on endpoint and provider behavior |
| Front-channel logout | OP navigates/embeds browser to RP's logout URL | May rely on iframes and third-party cookies; browser privacy may restrict |
| Back-channel logout | OP sends Logout Token directly to RP's server-side endpoint | Requires server endpoint, token verification, and session mapping |

Front-channel logout runs through the browser and can be affected by cookie partitioning, iframe restrictions, or inactive tabs. Back-channel logout is server-to-server and does not rely on open browsers, yet the RP must verify the Logout Token and find the exact session to revoke.

### 9.5. Verifying Back-Channel Logout Tokens

When receiving a logout token, the RP must use a trusted OIDC library to verify the signature and claims per OIDC Back-Channel Logout:

- `iss` matches the configured OP.
- `aud` contains the RP's client ID.
- Valid `iat` and `jti` handled for replay protection.
- `events` claim contains the back-channel logout event URI.
- `sid` or `sub` is present to identify the session/user per rules.
- `nonce` is rejected in a Logout Token per specification.
- Token has a JWT type matching the logout token profile.

Do not just decode the JWT and delete all sessions. If `sid` is present, revoke the matching session; if only `sub` is present, apply policy to log out all sessions for that subject at the RP. Handle `jti` idempotently so retried logout events do not cause errors or unintended side effects.

## 10. Synchronizing Logout Across Multiple Tabs

A user may have multiple tabs open in the same origin. If only the current tab clears state, other tabs may still display the user's name, profile, or private data and continue sending requests.

### 10.1. BroadcastChannel

BroadcastChannel can notify same-origin tabs:

```js
const authChannel = new BroadcastChannel("app-auth-events");

function notifyOtherTabs(message) {
  authChannel.postMessage(message);
}

authChannel.addEventListener("message", event => {
  if (event.data?.type === "logout") {
    stopAuthenticatedRequests();
    clearPrivateAppState();
    clearBrowserTokens();
    window.location.replace("/login");
  }
});
```

Send only event types and minimal metadata. Never send access tokens, refresh tokens, ID Tokens, session IDs, or personal data over the channel. BroadcastChannel does not replace server revocation; other tabs must still have requests rejected if sent before receiving the event.

### 10.2. Storage Event Fallback

If not using BroadcastChannel, the application can write a non-sensitive marker to local storage so other tabs receive a `storage` event:

```js
function broadcastLogoutFallback() {
  try {
    localStorage.setItem("app:auth-event", String(Date.now()));
  } catch {
    // Without storage, each tab must still handle server session expiry.
  }
}

window.addEventListener("storage", event => {
  if (event.key === "app:auth-event" && event.newValue) {
    stopAuthenticatedRequests();
    clearPrivateAppState();
    clearBrowserTokens();
    window.location.replace("/login");
  }
});
```

The `storage` event does not fire in the tab performing the write; the current tab must clean up itself. Never treat event markers as authentication sources; markers can be deleted or altered.

### 10.3. Checking Session When a Tab Returns to Foreground

Tabs can be suspended or asleep for long periods and miss events. On `visibilitychange`, `pageshow`, or restoration from back-forward cache, the application can verify session status with the server before re-rendering private data. Do not rely on client timers as the sole source of truth for session validity.

## 11. Race Conditions Between Logout, Refresh, and API Requests

### 11.1. In-Flight Refresh Requests

A common race:

1. Tab starts refreshing a token.
2. User clicks Logout.
3. Client deletes local access token and refresh token.
4. Late refresh response arrives containing new tokens.
5. Refresh code writes the new tokens back into storage.

The result is the user logged out yet the application still holds fresh credentials. Use a logout/epoch state to discard late responses, and ensure the refresh endpoint has revoked the token family per policy.

### 11.2. Using a Generation Counter

On every auth lifecycle change, increment a generation counter. Requests started under an old generation are not permitted to update state after logout:

```js
let authGeneration = 0;
let authState = "authenticated";

function beginLogoutState() {
  authState = "logging-out";
  authGeneration += 1;
}

async function refreshSession() {
  const generationAtStart = authGeneration;
  const result = await requestNewTokens();

  if (
    authState !== "authenticated" ||
    generationAtStart !== authGeneration
  ) {
    // Response arrived after auth lifecycle changed.
    return null;
  }

  applyTokenResult(result);
  return result;
}
```

`requestNewTokens()` and `applyTokenResult()` are application helpers. The generation counter is a client-side guard; the server must still rotate/revoke tokens properly because an attacker can call the token endpoint outside the application.

### 11.3. Server Must Handle Concurrent Refresh/Logout

Client-side guards do not solve races between two requests that have already reached the server. The Authorization Server/BFF must update refresh-token families or sessions using appropriate atomic/transactional operations:

- Old refresh tokens can only be used per rotation policy.
- Logout revokes the family/session consistently.
- If refresh and logout race, the final outcome must follow defined server rules.
- Never issue new tokens from a revoked refresh family.
- Reuse detection must handle old tokens resent after rotation.

### 11.4. Late-Arriving API Responses

Even when aborting a request, the server may have already processed it before receiving the disconnect. Late responses must not render or write into caches after logout. Every data loader must check auth generation/session state before updating the UI; the server must still reject subsequent requests using revoked credentials.

### 11.5. Logout Endpoints Should Be Idempotent

Users may double-click, browsers may retry, or another tab may send a concurrent logout. The logout endpoint should be safe when called multiple times: an already-terminated session still returns an appropriate status, cookies are still expired, and revocation produces no dangerous side effects. Never use GET for state-changing logout; use POST or an appropriate method with CSRF protection.

## 12. Logout All Devices and Session Management

### 12.1. Logging Out the Current Device

Logging out the current device typically revokes the active session or refresh-token family associated with that device. Other sessions for the same user can remain active.

### 12.2. Logout All Devices

A "Log out from all devices" feature requires server-side operations per user/account:

- Authenticate the current user; may require re-authentication or step-up MFA.
- Revoke all server-side sessions belonging to the user.
- Revoke refresh tokens/grants/token families per policy.
- Increment session/token version if used by the system.
- Notify active devices via push/back-channel or let subsequent requests discover the invalid session.
- Log an audit event without raw tokens/session IDs.
- Handle races with in-flight refresh and API requests.

All JWT access tokens cannot be guaranteed to be rejected immediately if the Resource Server verifies tokens completely offline. If logout all devices must take effect rapidly, introspection/revocation lookups, session version checks, or sufficiently short access token lifetimes with appropriate mechanisms are required.

### 12.3. Device and Session Lists

A session management page can display estimated device names, last active timestamps, and locations as needed. Avoid excessive fingerprinting or treating User-Agent as verified identity. When revoking a session from the list, the server must verify the session belongs to the current user and never allow a user to revoke another account's session.

## 13. Offline Data, Service Workers, and Browser Cleanup

Logout can occur while the browser is offline. In that case, local cleanup must still run, yet server revocation remains unconfirmed. The UI should reflect this state and must not automatically restore credentials.

### 13.1. Cache Storage

If Cache Storage holds private data, namespace caches by account and delete only the cache belonging to that account. Do not blindly wipe all Cache Storage, as that can remove app shells or unrelated public assets.

### 13.2. IndexedDB and Outbox

An outbox may hold mutations not yet confirmed by the server. Upon logout/account switch:

- Never send an old account's queue using a new account's cookies/tokens.
- Mark the queue paused or clear it per retention policy.
- If keeping drafts, partition by account and require re-authenticating the exact principal before resuming.
- Never keep refresh tokens or session secrets in the outbox.
- Inform users which drafts will be deleted if they choose to clear local data.

### 13.3. Service Workers

Service Workers have no automatic "logout state." If a worker holds user-specific data, send a message or use shared storage to tell the worker to stop syncing and delete the matching cache namespace. The worker must verify the current session before sending mutations and not rely on long-lived global variables.

### 13.4. Browser Back-Forward Cache

After logout, users can press Back and see a page snapshot from the back-forward cache. When a page is restored via `pageshow`, check session/auth state before displaying sensitive data. The server should return appropriate cache policies for private responses, such as `Cache-Control: no-store`, and the application must clear state before navigating away from authenticated pages.

## 14. Practice: Verifying Logout in the Browser

Use test accounts and local/staging environments. Never record real tokens or cookies in screenshots, console output, tickets, or shared documents.

### 14.1. Pre-Logout Inspection

Open DevTools:

- Application → Cookies: identify session cookies, `HttpOnly`, `Secure`, `SameSite`, Path, and expiry attributes.
- Application → Local Storage/Session Storage: check whether the app stores tokens or account data.
- Application → IndexedDB/Cache Storage: look for drafts, outboxes, and private responses.
- Network: identify refresh, logout, and revocation endpoints.
- Application → Service Workers: check whether a worker syncs/caches account data.

Do not copy cookie/token values. Record only key names, attributes, and necessary state.

### 14.2. Performing Logout

1. Log in with a test account.
2. Open the same application in two tabs.
3. Create an offline draft if supported by the application.
4. Open Network and enable Preserve log.
5. Log out in the first tab.
6. Inspect the POST logout, response status, and expiring `Set-Cookie`.
7. Verify the second tab receives the logout signal or is rejected by the server when calling APIs.
8. Press Back and verify private data does not reappear.
9. Verify the refresh token/session can no longer be used.
10. If IdP logout exists, observe the redirect to `end_session_endpoint` and callback state.

### 14.3. Testing Network Failures

In the test environment, block the network right during logout:

- The client must clear local auth state per policy.
- The UI must not claim the server revoked state if confirmation is missing.
- The old session must be rejected on subsequent server requests if revocation completed.
- Provide a way to log back in and handle old credentials per policy.
- Do not replay offline mutations under a different account.

### 14.4. Testing Token Revocation

If the provider has a revocation/introspection endpoint:

- Revoke a test refresh token.
- Try using the old refresh token; the server must reject it.
- Verify refresh-token reuse detection if rotation is enabled.
- Check whether JWT access tokens remain valid until `exp` or are rejected via revocation lookup.
- Never paste real tokens into jwt.io, online decoders, or third-party tools.

## 15. Logout Token Test Matrix

| ID | Scenario | Expected Result |
| --- | --- | --- |
| LOGOUT-01 | Logout SPA using memory tokens | Auth state and all app-managed references are cleared |
| LOGOUT-02 | Logout SPA using Web Storage | Only the application's keys/namespaces are deleted |
| LOGOUT-03 | Logout BFF | Server-side session is revoked and cookie is expired |
| LOGOUT-04 | Reuse old session cookie | Server rejects the request |
| LOGOUT-05 | Reuse revoked refresh token | Token endpoint rejects |
| LOGOUT-06 | Delete only local access token | Verify refresh token cannot mint new tokens after logout policy |
| LOGOUT-07 | Issued JWT access token | Remaining validity matches revocation design/expiry |
| LOGOUT-08 | Revoked opaque access token | Introspection/resource server sees inactive status per policy |
| LOGOUT-09 | Refresh response arrives after logout | Client discards old response, writes no new tokens |
| LOGOUT-10 | Concurrent refresh and logout | Server handles token family/session consistently |
| LOGOUT-11 | Double-click logout | Endpoint is idempotent, creates no errors or new sessions |
| LOGOUT-12 | Cross-origin CSRF logout request | Request rejected per CSRF policy |
| LOGOUT-13 | Two tabs logged in | Remaining tab receives signal and clears private state |
| LOGOUT-14 | Sleeping tab misses BroadcastChannel | Session verified on foreground/restore |
| LOGOUT-15 | Back-forward cache after logout | Page displays no stale private data |
| LOGOUT-16 | Offline logout | Local cleanup runs; server revocation shown as unconfirmed |
| LOGOUT-17 | Logout with pending outbox | Queue paused/cleared per account policy, never sent under another user |
| LOGOUT-18 | Service Worker retains private cache | User's cache namespace is cleaned |
| LOGOUT-19 | RP-Initiated Logout supported | Browser navigates to end_session_endpoint and validates callback state |
| LOGOUT-20 | IdP logout unsupported | Local app logout completes and UX accurately describes scope |
| LOGOUT-21 | Valid Back-channel Logout Token | RP verifies token and revokes matching session |
| LOGOUT-22 | Back-channel Logout Token replay | jti/event handling prevents replay and behaves idempotently |
| LOGOUT-23 | Logout all devices | Sessions/grants belonging to the user are revoked per policy |
| LOGOUT-24 | Logout another user's session | Server rejects as not belonging to current principal |
| LOGOUT-25 | Revocation endpoint network error | Does not report revocation succeeded; local state still cleaned per policy |
| LOGOUT-26 | Logs/telemetry during logout | Contains no access tokens, refresh tokens, cookies, or codes |
| LOGOUT-27 | Cookie cleared with wrong Path/Domain | Test catches old cookie still persisting |
| LOGOUT-28 | API response arrives after logout | UI does not render or cache private data |
| LOGOUT-29 | User logs back in after logout | New session created/rotated; old credentials not reused |
| LOGOUT-30 | Logout after session timeout | Endpoint behaves idempotently and cookies are expired |

## 16. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| Clearing the access token means complete logout | Refresh tokens/server sessions may still be valid |
| Deleting cookies in the browser revokes the session | The server must invalidate the session identifier |
| Revoking a refresh token invalidates JWT access tokens immediately | JWTs can stay valid until exp without revocation lookup |
| Logging out of the app means logging out of the IdP | Application sessions and IdP sessions are two different scopes |
| Clearing localStorage is secure erase | Does not guarantee physical copies or stolen tokens disappear |
| GET logout is safe because it does not edit data | CSRF can force users to log out; use POST and CSRF defenses |
| Logging out in the current tab automatically notifies other tabs | Must broadcast signals and check session on restore |
| Aborting a request guarantees the server did not process it | The server may have processed it before receiving disconnect |
| Clearing Cache Storage is enough | Must handle IndexedDB, outbox, memory, cookies, and server sessions |
| SameSite replaces all CSRF defenses | Still evaluate CSRF by endpoint and architecture |
| Front-channel logout always works | Iframes/third-party cookies can be restricted by browsers |
| Logout all devices only needs clearing tokens on current device | The server must revoke all sessions/grants belonging to the user |
| Local cleanup success means the server revoked | Must have confirmation from the server/authorization server |
| Tokens can be logged to debug logout | Tokens/cookies must be redacted from logs and telemetry |

## 17. Secure Logout Implementation Checklist

- [ ] Define logout scope: tab, browser session, device, application, or IdP.
- [ ] Block new authenticated actions immediately when logout starts.
- [ ] Stop refresh timers and abort requests appropriately.
- [ ] Prevent late responses from restoring auth state.
- [ ] Use POST and CSRF defenses for cookie-based logout.
- [ ] Revoke server-side sessions before/simultaneously with expiring cookies.
- [ ] Clear cookies with exact name, Path, Domain, and attributes.
- [ ] Revoke refresh tokens/token families/grants per policy.
- [ ] Understand the remaining validity window of JWT access tokens.
- [ ] Never place tokens in URLs or log revocation requests.
- [ ] Clear local tokens and user state by owned keys/namespaces.
- [ ] Clean caches, IndexedDB, outboxes, and Service Worker data per account policy.
- [ ] Sync logout across tabs without passing credentials in messages.
- [ ] Check session when tabs restore from background/BFCache.
- [ ] Handle refresh/logout races and idempotent retries server-side.
- [ ] Enable OIDC RP-Initiated/Front-channel/Back-channel Logout only when supported and verified by the provider.
- [ ] Verify issuer, audience, event, sid/sub, and replay for Back-Channel Logout Tokens.
- [ ] Distinguish current-device logout from logout all devices.
- [ ] Clearly display unconfirmed server revocation status when offline.
- [ ] Test logout, revocation, replay, multiple tabs, and re-login using test accounts.

### Key Takeaways

**Secure logout must ensure old credentials are no longer used by the application and are rejected by the server according to the chosen revocation scope.** Local cleanup deletes tokens from state/storage and private data in the browser; server-side logout invalidates sessions and refresh-token families; OIDC logout can additionally end the session at the IdP. Revoking a refresh token does not necessarily invalidate already-issued JWT access tokens immediately. Handle late requests/refreshes, multiple tabs, offline outboxes, and cookie scopes; protect logout endpoints from CSRF; and report honestly when the server has not yet confirmed revocation.
