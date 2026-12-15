# Restoring a Key from Backup

Restoring a key from backup is the process of bringing a key protected inside a backup back into an operational state within an approved HSM, KMS, or recovery security domain. The goal is not merely making the restore operation succeed, but proving that the right key, right version, right security attributes, right tenant/purpose, and right chain of custody have been restored.

In key management, data backup and key backup are two distinct tasks. Having ciphertext while losing the required key can make the data permanently undecryptable. Having a key without ciphertext, metadata, or version mapping also leaves the application unrecoverable. Therefore, this exercise requires restoring both the key reference and the ability to perform a verification operation on canary data.

This lesson uses two practice tracks. The Java 17 lab simulates a backup package authenticated and encrypted with AES-GCM, validates metadata, and restores a test key. The HSM operations track describes the workflow using vendor-native backup/restore, where key material stays within the security boundary and is never exported in plaintext merely for exercise purposes. These two tracks teach the same principles, though they do not carry the same security guarantees.

## 1. Exercise Objectives

After this lesson, learners will be able to:

- Distinguish key backup, data backup, key replication, and key escrow.
- Identify the key ID/version, algorithm, purpose, tenant, and provider to restore.
- Verify the backup manifest, provenance, integrity, authenticity, and compatibility.
- Verify a recovery wrapping key or HSM backup domain independent of the key being restored.
- Prepare approvals, quorum, custodians, and an isolated recovery environment.
- Restore a key using a native HSM/KMS mechanism appropriate for the provider.
- Verify post-restore key attributes, including usage, sensitivity, and extractability.
- Use a canary operation to prove the key functions properly.
- Restore mappings among ciphertext, wrapped DEK, KEK version, and key registry.
- Handle corrupted backups, wrong versions, wrong tenants, wrong security domains, and anti-rollback.
- Record audit evidence and update inventory after restoration.
- Plan cutover, rollback, cleanup, and recovery drills.

## 2. Exercise Scenario

A multi-tenant payment platform uses a KEK in an HSM to wrap DEKs for transaction data. One HSM site experiences a hardware failure. The standby site has a compatible HSM, yet the tenant's key object has not been fully restored.

Hypothetical details for the lab:

| Attribute | Illustrative value |
|---|---|
| Service | Payment data encryption |
| Environment | Recovery sandbox |
| Tenant | `tenant-42` |
| Key ID | `kek-payment-tenant-42` |
| Key version | `v3` |
| Algorithm | `AES-256` |
| Purpose | Wrap/unwrap DEK |
| Source | HSM security domain at site A |
| Target | Recovery HSM security domain at site B |
| Backup ID | `hsm-backup-2026-11-28-01` |
| Recovery request | `REC-2026-0042` |
| Approval | Two independent custodians and key owner |
| Validation | Unwrap test DEK and decrypt canary object |

The names and IDs above are synthetic data. Learners must substitute the sandbox environment IDs issued by their organization when practicing with a real HSM.

## 3. Distinguishing Backup, Replication, Escrow, and Restore

| Concept | Meaning | Does it replace another concept? |
|---|---|---|
| Key backup | Protected copy of key material or a key object for recovery | Not a ciphertext backup |
| Data backup | Copy of ciphertext, metadata, and data needed for recovery | Does not contain full keys to decrypt |
| Key replication | Synchronizing keys across nodes/regions per provider semantics | Not inherently an independent backup |
| Key escrow | Custody/recovery mechanism involving trustees and access conditions | Not unrestricted restore permission |
| Restore | Restoring a key or key object from backup into an authorized target | Does not automatically restore data or application mappings |

An HSM cluster may automatically synchronize key objects across nodes, yet if the entire security domain or custody credentials are lost, replication is insufficient. Conversely, an HSM backup may exist yet be unusable without firmware compatibility, security domain, backup wrapping key, quorum, or metadata mapping.

## 4. Distinguishing Key Backup from Data Backup

An encrypted object in the envelope encryption model typically comprises:

- Data ciphertext.
- Nonce and authentication tag.
- Wrapped DEK (EDK).
- KEK ID/version used to wrap the DEK.
- Encryption context/AAD and format version.
- Metadata about tenant, object, and purpose.

Restoring data requires both ciphertext and the ability to unwrap the DEK. Restoring keys does not recreate lost ciphertexts. Restoring ciphertexts without the required KEK or DEK can render the data unreadable.

In the lab, inspect two independent catalogs: the data backup inventory and the key backup inventory. Every object must trace to a specific key ID/version; do not rely on an alias whose target can change.

## 5. Classifying Keys to Restore

Not every key has the same backup or restore method.

| Key type | Recovery requirement |
|---|---|
| KEK | Restore key object and permission to unwrap dependent DEKs |
| DEK | May be stored as wrapped DEK alongside ciphertext; restore per object or batch |
| Signing private key | Restore per custody/backup policy; verify certificate and trust state |
| HMAC key | Restore together with consumers, versions, and verification windows |
| CA private key | Strict ceremony and quorum; verify chain, certificates, and revocation state |
| Public key | Usually retrievable from verified certificates/registries; still verify fingerprint |
| Recovery/backup wrapping key | Must have an independent custody domain to open the backup package |

Do not reuse one key for multiple purposes merely to simplify recovery. If a signing key is compromised, the KEK recovery procedure does not restore trust in signatures already created.

## 6. Recovery Architecture and Dependencies

A recovery plan must represent the dependency chain:

~~~~mermaid
flowchart TD
    A[Recovery approval and custody]
    B[Recovery HSM/security domain]
    C[Backup wrapping key or native restore authority]
    D[Restored tenant KEK v3]
    E[Wrapped DEK inventory]
    F[Ciphertext backup]
    G[Application metadata and key registry]
    H[Canary decrypt validation]
    I[Service cutover]
    A --> B
    B --> C --> D
    D --> E
    E --> F
    F --> G --> H --> I
~~~~

