# Revocation on Password Change

## 1. The problem: after a password change, can old tokens still be used?

A user suspects their password has been leaked. They log in, change their password, and assume every device or application holding an old session will immediately lose access. Yet a few minutes later, a device that did not log out still successfully calls an API using an **access token** issued before the password change.

This **can happen in an OAuth 2.0 system if no revocation policy has been designed**. Passwords and access tokens are different credentials:

- **Password** serves to prove identity at an authentication step.
- **Access token** is issued by the Authorization Server (AS) for the Client to access the Resource Server (RS) per grant, scope, audience, and expiration.
- **Refresh token**, if issued, lets the Client request new access tokens without requiring the user to re-enter a password on each refresh.
- **Login sessions** at the AS, Identity Provider (IdP), or application can exist independently of access token lifetimes.

**Changing a password does not automatically invalidate already issued tokens under a single mandatory OAuth 2.0 rule.** The system must explicitly define: which event triggers revocation, which tokens/grants/sessions are affected, how the AS enforces it, how RSs observe it, and the maximum blocking latency.

In the **Revocation** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, this lesson focuses on **opaque access tokens**: RSs can verify status using **OAuth 2.0 Token Introspection (RFC 7662)**. Opaque tokens enable the AS to evaluate authoritative state, yet **do not guarantee instant revocation** if replica lag, introspection caches, or network errors remain.

> **Goal:** After this lesson, you can design a "password change or reset → invalidate appropriate credentials" policy, implement it properly across AS/RS without breaking unrelated Clients, and test revocation latency end-to-end.

## 2. Terminology and responsibility boundaries

| Component | Primary responsibility | What cannot be assumed by default |
| --- | --- | --- |
| **User / subject** | Authenticates, requests password change or reset | Not every token is bound to a single user |
| **Identity Provider / identity service** | Manages passwords, security events, authentication sessions | Does not by default manage all OAuth grants at other ASs |
| **Authorization Server (AS)** | Issues tokens, manages grant/refresh/access state, revocation | Not every AS automatically cancels all tokens after a password change |
| **OAuth Client** | Receives and holds tokens, calls APIs, requests refreshes per grant | Does not decide a token is active solely because it still holds the token string |
| **Resource Server (RS)** | Verifies tokens and authorizes per scope/audience/policy | Cannot know a password changed solely from an opaque token string |
| **Token introspection endpoint** | AS returns `active` and permitted metadata to valid callers | Not an instant push notification to every RS |
| **RS introspection cache** | Reduces latency/call count to AS | Does not automatically update when a password changes |

Three events must be kept separate:

1. **Password change:** The authenticated user changes their own password via a valid flow.
2. **Password reset / account recovery:** The user recovers an account using alternative evidence (email, device, MFA, support...). Risk level and session policy may differ.
3. **Compromise response:** Signs of account, token, or Client credential takeover; may require broader revocation than an ordinary password change.

The terms "log out all devices," "revoke grant," "clear cookies," "revoke refresh token," and "revoke access token" **are not synonymous**. You must specify which credential each action protects.

## 3. Does OAuth 2.0 mandate revocation on password change?

**There is no universal rule in OAuth 2.0 that changing a password automatically invalidates all access tokens, refresh tokens, and login sessions.**

- **RFC 7009 — Token Revocation** defines how a Client requests the AS to revoke a token via the revocation endpoint; it **does not define a mandatory password-change trigger** for all systems.
- **RFC 7662 — Token Introspection** defines how authorized callers query token state, with an `active` field in a successful response. It does not mandate which tokens the AS must mark inactive when a password changes.
- **RFC 9700 — OAuth 2.0 Security Best Current Practice** provides principles for protecting tokens and refresh tokens, including reducing replay risk, yet should not be interpreted as "every password change must delete all credential types."

Therefore, **revocation on password change is a designed security policy**, potentially subject to additional constraints from corporate compliance, product requirements, AS–RS contracts, and risk levels.

Examples:

| Scenario | Potentially appropriate policy |
| --- | --- |
| User performs routine password change on a trusted device | Revoke other sessions, keep the freshly re-authenticated session if policy allows |
| User resets password due to suspected intrusion | Revoke related refresh tokens/grants and sessions, invalidate old access tokens |
| Admin forces a password reset | Invalidate user sessions per risk level, require re-authentication |
| Password of a **service account** used by multiple apps | Review the list of credentials/grants tied to that account; do not assume all Client Credentials tokens share the same scope |
| OAuth Client running `client_credentials` unrelated to the user changing password | **Do not revoke merely for sharing an org**, unless policy/account/credentials are genuinely linked |

**Never trade security for a vague rule** like "once the password is changed, assume everything is safe." The system must specify what "safe" means in terms of which tokens stop being accepted and within how long.

## 4. Scoping accurately: which credentials must be handled?

One user can have multiple OAuth Clients and multiple credential types:

| Credential/state | Usually tied to | Must be considered on password change? |
| --- | --- | --- |
| **Opaque access token** | Client, user/grant, scope, audience, expiration | **Yes**, if policy requires blocking tokens issued prior to password change |
| **Refresh token** | Client and grant, potentially with token family | **Very important**, because it can mint new access tokens |
| **AS login session** | Login session at AS/IdP | **Yes**, if the goal is forcing re-authentication |
| **App/BFF session cookie** | Separate application or backend | **Yes**, though it may need its own invalidation mechanism |
| **OIDC ID token** | Identity authentication info issued to Client | Not an access token for calling APIs; handle session/reauth per profile |
| **Authorization grant/consent** | Permissions granted to Client and user | May require revoking grant; not identical to deleting consent |
| **Client secret / private key** | Confidential OAuth Client | **Does not auto-change** when a user changes password, unless Client credentials also leaked |
| **Client Credentials access token** | Service/Client identity | Not automatically revoked on user password change without a direct link |
| **API keys, signed URLs, remember-me devices** | Product-dependent, possibly outside OAuth | Must enter separate policy if the goal is blocking all access paths |

Revocation scope can be described as one of these levels:

