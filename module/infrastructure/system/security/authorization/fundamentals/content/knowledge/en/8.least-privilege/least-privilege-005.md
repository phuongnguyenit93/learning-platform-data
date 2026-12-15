# Least privilege for services

## Learning objectives

After this lesson, you will be able to:

1. Explain the **principle of least privilege** for services, service accounts, and workload identities; distinguish **authenticating a service** from **authorizing individual actions**.
2. Design permissions by **action, resource, tenant, environment, and expiration**, rather than using a single identity with system-wide admin privileges.
3. Understand the difference between operations **performed autonomously by a service** and operations a service performs **on behalf of a user**; prevent **confused deputy** flaws.
4. Establish controls across IAM, API/PEP, PDP, database, queues, object storage, and secrets so protection holds even if one layer is bypassed.
5. Write server-side policies and code examples, and test direct calls, cross-tenant access, privilege escalation, revocation, failure handling, and auditing.

## 1. A service is also a subject that requires authorization

In modern systems, a **subject** is not limited to human users. A backend API, background task, queue worker, data-sync service, or scheduled job can autonomously send requests to other systems. Those components require an authenticated and authorized **principal** (security identity).

For example, a document-management system has a `preview-worker` service tasked with generating preview images for documents. The service needs to **read assigned documents** and **write preview outputs** to a designated location. It does not need permission to delete documents, edit ACLs, read all tenants, or manage user accounts.

**Least privilege for services** means granting only **the permissions required to complete a defined task**, on the **exact resources and scope**, for the **required duration**; revoking or narrowing access once no longer needed.

| Concept | Role in this lesson | What must NOT be inferred |
| --- | --- | --- |
| **Service/workload** | Component performing work, e.g. `preview-worker` | Does not automatically hold admin rights just for running server-side |
| **Service principal** | Security identity of the workload, e.g. `service:preview-prod` | Being authenticated does not permit every action |
| **Service account / workload identity** | How the system binds and authenticates a workload's identity | Account name alone does not prove access to specific data |
| **Permission / grant** | Ability to perform an action within a specific scope | `document:read` does not imply `document:delete` |
| **Policy** | Rules evaluating `subject, action, resource, context` | Coarse grants do not replace tenant/object checks |
| **PEP/PDP** | Enforcement point / decision point | Correct policies without enforcement are still insecure |

A valid service token only answers **"which workload is this?"** (**authentication**). Authorization must still answer **"is this workload permitted to perform operation X on resource Y of tenant Z right now?"**.

## 2. Narrower permissions across multiple dimensions, not just role names

Least privilege is not simply renaming `admin` to `worker`. Permissions must be constrained across multiple dimensions simultaneously:

| Constraint dimension | Over-broad permission | Target permission |
| --- | --- | --- |
| **Action** | `*` or `admin:*` | `preview:generate`, `document:read-for-preview` |
| **Resource** | All buckets/tables/records | Documents in assigned jobs; permitted preview prefix |
| **Tenant / organization** | All tenants in the system | Only tenants for which the workload holds valid grants |
| **Environment** | One identity shared across dev, staging, production | Separate identities and grants per environment |
| **Time** | Permanent credentials/permissions | Short-lived sessions, time-bound revocable grants |
| **Source/destination** | Anyone can call internal APIs; workload calls any service | Only required endpoints and dependencies |
| **Data class** | Unrestricted access to sensitive content | Only data fields and classifications required for the task |
| **Admin capabilities** | Worker assigns roles, reads all secrets, edits policies | Separate operational permissions from permission-management rights |

Example difference between two configurations:

```text
Avoid:
  identity: shared-backend-admin
  actions: *
  tenants: *
  resources: *
  expires: never

Better design direction:
  identity: service:preview-prod
  actions: [preview:generate]
  tenants: [tenant-A]  # Illustrative scope; may be dynamically managed grants
  resources: documents attached to valid jobs in tenant-A
  environment: production
  credential: short-lived, bound to authenticated workload
```

Note: **infrastructure access permissions** and **business permissions** are separate layers. An IAM role allowed to invoke `POST /internal/previews` does not automatically grant permission to read every document through that endpoint. The API must still verify tenant, object, and assigned task.

