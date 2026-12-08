# File lifecycle — Protecting the File Lifecycle With Business Rules

A file appearing in storage does not mean it is permitted for use as supporting evidence. A file passing a scan does not mean the currently logged-in user may download it. An accepted deletion request does not mean physical data has vanished. If an application collapses these concepts into a single `uploaded=true` flag, users can exploit gaps between upload, processing, attachment, approval, and deletion.

In the **File Business Rules** chapter, this lesson treats a file as a business object with identity, state, permissions, and history. The focus is business logic security: maintaining invariants, controlling state machines, enforcing object-level authorization, coordinating transactions, and handling repeated requests throughout the file lifecycle.

After this lesson, you will be able to:

- Design a file lifecycle with explicit state transition conditions.
- Bind processing results to exact immutable content, avoiding reliance on scan results from stale versions.
- Protect attach, download, replace, and delete operations according to business context.
- Handle retries, late-arriving events, and failures between the database and storage.
- Build test cases to detect step-skipping or unauthorized file resurrection.

## 1. A File Is a Business Object, Not Just a Path

Consider an expense claim approval system. Employees upload invoices, attach them to draft claims, and submit them for approval. An approved claim must preserve the exact supporting documents the approver reviewed.

This example has two independent objects:

```text
ExpenseClaim
  id
  tenant_id
  requester_id
  status               // DRAFT, SUBMITTED, APPROVED, REJECTED
  version

FileRecord
  id
  tenant_id
  uploaded_by
  purpose
  lifecycle_state
  metadata_version
  upload_session_id
  storage_key
  storage_version
  verified_size
  verified_digest
  current_scan_task_id
  delivery_blocked
  retention_until
  hold
```

Attachment relationships are managed separately:

```text
ClaimAttachment
  tenant_id
  claim_id
  file_id
  attached_by
  attached_at
```

In this model, `FileRecord` represents immutable content after upload completion. Replacing an invoice creates a new `file_id`. The application never overwrites the content of a `file_id` already used as evidence.

`storage_version` is the content version identifier the application actually uses. If storage does not provide object versioning, the application must achieve immutability by another mechanism, such as unique storage keys per content upload with overwrite prevention. Naming keys with UUIDs alone is insufficient if the same key can still be overwritten.

### Three Facts to Keep Separate

| Fact | What Does It Prove? | What Does It Not Prove? |
|---|---|---|
| Object exists in storage | Some bytes were stored | Content was inspected and is permitted for use |
| Content passed technical processing | Defined checks passed for the exact content version | User has read access or the document fits the claim |
| File is attached | A business relationship exists between file and claim | Claim is approved or the relationship may be altered |

Malware scan results do not prove an invoice has the right buyer, right amount, or was approved. Those are business conditions requiring dedicated checks.

## 2. Define Invariants Before Naming States

An invariant is a condition the system must uphold at business-meaningful points. For the expense claim example, the following invariants apply:

1. Never attach a file from another tenant to a claim.
2. Only ready, purpose-matched, and unblocked files may be used as supporting documents.
3. Processing results must bind to the exact content version currently referenced.
4. Only actors authorized on both the claim and the file may create or alter attachment relationships.
5. Submitted or approved claims cannot have their supporting documents altered via file-update paths.
6. An effective deletion request must not have the file resurrected by late upload or scanner events.
7. Files with protected references or active policy holds must not be physically deleted against policy.
8. Retries must not create duplicate relationships, deduct quota multiple times, or trigger duplicate business side effects.

Define when invariants apply. For instance, when submitting a claim, all required supporting documents must be eligible for use at commit time. If the system later discovers a dangerous file, it may need to block delivery and open an incident workflow. Never silently replace old content with a new file to make the claim appear as if no issue ever occurred.

A decision permitting file usage typically takes the form:

```text
CanUseFile(actor, tenant, file, claim) =
    actorIsActiveInTenant
    AND file.tenant_id == tenant
    AND claim.tenant_id == tenant
    AND canAccessFileInThisContext(actor, file, claim)
    AND canModifyClaim(actor, claim)
    AND claim.status == DRAFT
    AND file.lifecycle_state == READY
    AND NOT file.delivery_blocked
    AND file.purpose == EXPENSE_EVIDENCE
    AND acceptedProcessingResultMatchesExactContent(file)
```

