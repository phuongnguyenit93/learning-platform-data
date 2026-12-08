# Import rollback

## 1. What does import rollback protect?

An import feature often takes a CSV or Excel file and creates, updates, or links multiple business objects. Although the input is a single file, the impact can span multiple transactions, multiple database tables, and external services. Therefore, “having an undo button” is not enough to prove an import is safe.

In business logic security, import rollback must protect rules such as:

- Never exposing half of a new price list if policy requires deploying the whole batch together.
- Never allowing a user in tenant A to undo tenant B's data by swapping `jobId`.
- Never letting an undo erase legitimate changes made after the import.
- Never allowing an import to deduct stock, grant permissions, or record transactions multiple times on retries.
- Never treating a `FAILED` job status as proof that all changes have disappeared.
- Never using an undo path to bypass approvals required when modifying data directly.

Running example: an employee imports a price list of 10,000 products for an enterprise. Prices must not be negative, certain discount tiers require approval, and the importer may only edit products within their assigned scope. If row 7,000 fails, the business requirement may be “no prices change.” If the price list has already been published and orders have used those prices, an “undo” request is a separate business operation with its own constraints and potential approval requirements.

The starting point is always defining the **atomic unit**: one row, a group of rows, the entire file, or a published data version. This is a product commitment, not an accidental artifact of batch size.

## 2. Distinguishing rollback, cancellation, and post-commit undo

| Mechanism | Timing | Actual effect | Limitations to state clearly |
|---|---|---|---|
| Transaction rollback | Transaction uncommitted | Cancels changes within that database transaction | Does not undo already-committed transactions or external effects |
| Job cancellation | Job queued or running | Stops the job from proceeding at a controlled boundary | Does not automatically restore already-committed portions |
| Discarding staging data | New data not yet published | Discards candidates not yet used as official data | Safe only if staging has not caused other business effects |
| Compensation undo | Committed data | Executes a new business change to offset the prior change | Can hit conflicts, require retries, or be partially irreversible |
| Backup restoration | Broad operational incident | Restores data per backup scope and point in time | Can lose unrelated legitimate changes; does not replace a job undo API |

Never call a post-commit reverse update a “transaction rollback.” Accurate terminology helps operators understand whether data was rolled back, is being compensated, or still requires manual intervention.

A sent email cannot be recalled via a database rollback. An order finalized at a new price does not automatically re-price when the source price list is restored. The system needs separate models for correction notices, order adjustments, or related compensation workflows.

## 3. Defining invariants and trust boundaries

### 3.1. Rules that must hold before, during, and after import

For the price list example, we can define these invariants:

1. Every object read or written must belong to the authenticated tenant.
2. Every published price must be valid and approved if policy requires.
3. If applying whole-file atomicity, readers observe only the old version or the complete new version.
4. Retrying the same operation produces no additional business effects.
5. Undo overwrites data only when proving current state still satisfies undo conditions.
6. Final job status must reflect committed effects and actual compensation progress.
7. Evidence of the import and undo must remain traceable after business data is restored.

Import permission, cancel request permission, approval permission, and undo permission may differ. Owning a job does not automatically grant permission to restore every object the job touched. Policy may grant undo rights at the job level, but that scope must be explicitly defined and enforced on the server.

### 3.2. Import files are not authoritative sources

Fields such as `tenant_id`, `approved`, `owner_id`, `previous_price`, `rollback_token`, or `job_status` inside the file must never determine access rights, approvals, or restoration payloads.

The server must determine on its own:

- Tenant and actor from the authentication context.
- Permitted target objects via scope-filtered queries.
- Approval bound to the exact content or exact candidate version.
- Pre-change values from trusted data in the database.
- Job status and state transition conditions from system-managed records.

If users are allowed to pass “old prices” to the undo API, an attacker can use that API to set arbitrary prices. Undo then becomes an unauthorized data update path.

### 3.3. Pre-validation does not eliminate apply-time checks

A file can be valid at validation time yet invalid at commit time: permissions were revoked, products were locked, or the active price list changed.

Preview results should bind to normalized content, rule versions, and necessary baseline conditions. At apply time, the server must re-verify mutable conditions. If any baseline condition no longer holds, stop, re-validate, or require re-approval per policy. Never trust a client-sent `validated=true` flag.

