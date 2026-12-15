# Deleting Tokens on the Client Side

## Learning objectives

In the **Logout** chapter of the **Token Security Fundamentals** module, **deleting tokens on the client side** refers to removing the copies of credentials held by the application when the user logs out, disconnects an account, or when a session expires. These credentials may be an **access token**, **refresh token**, **ID token**, session cookie, or data residing in memory, browser storage, a service worker, mobile secure storage, or a **Backend for Frontend (BFF)** token store.

Something to understand immediately: **deleting a token copy from a device does not mean the token has been invalidated at the Authorization Server (AS) or Resource Server (RS)**. If an attacker has already copied a valid bearer token, calling `localStorage.removeItem()` only leaves the current application without the token; the external copy can still be used. Conversely, a successful **token revocation** request at the AS does not guarantee that the browser has cleared the token from memory, other tabs, or caches.

After this lesson, you will be able to:

1. Build an **inventory of tokens and storage locations** to decide what must be deleted on logout.
2. Distinguish **local token deletion**, **server session invalidation**, **OAuth token revocation (RFC 7009)**, **OIDC logout**, and **access-token expiration**.
3. Handle tokens in **SPAs/browsers**: memory, `sessionStorage`, `localStorage`, IndexedDB, service workers, caches, and multiple tabs.
4. Explain why `HttpOnly` cookies must be **expired by the server with matching attributes** and the server session must be destroyed; JavaScript cannot/must not delete such cookies directly.
5. Design logout for **BFF, web backends, native/mobile, desktop, and offline devices**, including refresh token rotation and network failures.
6. Prevent **silent reauthentication, races with refresh requests, stale callbacks, in-flight requests**, as well as logout CSRF/XSS bugs.
7. Write HTTP/Java/Spring Security/JavaScript examples, perform post-logout testing, and accurately state JWT/opaque token revocation limits.

## 1. Where does "token deletion" happen?

First, distinguish **where copies are stored** from **where validity is decided**:

~~~mermaid
flowchart LR
    U["User chooses Logout"] --> C["Client deletes local token/session references"]
    U --> B["BFF/backend invalidates session and clears token store"]
    B --> A["AS revokes refresh/access token or grant per policy"]
    C --> A
    A --> S["AS token/grant state changes"]
    S --> R["RS learns state via introspection/denylist/cache invalidation if present"]
    C --> X["UI transitions to Logged out"]
    B --> X
~~~

The path from Client to AS is only possible when the Client is allowed to call the **revocation endpoint** and still holds the credential to revoke. Not every application has a BFF, and not every AS supports revoking individual access tokens.

| Activity | Who performs it? | What it directly guarantees | What it does **not** automatically guarantee |
|---|---|---|---|
| **Local token deletion** | SPA/mobile/backend token store. | Copies in the store are removed and unavailable to normal usage paths. | Copies held by an attacker, other tabs, backups, or logs are gone. |
| **Local session invalidation** | BFF/web server/browser cookie handling. | The Session ID is no longer recognized by the backend per invalidated state. | OAuth refresh tokens at the AS have been revoked. |
| **Token revocation** | Client calling AS RFC 7009, or AS revoking per user/admin authority. | AS handles invalidating the token/grant per policy. | JWTs in RS caches/offline are immediately rejected. |
| **OP/SSO logout** | OP and RP per OIDC profile. | Login sessions at the involved OP/RPs are handled per protocol. | All OAuth grants and tokens are revoked. |
| **Natural token expiration** | AS issues TTL, RS verifies `exp`. | After expiry, the token is invalid under time checks. | Stolen tokens cannot be used before expiry. |

**Conclusion:** Complete logout can be **a multi-system sequence of operations**. This lesson centers on **client-side token deletion**, while clearly explaining the external operations that must coordinate with it.

## 2. Distinguishing token types before deleting

| Credential | Where is it typically used? | Can it appear in the Client? | What to consider on logout? |
|---|---|---|---|
| **Access token** | Client → Resource Server via `Authorization: Bearer` or sender-constrained mechanism. | Yes, or only in BFF. | Delete copy, cancel API tasks; if immediate blocking is needed, design revocation/RS enforcement. |
| **Refresh token** | Client → AS token endpoint to request new tokens. | Yes in native/SPA depending on model, or BFF only. | Prioritize protecting and revoking/rotating per grant; delete from the right store. |
| **OIDC ID token** | Relying Party/Client verifying user authentication result. | May be temporarily stored per profile. | Do not use as an access token; may be needed as `id_token_hint` for RP-Initiated Logout, but should not be kept long solely for convenience. |
| **Authorization code** | Client exchanges at token endpoint. | Briefly exists during callback/transaction. | Cancel pending transactions; codes need short TTL and one-time exchange anyway. |
| **PKCE `code_verifier`** | Client sends to token endpoint when exchanging authorization code. | Typically in transaction/session store. | Delete pending login transactions/verifiers to prevent stale callbacks from re-logging in. |
| **Session cookie** | Browser → BFF/web server. | Browser holds cookie; `HttpOnly` prevents JS reading. | Server invalidates session; sends expired cookie with exact name/Path/Domain. |
| **CSRF token/nonce/state** | Binds security requests or transactions. | May reside in client/session. | Clear or rotate with the session; prevent reuse of old values. |
| **DPoP private key/mTLS key** | Proves sender per profile. | Key may reside in keystore or workload. | Do not always delete key globally: evaluate binding, owner, scope, and key lifecycle. |

**A client secret** is the credential of a **confidential Client**, not a user's session token. A single user logout **must not delete/rotate a client secret shared by the entire service**. Rotate/revoke client credentials only when the secret is exposed, the service is compromised, or operational policy requires it.

### Running example context

~~~text
Browser:               https://shop.example.test
BFF:                   Shop Backend for Frontend
Authorization Server:  https://auth.example.test
Resource Server:       Orders API, aud=orders-api
User:                  user-123, tenant-a
Scope:                 orders:read

Browser holds:
  __Host-shop_session=<RANDOM_SESSION_REFERENCE>

BFF holds:
  access token A + refresh token R for user-123

User clicks Logout:
  Invalidate session at BFF, clear token store, send Set-Cookie expire;
  request AS to revoke R per policy and handle errors;
  API must still authorize every request.
~~~

## 3. Threat model of the deletion operation

### Places where tokens may still exist

~~~text
Running application:
  JavaScript memory / component state / closures
  localStorage, sessionStorage, IndexedDB
  Service Worker memory or storage it controls
  request queues, in-flight fetches, HTTP client interceptors
  cookies / web session
  native secure storage, memory, process snapshots
  backend token database/cache

External copies:
  browser extensions, malware, XSS
  access logs, traces, crash dumps, backups
  token copies already exfiltrated by an attacker
  proxies or other services caching credentials against policy
~~~

A `clearTokens()` method can clean **the stores controlled by the application**. It **cannot guarantee secure erasure on hardware, backups, freed memory, or compromised environments**.

### Three post-logout levels

1. **Not reused in the current UI:** the application has cleared references, purged sensitive caches, and stopped sending requests with old credentials.
2. **Not reused through the Client session itself:** local/backend session is invalid, refresh is blocked, or revocation succeeded by design.
3. **Unusable from any copy at the RS:** requires revocation propagation/sender-binding/denylist/appropriate TTL; this **cannot be proven merely by clearing local storage**.

When reporting status to users and audits, state clearly **which level was actually verified**.

## 4. Browser SPA: tokens can reside in multiple stores

### Comparing common storage locations

