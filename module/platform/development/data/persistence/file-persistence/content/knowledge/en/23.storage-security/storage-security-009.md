# Managing Encryption and Encryption Keys Separate from Stored Data

## 1. Why Must Encryption Keys Be Separated from Data?

Encrypting data at rest on disk reduces risk when hardware, backups, or file copies fall into unauthorized hands. However, if the decryption key sits right next to the ciphertext, anyone with read permission to the data directory can take both and recover the content.

Unsafe layout example:

~~~text
/data/
  customer-001.enc
  customer-001.key
  customer-002.enc
  customer-002.key
~~~

If the same account or the same backup contains both the encrypted files and the plaintext keys, encryption provides virtually no additional security boundary against anyone able to access that directory.

Three types of assets must be separated:

- **Ciphertext:** encrypted data residing in the data root and backups per policy.
- **Data Encryption Key (DEK):** key used to encrypt data or a small group of data.
- **Key Encryption Key (KEK):** higher-tier key used to wrap/encrypt DEKs, managed in a KMS, HSM, or separate secret boundary.

The application can store ciphertext alongside the wrapped DEK. The KEK never resides inside the data directory, source code, public assets, or standard backups.

## 2. What Does Encryption at Rest Protect?

Encryption at rest primarily protects data when storage is accessed outside legitimate processes, for example:

- Disks or devices removed from servers.
- Snapshots or backups copied without authorization.
- File archives accidentally placed in a public location.
- Someone holding read access to a data volume without permission to call the key management service.

Encryption at rest does not automatically protect data against every threat:

- Running processes authorized to decrypt can read plaintext.
- An attacker compromising the runtime identity can call KMS if the identity's permissions are too broad.
- Malware inside the process can read data after decryption.
- Exposed keys or misconfigured permissions can negate encryption.
- Encryption does not replace authorization, auditing, backups, or access control.

Therefore, data boundaries, key boundaries, runtime identities, and auditing must be designed together.

## 3. The Envelope Encryption Model

A common pattern is envelope encryption:

~~~text
                    KMS / HSM
                 +---------------+
                 | KEK version 7 |
                 +-------+-------+
                         |
                   wrap / unwrap
                         |
             +-----------v-----------+
             | Wrapped DEK           |
             | stored with metadata  |
             +-----------+-----------+
                         |
                 unwrap when reading
                         |
             +-----------v-----------+
             | Plaintext DEK         |
             | short-lived only      |
             +-----------+-----------+
                         |
                    AES-GCM
                         |
             +-----------v-----------+
             | Ciphertext + tag      |
             | stored in data root   |
             +-----------------------+
~~~

Write workflow:

1. Request the KMS to generate a new DEK under a selected KEK.
2. KMS returns a temporary plaintext DEK and a wrapped DEK.
3. The application uses the plaintext DEK to encrypt data using an AEAD algorithm.
4. Write ciphertext, nonce, tag, wrapped DEK, and necessary metadata.
5. Force and publish the file per the commit protocol.
6. Clear references to the plaintext DEK as soon as possible.

Read workflow:

1. Read metadata and wrapped DEK.
2. Verify object ID, tenant, generation, and access permissions.
3. Call KMS to unwrap the DEK with the exact key version and encryption context.
4. Decrypt and verify the authentication tag.
5. Return plaintext only after verification succeeds.
6. Release plaintext keys and buffers within runtime capabilities.

The KEK never leaves the KMS/HSM in the standard model. The wrapped DEK may sit alongside ciphertext because it is not a plaintext key.

## 4. Distinguishing DEK, KEK, and Key-Encryption Metadata

| Component | Role | Appropriate Location |
| --- | --- | --- |
| DEK | Encrypts file/segment content | In memory only during use; wrapped copy may be stored with object |
| KEK | Wraps and unwraps DEKs | KMS/HSM or dedicated key management system |
| Key ID | Identifies key or alias | Metadata, not a secret |
| Key version | Selects a specific key version | Metadata and audit logs |
| Wrapped DEK | DEK encrypted under a KEK | Separate metadata alongside ciphertext |
| Nonce/IV | Parameter required by AEAD algorithm | Stored with ciphertext |
| Authentication tag | Verifies integrity and authenticity | Stored with ciphertext or inside envelope |

