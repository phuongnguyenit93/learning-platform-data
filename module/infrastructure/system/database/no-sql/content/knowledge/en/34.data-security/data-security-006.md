# Data-at-Rest Encryption, Key Management, and Key Recovery Readiness

In **Database NoSQL** systems, *encryption at rest* reduces the impact if disks, volumes, snapshots, backups, or data files are accessed unintentionally. However, **turning on an encryption option does not automatically make the whole system secure**. If the application, an operations account, or the decryption keys are compromised, data can still be exposed. Conversely, if data is backed up thoroughly yet the keys needed for decryption have been deleted or become inaccessible, both production and backups can turn into unusable bytes.

For example, a Java service storing tenant profiles in MongoDB:

~~~text
MongoDB production:            encrypted storage
Daily database snapshots:      encrypted
Sensitive fields:              application-level AEAD
Data encryption key (DEK):     wrapped by KMS master key
Disaster recovery environment: no permission to unwrap DEK
~~~

Snapshots may be completely intact, yet recovery still fails because **decryption permissions, key versions, or key management systems** were left out of the recovery design.

This lesson belongs to the **Data Security** chapter of **Database NoSQL**, focusing on **data-at-rest encryption**, **key hierarchies and key operations**, and **key recovery readiness** before an incident occurs. We will distinguish disk encryption from application-level encryption, introduce envelope encryption/DEK/KEK/KMS/HSM, illustrate Java AES-GCM and AWS KMS SDK v2, review specifics of MongoDB, DynamoDB, Cassandra, and Redis, and build backup–restore runbooks and responses for lost, disabled, or suspected-compromised keys.

> **Core principle:** Only call a backup *recoverable* after verifying that **data, encryption metadata, keys/key versions, key access rights, KMS environments, and the decrypting application** work together in a real restore exercise.

---

## 1. Identify Threats Before Choosing an Encryption Type

No single encryption mode fits every threat model. Explicitly list which adversary capabilities you defend against:

- Stealing a physical disk or storage volume.
- Reading database files, snapshots, or backups in object storage.
- Misconfigured bucket access or copying backups to another account.
- Infrastructure administrators who can read files without permission to use keys.
- An account/role authorized to query the database.
- Compromising a Java application server and exercising the service's own credentials.
- Accessing logs, memory dumps, temporary files, or search indices.
- Disabling/deleting keys or misconfiguring KMS.
- Authorized operators accidentally executing the wrong restore operation.

At-rest encryption primarily helps against **unauthorized access to ciphertext or underlying storage** when the attacker lacks the key. It **does not block** valid SELECT/GET commands issued by a compromised application identity.

## 2. Three Data States and Protective Layers

| State | Examples | Primary Controls |
|---|---|---|
| **At rest** | Database files, WAL/oplog, snapshots, backup objects | Storage encryption, envelope encryption, key controls |
| **In transit** | Java ↔ NoSQL, replication, backup transfers | TLS/mTLS, endpoint authentication |
| **In use** | Plaintext in Java heap, query engine, process memory | Least privilege, memory isolation, secure coding, secret hygiene |

At-rest encryption **does not replace TLS**. A system with encrypted volumes but disabled TLS across hosts still exposes data in transit.

Likewise, encryption at rest does not eliminate the need for **authorization at the tenant, collection, row/document, or API operation level**.

## 3. What Data Is Actually Encrypted?

In a NoSQL system, "data" encompasses far more than document payloads:

- Primary table/collection files.
- Secondary indices and search structures.
- Write-ahead logs, oplogs, and commit logs.
- Temporary spill files from sorts/aggregations.
- Snapshots and database backups.
- Archived change streams or CDC events.
- Replication files, repair/hint buffers.
- Redis cache, AOF/RDB snapshots.
- Search materialized views.
- Object storage exports.
- Application logs, crash dumps, and observability payloads.
- Development/staging copies derived from production data.

Each carries **distinct encryption paths and key lifecycles**. Encrypting a collection at the storage layer does not prove JSON exported to S3, debug logs, or Redis caches are properly encrypted.

## 4. Encryption and Hashing Are Different Tools

- **Encryption:** transforms plaintext into ciphertext; reversible with the corresponding key and method.
- **Hashing:** produces a one-way digest, not meant for decryption.
- **Password hashing:** uses a salted password KDF with tuned cost factors, never plain SHA-256 and never reversible encryption for standard login checks.
- **MAC/HMAC:** verifies data integrity and authenticity using a secret key.
- **Tokenization:** replaces sensitive values with tokens, requiring controlled mapping/key systems and strict access bounds.
- **Digital signatures:** authenticate origin/messages with asymmetric keys per the chosen algorithm.

For fields that must be read back—such as shipping addresses—**authenticated encryption (AEAD)** fits well. For login passwords, **purpose-built password hashing** is the right choice.

## 5. Three Common Encryption Layers

| Layer | Where Encryption Occurs | What It Protects | Key Limitations |
|---|---|---|---|
| **Volume/disk encryption** | Storage infrastructure | Raw disks/snapshots within scope | Database process generally sees plaintext |
| **Database transparent encryption** | Storage engine / managed service | Files, logs, backups per implementation | Query engine and DB accounts still see plaintext |
| **Field/application encryption** | Java client, before hitting DB | Sensitive fields even when DB stores ciphertext | Harder queries/indices, key and app complexity |

Many systems combine multiple layers. Never debate whether "double encryption is necessary" until you know who can read data at each layer and what compliance mandates apply.

## 6. Transparent Data Encryption Does Not Mean End-to-End

With TDE or engine-level encryption:

~~~mermaid
flowchart LR
    Java["Java application"] --> DB["Database process"]
    DB -->|"Reads/writes"| Engine["Encryption layer"]
    Engine --> Disk["Encrypted storage"]
~~~

The database process decrypts pages to evaluate queries and maintain indices. Anyone holding database credentials permitted to read documents still receives plaintext per ACLs.

TDE mitigates **exposed storage media, disk files, and backups** within its scope; it does not stop database administrators or unauthorized queries from reading unencrypted fields at the DB layer.

## 7. Field-Level Encryption Keeps the DB Seeing Only Ciphertext

One layout:

~~~mermaid
flowchart LR
    App["Authorized Java service"] --> Crypto["Client AEAD encrypt/decrypt"]
    Crypto --> DB["NoSQL stores ciphertext"]
    Crypto --> KMS["KMS unwraps data key"]
    DB --> Crypto
~~~

Target document example:

~~~json
{
  "_id": "tenant17#user100",
  "tenantId": "tenant17",
  "emailBlindIndex": "bidx-v2:...",
  "phoneEncrypted": {
    "algorithm": "AES-256-GCM",
    "keyRef": "tenant17/pii-key",
    "keyVersion": "v3",
    "nonce": "base64...",
    "ciphertext": "base64..."
  }
}
~~~

Some metadata can still leak: tenant IDs, key names, ciphertext lengths, field presence, access patterns, and unencrypted indices. Threat-model **metadata leakage** and minimize exposed fields.

## 8. Never Invent Your Own Cryptographic Algorithm

Use widely vetted algorithms and libraries in the right modes:

- **AES-GCM** provides authenticated encryption when nonces and keys are managed cleanly.
- **ChaCha20-Poly1305** serves as an AEAD alternative where implementations/hardware fit.
- **KMS/envelope encryption** manages keys across their lifecycle.
- **TLS** protects transport.

Avoid:

- AES-ECB, which leaks data patterns.
- Unauthenticated AES-CBC without proper MACs.
- XOR obfuscation or custom ciphers.
- Hard-coded or reused nonces/IVs under the same GCM key.
- Using a plaintext password directly as an AES key.
- Building a DIY KMS by committing a master key to a Git config file.

Every choice must align with your organization's **algorithms, versions, compliance rules, and threat model**.

## 9. AEAD: Confidentiality and Integrity Together

Authenticated Encryption with Associated Data (AEAD) provides:

1. **Confidentiality** for plaintext.
2. **Integrity/authenticity** for both ciphertext and associated authenticated data, provided keys and nonces are used properly.

With AES-GCM:

~~~text
Inputs:
  key
  unique nonce for this key
  plaintext
  associated data (AAD)

Outputs:
  ciphertext
  authentication tag
~~~

Decryption fails if ciphertext, tag, or AAD mismatch, rather than silently returning tampered bytes.

**Tag authentication does not prove the plaintext is "business-valid."** If a compromised app holds the key and intentionally encrypts bogus data, AEAD still authenticates the ciphertext that app produced.

## 10. AES-GCM Nonces: Never Reuse Under the Same Key

With AES-GCM, reusing the **same nonce under the same key** is a severe flaw that can break security. A common pattern uses 96-bit random nonces from `SecureRandom`, yet you must still bound encryption counts and collision risk at scale.

Never use:

~~~text
nonce = 000000000000
nonce = currentUnixSecond
nonce = hash(tenantId) truncated
```

because reuse is likely.

At high encryption volumes or with multiple writers sharing a key, enforce nonce-allocation/rotation protocols and per-key usage limits per algorithm and library guidance.

## 11. AAD Binds Ciphertext to Its Context

**Associated Authenticated Data (AAD)** is metadata that **does not need secrecy** yet must be authenticated alongside the ciphertext.

Example:

~~~text
tenantId = tenant-17
entityType = User
entityId = user-100
fieldName = phone
schemaVersion = 3
```

If `phoneEncrypted` is copied to another User, decryption using the target User's AAD will fail.

Benefits:

- Mitigates ciphertext transplantation across tenants or entities.
- Binds key usage to its intended entity and field.
- Detects unauthorized metadata tampering.

However, if AAD fields can mutate, you need **canonical encoding and a migration strategy**. Renaming `userId` or a field without preserving historical AAD breaks decryption.

## 12. AAD Is Not an Arbitrary String

Concatenation without delimiters:

~~~text
tenant="ab", id="c" -> "abc"
tenant="a", id="bc" -> "abc"
```

causes representation collisions.

Use unambiguous encoding, such as length-prefixing, canonical CBOR/JSON with fixed rules, or a binary schema. Illustrative example:

~~~text
AAD = encode([
  "pii",
  1,
  tenantId,
  entityType,
  entityId,
  fieldName
])
```

Keep encoding stable across application versions, or carry `aadFormatVersion` in the envelope.

## 13. Data Keys and Wrapping Keys

Two key tiers in **envelope encryption**:

- **DEK (Data Encryption Key):** encrypts plaintext documents, fields, or objects.
- **KEK (Key Encryption Key):** wraps the DEK or resides inside KMS to protect DEKs.

Diagram:

~~~mermaid
flowchart TD
  KMS["KMS/HSM holds KEK"] --> Wrap["Wrap/Unwrap DEK"]
  DEK["Random Data Encryption Key"] --> Wrap
  DEK --> Enc["AEAD encrypt document"]
  Enc --> Blob["Ciphertext + nonce + tag + wrapped DEK"]
  Wrap --> Blob
  Blob --> Dec["Authorized decrypt"]
  KMS --> Dec
~~~

More hierarchy levels can exist, such as root key → tenant KEK → DEKs. Choose structures that serve access control, scale, rotation, and recovery—never add layers just for diagram complexity.

## 14. Why Not Encrypt Every Document Directly with One Master Key?

If every record uses one master key inside the application:

- The key is constantly exercised, widening exposure.
- Nonce management grows risky at scale.
- Rotation demands re-encrypting massive datasets.
- Per-tenant/dataset isolation is difficult.
- Apps tend to keep keys long-lived in configs or memory.
- Auditing key usage by data domain becomes blurry.

With envelope encryption, generate **DEKs scoped per object, segment, or tenant**, storing only the **wrapped DEK**. KEKs remain inside KMS/HSM with strict policies and logging.

## 15. How Is an Envelope Stored?

A stored object might look like:

~~~json
{
  "encryptionFormatVersion": 2,
  "algorithm": "AES-256-GCM",
  "kmsKeyRef": "alias/pii-tenant-key",
  "wrappingKeyId": "immutable-key-identifier",
  "wrappedDek": "base64...",
  "nonce": "base64-12-byte-nonce",
  "aadFormatVersion": 1,
  "ciphertext": "base64...",
  "sourceEntityVersion": 81
}
~~~

Note:

- `alias` targets can move, so **never rely solely on a mutable alias** to locate keys for historical ciphertext.
- `wrappedDek` is ciphertext of the DEK, not a plaintext key.
- `ciphertext` includes or pairs with the authentication tag per your encoding.
- Metadata driving key/algorithm selection must be validated against protocol allowlists.
- `sourceEntityVersion` is a business version, **not a cryptographic key version**.
- Key IDs are not secrets in the usual sense, yet metadata still warrants protection per policy.

## 16. Encrypting a Record: Standard Flow

~~~text
1. Identify tenant/data classification.
2. Authorize actor to create/update.
3. Generate DEK with approved cryptographic random source.
4. Obtain KMS-wrapped DEK and/or generate key using KMS.
5. Generate unique nonce.
6. Canonicalize AAD.
7. AEAD encrypt plaintext.
8. Persist ciphertext + nonce + wrapped DEK + key references.
9. Clear transient sensitive material where practical.
10. Record audit metadata without plaintext secrets.
~~~

If the database update fails, never log plaintext or DEKs to debug. If KMS is unavailable, **fail closed** for data requiring encryption per policy—never silently store plaintext "temporarily."

## 17. Decrypting a Record: Standard Flow

~~~text
1. Authenticate and authorize read.
2. Read encrypted envelope.
3. Validate format, algorithm and tenant/key scope.
4. Resolve immutable key identity/version.
5. Ask KMS to unwrap wrapped DEK using correct context/policy.
6. Reconstruct the exact canonical AAD.
7. AEAD decrypt and authenticate.
8. Use plaintext in the smallest necessary scope.
9. Avoid caching/logging plaintext against policy.
10. Emit audit/metric for key usage without exposing secrets.
~~~

If AEAD tag verification fails, suspect payload tampering, AAD mismatch, wrong key, or format corruption. **Never work around it by skipping tag verification.**

## 18. Java AES-GCM: A Structurally Safe Example

This example **encrypts and decrypts payloads using a supplied DEK**. It does not handle KMS or rotation and is not a complete production crypto library.

~~~java
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import java.security.SecureRandom;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

public final class AeadCodec {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;

    public record Encrypted(byte[] nonce, byte[] ciphertext) {}

    public static Encrypted encrypt(
            SecretKey dek,
            byte[] plaintext,
            byte[] aad) throws Exception {

        byte[] nonce = new byte[NONCE_BYTES];
        RANDOM.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.ENCRYPT_MODE,
            dek,
            new GCMParameterSpec(TAG_BITS, nonce)
        );
        cipher.updateAAD(aad);

        byte[] ciphertext = cipher.doFinal(plaintext);
        return new Encrypted(nonce, ciphertext);
    }

    public static byte[] decrypt(
            SecretKey dek,
            Encrypted envelope,
            byte[] aad) throws Exception {

        if (envelope.nonce().length != NONCE_BYTES) {
            throw new IllegalArgumentException("Invalid nonce length");
        }

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.DECRYPT_MODE,
            dek,
            new GCMParameterSpec(TAG_BITS, envelope.nonce())
        );
        cipher.updateAAD(aad);
        return cipher.doFinal(envelope.ciphertext());
    }

    public static byte[] exampleAad(String tenantId, String entityId) {
        // Illustrative only: production requires unambiguous encoding
        // and format versioning.
        return ("tenant=" + tenantId + ";id=" + entityId)
            .getBytes(StandardCharsets.UTF_8);
    }
}
~~~

In Java, the GCM tag is typically appended to `doFinal`'s output per provider behavior. Serialize `nonce` and `ciphertext` in an explicitly versioned envelope. Generate a **fresh nonce per encryption**, and never share a `Cipher` instance across threads.

## 19. What Must Be Added for Production Safety

The snippet intentionally leaves architectural concerns for the outer layers:

- Where is the DEK provisioned from?
- How are AEAD algorithms and key lengths configured/allowlisted?
- How are total encryptions per DEK bounded?
- How is AAD canonically encoded and versioned?
- How are keys scoped by tenant/dataset?
- How are wrapped DEKs and metadata persisted atomically?
- How does decryption authorization tie into request context?
- How are key rotation, re-encryption, and re-wrapping handled?
- How is rate limiting handled when KMS is unreachable?
- How are secret memory, tracing, and auditing managed?
- How are ciphertext sizes/formats bounded against untrusted inputs?

**Never mistake a unit-tested AES-GCM class for a complete key management architecture.**

## 20. Generating Keys in Java for Testing

Example generating an AES-256 key to test the codec:

~~~java
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;

KeyGenerator generator = KeyGenerator.getInstance("AES");
generator.init(256);
SecretKey testDek = generator.generateKey();
~~~

This is a **local/test demonstration**, not advice to generate ephemeral keys per request and discard them. With KMS, use **envelope key generation, wrapping, and storing wrapped DEKs** so records remain decryptable across restarts and restores.

Never log `testDek.getEncoded()` or commit plaintext keys to repositories.

## 21. Java Exceptions When GCM Authentication Fails

GCM throws an exception such as `AEADBadTagException` when tag verification fails (depending on provider).

Never do:

~~~java
catch (Exception e) {
    return ciphertext;  // Wrong: returns unauthenticated bytes.
}
~~~

Safe handling path:

- Abort and never use unauthenticated plaintext.
- Classify the failure as `DECRYPT_AUTHENTICATION_FAILED`.
- Do not brute-force arbitrary keys unless protocol explicitly specifies needed key versions.
- Inspect key reference, format version, and AAD.
- Alert or quarantine the record if warranted.
- Never return raw ciphertext or secret-bearing stack traces to API callers.
- Never "fix" it by disabling authentication.

## 22. What Is a KMS?

A **Key Management Service (KMS)** provides managed key creation, usage, access restriction, auditing, and lifecycle governance.

Common features (varying by vendor):

- Create/import key material via supported mechanisms.
- Generate data keys.
- Encrypt/decrypt or wrap/unwrap.
- Grant/revoke IAM permissions.
- Aliases and key metadata.
- Automatic/manual rotation.
- Disable/enable controls.
- Scheduled deletion and deletion cancellation.
- Cryptographic key-usage audit trails.
- Policies conditioned on encryption context.
- Multi-region/cross-account features per capability.

Never assume every provider or KMS shares identical command names or supports exporting key material.

## 23. HSMs and Key Boundaries

A **Hardware Security Module (HSM)** protects and operates on keys inside a dedicated hardware boundary. Cloud KMS services often use HSMs underneath.

However:

- Having an HSM does not automatically enforce IAM least privilege.
- Having a KMS does not automatically protect plaintext inside the JVM.
- An app holding `Decrypt` rights can still leak plaintext if compromised.
- HSM/KMS high availability and recovery belong in DR plans.
- Key provenance and custody must be audited.

Select KMS/HSM options based on threat model, compliance, operational model, and recovery needs.

## 24. Key Hierarchy by Data Scope

Example:

~~~text
Environment root trust boundary
  Production PII KEK
    Tenant A DEKs
    Tenant B DEKs
  Production analytics KEK
    Daily export DEKs

Staging keys are separate
Development keys are separate
~~~

Benefits:

- Stops staging from decrypting production data.
- Allows revoking a tenant or data class without breaking unrelated data.
- Aligns service permissions with duties.
- Clarifies key-usage audits.
- Shrinks blast radius.

Do not create a dedicated KMS key per document if cost, quotas, and operations prohibit it; **envelope DEKs** achieve fine separation with fewer KEKs.

## 25. KEKs and DEKs Have Distinct Lifecycles

| Lifecycle Stage | KEK | DEK |
|---|---|---|
| Creation | KMS/HSM per policy | Cryptographic random, often via KMS |
| Storage | Provider boundary / secure escrow | Wrapped form; plaintext only transient |
| Usage | Wrap/unwrap/crypto operations | Encrypt plaintext payloads |
| Rotation | Key version / rewrap strategy | Re-encrypt data or issue new DEK |
| Auditing | Key API calls, permissions | Record `keyRef` / crypto metadata |
| Deletion | Extremely sensitive since many DEKs depend on it | Safe only when no dependent ciphertext remains |
| Recovery | KMS HA / escrow / restore access | Wrapped DEK intact and KEK usable |

Never lump both layers under one vague phrase "rotate keys." Rotating a KEK can be done by **rewrapping** DEKs; rotating a DEK requires **decrypting and re-encrypting** the underlying payloads.

## 26. Re-Wrap vs. Re-Encrypt

**Re-wrapping a DEK:**

~~~text
Old envelope:
  ciphertext encrypted under DEK-X
  wrapped DEK-X under KEK-v1

After rewrap:
  ciphertext unchanged
  same DEK-X
  wrapped DEK-X under KEK-v2
~~~

Where providers and protocols support it, rewrapping avoids decrypting and rewriting full payloads.

**Re-encrypting data:**

~~~text
Decrypt ciphertext with DEK-X
Generate DEK-Y
Encrypt plaintext with DEK-Y and fresh nonce
Store new ciphertext, wrapped DEK-Y
~~~

This second approach touches all payloads and must manage concurrency, TTLs, retries, and index/projection side effects.

## 27. Rotation Never Means Immediate Deletion of Old Keys

After rotating KEK key material or aliases, **historical ciphertext may still depend on older versions**.

Some KMS services manage key material versions under one logical key and automatically decrypt legacy ciphertext per contract. In other envelope designs, store `wrappingKeyVersion` or an immutable key reference.

Safe sequence:

1. Create/activate the new key.
2. Switch **new writes** to the new key.
3. Keep the old key decrypt-only while old ciphertext remains.
4. Rewrap/re-encrypt per migration plan.
5. Verify coverage, backups, and archived versions.
6. Test restores with retained keys.
7. Disable/delete the old key only after proving zero dependencies remain and retention policies allow it.

Repointing an alias **does not automatically re-encrypt old backups**.

## 28. Key Deletion Can Be Irreversible

If the key material required to decrypt older data is permanently destroyed without valid recovery/escrow, that ciphertext becomes permanently unreadable.

Enforce a strict procedure:

- Role-based approvals and two-person control where policy requires.
- Key dependency inventory.
- Check backups, snapshots, archives, and DR copies.
- Quarantine/disable before scheduling deletion where appropriate.
- Waiting periods and deletion-cancellation checks per KMS.
- Full audit trail.
- Recovery testing.
- Never allow automation to delete keys simply because they "haven't been used recently."

**Never confuse `DisableKey` with `DeleteKey`.** Disabling is typically reversible under permitted conditions; permanently destroying key material is not.

## 29. Secrets, Credentials, and Keys Are Distinct Things

- Database password: credential for authentication.
- IAM role: identity authorized to call KMS/DB.
- API token: bearer credential, not an AEAD DEK.
- Encryption key: cryptographic material for cipher operations.
- Wrapped DEK: ciphertext, not a plaintext secret.
- Key ID/alias: metadata locating a key.

Manage independently:

- Credential rotation.
- IAM policy/grant reviews.
- Encryption key rotation.
- Data re-encryption/rewrapping.
- Audit logs.

Rotating a database password does not rotate encryption keys.

## 30. Never Store Plaintext Keys Alongside Ciphertext

A fatal mistake:

~~~text
database row:
  ciphertext: ...
  encryptionKey: "raw-32-byte-key"
```

Anyone reading the database gets both ciphertext and key.

Equally dangerous:

- Master keys stored in the same unprotected backup bucket.
- Keys hard-coded in Java JARs.
- Environment variables dumped or logged publicly.
- Keys pasted into tickets or CI artifacts.
- Production keys copied to test environments.
- Error responses returning key material.

Use KMS/HSM and key access policies; wrapped DEKs can sit inside envelopes because they **can only be decrypted via controlled KEKs**.

## 31. IAM: Separate Encrypt and Decrypt Privileges

An ingestion service that only writes encrypted records does not necessarily need permission to read plaintext across all profiles.

Model:

| Role | Privileges Matched to Use Case |
|---|---|
| Writer service | Generate data keys / encrypt within key scope |
| Authorized reader | Decrypt within exact key scope |
| Search indexer | Read only permitted derived fields |
| Backup job | Create backups, without necessarily decrypting data |
| Restore operator | Infrastructure restore rights, no default plaintext read |
| Break-glass custodian | Emergency privileges with approval, audit, and expiry |
| Security admin | Manage policies, not automatically authorized to decrypt everything |

KMS permissions and API actions can have dependencies; tailor policies to provider IAM semantics. **Separation of duties** beats granting `kms:*` to every pod.

## 32. Encryption Context Is a Useful Constraint

Some KMS services support **encryption context** or AAD for wrap/unwrap calls. Conceptual example:

~~~text
Purpose = "tenant-pii"
TenantId = "tenant-17"
DataClass = "phone-number"
```

