# Deleting Tokens on Logout or Revocation

A user clicks **Sign Out** in a sales application. The UI clears the access token from memory and navigates back to the login page. Does a copy of the access token stolen earlier immediately become useless? **Not necessarily.** Deleting a token on the device stops **that device's copy** from continuing to be used. If the token remains valid at the authorization server (AS) or resource server (RS), another copy can still be presented to APIs.

Conversely, when the AS **revokes** a refresh token, the application must not keep the stale refresh token sitting in Keychain, a session store, or browser memory. A safe workflow combines **deleting tokens from storage**, **invalidating server-side credentials/grants/sessions**, **handling unexpired access tokens**, and **ensuring no background task re-mints credentials after logout**.

This lesson belongs to the **Token storage** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. Its objective is designing and testing **token deletion on logout or revocation** across OAuth 2.0/OpenID Connect (OIDC) systems, covering browser BFFs, SPAs, mobile apps, and Java/Spring backends; distinguishing JWTs and opaque tokens, access/refresh/ID tokens, scope, audience, revocation mechanisms, and preventing stolen or replayed tokens.

## 1. "Deleting a Token" Is Not One Single Operation

The single word *logout* can refer to several distinct state changes:

| Action | Where It Happens | What It Actually Achieves | What It Does **Not** Guarantee |
|---|---|---|---|
| **Clear local access token** | Browser memory, mobile app, backend cache | App stops using that local copy to call APIs. | Stolen copies do not automatically expire. |
| **Clear local refresh token** | Client or BFF token store | Client cannot use that copy to request fresh access tokens. | Copied refresh tokens may still work at the AS. |
| **Invalidate app session** | BFF session server and browser cookie | Old cookie/session rejected by backend. | OAuth grants or IdP SSO sessions may stay active. |
| **Revoke token at AS** | OAuth revocation endpoint, grant/token store | AS marks token/grant unacceptable per policy. | Already-issued JWT access tokens may remain valid at self-verifying RSs. |
| **Make RS stop accepting access tokens** | Introspection, denylist, revocation propagation, session checks | Blocks live access tokens received by RS. | Does not purge token copies from logs, backups, or other machines. |
| **Sign out of OIDC session at OP** | OpenID Provider (IdP/OP) and participating RPs | Can end SSO login session per supported protocol. | Does not automatically revoke all OAuth tokens across all APIs. |

Completion criteria must therefore match the **required scope**: signing out on this device, ending the app session, revoking one refresh-token family, or signing out across all devices.

### Distinguishing Access Tokens, Refresh Tokens, and ID Tokens

- **Access tokens** target resource servers matching `audience`, bounded by `scope` and data policies; they may be JWTs or opaque.
- **Refresh tokens** target the **AS token endpoint** to mint fresh access tokens; they typically need strict protection due to extended access capabilities.
- **ID tokens** in OIDC belong to the **client/relying party** to confirm authentication; never send them to APIs instead of access tokens.
- **BFF session cookies** are credentials for the **application session**, not refresh tokens; the backend may hold OAuth tokens linked to that session.

Deleting the wrong credential or wrong storage location can turn a logout button into a mere UI reset that leaves real access intact.

## 2. Threat Model: Copies of a Token Can Exist in Many Places

Suppose `AT-1` and `RT-1` were issued after login. Potential copy locations include:

```mermaid
flowchart TD
    AS[Authorization Server] -->|Issues AT-1 / RT-1| CLIENT[Client or BFF]
    CLIENT --> MEM[Memory / token manager]
    CLIENT --> STORE[Session / secure storage]
    CLIENT -. Unintended leak .-> LOG[Logs / tracing / error reports]
    CLIENT -. Copied .-> ATT[Device or attacker]
    CLIENT -->|AT-1| API[Resource Server]
    ATT -->|Copied AT-1| API
    ATT -->|Copied RT-1| AS
```

A logout routine that only runs `memoryToken = null` **cannot revoke** copies sitting in crash reports or an attacker's hands. When reviewing a design, ask:

1. Which **client, issuer, and grant** were the access/refresh tokens issued for?
2. Are tokens held in the browser, BFF, mobile device, backend servers, multiple tabs, multiple nodes, or workers?
3. Are there **unintended copies** in logs, analytics, backups, clipboards, URLs, or debuggers?
4. How long until expiration? Are they pure **Bearer** tokens or sender-constrained via DPoP/mTLS?
5. Do APIs validate via self-contained JWT checks or **opaque introspection**? Are results cached?
6. Should logout affect **only the current device** or **all related sessions/grants**?

**Foundational principle:** deleting local copies prevents client reuse; **revocation** cuts off credentials still held elsewhere; **audience/scope/resource authorization** limits blast radius while tokens remain unblocked.

## 3. Define the Logout Contract Before Writing Code

Never ship a "Logout" button without defining exact outcomes. Establish one of these levels:

| Logout Level | Example Requirement | Minimum Actions |
|---|---|---|
| **Local sign-out** | "Close the app session on this device." | Wipe local credentials; invalidate current backend session if any. |
| **Logout + revoke current grant** | "This device must no longer refresh tokens." | Clear locally, revoke matching refresh token/grant at AS, handle unexpired access tokens. |
| **Logout all devices** | "Exit every active account session." | Revoke all permitted sessions/refresh grants, coordinating across apps if contracted. |
| **OIDC sign-out** | "End SSO session at the identity provider." | Use OP/RP-supported RP-initiated/back-channel/front-channel logout; still clear app tokens/sessions separately. |
| **Security-incident revocation** | "Token leaked or device stolen." | Rapidly revoke affected credentials/grants/families, coordinate with RSs, audit token usage, preserve logs. |