Key IDs are not secrets, yet they must still be validated to prevent selecting the wrong tenant or key policy. Never store plaintext DEKs in YAML, JSON, unencrypted sidecars, logs, or long-lived environment variables.

## 5. Choosing Where to Manage KEKs

Common options:

| Mechanism | Characteristics | Suitable When |
| --- | --- | --- |
| Cloud-managed KMS | APIs for key management, policies, rotation, and auditing | Applications running in the cloud |
| HSM | Keys may be non-exportable from secure hardware | Strict key-control requirements |
| Enterprise key management | Centralized management across apps and environments | Enterprise systems |
| Secret manager | Distributes secrets by identity and policy | Storing sensitive secrets/configs; distinguish its role from KMS |
| Protected key file | Encryption key in a separate file with strict ACLs | Small systems or environments without KMS, with strict operational procedures |

Do not create a `master.key` file and place it next to the data root. If file-based key management is unavoidable, the key must live in a separate root, read access must be granted only to the required service identity, backups and rotation must have independent workflows, and host-compromise risks must be assessed.

HSM/KMS alone does not make a system secure. Configure IAM policies, key policies, network boundaries, auditing, and break-glass procedures.

## 6. Separating Directories and Access Identities

A reference layout:

~~~text
/opt/acme/releases/current/
  app.jar
  public/

/var/lib/acme/data/
  objects/
  segments/
  manifests/

/var/lib/acme/data-metadata/
  wrapped-deks/
  key-references/

/var/log/acme/
  application/
  security-audit/

/run/secrets/
  kms-client-identity/

/mnt/acme-backup/
  encrypted-archives/
~~~

The actual KEK lives inside KMS/HSM; the metadata directory holds only wrapped DEKs and key references. The identity mount holds only credentials or tokens needed to authenticate to KMS, not master keys.

Permissions should be separated:

- The runtime service reads/writes the data root per business logic.
- The runtime service may call KMS only for the specific keys and operations needed.
- The web server never reads the data root or secret mounts.
- Deploy accounts lack permission to decrypt production data by default.
- Backup agents copy ciphertext and metadata; they do not need plaintext DEKs.
- Security administrators manage key policies separately from application operators.

If runtime, deploy, and backup share one high-privilege account, the key/data boundary weakens significantly.

## 7. Use Workload Identity Instead of Embedded Credentials

Applications should authenticate to KMS using workload identities:

- Cloud workload identities or instance roles.
- Service accounts bound to pods/containers.
- Platform managed identities.
- Short-lived certificates or credentials issued by an identity system.

Avoid embedding KMS API keys inside JARs, source code, images, or public configuration files. Minimize long-lived credentials in environment variables since they can appear in process inspection, crash dumps, or diagnostic output.

If secret mounts are needed, mount them only into processes that need them, at non-public paths with minimum read permissions. Never put secrets into logs, exception messages, or telemetry.

## 8. Choosing Authenticated Encryption Algorithms

For file storage, prefer authenticated encryption with associated data (AEAD), such as AES-GCM.

AEAD provides:

- Confidentiality: contents are encrypted.
- Integrity: detects ciphertext modification.
- Authenticity: verifies data matches the key and authenticated metadata.
- AAD: protects unencrypted metadata that must still be authenticated.

Never use AES/ECB. Never use unauthenticated CBC paired with an unkeyed custom checksum instead of authentication. If legacy format compatibility is needed, plan a migration to AEAD and never silently downgrade when verification fails.

AES-GCM requires unique nonces under the same key. When each DEK encrypts only a single object or controlled amount of data, nonce management is simpler. For large chunked data, establish explicit per-chunk nonce rules.

## 9. Nonce/IV Must Be Unique Under the Same Key

