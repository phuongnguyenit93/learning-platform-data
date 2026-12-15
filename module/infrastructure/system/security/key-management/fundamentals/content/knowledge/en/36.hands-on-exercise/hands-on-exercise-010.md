# Secure Key Deletion

Secure key deletion is the process of taking a cryptographic key out of service, verifying no valid dependencies remain, executing destruction via an approved mechanism, and preserving evidence to prove the key can no longer be used. Because this operation can render data permanently undecryptable or signatures non-reproducible, it requires tighter controls than an ordinary configuration change.

In this hands-on exercise, you will create a lab-only AES key in a PKCS#12 keystore, encrypt a synthetic data file, create a backup copy, inspect dependencies, retire the key, remove the entry from the primary keystore, and verify that the backup copy retains decryption capability. You will then evaluate handling the backup and distinguish entry removal from zeroization or cryptographic erasure. All technical actions apply strictly to the test keystore and synthetic data inside the lab directory.

A key may only be destroyed once the owner confirms its purpose has ended, consumers have migrated or no longer need the key, retention/legal holds are resolved, backups and replicas have an explicit plan, and authorized approvers grant sign-off. If a key is compromised, containment and replacement may need to happen urgently; do not wait for routine retirement if an attacker can still use the key.

## 1. Exercise Objectives

After this lab, you will be able to:

- Distinguish disable, retire, revoke, schedule deletion, destroy, zeroization, and cryptographic erasure.
- Identify consumers, ciphertexts, wrapped DEKs, backups, replicas, snapshots, and key dependencies.
- Plan migration or rewrapping prior to destroying a key.
- Execute a deletion gate with owner, approvals, retention checks, and dual control.
- Create and inspect a key entry in a lab-only PKCS#12 keystore.
- Prove that deleting an entry from the primary keystore does not delete the key from backup copies.
- Verify the key can no longer be used after destruction and record evidence.
- Explain the limitations of deleting files on a filesystem and the destruction mechanisms in a KMS/HSM.

## 2. Safety Scope and Mandatory Conditions

<badge>Test keys only</badge>

This lab uses only synthetic data and a newly created keystore in a temporary directory. Do not use production keys, customer data, personal private keys, active certificates, real backups, or production HSM partitions.

Before running commands:

1. Create a dedicated directory, e.g., `key-deletion-lab`.
2. Confirm `lab.p12` does not already exist or contain data to keep.
3. Create a dedicated alias `lab-kek`; do not reuse real aliases.
4. Use a new lab password; do not use corporate or personal passwords.
5. Place only synthetic files in the lab directory; do not point commands at real data directories.
6. Read every path carefully before copying, overwriting, or deleting files.

Do not run the commands in this lesson against production keystores, aliases, or directories. Deletion commands in the lab remove only test entries/files created during the exercise.

## 3. Distinguishing States in the Key Lifecycle

The following states are often confused yet have distinct impacts:

| State/Action | Meaning | Key usability |
|---|---|---|
| Active | Key is permitted for use per policy | Can perform granted operations |
| Disabled | Temporarily blocks operations via service mechanism | Material may still exist and can be re-enabled |
| Retired | Not used for new operations; may still be needed for historical decrypt/verify | Often retains read or verify capability per policy |
| Revoked | Revokes permissions or trust status, commonly used for certificates/credentials | Consumers must reject per corresponding semantics |
| Scheduled for deletion | Scheduled for destruction and inside a waiting period | Schedule may still be cancelable per provider/policy |
| Destroyed | Material/object destroyed via supported mechanism | Destroyed key can no longer be used |
| Zeroized | Key material erased from boundary/memory via zeroization mechanism | No material remains in verified boundary |
| Cryptographically erased | Necessary encryption/wrapping key is destroyed so ciphertext cannot be decrypted | Ciphertext remains but no valid decryption path remains |

Disabling is not destroying. Removing an alias does not prove key material was removed from backups, snapshots, or storage media. Retiring also does not necessarily mean every operation is blocked: a decrypt-only key may continue decrypting historical data during retention.

## 4. Exercise Scenario

You are the key custodian for the `training-orders` service. An AES key with alias `lab-kek` was used to encrypt a synthetic file `sample.txt`. The service has moved to a new key and the owner requested retiring the old key. Before deleting, you must verify:

