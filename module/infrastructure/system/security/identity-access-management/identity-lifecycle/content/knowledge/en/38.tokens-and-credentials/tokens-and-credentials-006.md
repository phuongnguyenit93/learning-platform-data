# Token Expiration in IAM: Token Lifetimes, Renewal, and Access Revocation Across the Identity Lifecycle

## 1. What Is Token Expiration?

In **Identity and Access Management (IAM)**, **Token expiration** is the mechanism of **limiting the timestamp or time window during which a token can still be accepted** according to the rules of the issuer, the verifier, and applicable policies. Once past its expiration mark, the token must no longer be used to prove access rights within the scope that token represents.

For example, an **OAuth 2.0 access token** is issued at 09:00 and expires at 09:15. After 09:15, an API verifying the token properly must reject that access token, even if the user remains logged into the application. The client can request a new token if a valid **session or refresh grant** remains, yet that must be decided based on current identity status and privileges.

In practice, “token expiration” can refer to several distinct token types: **access tokens, ID tokens, refresh tokens, session tokens, API tokens, signed assertions, or device enrollment tokens**. You cannot take the lifetime and behavior of one type and apply it to every type.

**Token expiration is part of the access lifecycle, but it does not replace revocation or deprovisioning.** If an employee becomes a **Leaver** at 10:00 and their token expires at 10:30, simply waiting until 10:30 to stop access can violate offboarding policies. Conversely, a token just expiring does not mean the user lost all permissions: a valid renewal flow may issue a new token with appropriate scopes.

Within the **Security — Identity Access Management — Identity Lifecycle** module, this content connects to **Joiner–Mover–Leaver (JML)**, **IdP, SSO, OAuth/OIDC, SCIM, RBAC/ABAC/PBAC, service accounts, auditing**, and the goal of reducing **residual access**.

### After This Lesson, Learners Can

1. Distinguish the lifetimes of access tokens, ID tokens, refresh tokens, sessions, and credentials.
2. Understand JWT **`exp`, `nbf`, `iat`**, `NumericDate`, and clock skew accurately.
3. Design TTLs by purpose, risk, client type, and revocation capability.
4. Understand refresh flows, refresh-token rotation, and signals of replay/reuse.
5. Distinguish expiration, revocation, logout, suspension, deprovisioning, and key rotation.
6. Verify tokens properly at authorization servers, API gateways, and resource servers.
7. Handle privilege changes on **Joiner, Mover, Leaver**, or when a non-human account owner changes.
8. Design monitoring, auditing, time-boundary testing, and reconciliation against actual privileges.

## 2. Why Must Tokens Have Expiration?

Tokens are often used as **replayable proof of authorization or authentication**. If someone else captures a valid bearer token, they can attempt to use it within its permitted scope. **Short lifetimes limit the window of abuse**, yet do not by themselves prevent actions inside that window.

Key reasons for setting expiration:

| Goal | What Improves | Limitations |
| --- | --- | --- |
| **Limit token leak risk** | Stolen tokens have a finite validity window | Attackers can still act before expiration |
| **Force policy re-issuance** | New tokens can reflect updated roles/scopes | Old tokens may keep being accepted while unexpired |
| **Reduce residual access** | Old tokens stop working after expiration | Does not replace immediate revocation on Leaver |
| **Support short-lived workload tokens** | Avoids storing long-lived secrets for every API call | Trust policies and issuers must still be protected |
| **Reduce reliance on instant state updates** | Some JWT systems verify signatures and time locally | Harder to revoke early if validated strictly offline |
| **Cap privileged session windows** | Limits duration of JIT/PAM privileges | Still requires closing sessions and checking target rights |

**A short TTL does not automatically make an app secure** if tokens are logged, sent to the wrong audience, stored where clients can be hijacked, or APIs skip object-level authorization.

## 3. Distinguishing Tokens, Credentials, Grants, Sessions, and Entitlements

| Concept | Nature | Can It Expire? | Typically Managed By |
| --- | --- | --- | --- |
| **Credential** | Secret/key/certificate authenticating a subject | Yes, depending on type | IdP, CA/PKI, vault, platform |
| **OAuth access token** | Proof for calling protected resources | Yes, usually short-lived | Authorization server and resource server |
| **OIDC ID token** | Token representing user authentication event for client | Yes; OIDC ID Tokens require `exp` | OpenID Provider and OIDC client |
| **Refresh token** | Credential to request new access tokens | May have inactivity/absolute lifetime and revocation | Authorization server |
| **Authorization grant** | Basis allowing client to receive tokens/scopes | Revocable, time-bounded | Authorization server and user/policy |
| **Session** | User/device login state | Idle timeout and absolute timeout | IdP/app/PAM |
| **Entitlement** | Business permission granted to an identity | May start/end per policy | IAM/IGA, app owner, resource server |
| **API key** | System-issued credential to call APIs | May have expiry/rotation; not necessarily JWT-based | API provider |
| **Certificate** | CA-signed attestation of public key/subject | `NotBefore`/`NotAfter` | PKI/CA and TLS verifier |

A **still-valid refresh token** does not guarantee the authorization server must issue an access token with the same privileges as before. Prior to renewal, policy can inspect **client, user status, employment relation, consent, entitlement, risk, and grant state**.

A **revoked entitlement** does not automatically expire an offline-verified JWT access token. The two stay consistent only through **revocation, introspection, security epochs, denylists, online authorization, or suitable TTLs**.

## 4. Major Token Types and Their Purposes

| Token | Who Receives/Verifies It? | Purpose | Mistakes to Avoid |
| --- | --- | --- | --- |
| **Access token** | Resource server/API matching audience | Access protected resources | Using an ID token in place of an access token |
| **ID token** | OIDC relying party/client | Verify authentication result for client | Sending an ID token to call APIs as an access token |
| **Refresh token** | Authorization server/token endpoint | Request new tokens under grant | Sending a refresh token to a resource server |
| **Session cookie** | Application or IdP matching origin | Maintain app/SSO session | Treating session cookies and OAuth tokens as identical |
| **Client assertion** | Authorization server/verifier | Authenticate client via signed proof | Using assertion outside its intended audience |
| **Device-bound proof** | Verifier supporting sender constraints | Prove client holds the key bound to token | Treating proof as a substitute for user/device authorization |
| **Personal Access Token (PAT)** | Product/API vendor | Call APIs under account/token privileges | Assuming PATs auto-expire like all OAuth tokens |
| **Recovery/enrollment token** | Recovery/enrollment service | One-time bounded sensitive action | Reusing single-use tokens or logging them |

**A token's name does not dictate its format.** An OAuth access token can be an **opaque string** or a **JWT** depending on the Authorization Server and API contract. Never attempt to decode every access token as a JWT.

## 5. Timeline: Token Lifetime Differs from Session Lifetime

**Hypothetical** example:

~~~text
09:00  User logs into SSO, creating a session capped at 17:00
09:01  Client receives access token A, exp=09:16
09:14  Client uses refresh grant to obtain access token B, exp=09:29
09:16  Token A expires; B may remain valid
09:20  HRIS confirms Mover; old role revoked per policy
09:21  Authorization server re-evaluates; new tokens drop old scope
09:29  Token B expires per exp
17:00  SSO session hits absolute timeout if not terminated earlier
~~~

**An IdP session valid until 17:00 does not mean access token A remains valid after 09:16.** **Token B valid until 09:29 does not prove Mover privileges were cut at the API at 09:20**, if the resource server hasn't learned of the privilege change.

~~~mermaid
sequenceDiagram
    participant U as User/Workload
    participant C as OAuth client
    participant AS as Authorization Server/IdP
    participant RS as Resource Server
    U->>C: Start valid session
    C->>AS: Request access token under grant
    AS-->>C: Token A, exp=T1
    C->>RS: Send Token A before T1
    RS-->>C: Permit when token and policy valid
    Note over C,AS: Near T1: renew per grant if permitted
    C->>AS: Refresh or obtain new token
    AS-->>C: Token B, exp=T2, current scopes
    C->>RS: Send Token A after T1
    RS-->>C: 401/invalid_token
    C->>RS: Send valid Token B
    RS-->>C: Decision per token and actual rights
~~~

The diagram illustrates one pattern. In **client credentials**, workloads typically **request new access tokens via client credentials**, without needing a refresh token. Other flows may require user interaction, consent, or step-up when an old grant no longer suffices.

## 6. TTL, `expiresAt`, Absolute vs. Sliding Expiration

**TTL (Time To Live)** is the expected duration a token/session remains acceptable. **`expiresAt`** is the absolute timestamp. Distinguish:

| Mechanism | Meaning | Example |
| --- | --- | --- |
| **Fixed/absolute expiration** | Expires at a fixed mark; usage does not extend it | Access token A `exp=09:16` |
| **Idle/inactivity timeout** | Expires after a period with no valid activity | App session stops after 20 minutes of inactivity |
| **Sliding expiration** | Valid activity can extend the deadline within bounds | Session extends while user stays active |
| **Maximum/absolute session lifetime** | Hard cap regardless of continuous activity | Session terminates or forces reauthentication per policy |
| **Refresh-token inactivity expiry** | Grant expires if no refresh occurs within threshold | Refresh token invalidated after idle window |
| **Credential/certificate expiry** | Authentication proof itself reaches `NotAfter` or `expiresAt` | Client certificate reaches deadline |
| **Entitlement/access `endAt`** | Business privilege ceases after approved duration | Project role ends when handover finishes |

