# Token Deletion

## 1. What does "token deletion" actually mean?

In OAuth 2.0 systems, **token deletion** can refer to very different actions. An application might delete an access token string from memory; an Authorization Server (AS) might revoke token validity; a database might delete a stored record; and a Resource Server (RS) might delete an introspection result from cache. These actions **are not equivalent**.

Example: a user logs out of a task management app. The app deletes the stored `access_token`. If the token string is a **bearer token** and an attacker copied it earlier, deleting the copy on the user's device **does not invalidate the attacker's copy**. To block that token, the system must have a **revocation** mechanism on the verification side and ensure the RS receives the change within an appropriate time.

For the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, the goal is to design token deletion actions with real security meaning in OAuth 2.0, especially when **opaque access tokens** are verified by the RS using **introspection**. The system must coordinate deletion/revocation, scope, audience, lifetime, caching, and fault tolerance.

### Table distinguishing actions commonly lumped together as "deletion"

| Action | Where it happens | Direct effect | Guarantees immediate token invalidation across all RSs? |
|---|---|---|---|
| **Deleting token copy** | Client: memory, cookie, storage | Client can no longer use that copy | **No**; other copies may still exist. |
| **Token revocation** | AS or state store controlled by AS | AS no longer considers the token active per policy | **Not strictly** if RS caches stale results or verifies offline. |
| **Deleting token record** | AS Database/Token Store | Removes reference record, if architecture uses reference tokens | Only if all verification paths depend on the deleted state and no stale cache remains. |
| **Cache invalidation** | API Gateway/RS/shared cache | Forces fresh checks not to use stale results | Does not change state at the AS; must coordinate with revocation. |
| **Periodic deletion of expired tokens** | Storage/cleanup worker | Reduces leftover data and storage cost | Token should already have expired before physical deletion. |
| **Logout** | Client or login session system | Ends session within the designed logout scope | Does not automatically revoke all access tokens, refresh tokens, or sessions elsewhere. |

**Core point:** "No longer storing the token string here" differs from "Every RS will reject the token." To confirm a deletion action is effective, ask: **who holds the token, who checks the token, where does the validity decision live, and when does the cache update?**

## 2. Participants and state ownership

In a system using opaque tokens, roles are typically as follows:

- **Client:** receives an access token upon completing an OAuth flow (e.g., Authorization Code + PKCE or Client Credentials), sends the token to the RS, manages its active copy, and may request the AS to revoke tokens per granted permissions.
- **Authorization Server (AS):** issues tokens; manages validity, expiration, revocation, client/grant bindings, and the introspection endpoint; may support a revocation endpoint per RFC 7009.
- **Resource Server (RS):** receives access tokens, introspects when needed, checks `active`, `scope`, `aud`, lifetime, and business policies; may cache introspection results.
- **Token Store:** AS's data store for managing token state. With **reference opaque tokens**, the token value maps to server-side metadata. Not every opaque token must be a database key.
- **Cache/Message Bus:** mechanisms to reduce introspection load or propagate cache invalidation events. If asynchronous, delivery latency and failures must be counted in the committed revocation window.

Distinguish **access tokens** from **refresh tokens** and **ID tokens**: access tokens are for the RS, refresh tokens are used at the AS to request new access tokens, and OpenID Connect ID tokens are for the Client in authentication contexts. Deleting one token type does not automatically delete or invalidate another.

## 3. States in the token lifecycle

A token can pass through the following logical states:

```mermaid
stateDiagram-v2
    [*] --> Issued: AS phát hành
    Issued --> Active: Đã có hiệu lực theo chính sách
    Active --> Expired: Qua thời hạn
    Active --> Revoked: AS thu hồi
    Issued --> Revoked: Thu hồi trước khi sử dụng
    Expired --> Cleanup: Dọn lưu trữ
    Revoked --> Cleanup: Qua thời hạn lưu dữ liệu cần thiết
    Cleanup --> [*]: Xóa vật lý theo chính sách
```

The diagram depicts **logical states**, without requiring each state to be a database column or every implementation to share the same model. A token reaching `Expired` or `Revoked` does not necessarily require immediate record deletion: the system may need to keep minimal info for anti-replay, cache sync, auditing, or retention compliance.

**Expiration differs from revocation:**