- No workloads are writing new data with the old key.
- Data requiring retention has been migrated or has an approved decryption path.
- No backups/replicas still need the old key outside the retention plan.
- The owner confirmed the purpose has ended.
- Approvals and dependency check evidence exist.
- After deletion, the application can no longer access the old key.

The lab intentionally creates a backup copy to prove that deleting a key from the primary keystore does not eliminate copies. You will observe the backup still decrypting ciphertext, then handle the test backup per lab decisions.

## 5. Secure Key Deletion Workflow

The general workflow should proceed in order:

1. **Identify:** determine key ID, alias, version, owner, purpose, algorithm, and scope.
2. **Inventory:** find all consumers, ciphertexts, wrapped DEKs, backups, replicas, snapshots, archives, and dependencies.
3. **Assess retention:** check data retention, legal holds, audits, historical signatures, and recovery requirements.
4. **Plan migration:** rewrap DEKs, re-encrypt data, or migrate consumers to another key as needed.
5. **Verify migration:** test decrypt/verify on representative data and confirm consumer coverage.
6. **Freeze new use:** prevent creating new data with the old key.
7. **Approve:** owner, security approver, and custodian confirm the deletion gate; use dual control when required by policy.
8. **Disable/retire:** block new operations and monitor dependency errors.
9. **Schedule deletion:** schedule destruction per provider waiting period and cancellation workflow if still allowed.
10. **Destroy:** destroy material/objects via KMS/HSM mechanism or supported zeroization process.
11. **Verify:** check state, accessibility, replicas/backups, and audit evidence.
12. **Close:** update inventory, ticket, evidence, and owner; do not delete audit evidence.

```mermaid
flowchart TD
    A[Identify key and owner] --> B[Inventory all dependencies and copies]
    B --> C{Retention or legal hold?}
    C -->|Yes| D[Keep key under restricted decrypt-only policy]
    C -->|No| E{Migration/recovery verified?}
    E -->|No| F[Stop deletion and remediate]
    E -->|Yes| G[Freeze new use and obtain approval]
    G --> H[Disable or retire key]
    H --> I[Observe dependency errors]
    I --> J{No valid dependency remains?}
    J -->|No| F
    J -->|Yes| K[Schedule deletion / destruction]
    K --> L[Wait required period and re-check]
    L --> M[Destroy using approved mechanism]
    M --> N[Verify and preserve evidence]
```

If a key is compromised, switch to incident response: revoke identities/grants, isolate the key, assess material exposure, and generate a replacement key. Do not continue normal retirement if an attacker can still use the key.

## 6. Deletion Gate: Preconditions Before Deletion

Do not execute destruction until every question below is answered:

| Check group | Question to answer | Evidence |
|---|---|---|
| Ownership | Who is the key owner and who has approval authority? | Inventory, owner attestation, approval ticket |
| Purpose | Is the key still used for encryption, decrypt, signing, MAC, or backup? | Key metadata, application config, usage report |
| Consumers | Which services, jobs, batches, tenants, or partners still call the key? | Dependency map, KMS audit, code/config references |
| Data | Which ciphertexts or wrapped DEKs still depend on the key? | Data inventory, key version report, migration report |
| Backup | Which backups, snapshots, replicas, archives, or exports hold the key? | Backup catalog, storage inventory, restore plan |
| Retention | Are there legal holds, audits, tax, disputes, or retention requirements? | Data retention policy, legal approval |
| Migration | Have rewrap/re-encryption completed and been verified? | Migration report, decrypt/verify tests |
| Recovery | Is the key still needed for disaster recovery or historical data? | DR plan, restore drill, owner sign-off |
| Access | Have grants, IAM roles, aliases, and workload references been revoked/updated? | Policy snapshot, access review, change record |
| Approval | Are destruction approval and separation of duties in place? | Ticket, dual-control record, approver identity |

If any answer is "unknown," the deletion gate status is **BLOCKED**. Missing information must not be treated as zero dependencies.

## 7. Lab Environment Setup

Requirements:

- JDK 17 or higher.
- `keytool` and `javac` in `PATH`.
- An interactive terminal to enter the keystore password.
- A fresh lab directory containing no important data.

Create a dedicated directory and enter it. PowerShell example:

```powershell
New-Item -ItemType Directory -Path .\key-deletion-lab
Set-Location .\key-deletion-lab
```

Create synthetic file `sample.txt` with non-sensitive contents, for example:

```text
LAB ONLY - fake order record
order_id=TEST-0001
customer=Example Customer
amount=10.00
```

