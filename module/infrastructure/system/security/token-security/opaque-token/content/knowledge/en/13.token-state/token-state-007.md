# State Transitions

> **Chapter:** Token state  
> **Lesson:** State Transitions  
> **Scope:** OAuth 2.0 with opaque access tokens, Authorization Server (AS), Resource Server (RS), RFC 7662, and revocation mechanisms per RFC 7009.  
> **Goal:** Understand logical token states, events that change validity, how to store and handle state transitions safely, and consistency boundaries between AS, caches, and RS.

## 1. What does "token state changes" mean?

An **opaque access token** is usually a random secret string that a client presents to an RS, for example:

```http
GET /orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer <opaque-access-token>
```

The token can keep **the exact same string** from issuance until expiration, while **the decision of whether it is accepted** changes over time. The AS can store a reference record, grant state, expiration time, revocation timestamp, or policy rules. The RS queries the AS via **Token Introspection** and receives appropriate information to decide access.

Example:

```text
09:00  AS cấp token T: còn hiệu lực tới 09:30.
09:03  RS introspect T -> active=true; request có thể được cho phép.
09:12  Quản trị viên thu hồi T ở AS.
09:13  RS introspect lại T -> active=false; request bị từ chối.
09:30  T đã qua hạn sử dụng, ngay cả khi không bị thu hồi trước đó.
```

The string `T` is not altered into a different string when revoked. **What changes are the states, facts, and policies that components use to verify T.**

Distinguish:

- **Stored state:** internal data such as `revoked_at`, `expires_at`, `grant_status`, `client_disabled_at`.
- **Computed effective state:** whether the AS considers the token currently usable, considering both time and constraints.
- **RS-observed state:** the introspection result or cache copy the RS currently holds; it may lag behind the latest state at the AS.

These three concepts can differ for a short time, especially when caches, replicas, or in-flight requests exist.

## 2. Logical states to model

There is no mandatory state enum for every OAuth 2.0 implementation. A model easy to learn and test is:

| Logical state | Meaning | Should RS accept? |
| --- | --- | --- |
| **Nonexistent** | Token has not been issued or not successfully persisted by AS | No |
| **Issued, not yet valid (pending)** | Token exists but `nbf` is still in the future or activation condition not yet met | No |
| **Active** | Token is considered active by AS at check time | *May only* be accepted if audience, scope, and business permissions also match |
| **Revoked** | Decision made to invalidate token early | No |
| **Expired** | Clock has reached or passed `exp` | No |
| **Purged from store** | Old record deleted per retention policy | No; must never be restored by receiving the same token again |

This is a **logical model**; the AS does not have to store `status: ACTIVE` or run a job moving records to `EXPIRED`. It can compute `active` from timestamps and state flags on every introspection. `expired` and `revoked` can also both hold in a historical sense: a token revoked at 09:12 still expires at 09:30.

A simple diagram:

```mermaid
stateDiagram-v2
    [*] --> Issued: Cấp và ghi token thành công
    Issued --> Pending: nbf ở tương lai
    Issued --> Active: Có hiệu lực ngay
    Pending --> Active: Đạt nbf và vẫn đủ điều kiện
    Pending --> Revoked: Thu hồi trước kích hoạt
    Pending --> Expired: Đã tới exp
    Active --> Revoked: Thu hồi hợp lệ
    Active --> Expired: Đã tới exp
    Revoked --> Purged: Hết hạn lưu giữ
    Expired --> Purged: Hết hạn lưu giữ
    Purged --> [*]
```

The diagram only shows common paths. In practice, a token can become invalid because a **grant**, **client**, or account policy changed without the token record itself ever being updated directly.

**Key security invariant:** a revoked token must never become active again just because a cache is cleared, an application restarts, or a request is resent. If new access must be granted, the AS must issue a new token under a valid grant; never "unlock" the old bearer token by default.

## 3. Which events can change token validity?

A token can change state due to **time**, **active actions**, or **dependency changes**.

