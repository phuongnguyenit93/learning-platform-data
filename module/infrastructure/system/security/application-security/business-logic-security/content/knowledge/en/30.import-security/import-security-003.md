# Import row authorization — row-level access control for data imports

Being permitted to open an import screen does not mean a user is permitted to modify every object appearing in a file. A file containing 2,000 rows can mix data belonging to multiple tenants, departments, owners, and business states. A single unauthorized row written successfully is enough to break the protective boundary of the entire import feature.

In the **Import Security** chapter, this lesson explains how to enforce row-level authorization within business logic security. The goal is to preserve object, field, state, and transaction rules when moving from single-record UI actions to batch processing. Channels such as CSV import, Excel import, batch APIs, and background workers must all enforce the same business rules.

After this lesson, you will be able to:

- Distinguish permission to use the import feature from permission to perform changes on individual objects.
- Design policies covering current objects, post-change data, and referenced objects.
- Handle permission changes, state conflicts, and duplicate requests during import.
- Build transactions, error responses, and tests that detect privilege escalation through imports.

## 1. Problem model and trust boundaries

Consider a purchase request management system. Each request has the following fields:

```text
PurchaseRequest
  id
  tenant_id
  requester_id
  cost_center_id
  supplier_id
  total_amount
  currency
  status            // DRAFT, SUBMITTED, APPROVED, REJECTED, CANCELLED
  version
```

The example import feature only supports creating draft requests and updating draft requests. An employee may be granted permission to edit requests within specific cost centers. Approval permissions are managed separately.

Suppose user Lan belongs to tenant A and is allowed to edit draft requests for cost center CC-10. The file Lan uploads contains:

```csv
operation,request_id,cost_center_id,supplier_id,total_amount,currency
UPDATE,PR-101,CC-10,SUP-01,2500000,VND
UPDATE,PR-202,CC-99,SUP-01,3500000,VND
UPDATE,PR-303,CC-10,SUP-01,1000000,VND
```

PR-101 is within the scope Lan is permitted to edit. PR-202 belongs to another department. PR-303 belongs to tenant B. Having all three rows pass format validation does not make the second and third rows authorized.

The IDs above are illustrative codes. Production systems may use UUIDs, numeric keys, or business keys. Unpredictable IDs help hinder enumeration but do not replace authorization checks.

### Which data is trusted?

| Data | Authoritative source | Handling |
|---|---|---|
| Actor | Login session or authenticated identity | Never take from a `user_id` column in the file |
| Active tenant | Authenticated context and permission-checked tenant selection | Never accept an arbitrary tenant merely because it appears in a URL or file |
| On-behalf-of actor in background job | Server-created job record from a valid request | Re-verify permission validity at execution time |
| Request ID, cost center, supplier | User-supplied file | Treat as untrusted data; look up and authorize |
| Owner, status, current version | Authoritative database record | Never use file-declared copies to make authorization decisions |
| Roles or permission lists in file | Carry no authorization value | Reject server-reserved columns |

Tenant context is not merely an ID string. When a user selects a tenant in a request, the server must verify they are authorized to act within that tenant. Workers must also bind the job record, source file, and job tenant together.

## 2. Feature permission and per-row authorization are two distinct layers

An endpoint may require the `PURCHASE_REQUEST_IMPORT` permission. That permission only determines whether the user may start the import workflow.

Each row must subsequently answer:

1. What action does the row request: create, update, or something else?
2. Does the current object belong to the actor's tenant and business scope?
3. Is the actor permitted to modify the fields requested by this row?
4. Do the new values move the object into a scope the actor is not permitted to use?
5. Are referenced objects permitted in this business context?
6. Do permissions and execution conditions still hold at write time?

The authorization decision can be expressed as:

```text
Authorized(row, actor, tenant, current, candidate) =
    canUseImport(actor, tenant)
    AND canPerformOperation(actor, row.operation)
    AND canAccessCurrentObject(actor, tenant, current)
    AND canChangeRequestedFields(actor, current, candidate)
    AND canUseDestinationScope(actor, tenant, candidate)
    AND canUseReferencedObjects(actor, tenant, candidate)
```