**Sliding session expiration must not extend an already-issued JWT access token by shifting a client-side clock.** To obtain a fresh token deadline, the issuer must **mint a new token** or use a stateful token mechanism with a corresponding contract.

If an **absolute maximum** exists, continuous refreshing must not exceed that hard cap, barring authorized and audited reauthentication/regrant flows.

## 7. JWT `exp`: Value and Meaning

For a **JSON Web Token (JWT)**, the **`exp` (Expiration Time)** claim identifies the timestamp **on or after which** the token **must not be accepted** for processing, except for a small valid configured clock skew tolerance. Under JWT representation, **`exp` is a `NumericDate`**, typically seconds since the Unix epoch—not milliseconds and not an arbitrary date string.

Example **illustrative payload with sensitive data redacted**:

~~~json
{
  "iss": "https://idp.example.invalid",
  "sub": "iam-user-482",
  "aud": "reports-api",
  "iat": 1795405200,
  "nbf": 1795405200,
  "exp": 1795406100,
  "scope": "reports:read",
  "jti": "token-reference-482-001"
}
~~~

The difference **`exp - iat = 900` seconds**, or 15 minutes. Numbers and URLs are illustrative only, not real tokens or mandatory defaults.

### Common Misconceptions

- **`exp` is an absolute timestamp**, not a duration.
- **JWTs do not default to 15 minutes**; issuer/profile/policy determines TTL.
- A generic JWT might omit `exp` if its profile allows, yet **authorization profiles used in production should require appropriate expiration**. In **OIDC ID Tokens**, `exp` is a required claim.
- Never treat **browser time** as authoritative for deciding token expiration; enforcement happens at verifiers/servers.
- A token with a plausible `exp` payload yet **invalid signature, wrong issuer, or mismatched audience** must still be rejected.

## 8. `NumericDate`: Seconds, Milliseconds, UTC, and Formatting

In JWTs, **`NumericDate`** represents seconds since the Unix epoch in UTC. Non-integer values may be used where agreed, though most systems in practice use whole seconds.

~~~text
iat = 1795405200  # Unix epoch seconds (illustrative)
exp = 1795406100
ttl = exp - iat   # 900 seconds

WRONG: exp = currentTimeMillis() + 900
WRONG: verifier compares NumericDate against epoch milliseconds
RIGHT: time values in matching units, verified server-side
~~~

**Mixing up seconds and milliseconds** can make tokens valid for thousands of years or expire immediately. Another bug is adding **local timezone offsets twice** when converting to Unix timestamps. Unix epoch/Instant is already absolute; timezones apply only to display or business schedules.

**Never trust `exp` simply because JSON parses.** Expiration checking must occur after or alongside trusted token verification, including issuer, signature/MAC, algorithm, audience, and token type.

## 9. How Do `exp`, `nbf`, and `iat` Differ?

| JWT Claim | Meaning | Proper Verification |
| --- | --- | --- |
| **`exp`** | Timestamp when token is no longer accepted | Reject on/after `exp`, with bounded skew leeway if policy allows |
| **`nbf`** (*Not Before*) | Earliest timestamp token can be accepted | Do not accept before `nbf`, minus valid skew leeway |
| **`iat`** (*Issued At*) | Timestamp issuer says token was issued | Aids age calculation, anomaly checks, and max-age policies |
| **`auth_time`** (OIDC) | Timestamp user actually authenticated | Used when client demands freshness/reauthentication |
| **`jti`** | JWT identifier if provided by issuer | Useful for audit/replay detection/denylists if contract supports |

**`iat` is not expiration.** A token with an `iat` in the past does not expire if `exp` remains future, unless the system imposes an extra max-token-age rule. **`nbf` cannot replace `exp`**: it only bounds the start of validity.

**`auth_time` also differs from `iat`**: an ID Token may be issued after an earlier user authentication; when fresh authentication is required, inspect `auth_time`/`max_age` or suitable assurance policies rather than inferring recent MFA from token issuance time.

## 10. Clock Skew/Leeway: Reasonable Tolerance, Not Privilege Extension

Issuer, gateway, and resource server clocks can drift. Some verifiers allow a **small leeway** around `exp`/`nbf` to absorb clock skew or transit delays.

~~~text
T0 = token exp
Client sends request near T0
Resource server clock may run ahead or behind issuer

Verifier:
    verify full token and claims
    apply policy-configured bounded leeway
    log clock source and drift anomalies
~~~

**Leeway must never become “an extra 30 minutes of use” because a user is busy.** Large tolerances widen token leak windows and undermine deadline-driven privilege cutoffs.

For **Leaver/compromise**, rapid revocation mechanisms per risk policy are needed; never rely on leeway or waiting out TTL. Synchronize and monitor node clocks, and log **`eventTime`/`receivedAt`** for investigations.

## 11. What Must the Resource Server Check Beyond `exp`?

An API receiving a JWT access token must not just execute **decode → read `exp` → Permit**. Depending on the token profile, verify:

1. Does the token have the right format/type supported by the API without exceeding parser limits?
2. Is the **Signature/MAC** verified using trusted keys and issuer-configured algorithms?
3. Is **`iss`** in the trust policy, without fetching keys unconditionally from token-supplied URLs?
4. Is **`aud`** targeting the exact resource server/API?
5. Are **`exp`**, **`nbf`**, token-age limits, and clock skew valid?
6. Are **client/subject/tenant** bound to the right namespace and token type?
7. Do **scope, role, and resource/action authorization** fit current business rules?
8. Should **revocation/security epoch/grant state** be checked based on risk level?
9. For **sender-constrained tokens**, is the key/client proof valid?
10. Is the outcome enforced at the **PEP/backend**, with proper audit and `reasonCode`?

**Never pick the signing algorithm solely from the JWT header while skipping allowlists and key policies.** Guard against **algorithm confusion**, mistaking ID Tokens for access tokens, and cross-API/issuer token mix-ups.

A validly signed token **only proves the issuer minted those claims**, not that entitlements still match current HR/project state.

## 12. JWT Access Tokens vs. Opaque Access Tokens

| Criterion | JWT / Self-Contained Token | Opaque / Reference Token |
| --- | --- | --- |
| Resource server check | Can verify signature and claims offline | Usually requires introspection/gateway/stateful lookup per contract |
| `exp` validation | Token `exp` claim if required by profile | `active`/`exp` metadata returned by authoritative system |
| Early revocation | May require denylist, epoch, online check, or short TTL | Centralized state updates and introspection |
| Outage impact | Sometimes keeps validating offline | May depend on introspection availability |
| Privilege freshness | Claims may be stale until token expires | Can reflect fresher state if implemented properly |
| Risks | Stale bearer token leaks, cache/policy drift | Stale introspection cache, centralized dependency |

**An opaque token is not a random string you decode yourself to find `exp`.** Resource servers must follow the issuer's contract, typically via introspection or a token validation service.

**JWTs are not guaranteed to stay accepted until `exp`.** APIs can perform additional online entitlement/revocation checks. Conversely, **opaque tokens can be cached too long**, making `active` decisions stale. Both require a clear policy on **maximum tolerable staleness**.

## 13. Expiration Differs from Revocation, Logout, and Account Disabling

| Mechanism | Meaning | What May Still Persist |
| --- | --- | --- |
| **Expiration** | Token naturally expires at its timestamp | Other sessions, refresh tokens, or entitlements |
| **Revocation** | Authoritative issuer/system marks token/grant unusable | Issued tokens at resource servers lacking status checks |
| **Logout** | Ends one or more sessions depending on app/IdP | API keys, other access tokens, or local SaaS sessions |
| **Disable user** | Blocks account from continuing per IdP policy | PATs/local accounts, offline JWTs, device credentials |
| **Remove entitlement** | Withdraws business privileges, roles/groups/ACLs | Old tokens holding privilege claims or caches |
| **Rotate signing key** | Swaps key used to sign tokens | Old tokens may still be accepted during overlap window |
| **Revoke refresh grant** | Blocks minting new access tokens via that grant | Already-issued access tokens may stay unexpired |
| **Expire certificate** | Certificate passes `NotAfter` | Existing TLS sessions/other tokens might not drop |

**Expiration is a time condition; revocation is a current-state condition.** When access must end immediately, never cite “the token expires in 15 minutes” as proof access was revoked at the policy deadline.

## 14. Categorizing Expiration Milestones to Design

An application may simultaneously manage:

~~~text
userSessionIdleTimeout      -> inactive too long
userSessionAbsoluteTimeout  -> hard session cap
accessTokenExpiresAt        -> exp of API-calling token
refreshTokenIdleExpiresAt   -> unused refresh grant deadline
refreshTokenAbsoluteEnd     -> hard cap of grant
authenticationFreshness     -> acceptable window since auth_time
entitlementEndAt            -> business privilege revocation mark
employmentEndAt             -> employment relationship end
clientCredentialExpiresAt   -> key/certificate/secret expiry
emergencyAccessEndAt        -> JIT/PAM lease deadline
~~~

**Never use a single `SESSION_TIMEOUT` variable for all of these.** If `entitlementEndAt` arrives before access token `exp`, the resource server must enforce the privilege cutoff; if a refresh token expires while an access token remains unexpired, the two outcomes differ.

