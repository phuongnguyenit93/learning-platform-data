# Token Expiry

**Token expiry** defines the duration for which a token is accepted to perform the purpose for which it was issued. Once a token expires, the resource server or authorization server must reject its use according to protocol policy. Short lifetimes limit the window during which a stolen token can be abused; longer lifetimes reduce re-issuance frequency but amplify impact if credentials leak or the principal's permissions change.

Within the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, token expiry directly connects to access tokens, refresh tokens, ID tokens, login sessions, permission revocation, and account recovery. Good design answers: which token expires where, who checks it, from when is lifetime measured, is clock skew allowed, what happens during concurrent refreshes, and how access can be invalidated before a token expires naturally.

Core takeaway: **expiry is a time bound on a credential; it does not automatically solve revocation, permission changes, or session termination**. Expiry, revocation, refresh, and session management must be designed together.

## 1. What Problem Does Token Expiry Solve?

Tokens are typically credentials issued after a user or client has been authenticated/authorized. Tokens allow API access without resending passwords on every request. However, if a token lived forever, anyone obtaining it could keep using it indefinitely—even after the user changed passwords, lost a device, or was suspended.

Expiry establishes an explicit time limit:

- **Shrinks the abuse window:** a stolen token can only be used while still valid, unless another mechanism extends access.
- **Forces re-evaluation:** clients must obtain fresh tokens through controlled workflows.
- **Limits permission staleness:** newer tokens can reflect updated policies, scopes, or account states.
- **Reduces reliance on instant revocation:** short-lived tokens naturally expire within a bounded period, though revocation is still needed for emergencies.

Expiry does not automatically log users out of all devices, clear session cookies, revoke refresh tokens, or cancel all granted permissions. Each credential type has its own lifecycle.

## 2. Distinguishing Token Types and Lifetimes

Not all tokens share the same role. A common mistake is applying the same lifetime to all of them or using a token meant for one purpose somewhere else.

| Token type | Purpose | Typical verifier | Expiry notes |
| --- | --- | --- | --- |
| **Access token** | Present API/resource access rights. | Resource server/API. | Usually relatively short-lived; when expired, client must obtain a new token. |
| **Refresh token** | Obtain new access tokens without requiring immediate user re-login. | Authorization server. | Usually longer-lived than access tokens, requiring tight protection, rotation, and revocability. |
| **ID token (OIDC)** | Carry user authentication info to an OIDC client. | OIDC client/relying party. | Has its own expiry; must not be used as an access token for APIs. |
| **Session cookie/token** | Maintain application login session state. | Application managing the session. | Cookie expiry, idle timeout, and absolute session lifetime may differ. |
| **API key / service credential** | Authenticate clients or workloads per dedicated mechanisms. | API gateway/resource server. | May have expiry or rotation policy; does not carry an `exp` claim by default. |

A user can have an active session while their access token has expired; the app can use a refresh token to get a new access token. Conversely, a revoked refresh token prevents the client from getting new tokens even while the current access token remains valid until expiration or rejection by another check.

### 2.1. An Access Token Is Not a Session

An access token is a credential used at the resource server. A session is login state managed by the application or identity provider. They may be linked, but are not identical.

Example:

- Web session remains valid for 8 hours.
- API access token has a 10-minute lifetime.
- Client refreshes the access token as needed via a refresh token or BFF mechanism.
- If the user logs out, the app must terminate the session and handle refresh tokens; already-issued access tokens may still be accepted until expiry if the resource server does not check revocation.

These numbers only illustrate the difference, not universal recommendations.

### 2.2. ID Tokens Are Not for Calling APIs

In OpenID Connect, an ID token informs the client that an authentication occurred and carries claims about the subject. An access token is for the resource server. Just because an ID token has a valid signature and is unexpired does not mean it has the right audience or permission to call APIs.

Each token type must be checked for the proper issuer, audience, expiration, and intended use. Never accept a token merely because it is a JWT with a valid signature.

## 3. Time Claims in JWT

JWTs can carry registered time-related claims. They are represented as **NumericDate** (seconds since Unix epoch, per JWT rules), normally encoded as numbers in JSON.

| Claim | Meaning | Usage |
| --- | --- | --- |
| `exp` | Expiration time: timestamp after which the token must not be accepted. | Resource server rejects the token once current time reaches/exceeds `exp`, optionally applying small clock-skew leeway per policy. |
| `iat` | Issued at: timestamp when the token was issued. | Supports token-age checks, investigation, and policy; does not replace `exp`. |
| `nbf` | Not before: token must not be accepted before this timestamp. | Reject token prior to validity start, optionally allowing small leeway. |

