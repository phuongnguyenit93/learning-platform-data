# Server-Side Token Storage

> **Chapter:** Token storage  
> **Lesson:** Server-side token storage  
> **Scope:** OAuth 2.0 with opaque access tokens, Authorization Server (AS), OAuth confidential client or Backend for Frontend (BFF), Resource Server (RS), and Token Introspection per RFC 7662.  
> **Objective:** Know which server needs to store which type of token, distinguish storing a **retrievable secret** from a **one-way lookup key**, and design lifecycle and revocation capabilities, access control, caching, encryption, key rotation, and incident handling without exposing bearer tokens.

## 1. What Does “Server-Side Token Storage” Mean?

In OAuth 2.0, an access token is a credential issued by the Authorization Server to a client to present at a Resource Server. With an **opaque access token**, the token value is usually a random secret string that does not contain claims that the recipient can decode on its own, for example:

```text
access_token = "4gsN...jW9q"  // chuỗi minh họa, không phải token thật
```

A system may need **server-side token storage** for three different reasons:

1. **The Authorization Server needs to look up token state:** is the token still active, which client/grant does it belong to, what are its scopes/audiences, and has it expired or been revoked?
2. **A client running on a backend/BFF needs to use the token to call an API:** the server must be able to retrieve the bearer token itself to place in the `Authorization` header when sending requests.
3. **The Resource Server needs to reduce how often it queries the Authorization Server:** it may temporarily store introspection results (cache) for a short duration, subject to expiration and revocation policies.

These three places **should not share the same storage pattern**. The AS may only need a one-way HMAC/hash of the token to look up state; a backend client needs to **recover the bearer token value**, so a one-way hash is not enough; and the RS usually does not need to keep raw tokens long-term, only caching verified metadata.

**Core principle:** choose the storage mechanism based on whether that component needs to **verify**, **use**, or **cache** the credential; do not apply “encrypt everything” or “hash every token” as a one-size-fits-all solution for every role.

## 2. Storage Locations and Component Responsibilities

| Component | What needs to be stored? | Need to retrieve the raw token? | Security goal |
| --- | --- | --- | --- |
| **Authorization Server** | Lookup key, token/grant state, scope, audience, timestamps, and revocation data | Usually **no** for random reference access tokens | Do not expose bearer tokens from the database; introspect accurate state |
| **OAuth backend client** | Access token/refresh token if needed to call APIs or refresh | **Yes**, when making requests/refreshing | Controlled decryptable encryption; accessible only by valid workloads |
| **Backend for Frontend** | Server-side tokens and session mapping | **Yes** for tokens that must be presented to the RS | Browser does not hold tokens; session cookie is protected |
| **Resource Server** | Cached introspection results (if permitted) | Usually **no** after verification | Bounded cache TTL, isolated metadata, and no granting access from stale data |
| **Gateway** | Inspection metadata or session/principal depending on architecture | Only when truly needed | Do not forward credentials to services with the wrong audience |
| **Observability/backup** | Audit ID, state, redacted metrics | **Should not** contain raw bearer tokens | Reduce impact if logs/backups are accessed without authorization |

Do not mix a **client secret used to authenticate an OAuth client** with an **access token used to call an RS**. A client secret may help a client request a token, but it is not a bearer access token; an access token accepted by an RS is also not a credential for authenticating the client at the token endpoint.

In `client_credentials` flows, a backend may only need to keep the access token in short-lived memory because it can request a new token when needed. In authorization code flows with a user, a BFF may need to store the refresh token longer to maintain a valid session. The storage policy must align closely with that purpose.

## 3. Opaque Tokens Are Usually References to State at the AS

A common model:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant S as Token State Store
    participant RS as Orders Resource Server

    C->>AS: Xin token với grant hợp lệ
    AS->>AS: Sinh secret ngẫu nhiên đủ entropy
    AS->>S: Lưu HMAC lookup + trạng thái và metadata
    S-->>AS: Commit thành công
    AS-->>C: Opaque access token
    C->>RS: GET /orders/123 + Bearer token
    RS->>AS: POST /introspect (RS có credential riêng)
    AS->>S: Tra lookup và kiểm hiệu lực
    S-->>AS: scope, aud, exp, revoked, grant
    AS-->>RS: active và metadata được phép
    RS->>RS: Kiểm aud, scope, expiry, owner
    RS-->>C: Kết quả theo quyền
```

**A reference token is not a database row ID exposed to the client.** If a token is a sequential string or has a predictable structure, an attacker can try many values. In practice, use a **CSPRNG** with sufficient entropy, such as 32 random bytes (256 bits) represented as unpadded Base64URL.

```javascript
import { randomBytes } from "node:crypto";

