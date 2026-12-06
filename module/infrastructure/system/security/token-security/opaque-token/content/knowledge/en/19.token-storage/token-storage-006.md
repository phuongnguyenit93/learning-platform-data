# Encrypting Stored Data

**Encryption at rest** is a defense layer that reduces the risk of data exposure when an unauthorized party obtains a copy of a database, disk, snapshot, or backup. For systems using **opaque access tokens**, the question is not just “is database encryption enabled?” but: **which secrets truly need to be stored, who has permission to decrypt them, how must tokens be looked up, and what happens when keys or the encryption service fail?**

An opaque access token may simply be a **random handle that is not self-describing to the Resource Server (RS)**. However, the Authorization Server (AS) may store related state, scopes, audiences, lifetimes, grants, and subjects. Beyond the AS, a **Backend for Frontend (BFF)** or confidential client may need to store access tokens and refresh tokens to call APIs on a user's behalf. Each storage location has different protection requirements.

This lesson belongs to the **Token storage** chapter of module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. It connects encryption at rest with OAuth 2.0 opaque token management, **introspection**, scope, audience, expiration, revocation, caching, and fault tolerance, while making proper comparisons with JWT access tokens.

> **Core principle:** **Do not encrypt a value solely for equality lookup if you do not need to decrypt it.** For high-entropy random opaque tokens where the AS only needs to check existence, a **keyed one-way fingerprint** may be more appropriate than storing encrypted raw tokens. **When an application needs to recover the original token** — for example, a BFF must send a bearer token to an RS or use a refresh token at the token endpoint — **authenticated encryption**, proper key management, and restricted decryption permissions are required.

## 1. What Types of Data Are “Stored Data”?

Before choosing an algorithm, classify the data and required operations.

| Data | Example | Who needs access? | Must it be decrypted? |
|---|---|---|---|
| **Original opaque access token** | `opq_s8Qx4...` | Client/BFF to send to RS; AS may only need lookup | **BFF needs** if reusing token; **AS usually does not** if using fingerprint lookup |
| **Token fingerprint** | `HMAC-SHA-256(k, token)` | AS to locate record | No; used for one-way matching |
| **Original refresh token** | `rft_j7Kp2...` | Client/BFF to request new access tokens | BFF needs; AS may only need fingerprint when verifying incoming tokens |
| **Token metadata** | `sub`, `client_id`, `scope`, `aud`, `exp` | AS, RS via introspection per permissions | Some fields may need to be readable to evaluate permissions |
| **Revocation state** | `status=revoked`, `revoked_at` | AS when introspecting/revoking | Needs fast checks; encrypting every field is not strictly necessary |
| **Client secret / private key** | Client credential or JWT assertion signing key | Client/AS per role | Depends on mechanism; compared secrets can be stored as verifiers; private keys must be protected and used |
| **Session ID and session metadata** | `sess_...`, token reference | BFF and session service | Session ID for lookup can store a fingerprint; token references must be controlled |
| **Backups, snapshots, caches, logs** | DB copies or trace objects | Ops, storage service, observability | Minimize secret data as much as possible; protect equally or more strictly than the source |

Distinguish **where stored data could be exposed** from **where the application must extract data to do its job**. If a BFF must read the original access token from a store to attach to an `Authorization` header, encryption at rest protects only part of the lifecycle. Once decrypted in memory, the token remains a sensitive bearer credential.

## 2. Three Questions Before Encrypting

For each data field, ask:

1. **Is keeping the original value necessary?** If you only need to match an incoming token against an issued record, a safe fingerprint can be used.
2. **Who must read the original value?** If the BFF needs to use refresh tokens, only authorized BFF workloads should be permitted to call decrypt; other workers should not receive equivalent permissions.
3. **Which attackers are in scope of defense?** Encryption can defend against snapshot/database exposure, yet cannot by itself stop an attacker who has compromised an application permitted to call the decryption service.

### Minimal Threat Model

| Incident | Does encryption at rest help? | What else is needed? |
|---|---|---|
| Attacker takes DB backup copy **without keys** | **Yes**, if backup holds ciphertext and keys are protected separately | Authenticated encryption, key management, and backup access controls |
| Employee with permission to read token table but no decrypt permission | **Yes** for application-level encrypted fields | Least privilege, decrypt auditing, and preventing unauthorized key access |
| Attacker compromises BFF machine holding refresh-token decrypt permission | **Limited**; the application can be abused to decrypt | Runtime hardening, least privilege, detection, token binding/rotation |
| Attacker reads logs containing `Authorization: Bearer ...` | **No**, if logs already hold raw tokens | Redaction and never collecting tokens in the first place |
| Attacker alters ciphertext or swaps records | AEAD helps **detect tampering** within its protection boundary | Record/tenant-bound AAD, verification policies, backup integrity |
| Attacker holds admin rights on both DB and KMS | Encryption alone may be **insufficient** | Separation of duties, approvals, audits, administrative controls |
| Token replayed despite encrypted storage | **Does not** stop replay once token leaks | Short lifetimes, audience/scope, revocation, sender constraints if supported |

**Encryption at rest is not an authorization system.** It reduces the impact of certain unauthorized data read/copy incidents, and does not replace OAuth client authentication, RS token validation, authorization, or CSRF/XSS defenses.

## 3. Encryption and Hashing/Fingerprints: Never Use Interchangeably

### Reversible Encryption

When the original value must be recovered, proper encryption lets a key holder decrypt:

```text
plaintext_token --Encrypt(key, nonce, AAD)--> ciphertext + auth_tag
ciphertext + auth_tag --Decrypt(key, nonce, AAD)--> plaintext_token
```

For example, a BFF keeps a refresh token to later call `grant_type=refresh_token`. It must recover the original value within its authorized scope. Therefore, **authenticated encryption** is a suitable approach.

### One-Way Fingerprints

When an AS receives an opaque token in an introspection request and only needs to look up a record, it does not necessarily need to store the original token:

```text
token = secure_random_bytes(32)
fingerprint = HMAC_SHA256(lookup_secret, token)

token_store.put(
    fingerprint,
    {client_id, subject_id, scope, audience, exp, status}
)

return token_to_client_once(token)
```

When the RS sends the token to the AS to introspect:

```text
received_token = request.form["token"]
fingerprint = HMAC_SHA256(lookup_secret, received_token)
record = token_store.find_by_fingerprint(fingerprint)
```

The AS uses the fingerprint as a **lookup key** and verifies metadata/status. It does not need to decrypt the original token because that token is **not stored in recoverable form**.

**HMAC is not encryption.** An HMAC fingerprint cannot be used to recover the original access token. It is a lookup construct and mitigates bearer token leaks via the database, provided tokens have high entropy and the HMAC key is protected.

### When to Use Which Approach?

| Goal | Usually suitable approach | Why |
|---|---|---|
| AS matching tokens submitted to introspection | HMAC fingerprint or secure hash on high-entropy random tokens | No need to recover the bearer token |
| BFF retrieving original access token to call RS | Authenticated encryption | Must recover original value |
| BFF keeping refresh tokens to request new tokens | Authenticated encryption + strict decrypt rights | Refresh tokens are potentially long-lived credentials |
| Checking incoming client secrets | Verifier/hash format fitting authentication scheme | Do not store raw secrets merely for comparison |
| Storing private keys to sign JWT client assertions | KMS/HSM or encryption with controlled key usage | Workloads need signing capability without necessarily exporting the private key |
| Storing metadata like email/subject/tenant | Minimization; field encryption if threat model requires | Metadata can be sensitive even without being a credential |

