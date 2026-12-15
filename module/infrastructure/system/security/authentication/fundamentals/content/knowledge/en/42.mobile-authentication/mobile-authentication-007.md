# Token refresh

**Token refresh** is the process by which an application uses a refresh token to request a new access token from the authorization server without forcing the user to re-enter credentials every time an access token expires. In mobile apps, refresh tokens typically outlive access tokens and are persisted on the device, making them high-value credentials: if stolen, an attacker can keep requesting new access tokens until the token expires, is revoked, or is blocked by a sender-constraining mechanism.

A secure design must govern the entire refresh token lifecycle: issuance after a standards-compliant login flow, storage using OS protection mechanisms, transmitting tokens exclusively to the authorization server over TLS, handling rotation and replay detection, synchronizing concurrent refresh requests, reacting to network failures, and revoking on logout or device loss. Native apps are public clients; a client secret embedded in a binary cannot be protected like a server-side secret.

This lesson belongs to the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. The module teaches identity authentication from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery, while modeling trust boundaries and preventing phishing, replay, and login abuse. Within the **Mobile authentication** chapter, this lesson focuses on refreshing tokens safely on iOS and Android.

## 1. Learning objectives

After this lesson, learners can:

1. Distinguish access tokens, refresh tokens, ID tokens, and application sessions.
2. Describe Authorization Code Flow with PKCE in native apps and the role of refresh tokens.
3. Send refresh requests compliant with OAuth 2.0, matching issuer, client, and scope.
4. Explain why mobile apps are public clients and must not rely on embedded client secrets.
5. Store refresh tokens in OS-protected storage, isolated from logs, backups, and ordinary app data.
6. Analyze refresh token rotation, token families, reuse detection, and replay risks.
7. Serialize concurrent requests to avoid reusing stale refresh tokens.
8. Build a state machine for refreshing, timeouts, retries, logout, and re-authentication prompts.
9. Evaluate sender-constrained tokens using DPoP and the limits of device binding.
10. Design tests for expired tokens, refresh failures, crashes mid-rotation, lost devices, and logout.

## 2. Distinguishing tokens and sessions

| Component | Purpose | Where it is sent |
| --- | --- | --- |
| Access token | Authorizes resource server calls within granted audience/scope and lifetime. | Corresponding resource server/API. |
| Refresh token | Obtains a new access token from the authorization server. | Only the authorization server's token endpoint. |
| ID token | OpenID Connect assertion about the authentication event and subject for the client. | Received and validated by the OIDC client; never used in place of an access token to call APIs. |
| App session | Internal mobile app UI and sign-in state. | Managed inside the app; may depend on server tokens/sessions. |
| Authorization grant | Permission granted to the client by the authorization server. | Managed at the authorization server. |

A refresh token is not a long-lived access token. Because it can mint fresh credentials, it typically carries higher sensitivity. Never send refresh tokens to the Course API, analytics, crash reporting, or arbitrary backends. Send them exclusively to the configured, verified issuer's token endpoint.

An ID token is also not a refresh token. The ID token describes an OIDC authentication result; the access token is the credential for resource servers. If an OIDC refresh response returns a new ID token, the client must process it per OIDC rules and never send the ID token as a bearer credential to APIs.

### 2.1. General lifecycle

1. App opens the system browser for the user to authenticate at the authorization server.
2. App receives an authorization code via the registered redirect URI.
3. App exchanges the code for an access token and potentially a refresh token.
4. App saves the refresh token in secure storage; the access token typically stays in memory or a short-lived cache.
5. When the access token expires or nears expiry, the app sends the refresh token to the token endpoint.
6. Authorization server verifies client, grant, refresh token status, rotation, and related bindings.
7. Server returns a new access token and potentially a new refresh token.
8. App replaces the old refresh token per issuer semantics, updates the access token cache, and resumes requests.
9. On logout, compromise, or grant revocation, the app stops using tokens and performs revocation per policy.

~~~mermaid
sequenceDiagram
    actor U as User
    participant M as Mobile App
    participant AS as Authorization Server
    participant RS as Resource API
    participant K as Secure Storage
    U->>M: Sign in
    M->>AS: Authorization Code + PKCE via system browser
    AS-->>M: Authorization code via redirect URI
    M->>AS: Exchange code + code_verifier
    AS-->>M: Access token + Refresh token
    M->>K: Save refresh token securely
    M->>RS: API request with access token
    RS-->>M: Resource response
    Note over M: Access token expired or near expiry
    M->>K: Read refresh token
    M->>AS: POST token endpoint, grant_type=refresh_token
    AS-->>M: New access token and new refresh token (if rotating)
    M->>K: Replace old refresh token
    M->>RS: Subsequent request with new access token