Relative durations like “two business days” must be **resolved into exact effective timestamps per policy and calendar**; token `exp` itself is an absolute instant and carries no concept of business days.

## 15. Choosing TTLs Based on Risk and Control Capabilities

There is **no universal TTL** suited to every OAuth access token, client, data system, or risk level.

| Context | Factors to Weigh |
| --- | --- |
| **Standard data API** | Token storage, risk level, refresh UX, online revocation |
| **Production administrator** | JIT window, PAM session, step-up, rapid revocation |
| **Finance/PII/secrets** | Data classification, action sensitivity, fresh entitlement checks |
| **Mobile/offline client** | Connectivity, credential theft, device-bound tokens |
| **Browser client** | XSS/session fixation, BFF/cookie strategy, token exposure |
| **Machine-to-machine** | Automated token acquisition, workload identity, issuer availability |
| **Offline IoT/OT** | Time sync/revocation capability and operational safety |
| **Cross-tenant integration** | Audience/resource specificity, sponsor, and contract end |
| **Break-glass/emergency** | Short limit, independent auditing, hard cutoff, containment |

Shorter TTLs reduce exposure windows **yet increase token re-issuance frequency**, raising authorization server dependency and availability risk. Longer TTLs ease token endpoint load yet widen the window for stolen tokens or stale claims.

As a **hypothetical example**, not a default standard: internal access tokens might use a 10–20 minute TTL; privileged admin sessions might be further bounded by short JIT leases and live policy checks; M2M tokens might match automatic re-acquisition cadence. Choose values based on **threat models and revocation capabilities**, never blindly copying another product.

## 16. Issuing New Tokens: TTLs Must Derive from Trusted Policies

Authorization servers typically evaluate:

- Client identity, grant type, and client registration policy.
- User identity/assurance if a user is involved.
- Employment/sponsorship and access eligibility.
- Requested audience/resource and scopes.
- Role/ABAC conditions, risk tier, and consent where applicable.
- Client type and credential protection strength.
- Remaining session/grant absolute lifetime.
- Token binding/revocation policies.

Conceptual example:

~~~text
effectiveTtl = min(
    allowedAccessTokenTtlForClient,
    allowedTtlForResourceSensitivity,
    remainingGrantLifetime,
    remainingApprovedAccessWindow
)

if effectiveTtl <= 0:
    denyTokenIssuance()
else:
    token.exp = trustedNow + effectiveTtl
~~~

This is **pseudocode**. Some systems cannot bake every deadline into `exp` because deadlines shift after issuance; they must rely on fast **online policy checks/revocation** at the API. Crucially, never let newly issued tokens stay valid past an already-approved cutoff if policy forbids it.

## 17. Refresh Tokens: Getting New Access Tokens Is Not Extending Old Ones

A **refresh token** lets a client request a new access token from the authorization server when both client and grant qualify. Typical cycle:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: Valid authorization grant
    AS-->>C: Access Token A + Refresh Token R1 (if issued)
    C->>RS: Use A before exp
    RS-->>C: Access per policy
    Note over C,RS: A near expiry or expired
    C->>AS: Refresh with R1, client auth if required
    AS->>AS: Check grant, revocation, client, scope and rotation
    AS-->>C: Access Token B + Refresh Token R2 if rotated
    C->>RS: Send B
    RS-->>C: Decision based on B and current authorization
~~~

**Not every OAuth grant issues a refresh token**, and **client credentials generally need none**: workloads fetch new access tokens directly via client auth/trust. An **expired or revoked grant** must not revive simply because the client holds an old refresh token.

**Access token A expiring** may lead to a valid refresh, yet does not prove the user just completed MFA again. For actions requiring fresh authentication, client/IdP may need **reauthentication or step-up**.

## 18. Refresh-Token Rotation and Reuse Detection

**Refresh-token rotation** issues a new refresh token when a client uses the current one, while invalidating the old token. It reduces the risk that **a copied token can be reused indefinitely**, and enables reuse detection.

~~~text
R1 (ACTIVE) -> successful refresh -> R2 (ACTIVE)
R1 -> INVALIDATED
R2 -> successful refresh -> R3 (ACTIVE)
R2 -> INVALIDATED

Reuse:
    R1 presented again after being invalidated
    -> may be replay/credential theft or abnormal client retry
    -> handle per family policy, log, revoke, and require reauthentication if needed
~~~

**Detecting reuse does not conclusively identify the attacker.** Concurrent retries, lost responses, multiple tabs, or client instances sharing one refresh token can produce identical symptoms. Design for **atomic rotation, token family state, concurrency handling, and auditing**.

For **public clients**, modern secure practice generally requires **refresh-token rotation or sender constraints** appropriate to environment and profile; deployment policies must weigh token theft, client type, and applicable standards.

## 19. Refresh-Token Families: Inactivity and Absolute Maximums

A system can use a **token family** to manage multiple refresh tokens derived from the same grant.

| Attribute | Purpose |
|---|---|
| **`familyId`/`grantId`** | Tracks lineage across rotations |
| **`currentTokenRef`** | Currently valid token |
| **`lastUsedAt`** | Drives inactivity timeout |
| **`absoluteExpiresAt`** | Prevents refreshing past hard cap |
| **`revokedAt`/reason** | Identifies grant invalidation |
| **`clientBinding`** | Binds family to client/credential per policy |
| **`rotationVersion`** | Prevents races and duplicate retries |
| **`riskEventRef`** | Logs reuse/compromise or special policy actions |

**Each rotation must not push `absoluteExpiresAt` forward infinitely by default.** If policy caps a grant at 30 days max, issuing R2/R3 only refreshes within **the approved grant limit**, absent separate reauthorization/reauthentication.

When a refresh token in a family shows suspected replay, policy may revoke the whole family to cut access, balancing impact and providing a **safe reauthentication path**. Never log raw refresh tokens during investigation.

## 20. Storage and Token Exposure Across Client Types

| Client | Risks | Control Direction |
|---|---|---|
| **Browser SPA** | XSS steals access/refresh tokens if stored in JS-readable storage | Minimize browser token scope; consider BFF/secure session cookies |
| **Backend/BFF** | Session cookie or server-side token store leakage | `HttpOnly`/`Secure`/`SameSite` as needed, CSRF protection, server-side store |
| **Native mobile** | Device compromise, credential backups, app extraction | OS secure storage, PKCE, sender constraint if supported |
| **Confidential server** | Secret leaks from configs/logs, CI/CD | Vault, managed identity, short-lived tokens, key rotation |
| **CLI** | Cached tokens on shared workstations | File permissions, OS keystore, logout/revocation |
| **IoT/OT device** | Hard key and clock management | Hardware keys if available, gateways, TTL, offline policies |

**Token expiration does not fix XSS or log leaks.** Once a bearer token is stolen, attackers can exploit it immediately within its window; enforce **storage protection, sender constraints where fit, and anomaly detection**.

Never place **refresh tokens or client secrets** in URLs, query strings, telemetry, screenshots, or general-purpose application logs. When using session cookies, evaluate **CSRF, same-site behavior, domain/path scope, and logout semantics**.

## 21. SSO Sessions, Application Sessions, and Tokens Must Be Managed Separately

In an SSO architecture, all of these can coexist:

1. **IdP session**: user logged in with specific authentication assurance.
2. **Application session**: independent cookie or server-side session.
3. **ID token**: authentication outcome consumed by client at login time.
4. **Access token**: used to call APIs matching audience.
5. **Refresh token/grant**: used at authorization server to obtain new tokens.
6. **Target/SaaS session**: may exist independently outside the IdP.

~~~text
SSO session: ACTIVE
App cookie: ACTIVE
Access Token A: EXPIRED
Refresh grant: ACTIVE
Target local session: UNKNOWN

=> Client may need to request Access Token B; must not keep sending A.
=> On user Leaver, must handle grants, sessions, and target access together.
~~~

**Signing out of one app does not automatically sign out of all apps**, and **clearing browser cookies does not guarantee server-side refresh tokens are revoked**. SSO logout, front/back-channel logout, and session revocation depend on platform support and contracts.

## 22. OIDC ID Token Expiration and Authentication Freshness

An **OIDC ID Token** enables an **OpenID Connect Relying Party** to verify that a user was authenticated by an OpenID Provider, using ID-token-specific claims and checks.

An OIDC client typically must verify:

- **`iss`, `aud`, `exp`, `iat`** per ID Token validation profile.
- Signature/MAC per client/issuer configuration and allowed algorithms.
- **`nonce`** when required by flow and client to prevent token injection/replay.
- **`azp`** and related audience rules where applicable.
- **`auth_time`/`acr`/`amr`** if policy demands fresh/step-up authentication.

**An expired ID Token does not mean the user's IdP session ended**; apps can follow appropriate flows to re-verify or maintain sessions per policy. Conversely, **an unexpired ID Token must never substitute for an access token when calling APIs**.

For sensitive actions, **`max_age` or step-up** verifies human authentication freshness; never treat “a freshly issued access token” as proof the user just entered MFA.

## 23. How OAuth Flows Affect Token Lifecycles

