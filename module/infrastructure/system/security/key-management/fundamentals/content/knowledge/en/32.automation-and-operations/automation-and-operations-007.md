# Rollback rotation

Key rotation is the planned process of replacing an active key with a new one. During this process, applications, data, KMS/HSM, and workloads may transition states at different times. **Rollback rotation** is the procedure for returning a system to a known safe operational state when a rotation fails, causes disruption, or produces unexpected outcomes.

Key rollback is more complex than rolling back an application release. Part of the data may already be encrypted with the new key; some DEKs may have been re-wrapped with the new KEK; metadata may point to the new key version; and the old key may have been disabled or scheduled for deletion. Therefore, rollback must simultaneously consider key state, converted data, access permissions, and ciphertext readability across both versions.

The goal is to restore service while preserving data decryptability and security boundaries. For incidents caused by routine deployment errors, you can return to the previous key version if that key remains trustworthy. If the old key is compromised, never revert to it simply for fast recovery; instead execute forward recovery using a clean key and migrate dependent data.

## 1. What is rollback rotation?

Rotation typically involves creating a new key, granting permissions, switching workloads to the new key, converting data, retiring the old key, and eventually revoking/destroying the old key. Rollback is the response plan when one or more of these activities fail to meet criteria.

Rollback may include:

- Reverting write configuration to the previous key version.
- Restoring the alias or `currentWriteKey` pointer to the previous version.
- Retaining decryption capability with both the old and new keys during transition.
- Re-wrapping DEKs with the previous KEK if the KEK switch caused failures.
- Restoring verified migration metadata or checkpoints.
- Restoring an application compatible with existing ciphertext formats.
- Halting retirement/destruction of the old key until investigation completes.

Rollback does not necessarily delete the new key. If data has already been encrypted with the new key, the new key may still be required to decrypt that data. Deleting the new key immediately after switching the write pointer back to the old key can cause data loss.

## 2. Distinguishing configuration rollback, data rollback, and forward recovery

These three concepts must be kept distinct:

| Action | Objective | Example |
|---|---|---|
| Configuration rollback | Return applications or policies to a known configuration | Switch `currentWriteKey` from `key-v8` back to `key-v7` |
| Key data rollback | Reverse data conversion where possible and permitted | Unwrap DEK with new KEK and re-wrap with old KEK |
| Forward recovery | Advance to a safe new state with a clean key | Create KEK v9, re-wrap DEKs, and continue rotation after v8 failed |

Configuration rollback is usually simpler than data rollback. If ciphertexts were already written with a new DEK, changing configuration back to the old DEK does not automatically make those ciphertexts decryptable with the old key. You must keep a resolver that knows the key version for each ciphertext or perform controlled data conversion.

Forward recovery is mandatory when the old key is compromised or when reverting to the old state would reintroduce a security vulnerability. In such cases, the goal is to advance toward a clean state without reusing untrusted secrets.

## 3. Rotation phases and rollback points

A safe rotation workflow should be divided into phases with checkpoints:

| Phase | State | Possible rollback actions |
|---|---|---|
| 1. Prepare | New key created, no workload using it yet | Stop rollout; disable or delete new key if certain no dependent data exists |
| 2. Distribute | Permissions granted and metadata/key references distributed | Revoke new permissions, keep old key active |
| 3. Canary | A small subset of workloads uses the new key | Revert canary to old key; retain new key to read already created data |
| 4. Cutover | Workloads begin writing with the new key | Revert write pointer to old key if old key is safe; preserve read support for new key |
| 5. Migrate | Legacy data is being re-encrypted or DEKs re-wrapped | Halt migration at checkpoint; keep both versions and continue/reverse conversion per metadata |
| 6. Retire | Old key no longer used for writes, possibly decrypt-only | Cancel retirement schedule if rollback needed and old key remains safe |
| 7. Destroy | Old key material destroyed | Usually cannot roll back via config; recover from valid backup or forward recovery |

Points of no return occur when key material is destroyed, backups have expired, or ciphertexts were converted into a format incompatible with older versions. Never enter the destroy phase until rotation completion criteria are independently verified.

## 4. Rollback differences between DEK rotation and KEK rotation

The rollback approach depends on which type of key is being rotated.

### DEK rotation

The DEK encrypts actual data. If new data was encrypted with DEK v2, the system must store the key ID/version alongside the ciphertext. During transition, readers must be able to pick the right DEK to decrypt each record.

