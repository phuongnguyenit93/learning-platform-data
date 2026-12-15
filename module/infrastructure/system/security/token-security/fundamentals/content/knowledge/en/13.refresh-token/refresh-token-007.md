# Refresh Tokens in Browsers and Mobile Apps

A user logs into an order management application at 09:00. The **access token** expires after 10 minutes, yet the user can keep working because the app requests a new token. Behind this experience is typically a **refresh token**: a credential that can outlive the access token and is sent to the **authorization server**, never to business APIs.

What happens if a refresh token leaks via XSS in a browser, a mobile device backup, or logs? An attacker can attempt to obtain **many new access tokens**, making the impact last longer than exposing a single short-lived access token. Protecting refresh tokens therefore requires evaluating **client type, storage mechanism, lifetimes, rotation, revocation capability, and replay signals**.

This lesson belongs to the **Refresh token** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. The content focuses on **browser and mobile** applications in OAuth 2.0/OpenID Connect (OIDC), distinguishing JWT/opaque tokens, access/refresh/ID tokens, claims–scope–audience validation, storage safety, and practical deployment patterns.

## 1. What is a refresh token and what is it not?

A **refresh token** is a credential issued by an authorization server (AS) to a client to request new access tokens when needed, within the bounds of the authorization grant and AS policy. An AS **may choose not to issue a refresh token** for a flow or client type; there is no rule that every login must receive a refresh token.

| Token type | Intended recipient | Purpose | Typical lifetime/characteristics |
|---|---|---|---|
| **Access token** | Resource server (API), matching audience | Call APIs with granted scopes/permissions | Typically short-lived; can be JWT or opaque |
| **Refresh token** | Authorization server, token endpoint | Request new access tokens, optionally with successor refresh token | Typically longer-lived; may be an opaque/reference token |
| **ID token** (OIDC) | Client/relying party | Confirm authentication outcome and identity info | Typically a JWT; **never** used to call APIs |
| **BFF session cookie** | Application backend managing sessions | Links browser to server-side session | Distinct from a refresh token, though the backend may keep refresh tokens in the session |

For example, resource server `orders-api` has audience `orders-api` and requires scope `orders.read`. The client **must not send the refresh token** in `Authorization: Bearer` to call `orders-api`. It must use the refresh token at the **AS token endpoint**, receive a **new access token intended for the API**, and then call the API with the access token.

A refresh token may be represented as an opaque string or another AS-protected format. **Format does not dictate purpose**: a refresh token that looks like a JWT still must never be used as an ID token or access token. Specifically, clients must not decode a token and alter `exp`/`scope` themselves to treat it as a new token.

## 2. Why are refresh tokens hard to protect in browsers and mobile apps?

In the OAuth 2.0 model, **confidential clients** and **public clients** must be distinguished:

- **Confidential client:** capable of protecting its own client credentials, such as a backend running on servers operated by the organization.
- **Public client:** cannot reliably keep a client secret hidden from whoever controls the client device/program. JavaScript SPAs in browsers and native mobile apps typically fall into this group.

A client secret embedded in an APK/IPA bundle or JavaScript code **does not make the app a confidential client**. It can be extracted. **PKCE** protects the authorization code in the Authorization Code flow, yet **does not turn a public client into a confidential client** and does not by itself stop replay of an already-stolen refresh token.

| Context | Key risks | Primary defenses |
|---|---|---|
| **Pure JavaScript browser SPA** | XSS, dependency/supply-chain attacks, malicious extensions, JS-readable storage, multi-tab refresh races | Avoid persistent storage when possible, rotation/sender constraint, CSP, XSS prevention, concurrency control |
| **Browser with BFF** | Session hijacking, CSRF, backend bugs, server-side logs or refresh token stores | Secure session cookies, CSRF defense, server-only tokens, session management |
| **Native mobile** | Compromised/rooted/jailbroken device, backup/restore, storage extraction, deep-link hijacking, background refresh races | Authorization Code + PKCE via system browser, Keychain/Keystore, session binding, rotation, and revocation |
| **All clients** | Token endpoint abuse, overly broad token issuance, refresh token replay | Minimal scope/audience, TTLs, client/grant binding, rotation or sender constraint |

There is no single best storage approach for **all** applications. Evaluate who controls the execution environment, whether a trusted backend exists, offline requirements, and API sensitivity.

## 3. Access token and refresh token lifecycle

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as Browser/Mobile Client
    participant AS as Authorization Server
    participant RS as Orders API
    U->>C: Log in
    C->>AS: Authorization Code + PKCE
    AS->>U: Authenticate/consent as needed
    AS-->>C: Authorization code
    C->>AS: Exchange code + code_verifier
    AS-->>C: Access token + refresh token if issued
    C->>RS: Call API with access token
    RS-->>C: Authorized data
    Note over C,RS: Access token expires or is about to expire
    C->>AS: grant_type=refresh_token + refresh token
    AS->>AS: Verify grant, client, expiry, rotation/binding
    AS-->>C: New access token + new refresh token if rotated
    C->>RS: Call API with new access token
    RS-->>C: Authorized data