| Flow / Mechanism | Scenario | Expiration Notes |
|---|---|---|
| **Authorization Code + PKCE** | Suitable web/native/public clients | Expired access token may trigger refresh or re-authorization |
| **Client Credentials** | Non-interactive service-to-service | Client requests new token via valid credential/trust |
| **Device Authorization Grant** | Input-constrained devices | User/device codes and polling have separate deadlines; distinct from device enrollment |
| **Token Exchange** | Cross-service delegation where supported | New token gets its own audience/scope/TTL and source constraints |
| **Refresh Token Grant** | Obtaining new access tokens | Must check grant, client, rotation, and absolute lifetime |
| **JWT/Client Assertion** | Proving client via signed assertion | Assertion has its own short expiry, anti-replay, and exact audience |

**Do not use legacy or unrecommended flows** merely to easily obtain long-lived refresh tokens. Pick mechanisms based on trust model, public/confidential client type, environment, and credential protection.

**Expired device authorization verification codes** do not mean the physical device was deregistered, just as **failed token exchange** does not prove an account is Leaver.

## 24. Machine-to-Machine: Short-Lived Access Tokens Still Need Tight Trust

For **service accounts, managed identities, Kubernetes workloads, CI/CD, and OAuth client credentials**, token lifecycles differ from interactive users:

~~~text
Workload identity validated
    -> issuer/trust policy verifies source
    -> obtains short-lived token for target audience
    -> calls API within scope/tenant
    -> token expires
    -> obtains new token if workload and trust remain eligible
~~~

Reviews should verify **issuer, subject/namespace/repository, audience, allowed roles, TTL, signing keys, client credentials, and owner**. Short token TTLs cannot save a trust policy where **any repository can assume `production-admin`**.

When a service is decommissioned, **stop issuing new tokens** and verify already-issued tokens, sessions, service principals, and direct grants can no longer access resources. A human owner leaving (Leaver) does not mean the workload must be deleted; **transfer ownership and rotate/revoke credentials previously controlled by the departing staff member**.

## 25. Bearer Tokens vs. Sender-Constrained Tokens

A **bearer token** can be used by whoever holds the string if the resource server applies no extra binding. On exposure, TTL only caps how long it can be misused.

A **sender-constrained access token** binds the token to a client key or cryptographic proof. Architectures may use:

- **Mutual TLS (mTLS)** to bind access tokens to client certificates where supported.
- **DPoP** (Demonstrating Proof of Possession) to bind access tokens to public keys and require per-request proofs.

At the resource server, beyond `exp`/issuer/audience/scope, verify **matching key, request method/URI binding, and anti-replay** per protocol. **A DPoP proof's own timestamp does not replace access token `exp`**; an expired access token remains invalid even with a brand-new proof.

**Sender constraints do not guarantee workload safety**: malware inside a process holding the private key can still make the client sign requests within its window. Key protection, narrow scopes, auditing, and revocation remain vital.

## 26. Token Expiration Differs from Client Secrets, Private Keys, and Certificates

**Client credentials** are used to **request tokens**, whereas **access tokens** are used to call resource servers. Each has distinct lifetimes and revocation semantics.

| Artifact | Example | What Happens on Expiry | Separate Handling Required |
|---|---|---|---|
| **Access token** | JWT hits `exp` | API must reject that token past expiry | Other access tokens and entitlements |
| **OAuth client secret** | Secret used at token endpoint | Client cannot authenticate to get new tokens | Issued tokens, copied old keys/secrets |
| **Signed client assertion** | JWT authenticating client | Old assertion unusable | Signing key and client policy |
| **X.509 certificate** | mTLS client certificate | TLS verifier should reject cert outside validity window | CRL/OCSP/revocation, open TLS sessions |
| **Private key** | Key bound to device/workload | Keys lack JWT-style `exp` on their own | Certificates, trust mappings, compromise, rotation |
| **PAT/API key** | SaaS-issued token | Behavior depends on API provider | Key inventory, revoke/readback, API sessions |
| **Refresh token** | OAuth grant R2 | Cannot mint new access tokens with R2 once invalid | Unexpired access tokens and grant family |

**Issuing a new certificate does not automatically expire old access tokens**, and a **revoked client secret does not automatically invalidate already-issued JWT access tokens** unless APIs verify relevant state.

Therefore, governance must track separate lifecycles: **credential issuance/rotation, token issuance/expiry, entitlement validity, session lifetime, and target access enforcement**.

## 27. Expiration in Offline Access and Intermittent Networks

Mobile, edge, IoT, or OT applications may need to function without connectivity. This creates tension between **operational availability** and **prompt privilege cutoffs**.

Options to evaluate:

- Access token TTL long enough for connectivity gaps, without exceeding risk appetite.
- **Local offline capability** restricted to low-risk actions, never granting production admin offline.
- **Extremely narrow token scopes and audiences** for disconnected environments.
- Reliable/synced device clocks; **never trust user-modifiable client clocks**.
- Upon reconnecting, force **entitlement/posture refresh** and flush audit backlogs.
- For hard-cutoff privileges, design mechanisms ensuring **actions stop after cutoff** within system capabilities, or explicitly document offline residual risk.

**Never issue a one-year bearer token to an offline device** ignoring theft or credential copying risks. For specialized operational safety systems, threat-model by action risk and cutoff capability.

## 28. Concurrent Refresh: Multi-Tab, Multi-Pod, and Retries

A frequent bug occurs when multiple browser tabs or backend instances share one refresh token:

~~~text
10:00:00.000  Tab A uses R1 to refresh
10:00:00.010  Authorization server rotates R1 -> R2
10:00:00.020  Tab B also sends R1 because it doesn't know R2 yet
10:00:00.030  R1 is already invalidated; server detects reuse
~~~

Without concurrency design, systems may **log users out unexpectedly** or accidentally open wide replay windows.

Control strategies:

1. **Single-flight refresh** within the client scope: one active refresh per grant at a time.
2. **Centralized token manager** via backend/BFF or versioned store where architecture fits.
3. **Atomic rotation** at the authorization server, preventing two requests from creating two valid successor branches outside policy.
4. **Idempotent retry/recovery** per provider contract; never invent unbounded grace windows.
5. **Token family revocation and alerts** on suspicious reuse.
6. **Never log raw tokens** to debug sync bugs; log only `requestId`, token reference, and state/version.

No single strategy fits all products. Some authorization servers handle refresh races specifically; clients must follow the contract rather than assuming “reuse within 5 minutes is always allowed.”

## 29. Early Revocation Mechanisms Beyond `exp`

Key architectural options:

| Mechanism | How It Works | Trade-offs |
|---|---|---|
| **Short-lived access token** | Waits out `exp` sooner | Still leaves an unexpired window |
| **Token introspection** | API queries authorization server for `active` status | Depends on latency/availability and caching |
| **Token denylist/revocation list** | Resource server checks blocked token references | Requires distribution and expiry pruning of denylist |
| **Subject/session security epoch** | Rejects tokens issued before revocation/credential change | Needs current state at verifier and policy |
| **Grant/family revocation** | Stops refreshes and new tokens from grant | Old access tokens may stay valid if API skips checks |
| **Event-driven session invalidation** | Pushes revoke events to gateways/apps | Event delivery/caches can lag |
| **Online entitlement/ABAC checks** | Queries privilege status per or selected actions | Increases PIP/PDP dependency; needs caching strategy |
| **Sender constraint + key revocation** | Prevents token use without matching key | Key/nonce/cert revocations still need distribution to verifiers |

**No single option solves every case.** Sensitive systems may combine **short TTL + online policy checks + event-driven revocation + auditing**. For standard access, organizations may accept a defined maximum delay based on risk and SLA.

If policy requires blocking access immediately upon Leaver, **enforcement must occur where tokens are accepted**. Updating an IAM database that APIs never check is incomplete.

## 30. Security Epochs and Per-Identity Token Versions

One way to cut off already-issued tokens is storing an authoritative **security change timestamp** or **token version** and checking it at the resource server.

Example:

~~~text
Token claims:
    sub = user-482
    iat = 10:00
    exp = 10:15

Identity security state:
    revokedBefore = 10:07

Resource server at 10:08:
    token iat < revokedBefore
    -> DENY even though exp=10:15
~~~

Production implementations must store timestamps with exact **`Instant`, source authority, tenant, and relation**. With second-precision `NumericDate`, `iat == revokedBefore` boundaries cannot distinguish two issuances within the same second; use **`sessionId`/`tokenVersion`/`securityVersion`** per contract to prevent edge bugs. Never use client-side timestamps to validate old tokens.

**Epoch checks work only if the API receives sufficiently fresh state.** A 30-minute user-state cache cannot meet a 1-minute revocation SLA, even if `revokedBefore` is updated in the database.

## 31. Token Caches and Stale Authorization Data

Resource servers may cache:

- **Token introspection** results.
- **JWKS/public signing keys**.
- **User/group/role memberships**.
- **PDP decisions**.
- **Employment/tenant mappings**.
- **Security epoch/revocation state**.

Each cache has **its own purpose and time bounds**.

Examples:

| Cache | Benefit | When Staleness Is Dangerous |
|---|---|---|
| JWKS | Avoids fetching keys on every request | Misses new keys or trusts untrusted keys too long |
| Introspection | Reduces authorization server load | Keeps trusting `active` after revocation |
| Role/group | Speeds up permission checks | Mover keeps old role |
| PDP Permit | Lowers API latency | Old Permit reused after scope change |
| Session state | Avoids frequent lookups | Leaver session remains effective |

