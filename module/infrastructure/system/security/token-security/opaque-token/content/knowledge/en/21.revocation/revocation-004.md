# Admin-Initiated Revocation

## 1. What is "admin-initiated revocation"?

**Admin-initiated token revocation** is when an entity with administrative authority requests the **Authorization Server (AS)** to terminate the validity of one or more tokens, refresh-token families, authorization grants, or sessions per policy. This action can take place **before the token's natural expiration time**.

For example: the security team discovers that user `user-42`'s laptop may have been compromised. The user still holds an **opaque access token** with 10 minutes remaining and a **refresh token** capable of requesting new access tokens for days. The administrator needs to block further access from this device, without necessarily invalidating all of the user's sessions on other devices.

A "revoke token" request is only security-complete when the involved components actually **stop accepting the revoked access credentials**. That may require:

- Verifying whether the actor has **appropriate admin permissions** on the right tenant/target.
- Choosing the **exact impact scope** so neither too few nor too many tokens are invalidated.
- Recording state in an **authoritative data store** and handling concurrency with refresh/issuance operations.
- Emitting invalidation events to caches at the AS and Resource Server (RS) when required by the architecture.
- Checking introspection results, cache lifetimes, replication lag, and SLO enforcement capability.
- Recording an **audit trail** without exposing raw access tokens, refresh tokens, or sensitive information.

This lesson belongs to the **Revocation** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. The focus is on opaque access tokens in OAuth 2.0, how RSs use introspection to verify validity, and the impact of revocation on **scope, audience, expiration, caching, reliability, and token lifecycle**.

> **Core principle:** An administrator may have authority to *order revocation*, but **"admin clicked Revoke" does not mean "every RS immediately rejected the token"**. You must distinguish state recorded at the AS, propagated state, and actual effectiveness at each API.

## 2. Differences between admin-initiated revocation and other cases

| Action | Who initiates? | Common purpose | Security boundary |
|---|---|---|---|
| **Access token expires naturally** | Clock and AS/RS policy | Limit lifetime via `exp`. | Does not necessarily involve a revocation command. |
| **Client revocation** | Authenticated OAuth Client | Logout, terminating grants/tokens the Client is permitted to manage. | RFC 7009 specifies the token revocation interface for Clients. |
| **User-initiated logout** | User or Client on user's behalf | End a session or cancel authorization. | Must identify which session/device; deleting local tokens is not enough. |
| **Admin-initiated revocation** | Authorized admin/security team | Incident response, employee offboarding, privilege revocation, or forcing reauthentication. | Must verify admin permissions, tenant, impact scope, audit, and approval. |
| **Client disablement** | AS admin or policy system | Prevent Client from continuing to request tokens. | May not automatically invalidate all already issued access tokens. |
| **Grant/session revocation** | Admin, user, or policy | Revoke the underlying authorization/session of multiple tokens. | Must check cascade capability and when RS observes it. |

**RFC 7009** describes a **token revocation endpoint** for Clients. It **does not define a standard administrative API allowing admins to arbitrarily revoke tokens of every Client and every tenant**. Admin functionality is usually an **internal/management API designed or provided by the product**, with its own authentication and authorization model.

### 2.1. Revocation is not "deleting a string from the screen"

If a Client deletes an access token from the browser, a stolen copy can still be used. If an admin deletes a row while a cache still considers the token active, the system is not guaranteed to block subsequent requests.

True revocation must cause the **token verification decision** to change per policy. With opaque tokens, a fresh AS introspection can typically return `active=false`; with offline-verified JWTs, revoking before `exp` requires a state source or additional mechanism.

### 2.2. Revocation is not synonymous with changing scopes

Revoking a token with `scope=tasks:read` stops that token from being accepted. It **does not automatically change** the scope registry, Client registration, or the user's long-term permissions.

If the goal is to stop the user from requesting future tokens with `tasks:delete`, besides revoking existing tokens, you may need to **modify the grant/policy/role/consent** so the AS stops re-issuing the forbidden permission.

## 3. Situations where an admin needs to revoke

### 3.1. Urgent security incidents

- Detection that a refresh token or device holding tokens is at risk of exposure.
- Signs that a Client secret/private key was stolen and related tokens must be blocked.
- A user account is compromised and an attacker can keep refreshing tokens.
- An integration exhibits anomalous behavior and access must be terminated immediately.

**Priority:** block tokens/grants matching the affected scope, preserve investigation evidence, and reduce revocation detection latency at the RS. Multiple changes may be needed concurrently: revoking family, disabling Client credentials, revoking grants, and checking permissions.

### 3.2. Operations and account lifecycle

- Employee leaves the company; admin must revoke that person's sessions.
- User loses a phone; revoke only the device's refresh-token family.
- Partner terminates contract; revoke the Client/grant and tokens belonging to the integration.
- Switching tenant/workspace; terminate permissions tied to the old tenant.
- Resetting sensitive permissions; force the user to re-authenticate with a stronger mechanism.

Do not lump every situation into "revoke all" if a smaller revocation scope is viable. Conversely, when an account is compromised, revoking a single access token may be insufficient because the attacker still holds refresh tokens or Client credentials.

### 3.3. Compliance and auditing

Some businesses require admins to record clearly **who, when, what reason, which token scope, and what propagation results**. Audit data needs reliability and traceability, while avoiding logging bearer token values or unnecessary details.

## 4. Revocation scope: choosing the right "blast radius"

Revocation is not necessarily a single action. You must define the command's **target** and **propagation consequences**.

| Scope | Illustrative command | What should be blocked? | What may remain valid |
|---|---|---|---|
| **One access token** | `revoke access_token_id=at-42` | Only that access token. | Refresh tokens and other access tokens if policy does not cascade. |
| **One refresh token** | `revoke refresh_token_id=rt-7` | Cannot exchange that refresh token itself. | Already issued access tokens if there is no cascade. |
| **One refresh-token family** | `revoke family_id=fam-mobile-A` | Current token and successor tokens in that family/session. | Other families of the same user. |
| **One authorization grant** | `revoke grant_id=grant-17` | Permission to issue tokens based on this grant; related tokens per policy. | Other grants, if any. |
| **One session/device** | `revoke session_id=session-phone-1` | Tokens/grants tied to that session. | Sessions of other devices. |
| **One Client** | `disable client_id=integration-X` | Blocks issuance/refresh for Client, may cascade issued tokens. | Other Clients in the same tenant. |
| **One user in a tenant** | `revoke subject=user-42, tenant=T` | Identified sessions/grants in tenant T. | That user's sessions in other tenants if policies separate them. |
| **One tenant/realm** | `revoke tenant=T` | Set of tokens/grants belonging to tenant per emergency policy. | Other tenants, unless sharing compromised info. |

**Question before executing:** "Does the admin want to block **current tokens**, the **ability to create new tokens**, or **both**?" If only existing access tokens are blocked while the refresh token remains usable, the Client can request new access tokens and keep accessing.

### 4.1. Revoking one token vs an entire session

User loses a phone:

```text
user-42
  browser-family-A      -> còn tin cậy
  mobile-family-B       -> thiết bị mất
  tablet-family-C       -> còn tin cậy
```

If the design has clear family/session binding, the admin should have authority to revoke **mobile-family-B** without accidentally logging out Browser A and Tablet C. However, if it is impossible to verify which token belongs to the lost phone, a broader action may require approval based on risk analysis.

### 4.2. Bulk revocation by Client must consider dependent systems