**Do not use deterministic encryption or AES-ECB as a “search key” for implementation convenience.** Leaking equality patterns and lacking integrity protection are issues. For high-entropy random tokens, a keyed one-way fingerprint with an index is a far cleaner solution.

## 4. Does an Authorization Server Need to Store Original Opaque Tokens?

**Not mandatory.** Two models must be distinguished:

- **Reference opaque token:** the AS creates a random handle, uses server-side metadata, and typically looks it up via fingerprint. It does not necessarily store raw tokens.
- **Self-contained opaque to the RS:** the AS may encrypt or protect an internal payload so only the AS can decrypt/evaluate it. Then the AS may store fewer per-token records, though **early revocation** usually still needs supplementary state.

In the reference model, an internal record:

```yaml
token_record:
  token_fingerprint: "HMAC-SHA256-output"
  issuer: "https://auth.example.com"
  client_id: "orders-web"
  tenant_id: "tenant-7"
  subject_id: "user-123"
  scopes: ["orders:read"]
  audiences: ["https://api.example.com/orders"]
  issued_at: 1924988400
  expires_at: 1924992000
  status: "active"
  revoked_at: null
```

This is an illustrative schema. **There is no raw `access_token` field** because the AS can process verification requests using only the fingerprint. If metadata contains personal data or sensitive business data, consider appropriate field encryption while keeping **necessary index keys queryable** without expanding decrypt permissions unnecessarily.

### The Problem with Low-Entropy Tokens

If tokens are built from `userId + timestamp` or sequential strings, attackers can guess tokens. Hashing or HMAC **does not fix tokens that are guessable at issuance**. Token handles must come from a **CSPRNG**, with strong randomness and collision policies. For example, 32 random bytes yield 256 theoretical bits of entropy if the random source is sound; Base64url encoding adds no entropy.

### Metadata Still Needs Protection

Having no raw access tokens does not make a database harmless. A token table can still disclose:

- Which clients/tenants are active.
- Subjects and system access times.
- Granted scopes, audiences, and internal API structures.
- Active grants/sessions and revocation history.
- Relationships between users, devices, and applications.

Apply **data minimization**, proper read privileges, disk/backup encryption, and when needed, **field-level encryption** for sensitive attributes. Never push excess metadata into introspection responses.

## 5. Encryption at Which Layers?

Multiple encryption-at-rest layers exist, defending against different scopes of risk.

| Layer | Example | Helps defend against | Does not automatically stop |
|---|---|---|---|
| **Full-disk/volume encryption** | Host volume encryption | Physical disk theft/raw snapshots depending on implementation | DBA/app reading DB via live running system |
| **Database TDE** | Transparent Data Encryption | Certain DB file, storage media, and backup exposure risks when configured properly | `SELECT` queries by authorized users or compromised apps |
| **Application/field-level encryption** | Encrypting `refresh_token` before writing DB | DB readers without decrypt permissions see only ciphertext | Compromised workloads possessing decrypt permission |
| **Envelope encryption** | DEK encrypts data, KEK in KMS protects DEK | Separates key access, aids key management and rotation | Compromised app permitted to call decrypt |
| **Backup/object-store encryption** | SSE-KMS or app-side encryption with key governance | Copies outside the primary DB | Leaked logs/source/keys, misconfigured access policies |
| **In-memory protection** | Reducing plaintext lifetime, process privileges | Partially limits runtime exposure | Full root/process compromise, uncontrolled memory dumps |

**Use layered defense aligned with risk.** Enabling TDE or volume encryption is useful, yet if the goal is preventing someone with table read access from grabbing raw refresh tokens, **field-level encryption** with separated key permissions may fit better.

### Is TDE Enough for Refresh Tokens?

Suppose an application stores:

```sql
CREATE TABLE oauth_sessions (
  session_id TEXT PRIMARY KEY,
  refresh_token TEXT NOT NULL
);
```

Even with DB TDE enabled, querying `SELECT refresh_token` with valid read privileges still returns **plaintext** from the DBMS. If a DB account or SQL injection bug is exploited, an attacker can steal tokens without TDE stopping them.

If storing `refresh_token_ciphertext` with application-layer AEAD where only the BFF workload may call KMS decrypt, **DB read privileges alone** cannot recover refresh tokens. However, if an attacker compromises the BFF itself, this layer can be bypassed by invoking decrypt.

## 6. Authenticated Encryption: Why Is AEAD Needed?

An **AEAD — Authenticated Encryption with Associated Data** scheme simultaneously keeps data confidential and detects tampering with the ciphertext or authenticated context data.

A common choice is **AES-256-GCM** from a vetted library. Other AEAD options may fit depending on crypto policies and platforms. What matters is **never designing your own encryption algorithm**.

Components:

| Component | Role | Rule |
|---|---|---|
| **Plaintext** | Value to protect, e.g., refresh token | Lives in memory only as long as needed |
| **DEK / encryption key** | Data encryption key | CSPRNG-generated/managed by KMS; never hardcoded |
| **Nonce / IV** | Single-use encryption value | Must **never repeat under the same key** per algorithm requirements, especially AES-GCM |
| **AAD** | Context data authenticated yet **not encrypted** | Can bind ciphertext to tenant, record ID, purpose, and version |
| **Ciphertext** | Encrypted data | Can be stored in the DB |
| **Authentication tag** | Proof of data/AEAD authenticity | Mandatory verification on decrypt; reject on failure |

### Logic Example

```text
plaintext = refresh_token
aad = encode_canonically(
    purpose="oauth-refresh-token",
    tenant_id="tenant-7",
    session_id="session-238",
    schema_version=1
)

nonce = secure_random_nonce_for_selected_aead()
(ciphertext, auth_tag) = AEAD.encrypt(DEK, nonce, plaintext, aad)

# Khi đọc:
plaintext = AEAD.decrypt(DEK, nonce, ciphertext, auth_tag, aad)

# Nếu tag sai / AAD khác / bản ghi bị tráo:
#   decrypt thất bại, không trả plaintext
```

The example omits exact nonce size because **each algorithm and API has specific requirements**. With **AES-GCM**, a 96-bit IV is standard per NIST SP 800-38D, while enforcing **no nonce reuse under the same key** and invocation limits per library/standard policy.

**Do not use unauthenticated AES-CBC or “homemade AES + checksum”** for tokens. If using encryption without a built-in authentication tag, a properly designed and tested encrypt-then-MAC construction is required; AEAD generally reduces integration bug risks.

### AAD Must Be Carefully Designed

AAD protects the binding between ciphertext and selected attributes. For instance, two tenants have records `session-238`; if an attacker copies ciphertext from tenant A to tenant B, **decryption with tenant B's AAD will fail** when AAD is applied properly.

However, AAD:

- **Is not kept secret** by the nature of AEAD.
- Does not replace tenant/session authorization policies.
- Must use an **unambiguous** structured encoding; avoid unseparated string concatenation.
- Must be managed when changing record IDs, migrating tenants, or updating schemas.
- If DB metadata fields are used to build AAD, ensure attackers cannot tamper with them to trigger dangerous logic paths.