1. **One specific session:** cut only the session suspected stolen.
2. **All other sessions of the same user:** keep the newly re-authenticated session, cut the rest.
3. **All user-bound grants/refresh/access tokens issued before a security milestone:** also block tokens in other apps when policy requires.
4. **All credentials linked to a compromised account:** includes API keys, connected apps, recovery factors, or other login rights per runbook.

Which level to pick must be an **intentional decision**, not driven by whichever table an API happens to store tokens in.

## 5. Threat scenario: attacker holds tokens after password changes

Suppose an attacker obtained access token `T1` and refresh token `R1` belonging to the same grant. The user changes their password at 10:00.

```mermaid
sequenceDiagram
    autonumber
    participant U as Người dùng
    participant I as IdP/AS
    participant S as Kho grant và token
    participant X as Bên giữ token bị đánh cắp
    participant R as Resource Server
    U->>I: Đổi mật khẩu bằng luồng xác thực mạnh
    I->>S: Commit password security event + revoke phạm vi đã chọn
    S-->>I: Trạng thái mới đã commit
    I-->>U: Xác nhận đổi mật khẩu thành công
    X->>I: Thử dùng refresh token R1
    I->>S: Kiểm tra grant/family/epoch
    S-->>I: R1 không còn hợp lệ
    I-->>X: invalid_grant
    X->>R: Dùng access token T1
    R->>I: Introspect T1 khi cần
    I-->>R: active=false khi thấy trạng thái mới
    R-->>X: 401 invalid_token
```

The diagram depicts the **design goal** once all checks observe the change. In practice, if the RS keeps an `active:true` cache or the AS reads a lagging replica, **T1 may be accepted temporarily**. Outcomes must be measured against the revocation SLO, not just whether the backend wrote state.

**If you only block login with the old password without revoking refresh tokens**, an attacker can keep requesting new access tokens from `R1`. **If you only revoke refresh tokens while leaving old access tokens active until expiry**, an access window remains. Hence you must separate **preventing new token issuance** from **blocking already issued tokens**.

## 6. Flow from password change to RS enforcing revocation

A complete design has at least four stages:

1. **Confirm a valid password event:** The user/IdP proved authority to make the change; never trust a self-asserted `password_changed=true` request.
2. **AS records authoritative security state:** Increment `security_epoch`, mark grants/refresh families revoked, or update token state per policy.
3. **Publish change safely:** If an event bus exists, emit invalidation after commit, handling retries/idempotency and potential event loss.
4. **RS enforces:** Fresh introspection sees the new state and returns `active:false` for affected tokens; caches are invalidated or expire within defined TTL bounds.

```mermaid
flowchart TD
    A[Người dùng đổi/reset mật khẩu] --> B{Sự kiện được xác thực và ủy quyền?}
    B -- Không --> X[Không thay đổi trạng thái token]
    B -- Có --> C[AS ghi security epoch / revoke grants]
    C --> D{Transaction commit?}
    D -- Không --> Y[Không báo thành công, xử lý lỗi]
    D -- Có --> E[Outbox: sự kiện bảo mật và invalidation]
    E --> F[RS cache invalidation nếu được hỗ trợ]
    C --> G[Introspection đọc trạng thái mới]
    F --> H[RS xác minh lại token]
    G --> H
    H --> I{Token còn active và đủ điều kiện?}
    I -- Không --> J[Từ chối truy cập]
    I -- Có --> K[Tiếp tục kiểm tra audience, scope, quyền dữ liệu]
```

Every deployment does not need to use the exact **same** AS/store/event bus architecture. What is mandatory by design is **defining and proving the cause-and-effect chain** from the password change event to the RS access decision.

## 7. Two revocation approaches: per-token/grant vs security epoch

### 7.1. Revoking tokens/grants by relationship

The AS looks up grants associated with the user, tenant, and issuer, then invalidates them:

```text
user = user-123
related grants:
  grant-1: web-dashboard / authorization_code
  grant-2: mobile-app    / authorization_code
  grant-3: partner-app   / delegated permission

Policy: revoke grant-1, grant-2 và tùy quyết định với grant-3
```

Advantage: clear visibility into which Clients/grants are processed. Drawback: with many tokens across multiple tables/stores or multiple AS instances, "scan and update all" operations can be expensive and easily miss concurrently minted tokens.

If the AS only revokes refresh tokens per grant, you must still determine whether **existing access tokens** are invalidated immediately. RFC 7009 does not guarantee every system auto-revokes all related access tokens merely because a refresh token was revoked.

### 7.2. User security epoch / credential version

Another technique maintains a **monotonically increasing security version** per subject/trust domain:

```text
users_security:
  user_id         = user-123
  security_epoch  = 8

token T1 (cấp trước password change):
  token_epoch = 7

token T2 (cấp sau khi xác thực lại):
  token_epoch = 8

Chính sách:
  user-bound token active chỉ khi token_epoch == current_security_epoch
```

With opaque tokens, the AS can store `token_epoch` in metadata and compare it against the authoritative record during introspection. Incrementing the epoch from 7 to 8 turns old tokens **inactive per policy** without updating every individual token record.

**Epoch is not a mandatory standard field of RFC 7662.** It is an **AS-internal** state mechanism that can manifest as `active:false` to RSs. You do not necessarily expose `security_epoch` to every RS or Client.

### 7.3. Do not substitute uncontrolled timestamps for versions under races

Another approach uses `password_changed_at` and `token.issued_at`:

```text
if token.issued_at < user.password_changed_at:
    inactive
```

However, this approach has latent pitfalls:

- Clock drift between two nodes;
- Second-level timestamp rounding making events within the same second indistinguishable;
- Tokens created in a transaction racing against the password change;
- Clocks stepping backward/forward during token issuance.

**Monotonic versions and transaction/concurrency control** generally make safe boundaries easier to specify. If timestamps are used, you need trusted time sources, sufficient precision, and explicit boundary rules.

## 8. AS must handle token issuance concurrent with password change

A dangerous race:

1. A refresh request reads `security_epoch=7`.
2. User changes password; AS commits `security_epoch=8`.
3. The refresh request started in step 1 proceeds to issue a new access token carrying epoch 7 **after password change already succeeded**.

