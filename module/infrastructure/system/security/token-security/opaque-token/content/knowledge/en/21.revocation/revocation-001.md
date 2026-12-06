# What Token Revocation Is

> **Chapter:** Revocation  
> **Lesson:** What token revocation is  
> **Scope:** OAuth 2.0, opaque access token, Authorization Server (AS), Resource Server (RS), Token Revocation per RFC 7009, Token Introspection per RFC 7662.  
> **Objective:** Understand what token revocation is, why it is necessary, who has the right to revoke, how far revoking an access/refresh token reaches, how a token transitions to inactive, the difference between AS state and what RS caches, along with principles for secure implementation.

## 1. What is token revocation?

**Token revocation** is the action of making an OAuth credential **no longer accepted for use** before its natural expiration time, according to the Authorization Server's policy.

An access token might be issued at 09:00 and scheduled to expire at 10:00. If the user discovers the device was lost at 09:15, the system may need to prevent that session's access token from being used further, rather than waiting until 10:00.

```text
09:00  Authorization Server cấp token T, exp = 10:00.
09:05  Resource Server kiểm T -> có thể active=true.
09:15  Có yêu cầu thu hồi T được phép; AS commit trạng thái revoked.
09:16  RS introspect lại T -> active=false.
10:00  T cũng đã hết hạn tự nhiên theo exp.
```

**Revocation does not necessarily change the bearer token string**. In an opaque reference token system, the token can still be the exact old string `T`, but the state record or grant at the AS has been invalidated. When the RS verifies against the new state, it must deny use of the token.

There are two perspectives that must be separated:

- **State at the AS:** The AS has confirmed and recorded the revocation event; for the latest state source, the token is no longer valid.
- **Decision at the RS:** The RS may be using an old cached introspection result, so you must measure **when it actually stops accepting**.

Therefore, "successfully revoked" does not automatically mean "every request at every RS is immediately blocked", unless the system is designed with corresponding consistency guarantees and request handling.

## 2. Why is token revocation needed when `exp` already exists?

An access token inherently has an expiration (`exp`), but its remaining lifetime may be longer than the acceptable risk window when an incident occurs.

| Scenario | Is waiting for token expiration sufficient? | Role of revocation |
| --- | --- | --- |
| User clicks logout and policy requires locking the token | Not necessarily | Invalidate related tokens/grants according to logout scope |
| Phone or laptop is lost | Usually not | Block credentials of the compromised device |
| Access token leak is detected | No | Invalidate leaked token, limit replay |
| Refresh token is leaked | No | Block exchanging for new access tokens; may revoke family |
| Partner application is disabled | No | Prevent the client's tokens/grants from continuing to operate per policy |
| User withdraws consent | No | Revoke grant and handle issued tokens |
| User password changes | System-dependent | May revoke grants/sessions that require re-authentication |
| Token expires naturally | May be sufficient | No separate revoke command needed if no permissions remain |
| Token has wrong scope due to issuance bug | No | Revoke and issue new token with correct permissions |

Revocation is **a mechanism to react to changes in trust or token issuance authorization**, not a substitute for setting short TTLs, limiting audience/scope, or checking business permissions.

If a token has one hour remaining, the system **cannot** achieve a few-second revocation goal solely through `exp`. Conversely, if the RS caches `active:true` for 10 minutes without invalidation, there may still be a window accepting the token after revocation.

## 3. Roles in the revocation process

In the OAuth 2.0 problem:

- **OAuth client:** the application issued the token. An authorized client can request the AS to revoke a credential belonging to it via the revocation endpoint.
- **Authorization Server (AS):** authenticates/authorizes the caller, locates the token/grant, applies revocation policy, and updates the state source.
- **Resource Server (RS):** receives the access token from the client, verifies whether it is still usable for the current API.
- **Resource owner / administrator:** can initiate logout or decide to revoke permissions through a separate UI/app; does not necessarily call the OAuth revocation endpoint directly.
- **Token state store / grant store:** where the AS stores data serving as the basis for verification.
- **Introspection cache:** may hold pre-revocation metadata and introduce propagation delay.

```mermaid
flowchart LR
    U[Người dùng / Admin] -->|Logout hoặc yêu cầu thu hồi| C[OAuth Client / App]
    C -->|RFC 7009 revoke token| AS[Authorization Server]
    AS -->|Commit trạng thái revoked| S[(Token / Grant State)]
    C -->|Bearer token khi gọi API| RS[Resource Server]
    RS -->|RFC 7662 introspection| AS
    AS -->|active=false sau revocation| RS
```

Do not confuse:

- The client sends the **access token** to the RS to request resource access.
- An authorized client sends the **token to be revoked** to the AS's **revocation endpoint**.
- The RS uses the **RS's own credentials** to call the AS's **introspection endpoint**.

Those are three communications with different functions and trust boundaries.

## 4. How token revocation differs from easily confused concepts

| Concept | Nature | Is it certain every access token is invalidated? |
| --- | --- | --- |
| **Revocation** | Proactively renders a token/grant invalid | Depends on the token and applied policy scope |
| **Expiration (`exp`)** | Token expires naturally over time | No separate revoke command needed if already past expiration |
| **Introspection** | Checks token state/metadata at the AS | Does not revoke the token; only provides the result |
| **Application logout** | Ends the application session/cookie | **Does not by default** revoke issued access tokens |
| **Logout at AS** | Ends the AS login session | Does not by default revoke all tokens/grants of all clients |
| **Refresh token rotation** | Exchanges an old refresh token for a new one, invalidating the old member | Does not by default mean revoking all access tokens |
| **Withdrawing consent/authorization grant** | Withdraws permission to issue tokens for a client | AS must decide how to handle related tokens per policy |
| **Changing scope** | Changes granted permissions | Old tokens may need to be revoked and reissued |
| **Disabling client** | AS bans client from operating | Impact on issued tokens depends on verification logic |

Revocation is often used **in combination** with logout, incident response, or grant changes, but these mechanisms should not be treated as the same operation.

A browser clearing cookies may cause the application to forget the session, while a previously stolen bearer token remains in the attacker's hands. If the security requirement is to invalidate the token, there must be an action affecting the AS or an equivalent effective mechanism.

## 5. What does RFC 7009 specify?

[RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html) standardizes how a client sends a request to the AS's **revocation endpoint** to notify that the specified token is no longer needed or must be revoked.

Core points:

1. The AS provides a configured revocation endpoint and protects communication with **HTTPS/TLS**.
2. The client sends an **HTTP POST** with URL-encoded form containing the required `token` parameter.
3. The `token_type_hint` parameter is optional, helping the AS know which token type to look up first; **it is not proof of authorization**.
4. The AS must authenticate confidential clients when appropriate and verify that the caller **is authorized to revoke** the relevant token.
5. If the token is treated as already revoked or was invalid, the AS may return **HTTP 200** without disclosing whether the token existed.
6. Revoking a refresh token may affect access tokens of the same authorization grant; scope rules are clearly explained in the specification and AS policy.
7. The endpoint is not a place to issue new tokens or check resource access permissions.

**RFC 7009 does not establish an absolute guarantee that all RSs immediately receive the revocation state within the same millisecond.** How RSs see the change relates to introspection, caching, replication, and system architecture.

## 6. What does an HTTP revocation request look like?

Example of a **confidential client** wanting to revoke a refresh token:

```http
POST /oauth/revoke HTTP/1.1
Host: auth.example.com
Authorization: Basic <client-authentication-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<refresh-token-secret>&token_type_hint=refresh_token
```

In another system, a client can revoke an access token:

```http
POST /oauth/revoke HTTP/1.1
Host: auth.example.com
Authorization: Basic <client-authentication-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

`token` is the **credential to be revoked**, not `client_id` or an internal token ID. It is sensitive data: do not log the request body, do not put the token in the URL/query string, and do not send over an unprotected channel.

**`token_type_hint` is only a hint**. The AS must not trust the hint as proof to skip verifying token type, owner/client, or actual state. An incorrect token type hint does not by itself create revocation permission.

### Is the endpoint URL fixed?

No. `/oauth/revoke` is an illustrative path. The client must use an endpoint published or reliably configured by the AS, not infer it from the token endpoint or from the issuer URL via arbitrary string concatenation.

## 7. Revocation response: why can a nonexistent token still receive HTTP 200?

According to RFC 7009, a valid revocation request for an already revoked or invalid token can typically receive:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
```

The response may have **no body**. This is intentional: to prevent attackers from using the endpoint as a tool to probe "does token X exist and is it still valid?".

Two example scenarios:

```text
A. Token T từng active -> AS xác minh và revoke -> HTTP 200.
B. Token T không tồn tại -> AS không tiết lộ điều đó -> HTTP 200.
```

**HTTP 200 from revocation does not prove the token ever existed**, nor does it prove every RS has immediately stopped accepting it. It indicates the endpoint processed the request according to protocol semantics.

Do not use different HTTP statuses solely to answer whether a token existed or had already been revoked. If operations need to know the cause, use **role-restricted internal auditing**, not a public response as a state-disclosure channel.

### Errors that can still occur

RFC 7009 does not mean every request returns 200. Examples:

- **Client authentication fails:** The AS can return an appropriate error, e.g., `invalid_client` per relevant OAuth rules.
- **Token type not supported by the endpoint:** may return `unsupported_token_type` per RFC 7009.
- **Malformed form request/missing parameter:** handle as an invalid request.
- **AS storage error or revocation not committed:** should not claim success if there is no reliable basis for revocation effectiveness.

An RS also has HTTP `401 invalid_token` when checking a Bearer access token, but **that is a different API protocol**, and should not be mixed with client authentication errors calling revocation.

## 8. Who has the right to revoke a token?

The revocation endpoint **is not an API allowing anyone who knows a token string to request cancellation of any credential in the system**. The AS must check the caller against client registration, grant, token owner, and policy.

For example, clients `storefront-web` and `billing-worker` are two different OAuth clients:

```text
Token T1 được cấp cho client storefront-web.
Token T2 được cấp cho client billing-worker.

Client storefront-web được phép revoke T1
  -> AS xử lý theo grant/policy.

Client storefront-web cố revoke T2
  -> AS không được tùy tiện thu hồi credential thuộc client khác.
```

Necessary points:

- **Confidential clients** must authenticate according to the mechanism registered with the AS (`client_secret_basic`, `private_key_jwt`, mTLS, etc.).
- **Public clients** cannot use a static secret embedded in an SPA/mobile app as strong authentication proof; the AS must apply identification/scoping policies suitable for public clients.
- Users requesting "log out all devices" typically act through an authenticated **backend or session management UI**, rather than sending raw refresh tokens of all devices to the browser.
- Administrators may have an internal API to cancel grants/tokens with separate authentication and auditing; that is not necessarily an RFC 7009 call exposed publicly to all clients.
- Avoid returning information that helps a caller probe another client's tokens via response content or timing if possible.

**Knowing a bearer token does not necessarily mean having the right to revoke someone else's entire grant.** Designing revocation authorization is part of AS security, not just a database update operation.

## 9. How do revoking an access token and revoking a refresh token differ?

An access token is usually presented directly to the RS. A refresh token is presented to the AS to request a new access token. Therefore, the consequences when revoking are not the same.

| Which type is revoked? | Primary impact | Can it affect other tokens? |
| --- | --- | --- |
| **Access token** | RS must not accept that access token after observing revocation | AS **may** revoke related refresh tokens per policy |
| **Refresh token** | That refresh token can no longer be used to request access tokens | AS can and per RFC 7009 **should** invalidate access tokens based on the same grant if AS supports access token revocation |
| **Refresh family** | Blocks related members/branches per rotation and replay policy | May affect tokens derived from the family |
| **Authorization grant** | Withdraws token issuance permission related to client/subject | May render multiple access/refresh tokens inactive |
| **One device/session** | Invalidates tokens/grants tied to the identified device or session | Depends on the AS's session–grant–token mapping |
| **All sessions of a subject** | Broad scope, often used when handling account takeover | Must distinguish user tokens from service/client-credentials tokens |

According to **RFC 7009**, if the submitted token is a **refresh token**, the AS **SHOULD** invalidate access tokens based on the same authorization grant **when the AS supports access token revocation**. If the submitted token is an **access token**, the AS **MAY** revoke the corresponding refresh token. This is an important distinction: **not every case of revoking an access token requires canceling the refresh token as well**.