If `billing-worker` is disabled, all jobs fetching new tokens may stop running. The admin needs to preview **Client ID, owner, grant types, audience, number of active sessions, and impact level**. Do not turn disabling an integration into an unexpected mass outage.

## 5. How do the Authorization Server and Resource Server coordinate?

The diagram below illustrates a family revocation command initiated by an admin:

```mermaid
sequenceDiagram
    autonumber
    actor A as Security Admin
    participant UI as Admin Console
    participant API as Admin Management API
    participant P as Authz / Approval Policy
    participant AS as Authorization Server
    participant DB as Authoritative Token Store
    participant E as Revocation Event Stream
    participant RS as Resource Server
    A->>UI: Chọn family và lý do thu hồi
    UI->>API: Request có admin authentication và idempotency key
    API->>P: Kiểm actor, tenant, target, scope, approval
    P-->>API: PERMIT hoặc DENY
    API->>AS: Yêu cầu thu hồi đã được ủy quyền
    AS->>DB: Atomic commit revoked state / epoch
    DB-->>AS: Commit thành công
    AS->>E: Publish durable invalidation qua outbox
    AS-->>API: Operation ID và trạng thái committed
    API-->>UI: Thu hồi đã ghi nhận, đang xác nhận lan truyền
    E-->>RS: Invalidate cache nếu tích hợp có hỗ trợ
    RS->>AS: Introspection tiếp theo khi không có cache hợp lệ
    AS-->>RS: active=false
    RS->>RS: Từ chối token theo policy
```

The diagram depicts a **suggested architecture**, not requiring every OAuth server to have an event stream or admin API with this exact syntax. Even across differing implementations, these properties must remain clear:

1. The admin is **authenticated and authorized** on the exact target.
2. Revocation state has an **authoritative commit point**.
3. Every token/refresh issuance path and introspection must respect that state.
4. Caches and replicas have **bounded staleness**; there are mechanisms to measure/monitor them.
5. Audits can show the operation was requested, approved, committed, and what level of effectiveness it reached.

## 6. Admin authentication and authorization: power needs limits

Revocation commands impact the availability of accounts and integrations. An endpoint protected only by "logged in as admin" is not enough.

### 6.1. Administrator authentication

Measures may include:

- Enterprise SSO with strong authentication/MFA per policy.
- **Step-up authentication** before emergency operations or bulk revocations.
- Time-limited admin sessions bound to device/context when possible.
- CSRF protection for admin consoles using session cookies; XSS and session fixation defenses.
- Service-to-service authentication for management APIs, via mTLS, private-key JWT, or appropriate trusted mechanisms.
- Never pass admin credentials in query strings or logs.

**Do not use an access token holding only `tasks:read` to call the admin revocation API**. The management API requires dedicated audience/scopes and policies matched to its privilege level.

### 6.2. Role-based and attribute-based authorization

Can be designed as:

| Role/permission | Permitted scope |
|---|---|
| Helpdesk | Revoke a single session of a user within their own tenant, within allowed scope. |
| Tenant security admin | Revoke multiple sessions/grants belonging to the tenant they manage. |
| Client owner | Manage tokens/grants of Clients they are responsible for per policy. |
| Global security admin | Multi-tenant incident handling, with special controls and auditing. |
| Automation service | Revoke per approved rules/risk engine, with rate limits and scope locks. |

This is a **suggested model**, not standard OAuth roles. Permissions should be expressed specifically: `tokens:revoke:own-tenant` differs from `tokens:revoke:any-tenant`. The admin token's scope is only **one check layer**; the management API must still verify the target actually lies within the tenant and scope the actor is permitted to touch.

### 6.3. Preventing IDOR/BOLA in the management API

For example, tenant A's admin sends:

```http
POST /admin/v1/revocations HTTP/1.1
Host: auth-admin.example.com
Authorization: Bearer <admin-access-token>
Content-Type: application/json

{
  "target": {
    "type": "refresh_family",
    "id": "family-tenant-B-17"
  },
  "reason": "lost_device"
}
```

The API **must not just check that the admin has `tokens:revoke` and execute**. It must look up the target from a trusted source, check `target.tenant_id` and the actor's permissions on tenant B; if unmet, reject. Family ID names or long UUIDs are not an authorization mechanism.

### 6.4. Preventing privilege escalation and self-lockout

- Do not let an admin grant themselves permission to revoke the entire system merely by modifying the request body.
- For large revocations, require **dual control / four-eyes approval**: proposer differs from approver.
- Have a separately managed **break-glass** process for emergencies, with mandatory reason, duration, alerts, and auditing.
- Protect critical operational accounts/Clients with dedicated policies instead of relying on a generic admin UI page.
- Verify actor and permissions **at execution time**, not only when creating a revocation job scheduled to run hours later.

## 7. Selecting targets safely without exposing bearer tokens

The admin console should display **administrative identifiers** and permitted metadata, rather than forcing administrators to paste raw access tokens.

Example of a viewable session list:

| Field | Example | Purpose |
|---|---|---|
| `session_id` | `sess-phone-42` | Manageable target. |
| `subject_id` | `user-42` | Subject, display-permission checked. |
| `client_id` | `tasks-mobile` | Identifies app using the grant. |
| `tenant_id` | `tenant-A` | Prevents cross-tenant actions. |
| `issued_at / last_used_at` | UTC Timestamp | Evaluates session and risk. |
| `status` | `active`, `revoked`, `expired` | Displays trusted state. |
| `token_family_id` | `fam-mobile-42` | Revokes entire refresh chain instead of individual tokens. |
| `device_label` | `Phone of user-42` | Helper label only, not proof of device identity. |

**Do not** expose access tokens, refresh tokens, token digests usable for broad lookup, client secrets, or raw introspection responses in the admin UI.

### 7.1. Which identifier does the admin use to select the target?

An identifier like `family_id` or `session_id` can be a server-side reference key. The API needs to look up the record and verify:

- Is the issuer/realm correct?
- Is the tenant within the actor's permission scope?
- Does that record belong to the right user/Client per trusted info?
- Are there any constraints blocking revocation (e.g., approval required, action scope)?
- Is the record still active or already expired/revoked? What idempotent response is needed?

Do not rely solely on `user_id` or `tenant_id` strings from a form without cross-checking an authoritative source.

### 7.2. Looking up by raw token when genuinely necessary

In some investigation scenarios, the system may only know a token string from an alert source. If the management API supports token-based lookup, protect transport, restrict permissions, avoid logging, use AS-side digest/HMAC, validate length, and enforce retention. Prefer a **one-time internal lookup** then transition to a `token_id` identifier, avoiding raw tokens spreading across tickets, chats, or dashboards.

## 8. Designing an admin revocation API: custom example

**No RFC requires a `/admin/v1/revocations` path.** This is a custom management API design example, separate from RFC 7009's `/oauth2/revoke`.

### 8.1. Request to revoke a refresh-token family

```http
POST /admin/v1/revocations HTTP/1.1
Host: auth-admin.example.com
Authorization: Bearer <privileged-admin-token>
Idempotency-Key: revoke-family-req-8X
Content-Type: application/json

{
  "target": {
    "type": "refresh_family",
    "id": "fam-mobile-42"
  },
  "reason_code": "LOST_DEVICE",
  "ticket_id": "SEC-4281",
  "expected_tenant_id": "tenant-A"
}
```

The fields and endpoint above are an **illustrative internal contract**. `expected_tenant_id` sent by the Client is only a **precondition check**; the true source determining the tenant remains the target record and admin permissions.

### 8.2. Responses must reflect what actually happened

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store