function newOpaqueAccessToken() {
  return randomBytes(32).toString("base64url"); // Thường 43 ký tự.
}
```

This is an AS-side example; the returned value should not be logged. Base64URL is only a byte representation, not data encryption; unpredictability comes from the cryptographic random source. A 32-byte length is an implementation choice with a large safety margin, **not a mandatory length for all OAuth access tokens**.

## 4. Storing Raw Tokens, Hashes, or Encryption: Choosing the Right Mechanism

These techniques serve different purposes:

| Technique | Can the raw token be recovered? | When to use? | Notes |
| --- | --- | --- | --- |
| **Raw plaintext** | Yes | Only in memory when needed, with an extremely narrow scope | Exposed database/plaintext backups can lead to immediate replay |
| **One-way hash** | No | AS looking up high-entropy random opaque handles | Does not solve the need for a client to send the token later |
| **One-way HMAC** | No | AS/cache creating a lookup key or secret-keyed fingerprint | Must protect the HMAC key and plan for rotation |
| **Decryptable encryption** | Yes, with the appropriate key | Backend/BFF must retrieve the token to present to an API or refresh | KMS, key version, AEAD, RBAC, avoid logging plaintext |
| **Tokenization / internal handle** | Depends on design | Client holds a session ID while the server holds the credential | The external handle must also have sufficient randomness and be protected |

**Hash does not mean encryption.** If a BFF stores a `SHA-256(access_token)` value instead of the original token, the BFF cannot recover the bearer token to call the Orders API. Conversely, if the AS only needs to match a token received from introspection against its record, storing the raw bearer token itself is usually unnecessary.

A token leaked from logs or the client can still be used even if the AS protects its database with HMAC. Token security must be applied **across the entire lifecycle**, not only at the storage layer.

## 5. Designing the Token State Store at the Authorization Server

A logical record may include:

| Field | Example | Meaning |
| --- | --- | --- |
| `token_id` | `tok-internal-913` | Internal ID, not the access token |
| `lookup_key` | HMAC-SHA256(raw token) | Token lookup key during introspection |
| `client_id` | `storefront-web` | OAuth client that requested the token |
| `subject_id` | `customer-42` or null | Subject if present |
| `grant_id` | `grant-610` | Grant that may be revoked or lose permissions |
| `audiences` | Orders API | RS authorized to receive the token |
| `scopes` | `orders:read` | Approved permissions |
| `issued_at` | Unix seconds | Time of issuance |
| `not_before` | Unix seconds/null | Start boundary if applicable |
| `expires_at` | Unix seconds | Expiration time |
| `revoked_at` | Timestamp/null | Early revocation |
| `version` | 1, 2, … | Supports concurrency and invalidation |
| `lookup_key_version` | `v1` | Identifies lookup key policy |

An illustrative PostgreSQL schema:

```sql
CREATE TABLE opaque_access_tokens (
  token_id           UUID PRIMARY KEY,
  lookup_key         BYTEA NOT NULL UNIQUE,
  lookup_key_version SMALLINT NOT NULL,
  client_id          TEXT NOT NULL,
  grant_id           UUID NULL,
  subject_id         TEXT NULL,
  audiences          TEXT[] NOT NULL,
  scopes             TEXT[] NOT NULL,
  issued_at          TIMESTAMPTZ NOT NULL,
  not_before_at      TIMESTAMPTZ NULL,
  expires_at         TIMESTAMPTZ NOT NULL,
  revoked_at         TIMESTAMPTZ NULL,
  version            BIGINT NOT NULL DEFAULT 1,
  CHECK (expires_at > issued_at),
  CHECK (not_before_at IS NULL OR not_before_at < expires_at)
);

CREATE INDEX opaque_tokens_expiry
  ON opaque_access_tokens (expires_at);

CREATE INDEX opaque_tokens_grant
  ON opaque_access_tokens (grant_id);
```

This is a **data model for learning**, not an RFC-standardized schema. In production, you must handle tenant scoping, PII protection, foreign-key/grant constraints, retention, data partitioning, migrations, workload-appropriate indexes, and data types for extended policies. `TEXT[]` is an illustrative PostgreSQL choice; some systems store scopes/audiences in normalized tables.

**Do not store an `ACTIVE` enum and skip time checks.** A token expires as soon as `now >= expires_at` without waiting for a job to update an enum. Validity status is usually a **computed result** from stored data and time/policy.

## 6. Creating Lookup Keys with HMAC Instead of Storing Raw Bearer Tokens

With high-entropy opaque reference tokens, the AS can use HMAC for lookup:

```text
raw_token = base64url(CSPRNG(32 bytes))
lookup_key = HMAC-SHA256(key_for_token_lookup, domain || raw_token)

store[lookup_key] -> metadata, expiry, revoked, grant
```

Node.js example:

```javascript
import { createHmac, randomBytes } from "node:crypto";

const LOOKUP_CONTEXT = "oauth2-access-token:";

function generateTokenAndLookupKey(lookupSecret) {
  const rawToken = randomBytes(32).toString("base64url");
  const lookupKey = createHmac("sha256", lookupSecret)
    .update(LOOKUP_CONTEXT, "utf8")
    .update(rawToken, "utf8")
    .digest(); // 32 byte; lưu BINARY/BYTEA.

  return { rawToken, lookupKey };
}
```

`LOOKUP_CONTEXT` is an example of **domain separation** to avoid sharing the same HMAC computation for different credential types. The HMAC key must be protected by an appropriate secret manager/KMS, not stored alongside the token table or repository.

**Hashing/HMAC does not make a token stronger if the initial token is predictable.** If the AS issues a token from a timestamp and user ID, neither hashing nor HMAC makes the value presented by the client harder to guess. The token source must be random from a CSPRNG from the start.

It is also possible to store an unkeyed cryptographic hash of a **high-entropy randomly generated token** for lookup; HMAC adds a layer of protection where only parties with the key can compute the identifier. This choice must consider the threat model, performance, and key lifecycle.

### Lookup Keys Differ from Encryption Keys

- **HMAC lookup key:** cannot decrypt back to the bearer token; the AS only recomputes it from the token presented by the client.
- **Encryption key:** decrypts ciphertext into a bearer token when a backend needs to **re-send** the token.

Do not set a single shared key for every purpose just because both relate to tokens. Key separation and separate rotation policies are required.

## 7. Token Issuance Must Record State Before Returning the Credential

A token string that is issued when the AS **has not yet saved its state** will prevent the RS from verifying it. Therefore, the safe sequence is:

1. Authenticate the client/grant and verify allowed scopes and audiences.
2. Compute lifetime, `nbf`, sender binding, and policy.
3. Generate the raw opaque token using a CSPRNG.
4. Create the lookup key, prepare the record, and write it using a transaction/unique constraint.
5. Only **after a successful commit**, return the access token to the client.
6. On a storage failure, do not return a token lacking reliable state; on a lookup key collision, generate a **new** token and perform bounded retries.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant DB as Token Store

    C->>AS: POST /token với grant hợp lệ
    AS->>AS: Xác thực + phê duyệt scope/audience
    AS->>AS: CSPRNG -> token, HMAC -> lookup
    AS->>DB: Atomic INSERT với unique constraint
    alt Commit thành công
      DB-->>AS: Commit OK
      AS-->>C: access_token, token_type, expires_in
    else DB lỗi
      DB-->>AS: Ghi không thành công
      AS-->>C: OAuth error phù hợp, không trả bearer token
    end
```

Pseudocode example:

```javascript
async function issueOpaqueToken(validatedGrant, store, lookupSecret) {
  // validatedGrant đã được AS xác thực và phê duyệt.
  const issuedAt = Math.floor(Date.now() / 1000);
  const ttlSeconds = 900;

  for (let attempt = 0; attempt < 3; attempt++) {
    const { rawToken, lookupKey } =
      generateTokenAndLookupKey(lookupSecret);

    try {
      // insertUnique là API giả định; bắt buộc có unique index atomic.
      await store.insertUnique({
        lookupKey,
        clientId: validatedGrant.clientId,
        grantId: validatedGrant.id,
        subjectId: validatedGrant.subjectId ?? null,
        scopes: validatedGrant.scopes,
        audiences: validatedGrant.audiences,
        issuedAt,
        notBefore: validatedGrant.notBefore ?? null,
        expiresAt: issuedAt + ttlSeconds,
        revokedAt: null
      });

      // Không console.log(rawToken).
      return {
        access_token: rawToken,
        token_type: "Bearer",
        expires_in: ttlSeconds,
        scope: validatedGrant.scopes.join(" ")
      };
    } catch (err) {
      // Retry chỉ khi gặp UNIQUE conflict thật; các lỗi khác phải fail.
      if (!isUniqueConflict(err)) throw err;
    }
  }

  throw new Error("Unable to allocate unique access token");
}
```

`isUniqueConflict` is an illustrative API. Handling OAuth grants, single-use authorization codes, refresh rotation, and transaction consistency still requires dedicated design. A single token insert transaction cannot be claimed sufficient to resolve every race condition at the token endpoint.

### Lost Response After Commit

The AS may commit a token, yet the client does not receive the response due to a network drop. When the client retries, grant semantics must be respected: **do not reuse a consumed authorization code** just to regenerate the same access token. Orphaned data will expire/be cleaned up according to retention. If idempotency is needed, design it at the appropriate protocol layer rather than relaxing code usage rules.

## 8. Introspection Reads Only Necessary Metadata

The Resource Server sends the token to the AS via a trusted endpoint:

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<opaque-access-token>&token_type_hint=access_token
```

The AS authenticates the **RS credential**, checks permission to query the token, computes the lookup key, and reads the state. A response when the token is active might be:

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

When the token is inactive, the AS typically returns:

```json
{"active": false}
```

According to [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html), the `active` field is required in the response, while `scope`, `aud`, `exp`, `client_id`, and other metadata are optional per the standard; if the RS needs them, both sides must agree on a **stricter contract**.

**An HTTP 200 from introspection does not mean the token is valid.** You must read `active`. If the AS cannot read the token store due to a timeout/database error, that is a **verification error**, not a reason to allow the token or fabricate `active: true`.

### AS-Side Lookup Pseudocode

```javascript
async function introspectAtAS(rawToken, rsIdentity, deps) {
  // rsIdentity đã được xác thực; caller chỉ được xem token phù hợp.
  const lookup = deps.hmacLookup(rawToken);
  const token = await deps.tokenStore.findByLookupKey(lookup);

  if (!token) return { active: false };

  const now = Math.floor(Date.now() / 1000);
  if (
    token.revokedAt != null ||
    now >= token.expiresAt ||
    (token.notBefore != null && now < token.notBefore)
  ) return { active: false };

  const grant = await deps.grantStore.findById(token.grantId);
  if (!grant || grant.revokedAt != null) return { active: false };

  if (!deps.mayInspect(rsIdentity, token)) return { active: false };

  return {
    active: true,
    client_id: token.clientId,
    sub: token.subjectId ?? undefined,
    scope: token.scopes.join(" "),
    aud: token.audiences,
    iss: deps.issuer,
    exp: token.expiresAt,
    nbf: token.notBefore ?? undefined
  };
}
```

This is only pseudocode. `hmacLookup` must be compatible with the version/key rotation mechanism, and real introspection must check token type, client/grant, AS policies, TLS, inputs, and which metadata may be disclosed to each RS. Do not treat a `grantStore` or `tokenStore` connection failure the same as “not found”: **do not catch backend errors and return active=true**.

## 9. Server-Side Token Revocation

Revocation can change state **without changing the token string**. For example, the AS records `revoked_at`:

```sql
UPDATE opaque_access_tokens
SET revoked_at = NOW(),
    version = version + 1
WHERE token_id = :authorized_token_id
  AND revoked_at IS NULL;
```

This statement is illustrative **after the caller has been authenticated/authorized**. If 0 rows are updated, do not publicly respond in a way that leaks whether the token exists. According to [RFC 7009](https://www.rfc-editor.org/rfc/rfc7009.html), the revocation endpoint has semantics that help limit token probing, and revocation scope must follow token type/AS policy.

**Revocation must be idempotent:** revoking a token twice must not make it active again. If a token is revoked before `nbf`, reaching the activation time later must not restore it either.

### Token State and Grant State

A token may have `revoked_at = null` yet still be inactive because the **grant was revoked**, the **client was disabled**, the **session/subject policy changed**, or it has expired. The AS must check dependencies required by policy, not just read a single revoked column.

```text
Token active theo policy AS:
  exists
  AND token.revoked_at IS NULL
  AND grant/client đủ điều kiện
  AND (nbf vắng mặt OR now >= nbf)
  AND now < exp
  AND điều kiện AS bổ sung đạt
```

The RS must still verify audience, scope, time, and business permissions (owner/tenant/ACL). `active: true` does not mean “every request is permitted”.

## 10. Cleaning Up Expired Tokens: Retention and Tombstones

An access token past `exp` must no longer be used; the AS does not necessarily need to run a job that sets `status=EXPIRED` at that exact boundary. Validity can be evaluated using timestamps.

There are two separate decisions:

- **When the token stops being valid:** immediately when `now >= exp` or earlier due to revocation/policy.
- **When data is deleted from storage:** according to retention, audit, and legal/operational requirements.

If the record is deleted right at `exp`, a subsequent introspection request will simply see “not found” and still return `active: false`. A **tombstone** or audit record may be kept for a period to support investigation, without needing to keep the raw bearer secret. Tombstones should use an internal ID and minimal data.

A data cleanup policy must:

1. Never resurrect old tokens when rebuilding indexes/caches.
2. Never allow an old lookup key to be reused to attach metadata of a new token.
3. Separate token data retention from audit/log retention.
4. Protect backups and replicas of expired data.
5. Ensure data cleanup does not lose critical revocation events before the audit window ends.

**A database TTL is not an authorization mechanism that replaces checking `exp`**. A delayed cleanup job does not mean the token is still accepted.

## 11. Backend Clients Must Store Retrievable Tokens

The AS needs to verify tokens, whereas a backend OAuth client needs to **present the token value itself** to the RS:

```http
GET /orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer <opaque-access-token>
```

If the backend only stores `HMAC(access_token)`, it cannot reconstruct the access token from the HMAC to send requests. Therefore, two common storage forms exist:

**A. Keep in memory only** when tokens are short-lived and can be re-requested with client credentials:

```text
Process memory:
  access_token = <secret>
  expires_at = ...
  audience = Orders API

