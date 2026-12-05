# Revoking Client Tokens

**Client revocation** is a common operational term in OAuth 2.0 systems referring to **disabling or terminating the permissions of a registered OAuth client**. Desired outcomes can include stopping the app from requesting new tokens, stopping refresh token usage, revoking already issued access tokens, canceling grants/consent, or deleting the client registration altogether. However, those actions **are not a single operation** and **do not happen simultaneously by default**.

With **opaque access tokens**, the Authorization Server (AS) typically manages token state server-side. The Resource Server (RS) checks via **introspection** per RFC 7662 or an unexpired cache result. Thus, even when the AS has disabled a client, an RS **may not know yet** if it holds an old introspection result reporting `active: true`. Designing client revocation must cover **state sources, blast radius, operation ordering, and propagation time**.

This lesson belongs to the **Revocation** chapter of the `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN` module. The goal is understanding opaque access token mechanics in OAuth 2.0, distinguishing them from JWTs, verifying validity via introspection, and managing scope, audience, expiration, revocation, caching, and fault tolerance when handling a disabled client.

> **Core point:** **RFC 7009 defines a token revocation endpoint, not a generic "revoke client_id" command that makes everything vanish automatically.** Disabling client registration, revoking client credentials, canceling grants, revoking refresh tokens, and invalidating access tokens are **different objects/scopes**. Systems must explicitly pick cascade policies, enforce them at the AS, and verify RSs stop accepting tokens according to risk level.

## 1. Who is a "Client" in OAuth 2.0?

An **OAuth client** is an application or service requesting access to protected resources. A client has a `client_id` issued/registered by the AS to identify its registration. Depending on client type, it may authenticate using secrets, signing keys, or certificates.

| Component | Role | Example |
|---|---|---|
| **Authorization Server (AS)** | Registers clients, authenticates, issues tokens, manages grants/state | `https://auth.example.com` |
| **OAuth client** | Requests access tokens and calls APIs | `orders-web`, `inventory-worker` |
| **Resource Server (RS)** | Receives access tokens and enforces permissions on APIs | Orders API |
| **Resource owner** | Subject authorized to grant delegation when the grant requires it | User `user-123` |
| **Client registration** | Client profile, auth method, grant types, redirect URIs, scopes/resources | Record `client_id=orders-web` |
| **Client credential** | Proof a confidential client uses to authenticate with the AS | Secret, private key JWT, mTLS cert |
| **Authorization grant** | Authorization managed by AS for client/subject/resource | Grant ID `g-17` |
| **Access token** | Credential client uses at the RS | Opaque handle `opq_9Lq...` |
| **Refresh token** | Credential client uses at token endpoint to get new access tokens | `rft_W8x...` |

**`client_id` is normally not a secret.** Knowing a client ID does not prove an entity owns the client registration or has authority to revoke it. Administrative/client-cancellation actions must have separate authentication, authorization, auditing, and anti-abuse controls.

### Confidential clients and public clients

- **Confidential clients** are capable of protecting credentials, e.g., web backends or service-to-service apps. They can use `client_secret_basic`, `private_key_jwt`, mTLS, or methods supported by the AS.
- **Public clients** lack reliably protected secrets in user-distributed apps, e.g., pure SPAs, mobile apps. They usually use authorization code + PKCE.

**Revoking client registration applies to both types**, yet **rotating/invalidating a client secret only makes sense when a real secret exists**. A public client cannot be "safely revoked" merely by changing a secret previously embedded in app code.

## 2. Distinguishing revocation layers

To avoid mis-scoping, first state precisely **which object is being disabled**:

| Action | Direct target | Guaranteed consequence if implemented properly | What is **NOT automatically** guaranteed |
|---|---|---|---|
| **Disable client registration** | `client_id` profile | AS can reject new grant/token requests belonging to client | Every issued access token instantly becomes invalid |
| **Revoke or rotate client secret** | One client authentication credential | Requests authenticating with that credential fail after cutoff | Tokens previously issued via old credential immediately become inactive |
| **Remove registered public key/certificate** | Key/cert-based client auth method | Assertions/certs no longer accepted per policy | Already issued bearer tokens vanish |
| **Revoke authorization grant/consent** | Delegation among principal–client–resource | AS stops using that grant for new issuance/refresh if policy enforced | Live access tokens immediately invalidated at every RS |
| **Revoke refresh token or token family** | Renewal credential | Revoked refresh token cannot obtain new tokens | Already issued access tokens automatically become inactive, if AS lacks cascade |
| **Revoke access token** | Specific token | AS treats token inactive once authoritative state recorded | RSs caching `active:true` know immediately |
| **Block client at RS per policy** | Resource access domain | RS disallows that client's tokens on configured APIs | AS stops minting tokens or token is revoked on other ASs |
| **Delete client registration** | AS registration record | Registration gone per supported protocol/process | All audit data, grants, tokens, caches purged immediately |

### Two different objectives

**Objective A — block minting new tokens:** AS rejects all token issuance and refresh flows the client no longer has permission to run. This is typically the direct measure when disabling a client.

**Objective B — block using old tokens:** AS must evaluate already issued access tokens as unusable, and RSs must receive that conclusion or apply an independent block policy. Without Objective B, an unexpired access token **can still access APIs** after the client is disabled.

When filing an operational request to "revoke client," require the requester to specify **A, B, or both**, along with propagation deadline and tenant/resource scope.

## 3. Client revocation is an operational term, not a single OAuth HTTP endpoint

OAuth 2.0 does not provide a standard request like:

```http
POST /revoke-client HTTP/1.1
Content-Type: application/json

{"client_id":"orders-web"}
```

This **is not a universal standard API**. An AS may have an administrative API to disable clients, but URLs and behavior depend on the product.

Standards to distinguish:

| Standard | Object/scope | Relation to client revocation |
|---|---|---|
| **RFC 6749** | OAuth 2.0 framework: client, grant, token endpoint, scope | Foundation of client authentication and authorization |
| **RFC 7009** | Token Revocation endpoint | Revokes specified tokens; cascade depends on policy and tokens/grants |
| **RFC 7662** | Token Introspection endpoint | RS learns active/inactive token status per AS state |
| **RFC 7591** | Dynamic Client Registration | Dynamic client registration when AS supports it |
| **RFC 7592** | Dynamic Client Registration Management | Managing/deleting dynamic client registrations when AS supports and authorizes |
| **RFC 8705** | mTLS client authentication and certificate-bound access tokens | Handling auth certs/keys and sender binding |
| **RFC 9700** | OAuth 2.0 Security Best Current Practice | Principles strengthening token and authorization flow protection |

Do not equate **deleting a registration per RFC 7592**, **revoking tokens per RFC 7009**, and **disabling an app in an admin console**. Those are different interfaces and targets.

## 4. Why does an organization need to revoke a client?

Typical scenarios:

| Event | Primary remediation goal | Priority level |
|---|---|---|
| **Client secret leaked** | Stop attacker from requesting new tokens, review issued tokens/grants | High, potentially urgent |
| **Private key or mTLS key stolen** | Invalidate old auth proof, investigate assertions/tokens | High |
| **Application compromised** | Block both new tokens and issued tokens if usage risk exists | Urgent |
| **Partner terminates contract** | Cut off client and all partner resource access | Per offboarding/SLA |
| **Internal app decommissioned** | Stop grants, credentials, delete config after retention | Per planned change |
| **Granted scopes/audiences over-privileged** | Revoke or downgrade related tokens/grants | Per data risk |
| **Misuse or token replay detected** | Isolate client/grant/token family, investigate | Urgent |
| **Tenant closes account** | Terminate clients and grants belonging to that tenant | Per tenant policy |
| **Routine credential rotation** | Swap credentials safely without unplanned downtime | Does not necessarily revoke whole client |

**Not every incident requires deleting the client registration immediately.** Sometimes `SUSPENDED` is needed to block issuance while retaining metadata for investigation before deciding on permanent termination. Deleting records physically too early can lose client–grant–token relationships needed for targeted revocation and auditing.

## 5. Client lifecycle model

An application may define these **internal** states:

```text
PENDING     = đã tạo đăng ký nhưng chưa được phép vận hành
ACTIVE      = đủ điều kiện dùng grant/token endpoint theo policy
SUSPENDED   = tạm ngừng cấp token và các quyền liên quan theo policy
DISABLED    = ngừng cấp token đến khi quản trị viên phục hồi
DELETED     = bản đăng ký không còn dùng; giữ tombstone/audit nếu cần
```

