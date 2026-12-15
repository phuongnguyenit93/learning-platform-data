# Designing Zero-Downtime Key Rotation

Zero-downtime key rotation is the process of replacing a cryptographic key in active use while continuing to serve requests throughout the transition. This design allows running application versions to read both old and new data, shifts write operations to the new key on schedule, migrates data still dependent on the old key, and then revokes the old key once it is proven no longer needed.

Within the SECURITY_KEY_MANAGEMENT_FUNDAMENTALS module, zero-downtime key rotation connects the key lifecycle with KMS/HSM, envelope encryption, access control, versioning, backup/recovery, auditing, and production operations. Zero downtime does not mean retaining old keys indefinitely or bypassing security controls. The system must have a co-existence window for two versions, explicit cutover criteria, and clear retirement conditions.

## 1. Problem and Context

Suppose a customer profile service runs across multiple Java instances in production. Data is encrypted before being stored in a database and object storage. Instances call KMS to generate or decrypt Data Encryption Keys (DEKs); Key Encryption Keys (KEKs) are protected by KMS/HSM.

The current KEK is `customer-kek-v1`. The organization needs to transition to `customer-kek-v2` due to scheduled cryptoperiod rotation. The service has these characteristics:

- Multiple instances run concurrently across multiple availability zones.
- Continuous read and write requests; the entire service cannot be stopped to migrate data.
- Historical data may persist for years due to retention.
- Some records may be updated while migration is running.
- Backups, archives, and DR copies may still reference the old key.
- KMS quotas, latency, and policy propagation times must be accounted for.

The objective is to move writers to K2, keep readers compatible with K1 data, and migrate data incrementally. K1 is revoked only after all dependencies are handled or an approved retention/recovery plan is in place.

## 2. Goals and Success Criteria

The design must simultaneously satisfy:

1. Read/write requests continue to be served during rotation within current SLOs.
2. Data encrypted under K1 remains readable throughout the transition period.
3. All new data written after cutover is protected by K2.
4. Metadata explicitly identifies the key version for each ciphertext or encrypted DEK.
5. Migration does not overwrite newer data and can be safely rerun.
6. Access permissions for K1/K2 are scoped by principal and action.
7. Progress can be tracked, errors detected, and migration paused/resumed.
8. K1 is not retired before dependent backups, archives, and workloads are verified.
9. A rollback plan exists that remains compatible with data written using K2.

"Zero downtime" must be defined in operational terms: there is no maintenance window requiring full service shutdown, though individual requests may still fail from network/KMS glitches or be retried per policy. Rotation also does not guarantee zero latency increase under heavy KMS load.

## 3. Distinguishing the Type of Rotation Required

Before designing, identify exactly which key is changing:

| Rotation Type | What Changes | Data Work |
|---|---|---|
| KEK rotation | Replaces the key used to wrap DEKs | Encrypted DEKs can usually be re-wrapped; data ciphertext stays unchanged if DEKs remain trusted |
| DEK rotation | Replaces the key encrypting data | Data must be re-encrypted with a new DEK |
| Signing key rotation | Replaces the private key used for signing | Switch signers to the new key; verifiers must know both old and new public keys/versions |
| Credential rotation | Replaces passwords, tokens, or KMS call credentials | Update identity/secrets and permissions; does not automatically rotate key material |

This case study focuses on KEK rotation in envelope encryption. If a DEK is exposed, re-wrapping the DEK alone is insufficient; a new DEK must be generated and affected data re-encrypted. If K1 is compromised, emergency procedures may require narrowing or revoking K1 access faster than a routine rotation schedule.

## 4. Target Architecture

The application uses a stable logical key reference while key versions are persisted alongside data metadata. KMS/HSM manages KEK versions and executes wrap/unwrap or re-encrypt operations as supported by the service.

~~~mermaid
flowchart LR
    A[Java service instances] --> B[Key resolver / KMS client]
    B --> C[KMS / HSM]
    C --> D[KEK v1]
    C --> E[KEK v2]
    A --> F[Data store]
    F --> G[Ciphertext + encrypted DEK + key version]
    H[Migration workers] --> B
    H --> F
    I[Audit / metrics] <-- A
    I <-- C
    I <-- H
~~~

Components:

- **Java service:** handles read/write requests; does not manage plaintext KEKs itself.
- **Key resolver:** maps logical key references and key versions to concrete key resources.
- **KMS/HSM:** holds and uses KEKs per policy; never returns KEKs to the application.
- **Data store:** stores ciphertext, encrypted DEKs, nonces/tags, and required metadata.
- **Migration worker:** migrates encrypted DEKs or ciphertexts in batches.
- **Audit/metrics:** records key operations, migration progress, errors, and retirement status.

