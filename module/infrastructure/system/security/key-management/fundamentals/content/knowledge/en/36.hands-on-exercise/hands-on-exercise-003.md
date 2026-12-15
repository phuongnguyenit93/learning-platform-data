# Storing Ciphertext with Key Version

In this hands-on exercise, you will build a document encryption flow that stores **ciphertext along with the identifier and version of the key that protected the DEK**. The application must know the exact version to use to unlock the data during decryption, even after the system has transitioned to a new version.

The lab simulates a Java service storing multi-tenant records. Each object has its own DEK to encrypt the payload with AES-256-GCM; the DEK is wrapped with a KEK. Metadata stored alongside the ciphertext includes `kekId`, `kekVersion`, `wrappedDek`, nonce, AAD version, and object identity. Upon KEK rotation, new records use the new version, while old data can still be decrypted using the old version. The lab also performs a rewrap to move the wrapped DEK to the new version without re-encrypting the payload.

This is a hands-on exercise in the **Hands-on Exercises** chapter of **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**. The exercise connects key versioning, envelope encryption, AES-GCM, key inventory, KMS/HSM, access control, rotation, persistence, and testing. The local key ring portion is solely for learning the flow; production must replace it with a KMS/HSM adapter and never store plaintext KEKs in the application.

## 1. Expected Outcomes

After completing this exercise, you will be able to:

- Explain why ciphertext must be accompanied by metadata indicating key identity and key version.
- Distinguish the key version used to wrap the DEK from the version of the payload/ciphertext.
- Encrypt data using a random DEK and AES-GCM.
- Wrap the DEK with a KEK and store `kekId`/`kekVersion` alongside the wrapped DEK.
- Decrypt old data using the exact key version that created the wrapped DEK.
- Switch the current write version to a new KEK while retaining the ability to read old data.
- Rewrap a DEK with a new KEK version without changing the ciphertext payload.
- Detect wrong tenant, wrong object context, wrong key version, and modified ciphertext.
- Update metadata safely using transactions or compare-and-swap.

<text weight="semibold">Completion criteria:</text> create a record encrypted at version 1, switch to version 2, create a new record at version 2, decrypt the old record using version 1, rewrap the old record to version 2, and prove that the ciphertext payload remains unchanged.

## 2. Lab Context and Scope

Suppose the `DocumentVault` service stores documents for tenant `tenant-42`. Each document has an `objectId` and `objectVersion`. The database stores envelope metadata; object storage may store the ciphertext. On upload, the service creates a DEK, encrypts the payload, wraps the DEK with the current KEK version, and stores both together with metadata. On download, the service fetches the exact key version from the record to unwrap the DEK and then verifies the AES-GCM tag.

The lab makes the following assumptions:

| Component | Lab choice |
|---|---|
| Runtime | Java 17 or higher |
| Data encryption key | AES-256 DEK, freshly generated per object version |
| Payload cipher | AES/GCM/NoPadding |
| GCM nonce | 12 bytes, randomly generated |
| GCM tag | 128 bits |
| Key wrapping | JCA `AESWrap` to simulate wrap/unwrap operations |
| KEK | In-memory key ring containing version 1 and version 2 |
| Storage | Illustrative record and SQL schema |
| KMS/HSM | Simulated by `KeyRing`; does not connect to a real service |

Do not use the lab's in-memory key ring as a production key store. In a real environment, KEKs must be managed by a KMS/HSM; the application stores the provider key reference/version and wrapped DEK, and does not store raw KEKs in the database, configuration files, or source code.

## 3. Understanding the Stored Key Version Properly

An envelope record contains several different types of versions. Clear naming is necessary to avoid confusion:

| Attribute | Meaning | Changes when only rewrapping the DEK? |
|---|---|---|
| `kekId` | Logical identity of the KEK | No |
| `kekVersion` | KEK version used to wrap `wrappedDek` | Yes |
| `wrappedDek` | DEK wrapped with the corresponding KEK version | Yes |
| `objectVersion` | Content version of the document | No |
| `aadVersion` | Version of the AAD construction rules | No |
| `ciphertext` | Payload encrypted with the DEK | No |
| `nonce` | Nonce used for that payload encryption | No |