When decrypting/unwrapping, the context must match per protocol. Policies can restrict roles to using keys only with valid contexts.

Remember:

- Context is not necessarily secret; it may appear in audit logs.
- Never put direct PII into context if policy forbids it.
- Keep context stable and versioned.
- Never trust unverified user input asserting `TenantId`.
- Pair key scope/IAM with context; never replace application authorization.

## 33. AWS KMS Envelope Workflow for Java

An app using **AWS SDK for Java v2** calls `GenerateDataKey` to obtain:

- `Plaintext`: raw DEK, used transiently in memory to encrypt.
- `CiphertextBlob`: wrapped DEK, stored alongside the encrypted record.
- Key metadata (per API).

Flow:

~~~mermaid
flowchart TD
    Java["Java writer"] --> Gen["KMS GenerateDataKey under CMK/KMS key"]
    Gen --> Plain["Plaintext DEK (transient)"]
    Gen --> Wrapped["Encrypted DEK blob"]
    Plain --> AES["Java AES-GCM encrypt"]
    AES --> Store["NoSQL ciphertext envelope"]
    Wrapped --> Store
    Store --> Reader["Java reader"]
    Reader --> Dec["KMS Decrypt wrapped DEK"]
    Dec --> AES2["AEAD verify/decrypt payload"]
~~~

"KMS key" refers to the logical key in the service. Terminology and regional behavior vary by provider version; never couple application protocols to internal HSM layouts.

## 34. Java AWS KMS SDK v2: Generating a Data Key

Illustrative API example:

~~~java
import software.amazon.awssdk.services.kms.KmsClient;
import software.amazon.awssdk.services.kms.model.DataKeySpec;
import software.amazon.awssdk.services.kms.model.GenerateDataKeyRequest;
import software.amazon.awssdk.services.kms.model.GenerateDataKeyResponse;
import java.util.Map;

public GenerateDataKeyResponse generateDek(
        KmsClient kms, String keyId, String tenantId) {

    GenerateDataKeyRequest request =
        GenerateDataKeyRequest.builder()
            .keyId(keyId)
            .keySpec(DataKeySpec.AES_256)
            .encryptionContext(Map.of(
                "Purpose", "TenantPii",
                "TenantId", tenantId
            ))
            .build();

    return kms.generateDataKey(request);
}
~~~

`plaintext()` in the response is sensitive key material. This snippet neither consumes nor clears the response and is not a full encryption workflow. In production, constrain memory scope, never log responses, avoid caching plaintext DEKs indiscriminately, and persist `ciphertextBlob()` alongside accurate key metadata and context.

## 35. Java AWS KMS SDK v2: Unwrapping a Data Key

API example:

~~~java
import software.amazon.awssdk.core.SdkBytes;
import software.amazon.awssdk.services.kms.KmsClient;
import software.amazon.awssdk.services.kms.model.DecryptRequest;
import software.amazon.awssdk.services.kms.model.DecryptResponse;
import java.util.Map;

public DecryptResponse unwrapDek(
        KmsClient kms,
        byte[] wrappedDek,
        String tenantId) {

    DecryptRequest request = DecryptRequest.builder()
        .ciphertextBlob(SdkBytes.fromByteArray(wrappedDek))
        .encryptionContext(Map.of(
            "Purpose", "TenantPii",
            "TenantId", tenantId
        ))
        .build();

    return kms.decrypt(request);
}
~~~

For service-managed symmetric KMS ciphertexts, the blob may carry metadata identifying the key per API semantics. Passing an immutable key ID may also be supported/required by policy; never rely on a mutable alias to "pick a new key" when decrypting historical records.

`DecryptResponse.plaintext()` holds the raw DEK and must be treated as a secret. Immutable Java `SdkBytes`/`SecretKeySpec` objects can create memory copies; zeroing one `byte[]` does not guarantee clearing copies made by GC or the runtime.

## 36. Do Not Call KMS for Every Byte of Data

Envelope encryption uses KMS to wrap/unwrap **DEKs**, while payload encryption runs locally in the app via AEAD. This:

- Reduces bytes sent to KMS.
- Cuts latency and network overhead.
- Governs key access via policy.
- Leverages local crypto for large payloads.

Still, KMS calls incur cost, throttling, and outage exposure. If caching plaintext DEKs, strictly bound TTLs, cache size, process memory exposure, and app privileges. **Performance never justifies storing raw KEKs/DEKs permanently in config.**

## 37. KMS Outages and Required Behavior

When KMS is unreachable:

- New encryptions needing data keys may fail.
- Decryptions lacking cached keys in memory may fail.
- Apps may continue serving public/unprotected reads per policy.
- Aggressive retries amplify load on both KMS and the app.
- "Failing open" by saving plaintext is a critical security failure.
- User-facing APIs must distinguish temporary unavailability from corrupted data.

Design **timeouts, bounded retries, regional strategies, caching policies**, circuit breakers, and metrics. Never assume an outage in KMS Region A automatically allows decrypting with an arbitrary key in Region B.

## 38. Key Availability Is a Data Dependency

RPO/RTO apply to more than just database files:

~~~text
DB available: yes
Backup available: yes
KMS key enabled: no
Decrypt permission in DR: no
Application usable: no
```

Therefore, **key availability SLOs** belong in DR planning:

- KMS endpoints/regions.
- Key material and key identity availability.
- IAM grants and policies.
- Networking and routing.
- Audit services.
- Recovery operators and approval workflows.
- Automation and startup secrets.

A replica database in another region that still depends on an unavailable key is not **independent DR**.

## 39. Key Aliases Are Convenient Names, Not Key Backups

Example:

~~~text
alias/orders-pii -> key-2026-01
rotate
alias/orders-pii -> key-2026-11
```

If old records store only the alias and the alias moves, reading old records may pick the wrong key unless KMS ciphertexts/protocols self-identify historical key material under one logical key.

Design envelopes to store **immutable key references/ciphertext metadata** and track key versions and retention. Aliases help select keys **for new encryptions**, not guess versions during decryption.

## 40. Prepare Keys Before Losing Keys

Minimum checklist:

1. Inventory every key and owner.
2. Map keys → datasets/tenants/backups.
3. Define states: `enabled`, `disabled`, `pending deletion`, `rotated`.
4. Verify whether keys **can be exported or backed up** per provider.
5. Configure DR region/account permissions.
6. Prove snapshot restoration with real encrypted records.
7. Retain necessary encrypted metadata and old key versions.
8. Govern recovery approvals and break-glass access.
9. Monitor key deletions, disables, and grant changes.
10. Keep offline runbooks for control-plane lockouts.

Never wait until after deleting a key to ask "can we export a copy?"; many KMS platforms **forbid exporting plaintext key material**.

## 41. "Key Recovery" Means Different Things in Different Scenarios

**Scenario A — Key exists, permissions lost:** restore IAM/grants after authenticating authorized approvers under policy.

**Scenario B — Key disabled:** re-enable if the service and key state allow it.

**Scenario C — Key pending deletion:** cancel deletion within the waiting period if supported and authorized.

**Scenario D — Provider region/control-plane outage:** invoke pre-staged redundancy/DR plans with prepared key access.

**Scenario E — Key material permanently destroyed without escrow:** well-implemented AES-GCM ciphertext cannot be "brute-forced back"; recover from another plaintext/backup copy encrypted under a surviving key if one exists.

**Scenario F — Key compromised:** restoring availability is not the sole goal; containment, rotation/re-encryption, forensics, and breach assessment are required.

There is no universal "restore key" button for all scenarios.

## 42. Losing Decrypt Permission Differs from Losing Key Material

Suppose KMS returns access denied:

~~~text
Key exists, enabled
Service account no longer has Decrypt permission
~~~

The right fix checks:

- Application IAM identity.
- Key policies and grants.
- Encryption context policies.
- Region and account.
- Key state.
- Network endpoints.
- Explicit denies, SCPs, or permission boundaries in cloud IAM.

**Never create a new key and try to decrypt old ciphertext.** A new key holds different key material; it cannot decrypt ciphertexts wrapped under the old key without a valid re-encryption/rewrap workflow.

## 43. Disabled Keys

A disabled KMS key causes:

- New encryptions to fail.
- Old wrapped DEKs to fail unwrapping.
- Restored backups to load into the DB while application reads fail.

Runbook:

1. Confirm exact key identity, account, and region.
2. Distinguish planned disablement from security incidents.
3. Check caller permissions and live key state.
4. Obtain approval to re-enable if safe.
5. Test decrypting a permitted canary record.
6. Audit history and assess blast radius.
7. Never bypass via an overly privileged alternate account.

If disabled due to suspected compromise, re-enabling is an incident-command decision, never done just to clear alerts.

## 44. Keys Pending Deletion

Some KMS platforms enforce **scheduled deletion** with a waiting window. During that window, the key may be unusable while cancellation remains possible.

Ensure:

- Immediate alerts on scheduled deletion.
- Dependency inventory check.
- Review of approval trails and intent.
- Cancellation per procedure if accidental.
- Decrypt verification after restoring state.
- Blocking deletion until backup dependencies are cleared.

Never assume every KMS provider offers identical cancellation steps or waiting windows.

## 45. Permanently Lost Key Material

If key material is gone from KMS, HSM, and valid escrow, and all data copies are encrypted under that material, practical decryption is lost.

Viable options depending on state:

- Restore from a **data copy encrypted under another usable key**.
- Restore from a previously controlled plaintext backup (if permitted and available).
- Recover via pre-designed key escrow under protocol and approvals.
- Rebuild data from authorized, complete upstream sources.
- Accept data loss and report per incident governance if no source survives.

Never promise "KMS support can recover any deleted key"; there is no basis to guarantee that.

## 46. Key Escrow Is Not a Plaintext Key in a Wiki

**Key escrow** is a backup mechanism preserving key material or unwrap capability under strict approvals and controls.

A sound design may require:

- HSM-backed export/wrapping where supported by the vendor.
- Multi-party approval / dual control.
- Split knowledge / quorum custody per policy.
- Copies encrypted under an independent recovery trust boundary.
- Full auditing and access controls.
- Physical/regional separation.
- Periodic recovery drills.
- Version and format compatibility.

Note that **many KMS-generated keys cannot export plaintext master keys**; escrow must use supported service features or external key-material strategies, never unauthorized secret copying.

## 47. Two-Person Approval Is Not Cryptographic Key Splitting

A system may require two approvers before granting break-glass access. That is an **operational workflow**.

Shamir's Secret Sharing or split-knowledge custody is a **cryptographic material custody mechanism** with distinct rules. Never invent ad-hoc secret-splitting formulas or send halves of a key over chat/email and call it secure.

When real secret sharing is used, rely on vetted libraries/protocols with formal rules for thresholds, entropy, share authenticity, reconstruction, and independent share custody.

## 48. Multi-Region KMS Does Not Automatically Mean "Same Key Everywhere"

Providers offer **regional keys, replicas, or multi-region key constructs** with specific semantics. Differences to check:

- Key IDs and ARNs/namespaces per region.
- Material relationships between primary and replica keys.
- Permissions, grants, and policies in each region.
- Encryption contexts.
- KMS quotas and endpoints.
- Replication lag and cutover rules.
- Cross-account ownership.
- Imported/external key store constraints.

Never copy ciphertext from Region A to Region B and assume Region B can decrypt using an identically named alias. **DR drills must unwrap real ciphertext in the target region.**

## 49. Cross-Account Backups: Key Access Is Mandatory

Another account may receive an encrypted snapshot, yet restores remain unusable if:

- The source key in the old account denies access to the new account.
- Key policies or grants are missing.
- The provider restricts sharing for that key type.
- The key is disabled or deleted.
- The snapshot encryption mode forbids copying as assumed.
- Tenant or security contexts differ.
- The recovery environment cannot reach KMS.

Maintain a **copy re-encrypted under a supported DR key**, or a tested cross-account decrypt policy. Never rely on matching alias names as proof.

## 50. Data RPO/RTO Must Include Key RTO

- **RPO:** maximum tolerable data loss over time.
- **RTO:** maximum tolerable time to restore service.
- **Key recovery time:** time to restore usable key access and authorization.
- **Decryptability coverage:** fraction of backup data verified decryptable.