~~~

## 3. Authentication foundations for mobile apps

### 3.1. Mobile apps are public clients

Native apps are distributed to user devices. Users or attackers can disassemble binaries, inspect configuration, hook runtime calls, or extract strings. Consequently, a client secret packaged inside an app cannot be treated as a long-term secret.

Native apps are typically **public clients**:
- Carry a client ID to identify the app; the client ID is not a secret.
- Do not embed a client secret to authenticate as a confidential client.
- Use Authorization Code Flow with PKCE per native app guidance.
- Open the login page in an external user-agent (system browser or OS-supported browser session), never building a password form impersonating the authorization server.
- Register exact redirect URIs, verify `state`, and use PKCE `S256`.
- Never use the implicit flow for new apps.

If an application requires a secret-holding component, that component must run on a controlled backend. The backend can be a confidential client; the mobile app does not become a confidential client through obfuscation, certificate pinning, or anti-tamper controls.

### 3.2. Authorization Code Flow with PKCE

PKCE generates a code verifier and code challenge pair per authorization transaction. The app generates a random verifier, sends the challenge in the authorization request, and sends the verifier when exchanging the authorization code. The authorization server verifies they match, reducing the risk of an attacker intercepting an authorization code and exchanging it themselves.

PKCE protects the authorization code exchange; it does not directly protect refresh tokens stored on the device. Both stages require distinct controls:
- Authorization code: redirect URI, `state`, PKCE, and browser/system user-agent.
- Refresh token: secure storage, rotation/reuse detection, sender-constraining where applicable, expiry, and revocation.

### 3.3. Redirect URIs and issuers

Apps must use registered redirect URIs and confirm responses match the right transaction. Custom URL schemes can be registered by competing apps on some platforms; prefer claimed HTTPS app links/universal links where supported, or follow platform and provider guidance. Verify `state`, `issuer`, and transaction correlation; never accept callbacks merely because the URI shares a scheme.

Never accept an `issuer` or token endpoint from untrusted deep-link data. Issuer configuration must be pinned per environment or loaded from a verified discovery document under trusted configuration.

## 4. Refresh token requests

OAuth 2.0 defines the refresh token grant at the token endpoint. Requests typically use HTTPS POST with content type `application/x-www-form-urlencoded`.

Example for a public native client:

~~~http
POST /oauth/token HTTP/1.1
Host: auth.studyhub.example
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&
refresh_token=REFRESH_TOKEN_VALUE&
client_id=studyhub-mobile
~~~

Key points:

- Send requests only to the configured, verified issuer token endpoint; never to resource APIs.
- Use TLS and never log request bodies containing tokens.
- Public clients send `client_id` as required by issuer configuration; never send an app-embedded client secret.
- Confidential clients may authenticate using their registered method, which is a backend responsibility.
- Scopes requested during refresh must not exceed the original grant. If `scope` is omitted, the server applies the original grant rules per OAuth.
- Authorization servers may apply audience/resource restrictions and specific policies.
- Refresh tokens may be opaque or structured; clients must not infer validity merely by inspecting the string.

Illustrative response example:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "NEW_ACCESS_TOKEN",
  "token_type": "Bearer",
  "expires_in": 600,
  "refresh_token": "NEW_REFRESH_TOKEN",
  "scope": "profile courses.read"
}
~~~

Actual responses depend on the authorization server and policy. A new `refresh_token` may be returned when the server rotates tokens; some issuers do not rotate on every refresh. If the server returns a new refresh token, the client must persist it and retire the old one per issuer rules. If the response omits a new refresh token, the client continues using the existing token only when permitted by issuer semantics.

### 4.1. Scope and least privilege

Refreshing must not escalate user or app privileges. The new token should represent only the existing grant with appropriate scope and resources. If the app needs new permissions, it must go through an authorization/consent flow or issuer-supported step-up mechanism; never tack extra scopes onto a refresh request to gain privileges.

Mobile apps should request minimal scopes:
- Ask only for API permissions required by active features.
- Avoid requesting admin scopes app-wide if only one screen needs them.
- Separate API audiences if supported by the issuer.
- Never share refresh tokens across different apps, tenants, or accounts.

## 5. Storing refresh tokens on iOS and Android

Refresh tokens can persist long-term and mint fresh credentials. Store them in OS-protected storage, never alongside ordinary configuration data.