In the lab, `kekVersion` is stored alongside `wrappedDek` because it indicates which KEK to select for unwrapping. The ciphertext payload is encrypted with the DEK, not directly with the KEK. When changing only the KEK protecting the DEK, we rewrap the DEK and update `kekVersion`; the ciphertext, nonce, and object version stay the same.

Do not include `kekVersion` in the payload's AAD in this design. If the AAD depended on the KEK version, every rewrap would change the AAD and force decrypting/re-encrypting the payload. Here, AAD binds the tenant, object, object version, and purpose; key wrapping metadata is managed separately.

## 4. Data Flow Architecture

```mermaid
flowchart TD
    A[Plaintext document] --> B[Generate random DEK]
    B --> C[AES-256-GCM encrypt]
    D[Current KEK version] --> E[AESWrap DEK]
    B --> E
    C --> F[Ciphertext + nonce + tag]
    E --> G[Wrapped DEK]
    F --> H[Envelope record]
    G --> H
    I[kekId + kekVersion + AAD metadata] --> H
    H --> J[Database / object storage]
```

When reading, the service reads `kekId` and `kekVersion` from verified metadata, looks up the right key in the key ring, unwraps the DEK, and calls AES-GCM with AAD reconstructed from the tenant/object identity. Do not pick the current version to decrypt old data; the current version only governs new write operations.

## 5. Environment Setup

Check the JDK:

```bash
java -version
javac -version
```

Java 17 or higher is required. Create a lab directory and the file `VersionedCiphertextLab.java`. No external libraries are needed since the example uses Java Cryptography Architecture (JCA).

In an environment with a custom policy provider, confirm that the provider supports `AES/GCM/NoPadding` and `AESWrap`. If the provider does not support `AESWrap`, replace the wrapping section with the corresponding KMS/HSM API; do not replace it yourself with byte concatenation or XOR.

## 6. Designing the Envelope Record

The record must store enough data to verify and decrypt independently of the current key version:

| Field | Purpose |
|---|---|
| `tenantId` | Tenant that owns the data |
| `objectId` | Document identifier |
| `objectVersion` | Content version |
| `kekId` | Logical key identity |
| `kekVersion` | Version that wrapped the DEK |
| `aadVersion` | Version of the AAD construction rules |
| `nonce` | 12-byte GCM nonce |
| `wrappedDek` | Wrapped DEK |
| `ciphertextAndTag` | Ciphertext concatenated with GCM tag |
| `encryptedAt` | Timestamp when the payload was encrypted |
| `wrappedAt` | Timestamp of the latest DEK wrap/rewrap |
| `rowVersion` | Metadata version used for optimistic concurrency |

The record does not store plaintext DEKs or raw KEKs. Byte arrays must be copied on creation and on return so that callers cannot mutate the contents inside the record via another reference.

## 7. Complete Java Implementation

Save the following code to `VersionedCiphertextLab.java`. This is a locally runnable demo implementation; `KeyRing` represents the KMS/HSM adapter in this lesson.

