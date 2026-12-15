# Destruction Verification

Destruction verification is the step of proving that a cryptographic key has been destroyed according to the approved scope, method, and policy. Sending a `DeleteKey` command, deleting a file, receiving a successful HTTP response, or seeing a key ID disappear from an admin console is not sufficient to conclude key material is gone. Evidence must show which key was handled, which copies were within scope, which system executed it, which results were verified, and what limitations remain.

In key lifecycle management, destruction is usually the final step after a key has been retired or revoked, dependencies have been migrated, and retention requirements have been resolved. A mistaken destruction can render data unrecoverable; a mistaken verification can leave the organization believing a secret is gone while copies still persist in HSM backups, snapshots, replicas, archives, or offline devices. Therefore, clearly separate the **destruction request**, **destruction execution**, **result verification**, and **destruction record closure**.

## 1. What Does Destruction Verification Prove?

A strong destruction record must prove four things:

1. **Right target:** key ID, version, fingerprint, or provider identifier is accurately matched; no confusion with aliases or similarly named keys.
2. **Right scope:** key material and copies lie within the defined scope, including exports, encrypted key blobs, backups, snapshots, replicas, caches, and related storage devices.
3. **Right method:** the destruction method suits the key type, storage location, risk level, and reuse or decommissioning requirements.
4. **Trustworthy evidence:** results come from an authoritative source, tie to the right target and timestamp, identify executors/approvers, are auditable, and contain no secrets.

Verification does not mean proving an absolute physical statement beyond observability. For example, a managed KMS service may only provide a key's scheduled-deletion state, completion timestamp, and audit events; the customer does not directly observe the provider's storage chips. Records must accurately describe the evidence the provider supplies and service responsibilities, without turning a "request received" state into a claim that "key material has been physically destroyed."

## 2. Distinguishing States in the Destruction Workflow

States should reflect actual progress and have consistent definitions in the inventory. A reference model:

| State | Meaning | Minimum evidence to transition |
|---|---|---|
| `DESTROY_REQUESTED` | Destruction request received | Event ID, requester, reason, scope, and timestamp |
| `DESTROY_PENDING` | Checking dependencies, retention, approvals, or waiting out delay period | Preflight results, owner, and open conditions |
| `DESTROY_AUTHORIZED` | Authorized by personnel with proper authority | Approvals, role separation, and confirmation that no dependency blocks destruction |
| `DESTROY_IN_PROGRESS` | Destruction or sanitization command initiated | Execution ID, provider/device reference, and start time |
| `DESTROY_SUBMITTED` | Provider accepted the request but has not confirmed completion | Response ID or job ID; must note it is not the final result |
| `DESTROYED` | Destruction method completed per defined criteria with evidence | Provider/device confirmation or appropriate record, scope verified |
| `PARTIALLY_DESTROYED` | Some copies destroyed, but remaining copies or exceptions exist | List of processed locations and remaining locations |
| `DESTROY_FAILED` | Destruction command failed or verification unsuccessful | Error code, root cause, attempts, and remediation action |
| `DESTROY_EXCEPTION` | Approved exception exists, such as legal hold or backups under retention | Exception decision, owner, deadline, and controls |

Not every platform uses these exact names. Some providers use `PendingDeletion`, `Disabled`, `Deleted`, or similar states. Map provider states to internal inventory states according to actual semantics. `Disabled` usually only prevents usage; `PendingDeletion` may still have a recovery window; `Deleted` in an API may only remove a resource reference. Never infer that key material was sanitized solely from a state name.

Track lifecycle state, material state, and copy state separately. For instance, a key version may be deleted from primary KMS while an HSM backup remains retained per policy; or a key file may be deleted from the original disk while an immutable backup persists under retention. A single status field cannot express these facts.

## 3. Defining Scope Before Verification

Before reviewing evidence, establish a complete list of objects and copies within the destruction scope. Identification should include:

- Immutable `key_id` and version; aliases are mutable references.
- Key type, algorithm, purpose, state, and cryptoperiod.
- Fingerprint, public key identifier, or certificate serial suitable for matching without exposing the private key.
- Provider, account/project, region, HSM partition/security domain, resource reference, and storage location.
- Owner, custodian, approver, workloads, and dependent data.
- Wrapping relationships among KEKs, DEKs, and encrypted key blobs.
- Exports, backups, snapshots, replicas, archives, caches, swap/pagefile, and offline devices.

