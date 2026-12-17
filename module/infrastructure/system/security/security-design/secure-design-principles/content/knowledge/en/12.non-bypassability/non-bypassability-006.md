# Protecting Asynchronous Paths

An application allows users to export reports containing customer data. When a user clicks **Export report**, the API checks permissions and pushes a message `{ tenantId, reportId, email }` to a queue. A worker runs a few minutes later, reads the message, and generates the file. The development team assumes the permission check at the API is sufficient.

However, what happens if the user's permissions are revoked before the worker runs? What if another internal service can publish messages directly to the queue? What if the worker trusts `tenantId` or `email` taken straight from the payload? What if the generated report file lands in a public bucket, even though the initial API checked permissions properly?

These situations point to a design principle: **asynchronous paths are also resource access paths that must be protected**. Routing work through a queue, scheduler, event bus, webhook, or background job must not turn an operation requiring authorization into an operation needing none.

In the *Non-bypassability* chapter of the **Secure Design Principles** module, this lesson focuses on keeping security controls **unbypassable** when work leaves the synchronous HTTP flow. We will apply **least privilege, secure defaults, defense in depth, fail-secure error handling**, analyze trust boundaries, and evaluate architectural decisions **before deployment**.

## 1. What Is Non-bypassability in Asynchronous Processing?

**Non-bypassability** demands that all paths capable of leading to a protected action or data **must pass through mandatory controls**. A well-protected endpoint combined with a worker, cron job, or internal API that performs the same action without checking permissions is a design with a bypass path.

A synchronous flow is usually easy to see:

```text
Client → API → authenticate → authorize → operate on resource → return result
```

In an asynchronous flow, there are multiple boundaries and points in time:

```text
Client → API → create job → queue/broker → worker → database/storage/partner
                    (t0)             (t1)              (t2)
```

Three independent questions must be answered:

1. **Who is allowed to initiate the job?** Is the API, service, or scheduler genuinely authorized to create jobs for this task and resource?
2. **Who is allowed to execute the job?** Does the message-consuming worker hold a workload identity and access permissions scoped properly? Is the job still valid when processing begins?
3. **Who is allowed to access the result?** Are generated files, notifications, transactions, or data changes protected for the exact object, recipient, tenant, and lifecycle?

A check at the job-creation step **does not automatically protect** all execution paths and result-access paths.

### What Do Asynchronous Paths Include?

| Processing path | Example | Control-bypass risk |
| --- | --- | --- |
| Job queues | CSV exports, sending emails, image processing | Worker trusts self-declared data or runs with overly broad permissions |
| Event bus / pub-sub | `order.created`, `role.changed` events | Producer forges events or consumer applies improper side effects |
| Scheduled jobs / cron | End-of-day reconciliation, periodic data deletion | Task has system-wide scope, lacks owner or policy |
| Workflows / orchestration | Payments, approvals, resource provisioning | Downstream step fails to verify state or permissions from prior step |
| Inbound webhooks | Partner reporting payment status | Data sent from the Internet is treated as a trusted command |
| Outbound callbacks / webhooks | Sending notifications to customer endpoints | Leaking secrets, sending out-of-scope data, or calling unintended targets |
| Retries / dead-letter queues | Re-sending failed jobs, manual handling | Stale job replayed after permissions expired or changed |
| Batch / migrations / admin scripts | Bulk resource modifications | Direct DB path bypasses API policy |

Not every job represents a user action. Some jobs are proactively created by the system under policy, such as deleting expired data. Even then, **workload identity, task scope, trigger source, and data boundaries** must be clearly defined.

## 2. Separating Three Identity Layers: Requester, Producer, and Executor

A common mistake is treating "the worker runs in the backend" as proof that the worker has permission to do everything. Yet within a given job, there are at least three distinct roles:

- **Requester / initiating principal:** the user or service requesting the task.
- **Producer:** the component placing the work onto the broker or storing the job record.
- **Executor / consumer:** the workload reading the work and executing it.

For example, user A clicks export invoices. The `reports-api` API creates a job and the `export-worker` service processes it. The distinct authorization questions are:

| Role | Identity to verify | Permissions to check |
| --- | --- | --- |
| User A | Principal from verified session/token | Allowed to create an export for the selected invoices? |
| `reports-api` | Service identity of the API | Allowed to write jobs to the export topic/queue and create scoped job records? |
| `export-worker` | Workload identity of the worker | Allowed to read that queue, read report data, and write objects under the target prefix? |

**Workload identity does not replace the requester's business permissions.** A worker holding technical permission to read the invoices table does not mean it may produce a global export just because a payload asks for it.

Conversely, **the requester's permissions do not replace the worker's technical permissions**. If a user is permitted to export one report, yet the worker uses an admin credential able to export all data, a bug in the worker still carries an oversized blast radius.

### Trust Flow Diagram

```mermaid
flowchart LR
    U[User / Client] -->|Untrusted request| API[API: Authn + Authz]
    API -->|Create verified job| J[(Job store)]
    API -->|Notify jobId| Q[Queue / Broker]
    Q -->|Message alone is insufficient proof| W[Worker: verify job + policy]
    W -->|Restricted read permission| DB[(Database)]
    W -->|Restricted write permission| S[(Private object storage)]
    W -->|Status + audit| J
    U -->|Request result download| DL[Download API: check permissions]
    DL --> S
```