{
  "operation_id": "revop-2026-0042",
  "state": "COMMITTED_PROPAGATING",
  "target_type": "refresh_family",
  "committed_at": "2026-12-05T03:00:00Z"
}
```

This response means **the AS recorded authoritative state and is propagating/awaiting propagation**, if defined so by the system; it **does not prove all RSs have stopped accepting tokens**. Do not name the state `EVERYWHERE_REVOKED` when the system has not measured/met that condition.

If the operation is applied synchronously and has no asynchronous steps, the API may return `200 OK` with the completed state per contract. What matters is that **the returned state must not promise more than what has been verified**.

### 8.3. An administrative state machine you can use

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> DENIED: Không được ủy quyền
    REQUESTED --> PENDING_APPROVAL: Cần phê duyệt
    PENDING_APPROVAL --> DENIED: Không được phê duyệt / hết hạn
    PENDING_APPROVAL --> APPROVED: Phê duyệt hợp lệ
    REQUESTED --> APPROVED: Không yêu cầu duyệt thêm
    APPROVED --> COMMITTING: Bắt đầu giao dịch
    COMMITTING --> COMMITTED: Trạng thái nguồn đã ghi bền vững
    COMMITTING --> FAILED: Không commit được
    COMMITTED --> PROPAGATING: Phát invalidation
    PROPAGATING --> EFFECTIVE: Đạt tiêu chí hiệu lực được đo
    PROPAGATING --> DEGRADED: Một số vùng/RS chưa xác nhận
    DEGRADED --> EFFECTIVE: Phục hồi và xác nhận
```

This is a model for **operation tracking**, not mandatory OAuth states. `COMMITTED` differs from `EFFECTIVE`; `EFFECTIVE` must be defined by verifiable criteria (e.g., all critical RSs received the epoch or verification probes confirm transition to inactive within SLO).

### 8.4. Idempotency and retries

For high-impact admin operations, requests can be re-sent due to lost responses. You should support:

- `Idempotency-Key` scoped appropriately to actor/tenant/operation.
- Same request key + payload produces only **one logical effect**.
- Same key with different payload is rejected per contract.
- Retries do not create duplicate approvals, audits, or mistakenly revoke another target.
- An already revoked target can return an "already revoked" status instead of treating it as an error that needs resurrection.

Do not use a caller-supplied idempotency key as a source of authority: the API must bind the key to the actor, target, operation, and a reasonable retention window.

### 8.5. Preview/dry-run for broad operations

Before `revoke all sessions for tenant`, the UI can call a preview endpoint:

```json
{
  "target": {
    "type": "tenant",
    "id": "tenant-A"
  },
  "estimated_active_families": 1240,
  "estimated_affected_clients": 17,
  "requires_approval": true,
  "preview_version": "policy-snapshot-42"
}
```

Numbers are **estimates**, not guarantees that no records change before commit. At execution time, **re-verify permissions, target set, and version/snapshot conditions** to avoid TOCTOU. Do not treat an old preview as a license to revoke a wider scope.

## 9. How do RFC 7009 and the admin API relate?

### 9.1. Revocation endpoint for OAuth Clients

RFC 7009 defines a typical revocation request:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.com
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

token=opq_refresh_example&token_type_hint=refresh_token
```

Key points:

- The caller must be **authenticated/authorized by the AS per the endpoint's and Client type's requirements**.
- `token_type_hint` is a **hint**, not proof of token ownership or revocation permission.
- The AS must check whether the caller is allowed to operate on that token/grant; Client A has no automatic right to revoke Client B's tokens.
- Success responses are usually **HTTP 200**, even when the token is already invalid/unrecognized, to curb token-existence oracles.
- RFC 7009 describes the revocation relationship between access tokens and refresh tokens; the exact effect on related tokens depends on the AS's support and policy.

### 9.2. Why should the admin API be separate?

Admins may need to revoke by `subject_id`, `family_id`, `client_id`, or `tenant_id`, without necessarily holding the token value. A management API can:

- Authenticate the administrator and check tenant/role/approval.
- Record reason codes, tickets, correlation IDs, and affected scope.
- Support previews, batch jobs, idempotency, and propagation status.
- Avoid requiring administrators to know **raw refresh tokens**.
- Have independent auditing and protection for privileged operations.

**Do not "circumvent" RFC 7009** by creating an OAuth Client with shared credentials for all admins and letting it revoke tokens across all tenants bypassing policy. If the AS supports a privileged revocation capability, that permission must still be controlled and audited.

### 9.3. Do not confuse HTTP response meanings

HTTP `200` from the standard revocation endpoint **does not prove RSs have updated their caches**. HTTP `202` from an admin management API likewise does not mean events have propagated. End-to-end assurance requires separate state modeling and observation.

## 10. Recording revocation state at the authoritative source

An admin click is a UI event; the **source of truth** decides whether a token is accepted.

### 10.1. Suggested internal model

```yaml
# Schema nội bộ minh họa, KHÔNG phải YAML RFC 7009.
tokenFamily:
  family_id: fam-mobile-42
  issuer_id: auth-main
  tenant_id: tenant-A
  client_id: tasks-mobile
  subject_id: user-42
  grant_id: grant-91
  current_generation: 7
  current_refresh_token_digest: hmac-demo
  absolute_expires_at: 1893456000
  revoked_at: null
  revocation_version: 11

revocationOperation:
  operation_id: revop-2026-0042
  actor_id: security-admin-8
  reason_code: LOST_DEVICE
  target_family_id: fam-mobile-42
  approval_id: approval-500
  committed_at: null
  state: REQUESTED
```

If an admin revokes the family, the AS can update `revoked_at` and increment `revocation_version` in the same transaction with audit/outbox. These field names depend on implementation.

**Never store raw access tokens and refresh tokens in audit operations.** If a token needs to be identified, use an internal token ID or keyed digest with restricted access.

### 10.2. What properties must a commit have?

1. **Atomicity:** no state where only half of required related objects are revoked if policy requires revoking the whole family/grant.
2. **Durability:** the AS must not confirm commit success if state could be lost on node crash contrary to published guarantees.
3. **Ordering:** a pre-revoke "active" event cannot overwrite a newer "revoked" state.
4. **Auditability:** actor, scope, reason, and commit outcome tied to operation ID.
5. **Recoverability:** after failover/restore, revocation effectiveness and consumed/rotation state must be preserved.

Not every storage supports global distributed transactions. You can choose an **aggregate revocation marker** (family/grant epoch) instead of updating individual tokens, provided every verification path reads that marker.

### 10.3. Transactional outbox

A common architecture writes **revocation state + outbox event** in the same DB transaction, then a worker emits events to cache consumers:

```text
BEGIN TRANSACTION
  assert admin operation đã được ủy quyền và approval còn hợp lệ
  update token_family
     set revoked_at = now,
         revocation_version = old_version + 1
   where family_id = target
  insert audit_event(...)
  insert outbox_event(type="TOKEN_FAMILY_REVOKED", version=...)
COMMIT

Background dispatcher:
  publish outbox event
  retry until acknowledged according to delivery policy
  consumers apply idempotently, never regress version
