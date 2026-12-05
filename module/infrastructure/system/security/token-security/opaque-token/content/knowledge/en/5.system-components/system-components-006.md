# Token Store

In an **OAuth 2.0 system using opaque access tokens**, the **token store** is the component that stores and manages the state of tokens issued by the Authorization Server (AS). Because an opaque token is typically just a random string carrying no claims decodable in a public format, the system needs a trusted data source to answer: does the token exist, has it expired or been revoked, which API is it intended for, and what permissions does it carry?

The token store helps the AS perform **issuance, lookup, introspection, revocation, cleanup, and auditing** of tokens. The Resource Server (RS) typically does not access this database directly; it queries the AS via **token introspection** or through a controlled internal verification layer. Token store design directly affects **verification latency**, **revocation detection time**, **scalability**, and **availability** of the system.

> Scope: This lesson focuses on the **token store for opaque access tokens** in OAuth 2.0. It may coordinate with a refresh-token store, login session store, and authorization system, though those data types have their own lifecycles and policies.

## 1. Where Does the Token Store Sit in the Architecture?

```mermaid
flowchart LR
    Client["Client"] -->|"1. Xin access token"| AS["Authorization Server"]
    AS -->|"2. Tạo token + ghi trạng thái"| Store[("Token store")]
    AS -->|"3. Trả opaque bearer token"| Client
    Client -->|"4. Authorization: Bearer"| RS["Resource Server"]
    RS -->|"5. Introspection có xác thực"| AS
    AS -->|"6. Tra token và trạng thái"| Store
    Store -->|"7. Metadata / trạng thái"| AS
    AS -->|"8. active, scope, aud..."| RS
    RS -->|"9. Xác minh audience, scope và quyền tài nguyên"| RS
```

The components have different responsibilities:

| Component | Responsibility |
| --- | --- |
| **Authorization Server** | Issues tokens, binds tokens to client, scope, audience, subject, and lifetime; serves introspection/revocation per policy. |
| **Token store** | Stores trusted state records and metadata; supports fast lookup, revocation updates, expiration, and lifecycle administrative operations. |
| **Resource Server** | Verifies tokens using a trusted mechanism; checks scope, audience, and access permissions for each resource. |
| **Client** | Receives, keeps secret, and presents bearer tokens over HTTPS; does not access the token store and does not infer claims from opaque tokens on its own. |
| **Introspection cache** (if any) | Reduces the number of AS/store queries; has TTL bounds and revocation detection latency. |

**Do not equate the token store with the introspection endpoint.** The token store is the data and token-management logic layer; the introspection endpoint per RFC 7662 is a protected interface for authorized components to query token status. The AS may additionally check issuer, policies, metadata disclosure permissions, and session state before responding.

## 2. What Does the Token Store Store?

For an opaque access token, a record typically contains the following information:

| Data Field | Purpose | Design Notes |
| --- | --- | --- |
| `token_digest` / lookup key | Key to locate the right record when receiving a token string. | Should be a one-way derived value from a high-entropy token; avoid storing raw tokens. |
| `token_type` | Distinguishes access tokens from other token types. | Prevent refresh tokens from being accepted as access tokens. |
| `issuer` | AS that issued the token. | Must isolate tenants/issuers when multiple trust domains exist. |
| `client_id` | Client that was issued the token. | Do not assume the client is also the user. |
| `subject` | Associated subject, if any. | Can be a user or a service; depends on the grant. |
| `audience` / `resource` | APIs eligible to accept the token. | One or more audiences per policy; the RS must cross-check. |
| `scope` | Set of granted permissions, e.g., `orders.read`. | Should be stored as a set of values; do not check via substring matching. |
| `issued_at`, `not_before`, `expires_at` | Validity timestamps. | Use trusted server time; check expiration even when cleanup TTLs exist. |
| `status`, `revoked_at` | Validity status, revocation timestamp. | Revocation is a business state update, not just cache deletion. |
| `grant_id` / `session_id` (optional) | Links multiple tokens within the same session/authorization. | Useful for group revocation when policy requires it. |
| `created_at`, `updated_at`, version | Operations, change reconciliation, and auditing. | Do not include all metadata in introspection responses. |

Not every system needs every field; what matters is having **sufficient and trustworthy data** to evaluate the conditions the RS must verify. For example, a token issued under **Client Credentials** may lack a user identity comparable to an Authorization Code flow.

### Illustrative Table Model