## 4. Choosing an appropriate rollback strategy

| Strategy | Best suited when | Required guarantees | Risks to manage |
|---|---|---|---|
| Single transaction for the whole import | Volume and processing time are small enough | All writes commit or roll back together | Long transactions, extended locks, resource contention |
| Staging followed by atomic publish | Large files, versionable data | Publish only a fully validated version | Mixed-version reads, stale approvals, overwriting a newer publish |
| Chunked commit with compensation if needed | Business tolerates intermediate state or has a compensation model | Each chunk has checkpoints, trails, and retryability | Users may observe partial data; compensation can conflict |

If the requirement is “no one sees any new price until the entire file is valid,” committing chunks directly into the live price table does not satisfy that requirement. Eventual compensation cannot erase the window during which users saw or used new prices.

Do not pick a giant transaction just to claim the word “atomic.” Choose a data model and publication boundary matched to processing scale.

## 5. Importing in a single transaction

### 5.1. Transaction boundaries must encompass effects needing atomicity

Conceptual flow:

```text
read and normalize file into size-bounded candidates
validate format, duplicates, and pre-checkable rules

begin transaction
    load job by tenant and jobId; acquire valid processing ownership
    check current permissions and approval for the exact candidate
    check required object states/versions
    apply all rows in the same transaction
    write change log and related outbox in the same transaction
    update job to APPLIED in the same transaction
commit

if transaction fails
    roll back transaction
    after confirming rollback, record failure in a separate transaction
```

This is framework-agnostic pseudocode. When implementing in Java, verify the application's actual transaction boundaries. Never catch a single-row error, ignore it, and let the rest commit if the contract is whole-file all-or-nothing. Errors during flush or commit must also be handled; finishing a loop does not prove data committed.

If writing the failure status sits inside the rolled-back transaction, that record can vanish. Record failures post-rollback in a separate transaction, provided current job state and version allow it. Never overwrite `APPLIED` simply because an old worker reported a late error.

### 5.2. Lost connection after commit is an uncertain outcome

Critical scenario:

1. Database commits successfully.
2. Connection drops before the worker receives acknowledgment.
3. Worker or client treats this as an error and resends the request.

A network error does not prove the transaction rolled back. The system must look up the outcome using the operation identifier and durable state records. If the outcome remains undetermined, hold a reconciliation-required state rather than rushing to rerun the import or marking it “rolled back.”

### 5.3. Savepoints are scoped only to the current transaction

Savepoints can roll back part of an uncommitted transaction, but they cannot undo previously committed chunks. If policy permits skipping failing rows, that is a partial import; clearly report applied counts, rejected counts, and related effects. Never present that policy as a whole-file atomic import.

## 6. Staging and publishing a complete version

For large price lists, separate candidate construction from publication time:

```mermaid
flowchart LR
    A[Received file] --> B[Normalize into staging]
    B --> C[Validate complete candidate]
    C --> D[Approve exact version]
    D --> E[Publish transaction]
    E --> F[New version active]
    B --> G[Discard unpublished candidate]
    C --> G
```

A simple design consists of:

- `price_list_version`: version, tenant, validation status, and content identifier.
- `price_list_item`: per-product price belonging to a version.
- `active_price_list`: pointer to each tenant's active version.

Chunks write into an inactive version. The publish transaction verifies the candidate is complete, approval remains valid, the current version still meets baseline conditions, then switches the pointer and updates job status together.

Illustrative SQL checking and swapping the pointer:

```sql
UPDATE active_price_list
SET version_id = :candidate_version,
    revision = revision + 1
WHERE tenant_id = :trusted_tenant
  AND version_id = :expected_active_version
  AND revision = :expected_revision;
```

If affected row count is not 1, publishing must abort inside the transaction and handle the conflict. Never drop the version condition and retry blindly. Verifying the candidate, permissions, approval, and updating job status also belong to the publish protocol; this SQL snippet merely illustrates preventing an older operation from overwriting a newer change.

Pointer atomicity only matters if read paths use it properly. A pricing request must pin one consistent version throughout its execution. If each query re-reads the pointer, a request can mix old and new prices. Caches, search indexes, and read replicas also need synchronization policies aligned with the publish guarantee.