AES-GCM commonly uses 96-bit nonces. Nonces do not need to be secret; you must ensure they never repeat under the same DEK.

Reusing a nonce under the same key can reveal relationships between plaintexts and severely compromise authentication. This is a design flaw that can break security even when ciphertext appears valid.

Principles:

- Generate nonces using an appropriate `SecureRandom`.
- Use a fresh nonce for every re-encryption.
- Never reuse a nonce when retrying after an error or crash.
- Never clone an encrypted object and edit plaintext while keeping the old nonce.
- For chunked encryption, each chunk needs its own nonce or a durably managed, non-repeating counter.
- Bound the amount of data and number of encryptions per key per algorithm/provider recommendations.

A simple option is generating a new DEK per file or segment and using a 12-byte random nonce for that encryption. Random nonces carry collision probability; do not use one DEK for unbounded numbers of objects/chunks. If a single DEK encrypts many chunks, limit usage count per algorithm/provider guidance or use a unique durably managed counter. When a DEK spans multiple chunks, the format must bind chunk indexes and enforce clear nonce uniqueness rules.

## 10. AAD Binds Ciphertext to the Right Object

AAD (Additional Authenticated Data) is metadata that is authenticated without being encrypted. Examples:

- `storeId`.
- `tenantId`.
- `objectId`.
- `generationId`.
- `formatVersion`.
- `schemaVersion`.
- Purpose or data class.

If someone copies tenant A's ciphertext into tenant B's metadata, the differing AAD causes GCM verification to fail.

AAD must use canonical encoding. Avoid ambiguous string concatenation such as `"ab" + "c"` versus `"a" + "bc"`. Use length-prefixing, versioned binary encoding, or canonical serialization.

Do not include arbitrarily mutable metadata in AAD unless there is a plan to re-encrypt ciphertext. When rewrapping a DEK, the wrapped DEK and KEK version can change without re-encrypting the payload; therefore, separate immutable object metadata from key-management metadata that may be updated independently.

## 11. Designing Envelope Metadata

An envelope metadata structure might look like:

~~~json
{
  "envelopeVersion": 1,
  "algorithm": "AES-256-GCM",
  "nonce": "base64...",
  "tagLengthBits": 128,
  "ciphertextFile": "object-7f31.enc",
  "wrappedDek": "base64...",
  "kekId": "kms/file-store-prod",
  "kekVersion": "7",
  "storeId": "orders-main",
  "tenantId": "tenant-42",
  "objectId": "object-7f31",
  "generationId": "gen-000042",
  "schemaVersion": 4
}
~~~

Metadata must identify the algorithm, envelope version, nonce, tag, wrapped DEK, and key identifiers. Avoid storing only a `"current"` alias if historical decryption must be reproducible; store the exact key ID and version returned by KMS.

The wrapped DEK is not a plaintext secret, yet still requires integrity and access control protection. Never let clients modify metadata to trick KMS into unwrapping another key or accessing another tenant's object.

## 12. Example AES-GCM Encryption in Java

The example below handles only content encryption using a securely supplied DEK. It does not implement KMS itself; the DEK must come from an envelope-encryption service and never be hardcoded.

~~~java
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

final class AeadFileCrypto {
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final SecureRandom RANDOM = new SecureRandom();

    static final class EncryptedPayload {
        private final byte[] nonce;
        private final byte[] ciphertextAndTag;

        EncryptedPayload(byte[] nonce, byte[] ciphertextAndTag) {
            this.nonce = nonce.clone();
            this.ciphertextAndTag = ciphertextAndTag.clone();
        }

        byte[] nonceCopy() {
            return nonce.clone();
        }

        byte[] ciphertextAndTagCopy() {
            return ciphertextAndTag.clone();
        }
    }

    static EncryptedPayload encrypt(
            byte[] plaintext,
            SecretKey dek,
            byte[] aad) throws GeneralSecurityException {

        if (plaintext == null || dek == null || aad == null) {
            throw new IllegalArgumentException("Missing plaintext, DEK, or AAD");
        }

        byte[] nonce = new byte[NONCE_BYTES];
        RANDOM.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.ENCRYPT_MODE,
                dek,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad);

