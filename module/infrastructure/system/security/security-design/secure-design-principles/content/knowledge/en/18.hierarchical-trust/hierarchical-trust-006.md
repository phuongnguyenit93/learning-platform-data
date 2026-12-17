# Privilege Attenuation Down the Stack: Designing Authorization Under Hierarchical Trust

## 1. When a Request Travels Deeper Into the System, How Must Its Privileges Be Controlled?

In a multi-tier system, a request may travel from a browser to an API gateway, through business services, an authorization service, a queue, a worker, and finally a database or object storage. Each component holds a different **technical identity** and **execution capability**. If forwarding the request drops context or switches to a broader identity, the initial request can perform actions the caller was never authorized to do.

Example: Alice in tenant A holds only `invoice:read`. Alice requests an invoice preview. The API verifies Alice has view rights and pushes a job to a worker. The worker uses a service account holding permissions to read, edit, and export **all** invoices in the database. If the job contains an `invoice_id` chosen by Alice, the worker could read invoice B or export the entire accounting ledger even though Alice holds no such permission.

**Design principle:** When forwarding or delegating a request to a deeper layer, **narrow or preserve only the necessary authority scope**, never silently amplifying the caller's privileges. The receiving component may act strictly according to verified **purpose, resource, operation, duration, and policy**.

This is the topic **"Privilege Attenuation Down the Stack"** in the **Hierarchical trust** chapter of the **Secure Design Principles** module. The lesson connects to these competencies:

- Applying **least privilege** across users, services, and workloads.
- Designing **secure defaults** and **fail securely** when authorization evidence is missing.
- Using **defense in depth** to prevent an API bug from causing system-wide impact.
- Identifying **trust boundaries**, reducing attack surface, and evaluating architectural decisions before deployment.

It is vital to distinguish a **request's business authority** from a **process's technical privileges**. A database worker may need broad SQL permissions to operate, yet must never apply those permissions on a caller's behalf to arbitrary objects. "Internal service," "passed the gateway," or "admin service account" **is not authorization evidence for a specific task**.

### Learning Objectives

After this lesson, learners can:

1. Diagram trust chains and pinpoint where privilege might be **elevated without grounds**.
2. Analyze permissions by **action–resource–tenant–time–audience–context**, rather than a mere `admin/user` label.
3. Design **attenuated delegation**, workload identities, and narrowly scoped tokens.
4. Protect synchronous flows, asynchronous flows, shared data, and administrative tasks.
5. Build tests preventing **confused deputy, privilege escalation, stale permissions, and fail-open** across layers.

## 2. Hierarchical Trust Is Not a Model Where "Inner Layers Are Always More Trusted"

An architecture may include edge, application, business service, data access, and infrastructure layers. These layers differ in function and privilege; **architectural depth does not automatically determine trustworthiness**.

| Concept | Right Meaning | Wrong Interpretation |
|---|---|---|
| **Trust boundary** | Transition point between domains with different authority/assurances | Anything inside the same VPC is one trust domain |
| **Principal** | Verified identity of a user or workload | Any `X-User` header is a principal |
| **Authority/privilege** | Set of actions a principal may run on resources under defined conditions | Merely a high/low role number |
| **Delegation** | Granting ability to act on a principal's behalf within explicit bounds | Copying all user rights to the worker |
| **Attenuation** | Constraining forwarded privileges to a narrower scope | Just renaming a token or adding a proxy step |
| **Impersonation** | A component acts under another principal's identity via a specific mechanism | Having a service key lets you impersonate anyone |
| **Ambient authority** | Privileges implicitly present in the environment that code can invoke without explicit passing | A privilege type always safe because it runs internally |
| **Confused deputy** | High-privilege component steered by low-privilege caller to act out of scope | Only occurs with SQL injection |
| **Least privilege** | Granting only permissions required for the function and duration | Every service needs one shared role for convenience |

### 2.1. A Single "Trust Rank" Cannot Describe Permissions

Permissions **do not necessarily form a linear order**:

- `report:read` is not simply higher or lower than `invoice:update`.
- Permission to read a confidential report may be more sensitive than editing a public draft.
- An infrastructure operations role may manage Pods yet be barred from viewing customer data.
- A user may be tenant A admin yet hold zero authority in tenant B.

Therefore, do not design with comparisons like `caller.level >= service.level` to permit access. Work with **permission sets and conditions**.

### 2.2. Stating the Principle in Terms of Permission Sets

Let `A(P)` be the set of operations principal P is authorized to execute in a specific context. When P delegates task D to worker W, the delegated authority must satisfy:

~~~text
DelegatedAuthority(D) ⊆ Authority(P) ∩ AllowedDelegationPolicy

and be further constrained by:
  action, resource/tenant, audience, lifetime,
  data classification, purpose, and relevant conditions.

EffectiveExecution(D, W) = impacts permitted by:
  D's delegated/business authority
  AND policy conditions at execution time
  AND W's technical privilege bounds.
~~~

The `⊆` symbol denotes **not expanding the scope of actions the caller was permitted to delegate**. For conditional permissions, evaluate conditions and context rather than merely counting scope strings.

**Exception to model separately:** a system can initiate independent tasks under its own authority (e.g., maintenance jobs scheduled by the control plane). There, the authority source is **system task policy**, not an "elevated end user." Declare the actor, purpose, approval, and audit of this workflow instead of disguising it as a delegated user action.

## 3. Mapping the Privilege Chain From Client to Database

Consider a sales SaaS with a report-generation API:

~~~mermaid
flowchart LR
    U["User: tenant A viewer"] --> G["Gateway: authenticate"]
    G --> API["Report API: report:export right"]
    API --> P["Policy: membership + object grants"]
    API --> J[("Job store: bounded authority")]
    J --> W["Export worker: workload identity"]
    W --> DB[("Database: data scope")]
    W --> OS[("Private storage: job output")]
    API --> AUD["Audit"]
    W --> AUD
~~~

Points carrying **privilege expansion** risks:

1. Gateway forwards user tokens to all services without checking **audience**.
2. API checks only that the user is logged in, then creates a job with self-asserted `tenant_id`.
3. Message contains `run_as_admin=true` or `skip_authorization=true`.
4. Worker uses a global DB account to read out-of-job resources.
5. Repository omits tenant conditions in queries.
6. Object storage serves files by guessable keys without checking download authorization.
7. Replay tools use an admin token to re-run canceled or expired jobs.

### 3.1. Per-Layer Privilege Matrix