Before publishing, discarding a candidate usually only requires preventing publication and cleaning up staging per policy. After publishing, switching the pointer back to an older version is a new operation that must check permissions, current version, and dependent changes. It does not automatically alter orders already created under the newer version.

## 7. Chunked imports and compensation-based undo

### 7.1. Do not infer data state from job status

Suppose a job has 10 chunks of 1,000 rows each. Chunks 1 through 6 committed; chunk 7 failed. Data from the first 6 chunks still exists even though the job is marked `FAILED`.

If undoing applied chunks is required, each chunk must persist in the same transaction:

1. The chunk's business changes.
2. Sufficient trail to compensate each change.
3. A checkpoint or ledger confirming the chunk committed.
4. Outbox events produced by the chunk, if any.

If checkpoints are written before changes, workers can skip unapplied data. If checkpoints are written afterward in a separate transaction, workers can reapply an already-committed chunk. Writing them in the same transaction gives both the same fate.

Checkpoints must belong to the exact tenant, job, content version, and normalized chunk. If file content can change across retries, matching chunk numbers alone does not prove it is the same work.

### 7.2. Change logs must be generated server-side

Change records can include:

| Field | Purpose |
|---|---|
| `tenant_id`, `job_id`, `change_id` | Identifies scope and unique identifier of the change |
| `entity_type`, `entity_id`, `operation` | Identifies target object and action type: create, update, or other business operation |
| `before_fields` | Restorable fields captured from trusted pre-change data |
| `after_revision` | Object version immediately after import modified it |
| `sequence_no` or dependencies | Determines compensation order when needed |
| `compensation_status` | Tracks compensation progress to support retries |

It is not necessary to snapshot the entire record if only a few fields change. Store just enough data, minimize sensitive data, and protect change logs from unauthorized edits. For invariants spanning multiple tables, the log must capture the whole group of effects needing compensation, not just a single isolated value.

### 7.3. Do not overwrite newer changes

Suppose an import changes a product price from 100,000 to 80,000 at revision 12. Later, an authorized employee updates the price to 90,000 at revision 13. Undoing with a query filtering only by `product_id` restores 100,000 and wipes out the employee's valid change.

One control is restoring only if the revision is still the revision produced by the import:

```sql
UPDATE product_price
SET amount = :trusted_before_amount,
    revision = revision + 1
WHERE tenant_id = :trusted_tenant
  AND product_id = :product_id
  AND revision = :recorded_after_revision;
```

An affected row count of 0 signals a conflict, a deleted object, or invalid scope conditions. Never remove the revision check just to “force the undo through.” Updating the price and marking the change log compensated must reside in the same transaction.

This mechanism requires every related write path to increment revisions properly. Comparing only current price against post-import price is insufficient: the price could have been changed and set back to the old value while history and dependencies changed.

Object-level revisions may reject even cases where an unrelated field changed. That is a conservative choice. If finer granularity is needed, design field-level conflict rules and verify related invariants; never simply drop version checks.

### 7.4. Creates, deletes, and dependent data

- **Import-created records:** delete only when proving they belong to the job, were not modified outside allowed conditions, and are not referenced by other objects. Avoid deleting by client-provided ID lists or creation timestamp ranges.
- **Modified records:** restore exact fields changed by the job, subject to version conditions and current business constraints.
- **Deleted records:** recreation may hit key, identifier, or relationship conflicts. Consider controlled inactive states if business rules permit; never assume every delete is reversible.
- **Records with new dependencies:** evaluate dedicated policies. For instance, if a newly imported product already appears in orders, deleting it to undo the import can corrupt business data.

Reverse application order is often useful for dependencies, though not sufficient for every business domain. If multiple rows edited the same object, calculate the revision chain across compensation steps properly. A simpler approach is rejecting duplicate rows or merging them into one canonical change prior to import.

### 7.5. Choosing a policy when compensation hits conflicts

Publish one of the suitable policies clearly:

- Undo everything in a sufficiently small transaction; roll back the entire undo on any conflict.
- Undo independent parts, recording what was compensated and what was blocked.
- Halt at the conflict and route to manual resolution under a controlled workflow.