If introspection checks the current epoch properly, the epoch-7 token will be inactive; yet the Client just received a "new" unusable token. Worse, if the refresh grant is allowed past commit using a stale snapshot and issues an epoch-8 token without re-authentication, **the new password can be bypassed using a stolen refresh token**.

Safe design requires **atomic/consistent binding** among:

- Changes to the subject's credential state;
- Decisions to revoke grants/refresh families;
- Acceptance conditions for refresh tokens;
- Attaching security epoch/grant version when minting new access tokens.

One implementation uses **transactions with locks or optimistic concurrency/version checks**, so a refresh request reading stale state must recheck/abort if the epoch changes before commit. Never rely solely on a delayed `password.changed` event arriving later to clean up misissued tokens.

For multi-region systems, designate an **authoritative data source** and ensure token issuance requests cannot proceed solely off a replica lagging past the threshold.

## 9. Example state machine for tokens and grants

An internal AS model may use:

```text
ACCESS TOKEN:
  ISSUED --> EXPIRED
         --> REVOKED
         --> INACTIVE_BY_GRANT
         --> INACTIVE_BY_SECURITY_EPOCH

REFRESH TOKEN:
  ACTIVE --> CONSUMED_BY_ROTATION
         --> REVOKED
         --> EXPIRED
         --> INACTIVE_BY_GRANT

GRANT:
  ACTIVE --> REVOKED_BY_USER
         --> REVOKED_BY_SECURITY_EVENT
         --> EXPIRED
```

This is an **explanatory model**, not a standard OAuth enum. In reality, `active` is usually **computed from multiple conditions**, not a single status column:

```text
effective_active(access_token, caller, now):
  token_record_exists
  AND token_not_revoked
  AND token_not_expired
  AND grant_and_client_still_allowed
  AND token_security_epoch_matches_subject_if_user_bound
  AND caller_is_authorized_for_introspection
  AND other_authorization_server_policy_holds
```

**Do not assign a user's security epoch to every token in the system.** A `client_credentials` token of an independent service may lack a user subject; it needs invalidation mechanisms keyed by Client/service credential for corresponding incidents.

## 10. Secure password change workflow at the identity service

Before revoking, the system must know **the password change is genuine**:

1. Authenticate the session or established account proof.
2. Require re-authentication using current password or an appropriately strong factor per risk level; do not rely unchecked on a very old session.
3. Validate password policy, anti-abuse, and rate limits.
4. Store the password verifier using proper password hashing, never storing plaintext passwords.
5. Commit the credential change and **security event** with required consistency guarantees.
6. Mark/push impact to grants, refresh tokens, and sessions per policy scope.
7. Send a security notification to the account owner via an appropriate channel, **without disclosing passwords**.

For **password resets**, authentication proof comes from a recovery flow instead of the old password; this can be a higher-risk event leading to a "revoke all sessions" policy. Reset tokens must be protected against replay and bounded in lifetime, usage count, and redirect targets.

**Do not trigger revocation on every wrong password attempt** or incomplete request. Otherwise, an attacker could cause DoS by repeatedly attempting password changes/resets for others.

### Do not equate "success" with "RSs already blocking"

HTTP 200 from the password change endpoint may prove the credential update committed; it **does not by itself prove all RSs have blocked old tokens**. If the UI promises "log out all devices immediately," that claim must match the AS/RS's **enforcement guarantees**, not just UI copy.

## 11. Revocation transactions and transactional outbox

Suppose the AS uses a database for user security state and grants. Two bugs must be avoided:

- **Revoke committed yet invalidation event not sent** because the process crashed.
- **Event sent yet revoke did not commit**; RS clears cache, then introspection sees old state again.

A **transactional outbox** resolves the link between **database updates** and **intent to publish events** by writing them within the same transaction:

```mermaid
flowchart TD
    A[Password change được xác thực] --> B[Transaction ở kho có thẩm quyền]
    B --> C[Update password verifier/security_epoch]
    B --> D[Revoke grants/refresh families theo policy]
    B --> E[Ghi outbox security event]
    C --> F{Commit thành công?}
    D --> F
    E --> F
    F -- Không --> G[Rollback và báo lỗi]
    F -- Có --> H[Publisher gửi event có ID/version]
    H --> I[AS/RS consumers: invalidate cache]
    H --> J[Audit và đo propagation]
    I --> K[Request mới introspect, kiểm tra epoch/grant]
```

An **illustrative** internal event, not a mandatory OAuth schema:

```json
{
  "event_id": "evt-security-114",
  "type": "identity.password_changed",
  "issuer": "https://auth.example.test",
  "subject_ref": "user-123",
  "security_epoch": 8,
  "policy": "revoke_user_bound_sessions_and_grants",
  "committed_at": "2030-01-02T10:00:00Z",
  "correlation_id": "req-7a9"
}
```

Never put old/new passwords, raw access tokens, refresh tokens, client secrets, or recovery codes on the event bus. Events must have **source authentication, subscription authorization, version/ordering policy, idempotency, and retention limits**; `subject_ref` is also identity-linking data needing protection.

### If IdP and AS are two separate systems

You cannot assume password updates at the IdP and grant revocations at the AS happen inside **one ACID transaction**. You need reliable event delivery with appropriate guarantees, retries/reconciliation, IdP source verification, and **a clear definition of when the system may confirm "all tokens are blocked."**

An AS should never accept a `password_changed` request with a user ID self-declared by an arbitrary Client. If security events can be forged, an attacker can cause denial of service by invalidating sessions across masses of users.

## 12. Why is refresh token revocation critical?

Refresh tokens allow Clients to request new access tokens under a grant. If a password change is meant to recover account control, leaving a **stolen refresh token** valid lets an attacker continue **without knowing the new password**.

The AS must check refresh tokens against **Client, grant, subject, token family status, expiration, and security epoch** before minting new access tokens.

```http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rt_example&scope=orders.read
```

