# Test key storage

Test key storage is the process of testing how a system stores, protects, retrieves, persists, and recovers cryptographic keys throughout their lifecycle. Testing scope may include Java KeyStore on the filesystem, platform secret stores, KMS, or HSM. The goal is to prove that key material is accessible only to authorized principals, is protected from unauthorized disclosure or modification, remains usable after restart/restore, and is handled properly upon disable, rotate, or revoke.

In the SECURITY_KEY_MANAGEMENT_FUNDAMENTALS module, key storage testing connects the concepts of key storage, access control, backup/recovery, KMS/HSM, and audit. A KeyStore file that opens successfully is not enough to prove the storage system is secure. Confidentiality, integrity, authorization, persistence, recovery, and error handling must all be tested.

## 1. Objectives of key storage testing

Cryptographic keys are typically high-value assets. If a private key, secret key, or key-encryption key is exposed, an attacker can decrypt data, forge signatures, or escalate access. If a key is lost or unrecoverable, encrypted data may become unusable.

Key storage testing must answer:

- Is the key stored in the approved location and approved format?
- Is key material protected on disk, in backups, and in transit to storage?
- Can only authorized workloads or operators access the key?
- Are unauthorized parties denied when reading, exporting, modifying, or deleting the key?
- Does storage detect tampering or corruption?
- Does the key remain accessible after restart, failover, and restore?
- Do rotation, disable, revoke, and destroy produce the expected states?
- Do audit logs record operations without exposing key material?

## 2. Distinguishing key storage models

Storage models have different security boundaries and testing approaches:

| Model | Stored material | What to test |
|---|---|---|
| Java KeyStore file | Private key, secret key, or trusted certificate depending on provider/format | Password protection, file permissions, integrity, backup, and loadability |
| OS keystore / platform keystore | Key objects managed by the OS or platform | Per-user/process permissions, isolation, lifecycle, and export API |
| KMS | Key material or key operations managed by the service | IAM/key policy, API authorization, audit, versioning, availability, and recovery |
| HSM | Key objects inside a protected device or partition | Non-extractability, object attributes, login, role separation, backup/restore, and audit |
| Secret manager | Passwords, tokens, or secrets; may use KMS for encryption at rest | Workload authorization, encryption at rest, versioning, rotation, and access logs |

Do not use the same test suite for every storage type. For example, checking file permissions does not prove an HSM prevents private key export; conversely, checking HSM object attributes does not prove application backup files are protected.

## 3. Layers to test

A comprehensive testing strategy can be divided into layers:

1. **Confidentiality:** key material does not appear in unexpected files, logs, dumps, or backups.
2. **Integrity:** tampered KeyStore data or key metadata must be detected.
3. **Authentication and authorization:** only authorized principals can load, read, use, or administer keys.
4. **Persistence:** keys persist and remain usable after application shutdown, restart, or reconnect.
5. **Recovery:** backups can be restored following proper procedures and approval permissions.
6. **Lifecycle:** rotation, disable, revoke, and destroy produce the right states.
7. **Auditability:** sensitive operations are recorded with actor, resource, action, and outcome.
8. **Resilience:** the system handles storage, KMS, or HSM unavailability properly.

~~~mermaid
flowchart TD
    A[Test key storage] --> B[Confidentiality]
    A --> C[Integrity]
    A --> D[Access control]
    A --> E[Persistence]
    A --> F[Backup and recovery]
    A --> G[Lifecycle]
    A --> H[Audit and resilience]
    B --> I[Evidence and test result]
    C --> I
    D --> I
    E --> I
    F --> I
    G --> I
    H --> I
~~~

## 4. Testing Java KeyStore on the filesystem

The Java KeyStore API provides the java.security.KeyStore class to interact with keystores by keystore type and provider. For new applications, PKCS12 is typically the right choice due to standardization and interoperability. JKS is a legacy Java format; only continue using it when specific compatibility requirements exist.

