# User-Initiated Revocation

**User-initiated revocation** is when the **resource owner** proactively withdraws permission previously granted to an application, a login session, or a device. For example, a user opens the **Connected Applications** page, selects the `sales-portal` app, and clicks **Disconnect**. From that point on, the system must prevent the app from continuing to use the withdrawn permission, according to the designed **revocation scope** and **enforcement latency**.

With **opaque access tokens**, the bearer token value contains no validity information for the Resource Server (RS) to read and trust on its own. The Authorization Server (AS) stores state, scope, audience, expiration, and grant information; the RS verifies via **OAuth 2.0 Token Introspection (RFC 7662)** or an equivalent trusted mechanism. When the user revokes permission, the AS must change the **validity state** without needing to modify the raw token string. The subsequent introspection result typically becomes `{"active": false}` for tokens no longer permitted for use.

This topic belongs to the **Revocation** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The goal is to design user permission withdrawal to be **properly scoped, authenticated, consistent, auditable**, and not defeated by refresh tokens, token exchange, introspection caches, or lagging replicas.

> **Core principle:** **User-initiated revocation** is a **business and ownership decision**, whereas **RFC 7009 Token Revocation** defines **the protocol for an OAuth client to request the AS to revoke a token**. The two flows can coordinate, but they **are not the same endpoint** and user permissions must not be confused with client permissions.

## 1. What is the user revoking?

In a product, a "Revoke" button can carry multiple meanings. You must clearly determine the **target object, blast radius, and outcome** before implementing:

| Action in the UI | Object to invalidate | Outcome the user expects |
| --- | --- | --- |
| **Log out this device** | Session/refresh-token family on one device, along with related access tokens per policy | Current device stops using that session |
| **Log out all devices** | All sessions/token families belonging to the account within the defined scope | No old login sessions remain active |
| **Disconnect app X** | Authorization grant/consent between the user and OAuth client X, and tokens derived from the grant | X no longer has permission to continue accessing the withdrawn data |
| **Withdraw a sensitive permission** | Consented scope/permission, and tokens holding that permission | App stops performing the withdrawn operation |
| **Revoke a specific access token** | Only token T1 or additionally related tokens per policy | T1 is no longer recognized by the AS |
| **Lock account due to suspected intrusion** | User policy, sessions, refresh, access tokens, and new token issuance flows per scope | Block access until security handling is complete |

Do not place a **"Disconnect"** button and only clear browser cookies. Client cookies and OAuth grants at the AS are different objects. If the refresh token remains valid, the application can request a new access token right after the user thought they withdrew permission.

**The revocation scope must be clearly presented in the UX**: one device, one OAuth client, one authorization grant, a set of scopes, or all sessions. For sensitive functions, display the **app name, current permissions, related device/session, and consequences**; do not rely on vague options like "delete token" that users struggle to understand.

## 2. Distinguishing user revocation, RFC 7009, logout, and expiration

| Concept | Who initiates? | Main behavior | Not synonymous with |
| --- | --- | --- | --- |
| **User-initiated consent/grant revocation** | Authenticated user via UI or authorized policy flow | AS withdraws grant permission, handles related tokens | Merely deleting tokens in the browser |
| **Token Revocation (RFC 7009)** | **OAuth client** sends token to protected revocation endpoint | AS invalidates token per policy and may affect related grants/tokens | A standard endpoint for users to list and delete all grants |
| **Logout** | User/client | Ends session at client or IdP depending on protocol | Automatically revoking all OAuth access/refresh tokens |
| **Expiration** | Time condition enforced by AS | Token expires when TTL ends | Proactively withdrawing permission immediately on user request |
| **Suspension** | Internal AS/RS policy | Temporarily locks token acceptance | Permanent revocation that cannot be resumed |
| **AS-initiated token invalidation** | AS/security system | Proactively invalidates tokens when risk arises | Proof that the user themselves clicked revoke |

**RFC 7009** specifies that the AS **MUST support revoking refresh tokens** and **SHOULD support revoking access tokens**. It does not mandate a universal user interface, does not require a "Disconnect" button to make direct HTTP calls with raw tokens from the browser, and does not by default decide the **cascade scope** for every system.

For products with a **Manage authorized apps** page, an **internal grant management API** can be used to handle user decisions. This API needs to authenticate the user themselves, check grant ownership, protect against CSRF, and execute durable state changes. The AS then applies constraints to the access/refresh tokens belonging to the corresponding grant.

## 3. Entities that must be distinguished before designing revocation

An OAuth flow can create multiple coexisting objects:

| Entity | Illustrative ID | Role |
| --- | --- | --- |
| **Resource owner** | `user-123` | Subject who granted or has authority to withdraw authorization |
| **OAuth client** | `sales-portal` | Application granted permission |
| **Authorization grant/consent** | `grant-907` | Authorization relationship between user, client, and consented scope |
| **Login/session** | `session-42` | User session at client/AS, not always identical to grant |
| **Refresh-token family** | `family-18` | Chain of refresh tokens rotated per grant or session |
| **Opaque access token** | `T1`, `T2` | Bearer credential used at RS, bound to scope/audience/exp |
| **Resource Server** | `orders-api` | API enforcing token verification and data permissions |

For example, the same grant `grant-907` may have **T1** about to expire, **T2** just issued via refresh, and **R2** as the current refresh token. If the user only revokes **T1**, **R2 can still be used to request T3** if the policy does not revoke the grant/family. If the goal is "disconnect app", that is usually **not enough**.

Conversely, if the user only wants to **log out device A** while devices A and B use separate grants/sessions, you should not automatically delete B as well if the UI does not state so clearly.

## 4. Flow when a user disconnects an application

Suppose the user granted `sales-portal` the `orders.read` permission at `orders-api`. A controlled flow:

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant UI as Trang quản lý quyền
    participant BE as Backend quản trị
    participant AS as Authorization Server
    participant DB as Grant/Token Store
    participant RS as Resource Server
    U->>UI: Chọn sales-portal → Ngắt kết nối
    UI->>BE: POST /me/authorizations/grant-907/revoke
    BE->>BE: Xác thực user, CSRF, kiểm tra ownership, policy
    BE->>AS: Yêu cầu quản trị thu hồi grant-907 qua kênh tin cậy
    AS->>DB: Transaction: revoke grant + chặn refresh + ghi outbox
    DB-->>AS: Commit thành công, state_version tăng
    AS-->>BE: Revocation committed + audit/correlation ID
    BE-->>UI: Xác nhận quyền đã bị rút tại AS
    Note over AS,RS: Invalidation/TTL cache ảnh hưởng độ trễ thực thi
    U->>UI: Xem trạng thái đã ngắt kết nối
    RS->>AS: Introspect token cũ sau khi cache hết hạn
    AS-->>RS: active=false
    RS-->>RS: Từ chối truy cập token cũ
```

**This is a product-designed administrative flow**, **not the standard RFC 7009 request format**. The end-user UI does not need to hold raw access tokens or refresh tokens of all connected applications. The backend sends a **grant ID with verified ownership** to a trusted management service.

If the management service is a component inside the AS, a separate network call is not needed. Regardless of architecture, **do not announce "successfully revoked" when the state transaction has not committed**. If the AS records the state committed while invalidation events are still propagating, the UI can say "Permission withdrawn at the authorization system; enforcement on in-flight requests may be delayed per cache policy", instead of promising **all APIs stopped immediately** without proof.

## 5. Before revoking: authenticate and verify user authorization

Revocation APIs carry security privileges: an attacker must not be allowed to log someone else out or strip their permissions by guessing `grant_id`.

Required control layers:

1. **Authenticate the user** with a trusted session/credential; do not trust `user_id` in the JSON body.
2. **Ownership authorization**: `grant.subject_id` must belong to the authenticated user (or delegated/admin permissions evaluated separately).
3. **CSRF protection** for endpoints using browser cookies/sessions; use POST with state-changing semantics, anti-CSRF tokens, or suitable anti-CSRF mechanisms; `SameSite` cookies are only an additional layer.
4. **No state changes via GET**: link previews, crawlers, or prefetching must not cause the user to accidentally revoke.
5. **Step-up authentication** for high-risk operations, e.g., "log out all devices" or changing critical security permissions, per threat model.
6. **Prevent IDOR/BOLA**: a client must not view/modify another subject's grants merely by changing an ID in the URL.
7. **Rate limiting and auditing** for anomalous requests, including repeated invalid grant IDs or bulk operations.
8. **Do not expose raw bearer tokens** via web pages, URLs, HTML, analytics, or management API responses.

A critical vulnerability is:

```http
POST /me/authorizations/grant-OTHER/revoke HTTP/1.1
Host: auth.example.test
Cookie: session=<session-cua-user-A>
Content-Type: application/json

{"user_id": "user-B", "revoke": true}
```

If the backend simply trusts `user_id` in the body, user A can revoke B's grant. The right way is to derive the user from the **authenticated session**, look up the grant, and verify permission against the DB/policy before executing the operation.

## 6. Data model for accurate revocation scoping

An AS can maintain three logical datasets: **grants**, **refresh families**, and **access token records**.

```text
oauth_grants
  grant_id, subject_id, client_id, approved_scopes, audiences,
  status, created_at, revoked_at, state_version