Thus, `READY` is only one condition. It is not global access permission.

## 3. File Lifecycle State Machine

A reference state machine includes:

| State | Meaning | May Content Be Served? |
|---|---|---|
| `UPLOADING` | Upload session created; content not yet finalized | No |
| `PROCESSING` | Exact content finalized; inspecting and generating required derivatives | No |
| `READY` | Required processing steps passed for the exact content version | Only when permissions and business rules also permit |
| `REJECTED` | Content rejected by a mandatory check | No |
| `DELETE_PENDING` | Usage paths closed; cleanup in progress or awaiting completion | No |
| `DELETED` | Cleanup confirmed per storage contract; retain necessary metadata to prevent resurrection and support audit | No |

```mermaid
stateDiagram-v2
    [*] --> UPLOADING
    UPLOADING --> PROCESSING: Finalize valid content
    PROCESSING --> READY: All mandatory checks pass
    PROCESSING --> REJECTED: Rejection verdict
    UPLOADING --> DELETE_PENDING: Cancelled or expired per policy
    PROCESSING --> DELETE_PENDING: Permitted cancellation
    READY --> DELETE_PENDING: Valid deletion request
    REJECTED --> DELETE_PENDING: Eligible for cleanup
    DELETE_PENDING --> DELETED: Cleanup completion confirmed
    DELETED --> [*]
```

This is a model for the lesson, not a mandatory state set for every product. Production systems may add separate states for quarantine, preview generation, or long-term archival. Regardless of state count, every transition requires an authorized subject, source conditions, content grounding, and explicit side effects.

### Conditions for Key Transitions

| Transition | Who May Request? | Conditions to Enforce |
|---|---|---|
| Create `UPLOADING` | User authorized to upload for the intended purpose | Valid tenant, quota reserved, session bound to actor and limits |
| `UPLOADING → PROCESSING` | Upload completion service | Matching session, matching storage object, finalized content, valid actual size |
| `PROCESSING → READY` | Authoritative processing service | Matching current task, matching content, all mandatory results satisfied |
| `PROCESSING → REJECTED` | Authoritative processing service | Rejection result applies to exact content and current processing run |
| Active state → `DELETE_PENDING` | Authorized user or cleanup process | Eligible for deletion, violates no references or retention holds |
| `DELETE_PENDING → DELETED` | Cleanup worker | Confirmed handling of all related assets and late-upload risks per contract |

If the scanner suffers network errors or timeouts, the system lacks a passing verdict. The file remains blocked in `PROCESSING`, undergoes bounded retries, or enters error handling. Never convert an infrastructure error into a clean scan verdict.

Do not expose a generic `PATCH /files/{id}` API allowing clients to set `lifecycle_state`. Provide business commands such as create session, complete upload, request deletion, and attach, with dedicated policy per command.

## 4. Starting Upload: Binding Identity, Purpose, and Resources

The server creates the file record and upload session from an authenticated request. Users may supply a display name, purpose, or expected size, but the server must decide:

- Tenant and acting subject.
- Whether upload purpose falls within granted permissions.
- Server-generated storage key, size limits, and session expiration.
- Reserved quota and open-session limits for the user or tenant.
- Accepted file types under the feature contract.

Never accept `storage_key`, `tenant_id`, `uploaded_by`, or `status=READY` from the payload as authoritative data.

### Filenames Are Not Content Identifiers

Two files both named `invoice.pdf` can have different content and permissions. Display names must not be used as unique keys for evidence relationships or arbitrary storage paths.

Storage paths are likewise not proof of authorization. A key having a `tenant-a/` prefix does not replace verifying that the file record belongs to tenant A and the actor holds permissions on that record.

### Declared Limits Must Be Verified Against Reality

If a user declares 2 MB but actually uploads 200 MB, limits based solely on client-supplied metadata are meaningless. Enforce limits in the upload mechanism where feasible and verify actual size before finalizing content.

For direct-to-storage uploads, upload grants must be scoped to the exact object, operation, and conditions the storage mechanism actually enforces. If hard size limits cannot be enforced directly on the upload path, apply staging controls and appropriate resource budgets; post-upload checks do not prevent temporary storage costs already incurred.

Client-declared content type and extension are merely input hints. Required content checks must inspect actual bytes. This lesson focuses on lifecycle conditions for using check results; selecting specific inspection tools depends on file types and product requirements.