| Storage location | What happens on reload/tab close | Main risk | How to delete? |
|---|---|---|---|
| **JavaScript memory** | Lost when context is truly destroyed; may persist in unclosed tabs. | XSS can use the token or call APIs during the session. | Clear references, state, interceptors, request queues; reload if needed. |
| **`sessionStorage`** | Usually scoped per tab/top-level browsing context; tab restore/duplicate behavior differs. | Same-origin scripts can read; data may persist in other tabs. | `removeItem`/`clear` exact keys in **each tab**. |
| **`localStorage`** | Persists across restarts under normal conditions and shared across same-origin tabs. | XSS, extensions, overly long persistence. | `removeItem` exact keys; synchronize state across tabs. |
| **IndexedDB** | Persistent storage per origin/partition. | Tokens may sit in an object store/cache the UI forgets to clear. | Delete exact records/stores/databases; await transaction completion. |
| **Service Worker** | Independent lifecycle from pages; can use Cache API/IndexedDB. | Tokens and sensitive responses persist outside component state. | Send authenticated purge message, delete service worker stores, and consider unregistering when needed. |
| **Cache API / HTTP cache** | May keep copies of responses/data. | Order details still appear after logout, even when tokens are gone. | `no-store` cache policy and purge session-scoped data. |
| **Non-HttpOnly cookie** | Browser sends per domain/path/attrs. | Same-origin scripts can read; cookie accompanies requests. | `document.cookie` only affects cookies JS is permitted to access. |
| **HttpOnly cookie** | Browser sends automatically within scope; JS cannot access value. | CSRF/session hijack if server still accepts the cookie. | **Server Set-Cookie expire** and **server session invalidation**. |

### Why memory usually reduces persistent storage?

Keeping access tokens **in memory only** can reduce the risk of tokens being extracted from persistent storage after the page closes. However, memory is **not an absolute secret vault**: XSS running in the origin can read or use the token depending on how it is held, and can also perform actions within the session without extracting the token.

### Is `localStorage` always forbidden?

The assessment depends on the threat model, but storing sensitive **access/refresh tokens** in `localStorage` typically increases the impact of XSS because data can be read and persists longer. Modern security recommendations favor a **BFF or token handler** design when feasible. If an SPA holds tokens directly, you must understand the risks and enforce XSS/CSP controls, storage lifecycles, session isolation, logout, and token rotation/sender-binding per profile.

**Deleting on logout is session hygiene; it does not make a flawed token-storage design secure from the start.**

## 5. Safe logout sequence for an SPA

A sensible order when the user clicks logout:

1. **Transition state to `logging_out` immediately**, blocking the UI from starting new tasks requiring authentication.
2. **Mark the old session/epoch invalid** in the app's managed state.
3. **Abort or ignore in-flight API results**; cancel refresh timers and silent renewal.
4. If the Client holds tokens to revoke, send a secure **revocation request** while the credential is still available, or call backend logout/BFF per architecture.
5. **Delete credential copies** in memory and inventoried stores.
6. **Clean up user/tenant-scoped app data**: caches, private drafts, query results, service worker stores.
7. **Notify same-origin tabs** that the session has ended; each tab cleans up its own state.
8. Navigate to the signed-out screen, avoiding an immediate silent SSO redirect that flips the UI back on.
9. If remote revocation fails/times out, record an **uncertain status**; do not keep using the credential just because confirmation is missing.

~~~mermaid
flowchart TD
    A["User chooses Logout"] --> B["Set session epoch to invalid/logging_out"]
    B --> C["Block new requests/refreshes, cancel in-flight"]
    C --> D["Call remote logout/revoke if architecture requires"]
    D --> E["Clear credentials from memory and local stores"]
    E --> F["Purge caches/private data"]
    F --> G["Broadcast logout, tabs clear their own memory"]
    G --> H["UI logged out; no silent relogin"]
    D --> I{"Remote revoke error?"}
    I -- Yes --> J["Record pending/error safely, do not use token"]
    I -- No --> H
~~~

"Revoke before deleting" can be necessary when the Client itself holds the only copy of the token and cannot retrieve it again; however, **never wait indefinitely on the network before invalidating local state**. A BFF can persist a controlled revocation job and then clear the local session, with proper retry and secret handling.

## 6. JavaScript: deleting credentials by application whitelist

The snippet below illustrates logic for an SPA using **memory + several known storage keys**. It is **not a complete OAuth Client**, and does not by itself add remote revocation or XSS defense.

~~~javascript
// These keys are ONLY examples for this application.
const AUTH_LOCAL_KEYS = [
  "shop.accessToken",
  "shop.refreshToken",
  "shop.oauthTransaction"
];
const AUTH_SESSION_KEYS = [
  "shop.accessToken",
  "shop.pkceVerifier",
  "shop.pendingState"
];

const authState = {
  accessToken: null,
  refreshToken: null,
  identity: null,
  epoch: 0,
  loggedOut: false
};

function clearLocalCredentials() {
  // Block consumers from using old references before cleaning storage.
  authState.loggedOut = true;
  authState.epoch += 1;
  authState.accessToken = null;
  authState.refreshToken = null;
  authState.identity = null;

  for (const key of AUTH_LOCAL_KEYS) {
    localStorage.removeItem(key);
  }
  for (const key of AUTH_SESSION_KEYS) {
    sessionStorage.removeItem(key);
  }
}
~~~

### Why use a whitelist?

`localStorage.clear()` deletes **every key on the same origin**, which may affect other modules/applications depending on deployment. For logging out a specific account, you need to know **which keys hold that account's credentials/PII**, and which keys are shared non-sensitive settings.

**Do not ignore IndexedDB, caches, and service workers** just because the example only clears local/sessionStorage. Do not assume `removeItem` erases a token copy still sitting in a closure, memory snapshot, or an already-dispatched HTTP request.

### There is no guaranteed "secure erase" in JavaScript

The JavaScript runtime has a garbage collector; assigning `null` drops references, **it does not guarantee overwriting previous bytes in the heap**. For browser storage, the application also has no control over flash wear leveling, browser backups, or snapshots. The practical goal is to **eliminate normal retrieval paths and stop reusing credentials**, combined with remote revocation where needed.

## 7. Calling BFF logout from JavaScript

If the browser **only holds an HttpOnly session cookie** and the BFF holds OAuth tokens server-side, the frontend does not need—and should not—read access/refresh tokens to call RFC 7009.

~~~javascript
async function logoutFromBff(csrfToken) {
  // Mark local UI logged-out first to prevent new tasks.
  clearLocalCredentials();

  try {
    const response = await fetch("/logout", {
      method: "POST",
      credentials: "same-origin",
      headers: { "X-CSRF-TOKEN": csrfToken },
      cache: "no-store",
      redirect: "manual"
    });
    if (!response.ok && response.status !== 204) {
      // Do not log cookies, CSRF tokens, or tokens (if any).
      throw new Error("Logout request not confirmed");
    }
  } catch {
    // Must clearly report that server logout status is uncertain.
    // Can offer retry or guide user to close session/check session management.
    showLogoutServerUncertainWarning();
  }

  // Only navigate once local UI has stopped using credentials.
  showSignedOutScreen();
}
~~~

**This is an illustrative snippet for the BFF model**, not a standalone UI library: `clearLocalCredentials`, `showLogoutServerUncertainWarning`, and `showSignedOutScreen` are application-defined. The CSRF header name, token acquisition, cookie policy, and logout endpoint depend on the framework. Never print `csrfToken` to logs.

### A cleanup ordering bug

If the application deletes the CSRF token **before** sending the logout POST, the request may fail with 403. When implementing, **retain the needed CSRF value in memory while sending the request**, while simultaneously disabling other API/refresh activities. After the response/timeout, clear the remaining reference. The goal is to prevent credentials from continuing to be used for business operations while logout is in progress.

### Can the UI say "logged out" when the server fails?

It can state **you have left the session in the current interface**, but if the server did not confirm session invalidation/token revocation, it should accurately communicate that **remote status is uncertain**. Do not label it "all access tokens successfully revoked" merely because local storage is empty.

## 8. Multiple tabs: clearing one tab is not enough

A browser can have multiple tabs on the same origin:

~~~text
Tab A: memory access token A, refresh timer A
Tab B: memory access token A, refresh timer B
Tab C: pending OIDC callback/PKCE transaction