**This is not a mandatory standard OAuth enum.** States must be defined by the system regarding permissions, behavior, and whether issued tokens remain trusted.

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> ACTIVE: phê duyệt đăng ký
    ACTIVE --> SUSPENDED: phát hiện rủi ro
    SUSPENDED --> ACTIVE: điều tra và cho phép khôi phục
    ACTIVE --> DISABLED: offboarding / quản trị
    SUSPENDED --> DISABLED: quyết định chấm dứt
    DISABLED --> ACTIVE: tái kích hoạt được phê duyệt
    DISABLED --> DELETED: kết thúc retention/quy trình
    DELETED --> [*]
```

### Rules that must attach to states

Strict policy example:

| Client state | New token issuance | Refresh token grant | Already issued access tokens |
|---|---|---|---|
| `ACTIVE` | Can issue if all conditions met | Can issue if grant and refresh token valid | Verify individual token state |
| `PENDING` | No | No | No tokens should exist from inactive client |
| `SUSPENDED` | No | No | Reject if suspension policy applies to all tokens |
| `DISABLED` | No | No | Reject if disable policy includes invalidation/cascade |
| `DELETED` | No | No | Reject tokens belonging to old client per policy |

In this table, the last column **is policy-dependent**: merely setting `status=DISABLED` in the client table **is not enough** if the introspection implementation only checks `token.status` and `token.exp`. The system must actually reference client state or update the state of affected tokens.

### Security state must not come from the client

Never let a client send:

```json
{"client_id":"orders-web","state":"ACTIVE"}
```

and treat it as reactivated. Enable/disable operations must be authorized for admins/internal workflows with appropriate safeguards, auditing, and anti-abuse controls.

## 6. Revoking client registration vs revoking client credentials

**Client registration** defines the application's identity, grant types, and policies. **Client credentials** prove the application possesses authentication authority.

Suppose client `inventory-worker` has secret `secret-A`. When the secret leaks, the AS can:

1. Invalidate `secret-A`.
2. Issue `secret-B` via a secure rotation workflow.
3. Keep client registration `inventory-worker` active if the incident is contained.
4. Or **suspend the whole client** if there is risk an attacker took over the workload or minted unauthorized tokens.
5. Review and revoke tokens/grants that may have been abused.

**Changing the secret does not automatically invalidate already issued access tokens**. Secrets are **client → AS** credentials, while access tokens are **client → RS** credentials. The two flows need separate policies.

### Normal secret rotation

```text
T0  AS chấp nhận secret-A
T1  AS đăng ký secret-B theo khả năng sản phẩm
T2  Client instances chuyển dần sang secret-B
T3  Xác nhận tất cả instance xác thực thành công
T4  AS vô hiệu secret-A
T5  Theo dõi invalid_client, kết thúc chuyển đổi
```

Some ASs **do not allow two secrets active simultaneously**; in that case, plan differently. Never extend `secret-A`'s usability window indefinitely.

### Credential compromise

When `secret-A` is suspected leaked, do not prolong a dual-secret phase for availability if attackers can still use `secret-A` to get tokens. You may need to **temporarily disable the client** or cut off the old credential immediately, handling workload rollout as part of incident response.

**Never re-enable a client or secret merely to reduce 401/`invalid_client` errors before verifying the intrusion source.**

## 7. Confidential client authentication methods and revocation implications

| Method | What must be revoked/changed? | Risks to watch |
|---|---|---|
| **`client_secret_basic`** | Client's shared secret and AS acceptance of secret | Secret can be copied, form URL-encoded poorly, leaked in logs |
| **`client_secret_post`** | Same secret | Token request body easily captured under bad logging |
| **`client_secret_jwt`** | Secret key signing assertions, verification policy | Assertions can be replayed if lifetime/claims/constraints are weak |
| **`private_key_jwt`** | Client's registered public key/JWKS, suspected leaked private key | Forged signatures if attacker has key; `kid`/`jti` management |
| **mTLS** | Trusted certificate/registration, private key/certificate | TLS termination, certificate renewal, and token binding |
| **Public client lacking trusted secret** | Client registration/grants/token state/permissions | `client_id` can be public/copied, not proof of ownership |

### `private_key_jwt`

If a client assertion signing key leaks, remove the key from the AS-accepted set and issue a new key after securing the workload. The AS must reject assertions signed by the old key per policy. Yet previously issued access tokens **do not automatically lose validity** without a corresponding token/grant policy.

### mTLS and certificate-bound tokens

**mTLS client authentication** at the AS and **certificate-bound access tokens** at the RS are two different layers. If the AS stops trusting a client certificate for new token requests, an already issued bearer access token can still remain usable without cascading.

If an access token was **bound to a certificate** per RFC 8705, the RS must verify binding when the token is used. Rotating/revoking certificates can affect live tokens depending on PKI policy, certificate checking, and how the RS enforces binding. **Do not assume merely deleting a certificate from client registration makes every RS know immediately.**

## 8. What limitations exist when revoking public clients?

An SPA or mobile app is a public client in common setups. It typically has only a `client_id` and PKCE, **with no reliably confidential client secret**.

When retiring an app version or an entire public client:

- AS rejects new authorization/token requests for the disabled `client_id` per policy.
- AS blocks related refresh tokens and revokes grants/token families when requested.
- AS can invalidate issued access tokens, or RSs can block `client_id` per emergency policy.
- Account for app versions already installed on devices and when users receive updates.
- Do not rely on changing an embedded secret string in the app to stop attackers who already downloaded the app.
- Never accept a self-revocation request for a client solely because the caller supplied the matching `client_id`.

**PKCE protects the authorization code flow, not an admin authentication mechanism to delete client registrations.**

### Revoke one installation or the entire client?

A mobile app can have millions of installations using the **same client ID**. Disabling the whole client impacts every user. If only one device is lost, the right fix is usually **revoking that device's grant/refresh token family or session**, not killing the entire app client.

Scope revocations by **client, tenant, user, device, grant, token family** instead of overly broad actions.

## 9. RFC 7009: revoking tokens, not deleting clients

**OAuth 2.0 Token Revocation** (RFC 7009) defines an endpoint for clients to submit tokens for revocation. Confidential client example:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.com
Authorization: Basic <confidential-client-credential>
Content-Type: application/x-www-form-urlencoded

token=rft_W8x...&token_type_hint=refresh_token
```

AS authenticates/authorizes the caller per policy, identifies the token, and performs revocation if appropriate.

### Rules worth remembering

- `token` is the **token value** to revoke, **not the client ID**.
- `token_type_hint` optimizes lookup, **is not proof**, and the AS must not rely blindly on a wrong hint to skip valid handling.
- RFC 7009 requires supporting **refresh token** revocation and recommends supporting **access token** revocation.
- The AS must apply proper authentication/authorization, especially for confidential clients, preventing clients from arbitrarily revoking other clients' tokens.
- Success responses are usually **HTTP 200**; invalid/not-found tokens also typically return **200** to avoid creating a token-existence probing endpoint.
- Revoking one token can trigger revoking **other tokens of the same authorization grant** per AS rules and policy; do not assume identical cascading across all products.

Example response:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
```

HTTP 200 at the revocation endpoint **does not prove RSs cleared all caches** or that a live access token was processed across all regions. To confirm effectiveness at the resource layer, measure RS behavior and post-revocation introspection.

### Do not send `client_id` in place of token

Wrong:

```http
POST /oauth2/revoke HTTP/1.1
Content-Type: application/x-www-form-urlencoded