**Never set cache TTLs longer than your acceptable residual access window** when rapid cutoffs are required. For sensitive resources, use event-driven invalidation, no-cache on privileged actions, or forced online checks.

**Token `exp` must be verified on every decision**, even when signature/validation results are cached. Never reuse a cached Permit from when the token was valid to accept an expired token.

## 32. Joiner: Do Not Issue Privileged Tokens Before Valid Start Date

In the **Joiner lifecycle**, accounts may be pre-created before start dates. Separate **identity provisioned** from **employment/entitlement effective**.

Workflow:

1. **HRIS/sponsor** supplies `personId`, `employmentRelationId`, start date, organization, and verification status.
2. **IdP/IAM** prepares account/SSO/MFA per rules without granting sensitive access before start date.
3. **IGA/RBAC/ABAC** determines scoped birthright entitlements.
4. **Authorization server** issues tokens/scopes strictly matching current eligibility and validity windows.
5. **Resource server** checks audience, token validity, and resource policies.
6. Post-provisioning, **read back** entitlements and test allowed/forbidden rights.

Example:

~~~text
Account created:         2026-11-29
Employment startAt:      2026-12-01 09:00
Access entitlement:      ReportViewer after startAt
Token issued on 11/29:   Must not carry ReportViewer rights prematurely
Report API before start: DENY
~~~

**An unexpired token does not make an entitlement effective early.** Employment/role claims in tokens must obey policy; ultra-sensitive APIs can check current state directly.

## 33. Mover: Changing Roles While Old Tokens Remain Unexpired

**Mover** frequently causes someone to **lose old project access and gain new project access**. If an old access token holds `AtlasAdmin` while the user switches to Nova, the old token might still authorize Atlas actions until `exp`.

| State | Time | Expected Behavior |
|---|---|---|
| Holds `AtlasAdmin` role | Before Mover | Permit per Atlas policy |
| HRIS/project Mover event effective | T0 | Revoke expected Atlas, evaluate Nova |
| Old token `exp` after T0 | T0 to `exp` | API enforces revocation/freshness per cutoff |
| New token | After T0 | Contains/permits only current privileges |
| Local SaaS ACL keeps `AtlasAdmin` | After T0 | Residual access finding, remediate |

The system must:

- Compute **full expected access delta**, not merely add new roles.
- Revoke/invalidate grants and security epochs when policy demands.
- Update **SCIM Groups/roles, IdP groups, direct ACLs, and target local roles**.
- Prevent **old refresh tokens** from re-minting `AtlasAdmin` after Mover.
- Verify old tokens can no longer perform disallowed actions.
- Bind state to **employment relation/tenant**, avoiding deleting unrelated privileges in another org.

An old approval or retried provisioning event **must not re-open `AtlasAdmin`** after Mover. Provisioning jobs must revalidate `sourceVersion` and target state.

## 34. Leaver: Blocking Access Earlier Than `exp` When Needed

In the **Leaver lifecycle**, relationship termination from an authoritative source must trigger **privilege cutoffs by policy deadlines**.

Example:

~~~text
10:00  HRIS confirms termination effective
10:01  IdP user disabled; refresh/session grants revoked
10:02  IGA issues revocations for groups, roles, local SaaS grants
10:03  Security epoch/session deny propagated to API
10:04  Negative test: old token calls API -> DENY
10:30  Old access token had exp at 10:30
~~~

Here, **the required target is 10:04 or policy SLA**, not waiting for `exp` at 10:30. Required actions:

1. Block new token issuance and refreshes for the ended relationship.
2. Terminate IdP/app sessions and revoke applicable grants.
3. Revoke SCIM User/Group, app roles, direct ACLs.
4. Handle **PATs, SSH keys, local accounts, API keys, and device credentials** used by that person.
5. For offline JWTs, use **denylists/epochs/online checks or equivalents** to meet cutoff.
6. Block old Joiner/Mover jobs/events from **regranting**.
7. **Readback + negative effective-access tests** at resource servers in scope.

**SCIM `active=false` does not automatically expire issued JWTs.** Resource servers must still check necessary state; independent SaaS or cloud sessions may also exist.

If a person holds a valid relationship in **`org-b`** while terminating in **`org-a`**, revoke **the exact relationship and tenant**, rather than deleting the entire identity/person or unrelated privileges.

## 35. Contractors, Partners, Guests, and Time-Bound Consent

External accounts usually carry **sponsors, `contractEndAt`, or `approvedAccessEndAt`**. Token expiration must align with these milestones.

For example, a partner may read project data until **17:00 on Nov 30**. The authorization server must not issue tokens granting access past that mark if the system relies solely on token `exp` to enforce the cutoff. If architectural constraints yield longer-lived tokens, **the resource server must verify `endAt` and sponsorship state**.

A sound design requires:

- Binding tokens/authorization to **guest identity, sponsor, and tenant**.
- Checking expiry of **contracts, access requests, and group memberships**.
- Revalidating when sponsors change or projects conclude.
- Maintaining a **revocation plan** if contracts end early.
- Never permitting refresh/renewal solely because an app session lingers.

**A 10-minute token does not replace sponsor reviews**, and sponsor approval does not replace token validation. Each guards a different boundary.

## 36. Non-Human Accounts: Tokens Expire While Services Continue

For **service principals, workload federation, CI/CD bots, RPA, and integration accounts**, access tokens can be re-acquired continuously throughout the service's life.

| Change | Required Action |
|---|---|
| **Access token `exp`** | Workload fetches new token while principal/trust remains valid |
| **Client secret `exp`** | Rotate/migrate credentials smoothly; never rely on expired secrets |
| **Certificate `exp`** | Renew/reissue and verify mTLS trust before cutoff |
| **Role/tenant change** | Request new-scope tokens per policy; cut old tokens/grants if needed |
| **Workload decommission** | Stop issuance, revoke trust/roles/credentials, clean sessions/tokens |
| **Service owner Leaver** | Transfer owner; audit shared secrets/PATs and departed user's access |
| **Trust policy compromised** | Revoke/contain and narrow subject/issuer/audience |

Services **do not “log out” like interactive humans**. Identify **principals, owners, credential issuers, trust subjects, grants, and resource servers** to stop workloads from minting new tokens once retired.

**Short-lived tokens are insecure if trust is overly broad**: if any repository can assume a production role, attackers can endlessly mint fresh valid tokens. Tightening trust and privileges often outweighs merely shortening access-token TTLs.

## 37. Emergency Access/PAM: Expiration Must Tie to Leases and Sessions

In **Emergency Access**, a **JIT/PAM lease** has explicit duration limits and separate auditing. For instance, an operator gets 30 minutes of temporary access to recover production.

Scenario:

~~~text
Emergency approval: valid for incident INC-2026-041
PAM lease:         10:00 -> 10:30
Access token A:    10:00 -> 10:10
Access token B:    10:10 -> 10:20
Access token C:    10:20 -> 10:30

After 10:30:
    No new privileged token from this lease
    Privileged API actions must be DENY
    Existing privileged sessions/caches require cleanup/checks
~~~

**Never allow a refresh near 10:30 to mint a privileged token valid until 11:00** if JIT policy requires cutting access at 10:30. Extensions require a **new exception/approval** and audit trail.

**A closed PAM session does not prove all long-lived PATs, tokens, or direct ACLs were revoked.** Check remaining target rights and audit actions taken during the session, including newly created credentials.

## 38. How SCIM, SSO, RBAC/ABAC, and Token Expiration Work Together

| Component | Responsibility | Do Not Confuse |
|---|---|---|
| **HRIS/sponsor** | Employment relationships, start/end, owners | Does not directly decide every JWT token |
| **IAM/IGA** | Expected entitlements, approvals, JML, reviews | Approval status does not prove API Deny |
| **IdP/SSO/OIDC** | Authentication, sessions, ID tokens, claims | ID Tokens are not for calling APIs |
| **OAuth Authorization Server** | Access/refresh token issuance, grants, expiry, revocation | Revoking grants does not auto-update all local ACLs |
| **SCIM Service Provider** | User/Group provisioning/deprovisioning | SCIM updates do not auto-expire all issued tokens |
| **RBAC** | Role permissions and hierarchy | Roles inside tokens may be stale |
| **ABAC/PBAC/PDP** | Policies by identity, resource, action, environment, time | Stale policy inputs can still yield false Permits |
| **PEP/resource server** | Token validation, enforcement, auditing | Valid token `exp` does not replace object-level authz |
| **Vault/PKI** | Client credentials, keys, certificate lifecycles | Key/cert expiry differs from access token `exp` |
| **Audit/SIEM** | Detecting token misuse, revocation propagation, residual access | Absence of logs does not prove absence of action |

An **unexpired access token** is a necessary condition, **not sufficient**, for access. An **expired access token** is grounds to reject that specific token, while the system must still govern new token issuance and other grants.

## 39. HTTP 401, 403, and Token Errors

When resource servers use **Bearer access tokens**:

| Scenario | Typically Appropriate Response | Meaning |
|---|---|---|
| Missing access token on protected endpoint | **401 Unauthorized** with authentication challenge | Valid token/authentication required |
| Expired or invalid access token | **401** with Bearer error **`invalid_token`** where appropriate | Client must not keep retrying identical old token |
| Valid token yet missing scope | **403 Forbidden** with **`insufficient_scope`** per contract | May need to request grant with right scope if allowed |
| Valid scope yet resource ABAC Deny | **403** or resource-hiding response per policy | Business permission denied |
| Authorization server temporarily down | Per API contract, potentially **503** | Never fail-open to Permit |
| Refresh token expired/revoked at token endpoint | OAuth error such as **`invalid_grant`** per conditions | Needs reauthorization or recovery flow |

Expired token example:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="reports-api", error="invalid_token"
Cache-Control: no-store

{"code":"ACCESS_TOKEN_EXPIRED"}
~~~

This response is **illustrative**; exact messages and challenges depend on API/security contracts. Never return raw tokens, server secrets, or sensitive auth internals in errors.

**Never treat 403 as “token expired”** when the token is valid yet lacks permissions. Clients may refresh once per contract upon receiving `401 invalid_token`, yet **must never loop refreshes infinitely**, and refreshing cannot fix an **SoD/ABAC Deny**.

## 40. State Machines: Access Tokens and Refresh Grants

~~~mermaid
stateDiagram-v2
    [*] --> ISSUED
    ISSUED --> ACTIVE: Within validity and policy compliant
    ACTIVE --> EXPIRED: now reaches exp
    ACTIVE --> REVOKED: Revocation/token denial
    ACTIVE --> INVALID_FOR_RESOURCE: Wrong audience/scope/policy
    ISSUED --> NOT_YET_VALID: now before nbf
    NOT_YET_VALID --> ACTIVE: Reaches nbf and still valid
    INVALID_FOR_RESOURCE --> ACTIVE: Only for other valid unexpired requests
    EXPIRED --> [*]
    REVOKED --> [*]
~~~

**The access token diagram models verification checks**, not necessarily persisted database states. Self-contained tokens may have no server-side records, yet verifiers must still reject expired tokens.

Refresh token families can carry their own state machine:

~~~mermaid
stateDiagram-v2
    [*] --> GRANT_ACTIVE
    GRANT_ACTIVE --> R1_ACTIVE: Refresh token R1 valid
    R1_ACTIVE --> R1_INVALIDATED: Rotate R1 to R2
    R1_INVALIDATED --> R2_ACTIVE: R2 becomes current token
    R2_ACTIVE --> FAMILY_REVOKED: Reuse/compromise/policy revoke
    R2_ACTIVE --> GRANT_EXPIRED: Idle/absolute lifetime
    FAMILY_REVOKED --> [*]
    GRANT_EXPIRED --> [*]
~~~

**An invalidated refresh token does not automatically make issued access tokens disappear immediately.** For sensitive rights, add enforcement/revocation at resource servers.

## 41. Pseudocode: Resource Server Token Expiration Verification

This is **pseudocode**, not a replacement for vetted JWT/OAuth libraries:

~~~text
authorizeApiRequest(request, trustedNow):
    token = extractExpectedAccessToken(request)
    if token is missing:
        return HTTP_401_AUTHENTICATION_REQUIRED

    profile = selectTrustedTokenProfileForApi()
    result = validateTokenSignatureOrIntrospect(token, profile)

    if result.unverified or result.typeNotAllowed:
        return HTTP_401_INVALID_TOKEN

    if result.issuer not in profile.allowedIssuers:
        return HTTP_401_INVALID_TOKEN
    if result.audience does not contain profile.requiredAudience:
        return HTTP_401_INVALID_TOKEN

    if result.exp is missing when profile.requiresExp:
        return HTTP_401_INVALID_TOKEN
    if trustedNow >= result.exp + profile.boundedClockSkewLeeway:
        return HTTP_401_INVALID_TOKEN
    if result.nbf exists
       and trustedNow + profile.boundedClockSkewLeeway < result.nbf:
        return HTTP_401_INVALID_TOKEN

    if not tokenSenderConstraintProofValidWhenRequired(result, request):
        return HTTP_401_INVALID_TOKEN

    if tokenRevokedOrSubjectSecurityEpochInvalid(result):
        return HTTP_401_INVALID_TOKEN

    principal = resolveVerifiedSubjectAndTenant(result)
    policy = loadCurrentPolicyForActionAndResource(request)
    if not policy.permit(principal, result.scope, request.action, request.resource):
        return HTTP_403_FORBIDDEN

    recordSanitizedDecisionAndEnforcement()
    return PROCESS_AUTHORIZED_ACTION
~~~

**Key note:** the `exp` condition illustrates policy-controlled leeway. If policy disallows leeway, the verifier must reject immediately when **`now >= exp`**. Some libraries already verify `exp`/`nbf` during signature validation; avoid double-adding leeway in application code.

**Never implement cryptographic algorithms manually** from this pseudocode. Use vetted libraries, configure issuer/audience/keys/algorithms/token types explicitly, and test before/after time boundaries.

## 42. Pseudocode: Safe Refresh-Token Rotation

~~~text
refreshAccessToken(presentedRefreshToken, authenticatedClient, trustedNow):
    tokenRef = lookupHashedTokenReference(presentedRefreshToken)
    family = lockCurrentGrantFamily(tokenRef.familyId)

    if family.revoked or trustedNow >= family.absoluteExpiresAt:
        return OAUTH_INVALID_GRANT

    if family.idleExpiredAt(trustedNow):
        return OAUTH_INVALID_GRANT

    if not authenticatedClient.matchesBoundClient(family):
        audit("CLIENT_BINDING_MISMATCH")
        return OAUTH_INVALID_GRANT_OR_CLIENT_AUTH_ERROR

    if tokenRef != family.currentRefreshTokenRef:
        audit("REFRESH_TOKEN_REUSE", family.id)
        applyApprovedReplayResponse(family)
        return OAUTH_INVALID_GRANT

    principal = loadCurrentSubjectOrWorkloadEligibility(family)
    if principal.inactiveOrRevoked or not family.grantStillValid:
        revokeFamilyAtomically(family)
        return OAUTH_INVALID_GRANT

    permissions = calculateCurrentApprovedScopeAndAudience(family, principal)
    if permissions.empty:
        return OAUTH_INVALID_GRANT_OR_POLICY_ERROR

    newRefreshRef = createCryptographicallyRandomRotatedToken()
    atomicallyReplaceCurrentRefreshToken(family, newRefreshRef)
    newAccessToken = issueScopedAccessToken(
        permissions,
        maxExpiry = min(family.absoluteExpiresAt, policyTtlLimit)
    )
    auditWithoutRawTokens("REFRESH_ROTATED", family.id)
    return newAccessToken + newRefreshTokenAccordingToContract
~~~

This pseudocode assumes **locks/transactions/compare-and-set** ensuring only one active token per family at any instant. Retries from lost responses must follow **server/client contracts**, never allowing unbounded reuse. For public clients, choose rotation vs. sender constraints and compromise handling per security policy.

**Never store raw refresh tokens in logs.** If the store retains a verifier, use an appropriate mechanism (such as a protected token reference or keyed hash per design) so the database does not become a stealable bearer token trove.

## 43. Pseudocode: Issuing Tokens Without Exceeding Privilege Cutoffs

~~~text
issueToken(principalRef, clientRef, requestedAudience, requestedScope, now):
    principal = loadVerifiedCurrentPrincipal(principalRef)
    client = loadApprovedClient(clientRef)
    relation = principal.currentEmploymentOrWorkloadRelation()

    if not relation.activeAt(now):
        return DENY
    if not client.allowedFor(requestedAudience):
        return DENY

    grant = loadCurrentGrant(client, principal)
    approvedScope = intersect(
        requestedScope,
        grant.currentAllowedScope,
        policy.currentResourceScopes(principal, requestedAudience)
    )
    if approvedScope.empty:
        return DENY

    cutoff = min(
        policy.maxAccessTokenLifetimeFrom(now),
        grant.approvedEndAt,
        relation.endAtIfPresent,
        activeJitLeaseEndAtIfApplicable
    )

    if cutoff <= now:
        return DENY

    return signAccessToken(
        issuer = trustedIssuer,
        subject = principal.stableId,
        audience = requestedAudience,
        scope = approvedScope,
        iat = now,
        exp = cutoff
    )
~~~

This is a **tight-cutoff design model**. Some systems cannot bake all deadlines into `exp` because deadlines change post-issuance; then fast **online policy checks/revocation** at the API are essential. Capping `exp` before `endAt` lowers risk yet never replaces hard denies when privileges are withdrawn early.

## 44. Illustrative Token Policy Configuration

~~~yaml
tokenPolicy:
  name: reports-api-token-policy
  version: v7
  issuer: https://idp.example.invalid
  audiences:
    - reports-api
  accessToken:
    requiresExpiration: true
    maxTtlSeconds: 900
    clockSkewLeewaySeconds: 30
    requiredClaims:
      - iss
      - aud
      - exp
      - sub
    senderConstraintRequiredForPrivilegedActions: true
  refreshToken:
    enabledForEligibleClients: true
    rotation: true
    inactivityTtlDays: 7
    absoluteMaxDays: 30
    reuseResponse: REVOKE_FAMILY_AND_REAUTHENTICATE
  enforcement:
    checkCurrentEmployment: true
    checkCurrentResourceAuthorization: true
    checkSecurityEpochForHighRisk: true
    introspectionCacheMaxSeconds: 30
  logging:
    includeRawTokenValues: false
    auditIssuanceRotationRevocation: true