## 3. Why over-privileged services are dangerous

Suppose `preview-worker` can read the entire `documents` table, write to any object-storage folder, and accept `tenantId` directly from a queue payload.

If an attacker can create or tamper with a job specifying `documentId=D-B42, tenantId=B`, the worker can be tricked into reading a tenant B document and writing the preview somewhere the attacker can access. The attacker **never needs** the worker's credentials; they only control input consumed by an over-privileged service. This is a **confused deputy** variant: the service uses its own privileges to perform actions outside the requester's authorized scope.

A safer flow:

```mermaid
flowchart TD
    U[User requests preview generation] --> A[API authenticates and authorizes user]
    A --> B{Permitted to access target doc?}
    B -->|No| X[Deny]
    B -->|Yes| J[Server creates job with tenant, resource, actor, expiration]
    J --> Q[Queue passes only job ID]
    Q --> W[Worker authenticates workload identity]
    W --> T[Read job from trusted store]
    T --> P[PEP queries PDP: action + tenant + document + job]
    P --> D{PERMIT?}
    D -->|No| N[Do not read/write; audit]
    D -->|Yes| R[Read/write via scoped resources and re-verify]
    R --> L[Record result, audit]
```

The diagram illustrates two checkpoints serving two purposes: checking user permissions **when the request is accepted**, and checking service permissions **when the worker executes**. For on-behalf-of tasks, policy must also decide whether user permissions must be **re-checked** at runtime; never let a broadly privileged worker bypass the original actor's authorization.

## 4. Two commonly confused models: service-only and on-behalf-of

### 4.1. Platform-initiated autonomous tasks

For example, a service cleans up expired previews according to an approved retention policy. The task runs on a platform schedule, not on behalf of a logged-in user. Permissions should rely on **service identity**, authorized operational rules, resource scope, tenant, and schedule.

The service may hold `preview:cleanup` on a specific dataset; this permission **must not** include `document:delete` or permission to delete arbitrary objects in the bucket.

### 4.2. Tasks executed on behalf of a user (delegation)

For example, user An requests an invoice export for project P1. The backend hands the request to `export-worker` for asynchronous processing. Distinguish:

- **Actor / initiator:** user An—does An hold `invoice:export` within the appropriate scope?
- **Executor:** `service:export-worker`—is it authorized to process valid export jobs?
- **Target:** which exact records fall within An's allowed scope in that tenant at the applicable time?

A standard rule is that **effective privilege must be no broader than the intersection of the requester's valid permissions and the worker's permissions**. The worker must not export every invoice merely because it has DB table read access.

```text
Action permitted when:
    user is authorized to submit request per business policy
AND worker has permission to serve that job type
AND job belongs to verified tenant and resources
AND delegation/expiration/revocation conditions remain valid
```

For sensitive permissions, you may need a short-lived **delegated token**, narrowly scoped delegation, or a server-side **job authorization record** storing `actorId`, `tenantId`, `action`, resource set, expiration, and approval basis. Never treat raw queue payloads or self-asserted claims as proof of authority. Decide up front whether actor permissions are "frozen" at job creation or re-checked at execution; revocation and audit needs often require the latter.

## 5. Separating identities and permissions by service, environment, and function

Sharing "one service account across the entire backend" inflates the **blast radius**: a vulnerability in one minor service can expose all data.

**Prefer dedicated identities:** `service:preview-prod`, `service:export-prod`, `service:billing-prod`, each carrying only needed rights. Separate `prod` from `staging` and `dev` so test credentials can never reach real production resources.

**Separate by function:** a preview worker may need to read content to render and write preview files; a notification service only needs metadata and permission to dispatch alerts. Never grant both sets of permissions to every service via a shared `backend-admin` role.

**Limit trust relationships:** Service A may be allowed to call an API on B only with a specific `scope`, matching `audience`, and active identity. B must not trust that "coming from the internal network" equals authorization; mTLS or workload tokens prove connection identity, while **policy** still checks action and resource.

**Administrative escalation:** a service running business functionality typically needs no permissions to grant IAM roles, create keys, modify ACLs, or alter policies. Administrative rights belong to separate management workflows with approval and auditing.