### 5.1. iOS Keychain

Keychain is the store for credentials and secrets on iOS. Apps should:
- Store refresh tokens under clear service/account identifiers separated by issuer, client, and user account.
- Pick an accessibility class matching unlock and background requirements.
- Consider requiring user presence/biometrics on keys or items where UX and threat models align.
- Disable iCloud Keychain sync for device-bound credentials if policy demands; choose accessibility/synchronization attributes deliberately.
- Delete items on logout, account removal, or credential compromise.
- Never assume app uninstallation deletes all Keychain items; behavior differs from the app container.

A biometric prompt is only a local access-control layer over an item/key. It does not by itself prove to the authorization server that the current refresh request was initiated by a valid user. When cryptographic binding is needed, use a device-bound private key with an appropriate sender-constraining protocol.

### 5.2. Android Keystore and app storage

Android Keystore protects key material and can supply hardware-backed keys on capable devices. Keystore usually holds the encryption key while tokens reside in app-private storage as ciphertext:
- Generate encryption keys in Android Keystore; prefer hardware-backed when supported and required by policy.
- Encrypt refresh tokens before writing them to app-private files/databases.
- Restrict backups/migration of token data and keys; review Android backup/data extraction policies.
- Use safe synchronization and file-writing semantics to prevent losing tokens on process kills.
- Delete ciphertext and key aliases on logout or credential revocation.
- Never rely on IMEI, Android ID, or advertising ID as authentication secrets.

Keystore protects keys; it does not mean the entire token automatically lives in secure hardware. While an app process runs with decryption rights, malware controlling that process may attempt to invoke key operations or read plaintext from memory. Hardware-backed keys raise the bar against certain key extraction vectors, not absolutely against compromised devices.

### 5.3. Access tokens and refresh tokens should be stored differently

| Data | Recommended storage | Reason |
| --- | --- | --- |
| Access token | Memory or controlled short-lived cache | Short lifetime; minimizes persistence on disk. |
| Refresh token | iOS Keychain or encrypted app storage keyed by Android Keystore | Long-lived credential needing strong protection and survival across restarts. |
| Client ID | App configuration | Not a secret. |
| Client secret | Do not embed in native apps | Extractable from binaries/runtime. |
| PKCE verifier | Protected memory/transaction store during flow | Needed only for a single authorization transaction. |
| DPoP private key | Keystore/Keychain or hardware-backed key if supported | Proves possession of the matching key. |

Never store tokens in source code, plists/manifests, plaintext preferences, clipboard, screenshots, notifications, URLs, analytics, or crash dumps. Never pass tokens via query strings.

## 6. Refresh token rotation and token families

Refresh token rotation issues a new refresh token whenever the current one is used while invalidating the old one. Successive tokens can belong to a single **token family** or grant lineage so the server can detect reuse.

Example:

1. App holds refresh token `R1`.
2. App sends `R1` to the token endpoint.
3. Server validates `R1`, issues access token `A2` and refresh token `R2`.
4. Server marks `R1` used/invalidated.
5. App persists `R2` and uses only `R2` for the next refresh.
6. If an attacker or another client resubmits `R1`, the server can detect replay/reuse and revoke the token family per policy.

~~~mermaid
stateDiagram-v2
    [*] --> ActiveR1
    ActiveR1 --> RotatedR2: Refresh R1 accepted
    RotatedR2 --> RotatedR3: Refresh R2 accepted
    RotatedR3 --> Revoked: Reuse old R1 detected
    ActiveR1 --> Revoked: Expiry, logout or compromise
    RotatedR2 --> Revoked: Logout or compromise
    Revoked --> [*]
~~~

Rotation narrows the window of a stolen old token and signals token duplication. However, rotation works only if:
- The server records used status on old tokens.
- The server tracks tokens within a family/grant.
- Reuse detection is implemented with explicit policy.
- The client replaces the new token safely and avoids sending old tokens concurrently.
- Operations properly handle retries, timeouts, and lost responses.

Not every authorization server implements rotation or reuse detection identically. Verify the exact issuer semantics and configuration.

### 6.1. Reuse detection

If a rotated refresh token reappears, the server may treat it as evidence of cloning or replay. Because the server often cannot tell which caller is legitimate, a common policy revokes the entire associated token family and forces re-authentication.

This can log out the user if the app sends a stale refresh token due to race conditions or improper retries. Client concurrency control is therefore a security requirement, not just a performance optimization.

### 6.2. When servers do not rotate

