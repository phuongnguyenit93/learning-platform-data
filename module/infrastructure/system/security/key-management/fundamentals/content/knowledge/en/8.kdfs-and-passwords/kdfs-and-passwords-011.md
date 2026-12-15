# Changing a passphrase does not necessarily change the DEK: Rewrapping keys instead of re-encrypting data

> **Chapter:** KDFs and Passwords  
> **Lesson:** Changing a passphrase does not necessarily change the DEK  
> **Module:** `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS` — key management across generation, provisioning, storage, usage, rotation, revocation, and destruction; linking symmetric/asymmetric cryptography, KMS/HSM, envelope encryption, authorization, and auditing.

## 1. The problem: user changes passphrase, yet data must remain readable

Suppose a document storage application lets users enter a **passphrase** to unlock a personal encrypted vault containing 100 GB of encrypted documents. The user wants to change from their old passphrase to a new one.

An intuitive—yet costly—approach is:

1. Use the old passphrase to decrypt all 100 GB.
2. Derive a new key from the new passphrase.
3. Re-encrypt all 100 GB under the new key.
4. Overwrite every file and sync all replicas and backups.

This is **not always necessary**, because the system can separate the **data encryption key (DEK)** from the **key-protecting key (KEK)**.

Under that architecture:

- **DEK – Data Encryption Key:** a random key encrypting document content with AES-GCM or suitable AEAD.
- **KEK – Key Encryption Key:** another key, here **derived from the passphrase** via a password-based KDF with salt and cost parameters.
- The DEK is encrypted/wrapped by the KEK and stored as a **wrapped DEK**.
- Data is encrypted by the DEK and stored separately as ciphertext.

When the user changes their passphrase, the app can **unwrap the DEK with the old KEK and rewrap that exact DEK with the new KEK**. The document ciphertext does not need to change.

```text
Before change:
  old_passphrase + old_salt
           |
        Password KDF
           |
         old_KEK ---- unwrap ----> DEK ---- AES-GCM ----> encrypted data
           ^
           |
      old_wrapped_DEK

After change:
  new_passphrase + new_salt
           |
        Password KDF
           |
         new_KEK ---- wrap(DEK) ----> new_wrapped_DEK

  DEK: unchanged
  DEK-encrypted data: unchanged
  only wrapped DEK, salt, nonce, and protection metadata change
```

**Main thesis:** *Changing a passphrase does not automatically mean changing the DEK.* You can change **who/what unlocks the data** without changing the **key directly protecting the content**, given a proper multi-tier key management design.

However, rewrapping **does not fix a compromised DEK** and **does not remove risk from previously copied old wrapped DEKs**. Security preconditions must be evaluated before choosing this approach.

### Learning objectives

After this lesson, you can:

1. Distinguish passphrase, password-based KDF, salt, KEK, DEK, wrapped DEK, and ciphertext.
2. Explain **key rewrapping/re-encryption** versus **data re-encryption**.
3. Identify when changing a passphrase **only needs rewrapping** and when it **requires generating a new DEK and re-encrypting data**.
4. Design a safe passphrase-change flow when the user has the old key or uses a recovery mechanism.
5. Write a Java 17 example using PBKDF2-HMAC-SHA-256 and AES-GCM demonstrating passphrase rotation with unchanged ciphertext.
6. Recognize limitations around offline guessing, rollback, backups/snapshots, multi-device data, and KMS/HSM permissions.

---

## 2. From passphrase to DEK: understanding the layers properly

### 2.1. Components of the system

| Component | Definition | Must be secret? | When changing passphrase |
|---|---|---|---|
| **Passphrase** | User-known/entered secret unlocking data. | **Yes.** | Replace old value with new one. |
| **Salt** | Randomly/independently generated auxiliary value for the password-based KDF. | Usually no. | Generate a **fresh salt** for the new derivation. |
| **KDF parameters** | Algorithm, iteration count or memory/time cost, output length. | No. | Can be upgraded per policy and version. |
| **KEK** | Key used to encrypt/wrap the DEK, derived from the passphrase in this example. | **Yes.** | Re-derived from the new passphrase and fresh salt. |
| **DEK** | Random key encrypting application data. | **Yes.** | **Can remain unchanged** if uncompromised and policy allows. |
| **Wrapped DEK** | DEK encrypted/authenticated under the KEK. | Not raw secret, yet integrity and metadata must be protected. | **Must be replaced** with a new wrap under the new KEK. |
| **Content ciphertext** | Documents/records encrypted by the DEK. | Usually safe to store outside plaintext boundaries, yet access and metadata still require control. | Can **remain byte-for-byte identical**. |
| **Key ID/version** | Reference to how keys and wrapped DEKs are interpreted. | Usually no. | Requires atomic updates and rollback protection. |

**A passphrase should never be used directly as raw AES key bytes.** Human-chosen passphrases have variable entropy, typically lower than CSPRNG-generated random keys. A password-based KDF raises guessing cost, yet **never turns a weak passphrase into a high-entropy secret**.

### 2.2. Two distinct design patterns

**Pattern A — using a passphrase-derived key directly to encrypt data:**

```text
passphrase + salt -> password KDF -> K_direct
K_direct + plaintext + nonce -> AEAD ciphertext
```

Changing the passphrase changes `K_direct`. Keeping the file protected under the newly derived key requires decrypting and re-encrypting the content (or migrating to Pattern B).

**Pattern B — envelope encryption where passphrase protects only the DEK:**

```text
passphrase + salt -> password KDF -> KEK
random DEK + KEK -> wrapped DEK

DEK + plaintext + nonce -> AEAD ciphertext
```

Changing the passphrase only requires deriving `new_KEK`, unwrapping/rewrapping the DEK, and updating `wrapped DEK`. **Data stays encrypted under the existing DEK**, so no bulk re-encryption is required by default.

Pattern B underpins many key-management designs supporting multiple unlock methods: passphrase, recovery key, trusted devices, or KMS. Yet multiple unlock paths also expand the attack surface and must be controlled.

### 2.3. Why use a two-tier key hierarchy?

| Benefit | Explanation | Limitation |
|---|---|---|
| **Fast passphrase change** | Rewrap one tiny DEK instead of re-encrypting gigabytes of data. | With millions of distinct DEKs, every affected wrap still needs updating. |
| **Decoupled lifecycles** | Passphrase/KEK rotates independently of DEK and payloads. | Must manage key versions, metadata, and backups. |
| **Multiple unlock mechanisms** | One DEK can have multiple wrapped copies under different KEKs. | Must revoke/control **every** active unlock path. |
| **Contained blast radius** | Per-file/group DEKs limit leak scope. | If one KEK unlocks every DEK, KEK access remains highly sensitive. |
| **KMS/HSM integration** | KEK can be a KMS key rather than passphrase-derived. | Trust model shifts; operator/workload may hold decrypt rights. |

## 3. What role does the password-based KDF play?

### 3.1. Why not use `SHA-256(passphrase)`?

```text
K = SHA256(UTF8(passphrase))    # Never use directly as a password KEK
```

SHA-256 is built for speed. If an attacker holds `wrapped DEK` and authentication metadata, they can test vast numbers of passphrases offline. A fast hash makes guessing far cheaper.

