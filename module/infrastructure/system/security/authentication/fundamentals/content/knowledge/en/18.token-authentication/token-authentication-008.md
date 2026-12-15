# Token Revocation

Tokens are normally issued after a user or workload has authenticated. Clients send tokens in subsequent requests to prove access rights. However, a token may be leaked, an account may be locked, a user may log out, permissions may change, or an integrated application may be compromised. In such cases, the system needs **token revocation**: making the token no longer accepted prior to its scheduled expiration across every component responsible for verifying it.

For example, An logs into an application and receives a 30-minute access token along with a refresh token. Later, An reports a lost laptop. If the API verifies only the JWT signature and `exp`, the already-issued access token can still be used for its remaining lifetime. If the refresh token stays active, an attacker can exchange it for new access tokens. Therefore, merely deleting browser cookies or marking the account logged out in a single service is insufficient.

In the `SECURITY_AUTHENTICATION_FUNDAMENTALS` module, token revocation is part of the credential and session lifecycle. The design must specify token types, issuers, verifiers, how access is cut off, propagation latency, relationships with refresh tokens/sessions/accounts, and replay handling. The goal is revoking the exact principal and scope verifiably without accidentally reviving invalidated tokens.

## 1. What Is a Token and Which Tokens Must Be Revoked?

A token is a credential carrying issuer-provided information or permissions. It can be an opaque string requiring server lookup, or a self-contained token such as a signed JWT. Not all tokens share the same purpose.

| Token type | Usage | Revocation considerations |
| --- | --- | --- |
| **Access token** | Call APIs/resource servers within granted scope and audience | Must cause APIs to stop accepting already-issued tokens |
| **Refresh token** | Obtain new access tokens without requiring user re-login | Must block renewals; with rotation, may revoke the entire token family upon reuse detection |
| **ID token (OIDC)** | Carry user authentication info for a client | Never use ID tokens as access tokens; RP/IdP logout may require separate session handling |
| **Opaque token** | Random value whose meaning lives in an issuer-side data store | Verifiers typically introspect or query state; revocation can take effect centrally |
| **JWT access token** | Self-contained token with claims and signature for local API verification | Valid signatures remain cryptographically valid after revocation; requires state checks or short lifetimes |
| **Password reset / email verification token** | Authorize completion of a sensitive action | Should be short-lived, single-use, bound to subject and action; revoke upon use or state change |
| **API token / service token** | Represent a client or workload | Revoke the source credential and tokens/sessions issued from it per policy |

A token usually carries attributes like `iss` (issuer), `sub` (subject), `aud` (audience), `exp` (expiration), `nbf`, `iat`, `jti`, scope/role, and possibly `client_id`, session ID, or authentication context. These claims are trustworthy only after the verifier checks the signature or corresponding protection mechanism, issuer, audience, expiration, and policy.

### Distinguishing Token Revocation from Related Operations

- **Expiration:** the token becomes invalid according to its issued lifetime. No separate revocation event is needed.
- **Revocation:** the issuer or management system declares the token no longer accepted prior to expiration.
- **Logout:** terminating a session or login relationship at client/IdP/RP; may require revoking refresh tokens and server-side sessions.
- **Account disable/delete:** account state changes; tokens tied to that account must be rejected per policy.
- **Signing key rotation:** replacing the JWT signing key. This changes issuer trust; it is not the same as revoking an individual token and can affect batches of tokens.

## 2. Why Is Revoking JWTs Harder Than Opaque Tokens?

With opaque tokens, an API usually queries the authorization server or a state store to check if the token is still active. The issuer can mark the token `revoked`, and verifiers observe the change on updated lookups. In trade-off, the system must operate the endpoint/state store, handle latency, and plan for unavailability.

JWTs carry self-contained claims and a signature. APIs can verify them locally without calling the issuer on every request. Yet once a token is issued, its signature does not change when the issuer records a revocation. If an API checks only signature, `iss`, `aud`, and `exp`, it will not automatically know a revocation occurred.

