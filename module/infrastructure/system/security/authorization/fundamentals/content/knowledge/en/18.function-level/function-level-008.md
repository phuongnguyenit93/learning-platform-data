# Background function

## Learning objectives

After this lesson, you will be able to:

1. Recognize a **background function** (background job/task) as a **privileged action** even when not invoked directly over HTTP from a browser.
2. Explain **function-level authorization** boundaries both when **creating/enqueuing a job** and when a **worker executes**, distinguishing them from authentication and object-level authorization.
3. Distinguish the **requester (delegated actor)** from the **service principal** running the worker, avoiding **confused deputy** vulnerabilities and misuse of system privileges.
4. Apply RBAC, ABAC, tenant scope, object-level permissions, delegation expirations, and revocation rules to queues, crons, batches, and retries.
5. Design PDPs/PEPs, authoritative job records, TypeScript examples, auditing, error handling, and tests for paths bypassing function-level authorization (**BFLA**).

## 1. What is a background function in authorization?

A **background function** is a business or operational capability running **outside the synchronous user request lifecycle**. It may be triggered by a queue, scheduler, verified webhook, internal event, or previously accepted request.

Examples:

- A user clicks **Export report**; the API creates an export job, and a worker later reads data and generates the file.
- The system runs scheduled **end-of-day invoice reconciliation**.
- An admin requests **permission recomputation** or an audit data export.
- An event processor handles **notifications, state transitions, or third-party syncing**.
- A service calls a worker to **bulk-process documents**.

Common thread: these functions still act on resources and can cause **side effects** such as creating files, writing to databases, sending emails, or calling external APIs. Having no public route like `POST /admin/...` **does not make the function automatically safe**.

```text
Client -> API -> Queue -> Worker -> Database / Storage / External API
            |                 |
            v                 v
       Permission check   Permission check
       at intake          at execution time
```

**Central rule:** "Only an internal service calls this function" does not prove the initiator has permission. A worker holding valid credentials likewise does not imply permission for **every action**, **every tenant**, or **every object**.

## 2. Authentication, function-level, and object-level differ

Suppose An is a `report_viewer` in tenant North. An logs in legitimately and attempts to enqueue a `report:export` job for report R17.

| Check | Question | Key takeaway |
| --- | --- | --- |
| **Authentication** | Does the token/session really belong to An? | Identifies the principal; **does not** grant export rights |
| **Function-level authorization** | May An use the **export function** or only view reports? | Can deny the `report:export` function |
| **Object-level authorization** | May An access **specific report R17**? | Export role does not allow exporting another tenant's/user's report |
| **Context-aware access** | Are MFA, device, time, and job type valid? | Policy may require step-up authentication |
| **Execution authorization** | When the worker runs, do job/actor/service still hold valid permissions and scope? | The initial decision may have become stale |

**Broken Function Level Authorization (BFLA)** lets an actor invoke a forbidden function—for example, a viewer invoking `admin:rebuild-index` or `report:export`. **BOLA/IDOR** is accessing the wrong object—for example, an editor permitted to export R17 swapping `reportId` to export someone else's R99.

A system can suffer from **both**: guarding only the job-creation route while the worker uses broad database privileges to process any `functionName` and `objectId` in the message. Therefore, guard **action** and **resource** across all entry points, not just by hiding UI buttons.

## 3. Two authorization moments: enqueue and execute

An asynchronous request yields at least **two distinct decisions**:

### 3.1. At command intake and job creation

The API/command handler must:

1. Authenticate the real subject, and determine tenant and target function from the **defined route/handler**.
2. Validate inputs via an allowlist; disallow client-supplied permissions, roles, `requestedBy`, or `runAsAdmin`.
3. Load the real resource, RBAC/ACL, and mandatory ABAC attributes.
4. Evaluate a final `PERMIT` before creating the job.
5. Persist an **authoritative job record** with requester, tenant, action, resource ID, version, expiration, and execution policy; write audit/outbox in the transaction when needed.
6. Return the job ID or accepted status; **`202 Accepted` does not mean the task succeeded**.

### 3.2. When the worker executes

The worker must:

1. Authenticate its own **workload/service principal** and permission to invoke the corresponding internal function.
2. Load the **server-created job record**; never trust raw queue messages to dictate `tenantId`, `actorId`, or `functionName`.
3. Verify the job exists, is not cancelled/expired/already processed, and is in an executable state.
4. Reload subject/membership/resource/ACL or verify delegation per the **effective-time contract**.
5. Evaluate policy for **the exact function and object**, executing only on a final `PERMIT`.
6. Guard reads/writes conditionally, record outcomes and audits, and handle retries/idempotency on failures.

```mermaid
flowchart TD
    A[Client requests export R17] --> B[API PEP authenticates + determines action]
    B --> C[PDP evaluates enqueue permission]
    C --> D{PERMIT?}
    D -->|No| E[Create no job; audit deny]
    D -->|Yes| F[Transaction: job record + outbox]
    F --> G[Queue notifies jobId]
    G --> H[Worker PEP authenticates workload]
    H --> I[Load job from DB, check allowlist, state, TTL]
    I --> J[Revalidate requester + membership + resource]
    J --> K[PDP evaluates execute permission]
    K --> L{PERMIT and guards still hold?}
    L -->|No| M[Do not export; mark denied/cancelled; audit]
    L -->|Yes| N[Read/process exact resource; write safe outcome]
```