In systems that only support access tokens without refresh tokens (e.g., some `client_credentials` flows), there is no refresh family to revoke.

### Why is it necessary to declare the scope clearly?

If a user only wants to log out **device A**, you should not silently invalidate all tokens of **device B** unless the product has such a policy. Conversely, when a refresh token family is suspected of being leaked, revoking just one access token may not be enough because an attacker can still request a new access token.

## 10. How are opaque tokens revoked in storage?

With an opaque reference token, the AS typically has state data:

```text
token_lookup_key = HMAC(K_lookup, raw_token)
token_id         = tok-internal-913
grant_id         = grant-610
client_id        = storefront-web
aud              = Orders API
scope            = orders:read
expires_at       = 11:00
revoked_at       = NULL
```

When revoking, the AS can record `revoked_at` or mark the grant inactive. It does not need to modify the `raw_token` string that the client previously received.

An **illustrative** validity formula:

```text
is_active =
   token_exists
   AND token.revoked_at IS NULL
   AND grant_is_usable
   AND client_policy_is_satisfied
   AND (nbf không có OR now >= nbf)
   AND now < exp
   AND other_AS_conditions_are_satisfied
```

This is not a mandatory formula for every AS; it describes a design approach so that tokens are checked against the **current state source**.

### Why not just delete the token row?

Deleting the record makes the token unfindable, which may be enough for the RS to see `active:false`. However, keeping a **tombstone/audit event** can be useful for idempotency, investigation, and replay control, especially with refresh families. Whether to delete or keep depends on retention/privacy, revocation durability, and storage architecture.

More importantly: **an old token must not be restored just because the record was deleted and then recovered from a snapshot**. There must be a backup/restore strategy that protects revocation history.

## 11. A simple state machine for revocation

```mermaid
stateDiagram-v2
    [*] --> Issued: Token được cấp
    Issued --> Pending: nbf trong tương lai
    Issued --> Active: Có thể dùng ngay
    Pending --> Active: Đạt nbf, các điều kiện khác đạt
    Pending --> Revoked: Thu hồi hợp lệ
    Active --> Revoked: Thu hồi hợp lệ
    Pending --> Expired: Đạt exp
    Active --> Expired: Đạt exp
    Revoked --> Purged: Hết retention
    Expired --> Purged: Hết retention
    Purged --> [*]
```

The diagram is a **logical model**, not necessarily a stored enum. The AS can compute `pending` and `expired` from the current time instead of having a job update `status`.

A useful design invariant:

> **A revoked token must not return to active** due to repeated requests, cache invalidation, deploy/restart, or restoring an old database.

This is typically implemented via one-way updates, audit logging, and ensuring the revocation state is sufficiently durable.

## 12. How do revocation and introspection work together?

When an RS receives an opaque token, a common flow is:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Orders Resource Server
    participant AS as Authorization Server
    participant S as Token/Grant Store

    C->>RS: Bearer token T
    RS->>AS: POST /introspect với credential của RS
    AS->>S: Tra trạng thái T
    S-->>AS: T active, scope, aud, exp
    AS-->>RS: {"active":true,...}
    RS-->>C: Response theo quyền

    Note over AS,S: Token T bị thu hồi, AS commit
    C->>RS: Gửi lại Bearer T
    RS->>AS: Introspect lại T (nếu không dùng cache cũ)
    AS->>S: Tra trạng thái T
    S-->>AS: revoked
    AS-->>RS: {"active":false}
    RS-->>C: 401 invalid_token
```

An illustrative active response:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "customer-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893495600
}
```

After revocation, the AS usually returns:

```json
{"active": false}
```

According to [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html), the `active` field is a required boolean; other metadata may be optional. **`active:false` does not necessarily disclose the reason**: the token could be revoked, expired, before `nbf`, nonexistent, or the caller is not permitted by the AS to learn its state.

The RS **must not rely on HTTP 200 from introspection as proof that the token is valid**. HTTP 200 means the introspection call was processed; the RS must read `active` and check audience/scope/time/business permissions.

## 13. "Instant" revocation depends on cache, replicas, and in-flight requests

Suppose the RS caches introspection `active:true` for 60 seconds:

```text
10:00:00  RS introspect T -> active=true, cache TTL 60 giây.
10:00:10  AS commit revoke T.
10:00:20  RS vẫn giữ cache active=true.
10:01:00  Cache hết TTL; RS introspect -> active=false.
```

Regarding **AS state**, the token was revoked at 10:00:10. However, the RS may still accept it for a period of time per **cache policy**, if there is no invalidation.

Layers that increase delay:

| Layer | Where can stale state exist? | Mitigation |
| --- | --- | --- |
| Token store replica | `revoked_at` not yet replicated | Consistency policy/reading sufficiently fresh state |
| AS local/distributed cache | AS still caches token as active | Event invalidation, version, TTL |
| RS/gateway introspection cache | RS still has `active:true` response | Short TTL, event-based invalidation, risk assessment |
| Business ACL | Owner/tenant/role cache not yet updated | Revalidation or separate TTL |
| In-flight request | Already passed authorization before revoke commit | Rules to block/abort sensitive requests at appropriate checkpoints |

If the goal is "a revoked token cannot be used after 5 seconds", you must **define an SLA and measure from the revoke commit at the AS to when the RS actually rejects it**. Measuring only the SQL update statement time does not prove the goal is met.

### Limiting TTL

An active cache with `exp` should have its TTL bounded by:

```text
cache_ttl = max(0, min(configured_max_ttl, exp - now - safety_margin))
```

Besides `exp`, choose `configured_max_ttl` according to **acceptable revocation latency**. Do not use an infinite cache just because the AS is occasionally slow.

If there is a push invalidation mechanism, you should still keep a finite TTL in case events are lost.

## 14. Stolen access token: how does revocation reduce risk?

Suppose an attacker steals bearer token T intended for the Orders API.

```text
T:
  aud = Orders API
  scope = orders:read
  exp = 12:00

11:10  T bị lộ qua log.
11:11  Security team phát hiện.
11:12  AS thu hồi T.
11:13  RS bắt đầu từ chối T khi trạng thái mới được nhìn thấy.
```