## 5. Completing Upload: Finalizing Exact Bytes Before Processing

A `completeUpload(fileId)` request must not be interpreted as a trustworthy assertion that the file is safe. It is only a request for the server to verify and advance if conditions hold.

Reference flow:

1. Authenticate caller and verify permission to complete the file's session in the correct tenant.
2. Read the authoritative upload session and file record; require source state `UPLOADING`.
3. Verify the storage object belongs to the exact session, finished uploading, and has valid actual size.
4. Pin the immutable content identifier: key, storage version, size, and digest verified by a trusted mechanism.
5. Inside a transaction, re-check state, session, and metadata version, then transition to `PROCESSING`.
6. Create the processing task and write an outbox event in the same transaction as the state transition.

A digest is a hash value used to identify or verify bytes. A browser-declared digest does not prove the bytes sitting in storage match the declaration. The server must compute or verify it via a trusted mechanism for that exact content version. Storage provider metadata values may only be used under a well-understood contract; do not assume every upload return token is a content digest.

### Never Scan One Version and Serve Another

A dangerous flaw:

```text
1. Upload content A to key K.
2. Scanner scans A and concludes pass.
3. Overwrite key K with content B.
4. Download uses the current version of K, which is B.
```

The defense is making finalized content immutable and using the exact same version identifier across scanner, preview, download, and business relationships. If new bytes arrive, that is new content requiring its own processing workflow.

### Database and Storage Do Not Form a Single Shared Transaction

Typically, storage operations and database updates do not participate in one atomic application transaction. Possible failure modes:

- Bytes were uploaded, but completion metadata failed to save.
- Metadata transitioned to `PROCESSING`, but the processing message was not sent.
- Scanner finished, but the callback failed.

An outbox solves the gap between metadata commit and job dispatch: save the job record in the same transaction, then have a relay publish to the queue. Consumers still require idempotency because delivery or receipt can repeat.

An outbox does not make storage operations atomic with the database. Remaining gaps require retries, intermediate states, and reconciliation jobs.

## 6. Processing Results Must Match Exact Content and Processing Run

A message containing only `fileId` and `clean=true` lacks context. Results should be verified against data such as:

```text
ProcessingResult
  tenant_id
  file_id
  storage_key
  storage_version
  verified_digest
  scan_task_id
  scan_policy_version
  verdict
```

The identity of the service submitting the result must be authenticated. The server must still match the result payload against the pending task and content. Even an authenticated callback belonging to an old task must not alter current state.

A conditional update can take the form:

```sql
UPDATE file_record
SET lifecycle_state = 'READY',
    metadata_version = metadata_version + 1
WHERE tenant_id = :tenant_id
  AND id = :file_id
  AND lifecycle_state = 'PROCESSING'
  AND current_scan_task_id = :scan_task_id
  AND storage_version = :storage_version
  AND verified_digest = :verified_digest
  AND metadata_version = :expected_metadata_version;
```

Values are passed as parameters. This statement illustrates the guard against stale results; it does not represent the entire policy. Before transitioning to `READY`, the service must also confirm the policy version is accepted and all required steps—such as content inspection or mandatory preview generation—are complete.

If the update affects 0 rows, do not drop conditions to force a write. Classify safely: result already processed, task superseded, metadata changed, or file is being deleted. Late-arriving results must never resurrect a file from `DELETE_PENDING` or `DELETED`.

### Previews and Derived Data Also Belong to the Lifecycle

Thumbnails, first-page images, extracted text, and converted copies can leak the same content as the original file. They must:

- Bind to the exact source version and required processor version.
- Enforce access permissions and delivery-blocking rules matching the source file.
- Never be published publicly merely because placing them in a static folder is convenient.
- Be included in the cleanup asset list upon deletion.

If the system produces a sanitized or transformed copy, that copy is an asset with its own identity. Explicitly define which copy is inspected, which is served, and which is attached to claims. Do not use results on the original to assume every converted copy meets requirements.

## 7. Attachment and Approval: File State Must Match Claim State

Suppose Lan has permission to edit expense claim CL-101. Lan submits the `file_id` of a READY file uploaded by someone else. Having permission on the claim does not automatically grant permission to use that file.

The attach command must verify at least:

1. The current user has permission to edit the claim.
2. The claim and file belong to the active tenant.
3. Policy permits the user to use the file in this claim's context.
4. The claim is in a state allowing modification of supporting-document links.
5. The file matches the purpose, is READY, is unblocked, and has processing results for the exact content.
6. Document count, total size limits, or related business rules remain satisfied.

Do not use `uploaded_by == actor` as the sole condition. Some systems allow sharing files within a team; others prohibit an uploader from viewing supporting documents once claim permissions change. Policy must reflect the actual sharing model.

### Re-checking Upon Claim Submission

A file that was READY when attached may become blocked before the user submits the claim. Therefore, `submitClaim` must re-verify the required document set and eligibility conditions at commit time.

Claim submission and reference changes must participate in the same synchronization protocol. If reading attachments first and locking later, verify the reference set has not changed before commit; if changed, re-read and re-evaluate. Locking only the claim while another path modifies links without acquiring the corresponding lock fails to protect the invariant.

### Replacing Supporting Documents After Approval

Do not allow mutating bytes beneath an approved `file_id`. In this lesson's model:

- While the claim is draft, replace by creating a new file, processing it completely, and updating the link per permissions.
- Once submitted or approved, require reopening, adding supplemental documents, or creating a new claim version per defined workflow.
- History must pinpoint exactly which content belonged to which approval.

A `status=APPROVED` column on the claim does not sufficiently protect approval results if the application still allows overwriting supporting documents the approver reviewed.

## 8. Java Example: Creating Attachment Links in a Transaction

The following is architectural illustration code, not a standalone program. Transaction, repository, and policy abstractions belong to the application; they do not describe a specific framework's API.

```java
AttachmentResult attachEvidence(AuthContext requestContext,
                                UUID claimId,
                                UUID fileId) {
    return tx.required(() -> {
        AuthContext auth = authority.lockAndLoadCurrent(requestContext);

        // Attach, detach, submit, and delete paths must follow
        // a consistent lock order. This example locks file before claim.
        FileRecord file = files.lockInTenant(auth.tenantId(), fileId)
            .orElseThrow(ResourceUnavailableException::new);
        ExpenseClaim claim = claims.lockInTenant(auth.tenantId(), claimId)
            .orElseThrow(ResourceUnavailableException::new);

        policy.requireAttachPermission(auth, claim, file);
        claimRules.requireDraft(claim);
        fileRules.requireReady(file);
        fileRules.requireDeliveryAllowed(file);
        fileRules.requirePurpose(file, FilePurpose.EXPENSE_EVIDENCE);
        processing.requireAcceptedResultForExactContent(file);

        Optional<ClaimAttachment> existing = attachments.find(
            auth.tenantId(), claim.id(), file.id());
        if (existing.isPresent()) {
            return AttachmentResult.existing(existing.get().id());
        }

        claimRules.requireAttachmentLimits(claim, file);
        ClaimAttachment created = attachments.insert(
            auth.tenantId(), claim.id(), file.id(), auth.actorId());
        claims.bumpVersion(claim.id(), auth.tenantId(), claim.version());

        audit.recordAttachment(auth, claim, file, created);
        outbox.appendAttachmentCreated(auth.tenantId(), created.id());
        return AttachmentResult.created(created.id());
    });
}
```

Contracts that must be implemented explicitly:

- `requestContext` originates from authenticated identity, never constructed from arbitrary payload fields.
- `lockAndLoadCurrent` verifies current permissions and participates in permission-change synchronization if the system must guarantee revocation at commit. Reading a stale token or cache is insufficient for this guarantee.
- `lockInTenant` scopes the query to the tenant immediately and acquires appropriate locks on authoritative data.
- Every path that alters delivery state, requests deletion, or adds references must follow a compatible locking protocol. A single write path bypassing locks can break all assumptions.
- `bumpVersion` must confirm updating exactly one record with the expected version; conflicts roll back the transaction.
- The database needs a unique constraint on `(tenant_id, claim_id, file_id)`. This prevents duplicate links, though it does not replace policy.
- Exceptions from validation, link insertion, success auditing, or outbox writes must lead to consistent transaction handling; never report success if the link has not committed.

The example returns the existing link when receiving the same request if current conditions still allow it. If the claim changed state or the user's permissions were revoked, subsequent calls may be rejected. Idempotency protects operation side effects; it does not grant access bypassing current policy to fetch prior results.

