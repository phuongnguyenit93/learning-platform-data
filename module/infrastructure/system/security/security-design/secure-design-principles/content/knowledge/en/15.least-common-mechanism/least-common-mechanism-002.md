# Reducing Shared Mechanisms Across Privilege Levels

Imagine a commerce platform with two workflows: regular users viewing reports for their own store, and operations administrators exporting system-wide reports for reconciliation. To save effort, the engineering team routes both through **the same endpoint, one queue, one worker, and one service account with read access across all stores**. The API checks permissions, then sends a message containing `reportId`, `tenantId`, and an `isAdmin` flag; the worker simply reads the flag to decide how to query data.

The design looks convenient, yet a bug in message creation or a single unguarded endpoint can let a regular user's task **borrow the privileges of the admin worker**. If the queue, cache, and credentials are also shared, a small flaw can cross the boundary between two privilege levels that should remain independent.

This is the problem the **least common mechanism** principle aims to address. When multiple principals, trust zones, or privilege levels rely on the same mechanism, that mechanism can become a vector for **error propagation, data leakage, interference, privilege escalation, or control bypass**.

In the *Secure Design Principles* module, the lesson **"Reducing Shared Mechanisms Across Privilege Levels"** focuses on designing systems so **low-privilege users cannot indirectly steer high-privilege components**, while keeping operations practical. The approach combines **least privilege, secure defaults, defense in depth, fail-secure error handling, trust boundary definition, attack surface reduction**, and pre-deployment architectural review.

## 1. What Is Least Common Mechanism?

**Least common mechanism** is a security design principle that encourages **reducing the number of mechanisms or resources shared by users, principals, or zones with different trust levels**. The reason is not merely reducing technical coupling: a shared mechanism can become an unintended point of interaction between principals.

In modern software, a "mechanism" may be:

- A **service**, API, job worker, or command executor.
- A **queue**, event bus, cron scheduler, or workflow engine.
- A **cache**, session store, temporary directory, or object storage.
- An **account**, service account, secret, token, or cloud IAM role.
- A **database connection**, connection pool, or data access layer.
- A **CI/CD pipeline**, runner, release mechanism, or admin control plane.
- A **library component** handling data originating from multiple trust levels.

The principle does not forbid sharing every library, server, or platform. It requires evaluating **whether sharing a capability creates a path to cross privilege boundaries**, especially when a less-trusted party can influence state, configuration, inputs, or resources also used by a high-privilege party.

### Core Intuition

```text
Low privilege        High privilege
      \                  /
       \                /
        [Shared mechanism]
        [Broad perms/secrets]
                |
                v
         Sensitive assets
```

When two privilege levels share a component with privileged capabilities, answer: **where are inputs from the low-privilege side validated, is data/state isolated, and whose permissions does the mechanism use at execution time?**

If instead each side has an execution path and permissions suited to its task, the risk of one side affecting the other is usually far easier to control.

## 2. Distinguishing from Related Principles

It is easy to confuse *least common mechanism* with "as little code as possible" or "every task needs its own service." Neither is a default conclusion.

| Principle | Core Question | Example |
| --- | --- | --- |
| **Least common mechanism** | Does any shared mechanism create dangerous interactions across different principals/privilege levels? | Do not share an admin and user worker if users can trigger admin behavior |
| **Least privilege** | How much permission is enough for an identity to do its job? | A report-export worker for tenant A has no permission to read all tenants |
| **Separation of duties** | Are conflicting steps split across independent principals? | The creator of a payout cannot approve their own payout |
| **Compartmentalization** | If one zone is compromised, how is spread contained? | Separate payment workloads and secrets from the web frontend |
| **Economy of mechanism** | Is the security mechanism simple enough to understand, review, and verify? | Standardize policies instead of maintaining dozens of tangled `if admin` branches |
| **Complete mediation** | Does every object access path enforce appropriate authorization? | Both worker and API enforce permissions on each resource |
| **Non-bypassability** | Is there any path around mandatory controls? | Direct queue messages cannot bypass the workflow's authorization check |

**Economy of mechanism** and **least common mechanism** sometimes create a trade-off: using one shared component can cut code duplication, but packing multiple privilege levels into one process easily creates a large blast radius. A sound pattern is typically **sharing reviewed code/policies where appropriate while separating identities, runtimes, data, and execution permissions across boundaries**.

### What Dimensions Define "Privilege Levels"?

Privilege is not just `user` versus `admin`. Systems also involve:

1. **Business permissions:** reading reports, editing orders, issuing refunds, granting roles.
2. **Data scope:** a single object, a tenant, a data region, or system-wide.
3. **Infrastructure permissions:** reading logs, deploying, modifying IAM, fetching secrets, accessing the control plane.
4. **Input trust level:** HTTP from the Internet, partner webhooks, internal events, approved operator actions.
5. **Environment:** development, staging, production; geographic region or cloud account.
6. **Duration and conditions:** temporary privileges tied to a ticket, on-call shift, or specific approval.

For example, two users both holding the `analyst` role in different tenants still have a **data boundary** to preserve. A service with `SELECT` on an entire table does not necessarily have business authority to approve transactions; yet an overly broad credential still amplifies impact when a bug occurs.

## 3. Why Do Shared Mechanisms Create Risk?

A shared mechanism can create several kinds of unintended interactions.

### 3.1. Confused Deputy — Borrowing a Privileged Component's Authority

A **confused deputy** occurs when a high-privilege component acts on behalf of a low-privilege principal **without properly distinguishing the requester's authority**.

Example: a worker has a credential to read all tenants; a user may only view tenant A. The user submits a job with `tenantId = tenant_B`; the worker trusts the payload and exports B's data. The user has no direct permission to read B, yet caused the privileged worker to do so.

**Control:** the worker must distinguish *the requester's identity and scope* from *the worker's own technical permissions*. Technical capability must never turn into business authority for a caller.