Never mark `COMPENSATED` while changes within the promised scope remain uncompensated. Pre-checking all conflicts and then compensating across multiple transactions also does not guarantee all steps succeed: data can change between steps. Stronger guarantees require a transaction boundary or coordination mechanism suited to the data model.

## 8. State machine: coordinating import, cancellation, and undo

An illustrative state machine for a chunked import with compensation:

```mermaid
stateDiagram-v2
    [*] --> VALIDATING
    VALIDATING --> REJECTED: File or rules invalid
    VALIDATING --> READY: Valid candidate with required approvals
    READY --> CANCELLED: Cancelled before apply
    READY --> APPLYING: Worker acquires processing authority
    APPLYING --> APPLIED: Promised effects completed
    APPLYING --> CANCEL_REQUESTED: Cancellation requested
    APPLYING --> FAILED_NO_EFFECT: Failed, verified zero effects
    APPLYING --> COMPENSATING: Failed after chunk commits
    CANCEL_REQUESTED --> CANCELLED: Stopped, verified zero effects
    CANCEL_REQUESTED --> COMPENSATING: Stopped, needs compensation for commits
    APPLIED --> COMPENSATING: Valid undo request
    COMPENSATING --> COMPENSATED: Compensation scope complete
    COMPENSATING --> MANUAL_REVIEW: Conflicts or effects need separate handling
```

State names may vary across systems. What matters is that every state transition has corresponding preconditions, authorization, and effect evidence. When uncertain whether a transaction committed, use a dedicated reconciliation state; never force unknown outcomes into `FAILED_NO_EFFECT`.

`CANCEL_REQUESTED` only confirms the system received a stop request. It does not mean data has been restored. APIs must distinguish “request received,” “processing stopped,” and “undo complete.”

### 8.1. Races between cancellation and chunk commits

A worker may check “no cancel requested,” and then another request cancels right before the worker commits. A shared synchronization protocol is needed across chunk start, cancel requests, and checkpoints.

For example, both the worker and the cancel request lock the job record in a transaction when deciding state transitions. If the worker already acquired authority to apply a chunk, that chunk can finish before cancellation is recorded. Once cancellation commits, no new chunk may start under this protocol. Committed portions are handled per the compensation policy.

If using leases for background workers, lease expiration alone does not guarantee the old worker stopped. A monotonically increasing processing authority sequence number checked on writes may be needed so a revoked worker cannot keep committing effects. Recording a `worker_id` column without checking ownership at write points does not prevent two workers from processing simultaneously.

### 8.2. Prevent old jobs from overwriting new outcomes

All state updates must check previous state, job version, or current processing authority. Old callbacks must never flip `COMPENSATED` back to `APPLIED`, nor mark a newer run failed simply because an old run timed out.

## 9. Idempotency for both import and undo

Import and undo are two distinct operation types, yet both must tolerate retries.

An operation identifier design can use a scoped unique key:

```text
(tenant_id, operation_type, idempotency_key)
```

The server binds this key to a normalized request content hash and durable outcome. The key is only an operation identifier, not proof of access permission.

- Same key, same content: return the in-progress operation or recorded outcome.
- Same key, different content: reject because the key is already bound to a different request.
- Two concurrent requests: unique constraints and transactions must arbitrate; application-level existence checks followed by inserts are insufficient.
- Request retried after timeout: look up operation state; never blindly restart from scratch.

File hashes do not fully replace operation identifiers. The same file may be intentionally imported at a different time under different baseline conditions. Conversely, a user renaming a file must not defeat recognition of a retry.

At the chunk and compensation levels, durable identifiers are also needed. For instance, each change has a `change_id` and at most one completed compensation outcome for that change. Inside the compensation transaction, the system checks change log state, applies the reverse change conditionally, and marks completion.

If a worker crashes after commit but before acknowledging the work, the next worker must recognize the step already completed. Never add or subtract reverse quantities twice. For data like inventory or transaction ledgers, use compensating journal entries with unique business identifiers rather than arbitrarily resetting an aggregate balance.

Retention periods for retry identifiers and change logs must align with retry windows, undo deadlines, and retention policies. If history has expired, the system must reject or route to a controlled recovery workflow; never guess old values.