Database:
  có thể không cần lưu bearer token
```

**B. Persistently store ciphertext** when sessions must persist or tokens must survive restarts, such as refresh tokens in a BFF:

```text
Database:
  session_id_hash
  encrypted_access_token
  encrypted_refresh_token
  encryption_key_version
  access_expires_at
  token_version
  user_or_grant_binding
```

The goal is **authenticated encryption** (e.g., AES-GCM) with keys managed outside the database and ciphertext bound to the right tenant/session. Do not simply Base64-encode a token and call it encryption.

### Why Is Storing Refresh Tokens Even More Sensitive?

Refresh tokens typically have a longer lifetime than access tokens and can be used to obtain new access tokens. If stolen, the impact can last longer than an access token that is about to expire. Therefore:

- Only issue refresh tokens if the flow and policy genuinely need them.
- Encrypt them when the client must recover the original value.
- Restrict read access by session/user/client; do not share across tenants.
- Enforce rotation lifecycles and reuse detection according to policy.
- Revoke on logout, lost device, or incidents requiring grant invalidation.

**Do not store raw refresh tokens in a database just because “this is the backend”.** Backends can be compromised, and backups can be copied.

## 12. BFF Keeps Tokens on the Server and Issues a Session Cookie to the Browser

A **Backend for Frontend (BFF)** can keep access/refresh tokens on the server while the browser only holds a session cookie (or an architecture-specific session credential).

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant F as BFF Backend
    participant Store as Session / Token Store
    participant AS as Authorization Server
    participant RS as Orders API

    B->>F: Đăng nhập qua luồng OAuth đã bảo vệ
    F->>AS: Authorization code exchange + client auth
    AS-->>F: Access/refresh token
    F->>Store: Lưu token theo session, bảo vệ mã hóa
    F-->>B: Set-Cookie: session (HttpOnly, Secure, SameSite)
    B->>F: GET /my/orders + session cookie
    F->>Store: Lấy token session hợp lệ
    F->>RS: GET /orders + Bearer opaque access token
    RS-->>F: Dữ liệu theo quyền
    F-->>B: Response đã được kiểm soát
```

A BFF helps reduce the appearance of access tokens in browser JavaScript. However, a session cookie is still a credential that can be abused if weakly protected.

Important controls:

- `HttpOnly` prevents JavaScript from reading the cookie directly, though it does not eliminate all XSS impacts.
- `Secure` sends the cookie only over HTTPS.
- `SameSite` helps reduce some CSRF risks; sensitive actions still need an appropriate CSRF policy.
- Session IDs must have sufficient entropy, be rotated on login/privilege change per policy, and never appear in URLs.
- Session mappings must bind the correct subject/tenant/client and lifetime.
- Logout deletes the BFF-side session; if invalidating tokens/grants at the AS is required, **revocation must be performed separately**.
- Do not return raw tokens from the BFF to the browser in JSON/API debugging responses.

### Session IDs and Tokens Should Not Be the Same

The BFF's `sid` cookie should be **a separate random secret** used only at the BFF, not reusing the access token itself as the cookie. This separates trust boundaries, supports session rotation, and prevents ordinary web requests from carrying bearer tokens to unnecessary components.

## 13. Encrypting Retrievable Tokens: Minimum Requirements

If tokens must be stored on the backend, the system can use **envelope encryption**:

1. Generate or obtain a **Data Encryption Key (DEK)** for an appropriate data scope.
2. Use a supported AEAD algorithm (e.g., AES-256-GCM) to encrypt the token.
3. Protect the DEK using a Key Encryption Key (KEK) in a KMS/HSM or equivalent mechanism.
4. Store ciphertext, nonce/IV, authentication tag, key version, and wrapped DEK if the design uses envelope encryption.
5. Decrypt only inside an authenticated and authorized workload, right before the token needs to be presented.

```text
Database record:
  session_ref
  ciphertext
  nonce
  auth_tag
  wrapped_data_key
  key_version
  expires_at

Key management:
  KMS / HSM / key service
  KHÔNG lưu plaintext KEK cùng database
```

**Use AEAD and authenticate the ciphertext.** Do not use homemade XOR, AES-ECB, or unauthenticated encryption that allows attackers to tamper with ciphertext undetected.

**AES-GCM nonces must be unique under the same key** per algorithm requirements. Do not arbitrarily use timestamps or session IDs as nonces. Use tested security libraries and APIs with clear nonce-generation rules.

### Associated Data (AAD)

To prevent ciphertext swapping across records/tenants, metadata can be bound such as:

```text
AAD = "oauth-token:v1" + tenant_id + session_internal_id + token_type
```

AAD is authenticated but not necessarily encrypted. During decryption, the **exact same AAD** must be used; if ciphertext from tenant A is copied to tenant B, AEAD verification will fail. The AAD encoding format must be unambiguous (e.g., length-prefixed fields or canonical structure), not arbitrary string concatenation.

Encryption at rest **does not** provide full protection if a process permitted to decrypt is compromised. An attacker can call the same KMS or read tokens after the process decrypts them. Therefore, least privilege, workload isolation, egress policies, and key access monitoring are required.

## 14. Node.js Example for Storing Encrypted Tokens on the Backend

This is a technical example of **encryption/decryption operations**, not a complete key management system. In production, `key` must be securely supplied by a KMS/secret manager, tied to a key version; never hardcode or log keys.

```javascript
import { randomBytes, createCipheriv, createDecipheriv } from "node:crypto";

// key: 32 byte từ key management tin cậy, KHÔNG lưu cùng ciphertext.
// aad: Buffer encoding canonical của tenant/session/token type.
function encryptToken(rawToken, key, aad) {
  const nonce = randomBytes(12); // Nonce 96 bit, unique dưới mỗi key.
  const cipher = createCipheriv("aes-256-gcm", key, nonce);
  cipher.setAAD(aad);

  const ciphertext = Buffer.concat([
    cipher.update(rawToken, "utf8"),
    cipher.final()
  ]);

  return {
    ciphertext: ciphertext.toString("base64"),
    nonce: nonce.toString("base64"),
    tag: cipher.getAuthTag().toString("base64")
  };
}

function decryptToken(record, key, aad) {
  const nonce = Buffer.from(record.nonce, "base64");
  const decipher = createDecipheriv("aes-256-gcm", key, nonce);
  decipher.setAAD(aad);
  decipher.setAuthTag(Buffer.from(record.tag, "base64"));

  const plaintext = Buffer.concat([
    decipher.update(Buffer.from(record.ciphertext, "base64")),
    decipher.final()
  ]);

  return plaintext.toString("utf8");
}
```