### 3.2. Shared State Leaking or Getting Poisoned

A cache keyed by `reportId` without tenant/principal/scope can return data viewed by the previous user. A shared temp directory with predictable filenames can let a low-privilege task overwrite a privileged task's output.

**Control:** isolate state along meaningful boundaries; design cache keys, namespaces, file paths, sessions, and cleanup policies with proper scope. Never treat randomized naming as a substitute for authorization.

### 3.3. Shared Credentials and Permissions Expanding Blast Radius

If the frontend, admin tool, and reporting worker all use one database user with access to the entire schema, leaking one credential impacts every business function. A single `backend-admin` role also makes it hard to tell which service actually needs which permissions.

**Control:** separate identities per workload/environment and DB/IAM roles suited to each action; restrict workloads from reading secrets or granting permissions to other workloads.

### 3.4. Interference and Availability Impact

A queue shared between routine email delivery and payment reconciliation can be flooded by user jobs, delaying or failing critical work. This is a **resource contention** issue, not only an authorization one.

**Control:** quotas, rate limits, concurrency caps, deadlines, capacity reservations, or separate queues/workers when needs and risks differ.

### 3.5. Unintended Information Channels

Even without reading data directly, one principal may infer another's activity via response times, cache occupancy, sequential identifiers, or queue state. Depending on the threat model, this forms a **side channel or covert channel**.

Not every auxiliary channel can be eliminated in a multi-user system; the goal is to assess sensitivity and apply proportionate controls such as resource isolation, reduced signal granularity, or restricted measurement capability. **Do not claim absolute isolation merely from separating two namespaces.**

## 4. Inventorying Currently Shared Mechanisms

Before changing architecture, build a table recording **who shares what and how each mechanism is authorized**.

| Mechanism | Principals Sharing It | Data/Permissions Involved | Evaluation Questions |
| --- | --- | --- | --- |
| API handler | Regular users and admins | Reading reports, system-wide exports | Does the same handler have a branch skipping checks when `isAdmin` is set? |
| Queue | Tenant requests and ops jobs | Job scope, payload, status | Who can publish, replay, or modify messages? |
| Worker | User exports and admin exports | Database reads, object storage | Can a user job trigger admin mode? |
| Database role | Frontend and report worker | Multi-tenant tables | Can one credential read/modify unnecessary resources? |
| Cache | Multiple tenants/roles | Reports, metadata, sessions | Are cache keys and TTLs bound to proper permissions? |
| Object storage | User files and admin exports | Files with sensitive data | Are buckets/prefixes/IAM/capabilities properly scoped? |
| CI runner | Experimental builds and prod deploys | Deploy tokens, signing keys | Can untrusted PRs touch production credentials? |
| Secret manager | Multiple services | Tokens, keys, accounts | Can workload A read workload B's secrets? |
| Observability | Logs from multiple privilege levels | Tokens, PII, business payloads | Can dashboard viewers read out-of-scope data? |
| Admin control plane | Support tools and production | IAM, deployments, policies | Can a low-privilege actor alter gates or mint higher identities? |

Do not assume every row in the table must be split into a separate service. Each separation decision should tie to a **concrete abuse path**, dependency evidence, and invariants that must hold.

### Shared Mechanism Diagram

```mermaid
flowchart TD
    U[Regular user: tenant A] --> API[Shared API]
    A[Admin: system-wide] --> API
    API --> Q[Shared queue]
    Q --> W[Worker with broad DB perms]
    W --> D[(Multi-tenant database)]
    W --> S[(Shared storage)]
    X[Ops tool] --> Q
```

Questions to answer:

- Does the API verify **user, action, resource, and tenant** separately for both flows?
- Can an unintended service publish directly to the queue?
- Does the worker distinguish approved jobs from an `admin` flag in the payload?
- Is the worker's DB role broader than what user jobs need?
- Do storage and download paths enforce proper ownership permissions?

## 5. Running Example: Report Exports for Users and Administrators

Consider two approved needs:

**Flow U — User export:** a user in tenant A can export a set of tenant A's invoices, restricted to the fields they are allowed to see.

**Flow P — Privileged export:** compliance or operations staff can export multi-tenant data when holding the required role, justification, and approvals; the data may be sensitive and requires detailed auditing.

### 5.1. Anti-Pattern: Funneling Everything into One High-Privilege Worker

```ts
// INTENTIONALLY INSECURE example.
async function exportWorker(message) {
  if (message.isAdmin === true) {
    const rows = await database.queryAllTenants(message.query);
    await bucket.put(message.outputKey, rows);
    return;
  }

  const rows = await database.queryTenant(
    message.tenantId, message.query
  );
  await bucket.put(message.outputKey, rows);
}
```

This snippet has several flaws:

1. `message.isAdmin` is data that is easily forged if a producer or queue path is abused.
2. The worker holds `queryAllTenants` capability in the same runtime as user jobs. A dispatch bug can easily jump from low privilege to high privilege.
3. Caller-controlled `message.query` and `message.outputKey` can open out-of-scope reads or writes.
4. There is no verification of requester, approval status, allowed fields, or job expiration.
5. There are no quota, retry, idempotency, or output partitioning controls; user jobs can interfere with privileged jobs.
6. Sharing the same database and bucket across all paths expands data exposure if the worker is compromised.

An `if (isAdmin)` check does not establish a privilege boundary if the same process holds permissions for both levels and inputs can steer the branch.

### 5.2. Target Design: Reducing Shared Execution Mechanisms Between Privilege Levels

You can keep a single **job contract** at the source-code level while deploying two execution planes:

- **User export plane:** dedicated queue, worker identity, and data access permissions strictly for tenant-scoped exports.
- **Privileged export plane:** separate queue/worker identity; accepts only jobs created via an approved admin channel with scope and audit; broader data permissions, yet still strictly scoped to the task.
- **Remaining shared points:** verified schema/job state machine, serialization library, or policy engine with clear contracts. These shared components **do not hold credentials for either privilege level**.