This diagram is a conceptual architecture. How KMS represents key versions, replicas, and `ReEncrypt` operations depends on the provider.

## 5. Metadata and Key Version Design

Each record must specify an exact key version. Do not store only an alias such as `customer-kek-current`, because aliases can be repointed to another version in the future and lose track of which key protected the record.

Example metadata:

~~~json
{
  "formatVersion": 3,
  "logicalKeyId": "customer-data",
  "kekKeyId": "customer-kek",
  "kekVersion": "v2",
  "encryptedDek": "base64-wrapped-dek",
  "cipherAlgorithm": "AES-256-GCM",
  "nonce": "base64-nonce",
  "ciphertext": "base64-ciphertext",
  "recordVersion": 184
}
~~~

Fields must be validated and bound to ciphertext via AEAD additional authenticated data (AAD) or an appropriate integrity mechanism. Metadata cannot be trusted if users or storage systems could alter the key version undetected.

Readers use `logicalKeyId` and `kekVersion` to select the exact key. If the version does not exist, the application must fail cleanly, alert, and never blindly try every available key. Do not fall back to K1 simply because K2 is unavailable when a record specifies K2; such fallback can mask data corruption or open a downgrade path.

## 6. Access Permissions by Role

During transition, permissions are granted separately to runtime readers, writers, migration workers, and key administrators:

| Principal | K1 | K2 | Notes |
|---|---|---|---|
| Runtime reader | Decrypt/unwrap | Decrypt/unwrap | Reads only the version recorded in metadata |
| Runtime writer | No Encrypt needed after cutover | GenerateDataKey/Encrypt or wrap | Protects all new data using K2 only |
| Migration worker | Decrypt/unwrap | ReEncrypt/wrap | Time-bound permissions, scoped to target keys and batches |
| Key administrator | Administer per approval | Administer per approval | Separated from runtime principals |
| Backup/restore worker | May need to read old archives | Reads new copies per retention | Granted only when strictly necessary |

Do not grant key administration or policy modification privileges to runtime applications. Migration workers should have a dedicated identity scoped to the keys and environments being migrated, with quotas and auditing. Once migration completes, revoke temporary worker permissions.

## 7. Phase 0: Inventory and Preparation

Before changing production:

- Enumerate all data with encrypted DEKs wrapped by K1.
- Locate backups, archives, snapshots, exports, replicas, and DR copies.
- Identify data-reading consumers: APIs, batch jobs, reports, data pipelines, and support tools.
- Verify application versions, schemas, crypto libraries, and KMS SDKs.
- Measure baseline `Decrypt`/`GenerateDataKey` request counts, latency, error rates, and KMS quotas.
- Verify K2 is created in the proper account/project, region, and HSM/KMS boundary.
- Test K2 backup/recovery and DR access permissions.
- Define owners, change windows, rollback criteria, and approvers.

The inventory must distinguish active data from archived data. Rarely accessed records may not appear in daily traffic yet still need K1 when restored months later.

## 8. Phase 1: Create K2 and Pre-Test

Provision the new KEK via an approved mechanism. Confirm:

- Algorithm, key size, usage, and purpose conform to policy.
- The key resides in the intended KMS/HSM and is enabled.
- Key policy authorizes the proper readers, writers, and migration workers.
- Audit events record key creation and policy changes.
- K2 can wrap/unwrap a test DEK.
- K2 has appropriate, verified backup/recovery.

Do not activate K2 in production writers merely because key creation succeeded. Test the full path from creating an encrypted DEK, saving metadata, reading back, and decrypting in staging.

## 9. Phase 2: Deploy Readers Compatible with Both K1 and K2

Readers must be upgraded before writers switch to K2. During this phase, writers still use K1 to avoid writing data that older instances cannot yet read.

Roll out via rolling deployment:

1. Deploy the new reader version to an initial group of instances.
2. Verify reading K1 records.
3. Write K2 data in staging or canary and confirm the new reader can read it.
4. Confirm older instances do not yet receive K2 data in production.
5. Upgrade all remaining instances, batch workers, and consumers.
6. Verify zero old-reader instances remain via deployment inventory.

Readers must select keys from metadata. Never implement "try K2, and if that fails, try K1." If metadata specifies K1, use K1; if it specifies K2, use K2. Authentication tag failures or AAD mismatches must be treated as integrity errors, not reasons to switch keys.

## 10. Phase 3: Cut Over Writers to K2