**Password-based KDFs** intentionally raise per-guess cost using salts and tunable parameters. Common choices by environment:

- **Argon2id:** memory-cost-focused KDF suited for modern designs where trusted implementations exist.
- **scrypt:** password-based KDF with tunable memory and CPU cost.
- **PBKDF2-HMAC-SHA-256:** broadly supported, including Java JCA; requires strong iteration counts calibrated to policy and hardware.

No single cost number stays adequate forever: recommendations shift with hardware, threat models, and standards. **Benchmark real timings, set DoS caps, and plan parameter upgrades.**

### 3.2. Salt is not a secret

Example per KEK derivation:

```text
old_KEK = PBKDF2(old_passphrase, old_salt, old_cost, 32 bytes)
new_KEK = PBKDF2(new_passphrase, new_salt, new_cost, 32 bytes)
```

Salt is usually stored publicly alongside the wrapped DEK. It prevents reusing precomputed tables across multiple records and stops identical passphrases from yielding identical KEKs when parameters match.

**Do not habitually reuse the old salt** when changing passphrases; generate a fresh independent salt per protocol. A fresh salt alone is not enough to offset a weak passphrase or leaked old wrapped DEKs.

### 3.3. Password hashing vs. password-derived KEKs

Both can use a password-based KDF, yet their persisted outputs serve different purposes:

| Need | Stored output | When verifying / changing |
|---|---|---|
| **Login authentication** | One-way password verifier/hash, salt, parameters. | Compare against submitted password; can reset per policy. |
| **Unlocking data via passphrase** | Wrapped DEK, salt, KEK metadata. | Must derive exact KEK to **unwrap DEK**, then decrypt data with DEK. |

An application can let users **reset their login password** without altering DEKs if data keys are independently governed by KMS/workload identity. In a **zero-knowledge/end-to-end** design where DEKs are wrapped solely under a user passphrase, forgetting the old passphrase makes data **unopenable** unless a pre-established recovery path exists.

Keep the operations separate: `resetPasswordForLogin()` should not automatically possess the permissions or material to invoke `rewrapDataKey()`.

### 3.4. HKDF is not a substitute password KDF

**HKDF** is suited for deriving keys from high-entropy input material such as an ECDH shared secret. HKDF is built on HMAC with `salt` and `info`, yet **is not designed to slow password guessing like Argon2id/scrypt/PBKDF2**.

Never switch to `HKDF(passphrase, salt)` and assume it provides offline guessing resistance comparable to a dedicated password KDF.

---

## 4. Exact model: rotate the KEK, keep the DEK

### 4.1. Before changing the passphrase

```mermaid
flowchart TB
    Old["Old passphrase"] --> KDF1["Password KDF + old salt + cost"]
    KDF1 --> KEK1["Old KEK"]
    KEK1 --> Wrap1["Old wrapped DEK"]
    DEK["Random, secret DEK"] --> Wrap1
    DEK --> AEAD["AES-GCM: encrypt content"]
    Plain["Document plaintext"] --> AEAD
    AEAD --> C["Content ciphertext + tag"]
```

Records must carry sufficient metadata so the application knows which KDF, salt/nonce, and key to use. **Raw DEKs and raw KEKs must never be stored in the database alongside ciphertext.**

### 4.2. During passphrase change

```mermaid
sequenceDiagram
    participant U as User
    participant App as Application
    participant Store as Metadata store
    U->>App: Old passphrase + new passphrase (secure channel)
    App->>Store: Fetch current wrapped DEK and KDF metadata
    Store-->>App: Old wrapped DEK, old salt, old nonce, version
    Note over App: old KEK = KDF(old pass, old salt)
    Note over App: DEK = AEAD-Decrypt(old KEK, old wrapped DEK)
    Note over App: Generate fresh salt, fresh nonce, derive new KEK
    Note over App: new wrapped DEK = AEAD-Encrypt(new KEK, DEK)
    App->>App: Test unwrapping with new passphrase
    App->>Store: Atomically swap wrapper + metadata if version unchanged
    Store-->>App: Success / version conflict
    App-->>U: Outcome, never return plaintext DEK
```

Throughout this flow, **the DEK encrypting documents can remain untouched**. You do not read or rewrite gigabytes of ciphertext just to update the passphrase.

### 4.3. After the change

```text
KDF(new_passphrase, new_salt) = new_KEK
AEAD-Decrypt(new_KEK, new_wrapped_DEK) = old_DEK

AES-GCM ciphertext(data, old_DEK) = unchanged
```

To avoid ambiguity in design docs, use precise terminology:

- **Passphrase rotation:** changing the user secret that unlocks access.
- **KEK rotation:** changing the key wrapping the DEK (here derived from the passphrase).
- **DEK rewrap:** rewrapping the **same DEK** under a different KEK.
- **DEK rotation + data re-encryption:** generating a new DEK and re-encrypting the payload.

Saying "we rotated the key" is too vague; specify **which key tier changed** and which data still depends on older keys.

---

## 5. When is rewrapping DEKs enough vs. when must you re-encrypt?

| Scenario | Is rewrapping DEKs alone sufficient? | Rationale and action |
|---|---|---|
| User rotates passphrase periodically; no sign of DEK/old passphrase leak. | **Usually yes.** | Swap KEK/password wrapper, retain DEK and encrypted data. |
| Policy requires increasing KDF cost. | **Usually yes.** | Unwrap using old parameters; rewrap with fresh salt/new params; data untouched. |
| Transferring access from authorized device A to device B. | **Potentially**, if rewrapped safely with equivalent authorization. | Create separate wrapped copy under device B's appropriate KEK. |
| Need to rotate KMS KEK while DEK remains safe. | **Potentially.** | Rewrap DEK under new KEK, retain encrypted data. |
| Old passphrase leaked **yet attacker lacks old wrapped DEK and accessible old copies**. | **May reduce future risk**, subject to strict verification. | Revoke old unlock paths, purge caches, devices, and backups. Never overclaim absolute safety. |
| Attacker captured old passphrase **and a snapshot containing old wrapped DEK + ciphertext**. | **Does not fix past exposure.** | Rewrapping cannot prevent decryption of the stolen snapshot; run incident response and protect future data. |
| **Raw DEK leaked**. | **No.** | Must generate a new DEK and re-encrypt exposed data to protect future versions. |
| AES-GCM nonce was reused under the same DEK. | **Insufficient.** | Investigate affected data, generate fresh keys/nonces, and re-encrypt per plan. |
| Data encryption algorithm no longer meets policy. | **No.** | Migrate data to approved AEAD/keys; changing the wrapper does not change payload encryption. |
| Millions of distinct DEKs under one KEK. | **Requires rewrapping every DEK**, absent an intermediate key tier. | Still avoids payload re-encryption, though no longer O(1). |
| Old passphrase forgotten, no recovery key or alternate unlock path. | **Impossible under sound cryptography.** | Cannot extract DEK from wrapped DEK using only a new passphrase. |

### 5.1. Crucial boundary when the old passphrase leaks

Suppose an attacker downloaded:

```text
Backup on day T0:
  encryptedData = AES-GCM(DEK-A, ...)
  wrappedDEK_T0 = AEAD-Encrypt(KEK_OLD, DEK-A, ...)
  salt_T0, nonce_T0, KDF params
```

