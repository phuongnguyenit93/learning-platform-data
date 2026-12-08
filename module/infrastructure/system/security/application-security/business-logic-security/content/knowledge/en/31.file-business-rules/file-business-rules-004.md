# File replacement policy

## Lesson Objectives

A file replacement policy is the set of rules governing who may replace a file, when replacement is allowed, which checks the new version must pass, and how replacement affects approvals, history, download links, and business operations that relied on the prior version.

In business logic security, "replacing a file" often alters the evidence on which a decision was based. For instance, an approver approves an invoice, and the submitter later swaps the content at the same path. If the system retains only the filename and an `APPROVED` status, the approval decision can be mistakenly bound to content that was never reviewed.

After this lesson, you will be able to:

- Define file replacement permissions by object and business state.
- Separate content versions from filenames and the current-version pointer.
- Design a replacement workflow with quarantine, scanning, verification, and activation.
- Protect approvals, data invariants, atomicity, and idempotency.
- Test scenarios involving evidence swapping, concurrent replacement, and reusing inspection results from another file.

## 1. Distinguishing Operations Often Lumped Under "Replace File"

| Operation | Actual Action | Policy Question |
|---|---|---|
| Rename display name | Changes metadata, keeps content bytes intact | Is renaming allowed after record submission? |
| Upload candidate version | Stores new content without making it the official document | Who may upload, and how long do candidates live? |
| Activate new version | Switches the version the record actively uses | Is the record still editable, and which approvals must be invalidated? |
| Post-approval amendment | Creates an adjustment document or record linked to the approved version | Who may open an amendment workflow and re-approve? |
| Physical content deletion | Removes bytes from storage | Are there active references, retention periods, or legal holds? |

Upload permission does not grant activation permission. Record edit permission likewise does not allow deleting all historical versions. An upload endpoint succeeding does not mean that version has become authoritative evidence.

Display names like `hoa-don.pdf` are not trustworthy content identifiers. Two files sharing a name may be completely different, while two different names may contain identical bytes.

## 2. Running Scenario: Replacing an Invoice in a Reimbursement Record

Assume each reimbursement record has an invoice attachment position called an `attachment slot`. A slot can hold many historical versions, but at most one current version.

Records pass through these states:

```text
DRAFT -> SUBMITTED -> APPROVED -> PAID
                  -> CHANGES_REQUESTED -> SUBMITTED
DRAFT or CHANGES_REQUESTED -> CANCELLED
```

State transitions must be implemented via business services with dedicated permissions and preconditions. The diagram shows only the branches needed for this lesson.

The example's replacement policy:

| Record State | Replace Current Version? | Conditions |
|---|---|---|
| `DRAFT` | Yes | Record owner or authorized delegate still holds document-replacement rights |
| `CHANGES_REQUESTED` | Yes | Within permitted edit scope; resubmitting must create a new review cycle |
| `SUBMITTED` | No | Edits require a dedicated withdrawal or supplemental request workflow |
| `APPROVED` | No | Open an amendment or adjustment workflow linked to the approved record |
| `PAID` | No | Perform appropriate financial adjustment workflow, preserving evidence used for payment |
| `CANCELLED` | No | Record is no longer open for editing |

This is an illustrative policy, not a mandatory rule for every product. Another system might allow replacement during review, provided it transitions the record back to re-review and invalidates affected decisions within one consistent operation.

In this lesson, there is no "admin overrides every state" exception. Exception handling, if needed, must be a dedicated business operation with scope, justification, auditing, and corresponding approval workflow.

## 3. Invariants to Protect

Before writing APIs, express the conditions that must always hold:

1. **Correct scope:** record, slot, candidate version, and acting subject all reside within the permitted tenant scope.
2. **Correct object:** replacement permission is checked on the specific record and slot, not merely on the upload endpoint.
3. **Finalized content is never overwritten:** once upload completes and a version is identified, its bytes never change during its lifetime.
4. **Exact inspected content:** scan and format-check results apply to the exact version, storage object, and digest being activated.
5. **No lost updates:** activation succeeds only if the record and slot versions still match the conditions on which the request relied.
6. **No borrowed approvals:** approval decisions reference the exact content snapshot, never transferring validity automatically to a new version.
7. **Single business outcome on retry:** resending the same request never creates extra effective versions, duplicate success audits, or duplicate business notifications.
8. **Explainable history:** after replacement, it remains traceable who replaced, from which version to which version, why, and in what state.