```

This is **architectural pseudocode**; the event dispatcher is not a task readers must run manually. In this lesson, understand that **state commit** and **event emission** can fail at two different points. An outbox reduces the risk of "DB revoked but event vanished", yet does not guarantee every RS processes it instantaneously.

## 11. Revoking by token, family, grant, or epoch?

There are multiple ways to represent revocation state.

### 11.1. Per-token revocation

The AS marks `revoked_at` on each token record. Fresh introspection reads the record and returns `active=false`.

**Suitable when:** you need to selectively revoke one access token or one refresh token.  
**Trade-off:** affecting millions of tokens can incur heavy update costs; requires per-token cache handling.

### 11.2. Refresh-token family revocation

The AS marks the family revoked. On refresh, the AS checks family status; if there are linked access tokens and policy requires cascading, access token introspection must also inspect family/grant state.

**Suitable when:** a device is lost, reuse is detected, or reauthentication must be forced for a session.  
**Trade-off:** needs reliable token → family mapping, cache handling, and in-flight request management.

### 11.3. Grant revocation

The AS invalidates the entire authorization grant or consent. All tokens issued under the grant can be affected per policy; the Client must not be allowed to re-issue using old refresh tokens.

**Suitable when:** user withdraws an integration's permission, admin terminates authorization, or an account is compromised.  
**Trade-off:** must enforce consistently across access/refresh tokens and manage grant versions.

### 11.4. Subject/Client/tenant revocation epoch

An optimal mechanism for bulk revocation stores an **epoch/version** per subject, Client, or tenant:

```text
subject_revocation_epoch[user-42, tenant-A] = 18
token.issued_subject_epoch = 17

if token.issued_subject_epoch < current_subject_revocation_epoch:
    token inactive under this policy
```

This is an **internal model**, not a mandatory standard claim in opaque tokens. Advantage: no need to rewrite thousands of rows to block all tokens before the epoch. Disadvantage: every verification path must read a trusted epoch; if a stale epoch is cached, tokens can still be accepted.

### 11.5. Deleting records early makes state hard to prove

If the token store uses records for lookup, deleting a record can make introspection return inactive when not found, yet **backup restores, stale replicas, or old caches** can resurrect the token.

Tombstones, revocation logs, or epochs must persist long enough to preserve the revoked conclusion during the token's remaining natural lifetime and across recovery windows per policy. Physical cleanup/retention is a separate job.

## 12. Revoking refresh tokens and access tokens: cascade must be defined

### 12.1. Revoking only the refresh token

When a refresh token is no longer valid, the Client cannot use it to request new tokens. **Previously issued access tokens may remain valid** until `exp` if the AS does not apply cascade.

This is why admins must not conclude "all API access has been cut" merely because the refresh token was revoked.

### 12.2. Revoking both family/grant and related access tokens

If the goal is to immediately stop a lost device from calling APIs, the AS may need to:

- Revoke the **current refresh token and entire family**.
- Invalidate **live access tokens** tied to the family/grant.
- Invalidate caches at AS and RS or ensure TTLs are short enough per SLO.
- Verify enforcement at each affected RS audience.

**RFC 7009** provides guidance when revoking refresh tokens and access tokens of the same grant; exact impact depends on AS revocation support for related tokens. **The admin management API must explicitly state its own cascade policy** instead of leaving administrators guessing.

### 12.3. If only the access token is revoked

An unblocked refresh token can request a new access token. Therefore this approach suits **a single leaked token** when there is sufficient evidence the refresh token and grant remain trusted; otherwise, consider a broader scope.

### 12.4. Scope/audience are not automatically modified on revocation

Revoking a token with `aud=tasks-api` does not mean a Billing API token under another grant is also revoked, unless a cascade policy applies. Admins need clear visibility into **resource scopes/audiences** and grant relationships before acting.

## 13. Introspection of opaque tokens after admin revocation

### 13.1. When the token is still active

RS calls AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <rs-introspection-credential>
Content-Type: application/x-www-form-urlencoded

token=opq_7p_demo&token_type_hint=access_token
```

AS may return:

```json
{
  "active": true,
  "client_id": "tasks-mobile",
  "sub": "user-42",
  "aud": "https://tasks-api.example.com",
  "scope": "tasks:read",
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

RS continues checking issuer/AS source, audience, expiration, scope, and object permissions. **`active=true` is not global permission**.

### 13.2. After AS determines the token is revoked

Fresh introspection must reflect state per contract:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

`active=false` is a **Boolean**; AS typically does not disclose detailed reasons. Do not conclude from this response that the token was definitely revoked by an admin — it could also be expired, nonexistent, or AS hid metadata per policy.

### 13.3. Distinguishing revoked tokens from introspection errors

| Scenario | Meaning | RS behavior |
|---|---|---|
| HTTP 200, `{"active":false}` | AS does not accept token. | Reject, usually `401 invalid_token`. |
| HTTP 200, `{"active":true}`, valid metadata | State evidence to proceed with authorization checks. | Check audience/scope/expiry/object policy. |
| HTTP 401 from AS due to wrong RS credentials | RS failed to authenticate at introspection endpoint. | Do not conclude token inactive; fail closed if no valid cache. |
| HTTP 5xx/timeout/TLS error | AS did not provide a reliable conclusion. | Fail closed, appropriate service error. |
| HTTP 200 but `active` wrong type | Malformed response schema. | Fail closed; report contract/integration error. |

Successful admin revocation at the AS **creates no exception** for the RS during an introspection outage: the RS must still use valid evidence per policy or reject the request.

### 13.4. Do not disclose admin revoke reasons via standard APIs

If a Client sends a revoked token and receives `401 invalid_token`, the RS should not return "admin Alice revoked due to suspected device theft" to the API caller. Such details belong to audits and role-restricted security notifications, not public bearer metadata.

## 14. JWT access tokens: revoking before `exp` requires additional mechanisms

With **JWT access tokens** whose signature/claims are verified locally by the RS, the AS cannot alter the contents of an already issued JWT. Without an online status check, blocklist, epoch, or additional verification mechanism, the token can continue to be accepted until expiration.

| Factor | Opaque + introspection | Offline JWT verification |
|---|---|---|
| Fresh state source | AS introspection can read updated revoke state. | Signed JWT still holds old claims. |
| Revocation before expiry | Visible in fresh introspection; caches add lag. | Requires additional status mechanism, short lifetime, epoch, blocklist, or trust policy change. |
| Issuer/audience/scope checks | Mandatory per contract. | Mandatory after signature/profile verification. |
| Admin grant revocation | AS must block refresh and related tokens per policy. | Issued access JWTs may remain valid offline if RS does not check grant state. |

**Do not treat "revoking the JWT signing key" as a universal solution for revoking a single token.** Rotating or removing a key can impact **vast numbers of other tokens** and involves JWKS/replication cache windows; a dedicated plan is needed for signing key compromise.

For JWTs per RFC 9068, the RS must still check signature, issuer, audience, expiration, token type, and corresponding security conditions. An admin revoke command does not automatically cause signature verification to fail.

## 15. Two cache tiers affecting when revocation takes effect

With opaque tokens, both an **AS token-store cache** and an **RS introspection cache** can exist.

```text
Client --opaque access token--> RS
                                   |
                    RS introspection cache (L1)
                                   |
                              cache miss
                                   |
                                   v
                    AS introspection endpoint
                                   |
                    AS token-store cache (L2)
                                   |
                            authoritative DB