Basic tests for a KeyStore file:

- Create a new keystore and save it to a temporary test location.
- Reload it with the correct store password.
- Verify the expected alias, entry type, and certificate/key metadata.
- Load with an incorrect password and verify the operation fails.
- Attempt to read a key entry with an incorrect entry password.
- Modify a copy of the file and verify that integrity/load errors are detected.
- Check filesystem permissions so out-of-scope users/processes cannot read or write the file.

Do not use a production keystore in unit tests. Create dedicated test keys and stores, save them in a temporary directory, and delete them after tests complete as supported by the operating system.

## 5. Example: testing storing and loading a secret key with PKCS12

The example below illustrates the lifecycle of storing and reading an AES key in PKCS12. Support for storing SecretKeyEntry depends on the JDK and provider; if the provider does not support it, tests must record that capability and use a supported entry type, such as PrivateKeyEntry with a certificate chain in the test fixture.

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.Key;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public class KeyStoreStorageTestExample {
    public static void main(String[] args) throws Exception {
        char[] storePassword = loadTestPassword();
        char[] entryPassword = loadTestPassword();
        Path file = Files.createTempFile("keystore-test-", ".p12");

        try {
            KeyGenerator generator = KeyGenerator.getInstance("AES");
            generator.init(256);
            SecretKey originalKey = generator.generateKey();

            KeyStore store = KeyStore.getInstance("PKCS12");
            store.load(null, storePassword);
            store.setEntry(
                    "test-data-key",
                    new KeyStore.SecretKeyEntry(originalKey),
                    new KeyStore.PasswordProtection(entryPassword));

            try (var output = Files.newOutputStream(file)) {
                store.store(output, storePassword);
            }

            KeyStore loaded = KeyStore.getInstance("PKCS12");
            try (var input = Files.newInputStream(file)) {
                loaded.load(input, storePassword);
            }

            if (!loaded.isKeyEntry("test-data-key")) {
                throw new AssertionError("Key entry is missing");
            }

            Key recovered = loaded.getKey("test-data-key", entryPassword);
            if (!(recovered instanceof SecretKey recoveredKey)) {
                throw new AssertionError("Unexpected key entry type");
            }

            byte[] nonce = new byte[12];
            new SecureRandom().nextBytes(nonce);
            byte[] plaintext = "storage round-trip".getBytes(
                    java.nio.charset.StandardCharsets.UTF_8);

            Cipher encryptor = Cipher.getInstance("AES/GCM/NoPadding");
            encryptor.init(
                    Cipher.ENCRYPT_MODE,
                    recoveredKey,
                    new GCMParameterSpec(128, nonce));
            byte[] ciphertext = encryptor.doFinal(plaintext);

            Cipher decryptor = Cipher.getInstance("AES/GCM/NoPadding");
            decryptor.init(
                    Cipher.DECRYPT_MODE,
                    originalKey,
                    new GCMParameterSpec(128, nonce));
            byte[] recoveredPlaintext = decryptor.doFinal(ciphertext);

            if (!Arrays.equals(plaintext, recoveredPlaintext)) {
                throw new AssertionError("Key storage round-trip failed");
            }
        } finally {
            Arrays.fill(storePassword, '\0');
            Arrays.fill(entryPassword, '\0');
            Files.deleteIfExists(file);
        }
    }

    private static char[] loadTestPassword() {
        // Test fixture only. Production secrets must come from a protected source.
        return "test-only-password-change-me".toCharArray();
    }
}
~~~

This is an illustrative example, not a production password management pattern. Tests should use randomized password fixtures or test secrets provisioned from the test environment, not hardcoded real passwords. The snippet compares behavior via encryption/decryption; it does not print key bytes. In real tests, ensure temporary files are closed/deleted even if assertions fail, and verify that the provider in use is the intended PKCS12 type.

If tests run on a Java version that does not support pattern matching for instanceof, replace it with a type check and cast compatible with that Java syntax. Using var in the example requires Java 10 or later.

