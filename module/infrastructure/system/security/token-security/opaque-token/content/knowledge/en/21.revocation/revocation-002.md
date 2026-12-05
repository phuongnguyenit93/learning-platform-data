# Revocation Endpoint

In the **Revocation** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, this lesson focuses on the **token revocation endpoint**: the interface for an authorized OAuth client to request the **Authorization Server (AS)** to invalidate an access token or refresh token before the token expires. The primary standard is **RFC 7009 — OAuth 2.0 Token Revocation**.

The lesson places the revocation endpoint in a system using **opaque access tokens**. The token does not carry state that a Resource Server (RS) can reliably read from the string; the AS manages the state, while the RS typically verifies via **RFC 7662 Token Introspection**. Therefore, a successful revocation request at the AS only truly protects the API when **the introspection path, data replicas, caches, and RS policies** all honor the new state.

**Objectives after this lesson:**

1. Know what the revocation endpoint is used for, who may call it, and how to send an HTTP request per RFC 7009.
2. Distinguish `token`, `token_type_hint`, client authentication, and token type `Bearer`.
3. Understand why RFC 7009 returns **`200 OK` even for invalid/already revoked tokens**, and when `unsupported_token_type` or `503` errors appear.
4. Distinguish the impacts of revoking an **access token**, a **refresh token**, an authorization grant, and a login session.
5. Design authoritative revoked-state storage that prevents tokens from being "resurrected" via replicas/caches.
6. Analyze **end-to-end revocation latency** when the RS caches introspection results.
7. Handle network errors, retries, auditing, credential protection, and testing without turning the endpoint into a token-probing tool.

## 1. What problem does token revocation solve?

An access token typically has an **expiration**. If you only wait for `exp` or `expires_at`, a stolen token can still be used until expiration, within the scope of its audience, scope, and resource permissions.

**Revocation** allows the AS to decide that a token is **no longer valid before its expiration time**.

Example:

```text
10:00:00  AS cấp opaque access token T
          lifetime = 900 giây; hết hạn 10:15:00
          audience = reports-api
          scope    = reports:read

10:04:00  Worker nghi token T đã lộ trong log
10:04:10  Client/operator yêu cầu thu hồi T tại AS
10:04:11  AS ghi quyết định revoked thành công

Từ sau thời điểm thu hồi có hiệu lực theo hợp đồng:
          introspection mới của T phải dẫn tới inactive,
          kể cả 10:15:00 chưa tới.
```

This is why expiry and revocation need to be designed together. **Expiry** sets a pre-known time bound; **revocation** handles events requiring a credential to lose validity early.

### Real-world scenarios

- The user clicks "Disconnect app" and the client revokes the held tokens.
- The application logs out and does not want to keep using the old refresh token.
- An administrator discovers an access token was written to logs or accidentally shared.
- A device is lost and the corresponding credentials need to be invalidated.
- An OAuth client ceases operations or has its access rights withdrawn.
- A security incident requires locking a grant or all related tokens per policy.

**Not every scenario is solved merely by calling `/revoke` once.** If you must revoke tokens in bulk, lock a client, or terminate a login session, the AS may need separate administrative mechanisms and grant/subject-based revocation policies.

## 2. Where does the revocation endpoint sit in OAuth?

Components:

| Component | Responsibility |
| --- | --- |
| **OAuth Client** | Holds issued credentials and requests the AS to revoke tokens it is authorized to manage |
| **Authorization Server (AS)** | Authenticates caller, verifies revocation permission, updates token/grant state, and returns result per RFC 7009 |
| **Revocation Endpoint** | HTTP interface provided by the AS for revocation requests |
| **Token/Grant Store** | State source or part of the authoritative source for tokens, expiration, and revoked decisions |
| **Introspection Endpoint** | AS interface for RSs to ask whether a token is still active, per RFC 7662 |
| **Resource Server (RS)** | Validates tokens and resource permissions; may cache introspection within limits |
| **Gateway/Replica/Cache** | Can improve performance, but must control stale state and read/write permissions |

**The revocation endpoint differs from the introspection endpoint.** An authorized client calls revocation to **request a state change**; the RS uses introspection to **read state** for request authentication.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant DB as Token / Grant Store
    participant RS as Resource Server

    C->>AS: POST /oauth2/revoke + token + client auth
    AS->>AS: Xác thực caller, kiểm tra quyền thu hồi
    AS->>DB: Cập nhật token hoặc grant sang trạng thái revoked
    DB-->>AS: Commit trạng thái
    AS-->>C: 200 OK (không tiết lộ token tồn tại hay không)

    C->>RS: API request nếu còn bản sao token cũ
    RS->>AS: POST /oauth2/introspect khi cần kết quả mới
    AS->>DB: Đánh giá trạng thái, expiry, revocation
    DB-->>AS: Token không hoạt động
    AS-->>RS: 200 OK + active=false
    RS-->>C: 401 invalid_token
```

The diagram illustrates the case where introspection **reads the new state**. If the RS or AS is using a stale cache/replica, a **window accepting the revoked token** can exist, as analyzed in later sections.

## 3. How does RFC 7009 specify the request?

RFC 7009, Section 2.1, specifies that the client sends an **HTTP POST** to the revocation endpoint with an **`application/x-www-form-urlencoded`** payload.

An illustrative request:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <CLIENT_AUTHENTICATION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<FORM_ENCODED_TOKEN>&token_type_hint=access_token
```

In a real request, placeholders must be replaced with properly **form-encoded** data. Fields:

| Parameter | Required | Meaning |
| --- | --- | --- |
| `token` | **REQUIRED** | The access token or refresh token value the caller wants to revoke |
| `token_type_hint` | **OPTIONAL** | Hint about the credential type for AS lookup, such as `access_token` or `refresh_token` |
| Client authentication | Per client type and AS contract | Proves the caller is a client authorized to request the operation |

**Do not use HTTP GET to revoke tokens.** Do not place tokens in query strings because URLs easily enter access logs, browser history, tracing, or intermediaries.

### 3.1. The revocation endpoint uses TLS

The client must access the AS over **TLS** and verify the server's certificate/identity. This request contains sensitive credentials. Do not let a client arbitrarily replace the revocation endpoint with a URL coming from a web page, an opaque token, or an untrusted header.

The AS can publish the revocation URL via **Authorization Server Metadata per RFC 8414**, if supported. Only use metadata from an **accepted and verified issuer**; do not treat discovery from an arbitrary URL as a trusted source.

### 3.2. Form encoding is a security and compatibility requirement

Do not concatenate strings by directly appending the raw token:

```typescript
// SAI nếu token chứa +, &, = hoặc ký tự cần escape:
const bodyWrong = "token=" + rawAccessToken;
```

Specifically in `application/x-www-form-urlencoded`, `+` is decoded into a space. An opaque token containing `+` can be altered if not form-encoded.

Use a standard encoding library:

```typescript
const body = new URLSearchParams();
body.set("token", rawAccessToken);
body.set("token_type_hint", "access_token");

// Dấu + trong raw token sẽ được form-encode thành %2B.
const encodedBody = body.toString();
```

