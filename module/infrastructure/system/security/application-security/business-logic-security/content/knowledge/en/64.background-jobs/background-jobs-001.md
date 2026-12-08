# Job Authorization — Authorization for Background Jobs

## 1. Objectives and Scope

In the **Background Jobs** chapter, job authorization is the process of determining what a background job is allowed to do, on which objects, under whose authority, and at what time. This is a requirement for protecting business logic, not merely a configuration so that a worker can connect to a queue or database.

This lesson belongs to the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module, focusing on protecting business invariants, state machines, object-level permissions, transactions, and idempotency during asynchronous processing. These principles apply to data exports, bulk refunds, notification delivery, order synchronization, or processing a list of administrative operations.

After this lesson, you will be able to:

- Distinguish a worker's technical permissions from the business authority for each job.
- Choose an appropriate authorization contract between request submission time and execution time.
- Design job records, messages, and result-reading paths to prevent cross-tenant access or object-scope expansion.
- Coordinate authorization checks with transactions, retries, deduplication, and job cancellation.
- Test abuse scenarios caused by queue delays, role changes, or overly broad worker permissions.

## 2. Scenario: Authorized API, Misbehaving Worker

A commerce platform allows store managers to export order data. User A belongs to tenant T1 and is authorized to manage store S1.

The API verifies that A has the `ORDER_EXPORT` permission, then pushes a message into the queue:

```json
{
  "requestedBy": "user-A",
  "tenantId": "T1",
  "storeId": "S1",
  "operation": "EXPORT_ORDERS"
}
```

The worker uses a database account that can read across all tenants. If the worker simply reads `storeId` from the message and queries the data, the following cases can leak data:

- A producer authorized to send messages injects a `storeId` belonging to T2.
- The job is modified from S1 to S2 after the API already checked permissions.
- A's permissions are revoked before the worker runs, yet the worker continues using the stale check result.
- A retry or job rerun path bypasses the same checks enforced by the job creation path.
- The output file is stored properly, but the download endpoint only checks whether the user is logged in.

This is an object-level and workflow authorization flaw. Every message may still be valid JSON; every connection may still be authenticated. The issue is that an actual action no longer falls within the permitted business authority scope.

A core principle throughout this lesson:

> A worker is an execution agent with technical capabilities, not a source that self-grants authority for the requests it receives.

## 3. Three Layers of Identity and Authority

### 3.1. Requester: Who Initiates the Job?

`requested_by` serves to trace the user or service that requested job creation. This field must be derived by the backend from the authenticated identity, not accepted as truth from the request body.

In an act-on-behalf-of-user model, the requester may also be the subject whose permissions are evaluated. However, you should not assume these two roles are always identical. An administrator might request a task under a separate approval workflow; a scheduler might initiate a task under a system policy.

If acting on behalf of someone else is supported, store the requester, the represented subject, and the delegation basis separately. Do not simply overwrite `requested_by` with the represented user's ID and lose track of who actually initiated the action.

### 3.2. Worker: Which Process Executes It?

A worker has a service identity to read from queues, retrieve required secrets, access databases, and call external services. These are infrastructure or technical permissions.

These permissions should be scoped by worker type and operation type. A data export worker should not inherently have permissions to modify prices or issue refunds. However, reducing technical permissions does not replace checking which user is authorized to export which store's data.

### 3.3. Authorization Basis: Why Is the Job Allowed to Do That?

A job needs an explicitly governed authorization basis, such as:

- A user's current permissions on a specific set of objects.
- A previously accepted and durably approved operation.
- A configured and approved system rule, such as reconciling due balances.

The effective authority of a job can be expressed generally as:

```text
allowed(job, resource, action, now) =
    trustedJobRecord(job)
    AND validAuthorizationBasis(job, now)
    AND action is in job.allowed_actions
    AND resource belongs to job.tenant_id
    AND resource is in job.resource_scope
    AND currentBusinessInvariantsHold(resource, action)
```

Having permission on an object does not mean the object's current state permits the operation. A refund must still satisfy amount limits; a cancelled order cannot be transitioned to the next state just because the worker has write access to the table.

## 4. Choosing an Authorization Contract Before Writing the Worker

The gap between enqueue and execute can span from a few seconds to many hours. You must define what permission changes during that interval mean.

| Model | Execution Basis | When Requester's Permission Is Revoked Before Execution |
| --- | --- | --- |
| Delegation under current permissions | Subject's current permissions plus the job's locked scope | Stop or deny portions not yet accepted |
| Completion of an accepted operation | Operation record with locked decision and data | Handle according to the operation's cancellation policy; do not autonomously create new decisions |
| Task under system policy | Governed system rule, matching task type and tenant | Does not inherently depend on the account of whoever configured it; must still evaluate rule validity |

