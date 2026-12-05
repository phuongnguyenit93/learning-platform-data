# Database Token Store

## Learning Objectives

After the **“Database token store”** lesson in the **Token storage** chapter, you can:

- Explain the role of a database token store at the **Authorization Server (AS)** in a system issuing **opaque access tokens**, and how a **Resource Server (RS)** verifies them via **OAuth 2.0 Token Introspection**.
- Distinguish **raw Bearer tokens**, **lookup keys derived from tokens**, and **internal record IDs**; understand why a database does not necessarily have to store tokens in plaintext.
- Design a schema storing Client, subject, scope, audience, issuer, issuance/expiration timestamps, revocation info, and grant/tenant constraints.
- Describe a safe token issuance flow: **CSPRNG → digest/HMAC → transaction INSERT/COMMIT → return token to Client**.
- Perform indexed lookups, compute `active` state, and return RFC 7662 introspection metadata without exposing unnecessary secrets.
- Design revocation, expiry, cleanup, versioned HMAC keys, auditing, backups, and prevention of recovery incidents that resurrect revoked tokens.
- Evaluate the impact of **introspection cache**, replica lag, and database outages on availability, revocation bounds, and the **fail closed** principle.
- Distinguish a database-backed opaque token store from a refresh token store and supplementary state mechanisms for JWTs.

## 1. What Problem Does a Database Token Store Solve?

An **opaque access token** is usually an unpredictable string carrying no claims that a Client/RS is allowed to decode and trust on its own. The AS can store authorization state and metadata in a database to know whether the token is still valid, unexpired, revoked, and what permissions it grants.

Example dummy token:

~~~text
access_token = opq_6xrNV1MZp7wRfS4FtzqY2R9Vw8TBk3QPhv7yF1LDpa4
~~~

This string only illustrates formatting; **OAuth does not mandate an `opq_` prefix**. In real implementations, a **CSPRNG** should be used to generate tokens with sufficient entropy, such as 32 random bytes encoded in Base64URL.

A logical metadata record might look like:

~~~text
internal_id       = 6b9e... (UUID riêng)
lookup_digest     = HMAC(serverLookupKey, rawAccessToken)
issuer            = https://auth.example.test
client_id         = shopping-web
subject           = user-42
scope             = orders:read
audience          = orders-api
issued_at         = 2030-01-01T10:00:00Z
expires_at        = 2030-01-01T10:10:00Z
revoked_at        = null
tenant_id         = tenant-A
~~~

This is **one implementation option**, not a schema prescribed by RFC 6749 or RFC 7662. An Authorization Server can also use a key–value store or another state mechanism. **Database token store** refers to the AS's state data source, and does not mean Resource Servers are allowed to read that database directly.

### Three Things Never to Confuse

| Concept | Role | What if leaked? |
|---|---|---|
| **Raw opaque Bearer token** | Credential sent by Client to RS via `Authorization: Bearer`. | Can be replayed by others while still valid; must be protected like a secret. |
| **Internal token record ID** | Primary key for AS record linking, auditing, and administration. | Must not be accepted directly as an access token; limit metadata exposure. |
| **Lookup digest/HMAC** | Lookup key in the DB, derived by the AS from the raw token. | Must not be treated as a Bearer credential; still need to protect the database and digest computation key. |

**A predictable ID should never become a Bearer token.** Using an auto-increment ID or `client_id` as an access token creates token guessing/forgery risks regardless of how well the database is authenticated.

## 2. Component Roles and Trust Boundaries

| Component | Responsibility regarding the token store | Security boundary |
|---|---|---|
| **Client** | Request tokens under allowed grants, hold tokens, and call APIs. | Cannot modify metadata, cannot read the AS DB. |
| **Authorization Server** | Authenticate grants/Clients, issue, store, revoke, and introspect tokens. | Protects DB credentials, HMAC keys, and token issuance/revocation endpoints. |
| **Token database** | Store lookup keys, metadata, and state. | Only authorized services may connect; separate read/write permissions. |
| **Resource Server** | Receive Bearer tokens, query the AS, verify audience/scope and data permissions. | Does not trust opaque token string structure; does not use AS DB credentials. |
| **Cache** | Reduce introspection or DB queries under bounded TTL. | Cached data must not outlive token expiration or mask revocation indefinitely. |

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant DB as Database Token Store
    participant RS as Resource Server
    C->>AS: Xin token theo OAuth grant hợp lệ
    AS->>AS: Xác thực và xác định scope/audience
    AS->>AS: Sinh token CSPRNG, tính lookup digest
    AS->>DB: INSERT token record + COMMIT
    DB-->>AS: Ghi thành công
    AS-->>C: access_token, token_type, expires_in
    C->>RS: Authorization: Bearer opaque token
    RS->>AS: POST /introspect + credential riêng của RS
    AS->>DB: Lookup digest và trạng thái
    DB-->>AS: Metadata, expiry, revoke flag
    AS-->>RS: active, scope, aud, exp theo quyền RS
    RS->>RS: Kiểm tra token và quyền đối tượng
    RS-->>C: Kết quả API hoặc lỗi
~~~

**Invariant:** the AS returns a token only after successfully writing a record that the verification system can read. If INSERT/COMMIT fails, the token must not be assumed validly issued.

## 3. Which Fields Need to Be Stored?