Example payload:

```json
{
  "iss": "https://auth.example.org",
  "sub": "user-57",
  "aud": "learning-api",
  "iat": 1795320000,
  "nbf": 1795320000,
  "exp": 1795320600,
  "scope": "courses.read"
}
```

This is an illustrative payload. `NumericDate` values must be interpreted in seconds; do not confuse them with Unix timestamps in milliseconds common in some JavaScript APIs. Servers must verify signatures and other claims before trusting payload contents.

### 3.1. `exp` Is a Point in Time, Not a Duration

If a token has `iat=1000` and `exp=1600`, its nominal validity window is 600 seconds, provided all other claims and policies hold. Servers should not compute expiry by adding a default duration when the token already carries an issuer-provided `exp`.

In JWT, `exp` is the time at which the token ceases to be accepted. Under standard interpretation, the token is rejected when current time is greater than or equal to `exp`, minus any small leeway permitted by policy. Never set large leeway to mask clock synchronization issues.

### 3.2. Time Claims Do Not Prove a Token Is Trustworthy

An attacker can craft JSON containing a future `exp`. Thus, the proper verification order is:

1. Select trusted issuer and algorithms from configuration.
2. Verify signature or use introspection depending on token type.
3. Verify issuer, audience, expiration, and required claims.
4. Check scope/permissions, subject, account status, and policy.
5. Only then use claims to construct the principal or grant access.

Never decode a JWT and inspect only `exp` to decide whether a token is valid.

## 4. Opaque Tokens vs. JWTs: Where Is Expiry Checked?

### 4.1. Self-contained JWTs

JWT access tokens can be verified locally by resource servers using the issuer's public key. The resource server checks signature, issuer, audience, expiry, and claims per policy. This avoids an introspection request per API call, though status changes/revocations can be harder to enforce immediately if APIs check only signatures and timestamps.

### 4.2. Opaque Tokens

An opaque token is a string without claims readable directly by the resource server. The API can call the authorization server/introspection endpoint to check whether the token is active, along with subject, scope, audience, and related metadata. Status checks can reflect revocations faster, but depend on introspection service availability, latency, and caching.

| Characteristic | Self-verifying JWT | Opaque token with introspection |
| --- | --- | --- |
| Expiry check | Resource server checks `exp` claim. | Authorization server returns active/expiry status per protocol. |
| Permission changes | Issued tokens may retain stale claims until expiry unless checked separately. | Can reflect updated state via introspection, depending on caching and implementation. |
| Network dependency | Can verify locally once appropriate keys are obtained. | Requires introspection or state cache. |
| Revocation | Needs denylist, version check, key strategy, or waiting for expiry. | Can be marked inactive at the authorization server; effectiveness depends on cache. |
| Scale | Reduces central lookups but requires consistent key/JWKS and policy management. | Increases centralized control but demands capacity and availability for introspection. |

Neither option is universally better. Balance latency, revocation capabilities, scale, availability, and risk level.

## 5. Choosing Access Token Lifetimes

Access token lifetime is both a security and operational decision. Shorter tokens narrow the window for stolen token abuse, yet require clients to refresh more frequently. Longer tokens reduce re-issuance traffic, yet allow stale permissions to persist longer after an incident.

### 5.1. Factors to Consider

- **Resource value:** public read APIs carry different risks than admin, payment, or sensitive data APIs.
- **Token protection strength:** bearer tokens are easily replayed if stolen; sender-constrained tokens reduce some risks when implemented correctly.
- **Revocation capability:** effective introspection/revocation/version checks allow more flexible policies.
- **Rate of permission changes:** systems with frequent permission updates need tighter bounds on claim staleness or live policy checks.
- **Client type:** browsers, mobile apps, backend services, and workloads differ in token storage/refresh capabilities.
- **Availability:** the authorization server or introspection service must not become a single point of failure causing unintended outages.
- **User experience:** users should not be forced to re-login constantly if properly protected refresh/session mechanisms exist.

No single expiry value fits every system. Set targets based on your threat model, measure refresh frequency, and evaluate the blast radius of a leaked token.

### 5.2. Short-Lived Access Tokens and Longer-Lived Refresh Tokens