There is no single rule for every business case: some systems let a job complete based on permissions valid **at creation**, some require permissions still valid **at execution**, or both. You must **specify this rule explicitly**. For sensitive data exports, this lesson chooses **execution-time re-checking** so revoked privileges cannot be used.

## 4. Three identities and scopes that must be separated

A background workflow can involve:

| Entity | Example identity | Responsibility |
| --- | --- | --- |
| **Requester** | `user:an` | User requesting the export job |
| **Executor/workload** | `service:report-export-worker` | Service executing the background task |
| **Target resource** | `report:R17@North` | Object acted upon by the command |

If the worker uses `service:report-export-worker` to read the database, those technical privileges should cover only **the minimum needed to run valid jobs**. They **never allow** bypassing An's permissions on R17.

A **confused deputy** vulnerability happens when a privileged component is tricked by another party into acting beyond the requester's authority. Example message:

```json
{
  "actorId": "user:admin",
  "tenantId": "South",
  "action": "report:export-all",
  "reportId": "R99"
}
```

If the worker trusts these fields directly and executes as database admin, a caller can borrow worker privileges to exceed their own rights. Even on an internal queue, a message **is not proof of authorization**.

**Defense:** Authenticate producers/workloads, using messages solely as pointers to a **server-issued job record** binding requester, action, tenant, resource, and expiration. The worker evaluates permissions at effective time per policy rather than "impersonating admin" from the payload.

## 5. Types of background functions and required permissions

| Background function type | Example | Core permissions/conditions |
| --- | --- | --- |
| **On-behalf-of job** | User exports documents | Requester permission + service permission + exact object/tenant + TTL |
| **Scheduled system job** | Purge expired records | Dedicated service permission for function and scope; no fake user |
| **Admin-requested job** | Tenant reindex, bulk archive | Tenant-scoped admin role, function policy, approval/SoD if needed |
| **Event-driven job** | State transition from verified event | Verify event source, event type, version, and business state |
| **Partner-initiated function** | Import data from webhook | Partner principal/secret, tenant mapping, action scope, replay defense |
| **Bulk processing** | Export multiple reports | Check permissions on **each object** or authoritative policy-filtered query |
| **Notification** | Send post-commit email | Send only for valid events; restrict data visible to recipient |

**Do not force crons to carry a fake `userId=admin`.** A scheduled service is its own principal and needs a **dedicated policy** defining system tasks, allowed tenant scope, and touchable resources. When acting on behalf of a user, use **scoped delegation**, rather than turning every job into admin.

## 6. Function identifiers must be server-defined

A common function-level bug is letting clients or queue messages freely pick function names:

```ts
// WRONG: caller can pass unauthorized internal functions.
const fn = handlers[request.body.functionName];
await fn(request.body.args);
```

If the registry contains `exportReport`, `rebuildAcl`, `disableUser`, and `deleteTenant`, a viewer could try calling admin functions via a generic API.

Better design:

- Every endpoint/command maps to a **server-fixed action**, e.g., `POST /reports/:id/exports` → `report:export`.
- Dispatch only an **allowlist** of published function/job types; never use reflection, arbitrary method names, or dynamic code from request bodies.
- Separate generic `jobs:create` permission from real functional permissions like `report:export`, `tenant:reindex`, and `policy:publish`. Holding `jobs:create` **does not** grant running every job type.
- At the worker, match **job.functionName** against an internal registry, action, and permitted principal; never run a handler merely because a message name matches.
- Internal code still needs PEPs at **service/command boundaries** so crons, gRPC, or test harnesses cannot shortcut critical functions past policies.

| Function | Action to check | Illustrative principal/authority |
| --- | --- | --- |
| `exportReport` | `report:export` | Editor in matching tenant with access to R17 |
| `archiveInvoice` | `invoice:archive` | Eligible role and invoice state |
| `reindexTenant` | `tenant:reindex` | Ops admin in matching tenant or granted service |
| `publishPolicy` | `policy:publish` | PAP/admin with approval and audit |
| `reconcilePayments` | `payments:reconcile` | Task-scoped service principal, not all functions |

## 7. Designing an authoritative job record

Queue messages should minimally contain only `jobId` and non-authoritative routing metadata:

```json
{
  "jobId": "J7"
}
```

In the database, the server-controlled **job record** stores the data used for verification:

| Field | Example | Why needed |
| --- | --- | --- |
| `jobId` | `J7` | Job identifier; not a bearer permission |
| `requesterId` | `user:an` | Real principal initiating the command |
| `executorType` | `report-export-worker` | Constrains eligible workload |
| `tenantId` | `North` | Prevents job from crossing tenants |
| `functionName` / `action` | `exportReport` / `report:export` | Binds function to permission |
| `resourceId`, `resourceVersion` | `R17`, `4` | Target object and required snapshot |
| `createdAtMs`, `expiresAtMs` | Server timestamps | Blocks stale/expired job replay |
| `verifiedMfaAtMs` | IdP-attested MFA timestamp | Preserves security context per age policy |
| `status`, `attempt`, `version` | `queued`, `0`, `1` | Prevents concurrent/duplicate runs |
| `policyVersion`, `authzEpoch` if present | Version at creation | Auditing; detects permission/policy changes |
| `idempotencyKey`, `requestFingerprint` | Intent binding | Retries do not spawn distinct jobs |

