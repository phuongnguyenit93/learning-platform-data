# Destroying Keys in KMS

## Learning Objectives

After this lesson, you can:

- Explain what `destroy key` in a Key Management Service (KMS) means for key material, metadata, and encrypted data.
- Distinguish disable, revoke, schedule deletion, cancel deletion, destroy, and rotate key.
- Identify dependencies that may prevent key destruction from truly eliminating decryption capability, such as replicas, backups, exports, key caches, and unwrapped DEKs.
- Plan controlled key destruction with approvals, waiting periods, and audit evidence.
- Design verification workflows before and after KMS confirms a key has been destroyed.

## 1. Why Key Destruction Is a Special Operation

A KMS manages cryptographic keys so applications can request encryption, decryption, signing, verification, or data key wrapping without directly holding long-lived key material. Throughout its lifecycle, a key may be created, granted access, used, rotated, suspended, revoked, and finally destroyed.

Key destruction is the intentional end of the lifecycle. When key material needed for decryption is eliminated across all usable locations, the corresponding ciphertext can become practically undecryptable. This is a key mechanism in crypto-erasure: data remains as ciphertext, while recoverability is removed by destroying the cryptographic secret protecting it.

However, a resource deletion command in a KMS UI is insufficient to prove data has been crypto-erased. Key material may persist in replicas, backups, other HSM devices, external key stores, recovery packages, or application memory. A previously unwrapped DEK can also continue decrypting data while it persists in plaintext. Therefore, key destruction must be treated as a controlled governance workflow covering dependency analysis, data migration, approvals, waiting, destruction, and verification.

A key destruction decision can affect more systems than the service that created the key. For example, a tenant KEK may wrap millions of DEKs; those DEKs protect transaction records, attachments, backups, and long-term archival data. Destroying a KEK too early can render all historical data unrecoverable even though the ciphertext remains intact.

## 2. Terminology and Scopes to Distinguish

| Term | Meaning | Primary outcome |
|---|---|---|
| Disable | Turns off key usage via KMS | New operations are denied per provider policy; key material usually persists |
| Revoke access | Revokes permissions of a principal, grant, or workload | The revoked principal can no longer invoke granted operations |
| Retire | Marks a key as no longer used for creating new data | May retain permission to decrypt historical data |
| Rotate | Transitions operations to a new key version or key | Old key may still be needed to read historical data |
| Schedule deletion | Registers intent to destroy and begins a waiting period | Key enters pending-deletion state; cannot yet conclude key material was erased |
| Cancel deletion | Cancels scheduled deletion within provider-permitted window | Key may return to a manageable or usable state per provider semantics |
| Destroy / purge | Destroys key material per semantics of KMS/HSM or external key holder | Usability of key material is eliminated within the verified scope |
| Delete metadata | Deletes aliases, labels, or administrative records | Does not prove key material was destroyed |

These terms do not share identical semantics across all providers. Some KMS platforms offer schedule deletion with mandatory waiting periods; some have soft-delete and purge protection; some HSMs require dedicated ceremonies or quorums. When implementing, verify APIs, states, limits, and commitments for the exact provider, key type, and region configuration.

In this lesson, `destroy key` refers to the final outcome an organization aims to achieve: key material within the approved scope can no longer be recovered or used from any managed copy. `Schedule deletion` is only one step in that workflow.

## 3. Key Destruction Does Not Mean Data Deletion

A KMS usually does not store business ciphertext. Destroying a key in KMS does not automatically delete database records, storage objects, logs, snapshots, or backups. It affects the ability to perform cryptographic operations requiring that key material.

Suppose data `P` is encrypted into ciphertext `C` using key `K`:

```text
C = Encrypt(K, P)
P = Decrypt(K, C)
```

If `K` truly no longer exists anywhere usable and no other equivalent secret exists, a holder of `C` cannot perform normal decryption to recover `P`. Yet if a copy `K'` identical to `K` exists, or a cached plaintext DEK, or a backup capable of restoring `K`, the data remains recoverable.

Hence, separate three questions:

1. **Has the key material been destroyed?** Consider all versions, replicas, backups, HSMs, external stores, and recovery packages.
2. **Which data depends on the key?** Consider ciphertexts, wrapped DEKs, metadata, backups, exports, and downstream systems.
3. **Does an alternative decryption path exist?** Consider stored plaintext, key caches, key material copies, standby keys, escrow, and exports.

Deleting an alias or removing a catalog record only addresses metadata management. It does not answer the question about key material.

## 4. Objects That Can Be Destroyed in KMS

Before acting, identify the exact target object and destruction scope. KMS platforms may model keys in several ways:

- **Logical key resource:** a key resource with a stable ID, policy, aliases, and usage configuration.
- **Key version:** a version of key material belonging to a logical key, typically appearing upon rotation or importing new material.
- **Regional replica:** a key copy synchronized or managed in another region.
- **Imported key material:** key material generated by the organization and imported into KMS; its lifecycle may differ from KMS-generated keys.
- **External key:** a key held in an external system where KMS acts as a proxy or orchestrates operations.
- **HSM object:** a physical or logical object managed inside an HSM, possibly having its own destruction procedure.

Destroying a key version may differ from destroying an entire logical key. Deleting an alias may remove only a friendly name. Deleting a replica may not delete the primary. Deleting an association record in an application does not affect the KMS resource. Never infer destruction scope solely from button labels or API names.

Pre-destruction inventory must record at minimum provider, account/project, partition, region, key ID, version ID, key type, algorithm, usage, origin, state, replicas, aliases, and resource policy. For imported or external keys, add the source location and accountable person at the system holding the key material.

## 5. State Model of the Destruction Workflow

