# Key Rotation with Write-New Read-Old

This hands-on exercise guides you through implementing the **write-new read-old** strategy when rotating a data encryption key. After issuing a new key version, all new data is encrypted with the new version; the application still reads ciphertexts created with old versions using metadata stored alongside the data. Legacy data is migrated gradually, after which the old version is removed from decryptable status and finally destroyed when no dependencies remain.

This strategy avoids forcing rotation to re-encrypt all data at a single point in time. It also avoids downtime if readers already support multiple versions before writers switch to the new version. However, keeping old keys for reading creates a window where multiple key versions can decrypt data; that window must be bounded and audited.

This lesson falls within **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS**, in the **Hands-on Exercises** chapter. It connects symmetric cryptography, asymmetric cryptography, digital signatures, KMS/HSM, envelope encryption, access control, and auditing with the key lifecycle of generation, provisioning, storage, usage, backup, restore, rotation, revocation, and destruction.

## 1. Exercise Objectives

After this lab, you will be able to:

- Attach key ID and version to ciphertext metadata.
- Encrypt new data using the current active write key.
- Read old data using the exact key version recorded in metadata.
- Implement a reader that concurrently supports old and new versions.
- Switch the writer to a new version without breaking readability.
- Re-encrypt legacy data in batches and verify the results.
- Detect modified ciphertext or swapped metadata.
- Retire the old key only after verifying zero remaining dependencies.
- Distinguish DEK rotation from rewrapping during KEK rotation.

## 2. Scenario and Assumptions

An application stores order data encrypted with AES-GCM. Initially, the application uses logical key `orders-data-aes` version 1. The security team requires rotating the key per its cryptoperiod and creates version 2.

Initial state:

| Component | State |
|---|---|
| Active write key | `orders-data-aes`, version 1 |
| Readable keys | Version 1 |
| Existing ciphertext | Encrypted with version 1 |
| Metadata | No new version yet |

State after cutover:

| Component | State |
|---|---|
| Active write key | `orders-data-aes`, version 2 |
| Readable keys | Versions 1 and 2 |
| New ciphertext | Version 2 |
| Old ciphertext | Still read using version 1 until migrated |

The lab uses Java 17, AES-256-GCM, and an in-memory key ring for illustration. This is a learning model; production keys must be managed by a KMS/HSM or an approved key store. Do not use an in-JVM `Map` as a persistent key store for real systems.

## 3. Core Rule: Write-New, Read-Old

The reader must select the key according to each ciphertext's metadata. The writer always selects the active key version:

- **write:** use only the newly activated version.
- **read:** accept old versions still permitted for reading.
- **migrate:** read using the version recorded on the ciphertext, re-encrypt using the active write version.
- **retire:** remove the old key from decrypt capability after verifying no dependencies remain.

~~~mermaid
flowchart TD
    A["Ciphertext record"] --> B["Read keyId + keyVersion"]
    B --> C["Resolve exact key version"]
    C --> D["Decrypt and authenticate"]
    E["New write request"] --> F["Active write key v2"]
    F --> G["Encrypt new data"]
    G --> H["Store ciphertext + v2 metadata"]
    D --> I["Legacy plaintext"]
    I --> J["Re-encrypt with active v2"]
    J --> K["Conditionally write new record"]
    K --> L["Verify and update inventory"]
~~~

Do not try all keys sequentially until decryption succeeds. That obscures metadata errors, increases cost, introduces side channels, and can allow ciphertext to be processed with an unintended key. Key ID/version is part of the data format and must be authenticated.

## 4. Why Must Key ID and Version Be Stored?

Ciphertext does not by itself tell you which key encrypted it. If only the nonce and ciphertext are stored, the application may be unable to determine which key to use after multiple rotations.

An envelope should contain minimal metadata:

| Field | Purpose |
|---|---|
| `formatVersion` | Data format version |
| `keyId` | Logical identifier of the key |
| `keyVersion` | Key version that encrypted the data |
| `algorithm` | Algorithm/profile to use; must match the format's allowlist |
| `nonce` | AEAD operation nonce/IV |
| `ciphertext` | Ciphertext with authentication tag |
| `createdAt` | Creation timestamp for lifecycle/auditing |