~~~

**This is a hypothetical policy file**, not official syntax for Spring Security, Keycloak, Entra ID, or any specific IdP. TTLs merely illustrate **independent limits**, not universal recommendations for every app.

**A config file alone does not prove policy enforcement.** Test across the Authorization Server, Resource Server, gateway, and any non-gateway bypass paths.

## 45. Auditing: What to Log on Token Expiration, Refresh, or Revocation?

| Event | Data to Log | Do Not Log |
|---|---|---|
| **`TOKEN_ISSUED`** | `tokenRef`/`jti` if present, client, issuer, `aud`, scope summary, `iat`/`exp` | Raw access token |
| **`TOKEN_VALIDATION_DENIED`** | `reasonCode` expired/issuer/audience/revoked, endpoint, and correlation | Raw token/headers |
| **`REFRESH_SUCCEEDED`** | `grantRef`, client, `rotationVersion`, timestamp | Raw refresh token |
| **`REFRESH_REUSE_DETECTED`** | `familyRef`, `eventId`, client/context, and response | Suspected stolen token |
| **`GRANT_REVOKED`** | `grantId`, actor, reason, affected scopes | Secrets and unnecessary data |
| **`SUBJECT_DISABLED`** | `identityRelation`, `effectiveAt`, `sourceVersion` | Full HR records |
| **`EPOCH_CHANGED`** | subject/tenant, `newVersion`, reason, `propagatedAt` | Secret credentials |
| **`ENTITLEMENT_CHANGED`** | role/ACL delta, owner, and `effectiveAt` | Issued tokens |
| **`TARGET_DENY_VERIFIED`** | endpoint/action/resource test scope, `verifiedAt` | Unnecessary personal data |

JSON example:

~~~json
{
  "eventId": "token-audit-2026-0142",
  "eventType": "ACCESS_TOKEN_REJECTED",
  "correlationId": "req-reports-842",
  "issuer": "https://idp.example.invalid",
  "tokenReference": "token-jti-or-protected-ref-482",
  "principalRef": "iam-user-482",
  "employmentRelationRef": "emp-org-a-482",
  "clientRef": "reports-web-client",
  "targetResource": "reports-api/org-a/project-atlas",
  "reasonCode": "TOKEN_EXPIRED",
  "tokenExpiresAt": "2026-11-23T10:15:00+07:00",
  "verifiedAt": "2026-11-23T10:15:02+07:00",
  "policyVersion": "reports-token-v7",
  "authorizationResult": "DENY"
}
~~~

**This event proves only that one specific token was rejected at one endpoint and timestamp.** It does not prove every session/credential of the identity is locked. Use `correlationId`, principal/tenant, target versions, and test coverage to clarify evidence scope.

## 46. Monitoring and KPIs for Token Expiration

| Metric / Signal | Meaning | Action |
|---|---|---|
| **Expired-token rejection rate** | Share of requests presenting expired tokens | Separate client refresh bugs from suspicious behavior |
| **Refresh success/failure rate** | Token lifecycle health | Inspect `invalid_grant`, outages, client bindings |
| **Refresh reuse detection** | Signs of replay or races | Investigate families, concurrency, credential theft |
| **Time to revocation enforcement** | From revocation decision to resource server Deny | Measure against risk-tier SLAs |
| **Leaver old-token acceptance** | Old tokens still getting ALLOW after `endAt` | High-priority security finding |
| **Mover stale-role window** | How long old roles stay effective | Inspect claims/caches/target states |
| **Token issuing past grant cutoff** | Authorization server issuing tokens beyond cutoff | Fix policy/issuance guards |
| **Excessive leeway** | Verifiers accepting tokens unreasonably past `exp` | Fix clock sync and validation |
| **High-risk token lifetime** | Privileged tokens exceeding policy TTLs | Review clients/audiences/resources |
| **Introspection cache staleness** | APIs receiving `active` post-revocation | Shorten cache or invalidate |
| **Client-credential expiry incidents** | Service outages from expiring secrets/certs | Automate rotation and alerting |
| **Unknown token inventory/coverage** | Targets lacking readback/introspection | Assign risk owner and remediation plan |

**Do not target zero for all `invalid_token` errors**: rejecting expired tokens is expected behavior. Evaluate whether **expired tokens are properly Denied**, clients recover cleanly, and revoked privileges are blocked from unauthorized use.

## 47. Common Anti-Patterns

| Anti-Pattern | Harm | Fix |
|---|---|---|
| Decoding JWT and reading `exp` only | Accepts forged tokens or wrong issuer/audience | Verify signature, profile, and claims |
| Comparing second `exp` to millisecond timestamp | Tokens expire inaccurately | Standardize on Unix epoch seconds |
| Allowing huge clock skew leeway | Extends usable window of leaked tokens | Sync clocks and bound leeway |
| Treating refresh expiry like access expiry | Mishandles client/grant errors | Separate the two lifecycles |
| Sending refresh tokens to APIs | Leaks credentials | Send only to token endpoints |
| Using ID tokens to call APIs | Token confusion | Enforce strict access-token profiles |
| JWTs stay ALLOW after Leaver | Residual access | Revocation/epoch/online policy checks |
| Refresh skips role revalidation | Mover re-acquires old scopes | Recompute allowed scopes from current sources |
| Client credentials with eternal static keys | Credential leak risk | Managed/federated identities, rotation |
| Logging raw access tokens | Leaks bearer credentials | Token references and redaction |
| Caching Permits past `exp` | Allows expired tokens | Check `exp` on every request |
| Omitting `aud` checks | Token accepted by wrong API | Pin resource audiences |
| Ignoring refresh token reuse | Prolonged token replay | Rotation, family state, and response |
| Leaver only logs out of IdP | SaaS/local API access persists | Target reconciliation and negative tests |
| Treating key rotation as token revocation | Misunderstands signing keys | Realistic overlap/revocation plans |
| Client loops refreshes on 403 | Ignores business denies | Separate `invalid_token` vs. `insufficient_scope` |
| Hard-coded TTL for all resources | Too long for admins, too short offline | Risk-based policies and UX/load testing |

**Having an `exp` claim does not guarantee secure enforcement** if parsers, verifiers, caches, policies, or targets fail to enforce it.

## 48. Token Expiration Test Suite

| Test | Scenario | Expected Outcome |
|---|---|---|
| T01 | Unexpired access token, valid signature/issuer/`aud` | Proceeds to authorization checks, no auto ALLOW |
| T02 | Request at exact `exp` without leeway | Token rejected |
| T03 | Request past `exp` plus valid leeway | `401 invalid_token` |
| T04 | Token uses epoch milliseconds instead of seconds | Evaluated invalid per profile |
| T05 | JWT missing `exp` when required by access-token profile | Reject |
| T06 | JWT with bad signature yet distant `exp` | Reject |
| T07 | JWT from another issuer | Reject |
| T08 | JWT right issuer yet another API's `aud` | Reject |
| T09 | ID Token sent as access token | Reject token confusion |
| T10 | `nbf` in the future | Reject before valid window, accounting for bounded skew |
| T11 | Token `iat` abnormally far in future | Handle per issuer/profile and max-age policy |
| T12 | Valid refresh with active grant | Issue new token per policy |
| T13 | Revoked refresh grant | `invalid_grant`/no token issued |
| T14 | Already-rotated refresh R1 reused | Detect and respond per family policy |
| T15 | Two tabs refresh concurrently | Atomic behavior, no inconsistent family |
| T16 | Access token expired while SSO session remains | Cannot use old token; can validly request new token |
| T17 | User Leaver before `exp` | Old token blocked per SLA without waiting for `exp` |
| T18 | User Mover leaves Atlas while old token holds Atlas role | Atlas API Denies per cutoff policy |
| T19 | New token after Mover | No prohibited Atlas rights |
| T20 | Guest contract expires | No new tokens issued past basis |
| T21 | `org-a` Leaver while `org-b` relation remains valid | `org-b` privileges preserved |
| T22 | Client secret expired while access token unexpired | Distinguish token vs. client auth behavior |
| T23 | Service principal decommissioned | Stop new issuance, revoke trust/grants |
| T24 | JWT signing key rotated | Handle JWKS overlap per policy; do not assume revoked |
| T25 | Stale introspection cache post-revocation | Must not exceed revocation SLA |
| T26 | Fresh DPoP proof paired with expired access token | Reject |
| T27 | Local PAT stays active after IdP logout | Residual finding, not verified |
| T28 | SCIM User disabled while API JWT stays ALLOW | Finding requiring remediation |
| T29 | PAM lease expires mid-refresh | No privileged token minted past JIT cutoff |
| T30 | API 403 due to missing scope | No infinite refresh or unauthorized retries |
| T31 | Offline device with unsynced clock | Apply time-assurance policy; no blind Permits |
| T32 | Suspected key compromise | Containment and token/credential revocation per playbook |
| T33 | Attempt to tamper with `exp` in JWT payload | Detected by signature verification |
| T34 | Cached Permit past `exp` | Token must be Denied |
| T35 | Refresh request times out after rotation | Consistent client/server retry handling, no infinite families |
| T36 | Target lacks token state reporting | Mark `UNKNOWN`; never claim system-wide Deny |

