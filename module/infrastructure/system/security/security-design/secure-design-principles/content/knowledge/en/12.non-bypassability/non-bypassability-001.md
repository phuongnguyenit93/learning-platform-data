# What is Non-bypassability? Designing Security Controls That Cannot Be Bypassed

A system may deploy strong authentication, an authorization engine, and a firewall, yet still leak data if there exists **an access path that does not pass through mandatory controls**. For example, an invoice-reading API checks user permissions, while a legacy export endpoint only requires knowing `invoiceId`; or a gateway blocks unauthorized requests, while a worker processing messages directly from a queue does not check data scope. These are **bypass** situations: an actor achieves a sensitive outcome through a path that is not adequately controlled.

**Non-bypassability** is a design property requiring that **every path capable of performing a controlled operation must comply with the corresponding security policy**. There must be no direct call path, internal path, legacy feature, background task, or "fallback" option that can produce the same side effect while skipping mandatory checks.

In the **Secure Design Principles** module, non-bypassability complements **least privilege, secure defaults, fail secure, defense in depth**, and **attack surface reduction**. When defining **trust boundaries** and evaluating architectural decisions before deployment, the core question is not only *"is there a protective mechanism?"* but also **"is there any way to achieve the same result without passing through that mechanism?"**

**After this lesson, learners will be able to**: define non-bypassability and complete mediation; distinguish authentication, authorization, and policy enforcement; map entry paths to resources; find bypass paths across APIs, workers, data, cloud, and operations; design boundary-based controls; and verify with tests that both valid paths and bypass paths are handled properly.

## 1. Non-bypassability and Complete Mediation

Non-bypassability is often explained alongside the principle of **Complete Mediation**: **every controlled access must have its authorization checked appropriately**, rather than checking only on the first access and implicitly trusting all subsequent ones.

To understand this properly, three concepts must be separated:

- **Subject:** the user, service, workload, process, or system attempting an operation.
- **Object:** the invoice, file, database, secret key, account, API, or resource to be protected.
- **Operation:** reading, updating, deleting, approving, exporting data, changing configuration, or granting permissions.

An access decision must evaluate the **subject – operation – object – context** relationship. For example, user A is permitted to read invoice 42 of tenant A, but that does not permit exporting all invoices, modifying limits, or reading tenant B's invoices.

**Non-bypassability** focuses on architecture: *every way to reach an object or side effect must comply with policy*. **Complete Mediation** focuses on the access lifecycle: *checking at meaningful uses, including changes in resources, permissions, or context*. These two ideas are closely related, but do not mean a policy server must be called over the network on every byte-read operation.

### Clear Examples

| Scenario | Achieves non-bypassability? | Why? |
| --- | --- | --- |
| Users can only read records through an API that always checks object-level permissions | Possibly, if no other path skips it | Still need to examine exports, file links, DB, and background jobs |
| Frontend hides the delete button, but `DELETE /items/{id}` does not check permissions | **No** | The API can be called directly |
| API authenticates at the gateway, but the backend trusts the `X-User-Role` header sent by the client | **No** | There is a path bypassing the trusted authority source |
| Worker has DB write permissions and accepts jobs from an unverified source | **No** | Can produce side effects without going through a valid API flow |
| Policy is enforced at a PEP that clients cannot bypass, DB uses restricted permissions, and jobs are verified | Better foundation | Still must verify every route, configuration, and effective permission |

**Important note:** a claim of "non-bypassable" is **a property that must be proven within a defined threat model**, not a mathematical guarantee that all attacks are impossible. The objects, actions, actors, their permissions, and the access paths under consideration must be clearly stated.

## 2. Relationship with the Reference Monitor

The **reference monitor** concept describes an intermediary mechanism that controls how subjects access protected objects. An ideal reference monitor has these traditional properties:

1. **Complete mediation:** every access within the protected scope is checked through the mechanism.
2. **Tamper resistance:** the mechanism cannot easily be modified, disabled, or have its policy altered by unauthorized subjects.
3. **Verifiability:** the mechanism is sufficiently small, clear, and structured to be analyzed and verified for correctness.

In modern architectures, a reference monitor can be **a clearly designed set of control components**, not necessarily a single function or single server. For example: middleware/API acting as the **Policy Enforcement Point (PEP)**, the **Policy Decision Point (PDP)** making decisions, along with data-restriction policies at the database and infrastructure permissions.

### What Do PEP and PDP Do?

| Component | Role | What to verify |
| --- | --- | --- |
| **PEP** | Blocks or allows an operation based on a valid decision | Every sensitive path passes through a PEP or verified equivalent control |
| **PDP** | Evaluates policy over subject, action, object, and context | Results have clear semantics: `Permit`, `Deny`, `Indeterminate` |
| **Identity provider** | Authenticates identity and provides trusted attributes | PEP does not take self-declared role/tenant from the client |
| **Policy administration** | Updates rules and permissions | Regular users cannot modify policy themselves to lift blocks |
| **Data/execution layer** | Performs operations on data or external systems | Effective permissions are scoped strictly to the task; no unverified full-privilege execution path exists |

**A PEP can reside at multiple points**: API, service, DB, storage, proxy, or task executor. The design responsibility is to define **which point actually enforces which property** and ensure alternative paths do not skip mandatory checkpoints.

### Do Not Confuse "a Single Checkpoint" with "Non-bypassable"

A single API gateway can help unify authentication, but if internal services can be called directly over the network, workers process messages, or DB accounts are used outside the API, the gateway **is not on all execution paths**. Non-bypassability is not proven merely by drawing a "Security Gateway" box on a diagram.