Multiple actions can happen in one logout flow, yet they are **not equivalent** and need not succeed atomically at the same instant.

### Safe Priority Sequence

1. **Block new work** using the logging-out credential; mark application state `LOGGING_OUT`.
2. **Lock/synchronize the token manager** so in-flight refreshes cannot mint and save new tokens after logout starts.
3. **Request server-side session/grant invalidation** per policy; backend should kill its session immediately even if AS revocation hits network errors.
4. **Wipe all local credentials** from real storage without conditioning cleanup on remote HTTP revocation success.
5. **Cancel or discard results of in-flight requests** so late refresh responses never resurrect deleted tokens.
6. **Update UI** and report the true scope: local cleared, remote revocation confirmed, or pending error handling.

Never let an AS network outage leave the browser holding live credentials and calling APIs. Conversely, **never report "signed out on every device"** when only local cleanup ran or the AS has not confirmed revocation.

## 4. A Logout Flow Across Refresh and Access Tokens

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as Browser / Mobile
    participant B as BFF or Token Manager
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>C: Click Logout
    C->>B: Logout request / block new refreshes
    B->>B: Identify session, grant, and related credentials
    B->>AS: Revoke refresh token if present and supported
    AS-->>B: Revocation result
    B->>B: Invalidate session and delete tokens from managed stores
    B-->>C: Logout status
    C->>C: Clear local credentials / app cookies / UI state
    Note over RS: JWT AT may still be unexpired without a denylist
    C->>RS: Copy of old AT (if someone still holds it)
    RS->>RS: Validate signature/introspection, aud, expiry, and revocation
    RS-->>C: Rejected if RS policy invalidated token
```

This diagram illustrates **contract intent**; revocation and session invalidation may be ordered differently to ensure no new requests fire. In SPAs without a BFF, the client may call the revocation endpoint directly **if the AS permits public clients and required CORS/policies**. With a BFF, the backend normally owns OAuth tokens and invokes revocation so the browser never sees refresh tokens.

Distinguish two events:

- **App logout request succeeded:** proves the BFF session was invalidated and local tokens were wiped.
- **Revocation enforced across all RSs:** requires dedicated mechanics and verification, especially for locally verified JWTs and cached introspection responses.

## 5. Browser BFF: Deleting the Cookie Is Not Enough If the Server Session Lives On

In a **Backend-for-Frontend (BFF)** architecture, the browser carries an application session cookie while the backend holds access/refresh tokens and executes OAuth client logic.

```mermaid
flowchart LR
    WEB[Browser + session cookie] --> BFF[BFF / application backend]
    BFF --> SESSION[(Session store)]
    BFF --> TOKEN[(Authorized-client / token store)]
    BFF --> AS[Authorization Server]
    BFF --> API[Resource Server]
```

A proper logout usually includes:

1. Browser submits a logout request with **CSRF** protection, typically via `POST`.
2. BFF locates the active session and linked authorized clients/tokens.
3. Backend requests the AS to **revoke** refresh tokens or grants if supported by endpoint and policy; handle multiple ASs/clients individually.
4. BFF invalidates the **server-side session**, removes or retires authorized-client state, and stops caches/refreshes from recreating the session.
5. Browser is instructed to clear the **session cookie** and clears authenticated UI state.

### Example Post-Logout Cookie

```http
HTTP/1.1 204 No Content
Set-Cookie: __Host-session=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

This assumes `__Host-session` was **created with `Path=/` and no `Domain`**, matching prefix rules. Cookie deletion must match the original name, path, and domain; keep other flags consistent with policy. If your app uses `JSESSIONID` or another name, delete that exact name.

**Never just run `document.cookie = ...` and treat logout as done.** JavaScript cannot read/overwrite `HttpOnly` cookies directly; the server must send `Set-Cookie` and invalidate the server session. If you only delete the browser cookie while keeping the server session alive, a stolen copy still works.

### XSS, CSRF, and Cookies

- `HttpOnly` limits JavaScript from directly reading cookies, yet **XSS can still invoke APIs within the browser session**.
- Cookies attach automatically per browser rules; enforce **CSRF defense** on sensitive endpoints, including logout if it alters state.
- Use `Secure`, `SameSite`, and tight `Domain`/`Path` bounds; `SameSite` does not replace all CSRF protections.
- Never include refresh tokens in logout JSON responses for the browser "to delete itself."

A BFF's strength is that browser JavaScript **never touches** OAuth refresh tokens directly in standard designs, curbing XSS extraction. Still, the backend must protect its token store and sessions properly.

## 6. SPA: Deleting Tokens from Memory and Persistent Storage

A **single-page application (SPA)** without a token-mediating backend may hold access tokens and, if allowed by the AS, refresh tokens in the browser. Because JavaScript is not a trusted secret store, **avoid persisting long-lived refresh tokens in `localStorage`** whenever safer alternatives exist.

On logout, inspect everywhere tokens may reside:

- Tokens in **memory variables**, state stores, query caches, global singletons.
- Legacy entries in `sessionStorage`, `localStorage`, or IndexedDB left by older app versions.
- **Service workers** or web workers holding token state if used by the architecture.
- Other same-origin tabs running separate token managers, pending refreshes, or background polling.
- HTTP clients/interceptors caching prebuilt `Authorization` headers.

Example **demonstrating local cleanup only**:

```javascript
let accessToken = null;
let refreshToken = null; // Persistent storage not recommended by default.
let sessionGeneration = 0;

function clearLocalSession() {
  sessionGeneration += 1; // Stale async responses must never re-save tokens.
  accessToken = null;
  refreshToken = null;

  // Clean up legacy keys if older app versions used these stores.
  sessionStorage.removeItem("legacy_access_token");
  localStorage.removeItem("legacy_refresh_token");

  // Broadcast state signal only; NEVER send tokens over the channel.
  const channel = new BroadcastChannel("app-auth-state");
  channel.postMessage({ type: "LOGOUT" });
  channel.close();
}
```

This snippet is **insufficient for safe logout**: it does not call AS revocation, clear IndexedDB/service-worker state, cancel in-flight requests, provide fallbacks where `BroadcastChannel` is unsupported, or verify `sessionGeneration` when receiving refresh responses. The `legacy_*` names only illustrate cleaning up historical data—**not advice to start storing refresh tokens in `localStorage`**.

### Preventing Token "Resurrection" via Async Requests

Example:

```text
09:00:00  Refresh request A starts using RT-1.
09:00:01  User logs out; app clears tokens.
09:00:02  Refresh response A returns AT-2, RT-2.
09:00:03  Stale token manager saves AT-2, RT-2 back into memory/storage.
```

Without **generation/version checks, cancellation, or concurrency coordination**, tokens can reappear after logout. Mark the session ended and reject **all async responses belonging to prior generations**. Across tabs, broadcast credential-free logout events and sync state; never assume every tab receives broadcasts if frozen, offline, or closed.

## 7. Native Mobile: Deleting Tokens from OS Storage

iOS/Android apps are typically **public clients**, requiring Authorization Code + PKCE via an external user agent and never embedding client secrets in APKs/IPAs. Refresh tokens belong in OS secret storage, never plaintext files/preferences.

### iOS Keychain

An app storing refresh tokens in Keychain must pass **the same matching attributes** used during creation to delete the item.

```swift
import Foundation
import Security

func deleteRefreshToken(account: String) -> OSStatus {
    let query: [String: Any] = [
        kSecClass as String: kSecClassGenericPassword,
        kSecAttrService as String: "com.example.orders.refresh",
        kSecAttrAccount as String: account
    ]
    return SecItemDelete(query as CFDictionary)
}
```

This illustrates **deleting a Keychain entry by service/account**, not a complete logout flow. Real code must handle `errSecSuccess`, `errSecItemNotFound`, and OS errors, plus multi-account isolation, access groups, device state, and backup policies. Avoid overly broad delete queries that accidentally wipe other accounts' credentials.

**Never guarantee "physical erasure of every byte"**: OS internals, flash wear-leveling, backups, or snapshots behave differently. The decisive OAuth guarantee is **server-side revocation at the AS when needed**, not local deletion alone. Options like `ThisDeviceOnly` reduce credential migration via backups at the trade-off of requiring re-login on device restore.

### Android Keystore and Encrypted Storage

Android Keystore manages cryptographic keys; apps typically store refresh tokens as ciphertext in app-private storage decrypted with a Keystore key when needed. On logout:

1. Stop token refreshes and related background tasks.
2. Delete the ciphertext/metadata entry matching the exact account and environment.
3. Where appropriate, **delete or invalidate the encryption key** dedicated solely to that token/session so old ciphertext becomes undecryptable.
4. Account for backups/restores and synced files; never assume wiped data cannot reappear from external backups.
5. Call AS revocation per policy; if the device is offline, handle delayed revocation and report actual status accurately.

**Important warning:** if a Keystore key is shared across multiple accounts or records, deleting that key breaks unrelated data. Design key lifecycles and deletion scopes upfront. Never assume Keystore is always hardware-backed or immune on rooted/jailbroken devices.

### Mobile Background Tasks and Multi-Account Apps

- Clear tokens from both memory **and** secure storage, not just UI variables.
- Cancel background syncs, job queues, push-triggered refreshes, and uploads using the signed-out account's credentials.
- Use token-manager locks/versions so late-finishing requests cannot write tokens post-logout.
- Delete only credentials tied to **issuer + client + account + environment**, preserving other accounts in multi-account apps.
- When revoked server-side (e.g., remote wipe), detect the signal or `invalid_grant` on next refresh/check and purge local credentials.

## 8. RFC 7009: Token Revocation Is a Server-Side Step

**OAuth 2.0 Token Revocation** (RFC 7009) defines an endpoint for clients to ask the AS to invalidate an issued token. This is vital for **refresh tokens**, which can otherwise mint repeated access tokens.

Example confidential client/BFF calling the revocation endpoint:

```http
POST /oauth2/revoke HTTP/1.1
Host: id.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic CLIENT_AUTH_PLACEHOLDER

token=REFRESH_TOKEN_PLACEHOLDER&token_type_hint=refresh_token
```

Values in this snippet **are placeholders only**, not real tokens or secrets. `token_type_hint` is only a hint, **not a trusted basis** for the AS to skip verifying the token's actual type. Clients must authenticate or be identified appropriately per client type and endpoint policy; always use TLS and never pass credentials in URL query strings.

Key details to understand:

- Per RFC 7009, an AS **must support revoking refresh tokens** and **should support revoking access tokens** within standard scope; exact behavior, token types, and cross-token linkage depend on the AS.
- The AS typically returns **HTTP 200** for valid revocation requests—even if the token does not exist or is already invalid—to prevent token-status probing.
- A 200 response **does not mean** every JWT access token issued under that grant is instantaneously rejected by every RS.
- An AS may link or separate revocation across tokens and grants; **clients must verify exact AS behavior**, never assuming revoking an access token revokes its refresh token, or vice versa.
- If the AS does not support revoking a specific token type, it may return `unsupported_token_type` per spec.
- On network errors/timeouts, the client **cannot tell whether the AS processed the request**. Perform local cleanup, record unconfirmed remote state, and apply bounded retries per policy.