Clients must never set `requesterId`, `status=approved`, `runAs`, `expiresAtMs`, or service principal. Other request fields like filters, formats, and recipients must also be parsed/validated and stored against an allowlist schema.

**Job ID is not a permission:** Knowing `J7` does not grant viewing results or downloading files. `GET /jobs/J7`, `GET /jobs/J7/download`, and `POST /jobs/J7/cancel` must each check the corresponding action, tenant, and owner/delegation.

## 8. Policy example: asynchronous report export

A multi-tenant app adopts an illustrative policy:

**At enqueue:**

- Requester is an active, authenticated user with a valid `editor` membership in the report's tenant.
- Report belongs to that tenant and is `active`; requester is the owner or on the `export` ACL.
- Action is `report:export` (never substituting `jobs:create`).
- MFA was verified by the session/IdP within **5 minutes**, and other policy rules pass.
- Server binds the job to actor/tenant/resource, snapshot version, and a max lifetime of **15 minutes**.

If the system uses **role activation**, the editor condition must check the **active role in the valid session/context**, not merely an assigned role. The minimal example below treats editor membership as effective permission after the PIP/PEP verifies that step.

**At execute:** in addition to the above, the worker must hold service permission `report-export-worker:execute`, the job must be unexpired/uncancelled/unprocessed, the report version must match the record, the requester must not have lost membership/ACL or been disabled, and MFA must remain fresh per the example policy. If the queue delays past that window, the job is denied and the user may create a new request; **never auto-extend privileges**.

Execution-time MFA is a **strict choice for illustration**. Other systems may define a separate time-limited task-delegation credential issued validly at enqueue; the policy must then state explicitly what remains acceptable after the initial MFA/session expires and how revocation works. Never use an `mfaVerified=true` boolean inside a message to replace that contract.

| Scenario | Enqueue | Execute |
| --- | --- | --- |
| North editor, R17 owner, fresh MFA | May `PERMIT` | `PERMIT` only if job/resource/worker/actor remain valid |
| North viewer with read access to R17 | `DENY` | No valid job created |
| South editor requests North's R17 | `DENY` | Never reuse cross-tenant roles |
| Editor loses role after enqueue | May have enqueued validly | `DENY` on revalidation |
| Worker with valid service token receives `deleteTenant` job | N/A | `DENY` due to wrong function/scope |
| Expired or cancelled job | No new job | `DENY`, no data exported |

## 9. Sequence diagram: job creation and worker path

```mermaid
sequenceDiagram
    actor U as An / Client
    participant API as Export API PEP
    participant PIP as Identity + RBAC/ACL PIP
    participant PDP as Authorization PDP
    participant DB as Job + Report DB
    participant Q as Queue
    participant W as Worker PEP
    U->>API: POST /tenants/North/reports/R17/exports
    API->>PIP: Verify requester/membership/MFA
    API->>DB: Load R17 with tenant scope
    API->>PDP: Check report:export for R17 at enqueue
    PDP-->>API: PERMIT or DENY
    alt PERMIT at enqueue
        API->>DB: Transaction: insert job + outbox
        API-->>U: 202 + jobId
        DB-->>Q: Relay jobId event
        Q->>W: jobId (may redeliver)
        W->>DB: Lock/claim job, load binding
        W->>PIP: Revalidate An, membership, MFA
        W->>DB: Load R17, ACL, version
        W->>PDP: Check service + report:export at execute
        PDP-->>W: PERMIT or DENY
        alt PERMIT at execute
            W->>DB: Read and export scoped data, record outcome
        else Non-PERMIT
            W->>DB: Record denied/expired, do not export
        end
    else Non-PERMIT at enqueue
        API-->>U: 403/404, create no job
    end
```

**Distinguish clearly:** `202 Accepted` means the job was accepted for processing, **not** that export completed; nor does an enqueue-time `PERMIT` guarantee the worker gets `PERMIT` minutes later.

## 10. TypeScript: facts contract for two-phase evaluation

The illustrative code below assumes the PEP already verified principals and loaded facts from authoritative systems. This is **TypeScript pseudocode**, not a standalone runnable program: query helpers, locks, transactions, HTTP, and auditing require proper implementation.

### 10.1. Types and helpers

```ts
type Phase = "enqueue" | "execute";
type Effect = "PERMIT" | "DENY";
type Role = "viewer" | "editor";
type JobStatus = "queued" | "running" | "completed" |
  "denied" | "failed" | "cancelled";

type User = {
  id: string;
  accountActive: boolean;
};

type Membership = {
  subjectId: string;
  tenantId: string;
  role: Role;
  active: boolean;
  expiresAtMs: number;
};

type Report = {
  id: string;
  tenantId: string;
  ownerId: string;
  exportAllowedFor: string[];
  status: "active" | "archived";
  version: number;
};

type ExportJob = {
  id: string;
  requesterId: string;
  tenantId: string;
  reportId: string;
  reportVersion: number;
  functionName: "exportReport";
  action: "report:export";
  createdAtMs: number;
  expiresAtMs: number;
  verifiedMfaAtMs: number; // Server stores verified evidence.
  status: JobStatus;
};

type WorkerIdentity = {
  id: string;
  active: boolean;
  allowedFunctions: string[];
};

type ExportFacts = {
  phase: Phase;
  requester: User | null;
  membership: Membership | null;
  report: Report | null;
  worker: WorkerIdentity | null;
  job: ExportJob | null;
  context: {
    tenantId: string;
    action: string;
    nowMs: number;
    verifiedMfaAtMs: number | null;
  };
};

type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
};

const POLICY_VERSION = "background-report-export-v1";
const MFA_MAX_AGE_MS = 5 * 60_000;
const JOB_MAX_AGE_MS = 15 * 60_000;

const decide = (effect: Effect, reason: string): Decision => ({
  effect, reason, policyVersion: POLICY_VERSION,
});

function isRecent(
  value: number | null, nowMs: number, maxAgeMs: number
): boolean {
  return typeof value === "number" &&
    Number.isSafeInteger(value) &&
    value >= 0 && value <= nowMs &&
    nowMs - value <= maxAgeMs;
}
```