There is no single right choice for every business workflow. Bugs happen when the API assumes one model while the worker implements another.

### 4.1. Delegation Under Current Permissions

This model fits many tasks executed on behalf of users, especially when data is sensitive or queues may wait a long time. The API checks permission to create the job; the worker re-checks current permissions before starting and at subsequent defined decision points.

Example: A requests an export of orders belonging to S1. Before the worker reads data, A is removed from the S1 manager group. The job must stop or transition to an authorization-denied state; it must not treat the role list captured at enqueue time as current authority.

If A is granted additional permission for S2 after the job is created, the original job must not automatically expand to S2 either. Current permissions only constrain or permit executing the requested and accepted scope; they do not rewrite the job's purpose.

```text
Effective scope = locked job scope ∩ currently permitted scope
```

If the business requires exporting the full set or nothing at all, losing partial permission may require denying the entire job rather than producing incomplete data. This choice must be explicitly stated in the product contract.

### 4.2. Completion of an Accepted Operation

A refund request that has already been authorized, approved, had funds reserved, and recorded as an operation within a transaction may need to continue processing even if the requester just logged out or changed roles.

In this model, the worker must not infer "that person used to be a manager so they can still do everything." It is only allowed to complete the specific accepted operation, with the locked amount, order, currency, recipient, and cancellation policy.

```text
Permitted to complete accepted operation R
does not imply
Permitted to create another operation R2 for the same requester
```

A copy of roles in the payload or an `authorized = true` flag is insufficient to establish this model. There must be a durable decision, appropriately immutable data, an approval linkage, and evidence of the business acceptance step.

### 4.3. Task Under System Policy

A periodic reconciliation job may run under a tenant policy rather than borrowing the current permissions of whoever clicked the configuration button. In that case, you must define:

- Who is allowed to create, edit, enable, and disable the policy.
- Which tenant, resources, and actions the policy applies to.
- Which worker is permitted to execute that policy.
- Effective timestamps, versions, and limits of the policy.
- When the policy is disabled, how queued or running jobs are handled.

Do not let the client choose `authorization_mode = SYSTEM` to bypass authorization checks. The backend must derive the mode from the registered workflow type and a valid authorization basis.

## 5. Business Invariants for Job Authorization

### 5.1. Tenant Must Remain Consistent End-to-End

```text
job.tenant_id == authorization_basis.tenant_id
job.tenant_id == resource.tenant_id
job.tenant_id == result.tenant_id
```

The actor's tenant must also have appropriate membership or access relationships, depending on the product's account model. Do not assume a user belongs to only one tenant if the system supports multiple memberships.

Paths for reading job status, cancelling, retrying, viewing logs, and downloading results must all check tenant and object permissions. A UUID job ID only makes guessing harder; it is not an authorization mechanism.

### 5.2. Scope Must Not Expand Across Processing Steps

- An order export job for S1 must not use an empty filter and default to exporting the entire tenant.
- A chunk must not include IDs outside the accepted object set or scope conditions.
- A retry preserves the target and authorization basis of the original operation; changing the content requires a new workflow.
- The `allowed_actions` field is generated by the server from the authorization decision, not copied arbitrarily from the client.
- Granting additional permissions to an actor does not automatically turn an existing job into a broader request.

### 5.3. Job Control Permissions Differ from Resource Permissions

You must distinguish these actions:

```text
JOB_CREATE
JOB_READ_STATUS
JOB_CANCEL
JOB_RETRY
JOB_READ_RESULT
JOB_ADMIN_INSPECT
```

Someone allowed to view job status might not be allowed to download exported data. Someone allowed to cancel might be an operations administrator, which does not automatically grant them permission to read order data in the output. Administrative job permissions must have their own scope and audit trail.

### 5.4. Business Invariants Must Not Be Bypassed

For a refund job, execution authority is only one condition among several:

```text
actor is permitted to create refund decision under the authorization contract
AND order belongs to the right tenant and scope
AND order state permits refund
AND refunded_amount + reserved_refund_amount <= captured_amount
AND approvals and limits are satisfied
```

No `runAsSystem` flag implicitly erases these constraints.

## 6. Trusted Job Records and Messages

### 6.1. The Job Record Is the Authoritative Source of Data

A minimal model may include:

```text
Job
  id
  tenant_id
  job_type
  requested_by
  authorization_mode
  authorization_basis_id
  authorization_basis_version
  allowed_actions
  resource_scope
  parameters
  parameters_hash
  state
  created_at
  expires_at
  cancel_requested_at
  attempt_number
  run_generation
  version
```