**Security notes on the example:**

- This is a **primitive demonstration**, omitting key-length validation, record formatting, canonical AAD, key-version handling, quotas, backups, per-record DEKs, or invocation limits per key.
- The snippet returns the token as a string; the runtime may create copies in memory without guaranteeing complete erasure. If stronger protection is needed, consider designs that limit plaintext lifetime and perform key operations in hardware.
- Do not use a single system-wide encryption key indefinitely; an appropriate key hierarchy and rotation are needed.
- If `decipher.final()` fails, **do not** return an unauthenticated fallback token or ignore the authentication tag.
- Decrypt only after verifying session/tenant/credential read conditions.

## 15. Refresh Token Rotation and Contention Across Backend Replicas

If a BFF uses refresh token rotation, each refresh usually receives a **new refresh token** and the old token can no longer be used per policy. If two replicas both read the old refresh token and send it concurrently:

```text
Replica A đọc refresh_token R1.
Replica B đọc refresh_token R1.

A gọi /token với R1 -> thành công, nhận R2.
B gọi /token với R1 -> có thể bị từ chối hoặc kích hoạt reuse detection.
```

This can cause the session to be revoked or force the user to log in again. Proper synchronization is needed:

- Per-session/grant lock or compare-and-swap with the token record version.
- When one replica succeeds in refreshing, update ciphertext and version **atomically**.
- Subsequent replicas read the new record instead of retrying with the old refresh token.
- Define how to handle an AS timeout after consuming a refresh token when the response is lost.
- Do not disable reuse detection or replay old tokens just to “fix” a race.

A CAS pattern in storage:

```sql
UPDATE client_token_sessions
SET encrypted_access_token = :new_access_cipher,
    encrypted_refresh_token = :new_refresh_cipher,
    access_expires_at = :new_expiry,
    version = version + 1
WHERE session_id = :session_id
  AND version = :previous_version;
```

**CAS is only part of the solution.** If two replicas have already concurrently sent the old refresh token **before** CAS executes, updating the version in the DB does not stop the second request from reaching the AS. You must **coordinate before sending** the refresh request (lock, lease, or distributed single-flight), then update state in a controlled manner.

If the system only uses `client_credentials` and does not issue refresh tokens, this refresh token rotation logic **does not apply**; the backend can request a new access token with valid credentials.

## 16. Choosing a Database, Key-Value Store, or Cache?

There is no mandatory storage technology for opaque tokens; the choice depends on traffic, SLA, revocation policy, data model, and cost.

| Technology/Role | Best fit for | Risks to manage |
| --- | --- | --- |
| **Relational DB** | Token–grant–client relationships, transactions, audit, atomic revocation | Query bottlenecks, indexing, sharding/replica lag |
| **Key-value store** | Lookup by HMAC key, TTL, high throughput | Consistency, atomic multi-key updates, persistence, eviction |
| **In-memory distributed cache** | Reducing introspection latency | Stale state windows; cache miss/stale; should not be the sole source of truth without proper design |
| **Encrypted client token DB** | BFF/server needing to recover access/refresh tokens | Managing encryption keys, AAD, sessions, rotation |
| **In-process memory cache** | Short-lived access tokens on a backend | Data loss on restart, synchronizing refreshes across replicas |
| **External secret manager** | Client secrets and encryption keys | Availability, RBAC, bootstrap/lease, rotation |

### When Using Redis or a KV Store with TTL

TTL can delete token records near `exp`, but does not replace `active` evaluation logic. If a record is lost due to eviction before expiry, the token usually becomes **not found/inactive** at the AS; the system must decide whether this is acceptable or an availability incident.

Do not configure a cache as the source of truth and allow data to “resurrect” upon cluster failover or restoring an old snapshot. If strong revocation is needed, state reads must be sufficiently fresh with committed consistency.

### With Multi-Tenant Data

If storing sessions/tokens for multiple tenants on shared infrastructure, **tenant isolation** must be checked before reading/decrypting. HMAC lookup or a random ID does not replace tenant authorization. Ensure tenant A cannot guess session IDs or use tenant B's ciphertext via a query missing a predicate.

## 17. RS Introspection Caching Is Not Infinite Permission Storage

An RS can call the AS on every request, or cache introspection results for a short period. A standard RFC 7662 response may provide:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "customer-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "nbf": 1893492000,
  "exp": 1893492900
}
```

A caching strategy:

```text
cache_key = HMAC(cache_key_secret, issuer || RS || raw_token)
cache_value = verified_introspection_metadata
ttl = max(0, min(configured_ttl, exp - now - safety_margin))
```

This is a design expression; concatenating issuer/RS/token must be unambiguous and the cache key secret must be protected. When `exp` is absent despite policy requiring it, the RS must not guess an expiration; it may reject or apply another defined contract.

**On every request, even on a cache hit, still check**:

- `active` and whether the cache state is still valid;
- issuer and audience **of this RS itself**;
- `exp`, `nbf`, and sender binding if present;
- scope for the endpoint;
- owner, tenant, ACL permissions, and resource state.

Do not cache a single global `authorized=true` flag for all endpoints/resources. A token with `orders:read` and the right audience is not necessarily allowed to read another customer's order.

### Delayed Revocation Window

```text
10:00:00  RS introspect T -> active=true, cache 20 giây.
10:00:05  AS commit revoked_at cho T.
10:00:10  RS còn dùng cache active=true.
10:00:20  RS cache hết TTL, introspect -> active=false.
```

If the product requires revocation within 5 seconds, a 20-second cache **without reliable invalidation** does not meet the requirement. TTL, replication lag, and revocation commit timing must be measured in practice.

If the AS returns `active: false` for a pending token before `nbf`, an **overly long negative cache** can also cause the RS to keep rejecting after the token becomes active. A separate policy for caching inactive results is needed.

## 18. Multi-Region: Stored State and Observed State Differ

When the AS has multiple replicas, multi-region replicated databases, and RSs have separate caches, this can arise:

```mermaid
flowchart TB
    ASW[AS Writer / Primary] --> DB[(Token State Primary)]
    DB -->|Replication| RDB[(Read Replica)]
    DB -->|Invalidation event| E[Event Bus]
    RDB --> ASR[AS Introspection Replica]
    ASR --> C1[RS Cache Region A]
    ASR --> C2[RS Cache Region B]
    E -.->|Có thể đến trễ| C1
    E -.->|Có thể đến trễ| C2
