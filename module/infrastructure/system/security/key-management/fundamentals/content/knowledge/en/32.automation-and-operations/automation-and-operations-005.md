# Key version rollout

**Key version rollout** is the process of introducing a new key version into a system, migrating applications and workloads to use that version in phases, while maintaining the ability to process data protected by previous versions. This process typically occurs during key rotation, algorithm migration, key compromise remediation, or to satisfy security policies.

Creating a new key version does not mean all data has been switched to the new key. Old ciphertexts still depend on the key that encrypted them. Applications must know which version to use for new encryption operations and which version to use to decrypt existing data.

A common rollout strategy is **single-write, multi-read**: after cutover, the system encrypts new data only with the active key version, while remaining able to read data encrypted with older versions still permitted for use. Afterward, the organization can re-encrypt older data as planned before disabling or destroying the old key.

A safe rollout requires coordinating key management, applications, data metadata, KMS/HSM, caches, backups, monitoring, and rollback procedures. Changing an alias or configuration in only one place can leave remaining consumers using the old version or losing the ability to decrypt data.

## 1. What is a key version?

A key version is a specific version of key material or a key managed within a versioned lifecycle. Each version has its own identifier and metadata such as algorithm, state, creation timestamp, intended purpose, and access policy.

For example, a data encryption key may have these versions:

| Key version | State | Role |
|---|---|---|
| v1 | Decrypt-only | Decrypts previously encrypted data |
| v2 | Active | Encrypts new data and decrypts v2 data |
| v3 | Pending rollout | Created and undergoing testing before production use |

State names and version management capabilities depend on the KMS/HSM or platform. Some services have a key object with versions underneath; some represent each version as a separate key resource; some use aliases or a primary version to select the active key.

Distinguish between:

- **Key identity:** the stable identifier of the key object or logical key.
- **Key version ID:** the identifier of a specific version.
- **Alias:** a reference name that can point to a key or current version.
- **Key material:** the actual cryptographic material of the version.
- **Key metadata:** algorithm, state, usage, creation time, and management attributes.

Aliases prevent applications from changing configuration on every new version, yet encrypted data must still store enough information to identify the exact version upon decryption. Never rely on the current alias to decrypt old ciphertexts because the alias may have moved to another version.

## 2. Why roll out in phases?

Key version rollouts often involve multiple consumers and data created at different times. An instant switchover can disrupt services or render legacy data unreadable.

Common reasons for a rollout:

- **Scheduled rotation:** periodically replacing keys to limit how long a version is used.
- **Key compromise:** replacing a version suspected or confirmed to be exposed.
- **Algorithm migration:** transitioning from legacy algorithms or parameters to new configurations.
- **Policy change:** meeting requirements for key length, algorithm, storage region, or HSM.
- **Operational recovery:** replacing keys after system recovery or trust boundary changes.

Phased rollout enables compatibility testing, limits failure blast radius, and lets you observe each consumer's behavior. However, if the old key is compromised, the transition period must be shortened per the incident response plan. Do not keep an exposed key solely because standard rollout takes longer; separately evaluate risk acceptance, data re-encryption, and revocation.

## 3. Single-write, multi-read

The single-write, multi-read model separates two decisions:

- **Write version:** the version used to encrypt or protect new data.
- **Read versions:** the versions still permitted for decrypting or processing older data.

For example, when v2 is activated:

- All new encryption operations select v2.
- Legacy data tagged with key version v1 continues to be decrypted with v1.
- Data created after rollout carries key version v2.
- When v1 data is read and rewritten, the system can re-encrypt it with v2.

This model avoids migrating all data at once. It also allows deploying applications in groups: the new application version understands both v1 and v2, while older instances can remain in a controlled window before removal.

Do not let applications try every key sequentially until decryption succeeds. That increases cost, produces hard-to-audit behavior, and can mask metadata errors. Ciphertext must carry a key version ID or an identifier that resolves deterministically.

## 4. Metadata to attach to ciphertext

Every encrypted record must carry enough metadata for future decryption. Depending on the format, metadata may include:

- Record format version.
- Key ID or key version ID.
- Algorithm and parameter profile if the protocol allows multiple choices.
- Nonce or IV.
- Ciphertext and authentication tag.
- Encrypted data key if using envelope encryption.
- Context or metadata required to reconstruct AAD.

The key version ID must be stored alongside encrypted data. If only an alias is stored, once the alias moves to a new version, the application may not know which key old ciphertexts require.

With AEAD such as AES-GCM, metadata affecting decryption must be authenticated. Format version, key ID, tenant ID, or record ID can be placed in Additional Authenticated Data (AAD) using a canonical encoding. If metadata is tampered with, tag verification must fail instead of decrypting data in the wrong context.

Do not store secret key material in metadata. Key ID, version, and nonce can typically be public; an encrypted data key can be stored alongside ciphertext in envelope encryption. Read permissions for metadata and ciphertext must still obey the system's data policies.

## 5. Rollout state machine

A key version can move through the following management states:

1. **Created:** new version created but not yet used for production data.
2. **Validated:** algorithm, policy, permissions, backup/recovery, and compatibility verified.
3. **Canary:** a small group of workloads or percentage of traffic uses the new version.
4. **Active for write:** new version becomes the default encryption choice.
5. **Read-compatible:** old versions remain permitted for decryption during the transition window.
6. **Decrypt-only:** old version is no longer used for new encryption but retained to read old data.
7. **Retired:** version is no longer used in routine operations; decryption may be restricted to a dedicated workflow.
8. **Destroyed:** key material is destroyed per policy after handling all dependencies and retention requirements.

Actual state names and counts vary by system. Not every KMS provides canary or decrypt-only states at the key-version level; you may need to implement states in the application's control plane.

~~~text
Created -> Validated -> Canary -> Active for write
                                  |
                                  v
                         Old version: Decrypt-only
                                  |
                                  v
                         Dependency verification
                                  |
                                  v
                              Retired
                                  |
                                  v
                             Destroyed
~~~

Never transition an old version to an undecryptable state simply because the new rollout succeeded on a few instances. Verify all data, backups, replicas, offline consumers, and retention requirements before removing decryption capability.

## 6. Preparation before rollout

Before creating and activating a new version, catalog all components depending on the key:

- Applications and workloads performing encryption or decryption.
- Services using aliases, key IDs, or specific versions.
- Databases, object storage, message queues, and file archives holding ciphertexts.
- Envelope encryption metadata and encrypted data keys.
- Backups, snapshots, cross-region replicas, and long-term archival data.
- Batch jobs, infrequently run workers, offline consumers, and disaster recovery systems.
- Certificates, signatures, or tokens tied to asymmetric key pairs if within rollout scope.

Record the current version, policy, key usage, volume of dependent data, and baseline of encryption/decryption operations. Clearly identify owners, approvers, deployment schedule, success criteria, and stop conditions.

Verify whether the new version is compatible with all required providers and runtimes. If the KMS/HSM has different quotas, request limits, or latency across regions, assess them before routing heavy traffic.

## 7. Rollout phases

A controlled rollout workflow can be split into phases:

| Phase | Activities | Gate to proceed |
|---|---|---|
| Prepare | Create new version, policy, backup, and metadata | Version exists, policy is accurate |
| Validate | Test encrypt/decrypt, provider, permissions, and compatibility | Tests pass, audits complete |
| Deploy reader | Deploy application understanding the new version while still reading the old version | Consumers support format/version |
| Canary writer | Route a small set of writes to the new version | Error rate and latency within bounds |
| Expand | Gradually increase workloads or traffic using the new version | No severe errors, consumers stable |
| Promote | Set the new version as the default write version | All writers updated |
| Migrate | Re-encrypt old data if required by policy | Old dependencies reduced or zero |
| Retire old | Block new encryption with old version; retain decrypt per policy | No remaining writers and dependent data handled |
| Destroy | Destroy key material following an approved workflow | Recovery, retention, and audits confirmed |

It is not always necessary to re-encrypt all data immediately after promotion. In some systems, old data can continue to be decrypted using the old version until retention expires or it is read and rewritten. This decision depends on security policy, key condition, and operational cost.

## 8. Canary and progressive rollout

Canary rollout introduces the new version to a small scope before system-wide adoption. Selection can be by:

