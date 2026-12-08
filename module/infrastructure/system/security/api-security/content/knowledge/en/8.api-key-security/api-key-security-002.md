# Hashing or Protecting Keys When Stored Server-Side

An API key is a bearer credential: whoever possesses the secret value can generally attempt to use it within the scope of granted permissions. Therefore, how keys are stored on the server side determines the extent of damage when a database, backup, log, or operational account is compromised.

Before choosing a storage technique, determine whether the server needs to read the secret back or only needs to verify the secret sent by the client. If the server only needs to verify incoming requests, store a one-way value such as a digest or HMAC. If the server must retrieve the key to call an external service, decryptable encryption and separate encryption key management are required. These two needs have different protection models.

## 1. Determine the storage purpose before choosing an algorithm

There are two common scenarios:

| Scenario | What does the server need to do with the key? | Appropriate storage approach |
|---|---|---|
| Key issued by the system for clients calling its own API | Receive the key from a request and verify it belongs to a valid credential | Store a digest or HMAC of the secret; no need to recover the original secret |
| External provider key stored so the system can call an API on behalf of the organization | Retrieve the secret to place in outbound requests to the provider | Decryptable encryption, preferring envelope encryption and KMS/secret manager |

The first example is like a system issuing `X-API-Key` to partners. When a partner calls the API, the server receives the secret, computes the digest, and compares it with the stored value. The server does not need to know the original secret again.

The second example is an application integrating with a shipping, payment, or email service. The application needs to use the credential issued by the provider to build outbound requests. Storing only a hash will not work because the original value cannot be recovered. In this case, the secret must be encrypted and decrypted only in the component that actually needs to use it.

You should not choose encryption just because you want to "store more securely" if the system only needs to verify the key. Encryption creates the ability to recover the secret, while adding requirements to protect the decryption key. Conversely, you cannot use a hash for a secret that the system must send intact to another service.

## 2. Generating sufficiently random API keys

Resistance to guessing starts with how the key is generated. A clearly structured key enables fast record lookup, while the secret portion must be generated from a Cryptographically Secure Pseudorandom Number Generator (CSPRNG).

A commonly used format:

```text
ak_live_<key-id>.<secret>
```

- `ak_live_` is a prefix indicating credential type or environment.
- `<key-id>` is a non-secret identifier used to look up the record.
- `<secret>` is the secret part used to verify ownership of the key.

Illustrative example:

```text
ak_live_7f3a91c2d4e8.Yx9n...random-secret...Q2pA
```

The secret should have at least 128 bits of entropy; 256 bits is a common choice when storage and transmission costs are negligible. You can generate 32 random bytes and encode them as URL-safe Base64 for transmission in headers. Do not create secrets from client names, emails, timestamps, sequence numbers, UUIDs from unclear random sources, or user-invented strings.

The key ID should also be collision-resistant and free of sensitive information. However, the key ID is not a secret and must not be used alone to grant permissions. Knowing the key ID only helps find the record; the caller must still prove possession of the corresponding secret.

Java example generating a secret with `SecureRandom`:

```java
public String generateApiKeySecret() {
    byte[] random = new byte[32]; // 256 bits
    secureRandom.nextBytes(random);
    return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(random);
}
```

`secureRandom` must be a `SecureRandom` instance provided by the runtime and properly initialized. Do not use `java.util.Random`, timestamps, or ordinary pseudorandom generators for credentials.

## 3. Storing a digest when only key verification is needed

### 3.1. One-way flow

When issuing a key, the server generates a random secret, computes the digest, and stores the digest along with metadata. The original secret is shown to the recipient only once at creation time. When the client sends a request, the server extracts the secret from the header, recomputes the digest, and compares.

```mermaid
flowchart TD
    A[Issue key] --> B[Generate random secret]
    B --> C[Compute digest or HMAC]
    C --> D[Store key ID, digest, and metadata]
    B --> E[Display secret once to client]
    E --> F[Client sends key in HTTPS header]
    F --> G[Look up record by key ID]
    G --> H[Compute digest from received secret]
    H --> I{Digest matches and key still valid?}
    I -->|Yes| J[Create client principal]
    I -->|No| K[Reject request]
```

If the database is read without authorization, an attacker only sees digests and metadata. They cannot directly obtain the original secret from the digest. Actual protection also depends on the secret's entropy, the algorithm, separation of secret keys, and other channels that could leak the key.