| Layer | Execution Identity | Recommended Privileges / Guarantees | Must Not Assume |
|---|---|---|---|
| Client | Verified user | Only requests actions matching user rights | Client creates valid roles/tenants via body |
| Gateway | Controlled gateway/workload | Verifies token, issuer/audience, route, and forwarding | Valid token grants rights on all objects |
| Domain API | Service identity + request principal | Checks subject–action–resource–context | Every gateway request holds business authorization |
| Policy module | Authorization decision source | Applies memberships, grants, resource classification | `ALLOW` for action A applies to action B |
| Job store | Authorized producer identity | Stores scoped jobs, state, and integrity | Any message is an approved command |
| Worker | Bounded workload identity | Executes exact job delegation per runtime policy | Workload account may exercise its full technical rights |
| Database | Role/service credential | Tenant, object, transaction constraints; minimal SQL rights | Client-asserted tenant is accurate |
| Storage | IAM/object policy | Read/write only required objects; control downloads | Hard-to-guess key equals authorized |

A layer can hold **technical capabilities** broader than the specific tasks it serves. Thus the table must be reviewed for both **effective IAM** and **business authority**; either alone is insufficient.

## 4. Identifying Who Is Acting: User, Service, or Delegated Actor?

A request can carry multiple distinct identities. The design should distinguish:

| Field | Meaning | Example |
|---|---|---|
| `initiator` | Who started the business action? | Alice |
| `authenticated_principal` | Who authenticated directly at the current hop? | Gateway, API service, worker |
| `on_behalf_of` | On whose behalf is the action requested? | Alice on tenant A |
| `tenant_scope` | Which tenant may be affected? | Tenant A |
| `action_scope` | Which action is permitted? | `report:read` |
| `resource_scope` | Which object or set of objects? | `rpt-A91` |
| `authority_source` | Where is the authority established? | Membership/grant/policy version |
| `purpose` | Policy-relevant purpose | Generate preview |
| `expires_at` | When authority expires | Designated short duration |
| `trace_id` | Log and trace correlation | Random ID with zero authority |

**A Trace ID is not authorization evidence.** A user-entered email is likewise not a verified identity. A tenant claim is trustworthy only within the scope of issuer, audience, token validation, and defined policy.

### 4.1. Actor Chain Pattern

~~~text
User Alice
   -- requests export of resource R in tenant A -->
Report API (workload report-api)
   -- creates verified job with action=report:export, R, A -->
Export worker (workload export-worker)
   -- queries data strictly within A/R -->
Database (bounded effective role)

Audit records actor chain: Alice -> report-api -> export-worker -> R
~~~

Never use a self-asserted `actor=admin` field from client/queue to replace this entire chain. Every trust-domain transition must know **who verified and who can modify the context**.

### 4.2. Service Authentication Differs From User Authorization

**mTLS**, workload identity, or service signatures prove the calling service is `report-api`. This prevents service spoofing, yet **does not prove** Alice may export report B. The receiving service must evaluate the request in **task context** and verify the relevant principal/delegation.

A sound pattern is **authenticating the caller workload** at each hop and **attaching or looking up trusted delegated authority**. Both types of evidence answer distinct questions.

## 5. Attenuated Delegation: Narrowing Privilege When Forwarding

A service receiving `report:export` may need to call a document service to fetch a specific file. Rather than forwarding the user token with all scopes, it should pass the **narrow capability needed for the call** if the platform supports it.

### 5.1. Dimensions to Attenuate

| Dimension | Incoming Privilege | Downstream Delegation |
|---|---|---|
| **Action** | User holds `report:read` and `report:export` | Worker only needs `report:read_content` to fetch data |
| **Resource** | User views multiple reports in A | Task only reads `rpt-A91` |
| **Tenant** | User belongs to A and B | Job runs strictly in A |
| **Audience** | Token for Report API | Credential/authority usable only at Document API |
| **Time** | User session valid for 8 hours | Job capability has short, purpose-fit expiry |
| **Purpose** | User has many features in app | Used solely to build export for this job |
| **Invocation** | User can repeat calls while authorized | Single-use job or bounded count per contract |
| **Data fields** | User has broad view rights | Service receives only display-needed fields |

Delegated authority does not have to be a syntactically smaller text scope list; what matters is that the **set of permitted impacts at the target** never exceeds what the source had authority to grant.

### 5.2. Distinguishing Token Forwarding From Token Exchange

**Forwarding full user access tokens** across multiple services creates risk if tokens are accepted by multiple audiences or carry overly broad scopes. Copying tokens also multiplies places where credentials can leak.

**Token exchange / on-behalf-of** is a design option: an intermediary presents evidence and requests a token **dedicated to downstream audience and limited permissions**, issued by an authoritative token issuer. Not every framework supports identical standards or semantics; verify your identity provider's capabilities.

**Never craft a "narrow-scope" token by editing JWT payloads yourself.** Even if the payload looks narrower, the signature breaks; or if the app trusts unverified payloads, that is a vulnerability. Issued permissions must originate from a **trusted issuer/authority**, not caller-injected fields.

### 5.3. Bounded Capabilities

A capability can represent authority to act on a resource usable by its holder **within defined limits**. Example: a signed URL granting read access to one object for a few minutes; or a short-lived credential calling a single API resource.

When using capabilities, evaluate:

- **Who issues it**, and under what authority?
- What are the limits on action, resource, audience, TTL, call count, or usage conditions?
- Who can receive/forward it? **Bearer** capabilities can be passed on by any holder.
- Is **early revocation** needed?
- Could logs, referrers, or observability tools inadvertently record the capability?

Properly issued capabilities **do not automatically prevent URL/token leaks**, so transport, storage, and usage still need protection.

## 6. A Testable Policy for Delegation Rights

A model can define `delegate(subject, action, resource, target_service, constraints)`. Evaluate both the **requester's privileges** and **permission to delegate**:

~~~text
ALLOW DELEGATE if:
  principal is authenticated;
  principal may perform action on resource within relevant tenant/scope;
  policy permits delegating this action to target_service;
  target_service belongs to group authorized to receive this purpose;
  delegated action/resource/time/audience do not exceed source policy;
  classification, approval, MFA/session, and business conditions hold.

Missing any mandatory condition: DENY.
~~~

### 6.1. Illustrative Policy Matrix

| Principal/Role | Requested Action | Delegation to Worker | Result |
|---|---|---|---|
| Alice, viewer A | Routine view of `rpt-A1` | Export permission not needed | ALLOW read if policy holds |
| Alice, viewer A | Export `rpt-A1` | Export worker | DENY lacking `report:export` |
| Binh, exporter A | Export `rpt-A1` | Worker reads only R and writes job output | ALLOW with narrow scope |
| Binh, exporter A | Export all of tenant B | Worker | DENY lacking B grant |
| Service scheduler | Generate periodic report A | Worker via dedicated workflow | ALLOW if scheduler has matching task policy |
| Support operator | Export tenant B data outside ticket | Worker | DENY lacking scope/approval |