A common pattern pairs shorter-lived access tokens with better-protected refresh tokens used exclusively at the authorization server. When an access token expires, the client sends the refresh token to obtain a new access token; the resource server must not accept refresh tokens as API access credentials.

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant API as Resource Server
    C->>AS: Login / authorization grant
    AS-->>C: Access token + refresh token
    C->>API: Request with access token
    API->>API: Verify token and expiry
    API-->>C: Response
    Note over C,API: Access token expires
    C->>AS: Refresh token grant
    AS->>AS: Verify status, rotation, and policy
    AS-->>C: New access token + new refresh token (if rotated)
    C->>API: Request with new access token
```

Refresh tokens are high-value because they can mint multiple access tokens. Store them securely, bind them to clients, enable rotation or sender-constraining where suitable, detect reuse, and revoke upon signs of compromise.

## 6. Refresh Token Rotation and Reuse Detection

With refresh token rotation, every time a valid refresh token is used, the authorization server issues a new refresh token and invalidates the old one per policy. If an old token is reused after rotation, this may indicate the token was copied.

### 6.1. Basic Rotation Flow

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    C->>AS: Refresh token R1
    AS->>AS: Verify R1 active and bound to right client/session
    AS->>AS: Mark R1 consumed
    AS-->>C: Access token A2 + Refresh token R2
    C->>AS: Refresh token R2 on next refresh
    AS->>AS: Mark R2 consumed
    AS-->>C: Access token A3 + Refresh token R3
    Note over C,AS: R1 is reused after being consumed
    C->>AS: Resend R1
    AS->>AS: Detect reuse via token family
    AS->>AS: Revoke family or require re-auth per policy
```

Handling reuse must account for protocol semantics, concurrency, and client retries. One duplicate request does not always guarantee an attacker, as clients may send concurrent refreshes from multiple tabs/devices or retry after timeouts.

### 6.2. Race Conditions During Concurrent Refresh

Suppose two tabs use R1 nearly simultaneously. The server receives the first request, consumes R1, and issues R2. The second request arrives right after and may appear as reuse. If the server immediately revokes the whole family, a legitimate user might be logged out.

Design solutions depend on context:

- Clients coordinate refreshes via a single-flight/lock mechanism so only one refresh request runs at a time per session.
- Servers execute rotation atomically within a transaction, guaranteeing one token cannot spawn two unexpected token branches.
- If retry tolerance is needed, define a tightly bounded window or idempotent mechanism; never accept old tokens indefinitely.
- Record token families, client/session bindings, and rotation events to detect anomalous reuse.
- When compromise is evidenced, revoke the family and require re-authentication.

Never store plaintext refresh tokens in logs. When tracking state, store appropriate verifiers/hashes and required metadata.

## 7. Session Expiry: Idle Timeout and Absolute Lifetime

Application sessions typically enforce two distinct limits:

- **Idle timeout:** the session expires after a period without qualifying activity.
- **Absolute lifetime:** the session expires after a maximum total time since creation, even if the user remains active.

If only sliding expiration is used, every request extends the session and a stolen session could stay alive indefinitely. Absolute lifetime caps total session age. For sensitive actions, the application may require re-authentication or step-up even while the session remains valid.

Illustrative policy example:

| Session type | Idle timeout | Absolute lifetime | Additional requirements |
| --- | --- | --- | --- |
| Regular user | Per risk level and UX | Capped maximum | Protect cookies, revoke on logout. |
| Administrator | Shorter per policy | Shorter or periodic step-up | Phishing-resistant MFA, re-authentication for sensitive actions. |
| Workload/service | Per credential and workload policy | Tied to workload lifecycle | Short-lived tokens, rotation, and workload identity. |

Do not apply identical lifetimes to every session. Values must reflect the threat model, data sensitivity, and operational requirements.

### 7.1. Cookie Expiry Differs from Server-Side Session Expiry

Cookies have `Expires` or `Max-Age` attributes telling the browser when to stop sending them. The server must still validate the session record and session state. Deleting a cookie in the browser does not ensure the server session is revoked; conversely, the server may have revoked a session while the cookie remains stored.

For session cookies, evaluate `Secure`, `HttpOnly`, `SameSite`, narrow domain/path, and proper CSRF protections. Never put access/refresh tokens in cookies without evaluating CSRF, XSS, and BFF architecture. A cookie is only a carrier for a session identifier, not a complete expiry mechanism.

## 8. Expiry Is Not the Same as Revocation

**Expiry** is when a credential naturally becomes invalid over time. **Revocation** is an explicit decision to invalidate a credential before expiry for security or business reasons.