| Field/field group | Example | Purpose |
|---|---|---|
| `id` | Internal UUID | Record identification, auditing; separated from the secret token. |
| `lookup_key_version`, `lookup_digest` | Version 3, 32-byte digest | Token lookup via HMAC when the RS presents a raw token. |
| `issuer_id`, `tenant_id` | AS-A, tenant-A | Trust domain isolation, multi-issuer/multi-tenant support. |
| `client_id` | shopping-web | Application issued the token by the AS. |
| `subject_id` | user-42 or null | Subject if the grant involves a user; may be null for client credentials. |
| `grant_type`, `grant_id` | authorization_code, grant-42 | Links authorization grant, session, audit, and bulk revocation. |
| `scope_text` | orders:read | Scopes granted by the AS, not self-declared by the Client. |
| `audience_id` | orders-api | Resource Server permitted to accept the token. |
| `issued_at` | 10:00 UTC | Issuance timestamp. |
| `not_before` | null or timestamp | Token is not permitted for use before this point. |
| `expires_at` | 10:10 UTC | Latest time the token can be recognized. |
| `revoked_at` | null or revocation timestamp | Stop recognizing the token before expiration. |
| `binding_thumbprint` | Certificate/key thumbprint | Used only if the token is sender-constrained via mTLS/DPoP. |
| `created_at` | DB timestamp | Observability and operations; not implicitly synonymous with `iat`. |

**There is no single mandatory set of columns across all Authorization Servers.** An AS may derive token validity from grant, session, client, or authorization policy state instead of storing everything in one row. Minimize PII, keeping only metadata required for authorization, auditing, and approved retention windows.

### Scope and Audience Are Two Different Axes

A token with `scope="orders:read"` is not implicitly valid at payments-api. A token meant for orders-api also does not automatically carry `orders:cancel` permission. The RS must verify **active, audience, scope, expiry, and business permissions** on every request.

If a system issues only one audience per token, a single `audience_id` column may suffice. When supporting multi-audience, use a relational structure or normalized array data with clear contracts per RS. Do not “add an audience” to an active token just because a Client starts calling a new API.

## 4. Why Store a Digest Instead of the Raw Bearer Token?

Databases/backups can be read without authorization. If a table holds **raw Bearer tokens**, anyone obtaining the data can take valid tokens to the RS while they remain active. One risk-reduction option is storing a **lookup digest**:

~~~text
Raw token Client biết:
    opq_<base64url-ngau-nhien>

AS tính:
    lookup_digest = HMAC_SHA256(
        serverSecretKey,
        "oauth2:access-token:v1:" || rawToken
    )

Database lưu:
    lookup_key_version = 3
    lookup_digest      = <32 bytes>
    metadata           = <client, subject, scope, audience, times, state>
~~~

HMAC uses a server-side key and may include a **domain separator** to separate usage purposes. The AS **does not need to store or reverse-decrypt** the raw token. When introspection arrives, the AS takes the presented raw token, recomputes the digest, and queries the record.

### 4.1. SHA-256 and HMAC-SHA-256

- **SHA-256(rawToken)** is unkeyed. For random tokens with high entropy, guessing rawToken from the digest is infeasible under ordinary threat models.
- **HMAC-SHA-256(key, rawToken)** adds a secret key, making it harder for someone with DB-only read access to test candidate tokens without the key. This is **defense in depth**.
- **HMAC cannot protect raw tokens leaked through browsers, logs, or proxies.** Anyone holding the raw Bearer token can still attempt to present it to the RS.
- **HMAC cannot fix low entropy.** If a raw token is `token-1001`, an attacker can guess the original value and send it directly, even if the DB stores a digest.

### 4.2. Generating Sufficiently Random Tokens

~~~text
CSPRNG(32 bytes) -> 256 bit entropy
Base64URL no padding -> khoảng 43 ký tự
Hex(32 bytes) -> 64 ký tự
~~~

These two encodings do not change entropy. Do not confuse **a long string** with **an unpredictable secret**; timestamps, auto-increment IDs, hashed emails, or `Math.random()` are unsuitable for Bearer tokens.

The database needs a **unique constraint** on the lookup key/digest. If a rare collision occurs, the AS must generate a new token and handle the write error rather than overwriting an existing record.

### 4.3. HMAC Key Rotation Strongly Impacts Live Tokens

If only a digest computed with **key_v3** is stored, when switching to **key_v4**, the AS **cannot compute the new digest from the old digest without the raw token**.

Strategies:

1. Retain the old key for lookups during the **maximum lifetime window of old tokens**, limiting and auditing usage.
2. Store `lookup_key_version` and try approved valid keys rather than scanning all historical keys indefinitely.
3. If forced to retire the old key immediately, perform planned token revocation/re-issuance and notify affected Clients.

Manage keys in a KMS/secret manager with least privilege and a key-compromise response procedure. **Never store the HMAC key alongside the token table** or print it in query logs.

## 5. SQL Schema Design: PostgreSQL Example

The DDL below illustrates concepts and is **not a complete production schema or OAuth standard requirement**:

~~~sql
CREATE TABLE oauth_access_tokens (
    id                  UUID PRIMARY KEY,
    issuer_id           TEXT NOT NULL,
    tenant_id           TEXT NOT NULL,
    client_id           TEXT NOT NULL,
    subject_id          TEXT,
    grant_type          TEXT NOT NULL,
    grant_id            TEXT,

    lookup_key_version  SMALLINT NOT NULL,
    lookup_digest       BYTEA NOT NULL,

    scope_text          TEXT NOT NULL DEFAULT '',
    audience_id         TEXT NOT NULL,
    issued_at           TIMESTAMPTZ NOT NULL,
    not_before          TIMESTAMPTZ,
    expires_at          TIMESTAMPTZ NOT NULL,
    revoked_at          TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_token_lookup
        UNIQUE (lookup_key_version, lookup_digest),
    CONSTRAINT ck_lifetime
        CHECK (expires_at > issued_at),
    CONSTRAINT ck_digest_length
        CHECK (octet_length(lookup_digest) = 32)
);