A system allowing only **one audience per access token** can use a minimal PostgreSQL model:

```sql
CREATE TABLE oauth_access_tokens (
    token_digest BYTEA PRIMARY KEY,
    issuer TEXT NOT NULL,
    client_id TEXT NOT NULL,
    subject_id TEXT NULL,
    audience TEXT NOT NULL,
    scopes TEXT[] NOT NULL,
    grant_id TEXT NULL,
    issued_at TIMESTAMPTZ NOT NULL,
    not_before TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('active', 'revoked')),
    revoked_at TIMESTAMPTZ NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (expires_at > issued_at),
    CHECK ((status = 'revoked') = (revoked_at IS NOT NULL))
);

CREATE INDEX oauth_access_tokens_grant_idx
    ON oauth_access_tokens (grant_id)
    WHERE grant_id IS NOT NULL;

CREATE INDEX oauth_access_tokens_expiry_idx
    ON oauth_access_tokens (expires_at);
```

This is a **reference schema**, not a complete production migration. It assumes the application provides a safely derived `token_digest`, supplies consistent timestamps, controls `issuer`, and uses this table solely for **access tokens**. If a token has multiple audiences, a clearly defined audience-set model and matching verification should be used; do not concatenate audiences into a string for arbitrary searching.

**There is no need to store a continuously updated `expired` column.** Tokens expire with time: a record with `status='active'` but `expires_at <= now()` must still be treated as **inactive**. Physical TTL deletion serves storage savings and **does not replace expiration checks at every verification**.

## 3. Generating Secure Tokens and Storing Only Derived Values

An opaque access token used as a bearer token must be **unpredictable**. Values should be generated using a cryptographically secure random number generator (CSPRNG) with sufficient entropy; a common choice is **32 random bytes (256 bits)**, base64url-encoded for HTTP transmission.

Typical issuance workflow:

1. The AS validates the grant and authorization policy; computes valid scope, audience, subject, and lifetime.
2. The AS generates a new opaque token string using a CSPRNG. Do not create tokens from auto-incrementing IDs, timestamps, emails, or UUIDs with predictable configurations.
3. The AS computes a **lookup digest** from the full token, such as **HMAC-SHA-256 with a secret key** accessible only to the AS. For truly random tokens with high entropy, a strong cryptographic hash can also serve as the lookup key; HMAC adds a layer of defense if the data store is exposed.
4. The AS stores **digest + metadata + status** in the token store and confirms the write succeeds before returning the token.
5. The AS returns the **raw token only once over HTTPS** to the client, accompanied by `token_type`, `expires_in`, and `scope` if appropriate.

Example *TypeScript pseudocode*, focusing on persisted data:

```ts
import { randomBytes, createHmac } from "node:crypto";

// Khóa này được cấp từ hệ quản lý khóa/bí mật an toàn, không hard-code.
declare const lookupHmacKey: Buffer;

function base64url(bytes: Buffer): string {
  return bytes.toString("base64url");
}

function lookupDigest(token: string): Buffer {
  return createHmac("sha256", lookupHmacKey).update(token, "utf8").digest();
}

async function issueAccessToken(grant: ValidatedGrant, store: TokenStore) {
  const accessToken = base64url(randomBytes(32));
  const now = new Date();
  const expiresAt = new Date(now.getTime() + grant.ttlSeconds * 1000);

  await store.insert({
    tokenDigest: lookupDigest(accessToken),
    issuer: grant.issuer,
    clientId: grant.clientId,
    subjectId: grant.subjectId ?? null,
    audience: grant.audience,
    scopes: grant.scopes,
    issuedAt: now,
    notBefore: now,
    expiresAt,
    status: "active",
  });

  return {
    access_token: accessToken,
    token_type: "Bearer",
    expires_in: grant.ttlSeconds,
    scope: grant.scopes.join(" "),
  };
}
```

`ValidatedGrant` and `TokenStore` are hypothetical system types; the example omits full grant validation, TTL bounds, storage error handling, and production key management. Do not log the returned object containing `access_token`.

**Note on HMAC key rotation:** if the HMAC key for computing lookup digests is changed, currently valid tokens created under the old key will no longer be lookable if only the new key is used. A **key version / multiple lookup keys during the transition period** strategy is needed, or a controlled rollout where old tokens expire before retiring the old key. Do not put the key value in the database.

Unlike passwords which typically have low entropy, a sufficiently randomly generated opaque token does not require a slow password-hashing algorithm to resist dictionary attacks; prioritize protecting the randomness source, raw token, HMAC key, and store access permissions.