**The raw token must be preserved identically from client to AS.** Tokens are case-sensitive strings and must not be trimmed, lowercased, Unicode-normalized, or arbitrarily decoded/re-encoded.

### 3.3. Only revoke tokens within the caller's authority

Revocation is not a tool for a client to invalidate tokens of **any** user or application. The AS must determine which credentials a caller is permitted to revoke based on client registration and policy. Including `client_id` in the request **is not proof of token ownership**; the AS must authenticate and check server-side.

## 4. Client authentication when calling the revocation endpoint

RFC 7009 requires applying client authentication when appropriate, aligned with the RFC 6749 model.

### 4.1. Confidential client

A backend/workload can use methods supported by the AS:

- `client_secret_basic` via HTTP Authorization when appropriately configured.
- `private_key_jwt`: signing a client assertion with a private key.
- `tls_client_auth` or `self_signed_tls_client_auth`: authenticating with mTLS, per RFC 8705.
- Other methods per registered profile and metadata.

For example, `client_secret_basic` uses a Basic header over TLS. **This Basic header contains the OAuth client authentication credential**, not the bearer access token being revoked.

### 4.2. Public client

Public clients such as browser or mobile apps cannot hold long-lived client secrets like backend confidential clients. The AS applies identification and access controls appropriate to public clients and the issued token types. **Do not embed a public client secret in an SPA/mobile app and treat revoke requests as strongly authenticated.**

Whether the AS supports revocation for public clients, how tokens are bound to the client, and anti-abuse measures must be defined in the AS security contract.

### 4.3. The AS must also check token ownership

Two steps must be distinguished:

1. **Caller authentication/identification:** who is calling?
2. **Revocation authorization:** is that caller permitted to revoke **this token**?

If client A tries to submit a token owned by client B:

```text
caller client_id = orders-web
token issued_to  = billing-worker

=> Không được thu hồi token của billing-worker
   chỉ vì orders-web biết chuỗi token.
```

If merely knowing a token allowed revoking another client's token, the revocation endpoint would become a **denial of service** tool.

**Do not use the token submitted in the `token` parameter as the caller authentication credential when policy requires independent client authentication.** The token to revoke and the credential proving the right to revoke serve different roles.

## 5. `token_type_hint`: a lookup hint, not proof

RFC 7009 defines `token_type_hint` as an optional parameter. Common values:

- `access_token`: the client is submitting an access token.
- `refresh_token`: the client is submitting a refresh token.

Example:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<FORM_ENCODED_TOKEN>&token_type_hint=refresh_token
```

**`token_type_hint` is not equivalent to `token_type` in a token response.**

| Field | Where it appears | Example | Meaning |
| --- | --- | --- | --- |
| `token_type_hint` | Revocation request, introspection request | `access_token`, `refresh_token` | Hint on where the AS should look up the credential |
| `token_type` | Token endpoint response | `Bearer`, `DPoP` | Mechanism for the client to present the access token |
| `token_type` | Introspection response if present | `Bearer` | Metadata about token type per RFC 6749 |
| `active` | Introspection response | `true` / `false` | Token state according to the AS |

The AS **may ignore the hint** and look up per its own rules. The hint does not prove the token was issued, is still valid, or belongs to the calling client. With an incorrect hint value for a valid token, the AS still needs to apply lookup policy per the RFC and actually supported token types.

**Do not authorize based on `token_type_hint=refresh_token`.** That is self-asserted data from the caller; the AS must determine the actual credential from authoritative state.

## 6. Success response: `200 OK` even for invalid tokens

The most important point of RFC 7009: the revocation endpoint returns **HTTP `200 OK`** when the token has been successfully revoked **or** when the client sends an invalid/unknown token in an authorized context.

Example:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Pragma: no-cache
Content-Length: 0
```

**Do not return a JSON describing whether the token existed, whom it belonged to, or whether it was previously active.**

### Why the same `200` status?

If responses differed for real tokens versus nonexistent tokens, callers could use the endpoint as a **token-probing oracle**. Keeping the outcome identical helps limit information disclosure.

| Client input | Typical result when request is valid and caller is processed | What can be inferred from 200? |
| --- | --- | --- |
| Active token, caller authorized to revoke | `200 OK` | Request was processed; no metadata received |
| Previously revoked token | `200 OK` | Cannot tell whether token ever existed |
| Expired/unrecognized token by AS | `200 OK` | Cannot tell whether token ever existed |
| Invalid random token | `200 OK` | No proof token ever existed |
| Invalid client credential | Client authentication error | Not a successful revocation |
| Unsupported token type | Possible `unsupported_token_type` error | Must fix integration, do not assume revoked |

**`200` confirms the operation was processed by the AS per revocation semantics, not proof that the token was previously active.** There is no need for the client to introspect every token just to prove it was ever valid.

### Idempotency from the caller's perspective

Calling revoke on the same token multiple times **must not resurrect the token**, and valid requests can all receive `200`. This lets clients retry safely when unsure whether the first response arrived.

However, **state-outcome idempotency** does not replace caller authentication/authorization: an invalid client or malformed request can still be rejected by the AS.

## 7. Error responses: distinguishing request errors from token state

Some cases are not successful revocations:

| Scenario | Behavior to understand |
| --- | --- |
| Missing required `token` parameter | Malformed request, usually `invalid_request` error |
| Confidential client authenticates incorrectly | `invalid_client` error or rejection at TLS/mTLS layer |
| AS does not support revoking the submitted token type | `unsupported_token_type` per RFC 7009 |
| AS outage, overload, or unable to persist state | HTTP 5xx, possibly `503 Service Unavailable` |
| Wrong revocation URL or untrusted TLS certificate | Connection/config error; do not consider revoked |
| HTTP 200 with empty response | Normal revocation endpoint result |
| HTTP 200 with already nonexistent token | Not an error; avoids disclosing existence |

### `unsupported_token_type` error

RFC 7009 adds the `unsupported_token_type` error code when the AS does not support revoking the requested token type.

Illustrative example:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{
  "error": "unsupported_token_type"
}
```

**Do not infer that the `token_type_hint` value alone always determines this error**. The AS must rely on actual token type support and processing per the spec/contract, not reject by default simply because the caller's hint does not match the stored token.

### `503 Service Unavailable` case

RFC 7009 discusses the scenario where the server is temporarily unable to handle revocation. When receiving `503`, the client **must not assume the token has been revoked**; the token may still exist and remain valid at the AS/RS. It may retry after an appropriate, bounded delay and honor `Retry-After` guidance if present.

**Do not equate "network timeout" with "AS confirmed revocation failed".** The request may have committed while the response was lost. The client needs to handle the **uncertain** state rather than asserting it is revoked or still active.

## 8. Revoking access tokens vs refresh tokens: impacts are not identical

An OAuth grant can produce multiple credentials:

```text
Authorization Grant G
   |
   +-- Refresh Token R
   |
   +-- Access Token A1 (lifetime 15 phút)
   +-- Access Token A2 (nếu sau đó được cấp/rotate)
