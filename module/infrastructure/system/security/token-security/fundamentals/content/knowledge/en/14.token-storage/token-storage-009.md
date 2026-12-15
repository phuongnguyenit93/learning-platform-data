# Encrypting Tokens at Rest

## Learning Objectives

After this lesson, you will be able to:

- Explain what **encryption at rest** for tokens protects, under which threat models, and why it **does not replace** TLS, JWT validation, access control, or token revocation.
- Distinguish **reversible encryption**, **one-way hashing**, **HMAC/token fingerprints**, **JWS**, **JWE**, and full-disk or database encryption.
- Design storage for **access tokens** and especially **refresh tokens** using **AEAD**, securely managed keys, and **envelope encryption/KMS**.
- Understand key **AES-GCM** constraints: protected keys, **never reusing a nonce/IV with the same key**, authentication tags, and **AAD**.
- Build workflows for issuance, encryption, minimal decryption, key rotation, refresh token rotation handling, deletion/revocation, and protecting backups/logs.
- Determine when **storing only a token hash** is better than storing ciphertext, and test common failure scenarios.

## 1. Why Must Tokens Be Protected Even When Not on the Network?

In systems using OAuth 2.0/OpenID Connect (OIDC), tokens pass through several states:

~~~text
Authorization Server issues token
    -> client receives over TLS
    -> client stores in memory or storage
    -> client retrieves to call API or token endpoint
    -> token is replaced, revoked, or expires
    -> stale data is cleaned up per policy
~~~

**TLS protects tokens while in transit over a verified connection.** Once a request arrives at its destination, however, tokens may end up in databases, files, backups, Redis, crash dumps, or snapshots. Those locations are not automatically protected at rest by TLS.

Consider a Backend-for-Frontend (BFF) storing a refresh token to sustain a session:

~~~text
session_id    = "session-92"
user_id       = "user-42"
refresh_token = "EXAMPLE_REFRESH_TOKEN_VALUE"
~~~

This is synthetic data. If the database or a backup is exfiltrated without authorization, whoever obtains **`refresh_token`** can attempt sending it to the token endpoint to mint fresh access tokens, as long as the token remains valid and client/sender constraints do not block it.

**Encryption at rest** transforms the token value into ciphertext. Someone who reads only the ciphertext without **permission to use the decryption key** faces an additional barrier before abusing the credential.

Conversely, if an attacker already compromised the backend and holds permission to call KMS decrypt, encryption at rest alone may **not suffice** to prevent token use. Therefore, the central questions are **who can obtain the key, who is allowed to call decrypt, and where plaintext appears?**

> Encryption at rest is one layer in a token security model, not proof that tokens cannot be stolen.

## 2. Token Classification and Storage Needs

| Data | Purpose | Needs Persistent Storage? | Risk If Plaintext Leaks |
| --- | --- | --- | --- |
| **Access token (AT)** | Calls Resource Server per audience/scope. | Usually only short-lived caching; architecture-dependent. | Can be used to attempt API calls while unexpired. |
| **Refresh token (RT)** | Sent to token endpoint to mint new ATs. | May be needed across restarts if AS issues RTs. | Can be used to continue minting new tokens. |
| **ID token (OIDC)** | Client verifies End-User authentication info. | Only if genuinely needed; avoid retaining unnecessary personal claims. | Claims leakage or misuse for wrong purpose. |
| **Authorization code** | Short-lived credential to exchange for tokens, typically single-use. | Should never be stored long-term. | May be swapped improperly without PKCE and proper bindings. |
| **Session cookie/ID** | Links browser to application session. | Depends on session model. | Session hijacking or unauthorized requests. |
| **Client secret/private key** | Authenticates confidential client/signs proofs. | Yes, requires dedicated secret vault and key management. | Client impersonation or key misuse. |

The goal is not to **encrypt everything at any cost**. If an app does not need to persist an AT after use, **not storing it** can be safer than encrypting it.

Before storing an RT, check whether the client truly needs one. For example, with **`client_credentials`**, a client can request fresh ATs with its own credentials; RFC 6749 states an AS **SHOULD NOT** include an RT in responses for that grant.

## 3. Threat Model: Where Does At-Rest Encryption Help?

A control is only effective if you understand what privileges an adversary holds.

| Scenario | Does Token Encryption at Rest Help? | What Still Needs Protection |
| --- | --- | --- |
| Attacker downloads DB containing only ciphertext. | **Yes**, when keys stay separate and uncompromised. | KMS, decrypt permissions, backups, logs. |
| Backup file leaks while KMS controls encryption keys separately. | **Can significantly reduce damage**. | Backup keys, restore permissions, retention. |
| User has DB read access without decrypt permissions. | **Yes**, if permissions are genuinely separated. | Decryption API access and temporary data. |
| SQL injection extracts only ciphertext columns. | **Reduces credential extraction risk** if keys aren't extracted. | SQLi, DB authorization, other leak paths. |
| Backend compromised with DB read and KMS decrypt rights. | **Insufficient**. | Least privilege, workload identity, egress, monitoring, revocation. |
| XSS in SPA where script can call RT decryption function. | **Does not guarantee defense**. | XSS prevention, BFF, sender-constraining, shorter lifetimes. |
| Plaintext token written to access logs. | **No**, unless logs share equivalent protection. | Redaction, log retention/access. |
| Token sniffed over plain HTTP. | **No**. | HTTPS/TLS for all token-carrying connections. |