```mermaid
flowchart LR
    U[Regular user] --> UA[User Export API]
    UA --> UJ[(User job store)]
    UA --> UQ[User queue]
    UQ --> UW[User worker identity]
    UW --> UD[(User-scoped data)]
    UW --> US[(Private user exports)]

    A[Authenticated admin] --> PA[Privileged Export API + approval]
    PA --> PJ[(Privileged job store)]
    PA --> PQ[Privileged queue]
    PQ --> PW[Privileged worker identity]
    PW --> PD[(Privileged scoped data)]
    PW --> PS[(Restricted export storage)]
```

The diagram is a logical model: the system can share the same broker technology or cluster as long as **policies, identities, access paths, data, and actual permissions** are properly isolated. If two queues have different names but every producer can publish to both, the separation is purely cosmetic.

### 5.3. Invariants to Maintain

| Invariant | User Plane | Privileged Plane |
| --- | --- | --- |
| Who creates jobs? | Principal with `report.export` in tenant scope | Privileged principal with appropriate role and approval conditions as needed |
| Who publishes? | User export API identity | Privileged export API identity |
| What does the worker receive? | Job reference with owner/tenant/scope | Job reference with verified approval and scope |
| Data permissions | Only authorized data for the job/tenant | Data for the approved privileged task |
| Output | Private storage; only owner/authorized users can download | More strictly protected storage with appropriate retention and audit |
| On policy failure? | Do not export data | Do not execute privileged job |
| Replay/DLQ? | Does not grant privileges; re-verify state | Cannot force-run bypassing approval |
| Blast radius | User plane compromise does not grant all data | Privileged plane compromise must still be bounded to the task |

**Key takeaway:** the broader permissions of the privileged plane are the exact reason to *reduce shared execution mechanisms*, not a reason to skip business checks once inside the privileged plane.

## 6. Identity Separation Matters More Than Renaming Queues

Suppose two queues `exports-user` and `exports-admin` both run under the same `backend-admin` service account. Either worker can read every table, write every bucket, and assume the other's role. The system then has only **organizational** separation, not a **privilege boundary**.

### Desired Permission Matrix

| Principal/Workload | Needed Permissions | Unneeded Permissions |
| --- | --- | --- |
| `export-user-api` | Create user jobs and publish to `exports-user` | Publish to `exports-admin`, edit approvals |
| `export-user-worker` | Consume `exports-user`, read tenant data per job, write user exports | Read all tenants, fetch privileged secrets |
| `export-admin-api` | Create privileged jobs after policy/approval, publish to `exports-admin` | Directly execute exports bypassing workflow where policy requires |
| `export-admin-worker` | Consume `exports-admin` and read approved scope | Modify approval decisions, alter global IAM |
| `support-tool` | Inspect job status per granted permissions | Edit `scope` and replay as admin indefinitely |
| `ci-user-export` | Deploy user export plane | Deploy/modify secrets and IAM of privileged plane |

Effective permissions must be constrained **by action, resource, environment, duration**, and task type. Many cloud IAM systems and brokers support per-topic/queue, per-bucket/prefix, and per-identity permissions. For multi-tenant databases, separate roles/read models, views, Row-Level Security, or data partitioning based on risk; never assume a `SELECT` role is safe if it reads every row.

### Indirect Privilege Paths

Also examine permissions to:

- Create service accounts or attach roles to other Pods.
- Modify IAM policies or workload deployments.
- Read secrets from another zone.
- Invoke privileged functions via internal queues/workers/APIs.
- Modify approval tables, job state, or output resources.
- Modify CI pipelines or admission policies protecting privileged zones.

**Lacking a direct network route** is not enough if an actor can deploy a new workload bearing a higher identity or edit policies to open a path.

## 7. Job Envelope: Binding Work to Verified Permissions

To prevent workers from accepting arbitrary commands from a queue, create a **server-controlled job record**:

```json
{
  "jobId": "job_user_184",
  "jobType": "TENANT_REPORT_EXPORT",
  "requestedBy": "user_41",
  "tenantId": "tenant_A",
  "scope": {
    "reportIds": ["r_11", "r_12"],
    "fields": ["number", "date", "total"]
  },
  "approvalRef": null,
  "status": "PENDING",
  "expiresAt": "2026-12-03T12:00:00Z",
  "version": 1
}
```

The broker message only needs a reference:

```json
{
  "jobId": "job_user_184",
  "type": "TENANT_REPORT_EXPORT",
  "schemaVersion": 1
}
```

**Avoid** storing long-lived user access tokens, DB credentials, or unnecessary sensitive data in payloads. `requestedBy`, `tenantId`, and `scope` are verified and persisted server-side; never accept client-supplied authorization fields sent straight to a worker.

For privileged jobs, a similar schema can be used in an appropriately restricted store, adding **approval reference, resource scope, purpose, content version, and expiration**. Never merely add `isPrivileged: true` to a user job to alter its privilege semantics.

### Authorization at Two Points in Time

A job is authorized for creation at `t0` and executes at `t1`. Define:

- **Recheck at execution:** the worker checks current permissions at run time, suitable for many sensitive exports.
- **Scoped durable authorization:** uses a job grant with explicit scope and expiry; suitable for approved workflows with cancellation/revocation rules.
- **System-owned task:** scheduled system tasks use a dedicated identity and scope, rather than borrowing a fake user's permissions.

Whichever model is chosen must maintain the boundary between user jobs and privileged jobs. Never fail over to a privileged worker as a "fallback" when a user worker lacks permission.

## 8. Workers Must Re-Verify, Not Just Trust Queue Origin

A common mistake is assuming: "Only the producer has publish permission, so every message is valid." Broker ACLs are a helpful layer, but producers can have bugs or be compromised; an ops script might publish directly; or old messages may be replayed.