token=orders-web&token_type_hint=client
```

In RFC 7009, this operation does not mean "disable client orders-web." If an AS product offers an admin API to disable clients, use that product's exact interface/permissions.

## 10. Managing and deleting client registrations via RFC 7592 when supported

**RFC 7592 — OAuth 2.0 Dynamic Client Registration Management Protocol** provides a mechanism to manage a dynamically created client registration (per RFC 7591) when the AS supports the protocol and issues corresponding management credentials.

Illustrative example of a **registration deletion request** (endpoint and credentials are examples only):

```http
DELETE /register/client/registration-123 HTTP/1.1
Host: auth.example.com
Authorization: Bearer <registration-access-token>
```

When the management contract is supported and the request is valid, the AS can respond with success per RFC 7592, typically **HTTP 204 No Content**.

**`registration_access_token` here is a credential to manage the registration**, not a bearer access token used to call the Orders API. It needs separate protection and permission restrictions.

### Things to verify before deleting

1. Does the AS **actually support** RFC 7592 or an equivalent management API?
2. Does the requester have permission to delete **that specific registration**?
3. Does deletion immediately prohibit issuing new tokens?
4. How are live **refresh tokens, access tokens, grants, and consents** handled?
5. Are there retention, audit, and tombstone policies for old client IDs?
6. Do RSs need a separate invalidation event to stop accepting tokens within the required deadline?

**Deleting a client registration is not itself proof all tokens were revoked across all RSs.** Token/grant side effects must be determined from the AS implementation and system contract.

### Be careful with registration management tokens

A stolen registration access token can permit modifying or deleting the registration within its permission scope. Keep it separate from user access tokens, control its lifetime/permissions/rotation, and never place it in frontends/logs.

## 11. Designing "cascade revocation" for disabled clients

**Cascade revocation** means disabling a client pulls along objects belonging to the client per policy. There are several levels:

| Level | Action | Consequence |
|---|---|---|
| **L0 — Issuance block** | Mark client disallowed from minting new tokens | Restricts future tokens |
| **L1 — Refresh/grant block** | Invalidate refresh tokens, token families, related grants/consents | Stops extending permissions via old refreshes or grants |
| **L2 — Access-token block** | AS treats live access tokens of the client as inactive | Blocks token use when RS re-verifies |
| **L3 — Resource enforcement** | RS receives invalidation or checks client-deny policy | Shrinks window continuing to accept tokens |
| **L4 — Cleanup** | Purge data after retention/reconciliation | Reduces stored data, does not replace permission-blocking steps |

An organization might choose:

- **Planned offboarding:** L0 + L1 + L2, with an approved transition window; L3 depending on revocation requirements.
- **Compromised credentials:** fast L0/L1/L2, consider L3 and anomalous token investigation.
- **Temporary client bug:** L0 while diagnosing, reopen only after verification; no need to delete data.
- **Individual lost device:** revoke one grant/token family, not the whole client.

**Never call all of them "client revocation succeeded" if only L0 was performed.** The system should return status and metrics per layer.

## 12. An end-to-end safe client-disablement workflow

An administrative workflow can include:

```mermaid
sequenceDiagram
    autonumber
    actor O as Security Operator
    participant M as Admin Management API
    participant A as Authorization Server
    participant D as Token/Grant Store
    participant E as Revocation Event Bus
    participant R as Resource Server
    O->>M: Disable client C (scope, reason, operator)
    M->>M: Xác thực admin, RBAC, approval và audit
    M->>D: Ghi client state DISABLED + revocation epoch
    D-->>M: Commit có thẩm quyền
    M->>A: Phát lệnh chặn token issuance/refresh
    A->>D: Kiểm tra client state trước cấp token
    M->>D: Revoke grants/token family/access tokens theo policy
    D-->>M: Commit trạng thái thu hồi
    M->>E: Công bố event phiên bản/correlation ID
    E-->>R: Invalidate cache / cập nhật deny policy
    R->>A: Introspection khi cần hoặc cache miss
    A->>D: Đọc token và client state
    D-->>A: Token thuộc client DISABLED
    A-->>R: active:false theo hợp đồng
    R-->>O: Số liệu chặn token / xác nhận giám sát
```

This is a reference flow, **not a mandatory standard protocol**. In distributed systems, steps can be organized as transactions, outbox events, idempotent retries, and progress states. What matters is establishing **the commit point from which new tokens are blocked** and **the point RSs actually stop accepting old tokens**.

### Avoid declaring "succeeded" too early

An administrative API returning HTTP 200 after writing `client.status=DISABLED` may not yet have cleared grants or RS caches. Therefore administrative results should distinguish:

```json
{
  "client_id": "orders-web",
  "client_state": "DISABLED",
  "issuance_block": "committed",
  "grants_revocation": "in_progress",
  "access_token_revocation": "in_progress",
  "resource_cache_invalidation": "pending",
  "operation_id": "revocation-op-238"
}
```

**Illustrative schema**, not an OAuth standard. A `pending` field must not be presented as "every token is completely invalidated." If the admin tool requires waiting for completion, report step-by-step status and clear timeouts.

## 13. Data structures supporting client-level revocation

To answer "which tokens belong to this client?", the AS needs a model linking client, grant, refresh token family, and access tokens.

A conceptual schema:

```yaml
client:
  client_id: "orders-web"
  tenant_id: "tenant-a"
  state: "DISABLED"
  disabled_at: "2026-12-05T03:00:00Z"
  revocation_epoch: 7
  updated_by: "security-operator"

authorization_grant:
  grant_id: "grant-17"
  client_id: "orders-web"
  subject_id: "user-123"
  tenant_id: "tenant-a"
  status: "REVOKED"

token_record:
  token_fingerprint: "HMAC-SHA256-of-token"
  token_type: "access_token"
  grant_id: "grant-17"
  client_id: "orders-web"
  client_epoch_at_issue: 6
  issuer: "https://auth.example.com"
  audience: "https://api.example.com/orders"
  scope: "orders:read"
  issued_at: 1924988400
  expires_at: 1924992000
  status: "ACTIVE"
```

The data above can hold **`token_record.status=ACTIVE`** while the client is already disabled at a newer epoch. If policy decides *disabling client makes old tokens inactive*, introspection **must not read only `token_record.status`**.

An internal predicate might be:

```text
is_token_active(record, client, grant, now):
    return
        record exists
        AND record.status == ACTIVE
        AND now < record.expires_at
        AND grant.status == ACTIVE
        AND client.state == ACTIVE
        AND record.client_epoch_at_issue == client.revocation_epoch
```

**This is a design example, not mandatory RFC 7662.** Some systems use `client.status` directly, some use `revocation_epoch`, some update individual tokens. If the epoch increments for every **routine credential rotation** without intending to revoke old tokens, the predicate above would accidentally revoke all tokens; therefore **the epoch must specifically represent token-invalidating events**, not every client config change.

### Why are token fingerprints needed?

For high-entropy random opaque tokens, the AS can store HMAC fingerprints for lookup without keeping raw bearer tokens in the database. Client–token management still relies on `client_id`/grant, enabling **bulk revocation by client** without knowing original token strings.

## 14. Preventing races between client disablement and token issuance

A severe bug occurs when issuance checks client state **once at the start of the request** and commits a token after the client is already disabled.

```text
10:00:00.000  AS nhận token request cho client C
10:00:00.010  AS đọc C.state = ACTIVE
10:00:00.020  Admin disable C, commit state=DISABLED
10:00:00.050  Token request cũ commit access token mới
10:00:00.060  AS trả token cho client C
```

If the security requirement is "once disablement commits, issue no new tokens," the flow above violates expectations without synchronization mechanisms.

### Strategies to reduce races

- Check client state inside the **transaction or locking/versioning mechanism** tied to token commit.
- Store `revocation_epoch` and compare at commit; if the epoch changed, do not issue the token or issue one introspection evaluates inactive per policy.
- Place **fencing tokens/versions** on long-running token issuance requests.
- Block new requests entering the token endpoint as soon as client disabled is committed on the authoritative source.
- Test cases where issuance and revocation occur **concurrently across regions**.

### Property to verify

**Strong invariant:**

```text
If disable(client) is committed at time T,
no token granted under a pre-disable authorization state
may become usable after T, according to the declared policy.
```

Achieving that property requires more than "read client state before issuing." You must identify the **linearization point** for disablement, issuance, and introspection. In eventually consistent systems, you may have to accept a published propagation window, or change architecture for stronger guarantees.

## 15. Introspection of opaque tokens after client revocation

Suppose an access token `T` expires at 10:30 yet client `orders-web` is disabled at 10:05.

RS sends:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <resource-server-credential>
Content-Type: application/x-www-form-urlencoded

token=opq_9Lq...&token_type_hint=access_token
```

If the AS policy is **disabling client invalidates live tokens**, the AS must evaluate client state/grant/revocation epoch and can return:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

RS rejects the protected request. **`active:false` does not let the RS know for certain the reason is "client disabled"**. Per RFC 7662, negative responses normally disclose no token info or reasons, helping prevent token probing.

### What if the AS only blocks issuance?

An AS can implement client disablement solely to reject **new token requests**, while old access tokens stay active until `exp`. Then introspection can continue returning `active:true` for old tokens.

**Never tacitly assume the two models are equivalent.** Systems must define policies and test end-to-end. If client revocation requires blocking access immediately, **issuance-only does not satisfy it**.

### What must the AS check before returning active?

A sample policy:

```text
active =
    token_exists
    AND token_not_expired
    AND token_not_revoked
    AND grant_not_revoked
    AND client_allowed_to_continue_using_existing_tokens
    AND introspection_caller_authorized_for_token
```