Once all readers are compatible, switch the active write key to K2. Across multiple instances, an observable and consistent cutover mechanism is needed:

- Store `activeWriteKeyVersion` in a versioned/revisioned control store.
- Writers accept only approved configurations and validate the key version.
- Every new record stores the exact version used.
- Audits/metrics record writes by key version.
- Canary rollout can precede fleet-wide enablement.

~~~mermaid
sequenceDiagram
    participant C as Config control
    participant W as Writer instances
    participant K as KMS
    participant D as Data store
    C->>W: activeWriteKeyVersion = v2
    W->>K: GenerateDataKey / wrap using K2
    K-->>W: Plaintext DEK + encrypted DEK
    W->>W: Encrypt payload with DEK
    W->>D: Save ciphertext + encrypted DEK + v2 metadata
    D-->>W: Commit success
~~~

Writers must fail safely if K2 is unavailable. Never automatically revert to K1 just to preserve write availability if policy requires K2. Depending on business requirements, requests may be retried, queued, or failed transiently; never write ciphertext using a different version than the declared metadata.

After cutover, monitor `writes_by_key_version`. If K1 writes persist, locate stale instances, batch jobs, consumers, or un-updated code paths before beginning retirement.

## 11. Phase 4: Re-Wrap Encrypted DEKs

Because this case study replaces only the KEK and assumes DEKs are uncompromised, business data does not need re-encryption. Migration workers only transition encrypted DEKs from K1 to K2:

1. Read the record and its K1-wrapped encrypted DEK.
2. Call KMS/HSM to re-wrap the DEK from K1 to K2, preferring server-side operations if supported.
3. Receive the new encrypted DEK.
4. Update `encryptedDek` and `kekVersion=v2` atomically via transaction/conditional update.
5. Keep data ciphertext, nonce, tag, and AAD unchanged if they do not depend on the altered metadata; if AAD includes the key version, update/re-encrypt per design.
6. Mark the record complete after commit succeeds.

~~~mermaid
flowchart LR
    A[Data ciphertext] --> D[Keep unchanged]
    B[Encrypted DEK K1] --> C[KMS re-wrap K1 to K2]
    C --> E[Encrypted DEK K2]
    D --> F[Updated record after migration]
    E --> F
~~~

Re-wrapping avoids returning plaintext DEKs to the application if KMS supports `ReEncrypt` or an equivalent operation. If the application must unwrap and rewrap, plaintext DEKs pass through migration worker memory; restrict permissions, never log, minimize lifetime, and clear references after use.

If ciphertext AAD binds to the encrypted DEK or key version, adhere to the AAD design. Never leave ciphertext untouched while mutating metadata that alters the authenticated AAD.

## 12. When Must Data Be Re-Encrypted?

Re-wrapping only replaces the layer protecting the DEK. If a DEK was compromised, an attacker can already decrypt ciphertext using the old DEK regardless of whether the encrypted DEK is wrapped under K2. In that case:

1. Generate a fresh DEK.
2. Decrypt data with the old DEK inside a controlled environment.
3. Re-encrypt with the new DEK and a fresh nonce.
4. Wrap the new DEK using K2.
5. Atomically update ciphertext, encrypted DEK, and metadata.
6. Revoke the old DEK per storage/management mechanisms.

| Scenario | Approach |
|---|---|
| Scheduled KEK rotation, DEKs still safe | Re-wrap encrypted DEKs |
| Suspected K1 KEK exposure | Assess likelihood of plaintext DEK theft; re-wrap and potentially re-encrypt per risk scope |
| Compromised DEK | Generate new DEK and re-encrypt data |
| Alias change only | Verify whether backing key material actually changed; changing an alias alone is not cryptographic rotation |

Re-encryption decisions must account for data volume, duration, KMS quotas, CPU load, transactions, and latency impact. If compromise is confirmed, security priorities may require accepting downtime or restricting access rather than keeping a long dual-read window open.

## 13. Concurrent Migration and Handling Simultaneous Updates

Migration typically runs in background batches while the application serves live traffic. The primary risk is a record changing after the worker reads it but before it writes the result. Unconditional worker updates could overwrite newer ciphertext or metadata.

Use optimistic locking:

~~~text
record = read(recordId)
if record.kekVersion == "v1":
    wrappedDekV2 = kms.rewrap(record.encryptedDek, K1, K2)
    update record
       set encryptedDek = wrappedDekV2,
           kekVersion = "v2",
           recordVersion = recordVersion + 1
     where id = record.id
       and kekVersion = "v1"
       and recordVersion = record.recordVersion
    if update_count == 0:
        discard result and retry from latest record
