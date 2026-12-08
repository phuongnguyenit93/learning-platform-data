# File ownership — File Ownership in Business Rules

## 1. Lesson Objectives

An application that stores files needs to answer more questions than "where is this file located?": which tenant does the file belong to, which business record does it serve, who is allowed to view it, who is allowed to replace its version, who is allowed to attach it to another record, and who has the authority to delete it?

In the **File Business Rules** chapter of the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module, file ownership is treated as part of **business logic security**. The focus is on protecting ownership relationships and the permissions derived from them, even when users alter file IDs, send repeated requests, bypass approval steps, or perform concurrent operations.

After this lesson, learners will be able to:

- Distinguish between the uploader, the business owning entity, the containing object (parent/container), and the storage service account.
- State invariants for file creation, linking, reading, version replacement, transfer, and deletion.
- Design permissions by object, tenant, and record state.
- Combine state machines, transactions, versioning, and idempotency to protect ownership relationships.
- Test scenarios involving IDOR/BOLA, file hijacking, unauthorized attachment, and race conditions between transfer and access.

The models, policies, and illustrative code in this lesson are example design options. When applying them, re-verify your product's business rules; do not assume by default that every owner has full permissions over a file.

## 2. What Meanings Does "File Ownership" Have?

A single `ownerId` field is insufficient to describe all aspects of ownership.

| Concept | Example | Meaning |
|---|---|---|
| Uploader | Employee Lan | Origin of the operation, used for auditing; does not automatically grant permanent rights |
| Business owning entity | Company A or a department within the company | The party responsible for managing the document under application policy |
| Containing object — parent/container | Reimbursement record R101 | Provides authorization context, state, and approval workflow |
| Shared recipient | Manager currently reviewing R101 | Has specific permissions, does not automatically become the owner |
| OS or storage owner | Backend service account | Technical permissions to read/write bytes; does not determine which users are authorized to access |
| Copyright holder or legal rights holder | Author, contracting party | Separate legal concept; not inferred solely from an application data field |

For example, Lan uploads an invoice to a company reimbursement record. Lan is the uploader. The company manages the document, and the reimbursement record determines who can view it and its retention period. When Lan leaves the company, the system does not necessarily delete the invoice or transfer file-download rights to Lan's personal account.

Conversely, a draft file not yet attached to a record might only allow the upload session initiator to view its status. That permission must be time-bound and must not turn draft files into company-wide shared resources.

It must be explicitly documented in the business model whether ownership means management responsibility, control rights, or access rights. A document may be managed by a group, readable by multiple people, and non-deletable by anyone while within its retention period.

## 3. Running Scenario: Invoices in a Reimbursement Record

Consider a multi-tenant system:

- Tenant A and tenant B have isolated data.
- Lan creates record R101 in tenant A and uploads invoice F1.
- Manager Minh can only view records within his current management scope.
- Operations support staff may troubleshoot technical issues but cannot read invoices by default.
- An invoice can only be used in one reimbursement record; reusing it for another purpose must go through a dedicated workflow.
- A record already submitted for approval must not have its invoice silently replaced.
- A settled record may have deletion locked according to product retention policies.

The following two requests may use the same `fileId`, yet require different authorization decisions:

```http
GET /files/F1/content
POST /reimbursements/R202/attachments
```

Read permission on F1 does not equate to permission to put F1 into R202. Attaching the file can allow users with access to R202 to view R101's invoice, thereby creating a new sharing path.

An unpredictable UUID only makes guessing the ID harder. Without object-level authorization checks, someone who learns the ID from logs, URLs, or browser history can still use it. OWASP describes IDOR as missing authorization checks when a user modifies an object reference; complex IDs do not replace access control. [OWASP — IDOR Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html)

## 4. Business Invariants to Maintain

The following invariants apply to the reimbursement scenario in this lesson:

| Invariant | Design Consequence |
|---|---|
| A file record belongs to exactly one tenant | Tenant is determined from valid context; not modifiable via public DTOs |
| `uploaded_by` reflects immutable provenance | Changing managers does not rewrite uploader history |
| Only one primary record manages an invoice in this model | F1 cannot be simultaneously attached to R101 and R202 |
| The attacher must have rights on both the file and the target record | Check both ends of the relationship and the link-creation action |
| The attached file must match the intended purpose, state, and have passed inspection | Do not attach quarantined or incomplete uploads |
| After submission for approval, approved content cannot be silently replaced | Approval binds to the exact file version, not just the file ID |
| Transferring rights does not leak old access outside policy | Handle old grants, share links, caches, and open upload sessions |
| The reader must still hold permission at request time | Previously being the uploader or owner is insufficient for current reads |
| Removing a link does not equal deleting bytes | Check references, mandatory retention, and physical deletion workflow |
| Repeated requests do not create duplicate links or transfer side effects | Transactions, data constraints, and idempotency protect operations |