Do not put real customer data into the lab. Confirm the current directory is `key-deletion-lab` before proceeding.

## 8. Creating the Test Key in PKCS#12

Use `keytool` to generate an AES-256 secret key with alias `lab-kek`:

```powershell
keytool -genseckey -alias lab-kek -keyalg AES -keysize 256 -storetype PKCS12 -keystore lab.p12
```

Enter the keystore password at the prompt. When `keytool` asks for a separate key password, press Enter to use the same password as the keystore. Do not place passwords directly on the command line because command history/process lists can record them.

List the keystore:

```powershell
keytool -list -v -keystore lab.p12 -storetype PKCS12
```

Confirm alias `lab-kek`, entry type `SecretKeyEntry`, and algorithm `AES`. If `keytool`/JDK does not support this operation, stop the lab and check your JDK; do not substitute a production key or a key file downloaded from an untrusted source.

## 9. Creating the Java Helper for the Lab

Create `KeyDeletionLab.java` with the contents below. The helper supports encrypting/decrypting synthetic data, checking an alias, and deleting an entry from a PKCS#12 keystore. The password is entered via terminal, not passed as an argument.

```java
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import java.io.Console;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.security.Key;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.util.Arrays;

public final class KeyDeletionLab {
    private static final int NONCE_LENGTH = 12;
    private static final int TAG_BITS = 128;
    private static final byte[] AAD =
        "key-deletion-lab:v1".getBytes(StandardCharsets.UTF_8);

    private KeyDeletionLab() {}

    public static void main(String[] args) throws Exception {
        if (args.length < 3) {
            usage();
            return;
        }

        String command = args[0];
        Path storePath = Path.of(args[1]).toAbsolutePath();
        String alias = args[2];
        char[] password = readPassword();

        try {
            KeyStore store = loadStore(storePath, password);
            switch (command) {
                case "verify" -> {
                    requireArgs(args, 3);
                    System.out.println(store.isKeyEntry(alias)
                        ? "KEY_ENTRY_PRESENT" : "KEY_ENTRY_ABSENT");
                }
                case "encrypt" -> {
                    requireArgs(args, 5);
                    SecretKey key = getSecretKey(store, alias, password);
                    encrypt(key, Path.of(args[3]), Path.of(args[4]));
                    System.out.println("ENCRYPTED");
                }
                case "decrypt" -> {
                    requireArgs(args, 5);
                    SecretKey key = getSecretKey(store, alias, password);
                    decrypt(key, Path.of(args[3]), Path.of(args[4]));
                    System.out.println("DECRYPTED");
                }
                case "delete" -> {
                    requireArgs(args, 3);
                    if (!store.isKeyEntry(alias)) {
                        throw new IllegalStateException("Key entry not found");
                    }
                    store.deleteEntry(alias);
                    saveStoreAtomically(store, storePath, password);
                    KeyStore check = loadStore(storePath, password);
                    if (check.isKeyEntry(alias)) {
                        throw new IllegalStateException(
                            "Key entry is still present after save");
                    }
                    System.out.println(
                        "ENTRY_REMOVED_FROM_THIS_KEYSTORE_ONLY");
                }
                default -> usage();
            }
        } finally {
            Arrays.fill(password, '\0');
        }
    }

    private static char[] readPassword() {
        Console console = System.console();
        if (console == null) {
            throw new IllegalStateException(
                "Run from an interactive terminal to enter the password");
        }
        return console.readPassword("PKCS12 password: ");
    }

    private static KeyStore loadStore(Path path, char[] password)
            throws Exception {
        KeyStore store = KeyStore.getInstance("PKCS12");
        try (InputStream input = Files.newInputStream(path)) {
            store.load(input, password);
        }
        return store;
    }

    private static SecretKey getSecretKey(
            KeyStore store, String alias, char[] password) throws Exception {
        Key key = store.getKey(alias, password);
        if (!(key instanceof SecretKey secretKey)
                || !"AES".equalsIgnoreCase(secretKey.getAlgorithm())) {
            throw new IllegalStateException("Expected an AES secret key");
        }
        return secretKey;
    }

    private static void encrypt(
            SecretKey key, Path input, Path output) throws Exception {
        byte[] plaintext = Files.readAllBytes(input);
        byte[] nonce = new byte[NONCE_LENGTH];
        new SecureRandom().nextBytes(nonce);
        try {
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.ENCRYPT_MODE, key,
                new GCMParameterSpec(TAG_BITS, nonce));
            cipher.updateAAD(AAD);
            byte[] ciphertext = cipher.doFinal(plaintext);
            ByteBuffer result = ByteBuffer.allocate(
                nonce.length + ciphertext.length);
            result.put(nonce).put(ciphertext);
            Files.write(output, result.array());
        } finally {
            Arrays.fill(plaintext, (byte) 0);
        }
    }

    private static void decrypt(
            SecretKey key, Path input, Path output) throws Exception {
        byte[] envelope = Files.readAllBytes(input);
        if (envelope.length <= NONCE_LENGTH + TAG_BITS / 8) {
            throw new IllegalArgumentException("Invalid encrypted file");
        }
        byte[] nonce = Arrays.copyOfRange(envelope, 0, NONCE_LENGTH);
        byte[] ciphertext = Arrays.copyOfRange(
            envelope, NONCE_LENGTH, envelope.length);
        byte[] plaintext = null;
        try {
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.DECRYPT_MODE, key,
                new GCMParameterSpec(TAG_BITS, nonce));
            cipher.updateAAD(AAD);
            plaintext = cipher.doFinal(ciphertext);
            Files.write(output, plaintext);
        } finally {
            if (plaintext != null) {
                Arrays.fill(plaintext, (byte) 0);
            }
            Arrays.fill(envelope, (byte) 0);
            Arrays.fill(ciphertext, (byte) 0);
        }
    }

    private static void saveStoreAtomically(
            KeyStore store, Path path, char[] password) throws Exception {
        Path temporary = Files.createTempFile(
            path.getParent(), "keystore-update-", ".tmp");
        try {
            try (OutputStream output = Files.newOutputStream(temporary)) {
                store.store(output, password);
            }
            try {
                Files.move(temporary, path,
                    StandardCopyOption.ATOMIC_MOVE,
                    StandardCopyOption.REPLACE_EXISTING);
            } catch (AtomicMoveNotSupportedException unsupported) {
                Files.move(temporary, path,
                    StandardCopyOption.REPLACE_EXISTING);
            }
        } finally {
            Files.deleteIfExists(temporary);
        }
    }

    private static void requireArgs(String[] args, int expected) {
        if (args.length != expected) {
            usage();
            throw new IllegalArgumentException("Wrong number of arguments");
        }
    }

    private static void usage() {
        System.err.println("Usage:");
        System.err.println("  verify <store.p12> <alias>");
        System.err.println("  encrypt <store.p12> <alias> <input> <output>");
        System.err.println("  decrypt <store.p12> <alias> <input> <output>");
        System.err.println("  delete <store.p12> <alias>");
    }
}
```