### 10.2. PDP for enqueue and execute

```ts
function authorizeExport(f: ExportFacts): Decision {
  const { requester, membership, report, worker, job, phase, context } = f;
  if (phase !== "enqueue" && phase !== "execute") {
    return decide("DENY", "UNKNOWN_PHASE");
  }
  if (!context || context.action !== "report:export" ||
      typeof context.tenantId !== "string" || !context.tenantId ||
      !Number.isSafeInteger(context.nowMs) || context.nowMs < 0) {
    return decide("DENY", "INVALID_ACTION_OR_CONTEXT");
  }
  if (!requester || requester.accountActive !== true ||
      typeof requester.id !== "string" || !requester.id) {
    return decide("DENY", "REQUESTER_INACTIVE");
  }
  if (!membership || membership.active !== true ||
      membership.subjectId !== requester.id ||
      membership.tenantId !== context.tenantId ||
      membership.role !== "editor" ||
      !Number.isSafeInteger(membership.expiresAtMs) ||
      membership.expiresAtMs <= context.nowMs) {
    return decide("DENY", "NO_EDITOR_PERMISSION_IN_TENANT");
  }
  if (!report || typeof report.id !== "string" || !report.id ||
      report.tenantId !== context.tenantId ||
      typeof report.ownerId !== "string" || !report.ownerId ||
      report.status !== "active" ||
      !Number.isSafeInteger(report.version) || report.version < 0 ||
      !Array.isArray(report.exportAllowedFor) ||
      !report.exportAllowedFor.every(
        id => typeof id === "string" && !!id
      )) {
    return decide("DENY", "INVALID_OR_OUT_OF_SCOPE_REPORT");
  }
  if (report.ownerId !== requester.id &&
      !report.exportAllowedFor.includes(requester.id)) {
    return decide("DENY", "NO_OBJECT_EXPORT_ACCESS");
  }
  if (!isRecent(
    context.verifiedMfaAtMs, context.nowMs, MFA_MAX_AGE_MS
  )) {
    return decide("DENY", "RECENT_MFA_REQUIRED");
  }

  // At enqueue there is no persisted job yet and no worker principal needed.
  if (phase === "enqueue") {
    return decide("PERMIT", "MAY_ENQUEUE_EXPORT");
  }

  if (!worker || worker.active !== true ||
      worker.id !== "service:report-export-worker" ||
      !Array.isArray(worker.allowedFunctions) ||
      !worker.allowedFunctions.includes("exportReport")) {
    return decide("DENY", "WORKER_CANNOT_EXECUTE_FUNCTION");
  }
  if (!job || typeof job.id !== "string" || !job.id ||
      job.status !== "queued" ||
      job.functionName !== "exportReport" ||
      job.action !== "report:export" ||
      job.requesterId !== requester.id ||
      job.tenantId !== context.tenantId ||
      job.reportId !== report.id ||
      job.reportVersion !== report.version ||
      !Number.isSafeInteger(job.createdAtMs) ||
      !Number.isSafeInteger(job.expiresAtMs) ||
      job.createdAtMs < 0 ||
      job.createdAtMs > context.nowMs ||
      job.expiresAtMs <= context.nowMs ||
      job.expiresAtMs <= job.createdAtMs ||
      job.expiresAtMs - job.createdAtMs > JOB_MAX_AGE_MS ||
      job.verifiedMfaAtMs !== context.verifiedMfaAtMs) {
    return decide("DENY", "INVALID_OR_EXPIRED_JOB_BINDING");
  }
  return decide("PERMIT", "MAY_EXECUTE_SCOPED_EXPORT");
}
```

**How to read this:** The PDP enforces **editor role + tenant + object permission + MFA** in both phases. At execute, the PDP additionally verifies **service principal and job record**. It never treats `jobId` or `functionName` as a self-sufficient "permission ticket." `worker.allowedFunctions` must come from verified workload policy/identity, **never from message fields**.

This example policy **requires MFA to remain fresh at execution time**. If a job waits too long, `DENY` is the intended outcome under this policy. In production, runtime-validate attributes and fact sources before calling the PDP; a TypeScript type does not prove data integrity.

## 11. Enqueue PEP: only after a PERMIT decision

