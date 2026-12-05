# Server-Side Token State

In the **Opaque Token Overview** chapter of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module, this lesson explains what *server-side token state* means in OAuth 2.0. The focus is on how the Authorization Server manages opaque access tokens, how the Resource Server queries status via introspection, and the impact of scope, audience, expiration, revocation, caching, and infrastructure failures on access decisions.

## 1. What Is “Server-Side Token State”?

An **opaque access token** is a string that the recipient cannot read on its own to learn the subject, permissions, or expiration time. For example, a client might receive an access token as a random string:

```text
access_token = "aW5...chuoi_ngau_nhien...pQ"
```

This string serves as a **reference key** to information managed by the token-issuing system. Typically:

- **Authorization Server (AS)** issues tokens, stores or manages related information, and decides whether a token is still valid.
- **Resource Server (RS)** protects APIs, receives bearer tokens from clients, queries the AS via **token introspection**, and checks permissions appropriate to the resource.
- **Shared state store** (a database or distributed storage system) holds token records so that all AS instances can handle the same token.

Saying “the server holds state” means **the validity status and authorization context reside on the trusted system side**, rather than being inferred by the Resource Server by decoding a self-contained string like a JWT. State typically resides in a shared data store, **which does not mean** tokens must sit in a single process's RAM, nor that every request must always query a database table directly.

> **Important distinction:** Opaque describes the fact that the token has no claim format that the Resource Server can self-interpret. Storing a token record and looking it up is a very common implementation, but not a mandatory rule on storage format. The Authorization Server can use other internal mechanisms to determine validity. This lesson analyzes opaque token architectures with server-side state.

### Why Is State Needed?

Suppose a user has received an access token with permission to read orders, but an administrator has just locked the account or revoked access permissions. If the AS manages token state, it can mark the token or authorization session as invalid. The next introspection will reflect that change.

This gives the AS centralized control, while also making response time and authentication availability dependent on the introspection service and state store. If the RS caches results, the effect of revocation also depends on the caching policy.

## 2. What Does the Server Store?

An opaque access token record may include:

| Attribute | Meaning | Role during verification |
| --- | --- | --- |
| `token_mac` or token fingerprint | One-way lookup value from the raw token | Finds the record without directly storing the bearer token |
| `subject_id` (`sub`) | User or subject granted authorization | Associates the token with a subject |
| `client_id` | OAuth client receiving the token | Identifies the application that was issued the token |
| `audience` (`aud`) | API/resource the token is intended for | Prevents using the token on other APIs |
| `scopes` (`scope`) | Granted permission scopes | Basis for endpoint permission checks |
| `issued_at` (`iat`), `not_before` (`nbf`) if present | Issuance time and valid-from time | Checks the validity window |
| `expires_at` (`exp`) | Expiration time | Blocks expired tokens |
| `revoked_at` or equivalent status | Revocation indicator | Invalidates the token before expiration |
| `grant_id`, subject/authorization session status | Link to the original authorization | Allows invalidating a group of tokens per policy |

This is an **illustrative data model**, not mandatory OAuth 2.0 columns. Real systems may separate subject, grant, audience, or revocation into separate tables and services.

When a token is a bearer credential, **anyone holding the token string can use it** unless additional sender-constraining mechanisms exist. Therefore, raw tokens should not be written to logs, metrics, URLs, or database records solely for lookup convenience. One implementation approach is generating a random token with a CSPRNG (for example, 32 random bytes), returning the original value **only to the client**, and storing `HMAC-SHA-256(server_side_secret, raw_token)` as the lookup key. The HMAC key must be protected, synchronized across instances needing lookup, and have a key rotation plan.

Example of an abbreviated PostgreSQL schema:

```sql
CREATE TABLE oauth_access_tokens (
    token_mac   BYTEA PRIMARY KEY,
    subject_id  TEXT NOT NULL,
    client_id   TEXT NOT NULL,
    audiences   TEXT[] NOT NULL,
    scopes      TEXT[] NOT NULL,
    issued_at   TIMESTAMPTZ NOT NULL,
    not_before  TIMESTAMPTZ,
    expires_at  TIMESTAMPTZ NOT NULL,
    revoked_at  TIMESTAMPTZ,
    grant_id    TEXT
);

CREATE INDEX oauth_access_tokens_expires_at_idx
    ON oauth_access_tokens (expires_at);
```

Tokens can be purged from the store once expired and past the retention period for operations/auditing. If storing state across multiple regions or using replicas, **revocation state synchronization latency** must be accounted for.