Even if the AS returns `active:true`, the RS must still verify **issuer, audience, scope, tenant, and data permissions**. If the token has a sender constraint, the RS must also check proof/binding.

### DB/AS errors must never return a fake `active:true`

If the AS cannot read client state due to a database timeout, it **does not know whether the client is disabled**. It must follow a safe error policy, never returning active by default. When the RS fails to obtain a reliable conclusion and no valid cache remains, **do not authorize**.

## 16. Introspection cache: why doesn't client revocation take effect immediately at the RS?

An RS may cache `active:true` responses for tokens of a recently disabled client. This creates a **window accepting old tokens**, similar to access token revocation.

```text
10:00:00  RS introspect token T -> active:true
10:00:00  RS cache metadata 30 giây
10:00:08  AS disable client C, token T thuộc C
10:00:15  RS nhận request với T và dùng cache cũ -> có thể cho phép
10:00:30  Cache hết TTL
10:00:31  RS introspect T -> active:false
```

In the example, from disablement until the RS sees the new result there is a **roughly 23-second window** without an invalidation mechanism. With multi-region AS replication lag, the time can be longer.

### How should cache TTL be bounded?

If reliable `exp` is published by the AS:

```text
positive_cache_ttl =
  max(0, min(
    policy_max_ttl,
    exp - now - safety_margin
  ))
```

TTL must never exceed `exp`; for client revocation requirements with short SLOs, `policy_max_ttl` must also be short or backed by reliable event invalidation.

If the response lacks `exp`, the RS must follow contract and conservative TTLs, never assuming the token has a long lifetime. Never use cached state past its default TTL when the AS errors.

### Cache keys must be properly partitioned

A cache entry should not be shared across issuers/tenants or RSs. A reference key:

```text
cache_key = HMAC(
  cache_secret,
  encode_unambiguously(
    opaque_token,
    trusted_issuer,
    rs_identity,
    tenant,
    audience,
    policy_version
  )
)
```

Do not log raw tokens in metric labels. If an AS returns different metadata depending on **introspection caller**, caches for RS-A must never be reused arbitrarily at RS-B.

### Do invalidation events replace the state source?

No. Events help the RS **purge caches or update policies** faster. They require:

- Event source authentication and publish/subscribe permission restrictions.
- Idempotency and ordering/versioning (monotonic sequence/epoch).
- Retries, DLQs, replay after outages.
- Handling lost events and cache misses via authoritative introspection.
- Avoiding overly broad invalidations triggering introspection storms without rate limiting.

**An event bus must not be used as proof allowing** a token if the authoritative source has not confirmed.

## 17. Whole-client revocation in multi-region systems and eventual consistency

An organization runs multiple AS instances, replicated token stores, gateways, and RSs. Disabling a client in region A does not guarantee region B receives the state instantaneously.

```mermaid
flowchart TD
    O["Admin disable client C"] --> A["AS region A: commit DISABLED/epoch++"]
    A --> E["Reliable outbox/event"]
    A --> D["Replicated token/client store"]
    E --> R1["RS region A: invalidate cache"]
    E --> R2["RS region B: invalidate cache"]
    D --> B["AS region B: introspection/issuance"]
    B --> Q{"State mới đã hiển thị?"}
    Q -- Có --> F["Không cấp token mới / inactive theo policy"]
    Q -- Chưa --> G["Nguy cơ issuance hoặc active response stale"]
```

### Timestamps to measure

| Milestone | Meaning |
|---|---|
| `t_disable_requested` | Authorized actor requests disablement |
| `t_disable_committed` | Client state disabled at authoritative source |
| `t_token_issuance_blocked_all_regions` | All token issuance paths stop minting for the client |
| `t_refresh_grants_revoked` | Grants/refresh tokens needing invalidation are marked |
| `t_access_tokens_inactive_at_AS` | All necessary ASs return inactive for affected tokens |
| `t_rs_cache_invalidated` | RS caches no longer hold old evidence |
| `t_rs_denies_access` | Requests with client's tokens are no longer allowed by RSs |
| `t_audit_complete` | Full work evidence and impact confirmation recorded |

Do not equate **admin API returned success** with `t_rs_denies_access`. SLOs must explicitly state whether measuring **blocking new token issuance**, **introspection status**, or **actual API calling ability**.

### A reference metric

```text
client_revocation_enforcement_delay =
    t_rs_denies_access - t_disable_committed
```

The metric is only meaningful if there is a way to measure across relevant RSs. A request rejected due to **AS outage/unknown** can make metrics look better yet does not prove RS knew the client was disabled; distinguish that outcome from `verified_inactive`.

## 18. Scope, audience, and tenant when revoking a client

One client can be issued tokens for multiple Resource Servers, with different scopes and audiences. Revocation scope must be defined explicitly.

Example:

| Client | Audience | Scope | Context |
|---|---|---|---|
| `orders-web` | Orders API | `orders:read` | Read orders |
| `orders-web` | Billing API | `invoices:read` | View invoices |
| `inventory-worker` | Inventory API | `inventory:write` | Sync inventory |
| `partner-shipper` | Shipment API | `shipments:update` | Update shipments |

If client `orders-web` leaked credentials and its entire grant risks abuse, you may need to revoke **all tokens for both Orders and Billing APIs**. If only one audience was wrongly granted permissions, design **per-resource/grant/token-family revocation** to avoid disrupting unrelated tokens.

### Tenant isolation

Suppose the same display client name exists in two tenants:

```text
tenant-a / orders-web
tenant-b / orders-web
```

Never rely on display names to revoke the wrong tenant. Client IDs can be AS-global unique or namespaced by issuer/tenant, depending on the product. The admin API must identify the **exact issuer + client ID + tenant** from a trusted source and check operator permissions.

Never allow tenant A users to disable tenant B clients by editing `tenant_id` in the request.

### Scope must not be used as proof the client is still active

A token with `scope=orders:read` and `aud=Orders API` must still be rejected if AS state/policy verified the client is disabled and tokens cascaded to invalidation. **Scope and audience are authorization conditions, not substitutes for revocation state.**

## 19. Refresh token families and grants when a client is revoked

A confidential client can receive **refresh tokens** to mint new access tokens. When disabling a client, blocking refreshes is usually an essential part.

Example token lineage:

```text
Grant G
  client_id = orders-web
  user = user-123
  refresh token family F
    RT1 --rotate--> RT2 --rotate--> RT3
    RT1 (spent)
    RT2 (spent)
    RT3 (current)
  access tokens:
    AT1, AT2, AT3
```

When a client is compromised, a policy may:

- Revoke **grant G**.
- Revoke **the entire family F**, not just RT3.
- Block the token endpoint from issuing new refresh/access tokens for the client.
- Revoke live access tokens AT1–AT3 if policy requires.
- Verify RSs no longer accept them after propagation.

**Revoking only RT3 does not guarantee live access tokens AT1–AT3 become inactive.** Conversely, revoking only one access token does not stop the client from using a still-valid refresh token to mint new ones.

### What if a refresh token was reused?

If the AS detects reuse of an already rotated refresh token (e.g., RT1 reused), it can apply a policy to **revoke the token family** and force reauthorization. This is a signal of token compromise, yet **does not necessarily prove the entire client registration was breached**. Systems should investigate scope before bulk-disabling.

### Consent revocation

Canceling consent/grant for **one user with one client** is narrower than disabling the client registration. When a user withdraws an app's permission, the AS should block refreshes/grants and handle related tokens per policy. Do not by default affect other users of the same client.

## 20. Do self-contained JWTs and opaque tokens differ on client revocation?

### Opaque access tokens

- RS normally introspects via AS or uses unexpired caches.
- AS can reference **client state/grant status** when computing `active`.
- Revoking a client can invalidate tokens in bulk via a single policy check at the AS **without updating individual tokens**, provided the design has proper links and consistency.
- Caching and replication create real lag before RSs reject.

### JWT access tokens

- RS can verify signatures, `iss`, `aud`, `exp`, `nbf`, and scopes **locally**, without calling the AS every request.
- **A JWT with a valid signature and unexpired `exp` does not automatically know client registration was disabled.**
- To revoke before `exp`, systems need extra mechanisms: introspection/denylist, token version/epoch checked at RS, reliable push invalidation, short lifetimes, or gateway policies.
- If only client issuance is blocked, old JWTs may keep getting accepted until `exp`.