- A subset of workloads or service instances.
- A single tenant or data partition.
- One region or availability zone.
- A controlled percentage of requests.
- A test dataset that can be independently verified.

Monitor at least:

- Encryption success rate with the new version.
- Decryption rate per version.
- Policy, provider, invalid-parameter, and authentication tag errors.
- Latency and KMS/HSM request volume.
- Count of consumers still writing with the old version.
- Count of records missing a key version ID or carrying invalid metadata.

Do not observe only whether the application received a success response. Verify that created data actually contains the new version in metadata and can be decrypted with that exact version by other consumers.

If the canary produces errors, halt traffic expansion and preserve readability of both versions. Proceed only after identifying the root cause and obtaining test evidence.

## 9. Switching write version and preserving read compatibility

Once the new version qualifies, the control plane or application configuration can switch the write version. There must be a clear single source of truth so all writers read the same decision—such as versioned configuration, a managed key alias, or a KMS API.

Key considerations:

- Record the selected version when an operation starts.
- Do not switch versions mid-transaction or mid-batch.
- Update caches by version and apply appropriate TTLs.
- Handle instances that have not yet received the new configuration.
- Use optimistic concurrency or version checks to avoid two concurrent rollouts overwriting each other.
- Ensure the read path can resolve the old version throughout the entire transition period.

An instance may keep using the old write version if it caches configuration too long. Therefore, control cache TTLs, invalidation mechanisms, and observability of the actual version used in each request.

After switching the write version, retain read compatibility for legacy data. Do not remove the old key from the key resolver simply because the alias now points to the new version.

## 10. Re-encryption and data migration

Re-encryption is the process of decrypting data with the old version and re-encrypting it with the new version. It can be performed in two ways:

- **Bulk migration:** scanning and converting data in batches.
- **Lazy migration:** converting a record when it is read or updated in business flows.

Bulk migration allows measuring progress and shortening the time data depends on the old key, but can place heavy load on KMS/HSM and storage. Lazy migration reduces immediate load but can leave rarely accessed data dependent on the old version for a long time.

During migration:

1. Read metadata and identify the exact key version.
2. Verify permissions and state of the old version.
3. Decrypt data, keeping plaintext in memory only as needed.
4. Encrypt with the new write version.
5. Write the new ciphertext and metadata in a transaction or atomic update mechanism.
6. Verify the new data can be decrypted.
7. Record migration outcome and old/new versions without logging plaintext or keys.
8. Mark the record complete only after write and verification succeed.

If the application uses envelope encryption, you may only need to re-wrap the data encryption key (DEK) with the new key-encryption key (KEK) rather than decrypting and re-encrypting all data. This reduces cost but depends on envelope format and encrypted DEK management capabilities.

## 11. Envelope encryption in key version rollout

In envelope encryption, data is encrypted with a DEK; the DEK is protected by a KEK managed by the KMS/HSM. When rolling out a new KEK version, the system can re-wrap DEKs:

- Read the current encrypted DEK and old KEK version metadata.
- Call the KMS/HSM to unwrap the DEK using the old KEK.
- Request re-protecting the DEK using the new KEK version.
- Persist the new encrypted DEK along with the new key version ID.
- Leave the data ciphertext unchanged if the algorithm and DEK have not changed.

Re-wrapping does not alter plaintext or primary data ciphertext, yet remains sensitive because the DEK is handled during conversion. If the KMS supports internal re-encrypt or key-translation operations, prefer executing inside the service to avoid bringing DEKs back into the application.

Never delete the old KEK right after partial re-wrapping. Verify that all encrypted DEKs, backups, snapshots, archives, and replicas have been migrated or have a retention plan for the old version.

## 12. Rollback when a rollout fails

Rollback must be designed before rollout begins. It may require reverting the write pointer to the previous version, halting batch migration, or redeploying a compatible application version.

A critical rule: **rolling back the write version does not make ciphertexts already created with the new version decryptable by the old version**. If new data has already been encrypted with v2, the system must retain decryption capability for v2 even when reverting the write version to v1.

Safe rollback typically includes:

- Stopping canary or rollout expansion.
- Switching writers back to the verified stable version if policy permits.
- Keeping both v1 and v2 in the read resolver.
- Never deleting ciphertexts or metadata created during the rollout window.
- Identifying which data was migrated and which was not.
- Restoring application configurations and caches in a version-controlled manner.
- Investigating the failure and retrying migration only after a remediation plan exists.

If the cause is key compromise, never roll back to the exposed key solely to restore service. In that case, a dedicated incident response workflow is required: revoke permissions, isolate principals, replace the key, assess affected data, and recover with a clean key.

## 13. Retirement and destruction of old versions

Retirement means ceasing use of an old version in normal operations. Destruction means irreversibly destroying key material or acting per KMS/HSM capabilities.

Before retiring or destroying, verify:

- No writers remain encrypting with the old version.
- No ciphertexts remain needing that version for reading, or a handling plan exists.
- Backups, snapshots, archives, and replicas have been converted or have alternative recovery paths.
- Offline consumers and long-running batch jobs have been updated.
- Audit and retention policies do not require keeping verification or decryption capabilities.
- Disaster recovery procedures have been tested with remaining versions.
- Required approvals and evidence have been recorded.

For signing keys, public keys and certificates may still need to be kept to verify previously generated signatures, even after the private key stops signing. For encryption keys, destroying key material before the retention period ends can render backup data undecryptable. Distinguish stopping usage, disabling, revoking, scheduling deletion, and destruction.

## 14. Java: storing key version in envelope metadata

Applications should store the key version ID alongside ciphertext. The following example describes an abstraction for a KMS/HSM; the adapter may perform AES-GCM directly via a provider or use envelope encryption with a DEK.

~~~java
import java.security.SecureRandom;

public final class VersionedEncryption {
    private static final int FORMAT_VERSION = 1;
    private static final int NONCE_BYTES = 12;

    private static final SecureRandom RANDOM = new SecureRandom();

    private VersionedEncryption() {
    }

    public interface KeyVersionClient {
        String currentWriteVersion();

        byte[] encrypt(
                String keyVersionId,
                byte[] plaintext,
                byte[] nonce,
                byte[] aad) throws Exception;

        byte[] decrypt(
                String keyVersionId,
                byte[] ciphertextAndTag,
                byte[] nonce,
                byte[] aad) throws Exception;
    }

    public static final class EncryptedPayload {
        private final int formatVersion;
        private final String keyVersionId;
        private final byte[] nonce;
        private final byte[] ciphertext;

        public EncryptedPayload(
                int formatVersion,
                String keyVersionId,
                byte[] nonce,
                byte[] ciphertext) {
            this.formatVersion = formatVersion;
            this.keyVersionId = keyVersionId;
            this.nonce = nonce.clone();
            this.ciphertext = ciphertext.clone();
        }

        public int formatVersion() {
            return formatVersion;
        }

        public String keyVersionId() {
            return keyVersionId;
        }

        public byte[] nonce() {
            return nonce.clone();
        }

        public byte[] ciphertext() {
            return ciphertext.clone();
        }
    }

    public static EncryptedPayload encrypt(
            KeyVersionClient keys,
            byte[] plaintext,
            byte[] context) throws Exception {

        String versionId = keys.currentWriteVersion();

        byte[] nonce = new byte[NONCE_BYTES];
        RANDOM.nextBytes(nonce);

        byte[] aad = buildAad(FORMAT_VERSION, versionId, context);
        byte[] ciphertext = keys.encrypt(
            versionId,
            plaintext,
            nonce,
            aad
        );

        return new EncryptedPayload(
            FORMAT_VERSION,
            versionId,
            nonce,
            ciphertext
        );
    }

    public static byte[] decrypt(
            KeyVersionClient keys,
            EncryptedPayload payload,
            byte[] context) throws Exception {

        if (payload.formatVersion() != FORMAT_VERSION) {
            throw new IllegalArgumentException("Unsupported payload format");
        }

        byte[] aad = buildAad(
            payload.formatVersion(),
            payload.keyVersionId(),
            context
        );

        return keys.decrypt(
            payload.keyVersionId(),
            payload.ciphertext(),
            payload.nonce(),
            aad
        );
    }