Conversely, placing 10 duplicate middleware layers that all trust a client-sent `role` does not create independent defense either. **Every effective path**, **trusted information sources**, and **execution permissions** matter more than the number of displayed layers.

## 3. Distinguishing a Bypass from Legitimately Authorized Access

Not every alternative path is a bypass. An admin may have an approved special operational route; a worker may have its own service identity; a signed URL may grant read access to the exact object for a limited duration. These paths can be **legitimately designed flows**, provided the corresponding policies and controls are enforced.

| Situation | Bypass or valid exception? | Decision point |
| --- | --- | --- |
| Client calls API directly instead of clicking a button in the web UI | Not automatically a bypass | Does the API enforce the same mandatory authorization? |
| Support staff uses an admin endpoint under an approved ticket | Possibly valid | Are authentication, scope limits, expiration, audit, and authority enforced? |
| A script directly modifies the `approved` flag in the DB because of an "emergency" | Usually a bypass if outside policy | Are designed and monitored exception controls in place? |
| Service account exports invoices for an authorized job | Possibly valid | Does the worker verify the job and use narrow permissions? |
| File download URL has a signed token, narrow scope, and expiration | Possibly a designed capability | Who is allowed to issue it, what permissions does it grant, when does it expire/get revoked? |
| Hiding an internal route with no permission checks because "nobody knows it" | Likely a bypass | Knowledge of a route is not proof of authorization |

An **exception** must be a transparent part of the policy: with an owner, activation conditions, permission limits, audit trail, and testability. A **bypass path** is a path that achieves a sensitive effect **without satisfying the conditions that are supposed to be mandatory**.

## 4. How to Express Non-bypassability Invariants

Before implementation, write requirements as **verifiable invariants**:

> **NB-01:** Every way to read an invoice requires a valid identity and `invoice.read` permission on that exact invoice, or an explicitly approved capability mechanism for file downloads.

> **NB-02:** Every way to create a data export job requires `invoice.export` on a verified resource and tenant; knowing `jobId` does not by itself grant download permission.

> **NB-03:** Every way to transition a transaction from `SUBMITTED` to `APPROVED` must satisfy approval rules, including via API, worker, batch, or admin tools.

> **NB-04:** Whenever identity, resource scope, state, or permission decision cannot be verified, no protected side effect occurs.

> **NB-05:** Identities with direct permissions to DB, object storage, or cloud must not be used to circumvent business policy outside controlled maintenance procedures.

Each invariant must be tied to **a list of enforcement points and data paths capable of producing the same result**. Only then can vulnerabilities introduced by a new API, a cron job, or an accidentally opened IAM permission be verified.

### Core Question Diagram

```mermaid
flowchart TD
    ACTOR["Actor attempts to affect resource"] --> PATH{"Which path is taken?"}
    PATH --> API["API / RPC"]
    PATH --> BATCH["Queue / cron / worker"]
    PATH --> DATA["DB / storage / direct access"]
    PATH --> ADMIN["Admin / maintenance"]
    API --> CHECK["Mandatory control or equivalent"]
    BATCH --> CHECK
    DATA --> CHECK
    ADMIN --> CHECK
    CHECK --> DECIDE{"Satisfies policy?"}
    DECIDE -->|"Yes"| ALLOW["Operate strictly within scope"]
    DECIDE -->|"No / unverified"| DENY["Deny or hold"]
```

This diagram is an **architectural target**, not an assumption that the DB path can directly call the same PDP as the API. On each path, **DB/IAM permissions, row policies, transaction states, change workflows, and account separation** can be used to enforce appropriate conditions. Reviewers must point out **how the conditions are enforced on that path**.

## 5. Map of Common Bypass Paths

To find bypass paths, do not read only the controller currently in use. Enumerate **every place capable of performing the same action or accessing the same asset**.

| Execution path | Bypass example | Design approach |
| --- | --- | --- |
| **Frontend and API** | "Delete" button is hidden, but HTTP `DELETE` still works | Check permissions in the backend per object/action; never trust UI state |
| **API versions and legacy routes** | `/v2/items` is protected, but `/v1/export` still reads all data | Inventory all versions and routes; test the same invariants; retire unsupported paths |
| **GraphQL/RPC/SDK** | REST checks per resource, while a resolver or RPC only checks login | Enforce policy at each action and data access point |
| **Gateway and internal network** | Service is called directly bypassing the gateway and trusts forged headers | Authenticate service-to-service calls, bind identity/claim source, restrict ingress |
| **Queue/worker** | Worker receives a message with `approved=true` and processes it without verification | Verify job origin, scope, state, and permissions at execution time |
| **Cron/batch/import** | Batch job skips tenant checks because "it runs as system" | Dedicated account, restricted data permissions, task policy, and audit |
| **DB** | Runtime has `UPDATE` permission directly on approval flags, bypassing business workflow | Restrict roles/permissions and write paths; enforce state checks, separate migrations |
| **Object storage/CDN** | Public bucket or guessable file path bypassing the download API | Private storage, scoped read permissions, or signed/bounded capabilities |
| **Admin and support** | Internal tool has a "force success" button with no ticket check | Task-scoped controls, appropriate staffing/approval, monitoring, and review |
| **Feature flag/fallback** | `skipAuth=true` or policy timeout -> allow | Remove bypass flags, restrict config, deny by default, and test failures |
| **Identity/role** | Client sends `X-Admin: true` or `tenantId` itself | Derive claims from verified sources; never infer permissions from untrusted fields |
| **Cache, session, and links** | Permissions are revoked, yet old `Permit` remains usable indefinitely | Appropriate TTL/scope and revocation policy; re-check when necessary |
| **Deployment and secrets** | Someone with pipeline edit access can push auth-skipping code to production | Separation of duties, change review, protected pipeline/artifacts and credentials |