User logs out in Tab A.

If only Tab A cleans up:
  Tab B can keep calling APIs;
  Tab C can complete the callback and establish a new session.
~~~

### `BroadcastChannel` as a state signal

~~~javascript
const logoutChannel = new BroadcastChannel("shop-auth-events");

logoutChannel.onmessage = (event) => {
  if (event.data?.type !== "LOGOUT") return;
  clearLocalCredentials();
  cancelRefreshTimersAndAuthenticatedRequests();
  showSignedOutScreen();
};

function announceLogout() {
  logoutChannel.postMessage({ type: "LOGOUT" });
}
~~~

**Never send access tokens, refresh tokens, client secrets, or session cookies over the channel**. This is only a **UI coordination message**, not security proof: same-origin JavaScript or XSS can emit fake messages. The server side must still reject invalidated sessions/tokens.

### `storage` event and `sessionStorage`

- `localStorage` typically dispatches a **`storage` event** to other same-origin contexts when a key changes; the tab causing the event does not receive its own event.
- `sessionStorage` is isolated per top-level context; deleting in tab A **does not automatically delete sessionStorage in tab B**.
- `BroadcastChannel` also requires running code in the tabs, and does not guarantee a sleeping/offline tab processes it immediately.
- When a tab wakes up or regains focus, it should **recheck session state with the server or trusted epoch** before displaying sensitive data.

### Using an "auth epoch" to prevent stale UI overwrites

~~~javascript
const requestEpoch = authState.epoch;
const response = await fetch("/api/orders", { credentials: "include" });

if (authState.loggedOut || requestEpoch !== authState.epoch) {
  // Discard response belonging to the previous session.
  return;
}
renderOrders(await response.json());
~~~

The example only illustrates checking the session for one request. In practice, you should **recheck after the last asynchronous operation** before writing state/UI, manage AbortController, and partition caches by user/tenant. Otherwise, a slow response from an old session could re-render data after logout.

## 9. Service Worker, IndexedDB, and sensitive caches

A PWA can store auth data or API responses in:

- An IndexedDB record store.
- Cache Storage (`caches.open(...)`).
- Service worker memory or a restarted worker.
- Offline request queues, background sync tasks.
- HTTP caching or application query caches.

**Avoid caching responses containing Bearer tokens or sensitive user data under broad cache policies**; if offline support is required, partition by user/tenant, apply appropriate encryption/expiry, and provide explicit deletion mechanisms.

### Namespace-based purge pseudocode

~~~javascript
async function purgeShopUserCache() {
  const names = await caches.keys();
  const owned = names.filter((name) =>
    name.startsWith("shop-private-"));
  await Promise.all(owned.map((name) => caches.delete(name)));

  // IndexedDB object stores holding tokens/private data
  // must be deleted in a separate transaction; see real DB schema.
}
~~~

**`caches` may not be available in every browser/context**; production code needs feature detection, error handling, and must not assume deleting Cache API clears IndexedDB. Do not indiscriminately delete **all caches on the same origin** if one origin serves multiple applications.

### Notifying the service worker

~~~text
Page:
  dispatch PURGE_USER_DATA message to managed service worker
  await ACK with request/epoch identifier when possible
  mark logout in trusted state

Service Worker:
  reject new queued tasks for old session
  clear credentials / private caches belonging to user/tenant
  return ACK confirming execution status
~~~

**Do not treat the worker's ACK message as proof that remote tokens were revoked.** A buggy service worker or stale tab might still hold data; server session invalidation and sufficiently tight token lifetimes are required. For sensitive data, offline PWA designs must be evaluated separately.

### `Clear-Site-Data`

Supporting browsers can process the response header:

~~~http
Clear-Site-Data: "cache", "storage"
~~~

This header has broad impact scope and browser-dependent support. `"cookies"` can delete more broadly than expected (depending on domain/browser), and `"executionContexts"` affects open contexts. **Do not use Clear-Site-Data as the sole default solution** for logging out a user if multiple apps share the same origin or other offline data must be preserved; verify support, scope, and side effects.

## 10. HttpOnly cookies: JavaScript cannot delete them directly

A good BFF design typically puts only an **opaque session reference** into a cookie:

~~~http
Set-Cookie: __Host-shop_session=<RANDOM_ID>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

With the `__Host-` prefix, the cookie must be created in an appropriate secure context, have `Secure`, `Path=/`, and **no `Domain`**. `HttpOnly` prevents JavaScript from reading the cookie via `document.cookie`; it does not prevent the browser from automatically sending the cookie per cookie policy.

### Why is `document.cookie = "...; Max-Age=0"` insufficient?

Scripts cannot overwrite/delete **HttpOnly** cookies using `document.cookie` in compliant browsers. The client needs to call the **backend logout endpoint**, so the server can:

1. **Invalidate the session server-side** or delete the session record from the store.
2. Delete server-side OAuth authorized client/tokens per architecture and remote revocation policy.
3. Return an expired **`Set-Cookie`** for the **exact name, Path, and Domain/host-only context**.

~~~http
HTTP/1.1 204 No Content
Set-Cookie: __Host-shop_session=; Path=/; Max-Age=0; Expires=Thu, 01 Jan 1970 00:00:00 GMT; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
~~~

The example uses a **host-only** cookie and `Path=/`. If the original cookie had a different `Domain` (not `__Host-`), you must expire the cookie using the exact **name/domain/path** the browser holds; changing only `SameSite` does not create a separate cookie, though appropriate security attributes must be kept and tested in real browsers.

### Deleting the cookie does not mean invalidating the session

If the server only sends an expired cookie without **invalidating the session ID in the database/cache**, an attacker with a copy of the old cookie can still present the session ID to the server. The backend **must invalidate the session** so external copies are no longer recognized.

### Cookies that are easily overlooked

| Cookie | Location | Required handling |
|---|---|---|
| BFF session cookie | Browser ↔ BFF. | Invalidate session + expire cookie. |
| AS/OP SSO session cookie | Browser ↔ Authorization Server. | Not cleared by BFF due to different origin; use OP logout per profile if needed. |
| CSRF cookie (if any) | Application origin. | Rotate/delete with session to avoid reuse in a new session. |
| Legacy session cookie at another Path | Same host or subpath. | Inventory and expire exact Path/Domain; leave none behind. |
| Third-party analytics cookie | Not an OAuth credential. | Follow privacy policy; do not arbitrarily delete all cookies. |

## 11. BFF logout: deleting references, invalidating session, and handling the token store

**Backend for Frontend** stores access/refresh tokens in a server-side token store, while the browser uses a session cookie. A sound workflow:

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant F as BFF
    participant Store as Session / Token Store
    participant AS as Authorization Server
    participant RS as Orders API
    U->>B: Logout
    B->>F: POST /logout (session cookie + CSRF proof)
    F->>Store: Mark session closing, stop token refresh
    F->>Store: Fetch token belonging to exact session/grant for revocation
    F->>AS: POST /revoke refresh token (if policy/capability allows)
    AS-->>F: HTTP 200 or error/timeout
    F->>Store: Invalidate session + local token references
    F-->>B: 204 + Set-Cookie Max-Age=0
    B->>B: Clear UI state/cache, notify other tabs
    Note over F,RS: Stolen access JWT may survive until exp if RS does not check revoke state
~~~

### Why lock the session first?

If the user clicks logout while a refresh timer is about to send `grant_type=refresh_token`, an uncontrolled process can do:

~~~text
T0: Logout begins.
T1: BFF revokes refresh token R1.
T2: A worker still reads token R2 from cache and refreshes successfully.
T3: Local state is overwritten with a new access token after logout.
~~~

The system should use **session state/epoch and atomic updates** to prevent new tokens from being reattached to a logged-out session, and also evaluate revoking the token family/grant at the AS.

### Token store needs contextual keys