```

This is the general flow: with a **BFF**, token endpoint calls and refresh token storage happen on the **backend**, not in browser JavaScript. For **public SPA/native clients**, the token endpoint can be called from the client environment when permitted by the AS and policy.

Key properties:

1. **Access token expiration does not mean the refresh token also expired.** Each token has its own lifecycle.
2. **An unexpired refresh token does not guarantee getting a new access token.** The grant, account, client, session, or policy may have been revoked.
3. **A refresh token is not an immutable login session.** Re-authentication may be required based on risk level, time, AS policy, or assurance requirements.
4. **Refresh does not automatically widen permissions.** New tokens must remain bounded by the grant and AS policy; clients must not use refresh to gain scopes beyond what was granted.
5. **New access tokens must still be validated independently by the API** for issuer, audience, expiration, token type, scope, and resource permissions.

## 4. Browser: prefer the BFF pattern when feasible

**Backend-for-Frontend (BFF)** is a pattern where an application backend sits between the browser and APIs. The browser holds an **application session cookie**, while the backend stores access tokens and refresh tokens server-side.

```mermaid
flowchart LR
    BR[Browser] -->|Session cookie| BFF[BFF / App Backend]
    BFF -->|Authorization Code + PKCE / token exchange| AS[Authorization Server]
    AS -->|Access + refresh token| BFF
    BFF -->|Bearer access token with right audience| API[Resource Server]
    API -->|Authorized data| BFF
    BFF -->|Result for browser| BR
```

**Major advantage:** Browser JavaScript does not need to directly read access tokens or refresh tokens. An XSS flaw cannot simply pull a refresh token out of `localStorage` if the token was never delivered there.

**Limitations to remember:** XSS can still send requests through the open session or manipulate the UI. If the session cookie is stolen, the session can still be hijacked. A BFF shrinks the exposure surface of **OAuth tokens**, without turning the browser into a risk-free environment.

### Defensive decisions in a BFF

- **Cookies:** `HttpOnly`, `Secure`, appropriate `SameSite`, restricted `Path` and `Domain`, using the `__Host-` prefix when configuration allows.
- **Session fixation:** rotate the session identifier upon login/privilege change; session tokens must be unpredictable.
- **CSRF:** protect state-changing operations, checking CSRF tokens and/or `Origin`/`Referer` per architecture; do not assume `SameSite` is sufficient in every scenario.
- **CORS:** do not enable `Access-Control-Allow-Credentials` for arbitrary origins; cookies are attached automatically, so evaluate same-site/cross-site boundaries.
- **Server-side tokens:** protect refresh tokens with access-controlled storage, appropriate encryption, log avoidance, secure backups, and storage limits.
- **Authorization:** the BFF only represents the client within its grant, while APIs still check access tokens, audience, scope, and record permissions.

Example **session cookie** configuration created by a backend (not placing the refresh token directly inside the cookie):

```java
// Illustrative Spring Web snippet, not a complete session configuration.
ResponseCookie cookie = ResponseCookie.from(
        "__Host-session", opaqueSessionId)
    .httpOnly(true)
    .secure(true)
    .sameSite("Lax")
    .path("/")
    .build();

response.addHeader(HttpHeaders.SET_COOKIE, cookie.toString());
```

`opaqueSessionId` must be generated by the backend using a secure random generator, tied to an expiring session, and protected against hijacking. The configuration above only illustrates cookie attributes; **a session store, CSRF checks, logout, session fixation protection, and session invalidation policies are still required**. With the `__Host-` prefix, the cookie must use `Secure`, `Path=/`, and omit `Domain`.

### Not every cookie pattern fits refresh tokens

A custom solution might put the refresh token in an `HttpOnly` cookie, yet **that does not make the design safe by default**. A cookie-based refresh endpoint must handle CSRF, domain/path scoping, SameSite policies, Origin validation, browser restrictions, and how the token is bound to client/grant. When refresh cookies are sent cross-site, third-party cookie restrictions in browsers may interfere. A BFF keeping **refresh tokens server-side while the browser holds only a session cookie** usually separates trust boundaries more cleanly.

## 5. Pure JavaScript SPA: deciding whether to issue refresh tokens

An SPA is a **public client**. Without a BFF, JavaScript in the browser may have to hold access tokens directly and, when permitted by the AS, refresh tokens.

Options include:

| Option | Benefits | Limitations |
|---|---|---|
| **Access token in memory, no refresh token issued** | No long-lived refresh token in the browser; minimizes credentials surviving reloads. | Requires acquiring a new token or re-interacting; silent authentication is not guaranteed due to cookie/cross-site policies. |
| **Access token and refresh token in memory only** | Limits disk persistence. | Runtime XSS can still steal/use credentials; reloads/new tabs lose state. |
| **Refresh token in browser persistent storage** | Easy session persistence across reloads. | `localStorage`/`sessionStorage`/IndexedDB are accessible to same-origin JavaScript during XSS; long-term exposure impact. |
| **BFF or token-mediating backend** | Reduces tokens in the browser per specific deployment model. | Requires a backend, sessions, CSRF/CORS, and additional infrastructure. |

**Risk-based recommendation:** if the application handles sensitive data and can deploy a backend, consider a BFF to avoid putting long-lived refresh tokens into JavaScript. When an SPA must use refresh tokens, **rotation or sender constraints** per OAuth security practices for public clients, lifetimes/revocation, and XSS defenses are mandatory.

**Do not treat encrypting a refresh token with a JavaScript key stored in the same origin as a reliable defense.** XSS can read the key, read the decrypted token, or trigger the refresh flow directly. Service workers can alter access surfaces, yet do not turn the browser into a server-equivalent secret store; threat modeling and lifecycle analysis are required.

### Authorization Code + PKCE for browsers

SPAs should use the Authorization Code flow with PKCE per modern OAuth standards/practices, never the implicit flow issuing access tokens in URL fragments.

```text
SPA:
  - Generate random code_verifier via CSPRNG.
  - Compute code_challenge (S256).
  - Initiate authorization request with code_challenge,
    state, and nonce when required by OIDC.
  - Validate state/issuer and appropriate callback details.
  - Exchange authorization code + code_verifier at token endpoint.
  - Receive tokens per AS policy, storing only in risk-assessed locations.