| Event | What changes | Typical impact |
| --- | --- | --- |
| Access token issued | New token/handle record created | Token can become active immediately or stay pending until `nbf` |
| `not_before` (`nbf`) reached | Current time advances, DB write not required | Pending can become active if other conditions remain valid |
| `expiration` (`exp`) reached | Current time advances | Token must no longer be accepted |
| Client requests revocation | Token or grant marked revoked by AS per policy | Corresponding token is inactive on fresh verification |
| Logout | May affect session, grant, refresh token, and/or access token | Scope depends on design; deleting cookies **does not automatically revoke** all access tokens |
| Refresh token revoked or illegally reused | Refresh family/grant changes | Blocks issuing new access tokens, may invalidate related access tokens per policy |
| Client locked | Client or grant state changes | Client's tokens may become inactive if introspection checks client status |
| Account/tenant locked | Principal or policy state changes | May render token inactive or be denied by RS at business layer |
| Scope/permission reduced | Grant/policy/ACL changes | Token may be revoked, metadata restricted, or object permission denied by RS |
| Old record deleted | Storage cleanup | Old token can no longer be looked up; must not be treated as new and valid |

**Do not guess logout or cascading revocation behavior.** OAuth 2.0 has separate protocols for authorization, introspection, and revocation; the relationship between AS login sessions, refresh families, and issued access tokens depends on AS policy.

## 4. State transitions vs. validity time boundaries

There are two very different kinds of changes.

**Type A – Clock-driven changes.** If the AS stores `nbf=10:05` and `exp=10:30`, going from 10:04:59 to 10:05:00 does not necessarily run `UPDATE access_tokens`. A time comparison on the next introspection suffices to change the outcome.

**Type B – Business-command-driven changes.** A token revocation command may trigger a transaction writing `revoked_at`, incrementing `version`, recording audits, and emitting cache-invalidation events. The write itself does not make every RS know the result instantaneously.

```text
Đánh giá logic:
  token tồn tại
  AND chưa bị thu hồi
  AND grant/client còn được phép theo chính sách AS
  AND (nbf vắng mặt OR now >= nbf)
  AND now < exp
  AND các điều kiện AS bổ sung thỏa mãn
```

This formula is a **reference implementation model**, not a mandatory RFC 7662 requirement for every token type. The final decision at the RS must also consider issuer, audience, scope, sender binding, and resource ACLs.

### Time boundary milestones

If both `nbf` and `exp` are present, the check without leeway is:

```text
nbf <= now < exp
```

That is, **right at `nbf`** the token can begin being used, whereas **right at `exp`** the token is no longer valid. Under RFC 7662, `nbf`, `exp`, and `iat` are timestamps in **Unix seconds** when returned; do not mix with `Date.now()` in milliseconds.

If policy allows a small clock-skew leeway, it must explicitly state how it widens the accepted window. For strict activation boundaries, do not arbitrarily let tokens work early.

## 5. How is a token state record designed?

An AS can use the following logical schema for an opaque reference access token:

| Attribute | Example | Role |
| --- | --- | --- |
| `token_id` | `tok-913` | Internal identifier, not the bearer secret |
| `lookup_key` | HMAC of raw token | Secret lookup without storing raw token |
| `client_id` | `storefront-web` | OAuth client issued the token |
| `subject_id` | `customer-42` or null | Subject if grant involves a user |
| `grant_id` | `grant-610` | Link to grant to check when applicable |
| `scope` | `orders:read` | Permissions granted by AS |
| `audiences` | Orders API | RSes permitted to accept the token |
| `issued_at` | 09:00 UTC | Issuance timestamp |
| `not_before` | 09:05 UTC or null | Activation start if present |
| `expires_at` | 09:30 UTC | Expiration end |
| `revoked_at` | null or 09:12 UTC | Active revocation timestamp |
| `revocation_reason` | `user_logout`, `admin_action` | For internal audit; do not freely disclose to RS/client |
| `version` | 2 | Detects concurrent updates or versioned invalidation |

Do not use sequential `token_id` values as predictable access tokens. Bearer tokens should be generated with a **CSPRNG** of sufficient entropy and transported securely over TLS. HMAC lookup reduces the impact of database exposure, though the HMAC key and metadata still need protection; backups do too.

When using a multi-region token store, choose the **source of truth** and define consistency levels for issuance/revocation commands. Never assume all replicas immediately see a new record.

## 6. Issuance is the first state transition

Safe workflow when issuing an opaque access token:

1. Authenticate client/grant per supported OAuth mechanism and check scope/audience policy.
2. Select TTL, `nbf` timestamp if needed, and sender constraints.
3. Generate random handle with CSPRNG, compute lookup key.
4. **Persist token state successfully before returning the secret** to the client.
5. Only after commit, return `access_token`, `token_type`, `expires_in`, and appropriate token endpoint response metadata.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant DB as Token State Store
    C->>AS: POST /token, grant hợp lệ
    AS->>AS: Kiểm grant, scope, audience, TTL
    AS->>AS: Sinh secret handle và lookup key
    AS->>DB: INSERT token record (unique lookup key)
    alt Ghi thành công
        DB-->>AS: Commit
        AS-->>C: opaque access token
    else Ghi lỗi hoặc unique conflict
        DB-->>AS: Không commit
        AS->>AS: Thử handle mới khi collision, hoặc trả lỗi
        AS-->>C: Không phát hành secret chưa được lưu
    end
```

If the AS returns the token to the client **before** the state write transaction completes, the client can receive a token that the RS can never introspect. Conversely, if state commits yet the response to the client is lost, an **unreached token** may exist; the system needs expiration cleanup, idempotency, or an appropriate retry strategy per token endpoint/grant.

Do not use naive retries to issue two tokens from an already-consumed authorization code: the token endpoint must enforce single-use rules on the code and grant consistency.

## 7. Token revocation is a one-way state transition

*Revocation* prevents a token from being accepted before `exp`. Under [RFC 7009](https://www.rfc-editor.org/rfc/rfc7009.html), an authorized client can call the revocation endpoint:

```http
POST /oauth/revoke HTTP/1.1
Host: auth.example.com
Authorization: Basic <oauth-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-token>&token_type_hint=access_token
```

The AS validates and authorizes the client per configuration, identifies the related token/grant, and marks revocation appropriately. **Nonexistent or already-revoked tokens are no reason to allow a valid caller to probe state via differing errors**; RFC 7009 has success response semantics that do not reveal whether a token was originally valid.

### Why must revocation be idempotent?

A client may send the same request twice due to timeout or retry. After the first call revokes the token, the second call must not make the token **active again** or create a new grant.

```text
Trước thu hồi:
  revoked_at = null

Yêu cầu thứ nhất:
  revoked_at = 09:12:04

Yêu cầu thứ hai:
  revoked_at vẫn = 09:12:04 (không hồi sinh, không cấp token mới)
```

A `revoked_at` record helps maintain immutability; it can include `version` for cache invalidation and auditing. There is no need to return `revocation_reason`, user ID, or internal timestamps in public responses.

### Revocation scope

| Scope | Target | Point to clarify |
| --- | --- | --- |
| **One access token** | Blocks the specific specified token handle | Do other tokens in the grant remain active? |
| **Refresh token** | Prevents client from continuing to exchange for access tokens | Are already-issued access tokens invalidated per policy? |
| **Refresh token family** | Blocks the entire rotation chain of a client/device | How is reuse of an old refresh token detected/resolved? |
| **Authorization grant** | Withdraws client's token-issuance authorization for resource owner | Are linked access tokens evaluated inactive by AS? |
| **One session or device** | Targeted-scope logout | Is mapping from session to grants/tokens complete? |
| **All user sessions** | Handle account compromise or log out all devices | Are service tokens not representing an end user excluded? |

How revoking a refresh token affects access tokens depends on AS policy and token type. Never assume "deleting a login cookie" or "deleting a refresh token" automatically revokes **all** access tokens.

## 8. Grant, client, and account state changes

Not every validity change requires directly running `UPDATE` on every token.

Example of disabling an application:

```text
Token T:
  client_id = storefront-web
  revoked_at = null
  exp = 09:30

Client storefront-web:
  disabled_at = 09:12

Nếu policy introspection kiểm client.disabled_at:
  từ 09:12, T có thể được đánh giá inactive
  dù token.revoked_at vẫn là null.
```

Similarly:

- Revoking a **grant** can render multiple related access tokens inactive.
- Locking an **account** can invalidate a user's tokens per policy; with `client_credentials`, an end user cannot be assumed by default.
- Changing **tenant membership/ACL** can cause the RS to deny a resource even while the AS returns `active: true`; that is a **business permission** change, not necessarily a token state change.
- Changing **future granted scopes** must not arbitrarily elevate privileges of old tokens. Expanding scope requires an appropriate authorization decision and typically issuing a new token.

A validity-computation model can check token state **and** grant/client state on each introspection. If infrastructure fails to read a mandatory state, it cannot assume it is "good"; it must treat it as a verification error and **fail closed**.

## 9. How does RFC 7662 reflect state transitions?

When the RS receives an opaque token, it sends the token to the AS to introspect using dedicated credentials and a trusted endpoint:

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

While the token is active, the AS may return:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "customer-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "iat": 1893492000,
  "exp": 1893495600
}
```