```ts
// PSEUDOCODE: transaction, ID, audit, HTTP, and DB are illustrative APIs.
async function createReportExportJob(request) {
  const identity = await verifyUserSession(request);
  if (!identity) return http(401);

  const path = parseExportPathStrict(request.params);
  const input = parseExportOptionsAllowlist(request.body);
  if (!path.ok || !input.ok) return http(422);

  const { tenantId, reportId } = path.value;
  // Handler determines action, never read from body.
  const action = "report:export";

  let requester: User | null;
  let membership: Membership | null;
  let report: Report | null;
  try {
    requester = await pip.loadUser(identity.subjectId);
    membership = await pip.loadMembership(identity.subjectId, tenantId);
    report = await db.reports.findFirst({
      where: { id: reportId, tenantId },
    });
  } catch {
    auditDependencyFailure({ actorId: identity.subjectId, action });
    return http(503);
  }
  if (!report) return http(404);

  const nowMs = trustedServerNowMs();
  const facts: ExportFacts = {
    phase: "enqueue",
    requester, membership, report,
    worker: null, job: null,
    context: {
      tenantId, action, nowMs,
      verifiedMfaAtMs: identity.verifiedMfaAtMs,
    },
  };

  let result: Decision;
  try {
    result = authorizeExport(facts);
  } catch {
    auditPolicyFailure({ actorId: identity.subjectId, action });
    return http(503);
  }
  if (result.effect !== "PERMIT") {
    auditAuthorizationDenied({ actorId: identity.subjectId, result });
    return http(403);
  }

  // Write job + outbox in one transaction; helper must re-verify
  // permissions/resource per policy at commit to prevent TOCTOU.
  try {
    const jobId = await createJobTransactionallyWithGuards({
      requesterId: identity.subjectId,
      tenantId, reportId, action,
      functionName: "exportReport",
      expectedReportVersion: report.version,
      verifiedMfaAtMs: identity.verifiedMfaAtMs,
      expiresAtMs: nowMs + JOB_MAX_AGE_MS,
      options: input.value, // Only allowed export fields.
      requestId: trustedRequestId(request),
    });
    return http(202, { jobId, status: "queued" });
  } catch (error) {
    auditEnqueueFailureSafely(error);
    return safeHttpError(error); // Never return 202 unless committed.
  }
}
```

**Mandatory requirement:** `createJobTransactionallyWithGuards` must actually enforce invariants at commit time: exact actor, role/membership/ACL, resource version, action, and tenant. When permissions come from an external system outside the transaction, define freshness/permission-version contracts rather than locking only a job row. For retries, bind an **idempotency key to actor + tenant + action + resource + request fingerprint** with a unique constraint so duplicate submissions do not create extra commands.

**Never** let clients send `createdBy`/`requesterId` and copy it into the job record. Only allow clients to choose valid business inputs, such as CSV/PDF format from an allowlist; even `recipientEmail`, filter scope, and file destination may require separate policies.

## 12. Worker PEP: executing from the job record, not the message

For example, the worker receives only `jobId` from the queue and must load the authoritative record. It must never run an arbitrary `functionName` or switch actors to a broad service account to bypass the requester's policy.

```ts
// PSEUDOCODE: atomic claim/recheck helpers are illustrative contracts.
async function handleExportJobMessage(message, workloadCredentials) {
  const worker = await verifyWorkerIdentity(workloadCredentials);
  if (!worker) return rejectUnauthenticatedDelivery();

  const jobId = parseOpaqueJobId(message.jobId);
  if (!jobId) return rejectMalformedDelivery();

  // Read SERVER-SIDE job snapshot; never take action/tenant from message.
  // Exclusive claim runs only after recheck.
  const job = await jobStore.loadQueuedJobSnapshot(jobId);
  if (!job) return acknowledgeAlreadyHandledOrInvalid(jobId);

  let requester, membership, report;
  try {
    requester = await pip.loadUser(job.requesterId);
    membership = await pip.loadMembership(
      job.requesterId, job.tenantId
    );
    report = await db.reports.findFirst({
      where: { id: job.reportId, tenantId: job.tenantId },
    });
  } catch (error) {
    return retryOrDeadLetterSafely(jobId, error);
  }

  const facts: ExportFacts = {
    phase: "execute", requester, membership, report,
    worker, job,
    context: {
      tenantId: job.tenantId,
      action: "report:export",
      nowMs: trustedServerNowMs(),
      verifiedMfaAtMs: job.verifiedMfaAtMs,
    },
  };

  let result: Decision;
  try {
    result = authorizeExport(facts);
  } catch (error) {
    return retryOrDeadLetterSafely(jobId, error);
  }
  if (result.effect !== "PERMIT") {
    const marked = await jobStore.markDeniedIfStillQueued(
      jobId, result.reason
    );
    if (!marked) return acknowledgeOrRetryConflict(jobId);
    return acknowledgeDenied(jobId);
  }

  // Atomic claim rechecks status, version, lease, and mandatory
  // invariants. Must account for revocations after the PDP check.
  const lease = await jobStore.claimIfAuthorizedAndQueued({
    jobId,
    expectedReportVersion: report.version,
    workerId: worker.id,
  });
  if (!lease) return acknowledgeOrRetryConflict(jobId);

  // Before each sensitive data read, service must preserve exact
  // resource/tenant/ACL and execution-time revocation contract.
  // Write artifact to private storage; do not expose download link yet.
  try {
    const artifact = await exportExactReportWithGuards({
      job, lease, requesterId: job.requesterId,
      reportId: job.reportId, tenantId: job.tenantId,
    });
    await jobStore.completeIfLeaseValid({
      jobId, lease, artifactId: artifact.id,
    });
    return acknowledgeCompleted(jobId);
  } catch (error) {
    await jobStore.failOrRetryIfLeaseValid({ jobId, lease, error });
    return acknowledgeOrRetrySafely(jobId, error);
  }
}
```