`read` and `export` are distinct actions; view rights in tenant A do not allow reading all of A if classification or object grants restrict access.

### 6.2. Restricting by Resource Relationships

Suppose Report API generates a PDF from transactions belonging to report R. Authority must **bind to the valid transaction set of R**, not just an entire tenant. If a user may export one small report, the worker must not arbitrarily query **every transaction in the tenant** merely because the report belongs to tenant A.

Attenuation can be enforced via:

- Resource/job-scoped database queries.
- Narrow data APIs returning only report-relevant fields.
- Credentials restricted by workload or resource.
- Object storage prefixes/keys scoped to specific outputs.
- Output validation and per-job download authorization.

## 7. End-to-End Example: Exporting Reports With Attenuating Privileges

### 7.1. Insecure Design: Worker Becomes a Privileged Deputy

~~~python
# INSECURE: illustrative anti-pattern only.
def start_export_bad(request):
    user = authenticate(request)
    if user is None:
        return response(401)
    queue.publish({
        "tenant_id": request.body["tenant_id"],
        "report_id": request.body["report_id"],
        "run_as_admin": True,
    })
    return response(202)

def worker_bad(message):
    # Worker uses a database role able to read all tenants.
    rows = database.query_report(message["report_id"])
    storage.write_file(message["report_id"], rows)
~~~

Flaws:

1. Identity verification **is not export authorization**.
2. `tenant_id`, `report_id`, and `run_as_admin` from user input become authority.
3. Worker never verifies job store, principal, action, owner, or current privileges.
4. Database query by ID lacks tenant or data-classification filters.
5. Output uses predictable shared filenames; download path may skip authorization.

### 7.2. Bounded Privilege Design Before Job Creation

~~~python
def start_export(request):
    principal = authenticate(request)
    if principal is None:
        return response(401)

    requested_tenant = request.route_params["tenant_id"]
    report_id = request.body["report_id"]

    try:
        report = repository.find_authoritative_report(
            report_id=report_id,
            tenant_id=requested_tenant,
        )
        if report is None:
            return response(404)
        if not policy.can(principal, "report:export", report):
            audit.denied(principal.id, "report:export", report_id)
            return response(404)
    except PolicyUnavailable:
        return response(503)  # Do not create job without a decision.

    job = job_store.create_authorized_job(
        actor_id=principal.id,
        tenant_id=report.tenant_id,
        report_id=report.id,
        report_revision=report.version,
        action="report:export",
        scope={"allowed_fields": policy.exportable_fields(principal, report)},
        expires_in_seconds=600,
        idempotency_key=request.idempotency_key,
    )
    queue.publish({"job_id": job.id, "job_revision": job.revision})
    return response(202, {"job_id": job.id})
~~~

**Architectural pseudocode, not production-ready.** Persisting the job and publishing the message require an outbox or proper consistency mechanism; `exportable_fields` may need coupling with a policy snapshot/decision; define which privileges are snapshotted vs. rechecked. `expires_in_seconds=600` is illustrative, not an optimal TTL for every system.

### 7.3. Worker Receives a Task, Not Admin Privileges From Payload

~~~python
def execute_export(message, workload_identity):
    # Authenticate workload identity at relevant interfaces.
    if not allowed_worker_identity(workload_identity):
        raise Forbidden()

    job = job_store.lock_authoritative_job(
        job_id=message["job_id"],
        expected_revision=message["job_revision"],
    )
    if job is None or job.state != "READY" or job.is_expired():
        raise Conflict()

    # Per chosen contract: reauthorize at execution time.
    report = repository.find_authoritative_report(
        report_id=job.report_id,
        tenant_id=job.tenant_id,
    )
    if report is None or report.version != job.report_revision:
        raise Conflict()
    if not policy.can_execute_export(job.actor_id, job, report):
        raise Forbidden()

    rows = repository.read_report_rows_scoped(
        tenant_id=job.tenant_id,
        report_id=job.report_id,
        allowed_fields=job.scope["allowed_fields"],
    )
    result_key = storage.write_private_job_output(job.id, job.tenant_id, rows)
    job_store.complete_once(job.id, result_key)
~~~

Here `can_execute_export` must verify **actual actor and action permissions**, not just syntactic message validity. The job record must be protected against unauthorized producers, and scope verified at source and at the appropriate time.

**What production implementation must address:**

- Constrain the worker's database/storage permissions rather than relying solely on code.
- Avoid holding long DB locks/transactions while building files or making network calls; separate state/leases and idempotency.
- Handle worker crashes after writing the file before `complete_once`; clean up orphan outputs or key outputs by job revision.
- Ensure `allowed_fields` cannot be altered after policy approval; handle revoked privileges per contract.
- Authorize who downloads jobs/results; owning a job does not automatically grant file download rights if policy requires rechecking.

### 7.4. SQL Keeping Scope Right at Point of Use

~~~sql
-- :tenant_id and :report_id come strictly from verified job record.
SELECT transaction_id, report_id, tenant_id, amount
FROM report_transactions
WHERE tenant_id = :authorized_tenant_id
  AND report_id = :authorized_report_id
  AND status = 'INCLUDED';
~~~

This is one scoping layer; **it does not replace export and field-level permissions**. With finer permissions, queries need additional predicates or data-layer enforcement. The DB account must not hold policy/role-editing rights if the worker only reads data to generate files.

## 8. Workload Identities and IAM Privileges at Deeper Layers

A service may use a **workload identity** to access queues, databases, and object storage. That identity should hold **least technical privilege**; never share one admin service account across all components.

### 8.1. Separating Workloads by Duty

| Workload | Needed Privileges | Should Not Hold |
|---|---|---|
| Upload API | Create jobs and write staging inputs | Read all financial data or delete backups |
| Authorization service | Look up memberships, grants, and policies | Modify business data unnecessarily |
| Export worker | Read permitted dataset, write private outputs | Grant roles, edit transactions, list all buckets |
| Notification worker | Receive verified recipient/notification, send via granted channel | Directly read full transaction tables |
| Cleanup worker | Delete expired objects/jobs in managed scope | Read contents or generate new exports |
| Operator tooling | Perform approved, audited support actions | A flag bypassing all policies |

Do not inspect only declared IAM files. Verify **effective permissions**: inherited policies, groups, roles, permission boundaries, resource policies, service accounts, mounted tokens, and lingering credentials.

### 8.2. Target Environment Authorization