```

**Revoking one token can affect other tokens depending on token type and AS policy.** This is a crucial difference to avoid creating false security expectations.

### 8.1. When revoking a refresh token

If the client revokes `R`, the AS must prevent `R` from being used to obtain new tokens. According to **RFC 7009**, when the AS supports access token revocation, the AS **SHOULD** also invalidate access tokens based on the same authorization grant when the refresh token is revoked.

Note:

- `SHOULD` is a strong standard recommendation, not a guarantee that **every AS implementation cascades identically in every configuration**.
- The token–grant relationship must be reliably stored or reconstructed by the AS.
- Caches/replicas can create an **observation lag** at the RS after the AS has updated state.
- Clients must test the actual cascade policy rather than assuming logout/refresh token revocation immediately invalidates every access token across all APIs.

### 8.2. When revoking an access token

If the client revokes access token `A1`, the AS must prevent `A1` from continuing to be accepted per policy. Regarding the related refresh token, **RFC 7009 allows the AS MAY revoke the corresponding refresh token**, though not every AS is required to do so.

Consequence: `A1` being revoked **does not necessarily** prevent the client from using a still-valid refresh token `R` to obtain `A2`.

### Relationship table

| Operation | Primary outcome | Impact on other tokens |
| --- | --- | --- |
| Revoke access token `A1` | `A1` inactive per AS | AS **MAY** revoke corresponding refresh token, per policy |
| Revoke refresh token `R` | `R` cannot refresh | AS supporting access token revocation **SHOULD** invalidate access tokens of the same grant |
| Revoke entire grant `G` via admin mechanism | Grant can no longer be used per policy | Must clearly specify which tokens are invalidated and when |
| Log out application session | Client deletes credential usage state | Does not automatically ensure AS revoked all tokens if not called and processed |
| Disable OAuth client | Can block issuing new tokens | Validity of already issued access tokens depends on AS policy |

**Note:** a `200 OK` response from the revocation endpoint does not itself provide a list of related tokens that were revoked. Server-side policy must be documented and tested.

## 9. Revocation is not synonymous with logout, expiry, or introspection

| Mechanism | Function | Who typically calls it? | Does it change token state? |
| --- | --- | --- | --- |
| **Expiry** | Token reaches its scheduled lifetime | AS/RS enforce by time | Effectively yes, without needing a write operation |
| **Revocation (RFC 7009)** | Requests token invalidation before expiry | Authorized OAuth client | Yes, per AS state/policy |
| **Introspection (RFC 7662)** | Asks if token is active and gets metadata | Authenticated/authorized RS | **No**, it is a read verification interface |
| **OAuth token endpoint** | Issues access tokens or uses refresh tokens | OAuth client | Issues new credentials; may rotate per policy |
| **Application logout** | Ends client's local session | User/client | Does not automatically revoke tokens at the AS |
| **OIDC RP-Initiated Logout** if present | Coordinates session logout at OpenID Provider | RP/client per OIDC | Does not automatically mean all access tokens are revoked |
| **Admin grant/session revoke** | Administrative policy invalidating multiple credentials | Operator/AS | Depends on system contract |

### A common business-logic mistake

The user clicks "Logout"; the frontend only clears the access token from memory. Someone holding a previous copy of the token **can still use it** if the token remains active and accepted by the RS.

Protective measures depend on the model:

- Revoke appropriate tokens via the AS when policy requires.
- Clear local credentials and related sessions/cookies.
- Revoke refresh tokens/grants to prevent obtaining new tokens.
- Check cache/invalidation and remaining token lifetime.
- Ensure the RS still checks scope/audience/object permissions if a bearer token leaks.

**Clearing a credential from the browser does not mean the AS has revoked it.**

## 10. Source of truth for revocation state

For opaque access tokens, the AS typically stores or retrieves:

- A token lookup identifier that does not expose the raw bearer token.
- Issuer, client, subject/service principal, and grant.
- Granted scopes and audiences.
- `issued_at`, `expires_at`, `not_before` if present.
- `revoked_at` mark or equivalent revocation status.
- Version/epoch to prevent replicas from overwriting newer state.
- Sender-constraint metadata when the token is bound with mTLS/DPoP.

A logical state model:

```mermaid
stateDiagram-v2
    [*] --> Issued: AS phát hành hợp lệ
    Issued --> Active: Đến thời gian bắt đầu
    Active --> Expired: Hết expires_at
    Active --> Revoked: Revocation/Policy
    Issued --> Revoked: Revoke trước lúc có hiệu lực
    Issued --> Expired: Hết thời hạn
    Expired --> [*]
    Revoked --> [*]
```

This is a **logical state diagram**, not requiring all values in a single column. `Expired` can be a clock-calculated condition; `Revoked` can be a tombstone or timestamp mark in the token/grant store.

### Important invariant

**A revoked token must not automatically revert to active due to stale replicas, failover, or cleanup.** If permission is to be granted again, the client must request a **new token** through a valid flow.

Similarly, an expired token must not become active simply because the record has not yet been purged from the database.

## 11. Storing tokens and revocations securely at the AS

The AS can generate opaque access tokens using a CSPRNG and store a **one-way lookup identifier**, rather than the raw token in databases/logs.

Design example:

```text
raw_access_token = base64url_no_padding(CSPRNG(32 bytes))
token_lookup_id  = HMAC_SHA256(token_lookup_secret, raw_access_token)
```

This is an **illustrative architectural choice**; RFC 7009 does not mandate using HMAC. The lookup key must be protected and rotated; the HMAC domain/issuer should be properly bound to avoid store collisions.

### Minimal schema

```sql
CREATE TABLE oauth_tokens (
    token_lookup_id BYTEA PRIMARY KEY,
    issuer_id       TEXT NOT NULL,
    client_id       TEXT NOT NULL,
    grant_id        TEXT,
    token_kind      TEXT NOT NULL,
    subject_id      TEXT,
    issued_at       TIMESTAMPTZ NOT NULL,
    expires_at      TIMESTAMPTZ NOT NULL,
    revoked_at      TIMESTAMPTZ,
    state_version   BIGINT NOT NULL DEFAULT 1
);

CREATE INDEX oauth_tokens_by_grant
    ON oauth_tokens (issuer_id, grant_id);

CREATE INDEX oauth_tokens_by_expiration
    ON oauth_tokens (expires_at);
```

`token_kind` can be `access_token` or `refresh_token` in the internal model. It does **not** replace `token_type` such as `Bearer` in the token endpoint response.

A real AS may use a relational database, key–value store, event log, or other token registry. The goal is **producing authoritative, consistent decisions**, not mandating a single schema.

### Do not store raw tokens in logs

From the revocation request, the AS receives the `token` value sufficient for lookup. Do not log the body, do not store raw tokens in metric labels or error stacks. If event correlation is needed, use `token_lookup_id` with strict access control or a non-credential audit ID/fingerprint.

## 12. Handling revocation atomically and preventing token "resurrection"

A conditional revocation approach:

```sql
-- :lookup_id được AS tính từ token nhận qua request.
-- :issuer_id và :authenticated_client_id đến từ cấu hình/xác thực
-- đáng tin cậy, không chỉ từ tham số client_id tự khai.