The diagram shows logical dependencies. Actual native restore mechanisms may restore a security domain, partition, or group of key objects in a vendor-specific manner. Do not assume a recovery wrapping key is always a key that can be exported or read directly from the device.

## 7. Pre-Restore Preparation

Before executing a restore, establish a preflight checklist:

1. Confirm a valid incident/change/recovery request.
2. Identify the key owner and dependent data.
3. Verify key ID, version, tenant, purpose, and algorithm.
4. Check key state at source and target.
5. Verify backup ID, creation timestamp, and source security domain.
6. Check checksum/signature/manifest according to the backup format.
7. Confirm target HSM model, firmware, and provider compatibility.
8. Verify recovery credentials, custodians, and quorum.
9. Check legal hold, retention, and compromise status.
10. Prepare an isolated test partition and canary data.
11. Define the rollback point and responsible owner.
12. Ensure the audit collector is operational before acting.

If the backup has an unknown origin, its manifest fails verification, the target is incompatible, or quorum is missing, halt in a quarantined state. Do not repeatedly attempt import/restore "to see if it works."

## 8. What Must a Backup Manifest Contain?

A manifest identifies the backup and checks compatibility. Depending on the provider, some fields may live in a separate signed manifest or native backup metadata.

| Field | Purpose |
|---|---|
| `backup_id` | Unique backup identifier |
| `format_version` | Format version |
| `source_provider/model` | Backup creation source |
| `source_device/security_domain` | Source device/domain |
| `source_partition` | Related partition or scope |
| `key_id/key_version` | Backed-up key |
| `algorithm/key_type` | Key type |
| `purpose/usage` | Permitted operations |
| `tenant/environment` | Usage scope |
| `created_at` | Creation timestamp |
| `sequence/checkpoint` | Rollback detection when a trusted mechanism exists |
| `integrity/signature reference` | Authenticity/integrity verification |
| `compatibility` | Supported target models/firmware |
| `custody reference` | Handoff record and custodians |
| `retention/legal hold` | Retention conditions |

Do not include raw key bytes, PINs, recovery shares, or plaintext secrets in the manifest. A plain hash/checksum only detects changes if the digest itself is protected; an attacker can alter both the file and checksum if neither has an authenticity anchor.

## 9. Integrity, Authenticity, and Anti-Rollback

These three checks serve different purposes:

- **Integrity:** the package has not been altered unexpectedly.
- **Authenticity/provenance:** the package genuinely originates from a trusted source or signer.
- **Anti-rollback:** an older valid package cannot be substituted for a newer version.

For native HSM backups, use the vendor-supported integrity/authentication and restore validation mechanisms. For application-managed packages, use authenticated encryption or an independently protected signature/manifest. Do not treat an unsigned SHA-256 checksum as proof of provenance.

Anti-rollback requires trusted state external to the package, such as an append-only registry, signed monotonic sequence, or recovery ledger. If the sequence is read solely from the package itself, an attacker can substitute an older package along with its older sequence. Tests must simulate restoring an older yet validly signed backup and confirm the system rejects it when policy requires a newer version.

## 10. Custody, Approval, and Quorum

Recovery is a privileged operation. Separate the roles:

| Role | Responsibility |
|---|---|
| Requester | Opens recovery request and states justification |
| Key owner | Confirms key ID/version and purpose |
| Data owner | Confirms data needing recovery |
| Custodian | Supplies assigned custody/recovery share |
| Security approver | Confirms threat, scope, and policy |
| HSM operator | Executes native restore per ceremony |
| Auditor | Independently inspects evidence |

The requester must not self-approve. One person must not hold all recovery shares if policy requires split knowledge. Quorum must rely on independent individuals, not multiple accounts belonging to the same person.

Approvals must bind to backup ID, key ID/version, source/target security domain, operation, purpose, tenant, time window, and request digest. If the target or backup changes after approval, re-evaluate approval.

## 11. Separating the Recovery Domain from the Restored Key

The recovery wrapping key or HSM backup domain must not depend on the very key being restored.

Examples of dangerous circular dependencies:

- The KEK needing restoration protects the backup package of that same KEK.
- The backup wrapping key exists solely inside the lost HSM.
- Recovery credentials are encrypted with a key obtainable only after restoration completes.

Design a separate recovery root/domain with independent backups and custody, rehearsed regularly. Independence may span distinct accounts, HSM security domains, sites, identities, administrators, and audit planes according to the threat model.

## 12. Native HSM Restore Procedure

This is a general workflow; always follow the exact vendor documentation and semantics.

1. Verify the backup package and source security domain.
2. Verify the target HSM model, firmware, licenses, and compatibility.
3. Create or select an approved target security domain/partition.
4. Verify operator roles and quorum.
5. Connect recovery media/channels per vendor procedure.
6. Execute native restore into the isolated target.
7. Read back key inventory and key attributes from the HSM.
8. Verify key ID/version, algorithm, usage, sensitivity, and extractability.
9. Verify key policies, grants, labels, and partition mapping.
10. Run canary operations.
11. Reconcile audit logs and provider operation IDs.
12. Update the registry and perform cutover only after checks pass.

Native backups typically protect key material in a format restorable only by compatible HSMs or authorized security domains. Do not use `PrivateKey.getEncoded()` or `SecretKey.getEncoded()` as a substitute for native backup of non-extractable keys. If the API returns `null` for encoding, that is not an error to bypass by exporting the key via another path.

## 13. Cloud KMS Key Restore Procedure

A cloud KMS may offer replication, import, backup, or restore semantics that differ from on-premises HSMs. Some services do not allow exporting internally generated key material; some only support key material import or multi-region replicas.

Before acting:

- Verify whether the provider supports restore for that key type.
- Distinguish replicas, imported key material, and backup archives.
- Check account/project/region and key ID.
- Verify IAM roles, key policies, grants, and organization guardrails.
- Check state transitions and deletion windows.
- Check provider audit events.
- Verify the application's key version mapping.