In this diagram, the message on the broker **does not carry full authority on its own**. The worker must cross-check the job against state recorded in a trusted source and execution policy. The queue is a dispatch mechanism, not an independent authorization source.

## 3. Threat Model: How Async Becomes a Bypass Path

| Scenario | Flawed assumption | Potential impact | Design control |
| --- | --- | --- | --- |
| Direct message sent to broker | "Only the API knows the queue" | Unauthorized job created bypassing HTTP authorization | Broker ACLs, workload identity, verify job record at worker |
| Self-declared `tenantId` or `isAdmin` | "Payload came internally so it's trusted" | Cross-tenant access, privilege escalation | Tenant and scope determined from trusted sources |
| Job runs after permissions lost | "Approved at t0 is valid forever" | Exporting or editing data post-revocation | Validity-timing policy, recheck or bounded grants |
| Message replayed multiple times | "Queue delivers exactly once" | Duplicate refunds, emails, or commands | Idempotency, durable state, anti-replay |
| Payload altered after approval | "Job ID matches so content matches" | Swapping recipient, amount, or resource | Bind to job record, immutable version/digest |
| Over-privileged consumer | "The worker is trusted" | Reading/deleting outside task scope | Least-privilege DB/IAM roles, scoping, tenant isolation |
| DLQ replayed unchecked | "The message was valid before" | Executing expired or canceled jobs | Re-authorization and state checks on replay |
| Public export files | "Input was already authed" | Exposing output to unauthorized parties | Private buckets, download permissions, TTL, revocation policy |
| Forged webhook | "An event arrived so the partner sent it" | Corrupted status or transaction updates | Origin authentication and object/state binding |
| Policy service failure | "Let it run so the queue doesn't jam" | Large-scale fail-open | Do not execute, bounded retries, alerts/DLQ |
| Job sent directly by admin tool | "Ops scripts are exempt" | Bypassing normal control flows | Least privilege, monitored break-glass, shared policy |

**Critical assumption:** broker ACLs help limit who may publish/consume; they **do not prove every message sent by a configured producer is valid from a business standpoint**. A producer can have bugs, be compromised, or be used in a new flow missing checks.

## 4. At Enqueue Time: Check Permissions Before Creating Work

The request-receiving API step is usually the first point checking identity and object-level permissions. For invoice exports, check:

1. Actor is authenticated with a valid account/session.
2. Actor holds `invoice.export` permission, not just `invoice.read` if policy distinguishes the two actions.
3. The set of invoices or filters belongs to the allowed tenant and scope.
4. Record count, fields, classification level, and export quota are valid.
5. Destination, format, and storage target are constrained; never directly trust arbitrary bucket/path names sent by clients.
6. Any evaluation result other than `ALLOW` must not create an executable job.

Bad example:

```ts
// WRONG: Client decides the worker's tenant and scope.
app.post("/exports", requireLogin, async (req, res) => {
  await queue.send({
    tenantId: req.body.tenantId,
    query: req.body.query,
    outputBucket: req.body.outputBucket,
    approved: true
  });
  return res.sendStatus(202);
});
```

`requireLogin` has not checked permissions on the dataset or export target. The worker can become a tool used to read data unlawfully, even if the client cannot connect to the database.

### Designing a Scoped Job Record

A **trusted server-side job record** can serve as the contract for the worker, instead of passing all authority in the payload:

```json
{
  "jobId": "exp_941",
  "type": "INVOICE_EXPORT",
  "requestedBy": "user_62",
  "tenantId": "tenant_A",
  "scope": {
    "invoiceIds": ["inv_A_11", "inv_A_12"],
    "fields": ["number", "date", "total"]
  },
  "authorizationModel": "RECHECK_AT_EXECUTION",
  "status": "PENDING",
  "expiresAt": "2026-12-03T12:00:00Z",
  "version": 1
}
```

Fields `requestedBy`, `tenantId`, and `scope` must be verified by the API and written to a trusted data store. `jobId` is not a license on its own: knowing a job ID must not allow changing scope, canceling someone else's job, or downloading their output.

A job record should contain **fixed task type, requester, tenant, resource/action/scope, content version, expiration, and status**. Approval, policy, and audit contexts can be added when needed. Structure should fit the task, avoiding storing long-lived user access tokens or unnecessary secrets in the record.

### Queue Carries Only a Minimal Reference

```json
{
  "jobId": "exp_941",
  "type": "INVOICE_EXPORT",
  "schemaVersion": 1
}
```

A minimal queue message reduces sensitive data in the broker, yet **is not enough on its own to prevent spoofing**: the worker must verify allowed queue/source and read the active valid job record. If an attacker can create job records using broad DB permissions, limiting payloads is insufficient. Record creation/modification permissions must also be restricted.

## 5. At Execution Time: Do Not Infer Permission from Job Existence

When a worker receives `jobId`, it must verify the job against an authoritative source before any side effect.

### Recommended Flow