**Boundary tests should use fake clocks/time injection** rather than waiting for real-time deadlines. Integration tests must cover the Authorization Server, client, gateway, resource server, and non-gateway paths.

Never put real production tokens in test suites or logs; use **test tenants, test credentials, and authorized synthetic resources**.

## 49. Practical Scenario: Mover and Unexpired Access Tokens

**Context:** A company runs reporting for two projects, **Atlas** and **Nova**, accessed via OIDC login and an OAuth API. Employee Lan holds **Atlas ReportEditor**. After transferring projects, Lan retains only **Nova ReportViewer**.

### Step 1 — Token Before Mover

~~~text
09:50  Lan receives access token A for reports-api
        exp=10:20
        scope=reports:read reports:edit
        projectAssignment=Atlas
~~~

The API can legitimately let Lan edit Atlas reports before the role change, per scope and policy.

### Step 2 — Mover Event Effective

~~~text
10:00  HRIS/project registry: Lan moves Atlas -> Nova
10:01  IGA expected access: Atlas DENY, Nova READ
10:02  SCIM/IdP group update: remove AtlasEditor, add NovaViewer if eligible
10:03  Security epoch/entitlement policy updated at API
~~~

**Access token A still has `exp=10:20`**, yet no longer serves as valid authority to keep Atlas permissions after policy withdrawal.

### Step 3 — Testing APIs Post-Mover

| Request | Time | Expected Result |
|---|---|---|
| A calls EDIT Atlas | 10:04 | **DENY** per revoke/online policy |
| A calls READ Atlas | 10:04 | **DENY** if Atlas rights ended |
| Client requests new token with Atlas Editor scope | 10:05 | Revoked Atlas scope denied |
| New token B calls READ Nova | 10:06 | **ALLOW** if approved and eligible |
| Token B calls EDIT Nova | 10:06 | **DENY** because Viewer only |
| Token A calls `reports-api` after `exp` | After 10:20 | **`401`/`invalid_token`** |

**Whether cutting token A early returns 403 or 401** depends on whether the resource server marks it revoked/invalid or valid-token-denied; what matters is **never ALLOW** and consistent audit reasons.

### Step 4 — What If the Old Refresh Token Still Obtains `AtlasEditor`?

That is a bug in token issuance or grant/policy refresh. Block old scopes, invalidate the grant/token family where appropriate, inspect entitlement sources, and verify no SaaS/ACL roles linger.

### Step 5 — What If the API Checks Only Signature and `exp`?

Token A could remain accepted until 10:20, creating a **residual access window**. If unacceptable to business requirements, add **security epochs/introspection/online entitlement checks or redesign**. Shrinking TTL to a few minutes narrows the window yet still does not equal immediate revocation.

### Step 6 — Post-Check

Audits link **HR `eventId`, `sourceVersion`, entitlement changes, token issuance, token validation decisions, session/grant state, and target verification**. Never close Mover solely on seeing groups removed; verify actual permissions at target resources.

## 50. Self-Check Questions

**Question 1: Token A expired, yet the user remains logged into SSO. Can the client keep sending A to the API?**

**Answer:** No. The client must fetch a new token via a valid flow; an active SSO session does not extend token A's `exp`.

**Question 2: User leaves at 10:00, access token expires at 10:30. Can we wait until 10:30 to lock access?**

**Answer:** No, if policy requires cutting access sooner. Revoke/deny within SLA at the resource server and handle other grants/sessions.

**Question 3: Can the `iat` claim substitute for `exp`?**

**Answer:** No. `iat` is issuance time; expiration must rely on `exp` or a lifetime mechanism accepted by the profile/verifier.

**Question 4: What if a JWT has a valid `exp` yet carries another API's audience?**

**Answer:** Reject; `exp` is only one condition of token validation.

**Question 5: Does an unexpired refresh token guarantee issuing an access token with the old Admin role?**

**Answer:** No. The authorization server must check grant, client, current eligibility, roles/scopes, and policy.

**Question 6: Does revoking a refresh token immediately reject already-issued JWT access tokens?**

**Answer:** Not automatically. APIs need revocation-awareness mechanisms or must wait out `exp` within policy bounds.

**Question 7: Why does the client credentials flow generally need no refresh token?**

**Answer:** Workloads can re-authenticate via client auth/trust to get a fresh access token, provided principal/credentials and policies remain valid.

**Question 8: Should clock skew leeway be expanded significantly to prevent users from seeing 401 errors?**

**Answer:** Not by default. Fix clock sync and refresh logic, keeping leeway small per risk policy.

**Question 9: Does a brand-new DPoP proof keep an expired access token valid?**

**Answer:** No. Proofs and tokens have independent time checks; expired tokens remain rejected.

**Question 10: Is SCIM reporting a user deactivated enough to finish Leaver?**

**Answer:** No. Check tokens/sessions/PATs/local ACLs and confirmed target Denies within scope.

## 51. Token Expiration Design Checklist in Identity Lifecycle

| Question | Required Evidence or Control |
|---|---|
| Properly categorized access/ID/refresh/session/credential? | Token contracts and actor/resource owners |
| Mandatory `exp` per token profile? | Issuer configs and verifier tests |
| `NumericDate` compared in matching UTC units? | Seconds/Instant conversion and boundary tests |
| Checked `nbf`, `iat`, age/freshness where needed? | Profile validation and clock policies |
| Bounded reasonable leeway? | Clock sync and skew monitoring |
| Correct JWT signature/alg/issuer/`aud`/type? | Pinned verifier trust profiles |
| Opaque tokens introspected properly? | Introspection responses, `active`, and cache TTLs |
| TTLs tailored by client/resource/risk? | Risk reviews and policy versions |
| Session idle and absolute timeouts separated? | IdP/app session configs |
| Refresh tokens have inactivity/absolute lifetimes? | Grant/family expiry models |
| Refresh rotation/reuse handled? | Atomic state, family revocation, retry strategies |
| Clients safe under concurrent refreshes? | Single-flight and concurrency tests |
| Tokens stored safely? | BFF/secure storage, CSP/XSS/CSRF controls per app |
| Tokens protected from log leaks? | Redaction/allowlists and security tests |
| High-risk bearer tokens sender-constrained? | mTLS/DPoP where practically supported |
| OAuth access tokens never confused with ID tokens? | Token type/audience/profile checks |
| Early revocation strategy before `exp`? | Introspection/denylist/epoch/online authz |
| Caches do not outlive expiry and revoke SLA? | Cache TTL/invalidation and tests |
| RBAC/ABAC/PBAC enforced at APIs? | Object/action/tenant authorization |
| Joiner blocks rights before `startAt`? | Employment validity and issuance checks |
| Mover drops old roles in new tokens? | Updated scopes and target rights |
| Mover blocks old tokens per cutoff? | Revoke/epoch/PEP tests |
| Leaver blocks refreshes and unexpired tokens? | Session/grant/target deprovision evidence |
| Contractors track `endAt` and sponsors? | Contract grant cutoffs and revalidation |
| Workload services have clear owners and trust? | Client credential/federation/role reviews |
| Emergency/PAM tokens bound to leases? | Hard cutoffs, audits, negative tests |
| Client secrets/certificates have separate lifecycles? | PKI/vault rotation/revocation |
| SCIM provisioning reconciled? | User/group/role target readbacks |
| HTTP 401 vs. 403 distinguished? | Error contracts and client handling |
| Token issuance/refresh/revocation audited? | Metadata without raw tokens |
| Monitoring TTLs, refresh reuse, stale rights? | KPIs/SIEM and owner responses |
| Tested exact boundaries at `exp`? | Fake clock tests, leeway policies |
| Confirmed effective Deny post-revocation? | Negative API tests and scope evidence |
| Marked `UNKNOWN`/`UNVERIFIED` when data missing? | Never mark complete without evidence |

## 52. Summary

**Token expiration** is the mechanism bounding when a token stops being accepted. For JWTs, **`exp`** marks expiration in **`NumericDate`**; **`nbf`** forbids early use before a set time, and **`iat`** records issuance time. Proper validation must also check **signature, algorithm, issuer, audience, token type, policy, scope, and current privilege state**. A token can expire while sessions/refresh grants live on; an unexpired token can still be denied due to revocation, lost privileges, or wrong resources.

In **Joiner–Mover–Leaver**, **HRIS/sponsorship sources** determine validity bases and effective timestamps; **IAM/IGA** manages expected access, approvals, and deprovisioning; **IdP/SSO/OIDC** handles authentication and sessions/ID tokens; **OAuth Authorization Servers** mint access/refresh tokens; **SCIM** syncs accounts/groups; and **RBAC/ABAC/PBAC plus resource servers/PEPs** enforce permissions on exact resources. **Non-human identities** have their own token, credential, and trust lifecycles rather than copying human logout logic.

Reliable design demands **risk-aligned TTLs, safe refresh rotation and concurrency, sound credential storage, early revocation before `exp` where required, fresh caches/policies, exact time-boundary testing, token-free auditing, and target effective-access reconciliation**. Only then does expiration act as a **meaningful defense layer** rather than a false sense of security against **residual access**.
