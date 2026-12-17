# User Permissions and Service Permissions

In a modern application, an operation is rarely executed by a single user directly. When an employee clicks **"Export Report"**, the browser sends a request to the API; the API creates a job; a background worker queries the database, writes a file to object storage, and sends a notification. Along that path are at least **two distinct classes of privileged principals**: human users (*user*) and services, processes, or machine accounts (*service/workload*).

A common mistake is thinking "since the user logged in, the service can use all its own permissions to fulfill the request" or "calls from the internal network are inherently trustworthy". That can create a **confused deputy** flaw: a highly privileged service is steered by a caller into performing actions the caller was never authorized to perform.

Within the **Least privilege** topic of secure design, we must clearly define **who requests, who executes, which action is allowed, on which resource, and under which conditions**. User permissions and service permissions differ in purpose and lifecycle; when requests cross trust boundaries, both permission sets must be controlled.

## 1. Identity, Authentication, and Authorization

Three concepts to keep separate:

- **Identity:** the specific principal, such as user U142, workload `report-worker-prod`, or a scheduled sync job. Identities can belong to humans or machines.
- **Authentication:** how that principal proves who it is—for example, a verified user session, validly signed token, platform-issued workload identity, or mTLS certificate.
- **Authorization:** deciding **what action** the principal may take **on which resource** based on policy, time, and context.

An authorization decision typically evaluates:

~~~text
subject  = who is requesting or executing?
action   = read, export, write, approve, delete...?
resource = which invoice, which report, which bucket?
context  = tenant, environment, timestamp, state, active policy?
decision = ALLOW, DENY, or INDETERMINATE?
~~~

**Successful authentication does not imply permission for every operation.** Likewise, a service technically able to query a DB is not automatically allowed to return all DB data to any user. Business rules and infrastructure boundaries must be enforced at the appropriate layers.

## 2. Comparing User Permissions and Service Permissions

| Criterion | User Permissions | Service Permissions |
|---|---|---|
| **Subject** | Specific human user, group, or business role. | API, worker, scheduler, system service, or workload. |
| **Goal** | Define business operations and data a user may access. | Define technical resources and APIs a service may access to perform its job. |
| **Example** | View tenant A invoices; export accounting reports; approve payments up to a limit. | Read reporting tables; pull messages from queue; write objects to temp bucket; call payment API. |
| **Policy Source** | RBAC, ABAC, ownership relationships, tenant, object status, limits. | IAM, service accounts, network policies, DB privileges, OAuth scopes, assigned resources. |
| **Lifecycle** | Hiring, team transfer, role grant/revocation, session end. | Deployment, workload changes, credential rotation, service decommissioning. |
| **Auditing** | Who requested, action, data, result, and reason. | Which service executed, using which identity/role, calling which resource, on whose behalf if any. |
| **Over-Privilege Risk** | Compromised account abuses business behavior. | Compromised workload can bulk-read/modify data or pivot into infrastructure. |

For example: an employee has permission to **view tenant A invoices**, yet has no permission to **delete the invoice storage bucket**. A report export worker has permission to **write files to a temporary prefix**, yet needs no cloud admin rights, backup deletion rights, or access to other tenants' data.

Least privilege applies **independently to each principal type**: users are scoped tightly to business needs, and services are scoped tightly to technical duties. To protect data, broad infrastructure permissions on a service must never replace business-level user authorization checks.

### 2.1. A user role is not a DB role

An "accountant" role in the application may allow viewing and exporting reports, whereas the DB login account belongs to the service; users do not necessarily have DB accounts. The service must translate business requests into safe, scoped DB operations. You cannot say "the DB account has SELECT" and conclude users may read every selectable record.

### 2.2. A service account is not a virtual employee

A service account can run autonomously outside business hours without an interactive user. It still needs an **owner, purpose, granted policies, environment, lifecycle, and activity trail**. Using a real human account with a long-lived password for automated jobs makes revocation and attribution difficult.

## 3. Distinguishing Requester and Executor

A multi-service request involves two distinct principals:

1. **Requester:** the person or system initiating the request; must hold permission for the business outcome.
2. **Executor:** the service carrying out operations using its workload identity; may use only technical resources within task scope.

Report processing flow:

~~~mermaid
flowchart LR
    U["Tenant A User"] -->|"Authenticated session"| A["Report API: check permissions"]
    A -->|"Scope-bound job"| Q["Queue"]
    Q --> W["Worker: dedicated workload identity"]
    W -->|"Minimal DB role"| DB[("DB: tenant data")]
    W -->|"Write temp file"| OBJ[("Private object storage")]
    A --> LOG["Audit: requester and executor"]
    W --> LOG
~~~

Control points along the flow:

- **Gateway/API:** verify user identity, check action + resource + tenant, separate view and export permissions.
- **Queue:** jobs are created from server-verified context; tenant, user, report, and data scope fields must never be trusted verbatim from the client.
- **Worker:** uses dedicated service credentials to read data and write files with minimal privilege; verifies job validity and re-checks permissions when policy requires.
- **File store:** private by default; bucket/prefix permissions, deletion TTLs, and download paths must be authorized.
- **Audit:** record both requester and executing service so anomalies trace back to the true cause.

### Three common execution patterns

| Pattern | Permission Source | Example |
|---|---|---|
| **User-initiated** | User permission on resource combined with service technical rights. | User A exports tenant A report. |
| **Delegated / on-behalf-of** | Valid delegation rights, bounded audience and scope, plus target service policy. | API calls document service on behalf of logged-in user. |
| **Service-initiated** | Service/job permissions and approved task conditions; no interactive user session. | Scheduler deletes expired temp files; worker runs periodic reconciliation. |

**Do not force every internal call to carry a user token.** A maintenance job with no interactive user is legitimate when backed by its own workload identity and policy. Conversely, **holding a service token does not prove the end user was authorized**.

## 4. Effective Permissions When a Service Acts on a User's Behalf

For user-requested business flows, a safe model is:

~~~text
ALLOW ACTION WHEN:
    requester is permitted to perform action on resource in context
AND executor is permitted to perform technical operation on destination
AND resource / tenant / state constraints remain valid

If any mandatory condition cannot be verified:
    do not execute sensitive operation.
~~~

This is a **design principle**, not a copy-paste algorithm for every IAM product. Real policies may use RBAC, ABAC, ReBAC, OAuth, or custom business rules. What matters is preserving mandatory conditions as requests pass from service A to service B.

### 4.1. What if a service has broader data access than a single user?

A shared API may connect to a DB using a role that reads multiple tenants, while an individual user may only view their own tenant. That can be a valid implementation choice, yet it creates **high blast radius** if the app misses a check or is compromised.

Mitigations: split workloads when needed, use dedicated DB roles, scope queries by tenant, apply Row-Level Security (RLS) where appropriate, enforce object-level API authorization, and inspect logs. If DB RLS relies entirely on a tenant context set by the app, assess the risk of app compromise or mis-assigned context; RLS is not automatically completely independent from the API.

### 4.2. Confused deputy

Suppose the report worker can read invoices for both tenants A and B, while user A may only read A. The user sends tenant B in the payload. If the worker trusts that parameter and uses its DB rights to export B, the user has **borrowed the worker's privileges** to bypass authorization.

To prevent this: the API verifies business permissions **on the specific resource**, ignoring client-asserted tenants; the worker uses only verified context; DB and storage restrict privileges; and logs support detection and reconciliation.

## 5. Detailed Example: CSV Export in a Multi-Tenant SaaS

Suppose a platform has two user groups and three services:

- **Tenant A Accountant:** views and exports tenant A transactions.
- **Tenant A Admin:** manages tenant A members' permissions, without platform-wide admin rights.
- **Report API:** receives requests, authenticates users, checks policies, and creates jobs.
- **Report Worker:** queries data, builds CSVs, and writes temp files.
- **Notification Service:** receives completion events, needs no CSV content access.

### 5.1. Permission matrix

| Subject | Actually Needed Permissions | Permissions to Avoid |
|---|---|---|
| Tenant A Accountant | View/export assigned reports in A. | View tenant B; alter IAM; read secrets. |
| Tenant A Admin | Manage members and roles within A per rules. | Grant platform-admin roles or tenant B access. |
| Report API | Check permissions, create jobs, read status, request safe downloads. | Delete backups, manage cluster, alter IAM policies. |
| Report Worker | Read eligible datasets; write objects to temp export prefix. | Modify source data, read all secrets, delete production buckets. |
| Notification Service | Receive event metadata and send notifications. | Read transaction tables or download CSVs. |

### 5.2. Insecure example