A file with valid PDF formatting can still violate invariant 6 if swapped in after an approver reviewed the old version. Malware scanning addresses one class of content risks; it does not prove the replacement is valid under business rules.

## 4. Versioning Model: Create a New Version, Then Swap the Reference

### 4.1. Never Overwrite an Active Object

A dangerous implementation typically looks like:

```text
storageKey = "reports/" + reportId + "/invoice.pdf"
upload(newBytes, storageKey)
```

If the object at this path is overwritten, every reader accessing that path may receive new content while approval metadata, scan results, or cached data still describe the old content.

A better design creates a distinct object per upload, keeps it private, and updates the database pointer only after all conditions pass:

```text
Invoice slot of record R
    currentVersionId = V7

V7 -> dedicated object O7 -> SHA-256 H7
V8 -> dedicated object O8 -> SHA-256 H8 -> pending inspection

Activation succeeds:
    currentVersionId = V8
    slotRevision = slotRevision + 1

V7 remains a historical version; O7's bytes are not overwritten by O8.
```

Using a new object key per upload is usually easier to control than overwriting one key and relying on storage versioning settings. If storage supports generations or version IDs, store that identifier and use it when reading, scanning, or serving content.

Do not assume a storage ETag is always SHA-256 or a content checksum in the sense the application requires. Store an application digest computed on actual bytes alongside the storage version identifier per the storage contract in use.

### 4.2. Records Must Have Clear Responsibilities

| Component | Typical Data | Responsibility |
|---|---|---|
| `Report` | Tenant, owner, state, revision | Protects business lifecycle |
| `AttachmentSlot` | Parent record, document type, `currentVersionId`, revision | Identifies current version of the document position |
| `FileVersion` | ID, slot, object key, storage generation, digest, size, uploader | Identifies finalized content |
| `ReplacementRequest` | Candidate, expected revision, state, idempotency key, result | Tracks one replacement operation |
| `ScanAttestation` | Version, generation, digest, verdict, policy version, validity | Proves specific content was inspected by a trusted service |
| `ApprovalRecord` | Record snapshot, document versions, and decision | Binds approval to reviewed evidence |
| `AuditEvent` and outbox | Subject, old version, new version, outcome, events to publish | Traceability and post-transaction effect emission |

The storage model must prevent `currentVersionId` from pointing to a version belonging to another slot. Use composite foreign keys across tenant, slot, and version—or an equivalent model—combined with business checks.

Fields such as `tenantId`, `createdBy`, scan verdicts, current revisions, and approval states must be server-managed. Never bind them from upload forms or user-submitted JSON.

### 4.3. Separate Request State, Scan Result, and Current Version

A candidate workflow can use:

```text
UPLOADING -> QUARANTINED -> SCANNING -> READY -> COMMITTED
                        -> REJECTED
               SCANNING -> REJECTED
                  READY -> EXPIRED
```

Infrastructure errors during scanning can be stored separately for controlled retries. Never turn an errored or inconclusive scan into `READY`.

`COMMITTED` means the replacement request was successfully applied at one point in time. It does not mean that version stays current forever: a subsequent replacement may move the pointer elsewhere. To find the current version, read `AttachmentSlot.currentVersionId`.

Similarly, a version no longer being current does not prove it may be deleted; that version may still serve as evidence for an approval or payment.

## 5. Object- and State-Based Authorization Checks

The server must jointly verify:

- The subject has access to the record within the authenticated tenant.
- The slot belongs to the right record and an allowed replaceable document type.
- The subject is authorized to replace slot content via role, ownership, or valid delegation.
- Record state permits replacement at activation time.
- The candidate belongs to the right slot and data scope.

Never rely on a user knowing or submitting a `fileVersionId`. Unpredictable UUIDs are still not an authorization mechanism.