| Verification approach | Early revocation | Cost/trade-offs |
| --- | --- | --- |
| Opaque token + introspection | Can reflect centralized state | Depends on network/authorization server; caching adds latency |
| JWT checking signature and expiry only | No per-token instant revocation | Simple with low issuer dependency, but unexpired tokens stay accepted |
| JWT + denylist by `jti` | Can revoke individual tokens | Needs store/cache and state lookup at APIs |
| JWT + session/account version | Can revoke per session or account | Needs version/state lookup; must handle caches and replicas |
| Short-lived access token + managed refresh token | Caps how long old tokens work; blocks new tokens | Does not cut off already-issued access tokens instantly without API state checks |
| Sender-constrained token (mTLS/DPoP) | Reduces attacker's ability to use stolen tokens | Does not replace revocation; requires key management and proof checks |

No single approach is best for every system. Define an acceptable **revocation latency**: the elapsed time from when a revocation is recorded until all resource servers reject the token. Banking APIs or administrative actions may demand very low latency; low-risk content may accept short-lived tokens and higher latency.

## 3. Common Revocation Mechanisms

### 3.1. Revocation Endpoint for OAuth 2.0

OAuth 2.0 Token Revocation (RFC 7009) defines an endpoint for clients to ask the authorization server to revoke a token. The client sends the token to revoke and optionally a `token_type_hint`; the server authenticates the client per policy and processes the token. The endpoint normally returns success even if the submitted token is invalid or already revoked so it does not leak token state to callers.

Illustrative request:

```http
POST /oauth/revoke HTTP/1.1
Host: auth.example.com
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<token-value>&token_type_hint=refresh_token
```

This is a protocol example, not a real token. The endpoint must use HTTPS, authenticate clients by client type, enforce rate limits, and avoid logging raw tokens. Receiving a revocation request does not automatically ensure all APIs have stopped accepting self-contained JWT access tokens; the authorization server and resource servers must share state or rely on appropriate lifetimes.

### 3.2. Token Introspection

OAuth 2.0 Token Introspection (RFC 7662) lets a resource server query the authorization server about token state. The response can include `active`, `scope`, `client_id`, `sub`, `aud`, `iss`, `exp`, `iat`, `jti`, and related profile metadata.

Conceptual flow:

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Resource server
    participant A as Authorization server
    C->>R: API request + access token
    R->>A: Introspection request over authenticated channel
    A->>A: Verify token, state, expiry, and policy
    A-->>R: active=true/false + shareable claims
    R->>R: Check audience/scope and authorization
    R-->>C: Allow or deny API