Revocation helps **limit the time window during which the credential is abused**. However, it does not:

- Reclaim data the attacker already read before 11:12.
- Guarantee every RS stops accepting the token immediately if caching.
- Prevent the attacker from using other tokens stolen at the same time.
- Prevent the client from continuing to request new tokens if the **client secret** or refresh token is still compromised.
- Prove who presented the token at that time if the token is a non-sender-constrained bearer token.

It is necessary to combine:

- Appropriately short access token TTL.
- Minimal scope and audience.
- Protecting tokens in memory/storage/logs.
- Revocation and cache policies meeting the SLA.
- Sender-constrained tokens (mTLS or DPoP) when appropriate.
- Auditing, anomaly detection, and evaluating related tokens/grants.

Revocation is **one layer of defense**, not a substitute for security-by-design.

## 15. Single-device logout, application logout, and all-device logout

"Logout" can refer to different behaviors:

| User request | Components that may be affected | What needs to be defined |
| --- | --- | --- |
| **Log out of one tab/browser app** | Session cookie or BFF session | Are access/refresh tokens revoked? |
| **Log out of one device** | Session, grant, refresh family tied to device | Does the AS have a reliable device–grant mapping? |
| **Log out of all devices** | Multiple sessions/grants/tokens of the subject | Client scope, tenant, and excluded tokens |
| **Log out of AS SSO** | AS login session | Are issued OAuth grants/access tokens affected? |
| **Lock account due to incident** | Subject/grant/client policy | How do RSs check the new state? |

In OAuth 2.0, clearing cookies or closing the browser **does not by itself cause all access tokens to be revoked**. The AS may implement additional OIDC logout mechanisms if the application uses OpenID Connect, but the OAuth revocation endpoint and OIDC logout are **two different sets of functionality**.

### Be careful with service tokens

"Revoke all tokens of user U" does not mean invalidating tokens from `client_credentials` of a service that does not represent U. If the principal model differs, bulk revocation must filter the right token type, client, tenant, and authorization grant.

Do not run an arbitrary `DELETE all tokens where tenant_id=...` query when only a single-device logout is requested.

## 16. Refresh token rotation, replay detection, and revocation

Many systems use refresh token rotation to prevent a refresh token from being used multiple times. Example:

```text
R1 (active)
  └─ client refresh hợp lệ -> R2 (active)
     R1 được đánh dấu consumed/invalid.

Nếu R1 bị trình lại:
  AS có thể xem là dấu hiệu replay/reuse.
  Policy có thể revoke cả refresh family để bảo vệ grant.
```

It is important to **distinguish two events**:

- **Rotation:** an old refresh token is replaced by a new refresh token per the token issuance protocol, usually a normal action.
- **Revocation:** proactively invalidating a token/family/grant due to logout, risk, policy, or an authorized request.

Reuse detection can trigger revocation of the entire refresh family, but it must be specifically designed by the AS; do not automatically assume every failed refresh request is an attacker.

### Race between two refreshes

```text
Request A và B cùng dùng R1 gần như đồng thời.
AS A nhận R1 -> phát R2.
AS B nhận R1 -> phát hiện đã consumed.
```

The AS needs an atomic transaction or compare-and-swap on the refresh family, with a policy to handle valid/retry cases when the network fails. If the backend/BFF has multiple replicas, it must coordinate **before sending** the same refresh token to reduce false replay alerts; a DB CAS **after already sending** cannot prevent the second request from reaching the AS.

Family revocation needs to be enforced consistently for subsequent token exchanges and, if policy requires, for already issued access tokens.

## 17. How does revocation in JWT differ from opaque tokens?

| Aspect | Opaque reference access token | JWT access token verified locally by RS |
| --- | --- | --- |
| State check evidence | AS token/grant store via introspection or lookup | JWT signature and claims; revocation state is not inherently present |
| Revoke before `exp` | AS updates state so introspection returns inactive | Requires blacklist/denylist, introspection, or another mechanism if revoking before expiry |
| Latency | Depends on cache/replication/introspection | Depends on additional state mechanism; offline JWT may still be accepted until `exp` |
| Cost per request | May need to call AS or cache | Local verification may be faster |
| Token nature | Opaque handle | Token containing signed claims |
| Wrong scope/audience | RS must still reject | RS must still reject |

**It is incorrect to claim JWTs "cannot be revoked"**. A JWT can be revoked if the architecture has denial state or sufficiently fresh state checks. The difference is that **a JWT verified offline by the RS does not automatically know about a revoke event at the AS**.

Conversely, **opaque tokens do not guarantee instant revocation** if the RS caches active for a long time or the AS reads stale replicas. Correctness depends on the verification architecture, not just the token format.

## 18. Revocation must be idempotent and transaction-safe

A client may send repeated revocation requests due to lost responses or retries. The update must **not bring the token back to life**.

An illustrative SQL query, after the AS has authenticated/authorized the caller:

```sql
UPDATE opaque_access_tokens
SET revoked_at = :now_utc,
    version = version + 1
WHERE token_id = :authorized_internal_token_id
  AND revoked_at IS NULL;
```

The first update succeeds; subsequent ones may update 0 rows because the token is already revoked or does not exist. Do not reflect that difference into a public response that allows probing tokens.

If you want to record audit and invalidation events consistently, you can use a transaction:

```sql
BEGIN;

UPDATE opaque_access_tokens
SET revoked_at = :now_utc,
    version = version + 1
WHERE token_id = :authorized_internal_token_id
  AND revoked_at IS NULL;

-- Nếu update thực sự đổi trạng thái,
-- ghi revocation event/outbox tương ứng trong cùng transaction.
INSERT INTO token_revocation_outbox(
  event_id, token_id, event_type, committed_at
) VALUES (
  :unique_event_id, :authorized_internal_token_id,
  'access_token_revoked', :now_utc
);

COMMIT;
```

This is a **transaction illustration**, not complete SQL safe for every DB: the `INSERT` part must be **conditioned on the UPDATE result** if emitting events only for real changes, and there must be a mechanism against duplicate `event_id`. If the same transaction needs to revoke grants/families as well, all related updates must follow an appropriate atomic model.

### Why not respond "revoked 0 rows"?

