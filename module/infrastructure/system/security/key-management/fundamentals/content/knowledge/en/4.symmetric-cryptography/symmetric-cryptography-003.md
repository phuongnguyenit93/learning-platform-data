# AES-GCM: Authenticated Symmetric Encryption and Secure Key Management

When encrypting customer details, order data, or backups, hiding the contents alone is not enough. The system also needs to detect whether ciphertext has been tampered with, swapped, or decrypted under an improper context. **AES-GCM (Advanced Encryption Standard – Galois/Counter Mode)** is an authenticated symmetric encryption mode (*Authenticated Encryption with Associated Data*, abbreviated **AEAD**): a single encryption operation provides **plaintext confidentiality** along with **cryptographic integrity and authenticity checks for the ciphertext and associated data**.

AES-GCM is widely used to protect application data, network packets, and stored records. However, the security of AES-GCM strictly depends on how **key material**, **nonce/IV**, **authentication tag**, and **associated data (AAD)** are managed. In particular, **reusing the same nonce with the same AES-GCM key can severely break both confidentiality and authenticity**.

In module **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, this lesson connects AES-GCM to the key lifecycle from generation, provisioning, storage, usage, rotation, and revocation to destruction; and explains the role of KMS/HSM, envelope encryption, access control, and auditing.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain what AES-GCM is, what it protects, and how it differs from plain AES-CBC encryption.
2. Distinguish **AES key**, **nonce/IV**, **AAD**, **ciphertext**, and **authentication tag**.
3. Design non-colliding nonces within the scope of **the same key**, even with multiple instances, retries, and crash recovery.
4. Perform AES-GCM encryption/decryption in Java 17 with AAD and handle authentication failures.
5. Use AES-GCM together with DEKs, KEKs, KMS/HSM, and rotation/recovery workflows without conflating data encryption with key management.

## 2. What is AES-GCM?

**AES** is a symmetric block cipher using one secret key to encrypt and decrypt. AES has a **128-bit block size** and supports **128-, 192-, or 256-bit** key lengths. **GCM** is a mode of operation for the AES block cipher that combines a **counter-mode (CTR)-like** mechanism for encryption with **GHASH**-based authentication to produce an authentication tag.

Do not call GCM an asymmetric key algorithm: the exact same **AES secret key** is used at both encryption and decryption ends. The specification **AES-256-GCM** means a **256-bit AES key**, while the AES block size remains 128 bits.

Conceptual form of an AEAD operation:

~~~text
Encrypt(
    key        = AES secret key,
    nonce      = unique value for this key,
    plaintext  = data to keep confidential,
    aad        = data to authenticate but not encrypt
) -> ciphertext + authenticationTag

Decrypt(
    key, nonce, ciphertext, authenticationTag, aad
) -> plaintext if authentication succeeds
   -> authentication error if key/nonce/ciphertext/tag/aad is invalid
~~~

### 2.1. Two security commitments of AEAD

| Property | How does AES-GCM achieve it? | Limits to understand |
|---|---|---|
| **Confidentiality** | Hides plaintext content using the AES key and nonce | Reusing a nonce with the same key can leak relationships between plaintexts |
| **Integrity/authenticity** | Authentication tag detects modifications to protected data upon decryption | Does not prove **sender identity** like a digital signature; all parties holding the same symmetric key can produce valid tags |
| **AAD binding** | AAD data is included in tag computation without being encrypted | AAD is not kept secret; both sides must supply the exact same AAD bytes |
| **Replay resistance** | **Not built in** | Intact old ciphertext can be replayed and still verify successfully; requires sequence IDs/versions/policies at the application layer |

AES-GCM **does not replace IAM, authorization, digital signatures, or KMS**. Someone authorized to call a decryption service can read plaintext via the API even if they cannot extract raw key bytes from an HSM.

## 3. Five components to manage accurately

| Component | Role | Secret? | Notes |
|---|---|---|---|
| **AES key** | Secret key material used to encrypt and authenticate | **Yes** | Generate using CSPRNG/KMS; do not put in code, logs, or record metadata |
| **Nonce/IV** | Varying input for each encryption operation with a key | No | 96 bits (12 bytes) is the typical choice for GCM; **must be unique within the same key** |
| **Plaintext** | Data to protect | Usually yes | Do not log or expose to unauthorized parties |
| **AAD** | Metadata that is authenticated but **not encrypted** | Not by AEAD | E.g., tenant ID, data type, record ID, key ID/version following canonical rules |
| **Authentication tag** | Authentication value for ciphertext and AAD | No | Commonly 128 bits (16 bytes); never ignore tag verification results |
| **Ciphertext** | Encrypted data | Not a key | Commonly stored alongside nonce, tag, and required metadata |