```

### 15.1. Illustrative timeline

Suppose:

```text
10:00:00 AS cache thấy token active=true, TTL 15 giây.
10:00:01 RS introspect và cache active=true, TTL 10 giây.
10:00:05 Admin revoke token, DB commit revoked=true.
10:00:11 RS cache hết hạn, gọi AS.
10:00:11 AS cache vẫn giữ active=true nếu chưa invalidated.
10:00:11 RS lại cache kết quả active=true thêm tối đa 10 giây.
10:00:15 AS cache cũ hết hạn và thấy revocation khi đọc lại.
10:00:21 RS cache mới hết, introspect thấy active=false.
```

Timestamps only illustrate how **staleness can compound across layers**, not a rigid formula that latency is always 15+10 seconds.

If the product commits to RS blocking tokens within **at most 5 seconds**, simply setting AS TTL to 15 seconds + RS TTL to 10 seconds **is insufficient** without stronger invalidation/bounded checks.

### 15.2. Ways to reduce latency

- Positive TTLs at AS and RS bounded by `exp` and revocation SLO.
- Invalidation events to all critical RSs when architecture permits.
- Revocation epoch/version or tombstones to help reject stale records.
- Online rechecks for sensitive actions if near-instant revocation is required.
- Actual measurement across all nodes/regions instead of measuring cache eviction in one place.
- Never use automatic stale-on-error to keep accepting `active=true` past the cache deadline.

### 15.3. Cache metadata, do not cache permissions infinitely

RSs should not cache `token → allowed=true` universally across all endpoints. Every request must still verify the **API's expected audience**, operation scope, and data/tenant permissions against the verified context.

When an admin revokes a **grant** or changes a user's permissions, permission caches at the RS may also need invalidation per separate policy, not just token caches.

## 16. Race conditions among revoke, issuance, refresh, and read

### 16.1. Refresh in flight during admin revoke

```text
T0 Client gửi RT-A để refresh.
T1 AS Node A đọc family còn active.
T2 Admin revoke family F và commit revoked=true.
T3 AS Node A vẫn cố phát RT-B từ dữ liệu đã đọc ở T1.
```

Without checking state/version at commit, RT-B can be issued **after the family has already been revoked**. This is a severe vulnerability.

**Solution:** transaction/CAS/serializable transition or an equivalent consistency mechanism between **refresh rotation** and **admin revoke**, ensuring no valid successor token is created across the revocation boundary.

### 16.2. Stale cache read overwriting a new tombstone

```text
T0 AS cache miss, đọc DB active v=7.
T1 Admin revoke, DB ghi revoked v=8.
T2 AS phát invalidation, cache xóa active.
T3 Read T0 hoàn tất và ghi lại active v=7 vào cache.
```

Merely `DEL`ing a cache key does not prevent this race. You can use:

- Monotonic `revocation_version` with compare-and-set.
- Tombstones with higher versions and sufficiently long TTL retention.
- Epoch/grant generation read from a trusted source.
- Durable invalidation events, idempotent consumers that never apply old events to regress state.
- Bounded TTL and authoritative checks for high-risk cases.

**Note:** merely **writing a version field** in JSON does not guarantee safety if a stale writer still has permission to overwrite a newer marker. Corresponding update ordering/CAS mechanisms must be designed.

### 16.3. Bulk admin revoke while new tokens are issued

If an admin wants to invalidate **all current sessions of a user** while the user can keep logging in as a job scans millions of tokens, a **snapshot/epoch boundary** must be established.

Example:

```text
revoke all tokens issued before subject_epoch=18
new authorization after verified reauthentication -> epoch=18

or

disable subject from obtaining new tokens until incident resolved
```

Choice depends on policy. Do not merely scan an initially captured list of tokens and claim "all sessions revoked" if token issuance keeps creating new records outside the captured set.

### 16.4. Requests already permitted before revoke

A request may have been verified by the RS and started processing **before** the revoke commit. Revocation does not automatically cancel every in-flight transaction.

For sensitive actions like funds transfers, permission approvals, or bulk data edits, the RS may need to **recheck permissions and state near commit time** or use specialized authorization lease/transaction policies. Avoid promising "admin revoke will roll back every action already started".

## 17. Revocation SLOs and determining when an operation has taken effect

Milestones must be defined:

| Milestone | Meaning |
|---|---|
| **Request accepted** | Management API acknowledged admin's request. |
| **Authorized/approved** | Actor and approval policy permitted the operation. |
| **Committed** | Authoritative state source recorded the revoke/epoch. |
| **Cache invalidated** | Architectural caches deleted/updated relevant entries. |
| **AS introspection inactive** | AS returns `active=false` when RS introspects on the appropriate verification path. |
| **RS rejection observed** | API actually stops accepting affected tokens. |
| **SLO met** | Published end-to-end criteria achieved within measured timeframe. |

### 17.1. Do not treat a single HTTP response as system-wide proof

The AS can return `200` after commit, yet an RS in another region still caches for several seconds. The management system should report accurately:

- **COMMITTED:** authoritative state changed.
- **PROPAGATING:** syncing/awaiting sync to verification layers.
- **EFFECTIVE:** verifiable criteria confirmed.
- **DEGRADED:** some regions/RSs have not confirmed within the policy deadline.

If the product lacks a mechanism to know every RS has rejected, **do not display "revoked everywhere"**. You can communicate bounded assurance: "revoked at AS; enforcement at RS depends on cache lifetime, up to published SLO".

### 17.2. How to measure the SLO?

An illustrative SLO:

```text
P99 thời gian:
  từ AS authoritative commit revocation
  đến tất cả RS quan trọng thuộc một nhóm audience
  bắt đầu từ chối token bị thu hồi
  <= 5 giây theo môi trường đo kiểm
