# Deletion consequence — Consequences of data deletion

## 1. Data deletion is a business state change

A user requests account deletion. The system deletes the `user` row, yet a reward payout is still pending, another staff member still holds a profile download URL, and the queue still contains an address-update event. Later, a consumer processes the stale event and recreates the profile, or the payout flow loses its deduplication key and pays out again.

The issue is not merely whether the delete statement succeeds or fails. **Deletion consequence** covers the effects of deletion on related data, permissions, business states, in-flight obligations, and subsequent system operations. A safe deletion flow must determine beforehand what must disappear, what must be decoupled or altered, what is retained under policy, and how to prove actual results.

This lesson belongs to the **Privacy Rules** chapter, module `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`. The focus is on business invariants, state machines, object-level authorization, transactions, idempotency, and logic abuse testing in deletion flows. The states and policies below are illustrative technical models; scope, retention/deletion bases, and durations must be defined for the real system.

After this lesson, you should be able to:

- Assess impacts before deleting a subject or resource.
- Preserve financial, permission, approval, and deduplication rules while reducing personal data.
- Design deletion workflows with versions, irreversible boundaries, and per-source results.
- Prevent concurrent requests, stale events, and backup restores from bringing data back.
- Distinguish between request received, active data processed, and full committed scope completed.

Running example: account **U-42** has reward **R-204**, support case **C-17**, verification photos, and copies in search indexes, caches, queues, and backups. Request **D-81** must plan for each group rather than deleting a single table.

## 2. Operations often lumped together as “deletion”

| Operation | Primary effect | Consequences to check |
| --- | --- | --- |
| Deactivation / soft delete | Marks inactive or hides from some flows | Data still exists; APIs, exports, and background jobs may still access it |
| Hard delete | Removes record or object from active store | Does not automatically handle all replicas, versions, logs, or backups |
| Redaction | Removes or replaces specific fields | Remaining content may still identify or disclose the subject |
| Unlinking / decoupling | Removes link between personal profile and business record | Business record still needs clear semantics; other links may remain |
| Pseudonymization | Replaces identifier with token/reference | Not automatically anonymous; mapping or auxiliary data can re-link |
| Tombstone | Keeps minimal marker that an identifier/version was deleted | May be needed to block replays; the marker itself needs purpose and retention |
| Encryption key deletion | Renders data undecipherable within key scope | Meaningful only if no plaintext or recoverable key copies remain, and key scope fits |

Never treat `deleted_at != null` as proof that data has been removed everywhere. Conversely, never assume every data relationship must cascade simply because a user requested profile deletion.