If rolling back the write pointer to DEK v1, data already encrypted with DEK v2 must remain readable. Therefore:

- Keep DEK v2 decrypt-capable while v2 data exists.
- Never overwrite `keyVersion` metadata of v2 ciphertext to v1.
- If v2 ciphertext must be converted back to v1, decrypt with v2 and re-encrypt with v1 through a checkpointed workflow.
- Never roll back to DEK v1 if v1 is compromised or no longer policy-compliant.

### KEK rotation

The KEK wraps DEKs. When transitioning from KEK v1 to KEK v2, payload ciphertexts can remain untouched; the system only needs to re-wrap DEKs.

If re-wrapping fails mid-way:

- Each wrapped DEK must explicitly record its protecting `wrappingKeyId` and version.
- Retain both KEK v1 and v2 long enough to unwrap the right version.
- Halt re-wrapping and resume later from the checkpoint.
- If rollback is needed, unwrap DEKs with KEK v2 and re-wrap with KEK v1, provided KEK v1 remains trustworthy and permitted.
- Never delete KEK v2 if any DEKs remain wrapped solely under KEK v2.

If the KMS/HSM supports internal re-wrapping or key translation, use that API so DEKs are never exported in plaintext to applications. If application-side handling is unavoidable, run it inside an approved trust boundary, protect memory, and never write key material to temp files, logs, or telemetry.

```mermaid
flowchart TD
    A[DEK wrapped by KEK v1] --> B[Rotate to KEK v2]
    B --> C[Re-wrap each DEK]
    C --> D{Errors?}
    D -->|No| E[Verify all and retire KEK v1]
    D -->|Yes| F[Stop at checkpoint]
    F --> G{KEK v1 still safe?}
    G -->|Yes| H[Rollback: unwrap v2, re-wrap with v1]
    G -->|No| I[Forward recovery with clean KEK v3]
    H --> J[Reconcile metadata and verify decrypt]
    I --> J
```

## 5. Prerequisites before permitting rollback

Not every rotation is eligible for rollback. Before proceeding, verify:

- Is the previous key still assessed as safe and uncompromised?
- Does the old key material still exist in the KMS/HSM or a valid backup?
- Does the KMS/HSM allow re-enabling the key or restoring its state?
- Can the older application version read current ciphertexts and metadata?
- Which data was written with the new key or re-wrapped with the new KEK?
- Is there an accurate key ID/version for each object, record, or wrapped DEK?
- Does migration have checkpoints and a way to distinguish processed vs. unprocessed records?
- Can decrypt permissions be maintained concurrently for both versions?
- Which configurations have consumers, replicas, caches, and batch jobs received?
- Are required backups, audit logs, and approvers available?

If you cannot identify which data depends on the new key, never delete the new key. If the old key is compromised, never re-enable it even if rollback appears to restore service faster.

## 6. Versioning design for safe rollback

Each key should have a stable ID and version. Applications must not rely solely on an alias like `current-key` to decrypt legacy data because aliases can change target versions over time.

Ciphertext or wrapped DEK metadata should store at least:

- `keyId`: logical key identifier.
- `keyVersion`: DEK version or key encrypting the payload.
- `wrappingKeyId` and `wrappingKeyVersion`: key protecting the DEK.
- `algorithm` and required parameters.
- `nonce`/IV and tag if required by the AEAD format.
- `formatVersion`: ciphertext format version.
- `migrationId` or checkpoint if data is mid-conversion.

The write path can use a configured `currentWriteKeyVersion`, while the read path looks up the version from each object's metadata. This model allows rolling back new writes while remaining able to read data created during rotation.

Never remove old versions from inventory while ciphertexts or backups still reference them. Key inventory should distinguish states such as `ACTIVE`, `WRITE_DISABLED`, `DECRYPT_ONLY`, `DISABLED`, `COMPROMISED`, and `DESTROYED` in an internal state machine, accurately mapped to actual KMS/HSM state.

## 7. Dual-read and single-write during transition

A common strategy is **dual-read, single-write**:

- Readers support decrypting with both old and new keys based on key version in metadata.
- Writers use only one selected write key version at a time.
- At cutover, switch only the write key; do not force readers to drop support for the old version.
- On rollback, revert the write key to the prior version if safe; readers keep capability to read data created with the new key.

This strategy reduces compatibility risk across gradual multi-workload rollouts. However, enforce policy time limits on dual-read and decrypt permissions for old keys; never leave transition states open indefinitely.