With envelope encryption, determine which KEK wraps which DEK, where wrapped DEKs are stored, and whether independent copies of the KEK exist. Destroying a shared KEK can cause multiple services to lose decryption capability. With asymmetric keys, distinguish private key material from public keys, certificates, and trust metadata; destroying a private key does not require deleting public keys needed to verify historical signatures.

Scope must also account for legal holds, retention, incident investigations, and archival obligations. If an immutable backup must remain retained, the record must specify that the copy still exists, who has access, and when it will next be reviewed for handling. Never mark the entire object `DESTROYED` while any copy falls outside verified results.

## 4. Evidence to Collect by Destruction Method

No single evidence type fits every method. Evidence must correspond to the actual mechanism executed and link directly to the right key version or medium.

| Method | Primary evidence | Limitations to document |
|---|---|---|
| Delete key object in KMS | Provider event/audit record, key ID/version, operation ID, final state, and timestamp | API may remove metadata or resource before all internal copies expire; follow provider semantics |
| Destroy key in HSM | HSM audit log, key object identifier, partition/security domain, operator/quorum record, and command result | Must determine whether backup domains, replication, or other HSMs hold copies |
| Delete key file from disk | Path/resource list, operation logs, copy checks, and media sanitization confirmation if required | File absence does not prove physical blocks or snapshots were erased |
| Device sanitize/secure erase | Serial number, model, firmware, sanitize job/result, completion status, and witness | Command must cover the right device; independent snapshots or backups need separate handling |
| Physical destruction | Asset tag/serial, chain of custody, method, appropriate photos/records, and processor certificate | Certificate must describe actual devices and scope, not merely acknowledge device receipt |
| Crypto-erasure | Key hierarchy, proof of destruction of all decryption/wrapping keys, replica/backup inventory, and check that no recovery paths remain | Valid only if all target data is encrypted and no plaintext or alternative keys exist |
| Certificate/PKI revocation | CA audit event, serial, CRL/OCSP update, key lifecycle event, and trust store state | Certificate revocation alone does not prove the private key was destroyed |

A log showing a command was invoked proves only that a request was made. A `202 Accepted` response or job ID usually only indicates the task was queued. Use only completion states confirmed by an authoritative source, combined with target and scope checks, to transition to `DESTROYED`.

## 5. Verifying Destruction in KMS and HSM

### 5.1. Managed KMS Services

For provider-managed KMS, verify via APIs, audit events, and documentation of exact service semantics. Check that:

1. Key ID, version, or resource reference matches the approved request.
2. The destruction command was invoked by a valid principal rather than an unknown temporary principal.
3. The provider returned an operation ID, request ID, or independently queryable audit record.
4. The final state meets deletion criteria per the service; deletion waiting or recovery windows have elapsed if applicable.
5. Aliases, grants, policies, replicas, and related regions no longer provide an unauthorized usage path.
6. Provider-managed backups or recovery mechanisms are accurately described within service and contractual scope.

If the provider enforces a waiting period before permanent deletion, scheduling deletion should only be recorded as `DESTROY_PENDING` or an equivalent state. During that window, the key may still be recoverable or exist in an inactive state. Records must include the expected completion date/time and a tracking workflow.

### 5.2. Self-Managed HSMs

For HSMs, verify the key object in the exact partition or security domain, command execution output, audit logs, and operator identities. If the operation requires quorum or dual control, retain evidence of the role-holders who participated and the approved decision; do not record recovery shares, PINs, or individual secrets in the record.

Account for copies in HA clusters, HSM backups, secure backup files, disaster recovery devices, and backup domains. Deleting a key object on one HSM does not automatically remove exported copies or backups protected elsewhere. If the HSM has a backup/restore mechanism, determine whether a destroyed key object can be restored from old backups and how tombstones or event ledgers prevent that.

### 5.3. Distinguishing Key Deletion from Access Revocation

Revoking IAM grants, disabling keys, or deleting aliases are measures to prevent usage. They may be needed before destruction, but they do not prove key material has been destroyed. Conversely, deleting key material may not delete metadata, public keys, or audit records that must be retained. Records must separately document access blocking, key material deletion, and metadata retention.

## 6. Verifying Destruction on Disk and Storage Devices