        byte[] ciphertextAndTag = cipher.doFinal(plaintext);
        return new EncryptedPayload(nonce, ciphertextAndTag);
    }

    static byte[] decrypt(
            byte[] ciphertextAndTag,
            byte[] nonce,
            SecretKey dek,
            byte[] aad) throws GeneralSecurityException {

        if (ciphertextAndTag == null || dek == null || aad == null
                || nonce == null || nonce.length != NONCE_BYTES) {
            throw new IllegalArgumentException("Invalid ciphertext, DEK, AAD, or nonce");
        }

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.DECRYPT_MODE,
                dek,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad);

        // AEADBadTagException is thrown if ciphertext or AAD was modified.
        return cipher.doFinal(ciphertextAndTag);
    }
}
~~~

With GCM, `doFinal()` outputs ciphertext together with the authentication tag. The format must define explicitly whether the tag is appended or stored separately. Never slice off a tag without confirming exact lengths.

In production, validate input sizes before allocating, use streaming/chunking for large files, and never return plaintext before authentication succeeds.

The sample envelope lists `AES-256-GCM` as the algorithm, so the key service must supply a 256-bit AES DEK and the runtime/provider must support that configuration. If policy selects `AES-128-GCM`, metadata must record the exact actual algorithm and key size; readers must never guess from ciphertext length.

## 13. Defining Canonical AAD Encoding

One way to construct AAD is writing fields in a fixed order with length prefixes:

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

final class FileAad {
    static byte[] encode(
            String storeId,
            String tenantId,
            String objectId,
            String generationId,
            int envelopeVersion,
            int schemaVersion) throws IOException {

        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(bytes)) {
            out.writeInt(envelopeVersion);
            out.writeInt(schemaVersion);
            writeText(out, storeId);
            writeText(out, tenantId);
            writeText(out, objectId);
            writeText(out, generationId);
        }
        return bytes.toByteArray();
    }

    private static void writeText(DataOutputStream out, String value)
            throws IOException {
        if (value == null) {
            throw new IllegalArgumentException("AAD field must not be null");
        }
        byte[] encoded = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(encoded.length);
        out.write(encoded);
    }
}
~~~

Field order is part of the format contract. When modifying the AAD structure, increment the envelope version and keep readers compatible with older versions.

Do not include wrapped DEK or KEK version in AAD if rewrap procedures need to update them without re-encrypting ciphertext. Instead, bind them via KMS encryption context and separate metadata integrity controls.

## 14. Binding Wrapped DEKs to the Right Tenant and Object

When calling KMS to wrap/unwrap DEKs, use encryption context or context binding if supported by the service. Context can include store ID, tenant ID, object ID, and generation ID.

KMS must check the context on unwrap. This prevents a wrapped DEK from being misused for another object when policies/contexts are designed properly.

Rules:

- Take tenant ID from a trusted authorization context, not directly from client input.
- Object ID must match verified metadata.
- KMS key policies restrict service identities, keys, and operations.
- Never allow callers to arbitrarily pick a KEK ID.
- Record audit events for generate, encrypt, decrypt, unwrap, rotate, and disable.
- Never log plaintext DEKs or plaintext data in audit logs.

If the KMS lacks encryption context support, the application must implement metadata binding and additional authorization checks.

## 15. Structuring the Key Management API in the Application

Do not let every module call KMS directly or read key files independently. Create a centralized abstraction:

~~~java
import java.security.GeneralSecurityException;
import javax.crypto.SecretKey;

interface DataKeyService {
    DataKey generate(String tenantId, String objectId, String generationId)
            throws GeneralSecurityException;

    SecretKey unwrap(
            byte[] wrappedDek,
            String kekId,
            String kekVersion,
            String tenantId,
            String objectId,
            String generationId)
            throws GeneralSecurityException;
}