Some issuers keep a refresh token stable across multiple refreshes or rotate periodically. Clients must follow the issuer's contract:
- If a response includes a new refresh token, replace the old one.
- If a response omits a new token, keep the old one only if the issuer confirms that is valid behavior.
- Never assume refresh tokens are always immutable or always rotated per call.
- Never keep using a token after receiving `invalid`/`revoked` responses.
- Never keep retrying endlessly after `invalid_grant`.

## 7. Preventing concurrent refreshes and race conditions

Mobile apps can have multiple API requests hit `401` simultaneously when an access token expires. If each request triggers its own refresh, multiple requests may submit the same stale refresh token. Under rotation, the first succeeds and invalidates the token; the second is flagged as reuse, revoking the family.

### 7.1. Single-flight refresh

Use one refresh coordinator per account/issuer/client:
1. The first request detecting expiration acquires the refresh lock.
2. Other requests await the same shared refresh operation.
3. The coordinator reads the current refresh token from secure storage.
4. It sends exactly one refresh request.
5. It commits the new access token and refresh token (if present) consistently.
6. It increments the token state generation/version.
7. It wakes waiting requests so they proceed with the new access token.

Never share a single global token store across accounts if the app supports multiple accounts. Locks must be scoped by account, issuer, and client; account switching must isolate state so account A's token is never sent on account B's request.

### 7.2. Atomic token updates

If the server rotated `R1` to `R2` but the app crashed before saving `R2`, the app might retain only invalidated `R1`. Upon relaunch, refreshing `R1` fails or triggers reuse detection. Therefore:
- Update token records in one consistent storage operation.
- Attach a generation/version so stale requests cannot overwrite newer tokens.
- Never allow two late refresh responses to overwrite each other.
- Persist the new refresh token before marking the refresh operation complete.
- Where possible, use transactions or atomic replacement for the token pair state.
- Treat cases where the server committed rotation but the response was lost as an uncertain state.

### 7.3. Race between logout and refresh

If the user logs out while a refresh is in flight, a late refresh response must not resurrect the logged-out session. The coordinator needs generation/state checks:
- Logout transitions session state to `Revoking`/`LoggedOut` and blocks new requests.
- Refresh responses commit only if the session generation still matches and logout has not occurred.
- Late-arriving new tokens must be revoked if feasible and purged from storage.
- Never overwrite `LoggedOut` with `Active` just because an earlier refresh succeeded.

## 8. Handling timeouts, retries, and errors

Refresh requests can fail due to offline networks, transient authorization server outages, expired tokens, revoked tokens, misconfigured clients, or reuse detection. Each failure class requires a distinct response.

| Situation | Recommended behavior |
| --- | --- |
| Access token expired | Use coordinator to refresh once; on success, retry eligible API requests once. |
| Network lost before sending request | Keep current token state; wait for connectivity and retry per policy. |
| Timeout unsure whether server processed request | Ambiguous state; do not blind-retry old refresh token when rotation/reuse detection may be active. |
| HTTP 429 | Respect `Retry-After` if present; backoff with jitter and retry limits. |
| HTTP 5xx | Bounded retry only if issuer semantics allow; errors can occur after server committed rotation. |
| `invalid_grant` | Token may be expired, revoked, already used, or invalid; stop refresh loops, clear/flag credentials, and prompt re-login. |
| `invalid_client` / `unauthorized_client` | Configuration or client auth error; avoid infinite loops, surface safe operational error. |
| `insufficient_scope` from resource API | Refreshing does not grant extra permissions; handle authorization/consent via proper flow. |
| Account disabled or grant revoked | Halt access and direct user to resolve account per policy. |

### 8.1. Ambiguous timeouts after rotation

A critical scenario:
1. App sends `R1`.
2. Authorization server processes `R1`, invalidates `R1`, and generates `R2`.
3. Response carrying `R2` is lost in transit.
4. App still has only `R1`.
5. App retries `R1`; server treats it as reuse and revokes the family.

A client cannot always tell from a timeout whether the server committed. There is no single safe retry rule across all issuers. Actions:
- Prefer retry/idempotency semantics documented by the issuer.
- If the issuer supports a grace period or recovery mechanism, understand its trade-offs and boundaries.
- Never assume retrying the same refresh token is always idempotent.
- When safe recovery is impossible, prompt the user to sign in again instead of hammering old tokens endlessly.
- Emit token-free telemetry to analyze timeouts and reuse events.

### 8.2. Retrying API requests after refresh