| Aspect | Opaque + introspection | Offline-verified JWT |
|---|---|---|
| Block new tokens | AS checks client state | AS must also check client state |
| Block refresh/grant | AS token/grant store | AS token/grant store |
| Old tokens active when client disabled? | Depends on AS introspection policy and cache | May stay accepted if relying only on signature and `exp` |
| Early revocation before expiry | Usually favorable if AS holds state and RS re-queries | Needs extra state mechanisms for rapid effect |
| Caching creates stale window | Yes, introspection cache | May have policy/version/denylist caches |
| RS still checks scope/audience/ACL? | Yes | Yes |

**The opaque format does not automatically guarantee instant revocation.** "Capable of online introspection" differs from "every RS introspects every request and all ASs are instantaneously consistent."

## 21. HTTP errors must be distinguished by where they occur

When disabling a client, at least three groups of requests are affected.

### A. Client calls token endpoint

If a confidential client uses a revoked credential:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <old-client-secret>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials
```

The AS can return:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="oauth-token"
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_client"}
```

If the client **authenticated validly** yet policy disallows using the grant, an error like `unauthorized_client` may fit. Code selection follows RFC 6749 and AS design, without leaking overly detailed internal state.

### B. Client calls Resource Server with an inactive token

```http
GET /orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_9Lq...
```

After introspection `active:false`, the RS typically returns:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
```

No need to return a body saying "client orders-web was revoked by Security Team at..." for any invalid bearer token.

### C. RS cannot verify because AS failed

If the AS times out or returns HTTP 5xx and the RS has no valid cache, the outcome is **insufficient evidence**:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{"error":"authentication_dependency_unavailable"}
```

**Never return `invalid_token` with certainty** when lacking a conclusion from the AS. Fail closed means not granting access, yet still separating verification errors from revoked tokens.

### Summary table

| Event | Responding component | Usually appropriate code |
|---|---|---|
| Wrong/disabled secret | AS token endpoint | `invalid_client`, typically 401 when using HTTP auth |
| Client disallowed from grant type | AS token endpoint | `unauthorized_client` |
| Refresh token/grant revoked | AS token endpoint | `invalid_grant` when appropriate |
| Access token already inactive | RS | 401 `invalid_token` |
| Active token lacking scope | RS | 403 `insufficient_scope` |
| Active token lacking record permission | RS | 403 or 404 per policy |
| AS introspection unavailable | RS | 503/equivalent dependency error |
| Admin lacks permission to disable client | Management API | 403 per management contract |
| Admin re-sends disable with same operation ID | Management API | Idempotent status/result per contract |

## 22. A special case: does "disable client" also block `client_credentials`?

**Yes, if the token endpoint enforces client state per policy.** Yet remember authorization code and client credentials grants have distinct traits:

- **Authorization code grant:** the client can hold many users' authorization grants; must block token exchange and related refresh tokens, and consider old tokens of multiple users.
- **Client credentials grant:** tokens usually represent the client's service principal. Disabling the client can impact all batch jobs and service-to-service calls.
- **Device grant/extension grants** when supported by the AS: all related token-issuing endpoints must be in scope; do not block only `/token` on one path while another grant endpoint ignores state.
- **Public clients:** cannot rely on client secrets to block; AS must manage registration/grants and PKCE policies.

### What happens to a running batch job?

Suppose `inventory-worker` fetched an access token at 10:00, is disabled at 10:03, and the token expires at 10:10. If the AS only blocks new tokens, the batch may keep using the old token until 10:10. If policy demands **immediate access cutoff**, invalidate old tokens at the AS/RS; the job must handle 401 and halt protected operations.

Never let a worker self-extend `exp` or fetch another token from a broader-privileged client ID to "bypass" the disablement decision.

## 23. Enforcing client blocks at the RS: when needed, when dangerous?

The AS can invalidate all access tokens of a client via introspection. Yet for urgent demands and long RS caches, an org may need an additional **deny policy at the RS/gateway**.

Example internal deny list:

```yaml
client_deny_policy:
  trusted_issuer: "https://auth.example.com"
  client_ids:
    - "partner-shipper"
  applies_to_audiences:
    - "https://api.example.com/shipments"
  effective_from: "2026-12-05T03:00:00Z"
  policy_version: 42
```

**Only use verified client ID metadata.** Never trust a caller-sent `X-Client-Id` header or arbitrary body fields to bypass policy.

### Advantages and limitations

**Advantage:** Can block access faster than waiting out introspection TTL if gateways/RSs update promptly. Helps address urgent compromise scenarios.

**Limitations:**

- RSs must receive policy/version on time and prevent staleness.
- Multi-issuer systems can have colliding `client_id`s. Deny keys should bind **issuer + client ID + tenant/audience when needed**.
- Never treat stale cached metadata missing `client_id` as the client not being in the denylist.
- An RS deny policy does not by itself stop the AS from continuing to issue tokens.
- A missed event can cause inconsistent blocking.
- Admins can accidentally block too broadly and cause outages.

**Treat deny policies as an additional defense layer**, not a replacement for AS state sources and issuance/grant controls.

## 24. Securing revocation and client management endpoints

An API that disables clients has huge blast radius. If attackers can call it with arbitrary client IDs, the system is vulnerable to widespread **denial of service**.

### Protection requirements

| Control | Purpose |
|---|---|
| **Admin/workload authentication** | Know who requests the operation |
| **RBAC/ABAC by tenant and client** | Prevent operators from revoking out-of-scope clients |
| **Approval or four-eyes on sensitive targets** | Curb accidental/malicious operations |
| **Idempotency key/operation ID** | Retries cause no unwanted actions |
| **Secret-free auditing** | Investigate who, when, why, and scope |
| **Rate limiting and anti-abuse** | Prevent revoke/disable spam |
| **Controlled change windows and emergency overrides** | Balance security and availability |
| **Trusted client registry lookup** | Never rely on display names or caller inputs |
| **Never leak token state to unauthorized callers** | Prevent enumeration and metadata disclosure |
| **Anti-CSRF on browser-based consoles** | Stop revocation requests triggered by external pages |

### Client self-revocation permissions differ from admin permissions

An OAuth client permitted to call RFC 7009 to revoke its own tokens **should not by default have permission to disable its entire client registration or another tenant's clients**. The two APIs must have separate roles/scopes and authentication channels.

### Do not abuse client credentials as admin keys

If `client_secret` leaks, attackers can impersonate the client on certain endpoints. Thus **never let that credential alone hold authority to disable all other clients** or read/change broadly authoritative registration management tokens.

## 25. Reference management API model

Below is an **illustrative internal interface**, not RFC 7009 or RFC 7592.

```http
POST /admin/oauth-clients/orders-web/disable HTTP/1.1
Host: admin.auth.example.com
Authorization: Bearer <admin-access-token-with-explicit-permission>
Idempotency-Key: disable-orders-web-incident-238
Content-Type: application/json

{
  "reason_code": "credential_compromise",
  "tenant_id": "tenant-a",
  "revocation_policy": "ISSUANCE_GRANTS_AND_ACCESS_TOKENS",
  "operator_ticket": "SEC-238"
}
```

The admin service must **verify permissions** of the admin token against issuer/audience/scope/tenant/role, verify the target client, require approvals when appropriate, and avoid raw credentials in bodies/logs.

Illustrative response:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store

{
  "operation_id": "disable-op-238",
  "client_id": "orders-web",
  "client_state": "DISABLED",
  "issuance_block": "committed",
  "grants": "pending",
  "access_tokens": "pending",
  "rs_propagation": "pending"
}
```

Choose **202 Accepted** if asynchronous processing exists; **200 OK** or another code may fit synchronous work per contract. Never claim all RSs invalidated tokens merely because the admin server accepted the command.

### Status API needs per-layer outcomes

```json
{
  "operation_id": "disable-op-238",
  "client_id": "orders-web",
  "issuance_block": "completed",
  "refresh_grants_revoked": "completed",
  "access_token_policy": "completed_at_authoritative_store",
  "rs_invalidation": "partial",
  "last_verified_at": "2026-12-05T03:00:31Z"
}
```

If RS invalidation is partial, the workflow needs retries/escalation and **clear reporting of missing assurance levels**.

## 26. Pseudocode for AS: checking client state before issuing tokens

The AS's goal is not issuing tokens to disabled clients, while preserving consistency when admins act concurrently.

```text
issue_access_token(request):
    client = authenticate_or_identify_client_according_to_grant(request)

    if client is unknown:
        return INVALID_CLIENT_OR_REQUEST

    grant = validate_grant_and_bound_client(request, client)
    if grant invalid:
        return INVALID_GRANT_OR_CLIENT_POLICY_ERROR

    # Kiểm tra trạng thái từ nguồn có thẩm quyền.
    current_client = load_client_with_consistency_guarantee(client.id)

    if current_client.state != ACTIVE:
        return CLIENT_NOT_PERMITTED

    authorized_scope = evaluate_granted_scopes(
        grant, request.scope, client.allowed_scopes
    )
    audience = verify_allowed_resource(request, current_client, grant)

    # Tại điểm commit, kiểm tra version/epoch để chặn race disable.
    transaction:
        assert_client_state_and_epoch_still_active(current_client)
        assert_grant_is_still_active(grant)
        token_record = create_token_record(
            client_id=current_client.id,
            grant_id=grant.id,
            client_epoch_at_issue=current_client.revocation_epoch,
            scope=authorized_scope,
            audience=audience,
            expires_at=bounded_expiration()
        )
        commit(token_record)

    return opaque_access_token_once_to_authorized_client()