refresh_families
  family_id, grant_id, session_id, status, last_rotation, revoked_at

opaque_access_tokens
  token_lookup_key, grant_id, family_id, client_id, subject_id,
  aud, scopes, issued_at, expires_at, revoked_at, state_version
```

There is no need to store raw tokens in plaintext just to look up tokens by grant: the AS can use lookup fingerprints/HMACs and index by `grant_id`/`family_id`. These relationships and indexes are managed **AS-side**. The RS must not know the physical token storage layout.

**A validity state model:**

```text
effective_active(token) =
    token_record_found
    AND now < token.expires_at
    AND token.revoked_at IS NULL
    AND grant.status == "active"
    AND family/session policy still allows use
    AND client/subject/resource policies still allow use
```

This is a conceptual expression, not all conditions of RFC 7662. If a token was issued but `grant.status=revoked`, the AS must determine the token is **no longer active** per policy; checking only `token.revoked_at IS NULL` while ignoring the grant would render the "Disconnect" feature ineffective.

A grant **may** be designed for just one scope/resource, or contain multiple scopes and audiences. If the user only withdraws `orders.write` while keeping `orders.read`, the AS must decide how to **replace the grant or issue a new narrowed-scope token**; do not let old access tokens keep holding `orders.write` without consistent online controls.

## 7. Designing grant revocation transactionally and idempotently

Suppose an internal API receives `grant_id`. A safe way to manage it is to **lock the grant record during the update**, and have all **refresh/issuance** flows check the same state source.

```sql
-- Mã minh họa, không chạy nguyên văn ngoài giao dịch đã bảo vệ.
BEGIN;

-- grant_id phải được tìm theo subject của user ĐÃ XÁC THỰC.
SELECT grant_id, status, state_version
FROM oauth_grants
WHERE grant_id = :grant_id
  AND subject_id = :authenticated_subject_id
FOR UPDATE;

-- Nếu không tìm thấy: từ chối hoặc phản hồi không tiết lộ ownership
-- theo policy. Nếu đã revoked: thao tác có thể idempotent.
UPDATE oauth_grants
SET status = 'revoked',
    revoked_at = COALESCE(revoked_at, CURRENT_TIMESTAMP),
    state_version = state_version + 1
WHERE grant_id = :grant_id
  AND subject_id = :authenticated_subject_id
  AND status = 'active';

-- Trong cùng transaction: cập nhật các trạng thái family phù hợp
-- hoặc bảo đảm mọi refresh đều kiểm grant hiện tại trước khi phát token.
UPDATE refresh_families
SET status = 'revoked',
    revoked_at = COALESCE(revoked_at, CURRENT_TIMESTAMP)
WHERE grant_id = :grant_id
  AND status = 'active';

-- Chỉ chạy INSERT khi UPDATE oauth_grants thực sự đổi active -> revoked.
-- Đảm bảo event_id idempotent theo request; không phát lại cho retry đã revoked.
-- Ghi outbox/audit event bền vững trong cùng transaction;
-- worker khác chuyển thông báo invalidation sau commit.
INSERT INTO auth_outbox (event_id, grant_id, event_type, created_at)
VALUES (:event_id, :grant_id, 'authorization.grant_revoked', CURRENT_TIMESTAMP);

COMMIT;
```

**This is illustrative SQL for a transaction**, not a production endpoint. The AS must check **rows affected**, distinguish grants not belonging to the user/nonexistent, generate a stable `event_id` across retries, avoid emitting duplicate events after already revoked, and have rollback/recovery plans. If the token store and refresh family reside across multiple shards, the transaction above **cannot by itself guarantee cross-database atomicity**; you need a recoverable state machine, a sufficiently consistent grant gate, or an evaluated distributed transaction mechanism.

**Idempotent** does not mean bypassing authorization. Repeating a valid request for an already revoked grant should not restore the grant, issue extra tokens, or trigger erratic cascades. However, a request from another user must still be rejected, even if the grant is already revoked.

### Preventing race conditions with refresh

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant AS as Authorization Server
    participant DB as Grant/Refresh Store
    participant C as OAuth client
    U->>AS: Thu hồi grant G
    C->>AS: Refresh R1 gần cùng thời điểm
    AS->>DB: Lock/CAS G trước khi quyết định refresh
    alt Revoke commit trước
        DB-->>AS: G.status=revoked
        AS-->>C: Từ chối refresh; không cấp T2
    else Refresh commit trước
        AS-->>C: Có thể T2 vừa được cấp
        AS->>DB: Revoke G ngay sau đó
        Note over DB: G revoked làm T2 inactive khi kiểm tra đủ mới
    end
    AS-->>U: Xác nhận sau commit
```