Example:

~~~text
DB restore duration: 25 minutes
Application deployment: 10 minutes
KMS/IAM recovery approval: 2 hours
Actual service recovery: > 2 hours
```

If committed RTO is 1 hour, this plan fails even though the database restored quickly.

---

## 51. MongoDB: Know Which Layer You Are Encrypting

MongoDB offers options depending on **edition, deployment, server/driver versions, and managed provider**:

- Volume/cloud storage encryption at rest.
- Storage engine encryption per capability/edition.
- Client-Side Field Level Encryption (CSFLE) for fields.
- Queryable Encryption in supported versions/constraints.
- TLS for connections and replication.
- Managed backup/snapshot encryption.

Never treat a `mongodb://` URI with TLS as proof that disk data is encrypted, or an encrypted disk as proof that sensitive fields are client-side encrypted.

## 52. MongoDB CSFLE: The Server Need Not See Encrypted Field Plaintext

With client-side field encryption, the Java driver/library encrypts designated fields before sending them to the DB per configuration and capabilities.

Benefits:

- The DB stores ciphertext for protected fields.
- Database users lacking the key cannot decrypt plaintext.
- Keys can be scoped by data domain.

Limitations:

- Queries, indices, and searches on encrypted fields are constrained by mode/version.
- Migrations, key vaults, and drivers must stay compatible.
- Data can still leak via metadata, query patterns, or unencrypted fields.
- Applications holding decrypt rights still see plaintext.
- Backups must preserve **key vault metadata and external KMS access**.

Never hand-roll AES and claim CSFLE/Queryable Encryption guarantees; use the official driver/capabilities matching your version where appropriate.

## 53. MongoDB Queryable Encryption Has Trade-Offs

In supported configurations, Queryable Encryption enables certain queries over encrypted data while reducing server plaintext exposure, yet:

- Supports only specific query types, fields, and indices per version.
- Adds metadata, index, and storage overhead.
- Does not completely hide access patterns.
- Imposes key management and client compatibility requirements.
- Carries migration, schema, and operational limits.

Never assume "encrypted still allows arbitrary filters, sorts, and ranges like plaintext." Define **access patterns first** before adopting field encryption.

## 54. MongoDB Key Vaults and External KMS

In CSFLE/Queryable Encryption models, **data key metadata** may reside in a key vault collection while key material/KEKs are protected by a KMS provider per contract.

If a restore recovers business collections while omitting the key vault or losing KMS access, encrypted fields become unreadable.

A restore runbook must verify:

1. Backups of both business collections and key vault metadata.
2. Key vault access controls.
3. KMS provider and key identifiers.
4. Key versions and rotation states.
5. Compatible driver and library versions.
6. Restore ordering and migration compatibility.
7. Test decryption under an authorized identity.
8. Key audit trails.

## 55. A MongoDB Snapshot Is Not a Copy of Master Keys

Suppose a snapshot contains:

~~~text
users collection ciphertext
encryption key vault encrypted data key records
```

If the KEK in the external KMS is lost, **the key vault record alone is usually insufficient** to recover plaintext DEKs. It holds wrapped material and metadata, not the recovery master key.

Backing up snapshots and preserving KMS access/state are **two independent tasks that must stay synchronized**.

## 56. DynamoDB: Managed Encryption at Rest

DynamoDB provides service-managed encryption at rest; options and key control depend on key mode (AWS owned, AWS managed, or customer managed KMS key per service config).

Check:

- Key type and control plane.
- Table encryption settings.
- Scope covering GSIs, streams, backups, and exports.
- Key policies and IAM.
- Cross-region/account restores, copies, and snapshots.
- Impact of disabling or deleting keys.
- CloudTrail/monitoring and service integration.

DynamoDB encryption at rest **does not mean the Java SDK automatically field-encrypts AttributeValues**. If your threat model requires client-side encryption prior to storage, that is a separate layer.

## 57. DynamoDB: Customer Managed Keys and Availability

Customer-managed KMS keys give greater control over rotation, policies, and lifecycles, along with responsibility never to disable or delete active keys.

Scenario:

~~~text
Table exists
KMS key disabled or policy denies service usage
DynamoDB table access or recovery becomes constrained
```

Exact behavior depends on table state, service integration, and provider semantics. Never guess that every request fails instantaneously or falls back to another key.

Runbooks must monitor **key state + table encryption status + restore usability**.

## 58. Cassandra: File/Volume Encryption and Client Encryption

In Apache Cassandra and compatible deployments, at-rest encryption depends on distribution, version, and infrastructure:

- OS/cloud volume or disk encryption.
- Commitlog/SSTable encryption where supported by your deployment.
- Backup/snapshot encryption.
- TLS between nodes and clients.
- Client-side field encryption when threat models demand stronger isolation.

Never assume every Apache Cassandra version includes built-in TDE like a proprietary managed service. Verify your actual deployment's capabilities and contracts.

Even with encrypted SSTables, copying snapshots to object storage lacking tight policies widens backup exposure.

## 59. Cassandra: Repair/Compaction and Encryption Overhead

Cassandra/LSM engines involve:

- SSTables.
- Memtables/commitlogs.
- Compaction.
- Repair/streaming.
- Snapshots/backups.

Encryption layers can add CPU, I/O, key-access, and operational coupling to each stage. Measure:

- Read/write p95/p99.
- Compaction throughput and queues.
- Snapshot/restore speed.
- Encryption/decryption CPU.
- Disk capacity.
- Key availability on node restarts.
- Multi-node key access.

If nodes require KMS to mount or decrypt data on boot, **cluster recovery after outages** depends on KMS availability at that moment.

## 60. Redis: Data Frequently Lives in RAM

Redis serves reads and writes from memory while potentially producing:

- RDB snapshots.
- AOF persistence logs.
- Backups/export files.
- Replicas.
- Client/network buffers.

Encrypting volumes or managed persistence protects disk files, yet the Redis process holds plaintext in RAM. Never assume "Redis runs on an encrypted disk" protects Redis plaintext from users with Redis command permissions or process memory compromises.

If caches store PII, evaluate TTL/retention, application-layer encryption, access controls, TLS, logging, and backup/export policies.

## 61. Redis: Caches Are Not Automatically "Low Risk"

A Redis cache may hold:

- Session tokens.
- User profile snapshots.
- Authorization-derived state.
- Payment workflow metadata.
- API response caches.

Even if a cache can be rebuilt from the source, **a cache leak is still a security incident**. Likewise, rotating encryption keys at the source while leaving stale plaintext in Redis violates data lifecycle policies.

Architecture designs must apply **data classification and cache retention** alongside primary NoSQL stores.

## 62. Search Indices, CDC, and Analytics Need Encryption Too

A product may encrypt PII in the source, yet an event publisher emits plaintext to Kafka, consumers write to Search, and analytics exports to S3.

Path to inspect:

~~~text
Authoritative NoSQL (encrypted field)
    -> Outbox payload
    -> CDC/broker
    -> Search index
    -> Analytics export
    -> Backup
```

If any downstream stage persists sensitive plaintext, **protecting only the source is insufficient**. Decide data minimization, downstream encryption, tokenization, and consumer access rights per hop.

Avoid encrypting payloads in ways that break legitimate downstream use without designing matching key policies.

## 63. External Backup Encryption

Backups can be encrypted via:

- Storage provider server-side encryption.
- Client-side encryption prior to upload.
- Object-level envelope encryption.
- Backup tool encryption.

Layers can stack, provided you explicitly document:

- Which key encrypts?
- Who is authorized to decrypt?
- Which metadata is required?
- Are copies sent to other accounts or regions?
- What are expiration, retention, and rotation rules?
- Does restore require KMS or network connectivity?
- Do backups have immutable or air-gapped protections?

A `.backup.enc` filename proves neither algorithm strength, provenance, nor restore usability.

## 64. Never Reuse One Single Key for Source and All Backups

If one KEK protects all production data and all DR backups, deleting that key or compromising that account hits both at once.

Consider:

- Backup copies re-encrypted under a separate **DR key boundary** where supported.
- Tightly controlled cross-account key policies.
- Offline/independent escrow if required by threat model and supported.
- Versioned wrapped DEKs.
- Separation of duties.
- Immutable backups protecting against accidental deletion.
- Restore tests under the DR identity.

More keys increase inventory and rotation complexity; track enough metadata to know exactly which backup needs which key.

## 65. "Backup and Key Both Exist" Is Not Enough

A successful restore requires:

\[
\text{Restorable}
=\text{Backup intact}
\land\text{Key usable}
\land\text{Metadata complete}
\land\text{Authorization valid}
\land\text{Compatible decryptor}
\]

This logical expression captures **necessary conditions in an illustrative model**, without exhausting network, dependency, and consistency factors.

Having both backup and key still fails if the application no longer supports legacy schemas or crypto formats. Preserve **format versions, migration scripts, and code/decryptor compatibility**.

## 66. Key Rotation Must Align with Backup Retention

Suppose:

~~~text
Backup retention: 7 years
Current KEK rotated every 12 months
Archived snapshots contain wrapped DEKs from older periods
```

If the organization deletes old KEK material after 6 months without rewrapping or re-encrypting backups, 7-year-old backups become undecryptable.

Account for:

- Longest retention period.
- Legal holds.
- Replicas and off-primary backups.
- Snapshot copies and exports.
- Key rotation schedules.
- Rewrap coverage.
- Backward decryption compatibility.
- Deletion lifecycle approvals.

**Key retention must at least match the lifecycle of dependent ciphertexts**, unless those ciphertexts have been verified migrated to newer keys.

## 67. Rewrapping Backups Without Breaking Integrity

A backup rewrap workflow can:

1. Inventory every backup object and wrapped DEK.
2. Verify old KEK decrypt rights.
3. Unwrap DEKs inside a trusted boundary or call a KMS re-encrypt API where supported.
4. Wrap DEKs under the DR/new KEK.
5. Persist updated envelope metadata **atomically/versioned**.
6. Retain the old envelope until verified.
7. Test-decrypt samples and restore a full representative dataset.
8. Record evidence and provenance.
9. Retire the old key only after full coverage is confirmed.

Never overwrite old wrapped DEKs before the new envelope is durably stored and verified.

## 68. Re-Encrypting Data Under Concurrent Writes

If a migration reads record v10, decrypts, re-encrypts under a new DEK, and writes back while a concurrent business update writes v11, the migration can **overwrite newer business data with stale plaintext**.

Use:

~~~text
Read payload + business version v10
Decrypt / re-encrypt
Conditional update:
  WHERE businessVersion == v10
  SET new encryption envelope
```

If CAS fails, re-read current state and retry. Re-encryption should update **encryption metadata/ciphertext** without arbitrarily resetting business versions; consider a separate `encryptionRevision` to track crypto migrations.

## 69. Re-Encryption Can Impact Indices and CDC

A migration updating ciphertext across an entire collection can cause:

- Write amplification.
- Replication lag.
- CDC events firing even though business values did not change.
- Unnecessary Search projection rebuilds.
- Cache invalidation storms.
- Increased storage churn and backup growth.
- Contention with live business writes.

Provide filters or metadata so consumers distinguish **cryptographic re-encryption** from **semantic business changes** where event contracts allow.

Load-test, batch/rate-limit, and verify source-of-truth correctness before running in production.

## 70. Key Migrations Need Checkpoints and Rollback

A migration job should track:

~~~text
jobId
sourceKeyVersion
targetKeyVersion
batchSize
lastProcessedCursor
successCount
conflictCount
retryCount
irrecoverableErrorCount
verifiedCount
start/end time
```

Checkpoints must be durable and never skip unfinished records. `lastProcessedCursor` alone may miss records when scans contend with concurrent updates; understand scan/snapshot semantics and reconcile afterward.

Rollback may require retaining both old and new wrapped DEKs during transition. Never disable the old key when a migration hits 99.9% and straggler records remain unverified.

## 71. Inventory Key Management Metadata by Source

An inventory:

| Data / Source | Key Scope | Version | Backup Dependency | Recovery Owner |
|---|---|---|---|---|
| User PII fields | Per environment/tenant KEK | v3 | Source + key vault backups | Security + Data platform |
| MongoDB volume | Storage/KMS integration | provider-managed ID | Snapshots/volumes | Infra |
| DynamoDB tables | Customer managed KMS | logical key | PITR/export copies | Cloud platform |
| Redis RDB backups | Backup encryption key | key revision | Object storage archives | Platform |
| Search index | Managed disk encryption | key ID | Snapshots | Search team |
| Analytics exports | Object-level key | per export manifest | Long-term archives | Data engineering |