Do not assume you can "download a backup" for every KMS key. If the provider does not support restore, the recovery plan may involve creating a new key, re-encrypting/rewrapping data, or restoring from a pre-designed escrow process.

## 14. Verifying Post-Restore Key Attributes

After restoration, verify actual attributes from the HSM/KMS:

- Key ID and version match the manifest.
- Algorithm, key size, and curve are correct.
- Key purpose/usage is correct.
- Sensitive and non-extractable match policy.
- Allowed mechanisms have not been broadened.
- Export/wrap/derive permissions do not exceed requirements.
- Owner, tenant, environment, and partition are correct.
- Lifecycle state permits required operations.
- Policies/grants and administrator roles are correct.
- Creation/import/restore provenance is recorded.

With PKCS#11, attributes such as `CKA_SENSITIVE`, `CKA_EXTRACTABLE`, `CKA_ENCRYPT`, `CKA_DECRYPT`, `CKA_SIGN`, and `CKA_UNWRAP` have specific semantics. Verify through vendor tooling/provider APIs and the documentation for the version in use. Do not trust labels or aliases alone.

## 15. Canary Validation

A canary is non-sensitive test data created prior to backup or from a known test fixture. It confirms that the restored key performs the expected operation.

Validation examples:

- KEK: unwrap a test DEK wrapped before backup.
- DEK: decrypt a canary ciphertext with stored nonce, tag, and AAD.
- Signing key: sign a fresh challenge and verify with a pinned public key/certificate.
- HMAC key: compute a MAC for a test message and compare via an independent verifier.
- CA key: test certificate chain/test issuance in an isolated environment per policy.

The canary must bind key ID/version, tenant, and purpose. Never use real production data in recovery drills. A successful canary proves that a specific operation works; it does not prove that the entire inventory, backup chain, or every object has been recovered.

## 16. Restoring Mappings and Dependencies

Once the key object is restored, restore mappings among:

- Key ID/version and provider resource.
- Tenant and key purpose.
- Wrapped DEK/EDK and KEK version.
- Ciphertext object and encryption context.
- Backup snapshot and key inventory revision.
- Application configuration and immutable key reference.
- Public certificate and private signing key version.

Do not reassign an old alias to a new key without proving the underlying material matches. A new key with the same alias cannot decrypt ciphertext encrypted with the old key.

If a backup contains multiple KEK versions, restore the right version per dependency inventory. Do not overwrite a newer key version with an older backup merely because aliases collide.

## 17. Java 17 Lab: Simulating the Backup Package

The lab uses JDK 17 and test keys only. Model:

1. Generate a random 256-bit recovery wrapping key in a separate custody directory.
2. Generate a random 256-bit test operational KEK.
3. Encrypt the test KEK's key bytes using AES-GCM with the recovery key.
4. Bind key ID, version, algorithm, and purpose into AAD.
5. Save the package containing metadata, nonce, and ciphertext/tag.
6. Generate a canary DEK, wrap the DEK with the test KEK, and encrypt canary data with the DEK.
7. Perform best-effort clearing of byte arrays in the process.
8. Run restore, checking metadata, AEAD tag, and canary.

In this simulation, AES-GCM serves as an authenticated wrapping container so the exercise can run with standard JDK. This is not a claim that every HSM uses AES-GCM as its key-wrap mechanism; production must use native backup/restore or a wrapping mechanism supported by the provider and cryptographic policy. Every encryption uses a new nonce; production systems must have a strategy guaranteeing nonces do not repeat under the same key.

This is a simulation of an application-managed backup package. It does not simulate HSM security boundaries, non-extractability, split knowledge, or vendor-native backups. The lab recovery key is saved as a test-only file for convenience; two different folders on the same machine do not form independent failure domains.

## 18. Setting Up the Lab Directories

Create two separate directories:

~~~~text
key-recovery-lab/
  backup/
  custody/
~~~~

- `backup/` holds `key-backup.pkg`, `canary-dek.bin`, and `canary.bin`.
- `custody/` holds `recovery-key.test.bin`.
- Do not commit these files to Git.
- Do not use production keys, tokens, or data.
- Do not send the recovery key file over chat, email, or tickets.

Check Java:

~~~~powershell
java -version
javac -version
~~~~

JDK 17 is required. If using a different version, verify API compatibility before running.

## 19. Java 17: Package Creation and Restoration Program

Save the following code as `KeyBackupLab.java`. The program supports `create`, `restore`, and `tamper`. It enforces file size limits, validates magic/version, checks expected metadata, uses AES-GCM with AAD, and verifies the canary after restoration.

