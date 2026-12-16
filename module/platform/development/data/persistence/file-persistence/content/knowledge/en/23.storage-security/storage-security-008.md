# Protecting Sensitive Data in Files and Logs

## Lesson Objectives

Applications that store data in files often hold more sensitive information than just the primary payload: authentication tokens, personal data, API keys, session IDs, internal paths, transaction contents, and diagnostic data. This information can appear in data files, temporary files, backups, crash dumps, application logs, or copies created by operational tools.

Data protection must cover the entire lifecycle: data ingestion, file writing, reading back, encryption, logging, backup, restore, sharing, retention, and deletion. An encrypted file can still leak through logs; a directory with tight permissions can still be read by the application account; a backup may retain old plaintext; an exception can dump a token into logs.

In the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, this lesson combines `Path`, `Files`, `FileChannel`, filesystem permissions, authenticated encryption, key management, log redaction, backups, and retention. The goal is to design systems that minimize sensitive data stored, limit who can read it, and detect anomalous access.

This lesson covers:

- Threat modeling and data classification.
- Data minimization and lifecycle management.
- File/directory permissions and path protection.
- Encryption at rest using authenticated encryption.
- Key management, envelope encryption, and rotation.
- Protecting temporary files, exports, and crash dumps.
- Redaction, structured logging, and log injection prevention.
- Backup, restore, retention, and secure deletion.
- Java NIO, AES-GCM, and security testing.

Java examples in this lesson require Java 11 or later. The cryptographic snippets serve as technical scaffolding; production deployments require key management policies and testing in real environments.

## 1. Define the Threat Model

Before choosing algorithms or permissions, identify whom the data must be protected against and under what scenarios.

Common threats:

- Other OS users reading files due to overly broad permissions.
- Other processes under the same account reading files or temp files.
- Backups being copied to external devices.
- Log aggregators or dashboards accessible to too many people.
- Attackers controlling a path or symbolic link.
- Files being modified without authorization and undetected by the application.
- Encryption keys stored in the same directory as ciphertext.
- Crash dumps containing sensitive data or keys resident on the heap.
- Operators downloading exports to personal machines.
- Malware or attackers who already hold elevated privileges on the host.

No single control solves every threat. Encryption at rest reduces risk if file copies are stolen, yet does not stop a legitimate process that holds keys from reading plaintext. File permissions reduce access by other accounts, yet do not protect against an administrator/root with full privileges.

## 2. Classify Data Before Storing

Assign a classification to each data field:

| Level | Examples | Handling |
|---|---|---|
| Public | Public schemas, versions | No confidentiality required; integrity still needed |
| Internal | Job names, technical states | Restrict access on a need-to-know basis |
| Confidential | Customer records, transactions | Access control, encryption, retention |
| Restricted/Secret | Passwords, API keys, private keys, tokens | Avoid storing if possible; secret manager and strict controls |

Classification must also apply to filenames, directories, manifests, indexes, backup catalogs, and logs. A filename containing an email address or account number is sensitive data even if the payload is encrypted.

Do not assume all data needs long-term retention by default. Data never collected or deleted on schedule creates no ongoing leakage surface.

## 3. Data Minimization: Do Not Store What You Do Not Need

The most effective control is often reducing the amount of sensitive data persisted:

- Store only fields required by functionality.
- Never store passwords in plaintext or reversible form; use appropriate password hashing for authentication.
- Do not store tokens if they can be reissued.
- Do not dump full payloads into logs for debugging.
- Avoid creating exports containing entire datasets when only a subset is needed.
- Never duplicate sensitive data into unnecessary caches or sidecar files.
- Set expiration policies on temporary files and exports.

If an identifier is needed for log correlation, consider an internal ID or a keyed HMAC rather than raw email addresses, phone numbers, or account numbers.

## 4. Map Data Flows and Trust Boundaries

A typical flow:

~~~text
Client input
    |
    v
Validation + classification
    |
    v