```

The `5 seconds` figure is a **hypothetical target**, not an OAuth standard. Measurement must define regions, RS groups, probe request volume, test token sets, and network partition cases.

**Do not measure by sending real raw tokens into unprotected monitoring systems.** You can use test-only synthetic tokens or appropriate epoch/acknowledgement signals.

## 18. Multi-tenancy, issuers, and multi-region

### 18.1. Never cross tenant boundaries

An admin of tenant A must only revoke tokens belonging to tenant A, unless roles and approvals permit broader access. Token metadata must be looked up from a trusted source; do not determine tenant solely from `X-Tenant-ID` in the request.

If the same user ID exists across multiple tenants, use `(issuer, tenant, subject)` or an equivalent stable identifier; do not revoke all tokens just because usernames match.

### 18.2. Partitioning by issuer

If an organization trusts multiple Authorization Servers, an admin command must specify which AS/realm has authority over the target. Do not infer the issuer from an opaque string or a Client-supplied URL.

### 18.3. Multi-region consistency

The AS may run in multiple regions and use replicas. After a revoke in region A, region B can read stale state if replication lags.

Mitigations to consider:

- Leader/owner partition per family/grant; write revokes and refreshes through the same consistent source.
- Ordered revocation version/epoch, preventing old replays from decrementing version.
- Durable outbox/event stream and replayable/idempotent consumers.
- Fencing tokens/leases for old nodes during failover.
- Fail closed when unable to prove required state for sensitive actions.
- Test network partitions, failover, and backup restores.

A **pre-revoke backup** can cause previously revoked tokens to appear active after restore. Maintain revocation logs/epochs or block tokens whose state cannot be proven; do not treat restoring an old DB as safe recovery.

## 19. Batch revocation: operating safely and avoiding admin-induced DoS

Revoking thousands or millions of tokens can impact availability. The management API itself is an attractive target for attackers abusing admin privileges.

### 19.1. Preview → approve → execute → verify

An appropriate process:

1. **Preview** scope: tenant, family count, Clients, audiences, critical integrations, and token lifetimes.
2. **Authorize/approve** actor, reason, incident ID, and dual-control rules if required.
3. **Execute** with operation ID and idempotency; use snapshot/epoch to lock the meaning of "all before time X".
4. **Persist** authoritative state, audit, and outbox; do not merely emit an event and hope.
5. **Propagate** invalidation with retries, rate limiting, and ordering.
6. **Verify** introspection/RS behavior, recording processed counts and unreached partitions.
7. **Close incident** once impact is known and incomplete cases are handled.

### 19.2. Define partial failure clearly

If revoking 10,000 families and 300 records fail to update, the operation **must not report total success**. Status can be `PARTIALLY_COMMITTED` accompanied by counts, failed partitions, and retry plan.

Do not let a partial retry expand scope beyond the initial snapshot. Store the approved target set/version or filter with stable conditions.

### 19.3. Emergency mass revoke

When a signing key or AS credential is discovered compromised, broader action than per-token revocation may be needed. This is a high-impact incident response decision, typically requiring coordination among security, operations, Client owners, and availability safeguards.

Do not default to "rotate all keys" as the first move in every incident; analyze token types, key sets, JWKS caches, verification paths, Client dependencies, and recovery first.

## 20. Error handling and safe responses for admins

A custom management API can use HTTP status codes per internal contract:

| Case | Suggested HTTP | Notes |
|---|---|---|
| Admin unauthenticated | `401 Unauthorized` | Do not disclose whether target exists. |
| Admin authenticated but lacks permission on target | `403 Forbidden` or `404` if policy avoids disclosure | Prevent IDOR/BOLA. |
| Malformed payload schema/target type | `400 Bad Request` | Do not execute. |
| Request needs missing approval | `409 Conflict` or appropriate business status | Do not bypass approval. |
| Idempotency key reused with different payload | `409 Conflict` | Do not repeat wrong side effect. |
| Operation accepted and in progress | `202 Accepted` | Must include operation ID and clear status. |
| Revoke committed per synchronous contract | `200 OK` or `204 No Content` | Do not auto-infer all RSs updated. |
| Authoritative store unavailable | `503 Service Unavailable` | Never return success before commit. |
| Some partitions failed | `202` with partial status or batch error per contract | Do not report full completion. |

### 20.1. Distinguishing from OAuth errors at Client/RS

- **`invalid_client`:** OAuth Client failed to authenticate with AS token/revocation endpoint.
- **`invalid_grant`:** refresh token/grant expired, consumed, revoked, or invalid.
- **`invalid_token`:** RS rejects access token on API call.
- **`insufficient_scope`:** token valid for RS but lacks operation permission.
- **Management API errors:** involve admin actor, target authorization, approval, commit, and propagation.

An admin `403` error **does not mean the token is being revoked**. The API should only confirm "committed" after the authoritative change actually occurs.

### 20.2. Do not disclose target existence

If an admin lacking tenant B permission tries a family ID from B, the response should not provide Client/subject lists or tenant B metadata. A generic `404` can be used per policy to reduce existence guessing.

## 21. Inability to verify after admin revocation

A tricky case: admin successfully revoked, yet AS introspection hits an outage or RS credentials are wrong.

RS needs to distinguish:

```text
REJECTED:
  Token đã được AS đánh giá inactive hoặc không đáp ứng policy.

INDETERMINATE:
  Không có response introspection đáng tin do timeout/TLS/HTTP/schema lỗi.

VERIFIED:
  AS hoặc cache còn hiệu lực theo policy cung cấp metadata đủ tin cậy.
```

If the RS lacks a valid cache and introspection fails, **it must not let the request pass**. Nor should it tell the Client "token was revoked by admin" without state evidence.

### 21.1. When RS still has an `active=true` cache

If the cache is still unexpired **per approved policy**, the RS can use stale metadata within a window the system accepted. For emergencies, **bypassing/flushing caches or raising consistency levels** may be needed to reduce risk, provided no fail-open path is created.

Once the cache expires, never extend `active=true` indefinitely during an AS outage. Stale-on-error policies for token verification data are high-risk security decisions and **should not be enabled by default**.

### 21.2. When the management API itself suffers an outage

If admins cannot issue revoke commands because the management system is down, do not claim tokens are revoked. You need a controlled break-glass process or prepared fallback API/infra, not ad-hoc manual DB edits skipping audits.

If break-glass must execute emergency updates, ensure **authorization, consistency, auditing, and a rollback/recovery plan** still apply.

## 22. Audit trail and evidence for administrative decisions

Admin token revocation is a privileged action; audits must answer:

| Attribute | Meaning |
|---|---|
| `operation_id` | Unique identifier of the command. |
| `actor_id` / `actor_type` | Administrator or automation service that executed it. |
| `auth_context` | Authentication/step-up method at operation time, to the needed level. |
| `authorized_scope` | Admin permission used to make the decision. |
| `tenant_id` / `issuer_id` | Affected trust domain. |
| `target_type` / `target_id` | Revoked token/family/grant/Client/session. |
| `reason_code` / `ticket_id` | Reason and business/incident record. |
| `approval_id` | Additional approval if required. |
| `requested_at` / `committed_at` | Distinguishes request time from authoritative state change time. |
| `version_before` / `version_after` | Helps detect races and verify ordering. |
| `propagation_status` | How far regions/RSs have confirmed. |
| `result_code` | Failed, succeeded, partial, or degraded. |

An illustrative audit event:

```json
{
  "operation_id": "revop-2026-0042",
  "actor_id": "security-admin-8",
  "actor_type": "human",
  "target_type": "refresh_family",
  "target_id": "fam-mobile-42",
  "tenant_id": "tenant-A",
  "reason_code": "LOST_DEVICE",
  "ticket_id": "SEC-4281",
  "approval_id": "approval-500",
  "result": "COMMITTED_PROPAGATING",
  "committed_at": "2026-12-05T03:00:00Z",
  "revocation_version": 12
}
```

**Do not log:** raw access tokens, refresh tokens, HTTP `Authorization`, Client secrets, private keys, full introspection JSON, or unnecessary user credentials. If audit needs to link a token, use an internal ID or keyed digest with role-restricted access and appropriate retention.

### 22.1. Tamper-resistant audits and view permissions

- Protect integrity; restrict arbitrary audit deletion/modification.
- Separate audit viewing permissions from revocation execution permissions when appropriate.
- Have retention and data deletion mechanisms per organizational/legal regulations.
- Do not use audit logs as a store for replayable tokens.
- Alert when an admin performs more operations than normal or outside authorized windows.

## 23. Admin revocation runbook upon incident detection

A concrete operational procedure:

### Step 1 — Confirm root cause and scope

Identify which tokens/devices/Clients/grants are at risk of exposure; distinguish compromise of an **access token**, **refresh token**, **Client credential**, or **AS signing key**. Record incident ID and risk level.

### Step 2 — Choose minimum target sufficient to block

If one mobile device is lost, a single family may be chosen. If an entire Client's credentials leaked, consider disabling the Client/rotating credentials and revoking the Client's grants/tokens. If an entire account is compromised, revoking all sessions/refresh families of the subject may be needed.

### Step 3 — Check admin authorization and approval

Ensure the actor has permission on the exact tenant/issuer and target. For large operations, execute step-up/dual approval or break-glass per approved emergency procedures.

### Step 4 — Preview impact

List affected family/session/grant counts, critical Clients, audiences, and verify whether partial revocation leaves refresh/issuance capability open from another grant.

### Step 5 — Execute idempotently

Send management API request with operation ID/idempotency key, clear reason, and scope. Only accept `COMMITTED` after authoritative state truly writes successfully.

### Step 6 — Check propagation and RS behavior

Measure time until AS returns `active=false` for related access tokens, check cache invalidation, and verify RS states across different audiences and regions. If unable to measure every RS, clearly document assurance limits and designed SLOs.

### Step 7 — Block recurrence

If a compromised entity can still request new tokens, fix grants/policies, reset credentials, lock Clients/sessions, require reauthentication, or apply other policies. **Revoking old tokens while still issuing new tokens with the same permissions** may fail to resolve the incident.

### Step 8 — Notify and close incident

Notify affected users and system owners through proper channels without disclosing credentials. Save audit, verify system recovery, analyze root cause, and update preventive controls.

## 24. Case study: user loses a phone

### 24.1. Context

Suppose a system has:

- AS: `https://auth.example.com`.
- Tasks RS: `https://tasks-api.example.com`.
- Billing RS: `https://billing-api.example.com`.
- Mobile Client: `tasks-mobile` using Authorization Code + PKCE.
- Opaque access token TTL 5 minutes; refresh-token family has a separate lifetime.
- RS calls introspection over TLS, caching positive results for up to 10 seconds.
- User `user-42` has `family-mobile-A` and `family-web-B`.