UPDATE oauth_tokens
SET revoked_at = CURRENT_TIMESTAMP,
    state_version = state_version + 1
WHERE token_lookup_id = :lookup_id
  AND issuer_id = :issuer_id
  AND client_id = :authenticated_client_id
  AND revoked_at IS NULL
RETURNING token_kind, grant_id, state_version;
```

If no row is updated, the token may already be revoked, nonexistent, belong to another client, or have been purged; **do not return details of token existence to the caller via the public response**. The AS must still enforce appropriate authentication/authorization and auditing.

### What is missing from the SQL example

- Checking revocation permission per **grant, client registration, and delegated policy**, not necessarily just `client_id`.
- If the token is a refresh token, executing the **cascade policy** on access tokens of the same grant when applicable.
- Controlling transaction isolation, concurrent revoke, failover, and replication.
- Ensuring no stale retry/consumer **overwrites `revoked_at` back to NULL**.
- Supporting tokens managed in another store or authenticated via another profile.
- Bounding tombstone retention time to serve replication/audit without exposing credentials.

### Transaction diagram when cascading by grant

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Revocation Endpoint
    participant DB as Authoritative Token/Grant Store
    participant EV as Invalidation Channel
    C->>R: POST token=R + client authentication
    R->>R: Xác thực và kiểm tra quyền thu hồi R
    R->>DB: Begin transaction
    R->>DB: Mark refresh token R revoked
    opt Policy revoke access tokens cùng grant
        R->>DB: Mark linked access tokens revoked
    end
    DB-->>R: Commit thành công
    R-->>C: HTTP 200 OK
    R-->>EV: Phát sự kiện invalidate cache (nếu thiết kế)
```

The commit-and-emit pattern needs to avoid **losing events between transaction and publish**. A **transactional outbox** or equivalent mechanism can be used. Invalidation events should carry protected IDs and versions; do not broadcast raw bearer tokens over an event bus.

**Note on immediacy:** the revoke decision at the authoritative source can commit immediately, but AS replicas and RS caches still have latency. Do not claim "instant revocation across all RSs" when the architecture does not guarantee it.

## 13. Introspection after revocation: `active=false`

When an RS receives an opaque token, it can query the AS via RFC 7662:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<FORM_ENCODED_ACCESS_TOKEN>&token_type_hint=access_token
```

If the AS has recorded revoked and introspection sees the new state, the response is typically:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

**Distinguish the two HTTP 200 responses:**

| Endpoint | What does HTTP 200 say? | What does the body mean? |
| --- | --- | --- |
| **Revocation** `/revoke` | AS processed the revocation request per contract | Usually no body; does not prove token ever existed |
| **Introspection** `/introspect` | AS processed the state query request | `active:false` means **token inactive**, despite HTTP 200 |
| **Resource Server** `/reports` | Business API request succeeded | Only when RS verified token and permissions |

**Common mistake:** seeing introspection return HTTP 200 and assuming the bearer token is valid. What decides is the boolean **`active`** field and subsequent checks, not HTTP status 200.

### What must the RS check?

Even if introspection returns `active:true`, the RS must check:

1. The result comes from a **trusted AS**, bound to the right issuer/tenant.
2. Audience matches the current API.
3. Scope is sufficient for the method and route.
4. `exp`/`nbf` when present and per contract; do not use expired tokens.
5. Principal/client has permission on the **object/tenant**.
6. mTLS/DPoP sender constraint when required by profile.

**An active token does not automatically grant permission to every resource.** Revocation and authorization are separate control layers.

## 14. Introspection caching and revocation enforcement latency

This is a central problem with opaque tokens.

Suppose:

```text
10:00:00  RS introspect T:
          active=true, exp=10:15:00
          RS cache TTL=30 giây

10:00:05  AS revoke T và commit trạng thái mới
10:00:10  Client gửi T tới RS
          RS vẫn có thể dùng cache active cũ

10:00:30  Cache ở RS hết hạn
          RS introspect lại và nhận active=false
```

**Successful revocation at the AS does not mean every RS immediately knows.** While an RS holds an unexpired `active:true` result in cache, it may continue allowing policy-matching requests until the cache is invalidated or its TTL expires.

### Active cache TTL formula

If introspection returns `exp` in Unix seconds:

```text
remaining = exp - trusted_now - safety_margin
effective_ttl = max(0, min(configured_cache_ttl, remaining))
```

With a token having only 7 seconds left while configured TTL is 30 seconds, the RS must not keep the active cache past expiry. If `exp` is missing, the RS needs a short TTL and clear contract, **never inferring the token has no expiration**.

### Sources that make revocation slower than RS caching

1. AS writes revoke to primary, but **introspection reads an unsynchronized replica**.
2. AS has an **internal cache** of token/grant state.
3. RS has an **introspection cache** whose TTL has not expired.
4. Invalidation events arrive late, are lost, or are processed out of order.
5. API Gateway has its own token validation cache layer before the RS.
6. Multi-region deployments have clock skew, failover, or partitions.

End-to-end latency should generally be measured as **the time from revoke commit to the last request the RS still accepts**, rather than looking at a single TTL value.

### Table of strategies to reduce stale state

| Strategy | Benefit | Trade-off |
| --- | --- | --- |
| Short RS cache TTL | Reduces stale active window | Increases introspection load and latency |
| No caching on sensitive routes | Checks fresh state frequently | Strong dependency on AS availability |
| Invalidation events from AS | Reduces lag when cache has longer TTL | Lost/out-of-order events must be handled |
| AS reads primary or quorum | Reduces replica lag after revoke | Higher cost and latency |
| Short token lifetime | Reduces maximum time a leaked token can be used | Increases need to request new tokens |
| Sender-constrained token | Reduces abuse potential if only token leaks | Adds mTLS/DPoP complexity |
| Mark grant/client epoch | Easy to invalidate a group of tokens per policy | Must propagate epoch and check on all read paths |

**No single TTL parameter guarantees "instant revocation" for a distributed system without a specific consistency contract.**

## 15. Negative caching, tombstones, and state versioning

### 15.1. Caching `active:false`

An RS or AS might want to briefly cache inactive results to reduce load when spammed with random tokens. However:

- A **newly issued** token could be returned as false inactive by an AS replica due to read-after-write lag.
- Caching negative results for too long increases client errors.
- Do not cache timeouts/HTTP 5xx as a conclusion of **AS-verified inactive token**.

You must distinguish **authoritative negative evidence** from **inability to verify due to infrastructure**.

### 15.2. Revocation tombstone

When deleting a token record immediately upon revocation, a stale replica or faulty event replay could bring back the old active record. Systems can store a **revocation tombstone** or `revoked_at` status so that read paths converge on inactive.

The tombstone needs to persist long enough relative to token TTL, replication windows, and recovery policies. This is a design choice; the goal is that **a revoked token cannot be resurrected**.

### 15.3. Versions and invalidation

Example:

```text
token state_version = 8  -> active
revoke commit        -> state_version = 9, revoked=true

Một consumer đến muộn gửi version 8:
  không được ghi đè version 9
