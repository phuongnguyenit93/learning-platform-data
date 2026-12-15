# Destruction Evidence

**Destruction evidence** is the collection of records and technical trails used to prove that a key destruction request was approved, executed on the right target, reached the expected state, and was thoroughly handled across all relevant locations. Evidence helps key owners, operations teams, auditors, and independent assessors understand which key was destroyed, who executed it, when, by what mechanism, and what exceptions remain.

In key lifecycle management, destroying a key is an operation that can permanently eliminate the ability to decrypt data, restore backups, or use the key for verification. Therefore, a "deleted" message or a `DISABLED` status alone is insufficient to close a record. Evidence must connect the business decision to the technical operation and verification results.

## 1. Why Is Key Destruction Evidence Needed?

Key destruction evidence serves multiple objectives:

- **Operational control:** confirms the operation was performed on the right key, right version, right scope, and following the right procedure.
- **Accountability:** identifies the requester, approver, executor, and witness when required.
- **Auditing:** provides records to evaluate retention policies, separation of duties, access management, and procedural compliance.
- **Risk management:** detects keys persisting in backups, replicas, standby devices, caches, or dependent systems.
- **Incident response:** helps determine when a key stopped being used, the scope processed, and remaining copies requiring investigation.
- **Proving crypto-erasure:** supports evaluating whether encrypted data copies can still be decrypted using any remaining key copy.

A strong record does not just log the final result. It must show the path from request to approval, execution, verification, and record closure. This is especially critical when destroying production keys, root keys, key encryption keys (KEKs), backup protection keys, or keys shared by multiple applications.

## 2. What Questions Must Evidence Answer?

An evidence package can be evaluated using the following questions:

| Question | Information required |
|---|---|
| Which key was destroyed? | Key identifier, version, key type, purpose, system, and management scope |
| Who authorized destruction? | Requester, owner, approver, rationale, and approval timestamp |
| Who executed it? | Account or operator identity, role, executing system, and witness if required |
| When was it executed? | Timestamps for request, approval, start, completion, and logging; store in UTC and preserve original timezone if applicable |
| How was it destroyed? | KMS/HSM operation, memory wiping, crypto-erasure, sanitization, or physical destruction |
| How far was the scope processed? | Primary copy, versions, replicas, backups, snapshots, exports, standby devices, and derived copies |
| How was the result verified? | Operation response, post-destruction state, audit logs, independent checks, and reuse check results |
| What issues remain? | Copies awaiting expiration, legal holds, offline devices, operation errors, exceptions, and accountable owners |

If a record lacks the key identifier and version, readers may confuse one key with another. If only an API response exists without evidence covering backups and replicas, destruction scope is unclear. If exceptions are omitted, the record creates a false impression of completion while some copies still exist.

## 3. Categories of Evidence

No single file or record fits every environment. Typically, multiple categories of evidence serving different purposes must be combined.

### 3.1. Governance and Approval Evidence

This category proves destruction was justified and properly authorized:

- Key destruction request form or ticket with a unique reference ID.
- Key owner identity, business system, and destruction reason.
- Impact assessment covering stored data, decryption capability, digital signatures, backups, and disaster recovery.
- Approval from the data owner or authorized personnel per policy.
- Evidence of separation of duties or dual control for high-impact operations.
- Confirmation that retention requirements, legal holds, and recovery timeframes were reviewed.

Approvals must bind to the exact key identifier and operation scope. A generic approval like "clean up old keys" is insufficiently specific when a system holds multiple keys or versions.

### 3.2. Technical Execution Evidence

This category shows which operations were sent to the key management system or device:

- Event logs from KMS/HSM, including event IDs or transaction IDs.
- Affected key identifier, version, partition, slot, or device, depending on platform.
- Executing principal or account identity, authentication method, and role used.
- Operation name, non-sensitive parameters, timestamp, and returned result.
- Pre- and post-operation states, such as active, disabled, pending deletion, or destroyed.
- Logs from applications or orchestration systems if the operation passed through an intermediate workflow.

Never record key values, PINs, admin passwords, secret tokens, recovery shares, or key-recoverable data in tickets or logs. Restrict read access to records because metadata about systems, operators, and key structures can also be sensitive.

### 3.3. Result Verification Evidence

A successful response shows only that the system accepted or processed a request per API semantics. Post-operation checks appropriate to the platform are required:

- Querying key status via an independent API or management console.
- Confirming the old key identifier is no longer in a usable state.
- Controlled testing to confirm attempts to use the old key are rejected, if the test is safe and appropriate.
- Checking HSM zeroization or deletion status per device documentation.
- Reconciling copies, replicas, and backups against the inventory.
- Confirming exception-handling workflows have closed or have a specific accountable owner and deadline.