Later the owner changes their passphrase and the app writes `wrappedDEK_T1` under the new KEK. **The T0 backup held by the attacker does not change.** If they know or guess the old passphrase, they can unwrap DEK-A from snapshot T0 and decrypt T0 data.

Therefore:

- **Rewrapping cannot revoke copies of data already taken**, nor make an attacker "forget" a known DEK.
- Generating a new DEK and re-encrypting protects **new data in the system**, yet cannot make a leaked T0 snapshot secret again.
- Revocation should cover access channels, caches, controllable backups, offline devices, active sessions, and adversary activity.
- Never promise "changing the password made old data safe" without scoping exposure.

### 5.2. Short decision rule

```mermaid
flowchart TD
    A["Passphrase change request"] --> B{"Was DEK compromised or content encryption broken?"}
    B -->|Yes| C["New DEK + re-encrypt data, investigate old copies"]
    B -->|No| D{"Can DEK still be opened via old pass or approved recovery?"}
    D -->|No| E["Cannot rewrap; recover only if valid path exists"]
    D -->|Yes| F["Derive new KEK; rewrap DEK"]
    F --> G["Atomically update wrapper; disable old unlock path"]
    G --> H["Audit snapshots/backups/devices, logging, and rollback"]
```

---

## 6. Mandatory preconditions for safe rewrapping

### 6.1. Ability to open the DEK via a trusted path

The system needs one of these valid sources:

1. User supplies the **old passphrase** to derive the old KEK.
2. A pre-created, securely stored independent **recovery key** capable of unwrapping the DEK.
3. An authorized **KMS/HSM KEK** or organizational key configured to unlock DEKs per design.
4. A device holding the valid DEK inside a protected enclave, authorized by policy to migrate/rewrap with abuse controls.

If only the wrapped DEK remains and the old passphrase is lost, sound cryptography **has no magical "reset passphrase" button**. Allowing admins to recover DEKs without user secrets is an **architectural recovery decision** that alters zero-knowledge and privacy assumptions.

### 6.2. Verify the old passphrase before committing

You can verify the old passphrase via **authenticated decryption** of the wrapped DEK under the old KEK—such as AES-GCM with its tag. A wrong passphrase, altered metadata, or corrupted record must trigger an authentication error.

However, a valid tag alone does not prove the app fetched the right tenant/DEK: verify `ownerId`, `objectId`, `keyVersion`, and AAD against **authenticated context**.

Never return granular error details like "wrong Nth byte of passphrase"; return a safe generic error and defend the endpoint against brute force. If an attacker holds the wrapped DEK, they can test offline; **API rate limits cannot stop offline guessing**.

### 6.3. KDF parameters are governed metadata

A `wrapped DEK` record should include:

```text
wrapperFormatVersion
ownerId/keyId
passwordKdf = Argon2id or PBKDF2WithHmacSHA256
salt
cost/iterations/memory/parallelism
wrapAlgorithm = AES-GCM or standardized wrapping mechanism
wrapNonce
wrappedDekAndTag
wrapperVersion
```

Enforce an **algorithm allowlist**, parameter bounds, and migration policies. Never let untrusted data specify `iterations=1` or unbounded DoS costs. Bind authorization, purpose, and version metadata via **AAD** or equivalent integrity protection.

### 6.4. Rewrapping must never lose the only copy of the DEK

If the system overwrites the old wrapped DEK **before** confirming the new one opens cleanly, a disk error, network drop, crash, or KDF mismatch can permanently lock the data.

The flow should:

1. Read current version and verify old passphrase.
2. Compute new KEK and new wrapped DEK in staging memory.
3. **Self-verify** unwrapping the new wrapper yields the expected DEK.
4. Write `(wrapper, metadata, version)` **atomically** conditioned on `expectedVersion`.
5. Confirm commit before retiring old unlock paths per policy.
6. Clear temporary buffers and secret memory appropriately.

No single transaction spans every distributed store across all architectures. Across object storage or multi-service setups, design explicit commit/versioning, checksums, and recovery workflows.

### 6.5. Never confuse the wrap nonce with the data nonce

If both tiers use AES-GCM:

- **Content nonce:** used with the DEK to encrypt payload data.
- **Wrapper nonce:** used with the KEK to encrypt the DEK.
- **KDF salt:** used to derive the KEK from the passphrase.

These three values **serve distinct roles**. KDF salt is usually non-secret; AES-GCM nonces **must never repeat under the same key**. Changing salt/KEK during rewrapping does not require changing the content nonce because no new content encryption occurred.

When **re-encrypting content** under a new DEK, generate fresh nonces following the new key's strategy and AEAD format.

## 7. A practical scale example

Suppose a user owns:

- 1,000 files, 10 MB each.
- Each file encrypted with AES-GCM under its own DEK.
- Those DEKs wrapped under a single passphrase-derived KEK.

Total encrypted content is roughly **10 GB**. When changing the passphrase:

| Approach | Main work | Impact |
|---|---|---|
| **Re-encrypt data** | Read/decrypt/re-encrypt/write ~10 GB, update tags/nonces. | Heavy I/O and CPU; high sync bandwidth. |
| **Rewrap DEKs** | Unwrap and rewrap **1,000 DEKs** (typically 32 bytes each) plus metadata. | Avoids touching content payloads; still needs batch/transaction handling and full verification. |
| **Add an intermediate root key tier** | One root/collection key protects file DEKs; rewrap the root/collection key. | Shrinks number of wrappers updated, though a shared root key expands blast radius and requires careful trust design. |

**"No need to re-encrypt 10 GB" does not mean "only one operation."** Rewrap work scales with DEK count and key-hierarchy design. If every DEK is wrapped directly by the user KEK, rotating the passphrase still iterates over each wrapper.

Key hierarchy design balances rotation efficiency, per-object access isolation, recoverability, and high-tier key compromise impact.

---

## 8. Java 17: PBKDF2 + AES-GCM to change passphrase without changing data

The following code demonstrates how to:

1. Generate a random AES-256 DEK.
2. Encrypt content using the DEK and AES-GCM.
3. Derive a KEK from the old passphrase via `PBKDF2WithHmacSHA256`.
4. Wrap the DEK under the old KEK using AES-GCM.
5. Change passphrase: unwrap DEK with old KEK, rewrap same DEK with new KEK.
6. Verify **content ciphertext stays identical** and decrypts cleanly with the DEK after rewrapping.

**Limitations:** This is a Java 17 illustration using built-in JCA; it does not replace selecting Argon2id/scrypt/PBKDF2 based on current policy and real benchmarks. The example iteration count is a demo value needing calibration and versioning; it omits transactional storage, authentication, KMS/HSM, and snapshot rollback protection.