    private static byte[] buildAad(
            int formatVersion,
            String keyVersionId,
            byte[] context) throws Exception {

        java.io.ByteArrayOutputStream buffer =
            new java.io.ByteArrayOutputStream();

        java.io.DataOutputStream output =
            new java.io.DataOutputStream(buffer);

        output.writeInt(formatVersion);
        output.writeUTF(keyVersionId);
        output.writeInt(context.length);
        output.write(context);
        output.flush();

        return buffer.toByteArray();
    }
}
~~~

Key points in the example:

- Encrypt always queries the client's current write version.
- `EncryptedPayload` stores key version ID, nonce, format version, and ciphertext.
- Decrypt selects the key version from payload metadata rather than the active alias.
- Format version and key version ID are included in AAD so metadata cannot be altered while still passing AEAD authentication.
- `KeyVersionClient` is the boundary to the KMS/HSM; the application does not need to receive raw key material.

The example assumes the adapter performs AEAD authentication properly and ensures nonces never repeat under the same key. In distributed environments, nonces need an allocation strategy suited to throughput and instance count. If envelope encryption is used, the payload typically also stores the encrypted DEK and KEK version metadata.

## 15. Java: controlled batch migration

Migration must be idempotent so it can resume after failures or restarts. Each record should track its current version and migration state. Updates must use optimistic locking or compare-and-set to avoid overwriting newer modifications.

~~~java
import java.security.MessageDigest;

public final class KeyMigration {
    private KeyMigration() {
    }

    public interface PayloadStore {
        EncryptedRecord load(String recordId);

        boolean replaceIfVersionMatches(
                String recordId,
                String expectedKeyVersion,
                EncryptedRecord replacement);
    }

    public interface VersionedCrypto {
        byte[] decrypt(EncryptedRecord record) throws Exception;

        EncryptedRecord encryptWithCurrentVersion(
                String recordId,
                byte[] plaintext) throws Exception;
    }

    public static final class EncryptedRecord {
        private final String keyVersion;
        private final byte[] payload;

        public EncryptedRecord(String keyVersion, byte[] payload) {
            this.keyVersion = keyVersion;
            this.payload = payload.clone();
        }

        public String keyVersion() {
            return keyVersion;
        }

        public byte[] payload() {
            return payload.clone();
        }
    }

    public static boolean migrate(
            String recordId,
            String targetVersion,
            PayloadStore store,
            VersionedCrypto crypto) throws Exception {

        EncryptedRecord current = store.load(recordId);

        if (targetVersion.equals(current.keyVersion())) {
            return true;
        }

        byte[] plaintext = crypto.decrypt(current);

        try {
            EncryptedRecord replacement =
                crypto.encryptWithCurrentVersion(recordId, plaintext);

            if (!targetVersion.equals(replacement.keyVersion())) {
                throw new IllegalStateException(
                    "Write version changed during migration"
                );
            }

            byte[] verified = crypto.decrypt(replacement);
            try {
                if (!MessageDigest.isEqual(plaintext, verified)) {
                    throw new IllegalStateException(
                        "Migration verification failed"
                    );
                }
            } finally {
                java.util.Arrays.fill(verified, (byte) 0);
            }

            return store.replaceIfVersionMatches(
                recordId,
                current.keyVersion(),
                replacement
            );
        } finally {
            java.util.Arrays.fill(plaintext, (byte) 0);
        }
    }
}
~~~

This is an illustrative migration contract. Real implementations must handle missing records, conflict retries, auditing, rate limiting, and KMS/HSM errors. If compare-and-set fails, the record may have been updated by another request; the migration worker must re-read and decide whether to proceed.

Do not mark migration successful solely because encryption returned data. Verify version metadata, integrity, and readability per testing procedures. For critical data, you may need to write the new copy to a staging area, verify it, and then atomically swap the record pointer.

## 16. Monitoring and rollout completion criteria

Rollout requires metrics to confirm the system actually transitioned. Useful metrics:

- Encryption requests by key version.
- Decryption requests by key version.
- Error rate by operation and version.
- KMS/HSM latency and throttling.
- Count of records still dependent on the old version.
- Count of encrypted DEKs re-wrapped.
- Count of consumers still using old aliases or configurations.
- Migration successes, failures, retries, and conflicts.
- Requests rejected due to key state or policy.
- Backup and recovery status across active versions.