```

**PKCE protects the authorization code**; it does not mean every refresh sends `code_verifier` again. The refresh token grant is a separate process and must have corresponding refresh token protection.

Do not rely on **silent login via iframe** as a guaranteed solution: third-party cookie restrictions and browser policies can cause silent authentication to fail. When refresh expires, the app must support reauthentication through a valid flow.

## 6. Native mobile: using external user-agents and PKCE

Mobile apps are also typically **public clients**. Per OAuth 2.0 for Native Apps (RFC 8252), login flows should be opened via an **external user-agent** (such as the system browser/secure browser tab) instead of an embedded webview that directly controls the login screen. This isolates passwords, cookies, and login sessions from the application.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant APP as Mobile App
    participant B as System Browser / Auth Session
    participant AS as Authorization Server
    participant OS as Secure Credential Storage
    APP->>APP: Generate state, PKCE code_verifier / challenge
    APP->>B: Open authorization request
    B->>AS: Authenticate via external user-agent
    AS-->>APP: Redirect callback with authorization code
    APP->>APP: Verify state / redirect / issuer
    APP->>AS: Exchange code using code_verifier
    AS-->>APP: Access token + refresh token if issued
    APP->>OS: Store refresh token in secure storage
    APP->>APP: Access token expires
    APP->>OS: Retrieve refresh token per access policy
    APP->>AS: Send refresh token to token endpoint
    AS-->>APP: New token, rotated if applicable
    APP->>OS: Safely replace old refresh token
```

Redirect URI types have distinct traits:

- **Claimed HTTPS redirect URIs** (Universal Links/App Links): generally let the OS verify domain ownership for the app; must be properly configured and link-protected.
- **Private-use URI schemes:** another app might attempt to register the same scheme; require PKCE, state, and strict redirect checks.
- **Loopback URIs:** suitable for some desktop native apps; not the default best choice for mobile.

Always verify `state` to prevent confusion/CSRF in the authorization flow, choose properly registered redirect URIs, use PKCE S256, and verify OIDC ID tokens when using OIDC. **Do not hardcode a client secret** in a mobile app to pretend it is a confidential client.

## 7. Storing refresh tokens on iOS and Android

### iOS: Keychain

iOS apps should use **Keychain Services** to store credentials. Accessibility classes can be selected per requirements: for example, readable only while the device is unlocked, bound to the device, and excluded from backup export when policy requires.

Illustrative Swift snippet storing a token in Keychain:

```swift
import Foundation
import Security

func storeRefreshToken(_ token: String) -> OSStatus {
    guard let data = token.data(using: .utf8) else {
        return errSecParam
    }

    let query: [String: Any] = [
        kSecClass as String: kSecClassGenericPassword,
        kSecAttrService as String: "com.example.orders.refresh",
        kSecAttrAccount as String: "current-user",
        kSecValueData as String: data,
        kSecAttrAccessible as String:
            kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly
    ]

    // Avoid duplicate keyed entries when re-writing.
    let deleteQuery: [String: Any] = [
        kSecClass as String: kSecClassGenericPassword,
        kSecAttrService as String: "com.example.orders.refresh",
        kSecAttrAccount as String: "current-user"
    ]
    SecItemDelete(deleteQuery as CFDictionary)
    return SecItemAdd(query as CFDictionary, nil)
}
```

This is a **minimal Keychain example**, not an atomic rotation implementation: deleting then adding leaves a gap if the app crashes and can lose the token. In production, use proper update operations, error handling, multi-account isolation, background access rules, and backup policies. `AfterFirstUnlockThisDeviceOnly` has a tradeoff: convenient for background tasks after the first unlock, yet **does not** require the device to be currently unlocked on every read. For high-risk environments, stricter classes like `WhenUnlockedThisDeviceOnly` may fit depending on UX/background needs and threat model.

### Android: Android Keystore and encrypted storage

On Android, use **Android Keystore** to manage cryptographic keys (preferring hardware-backed protection when available and suitable), combined with storing refresh token ciphertext in app-private storage. Never assume every Keystore key is hardware-backed or immune to all rooted devices.

```text
Create or retrieve an AES key managed by Android Keystore
  -> Encrypt refresh token with AES-GCM using a fresh nonce/IV each time
  -> Store ciphertext + IV + required metadata in app-private storage
  -> Decrypt only when needed to call the token endpoint
  -> Handle key invalidation and decryption errors via reauthentication
```

This is an **architectural pattern**, not instructions to hand-roll cryptographic protocols or manual key storage. Use current supported APIs/libraries, check Android versions, and review backup behavior. Never rely on **plaintext SharedPreferences** to store refresh tokens.