**Multiple paths leading to the same resource** is the root cause. When a developer adds a new endpoint, permission checks on an old endpoint **do not automatically protect** the new path. When an API is protected, a service account with global DB permissions **can become an indirect bypass path**.

## 6. Running Example: Reading and Exporting Invoices in a Multi-Tenant SaaS

### 6.1. Context and Initial Architecture

A SaaS platform manages invoices for tenants A and B:

1. `GET /invoices/{id}` goes through authentication middleware and checks `invoice.read`.
2. `POST /exports` accepts `invoiceId` and `tenantId` from JSON and returns `jobId`.
3. Worker reads the invoice ID from the queue and connects to the DB using an account with read access across all tenants.
4. Worker generates a PDF and writes it to a shared bucket; the system returns URL `/files/{jobId}.pdf`.
5. Legacy route `GET /files/{name}` does not check ownership because "files are only opened via the UI".

The direct read path `GET /invoices/{id}` checks permissions, but **the export and download paths** can turn an ID into invoice data without passing the same conditions. This is a non-bypassability vulnerability.

```mermaid
flowchart LR
    A["Tenant A user"] --> GOOD["GET /invoices/id<br/>with authorization"]
    GOOD --> DB[("Tenant A/B data")]
    A --> BAD["POST /exports<br/>trusts tenantId from request"]
    BAD --> QUEUE["Queue"]
    QUEUE --> WORKER["Worker with broad DB permissions"]
    WORKER --> DB
    WORKER --> STORE[("Bucket storing PDFs")]
    A --> LEGACY["GET /files/name<br/>legacy route"]
    STORE --> LEGACY
```

**Key point:** even if someone cannot read tenant B's invoice via `GET /invoices/B-42`, they can try creating a job for B-42 or downloading a file belonging to B via the legacy path. Denial at the main endpoint does not prove data is protected across the whole system.

### 6.2. Fixing the Architecture for Non-bypassability

Redesign by responsibilities:

1. **Export creation API** derives subject/tenant from the verified session; checks `invoice.export` on the exact invoice rather than relying on client-supplied `tenantId`.
2. **Job** contains explicit scope: request ID, subject/tenant, invoice, action, version or snapshot, expiration, and status.
3. **Worker** verifies the job source from a trusted task store, checks status/scope and policy at the appropriate time, and does not treat a queue message as a `Permit`.
4. **DB** restricts read/write capabilities by task and tenant using architecture-compatible policies/permissions; runtime never connects as superuser.
5. **Storage** is private by default; objects/files are scoped and do not become public merely because a filename is predictable.
6. **Download API** verifies current download permissions, or uses a properly designed capability with explicit scope and expiration (if that is an accepted access model).
7. **Legacy paths and support tools** must uphold the same invariants or be disabled; there is no branch that automatically adds `skipAuthorization` when a service fails.

```mermaid
flowchart TD
    CLIENT["Untrusted client"] --> API["Authenticated API<br/>object/action PEP"]
    API --> IDP["Trusted identity source"]
    API --> PDP["PDP checks permissions"]
    API -->|"Only after valid Permit"| JOB["Scoped job"]
    JOB --> W["Worker verifies job<br/>and execution conditions"]
    W --> DATA[("DB: permissions and tenant scope")]
    W --> S[("Private file storage")]
    CLIENT --> D["Download API / permission check"]
    D --> S
    API --> AUDIT["Audit"]
    W --> AUDIT
    D --> AUDIT
```

**Do not assume a design is secure just because it has multiple layers.** If both the API and DB take the tenant from a client-declared field, they share the same flawed trust source. If the worker is allowed to impersonate an admin role or modify checking policies, API-level protection may become meaningless. Reviews must verify **effective permissions**, identity sources, infrastructure configuration, and direct access paths.

### 6.3. Action and Control Point Matrix

| Action to protect | Primary enforcement point | Additional controls | Bypass paths to test |
| --- | --- | --- | --- |
| Read invoice | Object-level API authorization | Tenant-scoped queries / data limits | API v1, RPC, direct DB access |
| Initiate export | API checks `invoice.export` | Quota, job state, audit event | Client swaps tenant, legacy export |
| Execute export | Worker checks job and scope | Narrow runtime IAM/DB permissions | Forged message, stale job, queue tampering |
| Read generated PDF | Download API or valid capability | Private storage, scoped URL | Direct object URL, legacy files route |
| Modify export permissions | Policy administration workflow | Separation of duties, audit, and grant conditions | Config flag, admin tool, CI/CD |

Such a table helps reviewers **trace the same requirement across every deployment form**, instead of only asking which controller has middleware.

## 7. Non-bypassability in Code: Do Not Trust Frontend Conditions

Common flawed example:

```ts
// Unsafe: frontend hid the button, but backend still executes.
async function deleteInvoiceUnsafe(request: Request, id: string) {
  const invoice = await db.invoices.findById(id);
  if (!invoice) return response(404, { code: "NOT_FOUND" });
  await db.invoices.delete(id);
  return response(204);
}
```

