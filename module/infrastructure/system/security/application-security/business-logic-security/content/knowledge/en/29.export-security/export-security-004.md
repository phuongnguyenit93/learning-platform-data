# Export asynchronous processing — Securing asynchronous data export flows

## 1. Purpose and scope

Asynchronous data export separates the report-creation request from the work of reading data, building the file, and providing it for download. The API typically returns a job ID immediately, while a worker processes it later via a queue. While this architecture handles large reports, it also widens the time window during which access permissions, source data, approvals, and job states can change.

In the **Export Security** chapter, this lesson falls within **business logic security** under the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module. The core problem is preserving business rules when an operation spans multiple processes and points in time: who may request an export, which data may be exported, when it may run, how many times a request counts, and who may still receive the result.

After this lesson, learners will be able to:

- State the business invariants of an asynchronous export flow.
- Design a state machine to prevent approval bypass, re-running cancelled jobs, or result publication by workers that lost ownership.
- Bind object-level and tenant-level permissions to jobs, source queries, files, and download endpoints.
- Combine transactions, outbox, idempotency, and resource limits to handle retries safely.
- Test permission changes, duplicate requests, and races between workers and cancellations.

The Java and SQL snippets below illustrate design contracts. They are not a standalone runnable application; repositories, policy services, transaction mechanisms, and SQL dialects must be implemented according to the real system.

## 2. Why moving to a background job changes the security problem

Consider a multi-tenant order management system. Employee Lan belongs to tenant A and is authorized to export revenue reports for the HCM branch. The report contains approved columns; customer bank accounts require separate authorization. Exports over 100,000 rows must be approved by a manager.

Expected flow:

1. Lan submits a data export request with filters and a column list.
2. The server determines the tenant, requester, branch scope, and approval requirements.
3. The job is persisted; when eligible, a processing request event is placed on the queue.
4. A worker re-reads the job and checks execution conditions before reading data.
5. The worker creates the file in private storage, then publishes the result through a controlled state transition.
6. When Lan downloads the file, the server checks current permissions and result expiration.

A weak implementation typically checks permissions only at step 1. While the job is waiting, Lan's permissions may be revoked or she may transfer branches. A worker may receive the same message twice. A manager may cancel approval while the file is being built. Someone else may use the job ID to inspect row counts or retrieve the download path.

These are business logic flaws even when all queries are parameterized, all connections use TLS, and there are no injection vulnerabilities.

### 2.1. Timeline of a typical flaw

| Time | Event | Flaw if checked only at creation |
|---|---|---|
| 09:00 | Lan has HCM export permission and creates job J1 | API allowing it is valid at this point |
| 09:02 | Lan's export permission is revoked | The job still carries the old allow decision |
| 09:05 | Worker starts using a service account with broad privileges | Worker exports all data if scope is not enforced |
| 09:08 | J1 completes | File exists despite the permission change |
| 09:10 | Someone holding ID J1 calls the download endpoint | Data leaks if knowing the job ID is enough |

You must specify at which points permissions are evaluated, instead of treating the initial check as a permanent pass. OWASP recommends enforcing authorization on every request and every accessed object; applying this to exports requires protecting auxiliary endpoints such as status, cancel, and download as well. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)

## 3. Lock down business invariants before designing the queue

An invariant is a condition that must always hold, even under timeouts, retries, duplicate messages, or concurrent operations. The following invariants are **proposed designs for the illustrative scenario**, not mandatory policies for every product.

| Invariant | Meaning and enforcement point |
|---|---|
| A job has a definite tenant and requester | Derived from authenticated context, stored immutably; never take execution identity from a queue message |
| Data scope must not expand on its own | All rows, columns, and joins must stay within approved scope and current permissions |
| Jobs needing approval must not run before approval | Check both state transition and exact approved request content |
| Only the worker holding a valid lease may publish results | Check state, lease token, lease expiry, and version in an atomic update |
| Duplicate requests do not create duplicate business side effects | A valid idempotency key binds to one job and one deterministic request content |
| Effective cancellation or revocation cannot be reversed by a stale worker | A stale worker cannot transition a job into a downloadable state |
| Downloaded file belongs to the exact job, tenant, and published artifact | Server looks up the link; client does not supply an object key for the server to sign |
| Resources are always bounded | Enforce quotas at request intake and actual limits at runtime |
| File download permissions are re-evaluated | Having permission to create the job earlier is insufficient to download results now |
| A job is not complete merely because the message was ACKed | Business state in persistent storage determines progress |

In particular, permission to view a list screen does not automatically equal permission to export millions of records. Exports may require a separate action like `order.export`, sensitive field restrictions, and risk-based approvals.

## 4. Define trust boundaries

A typical architecture includes:

```mermaid
flowchart LR
    U[User] --> API[Export API]
    API --> DB[(Job, quota, approval, outbox)]
    DB --> R[Outbox relay]
    R --> Q[Internal queue]
    Q --> W[Export worker]
    W --> P[Policy service]
    W --> S[(Source data)]
    W --> O[(Private file storage)]
    W --> DB
    U --> D[Download API]
    D --> DB
    D --> P
    D --> O
```

The API is responsible for authenticating the caller, normalizing the request, and creating a valid job. The queue only transports the processing trigger. The worker must prove the job is still permitted to execute; a message appearing on the queue does not replace this decision.

File storage is also an independent boundary. Encrypting files at rest does not stop an endpoint from signing a URL for the wrong person. Similarly, a service account able to read all tenants does not permit a worker to use all of that privilege for every job.

Queue payloads should be small:

```json
{
  "eventId": "evt-7f9c",
  "jobId": "exp-91ab",
  "dispatchVersion": 3,
  "schemaVersion": 1
}
```

`dispatchVersion` helps detect a stale dispatch, such as a message from an earlier retry. This is a server-managed value matched against the job, not authority self-asserted by the message.

Do not put SQL, user access tokens, role lists, download URLs, or an `approved=true` flag onto the queue and trust them directly. Protect the broker with service identities and appropriate publish/consume permissions; message signatures, if present, protect origin and integrity rather than guaranteeing current business authorization.

## 5. Data model of an export job

Treat an export job as a dedicated business object, not merely a technical status row.

| Group | Illustrative fields | Rules |
|---|---|---|
| Identity | `job_id`, `tenant_id`, `requested_by` | Server-assigned or derived; immutable by client after creation |
| Request content | `report_type`, `canonical_request`, `request_hash` | Stores normalized filters, columns, and format |
| Accepted scope | `accepted_scope`, `approved_fields`, `approval_id` | Describes limits only; worker still evaluates current conditions |
| Policy | `policy_version_at_request`, `approval_version` | Used for comparison and audit; old versions do not grant permissions |
| Data consistency | `data_mode`, `snapshot_ref`, `cutoff_time` | Must precisely define which point in time the report reflects |
| State | `state`, `version`, `dispatch_version` | Every significant state transition must be conditional |
| Execution | `attempt_count`, `lease_token`, `lease_until` | Distinguishes execution attempts and active ownership |
| Output | `artifact_id`, `row_count`, `byte_count`, `expires_at` | Attached to job only via an authorized publication operation |
| Resource control | `reservation_id`, `max_rows`, `max_bytes`, `deadline` | Limits are server decisions; do not trust client values |
| Traceability | `created_at`, `finished_at`, `reason_code`, `correlation_id` | Do not store secrets or full exported data in logs |

A public request should contain only business inputs:

```json
{
  "reportType": "ORDER_REVENUE",
  "filters": {
    "branchIds": ["HCM"],
    "from": "2026-10-01",
    "toExclusive": "2026-11-01"
  },
  "columns": ["orderId", "paidAt", "netAmount"],
  "format": "CSV"
}
```

The server verifies whether `branchIds` fall within the caller's permissions. Do not expose fields like `tenantId`, `requestedBy`, `state`, `approvedBy`, `maxRows`, or `objectKey` in a client-assignable DTO.

If the system allows users to pick a tenant, the selected tenant must still be checked against current membership. Never treat a client-sent header as trusted context simply because it has an internal-looking name.

## 6. State machine: protecting step order and validity

A state machine sufficient for the example:

```mermaid
stateDiagram-v2
    [*] --> PENDING_APPROVAL: Approval needed
    [*] --> QUEUED: Immediately eligible
    PENDING_APPROVAL --> QUEUED: Valid approval
    PENDING_APPROVAL --> REJECTED: Rejected
    PENDING_APPROVAL --> CANCELLED: Cancelled
    QUEUED --> RUNNING: Atomic claim
    QUEUED --> CANCELLED: Cancelled
    QUEUED --> REVOKED: No longer authorized
    RUNNING --> READY: Valid publication
    RUNNING --> RETRY_WAIT: Transient error
    RUNNING --> FAILED: Permanent error
    RUNNING --> REVOKED: Permissions no longer valid
    RUNNING --> CANCEL_REQUESTED: Cancellation requested
    CANCEL_REQUESTED --> CANCELLED: Worker or reaper finishes
    RETRY_WAIT --> QUEUED: Scheduled and still permitted
    RETRY_WAIT --> CANCELLED: Cancelled
    RETRY_WAIT --> REVOKED: No longer authorized
    READY --> EXPIRED: Expired
    READY --> REVOKED: Result access revoked
```

For a `RUNNING` job whose lease expired because a worker died, a reaper transitions it to `RETRY_WAIT`, or `FAILED` if attempts are exhausted. Reclamation must conditionally update on the exact token and expired lease; do not overwrite a lease that was just renewed.

Principles to uphold:

- Clients request an action such as approve or cancel; clients must not submit arbitrary target states.
- Only `QUEUED` can be claimed; an old message must not resurrect `CANCELLED`, `REVOKED`, or `EXPIRED`.
- Only `READY` with a non-expired artifact and sufficient permissions can be downloaded.
- Approval binds to `request_hash` and specific scope. Modifying columns, filters, or recipients after approval must create a new request or re-enter the defined approval workflow.
- If separation of creator and approver is required, enforce `approved_by != requested_by` on the server.
- Cancelling an already `READY` job needs a separate contract, such as returning a conflict and requiring result revocation. Do not report "cancelled" while the file remains downloadable.

Cancellation and publication must race through the same locking or compare-and-set mechanism. If cancellation wins, the worker cannot publish. If publication wins, the system handles it per the policy for ready results. This is a well-defined race outcome, not a last-write-wins status update.

## 7. Authorization across time, objects, and tenants

### 7.1. Evaluation checkpoints

| Checkpoint | Question to answer |
|---|---|
| Job creation | Is this user allowed to export this report type, scope, and data fields? |
| Approval | Does the approver have authority over this exact request, and is separation of duties met? |
| Start or retry | Is the requester still active, in the tenant, and sufficiently authorized? Is approval still valid? |
| Reading each data chunk | Are tenant, row scope, and column list predicates applied in the actual query path? |
| Result publication | Is the job still permitted to complete, does the worker still hold the lease, and does generated data still match policy? |
| View status, cancel, download | Is the current caller permitted to perform the action on this specific job? |

The status endpoint can also leak customer names, order counts, filters, row counts, or denial reasons. Protect it as a data-bearing resource, even before a file exists.

### 7.2. Choosing a policy when permissions change

Two interpretations must be distinguished:

- **Current permissions:** execution and download depend on current permissions. This is the default choice in this example.
- **Time-bounded business delegation:** the system explicitly issues an independent grant bounding report type, scope, recipients, expiration, and revocability. The job may use the grant under a dedicated policy even after the initial login session ends.

An old role copy or JWT in a message is not a properly designed business delegation grant. Even with delegation, define what happens if the requester is locked or the tenant is suspended.

Under the current-permissions policy, the execution scope can be expressed as:

```text
execution_scope =
    accepted_scope
    ∩ currently_permitted_scope
    ∩ tenant_data_scope
```

The intersection prevents expansion if the user receives extra permissions after creating the job. However, silently narrowing a report can corrupt its business meaning. For example, a reconciliation report missing a branch can show wrong totals. For reports requiring completeness, transition to `REVOKED` or require job recreation instead of exporting a partial set without clear notice.

### 7.3. TOCTOU gaps must be described honestly

Checking permissions before running and before publishing reduces risk, but does not automatically create atomicity across a remote policy service, database, and object storage.

For strict revocation requirements, a `security_epoch` stored alongside job orchestration can be used. Any relevant permission change updates that epoch; publication locks or checks the epoch in the same transaction as the state transition. If permissions come from an external system, specify synchronization lag and fail-closed behavior when permissions cannot be determined.

If checking only between chunks, revoked permissions may go unnoticed until the next chunk. Files under construction must stay private; upon detecting a permission change, stop and discard the result instead of allowing downloads of partially built output. If policy even forbids continuing reads immediately upon revocation, enforce blocking at the data access layer or use tighter synchronization rather than merely adding a check in the worker.

Bytes already downloaded by the user cannot be recalled. The security contract must distinguish "blocking new download requests", "interrupting an active stream", and "recalling received data".

## 8. Transactions and outbox: keep jobs and events consistent

A naive pair of operations contains a dual-write bug:

```java
jobRepository.insert(job);
queue.publish(job.id());
```

If the database commits and the process crashes before publishing, the job gets stuck. If publishing happens before commit, a worker might run a nonexistent job or one whose transaction later rolls back.

Transactional outbox stores the job and event-sending intent in the same transaction. A relay forwards only committed records while tolerating duplicate deliveries. That is the purpose of an outbox and why consumers still need idempotency. [AWS — Transactional outbox pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html)

```text
BEGIN
  check creation permissions and normalize request
  check/bind idempotency key
  reserve quota via atomic update
  INSERT export_job
  if job can run immediately:
      INSERT outbox_event
  save idempotency key -> job_id mapping
COMMIT
```

If the job requires approval, store only `PENDING_APPROVAL`. Transitioning `PENDING_APPROVAL -> QUEUED` and writing the outbox record occur later in the approval transaction. That ensures a worker never receives an execution trigger before approval commits.

Do not keep a transaction open across many minutes of data export. Short transactions are used for job creation, claiming, lease renewal, cancellation, publication, and quota settlement. Reading report data uses a separate snapshot or pagination strategy.

The relay must not mark an event as sent before broker confirmation. If the relay sends successfully and crashes before recording it, the next run may resend; this is normal and must be tolerated by the consumer design.

## 9. API idempotency and worker idempotency are two distinct problems

