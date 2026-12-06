# Hashing Tokens Before Storage

## 1. Why Hash Tokens Before Storage?

In OAuth 2.0, an **access token** is a credential a Client sends to a **Resource Server (RS)** to request API access. With a **bearer token**, any party holding the token value can generally attempt to use that token within its valid scope; knowing the user's password is not required. If a system stores access tokens in plaintext in its database and the database is read without authorization, an attacker can extract unexpired tokens and send them to the RS.

With a *reference-style* **opaque access token**, the **Authorization Server (AS)** typically manages a state record for each token. A record may hold the Client identifier, subject, scope, audience, lifetime, grant, and revocation status. The token itself returned to the Client should be a **random, unpredictable string embedding no sensitive data**.

Instead of storing the raw token string:

```text
KHÔNG NÊN:
access_token = "otk_example_sensitive_bearer_value"
client_id    = "orders-dashboard"
scope        = "orders.read"
revoked      = false
```

The AS can store a **hash or HMAC value as a lookup key**:

```text
NÊN CÂN NHẮC:
token_lookup_digest = HMAC-SHA-256(server_secret, raw_token)
client_id           = "orders-dashboard"
scope               = "orders.read"
revoked_at          = null

Giá trị raw_token chỉ được gửi cho Client khi phát hành
và có mặt tạm thời tại điểm AS cần xác minh.
```

When the RS introspects a token, the AS **re-hashes the value sent by the RS** to find the record. Thus, if an attacker obtains only the token state table, they do not easily get **usable bearer token values to call APIs**.

**Important limitation:** Hashing tokens at rest **does not protect tokens already leaked in transit, in logs, at the Client, in process memory, or via a fully compromised AS**. It is a layer to **mitigate the impact of a storage breach**, not a substitute for TLS, scope/audience verification, revocation, or application security.

In module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, this principle connects directly to **opaque tokens, introspection (RFC 7662), token expiration, revocation, caching, and fault tolerance**.

## 2. Distinguishing Token Hashing, Token Encryption, and Token Signing

Three cryptographic concepts are often confused:

| Technique | Property | What goal does it fit? |
| --- | --- | --- |
| **Cryptographic hash** (e.g., SHA-256) | One-way; derives a fixed digest from a token | Looking up or matching random tokens without needing to recover the original token |
| **HMAC** (e.g., HMAC-SHA-256) | Hash function with an AS-side secret key | Creating lookup digests bound to the AS's key |
| **Decryptable encryption** (e.g., AEAD) | With the key, original data can be decrypted | When the system genuinely **needs to recover** the secret data |
| **Digital signature/MAC on token content** | Verifies integrity/issuer per protocol | Used for structured tokens with appropriate verification mechanisms |

**Hashing is not encryption**: there is no decryption of SHA-256 or HMAC to recover the token. **Base64URL is also not encryption**; it merely turns bytes into a convenient text form.

With an **opaque reference token**, the AS usually **does not need to recover the original token** from the database. The AS only needs to check whether the token presented by the Client/RS matches a record. Therefore, storing a one-way digest can be a great fit.

Conversely, a **signed JWT access token** is usually verified by the RS via signature and claims; it is not required to have a matching stateful record. Hashing JWTs into a database becomes necessary only if the system wants **per-token denylists/allowlists, monitoring, or revocation state**; that is an architectural choice, not a universal OAuth requirement.

## 3. What Kinds of Incidents Does Token Hashing Defend Against?

Consider two scenarios:

### Scenario A — An attacker only reads a copy of the token database

If the database stores `raw_access_token`, that copy may hold active bearer credentials. If the database only stores digests of **randomly generated tokens with sufficient entropy**, an attacker cannot practically reverse-engineer tokens from digests via brute force under ordinary threat models.

### Scenario B — An attacker gains code execution inside the AS process

The AS process must handle raw tokens when issuing tokens and when receiving introspection requests. An attacker controlling the process can read tokens in memory, alter logic, access the secret store, or tamper with responses. **Hashing the database alone cannot stop this kind of compromise**.

| Incident | How does storing digests instead of raw tokens help? | What else is needed? |
| --- | --- | --- |
| Database backup read without authorization | Reduces the ability to directly turn records into usable bearer tokens | Access controls, backup encryption, retention, auditing |
| Operator with permission to query token table | Reduces exposure of raw tokens | RBAC, data access control, query auditing |
| Access logs contain bearer tokens | **Does not solve** | Redact logs, never pass tokens in URLs |
| Token stolen from browser/XSS | **Does not solve** | Client storage architecture, CSP/XSS controls, lifetime bounds |
| HTTP connection without TLS | **Does not solve** | HTTPS/TLS and certificate verification |
| AS process or HMAC key compromised | Partial protection at best, depending on attacker privileges | App hardening, secret manager, workload isolation |
| RS caches `active:true` metadata too long | **Does not solve** | TTLs, invalidation, revocation budgets |
| AS issues overly broad scope/audience | **Does not solve** | Least privilege, grant/resource checks, and RS authorization |

**Do not equate “the database only contains hashes” with “the system no longer stores sensitive data”.** Records linking tokens–users–Clients–scopes–audiences can contain sensitive data or enable activity tracking even without containing the original token values.

## 4. Prerequisite: The Original Token Must Be Unpredictable

A strong hash **cannot rescue a predictable original token**. For example:

```text
KHÔNG AN TOÀN:
token = SHA256("user-123")
token = base64("user-123:" + timestamp)
token = "access_" + sequential_database_id
```

