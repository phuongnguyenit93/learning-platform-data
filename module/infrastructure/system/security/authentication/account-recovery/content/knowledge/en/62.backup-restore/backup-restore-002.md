# Recovery data encryption

## 1. What does encrypting recovery data protect?

Account recovery systems process highly sensitive data: contact information, identity verification results, supporting evidence, approval decisions, and the state of recovery privileges. When that data is backed up, the protection boundary extends to backup stores, export tools, restore environments, and key management systems.

**Recovery data encryption** is the encryption of recovery data requiring confidentiality during storage, transit, and restoration, accompanied by key management, integrity verification, and decryption access control.

Within the scope of `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, the goal is not just to make a backup file unreadable. The system must ensure that someone obtaining a data copy does not simultaneously obtain the ability to decrypt it, and that an operator performing a restore does not by default gain permission to recover user accounts.

Encryption also does not by itself prove a recovery request is valid. A successfully decrypted backup can still contain expired tokens, revoked privileges, or verification results that are no longer fresh enough. Data confidentiality and access validity are two separate concerns.

## 2. Classify data before encrypting

Do not handle every data type by storing plaintext and encrypting a single shared directory.

| Data | Primary handling | Notes for backup |
| --- | --- | --- |
| Passwords | Appropriate password hashing mechanism, never store decryptable plaintext | Password hashes remain sensitive data requiring protection |
| Random recovery tokens | Typically store only a one-way verification value if reading the token back is unnecessary | Backups should not contain plaintext bearer tokens |
| Recovery codes | Store using appropriate verification mechanism and usage state | Restore must not turn used codes into unused ones |
| Evidence and verification data | Minimal collection, encrypted with restricted read access | Has its own lifecycle; do not put all of it into every backup |
| Contact channels | Encrypt when needed together with access control | Must preserve the binding between value and verification state |
| Decisions, case states | Protect confidentiality and integrity according to sensitivity | Needs versioning, provenance, and anti-rollback mechanisms |
| Secrets that must be read for operations | Encrypt with dedicated key management if truly needed in storage | Never include decryption keys in the same backup package |

For example, if the backend only needs to verify a token presented by the user, do not store the plaintext token simply because disk encryption is enabled. Reducing readable data limits the blast radius when both the data store and decryption permissions are compromised.

A hash of a guessable value does not by itself guarantee confidentiality. Do not use a plain hash of a phone number or low-entropy identifier as an arbitrary substitute for encryption. Each purpose requires a mechanism designed specifically for it.

## 3. Threat model for backup and restore

Identify what an attacker might obtain:

- A backup file or snapshot exposed from a storage repository.
- An operations account with permission to download backups but without permission to decrypt.
- A compromised application able to call the key management service within its scope.
- A backup file modified, replaced with an older copy, or spliced from multiple snapshots.
- A restore environment writing plaintext into temporary directories, logs, or crash dumps.
- An overly broad decryption permission configuration spanning multiple tenants.

Backup encryption helps when the party obtaining the data lacks the key or permission to use the key. It does not by itself protect against an application that already holds decryption permissions and has been compromised. That scenario requires additional scope restrictions, anomalous key-usage detection, and data access controls.

Export and import paths must also be protected. Encrypted backups in object storage help little if the backup creation tool previously writes uncontrolled plaintext into temporary folders or CI systems.

## 4. Encryption layers and their scope

| Layer | Typical protection | Limitations |
| --- | --- | --- |
| Transport encryption | Data between services and storage locations | Does not protect plaintext after an endpoint receives it |
| Disk or storage-service encryption | Devices, snapshots, or media under the corresponding model | Users with read access through the service can still receive plaintext |
| Backup file encryption | Data packages downloaded or copied outside the system | Requires protecting keys and decryption tooling separately |
| Application-layer encryption | Sensitive fields or objects before reaching storage | Increases requirements on schemas, queries, keys, and data migration |

Layers can complement one another. Do not call everything "encrypted" without knowing which service users can still read plaintext.

Metadata must also be considered: filenames, object paths, tags, record counts, and sizes can reveal tenants or the existence of a case. Encrypting the payload does not hide all such metadata.

## 5. Envelope encryption and separating keys from data

A commonly used model is **envelope encryption**:

1. Generate a data encryption key, called a DEK, using a cryptographic random source or authorized key management service.
2. Use the DEK to encrypt the backup or a segment of the backup.
3. Wrap the DEK with a higher-level managed key, called a KEK, via a key management service or suitable hardware.
4. Store the ciphertext, wrapped DEK, and necessary decryption metadata.
5. Keep the KEK and permission to use it outside the backup package.

```mermaid
flowchart LR
    P[Backup-eligible recovery data] --> E[Encrypt with DEK]
    D[New DEK] --> E
    D --> W[Wrap DEK via key management service]
    K[Separately managed KEK] --> W
    E --> C[Ciphertext and metadata]
    W --> B[Wrapped DEK]
    C --> S[Backup store]
    B --> S