This helper is for lab use, not a production KMS/HSM administration tool. `delete` only removes the entry from the specified PKCS#12 file and rewrites the keystore; the program's output message intentionally states that scope clearly. It does not locate or delete backups, snapshots, filesystem copies, key caches, or copies in other processes' memory. Rewriting the keystore also does not prove that old bytes were zeroized from the storage device.

## 10. Compiling the Helper

Run in the terminal inside the lab directory:

```powershell
javac KeyDeletionLab.java
```

If compilation fails, check `java -version` and `javac -version`. The lesson uses Java 17 syntax for `instanceof` pattern matching and switch arrows. Do not proceed with a helper that has not compiled successfully.

## 11. Creating Ciphertext and Verifying the Active Key

Encrypt the synthetic file:

```powershell
java KeyDeletionLab encrypt lab.p12 lab-kek sample.txt sample.enc
```

Test decryption:

```powershell
java KeyDeletionLab decrypt lab.p12 lab-kek sample.enc recovered.txt
```

Compare `sample.txt` and `recovered.txt`; contents must match. Check the alias:

```powershell
java KeyDeletionLab verify lab.p12 lab-kek
```

Expected output is `KEY_ENTRY_PRESENT`. If encryption/decryption fails, stop the lab and fix the root cause before practicing deletion.

AES-GCM provides confidentiality and integrity. The helper writes the 12-byte nonce at the start of the file, followed by the ciphertext with authentication tag. Fixed AAD in the lab is illustrative only; production must bind context with trusted metadata such as tenant, object ID, and purpose.

## 12. Creating a Backup to Observe Dependencies

Create a copy of the test keystore:

```powershell
Copy-Item -LiteralPath .\lab.p12 -Destination .\lab-backup.p12
```