```java
import java.io.ByteArrayOutputStream;
import java.io.Console;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;

import javax.crypto.Cipher;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.PBEKeySpec;
import javax.crypto.spec.SecretKeySpec;

public final class ChangePassphraseWithoutChangingDek {
    private static final SecureRandom RNG = new SecureRandom();
    private static final int DEK_BYTES = 32;
    private static final int SALT_BYTES = 16;
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final int ITERATIONS = 600_000; // Demo; calibrate policy.
    private static final int FORMAT_VERSION = 1;

    public record DataRecord(
            String tenantId,
            String objectId,
            byte[] nonce,
            byte[] ciphertextAndTag) {
        public DataRecord {
            nonce = nonce.clone();
            ciphertextAndTag = ciphertextAndTag.clone();
        }
        @Override public byte[] nonce() { return nonce.clone(); }
        @Override public byte[] ciphertextAndTag() {
            return ciphertextAndTag.clone();
        }
    }

    public record WrappedDek(
            String ownerId,
            int version,
            int iterations,
            byte[] salt,
            byte[] nonce,
            byte[] ciphertextAndTag) {
        public WrappedDek {
            salt = salt.clone();
            nonce = nonce.clone();
            ciphertextAndTag = ciphertextAndTag.clone();
        }
        @Override public byte[] salt() { return salt.clone(); }
        @Override public byte[] nonce() { return nonce.clone(); }
        @Override public byte[] ciphertextAndTag() {
            return ciphertextAndTag.clone();
        }
    }

    private ChangePassphraseWithoutChangingDek() {}

    public static byte[] newDek() {
        byte[] dek = new byte[DEK_BYTES];
        RNG.nextBytes(dek);
        return dek;
    }

    // This DEK is used for only one DataRecord in the demo.
    public static DataRecord encryptData(
            byte[] dek, String tenantId, String objectId,
            byte[] plaintext) throws GeneralSecurityException, IOException {
        byte[] nonce = randomBytes(NONCE_BYTES);
        Cipher aes = Cipher.getInstance("AES/GCM/NoPadding");
        aes.init(Cipher.ENCRYPT_MODE,
                new SecretKeySpec(dek, "AES"),
                new GCMParameterSpec(TAG_BITS, nonce));
        aes.updateAAD(dataAad(tenantId, objectId));
        return new DataRecord(
                tenantId, objectId, nonce, aes.doFinal(plaintext));
    }

    public static byte[] decryptData(
            byte[] dek, DataRecord record,
            String expectedTenantId, String expectedObjectId)
            throws GeneralSecurityException, IOException {
        if (!expectedTenantId.equals(record.tenantId())
                || !expectedObjectId.equals(record.objectId())
                || record.nonce().length != NONCE_BYTES) {
            throw new GeneralSecurityException("Invalid data context");
        }
        Cipher aes = Cipher.getInstance("AES/GCM/NoPadding");
        aes.init(Cipher.DECRYPT_MODE,
                new SecretKeySpec(dek, "AES"),
                new GCMParameterSpec(TAG_BITS, record.nonce()));
        aes.updateAAD(dataAad(expectedTenantId, expectedObjectId));
        return aes.doFinal(record.ciphertextAndTag());
    }

    public static WrappedDek wrapDek(
            byte[] dek, char[] passphrase, String ownerId)
            throws GeneralSecurityException, IOException {
        if (dek.length != DEK_BYTES) {
            throw new GeneralSecurityException("Unexpected DEK length");
        }

        byte[] salt = randomBytes(SALT_BYTES);
        byte[] nonce = randomBytes(NONCE_BYTES);
        byte[] kek = deriveKek(passphrase, salt, ITERATIONS);
        try {
            Cipher aes = Cipher.getInstance("AES/GCM/NoPadding");
            aes.init(Cipher.ENCRYPT_MODE,
                    new SecretKeySpec(kek, "AES"),
                    new GCMParameterSpec(TAG_BITS, nonce));
            aes.updateAAD(wrapAad(ownerId));
            return new WrappedDek(
                    ownerId, FORMAT_VERSION, ITERATIONS, salt,
                    nonce, aes.doFinal(dek));
        } finally {
            Arrays.fill(kek, (byte) 0);
        }
    }

    public static byte[] unwrapDek(
            WrappedDek wrapper, char[] passphrase,
            String expectedOwnerId)
            throws GeneralSecurityException, IOException {
        if (!expectedOwnerId.equals(wrapper.ownerId())
                || wrapper.version() != FORMAT_VERSION
                || wrapper.iterations() != ITERATIONS
                || wrapper.salt().length != SALT_BYTES
                || wrapper.nonce().length != NONCE_BYTES
                || wrapper.ciphertextAndTag().length != DEK_BYTES + 16) {
            throw new GeneralSecurityException("Invalid wrapper metadata");
        }

        byte[] kek = deriveKek(
                passphrase, wrapper.salt(), wrapper.iterations());
        try {
            Cipher aes = Cipher.getInstance("AES/GCM/NoPadding");
            aes.init(Cipher.DECRYPT_MODE,
                    new SecretKeySpec(kek, "AES"),
                    new GCMParameterSpec(TAG_BITS, wrapper.nonce()));
            aes.updateAAD(wrapAad(expectedOwnerId));

            // Wrong passphrase, tag, or metadata -> exception.
            return aes.doFinal(wrapper.ciphertextAndTag());
        } finally {
            Arrays.fill(kek, (byte) 0);
        }
    }

    public static WrappedDek changePassphrase(
            WrappedDek current, char[] oldPassphrase,
            char[] newPassphrase, String expectedOwnerId)
            throws GeneralSecurityException, IOException {
        byte[] dek = unwrapDek(
                current, oldPassphrase, expectedOwnerId);
        try {
            WrappedDek updated =
                    wrapDek(dek, newPassphrase, expectedOwnerId);

            // Verify the new wrapper unwraps back to the exact old DEK.
            byte[] check = unwrapDek(
                    updated, newPassphrase, expectedOwnerId);
            try {
                if (!MessageDigest.isEqual(dek, check)) {
                    throw new GeneralSecurityException(
                            "New wrapper validation failed");
                }
            } finally {
                Arrays.fill(check, (byte) 0);
            }
            return updated;
        } finally {
            Arrays.fill(dek, (byte) 0);
        }
    }

    private static byte[] deriveKek(
            char[] passphrase, byte[] salt, int iterations)
            throws GeneralSecurityException {
        // Production: enforce version/KDF parameters, cost, and DoS bounds.
        PBEKeySpec spec = new PBEKeySpec(
                passphrase, salt, iterations, DEK_BYTES * 8);
        try {
            SecretKeyFactory factory =
                    SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256");
            return factory.generateSecret(spec).getEncoded();
        } finally {
            spec.clearPassword();
        }
    }

    private static byte[] randomBytes(int length) {
        byte[] result = new byte[length];
        RNG.nextBytes(result);
        return result;
    }

    private static byte[] dataAad(
            String tenantId, String objectId) throws IOException {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(buffer);
        out.writeInt(FORMAT_VERSION);
        write(out, "data/AES-256-GCM");
        write(out, tenantId);
        write(out, objectId);
        out.flush();
        return buffer.toByteArray();
    }

    private static byte[] wrapAad(String ownerId) throws IOException {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(buffer);
        out.writeInt(FORMAT_VERSION);
        write(out, "dek-wrap/AES-256-GCM/PBKDF2-SHA256");
        write(out, ownerId);
        out.writeInt(ITERATIONS);
        out.flush();
        return buffer.toByteArray();
    }

    private static void write(
            DataOutputStream out, String value) throws IOException {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(bytes.length);
        out.write(bytes);
    }

    public static void main(String[] args) throws Exception {
        Console console = System.console();
        if (console == null) {
            throw new IllegalStateException(
                    "Run in a terminal with System.console()");
        }

        char[] oldPass = console.readPassword("Old passphrase: ");
        char[] newPass = console.readPassword("New passphrase: ");
        byte[] plaintext = "Protected document"
                .getBytes(StandardCharsets.UTF_8);

        byte[] originalDek = newDek();
        try {
            DataRecord data = encryptData(
                    originalDek, "tenant-42", "document-1001", plaintext);
            byte[] originalCiphertext = data.ciphertextAndTag();

            WrappedDek oldWrapper =
                    wrapDek(originalDek, oldPass, "owner-42");

            // Main no longer needs the initial raw DEK.
            Arrays.fill(originalDek, (byte) 0);

            WrappedDek newWrapper = changePassphrase(
                    oldWrapper, oldPass, newPass, "owner-42");

            byte[] recoveredDek =
                    unwrapDek(newWrapper, newPass, "owner-42");
            try {
                byte[] recovered = decryptData(
                        recoveredDek, data, "tenant-42", "document-1001");
                try {
                    System.out.println("Data unchanged: "
                            + MessageDigest.isEqual(
                                    originalCiphertext,
                                    data.ciphertextAndTag()));
                    System.out.println("Decryption successful: "
                            + MessageDigest.isEqual(
                                    plaintext, recovered));
                } finally {
                    Arrays.fill(recovered, (byte) 0);
                }
            } finally {
                Arrays.fill(recoveredDek, (byte) 0);
            }
        } finally {
            Arrays.fill(originalDek, (byte) 0);
            Arrays.fill(plaintext, (byte) 0);
            Arrays.fill(oldPass, '\0');
            Arrays.fill(newPass, '\0');
        }
    }
}
```

