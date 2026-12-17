# Refresh Token Rotation and Token Families

**Refresh token rotation** is the mechanism of replacing an old refresh token with a new refresh token each time a client exchanges it to obtain a new access token. After successful rotation, the old refresh token is no longer permitted to be used. A **token family** is a group of refresh tokens generated sequentially from the same authorization grant or authorization session. The Authorization Server (AS) tracks this relationship to detect reuse of old refresh tokens and can revoke the entire group of related tokens.

Rotation reduces impact when a refresh token is stolen: an attacker cannot keep using an old refresh token indefinitely after the legitimate client has rotated it. If the AS detects a previously consumed refresh token being presented again, this can indicate token duplication and replay. The AS can revoke the active token family, forcing the client to obtain a new grant or requiring the user to re-authenticate.

Within the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, refresh tokens maintain access after short-lived access tokens expire. Rotation and token families are part of managing token lifecycles, sessions, consent, and revocation in OAuth 2.0/OIDC. The content applies to web, mobile, and service architectures generally, independent of Java, Spring, or Spring Security.

## 1. Why Is Refresh Token Rotation Needed?

Access tokens typically have short lifetimes to limit how long an exposed token can be used. When an access token expires, the client may need to continue accessing resources without forcing the user to sign in again. A refresh token lets the client ask the AS to issue a new access token under a previously issued grant.

A refresh token is usually higher value than an access token because it can be used repeatedly to request new access tokens. If a long-lived refresh token is copied, an attacker can retain access long after the current access token expires. Rotation mitigates this risk by turning each refresh token into a single-use credential in a chain.

| Mechanism | How It Works | Security Impact |
|---|---|---|
| Static refresh token | Client keeps using the same refresh token across multiple refreshes until expiry/revocation | If copied, the duplicate can continue being used for a long period |
| Refresh token rotation | Each valid refresh issues a new refresh token and invalidates the old token | Reuse of an old token can be detected |
| Sender-constrained refresh token | Token is bound to a client's key/certificate, such as DPoP or mTLS per supported profile | An attacker stealing only the token cannot easily use it without the bound key |

Rotation and sender constraints complement each other. Rotation detects reuse of consumed tokens; sender constraints reduce the usability of an isolated stolen token. Neither mechanism provides complete protection if an attacker compromises the client's entire runtime, token store, and keys.

## 2. How Does Refresh Token Rotation Work?

Suppose a client holds refresh token `RT-1` and its access token is about to expire. The client sends `RT-1` to the token endpoint. If valid, the AS performs an atomic operation: marks `RT-1` as consumed, issues a new access token, and issues the successor refresh token `RT-2`. The client saves `RT-2` and stops using `RT-1`.

```mermaid
sequenceDiagram
    participant C as OAuth Client
    participant AS as Authorization Server
    C->>AS: Token request with RT-1
    AS->>AS: Validate RT-1, grant, client, and policy
    AS->>AS: Mark RT-1 as consumed
    AS->>AS: Issue RT-2 and new access token
    AS-->>C: New access_token + refresh_token RT-2
    C->>C: Securely store RT-2, remove RT-1 from active state
    Note over C,AS: RT-1 is no longer a valid refresh credential
```

Consuming the old token and creating the new token must be handled as a consistent transaction. If two concurrent requests both use `RT-1`, the AS must ensure only one wins per rotation policy; the other may be treated as reuse. The client must also prevent concurrent refreshes using the same token.

### Rotation Replaces the Refresh Token, Not Necessarily Access Tokens in the Same Way

Upon a successful refresh, the AS typically issues a new access token alongside the new refresh token. However, the concept of rotation here focuses on replacing the old refresh token. Access tokens have their own lifetimes, audiences, scopes, and revocation mechanisms. Do not infer that every previously issued access token immediately becomes invalid when the refresh token is rotated.

## 3. What Is a Token Family?

A token family is the set of refresh tokens linked by inheritance from an initial grant/session. When `RT-1` is exchanged for `RT-2`, and `RT-2` for `RT-3`, all three belong to the same family:

```text
Grant / authorization session
          |
        RT-1  (consumed)
          |
        RT-2  (consumed)
          |
        RT-3  (active)
```

In this example, `RT-3` is the currently active refresh token. `RT-1` and `RT-2` are retained as historical/tombstone state sufficient to detect reuse for the required period. The AS should not store raw refresh tokens solely to track history; it can store hashes/token identifiers alongside metadata and status.

A token family is commonly associated with attributes such as:

- Subject or authorized grant.
- Client ID and client authentication method.
- Issuer, tenant, or authorization server.
- Permitted resource/audience and scope set.
- Original session or authorization event.
- Creation timestamp, absolute lifetime, inactivity lifetime, and revocation status.
- Current active refresh token and consumed predecessor tokens.
- Sender constraint, if bound to a key or certificate.

The exact definition of a family varies by AS. What matters is having clear boundaries: when reuse is detected, the AS must know precisely which refresh tokens to invalidate and avoid accidentally revoking grants belonging to other clients or users.

## 4. Reuse Detection: Catching Reuse of an Old Refresh Token

A refresh token successfully used in a rotation must be invalidated. If the AS receives that token again after it was consumed, the AS cannot always tell whether the request comes from a legitimate client retrying or an attacker replaying a copy. This signal is **refresh token reuse**.

Example:

1. The legitimate client exchanges `RT-1` for `RT-2`.
2. An attacker had previously copied `RT-1`.
3. The attacker sends `RT-1` to the token endpoint after rotation occurred.
4. The AS sees `RT-1` is in a consumed state.
5. The AS treats this as a sign of compromise and revokes the active refresh token in the same family, such as `RT-2` or a later successor if the chain has progressed further.
6. The legitimate client must repeat the authorization flow to obtain a new grant.

```mermaid
flowchart TD
    A[Receive refresh request] --> B[Look up token and family]
    B --> C{Is token valid and active?}
    C -- Yes --> D[Consume old token and issue next token]
    D --> E[Return new access token + refresh token]
    C -- No --> F{Was token previously consumed?}
    F -- Yes --> G[Flag suspected reuse]
    G --> H[Revoke token family per policy]
    H --> I[Log audit event and require new authorization]
    F -- No --> J[Reject token; check expired/revoked/unknown]
```

### Why Revoke the Whole Family?

If a predecessor was stolen and replayed, the AS does not know which party holds the legitimate copy or the attacker's copy. The newest token might reside with the real client or the attacker, so continuing to trust the active token in the family could let an unauthorized party retain access. Revoking the family is a conservative response to cut off the refresh chain.

The consequence is that the legitimate user/client may have to re-authenticate. This is a security-versus-UX trade-off that must be accounted for in design. Avoid merely rejecting the predecessor while keeping the family active without risk analysis, because the new token might already be in an attacker's hands.

## 5. State Model for Each Refresh Token

The AS needs to clearly distinguish the state of each refresh token. A conceptual model:

| State | Meaning | Can Refresh? |
|---|---|---|
| `active` | Current token, unused, unrevoked, not expired | Yes, if grant/client/policy remain valid |
| `consumed` | Token already used to issue a successor token | No; reuse may trigger reuse detection |
| `revoked` | Token revoked due to admin action, logout, consent withdrawal, or reuse | No |
| `expired` | Token expired per enforced lifetime limits | No |
| `unknown` | Token not found or does not belong to issuer/client/family | No |

These are illustrative internal states, not standard OAuth error codes. Clients typically only receive token endpoint responses like `invalid_grant`; they should not rely on internal details not published by the AS.

A family also has an overall status, such as `active`, `revoked`, `expired`, or `compromised`. When a family is revoked, no refresh token in the family may issue new tokens. The AS can retain historical metadata for auditing and reuse detection for an appropriate retention window.

## 6. Storage and Data Management for Token Families

The AS must store enough state to execute atomic rotation, detect reuse, and perform revocation. A conceptual data structure might look like:

| Attribute | Purpose |
|---|---|
| `token_id` | Internal identifier of the refresh token |
| `token_hash` | Hash of the token for lookup without storing raw value |
| `family_id` | Links the token to a family |
| `parent_token_id` | Predecessor token that spawned the current token |
| `status` | `active`, `consumed`, `revoked`, or equivalent state |
| `issued_at` | Issuance timestamp |
| `consumed_at` | Timestamp when token was used to refresh |
| `expires_at` | Absolute expiration of the token |
| `client_id` | Client to which the token was issued |
| `subject_id` | Original subject/principal if user-based |
| `scope` / `resource` | Permissions and APIs allowed by the grant |
| `sender_constraint` | Key/certificate thumbprint if bound |
| `revoked_at` / `revocation_reason` | Revocation timestamp and reason |

Not every AS needs all fields or these exact names. This model clarifies the required data. Raw refresh token values must be treated as secrets; when stored server-side, use secure hashing or equivalent protected storage to reduce risk if the database is read unauthorizedly.

### Why Keep a Record of Consumed Tokens?

If the AS deletes `RT-1` immediately after rotation, when the old token is resent the AS only sees a nonexistent token and cannot distinguish reuse from a random forged token. Retaining the token identifier/hash with a `consumed` status for a sufficient period enables the AS to recognize a used predecessor. History retention must balance reuse detection, storage capacity, and data retention policies.

## 7. Atomicity and Handling Concurrent Refreshes

A common issue occurs when multiple requests within the same client detect that the access token is about to expire and simultaneously send refresh requests using the same refresh token. If request A rotates `RT-1` to `RT-2` first, request B arriving next may be treated as reuse. The AS might revoke the family even with no attacker present.

The client must ensure **single-flight refresh**: at any given time, only one refresh operation is allowed to use the current refresh token. Other requests wait for the result and use the new access token once the refresh completes.

```mermaid
sequenceDiagram
    participant R1 as API Request A
    participant R2 as API Request B
    participant C as Token Manager
    participant AS as Authorization Server
    R1->>C: Access token expiring soon
    R2->>C: Access token expiring soon
    C->>C: Acquire refresh lock / single-flight
    C->>AS: Refresh using RT-1
    AS-->>C: AT-2 + RT-2
    C->>C: Atomically save RT-2, release lock
    C-->>R1: Use AT-2
    C-->>R2: Use AT-2
```

When multiple processes or multiple tabs share a refresh token, an in-memory lock within a single process is insufficient. Appropriate coordination is required: a central token broker/BFF, a distributed lock, database transactions, or session partitioning so each client instance holds its own token. Locks must have timeouts and handle crashed processes; do not let deadlocks prevent users from refreshing.

### Atomicity at the AS

The AS must handle token verification, transitioning `active` to `consumed`, generating the successor, and updating the family within a consistent transaction. If two requests race, only one may succeed under strict policy. If updating the old token succeeds while creating the new token fails, the AS must roll back or recover so the grant is not inexplicably lost.

## 8. Lost Responses After AS Rotation

A difficult edge case arises when the AS consumes `RT-1` and creates `RT-2`, yet the response is lost in transit. The client only holds `RT-1`; when retrying, the AS may detect reuse because the token was already consumed. If the AS revokes the family, the legitimate client will have to re-authenticate.

The client cannot derive `RT-2` from `RT-1`. Resending the old refresh token is not a safe recovery method. Designs should consider:

- Using purposeful timeouts and retries, avoiding infinite automatic retries.
- Recording in-flight refresh state to prevent duplicate requests.
- If the AS supports a grace period or idempotency mechanism per a specific profile, understanding its conditions and limits.
- If no standardized recovery mechanism exists, handling `invalid_grant` by clearing old credentials and starting a new authorization flow when needed.
- Informing the user that the session requires re-authentication; do not repeat refreshes with a token known to be old.

### Grace Periods Are a Trade-Off