If the product allows a file to appear in multiple records, the "single primary record" invariant must be replaced with an explicit multi-link model. In that case, each link has its own sharing policy; do not use logic like "having access in one place grants access everywhere."

## 5. Data Model: Distinguishing Logical Files, Byte Versions, and Links

A suitable organization for the example:

```mermaid
erDiagram
    TENANT ||--o{ REIMBURSEMENT : contains
    TENANT ||--o{ FILE_RECORD : owns
    REIMBURSEMENT o|--o{ FILE_RECORD : primary_parent
    FILE_RECORD ||--o{ FILE_VERSION : has
    FILE_RECORD ||--o{ UPLOAD_SESSION : stages
    FILE_RECORD ||--o{ FILE_GRANT : shares
```

### 5.1. Logical File

`file_record` contains:

- `tenant_id`, `file_id`: identifier and tenant boundary.
- `uploaded_by`: initiator, retained for traceability.
- `managed_by_group_id`: managing group, if required by business rules.
- `reimbursement_id`: primary record; may be null while the file is still a draft.
- `lifecycle_state`: file processing state.
- `ownership_epoch`: authorization context version, incremented when changing parent, managing group, or related permission relationships per policy.
- `version`: version for optimistic locking.
- `current_version_id`: current content version.
- `retention_until`, `deletion_hold`: system-determined lifecycle management conditions.

`uploaded_by` does not replace `managed_by_group_id`; neither replaces the reader's permissions on the record.

### 5.2. Content Version

`file_version` contains the version ID, file ID, tenant, server-assigned storage location, size, checksum, and content inspection status. Each accepted version must point to immutable content.

"Immutable" must be enforced: use a specific object version or copy from staging to a final key that the uploader has no permission to overwrite. Do not simply name a field `immutableKey` and continue allowing re-uploads to that same key.

The record approval must reference the exact `file_version_id` or a manifest containing the approved versions. Referencing only `file_id` and loading the latest `current_version_id` allows users to swap the invoice after approval.

### 5.3. Tenant Constraints in Data Relationships

The SQL below illustrates the core relationships and is not a complete schema:

```sql
CREATE TABLE reimbursement (
    tenant_id UUID NOT NULL,
    reimbursement_id UUID NOT NULL,
    state VARCHAR(32) NOT NULL,
    version BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, reimbursement_id)
);

CREATE TABLE file_record (
    tenant_id UUID NOT NULL,
    file_id UUID NOT NULL,
    uploaded_by UUID NOT NULL,
    reimbursement_id UUID NULL,
    lifecycle_state VARCHAR(32) NOT NULL,
    ownership_epoch BIGINT NOT NULL,
    version BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, file_id),
    FOREIGN KEY (tenant_id, reimbursement_id)
        REFERENCES reimbursement (tenant_id, reimbursement_id)
);
```

A composite foreign key helps prevent linking to a record in another tenant even if a developer omits a condition. This is a data integrity guardrail; it does not automatically check whether Lan is allowed to edit R101.

If using `owner_type + owner_id` for multiple object types, databases typically lack a single simple foreign key to verify every parent type. A shared container table or equivalent enforcement logic is needed; avoid letting an arbitrary value pair become a source of authority.

References such as managing groups, grants, and versions must also maintain tenant consistency. Do not protect only the parent relationship while neglecting sharing tables.

## 6. Permissions by Action and Context, Not Just Owner ID

A general check formula:

```text
allow(actor, action, file, context) =
    actor is authenticated and active
    AND actor is permitted to operate within the file's tenant
    AND action is permitted by policy
    AND actor-file-parent relationship satisfies conditions
    AND file and parent states permit the action
    AND no higher-priority deny condition applies
```

Deny conditions may include a quarantined file, a locked record, or a recipient whose membership was revoked. If the product supports cross-tenant sharing, a dedicated workflow with specific limits is required; do not remove tenant checks on general endpoints.

| Action | Illustrative Conditions |
|---|---|
| `upload.start` | Authorized to add supporting documents to the target record or create a draft file within allowed scope |
| `upload.complete` | Matching user/session, matching purpose, not expired, and permission context not invalidated |
| `file.attach` | Authorized to use the file and edit the target record; link does not violate exclusivity |
| `file.read` | Current permission via parent or allowed grant; version is eligible for serving |
| `file.replace` | Authorized to modify supporting documents, record still allows edits, and new version passes inspection |
| `file.transfer` | Authorized to transfer from source, receive at target, and approval if required |
| `file.share` | Allowed to share this content type with the intended recipient, purpose, and duration |
| `file.delete` | Authorized to delete and not blocked by references, record state, or retention |