Examples requiring revocation:

- User reports a lost device or suspected account takeover.
- Employee leaves the company or is suspended.
- Refresh token reuse is detected after rotation.
- Signing key or client credential is leaked.
- Admin discovers a token was issued with incorrect scope/audience.
- User changes password and policy mandates terminating other sessions.

### 8.1. Revocation Mechanisms

| Mechanism | How it works | Limitations |
| --- | --- | --- |
| **Opaque token introspection** | Resource server asks authorization server whether the token is active. | Depends on availability and caching; state may not update instantaneously. |
| **Revocation endpoint** | Client or authorized system requests token revocation per protocol. | Resource servers still need a way to observe revocation state. |
| **Denylist / revoked `jti`** | API checks token ID against a list of revoked tokens. | Requires storage/lookup; needs synchronization across nodes. |
| **Session/token version** | Compares version in token/session against account's current version. | Requires state querying/caching and proper version design. |
| **Short expiry** | Shrinks remaining validity of old tokens. | Not instant revocation; only bounds the window. |
| **Signing key rotation** | Stops trusting a compromised key. | Can impact many tokens; requires key rollover and trust update planning. |

Offline-verified self-contained JWTs do not automatically know an account was just disabled unless resource servers perform additional checks. If rapid revocation is required, choose appropriate mechanisms like introspection, denylists, version checks, or short-lived access tokens combined with session controls.

### 8.2. What Must Logout Handle?

Logout can span multiple layers:

1. Clearing client-side cookies/sessions.
2. Revoking the server-side session.
3. Revoking refresh tokens or token families.
4. Revoking tokens at the authorization server if supported by the protocol.
5. Flagging devices or credentials for re-verification.
6. When using single sign-on, handling sessions at the IdP and related RPs per protocol capabilities.

Logging out of one application does not automatically log out of all SSO applications unless coordinated. Already-issued access tokens may continue working until expiry if resource servers do not check revocation.

## 9. Clock Skew and Time Synchronization

Tokens are often issued on one machine and verified on another. Clock drift can cause tokens to be rejected prematurely or accepted longer than intended.

### 9.1. Causes of Clock Drift

- VM/container hosts experiencing clock drift.
- Client, authorization server, and resource server machines synchronized differently.
- Misconfigured or failing NTP.
- Inconsistent mocked clocks in tests.
- Multi-region systems with differing offsets and latencies.

### 9.2. Leeway Must Be Small and Intentional

Some libraries allow clock-skew leeway when checking `exp` and `nbf`. Leeway absorbs minor drift between nodes, yet if set too large, tokens can be accepted past expiry or before `nbf` longer than policy permits.

Guidelines:

- Synchronize issuer and resource server clocks using a reliable time mechanism.
- Choose a small leeway grounded in observed drift metrics.
- Enforce the same policy across services; avoid each API choosing arbitrary values.
- Monitor drift and alert when thresholds are exceeded.
- Never alter `exp` at the resource server or extend tokens just to hide clock issues.
- Use UTC/`NumericDate` for token timestamps; never interpret timestamps using local timezones.

### 9.3. Wall Clock vs. Monotonic Clock

Token claims like `exp` represent absolute timestamps and therefore require a synchronized real-time clock (wall clock). Conversely, measuring internal elapsed durations, timeouts, or request timings should use a monotonic clock to avoid jumps when the OS adjusts system time. Both clocks solve different problems.

## 10. Designing Lifetimes in Distributed Systems

Across multiple APIs, gateways, caches, and regions, expiry must be enforced consistently.

### 10.1. Resource Servers Verifying JWTs Locally

Every service needs identical trust configuration: issuer, audience, algorithms, JWKS/key set, leeway, and claim requirements. If one service accepts expired tokens due to wider leeway, attackers can target the weakest link.

### 10.2. Token/Introspection Caches

If an API caches introspection results or session state, the cache TTL must align with or be shorter than revocation requirements. Caching `active=true` too long can keep revoked tokens working. Caching `inactive` too long can deny legitimate users after fresh issuance.

### 10.3. Key Rotation Differs from Token Expiry

Signing keys may rotate while tokens signed with old keys remain unexpired. Resource servers must manage JWKS/key rollover: intentionally trust the old key during a transition period, then drop trust when safe. If a key is compromised, it may need immediate removal, accepting disruption to remaining valid tokens.

### 10.4. Tasks Longer Than Token Lifetime