## 6. Workload identity creation and credential management

For service authentication, prefer mechanisms that issue **short-lived credentials bound to the workload** where infrastructure supports it (e.g., workload identity federation, ephemeral tokens, or equivalents). This reduces the need to embed permanent API keys in source code or container images.

| Practice | Purpose | Pitfall to avoid |
| --- | --- | --- |
| One principal per workload | Identify real service and limit impact | Sharing an `admin-token` across services |
| Tokens with proper `audience`/issuer | Accept credentials intended only for target service | Trusting any syntactically valid token |
| Short-lived, revocable credentials | Shrink window of exposure if leaked | Non-expiring keys in source or logs |
| Secret manager / identity provider | Securely issue and manage credentials | Hardcoding in container images or public config |
| Rotation, revocation, inventory | Ensure old credentials are replaced or disabled | Issuing new keys while leaving old keys active |
| Scoped secret access | Only the service needing a secret can read it | Letting an entire namespace/workload read all secrets |

**Authentication does not replace authorization:** after validating token issuer, audience, expiration, and signature, the system must map the identity to **currently active grants**. A token carrying an old role claim does not guarantee memberships or permissions have not been revoked. Design lifetimes, caches, and permission synchronization according to risk level.

## 7. Layers where service least privilege must be enforced

Enforcement does not stop at the PDP. Apply **defense in depth**: independent layers constraining privileges even when a service is compromised or checks fail.

| Layer | Specific measure | Excess privilege to remove |
| --- | --- | --- |
| **IAM / cloud API** | Only needed actions on specific ARN/path/bucket and environment | Admin privileges over all cloud resources |
| **API / PEP** | Check service principal, action, tenant, resource, and job | Allowing every endpoint merely because mTLS succeeded |
| **PDP / policy** | Deny-by-default, role/service grants by action and context | An `internal` role implying every action |
| **Database** | DB user only gets `SELECT`/`INSERT`/`UPDATE` on relevant tables/columns; tenant constraints where suitable | Worker DB account having `DROP` or read access to all tables |
| **Object storage** | Read only permitted sources, write only to designated target prefixes/containers | Read/write across all buckets or public buckets |
| **Message broker** | Publish/consume only on designated topics/queues | Worker reading all queues or arbitrarily forging jobs |
| **KMS / secrets** | Decrypt or read only required secrets | Access to secrets of every service |
| **Network / egress** | Connect only to permitted dependencies, isolate sensitive workloads | Arbitrary outbound connections from any worker |
| **OS / container** | Avoid running as root, minimize filesystem and capabilities where feasible | Unnecessary host/admin container privileges |

**Database permissions do not replace object-level authorization.** A DB account with `SELECT` on the documents table can still read multiple tenants. Queries and PEPs must filter by tenant and resource; row-level security (RLS) can add depth if operationally supported, provided session context is rigorously tested to avoid mixing tenant data.

**Network permissions do not prove business authorization.** Egress filtering and network segmentation reduce lateral movement, yet cannot determine whether a user/service is allowed to read document D1.

## 8. Policy modeling with subject, action, resource, and context

To evaluate `preview:generate`, we need facts from trusted sources:

| Component | Illustrative attributes | Trusted source |
| --- | --- | --- |
| `subject` | `serviceId`, principal kind, environment, active | Workload identity verification and service registry |
| `action` | `preview:generate` | Fixed service method, never taken from arbitrary payload |
| `resource` | `document.id`, `document.tenantId`, status, classification | Business DB via verified query |
| `context` | Assigned job, deadline, tenant, environment, policy version | Job record and server clock |
| `grant` | Allowed action, tenant, service, validity | Admin-controlled policy store / grants table |

Example policy:

```text
PERMIT if and only if:
    service is authenticated and active
AND service matches the running environment
AND action == preview:generate
AND job was created through a trusted flow and is assigned to this service
AND job is not expired and points to the exact document
AND document belongs to the same tenant as the job and request
AND service holds an active grant for the action in that tenant
AND document status and classification allow preview generation
DENY if any mandatory condition is missing.
```