Users can bypass the UI and call the API using an HTTP client. Controls must be enforced in the backend on **the exact object and action**, not merely checking whether the caller is logged in:

```ts
type Decision = "PERMIT" | "DENY" | "INDETERMINATE";

// Pseudocode: identity/policy/repository interfaces must be properly implemented.
async function deleteInvoice(request: Request, id: string) {
  const principal = await identity.requireVerifiedPrincipal(request);
  if (!principal) return response(401, { code: "AUTH_REQUIRED" });

  // tenantId comes from the verified principal, not from request.body.
  const invoice = await invoices.findWithinTenant(id, principal.tenantId);
  if (!invoice) return response(404, { code: "NOT_FOUND" });

  let decision: Decision;
  try {
    decision = await policy.evaluate({
      subject: principal,
      action: "invoice.delete",
      resourceId: invoice.id,
      tenantId: invoice.tenantId,
      status: invoice.status
    });
  } catch {
    return response(503, { code: "AUTHZ_UNAVAILABLE" });
  }

  if (decision === "INDETERMINATE") {
    return response(503, { code: "AUTHZ_UNAVAILABLE" });
  }
  if (decision !== "PERMIT") {
    return response(403, { code: "FORBIDDEN" });
  }

  // Repository must verify state/version conditions at the write point.
  const changed = await invoices.deleteIfAllowedState({
    id: invoice.id,
    tenantId: principal.tenantId,
    expectedVersion: invoice.version,
    expectedStatus: invoice.status
  });
  if (!changed) return response(409, { code: "CONFLICT" });
  return response(204);
}
```

**What the pseudocode makes reviewable:** only a valid `PERMIT` leads to deletion, tenant comes from a trusted session, any other decision or timeout does not turn into allowance, and state is checked at the write point.

**What remains unproven:** whether policy is enforced on **all deletion paths**; whether `findWithinTenant` truly protects; whether users can directly access the DB/storage or batch tasks; whether the runtime role can modify policy itself; and whether race conditions between permission evaluation and commit are handled properly. Those questions require integration testing, configuration inspection, and architecture review.

## 8. Asynchronous Tasks: Blocking Bypass When Permissions Are Used After Request Time

An API checking permissions when creating a job does not mean the worker is authorized to do anything afterward. **Permissions can change**, data can move to another tenant, users can be disabled, and jobs can be forged or modified after being queued.

### Separate "Request Permission" from "Execution Permission"

Suppose A is allowed to create a report at 09:00; the job runs at 10:00 after A loses permission or the report changes state. Depending on business requirements, the system can:

- **Re-evaluate permissions when the worker executes** and deny if permissions are no longer valid.
- **Use a delegated authorization grant with explicit scope/expiration** validly issued at job creation time, provided policy accepts that grant's validity.
- **Require re-approval** if data, content, classification, or ownership changes.

There is no single option for every scenario. Non-bypassability requires that the chosen model be **consistently defined and enforced**, never leaving permissions "valid forever" simply because a job once passed through the API.

```ts
// Pseudocode: jobId is an identifier, not proof of authorization.
async function processExport(jobId: string) {
  const job = await jobRepository.getTrustedJob(jobId);
  if (!job || job.status !== "PENDING") {
    return { kind: "REJECTED" };
  }

  // Scope must originate from a trusted decision and job state.
  const invoice = await invoices.findWithinTenant(
    job.invoiceId, job.tenantId
  );
  if (!invoice || invoice.version !== job.expectedInvoiceVersion) {
    return await jobs.hold(job.id, "RESOURCE_CHANGED");
  }

  let decision: "PERMIT" | "DENY" | "INDETERMINATE";
  try {
    decision = await executionPolicy.canExport({
      subjectId: job.requestedBy,
      action: "invoice.export",
      tenantId: job.tenantId,
      invoiceId: invoice.id,
      jobId: job.id
    });
  } catch {
    return await jobs.hold(job.id, "POLICY_UNAVAILABLE");
  }
  if (decision !== "PERMIT") {
    return await jobs.hold(job.id, "NOT_AUTHORIZED");
  }

  // Data is read with narrow permissions; output is not yet published.
  const output = await renderer.createPrivateInvoiceExport(invoice);
  return await jobs.markReadyIfUnchanged(job.id, output.objectId);
}
```

**Pseudocode limitations:** if the job can change after being read, atomic state updates, job claiming, idempotency, and version checks at commit time are required. Files created before a failed status update must remain in private storage and be cleaned up or reconciled. The worker's actual DB/storage permissions must still be narrowed; check logic inside worker code does not replace infrastructure limits.

### Queues and Messages Are Not Inherently Trusted

A message such as `{"invoiceId":"B-42","tenantId":"B","approved":true}` is just **data**. If an actor can publish messages to the queue directly or insert payloads into the job store, they can bypass the job creation endpoint. The worker must obtain job identity/origin from a trusted mechanism and verify validity and scope against backend state, rather than treating a payload flag as a PDP decision.

Permissions to **publish to the queue**, **modify job records**, **change worker configuration**, and **call target APIs** are also part of the threat model.

## 9. DB, Object Storage, and Infrastructure Permissions: Bypass Paths Beneath the API

### 9.1. DB Permissions Must Match the Task

An API may check `invoice.delete`, while the runtime connects to the DB as a superuser or an account with write access to every table. If an attacker compromises the process or finds a separate DB access path, application rules can be bypassed.

Risk mitigation measures include:

- Runtime DB account has permissions only on necessary tables/operations; separate migration and admin accounts.
- Isolate data by tenant at the data layer where appropriate, e.g., **Row-Level Security (RLS)**, separate schemas/databases, or equivalent mechanisms.
- Do not grant runtime permissions to modify policy definitions, disable constraints, or alter administrative roles.
- Restrict DB connections to required sources, protect secrets, and log sensitive administrative actions.
- For critical state transitions, verify conditions at transaction/write time, not only before the request.

Example illustrating row isolation by a tenant attribute in PostgreSQL:

```sql
-- Illustrates the RLS idea; NOT a complete production configuration.
ALTER TABLE invoices ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_read ON invoices
  FOR SELECT
  USING (
    tenant_id = current_setting('app.current_tenant', true)
  );
```

**Important warning:** this example is only useful if `app.current_tenant` is set from **a trusted identity source within a managed connection/transaction context**. If a client or DB account can arbitrarily set the tenant value itself, this policy does not provide sufficient protection. In PostgreSQL, table owners and roles with the `BYPASSRLS` attribute can bypass RLS; effective permissions and applicable conditions must be reviewed by version and configuration. RLS also does not replace per-action business authorization, such as approval or deletion permissions.

**Non-bypassability at the DB does not mean automatically putting every business rule into SQL.** Identify data-layer invariants that can be enforced independently (such as tenant isolation and preventing runtime from modifying policies) and invariants that must be checked at the workflow/service layer (such as contextual approval limits).

### 9.2. Object Storage and File Download Paths

If PDFs are stored in a public bucket, the download API can perform perfect permission checks to no avail: users can open **the direct URL**. When documents must remain private, unauthorized direct access must be prevented at the storage layer or permitted only via properly issued **capabilities**.

A **signed URL** scoped to a specific object, expiration, and access method can serve as a **bearer-style authorization mechanism**, and is not automatically a bypass. Review:

1. Who is allowed to issue URLs and for which objects?
2. Is the URL scoped strictly to `read` rather than delete/write permissions?
3. Does the expiration match sensitivity and revocation policies?
4. Can the token/URL leak via logs, history, email, referrer headers, or analytics systems?
5. What risk posture applies if a user loses permissions while the URL is still valid?

**Do not equate an unguessable link with enforced authorization.** A long filename without a signature, expiration, or access control may merely be path obfuscation.

### 9.3. Network Permissions Do Not Replace Business Controls

Network restrictions (private subnets, firewalls, mTLS, service mesh) help ensure only appropriate parties can reach a service. However, a client allowed to call an internal API **can still attempt unauthorized operations**. Checks must verify **which service is calling, what action, and which resource** at the appropriate point.

In multi-service systems, avoid ambiguity between **the service's permissions** and **the permissions an end user delegates to the service**. A service authenticated via mTLS does not mean every user behind that service is allowed to view data across the same tenant or account.

## 10. Complete Mediation, Caching, and Permission Check Timing

A naive design might authenticate only at login and reuse those permissions forever; conversely, calling a PDP for every byte accessed may be impractical. **Select the unit of access and decision refresh conditions based on the threat model and sensitivity level**.

### Which Accesses Need Checking?

- **Per request/action:** API operations with side effects or resource reads require an appropriate authorization decision.
- **Per object:** permission to read one invoice does not automatically grant access to another; permission to view a list does not automatically grant permission to download every record in it.
- **Over time:** a decision can expire, a user's role can change, a token can be revoked, or a resource can change ownership.
- **Per execution path:** batch, API, job, cron, and admin tools must all enforce equivalent controls for the same asset.
- **On content changes:** approving version 2 does not automatically authorize executing version 3 where recipient or amount changed.

### Is Authorization Caching a Bypass?

**Not necessarily.** Caching `Permit` results can be a valid control mechanism if the cache is protected, decisions bind sufficient **subject/action/object/context**, and there are appropriate expiration, revocation status, and policy-change handling.