```

Types of lag:

1. **DB replication lag:** revocation committed on primary, but replica still holds stale data.
2. **AS cache lag:** AS cached active state and has not been invalidated yet.
3. **RS cache lag:** RS holds an active introspection response from before revocation.
4. **In-flight request:** request already passed authorization before the AS committed revocation.

Therefore, it is necessary to define:

- What is the source of truth for token/grant state?
- Does the introspection path require a strong read after revocation?
- What is the maximum target revocation time?
- Does the invalidation mechanism have retry/ack/reconciliation?
- If the event bus drops events, does a finite TTL guarantee stopping stale state?
- If a replica loses connectivity, does the RS fail closed or have an unexpired cache permitted for use?

One cannot promise “instant opaque token revocation on every server” solely because the AS stores centralized state. **Consistency and caching design determine actual observation time.**

## 19. Fail Closed When Storage or the AS Fails

Common failures:

| Incident | What the component actually knows | Proper course of action |
| --- | --- | --- |
| AS fails to write token record on issuance | Token does not yet have reliable state | Do not return an uncommitted secret |
| AS cannot read token store | Cannot verify whether token is active | Do not return `active: true` based on guesswork |
| AS cannot read required grant state | Missing validity evidence | Fail closed or report appropriate infrastructure error |
| RS introspection receives valid `{"active":false}` | AS verified token is inactive | RS rejects, typically `401 invalid_token` |
| RS introspection HTTP `401` due to bad RS credential | RS–AS credential is wrong | Integration error, do not blame the client token |
| RS introspection timeout, no valid cache | Unknown whether token is active | RS fails closed, typically `503` or appropriate infrastructure code |
| BFF cannot decrypt access token | No usable credential available | Do not send ciphertext or malformed token to RS |
| BFF cannot retrieve valid refresh token | Cannot renew session | Handle session/login per policy, do not fabricate tokens |
| Cache past `exp` | Expired evidence | Do not use |
| Secret store/KMS unavailable | Cannot decrypt needed token | Bounded retries, use valid copy only if policy permits; do not drop encryption |

**Fail closed** does not mean every error must turn into HTTP `401`. You must distinguish a token **verified to be inactive** from a situation with **no fresh evidence due to an infrastructure failure**. A `503` status may be appropriate to signal a temporary error to the client, avoiding forcing users to refresh/re-login when the actual fault is at the AS or DB.

Do not switch to “accepting properly formatted tokens” when the AS fails. A 43-character Base64URL string or `at_` prefix does not prove a token exists or carries permissions.

## 20. Protecting Storage Systems and Operational Data

Server-side token storage is not automatically secure if governance lacks controls. Defense in depth across multiple layers is needed:

| Layer | Risk | Control |
| --- | --- | --- |
| **Database** | Exposure of token metadata tables or ciphertext | RBAC, encryption, network isolation, patching |
| **Key management** | Unauthorized access to KMS/DEK/HMAC keys | Workload identity, least-privilege roles, audit, rotation |
| **Service process** | Memory dump, remote code execution | Workload isolation, reduced privileges, restricted dumps/logs |
| **App logs/traces** | Bearer token in headers or POST body | Redaction before writing, limited retention |
| **Backup/replica** | Plaintext copies or old snapshots | Encrypt, restrict access, verify retention/restore |
| **Admin console** | Operators reading all users' tokens | Never display raw tokens, audit privileges |
| **CI/CD** | Secrets or tokens in build caches/logs | Runtime secret injection, scanning, block commits |
| **Cross-tenant API** | Session queries missing tenant predicate | Tenant isolation + authz at API/DB |
| **Cache** | Token/subject data read from another tenant | Authorization, key namespaces, encryption where appropriate |

Do not log raw `Authorization` headers or `token=<opaque-token>` bodies when handling introspection, and do not put raw tokens in metric labels because that both leaks secrets and causes massive cardinality.

Safe audit example:

```json
{
  "event": "opaque_token_revoked",
  "request_id": "req-48af",
  "token_ref": "internal-token-913",
  "grant_ref": "internal-grant-610",
  "reason_code": "user_logout",
  "state_version": 3,
  "occurred_at": "2030-01-01T10:12:05Z"
}
```

`token_ref` here is an **internal ID that cannot be used as a bearer token**. Avoid logging the lookup key unless needed; although not the raw token, it is still a sensitive identifier that can be used to correlate activity.

## 21. HMAC Lookup Key Rotation: An Important Trap

If the AS **only stores HMAC(raw_token)**, it **no longer has the raw token to recompute the HMAC with a new key**. Therefore, it **cannot simply change the lookup key and rehash all old records** from existing data.

Suppose:

```text
Token đã cấp: T
DB lưu: HMAC(K1, T)
AS thay khóa sang K2

Không có raw T:
  không thể tính HMAC(K2, T) từ HMAC(K1, T)