A nonce is not a key and does not need to be hidden. However, **never reuse a nonce with the same key**, even if two encryptions have different plaintexts or occur on different machines. The tag can be stored with the ciphertext; exposing the tag does not expose the key.

### 3.1. Encryption and decryption flow

~~~mermaid
flowchart LR
    P["Plaintext"] --> E["AES-GCM Encrypt"]
    K["Secret AES key"] --> E
    N["Unique nonce / key"] --> E
    A["AAD"] --> E
    E --> C["Ciphertext"]
    E --> T["Authentication tag"]
    C --> D["AES-GCM Decrypt + Verify"]
    T --> D
    K --> D
    N --> D
    A --> D
    D -->|Tag valid| OK["Plaintext"]
    D -->|Tag invalid| FAIL["Reject decryption"]
~~~

In Java/JCA, when using **AES/GCM/NoPadding**, calling **Cipher.doFinal** during encryption typically returns **ciphertext concatenated with the tag** in the same byte array; packaging may differ across libraries and protocols. If storing a **ciphertextWithTag** field, do not assume the tag is stored separately.

### 3.2. Why does GCM not need padding?

AES has a 16-byte block size, but GCM runs its encryption step in counter-stream fashion, so it handles plaintexts whose length is not a multiple of 16 bytes. That is why Java uses the transformation name **AES/GCM/NoPadding**. **NoPadding** does not mean integrity is unchecked; GCM still generates and verifies the authentication tag.

## 4. Nonce/IV: the critical condition for AES-GCM

With a fixed AES key, GCM turns the nonce and counters into a keystream XORed with plaintext. If **the same key + same nonce** repeat, the keystreams repeat. Two ciphertexts can then reveal the relationship:

\[
C_1 \oplus C_2 = P_1 \oplus P_2
\]

for the portions encrypted with the same keystream. If one plaintext is known or guessable, an attacker can deduce the contents of the other plaintext. Nonce reuse also has severe consequences for **GCM authentication**, potentially enabling tag forgery under suitable attack conditions. Therefore this is not a bug that "only weakens security slightly."

### 4.1. 96-bit nonce and 128-bit tag

- **96-bit (12-byte) nonce** is the standard form, processed efficiently by GCM and favorable for interoperability.
- **128-bit (16-byte) tag** is a sound default in most new systems. Some standards allow shorter tag lengths, but shortening the tag reduces anti-forgery margin and imposes stricter usage limits.
- AES key lengths of 128 or 256 bits **cannot compensate** for nonce collision flaws; upgrading from AES-128 to AES-256 does not fix a broken nonce design.
- Nonces can be stored publicly alongside ciphertext. What matters is **no collision per encryption under the same key**, not "absolute randomness of the nonce."

### 4.2. Two common nonce allocation strategies

| Nonce strategy | Pros | Conditions that must be controlled |
|---|---|---|
| **96-bit random via CSPRNG** | Simple, no need to share counters across instances | Collision probability grows with encryption count under the same key; must cap invocations per key and rotate keys on time |
| **Deterministic, non-repeating nonce (unique counter/sequence)** | Provably collision-free when allocated properly | Must coordinate across instances, persist across crashes/restores, prevent resets, rollover, and prefix overlap |

Example 96-bit deterministic nonce layout: a **unique partition prefix within the key's scope** combined with a monotonically increasing counter. If using two instances, they must never pick the same prefix independently. If restoring a snapshot rolls the counter back, new records could reuse a previously spent nonce. Allocation, durable state persistence, and post-failover reuse prevention are required.

When using random nonces, collision probability follows the *birthday* effect: approximately, after \(n\) encryptions with one key, the probability of at least one 96-bit nonce collision is about \(n(n-1)/2^{97}\) while the probability remains small. Thus it is false that "96 bits is enough for unlimited encryptions." GCM guidance such as **NIST SP 800-38D** sets conditions and invocation limits depending on IV construction; production designs must enforce tighter limits when policies or providers require them.