A candidate uploaded by an authorized user must not be diverted to another record merely by changing `reportId` in the activation request. The server must verify relationships among replacement request, candidate, slot, and parent record from trusted data.

Background jobs must uphold authorization policies. In this example, replacement permissions are re-checked at activation. If a delegate's permissions are revoked after upload, a worker must not use broad service-account privileges to finish the replacement on their behalf.

If business rules require separation between submitter and approver, replacing a file must not automatically make the subject an approver. Permission to replace content and permission to approve content are two distinct decisions.

## 6. Upload, Quarantine, and Binding Inspection Results

A replacement flow may comprise:

1. Create `ReplacementRequest` with target record, slot, and expected revision; check permissions early.
2. Issue upload permissions scoped strictly to the new private candidate object, with policy-defined size and expiration.
3. Upon upload completion, server verifies size, format, and digest on actual content.
4. Finalize the object or pin the exact generation; any live upload grants must be unable to alter the content to be activated.
5. Place content in quarantine, run required inspections, and save results bound to the finalized version.
6. Transition candidate to `READY` when mandatory checks pass.
7. Activate in a transaction after re-checking permissions, state, and revision.

Content checks may include size limits, file type, format signatures, safe parsing, anti-malware, and document business rules. Never trust browser-declared extensions or `Content-Type` alone.

Scan results should bind at minimum to:

```text
fileVersionId
storageGeneration
contentDigest
scanPolicyRevision
verdict
scannedAt / validUntil per policy
```

The scanning service must read the exact object referenced by the version record. These fields are produced by a trusted service and stored in a protected scope; user-supplied JSON containing `verdict=CLEAN` is not scan evidence.

At activation, never accept a bare `scanPassed=true` flag. If bytes changed after scanning, the digest or generation will no longer match, and the old scan result does not apply to the new content. This is a time-of-check to time-of-use (TOCTOU) gap.

Matching hashes do not prove a document is permitted for use or malware-free. Hashes bind to the exact inspected content; permissions, state, and inspection verdicts remain distinct responsibilities.

If a sanitization step produces new bytes, treat that output as a separately identified content item, record its lineage to the source, and inspect the output per policy before activation. Never attach the source digest to a transformed object.

## 7. Transactional Activation and Concurrency Control

### 7.1. Storage Persistence and Pointer Updates Have Different Boundaries

Storage objects and databases generally do not participate in the same transaction. A practical strategy is finalizing the immutable candidate first, then using a database transaction to swap the pointer.

- Upload fails: current pointer stays unchanged.
- Scan fails: current pointer stays unchanged.
- Candidate passes checks, but transaction fails: current version remains intact; candidate can be retried or cleaned up per policy.
- Transaction succeeds, but response is lost: retry reads back saved result via idempotency.

Never delete the old version before activating the new one. Likewise, never swap the pointer first and hope a background scan succeeds later.

### 7.2. Expected Revision Detects Stale Intent

Suppose A and B both open a record at `slotRevision=7`. Both upload different candidates. A activates successfully, bumping revision to 8. B's request still carries expected revision 7 and must receive a conflict rather than silently overwriting the version A just chose.

The client-sent revision is a comparison predicate, not a trustworthy value for setting the new revision. The server reads the true state and increments the revision after a successful operation.

If replacing a file affects the whole record snapshot, check `reportRevision` as well. This detects whether the record was edited or changed state even if the document slot had not changed.

A conditional pointer update can look like:

```sql
UPDATE attachment_slot
SET current_version_id = :candidateVersionId,
    revision = revision + 1
WHERE tenant_id = :authenticatedTenantId
  AND id = :slotId
  AND report_id = :reportId
  AND revision = :expectedSlotRevision;
```

If affected rows do not equal 1, the transaction must not continue as a success. This SQL illustrates only the pointer swap; it does not replace authorization, state checks, scan verdicts, and updating the record revision.

### 7.3. File Replacement and Approval Must Share Concurrency Rules

Conditional slot pointer updates alone cannot stop concurrent approvals if the approval path does not synchronize on the same aggregate.