Exposing row counts or pre-revocation states could let an attacker distinguish valid tokens, already revoked tokens, and nonexistent tokens. RFC 7009 aims for a public outcome that does not reveal token existence.

## 19. Pseudocode for the revocation flow at the Authorization Server

JavaScript example showing the core logic, excluding full HTTP/OAuth middleware:

```javascript
async function revokeTokenRequest({
  rawToken,
  tokenTypeHint,
  authenticatedClient,
  deps
}) {
  // authenticatedClient đã được xác thực đúng phương thức đăng ký,
  // hoặc xác định/giới hạn theo policy public client phù hợp.
  if (typeof rawToken !== "string" || rawToken.length === 0) {
    throw new OAuthRequestError("invalid_request");
  }

  if (
    tokenTypeHint !== undefined &&
    !["access_token", "refresh_token"].includes(tokenTypeHint)
  ) {
    // Đây là lựa chọn khi AS không hỗ trợ loại được chỉ định.
    // Không lấy hint làm bằng chứng type của token.
    throw new OAuthRequestError("unsupported_token_type");
  }

  const reference = deps.hmacLookup(rawToken);
  const record = await deps.findTokenByReference(reference, tokenTypeHint);

  // Tránh tiết lộ token tồn tại hay chưa. Nếu có token thuộc client khác,
  // không tùy tiện thu hồi nó; policy xử lý caller không được phép.
  if (!record || !deps.clientMayRevoke(authenticatedClient, record)) {
    return { httpStatus: 200, body: null };
  }

  await deps.transaction(async tx => {
    if (record.type === "refresh_token") {
      await tx.revokeRefreshToken(record.id);
      await tx.applyGrantAndAccessRevocationPolicy(record.grantId);
    } else {
      await tx.revokeAccessToken(record.id);
      await tx.applyRelatedRefreshPolicy(record.grantId);
    }

    // Transactional outbox cho invalidation/audit khi đổi state.
    await tx.enqueueRevocationEventIfChanged(record.id);
  });

  // Chỉ phản hồi sau khi trạng thái bắt buộc đã commit.
  return { httpStatus: 200, body: null };
}
```

**Understand the limitations:**

- `OAuthRequestError`, `findTokenByReference`, `transaction`, `clientMayRevoke`, and the `revoke*` functions are hypothetical APIs, not a ready-made OAuth library.
- The policy for tokens belonging to other clients must avoid both **revocation abuse** and **information leakage via response**; error branches must adhere to the security contract.
- `token_type_hint` only helps prioritize lookup; a valid token of a type different from the hint still needs to be found according to the AS's rules.
- Revoking related refresh/access tokens needs to follow RFC 7009 and policy; the sample code does not by default revoke the entire system.
- When the database/transaction fails, **do not return a false success** if there is no proof the revocation was recorded; infrastructure errors need to be classified separately.
- Requests/replies/logs must avoid storing raw tokens or client secrets.
- Replay/race and idempotency of the outbox/consumer must be designed separately.

## 20. How should the Resource Server respond when a token is revoked?

The RS is responsible for protecting the API, not directly "deleting the token" from the client machine.

A protection flow:

1. Receive the Bearer token per [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750.html) over HTTPS.
2. Obtain a **trusted** introspection result or a cache still permitted by policy.
3. If `active !== true`, reject the request.
4. If active, check issuer, audience, `exp`, `nbf`, and sender binding when present.
5. Check scope appropriate for the endpoint.
6. Check subject/tenant/owner/ACL for the specific resource.
7. Only then execute business logic.

If the AS confirms the token is inactive:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

The RS does not need to disclose "token was revoked at 10:05 by admin X" to the client. That information belongs to role-restricted audit/management channels.

**A token that is still active but lacks scope** can be handled with `403 insufficient_scope`, without necessarily being revoked. A token can also be active yet lack permission to read a specific order; the RS must deny per ACL without automatically revoking the token system-wide.

## 21. Introspection errors and revocation errors: do not confuse with inactive tokens

| Scenario | What has been confirmed | Safe behavior |
| --- | --- | --- |
| Introspection `200 {"active":false}` | AS determines token is inactive/does not disclose state | RS rejects, typically `401 invalid_token` |
| Introspection `200 {"active":true}` | AS sees token as active per policy | RS continues checking metadata and business permissions |
| Introspection HTTP `401` due to wrong RS credentials | RS is not authenticated by AS | RS fails closed; report config/infra error, do not conclude user token is wrong |
| Introspection timeout/`5xx` | No reliable fresh decision | Fail closed; may use **unexpired** cache if policy allows |
| Revocation `200` | Endpoint processed request appropriately | Does not disclose token existence; does not guarantee RS knows immediately |
| Revocation client authentication fails | Caller is not authenticated | Do not revoke per unauthorized request |
| Revocation storage commit fails | New state is not guaranteed | Report infra error/retry per policy, do not self-report success |
| Revocation receives token already revoked | No permission to restore | Handle idempotently; do not resurrect token |

**Fail closed** means not letting a protected request pass when required verification evidence is missing. It **does not** force every infrastructure error to return HTTP `401`. For example, an AS connection loss leading to RS `503` is an appropriate way to distinguish from a token verified as inactive.

When a revocation request times out **after the AS may have committed**, the client cannot be sure of the result. Idempotent retry design lets the client safely retry with the same token if it still retains the value, instead of creating conflicting operations.

## 22. Synchronizing revocation across multiple Resource Servers

If a token has multiple audiences or multiple RSs receive the token, state may not propagate to all RSs simultaneously.

```mermaid
sequenceDiagram
    autonumber
    participant App as Client
    participant AS as Authorization Server
    participant DB as Token Store
    participant Bus as Invalidation Bus
    participant R1 as RS Orders
    participant R2 as RS Reports

    App->>AS: Revoke T
    AS->>DB: Commit revoked_at
    DB-->>AS: OK
    AS->>Bus: Revocation event/version nếu có
    AS-->>App: HTTP 200
    Bus-->>R1: Invalidate cache T
    Note over R2: Event có thể đến trễ hoặc bị mất
    R1->>AS: Introspect lại
    AS-->>R1: active=false
    R2->>R2: Cache T có thể vẫn còn active
    Note over R1,R2: TTL hữu hạn bảo vệ khi event mất
```