~~~text
Workload: report-export-worker
ALLOW:
  - read job metadata within permitted export zone;
  - read verified report data via scoped API/repository;
  - create output objects in designated private export area;
  - write status and audits for jobs it processes.
DENY:
  - modify IAM/policy;
  - access another service's secrets;
  - list/delete entire buckets;
  - call tenant admin APIs;
  - edit financial records when only exporting.
~~~

This is a **natural-language target policy**, not cloud-specific IAM syntax. If a shared worker must serve multiple tenants, **technical privileges may exceed a single job**; add compensating service/data controls and consider per-job credentials or workload isolation when risk is high.

### 8.3. Short-Lived Credentials and Reducing Exposure Windows

Instead of embedding long-lived system-wide API keys in workers, issue short-lived credentials with matching audience/scope via platform IAM or an authorized broker. This reduces the window of abuse if credentials leak and simplifies lifecycle management.

Yet **short TTL cannot rescue an overly broad scope** while the token remains valid. Combine **action/resource constraints, workload identity, rotation/revocation, secret protection**, and auditing.

## 9. Trust Boundary Between APIs and Downstream Services

### 9.1. Do Not Trust Self-Asserted Headers or Roles

Common flaw:

~~~http
POST /internal/report/export HTTP/1.1
X-User: alice
X-Tenant: tenant-B
X-Role: admin
~~~

If the receiving service treats those headers as authority without verifying **true origin**, any client or workload able to reach the endpoint can impersonate an admin. Proxies/gateways may attach internal headers only when **stripping/overwriting client-supplied values**, protecting backend paths, and defining a clear trust scope contract.

A sounder approach is authenticated identity at every hop, verifying delegated authority from a trusted source, and checking **audience, issuer, time, subject, and scope** per technology stack.

### 9.2. Audience and Confused Deputy

A token issued for Service A must not automatically be accepted at Service B. If B ignores audience, a valid token meant for another service can be reused out of purpose.

**Minimum safeguards:**

1. Verify issuer/signature, permitted algorithm, validity window, and matching audience.
2. Distinguish caller workload from delegated user/actor.
3. Enforce scope/action/resource per B's policy.
4. Do not forward credentials broader than necessary.
5. Maintain clear error contracts when tokens are unusable.

No single JWT check applies to every token type; rely on your system's **token type, issuer contract, and security libraries**. Merely Base64-decoding payloads to read scopes is insufficient.

### 9.3. Avoid "Service A Already Checked"

Service A may call B across multiple workflows. B should know:

- Is A permitted to invoke this API?
- Which actor/job is being served, or is this an independently authorized system task?
- Does the resource match the permitted tenant and action?
- Which conditions must B recheck, and which are guaranteed by a verified assertion with TTL?

A **verifiable contract** beats "internal services are trusted." If B accepts a delegated assertion, verify the issuer, scope, freshness, and protections against replay, tampering, or cross-audience reuse.

## 10. Higher Technical Privileges May Be Necessary, Never Business Privilege Escalation

A practical reality: a reporting system must query data whose database account can read multiple tables, while a user reads only one report. We cannot demand that **every permission bit of process W be a literal subset of user permissions** in a technical sense, since users do not call databases directly.

Distinguish two domains:

| Domain | Example | Invariant to Preserve |
|---|---|---|
| **Business/delegated authority** | Alice holds `report:read` for R in A | Worker never uses Alice's job to read/export B or run other actions |
| **Workload/technical privilege** | `report-worker` has read access to certain tables | Grant no more than task needs and enforce job controls |
| **System authority** | Cleanup deletes expired files per retention policy | Independent policy, actor, and audit; never disguised as user privilege |
| **Emergency authority** | Operator recovers service during incident | Time-bounded/approved break-glass workflow |

**The goal is never amplifying a request's authority**, while shrinking each component's technical rights as tightly as practical. This is more realistic than demanding every deeper process have a "lower" OS role on a single linear scale.

### 10.1. When Must Independent System Authority Be Granted?

Data retention purges, scheduled billing, or backup restores may need to run **independently of a signed-in user**. The authority source is **business contracts and policy for automation/service accounts**, including:

- Workflow owner and change approval.
- System identity, trigger, resources, and lifetime.
- Impact limits, quotas, audit, and rollback/compensation.
- Tenant and sensitive-data control rules.

Never use an expired user token to justify a worker retaining full rights; nor turn "system job" into a client-toggleable flag.

## 11. Propagating Authority via Queues and Asynchronous Processing

A queue is a **trust boundary**, not merely a message transport. Privileges at job creation may differ from privileges at execution time.

### 11.1. Three Security Checkpoints

1. **Job creation:** is the user authorized to request that action/resource?
2. **Job execution:** does the worker hold valid job, provenance, and active authority per contract?
3. **Result consumption:** is the recipient authorized to view/download outputs or hold a valid bounded capability?

~~~mermaid
sequenceDiagram
    participant U as User A
    participant API as Report API
    participant J as Job store
    participant W as Worker
    participant D as Data service
    participant O as Private storage
    U->>API: Request export(R)
    API->>API: Authn + authorize report:export on R
    API->>J: Persist actor, A, R, action, version, TTL
    J-->>W: job_id + revision
    W->>J: Lock + verify job authority
    W->>D: Read R with narrowed task scope
    D->>D: Enforce workload identity + resource scope
    D-->>W: Permitted data only
    W->>O: Write private output per job
    W->>J: Commit status/idempotency
    U->>API: Download(job_id)
    API->>API: Check download permission/capability
    API-->>U: Authorized output
~~~

### 11.2. Permission Snapshots and Reauthorization

Two models can be valid depending on business rules:

| Model | Approach | Risks to Manage |
|---|---|---|
| **Reauthorize on execution** | Verify actor, action, and resource when worker runs | Policy service outages, races, and queuing delay |
| **Bounded authorized snapshot** | Let approved job finish within fixed scope/TTL | Permissions revoked while job still runs in window; must disclose/bound |

Define both **output download authorization** and handling of in-flight jobs when memberships change. A job must never "inherit eternal privileges" merely by sitting in a queue.

### 11.3. Preventing Replay and Scope Tampering

- Queue producers must be verified via IAM/trusted channels.
- Job metadata holds authoritative origin, revision, and durable state.
- Workers never accept `scope=all` or `run_as_admin=true` straight from messages.
- Allow only valid state transitions; prevent duplicate jobs via idempotency.
- Reject replaying `CANCELLED`, `EXPIRED`, or completed jobs out of contract.
- If admin replay is needed, enforce separate operational permissions and audit.

Job retries can create external side effects like emails or object files. Therefore **a single DB transaction does not automatically guarantee exactly-once across external systems**; design idempotency/reconciliation per target.