One convention is always locking the parent record first, then locking the slot and replacement request in a consistent order. File replacement, submission, change requests, and approval all adhere to that convention. Alternatively, the system uses consistent optimistic locking on the record revision and rolls back upon conflict.

Thus, if submission or approval wins first, file replacement sees a non-editable state and fails. If file replacement wins first, the subsequent operation works against the new snapshot or reports a conflict against the snapshot the actor viewed.

Proper locking in only one endpoint provides no system-wide guarantee if another write path modifies state or pointers directly.

## 8. Java Example: Guard for a New Activation

The Java 17 example below illustrates service-layer guards. Snapshots are loaded from trusted sources with non-null required fields and parsed types; they are not objects mapped directly from the request.

The guard is called inside a transaction with appropriate locking or optimistic locking conventions. It does not perform storage I/O, pointer updates, idempotency, auditing, or approval updates.

```java
import java.time.Instant;
import java.util.UUID;

public final class ReplacementPolicy {
    public enum ReportState {
        DRAFT, SUBMITTED, CHANGES_REQUESTED, APPROVED, PAID, CANCELLED
    }

    public enum CandidateState {
        UPLOADING, QUARANTINED, SCANNING, READY,
        REJECTED, EXPIRED, COMMITTED
    }

    public enum ScanVerdict {
        CLEAN, UNSAFE, ERROR
    }

    public record Actor(UUID tenantId, UUID userId) {}

    public record Report(
            UUID id, UUID tenantId, UUID ownerId,
            ReportState state, long revision) {}

    public record Slot(
            UUID id, UUID tenantId, UUID reportId, long revision) {}

    public record Candidate(
            UUID tenantId, UUID slotId, UUID fileVersionId,
            CandidateState state, Instant expiresAt) {}

    public record FileVersion(
            UUID id, UUID tenantId, UUID slotId,
            String storageGeneration, String sha256) {}

    public record ScanProof(
            UUID fileVersionId, String storageGeneration, String sha256,
            long policyRevision, ScanVerdict verdict, Instant validUntil) {}

    public record ExpectedRevisions(long report, long slot) {}

    public interface Authorization {
        boolean canReplace(Actor actor, Report report, Slot slot);
    }

    public static final class PolicyViolation extends RuntimeException {
        private final String code;

        public PolicyViolation(String code) {
            super(code);
            this.code = code;
        }

        public String code() {
            return code;
        }
    }

    public static void validateNewActivation(
            Actor actor,
            Report report,
            Slot slot,
            Candidate candidate,
            FileVersion file,
            ScanProof proof,
            ExpectedRevisions expected,
            Authorization authorization,
            long requiredScanPolicyRevision,
            Instant now) {

        boolean sameScope =
                actor.tenantId().equals(report.tenantId())
                && actor.tenantId().equals(slot.tenantId())
                && actor.tenantId().equals(candidate.tenantId())
                && actor.tenantId().equals(file.tenantId())
                && report.id().equals(slot.reportId())
                && slot.id().equals(candidate.slotId())
                && slot.id().equals(file.slotId())
                && file.id().equals(candidate.fileVersionId());
        require(sameScope, "RESOURCE_NOT_ACCESSIBLE");

        require(authorization.canReplace(actor, report, slot),
                "RESOURCE_NOT_ACCESSIBLE");

        require(report.revision() == expected.report()
                && slot.revision() == expected.slot(), "STALE_REVISION");

        require(report.state() == ReportState.DRAFT
                || report.state() == ReportState.CHANGES_REQUESTED,
                "REPLACEMENT_NOT_ALLOWED_IN_STATE");

        require(candidate.state() == CandidateState.READY,
                "CANDIDATE_NOT_READY");
        require(candidate.expiresAt().isAfter(now), "CANDIDATE_EXPIRED");
        require(proof != null, "SCAN_REQUIRED");

        boolean sameContent =
                file.id().equals(proof.fileVersionId())
                && file.storageGeneration().equals(proof.storageGeneration())
                && file.sha256().equals(proof.sha256());
        require(sameContent, "SCAN_CONTENT_MISMATCH");

        require(proof.verdict() == ScanVerdict.CLEAN, "SCAN_NOT_CLEAN");
        require(proof.policyRevision() == requiredScanPolicyRevision,
                "SCAN_POLICY_CHANGED");
        require(proof.validUntil().isAfter(now), "SCAN_EXPIRED");
    }

    private static void require(boolean condition, String code) {
        if (!condition) {
            throw new PolicyViolation(code);
        }
    }
}
```