final class DataKey {
    private final SecretKey plaintextKey;
    private final byte[] wrappedKey;
    private final String kekId;
    private final String kekVersion;

    DataKey(
            SecretKey plaintextKey,
            byte[] wrappedKey,
            String kekId,
            String kekVersion) {
        this.plaintextKey = plaintextKey;
        this.wrappedKey = wrappedKey.clone();
        this.kekId = kekId;
        this.kekVersion = kekVersion;
    }

    SecretKey plaintextKey() {
        return plaintextKey;
    }

    byte[] wrappedKeyCopy() {
        return wrappedKey.clone();
    }

    String kekId() {
        return kekId;
    }

    String kekVersion() {
        return kekVersion;
    }
}
~~~

A real implementation calls the KMS/HSM SDK, checks identities and contexts, applies bounded timeouts/retries, and translates errors into clear types.

Never hold a singleton containing a plaintext DEK for the entire application. `DataKey` should exist only for the scope of an operation or a tightly controlled short-lived cache.

## 16. Never Write Plaintext Keys to Data Files or Logs

Locations that must never hold plaintext keys:

- The data root and segment directories.
- The public root and web assets.
- Source code, JARs, container images.
- Git repositories and build artifacts.
- Logs, audit logs, tracing spans, or crash reports.
- Configuration files backed up alongside data.
- Command-line arguments or deploy scripts.
- Test fixtures used in real environments.

If wrapped DEKs must be written to sidecars, write only the KMS-wrapped form and minimal metadata. Protect sidecar read/write permissions to prevent replacement, deletion, or metadata rollback.

Never print `SecretKey` objects or key byte arrays when debugging. Never log full KMS requests/responses if payloads contain key material.

## 17. Managing Plaintext Keys in Memory

Plaintext DEKs must exist in the process for encryption/decryption, so minimize their lifetime and scope:

- Unwrap only after authorization succeeds.
- Never keep keys in unbounded global maps.
- Limit lifetime and number of requests sharing a key.
- Never put keys into thread-locals or long-lived task queues.
- Minimize copying key byte arrays.
- Clear controllable byte arrays after use.
- Never capture heap dumps in production without protective procedures.

In Java, zeroization is not absolute: GC, JIT, providers, and object copies can create copies outside application control. `Arrays.fill()` reduces the retention window of application-owned buffers rather than proving all copies have vanished.

When using an HSM or provider supporting non-exportable key operations, the amount of key material appearing on the heap can be reduced. Evaluate the APIs and performance of the actual provider.

## 18. KEK Rotation vs. DEK Rotation

Two rotation types are often confused:

**KEK rotation:** replacing the key used to wrap DEKs. Payload ciphertext does not change; the DEK is unwrapped under the old KEK and rewrapped under the new KEK.

**DEK rotation:** replacing the key that actually encrypts payloads. Data must be decrypted using the old DEK and re-encrypted using a new DEK, generating a new nonce and verifying the new ciphertext.

| Operation | Ciphertext Payload | Wrapped DEK | Cost |
| --- | --- | --- | --- |
| Rewrap DEK on KEK change | Unchanged | Changes | Typically lower |
| Re-encrypt on DEK change | Changes | Changes | Reads/writes all data |
| Change KMS alias | Does not necessarily change | Does not necessarily change | Insufficient to prove rotation occurred |

Renaming a `"current"` alias does not mean old data has been rewrapped or re-encrypted. Track the key version bound to each object.

## 19. Rewrap Workflow for KEK Rotation

A safe rewrap workflow:

1. Select the set of objects using the old KEK version.
2. Verify ciphertext and metadata before making changes.
3. Call KMS to unwrap the DEK using the old key version and exact encryption context.
4. Call KMS to wrap the DEK using the new KEK version.
5. Create new envelope metadata with the new wrapped DEK and key version.
6. Write temporary metadata, force, and publish atomically.
7. Re-read the new metadata and test unwrapping to verify.
8. Record audit logs and update rotation inventory.
9. Retain ability to unwrap with the old key during the rollback window.
10. Disable/destroy the old key only after all necessary objects, replicas, and backups have been processed.