In these examples, an attacker can try user IDs, timestamps, or sequential numbers to guess the token. Hashing once more when saving to the database **adds no entropy** to the value the Client is using.

A suitable pattern for opaque reference tokens is generating **random values from a CSPRNG**. Node.js example:

```javascript
import { randomBytes } from "node:crypto";

function issueRandomOpaqueToken() {
  // 32 byte ngẫu nhiên, tương đương 256 bit entropy danh nghĩa.
  const randomValue = randomBytes(32).toString("base64url");
  return "otk_" + randomValue;
}
```

**32 bytes/256 bits is an illustrative choice, not a mandatory length prescribed by RFC 6749.** You must evaluate the randomness source, entropy level, token length limits, and risk model. A fixed prefix `otk_` can assist operational recognition, yet **does not prove** which issuer, audience, or permission tier a token belongs to.

**High-entropy input** is precisely why a fast digest like SHA-256 or HMAC-SHA-256 can suit opaque token lookup. For **user passwords**, which typically have low entropy, you must use a proper password-hashing mechanism such as Argon2id/scrypt/bcrypt as system conditions require, never applying random-token hashing designs verbatim.

## 5. SHA-256 or HMAC-SHA-256 When Storing Tokens?

Two common design paths exist for sufficiently random tokens:

### 5.1. Unkeyed Digest

```text
lookup_digest = SHA256(raw_token)
```

Pros: simple, deterministic, easy index lookup, and no extra HMAC key management. With sufficiently high-entropy tokens, an attacker knowing the digest still cannot practically find the raw token by random guessing.

Limitations: the digest can also act as a **stable identifier** for correlating logs, records, and environments if disclosed. If tokens are generated weakly or guessable from a small space, SHA-256 does not stop attackers from hashing candidate values offline.

### 5.2. HMAC with an AS-Side Secret Key

```text
lookup_digest = HMAC_SHA256(lookup_key, raw_token)
```

Pros: adds an AS-side secret. An attacker possessing only a database copy **without `lookup_key`** cannot easily test candidate tokens the same way the AS computes digests. This design also supports domain separation by putting **purpose/issuer/token type** into the HMAC input.

Limitations: requires protecting and rotating the key, securely distributing the same key among authorized AS instances, and managing older records upon key changes. If the key leaks, the keyed protection diminishes; if raw tokens also leak, database hashing cannot block usage.

| Criterion | SHA-256 of random token | HMAC-SHA-256 with AS key |
| --- | --- | --- |
| Indexed equality lookup | Yes | Yes |
| No raw token stored | Yes | Yes |
| Requires extra key management | No | **Yes** |
| Defends against brute force on high-entropy tokens | Yes, if RNG and length meet requirements | Yes, plus a keyed layer |
| If token generated from predictable values | Still vulnerable to dictionary attacks | HMAC hinders offline checks while key is uncompromised, yet **does not fix weak tokens** |
| Key rotation | Not applicable for plain SHA-256 | Requires key version/migration design |

**There is no OAuth 2.0 requirement mandating HMAC-SHA-256 for every opaque token.** The choice must depend on the system's threat model, operational complexity, entropy source, and compliance needs.

## 6. Why Not Hash Tokens Like User Passwords in Every Case?

User passwords are usually human-chosen with a small search space. A slow, memory-hard key derivation function with a per-record salt slows down offline password guessing. By contrast, an opaque access token properly generated by a CSPRNG can carry hundreds of bits of randomness, so **there is no need to slow down verification just to defend against an infeasible dictionary attack**.

In a system handling thousands of introspection requests/second, using Argon2id on every token lookup can:

- Increase AS latency and CPU/memory load;
- Make the introspection endpoint easy to abuse for overload if rate limits are insufficient;
- Complicate indexed lookups if each record has a distinct salt while requests only provide the raw token.

**Key distinction:**

| Secret | Entropy source | Storage protection approach |
| --- | --- | --- |
| User-chosen password | Usually low/hard-to-predict entropy | Salted password hashing with appropriate cost |
| 256-bit random opaque access token | High if CSPRNG is proper | Lookup digest/HMAC may fit |
| High-entropy random refresh token | High if CSPRNG is proper | Similar digest/HMAC, plus rotation state and storage security |
| 6-digit OTP or predictable user code | Small search space | Online brute-force defenses, attempt limits, and keyed storage; never treat as high-entropy token |

If a system issues “tokens” from low-entropy data, **fix the issuance process** and assess online/offline limits. Never use a slow algorithm to excuse a guessable credential design or one accepting too many attempts.

## 7. Issuance, Hash Storage, and Introspection Flow

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant A as Authorization Server
    participant S as Kho trạng thái
    participant R as Resource Server
    C->>A: Yêu cầu cấp access token theo grant hợp lệ
    A->>A: Kiểm tra Client, grant, scope, audience
    A->>A: Sinh opaque token bằng CSPRNG
    A->>A: Tính digest/HMAC của raw token
    A->>S: Lưu digest và metadata, không lưu raw token
    S-->>A: Commit thành công
    A-->>C: access_token = raw token
    C->>R: Authorization: Bearer raw token
    R->>A: POST /introspect với raw token, xác thực RS
    A->>A: Tính digest/HMAC cùng quy tắc
    A->>S: Tra bản ghi theo digest
    S-->>A: Metadata + trạng thái hiện hành
    A-->>R: active, scope, aud, exp được phép
    R->>R: Kiểm tra audience, scope, thời hạn và quyền dữ liệu
    R-->>C: Phản hồi API theo quyết định