~~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class KeyBackupLab {
    private static final int PACKAGE_MAGIC = 0x4B425031;
    private static final int BLOB_MAGIC = 0x43414E31;
    private static final int FORMAT_VERSION = 1;
    private static final int KEY_BYTES = 32;
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final int MAX_FILE_BYTES = 1024 * 1024;

    private static final String KEY_ID = "lab-payment-tenant-42";
    private static final String KEY_VERSION = "v3";
    private static final String ALGORITHM = "AES-256";
    private static final String PURPOSE = "TENANT_KEK";
    private static final String CANARY_ID = "lab-canary-001";
    private static final byte[] CANARY =
            "test-only-recovery-canary".getBytes(StandardCharsets.UTF_8);

    private static final SecureRandom RANDOM = new SecureRandom();

    private record BackupPackage(
            int formatVersion,
            String keyId,
            String keyVersion,
            String algorithm,
            String purpose,
            byte[] nonce,
            byte[] ciphertext
    ) {}

    private record EncryptedBlob(byte[] nonce, byte[] ciphertext) {}

    private KeyBackupLab() {}

    public static void main(String[] args) throws Exception {
        if (args.length < 3) {
            usage();
            System.exit(2);
        }

        Path backupDir = Path.of(args[1]).toAbsolutePath().normalize();
        Path custodyDir = Path.of(args[2]).toAbsolutePath().normalize();

        if (backupDir.equals(custodyDir)) {
            throw new IllegalArgumentException(
                    "Backup and custody directories must differ"
            );
        }

        switch (args[0]) {
            case "create" -> create(backupDir, custodyDir);
            case "restore" -> {
                String packageName =
                        args.length >= 4 ? args[3] : "key-backup.pkg";
                restore(backupDir, custodyDir, packageName);
            }
            case "tamper" -> tamper(backupDir);
            default -> usage();
        }
    }

    private static void usage() {
        System.out.println(
                "Usage: java KeyBackupLab <create|restore|tamper> "
                + "<backup-dir> <custody-dir> [package-file]"
        );
    }

    private static void create(Path backupDir, Path custodyDir)
            throws Exception {
        Files.createDirectories(backupDir);
        Files.createDirectories(custodyDir);

        Path packagePath = backupDir.resolve("key-backup.pkg");
        Path canaryDekPath = backupDir.resolve("canary-dek.bin");
        Path canaryPath = backupDir.resolve("canary.bin");

        if (Files.exists(packagePath) || Files.exists(canaryDekPath)
                || Files.exists(canaryPath)) {
            throw new IOException(
                    "Lab backup already exists; use a fresh backup directory"
            );
        }

        byte[] recoveryKey = loadOrCreateRecoveryKey(custodyDir);
        byte[] operationalKey = new byte[KEY_BYTES];
        byte[] canaryDek = new byte[KEY_BYTES];

        try {
            RANDOM.nextBytes(operationalKey);
            RANDOM.nextBytes(canaryDek);

            byte[] nonce = randomNonce();
            byte[] aad = keyAad(
                    FORMAT_VERSION, KEY_ID, KEY_VERSION, ALGORITHM, PURPOSE
            );
            byte[] wrappedKey = encryptGcm(
                    recoveryKey, nonce, aad, operationalKey
            );

            BackupPackage backup = new BackupPackage(
                    FORMAT_VERSION,
                    KEY_ID,
                    KEY_VERSION,
                    ALGORITHM,
                    PURPOSE,
                    nonce,
                    wrappedKey
            );
            writePackage(packagePath, backup);

            byte[] canaryDekNonce = randomNonce();
            byte[] canaryDekAad = canaryDekAad(
                    KEY_ID, KEY_VERSION, CANARY_ID
            );
            byte[] wrappedCanaryDek = encryptGcm(
                    operationalKey, canaryDekNonce, canaryDekAad, canaryDek
            );
            writeBlob(
                    canaryDekPath,
                    new EncryptedBlob(canaryDekNonce, wrappedCanaryDek)
            );

            byte[] canaryNonce = randomNonce();
            byte[] canaryDataAad = canaryDataAad(
                    KEY_ID, KEY_VERSION, CANARY_ID
            );
            byte[] canaryCiphertext = encryptGcm(
                    canaryDek, canaryNonce, canaryDataAad, CANARY
            );
            writeBlob(
                    canaryPath,
                    new EncryptedBlob(canaryNonce, canaryCiphertext)
            );

            System.out.println("Backup package created: " + packagePath);
            System.out.println("Wrapped canary DEK created: " + canaryDekPath);
            System.out.println("Canary created: " + canaryPath);
            System.out.println(
                    "Test-only recovery key stored separately in custody folder."
            );
        } finally {
            Arrays.fill(recoveryKey, (byte) 0);
            Arrays.fill(operationalKey, (byte) 0);
            Arrays.fill(canaryDek, (byte) 0);
        }
    }

    private static void restore(
            Path backupDir,
            Path custodyDir,
            String packageName
    ) throws Exception {
        if (Path.of(packageName).getFileName() == null
                || !Path.of(packageName).getFileName().toString()
                        .equals(packageName)) {
            throw new IllegalArgumentException("Package name must be a file name");
        }

        Path packagePath = backupDir.resolve(packageName);
        Path canaryDekPath = backupDir.resolve("canary-dek.bin");
        Path canaryPath = backupDir.resolve("canary.bin");
        Path recoveryKeyPath = custodyDir.resolve("recovery-key.test.bin");
        if (Files.size(recoveryKeyPath) != KEY_BYTES) {
            throw new IOException("Recovery key file must contain exactly 32 bytes");
        }
        byte[] recoveryKey = Files.readAllBytes(recoveryKeyPath);
        byte[] restoredKey = null;
        byte[] restoredCanaryDek = null;
        byte[] restoredCanary = null;

        try {
            requireKeyLength(recoveryKey, "recovery key");
            BackupPackage backup = readPackage(packagePath);

            // Expected metadata comes from trusted lab configuration,
            // not from the package being restored.
            if (backup.formatVersion() != FORMAT_VERSION
                    || !KEY_ID.equals(backup.keyId())
                    || !KEY_VERSION.equals(backup.keyVersion())
                    || !ALGORITHM.equals(backup.algorithm())
                    || !PURPOSE.equals(backup.purpose())) {
                throw new SecurityException(
                        "Backup metadata does not match expected key identity"
                );
            }

            byte[] aad = keyAad(
                    backup.formatVersion(),
                    backup.keyId(),
                    backup.keyVersion(),
                    backup.algorithm(),
                    backup.purpose()
            );
            restoredKey = decryptGcm(
                    recoveryKey,
                    backup.nonce(),
                    aad,
                    backup.ciphertext()
            );
            requireKeyLength(restoredKey, "restored operational key");

            EncryptedBlob wrappedCanaryDek = readBlob(
                    canaryDekPath, KEY_BYTES + TAG_BITS / 8
            );
            byte[] canaryDekAad = canaryDekAad(
                    backup.keyId(),
                    backup.keyVersion(),
                    CANARY_ID
            );
            restoredCanaryDek = decryptGcm(
                    restoredKey,
                    wrappedCanaryDek.nonce(),
                    canaryDekAad,
                    wrappedCanaryDek.ciphertext()
            );
            requireKeyLength(restoredCanaryDek, "restored canary DEK");

            EncryptedBlob canary = readBlob(
                    canaryPath, CANARY.length + TAG_BITS / 8
            );
            byte[] canaryDataAad = canaryDataAad(
                    backup.keyId(),
                    backup.keyVersion(),
                    CANARY_ID
            );
            restoredCanary = decryptGcm(
                    restoredCanaryDek,
                    canary.nonce(),
                    canaryDataAad,
                    canary.ciphertext()
            );

            if (!MessageDigest.isEqual(CANARY, restoredCanary)) {
                throw new SecurityException("Canary plaintext does not match");
            }

            System.out.println("RESTORE_VALIDATED");
            System.out.println("keyId=" + backup.keyId());
            System.out.println("keyVersion=" + backup.keyVersion());
            System.out.println("algorithm=" + backup.algorithm());
            System.out.println("purpose=" + backup.purpose());
            System.out.println("canary=PASS");
        } finally {
            Arrays.fill(recoveryKey, (byte) 0);
            if (restoredKey != null) {
                Arrays.fill(restoredKey, (byte) 0);
            }
            if (restoredCanaryDek != null) {
                Arrays.fill(restoredCanaryDek, (byte) 0);
            }
            if (restoredCanary != null) {
                Arrays.fill(restoredCanary, (byte) 0);
            }
        }
    }

    private static byte[] loadOrCreateRecoveryKey(Path custodyDir)
            throws Exception {
        Path keyPath = custodyDir.resolve("recovery-key.test.bin");

        if (Files.exists(keyPath)) {
            if (Files.size(keyPath) != KEY_BYTES) {
                throw new IOException("Existing recovery key file has invalid size");
            }
            byte[] existing = Files.readAllBytes(keyPath);
            requireKeyLength(existing, "existing recovery key");
            return existing;
        }

        byte[] generated = new byte[KEY_BYTES];
        RANDOM.nextBytes(generated);

        try {
            Files.write(
                    keyPath,
                    generated,
                    StandardOpenOption.CREATE_NEW,
                    StandardOpenOption.WRITE
            );
            return generated.clone();
        } finally {
            Arrays.fill(generated, (byte) 0);
        }
    }

    private static byte[] randomNonce() {
        byte[] nonce = new byte[NONCE_BYTES];
        RANDOM.nextBytes(nonce);
        return nonce;
    }

    private static byte[] encryptGcm(
            byte[] key,
            byte[] nonce,
            byte[] aad,
            byte[] plaintext
    ) throws Exception {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.ENCRYPT_MODE,
                new SecretKeySpec(key, "AES"),
                new GCMParameterSpec(TAG_BITS, nonce)
        );
        cipher.updateAAD(aad);
        return cipher.doFinal(plaintext);
    }

    private static byte[] decryptGcm(
            byte[] key,
            byte[] nonce,
            byte[] aad,
            byte[] ciphertext
    ) throws Exception {
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.DECRYPT_MODE,
                new SecretKeySpec(key, "AES"),
                new GCMParameterSpec(TAG_BITS, nonce)
        );
        cipher.updateAAD(aad);
        return cipher.doFinal(ciphertext);
    }

    private static byte[] keyAad(
            int formatVersion,
            String keyId,
            String keyVersion,
            String algorithm,
            String purpose
    ) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(bytes)) {
            out.writeUTF("key-backup-lab");
            out.writeInt(formatVersion);
            out.writeUTF(keyId);
            out.writeUTF(keyVersion);
            out.writeUTF(algorithm);
            out.writeUTF(purpose);
        }
        return bytes.toByteArray();
    }

    private static byte[] canaryDekAad(
            String keyId,
            String keyVersion,
            String canaryId
    ) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(bytes)) {
            out.writeUTF("key-backup-canary-dek-wrap");
            out.writeUTF(keyId);
            out.writeUTF(keyVersion);
            out.writeUTF(canaryId);
        }
        return bytes.toByteArray();
    }

    private static byte[] canaryDataAad(
            String keyId,
            String keyVersion,
            String canaryId
    ) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(bytes)) {
            out.writeUTF("key-backup-canary-data");
            out.writeUTF(keyId);
            out.writeUTF(keyVersion);
            out.writeUTF(canaryId);
        }
        return bytes.toByteArray();
    }

    private static void writePackage(
            Path path,
            BackupPackage backup
    ) throws IOException {
        try (DataOutputStream out = new DataOutputStream(
                Files.newOutputStream(
                        path,
                        StandardOpenOption.CREATE_NEW,
                        StandardOpenOption.WRITE
                )
        )) {
            out.writeInt(PACKAGE_MAGIC);
            out.writeInt(backup.formatVersion());
            out.writeUTF(backup.keyId());
            out.writeUTF(backup.keyVersion());
            out.writeUTF(backup.algorithm());
            out.writeUTF(backup.purpose());
            writeSized(out, backup.nonce());
            writeSized(out, backup.ciphertext());
        }
    }

    private static BackupPackage readPackage(Path path) throws IOException {
        requireFileSize(path);

        try (DataInputStream in = new DataInputStream(
                Files.newInputStream(path)
        )) {
            if (in.readInt() != PACKAGE_MAGIC) {
                throw new IOException("Invalid backup package magic");
            }

            int version = in.readInt();
            String keyId = in.readUTF();
            String keyVersion = in.readUTF();
            String algorithm = in.readUTF();
            String purpose = in.readUTF();
            byte[] nonce = readSized(in, NONCE_BYTES);
            byte[] ciphertext = readSized(in, KEY_BYTES + TAG_BITS / 8);

            if (nonce.length != NONCE_BYTES
                    || ciphertext.length != KEY_BYTES + TAG_BITS / 8
                    || in.read() != -1) {
                throw new IOException("Invalid backup package structure");
            }

            return new BackupPackage(
                    version, keyId, keyVersion, algorithm, purpose,
                    nonce, ciphertext
            );
        }
    }

    private static void writeBlob(Path path, EncryptedBlob blob)
            throws IOException {
        try (DataOutputStream out = new DataOutputStream(
                Files.newOutputStream(
                        path,
                        StandardOpenOption.CREATE_NEW,
                        StandardOpenOption.WRITE
                )
        )) {
            out.writeInt(BLOB_MAGIC);
            writeSized(out, blob.nonce());
            writeSized(out, blob.ciphertext());
        }
    }

    private static EncryptedBlob readBlob(
            Path path,
            int expectedCiphertextLength
    ) throws IOException {
        requireFileSize(path);

        try (DataInputStream in = new DataInputStream(
                Files.newInputStream(path)
        )) {
            if (in.readInt() != BLOB_MAGIC) {
                throw new IOException("Invalid canary file magic");
            }

            byte[] nonce = readSized(in, NONCE_BYTES);
            byte[] ciphertext = readSized(in, expectedCiphertextLength);

            if (nonce.length != NONCE_BYTES
                    || ciphertext.length != expectedCiphertextLength
                    || in.read() != -1) {
                throw new IOException("Invalid canary file structure");
            }

            return new EncryptedBlob(nonce, ciphertext);
        }
    }

    private static void writeSized(DataOutputStream out, byte[] value)
            throws IOException {
        out.writeInt(value.length);
        out.write(value);
    }

    private static byte[] readSized(DataInputStream in, int maxLength)
            throws IOException {
        int length = in.readInt();
        if (length < 0 || length > maxLength) {
            throw new IOException("Invalid field length");
        }

        byte[] value = new byte[length];
        in.readFully(value);
        return value;
    }

    private static void requireFileSize(Path path) throws IOException {
        long size = Files.size(path);
        if (size <= 0 || size > MAX_FILE_BYTES) {
            throw new IOException("File size is outside the allowed range");
        }
    }

    private static void requireKeyLength(byte[] key, String label) {
        if (key.length != KEY_BYTES) {
            throw new IllegalArgumentException(
                    label + " must contain exactly 32 bytes"
            );
        }
    }

    private static void tamper(Path backupDir) throws IOException {
        Path source = backupDir.resolve("key-backup.pkg");
        Path target = backupDir.resolve("key-backup.tampered.pkg");
        requireFileSize(source);
        byte[] bytes = Files.readAllBytes(source);

        if (bytes.length < 1) {
            throw new IOException("Backup package is empty");
        }
        if (Files.exists(target)) {
            throw new IOException("Tampered package already exists");
        }

        bytes[bytes.length - 1] ^= 0x01;
        try {
            Files.write(
                    target,
                    bytes,
                    StandardOpenOption.CREATE_NEW,
                    StandardOpenOption.WRITE
            );
            System.out.println("Tampered copy created: " + target);
        } finally {
            Arrays.fill(bytes, (byte) 0);
        }
    }
}
~~~~