```

Introspection frees resource servers from maintaining full token state locally. However:

- The introspection endpoint must be protected; only authorized resource servers may query it.
- Never put tokens in URLs or logs; send introspection requests over a secure channel.
- `active=true` does not automatically mean the token may call every endpoint; resource servers still check audience, scope, and resource permissions.
- Caching introspection results can allow revoked tokens to remain accepted until the cache expires. Cache TTL must fit within the revocation latency budget.
- If the authorization server is unreachable, choose fail-open vs. fail-closed based on risk; sensitive operations usually require fail-closed.

### 3.3. Denylist by `jti` or Token Hash

For JWTs carrying a `jti` claim, the issuer can record revoked token IDs in a denylist. The API verifies signatures and claims as usual, then checks whether `jti` appears in the denylist. Store only `jti` or the needed hash/identifier; never store raw bearer tokens unnecessarily.

A denylist entry only needs to persist until the token is guaranteed to have expired plus a clock-skew safety margin. Retaining entries forever bloats storage; purging too early allows unexpired revoked tokens to work again.

Critical requirement: `jti` must be sufficiently unique per issuer/token profile, and the API must check the exact issuer/namespace to prevent collisions or cross-issuer confusion. Never trust a `jti` from a JWT whose signature has not been verified.

### 3.4. Session Version or Account Authentication Version

A group revocation pattern stores `authVersion` or `sessionVersion` in the account/session store. When issuing a JWT, the issuer includes the version as a claim. When logging out all devices or changing critical credentials, the server increments the version. APIs compare the version in the token against the current version.

- **Account version:** incrementing invalidates all tokens bound to the account.
- **Session version:** can be scoped to a single session or device if tokens carry a session ID/version.
- **Credential version:** can bind tokens to a specific credential if the system needs per-authentication-method revocation.

If APIs read versions from stale caches, old tokens may remain accepted. Define the authoritative version source, invalidation/update strategy, and maximum acceptable staleness. Never use a client-supplied claim as the current version.

### 3.5. Short-Lived Access Tokens and Refresh Token Rotation

A common pattern uses short-lived access tokens alongside refresh tokens stored at the authorization server and rotated on each use. When a refresh token is used, the server issues a new refresh token and invalidates the old one. If the old token is presented again after rotation completes, it may signal that the token family was copied.

Upon detecting reuse, the server can revoke the **entire token family** associated with that session/device and require re-login. Race conditions must be handled: two legitimate concurrent refresh requests or a client retry after timeout can cause an old token to reappear. The protocol needs clear rotation, grace window, or client-side synchronization rules without giving attackers an extended transition window.

Short-lived access tokens bound how long old tokens stay usable, yet **are not instant revocation**. If risk demands immediate cutoff, use introspection, denylists, session/account state, or another mechanism verified at the resource server.

## 4. Choosing Revocation Scope: Single Token, Session, or Whole Account?

Too narrow a revocation can leave attackers holding other valid tokens. Too broad a revocation can disrupt entire users or services. Systems should track relationships between tokens and their issuing context: account, client, session, refresh-token family, authentication event, and credential when needed.

| Event | Scope typically needing review |
| --- | --- |
| User logs out of one device | Device session; refresh-token family bound to session; related access tokens per policy |
| Log out of all devices | All sessions and refresh tokens of the account; unexpired access tokens per revocation mechanism |
| Refresh token reuse | Entire token family or related session; investigate device/client |
| Lost device or suspected session hijack | Sessions/tokens on that device; potentially whole account if scope cannot be isolated |
| Unauthorized password/passkey/MFA change | Affected credentials, plus sessions and tokens derived from untrusted state |
| Account locked or deleted | Block new token issuance, revoke refresh tokens/sessions, and reject access tokens per account-state policy |
| Client application compromised | Client tokens, refresh tokens, client secrets/certificates, and related grants |
| Workload certificate compromised | Workload credentials and tokens issued from them; active permissions and connections |

Not every password change forces logging out all sessions in every product; that is a risk-based policy choice. Yet when compromise is indicated, prioritize protecting the principal and revoking untrusted sessions.

## 5. End-to-End Revocation Flow

A secure revocation flow must authenticate the actor, persist state consistently, propagate to verifiers, and verify the outcome.

```mermaid
flowchart TD
    A[Event: logout / account disable / compromise] --> B[Verify actor and requested scope]
    B --> C[Mark token, session, or family REVOKED]
    C --> D[Record audit + transactional outbox]
    D --> E[Publish event to resource servers / caches]
    E --> F[Invalidate or update denylist/version]
    F --> G[Verifiers reject revoked token]
    G --> H[Measure revocation latency and confirm completion]