### 9.1. API: retrying an export-creation intent

A client may not know whether the first request succeeded due to a dropped connection. `Idempotency-Key` lets it resend the same intent without creating extra jobs, deducting quota again, or incurring duplicate charges.

The key should have clear scoping:

```text
UNIQUE (tenant_id, requested_by, operation, idempotency_key)
```

Each idempotency record also stores `request_hash`, `job_id`, creation state, and retention expiration. The hash is computed from normalized content: report type, filters, columns, format, snapshot choice, and relevant semantic versions. Normalization rules must stably handle timestamps, defaults, and ordering only where order is insignificant.

| Situation | Behavior |
|---|---|
| Same key, same content, same context | Return existing job; verify caller is still allowed to view job |
| Same key, different content | Reject with conflict, e.g., HTTP 409 |
| Two requests with same key arrive concurrently | Unique constraint and transaction decide a single job |
| Key belongs to another user or tenant | Do not allow reading their result |
| Key retention expired | Recreate behavior must be documented; do not promise indefinite deduplication |

Do not merely "SELECT to see if key exists then INSERT". Two requests can both read that it does not exist. Nor should you catch a unique error and keep using a transaction already marked aborted by the database; use an appropriate upsert or roll back and read the result in a new transaction.

Idempotency keys are not global abuse prevention. A user can send a thousand different keys, so quotas and rate limits remain necessary.

### 9.2. Worker: duplicate delivery and retries after failure

The broker can redeliver a message after a timeout, or a worker can crash after publishing results but before ACKing. Ensure a job has at most one active valid business outcome, even though technical work may execute multiple times.

Do not mark `eventId` as "processed" immediately upon starting a long export. If the worker crashes mid-way, redelivered messages would be ignored and the job would never finish. Use job state, leases, and durable completion records; mark an effect completed only when the corresponding effect has committed.

A message can be handled as follows:

| Re-read state | Handling |
|---|---|
| `QUEUED`, matching dispatch version | Attempt atomic claim |
| `RUNNING`, lease still valid | Do not run another instance; recovery relies on lease and reaper |
| `READY` or terminal state | Do not regenerate file; finish message per broker policy |
| `RETRY_WAIT` | Only scheduler may move back to `QUEUED` when due |
| Missing job, invalid schema, or wrong version | Classify error, audit, and quarantine if needed; never construct a job from payload |

ACKing must not destroy recoverability. If a duplicate delivery is ACKed while the job is running, the lease reaper must still find stalled jobs and reschedule them from durable data.

## 10. Claim, lease, and fencing to block stale workers

A valid message does not guarantee a worker is the only process running. Claiming must be an atomic transition on job state.

The SQL below illustrates the idea:

```sql
UPDATE export_job
SET state = 'RUNNING',
    lease_token = :new_token,
    lease_until = :new_lease_until,
    attempt_count = attempt_count + 1,
    version = version + 1
WHERE job_id = :job_id
  AND state = 'QUEUED'
  AND dispatch_version = :message_dispatch_version
  AND attempt_count < max_attempts;
```

Only the worker that updates exactly one row may run. The server issues a fresh, non-reused token for each claim. Lease timestamps should rely on the database clock or a unified time source; avoid letting worker clock skew decide ownership.

Renewal is also conditional:

```sql
UPDATE export_job
SET lease_until = :new_lease_until
WHERE job_id = :job_id
  AND state = 'RUNNING'
  AND lease_token = :lease_token
  AND lease_until > :db_now;
```

If 0 rows are updated, the worker must consider ownership lost. It must not proceed to publish even if file building is nearly complete.

Contention example:

1. Worker W1 claims token L1, then freezes.
2. L1 expires; the reaper schedules the job for retry.
3. Worker W2 claims token L2 and builds artifact A2.
4. W1 resumes and finishes building artifact A1.
5. The token condition blocks W1 from publishing A1.

Database tokens only block state updates; they do not automatically stop an in-flight object storage write. Therefore, each attempt must write to an isolated, immutable, server-generated key:

```text
private-exports/{tenant-id}/{job-id}/{attempt-token}/{random-artifact-id}
```

Never let W1 and W2 overwrite a shared key like `exports/{job-id}.csv`. The Download API only serves the artifact linked from the `READY` job; other artifacts remain private and are garbage-collected later. If an external operation must use a shared resource, that resource must support fencing or equivalent conditional writes.

## 11. Reading data: preserving exact scope and report meaning

### 11.1. Do not let broad worker privileges expand results

A worker may use a service account to connect to the database, but export queries must still include the job's tenant and business scope.

```sql
SELECT o.id, o.paid_at, o.net_amount
FROM orders o
WHERE o.tenant_id = :trusted_tenant_id
  AND o.branch_id IN (:authorized_branch_ids)
  AND o.paid_at >= :from_time
  AND o.paid_at < :to_time_exclusive
  AND o.id > :last_seen_id
ORDER BY o.id
LIMIT :chunk_size;
```

