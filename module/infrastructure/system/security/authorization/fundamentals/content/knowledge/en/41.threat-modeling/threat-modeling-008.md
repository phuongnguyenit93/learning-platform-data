# Confused Deputy: When a Service's Privileges Are Abused on Behalf of a Caller

## 1. What is a confused deputy?

A **confused deputy** occurs when a component holding **its own privileges** (*the deputy*, acting on someone's behalf) is persuaded by a less-privileged party to perform an action using the deputy's authority, even though the requesting party **is not authorized** to perform that action. The deputy can be an API, microservice, background worker, report exporter, storage service, or third-party integration.

For example, a SaaS platform shares a `report-service` across multiple tenants:

1. User `user-A` is only permitted to view data in `tenant-A`.
2. `report-service` runs with a service account possessing technical permissions to read data across **multiple tenants** to fulfill valid requests.
3. The user sends `POST /exports` with `tenantId=tenant-B` and `reportId=report-B-17`.
4. If the service checks only that the user is signed in and then uses its powerful credential to export `tenant-B` data, the user has **borrowed the service's privileges** beyond the user's actual rights.

The core flaw is **failing to bind the deputy's action to the requester's authority on that specific resource**. A service's technical capability to read multiple tenants does not mean every caller may instruct the service to read any tenant.

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, this is an authorization problem across **subject – action – resource – context**, and is especially critical at **trust boundaries**. RBAC, ABAC, object-level checks, tenant boundaries, and server-side enforcement can all be defeated if a deputy exercises its own privileges while ignoring caller permissions.

### Distinguishing from ordinary authentication failures

The user in the example **may be completely and validly authenticated**. A properly signed token and unexpired session prove identity only; they do not prove the user may export tenant B reports. Sometimes the deputy itself also authenticates validly to the database. Every credential is valid, yet the outcome is unauthorized access.

## 2. Roles and permissions that must be distinguished

| Component | Role | Permissions to verify |
|---|---|---|
| **Requester / caller** | User or service submitting the request | Is the caller allowed to request that **action** on that **resource**, in that tenant/context? |
| **Deputy** | Service/worker executing the action | Does the deputy have workload identity and needed technical rights, and is it allowed to use them **for this request**? |
| **Resource owner / authority** | Party governing data and policy | Do policy, ACLs, owner, tenant, and resource state permit the request? |
| **Policy Enforcement Point (PEP)** | Where operations are blocked | Does it enforce `DENY`/`ERROR` before reading/exporting/mutating data? |
| **Policy Decision Point (PDP)** | Where policies are evaluated | Does the decision consider exact subject, action, resource, context, and delegation scope? |

When **delegation / acting on behalf of** occurs, distinguish the **actor** (the component directly executing) from the **represented subject** (the person or workload on whose behalf the actor acts). For instance, actor `export-worker` is processing a job for requester `user-A`. Audit trails need **both**, rather than logging only that `export-worker` read data.

**Protective principle:** the effective privileges of a delegated request must lie within the **intersection of what the caller is permitted to request and what the deputy is permitted to execute**; they may be further constrained by granted capabilities/delegations, resource state, tenant, and current policy. Broad technical rights of a deputy must never flow backward to expand the caller's permissions.

Conceptually:

```text
MayExecute(request) =
    authenticated(caller)
    AND authenticated(deputy)
    AND authorized(caller, action, resource, context)
    AND authorized_workload(deputy, operation, resource_scope)
    AND valid_delegation_or_job_binding(caller, deputy, action, resource)
    AND current_resource_and_tenant_constraints_hold
```

This is a **design invariant**, not a rigid formula for every token model. If an action is performed by a service on its own authority rather than on a user's behalf, model it as a separate **service-initiated operation** with explicit policy; never label it "on behalf of user" to skip permission evaluation.

## 3. Threat modeling along trust boundaries

The diagram below illustrates common confused-deputy paths in a report-export workflow:

```mermaid
flowchart LR
    U[Tenant A user] -->|POST export, tenant B reportId| API[Export API]
    API -->|Job containing tenant/reportId| Q[(Queue)]
    Q --> W[Export worker with service identity]
    W -->|Service credential able to read multiple tenants| DB[(Multi-tenant database)]
    DB -->|Tenant B data| W
    W --> O[(Object storage)]
    O -->|Link / file| U
    API -.-> P[PEP/PDP: check caller permissions]
    W -.-> PW[Worker PEP: check job and current permissions]
```

Boundaries to mark in a **data flow diagram (DFD)**:

- **Client → API:** resource ID, tenant ID, action, and body fields are tamperable inputs. Principals must be built solely from trusted authentication.
- **API → queue:** the API's permission to enqueue does not turn arbitrary job payload contents into user rights; store provenance, requester, scope, and approval state.
- **Queue → worker:** producers may be buggy or compromised, events can be replayed, and user permissions can change while jobs wait. Workers need their own verification boundary.
- **Worker → DB/object storage:** service identities may hold infrastructure access, yet must be constrained to the tenant, resource, and action of the authorized job.
- **Storage → downloader:** download URLs and file rights represent another access boundary; a worker creating a file does not make anyone holding the URL permanently authorized to download it.

**Threat modeling question:** if the caller alters every field they control, can the deputy still execute an unauthorized action? If a worker or API holding a powerful credential is abused, can that privilege reach unrelated tenants or actions?

## 4. Common confused deputy variants

| Scenario | Abused deputy privilege | Defect | Critical control |
|---|---|---|---|
| Multi-tenant export | Worker reads multiple schemas/tenants | Trusting `tenantId` in payload or job | Authorize caller by tenant, recheck in worker, tenant predicate on read. |
| API calling another service | Service A calls B with token/credential | B trusts internal caller and ignores requester rights | Check audience, scope, and delegation; PEP at B. |
| Creating signed download URLs | Storage signer can sign URLs across many objects | User gets URL signed for another's object | Authorize object before signing; bind key, expiry, and scope. |
| Admin bot | Automation can edit roles/ACLs | Regular user asks bot to grant admin role | Authorize admin action by requester, approval, and SoD. |
| Webhook/integration | Connector holds org credentials | Client picks arbitrary target org or resource | Bind connection to owner/tenant and scope; verify call permission. |
| Remote URL fetcher | Service can reach internal network/metadata | Caller makes service fetch disallowed URLs (related to SSRF) | Restrict destinations, block internal redirects, network egress policy. |
| File paths | Service has filesystem read access | Caller passes path outside allowed directory | Use IDs/allowlists and proper path canonicalization; avoid arbitrary reads. |
| Audit/search backend | Service queries logs across tenants | User picks another tenant filter and gets data | Enforce server-side tenant scope during log search and export. |

BOLA/IDOR and confused deputy **can overlap**: changing someone else's `objectId` is the input causing BOLA; when a broadly privileged worker reads that object on the user's behalf, that worker acts as the abused deputy. For **SSRF**, the confused-deputy pattern appears when a service uses higher network reachability than the caller to hit destinations the caller cannot reach. However, not every BOLA or SSRF shares the exact structure of a confused deputy.

## 5. Root cause: confusing technical privileges with delegated authority

### 5.1. Checking the service's role instead of the requester's permissions

Dangerous pattern:

```ts
// UNSAFE PSEUDOCODE: checks only deputy identity.
async function exportReport(request: Request) {
  assertAuthenticated(request.user);
  const reportId = request.body.reportId;
  const tenantId = request.body.tenantId;

  // exportService's credential can read every tenant.
  const rows = await exportService.readAllRows(tenantId, reportId);
  return exportService.createDownload(rows);
}
```

**The flaw:** `assertAuthenticated` proves only that a user signed in. There is no check for `report:export` on the target report, owner/ACL, or tenant. A regular user can manipulate `tenantId` to turn the service credential into a data-exfiltration channel. Even adding `request.user.role === "viewer"` is insufficient if the role belongs to tenant A while the resource lives in B.

### 5.2. Accepting caller headers or tokens as deputy authority

Headers like `X-Acting-User: admin`, `on_behalf_of` fields, `tenantId` inside a job, or an access token issued for API A do not automatically constitute authority at API B. The system must verify the identities of **both caller and deputy**, token issuer and audience, delegation bounds, expiration, scope, action, and resource.

### 5.3. Failing to recheck permissions during async operations

A user may be authorized at job creation time, yet lose roles or sharing rights before the job runs. If the worker treats `authorized=true` in a message as permanent truth, it can read data after privileges expired. Establish an explicit **authorization timing policy**: verify at creation, at execution, at file generation, and at download (per risk and intent). For sensitive data, worker-side re-evaluation and/or consistent data-layer constraints are usually necessary.

### 5.4. Using broad privileges and datasets after a narrow check

The API might properly check `canRead(report-17)`, yet the worker executes `SELECT * FROM reports WHERE tenant_id = ?` and exports **all** reports in the tenant. The prior check did not cover the dataset actually retrieved. The deputy must bind **exact action, object, and scope** through execution.

## 6. Designing secure flows across API, queue, and worker

A sound design can use a **server-issued job ID**, a durable job record, and an outbox to emit messages. Users can request exports only per current permissions; the worker receives only `jobId`, loads the authoritative job record, and re-verifies all conditions before reading data.

```mermaid
sequenceDiagram
    participant U as User
    participant A as Export API / PEP
    participant P as PDP / entitlement service
    participant D as DB + job store + outbox
    participant Q as Queue
    participant W as Worker / PEP
    participant S as Private storage

    U->>A: POST export(reportId)
    A->>P: canExport(user, reportId, tenant, context)?
    P-->>A: ALLOW or DENY/ERROR
    A->>D: If ALLOW, create job bound to user/tenant/reportId
    D-->>Q: Publish jobId via outbox
    Q->>W: jobId
    W->>D: Read job and authoritative resource metadata
    W->>P: Re-evaluate requester + worker scope
    P-->>W: ALLOW or DENY/ERROR
    W->>D: Export with tenant/resource/permission predicates
    W->>S: Save private file under job scope
    U->>A: Request job/file download
    A->>P: Check current download permission
    P-->>A: Decision
    A-->>U: File or short-lived scoped URL
```

This sequence mandates that the worker **never extracts tenant, user, or report directly from untrusted payloads** to determine rights. It reads the server-created job record and verifies integrity, state, and current permissions. If the business model allows executing jobs under permissions valid **at job creation time**, use a **scoped, time-bounded, revocable capability** issued by an authorization service and tamper-protected—never an easily forged `approved=true` flag in the queue.

### Required constraints

1. **Requester identity:** derive subject ID and tenant membership from trusted authentication/authorization. If supporting acting-on-behalf-of, store both requester and delegated actor.
2. **Action:** bind specifically to `report:export`; never infer `report:delete`, `user:admin`, or rights across all reports.
3. **Resource:** bind strictly to the specific report ID and export dataset; avoid wildcards beyond approved scope.
4. **Context:** preserve required facts such as verified tenant, policy version, purpose, job expiration, and MFA level; re-read mutable conditions if policy requires.
5. **Workload authority:** service accounts receive only required technical actions; separate permissions across DB, queue, object storage, and signing.
6. **Enforcement:** PEPs at API, worker, and download path; DB/repositories apply data-use predicates to mitigate TOCTOU.

## 7. TypeScript example: checking permissions in both API and worker

The example below assumes the business rule: users hold `report:export` in their tenant, the report is `READY`, and the requester **must still hold permission when the worker executes**. This is illustrative architecture code; adapters must implement transactions, consistency, and validation properly.

```ts
type Principal = {
  userId: string;
  activeTenantId: string; // server-derived, membership-verified
};

type Report = {
  id: string;
  tenantId: string;
  status: "READY" | "DISABLED";
  authzVersion: number;
};

type ExportJob = {
  id: string;
  requesterUserId: string;
  authorizedTenantId: string;
  reportId: string;
  action: "report:export";
  state: "PENDING" | "RUNNING" | "DONE" | "REJECTED";
};

async function createExportJob(
  principal: Principal,
  requestedReportId: string
) {
  // reportId is client input; resource metadata comes from trusted store.
  const report: Report | null =
    await reportRepository.readAuthzSnapshot(requestedReportId);
  if (!report) throw new NotFoundError();

  const decision = await policyEngine.canExportReport({
    requesterUserId: principal.userId,
    tenantId: principal.activeTenantId,
    action: "report:export",
    report
  });
  if (decision !== "ALLOW") throw new ForbiddenError();

  if (report.tenantId !== principal.activeTenantId ||
      report.status !== "READY") throw new ForbiddenError();

  // Job + outbox written inside the same transaction.
  return jobStore.transaction(async tx => {
    const job = await tx.createJob({
      requesterUserId: principal.userId,
      authorizedTenantId: principal.activeTenantId,
      reportId: report.id,
      action: "report:export",
      state: "PENDING"
    });
    await tx.appendOutbox({ type: "ExportRequested", jobId: job.id });
    return { jobId: job.id };
  });
}

async function runExportJob(jobIdFromQueue: string) {
  // Worker identity authenticated by infrastructure; never read from queue payload.
  const worker = await workloadIdentity.requireTrustedWorker();
  const job: ExportJob | null = await jobStore.claimPending(jobIdFromQueue);
  if (!job) return; // skip unknown, duplicate, or already processed jobs

  try {
    const requester = await identityService.loadCurrentEntitlements({
      userId: job.requesterUserId,
      tenantId: job.authorizedTenantId
    });
    const report = await reportRepository.readAuthzSnapshot(job.reportId);
    if (!requester || !report) throw new ForbiddenError();

    const decision = await policyEngine.canExportReport({
      requesterUserId: requester.userId,
      tenantId: job.authorizedTenantId,
      action: job.action,
      report,
      entitlements: requester
    });

    // Both caller rights and workload rights must hold for this tenant/resource.
    const workerAllowed = await workloadPolicy.canExecute({
      workloadId: worker.id,
      action: "report:export",
      tenantId: job.authorizedTenantId,
      reportId: job.reportId
    });
    if (decision !== "ALLOW" || !workerAllowed ||
        report.tenantId !== job.authorizedTenantId ||
        report.status !== "READY") throw new ForbiddenError();

    // Repository guards object and permission version at read time.
    const rows = await reportRepository.exportAuthorizedRows({
      reportId: job.reportId,
      tenantId: job.authorizedTenantId,
      requesterUserId: requester.userId,
      checkedAuthzVersion: report.authzVersion
    });
    await privateExportStorage.putForJob(job.id, rows);
    await jobStore.markDone(job.id);
  } catch (error) {
    await jobStore.markRejectedAndAudit(job.id, error);
    throw error;
  }
}
```

This is **not standalone runnable code**: `jobStore`, `identityService`, `policyEngine`, `workloadPolicy`, repository, and storage are adapters. Production systems must validate job schemas, expiry, state, retries/idempotency, size limits, authorization on `claimPending`, and proper error handling. `claimPending` must prevent unintended parallel execution; `markRejectedAndAudit` must never log secrets or exported data contents.

**Security point:** `exportAuthorizedRows` must genuinely enforce tenant, resource, and remaining permission predicates. Simply accepting `requesterUserId`/`checkedAuthzVersion` parameters without using them to constrain the backend query is **insufficient**. If permissions depend on owner, ACLs, roles, or DB state, apply query predicates, transactions, or suitable consistency checks. Output files must remain private and downloadable only after a separate authorization check.

For flows allowed to preserve permission validity **as of job creation time**, replace requester re-checking with a **strictly scoped, explicitly valid delegation** (capability) issued by an authorization service, tamper-protected, bounded by `aud`, `action`, `resource`, `tenant`, `exp`, and revocable. That is an intentional design choice—and fundamentally **different** from trusting an unverified `authorized` boolean inside a job payload.

## 8. Token audience, scope, and delegated capabilities

A frequent cause of confused deputy in OAuth/JWT systems is a token minted for API A being accepted by API B because B checks only the signature or issuer. **Audience (`aud`)** identifies which resource server may accept the token; **scope** defines the action boundary per token contract; **tenant and object permissions** still require separate evaluation.

Example:

```json
{
  "iss": "https://identity.example.test/",
  "sub": "user-A",
  "aud": "urn:api:documents",
  "scope": "document:read",
  "tenant_id": "tenant-A"
}
```

If `billing-api` accepts this token to execute `invoice:approve`, it has confused the intended recipient and scope. Under **token exchange / on-behalf-of**, service A requests a fresh token scoped for service B within authorization-server limits. Service B must still verify issuer, audience, token type, scope, and resource/context permissions, rather than assuming "service A is authenticated" authorizes arbitrary user actions.

A worker capability, if used by the architecture, could carry these constraints (illustrative only, not a mandatory standard JWT format):

```json
{
  "issuer": "internal-authorization-service",
  "audience": "export-worker",
  "requester": "user-A",
  "actor": "export-api",
  "action": "report:export",
  "tenant_id": "tenant-A",
  "resource_id": "report-17",
  "job_id": "job-904",
  "expires_at": "2026-11-28T12:30:00Z",
  "delegation_id": "delegation-718"
}
```

A capability provides security **only when** the worker verifies issuer, signature/MAC or trusted backing store, audience, expiration, resource scope, revocation status, and job binding, while preventing replay via ID/nonce or single-use state when needed. Never allow clients to mint or modify capabilities. Also avoid issuing mega-tokens with broad audiences and scopes merely to save token requests.

### Questions to decide the delegation model

- **Who is represented?** Real user, service account, or an actor delegated on another user's behalf?
- **What may the deputy do?** `report:export` one report, or any action on any resource?
- **When does authority expire?** Expiry, role revocation, user leaving tenant, job completion, or session termination?
- **Can the deputy prove scope?** Does the service receive an audience-bound token or fetch jobs/capabilities from a trusted store?
- **Who blocks on failure?** PEPs at the API, worker, downstream API, and download endpoint must all block within their respective boundaries.

## 9. Defense in depth: blocking deputy abuse across layers

| Layer | Control | Residual risk if used alone |
|---|---|---|
| **API authorization** | Check caller, action, report ID, owner/ACL, tenant/context before creating job. | Roles/ACLs may change after job creation. |
| **Job/capability binding** | Server-issued job ID; durable record with actor, action, tenant, resource, expiry, retry policy. | Worker might skip checks at execution time. |
| **Worker authorization** | Authenticate worker; re-evaluate requester/delegation as required; fail closed on PDP errors. | DB queries might still fetch out-of-scope data. |
| **Database enforcement** | Predicates on tenant, resource, owner/ACL, authz version, or trusted row-level security. | Output files placed in storage could be mis-shared. |
| **Storage/download** | Private buckets, per-job keys, separate download authz, short-lived URLs. | Overly broad signing credentials or leaked URLs remain risky. |
| **Audit/monitoring** | Correlate actor, requester, resource, decision, policy version, job ID, and outcome. | Auditing cannot replace blocking access at PEPs. |

With **RBAC**, caller roles apply strictly within the right tenant; a worker's "admin" role is an infrastructure privilege, not a user role. With **ABAC**, conditions like MFA, employment status, resource state, or location can change; specify data freshness bounds. With **object-level authorization**, report IDs and owner/ACLs must come from trusted sources. With **tenant isolation**, every execution layer and data store must use the verified tenant.

### Fail closed while distinguishing error types

If the PDP, entitlement resolver, or job store is unavailable, the deputy must never treat that error as permission. Block the operation and log `ERROR`/`INDETERMINATE` accordingly. A `DENY` due to genuinely missing user permissions differs from an `ERROR` due to inability to verify permissions, so emit distinct error codes and metrics to investigate outages without falsely flagging users as attackers.

## 10. Testing the threat model and attack scenarios

Effective tests verify both **decisions** and **actual outcomes**. An API returning `403` is insufficient if a worker still generated the CSV beforehand, or an old download URL still accesses another tenant's data.

| Scenario | Outcome to verify |
| --- | --- |
| Authorized user A exports tenant A report | Valid job created, worker reads only granted report/dataset; download controlled. |
| User A changes `reportId` to another user's report in same tenant | If disallowed by policy, API/worker block and produce no file. |
| User A changes `tenantId` to tenant B | Server ignores client-sent tenant and returns zero B data. |
| User A holds role in tenant A but not in B | Role is not applied cross-tenant, even via a broadly privileged worker. |
| User permitted at job creation has role revoked before execution | Worker applies defined revocation policy: rechecks or verifies capability validity. |
| Worker receives non-existent `jobId` or tampered job | Does not execute; emits appropriate audit/metrics. |
| Old message replayed after job completion | Does not re-run or produce out-of-scope export; honors idempotency. |
| Service A forwards `aud=A` token to service B | B rejects wrong-audience token rather than authorizing by service A identity alone. |
| Caller sends `on_behalf_of=admin` or `X-User-Id` | Server rejects unauthenticated values as principal/delegation claims. |
| Worker runs `WHERE id=?` omitting tenant/owner | Negative integration test catches out-of-scope data, enforcing predicate fix. |
| API permits exporting one report yet worker exports whole tenant | Inspect file contents, row counts, and each row's ID/tenant; catches scope expansion. |
| PDP timeout or missing resource metadata | Exports nothing; logs `ERROR` rather than converting to `ALLOW`. |
| User B obtains user A's export URL | Download blocked by permission or recipient/scope/expiry-bound capability. |
| Client asks service to fetch internal network URL | Destination policy and egress controls block disallowed targets; test redirects/DNS per model. |

For **BOLA/IDOR** testing, use two accounts in the same tenant with differing object permissions, plus another tenant to test isolation; exercise detail, search, export, and download paths. For **BFLA**, call admin or permission-granting job endpoints directly even when hidden in the UI. For **TOCTOU**, deliberately alter owner/ACL/tenant or roles between job creation, worker execution, and file download to verify when revocation takes effect.

### Policy unit tests and integration tests belong together

**Unit tests** verify `canExport(requester, action, resource, context)` returns `DENY` on tenant mismatch, missing permissions, or locked reports. **Integration tests** prove the API **calls the PEP**, the worker **does not bypass policy**, the repository **does not over-query**, and storage **does not mint unauthorized URLs**. A correct PDP cannot protect the system if the deputy ignores its results.

## 11. Auditing: who requested, who executed, and who received data?

To investigate confused-deputy incidents, logs recording only `service=export-worker` lack critical context. Log **requester**, **actor/deputy**, **action**, **resource**, **tenant**, **policy version**, decisions at each PEP, timestamp, `job_id`/`request_id`/`trace_id`, and final status.

Example audit event when a worker rejects a request whose permissions were revoked:

```json
{
  "event_type": "AUTHORIZATION_DECISION",
  "event_id": "1e9ff397-b0e5-4ae6-8d25-e60e4f6af17a",
  "occurred_at": "2026-11-28T12:25:00Z",
  "job_id": "job-904",
  "requester_subject_id": "user-A",
  "actor_service_id": "export-worker",
  "action": "report:export",
  "resource": { "type": "report", "id": "report-17", "tenant_id": "tenant-A" },
  "decision": "DENY",
  "reason_code": "REQUESTER_PERMISSION_REVOKED",
  "policy": { "id": "reports.export", "version": "v6" },
  "enforcement_point": "ExportWorker.runJob",
  "enforcement_result": "BLOCKED"
}
```

Never log JWTs, API keys, refresh tokens, full queue messages, or report contents in audit logs. When users act via valid delegation, record both actor and represented subject, plus delegation ID/version where relevant. Also audit **capability issuance**, **URL signing**, **role/ACL changes**, and **file downloads** to determine whether data actually left the system.

Monitor suspicious patterns such as one user requesting many reports from other tenants, a deputy producing unusually high export volumes, repeated `INVALID_AUDIENCE` errors, surges in post-revocation job blocks, or mismatches between approved jobs and generated files. These are signals; correlate access logs, decision logs, and business audits before declaring an incident.

## 12. Practice exercise: does a privileged service account make a request valid?

A sales system has `invoice-worker` running with a service account holding technical permission `invoice:approve` across all tenants. User `user-7` is an `accountant` in `tenant-A` with **no** invoice-approval permission, yet the API allows enqueueing:

```json
{
  "action": "invoice:approve",
  "tenantId": "tenant-B",
  "invoiceId": "invoice-B-88",
  "onBehalfOf": "admin-B"
}
```

The worker reads the message, authenticates its own service account, and updates the invoice to `APPROVED`.

**Questions:** is this a confused deputy? Which boundaries lacked controls? What tests should be added?

**Suggested solution:** Yes, this is a **confused deputy**: the user lacks `invoice:approve`, yet the worker exercises its strong credentials to approve the invoice on the user's behalf. The client also controls `tenantId` and `onBehalfOf`, introducing spoofing and cross-tenant risks. Controls needed: check user permissions at the API against the authoritative invoice and verified tenant; persist a server-side job bound to requester/action/resource; worker verifies message provenance, delegation, and current requester permissions per contract; update DB using tenant/invoice/status predicates and proper transactions; audit requester, deputy, policy, and outcome. Test with an unprivileged user in tenant A, switching to tenant B, claiming admin, replaying messages, revoking permissions, and simulating PDP errors; confirm the **invoice status never changes** in any denied case.

## 13. Confused deputy prevention checklist

1. **Map delegation paths:** identify requester, deputy, owner/resource, actor, and all trust boundaries from client to data stores.
2. **Separate privileges:** deputy credentials serve technical operations only; requester rights are evaluated per subject, action, resource, and tenant/context.
3. **Prevent spoofing:** never trust `userId`, roles, tenants, `onBehalfOf`, or `approved` flags from clients/queues; use verified identities and facts.
4. **Bind delegation:** tokens/capabilities match issuer/audience, scope, resource, tenant, expiration, requester, and revocation mechanisms; service-to-service calls carry distinct workload identities.
5. **Enforce PEP on every execution path:** APIs, workers, downstream APIs, repositories, search/export, and downloads; critical policy errors must fail closed.
6. **Minimize privileges and blast radius:** least-privilege workload identities, restricted network/DB/storage access, avoid single all-powerful service credentials where scoping is possible.
7. **Ensure consistency:** define permission effective times, re-authorize when required, handle TOCTOU and stale caches, and verify exported data scope.
8. **Reconcile evidence:** audit requester + deputy + resource + policy version, alert on anomalies, test BOLA/BFLA, token replay, permission revocation, and async jobs.

**Confused deputy** shows that an authenticated service with strong technical privileges can still become an escalation vector if it forgets to check **what the requester is authorized to do**. Every action performed on a caller's behalf must bind to an explicitly scoped delegation, verified across trust boundaries, and enforced server-side all the way to data operations.
