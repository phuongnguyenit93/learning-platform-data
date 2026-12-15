# Authenticated encryption

> **Chapter:** Symmetric Cryptography  
> **Topic:** Authenticated encryption  
> **Scope:** SECURITY_KEY_MANAGEMENT_FUNDAMENTALS — exploring data protection with symmetric cryptography combined with key lifecycle management, KMS/HSM, envelope encryption, access control, and auditing.

## 1. Why is encryption alone not enough?

Suppose an e-commerce system encrypts shipping addresses before storing them in a database. Thanks to a secret key, someone capturing the ciphertext cannot easily read the contents. Yet the application must still answer a critical question: **did anyone tamper with the ciphertext before decryption?**

Using an encryption mode that provides only confidentiality means modifying ciphertext bytes can produce corrupted decryption output, targeted content alterations, or unpredictable processing errors. Certain modes even enable structured plaintext manipulation without knowing the key.

**Authenticated encryption (AE)** combines **confidentiality** with **cryptographic integrity and key-based message authenticity**. Practically speaking: the decryptor accepts plaintext only when cryptographic authentication proof is valid. If ciphertext or authenticated data is altered, decryption must fail.

The most common form is **Authenticated Encryption with Associated Data (AEAD)**. AEAD simultaneously protects:

- **Plaintext:** content to keep confidential, such as a shipping address.
- **Associated data (AAD):** context that does not require encryption but must resist tampering or swapping, such as `tenantId`, `objectId`, or format version.
- **Authentication tag:** cryptographic proof computed from the key, nonce, plaintext/ciphertext, and AAD per the algorithm.

For instance, `tenantId=company-A` may sit outside the ciphertext so the system can route records. If the tenant value is included in AAD, altering it to `company-B` causes verification to fail **when the decryptor supplies the expected tenant context**.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish plain encryption, MACs, digital signatures, and AEAD.
2. Explain key, nonce/IV, AAD, ciphertext, and authentication tag in AES-GCM.
3. Describe why repeating a nonce with the same key is a severe flaw.
4. Use AES-GCM properly in Java 17, handling authentication errors without returning plaintext.
5. Combine AEAD with DEK/KEK, KMS/HSM, envelope encryption, access control, and auditing.
6. Design rotation, anti-replay, and encrypted-data recovery policies.

---

## 2. What do AE and AEAD actually guarantee?

### 2.1. Three commonly cited properties

| Property | Question | How does AEAD help? |
|---|---|---|
| **Confidentiality** | Can someone without the key read plaintext? | Encrypts content into ciphertext under the proper key. |
| **Integrity** | Can ciphertext or AAD be modified undetected? | Tag is checked on decryption; an invalid tag must be rejected. |
| **Message authenticity** | Was the message created by a party capable of using the right key? | A valid tag provides proof under the shared secret key, within the algorithm's security assumptions. |

**AEAD does not by itself authenticate end-user identity.** If two services both hold the same DEK, either can produce valid ciphertext. The tag only indicates data was created or modified by a party authorized to use the key—not which specific individual acted.

**AEAD does not automatically prevent replay.** A previously valid ciphertext can be resent or re-stored, and cryptographic verification still succeeds if inputs match. To prevent replay or rollback, systems must additionally manage sequence numbers, versions, protocol nonces, idempotency, storage state, or controlled timestamps.

**AEAD does not provide digital signatures.** An AEAD verifier usually needs the same secret key; a party with that key can also forge valid data. When public verification, separation of signer and verifier, or legal-grade proof is needed, digital signatures and PKI under an appropriate model may be required.

### 2.2. Things AEAD cannot replace

| Need | What must be added |
|---|---|
| Knowing which orders a user is allowed to view | Business authentication and authorization. |
| Knowing a record is the latest, not an old restored copy | Reliably managed version/sequence numbers, atomic update conditions. |
| Preventing resubmission of a valid payment command | Nonce/request ID, idempotency, transaction state checks. |
| Keeping DEKs/KEKs safe | KMS/HSM, access control, key lifecycle, and runtime hardening. |
| Verifying a document signed by an individual/organization | Digital signatures, private keys, and corresponding identity verification. |
| Stopping compromise of a server actively decrypting data | Application/OS security, permissions, monitoring, and minimizing plaintext exposure. |

A system can use standard AES-256-GCM correctly and still lose data if keys leak, a role has overly broad decryption permissions, or an endpoint skips tenant access checks.

## 3. Plain encryption, MAC, and authenticated encryption

### 3.1. Encryption-only

```text
plaintext -- Encrypt(Kenc, IV) --> ciphertext
ciphertext -- Decrypt(Kenc, IV) --> plaintext
```

Encryption protects confidentiality under the algorithm and mode assumptions. Never infer integrity just because ciphertext looks unreadable. Modes like CTR or CBC **do not provide authentication by themselves**; modified structures can cause distinct vulnerabilities depending on the mode.

### 3.2. MAC-only

```text
message + Kmac -- MAC --> tag
message + tag + Kmac -- Verify --> valid / invalid
```

A MAC like HMAC-SHA-256 protects integrity and key-based message authenticity, **without hiding message contents**.

### 3.3. Combining Encrypt-then-MAC

In a properly analyzed combined construction:

```text
                 +----------------+
plaintext ------>| Encrypt(Kenc)  |------> ciphertext
                 +----------------+
                                  |
AAD + nonce + ciphertext --------+----> MAC(Kmac) ---> tag
```