## 6. Testing passwords, integrity, and tampering

For file-backed keystores, include negative tests:

| Test case | Action | Expected outcome |
|---|---|---|
| Correct store password | Load file with right password | Load succeeds |
| Wrong store password | Load file with wrong password | Load fails |
| Wrong entry password | Retrieve private/secret key with wrong password | Key cannot be retrieved |
| Truncated file | Remove bytes from a copy of the file | Load fails or reports invalid format |
| Modified file | Change bytes in a copy | Integrity check/load detects error if format/provider protects that content |
| Non-existent alias | Retrieve missing alias | Returns not found or error per API |
| Wrong entry type | Read certificate entry as key entry | Application handles entry type properly, does not misuse it |

Do not assert exact exception message strings because messages may vary across JDKs/providers. Verify the error type or failure outcome according to the API contract. Only manipulate test copies of files; never directly modify keystores currently used by a service.

Keystore passwords may be used to protect contents and/or verify integrity depending on the format/provider. Do not infer protection strength merely because a file loads when a password is supplied. Know the actual PBE/MAC algorithms and parameters used by the provider, as well as password limitations.

## 7. Testing filesystem permissions and file security

Keystore files must be protected like key material. Tests must verify:

- The file is owned by the right user/service account.
- Only the owner or approved group has read permissions.
- Only administrative processes or rotation workflows are permitted to write/delete.
- The parent directory does not allow other users to replace the file via symlinks or spoofed files.
- Temporary files, copies, backups, and crash dumps do not expose the keystore.
- Permissions are not broadened after deployment, restore, or copying to another host.

On Linux, permissions such as 0600 for the file and 0700 for a dedicated directory may be a starting point, but owner/group, ACLs, SELinux/AppArmor, container volumes, and filesystems must also be considered. On Windows, check NTFS ACLs, inherited permissions, service identities, and backup agent access rights.

Do not check permissions only immediately after file creation. Check them after deployment, rotation, restore, and ownership changes as well. Good file permissions do not protect a key if the password sits in the same directory or in logs.

## 8. Testing KMS storage and API access

With KMS, key material is typically managed by the service; the application interacts via API rather than reading key files. Testing should focus on policies and API behavior:

- Valid principals can perform the right actions on the right keys.
- Invalid principals are denied.
- Decrypt permission does not automatically imply administration or key export permissions.
- Key policies, IAM policies, grants, and conditions are enforced as expected.
- Key version/rotation metadata is returned or accurately bound to ciphertext.
- Disabling/revoking a key causes new operations to be denied per service semantics.
- Audit logs record principal, action, key ID, request ID, and outcome.
- Throttling, timeouts, and service errors do not cause the application to switch to a weaker key or provider.

KMS tests should use dedicated test accounts/projects and keys. Using production keys to test deny, disable, schedule deletion, or policy changes can cause unintended outages.

### Testing envelope encryption

If the application uses envelope encryption, test both DEK and KEK:

1. Request KMS to generate a data key.
2. Verify the application receives the plaintext DEK and encrypted DEK per the API contract.
3. Encrypt data using the plaintext DEK.
4. Store the ciphertext and encrypted DEK; do not store the plaintext DEK.
5. Clear the plaintext DEK copy from application memory as supported by the runtime.
6. Read back the encrypted DEK and request KMS to decrypt it using an authorized principal.
7. Verify that a principal without Decrypt permission is denied.

Do not write the plaintext DEK to logs, test output files, or assertion messages. If a test must inspect the DEK, check it only in memory and avoid outputting bytes into reports.

## 9. Testing HSM and non-extractability

With an HSM, a key requirement is that sensitive key objects cannot be exported outside the hardware boundary. Tests must confirm:

- The key is created in or imported into the right device/partition/token.
- Key object attributes such as CKA_SENSITIVE and CKA_EXTRACTABLE are set per policy.
- Principals/clients cannot export the key using supported APIs.
- Sign, Decrypt, Derive, or Wrap operations only work with granted permissions.
- Client logout, restart, or reconnect does not cause key objects to disappear unexpectedly.
- Backup/restore follows HSM procedures and quorum/approval mechanisms.
- Audit logs record login, object access, operations, and attribute changes.

With the Java PKCS#11 provider, KeyStore type PKCS11 can be used to access objects on a token depending on the provider and configuration. Loading, login, and PIN parameters depend on the implementation. Do not assume all HSMs/providers support the same API or the same key object types.

PrivateKey.getEncoded() returning null is a possible indicator of a non-exportable private key, but by itself it does not prove non-extractability. Inspect object attributes on the HSM and test export operations in vendor-supported ways within a test environment. Do not attempt to export production keys to prove policy.

## 10. Testing backup and restore

Key storage backups must be tested as a complete recovery procedure, not merely confirming that a backup file exists:

- Backups are encrypted and read permissions are restricted.
- Backups include integrity checks and metadata required for recovery.
- Backup copies are stored in policy-compliant locations/regions.
- Separation of duties exists between backup creator, approver, and restorer.
- The restore process requires appropriate credentials/quorum.
- Restore into an isolated environment and verify that the key works properly.
- Test decrypting sample data encrypted before the backup.
- Record actor, timestamp, backup source, key version, and restore result.

With an HSM, backup may be a device backup or key wrapping via a vendor-specific mechanism; it is not always a copyable file. With KMS-managed keys, exporting/backing up key material may be restricted or managed by the provider. Test supported recovery mechanisms; do not try to extract key material outside the design.

Define RPO/RTO for key storage and test recovery under conditions of lost region, lost token, lost file, or lost administrative credentials. If encrypted data depends on a key without a recoverable copy, backing up ciphertext alone does not guarantee recoverability.

## 11. Testing rotation, disable, revoke, and destroy

Key storage must be tested across lifecycle states:

| Operation | Check |
|---|---|
| Create/import | Does the key have the right algorithm, size, usage, owner, and storage location? |
| Activate/enable | Can authorized principals use the key? |
| Rotate | Is a new version created, metadata updated, and can readers handle old data? |
| Disable | Are new operations denied per policy while old data/metadata are preserved? |
| Revoke grant/permission | Does the old principal lose access after an appropriate propagation/session window? |
| Schedule deletion | Do waiting period, notifications, and cancel-deletion permissions work properly? |
| Destroy | Is the key unusable after destruction; does the operation have approval/audit? |

Do not use destroy in shared tests on keys needed by other test cases. Create dedicated keys for lifecycle tests and confirm there is no dependent data/backup before executing irreversible actions.

## 12. Testing atomicity and fault tolerance

When saving a KeyStore file, the application might terminate mid-write. Writing directly over an active file can truncate or corrupt it. A common pattern is writing to a temporary file on the same filesystem, flushing data, and then replacing the target file using an atomic move if supported by the platform.

Tests should simulate:

- Process termination before writing completes.
- Process termination after writing the temporary file but before renaming.
- Disk full or permission denied errors.
- File locked or concurrently updated by another process.
- KMS/HSM timeout, throttling, or connection loss.
- Provider unavailable or token not logged in.

After every failure, the system must preserve the previous valid keystore or report a clear error; never allow an empty/incomplete file to be treated as a valid keystore. With multiple writers, use application-level locking or synchronization; do not assume KeyStore objects or file storage are inherently concurrency-safe.

## 13. Recommended test case matrix