Application memory
    |
    +------> Redacted application log
    |
    v
Encrypt with data key
    |
    v
Encrypted file in restricted directory
    |
    +------> Encrypted backup
    |
    v
Restore and authenticated decrypt
~~~

Mark every place plaintext exists: heap, buffers, temporary exports, logs, backup staging, and process memory. Each point is a trust boundary requiring control.

When data is shipped to a logging service or backup provider, that becomes a new receiving system with its own access policy, retention, encryption, and auditing requirements.

## 5. Protect Directories Before Protecting Individual Files

Data directories should have least-privilege permissions:

- Only the required service account has read/write permissions.
- Interactive users cannot browse directories.
- Parent directories do not allow untrusted users to replace or create symbolic links.
- New files inherit safe ACLs from parents.
- The backup account receives only necessary permissions.
- Directory execute permission is granted only to accounts requiring traversal.

On POSIX, directory permissions mean something different from file permissions: execute allows traversing/looking up entries; read allows listing names. On Windows, ACLs and inheritance govern specific rights. Never assume one POSIX configuration works identically across every provider.

## 6. Least Privilege for Service Accounts

Run the application under a dedicated account, not administrator/root unless necessary. Separate permissions by role:

- Data-writing processes can write only inside the data root.
- Backup processes have permission to read snapshots and write to the backup destination.
- Audit tools have read-only access.
- Operators do not have default access to read plaintext.
- Cleanup jobs delete only within designated retention zones.

If multiple services share one OS account, filesystem permissions cannot distinguish them. When strong isolation is needed, use separate accounts, container boundaries, ACLs, or dedicated volumes.

## 7. Set File Permissions at Creation Time

On POSIX, files can be created with owner-only permissions from the start:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFilePermissions;
import java.nio.file.attribute.FileAttribute;
import java.util.Set;

static Path createPrivateFile(Path directory, String prefix)
        throws IOException {

    FileAttribute<Set<java.nio.file.attribute.PosixFilePermission>> mode =
        PosixFilePermissions.asFileAttribute(
            PosixFilePermissions.fromString("rw-------")
        );

    return Files.createTempFile(directory, prefix, ".tmp", mode);
}
~~~

This example runs only on filesystem providers supporting POSIX attributes. On Windows, configure safe ACLs on parent directories or use the appropriate ACL APIs. Setting permissions after creation leaves a window where the file exists with broader inherited permissions.

## 8. Prevent TOCTOU and Symbolic Link Attacks

Never check a path and assume it remains unchanged until opened. An attacker can swap a directory component or symbolic link between check and open.

Principles:

1. Data root is operator-configured and write-protected.
2. Resolve paths relative to a canonicalized root.
3. Reject absolute paths and traversal components.
4. Do not follow symbolic links outside policy.
5. Use `NOFOLLOW_LINKS` where appropriate.
6. For strong guarantees, use `SecureDirectoryStream` if supported by the provider.
7. Open the file and then check attributes/identity if supported by the API.
8. Never allow untrusted accounts to write to parent directories.

Calling `startsWith` on path strings alone is insufficient to enforce containment. `Path.normalize` handles lexical components but does not eliminate symlink races.

## 9. Filenames Can Also Leak Information

Filenames such as `customer-0912345678.dat` or `user@example.com.enc` expose information even when contents are encrypted.

Prefer:

- Opaque random IDs.
- Internal numeric IDs carrying no personal meaning.
- A hash/HMAC of the identifier if stable mapping is required.
- A separately protected manifest holding the mapping.

An unkeyed hash of an email or phone number can be brute-forced from a small value space. If a stable pseudonymous identifier is needed, use `HMAC-SHA-256` with a secret key managed outside the data directory. Never use an unkeyed hash to mask low-entropy data.

## 10. What Does Encryption at Rest Protect?

Encryption at rest turns file contents into ciphertext when stored on disk or backups. It helps when:

- Drives or hardware are lost or removed from servers.
- Backups are copied outside controlled boundaries.
- Snapshots or archives suffer unauthorized access.
- Files are stored on storage that is not fully trusted.

Encryption at rest does not automatically protect against:

- Plaintext sitting in memory.
- Legitimate processes authorized to call decrypt.
- Keys stolen from configuration or environment variables.
- Data written into logs.
- Files exported as plaintext.
- Attackers controlling the process or holding elevated host privileges.

Encryption must therefore be paired with access control, key management, logging policies, and endpoint security.

## 11. Use Authenticated Encryption

Prefer authenticated encryption such as AES-GCM rather than AES-CBC combined with a custom checksum. AEAD provides both confidentiality and integrity/authenticity for ciphertext and associated data.

Key points:

- AES-GCM commonly uses a 96-bit nonce.
- A 128-bit tag is a standard choice.
- Nonces must never repeat under the same key.
- AAD is authenticated but not encrypted.
- Modifying ciphertext or tag must cause decryption to fail.
- Never return plaintext to callers before authentication completes.

Do not invent cryptographic algorithms, padding, or protocols. Use Java Cryptography Architecture and supported providers, or vetted libraries.

## 12. Nonce Uniqueness Matters More Than Nonce Secrecy

GCM nonces do not need to be secret, yet they must be unique for every encryption under the same key. Reusing a nonce with the same AES-GCM key can break both confidentiality and integrity.

A 12-byte random nonce can be generated for small workloads with controlled invocation limits, though collision probabilities must not be ignored when encrypting huge numbers of files/records.

In multi-writer systems, use durable nonce counters or clearly partitioned nonce spaces. Counters must be allocated without duplicates across processes, must not reset on restart, and must not roll back on backup restore. Another option is a per-object data key, which shrinks the nonce uniqueness scope at the cost of extra key management.

Never use raw timestamps as nonces and never reuse a nonce when retrying encryption under the same key.

## 13. Envelope Encryption and Data Keys

A standard model:

1. Generate a random Data Encryption Key (DEK) for the object or generation.
2. Encrypt the payload using the DEK.
3. Use a Key Encryption Key (KEK) inside a KMS/HSM to wrap the DEK.
4. Store ciphertext and the wrapped DEK alongside non-secret metadata.
5. On read, ask the KMS to unwrap the DEK, then authenticate/decrypt the payload.

The KEK never resides in the data directory. Unwrap permissions are granted to service identities under least privilege.

Envelope encryption enables KEK rotation by rewrapping DEKs without re-encrypting entire payloads, provided policies and formats allow it. If a DEK is compromised or algorithm/key sizes must change, re-encrypt the data.

## 14. Never Store Keys Alongside Ciphertext

Never put plaintext keys in:

- The same directory as data files.
- Committed YAML/JSON configuration.
- Logs or exceptions.
- Source code.
- Backup scripts.
- Uncontrolled temp files.
- Environment dumps or support bundles.

Use a KMS, HSM, OS keystore, or suitable secret manager. If a file-based key is unavoidable, protect it with OS accounts/ACLs, separate backups, access auditing, and rotation procedures. A key file next to ciphertext effectively negates encryption if the entire directory is exfiltrated.

## 15. Key ID and Metadata Format

Encrypted files must indicate which key is needed for decryption. Store a non-secret key ID/version alongside the header:

~~~text
magic=ENC1
formatVersion=1
algorithm=AES-256-GCM
keyId=dek-2026-04
nonce=...
ciphertextLength=...
tag=...
~~~

Never store key material. Headers should have versions, size bounds, and canonical encoding. Include authenticated header fields in AAD so attackers cannot swap key IDs, algorithms, or metadata undetected.

Never let files choose arbitrary providers, classes, or algorithms. Readers must accept only an allowlist of supported algorithms and versions.

## 16. AAD Binds Ciphertext to Context

Additional Authenticated Data (AAD) is not encrypted, yet it is authenticated. AAD can include:

- Format version.
- Opaque record ID.
- Canonicalized tenant ID.
- Generation ID.
- Logical file type.
- Key ID.
- Schema version.

This prevents an attacker from transplanting record A's ciphertext into position B and having it decrypt successfully when AAD includes the corresponding identity.

AAD must use canonical encoding, fixed field ordering, and length bounds. Avoid using absolute paths or environment-dependent metadata as AAD if files need to be moved legitimately.

## 17. Java: Encrypting Small Payloads with AES-GCM

The following example illustrates a small payload already resident in memory. A 12-byte random nonce is suitable only when policies bound key usage counts and collision probability; large-scale systems should use durable nonce allocation or per-object DEKs.

~~~java
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;

final class AesGcm {
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final SecureRandom RANDOM = new SecureRandom();

    static EncryptedPayload encrypt(
            SecretKey key,
            byte[] plaintext,
            byte[] associatedData)
            throws GeneralSecurityException {

        byte[] nonce = new byte[NONCE_BYTES];
        RANDOM.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.ENCRYPT_MODE,
            key,
            new GCMParameterSpec(TAG_BITS, nonce)
        );
        cipher.updateAAD(associatedData);

        byte[] ciphertextAndTag = cipher.doFinal(plaintext);
        return new EncryptedPayload(nonce, ciphertextAndTag);
    }

    static byte[] decrypt(
            SecretKey key,
            byte[] nonce,
            byte[] ciphertextAndTag,
            byte[] associatedData)
            throws GeneralSecurityException {

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
            Cipher.DECRYPT_MODE,
            key,
            new GCMParameterSpec(TAG_BITS, nonce)
        );
        cipher.updateAAD(associatedData);

        // doFinal verifies the tag; plaintext is returned only after authentication succeeds.
        return cipher.doFinal(ciphertextAndTag);
    }
}
~~~

`EncryptedPayload` is an application type holding the nonce and ciphertext/tag. In file formats, encode a versioned/key-ID header, authenticate the header via AAD, and check lengths before allocating. Never use this `byte[]` pattern for unbounded large files because it holds both plaintext and ciphertext in heap memory.

## 18. Never Write Plaintext to Destination Before Tag Verification

With AES-GCM, decryption succeeds only after verifying the authentication tag. If using streaming APIs like `CipherInputStream`, read to EOF and handle authentication failures before treating output as valid. Never let consumers read or commit partial plaintext before knowing the final tag is valid.

A simple approach for small files is decrypting into a bounded buffer, calling `doFinal`, and only then publishing plaintext. For large files, use chunked AEAD: each chunk has its own unique nonce, sequence number, length, and tag; expose a chunk only after authentication. A final manifest determines chunk count and total size.

## 19. Chunked Encryption for Large Files

Never load multi-gigabyte files into a `byte[]`. Design chunk records:

~~~text
File header:
  magic | version | keyId | baseNonce | objectId

Chunk:
  chunkIndex | plaintextLength | ciphertext | authenticationTag

Footer/manifest:
  chunkCount | totalPlaintextBytes | digest/metadata
~~~

Each chunk is authenticated independently. Nonce derivation must guarantee uniqueness under the same DEK, such as a per-object unique base nonce combined with a non-overflowing chunk counter. AAD binds object ID, chunk index, format version, and length.

For random chunk reads, verify the chunk's tag before returning plaintext. For whole-file reads, additionally verify the manifest, order, chunk count, and total bytes. If chunks are missing or reordered, validation must fail.

## 20. Java: Writing Ciphertext to Temp Then Publishing

Safe workflow for encrypted files:

1. Create a temp file in the destination directory with restricted permissions.
2. Encrypt into the temp file; never write plaintext to temp.
3. Write complete header/ciphertext/tag.
4. Force the file per durability policy.
5. Re-read or verify structure/checksum.
6. Atomically move temp to the target name.
7. Publish manifest/index after the file is durable per protocol.