**Never generate nonces solely from timestamps, user IDs, plaintext hashes, or counters that reset on startup.** Do not reuse a nonce for a retry request if the retry actually performs a **new encryption** under the same key. To handle retries, either store the encrypted result idempotently or allocate a safe fresh nonce.

### 4.3. When to rotate keys instead of incrementing nonces?

Nonces only need to be unique **within the scope of one key**: two distinct AES keys can use the same nonce value without causing a same-key reuse flaw. However, a key lifecycle must cap operation counts and data volume per policy. When approaching nonce limits, operation counts, lifetime limits, or suspected leakage, create a **new DEK/key version** and stop encrypting new data with the old key. Old data still needs a suitable decryption mechanism.

## 5. AAD: binding encrypted data to the right context

**Associated Authenticated Data (AAD)** is data authenticated by GCM but **not encrypted**. The decrypting side must provide the **exact AAD byte sequence used during encryption**. Changing even a single byte causes tag verification to fail with overwhelming probability.

Suppose a ciphertext holds customer information belonging to tenant A:

| Field | Include in AAD? | Rationale |
|---|---|---|
| **tenantId** | Yes, if tenant binding is needed | Prevents ciphertext misuse across tenants when the application validates the true tenant |
| **objectId / recordId** | Yes, if data location binding is needed | Mitigates swapping ciphertext between different records |
| **keyId / keyVersion** | Possible and often useful | Ties verification to the referenced key/version used |
| **schemaVersion / formatVersion** | Recommended when formats evolve over time | Prevents mis-parsing different content versions |
| **secret plaintext** | **No** | AAD is unencrypted; plaintext belongs in the encrypted input |

**AAD does not replace authorization checks.** For instance, request B passing `tenantId=A` must not cause the application to blindly pass `AAD=A` and decrypt tenant A's data. The tenant must be derived from **authenticated identity** and access policy before constructing AAD.

Field order, encoding, numeric types, letter casing, and JSON serialization can all alter AAD bytes. For multiple fields, use a normalized, **versioned, length-prefixed** format or a clear canonical encoding. Avoid joining strings with arbitrary delimiters: if data contains the delimiter, two distinct sets of values can produce the same byte string.

## 6. Java 17 example: AES-256-GCM with AAD and tag verification

The code uses **Java Cryptography Architecture (JCA)** and runs on JDK 17+. It demonstrates AES-GCM storage structure and binding **tenant, key ID, and key version** into AAD. For visibility, the program generates an in-memory key; production systems must integrate with a key issuer/KMS and enforce proper usage permissions.

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Base64;
import java.util.List;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class AesGcmExample {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final int NONCE_SIZE = 12; // 96 bits
    private static final int TAG_BITS = 128;

    public record EncryptedRecord(
            String keyId,
            String keyVersion,
            String nonceBase64,
            String ciphertextWithTagBase64
    ) {}

    // Stable structured AAD: each UTF-8 field is length-prefixed.
    // Encryptor and decryptor must use the same formatVersion and field order.
    private static byte[] aad(String tenantId, String keyId,
                              String keyVersion) throws Exception {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        try (DataOutputStream data = new DataOutputStream(out)) {
            for (String field : List.of(
                    "format-v1", "AES-256-GCM",
                    tenantId, keyId, keyVersion)) {
                byte[] value = field.getBytes(StandardCharsets.UTF_8);
                data.writeInt(value.length);
                data.write(value);
            }
        }
        return out.toByteArray();
    }

    public static EncryptedRecord encrypt(
            SecretKey dek, String tenantId, String keyId,
            String keyVersion, byte[] plaintext) throws Exception {
        byte[] nonce = new byte[NONCE_SIZE];
        RANDOM.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, dek,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad(tenantId, keyId, keyVersion));

        // With JCA: ciphertext and authentication tag are in the same byte[].
        byte[] ciphertextWithTag = cipher.doFinal(plaintext);
        return new EncryptedRecord(
                keyId,
                keyVersion,
                Base64.getEncoder().encodeToString(nonce),
                Base64.getEncoder().encodeToString(ciphertextWithTag));
    }

    public static byte[] decrypt(SecretKey resolvedDek,
                                 String authenticatedTenant,
                                 EncryptedRecord record) throws Exception {
        byte[] nonce = Base64.getDecoder().decode(record.nonceBase64());
        if (nonce.length != NONCE_SIZE) {
            throw new GeneralSecurityException("Invalid nonce length");
        }

        byte[] ciphertextWithTag = Base64.getDecoder()
                .decode(record.ciphertextWithTagBase64());
        if (ciphertextWithTag.length < TAG_BITS / 8) {
            throw new GeneralSecurityException("Missing authentication tag");
        }

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, resolvedDek,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad(authenticatedTenant,
                record.keyId(), record.keyVersion()));
        return cipher.doFinal(ciphertextWithTag);
    }

    public static void main(String[] args) throws Exception {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256);
        SecretKey demoDek = generator.generateKey();

        EncryptedRecord stored = encrypt(
                demoDek, "tenant-42", "customer-data-key", "v1",
                "Thông tin bí mật".getBytes(StandardCharsets.UTF_8));

        byte[] restored = decrypt(demoDek, "tenant-42", stored);
        System.out.println(new String(restored, StandardCharsets.UTF_8));

        try {
            decrypt(demoDek, "tenant-OTHER", stored);
            throw new IllegalStateException("Must reject wrong tenant");
        } catch (AEADBadTagException expected) {
            System.out.println("Wrong tenant AAD rejected");
        }

        // Never log demoDek.getEncoded(), raw DEKs, or real plaintext.
    }
}
~~~