A negative test has limitations. For instance, an API rejecting an operation could stem from revoked access permissions or a disabled key rather than proof that key material was erased. Therefore, results must be read alongside execution logs and system state evidence.

### 3.4. Scope and Copy Evidence

Keys can exist in multiple forms and locations. Scope evidence must show the organization examined:

- Primary copy and key versions in KMS/HSM.
- Exports or wrapped key copies in applications or data stores.
- Multi-region replicas, standby nodes, standby HSM devices, and DR environments.
- Backups, snapshots, images, configuration copies, and offline archives.
- Caches, process memory, dumps, and buffers if key material ever left KMS/HSM.
- Derived keys, session keys, or other keys capable of recreating equivalent access.

For backups with retention periods, evidence may include expiration schedules, retention policies, batch deletion confirmations, or media destruction records. If a copy cannot be deleted immediately, clearly record its continued existence, usage-prevention controls, expected handling date, and responsible owner. Never mark the entire record complete if the destruction scope has not met defined conditions.

### 3.5. Media Destruction Evidence

When keys are stored on devices or physical media requiring sanitization or destruction, records may include:

- Asset tag, serial number, media type, and location prior to handover.
- Handover party, receiving party, timestamp, and signatures in the chain of custody.
- Sanitization or destruction method, equipment/procedure used, and result.
- Witness, service vendor, batch ID, and destruction certificate if applicable.
- Photos or on-site records when required by policy and when capturing images does not expose sensitive information.
- Reconciliation of media count handed over versus processed and missing counts.

Vendor certificates must specify the exact asset scope or batch processed. A generic certificate lacking asset tags, serial numbers, or links to the handover manifest struggles to prove a specific device was destroyed.

## 4. Evidence by Destruction Method

Evidence type must match the actual mechanism used. You cannot use the same confirmation template for logical key deletion in a KMS and physical device destruction.

| Method | Primary evidence | Additional checks needed |
|---|---|---|
| Key destruction in KMS | Audit event, key ID/version, principal, operation ID, timestamp, and post-destruction state | Exact meaning of state, deletion waiting period, replicas, backups, and recovery rights |
| Key zeroization in HSM | Device logs, partition/slot or key object ID, command result, and device status | Whether command affects one key or whole device; HSM backups, security domains, and standby copies |
| Crypto-erasure | Proof of destruction for required DEKs/KEKs, key dependency diagram, and ciphertext inventory | No remaining key copies, wrapping keys, exports, or other recovery paths |
| Clearing material in apps | Workflow logs, application version, buffer clearing results, and dump/cache controls | Provider, runtime, heap dumps, swap, replicas, and application-created copies |
| Media sanitization/destruction | Asset inventory, chain of custody, method, records, and processing certificate | Complete asset reconciliation; method appropriate to media type and policy |

With cloud-provider-managed KMS services, customers typically observe events and states only via the control plane and service documentation. Customers should not claim to have directly witnessed physical erasure inside provider infrastructure without corresponding evidence. Records must clearly state what evidence the customer collected, what confirmations came from the provider, and the scope each type of evidence covers.

## 5. Workflow for Creating and Closing Evidence Records

The workflow below applies to both KMS/HSM key destruction and handling keys on storage media. Each organization must tailor it to policy and platform capabilities.

1. **Open record:** create a unique request ID; record reason, owner, system, key identifier, and planned version to destroy.
2. **Confirm scope:** check key type, data dependencies, copies, backups, replicas, standby devices, and all recovery paths.
3. **Impact assessment and approval:** determine data still requiring access, retention requirements, legal holds, replacement plans, and authorized personnel.
4. **Prepare execution:** check permissions, change windows, dual control, error handling, and recoverability prior to destruction time.
5. **Collect evidence during execution:** store audit events, operation IDs, executor identity, timestamps, and system responses. Record tool or workflow versions when reproducibility is needed.
6. **Post-destruction verification:** reconcile key state, check reuse operations, review copies, and note limitations of each check.
7. **Handle exceptions:** open remediation actions for unprocessed copies, offline devices, or verification failures; close only when completion criteria are met or exceptions are formally accepted per policy.
8. **Seal the record:** store documents, logs, and certificates in an access-controlled audit store; protect integrity and apply retention periods.
9. **Update inventory:** record final lifecycle state, destruction timestamp, record reference, and accountable party.

```mermaid
flowchart TD
    A[Create destruction request] --> B[Identify key and copy scope]
    B --> C[Assess impact and retention requirements]
    C --> D[Approve and verify permissions]
    D --> E[Execute destruction operation]
    E --> F[Collect logs and responses]
    F --> G[Reconcile status and copies]
    G --> H{Completion criteria met?}
    H -- Not yet --> I[Record exceptions and remediate]
    I --> G
    H -- Met --> J[Seal the record]
    J --> K[Update key inventory]
```