In the lab, the recovery key file holds a raw test key so the program can run repeatedly. This is intentionally simulated and permitted only in a test directory containing no real data. In production, the recovery wrapping key must be kept in an independent HSM/security domain or approved custody mechanism; never store raw keys next to the backup package.

## 20. Running the Java 17 Lab

From the directory containing `KeyBackupLab.java`:

~~~~powershell
javac KeyBackupLab.java
java KeyBackupLab create .\key-recovery-lab\backup .\key-recovery-lab\custody
java KeyBackupLab restore .\key-recovery-lab\backup .\key-recovery-lab\custody
~~~~

Expected restore output:

~~~~text
RESTORE_VALIDATED
keyId=lab-payment-tenant-42
keyVersion=v3
algorithm=AES-256
purpose=TENANT_KEK
canary=PASS
~~~~

If the program prints `RESTORE_VALIDATED`, the lab decrypted the test key from the package and used the restored key to decrypt the canary. That proves the package is readable using the lab recovery key and the restored key matches the canary fixture. It does not prove that production HSM restore, quorum, or custody works.

## 21. Testing Tampering and Wrong Metadata

Create a bit-flipped package:

~~~~powershell
java KeyBackupLab tamper .\key-recovery-lab\backup .\key-recovery-lab\custody
java KeyBackupLab restore .\key-recovery-lab\backup .\key-recovery-lab\custody key-backup.tampered.pkg
~~~~