Promotion criteria may require a canary with zero severe errors, latency within threshold, all writers supporting the new format, and audits recording the right version. Retirement criteria must be stricter: no old writers remain, dependent data is handled, backups have been assessed, and recovery has been tested.

Do not use a single metric such as "100% of writers switched" to conclude the old version can be destroyed. A rarely accessed archive or multi-month-old backup may still need the old key.

## 17. Incident handling during rollout

| Incident | Possible cause | Action |
|---|---|---|
| Decrypt fails after promotion | Reader does not support new version or resolver misconfigured | Keep both old and new versions, inspect metadata and adapters |
| Some instances still encrypt with old version | Un-updated cache or configuration | Halt promotion, update cache/invalidation, and verify writers |
| KMS/HSM throttling | Canary or migration generating excessive requests | Slow down rate, backoff, limit concurrency |
| Migration overwrites newer data | Missing optimistic locking | Use compare-and-set and re-read on conflict |
| Alias points to wrong version | Wrong control-plane update or race condition | Restore pointer safely, inspect actual key ID |
| Backups cannot be decrypted | Backups depend on retired old version | Restore read permissions for old version via approved workflow |
| New key version suspected exposed | Credentials, policy, or key material compromised | Stop rollout, revoke permissions, and trigger incident response |
| Partial DEK re-wrap failure | KMS error or inconsistent envelope data | Persist per-record state, idempotent retry, keep old KEK |

During an incident, preserve the ability to decrypt valid data and keep audit evidence. Never delete old key versions, encrypted DEKs, or metadata merely to clean up rollout state.

## 18. Common mistakes and how to avoid them

| Mistake | Consequence | Prevention |
|---|---|---|
| Switching alias and treating rollout as done | Consumer caches or old ciphertexts go unhandled | Track writers, readers, and version metadata |
| Omitting key version ID from ciphertext | Cannot select the right key to decrypt | Store version ID or immutable identifier in envelope |
| Readers supporting only the new version | Legacy data becomes undecryptable | Maintain multi-read during transition |
| Leaving writers on old version too long | New data keeps depending on the old key | Monitor encrypts by version and block old writers |
| Destroying old key right after promotion | Backups or archives may lose decryption capability | Inventory dependencies and retention before destruction |
| Rolling back writer while dropping new-version reader | Data created during canary becomes unreadable | Keep readers for every version that produced ciphertext |
| Non-atomic re-encryption | Data loss or metadata mismatch | Transactions, staging, or compare-and-set |
| Non-idempotent migration | Retries produce indeterminate state | Persist version and status per record |
| Shifting too much traffic simultaneously | Quota, latency, and errors spike widely | Canary and progressive rollout |
| Failing to test restore | Backups cannot decrypt after retirement | Drill recovery with actual versions |

## 19. Safe implementation principles

- Create the new version and verify policy, key usage, provider, and backups before production use.
- Store an immutable key version ID in ciphertext or envelope metadata.
- Apply single-write, multi-read for controlled transitions.
- Deploy compatible readers before switching writers.
- Use canary and progressive rollouts, monitoring metrics per version.
- Do not try every key to find the decryption key; select the version from authenticated metadata.
- Re-encrypt or re-wrap in bounded batches with idempotency and atomic updates.
- When rolling back, you may switch the write version, yet must remain able to read data written with the new version.
- Retire or destroy the old version only after inventorying ciphertexts, backups, archives, replicas, and offline consumers.
- Keep audits for version creation, promotion, rotation, migration, disabling, and destruction.
- Separate permissions for creating versions, promoting, modifying policies, and destroying keys per separation of duties.
- Test KMS/HSM failures, stale caches, migration conflicts, rollbacks, and disaster recovery before major rollouts.

A key version rollout is a change whose impact spans both data and applications. A sound process clearly defines the version used for writing, the versions permitted for reading, metadata bound to ciphertexts, migration progress, and retirement gates. By deploying in phases, maintaining rollback readiness, and preserving audit evidence, organizations can replace keys while maintaining availability and data accessibility across the key lifecycle.