### HTTP 200 Does Not Prove System-Wide Enforcement

A successful AS response confirms **revocation was processed at the AS** per contract. Enforcement at Resource Servers still depends on how each RS validates tokens (local JWT vs. opaque introspection), caching, denylists, and access token lifetimes. If your product promises "no API accepts old tokens right after logout," build and test **matching RS enforcement**, not merely the revocation call.

## 9. JWT Access Tokens: Why Can They Still Work After Logout?

A **self-contained JWT access token** is verified locally by a Resource Server using signature, issuer, `aud`, `exp`, `nbf`, token type, and scope. When the AS revokes a refresh token, the RS learns about it only if additional state coupling exists.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant RS as JWT Resource Server
    C->>AS: Revoke refresh token
    AS-->>C: 200 (AS processes revocation)
    C->>RS: Copy of old unexpired access JWT
    RS->>RS: Verify signature, iss, aud, exp
    Note over RS: No denylist / grant state lookup
    RS-->>C: May still allow within scope and policy
```

This follows directly from **stateless verification without revocation state**. To stop access tokens before `exp`, systems can choose:

| Mechanism | How It Reduces Risk | Trade-Offs |
|---|---|---|
| **Short-lived access tokens** | Shrinks the window where old tokens remain valid. | Not instantaneous; increases refresh frequency. |
| **Token denylist** | RS checks a list of revoked tokens before allowing access. | Needs distributed state, cache/TTL bounds, and high availability. |
| **Token version / session version** | Compares token version claim against current version from authority. | Adds lookup/caching and per-user/grant versioning policy. |
| **Introspection / live JWT state check** | Verifies active status with AS or state service. | Adds latency and AS dependency; caches can lag. |
| **Event propagation** | Pushes revocation events to RS/gateways to update denylists/caches. | Requires delivery guarantees, failure handling, and eventual consistency bounds. |

When keying a denylist by `jti`, ensure `jti` comes from a **verified JWT**, scoped by issuer and token profile, and guaranteed unique per contract. You can store a protected HMAC reference or `iss + jti` per design, retaining entries only until token expiration plus clock-skew buffer. Never log raw bearer tokens as lookup keys.

**Never treat signing-key rotation and individual token revocation as the same operation.** Rotating/removing a signing key invalidates many unrelated valid tokens; reserve that for security policy demands or key compromises.

## 10. Opaque Access Tokens: AS State vs. RS Caching

**Opaque tokens** are typically unpredictable reference strings; RSs can call **RFC 7662 Token Introspection** on a trusted AS to check whether a token remains `active`.

Before revocation:

```json
{
  "active": true,
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1795410900
}
```

After revocation per AS policy:

```json
{
  "active": false
}
```

**HTTP 200 from an introspection endpoint does not mean `active=true`.** The Resource Server must parse the response properly, verify the introspection source, audience, scope, token type, data permissions, and active flag.

### The Trap: Caching `active=true`

If an RS caches introspection results for 60 seconds and the AS revokes a token at T, the RS may continue honoring the cached `active=true` response until T+60 (without active invalidation). To shorten lag:

1. Set cache TTLs aligned with risk and **never exceeding remaining token lifetime**.
2. Actively purge/invalidate cache entries upon trusted AS revocation events.
3. For extra-sensitive operations, perform fresh introspection or live session/permission checks at execution time.
4. When the AS is unreachable, never **default to `active=true`**; use verified unexpired caches only if policy explicitly allows, otherwise fail closed.
5. Monitor event queues, cache staleness, timeouts, and revoke-to-enforcement latency.

An `active=false` or expired token must never be resurrected by stale cache records. Nor should `aud`/`scope` checks be skipped merely because the AS returned `active=true`.

## 11. Revoking Refresh Tokens and Token Families

Refresh tokens often enforce **rotation**: each successful refresh mints a fresh refresh token and marks the previous one spent. A chain such as `RT-1 → RT-2 → RT-3` belongs to one **token family** bound to a grant/session.

```mermaid
flowchart LR
    RT1[RT-1 spent] --> RT2[RT-2 spent]
    RT2 --> RT3[RT-3 active]
    RT3 -->|Logout / security revoke| R[Family revoked]