## 12. Data Permissions and Tenant Boundaries at the Final Layer

A user holding an admin role in **tenant A** has no implicit permissions in tenant B. Passing a request down to DB or storage while dropping tenant context is privilege expansion.

### 12.1. Conditions at the Data Layer

~~~sql
-- Tenant comes from verified context; never directly from client.
SELECT invoice_id, tenant_id, amount, classification
FROM invoices
WHERE tenant_id = :authorized_tenant_id
  AND invoice_id = :authorized_invoice_id;

-- Data writes must enforce tenant and state at point of use.
UPDATE invoices
SET note = :new_note,
    version = version + 1
WHERE tenant_id = :authorized_tenant_id
  AND invoice_id = :authorized_invoice_id
  AND status = 'EDITABLE'
  AND version = :expected_version;
~~~

The query is one enforcement layer; **it does not replace export and field-level permissions**. For complex access rules, queries need further predicates or data-layer enforcement. The DB account should not hold policy/role modification rights if the worker only reads data to generate files.

### 12.2. DB Roles, RLS, and Consistency Conditions

**Row-level security (RLS)** can help restrict rows if supported by the platform, yet verify:

- Workload role lacks bypass rights or table-owner status unexpectedly defeating policy.
- Session/connection pooling never leaks the prior request's tenant context.
- Tenant context cannot be arbitrarily set from unverified inputs.
- Migrations, maintenance, privileged functions, and export queries open no backdoors.

If both API and RLS read the same self-asserted `tenant_id`, both layers fail together. **Defense in depth** requires genuinely independent boundaries, not multiple checks reading one untrusted variable.

### 12.3. Storage and Scoped Outputs

The worker only needs to write the job's output file, not list/delete entire buckets. If issuing a **presigned URL**, it is usually a bearer capability: anyone holding the valid URL can use it within its issued lifetime. Protect URLs and design lifetime, action, object, and revocation capabilities matching requirements; it **does not automatically expire the instant a user session is revoked**.

Download routes must verify exact job owner and permitted action, or verify capability per contract. Never treat hard-to-guess object keys as authorization.

## 13. TOCTOU: Checking Permissions at Creation, Using Permissions at Execution

**Time-of-check to time-of-use (TOCTOU)** happens when permissions or resources change after verification but before execution.

Example:

1. Alice belongs to tenant A and may update document R.
2. At `t0`, API verifies `R.tenant=A` and enqueues update job.
3. At `t1`, ownership of R transfers to B.
4. At `t2`, worker executes `UPDATE documents WHERE id=R` using stale permission.

Without scope/version checks at the write point, the worker **turned permission in A into editing rights in B**.

### 13.1. Mitigating Stale Permissions

- Attach trusted resource revision/owner to the job.
- Conditional writes including resource ID, tenant, and version.
- Reauthorize per policy before sensitive actions.
- Use transactions, locking, or optimistic concurrency appropriately.
- Define expiration, revocation, and cancellation of pending jobs.
- Manage caches/permission snapshots via version/epoch/invalidation.
- Test owner/membership changes concurrent with running workers.

**No single formula fits every storage engine and consistency requirement.** What must be proven is that the action is permitted at **time of application**, or protected by a snapshot with explicitly approved conditions/bounds.

### 13.2. Token Freshness Differs From Permission Freshness

An unexpired token can still carry roles/grants already revoked in the authoritative system. An expired token is no longer valid access evidence, even if the user still holds the role in the database. Design around:

- Token TTL and clock verification.
- Invalidation or reauthorization upon role/tenant revocation.
- High-risk privileges requiring tighter checks than low-risk privileges.
- Replication lag across replicas, event buses, and permission caches.

Never rely on an indefinitely cached `ALLOW` to mask policy-system unavailability.

## 14. Fail Securely: Never Elevate Privileges When Upper Layers Fail

A severe security flaw is **falling back to broader privileges** upon encountering errors.

### 14.1. Anti-Patterns to Avoid

~~~python
# INSECURE — fail-open when policy cannot be verified.
try:
    allowed = policy.can(user, action, resource)
except PolicyTimeout:
    allowed = True

if allowed:
    run_with_admin_service_account(resource)
~~~

Other anti-patterns:

~~~text
If delegated token fails -> use global API key.
If sandbox fails to create -> run worker as root.
If scoped DB role denied -> retry with admin role.
If tenant context missing -> default to global tenant.
If service auth fails -> trust X-Internal: true header.
~~~

All of these are cases where **failures expand effective authority** — the exact opposite of hierarchical trust.

### 14.2. Failure and Safe-Behavior Matrix

| Failure | Insecure Behavior | Recommended Contract |
|---|---|---|
| Missing user identity | Create job as uncontrolled `system` | Deny or use dedicated authorized system workflow |
| Token wrong audience/issuer | Forward token as-is because "internal trust" | Reject token, use mechanism issuing exact audience |
| Token exchange failure | Use broader service key | Do not run sensitive action; retry per policy |
| Membership service timeout | Trust tenant from URL | Never infer rights from input; deny/degrade properly |
| Stale authorization cache | Keep expired `ALLOW` | Apply TTL/invalidation and revocation policy |
| Queue lacks privilege metadata | Trust `approved=true` flag | Do not run job; move to error/quarantine |
| Worker lacks DB scope | Open DBA account to keep running | Halt, fix privilege design and review |
| Output storage denied | Write to another public bucket | Halt, never downgrade output protection |
| Break-glass unavailable | Give all operators standing admin | Use scoped, audited emergency procedure |
| Rollback | Revert to auth-skipping endpoint | Block release or use verified rollback |

**Failing securely does not always require crashing the entire system.** Independent features not needing the failed authority can continue; strictly **sensitive side effects must never flip to ALLOW for lacking decision data**.

### 14.3. Audits Must Capture the Actor Chain

A useful audit should answer:

~~~text
Who initiated? Alice
Which workload executed? export-worker
Action? report:export
Resource/tenant? rpt-A91 / tenant A
Authority source? membership + policy/grant revision
Execution scope? R and allowed fields
Outcome and time? completed/denied/failed, timestamp
~~~

Never log raw tokens, secrets, sensitive signed URLs, or entire report contents. Auditing is not an authorization engine, yet exposes **out-of-scope operations**, context spoofing, and unintended policy changes.

## 15. Stratifying Privileges Across Infrastructure, Processes, and Control Plane

### 15.1. Never Give the Data Plane Control-Plane Privileges

The **data plane** handles business operations like reading, creating, and exporting documents. The **control plane** creates service accounts, alters routes, secrets, policies, or backups. A file-generating worker should never hold cluster admin or IAM role-granting privileges without strict justification.