~~~

Workers must be idempotent: if restarted after a process crash, records already on K2 are skipped; records still on K1 can be reprocessed. Use durable checkpoints, backoff retries, dead-letter queues, and concurrency caps. Never raise concurrency past KMS/HSM quotas or degrade online traffic.

If data schemas evolve during rotation, migration must remain compatible with both old and new schema versions. Expand-migrate-contract may be needed: expand the schema first, migrate data, and only then remove old fields.

## 14. Load Control and SLO Impact

Rotation can generate substantial extra KMS traffic. Migration workers must be throttled:

- Run in small batches with rate limits.
- Cap maximum concurrency per KMS/HSM quotas, latency, and capacity.
- Use exponential backoff with jitter for throttling and transient failures.
- Prioritize online traffic over background migration.
- Pause or slow down when error rates/latency cross thresholds.
- Support pausing and resuming from checkpoints without corrupting state.
- Monitor API costs, CPU, I/O, and database lock contention.

Metrics to monitor:

| Metric | Purpose |
|---|---|
| writes_by_key_version | Confirms writers have switched completely to K2 |
| decrypts_by_key_version | Tracks read dependencies on K1/K2 |
| records_pending_rotation | Count of records still holding K1 encrypted DEKs |
| rewrap_success_total | Count of successfully migrated records |
| rewrap_failure_total | Migration errors |
| rewrap_retry_total | Retry count |
| kms_latency / kms_throttle_total | Impact on KMS |
| old_key_access_after_cutover | Detects stale consumers or anomalous behavior |
| decrypt_error_rate | Detects metadata/key mismatches or integrity errors |

Do not rely solely on migration completion percentage. Know exactly which data still depends on K1, where it lives, and why.

## 15. Rollback Without Losing K2-Written Data

Rollback must be designed before cutover. During transition, new readers read both K1 and K2. If an application rollback is needed, the rolled-back version must still retain K2 read capability, or an explicit data migration step must occur.

Principles:

- Never roll back to a K1-only reader after writers have produced K2 data.
- Never delete K2 if records or backups already depend on K2.
- Pause migration and keep both K1 and K2 active if the fault is unrelated to compromise.
- Reverting writers to K1 is permissible only when K1 is still considered safe and approved.
- Never automatically reverse-rewrap merely to match older code; inspect metadata and AAD first.
- Record config revisions to know the exact cutover timestamp.

If K1 is compromised, rollback must never re-enable K1 access simply because new application code hit a bug. Instead, fix the reader/writer or transition to another replacement key; temporary availability impact may be accepted per incident policy.

## 16. Conditions for Retiring K1

Do not retire K1 based solely on migration worker status. Verify:

- No active records reference K1-wrapped DEKs.
- No new writes use K1 after cutover.
- Zero K1 decrypt requests from runtimes over a window covering batch jobs and infrequently run workloads.
- Backups, archives, snapshots, exports, and DR copies are re-wrapped, past retention, or covered by an approved recovery plan.
- All consumers, jobs, and support tools have migrated.
- Restore drills succeed with data migrated to K2.
- Audit logs and inventory confirm key usage.
- Owners and approvers sign off on retirement.

Once criteria are met:

1. Revoke K1 Decrypt/Unwrap permissions from runtimes and migration workers.
2. Monitor deny events to catch missed dependencies.
3. Disable K1 per procedure.
4. Retain through any policy/retention waiting period.
5. Destroy K1 per approvals and key destruction procedures.

If archives require K1 long-term, the key can be retained in a decrypt-only state with strict permissions, network constraints, and auditing. This is a time-bound exception with a named owner, not a justification for keeping broad runtime permissions.

## 17. Auditing and Separation of Duties

Each phase must generate evidence:

- Who created K2, who modified policies, and who approved.
- When reader rollout completed and writer cutover occurred.
- Which key version was used for each operation.
- How many records migration workers processed, error counts, and checkpoints.
- Who altered K1 permissions, disabled, or destroyed it.
- Restore drill results and verification of remaining data.

Never log plaintext DEKs, KEKs, private keys, passwords, or tokens. Audits should capture key ID/version, principal, action, request ID, outcome, timestamp, and correlation ID.

Separate runtime, migration, and key administration roles. Whoever runs migration should not by default hold permission to change policies or destroy keys. Irreversible actions require organizational approval workflows.

## 18. Pre-Production Test Plan