The temp file must reside on the same filesystem so atomic move has a chance of being supported. If moves are non-atomic, do not assume the operation remains safe; use an alternative publication protocol or report an error.

## 21. Java: Atomic Replace of Ciphertext

~~~java
import java.io.IOException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

static void publishEncryptedFile(Path temporary, Path target)
        throws IOException {

    try {
        Files.move(
            temporary,
            target,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
        );
    } catch (AtomicMoveNotSupportedException e) {
        throw new IOException(
            "Filesystem does not support required atomic replace",
            e
        );
    }
}
~~~

Callers must ensure temp has been written and forced, `target` lies inside the permitted root, and the directory cannot be mutated by attackers. Atomic rename alone does not guarantee directory entries are power-loss durable across all filesystems. Verify durability contracts on the deployment platform.

## 22. Permissions for Temp and Export Files

Temp files are frequently overlooked in threat models. They can hold plaintext during transformations, exports, or restores.

- Create temp files in a private directory with restricted ACLs.
- Set permissions at creation time if supported by the provider.
- Use random names containing no customer IDs.
- Do not write plaintext to shared directories like system temp unless necessary.
- Delete temp files on both success and failure.
- Run startup cleanup for stale temp files based on ownership/job state.
- Do not delete temp files still in use by other processes.
- Avoid leaving temp files around after exceptions or crashes.

If a temp file holds plaintext, keep its lifetime short and access scope small. Streaming directly from source into the encryption pipeline is preferable whenever possible.

## 23. Never Trust Export Files or Support Bundles

Exports often bundle many records into a single easily shared file, creating a sensitive copy with broader exposure than the original data.

Before exporting:

- Identify the requester and purpose.
- Select only required fields.
- Redact unnecessary tokens, secrets, and identifiers.
- Encrypt the archive if it must be stored or transferred.
- Set expiration and ownership.
- Record an audit event containing no payload.
- Delete temporary copies upon completion per policy.
- Never transmit over unapproved channels.

Support bundles must strip config secrets, environment dumps, key material, raw logs, and temp files. Build an explicit allowlist of permitted contents rather than copying the entire application directory.

## 24. Logs Are Another Data Store

Logs often flow to many destinations: local files, agents, collectors, SIEMs, cloud storage, dashboards, email alerts, and tickets. Each destination has its own retention, ACLs, and backups.

Never write the following to standard logs:

- Passwords, API keys, access tokens, refresh tokens.
- Private keys, DEKs, KEKs, or credentials.
- Session cookies or authorization headers.
- Sensitive plaintext records.
- Full request/response bodies containing personal data.
- Query strings with tokens or PII.
- Secrets inside exception messages.

For debugging, log event type, correlation ID, pseudonymous record ID, error code, and minimal metadata.

## 25. Allowlist Log Fields Rather Than Blacklisting

Blacklists easily miss newly added fields. A safe log DTO includes only approved fields:

~~~java
final class StorageAuditEvent {
    final String eventType;
    final String operationId;
    final String opaqueRecordId;
    final String outcome;
    final String errorCode;
    final long durationMillis;

    StorageAuditEvent(
            String eventType,
            String operationId,
            String opaqueRecordId,
            String outcome,
            String errorCode,
            long durationMillis) {
        this.eventType = eventType;
        this.operationId = operationId;
        this.opaqueRecordId = opaqueRecordId;
        this.outcome = outcome;
        this.errorCode = errorCode;
        this.durationMillis = durationMillis;
    }
}
~~~

Never serialize domain or request objects directly into logs. When business schemas add secret fields, an allowlist prevents those fields from appearing automatically in logs.

When using structured JSON logging, use a library encoder to escape characters. Never build JSON logs via string concatenation of inputs.

## 26. Intentional Redaction and Masking

Masking helps when operators need to identify an object without seeing the full value.

Example:

| Data | Appropriate Log Representation |
|---|---|
| Email | `user-opaque-id` or `a***@example` |
| Phone | `***-***-1234` if permitted by policy |
| Access token | Do not log; log only `token-present=true` |
| API key | Non-secret key ID; never log secret |
| Account number | Opaque account ID |
| Sensitive file path | Logical file ID or redacted path |

Masking must happen before calling the logger. Never rely on dashboards to hide values after logs have already been stored.

## 27. Preventing Log Injection and CR/LF Injection

Inputs can contain newlines, tabs, terminal escapes, or delimiters. If written verbatim, attackers can forge log entries or break parser structure.

Measures:

- Use a structured logger with an encoder.
- Never concatenate raw inputs into log lines.
- Bound field lengths.
- Normalize or escape control characters.
- Emit values in separate fields.
- Never emit terminal escape sequences to consoles.
- Test inputs containing CR, LF, tabs, and Unicode control characters.

Sanitization should not turn malicious values into strings easily mistaken for valid fields. Standard serializers and strict schemas are best.

## 28. Exceptions and Stack Traces Can Also Leak Data

Exception messages can contain paths, keys, input fragments, SQL-like queries, or response bodies. Stack traces are valuable for diagnostics, yet where they are stored and who can read them must be controlled.

- Never include payloads in exception messages.
- Do not log parse exception objects if messages contain raw input.
- Map errors to safe error codes.
- Keep detailed stack traces in access-controlled logs when genuinely required.
- Return generic messages to clients while keeping a correlation ID for lookup.
- Never place secrets inside suppressed exceptions or `toString()` debug strings.

Do not strip all stack traces mechanically; control content, access permissions, and retention.

## 29. Java: Logging via Safe Events

~~~java
void logReadFailure(
        String operationId,
        String opaqueRecordId,
        String errorCode,
        long elapsedMillis) {

    logger.warn(
        "storage_read_failed operationId={} recordId={} errorCode={} durationMs={}",
        operationId,
        opaqueRecordId,
        errorCode,
        elapsedMillis
    );
}
~~~

Values in the example must come from safe IDs and an allowlist of error codes. Never pass exception messages or record contents as extra parameters unless verified free of secrets.

With structured loggers, prefer schema-defined event objects. Structured fields provide stronger data control than free-form strings.

## 30. Audit Logs Differ from Application Debug Logs

Audit logs record significant actions:

- Which user or service identity performed the operation.
- Which operation on which logical object.
- Timestamp and outcome.
- Policy or authorization decision.
- Correlation/transaction ID.
- Access origin at the necessary granularity.

Audit logs need tamper resistance, separate retention, and dedicated access policies. Never record plaintext payloads or credentials in audit events.

Application debug logs optimize diagnostics. Audit logs serve traceability and accountability. The two have different purposes and retentions; never share one broadly accessible log file for both.

## 31. File Integrity and Authenticity

Encryption does not solve integrity checks automatically if unauthenticated modes are used. With AEAD, the tag verifies ciphertext and AAD. For metadata outside AEAD, use an appropriate checksum or signature/MAC.

Distinguish:

- `CRC32C`: detects accidental bit errors.
- `SHA-256`: digest for comparing contents against a trusted reference.
- `HMAC`: symmetric authentication using a shared secret key.
- Digital signature: asymmetric verification using a public key.
- AEAD tag: authenticates ciphertext and AAD in the encryption flow.

If an attacker can alter both the file and an unkeyed checksum, the checksum does not prove authenticity. Reference digests or MAC keys must be protected independently.

## 32. Backups Must Preserve Confidentiality and Key Recovery

Backups carry the same sensitivity as the source, sometimes more because they retain older versions.

- Encrypt backups before they leave the host or use a backup platform with verified encryption.
- Protect backup keys separately from data keys.
- Restrict who can restore and who can decrypt.
- Audit backup/restore operations.
- Verify snapshot consistency.
- Protect catalogs, manifests, and filenames.
- Test restores in isolated environments.
- Enforce retention and deletion on backup copies.