Verify the backup has the alias:

```powershell
java KeyDeletionLab verify lab-backup.p12 lab-kek
```

Output must be `KEY_ENTRY_PRESENT`. Decrypt using the backup:

```powershell
java KeyDeletionLab decrypt lab-backup.p12 lab-kek sample.enc recovered-from-backup.txt
```

Compare `recovered-from-backup.txt` with `sample.txt`. The backup still decrypts the data because it still holds the same key material. This is a critical checkpoint: deleting a key from the primary keystore does not mean the key is destroyed if a backup still retains it.

In real systems, backups may reside in backup vaults, snapshots, object versions, replicas, offline media, or encrypted exports. Compile a list of every copy and determine the retention/destruction policy for each type.

In the lab, the primary entry is deleted in a later step solely to observe one copy being removed while the backup remains. Because `lab-backup.p12` still holds the key and `sample.enc` still depends on it, the deletion gate for **final destruction** remains BLOCKED. Do not treat deleting the primary entry as completing key destruction.

## 13. Compiling a Dependency Inventory Before Retiring

Create an inventory table for the key in this scenario:

| Dependency | Lab value | Item to verify |
|---|---|---|
| Key alias | `lab-kek` | Right alias and right keystore |
| Key type | AES-256 secret key | Matches lab purpose |
| Primary store | `lab.p12` | Entry exists prior to deletion |
| Backup copy | `lab-backup.p12` | Entry still exists and is usable |
| Ciphertext | `sample.enc` | Created using `lab-kek` |
| Consumer | Java helper | No other consumers remain |
| Plaintext test | `sample.txt` | Synthetic data only |
| Retention/legal hold | Not applicable for lab | Explicitly documented |
| Owner/approval | Lab participant | Applies within sandbox only |

In production, inventory must extend to applications, batch jobs, tenants, databases, object storage, backups, archives, disaster recovery, certificate/signature validation, HMAC verification, key caches, environment variables, configs, secret stores, and vendor integrations. Look even for rarely active consumers or jobs that only run quarterly/annually.

## 14. Freezing New Use and Retiring the Key

Before destroying a real key, stop new data creation with that key. Policies can be updated to block `Encrypt`/`GenerateDataKey` while still permitting `Decrypt` during migration. For signing keys, stop new signing while keeping public keys/certificates to verify old signatures. For HMAC keys, determine whether historical messages still need verification.

Retirement should not be performed merely by renaming an alias. Update key state/inventory, consumer configs, monitoring, and policies. Watch access logs after retirement for workloads still calling the key; an unexpected operation may reveal an overlooked dependency.

In the lab, record a hypothetical status:

```yaml
key_id: lab-kek
purpose: encrypt-lab-file
state: RETIRED
new_encryption_allowed: false
historical_decryption_required: true
dependencies:
  - sample.enc
  - lab-backup.p12
owner: lab-operator
approval: LAB-ONLY
```

This is a note manifest for the exercise, not a KMS configuration. Proceed only once you understand that the backup remains a dependency capable of decrypting.

## 15. Migration Prior to Destruction

If data still requires access, choose the proper migration path:

| Situation | Common action | What to verify |
|---|---|---|
| Old KEK still safe, DEK still valid | Rewrap DEK with new KEK | New wrapped DEK unwraps and metadata is updated |
| DEK replaced per policy | Re-encrypt payload with new DEK | New ciphertext decrypts/AEAD verifies successfully |
| Signing key reaches cryptoperiod | Generate new key pair/certificate | Consumers trust new key; old public key retained for historical verify |
| HMAC key expired | Transition producers/consumers in phases | Historical messages still verify per policy |
| Key compromise | Contain, replace, revoke, and assess exposed data | Rewrapping alone does not remediate an exposed DEK |
| No longer needed to keep data | Destroy per retention/destruction policy | Legal holds and backups have been handled |

Do not destroy a key before migration verification finishes. With envelope encryption, rewrapping DEKs with a new KEK does not require re-encrypting payloads if the DEK remains safe; however, if the DEK was compromised, a new DEK must be created and data re-encrypted.

## 16. Approvals and Separation of Duties

Before deletion, obtain approvals per policy. A workflow may split roles:

| Role | Responsibility |
|---|---|
| Key owner | Confirms purpose ended and dependencies are handled |
| Data owner | Confirms retention, legal holds, and data accessibility |
| Security approver | Assesses risk, scope, and recovery plans |
| Key custodian/operator | Executes disable/schedule/destroy per approval |
| Independent reviewer | Checks evidence and confirms exact key/version |
| Auditor/SOC | Preserves audits and monitors abnormal events |