### 3.2. SHA-256 or HMAC-SHA-256?

For system-generated API keys created with a CSPRNG and high entropy, SHA-256 is a practical choice for storing digests. Because the secret space is huge and lacks predictable patterns, brute-force guessing is usually infeasible.

An additional layer of protection can be added using HMAC-SHA-256 with a secret pepper kept outside the database:

\[
digest = HMAC\text{-}SHA256(pepper, secret)
\]

The pepper is a shared or versioned secret key kept in a KMS/secret manager. The database stores only the digest and pepper version identifier. If an attacker obtains only the database without obtaining the pepper, they cannot compute HMACs for guessed secrets to match against it.

| Approach | Advantages | Considerations |
|---|---|---|
| SHA-256 | Simple, fast, easy to implement and reconcile | Protection depends heavily on key entropy and database access control |
| HMAC-SHA-256 with pepper | Secret digest also depends on a secret key separated from the database | Must manage the pepper, KMS permissions, and rotation plan |
| Argon2id or bcrypt | Slows down guessing of low-entropy secrets | Increases CPU/RAM cost per request; unnecessary for sufficiently strong random API keys |

Do not default to slow password-hashing functions for every API key. Argon2id, scrypt, or bcrypt are suitable when input can be chosen by humans and has low entropy. For machine-generated keys with 128–256 bits of entropy, a fast hash like SHA-256 or HMAC-SHA-256 is usually more appropriate. If clients are allowed to choose their own keys, treat that as a different problem and handle it like passwords.

Random salts are typically used for password hashing to defend against precomputed hash tables and ensure each password has a distinct digest. For high-entropy random keys, a salt is not a mandatory requirement against brute force. An HMAC pepper serves a different purpose: keeping a secret outside the database so an attacker who only obtains the database cannot verify guesses offline.

### 3.3. Comparing digests safely

Do not use standard string comparison when avoidable. Processing time can depend on the position of the differing byte and create a timing signal. After computing the digest, use a constant-time comparison appropriate for the runtime.

Java example:

```java
public boolean matches(byte[] candidateDigest, byte[] storedDigest) {
    return MessageDigest.isEqual(candidateDigest, storedDigest);
}
```

This comparison function only solves comparing byte arrays. It does not replace validating the key ID, checking credential status, limiting inputs, or protecting the secret from logs and memory dumps.

### 3.4. Example computing HMAC-SHA-256 in Java

```java
public byte[] calculateDigest(byte[] pepper, String secret) {
    try {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(pepper, "HmacSHA256"));
        return mac.doFinal(secret.getBytes(StandardCharsets.UTF_8));
    } catch (GeneralSecurityException ex) {
        throw new IllegalStateException("Cannot calculate API key digest", ex);
    }
}
```

In real implementations:

- `pepper` must be loaded from a KMS or secret manager with least privilege; never hard-code it in source code, Docker images, or configuration files committed to Git.
- The same encoding must be used when creating the key and when verifying the key.
- Digests should be stored as binary or standardized Base64, without mixing multiple encodings.
- Do not put `secret`, `pepper`, or request headers containing keys into logs or exceptions.
- Key length must be bounded before computing HMAC to prevent abnormal inputs from consuming resources.

## 4. Designing the record in the database

A key table can store identification, digest, scope, and lifecycle information. Simplified example:

```sql
CREATE TABLE api_key_credentials (
    key_id            VARCHAR(64) PRIMARY KEY,
    client_id         VARCHAR(128) NOT NULL,
    tenant_id         VARCHAR(128),
    key_prefix        VARCHAR(24) NOT NULL,
    secret_digest     BYTEA NOT NULL,
    digest_algorithm  VARCHAR(32) NOT NULL,
    pepper_version    VARCHAR(32),
    environment       VARCHAR(16) NOT NULL,
    status            VARCHAR(16) NOT NULL,
    created_at        TIMESTAMP NOT NULL,
    expires_at        TIMESTAMP,
    revoked_at        TIMESTAMP,
    last_used_at      TIMESTAMP,
    quota_policy_id   VARCHAR(64)
);

CREATE INDEX idx_api_key_client
    ON api_key_credentials(client_id);
```

`BYTEA` is an illustrative PostgreSQL type; other DBMSs have equivalent binary types. Depending on the data model, scopes can be stored in a separate join table for easier permission management and auditing.