Three states must be distinguished:

1. **At rest:** token sits in a DB, file, backup, snapshot, queue, or durable cache.
2. **In transit:** token travels across networks between client, Authorization Server (AS), Resource Server (RS), and proxies.
3. **In use:** token is decrypted in memory or placed in legitimate HTTP requests.

Encryption at rest primarily addresses the first state, though certain architectures protect data across multiple layers.

## 4. Encryption, Hashing, JWT Signatures, and TLS Differ

| Technique | Recovers Original Token? | Primary Purpose |
| --- | --- | --- |
| **AES-GCM / AEAD** | Yes, with the right key. | Confidentiality and integrity for data that must be reused. |
| **SHA-256/HMAC** | Not a decryption mechanism. | Matching credentials when the original value never needs recovery. |
| **JWS (signed JWT)** | Payload contents usually remain readable. | Verifying token integrity and issuer authenticity. |
| **JWE** | Decryptable using keys per profile. | Keeping token contents confidential. |
| **TLS/HTTPS** | Data decrypted at connection endpoints. | Protecting transport and authenticating endpoints. |
| **Full-disk encryption** | Yes, once the machine unlocks the disk. | Reducing exposure of physical disk copies/drives. |
| **Transparent Database Encryption (TDE)** | DB engine can read data while running. | Protecting DB/log files on storage media; does not automatically stop SQL SELECT readers. |

**A signed JWT is not an encrypted token.** Anyone with a copy of a JWS-format JWT can normally read its payload claims without the signing key. Signing lets the RS detect unauthorized edits; it does not keep the bearer token value secret.

**JWE** can keep token claims confidential, yet cannot fix malicious code on a client authorized to decrypt or use the token. Whether encrypted or signed, the RS must still validate **issuer, audience, exp/nbf, scope, and resource permissions**.

## 5. Do Not Store What You Do Not Need to Store

A common design mistake is saving every AT to a database "for easy lookup," even when the backend only needs the AT within a single request.

Ask:

- Can the AT live only in **memory** until the request finishes or the token expires?
- Can a BFF keep raw OAuth tokens out of the browser entirely?
- Does the RT truly need persistence across server restarts?
- Can the browser store only an **opaque session reference** instead of an RT?
- Can automation use workload credentials with short-lived ATs instead of personal session RTs?
- Can copies in logs, backups, snapshots, and caches be eliminated?

**Data minimization comes before encryption:** if a copy of a credential does not exist, that copy cannot be stolen.

## 6. When Decryption Is Needed: Use AEAD Instead of Rolling Your Own Crypto

An OAuth client/BFF must send the exact RT back to the token endpoint. If persisted, it usually needs **reversible encryption**. The standard choice is **Authenticated Encryption with Associated Data (AEAD)** via a vetted cryptographic library.

**AES-GCM** components:

- **K – encryption key:** securely managed secret key.
- **Nonce/IV:** unique value per encryption under the same key.
- **P – plaintext:** original token.
- **AAD – associated authenticated data:** integrity-protected metadata that is not encrypted.
- **C – ciphertext:** encrypted output.
- **Tag:** authentication proof detecting tampering with ciphertext, nonce, or AAD.

A stored record might look like:

~~~text
cipher_version     = 1
key_id             = "kek-2026-07"
nonce              = <12 bytes>
ciphertext         = <encrypted token bytes>
authentication_tag = <tag bytes>
aad_context        = <metadata from trusted server context>
~~~

This is an **illustrative** model, not a mandatory wire format. Many libraries return ciphertext and tag concatenated in one byte array.

### 6.1 Nonces Must Never Repeat Under the Same Key

With GCM, **reusing a nonce/IV under the same key** can severely break both confidentiality and integrity.

Nonce patterns never to use:

~~~text
nonce = 000000000000
nonce = hash(userId)        // Fixed per user
nonce = currentUnixSecond  // Multiple encryptions per second collide
nonce = "fixed-nonce"       // Hardcoded
~~~

An illustrative approach is a **96-bit IV generated randomly via SecureRandom**, while bounding total encryptions per DEK and managing collision risk. High-volume systems may need **guaranteed-uniqueness strategies** (e.g., structured partitioning/counters) or DEK rotation within GCM limits.

**Nonces do not need to be secret**, yet must satisfy uniqueness per key. Never assume "random nonce" equals zero collision probability if you encrypt too many times under one key.

### 6.2 Authentication Tags Must Always Be Verified