Save the program as **AesGcmExample.java** and run:

~~~bash
javac AesGcmExample.java
java AesGcmExample
~~~

The sample output includes the recovered plaintext and **Wrong tenant AAD rejected**. Changing ciphertext, tag, nonce, key, or AAD normally causes verification to fail—in JCA typically via **AEADBadTagException**.

### 6.1. Critical points when moving from demo to production

1. **Encryption keys must be resolved properly.** In the demo, **decrypt** is passed **resolvedDek** directly. The strings **keyId** and **keyVersion** neither locate the key themselves nor prove the caller is allowed to decrypt. The KMS/repository layer must perform resolution, tenant checks, and authorization before using the key.
2. **Random nonces are not for unlimited encryptions.** The example generates a 12-byte random nonce per call, fine for a demo. Real systems must track/cap invocations **per DEK** and implement rotation or deterministic unique nonce allocation.
3. **AAD must be packaged identically on both sides.** The code uses length-prefixed UTF-8 strings and a format version. If changing algorithms, schemas, or AAD formatting, version it and preserve the ability to read old data.
4. **Never return plaintext before tag verification finishes.** If a streaming library/pipeline emits partial bytes before AEAD finishes, never release unauthenticated bytes to APIs, files, or business logic.
5. **Tag failures must be handled as authentication errors.** Do not fall back to unauthenticated modes, ignore tag errors, or print plaintext or secrets to logs.
6. **Strings and byte[] holding plaintext remain in memory.** The simple example does not clear sensitive data/GC. Real systems must minimize plaintext lifetime and restrict heap dumps, traces, and logs.
7. **AES-GCM does not provide digital signatures.** If recipients need public-key author verification or independent proof between parties, digital signatures or an appropriate authentication protocol may need to be added.

## 7. AES-GCM and envelope encryption with KMS/HSM

In an **envelope encryption** design, the application uses a **DEK (Data Encryption Key)** to encrypt data with AES-GCM. Another key, a **KEK (Key Encryption Key)**, protects the DEK via an appropriate **wrap/unwrap** mechanism. The KEK is typically held and used inside a KMS/HSM.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant KMS as KMS/HSM holding KEK
    participant DB as Database/Object storage
    App->>KMS: GenerateDataKey(KEK ref, context)
    KMS-->>App: Plaintext DEK + wrapped DEK (if API supports)
    App->>App: AES-GCM Encrypt(plaintext, DEK, nonce, AAD)
    App->>DB: ciphertext+tag, nonce, wrapped DEK, metadata
    Note over App: Minimize plaintext DEK lifetime in memory
    App->>DB: Read record when decryption is needed
    DB-->>App: ciphertext+tag, nonce, wrapped DEK, metadata
    App->>KMS: Decrypt/Unwrap(wrapped DEK, context)
    KMS-->>App: Plaintext DEK if authorized
    App->>App: AES-GCM Decrypt + Verify(AAD, tag)