**Implementation note:** The pseudocode calls `loadQueuedJobSnapshot` first and `claimIfAuthorizedAndQueued` afterward to separate fact loading from claiming. Two independent calls alone **are not enough**: the claim helper must guard job version, TTL, status, permissions/authorization epoch if needed, and ensure only one worker holds a valid lease; before actually reading data, revalidate per contract. Without those guarantees, a worker could act on a stale decision.

In an alternative implementation, a worker may **claim first and then evaluate permissions**, marking the job denied or releasing the lease in a recoverable state. Both approaches must handle concurrency, crashes, and expirations. You need not keep a DB transaction open while generating large files; use **leases/fencing, revalidation, staging, and a controlled artifact-publishing step**.

A completed export file must still be guarded at the **download endpoint**. Neither `artifactId` nor storage path replaces `job:read-result`/`report:download` permissions, signed URL expirations, and data scope.

## 13. Crons and system jobs: no fake users

Scheduled jobs usually **have no human user sitting at a screen**. Policies must be designed around a service principal:

```text
subject = service:invoice-reconciler
action = invoice:reconcile
resource = invoices belonging to allowlisted tenants
context = scheduleId + environment + server time
```

Safeguards:

- Use a dedicated **workload identity** per task group; never use superadmin credentials.
- Grant permissions only to the exact queues/topics, tables, tenants, and actions required; e.g., `invoice:reconcile` never implicitly grants `tenant:delete`.
- Load schedules/scopes from server administration sources, never accepting arbitrary tenant lists from external messages.
- If a cron spans multiple tenants, **evaluate and log each tenant explicitly**; avoid `tenantId=*` unless policy grants an explicit, controlled special scope.
- Check both when the scheduler configures the job **and** when the worker runs if config can change; audit runs and outcomes.
- Never use private IPs or "internal container" status as proof a service is permitted to run an action.

For example, `service:invoice-reconciler` may update reconciliation status from payment sources, yet must never issue a **refund** unless granted a dedicated permission and matching approval workflow.

## 14. Permission revocation, TTL, and consistency over time

The challenge with background functions is the time gap between **request** and **execution**.

```mermaid
sequenceDiagram
    actor A as An
    participant API as API/PDP
    participant Admin as Admin
    participant DB as Job + Membership DB
    participant W as Worker/PDP
    A->>API: Request export R17
    API->>DB: PERMIT and enqueue job
    DB-->>A: 202 + J7
    Admin->>DB: Revoke An's editor role
    DB-->>Admin: Revoke committed
    W->>DB: Load J7 + fresh membership
    DB-->>W: Role no longer valid
    W-->>DB: Mark denied, do not export
```

| Change while job is queued | Question to address | Example policy |
| --- | --- | --- |
| Requester account locked | May the subject still access data? | Deny execute |
| `editor` role revoked | Does enqueue decision remain valid? | Re-check, deny |
| Tenant membership removed | Is scope still valid? | Deny |
| R17 ACL/owner changed | Is object-level permission still valid? | Re-check |
| Report version/classification changed | Is export snapshot still valid? | Controlled failure; recreate after re-evaluation |
| MFA older than 5 minutes | Does context still meet policy? | Deny per illustrative policy |
| Job expired or cancelled | Should it still run? | Deny, generate no file |
| `report:export` policy changed | Which policy version applies? | Per effective-time contract; e.g., active policy at execution |

**Warning:** Some systems accept "permissions at enqueue time" for non-revocable commitments, such as logs of finalized document dispatches. That is a **business decision that must be documented and tested**, not an excuse for every worker to skip reauthorization.

If immediate revocation is required, a 15-minute role/ACL cache **cannot guarantee** blocking operations right after revoke. Use invalidation/epochs or sufficiently strong synchronization protocols; transactions lock only the data they actually control.

## 15. Retries, idempotency, transactions, and outbox

Queues provide **at-least-once delivery** in many designs: a message can be redelivered after crashes, timeouts, or lost acknowledgements. Never assume "a message runs exactly once."

**Protective requirements:**

1. **Idempotency at enqueue:** Identical intent from the same requester, tenant, action, resource, and payload must not spawn multiple independent jobs on retry.
2. **Atomic job record + outbox:** If the API returns `202` after commit, persist the event-publishing intent in the same transaction so you never end up with "a job in the DB that the queue never hears about."
3. **Safe claim/lease:** When multiple workers receive the same job, only one may hold processing rights at a time; leases use **fencing tokens/versions** so stale workers cannot write outcomes after losing a lease.
4. **Distinguish transient failures from `DENY`:** PIP/PDP timeouts must never become `PERMIT`; retry only when safe to re-evaluate. Permission denials must not retry endlessly like network errors.
5. **Idempotent side effects:** Export files, events, and notifications need unique keys and deduplication; never expose access links until artifacts are confirmed created within scope.
6. **Cleanup and reconciliation:** If a worker crashes after writing a staging file but before marking the job completed, clean up or safely resume; never expose private files publicly.

```text
DB transaction:
  INSERT job(requester, action, tenant, resource, idempotency...)
  INSERT outbox(eventType="job.queued", jobId)
COMMIT

Outbox relay -> queue(jobId)   // May redeliver
Worker -> validate/claim/recheck -> execute -> finish
```

**Transactional outbox does not guarantee system-wide exactly-once execution.** It makes writing the job and the event intent atomic inside the DB; relays and consumers must still handle duplicates. Emails, object storage, and external APIs cannot be rolled back by a database transaction alone.