Do not implement a single `isOwner()` function and apply it across all endpoints. Some systems allow an owner to read but not delete, allow a manager to approve but not replace supporting documents, or allow support staff to see status without downloading content.

OWASP recommends deny-by-default, per-request authorization checks, and permissions aligned with application relationships and context. In this lesson, the action table operationalizes those principles for files. [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)

## 7. Upload Lifecycle: Establishing Ownership Before Accepting Bytes

A secure flow starts from business context, rather than uploading an arbitrary file and letting the client claim ownership.

```mermaid
sequenceDiagram
    actor U as User
    participant API as File API
    participant DB as Metadata DB
    participant ST as Private Storage
    participant W as Content Inspection
    U->>API: Create upload session for record R101
    API->>DB: Check permissions, reserve quota, save file and session
    API-->>U: Session ID and scoped upload permission
    U->>ST: Upload to server-assigned staging
    U->>API: Complete session
    API->>DB: Verify session, actor, tenant, epoch
    API->>ST: Verify object and finalize content version
    API->>DB: Save version pending inspection
    DB-->>W: Committed inspection event
    W->>DB: Record result for exact version
    U->>API: Attach eligible file
    API->>DB: Verify both ends and link in transaction
```

### 7.1. Creating the Session

The server determines the actor and tenant from the valid authentication context. If the request selects a tenant or target record, the server verifies permission for that selection. Do not trust `ownerId`, `uploadedBy`, `tenantId`, `approved`, or `storageKey` fields supplied by the client.

An upload session stores at minimum:

- File ID, initiator, tenant, and purpose.
- Target record if known; if unknown, draft limits and conditions for later attachment.
- Permission context epoch, expiration, and session state.
- Server-assigned staging key, size/format limits, and quota reservation.
- Idempotency key for creation intent if supported by the API.

Direct-to-storage upload permissions must be scoped to the exact object and operation. Do not grant write access to an entire prefix merely because the prefix contains a tenant ID.

### 7.2. Completing the Session

The complete endpoint must not accept an arbitrary URL and create a file record for it. It looks up the session within the tenant scope and verifies the caller, session expiration, state, purpose, and current permissions.

Verify the actual object from storage: size, version, and checksum using the chosen mechanism. Client-written `ownerId` metadata on the object does not prove ownership. Knowing a checksum or key name also does not prove the caller is authorized to claim the file.

If old upload credentials could still overwrite staging after completion, the backend must pin the received version or copy to an immutable final object. Scan results must bind to that exact version; scanning bytes A and later serving bytes B invalidates all inspection conclusions.

OWASP recommends allowing only authorized uploaders, using application-generated filenames, restricting file types, and protecting storage locations. These controls complement ownership; a file with valid content can still be attached to an unauthorized record. [OWASP — File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html)

## 8. File State Machine and Record State

Content processing state should be separated from ownership relationships. An `AVAILABLE` file is not necessarily attached to a record; an attached file may also belong to a record that prohibits downloading or editing.

```mermaid
stateDiagram-v2
    [*] --> UPLOADING: Valid session created
    UPLOADING --> PENDING_SCAN: Complete and finalize content
    UPLOADING --> EXPIRED: Session expired
    PENDING_SCAN --> AVAILABLE: Inspection passed for exact version
    PENDING_SCAN --> QUARANTINED: Inspection failed
    AVAILABLE --> DELETION_PENDING: Eligible for deletion
    QUARANTINED --> DELETION_PENDING: Eligible for disposal
    EXPIRED --> DELETION_PENDING: Garbage collection
    DELETION_PENDING --> DELETED: Deleted per workflow
```

Transitions to protect:

- Clients must not send `lifecycleState=AVAILABLE` to bypass inspection.
- Content inspection workers may only write results for the matching version and inspection run; they must not modify owner, parent, or grants based on payload fields.
- Stale callbacks must not transition a `DELETION_PENDING` file back to `AVAILABLE`.
- A successful upload must not automatically transition the record to an approved state.
- A parent in `SUBMITTED` or `SETTLED` state may prohibit attach, detach, and replace even while the file remains `AVAILABLE`.
- When replacing a file, the new version undergoes separate inspection; the old approved version is not overwritten.

If a scanner, OCR engine, or thumbnail generator runs asynchronously, events must include file/version identifiers to match against server-side data. Do not let a URL inside a message decide which file is marked safe.