For key files, first determine whether the file holds a raw key or an encrypted key blob. Then check the location list: original filesystem, temp directories, repositories, container images, artifacts, snapshots, backups, replicas, swap/pagefiles, and crash dumps. Checking only the original path proves nothing beyond the file no longer being at that path.

For HDDs, SSDs, USB flash drives, or NVMe drives, evidence must reflect the chosen media sanitization method. Record serial, model, firmware, tool, sanitize job ID, completion status, and witness. For SSDs, never treat single-file overwrites or TRIM as proof that all NAND pages were erased. For copy-on-write filesystems, handle snapshots and historical blocks per architecture. For cloud volumes, use status and confirmations provided by the provider; customers should not claim direct inspection of physical media without observability.

If a device cannot be reliably sanitized or lacks a verification method, apply an appropriate alternative such as physical destruction, or explicitly document the exception and risk. Never substitute a generic confirmation statement lacking source, serial, or scope.

## 7. Verifying Crypto-Erasure

Crypto-erasure relies on destroying all keys required to decrypt data. This is not a single-file wrapped-key deletion. You must prove the target data was encrypted under the identified key hierarchy and no other decryption path remains.

Verification steps should include:

- Identifying all ciphertexts, volumes, objects, backups, and replicas in scope.
- Identifying DEKs, KEKs, wrapping keys, recovery keys, and exports capable of unwrapping data.
- Verifying key material was destroyed across all relevant providers, HSMs, partitions, regions, and backup domains.
- Checking escrow, split-key shares, offline backups, disaster recovery, and provider recovery windows.
- Verifying no plaintext, exports, or unencrypted copies exist outside scope.
- Checking event ledgers/tombstones preventing old snapshots from restoring destroyed keys.
- Recording exceptions, such as backups still under retention that cannot be decrypted due to destroyed keys.

A failed decryption test alone is insufficient to prove crypto-erasure: the cause could be wrong context, missing permissions, wrong endpoint, or network errors. Combine proof of key material destruction, verification of all recovery paths, and controlled testing in a safe environment. Do not attempt to recover the real raw key simply to prove it cannot be recovered.

## 8. Chain of Control and Evidence Integrity

Destruction evidence can be tampered with, lost, or attributed to the wrong device without controls. Each record should have a unique event ID and linked fields:

- Request ID, change/incident ID, and approval reference.
- Key ID, version, fingerprint, or public key reference.
- Provider resource ID, HSM partition, device serial, or storage resource.
- Method, tool/firmware version, execution/job ID.
- Requester, approver, executor, and verifier.
- Request time, execution time, provider confirmation time, and closure time.
- Result, error code, exceptions, unresolved scope, and attached evidence.

Logs should be stored in an audit system with access control, tamper resistance, or tamper detection. Digital signatures or hash chains can detect alterations, but the audit signing key must be managed independently of the key material being destroyed. If a key about to be destroyed is used to sign its own destruction evidence, verifying the record after the key disappears will be difficult; use an independent trust anchor or signing key.

Never write raw keys, private keys, recovery shares, passphrases, tokens, PINs, or sensitive plaintext into logs. Fingerprints/public key references and provider request IDs are typically sufficient to correlate objects. Restrict read access to records, retain per policy, and log every access to the evidence.

## 9. End-to-End Destruction Verification Workflow

### Step 1: Intake and Check Approvals

Verify event ID, requester, reason, scope, owner, custodian, approvals, and legal-hold conditions. If approvals are missing or retention is disputed, keep in a pending state and escalate to authorized personnel.

### Step 2: Reconcile Key Identity

Compare `key_id`, version, fingerprint, provider reference, and purpose against the inventory. Check alias mappings and confirm the current alias does not point to a different version. If any critical identifier mismatches, halt verification and investigate the discrepancy.

### Step 3: Reconcile Dependencies and Copies

Check workloads, DEKs/KEKs, backups, snapshots, replicas, exports, caches, archives, and storage locations. Identify which copies are destroyed, under retention, in progress, or of unknown status. Each exception needs an owner and a resolution deadline.

### Step 4: Check Execution Results

Retrieve provider audit events, HSM logs, sanitize job results, or destruction certificates from trusted sources. Match operation ID, resource ID, timestamp, actor, and final state. If the result is only accepted/submitted/pending, do not close destruction.

### Step 5: Independent Verification