If refresh and revoke run concurrently on different nodes, you **must not** rely solely on an unversioned `grant.status=active` cache. The design must guarantee clear ordering so no new token is considered valid **after** the grant has been revoked at the authoritative commit point.

## 8. RFC 7009: client performs token revocation over HTTPS

This is a **different** flow from the user self-management grant API. When an OAuth client **holds a token issued to it**, the client can call the AS's revocation endpoint:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-hop-le-cua-oauth-client>
Content-Type: application/x-www-form-urlencoded

token=opq_demo_R1&token_type_hint=refresh_token
```

The values are illustrative only. The **request body** is `application/x-www-form-urlencoded`; `token` is required, `token_type_hint` is optional with hints like `access_token` or `refresh_token`. The client authentication method can be `client_secret_basic` or another mechanism appropriate to client type and AS policy.

**Important rules from RFC 7009:**

1. The client must connect over **HTTPS** to a trusted revocation endpoint.
2. The AS checks the confidential client's credentials and verifies the token belongs to the requesting client; **never let client A arbitrarily revoke B's token**.
3. `token_type_hint` only helps find the token faster; a wrong hint **does not by itself prove the token does not exist**.
4. When the token has been successfully revoked **or** the token is invalid/no longer exists, the AS returns **HTTP 200** per the spec; the client cannot distinguish existence/nonexistence from this response.
5. If a **refresh** token is revoked and the AS supports access token revocation, the AS **SHOULD** also invalidate access tokens based on the same grant. When revoking an **access token**, the AS **MAY** revoke related refresh tokens depending on policy.
6. If the AS returns **503**, the client must assume the token **may still be valid** and retry after a reasonable interval; `Retry-After` may be provided.

Typical success response:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
```

**Do not infer** that `200 OK` from the revocation endpoint means every RS has cleared its cache and rejects the token in the very same millisecond. RFC 7009 notes **propagation delay** between the AS and other components. The client must not continue using the token after receiving a successful revocation response.

### 8.1. Why shouldn't users directly call RFC 7009 to "disconnect" another app?

The AS's permission management page typically **does not have** raw refresh tokens for every app in a manner suitable to pass to the browser. Nor is the user the **OAuth client owning that token**. Forcing the user UI to send third-party `client_secret`s or raw tokens to call `/revoke` can expose credentials and break trust boundaries.

Solution: UI authenticates resource owner → backend verifies ownership → **AS revokes grant/consent via a controlled administrative function** → introspection and token endpoints enforce the new state.

## 9. Cascade scope: access tokens, refresh tokens, and grants

A revocation decision must clearly define affected tokens:

| User intends | If only T1 is revoked | Design should consider |
| --- | --- | --- |
| **Stop session A from being used** | R1 can request T2 | Block A's refresh family and family's access tokens per policy |
| **Disconnect app X completely** | X may hold R1/R2 and multiple access tokens | Revoke X's grant/consent, block refresh/reissuance, and invalidate tokens by grant |
| **Withdraw `orders.write` scope** | T1 may still carry old scope | Revoke tokens with old permission or use real-time policy; issue narrow token under new grant |
| **Disconnect all apps** | Each app has a separate grant | Identify all grants belonging to user and process each safely, with audit |
| **Lock account due to risk** | Other clients may still hold tokens | Apply user policy at AS, block grants/refresh/issuance per scope, and check RS permissions |

**There is no universal OAuth rule that revoking one access token must always revoke all refresh tokens or all clients of a user.** RFC 7009 permits different cascade policies; UX design must match reality.

### Grant revocation is a strong protection

If every **introspection** and **refresh** references trusted grant state, flipping `grant.status=revoked` can invalidate an entire set of tokens without having to immediately update millions of access-token records. This is an **architectural decision**, not a standard RFC 7009 field.

However, you must ensure:

- The AS does not return `active: true` from an internal cache when the grant is already revoked.
- Refresh/token exchange does not issue new tokens from a revoked grant.
- RSs receive changes via introspection/cache invalidation within the revocation SLO.
- Issuers, regions, replicas, and token families share the same way of determining grant validity.

If there are tokens issued under **another valid grant** for the same user/client, do not automatically invalidate those tokens unless UX/policy declares a broader scope.

## 10. Introspection after user revocation

An RS receives a request with opaque token T1 and queries the AS via **RFC 7662**:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rs-da-dang-ky>
Content-Type: application/x-www-form-urlencoded