Retry an API request only after refresh succeeds and only if the prior failure was genuinely access token expiration. Never refresh infinitely on every `401`. Never refresh when the API returns `403`/`insufficient_scope` or lacks user permissions.

If a business request is a `POST` creating transactions, sending emails, or processing payments, retrying can cause duplicate side effects. Retry non-idempotent requests only when the API supports idempotency keys and matching server semantics; otherwise return an error/uncertain state for safe app handling.

### 8.3. Clock skew

Clients can use `expires_in` or `exp` as a hint to refresh slightly ahead of expiry to avoid failing right at boundary times. However, device clocks can be wrong. The server remains the authority on token validity. If tokens are opaque, clients neither need nor can inspect claims. If JWTs are used, never treat parsing an unverified payload as proof of token validity or authorization.

## 9. Sender-constrained refresh tokens and DPoP

Bearer refresh tokens can be replayed if an attacker obtains the value. Sender-constraining binds token usage to proof of possessing a private key or another credential, ensuring the token alone is insufficient.

### 9.1. DPoP

Demonstrating Proof of Possession (DPoP) is a standardized mechanism for clients to prove private key possession at token endpoints and resource servers in supported flows. The app generates a key pair with the private key kept in Keychain/Keystore where supported. Requests carry a signed DPoP proof JWT binding request details such as method, URI, timestamp, and unique identifier. Authorization/resource servers validate the proof and bind tokens to the matching public key.

DPoP reduces the value of a lone copied refresh token because an attacker also needs the private key. However:
- Both authorization server and resource server must support DPoP.
- Keys must be managed, rotated, and revoked across the app/device lifecycle.
- Even non-exportable private keys can be invoked by malware controlling the app process.
- DPoP does not replace TLS, PKCE, secure storage, authorization, or device protection.
- DPoP does not mean tokens can never be stolen or abused in all scenarios.

### 9.2. Binding per device

Using a dedicated key pair per installation/device allows tokens to bind to that public key. When a device is lost, the server can revoke grants/token families associated with that key or device session. This is cryptographic binding; a non-secret string device ID does not achieve sender-constraining.

Never use IMEI, advertising ID, or hardware fingerprints as authentication factors. They can be spoofed, OS-restricted, violate privacy, and fail to prove private key possession.

### 9.3. When to use mTLS?

Mutual TLS binds tokens to client certificates, typically requiring certificate/private-key management and compatible TLS stacks. For broadly distributed consumer apps, client certificate management is complex. It fits enterprise/managed device environments with clear certificate provisioning and lifecycles better. DPoP is often the preferred sender-constraining option for public clients when supported by the issuer.

## 10. Biometrics and device keys

Mobile biometrics can gate access to local credentials or private key usage:
- Require Face ID/Touch ID or Android `BiometricPrompt` before using keys/tokens per policy.
- For keys requiring user authentication, configure authentication validity durations and invalidation on biometric enrollment changes per threat model.
- Handle device passcode fallbacks per OS policy.
- Never collect or store biometric templates; leave management to the OS.
- Never treat local unlock as proof to the server that the user just completed a fresh MFA, unless the authentication protocol provides explicit cryptographic proof.

Biometrics can strengthen data protection on the device, yet the app must still handle token expiry, revocation, refresh rotation, and server session state.

## 11. Refresh state machine

A state machine prevents fragmented logic across API clients, UI, background tasks, and logout.

~~~mermaid
stateDiagram-v2
    [*] --> NoSession
    NoSession --> Active: Sign-in succeeds
    Active --> Refreshing: Access token near expiry / expired
    Refreshing --> Active: Refresh succeeds and token state committed
    Refreshing --> RetryPending: Transient failure with safe retry semantics
    RetryPending --> Refreshing: Retry allowed
    Refreshing --> ReauthRequired: invalid_grant / reuse / revoked
    Active --> Revoking: Logout or compromise
    Refreshing --> Revoking: Logout wins
    RetryPending --> Revoking: Logout
    Revoking --> LoggedOut: Local credentials cleared
    ReauthRequired --> NoSession: Credentials cleared
    LoggedOut --> NoSession
~~~

State meanings:
- **NoSession:** not signed in or no valid credentials remain.
- **Active:** usable access token and refresh token present per policy.
- **Refreshing:** single refresh operation in progress for account/issuer.
- **RetryPending:** transient error where issuer permits safe retry.
- **ReauthRequired:** refresh token expired, revoked, reuse detected, or grant invalidated.
- **Revoking:** logout/compromise blocking new requests and revoking credentials.
- **LoggedOut:** local tokens wiped and app session terminated.