Before rolling back applications, verify the older application version understands the new `formatVersion`, key ID, and algorithm. If not, retain a compatibility layer or forward-fix the application instead of deploying an old build that cannot read already created data.

## 8. Checkpoints and idempotency for migration

Re-encryption or re-wrapping may process millions of objects. A rotation job must persist durable checkpoints to track progress and resume after failures.

Checkpoints should record:

- `migrationId` and plan version.
- Source/target key ID and version.
- Partition, shard, or data scope.
- Last processed cursor or watermark.
- Counts of succeeded, failed, skipped, and retrying objects.
- Start time, update time, and job status.
- Hashes/checksums or verification outcomes suited to the data format.

Every migration step must be idempotent: re-running on an already completed object must not double-encrypt, corrupt metadata, or create uncontrolled wrapped DEKs. Use optimistic locking/version checks to update an object only if metadata remains at the version read by the worker.

Do not store only an aggregate count like `processedCount`. You need to know exactly which objects converted, which did not, and the state of failed objects. During rollback, reconcile actual data against checkpoints instead of assuming every record before the cursor committed cleanly.

## 9. Standard rollback rotation procedure

A controlled workflow can include:

1. **Declare rollback:** identify the trigger, incident/change ID, and authorized decision-maker.
2. **Freeze migration:** stop dispatching new work to workers, prevent new jobs from starting, and wait for in-flight operations to reach a deterministic state.
3. **Capture state:** save checkpoints, key versions, write pointer, KMS policies, metadata, and pre-rollback metrics.
4. **Assess key trust:** confirm the old key remains safe; if compromised, switch to forward recovery.
5. **Protect readability:** retain key versions needed to decrypt data written or wrapped with the new key.
6. **Restore write path:** revert the write pointer to the chosen safe version via controlled compare-and-set update.
7. **Handle migrated data:** keep reading by key version; reverse re-wrap/re-encrypt only when necessary and checkpointed.
8. **Refresh consumers:** update caches, configs, connection pools, workers, and replicas.
9. **Verify:** test encrypt/decrypt, sample reading old/new data, metadata, and audit events.
10. **Close or resume:** decide whether to abort migration, fix the bug and rerun, or switch to forward recovery.
11. **Retain keys:** retain relevant keys until zero dependent data is proven.
12. **Document:** record outcomes, scope, timeline, defects, and residual risk.

```mermaid
sequenceDiagram
    participant O as Operator
    participant J as Rotation job
    participant C as Config/metadata store
    participant K as KMS/HSM
    participant A as Application
    O->>J: Declare rollback
    J->>J: Freeze workers and save checkpoint
    J->>K: Check old/new key states and permissions
    K-->>J: Key status and capability
    J->>C: Compare-and-set write key to safe version
    C-->>J: Update result
    J->>A: Refresh configuration/cache
    A->>K: Test crypto operations for referenced versions
    K-->>A: Operation result
    A-->>O: Verification report
```

## 10. Java example: reverting the write key to the previous version

The example below illustrates how a coordinator service updates the write key. Key material is not downloaded to the application; the application only holds key references and calls the KMS/provider per granted permissions.

```java
public record KeyRef(String keyId, String version) {}

public interface KeyPolicyStore {
    KeyRef currentWriteKey();

    // Atomic compare-and-set: only replace expected with replacement.
    boolean compareAndSetWriteKey(KeyRef expected, KeyRef replacement);
}

public interface KeyOperations {
    boolean canEncrypt(KeyRef key);
    boolean canDecrypt(KeyRef key);
    boolean isCompromised(KeyRef key);
}

public final class RotationRollbackService {
    private final KeyPolicyStore policyStore;
    private final KeyOperations keyOperations;

    public RotationRollbackService(
            KeyPolicyStore policyStore,
            KeyOperations keyOperations) {
        this.policyStore = policyStore;
        this.keyOperations = keyOperations;
    }

    public void rollbackWriteKey(KeyRef expectedCurrent, KeyRef previous) {
        if (keyOperations.isCompromised(previous)) {
            throw new SecurityException(
                    "Cannot roll back to a compromised key version");
        }
        if (!keyOperations.canEncrypt(previous)) {
            throw new IllegalStateException(
                    "Previous key is not enabled for encryption");
        }
        if (!keyOperations.canDecrypt(previous)) {
            throw new IllegalStateException(
                    "Previous key cannot decrypt data already using that version");
        }
        if (!keyOperations.canDecrypt(expectedCurrent)) {
            throw new IllegalStateException(
                    "Current version must remain readable for existing data");
        }
        if (!policyStore.compareAndSetWriteKey(expectedCurrent, previous)) {
            throw new IllegalStateException(
                    "Write key changed concurrently; re-evaluate rotation state");
        }
    }
}
```