```

Versions help detect stale updates, but **do not replace** a consistent read source: a replica that has not seen version 9 can still return version 8. Propagation lag must be monitored and failover handled.

## 16. What should the client do when calling revoke?

The client needs to manage **local state** separately from **state at the AS**.

### 16.1. Recommended sequence on logout/disconnect

1. Identify the tokens/refresh tokens and grants to revoke per policy.
2. Stop using those credentials for **new requests** on the client as soon as the user/operator requests cancellation.
3. Send the request to the **trusted configured revocation endpoint**; authenticate the client appropriately.
4. If the AS returns `200 OK`, record that revocation was processed; **no need for the AS to disclose whether the token existed**.
5. On transient errors, **do not claim revoked**; may retry with limits per policy while not using the token client-side.
6. Delete local credentials per policy after processing (or minimally retain in a secure revoke queue if retry is needed).
7. If immediate protection is needed because a credential leaked, execute incident/admin revoke procedures, rather than merely waiting for background retries.

### 16.2. Do not keep secret tokens in an uncontrolled retry queue

To retry on network failure, the system may need to temporarily hold the token value to resend. The token remains a **credential** during that time; do not put it into queues viewable via shared dashboards, public DLQs, or unencrypted/unrestricted message payloads.

If the system has an AS-side token ID/grant ID and an authoritative admin API, some incident flows can revoke by internal identifier, avoiding distributing raw tokens. This depends on the AS and **is not mandatory under RFC 7009**.

### 16.3. Do not distinguish success by prior token state

The client should not automatically send introspection using an unauthorized credential just to confirm "did the token exist before revocation?". If enforcement verification is needed, use authorized monitoring or security testing procedures at the RS/AS.

## 17. TypeScript example calling the revocation endpoint safely

The code below illustrates a **properly formatted HTTP request** for a confidential OAuth client using Basic client authentication. In production, credentials must be supplied from a secret manager, not hardcoded. For mTLS or `private_key_jwt`, the HTTP client must be configured with the corresponding authentication mechanism.

```typescript
type TokenKind = "access_token" | "refresh_token";

type RevokeResult =
  | { status: "acknowledged" }
  | { status: "retryable"; httpStatus?: number }
  | { status: "rejected"; httpStatus: number };

type RevokeInput = {
  token: string;                 // Không bao giờ log giá trị này
  tokenTypeHint?: TokenKind;
  revocationEndpoint: string;    // URL tin cậy đã cấu hình
  clientBasicAuthorization: string; // "Basic ..." từ secrets bảo mật
  signal?: AbortSignal;
};

async function revokeToken(input: RevokeInput): Promise<RevokeResult> {
  if (
    !input.revocationEndpoint.startsWith("https://") ||
    input.token.length === 0 ||
    !input.clientBasicAuthorization.startsWith("Basic ")
  ) {
    throw new Error("Invalid revocation configuration");
  }

  // Form encoder chuẩn giữ đúng token, kể cả dấu + / = &.
  const form = new URLSearchParams();
  form.set("token", input.token);
  if (input.tokenTypeHint) {
    form.set("token_type_hint", input.tokenTypeHint);
  }

  let response: Response;
  try {
    response = await fetch(input.revocationEndpoint, {
      method: "POST",
      headers: {
        "Content-Type": "application/x-www-form-urlencoded",
        "Authorization": input.clientBasicAuthorization,
        "Accept": "application/json"
      },
      body: form.toString(),
      redirect: "error",
      cache: "no-store",
      signal: input.signal
    });
  } catch {
    // Network error/timeout: không biết AS đã commit revoke hay chưa.
    // Caller phải ngừng dùng token local và retry theo policy.
    return { status: "retryable" };
  }

  if (response.status === 200) {
    // Cả token không tồn tại và token vừa revoke đều nhận 200.
    return { status: "acknowledged" };
  }

  if (response.status === 503 || response.status >= 500) {
    return {
      status: "retryable",
      httpStatus: response.status
    };
  }

  // invalid_client, invalid_request, unsupported_token_type...
  // Không in request body, Authorization hoặc raw token khi báo lỗi.
  return {
    status: "rejected",
    httpStatus: response.status
  };
}
```

### Limitations to address in production

- Trusted URLs must come from **verified issuer configuration/metadata and an allowlist**, not just checking an HTTPS prefix. Blocking redirects is a secondary safeguard against leaking tokens to other endpoints.
- **Finite timeouts** and request cancellation, bounded retries/backoff/jitter, rate limits, and `Retry-After` handling are needed when appropriate.
- Validate runtime types and token/credential sizes; never pass raw `RevokeInput` to a logger.
- Default `fetch` does not express mTLS configuration for every runtime. When using mTLS, configure certificates/keys per supported HTTP transport and TLS trust policy.
- `acknowledged` means the request was processed by the AS per 200 semantics, **not proof the token was previously active**, and not a guarantee all RS caches are invalidated.
- In multi-instance applications, logout state and retry queues must be appropriately synchronized/controlled.
- **Do not** use the HTTP status of a revocation response to infer access permission on an API resource.

### Usage example

```typescript
const outcome = await revokeToken({
  token: tokenToRevoke,
  tokenTypeHint: "refresh_token",
  revocationEndpoint: trustedIssuerRevocationUrl,
  clientBasicAuthorization: secureClientAuthHeader
});

if (outcome.status === "acknowledged") {
  // Ngừng dùng credential đã chọn. Dữ liệu local xóa theo policy.
} else if (outcome.status === "retryable") {
  // Không dùng token local nữa; ghi nhận pending revocation an toàn.
} else {
  // Báo lỗi cấu hình/quyền với thông tin không chứa secret.
}
```

The variables `tokenToRevoke`, `trustedIssuerRevocationUrl`, and `secureClientAuthHeader` are data supplied by the application from trusted sources; the example does not implement secret management itself.

## 18. Network errors, timeouts, and retries: do not report revoke success prematurely

An important failure mode:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Revocation Endpoint
    participant DB as Token Store
    C->>AS: POST /revoke token T
    AS->>DB: Ghi T revoked và commit
    DB-->>AS: OK
    AS--xC: Response bị mất do mạng
    Note over C: Client không biết server đã commit hay chưa
    C->>AS: Retry cùng request theo policy
    AS->>AS: T đã revoked hoặc không còn tồn tại
    AS-->>C: 200 OK
```

Thanks to the identical `200` behavior for already revoked/invalid tokens, the client can retry without knowing the prior state. However, retries need:

- A bounded number of attempts.
- Appropriate backoff and jitter when the AS is overloaded.
- Never using a token whose cancellation the user requested to make new API calls.
- Never logging tokens or client credentials on HTTP errors.
- Not repeatedly retrying bad requests like `invalid_client` or `unsupported_token_type` as transient errors.
- Alerting/operational procedures when revocation cannot be confirmed and the token is at risk of exposure.

**An HTTP 503 or network timeout must not be logged into audit as "revoked confirmed".** The status should be `pending` or `unconfirmed` until a result is obtained per policy.

## 19. Securing the revocation endpoint against abuse

