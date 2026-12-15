# Document evidence deletion

Document evidence deletion is the process of ending the retention and use of data collected for identity verification. In account recovery, this data can include document images, facial photos, videos, OCR contents, vendor reports, and copies generated during operations. Deleting a database row or making an image disappear from the UI is not enough to conclude all evidence has been deleted.

A sound design must clearly answer: what data exists, why it is still retained, when deletion is due, which systems must execute it, and what evidence confirms completion. At the same time, deleting data must not wrongly alter recovery decisions, reopen old requests, or erase account-takeover controls.

The states, data structures, and pseudocode in this article are illustrative designs for a recovery system; they are not a mandatory vendor schema or a universal retention schedule.

## 1. Separate raw evidence from decision trails

Suppose a user loses an MFA device and submits a document to support recovery. The system may need raw images during verification, but afterward only needs a minimal record to explain the decision: which request was processed, which checks ran, which policy applied, and what the outcome was.

Two groups of data have distinct purposes and lifecycles:

| Data group | Examples | Lifecycle approach |
| --- | --- | --- |
| Raw evidence | Front/back document photos, selfies, videos | Retain only while a defined purpose exists; schedule deletion per policy |
| Sensitive derived data | OCR output, cropped face images, biometric templates if any | Never retain longer than raw evidence by default; govern per purpose |
| Minimal verification outcome | Executed check groups, outcomes, timestamps, configuration IDs | Retain what is needed to support decisions and accountability |
| Recovery audit trail | Which factor was replaced, which grant was consumed, which sessions were revoked | Dedicated security lifecycle; contains no document copies |
| Deletion trail | Processed scope, per-store status, confirmation timestamps | Minimize data, protect integrity, and set dedicated retention |

A minimal decision record can still constitute personal data when linkable to an account. "No images left" does not mean "no personal data left." Both access control and retention limits for metadata must be governed.

An image hash or document-number hash also does not automatically anonymize data. Hashes can allow cross-system linkage; document numbers with narrow domains also risk brute-force recovery. Do not keep them simply as replacements for deleted images without a clear purpose.

## 2. Inventory every place evidence can appear

Deletion scope must be designed from the data flow rather than solely from the primary business table.

| Location | Data that may exist | Easy-to-miss items |
| --- | --- | --- |
| File-intake application | Temp files, captured photos, in-memory processing buffers | Temp directories, crash dumps, aborted jobs |
| Object storage | Original images, compressed images, thumbnails | Old object versions, cross-region replicas, incomplete multipart uploads |
| Databases and indexes | OCR text, file paths, extracted fields | Read replicas, history tables, search indexes, CDC streams |
| Queues and background processing | Webhook payloads, OCR tasks, error messages | Retry queues, dead-letter queues, replayed events |
| Verification vendor | Verification sessions, reports, images, and derived data | Environments, tenants, sub-processors, dashboard exports |
| Support tooling | Attachments, screenshots, exported data | Downloads on agent machines, duplicated tickets |
| Observability systems | Logs, traces, app errors, session replay analytics | Request bodies, tokenized URLs, images captured in session replay |
| Backups and recovery | Snapshots, database backups, archive storage | Old backups causing deleted data to reappear |

The inventory needs an owner for each store, a data-identification mechanism, deletion permissions, and a completion confirmation method. Any location without an identified owner is an uncontrolled gap in scope, not a reason to omit it from completion reports.

Better yet, restrict copying from the start. For example, agent UIs can view images via scoped access rather than attaching images into every ticket. Experience analytics tools should never receive document contents.

OWASP recommends avoiding writing tokens, session identifiers, and sensitive personal data directly into logs. This supports minimizing data upfront rather than relying on a later log-cleanup job to fix over-logging. [OWASP Logging Cheat Sheet — Data to exclude](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude).

## 3. Define retention and deletion policies by purpose

No single image retention duration fits every recovery flow. Policy must be defined by data type, purpose, risk, legal context, and user commitments. Engineering implements the established policy while clarifying technical constraints of each storage system.

### 3.1. Tie deletion deadlines to meaningful events

Milestones usable for calculating deadlines include:

- Capture session abandoned or expired.
- Recovery request cancelled.
- Verification decision or manual review completed.
- Data fulfilled its processing purpose and any permitted supplementary retention ended.
- A valid erasure request was processed under the appropriate workflow.

Each data class can have its own rule. Temp files from image processing do not need to survive until every account dispute concludes. A minimal decision trail also does not need the same expiration as raw video.

Store `retentionPolicyVersion`, the milestone timestamp, and `deleteDueAt`. When policy changes, define rules for existing data rather than changing config and assuming old deletion schedules updated automatically.

### 3.2. Never extend retention via unrelated activity

A new login, a webhook retry, or an agent opening a case should not automatically reset the image retention clock. If an extension is justified, it must be represented as an explicit decision with scope, accountable owner, and review date.

Rejected or abandoned requests also need deletion deadlines. Keeping data forever because "recovery did not succeed" builds a trove of documents belonging to people who stopped using the flow.

### 3.3. Retention holds must be strictly bounded

Certain contexts may require retaining data for disputes or investigations. Such exceptions must be governed by proper authority and policy, not a `keepForever` flag any agent can toggle.

A hold record should include a standardized reason, data scope, approver, start time, review deadline, and release condition. Keep only the necessary data; a case under review does not necessarily require preserving every generated copy.

If a deletion job has passed the point of no return, a later retention hold cannot recreate that data. The system must accurately reflect this timing boundary instead of promising that setting a hold flag always rescues evidence currently being purged.

## 4. Distinguish operations commonly lumped together as "delete"

| Operation | Effect | Limitations |
| --- | --- | --- |
| Revoke view access | Blocks access via app or session permissions | Bytes may still remain in storage and copies |
| Soft delete / mark deleted | Hides data from normal queries | Other privileged users or recovery processes may still access it |
| Delete object or version | Requests store to remove specified object | Must account for old versions, replicas, caches, and retention locks |
| Redaction | Removes or replaces sensitive fields per specific mechanism | Scope and completion time depend on the executing system |
| Key destruction (crypto-shredding) | Can support deletion of encrypted data in an appropriate architecture | Ineffective for plaintext or surviving usable key copies |
| Backup expiration | Removes data from backup generations per policy | Does not mean copies vanish immediately when primary data is deleted |

Expiring a pre-signed URL only limits access via that URL; it does not delete content a recipient already downloaded. Deleting a row storing a URL also does not prove the underlying object was removed.