Some providers implement a short window during which a predecessor can be retried to reduce errors from lost responses or concurrent refreshes. This is implementation-specific behavior, not a universal guarantee across OAuth servers. A grace period extends how long an old token remains accepted and can weaken replay detection. If used, keep it very short, tie it to client/sender constraints, limit retry attempts, and audit it. Clients must never assume an AS supports a grace period without explicit verification.

## 9. Responding When Reuse Is Detected

When an AS detects a refresh token in the `consumed` state being used again, it must apply a defined response workflow. A workflow might include:

1. Identifying the associated token, family, client, subject, and resource.
2. Flagging the family as suspected compromise or revoked per policy.
3. Revoking the active refresh token and any successors in the family.
4. Preventing the family from issuing new access tokens.
5. Recording an audit event with timestamp, client, hashed token identifier, and reason `reuse_detected`.
6. Notifying the client via an appropriate protocol error, typically without leaking sensitive internal details.
7. Requiring the client to delete the old refresh token and start a new authorization flow if the user needs to continue.
8. If risk is high, assessing access tokens already issued from the family, application sessions, and API activity during the relevant window.

Never write raw refresh tokens to audit logs. To correlate events, use token IDs or protected hashes. Reuse signals help detect compromise, though they do not conclusively prove an attacker accessed resources; further investigation is needed.

## 10. Rotation and Access Token Revocation

Revoking a token family stops the refresh token from requesting new access tokens. However, already issued access tokens may remain valid until expiration if the resource server only validates JWTs locally.

| Access Token Mechanism | Impact When Family Is Revoked |
|---|---|
| Self-contained JWT with local signature and `exp` verification | May still be accepted until expiry, unless the API has a denylist/version check or other stateful mechanism |
| Opaque token with introspection | Resource server can see the token is no longer active once the AS updates state, subject to caching |
| Sender-constrained token | Token still needs status/audience/scope checks; sender constraints reduce isolated theft risk |

If rapid revocation enforcement is required, systems can use short access token lifetimes, introspection, denylists, or grant/session version checks commensurate with risk. Introspection caching increases revocation detection latency; choose an appropriate TTL. Do not claim "revoking the refresh token immediately invalidates all access tokens" unless the API has mechanisms ensuring that behavior.

## 11. Token Family Lifetimes and Limits

Token families should have clear lifecycle bounds. The AS may enforce:

- **Absolute lifetime:** maximum time a family remains valid, even with continuous refreshes.
- **Idle timeout:** family becomes invalid if unused for a specified period.
- **Refresh token expiry:** individual lifetime of each refresh token.
- **Maximum rotation count:** cap on how many successors can be minted if policy requires.
- **Grant/consent lifetime:** lifetime of the underlying permission, which may be shorter than the family.
- **Session termination:** family revoked when user signs out, admin disables the account, or grant is revoked per policy.

Refresh tokens should not live indefinitely simply because the client refreshes frequently. Rotation does not replace absolute lifetime or idle timeout. When the underlying grant expires or consent is revoked, the family must stop issuing new tokens.

## 12. Client-Side Refresh Token Storage

Rotation helps detect reuse, but does not replace protecting the refresh token at the client.

### Web Applications with Backend/BFF

The backend typically holds the refresh token in a protected server-side store, while the browser only holds an application session cookie. Cookies should have appropriate `Secure`, `HttpOnly`, and `SameSite` attributes; the backend needs architectural CSRF protection and session ID rotation after sign-in. Avoid sending refresh tokens to JavaScript or storing them in local storage whenever possible.

### Browser-Based SPAs

The browser is a difficult environment for holding secrets because JavaScript can read them if XSS occurs. If an SPA holds refresh tokens, strictly evaluate provider policies, rotation, sender constraints if available, short lifetimes, CSP, minimizing third-party scripts, and XSS defenses. A BFF can reduce sensitive tokens exposed in the browser.

### Mobile/Native Applications