Under a policy to "revoke all user-bound refresh tokens prior to password change," the AS must reject old tokens:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_grant"}
```

**Refresh token rotation** marks the old token consumed and replaces it with a new one per policy. Rotation helps detect reuse/replay, yet **does not by itself replace invalidating a token family after a password compromise event**.

In particular, if multiple refresh requests run concurrently with a password change, **atomic checks** are required so an old refresh token cannot accidentally succeed after the grant has been invalidated.

## 13. Revoking issued access tokens and limits of refresh-only revocation

A policy revoking only refresh tokens blocks the ability to **mint new tokens**, yet **does not necessarily block already issued access tokens**. Example:

```text
10:00  User đổi mật khẩu, AS revoke refresh R1
10:01  Kẻ tấn công dùng access T1 (exp=10:15)
10:01  Nếu AS/RS vẫn coi T1 active -> request có thể thành công
10:15  T1 hết hạn theo expiration policy
```

With **opaque access tokens**, the AS can:

- Directly set `revoked_at` on T1 and return `active:false` upon introspection;
- Invalidate the grant containing T1 and have all introspection check the grant;
- Increment **security epoch**, rendering user-bound tokens issued prior to the change inactive.

The specific approach depends on the data model and policy. **Do not update only refresh token state while ignoring that condition in the access token evaluation function** and call it "all tokens revoked."

If a token has 15 minutes left while security requires blocking within 10 seconds, you must have **synchronization paths and cache policies that actually achieve 10 seconds**, rather than waiting for `exp`.

## 14. RFC 7009: what role does the token revocation endpoint play?

RFC 7009 defines an endpoint for **Clients to request the AS to revoke tokens**. Example standard requests include `token`; `token_type_hint` is an optional hint:

```http
POST /revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

token=rt_example&token_type_hint=refresh_token
```

The AS must verify **Client authentication** when applicable and **Client authority over the token/grant**. Do not let one Client arbitrarily revoke another Client's token simply by knowing the token string.

A valid revoke request typically gets **HTTP 200** even if the token is already invalid/nonexistent, following the principle of not disclosing token state to callers who do not need to know. This status **does not by itself prove all RSs dropped caches or token usage stopped across all clusters**.

Distinctions to keep clear:

| Activity | Initiator | Meaning |
| --- | --- | --- |
| **Client calls `/revoke`** | OAuth Client | Asks AS to revoke a token within Client's authority |
| **User changes password** | User/IdP | Credential security event; requires internal policy to trigger revocation |
| **AS revokes on security event** | AS or authorized identity system | Invalidates grants/sessions/tokens per selected scope |
| **RS calls `/introspect`** | Resource Server | Queries whether token is active at that time |

**Do not force users or the frontend to loop through every Client calling `/revoke` per token** when the AS already has centralized revocation by user/grant/epoch. Use an authenticated, audited, and authoritatively designed administrative security workflow.

## 15. RFC 7662: RS detects revoked tokens via introspection

With opaque access tokens, the RS usually does not know the user changed their password without contacting the AS. A typical request:

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_example&token_type_hint=access_token
```

Before password change, a valid token might receive:

```json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "orders-dashboard",
  "sub": "user-123",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

After the revocation event is observed by the AS, that same token may receive:

```json
{
  "active": false
}
```

Per RFC 7662, **`active` is a required field in a successful introspection response**; `scope`, `client_id`, `sub`, `aud`, `iss`, `exp` are **optional metadata per spec**, although an RS may mandate certain fields in its own contract.

**`active:false` is not specific proof that "the password changed."** The token could also be expired, nonexistent, undisclosed to the caller, or invalidated for another reason. The RS should **reject**, not guess the reason to allow it.

**HTTP 200 from introspection does not mean the token is active.** If the response is `{"active":false}`, the RS must not read old scopes from cache and allow access.

## 16. Scope, audience, issuer, and data permissions must still be checked

For every request still confirmed `active:true` by the AS, the RS must check its own conditions:

| Check | Example | Condition to allow |
| --- | --- | --- |
| **Trusted AS/issuer** | `https://auth.example.test` | Metadata from trusted configured source |
| **Audience** | `https://orders-api.example.test` | Token was actually issued for the current RS |
| **Scope** | `orders.read` | Token has the action scope required by the route |
| **Expiration** | `exp` per contract | Token is unexpired and not arbitrarily extended |
| **User/grant security state** | Epoch/grant unrevoked | AS verifies fresh state |
| **Record permissions** | `GET /orders/42` | Principal is allowed to read order 42 |
| **Sender constraint** (if present) | mTLS/DPoP | Presenter proves binding per profile |

After a password change, do not accept an old token merely because `scope=orders.read` and `exp` is still in the future if **policy marked that token inactive**.

Conversely, a token with `active:true` and valid issuer, audience, and scope **is not by default permitted to read another user's data**. The RS still checks tenant, ownership, and business permissions.

**Never include passwords or password hashes in introspection responses** for the RS to compare itself. The RS does not need to know user passwords; the AS is responsible for evaluating authoritative state and publishing only appropriate metadata.

## 17. Introspection cache: why doesn't a password change block RS immediately?

The RS may cache positive introspection responses to reduce latency. Example:

```mermaid
sequenceDiagram
    autonumber
    participant U as Người dùng
    participant A as AS
    participant R as Resource Server
    participant K as RS cache
    U->>A: Đổi mật khẩu lúc 10:00:05
    Note over R,K: Cache T1 active=true từ 10:00:00, TTL 30s
    A->>A: Commit revoke T1/grant
    U->>A: Xác nhận thay đổi
    Note over R: 10:00:12 - yêu cầu với T1
    R->>K: Cache hit
    K-->>R: Snapshot active=true trước revoke
    R->>R: Có thể tiếp tục nếu cache policy cho phép
    Note over K: Hết TTL hoặc nhận invalidation
    R->>A: Introspect T1
    A-->>R: active=false nếu AS đã thấy revoke
    R-->>U: 401 invalid_token
```

**Token hashing at the AS, password changes, or refresh token revocation do not automatically purge all RS caches.**

A safe positive cache policy must bind:

```text
ttl = min(
    configured_positive_cache_ttl,
    remaining_token_lifetime_if_known,
    revocation_staleness_budget,
    other_security_limits
)

if ttl <= 0:
    do_not_cache_positive_response()
```

If `exp` is absent from the response, the RS must rely on the AS–RS contract to set a conservative TTL or avoid caching; if `exp` is mandatory per contract, missing `exp` must reject. Cache keys need **the specific token along with issuer/RS/tenant/policy context** whenever they alter the outcome.