If KEKs or key recovery material are lost, ciphertext may become unreadable. Key backups and disaster recovery must be designed alongside data backups.

## 33. Restores Must Not Expose Plaintext

Restores typically stage data into a temporary or staging environment. Clarify whether staging holds ciphertext or plaintext.

If decryption is needed:

- Restore only onto approved hosts or volumes.
- Restrict the service account.
- Create temp files with appropriate permissions.
- Never put plaintext into logs or support bundles.
- Delete staging after verification.
- Never open broad permissions just so operators can inspect files.
- Audit key unwrapping and decryption.

Conduct periodic restore drills to confirm keys, format versions, manifests, and permissions all work together.

## 34. Retention and Data Deletion

Set retention policies for:

- Active data files.
- Immutable generations.
- WAL/append-only logs.
- Temporary files.
- Exports.
- Application logs.
- Audit logs.
- Backup snapshots.
- Crash dumps and heap dumps.

Deleting a file from a directory does not mean every copy is gone. Data can remain in backups, snapshots, replicas, journals, copy-on-write filesystems, or flash devices.

Secure overwrite is not guaranteed on SSDs, thin-provisioned volumes, copy-on-write filesystems, or snapshot-backed storage. If cryptographic erasure is required, encrypt data under a dedicated key with a clear lifecycle and destroy the key via a verified process; this works only if no key copies remain elsewhere.

## 35. Never Treat Delete as Secure Erase

`Files.delete` or `deleteIfExists` removes only the directory entry per filesystem semantics. It does not prove blocks were overwritten or all snapshots are gone.

Never promise that writing zeros multiple times wipes data on all devices. Appropriate handling depends on media, encryption, backups, and legal requirements. For media decommissioning, follow sanitization procedures supported by the organization and storage vendor.

## 36. Memory, Heap Dumps, and Crash Dumps

Plaintext and keys can reside in heap memory, direct buffers, thread-locals, or object graphs. Heap dumps, core dumps, and crash reports can persist these values.

- Disable automatic heap dumps unless protected procedures exist.
- Restrict access permissions on crash dumps.
- Set short retention periods.
- Never attach dumps to public tickets.
- Never record secrets in exceptions or diagnostic contexts.
- Avoid holding plaintext longer than necessary.
- Use buffers with clear lifecycles and best-effort clearing where appropriate.

Java cannot guarantee complete erasure of all data copies in memory. Immutable `String`s, GC, and JIT can create/copy values; `Arrays.fill` is best-effort, not a secure erase guarantee.

## 37. Java: Best-Effort Clearing of Byte Buffers

~~~java
import java.util.Arrays;

byte[] plaintext = decrypt(ciphertext);
try {
    processSensitivePayload(plaintext);
} finally {
    Arrays.fill(plaintext, (byte) 0);
}
~~~

Minimizing buffer lifetimes helps, though it does not prove no copies remain on the heap or in registers. Avoid converting secrets into `String` unnecessarily because `String` contents cannot be overwritten after creation.

When using direct `ByteBuffer`s, track overwriting and release lifecycles explicitly; do not rely on `Cleaner`/GC as an immediate erasure guarantee.

## 38. Managing Key Rotation and Compromise

Key rotation requires a defined procedure:

1. Create a new key version in KMS/HSM.
2. Grant the service identity access to the new key.
3. Write the new key ID for new objects/generations.
4. Rewrap DEKs or re-encrypt data per policy.
5. Verify decryption works with the new key version.
6. Track objects still referencing older keys.
7. Retain old keys as long as needed to restore backups.
8. Revoke old keys once all references/retentions have expired.

When a key is compromised, rotating only for new files is insufficient. Determine the scope of affected data, re-encrypt or restore from clean sources, audit logs, and revoke related credentials.

## 39. Access Auditing and Anomaly Detection

Monitor these events:

- File permission or ACL modifications.
- Reads/writes of sensitive files outside the service identity.
- Repeated decryption failures.
- Unusual KMS unwrap activity.
- Bulk exports.
- Unscheduled backups/restores.
- Unexpected temp files or symlinks.
- Changes to `CURRENT`/manifests outside workflows.
- Unauthorized access to logs or audit stores.

Never log secrets in alerts. Record actor, event code, logical object ID, and correlation ID. Synchronize system clocks so audit timelines are meaningful; use sequences or transaction IDs for ordering within the same store.

## 40. Incident Response Workflow for Suspected Leaks

When sensitive files or logs are found exposed:

1. Preserve evidence and audit trails.
2. Identify affected data types, files, generations, and backups.
3. Determine actors, timestamps, and access scope.
4. Revoke potentially exposed tokens/credentials/keys.
5. Isolate affected exports, log destinations, or storage.
6. Assess copies, snapshots, and backups.
7. Rotate/re-encrypt according to the incident plan.
8. Restore from clean sources if integrity was affected.
9. Document remediation and re-verify access controls.
10. Carry out notifications per organizational policy and applicable obligations.

Never immediately delete files or logs upon discovery if doing so destroys evidence. Isolate access first, then handle retention/evidence per incident response policy.

## 41. Security Testing

Required tests:

| Test | Expected Outcome |
|---|---|
| Another user reads data directory | Denied |
| Another user reads temp/export | Denied |
| Flip one bit in ciphertext | AEAD authentication fails |
| Alter AAD/record ID | Decryption fails |
| Wrong key ID | No plaintext returned |
| Nonce reuse under same key | Tests/design review detect and prevent |
| Path traversal in manifest | Rejected |
| Symlink pointing outside root | Rejected |
| Input containing CR/LF in log field | No forged log lines produced |
| Token inside exception | Does not appear in logs |
| Backup restore with valid key | Restores successfully |
| Backup restore missing key | Reports clear error, writes no bogus plaintext |
| Leftover temp files after crash | Cleaned up per ownership and policy |
| Key rotation | Old and new files readable per policy |
| File deletion | Does not claim secure erase while snapshots/backups remain |

Permission tests should run on actual OS/filesystems. In-memory unit tests do not prove ACLs or directory permissions are configured correctly in production.

## 42. Design Checklist

Before shipping storage to production, confirm:

- Is data classified and are only necessary fields stored?
- Do filenames, directories, indexes, and manifests expose PII?
- Does the service account follow least privilege?
- Do parent directories have safe ACLs/permissions?
- Are path traversal, symlinks, and TOCTOU addressed?
- Do temp/export files have appropriate permissions and retention?
- Does encryption use AEAD with guaranteed nonce uniqueness?
- Are keys stored outside the data directory with key IDs/versions?
- Does AAD bind ciphertext to record/generation?
- Are key rotation, recovery, and compromise responses defined?
- Do logs use allowlists, redaction, and structured encoding?
- Have CR/LF injection and exception leakage been tested?
- Do backups, snapshots, and log destinations have encryption/access policies?
- Are heap dumps, crash dumps, and support bundles protected?
- Does retention cover active data, temp, logs, and backups?
- Are the limits of deletion and secure erasure understood?
- Do audit logs have independent integrity, access control, and retention?
- Are restore tests and real OS/filesystem tests in place?

## Conclusion

Protecting sensitive data in files and logs is a lifecycle challenge. Minimize stored data, classify clearly, restrict permissions on directories and files, encrypt with AEAD, manage keys outside the data store, protect temporary files, and control all log destinations.

Encryption does not replace access control; permissions do not protect against processes already authorized to read; deletion does not prove data vanished from backups or hardware. Logs, exports, heap dumps, snapshots, and support bundles are all places where data can leak.

A trustworthy design combines least privilege, authenticated encryption, nonce/key lifecycles, allowlist logging, auditing, backup recovery, retention, and testing in real environments. Evaluate both plaintext paths and ciphertext paths, primary files as well as operational copies, so data remains protected throughout usage and storage.