Store refresh tokens in OS-provided secure storage, with controls for backups, rooted/jailbroken devices, and device locks. Use Authorization Code + PKCE for user sign-in. Do not embed client secrets in binaries; public clients require rotation or sender-constrained refresh tokens per AS capabilities and current recommendations.

### Backend Services

If a service uses a refresh token on behalf of a user, store it in a secret store/vault and restrict read access. For pure M2M, Client Credentials typically obtains new access tokens via client authentication; refresh tokens are generally unnecessary and ASs should not issue them under that grant.

## 13. Rotation in Multi-Tab or Multi-Device Systems

A user may have multiple tabs or devices open. Do not share a single refresh token across all of them by default if each client instance can refresh independently. Design options include:

- Separate token family per session/device, enabling per-device revocation.
- Central BFF coordinating refreshes and issuing session cookies across tabs.
- Browser tabs coordinating via safe leader/lock mechanisms so only one tab refreshes at a time; avoid broadcasting refresh tokens over broadcast channels unnecessarily.
- AS binding families to client/installation/device context per published profile and policy.
- Session management page displaying active sessions/devices and allowing individual or global revocation.

If multiple devices share one family, reuse detection can revoke every device when one device sends an old token. While sometimes an intentional security posture, usability and revocation blast radius must be weighed. Separating families per session isolates incidents better.

## 14. Logout, Consent Revocation, and Token Families

When a user logs out of an application, the client typically clears its local session and sends a token revocation request if available. When a user revokes consent, the AS must prevent that grant from issuing further tokens per policy. When an admin disables an account or client, the AS may revoke associated families.

These actions have distinct scopes:

| Event | Action on Token Family |
|---|---|
| Single session/device logout | Revoke the family tied to that session if logout policy requires |
| Logout across all devices | Revoke all families of the subject within the selected client/issuer scope |
| Consent withdrawn | Revoke families tied to the withdrawn grant/consent |
| Client compromised/disabled | Revoke the client's families or block the client from requesting new tokens per incident scope |
| Reuse detection | Revoke the related family because a predecessor token was reused |
| Password/MFA reset | Policy may require revoking some or all families depending on risk level |

RFC 7009 defines the token revocation endpoint. The AS must determine which refresh tokens are revoked and their effect on grants/families per implementation. Clients must delete local tokens after revocation or upon receiving unrecoverable errors. OP logout, local logout, and token revocation are distinct mechanisms that must be coordinated architecturally.

## 15. Error Responses and Client Behavior

When a refresh token has been used, expired, or revoked, the token endpoint typically returns `invalid_grant`. Clients should not attempt to distinguish reuse from other causes unless the AS publishes distinct error codes.

Safe standard behavior:

1. Stop retrying with the current refresh token.
2. Delete the failed refresh token from client storage if it is no longer usable.
3. Invalidate or mark the session as requiring re-authentication per policy.
4. For interactive users, transition to a new authorization flow; generate new `state`, `nonce`, and PKCE values.
5. For background services without a user, log an operational error and run a managed re-authorization workflow.
6. Never log the refresh token or full token response.

Do not create an infinite automatic sign-in loop. If the AS rejects a refresh because the client is disabled, scope was revoked, or policy changed, starting a new authorization flow may also fail. The client should present an appropriate error and request intervention when needed.

## 16. Timeline Example: Normal Rotation and Reuse

### Normal Scenario

| Time | Event | Token State |
|---|---|---|
| T0 | AS issues `RT-1` | `RT-1=active` |
| T1 | Client refreshes with `RT-1` | `RT-1=consumed`, `RT-2=active` |
| T2 | Client refreshes with `RT-2` | `RT-2=consumed`, `RT-3=active` |
| T3 | Client uses `RT-3` | `RT-3=active` until next refresh/revocation/expiry |

### Suspected Theft Scenario

| Time | Event | AS Action |
|---|---|---|
| T0 | AS issues `RT-1` | Creates family F1 |
| T1 | Real client exchanges `RT-1` for `RT-2` | Marks `RT-1=consumed` |
| T2 | Copy of `RT-1` is resent | Detects reuse |
| T3 | AS handles incident | Revokes family F1, including active `RT-2` |
| T4 | Real client refreshes with `RT-2` | Rejected; requires new authorization |