**Do not extend an expired positive cache TTL when the AS times out**. If the AS cannot verify and no valid cache remains per policy, the RS **denies authorization** and can return an appropriate service error.

## 18. Event invalidation: pushing state faster, yet not magic

To detect password changes faster than TTL, the AS can emit events to RSs/gateways or a centralized invalidation mechanism:

```text
AS commit:
  user-123 security_epoch: 7 -> 8

Authenticated event:
  subject_ref: user-123
  issuer: auth.example.test
  security_epoch: 8

RS:
  invalidate matching positive introspection caches
  next request -> introspect again
```

Avoid these mistakes:

- **Lost events:** RS offline or event bus fails, so a ceiling TTL and re-introspection remain necessary.
- **Duplicate/out-of-order events:** Consumers must be idempotent and never overwrite a newer epoch with an older one.
- **Unauthenticated events:** Attackers could forge events to mass-disconnect sessions.
- **Caches without a subject index:** If the RS only holds token hashes and limited metadata, an invalidation mechanism with suitable reference keys/namespaces is needed.
- **Information leaks:** Never publish raw bearer tokens, refresh tokens, or user–token lists to unprotected topics.

**Events are only state/invalidation signals**, and must never directly write `active:true` into caches to grant access. Subsequent access must still rely on valid introspection or an equivalently designed mechanism.

## 19. Distributed consistency and access-blocking budget

Three timestamps must be defined:

- **`t_commit`:** Password change and related security state are committed at the authoritative source.
- **`t_visible`:** All AS endpoints serving introspection on demand observe the new state.
- **`t_enforced`:** RSs stop accepting affected tokens per policy.

Do not equate `t_commit` with `t_enforced`, especially when RSs cache responses and the AS runs multiple replicas.

**Illustrative** budget example for a 10-second token-blocking goal:

| Component | Target threshold |
| --- | ---: |
| Lag for AS replicas to read revoke event | 1 second |
| Maximum RS positive TTL | 5 seconds |
| Processing, network, invalidation, and measurement uncertainty | 2 seconds |
| Buffer | 2 seconds |
| **Total** | **10 seconds** |

A conservative estimate **only makes sense if every component has verifiable bounds**:

```text
max_visibility_lag
  ≈ bounded_AS_state_read_lag
   + maximum_RS_positive_cache_ttl
   + propagation_and_processing_margin
```

If replicas can lag infinitely, RSs are allowed to keep using expired caches during outages, or events can never arrive, **you cannot guarantee a finite SLO** with this addition. Push invalidation can lower average time, yet does not replace testing missed-event scenarios.

For sensitive APIs, consider **no positive caching**, using a more consistent introspection source, or setting very short TTLs. That is a trade-off among latency, AS load, and availability during AS outages.

## 20. How do opaque tokens differ from JWTs on password change?

| Criterion | Opaque access token + introspection | Locally verified JWT access token |
| --- | --- | --- |
| RS checks token | Queries AS/trusted state, may use cache | Verifies signature and claims with trusted keys |
| Revocation on password change | AS can alter grant/epoch state and return `active:false` | Updating AS state alone **does not alter a signed JWT** |
| Validity of issued tokens | Depends on AS observed state and RS cache | Can persist until `exp` if RS checks no extra state |
| Fast block before `exp` | Possible via introspection + invalidation + TTL | Needs denylist, token version/session lookup, introspection, or equivalent |
| AS outage | RS may be unable to introspect on cache miss | RS can keep verifying locally while keys, issuer, and policy remain valid |
| Verification scope | Still must check issuer/audience/scope/permissions | Also must check corresponding attributes |

**JWT does not mean irrevocable; opaque also does not mean instant revocation.** The main difference lies in the **state verification path** and where the RS obtains required data.

If a JWT contains a version claim like `security_epoch` yet the RS only verifies the signature without comparing against a current version source, that claim **does not automatically invalidate old tokens** when the user changes passwords. Blocking early requires a state lookup/update mechanism.

## 21. Login sessions, cookies, OIDC logout, and OAuth grants

Products often want "password change → log out all devices." Yet:

- **AS login session** may live in an IdP cookie.
- **Client session** may be an app or BFF cookie.
- **Access tokens** may still be held by Clients or an attacker elsewhere.
- **Refresh tokens** can issue new access tokens if unrevoked.
- **OIDC ID tokens** are identity artifacts for the Client, not credentials substituting for access tokens when calling RSs.

**OIDC logout** mechanisms like RP-Initiated, Front-Channel, or Back-Channel Logout can help coordinate terminating Client sessions when supported, yet **must not be confused with RFC 7009 revocation or RFC 7662 introspection**. Not every Client supports all logout mechanisms, and sending a logout callback does not mean old access tokens were marked inactive by the AS.

For example, a BFF has its own session cookie. The AS revokes grants and access tokens, yet the BFF cookie remains: the BFF must handle session state and prevent the Client from borrowing another unmanaged credential. Conversely, merely deleting the BFF cookie while keeping refresh tokens in another store can also fall short of the security goal.

**You need a matrix of "which credential is cut at which layer"**, rather than treating a single `logout()` call as a system-wide guarantee.

## 22. Keep current session or force re-login everywhere?

Two common policies:

### Policy A — keep current session after password change

The user strongly re-authenticated in the current session and successfully changed the password. The system can issue a **new session/token carrying the new security epoch** for the current device, while invalidating other sessions.

Condition: must **accurately distinguish session ID/device ID and re-authentication evidence**, preventing an old refresh token from impersonating the "current session"; new tokens are issued only **after committing** security state and checking new constraints.

### Policy B — terminate all sessions, including the one changing the password

After the change, all old user-bound sessions/grants are invalidated and the user is forced to log back in with the new credential. This suits **password resets due to suspected compromise**, though it affects UX and active integrations.

**There is no single mandatory behavior** across all OAuth apps. Decide based on risk policy, inform users clearly, and test all affected Clients.

A dangerous choice is keeping the current session **solely based on a cookie ID** without checking whether that session may have been stolen. For high-risk events, strong factor re-authentication and invalidating all sessions may be required.