~~~text
authorized_client_record:
  principal_id = user-123
  tenant_id    = tenant-a
  client_id    = shop-web
  issuer       = https://auth.example.test
  grant_ref    = grant-42
  access_ref   = encrypted-or-protected-value
  refresh_ref  = encrypted-or-protected-value
  session_ref  = opaque-session-A
~~~

The example is a **conceptual schema**. Before deleting, verify the record belongs to the exact **user/tenant/client/issuer/session**; never use a global `currentToken` variable that could accidentally delete another user's token.

### When remote revocation fails

Do not keep the session valid just waiting for the AS to recover. One design option:

1. Block credential usage at the BFF immediately.
2. Persist a **protected/short-TTL retry job** holding a reference or encrypted credential if genuinely needed, without printing raw tokens to logs.
3. Invalidate the local session/authorized client.
4. Retry revocation with bounded attempts per policy; if it cannot complete, alert operations and the user based on risk level.

**No single infinite retry strategy fits every system.** Consider retention, queue access permissions, and the risk of holding refresh tokens longer than intended.

## 12. Java/Spring Security: invalidating session and expiring cookie

Spring Security provides logout handling for session authentication. The following example focuses on **server session and cookie cleanup**; it **does not automatically call the AS revocation endpoint**.

~~~java
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseCookie;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SessionLogoutSecurity {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/**").permitAll()
                .anyRequest().authenticated())
            .csrf(csrf -> {}) // Keep CSRF for POST /logout.
            .logout(logout -> logout
                .logoutUrl("/logout")
                .invalidateHttpSession(true)
                .clearAuthentication(true)
                .logoutSuccessHandler((request, response, auth) -> {
                    ResponseCookie deleteCookie = ResponseCookie
                            .from("__Host-shop_session", "")
                            .path("/")
                            .secure(true)
                            .httpOnly(true)
                            .sameSite("Lax")
                            .maxAge(Duration.ZERO)
                            .build();
                    response.addHeader(HttpHeaders.SET_COOKIE,
                            deleteCookie.toString());
                    response.setHeader(HttpHeaders.CACHE_CONTROL,
                            "no-store");
                    response.setStatus(204);
                }));
        return http.build();
    }
}
~~~

**Limitations of the example:** `__Host-shop_session` is a **hypothetical application-configured cookie**, not Spring's default `JSESSIONID` name. If the application uses `JSESSIONID` or Spring Session with a different cookie name/path, expire the **actual cookie**. Inspect other filter chains, session stores, and authentication mechanisms to verify the logout handler actually executes.

### Not just one line `invalidateHttpSession(true)`

This example destroys the current servlet session and expires the cookie specified in the sample. In a system using **Spring OAuth2AuthorizedClientService/Repository**, add logic to **delete local token records and perform remote revocation** for the corresponding grant per policy. Do not assume clearing `SecurityContext` revokes access/refresh tokens at the AS.

### Do not disable CSRF just to make logout "convenient"

~~~java
// ANTI-PATTERN:
// http.csrf(AbstractHttpConfigurer::disable);
// then creating GET /logout to avoid sending CSRF.
~~~

Browser-session-based POST logout needs proper CSRF defense. Forced logout CSRF can disrupt sessions; in systems with SSO and automatic callbacks, it also introduces state-confusion risks. Logging out is not a **GET-safe** read operation.

### Cookie deletion is a side effect

A Client sends `POST /logout` and gets 204, yet the cookie remains because the server expired the wrong `Path`/`Domain`. The browser may still send that cookie, even though the session record is invalid. **Tests must inspect both Set-Cookie and post-logout requests**, not just the HTTP status.

## 13. Spring Security: local authorized-client cleanup differs from revocation

In Spring Security OAuth2 Client, some applications store OAuth tokens via `OAuth2AuthorizedClientService`. A local record removal might look like:

~~~java
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientService;

final class AuthorizedClientCleanup {
    private final OAuth2AuthorizedClientService authorizedClients;

    AuthorizedClientCleanup(OAuth2AuthorizedClientService service) {
        this.authorizedClients = service;
    }

    void removeLocal(String registrationId, String principalName) {
        authorizedClients.removeAuthorizedClient(
                registrationId, principalName);
    }
}
~~~

**`removeAuthorizedClient` does not automatically call RFC 7009.** You must know whether the app uses a service or repository, and which principal/registration ID the data is keyed under. If users connect multiple IdPs/Clients/tenants, do not delete all records by a shared principal name when logging out a single connection.

### Ordering according to architecture

~~~text
1. Look up the right grant/tokens before losing access to the token store.
2. Mark session/connection closing; block new refresh/token usage.
3. Attempt AS revocation or schedule protected retry.
4. Invalidate session and remove local authorized-client record.
5. Clear browser cookies; purge caches/notify tabs.
6. Verify RS behavior and audit per risk requirements.
~~~

If a token was exposed, **the third step is not a trivial optional business step**. Yet it also must not indefinitely delay step (4) during network/AS errors.

### Protecting the Client secret during logout

A confidential BFF uses `client_secret_basic`, `private_key_jwt`, or mTLS to call the AS if required by registration. Client secrets/private keys must be protected in a secret manager/keystore. **Never ship the client secret down to the SPA** just so it can "self-revoke".

## 14. OAuth token revocation: deleting on the client side is not enough

Per **RFC 7009**, an OAuth Client can send a request:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <BASE64_STANDARD_CLIENT_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<URL_FORM_ENCODED_REFRESH_TOKEN>&token_type_hint=refresh_token
~~~

**Conditions:** endpoint of a trusted AS, HTTPS/TLS, client authentication per registration, token belonging to an authorized Client/authorization grant. `token_type_hint` is a lookup hint; it is not proof the token is of that type.

### A 200 result does not mean every access token dies immediately

~~~http
HTTP/1.1 200 OK
Cache-Control: no-store
~~~

RFC 7009 uses a similar success response even when the token is already revoked or invalid (after appropriate checks), to reduce token enumeration. A Client cannot infer from `200` that the AS found the token or that **all RSs already know the revoked status**.

### Refresh and access tokens have different lifecycles

| Action | Primary effect | Further checks needed |
|---|---|---|
| **Revoke refresh token R** | R can no longer request new access tokens once effective. | Does AS cascade to access tokens and the token family? |
| **Revoke access token A** (if supported) | A is invalidated by AS per its mechanism. | Does RS learn revocation via introspection/denylist/cache? |
| **Revoke grant** | Cancels Client authorization for scope/resource/user. | Refresh token family, pending requests, multiple sessions. |
| **Disable Client credential** | Blocks Client from authenticating to request new tokens. | Already-issued tokens may still be unexpired. |

Per RFC 7009, an AS must support **refresh token revocation**; supporting access token revocation is a `SHOULD` recommendation. When a refresh token is revoked, the AS is recommended to invalidate access tokens belonging to the same grant if supported. The exact cascade level must be confirmed with the AS.

**Deleting local tokens after remote revocation does not replace verifying that the RS actually rejects stolen tokens.**

## 15. JWTs, opaque tokens, and the post-logout window

### Opaque access token

The RS can query the AS via **RFC 7662 Token Introspection**:

~~~json
{
  "active": false
}
~~~

The AS returns `active=false` when the token is no longer active per the introspection contract, but the RS may have cached an earlier `active=true`. **Revocation propagation latency** depends on cache TTL, replication, and network. If the API needs immediate blocking, appropriate cache and invalidation policies must be configured.

### JWT access token

A JWT may carry:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "jti": "token-a1",
  "iat": 1893456000,
  "exp": 1893456600
}
~~~

This is an **illustrative payload**, not a valid deployable JWT. If the RS only verifies **signature/JWKS, issuer, audience, expiry, and scope**, JWT A can still be accepted until `exp` **even though the browser deleted its token copy and the AS revoked the refresh token**.

### Control options

| Approach | Effect | Trade-off |
|---|---|---|
| **Short-lived JWT** | Limits the window a stolen access token can be abused after logout. | Does not block immediately while token is unexpired. |
| **JWT denylist by `(issuer,jti)` or token fingerprint** | RS can reject tokens before `exp`. | Must manage cache, TTL, and distributed state. |
| **Grant/session version check** | Rejects tokens carrying an older version after grant revocation. | Requires state lookup at RS, race prevention, and tenant confusion guards. |
| **Opaque token + introspection** | AS decides `active` centrally. | RS depends on AS/network; cache adds latency. |
| **DPoP/mTLS-bound token** | Reduces usability of copied token without key/certificate. | Does not replace revocation; compromised machine/key remains dangerous. |

**Do not delete a `kid` or JWKS key just to log out one user.** Signing key rotation affects many tokens and is a key management concern; user logout normally handles individual grants/tokens/sessions.

## 16. OIDC logout and SSO: two different sessions

An OIDC application may manage:

~~~text
RP/Client local session:
  shop.example.test

OP/SSO browser session:
  auth.example.test

OAuth grant:
  user-123 -> shop-web -> orders:read
~~~

Invalidating the **Relying Party (RP)** session does not by default invalidate the session at the **OpenID Provider (OP)**. If the OP session remains, a new login attempt can **automatically reauthenticate** using the SSO session without showing a password form. That does not mean RP logout failed, rather that **local logout and SSO logout have different scopes**.

### RP-Initiated Logout

If the OP supports **OpenID Connect RP-Initiated Logout 1.0**, the RP can direct the browser to the **`end_session_endpoint`** published by the OP:

~~~http
GET /oidc/logout?id_token_hint=<ID_TOKEN_HINT>&post_logout_redirect_uri=https%3A%2F%2Fshop.example.test%2Fsigned-out&state=<RANDOM_LOGOUT_STATE> HTTP/1.1
Host: auth.example.test
~~~

The request is **illustrative**. Using `id_token_hint`, `post_logout_redirect_uri`, and `state` depends on the OP/profile. **`post_logout_redirect_uri` must be registered/accepted per OP mechanism**, not an open redirect. If the URL contains `id_token_hint`, consider URL/log/browser history/referrer security and prefer secure OP-supported flows/profiles; never put access/refresh tokens into query params for logout.

### Distinguishing the signals

| Signal | Meaning |
|---|---|
| **RP local logout** | Application has stopped recognizing the user's session. |
| **OP logout** | Provider has processed the user's SSO session per policy. |
| **Front-channel/Back-channel logout** | Mechanism coordinating logout to RPs per profile if supported; verify message/issuer/audience accordingly. |
| **OAuth revocation** | Revoking tokens/grants at the AS; does not happen automatically due to RP/OP logout. |

**An OIDC `id_token` is not an access token**, and must not be used in place of token revocation or RS credentials. The client must manage the ID token per OIDC and its own session state.

## 17. Preventing silent relogin and "token resurrection"

A misleading experience:

~~~text
T0: User clicks Logout.
T1: SPA deletes access token.
T2: Auth guard sees no token -> automatically starts OIDC login.
T3: OP still has SSO session.
T4: OP completes quickly -> Client receives new token.
T5: UI shows logged in again.
~~~

This can be **silent reauthentication**, not necessarily "token deletion failure". On logout:

- Update a **user-initiated logout flag/epoch** in the appropriate application state.
- Disable **automatic token renewal**, silent check iframes, or login redirects inside the signed-out flow.
- Cancel pending OAuth/PKCE transactions and `state`/`nonce` from the old session per policy.
- Do not treat callbacks from before logout as a valid login session; validate transaction/session/issuer.
- If the user truly wants **SSO logout**, use an OP logout profile; never try to delete cross-origin cookies via JavaScript.
- When the user explicitly logs in again, create a **new** transaction/state/nonce/PKCE verifier.

### Suggested state machine

~~~mermaid
stateDiagram-v2
    [*] --> Authenticated
    Authenticated --> LoggingOut: User clicks Logout
    LoggingOut --> SignedOutLocal: Local session/tokens cleared
    SignedOutLocal --> SignedOutRemote: AS revocation / OP logout confirmed (if required)
    SignedOutLocal --> RevocationUncertain: Network/AS failure
    RevocationUncertain --> SignedOutRemote: Retry/verification succeeds
    SignedOutLocal --> LoginRequested: User explicitly starts login
    SignedOutRemote --> LoginRequested: User explicitly starts login
    RevocationUncertain --> LoginRequested: Policy allows re-login
    LoginRequested --> Authenticated: New valid transaction completed
~~~

**There is no need to wait for OP logout before ending the local session**. Some systems only perform RP-local logout per product requirements; state that scope clearly.

## 18. Race conditions and in-flight requests

### Logout vs refresh-token rotation

~~~mermaid
sequenceDiagram
    participant UI as Browser/Client
    participant W as Refresh Worker
    participant AS as Authorization Server
    UI->>W: Scheduled refresh timer
    UI->>UI: User logs out, session epoch increments
    W->>AS: refresh R1 (already in flight)
    AS-->>W: Access token A2 + refresh R2
    W->>W: Checks epoch/session is invalid
    W-->>UI: Does not store A2/R2 into logged-out session
    W->>AS: Revoke R2/grant if contract and policy require
    UI->>UI: UI stays Signed Out
~~~

**Cancelling a request with AbortController only cancels waiting/transport on the Client side**; if the request already reached the AS, the AS may still execute the refresh. Therefore, you need a **guard at the state-write step** and rules for handling token R2 issued after logout began.

### Races with API responses

If an Orders read request was sent before logout and the response arrives afterward:

- Do not write results into the cache/user state of the invalidated session.
- Do not display old user data when a new account logs in.
- Partition query caches by **principal/tenant**, rather than using a shared `orders` cache key across all users.
- Do not retry old API requests using a different user's new token.

### Races with old login callbacks

If a user starts logging in and clicks Cancel/Logout before the callback arrives, the callback must verify **the state/PKCE transaction is still valid**. An old code must not establish a new session after the transaction was cancelled. The AS must still enforce short-lived one-time codes, redirect/client binding, and PKCE.

## 19. Mobile/native devices: deleting tokens from OS stores

Native apps may hold tokens in:

- **iOS Keychain**, with appropriate protection/accessibility attributes chosen by the app.
- **Android Keystore** (holding keys), combined with **encrypted token storage** per architecture.
- Desktop OS keychain/credential stores.
- Application databases, preferences, offline cache files, or process memory.

**Android Keystore typically stores cryptographic keys**, not a generic vault for plain OAuth token objects; tokens may sit in Encrypted DataStore/preferences/files protected by a key. Delete both the **token entries** and session-specific keys where appropriate.

### Native logout sequence

1. Block creating requests and refresh timers.
2. If networked, ask the AS to revoke refresh tokens/grants per registration (public Clients do not have trustworthy shared client secrets).
3. Delete tokens stored in protected storage and memory.
4. Clear data caches, background jobs, pending syncs, and notifications containing private data.
5. If Web SSO is used, decide whether to invoke OP logout via the system browser or end only the app session.
6. For device unlink, revoke device/session/grant on the backend per profile.
7. Support offline logout: mark the local session invalid immediately, and retry remote revocation when connectivity returns if feasible and allowed by policy.

### Keychain can persist beyond expectations

Depending on OS, backups, keychain groups, and item attributes, a credential can survive **uninstall/reinstall** or data restore. Do not treat uninstall as security proof that tokens vanished and AS grants were revoked. Applications should review retention/backup/exclusion settings and lost-device/device-transfer cases.

### Never write raw tokens to mobile logs

Mobile debug logs, crash reporters, analytics, screenshots, and share sheets can retain tokens/PII outside secure storage. Logout cannot erase previously collected copies; **prevent exposure from the start** and run incident handling if discovered.

## 20. Offline devices and synchronization

A device may be offline when the user selects logout:

~~~text
T0: Device is offline.
T1: User selects Logout.
T2: Device deletes local tokens/cache and marks session closed.
T3: Cannot call AS revocation.
T4: Device comes back online.
T5: If an appropriate protection mechanism exists, sync revoke request
    or backend already manages grant/device and handles it.
~~~

### Two goals to distinguish

- **Local privacy:** someone holding the device must not continue viewing stored data after logout.
- **Remote invalidation:** tokens/grants at AS/RS are no longer usable.

If the app deletes the refresh token before having a way to deliver remote revocation, it may **no longer have the token to send RFC 7009** once online. A suitable design can use a server-managed grant/device identifier and an authenticated unlink endpoint, or a **protected pending-revocation record** with TTL/retry. Do not keep unencrypted raw refresh tokens in an offline queue solely to "revoke later".

### Never grant offline access after logout

- Do not let a cached `isAuthenticated=true` reopen private data.
- Do not continue replaying an offline mutation queue under the old session's identity.
- Do not let background sync "auto-login" merely because a refresh token remains in another store.
- When connectivity returns, revalidate the session/grant or require a new login before fetching data.

## 21. Logout does not cure XSS or stolen tokens

### Token exfiltration case

~~~text
T0: SPA keeps bearer access token A in localStorage.
T1: XSS copies A to attacker.
T2: User logs out; localStorage.removeItem("accessToken") succeeds.
T3: Attacker still holds A and calls Orders API.
T4: If A has not hit exp and RS is unaware of revocation, request may be accepted.
~~~

**Deleting local storage does not revoke copies outside your control.** Incident response, grant/refresh token revocation, access-token state, TTL/sender proof, and fixing XSS are required.

### Layers to combine

| Layer | Which risk it reduces? |
|---|---|
| **CSP, escaping, XSS prevention** | Reduces ability of malicious scripts to read tokens or act in the session. |
| **BFF + HttpOnly session cookie** | Reduces need to place OAuth tokens in JavaScript. |
| **HTTPS/TLS and log redaction** | Reduces token exposure via transport, telemetry, and support. |
| **PKCE for Authorization Code** | Reduces abuse of intercepted/injected authorization codes in callbacks. |
| **Refresh-token rotation/reuse detection** | Reduces prolonged use of copied refresh tokens. |
| **Revocation + RS state** | Blocks invalidated tokens/grants before TTL by design. |
| **DPoP/mTLS-bound tokens** | Reduces bearer token replay when only token copy exists without key. |
| **Audience, scope, object authorization** | Restricts wrong APIs/actions, tenants, and data permissions. |

**PKCE does not protect already-issued access tokens from replay.** **HttpOnly does not stop XSS from driving the UI/sending requests**. **CSP does not invalidate exposed tokens**. These measures are distinct control layers.

## 22. Logout CSRF, cookie policy, and safe redirects

### Logout CSRF

An attacker page can attempt to submit a form or request to the logout endpoint on the victim's application origin. If the endpoint relies solely on a session cookie without CSRF defense, the attacker can force the user into **unintended logout**, causing disruption or chaining with login CSRF/session confusion in weakly designed apps.

### Operational rules

1. Use **POST** for session-mutating logout actions; do not use GET for mutating endpoints in the app.
2. Protect with a **CSRF token or equivalent mechanism** per framework; add Origin/Fetch Metadata checks where available.
3. Set session cookies with `Secure; HttpOnly; SameSite` matching login/redirect flows; **SameSite does not replace CSRF tokens**.
4. Prevent open redirects in `return_to`/`post_logout_redirect_uri` parameters.
5. Never place raw access/refresh tokens in logout URLs, `Location` headers, or `next` queries.
6. Never merely hide the Logout button with CSS and assume the session has ended.

### Distinguishing CSRF and CORS

**CORS is not authorization**; blocking JavaScript from reading cross-origin responses does not always stop the browser from sending requests carrying cookies per policy. If the browser uses cookies to log out via a BFF, **CSRF protection** must be analyzed separately.

### Cookie SameSite and OIDC logout

Some OIDC front-channel flows or callbacks behave differently across **same-origin, same-site, and cross-site** contexts. `SameSite=Strict` can block cookies in unsuitable redirect contexts; `SameSite=None` requires `Secure` in modern browsers and increases CSRF surface. **Do not arbitrarily change SameSite** to make logout "stop failing"; test the entire SSO/logout flow per profile.

## 23. Avoiding post-logout data leaks via cache and browser history

Even when tokens are gone, the browser may still hold:

- Orders data in component state/query caches.
- Cached HTML/API responses.
- Pages restored via **back-forward cache (bfcache)** with old DOM/state.
- Downloads, exported files, and clipboard items created by the user.
- Other tabs/iframes still displaying data until updated.

### Sensitive data response policy

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "orders": ["<REDACTED_FOR_EXAMPLE>"]
}
~~~

`Cache-Control: no-store` helps reduce caching of appropriate responses, **does not prove all UI/download/backup copies are erased**, and bfcache behavior varies by browser. Applications must still clear UI state on logout, recheck sessions on page restore/focus, and avoid showing data from a previous account after switching accounts.

### Back/Forward navigation

~~~javascript
window.addEventListener("pageshow", async (event) => {
  if (event.persisted) {
    // Page may have been restored from bfcache.
    // Do not render sensitive data from old session before
    // confirming auth state with a trusted system.
    hideSensitiveContentUntilSessionChecked();
    await checkCurrentServerSession();
  }
});
~~~

This is an illustrative example; the functions are application-defined. Do not rely **solely on `pageshow`** to hide data already visible in a restored DOM; architectures handling sensitive data must prevent leakage through appropriate policies and design.

### Downloads and clipboard

Logout cannot revoke already-downloaded PDF/CSV files, screenshots, or data copied to a user's/attacker's clipboard. If post-session data control is required, that is a separate **data protection/DRM/data lifecycle** requirement, not solved by deleting tokens.

## 24. Account switching and multi-tenancy

Switching from user A to user B **is not just changing `displayName`**. State belonging to A must be cleared before using B's tokens:

~~~text
User A, tenant-a:
  token A
  cache key = orders:tenant-a:user-A
  refresh timer A

Switch to user B, tenant-b:
  stop timer A
  clear A tokens/session references as architecture requires
  purge/cache-partition user A data
  start new login/grant transaction for B
  verify issuer/audience/tenant in new token
~~~

### Three major risks

1. **Cross-account leakage:** query caches lacking user/tenant keys let B see A's order list.
2. **Wrong-token request:** HTTP interceptor still holds A's Authorization header after switching.
3. **Wrong-grant revoke:** B's cleanup code revokes A's refresh token/grant or vice versa because the cache key lacks Client/issuer/tenant.

### Token store keys need full context

~~~text
(trusted_issuer, oauth_client_registration_id,
 authenticated_principal, tenant, grant_id, session_id)
~~~

This is a conceptual tuple; implementations may vary. Do not use a bare display `user_id` as a global identifier in multi-issuer/multi-tenant systems.

### When account B logs in immediately after A logs out

A late callback or API response from A **must never be written into B's state**. Use epoch/session identity and revalidate objects before updating caches, while the backend/RS continues enforcing real authorization.

## 25. Post-logout testing: verifying each layer

When testing, do not merely verify "the Logout button navigates to the login screen". Verify:

1. **Browser:** credential references, storage keys, cookies, caches, and other tabs.
2. **BFF/session store:** old session ID is invalid, OAuth token records are no longer usable.
3. **AS:** refresh token/grant can no longer be used per contract, if revocation was requested.
4. **RS:** old tokens are/are not accepted per **actual SLA/TTL**; audience/scope/object checks are not bypassed.
5. **Telemetry:** no secrets logged; non-sensitive cleanup/revocation/error statuses recorded.

### End-to-end test matrix

| Test case | Expected result | Risk tested |
|---|---|---|
| SPA clears memory access token on logout | UI/API interceptor no longer uses that token. | Local memory cleanup. |
| SPA deletes `localStorage` auth keys | Known keys gone; unrelated data untouched. | Persistent storage. |
| SPA clears `sessionStorage` in tab A | Tab A clean; tab B instructed to self-clean. | Per-tab isolation. |
| SPA has token in IndexedDB but only calls `removeItem` on localStorage | Test detects leftover token. | Incomplete inventory. |
| Service worker cache holds user A's data | Purges per-user/private caches and background jobs. | PWA stale data. |
| Logout tab A while tab B still has memory token | Tab B receives signal and stops; server invalidates session where applicable. | Multi-tab race. |
| BroadcastChannel receives spoofed LOGOUT from script | UI may log out, but grants no privilege/token; message not trusted as auth proof. | Channel trust. |
| BFF uses `HttpOnly` cookie, JS uses `document.cookie` to delete | Test flags design flaw; must call backend logout. | HttpOnly semantics. |
| BFF returns Set-Cookie expiring exact name/path/domain | Browser stops sending that cookie. | Cookie scope. |
| BFF expires cookie without invalidating server session | Copied old cookie is still accepted: **FAIL**. | Server-side session security. |
| Server invalidates session but sets cookie with wrong Path | Browser may still send old cookie, yet backend must reject. | Cookie deletion completeness. |
| Logout POST missing valid CSRF token | Backend rejects per CSRF policy. | Logout CSRF. |
| Logout GET mutates session | Test flags anti-pattern; fix to use POST. | Safe method semantics. |
| BFF deletes OAuth token store without remote revoking R | Must not claim AS revocation succeeded. | Local vs remote. |
| AS returns HTTP 200 when revoking R | R cannot be used to refresh again if revocation took effect. | RFC 7009. |
| AS revoke times out while Client already cleared local | UI stops using token; uncertain remote state handled. | Network uncertainty. |
| AS only supports refresh-token revocation | Must not claim individual access tokens were revoked if unsupported. | Capability honesty. |
| Access JWT has 8 minutes left, RS validates offline | May be accepted until `exp`; test documents behavior. | JWT revocation gap. |
| Access JWT in properly namespaced denylist | RS rejects despite valid signature. | Revocation state. |
| Opaque token RS caches `active=true` | Measure delay window after AS revoke, evaluate SLA. | Introspection cache. |
| Logout during refresh R1 → R2 | Do not store R2 into logged-out session; handle family policy. | Token resurrection race. |
| Logout while API response is in flight | Do not render/cache response from old session. | In-flight request race. |
| Logout with stale pending OIDC callback | Stale callback does not create a new session. | State/PKCE lifecycle. |
| RP logs out while OP SSO session remains | Auto reauth may occur if login auto-starts; UI reflects exact scope. | SSO semantics. |
| RP-Initiated Logout uses unregistered redirect URI | OP rejects or does not redirect to that URI. | Open redirect prevention. |
| Browser Back button after logout | Does not display sensitive data from stale cache/DOM per policy. | Browser state cleanup. |
| PWA offline logout | Local tokens/data cleared, remote revoke marked pending per policy. | Offline privacy. |
| Native logout deletes token in secure storage | Token no longer retrievable via normal storage APIs. | Mobile credential cleanup. |
| Native app uninstall/reinstall | Test determines keychain/backup persistence and account-linking policy. | Device lifecycle. |
| User A logs out, B logs in | Does not receive A's tokens/cache/data in B's session. | Cross-account isolation. |
| Client sends access token `aud=billing-api` to Orders | Orders rejects even if unrevoked. | Audience validation. |
| Token lacking `orders:read` used to read orders | Orders rejects per scope/authority policy. | Least privilege. |
| Token with valid scope but order belongs to another tenant | Orders rejects per object/tenant policy. | BOLA prevention. |
| Attacker holds bearer token copy before logout | Test proves local deletion is insufficient to stop attacker; needs remote/TTL/sender binding. | Token theft response. |
| DPoP token copied while attacker lacks key | RS rejects when sender proof is required. | Sender-constrained token. |
| Client secret exposed, user logs out | Secret still needs separate rotation/disable; logout does not fix compromise. | Client credential lifecycle. |
| HTTP client logs include Authorization header | Test fails; sanitize/redact. | Secret exfiltration. |
| Multi-tenant authorized-client store uses shared key | Test catches accidental revocation/deletion of wrong Client/tenant. | Isolation. |

**Verification must match the actual token model.** You cannot use a test expecting `RS rejects JWT immediately` to declare a bug if the design explicitly uses short-TTL JWTs without revocation state; however, you must not promise "instant blocking" when testing proves otherwise.

## 26. Typical misconceptions

| Misconception | Why it is wrong | Correct understanding |
|---|---|---|
| "`localStorage.removeItem` revokes the token." | It only deletes one local copy. | Remote revocation/state is a separate mechanism. |
| "With `HttpOnly`, JS can delete the cookie on logout." | HttpOnly prevents JS from accessing/overwriting the cookie. | Server expires the cookie and invalidates the session. |
| "Deleting the cookie stops an attacker from using the old session ID." | Attacker may hold a copy of the cookie. | Invalidate the session on the backend. |
| "BFF logout automatically deletes all OAuth grants." | Local session/token store and AS grants are different. | Revoke/disconnect grants per policy. |
| "AS returned 200 on revoke so RS definitely stops accepting JWTs." | RS may verify JWTs offline/cache state. | TTL/denylist/introspection/propagation. |
| "ID token is the token for calling APIs after login." | ID token is for the RP. | RS uses access tokens with the proper audience. |
| "Clearing localStorage clears IndexedDB and service workers." | The stores are independent. | Inventory and purge each one. |
| "Clearing `sessionStorage` in one tab clears it in all tabs." | Session storage is normally per-tab. | Cross-tab notification + per-tab cleanup. |
| "Reloading always clears all memory tokens." | Some state persists or other tabs did not reload. | Clear state, sync tabs, invalidate backend. |
| "Using memory-only means XSS cannot steal/use tokens." | XSS can use tokens/send requests within the origin. | XSS defense + BFF/short TTL when appropriate. |
| "With SSO, RP logout never means anything." | RP local session can still end. | Clearly distinguish RP logout vs OP logout. |
| "OIDC logout automatically revokes refresh tokens." | Logout and RFC 7009 are independent. | Separate integration policy. |
| "Skip CSRF because logout is harmless." | Forced logout and session confusion create risk. | POST + proper CSRF defense. |
| "AbortController cancels the refresh request at the AS." | The request may have reached the AS and issued R2. | Guard state epoch and handle token families. |
| "Keychain is always wiped on uninstall." | Behavior depends on OS/item/backup. | Verify storage and device lifecycle. |
| "Clicking logout deletes all data the user ever downloaded." | Files/exports/screenshots/logs are already outside the app. | Separate data lifecycle policy. |
| "Deleting tokens lets the RS skip `aud`/scope." | RS authorization remains mandatory. | Issuer/audience/type/scope/object checks. |

## 27. Practice scenarios

**Scenario A — LocalStorage is empty.** User logs out, code calls `localStorage.clear()` successfully. An attacker copied the access token 2 minutes earlier. The token has 10 minutes left. Can they call the API?

**Explanation:** Possibly, if the bearer token is still valid and the RS has no sender binding/revocation state. Local deletion does not touch the attacker's copy; revocation/TTL/DPoP/mTLS are needed depending on design.

**Scenario B — HttpOnly cookie.** A developer writes `document.cookie="__Host-shop_session=; Max-Age=0; Path=/; Secure"` and reports logout is done. Is this sufficient?

**Explanation:** No. JS cannot delete/overwrite HttpOnly cookies; the server must expire the cookie and invalidate the session ID. Without invalidation, a copied cookie ID can still be used.

**Scenario C — One tab logs out, another remains open.** Tab A clears its memory token and sends a logout message, but tab B is frozen and hasn't processed the message. How do you block session usage?

**Explanation:** Server-side invalidation/revocation is required, and tab B must recheck state when resuming. BroadcastChannel only syncs UI; it is not a security enforcement mechanism.

**Scenario D — R2 "resurrects".** User logs out and revokes R1. A concurrent refresh request already used R1, receives R2 afterward, and writes it to the client store. What went wrong?

**Explanation:** Missing session epoch/atomicity and family revocation policy. New tokens must not be written into a logged-out session; the AS must handle refresh-vs-revoke races per grant.

**Scenario E — BFF remote revoke fails.** The browser received the logout confirmation, but the AS timed out. Should the cookie/session stay active for retries?

**Explanation:** Do not let the session keep using tokens just because remote revocation is uncertain. Invalidate the local session, record the unconfirmed status, and perform controlled retries per threat model.

**Scenario F — OIDC OP session remains.** User logs out of Shop, clicks Login again, and immediately enters the app without typing a password. Why?

**Explanation:** The Shop RP session ended, but the OP/SSO session remains. If SSO logout is desired, use the appropriate OP logout flow; JS cannot delete cross-origin cookies.

**Scenario G — Returning with the Back button.** After logout, the browser Back button restores the Orders page with old data in the DOM. The access token is gone. Is this a bug?

**Explanation:** It may be **private data remaining in UI/bfcache**, not an undeleted token. Data/cache cleanup, no-store, and revalidation on restore are needed per browser policy.

**Scenario H — Offline logout.** Mobile app is offline and immediately deletes the refresh token from keystore/storage. Later it wants to revoke the token at the AS, but no longer has the string. What design is needed?

**Explanation:** Use a server-managed grant/device unlink or a protected pending-revocation mechanism rather than storing raw tokens in a poorly protected queue. Stopping local access immediately and not falsely claiming remote revocation succeeded are critical.

**Scenario I — Tenant switch.** User A logs out, B logs in, yet a shared `orders` query cache still displays A's orders. Why?

**Explanation:** Token cleanup does not automatically purge application data. Cache keys/cleanup must be scoped by user/tenant, and stale responses after an epoch change must be discarded.

**Scenario J — Client Credentials logout.** A worker has a shared client secret and tries to "log out" the service by revoking an access token. Can it obtain a new token?

**Explanation:** Yes, if the Client credential remains valid and the AS still permits the grant. To stop new token issuance, disable/rotate the credential or change policy. Do not delete a service-wide credential just because a single user logs out.

**Scenario K — Consent withdrawn.** User disconnects the OAuth Client at the AS, but the SPA has not been notified and still holds an old refresh token. What happens?

**Explanation:** If the grant/refresh token was invalidated by the AS, the next refresh must fail; the SPA must handle `invalid_grant` or the corresponding error, delete local tokens, and transition to signed-out instead of retrying indefinitely.

**Scenario L — Logout request is a GET.** An attacker embeds an image pointing to `https://shop.example.test/logout`, forcing the user to log out unexpectedly. How to fix?

**Explanation:** Do not use GET for session-mutating actions. Switch to POST with CSRF defense/Origin checks per framework, protecting cookies and redirects.

**Scenario M — Deleting DPoP key.** Client deletes the DPoP private key immediately on logout yet keeps the DPoP-bound refresh token in the token store. What can go wrong?

**Explanation:** A bound refresh token may become unusable without the key, yet remains a credential to manage. Delete the token, revoke the grant/family per policy, and check whether the key is shared with other sessions before destroying it.

**Scenario N — Stolen account token.** User reports an access token was exposed. UI logout and localStorage clearing succeed. What else does the investigation need?

**Explanation:** Revoke refresh/grant/token, inspect the RS replay window, audit token issuance/API access, protect client secrets/keys if applicable, fix the leak source, and assess accessed data. Local deletion is only one part.

## Client-side token deletion implementation checklist

1. **Inventory tokens:** access, refresh, ID, code/verifier, cookie/session, DPoP keys; distinguish token types and audiences.
2. **Identify architecture:** direct SPA tokens, BFF HttpOnly cookie, native secure storage, or service backend; each has distinct responsibilities.
3. **Define logout scope:** local RP session only, full SSO, single device, full grant, or Client connection; do not conflate action names.
4. **Set logged-out state early:** block new requests/refreshes, use an auth epoch, cancel timers, and ignore results from old requests.
5. **Clean browser credentials:** memory, known `localStorage`/`sessionStorage` keys, IndexedDB/Cache API/service worker per inventory; avoid wiping unrelated storage.
6. **Sync multiple tabs:** BroadcastChannel/storage events are signals only; tabs must purge themselves and revalidate with the backend upon waking.
7. **For BFF:** invalidate session server-side, delete OAuth authorized-client/token records, expire HttpOnly cookies with exact name/path/domain.
8. **Use HTTPS/CSRF:** logout mutations via POST with proper CSRF policy; no GET or unchecked redirect URLs.
9. **Revoke remotely when needed:** RFC 7009 via trusted endpoint, proper client authentication/association, handle timeouts and token families.
10. **Assess JWT/opaque revocation:** RS cache/introspection/denylist/TTL; never claim instant blocking if offline JWTs remain unexpired.
11. **Handle refresh rotation races:** atomically stop session, never store new tokens into an old session, revoke family per policy.
12. **Prevent silent relogin:** cancel pending state/PKCE, disable auto-renew, and choose RP logout vs OP logout appropriately.
13. **Mobile/offline:** secure storage, backup/reinstall, queued jobs, protected pending revocation, and device unlink.
14. **Clean private data:** API caches, offline content, bfcache/Back, other tabs, and downloads where manageable.
15. **Prevent token theft:** XSS/CSRF defense, log redaction, secure transport, refresh rotation, sender-binding if needed.
16. **Verify RS authorization:** trusted issuer, signature/introspection, audience, token type, exp/nbf, scope, tenant, and owner/object checks.
17. **Honest telemetry:** audit local cleanup, remote revoke, AS/RS propagation, errors, and retries without logging raw credentials.
18. **Test failures/races:** many tabs, multiple accounts, offline logout, AS timeout, concurrent refresh, delayed callback, cookie Path mismatch, token replay.

## Takeaways

**Deleting tokens on the client side is a mandatory part of logout, but not the entirety of logout.** SPAs must clean **memory, browser storage, caches/service workers, and tabs**; BFFs must **invalidate server sessions, clear token stores, and expire HttpOnly cookies from the server**; native apps must delete credentials from secure storage and control offline caches. Across all architectures, you must **block new refreshes/token usage, handle races with in-flight requests/callbacks, and prevent unwanted silent relogin**. **RFC 7009 revocation**, **OIDC RP/OP logout**, **token expiration**, and **RS denylist/introspection** are distinct mechanisms that must work together per SLA and threat model. **Deleting local copies does not invalidate already-copied bearer tokens**; the RS still needs issuer, audience, scope, revocation status when required, and **object/tenant authorization**. Only claim the level of logout/revocation that has actually been verified.

### References

- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [OpenID Connect RP-Initiated Logout 1.0](https://openid.net/specs/openid-connect-rpinitiated-1_0.html)
- [OpenID Connect Front-Channel Logout 1.0](https://openid.net/specs/openid-connect-frontchannel-1_0.html)
- [OpenID Connect Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html)
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP — HTML5 Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html)
- [OWASP — OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html)
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- [MDN — Web Storage API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Storage_API)
- [MDN — Broadcast Channel API](https://developer.mozilla.org/en-US/docs/Web/API/Broadcast_Channel_API)
- [MDN — Clear-Site-Data](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Clear-Site-Data)
- [Spring Security Reference — Handling Logouts](https://docs.spring.io/spring-security/reference/servlet/authentication/logout.html)
- [Spring Security Reference — OAuth 2.0 Client](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/index.html)