After the token is revoked, expired, or has not yet reached activation conditions, the AS normally returns:

```json
{"active": false}
```

**HTTP 200 from introspection is not synonymous with `active: true`.** HTTP 200 only means the introspection request was processed. According to RFC 7662, the `active` field is required, while metadata like `client_id`, `sub`, `aud`, `exp` are optional per standard. If the RS needs a field to enforce permissions, the AS and RS must have a contract specifying that field is provided; missing required fields means the RS does not allow by default.

For inactive tokens, the AS should not disclose detailed metadata or revocation reasons; the token may not exist or the caller may not be permitted to know its state. Thus, the RS **cannot infer** from `active: false` whether the token was revoked or merely has not reached `nbf`.

### RS must check more than state

`active: true` does not automatically allow reading every order. The RS must still verify:

1. Trusted issuer, matching the RS's audience.
2. Scope appropriate for endpoint; `exp`, `nbf`, and sender binding if any.
3. Principal and permission on the **specific object** (owner/tenant/ACL).
4. Any additional system-specified policy, such as client status if the AS does not manage it at the introspection layer.

Denial outcomes also differ: inactive tokens usually result in `401 invalid_token`; valid tokens lacking scope usually get `403 insufficient_scope`; lacking object permission may return `403` or `404` per hiding policy; inability to verify due to AS error is usually `503`.

## 10. State transition transactions must be atomic

Events can occur **concurrently**: two revocation requests, simultaneous refresh token rotation, token about to expire, or one process issuing while an admin locks the client. Without atomic handling, the system can write inconsistent state or accidentally resurrect credentials.

### Example one-way SQL update

The SQL pseudocode below assumes the caller has been **authenticated and authorized** to revoke tokens; in production, transactions, tenant isolation, and model-appropriate authorization checks are needed:

```sql
-- Ví dụ: đánh dấu thu hồi chỉ nếu chưa bị thu hồi.
UPDATE access_tokens
SET revoked_at = :now_utc,
    version = version + 1
WHERE token_id = :token_id
  AND revoked_at IS NULL;
```

The second request will update 0 rows; that may mean already revoked, nonexistent token, or unknown to the caller. **Do not reflect the updated row count directly in public revocation responses** to avoid token probing. Revocation authorization must be performed upfront and within the appropriate transaction scope.

If the data store supports compare-and-swap or optimistic locking:

```sql
UPDATE access_tokens
SET revoked_at = :now_utc,
    version = version + 1
WHERE token_id = :token_id
  AND version = :expected_version
  AND revoked_at IS NULL;
```

When 0 rows update, the system can re-read and distinguish internal conflicts for bounded retries or confirm the token is already revoked. Never run an `UPDATE ... revoked_at = NULL` to "restore" an old token on conflict.

### Race between token issuance and grant lock

Scenario:

```text
T1  Token endpoint kiểm grant còn active.
T2  Quản trị viên thu hồi grant.
T3  Token endpoint ghi token mới dựa trên kết quả kiểm cũ.
```

If the flow only checks the grant once before writing, a new token can appear after the revocation command. Countermeasures can include **transactional check/lock**, grant versions, compare-and-swap, or having every introspection check current grant status. Establish a **linearization point** for the revocation decision and ensure no issuance path proceeds past that point without re-checking policy.

There is no single synchronization mechanism fitting every database; the invariant to achieve is that **a revoked grant cannot continue issuing a usable access token** within committed consistency bounds.

## 11. Example state decision pseudocode at the AS

The following example assumes the AS uses opaque reference tokens, HMAC lookup, and a grant store. This code illustrates the **logical flow**, omitting HTTP endpoints, TLS, credentials, secret managers, audits, or full OAuth conditions.

```javascript
async function introspectOpaqueToken(rawToken, authenticatedRs) {
  // Caller introspection đã được xác thực và phân quyền.
  const lookupKey = hmacTokenLookup(rawToken);
  const token = await tokenStore.findByLookupKey(lookupKey);

  if (!token) return { active: false };

  const now = Math.floor(Date.now() / 1000);

  // Timestamp là integer Unix seconds trong dữ liệu nội bộ.
  if (
    token.revokedAt != null ||
    now >= token.expiresAt ||
    (token.notBefore != null && now < token.notBefore)
  ) {
    return { active: false };
  }

  // Phải lấy trạng thái grant đủ mới theo chính sách thu hồi.
  const grant = await grantStore.findById(token.grantId);
  if (!grant || grant.revokedAt != null) {
    return { active: false };
  }

  const client = await clientStore.findById(token.clientId);
  if (!client || client.disabledAt != null) {
    return { active: false };
  }

  if (!mayDiscloseTokenToRs(authenticatedRs, token)) {
    return { active: false };
  }

  return {
    active: true,
    client_id: token.clientId,
    sub: token.subjectId ?? undefined,
    scope: token.scopes.join(" "),
    aud: token.audiences,
    iss: "https://auth.example.com",
    iat: token.issuedAt,
    nbf: token.notBefore ?? undefined,
    exp: token.expiresAt
  };
}
```