In the lab, `keyId`, `keyVersion`, `formatVersion`, and `algorithm` are placed into Additional Authenticated Data (AAD). When metadata is modified, the authentication tag becomes invalid. `createdAt` is metadata for inventory/auditing; if tamper protection is needed, include that value in AAD or protect it with a separate integrity mechanism.

Do not place key bytes, passwords, PINs, or tokens into metadata. Metadata is not secret, but its integrity and linkage to the right record/tenant must be protected.

## 5. Setting Up the Java Project

Create a Java 17 or newer project. The lab requires no external libraries:

~~~text
key-rotation-lab/
  src/
    KeyRotationLab.java
~~~

Compile and run:

~~~bash
javac --release 17 -d out src/KeyRotationLab.java
java -cp out KeyRotationLab
~~~

If using an IDE, create class `KeyRotationLab` and paste the complete program from section 12. Do not put real keys or passwords into source code.

## 6. Creating Key Version 1

First, create an AES key and register it under its logical identifier and version:

~~~java
KeyRef v1 = new KeyRef("orders-data-aes", 1);
ring.add(v1, generateAesKey());
ring.activateForWrite(v1);
~~~

`KeyRef` is the pair `(keyId, version)`. Do not use a standalone alias as a permanent identifier if the alias can be repointed to another version. A version already used to encrypt data must preserve its identity in inventory.

## 7. Encrypting Data and Storing Metadata

The writer gets the active key from the key ring, generates a new nonce for AES-GCM, binds record ID and tenant ID into AAD, and saves the envelope:

~~~java
Envelope envelope = encrypt(
        ring,
        "order-1001",
        "tenant-a",
        "order total=125000"
                .getBytes(StandardCharsets.UTF_8));
~~~

In production, `recordId` and `tenantId` must come from an authenticated context, not arbitrary caller-supplied values. Use AAD to prevent moving ciphertext from one record or tenant to another.

## 8. Reader Selects the Right Key Version

The reader reads `keyId` and `keyVersion` from the envelope and resolves the exact corresponding key:

~~~java
byte[] plaintext = decrypt(
        ring,
        "order-1001",
        "tenant-a",
        envelope);
~~~

If the key version does not exist, the reader must return a clear error and fail closed. Do not try the active key as a fallback or bypass GCM verification. If the ciphertext is modified, `Cipher.doFinal` will detect an invalid tag and must not return plaintext to business logic.

## 9. Creating Version 2 and Switching the Writer

Create a new key, distribute it to readers, and only then activate it as the write key:

~~~java
KeyRef v2 = new KeyRef("orders-data-aes", 2);
ring.add(v2, generateAesKey());
ring.activateForWrite(v2);
~~~

From cutover onward, all `encrypt` calls will record `keyVersion=2`. Readers still retain version 1 to read legacy data. Changing the active write key does not automatically migrate stored ciphertexts.

In multi-instance deployments, do not switch the writer before all readers support the new version and have received key v2. If an older instance does not know version 2, it may fail to read new data created by other instances.

## 10. Migrating Legacy Data

Migration reads each record using the key version written in its envelope, re-encrypts with the active write key, and updates the record. Do not create intermediate plaintext files.

Workflow:

1. Fetch a bounded batch.
2. Read the record and current version.
3. Decrypt using the old key version specified by metadata.
4. Encrypt the plaintext using the active write key.
5. Write the new envelope using conditional update/CAS.
6. Verify the version and decryptability.
7. Record metrics/audits for succeeded, skipped, or failed items.
8. Continue to the next batch within load limits.

If the record has been concurrently updated by the application, migration must detect the conflict and re-read the latest record. Do not overwrite a newer record with stale plaintext just read.

## 11. Concurrency Control and Idempotency