The revocation endpoint accepts sensitive credentials and has the power to invalidate them. The AS needs defenses:

### 19.1. Prevent using the endpoint as a token-probing tool

- Return `200` for invalid/already revoked tokens per RFC 7009.
- Do not return token issuer, subject, client, scope, or expiry metadata in the response.
- Do not distinguish token existence via detailed error messages to callers.
- Do not leak information via audits/dashboards that clients are not permitted to access.

**Timing side channels** may still exist due to different processing paths. Probing capability must be limited via rate limiting, monitoring, and lookup design; do not rely solely on having the same HTTP status to claim absolute anti-enumeration.

### 19.2. Prevent revoking another client's tokens

- Authenticate confidential clients using the proper method.
- For public clients, apply verifiable token–client bindings/authorization policies.
- Use token lookup + issuer/client/grant context as the update condition.
- Do not let callers arbitrarily choose a target `client_id` to revoke.
- Only authorized admin APIs may perform cross-client/bulk revocations per policy.

### 19.3. Defend against denial of service

- Limit request rate and token input size.
- Configure timeouts and concurrency limits on the token store.
- Do not scan the entire database for every junk token; use indexed lookups.
- Distinguish normal logout traffic from anomalous request floods.
- Do not emit cache invalidation events for every nonexistent random token string.
- Protect AS client credentials and certificates, with a rotation plan.

### 19.4. Do not freely redirect requests carrying tokens

If a reverse proxy returns a redirect from `https://auth.example.test/revoke` to another URL, an HTTP client automatically following it can leak the raw token or client authentication credential. The revocation endpoint must be explicitly configured and changed through a trusted process; clients should **not follow unverified redirects** when sending credentials.

## 20. Logging, tracing, and privacy

A revocation request can contain **two groups of secrets**:

1. **The token to be revoked** in the `token` form parameter.
2. **Client authentication credentials** in the Basic header, JWT assertion, or TLS key/cert context.

Neither may be recorded in logs, APM, distributed traces, or support tickets.

### Common leak sources

| Source | Data that should not be logged |
| --- | --- |
| AS access log | Raw request body `token=...` |
| API gateway / WAF | Authorization header and form body |
| HTTP client exception | `request.config.headers`, request data |
| Structured logger | Unredacted full request/response objects |
| APM trace | Form body or `http.request.header.authorization` |
| Metrics labels | Raw tokens, client secrets, high-cardinality fingerprints |
| Redis/cache debug | Raw bearer tokens used as keys |
| Incident ticket | Tokens copy/pasted from logs |

### Safe audit example

```json
{
  "event": "oauth.token_revocation_processed",
  "request_id": "req-584",
  "caller_client_ref": "inventory-worker-prod",
  "requested_kind_hint": "access_token",
  "http_status": 200,
  "duration_ms": 24
}
```

This is an **illustrative schema**; privacy rules also apply to `caller_client_ref`. Do not record a field like `token_found:true` in logs that might be exported to callers, as it could undermine anti-oracle goals.

If correlation by credential is needed, consider an **internal audit ID** or access/retention-restricted HMAC fingerprint, rather than raw bearer tokens.

## 21. Token revocation and sender-constrained access tokens

An access token can be:

- **Pure Bearer:** whoever holds the string can use it within permission limits if accepted by the RS.
- **mTLS certificate-bound** per RFC 8705: RS checks certificate thumbprint/binding.
- **DPoP-bound** per RFC 9449: RS verifies proof and key bound to the token.

**Sender constraints reduce abuse using only a copied token**, but do not eliminate the need for revocation:

- Private keys or certificates can also be compromised.
- Client permissions can be withdrawn before expiration.
- Grants can be canceled.
- Tokens may need invalidation when a user disconnects.
- AS/RS still must handle expired tokens and proper audience/scope.

For opaque certificate-bound tokens, introspection can return `cnf.x5t#S256`. After revocation, the AS must return inactive once the new state takes effect; prior to that, the RS must still verify sender binding on **every request**. **Do not rely solely on `Bearer` type or a valid certificate to skip checking `active`.**

## 22. How do opaque tokens and JWTs differ when revoked?

| Aspect | Opaque access token | JWT access token |
| --- | --- | --- |
| Where does RS verify state? | Typically via AS introspection and cache | Typically verifies signature/claims locally; may combine state check |
| Can AS mark revoked? | Yes, since AS manages token/grant state | Can have denylist/grant state, though signed JWT claims do not change on their own |
| Can lose validity before `exp`? | Yes, when RS observes new state | Yes, if RS applies additional suitable revocation/denylist/introspection mechanism |
| Delay from RS cache | Possible | Possible if using state/denylist cache |
| Modify token string after revoke? | Not needed | Cannot modify signed claims to "change `exp`"; must apply external state check |
| Audience/scope/object policy | Always required | Always required |

**RFC 7009 is an interface to request the AS to revoke a token; it does not automatically turn every issued JWT access token into one with instant revocation at every RS.** If the RS only verifies JWTs offline until `exp`, the AS needs an additional solution so the RS knows the token was revoked early.

Conversely, **opaque does not automatically guarantee instant revocation** if introspection and caching introduce delay.

## 23. Real-world scenario A: user disconnects an application

**Context:** Web App uses Authorization Code + PKCE, holding refresh token `R` and access token `A1`. The AS issues an opaque access token with audience `orders-api`, scope `orders:read`, TTL 15 minutes.

### Flow

1. User authorizes Web App to read orders through the AS.
2. AS issues `A1`, and may also issue `R` per policy.
3. Web App stores tokens using mechanisms appropriate to the client model, without logging raw tokens.
4. User selects **Disconnect**.
5. Client stops using local tokens and sends `POST /revoke` for `R` using appropriate client authentication.
6. AS processes revocation; if supporting access token revocation, per RFC 7009 the AS **SHOULD** invalidate access tokens of the same grant.
7. Client receives `200 OK`; clears local credentials/sessions per policy.
8. Orders API RS may still hold an active introspection cache from before revocation; when the cache expires or is invalidated, old tokens are rejected.
9. If the revocation response is lost due to network failure, the client **does not assert revoked was confirmed** and handles retry/alerting per policy.

### Points to verify in the contract

- Which grant does a refresh token belong to and which access tokens are linked to it?
- How does the AS apply cascading when revoking a refresh token?
- How long at most does the RS tolerate a stale introspection cache?
- Does disconnecting also end the OIDC session or only stop the OAuth grant?
- If refresh token rotation is used, how must the current credential or grant be revoked?

**There is no single guaranteed answer for all ASs** beyond the spec's rules and recommendations; this is implementation behavior that must be tested.

## 24. Real-world scenario B: access token leaked in logs

**Context:** Inventory Worker uses Client Credentials to obtain opaque access token `T`, audience `reports-api`, scope `reports:read`, 15-minute expiry. Reports API caches introspection for up to 20 seconds.

### Flow