`authorization_basis_version` stores the version for traceability. Under the current-permissions model, it does not replace checking the latest state. `run_generation` distinguishes the current run from a stale worker that lost ownership of the job; this field is only effective if the result-writing path actually checks it.

Authorization-relevant parameters such as the store set, data types, and result destination should be locked once the job is accepted. If edits are permitted, modifications must create a new version, re-verify permissions, and prevent workers from continuing to use stale data that is no longer authorized.

### 6.2. Messages Should Reference, Not Self-Grant Authority

A wake-up message for a worker may only need:

```json
{
  "jobId": "job-7a42",
  "schemaVersion": 1,
  "correlationId": "request-c318"
}
```

The worker looks up the job in the trusted data store and verifies job type and state. Knowing `jobId` or replaying a message must not be able to alter tenant, scope, or authorization mode.

The broker still needs producer authentication, queue or topic authorization, and appropriate payload protection. If using self-contained signed messages, the worker still needs to check validity, scope, and replay protection policy. A signature protects origin and integrity according to the signing mechanism; it does not make an old decision remain valid forever.

Do not place user bearer tokens, refresh tokens, or passwords into a queue to "preserve authority" for the worker. Tokens can leak through logs, dead-letter queues, or operational tools; meanwhile, storing a token does not solve the business authorization basis after hours of delay.

If system credentials are needed to call another service, the worker retrieves credentials via a secret management mechanism with least privilege and the proper audience. Those credentials still only serve the accepted job scope.

### 6.3. Job Creation and Event Publishing Must Not Drift Apart

The API should write the job and the outbox in the same transaction. A dispatcher publishes messages from the outbox and may resend when broker acknowledgement is uncertain.

Therefore, the worker must handle duplicate messages safely. If the API publishes directly and the job-creation transaction rolls back, the worker may receive a message pointing to a non-existent job. If the job commits but publishing fails, the job may be left orphaned. The outbox solves the coupling between writing data and emitting events; it does not by itself solve authorization or duplicate downstream effects.

## 7. Checkpoints in the Job Lifecycle

```mermaid
sequenceDiagram
    actor User as User
    participant API as API
    participant DB as Authoritative Data Store
    participant Queue as Queue
    participant Worker as Worker

    User->>API: Create job for specific scope
    API->>DB: Check creation permission and scope
    API->>DB: Write job + outbox in transaction
    API-->>User: Job ID
    DB-->>Queue: Dispatcher publishes job reference
    Queue->>Worker: Message may be redelivered
    Worker->>DB: Conditional claim, receive run_generation
    Worker->>DB: Verify current authorization basis or accepted operation
    loop Each bounded unit or chunk
        Worker->>DB: Check permission, state, generation, and invariants
        Worker->>DB: Write chunk result + checkpoint in transaction
    end
    Worker->>DB: Check result publication conditions
    User->>API: Read status or download result
    API->>DB: Check separate permission for read action
    API-->>User: Result within permitted scope
```

### 7.1. At Job Creation Time

The API authenticates the actor, resolves the tenant from a membership-verified context, normalizes parameters, and checks permissions over the requested scope. Do not check only a generic role and allow arbitrary client-supplied IDs.

If the client sends a list of 100 orders but only has permission on 99 of them, policy may reject the entire request or accept the permitted subset and return appropriate information. Do not silently process all 100. Also avoid leaking details about objects the actor is not authorized to know exist.

Size limits, quotas, and concurrent job limits must also be checked atomically when necessary. Having permission to create a job does not mean being allowed to create unlimited jobs that exhaust resources.

### 7.2. At Claim and Execution Start Time

The worker checks that the job exists, matches the worker type, is in a runnable state, and has not expired while queued. Claiming requires a conditional update or appropriate lock so two workers do not simultaneously treat themselves as owners.

Receiving a message does not mean a claim succeeded. After claiming, the worker must still verify the authorization basis under the job's contract. Queue-read permission is not permission to accept every request in the queue.

### 7.3. Before Each New Business Decision

Under the current-permissions model, checking only at the start of a multi-hour job is usually insufficient. Checkpoints should be established for each bounded operation or chunk.

If a chunk reads 500 records and that transaction is the accepted unit, revocation may have to wait for the transaction to finish according to the chosen coordination mechanism. In that case, the exact guarantee is "prevent chunks from being accepted after revocation takes effect," not "erase every byte read beforehand."

Do not call an authorization API once, wait a long time, and then write data as if that result were still fresh. When permissions reside outside the business database, you must define acceptable revocation latency or have a version, lease, or authorization-decision protocol verified by the execution side.

### 7.4. Before Publishing and Downloading Results