### 24.2. Admin selects scope

The user reports a lost phone at 10:00. The security admin inspects the session list, verifies the device's family, and orders revocation of **`family-mobile-A`** with `reason_code=LOST_DEVICE`.

The management API verifies admin permissions in the tenant, commits `revoked_at` for the family, and applies the **cascade policy** to live access tokens belonging to this family.

### 24.3. State at the AS

After commit, the AS blocks all refreshes using tokens from `family-mobile-A`. Fresh introspection on linked access tokens subject to the cascade policy must return `active=false`.

`family-web-B` should not be automatically revoked if evidence only involves the lost device and policy allows keeping the web session.

### 24.4. Impact at the RS

Tasks RS may still have an `active=true` cache from before revocation. Actual lag depends on TTL and invalidation. If risk is high, AS/RS can apply a pre-deployed emergency invalidation mechanism.

**Never promise the user that an admin command immediately deletes tokens off the lost phone**: the system can only guarantee server-side token rejection per policy and SLO.

### 24.5. If the user has a Billing token in another family

Do not rely on `sub=user-42` and assume all tokens with the same subject must be revoked, unless the selected impact scope is the entire account/tenant. Audience and grant/family binding help limit the blast radius.

### 24.6. Success verification

- Mobile family refresh token is rejected at the token endpoint.
- Cascaded mobile access tokens return inactive via AS introspection.
- Relevant Tasks/Billing RSs reject those tokens within the target deadline.
- Web family keeps functioning if outside scope.
- Audit records actor, approval, target, commit, propagation, and verification results.

## 25. Case study: leaked Client credential of an integration

### 25.1. Context

Client `partner-export-worker` uses `client_credentials` to request access tokens for the Reports API. A Client secret may have leaked in pipeline logs.

**Merely revoking a current access token is insufficient**, because anyone holding the secret can still call the token endpoint to fetch new tokens.

### 25.2. Remediation plan

1. Identify Client ID and relevant environment/tenant.
2. Temporarily **disable Client** or block grant types/resources per incident policy.
3. Revoke live access tokens issued to the Client if rapid access cutoff is required.
4. Rotate credentials/keys and purge the leaked secret from pipelines/logs; assess where it was used.
5. Check whether access tokens issued to the Client have proper audience and scope, without over-privilege.
6. Only re-enable the Client after verifying new credentials and a secure token issuance model.
7. Measure RS rejection and audit.

**Client Credentials typically do not need refresh tokens.** Therefore do not focus on "revoking refresh tokens" in a scenario where the integration can directly obtain access tokens via Client credentials.

### 25.3. Impact on the system

Disabling the integration may cause export jobs to fail; this is an acceptable operational impact during an incident, though it requires notification and controlled recovery. Do not restore compromised credentials just to reduce 5xx errors.

## 26. Case study: admin revokes all sessions of an employee

When an employee leaves the organization, HR/security may request:

```text
target_type = subject_in_tenant
issuer     = auth-main
tenant     = company-A
subject    = employee-42
scope      = all_existing_sessions_and_refresh_families
reason     = OFFBOARDING
```

Points to note:

- Admins must verify the relationship among employee, subject IDs, and tenant to avoid confusing people with identical names/emails.
- Must **block new token issuance** by disabling the account/revoking memberships/grants per policy, not just deleting old tokens.
- If the user has separate Client Credentials or automation tokens, check owners and related scopes.
- If the same user holds permissions in another tenant outside offboarding scope, do not unlawfully disable outside the target.
- Handle still-active tokens in RS caches, session cookies, and other related systems per separate contracts.
- Audits must link the offboarding ticket without exposing unnecessary sensitive HR details.

Do not run a "delete tokens where email=..." statement to perform bulk revocation. Emails can change, are not unique across all issuers, and do not prove a token belongs to the right principal.

## 27. Admin-initiated revocation test matrix

The test suite must measure **admin permissions, AS state, and RS behavior**, not just HTTP success from the management API.

| Scenario | Condition | Expectation |
|---|---|---|
| Valid admin revokes an access token | Actor authorized on target. | Revoked committed; fresh introspection inactive per policy. |
| Unauthenticated actor | No admin credentials. | No side effect, management `401`. |
| Actor lacks permission | Helpdesk admin tries global tenant revoke. | No side effect, `403`/`404` per policy. |
| Cross-tenant IDOR | Tenant A admin submits B's family. | Rejected; no tenant B metadata leaked. |
| Target ID does not exist | Management request points to unknown ID. | Idempotent/does not disclose existence per contract, no impact on other targets. |
| Token already revoked | Admin re-sends same command. | Does not resurrect token; idempotent response per contract. |
| Duplicate idempotency key | Same actor, target, payload. | No duplicate commit/audit side effect. |
| Idempotency key reused with new payload | Same key, different target. | Rejected as conflict. |
| Revoke a single family | Separate mobile and web families exist. | Mobile blocked; web unaffected if out of scope. |
| Revoke only access token | Refresh token remains active per policy. | Can request new access token; test alerts if incident needs refresh blocked. |
| Revoke refresh and cascade access | Grant/family cascade policy enabled. | Related access tokens inactive per SLO. |
| Disable Client Credentials Client | Valid Client secret but Client disabled. | No new tokens issued; old tokens handled per cascade policy. |
| Preview mass revoke | Estimated 1,000 sessions. | Displays accurate scope per snapshot, changes no state. |
| Mass revoke missing approval | Policy requires two-person control. | Not executed. |
| Approval expired/withdrawn | Job reaches execution time. | Recheck and reject. |
| Partial job processing | One DB partition fails to update. | Reports partial/degraded, does not declare total success. |
| Revoke vs refresh race | Refresh reads old state before revoke commit. | Does not issue valid successor past boundary. |
| Read vs invalidation race | Stale read tries writing active after revoke. | Version/tombstone/CAS prevents resurrection. |
| AS L1 cache retains entry | Other node has not received invalidation. | Does not accept past SLO. |
| RS introspection cache still active | Admin committed revoked. | API block lag measured and bounded per policy. |
| Opaque token active=false | Introspection HTTP 200. | RS `401 invalid_token`, does not infer detailed cause. |
| AS introspection timeout | No valid cache. | RS fails closed, appropriate service error. |
| Wrong RS credential | AS introspection HTTP 401. | RS does not conclude token revoked; fails closed. |
| Offline JWT | Admin revokes token before JWT `exp`. | Blocked early only if suitable online status/epoch/blocklist exists. |
| Multi-issuer | Target belongs to issuer A. | Issuer B unaffected outside policy. |
| Backup restore | Restore pre-revoke snapshot. | Revocation history/epoch prevents token resurrection. |
| New token issuance during mass revoke | Concurrent new login occurs. | Snapshot/epoch policy blocks exact pre-boundary token set. |
| Admin credential compromised | Attacker holds admin session. | Step-up, rate limit, approval, audit limit blast radius. |
| Audit confidentiality | Inspect operational logs. | No raw access/refresh tokens or Client secrets exposed. |
| End-to-end SLO | Measure AS commit → RS reject across regions. | Meets target or transparently reports degraded. |