```mermaid
flowchart TD
    Q[Worker receives jobId] --> A{Valid source and job type?}
    A -->|No| X[Reject / quarantine / audit]
    A -->|Yes| J[Read trusted job record]
    J --> B{Job still valid, right state, right scope?}
    B -->|No| X
    B -->|Yes| C{Execution-time policy allows?}
    C -->|No or unknown| X
    C -->|Yes| L[Claim job atomically]
    L --> D[Fetch exact in-scope data]
    D --> E[Write result to private, permission-scoped location]
    E --> F[Update status, audit, emit notification]
```

The exact order between **claim** and **permission check** depends on transaction/lease design to prevent multiple workers processing concurrently. For example, a transitional state can be claimed first and permissions evaluated within the lease; however, **no irreversible side effect may occur before permissions and state are verified**.

### Worker Pseudocode

```ts
// Pseudocode: functions must be implemented with real transactions/IAM/policy.
async function handleExportJob(message, workerIdentity) {
  assertTrustedWorkload(workerIdentity, "export-worker");
  const jobId = parseJobId(message?.jobId);
  if (!jobId || message.type !== "INVOICE_EXPORT") {
    throw new InvalidJobMessage();
  }

  // Claim atomically to prevent two workers starting concurrently.
  const lease = await jobStore.claimPending(jobId, {
    allowedType: "INVOICE_EXPORT",
    expectedStatus: "PENDING",
    leaseOwner: workerIdentity.id
  });
  if (!lease) return; // Already processed, canceled, or invalid.

  try {
    const job = await jobStore.readTrustedSnapshot(jobId, lease);
    if (!job || job.expiresAt <= nowUtc()) {
      return await jobStore.markRejected(jobId, lease, "EXPIRED");
    }

    // Require an explicit decision at execution time.
    const permission = await policy.evaluate({
      principalId: job.requestedBy,
      action: "invoice.export",
      tenantId: job.tenantId,
      resourceScope: job.scope,
      executionContext: { jobId, policyMode: job.authorizationModel }
    });
    if (permission !== "ALLOW") {
      return await jobStore.markRejected(jobId, lease, "NOT_AUTHORIZED");
    }

    // Data access continues enforcing tenant, ID list, and allowed fields.
    const rows = await invoiceRepo.readForExport({
      tenantId: job.tenantId,
      invoiceIds: job.scope.invoiceIds,
      allowedFields: job.scope.fields
    });

    await privateStorage.putExport({
      objectKey: safeServerGeneratedObjectKey(job),
      rows,
      tenantId: job.tenantId,
      jobId
    });

    await jobStore.markCompleted(jobId, lease);
  } catch (error) {
    await jobStore.markRetryableOrFailed(jobId, lease, error);
    throw error; // Broker retry/ack per defined operational contract.
  }
}
```

**Example limitations:** this is not production code. A real system must define lease renewal/expiration, ack semantics, failure handling after writing the object but before `markCompleted`, protecting sensitive data in exceptions, runtime limits, quotas, and cleaning up outputs when jobs are canceled. `policy.evaluate` needs sufficient resource metadata and state per policy; self-declared numeric IDs or tenant strings must never be treated as proof of permission.

Also evaluate **worker abuse potential after compromise**: even for valid jobs, the worker account should not hold read/delete permissions over every tenant if the design allows further restriction via IAM/DB, task-scoped roles, views, or data policies.

## 6. Permissions at t0 vs. t1: When to Re-Check?

This is the most critical architectural decision for long-running jobs. A user valid when creating a job at `t0` may be removed from the tenant or have permissions revoked before the job runs at `t1`.

**No single rule fits every job type.** Clearly specify the authorization model and the impact of permission revocation.

| Model | Meaning | When appropriate | Risks to control |
| --- | --- | --- | --- |
| **Recheck at execution** | Re-verify permissions or grant validity before running | Private data exports, sensitive operations, delayed jobs | Policy service availability; handling role/object changes |
| **Scoped durable authorization** | At creation, issue a bounded, expiring job authorization verified at runtime | Approved workflows that must complete even if proposer switches roles | Grant cannot expand; revocation/expiry/approval and audit |
| **System-owned scheduled task** | Workload exercises separately defined system permissions, not acting on behalf of arbitrary users | Retention cleanup, scheduled backups/reconciliation | Scoped job identity and system permissions, clear owner and schedule |
| **Re-approval on sensitive changes** | When data state/content changes, require re-approval | Payments, permission changes, fund transfers | Approval must bind to exact object version and actor |

**Example:** customer data export jobs should typically check permissions at execution time so revocation takes effect before generating exports. Conversely, an already workflow-approved payment command can execute under **approved workflow authority** rather than solely the proposer's current role—provided limits exist on amount, recipient, content version, expiration, cancellation rights, and approval evidence.

### Do Not Store User Access Tokens as Permanent Licenses

Storing user access tokens in a queue for workers running hours later creates problems: tokens can expire, leak in brokers/logs, carry inappropriate audiences, and fail to represent exact job permissions. Instead of reusing tokens arbitrarily, design **scoped job delegation** or re-check the principal against trusted authority sources.

If the system uses a dedicated delegation token for jobs, it must have commensurate **audience, scope, resource, expiration, transit/storage protection, and revocation mechanisms**. That token is a real credential, not a plain `approved=true` string.

### Race Conditions Between Recheck and Side Effects

Immediately after policy returns `ALLOW`, permissions or object state can change. For sensitive operations, design:

- Atomic state checks and state transitions, bound to version/lease where possible.
- Validity rules for permissions while a job is actively executing.
- Re-checking close to irreversible side effects, or using approvals/grants bound to frozen data versions.
- Never assume a database transaction protects external actions like transferring funds or sending emails.
- Cancellation, compensation, or reconciliation mechanisms when permissions are revoked mid-job.

Complete mediation and non-bypassability relate here: **every access point needing protection must enforce appropriate policy**, not necessarily calling a PDP over the network at every step regardless of semantics.

## 7. Message Integrity: Do Not Let the Queue Decide Business Logic

Messages can be duplicated, altered, sent by unintended producers, or pass through operational/recovery paths. Workers must never assume having a message equals having permission.

Controls to consider:

1. **Broker ACLs:** only approved producers may publish to specific topics/queues; consumers may read only required queues. Use distinct identities per environment and workload.
2. **Protected connections:** TLS and appropriate machine/service authentication; never send credentials in cleartext.
3. **Schema and versioning:** accept only valid job types and fields; limit sizes, formats, item counts, action types, and destinations.
4. **Source of truth:** use an authoritative job store or business state to verify scope and status instead of self-declared payload flags.
5. **Anti-tampering and anti-replay:** if messages traverse insufficiently trusted parties, use appropriate origin/integrity verification, event IDs, expiration, and deduplication checks.
6. **Worker permissions:** even if a malicious message reaches a consumer, the worker holds only necessary technical permissions, with data layers continuing to enforce scope.
7. **Observability:** log producer identity, queue, jobId, decision state, schema errors, and retry counts; avoid logging payloads with unnecessary sensitive data.

### Do Not Treat Signatures as Business Authorization

A validly signed message proves it came from the holder of the signing key and was not altered within the signature's scope; **it does not prove the content is authorized per resource**. A producer holding a valid key can still have bugs, exceed authority, or emit out-of-task jobs.

Conversely, merely checking a payload field `source: "billing-api"` is meaningless if callers can set that field themselves.

## 8. Anti-Replay, Deduplication, and Side Effects

Common brokers may deliver messages **at-least-once**, retrying on worker failures or delayed acks. A message may be redelivered; multiple workers may process near-concurrently; or an operator may replay messages from a DLQ.

If jobs are only marked `processed` in memory, restarts wipe that state and work may execute again.

### Distinguishing Three Concepts

| Concept | Meaning | Illustrative mechanism |
| --- | --- | --- |
| **Deduplication** | Recognizing duplicate messages or jobs | Event/job ID, durable state |
| **Idempotency** | Re-executing the same request causes no unintended extra side effects | Provider idempotency keys, unique constraints |
| **Authorization freshness** | Permissions remain valid when re-processing | Checking state, expiration, permissions, and approval at appropriate times |

Deduplication alone does not guarantee idempotency. For instance, a worker updates status to `COMPLETED` after refunding, yet crashes before writing; on retry, without an idempotency key with the payment provider, the transaction may execute a second time.

### Job State Diagram

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Leased: Worker claims
    Leased --> Completed: Side effect confirmed
    Leased --> Retryable: Transient failure
    Retryable --> Leased: Retry with re-verification
    Pending --> Cancelled: Valid cancellation
    Retryable --> Cancelled: Canceled / expired
    Leased --> Reconcile: External outcome unclear
    Reconcile --> Completed: Reconciliation succeeded
    Reconcile --> Failed: Reconciliation failed
    Pending --> Rejected: Insufficient permissions
    Leased --> Rejected: Permissions lost / invalid job
```

**Note:** for external operations already executed, a job cannot simply transition to `Cancelled` because the user lost permissions. The job must reflect reality, reconcile consequences, and prevent further execution. For payments, record provider results, curb reckless retries, and design idempotency per the actual contract.

### SQL Claim Example

```sql
-- Illustrative PostgreSQL sketch for state-based job claiming.
-- Must use least-privilege DB permissions and separate lease/recovery mechanisms.
UPDATE export_jobs
SET status = 'RUNNING',
    lease_owner = $2,
    lease_until = $3,
    attempt_count = attempt_count + 1
WHERE job_id = $1
  AND status = 'PENDING'
  AND expires_at > CURRENT_TIMESTAMP