Key principles:

- `key_id` must be unique and used for fast lookup.
- `secret_digest` holds the digest/HMAC, not the original secret.
- `digest_algorithm` and `pepper_version` indicate how to verify the record.
- `status`, `expires_at`, and `revoked_at` support lifecycle checks.
- `client_id`, `tenant_id`, environment, and quota must be server-managed.
- Do not store the secret in debug columns, JSON metadata, or copies for "easier customer support."

There is no need to store the full API key sent in requests to support traceability. Using `key_id`, `client_id`, and audit events is sufficient in most cases.

## 5. Verifying keys in the request pipeline

A verification flow should execute in a clear order:

1. Read the key from the designated header, e.g., `X-API-Key`; reject if missing, malformed, or having multiple ambiguous values.
2. Check length and parse the prefix, key ID, and secret.
3. Look up the record by key ID.
4. Check environment, status, expiration, and revocation conditions.
5. Load the pepper matching the record's version if using HMAC.
6. Compute the digest of the received secret and compare in constant time.
7. Build the client principal from trusted metadata in the database.
8. Proceed to check scope, object permissions, tenant, and quota.

Skeleton example:

```java
public ClientPrincipal authenticate(String presentedKey) {
    ParsedApiKey parsed = apiKeyParser.parse(presentedKey);
    if (parsed == null || parsed.secret().length() > MAX_SECRET_LENGTH) {
        throw new InvalidApiKeyException();
    }

    ApiKeyRecord record = repository.findByKeyId(parsed.keyId())
            .orElseThrow(InvalidApiKeyException::new);

    if (!record.isActive()
            || record.isExpired(clock.instant())
            || !record.environment().equals(currentEnvironment)) {
        throw new InvalidApiKeyException();
    }

    byte[] pepper = pepperProvider.get(record.pepperVersion());
    byte[] candidate = digestService.hmacSha256(pepper, parsed.secret());
    if (!MessageDigest.isEqual(candidate, record.secretDigest())) {
        throw new InvalidApiKeyException();
    }

    return ClientPrincipal.from(record);
}
```

This is a structural example; appropriate KMS error handling, caching, and transactions need to be added. Do not return different messages for nonexistent key ID, wrong secret, expired key, or revoked key if that helps callers enumerate valid credentials. Detailed reasons can be recorded in internal audit logs using event codes that do not contain the secret.

After authentication, do not stop security checks there. The API must continue verifying that the client has the appropriate scope, is authorized to access the specific tenant and object, and that the operation is valid for the business state.

## 6. When must keys be encrypted so they can be read back?

If the server needs to resend a credential to an external provider, decryption capability must be retained. In this case, a one-way hash cannot be used. Encrypt the secret using authenticated encryption and manage the encryption keys outside the database.

### 6.1. Using envelope encryption

Envelope encryption separates the Data Encryption Key (DEK) from the root encryption key managed by KMS (Key Encryption Key – KEK or wrapping key):

1. The application requests the KMS to generate or provide a DEK.
2. The DEK encrypts the secret using an AEAD algorithm such as AES-256-GCM.
3. The KMS uses the KEK to wrap the DEK.
4. The database stores the ciphertext, nonce, authentication tag, wrapped DEK, and key version.
5. When calling the external service, the application asks the KMS to unwrap the wrapped DEK, decrypts the secret in memory, and sends the request over TLS.

```mermaid
flowchart TD
    A[Secret from provider] --> B[DEK]
    B --> C[Encrypt AES-256-GCM]
    B --> D[KMS wraps DEK with KEK]
    C --> E[Ciphertext + nonce + tag]
    D --> F[Wrapped DEK]
    E --> G[(Database)]
    F --> G
    G --> H[Authorized application]
    H --> I[KMS unwraps DEK]
    I --> J[Decrypt in memory]
    J --> K[Outbound request over TLS]
```

Do not design your own encryption algorithm. Use standard cryptography libraries and vetted AEAD modes. AES-GCM requires that a nonce is never reused with the same key; nonces should be generated randomly according to library guidelines and the algorithm's standard length. The authentication tag must be verified before using plaintext.

### 6.2. Storing encryption metadata

A record storing an encrypted secret can contain:

| Field | Meaning |
|---|---|
| `ciphertext` | Encrypted secret content |
| `nonce` | Nonce used for AEAD |
| `authentication_tag` | Integrity verification tag, if stored separately by the library |
| `wrapped_dek` | DEK wrapped by KMS |
| `kek_key_id` | ID/version of the KMS key used to wrap the DEK |
| `algorithm` | Encryption algorithm and format version |
| `associated_data_version` | Version of AAD structure, if applicable |

Ciphertext can be bound to metadata using Additional Authenticated Data (AAD), such as record ID, tenant ID, provider name, and integration purpose. Thus, if ciphertext is swapped between two records, decryption fails due to an AAD mismatch. AAD is not secret, but it must be normalized consistently between encryption and decryption.

### 6.3. Restricting decryption permissions

Not every component that can read the database needs decryption permission. Only the workload that genuinely needs to use the secret should call KMS decrypt. Separate metadata read permissions from plaintext retrieval permissions, use dedicated IAM roles, restrict keys by environment, and audit decryption operations.

Secrets should only exist in memory for as long as needed. Do not write plaintext to logs, exceptions, arbitrary heap dumps, tracing, or temporary files. When finished processing, release references and securely wipe memory if the runtime supports it; understand that garbage collectors and internal copies can make absolute memory erasure hard to guarantee.

## 7. Managing peppers and encryption keys

Digest/HMAC and encryption have separate key lifecycles. Do not use the same key for HMAC pepper, AES encryption, JWT signing, or other cryptographic purposes. Separating by purpose limits blast radius when a key is exposed and supports independent rotation.

### 7.1. Rotating the pepper when storing HMAC

HMAC digests depend on the pepper. If the pepper changes, old digests cannot be recomputed from old digests alone because the original secret is no longer stored.

A possible procedure:

1. Create a new pepper version in KMS/secret manager.
2. Mark the new version as the version used for keys issued from this point onward.
3. Keep the old pepper in verify-only mode during a transition period.
4. When a client sends a valid key using the old pepper, the server already has the secret in the request, so it can recompute the HMAC with the new pepper and update the digest and `pepper_version` in a transaction.
5. Monitor the number of records still using the old pepper.
6. Once all keys have been migrated or revoked, disable and delete the old pepper according to KMS policy.

If an old key is inactive during the transition period, its digest cannot be migrated to the new pepper without the secret. You can require the client to rotate the key, or keep the old pepper for an approved time limit. Never assume a digest can be "re-encrypted" without the original secret.

### 7.2. Rotating encryption keys

With envelope encryption, KMS typically supports creating a new KEK version and rewrapping the DEK without decrypting and re-encrypting the secret with a new DEK. How this works depends on the KMS provider and storage format. Maintain the ability to read old ciphertext during transition, verify backups, and have a recovery plan if rewrapping fails.

Do not delete the old key immediately after creating a new key. Backups, replicas, or archived data may still contain ciphertext encrypted with the old key. Only disable or destroy a key after verifying that all retained data has been migrated, retention periods have ended, and recovery procedures have been tested.

### 7.3. Separating environments and purposes

Development, staging, and production need to use different keys. Staff or workloads with access to staging do not automatically have permission to read production secrets. Similarly, a service verifying inbound API keys does not need permission to decrypt outbound credentials of another integration.

KMS permissions should be restricted by:

- Workload identity or service account.
- Specific actions such as `GenerateDataKey`, `Encrypt`, `Decrypt`, or `ReEncrypt`.
- Key ID and environment.
- Context/AAD or binding conditions supported by the platform.
- Network, deployment region, and credential lifetime if supported by the system.

## 8. Protecting databases, caches, and backups

Digests do not replace data protection controls. Every place data can appear must be controlled:

- Production database: application accounts only have read/write permissions on required tables; support accounts do not have default access to view digests or ciphertexts.
- Backups and replicas: encrypt, restrict restore permissions, audit access, and do not copy raw production data into development environments.
- Migrations and exports: do not create CSV files, dumps, or snapshots containing plaintext secrets.
- Cache: only cache metadata or authentication results for a short duration; do not cache plaintext keys unless strictly required.
- Secret manager/KMS: restrict access, enable auditing, and alert on anomalous operations.
- CI/CD: do not put peppers, KEKs, or outbound secrets into build variables, artifacts, or pipeline logs.