```

### Step 1 — Verify the Revocation Request

Requests may arrive from users, administrators, risk-detection systems, or lifecycle services. The server must verify the actor and their authorization over the target scope. For example, a user can only log out their own account; a tenant A admin cannot revoke tenant B tokens without authorization.

If a request relies on a presented token, never log the raw token. Verify or look up the token per standard procedure; never use `sub` or `jti` from an unverified token to revoke another account.

### Step 2 — Update State at the Authoritative Source

Mark the token/session/family/account state in the issuer's data store. Use transactions or conditional updates so concurrent logout/refresh/rotation operations cannot resurrect a revoked token. Record actor, reason, scope, timestamp, and correlation ID in the audit log.

### Step 3 — Emit Events and Synchronize Verifiers

If multiple resource servers maintain independent caches or denylists, publish revocation events via a transactional outbox or equivalent reliable mechanism. Consumers must be idempotent, handle retries, and detect delayed events. Never mark revocation complete simply because a message was enqueued.

### Step 4 — Verify Rejection Capability

Verify revoked token rejection across relevant resource servers/regions/replicas. Monitor caches, introspection, connection pools, and session stores. Confirm old tokens are rejected, refresh tokens cannot mint new tokens, and sensitive requests are blocked.

### Step 5 — Clean Up Data and Notify

Clear or expire client-side cookies as a UX step, purge tokens/secrets per retention policy, notify users when appropriate, and provide safe recovery paths. Do not delete audit records required for investigation or lose metadata about revoked credentials.

## 6. Race Conditions Between Refresh and Revoke

A real-world bug happens when a token refresh and a revocation request arrive almost simultaneously:

1. The refresh handler reads token `R1` and sees `ACTIVE`.
2. The user logs out; the revoke handler marks `R1` and the token family as `REVOKED`.
3. The refresh handler proceeds to issue `R2` based on the stale read.
4. An attacker or client continues using `R2` despite the session logout.

To prevent this, state updates and new token issuance must be protected by transactions/optimistic locking or atomic per-family mechanisms. The refresh handler must re-check state inside the same commit boundary; if the family was revoked, never issue a new token. Emit events after commit via an outbox so verifiers receive the updated state.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Authorization server
    participant D as Token store
    C->>A: Refresh R1
    A->>D: Lock/conditional update token family
    D-->>A: R1 ACTIVE, version 4
    A->>D: Atomically consume R1 + create R2 + version 5
    D-->>A: Commit
    A-->>C: New access token + R2
    Note over A,D: If revoke wins before commit, refresh must fail
```

This diagram illustrates an ideal transaction. Implementations can use family-level locks, compare-and-swap versions, or token consumption records with unique constraints. The essential invariant is that no code path can mint a new refresh token from a revoked record.

## 7. Token Families and Refresh Token Reuse Detection

With refresh token rotation, each new token is linked to its predecessor within the same **token family**. When `R1` is exchanged for `R2`, the server marks `R1` consumed. If `R1` appears again after consumption, two parties may hold the same token: the legitimate client and an attacker who copied it.

A state model:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: Issue R1
    ACTIVE --> CONSUMED: Successful refresh
    CONSUMED --> ACTIVE: Issue successor R2
    CONSUMED --> FAMILY_REVOKED: Detect reuse of R1
    ACTIVE --> REVOKED: Logout / admin revoke
    ACTIVE --> EXPIRED: Expired
    REVOKED --> [*]
    FAMILY_REVOKED --> [*]
    EXPIRED --> [*]