### Both platforms

- Never leave refresh tokens in logs, analytics, crash reporters, clipboards, temp files, or notifications.
- Carefully evaluate **backup/restore and device transfers**: tokens or keys may not migrate together; if decryption fails, require re-login rather than creating a bypass.
- On logout or account revocation, delete local credentials **and** request AS revocation per policy when possible.
- Isolate credentials by account, environment, and authorization server; never mix staging/production tokens or user A/user B.
- Biometric/device authentication can guard key/token reads in some cases, yet **does not replace OAuth grants, scopes, audiences, or token validation**.

## 8. Refresh token rotation and replay detection

**Refresh token rotation** is a mechanism where the AS issues a **new** refresh token upon successful refresh and invalidates the **old** refresh token, limiting the value of stolen old copies and detecting reuse.

```mermaid
sequenceDiagram
    autonumber
    participant C as Legitimate Client
    participant AS as Authorization Server
    participant ATT as Holder of old token copy
    Note over C,AS: Initially client holds RT-1
    C->>AS: Refresh using RT-1
    AS->>AS: Verify grant and consume RT-1 once
    AS-->>C: AT-2 + RT-2
    Note over C,AS: RT-1 is now invalidated
    ATT->>AS: Replay RT-1
    AS->>AS: Detect reuse in token family
    AS-->>ATT: invalid_grant / reject
    AS->>AS: Trigger family revocation / investigation policy
```

When reuse of a replaced refresh token is detected, the AS **cannot tell by default** which side is the legitimate client: the old client may have been compromised, an attacker holds the token, or an app retry/race occurred. Policy may revoke the entire token family and force re-login to stop further abuse.

### Token families and single use

Illustrative AS-side state:

| Token | Family | State | Interpretation |
|---|---|---|---|
| `RT-1` | `grant-41` | `spent` | Already exchanged for RT-2. |
| `RT-2` | `grant-41` | `active` | Current refresh token. |
| `RT-3` | `grant-41` | Not yet created | Issued only when RT-2 is validly used. |

AS-side records can hold a **digest of the token** rather than necessarily storing the raw token. For example, with high-entropy random reference tokens, lookup via HMAC/digest protects the store against raw credential leaks. The AS must link tokens to client, grant, subject, and policy; protect the token endpoint, rate limit, and write audit logs.

### Issuance and replacement must be atomic

Conceptual handling pattern:

```text
refresh(request):
  verify client and refresh token binding per client type
  find family/grant by refresh token digest
  lock related state in a transaction or use equivalent CAS
  if token is spent/revoked/expired:
      evaluate reuse event and reject per policy
  if valid:
      issue access token within current grant scope
      securely generate new refresh token
      mark old token spent
      store new token digest, family/client link, and expiry
      commit state
      return new tokens over TLS
```

The above is **pseudocode**; real implementations must handle crashes between state update and response, multiple AS nodes, retries, replay detection, concurrency locks, key rotation, audits, and transaction consistency. Avoid plain `SELECT` then `UPDATE` without locks or compare-and-swap: two requests could both consume RT-1 before state changes.

**Rotation must not widen the grant**: new tokens must not gain higher scope/audience/assurance than policy allows. Absolute lifetime and inactivity timeout must be enforced so refreshing does not accidentally keep a session alive forever.

## 9. Race conditions in multiple browser tabs and multiple mobile tasks

This is a common cause of "random logouts even when the token is still valid":

1. A browser has two tabs, or mobile runs two concurrent network requests.
2. Both detect the access token is near expiry and both read **RT-1**.
3. Request A refreshes successfully, receiving RT-2; the AS marks RT-1 used.
4. Request B sends RT-1 slightly later and is treated as **reuse**.
5. Depending on policy, the AS may revoke the entire token family; the user must log in again.

### Client-side solution: single-flight refresh

- Allow only **one active refresh request** per session/account.
- Other API requests **await the same refresh outcome**, rather than sending concurrent refresh token grants.
- After a successful refresh, persist the new refresh token before allowing other requests to proceed.
- With a BFF, synchronize per session on the **backend**, across multiple processing nodes (distributed lock/CAS or appropriate session store mechanism).
- On mobile, use a single in-app token manager with a lock/serial executor per account so both background tasks and foreground code use the same token source.
- With multi-tab SPAs, synchronize across tabs if sharing a refresh token; APIs like Web Locks can help where supported by browsers, yet fallbacks and safety must still be engineered. A BFF typically simplifies this coordination.

Simple client pseudocode for **single-flight within one runtime**:

```javascript
let refreshInFlight = null;

async function refreshOnce() {
  if (refreshInFlight === null) {
    refreshInFlight = performAuthorizedRefresh()
      .finally(() => { refreshInFlight = null; });
  }
  return refreshInFlight;
}
```

The `performAuthorizedRefresh` function is **application-implemented safely**, not part of standard JavaScript. The snippet illustrates synchronization within **one runtime** only; it does not by itself solve multiple tabs, multiple workers, multiple backend nodes, or crashes before saving the new token. Do not treat this as a complete security solution.

### Should old tokens be permitted during a "grace period"?

Some ASes consider handling nearly simultaneous retries to avoid false positives. However, **allowing a replaced refresh token to keep issuing new tokens** can erode rotation's protective value. If an overlap/idempotency mechanism exists, it must be tightly designed with client binding, a very short window, controlled result reuse, and monitoring; never create an unrestricted "grace period." The simpler safe approach is **client single-flight** and accepting re-login prompts on errors indistinguishable from replay.