| Test Category | Scenario | Expected Result |
|---|---|---|
| Compatibility | Old and new readers read K1 records | Error-free before cutover |
| New version | New reader reads K2 records | Exact plaintext returned |
| Metadata integrity | Modify `keyVersion`/AAD | Rejected |
| Writer cutover | Multiple instances switch to K2 | Zero K1 writes after rollout completes |
| Permissions | Runtime holds role-scoped permissions only | No key administration privileges |
| Re-wrap | Transition encrypted DEK from K1 to K2 | Data ciphertext remains readable |
| Concurrency | Record updated during migration | Optimistic lock prevents overwrite |
| Idempotency | Worker restarts after crash | K2 records not misprocessed |
| Throttling | KMS returns throttling/timeouts | Backoff retries; online SLOs protected |
| Rollback | Application rolls back after K2 records exist | Readers still decrypt K2 |
| Backup/restore | Restore data after rotation | Data readable per retention |
| Retirement | Revoke K1 after migration | Dependent requests detected and denied |

Run rehearsals in staging with representative data, followed by a bounded production canary. Never test disabling or destroying production K1 during routine testing.

## 19. Reference Deployment Runbook

A practical runbook can be structured as follows:

| Phase | Actions | Gate to Proceed |
|---|---|---|
| Prepare | Inventory, create K2, verify policies/backups | K2 works and recovery is verified |
| Reader rollout | Deploy dual-read to all consumers | Zero K1-only readers remain |
| Writer cutover | Switch active write version to K2 | Metrics confirm all writes use K2 |
| Data migration | Batch re-wrap DEKs | Pending records reach 0 or approved exceptions exist |
| Validation | Verify backups, restores, audits, and K1 decrypt usage | No unexplained dependencies remain |
| Retire | Revoke permissions, disable, wait, and destroy K1 | Approvals and retention gates satisfied |

Each gate requires a responsible owner, evidence, stop conditions, and a safe fallback state. If metrics are unreliable or the inventory is incomplete, do not proceed to retirement.

## 20. Common Risks and Design Mistakes

| Mistake | Consequence | Mitigation |
|---|---|---|
| Switching writers before all readers support K2 | Old instances fail to read new records | Reader-first rollout and consumer inventory |
| Storing only an alias without key version | Cannot identify which key protected a record | Persist `keyId`/version with ciphertext and authenticate metadata |
| Falling back to K1 when K2 fails | Masks errors and writes data under old key unintentionally | Select key from metadata; writers fail safe |
| Re-wrapping after a DEK was exposed | Ciphertext can still be decrypted with old DEK | Generate fresh DEK and re-encrypt |
| Migration without optimistic locking | Overwrites newer data | Conditional update on record version |
| Non-idempotent migration | Retries corrupt or duplicate side effects | Checkpoints, event IDs, and pre-process version checks |
| Destroying K1 while backups still depend on it | Historical data cannot be restored | Retention checks and restore drills |
| Granting admin privileges to migration workers | Increases blast radius if worker is compromised | Separate roles and restrict actions/resources |
| Not monitoring K1 usage after cutover | Misses stale consumers or anomalous access | Audits/metrics by key version and principal |
| Rolling back to K1-only reader code | Cannot read K2 data | Retain backward-compatible readers across rollback versions |

## 21. Zero-Downtime Rotation Completion Checklist

- [ ] Rotation type identified: KEK, DEK, signing key, or credentials.
- [ ] Active data, archives, backups, snapshots, replicas, and consumers inventoried.
- [ ] K2 created; algorithm, policy, region, and recovery verified.
- [ ] `keyId`/`keyVersion` and integrity-protected metadata persisted with data.
- [ ] Readers supporting K1/K2 deployed across all instances and consumers.
- [ ] Positive/negative tests passed for both versions.
- [ ] Writers switched to K2 via observable revisioned config/canary.
- [ ] Zero K1 writes confirmed after cutover.
- [ ] Choice between DEK re-wrap and re-encryption based on DEK trust status.
- [ ] Migration uses optimistic locking, idempotency, checkpoints, and rate limiting.
- [ ] Latency, KMS quotas, errors, retries, and remaining K1 record counts monitored.
- [ ] Backup/restore and infrequently accessed data verified.
- [ ] K1 permissions revoked by principal/action and deny events observed.
- [ ] K1 disabled/destroyed only after meeting retention and approval gates.
- [ ] Audit evidence, runbooks, owners, and rehearsal results archived.

Zero-downtime key rotation is a controlled transition between two key versions. A reliable design requires compatible readers first, writers switching to the new key, safe data migration, revoking old permissions after verification, and destroying keys only once all dependencies—including backups and archives—are resolved.