```

**Return the token to the Client only after committing the required state** under the issuance contract, especially with multiple AS replicas. If the token is sent to the Client before another introspection region can observe the record, the RS may receive `active:false` even for a newly issued token. That is a **read-after-issue consistency** problem, not a reason for the RS to skip validation.

The AS **does not need to retain the raw token to serve introspection**: it only needs to compute the same digest from the token sent by the RS and look up metadata.

### Why Must the RS Send the Original Token Value to the AS?

RFC 7662 defines the introspection request with a `token` field containing the token to verify. In the standard architecture, **the RS sends the raw access token in the POST form body over TLS**, along with credentials for the AS to authenticate the RS. Do not replace the `token` field with a self-computed hash unless the AS has a **dedicated contract** for it: the two sides could use different algorithms, keys, or domain separation; moreover, a “hashed token” could accidentally become a usable credential itself if an endpoint treats it as a token.

The benefit of hashing at rest lives in the **internal store**, not in requiring Clients and RSs to alter RFC 6750 bearer token syntax.

## 8. Database Model: Storing Only Lookup Keys and Metadata

An illustrative stateful table **shown in SQL**, not a mandatory OAuth schema:

```sql
CREATE TABLE oauth_access_tokens (
    issuer_id          TEXT NOT NULL,
    token_kind         TEXT NOT NULL,
    digest_key_version TEXT NOT NULL,
    token_digest       BYTEA NOT NULL,
    client_id          TEXT NOT NULL,
    subject_ref        TEXT,
    grant_ref          TEXT,
    scope_value        TEXT NOT NULL,
    audience_id        TEXT NOT NULL,
    issued_at          TIMESTAMPTZ NOT NULL,
    expires_at         TIMESTAMPTZ NOT NULL,
    revoked_at         TIMESTAMPTZ,
    PRIMARY KEY (
        issuer_id, token_kind, digest_key_version, token_digest
    )
);

CREATE INDEX oauth_access_tokens_grant_idx
    ON oauth_access_tokens (issuer_id, grant_ref);
```

Notes:

1. **There is no `raw_access_token` column.** The token is created at the AS and returned to the Client only at issuance.
2. `token_digest` is binary data or a fixed encoding, and must retain the full length of the algorithm; never truncate arbitrarily just to save index space.
3. `issuer_id` and `token_kind` organize trust domains and avoid mixing access/refresh tokens. Namespace separation must align with the HMAC input.
4. `digest_key_version` supports key management when using HMAC; when using unkeyed SHA-256, you can still store an algorithm/digest version per design.
5. `scope_value`, `subject_ref`, `grant_ref`, and audience remain **potentially sensitive metadata**; apply access controls, backup encryption, TTL/retention, and auditing.
6. Do not assume every system has only one audience or one grant reference; join tables or different data types may be needed.

**Equality indexing lets the AS look up digests in suitable time**, rather than scanning the entire table and hashing each token or comparing raw credentials against every record.

### Why Not Use a Unique Random Salt Per Row and Scan the Whole Table?

With password hashing, a per-row salt stays on the record because the **username** lets you find the exact row before checking the password. With an opaque token that is just a random string, the AS may **not know which row** before looking it up; if every row used a random salt with no lookup ID, it would have to scan millions of records to test.

If per-record salts are required, a **token structure with a non-secret lookup ID + secret verifier** can be used, finding the row via the ID and verifying the hashed verifier. That is a different design requiring protection of both parts and never treating the lookup ID as proof of authorization.

## 9. Node.js Example: Issuing Tokens and Computing Lookup HMACs

The example below uses **CSPRNG and HMAC-SHA-256** for an opaque reference token. The database, issuer policy, and secret manager functions are hypothetical interfaces; the snippet illustrates **encrypting/protecting credentials at rest**, not a complete OAuth library.

```javascript
import { randomBytes, createHmac } from "node:crypto";

// Kết quả secretManager.readKey() chỉ tồn tại tại backend AS
// có phân quyền; KHÔNG hardcode khóa vào source.
function calculateLookupDigest(rawToken, lookupKey, tokenKind) {
  if (typeof rawToken !== "string" || rawToken.length === 0) {
    throw new Error("invalid_token_value");
  }
  if (!["access", "refresh"].includes(tokenKind)) {
    throw new Error("invalid_token_kind");
  }

  // Domain separation: hai loại token không dùng cùng namespace.
  // Trong production có thể bổ sung issuer/tenant đã xác thực.
  const mac = createHmac("sha256", lookupKey);
  mac.update("oauth2-token-storage-v1:");
  mac.update(tokenKind);
  mac.update(":");
  mac.update(rawToken, "utf8");
  return mac.digest(); // Buffer 32 byte; lưu dưới dạng binary.
}