Never let a late refresh response transition `ReauthRequired`, `Revoking`, or `LoggedOut` back into `Active`.

## 12. Logout, revocation, and lost devices

Mobile logout may include:
1. Blocking new API requests and marking the app session as terminating.
2. When online, sending the refresh token to the revocation endpoint per RFC 7009 and issuer contract.
3. Deleting cached access tokens and refresh tokens from secure storage.
4. Clearing account state and sensitive memory/cache data per policy.
5. Deleting or invalidating device keys if scoped solely to that session.
6. Navigating to the signed-out state.
7. Never claiming tokens are revoked upstream until the server confirms.

When offline, the app can wipe local credentials immediately to stop local use. However, copied tokens or server-side tokens may remain valid until expiry/revocation. If queuing revocation retry upon reconnect, store the task securely with short TTL and restricted access; never write raw tokens into logs or unprotected queues.

When a user reports a lost device:
- Provide per-device session/token-family revocation from another authenticated session or via account recovery.
- Revoke DPoP keys/device bindings if present.
- Consider revoking all sessions if broad account compromise is suspected.
- Send notifications over a verified contact channel.
- Never rely on app uninstallation to terminate a session.

## 13. Refresh coordinator pseudocode

The pseudocode below illustrates core principles. Production implementations should use vetted OAuth/OIDC SDKs, platform secure storage APIs, and exact issuer contracts.

~~~text
getValidAccessToken(accountKey):
    state = loadTokenState(accountKey)

    if state is missing or state.status in [LoggedOut, ReauthRequired]:
        requireSignIn()
    
    if accessTokenIsUsable(state.accessToken, clockSkewAllowance):
        return state.accessToken

    acquireSingleFlightLock(accountKey)
    try:
        latest = reloadTokenState(accountKey)

        if latest.generation != state.generation:
            return latest.accessToken

        if accessTokenIsUsable(latest.accessToken, clockSkewAllowance):
            return latest.accessToken

        markRefreshing(accountKey, latest.generation)

        response = tokenEndpoint.refresh(
            refreshToken=latest.refreshToken,
            clientId=registeredPublicClientId
        )

        if response contains new refresh token:
            nextRefreshToken = response.refreshToken
        else:
            nextRefreshToken = latest.refreshToken

        atomicallyCommitIfGenerationMatches(
            accountKey,
            expectedGeneration=latest.generation,
            accessToken=response.accessToken,
            refreshToken=nextRefreshToken,
            generation=latest.generation + 1,
            status=Active
        )

        return response.accessToken

    catch invalid_grant or reuseDetected:
        markReauthRequired(accountKey)
        clearLocalTokenMaterial(accountKey)
        requireSignIn()

    catch ambiguousNetworkTimeout:
        markRefreshOutcomeUnknown(accountKey)
        followIssuerSpecificRecoveryPolicy()
        doNotBlindlyReplayOldRefreshToken()

    finally:
        releaseSingleFlightLock(accountKey)
~~~

Key requirements:
- Locks must be managed per account/issuer, never per screen alone.
- Token state needs a generation so stale responses cannot overwrite newer ones.
- Access/refresh token commits must be atomic/consistent.
- Never log request bodies, token responses, or exceptions containing tokens.
- Never use a new refresh token before durable persistence succeeds.
- Logout must take priority over in-flight refresh responses.

## 14. Practice exercise: designing token refresh for StudyHub Mobile

**Context:** StudyHub ships iOS and Android apps. Users sign in via Authorization Code Flow with PKCE through the system browser. The app calls Course API and Profile API. Access tokens last 10 minutes. The authorization server rotates refresh tokens and performs reuse detection. Users can sign into multiple accounts on one device and use one account across multiple devices. The app supports biometric unlock for some users.

Design token refresh to satisfy these requirements:

1. Mobile app is registered as a public client without an embedded client secret.
2. Refresh tokens are sent only to the configured token endpoint over TLS.
3. Refresh tokens are stored in Keychain or encrypted app storage keyed by Android Keystore.
4. Access tokens live in short-lived memory/cache.
5. Refresh coordinator guarantees at most one refresh request runs per account/issuer.
6. Token rotation commits atomically and old refresh tokens are never reused once replaced.
7. App handles ambiguous timeouts without blind-retrying stale refresh tokens.
8. Logout prevents late refresh responses from restoring the session.
9. App/account management can revoke a single device's token family when lost.
10. API requests are not retried infinitely or allowed to trigger duplicate side effects.
11. Consider DPoP if supported by the authorization server.
12. Audit/telemetry logs contain no raw tokens, client secrets, or private keys.