The receiver verifies the tag before using decryption output. Separate keys and formats are required, properly binding nonce/IV, metadata, and field lengths. Hand-rolling encryption–MAC combinations is highly error-prone, so new applications should **prefer standardized AEAD algorithms and vetted libraries**.

Three historical compositions are *Encrypt-then-MAC*, *MAC-then-Encrypt*, and *Encrypt-and-MAC*. They do not inherently provide equivalent guarantees. Security depends on algorithms, operation order, attack models, and exact authenticated byte framing. Never swap one composition for another inside an existing protocol.

### 3.4. Integrated AEAD

```text
               key + nonce + plaintext + AAD
                              |
                          AEAD-Encrypt
                              |
                       ciphertext + tag
                              |
               key + nonce + ciphertext + AAD
                              |
                          AEAD-Decrypt
                              |
                   plaintext or verification error
```

AEAD supports **one unified cryptographic interface**. Two common practical algorithms are AES-GCM and ChaCha20-Poly1305.

---

## 4. Components of an AEAD operation

| Component | Role | Secret? | Key security requirements |
|---|---|---|---|
| **Key (DEK)** | Symmetric key for encryption and authentication. | **Yes.** | Correct length/algorithm, high entropy, protected from exposure, rotated appropriately. |
| **Nonce/IV** | Value distinguishing encryption calls under the same key. | Usually **no**. | Must satisfy the algorithm's uniqueness/non-reuse rule. |
| **Plaintext** | Content to protect. | Depends on data type. | Do not store/log beyond necessary scope. |
| **AAD** | Data outside ciphertext that still needs authentication. | **Not inherently.** | Decryption must use exact AAD; avoid ambiguity in format/context. |
| **Ciphertext** | Encrypted data. | Does not need key-level secrecy, though metadata/length can leak info. | Keep intact with correct version and origin. |
| **Authentication tag** | Verification value generated by the algorithm. | Usually no. | Must be checked in full, never skipped or arbitrarily truncated. |

### 4.1. Nonce/IV is not another key

A **nonce** is typically stored alongside ciphertext. For AES-GCM, the common choice is a **96-bit (12-byte)** nonce/IV. The foremost requirement is **never reusing the same nonce with the same key**.

Severe mistake:

```text
AES-GCM(K, nonce-123, plaintext-A, aad-A) -> ciphertext-A
AES-GCM(K, nonce-123, plaintext-B, aad-B) -> ciphertext-B  # WRONG
```

Reusing a nonce in GCM under the same key can reveal plaintext relationships and enable tag forgery, breaking core security guarantees. Having different AAD on the two calls **does not fix** a colliding nonce.

Nonces can be managed in two ways depending on scale:

- **Secure random generation:** fits when each DEK is used sparingly and collision probability is controlled; at high volume, collision probability grows via the birthday effect.
- **Structured/counter allocation:** guarantees uniqueness within a key's scope, but requires multi-instance coordination, restart/rollback resilience, and proper counter partitioning.

Never hardcode a fixed zero nonce across calls. Never let multiple instances share a key with counters starting at 0 without guaranteed unique partitioning.

### 4.2. AAD needs a consistent format

For example, binding ciphertext to a tenant and order:

```text
tenantId = "tenant-42"
orderId  = "order-1024"
purpose  = "shipping-address"
version  = 1
```

Build AAD using an **unambiguous** format, such as length-prefixed fields. Never concatenate strings arbitrarily like `tenantId + orderId`: pairs `("ab","c")` and `("a","bc")` both produce `"abc"`.

AAD is not encrypted. Never put passwords, bearer tokens, private keys, sensitive personal data, or plaintext DEKs into AAD or KMS encryption contexts if they may be logged or stored with ciphertext.

**AAD must come from trusted context.** If an attacker alters both `tenantId` in the record and the AAD value the application uses, successful AEAD verification does not prove the caller has permission for that tenant. The application must pass `expectedTenantId` from the authenticated session during decryption and check permissions beforehand.

### 4.3. The tag must be checked before trusting plaintext

With AES-GCM in Java/JCA, `Cipher.doFinal()` in decrypt mode typically throws `AEADBadTagException` when verification fails. Applications must treat this as a **decryption failure**, returning no partial plaintext and never swallowing the error to continue.

Some streaming decryption APIs emit bytes before tag verification finishes. **Never forward these bytes to users or business logic until the full tag is authenticated.** In the Java demo below, `doFinal()` runs over the full payload to avoid this risk.

## 5. How does AES-GCM work?

**AES-GCM** is an AEAD mode combining:

- **AES in counter mode** to convert plaintext into ciphertext.
- **GHASH** and GCM rules to produce/verify an authentication tag over ciphertext, AAD, and length fields per specification.

Conceptual model:

```mermaid
flowchart LR
    K["AES key"] --> E["AES-GCM"]
    N["Nonce unique to key"] --> E
    P["Plaintext"] --> E
    A["AAD"] --> E
    E --> C["Ciphertext"]
    E --> T["Authentication tag"]
    C --> D["AEAD-Decrypt"]
    T --> D
    N --> D
    K --> D
    A --> D
    D --> O["Plaintext or authentication error"]
```

Key characteristics:

1. **AES key:** typically 128 or 256 bits depending on security needs, platform, and policy.
2. **Nonce:** 96 bits is the standard size, with an efficient processing path in GCM.
3. **Tag:** use full sufficient length per spec/policy; 128-bit tags are standard in modern systems.
4. **AAD:** can be empty, but if used, both sides must supply identical bytes and ordering.
5. **Ciphertext and tag:** often bundled into one byte array in libraries like Java/JCA, though some libraries return the tag separately.
6. **Per-key/nonce and message-length limits:** must obey spec and implementation caps; never assume one DEK can encrypt unlimited data.

**Never use AES/ECB/PKCS5Padding** "for simplicity"; ECB fails to hide repeating data patterns and provides no authentication. **AES/CBC/PKCS5Padding** alone is also not AEAD and is prone to flaws without proper authentication.

### 5.1. Why are colliding nonces especially dangerous in GCM?

GCM uses a CTR-style cipher for encryption; repeating a nonce with the same key repeats the keystream. Two ciphertexts reveal the XOR of their plaintexts. At the same time, GCM's authentication structure becomes severely weakened, creating ciphertext/tag forgery risks. Thus **never treat a nonce as arbitrary filler**.

Even with a full 128-bit tag and 256-bit AES key, **reusing a nonce breaks the design**. Increasing key length does not repair this flaw.

### 5.2. Should DEKs be reused?

Yes, provided **key scope**, total encryption counts, nonce allocation, and algorithm limits are controlled. In envelope encryption, using a **fresh DEK per object or small group** lowers per-key nonce collision risks and bounds exposure if a DEK leaks.

If a shared long-lived DEK encrypts billions of records, a provably unique nonce architecture and scheduled rotation before reaching limits are required; random 96-bit nonces do not provide absolute guarantees at that scale.

## 6. ChaCha20-Poly1305 and algorithm selection

**ChaCha20-Poly1305** is a standardized AEAD combining the ChaCha20 stream cipher with the Poly1305 MAC. The IETF variant in RFC 8439 uses a 256-bit key and 96-bit nonce. Like AES-GCM, it requires **never reusing a nonce under the same key**.

| Criterion | AES-GCM | ChaCha20-Poly1305 |
|---|---|---|
| Mechanism type | AES counter mode combined with GCM authentication. | ChaCha20 stream cipher combined with Poly1305. |
| Common keys | 128 or 256 bits. | 256 bits. |
| Common nonce | 96 bits. | 96 bits in IETF variant. |
| AAD | Yes. | Yes. |
| Common tag | 128 bits. | 128 bits. |
| Performance | Can be very fast with AES hardware acceleration. | Often suited for software without dedicated AES acceleration. |
| What to avoid | Nonce reuse with same key, skipping tag, wrong AAD. | Nonce reuse with same key, skipping tag, wrong AAD. |

Java 17 provides JCA/JCE APIs for `AES/GCM/NoPadding` and, depending on installed providers, `ChaCha20-Poly1305`. When choosing an algorithm, inspect system policies, provider support, data exchange formats, hardware, interoperability, and KMS/HSM support.

Another option is **AES-GCM-SIV** (RFC 8452), offering stronger resistance to accidental nonce reuse within specific assumptions/bounds. However, it is a **distinct algorithm**, cannot be inferred from `AES/GCM/NoPadding`, is not guaranteed in all Java providers, and does not eliminate the requirement for proper nonce design.

Never "invent" algorithms by tweaking tags, nonces, or combining primitives by intuition.

---

## 7. AEAD encryption and decryption workflow

### 7.1. Writing a record

```mermaid
sequenceDiagram
    participant App as Application
    participant Key as KMS or Key Store
    participant DB as Database
    App->>Key: Request DEK or key usage permission
    Key-->>App: Authorized DEK
    Note over App: Prepare plaintext and AAD from trusted context
    Note over App: Generate nonce never used with this DEK
    Note over App: AEAD-Encrypt(DEK, nonce, plaintext, AAD)
    App->>DB: Store ciphertext, tag, nonce, metadata, and wrapped DEK if any
```

Core steps:

1. Verify the application is operating on the right tenant and object.
2. Select a DEK with suitable purpose and scope.
3. Generate a nonce using a strategy guaranteeing **no collision with the same DEK**.
4. Encrypt via AEAD using consistently formatted AAD.
5. Persist ciphertext, nonce, tag, key identifier, format version, and required fields.
6. Minimize how long plaintext and plaintext DEKs remain in memory.

### 7.2. Reading a record

```mermaid
sequenceDiagram
    participant User as User/API
    participant App as Application
    participant DB as Database
    participant Key as KMS or Key Store
    User->>App: Request to view record
    Note over App: Authenticate and authorize user permissions
    App->>DB: Fetch encrypted payload
    DB-->>App: Ciphertext + tag + nonce + metadata
    App->>Key: Retrieve matching DEK per workload permissions
    Key-->>App: DEK if allowed
    Note over App: AEAD-Decrypt(ciphertext, expected AAD)
    alt Tag valid
        App-->>User: Authorized plaintext
    else Tag invalid
        App-->>User: Reject; return no plaintext
    end
```

**Never construct AAD solely from untrusted fields inside the ciphertext record and treat verification success as sufficient.** Enforce user permissions and validate identifier fields against expected authenticated values at the application layer.

### 7.3. What should a record format contain?

Illustrative packaging example:

```json
{
  "formatVersion": 1,
  "algorithm": "AES-256-GCM",
  "kmsKeyId": "orders-prod",
  "wrappedDek": "<base64-of-encrypted-data-key>",
  "nonce": "<base64-of-12-byte-value>",
  "ciphertextAndTag": "<base64-of-bytes>",
  "tenantId": "tenant-42",
  "objectId": "order-1024",
  "purpose": "shipping-address"
}
```