async function issueOpaqueAccessToken(grant, asContext) {
  const rawToken = "otk_" + randomBytes(32).toString("base64url");
  const keyVersion = asContext.currentLookupKeyVersion;
  const lookupKey = await asContext.secretManager.readKey(keyVersion);

  const digest = calculateLookupDigest(rawToken, lookupKey, "access");
  await asContext.store.insertAccessToken({
    tokenDigest: digest,
    digestKeyVersion: keyVersion,
    issuerId: grant.issuerId,
    clientId: grant.clientId,
    subjectRef: grant.subjectRef,
    scope: grant.allowedScope,
    audience: grant.allowedAudience,
    expiresAt: grant.expiresAt,
    revokedAt: null
  });

  // Chỉ trả raw token sau khi insert/commit thành công.
  return {
    access_token: rawToken,
    token_type: "Bearer",
    expires_in: grant.accessTokenLifetimeSeconds,
    scope: grant.allowedScope
  };
}
```

In production code, the AS must also:

- Verify the authorization grant, Client, scope/audience, and lifetime **before issuing the token**.
- Ensure transactions/commits, uniqueness, and proper issuance error handling.
- Never log `rawToken`, digests, or HMAC keys in exceptions, traces, or metrics.
- Limit how long raw tokens live in memory to what the runtime reasonably allows.
- Define how the current key version is fetched, failing closed if the secret manager is unavailable.
- Separate secrets across production/staging and trust domains; configure IAM so only AS workloads may compute digests.

**Never use the `access_token` returned to the Client itself as the HMAC key.** The HMAC key must be an AS-owned secret, independent of the original token and managed under a key lifecycle.

## 10. Example of Looking Up Hashed Tokens During Introspection

When the RS receives an opaque token from a Client, it sends that value to the AS via **POST introspection**:

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_random_reference_value&token_type_hint=access_token
```

The AS authenticates the RS, authorizes the caller, computes the HMAC, and looks up the record:

```javascript
async function lookupAccessToken(rawToken, asContext) {
  // Không cho caller chỉ định thuật toán hoặc khóa HMAC.
  const versions = asContext.acceptedLookupKeyVersions;

  for (const version of versions) {
    const key = await asContext.secretManager.readKey(version);
    const digest = calculateLookupDigest(rawToken, key, "access");

    const row = await asContext.store.findByDigest({
      issuerId: asContext.issuerId,
      tokenKind: "access",
      digestKeyVersion: version,
      tokenDigest: digest
    });
    if (row) return row;
  }
  return null;
}

async function introspectOpaqueAccessToken(rawToken, caller, ctx) {
  if (!ctx.isAuthorizedIntrospectionCaller(caller)) {
    throw new Error("introspection_caller_not_authorized");
  }

  const token = await lookupAccessToken(rawToken, ctx);
  if (!token) return { active: false };
  if (token.revokedAt || ctx.now() >= token.expiresAt) {
    return { active: false };
  }
  if (!ctx.grantAndClientStillAcceptable(token)) {
    return { active: false };
  }

  // Các điều kiện audience/sender-binding và dữ liệu trả về
  // còn phụ thuộc hợp đồng AS-RS và quyền của caller.
  return ctx.buildAuthorizedIntrospectionResponse(token, caller);
}
```

**The pseudocode does not implement all of RFC 7662**; in practice, checks on grants, times, scopes, audiences, sender-constraining, policies, and introspection permissions can be more involved. Never disclose sensitive metadata to an unauthorized caller. If the **HMAC key or state store is unavailable**, the AS must treat it as an infrastructure error rather than defaulting to `active:true`.

With multi-version HMACs, looping over keys must be **strictly bounded**. Never allow callers to supply arbitrary key versions or data that could force the AS to run thousands of HMAC/database lookups. Bound token length, introspection rate, timeouts, and caller privileges.

## 11. Token Comparison and Timing Side-Channel Risks

When comparing credentials or digests in application code, unsafe comparison can make response times depend on the number of matching leading bytes. For secrets, when comparing directly in memory, use an appropriate **constant-time comparison function** for verified-length byte buffers.

```javascript
import { timingSafeEqual } from "node:crypto";

function equalDigest(a, b) {
  if (!Buffer.isBuffer(a) || !Buffer.isBuffer(b)) return false;
  if (a.length !== b.length) return false;
  return timingSafeEqual(a, b);
}
```

However, in a **database-indexed digest lookup** model, the AS usually looks up a row by a digest computed from the input token; there is not necessarily an in-code `===` comparing two raw tokens. The existence/non-existence query itself can exhibit timing differences, so **constant-time comparison is not the only control**:

- Bound input token size and handle malformed syntax;
- Protect the introspection endpoint with caller authentication/authorization;
- Rate limit and monitor token guessing attempts;
- Never report details like “first 8 bytes matched” or row data;
- Use high-entropy random tokens so guessing is infeasible;
- Keep HMAC algorithms and key state out of public errors.

**Do not claim an entire application is “constant-time” simply because it calls `timingSafeEqual`.** Databases, caches, I/O, and other code branches can still introduce side channels; evaluate against the real threat model.

## 12. Hashing Refresh Tokens: Same Principles, More Complex Lifecycle

A **refresh token** is a credential the Client presents to the AS token endpoint to request a new access token. It usually has a different lifetime and usage pattern than an access token, making **not storing raw refresh tokens** even more beneficial where feasible.

Example of storing refresh token state:

```text
refresh_digest    = HMAC-SHA-256(refresh_lookup_key, raw_refresh_token)
client_id         = "orders-dashboard"
grant_ref         = "grant-42"
family_ref        = "family-7"
issued_at         = ...
expires_at        = ...
consumed_at       = null
revoked_at        = null
successor_ref     = null
```

### Rotation Must Be Atomic