## 7. Envelope Encryption and Key Management Service

**Envelope encryption** uses a **data encryption key (DEK)** to encrypt tokens and a **key encryption key (KEK)** inside a KMS/HSM to protect the DEK. A record may store ciphertext, nonce, tag, and wrapped DEK, yet **never stores the plaintext DEK**.

```mermaid
flowchart LR
    A["BFF / token service"] -->|"Xin DEK hoặc key operation"| K["KMS/HSM<br/>Quản lý KEK"]
    K -->|"Wrapped DEK / quyền giải mã kiểm soát"| A
    A -->|"AEAD encrypt token bằng DEK"| E["Ciphertext + nonce + tag + AAD version"]
    E --> D[("Token DB / object store")]
    A -->|"DEK plaintext chỉ trong bộ nhớ giới hạn"| M["Crypto operation"]
```

A typical flow:

1. Service generates a random DEK or gets one via KMS **GenerateDataKey** or equivalent.
2. Service uses the DEK to encrypt the refresh token with AEAD, using a fresh nonce and proper AAD.
3. Service stores **ciphertext, nonce, tag, wrapped DEK, key identifier/version, and required metadata**.
4. When needing the refresh token, the authorized service calls KMS to **unwrap/decrypt the DEK**, then performs AEAD decryption.
5. The plaintext token is used only within the token endpoint call scope, then minimized in memory as runtime capabilities allow.

### Example Encrypted Record

```json
{
  "record_id": "session-238",
  "tenant_id": "tenant-7",
  "secret_type": "oauth_refresh_token",
  "encryption": {
    "schema_version": 2,
    "algorithm": "AES-256-GCM",
    "key_id": "kms-key/oauth-token-prod",
    "key_version": "v3",
    "wrapped_dek_b64": "<wrapped-key-bytes>",
    "nonce_b64": "<nonce-bytes>",
    "ciphertext_b64": "<ciphertext-bytes>",
    "auth_tag_b64": "<tag-bytes>",
    "aad_version": 1
  },
  "expires_at": 1927590400,
  "revoked": false
}
```

**This is an illustrative structure**, not a standard KMS or OAuth RFC JSON format. Placeholder values are not real keys/tokens. Some SDKs combine ciphertext and tag; save them according to the library's exact format.

### Do Not Grant Decrypt Permissions to Every Service

Separate **KMS IAM policies** should exist for:

- **AS token service:** if truly needing to encrypt/decrypt AS secrets.
- **BFF:** decrypt permissions restricted to its own application's refresh/access token records.
- **Backup worker:** permitted to copy ciphertext and backups, yet **not implicitly permitted to unwrap keys**.
- **Ops/DBA:** administers storage, schemas, and backups without default rights to read plaintext credentials.
- **Introspection service:** when using fingerprints and metadata, may **not need** original-token decrypt permissions at all.

Separating permissions **reduces blast radius** if one account is compromised.

## 8. Key Management Matters More Than Writing “AES-256” in Docs

Strong encryption with a leaked key still fails. Key design must clarify:

| Question | Required decision |
|---|---|
| Where are keys generated? | KMS/HSM or compliant CSPRNG per platform |
| Who is allowed to use them? | Specific workload identity, least privilege, no system-wide shared secrets |
| Can keys be exported? | Prefer managed-service key operations; restrict exporting private/master keys |
| What is each key used for? | Separate keys for HMAC lookup, AEAD token store, and signing if needed |
| Which environment does the key belong to? | Separate dev, staging, production, and sensitive tenant domains when appropriate |
| When to rotate? | Based on risk, internal policy, key lifecycle, compromise incidents |
| How to decrypt old records? | Key identifiers/versions and controlled retention of old keys |
| What if KMS is unavailable? | Do not issue tokens or reuse old credentials without sufficient proof/permission; fail closed per case |
| When deleting data? | Expiration, retention, purging records and keys per policy; account for backups/caches |
| How is key usage audited? | Log key operation, identity, result, purpose **without logging plaintext tokens** |

**Never use the same secret for every role.** For instance, sharing one key across HMAC fingerprints, AES token store, session cookie signing, and JWT signing increases correlation risk and makes rotation broadly disruptive. Separating keys by purpose simplifies auditing and limits impact.

### HMAC Keys Differ from DEKs/KEKs

```text
HMAC lookup key:
    tạo fingerprint một chiều, không decrypt được token

DEK:
    mã hóa / giải mã token của một record hoặc một nhóm phù hợp

KEK:
    bảo vệ DEK; thường được quản lý qua KMS

JWT signing key:
    ký/chứng minh tính xác thực; không tự dùng làm khóa mã hóa token store
```

Separating functions prevents placing capabilities into services that do not need them.

## 9. Rotation: Rotating Keys Is Not Just Changing an Environment Variable

A system may hold millions of session/token records. Changing a KEK or DEK improperly can render services **unable to decrypt active refresh tokens**. Conversely, keeping a compromised key too long creates risk.

### KEK Rotation

When a KMS supports key versioning, some platforms can **decrypt old wrapped DEKs using older key material versions** while new records use the new version. Verify the exact behavior of your KMS product.

A plan usually includes:

1. Create/enable the new key version and test KMS permissions.
2. Update the encryption path for new records to use the new version.
3. Keep decryption available for old records **during an approved transition window**.
4. Rewrap old DEKs where needed, if the platform supports it without decrypting every token.
5. Measure decrypt errors, old-record ratio, latency, and KMS cost.
6. Disable the old key only after verifying retention, backup/restore, and live access token/session needs.

### DEK Rotation

If changing the **data-encrypting DEK**, records may need to be **decrypted with the old key and re-encrypted with the new key**, using a fresh nonce and consistent AAD. With per-record DEKs, many rotation operations can simply **rewrap DEKs** when only changing the KEK, avoiding the cost of re-encrypting all data.

**Rewrapping a KEK and re-encrypting a DEK are not the same.** A system must understand its key hierarchy before planning rotation.

### HMAC Lookup-Key Rotation

An AS uses `fingerprint = HMAC(key, token)` for lookup, yet **does not store raw tokens**. Changing the HMAC key means new fingerprints for old records cannot be computed **from old fingerprints alone**. Options to weigh:

- Keep lookups via old **key versions** until old tokens expire.
- Support a few key versions concurrently and try lookups from trusted configuration with load limits.
- Prepare a dedicated migration plan if extra migration data was stored; never store raw tokens merely for convenience.
- Once all tokens using the old key expire and retention allows, retire the old key version per procedure.

**This is a major difference between “rotating an encryption key” and “rotating a fingerprint key”**: fingerprints are one-way and cannot be re-encrypted without the original token.

## 10. Data Store Design: Remaining Queryable While Protecting Secrets

An encrypted record needs **parts for locating records** and **secret data parts**. Not every field has to be encrypted the same way.

Example:

```sql
CREATE TABLE oauth_bff_tokens (
  id                  TEXT PRIMARY KEY,
  tenant_id           TEXT NOT NULL,
  subject_ref         TEXT NOT NULL,
  client_id           TEXT NOT NULL,
  refresh_token_ct    BYTEA NOT NULL,
  refresh_nonce       BYTEA NOT NULL,
  refresh_tag         BYTEA NOT NULL,
  wrapped_dek         BYTEA NOT NULL,
  kms_key_id          TEXT NOT NULL,
  encryption_version  INTEGER NOT NULL,
  access_expires_at   TIMESTAMP,
  refresh_expires_at  TIMESTAMP,
  revoked_at          TIMESTAMP
);
```

This illustrative schema uses PostgreSQL SQL style (`BYTEA`); not every DB shares this syntax. The table keeps `tenant_id`/`client_id`/timestamps **in readable form** to support queries, cleanup, and policies, while sensitive `refresh_token_ct` is encrypted.

### Which Metadata Should Be Encrypted?

Decide based on **sensitivity and query requirements**:

- `scope`/`aud` can be considered security metadata, though usually not as secret as an access token.
- `sub`/email/tenant or user-linking data may contain PII or internal structure.
- `exp`/`status` are queried frequently; encrypting every field can obstruct indexes/TTLs and push decryption onto the hot path.
- **Minimize or use reference IDs**, avoiding copying full user profiles into each token record.

**Do not encrypt every column and decrypt across all services** as superficial security theater. Identify who queries, who holds decrypt rights, and choose a schema that genuinely reduces risk.

### Indexing for Token Lookup

For an AS reference-token store:

```text
lookup_key = HMAC_SHA256(lookup_secret, presented_access_token)
record = SELECT ... WHERE token_fingerprint = lookup_key
```

`token_fingerprint` can have a unique index. Without raw tokens in records, a table leak does not directly provide immediately replayable bearer tokens. However, an attacker reading the table still sees metadata, so the DB and metadata still need protection.

### Do Not Store Raw Tokens “For Easier Debugging”

A common mistake is adding a `raw_access_token` column or logging full `Authorization` headers for tracing. When correlation is needed, use:

```text
event_id + client_id + safe_token_fingerprint + timestamp
```

Correlation fingerprints/logs need proper access control, avoiding excessive user tracking or putting tokens directly into metric labels. Never dump raw ciphertext/keys into logs for debugging since they are sensitive data too.

## 11. Encryption Differs at Client, BFF, and Authorization Server

### Authorization Server: May Only Need Fingerprints

The AS generates opaque handles via CSPRNG, storing fingerprints and metadata. On introspection, the AS looks up records by fingerprint and checks `active`, expiration, status, audience/scope, and caller rights. If recovering raw tokens is unnecessary, **do not store decryptable copies just for convenience**.

### BFF: Usually Must Recover Access/Refresh Tokens

The browser holds a **session cookie** (should use `Secure`, `HttpOnly`, and appropriate `SameSite`). The BFF keeps access/refresh tokens in a protected server-side store. When calling APIs:

1. BFF verifies the session and protects sensitive actions against CSRF.
2. BFF fetches the token record for the right session and right tenant.
3. BFF decrypts the access token using granted permissions, limiting memory lifetime.
4. BFF sends `Authorization: Bearer <token>` to the trusted configured RS.
5. RS verifies the opaque token via introspection or unexpired cache, checking scope/audience/permissions.

### Machine-to-Machine Confidential Clients

Services using client credentials may **not need long-term access token storage**: keep in memory until near expiration, then request a new token. If the environment mandates surviving restarts, use an appropriate protected store; never put raw tokens into config files or build artifacts.

### Public Browser/Native Clients

A pure SPA cannot protect **an encryption key placed inside JavaScript**: an attacker with same-origin execution can extract or use the key, or invoke the decryption code. “Encrypting access tokens before saving to localStorage while keeping the key in the same app” **provides no trustworthy security boundary** against XSS.

Native apps can use **OS secure storage** (Keychain/Keystore or equivalent) when persisting tokens across sessions. Even then, compromised devices or runtime compromises remain risks. Pick storage based on the threat model.

### Overall Flow

```mermaid
sequenceDiagram
    autonumber
    participant U as Browser
    participant B as BFF
    participant K as KMS
    participant D as Encrypted Token Store
    participant R as Resource Server
    participant A as Authorization Server
    U->>B: Request + session cookie
    B->>D: Tìm session + token ciphertext
    D-->>B: Ciphertext, nonce, tag, wrapped DEK
    B->>K: Unwrap DEK với workload identity
    K-->>B: DEK theo quyền
    B->>B: AEAD decrypt trong bộ nhớ
    B->>R: Authorization: Bearer opaque access token
    R->>A: POST /introspect (khi cache miss)
    A-->>R: active, scope, aud, exp theo hợp đồng
    R->>R: Kiểm tra token và quyền tài nguyên
    R-->>B: Dữ liệu hoặc từ chối
    B-->>U: Response theo phiên
```

The diagram does not recommend calling KMS on **every request** regardless of load; systems may use bounded in-memory key or token caches per policy. However, caching plaintext extends secret lifetime in RAM, trading latency against exposure risk.

## 12. Example: Encrypting Refresh Tokens with AES-GCM + KMS

The pseudocode below illustrates coordination, **not a production crypto library**. Use official AEAD/KMS SDKs, proper nonce management, and real error handling.

```text
encrypt_refresh_token(record, raw_refresh_token):
    assert record.tenant_id is trusted
    assert raw_refresh_token is non_empty

    plaintext = UTF8(raw_refresh_token)
    dek_plaintext, dek_wrapped = KMS.generate_data_key(
        key_id=CONFIGURED_KEK,
        encryption_context={
            "purpose": "oauth-refresh-token",
            "tenant": record.tenant_id
        }
    )

    aad = canonical_encode({
        "purpose": "oauth-refresh-token",
        "tenant": record.tenant_id,
        "record_id": record.id,
        "schema_version": 2
    })

    nonce = crypto.secure_nonce_for_aes_gcm()
    ciphertext, tag = AES_GCM.encrypt(
        key=dek_plaintext,
        nonce=nonce,
        plaintext=plaintext,
        aad=aad
    )

    store_atomically({
        "record_id": record.id,
        "tenant_id": record.tenant_id,
        "ciphertext": ciphertext,
        "nonce": nonce,
        "tag": tag,
        "wrapped_dek": dek_wrapped,
        "kms_key_id": CONFIGURED_KEK,
        "schema_version": 2
    })

    discard_sensitive_buffers_when_possible(plaintext, dek_plaintext)
```

Decryption path:

```text
decrypt_refresh_token(record, trusted_session):
    require_session_owns_record(trusted_session, record)
    require_tenant_matches(trusted_session, record.tenant_id)
    require_refresh_use_allowed(record)
    require_not_expired_or_revoked(record)

    dek_plaintext = KMS.decrypt_data_key(
        wrapped_dek=record.wrapped_dek,
        expected_key_id=record.kms_key_id,
        encryption_context={
            "purpose": "oauth-refresh-token",
            "tenant": record.tenant_id
        }
    )

    aad = canonical_encode({
        "purpose": "oauth-refresh-token",
        "tenant": record.tenant_id,
        "record_id": record.record_id,
        "schema_version": record.schema_version
    })

    plaintext = AES_GCM.decrypt_and_verify(
        key=dek_plaintext,
        nonce=record.nonce,
        ciphertext=record.ciphertext,
        tag=record.tag,
        aad=aad
    )

    if verification_failed:
        alert_without_logging_plaintext()
        return ERROR_NO_TOKEN_EXPOSED

    return plaintext_to_authorized_token_endpoint_call_only()
```

