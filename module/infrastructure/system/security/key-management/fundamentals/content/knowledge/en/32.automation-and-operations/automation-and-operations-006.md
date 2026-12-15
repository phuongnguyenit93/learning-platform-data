# Dual-read rotation

Dual-read rotation is a key transition strategy where applications temporarily read data protected by both the old and new keys, while writing new data only with the new key. This model is commonly called dual-read, single-write. It enables step-by-step key replacement without forcing all data to be re-encrypted at the exact same moment.

In `SECURITY_KEY_MANAGEMENT_FUNDAMENTALS`, dual-read rotation connects key rotation operations with service continuity, key versioning, envelope encryption, access control, data migration, and auditing. The design must pinpoint which key reads each record, when writers switch to the new key, how legacy data is handled, and conditions for revoking the old key.

## 1. What is dual-read rotation?

Suppose existing data is encrypted with key K1 and the organization wants to switch to K2. Replacing K1 immediately could prevent applications from reading records whose ciphertexts are still encrypted under K1. Keeping K1 forever leaves the old key capable of decryption and fails to shrink the risk surface.

Dual-read rotation resolves the transition in steps:

- Readers support decrypting data with both K1 and K2.
- Writers are switched to encrypt new data only with K2.
- Legacy data is gradually transitioned from K1 to K2 where feasible.
- When no data or copies still need K1, K1 permissions are revoked and the key is retired per policy.

This model creates a controlled compatibility period. Applications select the right key version based on metadata attached to the ciphertext or encrypted data key.

~~~mermaid
flowchart TD
    A[Old ciphertext: K1] --> C[Reader supports K1 and K2]
    B[New ciphertext: K2] --> C
    C --> D[Plaintext]
    E[Writer] --> F[Encrypt only with K2]
    F --> B
    G[Migration worker] --> H[Read K1 data]
    H --> I[Re-encrypt or re-wrap with K2]
    I --> B
~~~

## 2. Dual-read, single-write vs. dual-write

In standard rotation, dual-read does not mean simultaneously writing two ciphertexts for every piece of data. Writers produce only new copies with K2; readers understand both the old and new formats.

| Model | Read | Write | Notes |
|---|---|---|---|
| Single-key | K1 only | K1 | State before rotation |
| Dual-read, single-write | K1 and K2 | K2 only | Common model for safe transitions |
| Dual-write | Can read K1/K2 | Writes both K1 and K2 | Doubles copies, introduces sync and dual-failure handling issues |
| New-key only | K2 only | K2 | Final state after migration completes |

Dual-write is typically more complex because two writes may not succeed together, copies can diverge, and rollback struggles to identify the source of truth. Use dual-write only when there is an explicit architectural requirement, synchronization mechanism, and partial-failure handling rules.

## 3. Metadata to select the right key version

Readers must know which key protects a ciphertext or encrypted data key. Do not try every key in sequence until one succeeds in decrypting. That increases cost, hides metadata errors, can create downgrade paths, and complicates auditing.

Metadata typically includes:

- Key identifier or logical key reference.
- Key version or key generation.
- Algorithm, mode, and ciphertext format.
- Nonce/IV and authentication tag if using AEAD.
- Encrypted data key if using envelope encryption.
- Context/AAD needed to authenticate the data.
- Schema version so readers choose the right parsing logic.

Conceptual metadata example:

~~~json
{
  "formatVersion": 2,
  "keyId": "customer-record-key",
  "keyVersion": "v2",
  "algorithm": "AES-256-GCM",
  "nonce": "base64-encoded-nonce",
  "ciphertext": "base64-encoded-ciphertext"
}
~~~

This is a structural example, not a mandatory KMS format. Metadata must be authenticated or bound to the ciphertext using appropriate AAD/signatures. If an attacker can alter `keyVersion` or `algorithm` undetected, the application might pick the wrong key or process data under a weaker mode.

When `keyId` or `keyVersion` is unrecognized, the reader must reject it and log an error safely. Never silently fall back to a default key or skip version validation.

## 4. Phases of dual-read rotation

A controlled workflow typically involves:

1. **Inventory:** locate all data, backups, archives, and encrypted data keys using K1.
2. **Prepare K2:** create the new key version, verify policy, algorithm, backups, and recoverability.
3. **Deploy dual-read:** deploy readers capable of reading both K1 and K2 while writers still write K1.
4. **Verify compatibility:** confirm all instances, batch jobs, consumers, and recovery tools can read both versions.
5. **Switch writer:** change writers so all new data is encrypted with K2.
6. **Migrate existing data:** convert legacy data or re-wrap encrypted data keys as designed.
7. **Observe:** track K1 read counts, remaining records, and migration errors.
8. **Retire K1:** once criteria are met, remove K1 usage permissions, disable, and destroy per policy and retention.