**Crucial condition:** if `tokenStore`, `grantStore`, or `clientStore` times out, fails to connect, or returns untrusted data, never arbitrarily return `active: true`. Infrastructure failures should be distinguished from verified `active: false`. `active: false` does not disclose detailed revocation history to callers.

The pseudocode assumes scope/audience were approved by the AS at issuance. It does not permit the RS to skip audience/scope/exp checks or business permissions for the request.

## 12. Through which layers does a revocation command reach the RS?

A database update **does not guarantee** every RS immediately rejects the token. Multiple copies may exist:

```mermaid
sequenceDiagram
    autonumber
    participant A as Admin/Client hợp lệ
    participant AS as Authorization Server
    participant S as Token State Store
    participant E as Event/Cache invalidation
    participant R as Resource Server
    participant X as RS Introspection Cache

    A->>AS: Thu hồi token T
    AS->>S: Ghi revoked_at / commit
    S-->>AS: Đã ghi thành công
    AS->>E: Phát sự kiện invalidation nếu có
    AS-->>A: Kết quả thu hồi
    E-->>X: Xóa cache T (có thể đến trễ)
    R->>X: Tra trạng thái T
    alt Cache đã bị xóa/hết TTL
        R->>AS: POST /introspect
        AS->>S: Tra cứu trạng thái mới
        S-->>AS: revoked
        AS-->>R: active=false
    else Cache active=true vẫn còn hiệu lực
        X-->>R: Metadata cũ
        Note over R: Có thể chấp nhận theo chính sách cache
    end
```

Without invalidation or if the event is delayed, the RS may continue using the cached `active: true` copy. At that moment **AS state has changed** while **RS decision has not**. This is the trade-off between rapid revocation and introspection cost.

### Two timestamps to measure

- **AS revocation commit time:** the token/grant has been persisted as revoked in the source of truth.
- **Time all relevant RSes stop accepting:** the actual result at the API edge after caches, replication, and in-flight requests.

A "revoke within 5 seconds" target must specify from which milestone to which milestone it measures. Measuring only `UPDATE` query latency does not represent when the token actually loses access at every RS.

## 13. Caching causes observed state to lag

There are at least four places where stale state can reside:

| Layer | Potentially stale data | Must control |
| --- | --- | --- |
| **Token/grant store replica** | `revoked_at` or grant version | Replication lag, read consistency on introspection path |
| **AS internal cache** | Token metadata/validity | TTL, invalidation, and version |
| **RS/Gateway introspection cache** | `active: true` result | TTL not exceeding `exp`, revocation policy |
| **Business ACL cache** | Owner, role, tenant membership | Resource permission freshness policy independent of token |

Example:

```text
10:00:00  RS hỏi AS: T active=true, exp=10:30.
10:00:05  AS commit revoked_at cho T.
10:00:10  RS cache cũ vẫn còn TTL 30 giây:
          T có thể tiếp tục được chấp nhận.
10:00:30  RS cache hết hạn, hỏi AS mới:
          active=false, request bị từ chối.
```

A reference TTL when `exp` is present:

```text
remaining = exp - now - safety_margin
cache_ttl = max(0, min(configured_max_ttl, remaining))
```

The RS **must still check `exp` on cache hits**. Token caches can contain `sub`, scope, and audience so they must be protected; never log raw tokens or use raw tokens as metric labels. Cache lookup keys can use HMAC(token) and appropriate issuer/RS context.

**Negative caching also has trade-offs.** If a token is pending before `nbf` and the AS returns `active: false`, an RS caching inactive too long can reject the token after activation time arrives. Do not cache `active: false` for long by default in all cases; the AS usually does not disclose the inactive reason so the RS cannot know exactly when the token will become active.

## 14. Multi-region consistency and race scenarios

Distributed systems can encounter:

**Case A – Stale AS replica.** One AS replica already knows the token is revoked while another replica still reads active state. Two RSes querying two nearby replicas may receive different results. If the revocation SLA is strict, appropriate read consistency/routing or reliable invalidation is needed; merely adding replicas cannot be assumed safe.

**Case B – Concurrent introspection and revocation.**

```text
T1: RS introspect -> active=true
T2: AS nhận và commit revocation
T3: RS bắt đầu thực thi request nghiệp vụ
```

The RS may have made a decision from pre-revocation facts. The system must define whether **in-flight** requests are allowed to finish or re-checked at sensitive actions. There is no promise of "absolute instant revocation" merely by using opaque tokens.

**Case C – Parallel refresh rotation.** Two requests using the same old refresh token can race to issue new tokens. The AS needs atomic transactions or compare-and-swap on the refresh family; replaying an already-used token can trigger family revocation policy. Never allow two valid refresh branches just because two servers ran concurrently.

**Case D – Clock skew.** One replica considers `exp` reached while another does not; or `nbf` not yet reached. Time synchronization is a vital operational requirement. Leeway, if used, must be small, well-targeted, and not break strict timing requirements.

**Case E – Lost invalidation event.** RS cache holds `active: true` until TTL expires. Thus cache invalidation via message broker should be treated as **latency reduction**, while finite TTL guards against missed events.

## 15. Changing state is not the same as changing scope

A common mistake is using a single `active` state to represent every aspect of access control.

Example:

```text
Token T:
  active = true
  scope = orders:read
  aud = Orders API

Thao tác 1: GET /orders/123
  -> cần orders:read và quyền chủ đơn

Thao tác 2: POST /orders
  -> cần orders:write, token không có

Thao tác 3: GET /payments/123
  -> token sai audience
```

At the same moment, T **may be active** yet only some requests are allowed. When permissions are reduced, the system can choose:

- Revoke the token/grant and require requesting a new token with the narrowed permission scope.
- Evaluate business permission policies at the RS per request, even if the token has not changed.
- If the AS implements dynamic metadata via introspection, ensure scope changes do not create a **silent privilege escalation** mechanism and the RS contract is explicit.

Expanding scope on an already-issued bearer token should not happen simply by editing a database field upon application demand. New permissions need approval through the appropriate authorization workflow.

## 16. Incident handling: when state cannot be determined

The RS may receive the following results from the AS:

| Introspection result | Conclusion | RS action |
| --- | --- | --- |
| HTTP `200`, `{"active": true, ...}` | AS considers token active | Continue checking metadata, scope, audience, and ACL |
| HTTP `200`, `{"active": false}` | AS considers token inactive or state not disclosed | Deny, usually `401 invalid_token` |
| HTTP `401` at introspection endpoint | **RS** credentials are invalid | Fail closed; handle config/infra error, do not assert client token is bad |
| HTTP `5xx`, timeout, TLS error | No trusted decision yet | Fail closed; usually return temporary error to client |
| HTTP `200` but missing `active` or malformed schema | Non-contract response | Do not allow, alert integration error |
| Cache data still within TTL and before `exp` | Stale facts allowed per defined policy | Use only if risk level/endpoints permit |
| Cache past TTL or token past `exp` | Data no longer usable | Do not use to continue granting access |

**Fail closed** means not performing the protected action when required verification evidence is missing. It does not require every error to be `401`. An AS timeout is an **unverifiable** error, distinct from a verified `active: false`; the RS typically returns `503` or an appropriate infrastructure error code.

At the AS, if the token store is unavailable, do not return `active: true` from an ungrounded assumption. At the same time, do not turn every database failure into a silent `active: false` if doing so masks incidents and causes RS/clients to misdiagnose the root cause.

## 17. Auditing state events without leaking credentials

Active state transitions such as issuance, revocation, grant invalidation, or client locking need monitoring for incident traceability.

Example internal audit event:

```json
{
  "event": "access_token_revoked",
  "token_ref": "internal-token-913",
  "grant_ref": "internal-grant-610",
  "reason_code": "user_logout",
  "actor_ref": "authenticated-client-or-admin",
  "state_version": 3,
  "occurred_at": "2030-01-01T09:12:04Z",
  "correlation_id": "req-b7c2"
}
```

`token_ref` here is an **internal identifier, not the bearer token**. Do not log `access_token`, `refresh_token`, session cookies, client secrets, or raw `Authorization` headers. If events must be correlated with introspection requests, use a protected HMAC fingerprint with bounded retention.