Expected result is restore failure due to an invalid GCM authentication tag. Neither the restored key nor canary plaintext must be printed.

Additional tests:

- Modify one byte in the key ID metadata.
- Change the key version in the package.
- Use a different recovery key.
- Swap the canary file.
- Truncate the package.
- Append bytes to the end of the package.
- Replace the package with an older validly signed backup whose sequence is lower than the trusted checkpoint.
- Submit `tenant-42`'s package into a `tenant-43` recovery request.

For metadata modification tests, AAD mismatch or expected metadata checks must reject the restore. For rollback, a trusted checkpoint external to the package is required; AES-GCM does not inherently detect a valid older package.

## 22. Expected Outcomes and Lab Evidence

Record evidence after each step:

| Step | Evidence | Pass criteria |
|---|---|---|
| Preflight | Recovery request and approval | Right owner, key ID/version, scope |
| Backup selection | Backup ID and manifest | Valid source/format/compatibility |
| Integrity | Signature/hash/AEAD result | Verification succeeds |
| Custody | Custodian/quorum record | Right count and independent identities |
| Restore | Provider operation ID or lab output | Restore completes without errors |
| Attribute check | Key attribute report | Correct algorithm/usage/extractability |
| Canary | Canary operation result | Decrypt/verify passes |
| Registry | Key version mapping | Points to immutable key ID/version |
| Audit | Source event IDs | Includes actor, action, resource, and outcome |
| Cutover | Change record/canary traffic | Traffic opens only after validation |

Do not attach recovery keys, PINs, recovery shares, or raw key material to evidence. Store only references and verification results.

## 23. HSM Recovery Drill: Step-by-Step Procedure

When moving from the simulated lab to an HSM test environment:

1. Select an HSM test partition and confirm the vendor backup format.
2. Create a test key with the exact key attributes needing recovery.
3. Create a canary ciphertext or signing challenge.
4. Create a backup using the native HSM backup procedure.
5. Record backup ID, source device/domain, firmware, and manifest.
6. Store the backup under an independent custody policy.
7. Prepare the recovery target and verify compatibility.
8. Open a recovery request; verify owner and approvals.
9. Assemble custodians per quorum.
10. Execute native restore per vendor instructions.
11. Inspect key ID/attributes/partition/policy.
12. Run canary unwrap/decrypt/sign/verify.
13. Reconcile audit sources and provider operations.
14. Update the key registry and dependency mapping.
15. Open canary traffic only after key owner confirmation.
16. Revoke temporary permissions and close the ceremony record.

Do not run a native restore test against a production partition during your first exercise. Use an HSM sandbox or approved recovery environment.

## 24. Cutover and Rollback

Cutover is permitted only after key, data, policy, and audit checks meet requirements.

Cutover checklist:

- Key ID/version is confirmed.
- Target security domain is correct.
- Key attributes and policy are correct.
- Canary decrypt/unwrap/sign/verify passes.
- Application registry resolves the right key.
- Tenant isolation tests pass.
- Audit events are logged and queryable.
- No gaps remain in backup/data dependencies.
- Key owner and service owner sign off.
- Monitoring and alerts are enabled.

If restoration fails:

- Keep the target key in quarantine/disabled state per policy.
- Do not overwrite the original backup.
- Do not create a new key with the same ID to mask the error.
- Do not open production traffic.
- Preserve audit and diagnostic evidence.
- Check compatibility, custody, and manifest.
- Create a new recovery attempt with appropriate request/approval if needed.

Rollback does not mean deleting the backup or destroying the just-restored key. All cleanup actions must follow retention, evidence, and key lifecycle policies.

## 25. Common Failure Modes

| Error | Possible cause | Remediation |
|---|---|---|
| Backup cannot be opened | Wrong recovery domain or credentials | Halt; verify custody and source |
| Target incompatible | Different model/firmware/security domain | Use a supported target |
| Key ID mismatch | Wrong backup or mapping selected | Quarantine and inspect inventory |
| Wrong key attributes | Restore policy did not preserve attributes | Do not cut over; check native semantics |
| Canary decrypt fails | Wrong key/version/AAD or ciphertext | Keep target isolated and investigate |
| AEAD tag fails | Package/canary modified or wrong key | Never bypass authentication |
| Quorum missing | Missing custodian or identity | Wait for proper quorum; never relax policy |
| Stale backup | Rollback or wrong snapshot chosen | Compare against trusted sequence/checkpoint |
| Missing audit | Audit collector/provider failure | Halt sensitive operations per policy |
| Stale registry | Key version mapping out of sync | Reconcile before opening traffic |
| HSM session full | Capacity/session leak | Clean up sessions and scale per design |
| Restore timeout | Unclear if provider completed | Reconcile operation ID; do not retry blindly |

## 26. Security Testing and Negative Tests

The exercise must demonstrate both successful and rejected cases.

| Test | Expected result |
|---|---|
| Valid backup, valid recovery domain | Restore passes |
| Backup modified by one bit | Integrity/authentication fails |
| Wrong recovery key | Restore fails |
| Wrong key ID | Metadata check fails |
| Old key version | Anti-rollback policy rejects |
| Tenant mismatch | Restore/use rejected |
| Purpose mismatch | Key policy rejects operation |
| Target HSM incompatible | Preflight fails |
| Non-extractable key exported | Provider rejects |
| Missing quorum | Restore does not execute |
| Requester self-approves | Workflow rejects |
| Audit sink unavailable | Behavior per failure policy |
| Restore response timeout | Transitions to unknown/reconcile |
| Duplicate restore request | Idempotency/reconciliation |
| Wrong canary AAD | Decrypt fails; no plaintext returned |
| Broadened key attributes | Validation fails |
| Registry alias points to wrong key | Immutable ID check fails |
| Backup sequence below checkpoint | Anti-rollback fails |
| Custodian role revoked | Approval invalidated |
| Restored to wrong partition | Quarantine; no cutover |

Do not use production keys or production ciphertexts to run negative tests. Some HSMs exhibit specific behavior when exports are denied; verify via audit events and provider responses.

## 27. Post-Restore Auditing

Audit evidence must link the recovery workflow and provider operations:

- Recovery request ID.
- Backup ID/manifest reference.
- Source and target HSM/security domain.
- Key ID/version, tenant, and purpose.
- Requester, approvers, custodians, and executor.
- Approval/quorum reference.
- Operation start/end times and provider operation ID.
- Integrity/authenticity result.
- Key attribute validation result.
- Canary result.
- Registry revision before/after.
- Cutover decision and owner.
- Errors, retries, and reconciliation if any.

Do not record recovery shares, PINs, raw key bytes, plaintext, or secrets in audits. If custody proof is required, store access-controlled evidence references rather than secret contents.

## 28. RTO, RPO, and Recovery Readiness

RPO and RTO must be measured during recovery drills:

- RPO: maximum window of data or key metadata changes that can be lost per target.
- RTO: duration from starting recovery until the service is confirmed operating safely.

Measure milestones:

1. Incident declared.
2. Custodians notified.
3. Approval quorum reached.
4. Backup located and verified.
5. Target HSM ready.
6. Restore completed.
7. Key attributes validated.
8. Canary passed.
9. Registry synchronized.
10. Service cutover approved.

Do not report RTO based solely on the restore API call duration. Custodian availability, target provisioning, metadata reconciliation, and canary validation all count toward recovery time.

## 29. Post-Lab Cleanup

After completion:

- Keep result logs and test reports containing no secrets.
- Delete test recovery keys and packages per sandbox policy.
- Delete test HSM objects using an approved destruction procedure.
- Revoke test identities and credentials.
- Verify test keys are no longer referenced in the registry.
- Check that no test artifacts remain in Git or shared folders.
- Do not delete evidence subject to retention/legal hold.
- Record cleanup timestamp and executor.