```

Storing the wrapped DEK next to the ciphertext is normal in this model: the wrapped DEK can only be used after valid unwrapping. Storing a plaintext DEK or full-privilege credentials for the key service next to the backup breaks the protection boundary.

Key separation can be by backup, segment, tenant, or data group. Each choice affects blast radius, recoverability, number of key operations, and retention lifecycle. No single separation granularity fits every system.

Permission to download backups, permission to unwrap keys, and permission to load data into production should be evaluated separately. A machine job permitted to restore does not mean every human operating it needs to view plaintext contents.

## 6. Authenticated encryption and context data

For data requiring confidentiality and tamper detection, use an authenticated encryption mechanism under a supported design, such as AES-GCM in a valid configuration.

Authenticated encryption produces ciphertext and a verification tag. Upon decryption, if the key, nonce, ciphertext, or additional authenticated data does not match, the system must treat decryption as failed. Never return partial plaintext and continue restoring.

**AAD**, i.e., additional authenticated data, is integrity-protected but not encrypted. It can bind ciphertext to context:

```text
application = account-recovery
format_version = 2
tenant_reference = tenant_example_31
backup_reference = backup_example_607
segment_reference = segment_example_12
data_category = recovery-evidence
```

Do not put secrets or unnecessary personal data into AAD because AAD may be stored, transported, or logged in readable form.

AAD must have deterministic encoding and formatting. Do not concatenate strings arbitrarily in ways that could be parsed ambiguously. During restore, the expected context must be verified against the authenticated manifest and restore plan, rather than blindly trusting metadata inside a user-supplied file.

Context binding helps detect swapping data across tenants or segments, but does not by itself prove this is the latest backup. An intact old backup still has a valid tag; rollback protection requires separate checkpoints and policies.

## 7. Nonces, key usage scope, and data limits

With AES-GCM, the same nonce must never be reused for two different encryptions under the same key. Violating this can break the confidentiality and authenticity guarantees of the cipher mode.

A 12-byte nonce is a common configuration for GCM. You can use a cryptographic random source under a policy limiting key usage count, or a nonce allocation mechanism guaranteeing uniqueness. Do not use timestamps, account IDs, or easily reset sequence numbers as nonces without a design guaranteeing uniqueness.

Random nonces do not mean zero collision probability. The system must limit encryption volume per key and enforce a key rotation policy matching the cryptographic design in use. Generating a new DEK per backup or appropriate segment group helps manage that scope.

Restoring a snapshot of a nonce counter can roll the counter back to an old value. Cloning environments containing random-generator state must also be considered. After restore, new backup jobs must not accidentally reuse an old key and nonce pair.

Per-message size limits, total data limits, and encryption counts under a single key must follow the library, mode, and policy applied. Do not design an unbounded backup file and feed all of it into a single cryptographic call.

## 8. Encrypted data package format

An illustrative envelope:

```json
{
  "formatVersion": 2,
  "algorithm": "AES-256-GCM",
  "keyReference": "kek-version-example-9",
  "wrappedDek": "<base64-of-wrapped-DEK>",
  "nonce": "<base64-of-nonce>",
  "aadFormatVersion": 1,
  "backupRef": "backup_example_607",
  "segmentRef": "segment_example_12",
  "ciphertextWithTag": "<base64-of-ciphertext-and-tag>"
}
```

Base64 is only a byte representation, not security encryption. The placeholders above are not usable data for decryption.

Metadata must be sufficient to read old data without allowing a sender to arbitrarily choose weak algorithms or out-of-scope key references. The reader must allowlist supported formats, algorithms, nonce lengths, payload sizes, and permitted key sources.

`keyReference` must identify the appropriate key or version to locate the right unwrapping key. If using an alias that changes over time, preserve the necessary information so you do not mistake the current alias for the key that protected an old backup.

Never unwrap keys from unclassified or unauthorized envelopes. Restore requests must be bound to an authorized backup and tenant before the job exercises its permission to call the key service.

## 9. Illustrating AES-GCM in Java

The following example encrypts a small payload in memory. `dek` is an AES key of policy-approved size provisioned through a separate key management mechanism. The example does not implement DEK wrapping, manifests, storage, or restore authorization.

```java
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Objects;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class RecoveryDataCipher {
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private final SecureRandom random = new SecureRandom();

    public record SealedData(byte[] nonce, byte[] ciphertextWithTag) {
        public SealedData {
            Objects.requireNonNull(nonce);
            Objects.requireNonNull(ciphertextWithTag);
            if (nonce.length != NONCE_BYTES
                    || ciphertextWithTag.length < TAG_BITS / 8) {
                throw new IllegalArgumentException("Invalid encrypted envelope");
            }
            nonce = nonce.clone();
            ciphertextWithTag = ciphertextWithTag.clone();
        }

        @Override
        public byte[] nonce() { return nonce.clone(); }

        @Override
        public byte[] ciphertextWithTag() { return ciphertextWithTag.clone(); }
    }

    public SealedData encrypt(SecretKey dek, byte[] plaintext, byte[] aad)
            throws GeneralSecurityException {
        Objects.requireNonNull(dek);
        Objects.requireNonNull(plaintext);
        Objects.requireNonNull(aad);

        byte[] nonce = new byte[NONCE_BYTES];
        random.nextBytes(nonce);
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, dek,
            new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad);
        return new SealedData(nonce, cipher.doFinal(plaintext));
    }

    public byte[] decrypt(SecretKey dek, SealedData data, byte[] expectedAad)
            throws GeneralSecurityException {
        Objects.requireNonNull(dek);
        Objects.requireNonNull(data);
        Objects.requireNonNull(expectedAad);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, dek,
            new GCMParameterSpec(TAG_BITS, data.nonce()));
        cipher.updateAAD(expectedAad);
        return cipher.doFinal(data.ciphertextWithTag());
    }
}
```

Key points to understand:

- No hardcoded keys or passwords sliced into a byte array to serve as a DEK.
- Each encryption generates a new nonce; systems outside the example must still manage key usage limits and nonce collision risk.
- The nonce is stored alongside the ciphertext and does not need to be kept secret.
- The tag is verified inside `doFinal`; the caller only receives plaintext when this step succeeds.
- AAD during decryption must match the exact bytes used during encryption while also reflecting the authorized restore context.
- Defensive array copying in the record prevents callers from mutating the envelope via passed or returned array references.

If tag verification fails, the calling layer must stop processing the payload and never attempt to strip the tag or fall back to an "unverified decryption" mode. External errors should not disclose key details or overly distinguish internal states to unauthorized parties.

This snippet holds the payload in memory and is therefore unsuitable for reading an unboundedly large backup. Plaintext and keys in memory, heap dumps, or crash dumps still require protection; garbage collection is not a guarantee of immediate secret erasure.

## 10. Segment-based encryption for large backups

For large datasets, use a streaming format designed for authenticated encryption or split into segments with clear boundaries. Do not invent a way to concatenate ciphertexts and skip whole-package verification.

If encrypting per chunk, bind at least:

```text
backup_reference
segment_reference
chunk_index
format_version
data_category
```

A protected manifest must describe the expected chunk set, ordering, lengths or suitable reconciliation details, and how completion is identified. Each chunk being individually valid does not prove the backup was not truncated at the end, reordered, or spliced from multiple backups.

Nonces must be unique within the key's scope. If deriving nonces from chunk indices, ensure the same key is never reused for another backup with the same indices. Even a design with a fresh DEK per backup still needs explicit key and index management rules.

Do not load decrypted plaintext into a user-facing database before mandatory checks for the recovery unit finish. Isolated staging can be used, moving to the import step only once the manifest and required data have been verified.

If data is compressed, limit decompression output size and resources. An authenticated payload does not guarantee a safe size to process; the source or an earlier environment could also have been compromised.

## 11. Key lifecycle management

Data encryption keys, key wrapping keys, and key-service access credentials require separate lifecycles.

| Activity | Core requirement |
| --- | --- |
| Key creation | Use an appropriate cryptographic source, define purpose and scope |
| Authorization | Only permitted workloads may unwrap keys for backups within scope |
| Usage | Log key operations without logging key material or plaintext |
| Rotation | Preserve readability of data still within retention, identify which data needs re-encryption |
| Revocation | Distinguish preventing new use from the impact on old backups |
| Destruction | Require authority, check dependencies, and handle key copies |

Rotating a KEK may only require re-wrapping DEKs, depending on the service mechanism and threat model. Rotating a DEK usually requires re-encrypting the associated data. Re-wrapping a DEK does not make data safe again if the plaintext DEK was exposed; anyone holding the DEK and old ciphertext can still read the old copy.

If a key is suspected compromised, identify the affected data, time window, and copies. Simply updating a "current-key" alias does not revoke the ability to read ciphertexts exfiltrated earlier.

Losing keys also means losing the ability to recover data. Key protection plans must balance access control with authorized restore capability, avoiding placing all unlocking mechanisms inside the very system needing recovery.

Emergency procedures must have defined scope, duration, accountable owners, and audit trails; do not maintain a shared decryption key passed around in chat just for convenience during an incident.

## 12. Secure decryption and restore workflow

A high-level sequence:

1. Authenticate the restore request and the authority of the actor or workload.
2. Identify the exact backup, tenant, data category, and intended purpose.
3. Verify the manifest, format, version, and required trust checkpoints.
4. Verify the key reference and unwrapping permissions within the allowed scope.
5. Unwrap the DEK using the specified context.
6. Perform authenticated decryption into a protected staging environment.
7. Validate structure, scope, and completeness of decrypted data.
8. Reconcile current security state before putting data into operation.
9. Import data through a controlled restore workflow and record necessary audit entries.
10. Clean up temporary plaintext and terminate temporary access per policy.

A key management service's encryption context, if used, must match wrapping rules. It does not replace all application authorization checks and should not contain sensitive data if the service can log context to audit records.

Staging environments require controls over readers, temporary files, dumps, and network connections. Never download production backups onto personal laptops or development environments just because keys are accessible.

If keys are missing or data verification fails, report the restore as incomplete. Do not automatically switch to another arbitrary backup without verifying scope, freshness, and recovery plan authorization.

## 13. Successful decryption does not mean privileges remain valid

Suppose a backup at T0 contains an unused recovery grant. At T1, the grant was used and MFA changed. If restoring to T0, the ciphertext may be completely intact, yet business state has moved backward.

Data requiring reconciliation may include:

- Consumed or revoked tokens and recovery codes.
- Invalidated sessions and account security version checkpoints.
- Canceled decisions, expired or rejected requests.
- Changed contact channels and verification states.
- Closed accounts or accounts merged into another account.
- Risk alerts and active control conditions.

Do not use timestamps recorded inside the backup file as the sole source of current time. Expirations must be evaluated against the authoritative context of the restore process and the active system thereafter.

If old recovery privileges cannot be proven still valid, security policy may require invalidating them and re-issuing through a newly authorized flow. Never decrypt old tokens and resend them to users as a way to achieve "full recovery."

Similarly, reading back encrypted evidence data does not mean old verification conclusions remain sufficient for every new decision. Purpose, scope, and freshness must be checked against current recovery policy.

## 14. Audit, retention, and incident handling

Audits for encryption and restore operations can store:

```text
backup_reference / segment_reference
tenant_reference / data_category
format_version / algorithm_identifier
key_reference, not the key itself
actor_or_workload_reference
restore_operation_reference
requested_at / completed_at
outcome / controlled_error_code
manifest_reference
```

Do not log plaintext DEKs, recovery tokens, decrypted payloads, or evidence contents into error logs. Also inspect request logging in proxies, tracing, and diagnostic tools to prevent sensitive data from leaking through another channel.

In internal monitoring, distinguish key-permission errors, unavailable keys, invalid metadata, tag mismatches, and business data ineligible for restore. External responses are restricted by permission and purpose; never turn decryption errors into an oracle for probing tenants or backup state.

Backup lifecycles must match the data inside them. Encryption does not permit bypassing deletion or retention limits. Key destruction can be part of a design to end readability, but key copies, unwrapped DEKs, temporary plaintext, and other data copies must be accounted for.

Do not destroy keys protecting backups that still must be read without assessing the consequences. Conversely, do not retain every key and every backup indefinitely out of fear of losing recoverability.

## 15. End-to-end scenario

A service backs up recovery data containing case metadata, assessment results, and evidence references. Sensitive evidence is stored in a separate data group and never copied into general logs or support exports.

1. The backup job selects the exact data scope, generates a fresh DEK for the encryption unit, and wraps the DEK via the key service.
2. The payload is encrypted with authenticated encryption, binding AAD to backup, segment, tenant, and format version.
3. The backup store holds ciphertext, nonce, wrapped DEK, and the appropriate manifest; no plaintext DEK is in the package.
4. Someone with permission to download backups but without permission to unwrap keys cannot read the payload from the downloaded file alone.
5. When a restore is needed, a workload is granted scoped permission for the specific backup, verifies the manifest, and decrypts into staging.
6. A segment swapped from another backup does not match the expected context and is not imported into the system.
7. Intact data is reconciled against current revocation, token consumption, and security version checkpoints.
8. Grants used after the backup time are not reactivated; old state is handled via secure recovery procedures.
9. After completion, the system audits the result and disposes of temporary plaintext per policy, without putting contents into operational reports.

If the key cannot be obtained, the job reports a controlled error and leaves state unrestored. Staff must never ask users to send passwords, OTPs, or recovery codes to substitute for the system's backup encryption keys.

## 16. Common design mistakes

- **Storing plaintext keys next to backups:** anyone obtaining the file has everything needed to decrypt.
- **Using encryption instead of password hashing:** retains unnecessary ability to read secrets back.
- **Storing bearer tokens simply because disk encryption is on:** increases impact when decryption permissions are compromised.
- **Reusing nonces under the same DEK:** breaks cryptographic guarantees.
- **Skipping tag verification on error:** imports unauthenticated data.
- **Trusting caller-supplied metadata:** allows swapping tenants or selecting out-of-scope keys or algorithms.
- **Authenticating individual chunks without verifying the manifest:** misses truncation, reordering, or missing data.
- **Decrypting directly into the live system:** can let insufficiently checked data cause side effects.
- **Treating an intact old backup as current state:** revives invalidated tokens, sessions, or accounts.
- **Writing plaintext into uncontrolled logs or temp files:** creates leaks outside the encrypted backup store.

Encrypting recovery data is effective when format, context, keys, and decryption permissions are managed together. During backup and restore, the system must protect data confidentiality, detect tampering, and re-verify the security meaning of restored state so an old copy never becomes a bypass that re-grants access.