## 4. Lifecycle of an Access Token Record

```mermaid
stateDiagram-v2
    [*] --> Active: Grant được duyệt, phát hành và lưu token
    Active --> Revoked: Thu hồi trước hạn
    Active --> Expired: Đến expires_at
    Revoked --> Purged: Dọn dẹp sau thời hạn lưu
    Expired --> Purged: Dọn dẹp sau thời hạn lưu
    Purged --> [*]
```

The diagram depicts **logical states**. `Expired` can be inferred from the clock without updating a `status` field. A `Revoked` token remains an inactive token even if `expires_at` has not arrived; the token's data may be retained for a period to support auditing or anomaly detection.

| Stage | Operation | Key Conditions |
| --- | --- | --- |
| **Issue** | Generate token, write `active` status record, return token to client. | Do not return the token before data required for introspection is durably written. |
| **Use** | Client calls API; RS verifies token. | Always check audience, scope, and resource permissions. |
| **Introspect** | AS queries store and determines `active`. | Check expiration, `not_before`, revocation, and session/permission policies if applicable. |
| **Refresh** | If a valid refresh token exists, AS issues a new access token. | Refresh token resides in an appropriate management mechanism/store; old access token is not automatically revoked when a new one is issued. |
| **Revoke** | AS transitions token state to revoked. | Update atomically; clarify whether revocation covers a single token or the entire grant/session. |
| **Expire/Purge** | Logical expiration and physical data deletion when eligible. | Do not purge too early if investigation, auditing, or reconciliation requirements remain. |

A “user logged out” event can trigger token revocation per policy, but **merely deleting the token on the client side does not invalidate a stolen copy**. If revocation at the AS is required, the revocation mechanism must be triggered and the RS must learn the updated state within the target time.

## 5. Resource Server Looking Up Tokens via Introspection

OAuth 2.0 Token Introspection (RFC 7662) allows an RS or authorized component to ask the AS whether a token is **active**. Typically the RS must **authenticate or be authorized** when calling this endpoint; the AS must restrict returned metadata according to the caller's permissions.

Example request from **RS to AS**, not from the browser:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <thong-tin-xac-thuc-rs>
Content-Type: application/x-www-form-urlencoded

token=opq_sample_access_token&token_type_hint=access_token
```

`token_type_hint` is only a **hint**; the AS must still verify the actual token type. `Basic` here illustrates one way of authenticating the RS and is not mandatory for every system; token endpoints and introspection endpoints can apply other authentication mechanisms suitable to standards/deployments.

When the token is still valid, the AS may return:

```json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "sales-portal",
  "token_type": "Bearer",
  "sub": "user-123",
  "aud": "orders-api",
  "exp": 1795000600
}
```

Beyond `active`, disclosed introspection fields depend on the AS and policy; the RS must not assume a missing field is a default permission. If the token has been revoked, expired, is not yet permitted for use, or is not authorized to be introspected, the response may consist only of:

```json
{ "active": false }
```

Logical flow at the AS:

```text
RS xác thực với introspection endpoint
            |
            v
AS kiểm tra RS có được phép introspect không
            |
            v
Tính lookup digest từ token được gửi tới
            |
            v
Tra token store theo digest và phạm vi issuer
            |
            +-- Không tìm thấy -> {"active": false}
            |
            v
Kiểm tra token_type, status, not_before, expires_at
và các ràng buộc cấp quyền/phiên nếu AS áp dụng
            |
            +-- Không thỏa -> {"active": false}
            |
            v
Giới hạn metadata theo chính sách công bố cho RS
            |
            v
Trả {"active": true, ...} qua HTTPS
```

Afterward, **the RS must additionally verify** that the token is intended for its own API (`aud`), has the scope corresponding to the action, and that the subject has permission on the requested resource. `active: true` only states that the token is active per the AS's evaluation, **not that any operation on any record is allowed**.

If the store or AS fails/times out, the AS **should not return a false `active: false`** merely to mask infrastructure errors: that is an “unable to verify” situation, different from “verified as an inactive token.” The RS needs to respond in a controlled manner according to availability and security policy.

## 6. Accurate and Consistent Token Revocation

Revocation is an operation that modifies the **source of truth for token validity**. With a durable token store, status can be updated using a conditional operation:

```sql
UPDATE oauth_access_tokens
SET status = 'revoked',
    revoked_at = now(),
    updated_at = now()