~~~typescript
// WRONG: service has broad DB access and trusts client-sent tenantId.
async function exportReport(request: Request) {
  const tenantId = request.body.tenantId;
  const rows = await adminDb.queryAllTransactions({ tenantId });
  return createCsv(rows);
}
~~~

A user logged into tenant A only needs to change `tenantId` to B to exploit this if the API skips resource-level checks. Validating the token at the gateway **does not resolve** authorization to read B's data.

### 5.3. Design checking both sides

~~~typescript
// Illustrative code; helpers represent policies to implement.
async function createExport(ctx: AuthenticatedContext, input: ExportInput) {
  // ctx is built from server-side auth, ignoring self-asserted body/headers.
  if (!ctx.authenticated) return { status: 401 };
  if (!isValidInput(input)) return { status: 400 };

  const report = await reports.getMetadata(input.reportId);
  const decision = await policy.evaluate({
    actorId: ctx.userId,
    tenantId: ctx.tenantId,
    action: "reports.export",
    resource: report
  });

  if (decision === "DENY") return { status: 403 };
  if (decision !== "ALLOW") return { status: 503 };

  // Tenant and permitted fields come from verified data.
  const job = await reportQueue.enqueue({
    requesterId: ctx.userId,
    tenantId: ctx.tenantId,
    reportId: report.id,
    allowedFields: getAllowedFields(ctx, report)
  });
  return { status: 202, jobId: job.id };
}

// Worker uses dedicated workload identity with minimal read/write permissions.
// Must protect job context, constrain queries, and re-check when required.
// Download API must re-check downloader permissions on the job/object.
~~~

Above, **ALLOW** must be evaluated against the real object and tenant; merely finding the report in the DB is not enough to grant access. The worker does not use a DB superuser account just because it is convenient. Additional steps must cover: queue access controls, quotas, input validation, duplicate-job protection, resource limits, permission revocation, file lifecycle management, auditing, and network error handling.

### 5.4. User loses permission while a job is running

User A held permission at 10:00 and created a job; at 10:05 permission is revoked; at 10:30 the worker begins processing. Clear rules are needed for:

1. **Effective permission timestamp:** at job creation, before execution, before download issuance, or all three?
2. **Locked scope:** which policies allow permission snapshots, until when, and which data qualifies as sensitive?
3. **Revocation path:** how are jobs canceled, downloads blocked, and temporary objects deleted?
4. **Issued files and URLs:** pre-signed URLs typically act as *bearer credentials* until expiry; if immediate revocation is needed, downloads may need to pass through an authenticated endpoint that re-checks permissions.

For sensitive data, **re-checking permissions before execution and download** is usually appropriate when policy demands timely revocation. Test queued, running, and completed job states, as well as cases where the authorization service cannot determine permissions.

## 6. Service-to-Service Authorization

"Internal calls" are not safe by default. When service A calls service B, separate:

- **Service authentication:** B verifies A's workload identity via valid tokens, workload identities, or properly managed mTLS.
- **Service authorization:** B checks whether A is allowed to call the requested endpoint and action on the corresponding resource.
- **User delegation:** if B acts on a user's behalf, B must preserve delegation scope and apply its own policy. A bare service token does not prove the original user's permissions.
- **Data authorization:** even a valid service call must restrict which data and tenants are processed.

### 6.1. Scopes, audiences, and tokens

Tokens must be fully verified for their intended use: signature, issuer, audience, validity window, subject, and permission scopes. A scope like **reports.read** only authorizes calling a group of APIs; it **does not automatically** prove access to any specific report or tenant.

In *on-behalf-of* flows, use identity-platform-supported delegation/token exchange that issues tokens with the right audience and needed permissions. Do not casually reuse access tokens issued for a different API, and **never place service credentials inside browser JavaScript or mobile apps**.

### 6.2. Provisioning service credentials

| Approach | How Permissions Are Scoped | Risks to Manage |
|---|---|---|
| **Platform workload identity** | Binds specific workload to minimal IAM role; trust relationship checks issuer/subject/audience. | Overly broad trust allows other workloads to impersonate. |
| **Dynamic short-lived tokens** | Narrow scope and audience, short TTL, clear issuance/revocation workflow. | Tokens leaked in logs or issued with wrong scope. |
| **mTLS** | Verifies peer identity and secures transport; manages certificates. | Confusing holding a cert with permission to call every API. |
| **Long-lived API keys/secrets** | Use secrets manager, scope bounds, rotation, monitoring. | Leaked secret exploited long-term; hard to trace if shared across services. |