### 8.1. What does the code prove?

When run in an interactive terminal and supplied old/new passphrases:

```text
Data unchanged: true
Decryption successful: true
```

- `DataRecord` is encrypted once under the initial DEK.
- `WrappedDek` is replaced with a fresh wrapper containing a new salt and nonce.
- `changePassphrase()` **does not call `encryptData()`**, leaving the content nonce and ciphertext untouched.
- `unwrapDek(newWrapper, newPass, ...)` returns the exact same DEK and decrypts the existing record.
- `MessageDigest.isEqual` in the demo check compares bytes; it does not imply rollback protection.

**This is a one-DEK-per-record model.** If a single DEK encrypts multiple records, enforce unique nonces under that DEK and cap total usages; if an account owns many DEKs, rewrap all relevant keys.

### 8.2. Why use PBKDF2 in the example?

`PBKDF2WithHmacSHA256` is built into standard Java/JCA, making it convenient to demonstrate directly on Java 17. For new applications without compatibility or certification constraints, **evaluate Argon2id or scrypt** and tune parameters based on current security policy.

`ITERATIONS = 600_000` is purely an **illustrative value**, not a certified setting for every machine, application, and era. Password-based KDFs spend resources to raise offline attack cost; applications must also enforce attempt limits, timeouts, and DoS defenses.

### 8.3. What the example leaves unsolved

- **No database transactions:** `newWrapper` is not atomically persisted in place of the old one. Production needs compare-and-swap/versioning and crash recovery.
- **No multi-device sync:** does not handle cached DEKs, old wrappers on other devices, or backups.
- **No user authentication/authorization:** `ownerId` is illustrative; in reality derive it from a trusted session/workload.
- **No recovery:** forgetting the old passphrase prevents calling `changePassphrase()` unless another DEK unlock path was designed upfront.
- **No total zeroization guarantee:** `Arrays.fill` wipes only known arrays; `SecretKeySpec`, `Cipher`, providers, and heap/dumps can hold copies.
- **No Argon2id or multi-version KDF parameter management:** the example pins one format for readability; production needs migration and backwards compatibility.
- **No IAM/KMS/HSM:** omits tiered permissions of a key management system.
- **Does not prevent offline guessing:** an attacker holding a wrapped DEK can still test candidates outside the API, throttled only by KDF cost and passphrase strength.
- **Does not provide rollback protection:** an attacker holding an old wrapper could try restoring the older record unless versions are protected.

In production, never hard-code passphrases as `String` literals in source code. `Console.readPassword()` lowers the risk of putting passphrases into ordinary input `String`s, yet **does not guarantee zero memory copies remain**.

---

## 9. Safe passphrase changes at the storage layer

### 9.1. Do not swap just a single `wrapped_dek` column

Storage tables typically need these data groups:

| Group | Example fields | Rule |
|---|---|---|
| **Data encryption** | `dataCiphertext`, `dataNonce`, `dataAlgorithm`, `dataKeyId`, `dataFormatVersion` | Data can stay untouched when merely rewrapping the DEK. |
| **Password-derived wrapping** | `wrappedDek`, `wrapNonce`, `kdfSalt`, `kdfAlgorithm`, `kdfParams` | Update **together in the same transaction/version**. |
| **Ownership/context** | `tenantId`, `ownerId`, `objectId`, `purpose` | Must bind to AAD and business permissions. |
| **Revision/control** | `wrapperVersion`, `updatedAt`, `rotationEventId` | Supports optimistic concurrency, auditing, and anti-rollback. |

Never update `salt` without updating its matching `wrappedDek`; doing so derives a different KEK and locks out the data.

### 9.2. Recommended transaction workflow

```text
BEGIN
  SELECT wrapper, version WHERE ownerId = X
  Check caller authorization and key status
  UNWRAP DEK with old passphrase
  WRAP same DEK with new passphrase + fresh salt
  Self-verify new wrapper
  UPDATE wrapper, salt, nonce, params, version=version+1
         WHERE ownerId = X AND version = expectedVersion
  If 0 rows -> version conflict -> do not commit stale data
COMMIT
```

**Note:** avoid holding a database transaction open across an expensive KDF computation, especially under heavy load. Practical implementations read the record/version, perform the KDF and rewrap outside the transaction, and then execute a short **conditional update**. If the version changed during computation, discard the staged result, reload, and decide whether to retry per policy.

Ensure that:
- Wrapper and accompanying metadata update **as a single logical unit**.
- No committed state ever pairs a new salt with an old wrapped DEK.
- All writes bind owner/context and version.
- Crashes, transaction timeouts, and safe retries are handled.
- After the change, **the old passphrase is no longer accepted** by any unlock path remaining under your control.

### 9.3. Multiple devices, multiple wrappers

One DEK can have multiple wrapped copies:

```text
DEK
 ├─ wrapped_by_passphrase_phone
 ├─ wrapped_by_passphrase_laptop
 ├─ wrapped_by_recovery_key
 └─ wrapped_by_enterprise_KMS
```

Changing the passphrase on one wrapper **does not automatically revoke the other wrappers**. Designs must decide:

- Is the passphrase shared across all devices?
- How must offline devices holding DEKs and old wrappers sync or be revoked?
- Can the recovery key unwrap the same DEK?
- When closing an account or detecting compromise, which grants/devices must be invalidated?
- Under what retention schedule are cached/backed-up encrypted data and old wrappers purged?

Any system claiming "zero-knowledge" must transparently document whether recovery or enterprise access paths exist.