WHERE token_digest = :token_digest
  AND status = 'active';
```

The example above assumes `:token_digest` was already computed on the AS side. In a real application, use **parameterized queries**, control the permissions of the party requesting revocation, and avoid passing raw tokens through logs or query strings. Repeated updates for the same token should have **idempotent semantics** at the API level: a revoked token does not return to the active state.

Common revocation scopes:

- **Single access token**: invalidates only the specified token.
- **A grant/session**: invalidates multiple related tokens when a user logs out, changes permissions, or has a risk event.
- **A client or subject**: a tightly protected administrative operation, often affecting many grants and requiring load control.

If a broad revocation request must update many records, design transactions, retryable jobs, or a **revocation epoch/version** so the RS/AS can evaluate which version remains acceptable. Merely emitting an asynchronous event while leaving the token store reporting `active: true` for a long time can create a security gap.

### Race Conditions to Consider

Suppose introspection reads `active: true` right before the revocation operation commits. The RS may use that result for a very brief moment, or longer if cached. **Instant revocation across all RSes cannot be guaranteed by a single `UPDATE` statement alone.** Revocation time targets, cache TTLs, consistent data reads, and invalidation mechanisms must be set according to sensitivity.

Do not “revoke” merely by deleting cache entries while the source record remains active: the next cache miss will simply receive `active: true` again.

## 7. Token Store Cache and Introspection Cache

Two cache layers must be distinguished:

| Layer | Located At | Benefit | Risk |
| --- | --- | --- | --- |
| **AS-side token lookup cache** | AS or storage layer on AS side | Reduces reads against the primary data store. | May return stale token status after revocation. |
| **RS-side introspection cache** | RS, API gateway, or verification library | Reduces network introspection calls and AS load. | RS continues trusting cached `active: true` results. |

If **both layers** exist, revocation detection time can be affected by both mechanisms; one must not check only the RS TTL and declare the revocation target met. Consistent invalidation should be used, measuring actual elapsed time from revocation commit until all RSes reject the token.

A guiding TTL formula for caching active results:

```text
remaining = expires_at - current_time - allowed_clock_skew
ttl = max(0, min(policy_max_ttl, remaining))
```

This is an **upper bound**, not a revocation guarantee: if policy requires near-instantaneous revocation, active results may not be cached or an invalidation signal push mechanism is needed. Do not extend the cache past `exp` merely because the AS is failing.

**Cache keys** must bind the token to trusted context (issuer, token type, audience/RS if needed); do not merge entries from multiple authentication systems into an unisolated cache namespace. Avoid using raw tokens as keys likely to appear in logs or metrics; a controlled digest can be used. For invalid tokens, caching `active: false` for a short TTL can reduce probing load, though consequences during incidents or state transitions must still be weighed.

## 8. Choosing Storage Technology

The token store **does not have to** be one specific database type. It must be chosen based on consistency requirements, lookup frequency, token lifetime, revocation scope, and operational model:

| Option | Strengths | Conditions / Risks to Control |
| --- | --- | --- |
| **Relational database** (e.g., PostgreSQL) | Transactions, indexes, queries by grant/client, auditing, and conditional state updates. | High introspection read load; needs connection pooling, appropriate replicas/caching, and replica lag control. |
| **Key-value store with appropriate durability** | Fast key lookup, easy partitioning, TTL mechanism. | Must clarify durability, read/write consistency, atomic revoke, zone failures, and cleanup. |
| **Redis or distributed memory** | High lookup speed, native TTL; suitable for cache or store when design accepts its characteristics. | When serving as primary data source, evaluate persistence, replication, failover, and risk of losing revocation state. |
| **Primary store + cache** | Combines durable state source with a fast read path. | Invalidation, race conditions, update latency, permission isolation, and cache observability are mandatory concerns. |

A common design is a **primary data source capable of atomic updates**, paired with a short-TTL token state cache. However, if the replication/synchronization mechanism leads to **stale reads** after revocation, security effectiveness may be lower than expected.

### Multi-Region and Consistency

When the AS spans multiple regions, it must be clear which region is the **authoritative write source** and how much lag can exist between writes and reads. With revocation in region A but introspection in region B reading from a lagging replica, the token may still be reported active. High-risk endpoints may require **strongly consistent** read paths, routing to the home region, or verified immediate invalidation mechanisms.

No multi-region approach can simultaneously be **always available during network partitions** and **always see every revocation update immediately** without trade-offs. Security priorities and SLOs must be stated explicitly instead of defaulting to the fastest read configuration.

## 9. Balancing Latency, TTL, and Introspection Cost

Suppose an API cluster receives **3,000 requests/second**, and each request needs to verify an opaque token:

- Without caching and with one introspection per request, calls to the AS can reach **3,000 calls/second**.
- If the RS achieves a **90% cache hit** rate with reused tokens, average introspection requests can drop to around **300 calls/second** in this hypothetical model.
- If part of the traffic uses a unique token per request, cache hits will be low; indiscriminately raising TTL just to improve metrics can delay detecting revoked tokens.

These numbers are **illustrative calculations**, not benchmarks. Real measurements must be taken for:

- p50/p95/p99 latency of introspection and token store lookup;
- cache hit/miss rates, timeouts, `active: false`, revocation counts, and revocation detection latency;
- DB connection load, queries by grant, token creation/cleanup rates, and replication lag;
- cache failures, failovers, traffic spikes, and capacity limits.

To reduce load, **single-flight request coalescing** can be used for multiple concurrent introspections of the same token, alongside appropriate cache TTLs and connection pools. Introspection should be rate-limited per RS to prevent abuse; avoid logging tokens in observability tools.

## 10. How to Handle Token Store Failures?

A token not found in the store **during a successful lookup** differs from **being unable to read the store**. The system must preserve that boundary:

| Situation | How AS/RS Should Handle It |
| --- | --- |
| Lookup succeeds, no matching token | AS returns `active: false` via introspection; RS rejects. |
| Record has `status=revoked` or `expires_at` has passed | AS returns `active: false`; RS rejects. |
| Store timeout, connection loss, or internal error | Return service/verification unavailable error; do not fabricate `active: true` or `active: false`. |
| Store can only read a replica with stale data | Evaluate consistency policy; do not treat stale results as fresh evidence when strict revocation is required. |
| RS has a still-valid introspection cache per policy | May use within the approved TTL window; continue checking dynamic permissions if needed. |
| Cache expired and cannot introspect | **Deny access when unverified**; consider returning `503` or an appropriate infrastructure error rather than permitting access. |
| Store fails mid-issuance | AS does not return the token to the client before durably persisting data needed for introspection. |

Operational measures should include bounded timeouts, retries with backoff/jitter, circuit breakers, concurrency limits, multiple AS instances, database protection, and error-rate alerts. If the business requires using stale verification results **past TTL** during an AS outage, that must be an explicit risk decision restricted by API type; do not treat it as default behavior.

**With JWTs**, the RS can usually verify signatures locally once it has trusted keys, so it does not have to look up a token store on every request. In return, self-verifying JWTs do not automatically know if a token was revoked before `exp`; if designing JWT + denylist/online revocation checks, the system again needs a state store and corresponding availability policy.

## 11. Access Control and Protecting the Token Store

The token store is a **critical security system**; a tampered record can reactivate a revoked token, expand scopes, or alter audiences:

1. **Separate read and write permissions:** the token issuance/revocation service is granted appropriate update permissions; the RS does not have direct SQL access to the store merely to introspect.
2. **Service authentication:** the introspection/revocation endpoint must authenticate or authorize callers per policy; restrict metadata visibility and the scope of actionable tokens.
3. **Data protection:** use TLS for connections; encrypt stored data according to risk; keep HMAC/KMS keys separate from the DB; restrict backup and administrative access permissions.
4. **Minimize token leakage:** do not store plaintext tokens; do not put bearer tokens into logs, metrics, URLs, traces, crash reports, or logged SQL statements.
5. **Audit sensitive activities:** log actor/service, timestamp, action type, revocation reason, and safe identifiers; do not log raw tokens.
6. **Business permission control at the RS:** even an `active: true` token with the right scope still needs object/tenant permission checks.
7. **Anti-abuse:** rate-limit token issuance, introspection, and revocation; monitor anomalies while avoiding disclosing valid tokens through error messages.

Storing digests in the DB reduces damage if a data copy is leaked, but **does not** solve every risk: someone with DB write access can still manipulate metadata; someone with access to both the HMAC key and a token value can recompute the lookup digest; someone who obtains a valid bearer token can still replay it.

## 12. Practical Scenario: Revoking a Token in a Multi-API System

Suppose `sales-portal` is issued an opaque access token for `orders-api`, scope `orders.read`, lifetime **15 minutes**. The AS stores the **HMAC digest**, audience, scope, and `expires_at` in the token store; the RS caches introspection for **at most 20 seconds**.

```mermaid
sequenceDiagram
    autonumber
    participant C as sales-portal
    participant RS as orders-api
    participant AS as Authorization Server
    participant DB as Token store
    C->>RS: GET /orders/42, Bearer opaque_token
    RS->>AS: Introspection (cache miss)
    AS->>DB: Lookup HMAC digest
    DB-->>AS: active, aud=orders-api, scope=orders.read
    AS-->>RS: active=true + metadata
    RS-->>C: 200 nếu còn quyền đọc đơn hàng
    Note over AS,DB: Sự kiện thu hồi token
    AS->>DB: UPDATE status=revoked (commit)
    DB-->>AS: Thành công
    C->>RS: GET /orders/42 lần tiếp theo
    Note over RS: Cache cũ có thể còn hiệu lực tối đa TTL
    RS->>AS: Introspection khi cache hết hạn
    AS->>DB: Lookup digest, kiểm tra revoked
    DB-->>AS: revoked
    AS-->>RS: active=false
    RS-->>C: 401 invalid_token