## 9. Attaching Files to Records: Checking Both Ends of the Relationship

An error-prone design:

```java
void attach(UUID reimbursementId, UUID fileId) {
    FileRecord file = fileRepository.findById(fileId).orElseThrow();
    file.setReimbursementId(reimbursementId);
    fileRepository.save(file);
}
```

This snippet lacks tenant checks, file permissions, record permissions, state validation, and exclusivity checks. An attacker could take a file ID from another record and attach it to a record they can view.

### 9.1. Attach Conditions

Each request must answer:

1. Is the actor operating within the correct tenant?
2. Does the actor have permission to edit supporting documents of the target record in its current state?
3. Does the actor have permission to bring this file into this specific target record, or only read permission?
4. Does the file match the required purpose and is it eligible for use?
5. Does the file already have another parent or is it pending deletion/transfer?
6. Is the requested content version the version permitted to be attached?
7. Does attaching exceed document count limits or violate duplicate-invoice rules?

The permission in step 3 is a distinct action. Do not infer it from the file existing in the same tenant or the actor being able to view thumbnails.

### 9.2. Java Service Skeleton

The following code illustrates a transaction for an unattached file:

```java
@Transactional
public AttachmentView attach(
        ActorContext actor,
        UUID reimbursementId,
        AttachFileCommand command) {

    UUID tenantId = actor.requireVerifiedTenant();

    // Attach, transfer, and delete operations share the same locking convention.
    Reimbursement parent = reimbursements.lockByTenantAndId(
        tenantId, reimbursementId
    ).orElseThrow(NotFoundException::new);

    FileRecord file = files.lockByTenantAndId(
        tenantId, command.fileId()
    ).orElseThrow(NotFoundException::new);

    policy.requireCanEditAttachments(actor, parent);
    policy.requireCanAttach(actor, file, parent);

    // An already-succeeded retry must still pass authorization checks before returning data.
    if (file.isAttachedTo(parent.id())) {
        return attachments.requireMatchingVersion(
            file, command.fileVersionId()
        );
    }

    parent.requireDraft();
    file.requireAvailable();
    file.requireNoParent();

    FileVersion content = versions.requireAcceptedImmutableVersion(
        tenantId, file.id(), command.fileVersionId()
    );

    rules.requireAllowedPurpose(parent, file);
    rules.requireAttachmentCapacity(parent);
    rules.requireInvoiceNotAlreadyClaimed(parent, content);

    file.attachTo(parent.id(), content.id());
    file.advanceOwnershipEpoch();
    files.save(file);

    audit.appendAttachmentCreated(actor, parent, file, content);
    outbox.appendAttachmentCreated(parent, file, content);

    return AttachmentView.from(file, content);
}
```

The methods and types are illustrative, not an out-of-the-box API. Implementation must uphold these conditions:

- `ActorContext` is constructed from verified identity, not bound directly from the request body.
- Locking covers all paths that change parent or delete; locking in only one endpoint leaves race conditions open.
- Multi-file/parent flows acquire locks in a consistent order to reduce deadlocks; keep transactions short.
- Version and tenant constraints must exist in actual queries, not just in method names.
- Rules preventing an invoice from being reimbursed twice may require a business lock or dedicated unique constraint. Identical checksums do not guarantee identical invoices, and distinct file IDs do not guarantee distinct invoices.
- If authorization is checked via a remote service, row locks do not lock external permissions. Define acceptable revocation latency or an appropriate permission-versioning mechanism.

If using compare-and-set instead of locking, the update condition must include tenant, state, null parent, and expected version:

```sql
UPDATE file_record
SET reimbursement_id = :target_id,
    ownership_epoch = ownership_epoch + 1,
    version = version + 1
WHERE tenant_id = :trusted_tenant_id
  AND file_id = :file_id
  AND reimbursement_id IS NULL
  AND lifecycle_state = 'AVAILABLE'
  AND version = :expected_version;
```

Only when exactly one row is updated is the attach considered successful. This SQL is a concurrency guard; permissions, record state, and content version checks must still be enforced within the corresponding transaction.

### 9.3. Checking Nested Paths

For the endpoint:

```http
GET /reimbursements/R101/files/F1/content
```

Do not merely check that the user can view R101 and then fetch F1 independently. Verify that F1 actually belongs to R101, in the correct tenant, and that the exact version served matches that context.

If this relationship check is enforced here but `/files/F1/content` skips it, the shorter path can still leak the file. All access paths must pass through the same resource policy; URL structure is not a security boundary.

## 10. Transfers and Parent Changes Are Controlled Business Operations