Understand the choices in this example:

- `Authorization` is a service deciding permissions from trusted data and policy; it never accepts a permission boolean from the client.
- Scan proof must originate from a trusted service. Matching fields does not authenticate a self-forged proof from a user.
- The example requires an exact match on the current scan policy version and remaining validity. A product may opt for policy compatibility or rescan rules, but must state them clearly.
- `Instant now` must come from a trusted server clock, convenient for expiration testing.
- Passing the guard does not mean the operation succeeded. Swapping pointers and saving results require a transaction; race conditions are not solved by an `if` check alone.

## 9. Binding Approvals to Exact Content Versions

### 9.1. Approve a Snapshot, Not a Filename

An approval record should point to the reviewed snapshot, for example:

```text
reportId = R
submittedReportRevision = 42
attachments = [
    { slotId: S1, fileVersionId: V7, digest: H7 },
    { slotId: S2, fileVersionId: V3, digest: H3 }
]
approvedBy = reviewer
```

Snapshots can be represented by a separately stored manifest, a manifest digest, and version relationships. What matters is pinpointing the exact content used by the approval decision.

Document downloads from the approval decision screen must fetch the exact version in the snapshot, never look up the "current file" and assume it is still the approved content.

### 9.2. Records Requested for Changes Need a New Review Cycle

When transitioning to `CHANGES_REQUESTED`, the system must determine which prior decisions or approval steps are no longer active approvals. Old records can be kept as history, linked to the old snapshot.

After replacing documents and resubmitting, the system creates a new snapshot. Never copy approval statuses from the old snapshot to new documents merely because they share a slot or the filename `hoa-don.pdf`.

If a product allows edits during review, the edit transaction must atomically transition state and invalidate affected approvals. Publishing an event to "cancel approval later" can leave a window where new content falsely carries an approved status.

### 9.3. Paid Records Require an Adjustment Workflow

For `PAID` records, replacing the original invoice's bytes destroys explainability of the payment decision. One approach is creating an adjustment record or amendment document linked to the used version, with separate permissions and approval.

Never infer that any newly uploaded file constitutes a valid amendment. Subject, reason, and business impact of the adjustment still require control.

## 10. Idempotency and Failure Recovery

### 10.1. Distinguishing Retries From New Replacement Intent

Users may re-click due to network drops. Workers may receive the same message again. Those replays must yield the same business outcome if they represent an already-applied request.

An activation operation fingerprint may include:

```text
operationType
reportId
slotId
candidateFileVersionId
candidateDigest
expectedReportRevision
expectedSlotRevision
```

Content values in the fingerprint are retrieved from or verified against server-side metadata. Filename alone is insufficient to identify the operation.

Idempotency keys must be scoped—for instance, by tenant, operation type, and slot—with a unique constraint in the database. Same key with a different fingerprint must return conflict.

If the request is already `COMMITTED`, retries must not re-run new-activation guards and report conflict merely because the revision incremented. After verifying permission to read the result and matching the fingerprint, return the stored result, including the activated version and the revision at that commit. This check must also precede candidate-expiration checks intended for new activations.

If someone else subsequently replaced the file with a newer version, the retry result still describes the past operation. It must never move the pointer backward to the historically committed version.

### 10.2. Activation Transaction Outline

```text
activate(actor, replacementRequestId, idempotencyKey):
    derive tenant-scoped routing metadata from server-side request

    begin transaction
        lock report -> slot -> replacement request per shared convention
        verify tenant, object relationships, and result read permission
        verify idempotency key and fingerprint

        if operation already committed:
            return stored result without re-applying effects

        verify replace permission and record state for new execution
        verify expected revisions
        verify candidate READY, expiration, and content-bound proof
        verify document-type business rules

        swap currentVersionId via conditional update
        increment record and slot revisions
        save result and mark replacement request COMMITTED
        write audit and outbox within same transaction
    commit transaction
```