A validly generated export file does not automatically grant everyone permission to download it. Under the current-permissions model, both publication policy and download-time permissions must be checked at access time.

Signed URLs are typically a form of capability for the bearer of the URL. If the URL remains valid after the actor's permissions are revoked, the system may fail to block downloads merely by changing roles. Choose appropriately: short URL lifetimes, storage-side invalidation mechanisms, or a download endpoint that performs live authorization checks.

Never place sensitive files in a public bucket. Temporary results, partial assemblies, and error files also require access control and retention policies, not just the final file.

## 8. Java Example: Chunked Processing Under Current Permissions

The following example illustrates an order export job acting on behalf of a user. The job has locked the tenant, store, and dataset boundary to read. Each chunk is accepted in a short transaction; temporary results are saved in the data store within the same transaction to illustrate the atomic boundary.

This is architectural illustrative code. The repositories and domain classes are hypothetical application components, not standard APIs you can copy and run directly.

### 8.1. Consistency Contract Used in the Example

Suppose authorization data and job data reside in the same database. The application maintains an authorization-version guard record per tenant. Every relevant permission mutation must acquire the corresponding lock; the worker also acquires that lock before checking permissions.

As a result, a chunk-processing decision and a permission revocation have a clear ordering. Merely adding a version column without coordinating permission write paths will not provide this consistency.

To keep the example easy to follow, locking is at the tenant level. In a large system, such a lock could create contention. You can design a finer-grained lock scope or an appropriate version-checking protocol, provided you prove it still covers permission changes and object attribute changes affecting the decision.

```java
@Transactional
public ChunkOutcome exportNextChunk(
        WorkerIdentity worker, JobRunToken token) {

    Job job = jobs.lockById(token.jobId());
    workerPolicy.requireJobType(worker, job.type());

    // A stale run token must not write additional checkpoints or results.
    job.requireRunningGeneration(token.generation());
    job.requireAuthorizationMode(AuthorizationMode.CURRENT_USER);

    if (job.isCancelRequested()) {
        jobs.markCancelled(job);
        return ChunkOutcome.cancelled();
    }

    // All relevant authorization write paths must coordinate on this same lock.
    var guard = authorizationGuards.lockTenant(job.tenantId());
    Actor actor = actors.loadCurrent(job.requestedBy());

    // Query only within the job's tenant and immutable scope.
    // Read data has a defined locking or snapshot mechanism.
    var rows = orders.readNextChunkWithinScope(
            job.tenantId(),
            job.resourceScope(),
            job.datasetBoundary(),
            job.cursor(),
            200);

    Instant decisionAt = databaseTime.wallClockNow();

    if (!decisionAt.isBefore(job.expiresAt())) {
        jobs.markExpired(job);
        return ChunkOutcome.expired();
    }

    var decision = authorization.canExportOrdersNow(
            actor,
            job.tenantId(),
            job.resourceScope(),
            rows,
            guard.version());

    if (!decision.allowed()) {
        // Persist denial in a committed transaction; do not throw and roll back.
        audit.appendAuthorizationDenied(job, actor, decision, decisionAt);
        jobs.markAuthorizationDenied(job, decision.safeReasonCode());
        return ChunkOutcome.authorizationDenied();
    }

    // Write internally only within transaction; staging must not be public.
    exportChunks.insertIfAbsent(
            job.id(),
            job.nextChunkNumber(),
            rows,
            decision.policyVersion(),
            decisionAt);

    jobs.advanceCursorAndProgress(job, rows);
    audit.appendChunkAccepted(job, actor, decision, decisionAt);

    // Finishing reads does not yet mean the file has been published.
    if (rows.isLastChunk()) {
        jobs.markReadyToFinalize(job);
    }
    return ChunkOutcome.accepted(rows.size());
}
```

Key conditions of this example:

- `expiresAt` must be populated according to the policy for this job type. The timestamp is sampled after any required lock-acquisition waits.
- The worker reads sensitive data only within the internally permitted system scope; it never returns `rows` to the actor before the authorization decision is accepted. If even internal reads prior to the decision are forbidden, check scope permissions before querying and design queries to enforce authorization directly at the data layer.
- `canExportOrdersNow` verifies that the account is active, membership holds, action permission holds, store scope matches, and relevant object conditions hold—not merely comparing a role string.
- The authorization guard lock must also cover attribute changes that affect authorization. If an order can move between stores or tenants, prohibit that operation or implement appropriate locking, snapshotting, and checks.
- Denials are persisted through a normal committed transaction path. If you choose to throw an exception, ensure a well-designed independent audit path so logs are not lost on rollback.
- `insertIfAbsent` accepts an existing record only if its content and chunk identifier match; differing content must conflict. Arbitrarily ignoring conflicts can mask bugs and advance checkpoints incorrectly.
- Writing chunk results, advancing the cursor, and auditing in the same transaction prevents a pre-commit crash from causing desynchronization. If storing files in object storage, maintain staging states and a separate confirmation workflow; database transactions do not span object storage.
- Every worker update method must verify run ownership or be protected by the same lock that verified the generation. Any alternate write method that skips the check creates a bypass.