```

Lessons from the scenario:

- Revocation must update the **primary source of state**, not only remove the token from the browser.
- Caching at the RS reduces load but creates **revocation detection latency**. If the security requirement is to stop access within seconds, a 20-second TTL may not suffice.
- `orders-api` must check `aud=orders-api`, scope `orders.read`, and actual permissions for order `42`, rather than relying solely on `active=true`.
- If the DB loses connectivity when the cache expires, the token must not be assumed still active by default.
- If the AS uses lagging read replicas or internal caches, that latency must also be factored into the revocation target.

## 13. Token Store Design Checklist

- [ ] Tokens are generated using a CSPRNG with sufficient entropy and presented over HTTPS as bearer tokens; no predictable data is used.
- [ ] The store saves a **digest/HMAC lookup key** and necessary metadata, avoiding raw tokens unless strictly required.
- [ ] There is a safe operational and rotation mechanism for lookup keys on live tokens.
- [ ] The data model clearly separates issuer, client, subject, audience, scope, lifetime, status, and grant/session grouping if needed.
- [ ] The introspection endpoint authenticates/authorizes the RS and does not disclose metadata beyond what is necessary.
- [ ] `active` is computed from store status **and** `not_before`, `expires_at`, revocation, and relevant policies.
- [ ] The RS always verifies audience, scope, and resource/tenant permissions after verifying the token.
- [ ] Revocation is a controlled idempotent operation; the scope of one token, one grant, or an entire session is clearly defined.
- [ ] Cache TTL and replica lag meet revocation detection targets; invalidation/online checking is available when the business requires it.
- [ ] Timeouts, bounded retries, circuit breakers, and store/AS error handling follow **do not grant access when verification grounds are insufficient**.
- [ ] p95/p99 latency, cache hit ratio, introspection errors, replication lag, actual revocation time, and store capacity are monitored.
- [ ] Expired data cleanup, policy-compliant audit retention, and access control for backups/secret keys are in place.

## 14. Self-Check Questions

1. How does the token store differ from the introspection endpoint in its responsibilities?
2. Why is `status=active` in the DB insufficient to conclude a token is still valid?
3. If a record is only deleted from the RS cache without revoking in the store, what can happen in the system?
4. Why does storing an HMAC digest instead of the raw token reduce risk? What consequence does HMAC key rotation have?
5. With a 30-second introspection cache TTL and lagging replicas, can instant revocation be promised?
6. If the token store times out, should the AS return `active: false` or reflect a verification error? Why?
7. When switching from opaque to JWT to reduce introspection dependency, what revocation and signing-key challenges emerge?

**Key takeaway:** The token store is the source of state for **opaque access tokens**; it supports introspection and revocation, yet is only secure when combined with **unpredictable token generation, secure storage, audience/scope verification, lifetime management, bounded caching, and failure handling that denies access when unverified**. The RS is always where access decisions on specific resources are enforced.

**Reference standards:** RFC 6749 (OAuth 2.0 Authorization Framework), RFC 6750 (OAuth 2.0 Bearer Token Usage), RFC 7662 (OAuth 2.0 Token Introspection), RFC 7009 (OAuth 2.0 Token Revocation), RFC 9700 (Best Current Practice for OAuth 2.0 Security).