- **Expiration:** the token expires because it reached its scheduled timestamp, usually via `exp` or internal TTL.
- **Revocation:** the AS proactively makes the token no longer accepted before its natural expiration.
- **Physical deletion:** removing bytes/records from storage; a data management task that can only substitute for revocation if verification truly depends on record existence.
- **Cache eviction:** deleting a cached `active=true` value at the RS; does not itself delete or revoke the token at the AS.

## 4. When is token deletion or revocation needed?

| Event | Action to consider | Scope to clarify |
|---|---|---|
| User signs out of one device | Delete token and session at Client; request revocation of session-bound tokens/refresh tokens if policy requires. | Current session only or all devices? |
| User selects "sign out of all devices" | Revoke all grants/refresh tokens or sessions belonging to the user per AS capability; invalidate related access tokens. | Which Clients, tenants, and sessions are affected? |
| Lost device or suspected token leak | Revoke affected tokens/sessions, restrict access, possibly force re-authentication. | Maximum time to detect and block? |
| Administrator removes account permissions | Revoke access tokens or check permissions dynamically; lock grants if appropriate. | Do permission changes need immediate effect? |
| Client disabled or credentials leaked | Revoke related tokens and grants, rotate credentials, block new token issuance. | How long do already-issued access tokens stay alive? |
| Access token expires normally | AS/RS reject expired token; delete record on cleanup schedule. | Metadata retention duration for auditing? |
| Refresh token rotated | Old token invalidated per policy and new token stored securely. | How to detect reuse of old refresh tokens and handle the token family? |

With **Client Credentials**, tokens represent the permissions of the application/service itself, not necessarily an end user. Revoking when a service is disabled must rely on `client_id`/grant and AS policy, avoiding assuming every `sub` is a user.

## 5. Deleting at the Client: necessary but insufficient

At the Client, tokens can reside in RAM, session storage, browser storage, cookies, mobile secure storage, or a backend database. Each location needs corresponding cleanup. The Client must avoid copying tokens into multiple uncontrolled places.

### 5.1. Web applications

If the app holds tokens in tab memory, references can be cleared on logout and UI state refreshed. If using a backend/session cookie with the `HttpOnly` flag, the server needs to destroy the corresponding session while the response clears the browser cookie:

```http
HTTP/1.1 200 OK
Set-Cookie: session=; Max-Age=0; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

To delete a cookie properly, identifying attributes like **name, path, domain** must match the cookie to delete per cookie rules. `Secure`, `HttpOnly`, and `SameSite` are context-appropriate protections, not a way to delete tokens at the AS. When a cookie only holds a **session ID**, deleting the cookie must also accompany invalidating the **server-side session** when needed.

Do not assume calling `localStorage.removeItem("access_token")` suffices for secure logout: the token may live in another tab, app cache, logs, memory dumps, or have already been copied. Long-term token storage in JavaScript-accessible storage increases XSS impact; a Backend-for-Frontend (BFF) or secure session design can reduce browser token exposure.

### 5.2. Mobile/desktop apps and backends

- **Mobile/desktop:** delete tokens from protected storage used by the app, clear in-memory references where possible, cancel tasks/background jobs that should not keep sending old tokens; the app must accept it cannot guarantee immediate erasure of every physical copy in memory/backups.
- **Backend:** delete tokens stored in sessions, credential stores, or service token caches; never let logged-out tokens be picked up again from queues, retry caches, or log records.
- **Refresh tokens:** need separate protection and handling, because if still valid, the Client could use one to request a new access token after deleting the old access token.

**Recommended sequence on logout:** stop issuing new requests using the token → request AS revocation per policy scope → invalidate backend session if any → delete Client tokens/session → update UI. If the revocation call hits a network error, the Client should still clear local copies and record that **AS-side revocation is unconfirmed**, per the designed retry/recovery policy. Never display "revoked on all devices" without evidence.

## 6. Revoking via the OAuth 2.0 Token Revocation Endpoint

RFC 7009 defines a **token revocation endpoint** for Clients to ask the AS to stop accepting a token. This is the standard mechanism to distinguish from "deleting the token from the Client."

Hypothetical endpoint example:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.com
Authorization: Basic <client-credentials-hop-le>
Content-Type: application/x-www-form-urlencoded

token=opq_A12_example&token_type_hint=access_token
```

This illustrates a request from a **confidential client** using HTTP Basic authentication. Public clients must follow the AS's authentication/identification policy and never embed a client secret in frontend code. Always send over HTTPS. The `token_type_hint` value is only a **hint**, not proof of token type.