### 8.2. Why Not Call External Services Inside Long Transactions?

Holding authorization, job, and data locks while uploading large files or waiting on a payment provider can stall revocations and cancellations for a long time. Separate business acceptance from external calls using operations and an outbox where appropriate.

For refunds:

```text
Transaction:
  check authorization basis and invariants
  reserve funds
  create refund_operation with locked data
  write outbox

External-effect worker:
  load refund_operation
  check operation state and cancellation policy
  call provider with the operation's stable idempotency key
  update result or move to reconciliation
```

Once an operation is accepted, completion under the operation model must not be mixed with reusing user permissions to create a new refund. If the business requires an authorization check immediately before the external effect, define how to coordinate with downstream; a gap between check and network call remains if the receiver does not participate in the protocol.

### 8.3. Race Between Revocation and Processing

With the illustrated locking mechanism:

```text
Case A:
  Worker acquires authorization guard lock
  Worker checks and accepts chunk C
  Worker commits
  Administrator acquires lock, revokes permission, and commits
  Next chunk is denied

Case B:
  Administrator acquires lock, revokes permission, and commits
  Worker acquires lock and reads updated permissions
  Chunk C is denied before accepted results are written
```

This is a guarantee about decision ordering, not the ability to take back data a user already downloaded before revocation. To keep revocation latency bounded, limit chunk size and transaction duration.

If permissions are managed in a separate identity service, an HTTP permission check does not automatically participate in the job database's lock. In that case, you must explicitly choose the consistency model, allowable latency, and failure behavior when authorization cannot be verified.

## 9. State Machine, Cancellation, and Stale Workers

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING: Claim succeeded
    QUEUED --> CANCELLED: Cancelled before running
    QUEUED --> EXPIRED: Wait timeout exceeded
    RUNNING --> WAITING_RETRY: Transient error
    WAITING_RETRY --> RUNNING: New claim and re-check authorization
    RUNNING --> AUTHORIZATION_DENIED: Authorization basis no longer valid
    RUNNING --> CANCELLED: Safely stopped at checkpoint
    RUNNING --> FAILED: Unrecoverable error
    RUNNING --> READY_TO_FINALIZE: Chunks completed
    READY_TO_FINALIZE --> SUCCEEDED: Published per policy
    READY_TO_FINALIZE --> AUTHORIZATION_DENIED: Not permitted to publish
    SUCCEEDED --> [*]
    AUTHORIZATION_DENIED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
    FAILED --> [*]