```java
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;
import java.util.NavigableMap;
import java.util.Objects;
import java.util.TreeMap;

public final class VersionedCiphertextLab {
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final int AAD_VERSION = 1;
    private static final String PURPOSE = "document-encryption";
    private static final SecureRandom RANDOM = new SecureRandom();

    private VersionedCiphertextLab() {}

    record EnvelopeRecord(
            String tenantId,
            String objectId,
            long objectVersion,
            String kekId,
            int kekVersion,
            int aadVersion,
            byte[] nonce,
            byte[] wrappedDek,
            byte[] ciphertextAndTag,
            Instant encryptedAt,
            Instant wrappedAt,
            long rowVersion) {

        EnvelopeRecord {
            Objects.requireNonNull(tenantId, "tenantId");
            Objects.requireNonNull(objectId, "objectId");
            Objects.requireNonNull(kekId, "kekId");
            Objects.requireNonNull(nonce, "nonce");
            Objects.requireNonNull(wrappedDek, "wrappedDek");
            Objects.requireNonNull(ciphertextAndTag, "ciphertextAndTag");
            Objects.requireNonNull(encryptedAt, "encryptedAt");
            Objects.requireNonNull(wrappedAt, "wrappedAt");
            if (objectVersion < 1 || kekVersion < 1 || aadVersion < 1 || rowVersion < 0) {
                throw new IllegalArgumentException("Invalid version metadata");
            }
            if (nonce.length != NONCE_BYTES || ciphertextAndTag.length < 16) {
                throw new IllegalArgumentException("Invalid GCM envelope lengths");
            }
            nonce = nonce.clone();
            wrappedDek = wrappedDek.clone();
            ciphertextAndTag = ciphertextAndTag.clone();
        }

        public byte[] nonce() {
            return nonce.clone();
        }

        public byte[] wrappedDek() {
            return wrappedDek.clone();
        }

        public byte[] ciphertextAndTag() {
            return ciphertextAndTag.clone();
        }
    }

    static final class KeyRing {
        private final Map<String, NavigableMap<Integer, SecretKey>> versions = new HashMap<>();
        private final Map<String, Integer> currentWriteVersion = new HashMap<>();

        void addVersion(String keyId, int version, SecretKey key, boolean makeCurrent) {
            Objects.requireNonNull(keyId, "keyId");
            Objects.requireNonNull(key, "key");
            if (keyId.isBlank() || version < 1) {
                throw new IllegalArgumentException("Invalid key identity/version");
            }
            NavigableMap<Integer, SecretKey> keyVersions =
                    versions.computeIfAbsent(keyId, ignored -> new TreeMap<>());
            if (keyVersions.putIfAbsent(version, key) != null) {
                throw new IllegalStateException("Key version already exists: " + version);
            }
            if (makeCurrent) {
                currentWriteVersion.put(keyId, version);
            }
        }

        SecretKey get(String keyId, int version) throws GeneralSecurityException {
            NavigableMap<Integer, SecretKey> keyVersions = versions.get(keyId);
            SecretKey key = keyVersions == null ? null : keyVersions.get(version);
            if (key == null) {
                throw new GeneralSecurityException(
                        "Unknown key version: " + keyId + "/" + version);
            }
            return key;
        }

        int currentVersion(String keyId) throws GeneralSecurityException {
            Integer version = currentWriteVersion.get(keyId);
            if (version == null) {
                throw new GeneralSecurityException("No current write version for " + keyId);
            }
            return version;
        }
    }

    static SecretKey newAesKey() throws GeneralSecurityException {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256);
        return generator.generateKey();
    }

    static byte[] aad(String tenantId, String objectId, long objectVersion, int aadVersion)
            throws Exception {
        if (aadVersion != AAD_VERSION) {
            throw new GeneralSecurityException("Unsupported AAD version: " + aadVersion);
        }
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(bytes)) {
            out.writeInt(aadVersion);
            writeUtf8(out, tenantId);
            writeUtf8(out, objectId);
            out.writeLong(objectVersion);
            writeUtf8(out, PURPOSE);
        }
        return bytes.toByteArray();
    }

    private static void writeUtf8(DataOutputStream out, String value) throws Exception {
        byte[] encoded = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(encoded.length);
        out.write(encoded);
    }

    static byte[] wrapDek(SecretKey kek, SecretKey dek) throws GeneralSecurityException {
        Cipher wrapper = Cipher.getInstance("AESWrap");
        wrapper.init(Cipher.WRAP_MODE, kek);
        return wrapper.wrap(dek);
    }

    static SecretKey unwrapDek(SecretKey kek, byte[] wrappedDek)
            throws GeneralSecurityException {
        Cipher unwrapper = Cipher.getInstance("AESWrap");
        unwrapper.init(Cipher.UNWRAP_MODE, kek);
        java.security.Key key = unwrapper.unwrap(
                wrappedDek, "AES", Cipher.SECRET_KEY);
        if (!(key instanceof SecretKey secretKey)) {
            throw new GeneralSecurityException("Unwrapped value is not a secret key");
        }
        return secretKey;
    }

    static EnvelopeRecord encrypt(
            KeyRing keyRing,
            String kekId,
            String tenantId,
            String objectId,
            long objectVersion,
            byte[] plaintext) throws Exception {

        int kekVersion = keyRing.currentVersion(kekId);
        SecretKey kek = keyRing.get(kekId, kekVersion);
        SecretKey dek = newAesKey();
        byte[] nonce = new byte[NONCE_BYTES];
        RANDOM.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, dek, new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad(tenantId, objectId, objectVersion, AAD_VERSION));
        byte[] ciphertextAndTag = cipher.doFinal(plaintext);
        byte[] wrappedDek = wrapDek(kek, dek);
        Instant now = Instant.now();

        return new EnvelopeRecord(
                tenantId, objectId, objectVersion, kekId, kekVersion, AAD_VERSION,
                nonce, wrappedDek, ciphertextAndTag, now, now, 0);
    }

    static byte[] decrypt(
            KeyRing keyRing,
            EnvelopeRecord record,
            String authenticatedTenantId) throws Exception {

        if (!record.tenantId().equals(authenticatedTenantId)) {
            throw new SecurityException("Tenant authorization failed");
        }

        // Resolve the exact version stored with this wrapped DEK.
        SecretKey kek = keyRing.get(record.kekId(), record.kekVersion());
        SecretKey dek = unwrapDek(kek, record.wrappedDek());
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, dek,
                new GCMParameterSpec(TAG_BITS, record.nonce()));
        cipher.updateAAD(aad(record.tenantId(), record.objectId(),
                record.objectVersion(), record.aadVersion()));
        // doFinal verifies the authentication tag before returning plaintext.
        return cipher.doFinal(record.ciphertextAndTag());
    }

    static EnvelopeRecord rewrap(
            KeyRing keyRing, EnvelopeRecord oldRecord) throws GeneralSecurityException {

        int newVersion = keyRing.currentVersion(oldRecord.kekId());
        if (newVersion == oldRecord.kekVersion()) {
            return oldRecord;
        }

        SecretKey oldKek = keyRing.get(oldRecord.kekId(), oldRecord.kekVersion());
        SecretKey dek = unwrapDek(oldKek, oldRecord.wrappedDek());
        SecretKey newKek = keyRing.get(oldRecord.kekId(), newVersion);
        byte[] newWrappedDek = wrapDek(newKek, dek);

        // Ciphertext and nonce are intentionally preserved during KEK-only rewrap.
        return new EnvelopeRecord(
                oldRecord.tenantId(), oldRecord.objectId(), oldRecord.objectVersion(),
                oldRecord.kekId(), newVersion, oldRecord.aadVersion(),
                oldRecord.nonce(), newWrappedDek, oldRecord.ciphertextAndTag(),
                oldRecord.encryptedAt(), Instant.now(), oldRecord.rowVersion() + 1);
    }

    static EnvelopeRecord withCiphertext(EnvelopeRecord record, byte[] changedCiphertext) {
        return new EnvelopeRecord(
                record.tenantId(), record.objectId(), record.objectVersion(),
                record.kekId(), record.kekVersion(), record.aadVersion(),
                record.nonce(), record.wrappedDek(), changedCiphertext,
                record.encryptedAt(), record.wrappedAt(), record.rowVersion());
    }

    static EnvelopeRecord withKekVersion(EnvelopeRecord record, int changedVersion) {
        return new EnvelopeRecord(
                record.tenantId(), record.objectId(), record.objectVersion(),
                record.kekId(), changedVersion, record.aadVersion(),
                record.nonce(), record.wrappedDek(), record.ciphertextAndTag(),
                record.encryptedAt(), record.wrappedAt(), record.rowVersion());
    }

    static EnvelopeRecord withObjectId(EnvelopeRecord record, String changedObjectId) {
        return new EnvelopeRecord(
                record.tenantId(), changedObjectId, record.objectVersion(),
                record.kekId(), record.kekVersion(), record.aadVersion(),
                record.nonce(), record.wrappedDek(), record.ciphertextAndTag(),
                record.encryptedAt(), record.wrappedAt(), record.rowVersion());
    }

    public static void main(String[] args) throws Exception {
        String kekId = "tenant-42-document-kek";
        String tenantId = "tenant-42";
        String objectId = "contract-1007";
        byte[] plaintext = "Hợp đồng bảo mật của tenant 42".getBytes(StandardCharsets.UTF_8);

        KeyRing keyRing = new KeyRing();
        keyRing.addVersion(kekId, 1, newAesKey(), true);

        EnvelopeRecord version1Record = encrypt(
                keyRing, kekId, tenantId, objectId, 1, plaintext);
        byte[] firstRead = decrypt(keyRing, version1Record, tenantId);
        if (!Arrays.equals(plaintext, firstRead)) {
            throw new AssertionError("Version 1 round-trip failed");
        }
        System.out.println("PASS: record stored with KEK version " + version1Record.kekVersion());

        // Rotation changes the current write version. Version 1 remains available for reads.
        keyRing.addVersion(kekId, 2, newAesKey(), true);
        EnvelopeRecord version2Record = encrypt(
                keyRing, kekId, tenantId, "contract-1008", 1, plaintext);
        if (version2Record.kekVersion() != 2) {
            throw new AssertionError("New writes did not use version 2");
        }
        if (!Arrays.equals(plaintext, decrypt(keyRing, version1Record, tenantId))) {
            throw new AssertionError("Old record failed after rotation");
        }
        System.out.println("PASS: new writes use version 2; old version 1 record remains readable");

        EnvelopeRecord rewrapped = rewrap(keyRing, version1Record);
        if (rewrapped.kekVersion() != 2
                || !Arrays.equals(version1Record.ciphertextAndTag(), rewrapped.ciphertextAndTag())
                || !Arrays.equals(version1Record.nonce(), rewrapped.nonce())
                || !Arrays.equals(plaintext, decrypt(keyRing, rewrapped, tenantId))) {
            throw new AssertionError("KEK rewrap verification failed");
        }
        System.out.println("PASS: old DEK rewrapped to version 2; payload ciphertext unchanged");

        try {
            decrypt(keyRing, version1Record, "tenant-evil");
            throw new AssertionError("Wrong tenant was accepted");
        } catch (SecurityException expected) {
            System.out.println("PASS: wrong tenant rejected");
        }

        try {
            decrypt(keyRing, withKekVersion(version2Record, 99), tenantId);
            throw new AssertionError("Unknown key version was accepted");
        } catch (GeneralSecurityException expected) {
            System.out.println("PASS: unknown key version rejected");
        }

        try {
            decrypt(keyRing, withObjectId(version2Record, "another-object"), tenantId);
            throw new AssertionError("Changed object identity was accepted");
        } catch (GeneralSecurityException expected) {
            System.out.println("PASS: changed object identity rejected by AAD");
        }

        byte[] tampered = version2Record.ciphertextAndTag();
        tampered[0] ^= 0x01;
        try {
            decrypt(keyRing, withCiphertext(version2Record, tampered), tenantId);
            throw new AssertionError("Tampered ciphertext was accepted");
        } catch (GeneralSecurityException expected) {
            System.out.println("PASS: tampered ciphertext rejected");
        }

        System.out.println("All lab checks passed.");
    }
}
```