## 10. Recovery when passphrase is forgotten: a separate problem

### 10.1. With the old passphrase, rewrapping is straightforward

The user supplies the valid old passphrase. The application unwraps the DEK and rewraps it under the new KEK.

### 10.2. Forgotten old passphrase with a recovery key

If the system previously generated an **independent recovery key**, the DEK may also be wrapped under it:

```text
wrappedDEK_user = Wrap(KDF(passphrase_user), DEK)
wrappedDEK_recovery = Wrap(recoveryKEK, DEK)
```

When the user forgets their passphrase, the recovery flow authenticates them and uses the recovery key to unwrap the DEK and generate a new `wrappedDEK_user`.

Risks:

- The recovery key must be generated, stored, provisioned, and revoked securely.
- Anyone permitted to use the recovery key holds an access path to the data.
- Organizational custody of recovery keys alters user trust assumptions.
- Recovery may require MFA, multi-party approval, time bounds, auditing, and notifications.

### 10.3. No old passphrase and no recovery path

If the algorithm and system are sound, no valid secret remains to recover the DEK. **Resetting the login password cannot decrypt historical data.**

Never plant a hidden "admin reset backdoor" or store plaintext DEKs in the database solely to support forgotten passphrases. If the business requires recovery, design it explicitly into the architecture and risk model from day one.

## 11. Snapshots, backups, and rollback: hidden corners of rewrapping

### 11.1. Where do old wrappers linger?

After changing a passphrase, old wrappers can still reside in:

- Database backups.
- Object storage snapshots.
- Cross-instance caches.
- Offline devices.
- Event queues, dead-letter queues, or event sourcing logs.
- Disaster recovery replicas.
- Unredacted debug logs.
- User-downloaded data exports.

**Replacing the wrapper in the primary table does not erase those copies.** If the old passphrase leaked, anyone holding an old wrapper can still attempt to open the DEK.

### 11.2. Rollback defense requires trusted external state

An attacker with storage write access can restore `wrappedDEK_v1` along with its old metadata. If the verifier simply reads the swapped record without checking an external trusted version, the system may accept the old wrapper again.

Strict rollback protection requires:

- A **monotonic version/counter** or checkpoint protected outside the rollback-vulnerable storage region.
- Integrity-protected audit/rotation logs.
- Checking the active wrapper version before granting decryption.
- Consistent cross-region/instance version verification in distributed systems.

A version embedded **solely inside the replaceable blob** cannot stop rollback. AES-GCM AAD protects the integrity of one encryption, **not against substituting an entire older valid ciphertext**.

### 11.3. Should old backups be deleted?

Decisions must balance security, recoverability, retention obligations, and operations. Never blindly purge all backups on passphrase change without impact analysis.

On suspected old-key compromise:

1. Inventory backups/snapshots holding old wrappers.
2. Restrict access and protect backups independently.
3. Consider controlled backup re-encryption/rekeying and expiration workflows.
4. Ensure DR restores cannot reinstate weak states without version checks.
5. Document unrecoverable exposure (e.g., snapshots already exfiltrated by an attacker).

**You cannot remotely delete a backup already outside your control.**

---

## 12. Changing a passphrase differs from rotating a DEK

### 12.1. Rewrap

```text
C = AEAD_Encrypt(DEK_A, plaintext, nonceA, dataAAD)

oldWrapped = AEAD_Encrypt(KEK_OLD, DEK_A, nonceOld, wrapAAD)
newWrapped = AEAD_Encrypt(KEK_NEW, DEK_A, nonceNew, wrapAAD)

Afterward:
  C unchanged
  DEK_A unchanged
  oldWrapped replaced inside controlled systems
```

Appropriate when changing the unlock method/KEK while the **DEK remains trusted**.

### 12.2. Re-encrypting data

```text
plaintext = AEAD_Decrypt(DEK_A, C, nonceA, dataAAD)
DEK_B = CSPRNG()
nonceB = newNonceFor(DEK_B)
C2 = AEAD_Encrypt(DEK_B, plaintext, nonceB, dataAAD)

newWrapped = Wrap(KEK_NEW, DEK_B)
```

Appropriate when the **DEK is compromised**, encryption algorithms must migrate, or policy mandates rotating data keys. Requires handling transient plaintext, transactional writes, backups, and legacy retention/recovery.

### 12.3. A system may need both rewrapping and re-encryption

For example, when upgrading KDFs while switching AES modes:

1. Unwrap the DEK via an approved legacy path.
2. Decrypt all historical data under the legacy algorithm.
3. Generate a new DEK and re-encrypt using the chosen AEAD.
4. Derive/obtain a new KEK from the new passphrase/KMS and wrap the new DEK.
5. Transition metadata/records to the new version in a controlled manner.
6. Retire legacy reading paths only after restore testing and full migration.

The key is **explicitly identifying what changes passwords/KEKs versus what changes DEKs and payloads**, avoiding vague "rotation" labels that obscure scope.

## 13. KMS/HSM model: DEKs may not need a passphrase at all

In backend systems, DEKs are usually protected by KMS-managed KEKs rather than passphrase-derived keys:

```mermaid
flowchart TB
    Login["User password / IdP: user authentication"] --> Auth["Application authorization"]
    Auth --> App["Authorized workload"]
    KMS["KMS/HSM holds KEK"] -->|GenerateDataKey / Decrypt| App
    App --> DEK["Short-lived plaintext DEK in runtime"]
    DEK --> AES["AES-GCM over data"]
    AES --> Store["Ciphertext + wrapped DEK"]
```

In this model, **changing a user's login password does not necessarily alter KEKs, DEKs, or ciphertexts**. Passwords authenticate identity; workload IAM and KMS policies govern key usage.

Changing an IdP password may require revoking sessions/tokens, while encrypted data continues using the existing DEK/KMS setup.

### 13.1. Separating two questions

- **Who may log in?** → password verifier, MFA, IdP, sessions, access tokens.
- **Who can unlock the DEK?** → KEK/KMS policies, workload identity, or user passphrase-derived KEK, depending on architecture.

If an application couples the two, document dependencies clearly. For example, "reset password" might update only the IdP while zero-knowledge data remains undecryptable if the KDF passphrase is lost.

### 13.2. When using a symmetric KMS KEK

APIs such as `GenerateDataKey`, `Encrypt`, `Decrypt`, and wrap/unwrap vary across providers. KMS can manage key versions, policies, auditing, and KEK boundaries inside an HSM.

In many designs, **DEK rewrapping** can happen through an appropriate service without streaming large payloads through KMS. Verify:

- Does the KMS support direct re-encrypt/wrap?
- Does it return raw DEKs to the app or keep them inside the HSM?
- Which permissions govern `Decrypt`/`ReEncrypt`?
- Are metadata/encryption contexts properly protected?
- After rotating the KEK, remain old data and wrapped DEKs recoverable?
- Do rotation latency and backup/DR meet requirements?

Never assume every KMS shares identical APIs or automatically updates database wrappers upon rotation.

### 13.3. An HSM does not automatically fix a weak passphrase

If a wrapping key is derived from a weak passphrase and the wrapped DEK is stolen, attackers can mount offline attacks based on the format/scenario. Storing unrelated root keys inside an HSM does not strengthen a weak password path if that path still exists.