Steps must enforce **deny-by-default**. A service-wide policy saying "allowed to generate previews" still cannot be invoked freely with arbitrary client-supplied `documentId` and `tenantId`. Additional ACLs or quotas act as extra constraints; clearly define **explicit deny** precedence and policy-combining rules.

## 9. TypeScript example: PDP for a preview-generation service

This example illustrates **pure PDP permission checking**. Inputs must be **fetched by the PEP from trusted sources**: authenticated service identity, DB-loaded job, real document, and server-managed grant list. TypeScript types alone cannot validate JSON at runtime.

```ts
type Effect = "PERMIT" | "DENY";
type ServicePrincipal = {
  kind: "service";
  id: string;
  active: boolean;
  environment: "production" | "staging";
};

type PreviewJob = {
  id: string;
  tenantId: string;
  documentId: string;
  assignedServiceId: string;
  status: "queued" | "running" | "done";
  deadlineMs: number; // Enforces job expiration.
};

type DocumentResource = {
  id: string;
  tenantId: string;
  status: "active" | "deleted";
  classification: "internal" | "restricted";
};

type ServiceGrant = {
  serviceId: string;
  tenantId: string;
  action: "preview:generate";
  environment: "production" | "staging";
  active: boolean;
  expiresAtMs: number;
};

type PreviewFacts = {
  subject: ServicePrincipal | null;
  action: string;
  tenantId: string;
  document: DocumentResource;
  job: PreviewJob;
  grants: ServiceGrant[];
  context: {
    environment: "production" | "staging";
    nowMs: number; // Provided by server, never from client.
  };
};

type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
};

const POLICY_VERSION = "preview-service-v1";
const decision = (effect: Effect, reason: string): Decision => ({
  effect,
  reason,
  policyVersion: POLICY_VERSION,
});

function authorizePreview(facts: PreviewFacts): Decision {
  const { subject, action, job, document, tenantId, grants, context } = facts;
  if (!subject || subject.kind !== "service" || !subject.active) {
    return decision("DENY", "NO_ACTIVE_SERVICE_IDENTITY");
  }
  if (!subject.id || subject.environment !== context.environment) {
    return decision("DENY", "SERVICE_ENVIRONMENT_MISMATCH");
  }
  if (action !== "preview:generate") {
    return decision("DENY", "ACTION_NOT_ALLOWED");
  }
  if (!Number.isSafeInteger(context.nowMs) || context.nowMs < 0 ||
      !Number.isSafeInteger(job.deadlineMs) ||
      !tenantId || !job.id || !job.documentId || !document.id) {
    return decision("DENY", "INVALID_POLICY_ATTRIBUTES");
  }
  if (job.status !== "running" ||
      job.deadlineMs <= context.nowMs ||
      job.assignedServiceId !== subject.id) {
    return decision("DENY", "JOB_NOT_AUTHORIZED");
  }
  if (job.tenantId !== tenantId ||
      document.tenantId !== tenantId ||
      job.documentId !== document.id) {
    return decision("DENY", "TENANT_OR_RESOURCE_MISMATCH");
  }
  if (document.status !== "active" ||
      document.classification !== "internal") {
    return decision("DENY", "RESOURCE_NOT_ELIGIBLE");
  }

  const hasGrant = grants.some(grant =>
    grant.active &&
    grant.serviceId === subject.id &&
    grant.tenantId === tenantId &&
    grant.action === "preview:generate" &&
    grant.environment === context.environment &&
    Number.isSafeInteger(grant.expiresAtMs) &&
    grant.expiresAtMs > context.nowMs
  );
  return hasGrant
    ? decision("PERMIT", "SCOPED_SERVICE_GRANT")
    : decision("DENY", "NO_APPLICABLE_SERVICE_GRANT");
}
```

**How to read the example:** `ServiceGrant` permits the `preview:generate` capability within a tenant, yet **only a valid job bound to the exact document** suffices for execution. Rejecting `restricted` classification is a choice of this example policy; if business needs require processing sensitive documents, design appropriate permissions and protected environments rather than deleting the check.