```

The functions are **pseudocode**, offering no atomicity guarantee if distributed DBs/ASs lack corresponding transactions. Commit points, client permissions, and token issuance consistency must be established by concrete design.

### A mistake to avoid

```text
if client_secret_correct:
    issue_token()  # Bỏ qua client.state, grant, scope, audience
```

Successful client authentication proves only valid credentials, **not that the client is still permitted to operate** or eligible for every permission.

## 27. Pseudocode for AS: introspection per client policy

RS receives an opaque token, AS looks up fingerprint:

```text
introspect(token, authenticated_rs):
    authorize_introspection_caller(authenticated_rs)

    token_record = token_store.lookup_hmac(token)

    if lookup_unavailable:
        return SERVICE_DEPENDENCY_ERROR

    if token_record absent:
        return {"active": false}

    client = load_client_authoritatively(token_record.client_id)
    grant = load_grant_if_required(token_record.grant_id)

    if client_or_grant_store_unavailable:
        return SERVICE_DEPENDENCY_ERROR

    if token_record.expired or token_record.revoked:
        return {"active": false}

    if client.state != ACTIVE:
        return {"active": false}  # Nếu disable có hiệu lực trên access tokens

    if epoch_policy_enabled:
        if token_record.client_epoch_at_issue != client.revocation_epoch:
            return {"active": false}

    if grant_revoked_or_caller_not_authorized_for_token(grant, authenticated_rs):
        return {"active": false}

    return {
        "active": true,
        "client_id": token_record.client_id,
        "scope": authorized_scope_for_rs(token_record, authenticated_rs),
        "aud": authorized_audience_for_rs(token_record, authenticated_rs),
        "iss": trusted_issuer,
        "exp": token_record.expires_at
    }
```

RFC 7662 does not mandate every AS follow this exact approach. Yet if the system claims disabling a client invalidates issued tokens, **there must be a verification/evaluation path that genuinely blocks those tokens**.

### Introspection response missing metadata

`{"active":true}` can be valid per RFC 7662, yet if the RS needs scope/audience to authorize and has no equivalent data source, **do not authorize automatically**. Client revocation does not exempt verifying scope/audience and ACLs.

## 28. Pseudocode for RS: fail closed and preventing stale caches

```text
authorize_resource_request(request):
    token = parse_valid_bearer(request)
    if token missing_or_invalid_syntax:
        return UNAUTHORIZED_OR_INVALID_REQUEST

    context = trusted_issuer_and_resource_configuration(request.route)
    info = cache.get_if_valid(token, context)

    if info missing:
        try:
            info = call_authenticated_introspection(token, context)
        except TimeoutOrProtocolError:
            return SERVICE_UNAVAILABLE_AND_NO_BUSINESS_ACCESS

    if info.active is not boolean true:
        return INVALID_TOKEN

    if info.exp exists and current_time() >= info.exp:
        return INVALID_TOKEN

    if not issuer_tenant_audience_are_trusted(info, context):
        return DENY_WRONG_TRUST_OR_RESOURCE

    if emergency_client_deny_policy_enabled:
        if verified_client_identity_is_denied(info.client_id, context):
            return INVALID_TOKEN_OR_POLICY_DENIAL

    if not required_scope_is_granted(info.scope, request):
        return INSUFFICIENT_SCOPE

    if not resource_acl_allows(info, request.resource):
        return RESOURCE_FORBIDDEN

    return ALLOW