token=opq_demo_T1&token_type_hint=access_token
```

The AS must authenticate and authorize the **introspection caller**, look up the token from a trusted store, and check `expires_at`, `revoked_at`, and appropriate **grant/user/client state**. For T1 belonging to a grant revoked by the user:

```json
{
  "active": false
}
```

Per RFC 7662, returning `active: false` is appropriate for tokens no longer active, nonexistent, or tokens the RS is not permitted to learn about. **Do not additionally return reasons like "user just revoked" or unnecessary sensitive content** to the caller.

When the token is still active, an AS might return:

```json
{
  "active": true,
  "client_id": "sales-portal",
  "sub": "user-123",
  "scope": "orders.read",
  "aud": "orders-api",
  "exp": 1999999999
}
```

`scope`, `aud`, `exp`, etc. are **optional metadata per RFC 7662**, but the RS must have sufficient evidence per contract to verify audience, scope, and resource permissions. `active: true` **is not** permission to access every API and every record.

### Infrastructure errors are not revoked tokens

If the AS times out or the grant DB is unreachable, the RS **has not received a reliable verification decision**. Do not return a fake `active: false` instead of reporting a dependency error; and certainly never infer `active: true` to preserve availability. When there is no **unexpired, approved** verification cache, the RS denies access and may return `503 Service Unavailable`.

## 11. Introspection cache and revocation latency

The biggest difference between **state at the AS** and **state the RS is using** is **caching**:

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant AS as Authorization Server
    participant RS as Resource Server
    participant C as OAuth client
    C->>RS: Bearer T1
    RS->>AS: Introspect T1
    AS-->>RS: active=true, aud, scope, exp
    Note over RS: Cache active=true theo TTL đã phê duyệt
    U->>AS: Thu hồi grant G của ứng dụng C
    AS->>AS: G.status=revoked, commit
    C->>RS: Bearer T1 lần nữa
    Note over RS: Có thể còn cache active cũ
    RS-->>C: Quyết định theo cache còn TTL và quyền dữ liệu
    Note over RS: Cache hết TTL hoặc được invalidate
    C->>RS: Bearer T1
    RS->>AS: Introspect lại
    AS-->>RS: active=false
    RS-->>C: 401 invalid_token
```

Example with a **10-second TTL for illustration only**:

| Milestone | AS | RS may observe |
| --- | --- | --- |
| 10:00:00 | Grant still active | RS introspects T1, caches `active: true` until 10:00:10 |
| 10:00:04 | User revokes grant; AS commits | RS may not yet have received invalidation |
| 10:00:07 | AS already treats T1 as inactive | RS may still hold old cache per policy |
| 10:00:10 onward | Grant remains revoked | RS TTL expires or receives invalidation, must reject T1 |

**Do not promise instant revocation merely because the management API returned success.** Have a specific **revocation SLO**, e.g., "token is no longer accepted past limit X after revoke commit"; X must be determined from business requirements and threat model, **not arbitrarily defaulted to 10 seconds**.

Observation latency can include:

- RS positive introspection cache (`active: true`).
- **Grant** state cache at the AS.
- Replication lag between primary/replica of token/grant store.
- Delayed, lost, or undelivered invalidation events.
- Clock skew and multiple regions.

A **push invalidation** or **grant revocation epoch/version** mechanism can reduce lag. However, if events are lost, the RS needs TTL-based fallback/online checks; do not rely on a one-shot event without replay/reconciliation.

### When the user revokes an app across multiple devices

All RSs sharing the audience of affected tokens must enforce the same SLO. If RS A already rejects T1 while RS B keeps using a stale cache beyond the committed deadline, that is a system-wide revocation enforcement failure, not the user having "half-revoked" per the UX contract.

## 12. Grant and token state in multi-node/sharded systems

Suppose the access-token store is partitioned by HMAC fingerprint while the grant store is partitioned by `grant_id`. When the user revokes G, token T1 may live on shard A and T2 on shard B.

**How to evaluate validity:** the AS routes the token to its token record, retrieves `grant_id`, and then **checks the latest sufficiently trusted grant state** before returning `active: true`. This avoids concurrently updating every token record, though it adds a lookup/latency step.

If the system denormalizes `grant_status` into the token store to reduce reads, there must be mechanisms to:

1. Emit a **versioned** `grant.revoked` event after commit.
2. Prevent stale replica state from overwriting a newer revoke event.
3. Have watermarks/replay and idempotent handling when messages arrive duplicated/out of order.
4. Check validity on the authoritative source when replicas/outboxes fail to meet the SLO.
5. Prevent refresh/token exchange from running off a grant where that node only sees a stale `active`.

**Availability must not be traded for fail-open**: if the AS loses contact with the shard managing grants, it must not return `active: true` solely based on a previously active token record. If a policy exception for unexpired cache is applied, it must be strictly bounded and latency tightly measured.

## 13. User revokes permission, but the client still holds a refresh token?

This is a mandatory test: **user clicks "Disconnect", client immediately attempts to refresh afterward**.