## 3. Flow from Token Issuance to API Access

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant DB as Kho trạng thái token
    participant RS as Resource Server

    C->>AS: Xin access token qua OAuth grant
    AS->>AS: Xác thực và kiểm tra yêu cầu cấp quyền
    AS->>AS: Sinh opaque token ngẫu nhiên
    AS->>DB: Lưu fingerprint, chủ thể, scope, audience, hạn dùng
    AS-->>C: access_token, token_type=Bearer, expires_in
    C->>RS: GET /orders (Authorization: Bearer ...)
    RS->>AS: POST /introspect (token, xác thực RS)
    AS->>DB: Tra cứu và kiểm tra hiệu lực
    DB-->>AS: Bản ghi/trạng thái
    AS-->>RS: active=true + metadata hoặc active=false
    RS->>RS: Kiểm tra audience, scope và quyền tài nguyên
    RS-->>C: Trả tài nguyên hoặc từ chối
```

Example token issuance response per OAuth 2.0:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opaque-random-value",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
```

`expires_in: 900` means the access token is issued with a 15-minute lifetime. This is only an illustrative value; actual lifetimes must follow the system's risk level and policy.

The client uses the token to call the API:

```http
GET /v1/orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer opaque-random-value
```

The RS cannot trust a token string simply because it is present in the header. The RS needs to know whether the token is valid **at the time of verification** and whether it is intended for the right API and right action.

## 4. Token Introspection: What Does the RS Ask the AS?

According to **RFC 7662**, the RS can send the token to the AS's introspection endpoint. This endpoint must be protected; typically the RS must authenticate using its own client/service credentials and the connection must use TLS.

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <thong-tin-xac-thuc-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opaque-random-value&token_type_hint=access_token
```

`token_type_hint` is an optional hint; the AS must still determine the token type and validity itself. The RS credentials in the example are only placeholders, not real secrets.

If the token is valid and the AS permits the RS to receive that metadata, the response might be:

```json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "token_type": "Bearer",
  "iat": 1893455100,
  "exp": 1893456000
}
```

Fields other than `active` depend on AS policy. `iat` and `exp` use Unix time in seconds; the numbers above merely illustrate structure.

If the token does not exist, is expired, has been revoked, or is no longer valid per policy, the AS returns:

```json
{
  "active": false
}
```

For an **RS permitted to introspect**, `active: false` is usually returned with HTTP `200 OK`: the endpoint call succeeded, while the token is **invalid**. Conversely, an RS that fails to authenticate to the introspection endpoint may receive `401 Unauthorized` or an appropriate error. **Never interpret network/5xx errors as `active: true`**.

Logically, the AS may evaluate:

```text
active =
    ban_ghi_ton_tai
    AND chua_bi_thu_hoi
    AND now >= not_before (neu co)
    AND now < expires_at
    AND grant/chu_the_van_duoc_phep (theo chinh sach)
```

The AS may also restrict metadata or return `active: false` if an RS asks about a token not intended for it, depending on configuration. The RS still needs to validate the received output against the designed integration contract.

### Who Makes the Final Decision?

**The AS confirms token validity and metadata; the RS decides whether to allow access to the specific resource.** An `active: true` result does not mean every endpoint is allowed to be accessed.

For the `GET /v1/orders/123` endpoint, the RS must also check:

1. The introspection response came from a trusted AS and corresponds to the token just received.
2. `aud` contains the identifier of `orders-api`.
3. `scope` contains `orders:read`.
4. The user has permission to read **order number 123** per business policy (for example: the order belongs to their account).

Step 4 is **object-level authorization**. Having the read-orders scope does not mean having permission to read all other users' orders.

## 5. Token State Lifecycle

A simple model:

```mermaid
stateDiagram-v2
    [*] --> Active: Cấp token thành công
    Active --> Revoked: Thu hồi trước hạn
    Active --> Expired: Đạt expires_at
    Active --> Inactive: Grant/chủ thể không còn hợp lệ
    Revoked --> [*]
    Expired --> [*]
    Inactive --> [*]