In **refresh token rotation**, the AS may issue a new refresh token and invalidate the previous one. Hashing at rest **does not prevent replay on its own**. The AS must guarantee a token can be successfully consumed only once per policy, even under concurrent requests.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Authorization Server
    participant S as Kho refresh token đã hash
    participant X as Bên giữ bản sao bị đánh cắp
    C->>A: grant_type=refresh_token, raw_refresh_1
    A->>S: Lookup hash(refresh_1)
    S-->>A: Bản ghi còn current và hợp lệ
    A->>S: Transaction: consume refresh_1, tạo digest(refresh_2)
    S-->>A: Commit thành công
    A-->>C: access token mới và refresh_2
    X->>A: Dùng lại raw_refresh_1
    A->>S: Lookup hash(refresh_1)
    S-->>A: Token đã consumed
    A-->>X: invalid_grant
    Note over A: Xử lý reuse/family theo chính sách
```

To **detect reuse**, the AS usually needs to keep a record of **consumed state** long enough per policy. Deleting the old token's digest immediately can leave the AS knowing only that the token does not exist, making it hard to distinguish an old token replay from an invalid random token. Keeping tombstones/family links must balance abuse detection with retention and personal data rules.

Under OAuth 2.0 Security Best Current Practice (RFC 9700), refresh tokens issued to **public Clients** require replay defenses such as **rotation or sender-constraining**. Hashing at rest protects stored records only; it **does not replace** rotation, sender-constraining, lifetime limits, or Client/grant checks.

## 13. Never Mix Namespaces Between Access Tokens and Refresh Tokens

If a value meant as a **refresh token** is mistakenly accepted at an **access token** endpoint, token confusion can arise. Hash storage designs should enforce clear **domain separation**:

```text
digest_access  = HMAC(k_access,  "oauth:access:"  || raw_token)
digest_refresh = HMAC(k_refresh, "oauth:refresh:" || raw_token)
```

You can use **separate keys** or a shared key with carefully designed distinct purpose prefixes, alongside a **token kind** column in the schema. What matters is:

1. Access token introspection never accidentally validates a refresh token.
2. The refresh token endpoint never treats an access token as a refresh token.
3. Never confuse `revoked_at`, `consumed_at`, scope, and lifetime between the two token types.
4. Endpoints and caller permissions are separated by purpose.
5. Never rely merely on display prefixes like `otk_` or `rt_` in place of record verification.

Even though random token collisions have negligible probability, **domain separation clarifies the security model and limits implementation bugs**.

## 14. Managing and Rotating HMAC Keys

HMAC introduces an AS-side secret, so the problem is no longer just hashing tokens. **Lookup HMAC keys** must be strictly managed:

- Generated via an approved CSPRNG mechanism at sufficient length;
- Stored in a secret manager/KMS/HSM matching the deployment model;
- Restricted to workloads authorized to use the key; never sent to Clients or RSs;
- Never placed in source code, images, Git, logs, crash dumps, or unprotected backups;
- Separated between production/staging and isolated trust domains;
- Assigned ownership, audits, rotation schedules, revocation, and recovery plans.

### 14.1. Special Issue: Cannot Rehash Offline Without the Raw Token

Suppose the database only stores:

```text
digest_v1 = HMAC(key_v1, raw_token)
```

To migrate to:

```text
digest_v2 = HMAC(key_v2, raw_token)
```

The AS **cannot compute `digest_v2` from `digest_v1` alone** without the original token. This is an intentional consequence of one-way hashing.

Therefore, a viable rotation plan can be:

1. **Issue new tokens using key v2** starting at the cutover time;
2. **Keep v1 in verify-only mode** for existing unexpired tokens for a bounded window;
3. When a Client/RS presents an old token for verification, the AS can compute the v1 digest and, if needed, perform a **controlled migration** to v2 in an appropriate transaction;
4. After all v1-linked tokens expire/are revoked or migrated, **stop accepting and destroy v1** per policy.

If old tokens have very long lifetimes and are never presented to migrate, the AS may have to keep key v1 longer or accept **revoking/reissuing old tokens** when retiring v1. No magic allows simultaneously dropping key v1 immediately and verifying un-recomputable v1 HMAC digests.

### 14.2. If Key v1 Is Compromised

This differs from **scheduled rotation**. When an HMAC key is leaked, the extra protection against offline guessing weakens. If all tokens are sufficiently strong random values, digests remain hard to reverse; however, investigate whether attackers also accessed the AS, database, or raw tokens.

An incident response plan is needed: restrict access, shift issuance to a safe key, evaluate live tokens, force re-issuance/revocation where needed, and monitor anomalies. **Never blindly swap keys** in a way that suddenly prevents looking up all unexpired tokens without a migration strategy.

## 15. Does Hashing Tokens Prevent Revocation or Expiration?

No. Hashing only changes **how tokens are stored and looked up**. Active state must still be evaluated by the AS based on expiration, revocation state, grant, Client, and relevant policies.

```text
function effective_active(token_record, now):
    return token_record exists
       AND token_record.revoked_at is null
       AND now < token_record.expires_at
       AND grant_and_client_still_allowed(token_record)
       AND other_AS_policy_conditions_hold(token_record)
```

The AS can use the same digest to update the record on **revocation**:

```sql
UPDATE oauth_access_tokens
SET revoked_at = CURRENT_TIMESTAMP
WHERE issuer_id = :issuer_id
  AND token_kind = 'access'
  AND digest_key_version = :key_version
  AND token_digest = :digest;