Useful metrics:

- Counts of newly issued, pending, statistically active, and revoked tokens (without counting via logging raw tokens).
- Issuance error rate from DB writes, revocation update errors, transaction conflicts.
- Time from revocation request to AS commit.
- Time from revocation commit until the RS **actually** rejects the token (p95/p99 and committed limit).
- Replication lag, cache hit/miss, introspection timeout/`5xx` rate.
- Refresh-token reuse events, invalidated grants, and client policy changes.

Not every logical state needs a physical `token_expired` event: if expiration is derived from timestamps, counting expired tokens can rely on appropriate queries/metrics without running an `UPDATE` job every second.

## 18. Complete example: token state in Orders API

Suppose:

```text
AS:         https://auth.example.com
RS:         https://api.example.com/orders
Client:     storefront-web
Scope:      orders:read
Audience:   https://api.example.com/orders
Issued:     10:00
Not-before: 10:05
Expires:    10:30
```

**Phase 1 – Issued, not yet usable**

At 10:02, the token has been issued, yet `nbf=10:05`. The AS should return `active: false`; the RS denies. The client holding the token string does not mean it has the right to use it before 10:05.

**Phase 2 – Validity window reached**

At 10:06, the AS returns `active: true` if grant/client and other conditions remain valid. The RS verifies `aud` and `scope` match, then verifies `customer-42` has permission to read order `123`.

**Phase 3 – Active revocation**

At 10:12, the user requests logout and the product has a policy revoking related tokens. The AS marks the token/grant inactive. RSes need to observe the new state, though cache lag may exist.

**Phase 4 – Past expiry**

At 10:30, the token has passed `exp` regardless of whether the string still exists on the client machine or the record remains stored for auditing. The RS must deny; do not use an expired active cache.

| Time | Logical state | Expected RS result |
| --- | --- | --- |
| 10:02 | Pending because `nbf` not reached | Deny, usually `401` |
| 10:06 | Active if other conditions hold | May allow properly authorized request |
| 10:11 | Active before revocation | May allow if audience/scope/owner match |
| 10:12 | Revoked at AS | RS must deny upon observing new state |
| 10:12:05 | RS may still hold active cache | Per committed TTL/invalidation; stale-state risk |
| 10:30 | Expired | Deny even if cache or client still holds token |

The lesson of this example is that **time**, **revocation commands**, and **observation freshness** are independent factors. To meet a verifiable security requirement, all three must be described precisely.

## 19. Testing state transitions and invariants

| Test case | What to verify |
| --- | --- |
| Token generation and DB save succeed | Return token only after write succeeds |
| DB insert error, unique conflict | Never return an unlookupable secret or overwrite another token |
| Token before `nbf` | AS does not treat active; RS denies |
| Exact `nbf` | Can transition to active if other conditions valid |
| Exact `exp` | Token expired, disallowed |
| Revoke while token active | New introspection reflects inactive |
| Revoke while token pending | Does not transition to active when `nbf` arrives |
| Repeated revocation | Result does not resurrect token, does not disclose token existence |
| Revoke during issuance/refresh | Transaction or version prevents revoked grant from issuing access again |
| Revoke grant while `token.revoked_at` still null | AS does not skip grant check if policy requires |
| RS holding positive cache | Measure latency from revocation to actual denial |
| RS caches inactive before `nbf` | Not blocked past negative-cache TTL once token can be active |
| AS replica reads stale state | Detect/bound replication lag per SLA |
| Active token lacking scope | `403 insufficient_scope` or equivalent API policy |
| Active token with wrong audience | Deny even if grant/client valid |
| Right scope but wrong tenant | RS denies business permission |
| Introspection timeout, HTTP `401`, or malformed schema | Do not fail open; distinguish from `active: false` |
| Purged token resent by client | Do not treat active or reuse old handle |

For time boundary and concurrent transition problems, use **mock clocks**, transaction/concurrency tests, and controlled replica/cache manipulation in test environments. Do not rely solely on testing one successful request and one `401` request.

## 20. Pre-production design checklist

### State and policy

- [ ] Clearly define whether `pending`, `active`, `revoked`, `expired` are logical or stored values.
- [ ] Distinguish `active` introspection from endpoint and resource usage permissions.
- [ ] Specify relationships among access tokens, grants, refresh families, AS sessions, clients, and subjects.
- [ ] Know which events revoke **one token**, **one grant**, **one device**, or **all sessions**.
- [ ] No transition path turns revoked/expired into active via request replay or restart.
- [ ] Do not escalate old token privileges by arbitrarily editing scopes.