## 23. Multi-tenancy, multiple issuers, and third-party apps

In multi-tenant or multi-AS/IdP systems:

1. **User ID alone is insufficient as a global identifier.** `sub=user-123` from issuer A can be a different person from `sub=user-123` from issuer B.
2. Security events must carry **trusted issuer/trust domain and tenant**; the AS must map subjects accurately.
3. Never broadcast raw tokens to every introspection endpoint to hunt for token ownership.
4. When a password changes at **IdP A**, do not assume federated AS B has revoked its own tokens.
5. If a third-party app holds a long-lived **delegated grant**, policy must state whether credential change events affect that grant; it cannot be guessed from Client name.
6. **MFA factors, passkeys, API keys, or service principal tokens** have lifecycles distinct from passwords; separate compromise response policies are needed when aiming to lock an entire account.

A system linking accounts with partners may have to **send trusted security events** or request revocation at the corresponding AS. Contracts, identity mapping, and result confirmation are required; **never emit an unauthenticated message carrying `sub` and assume every place disconnected sessions**.

## 24. Example SQL model for security epoch and grants

Illustrative **internal schema**, not a standard OAuth structure. Opaque tokens can be stored under **digest/HMAC**, without needing raw bearer tokens:

```sql
CREATE TABLE subject_security (
  issuer_id TEXT NOT NULL,
  subject_id TEXT NOT NULL,
  security_epoch BIGINT NOT NULL,
  credential_changed_at TIMESTAMPTZ NOT NULL,
  PRIMARY KEY (issuer_id, subject_id)
);

CREATE TABLE oauth_grants (
  grant_id TEXT PRIMARY KEY,
  issuer_id TEXT NOT NULL,
  subject_id TEXT,
  client_id TEXT NOT NULL,
  grant_security_epoch BIGINT,
  revoked_at TIMESTAMPTZ
);

CREATE TABLE opaque_access_tokens (
  token_digest BYTEA PRIMARY KEY,
  grant_id TEXT NOT NULL,
  token_security_epoch BIGINT,
  expires_at TIMESTAMPTZ NOT NULL,
  revoked_at TIMESTAMPTZ
);

CREATE TABLE oauth_security_outbox (
  event_id TEXT PRIMARY KEY,
  issuer_id TEXT NOT NULL,
  subject_id TEXT NOT NULL,
  event_type TEXT NOT NULL,
  security_epoch BIGINT NOT NULL,
  published_at TIMESTAMPTZ
);
```

A real model must address **tenants, indexes, foreign keys, refresh token families, grant/client relationships, transactions, and retention**. Do not reuse identical `token_digest` values across multiple issuers or token types without domain separation and guaranteed uniqueness.

An illustrative transaction for a policy **invalidating all user-bound grants prior to the new epoch**:

```sql
BEGIN;

-- Chỉ chạy sau khi security event đã được xác thực/ủy quyền.
UPDATE subject_security
SET security_epoch = security_epoch + 1,
    credential_changed_at = CURRENT_TIMESTAMP
WHERE issuer_id = :issuer_id
  AND subject_id = :subject_id
RETURNING security_epoch;

-- Lấy đúng epoch mới từ câu UPDATE ở trên bằng ứng dụng/transaction.
UPDATE oauth_grants
SET revoked_at = CURRENT_TIMESTAMP
WHERE issuer_id = :issuer_id
  AND subject_id = :subject_id
  AND revoked_at IS NULL;

INSERT INTO oauth_security_outbox (
  event_id, issuer_id, subject_id, event_type, security_epoch
) VALUES (
  :event_id, :issuer_id, :subject_id,
  'identity.password_changed', :new_epoch
);

COMMIT;
```

**This is illustrative code**, omitting password verifier updates and handling every failure mode. In real deployments, password verifier updates, security epoch, and grant impacts must be coupled via a **designed transaction or distributed consistency mechanism**. If the password verifier lives on an IdP separate from the AS, you cannot copy the monolithic transaction above and claim cross-system atomicity.

**Important:** Never authorize access merely because the transaction wrote the outbox. Introspection must check grant/epoch **against fresh state** and RSs must follow cache policy.

## 25. AS pseudocode: deciding `active` with the new epoch

JavaScript pseudocode showing how the AS uses trusted data to determine whether a user-bound opaque token remains active:

```javascript
async function introspectUserBoundAccessToken(rawToken, caller, ctx) {
  if (!ctx.isAuthorizedIntrospectionCaller(caller)) {
    throw new Error("introspection_caller_unauthorized");
  }

  // Đọc bằng digest/HMAC; không cần lưu bearer token thô.
  const token = await ctx.lookupOpaqueAccessToken(rawToken);
  if (!token) return { active: false };
  if (token.revokedAt || ctx.now() >= token.expiresAt) {
    return { active: false };
  }

  const grant = await ctx.readAuthoritativeGrant(token.grantId);
  if (!grant || grant.revokedAt || !grant.clientEnabled) {
    return { active: false };
  }

  if (grant.subjectId !== null) {
    const security = await ctx.readAuthoritativeSubjectSecurity({
      issuerId: grant.issuerId,
      subjectId: grant.subjectId
    });
    if (!security ||
        token.securityEpoch !== security.securityEpoch) {
      return { active: false };
    }
  }

  // Ngoài epoch, AS còn kiểm tra grant, type, expiry,
  // caller policy, sender constraints và metadata được phép lộ.
  return ctx.buildAllowedIntrospectionResponse(token, grant, caller);
}
```

**Do not let `readAuthoritativeSubjectSecurity` return infinitely stale state** from a replica and conclude `active:true`. Under concurrent transactions, token, grant, and epoch checks need a **consistency contract** strong enough to prevent authorizing after the committed revocation point.

**Do not treat `subjectId === null` as automatically a valid service token**. This example only skips the user epoch in that branch; Client Credentials conditions, grants, audience, scope, expiration, and AS policies must still be verified.

For the RS, **there is no need to receive raw epochs** if the AS already evaluates and returns `active:false`. The RS focuses on verifying the introspection source, audience, scope, expiration, resource permissions, and cache management.