For creations, there is no `current`; the creation branch must have its own policy for create permission, target scope, and server-assigned fields. Never treat the absence of an existing object as automatic permission to create.

The write decision also requires additional conditions:

```text
CommitAllowed =
    Authorized
    AND validBusinessInvariants
    AND validStateTransition
    AND validConcurrencyConditions
    AND validIdempotencyConditions
```

Authorization and business validation complement each other but are not identical. A positive amount is a business condition; permission to modify an amount is an authorization condition. A valid amount can still be submitted by an unauthorized user.

### Common design mistakes

- Checking authorization annotations only at the controller, then calling `saveAll` on data from the file.
- Checking the tenant for the file once and assuming all IDs inside the file belong to that tenant.
- Fetching records by global ID, modifying, and saving without checking object scope.
- Allowing the worker to use system administrator privileges instead of the requester's permissions.
- Confirming permissions during preview and treating that result as a write pass for hours afterward.
- Sharing the update DTO with the entity, allowing bulk assignment of `tenant_id`, `requester_id`, or `status`.

These are typically logic flaws even when queries are parameterized and free of SQL injection.

## 3. Authorizing against both before and after states

Checking permissions solely on data after accepting the file is insufficient. An attacker can modify scope-determining fields and use the modified data to pass the check.

For example, PR-202 currently belongs to CC-99, which Lan cannot edit. If the code executes in this order:

```text
1. Find PR-202 by ID.
2. Set cost_center_id = CC-10 from the file.
3. Check whether Lan has permission on CC-10.
4. Save.
```

then Lan can seize edit rights over an object by moving it into her own scope.

The sound order is:

```text
1. Read the current object within the active tenant.
2. Check permissions on the current object and scope.
3. Build a candidate solely from allowed input fields.
4. Check permission to edit each field that requests a change.
5. Check permission to use the candidate's scope and references.
6. Check state, invariants, and concurrency conditions.
7. Write inside a transaction protecting the verified conditions.
```

`candidate` is a projected post-change representation, not a persisted entity or an ORM-managed object subject to automatic flushing. An immutable DTO can be used to avoid side effects during validation.

### Scope transfers require separate permission

Being permitted to edit request contents in CC-10 does not automatically permit transferring a request to CC-20. A cost-center transfer policy might simultaneously require:

- Permission to edit the object in the source scope.
- The `TRANSFER_COST_CENTER` permission.
- Permission to use the destination scope.
- The object being in a state that allows transfer.

If business rules require sign-off from both departments, an import row should only create a transfer request that goes through the approval workflow. Never turn import into a shortcut to complete the transfer.

### Creates and updates must be clearly separated

| Case | Suggested rule |
|---|---|
| `CREATE`, no existing ID | Check create permission in destination scope; server assigns tenant, creator, and initial status |
| `UPDATE`, object found in tenant | Check permissions on current record and projected changes |
| `UPDATE`, record not found in tenant | Return a safe error; never silently fall back to create |
| `APPROVE` or `DELETE` action in a create/update-only file | Reject because it is outside the import contract |
| Business-permitted upsert | Define explicit tenant-scoped lookup key, create branch, and update branch; authorize each branch independently |

For business keys such as `request_code`, look up by `(tenant_id, request_code)`. Never scan globally and update the first matching record.

## 4. Validating related objects on each row

A row updating a user's own valid request can still attach that request to an unauthorized supplier or cost center.

For example:

```csv
operation,request_id,cost_center_id,supplier_id,total_amount,currency
UPDATE,PR-101,CC-10,SUP-SECRET,2500000,VND
```

PR-101 is within Lan's authority, but SUP-SECRET belongs to another tenant or to a supplier list restricted to another department. Checking permissions on PR-101 does not cover this relationship.

For each reference, verify:

1. The related object exists in the active tenant, or is shared data explicitly permitted by policy.
2. The actor is authorized to use that object in this specific action. Permission to view a catalog does not necessarily grant permission to select it as a purchasing partner.
3. The relationship between objects is valid: cost center, supplier, and request can be combined under business rules.
4. Business conditions such as active status and supported currency still hold at write time.

Regular foreign keys only protect the existence of the referenced record. Where suitable for the data model, composite foreign keys including `tenant_id` can prevent cross-tenant relationships at the database layer. They still do not prove the actor has permission to use that record.

If references use codes instead of IDs, normalize the code once according to the data contract and use that same representation for lookups, duplicate checks, and authorization. Never let the authorization step interpret `cc-10` one way while the write step interprets it differently.

## 5. Constraining importable fields and protecting the state machine

Do not accept a complete entity from the parser. Define import schemas per action.

```text
CreatePurchaseRequestRow
  cost_center_id
  supplier_id
  total_amount
  currency

UpdateDraftPurchaseRequestRow
  request_id
  expected_version
  cost_center_id
  supplier_id
  total_amount
  currency
```

Fields like `tenant_id`, `requester_id`, `approved_by`, `approved_at`, and `status` are absent from these schemas. If a file contains server-reserved columns, the clear and diagnosable choice is to reject per the schema contract. Do not silently bind them onto entities.

In another schema, modifying an owner or performing a state transition might be allowed, but that must be an action with its own policy. Never widen privileges by adding an arbitrary column.

Regarding amounts and currencies:

- Permission to modify amounts must be verified before applying changes.
- Monetary values must obey business rules for limits, precision, and units.
- If amounts derive from line items, discounts, or price lists, the server recalculates from authoritative sources; never blindly trust totals in the file.
- If an amount change alters the required approval tier, the workflow must re-determine the approval tier as appropriate. Imports must not retain an old approval to apply to modified content in violation of rules.

In this example, `UPDATE` may only modify requests in `DRAFT` status. A row targeting an `APPROVED` request is rejected even if the importer has permission to edit draft requests in the same cost center.

The state machine must live in the business service shared by all write paths. If the regular API checks state while the import writes directly to the repository, the rule only protects one path.

## 6. Processing flow from file ingestion to commit

```mermaid
flowchart TD
    A[Receive request from authenticated identity] --> B[Check import and tenant permissions]
    B --> C[Parse per schema and normalize]
    C --> D[Freeze source file and processing plan]
    D --> E[Open transaction for commit unit]
    E --> F[Read current permissions and authoritative data]
    F --> G[Validate each row and build candidate]
    G --> H{Are all rows in commit unit permitted?}
    H -->|No| I[Roll back and record errors safely]
    H -->|Yes| J[Write with tenant, version, and state conditions]
    J --> K[Save receipt, success audit, and outbox]
    K --> L[Commit]
```

Parsing and preview can run outside the write transaction to avoid holding locks too long. However, preview results only describe data and permissions at check time. Conditions that can change must be re-read before commit.

The processing plan should bind to the file content version, schema, import options, and specific job. When the user confirms the preview, the server must verify the content being written is still the previewed content. Do not re-download an object storage key that could have been replaced without checking its version or hash.

It is not mandatory to store the entire file in the database. What matters is an immutable binding between the job and the actual content read by the worker.

### Staging data must also be protected

If using staging tables, each staging row should be tied to `job_id`, `tenant_id`, source line number, and the request identity stored on the job. Do not allow users to directly edit permission-bound fields in staging.

Endpoints for viewing previews, downloading error reports, canceling jobs, or viewing results must check job access permissions. Knowing someone else's `job_id` must not become a way to view their data.

## 7. Java example: chunk as the commit unit

The following snippet illustrates architecture, not a standalone runnable program. Repository, transaction, and policy classes are application abstractions, not APIs of a specific framework. The example only handles updating draft requests; the creation branch must have its own corresponding handler and policy.

An internal worker invokes the service with a `jobId` verified from a queue message and a chunk belonging to the frozen plan. The service reads chunk data from the job's source; it does not accept an arbitrary row list from the browser.