### What Pseudocode Cannot Do for You

- Specify nonce sizes, message/key limits, and IV generation **per AES-GCM SDK/standards**.
- Ensure token data and wrapped DEK commit **atomically**, with no partial records.
- Verify **KMS encryption context** and AEAD-layer AAD; these two mechanisms can run in parallel.
- Clear/minimize plaintext lifetime in garbage-collected runtimes; never promise “immediate erasure from RAM” if the platform does not guarantee it.
- Bound error responses: never let `decrypt failed` turn into “allow using refresh token unchecked”.
- Separate decrypt rights per tenant/record with proper IAM/authorization logic; KMS context does not replace session ownership checks.
- Protect nonce/ciphertext/tag/metadata against record swapping and inconsistent DB combinations.

**Never re-encrypt different or identical plaintext with the same DEK and the same nonce.** For AES-GCM, nonce reuse under the same key is a severe flaw that can break confidentiality and authenticity.

## 13. Handling Expiry, TTL, and Revocation with Encrypted Data

Encryption does not alter the **token lifecycle**. Tokens still have:

- `issued_at` / `iat` when applicable.
- `expires_at` / `exp`.
- Active/revoked status.
- Grant, refresh rotation, and session relationships.
- Appropriate audience, scope, and issuer.

### AS Must Verify Expiration Even When the DB Record Is Not Deleted

```text
12:00  AS phát opaque token T, exp=12:10
12:10  T đã hết hạn => introspection active:false
12:13  Cleanup job mới xóa record T khỏi storage
```

The encrypted record remains in the DB from 12:10 to 12:13, yet **does not keep the token valid**. TTL/cleanup is merely physical data housekeeping, not an authorization rule.

### Revocation on Encrypted Records

Suppose the AS stores `status=revoked` separately from encrypted metadata. On introspection, the AS must still check revocation state from an **authoritative source**, even if cached metadata previously reported active.

If critical fields are encrypted, ensure revocation updates **do not depend on decrypting a corrupt blob and then defaulting to allow**.

### Revoking Refresh Tokens at the BFF

The BFF may store refresh token ciphertext longer than access tokens. When a refresh token expires or is revoked:

- Do not reuse tokens marked revoked.
- Do not attempt to refresh by skipping decrypt/expiry checks.
- Delete or invalidate token references and sessions per policy.
- If logging out across all devices, coordinate session store, AS revocation, and RS caches.
- Audit revocation events without logging raw refresh tokens.

### Retention and Cryptographic Erasure

Data can be erased by destroying keys used to decrypt it (**crypto erasure**) if truly no key copies or decryption paths remain. Yet when **backups, DEK copies, plaintext caches, or recoverable key versions** still exist, deleting a current key may not render every data copy unreadable.

**Never use crypto erasure as a promise of “immediate complete deletion”** without verifying backup/replication/key-retention paths.

## 14. Scope and Audience Metadata Must Be Present When RS Checks Permissions

Whether tokens sit encrypted in a BFF or metadata is protected at the AS, the RS needs **trusted proof** when handling requests.

Illustrative introspection:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_q6N2p8...&token_type_hint=access_token
```

Response:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "client_id": "orders-web",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "exp": 1924992000
}
```

Under **RFC 7662**, `active` is the core boolean field; other metadata may be optional depending on the AS and caller privileges. The RS must verify:

1. The response comes from a trusted configured AS and an authorized introspection caller.
2. `active` is strictly boolean `true`.
3. Issuer/tenant belongs to the RS's trust domain.
4. Audience permits **Orders API**.
5. Scope covers the operation, e.g., `orders:read`.
6. Token/metadata timestamps remain valid.
7. The principal has rights on the **specific order**, not merely a broad scope.

**Encrypting metadata does not let an RS infer scopes.** If an `active:true` response omits `scope` when the API requires it, the RS must not assume permissions just because the BFF has a session or the AS stores ciphertext.

### Do JSON Web Tokens Differ?

With a **JWT access token** verified locally by the RS, claims can sit inside a signed JWT payload; the RS must check signature, issuer, audience, lifetime, and policy before trusting. **Ordinary signed JWTs do not encrypt payloads.** Encrypting JWTs via JWE is a separate mechanism, neither mandatory for OAuth nor an automatic fix for all token-storage challenges.

Whether opaque or JWT, if a BFF **persists raw tokens across restarts**, storage must be properly protected. **Token format** and **encryption at rest** are two independent architectural dimensions.

## 15. Caching: Where Encryption Is Often Overlooked

Performance tuning often creates extra data copies outside the primary DB:

| Location | Data that may appear | Risk | Control |
|---|---|---|---|
| **Redis/session cache** | Access tokens, refresh tokens, metadata/sessions | Dump/replica/backup, key eviction, unauthorized reads | ACLs, network isolation, persistence encryption, field encryption if needed, TTL |
| **Process memory** | Decrypted tokens, DEKs in memory, introspection results | Core dumps, RCE, memory scraping | Bounded caches, workload isolation, avoid debug dumps containing secrets |
| **KMS DEK cache** | Short-lived plaintext data key cache | Compromised workload can exploit it | Low TTL, bounded cache size, auditing, least privilege |
| **RS introspection cache** | `active`, scope, audience, principal metadata | PII exposure, stale revocation, cross-issuer/RS misuse | Contextual cache keys, TTL, access control |
| **Tracing/APM** | Request bodies/headers/token responses | Secret leakage outside DB | Scrub fields, block payload capture, retention |
| **Backups/snapshots** | Token records, metadata, wrapped DEKs | Copies outliving tokens | Encrypt backups with separated key access, retention, restore testing |
| **Temporary files/queues** | Token copies during retries/exports | Forgotten cleanup, wrong permissions | Avoid storing or encrypt with TTL; avoid pushing tokens onto queues needlessly |

**You cannot claim “tokens are encrypted at rest” if the app simultaneously writes plaintext refresh tokens into queues, cache snapshots, or logs.** Inventory **all copies** and manage them across their lifecycle.

### Introspection Cache May Not Need Raw Tokens

The RS can use a **contextual token fingerprint** as cache key, storing only verified metadata:

```text
key = HMAC(
  rs_cache_key,
  unambiguous_encode(token, trusted_issuer, rs_identity, tenant, policy_context)
)
```

Never use `token` as a metric label. When the AS revokes a token, an RS positive cache may not observe the new state until TTL expires or reliable invalidation arrives.

### Cache TTL and Revocation Lag

```text
10:00:00  RS introspect T => active:true, cache 30 giây
10:00:08  AS revoke T
10:00:20  RS có thể còn dùng metadata cache T
10:00:30  Cache hết TTL
10:00:31  RS introspect lại => active:false
```

**Encrypting the cache does not make cached data fresher.** Revocation and freshness must be engineered with TTL/invalidation and consistent AS state sources. Positive TTLs should not exceed trusted `exp`; never default to stale on AS errors.

## 16. KMS/DB Failures: Never Turn Decryption Errors into Access

A secure system must distinguish **decryption/storage errors** from **invalid tokens**.