This is a sample format only, not a decryptable record. `wrappedDek` is a **DEK encrypted by a KEK**, not a raw DEK. Storing `wrappedDek` alongside ciphertext is standard in envelope encryption when KEKs and unwrap permissions are properly guarded.

Real designs must specify:

- `formatVersion` to determine parsing and AAD construction rules.
- `algorithm` must be **restricted via an allowlist from trusted configuration**. Never let a record arbitrarily request weaker modes.
- `kmsKeyId` and `wrappedDek` must be bound to keys the application is permitted to use; unauthorized edits must not escalate access.
- `nonce` has the proper length and **is never reused when encrypting under the same DEK**.
- Which bytes comprise `ciphertextAndTag`, whether the tag is appended or separate, Base64 framing, and size limits.
- Which metadata fields belong in AAD; serialization must stay consistent across versions.
- Old records must remain readable across key rotations and format upgrades.

## 8. Java 17: complete AES-GCM with AAD and tag verification

The example below uses Java 17, `javax.crypto`, and `SecureRandom`. It demonstrates application-layer AEAD given a provided DEK. In production, DEKs are created/protected via KMS and **must have a non-colliding nonce strategy if one DEK performs multiple encryptions**.

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;

import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class AesGcmRecordCrypto {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final int IV_SIZE_BYTES = 12;    // 96-bit GCM nonce
    private static final int TAG_SIZE_BITS = 128;   // 128-bit tag
    private static final int FORMAT_VERSION = 1;

    public record EncryptedRecord(
            int formatVersion,
            String keyId,
            String tenantId,
            String objectId,
            byte[] iv,
            byte[] ciphertextAndTag) {
        public EncryptedRecord {
            iv = iv.clone();
            ciphertextAndTag = ciphertextAndTag.clone();
        }
        @Override public byte[] iv() {
            return iv.clone();
        }
        @Override public byte[] ciphertextAndTag() {
            return ciphertextAndTag.clone();
        }
    }

    private AesGcmRecordCrypto() {}

    public static SecretKey createDemoDataKey()
            throws GeneralSecurityException {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256);
        return generator.generateKey();
    }

    public static EncryptedRecord encrypt(
            SecretKey dek,
            String keyId,
            String tenantId,
            String objectId,
            byte[] plaintext)
            throws GeneralSecurityException, IOException {

        // Suitable only when encryption count per DEK is bounded.
        // At high volume, use a designed unique-IV allocation strategy.
        byte[] iv = new byte[IV_SIZE_BYTES];
        RANDOM.nextBytes(iv);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.ENCRYPT_MODE,
                dek,
                new GCMParameterSpec(TAG_SIZE_BITS, iv));

        cipher.updateAAD(aad(keyId, tenantId, objectId));
        byte[] ciphertextAndTag = cipher.doFinal(plaintext);

        return new EncryptedRecord(
                FORMAT_VERSION,
                keyId,
                tenantId,
                objectId,
                iv,
                ciphertextAndTag);
    }

    public static byte[] decrypt(
            SecretKey dek,
            EncryptedRecord record,
            String expectedKeyId,
            String expectedTenantId,
            String expectedObjectId)
            throws GeneralSecurityException, IOException {

        // expected... values must come from authenticated context.
        if (record.formatVersion() != FORMAT_VERSION
                || !expectedKeyId.equals(record.keyId())
                || !expectedTenantId.equals(record.tenantId())
                || !expectedObjectId.equals(record.objectId())) {
            throw new GeneralSecurityException(
                    "Unexpected encrypted record metadata");
        }

        byte[] iv = record.iv();
        if (iv.length != IV_SIZE_BYTES) {
            throw new GeneralSecurityException("Invalid IV length");
        }

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.DECRYPT_MODE,
                dek,
                new GCMParameterSpec(TAG_SIZE_BITS, iv));

        cipher.updateAAD(
                aad(expectedKeyId, expectedTenantId, expectedObjectId));

        // If ciphertext, tag, or AAD is wrong, doFinal throws authentication error.
        // Return no plaintext to caller before doFinal succeeds.
        return cipher.doFinal(record.ciphertextAndTag());
    }

    private static byte[] aad(
            String keyId, String tenantId, String objectId)
            throws IOException {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(buffer);

        out.writeInt(FORMAT_VERSION);
        writeString(out, "shipping-address");
        writeString(out, keyId);
        writeString(out, tenantId);
        writeString(out, objectId);
        out.flush();

        return buffer.toByteArray();
    }

    private static void writeString(
            DataOutputStream out, String text) throws IOException {
        byte[] value = text.getBytes(StandardCharsets.UTF_8);
        out.writeInt(value.length);
        out.write(value);
    }
}
```

Minimal invocation:

```java
import java.nio.charset.StandardCharsets;
import javax.crypto.SecretKey;

SecretKey dek = AesGcmRecordCrypto.createDemoDataKey();

AesGcmRecordCrypto.EncryptedRecord record =
        AesGcmRecordCrypto.encrypt(
                dek,
                "dek-order-1024",
                "tenant-42",
                "order-1024",
                "Giao đến địa chỉ A".getBytes(StandardCharsets.UTF_8));

// In a real system, check read permission for order-1024 before this line.
byte[] decrypted = AesGcmRecordCrypto.decrypt(
        dek, record,
        "dek-order-1024",
        "tenant-42",
        "order-1024");