```

**Never call a fresh introspection endpoint taken from a sender-supplied token/header.** RS queries only ASs from trusted configuration. When AS errors, RS **never infers the token active**, even for a previously known client ID.

## 29. Incident management: stolen client secret

A playbook for a confidential client suspected of secret exposure:

### Phase 1 — Containment

1. Identify **issuer, client ID, tenant, owner, grant types, audiences** from authoritative registry.
2. Gather anomalous events: token issuance, IP/workload, time window, refreshes, unusual scopes.
3. Assess whether secret leaked via code, CI logs, backups, endpoints, or compromised hosts.
4. Decide whether to **disable the whole client** or do targeted credential/grant revocation.

### Phase 2 — Stop exploitation

1. Invalidate exposed secret/key/cert or disable client immediately per risk level.
2. Verify token endpoint **issues no new tokens** from old credentials.
3. Revoke related refresh tokens/grants to stop permission extension.
4. Invalidate live opaque access tokens if policy requires.
5. Invalidate RS caches or push emergency deny policies for sensitive scopes.

### Phase 3 — Verify and recover

1. Verify at **every AS region** and critical RS.
2. Run integration tests with old tokens/credentials in a controlled environment.
3. Confirm no new requests are authorized past the revocation SLO.
4. Issue new credentials, update workloads, and monitor.
5. Re-enable the client only after confirming the leak vector is resolved.
6. Store incident timeline, reasons, approvals, and evidence without logging raw tokens.

**Never use compromised credentials to run a public test suite** that might write tokens/secrets into other system logs. Use controlled test tokens or redacted event data.

## 30. Offboarding partners and machine-to-machine clients

Suppose shipping partner `partner-shipper` uses client credentials, scope `shipments:update`, audience Shipment API.

### Planned revocation

- Agree on access termination time with the partner.
- At effective time, AS blocks client credentials grant and refreshes if any.
- Revoke issued access tokens when policy requires.
- Verify Shipment API stops accepting old tokens past the committed deadline.
- Do not purge client/transaction audits prematurely if reconciliation is needed.
- Remove credentials, certs, endpoint subscriptions, and other **non-OAuth** operational permissions on schedule.

### In-flight work scenario

A shipment update command starts before disablement yet commits afterward. The system must have a policy on **when permissions are checked** (at request start, before commit, or long-job checkpoints). Never assume running batches auto-terminate at the exact microsecond of disablement.

### Avoid causing out-of-scope outages

Do not use display name `partner` to revoke all clients of all tenants. Identify **exact issuer/client ID**, affected audiences/tenants, and grants; provide a *scope-preview-only* preview or dry-run before serious admin actions, without substituting for the real disable step.

## 31. Restoring a client after disablement

Reactivating a client is a security operation, not simply flipping `DISABLED` to `ACTIVE`.

Considerations:

| Question | Rule |
|---|---|
| Were old client credentials leaked? | Never reuse compromised secrets |
| Are old grants/consents still valid? | May require reauthorization |
| Were refresh token families revoked? | Never resurrect revoked token families |
| Were old access tokens inactive via epoch? | Do not auto-restore by setting state ACTIVE if policy demands permanent revocation |
| Did client scopes/audiences change? | Review as a permission change |
| Did tenant/owner change? | Re-verify admin rights and principal mapping |
| Are tokens sitting in stale RS caches? | Assess invalidation and freshness on enable |
| Are audit and approval recorded? | Save complete event and restoration reason |

### Crucial point: preventing "token resurrection"

If a system evaluates only:

```text
active = token.active AND client.state == ACTIVE
```

then after disabling and re-enabling, an **unexpired and unrevoked** token can become accepted again. That can be a **security bug** if disablement was meant to permanently revoke old tokens.

Solutions like **revocation epochs**, permanent token/grant revocation, or policy-driven epoch/token binding ensure tokens issued before disablement **do not automatically revive** when the client is turned back on.

## 32. Impact on users, consent, and logout

An OAuth client can have thousands of authorizing users. When revoking the whole client:

- Users may receive 401 from APIs and need a clear message like "app is no longer authorized to connect," rather than endless re-login prompts.
- **End-user sessions** at the IdP may remain; disabling an OAuth client **does not automatically log users out of all other apps**.
- Individual user grants/consents may need cancellation per policy and retention.
- A disabled app's BFF session cookie might remain in browsers, yet the BFF **should not use revoked tokens/grants**.
- If immediate session cutoff at the BFF is needed, **invalidate sessions server-side**, not just deleting cookies.
- Do not confuse `client disabled` with `user account disabled` or `device session revoked`.

### Impact scope that must be communicated

Example internal operational notice:

```text
Client: orders-web (issuer auth.example.com, tenant-a)
Effective: 2026-12-05 10:00 UTC
Token issuance: blocked
Refresh grants: revoked
Existing access tokens: inactive at AS; RS propagation measured separately
User sessions: BFF-owned sessions disabled by application workflow
Other applications/IdP login sessions: unaffected unless separately specified
```

This is an **informational template**, not proof that steps have finished in a specific system.

## 33. Logging, metrics, and client revocation SLOs

For sound operations, make **blocking token issuance** visibly distinct from **blocking token usage**.

| Metric | Meaning |
|---|---|
| `client_disable_operation_total` | Count of disable commands, by reason and result |
| `client_disable_commit_latency` | Time to write authoritative client state |
| `token_issuance_denied_disabled_client_total` | Token issuance requests blocked due to client state |
| `refresh_grant_revoked_total` | Count of invalidated grants/refresh token families |
| `access_token_revocation_total` | Count of revoked access tokens/policies |
| `introspection_inactive_due_to_client_total` | **AS-internal** stat when inactive due to client state |
| `rs_client_deny_policy_hit_total` | RS requests blocked by emergency deny policy |
| `introspection_cache_invalidation_lag` | Event delivery lag to RS caches |
| `client_revocation_enforcement_delay` | Lag until RS stops authorizing per target |
| `client_revocation_partial_failure_total` | Incomplete cascade/invalidation steps |
| `as_replication_lag` | Cross-region update lag |
| `introspection_unknown_total` | Tokens unverifiable due to timeout/5xx/schema |
| `client_reenable_total` | Track risky reactivation operations |

**Never use raw access/refresh tokens as metric labels**, never write client secrets, private keys, registration access tokens, or `Authorization` headers to logs. For correlation, use **operation IDs, issuers, authorized-scope client IDs**, and safe token fingerprints/HMACs.

### Two distinct SLOs

**Issuance SLO:** after admin disablement commits, no new tokens are issued within the committed window.

**Enforcement SLO:** after disablement commits, relevant RSs stop authorizing old tokens within the committed window.

The two SLOs can differ due to **AS replication, positive cache TTL, and event propagation**. Do not advertise "instant revocation" if reality uses a 60-second cache TTL without invalidation.

## 34. Common mistakes when revoking a client

| Mistake | Why it is wrong | Remediation |
|---|---|---|
| "RFC 7009 has a `revoke-client_id` command." | RFC 7009 revokes **tokens** | Use an appropriate management API to disable clients |
| "Changing the secret makes all old access tokens inactive." | AS credentials and RS tokens are two objects | Revoke tokens/grants per policy |
| "Deleting registration guarantees RSs stop accepting tokens." | RS caches/offline JWTs can keep allowing | Verify AS/RS, invalidation, and SLO |
| "Just mark client disabled in DB." | Token issuance/introspection might not read client state | Wire state checks into real execution paths |
| "Introspection `active:true` despite disabled client still allowed." | Violates policy if disablement must invalidate tokens | Fix predicate and cache/invalidation |
| "`active:false` proves the client was just revoked." | RFC 7662 requires no reason | Do not infer cause from negative response |
| "Deleting one refresh token revokes the whole grant." | Cascade depends on AS/policy | Explicitly define token family/grant revocation |
| "Disable public client by changing embedded app secret." | Public clients hold no trusted secret | Block registration/grants/tokens |
| "Blocking issuance stopped API access." | Live tokens may keep getting accepted by RSs | Implement L2/L3 and measure enforcement |
| "RS caches will automatically learn client disablement." | Positive caches hold old results | TTL/invalidation, short caches for high risk |
| "On AS timeout, treat token as active." | Fail-open | Do not authorize without evidence |
| "On AS timeout, always say token is revoked." | No conclusion exists | Classify dependency errors, fail closed |
| "Use browser-declared `client_id` to check denylist." | Unverified client ID can be spoofed | Use trusted token/issuer metadata |
| "Tenants sharing client name -> revoke all." | Causes cross-tenant outages | Identify issuer, client ID, and tenant |
| "Re-enabling client allows old tokens back." | Can resurrect pre-revoke tokens | Irreversible epoch/grant revocation per policy |
| "Admin API HTTP 200 means all regions done." | Async saga/events may be pending | Return per-stage status, measure lag |
| "Client credentials grant has no user so no revoke needed." | Service tokens still access resources | Manage scope/audience/token state fully |
| "Delete audits immediately when client disabled." | Loses investigation/compliance evidence | Controlled retention, data minimization |
| "Opaque tokens cannot replay if DB stores only fingerprints." | Bearer tokens stolen from clients/logs still replay | Protect bearers, TTL, scope, sender constraints if supported |

## 35. Layered client revocation test suite

Use **fake clocks, test state sources, and multiple simulated RSs** to measure boundaries. For each rejected case, assert **no unauthorized tokens issued** and **no API side effects executed**.

| # | Scenario | Expected result |
|---:|---|---|
| 1 | `ACTIVE` client, valid secret, permitted scope/resource | AS can issue tokens per grant |
| 2 | `DISABLED` client, valid secret | AS issues no new tokens |
| 3 | `SUSPENDED` client, valid `private_key_jwt` | AS issues no new tokens |
| 4 | `DISABLED` public client with valid `client_id`/PKCE | AS issues no tokens |
| 5 | Token request started before disable, committed after | No **usable** token after disable point per policy |
| 6 | Client credentials grant disabled | New requests blocked |
| 7 | Authorization code issued before disable, exchanged after | AS rejects token exchange per policy |
| 8 | Unexpired refresh token while client disabled | AS rejects refresh |
| 9 | Client A's refresh token sent by client B | AS issues no tokens |
| 10 | Revoke refresh token RT3 in family, policy revokes whole family | RT1/RT2/RT3 cannot be reused |
| 11 | Revoke refresh only, access token live, non-cascading policy | Test confirms actual scope, does not assume inactive |
| 12 | Disable client with access-token cascade policy | Fresh introspection returns `active:false` |
| 13 | Client disabled yet token record stays `ACTIVE` | AS still returns inactive if policy requires |
| 14 | Client re-enabled after disablement | Old tokens do not revive if epoch/policy forbids |
| 15 | AS returns `active:false` without reason | RS rejects, does not fabricate "client revoked" |
| 16 | RS unexpired positive cache after disable | Measure real stale window and policy |
| 17 | RS receives right-version invalidation | Token/client context cache evicted |
| 18 | RS receives duplicate event | Idempotent, no errors |
| 19 | RS receives old event after new event | Does not roll back policy version |
| 20 | RS misses event yet cache TTL expires | Fresh introspection detects inactive |
| 21 | RS cache TTL expires and AS times out | Fail closed, never use stale |
| 22 | AS DB read of client state times out | Never return active by default |
| 23 | AS region B replica stale | Test catches issuance/introspection inconsistency |
| 24 | RS cache key missing issuer/tenant | Test catches cross-context reuse |
| 25 | Admin lacks disable permission | Management API rejects and records audit |
| 26 | Tenant A tries to disable tenant B client | Cross-tenant rejection |
| 27 | Admin request missing CSRF token on browser console | Rejected per policy |
| 28 | Retry with same idempotency key | No out-of-scope action triggered; returns existing operation |
| 29 | Management API reports `partial` | Must not display as "fully completed" |
| 30 | RFC 7009 revokes nonexistent token | HTTP 200 per protocol, no token existence leak |
| 31 | RFC 7009 sends wrong `token_type_hint` | AS does not skip valid token solely due to hint |
| 32 | Client A tries to revoke token belonging to client B | AS blocks per client ownership/authorization |
| 33 | Public client knowing only client ID tries deleting registration | Insufficient admin authority |
| 34 | Registration access token lacks DELETE permission | RFC 7592/management API rejects |
| 35 | Registration deleted successfully yet token cache remains live | Test shows separate cascade/invalidation needed |
| 36 | `private_key_jwt` signed by withdrawn key | AS does not authenticate client |
| 37 | mTLS cert invalidated at AS | Token requests fail with old cert; check token binding separately |
| 38 | Old client secret rotated and transition window ended | `invalid_client` per policy |
| 39 | Active token lacking scope | RS rejects `insufficient_scope` |
| 40 | Active token with wrong audience | RS rejects |
| 41 | Active token right scope/audience yet principal wrong tenant | RS rejects ACL |
| 42 | Offline JWT still within `exp` after disable | Confirms additional deny/state mechanism needed |
| 43 | Token from different issuer sharing `client_id` | Deny policy does not apply to wrong issuer |
| 44 | Resource Server reads caller-spoofed `X-Client-Id` | Never used as trusted identity |
| 45 | User revokes their own consent | Does not disable entire client for other users |
| 46 | One device loses refresh token | Revoke grant/family for right device, avoid breaking whole app needlessly |
| 47 | BFF session revoked while AS token remains valid | BFF blocks session; RS state checked separately |
| 48 | Token already past `exp` before disable time | Never accepted even while cascade pending |
| 49 | Admin enables after tokens already revoked | Old tokens/grants do not revive violating policy |
| 50 | Raw bearer token appears in admin/AS/RS logs | Tests/audits catch and redact |
| 51 | Disable command repeated by queue retry | State/event/epoch idempotent |
| 52 | AS outage causes partial cascade saga | Clear partial outcome, retries and escalation |
| 53 | Sender-constrained token called missing proof | RS rejects even if AS has not revoked |
| 54 | Service batch starts before disable, finishes after | Enforces checkpoint/revalidation per policy |
| 55 | New issuer/AS added without updating client block policy | Config test prevents multi-AS bypass |

### Sample Given–When–Then

```text
Given:
  Issuer https://auth.example.com has client orders-web
  Client orders-web has one opaque access token T (not expired)
  Orders API trusts this issuer and requires orders:read
  Client disable policy invalidates existing access tokens