| Incident | Reasonable action | Must never do |
|---|---|---|
| BFF cannot reach KMS to decrypt access token | Do not call API without valid credential; return service error or recover per policy | Forge Bearer tokens or skip auth |
| BFF refresh token decryption fails auth tag | Reject token, alert on tamper/record corruption | Return garbage plaintext, ignore tag |
| AS DB token store times out on introspection | AS reports dependency error; RS fails closed if no unexpired cache | AS defaults `active:true` or claims `active:false` as verified |
| Old KMS key version deleted prematurely | Cannot decrypt old records; investigate/recover under control | Relax checks to preserve uptime |
| Redis eviction drops token/session | Handle cache miss against authoritative source; if unavailable, reject | Default session/token valid |
| Ciphertext swapped between tenants | AEAD/AAD or authorization check must detect and reject | Attempt to use another tenant's token |
| KMS returns 429 or AS overloaded | Backoff, bounded retries, circuit breaker | Unbounded retries causing dependency storms |
| Token expiry passed | Stop using token; refresh via valid grant if available | Use decrypted raw token merely because decryption succeeded |

### Fail-Closed Pseudocode

```text
get_access_token_for_api(session, expected_audience):
    if not session_is_valid(session):
        return DENY_SESSION

    token_record = load_token_record(session)

    if token_record unavailable:
        return DEPENDENCY_FAILURE

    if token_record.revoked or token_record.expired:
        return DENY_OR_REFRESH_BY_VALID_GRANT

    try:
        token = authenticated_decrypt(token_record)
    except KMSFailure:
        return DEPENDENCY_FAILURE
    except AuthenticationTagMismatch:
        return INTEGRITY_FAILURE

    if not authorized_token_for_audience(token_record, expected_audience):
        return DENY_WRONG_RESOURCE

    return TOKEN_FOR_TRUSTED_BACKCHANNEL_ONLY
```

**Successful decryption only proves the ciphertext/tag are valid under the chosen key and AAD**; it does not prove the access token is still `active` at the AS or permitted at the RS.

### KMS Availability and Cost

If the BFF decrypts a record on every API request, KMS can become a bottleneck. Options:

- Separate DEK unwrapping from local decryption.
- Use short-lived **bounded** caches of plaintext DEKs/secrets only when allowed by the threat model and SDK.
- Leverage short-lived session-token caches to reduce repeated decryption.
- Apply timeouts, batching if suitable, and rate-limit protection.
- Choose key hierarchy/regions and KMS failover procedures fitting data needs.
- Measure decrypt counts, p95/p99 latency, error rates, cache hits, key versions, and cost.

All optimizations must weigh **secret exposure time in RAM** and rapid revocation capabilities if tokens/keys are compromised.

## 17. Logging, Telemetry, Auditing, and Backups

A token leak can happen simply because debug logging prints the raw token endpoint form body:

```text
POST /oauth2/token
grant_type=refresh_token&refresh_token=rft_secret_actual_value
```

Or because an API gateway logs:

```text
Authorization: Bearer opq_actual_access_token
Cookie: __Host-session=sess_actual_session_id
```

**Must strip or mask in a controlled way**:

- `Authorization` headers, `Cookie`, and `Set-Cookie`.
- `access_token`, `refresh_token`, `client_secret`, and `client_assertion` in bodies.
- Plaintext DEKs, wrapped DEKs, or KMS responses if containing sensitive key info.
- Full ciphertexts and PII-bearing AADs unless specifically justified and reviewed.
- Tokens in URLs/queries, exception stacks, APM traces, crash dumps, and metrics.

### What Should Be Audited?

A safe audit event might record:

```json
{
  "event": "oauth_token_store.decrypt",
  "service": "orders-bff",
  "tenant_id": "tenant-7",
  "record_id": "session-238",
  "key_id": "kms-key/oauth-token-prod",
  "key_version": "v3",
  "result": "success",
  "request_id": "req-abc123"
}
```

Never write **plaintext tokens** to audits. Restrict who can view logs and retention periods, especially since metadata can still help reconstruct user behavior.

### Backups, Disaster Recovery, and Restores

Backup protection has two parts:

1. **Copy security:** encryption, IAM, networking, storage retention, and keeping raw secrets out of backup paths.
2. **Key recoverability:** when restoring to a new region, permissions may be needed for old KMS key versions that wrapped old DEKs. Never restore a DB while losing the ability to decrypt, and never copy master keys into uncontrolled spots “for easy restore”.

**Test restores periodically** using test data with policy verification. If data deletion deadlines apply, backup retention must be planned alongside key and data lifecycles.

## 18. Comparing Encryption at Rest with TLS, Hashing, and JWT/JWE

| Mechanism | What does it protect? | What does it NOT provide by itself? |
|---|---|---|
| **TLS** | Data in transit across client–AS, BFF–RS, RS–AS, DB/KMS connections | Does not encrypt DB copies at rest |
| **TDE/full-disk encryption** | Files/volumes/storage at rest within configured scope | Does not stop users with DB query rights from reading plaintext |
| **Field-level AEAD** | Stored field values and detection of ciphertext/AAD tampering | Does not stop attackers compromising workloads holding decrypt rights |
| **HMAC fingerprint** | One-way token matching without storing raw tokens | Cannot decrypt/recover tokens, does not automatically protect metadata |
| **Digitally signed JWT/JWS** | Token integrity and signer provenance after verification | **Does not keep payload confidential by default** |
| **JWE** | Encrypts token contents per issuer/recipient contract | Does not replace key storage policy, revocation, or audience/scope checks |
| **`HttpOnly` session cookie** | Limits JS from reading cookie value | Does not encrypt DB, does not prevent all CSRF/XSS |
| **mTLS/DPoP sender constraint** | Adds protocol proof of sender key possession | Does not replace encryption at rest or resource permissions |

Two examples:

- **Raw opaque token stored in plaintext in a BFF DB with TDE enabled:** storage-layer protection exists, yet accounts with DB query privileges can read raw tokens. Field-level AEAD may be needed.
- **Signed JWT stored by BFF using AES-GCM:** signature lets RS verify issuer/claims; AES-GCM protects the stored token copy in the DB. The two layers address distinct threats and do not replace each other.

**Do not choose JWTs thinking storage will no longer be needed.** An AS may still store refresh tokens, grants, and audits; a BFF may still store access/refresh tokens. And **opaque tokens do not require a DB storing raw tokens**.

## 19. Real-World Scenario: Multi-Tenant SaaS Orders BFF

Suppose a platform has:

- AS at `https://auth.example.com` issuing opaque access tokens and refresh tokens.
- Browser accessing `https://app.example.com` using a session cookie.
- BFF calling Orders API at `https://api.example.com/orders`.
- Multiple tenants, each with isolated users and permissions.
- Access token lifetime 10 minutes; BFF session max lifetime 30 minutes per policy.
- Early token revocation requirements and measurement of RS revocation detection lag.

### Proposed Design

**At the AS:**

- Generate opaque handles via CSPRNG, avoiding predictable tokens.
- Store **HMAC fingerprints** for lookup instead of raw bearer tokens when recovery is not needed.
- Store minimal metadata: `client_id`, subject, scope, audience, tenant, expiration, status, grant.
- Use disk/backup encryption, DB permissions, and consider encrypting sensitive metadata.
- Return status via RFC 7662 introspection; DB errors never turn into fake `active:true` or `active:false`.