~~~mermaid
flowchart TD
    A[Inventory K1 data and keys] --> B[Create K2]
    B --> C[Deploy K1 + K2 reader]
    C --> D[Test all workloads]
    D --> E[Switch writer to K2]
    E --> F[Migrate legacy data]
    F --> G[Monitor K1 usage and remaining data]
    G --> H{K1 dependencies remain?}
    H -->|Yes| F
    H -->|No| I[Revoke K1 permissions]
    I --> J[Disable / Retire K1]
    J --> K[Destroy per retention and approval]
~~~

This sequence ensures applications can read new data before writers begin producing K2 data. Do not switch writers before all required readers support the new format.

## 5. Preparing the new key

Before using K2, confirm:

- Algorithm and key size are permitted by policy.
- K2 is created in the proper KMS/HSM, account, project, tenant, and region.
- Key policy grants exact permissions to writers, readers, and migration workers.
- K2 backup/recovery meets data recovery requirements.
- Key version metadata can be persisted and read consistently.
- Applications and providers support the new algorithm, parameters, and key object.
- A plan exists to handle legacy data, archives, and offline copies.

Do not reuse the same key material under a new alias to simulate rotation. Rotation must clarify whether new key material is generated or only references/versions change. An alias is a pointer to a key; switching an alias does not mean creating a new key.

## 6. Implementing a reader supporting two versions

The reader must parse metadata, identify the key version, resolve the right key reference, and decrypt. Pseudocode example:

~~~java
byte[] decrypt(EncryptedRecord record) {
    KeyReference key = keyRegistry.resolve(
            record.keyId(),
            record.keyVersion());

    if (key == null || !key.isAllowedForDecrypt()) {
        throw new SecurityException("Unknown or unavailable key version");
    }

    return aeadDecrypt(
            key,
            record.nonce(),
            record.ciphertext(),
            record.authenticatedMetadata());
}
~~~

This is pseudocode; `keyRegistry` and `aeadDecrypt` must be implemented using the actual KMS/provider and cryptographic library. The reader must validate `keyId`/`keyVersion`, algorithm, nonce, tag, and AAD per defined format. Do not log plaintext or key material on failure.

During the dual-read phase, the key registry or KMS mapping must preserve both K1 and K2. Readers may only use K1 for data whose metadata explicitly specifies K1; never automatically fall back to K1 when decryption with K2 fails. A tag error may indicate tampered ciphertext or wrong AAD, not a reason to try an older key.

## 7. Switching the writer to the new key

After all required readers are upgraded and tested, writers are configured to use K2 exclusively for new data. Required controls:

- The write key version must be explicitly configured and observable.
- Writers refuse to write if K2 is unavailable; do not revert automatically to K1 without an approved rollback decision.
- Ciphertext metadata must record the exact `keyId`/`keyVersion` and format version.
- Audit logs capture key references and operations without recording key bytes or plaintext.
- Roll out in waves to catch compatibility issues before switching all workloads.

When running multiple instances, ensure writer configuration stays consistent. If an old instance keeps writing K1 after cutover, records depending on K1 continue growing and retirement criteria can never be satisfied.

## 8. Migrating ciphertexts from old key to new key

If data is encrypted directly with K1, migration must decrypt ciphertext with K1 and encrypt plaintext with K2. Each record must be updated atomically so metadata and ciphertext always match.

~~~mermaid
flowchart LR
    A[Ciphertext K1] --> B[Decrypt with K1]
    B --> C[Plaintext in memory]
    C --> D[Encrypt with K2]
    D --> E[Ciphertext K2]
    E --> F[Atomic update of metadata and ciphertext]
~~~

Per-record procedure:

1. Read current ciphertext, key version, nonce, and AAD.
2. Validate metadata and decrypt with the exact K1.
3. Generate a fresh nonce and encrypt plaintext with K2.
4. Update ciphertext, nonce, tag, key version, and format metadata inside a transaction or compare-and-swap operation.
5. Mark the record complete only after the new data is durably persisted.
6. Clear temporary plaintext copies per runtime capabilities and never log them.

Do not reuse the old nonce when re-encrypting under the new key. With AES-GCM, nonces must be unique per key. Generating a new nonce for the new encryption reduces collision risks and separates ciphertexts.

## 9. Envelope encryption: re-wrap DEK or re-encrypt data?

In envelope encryption, data is encrypted with a Data Encryption Key (DEK), while the DEK is encrypted/wrapped with a Key Encryption Key (KEK) managed by the KMS/HSM. When rotating a KEK, re-wrapping the DEK alone may suffice.

### Re-wrap DEK

If the DEK remains safe and only the KEK needs changing:

1. Retrieve the encrypted DEK wrapped under KEK K1.
2. Use the KMS/HSM to decrypt or re-encrypt the encrypted DEK to KEK K2.
3. Update the encrypted DEK and key version metadata.
4. Keep the data ciphertext unchanged because the DEK did not change.

~~~mermaid
flowchart TD
    A[Data ciphertext] --> D[Unchanged]
    B[Encrypted DEK wrapped by KEK K1] --> C[Re-wrap with KEK K2]
    C --> E[New encrypted DEK]
    D --> F[Data after rotation]
    E --> F
~~~

Some KMS platforms support a `ReEncrypt` operation or direct wrapped-key translation inside the service, avoiding returning plaintext DEKs to applications. If the DEK must be decrypted in the application, protect it in memory, restrict permissions, and clear references after use.

### Re-encrypt data with a new DEK

If the DEK is suspected compromised, merely re-wrapping the DEK with a new KEK is insufficient: an attacker holding the old DEK can still decrypt old ciphertexts. You must generate a new DEK, decrypt data with the old DEK in a controlled environment, re-encrypt with the new DEK, and wrap the new DEK with the new KEK.

| Scenario | Typically appropriate action |
|---|---|
| Periodic KEK rotation by cryptoperiod, DEK uncompromised | Re-wrap encrypted DEKs under the new KEK |
| DEK exposed or suspected compromise | Generate a new DEK and re-encrypt data |
| KEK exposed | Assess scope of encrypted DEKs, re-wrap with new KEK; if plaintext DEKs may have been retrieved, evaluate generating new DEKs as well |
| Alias or policy change only | Does not inherently require re-encryption; determine whether key material changed |

## 10. Handling concurrent data modifications

While migration runs, applications may still update the same record. If migration overwrites a newer ciphertext with a conversion from an old snapshot, data can be lost or rolled back to stale state.

Controls:

- Use optimistic locking with a version number or ETag.
- Update only if `keyVersion` and `rowVersion` still match what was read.
- If compare-and-swap fails, discard the stale migration output and re-read the latest record.
- Design migration to be idempotent so reruns do not corrupt already migrated data.
- Use durable checkpoints and cursors to resume after worker stops.
- Rate-limit migration so CPU, memory, KMS quotas, and connection pools are not exhausted.

Logic example:

~~~text
record = read(id)
if record.keyVersion == K1:
    plaintext = decrypt(K1, record)
    replacement = encrypt(K2, plaintext)
    update record
      set replacement
      where id = record.id
        and keyVersion = K1
        and rowVersion = record.rowVersion
    if update_count == 0:
        retry from latest record
~~~

If the transaction fails after encryption but before updating, the new ciphertext was not committed and can be regenerated. If the transaction committed but the worker died before saving the checkpoint, the next run must recognize the record is already on K2 and skip it.

## 11. KMS/HSM permissions during dual-read

Access permissions must be tailored per role:

| Principal | Permissions on K1 | Permissions on K2 |
|---|---|---|
| Runtime reader | Decrypt during transition window | Decrypt |
| Runtime writer | Encrypt unnecessary after cutover | Encrypt or GenerateDataKey |
| Migration worker | Decrypt | Encrypt/GenerateDataKey |
| Key administrator | Administer per approval | Administer per approval |
| Backup/restore worker | Decrypt if archives still use K1 | Decrypt for new data |

Do not grant key administration rights to runtime workloads simply because rotation is underway. Migration workers may need broader permissions than runtime workloads, so they should have a separate, time-bounded, audited principal.

Once all K1 data is migrated, revoke K1 Decrypt permissions from runtime and migration workers as planned. Next, inspect backups, archives, snapshots, replicas, and offline data before disabling or destroying the key. Grant revocation must be verified across all relevant policy layers and sessions.

## 12. Monitoring progress and old-key retirement criteria

Do not retire K1 merely because the migration job reported completion. Measure and verify:

- Number of records still referencing K1.
- Number of K1 decrypt calls from runtime, batch jobs, and migration workers.
- Archives, backups, snapshots, and replicas still requiring K1.
- Status of downstream systems and restore tools.
- Decrypt errors, tag errors, KMS errors, and retries during transition.
- Trial restore results from backups after switching.
- A period with zero K1 requests long enough to cover batch cycles and infrequent workloads.

Useful metrics:

| Metric | Purpose |
|---|---|
| Records by key version | Counts data still using each key version |
| Decrypt requests by key version | Tracks usage of K1/K2 |
| Migration completed/failed | Tracks progress and errors |
| Migration retry/conflict count | Detects concurrent updates or repeated failures |
| Old-key access after cutover | Detects stale writers/readers or missed dependencies |
| KMS latency/throttling | Monitors migration impact on the service |