### 7.1. Reading Key Parts

- `EnvelopeRecord.kekVersion` identifies the exact version that wrapped the DEK.
- `KeyRing.currentVersion` is used only when creating a new record or rewrapping.
- `decrypt` looks up using `record.kekVersion`, not the current write version.
- `aad` binds tenant, object, object version, and purpose with length-prefixed encoding.
- `rewrap` uses the old KEK to unwrap the DEK and then wraps the same DEK with the new KEK.
- `rewrap` preserves the ciphertext and nonce; only `wrappedDek`, `kekVersion`, `wrappedAt`, and the metadata revision change.
- `decrypt` checks the caller's tenant before invoking the unwrap operation.

The code keeps the DEK as a `SecretKey` for direct JCA use. The application cannot guarantee wiping all copies of key bytes managed by the JVM, JIT, or provider. Production should use a KMS/HSM to limit key material appearing in the process and follow the zeroization capabilities supported by the library/provider; do not claim that overwriting a byte array deletes every copy in the runtime.

## 8. Compiling and Running

From the directory containing the file:

```bash
javac VersionedCiphertextLab.java
java VersionedCiphertextLab
```

Expected output:

```text
PASS: record stored with KEK version 1
PASS: new writes use version 2; old version 1 record remains readable
PASS: old DEK rewrapped to version 2; payload ciphertext unchanged
PASS: wrong tenant rejected
PASS: unknown key version rejected
PASS: changed object identity rejected by AAD
PASS: tampered ciphertext rejected
All lab checks passed.
```