For **payments** or **data deletion**, design dedicated state machines and compensations (sagas); never blindly `retry` to send the command again.

## 16. Common bypass paths and anti-patterns

| Anti-pattern | Issue | Defense |
| --- | --- | --- |
| Hiding export button in UI | API/queue can still be called directly | Authorize at API and worker PEP |
| Checking only `isAuthenticated` on job creation | Viewer invokes export/admin functions | Check **real action** permission |
| Sending `functionName` in body and dispatching freely | BFLA or RCE depending on implementation | Allowlist registry and fixed action mapping |
| Worker trusting `requestedBy=admin` in message | Confused deputy | Load job record from authoritative server store |
| Treating broad DB service accounts as "enough" | Borrows privileges to export wrong actor/tenant | Workload permission **and** requester/object policy |
| Verifying only that `jobId` exists | Cancelled/expired/completed jobs may run again | Validate status, TTL, version, lease |
| Checking at enqueue without execute revalidation | Stale role/ACL used after revocation | Explicit effective-time contract; recheck as required |
| Using North tenant role for South job | Cross-tenant access | Bind requester + role + tenant + report |
| Job A checks R17, worker exports R99 from payload | BOLA/IDOR | Immutable object ID from record through execution |
| Checking only the first item of a batch | Leaks/modifies remaining objects | Authorize every ID or use policy-filtered queries |
| Retrying all errors without dedupe | Multiple file exports or events | Idempotency + lease + side-effect dedupe |
| Letting anyone who knows a completed job ID download | Data leak | Guard `job:read-result` and short-lived signed URLs |
| Cron running with a long-lived superadmin token | Overly broad system rights | Dedicated service principal and least privilege |

In particular, never treat every message in a queue as **already authorized** merely because producers are normally internal services. A producer bug, compromised service, or new import pipeline can push jobs lacking valid bindings.

## 17. Auditing, observability, and incident response

Because decisions and side effects are separated in time, audits must distinguish **enqueue decision**, **execution decision**, and **actual outcome**.

| Field | Example | Meaning |
| --- | --- | --- |
| `requestId`, `jobId`, `traceId` | Request A, J7 | End-to-end tracing across API/queue/worker |
| `requesterId`, `executorId` | `user:an`, `service:report-export-worker` | Separate requester from service |
| `tenantId`, `action`, `functionName` | North, `report:export`, `exportReport` | Exact function and scope |
| `resourceId`, `resourceVersion` | R17, `4` | Binds decision to specific object |
| `phase`, `decision`, `reason` | `execute`, `DENY`, `NO_EDITOR_PERMISSION` | Distinguishes the two evaluations |
| `policyVersion`, `authzEpoch` | v1, current epoch | Investigates revocations/policy updates |
| `jobStatus`, `attempt`, `leaseVersion` | queued/running/denied | Tracks retries and concurrency |
| `executionOutcome`, `artifactId` | completed, file ID | Final outcome, never inferred from `PERMIT` |

**Recommended monitoring:** `DENY` counts at enqueue/execute, jobs denied post-revocation, queue lag, expired jobs, excessive retries, duplicate detections, workers calling non-allowlisted functions, output artifacts lacking a completed job, and PIP/PDP error rates.

Never log raw tokens, session cookies, MFA secrets, report contents, or privileged download URLs. Logs containing permission origins/targets and internal reasons must be access-controlled because they reveal tenant structure and ACLs.

A job status UI may display "Denied because permission is no longer valid" rather than exposing role names or objects in another tenant. The status endpoint itself must also check `job:read-status` within the exact scope.

## 18. Background function test matrix

**Fixture:** An is an active user, `editor` in tenant North, permitted to export R17 in North; R17 is `active`, `version=4`. MFA was verified 2 minutes ago. Worker `service:report-export-worker` holds `exportReport` permission. Job J7 was created by the API, matches requester/tenant/report/action, is within the 15-minute TTL, and is `queued`. Under the example policy, `report:export` requires MFA within 5 minutes at both enqueue and execute.