### 27.1. Must test across all read paths

Testing one AS node after revocation is not enough. Send introspection requests to multiple nodes/load-balancer routes, check AS/RS caches, multiple tenants, and multi-region. If a gateway verifies tokens and forwards context to backends, test both the gateway and services to ensure neither accepts client-forged verified headers.

### 27.2. Test unverifiable states

While an admin revocation is occurring, simulate AS 5xx/timeouts, Redis cache failures, database failover, and event loss. The system must **fail closed** when valid evidence is missing, rather than treating tokens as active because an operation is in flight.

## 28. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| "Admin clicking Revoke means done." | RS may still accept stale caches. | Separate committed/propagating/effective and measure SLO. |
| Only revoking one access token when refresh token leaked. | Attacker requests new access tokens. | Revoke family/grant and change related permissions per risk scope. |
| Only revoking refresh token while claiming all access tokens are invalid. | Old access tokens may stay alive. | Clarify cascade and verify actual RS behavior. |
| Only checking admin role without checking target tenant. | IDOR/BOLA, cross-tenant revocation. | Object-level authorization and issuer/tenant binding. |
| Admin API requires pasting raw refresh tokens. | Credentials appear in UI/tickets/logs. | Use internal target IDs and role-restricted lookups. |
| Using `/oauth2/revoke` as an admin "revoke any token" API. | Over-privileges OAuth Clients. | Dedicated management API, RBAC/ABAC, approval, and audit. |
| Only running `DEL` in Redis upon revoke. | Stale reads write active back. | Version/tombstone/CAS and durable invalidation. |
| Caching `token → allowed=true`. | Bypasses audience/scope/resource policies. | Cache trusted metadata; check permissions per request. |
| Mass revocation without preview/approval. | Mass logouts, service outage. | Preview, blast-radius check, dual approval. |
| Not blocking new issuance. | Compromised Client keeps requesting tokens. | Disable Client/grant or alter policy alongside revocation. |
| Treating offline JWT as immediately "revoked". | Validly signed tokens still accepted by RS until `exp`. | Status check/blocklist/epoch/short TTL per SLO. |
| Logging raw tokens in audits. | Bearer credentials leaked. | Token ID/digest, log redaction, and access control. |
| Restoring old DB snapshots. | Previously revoked tokens revive. | Revocation log/epoch/recovery verification. |
| RS failing open when AS errors. | Requests pass without verification. | Fail closed; cache used only while valid per policy. |

## 29. Self-check questions

**1.** Admin revokes an access token, yet the refresh token of the same grant remains valid. What is the risk?  
**Answer:** The Client or an attacker can request new access tokens. If the goal is ending the session/access, evaluate revoking the refresh family/grant and blocking related issuance.

**2.** An admin with the `tenant-admin` role for tenant A sends a command to revoke a family belonging to tenant B. Is checking the role alone sufficient?  
**Answer:** No. The management API must verify the actor is authorized on the **specific target** and corresponding issuer/tenant, preventing IDOR/BOLA.

**3.** Does RFC 7009 define an API to revoke all tokens of a user by `subject_id` for all admins?  
**Answer:** No. RFC 7009 specifies a token revocation endpoint for authorized Clients; an admin management API is a custom contract designed by the AS/product.

**4.** The AS committed revoked in the database, but the RS still caches `active=true`. Can we say revocation is effective across all APIs?  
**Answer:** Not yet. You must account for TTL/invalidation and measure when RSs actually reject per criteria/SLO.

**5.** AS introspection returns HTTP 200 with `{"active":false}`. Can we conclude for sure it was caused by an admin revoke?  
**Answer:** No. This response states no reason; it could be due to expiration, unknown token, revocation, or disclosure-limiting policy.

**6.** Admin revokes while a refresh request already read the family as active. How do we prevent issuing a new RT after revoke?  
**Answer:** Use atomic state transitions/transactions/CAS or equivalent consistency, check revocation/version at commit, and prevent stale state overwrites.

**7.** Signed JWT access token, `exp` 30 minutes out; AS admin revokes grant. If RS only verifies signatures offline, is the JWT blocked immediately?  
**Answer:** Not automatically. A status check, blocklist/epoch, or other mechanism is needed; otherwise the JWT may remain accepted until expiration.

**8.** Admin management API returns HTTP 202. Can we conclude all RSs are blocked?  
**Answer:** No. `202` may only confirm the request was accepted; a committed status and propagation/effective verification per contract are required.

**9.** When revoking an entire user, the system keeps letting the user log in and issuing new tokens while the job runs. Is scanning a snapshot of old tokens enough?  
**Answer:** No, if the goal is blocking all access capability. An epoch/snapshot boundary is needed, plus possibly disabling the grant/account/issuance until policy permits re-issuing.

**10.** Why shouldn't raw refresh tokens be logged in revocation tickets?  
**Answer:** Refresh tokens are credentials reusable to obtain access tokens; logs/tickets expand the leak surface. Use internal identifiers, digests, and role-restricted audits.

**11.** AS introspection outage while RS has no valid cache. How should RS respond?  
**Answer:** Fail closed and return an appropriate service error; do not conclude the token is valid or admin-revoked without verification.

**12.** After a backup restore, revoked tokens become active again. What measures are needed?  
**Answer:** Restore revocation logs/tombstones/epochs and session/refresh consumed states, or reject tokens whose validity cannot be proven.

## 30. References and standard boundaries

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): AS/RS/Client roles, access tokens, refresh tokens, grants, scopes, and Client authentication.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): Client revocation endpoint, `token_type_hint`, response behavior, and access/refresh token relationship.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, introspection authorization, scope/audience/expiration metadata, and disclosure boundaries.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): `invalid_token`, `insufficient_scope`, and Resource Server responses.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): mitigating leaked token risks, refresh token rotation/sender constraints, and OAuth security practices.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access tokens and signature/claims verification at the Resource Server.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): restricting access tokens by resource/audience.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): delegation and downstream token issuance; do not use wrong-audience tokens while revocations are active.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): Client authentication and token sender binding with mTLS.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens; preventing reuse of leaked token strings without the corresponding key.

**Key takeaway:** **Admin-initiated revocation** is a privileged administrative action aimed at terminating the validity of **properly scoped** tokens/refresh families/grants/sessions/Clients. The system must authenticate and authorize the admin on the target, persist authoritative state, prevent races with refresh/issuance, audit securely, and monitor caches/replication until verifiable effectiveness is reached. With **opaque access tokens**, the RS usually learns the new state via **introspection** yet still faces a cache window; with **offline JWTs**, additional state-checking mechanisms are needed to revoke early. Without reliable verification evidence, **fail closed**; once a token is accepted, the RS still enforces **audience, scope, expiration, and business permissions** on every request.