When handled successfully, the AS typically returns:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
```

Under RFC 7009, the AS also returns **HTTP 200** when the token value is invalid/non-existent under normal processing, to avoid creating an oracle to probe whether tokens exist. Therefore **HTTP 200 confirms the request was processed by the endpoint, not proof that the token definitely existed or that all RSs have seen the change**.

### 6.1. Which tokens does revocation affect?

| Token submitted for revocation | Expected outcome | What to check at the AS |
|---|---|---|
| **Access token** | That token is invalidated if the AS supports revocation for this token type. | Does it also revoke the corresponding refresh token or whole grant? Do not guess. |
| **Refresh token** | Refresh token is invalidated; RFC 7009 recommends the AS also invalidate related access tokens under the same authorization grant when supported. | Are related access tokens revoked and new issuance from the grant blocked? |
| **Unknown/already-revoked token** | Handled idempotently and returns an appropriate response, usually `200`. | Does not disclose token existence via the response. |

RFC 7009 permits the endpoint to return standard errors, such as `unsupported_token_type` when the AS does not support revoking the requested token type. Clients must read AS documentation and not treat every HTTP error as having the same meaning.

### 6.2. Revocation does not replace authorization checks

Even when a token remains `active=true`, the RS only accepts a request if it satisfies:

1. Token comes from a trusted AS per the configured verification method.
2. Token was issued for the API's exact **audience**.
3. Token has the required **scope** and business permissions.
4. Token is unexpired and unrevoked per sufficiently trusted state.

For example, `scope=tasks:read` does not grant permission to call `POST /tasks` requiring `tasks:write`; `aud=https://billing.example.com` does not allow calling the tasks API merely because the token has not been revoked.

## 7. Deleting tokens at the Authorization Server: what to do with reference tokens?

A common opaque access token implementation is a **reference token**: the AS generates an unpredictable random string, stores metadata tied to an identifier/token digest, and uses that info to answer introspection.

Example logical structure (not required to match any specific database):

| Internal attribute | Example | Purpose |
|---|---|---|
| `token_digest` | Keyed hash of the token | Look up without storing the raw token in readable form, if design supports it. |
| `client_id` | `tasks-web` | Associate the token with the Client. |
| `subject_id` | `user-42` | Authorized subject, when applicable to the grant. |
| `audience` | `https://tasks-api.example.com` | Restrict target resource. |
| `scope` | `tasks:read` | Granted permissions. |
| `expires_at` | Unix timestamp or UTC time | Enforce expiration and support cleanup. |
| `revoked_at` | Timestamp or `null` | Reflect revoked state. |
| `grant_id` | Grant/family identifier | Support group token revocation per policy. |

**Immediate physical deletion** of a reference token record usually makes the next introspection return `active=false` because the record is not found. However, it can also destroy the ability to tell which tokens belong to which grant, support auditing, or revoke an entire group. Thus many systems use **logical revocation first, physical cleanup later**.

### 7.1. Logical revocation (soft revoke) and tombstones

Instead of deleting the record immediately, the AS can update `revoked_at` or a `REVOKED` status. The token is thereafter not considered active in any new introspection calls.

A **tombstone** is a minimal record indicating an identifier/token digest has been invalidated; useful when preventing reuse, synchronizing clusters, or keeping proof of revocation without keeping all sensitive metadata. Storage format, retention period, and access control depend on system requirements.

### 7.2. Avoid unnecessary raw token storage

Opaque tokens must have high enough entropy and be generated from a secure random source. If the lookup model permits, the AS can store a **keyed HMAC/digest** of the token rather than the raw token, then compute the digest during introspection to locate the record. This reduces risk if the database is read inappropriately, though it **does not replace** transport encryption, DB access restrictions, key management, log protection, or token entropy.

Design HMAC key rotation and parallel handling of unexpired tokens, if applicable. Never truncate digests arbitrarily to the point of easy collisions; never print sensitive tokens/digests casually into telemetry.

### 7.3. Illustrative revocation pseudocode

```text
function revokeToken(token, authenticatedClient):
    validateClientAndRevocationAuthorization(authenticatedClient)
    record = findTokenBySecureDigest(token)

    if record does not exist:
        return 200  // Không tiết lộ token có tồn tại hay không

    if not clientMayRevoke(authenticatedClient, record):
        followAuthorizationServerPolicyWithoutDisclosingTokenExistence()

    transaction:
        markTokenRevoked(record.id, now)
        revokeRelatedTokensIfPolicyRequires(record.grantId)
        enqueueCacheInvalidationEvent(record.id, record.grantId)

    return 200
```