System.out.println(new String(decrypted, StandardCharsets.UTF_8));
```

### 8.1. Why is this example safer than a bare `Cipher.doFinal()` call?

- Uses `AES/GCM/NoPadding`, an AEAD mechanism.
- Generates a 12-byte nonce from `SecureRandom` per encryption. **Not a universal uniqueness guarantee at all scales**; keys reused frequently require limits and an appropriate nonce strategy.
- Configures a 128-bit tag.
- AAD binds purpose, key ID, tenant ID, and object ID with length prefixes to eliminate ambiguity.
- On decryption, validates record metadata against **expected** values, then computes AAD from trusted values.
- `doFinal` returns plaintext only when GCM verification passes; modifying AAD, ciphertext, or tag throws an error.
- Defensively clones `iv`/`ciphertextAndTag` arrays inside the record to prevent external callers from mutating stored bytes through array references.

### 8.2. What the example does not yet do

This code is **not a complete production design**:

- `createDemoDataKey()` creates a DEK inside one process; no KMS, no DEK wrapping, and no durable key storage for recovery.
- Does not persist record format to a database, and has no Base64/binary serializer with size bounds.
- Does not implement authentication, authorization, tenant checks, or request auditing.
- Has no nonce allocator for high ciphertext volume under the same DEK; high load needs a provably unique strategy.
- Does not cover version migration, key rotation, KMS retries, quotas, or multi-region availability.
- `SecretKey` objects, plaintext, and copies in memory may remain until JVM garbage collection; absolute zeroization cannot be assumed.
- Has no anti-replay/rollback protection: a valid old AES-GCM record can still decrypt successfully.

When handling errors, catch `AEADBadTagException` to record the failure category and return a generic application error, but **never log plaintext, raw keys, or potentially sensitive data**.

### 8.3. Self-test ciphertext tampering

Given a valid `record`, try flipping one byte in `ciphertextAndTag` while keeping key, nonce, and AAD intact. Decryption must fail. Similarly, changing `expectedTenantId` from `tenant-42` to `tenant-43` must be rejected.

Note: this exercise tests only the **authentication failure path** and AAD binding. It does not replace testing nonce uniqueness, error handling, access control, or the full protocol.

## 9. Authentication failure: handling bad tags properly

A tag mismatch can originate from:

- Modified or truncated ciphertext/tag.
- Wrong AAD, differing serialization, version, or tenant/object.
- Wrong DEK, wrong `keyId`/key version.
- Altered IV/nonce or corrupted record.
- Storage, network, or deployment bugs.

**Do not automatically assume every bad tag is a malicious attack**; it may be a technical bug. Treat it, however, as data that is **no longer authenticated**.

Proper handling:

1. Abort decryption; return no partial plaintext.
2. Return a generic error to the caller, avoiding leaking sensitive details.
3. Log minimal audit metadata: correlation ID, record type, allowed key ID, error code, and environment.
4. Measure error rates; alert on spikes or clustering around a tenant/key.
5. During investigation, verify format versions, AAD serialization, rotation state, and potential storage corruption before drawing conclusions.

**Never fall back to AES-CBC/ECB decryption or return ciphertext as plaintext** when a tag fails. Algorithm migration policies must rely on trusted formats and controlled migration.

## 10. AEAD and envelope encryption in key management

In systems managing many data objects, AEAD is commonly combined with **envelope encryption**:

- **DEK (Data Encryption Key):** AES-GCM key encrypting and authenticating payloads.
- **KEK (Key Encryption Key):** higher-tier key wrapping/unwrapping DEKs.
- **KMS:** manages KEKs, policies, IAM, rotation, and key operation audits.
- **HSM:** can provide a hardware boundary protecting KEKs or higher-level keys depending on architecture.

```mermaid
flowchart TD
    H["KMS/HSM manages KEK"] --> W["Wrap/Unwrap DEK"]
    W --> D["DEK provisioned to application per permissions"]
    D --> A["AES-GCM with nonce and AAD"]
    P["Plaintext"] --> A
    AAD["AAD: tenant + object + purpose"] --> A
    A --> C["Ciphertext + tag"]
    W --> ED["Wrapped DEK"]
    C --> S[("Database / Object Storage")]
    ED --> S
```

### 10.1. Write flow with KMS

```mermaid
sequenceDiagram
    participant App as Application
    participant KMS
    participant Store as Storage
    App->>KMS: GenerateDataKey(KEK, context)
    KMS-->>App: Plaintext DEK + wrapped DEK
    Note over App: AES-GCM(DEK, fresh nonce, plaintext, AAD)
    App->>Store: ciphertext, tag, nonce, wrapped DEK, key ID
    Note over App: Minimize plaintext DEK lifetime
```

### 10.2. Read flow with KMS

```mermaid
sequenceDiagram
    participant App as Application
    participant Store as Storage
    participant KMS
    App->>App: Authenticate user and record read permissions
    App->>Store: Read encrypted payload
    Store-->>App: Ciphertext, tag, nonce, wrapped DEK, metadata
    App->>KMS: Decrypt/Unwrap DEK with matching context
    KMS-->>App: Plaintext DEK if policy allows
    App->>App: AES-GCM-Decrypt with trusted AAD
    App-->>App: Use plaintext only if tag is valid