The deletion requester should not self-approve and execute the entire sensitive operation if policy requires dual control. HSM recovery/destruction may require M-of-N custodians or a recorded ceremony. Do not share PINs, passwords, or recovery shares via email/chat/tickets.

## 17. Deleting the Entry from the Primary Keystore

Perform this step only after confirming the lab's goal is to remove the entry from the primary store to observe the remaining backup. This is not final destruction; the deletion gate for final destruction remains BLOCKED while `lab-backup.p12` still holds the key. The command below affects only `lab.p12` in the test directory:

```powershell
java KeyDeletionLab delete lab.p12 lab-kek
```

The program prompts for the password, deletes the alias from the keystore, saves the new keystore, and reads it back to confirm the entry is gone. Expected output:

```text
ENTRY_REMOVED_FROM_THIS_KEYSTORE_ONLY
```

Verify again:

```powershell
java KeyDeletionLab verify lab.p12 lab-kek
```

Expected output is `KEY_ENTRY_ABSENT`. You can run `keytool -list -keystore lab.p12 -storetype PKCS12` to confirm the alias is gone from the primary store.

## 18. Proving the Backup Still Retains the Key

After deleting the entry from primary, try decrypting with primary:

```powershell
java KeyDeletionLab decrypt lab.p12 lab-kek sample.enc should-fail.txt
```

The command must fail because the alias is gone. Then try with the backup:

```powershell
java KeyDeletionLab decrypt lab-backup.p12 lab-kek sample.enc recovered-from-backup.txt
```

The backup command still succeeds because `lab-backup.p12` holds the key entry. If you can decrypt using the backup, you have proven that deleting the primary entry did not destroy the key across all copies.

In production, never delete a backup merely to make a test pass. You must determine whether the backup must be kept per retention, legal hold, recovery, or audit policies. If it must be kept, protect it with access restrictions, inventory, and a destruction deadline; if no longer needed, handle it via a separate backup destruction workflow.

## 19. Handling the Test Backup and Cleanup

In the sandbox, once you have observed the backup still decrypting, you may delete the lab files when no longer needed:

```powershell
Remove-Item -LiteralPath .\lab-backup.p12
Remove-Item -LiteralPath .\lab.p12
Remove-Item -LiteralPath .\sample.enc
Remove-Item -LiteralPath .\sample.txt
Remove-Item -LiteralPath .\KeyDeletionLab.java
Remove-Item -LiteralPath .\KeyDeletionLab.class -ErrorAction SilentlyContinue
Remove-Item -LiteralPath .\recovered.txt -ErrorAction SilentlyContinue
Remove-Item -LiteralPath .\recovered-from-backup.txt -ErrorAction SilentlyContinue
```

Run these commands only when the terminal is inside the exact `key-deletion-lab` directory and you have verified all files were created by the lab itself. Do not run these commands on real backups or keystores.

Deleting files with `Remove-Item` or `rm` does not guarantee secure erasure. Filesystem journals, snapshots, SSD wear-leveling, cloud versioning, backup agents, or storage replication can preserve copies. Lab cleanup is solely for tidying the workspace, not proving zeroization.

## 20. Zeroization and Cryptographic Erasure

**Zeroization** is removing key material from memory or a storage boundary using a designed and verified method. In an HSM, this may be performed by the module per security policy. In a managed runtime, overwriting a byte array is only best-effort because garbage collectors, JIT compilers, or libraries may create copies.

**Cryptographic erasure** is rendering encrypted data undecryptable by destroying the key required to decrypt it. For example, if each dataset has its own DEK and the DEK is wrapped by a dedicated KEK, destroying that KEK can render the wrapped DEKs unwrappable. However, this holds true only if no copies of the KEK, plaintext DEKs, recovery keys, or alternate decryption paths remain.

| Method | What is removed | Limitations |
|---|---|---|
| Deleting alias | Reference/entry in a single keystore | Backups or key copies may remain intact |
| Deleting keystore file | A single file in the filesystem | Snapshots, journals, backups, and old blocks may remain |
| HSM zeroization | Material within HSM boundary via verified mechanism | Must verify all replicas/backups/security domains |
| KMS destroy | Key object/material per provider semantics | May have waiting periods and per-version/replica scope |
| Crypto erasure | Encryption/wrapping key making data undecryptable | True only if all key copies and plaintext keys are gone |