~~~

This flow **illustrates KMS APIs that return a plaintext DEK**; not every KMS/HSM behaves identically. In some models, cryptographic operations run inside the trust boundary and the application receives only the result.

| Component stored with record | Role | Is it key material? |
|---|---|---|
| **ciphertext + tag** | Encrypted data and authentication tag | No |
| **nonce** | Parameter for the GCM encryption operation | No |
| **wrapped DEK** | DEK protected by the KEK | **Yes, in encrypted form** |
| **keyId, keyVersion, algorithm, formatVersion** | Metadata identifying how to read/recover | No |
| **AAD context** | Context to reconstruct identically upon decryption | No; typically readable in plaintext |
| **KEK in KMS/HSM** | Key protecting DEKs | **Yes, secret** |

Illustrative record example; all Base64 strings are **placeholders, not real keys**:

~~~json
{
  "formatVersion": 1,
  "algorithm": "AES-256-GCM",
  "keyId": "kms/customer-data-kek",
  "keyVersion": "v3",
  "wrappedDek": "<BASE64_WRAPPED_DEK>",
  "nonce": "<BASE64_12_BYTE_NONCE>",
  "ciphertextWithTag": "<BASE64_CIPHERTEXT_PLUS_16_BYTE_TAG>",
  "aadContext": {
    "tenantId": "tenant-42",
    "objectId": "customer-123"
  }
}
~~~

**wrappedDek is not harmless metadata.** It is protected key material; if the KEK is compromised or unwrap permissions are abused, the DEK and associated data can be exposed. **Base64 is merely an encoding**, not cryptographic protection.

If a record stores metadata fields like **keyId** and **objectId**, AAD should bind security-relevant fields to the ciphertext, and those values must be verified against the **authenticated context**. Never accept a tenantId from an arbitrary request and blindly decrypt for that tenant. If the KMS context also acts as AAD for DEK wrapping, reconstruct that exact context when unwrapping; it is a **separate** protection layer from the application's AES-GCM AAD.

### 7.1. What does KMS/HSM solve?

- **Material management:** generating/importing keys, prohibiting or restricting export, executing wrap/unwrap, assigning IDs/versions.
- **Access control:** allowing operations by service account, role, tenant, purpose, time, and policy.
- **Lifecycle:** enabling, rotating, disabling, scheduling destruction per service capabilities.
- **Auditing:** recording KEK usage, policy changes, imports/exports, and administrative actions.

KMS/HSM **does not automatically ensure** the application generates unique nonces or constructs correct AAD for external AES-GCM. Conversely, properly implemented AEAD will not save data if the **Decrypt** API is granted too broadly.

## 8. AES-GCM key lifecycle: generation, usage, rotation, revocation, and destruction

~~~mermaid
flowchart TD
    A["Generate random DEK or obtain from KMS"] --> B["Register key ID, version, purpose, owner"]
    B --> C["Store securely / wrap DEK with KEK"]
    C --> D["Encrypt with fresh nonce, valid AAD, 128-bit tag"]
    D --> E["Monitor key usage counts, audit, and alert"]
    E --> F["Rotation due or incident occurs"]
    F --> G["Create new DEK for new data"]
    G --> H["Keep decrypt-only or re-encrypt old data"]
    H --> I["Disable when no dependencies remain"]
    I --> J["Destroy under controlled workflow"]
~~~

| Event | Key material changes? | Impact on AES-GCM |
|---|---|---|
| **Generate DEK** | Yes, new secret key generated | Set key ID/version, purpose, usage limits, nonce strategy |
| **Encrypt new data** | Usually no | Must allocate a fresh nonce **unique to that key**, define AAD, and write tag |
| **Decrypt old data** | Usually no | Requires right DEK, nonce, ciphertext, tag, AAD, and permissions |
| **Rotate DEK** | **Yes**, new DEK created | New ciphertexts use new DEK; old data stays bound to old DEK until re-encrypted |
| **Rotate KEK** | **Yes**, key protecting DEK changes | Can **rewrap DEK** without changing DEK or data nonces/ciphertexts |
| **Disable/revoke key permissions** | Not necessarily | Blocks Encrypt/Decrypt per policy; note impact on old data |
| **Destroy key** | Yes, material becomes unusable | Losing required DEK or KEK can render data undecryptable |