For operations spanning multiple files or claims, establish a deterministic lock order and clear retry strategy. Do not copy one function's lock order and assume every path avoids deadlocks.

## 9. File Deletion Is a Conditional Workflow

Separate three operations:

- **Detach:** remove a relationship between a file and a claim according to permissions and claim state.
- **Deletion request:** transition the file object to an unusable state if policy permits.
- **Physical deletion:** clean up original bytes, upload sessions, and derived assets under a retryable plan.

Detaching from one claim does not mean no other claim uses the file. Conversely, an uploader must not delete supporting documents from an approved claim merely because they uploaded them.

In this example, policy forbids starting deletion while protected business references exist, while a `hold` is active, or before the minimum retention timestamp `retention_until` is reached. This is a configured product policy; it is not an assertion of legal obligations applicable to every system.

### Deletion Request Flow

1. Authenticate the actor or cleanup process identity.
2. Lock the file record and verify current permissions.
3. Read references and retention conditions under a protocol preventing concurrent reference additions.
4. Transition to `DELETE_PENDING`, increment metadata version, and close file-usage permissions.
5. Write the deletion task to the outbox in the same transaction.
6. Cleanup worker deletes the exact assets belonging to the record, then conditionally updates upon completion.

Do not merely read `reference_count == 0` from a cache and delete. Another transaction could add a reference after that read. If using a reference counter, maintain it within the same transaction and synchronization protocol as every attach/detach path, along with reconciliation.

### Two Failure Modes Between DB and Storage

```text
Case A:
  DB committed DELETE_PENDING.
  Worker failed to delete bytes due to network error.
  => Disallow file usage; retry cleanup.

Case B:
  Storage deleted bytes.
  Worker failed before recording DELETED.
  => Re-run deletion idempotently, then finalize metadata.
```

Never revert to READY simply because the cleanup worker encountered an error. If a product supports undelete or restore, it must be an explicit transition with time bounds, authorization, and content verification; the example state machine does not support that transition.

### Guarding Against Uploads Completing After Deletion Requests

An issued upload grant may still be used even after the record transitioned to `DELETE_PENDING`. Therefore:

- Close or invalidate the upload session where the mechanism permits.
- Reject any upload completion request or callback attempting to reactivate a deleting record.
- Use session and content identifiers to distinguish late-arriving bytes from finalized content.
- Clean up late-arriving objects via storage events or reconciliation jobs.

In this lesson, `DELETED` means cleanup was confirmed under the chosen contract. If a mechanism can still complete a late write, do not infer that one successful delete call proves all bytes are permanently absent. Wait for or control active sessions according to the actual upload mechanism, and reconcile potential late arrivals.

Do not immediately purge all metadata and lose the record that an old callback was invalidated. Retain a tombstone—a minimal record marking the file's lifecycle ended—for a duration matching retry windows and audit policies.

### Cleanup Scope

The cleanup list may include originals, application-managed versions, incomplete multipart uploads, previews, thumbnails, extracted text, and distribution copies. Do not delete only one original key and assume all related assets vanished.

Infrastructure backups or retention mechanisms have separate lifecycles. Application state must accurately reflect the scope controlled by the deletion workflow; never claim all copies are erased when the system can only verify primary serving storage.

## 10. Downloads and Signed URLs Must Obey the Lifecycle

The download flow must not merely accept `fileId`, look up `storage_key`, and sign a URL. Before granting content or download capability, the server must verify:

```text
DownloadAllowed =
    authenticatedAndAuthorizedForThisFileContext
    AND correctTenant
    AND lifecycle_state == READY
    AND NOT delivery_blocked
    AND acceptableProcessingResultForExactContent
    AND businessVisibilityRulesSatisfied
```

Claim viewing permission may be a basis for viewing supporting documents, but must be stated explicitly in policy. Never grant access to someone who knows an ID or guesses a URL. This rule also applies to previews, text-extraction endpoints, and reports embedding file content.

### Signed URLs Are Issued Temporary Capabilities

A URL permitting direct download from storage typically operates according to its signed conditions, independent of the initial application permission check. Thus, transitioning a file to `DELETE_PENDING` or revoking user permissions does not necessarily invalidate already-issued URLs immediately.

Design must choose appropriate measures:

- Bind URLs to the exact object and content version, with appropriate lifetimes.
- Stop issuing new URLs once permissions or lifecycle state no longer allow it.
- If per-access authorization is required, use a controlled download gateway or a revocation mechanism that the infrastructure actually supports.
- Define handling for caches, distribution copies, and in-flight downloads per product requirements.

Short lifetimes shrink the window for stale permissions but do not achieve instant revocation. Content already downloaded by a user cannot be clawed back merely by changing server-side state.

Do not log capability URLs broadly or return them to another tenant via idempotency results. An exposed valid URL can still grant access within its carried time window and scope.

## 11. Idempotency, Quotas, and Out-of-Order Events

### Designing Keys Per Command

Not every step shares the same idempotency key. Define them as:

| Command or Event | Deduplication Scope Identifier | Conditions Upon Re-receipt |
|---|---|---|
| Create upload session | Tenant, actor, command type, request key | Same payload returns created session if still authorized to view; different payload reports conflict |
| Complete upload | File, upload session, finalized content identity | Do not finalize to different bytes or spawn uncontrolled tasks |
| Processing result | Task, file, content version, processing policy | Do not use stale results to alter newer states |
| Attach | Tenant, claim, file, and command key if needed | Do not create duplicate links; still check current permissions |
| Deletion request | Tenant, file, deletion request instance | Do not generate duplicate business effects for the same request |
| Clean up bytes and update quota | Asset or identified cleanup run | Do not refund quota multiple times when worker retries |

Hashes used to verify payloads must cover meaningful fields for the command, such as purpose, content, upload session, or target object. Never reuse a client-chosen key to read results belonging to another actor or tenant.

### Quotas Are Also a Business Invariant

If two uploads concurrently check "10 MB remaining" outside a transaction and each accepts 8 MB, the tenant can exceed its limit even though each individual request passed its check.

An accounting model may enforce:

```text
committed_usage + active_reservations <= configured_limit
```

Reservations must be atomic, such as via conditional updates or appropriate locking. When finalizing upload, reconcile actual size against the reservation and convert figures exactly once. Never let users declare a small size and finalize content larger than allocated.

Distinguish business quotas from physical byte costs. If quota measures retained physical capacity, transitioning to `DELETE_PENDING` is insufficient to refund capacity while bytes still exist. If quota measures active files, refund policy may differ. Choose a clear definition and apply it consistently across reservation, usage, cancellation, and retries.

Rejected files or abandoned sessions can still consume staging resources. Do not release all user-facing counters while physical content persists indefinitely. Apply dedicated limits and cleanup workflows for temporary resources.

### Content Deduplication Is Not Permission Sharing

Two users uploading identical bytes may produce the same digest. If the system deduplicates storage, shared bytes must be managed separately from file objects and business ACLs.

Knowing a digest grants no right to read someone else's content. Never expose responses like "this file already exists in tenant B" that leak data existence. Deleting one logical reference must also never destroy bytes still validly referenced elsewhere.

### Out-of-Order Events

For example, a passing scan verdict arrives after a deletion request event. Source state, current task, and content version must govern whether the event still applies. Never apply a "last event wins" rule.

Similarly, when a preview worker receives the same job twice, asset creation and registration must carry deduplication identifiers. An outbox protects job publishing, yet consumers and notification systems must still handle duplicates.

## 12. Reconciliation and Auditing Detect Stuck Lifecycles

Even systems with retries need periodic reconciliation because processes can halt mid-step. Groups to monitor include:

- Expired `UPLOADING` sessions still holding reservations or storage sessions.
- `PROCESSING` records with no active task or exceeding operational timeouts.
- `READY` records missing exact byte versions or mandatory processing results.
- Repeatedly failing `DELETE_PENDING` records or uncleaned derived assets.
- Orphaned bytes unattached to valid records or belonging to late sessions.
- Quota counters and references diverging from authoritative data.

Not finding metadata in a single scan does not automatically prove an object is orphaned. Account for in-flight transactions, upload windows, unprocessed messages, and architecture-specific safety windows. Reconciliation jobs must also use conditional transitions; never force `READY` or delete references just to make numbers align.

Auditing should capture requester, executing service, tenant, file, content version, before and after states, task or command key, timestamp, and denial reason. When content is replaced per business rules, history must link the old file, new file, and corresponding claim version.