You do not need to decrypt and re-encrypt payloads when changing only the KEK, as long as the DEK and payload algorithm remain unchanged.

If a crash occurs mid-rewrap, the old metadata must still remain usable. Use generation metadata or atomic replacement to avoid half-written sidecars.

Rewrapping is routine operational rotation, not a sufficient remedy when the old KEK has been compromised. Someone with a copy of the wrapped DEK and the compromised KEK could already unwrap the DEK. When KEK compromise is suspected, assess the scope of affected objects/backups and typically generate new DEKs, re-encrypt payloads, revoke permissions, and handle the old key per the incident plan.

## 20. Re-encrypt Workflow for DEK Rotation

When a DEK is suspected compromised or policy requires rotating DEKs:

1. Select target objects and generations.
2. Read old ciphertext and metadata.
3. Unwrap the old DEK via KMS.
4. Verify the GCM tag before using plaintext.
5. Generate a new DEK and a new nonce.
6. Re-encrypt plaintext using fresh AEAD.
7. Write the new ciphertext to a temp file/new generation.
8. Force and verify test decryption.
9. Publish metadata pointing to the new ciphertext.
10. Retain old versions during the rollback window per policy, yet isolate them if the key was compromised.
11. Delete old versions and retire the old DEK once conditions are met.

If the old key was compromised, keeping old versions for rollback can prolong exposure. Retention decisions must balance forensic investigation, recovery, and containment.

If rotating KEKs on schedule without KEK compromise, rewrapping is usually sufficient. If the old KEK or DEK is compromised, only re-encrypting under a new DEK produces ciphertext no longer dependent on the potentially exposed DEK; additionally review older backups and replicas because they still hold ciphertext and old wrapped DEKs.

## 21. Backups and Restores Must Include Key Workflows

Ciphertext backups do not need to hold plaintext KEKs. However, backups must retain sufficient metadata for future decryption:

- Ciphertext and authentication tag.
- Nonce.
- Wrapped DEK.
- KEK ID and key version.
- Envelope/format version.
- AAD metadata or fields required to reconstruct exact AAD.
- Manifest, sequence, and checksum/digest.

A backup with ciphertext whose key version was deleted may be unrecoverable. Key retention must therefore at least match backup retention periods and legal requirements.

Restore drills must verify both sides: reading the backup and ensuring the restore identity can unwrap the required keys. Do not verify only that files exist or ciphertext checksums match.

## 22. Handling KMS Unavailability

KMS can time out, hit rate limits, lose connectivity, or deny access due to policy. Applications must distinguish key-management failures from data corruption:

| Scenario | Handling |
| --- | --- |
| KMS timeout | Retry with backoff/jitter and deadline |
| KMS rate limit | Bound concurrency and back off |
| Access denied | Fail closed, alert on policy/identity |
| Key disabled | Stop decryption and follow administrative procedures |
| Key version missing | Report recoverability error; do not pick another key automatically |
| Corrupted wrapped DEK | Inspect metadata/backup; do not guess |
| GCM tag mismatch | Treat as integrity/authentication failure |
| KMS unavailable on write | Do not ACK object without a valid DEK |

Never fall back to plaintext mode when KMS fails. Never try decrypting with an arbitrary default key. Never classify a KMS error as file corruption without evidence.

## 23. Revoking, Disabling, and Destroying Keys

Key-management actions carry different levels of impact:

- **Disable:** temporarily prevents key usage; can be re-enabled per policy.
- **Revoke access:** removes access rights for an identity or principal.
- **Schedule deletion:** schedules destruction with a waiting period.
- **Destroy:** irreversible destruction; data remaining only as ciphertext may become permanently unreadable.

Before destroying a key version, inventory all dependent objects, replicas, archives, and backups. Require approvals, auditing, retention checks, and recovery procedures.