Never destroy a shared KEK while other DEKs or datasets still depend on it. Before cryptographic erasure, determine the exact blast radius, backups, wrapped keys, replicas, and legal retention.

## 21. Deleting Keys in Real KMS/HSM Systems

Specific steps depend on the vendor, key type, and module. A workflow typically has these states:

1. Disable or block new operations.
2. Retire the key from consumers and transition to decrypt-only if needed.
3. Schedule deletion per the provider's waiting period.
4. During the waiting period, re-verify dependencies, backups, approvals, and incident status.
5. Cancel the schedule if a valid dependency or bad approval is discovered and the provider still allows it.
6. Once the waiting period expires, the provider executes destruction per service semantics.
7. Verify key state, replicas, audits, and destruction evidence.

Do not assume every KMS has the same waiting period, states, or cancellation capability. Do not reuse commands from one cloud provider for another. For HSMs, key object deletion, partition procedures, backup-set handling, or a zeroization ceremony may be required; execute per security policy and approved guidance.

## 22. Post-Destruction Verification

After destruction, verify from multiple independent sources:

- Key state in KMS/HSM reports destroyed/deleted per service semantics.
- Key ID/version can no longer execute permitted operations.
- Aliases and application references have been retired or properly pointed to new keys.
- No workloads call the old key within an appropriate monitoring window.
- Replicas and backups are handled per retention/destruction plan.
- KMS/HSM audits contain disable, schedule, cancel (if any), and final destruction events.
- Inventory marks destroyed with timestamp, approver, and evidence reference.
- Restore tests or consumer tests no longer depend on the destroyed key.
- Evidence is stored in an audit repository with access control and integrity.

Do not attempt brute-force guessing or trying to recover destroyed material. The goal is to verify state and dependencies through APIs, audits, inventory, and approved tests.

## 23. Evidence to Preserve

An evidence pack for a deletion may include:

| Evidence | Contents |
|---|---|
| Deletion request | Key ID/version, purpose, reason, requester, and timestamp |
| Owner attestation | Confirmation purpose ended and dependencies handled |
| Dependency report | Reviewed consumers, ciphertexts, backups, replicas, and archives |
| Retention/legal review | Conclusions on retention, legal holds, and data owner approval |
| Migration validation | Rewrap/re-encryption/decrypt/verify tests and consumer coverage |
| Approval | Security approvers, dual control, and change reference |
| Execution audit | Actor, action, key ID/version, request ID, timestamp, and result |
| Destruction evidence | KMS/HSM final state, provider evidence, or zeroization record |
| Post-check | Alias/reference, backup/replica status, monitoring, and inventory update |
| Closure | Owner confirmation, residual risk, and ticket closure |

Do not store raw keys, passwords, PINs, recovery shares, plaintext DEKs, or private keys in the evidence pack. Evidence proves the process and state without needing to contain secret material.

## 24. Test Matrix

| Test case | Action | Expected result |
|---|---|---|
| Key active | Encrypt/decrypt by alias | Succeeds |
| Primary backup | Copy keystore and check alias | Backup has key entry |
| Retire | Block new encryption in policy/workflow | No new ciphertexts created with old key |
| Dependency remains | Attempt delete while needed backups/ciphertexts remain | Deletion gate BLOCKED |
| Approval missing | No approval record | Destruction must not execute |
| Delete primary entry | Remove alias from `lab.p12` | Primary reports `KEY_ENTRY_ABSENT` |
| Decrypt with primary | Use primary after deletion | Fails due to missing key entry |
| Decrypt with backup | Use `lab-backup.p12` | Succeeds, proving copy retains key |
| Backup disposition | Handle backup per lab/retention decision | Clear evidence and status |
| KMS waiting period | Schedule deletion in test environment | Observable/cancelable per provider semantics |
| HSM zeroization | Drill on test partition | Ceremony/evidence and verified module state |
| Post-destruction | Reconcile inventory/audit/consumers | No valid dependencies remain or exception documented |

## 25. Common Pitfalls