If an attacker alters ciphertext, nonce, or AAD, decryption must **fail** when the authentication tag is invalid.

Never:

- Ignore authentication failures and consume untrusted plaintext.
- Try "recovering" by skipping tag checks or falling back to decryption without verification.
- Use unauthenticated encryption assuming ciphertext cannot be modified intentionally.
- Return unauthenticated decrypted output to business logic.

A core property of AEAD is **confidentiality + integrity**, assuming valid cryptographic assumptions and correct usage.

### 6.3 AAD Binds the Token to Its Context

Example per-session AAD:

~~~text
purpose    = "oauth-refresh-token"
issuer     = "https://identity.example.test"
client_id  = "dashboard-bff"
session_id = "session-92"
tenant_id  = "tenant-blue"   // When tenant is a stable context
version    = 1
~~~

If an attacker copies session A's RT ciphertext into session B's record, decryption with B's AAD will fail due to tag mismatch.

Notes:

- AAD is **not encrypted**—avoid putting unnecessary personal data inside it.
- AAD must be built from **trusted server context**, never freely from client request parameters.
- Use a deterministic AAD serialization format so encoding/field order never diverges between encrypt and decrypt.
- If bound metadata must change, plan an explicit migration/re-encryption workflow.
- AAD does not replace authorization checks prior to calling decrypt.

## 7. Envelope Encryption: Separating Keys from Data

**Encrypting tokens and storing the key right beside the ciphertext in the same DB** severely weakens protection if the DB is dumped.

**Envelope encryption** separates keys:

- **DEK – Data Encryption Key:** encrypts token data with AES-GCM.
- **KEK – Key Encryption Key:** key inside a KMS/HSM managing wrapping/unwrapping of DEKs or performing equivalent operations.

~~~mermaid
sequenceDiagram
    participant App as Token Manager
    participant KMS as KMS / HSM
    participant DB as Encrypted Token Store
    participant AS as Authorization Server

    App->>KMS: Request fresh DEK per workload permissions
    KMS-->>App: Ephemeral DEK + encrypted DEK
    App->>App: AES-GCM encrypt RT with nonce and AAD
    App->>DB: Store ciphertext, nonce, tag, encrypted DEK, version
    Note over App: Never log RT/DEK
    App->>DB: Read record when refresh needed
    DB-->>App: Ciphertext, metadata, encrypted DEK
    App->>KMS: Unwrap DEK per granted permissions
    KMS-->>App: Ephemeral DEK in temporary context
    App->>App: Verify tag and decrypt RT
    App->>AS: HTTPS POST /token with RT and client binding
    AS-->>App: New AT (+ new RT if AS rotates)
    App->>App: Encrypt new RT with fresh nonce
    App->>DB: Replace by generation
~~~

Depending on the KMS, an app can either encrypt small payloads directly via KMS APIs or use the KMS to protect DEKs. Choose per service limits and contracts; you do not necessarily need a KMS RPC on every request.

### Separating KMS and Database Permissions

| Permission | Who Should Hold It | Risk If Over-Granted |
|---|---|---|
| Read ciphertext | Token manager and workloads that genuinely need it. | Bulk data exfiltration. |
| Call KMS decrypt/unwrap | Workloads authorized to use RTs. | Enables bulk decryption if combined with DB reads. |
| Modify/delete RT records | Token manager and controlled revocation flows. | Session mixing, clobbering new RTs, breaking rotation. |
| Rotate/disable KEK | Key administrators under strict change controls. | Loss of decryption capability or altered trust boundaries. |
| View KMS audit logs | Security/operations under least privilege. | Exposing operational metadata or sensitive identifiers. |

Never grant decrypt permissions to every service simply because they share a Kubernetes cluster or VPC. Workload identity and KMS policies must be scoped by **service, environment, and purpose**.

### Is Storage-Level Encryption Alone Enough?

**TDE/disk encryption** helps when physical disks or DB files are stolen, yet anyone permitted to query the DB normally sees decrypted contents served by the DB engine. To separate DB-read access from RT usage, **application-layer encryption with an independent KMS** typically provides stronger isolation.

Stacking encryption layers adds real value only when **distinct key and permission boundaries** exist.

## 8. Designing a Token Store Schema

Reference model for a backend/BFF:

~~~text
OAuthSessionToken
    id                   UUID, primary key
    session_id           opaque session reference
    principal_id         trusted internal principal
    issuer_id            trusted AS identifier
    client_id            registered OAuth client
    tenant_id            tenant context if relevant
    token_kind           REFRESH_TOKEN
    cipher_version       1
    key_id               "kek-2026-07"
    encrypted_dek        byte[]
    nonce                byte[12]
    ciphertext_and_tag   byte[]
    generation           integer
    expires_at           timestamp when known and trustworthy
    status               ACTIVE | REVOKED | EXPIRED
    last_rotated_at      timestamp
~~~

This is a **conceptual schema**, not a mandatory OAuth specification.