A request initiated before expiry may complete after the token expires. The system must define when authorization validity is evaluated: at request start, at transaction start, or at each critical step. For long-running streams/jobs, do not assume the initial check covers the entire operation if permissions might be revoked midway.

## 11. Handling Token Expiry on the Client

Clients should not wait for repeated API errors or prompt users for passwords every time an access token expires.

### 11.1. Upon Receiving 401 for an Expired Token

A typical flow:

1. API returns an authentication error per contract, optionally with an error code indicating token expiration.
2. Client checks session/refresh state.
3. If the refresh token is valid, client executes a single refresh for the session.
4. Client retries the original request up to policy limits, only for requests safe to retry.
5. If refresh fails due to revoked/expired/reuse, clear appropriate local state and prompt re-login.

Do not retry infinitely. Never replay non-idempotent operations without an idempotency key or transaction status verification.

### 11.2. Avoiding Refresh Storms

If 20 concurrent requests all receive 401, each one should not independently send the refresh token. Clients should use single-flight/locking: one request refreshes while others await the result before proceeding. Across browser tabs, proper coordination is required without storing refresh tokens in unsafe locations.

### 11.3. Storing Tokens Safely by Client Type

- **Browser SPA:** Prefer a BFF architecture where suitable to keep tokens server-side; avoid storing long-lived bearer tokens in `localStorage` if safer alternatives exist. Cookies require CSRF and XSS protections per architecture.
- **Mobile:** Use OS-provided secure storage; protect device context and handle backups/restores per policy.
- **Backend services:** Use secret managers, workload identities, or token exchange; never hardcode refresh tokens in source code.
- **CLI:** Use OS credential stores or appropriate device authorization flows; avoid writing tokens to world-readable files.

Expiry does not compensate for insecure token storage. Even with short-lived access tokens, a leaked refresh token can still enable prolonged unauthorized access.

## 12. Pseudocode for Expiry Verification and Refresh

### 12.1. Resource Server Verifying a JWT Access Token

```text
validateAccessToken(token):
    claims = verifySignatureWithTrustedIssuerKey(token)
    require claims.iss == configuredIssuer
    require expectedResource in claims.aud
    require claims.exp exists

    now = trustedUtcClock()
    require now < claims.exp + configuredSmallLeeway

    if claims.nbf exists:
        require now + configuredSmallLeeway >= claims.nbf

    require tokenAlgorithmIsAllowed(token)
    require requiredScopeIsPresent(claims)
    require subjectAndTenantPolicyAllows(claims)

    return authenticatedPrincipal(claims)
```

Pseudocode is illustrative only. How leeway is applied must align with the library and policy; the `exp` check must accurately reflect expiration semantics. The JWT verification library should handle time claims, algorithms, key selection, and parsing errors properly; never roll custom cryptographic verification.

### 12.2. Authorization Server Rotating a Refresh Token

```text
refreshSession(presentedRefreshToken, clientContext):
    tokenRecord = lookupRefreshTokenVerifier(presentedRefreshToken)
    require tokenRecord exists
    require tokenRecord.status == "active"
    require tokenRecord.clientId == clientContext.clientId
    require tokenRecord.expiresAt > trustedUtcClock()
    require tokenRecord.session.status == "active"

    with atomicTransaction:
        consumeExactlyOnce(tokenRecord.id)
        newRefreshToken = generateHighEntropyToken()
        storeVerifier(newRefreshToken, sameFamily, clientContext)
        newAccessToken = issueAccessToken(
            subject = tokenRecord.subject,
            audience = clientContext.allowedAudience,
            scopes = currentAllowedScopes(tokenRecord.subject)
        )
        return newAccessToken, newRefreshToken
```

In production implementations, an already-consumed token must be distinguished from a nonexistent token; reuse policies may revoke the token family. The transaction must be atomic so two concurrent requests cannot create two unintended refresh branches. Client authentication, sender-constraining, rotation, retry tolerance, and logging must also be addressed.

## 13. Practical Scenario: Unexpired Token After Employee Offboarding

**Context:** Employee An logs in using a passkey. The authorization server issues an access token expiring in 15 minutes and a long-lived refresh token. Two minutes later, HR updates An's status to terminated. A service verifies only the JWT signature and `exp`, so it keeps accepting the token for the remaining 13 minutes. The refresh token was marked revoked at the authorization server, yet the current access token has not been revoked at the resource server.

**Analysis:**