An independent person or system verifies the evidence and scope. Depending on the method, this may mean checking provider status via read-only APIs, inspecting HSM audit logs, checking sanitize output, matching asset serials, or checking event ledgers. Verification must not require exposing key material.

### Step 6: Assess Exceptions and Completion Level

If remaining copies, backup retention, legal holds, or provider windows exist, assign `PARTIALLY_DESTROYED`, `DESTROY_PENDING`, or `DESTROY_EXCEPTION`. Never transition the whole key record to `DESTROYED` just because the primary object vanished.

### Step 7: Update Inventory and Close Record

Update to `DESTROYED` only when criteria are met and sufficient evidence exists. Retain historical metadata, tombstones, and relationships to replacement key versions. Close the event with results, exceptions, verifier, and timestamp. If failed, keep the error, assign an owner, and create remediation actions.

## 10. Verification Decision Diagram

```mermaid
flowchart TD
    A[Receive destruction evidence] --> B[Match key ID, version, and resource]
    B --> C{Right target?}
    C -->|No| X[FAIL: stop and investigate]
    C -->|Yes| D[Check scope and dependencies]
    D --> E{Remaining copies or legal hold?}
    E -->|Yes| P[PARTIAL or EXCEPTION, assign owner]
    E -->|No| F[Check method and provider/device result]
    F --> G{Result completed?}
    G -->|No| Q[PENDING or FAILED]
    G -->|Yes| H[Evaluate independent evidence]
    H --> I{Trustworthy and right scope?}
    I -->|No| X
    I -->|Yes| J[Update inventory DESTROYED]
    J --> K[Store audit evidence and close event]
```

## 11. Example Verification Record

The YAML example below describes a key version destroyed in a KMS. Values illustrate structure only, not output from a real provider.

```yaml
destruction_record:
  event_id: KEY-DESTROY-2026-0142
  request:
    change_id: CHG-2026-0831
    reason: retired-key-after-migration
    requested_by: key-owner
    approved_by: security-custodian
  key:
    key_id: billing-data-kek
    version: "v3"
    provider: cloud-kms
    resource_reference: billing-data-kek-v3
    fingerprint_reference: "provider-key-fingerprint"
  execution:
    method: provider-key-destruction
    operation_id: provider-operation-78421
    submitted_at: "2026-11-28T03:00:00Z"
    completed_at: "2026-11-28T03:12:00Z"
    provider_final_state: DESTROYED
  scope:
    primary_key_object: verified
    aliases_and_grants: verified
    replicas_and_regions: verified
    wrapped_dek_dependencies: migrated
    backups: retention_expired
  verification:
    independent_reviewer: security-operations
    provider_audit_reference: audit-event-5518
    status: PASS
    verified_at: "2026-11-28T03:20:00Z"
  final_state: DESTROYED
```

In practice, `provider_final_state: DESTROYED` should be recorded only when the provider actually defines and confirms that state. If the provider only returns `PendingDeletion`, maintain a pending state and re-check after the delay period. Fields like `backups: retention_expired` or `replicas_and_regions: verified` require separate evidence; do not fill them in based on assumptions.

A minimal destruction report can be formatted as follows:

```text
Event: KEY-DESTROY-2026-0142
Key: billing-data-kek / v3
Method: Provider key destruction
Provider operation: provider-operation-78421
Final provider state: DESTROYED
Dependency review: PASS
Backup/replica review: PASS
Independent verification: PASS
Exceptions: NONE
Inventory state: DESTROYED
```

This is a report template. Every field must be populated from real evidence—never use example values to confirm an actual destruction.

## 12. Cases Where Completion Cannot Be Confirmed

The following cases must remain pending, partial, or failed:

- Provider has only accepted the command and has not completed the deletion window or sanitize job.
- Only a CLI log showing exit code 0 exists without a resource ID or final status.
- Key object disappeared from the UI, but APIs/audit events or replicas have not been checked.
- Alias was deleted, but the key version still exists and can be invoked by resource reference.
- Primary HSM deleted the key, but secure backups or DR HSMs still hold unprocessed copies.
- Key file is gone from the original path, but snapshots, backups, repositories, swap, or crash dumps have not been checked.
- Crypto-erasure destroyed one wrapped blob, but the KEK or copies of the DEK still exist.
- Physical destruction certificate does not match serial/asset tag or only confirms device receipt.
- Unresolved legal holds, immutable backups, or retention requirements exist.
- Owner, scope, or source of evidence cannot be determined.