- **Index by session ID:** avoid decrypting every RT just to locate a session.
- **Bind identity:** issuer/client/session/user/tenant must match the verified context.
- **Version everything:** record `key_id` and `cipher_version` for migrations/rotations.
- **Never store plaintext keys alongside records:** `encrypted_dek` may live beside ciphertext, while the KEK stays in an independent key service.
- **Never keep a parallel plaintext RT column:** purge legacy data during migrations.
- **Never treat local `ACTIVE` status as proof the AS still accepts the RT.** The AS is authoritative for RT validity.
- **Define retention:** expired/revoked records must be purged per policy, including copies and backups.

**`expires_at`** must never be guessed by parsing an opaque RT if the AS provides no contract for it.

## 9. When Is Storing a Hash/HMAC Better Than Storing Ciphertext?

Two distinct roles exist:

**A. An OAuth client/BFF holds an RT issued by an Authorization Server.** The client must send the **original RT** back to the token endpoint. For bearer-string RTs, the client generally must be able to **recover the plaintext**, making reversible encryption appropriate.

**B. An Authorization Server tracks an RT it issued itself.** The AS receives an RT from a client and verifies it against issued credentials. Because a high-entropy random RT does not need plaintext recovery on the AS, the AS can store a **hash/HMAC** as a lookup digest instead of decryptable RTs.

~~~text
OAuth Client / BFF:
    store ciphertext(RT)
    -> decrypt -> original RT -> POST /token

Authorization Server:
    store lookup_fingerprint(RT)
    -> receive RT -> compute fingerprint -> lookup
~~~

Example AS fingerprint:

~~~text
lookup_key = HMAC_SHA256(server_secret_lookup_key, raw_refresh_token)
store lookup_key, grant_id, client_id, expires_at, status
~~~

This is an implementation pattern, not a mandatory protocol format.

### SHA-256 vs. HMAC

For sufficiently high-entropy random tokens, **SHA-256** works as a one-way fingerprint because guessing the input to invert the hash is infeasible. **HMAC-SHA-256** incorporates a server secret into the fingerprint, helpful in threat models where the DB leaks while the HMAC key stays isolated.

With HMAC, protect the key as a secret; key rotation affects lookups, requiring a key versioning/migration strategy. Never embed raw RTs inside fingerprint names in logs.

**User-chosen passwords** have low entropy and require dedicated salted/cost-tuned password hashing; never blindly apply "SHA-256 is enough" to passwords. **RTs must be generated by the AS with strong entropy**, never predictable user-chosen strings.

### Can an OAuth Client Refresh If It Only Stores a Hash?

Normally **no**, if the AS requires the exact original RT. A hash cannot be decrypted back into the RT. Store hashes instead of recoverable RTs only if a custom protocol/profile explicitly defines an alternative mechanism.

## 10. Java Example: AES-GCM Protecting a Token String

This snippet illustrates **the encryption/decryption layer**. It **does not implement KMS integration, OAuth flows, DB schemas, policies, or production key rotation**. Keys are passed in as `SecretKey` from external key management; never hardcode keys in source code.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Base64;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class TokenAtRestCrypto {
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final SecureRandom RANDOM = new SecureRandom();

    public record EncryptedToken(
            String nonceBase64,
            String cipherAndTagBase64) {}

    public static EncryptedToken encrypt(
            String rawToken, SecretKey dek, String trustedContext
    ) throws Exception {
        byte[] nonce = new byte[NONCE_BYTES];
        RANDOM.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.ENCRYPT_MODE, dek,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(
                trustedContext.getBytes(StandardCharsets.UTF_8));

        byte[] ciphertextAndTag = cipher.doFinal(
                rawToken.getBytes(StandardCharsets.UTF_8));

        return new EncryptedToken(
                Base64.getEncoder().encodeToString(nonce),
                Base64.getEncoder().encodeToString(ciphertextAndTag));
    }

    public static String decrypt(
            EncryptedToken record, SecretKey dek, String trustedContext
    ) throws Exception {
        byte[] nonce = Base64.getDecoder().decode(
                record.nonceBase64());
        if (nonce.length != NONCE_BYTES) {
            throw new IllegalArgumentException("Invalid nonce length");
        }

        byte[] ciphertextAndTag = Base64.getDecoder().decode(
                record.cipherAndTagBase64());

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.DECRYPT_MODE, dek,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(
                trustedContext.getBytes(StandardCharsets.UTF_8));

        // doFinal must reject if the authentication tag is invalid.
        byte[] plaintext = cipher.doFinal(ciphertextAndTag);
        return new String(plaintext, StandardCharsets.UTF_8);
    }

    private TokenAtRestCrypto() {}
}
~~~

### Key Limitations When Moving to Production Code