The function does not read the DB, update previews, or accept direct user requests. `grants` must be loaded from trusted policy/DB stores, never from payloads. Real systems require schema validation, **fail-closed** handling for any PIP/PDP error, and policy versioning.

## 10. Worker PEP: executing the right job and preserving write-time guards

Placing a PDP at the decision boundary is not enough; the **worker's PEP** must check before reading/writing data and refuse execution without a final `PERMIT`.

```ts
// Pseudocode: the functions below must be implemented in the real system.
async function handlePreviewQueueMessage(message, runtimeIdentity) {
  const identity = await verifyWorkloadIdentity(runtimeIdentity);
  if (!identity) return rejectMessage("UNAUTHENTICATED");

  // Read only job ID from the queue; do not trust message tenant/role/grant.
  const jobId = parseJobId(message);
  if (!jobId) return rejectMessage("INVALID_JOB_ID");

  // Verify status/assignment from trusted DB data.
  const job = await loadAssignedJob(jobId, identity.id);
  if (!job) return rejectMessage("JOB_NOT_FOUND_OR_UNASSIGNED");

  const document = await db.documents.findFirst({
    where: { id: job.documentId, tenantId: job.tenantId },
  });
  if (!document) return rejectMessage("DOCUMENT_NOT_FOUND");

  const grants = await loadServiceGrants(identity.id, job.tenantId);
  const facts = {
    subject: identity,
    action: "preview:generate",
    tenantId: job.tenantId,
    document,
    job,
    grants,
    context: {
      environment: verifiedDeploymentEnvironment(),
      nowMs: Date.now(),
    },
  };

  let authz;
  try {
    authz = authorizePreview(facts);
  } catch {
    // Do not continue processing if policy evaluation fails.
    return rejectMessage("POLICY_EVALUATION_FAILED");
  }
  auditServiceAuthorization({
    serviceId: identity.id,
    jobId: job.id,
    tenantId: job.tenantId,
    documentId: document.id,
    decision: authz,
  });
  if (authz.effect !== "PERMIT") {
    return rejectMessage("ACCESS_DENIED");
  }

  // At read/write time: re-confirm required conditions, claim the job once,
  // check version/tenant, and write atomically.
  // Write destination must be constrained by IAM/DB/storage policies.
  return generateAndPublishPreviewWithGuards({
    serviceId: identity.id,
    jobId: job.id,
    tenantId: job.tenantId,
    documentId: document.id,
  });
}
```

This is **illustrative pseudocode**, not a production-ready worker: `verifyWorkloadIdentity`, `loadAssignedJob`, `rejectMessage`, `generateAndPublishPreviewWithGuards`, and storage layers require concrete implementation. Idempotency, duplicate-delivery handling, retry/dead-letter logic, locks, or conditional updates must ensure the same job cannot be improperly replayed. **Facts can change between PDP evaluation and write time**—for example, the job is canceled, a grant is revoked, or the document changes status; execution conditions must be guarded consistently with system guarantees.

If the job runs **on behalf of a user**, `generateAndPublishPreviewWithGuards` must also obey the **delegation contract** of the original actor: which permissions must be re-checked, and what the job's expiration and scope are. Never treat the service's own grant as unlimited authority to act for a user.

## 11. Common mistakes and safe handling

| Mistake | Risk | Remediation |
| --- | --- | --- |
| One admin credential shared by many services | One compromised service impacts the whole system | One principal per workload/environment, narrow grants |
| Service accepts `tenantId`/`role` from body without checking | Cross-tenant access, privilege escalation | Load tenant, job, grant, and resource from trusted sources |
| API checks only token/mTLS | Service calls actions outside its assignment | Enforce action and resource checks at PEP/PDP |
| IAM role allows reading entire bucket | Data leaks even if business policy fails | Restrict prefixes/resources, use appropriate identity and bucket policies |
| DB user has `SELECT/UPDATE` across entire table | BOLA/IDOR or modifying another tenant's data | Tenant-scoped queries, object-level PEP, DB grants/RLS where suitable |
| Worker relies on stale `PERMIT` after revocation | Data read/written after permission expired | TTL/cache invalidation, re-check at execution time |
| Job carries self-asserted permissions or over-broad scope | Confused deputy, unauthorized transactions | Server-created job records, locked scope and assigned data sources |
| Service creates its own keys/assigns roles to itself | Permanent privilege escalation | Separate IAM administration, require approvals and auditing |
| PDP/PIP fails yet PEP lets execution proceed | Fail-open on infrastructure error | Execute only on final `PERMIT`, fail closed |
| Checking only at HTTP gateway | Worker/GraphQL/service method bypass | Enforce at every business entry point and data layer |
| Logs contain secrets or full documents | Data exposure via observability systems | Log only IDs, decision, reason, `policyVersion`, and outcome |