If the system uses versioned object storage, understand deletion semantics. For example, in an S3 bucket with versioning enabled, a `DELETE` without specifying a version typically creates a delete marker and does not permanently remove existing versions. See [Amazon S3 — Deleting object versions](https://docs.aws.amazon.com/AmazonS3/latest/userguide/DeletingObjectVersions.html). This is a concrete example of the difference between “invisible via default read paths” and “having processed data versions within deletion scope.”

## 3. Invariants to preserve throughout deletion flows

| Code | Invariant | Scenario to prevent |
| --- | --- | --- |
| D1 | Requester has permission on the exact subject, tenant, and resource type | Changing `subjectId` to delete someone else's data |
| D2 | Scope is server-determined, not arbitrary path lists from clients | Supplying another tenant's object storage prefix in a delete request |
| D3 | Deleting personal data does not erase obligations or corrupt ledgers | Losing refund records, allowing a transaction to be refunded twice |
| D4 | Approvals and ownership remain meaningful after a user leaves | Deleting an approver causes workflow to assume no approval needed |
| D5 | Write paths coordinate with deletion status and generation | Old event recreates deleted profile |
| D6 | Retries only continue the same valid job | Resubmitting D-81 causes two ownership transfers or two compensations |
| D7 | Irreversible effects have explicit boundaries and evidence | Accepting cancellation after data is deleted and claiming full restore |
| D8 | Outcomes accurately reflect each source and exception | Reporting “all deleted” while backups or providers remain unhandled |
| D9 | Audits and markers retain only necessary data within permitted scope | Copying full personal profile into logs to prove deletion |
| D10 | Restores and replays do not bring old data back into service | Restoring backup and skipping deletions completed after backup timestamp |

These invariants are not a reason to retain all data indefinitely. Business records, references, and retention periods must be designed to keep only what is necessary instead of relying long-term on full personal profiles.

## 4. Mapping consequences before execution

### 4.1. One subject has many types of relationships

Do not just search for tables with a `user_id` column. Identify data owned by the subject, data about the subject, shared data, and business records that merely reference them.

| Data group for U-42 | Question to answer | Illustrative handling |
| --- | --- | --- |
| Profile, address, avatar | Is there any permitted purpose to keep any field? | Delete or redact per field and source |
| Sessions, refresh tokens, API keys | Can reads/writes continue after request execution? | Revoke and verify validity under actual auth mechanisms |
| R-204 and ledger | What state is funds in; where is the deduplication key? | Handle operation per rules; minimize retained personal info |
| C-17 and evidence | Which parts belong to U-42 vs. others? | Handle by field/scope; separate access permissions |
| Shared workspace | Is U-42 the sole owner? | Transfer ownership or handle workspace lifecycle per policy |
| Open approvals | Who may proceed; are old decisions still valid? | Cancel/reassign tasks or re-evaluate with audit |
| Search, cache, export files | Are copies or URLs still readable? | Delete/invalidate, block read paths, verify outcomes |
| Events, logs, backups, data recipients | Where do copies exist, who handles them, what durations? | Per-source jobs with clear status and accountability |

Delaying processing of one document class does not mean keeping every field in the profile intact. Where data is retained under an applicable basis, specify exact data types, purpose, authorized readers, and review/deletion timing. A note reading “security” does not automatically turn the whole profile into an exception.

### 4.2. Cascades execute only configured relationships

`ON DELETE CASCADE`, `RESTRICT`, `NO ACTION`, or `SET NULL` express different data relationship choices. They do not inherently understand business consequences. [PostgreSQL — Foreign Keys](https://www.postgresql.org/docs/current/ddl-constraints.html#DDL-CONSTRAINTS-FK) describes these behaviors; choose them based on each relationship's semantics.

Cascading can make sense for data wholly dependent on a resource, yet is dangerous if it sweeps away ledgers, approval histories, or shared data needing dedicated handling. `SET NULL` can also erase ownership trails or unique constraints if prior logic depended on that link.

Inspect cascades across databases, ORMs, triggers, background jobs, and event consumers. Keeping foreign keys intact proves only part of referential integrity; it does not prove financial, permission, or privacy invariants held.

## 5. Preserving business invariants after data disappears

### 5.1. Funds, rewards, and idempotency

R-204 is being paid out when U-42's deletion request arrives. Do not delete the reward or receipt just to clear a foreign-key error on account deletion. First determine whether the operation was accepted, whether it can be canceled, whether its outcome is known, and which system is authoritative to answer.

If the payout committed yet the response was lost, deleting the account does not turn that operation into never having happened. Reconcile using the old operation ID; never issue a new payout or auto-refund as a side effect of profile deletion.

Duplicate-reward prevention keys should bind to the appropriate business eligibility/entitlement rather than relying entirely on a deletable profile row. Retained records must be assessed for personal data and retention; a random ID can still re-link to a subject via other sources.

If the rule is “one per person,” deleting an account and re-registering raises identity and data-retention questions. You cannot promise to erase all traces while silently keeping device fingerprints or email hashes forever to enforce that rule. Clarify what minimal data is permitted to be kept, for how long, and the limits of abuse prevention; if necessary data is no longer retained, redesign the corresponding business condition.

Deleting a coupon or coupon-usage link must also not restore consumed promotional turns. Deduplication records need appropriate independent lifecycles without becoming out-of-purpose personal profile archives.

### 5.2. Permissions and approvals

If U-42 is a workspace's sole owner, an explicit ownership transfer or workspace termination flow is needed. The new owner must be eligible; clients cannot send an arbitrary `newOwnerId` and gain ownership. Sole-owner checks and membership changes must withstand concurrent requests.

If U-42 previously approved an action, deleting their profile must not turn the approval into “no check needed.” Decision records must preserve policy-defined meaning: scope, version, timestamp, and required authority level. Display details no longer needed may be redacted; never rewrite history to claim someone else approved it.

For tasks awaiting U-42's approval, cancellation, reassignment, or fresh approval may be required. Reassigning a task does not count as completing the approval step. All changes must go through state machines and object-level permissions.

### 5.3. Historical figures and shared data

A confirmed invoice or order must retain its historical meaning as designed. Deleting a profile, product, or pricing plan must not cause the system to recalculate past amounts using current prices or turn missing prices into `0`. Business snapshots must be separated from deletable personal data, with explicitly defined retained fields.

Shared documents or conversations may contain multiple people's information. Deleting the entire resource because one person asked can destroy others' data; conversely, renaming the sender may leave personal information inside content and files. Evaluate ownership, content, and processing scope rather than applying one blanket cascade rule to every data type.

## 6. State machine and irreversible boundaries

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> VERIFIED: Verify identity and scope
    VERIFIED --> PLANNED: Assess consequences and build plan
    PLANNED --> READY: Conditions and required approvals met
    READY --> RUNNING: Accept execution of current plan
    RUNNING --> VERIFYING: Complete executable tasks
    RUNNING --> NEEDS_ACTION: Error or conditions changed
    NEEDS_ACTION --> RUNNING: Resume permitted remaining work
    VERIFYING --> TRACKING_DEFERRED: Sources pending per plan
    TRACKING_DEFERRED --> VERIFYING: New results and evidence arrive
    VERIFYING --> COMPLETED: Scope and allowed exceptions verified
    REQUESTED --> CANCELLED: Valid cancellation before execution
    READY --> CANCELLED: Cancellation wins race with start step
    CANCELLED --> [*]
    COMPLETED --> [*]
```

This diagram is an illustrative model; additional transitions such as canceling in `VERIFIED` or `PLANNED` must still be specified and enforced server-side. Never let clients set `state=COMPLETED`, mark verification complete, or skip consequence assessment.

Before starting, re-confirming an irreversible plan may be required per product policy. Confirmation must bind to exact subject, scope, plan version, and expiration; if the plan changes materially, old confirmations do not apply to the new version.

Once an irreversible task has executed, canceling the request cannot restore deleted data. The system must accurately report state and ability to halt remaining tasks. Never use workflow rollbacks to copy profiles back from snapshots after deletion has been confirmed.

`NEEDS_ACTION` must have a reason, accountable owner, and follow-up time. An issue at one source does not authorize keeping all other sources indefinitely. Safe independent parts can proceed while unresolved parts are tracked.

`COMPLETED` means the committed scope has been processed and retention exceptions have been declared and verified per policy. It does not mean every related bit vanished if exceptions exist. If backups or data recipients are still pending within committed scope, report that status separately and keep tracking rather than declaring total deletion.

## 7. Plans, manifests, and generations

```text
DeletionRequest
  requestId, tenantId, subjectId, subjectGeneration
  requesterSubjectId, verifiedAuthorityReference
  scopeVersion, policyVersion
  state, version, createdAt

DeletionPlan
  planId, planVersion, requestId
  dataInventoryVersion, consequenceAssessmentVersion
  confirmedScopeDigest
  approvalReferences
  deletionEpoch, irreversibleStartedAt
  tasks, retainedItems, deferredItems

DeletionTask
  taskId, planId, planVersion
  dataOwnerService, dataCategory, targetReference
  action, expectedGeneration, expectedResourceVersion
  operationId, state, attemptCount
  lastErrorCategory, resultReference, verifiedAt
```

`subjectId` is a stable internal identifier, not a changeable or reusable email. `subjectGeneration` distinguishes lifecycles that might share an external identifier. `deletionEpoch` or an equivalent fencing token identifies commands belonging to the current execution run.

If the same email is legitimately re-registered, the new account must receive a new identity/generation under the model. Events, URLs, jobs, and deletion commands from old U-42 must not apply to the new account simply because the email matches.

Manifests should describe data sources, action types, states, and outcome evidence without copying all to-be-deleted data into the manifest itself. Retained items need field scope, purpose, access permissions, and policy retention/references; deferred items need owners and completion criteria.

`confirmedScopeDigest` helps detect changes in plan content, yet does not prove authorization or approval. The server must read the stored plan and verify against principal, version, and valid confirmation proofs. Never accept client-supplied path lists, SQL statements, or bucket prefixes for direct execution.

A task carries a stable operation ID across retries. If a plan changes, create new tasks only for genuinely new work and preserve links to prior results; do not replay all tasks as if nothing had been deleted.

## 8. Accepting execution with transactions and idempotency

### 8.1. Checking permissions per operation

Submitting requests, confirming plans, starting deletion, canceling, reading progress, and support actions are distinct permissions. The server checks exact tenant, subject, and scope at each endpoint. An unguessable UUID or email link does not grant deletion rights by itself.

Where step-up authentication is needed, authentication proof must bind to the action and scope per design. Changing `subjectId`, plan, or scope must not reuse a confirmation meant for another target. Support staff also require explicit permissions; `admin=true` or `force=true` in the body creates no exception.

When U-42's login sessions are revoked, a separate request-tracking channel may be needed: a constrained capability or verified support session permitted only to view appropriate status for D-81. This channel must never restore account rights or return deleted profile data.

### 8.2. Recording start milestone, not pretending completion

Java pseudocode below illustrates accepting execution inside an orchestrating DB. Classes and repositories express contracts, not complete framework code:

```java
StartReceipt beginDeletion(Principal actor, StartDeletion command) {
    AuthorizedScope scope = access.resolveDeletionScope(actor, command.tenantId());
    ReceiptKey key = receiptKey(scope, actor, "BEGIN_DELETION", command.key());
    String requestHash = canonicalHash(command);

    return transactions.required(() -> {
        SubjectLifecycle subject = lifecycles.lockByTenantAndId(
            scope.tenantId(), command.subjectId()
        );
        DeletionRequest request = requests.lockByTenantAndId(
            scope.tenantId(), command.requestId()
        );
        request.requireSameSubject(subject.id(), subject.generation());
        access.requireCanExecuteDeletion(actor, subject, request);

        StoredReceipt previous = receipts.find(key);
        if (previous != null) {
            previous.requireSameRequestHash(requestHash);
            access.requireCanReadDeletionReceipt(actor, request, previous);
            return previous.result();
        }

        request.requireState(READY);
        request.requireVersion(command.expectedRequestVersion());
        subject.requireVersion(command.expectedSubjectVersion());

        DeletionPlan plan = plans.loadCurrentFor(request.id());
        plan.requireVersion(command.expectedPlanVersion());
        policy.requireExecutable(actor, subject, request, plan);
        confirmations.requireValidIfRequired(actor, plan);

        long epoch = subject.beginErasure(); // Increments version and sets orchestration epoch
        request.markRunning(plan.id(), epoch);
        plans.recordAcceptedExecution(plan.id(), plan.version(), epoch);
        lifecycles.save(subject);
        requests.save(request);

        audit.appendDeletionAccepted(actor, request, plan, epoch);
        outbox.appendPrepareDeletion(request.id(), plan.id(), epoch);
        StartReceipt result = StartReceipt.accepted(request.id(), plan.id(), epoch);
        receipts.insertUnique(key, requestHash, result);
        return result;
    });
}
```

The transaction commits the start milestone, audit, receipt, and outbox together. It does not prove sources have deleted data yet. If rolled back before commit, none of these records may persist partially and no commands may be emitted outside the transaction.

Receipt keys must be scoped by tenant, subject, and operation type while storing a hash of meaningful content, including route IDs. Same key with different content is rejected. Using a new key remains subject to state/version checks and single-valid-execution constraints for that request/subject lifecycle.

If two transactions race on a receipt key, the unique constraint must roll back the losing transaction before the server reads the prior result. Never catch a unique error and proceed to commit remaining changes. Retries must also hold read permission at retry time; idempotency does not replace authentication.

### 8.3. Per-service boundaries are needed

The transaction above does not span file storage, other services' databases, or external providers. The coordinator must track durable tasks, redeliver safely, and reconcile outcomes. Outboxes can deliver duplicate events, so workers must verify task, operation ID, plan version, and epoch before executing.

Before a task mutates data, verify the target belongs to the right tenant, subject/generation, and current scope. Never issue “delete everything under email prefix” if prefixes can collide, be reused, or hold others' resources.

Completed tasks return the prior operation's result on authorized retries. Nonexistent resources may be an appropriate idempotent result if target and task semantics match; never turn arbitrary `not found`, permission, or connectivity errors into proof of successful deletion.

If a remote command might have executed yet its response was lost, record `UNKNOWN` and query/reconcile using the same operation ID or exact target reference. Never create a broader-scoped command to “clean up just in case.”

## 9. Blocking concurrent writes and preventing data resurrection

### 9.1. Setting write fences before cleaning data

Profile updates, uploads, exports, permission grants, and background jobs all need to know the subject is in a deletion lifecycle. Blocking the UI or logging out alone does not stop service accounts and consumers from continuing writes.

An illustrative protocol:

1. Coordinator accepts plan and creates a new epoch.
2. Each data-owning service installs a durable guard/fence for the exact subject and generation.
3. Services check in-flight operations, canceling or completing/reconciling them per rules; confirm the point after which old writes are no longer accepted.
4. Coordinator advances dependent tasks only after corresponding sources satisfy preparation conditions.
5. Workers delete/redact per manifest, process copies, and collect results.
6. Verification step re-checks scope, read paths, and ability to recreate data.

Changing lifecycle in a central DB does not instantaneously lock every other DB. During fence propagation, operations can still commit; the plan must handle that data and report fence completion only once sources actually confirm. A stale `ACTIVE` status cache is no basis to continue writes indefinitely.

For running transactions, checking lifecycle only at request start may be insufficient. Data-owning services must check generation/epoch or equivalent conditions at the point of write acceptance, coordinating with their own transactions. If checks happen in another service before writing to a local DB, address the race window between the two steps.

### 9.2. Permission revocation with real semantics

Deleting refresh tokens does not automatically invalidate already-issued access tokens immediately. Depending on mechanism, online revocation/version checks, authorization state updates, token lifetimes, or a combination may be required. Define latency and check paths, especially for sensitive operations.

Shared URLs, pre-signed URLs, CDN caches, and export sessions also have separate lifecycles. Plans must state actual revocation, expiration, or origin-blocking capabilities; never promise that a DB delete revokes every issued URL. Data already downloaded by someone else does not disappear because the server deleted the original.

### 9.3. Stale events, retries, and re-registered accounts

An old `ProfileUpdated` event must not make a consumer `upsert` U-42's profile after deletion. Consumers must inspect subject lifecycle identity, deletion marker/epoch, and recreation authority. Invalid events can be dropped or routed separately with minimal metadata instead of copying personal payloads into an unretained dead-letter queue.

Tombstones or suppression records prevent recreation, yet must be kept in scope and duration sufficient for supported replay/backup contracts. If markers are purged while sources can still emit old events, another mechanism is needed to block out-of-scope replays rather than assuming old payloads belong to a new subject.

New registrations using the same email must not inherit deletion jobs, tokens, ownership rights, or events of the old account. Using email as the join key for every consumer creates risks of both mistakenly deleting the new user and leaking the old user's data.

### 9.4. Continuing forward instead of reviving deleted data

A distributed workflow might finish deleting the profile before deleting the search index. Recovery usually means retrying the missing step or adjusting the permitted plan, not restoring the profile to “roll back the saga.”

If another business change needs compensation, such as a wrong ownership transfer, it requires an authorized separate action checking invariants. Never use generic compensation to pull back copies of profiles committed for deletion. Any plan adjustment must preserve history of executed steps and never pretend all operations remain reversible.

## 10. Copies, backups, and sources outside the primary DB

### 10.1. Search, caches, exports, and logs

Deleting in primary stores must trigger handling of read replicas such as search indexes, caches, materialized views, and export files. Cache invalidation is a distinct task; cache misses must never reload data from replicas or sources that have not applied deletion state.

A lagging replica can return data the primary deleted. Verification steps must rely on sync contracts, checkpoints, or safety conditions across read paths rather than running one `SELECT` on primary and declaring done.

Logs, tracing, event payloads, and dead-letter queues can contain unexpected copies. Minimize personal data at producer design, using authorized references and proper retention. An append-only event store design does not grant rights to keep all personal payloads forever; choose data minimization, redaction, encryption, or payload separation suited to the architecture.

Export files exist as distinct objects requiring owners, TTL/deletion workflows, and link controls. Cleaning indexes only removes search discovery, not necessarily directly downloadable files or versions.

### 10.2. Backups need a separate plan

A backup can span multiple subjects and timestamps. Selective modification capability depends on storage systems, formats, and backup protections; never assume individual rows can be deleted in every snapshot.

Plans must identify in-scope backups, usage rights while waiting, expiration and disposal mechanisms, progress tracking, and restore handling. If the approved approach is waiting out backup lifecycles, requesters must be accurately informed of that remainder; “scheduled” is not “physically deleted.”

A business-safe restore needs steps such as:

1. Restore into an environment closed to users and without side-effect-emitting jobs running.
2. Load authoritative deletion/marker catalog and policies, including requests newer than the backup point.
3. Re-apply required deletion/redaction/suppression changes for exact subjects and generations.
4. Rebuild or sync copies from processed state, not from unfiltered old data.
5. Verify permissions, read paths, event replays, and checkpoints before reopening service.

If the deletion catalog itself is restored from the same old backup, requests created after that point may be lost. A way to restore the latest coordination source and prove full-scope reconciliation is needed before serving data again. This catalog may also hold sensitive or subject-linkable data, requiring dedicated minimization and protection.

### 10.3. External services and key deletion

For data recipients or external providers, distinguish request sent, acknowledged, and processed per contract. Timeouts do not prove deletion; receipt acknowledgments are not completion proof either. Track exceptions, appropriate retries, and reconcilable outcomes.

Encryption key deletion can be part of the design, yet only when key scope and key copies are controlled. Keys shared across many users may not permit isolating U-42; plaintext in caches/logs/exports or keys recoverable from backups alter conclusions. Business metadata and relationships may also remain identifiable even when payloads are undecryptable.

Never equate “lost a key in current DB” with proof that all data copies are inaccessible. Conclusions must rest on key design, copy sources, and defined data-handling criteria.

## 11. Completion evidence and minimal auditing

### 11.1. Verifying per source

Each task requires concrete outcomes such as exact object/version deleted, specified fields redacted, permissions revoked, or justified retention exception recorded. These outcomes differ and must not be collapsed into a single `success=true` flag.

Verification should check targets from an authoritative manifest with matching tenant and generation. Never sweep-delete by email to “catch remaining copies” if the email could be reused or shared resources exist. Verification queries themselves must also have proper permissions, data limits, and scope.

For D-81, a report might state:

| Item | Illustrative outcome |
| --- | --- |
| Old U-42 profile and photos | Processed and checked across sources/versions in manifest |
| Search and caches | Synced to verification checkpoint; stale profile not served |
| Sessions and permissions | Processed per declared scope and revocation semantics |
| R-204 ledger | Minimal business fields retained under approved policy; read access restricted |
| In-scope backups | Tracked toward disposal criteria; not yet declared complete |
| One unresponsive data recipient | Outcome unknown; accountable owner and follow-up reconciliation assigned |

The system can report that serving data within the verified scope is complete while keeping the request tracking deferred items. Never force users to infer every copy is gone from a generic “account does not exist” notice.

### 11.2. Audits must not become profile copies

Audits may contain request/plan/task/operation IDs, tenant, executing actor, version/epoch, action type, timestamp, outcome, and evidence references. Never copy addresses, ID documents, photos, tokens, or full pre-deletion records into logs “for reconciliation.”

Hashes or IDs can still be linkable data; evaluate them against purpose and real cross-reference sources. A dataset hash or job-generated certificate only aids traceability; it does not prove no copies exist elsewhere.

Executors must not edit audits to hide failed tasks. Viewing rights, editing retention policies, confirming exceptions, and inspecting evidence must be separated by impact level. Reports shown to requesters must display only what they are authorized to see, never exposing others' data in shared workspaces or cases.

Metrics to track include task age, `UNKNOWN` counts, per-source latency, overdue retention reviews, unreconciled restores, and post-deletion data resurrection incidents. Count of requests marked complete alone does not prove deletion quality.

## 12. Logic attack scenario testing

The cases below are test specifications for test environments with synthetic data. Check final states and invariants, not merely API success returns.

| Scenario | Outcome to observe |
| --- | --- |
| A alters subject/request ID to B's | Cannot read or delete unauthorized data; leaks no details of B |
| Valid tenant paired with another tenant's target | Server rejects cross-scope linkage |
| Client sends arbitrary paths, SQL, or bucket prefixes | Not executed directly; targets come from controlled manifest |
| Body includes `force`, `verified`, `COMPLETED` | Cannot bypass verification, permissions, or state machine |
| Same key and content resent after timeout | Returns same accepted receipt/job without duplicate effects |
| Same key with altered subject or plan | Reports conflict; does not overwrite prior request |
| New key used to restart running request | State/version and workflow constraints block out-of-process execution |
| Deleting sole owner while concurrent request changes membership | Does not leave workspace in invariant-violating permission state |
| Deleting approver while task awaits approval | Task handled per rules; never auto-approved |
| Payout committed yet response lost | Reconciled on same operation; no duplicate payout/refund on profile delete |
| DB/ORM cascade crosses business relations | Does not drop ledgers, entitlements, or shared data outside plan |
| Cancellation races with execution start | Only valid transition wins; never claims deleted parts restored |
| Stale worker holds outdated plan version/epoch | Cannot affect targets with stale execution authority |
| In-flight update request when fence installed | Writes serialized or handled in reconciliation; never missed from scope |
| Consumer receives old update event after deletion | Never upserts profile or dumps payload into uncontrolled store |
| New account reuses same email | Does not inherit old subject's deletion jobs, tokens, or data |
| Remote task completes yet response lost | Tracks `UNKNOWN` then confirms exact target/operation; no blind success |
| Deleting multi-version object | Checks all in-scope versions, not just default GET path |
| Cache/replica lags behind primary | Does not declare serving path complete before committed sync condition |
| Restoring old backup | Applies deletions newer than backup before opening reads or side effects |
| Restore simultaneously loses newer deletion catalog | Restoration workflow detects gap and prevents premature service opening |
| Retained items or backups incomplete | Report accurately shows exceptions/pending items, not full deletion |
| Audit records raw personal payload | Test fails; audit must follow defined minimal schema |

Use barriers or controlled coordination to test races instead of random `sleep` calls. Inject crashes after committing start milestone before outbox emission, after remote effect before saving result, and between independent tasks. The goal is resuming missing work cleanly without resurrecting data or doubling business effects.

Test support paths, bulk operations, and ops jobs as well. Tightly locking public APIs while letting an internal tool delete by email without tenant checks still leaves the exact same invariant exposed.

## 13. Pre-execution checklist for deletion requests

- Have requester authority and exact subject/generation been verified?
- Does the manifest cover primary sources, shared relations, copies, and in-flight jobs?
- Are impacts on funds, entitlements, ownership, and approvals understood?
- Do deletions, redactions, retentions, and deferrals have clear scopes, policies, and accountable owners?
- Do transactions, receipts, outboxes, and operations preserve state across retries/crashes?
- Do services enforce fences, handle stale events, and protect re-registered accounts?
- Do backups/restores and external sources have reconciliation paths rather than blind fire-and-forget delete calls?
- Have outcomes been verified per source, with minimal audits and reporting reflecting actual scope?