A concrete example: in an S3 bucket with versioning enabled, deleting without specifying a version ID typically creates a delete marker. Normal access may return `404` while prior versions still exist. Removing versions requires the corresponding mechanism and permissions. [AWS documentation on deleting S3 object versions](https://docs.aws.amazon.com/AmazonS3/latest/userguide/DeletingObjectVersions.html).

Therefore, "images no longer visible" and "all in-scope copies processed" must be tracked separately.

## 5. Decouple evidence lifecycle from recovery lifecycle

An account may finish recovery while vendor-side deletion is still in progress. Conversely, images from a cancelled request may already be deleted while the cancelled-request record must remain to block late-arriving results.

Do not use a single `status` field for both processes. They can be separated:

```text
RecoveryRequest
  requestId
  attemptVersion
  recoveryState
  decisionVersion
  closedAt

EvidenceBundle
  evidenceBundleId
  recoveryRequestId
  evidenceGeneration
  collectionState
  retentionPolicyVersion
  deleteDueAt
  accessRevokedAt
  operationalDeletionState
  vendorDeletionState
  backupDispositionState
```

`evidenceGeneration` distinguishes capture batches. If a user must resubmit images, the new generation needs its own identifier and lifecycle. Deletion jobs for an old generation must never accidentally delete new images due to reusing paths or bundle IDs.

Illustrative state diagram for active data:

```mermaid
stateDiagram-v2
    [*] --> COLLECTING
    COLLECTING --> SEALED: Capture completed or cancelled
    SEALED --> HELD: Valid retention hold applied
    HELD --> SEALED: Hold released
    SEALED --> DELETE_DUE: Due and eligible
    DELETE_DUE --> PURGING: Lock scope, revoke access
    PURGING --> PARTIAL: Unfinished targets remain
    PARTIAL --> PURGING: Retry or reconcile
    PURGING --> ACTIVE_DATA_DELETED: All active targets confirmed
```

`ACTIVE_DATA_DELETED` in the diagram does not claim backups have expired. The system must surface backup disposition and any active exceptions separately.

Evidence deletion does not turn a rejected request into an accepted one, does not remove MFA, and does not create new recovery grants. Once a valid decision exists, the system relies on the policy-protected decision record; never treat missing images as grounds to auto-approve or force re-submission in every case.

## 6. Build a tightly scoped deletion plan

A deletion job should take an internal identifier and resolve server-managed targets. Never let the frontend send an arbitrary URL or bucket name for the backend to delete.

Example structure:

```text
DeletionPlan
  planId
  evidenceBundleId
  evidenceGeneration
  policyVersion
  requestedAt
  dueAt
  scopeVersion
  state
  targets[]
    targetId
    targetType
    resourceReference
    resourceVersion
    state
    operationId
    lastAttemptAt
    confirmedAt
    reasonCode
```

`resourceReference` might be a vendor session ID or an object storage key. This is access-restricted internal data, not document content and not a token authorizing account recovery.

Target states should distinguish `REQUESTED`, `IN_PROGRESS`, `CONFIRMED`, `RETRY_PENDING`, `BLOCKED`, and `NOT_APPLICABLE` with defined semantics. Use `NOT_APPLICABLE` only when grounded evidence confirms that location never held in-scope data, not to make reports turn green quickly.

When encountering `not found`, check the store or vendor contract: does the object truly not exist, was it deleted, wrong environment, missing permissions, or merely hidden? Never interpret every `404` as confirmed complete deletion.

### 6.1. Never delete references needed to finish the job

A common mistake is deleting the vendor-link row first, then realizing the session ID needed to request vendor-side image deletion is gone. The deletion plan must retain minimal orchestration references until targets are processed or handed off to a reliable continuation mechanism.

After completion, orchestration references must also be minimized or deleted on their own lifecycle. Do not turn a deletion plan into a permanent document catalog.

### 6.2. Control scope when retention holds exist

Creating plans, applying holds, or releasing holds must coordinate through an authoritative state source. Before each irreversible action, workers re-verify processing eligibility and scope version per system protocol.

A single database transaction cannot make deletions atomic across independent services. Thus, the system must define the irreversible deletion boundary, handle races with concurrent hold requests, and record what was actually removed. When partial deletion occurs, state must reflect that reality.

## 7. Prevent data from reappearing after deletion starts

Deleting known objects is insufficient if an OCR task is still running and about to write new results. Likewise, stale webhooks or events in dead-letter queues can recreate records containing sensitive data.

Before starting a purge, close or seal the corresponding capture generation and revoke routine access rights. Write paths must check generation state, including uploads, background processing, vendor result ingestion, and message replays.

An illustrative pattern:

```text
scheduleDeletion(bundleId, generation):
    transaction:
        bundle = lock bundleId and generation
        require policy permits deletion
        require no applicable hold blocks this operation
        seal this evidence generation
        revoke application access to its evidence
        create deletion plan with a stable target scope
        write deletion task to transactional outbox

consumeLateEvidence(event):
    binding = find exact bundle and generation from server mapping
    if generation no longer accepts writes:
        do not reactivate the evidence or recovery request
        register any newly materialized resource for cleanup
        keep only the minimal event outcome required by policy
        stop
    continue through the normal authorized ingestion path
```

The pseudocode illustrates processing boundaries; do not assume all external resources stop writing the moment the transaction commits.

If pre-signed upload URLs were issued and cannot be revoked immediately under the current mechanism, account for late uploads: use non-reused paths, recognize generations, and run a cleanup job for late or orphaned files. With vendors, use session cancellation or locking features when available, and reconcile resources created after planning time.

Write-blocking markers can be stored as minimal tombstones in the internal system. This tombstone is an evidence lifecycle signal; it differs from an object-store delete marker. Tombstone retention must cover all replay paths, event sources, and restore windows the system actually permits.

## 8. Execute deletion as a retryable workflow

A recovery request can span multiple stores, each completing at different times. Treat this as a durable job rather than a "fire and forget" sequence of calls.

Workers process each target per the defined plan, use stable operation keys when supported by the service, and record per-step outcomes. When a worker stops, the next run resumes remaining work. There is no need to download original images merely to verify a prior deletion command completed.

```text
processDeletionTarget(planId, targetId):
    acquire bounded processing lease
    check plan scope and permission to continue
    target = load exact target reference and version

    if target already has confirmed completion:
        return

    outcome = adapter.requestOrInspectDeletion(target)

    if outcome is completed for the expected scope:
        save CONFIRMED and minimal completion reference
    else if outcome is accepted or still processing:
        save IN_PROGRESS and schedule bounded follow-up
    else if outcome is retryable:
        save RETRY_PENDING with retry policy
    else:
        save BLOCKED with a reason code and responsible owner
```

Never hold a database transaction open while waiting on a vendor. Use leases, version checks, or equivalents so two workers cannot apply conflicting results. If a lease expires while an external command succeeded, the new worker must reconcile or retry under defined idempotent semantics.

Retries require backoff, resource limits, and overdue alerts. Moving a failed job to a dead-letter queue does not make the data vanish; dead-letter queues need an owner and a continuation path.

One `BLOCKED` target must not cause the entire plan to report fully deleted. Reports can show primary data purged, vendor pending, or store locked by retention hold, with explicit scope for each outcome.

## 9. Confirm vendor-side deletion

Integration contracts must specify which call only accepts a request, which status represents completion, and what completion scope covers. Scope may differ across images, reports, metadata, logs, sub-processors, and backups.

A concrete example: Stripe Identity provides an operation to redact a `VerificationSession`. Documentation describes asynchronous processing with `redaction.status` moving from `processing` to `redacted` alongside a completion event. The API object may remain while personal data fields are replaced with redacted values. Thus, seeing an object ID still present does not necessarily mean sensitive contents remain intact. [Stripe documentation on redacting a VerificationSession](https://docs.stripe.com/api/identity/verification_sessions/redact).

This example does not prove that calling redact at a vendor also deletes image copies your app downloaded, webhook payloads saved in your inbox, or files exported by staff. Every copy must be in the deletion plan of the party managing it.

Confirmation workflows need to:

- Bind the session ID to the exact tenant, environment, bundle, and evidence generation.
- Record minimal operation IDs or confirmations needed for reconciliation.
- Authenticate completion webhooks per vendor mechanism before applying them.
- Provide polling or reconciliation when webhooks do not arrive.
- Distinguish access-permission errors from confirmed data deletion.
- Assign explicit operational ownership when a vendor fails to complete on time.

Do not store full responses containing sensitive data as "proof of deletion." Receipts should contain only fields needed to identify scope and outcome; those fields also require appropriate access control and retention limits.

## 10. Handle caches, replicas, and backups

### 10.1. Live serving data

When deletion begins, the application must stop issuing new view grants for in-scope evidence. Already-issued access grants must be handled within the real capabilities of the mechanism in use; never assume deleting a record instantly invalidates all issued URLs.

If caches or read replicas exist, understand invalidation mechanisms, propagation delays, and how to detect unexpected residual serving. Do not check just one endpoint if users or staff have read paths through other replicas or dashboards.

### 10.2. Backups need their own state

A design may avoid mutating immutable backups immediately and instead let backups expire per established policy. In that case, record clearly that data was removed from active systems while specifying which backup generations still contain it, until when, and under what access restrictions.

Never report "all copies deleted" when unprocessed backups remain. Likewise, backups must not become a data store where staff can freely search and view documents.

Restore procedures must avoid bringing deleted data back into service. Restores can target an isolated environment, apply an authoritative deletion list, and purge corresponding copies before serving traffic. This deletion list must outlive all restorable backups and must not be lost simply because an older backup is loaded.

If replay streams from CDC, old events, or partner systems exist, they must respect deletion decisions too. Cleaning only the restored database while ignoring replayed queues can still resurrect data.

### 10.3. Limits of cryptographic key destruction

Key destruction can support deletion architectures when data exists solely in encrypted form and every path to recover the decryption key has been addressed. Evaluate wrapped keys, key copies, caches, key backups, and any plaintext copies ever exported.

Deleting a key pointer or scheduling key destruction does not automatically mean every copy is unrecoverable. Sharing one key across multiple users also means destroying a key for one bundle could affect out-of-scope data. This is an architectural decision that must be designed upfront, not patched on after documents have already been saved across many paths.

## 11. Keep a deletion trail without creating a new evidence store

A minimal deletion record might contain:

```text
DeletionReceipt
  deletionPlanId
  evidenceBundleReference
  evidenceGeneration
  policyVersion
  requestedAt
  accessRevokedAt
  operationalDeletionCompletedAt
  vendorConfirmationReference
  backupDispositionState
  backupLatestExpiryAt
  exceptionReasonCode
  receiptRetentionUntil
```

Fields are populated only when grounded. If the latest backup expiration is unknown, do not invent an estimated timestamp just to make reports look complete. If a system confirms deletion only for active data, the receipt must not describe it as confirmation for all copies.

Trails must be protected against unauthorized alteration and readable only by authorized roles. User-facing summaries can show less detail than internal records, while still accurately stating what completed and what remains pending.

Monitor overdue bundles, pending targets, permission errors, vendor confirmation latency, blocked late data, and restore events resurrecting data. Metrics should use opaque identifiers and appropriate granularity; never place document numbers in metric labels or alert messages.

A deletion receipt is operational evidence within the recorded system scope. It does not prove that external devices outside your control lost images previously downloaded. Minimizing exports and restricting access upfront reduces this exposure.

## 12. Protect deletion operations in account recovery flows

### 12.1. Delete within exact scope and authority

The backend must verify the requesting user or service is authorized to act on that bundle. Knowing an `evidenceBundleId` or vendor session ID is not deletion authority. Deletion workers should hold permissions only over required stores and resources; broad administrative actions require separate controls.

For requests from users currently locked out, establishing authority to request deletion must match data-protection goals. Never treat a deletion request as sufficient proof to recover the account. Nor should the system disclose whether an account or evidence exists to an unauthorized caller.

### 12.2. Never use deletion to bypass retry limits

An attacker may submit documents repeatedly, request deletion, and expect all failure counters to reset. Raw evidence lifecycles must stay separate from minimal, purpose-scoped anti-abuse counters and trails.

This does not permit keeping raw photos or sensitive identifiers indefinitely under the label of anti-fraud. The system must define minimal data, retention periods, and usage scope for those controls. When anti-abuse data reaches its own deletion deadline, enforce its corresponding lifecycle.

### 12.3. Never mix deletion state with login permissions

Deleted images must not make an unused recovery grant valid forever, extend tokens, or restore old sessions. If a user cancels a request before a decision is made, a late vendor result must not reactivate the request simply because deletion is unfinished.

If the processing purpose ends while part of deletion fails, the system continues orchestrating deletion and restricts access to that data. Deletion errors are also no reason to auto-grant login access, revoke all account privileges, or force the victim to submit unnecessary extra documents.

## 13. Full lifecycle example

A user loses the phone containing their MFA app. Recovery request `R17`, attempt `A2`, used bundle `E17` generation `G1`. The system completes decision steps and processes the new authentication factor per policy. Raw document data has a deletion deadline calculated from the appropriate workflow milestone.

When due, processing proceeds as follows:

1. The backend confirms scope `E17/G1`, the applicable policy, and that no retention hold blocks the operation.
2. The system seals write paths for this generation, revokes application view permissions, and creates a deletion plan for known resources.
3. Object storage processes in-scope objects and versions; OCR data and read replicas are handled per plan.
4. The vendor accepts the deletion request. The vendor target remains in progress even though the API call succeeded.
5. An old webhook arrives late. The system recognizes the generation is sealed, does not recreate images or reopen the recovery request; if a resource outside the old inventory appears, it registers it for cleanup.
6. The vendor confirms completion per the defined protocol. The system updates the vendor scope as processed and keeps a minimal receipt.
7. An old backup has not yet reached expiration. Reports show active data deleted, vendor confirmed, and backups pending per policy.
8. Once all in-scope backups are processed or expire under the established mechanism, state updates based on actual evidence. The receipt and replay-blocking tombstone follow their own lifecycles.

If the user must submit evidence for another request, the system creates a new bundle or generation with separate paths. Old jobs must never touch new data. Recovery decisions, consumed grants, and sessions are managed independently from image deletion so data minimization never opens a new account-takeover path.