**A useful mental test:** assume a worker container has been compromised. If an attacker holds that **container's actual identity and permissions**, what can they do? Proper least privilege limits the number of tenants, actions, secrets, topics, buckets, and records exposed even in this worst-case scenario.

## 12. Monitoring, auditing, and periodic reviews

Every service permission should have an **owner**, stated purpose, environment, scope, and review schedule. When retiring a feature or splitting a service, revoke old grants instead of keeping them "just in case."

### Audit fields to record

| Field | Example | Meaning |
| --- | --- | --- |
| `timestamp`, `requestId`/`jobId` | Timestamp and correlation ID | Connects API, queue, and worker flows |
| `servicePrincipalId`, `environment` | `service:preview-prod`, `production` | Which workload is executing |
| `actorId` (if delegated) | `user:an` | Who initiated the business request |
| `tenantId`, `action` | `tenant-A`, `preview:generate` | Scope and permission type |
| `resourceType`, `resourceId` | `document`, `D42` | Actual resource affected |
| `decision`, `reason`, `policyVersion` | `DENY`, `NO_APPLICABLE_SERVICE_GRANT`, `v1` | Explains the decision and policy version |
| `executionOutcome` | `blocked`, `committed`, `failed` | Distinguishes authorization from execution success |

Never log raw access tokens, secrets, DB credentials, or sensitive document contents. Protect log read permissions and retention limits. For asynchronous job chains, preserve correlation IDs across requester, API, queue, and worker.

### Review workflow

1. **Inventory** principals, IAM roles, DB accounts, grants, queues, buckets, and secrets actually in use.
2. **Compare against needs** per service's actions/resources/tenants; remove wildcards, admin rights, and unused grants.
3. **Time-bound** temporary permissions, verify rotation policies, and revoke old credentials.
4. **Inspect audits and alerts** for events such as cross-tenant access denials, unexpected service actions, abnormal data reads, or out-of-band role changes.
5. **Run regression tests** before and after narrowing permissions to avoid breaking legitimate workflows; never re-open broad permissions as the default fix.

In emergencies (break-glass), if an organization temporarily needs broader privileges, require an approval process, recorded justification, automatic expiration, and post-incident review. Never leave long-lived admin tokens inside workers as a "fallback."

## 13. Service least-privilege test matrix

Suppose `service:preview-prod` operates in `production`, holding a `preview:generate` grant **only for tenant A**, with a `running` job J1 assigned to that service for document D1 in A; D1 is `active` and `internal`, and neither the job nor the grant has expired.

| Case | Altered condition | PDP result | Execution expectation |
| --- | --- | --- | --- |
| 1 | Valid job J1 and D1 in A | `PERMIT` | Generates only the permitted preview for D1 |
| 2 | Same service requests `document:delete` | `DENY` | Document is not deleted |
| 3 | Queue message swaps `tenantId=B`, real DB job J1 stays in A | Ignores self-asserted tenant; uses DB job | Does not read/write tenant B resources |
| 4 | Job J1 switches `documentId` to unassigned D2 | `DENY` on attribute mismatch | Does not generate D2 preview |
| 5 | Actual document belongs to tenant B while job belongs to A | `DENY` | No cross-tenant read |
| 6 | Worker `preview-staging` uses `staging` identity on `production` request | `DENY` | Staging permissions rejected in production |
| 7 | Job expired or status `done` | `DENY` | Does not re-execute job |
| 8 | Grant `preview:generate` revoked or expired | `DENY` | Preview is not generated |
| 9 | D1 transitions to `restricted` | `DENY` | Sensitive content is not rendered |
| 10 | Service identity disabled | `DENY` | Job is not processed |
| 11 | PIP fails to load grants; PDP errors | No valid `PERMIT` | Worker fails closed, no read/write |
| 12 | User allowed to create jobs lacks read rights to D2 | Job-creation request must be denied | Cannot exploit worker to read D2 |
| 13 | Grant revoked while job is writing | Depends on decision-point timing | Satisfies revocation contract via appropriate guards |
| 14 | Queue redelivers J1 after successful completion | `DENY` for `done` job | No unintended duplicate output |