Suppose a migration worker reads a version 1 record. While the worker is decrypting, a user request updates the record and the writer encrypts version 2. If the worker writes its old result without checking, the new data could be overwritten.

One way to handle this is optimistic concurrency:

~~~sql
UPDATE encrypted_records
SET key_version = :new_key_version,
    nonce = :new_nonce,
    ciphertext = :new_ciphertext,
    record_revision = record_revision + 1
WHERE record_id = :record_id
  AND record_revision = :revision_read;
~~~

If the updated row count is 0, the record changed; the worker discards the result it just computed, re-reads, and decides whether to re-migrate. Record migration state per record/version so the job can be safely re-run.

Migration must be idempotent: re-running must not corrupt already-migrated records and must not produce plaintext artifacts. Use checkpoints, batch IDs, and bounded retries.

## 12. Complete Java Program

The following program illustrates a two-version key ring, AES-GCM, AAD, write-new/read-old, migration, and tampering checks. Keys are held in memory for easy observation; the program creates no keystore files and makes no KMS calls.

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;
import javax.crypto.AEADBadTagException;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class KeyRotationLab {
    private static final int FORMAT_VERSION = 1;
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final String TRANSFORMATION = "AES/GCM/NoPadding";
    private static final SecureRandom RANDOM = new SecureRandom();

    record KeyRef(String keyId, int version) {
        KeyRef {
            Objects.requireNonNull(keyId);
            if (keyId.isBlank() || version < 1) {
                throw new IllegalArgumentException("Invalid key reference");
            }
        }
    }

    record Envelope(
            int formatVersion,
            String keyId,
            int keyVersion,
            String algorithm,
            byte[] nonce,
            byte[] ciphertext) {
        Envelope {
            Objects.requireNonNull(keyId);
            Objects.requireNonNull(algorithm);
            nonce = nonce.clone();
            ciphertext = ciphertext.clone();
        }

        @Override
        public byte[] nonce() {
            return nonce.clone();
        }

        @Override
        public byte[] ciphertext() {
            return ciphertext.clone();
        }
    }

    static final class KeyRing {
        private final Map<KeyRef, SecretKey> keys = new HashMap<>();
        private KeyRef activeWriteKey;

        synchronized void add(KeyRef ref, SecretKey key) {
            Objects.requireNonNull(ref);
            Objects.requireNonNull(key);
            if (keys.putIfAbsent(ref, key) != null) {
                throw new IllegalStateException("Key version already exists");
            }
        }

        synchronized void activateForWrite(KeyRef ref)
                throws GeneralSecurityException {
            if (!keys.containsKey(ref)) {
                throw new GeneralSecurityException("Write key is unavailable");
            }
            activeWriteKey = ref;
        }

        synchronized KeyRef activeWriteKey() throws GeneralSecurityException {
            if (activeWriteKey == null) {
                throw new GeneralSecurityException("No active write key");
            }
            return activeWriteKey;
        }

        synchronized SecretKey require(KeyRef ref)
                throws GeneralSecurityException {
            SecretKey key = keys.get(ref);
            if (key == null) {
                throw new GeneralSecurityException(
                        "Key version unavailable: " + ref.keyId()
                                + " v" + ref.version());
            }
            return key;
        }

        synchronized void retire(KeyRef ref)
                throws GeneralSecurityException {
            if (ref.equals(activeWriteKey)) {
                throw new GeneralSecurityException(
                        "Cannot retire the active write key");
            }
            if (keys.remove(ref) == null) {
                throw new GeneralSecurityException("Key version not found");
            }
        }
    }

    static SecretKey generateAesKey() throws GeneralSecurityException {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RANDOM);
        return generator.generateKey();
    }

    static byte[] aad(
            int formatVersion,
            String recordId,
            String tenantId,
            String keyId,
            String algorithm,
            int keyVersion) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(bytes);
        out.writeInt(formatVersion);
        writeField(out, recordId);
        writeField(out, tenantId);
        writeField(out, keyId);
        writeField(out, algorithm);
        out.writeInt(keyVersion);
        out.flush();
        return bytes.toByteArray();
    }

    private static void writeField(DataOutputStream out, String value)
            throws IOException {
        byte[] encoded = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(encoded.length);
        out.write(encoded);
    }

    static Envelope encrypt(
            KeyRing ring,
            String recordId,
            String tenantId,
            byte[] plaintext) throws GeneralSecurityException, IOException {
        KeyRef ref = ring.activeWriteKey();
        byte[] nonce = new byte[NONCE_BYTES];
        RANDOM.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance(TRANSFORMATION);
        cipher.init(
                Cipher.ENCRYPT_MODE,
                ring.require(ref),
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad(
                FORMAT_VERSION, recordId, tenantId,
                ref.keyId(), TRANSFORMATION, ref.version()));

        byte[] ciphertext = cipher.doFinal(plaintext);
        return new Envelope(
                FORMAT_VERSION, ref.keyId(), ref.version(),
                TRANSFORMATION, nonce, ciphertext);
    }

    static byte[] decrypt(
            KeyRing ring,
            String recordId,
            String tenantId,
            Envelope envelope) throws GeneralSecurityException, IOException {
        if (envelope.formatVersion() != FORMAT_VERSION
                || !TRANSFORMATION.equals(envelope.algorithm())
                || envelope.nonce().length != NONCE_BYTES
                || envelope.ciphertext().length < TAG_BITS / 8) {
            throw new GeneralSecurityException("Invalid envelope format");
        }

        KeyRef ref = new KeyRef(envelope.keyId(), envelope.keyVersion());
        Cipher cipher = Cipher.getInstance(envelope.algorithm());
        cipher.init(
                Cipher.DECRYPT_MODE,
                ring.require(ref),
                new GCMParameterSpec(TAG_BITS, envelope.nonce()));
        cipher.updateAAD(aad(
                envelope.formatVersion(), recordId, tenantId,
                envelope.keyId(), envelope.algorithm(), envelope.keyVersion()));
        return cipher.doFinal(envelope.ciphertext());
    }

    static Envelope reencrypt(
            KeyRing ring,
            String recordId,
            String tenantId,
            Envelope oldEnvelope)
            throws GeneralSecurityException, IOException {
        byte[] plaintext = decrypt(ring, recordId, tenantId, oldEnvelope);
        try {
            return encrypt(ring, recordId, tenantId, plaintext);
        } finally {
            Arrays.fill(plaintext, (byte) 0);
        }
    }

    public static void main(String[] args) throws Exception {
        KeyRing ring = new KeyRing();
        KeyRef v1 = new KeyRef("orders-data-aes", 1);
        ring.add(v1, generateAesKey());
        ring.activateForWrite(v1);

        Map<String, Envelope> store = new LinkedHashMap<>();
        store.put("order-1001", encrypt(
                ring, "order-1001", "tenant-a",
                "total=125000".getBytes(StandardCharsets.UTF_8)));
        store.put("order-1002", encrypt(
                ring, "order-1002", "tenant-a",
                "total=250000".getBytes(StandardCharsets.UTF_8)));

        // Keep a snapshot to verify post-retirement behavior in the lab.
        Envelope oldSnapshot = store.get("order-1001");

        KeyRef v2 = new KeyRef("orders-data-aes", 2);
        ring.add(v2, generateAesKey());
        ring.activateForWrite(v2);

        // Reader still reads legacy ciphertext using version 1.
        byte[] oldPlaintext = decrypt(
                ring, "order-1001", "tenant-a", oldSnapshot);
        if (!Arrays.equals(
                oldPlaintext, "total=125000".getBytes(StandardCharsets.UTF_8))) {
            throw new IllegalStateException("Legacy read failed");
        }
        Arrays.fill(oldPlaintext, (byte) 0);

        // All new writes since cutover use version 2.
        store.put("order-1003", encrypt(
                ring, "order-1003", "tenant-a",
                "total=99000".getBytes(StandardCharsets.UTF_8)));

        // Migrate records still using the old version.
        for (String recordId : new ArrayList<>(store.keySet())) {
            Envelope current = store.get(recordId);
            if (current.keyVersion() != v2.version()) {
                Envelope migrated = reencrypt(
                        ring, recordId, "tenant-a", current);
                store.put(recordId, migrated);
            }
        }

        // Verify all records use version 2 and are readable.
        for (Map.Entry<String, Envelope> entry : store.entrySet()) {
            if (entry.getValue().keyVersion() != v2.version()) {
                throw new IllegalStateException("Old version remains");
            }
            byte[] value = decrypt(
                    ring, entry.getKey(), "tenant-a", entry.getValue());
            Arrays.fill(value, (byte) 0);
        }

        // Tampering must cause AES-GCM authentication to fail.
        Envelope sample = store.get("order-1003");
        byte[] damaged = sample.ciphertext();
        damaged[0] ^= 0x01;
        Envelope tampered = new Envelope(
                sample.formatVersion(), sample.keyId(), sample.keyVersion(),
                sample.algorithm(), sample.nonce(), damaged);
        try {
            decrypt(ring, "order-1003", "tenant-a", tampered);
            throw new IllegalStateException("Tampering was not detected");
        } catch (AEADBadTagException expected) {
            System.out.println("Tampering rejected");
        }

        // Retire v1 only after the lab has migrated all records and verified.
        ring.retire(v1);
        try {
            decrypt(ring, "order-1001", "tenant-a", oldSnapshot);
            throw new IllegalStateException("Retired key was still usable");
        } catch (GeneralSecurityException expected) {
            System.out.println("Retired version rejected");
        }

        System.out.println("Active write version: " + ring.activeWriteKey().version());
        System.out.println("Stored records: " + store.size());
        System.out.println("All current records use version 2");
    }
}
~~~

