# File deletion authority

## 1. File Deletion Permissions Must Follow Business Rules

An employee uploads an invoice to a payment record. While the record is still a draft, the employee can replace a mis-photographed invoice. After the record is approved and paid, the invoice becomes evidence of a completed transaction. If the system still lets the uploader delete the file merely because `uploadedBy == currentUser`, that person could destroy evidence without modifying the payment record.

**File deletion authority** is the authorization to perform a file removal operation within a specific business context. This authority depends on the subject, tenant, parent object, relationship to the file, workflow state, content version, retention conditions, and deletion operation type.

Permission to upload, view, or edit a file does not automatically confer deletion permission. Admin roles likewise do not inherently override all evidence-retention requirements. Successful deletion in object storage only proves an infrastructure operation executed; it does not prove the operation was permitted by business rules.

Within business logic security, the design must simultaneously answer:

- Who may request, approve, and execute each type of deletion?
- Which invariants must still hold at the moment the action takes effect?
- What happens when deletion races with approval, file attachment, legal hold placement, or retries?
- Is the system committing to removing from UI, revoking access, or deleting which copies?

State names and policies in this lesson are design examples. They must be adapted to the application's business rules, not treated as a default permission set for every file type.

## 2. Separating Actions Often Lumped Under "Delete"

A single "Delete" button may mask several distinct effects:

| Action | Effect | What Must Not Be Implicitly Inferred |
|---|---|---|
| `DETACH_FILE` | Removes one link between a file and a record | Does not mean destroying a blob still used by other records |
| `HIDE_FILE` or logical delete | Hides the file and blocks read paths per policy | Does not mean bytes have disappeared from storage or caches |
| `REQUEST_PURGE` | Creates a data-destruction request for a specified scope | Does not mean it is approved or executed |
| `APPROVE_PURGE` | Approves a specific request and version | Does not grant rights to alter scope post-approval or bypass new holds |
| `EXECUTE_PURGE` | Executes physical deletion on an identified object set | Does not inherently cover every version, backup, and derivative |
| `RESTORE_FILE` | Restores usability if data remains and conditions allow | Does not automatically restore old access grants or approvals |
| `RELEASE_HOLD` / `CHANGE_RETENTION` | Modifies constraints preventing deletion | Must not be treated as a side effect of someone holding delete rights |

For example, a user may be allowed to detach an image from a draft article, yet lack permission to delete that image from another team's published article. When two records share content, rights over one link never become rights over all links or the shared blob.

APIs should explicitly declare effects. An endpoint accepting `force=true` or `hardDelete=true` from a client must not escalate privileges. If forced deletion exists per policy, it must be a dedicated action with its own permissions, conditions, and evidence—not a flag bypassing checks.

## 3. Write Invariants Before Writing Role Conditions

For a payment record system, the following invariants can be established:

| Invariant | Enforcement Point |
|---|---|
| Never affect files or links outside the granted tenant | Object lookup, authorization evaluation, and state updates |
| File must genuinely belong to the specified record | Server-side verification of file–parent relationship |
| Finalized records never lose mandatory supporting documents | Detach, logical delete, physical delete, and record state transitions |
| Files within retention period or under hold are never purged against policy | Upon reviewing requests and at the purge-execution boundary |
| Approvals apply only to the exact approved content and scope | At approval and when workers claim execution rights |
| Blobs with valid remaining references are never deleted | Upon creating/removing references and committing purge execution |
| Retries never delete content versions uploaded afterward | When identifying targets and calling storage |
| Never announce physical deletion before proper confirmation | When recording deletion job results |

A mental expression can be:

```text
allow(action, subject, file, parent, context)
    = subject is authenticated or is a permitted service principal
      AND tenant and object relationships are valid
      AND subject is authorized to perform action on the specific object
      AND record and file states permit the action
      AND approval, retention, and reference conditions are satisfied
      AND request version still matches the target
```