CREATE INDEX idx_token_expiry
    ON oauth_access_tokens(expires_at);

CREATE INDEX idx_token_client
    ON oauth_access_tokens(issuer_id, client_id, expires_at);

CREATE INDEX idx_token_grant
    ON oauth_access_tokens(issuer_id, grant_id)
    WHERE grant_id IS NOT NULL;
~~~

Explanation:

- `lookup_digest` is a **32-byte HMAC SHA-256**, not a plaintext token.
- `id` is an internal UUID; **do not use it as a Bearer credential**.
- `tenant_id` illustrates data separation; how isolation is enforced depends on AS design.
- `scope_text` contains scopes granted by the AS. Can be normalized into a join table when needed.
- `audience_id` assumes **one resource/token**. If supporting multiple audiences, extend the schema and eliminate conflicts between data sources.
- `revoked_at` indicates early revocation; expired tokens must still be blocked **even if the row has not been cleaned up**.
- Indexes serve different query paths; avoid creating too many indexes if they degrade write performance.

### 5.1. Workload-Based Indexing

| Operation type | Common query | Appropriate index |
|---|---|---|
| Introspection | Lookup by token digest | Unique `(lookup_key_version, lookup_digest)`. |
| Cleaning expired tokens | Scanning old `expires_at` | `expires_at` index or time-based partitioning. |
| Revoking by grant | Filtering `issuer_id, grant_id` | Index on grant/issuer. |
| Auditing by Client | Filtering Client within a time range | Client + time index, only when truly needed. |
| Tenant/shard separation | Lookup within a tenant/issuer domain | Partitioning or composite key per threat model. |

For multi-audience data, an auxiliary table can be:

~~~sql
CREATE TABLE oauth_token_audiences (
    token_id     UUID NOT NULL REFERENCES oauth_access_tokens(id),
    audience_id  TEXT NOT NULL,
    PRIMARY KEY (token_id, audience_id)
);
~~~

If using this table, adapt the old `audience_id` model; do not create two sources of truth. Write the token and audiences in **the same transaction** to avoid active records missing API constraints.

## 6. Token Issuance Must Be Consistent with the Database

### 6.1. Token Issuance Flow

~~~mermaid
flowchart TD
    A["Client hoàn tất grant OAuth hợp lệ"] --> B["AS xác thực và duyệt scope/audience"]
    B --> C["CSPRNG sinh raw opaque token"]
    C --> D["Tính HMAC lookup key"]
    D --> E["BEGIN transaction, INSERT token record"]
    E --> F{"COMMIT thành công?"}
    F -->|"Không"| G["Không trả access token<br/>Xử lý lỗi cấp token"]
    F -->|"Có"| H["Trả access_token, token_type, expires_in"]
    H --> I["RS có thể introspect token đã được ghi"]
~~~

Writing the record must succeed before the AS returns the token. If the token is returned before COMMIT, the RS may query the AS and receive inactive or an error even though the Client just received a valid token.

### 6.2. Token Issuance Pseudocode

~~~text
issueOpaqueToken(grant):
    verifyGrantAndClient(grant)
    scopes = authorizeScopes(grant)
    audiences = authorizeResources(grant)

    issuedAt = trustedClock.now()
    expiresAt = calculateExpiration(grant, issuedAt)

    for attempt in boundedAttempts:
        rawToken = "opq_" + Base64URL(CSPRNG.randomBytes(32))
        digest = HMAC_SHA256(
            activeLookupKey,
            "oauth2:access-token:v1:" || rawToken
        )

        try:
            BEGIN TRANSACTION
            INSERT token_record(
                lookup_key_version = activeKeyVersion,
                lookup_digest = digest,
                client_id = grant.clientId,
                subject_id = grant.subjectIfAny,
                scope = scopes,
                audience = audiences,
                issued_at = issuedAt,
                expires_at = expiresAt,
                revoked_at = NULL
            )
            COMMIT
            return {
                access_token: rawToken,
                token_type: "Bearer",
                expires_in: secondsUntil(expiresAt)
            }

        catch unique_lookup_collision:
            ROLLBACK
            continue

        catch database_error:
            ROLLBACK if possible
            failWithoutReturningToken()

    failIssuance()
~~~

This is **pseudocode**, not directly runnable code. A transaction timeout may have an outcome where **it is unknown whether COMMIT completed**: design idempotency, auditing, and proper error handling rather than blindly returning a token whose persistence is uncertain.

**Lost response after COMMIT:** there may be an active token in the DB that the Client did not receive. This does not inherently create a vulnerability if the token is unpredictable and short-lived, though retention/cleanup is needed. Do not assume a retry automatically revokes the old token.

### 6.3. Token Endpoint Response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_6xrNV1MZp7wRfS4FtzqY2R9Vw8TBk3QPhv7yF1LDpa4",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
~~~

`expires_in` is the duration in seconds. In a real system, the AS must ensure the remaining value reflects elapsed time from issuance/storage until returning the response.

## 7. How Does Introspection Query the Database?

The Resource Server typically sends a request per [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662):

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credentials-rieng-cua-RS>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_6xrNV1MZp7wRfS4FtzqY2R9Vw8TBk3QPhv7yF1LDpa4&token_type_hint=access_token
~~~

`token` is a required parameter and must be properly form-encoded. `token_type_hint` is optional and **does not prove the token is an access token**. The RS must be authenticated/authorized by the AS, use TLS, and use a trusted configured AS URL. **Never give the RS's introspection credentials to the Client**.