RETURNING job_id, tenant_id, requested_by, authorization_model;
```

If zero rows are returned, the worker must not fall back to processing "from the payload." Real systems must handle expired lease recovery, attempt limits, conditional state transitions, and preventing two workers from causing unintended side effects.

## 9. DLQs and Operational Tools: Often-Forgotten Bypass Paths

A **Dead-letter queue (DLQ)** holds failed jobs, often replayed manually after fixing bugs. This is an easy place to accidentally bypass policy:

- A job denied for missing permissions is replayed using admin privileges.
- A job holds an expired token/grant, yet the replay tool checks only schema.
- An engineer edits `tenantId` or `amount` directly in the message to "get it through."
- The DLQ contains sensitive data and grants broader read permissions than the main queue.
- An ops tool has a "Force execute" button with no audit, skipping state and approval checks.

Recommended rules:

1. Treat replay as **re-submitting work to the execution point**, still checking origin, state, scope, and expiration.
2. Distinguish transient retryable errors from **permanent permission denials**; never loop non-compliant requests endlessly.
3. When payload edits are needed, create **a new job with explicit permissions and approval evidence** instead of silently editing old messages.
4. Operational tools have dedicated identities, task-scoped permissions, auditing, and potentially independent approval for sensitive actions.
5. DLQs, logs, and dashboards must protect data and avoid storing unnecessary access tokens.

Never label every authorization failure as a transient error merely to avoid failed jobs. A secure system must be able to **deny intentionally** and inform operators appropriately without leaking secrets.

## 10. Transactional Outbox and Reliable Job Ordering

When an API writes a job to the database and publishes to a queue in two separate operations, the following can happen:

- **DB commit succeeds, queue publish fails:** work was accepted, yet workers never see it.
- **Queue publish succeeds, DB rollback:** a message exists with no valid job record.
- **Publish retry:** creates multiple messages for the same job.

The **transactional outbox** pattern helps by writing **business state changes and an "event to emit" record within the same DB transaction**, while a separate publisher reads the outbox and pushes messages to the broker. Workers must still handle duplicates safely.

```mermaid
sequenceDiagram
    participant U as Client
    participant A as API
    participant D as Database
    participant P as Outbox publisher
    participant Q as Broker
    participant W as Worker
    U->>A: POST /exports
    A->>A: Authenticate and check job-creation permissions
    A->>D: Transaction: save job + outbox record
    D-->>A: Commit
    A-->>U: 202 + jobId
    P->>D: Read committed outbox
    P->>Q: Publish jobId
    Q->>W: Deliver jobId
    W->>D: Claim job and verify state/permissions
    W->>W: Execute within allowed scope
    W->>D: Save results and audit