```java
ChunkResult applyUpdateChunk(UUID jobId, int chunkNumber) {
    return tx.required(() -> {
        ImportJob job = jobs.lockForProcessing(jobId);
        job.requireProcessable();

        // Actor and tenant are taken from the server-created job.
        AuthContext auth = authority.lockAndLoadCurrent(
            job.requestedBy(), job.tenantId());
        policy.requireImportPermission(auth);

        List<UpdateRow> rows = source.readVerifiedChunk(job, chunkNumber);
        schema.requireOnlySupportedFields(rows);
        duplicates.requireUniqueTargets(rows);
        String payloadHash = canonicalHash.of(job.schemaVersion(), rows);

        Optional<ChunkReceipt> previous = receipts.find(
            job.tenantId(), job.id(), chunkNumber);
        if (previous.isPresent()) {
            previous.get().requireSamePayload(payloadHash);
            return previous.get().result();
        }

        // Repository scopes tenant directly in the query and locks in
        // stable ID order. Never return cross-tenant entities to filter later.
        Map<UUID, PurchaseRequest> currentById = requests.lockByTenantAndIds(
            auth.tenantId(), sortedDistinctIds(rows));
        AuthorizedReferences references = referenceService.lockAndResolve(
            auth, rows);
        List<ValidatedChange> changes = new ArrayList<>();

        for (UpdateRow row : rows) {
            PurchaseRequest current = currentById.get(row.requestId());
            if (current == null) {
                throw RowRejected.unavailable(row.sourceLine());
            }

            policy.requireUpdateOnCurrentObject(auth, current);
            concurrency.requireVersion(current, row.expectedVersion());
            PurchaseRequestCandidate candidate = mapper.allowedFieldsOnly(
                current, row);

            policy.requireAllowedFieldChanges(auth, current, candidate);
            policy.requireAllowedDestination(auth, current, candidate);
            references.requireUsableFor(auth, current, candidate);
            workflow.requireDraftEdit(current, candidate);
            invariants.requireValid(current, candidate);

            changes.add(ValidatedChange.of(current, candidate));
        }

        for (ValidatedChange change : changes) {
            int affected = requests.updateDraftConditionally(
                auth.tenantId(), change);
            if (affected != 1) {
                throw new ConcurrentChangeException();
            }
        }

        audit.appendSuccessfulChanges(job, auth, changes);
        outbox.appendRequiredEvents(job, changes);
        ChunkResult result = ChunkResult.applied(changes.size());
        receipts.insert(job.tenantId(), job.id(), chunkNumber,
                        payloadHash, result);
        return result;
    });
}
```

### Required contracts behind the example

For the flow above to have security meaning, the abstractions must fulfill proper contracts:

- `lockForProcessing` reads the authoritative job and coordinates workers for the same job. Committed receipts must remain safely retrievable when a worker retries after a failure; job state must not block valid receipt retrieval paths.
- `readVerifiedChunk` verifies the binding between job, chunk number, and frozen source content. The hash is computed by the server; client-sent hashes are not trusted content evidence.
- `lockAndLoadCurrent` checks that the account is active, its relationship to the tenant, and current permissions. It must also participate in the permission-change synchronization mechanism described next; merely putting `lock` in a method name creates no guarantee.
- `lockByTenantAndIds` and `lockAndResolve` read from authoritative sources within the same transaction. Mutable reference conditions must be protected at write time.
- `mapper.allowedFieldsOnly` builds the candidate from the allowlisted fields. It does not mutate the current entity inside the validation loop.
- `updateDraftConditionally` binds tenant, ID, version, and source state. Every object update path must maintain versions consistently.
- An exception from any row must roll back the entire chunk. Never catch exceptions inside the loop and continue committing remaining rows in this design.
- Data changes, receipt, success audit, and outbox share the same database transaction. External side effects run post-commit through a mechanism with duplicate control.

The example uses a job lock to simplify coordination, so chunks of the same job may be serialized. If parallel execution is needed, redesign chunk claiming and duplicate-target handling; do not remove the lock while keeping assumptions about receipts.

A conditional update statement might take the form:

```sql
UPDATE purchase_request
SET cost_center_id = :new_cost_center_id,
    supplier_id = :new_supplier_id,
    total_amount = :new_total_amount,
    currency = :new_currency,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND id = :request_id
  AND version = :expected_version
  AND status = 'DRAFT';
```

Values are passed via parameters. If affected row count equals 0, it indicates the object no longer satisfies the update conditions; never drop the conditions and retry by ID alone.

This SQL statement is a write-time guard layer. It does not itself verify permission to modify amounts, transfer cost centers, or use suppliers. Those conditions still require appropriate policies and synchronization mechanisms.

## 8. TOCTOU: permissions can change before writing

TOCTOU is the gap between check time and use time of the check result. With background imports, this gap is typically larger than with synchronous actions.

For example:

```text
09:00  Lan previews the file, has permission to edit CC-10.
09:03  Administrator revokes Lan's permission for CC-10.
09:05  Worker starts writing the next chunk.
```

The worker must re-evaluate current permissions. A permission snapshot embedded in the file, an old token, or a preview result is insufficient to authorize writing a new chunk.

There is also a narrower race window during processing:

```text
T1: Worker checks that Lan has permission.
T2: Another transaction revokes permission and commits.
T3: Worker writes data and commits.
```

Re-reading permissions at T1 alone does not close the T1–T3 race window. The system must define a clear ordering between permission changes and business commits.

### An applicable locking protocol

One approach is using a permission guard record scoped to actor–tenant, or an appropriate policy scope:

1. The business write transaction holds the guard lock while reading and using permissions.
2. A permission-changing transaction must acquire a conflicting lock on the same scope before making changes.
3. Both hold their locks until commit.
4. Every path updating roles, memberships, department scopes, and reference permissions must follow the corresponding protocol.

This protocol produces an unambiguous ordering: either the chunk is permitted to finish before the revocation takes effect, or the revocation finishes first and the chunk is rejected. It does not mean a newly submitted revocation request instantaneously cancels every already-started transaction.

Locking a single membership row is insufficient if effective permissions also derive from shared roles, tenant configurations, or object ACLs that other transactions can modify independently. Protect all authorization inputs that can affect the decision, or use another transactional mechanism proven to provide equivalent guarantees.

Object locking and checking `version` protect the request's state. They do not automatically detect permission revocation. Conversely, permission locking does not replace object-level conflict control.

For suppliers and target scopes, deactivation or usage permission changes must also participate in an appropriate synchronization mechanism. Do not rely on stale preview data to assume references remain valid.

### Reducing lock hold times

File parsing, schema validation, and data preparation that do not depend on current state can run beforehand. Limiting chunk size and maintaining consistent lock ordering reduce contention. If retrying due to deadlock or conflict, rerun the entire transaction unit with fresh reads and authorization checks.

Never carry over objects already marked `authorized=true` from a previous attempt to a new attempt.

## 9. Choosing atomicity aligned with business units

There are three common models:

| Model | When an unauthorized row is encountered | What must be explicitly stated |
|---|---|---|
| Entire file is one transaction | Write no rows | File size and transaction duration limits |
| Each chunk is one transaction | Roll back failing chunk; already committed chunks remain | Chunk boundaries, progress, resumption, and partial application state |
| Each row or business group is one transaction | Only the failing unit is not written | Independence between units and specific outcomes per unit |

The Java snippet above uses the chunk model. Choosing chunks does not guarantee whole-file atomicity. When the third chunk fails, the first two chunks may already have committed.

Never announce “import failed” in a way that leads users to believe nothing changed. Job status must reflect applied unit counts, failed units, and resumability.

If multiple rows form an inseparable business operation, such as a document and its detail lines, they must sit inside the same commit unit. If the entire file must preserve a shared invariant, such as total allocations equaling a granted budget, validating and writing independent chunks can break the invariant. Group by business unit or design a staging workflow with an appropriate atomic apply step.

Skipping forbidden rows is only valid when business rules accept partial application and users are clearly informed. Every written row must still satisfy policy on its own; one valid row does not grant permission to another row.