1. **Nonce:** the example uses a 96-bit random IV for clarity. Under high encryption volumes with the same DEK, enforce count limits/rotation or deterministic uniqueness strategies per GCM rules; never treat SecureRandom as zero collision probability.
2. **Key management:** DEKs must be generated and distributed securely via KMS/HSM/secret manager, never kept plaintext in the DB or source code.
3. **AAD:** `trustedContext` must derive from verified server data in canonical encoding; never trust external request strings.
4. **Integrity:** tag verification failures must fail decryption; never fall back to an unauthenticated cipher.
5. **Memory:** `String` and `byte[]` copies can linger in the JVM longer than expected; `String` is used here for readability. Minimize plaintext lifetime and prevent token dumps/logging.
6. **Transport:** decrypted RTs must go only over TLS to the matching issuer's token endpoint with proper client authentication/binding.
7. **Authorization:** only callers permitted to manage that session may request decryption.
8. **Versioning:** persist `key_id`, `cipher_version`, AAD version, and needed metadata alongside ciphertext.

**Never use this illustrative snippet in place of a full production KMS/policy system.**

## 11. Decrypt Minimally and Prevent Plaintext Copies

A frequent mistake: the RT is encrypted properly in the DB, yet logged right after decryption:

~~~text
[DEBUG] Sending refresh request:
    refresh_token=EXAMPLE_REAL_REFRESH_TOKEN
~~~

Or the AS response gets dumped:

~~~text
[INFO] Token endpoint response:
    access_token=...
    refresh_token=...
~~~

These copies **receive zero protection from ciphertext DB columns**.

Check:

- Do HTTP client loggers, reverse proxies, gateways, or service meshes log request bodies/headers?
- Do exception handlers print RTs, client secrets, keys, or token responses?
- Do tracing spans, APM, or analytics capture Authorization headers or token endpoint bodies?
- Do temporary caches, queues, or retry jobs store plaintext RTs?
- Are crash reports and heap dumps access-controlled with safe retention?
- Is there any debug endpoint returning decrypted RTs to the frontend?

Decrypt **only when genuinely needed**, inside a dedicated token-manager component. Never decrypt RTs just to display them in an admin dashboard.

### Can an RT Be Wiped Completely from the Java Heap?

Application-controlled `byte[]` arrays can be zeroed after use, yet immutable Java `String`s and GC/JVM internals can retain copies. Never promise that setting a variable to `null` erases all heap traces. Short lifetimes, avoiding copies, restricting heap dumps, and protecting memory access remain essential.

## 12. Key Rotation Differs from Refresh Token Rotation

| Operation | What Changes? | Who Executes It? | What It Cannot Do Alone |
|---|---|---|---|
| **KEK/DEK rotation** | Keys protecting data at rest. | KMS/token manager/operations. | Does not invalidate plaintext RT copies already stolen. |
| **RT rotation** | AS issues a new RT and invalidates the old RT per profile. | Authorization Server and OAuth client. | Does not rotate DB encryption keys. |
| **Token revocation** | Invalidates RT/AT per AS/RS and profile. | AS or corresponding state store. | Does not purge all ciphertexts/backups. |
| **Logout** | Ends application/IdP session per design. | Client/BFF/AS. | Does not guarantee all access JWTs stop working immediately. |

Example:

~~~text
BFF stores ciphertext(RT-1) encrypted with DEK-7.
AS rotates RT-1 -> RT-2.
BFF encrypts RT-2 and updates the record.

Later, security rotates KEK-A -> KEK-B.
BFF can rewrap DEK-7 under KEK-B.
RT-2 itself does not change when KEK rotates.
~~~

If a DEK or plaintext RT was compromised, **rewrapping alone** may be insufficient. Evaluate **re-encrypting under a new DEK** and/or **revoking the RT at the AS**.

### Key Rotation Plan

- Store **`key_id`/version** on every record.
- Support decrypting records encrypted under older keys during a controlled migration window.
- Write all new records with the active key.
- Rewrap DEKs or re-encrypt old records with checkpoints and testing.
- Monitor remaining record counts on legacy keys.
- Disable/delete old keys only after no live data/backups need them for decryption, or under an intentional crypto-shredding procedure.
- Rehearse restores and test KMS downtime.

Never create a **hardcoded fallback key** to work around KMS errors in production.

## 13. Refresh Token Rotation and Consistency in Encrypted Stores

~~~mermaid
sequenceDiagram
    participant M as Token Manager
    participant DB as Encrypted Store
    participant AS as Authorization Server

    M->>DB: Load generation-1 RT ciphertext
    DB-->>M: ciphertext, nonce, key version, generation=1
    M->>M: Authorize session and decrypt RT-1
    M->>AS: HTTPS POST /token with RT-1
    AS->>AS: Validate and invalidate RT-1 per policy
    AS-->>M: AT-2 + RT-2 on rotation
    M->>M: Encrypt RT-2 with fresh nonce
    M->>DB: CAS generation=1 -> generation=2
    DB-->>M: Commit updated record
    Note over M,DB: Subsequent refresh uses RT-2
~~~

**CAS (compare-and-swap)** or optimistic locking prevents an older request from overwriting a newer RT. However:

- Single-process mutexes do not synchronize across multiple backend instances; distributed locks or a centralized token manager may be needed.
- If the AS rotated successfully yet the response was lost, the client cannot guess the new RT. Retrying the old RT may trigger reuse detection; follow AS policy.
- If writing the new ciphertext fails after the AS rotated, the old RT may no longer work; use valid recovery or prompt re-login.
- Local generation numbers are synchronization metadata and **do not replace RT family state at the AS**.
- Hold plaintext RTs only for the duration of the refresh call; never keep copies in queues/logs.

Encryption and rotation must operate together inside session lifecycle management.

## 14. Multi-Tenancy: Encryption Does Not Prevent Fetching the Wrong RT

Suppose a token manager stores:

~~~text
tenant-blue  -> user-42 -> ciphertext(RT-A)
tenant-green -> user-91 -> ciphertext(RT-B)
~~~

If an endpoint accepts an arbitrary client-supplied **`record_id`** and decrypts whatever record matches, user-42 could request user-91's record. Even properly encrypted tokens leak if an authorized service decrypts the wrong record for the caller.

Requirements:

1. Query using **trusted session/principal/tenant bindings**, never raw client-supplied record IDs alone.
2. Enforce authorization **before** decrypting or calling KMS.
3. Use appropriate AAD binding ciphertext to session, issuer, client, and stable context.
4. Send RTs only to the registered issuer/client's token endpoint; never take destination URLs from request input.
5. Scope KMS access by workload and consider per-tenant key isolation for higher-risk tiers.
6. Audit decryption events with necessary metadata without storing plaintext tokens.

**AAD verifies contextual integrity; it does not replace business authorization checks or IDOR prevention.**

## 15. Browsers: Does Encrypting Tokens in localStorage Stop XSS?

An SPA might try:

~~~text
localStorage["refresh_token"] = AES_GCM_encrypt(RT, key)
JavaScript bundle holds key or can call decrypt(key, ciphertext)
~~~

If same-origin XSS runs and can access the key or decryption function, it can recover the RT or trigger refreshes inside the active session. **Ciphertext and keys living in the same script context** generally do not create an independent security boundary.

| Mechanism | Benefit | Limitation |
|---|---|---|
| **Memory** | Reduces persistent retention across reloads. | Runtime XSS can still invoke app functions. |
| **localStorage/sessionStorage** | Easy to use. | Same-origin scripts can read stored data. |
| **IndexedDB** | Persistent, supports structured data. | Same-origin JS can access per app privileges. |
| **WebCrypto non-extractable key** | Reduces exporting raw key via standard APIs. | Malicious code can still invoke crypto ops permitted to the origin. |
| **HttpOnly cookie + BFF** | OAuth RTs stay server-side, out of direct JS cookie/RT reading. | Still needs CSRF/XSS defenses, session protection, and backend authz. |

**Client-side browser encryption does not make an XSS-compromised JavaScript environment trustworthy.**

For web apps with backends, a **BFF** keeping RTs in a server-side encrypted token store while the browser holds a **`Secure, HttpOnly, SameSite`** session cookie is well worth considering. `HttpOnly` blocks direct cookie reads, while XSS calling session APIs and CSRF must still be addressed separately.

## 16. Mobile/Desktop: Relying on OS Key Protection Mechanisms

### Mobile

**iOS Keychain** and **Android Keystore** provide mechanisms to protect credentials or keys:

- On iOS, apps can store RTs in Keychain with appropriate accessibility/access control; explicitly decide backup/sync behavior.
- On Android, Keystore primarily protects **keys**; RTs are typically encrypted with those keys and stored as ciphertext in appropriate app-private storage. Never assume Keystore is a general table for storing raw RT strings directly.
- Secure Enclave/TEE/StrongBox can offer hardware backing depending on device and configuration.
- Root/jailbreak/malware or runtime compromise remains a risk because the legitimate app must be able to use the RT.
- When sender-constraining uses device keys, protect those keys and design recovery on device loss/replacement.

### Desktop/CLI

Prefer OS credential stores whenever available:

- Windows Credential Manager/DPAPI.
- macOS Keychain.
- Appropriate Keyring/Secret Service on Linux.

Never treat `.env` files, JSON configs, shell history, or default-permission home directories as secret vaults. For CI/CD, use workload identity/client credentials rather than storing personal session RTs in artifacts.

### Backup and Restore

An RT encrypted with a device-local key will fail to decrypt if restored to a new machine. That is often the desired security property, provided a clear re-login flow exists. Never copy both ciphertext and keys across devices if policy binds tokens to a single device.

## 17. Backups, Replicas, Snapshots, and Recovery