This is an orchestration example, not a specific KMS implementation. `canEncrypt`, `canDecrypt`, and `isCompromised` must pull status from a trusted inventory/policy source rather than relying on stale caches. `compareAndSetWriteKey()` must update atomically so a rollback does not overwrite a newer change made by an operator or another rotation job. After changing the write key, the application must still select the key version from metadata when reading each ciphertext.

In production, the service also needs authorization, auditing, change tickets, concurrency locks or leases, timeouts, bounded retries, and post-commit state checks. Never automatically roll back solely on a timeout error: the update may have succeeded server-side even if the client missed the response. Re-read the current state before retrying.

## 11. Metadata example and safe updates

A data record may store the key version used to encrypt its payload:

```json
{
  "objectId": "customer-4821",
  "formatVersion": 2,
  "encryption": {
    "algorithm": "AES-256-GCM",
    "dekId": "customer-data-dek",
    "dekVersion": "v2",
    "wrappingKeyId": "customer-data-kek",
    "wrappingKeyVersion": "v5",
    "nonce": "base64url(...)"
  },
  "migration": {
    "migrationId": "rotate-kek-v5-2026-11",
    "state": "COMPLETED"
  }
}
```

When re-wrapping DEKs, only update wrapping key version metadata after the unwrap/wrap operation succeeds and the result is verified. Updating ciphertext, wrapped DEK, and metadata should use transactions or a protocol with explicit states so metadata never points to an uncreated wrapped key.

With object storage or databases lacking multi-component transactions, write the new wrapped DEK as a separate object/version, verify it, and then atomically swap the metadata pointer. Delete the old wrapped DEK only after a safe window has elapsed, readers are confirmed not to use it, and backups meet policy.

## 12. When is rolling back to the old key prohibited?

Do not roll back to the previous version in these situations:

- Evidence or reasonable suspicion indicates the old key material was exposed.
- The old key was revoked due to misuse, wrong owner, or policy violation.
- The old algorithm/key length is no longer approved or has been deprecated.
- The old private key has a revoked certificate that relying parties must reject.
- The old key was destroyed without an approved recovery procedure.
- The restored copy's integrity or provenance cannot be verified.
- Rolling back would restore revoked access or a remediated vulnerability.

In these cases, perform forward recovery: generate a clean key, update policies and workloads, migrate data, revoke untrusted versions, and monitor decryptability. If data was encrypted with an exposed old key, assess re-encryption and the scope of data that may have been read.

## 13. Rollback when the old key is disabled or scheduled for deletion

If the old key was only disabled, some KMS platforms allow re-enabling it; some policies or states may prevent that. Verify exact semantics and approvals before re-enabling.

If the key was scheduled for deletion, many services enforce a waiting period before actual destruction. During this window, a cancel-deletion or restore API may exist. Never assume every KMS/HSM has the same waiting period; check service documentation and actual state.

If key material has been destroyed, it cannot be recovered merely by recreating an alias or the same key name. A new key has a new key ID/version and cannot decrypt old ciphertexts. Recovery is only possible with a valid backup/escrow holding the exact key material and a controlled restore procedure. Otherwise, encrypted data may become permanently undecryptable.

Therefore, destruction must be separated from retirement. Maintain an observation window, verify dependency inventory, test backup/recovery, and obtain independent approval before irreversible destruction.

## 14. Rollback and caches, replicas, and distributed workloads

In multi-instance systems, each workload may hold key version configs in local caches or environments. After rollback, some instances might keep writing with the new key while others reverted to the old key.

To prevent split-brain states:

- Use a single versioned configuration source with compare-and-set.
- Emit invalidation events carrying a monotonically increasing `configVersion`.
- Require workloads to confirm loading the new configuration.
- Use readiness checks so stale instances stop receiving traffic if incompatible.
- Inspect batch jobs, background workers, queue consumers, and cron tasks—not just API servers.
- Monitor KMS events by key ID/version to catch writers using unexpected keys.
- Use leases or fencing tokens so stale workers cannot write metadata after rollback completes.

Do not rely solely on restarting the whole cluster. Large systems need controlled rollouts and per-workload state observability.

## 15. Controlled rollback automation