```

- **Issuance:** The AS validates the OAuth grant, determines subject, scope, and audience, generates a sufficiently random token, stores state, and returns the token.
- **Usage:** The RS introspects or uses validly cached introspection results; then applies API policies.
- **Expiration:** The token loses validity when the clock reaches `expires_at`, even if the record has not yet been cleaned up from the database.
- **Revocation:** The AS marks it invalid or updates the grant's status per policy. A fresh introspection will receive `active: false`.
- **Data cleanup:** Old records can be deleted or moved to audit storage; the cleanup operation is not the primary mechanism for determining expiration.

A revoked access token should not be reactivated. If permitted, the client must request a new access token via a valid OAuth flow.

**Revoking a refresh token and revoking an access token are two actions that can have different effects.** Depending on AS policy, revoking a refresh token may prevent issuing new tokens, while already-issued access tokens continue existing until expiration or separate revocation. Wanting to “log out on all devices” requires clearly defining invalidation of grants, refresh tokens, access tokens, and propagation time.

## 6. Scope, Audience, and Expiration Are Independent Conditions

Suppose there are two APIs:

| API | Expected audience | Example scopes |
| --- | --- | --- |
| Orders API | `orders-api` | `orders:read`, `orders:write` |
| Billing API | `billing-api` | `invoices:read` |

If a token has `active: true`, `aud = ["orders-api"]`, and `scope = "orders:read"`:

- `GET /orders` may be allowed after checking resource policy.
- `POST /orders` must be rejected if `orders:write` is required.
- `GET /invoices` at Billing API must be rejected due to **wrong audience**, even though the token is still `active`.

Audience restricts moving a token from one API to another; scope restricts operation types; expiration restricts usage duration. They **do not replace one another**. When the AS issues a token, it should grant only the minimum necessary audience and scopes. The RS verifies the exact values confirmed by the AS, without trusting scope/audience self-sent by the client in the API request.

API responses typically distinguish:

| Situation | Typical handling |
| --- | --- |
| Missing token, invalid token, or `active: false` | `401 Unauthorized`; may include `WWW-Authenticate: Bearer error="invalid_token"` |
| Valid token but missing scope | `403 Forbidden`; may include `error="insufficient_scope"` |
| Valid token but unsuitable audience | Reject; typically `403 Forbidden` per API policy |
| AS introspection unreachable | Do not allow by default; typically return `503 Service Unavailable` or an appropriate temporary error |

Specific response codes must be consistent with the API's contract and threat model. Do not give clients internal details about other tokens or the state store.

## 7. How Instant Is Revocation? The Role of Caching

If **every request introspects directly against the latest state**, the RS can recognize revocation very quickly. However, systems often cache introspection results to reduce latency and load. In that case, a **stale state window** must be accepted.

Example:

- An access token has a 15-minute lifetime.
- The RS caches `active: true` results for at most 15 seconds.
- An administrator revokes the token right after the RS has cached a successful result.

In this situation, the RS may continue accepting the token for the remaining valid cache duration, **even though the record at the AS has been revoked**. With a 15-second TTL, the cache-induced lag at the RS can be nearly 15 seconds, not counting network latency, data synchronization, and other cache layers. Therefore, one should not promise “absolute instant revocation” if the system uses caching.

### What Should the Cache Policy Be?

1. Cache **by token and verification context**: issuer, RS or relevant audience, plus policy version if needed. Do not unconditionally share one RS's results with another RS.
2. Set the TTL for `active: true` responses to the **minimum** of the configured TTL and the remaining validity time from `exp`. Do not use cached entries after the token expires.
3. Short caching of `active: false` results can be done to avoid increased load during repeated invalid-token requests, but synchronization lag after token issuance and policy changes must be weighed.
4. **Do not cache timeout/5xx errors as valid token results.** Distinguish “AS confirmed the token is inactive” from “unable to check”.
5. If fast revocation is needed, use invalidation events or a centralized cache capable of deleting corresponding entries; still design for delayed/lost events.
6. Do not put raw bearer tokens into cache keys, logs, or metrics. Caches must also have access restrictions, size limits, and TTLs.

Capacity example: with **2,000 API requests/second** and a **90%** cache hit rate, average introspection load is approximately **200 calls/second**, instead of 2,000. This is an estimate (excluding concurrent duplicate-token requests, mass cache expirations, and retries); actual hit rates must be measured.

Long TTLs improve performance but prolong the usability of recently revoked tokens. High-risk endpoints (e.g., monetary operations or permission administration) may need shorter TTLs, re-introspection, or additional direct verification policies.

## 8. State Store and System Availability

Server-side token state means token checking becomes part of the **critical path** when an API processes a request. A secure implementation needs to answer:

- **What is the storage?** A durable database or TTL-enabled key-value store; multiple AS instances must see sufficiently consistent state to verify and revoke.
- **What happens if one AS instance fails?** Load balancers route to other instances; avoid storing tokens solely in a single instance's local memory.
- **What happens if replicas lag in synchronization?** An “unrevoked” state may be visible briefly; consider reading from a more strongly consistent source for sensitive decisions.
- **What happens if introspection is slow/broken?** Use timeouts, connection limits, controlled retries, circuit breakers, and monitoring. Avoid infinite retries that cause cascading AS failure.
- **What happens during recovery?** Observe sync lag, cache hit/miss, `active: false` rates, introspection errors, lookup cost, and API latency.

The API's safe default is **fail closed**: if a token cannot be verified and there is no valid cached result per policy, do not grant access. A temporary error can be returned for the client to retry. Deliberately accepting expired cache during an outage should only happen if the organization has designed an explicit exception policy with approved risks and limits; do not use it as default behavior.

Also distinguish **cache permitted for use** from **disconnect fallback**. An introspection result within its TTL is a decision the system permits reusing; an entry past its TTL no longer has sufficient basis for verification.

## 9. Design Checklist and Common Mistakes

| Issue | Required design |
| --- | --- |
| Guessable tokens | Generate using a cryptographic random number generator, sufficient entropy (e.g., 256 bits) |
| Token leakage via storage/logs | Look up via fingerprint/HMAC; mask raw tokens from logs, traces, URLs, and metrics |
| Introspection endpoint exposure | Enforce TLS, authenticate and authorize RS; scope metadata per RS |
| Token used on wrong API | Bind audience and verify at RS |
| Overly broad granted permissions | Minimum scopes and permission checks on specific resources |
| Revocation not taking effect immediately | Risk-based short TTL, invalidation, and measuring revocation latency |
| Multiple instances using isolated state | Shared state store; consistency and HA strategy |
| AS outage turning into “successful login” | Distinguish outage from `active: false`; fail closed when unverifiable |
| Bearer token theft | TLS, client-side protection; consider sender-constrained tokens like mTLS/DPoP where appropriate |
| Unplanned fingerprint key rotation | Key version management or index re-generation path without losing lookup capability for unexpired tokens |

A common anti-pattern is an RS taking an opaque token, trying to “decode” it like a JWT, and trusting the `scope` field. An opaque token carries no structural guarantee for self-decoding. All metadata used to grant authorization must come from a verification mechanism agreed upon by the AS and RS.

Another anti-pattern is checking only `active: true` while skipping audience and resource-level permissions. In that case, a token valid for one purpose can be used beyond its scope.

## 10. Comparing Stateful Opaque Tokens and JWTs

| Aspect | Opaque access token with introspection | Locally verified JWT access token |
| --- | --- | --- |
| Does Resource Server understand token content? | No; needs a trusted service to return metadata | Can read claims and verify signature per configuration |
| Primary source of validity info | AS and current state; may have caching | Signature, issuer, audience, expiration, and local claims |
| Revocation before expiration | AS easily marks state, though caching can delay effect | Usually needs revocation lists, extra lookup, or short lifetimes |
| Network dependency during request handling | Yes if no valid cached introspection result exists | Not mandatory if RS has sufficient verification keys/config |
| Policy/permission updates | Can reflect on fresh introspection, depending on how AS computes `active` | Signed claims do not change on their own; needs a new token or extra checks |
| Operations | Needs endpoint, state store, HA, TTL, and latency observability | Needs signing key management, key rotation, claim verification, and revocation policy |

JWT is **not inherently “stateless” across the whole system**: a JWT system can still hold session state, grants, or revocation lists. The practical difference is that the Resource Server usually self-verifies a JWT access token without introspecting every time, whereas an opaque access token relies on a lookup/verification contract with the AS.

## 11. Combined Scenario: Revoking Order-Reading Permissions

Consider a system with web app `orders-web`, API `orders-api`, and an Authorization Server:

1. AS issues an opaque access token for user `user-123`, audience `orders-api`, scope `orders:read`, expiring after 15 minutes.
2. Client calls `GET /v1/orders/123`. RS introspects, receives `active: true`, checks audience, scope, and order ownership, then returns data.
3. RS caches the introspection response for 10 seconds. After 2 seconds, an administrator revokes the user's grant; AS updates state.
4. A new request arriving after 3 seconds **may** still use the unexpired cached result. If the system has reliable invalidation, the cache can be cleared early.
5. After the cache expires, RS introspects again. AS recognizes the revoked grant and returns `active: false`; RS returns `401`.
6. If introspection times out at step 5, RS does not infer the token is still valid; it returns a temporary error per operational policy.

The example shows **three separate types of decisions**: the AS manages token validity, the RS checks permissions for the specific API and object, while the cache policy determines how current the validity info used by the RS is.

### Key Takeaway

**Server-side opaque token state** enables centralized control over issuing, expiring, and revoking access tokens. A complete design must simultaneously ensure: unpredictable tokens, shared and secure state, protected introspection, RS checks on scope/audience/business permissions, clearly bounded caches, and failing securely when the AS or state store encounters outages.

### Standard Documents for Further Reading

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection endpoint and response.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation workflow.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): sending bearer tokens and error responses.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): specifying target resources when granting authorization.