Automate discovery and metadata updates where possible rather than relying on manually edited spreadsheets staying accurate.

## 72. Build a Reverse Key Dependency Map

Questions to answer before disabling or deleting a key:

~~~text
Which datasets require key K?
Which backups require K?
Which applications can decrypt through K?
Which DR region/account must access K?
Which historical ciphertext still uses K?
Which child DEKs are wrapped by K?
Which workflows will fail if K is unavailable?
```

An API call counter of zero over the past month **does not mean no 5-year-old backup depends on that key**.

Dependency inventories must combine ciphertext key references, backup manifests, KMS audit logs, and retention governance records.

## 73. Cryptographic Erasure and Its Limits

**Cryptographic erasure** intentionally renders encrypted data unreadable by destroying the required key.

It succeeds only if:

- The data truly exists solely as ciphertext protected by that key.
- Zero plaintext copies, caches, backups, or dumps remain.
- Zero uncontrolled copies of the key exist elsewhere.
- No alternative KEK or escrow can decrypt it.
- Encryption was implemented soundly.
- Recovery/retention obligations and legal holds are respected.

Never claim "we deleted the key, so data vanished from every cache, log, and third party." Privacy-driven deletions must coordinate physical/logical purging across copies per policy.

## 74. Suspected Key Compromise vs. Key Loss

Lost key: risk of **loss of availability**.

Compromised key: risk of **loss of confidentiality and/or integrity**.

A suspected key compromise requires:

1. Establishing scope and evidence.
2. Cutting off attacker access.
3. Rotating, rewrapping, and re-encrypting per security plan.
4. Assessing which ciphertexts and plaintexts may have been exposed.
5. Reviewing logs, exports, key usage, and side channels.
6. Revoking compromised credentials/tokens.
7. Preserving forensic evidence per procedure.
8. Fulfilling legal and policy breach-notification duties if applicable.
9. Never disabling the key before securing a plan to preserve legitimate decryption/migration.

**Rotating an alias alone** does not protect historical ciphertext if the attacker already captured the old key.

## 75. Case Study: Encrypted Data with Overly Broad Key Policies

Suppose every service holds:

~~~text
kms:Decrypt on all production keys
```

A low-privilege compromised service can then decrypt datasets it has no business reading.

Remedies:

- Separate keys by data classification.
- Role-based least privilege.
- Encryption context constraints.
- Network and identity policies.
- No direct decrypt rights for backup-only roles.
- Anomaly detection on decrypt usage.
- Per-service KMS authorization reviews.

Encryption without key authorization leaves a weak security boundary.

## 76. Keys in CI/CD Pipelines

A frequent mistake:

~~~text
Deploy pipeline:
  download production key material
  write it into environment file
  bake it into Docker image
```

Container registries, logs, and artifact caches can retain keys long-term.

Better approach:

- Application workload identities / short-lived credentials.
- Runtime KMS calls with least privilege.
- Secrets manager for needed credentials.
- Zero plaintext master keys in CI.
- Redacted logging.
- Separate staging/prod trust boundaries.
- Audit authorization changes.

Building a Java JAR never requires knowing plaintext KEKs.

## 77. Key Custody in Containers and the JVM

Java runtimes can hold:

- Plaintext DEKs in heap byte arrays.
- Decrypted fields as immutable `String`s.
- Serialization buffers.
- HTTP response bodies.
- Traces/debug logs.
- Core/heap dumps.
- Swap/temp files.

Controls to manage:

- Minimize how long plaintext lives.
- Limit object copies and byte-array lifetimes where feasible.
- Disable or restrict heap dumps per security policy.
- Never dump secrets in crash reporters.
- Enforce process/container isolation.
- Apply least privilege to debug/attach tools.
- Enforce short TTL/size limits on decrypted caches, or avoid caching.
- Redact logs.

**Calling `Arrays.fill(keyBytes, 0)` is useful hygiene in some places, not proof that the Java heap holds zero remaining copies.**

## 78. Never Store Plaintext in Logs or Metrics

A trace like:

~~~text
encryptedFieldCiphertext = ...
kmsKeyRef = ...
operation = decrypt
result = success
durationMs = 20
```

suffices for diagnostics without logging:

~~~text
plaintext phone number
raw DEK
full DecryptResponse
authorization token
```

Even ciphertext can constitute sensitive metadata subject to retention policies; avoid logging bulky payloads needlessly.

Use metric labels like `keyClass`, `operation`, `status`, and `region` instead of raw user IDs or high-cardinality individual key IDs.

## 79. Never Let Crypto Operations Mask Data Errors

When decryption fails, distinguish:

| Symptom | Likely Cause | Action |
|---|---|---|
| KMS AccessDenied | IAM/key policy/context | Check identity/policy; never try random keys |
| KMS Disabled | Key state | Run restore/access approval workflow |
| Key not found | Wrong region/account/key ID or deleted | Check dependency inventory and DR |
| KMS throttled/timeout | Capacity/network/service | Bounded retry/backoff |
| AEAD tag invalid | Wrong key/AAD/corrupt payload | Quarantine and investigate forensics |
| Unsupported format | Schema/algorithm migration | Compatible decoder/upcaster |
| Missing wrapped DEK | Incomplete backup/serialization | Restore metadata |
| Business record missing | Source/key lookup | Do not mislabel as crypto failure |

Never catch every exception and return HTTP 404—users would think the entity does not exist when the key is actually disabled.

## 80. Query/Index Trade-Offs Under Field Encryption

A field like email often requires:

~~~text
lookup user by normalized email
```

AES-GCM uses a fresh random nonce per encryption, so it **forbids equality lookups via raw ciphertext comparison**. Identical plaintexts yield different ciphertexts.

Design options:

- Read with an alternate key and decrypt in the app.
- Use supported **Queryable Encryption**.
- Use a proper tokenization directory.
- Use a blind index via keyed HMAC over canonicalized values, bounding leakage and authorization.
- Separate encrypted display values from lookup tokens.
- Never use deterministic IVs with AES-GCM just to "enable indexing."

Each choice carries distinct leakage, rotation, and query trade-offs.

## 81. HMAC Blind Indices: Use With Caution

A blind index computes:

~~~text
normalized = canonicalizeEmail(email)
blindIndex = HMAC-SHA256(indexKey, normalized)
```

and stores both encrypted email and `blindIndex`. Note:

- Equality and frequency patterns leak.
- Broken canonicalization creates business collision bugs.
- Separate index keys from encryption keys.
- Rotating HMAC keys typically requires full reindexing.
- Sharing one `indexKey` across tenants enables cross-tenant correlation.
- Low-entropy plaintexts can be probed if an attacker gains an HMAC oracle.
- Never replaces authorization or business uniqueness constraints.

Never call an unsalted SHA-256 digest of an email "PII encryption": emails are easily dictionary-attacked.

## 82. Search, Sort, and Range Queries Are Not Supported by Default on Ciphertext

An API requesting:

~~~text
find users where salary > 20000000
sort by encryptedLastName
full-text search encryptedNote
```

Standard AEAD cannot run these directly while preserving opaque plaintext secrecy.

Options include:

- Splitting schemas between indexable and confidential fields.
- Protected search tokens/indices.
- Vetted specialized encryption schemes.
- A search service authorized to hold minimal projections.
- Queryable Encryption within its supported feature bounds.
- App-side filtering on small bounded datasets.
- Redesigning access patterns.

Never invent custom order-preserving encryption on sensitive data just to preserve sorting.

## 83. Field Encryption and Schema Migrations

An older record may contain:

~~~json
{
  "encryptionFormatVersion": 1,
  "nameEncrypted": "...",
  "keyRef": "key-old"
}
~~~

Newer records use format v2. Applications need:

- Decoders supporting both v1 and v2 during migration.
- Writers emitting v2 once rolled out.
- Checkpointed backfill/rewrap/re-encryption.
- Version/generation ordering to stop overwriting newer updates.
- Testing restores of v1 snapshots with compatible application versions.
- Retiring v1 decoders and keys only after zero dependencies remain.

Never deploy v2-only code and delete the old key while backups still hold v1 records.

## 84. Encryption Increases Latency and Cost

Contributing factors:

- AES-GCM CPU.
- Serialization/base64 size expansion.
- KMS `GenerateDataKey`/`Decrypt` RTT.
- Per-record wrapped DEK storage overhead.
- Memory allocations and GC.
- Key cache misses.
- Network distance to KMS region.
- Retries under KMS throttling.
- Index limitations forcing broader data reads.

Measure p50/p95/p99 on **encryption/decryption paths**, KMS calls/sec, error rates, crypto CPU, and query plans after adopting encrypted schemas.

Never extrapolate end-to-end API latency from raw AES throughput benchmarks alone.

## 85. Cost Model for Envelope Encryption

Assume:

~~~text
1,000 new encrypted records/s
one GenerateDataKey per record
500 fresh decrypts/s
cache hit ratio for key unwrap = 80%
```

Naive estimate:

~~~text
GenerateDataKey calls: 1,000/s
Decrypt calls for cache misses: 100/s
```

Actual numbers depend on:

- DEK sharing/caching scope.
- Per-tenant vs. per-record key granularity.
- Authorization policies.
- Read access patterns.
- Key cache invalidation.
- KMS quotas, pricing, and latency.
- Multi-region routing.

Never widen DEK caching excessively just to cut KMS calls if doing so breaks isolation or widens blast radius.

## 86. When KMS Throttling Builds Queues

If Java decrypts 10,000 records/s and every record hits KMS, KMS rate limits become a bottleneck:

~~~text
Java request
  -> encrypted record read
  -> KMS Decrypt queue
  -> KMS throttling
  -> retries
  -> HTTP p99 grows