Rotation jobs should be built as durable-state machines rather than sequential scripts lacking checkpoints.

Suggested states:

`PLANNED → KEY_CREATED → DISTRIBUTED → CANARY → CUTOVER → MIGRATING → VERIFIED → OLD_KEY_RETIRED → DESTROYED`

Failure branches can transition to `PAUSED`, `ROLLBACK_REQUESTED`, `ROLLING_BACK`, `ROLLED_BACK`, or `FORWARD_RECOVERY`. Only the state machine may perform valid transitions; each transition checks preconditions and logs audits.

Automation should include:

- Idempotency keys for each rotation run and object migration.
- Durable checkpoints and resume capability.
- Locks/leases to prevent two concurrent rotations or rollbacks.
- Canary and health gates before cutover.
- Thresholds for errors, latency, decrypt failures, and KMS throttling to auto-pause.
- Approval gates for rolling back to an old key and for destruction.
- Timeouts, bounded retries, exponential backoff, and dead-letter queues.
- Reconciliation of object counts by state and key version.
- Audit events for all transitions, approvals, and KMS/HSM calls.
- Forward recovery mechanisms when rollback preconditions no longer hold.

Do not auto-trigger rollback based on a single metric such as increased HTTP 5xx responses. Correlate with decrypt errors, KMS status, config versions, and workload scope so an unrelated application bug does not trigger cryptographic key changes.

## 16. Testing and drilling rollback

Rollback is only reliable when rehearsed in a production-like environment. Scenarios to test:

| Scenario | Expected outcome |
|---|---|
| Failure right after creating new key | Halt rollout; old key remains active |
| Canary decrypt failure | Halt canary; retain new key for investigation; write path stays on old key |
| Failure post-cutover before migration | Revert write pointer to old key if safe; read new data using new version |
| Re-wrap halted mid-way | Resume or roll back from checkpoint; every DEK retains at least one readable wrapped copy |
| Client timeout when changing write pointer | Re-read state before retrying; avoid competing switches |
| One replica misses rollback | Fencing/health gates block the replica from writing wrong version |
| Old key discovered compromised | Never roll back to old key; transition to forward recovery |
| Old key scheduled for deletion | Cancel schedule if permitted and safe; otherwise use recovery/forward path |
| Key material destroyed | Verify valid backup; never assume recreating same name recovers |
| Old app cannot read new format | Keep compatibility layer or forward-fix; never deploy old build breaking readability |

After drills, measure recovery time, data readability ratio, objects requiring re-wrap/re-encrypt, propagation time, and missing audit events. Update runbooks based on observed evidence.

## 17. Rollback rotation checklist

- Classify rotation as DEK, KEK, asymmetric key, signing key, or certificate.
- Store key ID/version inside ciphertexts, wrapped DEKs, and metadata.
- Maintain dual-read/single-write during transition where appropriate.
- Define checkpoints, migration cursors, object states, and resume capabilities.
- Retain the new key to read data already encrypted with the new key.
- Roll back to the old key only after confirming it remains safe and permitted.
- Use compare-and-set, transactions, or fencing to prevent concurrent updates.
- Freeze workers, capture state, and inspect KMS/HSM state before rolling back.
- Refresh caches, replicas, batch jobs, and workloads; verify every instance received config.
- Test decrypting old/new data and reconcile metadata post-rollback.
- Never destroy keys or the last wrapped copy while dependencies remain.
- Use forward recovery if the old key is compromised, revoked, or non-compliant.
- Maintain backups, recovery tests, approvals, audits, and runbooks for irreversible steps.
- Drill rollback and measure recovery time prior to production rollout.

Rollback rotation must be designed into the rotation workflow from the start. Versioning, accurate metadata, dual-read/single-write, checkpoints, and keeping old keys in appropriate modes allow systems to revert configurations while preserving readability of converted data. However, rollback is only valid while the old key remains trustworthy. When the old key is compromised or destroyed, the system must advance to a safe new state via forward recovery while preserving evidence and fully handling dependent data.

## References

- [NIST SP 800-57 Part 1 Rev. 5: Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final)
- [NIST SP 800-130: A Framework for Designing Cryptographic Key Management Systems](https://csrc.nist.gov/pubs/sp/800/130/final)
- [NIST SP 800-38F: Recommendation for Block Cipher Modes of Operation: Methods for Key Wrapping](https://csrc.nist.gov/pubs/sp/800/38/f/final)
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [Java SE API: `java.security.Key`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/Key.html)