If a process is compromised, control-plane rights let attackers **construct bypass paths around every other layer**. Reduce technical privileges to match duties and isolate administrative paths separately.

### 15.2. Process/Container Isolation Is a Supporting Control

Separating workers from APIs limits parser bugs, privileges, and resources. Combine:

- Non-privileged user/identity.
- Minimal filesystem permissions and mounted secrets.
- Deny-by-default network egress where feasible.
- Seccomp/LSM/capabilities/resource quotas suited to the environment.
- Per-workload IAM/DB/storage permissions.

**Process/container separation alone does not enforce tenant data authorization.** An OS-unprivileged container holding a token able to read the whole bucket can still read all data via valid API calls. Conversely, an API with sound policy paired with a root worker holding broad host mounts widens impact on compromise.

### 15.3. Operators and Break-Glass

Support or emergency privileges form a **separate authority domain**, not a "down-stack route" any service can activate. Require:

1. Individual operator identities; restrict shared accounts.
2. Explicit tenant/resource scope and task purpose.
3. Approval or equivalent risk-matched controls.
4. TTL, audit, alerts, and post-incident review.
5. Tests confirming regular clients cannot enable these rights via headers/flags/job payloads.

Replay tools or backfill scripts also require enforcement policies; **operational capability** does not grant permission to skip checks.

## 16. Reviewing Architecture With an Authority Flow Matrix

Build a table for each authority transition step:

| Hop | Requested Task | Input Authority | Output Authority | Enforcement to Verify |
|---|---|---|---|---|
| Browser → API | Alice exports R of A | Alice session, A membership | `report:export` on R if policy allows | Authn + object-level authz |
| API → job store | Create job R | Verified export right | Scoped job R/A, TTL, narrow field scope | Producer IAM, job integrity |
| Job store → worker | Run job R | Trusted source record | Exact R/A execution authority | Job state, reauthorization/snapshot |
| Worker → data service | Fetch rows of R | Task scope R/A | `report:read_content` on R's rows | Workload auth + scoped query |
| Worker → storage | Write result | R/A artifact write right | Only job object and lifetime | IAM, private bucket/prefix |
| Client → download | Fetch artifact | Job/file permission or capability | Read exact output within expiry | Auth/download policy |

### 16.1. Per-Hop Review Questions

- Is the caller **authenticated at this hop**, and does the token match the right audience?
- Who constructs delegated context? Can clients/workers tamper with it?
- Does output scope **expand action, tenant, resource, time, or purpose**?
- How much broader are the receiving service's technical privileges **than the task**?
- Which layer enforces real resource ownership, and are there alternate bypass paths?
- Is rechecking required if the job waited long or the resource changed owners?
- If a dependency fails, is there a fallback to a more privileged account/config?
- Which tests prove data and side effects **never exceed scope**?

### 16.2. Classifying Risk by Blast Radius

| Design | When One Component Is Compromised | Risk |
|---|---|---|
| Worker uses global admin key, queries by ID | Can read/edit multiple tenants and controls | Very broad |
| Worker holds bounded read IAM, yet takes tenant from body | Vulnerable to cross-tenant confused deputy | Broad |
| Worker has bounded IAM and scoped repo; job lacks anti-replay | Can cause duplicate or wrong-version side effects | Action-dependent |
| Worker bounded by job/scope, rechecks rights, restricted IAM/DB/storage | Limits damage to granted scope | Narrower, still needs verification |

Levels are **qualitative for discussion**, not absolute safety scores. Runtime, secret, network, or logic flaws outside the illustration may still exist.

## 17. Security Invariants Requiring Proof

| ID | Invariant | Evidence |
|---|---|---|
| HT-01 | Each hop identifies exact caller workload and request authority source | Identity trace, token/audience tests |
| HT-02 | No delegated action/resource/tenant exceeds authorized grant scope | Authority intersection review, policy tests |
| HT-03 | User business permissions are never replaced by service-wide technical privileges | Confused deputy tests and out-of-scope data checks |
| HT-04 | Downstream tokens/credentials match audience, action, and lifetime | Token exchange/IAM inspection, negative tests |
| HT-05 | Self-asserted headers/claims/job payloads cannot escalate privileges | Spoofed `X-Role`, `tenant_id`, `run_as_admin` tests |
| HT-06 | Every data access path enforces authoritative tenant/resource scope | SQL/RLS/ORM and GraphQL/search/export tests |
| HT-07 | Worker, DB, and storage IAM match task duties | Effective permissions and out-of-scope attempts |
| HT-08 | Queues/jobs have authorized producers, trusted state, and revisions | Forged/replayed/duplicate job tests |
| HT-09 | Stale/revoked permissions and ownership shifts handled per contract | TTL/revocation/TOCTOU concurrency tests |
| HT-10 | Cache hits or pre-stored outputs never bypass authz | Cache hit/miss/stale & download tests |
| HT-11 | Policy, token exchange, or resource lookup errors never fail-open | Fault injection and side-effect checks |
| HT-12 | Independent system workflows have dedicated authority, actors, and audits | Scheduler/maintenance policy review |
| HT-13 | Operator/break-glass privileges cannot be triggered by routine inputs | Control-plane/flag tests and audits |
| HT-14 | Rollbacks, feature flags, or legacy routes never reopen broad rights | CI gates and effective runtime review |
| HT-15 | Layered controls do not all rely on a single spoofable authority source | Common-mode failure scenarios |
| HT-16 | All critical changes have actor chains/decision traces without leaking secrets | Log/audit access tests |

These are **illustrative security requirements**, not certification of a specific system. Bind requirements to real code, configs, versions, tests, and environment outputs.

## 18. Multi-Layer Privilege Attenuation Test Suite

### 18.1. Functional, Failure, and Attack Test Matrix