Expected output:

~~~text
Tampering rejected
Retired version rejected
Active write version: 2
Stored records: 3
All current records use version 2
~~~

`KeyRing` in the example holds `SecretKey` objects in the heap and `retire` removes the entry from the map. This is only a simulation. The `retire` method in the lab does not automatically check databases, backups, archives, or consumers; `main` calls it only after the sample records have migrated. Production must have an independent retirement gate based on inventory/dependency scans, retention, and approval. Replace the key ring with a KMS/HSM adapter; do not export key material to the application just to build an in-memory key ring.

The example uses a random 96-bit nonce to simplify the lab. AES-GCM requires non-repeating nonces under the same key. Production needs a nonce allocation design and encryption count limits per key; do not treat random nonces as an infinite resource for high-volume workloads. Consult the limits and guidance of the cryptographic provider/KMS in use.

## 13. Why Include Metadata in AAD?

AES-GCM authenticates both ciphertext and AAD. AAD is not encrypted but is integrity-protected. In the lab, AAD contains:

- Format version.
- Record ID.
- Tenant ID.
- Key ID.
- Algorithm/profile.
- Key version.

If an attacker changes `keyVersion=1` to `2`, or copies an envelope from tenant A to tenant B, the recomputed AAD will differ and the GCM tag will be invalid. Use structured encoding, such as length-prefixed fields like `DataOutputStream` in the lab; avoid concatenating strings with a delimiter that could appear in the data.