### Transactions and consistency

- [ ] Issue tokens only after state commit.
- [ ] Revocation updates are atomic, idempotent, and concurrency-controlled.
- [ ] Rules exist to resolve issuance/refresh/revocation races.
- [ ] Consistency and replica lag requirements during introspection are explicitly set.
- [ ] Cache TTL and RS revocation propagation time are calculated; invalidation mechanisms exist when needed.
- [ ] Never reuse caches past TTL or past `exp`.

### Security and operations

- [ ] Generate tokens with CSPRNG; store lookup hash/HMAC when appropriate and protect secrets.
- [ ] Introspection requires RS authentication/authorization, uses TLS, and minimal responses.
- [ ] AS returns `active: false` for inactive tokens without leaking reasons; backend failures never become `active: true`.
- [ ] RS independently checks issuer, audience, scope, expiry, binding, and business permissions.
- [ ] State auditing uses internal IDs; never log raw bearer tokens.
- [ ] Measure revocation propagation, cache lag, transaction errors, and fail-closed behavior.

## 21. Knowledge self-check

**Question 1.** A token was issued by the AS at 09:00 with `nbf=09:05`. At 09:03 the client holds the token string; is it active yet?

**Answer:** Not yet per not-before policy. Holding the secret is insufficient; AS/RS must check validity time.

**Question 2.** A token is revoked at 09:12, yet the bearer string in the client does not change. Why can the RS reject it?

**Answer:** The AS changes validity state/conditions; fresh introspection reflects `active: false`. Caches/replicas must be accounted for.

**Question 3.** Must there be a job updating a `status=EXPIRED` column at exact `exp`?

**Answer:** Not required. The AS can compute expiration directly from timestamps during each introspection.

**Question 4.** A revocation command is resent three times. May the third call reactivate the token?

**Answer:** No. Revocation is a one-way transition by default and must be idempotent.

**Question 5.** The AS just revoked a grant while the token record does not yet have `revoked_at`. Could the RS still receive `active: true`?

**Answer:** Possibly if the AS fails to check grant state or reads stale state. Design must ensure appropriate dependency checks and bound lag per SLA.

**Question 6.** What do introspection HTTP 200 and JSON `{"active": false}` mean?

**Answer:** The introspection call succeeded, and the token is not considered active by the AS; the specific cause must not be inferred.

**Question 7.** Why does a successful `UPDATE revoked_at` at the AS not guarantee every RS denies immediately?

**Answer:** RS/caches/AS replicas may still hold pre-revocation state. TTLs, invalidation, and sufficiently fresh consistency are needed.

**Question 8.** Token is active yet lacks `orders:write` scope when calling `POST /orders`. Must the AS transition the token state to revoked?

**Answer:** Not necessarily. The token can stay active for other operations; the RS denies the request for insufficient scope.

**Question 9.** The AS loses database connectivity and does not know whether the token was revoked. Can it return `active: true` to avoid disruption?

**Answer:** No when mandatory state facts cannot be verified. It must fail closed and handle infrastructure errors properly.

**Question 10.** What impact can revoking a token have on refresh tokens or grants?

**Answer:** It depends on token type and AS policy. Revocation scope must be clearly defined, never assuming all related tokens are automatically blocked immediately.

## 22. References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): roles of client, Authorization Server, Resource Server, grant, access token, and scope.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, metadata, state conditions, introspection permissions, and cache warnings.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): token revocation endpoint and semantics.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): presenting Bearer tokens, `invalid_token`, `insufficient_scope`, and credential protection requirements.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519.html): time definitions `nbf`, `iat`, `exp` when using JWT; helps cross-check time semantics.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): binding tokens to intended resources/audiences.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): modern security recommendations, including refresh token handling and anti-replay.
- [RFC 8705 — Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html) and [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession](https://www.rfc-editor.org/rfc/rfc9449.html): binding access tokens to presenters when needed.

> **Conclusion:** With opaque access tokens, **the token string may stay unchanged while validity changes** due to `nbf`, `exp`, revocation, grant/client, or policy. The AS manages the state source and reflects results via introspection; the RS only allows requests after checking token, audience, scope, and business permissions sufficiently. Safe state transitions require **one-way revocation, atomic updates, race-condition control, bounded-TTL caching, and measured consistency latency**.