For local labs, delete the test directory after saving needed reports. For real HSMs, do not delete keys without approval and dependency clearance.

## 30. Deliverables to Submit

Learners must submit a recovery report containing:

1. Dependency diagram of keys and data.
2. Recovery request and approval references.
3. Redacted backup manifest.
4. Source/target HSM compatibility check.
5. Integrity/authenticity/anti-rollback results.
6. Custody/quorum evidence references.
7. Restore operation ID and status.
8. Post-restore key attributes.
9. Canary operation result.
10. Registry mapping before/after.
11. Audit event references.
12. Measured RTO/RPO.
13. Failure/negative test results.
14. Cutover or rollback decision.
15. Cleanup confirmation.

Do not submit raw recovery keys, PINs, key shares, DEKs, KEKs, or plaintext. Instructors only need metadata, references, and verification results.

## 31. Grading Rubric

| Criterion | Weight |
|---|---:|
| Preflight, identity, approval, and quorum | 15% |
| Backup manifest, integrity, and authenticity | 15% |
| Restoring exact key ID/version and attributes | 20% |
| Canary validation and dependency mapping | 15% |
| Audit/evidence and custody | 10% |
| Negative tests, tampering, and anti-rollback | 10% |
| Cutover, rollback, and cleanup | 10% |
| Clearly reporting assumptions and limitations | 5% |

Maximum points elsewhere do not compensate for severe violations such as using production secrets in the lab, ignoring AEAD/tag failures, bypassing quorum, or opening traffic before verifying key identity. Those errors result in failing the exercise.

## 32. Common Pitfalls When Restoring Keys

| Pitfall | Consequence | Fix |
|---|---|---|
| Backing up only ciphertext | Unable to unwrap DEKs | Back up keys per dependency |
| Backing up only keys | Unable to recover data | Back up data and metadata synchronously |
| Storing recovery key next to package | One compromise exposes both | Separate custody/domains |
| Using checksum without authenticity | Attacker can alter both file and checksum | Signature or AEAD with a trust anchor |
| Not checking version | Restores wrong/stale key | Immutable ID/version and checkpoints |
| Restoring straight to production | Hard to isolate errors | Isolated restore and canary |
| Checking only that key exists | Does not prove key works | Canary operation |
| Ignoring attributes | Key could be exported or used for wrong purpose | Validate key policy/attributes |
| Using alias as identity | Alias can change target | Use immutable key reference |
| Retrying on timeout | May restore/execute twice | Reconcile provider operation ID |
| Treating replication as backup | Loss of whole domain leaves no recovery | Independent backup and restore drills |
| Writing secrets into reports | Creates another leak point | Submit only references and results |

## 33. Self-Check Questions

**1. How does key backup differ from data backup?**

Key backup recovers keys or key objects; data backup recovers ciphertexts, metadata, and data.

**2. Why must both keys and metadata be backed up?**

Because keys without version mapping, tenant, purpose, and ciphertext dependencies may be unusable.

**3. Does HSM replication replace backups?**

No. Replication and backup have different failure domains, retention, and recovery semantics.

**4. Where should the recovery wrapping key be stored?**

In an independent HSM/security domain or custody domain per approved recovery policy.

**5. Why not store the raw recovery key next to the package?**

If both are captured together, an attacker can recover the protected key.

**6. What information must a manifest contain?**

Backup ID, source/domain, key ID/version, algorithm, purpose, timestamp, compatibility, integrity, and custody reference.

**7. Does a checksum prove authenticity?**

No, if the checksum is not independently protected; an attacker can replace both the package and the checksum.

**8. What does AES-GCM verify in the lab?**

It authenticates the ciphertext and AAD; modifying the package or using the wrong recovery key causes authentication to fail.

**9. Does AES-GCM inherently prevent rollback?**

No. A trusted sequence/checkpoint or state external to the package is required.

**10. Why restore in an isolated environment?**

To verify the key, attributes, policies, and canary before allowing production workloads to use it.

**11. What does a canary operation prove?**

It proves the restored key performs a specific operation on a known test fixture.

**12. Does a successful canary prove all data has been recovered?**

No. Full reconciliation of all dependencies, backup chains, and inventory is required.

**13. Why verify non-extractability after restoration?**

To ensure the key's export permissions were not broadened outside policy.

**14. Can a requester self-approve a recovery?**

No, if policy requires separation of duties; requester and approvers must be independent.

**15. What if the target HSM is a different model?**

Verify vendor compatibility and security domain semantics; never assume backups restore across models.

**16. If the provider times out during restore, should you retry immediately?**

No. Reconcile the operation ID and provider state first.

**17. Why check tenant and purpose?**

To prevent using a restored key for data or workloads outside its scope.

**18. Does RTO count only the restore API duration?**

No. It includes approvals, custody, provisioning, validation, mapping, and cutover.

**19. Does the Java lab prove native HSM restoration?**

No. It only simulates package wrapping and AEAD verification with software test keys.

**20. When is recovery complete?**

When key identity/attributes, dependency mapping, canary, audits, approvals, and service cutover are all verified.

## 34. References

- NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management.
- NIST SP 800-34 Rev. 1 — Contingency Planning Guide for Federal Information Systems.
- NIST SP 800-53 Rev. 5 — Security and Privacy Controls: backup, recovery, access control, separation of duties, and audit.
- NIST SP 800-61 Rev. 3 — Incident Response Recommendations and Considerations for Cybersecurity Risk Management.
- FIPS 140-3 — Security Requirements for Cryptographic Modules.
- PKCS #11 Cryptographic Token Interface Base Specification.
- Java Cryptography Architecture (JCA) Reference Guide — `AES/GCM/NoPadding` and `GCMParameterSpec`.
- Backup/restore, replication, security domain, and key attribute documentation of the deployed HSM/KMS provider.
- Internal policies on key custody, backup retention, recovery quorum, evidence, and disaster recovery.