This is an outline; claiming idempotency execution rights requires appropriate locks or unique constraints so two executions cannot both win. Related write paths must share a deterministic lock order to reduce deadlocks and protect the same invariants.

If audits or job states reside in another system, do not assume they share the database transaction. Design corresponding coordination and recovery mechanisms.

### 10.3. Effects Outside the Database

Sending notifications, updating search indexes, or cleaning up candidates can run post-commit via an outbox. Consumers must deduplicate by event ID or revision and avoid letting stale events overwrite newer states.

For example, an event replacing V7 with V8 arriving after an event replacing V8 with V9 must not revert the current search index back to V8. Consumers can compare revisions or read authoritative state from the database, depending on design.

If the transaction fails after the candidate object already exists, that object becomes an unused candidate; it does not mean the old version should be deleted. Cleanup jobs may only delete after verifying no active references or live requests exist, along with a grace buffer and coordination preventing contention with activation.

## 11. Downloads, Share Links, and Caches After Replacement

Distinguish two read-path semantics:

| Read Path | Meaning |
|---|---|
| Current document of a slot | Check permissions, read current pointer, serve corresponding version |
| Document belonging to a historical snapshot | Check permissions against snapshot, serve exact referenced version |

Permission to view the current version does not necessarily permit viewing all history. History may hold sensitive information that was swapped out; access must follow record policy.

Signed URLs should point to a specific object or generation, with appropriate scope and lifetime. With immutable objects, old URLs do not automatically switch to new content. However, previously issued URLs may remain accessible until expiration per storage behavior; changing the database pointer does not automatically revoke those URLs.

If near-immediate revocation is required, consider serving via a per-download authorization layer or a revocation mechanism the infrastructure actually supports. Do not promise that guarantee solely by setting short URL lifetimes.

Caching by file version prevents serving stale content under a new identifier. For "current" endpoints, implement proper invalidation while still protecting authorization; public caching keyed by `slotId` is insufficient for private data.

If a version is later found unsafe, the system can block access or flag it per policy. Never silently substitute another current version for a version inside an approved snapshot, as that falsifies evidence of the prior decision.

## 12. Retaining and Deleting Old Versions

Replacement does not mean deletion. An old version may still be referenced by:

- Submission snapshots or approval decisions.
- Payment decisions and adjustment workflows.
- Audits, investigations, or organizational retention policies.
- Another workflow permitted to use that exact version.

If content is shared or storage uses deduplication, a slot stopping use of a file does not prove the physical object has no remaining references. Permissions on one record likewise do not grant rights to delete an object still used by another record.

Deletion workflows should separate deletion-request permissions, retention-condition checks, execution timing, and result auditing. Specific retention periods must follow applicable organizational policy; do not infer them merely because a version was superseded.

Rejected or expired candidates also require clear cleanup schedules. Avoid a collector job relying solely on object age and racing with transactions activating that object.

## 13. Error Responses and User Experience

A revision error may return a stable structure such as:

```json
{
  "code": "STALE_REVISION",
  "message": "The record has changed. Please reload before replacing the document.",
  "replacementRequestId": "request-123",
  "candidateStatus": "READY"
}
```

HTTP status codes and extra fields must follow the service contract. Only return candidate details or current revision when the subject is authorized to see them. For unauthorized objects, avoid detailed messages that distinguish documents belonging to another tenant.

The UI should clearly distinguish:

- "Uploaded" vs. "Document replaced successfully."
- "Inspecting" vs. "Current document ready for use."
- "Pending replacement" vs. "Version used for approval."

If replacement fails, users must still see the current version and why the candidate was not applied. Never display a success state merely because the upload request returned a success status code.

Never expose stack traces, internal object keys, or signed URLs in public error logs. User-supplied filenames must also be safely handled when displayed or exported into reports.

## 14. Abuse Case Testing Matrix

Tests must assert both returned decisions and final persisted state: current pointer, version, revisions, audit, approvals, and post-transaction side effects.