A generalized lifecycle can be represented as follows. Actual state names depend on the provider.

```mermaid
stateDiagram-v2
    [*] --> Enabled
    Enabled --> Disabled: Stop usage
    Disabled --> DeletionScheduled: Approved and scheduled
    DeletionScheduled --> Disabled: Canceled within allowed window
    DeletionScheduled --> Destroyed: Waiting period elapsed and purge succeeded
    Destroyed --> [*]
```

`Enabled` allows operations per policy. `Disabled` usually blocks new cryptographic operations while retaining key material. `DeletionScheduled` reflects recorded destruction intent and may include a waiting period. `Destroyed` is the terminal state per provider commitment.

In internal governance systems, model additional business states to avoid confusion:

| Business state | Meaning | Transition condition |
|---|---|---|
| `REQUESTED` | Destruction request exists | Requester and reason identified |
| `ASSESSED` | Scope and dependencies evaluated | Inventory, retention, legal hold, and impact approved |
| `APPROVED` | Necessary approvals obtained | Dual control or quorum met |
| `FROZEN` | Workloads prevented from creating new dependencies | Aliases, policies, or application routing locked per plan |
| `MIGRATED` | Data to be retained has been rekeyed or handled | Data, backup, and restore checks passed |
| `SCHEDULED` | KMS accepted the deletion schedule | Provider request ID and expected timestamp stored |
| `CANCELED` | Scheduled deletion canceled | Reason, actor, and evidence recorded |
| `DESTROYED` | Provider confirmed final destruction | Exact key/version/region verified |
| `BLOCKED` | Conditions prevent proceeding | Dependencies, holds, errors, or approvals need resolution |

Business states track the overall workflow, while provider states reflect the resource's capability inside KMS. Never record `DESTROYED` internally simply because a schedule-deletion API call succeeded.

## 6. Disable, Revoke, and Destroy Solve Different Problems

Disable is a measure to halt usage temporarily or during a waiting phase. If a workload still holds KMS permissions while the key is disabled, requests may be denied. Key material usually persists and can be re-enabled if policy and provider state allow.

Revoke access revokes permissions of a principal or grant. This is an identity and authorization control. If another principal remains authorized, the key can still be used. Revoking permissions also does not delete key material or previously retrieved plaintext.

Destroy eliminates usability of key material within the defined scope. This is an end-of-lifecycle operation and is usually irreversible once completed.

| Need | Appropriate measure | Rationale |
|---|---|---|
| Pause a workload calling the wrong key | Disable or policy deny | Allows investigation and recovery |
| A service is no longer allowed to use a key | Revoke grant/IAM | Narrows principal permissions |
| Stop creating new ciphertexts with old key while reading old data | Retire or policy allowing decrypt/unwrap only | Preserves historical reading capability |
| Move data to a new key | Re-encrypt or rewrap depending on architecture | Decouples data from old key |
| Eliminate expired key material with no remaining dependencies | Schedule deletion then destroy | Ends lifecycle |
| Handle key compromise | Incident response, revoke, rotate/rekey, assess data, and destroy per plan | Destruction alone does not invalidate exposed copies |

If a key is suspected of compromise, do not wait for a deletion window to expire before starting containment. Block usage, revoke permissions, rotate keys, assess data scope, and investigate copies. Destroying old key material can be a subsequent step, yet does not make already copied ciphertext or retrieved plaintext safe again.

## 7. Conditions for Effective Crypto-Erasure

Crypto-erasure relies on the assumption that ciphertext can only be decrypted using the destroyed key material or an equivalent secret. Verify the following conditions:

1. Data was encrypted using suitable algorithms and configurations; keys have sufficient entropy and were not misused.
2. All key material copies within the destruction scope have been identified, including replicas, backups, exports, escrow, and external systems.
3. No plaintext DEKs, KEKs, or equivalent keys remain in caches, processes, crash dumps, swap, temp files, or application devices.
4. No other key version, recovery key, or backup decryption path can open the same data.
5. Backups and archives also depend on the destroyed key, or have been handled under separate retention policies.
6. Metadata needed to prove scope was retained without retaining key material.

If any condition is missing, narrow the conclusion accordingly. For instance, you may confirm the primary KMS key is destroyed while being unable to assert crypto-erasure of all data until off-KMS backups are verified.

Crypto-erasure also does not replace legal or contractual data deletion requirements. If an organization must physically delete ciphertext, remove indexes, delete data replicas, or remove identifying metadata, those tasks must follow a separate data deletion workflow. Conversely, in some archival models, keeping anonymized ciphertext after key destruction may be part of the design; this decision requires legal, security, and data-owner approval.

## 8. Key Dependency Graph

A key often has direct and indirect dependencies. For example, in envelope encryption:

```mermaid
flowchart TD
    KEK[KEK in KMS] --> WDEK[Wrapped DEK]
    WDEK --> DATA[Data ciphertext]
    DEK[Plaintext DEK during processing] --> DATA
    DATA --> DB[Database]
    DATA --> OBJ[Object storage]
    DATA --> BAK[Backups and snapshots]
    WDEK --> META[Metadata: key ID, version, context]
    KEK --> REP[Replicas / HSM / external key store]
    KEK --> REC[Recovery package / escrow]
```

This graph shows destroying a KEK can break unwrapping of many DEKs. Yet if a DEK was stored in plaintext in another system, destroying the KEK does not remove that DEK. If backups hold wrapped DEKs, backups remain undecryptable after KEK destruction unless another KEK or DEK copy exists.

Before destroying, trace at minimum:

- Which ciphertexts use the key directly, which key version, and which algorithm?
- Which DEKs are wrapped by the KEK, and where do wrapped blobs reside?
- Which applications can unwrap or cache DEKs?
- Which backups, snapshots, archives, data lakes, CDC logs, and regional copies contain ciphertext or wrapped keys?
- Are there key exports, escrow, recovery kits, or HSM backups?
- Do downstream services use the key for signing, MAC, tokens, certificates, or data authentication?

If the inventory cannot answer these questions, the proper state is `BLOCKED` until system owners complete the data. Never treat failing to find a dependency as proof that none exists.

## 9. Envelope Encryption and KEK Destruction Risks

In envelope encryption, applications generate or request KMS to generate a DEK. The DEK encrypts data; the KEK in KMS wraps the DEK for safe storage.

```text
DEK = GenerateDataKey()
Ciphertext = Encrypt(DEK, Plaintext)
WrappedDEK = KMS.EncryptOrWrap(KEK, DEK)

When reading:
DEK = KMS.DecryptOrUnwrap(KEK, WrappedDEK)
Plaintext = Decrypt(DEK, Ciphertext)
```

Destroying the KEK prevents applications from unwrapping DEKs protected solely by that KEK. This can lose decryption capability for massive datasets without deleting any ciphertext.

Two common migration approaches exist:

**Rewrap DEKs:** use the old KEK to unwrap the DEK and wrap the same DEK under the new KEK. Data ciphertext remains unchanged. This lowers processing cost for large datasets, yet the DEK itself stays the same and may be unsuitable when the DEK itself is suspected compromised or policy requires rotating data-encrypting material.

**Generate a new DEK and re-encrypt data:** decrypt with the old DEK, generate a new DEK, re-encrypt plaintext, and store the new wrapped DEK. This replaces the data-protecting key but requires handling consistency, capacity, downtime, transactions, and backups.

Never destroy the old KEK until verifying all wrapped DEKs requiring retention have been rewrapped or data has been re-encrypted. For long-term archival data, check archives and offline backups as well.

## 10. Key Copies and Frequently Overlooked Locations

Destruction is effective only within the controlled scope. The following locations are often overlooked:

| Location | Verification question |
|---|---|
| Multi-region replicas | Have replicas been deleted or destroyed per provider semantics? Is there replication lag? |
| HSM cluster | Do partitions/nodes share objects or backup objects? Has the destruction ceremony completed? |
| Imported key material | Do originals remain at the key origin, import files, or staging devices? |
| External key store | Did KMS only disconnect, or was key material in the external manager actually destroyed? |
| KMS/HSM backups | Can key objects or key material be restored from backups? Who holds restore permissions? |
| Escrow/recovery kits | Are shares, recovery packages, or copies distributed to trustees? |
| Secret managers/configs | Do key bytes, wrapping keys, or credentials capable of accessing keys exist? |
| Application memory | Do plaintext DEKs remain in caches, heap dumps, crash dumps, or running processes? |
| CI/CD and admin machines | Do export files, artifacts, environment variables, or debug records contain key material? |
| DR sites and archives | Are there copies outside the primary region, account, or operations team? |

Not all metadata is key material. Key IDs, fingerprints, algorithms, creation times, and audit events usually need retention for traceability. Conversely, raw key bytes, wrapped recovery secrets, or key-recoverable backups must be managed as secret assets.

## 11. Key Caches and Plaintext Already Released from KMS

KMS can control unwrapping or decryption, yet once an application receives a plaintext DEK, KMS cannot automatically erase that plaintext from application memory. Thus, a destroy command can block subsequent unwraps without necessarily stopping running processes from continuing decryption.

Application design should:

- Limit DEK lifetime in memory and cache size.
- Evict cache entries upon disable/revoke events or key version retirement.
- Never log key bytes into logs, traces, exceptions, metrics labels, crash reports, or telemetry.
- Restrict heap dumps, core dumps, swap, and debugger access on sensitive workloads.
- Stop or restart workloads per runbook when certainty is needed that in-memory plaintext keys are no longer used.
- Include explicit key IDs/versions in cache keys so DEKs are never confused across tenants or versions.

Managed-memory runtimes may not guarantee absolute zeroization due to garbage collection, copy-on-write, or internal copies. If RAM erasure is critical, choose libraries, runtimes, and platforms with appropriate commitments while documenting residual limits. Never claim KMS destroy erased all plaintext copies in every client's memory.

## 12. Backups, Archives, and Recoverability

Backups may hold ciphertext, wrapped DEKs, key metadata, or entire recovery packages. Distinguish:

- Encrypted data backups: persist after key destruction; decryptability depends on the key.
- Key metadata backups: may be needed to identify key IDs, versions, and contexts; should not hold raw key material.
- HSM/KMS backups capable of recovering key material: can invalidate crypto-erasure if restore remains possible.
- Escrow/recovery packages: may be approved valid recovery paths; must be explicitly addressed in the destruction decision.

If the organization claims key destruction renders backups unrecoverable, verify no key backup or escrow remains capable of restoring key material. If policy requires retaining data for a period, ensure readability throughout that period before destruction. The goals of "irrecoverable deletion" and "preserving recoverability" can conflict; the data owner must decide and record the choice.

A restore drill should test both positive and negative cases: retained data still restores using the new key; data approved for crypto-erasure cannot be decrypted through managed recovery paths. Never run destructive tests on production keys or sole backups.

## 13. Business Conditions, Retention, and Legal Holds

Before destroying, the data owner must confirm:

- Data has passed its retention period or been migrated per policy.
- No legal holds, investigations, disputes, audits, or evidence-preservation requirements apply.
- Contracts, SLAs, and recovery commitments allow key destruction.
- Copies, archives, logs, and derived data have been evaluated.
- The business owner accepts the irreversible consequences.