Conversely, if **only the HSM/KMS** can unwrap under a non-exportable KEK and the app holds no offline-crackable password wrap, the threat model shifts. Evaluate security against the **exact materials an attacker can actually obtain**.

## 14. Access control and auditing

### 14.1. Least privilege

| Role | Permitted | Avoid granting |
|---|---|---|
| Data-owning user | Change passphrase on own DEK after auth and valid unlock path. | Modifying another tenant's wrapper. |
| Data service | Read/write ciphertext, use DEKs within granted scope. | Reading raw DEKs for all tenants or altering KEK policies. |
| Key administrator | Manage key versions, KDF/KEK policies per process. | Reading business plaintext unnecessarily. |
| Recovery operator | Perform recovery within approved scope and time window. | Unaudited recovery rights or bulk DEK unwrapping. |
| Auditor | Inspect metadata, wrapper-change logs, and test outcomes. | Reading passphrases/raw DEKs, editing/deleting audit logs. |

On passphrase change, never rely on a client-supplied `ownerId`. Authenticate the caller, then verify record ownership and state server-side before updating wrappers.

### 14.2. What to audit

- Actor requesting the passphrase change, timestamp, and auth method (never log secrets).
- `ownerId`, `dataKeyId`, before/after `wrapperVersion`, and outcome.
- KDF/wrap algorithm versions—never raw passwords/KEKs/DEKs.
- Failed change attempts, attempt-limit breaches, or concurrent-update conflicts.
- Recovery events, grant issuances/removals, key policy updates, or key disabling.
- Backup/DR status and rollback indicators during sync.

**Never log** passwords, passphrases, KEK/DEK bytes, plaintext, recovery codes, or unnecessary sensitive KDF inputs. Salt and nonces are usually non-secret, yet that is no reason to dump every metadata blob indiscriminately into logs.

### 14.3. Rate limiting and offline attacks

An endpoint accepting old passphrase checks must enforce rate limits, backoff, and abuse controls. Still, once an attacker **captures the wrapped DEK, salt, KDF params, and authentication tag**, they can test passphrases offline on their own hardware. Therefore:

- Password-based KDFs must impose sufficient cost for target attacker hardware.
- User passphrases must be strong and not easily guessable/reused.
- Storage and wrapped DEKs still need IAM, encryption, monitoring, and export controls.
- Server/KMS peppers can be added, though this alters recovery and offline/zero-knowledge capabilities.
- Never treat login-page MFA as the **sole** defense against offline decryption if attackers obtain wrappers and know or guess the passphrase.

---

## 15. Common mistakes when changing passphrases

| Mistake | Consequence | Fix |
|---|---|---|
| Using `SHA256(passphrase)` as an AES key. | Cheap passphrase guessing, hard to upgrade. | Standardized password KDF with proper salt and cost. |
| Having no separate DEK, encrypting directly with KDF key, yet claiming rewrap suffices. | No wrapped DEK tier exists; changing passphrase forces changing payload key. | Design envelope encryption upfront or migrate via re-encryption. |
| Rewrapping even though raw DEK leaked. | Attackers still decrypt data under the old DEK. | Generate a new DEK, re-encrypt, and run incident response. |
| Changing passphrase while leaving old wrappers on uncontrolled devices/backups. | Old passphrase still unlocks data from old copies. | Inventory, revoke/limit old paths, control snapshots. |
| Updating salt and wrapped DEK in two separate transactions. | Cannot open DEK if only one part commits. | Atomic update/versioning and pre-commit verification. |
| Omitting versioning / compare-and-swap. | Concurrent changes cause lost updates or overwrite newer keys. | Conditional writes matching expected version. |
| Resetting login password after forgetting old one and claiming data remains unlockable. | No secret left to unwrap the DEK. | Separate login vs. recovery; describe trust model honestly. |
| Reusing an AES-GCM nonce under the same KEK. | Breaks GCM confidentiality and authenticity. | Fresh unique nonce per encryption under that key. |
| Taking AAD `tenantId` from attacker-controlled inputs. | Cross-tenant bypass despite valid GCM tags. | Source expected identity/context from authenticated state. |
| Accepting `kdfIterations=1` from untrusted metadata. | Downgrades guessing cost or causes operational flaws. | Algorithm/param allowlists and bounds; versioning. |
| Deleting old wrapper before verifying the new wrapper unwraps. | Data may become permanently locked. | Verify round-trip before conditional commit. |
| Lacking metadata rollback protection. | Attackers restore valid older wrappers. | Trusted versioning, checkpoints/audits outside rollback scope. |
| Rotating KEK in KMS and assuming DB-stored DEKs auto-rewrapped. | Old data still depends on old key versions. | Check KMS semantics; rewrap per plan. |
| Assuming rewrap is always a single step. | Systems with many DEKs must iterate over wrappers. | Inventory key hierarchy and plan batching/transactions. |
| Logging old/new passphrases in debug exceptions. | Direct leakage of user secrets. | Redaction and strict logging/telemetry controls. |

## 16. Case study: Multi-device document vault

### 16.1. Context

A Java application lets users:

- Encrypt multiple documents using per-folder DEKs.
- Unlock data with a personal passphrase.
- Sign in from laptops and phones.
- Change passphrases without re-uploading tens of GB of data.
- Support a clearly designed optional recovery path.
- Provide auditing and controls for lost devices.

### 16.2. Key design

```mermaid
flowchart TB
    Pass["User passphrase"] --> KDF["Policy Argon2id/scrypt/PBKDF2"]
    Salt["Unique salt + parameters"] --> KDF
    KDF --> UserKEK["User KEK"]
    UserKEK --> W1["Wrapped Folder DEK A"]
    UserKEK --> W2["Wrapped Folder DEK B"]
    W1 --> DA["DEK A -> encrypts folder A files"]
    W2 --> DB["DEK B -> encrypts folder B files"]
    Recovery["Separate recovery key, if enabled"] --> RW["Independent recovery wrappers"]
    RW --> W1
    RW --> W2
```

The diagram shows logical DEK unlock paths. Recovery wrappers **must not depend** on knowing the current passphrase if forgotten-passphrase recovery is required.

### 16.3. Passphrase change workflow

1. Authenticate the account and require the old passphrase or an approved recovery factor.
2. Verify authorization to modify wrappers for the affected DEKs.
3. Enumerate active wrapper versions and locks held across devices.
4. For each DEK, unwrap via an approved old path; generate a fresh salt, new KEK, and new wrapper.
5. Verify the new wrapper; persist versions and metadata in resumable batches/transactions.
6. Leave file ciphertexts untouched if DEKs are uncompromised and no algorithm migration is required.
7. Revoke old paths under your control, sync devices/sessions, and update anti-rollback checkpoints.
8. Log audit events, notify of the passphrase change, and review offline copies/backups.
9. Test opening existing files from a valid device after sync.

**If a stolen device cached plaintext DEKs**, changing the passphrase alone may not keep files that device could already open confidential. Revoke device/session access, evaluate data scope, and rotate DEKs where appropriate.

### 16.4. Threat model