## 10. Token endpoint on refresh: requests and responses

Example of a **public client** sending a refresh token to the AS token endpoint (placeholders; other sender-constraining mechanisms may apply per profile):

```http
POST /oauth2/token HTTP/1.1
Host: id.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=RT_1_PLACEHOLDER&client_id=mobile-orders
```

A **confidential BFF** will authenticate the client via an AS-supported mechanism (client secret, private key JWT, mTLS...), never embedding secrets in browser JavaScript or mobile packages. Under RFC 6749, clients must satisfy appropriate identification/authentication requirements at the token endpoint. The refresh token grant **does not use `code_verifier`** from the authorization code exchange.

Illustrative post-refresh rotation response:

```json
{
  "access_token": "AT_2_PLACEHOLDER",
  "token_type": "Bearer",
  "expires_in": 600,
  "refresh_token": "RT_2_PLACEHOLDER",
  "scope": "orders.read"
}
```

When the AS issues a new `refresh_token`, the client must **replace RT-1 with RT-2** securely. Do not keep using the old token. In a non-rotation model with valid sender constraints, the AS may omit issuing a new refresh token on every refresh, depending on the contract.

If refresh fails because the token is revoked/expired/invalid, the token endpoint may return `invalid_grant`:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{"error":"invalid_grant"}
```

The client should break out of the refresh loop, clear or invalidate local credentials per policy, and request new authorization when needed. **Do not auto-retry infinitely** on `invalid_grant`; avoid resending a token the AS already considers spent and triggering reuse detection.

### Can you exchange for an access token with different permissions?

When using the refresh grant, requested scopes if present **must not include permissions exceeding the original grant**; the AS may issue scopes **equal to or narrower than** the grant per policy. New tokens must also conform to audience/resource contracts. Never edit the `scope` field in the JSON response to "elevate" permissions because the resource server validates the AS's access token/metadata.

## 11. Stolen tokens: access tokens and refresh tokens differ

| Exposed credential | What an attacker can attempt | Conditions/limits |
|---|---|---|
| **Bearer access token** | Call resource APIs directly. | Bounded by issuer, audience, scope, resource permissions, lifetime, revocation, and sender constraint if any. |
| **Refresh token** | Send to token endpoint to request new access tokens. | Bounded by client/grant binding, client authentication, expiry, rotation/reuse detection, and sender constraint. |
| **ID token** | Can expose identity data; type-confusion risk in misconfigured systems. | Cannot be validly used as an RS access token. |
| **BFF session cookie** | Hijack session or submit actions within session if unprotected. | Session validation, cookie policy, CSRF, session binding, and authorization. |

**Rotation does not prove a token was never exposed**: if an attacker uses RT-1 before the legitimate client, they may receive RT-2. The legitimate client's subsequent use of RT-1 then generates a reuse signal; hence the AS needs policies to lock the family/grant and investigate. Sender-constrained refresh tokens reduce the ability of someone with only the token string to use it, yet cannot save an environment where both token and key are compromised.

In some designs, **not issuing refresh tokens to browsers** is a better risk-reduction choice than issuing long-lived credentials and trying to hide them with JavaScript. The decision depends on session continuity needs and BFF feasibility.

## 12. Sender constraints and public clients

Under **OAuth 2.0 Security Best Current Practice (RFC 9700)**, refresh tokens issued to **public clients** must be protected by **refresh token rotation or a sender-constraining mechanism** to detect/prevent reuse of leaked tokens per the applicable model. For confidential clients, the AS authenticates the client and may add appropriate bindings.

Sender-constraining options:

- **DPoP (RFC 9449):** the client holds a private key and presents a proof linking the token to the public key. When using DPoP-bound refresh tokens, the AS must verify proofs per configuration and key binding, not merely check the refresh token string.
- **Mutual TLS (RFC 8705):** the client proves possession of a key/certificate via TLS client authentication, fitting environments with certificate infrastructure and appropriate management capabilities.
- **Other binding mechanisms:** use only when supported across AS/client/RS per matching token profiles and security standards.

**PKCE does not replace sender constraints for refresh tokens.** PKCE primarily protects the authorization code from interception and exchange by parties lacking `code_verifier`. If a refresh token is stolen post-login, having used PKCE is not enough to stop refresh token replay.

**Limitations of sender constraints:** if an attacker captures both the refresh token and its corresponding key, or controls the client runtime to generate valid proofs, abuse remains possible. XSS defenses, mobile key protection, scope/audience limits, lifetimes, and monitoring are still required.

## 13. Balancing lifetimes, inactivity timeouts, and offline access

A refresh token living "forever" expands the exploitation window if leaked. The AS should define:

- **Absolute lifetime**: maximum point a grant/refresh token family can survive without requiring new authentication/authorization.
- **Idle timeout / inactivity expiration**: if the client does not refresh for a period, the refresh token or grant expires.
- **Rotation policy**: whether each use invalidates the old token and issues a new token.
- **Revocation policy**: how tokens/grants are handled on logout, password change, account deletion, suspected compromise, or permission changes.
- **Scope/resource restriction**: refresh tokens may only issue access tokens within permitted scopes and resources.
- **Authentication assurance**: sensitive actions may require re-authentication even while the refresh token still works.

OIDC has the **`offline_access`** scope tied to requesting refresh tokens for access while the user is absent per OIDC rules, yet **does not guarantee** the AS will issue a refresh token merely because the client requests this string; consent, client type, and OP/AS policies must also be satisfied.

"Keep me signed in" should not mean "permanent privileges." Mobile may need background sync; browser BFFs may maintain convenient sessions; in both cases, policies must bound lifetimes, permissions, and risk signals.

## 14. Logout, revocation, and token families

When a user chooses to log out:

1. The **client** stops sending access tokens and deletes session/token info from appropriate storage.
2. If a refresh token exists, the **AS** should be asked to revoke the token/grant via an appropriate interface, e.g., RFC 7009 if supported.
3. The **BFF** must invalidate the session cookie server-side; deleting the browser cookie **does not replace** server-side session invalidation.
4. **Mobile** must delete tokens from Keychain/Keystore-backed storage, not merely clear in-memory variables.
5. The **RS** may still accept an already-issued JWT access token until expiry if no appropriate denylist/introspection mechanism exists.

Each component has its own lifecycle:

| Component | On logout/revocation | Common limitations |
|---|---|---|
| Current refresh token | Revoked via AS/grant. | Multiple token families/devices/sessions may need management. |
| Refresh token family | May be invalidated on reuse or incident. | Scope must be accurate so unrelated sessions are not locked accidentally. |
| Opaque access token | AS can return `active=false`. | RS caching can delay effect. |
| Self-contained JWT access token | May require denylist/extra state. | Signature/`exp` checks alone do not know the token was revoked. |
| BFF session | Invalidate server session and cookie. | Clearing cookie on this device does not automatically resolve sessions on other devices. |

A **revocation** event does not always guarantee every access token and refresh token across the system becomes invalid instantaneously. Propagation depends on AS, grant, token format, caches, and policy. Never promise "logout expires every token immediately" if the architecture does not support it.

## 15. Java/Spring design: where to handle refresh safely

With Spring Security, three roles can be separated:

- **OAuth client backend (BFF):** holds authorized client state and calls the AS to refresh tokens.
- **Authorization server:** checks refresh tokens, rotation, token families, client binding, grants/revocation.
- **Resource server:** accepts and validates **access tokens**, never accepting refresh tokens at resource endpoints.

A responsibility-separation model:

```mermaid
flowchart TD
    BR[Browser session cookie] --> B[BFF]
    B -->|Get authorized client / refresh when needed| AS[Authorization Server]
    AS --> STORE[(Refresh token / grant state)]
    AS -->|New access token| B
    B -->|Bearer access token| API[Resource Server]
    API -->|Verify aud / scope / resource policy| DATA[(Business data)]