Three common options:

| Mechanism | Revocation freshness | Trade-offs |
| --- | --- | --- |
| **Introspect every request** | Can be fresher if AS reads the right source | Latency/QPS cost, dependency on AS |
| **Cache with short TTL** | Delayed at most by assumed TTL/replication | Must balance availability and SLA |
| **Push invalidation + TTL** | Reduces latency when events arrive | Event/consumer/ack complexity, must handle lost events |
| **Grant/token version or epoch** | Can invalidate a group of tokens when checked by RS/AS | Must have a trusted version source, no rollback |

Simply publishing an event is not enough. Consumers can crash, events can arrive late or be delivered multiple times. Invalidation needs to be idempotent, have retries, and have a finite TTL fallback; do not let an active cache refuse an update due to out-of-order events.

### What needs to be measured?

A concrete SLO might be "95% of requests with a revoked token are rejected within X seconds from commit; 99.9% within Y seconds" — **X and Y must be self-selected, measured, and committed to by the system**, there is no universal value applicable to all OAuth deployments.

## 23. Race condition: in-flight request during revocation

A tricky scenario:

```text
T1  RS introspect token T -> active=true.
T2  AS commit revoke T.
T3  RS tiếp tục thực hiện thanh toán đã qua authorization.
```

Revoking the token at T2 **does not automatically roll back a business transaction that already started** at T1.

For each endpoint, you must determine:

- Is the access decision valid at **check time** or must it be re-checked right before committing a particularly sensitive action?
- Does a long request (download/export, batch job) need periodic token/grant re-checking?
- Do irreversible actions like money transfers, password changes, or data deletion need additional business authentication/gates?
- If a task was queued before revocation, must the worker re-check permissions when running?

This is **business authorization policy**, not automatically solved by RFC 7009.

A secure design can use grant version/epoch to re-check at sensitive checkpoints, but must understand the cost and consistency. Also, do not assume "one introspection at the API Gateway is permanent proof for all downstream jobs".

## 24. Bulk revocation: grant, subject, device, and client

When an incident occurs, the AS may need to revoke multiple credentials. There are two typical ways to manage state:

**A. Mark individual tokens:** update every matching access/refresh token. Easy to audit per token, but can be time-consuming if the count is large.

**B. Revoke a parent object:** mark `grant.revoked_at`, `refresh_family.revoked_at`, `subject.auth_version`, or `client.disabled_at`; subsequent introspection/refresh checks that condition to invalidate multiple tokens.

```text
access_token T1 -> grant G
access_token T2 -> grant G
refresh_token R1 -> grant G

AS marks G.revoked_at = 10:05

Nếu introspection luôn kiểm G:
  T1, T2 inactive theo chính sách.
  R1 không tiếp tục refresh.
```

Model B is only safe when **all mandatory validity check paths** see sufficiently fresh parent state. If RS/AS caches token metadata without checking grant version, bulk revocation can be delayed.

### Limiting scope creep

- Revoking one device/session should not unintentionally delete grants of another device.
- A client lock can affect tokens of multiple subjects; requires an administrative UI with approval/audit.
- Scope/resource changes should usually revoke and **issue new tokens** per policy rather than silently elevating old tokens.
- With a BFF, deleting an internal session and revoking tokens/grants are separate operations that must be coordinated; one operation can succeed while the other fails.

## 25. Negative cache and tokens before `nbf`

Not only `active:true` causes caching trouble. If the AS returns `active:false` because the token **has not reached not-before**, an RS caching the inactive result for too long may continue rejecting after the time the token should have been allowed for use.

```text
10:04:55  Token chưa tới nbf=10:05, introspection active=false.
10:05:00  Token đạt nbf, grant còn hợp lệ.
10:05:20  RS vẫn cache active=false từ trước -> từ chối.
```

Because `active:false` per RFC 7662 does not reveal the reason, the RS may **not know** when the token will become active. If a feature requires scheduled activation, you can avoid caching inactive or cache very briefly.

However, a **revoked** token must not automatically become active again just because a negative cache TTL expires. The AS must keep revocation state one-way and evaluate all conditions when returning a new introspection.

Therefore, **positive cache** and **negative cache** must be designed with different goals: positive cache affects the delayed revocation window; negative cache affects the time it takes for a pending token to become usable.

## 26. Backup/restore can "resurrect" revoked tokens

A serious risk:

```text
10:00  Snapshot DB: token T active, revoked_at = NULL.
10:05  AS commit revocation T.
10:10  Database gặp sự cố.
10:20  Restore từ snapshot 10:00, KHÔNG replay revocation.
10:21  AS có thể thấy T active trở lại.
```

This is a **security state rollback** bug. The AS must not reopen for service based on an old snapshot without protective mechanisms.

Mitigations:

1. Consistent snapshot + **transaction log/PITR** to recover committed revocations.
2. Durable **revocation ledger/journal**, with replay and sequence checks.
3. **Grant/token epoch** protected against rollback; invalidate potentially affected token cohorts if history is missing.
4. **Restore gate** checking revocation/refresh rotation milestones, keyring, and policy before accepting traffic.
5. **Fencing** the old primary, clearing stale introspection caches, and preventing split-brain.

A system that cannot prove revocation history is fully restored should **fail closed or force reissuance of related tokens** instead of trusting old active flags.

### Be careful with refresh families

An old snapshot may forget that refresh token R1 was rotated to R2. After restore, R1 risks being reused. This can break reuse detection. Backup/restore must protect **consumed/reused/family revoked** state as well, not just `revoked_at` of access tokens.

## 27. Protecting the revocation endpoint

To prevent abuse, the endpoint needs protective layers:

| Risk | Mitigation |
| --- | --- |
| Eavesdropping on token or client secret during revoke call | Require HTTPS/TLS, verify certificate/hostname |
| Another client revoking an unauthorized token | Check caller–token ownership/grant, tenant scoping |
| Token enumeration via error responses | Do not disclose whether token exists/is revoked; apply HTTP 200 semantics |
| Request body being logged | Redact `token`, `Authorization`, cookies, client secret |
| Brute-force or request flood | Rate limit, quotas, monitoring, infrastructure protection |
| CSRF when using cookies on admin UI | Appropriate CSRF/session protection, not relying solely on HTTP POST |
| Calling an attacker-specified endpoint | Client configures trusted AS endpoint, does not accept arbitrary URLs |
| Storage infrastructure failure | Do not report success when revocation is not committed/guaranteed |
| Lost invalidation events | Transactional outbox, retry, cache TTL, and monitoring |
| Replayed revocation requests | Idempotent updates, do not create reverse effects |
| Metadata/audit leak through endpoint | Minimal response, role-restricted internal audit |