Nonces and keys are randomly generated, so byte values are not fixed. The `PASS` lines are what to verify; do not compare ciphertexts across two runs.

## 9. Storing Metadata in the Database

In production, ciphertext can reside in object storage while envelope metadata resides in a database. Example logical schema:

```sql
CREATE TABLE encrypted_document (
    tenant_id          VARCHAR(80)   NOT NULL,
    object_id          VARCHAR(160)  NOT NULL,
    object_version     BIGINT        NOT NULL,
    kek_id             VARCHAR(500)  NOT NULL,
    kek_version        INTEGER       NOT NULL,
    aad_version        SMALLINT      NOT NULL,
    cipher_suite       VARCHAR(40)   NOT NULL,
    nonce              VARBINARY(12) NOT NULL,
    wrapped_dek        BLOB          NOT NULL,
    ciphertext_ref     VARCHAR(1000) NOT NULL,
    encrypted_at       TIMESTAMP     NOT NULL,
    wrapped_at         TIMESTAMP     NOT NULL,
    row_version        BIGINT        NOT NULL,
    PRIMARY KEY (tenant_id, object_id, object_version)
);
```

`BLOB`, `VARBINARY` types, and syntax depend on the database. If ciphertext is stored in the same table, replace `ciphertext_ref` with an appropriate binary column. Do not store raw KEKs or plaintext DEKs. The record must store sufficient `kekId` and `kekVersion` to identify the key wrapping used.