## 10. External side effects and transactional outbox

Imports can send emails, emit events, sync inventory, or trigger external services. Calling external services before the data transaction commits means those services may act even if local data rolls back.

A transactional outbox resolves this by recording event emission intents in the same transaction as data changes:

```text
chunk or publish transaction
    write business data changes
    write change log and checkpoint
    write event to outbox
commit

dispatcher reads outbox and sends post-commit
consumer processes idempotently by eventId or operationId
```

An outbox does not create cross-system rollbacks and does not guarantee exactly-once delivery. A dispatcher can send successfully and crash before marking sent, so receivers must handle duplicate events.

When undoing:

- Events not yet picked up for dispatch can only be cancelled if the protocol between cancel and dispatcher guarantees no send is running or queued from an already-read copy.
- Events already sent, picked up, or with unknown outcomes require reconciliation or a business-level compensation action.
- Local data compensation and writing compensation intents to the outbox must also share a transaction when consistency is required.
- Compensation events need distinct identifiers, links to original events, and processing conditions. If original and compensation events can arrive out of order, receivers must apply ordering or versioning mechanisms.

Deleting an outbox row cannot “recall” a message the dispatcher already read or the consumer already processed. For hard-to-reverse effects, defer emission until after the candidate is published or final approval completes per business policy.

## 11. Permissions, approvals, and auditing of undo operations

An undo API must check at minimum:

1. The caller is authenticated and holds undo permission in the appropriate scope.
2. The job belongs to the tenant established from trusted context.
3. The job's target objects and effects fall within current allowed permissions or a clearly defined administrative permission.
4. The job is in a state allowing undo requests; no competing operation currently owns it.
5. Undo deadlines, approval conditions, and conflict conditions remain satisfied.
6. Request content is bound to an idempotency identifier before processing.

Import approval does not automatically equal undo approval. For example, reverting to an old price list might drop prices below current policy floors or restore a revoked permission. Current invariants must be re-evaluated and corresponding approval workflows applied. “The data used to look like that” does not prove it may be restored now.

Audits should record requester, approver if any, tenant, job, operation identifier, timestamp, before/after states, committed effect counts, compensated counts, and remaining conflicts. Never delete import trails simply because the business action was undone.

Distinguish two kinds of evidence:

- Evidence of committed changes is written inside the same transaction as those changes.
- Evidence of failed attempts must be written via an appropriate durable mechanism after determining the outcome, because rows written inside a rolled-back transaction vanish too.

Original files and pre-change data may contain sensitive information. Control read access, limit retention, and avoid dumping full contents into logs or error responses. Conflict reports must also be permission-filtered so they never expose objects belonging to another tenant.

## 12. Implementation patterns prone to abuse

| Practice | Abuse scenario or bug | Control |
|---|---|---|
| Deleting all rows with `created_at` after import start | Deletes data created concurrently by others | Track exact job effects and check dependencies |
| Using `tenant_id` in file or request as trusted scope | Cross-tenant undo | Derive tenant from auth context and apply scope filters on queries |
| Restoring an entire old record without checking revision | Overwrites valid edits or restores revoked privileges | Restore exact fields, check version and current invariants |
| Marking `FAILED` after one chunk fails | Users assume no new data exists even though earlier chunks committed | Record ledger of committed effects and separate compensation state |
| Accepting `previous_price` from client | Using undo to set arbitrary prices | Read restoration data from trusted change logs |
| Dropping conflict checks on retry | Forcing undo to succeed by overwriting newer data | Retry only incomplete steps; route conflicts to resolution workflow |
| Reusing approval for a modified file | Publishing unapproved content | Bind approval to immutable content and candidate version |
| Sending emails or calling services inside import loop | Creates external effects even when transaction rolls back | Write outbox and design per-effect compensation |
| Checking permissions only in the UI | Calling undo API directly to bypass authorization | Enforce authorization and state transitions server-side |

## 13. Testing logic attack scenarios

Rollback tests must verify data states and invariants, not merely HTTP status codes or “success” messages. For concurrency tests, control pause points before commit, after commit, and before acknowledgment to reproduce specific schedules.