If the AS only revokes **access token T1**:

```text
User revokes T1
  → T1 inactive
  → refresh token R1 vẫn active
  → client refresh R1
  → AS có thể phát hành T2
  → client tiếp tục truy cập bằng T2
```

If the user's intent is to **withdraw the authorization grant**, the proper design must block:

- **Refresh** from R1/R2 and every token family within the grant's scope.
- **Token exchange** based on a revoked source/delegation token, if the AS supports RFC 8693.
- **Re-issuance using the old grant/consent** without a new authorization decision.
- **Introspection** of old access tokens belonging to the grant.

When the user later **reconnects the app**, the AS must execute **a new authorization grant or new authorization flow per policy**, not "resume" revoked bearer tokens. Do not build a path to restore old access tokens if the user changes their mind.

## 14. User interface and accurate status messaging

A safe UX needs to be both **understandable** and **honest**:

| Moment | Can display | Should not display |
| --- | --- | --- |
| Before user confirms | "Disconnect sales-portal; the app will need to be authorized again to access data." | "Log out all devices" if only revoking one grant |
| While sending request | Indeterminate status; disable duplicate submit and provide correlation ID | "Revoked" before receiving commit confirmation |
| After AS commit | "Withdrew access permission for sales-portal." May note enforcement delay per policy | "All requests stopped immediately" without verifying RS/cache |
| When AS errors/unavailable | "Revocation not confirmed; please try again or check status." | "Successfully revoked" merely because frontend cleared data |
| When user wants to reconnect | Start a new authorization flow per policy | Automatically reactivate old tokens/refresh tokens |

**Never require users to supply raw access tokens, refresh tokens, or client secrets** to perform actions on the permission management page. Users should only see the app name, verified icon, understandable scopes, grant time, and related devices at the necessary data level.

An OAuth app may need to **handle in-flight requests** at revoke time. If a money transfer or sensitive data write is midway, appropriate **business/transactional controls** must exist; revoking a token does not automatically "roll back" already committed operations.

## 15. HTTP statuses: revocation endpoint vs RS API

| Location | Scenario | Response/meaning |
| --- | --- | --- |
| **RFC 7009 revocation endpoint** | Valid client revokes token or sends invalid token | **HTTP 200**, avoids exposing differences |
| **RFC 7009 revocation endpoint** | Client authentication fails or request rejected | Appropriate OAuth error, not 200 success |
| **RFC 7009 revocation endpoint** | Token of a type AS does not support revoking | May return `unsupported_token_type` |
| **RFC 7009 revocation endpoint** | AS unavailable | **HTTP 503**; client assumes token may still exist and retries reasonably |
| **User management API** | User unauthenticated | `401` per UI/API auth mechanism |
| **User management API** | User does not own grant | `403` or `404` per anti-enumeration policy |
| **User management API** | User's grant already revoked | Appropriate idempotent response; do not reactivate |
| **RS protected resource** | AS introspection returns `active: false` | Usually `401 invalid_token` |
| **RS protected resource** | Token active but missing scope | `403 insufficient_scope` |
| **RS protected resource** | AS introspection timeout and no valid cache | Do not authorize; possibly `503` |

Example RS rejecting T1 after user revocation:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Do not publish `revocation_reason=user_disconnected_sales_portal` or detailed account state in public errors. Internal reasons are logged in controlled audits, not in error bodies exposed to every caller.

## 16. Auditing: proving who revoked what, and when

A user-initiated revocation action needs **structured evidence**, without logging raw tokens:

```json
{
  "schema_version": 1,
  "event_id": "evt_demo_021",
  "event_type": "authorization.grant_revoked",
  "timestamp": "2026-12-05T09:30:00Z",
  "actor_type": "resource_owner",
  "actor_ref": "user-ref-123",
  "client_id": "sales-portal",
  "grant_ref": "grant-ref-907",
  "scope_of_revocation": "entire_grant",
  "reason_code": "user_disconnected_app",
  "state_version": 9,
  "correlation_id": "req_demo_022",
  "outcome": "committed"
}
```

There is no `access_token`, `refresh_token`, `Authorization` header, or client secret in the event above. IDs like `actor_ref`/`grant_ref` should be internal/pseudonymous identifiers, access-controlled and stored per retention policy.

Operations should measure:

- `user_grant_revocations_total` by action type and controlled client category.
- `grant_revocation_commit_duration_seconds`, error rates, and retries.
- Number of **refreshes rejected after revoke**, detecting clients still retrying continuously.
- `introspection_active_false_total` and **RS acceptance after revoke** within controlled investigation events.
- **Revoke commit → last time old token accepted by RS** latency against SLO.
- Outbox/invalidation delivery lag, retries, dead-letter queues, replica lag, and cache TTL violations.