| Storage / Copy | Risk | Mitigation |
|---|---|---|
| **Database backups** | Can retain ciphertext, metadata, or legacy plaintext from past migrations. | Encrypt backups, restrict access, enforce retention/purging per policy. |
| **VM/container/volume snapshots** | Caches, temp files, even memory containing credentials. | Restrict snapshots, encrypt, and bound retention. |
| **Read replicas** | Data reaches infrastructure with different operators. | Isolate privileges, audit, protect transport. |
| **Redis/caches** | RTs stored plaintext for "optimization." | Bound TTLs, restrict permissions, avoid plaintext or encrypt per policy. |
| **Queues/workers** | Jobs carry raw RTs across services. | Pass controlled references or ciphertext; minimize places holding credentials. |
| **Logs/APM/traces** | Plaintext tokens leak into telemetry. | Redact before emission; test for credential absence. |
| **Key backups** | Losing keys breaks decryption; leaking keys weakens ciphertext. | KMS/HSM disaster recovery, separated duties, and auditing. |

An often overlooked DR trap: restoring an old DB backup after **the KEK version wrapping its DEKs was already deleted**. Even valid backups become undecryptable. Balance key retention for recovery against retention limits and secret-deletion requirements.

**Deleting live ciphertext does not erase copies inside backups.** Crypto-shredding (destroying required keys) can render old ciphertext undecryptable if no key copies remain, though it can impact multiple records sharing a key. Furthermore, **deleting local ciphertext does not revoke the RT at the AS**.

## 18. Incident Response: Ciphertext Leak vs. Plaintext Leak

**Scenario A — Only ciphertext leaked; KMS keys uncompromised**

- Assess AEAD parameters, nonce policy, AAD, access controls, and scope of the DB dump.
- Check KMS audit logs for anomalous decryption calls.
- Consider key rotation and token revocation per risk policy without assuming all RTs leaked in plaintext.

**Scenario B — Ciphertext leaked alongside DEKs or unwrap permissions**

- Treat affected RTs as potentially recoverable.
- Revoke affected RTs/grants/sessions at the AS; assess already-issued ATs.
- Re-encrypt under new DEKs and rotate/disable compromised key permissions.
- Audit decryption logs and token-endpoint activity.

**Scenario C — Plaintext RTs leaked in logs**

- **Key rotation does not invalidate plaintext RT copies in logs.**
- Revoke RTs/sessions; evaluate token families and reuse detection.
- Restrict/purge logs, fix root cause, enforce redaction, and add regression tests.

**Scenario D — KMS unavailable**

- Never hand ciphertext to clients as tokens or enable "temporary unencrypted mode."
- Fail safely per policy by returning errors or requiring re-login.
- Restore KMS via DR runbooks; never hardcode fallback keys.

## 19. Security Testing for At-Rest Token Encryption

Testing only **encrypt then decrypt** is insufficient.

| Test | Scenario | Expected Outcome |
|---|---|---|
| Round-trip | Encrypt synthetic RT and decrypt with right key/AAD. | Recovers exact synthetic RT. |
| Tampered ciphertext | Flip a byte in ciphertext or tag. | AEAD auth fails; returns no plaintext. |
| Wrong key | Use an incorrect DEK. | Decryption fails. |
| Wrong AAD | Alter session/issuer/client in AAD. | Tag check fails. |
| Invalid nonce | Missing or wrong-length nonce. | Schema rejected; never guesses nonce. |
| Nonce uniqueness | Encrypt many records under same key. | Zero nonce reuse; stays within operational bounds. |
| Key rotation | Read record encrypted under older key version. | Works only within allowed migration window; migrates safely. |
| Disabled key | KMS denies unwrap. | Controlled failure; no hardcoded default fallback. |
| DB-only breach | Attacker holds ciphertext without KMS access. | Cannot extract plaintext from DB dump alone. |
| Wrong tenant | User A tries decrypting User B's record. | Rejected **before decryption**. |
| Concurrent refresh | Two requests race to save new RT. | Generation/CAS blocks old RT from overwriting new RT. |
| Lost refresh response | AS rotated successfully, response lost. | No infinite old-RT retries; recovers per AS policy. |
| KMS outage | KMS unresponsive. | Never authorizes or leaks tokens via fallback. |
| Log leak | Refresh/error/debug flows cross multiple layers. | Zero RT/AT/secrets in logs/traces. |
| Backup restore | Restore ciphertext with compatible key version. | Restores via audited procedure with proper permissions. |
| Revoked RT | RT decrypts cleanly yet AS already revoked it. | Refresh rejected; decryption does not prove RT validity. |
| Wrong audience | Refreshed AT has wrong API `aud`. | Resource Server rejects per policy. |

### Testing That AAD Stops Cross-Session Ciphertext Swapping

~~~text
1. Generate a synthetic RT.
2. Encrypt under DEK-A with session-blue AAD.
3. Store ciphertext in test DB.
4. Copy exact ciphertext into session-green record.
5. Call decrypt with session-green AAD.

Expected: invalid authentication tag; no plaintext RT returned.
~~~

This test verifies **AAD binding** at the crypto layer; keep separate tests proving a tenant-green user cannot even trigger decryption on a tenant-blue record.