One key may serve multiple purposes. For instance, a signing key may have signed still-valid tokens, an HMAC key may authenticate historical webhooks, and an encryption key may protect retained backups. Destroying simply because one application stopped using it can break other consumers.

For multi-tenant keys, identify tenant boundaries. Never destroy a shared key if other tenants still depend on it, unless migrated and confirmed by all stakeholders. Tenant metadata and key mappings must be verified before running batches.

## 14. Permissions and Approvals

Destruction is a high-privilege operation. The account creating a request should not simultaneously self-approve and execute the final purge. A typical control model includes:

- **Key owner:** accountable for intended use, dependencies, and business decisions.
- **Key custodian:** manages technical operations in KMS/HSM and operational evidence.
- **Security approver:** confirms risk assessment, access controls, and destruction scope.
- **Data owner:** confirms data and retention status.
- **Compliance/legal:** participates when retention or evidentiary obligations exist.
- **Operator:** executes approved operations; does not independently alter scope.

Depending on criticality, organizations may require dual control, M-of-N approval, or HSM quorums. Approvals must bind to a specific key ID/version, account, region, reason, data scope, timing, and recovery plan during the deletion window. Never reuse a blanket approval for an unfixed list of keys.

IAM should separate permissions to view metadata, disable, schedule deletion, cancel deletion, purge, manage replicas, and restore backups. Final purge permissions should be restricted to dedicated, conditional, audited roles. Never grant broad destroy permissions to runtime workloads.

## 15. Waiting Periods and Deletion Windows

Many KMS platforms provide a deletion window giving organizations time to detect errors and cancel schedules before key material is purged. Minimum/maximum periods, API states, and cancel permissions vary by provider.

Deletion windows add value when used to complete checks and observation. During this window:

1. Verify key ID, version, region, and account in the request.
2. Monitor workloads still calling Encrypt, Decrypt, Sign, Verify, Wrap, or Unwrap.
3. Check batch jobs, scheduled tasks, and restore workflows that may not have run during observation.
4. Verify migration and backup restore tests are complete.
5. Check events, metrics, and alerts for key access errors.
6. Allow owners to request cancellation if dependencies or retention changes are discovered.

Waiting periods do not replace an inventory. A quarterly workload may produce zero requests for several days; hence observation windows must align with the longest usage cycle and data lineage, not merely the absence of recent log traffic.

## 16. End-to-End Key Destruction Workflow

The following workflow is a general template. Map it to exact provider states and APIs.

```mermaid
flowchart TD
    A[Receive destruction request] --> B[Identify key and owner]
    B --> C[Inventory dependencies and retention]
    C --> D{Eligible?}
    D -- No --> X[BLOCKED: supplement or resolve dependencies]
    D -- Yes --> E[Independent approval]
    E --> F[Freeze creation of new dependencies]
    F --> G[Rewrap / re-encrypt / archive per decision]
    G --> H[Verify restore and reconcile]
    H --> I[Schedule deletion]
    I --> J[Monitor deletion window]
    J --> K{New findings?}
    K -- Yes --> L[Cancel or keep pending state]
    K -- No --> M[Provider purge / destroy]
    M --> N[Readback status and check replicas]
    N --> O[Store evidence and close request]
```

### Step 1: Intake Request and Pin Identity

Requests must state reason, owner, key type, key ID, version, account/project, region, purpose, related data, and desired timing. Use immutable IDs rather than aliases alone because aliases can be repointed to other keys.

### Step 2: Gather Inventory and Dependencies

Cross-check KMS inventory with application catalogs, databases, object storage, backups, archives, data pipelines, HSMs, and external key managers. Record all consumers, wrapped DEKs, replicas, and recovery paths. If dependencies cannot be determined, transition to `BLOCKED`.

### Step 3: Evaluate Retention and Recoverability

Data owners confirm retention periods, legal holds, SLAs, and recovery needs. Explicitly choose one outcome: retain data under a new key, keep undecryptable ciphertext, delete data via a separate workflow, or defer destruction.

### Step 4: Approval

Bind approvals to the finalized inventory. If dependencies change post-approval, re-evaluate. Approvals should not just confirm "agree to delete key"; they must demonstrate approvers understand the data scope and irreversible consequences.

### Step 5: Freeze Creation of New Dependencies

Switch writers to the new key and update routing or policies so workloads stop creating new ciphertexts under the key slated for destruction. Maintain read access for old data during migration if planned. For shared keys, migrate all producers before continuing.

### Step 6: Migrate Retained Data

Execute rewrapping or re-encryption. For rewrapping, verify newly wrapped DEKs unwrap and decrypt sample ciphertext. For re-encryption, verify records, checksums, nonces, authentication tags, and metadata are updated atomically. Check archives, snapshots, and backups.

### Step 7: Test Restore and Reconcile

Test-restore retained data from representative backups using the new key. Reconcile object counts, versions, checksums, and migration states. Verify no valid consumers still depend on the old key.

### Step 8: Schedule Deletion

Authorized operators call the schedule-deletion API on the exact immutable key ID/version. Store request ID, timestamp, deletion window, actor, approval ID, and response. Read back status from KMS to confirm the schedule was recorded.

### Step 9: Monitor the Deletion Window

Watch for denied requests, failed jobs, restores, unfinished batches, and owner feedback. Maintain a clear cancellation runbook. If new dependencies emerge, do not proceed merely because a schedule exists; cancel or transition to `BLOCKED`.

### Step 10: Verify Destruction and Close Request

After purge time, read back status from the provider. Check each replica and external key manager within the approved scope. Store evidence without key material. Mark `DESTROYED` only when all scope conditions are verified; if an out-of-scope system remains unconfirmed, note what could not be concluded.