The pseudocode below illustrates a **defensive contract** for a user report-export worker:

```ts
async function handleUserExport(message, workerIdentity) {
  // Identity must come from trusted workload authentication.
  assertWorkloadIdentity(workerIdentity, "user-export-worker");

  const jobId = parseJobId(message?.jobId);
  if (!jobId || message?.type !== "TENANT_REPORT_EXPORT") {
    throw new InvalidJob();
  }

  // Read only from the user job store, never the privileged store.
  const lease = await userJobStore.claimAtomically(jobId, {
    expectedType: "TENANT_REPORT_EXPORT",
    expectedStatus: "PENDING",
    leaseOwner: workerIdentity.id
  });
  if (!lease) return;

  const job = await userJobStore.loadTrusted(jobId, lease);
  if (!job || isExpired(job.expiresAt)) {
    return userJobStore.reject(jobId, lease, "EXPIRED");
  }

  // Check exact principal/action/resource/scope per policy timing;
  // INDETERMINATE is never ALLOW.
  const decision = await policy.evaluate({
    principalId: job.requestedBy,
    action: "report.export",
    resourceScope: job.scope,
    tenantId: job.tenantId
  });
  if (decision !== "ALLOW") {
    return userJobStore.reject(jobId, lease, "NOT_AUTHORIZED");
  }

  const rows = await userReportRepository.readAllowedRows({
    tenantId: job.tenantId,
    reportIds: job.scope.reportIds,
    fields: job.scope.fields
  });

  const key = serverGeneratedUserExportKey(job);
  await userPrivateStorage.write(key, rows);
  await userJobStore.complete(jobId, lease, { objectKey: key });
}
```

**This is pseudocode only.** A real system must handle errors, lease expiration, transactions, retries, cancellation, idempotency, job size limits, audit trails, and side-effect states. Key points:

1. The worker can only read the **user job store** and uses the **user plane's repository/data identity**.
2. The job record is the source of truth; the message cannot inject admin permissions.
3. Policy evaluates the real principal and scope; workload permissions never substitute for the requester's permissions.
4. Queries still constrain tenant and allowed fields; there is no global "fallback" query.
5. Outputs land in private storage with properly scoped and time-bounded download permissions.
6. If policy or data cannot be verified, the job **must not execute under higher privileges**.

Separating runtimes does not eliminate object-level authorization; it makes the **worst-case impact of a bug easier to bound**.

## 9. Caches and Sessions: Sharing State Across Privilege Levels

Shared mechanisms are not limited to queues. Caches and session stores are especially dangerous when cache keys omit **attributes that alter authorization decisions**.

### 9.1. Cache Keys Missing Tenant or Permission Scope

Incorrect example:

```ts
// WRONG: shared cache keyed only by reportId.
const key = "report:" + reportId;
const result = await sharedCache.get(key);
if (result) return result;
const data = await loadReportForCurrentUser(actor, reportId);
await sharedCache.set(key, data);
return data;
```

If the same `reportId` exposes different fields or data by role or tenant, the cache can serve content generated for another principal.

Considerations:

- Keys must capture **every attribute affecting content/permissions**, never defaulting to ID alone.
- Sensitive object caches may need separate namespaces/stores per tenant or privilege level.
- TTLs and invalidation must align with role/grant revocation or object reclassification.
- Never cache responses containing privileged fields in a cache area readable by regular users.
- If data requires per-object authorization, the access decision at cache read time must still be valid.

### 9.2. Admin Sessions and Cookies

If the admin UI and user UI share one session cookie with an overly broad domain/path and weak elevation protections, privilege boundaries become hard to enforce. Design options include:

- Separate admin sessions or step-up authentication for sensitive actions.
- `Secure`, `HttpOnly`, and `SameSite` cookie attributes matching app flows; restrict `Domain` and `Path` as required.
- Rotating sessions on privilege elevation to reduce session fixation risk per the threat model.
- CSRF protection aligned with how browsers transmit credentials; server-side authorization on every operation.
- Dedicated auditing, TTLs, and revocation for privileged sessions.

Splitting cookies alone does not fix XSS, CSRF, or missing object authorization. However, **avoiding a single high-privilege session across all user activity** helps bound the exposure window.

### 9.3. Shared Temporary Files and Object Keys

A `/tmp/exports` directory written to by workers of different privilege levels using filenames like `report-123.csv` can cause overwrites or leaks. Prefer separate directories/volumes by privilege level where needed, safe server-generated names, strict ownership/permissions, and lifecycle cleanup.

Do not rely solely on hard-to-guess names. Verify that low-privilege processes **cannot read or write** privileged task files under OS/storage controls.

## 10. Queues, Batches, and Schedulers: Reducing Unintended Interactions

When user exports and admin exports share a queue, three independent risks arise:

1. **Permissions:** who publishes and who consumes; can low-privilege messages trigger a privileged worker?
2. **Availability:** can spikes in user jobs delay reconciliation, key revocation, or emergency tasks?
3. **Information:** can queue logs, DLQs, job metadata, or progress statuses leak privileged activity?

Queues can be split when privilege levels or SLOs differ; if infrastructure is not split, enforce isolation via namespaces/topics, ACLs, identities, quotas, and resource reservations.

### Retries, Replay, and DLQs

A once-valid message does not remain valid after:

- The requester's role or grant is revoked.
- Approval expires or scope changes.
- The object moves tenants or changes state.
- The job already completed and the message is redelivered.
- Producer/worker schema versions diverge.

Therefore, DLQ replay **must never become a shortcut for routing user messages into a privileged worker** just to clear a backlog. To change job classes, create a new job through an authorized workflow with a new record and audit trail.

### System-Owned Jobs

Backup or retention cleanup jobs hold system privileges that regular users lack. Users must never be allowed to schedule arbitrary cron jobs or messages executed by a privileged scheduler; restrict **who edits schedules, task types, data scope, and scheduler credentials**.