This is a keyset pagination example for a dataset with a specific consistency contract; `IN` parameter lists and `LIMIT` must be bound safely per the library used. Never build SQL from client-supplied column names or expressions.

For child tables and joins, enforce tenant constraints on the actual relationship. Joining only on a reference code that is not globally unique can pull another tenant's data into the report. When scope is expressed via membership relationships, prefer query-layer checks or `EXISTS` over loading a broad dataset into memory and filtering afterward.

Additional measures:

- Select only columns in the allowlist for the report type and field permissions.
- Never use `SELECT *`: adding a sensitive column to the schema must not silently alter exports.
- If using row-level security, set and clear tenant context properly with connection pools; never let a previous job's connection session leak into the next job.
- Do not write unauthorized data into temporary files and strip it out at the end.
- Apply formatting controls such as handling CSV cells that could be interpreted as formulas per product policy. This is an additional output defense; it does not replace authorization.

### 11.2. Distinguish data snapshots from permission snapshots

"Capturing permissions at job creation" and "capturing data for report consistency" are two separate decisions.

| Data mode | Meaning | What to watch out for |
|---|---|---|
| Live at execution | Report reflects data when the worker executes | Must communicate timestamp; data may differ from when the user clicked export |
| Snapshot or versioned data | Report is fixed to a specific data image | Requires ability to query that image and retention bounds |
| By business cutoff | E.g., closed ledger for October | Must rely on a data model ensuring immutability or valid history |

A `created_at <= cutoff` predicate usually only excludes newer records; it does not restore values before a record was updated or deleted. Similarly, keyset pagination advances through a dataset, but does not by itself provide a consistent snapshot.

Very long snapshot transactions can incur operational cost. You can use reporting replicas, versioned tables, pinned source manifests, or database-supported snapshot mechanisms. Regardless of approach, having a data snapshot does not automatically allow someone who lost permissions to download data inside that snapshot.

### 11.3. Size-based approval thresholds must hold at runtime

If the API estimates 90,000 rows and lets the job run without approval, but by runtime the dataset has grown to 150,000 rows, the worker must not ignore the 100,000 threshold.

You can pin the source set via snapshot, require approval based on the request's maximum, or stop before crossing the threshold and trigger the appropriate approval workflow. Do not silently publish the first 100,000 rows when the user expects a complete report.

## 12. Artifact publication is a separate business decision

Successfully writing an object does not mean the job is `READY`. The file must pass through a publication step after contents and business conditions are verified.

Recommended sequence:

1. Worker builds the file chunk by chunk into a private area, checking lease, state, and limits during execution.
2. Complete upload and verify size, row count, and checksum per storage mechanism.
3. Re-evaluate permissions, approval, scope, and data consistency conditions.
4. In a short transaction, lock or reconcile the job along with required security versions.
5. Verify `RUNNING`, matching token, valid lease, not cancelled, within deadline, and valid approval.
6. Link the immutable artifact to the job; transition to `READY`, settle quota, and record completion events in the same transaction.
7. After commit, acknowledge the message. Notifications, if any, go through the outbox and do not contain the file or privileged download URLs.

The publication condition looks like:

```sql
UPDATE export_job
SET state = 'READY',
    artifact_id = :artifact_id,
    row_count = :actual_rows,
    byte_count = :actual_bytes,
    finished_at = :db_now,
    expires_at = :artifact_expires_at,
    lease_token = NULL,
    lease_until = NULL,
    version = version + 1
WHERE job_id = :job_id
  AND state = 'RUNNING'
  AND lease_token = :lease_token
  AND lease_until > :db_now
  AND version = :expected_job_version;
```

This SQL only represents state and ownership guards. Checking approval, security epoch, limits, and artifact binding must reside in the transaction mechanism described above; do not assume those conditions hold merely because the SQL update succeeded.

If 0 rows are updated, the artifact is not released. Delete only the artifact belonging to the failed unreferenced attempt; never delete "the job's file" via a shared key.

There is no default atomic transaction across a database and object storage. Possible outcomes include:

| Failure point | Safe outcome to achieve |
|---|---|
| Upload incomplete, worker dies | No download result; abort multipart upload or clean up temp parts |
| Upload complete, publication transaction fails | Orphan object remains private and is garbage collected |
| Publication commits, worker dies before ACK | Redelivery sees `READY` and does not create a new artifact |
| DB commits, commit response lost | Re-read state and bindings before deciding to delete or retry |
| Published artifact inaccessible | Download returns controlled error; reconciliation handles it rather than falling back to an arbitrary object |

Watch out for ambiguous commit outcomes: do not immediately delete the artifact in a `catch` block. The transaction may have committed. Garbage collection must check whether the artifact is referenced and wait an adequate grace period to avoid racing with an in-progress publication.

## 13. Java processing skeleton for workers