| Scenario | How to induce | What to verify |
|---|---|---|
| Mid-file row violates rules | Insert negative price or discount lacking approval | In atomic mode, no new prices take effect |
| Error at commit | Trigger constraint violation or conflict at commit boundary | Never report success just because loop finished |
| Failure after multiple chunks | Fail at chunk 7 after 6 chunks committed | Ledger reflects applied portion; compensation covers exact scope |
| Lost response after commit | Drop connection after commit and resend with same key | Finds prior operation, does not reapply data |
| Two workers handle one job | Advance both to authority acquisition step | Only worker with valid authority commits effects |
| Lease expires while old worker still running | Let new worker claim before old worker writes | Old worker cannot write after authority transferred |
| Cancellation races with chunk | Send cancel right as worker prepares commit | Outcome obeys protocol; no new chunks after effective stop boundary |
| Undo after direct edit | Import at revision 12, edit directly to revision 13 | Does not overwrite revision 13; reports conflict per policy |
| Two jobs edit the same object | Job A applies, then job B modifies further | Undoing A does not erase B's effect; dependencies handled properly |
| Swapping `jobId` to another tenant | Call API with account outside owning tenant | Modifies no data and leaks no sensitive details |
| Spoofing pre-change values | Send arbitrary `before_fields` or `previous_price` | API rejects or ignores per contract; never uses them as restoration source |
| Permission revoked after preview | Preview succeeds, then revoke permission and apply | Preview result cannot bypass current permissions |
| Content changed after approval | Keep approval ID but swap candidate | Unapproved content cannot be published |
| Retrying compensation operation | Crash worker after compensation commits | Does not compensate twice; resumes incomplete steps |
| Newly created record already in use | Create order referencing imported product | Never blindly deletes records with active dependencies |
| Duplicate or out-of-order outbox events | Redeliver original event and invert order with compensation event | Consumer preserves invariants via identifiers and ordering/versioning |
| Expired or missing change log | Request undo beyond retention window | Never guesses old data or reports undo complete |

Useful fault-injection points include: before data writes, between data writes and checkpoint inside the same transaction, after commit before ack, after emitting events before marking sent, and between two compensation steps. Measuring final state alone is insufficient for atomic-publish requirements; also test what concurrent readers can observe during processing.

## 14. Example design decisions

### Case A: price list must take effect together

Requirement: 10,000 prices must go live simultaneously; orders must never use a partially complete new price list.

The appropriate design is versioned staging. Chunks build an inactive candidate; approval binds to the complete candidate; the publish transaction checks the current version's revision before switching the pointer. Each price calculation pins one consistent version. Errors before publishing reject or discard the candidate while leaving active data untouched.

After publishing, undoing is a new conditional publish. If another version has since been published or orders already used the new price list, the system checks those dependencies per policy. Never silently alter finalized orders simply by swapping the price list pointer.

### Case B: independent product tag updates

Requirement: allow partial application, show progress to users, and allow per-product restoration if not subsequently edited.

Chunks with change logs and checkpoints in the same transaction can be used. Compensation checks per-object revisions, marks completion per change, and halts or isolates conflicts per published policy. The UI clearly displays applied, compensated, and pending counts.

If a tag affects access permissions or business routing, it is no longer a simple independent change. The design must evaluate side effects of the tag before choosing per-row compensation.

## 15. Questions to answer before implementation

- What is the atomic unit, and what intermediate data can readers observe?
- How are pre-commit errors, post-commit errors, and lost commit acknowledgments distinguished?
- When running in chunks, what evidence confirms each exact committed effect?
- What is the trusted source, retention period, and access scope for data used in undo?
- What conditions prevent undo from overwriting edits by other users or jobs?
- Which permissions are required at execution time for import, cancellation, approval, and undo?
- How are two workers, two retry requests, or a concurrent cancellation arbitrated?
- Which external effects can be compensated, and which must be deferred or handled separately?
- On conflict, does the system halt completely, process independent parts, or route to manual handling?
- What evidence authorizes displaying “undo complete” without hiding lingering effects?

A reliable import rollback mechanism must protect invariants at both commit boundaries and recovery flows. Explicitly selecting the atomic unit, preserving sufficient audit trails, checking permissions and versions during compensation, and testing concurrent execution schedules ensure undo preserves the exact business meaning users expect.