Do not expose a generic endpoint allowing arbitrary updates to `ownerId` or `reimbursementId`. Changing the managing group and moving a file to another record are two actions that can carry different permission implications.

### 10.1. Changing the Responsible Group

For example, the Southern Accounting group transfers a document to Central Accounting within the same tenant. The workflow must define:

- Who can request the transfer, who can accept it, and whether another approver is required?
- Is the target group permitted to handle that document type and sensitivity level?
- Do read permissions inherited from the parent change, or only management responsibility?
- Are existing share grants revoked, retained, or re-approved?
- Do open upload or replace sessions remain valid?

Changing the managing group does not automatically allow the target group to read every record if the parent remains restricted in scope.

### 10.2. Moving a File to Another Record

In the reimbursement example, only allow moving when both source and target are still editable and the actor has permissions on both ends. Records already submitted for approval require a dedicated reopen or amendment workflow.

A transfer request may store:

```text
transfer_id
tenant_id
file_id
source_parent_id
target_parent_id
source_ownership_epoch
file_version_id
requested_by
approved_by
expires_at
state
idempotency_key
```

Approval binds to this tuple of values. If the owner, parent, or content changes, the old approval must not be used to transfer an altered resource.

The transfer execution transaction:

1. Lock or verify the transfer request, file, source parent, and target parent.
2. Verify the request is unused, unexpired, and matches the current actor/permissions.
3. Verify the epoch, content version, and states of both parents.
4. Verify target acceptance permissions, limits, and approval conditions.
5. Update the parent/managing group relationship, increment epoch and version.
6. Invalidate or re-evaluate grants per policy; cancel invalid sessions.
7. Mark the transfer executed and write audit/outbox records in the same transaction.

Do not perform "detach from source" and "attach to target" as two independent requests. The file could be orphaned between steps or claimed by someone else while parentless.

### 10.3. Tenant Transfer Is Not Updating One Column

This lesson's default model prohibits modifying a file's `tenant_id`. If a product requires cross-organization document transfer, build a dedicated export-copy or handover workflow with source permissions, target permissions, content inspection, approvals, and appropriate traceability.

Decisions must also cover copies, historical versions, thumbnails, encryption keys, grants, and retention. Updating only tenant metadata while storage and derivatives remain under the old tenant creates a hard-to-defend state.

### 10.4. Locked or Departed Users

Do not transfer all documents to an arbitrary user merely because the uploader is locked. Documents attached to organizational records continue under organizational policy; the uploader's login rights are revoked.

For personal draft files, they may expire, be deleted, or undergo approved handover per policy. These options must be predefined and audited to prevent offboarding workflows from becoming a data-grab vector.

## 11. Sharing, Downloading, and Derivative Artifacts

### 11.1. Share Grants Do Not Replace Ownership

A grant should explicitly identify the recipient or group, action, permitted file/version, expiration, grantor, and permission-context epoch if required by policy.

Do not let clients assign broad permissions like `OWNER` or `ALL`. Someone granted read access to a file does not automatically gain rights to re-share, replace content, or change its parent.

A grant may be overridden by global deny conditions: locked recipient, suspended tenant, quarantined file, or restricted record. Define precedence rules so an old grant cannot override a newer revocation.

### 11.2. Read Endpoints Must Check Current Permissions

Content download flow:

```text
authenticate actor
-> locate file within allowed tenant
-> load parent and requested version
-> evaluate file.read for current relationship
-> check serving state
-> look up storage location from server metadata
-> serve content or issue scoped download capability
```

Do not accept `bucket`, `storageKey`, or a physical path from the client for the backend to read on their behalf. The file ID is only a lookup key; permissions come from relationships and policy.

Read permissions must also cover metadata, filename, page count, OCR text, thumbnails, previews, version history, and files included in exports. Protecting only the original file can still expose the entire invoice through preview images.

### 11.3. Signed URLs Are Temporary Access Capabilities

If direct download URLs are used, anyone holding the URL can exercise the capability it grants while it remains valid. In S3, a presigned URL is a bearer token and can be used multiple times before expiration; it does not automatically bind to the application login session. [Amazon S3 — Download and upload objects with presigned URLs](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html)

Therefore:

- Issue URLs only after checking current permissions and the exact content version.
- Use short lifetimes matched to sensitivity; do not log URLs in application logs or analytics.
- Understand that changing owner in the DB does not automatically invalidate an already-issued URL signed with a still-valid service identity.
- If new downloads must be blocked immediately upon ownership transfer, use an authorizing gateway or appropriate revocation mechanism at the serving layer.
- Do not promise revocation of already-downloaded bytes; in-flight streams also require a separate contract if termination is needed.