| Category | Test case | Expected outcome |
|---|---|---|
| Load/store | Create, save, close, and reload | Entries and metadata remain intact |
| Password | Wrong store/entry password | Fails, no fallback |
| Integrity | Modified or truncated file | Error detected, key not used |
| Authorization | Valid/invalid principal | Allow within scope, deny outside scope |
| Non-extractability | Attempt to export HSM key | Key material cannot be obtained |
| Persistence | App restart or token reconnect | Key remains accessible per policy |
| Backup | Restore from backup | Recovered and works with test data |
| Rotation | Create new version and read old data | Old/new data handled properly |
| Revocation | Revoke grant or disable key | New operations denied per policy |
| Audit | Perform sensitive operation | Event has actor, action, resource, outcome |
| Resilience | Timeout, disk full, provider unavailable | Fail safe, valid stored copy uncorrupted |
| Leakage | Scan logs, artifacts, and test output | No key bytes, passwords, or tokens |

## 14. Organizing tests in CI/CD

Separate tests by infrastructure dependency level:

- **Unit test:** verify alias/version selection logic, metadata handling, validation, and error handling using a test keystore.
- **Integration test:** verify KeyStore provider, file permissions, KMS sandbox, or HSM test partition.
- **Security test:** verify negative authorization, non-extractability, tampering, secret leakage, and audit.
- **Recovery test:** restore from backup in an isolated environment and verify sample data.
- **Operational test:** rotation, disable, revoke, failover, and timeout handling per operational procedures.

Do not run destructive operations or production policy changes in routine pipelines. Use dedicated test keys/accounts, automatically clean up cleanable resources, and retain secret-free evidence. CI logs should only record aliases, publicly permitted key IDs, provider name/version, and test results.

HSM- or KMS-dependent tests can run in a controlled stage instead of every commit. Nevertheless, run them periodically and after upgrading the JDK, provider, HSM firmware, SDK, or policy.

## 15. Common mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Checking only that keystore loads | Misses filesystem permissions, backup, export, and audit | Use a test matrix covering confidentiality/integrity/access/recovery |
| Using production keys in tests | Risk of key exposure or data destruction | Use dedicated keys for the test environment |
| Assuming PKCS12 password protects all copies | Backups, temporary files, or passwords may leak | Check all storage paths and manage passwords separately |
| Assuming getEncoded() == null proves HSM non-extractable | Misses other export paths or wrong object config | Inspect object attributes and export policies on the HSM |
| Not testing wrong passwords/tampering | Unknown how system handles corrupted files | Add negative tests on test copies |
| Overwriting active keystore directly | Process crash may corrupt keystore | Use temporary files, atomic replacement, and backups |
| Not testing restore | Backup may exist but be unusable | Conduct recovery drills and test decrypting sample data |
| Deleting old keys before checking archives | Loses ability to recover historical data | Check retention and dependencies before destroy |
| Logging exceptions containing secrets | Credentials/key material exposed via logs | Redact and inspect test output |
| Not testing deny permissions | Out-of-scope principals may access keys | Include negative authorization tests for each role |

## 16. Testing completion checklist

- [ ] Identify storage type, provider, key type, and security boundaries.
- [ ] Use dedicated test keys, accounts, tokens, or partitions.
- [ ] Verify load/store and key usability after reload.
- [ ] Test wrong passwords, wrong entries, tampered files, and truncated files.
- [ ] Verify filesystem ACLs/permissions and copies/backups.
- [ ] Test authorization allow/deny by principal, action, and resource.
- [ ] For HSM, verify object attributes and non-extractability on a test device.
- [ ] Test KMS API, key policy, grants, and audit events.
- [ ] Test backup/restore by decrypting sample data.
- [ ] Test rotation, disable, revoke, and destroy on dedicated test keys.
- [ ] Simulate crash, disk full, timeout, throttling, and provider unavailable.
- [ ] Scan logs, artifacts, dumps, and test reports for secret/key leakage.
- [ ] Store results, provider/version, test environment, and secret-free evidence.

Test key storage must prove both that keys are protected and that keys can be used and recovered when needed. A good test suite covers KeyStore files, KMS/HSM, access permissions, integrity, backup/recovery, lifecycle, and error handling, while preventing tests themselves from becoming a source of key material leakage.