Crypto-shredding deletes/destroys keys to render ciphertext undecryptable. Perform it only after verifying the exact data scope and retention obligations. Destroying the wrong KEK can wipe out data across multiple tenants or years of backups.

## 24. Key Caching and Usage Limits

Calling KMS for every record can increase latency and cost. Plaintext DEKs can be cached briefly, yet cached keys and policies require limits:

- Cache keys by tenant/object/generation/key version.
- Short TTL and bounded entry/byte counts.
- Purge caches when keys are disabled or permissions are revoked.
- Never share DEKs across tenants without an explicit isolation design.
- Never log key values or cache contents.
- Use single-flight deduplication for concurrent identical unwrap requests.
- Track key lifetime and invocation counts.

Caching plaintext DEKs extends the duration keys remain in process memory. If the threat model requires near-instant revocation, avoid long caches or use providers/HSMs with suitable controls.

## 25. Chunked Encryption for Large Files

Never read multi-gigabyte files entirely into the heap just to encrypt in one shot. Split them into independent chunks, each protected with AEAD.

A chunked format might look like:

~~~text
File header:
  formatVersion
  objectId
  generationId
  keyId/version
  wrapped DEK
  chunkSize

Chunk 0:
  chunkIndex
  nonce
  ciphertext
  tag

Chunk 1:
  chunkIndex
  nonce
  ciphertext
  tag

...

Authenticated footer:
  chunkCount
  totalPlaintextLength
  digest/manifest
~~~

Each chunk's AAD should include `objectId`, `generationId`, `chunkIndex`, and `formatVersion`. Nonces must be unique under the same DEK; you can use independent random nonces or a durably stored counter-based nonce generation scheme.

Do not authenticate individual chunks while ignoring chunk order or count. The footer/manifest must authenticate `chunkCount`, total length, and generation to detect missing, duplicated, or reordered chunks.

For random reads, return a chunk only after its GCM tag verifies. When full-file completeness is required, additionally verify the footer and manifest.

## 26. Write Ordering to Avoid Exposing Half-Encrypted Files

Workflow for creating an encrypted object:

~~~text
Generate DEK from KMS
      |
      v
Generate nonce and metadata
      |
      v
Encrypt into temp file
      |
      v
Write wrapped DEK + envelope metadata
      |
      v
Force ciphertext and metadata
      |
      v
Verify format/tag/length
      |
      v
Atomic publish file + manifest
      |
      v
ACK caller
~~~

If ciphertext and metadata live in two separate files, a commit protocol is needed for both. You can bundle metadata in a single envelope file or use an immutable generation directory and publish a manifest pointer last.

Never overwrite active ciphertext before the new version is complete. If a crash happens mid-way, recovery must stay on the old generation or classify temp files as orphans.

## 27. KMS Access Control and Auditing

Access permissions should follow least privilege:

- Encrypt/generate DEK only for services that need to write.
- Decrypt/unwrap only for services that need to read.
- Rotate/re-encrypt only for approved administrative jobs.
- Disable/destroy only for dedicated key administrators.
- Audit viewers can read events without altering key policies.

Monitor events:

- Key generation and key version creation.
- Encrypt/decrypt or wrap/unwrap calls.
- Access denied and rate-limit events.
- Key disable, enable, rotation, and scheduled deletion.
- Principal, tenant, object ID, and request ID.
- Key policy and IAM role changes.

Audit logs must never record plaintext keys, secrets, or plaintext data. Alert when a service identity decrypts an anomalous number of objects or accesses out-of-scope tenants.

## 28. Testing Encryption, Rotation, and Recovery