```

In practice, RFC 7009 defines the **token revocation endpoint**; the blast radius on related tokens/grants depends on the AS and policy. When the AS accepts a revocation request, it can use the supplied raw token to compute the digest and find the record, without storing the raw token.

**Expired tokens do not need a periodic background job updating a status column to stop being active.** Time checks must run at introspection and at the RS per contract. Cleaning up expired records is a retention task, not the sole condition ensuring a token is invalid.

## 16. Impact on Resource Server Introspection Caching

When opaque tokens are verified frequently, the RS can cache introspection results to reduce latency. However, **caching must not turn a token digest into independent authorization proof**.

An internal cache key can be computed from the token via a protected HMAC or digest alongside trust context:

```text
cache_key = HMAC(cache_key_secret,
                 issuer || resource_server_identity ||
                 tenant_context || raw_access_token)
```

This design avoids putting raw tokens into cache keys that could be logged, yet:

- Cache keys can still act as **activity-correlating identifiers**; never publish them to public dashboards.
- Introspection results may depend on issuer, RS caller, audience, tenant, and policy, so cache keys must include **every dimension that changes the outcome**.
- Caches must store only permitted metadata, protect read access, and avoid sharing across RSs outside the same trust domain.
- Digests used in caches can use a **different key from the database HMAC key** to shrink blast radius.
- A cache hit does not remove per-request checks for scope, audience, and record-level permissions.

### TTL and Revocation

```text
if metadata.active is exactly boolean true:
    remaining = metadata.exp - now  # nếu exp có
    ttl = min(
        configured_positive_cache_ttl,
        remaining,
        revocation_staleness_budget,
        other_security_limits
    )
    cache_only_if_ttl_positive(ttl)
else:
    do_not_authorize()