| Test | Scenario | Expected Outcome | Reference |
|---|---|---|---|
| T01 | Viewer A reads permitted report A | Reads only R and allowed fields | HT-02 |
| T02 | Viewer A requests export of report A without export rights | Denied; no job enqueued | HT-02, HT-03 |
| T03 | Viewer A swaps resource ID to report B | Cannot obtain B data via service/worker | HT-03, HT-06 |
| T04 | User belonging to A and B requests export of A | Job does not gain scope B | HT-02 |
| T05 | Client injects `run_as_admin=true` into job request | Grants no admin rights | HT-05 |
| T06 | Client self-asserts `X-Role: owner` or `X-Tenant: B` | Does not widen authority | HT-05 |
| T07 | Gateway sends valid token with wrong audience to service | Target service rejects token | HT-01, HT-04 |
| T08 | Service forwards broad user token downstream where 1 action suffices | Review/test catches and enforces contracted scope | HT-02, HT-04 |
| T09 | Workload has valid mTLS yet actor lacks grant | Business API denies action | HT-01, HT-03 |
| T10 | Worker receives forged message with non-existent job ID | Does not execute job | HT-08 |
| T11 | Real job yet invalid revision/state | Denied, produces no side effects | HT-08 |
| T12 | Completed job replayed concurrently | Side effects strictly conform to idempotency contract | HT-08 |
| T13 | User loses permission after creation before worker executes | Handled per bounded snapshot/reauthorization contract | HT-09 |
| T14 | Resource transfers tenant A → B before worker writes | Does not write wrong owner/tenant | HT-09 |
| T15 | Policy service times out despite stale cached `ALLOW` | Does not elevate beyond freshness contract | HT-11 |
| T16 | Token exchange service unavailable | Does not fall back to global admin key | HT-11 |
| T17 | Worker attempts to read storage prefix outside job | IAM/storage blocks per design | HT-07 |
| T18 | Worker attempts to call IAM admin API | Denied unless part of assigned duties | HT-07 |
| T19 | Data query omits tenant/resource scope | Tests/data policy catch and prevent cross-tenant return | HT-06 |
| T20 | Connection pool retains context A while handling B | Does not read A's data in B's request | HT-06 |
| T21 | Cache stores A's response; B requests same URL | Does not serve A's response out of scope | HT-10 |
| T22 | User B guesses key of A's artifact | Cannot download unauthorized file | HT-10 |
| T23 | System scheduler runs separately granted task | Executes only actions/tenants/resources in scheduler policy | HT-12 |
| T24 | Routine client attaches `is_system_job=true` | Does not become a system task | HT-12 |
| T25 | Support operator attempts replaying tenant job outside ticket | Denied or requires approval and audit | HT-13 |
| T26 | Sandbox/scoped DB role fails | Does not switch to root/admin | HT-11 |
| T27 | Rollback image re-enables legacy `skip_auth` | Gate detects or blocks deployment | HT-14 |
| T28 | Both API and DB consume spoofed client tenant | Common-mode test proves no bypass | HT-15 |
| T29 | Read-only share grant for single report B given to A | Permits exact report/action, denies export | HT-02 |
| T30 | Token revoked before `exp` expires | Enforces specified revocation requirement | HT-09 |
| T31 | Worker exports right scope yet output includes unauthorized sensitive fields | Validation/field policy blocks | HT-02, HT-06 |
| T32 | Service skips audit because trace ID is missing | Security preserved; audits per contract and protects data | HT-16 |

**This is a test plan, not executed results.** Tests must use clearly scoped synthetic accounts and resources in authorized environments, inspecting **responses, databases, queues, storage, IAM, and audits**.

### 18.2. Testing Separation Between User Rights and Worker Rights

~~~python
# Test pseudocode, not executed code.
cases = [
    ("alice_A", "report:read", "report_A_public", "ALLOW"),
    ("alice_A", "report:export", "report_A_public", "DENY"),
    ("alice_A", "report:read", "report_B_public", "DENY"),
    ("exporter_A", "report:export", "report_A_public", "ALLOW"),
    ("exporter_A", "report:export", "report_B_public", "DENY"),
]

for principal, action, resource, expected in cases:
    decision = invoke_authorized_business_path(
        principal=principal,
        action=action,
        resource=resource,
        worker_identity="report-export-worker",
    )
    assert decision.result == expected
    if expected == "DENY":
        assert not decision.protected_data_exposed
        assert no_forbidden_effect_in_db_queue_storage(decision)

# Separately test worker's direct IAM rights:
assert worker_cannot_change_iam_roles()
assert worker_cannot_read_unrelated_storage_prefix()
~~~

**Note:** specify corresponding positive tests for active actions along every path; exporting may require stricter conditions than reading. Even when the worker uses the same identity across tests, **delegated authority context** must alter each job's effective rights.

### 18.3. Testing Failure Conditions

To evaluate **fail securely**, actively simulate:

- Policy timeouts before and after job persistence.
- Token issuer or exchange unavailability.
- Authorization changes between check and execution.
- Stale resource metadata or ownership transfers.
- Duplicate queue delivery, worker crashes between file write and job commit.
- Stale cached decisions, DB connections holding old tenant context.
- Missing IAM permissions or sandbox creation failures.

For each case, observe **final effects**, not only HTTP `403`/`503`. If the system wrote a file before returning an error, assess whether the file could be accessed without authorization.

## 19. Misconceptions That Easily Lead to Privilege Escalation

### "Deeper services are more trusted, so they can hold broader privileges"

**False.** Depth confers no authority. Services must hold task-aligned technical roles, and per-request actions require valid authorization provenance.

### "mTLS already verified the service, so user authorization is unnecessary"

**False.** mTLS verifies service identity; business authorization must still evaluate actor/action/resource or system-task policy.

### "Permissions were checked when creating the job, so the worker can just run it"

**Incomplete.** Permissions can change; jobs can be forged, altered, replayed, or expired. Contracts need snapshots/reauthorization, state, and job integrity.

### "Just add `tenant_id` to the token/queue"

**Incomplete.** Tenant IDs require trusted origins and resources must actually belong to that scope; action and classification permissions may be even narrower than tenant.

### "If the token hasn't expired, the role is definitely still active"

**Not always true.** Token expiration and grant revocation are distinct events; freshness contracts must be designed and tested.

### "A validly signed JWT works across every service"

**False.** Check issuer, audience, token type, timestamps, and scope for the target; tokens issued for one service are not usable at another by default.

### "One admin service credential resolves every permission error"

**Dangerous.** Admin fallbacks strip away protective layers and widen blast radius. Missing permissions require fixing policies/design, not opening runtime access.

### "The worker has broad DB privileges, but the API already blocks users"

**Insufficient.** APIs can have bugs, queues can receive forged messages or job replays; worker/data layers still need task-scoped bounds.

### "Separating processes or containers stops unauthorized data reads"

**False.** If a workload holds credentials reaching out-of-scope data, process separation does not stop it from calling APIs with those credentials.

### "A `system`/`bypass` flag in the payload speeds up operations"

**Dangerous.** Emergency privileges require separate identity/approval/audit paths, never caller-asserted payload fields.

### "Two layers check the tenant, so defense in depth is covered"

**Uncertain.** If both trust the same spoofed tenant input, you have common-mode failure; independent evidence and authority sources are required.

### "An HTTP denial guarantees zero side effects"

**False.** Jobs, files, emails, or DB changes can occur before the response. Tests must check system state after denied operations.