Prefer workload identities and short-lived credentials where infrastructure supports them. If one service is compromised, the goal is that its credentials are **insufficient** to alter global IAM, access every tenant, or delete backups.

## 7. Least Privilege at Each Trust Boundary

| Layer | Permissions to Have | Common Mistakes |
|---|---|---|
| **Client/UI** | Sees only session-permitted data and features; holds no service secrets. | Hiding buttons instead of API authorization; embedding admin keys in apps. |
| **Gateway** | Authenticates, controls routing, and rate-limits; trusts identity headers only from trusted origins. | Letting clients spoof user/tenant headers forwarded to backends. |
| **Business API** | Authorizes action + resource + tenant + state; separate infrastructure rights. | Checking only "logged in" without checking resource IDs. |
| **Worker/job** | Accepts only valid job types; restricted DB and file storage writes. | Sharing DB admin rights across all workers. |
| **Database** | Table/operation-scoped roles, data bounds, RLS where appropriate. | Runtime service using superuser or RLS-bypass rights. |
| **Object storage** | Task-scoped bucket/prefix, private by default, TTL. | Export service able to delete backups or grant public URLs. |
| **CI/CD** | Deploys only needed environments; separates secrets, IAM, and production. | One pipeline token able to edit all policies and disable audits. |
| **Audit/backup** | Event write rights; retention/recovery governed by a separate privilege domain. | Service able to delete its own audit trails and backups. |

Layers must reinforce one another: business checks in APIs, technical restrictions in DB/storage, and independent auditing. **Independence is relative**: if RLS trusts tenant context blindly set by the API, a compromised API can subvert DB protective assumptions. Thus, inspect bypass paths and common-cause failures.

## 8. Provisioning and Revocation Lifecycle

### 8.1. For users

User permissions tie to tasks, organizations, projects, and durations; significant grants require an accountable approver. When a user changes roles or leaves the organization, revoke related permissions, login sessions, and tokens per policy. Periodically review residual permissions, unused admin rights, and cases where one person can self-grant or self-approve privileges.

Being tenant A admin does not mean system admin, tenant B admin, or cloud infrastructure admin. Separate permissions by actual scope.

### 8.2. For services

Every service account needs an owner, purpose, environment, resource limits, and credential delivery method. When functionality changes, review the role; when a service retires, disable its identity and revoke credentials. Avoid sharing a single key across development, staging, and production.

Service permissions should not **accumulate indefinitely** after every deployment. Observe actually used permissions and test valid flows before narrowing, avoiding production outages.

### 8.3. Temporary and emergency permissions

Rare tasks like fixing production data or restoring backups can use **just-in-time** permissions: granted only when needed, short-lived, strongly authenticated, justified, and audited. *Break-glass* procedures must be pre-designed with accountable owners and monitoring; never use root credentials casually when errors appear.

If the policy service cannot return a reliable decision, the system must not allow sensitive operations by default. To boost availability, design fallbacks, timeouts, bounded retries, and decision caches with proper TTLs and revocation rules rather than disabling authorization.

## 9. Typical Flaws When Mixing User and Service Permissions

### 9.1. Confused deputy

A service able to read all tenants trusts a user-supplied parameter. The user borrows the service's privileges to read another tenant's data. **Controls:** verify resource and tenant at the API, trusted job data, restricted DB roles, and cross-tenant tests.

### 9.2. Service impersonation

All services share one API key; a low-sensitivity service is compromised and calls endpoints on the finance service. **Controls:** dedicated identity per workload, narrow audience/scope, service B verifies both A's identity and A's permissions, credential rotation.

### 9.3. Privilege escalation

A role-change API checks only that the user is logged in; a tenant admin assigns themselves system-admin rights. **Controls:** verify permissions of actor, target user, target role, and tenant scope; separate approvals and audit where needed.

### 9.4. Stale authorization

A job is created while permitted yet executes after the user's access is revoked. **Controls:** define re-check points, TTLs, job cancellation, download URL restrictions, and temporary file deletion.

### 9.5. Shared credentials and roles

Multiple workers share a DB superuser, holding overly broad permissions with no attribution. **Controls:** service × resource × action matrix; separate roles and per-environment privileges; functional verification and old-credential revocation.