**Do not attach raw tokens, grant IDs, emails, or subject IDs to metric labels**. Metrics use labels with controlled cardinality; audits carry identifiers for investigation, but read access must be restricted.

## 17. Common security risks in user self-revocation

| Design flaw | Consequence | Mitigation |
| --- | --- | --- |
| Only clearing localStorage/cookies on client | AS still permits tokens/refresh, other clients keep accessing | Revoke grants/credentials at the AS |
| Only revoking access token T1 | Refresh token R1 can issue T2 | Revoke grant or token family per scope |
| Using GET `/revoke?token=...` | Token leaks via URL/logs; GET prone to prefetch/CSRF | POST, protected body, keep raw tokens out of URLs |
| User portal calls RFC 7009 directly for another client | Confuses client/user identity and exposes secrets | AS-owned grant management API, check ownership |
| Trusting self-declared `grant_id` and `user_id` in body | User A can revoke user B's permissions | Derive identity from session, check permission via DB |
| No CSRF protection | User's browser can be forced to revoke unintentionally | Anti-CSRF, POST, and proper session/cookie policy |
| API returns success before commit | UI falsely confirms, grant remains active | Commit durably before returning success |
| Refresh and revoke unsynchronized | New token issued after revoke decision | Transaction/CAS/grant lock, version/epoch |
| RS active cache unbounded | Revoked tokens retain access past SLO | TTL, invalidation, and latency measurement |
| Replicas/regions store stale state | Introspection may return active after revoke | Read consistency and revocation replay |
| Accidentally revoking entire user when only one device intended | Causes unintended loss of access | Clear revocation scope, versioning, and confirmation UX |
| "Reconnecting" by reviving revoked tokens | Previously leaked bearer token can be reused | New authorization, new tokens |
| Logging raw tokens when debugging revoke errors | Credentials continue leaking despite security action | Redaction and log access control |

**A revoked token should not be "undone" by clearing the `revoked_at` flag**. If the user wants to grant permission again, the application must go through a new authorization flow and obtain new credentials.

## 18. Real-world scenario: user disconnects an app while multiple tokens circulate

Suppose user `user-123` granted grant G to `sales-portal`:

```text
Grant G
  client=sales-portal
  subject=user-123
  scope=orders.read
  audience=orders-api
  status=active
  |
  +-- Refresh family F: R2 hiện tại
  +-- Access token T1: cấp lúc 10:00, hết hạn 10:15
  +-- Access token T2: cấp lúc 10:03, hết hạn 10:18
```

Hypothetical timeline:

| Time | Event | Expectation |
| --- | --- | --- |
| **10:00** | Client issued T1 + refresh family F | RS accepts only per audience/scope/permissions |
| **10:03** | Client validly refreshes, AS issues T2 | T2 has grant G and separate metadata |
| **10:04** | User opens connected apps page | UI shows G and revocation scope |
| **10:05:00** | User clicks **Disconnect** | Backend authenticates user, CSRF, and ownership |
| **10:05:01** | AS commits `G.status=revoked`, locks family F | T1/T2 no longer valid per new policy, R2 cannot refresh |
| **10:05:03** | Client tries refreshing R2 | AS refuses to issue new token |
| **10:05:04** | Client calls Orders with T2 | RS may still have stale cache within approved TTL |
| **After TTL/invalidation** | RS introspects T2 | AS returns `active: false`, RS returns `401 invalid_token` |
| **10:10** | User chooses to reconnect | Starts new grant, issues new tokens if approved |

For the UI, **revocation succeeded** means authoritative state committed; **enforcement at each RS** must be monitored across cache/replica/invalidation. If business requirements demand near-instant blocking, TTLs and online checks/invalidation channels must be designed to meet the SLO, rather than relying only on displaying a success button.

## 19. Mandatory test suite