A query using the unique index:

~~~sql
SELECT id, issuer_id, tenant_id, client_id, subject_id,
       scope_text, audience_id, issued_at, not_before,
       expires_at, revoked_at, grant_id
FROM oauth_access_tokens
WHERE lookup_key_version = $1
  AND lookup_digest = $2
LIMIT 1;
~~~

The AS computes `$2` from the raw token and binds parameters into the query; **never concatenate SQL strings from Client input**. With multiple issuers/tenants, choosing namespace/key/shard must come from trusted configuration, not from a self-declared string in the request.

### 7.1. Distinguishing Row Existence from an Active Token

| Condition after lookup | Logical result |
|---|---|
| No record found | Inactive per AS policy if lookup succeeded. |
| `revoked_at` is non-null | Inactive. |
| `now >= expires_at` | Inactive, even if the record has not been deleted. |
| `not_before` set and `now < not_before` | Not yet effective per policy. |
| Grant/session/client invalidated by AS per related policy | May be inactive even if the token row is unchanged. |
| RS caller is not permitted to inspect this token | AS may return inactive to avoid leaking metadata. |
| Token unexpired, unrevoked, other policies satisfied | May be active and return permitted metadata. |
| DB timeout/unreachable | **Unverifiable**, not an inactive conclusion. |

### 7.2. Introspection Handling Pseudocode

~~~text
introspect(token, authenticatedRS):
    requireAuthorizedIntrospectionCaller(authenticatedRS)
    validateTokenInputLengthAndEncoding(token)

    for version in configuredBoundedLookupKeyVersions:
        digest = HMAC(keyForVersion, domain || token)
        record = findByLookupKey(version, digest)
        if record exists: break

    if record missing: return {active: false}
    if not mayDiscloseToCaller(record, authenticatedRS):
        return {active: false}

    now = trustedClock.now()
    if record.revokedAt exists: return {active: false}
    if now >= record.expiresAt: return {active: false}
    if record.notBefore exists and now < record.notBefore:
        return {active: false}
    if grantOrSessionInvalidated(record):
        return {active: false}

    return {
        active: true,
        client_id: record.clientId,
        sub: record.subjectIfPermitted,
        scope: record.scopeIfPermitted,
        aud: record.audienceIfPermitted,
        iat: toUnixSeconds(record.issuedAt),
        exp: toUnixSeconds(record.expiresAt)
    }
~~~

The snippet assumes DB queries succeed. **On a DB error, do not catch it and return `active:false` as an authoritative conclusion**, and certainly do not return `active:true`.

### 7.3. Sample Response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893492600,
  "token_type": "Bearer"
}
~~~

Fields other than `active` are optional metadata in RFC 7662. When the token is inactive, expired, revoked, or the AS is not permitted to disclose it, the response is typically:

~~~json
{"active": false}
~~~

**HTTP 200 with `active:false` is the conclusion that the token is inactive; HTTP 5xx/timeout is a verification error**, and the two must not be conflated.

## 8. The Resource Server Must Not Delegate Every Decision to the Database

After receiving `active:true`, the RS must still verify:

| Step | Question | If not satisfied |
|---|---|---|
| **Audience** | Is the token meant for the current RS? | Typically 401 invalid_token. |
| **Scope** | Does the token have the scope the endpoint requires? | Typically 403 insufficient_scope. |
| **Expiry** | Is metadata still valid, has `exp` not passed? | Reject token. |
| **Sender** | Does an mTLS/DPoP-bound token have a matching proof? | Reject when unsatisfied. |
| **Data permissions** | Is the subject allowed to operate on this object/tenant? | 403/404 per business policy. |

Do not treat `active:true` as “allowed to read all data”. If `scope` or `aud` is not returned yet the endpoint requires checking them, the RS must have a separately designed trust binding or reject the request.

**Do not grant permissions from `client_id` or `scope` sent by the Client in arbitrary headers.** Both the database and introspection only have meaning if AS–RS trust boundaries are protected.

## 9. Revoking Tokens via the Database and Avoiding Race Conditions

### 9.1. Revoking a Single Token