```

With Java/Spring, `OAuth2AuthorizedClientManager` is one component capable of managing authorized clients and supporting the refresh token grant per provider configuration. An **illustrative** configuration example:

```java
@Bean
OAuth2AuthorizedClientManager authorizedClientManager(
        ClientRegistrationRepository registrations,
        OAuth2AuthorizedClientRepository authorizedClients) {

    OAuth2AuthorizedClientProvider provider =
        OAuth2AuthorizedClientProviderBuilder.builder()
            .authorizationCode()
            .refreshToken()
            .build();

    DefaultOAuth2AuthorizedClientManager manager =
        new DefaultOAuth2AuthorizedClientManager(
            registrations, authorizedClients);

    manager.setAuthorizedClientProvider(provider);
    return manager;
}
```

This is a Spring Security servlet OAuth2 Client snippet, omitting `import` statements and client registration, authorization request, session, and persistence configs. **It does not by itself solve** secure refresh token storage across all backends, multi-node rotation synchronization, logout revocation, CSRF, or `invalid_grant` handling. On a multi-instance backend, a shared `OAuth2AuthorizedClient` store and appropriate update synchronization must be designed—never simply run separate per-node managers assuming no races exist.

**Note:** Resource servers still require issuer/audience/scope validators and object-level policies; putting `OAuth2AuthorizedClientManager` into a BFF does not make the Orders API automatically permit every request.

## 16. Common mistakes and mitigations

| Mistake | Risk | Fix |
|---|---|---|
| Storing plaintext refresh tokens in browser `localStorage` without assessing XSS. | Same-origin malware can read long-lived credentials. | Consider BFF, reduce persistence, prevent XSS, use rotation/sender constraint. |
| Embedding client secrets in JS/APK/IPA. | Secret can be extracted and reused. | Recognize public clients; use PKCE, AS policies, and sender constraints. |
| SPA requesting all scopes "to avoid re-login." | Exposed tokens carry overly broad permissions. | Minimal scopes/resources; request incremental scopes via valid flows. |
| Mobile using embedded webviews to capture passwords. | App can tamper with AS pages/credentials. | External user-agent per RFC 8252, code + PKCE. |
| Storing refresh tokens in plaintext preferences/files. | Tokens extracted via backups, device access, or logs. | Keychain/Keystore-backed encryption, restrict backups. |
| Using refresh tokens to call resource APIs. | Wrong token purpose, increased exposure surface. | Send refresh tokens only to the AS token endpoint. |
| Reusing refresh tokens after rotation. | `invalid_grant`, may be flagged as replay and revoke family. | Replace tokens atomically, single-flight refresh, handle retries. |
| Multiple tabs/mobile tasks refreshing one token simultaneously. | Races / false-positive reuse detection. | Coordinate concurrency per session/account and across multi-node backends. |
| Refresh tokens with no expiry/no revocation. | Prolonged exploitation window. | Absolute/idle lifetimes, revocation, grant monitoring. |
| Refreshing continuously on `invalid_grant`. | Error loops, triggers reuse protection, overloads AS. | Stop and restart authorization flow when needed. |
| Logging tokens/headers in logs or error reports. | Credentials exposed to log/ticket readers. | Redaction, restricted log access, and retention limits. |
| Issuing new access tokens with scopes beyond original grant. | Privilege escalation from refresh tokens. | AS restricts scopes/resources; RS continues checking permissions. |
| Believing PKCE prevents refresh token replay. | Misunderstood protection model. | Rotation or sender constraint and secure storage. |

## 17. Browser and mobile test matrix

Assume the AS issues short-lived access tokens and rotating refresh tokens, public clients use Authorization Code + PKCE, and resource servers require matching audience and scopes.

| ID | Scenario | Expected result |
|---|---|---|
| R01 | BFF login; browser receives only session cookie; tokens stay on backend. | No refresh token in JavaScript/HTML/browser storage. |
| R02 | BFF cookie lacks required security attributes. | Cookie config test fails; never deploy missing `Secure`/`HttpOnly` per policy. |
| R03 | State-changing request from foreign site using session cookie. | CSRF/Origin policy blocks invalid requests. |
| R04 | SPA receives refresh token per AS policy. | Rotation or sender constraint enforced; appropriate TTL/consent. |
| R05 | SPA has no refresh token, access token expires. | Use valid authorization flow; never fabricate new tokens. |
| R06 | Mobile login via embedded webview instead of system browser. | Architecture check flags bad pattern; switch to external user-agent. |
| R07 | Authorization callback with wrong `state` or missing PKCE proof. | Reject code exchange/callback. |
| R08 | Mobile loses token after restore or Keychain/Keystore invalidation. | Safe reauthentication; never use fake credentials. |
| R09 | Valid refresh with RT-1. | AS returns new access token, RT-2 if rotated, RT-1 invalidated. |
| R10 | RT-1 re-sent after already used. | `invalid_grant`/reuse policy; no arbitrary new token issued. |
| R11 | Two tabs refresh RT-1 concurrently. | Single-flight/synchronization prevents two independent rotation flows. |
| R12 | Multiple BFF nodes serve one session. | Synchronization/transaction protects refresh token updates. |
| R13 | Mobile background and foreground both need a new token. | Share token manager, avoid exposing/duplicating refresh tokens. |
| R14 | Refresh grant requests ungranted scope. | AS rejects or restricts within grant bounds. |
| R15 | Refresh token expired/revoked. | AS returns appropriate error; client stops retries and handles re-login. |
| R16 | Refresh token sent to Orders API. | API rejects; never treats as an access token. |
| R17 | New access token has `aud=payments-api` yet sent to Orders API. | RS rejects despite successful refresh. |
| R18 | User logs out, refresh token revoked while access JWT remains unexpired. | Test documents limit if RS lacks denylist/introspection. |
| R19 | DPoP-bound refresh token sent missing proof/with wrong key. | AS rejects refresh. |
| R20 | Refresh token leaked in logs or crash reports. | Secret scanning/redaction test catches it; incident response triggered. |
| R21 | Token endpoint temporarily loses connection. | Bounded retry on transient error; stop on `invalid_grant`. |
| R22 | New token issued yet client crashes before saving RT-2. | Evaluate recovery/re-login without weakening reuse detection. |
| R23 | Client secret found inside mobile package. | Architecture check catches misclassified client type. |
| R24 | Refresh token family revoked after reuse. | No further tokens issued from family per policy; appropriate audit/reauth. |

**Do not test only whether the UI stays logged in.** Verify actual requests to the AS, rotation state, BFF/Keychain/Keystore protection logic, data paths keeping refresh tokens unexposed, and APIs accepting only access tokens with matching audience/scope.

### Unit tests vs. integration tests

Unit tests can mock the token manager to verify single-flight and local token replacement. However, they **do not prove** the AS actually detects reuse, Keychain/Keystore actually protects storage, or gateways mask token headers. Integration tests against a **test authorization server**, sessions, real test-environment token responses, token store checks, and inspections of generated logs/traces are required.

## 18. Responding to a stolen refresh token

If a refresh token is discovered in logs, on a lost device, or via abnormal reuse signals:

1. **Stop the leak source:** redact token headers/bodies, lock log/ticket access, and handle copies that have spread per procedure.
2. **Identify affected grants and devices/sessions:** issuer, client ID, verified subject reference, token family, issuance/refresh timestamps, scopes/resources; avoid recording raw tokens in incident reports.
3. **Revoke refresh tokens/grants/families** via AS APIs/policies; if replay occurred, decide on forced re-login and alerts.
4. **Address already-issued access tokens:** check revocation capability, TTLs, denylist/introspection caches, and audience/scope; do not assume revoking a refresh token immediately invalidates access JWTs.
5. **Investigate actions taken:** trace access tokens issued from the grant and `PERMIT` requests to resource servers to inspect sensitive data potentially read/modified.
6. **Recover safely:** clear local tokens, issue fresh sessions via proper authorization flows, shorten lifetimes/privileges, strengthen storage controls and DPoP/mTLS if appropriate.
7. **Monitor and learn:** alert on reuse, token endpoint anomalies, repeated refresh errors, storage health, CSRF/XSS, and redaction quality.

**Audits should record** `event_id`, `trace_id`, issuer, client, subject reference, safely derived token family reference, event type (`REFRESH_SUCCESS`, `REUSE_DETECTED`, `GRANT_REVOKED`), timestamp, and policy version when needed. **Never log raw refresh tokens, access tokens, ID tokens, client secrets, session cookies, or Authorization headers.**

## 19. Synthesis scenarios and self-assessment questions

### Scenario A: Multi-tab SPA

Two tabs hold RT-1. Tab A obtains RT-2, and Tab B re-sends RT-1. Why might the account be forced to log in again?

> Rotation made RT-1 spent. Resending it can be evaluated as replay; depending on AS policy, the entire family may be revoked. Refresh must be coordinated so only one request consumes the old token.

### Scenario B: Mobile backup mishap

An app stores a plaintext refresh token in a file that gets backed up and restored onto another device. How should this be fixed?

> Use OS-appropriate secret storage, manage backup/device policies, bound lifetimes, apply rotation/sender constraints, and revoke the grant if token leakage is suspected.

### Scenario C: BFF using session cookies

The browser has an `HttpOnly` session cookie and the refresh token stays strictly on the backend. A malicious script still sends requests from the logged-in browser. Does a BFF guarantee absolute safety?

> No. A BFF reduces JavaScript's ability to read the refresh token, yet XSS can still abuse the session, CSRF still needs handling for cookies, and APIs require resource-level authorization.

### Scenario D: Refresh token mistakenly sent to API

Mobile sends a refresh token as Bearer to `orders-api`; the API sees a valid JWT signature. Should it count as an access token?

> No. Token type and intended recipient must be verified; refresh tokens belong only at the AS/token endpoint. Accepting it at the API is a token-substitution vulnerability.

### Scenario E: Leaked refresh token despite PKCE

Mobile used Authorization Code + PKCE and stored the refresh token poorly. An attacker copied the refresh token. Does PKCE stop replay?

> No. PKCE protects the authorization code flow, not the refresh token after issuance. Rotation or sender constraints, secure storage, and revocation are required.

### Self-check

1. When does an AS **not need** to issue a refresh token to a browser app?
2. Why is an SPA with a hardcoded `client_secret` still a public client?
3. What is the difference between a BFF session and a refresh token, and what does an `HttpOnly` cookie not protect against?
4. Why should mobile apps use an external user-agent and PKCE?
5. Which risks do Keychain/Keystore reduce and what do they not guarantee?
6. How does refresh token rotation work, and why can multi-tab races trigger reuse detection?
7. Can `code_verifier` be used as valid proof for every refresh token request?
8. Why must `invalid_grant` not be retried indefinitely?
9. Does revoking a refresh token automatically invalidate all issued JWT access tokens?
10. Where are audience/scope checked on new access tokens?
11. When are sender-constrained refresh tokens needed and what are their limits?
12. What belongs in audits for investigation without leaking credentials?

## 20. Takeaways

- **Refresh tokens help clients obtain new access tokens at the AS; never send them to resource APIs.** OIDC ID tokens, access tokens, and refresh tokens serve distinct purposes.
- **Browser BFFs** can hold refresh tokens server-side while the browser holds only a secure session cookie; XSS, CSRF, and session hijacking defenses remain necessary.
- **Pure JavaScript SPAs** are public clients incapable of protecting client secrets like backends; issuing refresh tokens requires rotation or sender constraints and avoiding uncontrolled persistence.
- **Native mobile** should use Authorization Code + PKCE with an external user-agent, store credentials in Keychain/Keystore-backed storage, and manage backups/devices.
- **Rotation, reuse detection, and token families** help detect when old refresh tokens are reused. Request synchronization prevents races without weakening anti-replay rules.
- **PKCE does not inherently block refresh token reuse**; DPoP/mTLS can help bind tokens to senders where supported.
- **Lifetimes, scopes, audiences, and revocation** limit damage; every new access token must still be validated normally by resource servers.
- **Never log or copy secret tokens** into analytics, error reports, URLs, or tickets; upon refresh token exposure, revoke grants/families and investigate issued access tokens.

### Standards references

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): refresh token grant, granted scope, and token endpoint.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): authorization code protection.
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252): external user-agent, redirects, and PKCE for native clients.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): public client refresh token protection, rotation, sender constraints, and token leakage.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): access/refresh token revocation.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449) and [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication](https://www.rfc-editor.org/rfc/rfc8705): sender-constrained token mechanisms.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): checking opaque/access token state.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token, `offline_access`, and OIDC semantics.
- [OWASP OAuth2 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): token protection, redirects, PKCE, and client controls.
- [Apple Keychain Services](https://developer.apple.com/documentation/security/keychain_services) and [Android Keystore system](https://developer.android.com/privacy-and-security/keystore): mobile credential storage.
- [Spring Security — OAuth 2.0 Client Core](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/core.html): `OAuth2AuthorizedClientManager` and refresh-token support in Java backends.