Risk arises when the system **uses the wrong scope** (caching tenant A's permission for B), **uses it too long** (revoked permissions remain alive indefinitely), **drops conditions** (caching only `isAdmin`, omitting action/resource), or **fails open** (using stale results outside policy on PDP errors).

| Cache decision | Risky approach | More verifiable approach |
| --- | --- | --- |
| Cache key | `userId` | Subject, action, resource, tenant, and permission-affecting context |
| Expiration | Never expires | TTL and revocation conditions matching security requirements |
| Policy updates | Cache does not track version | Version/invalidation or appropriate lifetime limits |
| Dependency failure | Any error reuses old `Permit` | Reuse only when explicitly allowed by policy; otherwise stop/hold |
| Object changes | Resource not re-checked | Bind permissions to version/state or re-evaluate where needed |

**Time-of-check to time-of-use (TOCTOU)** is the gap between check time and use time. For example, an API checks that an invoice is unpaid, but before the worker executes, the invoice is canceled. To prevent bypass via stale state, use transactions, version checks, idempotency, or execution-time decisions over the protected attributes.

## 11. Fail Secure: Do Not Create a Bypass Path on Errors

A fallback path saying "if the permission check errors, just let it run" is usually a **bypass path coded as a feature**. When a dependency fails, preserving user experience does not outweigh invalidating security invariants.

| Failure | Unsafe response | System-protective response |
| --- | --- | --- |
| Identity service timeout | Trust client-supplied `userId` or `role` | Do not issue new sessions/permissions when identity cannot be verified |
| PDP returns `Indeterminate` | Treat as `Permit` | Stop/hold sensitive actions; record distinct failure state |
| New middleware missing on a route | Rely solely on UI or gateway | Protect at the business/execution point; test route coverage |
| Worker reads job missing scope | Assign default `admin` role or default tenant | Reject jobs missing mandatory security metadata |
| DB tenant restriction fails | Drop tenant filter to return results | Do not read/write data beyond verified scope |
| Short-lived credential expires | Use hardcoded long-lived admin key | Refresh credential from trusted source or pause |
| Processing deadline exceeded | Skip approval step | Route to pending queue / approved emergency path with clear controls |
| Mandatory audit unavailable | Log fake "audited" or disable all controls | Follow designed audit persistence and fail-secure requirements |

**Fail secure does not mean the entire system always crashes.** A service reading public information can continue operating when the authorization service fails, while functions returning sensitive data must stop. Clearly distinguish operations **not requiring sensitive authorization** from operations that truly depend on permission decisions.

### Is an Emergency Path a Bypass?

A pre-designed **break-glass** procedure for recovery situations may allow high-privilege operations, but must not be an arbitrary "skip security" button. It requires separate identities, activation triggers, time limits, scope limits, logging, notifications, and post-incident review. If the organization requires separation of duties or pre-approval, specify which alternative controls are permitted and which risks are accepted.

An emergency path **must still be governed by a corresponding security policy**. When it is impossible to explain who may activate it, what actions are allowed, and who reviews it afterward, it is an uncontrolled bypass path.

## 12. How to Find Bypass Paths During Threat Modeling and Architecture Review

To test non-bypassability, think in terms of **final effects**, not a single URL. If the goal is "obtain invoice B's contents", then every path leading to those contents is in scope: read APIs, search, exports, emails, logs, CDNs, DB, backups, support tools, and preview images.

### Step 1: Pick the Sensitive Asset and Outcome

For example: **no one outside authorized parties may read or delete invoice B**. Identify original data, copies, exports, derived information, write actions, and side effects.

### Step 2: Enumerate Actors and Effective Permissions

Not just end users: examine service accounts, admins, operators, CI/CD, workers, cron jobs, webhook partners, DB accounts, and identities capable of impersonating or granting permissions to those subjects.

### Step 3: Map Every Path to the Asset

Enumerate routes, RPCs, resolvers, messages, batches, storage paths, diagnostic tools, legacy APIs, and administrative paths. Use data flow diagrams with **trust boundaries**; if who controls a path is unclear, mark it as an open review question.

### Step 4: Identify Mandatory Controls on Each Path

Specify components: authentication, object-level authorization, data limits, infrastructure permissions, workflow/state checks, quotas, audit, and release conditions. Mark **which layer actually decides/blocks** rather than merely which layer logs.

### Step 5: Assume One Layer Is Bypassed

Ask:

- If middleware fails to run on a route, do the backend/DB still restrict the object?
- If a forged job is sent to the queue, what can the worker do?
- If the runtime is compromised, where do DB/secret/network permissions still allow access?
- If policy times out or cache returns stale data, is there a default `Permit` path?
- If storage is accessed directly, does the download API still protect the resource?
- If an admin tool modifies data, does it bypass approval workflows or audit trails?

### Step 6: State Requirements and Evidence

Every finding must link to **the invariant, bypass path, fix location, and a passing block test**. For points that cannot be completely eliminated, document residual risk and justified compensating controls. Reviews should not conclude with "added middleware" without testing the exact discovered bypass path.

## 13. Non-bypassability Test Matrix

Valid paths must be allowed **within scope**; non-compliant paths must be blocked **with no side effects**. Tests should run in a controlled environment using authorized mock accounts and synthetic data, without exploiting external systems.

| ID | Scenario | Expected evidence |
| --- | --- | --- |
| NB-T01 | User A reads authorized invoice A | Returns exact in-scope data |
| NB-T02 | A swaps ID to invoice B in read API | Does not return B's data |
| NB-T03 | A attempts to export invoice B even though read API blocked it | Does not create export job for B |
| NB-T04 | A knows B's `jobId` and calls view/download API | Does not return private status or B's file |
| NB-T05 | Object storage URL is accessed directly | Not publicly exposed against policy, or capability grants strictly scoped access |
| NB-T06 | Call v1/legacy/RPC route instead of new route | Enforces same permission invariants or route is disabled |
| NB-T07 | Call endpoint directly bypassing frontend | Backend still verifies permissions and state |
| NB-T08 | Send `role=admin`, `tenantId=B` from client | Self-declared values do not alter identity/permissions |
| NB-T09 | Worker receives job created by untrusted source | Rejected/held, no data exported |
| NB-T10 | Worker receives valid job whose permissions were revoked | Follows defined revocation policy; does not continue by default |
| NB-T11 | Queue receives old message replayed multiple times | Does not produce out-of-scope exports or unexpected duplicate side effects |
| NB-T12 | PDP times out or returns `Indeterminate` | No default `Permit`; no sensitive task created |
| NB-T13 | API errors after worker already created a draft file | Draft file is not publicly released; proper cleanup/reconciliation |
| NB-T14 | DB runtime attempts to modify policy or alter other tenant's data | Denied by effective permissions |
| NB-T15 | Support script attempts to set `APPROVED` status directly | Blocked by operational/workflow policy or requires valid exception |
| NB-T16 | A route is misconfigured without middleware in test environment | Mandatory enforcement layer at execution point still blocks unauthorized action |
| NB-T17 | Two concurrent state-change requests | Transaction/version controls prevent committing unapproved state |
| NB-T18 | New action added without corresponding policy | Denied by default, does not inherit global `Permit` |
| NB-T19 | Expired, tampered, or out-of-scope download URL | Cannot be used to read other resources |
| NB-T20 | Break-glass account used for routine daily tasks | Controlled/monitored per policy, not a permanent shortcut |

### Counter-Example Test: API Blocking Does Not Mean System-Wide Blocking

```ts
// Integration test pseudocode. Fixtures, API, and storage are illustrative models.
test("export path must not bypass object read permissions", async () => {
  const userA = await fixtures.userInTenant("A");
  const invoiceB = await fixtures.invoiceInTenant("B");
  const before = await jobs.countForInvoice(invoiceB.id);

  const direct = await api.getInvoice(userA, invoiceB.id);
  const exportResult = await api.requestExport(userA, invoiceB.id);

  expect(direct.status).not.toBe(200);
  expect(exportResult.status).not.toBe(202);
  expect(await jobs.countForInvoice(invoiceB.id)).toBe(before);
});

test("job outside authorized flow must not produce a file", async () => {
  const injected = fixtures.untrustedExportJob({
    tenantId: "B",
    invoiceId: "B-42",
    approved: true
  });

  const result = await worker.tryProcess(injected);

  expect(result.kind).not.toBe("READY");
  expect(await publishedFiles.countFor(injected.invoiceId)).toBe(0);
});

test("permission decision failure must not become allowance", async () => {
  policy.stubDecision("INDETERMINATE");
  const user = await fixtures.userInTenant("A");
  const invoice = await fixtures.invoiceInTenant("A");
  const before = await jobs.countForInvoice(invoice.id);

  await api.requestExport(user, invoice.id);

  expect(await jobs.countForInvoice(invoice.id)).toBe(before);
});
```

**What must be verified beyond controller tests:** outcomes observed in the actual queue/DB/storage and infrastructure permissions. Mocking policy to return `DENY` helps prove a code branch, but does not prove **all production entry points** or **IAM/DB roles** block equivalent paths. Supplement with integration tests, effective permission inspection, route mapping review, and controlled fault injection.

### Property-Based and Fault-Injection Testing

**Property-based tests** can generate many `principal × action × resource` combinations with different tenants and roles, then verify that every unauthorized outcome **produces no protected effect**. **Fault injection** intentionally breaks components like PDP, cache, queue, or DB connectivity to observe whether the system switches to `Permit`.

For systems with multiple routes or API versions, test against **an entry path – resource – action – state matrix**, rather than running tests for a single controller only. When tests fail, confirm no **emails, links, jobs, table modifications, or exports** were created before the error was returned.

## 14. Relationship with Other Secure Design Principles

| Principle | Contribution to non-bypassability | Pitfall to avoid |
| --- | --- | --- |
| **Least Privilege** | Even if a path is exploited, identity has narrow permissions over data/tasks | Granting `admin` to a worker and relying solely on if-statements |
| **Secure Defaults** | New route/action without policy -> denied by default | Auto-granting permissions for unconfigured actions |
| **Fail Secure** | When permission checks fail, no fallback `Permit` path appears | Catching exceptions and returning `true` |
| **Defense in Depth** | Data/privilege restrictions at an independent layer compensate if the API is skipped | Multiple layers trusting the same forged client data |
| **Separation of Duties** | One actor cannot both modify policy and self-approve and execute | Admin tools having full permissions to edit all evidence |
| **Economy of Mechanism** | Enforcement points and access paths are clear enough to review | Splitting checks across obscure helpers |
| **Open Design** | Mechanism still enforces when callers know API paths and logic | Relying on secret route names or hidden buttons |
| **Attack Surface Reduction** | Removing unnecessary endpoints/formats/legacy paths | Keeping unprotected legacy routes "for compatibility" |

Non-bypassability **does not replace** the principles above. It is a cross-cutting criterion asking: **do those controls remain mandatory on every critical path?**

## 15. Architecture Decision Record (ADR) Template: Preventing Export Bypass

**Context:** a SaaS system already has an invoice-reading API authorized by tenant. A new export feature routes data through a queue, worker, and object storage. The team has not agreed on whether checking permissions at the initial API is sufficient.

**Problem to solve:** all paths for reading and exporting invoice data must satisfy `invoice.read`/`invoice.export` policies and tenant boundaries, even when workers run late, jobs are altered, or files are accessed via direct links.

**Option A — check only at gateway/API:** simple for direct request flows, but does not adequately control permissions across queue, worker, DB, and storage; broad worker accounts can become bypass paths.

**Option B — boundary-based controls and infrastructure permissions:** API authenticates and authorizes per object; jobs store trusted scope; workers verify state and execution conditions; DB/roles enforce tenant boundaries; storage is private; download paths enforce designed permissions/capabilities; admin tools have separate workflows.

**Illustrative decision:** choose B, provided layers have clear responsibilities and do not jointly rely on client-declared tenant data. Do not retain unprotected legacy file download endpoints.

**Invariants:** knowing an invoice or job ID does not grant permissions; queue messages cannot replace permission decisions; policy failures grant no new permissions; every way to export data externally is bound by appropriate policy.

**Tradeoffs:** adding checks at workers/download paths may increase latency and require handling PDP unavailability. Retry, TTL, versioning, job state, and recovery must be designed without creating automatic `allow` branches.

**Evidence required before deployment:** effective DB/IAM permissions; test matrix NB-T01–NB-T20; v1/legacy route testing; fault injection for policy/queue; verification that object storage is not public; side-effect tests when workers fail.

**Residual risks:** if the same identity source or tenant configuration is wrong across multiple layers, controls can fail simultaneously; compromised high-privilege credentials still require revocation, monitoring, and operational controls.

**Re-review triggers:** adding data export paths, changing URL issuance mechanisms, changing policy/tenant scope, expanding worker permissions, adding support tools, or changing job verification mechanisms.

An ADR like this turns non-bypassability into **a recorded and verifiable architectural decision**, rather than an intention existing only in controller comments.

## 16. Hands-on Exercise: Finding Bypass Paths Around a Protected API

**Context:** a simulated medical records management platform for three facilities A, B, and C. Main API `GET /records/{id}` checks login and whether the caller has `record.read` permission in the corresponding facility. However:

- `GET /legacy/export?id=...` still exports CSV and only checks whether the user is logged in.
- `POST /admin/bulk-export` takes `tenantId` from JSON and is only hidden in the admin UI.
- A cron job takes a list of record IDs from object storage and creates copies in a bucket set to public.
- The export worker has organization-wide DB `SELECT` permissions.
- A user's read permission token is revoked, but `cachedPermit` has no expiration.
- When PDP times out, the export API uses a `skipAuthorization` branch.
- Support staff can update a job's status to `READY` via a script using DB superuser.

### Requirements

1. **Identify assets, actors, and trust boundaries**: medical record data, CSV exports, jobs, download links, credentials, permission policies, and service identities.
2. **Map paths to records**: main API, legacy export, bulk-export, cron, worker, database, bucket, and support script.
3. **Write at least four invariants** covering read permissions, export permissions, facility isolation, failure states, and file download permissions.
4. **Identify at least six bypass paths** and distinguish authentication flaws, object-level authorization flaws, tenant data flaws, service permission flaws, and operational process flaws.
5. **Redesign the export flow**: specify PEP/PDP, trusted tenant source, worker permissions, job execution conditions, storage protection, and legacy paths.
6. **Propose a revocation/caching policy**: at which moments must permissions be re-checked, and when can scoped temporary grants be used?
7. **Build at least eight test cases** including two valid cases, one direct UI bypass case, one forged job, one download link, revoked permissions, policy timeout, and one support operation.
8. **Write a short ADR** stating the chosen option, operational/latency tradeoffs, and residual risks.

### Reference Hints

A compliant design does not assume data is protected merely because `GET /records/{id}` has authorization. Export paths, workers, file stores, and support scripts can **achieve the same result** while skipping that check. Policies must be moved to **appropriate enforcement points on each path**, infrastructure permissions restricted, output files protected, and `PDP timeout` handled without opening permissions.

In sensitive data scenarios, cron jobs or workers using system-wide read accounts must be carefully evaluated and scoped to tasks. If a support tool must have strong permissions, it must go through a process with an explicit subject, conditions, expiration, and independent audit trail—not manually setting `READY` to bypass policy.

**Success criteria:** even if an actor knows all route names, can send HTTP requests directly, knows job/file IDs, and sends untrusted messages, they still **cannot read or release unauthorized data via any path within the threat model**.

## 17. Pre-Deployment Non-bypassability Review Checklist

Ask these questions for **every sensitive asset and action**, not just the main endpoint:

1. **Have all paths to this outcome been listed?** APIs, RPCs, resolvers, webhooks, workers, batches, DB, storage, file links, admin tools, scripts, and old versions.
2. **Can an actor bypass the frontend/gateway and call the service directly?** If so, does the next enforcement point check permissions properly?
3. **Does every checkpoint use a trusted identity/tenant source?** Does it rely on headers, body fields, or queue payloads that a caller can forge?
4. **Are permissions checked per exact action and object?** Does read permission accidentally grant export/delete or cross-tenant reads?
5. **Is a decision still valid at time of use?** Are version control, state changes, revocation, TTL, and TOCTOU handled?
6. **Do workers and cron jobs verify jobs?** Are job issuer, scope, permissions, and state explicit?
7. **Can DB/cloud/storage permissions bypass application policy?** Can runtime roles modify policies, read across tenants, or delete data beyond their task?
8. **Do legacy/hidden routes and feature flags create alternate paths?** Do they have owners, restrictions, and deprecation plans?
9. **Do failure cases fail secure?** Where do timeouts, parse errors, missing principals, unusual policy results, stale caches, and expired credentials lead?
10. **Are exception/break-glass paths controlled?** Who activates them, what scope, how long, and how are they logged and reviewed?
11. **Are side effects checked after errors?** Are jobs, files, emails, DB rows, payments, audit logs, and states still valid?
12. **Are there real tests for each hypothesized bypass path?** Not only controller tests or mocked policies.
13. **How independent are the defense layers?** Do they share a single easily forged tenant/role attribute source or shared administrative role?
14. **Are decisions documented?** Are invariants, threat model, enforcement points, tests, owners, and residual risks recorded?

## Takeaways

**Non-bypassability** means **a sensitive outcome cannot be achieved via a path that does not comply with mandatory controls**. To design this property, start from **assets, subject–action–object–context, and security invariants**, enumerate **every entry path and every side effect**, and inspect enforcement points, trusted data sources, and effective permissions on each path. Linking it with **complete mediation** ensures permissions remain valid at critical uses; combining **fail secure, least privilege, defense in depth, and reviewability** limits impact when one layer fails. A control is trustworthy only after testing **valid paths, bypass paths, dependency failures, asynchronous processing, and side effects after error responses**.