If key status is cached, a TTL and an invalidation mechanism upon revocation are required. A revoked key must not continue to be accepted indefinitely just because the cache on one API instance has not updated. For high-risk endpoints, consider fresher status lookups or a reliable revocation-event distribution mechanism.

## 9. Common mistakes

**Storing raw API keys in the database for support convenience.** If only inbound key verification is needed, storing plaintext means a single database read can leak all credentials. Store digests/HMACs and display the secret only once.

**Encrypting every API key even when recovery is unnecessary.** Encryption requires decryption key management and increases the number of components with access to plaintext. For keys used only for verification, one-way digests are usually more suitable.

**Hashing a low-entropy secret and considering it safe.** Fast hashing does not stop offline guessing if the key is predictable. Generate sufficiently strong random keys; if human-chosen secrets are allowed, use appropriate password protection mechanisms.

**Placing the pepper next to the database or in source code.** If the database and pepper are exposed together, the separation benefit disappears. Store the pepper in a KMS/secret manager with least-privilege access.

**Using the same key for HMAC and encryption.** This increases the blast radius when a key is compromised and complicates rotation. Separate keys by purpose.

**Comparing digests with ordinary string comparison.** Use an appropriate constant-time comparison and do not expose differences between verification failures to the caller.

**Thinking deleting the secret from the database means the key is revoked.** You must update the authentication source, caches, replicas, and all instances, and verify the key is no longer accepted.

**Logging keys for debugging convenience.** Mask headers, strip secrets from traces, and log only the key ID or client ID.

## 10. Testing and responding when secrets are exposed

### 10.1. Testing matrix

| Scenario | Result to verify |
|---|---|
| Valid and active key | Authentication succeeds; principal pulls metadata from server-side record |
| Wrong secret but valid key ID | Rejected; no credential information disclosed |
| Nonexistent key ID | External response does not help enumerate valid key IDs |
| Expired or revoked key | Rejected across all API instances within policy limits |
| Database dump leaked | No plaintext secrets; digests cannot practically be brute-forced if keys have sufficient entropy |
| Database leaked but pepper not leaked | Cannot verify HMAC guesses offline without the pepper |
| Pepper inaccessible | Handle error per policy; never automatically skip verification step |
| Pepper rotated | New keys use new pepper; old keys are migrated on verification or forced to rotate |
| Ciphertext modified or swapped across records | AEAD tag/AAD invalid and decryption fails |
| KMS denies decrypt | Do not send outbound requests with empty secrets or unverified data |
| Secret appears in logs or traces | Tests confirm headers and plaintext are masked |
| Cache has not received revocation event | Key acceptance window after revocation does not exceed the configured limit |

There should be integration tests for key creation, verification, revocation, pepper rotation, outbound decryption, and backup recovery flows. Unit tests for an HMAC function do not prove that KMS policies, IAM, logging, and caching in production are configured correctly.

### 10.2. When a database or secret store is compromised

When unauthorized access to a database storing digests is detected, determine what data was taken, whether the pepper was accessed at the same time, which credentials remain active, and what anomalous requests occurred. If secrets are sufficiently random and the pepper is separated, exposed digests do not automatically mean secrets are exposed, though assessment must still follow evidence and organizational policy.

If the pepper was exposed, consider replacing the pepper and rotating affected keys. If plaintext outbound secrets or decryption keys were exposed, revoke or replace credentials at the corresponding providers, then update ciphertexts and review KMS permissions. When there are signs of unauthorized use, preserve audit logs and traces before cleaning up data.

Incident response procedures should clearly record the owner, credential scope, time of detection, revocation decisions, verification results, and monitoring period. Do not simply change a configuration variable and close the incident without verifying whether instances, caches, and backups are still using old keys.

## 11. Design principles

Start by asking whether the server needs to retrieve the secret back. If it only needs to verify inbound API keys, generate sufficiently strong random keys, separate the key ID from the secret, store a digest or HMAC, and compare in constant time. If outbound credentials must be used, use authenticated encryption and envelope encryption with KMS; restrict decryption permissions to the right workloads.

In both cases, manage algorithm and key versions, separate environments, protect databases and backups, mask secrets from logs, control caches, and maintain tested rotation/revocation procedures. **Hashing protects secrets when the server only needs to verify; encryption protects secrets when the server must reuse the original value. Choose properly according to need, then protect the entire lifecycle of data and keys.**