Completion criteria must be defined before acting. For example, a workflow might require the key to be unusable, all active copies processed, and backups within retention to have an approved deletion schedule. If policy mandates immediate deletion of all copies, a future processing schedule does not satisfy that requirement.

## 6. Structure of a Destruction Evidence Record

A structured record enables consistent searching and reconciliation by audit systems. The example below illustrates metadata only; values are hypothetical and contain no key material:

```json
{
  "evidence_id": "DEST-2026-00421",
  "request_id": "CHG-2026-0187",
  "key_reference": {
    "key_id": "kms://payments/data-key-prod",
    "version": "v7",
    "key_type": "DEK",
    "purpose": "payment-record-encryption"
  },
  "scope": {
    "primary_store": "payments-kms",
    "replicas_reviewed": true,
    "backups": "retention-expiry-confirmed",
    "exported_copies": "none-known"
  },
  "authorization": {
    "requested_by": "user-id-104",
    "approved_by": "owner-id-021",
    "approval_reference": "APR-2026-0098"
  },
  "execution": {
    "performed_by": "service-principal-key-ops",
    "operation": "destroy-key-version",
    "operation_id": "op-8f31c2",
    "started_at": "2026-11-28T02:10:00Z",
    "completed_at": "2026-11-28T02:10:04Z",
    "result": "confirmed-by-provider"
  },
  "verification": {
    "post_operation_state": "destroyed",
    "reuse_check": "rejected",
    "audit_event_reference": "audit-71d90a",
    "verified_by": "auditor-id-008",
    "verified_at": "2026-11-28T02:18:00Z"
  },
  "exceptions": [],
  "evidence_manifest": "vault://audit/DEST-2026-00421/manifest.json"
}
```

Fields such as `replicas_reviewed`, `backups`, or `exported_copies` must reflect actual inventory results. Never enter `none-known` simply out of ignorance; clearly state the reviewed scope and knowledge limits. `result: confirmed-by-provider` must also be interpreted per service commitments and semantics, not automatically equated with the customer verifying every physical copy.

Depending on the environment, records may add media type, serial number, HSM partition, certificate ID, record retention period, data classification, and references to immutable logs. Avoid placing secrets, key bytes, passwords, recovery material, or unnecessary sensitive content into manifests.

## 7. Protecting Integrity and Chain of Custody of Evidence

Key destruction evidence is valuable when assessors trust the records were not silently altered after the event. Common measures include:

- Sending audit logs to a centralized store whose write permissions are separated from KMS/HSM admin privileges.
- Using append-only storage or WORM mechanisms when retention demands and the platform supports it.
- Recording hashes of each evidence file in a manifest to detect unexpected modifications.
- Signing the manifest or record with an audit signing key independent of the key being destroyed.
- Synchronizing clocks across systems, storing timestamps with clear timezones, and retaining original event references.
- Logging who accessed, exported, relabeled, or moved evidence records.
- Restricting record deletion rights, enforcing separation of duties, and auditing permissions periodically.

Never use the key being destroyed as the sole key signing its destruction confirmation, as destroying that key can make future record verification difficult. Signatures or timestamps should rely on an independent audit mechanism with its own key management workflow and verification lifetime.

Hashing only detects content modification when the reference value is protected. If someone with privileges can modify both the file and the hash in the same store, hashing alone does not provide tamper-resistant proof. Similarly, a digital signature proves document origin and integrity relative to the signing key, but does not by itself prove the declared content is truthful; cross-check against source logs and independent verification.

Chain of custody is especially critical for physical devices. Every handover must record the handing-over party, receiving party, timestamp, location, seal condition, and asset tag. If gaps appear in the chain of custody, record them and assess impact rather than assuming the device remained controlled.

## 8. States That Must Not Be Confused with "Destroyed"

Systems may expose various intermediate states. Exact names and semantics vary by vendor, so check product documentation and actual configuration.

| State or event | What can be concluded? | What additional evidence is needed? |
|---|---|---|
| Request created | Destruction workflow has been initiated | Approvals and execution results |
| Approved | Authorized personnel permitted the operation | Execution logs and verification |
| `DISABLED` or `DEACTIVATED` | Key is blocked from use per platform semantics | Material destruction status and copy handling |
| `SCHEDULED_FOR_DELETION` | Deletion is scheduled or in a waiting period | Completion timestamp, recoverability, and final destroy event |
| API returned success | System accepted or completed the call per API contract | Post-operation state, copy scope, and audit events |
| `DESTROYED` or `ZEROIZED` | System reports the target object or scope has been destroyed | Semantic confirmation, scope, copies, and appropriate independent evidence |