In Java, use test frameworks with real assertions rather than Java **`assert`** statements that can be disabled via JVM flags. Also verify that untrusted record data cannot arbitrarily select cipher or key versions.

## 20. Case Exercises

**Exercise 1 — Encryption with key sitting in the DB.** A backend stores ciphertext and the AES key in two columns of the same table. If a DB dump leaks, are tokens well protected?

**Analysis:** There is little practical boundary because whoever steals the DB also gets the key. Separate keys into KMS/secret manager with independent access controls.

**Exercise 2 — Signed JWT.** A backend writes raw JWS access tokens into a session table claiming JWT signatures count as encryption.

**Analysis:** False. Signatures do not hide payloads, and copied bearer tokens remain usable. Avoid storing unnecessarily, or protect properly at rest.

**Exercise 3 — DB SELECT access, no KMS decrypt.** An outsider obtains ciphertext, nonce, and encrypted DEK without unwrap permissions.

**Analysis:** Proper envelope encryption reduces plaintext RT exposure. Still review crypto parameters, nonces, AAD, logs, and all other access paths.

**Exercise 4 — AES-CBC without MAC.** A team encrypts with CBC and skips integrity checks on decryption.

**Analysis:** You need authenticated encryption or proper integrity verification via safe libraries. Unauthenticated encryption risks ciphertext tampering.

**Exercise 5 — localStorage and XSS.** An SPA encrypts the RT using WebCrypto, yet same-origin code can call the decrypt function. XSS occurs.

**Analysis:** Client encryption creates no independent trust boundary. Prevent XSS, consider a BFF, minimize RT presence, and enforce rotation/sender-binding per profile.

**Exercise 6 — Rotate KEK while plaintext RT already leaked.** Security rotates the KMS key without revoking an RT previously logged.

**Analysis:** The leaked RT may still work at the AS. Revoke the token/session and remediate the leak source in addition to rotating keys.

**Exercise 7 — Wrong tenant.** Ciphertext for tenant-blue's RT is copied into tenant-green's record.

**Analysis:** Binding AAD to trusted tenant/session causes wrong-context decryption to fail. Still enforce permission checks before decryption to stop IDOR.

## 21. Pre-Deployment Checklist

- **Need:** Do RTs/ATs truly require persistence? Can a BFF or session reference replace persisting them?
- **Threat model:** Are you defending against DB dumps, backup leaks, insiders, or compromised apps? Does encryption match that model?
- **Crypto:** Using AEAD with suitable key/tag/nonce via a trusted library?
- **Nonces:** Guaranteed zero IV reuse under the same DEK, with encryption-volume caps/rotation?
- **AAD:** Bound to purpose, issuer, client, session, and trusted stable metadata?
- **KMS:** Are KEKs/DEKs separated from the DB and accessed via workload identity and least privilege?
- **Versioning:** Storing `key_id`, `cipher_version`, AAD schema, and migration paths?
- **Authorization:** Checking session/user/tenant **before** decrypting? Who may invoke KMS?
- **Hash vs. encrypt:** Separated AS lookup needs from OAuth client plaintext-recovery needs?
- **Memory:** Limiting plaintext lifetime and avoiding unnecessary logs/traces/caches?
- **Network:** Refreshing over TLS to verified token endpoint/issuer with proper client auth/binding?
- **Copies:** Are backups, replicas, queues, snapshots, logs, and crash reports controlled?
- **Key rotation:** Have rewrap/re-encrypt plans, key retention for restores, and compromise revocation runbooks?
- **Token lifecycle:** Do RT rotation, concurrency, logout/revocation, and TTLs coordinate with the encrypted store?
- **Incident response:** Distinguished ciphertext leaks from DEK leaks and plaintext leaks for accurate response?
- **Tests:** Verified tampered tag/key/AAD, nonce policy, wrong tenant, KMS outage, backup restore, and concurrency?

## Conclusion

**Encrypting tokens at rest** reduces risk when credentials in databases, files, backups, or storage are read without authorization. For tokens a client must **reuse** such as refresh tokens, **AEAD paired with KMS/envelope encryption, unique nonces, authentication tags, and AAD** are core building blocks. For tokens issued by an Authorization Server that only need **matching**, storing hashes/HMACs is often safer than retaining decryptable values.

However, at-rest encryption **does not replace** TLS, issuer/audience validation, scopes, `exp`/`nbf`, resource authorization, refresh token rotation, and revocation. Nor does it stop a compromised backend from invoking its own decrypt API, or protect tokens already leaked into logs and runtime memory.

A sound token security architecture answers: **Do we need to store this token? Who is allowed to decrypt it? If it leaks, how do we bound and terminate its usability?** Sound key management and full token lifecycle controls turn encryption at rest into genuine protection.

### References

- [NIST SP 800-38D — Recommendation for Block Cipher Modes of Operation: GCM and GMAC](https://csrc.nist.gov/pubs/sp/800/38/d/final)
- [NIST SP 800-57 Part 1 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final)
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html)
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