| Time | Event | Meaning |
| --- | --- | --- |
| 09:00:00 | AS issues T | Token can be used with Reports API |
| 09:02:00 | Reports API introspects T, gets active | Cache holds evidence up to TTL |
| 09:02:05 | Operations discovers T in logs | Credential is at risk of exposure |
| 09:02:10 | Authorized client/admin calls revoke T | AS records revoked state |
| 09:02:11 | RS may still hold active cache | Stale window depends on TTL/invalidation |
| 09:02:20 | RS cache expires or is invalidated | New requests require fresh state |
| 09:02:21 | Introspection returns active=false | RS rejects T, typically 401 |

### Layered defense

- **Cut off the leak source:** fix logger/gateway/APM not to record tokens.
- **Revoke:** AS updates authoritative token state, per client/grant policy.
- **Shrink continued-use window:** cache invalidation and read consistency per threat model.
- **Limit impact:** narrow audience and scope, suitable TTL, object/tenant authorization.
- **Investigate:** use controlled auditing, do not copy raw tokens into tickets.
- **Fault tolerance:** AS outage must not cause RS to accept expired-cache tokens.

**Do not just delete log records and conclude the token is safe.** Revocation and handling log copies are two separate tasks.

## 25. Monitoring and SLOs for the revocation endpoint

Metrics to track:

- `POST /revoke` request rate, p50/p95/p99 latency, HTTP 4xx/5xx errors.
- Rates of `invalid_client`, `invalid_request`, `unsupported_token_type`, `503`.
- **Revocation commit** time at the authoritative state source.
- **Propagation lag** to AS introspection replicas and internal caches.
- **End-to-end enforcement lag**: from revoke commit to the last request the RS still accepts.
- Number of invalidated cache entries and rate of lost/delayed/out-of-order invalidation events.
- Rate of `active:true`/`active:false` introspection after controlled revoke events.
- Distribution of access token lifetimes, cache TTLs, and expired token counts.
- Client revocation retry rate and retries exceeding budget.
- Anomalous activity: many random tokens, a client trying to revoke tokens outside its authority.

### Separating operational metrics from sensitive data

Do not put `token`, `refresh_token`, client secrets, or token lookup HMAC keys into metrics. Use **low-cardinality** metric labels such as route template, HTTP status, reason enum, controlled internal issuer ID.

### Interpreting SLOs

An SLO can be documented as:

```text
Mục tiêu ví dụ (không phải chuẩn OAuth):
- Revocation endpoint p99 latency < 300 ms trong cùng vùng.
- Khi AS đã commit revoke, 99.9% các đường xác minh
  dừng chấp nhận token trong <= 15 giây.
- Route quản trị nhạy cảm không cho phép stale cache.
```

The numbers above are illustrative only. You must **measure at actual RSs**, across multiple regions and under replica lag conditions, not just measure the time `/revoke` takes to return `200`.

## 26. Revocation endpoint test matrix

| Scenario | Expectation |
| --- | --- |
| Authorized client sends `POST` with owned token | AS processes revocation per policy, typically `200 OK` |
| Request uses `GET` instead of `POST` | Not accepted as a valid revocation request |
| Request missing `token` | Request error, does not revoke other tokens |
| Token contains `+`, `/`, `=` | Form encoding preserves credential |
| Token already revoked, same client calls again | `200 OK`, does not resurrect token |
| Nonexistent token | `200 OK` per RFC 7009 semantics, does not disclose |
| Wrong client credentials | Does not revoke, client authentication error |
| Client A tries to revoke B's token | Not allowed to invalidate B's token |
| `token_type_hint=access_token`, actual token is another type | AS handles per lookup/hint policy, does not trust hint as proof |
| Token of a type unsupported for revocation by AS | `unsupported_token_type` when appropriate |
| AS returns HTTP 503 | Client does not assert revoked, may retry validly |
| Response lost after commit | Safe retry, response still does not disclose existence |
| Revoke access token while refresh token is active | Verify presence or absence of cascade per policy |
| Revoke refresh token with access tokens on same grant | Verify AS's RFC 7009 SHOULD/cascade policy |
| Revoke grant via admin API | Related tokens invalidated per separate contract |
| User logs out but client does not call revoke | Do not automatically assume all tokens are inactive |
| AS token record expired | Introspection inactive even if record not yet purged |
| Revocation commit succeeds | Fresh introspection sees inactive per consistency contract |
| AS replica has not seen revoked | Detect and measure stale responses |
| RS cache `active:true` prior to revocation | Does not exceed TTL/invalidation policy |
| Cache TTL exceeds `exp` | Test must detect and reject design |
| Invalidation event lost/out of order | Token does not resurrect due to replay/stale events |
| RS cache expired and AS outage | RS fails closed, does not pass through |
| Revoke token from another issuer | Do not send token to an endpoint outside trust model |
| Raw token appears in logs, traces, or retry queues | Test fails; fix redaction/storage |
| Sender-constrained token revoked | RS still rejects after inactive state |
| Token active but wrong audience/scope/tenant | RS rejects even if not revoked |
| Client retries in parallel with same token | Idempotency, concurrency, no dangerous double side-effects |
| Newly issued token while AS replica not synced | Do not use negative cache that prolongs failures |
| Caller probes large volume of random tokens | Anti-oracle, rate limiting, and audit |

### Given–When–Then: sample scenarios

```gherkin
Feature: Thu hồi opaque access token theo RFC 7009

  Scenario: Client thu hồi token thuộc quyền
    Given AS đã cấp access token T cho client C
    And client C đã xác thực hợp lệ tại revocation endpoint
    When client C POST token=T để yêu cầu thu hồi
    Then AS không cho T tiếp tục active theo policy
    And AS trả HTTP 200
    And introspection mới phản ánh T inactive khi trạng thái đã hội tụ

  Scenario: Thu hồi lại token đã không hợp lệ
    Given token T đã revoked hoặc không được AS nhận ra
    And caller được xử lý theo hợp đồng revocation
    When caller POST token=T
    Then AS trả HTTP 200
    And response không tiết lộ T đã từng tồn tại hay không

  Scenario: Access token bị thu hồi nhưng RS còn cache active
    Given AS đã commit revoke cho T
    And RS có cache active=true từ trước đó
    When request mang T tới RS trước khi cache bị invalidated
    Then hệ thống đo được cửa sổ stale cache theo policy
    And RS không dùng cache sau TTL hoặc sau exp
    And sau cache expiry/invalidation, T bị từ chối

  Scenario: Authorization Server không xử lý được revocation
    Given client gửi request thu hồi hợp lệ
    And AS trả HTTP 503
    When client xử lý response
    Then client không khẳng định token đã revoked
    And client ngừng sử dụng token local
    And client chỉ retry có giới hạn theo chính sách
```

`gherkin` here illustrates testable behavior, not a standalone executable test file.

## 27. Common pitfalls and how to avoid them