| Scenario | What to Verify |
| --- | --- |
| Encrypt then decrypt | Plaintext recovers accurately |
| Flip one bit in ciphertext | GCM tag verification fails |
| Modify nonce | Decryption fails |
| Modify AAD/object ID | Authentication fails |
| Use another tenant's wrapped DEK | KMS context rejects |
| KMS access denied | No plaintext fallback |
| KMS timeout | Bounded retries; no ACK for uncommitted writes |
| Rewrap KEK | Ciphertext payload unchanged; DEK still unwraps |
| Re-encrypt DEK | New ciphertext decrypts properly; new nonce |
| Crash while writing temp | Old generation remains readable |
| Crash after publish before ACK | Idempotent retry |
| Backup/restore | Restore identity unwraps required key versions |
| Key version disabled | Fails closed and alerts properly |
| DEK cache TTL expires | Re-unwraps per policy |
| Permission revoked | Cache/key usage bounded per SLA |
| Missing/reordered chunk | Footer/manifest detects it |
| Rotation during active readers | Old readers finish per policy without premature key loss |

Tests must use a KMS sandbox or dedicated test keys. Never put production keys into fixtures, logs, or test pipelines.

## 29. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Storing plaintext keys next to ciphertext | Anyone reading data root can decrypt | Use envelope encryption and KMS/HSM |
| Embedding keys in JARs/images | Hard to rotate; easily leaked on distribution | Workload identity and key service |
| Using one DEK system-wide | Excessive blast radius on key leak | Per-object/segment/tenant DEK policy |
| Using AES-GCM with repeated nonces | Breaks security guarantees | Unique nonce under every DEK |
| Skipping metadata authentication | Allows swapping objects/tenants | AAD and KMS encryption context |
| Encrypting without authentication | Cannot reliably detect ciphertext tampering | Use AEAD |
| Changing alias without rewrapping | Objects still rely on old key versions | Per-object inventory |
| Destroying keys before backups expire | Backups become unrestorable | Tie key retention to backup retention |
| Caching plaintext DEKs indefinitely | Expands key exposure window and scope | TTL, size limits, revocation handling |
| Using a default key when KMS fails | Corrupts semantics and masks errors | Fail closed |
| Backing up ciphertext without metadata | Cannot reconstruct AAD or unwrap | Back up envelope metadata too |
| Overwriting encrypted files in place | Crashes can lose valid versions | Temp + force + publish |
| Logging keys in debug logs | Leaks secrets outside data root | Redaction and secret-safe logging |

## 30. Pre-Production Checklist

| Question | Required Outcome |
| --- | --- |
| Are ciphertext and KEK separated? | KEK in KMS/HSM/secret boundary |
| Is envelope encryption used? | Separate DEK; KEK wraps DEK |
| Is encryption authenticated? | AEAD such as AES-GCM |
| Are nonces unique under each DEK? | Policy and tests in place |
| Does AAD bind object/tenant/generation? | Metadata cannot be swapped |
| Does wrapped DEK store key ID/version? | Historical decryption works |
| Does runtime identity follow least privilege? | Calls only required KMS operations |
| Are credentials absent from code/images? | None embedded |
| How long do plaintext DEKs live? | Short scope, bounded cache |
| Are KEK and DEK rotations separated? | Distinct rewrap and re-encrypt flows |
| Do backups keep full key metadata? | Restorable with required key versions |
| Is key retention tied to backup retention? | Keys not destroyed prematurely |
| Are disable/revoke/destroy workflows defined? | Inventory, approvals, and audit |
| Does KMS failure fail closed? | No plaintext fallback |
| Do large files use chunked AEAD? | Nonce/AAD/footer authenticated |
| Does publishing encrypted files use an atomic protocol? | Temp, force, verify, manifest |
| Are key operations audited? | Principal and object scope recorded |
| Have rotation, restore, and compromise been tested? | Operational evidence exists |

Storage encryption creates a meaningful security boundary only when keys are managed independently of ciphertext. Envelope encryption lets data use DEKs while KEKs stay in KMS/HSM; metadata holds wrapped DEKs, key versions, nonces, and required authentication context. When pairing AEAD with unique nonces and object-bound AAD, constraining KMS permissions via workload identities, distinguishing rewrap from re-encrypt, and aligning key retention with backup lifecycles, systems can encrypt data while remaining rotatable, restorable, and auditable.