## 10. Duplicate rows, idempotency, and retries

Duplicate rows inside a file and retried processing requests are two different problems.

### Same object appearing multiple times in a file

For example, PR-101 appears on row 10 and row 900. If each row is checked against an initial snapshot and then applied sequentially, the final outcome can be unpredictable or violate aggregate rules.

For straightforward update imports, a controllable policy is to reject multiple rows targeting the same object within one job. This check must span the entire file, including rows in different chunks. Calling `requireUniqueTargets(rows)` on a single chunk as in the example is not enough; the processing plan must verify job-wide uniqueness before applying.

If business rules allow multiple sequential operations on the same object, model the operation sequence explicitly. Each operation must be checked against the true post-preceding state, with appropriate versioning rules and transaction boundaries.

### Worker reprocessing the same chunk

A worker may commit successfully and lose connection before sending acknowledgment. Rerunning must not write changes or emit events a second time.

Receipts can use a unique key:

```text
(tenant_id, job_id, chunk_number)
```

The receipt stores the normalized content hash, required schema version, and committed result. Requests with the same key but different content must be rejected. Receipts must be persisted inside the same transaction as the business changes to avoid a gap between “data written” and “remembering it was written.”

For retried job creation requests, the endpoint idempotency key must be bound to tenant, requester, operation type, and corresponding payload. Never use a client-chosen key as a global identifier that can collide or retrieve someone else's results.

A committed chunk's receipt is evidence of a past result, not authority to re-execute changes. The path returning old results must still check permission to view the job and result data. If a user's permissions have been revoked, do not disclose sensitive data simply because they know the idempotency key.

When retrying an uncommitted chunk, re-check current permissions and state from scratch. The worker having permission on the first attempt grants no privilege to subsequent attempts.

## 11. Optimizing imports while maintaining full per-row checks

Row-level authorization does not require issuing one query per row. Data can be batch-loaded and policy evaluated individually for each row:

1. Collect normalized target and reference IDs.
2. Batch-load with tenant filters directly in the query.
3. Load or compute the authoritative permission scope for the executing actor.
4. Map results by a composite key of tenant and ID when data or caches serve multiple tenants.
5. Evaluate each candidate against the same policy as single-item operations.
6. Batch-write only after all changes in the commit unit are approved.

Verify completeness of the result set. If a request specifies 100 IDs and the query returns 99, never silently ignore the missing ID and report 100 rows succeeded. External messages may combine “does not exist or not authorized,” while internally you must still identify which row could not be applied.

### Properly scoped permission caches

Caches keyed only by `role_name` or `object_id` risk mixing permissions across tenants and users. Key structures must reflect all factors that actually affect the policy, such as tenant, actor, object, action, and policy version if applicable.

Preview caches may have acceptable staleness per product policy. The commit path must meet the chosen permission-revocation guarantees. Never infer that a short TTL automatically provides transactional consistency.

If using database row-level security, set the tenant and actor context properly on connections, especially with connection pools. This acts as an additional defense layer for access scope; field modification policies, state transitions, and invariants must still be enforced where appropriate. Do not assume row filtering alone resolves all business authorization.

## 12. Safe error responses and useful auditing

For an unauthorized user, the following response can leak unnecessary details:

```text
Row 18: PR-303 exists in tenant B, belonging to Strategic Procurement.
```

A more appropriate message is:

```text
Row 18: Change cannot be applied because the object is unavailable
or you do not have permission to perform this action.
```

For an object the user is already authorized to view, more specific business errors can be provided, such as the request no longer being in draft status. Check order and detail level must avoid disclosing the state of objects outside view permissions.

Error reports should include source line number, stable error code, and safe remediation guidance. Do not echo full sensitive data from the file. If exporting CSV or Excel reports, handle untrusted data according to safe export rules for the output format to avoid turning the report into an unintended formula execution vector.

Audit logs for investigations can record:

- Job, chunk, source line number, and correlation ID.
- Tenant, requester identity, and executing worker identity.
- Requested action, target object, and relevant data versions.
- Authorization outcome with internal reason code; policy version if managed by the system.
- Modified fields or diffs scrubbed of sensitive data.
- Commit or failure timestamp and retry status.

Logs must be restricted to appropriately authorized roles. Do not log tokens, secrets, entire files, or unnecessary personal data.

Success audits can ride inside the data transaction to prevent recording “applied” when the transaction actually rolled back. Records of rejected attempts need an appropriate write path outside the rolled-back transaction, such as a security event pipeline. Never expect an audit row inside a failed transaction to survive rollback.

## 13. Testing logic attack scenarios

Tests must demonstrate that unauthorized data remained unmodified, rather than merely checking that the API returned an error code. Where possible, assert database state, versions, receipts, and side effects.

| Scenario | Outcome to prove |
|---|---|
| Has import permission but lacks object edit permission | Row rejected; no update or business event |
| Another tenant's ID injected into file | No data leaked; no update; error does not confirm tenant or owner |
| Object in disallowed source scope, but file moves it to allowed scope | Cannot bypass permission check on current record |
| Object in allowed source scope, moved to forbidden destination scope | Scope or other fields of the object remain unchanged |
| Supplier from another tenant or unauthorized for importer | No unauthorized relationship created |
| File adds `tenant_id`, `requester_id`, `status`, or `approved_by` | Rejected by schema; no mass assignment |
| Row attempts to edit an approved request | Data protected by state machine remains unmodified |
| Preview succeeded, then permission revoked | New chunk is not applied using old permissions |
| Permission revocation runs concurrently with commit | Outcome conforms to locking order and published effective-time contract |
| Target state, version, or reference permission changes after preview | Transaction detects invalid condition and handles per policy |
| One valid row and one unauthorized row in same commit unit | Rolls back per chosen atomicity scope |
| Same object appears in two chunks | Deduplication or operation-sequence rule enforced across the whole job |
| Worker reruns committed chunk due to lost acknowledgment | No duplicate updates or side effects |
| Same idempotency key reused with different payload | Conflict detected; new content not applied under old key |
| User accesses preview or error report of another job | Rejected by job-level authorization |
| Worker serves two tenants sequentially | No tenant context leakage via cache, connection, or staging data |

### Concurrency tests must control ordering

Do not just fire two requests close together and hope a race occurs. Use synchronization points in the test environment to orchestrate:

```text
Transaction A: Holds guard lock on permissions and object; prepares update.
Transaction B: Starts revoking permission under the same locking protocol.
Check: B cannot cross the contention point before A finishes.
After A commits and B commits: Next chunk must be rejected.
```

Test the reverse order as well: commit the permission revocation first, then start the chunk. The chunk must read the new permissions and apply no changes. For other concurrency control mechanisms, design tests matching the exact guarantees that mechanism provides.

Beyond specific cases, these properties can expand test data coverage:

- Changing a target or reference ID to an unauthorized tenant must not produce out-of-scope data writes.
- Adding an unauthorized row must not alter authorization decisions for other rows.
- Every committed change must carry a trail bound to the exact actor, tenant, and processing unit.
- A successful preview must never bypass any mandatory write-time checks.

## 14. Design checklist

Before putting an import feature into production, establish clearly:

- Where are tenant and actor obtained, how are they verified, and how are they preserved in the job?
- Which exact actions and fields does the import support?
- Does the policy check the pre-change object, post-change scope, and all references?
- Are the same state rules and invariants used for both single operations and imports?
- Under what protocol are permission revocations or data changes handled mid-run?
- Is the rollback boundary the file, chunk, or business group; do invariants align with that boundary?
- Do duplicates, retries, receipts, and event emissions prevent repeated application?
- Are previews, staging, job statuses, and error reports protected by object-level authorization?
- Do tests verify zero data writes and zero side effects when each check layer fails?

The core rule is that every import row must be evaluated as a business command with a specific identity, tenant, object, action, and execution conditions. Batch processing performance only changes how data is loaded and written; it does not relax the conditions required before a change is committed.