### 9.1. Writing Ciphertext and Metadata Consistently

When object storage and the database do not share a transaction, use upload states:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> CIPHERTEXT_STORED
    CIPHERTEXT_STORED --> METADATA_COMMITTED
    METADATA_COMMITTED --> ACTIVE
    PENDING --> FAILED
    CIPHERTEXT_STORED --> FAILED
    FAILED --> RECONCILIATION
    RECONCILIATION --> ACTIVE
    RECONCILIATION --> CLEANED
```

Mark an object `ACTIVE` only when both the ciphertext and corresponding metadata have been fully stored. Reconciliation handles incomplete uploads; do not leave ciphertext objects without wrapped DEKs or metadata pointing to non-existent objects.

## 10. Updating Versions with Compare-and-Swap

During rewrapping, a worker may run concurrently with another worker or a record update operation. Do not overwrite newer metadata with a rewrap result based on an old snapshot.

Example SQL for updating the wrapped DEK:

```sql
UPDATE encrypted_document
SET wrapped_dek = :new_wrapped_dek,
    kek_version = :new_kek_version,
    wrapped_at = :wrapped_at,
    row_version = row_version + 1
WHERE tenant_id = :tenant_id
  AND object_id = :object_id
  AND object_version = :object_version
  AND row_version = :expected_row_version
  AND kek_version = :expected_old_kek_version;
```

The application must verify that the updated row count equals 1. If it equals 0, the record has changed or no longer has the expected version; re-read the state, reconcile, and decide whether to re-run. Do not blindly retry unwrap/wrap operations or metadata writes.

In a rewrap update, the ciphertext, nonce, object version, and AAD version do not change. If an update changes the payload, that is a different re-encryption flow and must generate an appropriate DEK/nonce.

## 11. Testing KEK Rotation

Follow this sequence:

1. Create a key ring with KEK version 1 and set version 1 as the current write version.
2. Encrypt object `contract-1007`; confirm the record stores `kekVersion=1`.
3. Decrypt the record and compare the plaintext with the input.
4. Add KEK version 2 and switch the current write version to 2.
5. Encrypt a new object; confirm the new record stores `kekVersion=2`.
6. Decrypt the old version 1 record after the current write version has become 2.
7. Rewrap the old record to version 2.
8. Compare the ciphertext and nonce before/after rewrap; they must be identical.
9. Decrypt the rewrapped record and confirm the plaintext is unchanged.
10. Only after inventory proves no dependencies remain should retiring version 1 be considered.

```mermaid
sequenceDiagram
    participant App as Application
    participant Ring as Versioned key provider
    participant DB as Metadata store
    App->>Ring: current KEK version = 1
    App->>App: Generate DEK + AES-GCM encrypt
    App->>Ring: Wrap DEK with KEK v1
    App->>DB: Store ciphertext + wrapped DEK + kekVersion=1
    App->>Ring: Add KEK v2; set current write version=2
    App->>App: Encrypt new object with new DEK
    App->>Ring: Wrap new DEK with KEK v2
    App->>DB: Store new record with kekVersion=2
    App->>DB: Read old record (kekVersion=1)
    App->>Ring: Unwrap old DEK with KEK v1; wrap with KEK v2
    App->>DB: CAS update wrapped DEK + kekVersion=2