```

Design options:

1. **Versioned keyring:** AS keeps K1 to look up unexpired tokens, uses K2 for new tokens; once all tokens using K1 expire and no longer need lookup, retire K1 per policy.
2. **Compute multiple lookup keys when a client presents a token:** AS can try a bounded set of still-allowed key versions; select the matching record and apply policy. Avoid unbounded linear cost in the number of versions.
3. **Force revocation and re-issuance:** on a severe incident with K1, do not keep the old key to continue serving tokens; revoke affected tokens and require new issuance.

A **public version prefix** in AS-designed tokens can be used to pick the key faster, though the prefix contributes no entropy and does not replace token verification. Any format change must have a compatibility plan.

For **decryptable encryption** at the BFF, the KEK/DEK lifecycle differs: ciphertext can be **rewrapped** when retaining the DEK and KMS permissions, or decrypted/re-encrypted in a controlled manner. Do not equate encryption key rotation with HMAC lookup key rotation.

## 22. Common Design Mistakes

### 22.1. AS Stores Raw Bearer Tokens and Grants Broad Database Read Access

If the DB is copied, an attacker immediately obtains unexpired bearer tokens. Use lookup hashes/HMACs with high-entropy tokens, restrict permissions, and protect backups. Database encryption alone cannot help if an account has permission to read plaintext tables.

### 22.2. BFF Stores Only a Hash of the Access Token

Hashes cannot be reversed. The BFF needs to present the exact bearer token to call the RS. Store decryptable ciphertext or keep the token in protected memory, depending on whether it must survive restarts.

### 22.3. Using Base64 to “Encrypt” Refresh Tokens

Base64 is not encryption; anyone with the string can decode it. Tokens requiring persistent storage on the backend must use authenticated encryption and independent key management.

### 22.4. Using the Client Secret as the Token Encryption Key

Client secrets and encryption keys are credentials with different lifecycles/authorizations. Sharing keys increases blast radius and complicates rotation. Use proper key management and key separation.

### 22.5. Treating Redis TTL as the Sole Expiry

Cleanup can lag or records can remain in cache. RS/AS must check `exp` during verification rather than relying on whether a key has vanished.

### 22.6. Caching Introspection Indefinitely Because the AS Sometimes Drops Connectivity

This allows revoked tokens to keep being accepted. TTLs must be finite and aligned with revocation time targets.

### 22.7. Refresh Token Rotation Using CAS Only After Calling the AS

Two replicas can still concurrently use the old refresh token, triggering reuse detection. Coordination must happen **before sending** the refresh request.

### 22.8. Putting the Access Token Directly in a Browser Cookie

A BFF should use a separate session cookie instead of sending raw bearer tokens to the browser, unless a specific security model has been designed and evaluated. Tokens must go to the right audience; cookies/sessions must defend against CSRF and session management flaws.

### 22.9. Failing to Check Tenant Before Decrypting Token Records

The same database may contain valid ciphertext belonging to another tenant. Authorization on session/tenant must be checked **before** calling KMS to retrieve plaintext.

### 22.10. Treating `active: true` from the AS as Sufficient for Every Request

Introspection only provides token state/metadata; the RS must still check issuer, audience, scope, time, binding, and object-level permissions.

## 23. Complete Architecture Example: Orders API and Checkout BFF

Suppose an e-commerce platform has:

```text
Issuer:                https://auth.example.com
BFF:                   https://shop.example.com
Orders Resource Server: https://api.example.com/orders
Audience:              https://api.example.com/orders
Scope:                 orders:read
Access token TTL:      15 phút
Refresh token:         Có, theo grant và policy
```

### Phase A – Login and Session Storage

1. The browser performs a protected OAuth flow; the BFF exchanges the authorization code under a valid grant.
2. The AS issues a random opaque access token; the AS token store saves only the lookup key and metadata.
3. The BFF keeps raw access/refresh tokens **encrypted or in memory as needed**, bound to a separate session.
4. The browser receives only a secure session cookie; it does not receive raw access tokens.

### Phase B – Calling Orders

1. The browser sends the session cookie to the BFF.
2. The BFF verifies session, tenant, and expiry; retrieves the recoverable token.
3. The BFF presents the Bearer token to the Orders API over HTTPS.
4. The Orders RS introspects the token using **the RS's own credential** and receives status.
5. The Orders RS checks audience/scope/expiry, then checks order ownership.
6. If all pass, the RS returns data; the BFF returns an appropriate response to the browser.

### Phase C – Token Expiration

The BFF uses a valid refresh token to request a new access token, updates the encrypted record **atomically**, coordinates refreshes across replicas, and never reuses a consumed refresh token. If there is no refresh token, the client needs a new grant per policy.

### Phase D – Logout or Revocation

The BFF deletes/invalidates the internal session; simultaneously it calls the revocation endpoint per policy so the AS invalidates related tokens/grants. The RS will stop accepting the token once it observes the new state, potentially delayed by caching.

### Phase E – AS or Token Store Failure

If the AS cannot verify fresh token state and the Orders RS lacks a valid cached entry per policy, requests must **fail closed**. If the BFF cannot decrypt the session token, it must not send other data or bypass authentication.

| Location | Example stored data | Strictly avoid |
| --- | --- | --- |
| **AS token store** | `HMAC(T) → aud, scope, exp, revoked, grant` | Plaintext DB containing T unless required |
| **BFF token store** | `session_ref → ciphertext(T), ciphertext(refresh), version` | Storing tokens in JavaScript bundles/browser logs |
| **Browser** | `session cookie` | Client secret/raw BFF refresh token |
| **RS cache** | `HMAC(T) → verified introspection + TTL` | Infinite permission caching or skipping audience |
| **Audit** | `token_ref`, `request_id`, `event_code` | Raw tokens, client secrets, session cookies |

## 24. Server-Side Token Storage Test Matrix

| Test case | Expected result |
| --- | --- |
| AS issues token, DB commit succeeds | New token is introspectable after commit |
| AS DB insert fails | No raw token without persisted state is returned |
| HMAC lookup key collides on unique index | Record not overwritten; generate another token or fail safely |
| AS DB accessed without authorization | No raw bearer tokens directly in table |
| Introspection of existing/active token | AS returns permitted metadata |
| Non-existent/expired/revoked token | AS returns `active: false` for valid request |
| AS cannot read grant store | Do not return `active: true` by assumption |
| BFF stores access token via one-way hash | Test shows token cannot be presented; design must use recoverable storage |
| BFF encrypt/decrypt with valid session and AAD | Recovers token accurately when permitted |
| Tampered ciphertext or swapped tenant | AEAD decryption fails |
| Wrong or disabled KMS key | No plaintext/fallback token returned |
| Browser inspects BFF responses | No raw access/refresh tokens exposed |
| Cookie missing Secure/HttpOnly/SameSite | Detected by security tests/policies |
| Two BFF replicas refresh concurrently | Only one refreshes with old token; the other gets the new state |
| Refresh rotation response lost | Handles session safely, no blind retry causing reuse |
| AS revokes token while RS holds cache | Measure revocation delay, verify TTL/invalidation |
| RS cache TTL expires or token passes exp | Must not continue granting access |
| RS sees audience for another API | Reject |
| Token has scope but user is wrong tenant | Reject at business authorization layer |
| HMAC key rotation with unexpired old tokens | Lookup via keyring/version or intentional revocation |
| Encrypted token key rotation | Decrypt/rewrap with right version, audit access |
| System restores old backup | Revoked tokens not resurrected per recovery model |
| AS/Redis timeout | Fail closed, with alerts and bounded retries |
| Logs/tracing/metrics run on real requests | Contain no raw bearer tokens or credentials |
| Deleting expired tokens | Introspection remains inactive; audit retention correct |

In particular, test **reading back from real storage**, **process restarts**, **key version transitions**, and **race conditions**. Unit tests running only hash/encrypt functions do not prove the entire storage–issuance–introspection–revocation flow.

## 25. Production Implementation Checklist

### Separation of Responsibilities

- [ ] Clearly distinguish that the AS stores **reference/state** while backend clients store **usable bearer tokens** when needed.
- [ ] Do not use a single hashing mechanism for every token type regardless of recovery needs.
- [ ] Do not use client secrets as access tokens or encryption keys.
- [ ] Browsers in a BFF model receive only an appropriate session credential, not raw backend tokens.

### Authorization Server

- [ ] Generate opaque tokens using a CSPRNG with sufficient entropy.
- [ ] Store lookup hashes/HMACs instead of raw tokens when raw values are not needed.
- [ ] Protect HMAC keys, manage key versions and rotation.
- [ ] Write token state atomically before returning the token.
- [ ] Check `nbf`, `exp`, revocation, and grant/client policy every time verification is needed.
- [ ] Introspection authenticates callers, returns minimal metadata, and does not leak inactive details.
- [ ] Have transaction/concurrency policies for token issuance and revocation.

### OAuth Backend/BFF

- [ ] Store tokens only with a clear usage purpose; use memory when appropriate.
- [ ] Persistently stored tokens are encrypted with AEAD, keys protected by KMS/secret manager.
- [ ] Bind data to session/tenant/token type, disallowing cross-reads.
- [ ] Session cookies have HttpOnly, Secure, SameSite, and an appropriate CSRF policy.
- [ ] Refresh rotation is coordinated before requests reach the AS, updating state atomically.
- [ ] Logout, token revocation, and session deletion are defined separately and not confused.

### Resource Server, Cache, and Operations

- [ ] Introspection cache has a TTL not exceeding `exp` and the revocation SLA.
- [ ] Distinguish `active: false` from HTTP errors/timeouts.
- [ ] RS verifies audience, scope, expiry, sender binding, and business permissions.
- [ ] Define consistency/replication and invalidation for multi-region deployments.
- [ ] Never log tokens, refresh tokens, session cookies, client secrets, or keys.
- [ ] Audit using internal IDs; monitor DB/KMS errors and revocation lag.
- [ ] Backup/restore does not allow revoked tokens to be re-accepted from stale state.
- [ ] Maintain incident response plans for token leaks, key compromises, and DB permission errors.

## 26. Self-Check Questions

**1. Why does an Authorization Server usually not need to store raw opaque access tokens?**

Because the AS only needs to **look up records and verify state** from tokens presented by clients/RSs. With strong random handles, the AS can compute a lookup hash/HMAC and store linked metadata.

**2. Why can't a BFF just store the SHA-256 of an access token?**

The BFF needs to send the **exact raw access token** to the RS. One-way hashes cannot recover the bearer string; the token must be stored in memory or decryptable ciphertext.

**3. Are HMAC lookup keys and encryption keys the same?**

No. HMAC creates a one-way identifier for lookup, whereas an encryption key allows decrypting ciphertext; keys and lifecycles should be separated.

**4. The AS committed a token, but the client did not receive the response due to a network error. Should the same authorization code be resent to issue another token?**

Do not relax grant rules. An authorization code is a single-use credential; retries must follow the appropriate protocol/contract, possibly letting the orphaned token expire naturally.

**5. Why does Redis TTL not replace checking `exp`?**

Because TTL is a data cleanup mechanism that can lag or remain cached; validity must check token timestamps and state.

**6. Why does a BFF typically store a separate session cookie instead of the access token in a cookie?**

So the browser does not directly hold bearer tokens meant for RSs, reducing exposure risk and separating web session boundaries from API permissions; session cookies must still be securely protected.

**7. Can refresh tokens be stored using Base64 instead of encryption?**

No. Base64 only changes representation and does not keep secrets safe. If raw refresh tokens must be persisted for reuse, protect them with encryption and access control.

**8. Why is CAS after receiving a refresh response not enough to prevent races?**

Because two replicas may have already concurrently sent **the same old refresh token** to the AS before CAS. Coordination is needed prior to the refresh request.

**9. An RS caches `active: true` and then the AS revokes the token. When does the RS reject it?**

When the cache is invalidated/expires TTL or when the RS forces re-verification; that is the delayed revocation window that must be measured and bounded.

**10. If only HMAC(K1, T) remains in the DB without raw T, can all records be updated to HMAC(K2, T) offline?**

No. Raw T cannot be derived from the old HMAC. A bounded keyring/dual lookup or revocation and re-issuance is required.

**11. An access token is active with the right audience and scope, but the object belongs to another tenant. May the RS allow it?**

No. The RS must check business permissions and tenant isolation, not only token metadata.

**12. Is a secret manager or KMS outage a reason to fall back to plaintext token storage or skip authorization checks?**

No. The system must fail closed or use only data/credentials **still valid per policy**; never lower security standards to mask infrastructure errors.

## 27. References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): AS/RS/client roles, grants, token endpoint, and access tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): bearer credentials, HTTP protection, and error codes.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): state verification, metadata, disclosure limits, and caching.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): token revocation, endpoint protection, and revocation semantics.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): binding tokens to specific resources/audiences.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): modern security practices, privilege limitation, and refresh token rotation.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html) and [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449.html): reducing replayability of stolen tokens.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): access control, secret lifecycles, rotation, and auditing.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session protection, cookies, and session lifecycles.
- [NIST SP 800-57 Part 1 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): cryptographic key management principles.

> **Remember:** **Server-side token storage is not a single operation**. The Authorization Server typically stores **HMAC/hash lookups and opaque token state**, backends/BFFs keep **recoverable tokens** when needed to send requests, and Resource Servers should only **cache introspection metadata** with explicit TTL and revocation policies. Distinguishing hashes from encryption, protecting keys separately from data, issuing tokens after commit, one-way revocation, preventing race conditions, and checking issuer/audience/scope/expiry/ACL at the RS are the elements that keep a system secure while remaining operable across multiple services, replicas, and failures.