- **Deleting an alias and claiming the key is destroyed:** material may remain in backups.
- **Not inventorying consumers:** rarely running batch jobs can fail after deletion.
- **Not checking legal holds:** data requiring retention can become inaccessible.
- **Destroying KEK before rewrapping DEKs:** ciphertexts become undecryptable.
- **Rewrapping compromised DEKs:** attacker still has the old DEK.
- **Not freezing new use:** workloads keep creating ciphertexts dependent on the soon-to-be-destroyed key.
- **Not observing after disabling:** misses periodic consumers.
- **Deleting backups too early:** loses valid recovery capability.
- **Keeping uncontrolled backups:** the key can still be used after primary deletion.
- **Misunderstanding waiting periods:** confusing scheduled deletion with final destruction.
- **Not handling replicas:** the key remains in another region or HSM domain.
- **Using filesystem delete as proof of zeroization:** ignores snapshots/journals/wear-leveling.
- **Not distinguishing key types:** signing, HMAC, and decryption keys have different historical dependencies.
- **Lacking dual control:** a single person could accidentally destroy critical keys.
- **Deleting audit evidence:** loses proof of who performed destruction.

## 26. Extension Exercises

### Exercise A: Key Still Has Dependencies

Suppose inventory discovers a batch job that runs only at month-end and still uses the old key to decrypt archives. Identify which deletion gates are BLOCKED, who needs to confirm, and how to transition the job to the new key while keeping historical archives readable.

### Exercise B: KEK and DEK

One KEK protects 10,000 wrapped DEKs. Design a process to rewrap to a new KEK, verify coverage, and determine safe conditions to destroy the old KEK. If one DEK was exposed, explain why rewrapping is insufficient.

### Exercise C: Signing Key

A signing key reaches its cryptoperiod, yet old signatures must be verifiable for 7 years. Describe which parts must be retired/destroyed, which parts must be kept (public key/certificate, timestamp, validation evidence), and how consumers verify historical signatures.

### Exercise D: Forgotten Backup

The primary KMS key is scheduled for deletion, yet a backup vault still holds key recovery material. Design an inventory, approval, and destruction plan for the backup; state how to handle it if the backup is under legal hold.

## 27. Completion Criteria

The lab is considered complete when you can demonstrate and prove:

- [ ] Created a test-only AES key in PKCS#12.
- [ ] Successfully encrypted and decrypted a synthetic data file.
- [ ] Created a backup copy and confirmed the backup contains the key entry.
- [ ] Compiled a dependency inventory for primary, backup, and ciphertext.
- [ ] Explained the deletion gate and `BLOCKED` conditions.
- [ ] Deleted the entry from the primary keystore and verified the alias is gone.
- [ ] Proved the backup still decrypts after the primary entry is deleted.
- [ ] Distinguished entry deletion, file deletion, zeroization, and cryptographic erasure.
- [ ] Explained how to handle KMS waiting periods, HSM quorum, and backup retention.
- [ ] Stated the evidence to preserve and why secrets are omitted from audits.

## 28. Self-Check Questions

1. Why does disabling a key not mean destroying the key?
2. How does retiring differ from revoking and scheduling deletion?
3. Why must owner, purpose, and dependencies be identified before deletion?
4. Which types of backups/replicas might still hold key material?
5. When is rewrapping a DEK needed vs. re-encrypting data?
6. Why must a KEK not be destroyed while wrapped DEKs still need to be used?
7. If a DEK is compromised, does rewrapping with a new KEK resolve it?
8. Why freeze new use before retiring a key?
9. Under what conditions must the deletion gate be `BLOCKED`?
10. How do dual control and separation of duties protect destruction operations?
11. Why does deleting an alias from PKCS#12 not prove zeroization?
12. How do filesystem snapshots and SSD wear-leveling affect secure deletion?
13. Which key copies must cryptographic erasure ensure are gone?
14. What do KMS waiting periods and cancel windows depend on?
15. What evidence and ceremony does HSM zeroization require?
16. Why might a signing key need to keep its public certificate after the private key is destroyed?
17. Which events need to be stored in the deletion audit trail?
18. How do you verify no consumers are still using a key after destruction?
19. When must backups be kept due to legal hold or retention?
20. What criteria allow an owner to close a deletion ticket?

Secure key deletion is an evidence-backed lifecycle decision, not a single delete command. Only after inventorying every dependency, completing migration, checking retention, obtaining independent approvals, handling backups/replicas, and verifying the final state can an organization conclude a key has been retired or destroyed within proper scope. The lab shows that deleting an entry changes only one keystore; proving a key can no longer be used requires managing every copy and using the system's proper zeroization or cryptographic erasure mechanisms.