## 11. Databases: Sharing a Server Does Not Mean Sharing Privileges

Multiple schemas or tenants can share one database server for operational efficiency. The danger is whether applications use **one all-powerful DB role or easily spoofed connection context**.

### Three Options with Different Isolation Levels

| Model | Strengths | Risks and Conditions |
| --- | --- | --- |
| Same DB, shared role | Minimal initial setup | A bug in one workload can affect another workload's data |
| Same DB, task-scoped roles/views/RLS | Separates read/write rights on shared infra | Must manage context, owners, bypass roles, pooling, and correct queries |
| Separate DB/schema/account for critical zones | Clearer permission and operational boundaries | Higher migration, backup, replication, and admin overhead |

The choice depends on sensitivity, tenant count, throughput, audit needs, and operational capacity. A small system need not create a physical database per tenant; however, **operational simplicity cannot justify granting system-wide permissions by default**.

### Example Role for Reporting

```sql
-- PostgreSQL: illustrative authorization, adapt to actual schema.
CREATE ROLE report_reader LOGIN;
GRANT CONNECT ON DATABASE commerce TO report_reader;
GRANT USAGE ON SCHEMA reporting TO report_reader;
GRANT SELECT ON TABLE reporting.tenant_summary TO report_reader;

-- Do not grant UPDATE/DELETE on payment tables,
-- and do not grant read access to secret, IAM, or other schemas.
```

Note: a role with `SELECT` on `reporting.tenant_summary` can **read every row in the table** unless additional tenant restrictions exist. Query scoping, views, Row-Level Security, or partitioning must be properly designed and tested using the worker's real credentials.

### Row-Level Security Is Supplemental Defense, Not Magic

When using RLS keyed off a `tenant_id` session variable, verify who can set that value, whether session/transaction pooling leaks context across tenants, whether any DB role can bypass policies, and whether admin queries traverse the right path.

If a broad-privilege worker can set context to any tenant, RLS driven by worker-supplied context does not fully protect against worker compromise. When stronger isolation is needed, consider **independent identities/roles and data boundaries**, not just a session variable.

## 12. CI/CD and Control Plane: Sharing Authority Can Be Riskier Than Sharing CPU

A build pipeline accepting pull requests from untrusted code while running on a runner with production deploy or artifact signing credentials is a clear example of **two trust levels sharing an execution mechanism**.

If build code can run arbitrary commands on the runner, it may try to read environment tokens, credential files, sockets, or artifacts from previous jobs. Defining two separate workflow steps does not create a boundary if both run with high privileges and shared state.

### How to Separate

- Isolate **untrusted build runners/environments** from privileged signing/release/deploy environments.
- Never expose production secrets to pull-request test jobs; use short-lived, task-scoped tokens.
- Allow only artifacts that passed review/checks and provenance policies into release steps.
- Restrict deployment accounts to the target environment and application only.
- Strictly govern who can edit pipelines, workflows, approval policies, and token-issuance permissions.
- Audit workspace/cache cleanup between jobs; never leave privileged job data in caches readable by low-trust jobs.

This follows the rule: **sharing code can be useful; sharing privileged credentials and runtimes requires caution**.

### The Control Plane Is a Boundary-Crossing Point

Splitting user/admin workers into two Deployments achieves little if a single low-privilege service account can:

- Swap the image of the privileged Deployment.
- Attach a privileged service account to a Pod it creates.
- Read secrets from the privileged namespace.
- Modify IAM/NetworkPolicy or admission controls.
- Register a new producer on the privileged queue.
- Modify approval and audit records.

Privilege separation must cover **both the data plane and the control plane**, not only application containers.

## 13. When Should You Share a Mechanism?

Not every component needs duplication. Some shared mechanisms can be engineered as **trusted shared infrastructure** with strict authorization contracts:

- A standard JWT verification library can be shared across applications.
- A Policy Decision Point (PDP) can standardize authorization semantics, provided each Policy Enforcement Point still checks the exact action/resource.
- A broker cluster can host multiple topics/queues with independent ACLs, quotas, namespaces, and IAM.
- A physical database can serve multiple tenants if data/role constraints are rigorously verified and the risk is accepted.
- A monitoring system can ingest multi-environment events, provided reader access is authorized, secrets are scrubbed, and config edits are restricted.
- An open-source tool or serialization library can be reused as long as state and privileges are never mixed across callers.

### Criteria for Justified Sharing

A shared mechanism is acceptable when:

1. **Clear minimal contract:** each caller has an authenticated identity, action, and enforceable scope.
2. **No implicit cross-tier privileges:** low-privilege callers cannot invoke privileged branches via payload flags.
3. **Isolated state:** caches/sessions/queues/jobs/files never leak across tenants or privilege levels.
4. **Bounded incident scope:** one bug or leaked credential does not grant access across all zones.
5. **Independent governance:** low-privilege actors cannot alter protective configs or issue privileged credentials.
6. **Negative tests exist:** out-of-scope requests, messages, and permissions are verified blocked.
7. **Reasonable cost and complexity:** operable, observable, patchable, and recoverable without permanent bypasses.

Here **least common mechanism** meets **economy of mechanism**: reduce sharing of **dangerous privileges/state**, while avoiding an unmaintainable sprawl of isolated silos.

## 14. Trade-Offs of Separating Mechanisms

Splitting every workload, queue, DB, and storage bucket raises cost and integration complexity. Clarify both the reduced risk and the new consequences.