Metadata still needs to be controlled at the storage and API layers. AAD ensures decryption detects modifications, but it does not prevent an attacker from deleting a record, replaying a valid record, or modifying fields not included in AAD.

## 14. Multi-Instance Rollout Sequence

Do not roll out rotation by changing writer config across all instances simultaneously without controlling reader compatibility. Safe sequence:

1. **Expand reader:** deploy an application version that can read both version 1 and version 2; writers still use version 1.
2. **Provision v2:** create key version 2 in the KMS/HSM and grant the necessary read permissions to workloads.
3. **Verify readiness:** confirm all necessary instances have received the v2 metadata/key reference and test-decrypt sample ciphertexts.
4. **Switch writer:** change the active write version to v2 via an audited control plane.
5. **Observe:** verify all new writes carry version 2; detect stale instances still writing version 1.
6. **Migrate:** re-encrypt legacy data in batches using conditional updates.
7. **Verify dependencies:** check databases, caches, queues, archives, replicas, backups, and offline exports.
8. **Restrict old key:** transition v1 to decrypt-only or equivalent policy once no valid writers remain.
9. **Retire:** remove v1 from the read path only after retention and recovery dependencies expire.
10. **Destroy:** execute destruction through a separate workflow with approval and auditing.

~~~mermaid
sequenceDiagram
    participant App as Application
    participant Ring as KMS/Key service
    participant DB as Data store
    App->>Ring: Provision v1
    App->>DB: Write ciphertext v1
    App->>Ring: Provision v2
    Note over App: Deploy dual-read support
    App->>Ring: Set active write v2
    App->>DB: Write new ciphertext v2
    App->>DB: Read legacy ciphertext v1
    App->>Ring: Resolve v1 for decrypt
    App->>DB: Re-encrypt legacy record as v2
    Note over App,DB: Verify no v1 references remain
    App->>Ring: Restrict/retire v1 after approval