| Case | Scenario | Expected outcome |
| --- | --- | --- |
| 1 | An enqueues R17 export with valid facts | `PERMIT`; transaction creates job + outbox |
| 2 | Correct worker, J7 unexpired, facts unchanged | `PERMIT`; exports only North's R17 |
| 3 | North viewer tries enqueueing R17 export | `DENY`; no job created |
| 4 | South editor tries exporting North's R17 | `DENY` due to tenant |
| 5 | An (North editor) lacks ACL on private R99 | `DENY` for R99 |
| 6 | Client sends `functionName=deleteTenant` in export body | Handler ignores/rejects forbidden field; never calls delete |
| 7 | Client sends `requestedBy=user:admin` | Job still binds to authenticated actor An |
| 8 | Client sends `action=jobs:create` to bypass export checks | Server evaluates `report:export` |
| 9 | Queue message adds `tenantId=South`, `reportId=R99` | Worker trusts only job record; scope unchanged |
| 10 | Valid worker token lacking `exportReport` | `DENY` execute |
| 11 | Job function is `rebuildAcl` sent to export worker handler | Does not dispatch wrong function |
| 12 | Job cancelled before claim | No export, no artifact created |
| 13 | Completed job message redelivered | Does not export a second time |
| 14 | Job past 15-minute expiration | `DENY` execute |
| 15 | An's MFA is 10 minutes old at execute | `DENY` per example policy; retries never extend it |
| 16 | Editor role revoked after enqueue | Cannot export after revocation takes effect |
| 17 | An's account locked before execute | `DENY` |
| 18 | R17 export ACL revoked before execute | `DENY` |
| 19 | R17 transitions to `archived` before execute | `DENY` |
| 20 | R17 version changes from 4 to 5 | Does not use old job to export stale snapshot |
| 21 | Job ID copied to another user to read output | Status/download endpoints check job owner, tenant, action |
| 22 | PIP/PDP times out at enqueue | Creates no job, fail closed |
| 23 | PIP/PDP times out at execute | Does not export; safely retries/marks error |
| 24 | Two workers receive J7 concurrently | Single valid lease, no duplicate side effects |
| 25 | Worker A's lease expires, Worker B claims, A finishes late | Fencing blocks A from publishing stale result |
| 26 | DB commits job, API loses response | Idempotent retry creates no extra job |
| 27 | DB transaction rolls back before outbox commit | No half-committed job/outbox |
| 28 | Relay crashes after publish, before ack | Consumer handles duplicate safely |
| 29 | Staging file written then worker crashes | File stays private; cleaned up or resumed safely |
| 30 | Cron job runs with superadmin token | Design fails; use service principal/scoped permission |
| 31 | Worker inside VPC receives `runAs=admin` job | Never auto-grants admin based on internal network |
| 32 | Batch export `[R17,R99]` where An only has R17 | Never exports R99; follows defined all-or-nothing or partial semantics |

**Required test levels:**

1. **PDP unit:** test role, principal, tenant, resource, ACL, MFA, TTL, function allowlist, missing facts, and wrong types.
2. **API integration:** send forged `functionName`/`actorId` bodies, swap report IDs, try lower roles; assert **zero unauthorized job records/outboxes**.
3. **Worker integration:** queue messages with only `jobId`, valid/invalid DB records, wrong service tokens, cancelled/completed states; assert **no data read** when denied.
4. **Concurrency/failure injection:** duplicate claims, crashes pre/post commit, lost acks, lease expiry, retries; verify outcomes and artifacts.
5. **Revocation tests:** revoke memberships, ACLs, lock accounts, change report versions between enqueue/execute; verify exact effective-time contract.
6. **Alternate entry points:** REST, GraphQL, gRPC, crons, webhooks, admin consoles, and queues have zero PEP bypasses.
7. **Download/status tests:** another user knowing `jobId` still cannot view sensitive status or download artifacts.

Never assert merely `HTTP 202` or "queue received message." Inspect **job records, audits from both phases, leases, read resource IDs, output files, side-effect counts, and tenant boundaries** after execution or denial.

## 19. Case study exercise

A background-processing system has two tenants, North and South. Lan is `report_editor` in North and owns report R1; Binh is only `report_viewer` in North; Hoa is South admin. The export worker runs under a service identity with technical rights to read storage across both tenants. Policy requires the requester to still hold permissions at execution time.

Answer the following:

1. Binh calls `POST /reports/R1/exports` even though the UI hid the export button. Is login verification on the API enough?
2. Lan enqueues J1 to export R1, then an admin revokes Lan's editor role before the worker runs.
3. A message states `requestedBy=Hoa`, `tenantId=South`, `reportId=R99`, while job record J1 binds to Lan/North/R1.
4. The worker has service credentials to read all storage; can it skip the requester's ACL?
5. Two workers pick up J1 due to queue redelivery and export simultaneously.
6. A scheduled function updates invoice statuses with no human requester. Should it set `requestedBy=superadmin`?
7. A client guesses `jobId=J1`. May they use that ID to download the exported report?
8. The export process fails after writing the staging file but before marking the job completed.

**Reference answers:**

| Question | Conclusion | Reason |
| --- | --- | --- |
| 1 | **Insufficient**; `DENY` viewer and create no job | Authentication differs from function-level authorization |
| 2 | Worker must not export once role revocation takes effect | Execution-time revalidation required per policy |
| 3 | Ignore self-asserted message fields; process only J1 bindings | Server job record is authoritative; prevents confused deputy |
| 4 | **No** | Workload permission and requester permission are distinct requirements |
| 5 | Only one worker acquires a valid lease; dedupe output | Retries/concurrency must never duplicate side effects |
| 6 | **No**; use a service principal granted `invoice:reconcile` | Never spoof user/admin or open unrestricted rights |
| 7 | **Not by default**; verify `job:read-result`, owner/tenant, and signed URLs | Job ID is not an authorized capability |
| 8 | Keep file private, clean up/retry per lease; never publish until completed | Must manage state and side effects across crashes |

## 20. Key takeaways

**Background functions are still functions requiring authorization.** Having no direct HTTP route or running inside a VPC/queue never makes a function automatically permitted. You need **PEP/PDP checks at both enqueue and execute** per your effective-time contract, separating the **requester** from the **service principal**, specifying actions/functions via a server-side allowlist, loading trusted job records, and enforcing **RBAC, ABAC, object-level permissions, tenant isolation, and context**. Workers must never borrow system privileges to exceed requester rights, trust self-asserted `functionName`/`tenantId`/`actorId`, or reuse stale `PERMIT`s indefinitely. A complete design requires deny by default, post-revocation revalidation, idempotency, outboxes, leases/fencing, auditing, and testing both function-level and object-level rules across all execution paths.