| Attack | How does rewrapping help? | Limitations / what else is needed? |
|---|---|---|
| Attacker guesses login password via API | Not directly rewrapping's role. | IdP rate limits, MFA, session locks, strong auth. |
| Attacker steals wrapped DEK without knowing passphrase | KDF and AEAD raise cost/difficulty of recovering DEK. | Strong passphrase, memory-hard/costly KDF, storage protection. |
| Attacker obtains old wrapped DEK + old passphrase | **Does not rescue old snapshots**. | Incident response, scope leaked data, protect future versions. |
| Attacker extracts raw DEK from compromised device | **Does not protect** data encrypted under that DEK. | New DEK + re-encrypt affected data, device/cache controls. |
| Attacker restores wrapper from old backup | Does not stop rollback alone. | Trusted version/checkpoint, backup policy, sync. |
| Crash mid-write during passphrase change | Non-atomic updates risk locking data. | Round-trip verify, CAS, transactions, or recovery path. |
| KMS recovery role compromised | Attacker may unwrap DEKs if policy permits. | Least privilege, approvals, audits, limit recovery scope. |

## 17. Production checklist

### Cryptographic design

- [ ] Independent **random DEKs** encrypt content, avoiding direct passphrase-derived KEKs for bulk files when rewrapping is needed.
- [ ] Password-based KDF selected and tuned appropriately (Argon2id/scrypt/PBKDF2 per policy).
- [ ] Fresh salt and versioned parameters on passphrase changes.
- [ ] Wrapped DEKs protected via authenticated encryption/wrapping, never treating Base64 as encryption.
- [ ] AES-GCM/AEAD uses fresh unique nonces per key.
- [ ] AAD binds owner/tenant/object/purpose from trusted context.
- [ ] DEKs/KEKs never appear in source code, plaintext DB columns, logs, or telemetry.

### Passphrase changes

- [ ] Caller has valid identity and authorization for the key/object.
- [ ] Authorized unwrap path exists: old passphrase or pre-designed recovery.
- [ ] Rewrapping preserves the DEK when there is no sign of DEK compromise.
- [ ] Verified opening the DEK with the new passphrase before committing.
- [ ] Wrapper, salt, nonce, params, and version updated atomically.
- [ ] Compare-and-swap/versioning guards concurrent changes.
- [ ] Known how many DEKs require rewrapping across the key hierarchy.
- [ ] Devices, caches, sessions, recovery paths, and old wrappers handled per policy.
- [ ] Never treating rewrapping as a remedy when raw DEKs leaked.
- [ ] Never confusing "passphrase changed successfully" with "all old snapshots are safe."

### Operations and recovery

- [ ] Backups include recovery plans for valid key versions and metadata.
- [ ] Rollback/version checks enforced outside tamperable storage regions.
- [ ] Auditing covers key wrapper updates, KDF migrations, recovery grants, and failed attempts.
- [ ] Endpoint rate limits paired with offline guessing mitigations.
- [ ] Forgotten-passphrase workflow honestly communicates zero-knowledge/recovery limits.
- [ ] Runbooks ready for leaked old passphrases, old wrappers, raw DEKs, or user devices.
- [ ] KMS/HSM policies and decrypt permissions audited, with outage plans.
- [ ] Tested decrypting historical data after passphrase rotation and DR.

## 18. Self-check questions

**Question 1.** When changing a passphrase, why might you avoid re-encrypting 100 GB of documents?

**Hint:** documents are encrypted under an independent DEK. The passphrase only derives a KEK wrapping the DEK; replacing the KEK and wrapper leaves the DEK and ciphertext unchanged.

**Question 2.** In a passphrase → KDF → AES key model encrypting files directly, can you simply rewrap?

**Hint:** there is no independent wrapped DEK to rewrap. Changing the passphrase-derived key forces re-encrypting the files or migrating the architecture.

**Question 3.** An attacker already holds the old passphrase and an old wrapped DEK snapshot. After the user changes their passphrase, can the old snapshot still be decrypted?

**Hint:** likely yes. Server-side rewrapping does not alter snapshots already held by the attacker.

**Question 4.** If the raw DEK leaked, will setting a new passphrase stop reading ciphertexts encrypted under that DEK?

**Hint:** no. You must generate a new DEK and re-encrypt the corresponding data, while addressing already-exfiltrated historical data.

**Question 5.** Why must you generate a fresh salt and rewrap the DEK with AEAD instead of just updating a `password` field?

**Hint:** a new passphrase produces a new KEK per the KDF; you must produce the matching wrapped DEK and metadata so future decryption works.

**Question 6.** A user forgets their passphrase and has no recovery key. Can a "reset" decrypt their old data?

**Hint:** with no other DEK unlock path, recovery is impossible under sound cryptographic assumptions.

**Question 7.** Does the AES-GCM nonce used to wrap the DEK have to match the content nonce to preserve the old DEK?

**Hint:** no. The wrap nonce belongs to the KEK tier and the content nonce belongs to the DEK tier; rewrapping requires a fresh wrap nonce per strategy.

**Question 8.** Why is storing `wrapperVersion=2` inside a single blob insufficient to prevent rollback?

**Hint:** an attacker can swap the entire blob with a valid older version. You need trusted checkpoints/versions stored outside the rollback-vulnerable boundary.

**Question 9.** In a backend using KMS KEKs, a user changes their login password. Do KEKs and DEKs necessarily need rotating?

**Hint:** no, if the password strictly authenticates the user and KMS permissions are independent. Revoke login sessions/tokens per policy.

## 19. Core takeaways

**Changing a passphrase does not necessarily change the DEK** when data is encrypted under an independent DEK and the passphrase merely derives a KEK protecting that DEK. The proper flow is **unwrap with old KEK → derive new KEK via password KDF and fresh salt → rewrap the same DEK → verify → commit wrapper and metadata atomically**. Data ciphertexts can stay byte-for-byte unchanged.

Yet **rewrapping changes the key-protection layer**, not a cure-all for every incident. If a DEK leaked, you need a new DEK and data re-encryption. If an attacker already holds old wrappers, ciphertexts, and the old passphrase, changing the passphrase today cannot revoke access to old snapshots. Safe operations must manage **KDFs, versions, nonces, AAD, recovery, backups, caches, KMS/HSM permissions, auditing, and rollback protection**.

### Foundational references

- **NIST SP 800-57 Part 1**, *Recommendation for Key Management* — key classification, lifecycle, rotation, revocation, and destruction.
- **NIST SP 800-132**, *Recommendation for Password-Based Key Derivation: Part 1: Storage Applications* — password-based key derivation for storage.
- **RFC 8018**, *PKCS #5: Password-Based Cryptography Specification Version 2.1* — PBKDF2 and password-based encryption.
- **RFC 9106**, *Argon2 Memory-Hard Function for Password Hashing and Proof-of-Work Applications* — Argon2 and cost parameters.
- **RFC 5869**, *HMAC-based Extract-and-Expand Key Derivation Function (HKDF)* — contrasting high-entropy IKM derivation with password KDFs.
- **NIST SP 800-38D**, *Recommendation for Galois/Counter Mode (GCM) and GMAC* — nonce/IV, AAD, and authentication tag rules.
- **OWASP Password Storage Cheat Sheet**, **Cryptographic Storage Cheat Sheet**, and **Key Management Cheat Sheet** — guidance for building secure storage and key management systems.