## 26. Errors and fault tolerance after password change

| Scenario | Risk | Proper handling |
| --- | --- | --- |
| Password update succeeds, grant revoke fails | User thinks sessions were cut yet tokens remain | Never promise blocked; controlled retry/reconcile, incident monitoring |
| Event publish fails after commit | RS misses invalidation | Transactional outbox + retry; ceiling TTL still applies |
| AS replica lags | Introspection may see old epoch/grant | Appropriate consistency/read policy, lag alerts |
| RS still caches `active:true` | Old tokens still usable during TTL | Short TTL/invalidation per revocation budget |
| AS introspection times out | Cannot verify token | Do not authorize if cache invalid; appropriate service error |
| AS secret manager/DB fails | AS cannot read authoritative data | Do not return `active:true` by default |
| Two concurrent password changes | Epoch or grant state overwritten | Transaction/optimistic locking, monotonic version |
| Refresh request runs alongside password change | New token issued from old refresh grant | Atomic check of epoch and grant before commit |
| Client misses logout event | Client UI remains logged-in state | RS/AS still block token per policy; Client updates session upon learning new state |
| User changes password yet still holds API keys | Alternate access paths exist | Policy/runbook for API keys and non-OAuth credentials |

**Fail closed** means not processing a protected request when unable to prove credential eligibility. Yet fail closed **does not mean every infrastructure error must return `401 invalid_token`**: the RS can return `503 Service Unavailable` so the Client does not assume the user definitely must log in again.

Example RS error when AS confirms token inactive:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Never send a message like "token revoked because user X changed password at time Y" to unauthorized callers: this can expose account info or security events.

## 27. Observing and measuring revocation enforcement

A dashboard counting `password_change_success_total` is not enough to prove the security policy works. Measure up to **the point RSs stop accepting tokens**:

| Suggested metric / audit | Purpose |
| --- | --- |
| `password_change_commits_total` | Count of successful password change events |
| `password_reset_commits_total` | Count of authenticated credential resets/recoveries |
| `security_epoch_updates_total` | Count of authoritative security version changes |
| `grant_revocations_by_security_event_total` | Scope of grants revoked per policy |
| `refresh_token_reuse_detected_total` | Detection of consumed/revoked refresh tokens being retried |
| `outbox_backlog` and `event_delivery_lag_ms` | Delayed security/invalidation events |
| `as_revocation_visibility_lag_ms` | Lag for AS replicas to observe new epoch/grant |
| `rs_cache_positive_ttl_seconds` | Bounds and distribution of positive cache TTLs |
| `revocation_commit_to_enforced_ms` | Latency from commit until RS actually rejects |
| `introspection_error_rate` | Network, AS/credential/schema errors rather than inactive tokens |
| `post_password_change_access_accepts_total` (protected test/monitor) | Detect old tokens accepted past budget after security event |

Metric names are **examples only**, not OAuth standards. Never put passwords, reset codes, bearer tokens, refresh tokens, token digests, or `sub` into high-cardinality metric labels. Use request IDs and protected internal identifiers per auditing procedures.

### Measuring time from commit to enforcement

In testing:

1. Issue token `T1` before password change and verify it works at selected RSs.
2. Record the timestamp when AS/IdP **committed** the security event per contract.
3. Continuously probe token T1 across **all RS instances/zones**, recording the last time it was accepted and when rejection stabilized.
4. Inspect AS introspection, cache hits, event delivery, replica lag, and clock offsets concurrently.
5. Report worst case/p95/p99 appropriately along with operational assumptions.

**Do not take HTTP 200 of the password change endpoint as the moment RSs surely block**. If AS/RS clocks drift, synchronize clocks or use a test agent with reliable timing when computing latency.

## 28. Functional and security testing checklist

| Scenario | Expected result |
| --- | --- |
| Successful password change under revoke-all policy | Related grants/refreshes/sessions and old access tokens invalidated per contract |
| Password change fails due to wrong old password | Does not trigger bulk revocation |
| Password reset via verified recovery | Applies defined high-risk policy |
| Attacker forges `password.changed` event | AS rejects unauthenticated/unauthorized events |
| Revoke refresh token only | Test confirms whether old access tokens are blocked per policy |
| Old refresh token used after password change | AS returns `invalid_grant` if grant/family/epoch invalidated |
| Refresh requests concurrent with password change | Does not mint token crossing new security epoch via stale state |
| Token issued after re-authentication | Carries new epoch, matching grant/scope/audience, works per policy |
| Old access token introspected after commit | Returns `active:false` when AS sees new state |
| RS has `active:true` cache prior to revoke | Does not allow past approved staleness budget |
| RS offline during invalidation event | Once TTL expires, stops using old snapshot |
| Duplicate or out-of-order events | Consumer is idempotent, never regresses epoch |
| Event publish fails after commit | Outbox/retry or reconciliation does not lose revocation |
| AS read replica lags | Staleness bound enforced; alerts/handles when threshold exceeded |
| AS introspection timeout, cache expired | RS fails closed, never returns fake `active:true` |
| User A changes password, user B's tokens | Does not accidentally revoke unrelated users |
| Two issuers sharing same `sub` | Never mixes epochs/subjects across issuers and tenants |
| Independent `client_credentials` token | Not revoked by unrelated password change |
| Live API keys or BFF sessions | Separate policy blocks access paths if "log out all" required |
| Valid scope but wrong audience | RS rejects token, even if unrevoked |
| Token right audience/scope yet lacks record permission | RS denies per object policy |
| User-bound token prior to new epoch, `exp` in future | AS still returns inactive if epoch policy applies |
| Repeated password changes or request retries | Does not abnormally bump epoch or lose state; controlled idempotency |
| Rejected for inactive token | Client receives no unnecessary password/internal event details |
| Logs, audits, and tracing | Contain no passwords, recovery codes, or raw access/refresh tokens |

Combine **unit tests** for security epoch and scope policies, **integration tests** with real AS/token store, **distributed tests** for caching/replication/outbox, and **end-to-end tests** from Client → RS → AS after password change.

**A test that "changed password then logged back in successfully" does not prove old tokens were blocked.** The vital proof lies in requests still presenting **pre-event tokens** across different RSs.