A record may sit in a "disabled, pending deletion" state for a period of time. In that case, clearly state the current status, waiting deadline, and monitor. Never relabel a record as "destroyed" merely to indicate the key is no longer used in applications.

## 9. Exceptions and Difficult Scenarios

### 9.1. Backups Not Yet Past Retention Period

Some backups cannot selectively delete one key immediately without breaking backup chains or violating retention policies. Records must specify which backups persist, who manages them, when they expire, which key protects the backups, and usage-prevention measures. If crypto-erasure is the goal, assess all DEK/KEK copies and all key-recoverable copies. A backup expiration schedule alone does not prove a key has been destroyed.

### 9.2. Offline or Unreachable Devices

Standby HSM devices or offline media may not have received the destruction command. Record device identifiers, locations, connectivity status, custodians, and handling plans. A key should be considered destroyed across the entire scope only after suitable evidence exists for that device or another mechanism is proven to have eliminated key material usability.

### 9.3. Exposed Key Requiring Emergency Destruction

When a key is exposed, prioritize preventing unauthorized use: revoke permissions, disable, or rotate the key per incident response procedures. Collect logs and preserve evidence before they rotate out or expire. Emergency usage containment and material destruction may be two distinct steps; records must log timestamps for each step so investigations can reconstruct the timeline.

### 9.4. Provider Returns Only Generic Confirmation

If a provider does not supply detailed logs or physical certificates, record the exact evidence the customer received, the supporting service documentation, and observability limits. Independent control reports, contractual terms, or provider attestations may need to be supplemented per organizational workflows. Never expand conclusions beyond available evidence.

## 10. Common Mistakes When Compiling Records

| Mistake | Risk | Improvement |
|---|---|---|
| Saving only state screenshots | Difficult to determine source, timestamp, identity, and integrity | Save raw audit events, operation IDs, and system references |
| Omitting key version | May destroy the wrong version or miss a version | Record key ID and version in all related evidence |
| Recording `DISABLED` as `DESTROYED` | Produces false conclusions about key material state | Use accurate states matching platform semantics |
| Not inventorying backups and replicas | Key may be recovered or persist elsewhere | Attach scope checklists and evidence for each location |
| Omitting executor identity | Unable to trace accountability and authorization | Record principal, role, auth source, and session ID if applicable |
| Using mutable logs without controls | Evidence may be altered after the event | Centralize storage, append-only, access control, and sign manifests |
| Recording secrets in records | Audit records become a key leak vector | Store only necessary metadata; review and filter sensitive data |
| Closing records with open exceptions | Readers mistakenly believe all copies were handled | Record open status, exception owner, and closure conditions |
| Using the destroyed key as sole record signer | May be unable to verify the record long-term | Use an independent audit key and retain verification artifacts |

## 11. Record Closure Checklist

Before marking a key destruction request complete, the responsible party should confirm the following points:

- [ ] Key identifier, version, key type, and system are accurately recorded.
- [ ] Destruction reason, owner, requester, and approvals have auditable references.
- [ ] Dependencies across data, signatures, backups, replicas, snapshots, and related keys have been evaluated.
- [ ] Technical operations have source logs, transaction IDs, executor identities, and timestamps.
- [ ] Post-destruction state is verified per platform documentation and semantics.
- [ ] Copies and media within scope have been handled or recorded as controlled exceptions.
- [ ] No secrets or raw key material appear in the record.
- [ ] Documents and logs are stored in an access-controlled, integrity-protected location.
- [ ] Key inventory is updated and links to the evidence record.
- [ ] Authorized personnel confirm closure criteria are met.

If any item is unmet, keep the record in an in-progress or exception state per workflow. Never use a generic confirmation to mask unverified portions.

## 12. System Design Principles

To produce reliable evidence, key management systems should emit structured logs from the outset. Each lifecycle operation needs a correlation ID, key identifier and version, executing principal, timestamp, result, and request reference. Orchestration systems should propagate the same correlation ID across KMS/HSM, applications, ticketing systems, and audit stores so assessors can link events.

Key administration privileges, destruction approval authority, and permission to alter or delete audit records should be separated. Logs should be shipped outside the administrative domain of the log-producing system, time-synchronized, and protected from tampering. Record retention policies must be long enough to meet audit and investigative needs while avoiding storing secrets or excessive sensitive metadata.

For each key type, organizations should predefine criteria considered "complete destruction," mandatory evidence, verifiers, and how to handle offline copies or backups. When providers, service versions, or device models change, re-examine API semantics and evidence templates because a state name can change meaning across products.

Quality destruction evidence allows an independent assessor to reconstruct the decision, operation, scope, and outcome. It must be honest about what was verified, clearly indicate observability limits, and keep all exceptions open until resolved per policy.