Protecting the endpoint is not just client authentication. The AS also needs **authorization to revoke the right token**, tenant isolation, anti-abuse, and ensuring sensitive data does not appear in logs.

If an application has a "logout all sessions" button using a session cookie, that is a **separate management API** and must have user authentication/CSRF and appropriate policies; do not expose an unconditional admin revoke endpoint to the browser.

## 28. Auditing and monitoring revocation

Log meaningfully without **retaining raw bearer tokens**.

Internal audit example:

```json
{
  "event": "oauth_access_token_revoked",
  "token_ref": "internal-token-913",
  "grant_ref": "internal-grant-610",
  "oauth_client_ref": "storefront-web",
  "actor_type": "authenticated_client",
  "reason_code": "user_logout",
  "state_version": 7,
  "committed_at": "2030-01-01T10:05:00Z",
  "correlation_id": "req-e31a"
}
```

`token_ref` here is an internal ID, **not a bearer secret**. Do not log `access_token`, `refresh_token`, `client_secret`, or the `Authorization` header; do not put raw tokens as Prometheus/APM labels.

Useful metrics:

- Number of revocation requests by token/client type and infrastructure processing outcome.
- Number of caller authentication failures and out-of-scope requests.
- Latency from **revocation accepted → storage commit**.
- Latency from **commit → final RS denial** per controlled test/cohort.
- Rate of `active:false` introspection; do not automatically attribute all inactives to revoked.
- Cache TTL/hit-rate/invalidation lag at AS, RS, gateway.
- Replication lag of revocation and grant/client policy.
- Refresh-token reuse detection and family revocation.
- Cases where the same token is accepted after the revoke milestone due to cache/stale replicas.
- Alerts for restore rollback or non-contiguous revocation ledger.

If `active:true` is detected after a committed revocation along a trusted read path, treat it as a critical incident signal. Measure with **authorized test reference tokens** and correlation IDs, not by putting raw production tokens into metrics.

## 29. Complete example: revoking a single device's token

An Orders API system has:

```text
Authorization Server:  https://auth.example.com
Resource Server:       https://api.example.com/orders
Client:                storefront-web
Subject:               customer-42
Audience:              Orders API
Access Token T1:       exp=11:00, scope=orders:read
Refresh Family F1:     Gắn với thiết bị laptop
Refresh Family F2:     Gắn với thiết bị điện thoại
```

**Scenario:** at 10:05 the user loses their laptop and wants to log out that device, while still using their phone.

### Step 1 – User authenticates the request

The session management interface must verify the user and permission to act on the right device/session. Do not let a user guess a `session_id` and revoke someone else's device.

### Step 2 – AS determines the scope

The AS locates grant/refresh family **F1** and related access tokens per policy. Do not automatically revoke **F2** if the action is "logout laptop".

### Step 3 – Record state and invalidation

The AS commits changes to F1/grant/token sufficiently so that the laptop's tokens are no longer accepted. If there is an outbox, emit an invalidation event to AS/RS caches.

### Step 4 – RS re-processes the laptop's token

After the new state reaches the RS or the cache TTL expires, token T1 for the laptop is considered inactive. The bearer token still existing on the lost laptop **does not make it valid again**.

### Step 5 – Phone continues to operate

If F2 belongs to a separate grant/session and is not within the revocation scope, the phone can continue using its token. This is why you must **model the device–session–grant–token mapping** from the beginning.

| Request after action | Token | Expectation |
| --- | --- | --- |
| Laptop sends revoked T1 | T1 | `401 invalid_token` when RS sees the new state |
| Laptop uses refresh token F1 | R belonging to F1 | AS does not issue new tokens |
| Phone reads Orders with T2 matching audience/scope | T2 belonging to F2 | Can succeed if still sufficiently authorized |
| User requests "log out all devices" afterward | F1, F2 and corresponding grants | Intentional scope expansion |
| AS temporarily errors, RS has no valid cache | Any token needing verification | Fail closed; do not "let through temporarily" |

## 30. Revocation test matrix

| Test case | Expectation |
| --- | --- |
| Revoke active access token of the right client | AS updates to inactive per policy |
| Revoke the same token twice | Idempotent, does not resurrect token |
| Revoke nonexistent token | Does not reveal token existence; response complies with RFC 7009 |
| Revoke already expired token | Does not make token active again |
| Client tries to revoke another client's token | No unauthorized effect, no state leak |
| Confidential client sends wrong secret | AS rejects authentication |
| Public client fakes having a hardcoded shared secret | Do not treat it as strong proof |
| Send wrong `token_type_hint` | AS processes per contract, does not trust hint as truth |
| Token type unsupported by endpoint | `unsupported_token_type` error when appropriate |
| Revocation transaction fails | Do not return false success |
| Two concurrent revocations | No conflicting state or token resurrection |
| Refresh token revoked | Cannot be reused to request tokens per policy |
| Access token revoked | Not accepted after new state reaches RS |
| Refresh token rotation/reuse | Handles family per atomic/replay policy |
| Revoke grant with multiple related access tokens | All tokens within policy scope become inactive |
| Active token with right audience but missing scope | RS denies permission, no automatic revocation needed |
| Token revoked while RS has active cache | Measure remaining acceptance time per TTL/invalidation |
| Invalidation event lost | Finite TTL bounds the stale window |
| Stale AS replica has not seen revoke | System detects or bounds lag |
| Introspection `200 {"active":false}` | RS `401 invalid_token` |
| Introspection HTTP `401` due to wrong RS credential | Classify RS–AS auth error, do not blame user token |
| Introspection timeout, cache expired | Fail closed |
| Single-device logout | Other device's tokens/grants unaffected outside policy |
| All-device logout | All target sessions/grants blocked per policy |
| Restore snapshot prior to revocation | Must not resurrect revoked tokens |
| Callback/long-running job started before revoke | Behavior follows designed checkpoint authorization |
| Token leaked in revoke request logs | Redaction/incident response detects and handles |
| JWT access token verified offline by RS | Only additional revocation mechanism takes effect before `exp` |
| Audit analysis of revocation | Contains no raw credentials or unauthorized metadata |