Conditions are selected per action. Scheduling a purge after retention ends may be accepted even if immediate deletion is not yet permitted; conversely, `EXECUTE_PURGE` must satisfy execution conditions when it takes effect. Never reuse one vague allow decision for both steps.

According to the [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html), permissions must be checked on every request and relevant object. For file deletion, hiding a UI button or checking a role on one endpoint fails to protect other paths such as bulk delete, workers, support tools, and data-cleanup tasks.

### 3.1. An Illustrative Permission Matrix

| Subject | Draft record within own managed scope | Paid record | Physical purge |
|---|---|---|---|
| Record creator | May detach optional files if granted permission | Cannot detach finalized supporting documents | May request only if policy permits |
| Business approver | Not permitted by default to delete everyone else's files | Handles exceptions via dedicated workflow | May approve within assigned scope |
| Data custodian | Performs assigned actions | Must respect state, retention period, and holds | Cannot unilaterally bypass protection rules |
| Purge worker | Has no discretionary choice over which records to delete | Executes only valid commands | Strictly scoped to granted target set, versions, and scope |
| Infrastructure admin | Infrastructure privileges managed separately | Direct operations are not treated as normal business workflows | Requires privilege controls and out-of-band action detection |

This matrix depicts an example policy, not a recommendation to grant those exact roles in every application. Separating requester and approver is only necessary where business rules require it, yet once required, it must be enforced server-side—even for accounts holding multiple roles.

## 4. Modeling Files, Links, and Target Versions

### 4.1. Data the Server Needs to Know

A minimal model typically includes entities:

- **File record**: logical ID, tenant, document type, access state, metadata version, and sensitivity classification.
- **Attachment**: relationship between file and parent record, intended purpose, and supporting-document type; the relationship itself may also need version control.
- **Blob/version**: server-managed content identifier and storage location; one file record may have multiple versions.
- **Deletion request**: deletion mode, target set, requester, reason, pinned versions, earliest execution time, and processing status.
- **Approval/hold/retention**: condition objects with dedicated scope, validity, and versioning.

`uploadedBy` is provenance metadata, not a complete ownership policy. Once a file enters a record, the uploader may no longer have edit rights; rights may belong to the record management group or a business service.

If a record must retain at least one valid supporting document, protect that rule against concurrent changes. Two concurrent requests detaching two files could both observe "one other file remains" and both detach, leaving the record with zero documents. Checking counts before a transaction without proper synchronization fails to preserve the invariant.

### 4.2. Clients Supply Intent Only, Never Storage Paths

A purge request command may take the form:

```json
{
  "fileId": "file-420",
  "expectedFileVersion": 7,
  "deletionMode": "PURGE_SELECTED_VERSION",
  "targetContentVersionId": "content-v3",
  "reasonCode": "APPROVED_DUPLICATE_DOCUMENT",
  "idempotencyKey": "request-key-92"
}
```

The server must verify `targetContentVersionId` belongs to the exact file and is eligible for processing; it must not accept an arbitrary ID and infer permission. `deletionMode` is a value from an allowlisted set, not a self-escalation directive.

Never accept `storagePath`, bucket, object key, authoritative tenant, or `approvedBy` as client-asserted truth. From `fileId`, the server looks up metadata within the authenticated tenant, checks the parent record, and resolves storage handles itself. Unpredictable IDs only hinder guessing; they do not replace authorization.

Metadata versions and content versions have different meanings. An approval to purge `content-v3` does not authorize a worker to delete `content-v4` uploaded later under the same `fileId`. The target set of "delete all versions" must also have explicit semantics: the pinned set, or all versions existing at execution time. If adding targets post-approval is permitted, approval authority must explicitly cover that behavior.

## 5. Separating Access State From Data-Destruction State

A file may be hidden while still retained for recovery or investigation. Therefore, separate at least two state dimensions:

| State Dimension | Illustrative Values | Question Answered |
|---|---|---|
| Application accessibility | `ACTIVE`, `HIDDEN` | May normal read paths serve the file? |
| Purge workflow | `NONE`, `REQUESTED`, `AWAITING_APPROVAL`, `APPROVED`, `DELETING`, `RETRY_PENDING`, `BLOCKED`, `PURGED`, `CANCELLED` | Which stage is the data-destruction request at? |