```

Mitigations:

- Very short-lived plaintext DEK caching per policy/SDK.
- Batching same-object/same-key operations where supported.
- Right-sizing envelope/DEK granularity.
- Rate limits and backpressure.
- Quota reviews.
- Regional locality.
- Controlled prewarming during DR drills.

Never bypass `Decrypt` with plaintext fallbacks.

## 87. Decryption and Recoverability SLOs

Beyond API latency, track:

- `DecryptSuccessRate`.
- `KmsPermissionDenied`.
- `KmsTimeout/ThrottleRate`.
- `UnknownKeyReference`.
- `AeadAuthenticationFailureRate`.
- `OldKeyUsageCount`.
- `CiphertextByKeyVersion`.
- `PendingDeletionDependentRecords`.
- `BackupDecryptabilityCoverage`.
- `RestoreDrillDuration`.
- `KeyRecoveryDrillPassRate`.

A key unused by online APIs may still be vital for backups; **zero online calls to an old key is never sufficient proof for deletion**.

## 88. Encrypted Backups Need a Manifest

Example:

~~~yaml
backupId: backup-2026-11-14
source:
  databaseEngine: MongoDB
  clusterId: catalog-prod
  snapshotPoint: recorded
encryption:
  mode: envelope
  algorithm: AES-256-GCM
  formatVersion: 2
  wrappingKey:
    provider: KMS
    immutableKeyRef: recorded
    region: recorded
    account: recorded
  wrappedDekLocations:
    - backupManifest
  aadFormatVersion: 1
  ciphertextChecksums: recorded
restore:
  supportedDecoderVersions:
    - 1
    - 2
  requiredIdentity: approvedDrRole
  testRecordIds: maskedAuthorizedSamples
retention:
  expiresAt: policyDefined
  legalHold: evaluated
validation:
  objectIntegrity: pending
  decryptCanary: pending
  restoreDrill: pending
~~~

This is an **illustrative documentation YAML**, not metadata auto-generated by MongoDB or AWS. Never place raw secrets or PII inside backup manifests. Protect manifests for integrity and write access so attackers cannot swap key references.

## 89. Hashes/Checksums vs. AEAD Tags Serve Different Goals

- **Checksums/hashes** detect byte-level corruption when compared against a trusted value.
- **AEAD tags** authenticate ciphertext and AAD with a secret key.
- **Backup manifest signatures/MACs** protect metadata and provenance.
- **DB consistency checks** validate internal database structures.

An unsigned SHA-256 digest stored next to a file can be forged alongside the file by an attacker; it catches accidental corruption, not malicious tampering.

A single AEAD-decrypted sample does not prove **the whole backup** has zero missing records. Verify full dataset coverage and run restore tests.

## 90. Backup Integrity Differs from Decryptability

For instance, object storage checksums pass, yet the KMS key was deleted: `sha256sum` succeeds while decryption fails.

Conversely, the KMS key works, yet the backup lacks files, indices, or commit logs required for point-in-time recovery: individual object decryption passes while database consistency fails.

Verify all layers:

1. Complete backup bytes.
2. Matching metadata/manifests.
3. Cryptographic decryption and authentication pass.
4. Database restore and consistency pass.
5. Application schema/decoders pass.
6. Business integrity assertions pass.
7. Recovery duration satisfies RTO/RPO.

**No single metric replaces an actual restore drill.**

## 91. Restoring Into an Isolated Environment

A recovery drill should follow:

~~~text
Isolated DR environment
  -> Approved restore operator
  -> Temporary least-privileged KMS grant
  -> Restore encrypted backup
  -> Verify key references and data
  -> Decrypt canary records with authorized test identity
  -> Run correctness assertions
  -> Securely destroy temporary copies after drill
~~~

Avoid restoring real PII into an overly broad test account. When real data is required to prove decryptability, enforce network isolation, access logging, retention cleanup, and approved policies.

## 92. What Can a Canary Record Verify?

An **encrypted recovery canary** is an authorized test record encrypted under a monitored key. During recovery, the application decrypts it and compares against expected content/format.

Canaries catch early:

- Wrong key or KMS region.
- IAM denials.
- Missing wrapped DEKs.
- Incompatible format decoders.
- AAD mismatches.
- Algorithm or key-state errors.

However, **a single canary does not prove all data and keys are recoverable**. Maintain canaries across key classes, legacy versions, archive generations, and representative backups.

## 93. Measure Recoverability on a Concrete Schedule

A program might adopt (per risk and SLOs):

- Daily/weekly KMS key-state monitoring.
- Regular encrypted backup integrity verification.
- Monthly test-decryption of representative canaries.
- Quarterly full isolated restore simulations.
- Annual cross-region/account DR exercises.
- Before key retirement: targeted restore under the old key.
- After major crypto/schema upgrades: backward compatibility tests.
- After policy changes: DR identity access checks.

This cadence is a **planning example**, not a universal mandate. Data classification, compliance, and RTO/RPO dictate exact frequencies.

## 94. A Key Recovery Runbook Must Be More Than a List of CLI Commands

Include:

- Incident classification.
- Roles and emergency approval contacts.
- Immutable key IDs, regions, and accounts.
- Dataset and backup dependency maps.
- Key states and policy/grant prerequisites.
- Controlled decrypt-check steps.
- Backup/snapshot restore sequence.
- Fallbacks during KMS outages.
- Constraints for compromised keys.
- Evidence collection and auditing.
- Decision gates and stop conditions.
- Escalation paths if recovery fails.
- Post-incident inventory and migration updates.

If the runbook lives inside the very cloud account that got locked out, responders lose their instructions too. Keep a controlled offline copy outside that trust boundary.

## 95. Never Allow "Fallback to Plaintext" When KMS Fails

An anti-pattern:

~~~java
try {
    saveEncrypted(record);
} catch (KmsUnavailableException e) {
    savePlaintext(record); // Unsafe.
}
~~~

During a KMS outage, incoming records get persisted in plaintext and easily missed after recovery.

Safer business-aligned alternatives:

- Fail closed and return temporary unavailability.
- Persist requests durably in an encrypted staging area backed by independent key availability.
- Queue workloads under security policy—never write temporary plaintext to disk.
- Fail over to a pre-tested compatible region/KMS path.
- Keep retries idempotent.
- Trigger an incident if ingestion stalls.

## 96. Never Auto-Disable Keys Based Solely on Zero Traffic Metrics

Suppose `KEK-2019` sees zero online decrypt calls for 90 days, yet still protects archival backups retained through 2029.

Automated key cleanup scripts can mistake it for unused and schedule deletion.

Retirement policies must verify:

- Active data dependencies.
- Archived backups.
- Legal holds.
- Offline/disaster recovery needs.
- Historical decoder/format support.
- Key escrow and recovery custody.
- Business sign-off.
- Relevant restore drill results.

**Never use "last used" as the sole criterion to delete a key.**

## 97. Recovering From Ransomware Involving Keys

If an attacker gains rights to:

- Delete source data.
- Delete backups.
- Disable or schedule deletion of KMS keys.
- Alter IAM grants.
- Rewrite snapshots or backup manifests.

replication or daily snapshots alone will not save you. Require:

- Immutable backups with retention locks where supported.
- Separate account/role trust boundaries.
- Protected key policies and deletion safeguards.
- MFA/approvals for privileged actions.
- Alerts on key disables and deletions.
- Recovery credentials isolated outside the compromised zone.
- Provenance and integrity verification.
- Regular restore rehearsals.

Evaluate **IAM account blast radius** alongside AES strength.

## 98. Encryption-Layer Selection Matrix by Data Type

| Data Class | At-Rest Encryption | Field/Client Encryption | Additional Concerns |
|---|---|---|---|
| Public catalog | Usually enabled per infra policy | Usually not required | Integrity, query performance |
| Tenant profile/PII | Yes | Consider per threat model | Queries/indices, consent, data retention |
| Payment tokens | Yes | Tokenization/encryption per applicable standards | Never store raw payment credentials yourself |
| Password verifiers | Yes | Never store encrypted passwords for comparison | Dedicated password hashing |
| Session tokens | Yes | Consider keyed digests/encryption | TTL, revocation, caching |
| Audit records | Yes | Per sensitivity | Integrity, append-only, access policies |
| Search projections | Yes | Only readable fields needed | Data minimization, access patterns |
| Backups/exports | Yes | Separate envelopes when needed | Key escrow, DR, retention |
| Logs/metrics | Storage encryption | Redaction first | Keep plaintext/DEKs out of logs |

The goal is not "encrypt every field at all costs"; encryption must fit **threat models and access patterns** without breaking correctness, privacy, or recoverability.

## 99. Minimal Encryption Contract for a Repository

A Java Repository can shield the domain layer from AES/KMS mechanics while still surfacing explicit failure modes:

~~~java
public interface ProtectedProfileStore {
    SaveEncryptedOutcome saveProfile(
        TrustedTenantContext tenant,
        String profileId,
        SensitiveProfile profile,
        long expectedVersion
    );

    DecryptOutcome readProfile(
        TrustedTenantContext tenant,
        String profileId
    );
}
~~~

Types are domain placeholders. Outcomes should distinguish:

- Saved with new version.
- Conflict (`expectedVersion` mismatch).
- Not found / permission denied.
- KMS temporarily unavailable.
- Key disabled, deleted, or missing.
- Unsupported encryption format.
- AEAD authentication failed.
- Unknown database write outcome.

**Never turn a decryption error into an empty document** that lets callers accidentally overwrite intact ciphertext.

## 100. Separate `businessVersion` from `encryptionRevision`

A document:

~~~json
{
  "_id": "p-101",
  "businessVersion": 82,
  "encryptionRevision": 5,
  "encryptionFormatVersion": 2,
  "encryptedPhone": {
    "keyRef": "immutable-key-id",
    "wrappedDek": "...",
    "nonce": "...",
    "ciphertext": "..."
  }
}
~~~

A migration swapping wrapping keys **without changing the phone number** can increment `encryptionRevision` while leaving `businessVersion` intact per contract.

This helps:

- CDC consumers avoid mistaking key maintenance for customer edits.
- CAS migrations avoid overwrites.
- Auditors verify payloads were re-encrypted.
- Backfills progress record-by-record.
- Tracking which key versions await retirement.

If schema/business policies require incrementing a version on any physical write, adopt an explicit convention that still **distinguishes semantic changes** from cryptographic maintenance.

## 101. Conditional Migration Pseudocode

~~~text
for each encrypted record:
  record = readCurrentState()
  if record.keyVersion == targetKeyVersion:
      mark already migrated
      continue

  oldPlaintext = decryptWithAuthorizedOldKey(record)
  newEnvelope = encryptWithTargetKey(
      plaintext=oldPlaintext,
      aad=canonicalAad(record.identity)
  )

  updated = conditionalReplaceEncryptionFields(
      id=record.id,
      expectedBusinessVersion=record.businessVersion,
      expectedEncryptionRevision=record.encryptionRevision,
      newEnvelope=newEnvelope,
      newEncryptionRevision=record.encryptionRevision + 1
  )

  if not updated:
      re-read and retry in bounded work queue
  else:
      verify decrypt on new envelope
      mark record complete
~~~

Every side effect must follow policy. If a worker crashes after updating the DB but before checkpointing, restarting must recognize `targetKeyVersion` and proceed idempotently without endless rewrites.

## 102. Per-Tenant Key Access Does Not Replace Tenant Authorization

Suppose a Java service holds permission to decrypt Tenant A's KEK, yet the API takes `tenantId` from the client. An attacker can send `tenantId=A` to read Tenant A's data.

Enforce:

1. Authenticate caller.
2. Resolve **trusted tenant identity** from server-side context.
3. Authorize record action.
4. Look up the document within tenant scope.
5. Decrypt with the authorized key.
6. Bind AAD to exact tenant, record, and field.
7. Audit access per policy.

KMS encryption context shrinks blast radius, yet **never replaces steps 1–4**.

## 103. Never Accept Arbitrary Key IDs from Client Payloads

An API must never let clients pick an arbitrary `kmsKeyId` in the request body that the server then passes to `Decrypt`:

~~~json
{
  "profileId": "p-101",
  "kmsKeyId": "some-other-tenant-key"
}
~~~

Keys, key policies, and tenant scopes must come from **trusted server configuration and verified record metadata**. When an app reads `keyRef` from stored ciphertext, verify that `keyRef` belongs to the allowed key set for that data class and tenant.

Otherwise, the service can become a **decrypt oracle** or touch another tenant's keys.

## 104. Key Policies and Network Identities Must Be Valid in DR

A key may exist in the right account and stay enabled, yet fail in DR because:

- The DR workload lacks the IAM role or trust relationship.
- Key policy permits only principals from the old production environment.
- Network egress to KMS is blocked.
- Required VPC endpoints or private DNS are missing.
- Encryption context policies require a tag absent in DR.
- Security approvals take longer than RTO.

DR drills must use **the exact intended DR role and topology**, not an all-powerful account administrator.

## 105. Spinning Up DR Environments Without Exposing Real Data

A recovery drill environment should enforce:

- Isolated networking.
- Dedicated KMS grants or DR-specific roles.
- Restricted operator access.
- Audit logging.
- Zero default public endpoints.
- Zero uncontrolled debug dumps.
- Zero downstream messages/notifications emitted from restored data.
- Sanitized test endpoints.
- TTLs and cleanup for temporary resources.
- Verified deletion/cleanup post-drill.

If restoring a production backup containing sensitive data, treat the DR drill environment as **production-sensitivity**, even if it lives only a few hours.

## 106. Recovery Copies Must Be Independently Verified

A backup kept inside the same account, cloud region, and trust boundary as the source shares vulnerability to:

- Credential compromises.
- KMS policy mistakes.
- Destructive automation.
- Regional outages.
- Backup deletions.
- Network lockouts.

Designs may place copies in an independent account/region with distinct roles, retention, and key boundaries. Yet **independence does not mean automatic decryptability**; verify KMS/cross-account grants and supported copy/re-encryption workflows.

## 107. Make "Restore Drill Passed" Criteria Concrete

A restore drill can check:

~~~text
[ ] Backup selected by timestamp is complete.
[ ] Source and manifest checksums verified.
[ ] Correct key IDs/versions resolved.
[ ] KMS decrypt under DR identity succeeds.
[ ] No plaintext keys copied into scripts/logs.
[ ] Restored NoSQL engine opens datasets.
[ ] Encrypted fields decrypt and AEAD tags validate.
[ ] Indexes, key vault, CDC positions consistent.
[ ] Row/document counts meet expectations.
[ ] Business canaries preserve invariants.
[ ] Application reads required records.
[ ] RPO/RTO measured from incident trigger.
[ ] Cleanup of temporary production data confirmed.
[ ] Evidence and exceptions recorded.
~~~

**Restoring one record** is a useful canary check, not a substitute for dataset coverage and business-logic drills.

## 108. Keys and Backups Need Clear Ownership

A conceptual RACI example:

| Activity | Service owner | Security | Cloud/DB platform | DR operator |
|---|---|---|---|---|
| Choose data classification | Accountable | Consulted | Consulted | Informed |
| Create KMS keys/policies | Consulted | Approves | Implements | Informed |
| Manage app key references | Implements | Reviews | Supports | Informed |
| Rotation and migration | Owns data semantics | Approves policy | Runs infrastructure | Tests restore |
| Emergency enable/disable | Consulted | Approves incident action | Executes | Verifies |
| Backup integrity | Consulted | Audits | Implements | Verifies |
| Full recovery drill | Validates business | Observes | Restores platform | Coordinates |
| Delete old key | Confirms zero dependencies | Approves | Executes | Confirms DR coverage |

Assign roles per your organization. Never hand full encryption and key-deletion power to an unmonitored automation account.

## 109. Mandatory Conditions Before Retiring a Key

A **retirement gate** may require:

~~~text
Key: KEK-v1
New writes using v1: zero (confirmed)
Active records using v1: zero (scanned)
Archived wrapped DEKs using v1: zero or verified rewrapped
Backups requiring v1: zero or recoverable under alternate approved key
Legal hold/recovery obligations: reviewed
Restore test under new key: passed
No out-of-date application instances still need v1: verified
Security approval: recorded
Rollback window: completed
```