**Rewrapping does not fix past nonce collisions.** Rewrapping only changes the DEK protection layer; if the same DEK was used with duplicate nonces, the risk remains. When nonce reuse is detected or DEK exposure is suspected, stop using that DEK for new encryptions, create a new DEK, and assess affected data, including possibly re-encrypting from trusted plaintext.

### 8.1. Rotation has two distinct tasks

1. **Replacing the DEK:** generating a new data encryption key. Every ciphertext must store enough reference info to find the **right DEK** again. Policies determine whether the new DEK is used only for new data or old data is re-encrypted.
2. **Replacing the KEK:** changing the DEK-wrapping key in KMS/HSM. Usually performed via safe **unwrap then rewrap** or a service-supported **ReEncrypt** API. Data AES-GCM ciphertexts can stay untouched since the DEK has not changed.

Switching an alias from **v2** to **v3** does not automatically re-encrypt all old ciphertexts. Destroying old DEKs or old KEKs before confirming recoverability can cause data loss.

### 8.2. Multi-instance and distributed systems

Exercise special caution when multiple service instances share one DEK:

- If nonces are **counters**, allocate non-overlapping counter spaces, persist values across failovers, and prevent resets caused by snapshots/restores.
- If nonces are **random**, ensure proper CSPRNG and **cap total encryptions per key** system-wide, not per machine.
- For job retries/backfills, decide whether to **re-encrypt** or **replay the exact stored ciphertext**; if re-encrypting, a fresh nonce is still required.
- When persisting data, write **ciphertext, nonce, tag, key reference, and format** atomically/consistently; partial updates can make data unrecoverable.
- During rotation, provide a transition period supporting old keys for decryption while enforcing policy to prevent old keys from being used for new encryptions.

## 9. Common AES-GCM mistakes and mitigations

| Mistake | Risk | Mitigation |
|---|---|---|
| **Reusing key + nonce** | Leaks plaintext relationships, can break authenticity | Allocate unique nonces per key; cap invocations; rotate DEKs |
| **Using AES-ECB or unauthenticated CBC as a temporary substitute** | No AEAD guarantees; ciphertext tampering or oracle risks depending on design | Use vetted AES-GCM/AEAD; never roll custom combinations |
| **Ignoring tag errors** | Tampered data enters business processing | Use plaintext only after verification completes |
| **Omitting context-sensitive metadata from AAD** | Ciphertexts can be swapped across tenants/records if other checks lack | Authenticate bound metadata; enforce independent authorization |
| **Using AAD to store secrets** | Information leak because AAD is unencrypted | Place secrets in the encrypted plaintext |
| **Arbitrarily truncating tags** | Reduces forgery resistance | Default to 128-bit tags and follow standard limits if shorter values are required |
| **Storing AES keys in Git, logs, or unprotected configs** | Compromises all ciphertexts under that key | Provision via KMS/HSM, avoid plaintext export, run secret scanning |
| **Omitting key ID/version or nonce** | Cannot locate key or missing inputs to decrypt | Version formats and persist complete references |
| **Granting all service accounts DEK unwrap access** | One compromised service can decrypt out-of-scope data | Least privilege, separate by tenant/purpose, audit and alert |
| **Destroying KEK/DEK too early** | Loses ability to decrypt stored data | Rewrap/re-encrypt, back up, and test restore before destruction |
| **Replaying valid ciphertext** | AEAD decrypts successfully while business logic repeats old transactions | Use message IDs, monotonic sequences, expirations, and processed-state tracking |
| **Confusing tags with digital signatures** | False assumption that a third party can prove sender identity | If asymmetric verification is needed, design digital signatures and trusted public key distribution |

AES-GCM-SIV is a **different AEAD mode** with properties that mitigate the impact of accidental nonce reuse within its design bounds. Do not treat it as an arbitrary rename of **AES/GCM/NoPadding** or an excuse to skip nonce management; it requires supporting protocols, libraries, and data formats.

## 10. Architectural scenario: protecting customer records

A Java system stores customer records in a database, runs across multiple instances, and uses KMS to manage KEKs. Design:

1. **Key generation:** when encrypting a record, the service obtains a DEK via an authorized workflow (e.g., **GenerateDataKey** returning an ephemeral plaintext DEK and wrapped DEK). The KEK stays protected inside KMS.
2. **Identification:** the record includes **key reference**, **formatVersion**, **tenantId**, **recordId**, and business attributes requiring binding. Depending on the model, wrapped DEKs are stored per record or per batch.
3. **Encryption:** the application supplies a valid 96-bit nonce, builds structured AAD from tenantId, recordId, key reference, and formatVersion, and runs **AES-256-GCM**.
4. **Storage:** store **nonce + ciphertextWithTag + wrapped DEK + key metadata** intact; never log plaintext DEKs or raw data.
5. **Decryption:** derive tenant from authenticated identity, verify record read permissions, call KMS unwrap per policy, reconstruct AAD from trusted sources, and verify the tag before using plaintext.
6. **Auditing:** log caller, operation, key reference, outcome, timestamp, and correlation ID. Never log DEKs, customer data, or secret-bearing context.
7. **Rotation:** rotate KEK via rewrap as needed; rotate DEK upon expiration or incident, with a plan to migrate old data. Ensure backups remain decryptable or are migrated prior to key destruction.

**Alternative design:** generating one DEK for a group of records instead of per record reduces KMS calls, but increases the blast radius if the DEK leaks and increases **total encryptions using the same DEK**. When choosing DEK scope, balance performance, operation counts, nonce governance, access control, and data sensitivity.

## 11. Secure AES-GCM design checklist

1. **Pick the right AEAD:** use standard libraries, supported AES-GCM algorithms, appropriate key sizes, and 128-bit tags.
2. **Key generation/storage:** DEKs generated via CSPRNG/KMS; do not export/store raw keys beyond necessary scope.
3. **Nonce strategy:** guarantee uniqueness per DEK across multi-instance, retries, restores, and rotations; monitor key usage limits.
4. **AAD:** define fields requiring authentication, canonical encoding, and format versions; never put secrets in AAD.
5. **Tenant binding:** authenticate identity and enforce permissions before key resolution/unwrap; validate AAD against actual tenant/record.
6. **Record layout:** persist nonce, ciphertext, tag, wrapped DEK if used, key ID/version, and format.
7. **Error handling:** tag failure means reject; never return unauthenticated plaintext or fall back to unauthenticated modes.
8. **Lifecycle:** distinguish DEK rotation from KEK rewrap; prepare decryption paths for old data and destruction timing.
9. **KMS/HSM:** restrict Encrypt/Decrypt/GenerateDataKey/Unwrap by workload and purpose; audit critical actions.
10. **Security testing:** verify modified ciphertext, tag, nonce, tenant, and key version are detected or blocked appropriately; test against nonce reuse under concurrency/retries.

### Self-check questions

**Question 1.** AES-256-GCM uses a 256-bit key. Is the AES block size 256 bits?

**Answer:** **No.** The AES block size is always 128 bits; 256 refers solely to key length.

**Question 2.** Does a 96-bit nonce need to be kept secret like a DEK?

**Answer:** **No.** Nonces can be stored with ciphertext, but **must never repeat with the same DEK**.

**Question 3.** If a user alters **tenantId** in a request, can the application simply use that tenantId as AAD and decrypt?

**Answer:** **No.** The tenant must be verified from identity and access control; AAD only cryptographically binds data to verified context.

**Question 4.** After rewrapping a DEK from KEK-v1 to KEK-v2, does AES-GCM ciphertext automatically switch to a new DEK?

**Answer:** **No.** Rewrapping changes the key **protecting the DEK**; the DEK and data ciphertext remain unchanged unless re-encrypted.

**Question 5.** A valid ciphertext is resent a second time with the same nonce, tag, and AAD. Does GCM automatically reject it as a replay?

**Answer:** **No.** If data is intact and key/inputs match, the tag still verifies. Replay protection is a protocol and business-logic responsibility, distinct from unique nonces during **encryption operations**.

**Core takeaway:** AES-GCM protects **data confidentiality and cryptographic authenticity** when keys, nonces, AAD, and tags are used properly. Managing key material via DEK/KEK, KMS/HSM, IAM, auditing, and rotation/recovery lifecycles is an inseparable part of a secure AES-GCM system.