```

This diagram is a minimal model. Expiration and cancellation policies must also apply to retry-wait or finalization states if the product allows them; do not infer that only `QUEUED` can expire.

### 9.1. Cancellation Is an Authorized Request

The cancel endpoint must check permissions on the job. Then the system records `cancel_requested_at` or performs a conditional state transition, rather than only sending an easily lost signal to a worker process.

The worker checks for cancellation requests at published checkpoints. Do not report "fully cancelled" if external effects have already occurred or outcomes remain unknown. More granular states such as `CANCEL_REQUESTED`, `CANCELLING`, or `PARTIALLY_COMPLETED` may be needed depending on the business domain.

Cancelling a job does not delete audit logs, operations, or deduplication records. That data is still required to determine what happened.

### 9.2. Lease Expiration Does Not Mean the Old Worker Stopped

Worker W1 hangs; the system lets W2 reclaim the job. When W1 wakes up, both could continue running if relying solely on lease duration.

An incrementing run token helps detect stale W1, but only if every place accepting effects checks the token. For internal writes, `run_generation` can be checked under a lock or in an update condition. For downstream systems, fencing enforced by the receiver or appropriate idempotency and operation state checks are required.

Never allow W1 to overwrite newer results just because it held a valid claim earlier.

### 9.3. Authorization Failure Is Not a Normal Transient Error

If permissions have been revoked, blind retries every minute will not make the job valid again. Transition the job to a state that reflects the reason, retain audit logs, and require an explicit continuation workflow if the business allows it.

An administrator "retry" button must not silently switch to executing with full admin privileges. If running under a new authorization basis, record the new actor, re-verify scope, and create a new decision or job per policy.

## 10. Batch Scope and Data Changing During Execution

### 10.1. Locking Authorization Scope Does Not Lock the Dataset

A job with scope "orders belonging to S1" still needs to answer: which orders in S1 should be exported?

- Orders existing when the job was created?
- Orders existing when execution started?
- All orders matching criteria when each chunk is read?
- A user-selected list of IDs?

This is a data-consistency choice. It is independent of whether the actor is still authorized to manage S1.

A pre-locked list of IDs must still be checked for tenant and permissions under the chosen contract. Conversely, a valid current-permission check does not guarantee the exported output is a consistent snapshot of the data.

### 10.2. Pagination and Checkpoints Must Preserve Authorization Constraints

Every subsequent query must preserve tenant, scope, and dataset-boundary conditions. Never include `tenant_id` on the first query while fetching later pages using only `id > cursor`.

```text
queryNextChunk(
    tenant = job.tenant_id,
    scope = job.resource_scope,
    datasetBoundary = job.dataset_boundary,
    cursor = job.cursor,
    limit = configured_chunk_size
)
```

Keyset pagination can reduce certain skipped- or duplicate-row bugs caused by shifting offsets, but by itself it does not create a snapshot. Using ID or timestamp watermarks is only valid when the data and mutation rules satisfy that boundary's assumptions. If an exact snapshot is needed, use an appropriate snapshot mechanism or materialized membership set.

Checkpoints must be bound to the specific job version and run generation. Never accept an arbitrary cursor from a retry endpoint to skip denied items or shift into out-of-scope data.

### 10.3. When Only Part of the Data Remains Permitted

There are two common options:

| Policy | Behavior | What Must Be Clarified |
| --- | --- | --- |
| All or deny | Do not publish results without sufficient permissions across the requested scope | Cleanup of created staging parts, safe reason codes, and re-request capability |
| Accept partial results | Publish only the portion permitted under the contract | Mark results as incomplete; avoid leaking names or counts of forbidden objects |

Do not mark a job `SUCCEEDED` if it required a complete export and the system silently skipped multiple parts due to lost permissions. Statuses and notifications must accurately reflect actual outcomes within what the viewer is authorized to know.

## 11. Retries and Idempotency Must Not Expand Authority

Asynchronous systems frequently experience duplicate message delivery, worker crashes, or lost network responses. Separate two questions:

1. Is creating a new decision or effect permitted?
2. How far did the previous decision get?

### 11.1. Retrying Portions Not Yet Accepted

Under the current-permissions model, if a portion was not accepted before permissions were revoked, the retry must re-check and may be denied. The fact that the message was created while the actor still had permissions does not automatically make a later execution valid.

### 11.2. Completing Accepted Portions

If an operation already committed and downstream may have executed it, do not create a new operation just because the previous call timed out. Query status, use the operation's same idempotency key, and reconcile the outcome.

Keys for external effects should bind to stable business meaning, such as `refund_operation_id`. If each retry generates a new key using `attempt_number`, the provider may treat them as separate refunds.

### 11.3. Checking the Content of a Retry

An idempotency key only has meaning within a well-defined scope, such as tenant, actor, and operation type. The server computes a fingerprint from normalized business data.

```text
Same key + same content -> look up old operation, do not create a second effect
Same key + different content -> conflict
No accepted operation yet -> check permissions like a new request
```

Fields such as tenant, job type, target objects, amount, and data destination must not be changed under the same key and treated as an equivalent retry.

Returning the status or result of an old job still requires checking current read permissions. Knowing an idempotency key does not grant access to view another actor's data.

## 12. Abuse Paths to Block

### 12.1. Worker Becoming a Confused Deputy

A confused deputy occurs when a component with broad permissions is tricked into using those permissions to serve an unauthorized request from a caller.

For example, A is not allowed to read T2's orders, yet submits a job containing the ID of a store belonging to T2. Because the worker can read all tenants, it inadvertently exports data on A's behalf.

Combined defenses:

- Read scope from the backend-accepted job record.
- Enforce tenant constraints in queries and verify against the actual target objects.
- Use the job's proper authorization basis; never fall back to full worker permissions when the actor lacks authority.
- Separate workers or credentials by function where appropriate to limit blast radius if a check path fails.

Row-level security or database-level tenant isolation can add defense-in-depth, provided you control tenant context and the worker role's privileges. Never assume a worker using a policy-bypassing role is protected like a regular role.

### 12.2. Spoofing System Mode or Approvals

The following fields should never be decided by the client:

```json
{
  "runAsSystem": true,
  "approvalBypassed": true,
  "authorized": true,
  "effectiveRoles": ["ADMIN"]
}
```

If the API accepts these field names for a shared request structure, enforce explicit schemas and handling so they are never bound directly into authorization decision records. Simply reading them and trusting them as true is a logical privilege-escalation vector.

### 12.3. Changing the Data Destination

A properly scoped export job can still leak data if the client can arbitrarily change `destinationEmail`, the object-storage bucket, or a callback URL.

The destination must be within permitted scope, verified, and locked as part of the request. Changing the destination requires re-authorization. Do not let workers send data using system credentials to arbitrary addresses specified in a payload.

If the product supports webhooks, registering and editing webhooks requires separate permissions along with appropriate network destination controls. Jobs should only reference pre-approved destination configurations rather than using an arbitrary URL as proof of permission to exfiltrate data.

### 12.4. Bypassing via Secondary Endpoints

Commonly overlooked paths include:

- Cloning, retrying, resuming, or re-running jobs from a dead-letter queue.
- APIs for viewing progress and detailed error messages.
- Downloading individual result chunks before file assembly.
- Viewing processing logs or downloading manifests containing resource IDs.
- Support tools allowing operations staff to edit job parameters.

Every path needs an explicit authorization decision. Never let a secondary endpoint expand the capabilities of the primary endpoint without auditability and a valid basis.

## 13. Fail-Safe Behavior, Auditing, and Observability

### 13.1. What If Authorization Cannot Be Verified?

For new decisions requiring current permissions, when the authorization service is unresponsive or required state cannot be read, deny creating new effects by default. You may transition to awaiting verification rather than marking the actor definitively unauthorized.

Distinguish:

```text
AUTHORIZATION_DENIED: verified and not permitted
AUTHORIZATION_UNAVAILABLE: could not yet be verified
```

Transient errors can be retried with backoff and limits. Before each retry, still check the latest authorization basis. Never turn an indefinite `allow` cache into a fallback mechanism.

For accepted operations, whether to continue or pause when the authorization service fails must follow the operation contract. Do not mechanically apply one model to all jobs.

### 13.2. Audit Decisions, Not Just That the Worker Ran

A useful audit record should link:

- Job, tenant, operation type, and actual requester.
- Represented subject, if any.
- Executing worker, run generation, chunk, or operation.
- Authorization model, authorization basis, policy version, and evaluated scope.
- Decision timestamp, allow/deny outcome, and safe reason code.
- State transitions, retries, cancellations, revocations, publication, and result downloads.

Do not log access tokens or full exported payloads. Logs containing resource names or detailed errors also need appropriate access scopes. Denial audits must be persisted so they are not lost when a business transaction rolls back.

### 13.3. Recommended Observability Metrics

| Metric | What to Monitor |
| --- | --- |
| Job age in queue | Does the enqueue–execute gap make authorization assumptions stale? |
| Jobs or chunks denied authorization | Are there role changes, scope bugs, or probing behavior? |
| Authorization verification failures | Is the authorization service or policy store experiencing issues? |
| Latency from revocation effective time to next denial | Are actual revocation guarantees being met? |
| Writes rejected due to stale generation | Are workers hanging or jobs being frequently reclaimed? |
| Duplicate retries and fingerprint conflicts | Are there deduplication bugs or unauthorized parameter changes? |
| Denied result downloads | Are results being accessed out of scope? |
| Expired or partially processed jobs | Is the system hiding unfinished work? |

Avoid using user IDs, job IDs, or resource IDs as unbounded metric labels. Use controlled logs or traces to inspect individual cases.

## 14. Logic Attack Testing Matrix

Tests must cover every boundary: creation, execution, state transitions, and reading results. A test confirming an unauthenticated request is rejected does not prove job authorization is correct.

| Scenario | How to Reproduce | Expected Outcome to Verify |
| --- | --- | --- |
| Tamper tenant in request | T1 actor requests T2 resources | No valid job created for T2 data |
| Inject fake message | Send non-existent or non-runnable job ID | Worker does not create new work from payload |
| Modify payload after check | Change scope or destination | Rejected or requires a new authorization decision |
| Revoke before execution | Create job, then remove actor from store | Current-permissions model denies before first chunk |
| Grant extra permission after enqueue | Add store S2 to actor | Job locked to S1 does not automatically export S2 |
| Disable account | Job waiting in queue, actor gets locked | Behavior follows authorization contract; never falls back to worker's broad permissions |
| Revoke between two chunks | Accept chunk 1, then commit revocation | Chunk 2 denied per decision ordering |
| Concurrent revocation and chunk | Control lock acquisition order | Result matches the stated consistency guarantee |
| External authorization service | Simulate stale data or timeout | Does not exceed published latency; does not make new decisions while unverified |
| Move object out of scope | Change order's store while job runs | Object outside valid scope is neither read nor published |
| Duplicate message delivery | Two workers receive the same job | Claim and checkpoint prevent duplicate effects |
| Stale worker wakes up | W2 claims after W1's lease expires, then W1 writes | Stale generation rejected at effect-writing point |
| Crash before chunk commit | Stop after creating temp part, before commit | No advanced checkpoint without accepted data |
| Crash after commit | Redeliver the same completed chunk | Does not create a second chunk or operation |
| Duplicate key, different content | Change target, amount, or destination | Conflict; not treated as an equivalent retry |
| Cancel another user's job | Actor only knows job ID | Cannot cancel without permission on the job |
| Retry with admin privileges | Operations staff clicks retry | Does not implicitly switch basis to full admin privileges |
| Download after revocation | File created, actor loses permission | Download endpoint enforces current permissions and result policy |
| Guess URL or job ID | Use an account from another tenant | Does not leak files, manifests, sensitive statuses, or logs |
| Unauthorized destination | Modify email, bucket, or webhook | Does not send data to out-of-scope destinations |
| System rule disabled | Disable policy before scheduled job runs | Job evaluates policy validity per chosen contract |
| Accepted operation | Revoke permission after operation commits | Completes only old operation if policy allows; does not create new operations |
| Data changes during pagination | Add, delete, or move objects between pages | Does not drop tenant/scope; output matches snapshot or dynamic guarantee |

Unit tests are suitable for testing authorization decisions with mocked actors, resources, and policies. Integration tests must verify locking, claiming, unique constraints, and transactions against a real database. End-to-end tests from API through worker to download endpoint help catch secondary paths missing permission checks.

For revocation or stale-worker races, use barriers or latches to explicitly control ordering. Never rely on long `sleep` calls hoping a race will manifest.

## 15. Common Design Pitfalls

| Design | Why It Is Dangerous | Fix |
| --- | --- | --- |
| Check only at job-creation API | Permissions may change before execution | Choose an explicit contract and check at appropriate decision points |
| Worker uses full permissions for all messages | Becomes a privilege-escalation proxy for callers | Job authorization basis plus tenant and object scope |
| Store roles in message and trust forever | Stale roles treated as current authority | Perform live checks or use genuinely accepted operations |
| Let client select system mode | Users self-escalate authorization basis | Backend determines mode from valid workflows and policies |
| Use UUIDs as protection | Knowing the ID allows reading or controlling the job | Enforce object-level authorization on every related endpoint |
| Filter tenant only on first page | Later pages may mix in other tenants' data | Preserve tenant and scope in every query |
| Retry generates a new provider key | External effects may be duplicated | Keep key stable per operation and reconcile when outcomes are unknown |
| Lease expiration is treated as safe enough | Old worker may continue writing | Check generation, fencing, or operation state at the receiver |
| Protect only the final file | Staging chunks or manifests still leak data | Protect the entire result lifecycle |
| Allow execution on auth service error | Inability to verify turns into granting access | Await verification or stop new decisions per contract |

## 16. Practical Exercise

Design a background order export feature with a job-creation API, a chunked worker, a status endpoint, and a file-download endpoint. Use two tenants, each with at least two stores, and actors with varying scopes.

Requirements:

1. Choose the current-permissions model for the export job; separately specify when the dataset is locked.
2. Actors can only create jobs within their permitted tenant and scope; the server locks job type, scope, and authorization basis.
3. The worker loads the job from the trusted store, claims conditionally, and checks permissions at defined checkpoints.
4. Revoking permission between two chunks stops portions not yet accepted. Clearly explain ordering when revocation races with an in-progress chunk.
5. Duplicate messages, crashes, and stale workers do not produce unintended result chunks or effects.
6. Temporary results are never public; downloading files requires a separate authorization decision at access time.
7. Retries, resumes, and operational tools never implicitly switch the job to system privileges.
8. Audit logs trace actor, worker, authorization basis, scope, checkpoints, and downloader without storing credentials.

Next, extend the design with a refund job. Separate the accepted operation from the provider call and explain why changing the requester's role does not automatically create or erase a committed refund.

Self-check your design with these questions:

- If a job sits in the queue overnight, what data proves it is permitted to run the next morning?
- If the worker can read all tenants, what concrete condition stops it from exporting another tenant's data?
- If a user loses permission after the file is generated, which path decides whether they can still download it?
- If an admin clicks retry, does the system use the old authorization basis or a new decision, and where is the evidence?
- If a stale worker wakes up, which component actually rejects its write or effect?

A complete design must answer with concrete records, check conditions, and transaction ordering. The fact that a worker can connect to a queue or holds a sufficiently privileged service account does not prove any individual job is authorized to execute.