Retirement criteria must account for retention. A valid backup may continue using K1 for months; destroying K1 before backups expire or are converted can permanently remove data recoverability.

## 13. Rollback in dual-read rotation

Rollback must be prepared before switching writers. New readers should be compatible with both K1 and K2 data, and any application version eligible for rollback must understand the new format and metadata.

Principles:

- Keep K1 available for decryption throughout the approved rollback window.
- Do not roll back the application to a version that only reads K1 after writers have created K2 data.
- If reverting writers to K1 is required, do so only when K1 is uncompromised and policy allows.
- Never delete K2 or K2 metadata once data has been encrypted with K2.
- After rollback, keep monitoring K1/K2 records and requests; plan to complete migration once the defect is fixed.

If K1 was revoked due to confirmed compromise, never use rollback as a reason to reopen K1 permissions. Instead, run emergency rotation, accept outages if necessary, and prioritize blocking access with the compromised key.

## 14. Distinguishing planned rotation from emergency rotation

Dual-read rotation fits planned rotations best, where K1 is still considered trustworthy during transition. When K1 is compromised, keeping K1 decryption open longer can elevate risk.

| Situation | Handling approach |
|---|---|
| Scheduled rotation, K1 uncompromised | Dual-read, single-write; migrate; retire per retention |
| K1 exceeded cryptoperiod but permitted for legacy decryption | Switch writers to K2, keep time-bounded K1 read access |
| K1 suspected exposed | Restrict principals, investigate scope; shorten dual-read window per risk decision |
| K1 confirmed exposed | Trigger incident response, revoke appropriate permissions, create new key, assess re-encryption; do not keep K1 open by default for convenience |
| K1 lost or accidentally destroyed | Recover from backups/HSM backups if available; do not assume K2 can replace K1 for legacy ciphertexts |

Rotation does not erase plaintext or key material an attacker previously obtained. If K1 was exposed, determine which data may have been decrypted and when the compromise may have started.

## 15. Common mistakes

| Mistake | Consequence | Mitigation |
|---|---|---|
| Switching writers to K2 before readers support K2 | Old applications cannot read new data | Deploy and test dual-read before cutover |
| Readers trying every key when decryption fails | Masks bad metadata, expands error surface and downgrade risk | Select key by authenticated `keyId`/`keyVersion` |
| Writer instances still writing K1 | Legacy data keeps growing, K1 cannot retire | Synchronize config and monitor write versions |
| Re-wrapping DEK when the DEK was exposed | Ciphertexts remain decryptable with the old DEK | Generate new DEK and re-encrypt data |
| Re-encrypting data without atomic metadata update | Ciphertext and key version mismatch | Transactions or compare-and-swap |
| Migration overwrites newer records | Concurrent updates lost | Optimistic locking and retry from latest record |
| Destroying K1 too early | Backups/archives or legacy records become undecryptable | Verify all retention and restores before retirement |
| Keeping K1 indefinitely | Old key remains usable and permissions accumulate | Set retirement criteria, owner, and deadline |
| Not monitoring K1 decrypts after cutover | Missed old consumers or anomalous access | Audit by key version and principal |
| Using a new alias with unchanged key material | Rotation changes name only, not key | Verify actual key version/material |

## 16. Implementation checklist

- [ ] Clearly identify which key material protects data and the rotation goal.
- [ ] Inventory ciphertexts, encrypted DEKs, backups, archives, snapshots, and consumers depending on K1.
- [ ] Create K2 and verify algorithm, policy, region, backups, and recoverability.
- [ ] Store `keyId`/`keyVersion` and required metadata alongside ciphertext.
- [ ] Deploy dual-read to all readers before switching writers.
- [ ] Test reading K1/K2 data and rejecting invalid key versions.
- [ ] Switch writers to K2 and confirm no new writes use K1.
- [ ] Choose data re-encryption vs. DEK re-wrapping based on whether DEKs remain trusted.
- [ ] Use a fresh nonce for each new encryption and authenticate metadata with AAD.
- [ ] Use transactions/optimistic locking so migration never overwrites newer data.
- [ ] Monitor record counts, decrypt requests, errors, retries, and KMS throttling per key version.
- [ ] Verify backup/restore and infrequent consumers before retiring K1.
- [ ] Revoke K1 permissions, disable, and destroy per retention/approvals.
- [ ] Keep rollback plans compatible with K2 data; never reopen compromised keys.

Dual-read rotation enables key transitions while maintaining data readability during migration. A safe model requires readers to support the new version first, writers to write only with the new key, metadata to select the exact key, migrations to be atomic and idempotent, and retirement criteria grounded in real data, backups, and audits.