**At the BFF:**

- Session cookie `__Host-session`, appropriate `Secure`, `HttpOnly`, `SameSite`, and CSRF defense.
- Raw refresh tokens **AEAD-encrypted** in the DB; wrapped DEKs managed via KMS.
- If raw access tokens must survive restarts, apply equivalent protection with proper TTLs.
- KMS identity granted only to BFF workload; per-record AAD binds tenant and purpose.
- Never leak raw tokens to browsers, logs, session cookies, or unnecessary queues.

**At the RS:**

- Receive Bearer tokens from the BFF over TLS.
- Introspect via trusted AS; check `active`, issuer, audience, scope, time, and ACLs.
- Short positive cache per policy, never exceeding `exp`.
- AS unavailable + cache miss → **do not grant access**.

### An API Request Crossing Boundaries

```text
Browser --session cookie--> BFF
BFF --load ciphertext--> DB
BFF --unwrap DEK--> KMS
BFF --decrypt access token--> BFF memory
BFF --Bearer access token over TLS--> Orders API
Orders API --introspection--> Authorization Server
Authorization Server --HMAC lookup--> Token store
Orders API --scope/audience/ACL decision--> response
```

**The BFF holding permission to decrypt tokens does not mean APIs can trust the BFF unconditionally.** Orders API still checks resource permissions. Conversely, **the RS verifying a token successfully does not mean the BFF session cookie is automatically secure**: the BFF must still defend against CSRF and session hijacking.

## 20. Common Mistakes

| Mistake | Why it's wrong | How to fix |
|---|---|---|
| “TDE is on so refresh token fields need no protection.” | DB queries can still return plaintext | Use field-level AEAD when threat model demands |
| “Tokens are encrypted so scope/audience aren't needed.” | Storage encryption does not grant API permissions | RS verifies tokens and policies |
| “Opaque tokens must be stored raw to introspect.” | Reference tokens can be looked up by fingerprint | Use HMAC lookup when recovery isn't needed |
| “Use hashing to store refresh tokens at BFF and unhash on refresh.” | Hashes are one-way and unrecoverable | BFF needs AEAD if original token must be retrieved |
| “Same DEK + AES-GCM nonce can be reused across records.” | Nonce reuse is dangerous | Guarantee nonce uniqueness per AEAD rules |
| “AES-CBC encrypts so no integrity check is needed.” | Fails to properly detect tampering | Prefer AEAD or sound authenticated encryption |
| “KMS key ID in DB lets any service decrypt.” | KMS rights are governed by IAM/policies | Least privilege, key separation |
| “Encrypting every column is safest.” | Forces every service to need decrypt, widening attack surface | Minimal metadata, controlled queries, targeted field encryption |
| “Changing KEK means DEK changed too.” | Rewrapping and re-encrypting are distinct operations | Design key hierarchy/versioning |
| “Rotate HMAC key then rehash records from old digests.” | Fingerprints are one-way | Dual lookup by version or wait for old tokens to expire |
| “Decryptable ciphertext means the token is still active.” | Revocation/exp are independent of encryption | RS/AS verify real validity |
| “Deleting the cookie on logout auto-revokes the access token.” | Cookies and token state are managed by different layers | Server session invalidation and AS revocation when needed |
| “Encrypting cache helps detect revocation quickly.” | Encryption does not freshen cached state | TTL/invalidation and replication tracking |
| “On KMS outage, allow unverified old tokens.” | Lacking fresh proof opens unauthorized access | Fail closed per context |
| “Encrypted tokens mean logging freely is safe.” | Logs can capture raw tokens before/after decrypt | Never collect secrets; redact end-to-end |
| “Same role owning keys and database still greatly reduces risk.” | Attackers read both ciphertext and keys | Separate permissions, KMS audits, and workload identity |

## 21. Encryption-at-Rest Implementation Checklist

- [ ] Inventoried all places holding **access tokens, refresh tokens, session IDs, metadata, cache copies, backups, and logs**.
- [ ] Distinguished needs for **equality lookup** from needs for **raw token recovery**.
- [ ] AS reference-token store considers HMAC fingerprints instead of storing plaintext bearer tokens.
- [ ] Opaque tokens are created by CSPRNG with high entropy; never use predictable IDs/timestamps.
- [ ] Fields needing raw token recovery are protected with **AEAD** and proper key management.
- [ ] No homegrown crypto primitives; use vetted libraries/SDKs and approved algorithms.
- [ ] Nonces/IVs generated per algorithm requirements, never reused under the same key.
- [ ] Authentication tags used and verified on decryption; reject whenever tags fail.
- [ ] AAD binds purpose, tenant, record ID, and schema version where suitable; unambiguous encoding.
- [ ] KMS/KEKs and DEKs have clear permissions and separation of purpose; never hardcode keys in repos/configs.
- [ ] Separate keys for HMAC lookup, AEAD token storage, signing, and sessions by purpose.
- [ ] Planned KEK rotation, DEK re-encryption/rewrapping, and HMAC lookup-key migration.
- [ ] DB TDE/volume encryption and backup encryption enabled properly; never rely on TDE to stop SQL reads.
- [ ] Sensitive metadata minimized, read-restricted, and selectively encrypted per threat model.
- [ ] BFF/session stores use cookies and server-side token protection; avoid putting raw refresh tokens into browsers unnecessarily.
- [ ] Caches/sessions/process memory, queues, tracing, and crash dumps do not retain secrets excessively.
- [ ] TTLs and cleanup aligned with `exp`, session/grant lifetimes, and retention policies.
- [ ] Logout/revocation updates AS/BFF state sources; measure RS detection lag via introspection caches.
- [ ] RS checks `active`, issuer, audience, scope, lifetime, and business permissions; never treats successful ciphertext decryption as an authorization decision.
- [ ] When DB/KMS/AS fails or token proof is lacking, paths **do not grant access** and classify errors properly.
- [ ] Audited KMS decrypts and metrics without logging raw bearer tokens, refresh tokens, secrets, or key material.
- [ ] Backup restore, key loss, key compromise, and crypto erasure drilled within clear boundaries.
- [ ] End-to-end tests cover encrypted data, swapped AAD/tenants, key rotation, expiry, revocation, and fail-closed behavior.

## 22. Required Test Suite