| Option | Benefits | New Costs/Risks | When to Consider |
| --- | --- | --- | --- |
| Single worker with very strict policy | Easy deployment, low ops overhead | A worker bug can impact multiple privilege levels if credentials are broad | Low risk; technical rights can still be tightly scoped per job |
| Separate workers per privilege level | Eliminates privileged branches and cuts blast radius | Extra deployments, monitoring, patching | User and admin data scopes differ substantially |
| Separate queues, shared broker | Clear ACLs/routing, less duplicated infra | Must audit quotas and broker control-plane rights | Multiple job classes with distinct privilege tiers |
| Separate brokers/clusters | Stronger infra and operational fault isolation | Higher cost and complexity | Workloads with very different isolation/availability demands |
| Separate DB roles/RLS | Reduces damage from leaked credentials | Requires context management and policy testing | Multiple privilege levels sharing one database |
| Separate DBs/accounts | Clearer data/secret boundaries | Harder migrations, replication, backups | Highly sensitive assets or strong independence requirements |
| Separate admin sessions | Limits reuse of high-privilege sessions in normal flows | More complex UX and identity ops | High-impact administrative operations |

**A "separated" component sharing the same superuser credential and policy-edit permissions adds no real isolation.** Splitting only pays off when permissions, data, networking, runtime, and control plane all enforce the boundary.

## 15. Techniques to Verify Dangerous Shared Paths

Do not rely on architecture diagrams alone. Testing must assume **a low-privilege principal can craft requests, messages, files, or control its own process**.

### 15.1. Tracing Paths to Privileged Assets

For each shared mechanism, map the graph:

```mermaid
flowchart LR
    L[Low-privilege principal] --> API[API / queue / cache]
    API --> W[Shared mechanism]
    W --> ID[Identity / credential]
    ID --> R[(Sensitive asset)]
    C[Control plane / CI] --> W
    L -. If editable .-> C
```

Ask:

- Who can **submit data** into the mechanism?
- Who can **modify its data or configuration**?
- Under what **identity** does the mechanism run?
- Who can **read the outputs**?
- Do runtime and control-plane permissions create **bypass edges**?

### 15.2. Threat Scenario: User Job Becoming Admin Job

Suppose legitimate users create `EXPORT_REPORT` jobs; the privileged worker handles `EXPORT_ALL_REPORTS`. Tests must prove:

1. User API cannot publish directly to the privileged topic.
2. User job store rejects altering `jobType`, tenant, or scope to privileged values.
3. User worker cannot read the privileged job store.
4. User worker holds no credentials to read global data.
5. Privileged worker will not process a user-submitted job merely because `isAdmin` is set in the message.
6. If the queue or job store fails, there is no "run as admin" fallback.
7. When a job is replayed from a DLQ, permission/approval and version checks still apply.
8. Privileged outputs cannot be accessed via user links or caches.

### 15.3. Testing Both Decisions and Side Effects

An API returning `403` after already enqueueing a job that the worker executes still violates the boundary. Tests must assert that **no data was exported, no file was created, no role changed, and no transaction ran** on unauthorized requests.

For asynchronous paths, trace the job ID/correlation ID from API through broker, worker, database, storage, and audit. In multi-worker test environments, use controlled stubs/test doubles to avoid real side effects.

## 16. Least Common Mechanism Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| Regular user sends job with `isAdmin: true` | Does not convert into a privileged job |
| User API attempts to publish to admin queue | Broker/IAM denies |
| User worker attempts to read all-tenant database | DB/role/query scope denies |
| User worker attempts to fetch admin worker's secret | Secret manager/IAM denies |
| Admin worker receives user job via wrong queue path | Refuses to process; validates class, origin, approval, and status |
| A user job fails repeatedly | Does not starve privileged work indefinitely; bounded by quotas/retries |
| User cache serves an admin-created object | Blocked; no privileged fields leaked |
| User session attempts to invoke admin action | Requires appropriate role/session and authentication |
| Tenant A sends tenant B's `reportId` | Never returns B's data despite shared cache/DB |
| User callback specifies arbitrary object key | Cannot overwrite another job's output or privileged directory |
| User pipeline attempts to read prod deploy secret | Unauthorized |
| Untrusted build runner attempts to swap signed/release artifact | Lacks access or modification rights to privileged pipeline |
| Support tool replays expired admin job | Cannot bypass approval/expiry; event audited |
| Policy service times out | Grants no permission; does not escalate to a stronger account |
| Worker re-executes the same job | No unintended side effects thanks to state/idempotency |
| Compromised workload tries to alter privileged NetworkPolicy/IAM | Control plane denies |
| Valid, approved privileged job | Runs within exact scope and writes output to restricted location |
| Legitimate user workflow after mechanism separation | Still succeeds under user privileges with no functional regression |

### Given–When–Then Criteria

```gherkin
Scenario: User job cannot enter the admin execution plane
  Given actor A only has permission to export tenant A reports
  And the privileged worker has its own identity and queue
  When A crafts a message with isAdmin = true
  Then the privileged worker does not execute that message
  And no system-wide data is exported

Scenario: Shared credentials cannot bypass tenant authorization
  Given the user export worker only has restricted data permissions
  When a job from A references a report belonging to tenant B
  Then the worker does not read or export tenant B data
  And the denial event is logged appropriately

Scenario: Cache never shares privileged content
  Given an administrator can view privileged fields of report R
  And a regular user can only view public fields of R
  When the regular user requests report R after an admin accessed it
  Then the response contains no privileged fields
  And data is not served from an out-of-scope cache entry

Scenario: Low-trust pipeline cannot obtain production rights
  Given an untrusted pull request triggers a test job
  When the test job attempts to read production deploy credentials
  Then the system denies access
  And the privileged release pipeline is not triggered unauthorized

Scenario: Policy failure never opens permissions
  Given the policy service cannot verify permissions for a user job
  When the worker receives the job
  Then the worker does not perform the export
  And the worker does not retry under an admin identity
```

**Negative tests must run from the real location and identity**: a timeout from an unconnected Pod does not prove an IAM policy works. To confirm a boundary, collect evidence from network enforcement, service authorization, broker ACLs, or DB logs, and confirm authorized flows still work.

## 17. Refactoring Process to Reduce Shared Mechanisms Across Privilege Levels