## 17. Safe API Design and Automation

Key destruction automation requires guardrails to prevent targeting the wrong key, duplicate runs, or bypassing approvals. A workflow can apply the following logical steps:

```text
request = loadDeletionRequest(requestId)
assert request.status == APPROVED
assert request.approval.keyId == request.keyId
assert request.inventoryVersion == currentInventory.version
assert request.legalHold == false
assert request.dependenciesResolved == true

key = kms.getKey(request.provider, request.account, request.region, request.keyId)
assert key.id == request.keyId
assert key.versionScope == request.versionScope
assert key.status in request.allowedPreDeletionStates

freezeNewUsage(request.keyId)
verifyMigrationAndRestore(request.migrationEvidence)
scheduleDeletion(key.id, request.deletionWindow)
recordProviderRequestAndReadBack()
```

This is pseudocode illustrating guardrails, not direct APIs for any provider. Function names, states, and schedule/cancel capabilities must be replaced with official SDKs/APIs.

Implementation principles:

- **Idempotency:** one request ID schedules deletion once in business terms; retries must read state before re-invoking.
- **Compare-and-set:** check inventory version and key state before advancing steps, avoiding acting on stale data.
- **Immutable target:** approvals bind to key ID/version/region; never resolve aliases at purge time without re-verifying.
- **Separation of duties:** requester, approver, and purger are separated per policy.
- **Explicit state transitions:** allow only valid transitions; never jump directly from `REQUESTED` to `DESTROYED`.
- **Fail closed:** halt if approvals, inventory, legal-hold checks, or provider readbacks are missing.
- **Rate limits and batch boundaries:** process in small batches with key count caps, checkpoints, and kill switches.
- **Audit correlation:** internal request IDs must link to provider operation IDs and each replica's logs.

Never write a script accepting a list of aliases and bulk-deleting them. If batching is required, resolve aliases to immutable IDs, generate a preview, calculate dependency counts, and aggregate approvals for that exact list before execution.

## 18. Error Handling, Retries, and Race Conditions

Key destruction is a high-impact operation; naive retries can corrupt state. Scenarios to handle:

| Scenario | Risk | Handling |
|---|---|---|
| Timeout after scheduling | Unclear whether provider received the request | Read back status before retrying |
| Alias target changed | Destroying the wrong key | Use immutable IDs and verify mapping at execution time |
| Inventory changed post-approval | Missing new dependencies | Compare inventory versions; require re-assessment |
| Two operators running concurrently | Competing operations | Locking or compare-and-set on internal request |
| Slow replica synchronization | One region still retains the key | Check each region and replication status |
| Deletion window expires during investigation | Key purged before resolution | Pre-deadline alerts, on-call owners, and tested cancel permissions |
| Cancel timeout | Unclear if schedule was canceled | Readback; never assume cancellation succeeded |
| Provider API returns unclear status | Prematurely closing request | Keep `PENDING_VERIFICATION`, open incident if past SLA |

Each operation should log separate outcomes: sent request, received response, readback status, and business state. An HTTP 2xx or SDK call does not replace readback.

## 19. Destroying Key Versions, Key Rings, and Multi-Region Keys

In key rings with multiple versions, identify which data uses each version. Just because a new version is active for writers does not mean old versions have zero dependencies. Readers may still need old versions to decrypt historical data.

A safe strategy is:

1. Switch writers to the new version.
2. Keep readers capable of selecting the right version based on ciphertext metadata.
3. Track and migrate data version by version.
4. Destroy old versions only when no ciphertexts or wrapped keys require them.
5. Verify aliases and policies no longer point to the old version.

In multi-region setups, a logical key may have automatic replicas or independently managed replicas. Understand whether destroy propagates, requires per-replica deletion, or deletes only the primary. Check replication status, disconnected regions, and regions recovering from outages. An offline replica may not receive the destruction command immediately.

If a provider supports multi-region keys with shared material, semantics may differ from independent-copy models. Rely on documentation and readbacks for the exact service. Never assume deleting one region deletes all regions.

## 20. Imported Keys and External Key Stores

With imported key material, KMS may manage metadata and usage permissions while the original key material source remains in the organization's systems. Destroying a key in KMS does not automatically destroy source files, backups, key-generation devices, or imports in other environments.

With external key stores, KMS may forward cryptographic operations to an external key manager. Two separate actions may exist:

- Deleting or disconnecting the external key in KMS.
- Actually destroying key material in the external key manager.

Disconnecting may prevent KMS from calling the key, yet key material still exists and may be usable via another path. Workflows must coordinate with the external system owner, retain destruction evidence at the source, and verify no recoverable copies remain.

For HYOK/BYOK, define responsibilities between the service provider and the key-owning organization. Contracts and runbooks must clarify who can schedule, who can purge, who holds backups, and how key material destruction is proven.

## 21. Key Types Have Different Destruction Impacts

| Key type | Impact upon destruction | Special checks |
|---|---|---|
| Data Encryption Key (DEK) | Data directly encrypted with DEK may lose decryption capability | Wrapped DEKs, plaintext caches, all data copies |
| Key Encryption Key (KEK) | DEKs wrapped by KEK may become unwrappable | All wrapped DEKs, rewrapping, backups, and replicas |
| Signing private key | Cannot generate new signatures with that key | Still-valid tokens/signatures, trust stores, timestamps, and verification policies |
| HMAC key | Cannot generate new MACs or verify old MACs with that key | Webhooks, log integrity, historical messages, and verifying consumers |
| TLS/private certificate key | Cannot establish or maintain certain key-based auth flows | Certificate lifecycle, endpoints, mTLS, rotation, and sessions |
| Recovery/wrapping key | May lose ability to recover many other keys | Escrow, HSM backups, split knowledge, and DR |