Permission decision caches must have appropriate TTLs and invalidation mechanisms. Including `ownership_epoch` in the cache key only helps if the decision point knows the current epoch; reading a stale epoch from an unrefreshed cache still leaves a stale-permission window.

### 11.4. Derivative Files and Deduplication

Thumbnails, OCR outputs, and transcoded versions must inherit tenant, source file/version, and appropriate access restrictions. Processing workers must not turn outputs into public URLs by default.

If multiple file records share bytes due to deduplication, each file record still retains separate business permissions. Knowing a checksum or possessing a copy with identical content does not prove a user is entitled to claim someone else's file record.

Avoid endpoints that allow "claiming blob ownership by hash" without proving legitimate rights. Cross-tenant deduplication must also evaluate existence leakage via response timing, storage quotas, or duplicate notices. Physical byte sharing must never imply shared permissions or deleting a blob while references remain.

## 12. Detach, Deletion, and Garbage Collection Must Preserve Ownership

### 12.1. Removing a Link Does Not Automatically Restore Uploader Rights

A subtle flaw is setting `parent_id = NULL` on detach and then allowing any parentless file to be viewed by `uploaded_by`. A file that belonged to a restricted record could revert to the uploader's account after they no longer have permission.

Distinguish between:

- **Draft files never accepted:** permissions scoped to the upload session or draft workspace.
- **Files accepted by the organization:** detaching does not turn them back into personal files.
- **Documents with approval history or retention requirements:** removing from the current UI does not erase historical management obligations.

Acceptance state or a persistent managing entity may be stored independently of the parent. If returning a file to draft is allowed, make it an explicit authorized action that increments the epoch and checks the recipient.

### 12.2. Logical and Physical Deletion

A safe deletion workflow:

1. Check delete permission on the file and current context.
2. Check parent, approved versions, historical references, retention, and holds.
3. Within a transaction, transition to `DELETION_PENDING`, increment epoch, disable new serving, and write an outbox record.
4. Worker deletes the exact server-managed object/version.
5. Record deletion outcome, settle storage quota per policy, and retain necessary audit/tombstone records.
6. Reconciliation handles failed or indeterminate deletions.

Once a transition to `DELETION_PENDING` is committed, attach/transfer operations must not use that file. If restore is supported, coordinate with workers so metadata is not restored pointing to bytes about to be deleted.

Storage and DB typically do not share a single transaction. Do not mark deletion complete solely because a message was sent. Workers must retry safely, match the exact version, and avoid deleting an object belonging to a newer version.

For shared blobs, delete physically only when no valid references remain via an atomic coordination mechanism. A `SELECT count(*) = 0` followed by deletion can race with a new link. Use a state blocking new references, locks/ledgers, or an equivalent mechanism.

### 12.3. Collecting Abandoned Uploads

Unattached files are not automatically garbage ready for immediate deletion. An upload might be completing or awaiting scanning.

A garbage collector must use state and expiration, for example:

```text
select expired session
-> conditionally transition to non-completable state
-> verify object is not an already-accepted version
-> delete exact staging object/session
-> release reservation exactly once
```

If completion wins the race before the state transition, GC must not delete the accepted file. If GC wins, completion must fail and require re-uploading. Grace periods reduce contention but do not replace atomic checks.

Quota for draft uploads also needs per-actor and per-tenant limits. Counting only attached files allows users to create many unlinked uploads to consume storage without using quota.

## 13. Transactions, Idempotency, and Concurrency Control

### 13.1. Changes That Must Share a Transaction

| Business Operation | Changes That Must Be Consistent |
|---|---|
| Create upload session | Draft file, session, quota reservation, and idempotency record |
| Attach | Parent relationship, attached content version, version/epoch, and audit/outbox |
| Transfer | Source-target update, transfer request state, affected grants/sessions, and audit/outbox |
| Delete request | Serving-blocked state, lifecycle conditions, epoch, and deletion event |
| Receive scan result | Exact file/version/scan run and conditional state transition |

If side effects go through a queue, write to an outbox in the business transaction and relay later. Consumers must tolerate duplicate messages. Do not update the DB and simply hope subsequent message publishing always succeeds.

Do not hold transactions open during upload, virus scanning, or file streaming. Long-running work runs outside; short transactions decide state and links.

### 13.2. Idempotency Bound to a Specific Intent

Keys may be scoped as:

```text
UNIQUE (tenant_id, actor_id, operation, idempotency_key)
```

Store a hash of the canonicalized request and the business result. For transfers, the hash includes file, source, target, version, and expected epoch.