If any condition remains unproven, never delete the key simply because a rotation calendar date arrived.

## 110. Key Rotation Across Non-Simultaneous Microservice Deployments

A multi-pod/multi-service fleet:

~~~text
Pod A supports format v1 only
Pod B supports formats v1 and v2
Writer C begins emitting format v2
```

Pod A will fail to decrypt newer records. Safe rollout uses:

1. Deploy **read compatibility** first.
2. Verify all active readers support the new format/key.
3. Switch writers to the new format.
4. Observe and migrate old data in the background.
5. Retire old reader support after full coverage.
6. Retire old keys after verifying backup dependencies.

This is the **expand-and-contract** pattern for cryptographic schemas, not a single config flip.

## 111. Key Compromise: Migrations Must Recalculate Exposure

When an old key may have leaked, merely rewrapping the same DEK does not solve everything:

~~~text
Attacker has:
  old KEK
  old wrapped DEK
  old ciphertext
```

If the attacker captured all three, they can still decrypt stolen copies even after you rewrap the DEK under a new KEK. To protect future data, **generate fresh DEKs and re-encrypt payloads**, rotate credentials, block unauthorized access, and assess previously exposed records.

Never claim key rotation "revokes" plaintext already read in the past.

## 112. Encrypting Backups Before Upload Does Not Replace Bucket Security

An encrypted backup object still requires:

- Blocking public access.
- Least-privilege IAM.
- Object versioning and immutable retention.
- Deletion safeguards.
- Auditing of reads and copies.
- Secure transfer over TLS.
- Data lifecycle and retention rules.
- Object/manifest integrity verification.

Ciphertext can still be **deleted, corrupted, held for ransom, or replayed**, even if the attacker cannot decrypt it. Availability and integrity matter as much as confidentiality.

## 113. Key Management and Incident Timelines

Timeline:

~~~text
08:00 KMS key policy changed
08:03 Java decrypt error rate starts rising
08:04 Customer profile endpoint p99 increases
08:06 Key access denied for DR role
08:10 Backup restore job fails
08:20 Incident escalated to security/platform
```

An effective timeline dashboard correlates:

- Key policy, grant, and alias changes.
- Service deployments.
- KMS API successes, denials, and timeouts.
- Encryption/decryption failures.
- Database read/write success rates.
- Restore jobs.
- Old-key usage.
- Incident approvals.

With only "database read failed" logs, it is hard to see **KMS as the root cause**.

## 114. Recovery Must Prevent Secondary Destructive Actions

When decryption fails due to an unavailable key, automated workflows can easily cause worse damage:

- Deleting records assuming they are corrupt.
- Overwriting ciphertext with nulls.
- Re-encrypting under a new key without valid plaintext.
- Disabling the key a second time.
- Deleting "unreadable" backups.
- Sending false error notifications to users.
- Retrying aggressively and worsening KMS throttling.

A safe mode should:

1. Halt writes that could destroy unreadable data.
2. Preserve ciphertext and metadata intact.
3. Queue work durably for later processing.
4. Rate-limit retries and protect IAM credentials.
5. Escalate when key states or policies are unclear.

## 115. Exercise A — Does Disk Encryption Hide Data From Database Users?

**Scenario:** A MongoDB volume is encrypted. A database user holds read access to a collection storing phone numbers in plaintext.

**Question:** Can that user see the phone numbers?

**Solution approach:** Yes. At-rest storage encryption protects disk files, not authorized database queries. To restrict plaintext visibility at the database layer, consider client-side field encryption paired with proper authorization.

## 116. Exercise B — AES-GCM Nonce Reuse

**Scenario:** Java uses the same AES key and a fixed nonce for every phone number.

**Question:** Is this design safe?

**Solution approach:** No. AES-GCM nonce reuse under the same key is a critical vulnerability. Each encryption requires a unique nonce per protocol; random 96-bit nonces carry usage/collision bounds that must be managed at scale.

## 117. Exercise C — Ciphertext Moved Across Tenants

**Scenario:** Tenant A's encrypted phone number is copied onto Tenant B's record.

**Question:** How does AAD help?

**Solution approach:** If AAD authenticates `tenantId,entityId,fieldName` and the app derives context from trusted server state, decryption under Tenant B will fail AAD/tag verification. Proper authorization and canonical AAD remain required.

## 118. Exercise D — Is a Wrapped DEK a Plaintext Key?

**Scenario:** A record contains `wrappedDek` and ciphertext.

**Question:** Can someone who steals the database immediately use `wrappedDek` to decrypt?

**Solution approach:** No, provided wrapping used a properly protected KEK and the attacker lacks unwrap rights. Still, metadata leaks, overly broad app/KMS permissions, or key compromises alter that risk.

## 119. Exercise E — Lost KMS Key with Snapshot Intact

**Scenario:** An encrypted snapshot is intact, yet the KEK was permanently deleted with no escrow or alternate key copy.

**Question:** Can plaintext be recovered from the snapshot alone?

**Solution approach:** Not practically if encryption was implemented correctly. Recover from another usable source/backup; never promise recovery of a permanently destroyed master key.

## 120. Exercise F — Disabled Key

**Scenario:** A key still exists but is disabled.

**Question:** How should you investigate?

**Solution approach:** Verify key ID/state, disablement reason, IAM/policies, and security incident context; re-enable only with approval when safe, then test-decrypt a canary record.

## 121. Exercise G — Repointed Alias

**Scenario:** `alias/pii` now points to KEK-v2, while older backups used KEK-v1.

**Question:** Should decryption blindly use the new alias without checking metadata?

**Solution approach:** No. Use the immutable key identity/metadata stored with historical ciphertext, or KMS key-version handling per contract. Mutable aliases generally serve new writes.

## 122. Exercise H — Rewrap vs. Re-Encrypt

**Scenario:** Policy requires rotating the KEK; DEKs remain uncompromised.

**Question:** Can we rotate without rewriting the business payload ciphertext?

**Solution approach:** Yes, rewrap DEKs under the new KEK where supported. If DEKs were also exposed or policy demands full payload rotation, re-encrypt payloads under fresh DEKs.

## 123. Exercise I — Compromised Key

**Scenario:** An attacker obtained the old KEK and old ciphertext.

**Question:** Does rewrapping today erase the secrecy already lost?

**Solution approach:** No. Already-stolen records can still be decrypted offline; run incident response, impact assessment, scoped rotation/re-encryption, access revocation, and required notifications.

## 124. Exercise J — Re-Encryption Race Condition

**Scenario:** Migration reads record v10; user updates to v11; migration writes v10 back under a new key.

**Question:** What went wrong?

**Solution approach:** Lost update. Enforce conditional writes checking `businessVersion`/`encryptionRevision`; on CAS failure, re-read and retry.

## 125. Exercise K — MongoDB CSFLE Backups

**Scenario:** A backup captures business collections yet omits key vault metadata.

**Question:** Is the restore enough to decrypt fields?

**Solution approach:** Likely not. Back up key vault metadata alongside external KMS access and verify via restore drills.

## 126. Exercise L — DynamoDB KMS

**Scenario:** A table uses a customer-managed key; the team edits IAM policies, cutting off the service/role from key access.

**Question:** How should the application team respond?

**Solution approach:** Classify as a KMS/key-permission incident; check table state and service integration, and repair policies with approval rather than creating a new key hoping old data decrypts.

## 127. Exercise M — Cassandra Disk Encryption

**Scenario:** A cluster uses volume encryption and copies snapshots to object storage.

**Question:** Can bucket encryption and access policies be skipped?

**Solution approach:** No. Backup/snapshot storage and transfers cross their own trust boundaries; verify exact snapshot format/ciphertext and storage encryption policies.

## 128. Exercise N — Redis PII Cache

**Scenario:** Profile data is client-side encrypted in the source, yet after decryption the app caches plaintext in Redis.

**Question:** Does source at-rest encryption still protect Redis data?

**Solution approach:** Not directly. Redis caches and persistence must be classified, encrypted/protected, or kept free of unnecessary PII.

## 129. Exercise O — SHA-256 of Email

**Scenario:** An app stores `SHA256(email)` as a search index and calls it encryption.

**Question:** What is the flaw?

**Solution approach:** One-way hashing is not encryption; low-entropy emails are vulnerable to dictionary attacks. Consider threat-modeled keyed HMAC blind indices with protected keys, or supported queryable encryption.

## 130. Exercise P — Old Key with Zero API Calls

**Scenario:** Key v1 saw zero online calls for three months, while backup retention is seven years.

**Question:** Is it eligible for deletion?

**Solution approach:** No. Complete key→backup mapping, rewrap/re-encryption verification, and restore drills before retirement.

## 131. Exercise Q — Backup Checksum Passes, Decrypt Fails

**Scenario:** A backup's SHA-256 checksum matches, yet KMS returns `AccessDenied`.

**Question:** Is the backup recoverable right now?

**Solution approach:** Bytes may be intact, yet the backup is currently unusable; restore authorization/key paths and verify decrypt+restore.

## 132. Exercise R — Key Recovery RTO

**Scenario:** DB restore takes 25 minutes, deployment takes 10 minutes, key grant approval takes 2 hours; RTO SLO is 1 hour.

**Question:** Does this meet the SLO?

**Solution approach:** No. KMS/IAM recovery sits on the critical path and breaches RTO despite fast database restoration.

## 133. Exercise S — Matching Alias Across Regions

**Scenario:** Region B has an alias with the same name as Region A, and ciphertext is copied from A to B.

**Question:** Is decryption guaranteed?

**Solution approach:** No. Key material, identity, policies, and provider multi-region semantics must be proven through real decrypt tests.

## 134. Exercise T — Java Memory

**Scenario:** Java calls `Arrays.fill(dekBytes, (byte)0)` after decrypting.

**Question:** Can you claim zero plaintext DEK remains in process memory?

**Solution approach:** No. Ciphers/providers, `SdkBytes`, `SecretKeySpec`, or GC copies may retain material alongside plaintext payloads/strings. Clearing arrays is risk-reduction hygiene, not an absolute guarantee.

## 135. Exercise U — KMS Outage Fallback

**Scenario:** To preserve availability, a developer proposes storing plaintext temporarily while KMS is down.

**Question:** Should this be allowed?

**Solution approach:** Not under policies requiring encryption; that is a fail-open flaw leaking data. Use fail-closed handling, durable encrypted queues, or tested recovery paths.

## 136. Exercise V — Decryptable Ciphertext, Legacy Schema

**Scenario:** Key v1 is intact, yet the current Java deployment supports only envelope format v3.

**Question:** Why does restoring an old backup still fail?

**Solution approach:** Missing decoder/upcaster/format compatibility. Recovery requires both the keys and support for historical encryption formats.

## 137. Exercise W — Tenant Authorization and KMS

**Scenario:** A KMS role permits decrypting Tenant A's key; the API takes `tenantId` from a query parameter.

**Question:** Does the key permission block all unauthorized access?

**Solution approach:** No. You still need authenticated tenant context, authorization checks, scoped lookups, and AAD; never trust client-supplied `tenantId`.

## 138. Exercise X — Key Rotation and CDC

**Scenario:** Re-encrypting millions of profiles emits CDC events even though business fields did not change.

**Question:** What problems can this trigger?

**Solution approach:** Search/indexer/cache invalidation overload, replication lag, and high costs. Distinguish crypto revisions from business events, throttle migrations, and monitor the entire pipeline.

## 139. Exercise Y — Key Disabled Due to Compromise

**Scenario:** Security disables a key over a suspected leak; on-call wants to re-enable immediately to restore the API.

**Question:** Who decides?

**Solution approach:** The security incident owner and runbook approvers must assess compromise, containment, and recovery—never override policy just to silence alerts.

## 140. Exercise Z — Canary Restore Succeeds

**Scenario:** One canary record decrypts cleanly, while thousands of other records use a different key version.

**Question:** Is the entire backup confirmed recoverable?

**Solution approach:** No. Verify coverage across all key versions and key classes, database consistency, and application validation.

## 141. Exercise AA — Lost Events and Key Rotation

**Scenario:** A rotation worker finishes 99.9% of records, its checkpoint skips a failed batch, and the team deletes the old KEK.

**Question:** What is the consequence?

**Solution approach:** Straggler records and archives still bound to the old KEK permanently lose decryptability. Enforce accurate checkpoints, reconciliation, coverage inventories, and retirement gates.

## 142. Exercise AB — Cryptographic Erasure

**Scenario:** A customer's DEK is deleted, yet plaintext was previously exported to Search and Redis.

**Question:** Is the data completely erased?

**Solution approach:** No. Plaintext copies, caches, backups, and legal rules must still be handled per policy; deleting a key never erases pre-existing plaintext copies.

## 143. Exercise AC — Backup Encryption Key in the Same Trust Boundary

**Scenario:** Source and DR backups share one KMS key that can be deleted by the same compromised administrator role.

**Question:** Is recovery truly independent?

**Solution approach:** No. Separate trust boundaries, permissions, deletion safeguards, and test decryption under a dedicated DR role.

## 144. Exercise AD — Encrypt Everything Yet Index Every Field

**Scenario:** A team wants random AES-GCM encryption on all fields while preserving range, sort, and search queries just like plaintext.

**Question:** Is this feasible by default?

**Solution approach:** No. Design around access patterns, supported queryable encryption, or blind indices while explicitly accepting their leakage, cost, and constraints.

## 145. Data-at-Rest Encryption Design Checklist

**Threat Model and Scope**

1. Are target adversaries and capabilities clearly defined?
2. Are data classes, PII, and legal retention inventoried?
3. Are at-rest, in-transit, and in-use protections distinguished?
4. Are database files, WAL/oplogs, indices, and temp files protected?
5. Are snapshots, exports, caches, Search, CDC, and logs in scope?
6. Is encryption kept distinct from password hashing and tokenization?
7. Is field encryption truly needed to reduce DB-level plaintext exposure?
8. Are query, search, and index limitations accepted?

**Cryptography**

9. Are AEAD algorithms and libraries formally approved?
10. Is AES-GCM nonce uniqueness soundly designed?
11. Are ECB, unauthenticated CBC, and custom ciphers avoided?
12. Does AAD use canonical encoding and schema/format versions?
13. Does AAD bind tenant, entity, and field per policy?
14. Does AEAD tag verification fail closed?
15. Are envelope format, algorithm, and key version metadata persisted?
16. Is `businessVersion` separated from `encryptionRevision`?
17. Are plaintext master keys kept out of configs, CI, and logs?
18. Are data keys generated from trusted cryptographic entropy?

**KMS, HSM, and Access Control**

19. Is DEK/KEK separation clear?
20. Are key scopes aligned with tenant, data class, and environment?
21. Do encrypt/decrypt permissions follow least privilege?
22. Are IAM/grants and KMS encryption contexts constrained?
23. Are key usage audits and disable/delete/deny alerts active?
24. Are mutable aliases distinguished from immutable key references?
25. Are KMS region, account, and endpoint availability checked?
26. Are key-cache and memory-exposure policies defined?
27. Are break-glass approvals, audits, and expiries defined?
28. Is separation of duties enforced for key deletion?

**Rotation and Migration**

29. Are KEK rewrapping and DEK re-encryption clearly distinguished?
30. Do new writes switch to new keys before retiring old keys?
31. Is backward decryption compatibility preserved as needed?
32. Do migrations use CAS to avoid overwriting concurrent updates?
33. Are checkpoints, resume, retry budgets, and reconciliation implemented?
34. Are index, CDC, and replication impacts measured for re-encryption?
35. Is payload/metadata integrity verified across versions?
36. Are records and backups still needing old keys tracked?
37. Do retirement gates require passing restore drills and retention checks?

**Backups and Recovery**

38. Do backup manifests record key references, crypto formats, and provenance?
39. Are backup checksums, authentication, and DB consistency checked separately?
40. Are keys mapped to both active records and historical backups?
41. Have DR region/account key access, permissions, and networking been tested?
42. Are plans ready for disabled, pending-deletion, missing, or compromised keys?
43. Is key approval latency included in RTO?
44. Do decrypt canaries cover all key classes and versions?
45. Are isolated full restore drills executed under least-privileged DR identities?
46. Is copying plaintext into test environments restricted?
47. Do offline/independent copies of recovery runbooks exist?
48. Do backups have immutable protections and separate failure domains?
49. Are legal holds and cryptographic erasure handled per policy?
50. Are keys never deleted solely because `lastUsed` is old?

**Java and Operations**

51. Do Java drivers/libraries support historical envelope formats during restores?
52. Are timeouts, KMS throttling/backoff, and circuit breakers implemented?
53. On encrypt/decrypt failure, does the API avoid silently saving plaintext or null?
54. Are failures classified clearly: access denied, missing key, AEAD bad tag, unsupported format?
55. Are plaintext DEKs, PII, and raw KMS responses kept out of logs?
56. Is telemetry tracking KMS usage, decrypt failures, and old-key activity?
57. Do performance benchmarks measure KMS RTT, CPU, and size overhead?
58. Does key rotation cover security incident compromises?
59. Are per-tenant/field key permissions paired with independent app authorization?
60. Is restore readiness measured by **real data readability**, not merely backup file existence?

## 146. Sample Encryption and Key Recovery Contract

~~~yaml
service: TenantProfileJavaApi
dataClassification:
  - customerPII
sourceOfTruth:
  engine: MongoDB
  collections:
    - profiles
    - encryptionKeyVault
encryption:
  atRest:
    storage: enabledAccordingToDeployment
    backups: encryptedAndVersioned
  sensitiveFields:
    - phone
    - address
  clientEnvelope:
    algorithm: AES-256-GCM
    nonceBytes: 12
    tagBits: 128
    aadFormatVersion: 1
    aadFields:
      - trustedTenantId
      - entityType
      - entityId
      - fieldName
    formatVersion: 2
  keyHierarchy:
    dekScope: perDocumentOrDefinedDataSegment
    wrappingService: KMS
    kekScope: environmentAndDataClass
    immutableKeyReference: required
    wrappedDekPersisted: true
  plaintextKeyLogging: prohibited
keyManagement:
  leastPrivilege: required
  decryptAccess: approvedReadersOnly
  securityApprovalForDeletion: required
  keyStateAlerts:
    - disabled
    - deletionScheduled
    - policyModified
  rotation:
    newWritesFirst: true
    rewrapOrReencryptAsAppropriate: true
    migrationCasGuard: true
    verifyOldDependenciesBeforeRetire: true
backups:
  copyLocations: tracked
  manifest:
    - dataSnapshotPoint
    - wrappingKeyIdentity
    - wrappingKeyRegionAccount
    - cryptoFormatVersion
    - checksums
  retention: policyDriven
  immutableProtection: accordingToRisk
recovery:
  drIdentity: preauthorizedWithApprovals
  isolatedEnvironment: required
  canaryPerKeyVersion: required
  fullRestoreDrill: scheduled
  keyStateScenarios:
    - accessDenied
    - disabled
    - pendingDeletion
    - regionUnavailable
    - compromised
    - irrecoverablyLost
  failClosedForSensitiveData: true
  rpoAndRtoIncludeKeyAvailability: true
observability:
  - decryptSuccessRate
  - kmsAccessDenied
  - kmsTimeoutRate
  - aeadAuthenticationFailures
  - oldKeyUsage
  - keyDependencyCoverage
  - restoreDrillDuration
  - recoverableBackupFraction
tests:
  - ciphertextTamperingRejected
  - wrongTenantAadRejected
  - oldFormatDecryptAfterUpgrade
  - keyPermissionRevoked
  - crossRegionRestore
  - kmsOutageFailsClosed
  - concurrentReencryptionCas
  - archiveBackupDecryptsWithOldKey
  - keyDeletionBlockedByDependencies
~~~

This is an **architectural description YAML**, not a direct configuration for MongoDB, AWS KMS, Spring Boot, or a Java library. Field names, rights, key references, quotas, and rotation behaviors must be mapped accurately to your deployed provider and driver versions.

## 147. Sample Runbook: Decryption Key Unusable

~~~text
TRIGGER
  Authorized service fails to decrypt encrypted records.

TRIAGE
  1. Identify affected data class/tenant/key reference.
  2. Verify the ciphertext and envelope metadata were not changed.
  3. Classify failure:
       - IAM/access denied
       - key disabled
       - key pending deletion
       - key missing/deleted
       - KMS outage/throttling
       - AEAD authentication failed
       - unsupported format
  4. Preserve evidence, stop destructive fallbacks.
  5. Notify key owner/security/DR operator.

CONTAIN
  6. Stop automatic plaintext fallback or overwrite-on-failure.
  7. Rate-limit retries; keep idempotency and durable requests.
  8. If compromise suspected, use security incident runbook.

RECOVER
  9. Use approved IAM/key state procedure where reversible.
 10. Verify immutable key identity and correct KMS region.
 11. Restore required grants/policies with approval.
 12. If region unavailable, follow already-tested DR key path.
 13. If key irreversibly gone, enumerate alternate recoverable sources.
 14. Do not fabricate a replacement key for old ciphertext.

VALIDATE
 15. Decrypt authorized canary per affected key version.
 16. Verify full affected dataset/backup coverage.
 17. Run application/business consistency assertions.
 18. Confirm source, cache, Search and backup are aligned.
 19. Measure actual recovery time and data loss against RTO/RPO.

CLOSE
 20. Record root cause, permissions, key states and evidence.
 21. Update dependency inventory and key retirement gates.
 22. Schedule follow-up restore drill and prevention controls.
~~~

Enable, delete, and permission modifications must follow approved procedures. A pure authorization error is never a reason to blindly re-encrypt an entire database.

## 148. Conclusion

**Data-at-rest encryption** is a vital defensive layer in Database NoSQL systems, yet its value depends on **key architecture and safe operational discipline**.

Key takeaways:

- Volume/TDE protects data at storage boundaries; it does not stop authorized database queries.
- Client-side field encryption limits plaintext exposure at the database layer while adding complexity to queries/indices, schemas, and key access.
- AES-GCM demands unique nonces, authentication tags, and proper AAD; **never invent custom cryptographic schemes**.
- Envelope encryption separates **DEKs** from **KEKs**, easing key scoping, rotation, and wrapped-key storage.
- **KMS/HSM, IAM, key state, and region** become direct data dependencies, not mere infrastructure details.
- Rotation, rewrapping, and re-encryption differ; legacy ciphertexts and backups may still need older key material.
- An intact backup **is not recoverable** without usable keys, grants, metadata, and compatible decoders.
- Lost keys, disabled keys, keys pending deletion, and compromised keys demand **distinct runbooks**.
- Recovery readiness must be proven through **isolated restore drills, decrypt canaries, coverage checks, and real RPO/RTO measurements**.
- Never delete keys with remaining dependencies, and never fall back to plaintext when KMS fails.

> **A backup is truly safe only when it is intact, remains authorized for decryption, and has been tested through the exact recovery procedure planned for an incident.**

Strong NoSQL security design does not stop at "is the data encrypted?"—it answers precisely **who may decrypt, which key protects which copy, what happens if a key is exposed or unavailable, and how to recover within committed timelines without tearing down essential security controls**.