When:
  Security operator disables orders-web
  AS commits client DISABLED and increments token revocation epoch
  Resource Server next revalidates T after cache invalidation

Then:
  AS introspection returns active:false
  Orders API rejects T with 401 invalid_token
  No protected order data is returned or modified
  AS refuses subsequent token issuance/refresh for orders-web
  Audit records operation ID and outcomes without raw T
```

This is a test of **one chosen policy**, not proof every AS in the wild has the same default cascade. When the contract blocks issuance only, expected behavior differs and must be clearly stated.

## 36. Self-check questions

**Question 1.** AS disables `client_id=orders-web`. Are all already issued access tokens guaranteed to be immediately rejected by every RS?

**Answer:** No. That depends on AS policy, grant/token state updates, introspection, and RS caches. Blocking only new tokens is insufficient to stop old access tokens.

**Question 2.** Does RFC 7009 allow passing `client_id` into the `token` parameter to delete a client registration?

**Answer:** No. RFC 7009 revokes tokens submitted to the revocation endpoint; client registration management is a separate process, potentially using RFC 7592 when supported by the AS or a dedicated admin API.

**Question 3.** Does invalidating a client secret make already issued bearer tokens unreplayable?

**Answer:** Not automatically. Client secrets are used at the AS; bearer access tokens are used at the RS. You must revoke tokens/grants or have sender constraints/separate RS policies.

**Question 4.** AS returns introspection `{"active":false}`. Can RS know for certain the client registration was deleted?

**Answer:** No. False can stem from token expiration, revocation, nonexistence, or introspection permissions. RS must reject without guessing causes.

**Question 5.** Client is already disabled yet RS keeps an `active:true` cache for 20 seconds. What must be done to cut access quickly?

**Answer:** Shrink TTL/invalidate caches and optionally apply verified deny policies at RS/gateway, while AS invalidates tokens/grants and maintains consistency. Do not rely on caches to notice events themselves.

**Question 6.** If AS times out while RS checks a token of a recently disabled client, should RS return `active:true` to avoid impacting users?

**Answer:** No. RS lacks a fresh decision and must fail closed without valid cache evidence, classifying dependency errors instead of labeling tokens revoked.

**Question 7.** A mobile app shares the same client ID across millions of devices. Should losing one phone disable the entire client?

**Answer:** Usually not if only one device/grant is affected. Revoke the appropriately scoped grant/refresh family/session, unless the incident shows the entire app or registration was compromised.

**Question 8.** Once a client is switched from `DISABLED` back to `ACTIVE`, should unexpired old tokens automatically resume working?

**Answer:** No if the disable policy permanently revoked old tokens. Use token/grant revocation or epochs to prevent access token "resurrection."

**Question 9.** Offline JWT has a valid signature and future `exp`. Its issuing client was just disabled. Does RS know immediately?

**Answer:** Not via offline JWT checks alone. Client deny/version checks, introspection, or extra state/invalidation mechanisms are required if early revocation is needed.

**Question 10.** Why does "client registration deletion succeeded" differ from "client revocation complete"?

**Answer:** Registration management is only one layer. Refresh/access tokens, grants, sessions, and RS caches have separate states/lifecycles; each step's outcome must be tracked.

## 37. Client revocation implementation checklist

- [ ] Clearly distinguish **client registration, client credential, grant/consent, refresh token, access token, and session**.
- [ ] Document whether **"disable client" blocks issuance-only or cascades to live tokens**.
- [ ] Administrators select exact **issuer + client ID + tenant**, never relying solely on display names.
- [ ] Public and confidential clients have distinct policies; never treat a public `client_id` as secret.
- [ ] Confidential clients use registered auth methods; credential compromise has dedicated rotation/disable runbooks.
- [ ] All token endpoints/grant types verify client state and grant state.
- [ ] Issuance and disablement have race/replication-lag mitigations or explicitly published SLOs.
- [ ] Have a model linking client → grant → refresh family → access token for accurate revocation scoping.
- [ ] RFC 7009 is used for token revocation, never assumed to be a client deletion API.
- [ ] RFC 7592 is used only when AS supports it and caller has registration management permissions.
- [ ] Internal AS defines and tests cascade: issuance block, refresh/grant revocation, access-token invalidation.
- [ ] Never leave client `DISABLED` while introspection stays `active:true` if policy requires invalidating old tokens.
- [ ] AS authenticates/authorizes RS on introspection and does not disclose unauthorized metadata.
- [ ] RS verifies `active`, issuer, audience, scope, expiration, and ACL; never trusts caller-declared `client_id`.
- [ ] RS introspection caches have bounded TTLs, never exceeding reliable `exp`, with invalidation when needed.
- [ ] Cache keys bind exact issuer, tenant, RS identity, and policy context.
- [ ] Revocation events have authentication, version/ordering, retries, idempotency, DLQ, and lost-event recovery.
- [ ] AS/RS fail closed without unexpired verification results; distinguish `active:false` from timeouts/5xx.
- [ ] Defenses prevent cross-client/tenant unauthorized disablement; admin APIs have RBAC/approval/auditing.
- [ ] Re-enabling never resurrects tokens/grants revoked per policy.
- [ ] Separate new-token blocking SLO from RS old-token rejection SLO.
- [ ] BFF/browser sessions and IdP login sessions are handled separately during offboarding.
- [ ] Never log raw client secrets, registration access tokens, refresh/access tokens, or private keys in logs/metrics.
- [ ] Test disable–issuance concurrency, multi-region consistency, stale caches, token-family cascades, offline JWTs, and sender-constrained tokens.
- [ ] Maintain compromise/offboarding/recovery playbooks, including verification per AS region and RS.

## Key takeaways

**"Client revocation" is a multi-layered operational goal, not a single OAuth 2.0 command.** Disabling a client registration or credential **blocks authenticating/requesting new tokens** per policy, yet **does not by itself prove** all issued access tokens have lost validity. RFC 7009 revokes **tokens**; RFC 7592 supports **dynamic client registration management** when implemented by the AS. Canceling grants, refresh token families, access tokens, and app sessions are distinct decisions that must be explicitly linked.

With **opaque access tokens**, the Authorization Server can evaluate client/grant state when returning **RFC 7662 introspection**, enabling RSs to reject invalidated tokens. However, **positive caching, replication, and event propagation** create a lag window. Safe client revocation requires **blocking issuance, handling live tokens/grants, controlling caches, verifying outcomes at RSs**, and preventing old tokens from reviving upon re-enablement. In every case, RSs must still check scope, audience, expiration, and resource permissions; when verification evidence is absent, **fail closed**.

**References:** [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 7591 — OAuth 2.0 Dynamic Client Registration Protocol](https://www.rfc-editor.org/rfc/rfc7591); [RFC 7592 — OAuth 2.0 Dynamic Client Registration Management Protocol](https://www.rfc-editor.org/rfc/rfc7592); [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705); [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700).