### Step 1 — Identify Privilege Levels and Assets

List user, support, admin, service, and worker principals; map tenants, objects, actions, secrets, databases, queues, and environments. Document **who may do what** and the impact if each identity is compromised.

### Step 2 — Inventory Every Shared Mechanism

Inspect runtimes, source code, deployment manifests, brokers, databases, caches, sessions, service accounts, CI/CD, and ops tools. Match owners and tasks using each mechanism. Never rely solely on recent traffic volume, since month-end jobs, backups, or emergency actions may be rare.

### Step 3 — Map Data and Permission Flows

Mark trust boundaries: client to API, API to queue, queue to worker, worker to DB/storage; also cover CI, admin, and policy-edit rights. Annotate each edge with **effective identity and permissions**, not just service names.

### Step 4 — Classify Sharing Paths

| Category | Suggested Handling |
| --- | --- |
| Pure shared code carrying no sensitive privileges/state | May stay shared; review and test |
| Shared policy engine with full PEPs and separate identities | May stay shared; verify scope enforcement |
| Shared worker with user/admin branches and broad credentials | Prioritize separating execution/identity or truly narrowing permissions |
| Shared queue with unclear ACLs and quotas | Split publish/consume rights, cap load; consider dedicated queues |
| Shared cache missing tenant/role in keys | Fix scope model; consider separate cache stores/namespaces |
| Shared DB user reading all tenants | Split roles, views/RLS, or appropriate data boundaries |
| Shared CI runner between untrusted code and prod deploys | Separate runtimes, secrets, and approval paths |
| Unaudited shared break-glass account | Design ephemeral access with actor attribution, scope, and post-review |

### Step 5 — Choose Minimal Yet Substantive Controls

Physical separation everywhere is not required. Pick verifiable boundaries: separate identities, broker ACLs, restricted DB roles, private storage, process isolation, namespaces/NetworkPolicies, control-plane RBAC, and per-object policies.

**Prioritize removing unnecessary privileged capabilities** before investing in complex isolation. If users should never access an admin feature, do not merely hide the admin button; keep the capability out of the user runtime altogether.

### Step 6 — Roll Out in Phases

A practical rollout sequence:

1. Write permission invariants and negative tests for current paths.
2. Issue separate identities/credentials and shrink service permissions.
3. Separate or standardize job schemas, queue ACLs, cache namespaces, and storage.
4. Route privileged jobs through a protected API/approval path; retire the `isAdmin` branch on the user path.
5. Migrate traffic, data, and in-flight jobs through a controlled cutover.
6. Remove shared secrets, legacy privileges, legacy feature flags, and bypass paths.
7. Monitor errors, re-test permissions post-change, and periodically review exceptions.

Do not revoke a shared credential immediately while legitimate unmigrated traffic depends on it; equally, never leave an over-privileged token active indefinitely. A transition plan needs an owner, deadline, and end-state verification.

### Step 7 — Prove with Testing

Run scenarios where users attempt privileged actions, tenant A targets B's resources, forged messages enter queues, workers access out-of-scope DB/secrets, caches leak data, and low-trust pipelines read prod secrets. Also verify legitimate user and admin flows still succeed, including retries and recovery.

## 18. Sample ADR: Separating Regular and Privileged Report Workers

```text
Decision Title:
  Reduce shared execution mechanisms between tenant exports and privileged exports.

Context:
  Users and admins share a queue/worker holding an all-tenant DB credential.
  Payloads carry an isAdmin branch, and storage/cache are shared.

Security Invariant:
  A request from the user plane must never execute with privileged rights
  or read data outside the authorized tenant/scope.

Options:
  A. Keep shared worker; tighten policies and queries.
  B. Separate workers/identities/queues and storage scope; share pure processing libraries.
  C. Separate brokers/DBs/cloud accounts if threat model requires stronger isolation.

Illustrative Decision:
  Choose B for now.
  - User/admin APIs and queues are separated by privilege class.
  - Independent identities, broker ACLs, DB roles, and storage permissions.
  - Privileged jobs require approval and time-bounded scope.
  - Workers verify trusted job records, ignoring isAdmin in messages.
  - CI/CD and ops tools cannot unilaterally grant privileges to the privileged zone.
  - Output download permissions are verified independently.

Trade-offs:
  More deployments and operational overhead; smaller blast radius, fewer special policy
  branches, and fewer confused-deputy vectors.

Acceptance Tests:
  Users cannot publish to admin topic, fetch admin secrets, read all-tenant data,
  or force admin workers to run jobs; cache/outputs do not leak across privilege
  levels; legitimate workflows remain intact.

Residual Risk:
  Policies/IAM can drift or be misconfigured; requires monitoring, testing, and periodic review.
```

This is a template for architectural discussion, not a claim that Option B is always best. Higher-risk environments may require separate cloud accounts, databases, or clusters; smaller systems can use shared infrastructure with **proven effective isolation**.

## 19. Common Misconceptions

**"Two differently named queues mean privileges are separated."** If the same producer can publish to both and workers share admin permissions, privileged sharing still exists.

**"Every service on the internal network is trusted."** Compromised workloads can send internal requests; identity and action/resource authorization remain mandatory.

**"Sharing an authorization library violates least common mechanism."** Sharing reviewed code can make policies more consistent; the hazard is sharing privileges or state that breaks isolation. Avoid duplicating logic into divergent, unmaintained copies.

**"Splitting into microservices always makes a system safer."** If services share the same secrets and one all-powerful cloud role, splitting processes does not remove indirect privilege paths. More services also widen the operational surface if poorly governed.

**"Isolating tenants with a `tenantId` column is enough."** Queries or caches can omit the scope; the DB role may still read all tenants. Enforcement and testing are needed on every data path.

**"The `isAdmin` flag comes from the API, so it's trustworthy."** A self-asserted data field does not prove authority. Workers must rely on trusted job/approval records and privilege-matched identities.