### 14.1. Design decisions to document

- Trusted issuer, client ID, redirect URI, and token endpoint.
- PKCE method, `state` handling, and external user-agent.
- Storage strategy for iOS/Android, accessibility, and backup policy.
- Token state schema: account, issuer, access expiry, refresh token, generation, device key reference.
- Rotation/reuse semantics and behavior when the issuer omits a new refresh token.
- Single-flight locks, atomic commits, and crash recovery.
- Clock skew allowance and refresh threshold.
- Error classification, retry budget, and ambiguous-timeout handling.
- Logout/revocation scope: account, device, grant, token family.
- DPoP/device key lifecycle if implemented.
- Log redaction and operational metrics.

### 14.2. Acceptance test cases

| Case | Expected result |
| --- | --- |
| Authorization Code + PKCE sign-in succeeds | App receives tokens via matching redirect transaction; verifier/`state` checked. |
| Client secret added to binary | Security review fails; native apps must not embed secrets. |
| Refresh token sent to Course API | Test flags wrong destination; API rejects refresh tokens. |
| Access token still valid | No unnecessary refresh occurs. |
| Access token expired | One refresh operation executes and requests proceed with new token. |
| Concurrent API requests hit `401` expiry | Only one refresh runs per account; remaining requests wait. |
| Server returns new refresh token | App persists new token atomically and retires old token. |
| Server omits new refresh token | App retains current token only if issuer contract permits. |
| Old refresh token replayed | Server reuse detection enforces policy; app transitions to re-authentication. |
| Two accounts on the same device | Token stores and locks are isolated; no cross-account token usage. |
| Two devices on the same account | Revoking one device session does not affect the other unless policy dictates. |
| Crash before sending refresh request | Old token state stays intact and can proceed per policy. |
| Crash after server rotation but before saving response | App recognizes uncertain outcome; no blind-retry of stale token. |
| Logout during refresh | Logout wins; late response does not restore session. |
| HTTP 429 | Respects `Retry-After` with bounded retries. |
| HTTP 5xx when server may have processed | Follows issuer retry semantics; does not assume uncommitted state. |
| `invalid_grant` | Halts retries, clears/flags tokens, prompts re-login. |
| `403 insufficient_scope` | Does not loop refreshes trying to escalate privileges. |
| Business `POST` hits `401` then refreshes | Retries only if request semantics/idempotency permit. |
| Device offline at logout | Local session blocked; remote revoke not reported succeeded until confirmed. |
| Device lost | Session/token family or device key revoked via account management channel. |
| Token in crash log/analytics | Security test fails; sensitive data must be redacted. |
| Refresh token stored plaintext in preferences | Security test fails. |
| Android backup contains refresh token | Backup policy must exclude or protect data per threat model. |
| iOS Keychain sync out of policy | Misconfiguration detected and fixed. |
| DPoP key missing or mismatched | Sender-constrained token request rejected; app prompts suitable recovery/re-auth. |
| Rooted/jailbroken device | Risk policy applied; single signal never treated as sole proof of compromise. |
| Token endpoint issuer altered via deep link | App rejects untrusted endpoint outside configuration. |

### 14.3. Self-assessment questions

1. Why are refresh tokens more sensitive than access tokens in many architectures?
2. Why are native apps public clients even if binaries are obfuscated?
3. Which stage does PKCE protect and which stage does it not protect?
4. Which server receives the refresh token? Why not send it to resource APIs?
5. How do rotation and reuse detection work together to catch replay?
6. Why can concurrent refresh requests cause a token family to be revoked?
7. What happens if the server rotated the token but the response was lost?
8. Why can't you blind-retry an old refresh token after every timeout?
9. Which parts of a credential do Keychain and Android Keystore protect?
10. How does local biometric unlock differ from fresh authentication at the authorization server?
11. How does DPoP bind tokens to keys and what are its limitations?
12. Why must logout win over a late refresh response?
13. Why should `403 insufficient_scope` not trigger a refresh loop?
14. When a device is lost, which scope should be revoked to avoid unnecessarily disrupting other sessions?

**Completion criteria:** Learners can trace the refresh flow from mobile app to authorization server, protect refresh tokens in secure storage, explain rotation/reuse detection, handle concurrency and ambiguous timeouts, design per-device logout/revocation, and verify via tests that old tokens cannot be replayed once rotated or revoked.