Destroying a signing key does not automatically invalidate old signatures mathematically; verification systems can still check signatures using the public key. However, trust policies, certificate status, timestamps, and token lifetimes can affect signature acceptance. Destroying a private key also does not replace revoking certificates or updating trust policies.

Destroying an HMAC key can prevent systems from verifying historical logs or messages. If long-term historical verification is required, design a transition to another verification mechanism or store independent evidence before destroying.

## 22. Destroying Keys During a Compromise Incident

When key material exposure is suspected, classify the secret type and likelihood that attackers obtained a copy. Destroying in KMS cannot recall key copies already exfiltrated. If a key was exported, attackers can continue using their copy regardless of KMS state.

Incident response workflows typically require:

1. Isolate suspected workloads and principals; revoke exposed credentials or grants.
2. Disable or block the old key to stop KMS operations where appropriate.
3. Determine timeline, scope, data, and algorithms affected.
4. Generate new keys and switch producers/consumers per emergency plan.
5. Re-encrypt data or rewrap DEKs if aligned with the threat model.
6. Assess signatures, tokens, MACs, certificates, backups, and exported data.
7. Destroy the old key when no dependencies remain and sufficient evidence exists.
8. Preserve audit logs and forensic evidence per retention.

If an attacker already obtained a plaintext DEK, rewrapping the DEK under a new KEK does not make that DEK safe again. When a DEK is exposed, generate a new DEK and re-encrypt data. If a KEK is exposed while DEKs were not, still evaluate whether attackers could obtain wrapped DEKs and unwrap them.

## 23. Audit Trails and Destruction Evidence

A destruction record must allow auditors to answer: who requested, who approved, who executed, which key was destroyed, why, which data was affected, which dependencies were handled, what the provider confirmed, and when.

Store fields including:

- Internal request ID and provider operation ID.
- Immutable key ID, version, account/project, region, key type, and purpose.
- Owner, requester, approver, operator, and timestamps for each action.
- Reason, ticket/change reference, retention decision, and legal-hold result.
- Inventory version, dependency summary, migration evidence, and restore-test results.
- Scheduled time, deletion window, cancel events if any, and final destroy timestamp.
- Provider readback, replica/external confirmations, and final status.
- Unverified scope or limitations of the conclusion.

Audit records must never contain raw key material, plaintext DEKs, secret shares, or recovery credentials. Fingerprints, key IDs, and non-sensitive metadata may be stored if policy allows. Audit records require tamper-resistant controls, restricted read access, and retention independent of the key being destroyed.

Do not delete audit logs simultaneously with the key. If destroying a key would render audit data undecryptable, migrate audits to an appropriate encryption/retention mechanism before destruction.

## 24. Monitoring and Alerting

Useful metrics and alerts:

| Metric | Purpose |
|---|---|
| Count of keys in deletion scheduled state | Detect backlogs or abnormal deletion schedules |
| Time remaining until purge | Alert before the final cancellation deadline |
| Decrypt/Unwrap requests after freeze | Detect still-active dependencies |
| Denied workloads or principals | Identify unmigrated consumers |
| Migration completion and restore tests | Measure readiness before destruction |
| Replica/external confirmation lag | Detect unsynchronized destruction scope |
| Cancel rate and cancel reasons | Spot issues in inventory or approval workflows |
| Destroy failures or unknown states | Trigger operational remediation |

Avoid putting sensitive key IDs, tenant IDs, or personal data into high-cardinality metric labels. Use internal request IDs in access-controlled logs and aggregated group dashboards.

## 25. Example: Destroying a SaaS Tenant's KEK

A SaaS platform uses a separate KEK per tenant. Each record has its own DEK; DEKs are wrapped by the tenant's KEK. Tenant A terminates service and requests data destruction per contract.

Before destroying, the operations team must identify all database shards, object storage, backups, archives, search indexes, and pipelines holding Tenant A's data. After the data owner confirms retention and legal holds, the system closes new writes, stops generating DEKs, and blocks workloads from using the old KEK.

If the contract requires retaining certain data for a period, the team must move that data to storage and keys matching retention. If full crypto-erasure of tenant data is required, the team verifies no wrapped DEKs need retention and no recovery package can re-open the KEK. After independent approval, the key is scheduled for deletion, monitored through the deletion window, and finally purged.

After purging, the team reads back key status, verifies replicas and external systems, checks denied unwrap requests, and stores audit evidence. Ciphertext may remain in backups under retention, yet no managed decryption path remains. The report must specify which backups persist, expiration dates, and the basis for concluding unrecoverability.

If the tenant has an archive required for compliance, the KEK shared with that archive cannot be destroyed. Isolate retained data onto dedicated keys and policies before destruction. This illustrates why destruction decisions must rely on actual dependencies rather than tenant contract status alone.

## 26. Pseudocode Example: Controlled Destruction Orchestration

The snippet below illustrates application-layer checks. Interfaces are abstract; KMS calls must be implemented using official SDKs and provider policies.