| Scenario | Expected Outcome |
|---|---|
| Record owner replaces invoice in `DRAFT`, candidate passes checks | Switches to new version once; old version retains bytes and history |
| User with upload-only permission calls activation API | Rejected; upload does not escalate to replace rights |
| Switch `slotId` or `fileVersionId` to another tenant | Cannot read or activate unauthorized content |
| Use candidate from another slot in the same tenant | Rejected due to invalid object relationship |
| Upload in `DRAFT`, record submitted before activation | Activation rejected; under-review content remains unchanged |
| Replace after record is `APPROVED` or `PAID` | Evidence already used remains unchanged; routed to adjustment workflow |
| Delegate loses permissions after upload | New activation rejected per re-authorization policy |
| File with same name but different digest | Does not reuse proof or approval based solely on filename |
| Proof with matching ID but wrong generation or digest | Activation rejected |
| Scan times out, errors, or is inconclusive | Candidate does not become current version |
| Upload token reused to overwrite content after scan | Cannot alter finalized object or activate different content with old proof |
| Two requests with same revision activate concurrently | Only one succeeds; the other reports conflict |
| Claim submission and file replacement run concurrently | Result obeys valid ordering; no submitted claim binds wrong snapshot |
| Same idempotency key, same fingerprint, sent concurrently | One business effect and one consistent outcome |
| Same idempotency key but swapped candidate | Reports conflict; does not activate different candidate |
| Lost response after commit, retried after candidate expired | Returns committed result if still permitted to read; does not re-execute |
| Retry old operation after a subsequent replacement occurred | Does not pull pointer back to older version |
| Index-update event duplicated or out of order | No duplicate effects or regression of current content |
| Activation transaction rolls back | Pointer and revision unchanged; no false success audit |
| Candidate cleanup runs concurrently with activation | Does not delete object protected for or already activated |
| Download version from old approval decision after several replacements | Receives exact snapshot version if still permitted access |
| Use old download URL after file replacement | Does not mistakenly receive new version's bytes; expiration matches policy |

For concurrency tests, force actual transaction overlap using synchronization primitives in the test harness. Sending two requests sequentially does not prove lost-update invariants hold.

For proof testing, verify the relationship to the actual object read by the scanner. Mocking only a `clean=true` boolean misses content-swapping risks between scan and use.

## 15. Anti-Patterns to Avoid

| Implementation | Consequence | Alternative |
|---|---|---|
| Overwrite object at fixed path | Approvals and proofs may describe different content | Distinct object per version, controlled pointer swap |
| Check permissions only at upload | Users whose rights were revoked can still activate later | Re-check permissions when applying effect |
| Trust client-sent scan flags | Uninspected content gets activated | Proof from trusted service, bound to exact version and digest |
| Keep `APPROVED` when document changes | Approval validity wrongly transfers to new evidence | Immutable snapshot, re-review, or amendment workflow |
| Use filename as deduplication key | Retries or renames behave incorrectly | Scoped idempotency and fingerprints |
| Delete old version before commit | Mid-flight failure loses active document | Retain old version; clean up separately by references and retention |
| Lock only slot while approval ignores parent record | Race between document replacement and approval | Shared concurrency convention across all write paths |
| Run idempotency lookup after all state guards | Previously successful retry wrongly rejected | Read committed result after checking permissions and fingerprint |
| Fetch approved document via "current" endpoint | Cannot reproduce evidence behind past decision | Fetch exact version from snapshot |

## 16. Designing Policy for a New Document Type

For every document type, clarify these decisions before implementation:

1. Who may upload candidates, who may activate, and who may view history?
2. Which states permit replacement, and which operations require a dedicated adjustment workflow?
3. How are version identifiers, immutable objects, digests, and proofs linked?
4. Which snapshots or decisions are invalidated when the document changes?
5. Which shared concurrency control protects submit, replace, approve, and payment paths?
6. How are retries, storage-vs-DB failures, and duplicate events recovered?
7. Under what conditions are old versions retained, served, and deleted?

A verifiable file replacement policy must clearly show which content is currently effective, which content an approver reviewed, who altered that relationship, and what prevents a stale request from applying to new state. Immutable versioning, object-level authorization, and consistent transactions turn these requirements into enforceable constraints.