Holds and retention periods are independent conditions, not merely a label in a status list. A `HIDDEN` file can still carry an active hold. An `APPROVED` request can still become blocked if execution conditions change.

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> AWAITING_APPROVAL: requires approver
    REQUESTED --> APPROVED: approval waived per policy
    AWAITING_APPROVAL --> APPROVED: exact version approved
    REQUESTED --> CANCELLED: request cancelled
    AWAITING_APPROVAL --> CANCELLED: rejected or cancelled
    APPROVED --> BLOCKED: execution conditions not met
    BLOCKED --> APPROVED: re-evaluated and eligible
    APPROVED --> DELETING: execution rights finalized
    DELETING --> RETRY_PENDING: transient error or needs verification
    RETRY_PENDING --> DELETING: resume exact target
    DELETING --> BLOCKED: storage mechanism rejects per constraint
    DELETING --> PURGED: deletion confirmed within committed scope
```

This is a simplified model. Systems may separate states for reconciliation, rejection, or scheduled wait. Every transition must have an authorized actor, preconditions, and explicit concurrency rules.

Accepting `REQUEST_PURGE` does not require hiding the file immediately. If a product chooses to hide it simultaneously, evaluate both hide permissions and the impact on the record. In this lesson's illustrative design, the purge request only records intent; finalizing execution revokes necessary read paths before calling storage.

Do not automatically restore `ACTIVE` when a storage deletion attempt fails. Intent to revoke access may still stand, and some versions or copies may already have been removed. Restoration is a separate operation requiring its own checks.

## 6. Intaking Requests Within a Controlled Transaction

### 6.1. Evaluating Against Concurrency-Protected State

An intake flow may execute:

1. Authenticate subject and tenant context from trusted sources.
2. Look up file, record, and related links; use locking or version checks compatible with concurrent mutations.
3. Verify current read/access rights on the request and handle idempotency within the proper scope.
4. Evaluate permission to request the specific deletion mode, record state, targets, and scheduling conditions.
5. Persist the request with pinned target set, versions, reason, and approval status.
6. Write mandatory outbox events in the same transaction, then return acceptance only after commit.

The Java pseudocode below illustrates this boundary; dependency names reflect contracts to implement:

```java
public DeletionReply requestPurge(
        VerifiedContext context,
        PurgeCommand command) {

    ValidatedPurgeCommand input = commands.validate(command);

    return tx.required(() -> {
        LockedDeletionContext target = repository.lockDeletionContext(
                context.tenantId(), input.fileId());

        access.requireCanAccessDeletionWorkflow(context, target);

        IdempotencySlot slot = idempotency.reserveOrLock(
                context.tenantId(), context.subjectId(),
                "REQUEST_PURGE", input.idempotencyKey());

        String fingerprint = fingerprints.ofPurgeIntent(input);
        if (slot.hasResult()) {
            slot.requireSameFingerprint(fingerprint);
            return requests.readAuthorizedReply(context, slot.requestId());
        }

        PurgeDecision decision = policies.evaluateRequestPurge(
                context, target, input, clock.instant());

        if (!decision.allowed()) {
            outbox.append(events.purgeRequestDenied(
                    context, target, decision));
            return DeletionReply.denied(decision.publicReason());
        }

        DeletionRequest request = requests.create(
                context, target, input, decision);
        slot.complete(fingerprint, request.id());
        outbox.append(events.purgeRequested(context, request));

        return DeletionReply.accepted(
                request.id(), request.state());
    });
}
```

`lockDeletionContext` must not merely lock the file row and ignore the parent record. Its contract must cover facts used by approval, attach/detach, and constraint-modification operations to uphold invariants. Deterministic lock ordering, optimistic locking, or another transactional design may be used; competing write paths must follow the same rule.

`reserveOrLock` requires a unique constraint and proper handling when two requests race to create a new key. Idempotency key retention must match the retry window. Fingerprints must include file, target version, deletion mode, and meaningful parameters; same key with different intent must return conflict.

Replayed results may only be returned after checking current permissions on the workflow and result. Never treat an idempotency key as read authorization. Replaying an accepted request neither creates a new purge nor expands the target set.

In the denial branch, the pseudocode returns a typed result so the audit-recording transaction can commit. Throwing an exception that rolls back the transaction could lose the denial event. Pre-transaction errors and conflicts may require a separate audit path. Audit logging must use safe metadata without copying tokens, signed URLs, or full file contents.

Crucially, `accepted` here means the request was recorded, not that the file has been physically deleted.

## 7. Approvals Must Bind to Exact Content and Scope

A deletion approval must bind to a specific intent, for example:

```text
requestId             = deletion-312
requestVersion        = 2
tenantId              = tenant-17
fileId                = file-420
targetContentVersions = [content-v3]
deletionMode          = PURGE_SELECTED_VERSION
targetManifestDigest  = digest of pinned target manifest
requestedBy           = user-42
approvedBy            = user-81
approvalExpiresAt     = validity deadline per policy
```

The manifest can list server-managed storage handles and in-scope derivatives. The digest verifies the manifest has not changed; it does not prove every target inside the manifest is authorized for deletion.

Conditions to check include:

- Whether the approver holds authority for the tenant, document type, record, and impact scope.
- Whether separation between requester and approver is required; multiple roles on one account do not create two independent people.
- Whether request version and manifest still match; a file update must not silently swap targets.
- Whether the approval has expired, been revoked, or already been consumed by another run.
- Whether changes in current conditions require re-evaluation or re-approval.

A valid approval is not an open-ended license. Adding versions, changing deletion mode from one version to all versions, or expanding to other files requires corresponding authority and updated approval workflows per policy.

Not all system tasks need a direct human approver. Orphaned-upload cleanup or expired-data tasks can run under a pre-granted automated policy. In those cases, record the service principal, policy, scope, and waiver basis explicitly; never invent a fake "approver" user account to fill a data field.

## 8. Executing Purges Without Creating Authorization Gaps

### 8.1. Separating Durable Commands From Storage Effects

Databases and object storage typically do not share an atomic transaction. A sound execution flow can be:

1. Worker receives `requestId` and looks up the committed request; messages must never supply object keys outside trusted metadata.
2. Inside a transaction, worker verifies service identity, request state, target versions, approval/mandate, and current execution conditions.
3. Worker confirms no blocking references remain, retention period is satisfied, and no active holds exist under the chosen synchronization rules.
4. Worker claims execution rights using an execution generation or fencing token; transitions to `DELETING`, blocks new attachments, and revokes required read paths per policy.
5. Commit state and start evidence. Then call storage using handles of the exact pinned objects/versions.
6. Record per-target results and finalize the request via a conditional update only if the worker still holds a valid generation.

An outbox can store the execution command alongside the approved state. Relays may redeliver; workers must re-process the same request and same targets rather than creating a new deletion command. The outbox guarantees a durable command accompanies database changes, without making storage calls part of that transaction.

```mermaid
sequenceDiagram
    participant W as Purge worker
    participant D as Database
    participant S as Storage
    W->>D: Lock and check request, file, constraints
    W->>D: Claim generation, set DELETING, write outbox/audit
    D-->>W: Commit
    W->>S: Delete exact target handle and version
    S-->>W: Result per API semantics
    W->>D: Record per-target outcome using valid generation
    W->>D: Finalize PURGED if sufficient in-scope evidence