| Test | Expected result |
| --- | --- |
| User A disconnects their own grant G | Grant revoked, audit has event, UI confirms after commit |
| User A tries to revoke B's grant by changing ID | Grant B unchanged; no sensitive ownership disclosed |
| Browser request missing CSRF protection | Rejected per policy |
| Browser prefetches fake GET link as revoke | No state-changing GET exists |
| User clicks revoke twice | Idempotent, does not resurrect grant or duplicate unwanted events |
| User selects only device A | A's token family handled; B unaffected outside policy scope |
| User selects entire client X | All grants/token families in X's scope handled, none missed |
| T1 revoked, refresh R1 unintentionally remains valid | Test detects ability to obtain T2 (bug) |
| Concurrent refresh and revoke | No new active token based on grant after revoke commit |
| AS fails before commit | Does not report success and does not assume permission withdrawn |
| AS commits then response is lost | Idempotent retry/status check, does not issue new grant |
| RFC 7009 revoke valid token | AS returns HTTP 200, token invalidated per policy |
| RFC 7009 revoke invalid token | AS returns HTTP 200 in valid client request context |
| RFC 7009 token of another client | Prevents client A invalidating B's token |
| RFC 7009 AS 503 | Client assumes token may still be valid, retries reasonably |
| Introspection T1 belonging to revoked grant | `active: false` when AS has fresh trusted state |
| Unauthenticated introspection caller | AS rejects caller, does not expose token state |
| RS has `active: true` cache prior to revoke | Revocation lag bounded per approved TTL/invalidation |
| Stale replica/grant cache after commit | Does not accept token past SLO, has lag detection |
| Token right audience but missing scope prior to revoke | RS returns `403 insufficient_scope`; not confused with revoke failure |
| AS introspection outage, no valid cache | RS does not fail-open |
| User reconnects after revoke | New grant and tokens; old tokens remain revoked |
| Audits/logs/traces/telemetry | Contains no raw access tokens, refresh tokens, client secrets, or Authorization headers |

Use **dummy tokens in test environments** and run integration tests across AS, token store, RS, gateway, cache, outbox, and UI; a unit test of a `set_revoked` function is not enough to prove the whole system stops granting access.

## 20. User-initiated revocation design checklist

- **Define scope clearly:** token, session, refresh family, one client/grant, one scope, or all grants.
- **Place users in the right trust boundary:** UI authenticates resource owner; API checks ownership, CSRF, rate limit, and step-up when needed.
- **Distinguish RFC 7009 from user-management API**; do not force browsers to carry raw tokens/secrets of other OAuth clients.
- **AS retains grant/token metadata** and has reliable links among user, client, grant, access token, and refresh family.
- **Commit revocation durably** and ensure refresh/token exchange/issuance cannot reuse a revoked grant.
- **Define cascade and idempotency** matching the action the user selected; avoid unexpectedly broad or narrow blocks.
- **Do not restore revoked tokens**; reconnecting requires new authorization/tokens.
- **RS introspects opaque tokens safely**, protects introspection endpoint, checks `active`, audience, scope, and record permissions.
- **Revocation SLO** accounts for RS cache, replica/grant cache, invalidation, and multi-region; do not promise instant when unmet.
- **AS outage must not fail-open**; client/RS distinguish `active: false` from dependency errors.
- **Honest HTTP statuses and UX**: do not report success before commit; RFC 7009 200 for revoked/invalid tokens, 503 does not guarantee revoke succeeded.
- **Audit without leaking secrets**, including actor, grant_ref, scope, commit timestamp, correlation ID, and retention policy.
- **Test races and failures**: concurrent refresh, lost response after commit, slow outbox, stale replica, cache hit, reconnect, IDOR/CSRF.

### Self-check questions

1. Why is deleting `access_token` from localStorage insufficient to "disconnect an app"?
2. Who does RFC 7009 define as calling the revocation endpoint, and how does user-initiated grant revocation differ?
3. With a client holding refresh token R2, what happens if the system only revokes access token T1?
4. Why must `grant.subject_id` be verified against the authenticated session rather than trusting a user ID provided by the request body?
5. In a race between refresh and revoke, what invariant does the AS need to prevent new tokens from reviving off a revoked grant?
6. Why can the revocation endpoint return HTTP 200 even when the token is already invalid?
7. If the RFC 7009 endpoint returns 503, can the client assert the token has been revoked?
8. Which is a more effective way to measure revocation latency: the time `revoked_at` is written, or the last time an RS accepts the token? Why?
9. When a user wants to reconnect a previously disconnected app, should the system restore the old access token?
10. A token is already revoked at the AS, yet an RS still caches `active: true` — what mechanisms are needed to meet the revocation SLO?

**Key takeaway:** **user-initiated revocation** is withdrawing authorization with clear scope and ownership, typically tied to **grants and refresh-token families**, not just an access token sitting in the browser. RFC 7009 helps OAuth **clients** revoke tokens; permission management systems need an additional authenticated and authorized **user → AS** flow. With opaque access tokens, the AS must render old tokens **no longer active** upon introspection, the RS still checks audience/scope/permissions, and the system must handle **caching, replicas, refresh races, idempotency, and auditing** so that the user's action truly takes effect.

**Standard references:**

- RFC 6749 — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 6750 — *OAuth 2.0 Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7009 — *OAuth 2.0 Token Revocation* (Sections 2.1–2.2): https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 7662 — *OAuth 2.0 Token Introspection*: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 8693 — *OAuth 2.0 Token Exchange*: https://www.rfc-editor.org/rfc/rfc8693.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