- Same key and same payload: do not create additional links, transfers, or reservations.
- Same key but different target or different file: return conflict.
- Concurrent requests: unique constraint or atomic mechanism determines one outcome.
- Replay after actor loses permission: do not use the stored result to leak metadata or re-grant access; evaluate current permissions before returning results.
- Request with a new key: still subject to exclusivity, state, and quota invariants.

Do not store a "succeeded" key before the business change commits. Conversely, if the DB commits but the client loses the response, a retry must recognize the existing effect.

Idempotency never bypasses ownership checks. Repeating an unauthorized operation remains an unauthorized operation.

### 13.3. Race Conditions Require Defined Outcomes

| Competing Operations | Required Guardrail |
|---|---|
| Attach F1 to R101 and R202 | File lock or CAS on null parent/version; only one primary link |
| Submit record for approval and replace file | Jointly protect parent state/version; approved manifest cannot be silently altered |
| Transfer and replace | Verify ownership epoch, file version, and current permissions |
| Delete and attach | Shared lock/state; files pending deletion accept no new links |
| GC and complete upload | Conditional session state transition |
| Download and transfer | Define permission evaluation point and validity window of issued download capabilities |

In particular, "check owner then UPDATE" is a TOCTOU flaw if the owner can change between the two steps. Checks and updates must be coupled via locks, versions, or conditional update predicates.

Locking a file row does not lock memberships in another service, and DB locks do not sever an already-issued direct download URL. When strict revocation is required, coordinate the policy evaluator, relationship store, and byte server, and document limits for in-flight requests.

## 14. Auditing to Explain Who Controlled the File

Useful events include:

- `UPLOAD_SESSION_CREATED`, `UPLOAD_COMPLETED`, `FILE_ACCEPTED`, `FILE_QUARANTINED`.
- `FILE_ATTACHED`, `FILE_DETACHED`, `FILE_VERSION_REPLACED`.
- `FILE_TRANSFER_REQUESTED`, `FILE_TRANSFER_APPROVED`, `FILE_TRANSFERRED`.
- `FILE_GRANT_CREATED`, `FILE_GRANT_REVOKED`, `FILE_ACCESS_DENIED`.
- `FILE_DELETION_REQUESTED`, `FILE_STORAGE_DELETED`.

Each event should record tenant, actor, service actor if any, file/version, involved source-target, before/after epoch, reason code, request/correlation ID, and timestamp.

Do not log access tokens, signed URLs, or invoice contents. Filenames and parent names can also be sensitive; log only when needed and protect audit read access.

Auditing answers: "Who uploaded F1?", "Who authorized putting F1 into R202?", "Who approved version V3?", and "Why could this account read after a group transfer?" These four questions can have four different actors; do not collapse them all into `ownerId`.

Monitor abuse patterns such as repeated attempts to attach out-of-scope files, attempts to read cross-tenant files, toggling files back and forth between two parents, or creating abandoned uploads to exhaust quota. Avoid returning detailed errors to clients that reveal a document's existence; full details can reside in role-restricted internal audit logs.

## 15. Testing Logic Attack Scenarios

Do not merely assert that the API returns 403 or 409. Inspect DB relationships, content versions, grants, download capabilities, quotas, and committed side effects.

| Scenario | Setup | Expected Outcome |
|---|---|---|
| Spoof owner on create | Send `ownerId`, `uploadedBy`, `tenantId` outside allowed DTO | Server does not accept these values as authority |
| Same-tenant IDOR | Lan requests download of file from out-of-scope record | Returns neither content nor sensitive metadata |
| Cross-tenant access | Tenant B actor calls A's file ID | Cannot read, edit, attach, or transfer |
| Spoofed URL relationship | Place R101's F1 inside URL containing R202 | Relationship check fails |
| Unauthorized attach after read | User with only read access to F1 attaches F1 to their own managed record | No new sharing path created |
| Hijack upload session | Another user completes Lan's session | File not accepted and ownership unchanged |
| Swap storage key | Complete using a key not belonging to session | Foreign object not accepted |
| Overwrite after scan | Re-upload to staging after a version was scanned | Served content remains the verified immutable version |
| Bypass inspection | Client sets file `AVAILABLE` | Cannot bypass state machine |
| Stale callback | Send scan result after file is pending deletion | Does not resurrect file |
| Concurrent attach | Two actors attach F1 to two records simultaneously | Only one valid primary parent |
| Edit after approval | Replace file content after record is submitted for approval | Approved manifest remains unchanged |
| Version mismatch transfer | File or epoch changes after transfer approval | Old approval cannot execute |
| Self-transfer | Actor lacks source permission but has target permission | Cannot hijack file |
| Replay transfer | Resend same key after commit | Does not increment epoch or apply transfer twice |
| Change payload under old key | Same key but different target parent | Conflict, previous result preserved |
| Uploader leaves org | Lock Lan after record is accepted | Lan cannot download; document is neither deleted nor misassigned |
| Detach recreates old rights | Detach org file and try downloading as old uploader | Does not restore personal access |
| Delete vs attach race | Two operations simultaneously modify F1 | No committed link points to a file marked for deletion |
| GC vs complete race | Pause two processes at session check point | Only one state transition wins; accepted file is not deleted |
| Grant after transfer | Use grant carrying old epoch | Behaves per revocation policy, no unintended inheritance |
| Issued URL | Download using old URL after owner change | Behaves within defined validity window |
| Preview/OCR | User blocked from original file calls thumbnail or OCR endpoint | Also blocked per source/version |
| Dedup by hash | Know hash of another tenant's file and request claim | Ownership or metadata not granted |
| Delete shared blob | Delete one file record while blob is used by another record | Bytes with valid references are not deleted |