```

If storage experiences transient errors, preserve state and access restrictions per the committed business intent, then retry or escalate to reconciliation. Never make the file visible again merely because byte deletion is incomplete. If only part of the manifest was deleted, reflect the remaining portion rather than failing as if nothing took effect.

### 8.2. Requester Permissions May Change While Pending

Between request creation and worker execution, the requester might have permissions revoked or change tenants. Choose one clear contract:

- **Current-permission-dependent request:** before execution, re-evaluate the requester's permissions; if revoked, halt or require re-approval.
- **Durable business mandate:** post-approval, an explicit execution mandate exists for the service, with scope, expiration, conditions, and revocation rules; the worker checks mandate validity.

Do not implicitly choose the second model merely because `requestedBy` sits in the database. A stale role snapshot or expired session does not constitute a business mandate. Automated retention tasks also need a service principal and dedicated policy rather than borrowing the uploader's rights.

A worker holding storage deletion credentials does not mean every message it receives is valid. If it deletes arbitrary object keys from messages produced by less-trusted components, it acts as a confused deputy exercising privileges for unauthorized actors. Force every command to trace back to a valid request and server-determined target set.

### 8.3. Retries Must Target the Exact Version

A dangerous bug occurs when systems reuse object keys:

```text
1. Worker attempts to delete old version at key K.
2. Call times out; worker does not know the outcome.
3. A new version is written to K.
4. Worker retries DELETE K and mistakenly deletes the new version.
```

Avoid this by using immutable versioned/generation-scoped objects and never reusing handles of scheduled-for-deletion content, or by using conditional deletes/version identifiers genuinely enforced by the platform. A DB version check is insufficient if the storage call still targets a key that can be overwritten out of band.

Upon receiving "not found," treat the target as gone only when querying the exact handle with reliable response semantics. Permission errors, connection failures, or invisibility caused by an obscuring application layer are not proof of physical deletion.

Some delete APIs return success when an object never existed; some operations on versioned storage only insert a delete marker. Workers must interpret API contracts accurately and never treat every success response as proof all bytes and versions were destroyed.

### 8.4. Request Cancellation Has a Cutoff Point

Before execution is claimed, cancelling or revoking approval inside a transaction can be allowed for authorized callers. Once a worker crosses the defined point-of-no-return, the application must never promise "cancelled, data is definitely intact."

A late cancellation request can return that cancellation is no longer possible or that outcomes are being verified. Fencing tokens protect only components that check tokens; they cannot recall a delete call already dispatched to storage lacking that mechanism. Workflows must prevent or fence old workers before re-granting execution rights, and still target immutable identifiers on retries.

## 9. Retention, Holds, and Shared References

### 9.1. Distinguish Retention Periods From Holds

Retention periods typically define the earliest timestamp deletion is permitted under policy. A hold is a condition preventing deletion within a specific scope until lifted by an authorized authority. Both may be required; an expired retention period does not automatically lift a hold.

These are organizational business conditions modeled in the system, not claims of universal legal mandates. Record policy basis and version, use trusted server time, and never let clients send `now` or edit `retainUntil` to qualify for deletion.

Authority to alter retention periods or lift holds should be separated from purge authority when policy demands it. If someone authorized to delete can backdate retention unchecked, retention rules become purely nominal.

### 9.2. Checking Holds Then Calling Delete Still Risks Races

The following sequence is unsafe:

```text
Worker reads: no holds.
Manager places a hold.
Worker calls storage to delete.
```

Putting the hold read inside a transaction does not lock the gap leading up to an external storage call. Designs need an explicit coordination rule between **finalizing purge** and **placing holds**.

For instance, both operations lock a coordination record. If the hold commits first, the worker cannot finalize purge. If purge has already passed the irreversible cutoff per policy, creating the hold must reflect that it could not protect that target or route to exception handling; never report "hold active" while a delete call can still complete.

If requirements mandate enforcing holds at the storage layer right up to data destruction, use native storage lock/retention features and restrict permissions to alter those features. A lone database flag does not provide that guarantee. Regardless of method, boundaries of effect and race behaviors must be tested.

### 9.3. Detaching Does Not Mean No One Uses the Blob

For shared content or deduplication, check all active references per the storage model. Querying "no attachments found" and calling delete afterward can race with a request attaching the blob to another record.

Attach/detach and purge-finalization operations must share the same synchronization mechanism. You can mark the blob `DELETION_RESERVED` or equivalent to block new references prior to deletion. If using a reference count, update it atomically and ensure every write path participates; a drifted counter is unsafe grounds for data destruction.

Never leak reference details outside caller permissions. When a blob is used by a record the caller cannot view, return a safe reason like `DELETION_BLOCKED_BY_POLICY` instead of exposing record names, tenants, or other owners.

Cross-tenant deduplication introduces additional security boundaries around encryption key management, retention, and reference counting. Until those constraints are properly designed, identical checksums are insufficient grounds to share blob lifecycles across tenants.

## 10. Defining the Exact Scope of "Deleted"

### 10.1. Versioning and Delete Markers

Concrete example: in an Amazon S3 bucket with versioning enabled, a standard delete without specifying a version ID may insert a delete marker while prior content versions remain. Permanently deleting a version requires targeting the exact version identifier with corresponding permissions. [Amazon S3: Deleting object versions](https://docs.aws.amazon.com/AmazonS3/latest/userguide/DeletingObjectVersions.html)

Therefore, a current download path returning "not found" does not prove old versions were destroyed. Similar semantics must be verified against the application's actual storage rather than guessed from an SDK method named `delete`.

When declaring `PURGED`, state the exact scope, such as "deleted manifest content versions from primary store" or "deleted managed derivatives as well." Never display "deleted everywhere" unless that entire scope is controlled.

### 10.2. Derivatives, Caches, and Backups

Files may have thumbnails, OCR text, converted copies, search indexes, distribution copies, and backups. A purge manifest may include managed derivatives alongside original targets; outcomes should distinguish layers if deletion timing differs.

Logical deletion must block access paths within application control, including previews or historical version downloads. Caches/CDNs and signed URLs may keep serving data according to their configuration and lifetimes. If instant revocation is required, implement online checks or invalidation mechanisms those layers actually support; deleting a database row does not automatically purge every cache.

Backups may exist on separate retention schedules. When selective immediate deletion is impossible, define committed scope and procedures so deleted data does not reappear after a restore. For instance, restoration procedures must re-apply an appropriate tombstone ledger before opening access. Never treat waiting for backup expiration as fulfilling an immediate backup-erasure promise.

If using cryptographic key destruction to render data unreadable, account for key copies, wrapping keys, key caches, and sharing scope. Do not call it guaranteed deletion merely for deleting a key reference in a database. Design and messaging must accurately reflect the implemented mechanism.

### 10.3. Restores Require Re-Authorization

Restoring a hidden file can return data to a record whose permissions or states changed. Thus, restore operations must verify tenant, target record, document type, current scan/inspection requirements, and appropriate approval conditions.

Never restore simply by setting `deleted=false` when the corresponding content version was deleted or only an older version remains. If recovering data from backup to create a new version, record provenance, new content identity, and associated permissions. Old deletion approvals must not accidentally delete the newly restored version via handle reuse.

## 11. Audits Must Explain Authority and Outcomes

File deletion audits must answer who requested, who approved, which component executed, on which object, under which policy, and to what extent. A single `file deleted` line fails to distinguish detaching an attachment from destroying a content version.

| Illustrative Event | Semantics to Preserve |
|---|---|
| `FILE_DETACHED` | A relationship was validly removed; does not assert the blob was destroyed |
| `FILE_ACCESS_REVOKED` | System altered serving permissions within recorded scope |
| `FILE_PURGE_REQUESTED` | Request durably stored; does not assert approval |
| `FILE_PURGE_REQUEST_DENIED` | A request attempt was denied with a safe reason code |
| `FILE_PURGE_APPROVED` | A specific request version and manifest were approved |
| `FILE_PURGE_BLOCKED` | Current conditions block execution; past approval alone is insufficient |
| `FILE_PURGE_STARTED` | Execution rights for a generation were finalized |
| `FILE_PURGE_TARGET_CONFIRMED` | Outcome confirmed for a specific target and API semantics |
| `FILE_PURGE_COMPLETED` | Committed target set resolved per completion criteria |
| `FILE_RESTORE_COMPLETED` | Restored within granted scope, with identified content and version |

An event may include `eventId`, `occurredAt`, `tenantId`, `fileId`, `parentRef`, `requestId`, `requestVersion`, `manifestDigest`, `actor`, `initiator`, `approvalRef`, `policyVersion`, `executionGeneration`, `outcome`, and `reasonCode`. Populate only fields appropriate to the event type; never fabricate fake metrics or IDs when unknown.

The actor for the storage step is typically a service principal; the initiator must still trace back to the originating user or system job. Never list the requester as actor for every step, and never record only `purge-worker` while losing sight of who initiated the intent.

State changes and mandatory events should be persisted in the same transaction via an outbox when sharing a database. Relays can redeliver, so audit stores must deduplicate by event ID. Storage outcomes are recorded after corresponding evidence arrives, never emitting a "completed" event before the delete call.

Never log full signed URLs, credentials, or document contents into audits. For storage object investigation, use protected metadata references; audit stores must also enforce tenant- and role-based access control. Deleting a file does not mean deleting request history if policy still requires retaining evidence.

Signals to monitor include repeated cross-tenant deletion denials, retention edits right before purge, anomalous purge spikes, requests stuck in `DELETING`, missing blobs without valid requests, and direct storage operations outside application flows. These are signals for correlation, not standalone proof of an attack.

## 12. Commonly Missed Deletion Paths

### 12.1. Bulk Deletion

Bulk delete must not check permissions on only the first item and apply that decision to the entire list. Every target must fall within granted scope and satisfy corresponding business conditions.

If a user chooses "delete all search results," query results can change between viewing, approval, and execution. Either pin the target set or have explicit authorization for dynamic scope. An approval for 20 files does not implicitly authorize deleting 2,000 files that newly matched the filter.

Bulk contracts must specify whether execution is all-or-nothing or per-target. With per-target storage effects, mid-flight errors can leave partial outcomes. Reports must distinguish confirmed, pending, blocked, and indeterminate items; retries must never expand the list or delete newer versions.

Error lists must also control information leakage. For unauthorized targets, do not return file metadata just to explain why deletion failed. Itemized counts or outcomes must adhere to the application's information-disclosure policy.

### 12.2. Cascades When Deleting Parent Records

A record deletion command can trigger attachment deletions via database cascades, event handlers, or background tasks. Record deletion rights do not automatically permit bypassing individual document retention or destroying still-shared blobs.

Clarify whether cascades only remove links or create conditional purge requests. Closed, paid, or under-investigation records may require archival/state-change workflows instead of direct deletion. Deleting metadata before persisting a durable manifest can also lose visibility into which blobs need cleanup and why deletion was authorized.

### 12.3. Cleaning Up Temporary Uploads and Orphaned Blobs

A garbage collector is an automated deletion subject, not a policy exemption. It must determine expired uploads or unused blobs from trusted metadata rather than relying solely on folder names or client-sent timestamps.

For instance, when upload finalization races with file cleanup, both must coordinate via state/reservation or version checks. If finalization already created a valid reference, the collector must not delete it. If the collector already finalized deletion, finalization must be rejected or create new content via workflow; never attach a blob subject to imminent destruction.

Listing object storage and seeing no metadata in one read may be insufficient to declare an orphan: a metadata-creation transaction might be in flight or read replicas might lag. Use appropriate safety windows, data sources, and synchronization mechanisms, though waiting longer alone does not fully replace race protection at the deletion-commit point.

### 12.4. Support Tools and Infrastructure Credentials

Internal endpoints, support scripts, and admin consoles must route through the same policy service or explicitly designed equivalent controls. An "internal" label does not grant rights to delete across all tenants. Tenant-impersonation features must record the actual operator, target tenant, justification, and scope.

End users should not receive storage deletion credentials or capabilities bypassing online checks. If a platform issues direct deletion capabilities, evaluate whether it can still enforce record state, holds, and permissions post-issuance. A live capability can retain deletion power even after application permissions were revoked.

Worker credentials should also be scoped to needed resources and actions; avoid overly broad infrastructure privileges protected solely by UI controls. Principals with strong infrastructure privileges can still act outside application code, so threat models must account for privilege controls, separation of duties, and independent reconciliation.

## 13. Scenarios to Test During Implementation

Tests must assert authorization decisions, database effects, and storage targets. The scenarios below are suggested specifications, not executed test results of this lesson.

| Scenario | Outcome to Confirm |
|---|---|
| Tenant A user submits tenant B's file ID | No state change, no storage command, no metadata leakage outside permissions |
| Swap `parentId` to spoof ownership | Server verifies actual relationship, not merely permissions on client-chosen parent |
| Uploader deletes supporting document of paid record | Rejected by business state even though `uploadedBy` matches |
| Two requests concurrently detach the last two documents | Record never violates mandatory document count |
| Deletion races with record approval | Only one valid ordering per sync rules; never approve record missing documents |
| Has hide permission but lacks purge permission | Cannot escalate rights via `hardDelete` flag or alternate endpoint |
| Requester self-approves under separation-of-duties policy | Rejected even if account holds both roles |
| New content version arrives post-approval | Worker does not delete new version outside approved set |
| Permissions revoked while pending | Executes per published current-permission or mandate contract |
| Retention unexpired or active hold in place | Does not cross purge finalization point against policy |
| Hold and purge finalized concurrently | Outcome follows designed precedence; never falsely reports protective hold |
| File still referenced by another record | Does not destroy shared blob; leaks no unauthorized record info |
| New reference addition races with purge | Cannot create link to a blob already finalized for deletion |
| Same idempotency key with same/different intent | Returns original authorized result or conflict; creates no new targets |
| Relay redelivers or worker loses storage ACK | Retries exact handle, reconciles when needed, never deletes newer content |
| Storage creates delete marker only | Does not conclude all content versions were destroyed |
| Partial manifest deletion succeeds | Reports confirmed vs. remaining portions accurately; never restores misleading active state |
| Cancel request after storage call dispatched | Does not promise data intact past cancellation cutoff |
| File deleted while old preview/CDN/URL still serves | Results and revocation limits match contract; handles still-controllable paths |
| Data restored from backup | Does not automatically serve tombstoned content; re-checks permissions and versions |
| Collector runs concurrently with upload finalization | Does not delete blob that just became a valid reference |
| Bulk delete mixes tenants and states | Each target checked individually; results neither leak nor expand scope |

Concurrency and lost-acknowledgment cases require integration tests against the real database and storage layer—or fault-injection mechanisms with realistic contracts. Mocking a `delete()` method returning `true` does not prove invariants hold under versioning, holds, or retries.

During verification, inspect targets sent to storage, request ledgers, access states, and audits. Checking HTTP `403` alone is insufficient if a background task still picked up and executed deletion before that response returned.

## 14. Decisions to Clarify Before Implementation

A file deletion authority specification must answer:

1. Does "delete" mean detaching links, blocking access, creating a request, or destroying which copies?
2. Do rights attach to uploader, record, managing group, or an explicitly granted relationship?
3. Which business states prohibit deletion, and which concurrent operations can alter eligibility?
4. Which versions, manifest, and deletion mode does approval pin; how are post-approval changes handled?
5. How are finalization points coordinated among holds, retention, new references, and purges?
6. When permissions change while pending, does the worker evaluate current permissions or a scoped, valid mandate?
7. Which immutable identifier do retries target, and how are indeterminate deletion outcomes handled?
8. What does `PURGED` prove regarding primary storage, old versions, derivatives, caches, and backups?
9. Who may restore, view results, and read audits; do admin and automated cleanup paths share necessary controls?

File deletion authority is well protected when every path leading to irreversible effects binds to a valid business decision, the exact object, and the exact point in time. Transactions, state machines, approvals, idempotency, and version identifiers must jointly enforce those invariants; a role check right before a delete call is insufficient to guarantee them.