~~~

## 15. Lazy Migration vs. Batch Migration

There are two migration approaches:

| Approach | How it works | Advantages | Risks / controls needed |
|---|---|---|---|
| Lazy migration | When reading an old record, re-encrypt and write the new version | Spreads load with natural traffic | Rarely accessed records can keep old keys for a very long time |
| Batch migration | Workers scan all records in batches | Measurable progress and coverage | Creates heavy load; requires concurrency control and checkpointing |

They can be combined: lazy migration for frequently accessed records and batch migration for the remainder. A clear deadline is needed for retiring the old version; otherwise, read-old can persist indefinitely.

## 16. Monitoring Migration Progress

Useful metrics:

- Total records by key version.
- Number of migrated, remaining, failed, and conflicted records.
- Percentage of new writes using the active version.
- Number of instances still configured with the old writer.
- Batch duration, throughput, and retry count.
- Decryption failures, authentication failures, and missing-key errors.
- Number of backups/archives still referencing the old version.
- Age of the oldest ciphertext.

Example report:

| Key version | Record count | Status |
|---|---:|---|
| v1 | 1,200 | Migrating |
| v2 | 98,800 | Active write/read |
| Unknown | 0 | Disallowed |

Do not infer complete migration solely from record counts in the primary database. Include replicas, object storage, event queues, exports, backups, and offline copies within retention scope.

## 17. Error Handling During Migration

Classify errors to determine retry behavior:

| Error | Handling |
|---|---|
| KMS timeout/5xx | Bounded retry with backoff and jitter |
| Throttling | Reduce concurrency; honor `Retry-After` if present |
| AccessDenied | Halt affected batch; fix permissions via change process |
| Key version missing | Cannot migrate; investigate inventory/recovery |
| GCM tag invalid | Quarantine record; investigate corruption/tampering |
| CAS conflict | Re-read newer record and re-evaluate |
| Storage unavailable | Keep old copy intact; retry upon recovery |
| Invalid metadata | Quarantine; do not guess key version |

Do not delete old ciphertext before the new ciphertext is durably written and verified. If migration fails midway, the old record must remain readable.

## 18. Rollback and Cutover

Before migrating data, the writer can be rolled back to v1 if v1 is still allowed to encrypt and no compromise incident has occurred. Once v2 has been written, dual-read readers can still read both versions.

A rollback plan must answer:

- How long can writer v1 be re-enabled?
- Is version v1 still permitted to encrypt under policy?
- Do current readers read both v1 and v2?
- Do records already migrated to v2 need to be converted back? Usually not if readers still support v2.
- Are there change logs and audits for the active write key?

If rotation was triggered due to suspected compromise of v1, do not roll the writer back to v1 merely to restore availability. Instead, follow incident response and keep v1 only as needed to process historical data per policy.

## 19. Retiring, Revoking, and Destroying Old Keys

These three actions have different meanings:

- **Retire from write:** stop encrypting new data with the old version.
- **Decrypt-only/restricted:** retain the ability to decrypt historical data while blocking unnecessary operations.
- **Revoke/disable:** prevent some or all operations per policy and backend.
- **Destroy:** destroy key material per workflow; may be irreversible.

Before destroying v1, confirm:

- No current records reference v1.
- No backups, archives, or snapshots require v1 to restore.
- No replicas, queues, or offline consumers hold v1 ciphertext.
- Recovery tests with v2 have passed.
- Retention/legal holds have been satisfied.
- Owner and approver approve destruction.
- Audit evidence and inventory are updated.

Do not equate "no records visible in the primary database" with "key is no longer needed." Key destruction is a distinct lifecycle decision that can irreversibly affect data readability.

## 20. Distinguishing DEK Rotation from KEK Rotation

Write-new/read-old in this lab applies directly to data-encryption keys (DEKs). When rotating a key-encryption key (KEK) in envelope encryption, the process usually differs:

| Rotation | Data that changes | Work required |
|---|---|---|
| DEK rotation | Data ciphertext | Decrypt with old DEK, encrypt with new DEK |
| KEK rotation | Wrapped DEK | Unwrap DEK with old KEK, wrap DEK with new KEK |
| Signing key rotation | Key creating signatures | Sign new items with new private key; retain old public key/certificate to verify historical signatures per policy |
| TLS key/certificate rotation | Identity presented in handshake | Issue and roll out new certificate/key; maintain controlled trust overlap |

When rotating only a KEK, data ciphertext can remain unchanged if the DEK does not change and the wrapped DEK is updated safely. Update the KEK key ID/version in metadata and authenticate that metadata with AAD or an appropriate integrity mechanism.

## 21. Backup and Restore During Rotation

Backups may contain old ciphertexts alongside old wrapped DEKs or key references. Therefore:

- Record which key versions each backup depends on.
- Keep old keys at least until backups expire retention or are rewrapped/migrated.
- Test restoring from backups taken before rotation.
- Test restoring from backups taken during the dual-read phase.
- Test restoring from backups taken after cutover.
- Do not delete old KEKs/DEKs while valid backups still need them.
- Record audits of restores and the key versions used.

A backup that cannot be decrypted after an old key is destroyed is a form of data loss, even if the backup file still exists.

## 22. Security and Correctness Testing

Execute the following tests in the lab environment:

| Test | Expected result |
|---|---|
| Encrypt when v1 is active | Envelope records v1 |
| Activate v2 then encrypt | New envelope records v2 |
| Decrypt v1 envelope after cutover | Reads successfully using v1 |
| Decrypt v2 envelope | Reads successfully using v2 |
| Modify `keyVersion` in metadata | GCM authentication fails |
| Copy envelope to another tenant | AAD mismatch; decrypt fails |
| Modify ciphertext/nonce | Authentication fails |
| Non-existent key version | Fail closed; do not try other keys |
| Migrate v1 record | New record uses v2; plaintext unchanged |
| Run migration a second time | Does not corrupt already-migrated record |
| Concurrent update during migration | CAS conflict; does not overwrite newer data |
| Retire v1 while v1 records exist | Gate/policy must block retirement |
| Restore old backup | Readable using retained key version |

Check the decrypted plaintext, metadata, audit events, and record state—not just `keyVersion == 2`.

## 23. Hands-On Tasks

Complete in order:

1. Run the complete Java program and verify the output.
2. Add record `order-1004` while the active write key is v1.
3. Create v2, activate v2, and write `order-1005`.
4. Prove the reader can read both v1 and v2 records.
5. Write a batch migration function with checkpointing for all v1 records.
6. Add a CAS or revision check to avoid overwriting concurrent updates.
7. Try modifying `keyVersion`, `tenantId`, and ciphertext; confirm decryption is rejected.
8. Try retiring v1 while v1 records remain and design a gate that blocks the action.
9. Simulate a backup still referencing v1; demonstrate that retirement is deferred.
10. After all dependencies are handled, retire v1 and verify the reader fails closed on the old envelope.