1. Passkey authentication succeeded legitimately at login time; initial credentials were valid.
2. Account/membership changed after the token was issued.
3. Self-contained JWTs do not automatically reflect offboarding status unless the API checks live status or revocation.
4. Revoking the refresh token stops new token issuance, but does not automatically invalidate already-issued access tokens.
5. During the remaining window, requests may still succeed if the resource server verifies only signature and expiry.

**Control Options:**

- Short access token lifetimes aligned with risk to bound the stale window.
- Resource servers checking account/session status or token version for sensitive operations.
- Using introspection or denylists when rapid revocation is needed, tuning cache TTLs carefully.
- Publishing account-disable events to session/token systems and services needing updates.
- Revoking sessions and refresh tokens; evaluating sender-constrained tokens and active sessions.
- Not relying solely on HR events; maintaining sync-failure handling and auditing.

**Question:** Should account status be checked on every request? It depends on sensitivity, latency, and architecture. Low-risk read APIs may rely on short-lived access tokens; administrative, financial, or credential-changing operations may require verifying live status. Policy must explicitly state the acceptable risk window.

## 14. Token Expiry Design Checklist

- [ ] Distinguish access tokens, refresh tokens, ID tokens, session cookies, and API keys.
- [ ] Each credential type has clear expiry, owner, verification point, and purpose.
- [ ] For JWTs, verify signature/issuer/audience before trusting `exp`, `iat`, `nbf`.
- [ ] Understand `NumericDate` is seconds since Unix epoch; avoid millisecond confusion.
- [ ] Choose access token lifetimes based on resource value, revocation capability, client type, and UX.
- [ ] Refresh tokens are protected, client-bound, rotated/reuse-detected, and revocable.
- [ ] Handle concurrent refreshes, retries, and token families atomically.
- [ ] Distinguish idle timeout, absolute session lifetime, cookie expiry, and access token expiry.
- [ ] Maintain revocation mechanisms for lost devices, offboarding, permission changes, or compromise.
- [ ] When using offline JWTs, understand revocation limits before expiry; consider introspection/version/denylist.
- [ ] Synchronize clocks and enforce small, consistent leeway across services.
- [ ] Control cache TTLs, key rotation, and multi-region consistency.
- [ ] Clients implement single-flight refresh, bounded retries, and idempotency for eligible requests.
- [ ] Store tokens appropriately for browser/mobile/backend; never log tokens.
- [ ] Test expiry, `nbf`, clock skew, revoked tokens, refresh reuse, race conditions, and multi-device logout.

## 15. Self-Check Questions

**1. Does an expired access token mean the login session has expired?**  
No. Access tokens and sessions can have separate lifecycles. An app can refresh an access token while the session and refresh credential remain valid.

**2. Is a JWT with a future `exp` sufficient to accept it?**  
No. You must verify signature, issuer, audience, algorithm, time bounds, and required claims/policies. Self-asserted payloads cannot be trusted.

**3. Can a refresh token be sent to a resource server to call an API?**  
No. Refresh tokens are presented to the authorization server to request new access tokens, not as API authorization credentials.

**4. Does revoking a refresh token automatically invalidate existing access tokens?**  
Not necessarily. Access tokens may still be accepted until expiry if resource servers do not check revocation or other live state.

**5. Why are access tokens usually shorter-lived than refresh tokens?**  
Because access tokens are sent frequently to resource servers and face higher exposure risk; short lifetimes limit the abuse window. Refresh tokens require strong protection because they can mint new tokens.

**6. What is the impact of large clock-skew leeway?**  
It widens or shifts the token acceptance window, potentially allowing tokens to be accepted well past expiry or before `nbf`. Leeway must stay small, uniform, and grounded in observed drift.

**7. Why must refresh rotation handle race conditions?**  
Multiple tabs or concurrent requests can present the same refresh token simultaneously. Without coordination and atomic updates, the system could create multiple token branches or mistake legitimate retries for malicious reuse.

**8. When an employee leaves, what revokes access faster than waiting for a JWT to expire?**  
Combining session/refresh token revocation, introspection, denylists or token-version checks, and publishing account-status events to resource servers based on risk level.

**9. Should sessions be extended indefinitely whenever a user is active?**  
Not by default. Sliding/idle timeouts should be paired with absolute lifetimes and step-up/re-authentication for sensitive operations.

**Remember:** Token expiry limits how long a credential is accepted, but does not replace revocation, session management, or authorization. Distinguish each token type, validate time claims per protocol, protect refresh tokens and handle rotation/reuse, and synchronize clocks, caches, and account state so access terminates on time across the entire distributed system.