```

Outbox partly solves **reliable job dispatch**, not authentication, authorization, or exactly-once side effects on its own. If a producer can write forged job records, or a worker skips permission checks, outbox does not protect against that.

## 11. Async Paths to Data: DB, Object Storage, and Returned Results

Suppose the worker generates a CSV successfully, yet writes it to a bucket with public read access. The job passed permission checks at the API and worker, yet data still leaks at the output.

### Layer-by-Layer Controls

| Layer | Invariant to uphold | Measures |
| --- | --- | --- |
| API | Only authorized users create scoped jobs | Authentication, object-level authorization, quotas |
| Job store | Tenant/scope/status cannot be arbitrarily altered | DB roles, transactions, versioning, auditing |
| Broker | Only valid producers/consumers connect | Identity, ACLs, TLS, schemas, payload limits |
| Worker | Never executes invalid/unprivileged jobs | Recheck/grants, state, leases, idempotency |
| Data | Worker reads only needed resources | Scoped queries, RLS where suitable, least-privilege DB roles |
| Storage | Exports live in private locations with proper permissions | Private buckets, scoped IAM, server-generated object keys |
| Download | Only authorized subjects download exports | Authz at download or explicitly issued capabilities |
| Cleanup | Exports do not outlive needed lifecycle | Retention, expiry, link revocation, policy-based deletion |
| Audit | Actor and job are traceable across layers | Correlation ID, jobId, decisions, and outcomes |

A **Signed URL** is a form of bearer capability. It can allow downloading data within signature and expiration limits without calling the authorization API on every download. If used, explicitly define this as **intentional delegated authorization**, with appropriate scope/TTL, link leakage risk, revocation capability, and sensitive-data limits. Never issue very long-lived links and assume revoking user API permissions will immediately invalidate those links.

### Worker DB and IAM Permissions

Tenant-scoped data reads can be enforced via query scoping, DB roles, Row-Level Security (RLS), or database isolation depending on architecture. Object write permissions should be restricted by bucket/prefix or job identity where infrastructure supports it. Code running in workers can have bugs; **defense in depth** reduces those bugs' blast radius.

However, if a worker uses a DB role that bypasses all policies and an access key able to delete every bucket, logic checks inside the worker become nearly the sole defense when the worker is compromised.

## 12. Webhooks Are Also Asynchronous Paths Needing Protection

Webhooks typically flow from external systems into an application, or from the application to partners. Events arrive after a delay, may be replayed, and may arrive out of order.

### Inbound Webhooks from Partners

For example, a payment partner calls `POST /webhooks/payments` to report a completed transaction. JSON alone cannot be trusted:

```json
{
  "eventType": "payment.succeeded",
  "paymentId": "pay_84",
  "amount": 1500000,
  "tenantId": "tenant_B"
}
```

Protective steps per partner contract:

1. **Verify webhook origin and integrity** using provider-supported mechanisms (e.g., HMAC signature over the raw body, mTLS, or equivalent auth), managing keys and expiration.
2. **Anti-replay:** verify timestamps/nonces/event IDs and processed state appropriately; never assume an event arrives only once.
3. **Object binding:** look up `paymentId` in the database and verify tenant, recipient, amount, currency, and transaction state from authoritative sources; never blindly trust self-declared payload fields.
4. **State transition checks:** update only from valid states; handle late or out-of-order events per policy.
5. **Idempotency:** receiving the same event again does not mark success twice or emit duplicate side effects.
6. **Error handling:** bad signatures, events matching no transaction, or unverifiable events must never mark transactions paid.

For HMAC, compute the signature over **the exact raw request bytes** and compare using timing-safe library methods; never parse, re-serialize, and assume identical strings produce identical signatures. Exact mechanisms depend on provider specifications; do not invent custom signature formats when standard documentation exists.

**A valid signature only proves origin under the signing mechanism, not that business state should be applied.** If a partner emits an erroneous event, or an attacker abuses a valid partner account, transaction invariants must still protect the system.

### Outbound Webhooks and SSRF

When an application delivers job results to a user-provided callback URL, the worker becomes the party initiating network connections. Fetching arbitrary URLs can inadvertently hit internal resources or send data to wrong destinations.

Specify who may register callbacks, which URLs/hosts are accepted, how DNS/redirects are handled, network egress policies, request quotas, and which data may be sent. If an allowlist of destinations exists, check **at registration and at execution** whenever targets could change. Never trust that because a callback URL passed through a logged-in API, the worker is safe calling any host.

## 13. Schedulers and System-Owned Jobs

Some tasks are not triggered directly by users: deleting expired data, running backups, rotating secrets, or scheduled reconciliation.

Do not assign them a fake `admin` user account or unrestricted global credentials. Design **dedicated workload identities and policies**:

- Who may create/edit/delete schedules?
- Which tenants, projects, or datasets does the schedule cover?
- Who approves changes to task types that can delete or export data?
- Which actions may the worker perform, and on which data stores?
- Is locking needed when multiple instances run concurrently?
- Are TTLs, retry limits, audits, and safe job-stop mechanisms in place?
- Can the job be abused as a "hidden API" to bypass product authorization?

For example: a scheduler has permission to trigger `retention.cleanup` per retention policy, yet does not automatically have permission to export customer data. A service becomes abusable when two actions are bundled under one overly privileged worker.

## 14. Failing Securely in Asynchronous Systems

Async systems inherently involve retries and delayed execution, so "fail securely" must be tied to **job states, retry behaviors, and side effects**.

| Failure case | Secure behavior to design | What to avoid |
| --- | --- | --- |
| Producer identity undetermined | Reject or quarantine message | Defaulting producer to admin |
| Job record does not exist | Do not execute; log anomalous event | Creating a new job from untrusted payload |
| Grant/policy expired | Reject per policy or require re-approval | Reusing old permissions indefinitely |
| Policy service timeout | Cause no side effects; bounded retries or clear pending state | `catch { return true; }` |
| Lease lost | Stop or fence processing to prevent unintended parallel runs | Continuing despite another worker claiming the job |
| DB reads wrong-tenant data | Block output and report error; export no file | Dropping tenant condition to "get all rows" |
| Storage write succeeds, job update fails | Reconcile, reuse same output/idempotency, clean up if needed | Creating infinite exports or public links |
| Unverified webhook | Do not alter business state | Trusting `status=paid` in JSON |
| DLQ replays stale job | Re-check state, scope, version, and permissions | Running with unaudited override privileges |
| Job canceled after side effects occurred | Record actual state, compensate/reconcile | Treating cancel as undoing all effects |

Not every error should be retried. **Explicit missing permission** rarely fixes itself on retry; transient infrastructure errors can retry, yet **must still not execute** until permission conditions are verified. Bound retry counts and avoid resource-exhausting loops.

## 15. Testing Non-bypassability Across the Entire Flow

Testing only that the API returns `401` or `403` is insufficient. Test bypassability via brokers, workers, replays, job stores, storage, and operational tools.

### Test Matrix

| Scenario | Expected outcome |
| --- | --- |
| Valid user exports their own authorized data | Job created, worker reads only allowed data, private file |
| User A attempts to create export for tenant B | API denies, creates no executable job |
| Client alters `tenantId` and `approved` in body | Server ignores/re-verifies sensitive fields |
| Service lacking publish permission sends message | Broker denies |
| Attacker sends forged `jobId` to queue in controlled test env | Worker finds no valid record and does not execute |
| Payload alters `scope` or `destination` relative to job store | Worker uses authoritative scope, distrusts payload |
| User permissions revoked after enqueue, before execute | Per recheck policy, job exports no data |
| Temporary grant expired | Worker rejects or requires re-approval |
| Two workers receive the same job | Only one valid claim proceeds; no duplicate side effects |
| Duplicate/replayed message via DLQ | State, permissions, and idempotency verified before execution |
| Policy service times out | No data read/exported without valid decision |
| Worker attempts out-of-scope IAM/DB access | Infrastructure denies per workload permissions |
| Message contains thousands of IDs exceeding quota | Worker/API rejects and limits resources |
| CSV created, yet job fails midway | No multiple public copies left; reconciled/cleaned up |
| Export file resides in private bucket | Unreadable without valid permission/link |
| Signed URL expired or revoked per design | No longer grants download access |
| Webhook with forged signature or mismatched transaction ID | Does not change state |
| Same webhook received twice | Does not execute duplicate business side effects |
| Scheduler modified toward another tenant by unprivileged actor | Schedule or scope changes denied |
| Admin replays job rejected for wrong tenant | No bypass; must follow valid policy workflow |

### Given–When–Then Criteria

```gherkin
Scenario: Cannot bypass API with direct queue message
  Given the export worker only accepts valid job records
  And no authorized job record exists for id X
  When a message with jobId X is placed on the queue in the test environment
  Then the worker does not read invoices
  And the worker creates no export file
  And the denial event is logged appropriately