```

If `exp` is required by the RS–AS contract yet absent from the response, the RS must reject. If optional, enforce a conservative TTL policy or do not cache. **Never extend expired caches during AS timeouts**.

A token already revoked at the AS may still be accepted by the RS **while a positive cache remains unexpired**. Hashing tokens in the database **does not shorten revocation lag** if caching and state synchronization are not designed. Measure the time from revocation commit until every RS stops accepting the token.

## 17. Fault Tolerance: Database, HMAC Key, or AS Unavailable

Hashing at rest adds an extra dependency when using HMAC: **the AS needs access to the HMAC key** to verify tokens. Beyond the database, there may be a secret manager/KMS and replication.

| Incident | Consequence | Appropriate behavior |
| --- | --- | --- |
| Token state database unreachable | AS cannot look up token | Never default to `active:true`; return appropriate infrastructure error |
| HMAC key not loaded/revoked | Cannot compute valid digest | Fail closed, alert operations, recover key per runbook |
| AS replica has not seen new token | Introspection may report token absent | Fix read-after-issue consistency; RS never skips validation |
| AS replica has not seen revocation | May return `active:true` from stale state | Bound replica lag, choose reads matching revocation SLO |
| RS cache still active after revocation | RS may permit during TTL | TTL/invalidation and end-to-end monitoring |
| AS introspection timeout | RS does not know current state | Use unexpired cache only if policy allows; otherwise deny access |
| Incomplete key rotation rollout | Different AS instances compute digests under different versions | Versioned rollout, consistent accepted key sets, multi-instance testing |

**Infrastructure failures must be distinguished from genuinely inactive tokens.** The AS can return `active:false` for non-existent or revoked tokens per RFC 7662; yet when the AS itself cannot read the database or load the required key, pretending verification succeeded is unsafe.

When unable to verify a token and lacking a valid cache, the RS should **fail closed**, potentially returning HTTP `503` per the API contract. Never use a “temporarily accept all tokens” fallback to preserve uptime.

## 18. Storing Tokens on the Client and Storing Hashes at the AS Are Two Different Problems

A common misconception is: “If the AS only stores hashes, the Client should also only store hashes.” Yet the Client **must possess the actual credential** to present to the RS. Storing only a digest leaves the Client with no raw token to send per protocol, unless the system turns the digest into a new credential — which **loses the breach-mitigation benefit** if the RS accepts the digest as a token.

| Location | What is stored or used | Protection goal |
| --- | --- | --- |
| **Client backend** | Raw access/refresh tokens when needed for use | Secret manager/encrypted vault, narrow access, rotation, and retention |
| **Browser/public Client** | Token state per appropriate security architecture | Mitigate XSS, avoid URLs/logs, consider BFF/session |
| **AS token database** | Digest/HMAC + metadata | Reduce risk of extracting raw tokens from DB copies |
| **RS request handling** | Raw access token in header/ephemeral variable | Never log, retain only while verifying |
| **AS introspection endpoint** | Raw token from request, internal digest computation | TLS, RS authentication, never log body |
| **RS introspection cache** | Verified metadata, protected cache key | TTL, audience/issuer isolation, revocation budget |

If a Client must persist refresh tokens long-term, use a secret vault/encrypted storage matching the Client's threat model. **Hashing at rest at the AS does not mean raw credentials can be eliminated everywhere else.**

### Transmitting Tokens in Transit

Clients should send bearer access tokens via `Authorization: Bearer <token>` over HTTPS per RFC 6750. Putting tokens in URLs raises exposure risks via history, logs, Referer, links, and APM. RSs using introspection can send the raw token **in the POST form body** to the AS per RFC 7662, protecting the channel and avoiding logs. Do not confuse transmitting tokens with storing digests in the database.

## 19. Digest Identifiability and Privacy Considerations

Token digests are usually hard to reverse when raw tokens are strongly random. Yet a stable digest or HMAC can still **correlate events using the same token** throughout its lifetime.

For instance, if every log table, metric, and APM trace writes the raw `token_digest`, someone with log read access can stitch together all requests from one user/Client even without seeing the raw token.

Therefore:

- Never put token digests/HMACs in high-cardinality **metric labels**.
- Never use `token_digest` as a public request/trace ID.
- If incident investigation requires a token fingerprint, use it only in protected audit systems with an explicit purpose and retention limit.
- Avoid sharing the same stable digest across organizations or environments unnecessarily.
- Access control, data encryption, backup restrictions, and metadata auditing remain necessary.

**Privacy protection is not only about preventing digest reversal**, but also controlling activity linkability, metadata access, and data retention durations.

## 20. Monitoring and Auditing Token Hashing Mechanisms

A system storing tokens by digest must measure both performance and security without recording credentials:

| Suggested metric/audit | Purpose | What not to do |
| --- | --- | --- |
| `token_issue_total` | Tokens issued by controlled issuer/Client/grant type | Log raw access/refresh tokens |
| `token_lookup_latency_ms` | p50/p95/p99 hashing and lookup duration | Log input tokens or full digests |
| `token_lookup_miss_rate` | Detect wrong key version, missing tokens, or abuse | Use tokens as metric labels |
| `lookup_key_version_usage` | Track aggregate tokens still relying on old keys | Expose HMAC key values |
| `lookup_key_load_failures` | Detect secret manager/KMS failures | Print keys or backend credentials |
| `introspection_active_false_rate` | Trend of inactive tokens | Merge timeouts into “token invalid” |
| `refresh_reuse_detected_total` | Detect rotation replays/races | Store raw refresh tokens in events |
| `revocation_enforcement_delay_ms` | From AS revoke commit until RS stops allowing | Measure DB update alone and claim token is blocked |
| `as_replication_lag_ms` | Assess freshness of token/grant stores | Ignore impact on introspection caches |

Audits may record request ID, Client ID, issuer, grant reference, and **key version** if genuinely needed, never recording raw bearer tokens, refresh tokens, or HMAC keys. Identity-linking strings require access controls and retention bounds.

### Special Alerting During Key Rotation

If immediately after switching to `key_v2`, `token_lookup_miss_rate` spikes in an AS region, instances may not have loaded the same accepted key set or queries may use the wrong version. The fix is to **restore trusted key configuration/read paths**; never bypass hashing or pass introspection to temporarily silence errors.

## 21. Testing Hashing at Rest and Token Validation

| Test | How to verify | Expected result |
| --- | --- | --- |
| CSPRNG token generation | Inspect issuance flow and RNG source | Does not rely on timestamps/user ID/`Math.random()` |
| No raw token stored | Inspect schema, sample records, and backups in test env | No raw bearer token in state table |
| Deterministic digest | Same token, key, and token kind | Produces identical digest |
| Domain separation | Same raw value but different token kind | Access and refresh digests differ |
| Altering one token byte | Token character modified | Fails to match existing record |
| Indexed lookup | Inspect query plan and index keys | No full scan of token table |
| Non-existent token | Unknown random raw token | AS returns `active:false` when verification succeeds |
| Expired token | `expires_at` passed | AS treats token as inactive |
| Revoked token | `revoked_at` set | AS does not return token active |
| Locked Grant/Client | Token record remains yet grant is invalid | Token rejected per policy |
| Wrong issuer/audience | Token from another trust domain/resource | RS rejects, never treats scope as proof |
| Missing/corrupt HMAC key | AS cannot compute digest | Reports infrastructure error, never `active:true` |
| Key rotation v1 → v2 | Old tokens, new tokens, and AS instances | Both look up properly during allowed transition window |
| Retiring v1 | v1 tokens expired/reissued or revoked | No longer depends on key v1 per schedule |
| Replica has not seen new token | Introspect immediately after issuance | Honors read-after-issue contract; RS never grants by guesswork |
| Replica has not seen revocation | Have AS-2 read lagging state | Does not breach committed revocation SLO |
| Two concurrent refreshes | Same raw refresh token sent twice | One valid consumption per policy, atomic check |
| Refresh token replay | Reuse already-consumed token | AS rejects and enforces reuse policy |
| Log/tracing data | Run successful and failed issue/introspection/revoke | Never leaks raw tokens, HMAC keys, or unnecessary digests |
| RS cache TTL expired | AS timeout/`5xx` after cache miss | RS fails closed, never revives metadata |
| Bad introspection caller | Invalid RS credential | AS discloses no metadata, grants no access |
| Token in URL | Client sends `?access_token=...` | RS enforces policy rejecting URL bearer tokens |

Maintain **unit tests** for digest algorithms, **integration tests** against a real AS/token store, and **end-to-end tests** across Client → RS → introspection → AS, including caching, revocation, and multiple AS instances. Proving a digest contains no readable token alone is **not enough** to declare a token system secure.

## 22. Real-World Scenario: Database Backup Exposure on a Sales Platform

A platform has:

- `orders-dashboard` using 15-minute opaque access tokens;
- `orders-api` verifying tokens via introspection;
- AS with two instances and a database storing token state;
- RS caching positive introspection results for up to 20 seconds.

### Option A: Database Stores Raw Tokens

```text
token_value = "otk_secret_raw_ABC"
scope       = "orders.read"
audience    = "https://orders-api.example.test"
expires_at  = 15:15
```

If a backup taken at 15:05 leaks, anyone accessing the backup can extract raw token `otk_secret_raw_ABC` and attempt to use it until it expires or is blocked. Damage depends on scope, audience, data permissions, remaining lifetime, and sender constraints.

### Option B: Database Stores Only HMAC Digests

```text
token_digest = HMAC_SHA256(lookup_key, raw_token)
scope        = "orders.read"
audience     = "https://orders-api.example.test"
expires_at   = 15:15
```

When **only the database backup** leaks and **`lookup_key` is not compromised**, the copy does not directly yield a bearer token an attacker can send to the RS. If raw tokens were generated with a strong CSPRNG, guessing the raw token from its digest is infeasible under ordinary threat models.

However, scope/audience/subject metadata may still need to be treated as sensitive data. If the attacker can also access logs containing `Authorization` headers, the value of hashing at rest is limited because raw tokens may have already leaked elsewhere.

### Questions the Design Team Must Answer

1. In the case of **losing only the database backup**, what specific risk did hashing at rest reduce?
2. If **both the AS and `lookup_key` are compromised**, how must the incident scope be re-evaluated?
3. Why must operations still revoke tokens/grants in certain incidents rather than only swapping HMAC keys?
4. If the AS rotates keys while 15-minute tokens remain alive, how do you prevent introspection from suddenly returning `active:false` due to lost lookups?
5. If the RS caches positives for 20 seconds after revocation, why doesn't HMAC make the RS detect it immediately?
6. How do `orders.read` scope and `orders-api` audience bound impact if a raw token is actually stolen?

## 23. Misconceptions to Avoid

1. **“Hashing tokens in the database means tokens are no longer secrets.”** False. Raw bearer token values must still be protected.
2. **“Using Base64URL to store tokens counts as hashing.”** False. Base64URL is a reversible encoding.
3. **“Any string is safe if hashed with SHA-256.”** False. Predictable inputs remain vulnerable to dictionary attacks.
4. **“Opaque tokens must always be stored using HMAC; OAuth mandates it.”** No. HMAC is an architectural choice, not a mandatory condition of RFC 6749.
5. **“Hashing access tokens suffices to prevent refresh token replay.”** False. Refresh rotation/sender-constraining addresses replay in its own model.
6. **“RS should send hashes instead of raw tokens to introspection for greater safety.”** Not by default under RFC 7662; requires a dedicated contract if changed.
7. **“Using Argon2id for all opaque tokens is always safer.”** Not inherently, given high token entropy and introspection traffic performance needs.
8. **“Losing a hashed database has no consequences.”** False. Metadata, identifiers, and permissions can still leak.
9. **“Since tokens are hashed, logging Authorization headers is fine.”** False. Logging raw tokens is a separate credential leak path.
10. **“HMAC-v1 can be rehashed to HMAC-v2 from digest-v1 alone.”** Impossible due to one-way hashing.
11. **“Changing the lookup key automatically protects and keeps all old tokens searchable.”** False. Requires a migration or reissue/revoke policy.
12. **“Hashing at rest makes revocation take effect instantaneously.”** False. Introspection caches and replica lag still apply.
13. **“`active:true` is enough to grant access.”** False. The RS still verifies issuer, audience, scope, and record-level permissions.
14. **“Since digests are irreversible, they can be published to public metrics.”** No. Digests allow activity correlation and leak operational info.
15. **“With token hashing, the Client doesn't need to keep the original token.”** False. The Client still needs the credential to call RSs per protocol.

## 24. Self-Check Questions

1. Why does storing raw bearer access tokens in a database increase damage when a database copy leaks?
2. How does a cryptographic hash differ from two-way encryption and Base64URL?
3. Why does an opaque token require a CSPRNG and high entropy even when the AS stores digests?
4. When might a SHA-256 digest suffice? What benefits and responsibilities does HMAC-SHA-256 add?
5. Why isn't slow password hashing necessarily appropriate for a 256-bit random access token?
6. If the AS only stores digests, how does it look up tokens from introspection requests?
7. Why can per-record random salts complicate lookups when tokens lack a separate ID?
8. What bug does domain separation between access tokens and refresh tokens help avoid?
9. Does hashing refresh tokens prevent replay automatically? What rotation state is required?
10. Why does HMAC key rotation require a plan to retain key v1, migrate, revoke, or reissue?
11. How does losing the lookup key differ from losing the digest database?
12. During what window can a token revoked at the AS still be accepted by an RS?
13. If an RS cannot reach the AS because the AS lacks the HMAC key, how should the access token be handled?
14. Why is caching by `sub` unsuitable as a replacement for token-based lookups?
15. Why must metadata and audits still be protected even when only token digests are stored?
16. Which tests prove that token issuance, introspection, and revocation all work after key rotation?

**Remember:** **Hashing tokens before storage** is a mechanism to mitigate impact when an **opaque token database is read without authorization**: the AS stores **digests/HMACs and metadata**, while the Client retains and sends **raw bearer tokens** per protocol. True security begins with **unpredictable CSPRNG tokens**, choosing SHA-256/HMAC fitting entropy and threat models, **protected lookup keys, well-designed indexes and rotation**, keeping raw tokens out of logs/backups, and atomically updating refresh rotation state. Resource Servers must still verify opaque tokens via **trusted introspection**, checking **`active`, issuer, audience, scope, lifetime, revocation, and resource permissions**, while controlling caches and failing closed when unable to verify. **Hashing at rest is one layer of defense, not a replacement for overall OAuth 2.0 security.**