The example below highlights where controls go. Repository methods must guarantee the atomicity stated in the contract, rather than being separate read-then-write commands.

```java
void handle(ExportMessage message) {
    // Load configuration and identity from durable job, not from roles in the message.
    Optional<ExportLease> claimed = jobs.tryClaim(
        message.jobId(),
        message.dispatchVersion(),
        clock
    );

    if (claimed.isEmpty()) {
        jobs.classifyDuplicateOrStaleDelivery(message);
        return;
    }

    ExportLease lease = claimed.get();

    try {
        ExportPlan plan = policy.authorizeExecution(lease.job());

        ArtifactCandidate artifact = exporter.writePrivate(
            plan,
            lease.attemptArtifactKey(),
            () -> {
                jobs.requireLeaseAndAllowedState(lease);
                policy.requireExecutionStillAllowed(plan);
                limits.requireWithinBudget(lease.jobId());
            }
        );

        // Re-check after all data has been generated.
        PublicationDecision decision =
            policy.authorizePublication(plan, artifact);

        // Short transaction: state, token, lease, epoch/approval,
        // artifact binding, quota, and completion outbox.
        jobs.publishIfStillAllowed(lease, artifact, decision);

    } catch (AuthorizationRevokedException e) {
        jobs.revokeIfOwned(lease, e.reasonCode());
    } catch (CancellationObservedException e) {
        jobs.cancelIfOwned(lease);
    } catch (TransientExportException e) {
        jobs.scheduleRetryIfOwned(lease, e.reasonCode());
    } catch (PermanentExportException e) {
        jobs.failIfOwned(lease, e.reasonCode());
    }
}
```

Parts that must be implemented clearly when using this skeleton:

- `authorizeExecution` produces a query plan with authorized tenant, scope, and columns; it does not merely return a boolean.
- `PublicationDecision` binds to the request, artifact, permission version, and expiration. An old allow decision must not be reused after job conditions change.
- Terminal methods act only while the worker still owns the lease. If ownership was lost, the worker stops; it must not overwrite a newer worker's result with `FAILED`.
- Handling unexpected errors must preserve recoverability via the broker or lease reaper; never ACK and leave a job stuck in `RUNNING`.
- The broker adapter ACKs only after the processing outcome is durably saved. If recording a retry fails, do not treat the message as handled.
- `finally` only closes streams and local resources. Deleting remote artifacts uses a reference-checking workflow, even when commit outcomes are uncertain.

## 14. Retries, cancellation, and quotas must not break invariants

### 14.1. Classify errors before retrying

| Error type | Handling |
|---|---|
| Transient network drop, storage service overload | Bounded retry with backoff and jitter |
| Requester lost permission, approval revoked | `REVOKED`; do not auto-retry waiting for permissions to return |
| Invalid filters or format | `FAILED`; requires a new request |
| Size or time limit exceeded | Terminate with clear reason code; do not publish contract-violating truncated report |
| Lost lease | Stop publication; reaper decides next execution |
| Poison message, unsupported schema | Quarantine or dead-letter, no infinite loop |

Retries must be persisted with `next_attempt_at`, attempt count, and a new dispatch version upon redelivery. A client-crafted "retry now" message has no authority to reopen a terminal job.

Dead-letter queues are not security bypass mechanisms. When operations replay messages, the worker still re-reads the job, permissions, and state. Operations accounts must not turn replays into a way to skip approvals.

### 14.2. Cancellation must have a clear linearization point

For a running job, the cancel endpoint can atomically transition `RUNNING -> CANCEL_REQUESTED`. Once this transition commits, the publication condition `state = 'RUNNING'` no longer holds.

Workers check for cancellation requests between chunks to stop early. If a worker crashes, the reaper observes `CANCEL_REQUESTED`, transitions it to `CANCELLED`, and releases the reservation exactly once.

Do not merely delete the message from the queue or set an in-process flag. The message may already be processing, redelivered, or sitting in a retry queue.

### 14.3. Quotas must prevent races and measure actual cost

Apply limits per both user and tenant:

- Number of accepted jobs within a time window.
- Number of pending-approval, queued, and running jobs.
- Maximum rows, bytes, runtime, and processing resources.
- Total artifact storage size and retention period.
- Retry counts along with retry-incurred resource budgets.

A `SELECT count(*)` before creating a job is insufficient against two concurrent requests. Use reservations or atomic counters updated within the job creation transaction; requests sharing an idempotency key do not reserve extra capacity.

Reservations are settled using state or a ledger with unique constraints to prevent double refunds. Refund policies must distinguish billable work from consumed resources: a failed job may still have spent CPU, I/O, and bandwidth. If cancelling always erases all cost tracking, an abuser could repeatedly create and cancel jobs to consume unlimited resources.

Estimated quotas do not replace runtime limits. Workers must count actual rows and bytes, even when data sizes differ from initial estimates.