## 10. Testing Both User and Service Permissions

Tests needed when reviewing an architecture:

| Scenario | Result to Prove |
|---|---|
| User A changes invoiceId/reportId to a tenant B object. | API denies access even though user A is validly logged in. |
| Read-only user calls the export endpoint directly. | Service does not create an unauthorized export job. |
| Worker uses its dedicated credential to access DB tables/scopes outside need. | DB denies ungranted operations. |
| Service A sends a token with an audience meant for a different service. | Target API rejects wrong-audience token. |
| Client spoofs user/tenant or scope headers. | Backend ignores unverified client claims. |
| User permission is revoked while job is queued, running, and ready to download. | Revocation policy takes effect at all designed checkpoints. |
| Policy service times out or returns INDETERMINATE. | Sensitive operations do not proceed under broader default rights. |
| Notification service credentials are leaked. | Cannot read transactions, CSVs, alter IAM, or delete backups. |
| Admin and audit paths are attacked. | Admin rights are bounded; critical logs resist deletion/tampering from the same compromise. |

When testing, inspect not just HTTP status codes but also **DB state, created objects, message queues, effective permissions, and audit events**. An API returning 403 while the worker still writes a file with sensitive data may fail requirements.

Useful operational metrics: count of unused admin/service permissions, overdue credential rotations, rate of blocked cross-tenant attempts, indeterminate authorization errors, jobs canceled due to revocation, and unexpected infrastructure actions. Distinguish misconfiguration from actual unauthorized access during investigations.

## 11. Pre-Decision Architecture Checklist

1. **Which user** may perform which action on which object and tenant? Does permission depend on state or limits?
2. **Which service** uses DB, queues, storage, network, secrets, and IAM? Are permissions narrow enough?
3. **Who requests, who executes**, and who grants? Does auditing capture both identities?
4. **Where are trust boundaries?** Are tokens, roles, tenants, and resources verified at point of use?
5. **Which direct paths bypass the API?** Are workers, DB, object storage, and internal endpoints protected?
6. **Do userless jobs** have their own identity, policy, and scope?
7. **How are mid-flight permission changes** handled? Are jobs, caches, and download URLs revoked appropriately?
8. **When authorization is unavailable**, does the system fail secure and support recovery?
9. **How many systems, tenants, data records, and backups** can one compromised credential affect?
10. **Does test evidence** prove both user and service permissions are restricted, including during failures?

Simple decision template:

~~~text
Feature: Tenant A user exports report.
Requester: authenticated user; holds reports.export on a report in A.
Executor: report-worker-prod, dedicated workload identity.
Worker permissions: read needed data tables; write temp objects;
                    cannot modify source data or delete backups.
Boundaries: client -> API -> queue -> worker -> DB/object storage.
Invariant: no cross-tenant export; never trust unverified tenant headers.
On policy failure: INDETERMINATE -> create no job, return transient error.
On revocation: re-check per policy before execution/download.
Evidence: IDOR/BOLA tests, service tokens, DB roles, timeouts, audit.
Residual risks: shared DB credentials; redistribution of downloaded files.
Owners: product owner and security owner; review when data changes.
~~~

## 12. Self-Assessment Questions

1. User A may read only tenant A, yet the API holds DB credentials reading all tenants. Why can we not conclude A may view tenant B?
2. A worker runs at midnight with no logged-in user. Which identity and permissions should it receive?
3. Why does mTLS prove who service A is without proving a user may view a report?
4. When a user loses permissions while a job runs, at what points should re-checks occur?
5. If a worker uses DB admin despite needing only SELECT on reports, how should permissions and tests change?
6. If gateway and API both trust a client-sent tenant header, is there real defense in depth?
7. When the policy service times out, may the worker's infrastructure rights be used to complete a sensitive request?
8. What details must auditing record to distinguish user privilege abuse from a compromised service?

**Conclusion:** **User permissions** govern the business actions a person may request on specific resources. **Service permissions** govern the technical operations a workload may perform across infrastructure, APIs, and data. Both must be designed, provisioned, and verified separately while preserving authorization context as requests cross services. Combining least privilege, secure defaults, defense in depth, clear trust boundaries, and fail-secure error handling minimizes the risk of a single compromised user or service leading to system-wide unauthorized access.