```

This diagram is conceptual; in practice, each token has its own record and the family has shared state. When reuse is confirmed per policy, revoke the family and child tokens, and emit a risk signal. Avoid automatically locking an entire account over a single network error or ambiguous retry; clients and servers need clear synchronization, idempotency, and concurrency rules.

### Storing Refresh Tokens Safely

- Use high-entropy random tokens; store hashes/verifiers or protected representations rather than raw tokens where architecture allows.
- Bind tokens to `client_id`, subject, session/family, scope, audience, and lifetime.
- Rotate upon use; atomically mark old tokens consumed.
- Limit refresh frequency and rate; monitor reuse, devices, and anomalous behavior.
- Revoke the family upon logout, account disablement, or suspected token leakage per policy.
- Never write refresh tokens to URLs, logs, analytics, or crash reports.

## 8. Caching, Distribution, and Revocation Latency

Systems with multiple API gateways, microservices, regions, or CDNs can cache token state in many places. The issuer marking a token `REVOKED` does not guarantee all verifiers know immediately.

### Sources of Stale State

- Introspection responses cached too long.
- Denylists replicated asynchronously or stopped consumers.
- Account/session versions cached in-process without invalidation.
- Resource servers verifying JWTs locally without checking account state.
- Proxies holding authenticated sessions/principals in connections or request contexts longer than expected.
- Lost revocation events, non-idempotent retries, or unprocessed outbox entries.

### Designing a Revocation Latency Budget

Set a concrete target, e.g., "a revoked token must be rejected by all sensitive APIs within at most 30 seconds." That is only an example; real targets depend on risk and infrastructure. Then budget across:

| Component | Question to answer |
| --- | --- |
| Source commit | How long until the `REVOKED` state is committed? |
| Event delivery | How long until regions receive the event? Are retries/dead-letters configured? |
| Cache TTL | How long at most can verifiers rely on stale state? |
| Introspection | Are `active=true` results cached and for how long? |
| Connections/sessions | Do previously authenticated connections or sessions need termination? |
| Failure mode | If the store/event bus/introspection fails, do sensitive endpoints fail-closed? |

Instant revocation cannot be claimed if the design uses unbounded stale caches. Measure via tests from revocation commit time to the first rejected request across all critical verifiers.

### Fail-Open vs. Fail-Closed?

If an API cannot check token status, there are two options:

- **Fail-closed:** reject requests when status cannot be verified. Better protection for sensitive operations, at the cost of reduced availability if the authorization server or store fails.
- **Fail-open:** continue accepting tokens based on signature and expiration. Preserves availability, yet revoked tokens remain valid during outages.

Apply based on risk level: low-sensitivity read APIs can differ from payments, MFA changes, or admin actions. Document the decision in the threat model and test it rather than letting library defaults decide for the product.

## 9. Revocation Across Architectures

| Architecture | Appropriate approach | Limitations |
| --- | --- | --- |
| Web app server-side session | Delete session record, refresh token, and cookie; verify session store per request | Replicas/caches need synchronization; client may retain cookie, yet server must reject |
| OAuth opaque access token | Revocation endpoint updates token store; resource server introspects | Introspection caching adds latency |
| JWT access token | Short TTL combined with denylist, account/session version, or introspection when needed | Signature verification alone cannot tell if token was revoked |
| Mobile app | Revoke refresh token/device session; short-lived access tokens or status checks | Tokens in secure storage remain usable until API rejects them |
| BFF web architecture | Revoke BFF session and server-side tokens; clear cookies | Ensure backend does not reuse cached old tokens |
| Service-to-service | Revoke workload credentials, token families, and mappings; rotate keys/certificates when needed | Long-lived mTLS connections may persist until closed/re-handshaken |
| OIDC login | Terminate RP and/or IdP session per logout protocol; handle refresh tokens/grants | Logging out at one RP does not auto-logout all RPs without coordination |

### Local Logout vs. Global Logout

**Local logout** terminates the session in the current application. **Global logout** may require the IdP, multiple RPs, or other devices to terminate sessions together. Protocols like OIDC RP-Initiated Logout and Back-Channel Logout support coordination, but require proper configuration and verification of `sid`/`sub`, issuer, audience, and logout tokens. Never assume clearing a cookie in one app ends the IdP session or other apps' sessions.

## 10. Special Risks and Common Misconceptions

### 10.1. Revoking an Access Token Does Not Necessarily Revoke the Refresh Token

Denylisting only the current access token leaves the refresh token able to obtain new tokens. During incidents or logout, identify all related token families/grants/sessions. Conversely, revoking a refresh token does not automatically invalidate already-issued JWT access tokens unless resource servers check state.

### 10.2. Token Revocation Is Not Signing Key Rotation

Rotating a JWT signing key retires an old signing key or shifts verifiers to a new one. If verifiers drop the old key immediately, all JWTs signed by it will be rejected—even legitimate ones unrelated to an incident. If verifiers keep the old key in JWKS cache, tokens continue to be accepted. This is trust-key lifecycle management requiring dedicated rollout and cache policies.

When a signing key is compromised, emergency key rotation and revoking trust for the affected key ID (`kid`) may be required. Yet if one key signs tokens for many subjects, the blast radius is wide; identify which tokens were issued during the compromise window and handle per incident response.

### 10.3. Stolen Tokens with Sender Constraints

mTLS-bound access tokens or DPoP require the client to prove possession of the corresponding private key. An attacker stealing only the token string cannot use it without the key. Even so, if the client endpoint/key is compromised, the token can still be used; token and credential revocation remain essential.

### 10.4. Never Let Tokens Appear in Logs

Proxy logs, tracing, exceptions, analytics, and crash dumps can leak bearer tokens. Redact `Authorization`, cookies, refresh tokens, and sensitive query parameters. Audit logs should record only token identifiers or hashes per policy. If a token was written to an unprotected log, treat it as a potentially compromised credential and evaluate revocation.

## 11. Java Pseudocode: Revoking Tokens and Refresh Families

The example below illustrates authorization-server logic. This is **pseudocode**, not a complete OAuth server implementation.

```java
enum TokenState { ACTIVE, CONSUMED, REVOKED, EXPIRED }