## 15. Operations, telemetry, and incident response

Track metrics free of secrets:
- Refresh success/failure rates by issuer, app version, and platform.
- Rates of `invalid_grant`, reuse detection, revoked grants, and re-authentication.
- Concurrent refresh operations coalesced by the coordinator.
- Latency from access token expiry to refresh completion.
- Ambiguous timeout counts and recovery outcomes.
- Proportion of refresh responses performing token rotation.
- Crash or background/process-kill rates between refresh and storage commit.
- Local logout completion vs. confirmed remote revocation rates.
- Rates of post-refresh `401`/`403` responses and API retries.

Audit logs can record non-sensitive account references, issuer, client ID, device/session references, token family references, timestamps, app version, platform, error codes, and outcomes. Never log access tokens, refresh tokens, ID tokens, authorization codes, PKCE verifiers, DPoP private keys, cookies, or `Authorization` headers. When correlation is needed, use internal identifiers that cannot be reversed into credentials.

When reuse is detected:
1. Identify the token family/device/account reference from secure audit logs.
2. Revoke the family/grant per authorization server policy.
3. Terminate related sessions and require re-login.
4. Assess the device for malware, app tampering, or credential exposure.
5. Inspect API activity during the window when the token may have been used.
6. Notify the user via a verified channel with account protection guidance.
7. Consider revoking all account sessions if evidence suggests wider compromise.

Do not automatically lock an entire account because of a single network refresh failure. Distinguish issuer-confirmed reuse signals from client timeouts or races; equally, never suppress reuse detection just to reduce how often users sign in.

## 16. Common design mistakes

- **Embedding a client secret in the app:** secrets can be extracted; native apps must be treated as public clients.
- **Storing refresh tokens in plaintext:** raises exposure risk via backups, file extraction, logs, or device compromise.
- **Sending refresh tokens to resource APIs:** widens credential exposure surface and misuses the token.
- **Using access tokens as refresh tokens:** confuses token roles and leads to broken flows.
- **Refreshing on every request:** creates unnecessary load and increases rotation race risks.
- **Omitting single-flight coordination:** concurrent requests reusing old tokens trigger reuse detection.
- **Non-atomic token persistence:** crashes or late responses lose new tokens or overwrite state.
- **Blind-retrying after timeouts:** the server may have rotated the token even though the response was lost.
- **Retrying every 401/403:** creates infinite loops and mishandles authorization errors.
- **Treating biometrics as server-side proof:** local unlock does not automatically create a fresh authentication at the issuer.
- **Using device IDs as secrets:** identifiers do not prove key possession.
- **Assuming Keystore protects all plaintext:** a running app process can still invoke credentials when authorized.
- **Skipping revocation on logout/device loss:** copied tokens can continue functioning.
- **Logging tokens for debugging:** turns logs/telemetry into bearer credential stores.
- **Calling APIs with ID tokens:** confuses OIDC assertions with access tokens.
- **Failing to isolate accounts/issuers:** risks sending tokens to the wrong tenant or account.
- **Assuming all issuers rotate identically:** clients may inadvertently lose tokens or trigger family revocation.

## 17. References and further reading

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** refresh token grants and token endpoints.
- **RFC 8252 — OAuth 2.0 for Native Apps:** public native clients, external user-agents, and Authorization Code + PKCE.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** protecting refresh tokens for public clients, rotation, and sender-constrained tokens.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** binding tokens to keys.
- **OpenID Connect Core:** distinguishing ID tokens, access tokens, and refresh responses.
- **OWASP MASVS:** secure storage, data protection, and mobile app testing.
- **OWASP Mobile Application Security Testing Guide:** testing credential storage, runtime, and network behavior.
- **Apple Keychain Services documentation:** credential storage and accessibility.
- **Android Keystore documentation:** protecting key material and hardware-backed keys.

When implementing, read the specific authorization server and SDK documentation because rotation, reuse detection, grace periods, refresh token expiry, DPoP, and revocation behavior vary across issuers. Test on physical devices and supported OS versions, including backgrounding, process kills, network loss, and crash recovery.

**Conclusion:** Token refresh lets mobile apps sustain login UX, yet refresh tokens are high-value, long-lived credentials. Secure designs combine public-client flows with PKCE, secure storage, rotation/reuse detection, single-flight coordinators, atomic token updates, safe ambiguous-timeout handling, sender-constraining where supported, and scoped revocation. Apps should resume sessions only when token state is verified and durably persisted; refresh errors must never become infinite retry loops or resurrect logged-out sessions.