```java
import java.time.Instant;
import java.util.Objects;

record KeyTarget(String provider, String account, String region,
                 String keyId, String versionId) {}

record DeletionApproval(String requestId, KeyTarget target,
                        String inventoryVersion, String approver,
                        Instant approvedAt) {}

record KeySnapshot(String keyId, String versionId, String state,
                   boolean hasReplica, boolean hasExternalCopy) {}

interface KeyInventory {
    String currentVersion(KeyTarget target);
    boolean dependenciesResolved(KeyTarget target);
    boolean legalHoldExists(KeyTarget target);
    boolean migrationAndRestoreVerified(KeyTarget target);
}

interface KmsGateway {
    KeySnapshot describe(KeyTarget target);
    String scheduleDeletion(KeyTarget target, int waitingDays,
                            String idempotencyKey);
}

interface AuditSink {
    void record(String requestId, String event, String detail);
}

final class KeyDestructionCoordinator {
    private final KeyInventory inventory;
    private final KmsGateway kms;
    private final AuditSink audit;

    KeyDestructionCoordinator(KeyInventory inventory,
                              KmsGateway kms, AuditSink audit) {
        this.inventory = Objects.requireNonNull(inventory);
        this.kms = Objects.requireNonNull(kms);
        this.audit = Objects.requireNonNull(audit);
    }

    String schedule(DeletionApproval approval, int waitingDays) {
        KeyTarget target = approval.target();
        if (approval.requestId().isBlank() || approval.approver().isBlank()) {
            throw new IllegalArgumentException("Missing approval identity");
        }
        if (!approval.inventoryVersion().equals(
                inventory.currentVersion(target))) {
            throw new IllegalStateException("Inventory changed; reassess");
        }
        if (inventory.legalHoldExists(target)) {
            throw new IllegalStateException("Legal hold blocks destruction");
        }
        if (!inventory.dependenciesResolved(target)
                || !inventory.migrationAndRestoreVerified(target)) {
            throw new IllegalStateException("Dependencies are not resolved");
        }

        KeySnapshot before = kms.describe(target);
        if (!before.keyId().equals(target.keyId())
                || !Objects.equals(before.versionId(), target.versionId())) {
            throw new IllegalStateException("KMS target mismatch");
        }
        if (before.hasReplica() || before.hasExternalCopy()) {
            throw new IllegalStateException("Replica/external review required");
        }

        String operationId = kms.scheduleDeletion(
                target, waitingDays, approval.requestId());
        audit.record(approval.requestId(), "DELETION_SCHEDULED",
                "providerOperationId=" + operationId
                        + "; keyId=" + target.keyId()
                        + "; versionId=" + target.versionId());
        return operationId;
    }
}
```

The example intentionally stops before the final purge operation. In a real system, purging must be a separate action requiring post-window readback, checking that approvals remain valid, verifying provider state, and handling replicas. Never grant purge permissions to the constructor or typical workload roles.

Limitations of the example:

- Interfaces cannot replace IAM checks, dual control, and provider state verification.
- `hasReplica`/`hasExternalCopy` should be expanded into lists and per-copy verification statuses.
- Locking or compare-and-set is needed to prevent two competing requests.
- Audits must be structured with signatures or append-only stores; never concatenate untrusted data into logs without encoding.
- Waiting periods must fall within provider limits and align with organizational policy.

## 27. Testing the Destruction Workflow

Testing should focus on blocking conditions, states, and evidence. Never use production keys or sole backups to test destructive operations.

| Scenario | Expected result |
|---|---|
| Key still has active consumers | Do not schedule; transition to `BLOCKED` |
| Legal hold exists | Do not schedule and record reason |
| Inventory version changes post-approval | Require re-assessment/re-approval |
| Alias points to a different key | Halt due to immutable ID mismatch |
| Schedule times out while provider received it | Readback finds existing operation; do not blindly create duplicate requests |
| Cancel during deletion window | Read back and verify schedule was canceled |
| Cancel fails | Maintain pending-verification state and alert owner |
| Unsynchronized replica | Do not conclude entire scope destroyed |
| Wrapped DEKs still use old KEK | Migration check fails; do not purge |
| Backup restore needs old key | Do not purge before handling retention |
| Old key version still has ciphertexts | Retain version or re-encrypt first |
| Workload still caches plaintext DEKs | Execute cache expiry/restart and evaluate memory boundary |
| External key only disconnected | Do not mark crypto-erasure complete |
| Destroy succeeds and readback confirms | Transition to `DESTROYED` for verified scope |
| Audit log contains key bytes | Test fails; remove secret and handle incident |

Beyond unit tests, run integration tests against provider sandboxes to verify schedule, cancel, purge, version, region, and IAM permission semantics. Update provider documentation whenever APIs or deletion window configurations change.

## 28. Common Mistakes

1. **Deleting an alias and assuming the key is destroyed.** Aliases are reference names; key material may remain intact.
2. **Marking destroyed right after scheduling.** Scheduling only starts a waiting period.
3. **Destroying a KEK without checking wrapped DEKs.** Data may lose decryptability en masse.
4. **Overlooking backups and archives.** Backups may require the old key or hold recoverable copies.
5. **Checking requests over only a few days.** Monthly/quarterly workloads may not appear in recent logs.
6. **Believing disable erases already unwrapped plaintext.** DEKs in memory can keep working.
7. **Destroying one replica and concluding all regions are clean.** Replica scope depends on provider semantics.
8. **Failing to distinguish imported and external keys.** Source copies may persist in other systems.
9. **Having one person request, approve, and purge.** Lacks separation of duties.
10. **Skipping post-API readback.** Timeouts or sync failures can leave states ambiguous.
11. **Using aliases in batch scripts.** Aliases can change targets between preview and execution.
12. **Destroying a signing key while forgetting certificates/tokens.** Key lifecycle and trust lifecycle are related yet distinct scopes.
13. **Keeping key backups for safety while claiming crypto-erasure.** Recovery copies invalidate the claim.
14. **Failing to keep independent audit evidence.** Post-destruction, the organization cannot prove scope or actors.

## 29. Checklist Before Scheduling Deletion