void revokeSession(AuthenticatedPrincipal actor, String sessionId) {
    sessionStore.transaction(() -> {
        Session session = sessionStore.lock(sessionId);
        if (session == null) return; // Can return idempotent result.
        if (!policy.canRevoke(actor, session)) throw new ForbiddenException();

        sessionStore.markRevoked(sessionId, clock.instant());
        refreshTokens.revokeFamily(session.refreshFamilyId());
        outbox.append("SessionRevoked", sessionId);
        audit.recordWithoutSecrets("SESSION_REVOKED", actor.subjectId(), sessionId);
    });
}

RefreshResult rotateRefreshToken(String presentedToken) {
    // Look up by hash/verifier; do not log raw refresh token.
    TokenRecord old = refreshTokens.findByVerifier(hashToken(presentedToken));
    if (old == null) return DENY;

    return database.transaction(() -> {
        TokenRecord current = refreshTokens.lock(old.id());
        TokenFamily family = refreshTokens.lockFamily(current.familyId());

        if (family.state() != ACTIVE || current.state() == REVOKED
                || current.state() == EXPIRED) {
            return DENY;
        }

        if (current.state() == CONSUMED) {
            // Reuse: policy may revoke entire family and raise alert.
            refreshTokens.revokeFamily(family.id());
            outbox.append("RefreshTokenReuseDetected", family.id());
            audit.recordWithoutSecrets("REFRESH_REUSE", family.subjectId(), family.id());
            return REUSE_DETECTED;
        }

        if (!current.isValidAt(clock.instant())) return DENY;

        refreshTokens.markConsumed(current.id());
        String nextRawToken = secureRandomRefreshToken();
        refreshTokens.insertSuccessor(
            family.id(), hashToken(nextRawToken), ACTIVE, policy.nextExpiry()
        );
        return issueNewAccessToken(family.subjectId(), family.clientId(), nextRawToken);
    });
}
```

Details that must be completed in real implementations:

- Hashes/verifiers must be designed for high-entropy random tokens; do not use slow password hashes meant for user-chosen passwords. Raw tokens should appear only in necessary responses, never logged or stored in plaintext unnecessarily.
- Locking by token family and updating state must be atomic; the refresh handler must never issue a successor after the family has been revoked.
- Handle retries/concurrency so legitimate requests do not spawn multiple successors or get misclassified as attacker reuse; rules must align across client and server.
- `revokeFamily` must prevent minting new access tokens; resource servers must also check access token state within the revocation latency budget.
- Outbox consumers must be idempotent, retry, and be monitored; never mark complete before events reach required verifiers.
- Audits must never log raw tokens, cookies, secrets, or full authorization headers.

## 12. Token Revocation Test Matrix

| Scenario | Expected outcome |
| --- | --- |
| Active token, matching issuer/audience/scope, unexpired | Accepted if authorization allows |
| Revoked token whose JWT signature is still valid | Resource server rejects per revocation/state mechanism |
| Revoked refresh token reused | No new access token issued |
| Consumed old refresh token reappears | Reuse detected and family handled per policy |
| Single-device logout | Device session/token family revoked; other devices remain if policy specifies |
| All-device logout | Account sessions/refresh families invalidated; access tokens handled per policy |
| Account disabled/deleted | No new tokens issued and current tokens rejected per revocation SLA |
| Introspection cache still returns `active=true` after revocation | Tests confirm latency stays within configured budget |
| Denylist replica has not received event yet | Alert raised and handled per consistency/fail-closed policy |
| Revoke and refresh run concurrently | No successor issued once revoke wins commit |
| Two concurrent refresh requests for the same token | Outcome matches rotation policy; never issues two valid successors |
| Token with wrong `iss`, `aud`, `exp`, or signature | Rejected even without a revocation record |
| `jti` collision across different issuers | Does not accidentally revoke another issuer's token |
| Authorization server/introspection unavailable | Sensitive endpoints fail-closed or apply documented policy |
| Raw token appears in logs | Redaction test catches and prevents credential logging |
| Signing key rotated | Verifiers shift trust cleanly; do not confuse key rotation with token revocation |
| Forged or wrong-issuer back-channel logout token | RP rejects; does not revoke unrelated sessions |

### Practical Scenario

A web app uses 45-minute JWT access tokens and 30-day refresh tokens. The API gateway verifies only the JWT signature and `exp`. A user clicks logout; the backend deletes the refresh token from the database and clears the browser cookie. Afterward, an access token copied before logout still successfully calls the API for another 40 minutes.

**Task:** propose a design so logout and lost-device handling take effect within a bounded revocation time.

**Solution direction:**

1. Define revocation latency requirements per API sensitivity; never claim instant logout if the gateway checks JWTs only locally.
2. Use shorter-lived access tokens where suitable, understanding this only bounds the validity window of old tokens.
3. Add introspection, `jti` denylists, or session/account versions for APIs needing rapid revocation; tune cache TTLs within budget.
4. Revoke the refresh token family and session at the authoritative source; do not merely clear client cookies.
5. Publish events via outbox to gateways/regions, invalidate caches, and measure time until all verifiers reject.
6. Test old tokens after logout, refreshes after revocation, delayed event replicas, and introspection store outages.
7. When a device is lost, revoke device sessions/refresh families, review source credentials, notify the user, and require secure recovery.

## 13. Self-Check Questions

1. **Why can a JWT with a valid signature still be revoked?** The signature only proves the token was signed by the issuer and unmodified; revocation status is external state that verifiers must check separately.
2. **Does revoking a refresh token automatically invalidate issued access tokens?** Not necessarily. Access tokens require appropriate TTLs, introspection, denylists, or session/account state checks.
3. **How do opaque tokens and JWTs differ regarding revocation?** Opaque tokens usually check centralized state; JWTs can be verified locally, requiring extra mechanisms if early revocation before `exp` is needed.
4. **Can refresh token reuse just be a legitimate retry?** Yes, if client/server concurrency and timeout handling are poor. Clear rotation rules are required, yet reuse of an already-consumed token remains a risk signal requiring policy action.
5. **Why can introspection caching delay revocation?** Because resource servers may continue using stale `active=true` responses until the cache expires or is invalidated.
6. **How does global logout differ from local logout?** Local logout ends a session on one application/device; global logout coordinates the IdP, RPs, or other sessions per protocol and policy.
7. **Is signing key rotation the same as revoking individual tokens?** No. Rotation shifts key trust and can impact many tokens at once; token revocation targets specific tokens/sessions/grants.

**Remember:** Token revocation is complete only when **the authoritative source has marked the token/session/family invalid and every required verifier actually rejects it within the committed latency**. Handle access tokens, refresh tokens, sessions, account state, caches, and race conditions; a valid JWT signature or clearing cookies alone does not prove a token is still permitted for use.