**"A shared admin account speeds up incident response."** Shared high-privilege credentials create blast radius and erode attribution. Design scoped, time-bound, audited, and revocable emergency access.

**"Sharing CI runners across all branches is cheap and safe for private repos."** Build code or dependencies can still be untrusted; separate production environments/credentials from low-trust jobs.

**"Every situation requires separate physical databases."** Physical isolation does not automatically fix IAM or business authorization; added complexity can introduce new flaws. Base decisions on threat models and enforcement evidence.

**"A 403 test response proves there is no bypass."** A job may have been enqueued, a file written, or the DB updated before the API errored. Verify zero unauthorized side effects across every layer.

## 20. Practice Scenarios

### Scenario A — Shared Export Worker

A worker serves users and admins. Users can pass `mode=global` in the body; the API intends to rewrite it to `mode=tenant` before enqueueing, but a legacy endpoint skips that step.

*Task:* identify the crossed boundary, the confused-deputy vector, how to reduce permissions, and how to test via the legacy endpoint.

*Hint:* do not merely add another `if` check; consider separating privileged execution and scoped approvals.

### Scenario B — Multi-Tenant Shared Cache

A cache holds report query results keyed by `report:123`. An admin viewed report 123 including sensitive fields; a regular user in the same tenant may only see basic fields.

*Task:* propose cache keying, data projection, TTL/invalidation, and tests so admin fields never leak.

*Hint:* role and field visibility are part of the output; caching raw objects vs. shared presenters may require different handling than caching responses.

### Scenario C — Queue Shared with Urgent Tasks

Marketing email jobs and urgent incident notification jobs share one queue. During large campaigns, incident notifications are significantly delayed.

*Task:* explain why this is a least common mechanism issue along the **availability** dimension, even with no data leakage.

*Hint:* consider quotas, priorities, capacity reservations, or separate queues/workers; prevent low-criticality workloads from starving essential tasks.

### Scenario D — Shared Database Role

Frontend API and reconciliation worker share `db_admin`. Frontend only needs to read the catalog; the worker updates transactions.

*Task:* design task-specific DB roles and state the risk if the same role can still read/write across all tenants.

### Scenario E — CI/CD Shared Runner

A pull-request test job can run on the same runner used to sign production artifacts. Runner caches and environment variables are not thoroughly cleaned.

*Task:* design boundaries between untrusted code and signing/deploy stages, covering identities, secrets, artifacts, and workflow edit permissions.

### Scenario F — Support "Force Run" Job

A support tool can replay any job and select the admin worker to work around permission errors on user jobs.

*Task:* identify the bypass and propose a workflow for replays, approvals, new job records, expiry, and auditing.

### Scenario G — Microservices with Overly Broad IAM

A company splits its system into ten microservices and two clusters, yet every workload can assume the same IAM role reading all object storage.

*Task:* distinguish deployment splitting from effective privilege compartmentalization, identifying indirect privilege edges that undermine isolation.

## 21. Pre-Deployment Review Checklist

1. Have **privilege levels, tenants, environments, and assets** needing isolation been identified?
2. Which mechanisms are shared by regular users, admins, support, services, and pipelines?
3. Within each mechanism, **who can submit inputs, edit configuration, read state, or retrieve outputs**?
4. Does any high-privilege component accept parameters/flags from a low-privilege side to pick a privileged branch?
5. Do workloads have distinct, task-scoped identities, credentials, IAM, DB roles, and secrets?
6. Could one leaked credential open paths into other tenants, environments, or higher-privilege systems?
7. Do queues/topics enforce publish/consume ACLs and protect replays/DLQs accordingly?
8. Do APIs and workers share a consistent contract verifying requester, action, resource, scope, approval, and state?
9. Do cache keys, session stores, object keys, and temporary files prevent cross-tenant or cross-privilege leakage?
10. Can CI accounts, admin tools, or low-privilege workloads alter deployments, policies, or secrets of privileged zones?
11. Do runtime and networking sufficiently isolate low-trust workloads from sensitive assets?
12. On policy errors, does the system **refuse to fall back to a stronger identity** or fail open?
13. Does resource sharing create contention channels or leak activity from other zones?
14. If sharing infrastructure was chosen, what proves identity/data/quota isolation?
15. Has splitting mechanisms excessively multiplied management points, configurations, or bypass paths?
16. Are there tests trying to send user jobs to privileged workers, access out-of-scope DBs/secrets, and edit policies?
17. Do tests verify unauthorized side effects **never appear in DBs, queues, storage, and external systems**?
18. Are legitimate flows and recovery paths tested, including retries, cancellations, and DLQs?
19. Do temporary exceptions have an owner, expiry, revocation plan, and audit?
20. Does the ADR record **reduced blast radius, effective boundaries, operational cost, and residual risk**?

## Key Takeaways

- **Least common mechanism** does not require splitting every library or deployment; it requires **reducing shared mechanisms that link principals or privilege levels meant to stay independent**.
- Shared mechanisms are most dangerous when **low-trust inputs steer high privileges**, state/caches mix, credentials are overly broad, or shared resources cause cross-impact.
- Separating **identities, execution permissions, queues, data, and control planes** matters more than renaming services or adding deployments.
- You can **share standard code/policies** but must be cautious when sharing **privileged runtimes, secrets, user state, and data permissions**.
- Combine **least privilege, complete mediation, non-bypassability, compartmentalization, and secure defaults** to prevent low-privilege users/jobs from borrowing privileged authority.
- Prove boundaries by testing **privilege-bypass paths and side effects**, not merely checking diagrams.

When reviewing an architecture, ask: **"If a low-privilege principal fully controls the inputs and state it is allowed to manipulate, can it make a shared mechanism act with a stronger principal's authority, or read that principal's outputs?"** If yes, narrow permissions or separate boundaries right where the sharing creates risk.