```

On logout, clearly determine:

- Should only the **current** refresh token be revoked, or the entire AS-tracked **grant/family**?
- Are previously issued access tokens still unexpired?
- Does the same user have multiple devices/sessions under **separate families**?
- Could an in-flight refresh request mint the next RT right during logout?
- If reuse of an older token is detected, does the AS revoke the entire family and force re-authentication?

A public client receiving refresh tokens must implement **rotation or sender constraint** protections per OAuth 2.0 Security Best Current Practice (RFC 9700) suited to the system.

**Notable race:** a refresh using RT-2 starts right before logout; the response returns RT-3 after the app deleted RT-2. If the client saves RT-3 from the late response, credentials **resurrect**. Enforce client token-manager state/generation guards and, on the AS, ensure revocation covers the grant/family cleanly with transactional/idempotent handling to avoid unintended windows.

Never weaken reuse detection by letting spent tokens keep minting new tokens indefinitely. Any network-retry overlap mechanisms must be tightly bounded and distinguish network drops from replay attacks where feasible.

## 12. App Logout Differs from OIDC Single Sign-Out

In OIDC, **RP-initiated logout** can redirect the client to the OpenID Provider's (OP) logout endpoint to close the OP SSO session when supported. Some systems also deploy **Front-Channel Logout** or **Back-Channel Logout** to notify relying parties (RPs) when a session ends.

Keep three scopes separate:

| Scope | Example | Requires Separate Handling |
|---|---|---|
| **Application session** | `__Host-session` cookie in the sales app. | Destroy backend session and clear cookie. |
| **OAuth grants/tokens** | App refresh token, access token for Orders API. | Revoke at AS; address access JWTs/opaque tokens and RS caches. |
| **OP/SSO session** | User's login session at the IdP. | OIDC logout protocol when supported and configured. |

Revoking only the refresh token can leave the browser's OP SSO session **still signed in**. Logging out only at the OP can leave APIs accepting unexpired access JWTs unless additional state checks exist.

### "Log Out of All Devices" Is a Different Contract

Implementing this securely requires enumerating or indexing all **app sessions**, **token families/grants**, and **resource servers** involved, with authorization to revoke across the account/device scope. Never simply clear credentials on the requesting device.

When building "logout all," test **other online devices**, offline devices, multiple BFF instances, multiple AS nodes, and API caches. Never claim global logout is active if RSs still accept access JWTs until `exp` by design.

## 13. Backend/Token Store: Purging Data Without Losing Audit Trails

In a BFF or backend OAuth client, tokens can live in:

- Spring Security's `OAuth2AuthorizedClient` repository/store or custom tables.
- Session stores, distributed caches, secret vaults, encrypted databases.
- Backend node memory, token managers, job queues, or background workers.
- Backups, snapshots, logs/tracing, audit histories.

**Logical deletion from active token stores** matters, yet never equate it with "every physical copy on every medium vanished instantly." Backups/WORM storage and compliance retention have independent lifecycles; audit records must use **safe reference identifiers**, never keeping raw refresh tokens for investigations.

Example state to manage:

| Field | Purpose |
|---|---|
| `issuer` + `client_id` + `principal_ref` | Distinguishes AS/client/account. |
| `session_id` or `grant_ref` | Defines logout/revocation scope. |
| `token_digest` / token reference | Lookup and correlation without logging raw tokens. |
| `expires_at`, `revoked_at` | Lifecycle/TTL state. |
| `token_family_ref` | Links rotations or grant revocation. |
| `policy_version`, `audit_id` | Investigates decisions and revocation triggers. |

If the AS/application **stores only a token digest** without retaining the original value, a client backend might **not be able to call RFC 7009 with the raw token**. In that case, support grant/session-based revocation APIs offered by the AS, or keep tokens in a controlled encrypted store so they can be revoked before deletion. Never log raw tokens "so we can revoke them later."

### Destroying Encrypted Data and Secrets

**Crypto-erasure** works when each data partition uses a dedicated encryption key and destroying that key renders old ciphertext undecryptable. Account for shared keys, backups, snapshots, HSM/KMS retention, and legal policies. Never claim a DB `DELETE` or browser `removeItem` physically overwrites every byte.

## 14. Java/Spring Security: Separating Local Cleanup from Remote Revocation

In server-side Spring Security apps, OAuth client state is commonly managed via `OAuth2AuthorizedClientRepository` (bound to HTTP requests/sessions) or an equivalent service/store. Removing authorized-client state **does not automatically call the revocation endpoint**.

Example `LogoutHandler` performing local cleanup for an app's client registration:

```java
// Spring Security servlet: component example, not a standalone class.
@Bean
LogoutHandler clearAuthorizedClient(
        OAuth2AuthorizedClientRepository authorizedClients) {

    return (request, response, authentication) -> {
        if (authentication != null) {
            authorizedClients.removeAuthorizedClient(
                "orders-client",
                authentication,
                request,
                response
            );
        }
    };
}
```

When integrating, register the handler in the logout chain alongside **session invalidation**, cookie deletion, CSRF protection, and handling for multiple client registrations. More importantly, this snippet only **deletes local authorized-client state**; **it does not revoke the refresh token at the AS**. To revoke remotely, retrieve credentials from the permitted store **before deletion**, call the endpoint per policy, and handle unconfirmed status safely. Never transmit secrets to the browser.

### Logout Orchestration Service Pattern

```java
// Pseudocode: interfaces below are application-defined.
// Not runnable Spring Security APIs verbatim.
public LogoutResult logoutCurrentSession(SessionId sessionId) {
    sessionCoordinator.blockNewRefresh(sessionId);

    RevocationCandidate candidate =
        tokenStore.readRevocationCandidate(sessionId);

    // App session invalidation must take effect even if AS fails.
    sessionStore.invalidate(sessionId);

    RevocationResult remote = RevocationResult.NOT_APPLICABLE;
    if (candidate != null) {
        remote = revokeClient.requestRevocation(candidate);
    }

    tokenStore.removeAuthorizedClientData(sessionId);
    audit.recordWithoutCredentials(sessionId, remote);

    return LogoutResult.localClosed(remote);
}
```

This conceptual pattern clarifies **responsibilities**, not cross-system atomicity. If the AS times out, do not promise every grant is revoked. Protected retry/outbox patterns can handle follow-up revocation if needed, carefully weighing **how secret tokens are stored for retry** and retention TTLs; if raw tokens are gone, do not pretend raw-token revocation can still run. Multi-node systems require locks/transactions so one node does not log out while another refreshes and re-creates tokens.

### Watch the Logout Ordering

Reading tokens after deleting the repository or after `Authentication` has been cleared from the context may leave no credentials left to revoke. Conversely, calling the AS over HTTP and **skipping** local session invalidation when the AS errors creates a dangerous window. Separate the order cleanly:

- Gather revocation references/credentials tightly scoped in privilege and time.
- Block new credential use and **invalidate the local session immediately**.
- Call AS revocation and record the actual result.
- Delete or destroy tokens in managed stores without retaining raw tokens in logs.

Never treat a handler completing without exceptions as proof that **every node and every API** updated its state.

## 15. Post-Logout Race Conditions

### Late Refresh Response

```text
T0  Refresh request for RT-1 is sent.
T1  User logs out, deletes local RT-1.
T2  AS returns access token AT-2 and refresh token RT-2.
T3  Stale callback persists AT-2 / RT-2 if no generation guard exists.
```

**Solution:** track session generations, block new refreshes once logout starts, and discard responses belonging to prior generations; the AS should bind refresh tokens to grants/families and handle revocation consistently. Client-side guards only stop saving credentials **on the client**; they do not prove the AS invalidated the fresh token.

### In-Flight API Requests

An API request carrying an access token sent before logout may arrive at the RS before or after revocation runs. For highly sensitive actions, define explicit **validity cutoffs** and server-side enforcement order rather than merely aborting `fetch` or closing the screen.

### Multiple Tabs, Devices, and Nodes

- **Multi-tab SPA:** every tab holding its own state/token cache must receive logout signals or observe invalidation; never broadcast raw tokens via `BroadcastChannel`.
- **Multi-node BFF:** server-side sessions and authorized-client state must be shared or consistently invalidated; token refreshes require single-flight/locking.
- **Mobile background jobs:** cancel account-scoped sync schedules; process revocation status once back online.
- **Multiple devices:** signing out device A does not implicitly delete device B's tokens unless "logout all" is invoked at the AS/app.

Define "logout complete" clearly enough that testers know **which components must have stopped accepting credentials**.

## 16. Server-Triggered Revocation: How Should Clients Clean Up Locally?

Not every revocation starts from a device's logout button. An AS or administrator may revoke grants upon device loss, password change, or privilege downgrade.

Clients may detect this via:

- Token refresh endpoint returning `invalid_grant`.
- APIs returning token-invalid errors (e.g., `401 invalid_token`) after AS revocation or expiration.
- BFF receiving a trusted signal from the session/IdP system or checking grant status.
- Mobile apps receiving security notifications, then verifying with backend/AS per policy.

Once the client learns credentials are invalid:

1. Stop auto-refresh loops; **never retry infinitely** with a revoked refresh token.
2. Immediately invalidate local session/token manager state and wipe credentials from real storage.
3. Cancel/purge background jobs using old credentials; wipe account-scoped sensitive data caches if needed.
4. Route the user through a proper authorization flow if required; never reuse stale ID/refresh tokens.
5. Distinguish **transient network errors** from `invalid_grant`: timeouts do not prove revocation, whereas valid AS grant errors require stopping credential use.

Never wipe another account's data just because one account was revoked. For apps supporting multiple issuers/tenants, scope storage keys by issuer + client + account + environment.

## 17. Incident Response: Deleted Locally, Yet Stolen Beforehand

If an attacker already copied `RT-1`, calling `localStorage.removeItem(...)`, `SecItemDelete(...)`, or deleting a BFF token-store row **cannot retrieve their copy**. You must:

1. **Stop the leak source:** scrub logs, tracing, crash reports, query params; tighten read/propagation permissions for credential copies.
2. **Determine scope:** identify issuer, client, grant/token family, device, audience, scope, lifetime, and affected resource servers from trusted records.
3. **Revoke at the AS:** refresh token/grant/family and access tokens if supported.
4. **Enforce at RSs:** assess JWTs until `exp`, denylists, introspection caches, session-version checks, or matching controls.
5. **Audit history:** review `PERMIT` decisions and actual business actions executed, not merely `401`/`403` counts.
6. **Recover:** initialize fresh sessions, force risk-based reauthentication, review related permissions/credentials, assist affected users, and notify per organizational policy.

**Audience and scope limit blast radius without replacing revocation.** A token restricted to `aud=orders-api` and `scope=orders.read` will be rejected by a payments API, yet the holder can still read authorized data at Orders API while the token remains valid.

Sender-constrained tokens such as DPoP/mTLS reduce off-device replay of raw token strings, yet **do not replace incident response** if bound keys are stolen or client runtimes compromised.

## 18. Auditing and Privacy During Logout/Revocation

A useful audit event records:

| Field | Purpose |
|---|---|
| `event_id`, `trace_id` | Correlates operations across app, AS, and services. |
| `occurred_at`, `service` | Timestamp and emitting service in UTC. |
| `principal_ref`, `issuer`, `client_id` | Identifies subject and verified issuer/client. |
| `session_ref`, `grant_ref`, `token_family_ref` | Defines logout/revocation scope via protected references. |
| `event_type` | `LOCAL_SESSION_CLEARED`, `REVOCATION_REQUESTED`, `REVOCATION_ACKNOWLEDGED`, `REUSE_DETECTED`, etc. |
| `result`, `reason_code`, `policy_version` | Distinguishes real outcomes, network failures, admin revokes, security incidents. |
| `enforcement_state` | Where evidenced: whether RSs invalidated denylists/caches. |

**Never record** raw access tokens, refresh tokens, ID tokens, session cookies, `Authorization` headers, client secrets, DPoP private keys, or unnecessary JWT payloads. If token-level correlation is needed, derive a token reference/HMAC using a protected key—never store raw credentials in audits.

**Never collapse distinct outcomes into "logout success"** when operations need to know real security coverage. For example, `LOCAL_SESSION_CLEARED` may succeed while `AS_REVOCATION_TIMEOUT` must be recorded separately for follow-up. Lock down audit store permissions, retention, and integrity so audits never become a new token leak source.

## 19. Common Design Mistakes

| Mistake | Consequence | Proper Design |
|---|---|---|
| Clearing tokens only from UI memory. | Copies in storage/workers/other tabs remain usable. | Clean all stores/token managers, block refreshes, and revoke at AS when needed. |
| Deleting only the browser cookie. | Backend session or OAuth grant can stay alive. | Invalidate server-side sessions and handle grants/tokens separately. |
| Revoking only refresh token while promising access JWTs stop immediately. | Self-verifying RSs may accept JWTs until `exp`. | Configure denylists/introspection or document exact validity window. |
| Deleting raw token before remote revocation can run. | Loses the credential needed for the revocation endpoint. | Collect and protect revocation candidates first under a controlled lifecycle. |
| Letting AS revoke timeouts keep local tokens alive. | Client keeps using credentials. | Make local cleanup independent of remote success; track unconfirmed remote state. |
| Getting HTTP 200 from revoke and claiming "logged out everywhere." | Overstates enforcement coverage. | Verify actual grants/sessions/RSs/caches across the target scope. |
| Failing to lock refreshes during logout. | Fresh access/refresh tokens can overwrite deleted state. | Generation/epoch guards, single-flight, CAS/transactions, discard stale responses. |
| SPA wipes `localStorage` yet leaves tokens in memory/Service Worker. | Credentials stay live and keep calling APIs. | Clean every layer, manage background tasks and multiple tabs. |
| Mobile clears UI state without deleting Keychain/Keystore-backed data. | Device retains usable refresh tokens. | Delete credentials scoped to account/issuer and stop background jobs. |
| Wiping too broadly across all accounts. | Other users lose sessions/data or suffer security mix-ups. | Scope storage keys by account/client/issuer/environment. |
| Logging raw tokens to debug revocation. | Log store becomes a stolen-token repository. | Log safe references and reason codes only. |
| Assuming `active=true` or valid signature stays valid post-logout. | Ignores revocation state, aud/scope/tenant rules. | Combine validation, live state, and mandatory authorization. |

## 20. Testing Matrix for Token Deletion and Revocation

Assume 10-minute access JWTs, refresh token rotation, BFF or mobile clients per flow, and Orders API requiring audience `orders-api` and scope `orders.read`.

| ID | Scenario | Expected Test Outcome |
|---|---|---|
| L01 | User logs out of BFF. | Server session invalidated; cookie deleted with matching path; authorized-client repository holds no usable credentials. |
| L02 | Browser clears cookie, copied session ID replayed. | Session backend rejects old cookie. |
| L03 | Cross-site logout CSRF attempt. | Endpoint rejects per CSRF/Origin policy. |
| L04 | SPA logout with tokens in memory and legacy storage. | All managed locations wiped; no new tokens reappear. |
| L05 | Tab A logs out while Tab B is open. | Tab B receives signal/detects invalidation and stops using old session. |
| L06 | Refresh response arrives after logout. | Response discarded; AT/RT not saved. |
| L07 | Two BFF nodes share sessions. | Session/token invalidation applies across all nodes per policy. |
| L08 | Mobile logs out with background sync scheduled. | Jobs using old credentials stopped/invalidated. |
| L09 | iOS deletes Keychain token for account A. | Account A's token removed; account B's token untouched. |
| L10 | Android deletes ciphertext and dedicated token key. | Account's credentials unusable; shared keys not deleted accidentally. |
| L11 | AS returns HTTP 200 on refresh token revocation. | Recorded that AS processed request; does not assume all JWT ATs are dead. |
| L12 | AS returns HTTP 200 for non-existent token. | Client handles cleanly without inferring token existence from response. |
| L13 | Revocation endpoint times out. | Local logout still succeeds; remote state recorded unconfirmed. |
| L14 | Unexpired JWT access token without denylist. | Docs/tests reflect RS may still accept token; never falsely claim instant revocation. |
| L15 | Verified JWT token placed on denylist. | RS rejects even before `exp`. |
| L16 | Opaque token returns `active=false` post-revoke. | RS rejects. |
| L17 | Cached `active=true` opaque token post-revoke. | Tests measure acceptance lag per TTL/invalidation without false real-time claims. |
| L18 | RT-1 rotated to RT-2; logout occurs while refresh in flight. | AS/client prevent new RT from unintentionally reviving grant/session. |
| L19 | Token revoked from admin panel while mobile is offline. | On next online refresh/check, app detects state and clears local tokens per policy; never claims instant offline wipe. |
| L20 | "Logout all devices" with two online, one offline. | Scoped sessions/grants revoked, RS enforces properly, offline device rejected on reconnect. |
| L21 | App logout while OP SSO session remains active. | App logout not confused with OP logout; OIDC logout tested separately if required. |
| L22 | OP logout while RS JWT remains unexpired. | Identifies live-token window if extra state checks are absent. |
| L23 | Leaked access token scoped only to `orders.read`. | Payments API rejects wrong audience; Orders API still checks revocation + owner/tenant. |
| L24 | Post-logout token strings appear in logs/traces. | Redaction test fails and requires root-cause remediation. |
| L25 | Client refresh receives `invalid_grant`. | Stops infinite retries, clears local tokens, routes to re-login when appropriate. |
| L26 | Service-account token unrelated to user logout. | Unrelated independent client/grant credentials are not accidentally deleted. |

### Do Not Confuse Local Tests with Server-Enforcement Tests

- **Token manager unit tests** prove local state/async responses are discarded after logout, not that the AS revoked anything.
- **BFF/mobile integration tests** verify cookies, session stores, secure storage, and calls to the revocation endpoint.
- **RS integration tests** must verify whether old access tokens remain accepted post-revocation, covering JWTs, opaque tokens, and caches.
- **End-to-end "logout all" tests** require multiple clients/devices/sessions, not one single tab.
- When mocking the AS, simulate **HTTP 200 for non-existent tokens**, timeouts, `unsupported_token_type`, and token family updates per contract.

## 21. Learning Scenarios

### A. Cleared localStorage, Yet Requests Still Succeed

An SPA deletes `localStorage["access_token"]` on logout. Earlier, an attacker copied the access JWT. The JWT is unexpired, and the resource server checks only signature and `exp`.

**Question:** Does logout prevent the attacker's copy from calling the API?

> **No.** Local deletion does not invalidate copied tokens. Stopping tokens before `exp` requires RS-side revocation/denylist/state checks. Without them, document the remaining exposure window.

### B. Refresh Token Revoked, Yet Stale Response Saves New Token

An app has an in-flight refresh request when the user logs out. The refresh callback arrives late and writes the new access token to storage.

**Question:** Where is the bug?

> In **token lifecycle coordination**: missing lock/generation guard, failure to block refreshes, and/or revocation scope not covering the grant/token family properly. Both client state and AS handling need protection.

### C. BFF Deletes Cookie, Yet Backend Session Lives On

A copied cookie is sent from another machine post-logout, and the backend still accepts the session ID.

**Question:** Is deleting the browser cookie enough?

> **No.** The backend must invalidate the server-side session. A cookie is just the credential copy on the current device; clearing it never deletes stolen copies.

### D. Opaque Token Revoked, Yet API Accessible for Tens of Seconds

The AS already returns `active=false` on fresh introspection, yet the API uses a cached `active=true` entry.

**Question:** Can you claim "revocation takes effect instantaneously"?

> **No**, unless the API enforces invalidation/consistency bounds meeting that SLA. Quantify cache TTLs and AS-to-RS propagation lag, especially on sensitive APIs.

### E. One Account Across Three Devices

A user logs out on phone A while laptop B stays active and phone C is offline.

**Question:** Should all refresh tokens sharing `sub` be deleted automatically?

> **Not by default.** Scope depends on "log out this device" vs. "log out all." The AS should track grants/sessions/families per device or client and apply exact revocation scopes. Under "logout all," C will be rejected on next contact if controls are properly applied.

### Self-Assessment Questions

1. How do **local deletion**, **server revocation**, and **resource-server enforcement** differ?
2. Why does clearing an access token from RAM not stop someone who already copied the Bearer token?
3. What actions must deleting an `HttpOnly` cookie trigger on both the browser and the server?
4. Why can an SPA "resurrect" a token after logout if a refresh response arrives late?
5. What risks do iOS Keychain and Android Keystore reduce, and why is revocation still needed?
6. Does RFC 7009 returning HTTP 200 guarantee every JWT access token is rejected immediately?
7. How does introspection caching affect revocation latency for opaque tokens?
8. When does OIDC logout differ from revoking an OAuth grant?
9. How do you test "logout all devices" instead of only "logout current tab"?
10. What should be recorded in audit logs without leaking tokens or secrets?

## 22. Key Takeaways

- **Local token deletion is not issued-token revocation.** Copies on another device or in an attacker's hands can still be presented while valid.
- **Logout must define an explicit scope**: current device, BFF session, OAuth grant/token family, all devices, or OIDC SSO session.
- **Browser BFFs** must invalidate server-side sessions and authorized-client state, clear cookies properly, and enforce CSRF protection; **SPAs** must clear memory/storage/tabs/workers and discard late refresh responses.
- **Mobile apps** must remove credentials from Keychain/Keystore-backed storage and manage backups, background tasks, and multi-account isolation—not merely reset UI state.
- **RFC 7009** asks the AS to revoke tokens; a 200 response does not replace enforcement verification across resource servers.
- **Self-contained JWTs** may remain valid until `exp` without extra revocation state; **opaque tokens** stop on fresh introspection yet can be delayed by caches.
- **Refresh token rotation/token families** require race coordination and proper revocation policies so new tokens are never minted post-logout.
- **ID tokens, access tokens, refresh tokens, and session cookies serve different roles.** Audience/scope and object-level authorization must still be enforced at APIs.
- **Never log raw tokens**, never promise instant revocation without real enforcement, and test local cleanup, AS state, and every RS together.

### Authoritative References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens, refresh tokens, token endpoint, and grants.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint, token hints, and HTTP responses.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): opaque token status and `active`.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer tokens, `invalid_token` errors, and transmission methods.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519) and [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): `exp`, `aud`, access-token claims, and validation.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): refresh token rotation, privilege bounds, and mitigating token theft/replay.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449) and [RFC 8705 — OAuth 2.0 Mutual-TLS](https://www.rfc-editor.org/rfc/rfc8705): sender-constrained access tokens.
- [OpenID Connect RP-Initiated Logout 1.0](https://openid.net/specs/openid-connect-rpinitiated-1_0.html) and [OpenID Connect Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html): OIDC sessions and OP/RP logout where supported.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) and [OWASP OAuth2 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): sessions, token storage, logout, and risk reduction.
- [Apple Keychain Services](https://developer.apple.com/documentation/security/keychain_services) and [Android Keystore system](https://developer.android.com/privacy-and-security/keystore): storing and deleting mobile credentials.
- [Spring Security — OAuth2 Client Core](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/core.html) and [Spring Security Logout](https://docs.spring.io/spring-security/reference/servlet/authentication/logout.html): authorized-client state, logout handlers, and app sessions.