## 24. Self-Assessment Questions

1. Why must dual-read be deployed before switching the writer?
2. Why not try all key versions if decryption with the metadata-specified key fails?
3. Which metadata does AAD protect and what does it not protect?
4. What happens if a migration worker overwrites a concurrently updated record?
5. When can an old key be retired from writing while still kept for decryption?
6. Why can an old backup prevent destroying a key?
7. When rotating a KEK, why is it usually only necessary to rewrap the DEK?
8. If v1 is compromised, what changes in the rollback plan?

## 25. Rotation Completion Checklist

Before closing the change:

- [ ] Reader supporting old and new versions is deployed.
- [ ] New key version is created in an approved backend.
- [ ] Key ID/version and policy are recorded in inventory.
- [ ] All writers have switched to the new version.
- [ ] No old writers remain writing the old version.
- [ ] New ciphertexts have proper metadata and AAD.
- [ ] Migration has checkpointing, bounded retries, and concurrency control.
- [ ] Migrated records are verified by decryption.
- [ ] No intermediate plaintext keys/data are written to disk or logs.
- [ ] Backups, archives, replicas, and offline consumers have been inventoried.
- [ ] Restore tests for pre- and post-rotation data passed.
- [ ] Old key is transitioned to an appropriate state with an assigned owner.
- [ ] Destruction occurs only after approval and zero remaining dependencies.
- [ ] Audits record active version change, migration, retirement, and destruction.
- [ ] Rollback/incident plan exists if rotation causes errors.

## 26. Common Design Pitfalls

- Switching the writer before new readers are fully deployed.
- Storing only an alias without an immutable version.
- Trying every key sequentially when metadata is wrong.
- Reusing a GCM nonce with the same key.
- Not including record/tenant/key version in AAD.
- Migrating without CAS and losing newer updates.
- Deleting the old key right after cutover while backups still depend on it.
- Marking migration complete solely based on the number of batches run.
- Keeping read-old indefinitely with no retirement deadline.
- Using plaintext keys in production applications instead of a KMS/HSM.
- Failing to check audits and inventory after rotation.
- Rolling back to a key suspected of compromise.

## 27. Connecting to KMS/HSM in Production

When moving from lab to production:

- `KeyRing.add` corresponds to creating/importing a key version or registering a key reference in the KMS/HSM.
- `activateForWrite` corresponds to updating the active key version in an audited control plane/configuration.
- `require` corresponds to resolving key ID/version and checking operation permissions.
- `encrypt`/`decrypt` call the KMS data plane or use KMS-issued DEKs in envelope encryption.
- `retire` corresponds to a lifecycle policy transitioning the old key to decrypt-only/disabled.
- `destroy` is a separate workflow with approval, retention checks, and auditing.

Do not store key bytes in a Java map in production. If using envelope encryption, the application may temporarily hold a plaintext DEK from KMS to encrypt data; the DEK should be kept in memory only as long as necessary, cleared on a best-effort basis, and never written to logs/disk.

## 28. Lab Completion Report

A completion report should document:

| Item | Evidence |
|---|---|
| Active write version | Metadata of new records after cutover |
| Dual-read | Successful decryption of v1 and v2 records |
| Migration coverage | Record counts by version before/after |
| Integrity | Tampering and AAD mismatch tests rejected |
| Concurrency | CAS conflict prevents overwriting newer data |
| Backup dependency | List of backups/versions still needing old key |
| Retirement gate | Evidence of zero dependencies before retirement |
| Audit | Events for v2 creation, writer switch, migration, and retirement |
| Recovery | Restore tests for old and new data |

Write-new/read-old is a version-based transition strategy, not merely changing an alias in configuration. Readers must understand old and new versions before writers switch to the new version; legacy data needs controlled migration; metadata must be authenticated; and old keys must only be retired/destroyed after all records, backups, and consumers are handled. When executed in the right order, the system preserves readability during rotation while maintaining a clear path to phase out old key versions.