If the AS supports [RFC 7009 — Token Revocation](https://www.rfc-editor.org/rfc/rfc7009), a Client or authorized party may request revocation. One approach is recording `revoked_at` in the token store:

~~~sql
UPDATE oauth_access_tokens
SET revoked_at = CURRENT_TIMESTAMP
WHERE lookup_key_version = $1
  AND lookup_digest = $2
  AND revoked_at IS NULL;
~~~

This operation is **idempotent in state**: if the token is already revoked, requesting it again does not make it active again. The AS must still authenticate and authorize the **caller of the revocation endpoint** before executing the update.

**A revocation endpoint HTTP 200 result does not prove all Resource Servers instantly know about the revocation**. An RS may be caching `active:true` from introspection; AS replicas may also receive the update with lag.

### 9.2. Revoking by Grant or Session

When a user logs out or a Client credential compromise is detected, bulk invalidation of related tokens may be required:

~~~sql
UPDATE oauth_access_tokens
SET revoked_at = CURRENT_TIMESTAMP
WHERE issuer_id = $1
  AND grant_id = $2
  AND revoked_at IS NULL;
~~~

This pattern only applies when the AS has `grant_id` and needs to update individual records. With millions of tokens, overly large UPDATEs can hurt performance. Another approach is managing **high-level grant/session state** and having introspection check that state.

Generation model example:

~~~text
Grant:
    id = grant-42
    currentGeneration = 8
    revoked = false

Token:
    grantId = grant-42
    issuedGeneration = 7

Token active only if:
    issuedGeneration == currentGeneration
    AND grant.revoked == false
    AND token.revokedAt == null
    AND token.expiresAt > now
~~~

If the AS increments the generation in a consistent transaction, tokens from older generations will be rejected **once fresh verifications read the updated state**. Caches/replicas can still introduce lag, so this is not an instant revocation guarantee.

### 9.3. Race Condition Issuing New Tokens During Revocation

A bug to test for:

~~~text
T1: Revocation kiểm tra tất cả token grant-42 hiện tại.
T2: Issuance kiểm tra grant-42 chưa bị thu hồi.
T1: Thu hồi các token đã tìm thấy.
T2: INSERT một token mới sau khi T1 hoàn tất.
=> Có một token active phát sinh ngoài ý định thu hồi.
~~~

Measures depending on database/architecture:

- Transactions and an appropriate isolation level;
- Lock/version on the grant record;
- Update grant state first, requiring issuance to verify generation at commit;
- Idempotent revocation events;
- Testing races under realistic load and during transaction retries.

Checking grant state **only once before generating the token** may be insufficient if the state changes during issuance.

### 9.4. Transactional Outbox for Cache Invalidation

When the AS wants to broadcast revocation notices to RSs/gateways, it can write an event into an **outbox in the same transaction**:

~~~text
BEGIN TRANSACTION
    UPDATE token SET revoked_at = NOW()
    INSERT outbox_event(type='TOKEN_REVOKED', token_internal_id=...)
COMMIT

Event publisher đọc outbox, gửi sự kiện.
Consumer xác minh event, invalidates cache, checkpoint.
~~~

Outbox reduces the risk of **the database revoking a token while the system forgets to record the intent to send an event**. Still, the publisher may lag, and events may be duplicated or dropped in transit before retries. Idempotent consumers, retries, bounded delays, and TTL fallbacks are required.

**Do not send raw Bearer tokens into events, queues, or operational dashboards.** Use internal IDs or protected cache invalidation identifiers that cannot be presented as access tokens.

## 10. Expiration, Cleanup, and Retention

### 10.1. Expired Tokens May Still Remain in the Database

A token may have expired while its record remains for auditing or periodic cleanup:

~~~text
issued_at  = 10:00:00
expires_at = 10:10:00
revoked_at = null
now        = 10:15:00

=> Inactive vì hết hạn, dù revoked_at vẫn null và row còn tồn tại.
~~~

**Do not wait for a row cleanup job before rejecting expired tokens.** Time conditions must be evaluated at introspection and at the RS when `exp` is present.

### 10.2. Batch Data Cleanup

A PostgreSQL example limiting the number of deleted records:

~~~sql
DELETE FROM oauth_access_tokens
WHERE id IN (
    SELECT id
    FROM oauth_access_tokens
    WHERE expires_at < CURRENT_TIMESTAMP - INTERVAL '7 days'
    ORDER BY expires_at
    LIMIT 1000
);
~~~

**7 days** and **1000 records** are only illustrative parameters. Retention must account for audit policies, incident investigation, data protection requirements, and linked structures (audiences table, outbox, grants, audit logs).

For very large tables, time-based partitioning can reduce cleanup cost, though you must evaluate unexpired tokens crossing boundaries, unique digest indexes, and per-partition read/write patterns.

### 10.3. Backups Are Also Part of the Data Lifecycle

Deleting records on the primary does not mean that information is gone from snapshots/backups. Backups must be encrypted, access-controlled, have retention limits, and be purged per policy. Metadata such as subject, client, scope, tenant, and access history can also be sensitive even when raw tokens are not stored.

## 11. Database Token Store vs. Introspection Cache

The **token database** is the persistent state source at the AS in this model. The **introspection cache** is a temporary copy to reduce latency and query load, which can reside at the AS, RS, or API gateway.

| Criterion | Database token store | Introspection cache |
|---|---|---|
| Data | Lookup digest, metadata, revoked, expiry, grant. | Verified `active`, scope/aud/exp in context. |
| Role | Serves token issuance, lookup, revocation, auditing. | Reduces round-trips to the AS/DB. |
| Durability | Has persistence, backup/replication by design. | Usually has a short TTL; can be lost and repopulated. |
| After revocation | Record reflects change upon commit/sync. | May still hold `active:true` before TTL/invalidation. |
| After outage | Authoritative source must be recovered. | Only unexpired results allowed by policy may be used. |

### 11.1. Cache TTL Creates a Window Accepting Revoked Tokens

Suppose:

| Time | Token store | RS cache |
|---|---|---|
| 10:00:00 | Token active. | Introspects, caches `active:true` for 30 seconds. |
| 10:00:05 | AS commits `revoked_at`. | Not yet aware. |
| 10:00:10 | Fresh primary lookup would see inactive. | May still accept token from unexpired cache. |
| 10:00:30 | Token inactive. | Cache expires; RS re-queries, receives `active:false`. |

The acceptance window can be nearly **25 seconds after revocation**, not counting replicas or other gateway caches.

### 11.2. Bounding TTL by Expiration

If introspection returns `exp`:

~~~text
remainingLifetime = max(0, exp - currentTimeSeconds)
positiveCacheTTL = min(configuredMaximumTTL, remainingLifetime)
~~~

Besides `exp`, caching must have:

- Finite TTL even when the AS does not provide `exp`.
- Isolation by AS/issuer, RS caller, tenant, and lookup permission context when metadata may differ.
- No reusing old `allow=true` decisions when endpoint scopes or business permissions change.
- Negative-caching `active:false` only upon receiving an authoritative response, with an appropriate TTL; **do not turn timeouts/HTTP 5xx into inactive**.
- No allowing expired caches to persist indefinitely when the AS or database fails.
- Avoiding raw Bearer tokens in cache keys that could be logged/metered or exposed to unauthorized systems.

**Caching at the AS** also needs control: if the AS caches active records, a revocation just committed in the DB is not automatically reflected immediately across all AS instances. Revocation SLOs must consider both AS and RS caches.

## 12. Consistency with Replicas, Sharding, and Multiple Regions

### 12.1. Unsynchronized Replicas Can Return Stale State

~~~mermaid
flowchart LR
    Rev["AS nhận lệnh thu hồi"] -->|"UPDATE revoked_at"| Primary["Database Primary"]
    Primary -->|"Replication lag"| Replica["Read Replica"]
    Inspect["AS introspection"] -->|"SELECT token"| Replica
    Replica -->|"Có thể thấy record cũ"| Inspect
    Inspect -->|"Metadata phản ánh dữ liệu cũ"| RS["Resource Server"]
~~~

Risk scenarios:

- **Just issued:** INSERT committed on primary, but replica introspection does not see the row yet → may falsely return `active:false` for a brand-new token.
- **Just revoked:** UPDATE committed, replica still sees `revoked_at=NULL` → may return stale `active:true`.
- **Grant/permission change:** authorization policy changed, yet metadata read from replica has not → RS accepts old permissions.

If the system requires read-after-write or strong revocation, design a consistent read path: primary reads, consistency tokens/versions, appropriate routing, or measured sync/invalidation mechanisms. **Adding replicas does not automatically create consistency.**

### 12.2. Fail Closed When the DB Is Unavailable

When the AS cannot look up a record due to timeouts, exhausted connections, HMAC key errors, DB permission errors, or unavailable replicas:

- Do not return `active:true` based on guesswork.
- Do not return `active:false` as a **completed introspection conclusion** if the AS could not actually query (unless a specific policy has other evidence).
- Return an appropriate dependency error to the RS; the RS must not grant access without an unexpired verified cache.
- Record operational error codes, latency, and request IDs **without logging raw tokens**.

~~~mermaid
flowchart TD
    A["RS cần xác minh opaque token"] --> B{"Cache đã xác minh còn hạn?"}
    B -->|"Có"| C["Metadata được phép dùng trong TTL"]
    B -->|"Không"| D["Gọi AS introspection"]
    D --> E{"Có kết quả tin cậy?"}
    E -->|"Không: AS hoặc DB lỗi"| F["Không cấp quyền<br/>Lỗi phụ thuộc, ví dụ 503"]
    E -->|"Có"| G{"active === true?"}
    G -->|"Không"| H["401 invalid_token"]
    G -->|"Có"| C
    C --> I{"aud, scope, expiry, quyền dữ liệu đạt?"}
    I -->|"Không"| J["401/403/404 theo nguyên nhân"]
    I -->|"Có"| K["Xử lý request"]
~~~

**Fail closed** means not granting access when reliable evidence is missing; not every error turns into 401. An HTTP **503** is usually more accurate for an unverifiable AS/DB failure than `invalid_token`.

### 12.3. Sharding and Partitioning

| Strategy | Benefit | Risk |
|---|---|---|
| By issuer/tenant | Separates data domains and permissions. | Querying the wrong tenant or routing from untrusted input. |
| By digest/shard key | Distributes lookup load evenly. | Rebalancing, key synchronization, and consistency. |
| By time | Convenient for retention/cleanup. | Unexpired tokens crossing boundaries, hard to enforce table-wide unique digests. |
| By region | Reduces geographic latency. | Revocation lag, multi-region recovery, and permissions across data boundaries. |

Do not let the Client determine shard/issuer from an arbitrary introspection URL. Routing must rely on trusted configuration at the AS, while ensuring newly issued tokens are immediately queryable per SLA.

## 13. Optimizing Throughput and Preventing Overload

Suppose a system handles **20,000 API requests/second**. If every request sends introspection, the AS may face an equivalent query load and the database becomes a bottleneck despite a unique index on the digest.

Design must account for:

1. **TTL sizing** based on revocation requirements, not only performance.
2. **Cache hit ratio** and the number of concurrently active tokens/Clients.
3. **Single-flight** when multiple concurrent requests use the same token/RS context; reduces duplicate queries.
4. **Connection pools**, bounded timeouts, and request concurrency limits.
5. **Bounded retry/backoff/jitter** when the AS/DB is overloaded, avoiding retry storms.
6. **Circuit breakers** to protect RS/AS; an open breaker does not mean the token is valid.
7. **Rate limiting** introspection and protecting against token lookup brute-force.
8. **Batch cleanup** and avoiding heavy VACUUM/index pressure on the hot path.
9. **Read/write SLOs** including p95/p99 latency and replication lag.
10. **Never turn load shedding into skipping token checks**.

When an RS caches `active:true` and scope/audience for the same token, AS load drops, but **the revocation visibility window widens**. That limit must be explicitly defined prior to deployment.

## 14. Database Security and Key Management

### 14.1. Least Privilege per Service

| Component | Appropriate DB permissions | Should not have |
|---|---|---|
| Token issuer | INSERT and operations needed for token issuance transactions. | Reading data of all tenants unrelated to token issuance. |
| Introspection worker | SELECT by lookup digest, read permitted metadata. | Arbitrarily modifying scope/issuer/revocation. |
| Revocation worker | UPDATE state, outbox/audit per policy. | Issuing new tokens or changing authorization metadata out-of-band. |
| Cleanup job | Delete/anonymize expired tokens per retention. | Accessing HMAC keys or issuing tokens. |
| Analytics | Reduced-sensitivity statistics. | Accessing raw Bearer tokens or sensitive request logs. |

A system may combine processes, but should separate roles, secrets, permissions, and audits wherever possible. Also govern administrator accounts, backup/restore operators, and HMAC key usage permissions.

### 14.2. Required Defense Layers

- **CSPRNG** for token handles; never use sequential IDs/timestamps as Bearer tokens.
- **HMAC digest or cryptographic digest** instead of plaintext access tokens in tables.
- **TLS** for AS ↔ DB and AS ↔ RS introspection, with certificate verification.
- **Encryption at rest** for DBs, backups, snapshots, and disks.
- **KMS/secret manager** for HMAC keys, version control, and auditing.
- **Parameterized SQL**, input token length limits, and response size bounds.
- **Redaction** for `Authorization`, request bodies on token/introspection/revocation endpoints, and SQL parameters.
- **Issuer/tenant isolation**, DB permissions, and application-level authorization.
- **Monitoring** slow queries, issued tokens, revocations, failed introspections, replica errors, key rotations, and privileged access.
- **Retention** for metadata, audits, and backups, avoiding indefinite PII storage.

### 14.3. Restoring from Backup Can Resurrect Revoked Tokens

A particularly dangerous scenario:

~~~text
10:00  Snapshot database chứa token active.
10:05  AS commit revocation của token.
10:10  DB hỏng; hệ thống restore từ snapshot 10:00.
10:11  Nếu không replay revocation, bản ghi restored lại trông active.
~~~

When recovering, account for **WAL/PITR**, revocation history, and session/grant changes occurring after the snapshot; if exact recovery is impossible, enforce a **safe invalidation** policy for potentially affected tokens. Do not only test “the database starts up after restore”; test that **revoked tokens do not become active again**.

This is why backups, DR, and key management fall under **token security**, not only availability.

## 15. How Do Refresh Token Stores and JWTs Differ?

### 15.1. Refresh Tokens Require Additional State

Refresh tokens can create new access tokens. Therefore, a refresh token store typically requires:

- `token_family_id` and rotation relationships when using refresh token rotation.
- `used_at`, `replaced_by`, `revoked_at`, or equivalent states.
- **Reuse/replay** detection mechanisms that can invalidate the token family per policy.
- Absolute lifetime and inactivity timeout.
- Binding to Client/subject/grant and allowed subsequent scopes.
- Sender constraint if supported by the AS and required by policy.

**Do not treat refresh tokens and access tokens as having the same lifecycle**. Per RFC 6749, the client credentials grant **SHOULD NOT** return a refresh token; confidential clients normally request new access tokens using Client authentication.

### 15.2. JWTs Can Be Verified Locally Yet Still Need State

A signed JWT access token can be checked locally by the RS for signature/issuer/audience/expiration and profile claims without querying a DB on every request. However, if revocation before `exp` is needed, the system may maintain:

- Denylist by `iss` + `jti`;
- Session/grant version/generation;
- Token introspection for JWTs when supported by the AS;
- Revocation events and state caches.

**JWT does not mean a database is never needed**, and opaque tokens do not strictly require a relational database. The difference lies in the **token validation model**.

| Aspect | Opaque token + DB-backed introspection | Locally verified JWT access token |
|---|---|---|
| Proof of validity | AS looks up state and returns `active`. | RS checks signature, claims, and trust constraints. |
| Early revocation | AS updates state, RS sees it after verification/cache. | Needs supplementary state if not yet expired. |
| Request load | Depends on AS/DB unless cached. | Can avoid online state queries when policy permits. |
| Business permissions | RS must still check scope/audience/object. | RS must still check scope/audience/object. |

## 16. Case Study: Token Store for orders-api

**Context:** shopping-web is issued a 10-minute opaque token by AS `auth.example.test` to read orders-api. The AS runs PostgreSQL primary + read replica, and the RS uses an introspection cache with a 5-second max TTL. This is an **illustrative** design, not a standard configuration.

### Issuing and Using Tokens

1. AS validates the grant and determines `scope=orders:read`, `audience=orders-api`.
2. CSPRNG generates 32 random bytes; AS computes a versioned HMAC lookup digest.
3. AS INSERTs metadata with `expires_at`, `revoked_at=NULL` inside a transaction.
4. Once COMMIT succeeds, AS returns the opaque token and `expires_in`.
5. shopping-web sends the Bearer token to orders-api.
6. orders-api introspects with the AS; AS checks lookup digest, expiry, and revocation.
7. RS checks active, scope, audience, and authorization for the specific order.
8. On revocation, AS updates the database and sends invalidation (if implemented).
9. On AS/DB failure, RS does not grant access without a valid trusted cache.

### Timeline

| Time | AS/DB | RS |
|---|---|---|
| 10:00:00 | Token persisted, expires at 10:10:00. | Not cached yet. |
| 10:00:01 | Token active. | Introspects, caches active for 5 seconds. |
| 10:00:03 | AS revokes token. | RS may still have active cached data. |
| 10:00:04 | One RS receives invalidation event. | Clears cache, re-introspects, and blocks. |
| 10:00:06 | AS returns inactive. | RS missed event, but cache expired so it blocks on re-query. |
| 10:10:00 | Token expired even if unrevoked. | Rejected due to expiration. |

If the requirement is “all RSs block within at most 10 seconds”, besides TTL you must measure **replica lag, AS cache, event delivery, gateway cache, RS cache, and requests already authorized before revocation**. Do not make guarantees based solely on one TTL setting.

## 17. Mandatory Test Matrix

| Scenario | Expected result |
|---|---|
| INSERT/COMMIT succeeds | Client receives token; AS lookup finds record, returns appropriate introspection. |
| DB failure before COMMIT | AS does not return token as successfully issued. |
| COMMIT succeeds yet HTTP response lost | Token not leaked in logs; cleanup by TTL; issuance retry does not open unintended access. |
| Unique digest collision | Record not overwritten; regenerate token with bounded retries. |
| Token does not exist or one character differs | When lookup succeeds, returns inactive. |
| DB timeout during introspection | Do not treat token as inactive; report verification/dependency error. |
| Record still exists but expired | Returns inactive; do not wait for cleanup. |
| Record revoked early | Returns inactive once fresh state is read. |
| Grant revocation concurrent with token issuance | Do not leave new token active unintentionally; control via transaction/version. |
| Wrong RS audience | Reject even if token is active and scope appears matching. |
| Missing RS scope | 403 insufficient_scope per policy. |
| Valid scope/audience but wrong tenant/object | 403/404 per business permissions. |
| AS returns `active:true`, RS lacks valid introspection credential | AS rejects caller; RS does not grant access using untrusted metadata. |
| RS active cache still within TTL after revocation | Risk bounded by SLO; clear cache/invalidation when available. |
| Cache expired and AS fails | Fail closed, dependency error such as 503. |
| Newly issued token not yet visible on read replica | Introspection path satisfies read-after-write requirements. |
| Stale replica after revocation | Does not exceed revocation SLO; requires proper primary/consistency routing. |
| Rotating HMAC key while old tokens are unexpired | Plan for versioned lookup keys or reissue/revoke. |
| Restoring backup from before revocation | Does not resurrect revoked tokens. |
| Cleaning expired tokens concurrently with introspection | Never allow expired tokens active, never delete unexpired tokens. |
| SQL/logs/traces/backups accessed | No raw tokens in unauthorized places; metadata access controlled. |
| Client presents internal record ID instead of opaque token | Not accepted as a credential. |
| Sending self-declared `X-Scope` or `X-Client-Id` | RS does not treat as proof of authorization. |

## 18. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| “An opaque token is a DB auto-increment ID.” | Bearer handles must be **unpredictable** with proper entropy. |
| “Row existence alone means the token is active.” | Must still check expiry, revocation, grant, and policy. |
| “Storing plaintext tokens is safe because the DB has a password.” | DBs/backups/logs can leak; reduce risk with digests and access controls. |
| “HMAC makes a token impossible to replay.” | HMAC only protects lookup/storage; a leaked raw Bearer token can still be used. |
| “Rotating HMAC keys lets you rehash old digests.” | New digests cannot be derived from old digests alone without the raw token. |
| “COMMIT on primary means every replica sees it.” | Consistency and read-after-write testing are required. |
| “Revoking in the DB is instantly known by every RS.” | Caches/replicas/events can delay visibility. |
| “On AS timeout, returning `active:false` is convenient.” | A timeout is **unverifiable**, not an authoritative conclusion. |
| “Deleting expired rows is the expiration mechanism.” | `expires_at` must be checked at verification time. |
| “Storing a digest makes metadata non-sensitive.” | Subject, scope, tenant, and audits still need protection. |
| “JWTs definitely never need state.” | Early revocation may require denylists/sessions/introspection. |
| “Refresh tokens are identical to access tokens.” | Lifecycles, rotation, and replay risks differ. |

## 19. Self-Check Questions

1. Why does an AS usually need a state source when issuing opaque tokens? May an RS read that DB directly?
2. Distinguish **raw Bearer token**, **HMAC lookup digest**, and **internal ID**; which value must be protected as a credential?
3. Why is a token generated from auto-increment and then hashed not equivalent to a 256-bit entropy token from a CSPRNG?
4. What are the benefits and limits of storing an HMAC digest instead of a raw token?
5. If rotating an HMAC key while old tokens are still unexpired, what plan is needed?
6. Which fields in the schema help the AS verify whether a token is active, its scope, audience, and grant?
7. Why must COMMIT succeed before the AS returns the token to the Client?
8. A token is expired yet the record remains: what should introspection return?
9. Which case is **inactive** and which is **UNVERIFIABLE** when querying the DB?
10. How should revoking by grant handle race conditions with concurrent issuance of new tokens?
11. Why doesn't a transactional outbox alone guarantee every RS receives the event immediately?
12. How can a lagging replica affect newly issued and newly revoked tokens?
13. With a 30-second introspection cache and the AS revoking after 5 seconds: how much stale acceptance window remains in the example scenario?
14. How do you prevent restoring an old backup from making revoked tokens become active again?
15. When a token is active, why must scope, audience, tenant/object, and sender binding (if any) still be checked?
16. Why must a high-API-request-volume system consider cache TTL, connection pools, and retry storms rather than merely adding DB nodes?
17. Compare the state needed for access tokens, refresh token rotation, and JWT denylists.
18. Propose an end-to-end test suite for issue → introspect → revoke → re-introspect, including DB timeouts and replica lag.

**Remember:** A **Database token store** is the state source managed by the Authorization Server to identify, verify, and revoke **opaque access tokens**. Bearer tokens must be **unpredictable and kept secret**; one design can store an **HMAC lookup digest** and metadata instead of plaintext tokens. The AS must persist successfully before returning the token, verify **expiration/revocation** on introspection, authorize callers, and protect consistency across DBs, caches, and replicas. The Resource Server must still enforce **active, audience, scope, and data permissions**. A secure system is not only fast to query, but must also have **measurable revocation, fail closed when unable to verify, and recover data without resurrecting revoked permissions**.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