- [ ] Identified immutable key ID, version, provider, account, and region.
- [ ] Distinguished logical key, key version, alias, replica, and external key.
- [ ] Identified owner, purpose, algorithm, and usage.
- [ ] Completed consumer and dependency inventory.
- [ ] Reviewed wrapped DEKs, ciphertexts, databases, objects, snapshots, backups, and archives.
- [ ] Reviewed HSM backups, imported material, escrow, and recovery packages.
- [ ] Identified caches, plaintext DEKs, and running workloads.
- [ ] Confirmed retention, legal holds, SLAs, and restore requirements.
- [ ] Explicitly chose rewrap, re-encrypt, keep ciphertext, or delete data.
- [ ] Completed migration and restore tests for retained data.
- [ ] Froze writers and blocked new dependency creation.
- [ ] Obtained independent approvals bound to the exact target and inventory version.
- [ ] Verified schedule/cancel/purge permissions and dual control.
- [ ] Verified deletion window and on-call coverage during waiting period.
- [ ] Prepared alerts, cancel runbook, and timeout handling.

## 30. Post-Destruction Verification Checklist

- [ ] Provider confirmed final state for exact key ID/version.
- [ ] Checked all regions and replicas within scope.
- [ ] Obtained confirmation from external key manager or imported key source where applicable.
- [ ] Verified no backup/recovery copies can restore key material within declared scope.
- [ ] Verified workloads no longer unwrap/decrypt with the old key.
- [ ] Handled caches and plaintext keys in processes per runbook.
- [ ] Retained data still restores using the new key.
- [ ] Data within crypto-erasure scope has no managed decryption path remaining.
- [ ] Audit evidence is stored independently without key material.
- [ ] Report clearly states verified portions and any remaining limitations.

## 31. Self-Check Questions

**1. Why is `ScheduleKeyDeletion` insufficient to mark a key as destroyed?**

Because this operation typically only registers a deletion schedule and begins a waiting window. Key material may still exist and remain usable or cancelable per provider semantics.

**2. Does disabling a key produce crypto-erasure?**

Generally no. Disabling blocks certain KMS operations while key material remains; unwrapped plaintext keys may also persist in memory.

**3. Does deleting an alias delete key material?**

No such conclusion can be drawn. An alias is a reference or friendly name; check the state of the underlying key resource.

**4. What happens if a KEK is destroyed while wrapped DEKs remain?**

Applications may be unable to unwrap DEKs, making ciphertexts depending on those DEKs undecryptable. Rewrap or re-encrypt before destruction if data must be retained.

**5. Does rewrapping change data ciphertext?**

Usually no. Rewrapping changes the wrapping layer of the same DEK; data ciphertext stays unchanged. If the DEK is exposed, evaluate re-encrypting with a new DEK.

**6. Why must application caches be checked?**

Applications may continue using plaintext DEKs fetched from KMS before the key was disabled or destroyed. KMS does not automatically clear copies in client memory.

**7. Do encrypted data backups automatically disappear after destroying a key?**

No. Ciphertext may still persist; decryptability depends on whether key material or other recovery paths remain.

**8. Why do imported keys require checking the key creation source?**

Because KMS may only hold an imported copy. Originals or backups at the source system may persist after KMS deletes its copy.

**9. When must deletion be canceled?**

When unresolved dependencies, legal holds, failed migrations, invalidated approvals, or incorrect key scopes are discovered, and the provider still allows cancellation.

**10. Why shouldn't aliases be used as the sole target in batch destruction?**

Aliases can be repointed. Approvals and execution must bind to verified immutable key IDs/versions.

**11. Does destroying a private signing key make old signatures unverifiable?**

Not necessarily. Public keys can still verify old signatures; trust policies, certificate status, and timestamps govern whether systems accept signatures.

**12. What conditions allow concluding crypto-erasure is complete?**

Must verify key material and all copies/recovery paths in scope were eliminated, no usable plaintext keys remain, data genuinely depended on that key, and no alternative key exists.

**13. Why is separation of duties required?**

Because key destruction can cause irreversible data loss. Separating requester, approver, and executor reduces mistakes and privilege abuse.

**14. If the schedule API times out, should it be retried immediately?**

No. Read back state and operation ID first to avoid duplicate operations or mishandling state.

**15. Does destroying a KEK neutralize a KEK already exported by an attacker?**

No. Attackers can keep using their copy. Incident response, rotation/rekeying, data assessment, and destroying managed copies after handling dependencies are needed.

**16. Why run a restore test before destruction?**

To prove retained data can recover using the new key and backups no longer depend on the old key.

**17. Can a multi-region key be destroyed solely via an operation in the primary region?**

Only if provider semantics guarantee that scope and it is verified. If replicas are independent or regions are offline, verify separately.

**18. Should audit records store raw key material to prove a key existed?**

No. Use immutable IDs, fingerprints, and permitted metadata; never store raw keys, plaintext DEKs, or recovery secrets.

**19. What should be done if a key is used for both encryption and signing?**

Identify all purposes and consumers, separate keys by purpose if architecture permits, and handle data and trust lifecycles for each purpose before destruction.

**20. When must `PENDING_VERIFICATION` be maintained?**

When provider responses or replica/external states are unclear, readback fails, or evidence is insufficient to conclude destruction completed.

## 32. Conclusion

Destroying keys in KMS is the end-of-lifecycle operation for a key and can permanently remove decryption capability for data depending on it. A secure workflow must identify the exact key and version, build a dependency inventory, confirm retention, migrate retained data, enforce independent approvals, use monitored deletion windows, verify replicas and copies, and store audit evidence after the provider confirms the final state.

Mark complete only within the verified scope. If external keys, backups, caches, or replicas remain unverified, reports must state limitations clearly rather than claiming comprehensive crypto-erasure.