Success audits can share the metadata transaction. Denial events or rolled-back transactions need a suitable write path so they are not lost with the transaction. Never write tokens, capability URLs, or full document contents into general logs.

Tracking stuck job counts, rejected stale callbacks, blocked access attempts, and quota discrepancies helps surface both operational bugs and deliberate lifecycle abuse.

## 13. Testing Shortcuts and Race Conditions

Tests must verify final state, business relationships, served bytes, quotas, and side effects. Checking HTTP status codes alone does not prove the lifecycle is protected.

| Attack or Failure Scenario | Outcome to Prove |
|---|---|
| Sending `status=READY` or another tenant in payload | Cannot self-assign state or switch tenant |
| Calling complete with missing or unfinalized bytes | Does not transition to processing as a complete upload |
| Declaring small size, uploading large content | Declaration cannot bypass limits; temporary resources controlled |
| Two concurrent quota reservation requests | Accounting total never exceeds chosen invariant |
| Overwriting content after scan | Download does not serve new bytes under old bytes' inspection result |
| Identity-valid callback with wrong task or content version | Does not transition to READY |
| Scanner timeout or partial pipeline completion | Does not treat all checks as passed |
| Attaching PROCESSING, REJECTED, or deleting file | Does not create valid relationship |
| Using another tenant's or unauthorized READY file | Leaks no content and cannot attach |
| Replacing supporting document bytes after claim approval | Does not alter evidence bound to that approval |
| File blocked after attachment but prior to claim submission | Submit command re-evaluates under current policy |
| Concurrent attach and delete | No committed relationship points to a file authorized for deletion against invariant |
| Detaching from one claim while another claim references it | Does not delete still-protected bytes |
| Deleting while hold is active or before retention ends | No physical deletion command issued against policy |
| Upload or scanner completes after deletion request | Does not resurrect state; late bytes routed to cleanup |
| Worker finishes deletion then fails before DB finalize | Retry does not refund quota or emit notifications multiple times |
| Accessing via issued URL after permission change | Behavior matches documented revocation contract; does not assume URL self-invalidates |
| Direct calls to preview, thumbnail, or extraction results | Share same permission and lifecycle boundaries as source content |
| Same idempotency key with different payload | Detects conflict, does not reuse wrong result |

### Controlling Ordering to Test Races

For the attach vs. delete race, use synchronization points in the test environment:

```text
Branch A:
  Hold file lock and prepare to create reference.
Branch B:
  Start deletion request on same file using same locking protocol.
Expectation:
  B does not pass reference check while A holds lock.
  After A commits, B sees the reference and rejects deletion per policy.
```

Test the reverse order as well: let deletion commit `DELETE_PENDING` first, then attach. Attach must read the updated state and reject. Never fire two requests close together and treat one successful run as proof all races are eliminated.

For late callbacks:

```text
1. Finalize content and create task S1.
2. Transition file to DELETE_PENDING.
3. Resend passing result for S1 multiple times.
4. Confirm file does not return to READY, no new URL is issued,
   no new links exist, and no ready event is re-emitted.
```

Useful properties for expanding test coverage:

- Every byte-serving path uses the exact accepted content identifier.
- No stale event transitions a terminated object back into an active usable state.
- Every committed attachment link satisfies permissions and lifecycle conditions at commit time.
- Each accounting or business effect is applied at most once per command identifier.
- All state-update paths, including workers and admin tools, pass through policy or an equivalent controlled protocol.

## 14. Design Checklist

- Does each `file_id` represent immutable content? If versioned, does every read path specify the exact version?
- Does every state transition have an authorized subject, source conditions, and independent verification grounding?
- Do processing results bind to the exact file, task, content, and currently accepted policy?
- Do attachment, claim submission, and document replacement jointly protect business state?
- Are original files and all derived data authorized under the same context?
- Do attach, detach, delete, and permission changes share an appropriate synchronization protocol?
- Do retries prevent duplicate links, tasks, quota updates, and side effects?
- Does the deletion workflow handle references, retention periods, late uploads, and reconciliation?
- Do notifications about READY status, deletion, and URL revocation reflect actual guarantees?

A secure file lifecycle is built from conditional business commands and content with stable identity. When state, permissions, bytes, and evidence relationships are controlled together, upload, usage, and deletion operations preserve the integrity that users and approval workflows rely on.