```

## 12. Extension Exercise: Changing KEK While Keeping Ciphertext

Perform a rewrap and record the fields that change:

| Field | Before rewrap | After rewrap |
|---|---|---|
| `kekId` | `tenant-42-document-kek` | Unchanged |
| `kekVersion` | `1` | `2` |
| `wrappedDek` | Wrapped with KEK v1 | Wrapped with KEK v2 |
| `ciphertext` | Current ciphertext | Unchanged |
| `nonce` | Current nonce | Unchanged |
| `objectVersion` | Current content version | Unchanged |
| `aadVersion` | Current AAD version | Unchanged |

Explain why rewrap does not need to call AES-GCM decrypt/encrypt on the payload. Clearly state the conditions for rewrap to be safe: the current DEK is still trustworthy, the old KEK can unwrap, the new KEK is permitted to wrap, context/metadata are verified, and all updates are committed consistently.

If the DEK is compromised, rewrapping does not remove the fact that an attacker already knows the DEK. In that case, a new DEK must be generated and the payload re-encrypted, followed by handling ciphertext/backup copies according to the incident plan.

## 13. Extension Exercise: Modified Version Metadata

Create the following negative tests:

| Change | Expected result | Reason |
|---|---|---|
| `kekVersion` points to a non-existent version | Reject | No key version available to unwrap |
| `kekVersion` points to another KEK | Reject | Wrapped DEK cannot be opened with the wrong key |
| `tenantId` changed to another tenant | Reject | Authorization/AAD mismatch |
| `objectId` changed | Reject | AAD binds object identity |
| `objectVersion` changed | Reject | AAD binds content version |
| One byte of ciphertext modified | Reject | Invalid GCM tag |
| One byte of tag modified | Reject | GCM authentication failure |
| Wrapped DEK truncated | Reject | AESWrap integrity/format validation failure |
| Nonce has wrong length | Reject before calling decrypt | Envelope validation failure |
| Unsupported `aadVersion` | Reject | Must not guess canonicalization |

Do not turn an unwrap error or tag error into empty plaintext or a success result. External APIs may return a generic error to avoid leaking details; internal audits need sufficient reason codes for investigation.

## 14. Extension Exercise: Distinguishing Rewrap from Re-encryption

| Situation | Correct action | Ciphertext payload |
|---|---|---|
| KEK reaches cryptoperiod, DEK still safe | Rewrap DEK to new KEK version | Unchanged |
| DEK is compromised | Generate new DEK and re-encrypt | Changes |
| AES-GCM profile is deprecated | Generate new DEK and re-encrypt under new profile | Changes |
| Only alias name changes while immutable key reference stays the same | Update registry/reference per policy; verify provider identity | Does not necessarily change |
| Old key version still used by backups | Retain unwrap/restore capability or migrate backups before retiring | Does not necessarily change |

Write a decision record for each case including rationale, key/object scope, dependencies, approvals, verification method, and retirement conditions for the old key.

## 15. Extending to a Real KMS/HSM

When replacing `KeyRing` with a KMS/HSM adapter, preserve the same data principle: each record stores an immutable key reference/version corresponding to the wrapped DEK. The adapter needs to provide equivalent operations:

| Lab method | Equivalent production operation |
|---|---|
| `addVersion` | Provision/import/enable key version per provider |
| `currentVersion` | Read verified key registry or alias policy |
| `wrapDek` | KMS GenerateDataKey/Encrypt or HSM wrap operation |
| `unwrapDek` | KMS Decrypt/Unwrap operation with exact key reference/context |
| `get(keyId, version)` | Resolve exact immutable provider key/version |
| `rewrap` | KMS ReEncrypt or approved unwrap-wrap workflow |

Not all providers represent key versions the same way. Some services use a logical key with internal material rotation; some require a new key object; some APIs return a wrapped DEK without exposing version as an independent field. The adapter must normalize internal metadata while preserving the exact provider reference.

In production:

- KEKs reside in KMS/HSM and are not exported unless permitted by policy.
- Workload identity only has permissions for the necessary operations on the exact KEK.
- Rotation workers have rewrap permissions within approved scope.
- Key administrators and approvers are separated for sensitive operations.
- Encryption context binds tenant, object, purpose, and environment.
- Audits record key reference/version, principal, operation, request ID, and result.
- Old key versions are retained until all ciphertexts, backups, archives, and replicas have no remaining dependencies.

## 16. Common Pitfalls

| Mistake | Consequence | How to avoid |
|---|---|---|
| Storing only an alias, without immutable version/reference | Pointing the alias to a new key renders old data unreadable | Store immutable key reference and version metadata |
| Always decrypting with the current key | Old records fail after rotation | Resolve by `kekId`/`kekVersion` in the record |
| Overwriting version before rewrap completes | Wrapped DEK no longer matches the selected key | Update wrapped DEK and version atomically |
| Deleting old key right after creating new key | Loss of ability to read historical data | Dependency inventory and retirement gate |
| Putting KEK in database/config | Increases risk of key material exposure | Use KMS/HSM or secure key provider |
| Binding KEK version into payload AAD | Rewrap forces payload re-encryption | AAD binds data identity; wrapping metadata is managed separately |
| Not checking tenant before calling KMS | Workload could be used as a cross-tenant decryption oracle | Server-side authorization and context binding |
| Reusing nonce with the same DEK | Violates GCM security requirements | Nonce allocation/uniqueness per DEK |
| Retrying updates without CAS | Worker overwrites another rotation result | Row version, idempotency, and reconciliation |
| Treating rewrap as remediation for DEK compromise | Attacker still possesses the old DEK | DEK compromise requires re-encryption |

## 17. Lab Completion Checklist

- [ ] Record contains `kekId` and `kekVersion` alongside `wrappedDek`.
- [ ] Record contains nonce, ciphertext/tag, tenant/object identity, and AAD version.
- [ ] A new DEK is generated per object version in the lab.
- [ ] AES-GCM uses a 12-byte nonce and 128-bit tag.
- [ ] AAD is built with stable, versioned encoding.
- [ ] Decryption looks up the exact KEK version stored in the record.
- [ ] Switching current write version from 1 to 2 does not break reading old records.
- [ ] New records after rotation store version 2.
- [ ] Rewrapping an old record updates the wrapped DEK and key version.
- [ ] Ciphertext and nonce do not change during a KEK-only rewrap.
- [ ] Wrong tenant and modified ciphertext are rejected.
- [ ] SQL update uses optimistic concurrency/CAS.
- [ ] A plan exists to retain old key versions for backups/archives with remaining dependencies.
- [ ] Differences between the lab key ring and production KMS/HSM are clearly documented.

## 18. Self-Check Questions

1. Why does ciphertext need to store key identity and key version?
2. Does `kekVersion` identify the key that encrypts the payload or the key that wraps the DEK?
3. Why should the current key version not always be used for decryption?
4. What changes when rotating a KEK while the DEK remains safe?
5. Why can rewrapping keep the ciphertext and nonce unchanged?
6. When a DEK is compromised, why is rewrapping alone not enough?
7. Why should AAD contain tenant/object/object version?
8. Why does AAD in the lab not contain `kekVersion`?
9. What happens if a record points to a non-existent key version?
10. Why must the wrapped DEK and key version be updated atomically?
11. Why do old key versions need to be kept for backups and archives?
12. What differences must be checked when moving from the lab `KeyRing` to a KMS/HSM?

## 19. Post-Lab Cleanup

Keys are created in memory and disappear when the JVM exits. Delete compiled `.class` files if you do not need to keep them:

```bash
rm -f VersionedCiphertextLab.class 'VersionedCiphertextLab$*.class'
```

On Windows PowerShell, you can use:

```powershell
Remove-Item -LiteralPath .\VersionedCiphertextLab.class -ErrorAction SilentlyContinue
Get-ChildItem -Filter 'VersionedCiphertextLab$*.class' | Remove-Item
```

No production keys, KMS/HSM accounts, or real data were created in this lab. If you extend this yourself to a sandbox provider, delete test keys according to the sandbox's lifecycle and retention policy after confirming no dependencies remain.

The outcome of this hands-on exercise is a self-describing envelope record that knows how to unlock the data: it holds the key identity/version, wrapped DEK, nonce, ciphertext, and verification metadata. Upon KEK rotation, new records use the current version; old records still resolve the exact historical version until rewrapped and verified. Storing ciphertext with the exact key version enables the system to maintain decryptability, auditing, and migration throughout the key lifecycle.