Pseudocode expresses intent; implementations need an appropriate transaction/outbox to avoid a state where "AS committed revoked yet the invalidation event was lost." Sensitive state info must be protected. **Do not** use a callback in the Client as the sole decider of whether a token is valid.

## 8. How does the Resource Server learn a token was deleted/revoked?

With opaque tokens, the RS typically calls the AS's **introspection endpoint** (RFC 7662). The request contains the token to inspect; the RS must authenticate itself to the endpoint if required by the AS and use HTTPS.

Example:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-rieng-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_A12_example&token_type_hint=access_token
```

Before revocation, the AS may return:

```json
{
  "active": true,
  "client_id": "tasks-web",
  "sub": "user-42",
  "scope": "tasks:read",
  "aud": "https://tasks-api.example.com",
  "iss": "https://auth.example.com",
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

After revocation is recorded by the AS, on a new introspection call the AS typically returns:

```json
{
  "active": false
}
```

The AS may omit the reason for returning `active=false`; the RS should not display speculated information such as "account was deleted" or "token belongs to user X." Metadata beyond `active` depends on the AS and policy; not all fields are mandatory.

### 8.1. Caches can hold stale state

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>C: Đăng xuất
    C->>AS: POST /oauth2/revoke
    AS->>AS: Ghi token đã thu hồi
    AS-->>C: HTTP 200
    C->>C: Xóa bản sao token và phiên
    Note over RS: Có thể vẫn cache active=true
    RS->>AS: Introspection khi cache hết hạn/bị vô hiệu
    AS-->>RS: active=false
    RS->>RS: Từ chối token
```

If the RS caches `active=true` for two minutes, a token revoked at 10:00 can still be accepted by the RS on requests using that cache until around 10:02. **This is a delayed revocation window**, which must be treated as part of security requirements rather than a harmless performance detail.

**Example formula for choosing cache duration when the AS provides a valid `exp`:**

```text
positive_cache_ttl = max(0, min(policy_max_ttl, exp - now))
```

The formula is only an upper bound for caching `active=true`, not counting event lag or clock synchronization issues. If policy demands reflecting revocation within at most 10 seconds, do not cache for 60 seconds and promise 10-second revocation just because the AS updated `revoked_at`. The system may need a shorter TTL and/or reliable invalidation.

### 8.2. Proactive cache invalidation

Internal events can be emitted after the AS commits revocation so RSs delete corresponding cache entries. This is a **supplementary mechanism**, needing handling for:

- Duplicate event delivery: cache deletion must be idempotent.
- Delayed/dropped events or offline RS: need retries/outbox/durable delivery per SLA and a fallback capping TTL.
- Event arriving before an older introspection writes `active=true` back: need version/epoch, generation, or anti-race strategy so stale data does not reappear.
- Multi-node/multi-region distributed caches: define invalidation scope and measure convergence time.
- Token cache key: use a securely designed digest/identifier, avoiding publishing raw bearer tokens onto a message bus or into logs.

**Never use invalidation as the sole proof of revocation:** state at the AS must be the authoritative source, while RSs have TTL/recheck loops to recover if an event is missed.

### 8.3. Introspection failures are not invalid tokens

Three scenarios to distinguish at the RS:

| AS response | Interpretation | Appropriate behavior |
|---|---|---|
| `active=true` and sufficient metadata | AS confirms active state at verification time. | Proceed to check issuer/audience/scope/lifetime and resource permissions. |
| `active=false` | Token is not accepted per AS evaluation. | Reject the token, typically `401` with appropriate Bearer challenge. |
| Timeout, TLS error, `5xx`, RS auth failure at AS | **Unverifiable** due to infrastructure/config error. | Fail closed; use policy-valid unexpired cache **if permitted**, otherwise return an appropriate service error (e.g., `503`). |

Never convert timeouts into `active=true` to boost availability. Nor should timeouts be logged as "token revoked": doing so hides AS outages and corrupts telemetry.

## 9. How does token deletion differ between opaque and JWT?

With **opaque reference tokens**, the AS can revoke or delete the state record so new introspection calls evaluate it as inactive. With **JWT access tokens verified offline by the RS**, deleting a record at the AS **does not change the signature and `exp` of an already-issued JWT**.

| Requirement | Opaque + introspection | Locally verified JWT |
|---|---|---|
| Revoke a live token | AS updates state; new introspection can return `active=false`. | Needs denylist, online state check, version/epoch, or waiting for JWT expiration per policy. |
| Delete token at Client | Only deletes Client's copy. | Also only deletes Client's copy. |
| Delete record from AS | Can prevent reference tokens from introspecting as active if design relies on the token store. | Usually **not** enough to make RSs reject unexpired signed JWTs. |
| Cache impact | Cached introspection results can delay revocation. | Caching JWKS serves signature checks; token state changes need separate mechanisms for early revocation. |
| Fault tolerance | RS depends on introspection or valid cache. | Can verify offline with known keys, but hard to enforce instant revocation without extra state. |

A JWT with a `jti` claim only supplies a token identifier when properly issued; `jti` **does not automatically become a denylist**. The RS must be configured to check a trusted source containing revoked tokens, and that source's update/caching policies must meet requirements.

If a system migrates between opaque ↔ JWT, maintain ways to reject revoked tokens on **both verification branches** while old tokens remain unexpired. Never treat changing the issuance format as "wiping out" already-issued tokens.

## 10. Does deleting an access token delete the refresh token?

One cannot answer "always yes" or "always no": the relationship between access tokens, refresh tokens, and authorization grants depends on **AS policy and capabilities**.

For example, a user has an active refresh token:

1. Client deletes the current access token.
2. Refresh token still exists at the Client or has been leaked.
3. Client/holder of the refresh token can request a new access token if the AS still accepts the refresh token.
4. RS receives a valid new access token again.

Therefore, for "logout" or "session revocation" workflows, it is usually necessary to determine **whether the refresh token or entire grant must also be revoked**, in addition to revoking the access token.

### Common revocation scopes

- **Single access token:** invalidates that specific token.
- **Single refresh token:** stops further use of that refresh token; the AS may handle related access tokens per policy.
- **Single session / authorization grant:** invalidates tokens/grants associated with one authorization grant.
- **All sessions of a user:** a broader administrative operation, only performed when the AS supports tracking and revoking the right scope; protect admin endpoints strictly.
- **Entire Client:** when a client is locked or credentials leak, block new issuance and handle issued tokens/grants per incident policy.

**Refresh token rotation** adds another consideration: the AS issues a new refresh token and renders the old one unusable per policy. Detecting reuse of an old token may trigger revoking the entire token family to limit damage from stolen tokens. Policies must be defined and tested in practice; do not assume every AS has token families or reuse detection.

## 11. Periodic deletion of expired token records

With server-stateful reference tokens, the data store can grow quickly. A **cleanup job** is needed to remove records that are no longer needed.

### 11.1. Safe data cleanup sequence

1. Explicitly define conditions for expired or revoked records that have passed the **retention period** per policy.
2. Do not delete records before grant/refresh token links and anti-replay mechanisms still needing them have been handled.
3. Delete in small batches, limiting database load, running idempotently.
4. Record metrics on deleted record counts and job errors; **never log raw tokens**.
5. Handle replication, backups, event logs, and data retention separately; never claim data vanished from all copies the instant a row in the primary database was deleted.

**Illustrative** SQL example for a hypothetical schema:

```sql
DELETE FROM oauth_access_tokens
WHERE expires_at < :cleanup_cutoff
  AND eligible_for_physical_deletion = TRUE;
```

`:cleanup_cutoff` must be computed from expiration, retention requirements, and approved safety conditions. This SQL is **not** a recommendation to physically delete all expired records immediately in production. For large tables, use paging/batching, proper indexes, and avoid long-running transactions.

### 11.2. Lifecycle of audit logs and backups

When a token is revoked, it may be necessary to prove "who requested it, via which Client, when, succeeded or failed" for operations. Audits should store **minimal metadata**, never raw tokens or secrets. Audit retention periods may differ from token store retention.

Backups/replicas may still hold data per backup cycles. Establish retention and deletion policies following the backup lifecycle, while ensuring **restoring a backup does not reactivate revoked tokens**. On restore, the AS must restore revocation/denylist state and check consistency before serving tokens.

## 12. Designing a token deletion API for applications

In business APIs with a "Sign out" button, the backend may provide an endpoint such as `POST /session/logout`. This is an **application API**, not a mandatory standard OAuth endpoint.

A reasonable design:

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Client
    participant B as Backend/BFF
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>C: Chọn Đăng xuất
    C->>B: POST /session/logout
    B->>AS: POST /oauth2/revoke (token/grant phù hợp)
    AS->>AS: Vô hiệu hóa token theo chính sách
    AS-->>B: Kết quả revocation
    B->>B: Hủy session và xóa token lưu cục bộ
    B-->>C: Phản hồi xóa session cookie
    C->>C: Xóa trạng thái phiên ở UI
    Note over RS: Cache có thể trễ đến TTL/invalidation
    RS->>AS: Introspection sau khi cache được cập nhật
    AS-->>RS: active=false
```

Revocation and session destruction steps may require appropriate error-handling/recovery mechanisms; do not assume a single transaction across Client, BFF, and AS. If the UI displays "signed out", clearly define whether it means **the Client no longer has an active session** or **all tokens/devices have been revoked**, and only claim what has been evidenced.

### 12.1. Where should raw tokens be passed?

- The Client can send revocation requests directly to the AS if configured and permitted; with a BFF, the backend can keep tokens server-side and call the AS without the browser needing to read the token.
- Never place tokens in URL query parameters, analytics events, or logging systems.
- Use TLS and appropriate authentication/authorization mechanisms for the revocation endpoint; never build a "delete any token" endpoint needing only the token string without client authentication policy.

### 12.2. Preventing abuse of logout/revocation endpoints

Revocation impacts user experience and can be abused to cause disruption. Require authentication/authorization, verify the scope of revocable tokens, apply rate limiting, and protect against CSRF if the endpoint uses browser cookies/sessions. Avoid responses that leak whether a token exists or which user it belongs to.

## 13. Distributed consistency scenarios to account for

### 13.1. Request in flight right at revocation time

At 10:00:00, the RS verified the token as valid and is processing a transaction. At 10:00:01, the AS revokes the token. Does the transaction at the RS stop automatically?

**Not by default.** Revocation affects subsequent verification decisions; it does not automatically abort an already-authorized request. For long-running sensitive operations, the system may need to re-check permissions near **commit** time or use other business transaction controls.

### 13.2. Deleted, then an old introspection response writes back to cache

An RS received `active=true` from introspection before revocation, yet the response arrives after the invalidation event. If the RS caches this data without anti-race mechanisms, the token may keep getting accepted. Solutions can include version/epoch, cache generation checks, or keeping cache TTL short; the choice depends on the system.

### 13.3. Re-issuing tokens after deleting a grant

If only one access token is deleted while leaving the Client with a valid refresh token/grant, the system can keep issuing new access tokens. To end long-term access, revoke the proper **grant/refresh token/client session** and prevent an in-flight refresh flow from issuing an unwanted token.

### 13.4. Multiple regions and network partitions

Each region may have its own cache or token store replica. If the AS writes a revocation in one region while a replica lags in syncing, introspection to another region may still return stale results. Define the source of truth, consistency level, and read/state-propagation strategy matching revocation commitments. This is a **distributed systems design** problem, not solved merely by renaming a state to `DELETED`.

## 14. Choosing TTL policies and fault tolerance

Suppose a product commits that revoked tokens will no longer be accepted by RSs after at most **30 seconds** from when the AS confirms revocation. When using introspection caching, cache TTL, sync lag, and in-flight requests all affect measuring this commitment.

A simple modeling approach:

```text
revocation_visibility_delay
    ≈ max(remaining_positive_cache_ttl, propagation_delay)
      + processing_and_clock_uncertainty
```

The formula is only for **latency budgeting**; it is not a mathematical guarantee for every topology, especially with races or dropped events. System-level testing is required.

Examples:

| Scenario | Setup | Conclusion |
|---|---|---|
| Cache max 5 seconds, AS/RS sync healthy | Revocation detected after latest cache miss | Grounded basis to meet 30-second goal, though outages/races must still be tested. |
| 2-minute cache, no invalidation | AS revokes immediately, yet RS still has `active=true` | **Fails** 30-second goal. |
| 2-minute cache, with invalidation events | Normally can be fast | Must account for dropped events and 2-minute fallback TTL. |
| 15-minute offline JWT, no denylist | AS writes revoke, yet RS only checks signature and lifetime | Fails 30-second goal. |

**When the AS is unavailable:** if the RS lacks a policy-valid unexpired cache entry, the RS must **fail closed** for protected resources. Returning a temporary service error (e.g., `503`) may be more appropriate than producing a misleading `401 invalid_token` from a timeout. Retries must be bounded to avoid overloading the AS further.

## 15. Status rules and HTTP codes

Three groups of codes typically need to be understood:

| Code/condition | When to use | Notes |
|---|---|---|
| **`200` at revocation endpoint** | AS processed the revocation request successfully, even if the token does not exist per RFC 7009. | Does not prove the token was revoked across all RSs instantaneously. |
| **`401 Unauthorized` at RS** | Missing access token or token rejected after verification; usually has an appropriate Bearer challenge. | Do not expose sensitive internal reasons. |
| **`403 Forbidden` at RS** | Valid token, but lacks scope/business permissions. | E.g., missing `tasks:write` to edit a task. |
| **`503 Service Unavailable` at RS** | Temporarily unable to verify due to AS/introspection error and no valid cache. | Does not mean the token was deleted or revoked. |

Example Bearer response when a token has been revoked and is no longer valid:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

Messages to the Client should be clear enough for the Client to re-request a token or prompt login, while avoiding leaking token existence, user info, or internal revocation policies.

## 16. How to test token deletion actions

Simply seeing a "Signed out" screen is not enough. Verify **verification results at the RS** and convergence time.

| Test | Key steps | Expected result |
|---|---|---|
| Local Client deletion | Client deletes access token while AS has not revoked; introspect a copy retained in the test. | Proves the difference between deleting a copy and revocation; do not treat copy as invalidated. |
| Valid revocation | Issue test token, call revoke, introspect token after revocation. | AS returns `active=false` on a fresh check per policy. |
| Repeated revocation | Send the same revoke request multiple times. | Idempotent behavior, no leakage of token existence. |
| Unknown token revocation | Submit a non-existent token value. | Per RFC 7009, usually still `200`. |
| Client not permitted to revoke another's token | Submit token of another client/grant. | AS enforces proper authorization; leaks no metadata. |
| Old token cached `active=true` | Call API before/after revoke during cache window. | Lag from revoke to rejection stays within committed SLO. |
| Dropped invalidation event | Simulate RS missing the event. | TTL limits risk; eventual recheck does not accept indefinitely. |
| Introspection failure | Timeout/`5xx`/TLS loss for uncached token. | Fail closed, never let request pass. |
| Refresh after logout | Client tries using associated refresh token after grant revocation. | Does not issue new token if logout policy requires cancelling grant/refresh. |
| Introspection–revoke race | Stale introspection response returns after invalidate event. | Does not retain `active=true` beyond policy window. |
| Multi-device | Log out one device, then "log out all devices". | Revocation scope matches advertised functionality. |
| Cleanup | Run job on expired tokens, retained records, and backups/replicas. | Cleans up only eligible targets; never restores revoked tokens to active. |

Specifically test **wrong audience/scope** during revocation flows: a token with `active=true` yet `aud` meant for another API must still be rejected, and a token lacking `tasks:write` must still be denied task edits. This test confirms deletion/revocation flows do not accidentally loosen authorization.

## 17. Operational observability and failure signals

Useful metrics:

- Revocation counts by token type/Client, success rate, client auth failures, and service errors.
- Latency from when the AS confirms revocation to when RSs reject a test token, reported at p50/p95/p99.
- Introspection `active=true`/`active=false` rates, timeouts, 5xx, cache hit/miss, and actual TTLs.
- Invalidation events sent/received/retried, sync lag, count of stale cache entries remaining.
- Count of refresh tokens reused after revocation/rotation, per anti-leakage policy.
- Age and count of expired token records, cleanup progress, and related restore/backup errors.

Logs should record **request ID, timestamp, action type, Client ID per policy, normalized outcome**; avoid raw tokens, refresh tokens, Authorization headers, client secrets, and sensitive claims. If internal correlation IDs are needed, use a keyed hash/identifier with controlled access scope, never exporting tokens casually to third-party observability systems.

A logout request may traverse multiple services. Ensure tracing distinguishes: Client session cleared, AS marked revoked, RS cache invalidated or not, and any pending delivery errors. Never collapse all these states into an ill-defined "delete successful" flag.

## 18. Complete design example: deleting opaque tokens in a task app

**Illustrative context:**

- AS: `https://auth.example.com`.
- RS: `https://tasks-api.example.com`.
- Client: `tasks-web`.
- Access token: opaque bearer token string, scope `tasks:read tasks:write`, audience `https://tasks-api.example.com`.
- RS uses introspection and caches `active=true` for up to 10 seconds.
- Product policy: logout on current device stops the Client from using that session; access/refresh tokens of the session are revoked, and the RS must detect it within a separately committed time.

**When the user selects "Sign out":**

1. Client stops sending requests using the token and calls backend logout over an authenticated channel.
2. Backend requests the AS to revoke **the current session's refresh token/grant** and associated access tokens per supported policy, with appropriate credentials/authorization.
3. AS updates revocation state in the token store; if invalidation events exist, publishes the event post-commit via a reliable mechanism.
4. Backend invalidates the server-side session, deletes local tokens, and returns an expired cookie to the browser.
5. RS stops accepting the token once cache expires or is invalidated and fresh introspection returns `active=false`.
6. System records revocation lag, alerts if exceeding target; if revocation fails, maintain explicit state to retry/investigate rather than claiming full revocation.

**Two cases not to overlook:**

- If the user only deletes cookies without revoking the refresh token, the Client or a holder of a valid refresh token copy can request a new access token.
- If the AS revoked the token yet the RS caches `active=true` for 10 seconds, there is still a **maximum designed lag window**, not counting delivery errors or in-flight requests. Never claim "token deletion takes effect instantaneously" without a mechanism that truly satisfies it.

## 19. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Deleting the token in localStorage is enough." | Only deletes one copy; tokens elsewhere can still be used if valid. |
| "Calling logout means all tokens are revoked." | Depends on logout design, session/grant scope, and AS policy. |
| "Deleting the DB record is always better than marking revoked." | Immediate deletion can lose audits, grant links, or anti-replay info needed for retention. |
| "Once an opaque token is revoked, every RS knows right away." | Introspection caching and replication can introduce lag. |
| "A JWT deleted at the AS will automatically be rejected when the RS checks its signature." | If the RS only verifies JWTs offline, extra revocation state/denylist or waiting for expiration is needed. |
| "`HTTP 200` on revoke proves the token existed." | RFC 7009 intentionally avoids distinguishing whether the token existed in normal success responses. |
| "`active=false` proves the token was deleted by the user." | The AS may return false for expired, unknown, or non-disclosable token state. |
| "When AS times out, treat the token as valid because it worked earlier." | Only use policy-valid unexpired cache; cache misses must fail closed. |
| "Deleting the access token means no new ones can be issued." | If the refresh token/grant remains valid, the Client can still request new tokens. |
| "Physical DB deletion means data disappeared from all copies." | Replicas, backups, and audits have separate lifecycles/retention; safe sync and restore processes are needed. |

## 20. Self-check questions

**1.** A user deletes the access token in their browser, yet an attacker holds an unexpired copy of the bearer token. Does the API automatically reject that copy?  
**Answer:** No. Token validity must be revoked at the AS/verification source, paired with a mechanism for the RS to receive the state fast enough.

**2.** After a successful revoke command, the RS caches `active=true` for another minute. Is a 10-second revocation commitment realistic?  
**Answer:** No, if lacking reliable invalidation or another mechanism ensuring the 10-second bound under failures. A one-minute TTL creates a window accepting the old token.

**3.** The RS calls introspection and receives a timeout. Can it infer `active=false` because the token was deleted?  
**Answer:** No. A timeout is **unverifiable**, different from an `active=false` response from the AS. Apply fail closed and appropriate service error handling.

**4.** Logout deleted the access token, yet the refresh token is still accepted by the AS. What can happen?  
**Answer:** A new access token can be issued via the refresh flow. Identify and revoke the refresh token/grant per the required logout scope.

**5.** Why might it be necessary to keep a tombstone after a token is revoked?  
**Answer:** To record rejection status, handle duplicates, synchronize, or audit for the required duration; only physically clean up afterward per policy.

**6.** An unexpired signed JWT access token is still verified offline by the RS. Does the AS deleting the session record in its DB automatically invalidate the JWT?  
**Answer:** Not necessarily. The RS needs to check a denylist/session/supplementary state or wait for expiration, per system requirements.

## 21. Reference Standards

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Client, AS, RS roles, access tokens, and refresh tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): how to send bearer access tokens, error conditions, and token protection.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, introspection endpoint, and state data.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint, parameters, and response characteristics.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth 2.0 security practices, refresh tokens, and limiting token exposure risks.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): verifying JWT access tokens when comparing with opaque tokens.

**Point to remember:** In the opaque token lifecycle, **deleting a copy**, **revoking validity**, **invalidating cache**, and **cleaning up stored records** are distinct responsibilities. A secure design must explicitly state the scope of revoked tokens/grants, how the RS detects `active=false`, cache lag bounds, and how introspection failures are handled, while always checking **scope, audience, lifetime, and business permissions** before granting access.