Scenario: Permissions revoked before job execution
  Given user A created a tenant A export job under the recheck model
  And A's invoice.export permission was subsequently revoked
  When the worker picks up the pending job
  Then the worker exports no data
  And the job reflects rejected or policy-handled status

Scenario: Replay causes no duplicate side effects
  Given payment job P already completed successfully
  When the broker redelivers P's message
  Then the system creates no second payment transaction
  And status and audit reflect the existing outcome

Scenario: Cannot alter state with forged webhook
  Given a webhook request containing status = paid
  And it fails origin/integrity verification
  When the webhook endpoint receives the request
  Then the transaction does not transition to paid

Scenario: Export file requires authorization at download path
  Given A's export job completed
  And the file resides in private storage
  When unauthorized user B requests downloading that file
  Then the system provides neither data nor a valid download capability
```

Beyond responses and job status, verify **final state in the DB, object storage, queues, emails/partners, and audit logs**. An API returning an error after the worker already generated a sensitive file or transferred funds still fails non-bypassability.

## 16. Sample Architectural Design: On-Demand Data Export

A design can be expressed through invariants:

**Invariant A — Job creation:** only an authenticated requester with `invoice.export` permission on the chosen scope can create a job. Scope is server-determined and stored in a record clients cannot arbitrarily alter.

**Invariant B — Execution:** workers process only jobs of allowed types, still valid, and from an authorized origin matching the published model. Workers never trust self-declared `tenantId`, `isAdmin`, or `approved` in messages.

**Invariant C — Data:** every query and export file contains only data and fields within job scope; workload identities have restricted permissions at DB/storage.

**Invariant D — Side effects:** retry/replay handling produces no unintended exports; durable state and idempotency/reconciliation are present.

**Invariant E — Results:** downloaders must hold corresponding permissions or valid, expiring, scoped capabilities; outputs are stored privately with deletion/revocation lifecycles.

**Invariant F — Operations:** DLQs, admin consoles, cron jobs, and internal paths cannot skip mandatory checks; emergency exceptions have scope, subject, auditing, and expiration.

### Reference ADR (Architecture Decision Record)

```text
Decision: Protecting the Asynchronous Invoice Export Path

Context:
  API creates exports; worker reads queue and writes files for later download.
  Data is multi-tenant and permissions can change while jobs wait.

Risks:
  Forged broker messages, self-declared scopes, expired permissions,
  replays, over-privileged workers, public export files.

Decision:
  - Authn/Authz at API, trusted job records, queue holds only jobId.
  - Dedicated worker identity, controlled job claiming, permission recheck.
  - Queries and object storage scoped tightly to tenant/field/scope.
  - Separate policies for retries, DLQs, and downloads.
  - Audit actor, jobId, policy decision, and outcome.
  - Deny or hold safely whenever permissions cannot be verified.

Trade-offs:
  Adds permission lookup steps and job store operational overhead;
  in return shrinks bypass risk and yields testable evidence.

Acceptance:
  Forged jobs do not run; wrong tenants denied; revocations take effect;
  replays produce no duplicate side effects; outputs stay non-public;
  legitimate functionality still operates.