| # | Scenario | Expected result |
|---:|---|---|
| 1 | AS issues random opaque access token | Unguessable; fingerprint/record created per policy |
| 2 | AS only needs token lookup during introspection | No raw token stored in database |
| 3 | Compute HMAC with same token/key | Stable fingerprint for lookup |
| 4 | Compute HMAC with different key | Non-matching value under ordinary construction |
| 5 | Token absent from AS store and lookup succeeds | AS returns `active:false` per context |
| 6 | AS DB timeout | Never default `active:true` or `active:false`; report dependency error |
| 7 | BFF encrypts refresh token, DB-only read | Cannot recover plaintext without key |
| 8 | BFF has valid KMS permissions, matching AAD | Valid token decrypts properly |
| 9 | BFF lacks KMS permissions | Decryption denied, no plaintext exposed |
| 10 | Flip one byte of ciphertext | AEAD verification fails |
| 11 | Flip authentication tag | Decryption fails |
| 12 | Move tenant A ciphertext into tenant B record | AAD/permission check rejects |
| 13 | Mismatched AAD schema version | Decryption fails or follows explicit migration path |
| 14 | Reuse nonce under same DEK in safety test | Test/config detects or blocks reuse risk |
| 15 | BFF cannot reach KMS | No token emitted, returns dependency error, aborts business flow |
| 16 | KMS returns 429 | Bounded retry/backoff, never skips authentication |
| 17 | Rotate KEK while old records remain valid | Decrypts per transition policy/key version |
| 18 | Delete old key version before migration finishes | Test catches decrypt failure and demands recovery process |
| 19 | Rotate HMAC lookup key | Old tokens handled under right key version, not expecting rehash from old digests |
| 20 | Token record passed `exp` prior to TTL cleanup | AS/RS reject token |
| 21 | Revoked token whose ciphertext still remains in DB | AS returns inactive; record presence never implies active |
| 22 | BFF session revoked yet browser still sends cookie | BFF rejects immediately |
| 23 | Access token expires while BFF session remains alive | Refresh only through valid grant or reject |
| 24 | Introspection `active:true` yet missing required scope | RS does not grant access |
| 25 | Active token, valid scope, wrong audience | RS rejects |
| 26 | Active token, valid audience/scope, different tenant | RS rejects per authorization policy |
| 27 | RS introspection cache TTL expired and AS times out | Fail closed, never serve stale by default |
| 28 | RS positive cache unexpired while AS already revoked | Measure revocation detection window, never assume instant |
| 29 | SQL read query using account without KMS permissions | Raw refresh token unreadable when AEAD field is protected |
| 30 | Token endpoint/HTTP client logs | No `Authorization`, refresh/access tokens, or DEKs exposed |
| 31 | Exported token store snapshot/backup | Ciphertext protected, storage permissions and key separation verified |
| 32 | Restore backup with valid key version | Decrypts successfully under authorized test data |
| 33 | Restore DB while missing KMS key | Fail closed, clear error, never use plaintext fallback |
| 34 | KMS decrypt from unauthorized workload | Denied and emits audit event |
| 35 | DEK/secret cache past policy TTL | Keys/plaintext never used beyond configured limit |
| 36 | BFF attempts to send token to user-supplied endpoint URL | Refuses sending bearer token; uses configured destination only |
| 37 | Swap session ciphertext between different record IDs | AAD or policy blocks record swap |
| 38 | Token metadata includes unnecessary email/PII | Schema tests/linters block excess fields or enforce policy protections |
| 39 | Token leaked via logs despite encrypted DB | Incident response catches risk; encryption at rest never deemed sufficient alone |
| 40 | Attempt bypass on invalid AEAD tag | No path grants permissions or accesses protected resources |

The test suite must include **assertions of no side effects**: when decryption, introspection, or policy fails, do not call protected APIs with invalid credentials, do not write business state changes, and do not leak tokens in responses.

### Given–When–Then Integration Scenario

```text
Given:
  BFF holds a refresh-token record encrypted using AES-GCM
  AAD binds the record to tenant-A and session-238
  Only the orders-bff workload can request KMS decrypt

When:
  A different tenant attempts to use the encrypted record
  or the ciphertext is modified before decryption

Then:
  BFF refuses to decrypt/use the token
  No OAuth refresh request is sent
  No protected Orders API action is performed
  Security event is recorded without plaintext token
```

## 23. Self-Check Questions

**1. An AS stores opaque tokens as handles and only needs to compare them during introspection. Is storing encrypted original tokens mandatory?**

**Answer:** No. For high-entropy random tokens, the AS can store one-way fingerprints like HMAC-SHA-256 for lookup alongside metadata/status; storing decryptable raw copies is unnecessary.

**2. Why can't a BFF usually store only a hash of a refresh token?**

**Answer:** The BFF needs to recover the original refresh token to send to the AS token endpoint. One-way hashes cannot recover values; a securely recoverable storage scheme—typically AEAD with proper key management—is required.

**3. A database has TDE enabled. Does this stop a DB account with `SELECT` permissions from reading plaintext refresh tokens?**

**Answer:** Not by default. TDE protects data at the file/storage layer, whereas DB queries return plaintext. Field-level AEAD with keys external to the DB mitigates risks from DB read permissions alone.

**4. Why must AES-GCM control nonces?**

**Answer:** Reusing a nonce/IV with the same key in AES-GCM can break security. Nonces must be generated and managed strictly per library/standard rules, never reused under the same key.

**5. Does AAD need to be kept secret, and how does it help in a multi-tenant token store?**

**Answer:** AAD does not need secrecy; it is authenticated alongside ciphertext. Binding tenant/record ID/purpose into AAD detects ciphertext swapped into another context when decrypted properly. Separate tenant/session authorization checks are still necessary.

**6. A system rotates its HMAC lookup key without storing raw opaque tokens. Can new fingerprints be computed solely from old fingerprints?**

**Answer:** No. One-way fingerprints do not allow token recovery; versioned dual lookups, waiting for old tokens to expire, or pre-designed migration approaches are needed.

**7. The BFF successfully decrypts an access token. May the Orders API skip introspection?**

**Answer:** Not simply because decryption succeeded. The RS must still verify the token via the AS/trusted mechanism, checking issuer, audience, scope, lifetime, revocation, and business permissions.

**8. The AS revoked a token, yet the RS still caches `active:true` for 20 seconds. Does encrypting the cache make the RS detect revocation immediately?**

**Answer:** No. Encryption protects stored copies; it does not refresh state. TTL/invalidation and consistency matching revocation goals are required.

**9. When KMS is unavailable, may raw refresh tokens be served from a debug copy to maintain uptime?**

**Answer:** No. Plaintext debug copies are vulnerabilities; handle service failures cleanly and never grant access or refresh without valid credentials, absent an explicitly designed secure recovery path.

**10. Does deleting the current KMS key guarantee erasing all encrypted token data?**

**Answer:** Not necessarily if key versions/backups/cached DEKs/plaintext remain, or if data is copied elsewhere. Crypto erasure must verify the entire key hierarchy, copies, and retention.

## Remember

**Encryption at rest is one part of OAuth token lifecycle protection, not an authentication or authorization mechanism.** For **opaque reference tokens**, the AS usually only needs **HMAC fingerprints for lookup**, without storing raw bearer tokens. For **BFFs/confidential clients** that must recover access/refresh tokens, use **authenticated AEAD**, keys managed via **KMS/HSM** when appropriate, AAD binding the right tenant/record, and controlled rotation procedures.

Protect all **databases, caches, process memory, backups, logs, and telemetry**; restrict decrypt rights per workload, and never reuse one key for every purpose. **TDE does not replace field encryption**, and **successful encryption/decryption does not prove a token is still active**. Resource Servers must still verify opaque tokens via introspection when needed, checking scope, audience, lifetime, revocation, and resource permissions. When lacking data, keys, or the AS to verify, **fail closed** instead of defaulting to granting access.

**References:** [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068); [NIST SP 800-38D — Galois/Counter Mode (GCM)](https://csrc.nist.gov/pubs/sp/800/38/d/final); [NIST SP 800-57 Part 1 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final); [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html); [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html).