This reflects compromise detection under strict rotation policy. If the AS uses a grace period, behavior at T2 may differ; clients should not assume a specific policy unless published by the provider.

## 17. Common Implementation Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Issuing a new refresh token while letting the old token still work | Rotation fails to detect replay | Mark predecessor consumed and check for reuse |
| Not retaining predecessor state | Cannot distinguish replayed old token from nonexistent token | Store token ID/hash and historical status long enough |
| No token family concept | Unknown which successors to revoke upon reuse detection | Link tokens via family ID/parent ID |
| Concurrent refreshes from multiple requests | Legitimate client triggers reuse detection | Single-flight, locks, or BFF/token broker |
| Non-atomic AS token update | Can mint two successors or lose grant state | Transactions/compare-and-swap and uniqueness constraints |
| Retrying old token after lost response | AS may treat as replay and revoke family | Clear retry design; handle re-authentication if no recovery contract |
| Overly long grace period | Stolen token gets extra usable time | Only use if necessary, keep short, enforce sender constraints/auditing |
| Revoking only the predecessor on reuse | Successor token may still be held by attacker | Evaluate and revoke family per policy |
| Assuming revoking a refresh token invalidates JWT access tokens immediately | APIs may still accept access tokens until `exp` | Short TTLs, introspection, denylists, or grant-state checks |
| Storing raw refresh tokens in databases/logs | Data leaks allow minting new tokens | Hashing/token vaults, redaction, and least privilege |
| Uncontrolled sharing of one family across devices | One device's refresh can disrupt other sessions | Separate families per session/device or central broker |
| Rotation without absolute lifetime | Family can live indefinitely | Set absolute lifetime, idle timeout, and grant expiry |

## 18. Rotation Implementation Checklist

- Does the AS issue a successor refresh token after every successful refresh?
- Is the predecessor marked consumed and blocked from refreshing again?
- Does the token family have a clear ID and predecessor/successor relationship?
- Does reuse detection catch resubmission of consumed tokens?
- Does the reuse policy define family revocation scope and session impact?
- Are consuming the old token and minting the successor atomic and race-safe?
- Does the client implement single-flight refresh and cross-tab/process coordination?
- Does the client handle lost responses after rotation without endlessly retrying old tokens?
- Is any grace period short, justified, and clearly bounded?
- Are refresh tokens stored securely and excluded from logs/telemetry?
- Do families enforce absolute lifetimes, idle timeouts, and grant/consent bindings?
- Do logout, consent withdrawal, client disablement, and reuse detection revoke the proper family?
- Do resource servers understand the revocation limits of already issued access tokens?
- Are introspection/denylists/short TTLs used when rapid access token revocation is needed?
- Are reuse audit events logged using protected token identifiers?
- Are normal rotation, concurrent refreshes, replay, response loss, logout, and revocation tested?

## 19. Recommended Reference Standards

- **OAuth 2.0 – RFC 6749:** refresh token grant and token endpoint.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** recommends refresh token rotation or sender-constrained refresh tokens for public clients and refresh token reuse detection.
- **OAuth 2.0 Token Revocation – RFC 7009:** revoking tokens at the authorization server.
- **OAuth 2.0 Token Introspection – RFC 7662:** checking token status at the resource server.
- **OAuth 2.0 Demonstrating Proof of Possession (DPoP) – RFC 9449:** binding tokens to client keys using proofs.
- **OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens – RFC 8705:** authenticating clients and binding access tokens to certificates.

Refresh token rotation creates a chain of successor tokens; token families help the AS track that chain and define revocation scope. When a consumed predecessor reappears, the AS can detect signs of token duplication and revoke the family to block further token issuance. For this mechanism to work properly, the AS must manage state atomically, clients must prevent concurrent refreshes, and the system must recognize that already issued access tokens may remain valid until expiration unless resource servers check revocation state.