```

Every system must explicitly choose **when permissions are evaluated**. If using durable grants instead of rechecking live roles, the ADR must document grant issuance, scope, expiration, revocation, and handling when transaction content changes.

## 17. Misconceptions to Avoid

**"The API already checked permissions before enqueueing, so the worker needs no checks."** API and worker run at different times and boundaries; the worker must verify the job, state, and applicable authorization model.

**"The queue is on an internal network, so no one can send forged messages."** Misconfigured ACLs, buggy or compromised producers, ops tools, and secondary environments can create entry points. Even when the broker authenticates producers, business authorization must still be enforced.

**"HMAC on the message is enough authorization."** Signatures can verify origin and integrity, not whether a principal may export data or transfer funds on a concrete object.

**"Run the worker as an admin service account to avoid permission errors."** This widens blast radius when a worker is exploited or receives bad jobs. Credentials should be scoped by task and environment.

**"Exactly-once queues mean no idempotency needed."** Broker guarantees (if any) do not cover external systems like payment gateways, email, and separate databases. Business-level protection against duplicate side effects is required.

**"Revoking a user's permissions means every task must immediately cancel."** Not necessarily for pre-approved workflows with durable delegation. What matters is **explicitly defined, scoped, expiring rules verified at execution points**.

**"Moving messages to the DLQ is safe."** The DLQ stores failed messages, may hold sensitive data, and gets replayed. Read/replay permissions and re-execution policies must be protected.

**"The file passed through a secure API, so storage needs no protection."** Exported objects are separate assets with their own lifecycles and access paths. Public buckets or overly long-lived download URLs can leak data.

**"When policy times out, run the job now and check later."** For actions needing permission verification, post-side-effect checks cannot undo leaked data or transferred funds.

## 18. Practice Scenarios

### Scenario A — Queue Allows Any Service to Publish

A broker topic `export-jobs` accepts messages from all workloads in the cluster. The worker reads `tenantId` from the message and queries the DB using a full-privilege account.

*Guidance:* restrict publish/consume via ACLs, create server-side job records, check scoped permissions at API and worker, and use least-privilege DB/storage roles. Test sending forged messages without valid jobs.

### Scenario B — Permissions Change While Waiting

A user creates an export at 09:00; at 09:05 their permissions are revoked; the job only starts at 09:10.

*Guidance:* choose an explicit authorization model. If `RECHECK_AT_EXECUTION`, create no file. If intentional durable grants, verify the grant is still valid, unrevoked/unexpired, and data matches exact version/scope.

### Scenario C — Worker Executes Refund Twice

The worker calls the payment gateway, receives a timeout, and fails to persist status. The broker redelivers the message; the worker sends the refund command again.

*Guidance:* use stable idempotency keys for refund requests per partner contract, durable state, and reconcile outcomes before retrying. Never infer a timeout means a transaction did not happen.

### Scenario D — DLQ Handled via "Force Run"

A tool lets support select any message in the DLQ and re-run it under an admin identity without auditing.

*Guidance:* this is a bypass path. Restrict tool permissions, re-verify job and policy, require scope changes to create new jobs/approvals, and enforce auditing and expiration on special privileges.

### Scenario E — Webhook Reports Successful Payment

A webhook payload contains `paymentId` and `status=paid`, yet the endpoint neither verifies signatures nor cross-checks amounts.

*Guidance:* authenticate origin, prevent replay, bind event to authoritative transaction records, match state/amount/tenant, and avoid duplicate side effects.

### Scenario F — Export Resides in a Public Bucket

API and worker checked permissions properly, yet files are stored in a public bucket with filenames containing `jobId`.

*Guidance:* the download path is a new access path. Use private storage, file/tenant permissions, expiring capabilities or authorized download APIs, cleanup, and test that other users cannot download.

### Scenario G — Worker Has Arbitrary Callback URLs

A job posts webhook results to a client-supplied URL, while the worker has internal network access.

*Guidance:* verify permission to register callbacks and restrict hosts/protocols, redirects/DNS, and egress; send only permitted data and protect webhook secrets. Never take API login as proof a callback URL is safe.

## 19. Pre-Deployment Checklist for Asynchronous Paths

1. Is the entire flow **request → API → job store → broker → worker → DB/storage/partner → download** mapped?
2. Are there triggers bypassing the API (cron, internal calls, webhooks, DLQ replay, scripts, admin consoles)?
3. Do requester, producer, and executor have **distinct identities, responsibilities, and permissions**?
4. Do jobs hold owner, action, resource scope, tenant, status, expiration, and version from trusted sources?
5. Does the worker verify job origin, job record, execution-time permissions, and relevant business invariants?
6. Is the choice between **live recheck, scoped durable grant, or system-owned task** explicitly made?
7. When permissions change, how are pending/running jobs and issued results handled under policy?
8. Do broker ACLs, connection identities, schemas, and payload limits block out-of-scope producers/consumers?
9. Do retries/replays, leases, DLQs, and ops tools prevent duplicate side effects and **never bypass authorization**?
10. Are job state transitions guarded for consistency, versioning, and crash recovery?
11. Do workers, services, and databases use **least privilege**, without unnecessary shared admin credentials?
12. Do data queries enforce tenant, resource, and field constraints, even when payloads contain valid IDs of another tenant?
13. Are export files, queues, logs, caches, and download URLs protected as private assets with appropriate retention/expiry?
14. Are inbound webhooks authenticated for origin, protected against replay, and checked against object state?
15. Are outbound callback URLs controlled to prevent out-of-scope target connections or data exfiltration?
16. When policy, DB, broker, or storage fails, do sensitive operations **never auto-open permissions**?
17. Are audit/correlation IDs sufficient to link requester, job, worker, policy, side effects, and outcomes for investigation?
18. Have forged jobs, wrong tenants, mid-flight revocations, replays, DLQs, duplicate deliveries, timeouts, public outputs, and direct calls been tested?
19. Have denied scenarios been verified to **produce no unauthorized data or side effects**, beyond checking HTTP codes?
20. Are decisions, limits, and tradeoffs on latency, permissions, and recoverability documented in ADRs/threat models?

## Takeaways

- **Non-bypassability** requires every path leading to a protected action or data to maintain mandatory controls—including **queues, workers, cron jobs, webhooks, DLQs, and operational tools**.
- **Messages are not permits:** job existence, internal topics, or valid signatures do not prove business permissions. Verify principal, action, resource, scope, and state from authoritative sources.
- **T0 differs from T1:** establish clear policies for job creation vs. execution permissions, including scoped grants, expiration, revocation, and state changes.
- **Retries/replays are normal:** design leases, idempotency, reconciliation, and durable state so side effects never duplicate.
- **Outputs also need protection:** DBs, object storage, export files, capability URLs, and download paths create new trust boundaries.
- **Secure defaults and defense in depth:** never auto-execute when permissions are unverified; restrict IAM/DB and monitor bypass paths.

When reviewing an asynchronous workflow, ask: **"If an attacker cannot call the main API yet can inject a message, replay an old job, or call the worker/storage directly, what controls still block unauthorized actions?"** The answer must point to **specific enforcement points and tests**, not merely "the API checked permissions before pushing to the queue."