| Pitfall | Risk | Proper design |
| --- | --- | --- |
| Sending `GET /revoke?token=...` | Token leaks via URL/logs | Use POST form body over TLS |
| Not authenticating/authorizing caller | Anyone knowing token can DoS other clients | Verify client and revocation permission |
| Returning 404 "token does not exist" | Creates token-probing oracle | `200` per RFC 7009 when processing invalid tokens |
| Treating `200` as proof token was active | Misinterpreting semantics | Only confirms request was processed |
| Treating `503` or timeout as revoked | Token may still be active | Unconfirmed/retry state, stop using locally |
| Treating `token_type_hint` as proof of token type | Wrong token or policy bypass | AS performs authoritative lookup |
| Assuming revoking access token also revokes refresh token | Client can obtain new tokens | Check AS cascade policy |
| Assuming revoking refresh token stops all RSs immediately | Cache/replica delay | Design revoke propagation, measure enforcement |
| Deleting refresh token locally instead of calling AS when revocation needed | Grant/token may stay alive | Call revocation or appropriate admin policy |
| Expired token with remaining record -> still active | Violates lifetime | AS computes expiry independently of cleanup |
| Using introspection cache without TTL | Revoked tokens pass RS indefinitely | Bounded TTL, invalidation |
| Skipping audience and scope because AS returned active | Cross-resource replay and privilege escalation | RS checks each layer independently |
| Using client header to pick AS revocation URL | SSRF/credential leak | Endpoint from trusted issuer config |
| Logging full request body `token` | Leaks bearer/refresh tokens | Structured allowlist/redaction |
| Emitting raw token in invalidation events | Creates new leak surface | Use safe identifiers/versions |
| Not testing failure after DB commit before HTTP 200 | Client records wrong state or retries poorly | Bounded idempotent retries |
| Assuming sender-bound tokens need no revocation | Keys can leak, grants can be canceled | Revocation + proof checks |

## 28. RFC 7009 implementation checklist in an opaque token system

### Authorization Server

- [ ] Revocation endpoint uses **HTTPS**, trusted identity only, supports **POST** and standard form encoding.
- [ ] Requires `token` parameter, treats `token_type_hint` strictly as a hint.
- [ ] Authenticates caller per OAuth client type and registration contract.
- [ ] Verifies token is within caller's revocation authority; prevents client A revoking client B.
- [ ] Returns `200 OK` for revoked/invalid tokens per RFC 7009 semantics, without disclosing existence.
- [ ] Handles `unsupported_token_type` and appropriate client authentication/request errors.
- [ ] When returning 503, does not report revoked; provides valid retry guidance when needed.
- [ ] Revocation is a **monotonic** state transition, preventing token resurrection.
- [ ] Access/refresh/grant cascade rules are documented and tested.
- [ ] Token/grant state is sufficiently consistent so fresh introspection reflects revoked promptly.
- [ ] Has cache invalidation/outbox/versioning mechanisms if required.
- [ ] Does not log raw tokens, client secrets, or revocation request bodies.
- [ ] Has rate limiting, concurrency control, and anti-token-enumeration defenses.

### OAuth Client

- [ ] Obtains revocation URL from **verified** issuer configuration/metadata.
- [ ] Sends `POST application/x-www-form-urlencoded` and form-encodes tokens properly.
- [ ] Uses client authentication per the registered method.
- [ ] Stops using local tokens immediately when user/operator requests cancellation.
- [ ] Does not infer `200` means token was previously active or cascaded as wished.
- [ ] Does not infer timeout/503 means revocation succeeded; retries with bounds.
- [ ] Does not retry infinitely on `invalid_client` or `unsupported_token_type`.
- [ ] Does not store raw tokens in logs, unprotected retry queues, or support tickets.
- [ ] On logout, distinguishes clearing local session from revoking tokens/grants at the AS.

### Resource Server and operations

- [ ] RS introspects opaque tokens with a **trusted AS**, using RS credentials.
- [ ] `active:false` is always rejected; introspection HTTP 200 is not enough to allow.
- [ ] RS checks issuer, audience, scope, expiry, sender binding, and object/tenant permissions.
- [ ] Introspection cache has a TTL bounded by `exp` (when present) and revocation policy.
- [ ] Has bounded delay from AS revoke commit to all RSs no longer accepting the token.
- [ ] When cache expires and AS errors, RS **fails closed**.
- [ ] Has monitoring for propagation lag, stale cache, revocation errors, and abuse.
- [ ] Cache keys and telemetry do not disclose raw bearer tokens.
- [ ] Conducts drills for revoking access, refresh, grant, and key compromise across multiple regions.

## 29. Self-check questions

1. Why does an access token with `exp` still need a revocation endpoint?
2. According to RFC 7009, which HTTP method and content type does a revocation request use?
3. Is `token_type_hint` required? Why must it not be trusted as proof of token type?
4. Why does `200 OK` not prove a token ever existed?
5. When a token is already revoked, should calling the revocation endpoint again make the token active again?
6. What must a confidential OAuth client prove before the AS allows it to revoke a token?
7. Why is merely having `client_id` in the form body insufficient for authentication?
8. Under what circumstances can an AS return `unsupported_token_type`?
9. When revoking a refresh token, what does RFC 7009 recommend regarding access tokens of the same grant?
10. Does revoking an access token require making the related refresh token inactive?
11. How do the revocation endpoint and introspection endpoint differ in purpose and callers?
12. Why is introspection returning HTTP 200 + `active:false` not a resource API success?
13. Why might an RS still accept a token after the AS has committed revocation?
14. Why is RS cache TTL insufficient to assert the entire system's revoke lag?
15. AS timeout/503 after a revoke request: can the client conclude the token has been revoked?
16. If the network drops the response after commit, what is the significance of retrying the same request?
17. Why does local logout not automatically make access tokens inactive at the AS?
18. Why is it necessary to check revocation permission per token/client rather than merely authenticating the API caller?
19. When do tokens bound with mTLS/DPoP still need to be revoked?
20. What information can be logged to investigate revocations without exposing credentials?

## 30. Key takeaways

**The revocation endpoint per RFC 7009 is the authoritative interface for an OAuth client to request the Authorization Server to invalidate a token before expiry.** Requests use **HTTP POST**, **`application/x-www-form-urlencoded`**, the required **`token`** parameter, optional `token_type_hint`, over **TLS**, with appropriate caller authentication/authorization.

**Revocation HTTP `200 OK` does not prove the token was ever valid**: the AS returns the same outcome for already revoked or unrecognized tokens to avoid disclosing existence. If the AS errors or returns `503`, **do not assume revocation succeeded**. Revoking a **refresh token** and an **access token** also have different impact rules on related credentials per RFC 7009 and AS policy.

With **opaque access tokens**, the AS manages state while the RS reads via **RFC 7662 introspection**. A revoke decision at the AS only protects the API effectively when the system controls **replicas, caches, TTL, expiry, and invalidation**, while the RS still checks **issuer, audience, scope, and permissions on each resource**. When there is no valid evidence that a token remains effective, **do not grant access**.

### Standard references

- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation request, response, `unsupported_token_type` error, and security requirements.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth client authentication, access/refresh tokens, grants, and token endpoint.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active` response and opaque token verification at the RS.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer credentials, `invalid_token` and `insufficient_scope` errors.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): `revocation_endpoint` and published AS information.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): scoping tokens to resource/audience.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS client authentication and certificate-bound access tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens, proof-of-possession.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern practices for bearer tokens, access tokens, clients, and OAuth security.