```

With this pattern, the database typically holds only the **wrapped DEK**, not the raw DEK. If the database is leaked, attackers do not automatically gain decryption access. However, if a workload is compromised and has overly broad `Decrypt` API access, an attacker can ask KMS to unwrap large volumes of DEKs.

**KMS does not replace business authorization.** KMS permissions only determine whether a workload may use a KEK; whether an end user may view a specific record remains the application's check.

### 10.3. KEK rotation is not DEK rotation

Suppose `ciphertext-A` is encrypted with `DEK-A`, and `DEK-A` is wrapped under `KEK-v1`:

```text
Initial:
  C = AES-GCM-Encrypt(DEK-A, P, nonce-A, AAD)
  W1 = Wrap(KEK-v1, DEK-A)

Rotate KEK, rewrap:
  C remains unchanged
  W2 = Wrap(KEK-v2, DEK-A)

If DEK-A was exposed:
  Generate DEK-B, unused nonce-B with DEK-B
  C2 = AES-GCM-Encrypt(DEK-B, P, nonce-B, AAD)
  W2 = Wrap(KEK-v2, DEK-B)
```

Merely switching a KEK alias neither guarantees old DEKs have been rewrapped nor makes a leaked DEK safe. **If a DEK is compromised, assess data scope and re-encrypt using a new DEK.**

During rotation, the system must retain the ability to resolve the right KEK/version to decrypt old data until migration/rewrap is verified complete.

---

## 11. AEAD key lifecycle from generation to destruction

| Phase | Design question | Recommended controls |
|---|---|---|
| **Generation** | Where are DEKs/KEKs generated, with what entropy? | CSPRNG, KMS/HSM, approved algorithm and length; separate usage purposes. |
| **Provisioning** | Which workloads may use the DEK? | IAM, TLS, workload identity, key policies, and encryption context. |
| **Storage** | Can raw DEKs be written to DBs/logs? | Store only wrapped DEKs under envelope encryption; minimize secret copies. |
| **Usage** | Can nonces collide? Is AAD bound to context? | Standard AEAD, cap DEK usage counts, handle tag failures safely. |
| **Rotation** | Does KEK or DEK need replacing? Is old data readable? | Key versioning, rewrap, re-encrypt when needed, migration testing. |
| **Revocation** | Who may no longer decrypt? | Revoke roles/grants, disable keys appropriately, handle cached DEKs. |
| **Destruction** | Will it cause data loss or backup gaps? | Verify data dependencies, backups, DR, and approved deletion workflow. |

### 11.1. KMS/HSM does not automatically erase cached DEKs

Once a plaintext DEK reaches the application, it can reside in heap, native buffers, dumps, or caches. **Disabling a KEK in KMS does not make already-issued plaintext DEKs vanish.** DEK caches must have clear scope, TTL, incident revocation handling, and policies.

If data deletion requires key destruction (*cryptographic erasure*), verify no copies of key material, plaintext, or unintended recovery paths survive. Deleting a single key ID row does not guarantee secure erasure.

### 11.2. Backup and recovery

To recover an AES-GCM record, all of the following are needed:

- Intact ciphertext and tag.
- Correct nonce/IV.
- AAD reconstructible **byte-for-byte** in the right context.
- Right DEK, or wrapped DEK plus KEK/version able to unwrap it.
- Format, algorithm, and key ID metadata.
- Workload access permissions in the recovery environment.

A backup containing intact ciphertext but missing the KEK or lacking how to reconstruct AAD is **undecryptable**. DR drills must execute real decryption and tag checks rather than only verifying backup files exist.

## 12. AEAD, access control, and auditing

### 12.1. Least privilege principle

| Principal | Reasonable permissions | Avoid granting by default |
|---|---|---|
| Order-writing service | `GenerateDataKey` or encrypt within the orders domain. | Policy administration, KEK deletion, decrypting all tenants. |
| Order-reading service | Unwrap DEK for authorized data after business permission check. | Decrypt across every data domain/environment. |
| Key administrator | Create/rotate/disable per workflow. | Implicit permission to read customer plaintext. |
| Security auditor | Read key metadata and logs. | Raw keys, `Decrypt`, and log deletion rights. |
| Incident responder | Time-bound emergency permissions, fully logged. | Broad, permanent permissions. |

**A ciphertext with a valid tag can still belong to another tenant.** AEAD only validates content against the AAD provided by the verifier; the API must authenticate the caller and verify authorization for `tenantId` and `objectId` before calling decryption.

### 12.2. What should be audited?

Log at an appropriate level:

- Principal/workload calling KMS, timestamp, key ID, and API (`GenerateDataKey`, `Decrypt`, `DisableKey`, etc.).
- Permission changes, rotations, disables, key deletions, and grant issuance.
- Unusual spikes in tag/format failures by service or tenant.
- Unexpected decryption rates, access denials, and out-of-region access.
- Correlation IDs and non-sensitive business states.

**Never log raw DEKs, plaintext, private keys, bearer tokens, or secret-bearing encryption contexts.** Sensitive fields can accidentally leak via SDK debug logs or application error messages; inspect both logging and telemetry.

### 12.3. Failure behavior when KMS is unavailable

- KMS timeout or throttling: bounded retries with backoff/jitter if the operation is safely retryable.
- Permission denied: reject and inspect configuration; never fall back to a broader global key.
- Unable to unwrap old DEK: check key version, rotation state, and recovery plan.
- Bad GCM tag: reject plaintext, never skip verification.
- Unreachable KMS: accept reduced availability if policy requires **fail closed**; never store plaintext temporarily "to keep running."

## 13. Four common AEAD design mistakes

### 13.1. Reusing a nonce with the same key

A development team sets the nonce to the current timestamp in seconds. Two requests arriving within the same second using a shared DEK collide on nonce. This is a dangerous flaw even though **timestamps generally increase**, because concurrency breaks uniqueness.

**Fix:** design per-key unique nonces: atomic allocation, instance partitioning, or rotating DEKs frequently enough alongside bounded random nonces.

### 13.2. Building AAD solely from untrusted data

A record holds a `tenantId` and valid ciphertext. A tenant B user alters a URL parameter to request tenant A's record. The application pulls AAD from the record and decrypts without verifying tenant permissions. The tag still validates, but data is exposed due to broken authorization.

**Fix:** verify tenant and read rights from the authenticated session/workload; compare record metadata against expected values before decryption; build AAD from trusted values.

### 13.3. Ignoring tag errors or using plaintext before verification finishes

A streaming API emits bytes early. The application processes partial chunks before reaching the trailing tag. An attacker can force the system to act on unauthenticated plaintext.

**Fix:** buffer plaintext in a trusted boundary until the full authentication tag is verified. If data is too large to buffer, design **chunked AEAD** where each chunk has a unique nonce, its own tag, and metadata binding sequence/chunk count/entirety per a vetted protocol.

### 13.4. Assuming encryption protects data when keys are stolen

An application stores plaintext DEKs in the same database table as ciphertext. When the DB is breached, the attacker takes both. AEAD executed its math properly, yet key management failed.

**Fix:** protect KEKs in KMS/HSM, store wrapped DEKs, grant decrypt rights per workload, and minimize plaintext DEK lifetime.

## 14. Less obvious but important risks

| Risk | Why might AEAD still fall short? | Remediation |
|---|---|---|
| **Replay/rollback of valid records** | Tag is valid for old data; AEAD does not know which record is latest. | Reliably managed versions/counters/transaction states. |
| **Size side-channel leakage** | Ciphertext roughly reveals plaintext length. | Assess metadata/traffic analysis; pad/batch if threat model requires. |
| **Format/AAD changes across deployments** | Old data fails to decrypt even with intact keys. | Version formats and AAD, plan migrations and compatibility tests. |
| **Cross-tenant DEK misuse** | Broad KMS role can unwrap multi-tenant data. | IAM, key scoping, encryption context, and business authorization. |
| **Loss of KEK/old versions** | Wrapped DEKs cannot open, causing data loss. | Plan rotation/rewrap and test DR before deletion. |
| **Keys and nonces appearing in logs** | Raw DEK exposed; nonces aren't secret but logs reveal context. | Redact secrets, audit logging and telemetry. |
| **Same DEK/nonce across regions** | Two regions issue colliding IVs after failover or restore. | Nonce allocator with unique partitions and anti-rollback. |
| **Too many ciphertexts per key** | Cumulative probabilistic and algorithmic limits. | Cap invocations, monitor, narrow DEK scope. |
| **Using AEAD in place of digital signatures** | Any party holding the shared key can create valid ciphertext/tags. | Add digital signatures if public-key proof or signer attribution is needed. |

### 14.1. Does AEAD protect metadata integrity?

**Only what enters the authenticated input is protected.** If `algorithm`, `recordVersion`, `tenantId`, or `purpose` sits outside AAD and outside ciphertext, an attacker can alter them without causing AEAD verification to fail in the intended way.

Not every piece of metadata belongs in AAD, but fields governing algorithm selection, semantics, permissions, and plaintext interpretation need **trusted binding**.

### 14.2. Unique nonces do not equal anti-replay

A valid ciphertext with a unique nonce can still be replayed verbatim. When a record is replayed, the nonce is a previously used nonce rather than **a fresh encryption operation**; tag verification still succeeds. Anti-replay is a separate responsibility from **ensuring unique nonces at encryption time**.

---

## 15. Case study: protecting shipping addresses in a multi-tenant system

Suppose an e-commerce platform stores shipping info for multiple stores. Requirements:

- Staff may view only data belonging to authorized stores.
- Database administrators cannot directly read the data.
- Keys can rotate while older orders remain readable.
- Tampering or cross-tenant record swapping is detectable.
- Auditing and incident recovery are supported.

### 15.1. Proposed design

**Step 1.** The application manages workload identities by environment. KMS holds KEK `orders-prod` with policies restricting `GenerateDataKey`/`Decrypt`.

**Step 2.** Each order has its own DEK or an appropriately small-scoped DEK. The application receives an ephemeral plaintext DEK over a secure channel plus a wrapped DEK from KMS.

**Step 3.** The application encrypts `shippingAddress` with AES-256-GCM, a fresh nonce, and AAD containing `formatVersion`, `tenantId`, `orderId`, and `purpose=shipping-address` in an unambiguous encoding.

**Step 4.** Store ciphertext+tag, nonce, wrapped DEK, key ID, and versioned metadata. Never store plaintext DEKs.

**Step 5.** When viewing an order, the API authenticates the user, checks tenant and specific read rights, then retrieves the DEK from KMS and decrypts with AAD built from expected trusted data.

**Step 6.** KEK rotation uses key versions and a rewrap plan. If a DEK leaks, assess re-encrypting with a new DEK.

**Step 7.** Audit KMS calls, tag failures, unauthorized access, and policy changes; rehearse DR across both ciphertext and key versions.

### 15.2. Analyzing three scenarios

| Scenario | What is protected? | What else is needed? |
|---|---|---|
| Unauthorized DB read | Ciphertext and wrapped DEK do not leak plaintext while KMS/DEKs stay uncompromised. | KMS policies, protecting KEK/DEK, access monitoring. |
| Attacker modifies tenant ID in record | Tag fails if tenant ID is bound via expected AAD. | Session-based tenant authorization; never trust self-declared metadata. |
| Attacker replaces record with a valid older ciphertext | AES-GCM still verifies successfully. | Version/rollback guard outside the replaceable record. |

**Architectural conclusion:** AEAD protects individual payloads under a key and authenticated context; KMS protects key usage rights; the application protects identity, read authorization, and business-state freshness. All three layers must work together.

## 16. Production AEAD implementation checklist

### Algorithms and data

- [ ] Use standard library-supported AEAD, such as AES-GCM or ChaCha20-Poly1305.
- [ ] Never use AES-ECB or bare AES-CBC for data needing authentication.
- [ ] Specify exact key, nonce, and tag lengths per algorithm.
- [ ] Enforce **non-repeating nonces per DEK** across threads, instances, regions, and restores.
- [ ] Cap encryption invocations/data blocks per DEK per specification and threat model.
- [ ] Bind critical metadata via unambiguously formatted, versioned AAD.
- [ ] Verify tags in full; never use plaintext before verification completes.
- [ ] Never trust arbitrary algorithms/key IDs requested by untrusted payloads.

### Key management

- [ ] DEKs generated via CSPRNG or KMS; KEKs protected per KMS/HSM policies.
- [ ] Separate DEKs from KEKs and isolate encryption keys from MAC/signing keys.
- [ ] Store wrapped DEKs and key IDs for envelope encryption; never store plaintext DEKs alongside ciphertext.
- [ ] Control workload identities and least-privilege KMS permissions.
- [ ] Plan rotation/rewrap/re-encrypt and maintain readability for old data.
- [ ] Manage DEK caches, memory lifetime, logs, dumps, and recovery.
- [ ] Define disable, revoke, and destroy workflows, checking backups before destruction.

### Application and operations

- [ ] Check business authentication and authorization prior to decryption.
- [ ] Do not confuse AAD with access-control policies.
- [ ] Include anti-replay/rollback mechanisms when data requires freshness.
- [ ] Bound ciphertext sizes and handle tag errors safely.
- [ ] Emit KMS audit logs and anomaly alerts without logging secrets.
- [ ] Test DR: ciphertext, nonce, AAD, wrapped DEK, key versions, and decrypt permissions.
- [ ] Test tampering ciphertext/tag/AAD bytes, wrong tenant, wrong key, missing key, and KMS outages.

## 17. Self-check questions

**Question 1.** Which properties does AES-GCM provide, and which does it not provide?

**Hint:** protects confidentiality, integrity, and key-based message authenticity under proper usage assumptions. Does not by itself provide user authorization, anti-replay/rollback, or digital signatures.

**Question 2.** Can nonces and AAD be public?

**Hint:** normally yes. Nonces must satisfy per-key uniqueness; AAD is unencrypted yet authenticated, so keep confidential details out of AAD.

**Question 3.** Two AES-GCM requests use the same key and nonce, but different AADs. Is this safe?

**Hint:** no. Distinct AADs do not repair nonce reuse in GCM.

**Question 4.** A tenant B user obtains tenant A's ciphertext. If the tag is valid, should plaintext be returned?

**Hint:** no. The API must verify read authorization and bind AAD to the expected tenant from trusted context.

**Question 5.** Does rotating a KEK force re-encrypting payloads with a new DEK?

**Hint:** not automatically. Rewrapping the DEK can suffice if the DEK remains secure; if the DEK was compromised, evaluate re-encrypting data with a new DEK.

**Question 6.** Why does properly encrypting a file with AES-GCM not automatically detect restoration of an older file version?

**Hint:** the old ciphertext and old tag remain valid. A trusted external version/state check is needed to prevent rollback.

## 18. Core takeaways

**Authenticated encryption** combines data encryption with integrity checking and key-based authenticity. **AEAD** extends this capability to authenticate associated data (**AAD**) without encrypting the AAD. With AES-GCM, proper handling of **key, nonce, AAD, ciphertext, and tag** dictates real security; in particular, never repeat a nonce under the same key and never ignore authentication errors.

In a key-protection system, **AEAD secures each individual payload**, while KMS/HSM and envelope encryption handle key generation, storage, access control, rotation, and recovery. Authentication, authorization, auditing, and anti-replay/rollback controls remain essential across the remaining layers. Security comes from integrating all these layers properly and testing failure paths as well.

### References

- **NIST SP 800-38D**, *Recommendation for Block Cipher Modes of Operation: Galois/Counter Mode (GCM) and GMAC* — GCM mode, tags, IVs, and usage limits.
- **RFC 5116**, *An Interface and Algorithms for Authenticated Encryption* — AEAD model, API, and nonce conventions.
- **RFC 8439**, *ChaCha20 and Poly1305 for IETF Protocols* — ChaCha20-Poly1305 AEAD.
- **RFC 8452**, *AES-GCM-SIV: Nonce Misuse-Resistant Authenticated Encryption* — an AEAD variant more tolerant of nonce errors within documented bounds.
- **NIST SP 800-57 Part 1**, *Recommendation for Key Management* — lifecycle, classification, and key policies.
- **OWASP Cryptographic Storage Cheat Sheet** and **OWASP Key Management Cheat Sheet** — applying cryptography and protecting keys in applications.