## 20. Scenario Exercise: Delegation Chain for a Reporting Platform

A SaaS has two tenants: **Orchid** and **Maple**. Employee An belongs to Orchid with `report:read`; manager Binh also holds `report:export` on certain Orchid reports. User Chi belongs to Maple and can read Maple reports. The platform has:

- Gateway verifies access tokens yet skips `aud` validation on an internal route.
- Report API checks only tenant membership, omitting `report:export`.
- API creates jobs with `tenant_id`, `report_id`, and `run_as_admin` taken from the request body.
- Worker uses one service account reading all tables and managing object storage.
- Data service trusts unauthenticated `X-User` headers.
- Export files are keyed by `report_id` and downloadable via signed URLs valid for 24 hours.
- A support script lets operators replay any job with admin credentials, without tickets or audits.
- On token exchange errors, code falls back to a global API key.

### 20.1. Requirements

1. Diagram the **actor chain** from user to gateway, Report API, queue, worker, data, and storage.
2. Identify **at least eight ways privileges amplify** relative to the initiator's rights.
3. Design policies for `report:read`, `report:export`, and artifact creation/download rights.
4. Propose a **delegation contract** with action/resource/tenant/audience/TTL and trusted authority sources.
5. Propose workload IAM and data-level controls to limit damage if a service is compromised.
6. Write **six negative tests**, one token/policy outage test, and one revocation test while a job is queued.
7. Explain when to use independent-policy system tasks instead of impersonating users.

### 20.2. Solution Guidance

**Escalation points:** wrong-audience tokens accepted; membership treated as export rights; client-asserted tenant/resource; `run_as_admin` exposes escalation path; worker holds broad database/storage admin rights; data service trusts spoofed headers; unscoped artifact keys; signed URLs outlive revocation requirements; unbounded admin support replays; global key fallback on token exchange errors.

**Sample policy:**

~~~text
report:read:
  caller holds valid identity;
  active membership/grant exists on real resource;
  classification and field policy hold.

report:export:
  all resource conditions hold;
  actor holds explicit export right;
  job bounded by report, tenant, fields, audience, and lifetime.

artifact:download:
  caller authorized to receive job file under current policy
  OR valid capability matching action/object/TTL per contract.

Any case missing required evidence: DENY.
~~~

**Sample delegation:** Binh may only request exporting `rpt-Orchid-22` → server-side signed/protected job record carries `actor=Binh`, `action=export`, `tenant=Orchid`, `resource=rpt-Orchid-22`, `fields=permitted`, `audience=export-worker`, short `expires_at`. Worker reads only the exact resource and writes object `job-<id>` in a private zone. Data service verifies caller workload and job context rather than trusting `X-User`. Never hand full user tokens to workers.

| Test | Expected Outcome |
|---|---|
| An has only read yet attempts export | Denied, no job or file created |
| An alters `tenant_id` to Maple | Cannot read/export Maple data |
| An adds `run_as_admin=true` | No privilege elevation |
| Data service receives wrong-audience token | Authority not established |
| Worker calls storage outside job output | IAM denies |
| Support replays job outside ticket | Forbidden, audited |
| Token exchange or policy timeout | Does not fall back to global API key |
| Binh's export right revoked while job queued | Handled per approved reauthorization/snapshot contract |

**Independent system tasks:** if the product must generate scheduled reports for a tenant, the scheduler can hold dedicated workflow permissions. It needs tenant/resource scope, lifetime, audit, and an owner; never abuse a user's identity just to outlive login sessions.

### 20.3. Expected Review Evidence

- Policy matrix with positive/negative cases per action/resource.
- Issuer/audience inventory and credential verification rules.
- Assessment of effective IAM for gateway, API, worker, database, and storage.
- Results for cross-tenant, forged header/job, stale token, TOCTOU, and queue replay tests.
- Verification of zero out-of-scope data or side effects.
- Revocation/rotation plan, audit chain, rollback, and residual risks.

## 21. Pre-Deployment Hierarchical Trust Design Checklist

- [ ] Every hop explicitly identifies caller, actor, and authority source.
- [ ] Business/delegated authority is separated from technical workload privileges.
- [ ] No request silently widens action, resource, tenant, audience, time, or purpose down the stack.
- [ ] Independent system tasks have dedicated policies and actors, never disguised as user delegation.
- [ ] Tokens are verified for issuer, audience, signature, validity, and scope per contract.
- [ ] User credentials or admin keys broader than required are never forwarded.
- [ ] Downstream rights are granted narrowly and solely by trusted authorities.
- [ ] Service-to-service authentication is never confused with user authorization.
- [ ] Self-asserted `X-User`, `X-Tenant`, `is_internal`, or `run_as_admin` are never trusted.
- [ ] Policies distinguish read, export, update, share, delete, and sensitive fields.
- [ ] Tenant ownership and resource scope come from trusted server sources; unguessable IDs do not replace authz.
- [ ] Data queries, DB roles/RLS, and storage permissions are scoped to purpose.
- [ ] Workload identity/IAM holds no control-plane rights unless needed.
- [ ] Queues/jobs enforce trusted producers, scope, TTL, revisions, and tamper-resistant state.
- [ ] Explicit contracts exist for jobs when permissions are revoked or resources change ownership.
- [ ] Idempotency/retry/replay prevent creating out-of-scope side effects.
- [ ] File downloads/capabilities enforce appropriate action, resource, TTL, and revocation policies.
- [ ] Decision and data caches handle expiration/revocation without skipping authz on cache hits.
- [ ] No fallback to root/admin/global keys when policy, token exchange, sandbox, or data scope fails.
- [ ] Support/break-glass/backfill hold separate scopes, approvals, and audits.
- [ ] Tested common-mode failures where multiple layers consume the same spoofed tenant/role.
- [ ] Positive/negative tests cover actor–action–resource–tenant across APIs, queues, data, and downloads.
- [ ] Denial tests verify both responses and DB/queue/storage/notification side effects.
- [ ] Audits capture actor chain and effective privileges without logging secrets/tokens.
- [ ] Outputs, builds, policy revisions, runtime IAM, and residual risks are reviewed prior to deployment.

**Conclusion:** **Privilege attenuation down the stack** does not require every service to sit at a lower OS "rank" than the user. It requires that **a request's authority never quietly amplifies** as it passes through gateways, APIs, services, queues, workers, and data stores. Verify the actor chain, issue narrowly scoped delegations, separate system authority from user authority, apply least privilege to workloads, guard resources at point of use, and fail securely when permissions cannot be determined. Only with cross-layer tests and **effective permission** evidence can a Hierarchical Trust design shrink blast radius and prevent confused deputy flaws before deployment.