For race conditions, use test harness barriers/latches to control timing rather than relying on random sleeps. Exclusive attach test example:

```text
Given:
  F1 AVAILABLE, no parent, version = 7
  actor A permitted to attach F1 to R101
  actor B permitted to attach F1 to R202

When:
  A and B concurrently send attach with expected version = 7

Then:
  only one transaction succeeds
  F1 has exactly one primary parent
  version and ownership epoch increment properly for the committed change
  only the attach event matching the winning result exists
  losing request leaks no additional data about the winning parent
```

Add failure tests: lost response after commit, duplicate callback delivery from broker, policy service timeout, and unconfirmed storage deletion. When authorization cannot be determined, the system must not default to allowing completion.

## 16. Common Design Pitfalls

| Practice | Why It Is Dangerous | Fix |
|---|---|---|
| `uploadedBy == currentUser` as the entire policy | Ignores record, tenant, state, and relationship changes | Authorize by action and current context |
| Edit permission on parent allows attaching any file | Turns attach into an unauthorized read or copy channel | Check permissions on file, parent, and link |
| Skipping checks because file ID is a UUID | IDs can leak through other channels | Enforce object-level authorization on every access path |
| Letting clients edit `ownerId` via entity binding | Mass assignment causes ownership takeover | DTO allowlist and dedicated transfer workflows |
| Storing only file ID in approval | Content can change after approval | Pin exact version or immutable manifest |
| Transferring rights by updating one column | Old grants, caches, and sessions remain active | Increment epoch and handle related access capabilities |
| Detach automatically returns file to uploader | Unauthorized user regains access to document | Separate provenance from current managing entity |
| Changing storage ACLs is sufficient | Fails to protect business relationships at the API | Application policy and storage jointly enforce boundaries |
| Deleting object inside an uncommitted DB request | Rollback leaves metadata pointing to missing bytes | Commit durable deletion decision, then execute with retry |
| Using checksums to grant ownership | Hash does not prove rights over a resource | Grant rights based on verified identity and valid relationships |

## 17. Applied Exercise

Design file management for a recruitment record system with these requirements:

- Candidates upload CVs only to applications they are permitted to submit.
- Recruiters can read within the scope of their assigned positions.
- Interviewers can only read versions explicitly shared for the interview.
- Transferring an application to another recruiting team does not change the uploader.
- Old files included in an evaluation decision must not have their bytes replaced.
- No default sharing between two tenants.

Build:

1. A table distinguishing uploader, managing entity, parent, and shared recipients.
2. Invariants and an action matrix for upload, complete, attach, read, replace, transfer, and delete.
3. A data model with tenant constraints, content versions, and ownership epoch.
4. State machines and transactions for attach/transfer, including handling old approvals.
5. At least eight test scenarios, including races between transfer vs. replace and GC vs. complete.

When self-evaluating, assume a user knows every file ID but only has valid permissions on one application. The design must still preserve ownership and the defined access scope.

## 18. Key Takeaways

File ownership is a server-managed business relationship. It is not determined solely by the uploader, path name, object metadata, or the service account holding the bytes.

Reading, attaching, sharing, replacing versions, transferring, and deleting are distinct actions. Each action must evaluate tenant, parent, content version, state, and current permissions. Related changes must stay consistent via transactions, versioning, and appropriate idempotency mechanisms.

A design that protects ownership must withstand both happy paths and failure/attack paths: client-modified IDs, skipped steps, repeated requests, stale worker results, permission changes, and concurrent operations.