Testing layers:

- **PDP unit tests:** cover `subject/action/resource/context`, tenant, classification, deadline, status, environment, and grants. Verify default `DENY`.
- **PEP contract tests:** simulate `PERMIT`, `DENY`, errors, timeouts, and missing data; only a final `PERMIT` permits execution, and all denied branches produce zero side effects.
- **IAM/DB/storage integration tests:** attempt out-of-scope operations **using the worker's actual identity**; verify API/DB/bucket/queue also reject them. Policy unit tests do not prove infrastructure privileges are narrowed.
- **Cross-tenant and object tests:** swap tenants, job IDs, queue messages, storage targets, and call paths; prove the service cannot read/write out-of-scope data (**BOLA/IDOR**).
- **Concurrency and revocation:** modify grants, lock data, cancel jobs, and rotate credentials while the worker runs; verify safe outcomes and recovery.
- **Alternative paths:** replays, import/export, internal endpoints, GraphQL, and scheduled tasks must all have enforcement points.

Testing denials must **verify that stored state did not change** and that logs/audits capture complete evidence, rather than checking status codes alone.

## 14. Applied exercise

An e-commerce system has the following services:

- `order-api` receives order creation requests.
- `invoice-export-worker` exports invoices from user-submitted jobs.
- `notification-worker` sends completion notifications.
- Data for tenants `North` and `South` must be isolated.

Currently all three services share `service:platform-admin`, with read/write access to every table, read access to all secrets, and access to every bucket.

**Task:** Propose a new permission policy to reduce the blast radius, and explain the following scenarios:

1. Should `notification-worker` directly read the entire invoices table and payment secrets?
2. `invoice-export-worker` has a role allowing reads across tenants, yet user An only has permission to export `North` invoices. How should a job requesting `South` export be handled?
3. The worker is permitted to export `North` invoices, but the job expires before running.
4. A job is valid and the PDP returns `PERMIT`, yet An's export permission is revoked before execution.
5. After removing DB admin rights, a valid export job fails due to a missing minimal permission. Should the wildcard admin role be restored?

**Suggested solutions and answers:**

| Question | Required behavior / design | Reason |
| --- | --- | --- |
| 1 | **No**. Grant only permission to read needed notification metadata and dispatch via provider | Reduces data and secret exposure if the service is compromised |
| 2 | **Deny** requests/jobs outside An's permitted scope, re-checking per delegation contract | Prevents service privileges from expanding user permissions |
| 3 | **Deny** or route to a re-authorization request flow | Expired jobs are no longer a valid execution basis |
| 4 | Follow the **revocation contract**: for immediate revocation, re-check before read/write and block if invalid | A stale `PERMIT` does not guarantee runtime validity |
| 5 | **No**. Identify the exact missing action/resource, issue a reviewed narrow grant, test, then deploy | Avoids recreating the original weakness |

A solid design uses at least **three distinct service identities**, function-appropriate IAM/API/DB permissions, trusted job records, `actor + service + tenant + resource` checks at the execution point, and end-to-end audit logging.

## 15. Key takeaways

**Least privilege for services** goes beyond dropping the `admin` role. You must simultaneously restrict **workload identity, actions, resources, tenants, environment, data, expiration, and admin rights**, enforced at **server-side PEPs** combining PDP policies with trusted data sources. For **on-behalf-of** tasks, service permissions never substitute for the initiating user's permissions. Combining short-lived credentials, narrow IAM/DB/storage grants, queue/job controls, deny-by-default, auditing, and multi-path testing limits damage when misconfigurations occur or a service is compromised.