## 29. Real-world scenario: orders platform with web and mobile apps

Suppose user `user-123` has:

- Client **`orders-web`** with access token `A1` and refresh token `R1`;
- Client **`orders-mobile`** with access token `A2` and refresh token `R2`;
- A **background report-worker** using its own `client_credentials`;
- **`orders-api`** with an 8-second positive introspection cache;
- AS with two replicas, maximum designed revocation state read lag of 1 second.

The user clicks **"Change password and log out other devices."**

### Policy chosen for this example

1. Require re-authentication with appropriate evidence before changing password.
2. Commit new credential, increment `user-123`'s `security_epoch`, and revoke old user-bound grants.
3. Allow creating a **new web session** after re-authentication; new session/token carries the new epoch.
4. Old `A1`, `A2`, `R1`, `R2` are all invalidated per AS state.
5. **Report-worker** is not revoked merely because the user changed their password, as it does not belong to those user-bound grants.
6. AS pushes invalidation events; RS retains ceiling TTL and cache-miss handling.
7. Goal for blocking old tokens across all RSs is defined and measured; do not promise "instantly" if architecture still permits 8-second caches.

### Request comparison

| Request after password change | Expected result |
| --- | --- |
| Web uses `R1` to refresh | Rejected if grant is revoked |
| Mobile uses `R2` to refresh | Rejected |
| Mobile uses `A2` with `exp` in future | Rejected by RS once AS/RS observe new state, within SLO |
| Web uses new access token `A3` after reauthentication | Allowed to proceed if audience/scope/permissions match |
| Report-worker uses its own service token | Unaffected, barring separate security policy |
| Old tokens of another user in same tenant | Unaffected |

### If mobile still works with `A2` after 30 seconds

Do not just ask "did AS revoke it?"—check:

- Is RS cache TTL actually 8 seconds, or did it auto-extend on AS timeout?
- Did AS-2 read a stale replica or forget comparing `security_epoch`?
- Were invalidation events lost?
- Was cached metadata mixed across issuers, RSs, or other tokens?
- Does mobile hold **another credential** still active (API key, session, newly minted token)?
- Are timestamps and clock health reliable enough to conclude 30 seconds?

**Fixing the right layer** matters more than increasing password complexity or merely shortening `expires_in` while AS/RS logic remains broken.

## 30. Common misconceptions

1. **"Changing a password makes OAuth auto-revoke all access tokens."** No universal rule; requires policy and enforcement.
2. **"Revoking refresh tokens is enough to block all requests using access tokens."** No, old access tokens can remain active.
3. **"Opaque tokens are always blocked instantaneously when AS changes state."** Not if RS caches/AS replicas stay stale.
4. **"A token with `exp` in the future must remain active even if the user changes password."** No: AS can invalidate tokens early per policy.
5. **"The RFC 7009 revocation endpoint is an automatic notification to RSs."** No; it defines token revocation requests sent to the AS.
6. **"`active:false` always means the password changed."** No; there are many reasons and AS may intentionally not disclose.
7. **"Clearing browser cookies alone logs out all devices."** No; refresh tokens and sessions on other Clients can persist.
8. **"OIDC logout always revokes all OAuth access tokens."** Not by default; requires explicit linking mechanisms.
9. **"A `security_epoch` claim inside a JWT automatically revokes old JWTs."** Not if RS does not check current state.
10. **"All `client_credentials` tokens belong to the user who just changed password."** No; must identify the right principal and grant.
11. **"An unauthenticated `password_changed` event should still be processed to be safe."** Wrong: can cause DoS and data exposure.
12. **"With invalidation events, you can cache `active:true` forever."** No; events can be lost or delayed.
13. **"After password change, only checking `scope` and `aud` is needed."** No: active/epoch/grant state remains essential.
14. **"Changing password at IdP means all linked ASs are updated."** Not when federated systems lack propagation guarantees.
15. **"HTTP 200 from password change proves all RSs stopped access."** No; end-to-end enforcement must be measured.

## 31. Self-check questions

1. Why does changing a password not automatically invalidate OAuth access tokens under a single universal standard rule?
2. State the differences among password change, password reset, and account compromise handling.
3. Distinguish access tokens, refresh tokens, OAuth grants, and session cookies when executing "log out all devices."
4. If only the refresh token is revoked, until when can an already issued access token still be used?
5. How does a security epoch invalidate old tokens without updating individual token records?
6. Why might a `password_changed_at` timestamp be less safe than versioning under concurrency/clock skew?
7. How do you prevent an in-flight refresh request from minting a new token from an old grant after password change commits?
8. What bugs does a transactional outbox solve when emitting revocation events?
9. How do RFC 7009 and RFC 7662 serve two different jobs?
10. If introspection returns `active:false`, may the RS use old cached scope/exp to grant access?
11. Why can an RS positive cache allow old tokens to still be accepted after password change?
12. When AS and IdP are two independent systems, what extra mechanisms are needed for reliable propagation?
13. Which `client_credentials` tokens should/should not be affected when a user changes their password?
14. What is an end-to-end revocation SLO, and which timestamps should be measured?
15. Why cannot OIDC logout, cookie clearing, and OAuth token revocation be used interchangeably?
16. In a multi-issuer model, why can't `sub` alone be used as a system-wide revocation key?
17. If the AS times out and the RS cache has expired, why shouldn't you "temporarily pass through"?
18. In the web/mobile/report-worker scenario, design the matrix of which tokens are blocked and which are kept.

**Key takeaway:** **Revocation on password change is a security policy designed on top of OAuth 2.0, not a mandatory automatic side effect of updating a password.** Distinguish **access tokens, refresh tokens, grants, sessions, and Client credentials**; block old user-bound tokens via **security epoch or authoritative grant/token state**, resolve refresh races with transactions/consistency, and propagate invalidation safely. With **opaque access tokens**, RSs typically use **RFC 7662 introspection** to obtain `active`, while still checking issuer, audience, scope, expiration, and data permissions, and managing **cache TTLs, replica lag, outages, and end-to-end revocation latency**. **The goal is not "password changed," but "all access paths are blocked in the exact committed scope and timeframe."**