In these cases, explicitly record what is complete, what is not, who is responsible, and the conditions to proceed. A partial status is far more valuable than an unsubstantiated full confirmation.

## 13. Common Mistakes When Verifying Destruction

- **Confusing `DeleteKey` with material destruction:** verify API semantics and the provider's final state.
- **Using an accepted response as completion proof:** track the operation ID to a terminal state and retain audit events.
- **Checking only the primary region:** reconcile replicas, backup regions, HSM DR, and related accounts/projects.
- **Failing to distinguish aliases and key versions:** use immutable identifiers, fingerprints, or provider resource references.
- **Failing to check encrypted key blobs:** verify KEKs, passphrases, recovery shares, and backups that could unwrap blobs.
- **Ignoring retention/legal holds:** record exceptions, owners, and review dates; do not claim all copies are destroyed.
- **Self-verifying one's own operation:** require an independent reviewer based on risk level and separation of duties.
- **Storing secrets in evidence:** record only metadata, reference IDs, and results; exclude key material, PINs, tokens, and recovery shares.
- **Failing to retain tombstones:** old snapshots or replication replay could recreate an active state; retain authoritative destruction events.
- **Marking `DESTROYED` too early:** transition status only after scope and method meet criteria.

## 14. Real-World Scenario: Verifying KEK Destruction After Migration

A payment service migrated DEKs from KEK `v3` to KEK `v4`. The operations team submitted a request to destroy `v3`. The KMS provider returned an operation ID and a `PendingDeletion` status because the service enforces a waiting period before permanent deletion.

During the waiting period, the team checked the inventory to confirm no workloads were creating new data with `v3`, all retained wrapped DEKs had been rewrapped to `v4`, and data could be decrypted with the new version. The team reviewed backups, replicas, regions, grants, and aliases; any retention exceptions were recorded with owners and deadlines. Audit events confirmed who scheduled deletion and when the provider accepted the request.

Once the waiting period ended, the team re-queried the provider using the operation ID and key resource reference. The provider returned the final state per service semantics; an independent reviewer matched the audit record and confirmed exact version `v3`. The team checked regions/replicas and updated the inventory. If backups containing `v3` key material remained retained per retention policy, the record had to accurately show those copies were still protected or rendered undecryptable by design—exceptions could not be removed from the report.

Only when all conditions within scope were met did the team close the event and transition the state per convention. `v4` continued operating with its own lifecycle record; destruction of `v3` must never inadvertently impact the replacement version.

## 15. Destruction Verification Checklist

- [ ] Event ID, reason, owner, approver, and approved destruction scope exist.
- [ ] Key ID, version, fingerprint, or resource reference matches inventory.
- [ ] Disable/revoke/alias-delete operations are distinguished from key material destruction.
- [ ] KEK/DEK relationships, workloads, and dependent data have been identified.
- [ ] Exports, encrypted key blobs, backups, snapshots, replicas, archives, and DR have been checked.
- [ ] Legal holds, retention, and approved exceptions have been handled.
- [ ] Execution evidence includes operation ID/job ID, actor, resource ID, and timestamp.
- [ ] Final state is confirmed by an authoritative source, not merely accepted/submitted/pending.
- [ ] Destruction method suits KMS/HSM, HDD/SSD, cloud storage, or crypto-erasure.
- [ ] Replicas, backup domains, regions, and provider recovery windows within scope have been verified.
- [ ] An independent reviewer or four-eyes check exists based on risk level.
- [ ] Audit evidence contains no raw keys, private keys, recovery shares, PINs, tokens, or plaintext.
- [ ] Tombstones and historical metadata prevent unauthorized recovery or reactivation.
- [ ] Inventory accurately reflects `DESTROYED`, `PARTIALLY_DESTROYED`, `DESTROY_PENDING`, or `DESTROY_EXCEPTION`.
- [ ] Exceptions have owners, deadlines, and follow-up action plans.

Destruction verification is a conclusion grounded in identity, scope, method, and evidence. When these four elements align, the organization can clearly explain which key was destroyed, what remains under exception, and why the final inventory state is trustworthy. If evidence is insufficient, keep the status pending or partial until verification is complete.