You should use **simulated clocks**, introspection fixtures, transaction concurrency tests, and multi-RS/cache/replica scenarios. Simply checking that a single SQL update succeeded does not prove revocation has taken effect system-wide.

## 31. Design and implementation checklist

### Authorization Server

- [ ] Has a revocation endpoint per RFC 7009 or equivalent support policy for appropriate token types.
- [ ] Endpoint uses HTTPS, verifies caller and revocation authorization scope.
- [ ] `token_type_hint` is only a lookup hint, not proof.
- [ ] Responses do not allow probing whether a token exists/has been revoked.
- [ ] Has separate rules for revoking access tokens, refresh tokens, families, and grants.
- [ ] Revocation is idempotent, commits atomically, and does not resurrect tokens.
- [ ] Revocation state source is sufficiently durable, audited, and access-restricted.
- [ ] Has protection policies when DB, cache, or event bus encounters failures.

### Resource Server

- [ ] Verifies opaque tokens via a trusted AS or still-valid cache.
- [ ] Checks `active`, issuer, audience, `exp`, `nbf`, scope, binding, and object permissions.
- [ ] Active cache TTL is finite, not exceeding `exp` and revocation target.
- [ ] Cache invalidation mechanism safely handles lost/duplicate events.
- [ ] Introspection errors do not make the RS fail open.
- [ ] Does not arbitrarily disclose sensitive inactive token reasons to clients.
- [ ] Has tests for revoked tokens across multiple RSs/regions and business endpoints.

### Client/BFF and product

- [ ] Logout only clears local session when policy does not require revoke; if revoke is needed, must call the appropriate AS/management API.
- [ ] Does not log raw access/refresh tokens in revocation requests.
- [ ] Only stores tokens where needed, protecting secrets and session cookies.
- [ ] Refresh rotation is synchronized when there are multiple backend replicas.
- [ ] Single-device/all-device logout buttons have clearly described scope and permission checks.
- [ ] Has an incident response path for token leaks, client credential compromise, and lost devices.
- [ ] Has metrics from revocation commit to actual RS denial.

## 32. Self-check questions

**1. What is token revocation?**

It is the proactive action of making an OAuth credential no longer accepted before it expires naturally, per AS policy.

**2. Can an unexpired access token be rejected?**

Yes. It may be revoked, have the wrong audience, lack scope, have its grant canceled, or violate another policy.

**3. Does HTTP 200 from revocation prove the token previously existed?**

No. RFC 7009 designs the response to help prevent probing token state.

**4. Does `token_type_hint` force the AS to trust the token is of that type?**

No. The hint only assists lookup; the AS must verify token type and caller authorization.

**5. Does revoking an access token require always revoking the refresh token too?**

No. Per RFC 7009, the AS **MAY** revoke the corresponding refresh token when an access token is revoked; actual policy should be published.

**6. Does revoking a refresh token relate to already issued access tokens?**

Potentially. RFC 7009 recommends that an AS supporting access-token revocation should invalidate access tokens based on the same grant; the specific mechanism must be implemented.

**7. Why might clearing browser cookies not revoke an access token?**

Because session cookies and access tokens/grants at the AS are two different kinds of state. The browser forgetting a cookie does not make the AS automatically change `revoked_at`.

**8. Once the AS has committed revoke T, can an RS still accept T?**

Possibly during the cache TTL/replication lag window or for requests already authorized before revocation. That limit must be designed and measured.

**9. Are opaque access tokens more instantly revocable than JWTs in every case?**

No. Opaque tokens typically support state checks at the AS, but caches/replicas still create delay. JWTs can be revoked before `exp` if there is an additional state mechanism.

**10. How does revocation differ from introspection?**

Revocation **changes validity**; introspection **queries validity/metadata** of a token. An introspection call does not by itself revoke a token.

**11. Why does revocation need to be idempotent?**

So retries or repeated requests do not resurrect tokens, create conflicting states, or disclose token existence.

**12. If restoring an old database loses revocations, what is the safe solution?**

Replay revoke events from a trusted source or invalidate affected cohorts/grants, apply a restore gate, and fail closed; do not open traffic when revoked tokens could revive.

**13. An active token has scope `orders:read` but the user does not own the order—can the RS allow it?**

No. Token scope and state do not replace owner/tenant/ACL permissions.

**14. If a client secret is leaked, is revoking one access token enough?**

Not necessarily. An attacker can request new tokens if still able to use the client secret; credentials must be rotated and other grants/tokens evaluated.

## 33. References

- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): endpoint, `token`, `token_type_hint`, response semantics, and impact scope.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, metadata, and opaque token state verification at the RS.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): AS/RS/client roles, grants, access/refresh tokens, and client authentication.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): Bearer tokens, `invalid_token`, `insufficient_scope`, and token protection requirements.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): mitigating access/refresh token risks, rotation, and replay.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519.html): `exp` time claim and how JWTs self-carry data.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): scoping access tokens to protected resources/audiences.
- [RFC 8705 — Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): client authentication and reducing risk from leaked token use.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): sender-constrained tokens and replay risk.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693.html): controlled token exchange across contexts/downstream.
- [OpenID Connect RP-Initiated Logout](https://openid.net/specs/openid-connect-rpinitiated-1_0.html): example of a separate OIDC logout mechanism, not identical to OAuth token revocation.

> **Key takeaway:** **Token revocation is the mechanism for proactively terminating OAuth credential validity before expiration**. RFC 7009 standardizes how authorized clients request the AS to revoke, while RFC 7662 helps RSs observe the result via `active`. Revoking access tokens, refresh tokens, grants, and logout have **different scopes**; you must clearly design caller authorization, one-way updates, concurrency, cache/replication, fail-closed behavior, and backup/restore. With opaque access tokens, the most important thing is not just **that the AS committed the revoke**, but **that RSs actually stop accepting the token within the committed limit**.