## 15. Protecting the download endpoint and artifact lifecycle

A download endpoint may look like:

```http
GET /exports/{jobId}/download
```

The server performs:

1. Authenticate caller and determine valid tenant.
2. Look up job within tenant scope; check `export.download` action on that specific job.
3. Verify caller is an authorized recipient. Administrative roles may download on someone's behalf only when policy explicitly permits it.
4. Verify `READY`, expiration, current permissions, approval, and relevant revocation conditions.
5. Look up artifact from published binding; never accept bucket or key from client.
6. Write audit log and serve via gateway or issue short-lived download authority according to sensitivity.

There are two models:

| Model | Characteristics |
|---|---|
| Application-proxied download gateway | Can verify permissions on every new download request; uses bandwidth and must handle streaming/ranges properly |
| Signed URL | Offloads application traffic, but anyone holding the URL may download while it remains valid |

With Amazon S3, a presigned URL is a bearer token and can be used multiple times until expiration. URL lifetime also depends on the signing credentials. Therefore, do not interpret a signed URL as "usable only by the account that created the job" or "single-download only". [Amazon S3 — Download and upload objects with presigned URLs](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html)

When using signed URLs:

- Issue only after checking current download permissions; scope strictly to the exact object and HTTP method.
- Expiration must not exceed the artifact's remaining lifetime or credential validity; for example, product policy might pick 60 seconds.
- Never store URLs in logs, analytics, or notifications. Notifications should direct users only to the authenticated job page.
- Understand that revoking application permissions does not automatically invalidate already-issued URLs. If new downloads must be blocked immediately upon revocation, choose a gateway or a storage mechanism supporting corresponding controls.
- URL TTL usually governs request initiation time; do not promise cutting off active transfers at the exact expiry second. S3 allows downloads started before expiration to continue after expiration. [Amazon S3 — Expiration time for presigned URLs](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html#PresignedUrl-Expiration)

Do not use a "single use" token that merely redirects to a multi-use URL if the real business requirement is single-download control. Token consumption and content streaming need separate contracts, covering retries and HTTP Range requests.

For expired artifacts, block downloads at the application layer by `expires_at` even if physical deletion has not run yet. Storage lifecycle rules are a cleanup layer; their delay must not extend access rights. If versioning, retention, or backups are enabled, deletion policies must account for copies stored under those mechanisms as well.

## 16. Auditing and monitoring to detect logic abuse

Audits should explain who requested, who approved, what scope was covered, which attempt ran, and why the system allowed or denied it.

Useful events include `EXPORT_REQUESTED`, `EXPORT_APPROVED`, `EXPORT_CLAIMED`, `EXPORT_RETRY_SCHEDULED`, `EXPORT_CANCEL_REQUESTED`, `EXPORT_REVOKED`, `EXPORT_READY`, `EXPORT_DOWNLOAD_AUTHORIZED`, `EXPORT_DOWNLOAD_DENIED`, and `EXPORT_EXPIRED`.

Each event may contain:

- Tenant, actor or service actor, job, and correlation ID.
- Prior/new states, request hash, policy version, and approval version.
- Attempt, trace-safe lease identifier, reason code, and timestamp.
- Row count, byte count, and execution duration if known.

Do not log access tokens, signed URLs, full sensitive filters, or file contents. Even request hashes and row counts are metadata requiring authorization when displayed.

Monitor signals such as many distinct keys generating identical reports, high cancellation rates after reading large datasets, jobs repeatedly losing permissions before publication, frequent download denials, and one tenant monopolizing workers.

Distinguish "download authorized" logs from "all bytes transferred". Successfully issuing a URL does not prove the user downloaded it, and starting a stream does not prove the transfer completed.

## 17. Testing business logic attack scenarios

Tests should assert invariants and persistent effects, not just HTTP status codes. For every blocked case, verify job state, linked artifacts, downloadability, and the quota ledger.

| Scenario | Test setup | Expected result |
|---|---|---|
| Identity tampering | Send `tenantId`, `requestedBy`, `approvedBy`, or `state` outside DTO | Does not alter server-decided context or state |
| Exceeding data scope | Request extra branches or sensitive columns | Rejected before building data read plan |
| BOLA on job | Tenant B account calls tenant A's status, cancel, or download | No metadata leaked, no state changed, no file granted |
| Approval bypass | Send queue message for `PENDING_APPROVAL` job | Worker does not claim or read data |
| Self-approval | Creator calls approve when policy requires another approver | Approval denied |
| Modifying after approval | Change filters or columns on an approved request | Does not run under old approval |
| Permission lost while queued | Revoke membership after job creation, before claim | Job exports no data and terminates per revocation policy |
| Permission lost while running | Pause worker at chunk boundary, revoke permissions, resume | Worker stops; no file published |
| Permissions gained while queued | Grant extra branch before worker starts | Report does not auto-expand beyond accepted scope |
| Duplicate API request | Send concurrent requests with same key and content | One job, one reservation, and one corresponding dispatch intent |
| Improper key reuse | Same key with changed columns or filters | Conflict; no second job created |
| Duplicate message | Deliver same event to two workers | At most one valid claim, no two active results |
| Stale worker returns | W1 loses lease, W2 claims, then W1 publishes | W1 is blocked; W2's artifact is not overwritten |
| Cancel races publish | Pause both processes at state update point and release concurrently | Outcome obeys commit point; if cancel wins, no `READY` |
| Crash after upload | Kill worker before publication transaction | Object remains private; reaper recovers, GC cleans exact object |
| Crash after commit | Kill worker after `READY`, before ACK | Redelivery creates no extra artifact or charge |
| Ambiguous commit outcome | Drop publication commit response | Reconciliation does not delete artifact referenced by job |
| Threshold crossed at runtime | Data grows past approval threshold after estimate | Does not export past unapproved threshold |
| Quota race | Send multiple distinct keys right near quota exhaustion | Reservations do not exceed limit |
| Dead-letter replay | Replay message of cancelled or revoked job | Does not revive job |
| Expired file | Keep physical object while setting `expires_at` in the past | Download blocked |
| Already-issued URL | Revoke permissions after issuing signed URL | Behavior matches stated risk window; no false instant-revocation claim |
| Misleading snapshot semantics | Update/delete source data between chunks | Report reflects true consistency mode or fails with reason; does not claim snapshot |

To test race conditions, use latches or barriers in the test harness to pause at deterministic points. For example: let W1 finish uploading without publishing, expire the lease, let W2 finish, and then release W1. This tests fencing conditions far more reliably than random sleeps.

Scenario template:

```text
Given:
  J is RUNNING, token L1
  W1 uploaded A1 but has not published yet

When:
  lease L1 expires and is reclaimed
  J is re-dispatched, W2 claims token L2
  W2 publishes A2 successfully
  W1 attempts to publish A1

Then:
  W1's publication update affects 0 rows
  J remains READY and references A2
  A1 has no download path via API
  J's quota settlement has only one valid effect
  GC does not delete A2
```

The test suite must also cover fail-closed behavior when the policy service fails. Never turn an authorization-check timeout into "let it run to avoid disruption".

## 18. Design anti-patterns to spot quickly

| Convenient-looking shortcut | Business consequence | Fix |
|---|---|---|
| Worker uses admin rights and filters by client input | Exports across tenants or beyond requester scope | Query plan built from job and policy |
| Storing JWT in queue for later execution | Stale permissions, long-lived secrets, hard to revoke | Store identity; evaluate current permissions or dedicated grant |
| Marking job `READY` immediately on upload finish | Publishes after cancellation or revocation | Conditional publication step and artifact binding |
| Fixed object key across all attempts | Stale worker overwrites new result | Dedicated immutable key per attempt |
| Skipping idempotency because queue "never duplicates" | Crash between side effects and ACK causes duplicate effects | Enforce idempotency in business state |
| Replacing quotas with idempotency keys | Every new key incurs additional cost | Atomic quotas and runtime limits |
| Blocking only download while reading over-scoped data | Sensitive data enters workers and temporary files | Restrict directly at source query |
| GC deleting any object without instant reference | Accidentally deletes uploads awaiting publication | Grace periods, artifact states, and reference checks |
| Protecting only the creation endpoint | Leaks metadata or files via auxiliary endpoints | Object-level authorization across entire lifecycle |

## 19. Practice exercise

Design a multi-tenant payroll export flow with the following requirements:

- HR staff may request reports for departments they manage.
- Reports containing bank account numbers require approval by someone else.
- Locked accounts must not start exports or download results.
- Jobs may retry up to three attempts, and results remain available for two hours.
- Each tenant may have at most two concurrent running jobs.

Produce:

1. A list of invariants and an action/permission matrix for create, approve, status, cancel, execute, and download.
2. A state machine with transition conditions; clearly specify cancel-vs-publish races.
3. Schemas for job, idempotency, outbox, and quota reservations with necessary unique constraints.
4. Algorithms for claim, lease expiration, publication, and unreferenced artifact cleanup.
5. At least eight test cases, including two race conditions and one ambiguous commit outcome.

The self-check criterion is whether a stale execution, an expired/revoked permission, or a redelivered message can alter business outcomes outside permitted state transitions.

## 20. Key takeaways

Asynchronous export is a business process stretched across time. Jobs need immutable identity and scope, a state machine, and execution conditions that are re-evaluated.

Outbox protects dispatch intent; idempotency protects against duplicate requests; leases and fencing protect against multiple workers; publication controls when a private file becomes an authorized result. These mechanisms complement each other and do not replace object-level authorization.

A design is complete only when invariants hold across failure paths: permission changes, dropped approvals, cancellations, timeouts, crashes, retries, and downloading expired results.
