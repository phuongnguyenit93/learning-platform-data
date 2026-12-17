# Linking Principles to Decisions

## Learning Objectives

After this lesson, learners can:

- Distinguish **security principles**, **security objectives/invariants**, **architecture decisions**, **controls**, and **evidence**.
- Explain why claiming "the design follows least privilege" is insufficient for a review without concrete decisions on permissions, data, trust boundaries, and verification methods.
- Construct **bidirectional traceability chains** from principles and risks to decisions, enforcement points, tests, and monitoring; and trace a decision back to its security rationale.
- Compare architectural options based on mandatory protection levels, residual risks, and trade-offs across performance, availability, operations, and evolvability.
- Use a traceability matrix and Architecture Decision Records (ADRs) to approve, conditionally approve, or request revisions to a design prior to implementation.
- Recognize when decisions become stale as new services, queues, caches, partners, data, or permissions are added.

**Module context:** This lesson belongs to the *Design review* chapter of the *Secure Design Principles* module. The module focuses on applying **least privilege, secure defaults, defense in depth, and failing securely**, defining **trust boundaries**, reducing the **attack surface**, and evaluating architectural decisions before implementation. The core skill is not merely reciting principle names, but proving **what each design decision protects, how it protects it, with what evidence, and with what residual risk**.

## 1. Why Must Principles Be Linked to Decisions?

A team may write in its documentation: "The system applies Zero Trust, least privilege, and defense in depth." Yet the design allows every service to read all tables and share an administrative credential. Repeating principle names does not mean the system enforces them.

Conversely, an engineer might propose: "The worker may only write to the current tenant's export prefix" without stating why. That decision might be right, but reviewers struggle to see which invariant it protects, whether the same constraint applies to the file-download API and cache, or whether it can change when switching storage providers.

**Linking principles to decisions** means building a verifiable chain:

1. Principles indicate **design direction**.
2. Objectives and the threat model identify **what must be protected in the real context**.
3. Decisions select the **concrete structure and behavior** of the system.
4. Controls and policies specify **where conditions are enforced**.
5. Testing and observability provide **evidence and drift-detection capability**.
6. Residual risks are **documented, assigned an owner, and tracked**.

A well-reviewed decision does not necessarily have many layers of technology. It needs sufficient assurances commensurate with risk, minimal privileges, and minimal unnecessary complexity.

### 1.1. From Slogans to Answerable Questions

| Vague statement | Design review question to answer |
| --- | --- |
| "The system is secure by default." | When a new resource is created, is the default private or public? If permission config is missing, what does the system do? |
| "We apply least privilege." | Which workload identity can `read`/`write` which objects; how do actual permissions compare to intended ones? |
| "We have defense in depth." | If the gateway is bypassed, which layer at the service or data tier still denies unauthorized access? |
| "The service fails safely." | If the policy engine times out, is a data-deletion action allowed, queued, or denied? |
| "Reduced attack surface." | Which endpoints, ports, secrets, network permissions, or data fields were removed; what is the evidence? |
| "We have auditing." | Who emits which events, can data be forged or deleted, and are the fields sufficient for investigation? |

A question answered with only "yes/no" and no source of evidence is usually insufficient to accept a high-impact decision.

## 2. Distinguishing Five Layers in an Architectural Argument

### 2.1. Principle — Directional Guidance

Security principles are general and apply across many types of systems, for example:

- **Least privilege:** grant only the permissions genuinely required.
- **Secure defaults / fail-safe defaults:** default state does not broaden permissions.
- **Defense in depth:** a single layer failure does not disable all barriers.
- **Complete mediation:** every access within the protection scope must be checked against the appropriate policy; do not check only on the first path and skip all others.
- **Separation of duties:** sensitive tasks require splitting responsibilities or approval conditions when risk demands it.
- **Minimize attack surface:** remove unnecessary access paths, features, permissions, data, and dependencies.
- **Fail securely:** errors in authentication, authorization, or dependencies must not create unauthorized execution paths.
- **Minimize trust:** do not implicitly trust callers, internal networks, headers, queue messages, or vendors.

A principle **does not itself mandate** a specific technology. "Defense in depth" does not automatically require four proxies; "least privilege" does not require splitting into hundreds of services.

### 2.2. Objective and Invariant — What Must Hold True

A **security objective** describes the desired outcome: protecting confidentiality, preventing unauthorized modification, maintaining availability, preserving privacy, or ensuring accountability.

A **security invariant** makes it concrete: a property that must remain true across every permitted execution path and all relevant system states.

Example:

> Tenant A users cannot read Tenant B invoices without explicit authorization, including via synchronous APIs, caches, export workers, or file download URLs.

This invariant enables reviewers to determine "which services, which queries, and which tests must prove it."

### 2.3. Decision — Choosing a Design Direction in Context

An **architecture decision** specifies a choice with long-term consequences or impact on trust boundaries, for example:

- The gateway authenticates public requests; Billing Service **independently evaluates resource-level authorization**.
- The worker does not derive permissions from a self-declared `tenant_id` field in a message; instead, it fetches an approved job record.
- Use a dedicated identity for `export-worker`; restrict it to reading data within the job's scope and writing objects to a controlled location.
- Sensitive schema changes follow an expand–migrate–enforce–contract sequence to preserve safety across mixed versions.

Decisions should explicitly state **the chosen option, rejected options, and why**.

### 2.4. Control — Enforcement Mechanism

Controls are the concrete mechanisms enforcing the decision:

- IAM roles, network policies, workload identities, secret ACLs.
- API middleware, policy engines/PEPs, tenant and resource checks in the data layer.
- Delegated token TTLs, grant scopes, queue ACLs, and job state machines.
- Field-level response projection, signature verification, encryption, or audit storage.

One decision may require multiple controls; one control may support multiple invariants. However, **a control's presence** does not mean **its configuration works properly**.

### 2.5. Evidence — Proof and Monitoring

Evidence should match the type of claim:

- For permissions: test results using the service's real credentials plus negative tests.
- For tenant isolation: query inspections, integration tests using actors from another tenant, and cache/export checks.
- For secure defaults: tests with missing config, newly created resources, fresh deployments, and restarts.
- For failing securely: fault injection when identity/policy/storage is unavailable.
- For auditing: generating events and verifying content, durability, and access controls—not merely logging one line.

Every test has a **scope**; never cite a unit test as system-wide proof if real proxies, IAM, or database permissions have not been tested.

### 2.6. Mapping Table Example

| Layer | Illustration: Multi-tenant order read API |
| --- | --- |
| Principle | Least privilege; complete mediation; defense in depth |
| Invariant | Never return orders outside the actor's tenant/permissions |
| Decision | The order-owning service verifies actor, action, resource, and tenant on every read path |
| Control | Workload auth, policy check, tenant-filtered queries, DTO projection, cache scoping |
| Evidence | Negative tests of User A reading Order B via REST, worker, cache; policy decision audits |
| Residual risk | Stale permissions within a bounded window; missing tests for a legacy import path |
| Owner | Order Service owner and security review accountable lead |

## 3. Bidirectional Traceability Model in Design Reviews

Use a simple graph:

```mermaid
flowchart TD
    R["Risks and business context"] --> P["Security principles"]
    R --> I["Security objectives / invariants"]
    P --> D["Architecture decisions"]
    I --> D
    D --> C["Controls / enforcement points"]
    C --> E["Tests / evidence"]
    C --> M["Telemetry / operating runbook"]
    E --> A["Review / risk acceptance"]
    M --> A
    A -. "Feedback, risk changes" .-> R
```

**Forward traceability** answers: "Which decisions, controls, and evidence did this principle lead to?" For example, the least privilege principle leads to a dedicated worker IAM role, restricted DB grants, and a test verifying the worker cannot read other tables.

**Backward traceability** answers: "Why do we need this decision or control?" For example, a network policy restricting egress prevents a compromised dependency from exfiltrating data; it traces back to data flows, data-leakage risk, minimizing attack surface, and defense in depth.

Both directions matter:

- Forward-only traceability easily overlooks newly added controls whose rationale is unclear.
- Backward-only traceability easily overlooks invariants not yet protected by any decision.
- When the system changes, both directions help detect **stale decisions** or **tests no longer covering new execution paths**.

### 3.1. Relationships to Record Clearly

A simple matrix should contain:

| Field | Meaning |
| --- | --- |
| `PRINCIPLE_ID` | Applied principle with specific interpretation |
| `RISK_ID` or threat scenario | Risk scenario and affected assets |
| `INVARIANT_ID` | Property that must not be broken |
| `DECISION_ID` | Recorded design decision |
| `CONTROL_ID` | Enforcement point, configuration, or component |
| `EVIDENCE_ID` | Test, review, or deployment evidence |
| `OWNER` | Person/team accountable for updates |
| `STATUS` | Proposed, accepted, conditional, superseded, rejected... |

You do not need a complex management tool. You can start with a table in the repository/ADR. What matters is **stable reference IDs, meaningful links, and updates whenever decisions change**.

## 4. Define Context-Appropriate Principles

Before a review, avoid dumping every conceivable principle into a checklist. Choose principles relevant to actual data flows, assets, and actors.

| Principle | Clarifying question | Example decisions it can lead to |
| --- | --- | --- |
| Least privilege | Who truly needs what permissions, on which resources, and for how long? | Dedicated worker identity; narrow token audience; read-only database view |
| Secure defaults | What happens when config/claims/policies are missing? | New resources are private; missing tenant is denied; unapproved features stay off |
| Defense in depth | If one layer is bypassed, which layer still upholds the invariant? | Gateway auth and resource authz at service; RLS where appropriate |
| Fail securely | If dependencies fail, tokens expire, or policy times out, which actions are blocked? | Disallow export when trusted permission decision is missing |
| Minimize attack surface | Can endpoints, permissions, data, dependencies, or ports be removed? | Keep admin routes non-public; egress allowlist only |
| Complete mediation | Do any caches, queues, exports, or admin paths bypass the PEP? | Check permissions on all read and execution paths |
| Separation of duties | Who can both approve and execute or tamper with evidence? | Split approve/deploy permissions; protect audit from editing |
| Protect data by design | What data truly needs to be collected/written/shared? | DTOs include only allowed fields; logs omit secrets |
| Secure evolvability | Does the decision hold during rolling deploys/rollbacks? | Old–new contract tests; do not restore broad permissions |

**Principles can conflict in implementation**, though not necessarily in goal. For example, tight privilege restrictions can make recovery harder; defense in depth can add complexity; adding permission checks to every request impacts latency. Reviews must evaluate trade-offs and agree on resolutions rather than picking a slogan.

## 5. Write Security Invariants Before Selecting Technology

### 5.1. Invariant Phrasing Pattern

A useful template:

> For **[principal/execution path]**, when performing **[action]** on **[resource]**, the system may only **[outcome]** if **[trusted condition]** holds; when missing or invalid, **[safe state]**. This must hold across **[deployment scope and failure modes]**.

Example:

> For all invoice read calls (REST, gRPC, export, background job), the service returns data only when a valid actor or delegated grant has permission on an invoice belonging to the verified tenant; when permissions cannot be verified, the system returns no data; this must hold even when caches and the policy service fail.

**Avoid vague invariants:** "Data is always protected." Also avoid technology-bound phrasing: "Must use authorization library X," because if the library changes, the protection requirement must remain.

### 5.2. Reference Invariant Set

| ID | Invariant | Verification scope |
| --- | --- | --- |
| `INV-01` | Sensitive decisions rely on verified identity/delegation | Gateway, service, async worker |
| `INV-02` | No reads/writes outside granted tenant and permissions | Database, cache, export, search |
| `INV-03` | Workloads hold no permissions beyond task needs | IAM, DB grants, secret ACL, network |
| `INV-04` | If permission check yields no trusted result, sensitive action is disallowed | PDP timeout, token error, stale cache |
| `INV-05` | Secrets never appear in unauthorized channels | Responses, logs, traces, error trackers |
| `INV-06` | Privileged actions have audits traceable to actor and workload | API, queue, worker, audit sink |
| `INV-07` | Mixed old–new versions and rollback paths preserve the above requirements | Migrations, canaries, rollbacks |

This list is illustrative. Invariants require owners, scopes, risk levels, and acceptance criteria tailored to the concrete system.

## 6. What Must a Good Decision Contain?

A useful **Architecture Decision Record (ADR)** is typically shorter than a full design doc, yet sufficient for others to understand why the solution was chosen and what must not be broken when modifying it.

### 6.1. Mandatory Sections in a Security-Oriented ADR

1. **Context:** who the system serves, which assets/data exist, boundaries, and uncertainties.
2. **Problem / decision to make:** which choice must be settled and why it cannot be deferred.
3. **Relevant principles + invariants:** which items actively drive the decision.
4. **Alternatives:** at least the baseline and viable options, with applicability conditions.
5. **Chosen decision:** mechanisms, enforcement points, data flows, permissions, and failure behavior.
6. **Trade-offs:** benefits, costs, dependencies, performance/availability limits, and operability.
7. **Residual risks:** remaining risks; mitigations and owners.
8. **Verification:** negative tests, integration tests, fault injection, and deployment evidence.
9. **Rollout/rollback:** mixed versions, feature flags, stop conditions, and safe recovery paths.
10. **Status and ownership:** proposed/accepted/conditional/superseded, date, and decision-makers per process.

Do not put real secrets, tokens, sensitive internal paths, or unnecessary personal data into ADRs. Review docs may be access-controlled, yet unnecessary sensitive details should still be minimized.

### 6.2. "Decision" Is Not "Implementation Detail"

"Rename function `checkAccess` to `authorize`" is usually not an architectural decision worth recording unless policy semantics change. By contrast, "Only check permissions at the gateway" is a high-impact decision because it creates or removes an authorization boundary for every service behind it.

Changes affecting **trust boundaries, data ownership, identity sources, permission scopes, control enforcement points, credential lifecycles, failure handling, caching, or data export channels** generally merit an ADR or an update to an existing ADR.

## 7. Design Review Process from Context to Approval

### 7.1. Step 1 — Describe the Change and Data-Flow Diagram

Example requirement: move synchronous invoice exports to an asynchronous `Export Worker` to reduce timeouts. Document:

- Which clients call, and where does identity originate?
- Which service creates jobs, which queue receives them, which worker reads them, and which storage holds files?
- Which data is read and exported, including tenant-scoped data?
- Which components belong to other organizations or run with different workload identities?
- Which legacy parts continue running during transition?

Diagram:

```mermaid
flowchart LR
    U["Tenant A User"] --> G["Gateway"]
    G --> A["Export API"]
    A --> J[("Job Store")]
    A --> Q[("Queue")]
    Q --> W["Export Worker"]
    W --> P["Policy"]
    W --> D[("Invoice DB")]
    W --> S[("Object Storage")]
    A --> T["Audit / Telemetry"]
    W --> T
```

Critical boundaries: Internet → gateway, API → queue, queue → worker, worker → database/storage, and services → audit. Never draw only HTTP calls while omitting queues and storage, as those components often introduce new authorization paths.

### 7.2. Step 2 — Identify Assets, Actors, and Threat Scenarios

Assets include invoices, customer data, credentials, exported files, policies, audit logs, and service availability. Actors can be legitimate Tenant A users trying to read B, compromised low-privilege services, unauthorized queue producers, or operators making mistakes.

Instead of writing only "could be attacked," describe:

> If an unauthorized producer can emit a message containing `tenant_id=B` and the worker trusts that field while running with a database account that can read all tenants, a caller can export Tenant B's invoices.

This description identifies the **untrusted source, exploit path, borrowed privilege, and affected asset**.

### 7.3. Step 3 — Select Principles and Invariants to Uphold

Example:

- Least privilege → worker holds only the read and write permissions needed for approved exports.
- Complete mediation → both the job-creating API and executing worker enforce permissions per the chosen model.
- Defense in depth → job record scoping and tenant queries in the database, plus object permission controls.
- Secure defaults / fail securely → jobs missing grants or encountering PDP timeouts do not execute.
- Minimize attack surface → do not expose legacy export endpoints or unintended public object URLs.
- Secure evolvability → all versions/paths active during rollout uphold invariants.

### 7.4. Step 4 — Propose and Compare Alternatives

At minimum, describe the baseline (keep as-is), the proposed option, and one other viable alternative. Do not approve based on "everyone likes it" without understanding differences in permissions, data, and operations.

### 7.5. Step 5 — Define Controls and Verification Methods

For each invariant, state the exact **enforcement** point and negative tests:

- Can an unauthorized caller workload publish or process jobs?
- Can the worker read another tenant's tables or another job's files?
- What happens if user permissions are revoked while a job sits in the queue?
- Can a stale cache or policy failure result in `allow`?
- Do expired file download URLs still work?
- Does audit record the real actor and outcome, or merely copy fields from the message?

### 7.6. Step 6 — Record Decision and Deployment Conditions

A good review outcome may be:

- **Accepted:** sufficient evidence, no blockers affecting mandatory invariants.
- **Accepted with conditions:** deployment permitted only once concrete conditions are completed and verified.
- **Needs revision:** current option contains design flaws that must be fixed.
- **Rejected:** breaks critical invariants or risk cannot be reduced to an acceptable level.
- **Deferred:** insufficient facts to decide; explicitly record missing evidence.

Do not use "accepted with conditions" to bypass an unimplemented mandatory control and then automatically deploy to production without verifying those conditions.

## 8. Option Comparison Example: Where to Check Invoice Export Permissions

The team has three options:

- **A — Check permissions only at the gateway; the worker trusts the message.**
- **B — API checks permissions when creating the job; worker retrieves the job record from a trusted store, checks execution conditions, and queries scoped by tenant/job.**
- **C — Worker receives a short-lived delegated token with specific audience and scope while scoping data by tenant; both API and worker check policies.**

| Criterion | A: Gateway-only | B: Job record | C: Delegated token |
| --- | --- | --- | --- |
| Other callers send forged jobs | Risk of worker trusting message | Mitigated by authoritative job source and queue ACL | Mitigated if token issuer/presenter/scope are verified |
| Permissions revoked after queueing | No clear check point | Can re-check at execution or use bounded grants | Depends on token lifetime and revocation model |
| Tenant scoping | Easily bypassed if worker has broad DB credentials | Job scope + tenant query + storage ACL | Token scope + tenant query + storage ACL |
| Complexity | Superficially low; high risk | Requires job store and consistent state | Requires protocol-compliant token/delegation system |
| Auditability | Hard to prove real actor and execution scope | Verified job state, actor, and scope | Recorded grant/actor, must link to job |
| Behavior on policy failure | Prone to fail-open if undesigned | Can halt/wait when trusted permission missing | Can halt/wait; avoid trusting expired/revoked tokens |
| Operability | Few parts, hard to protect secondary paths | Easy to track jobs/retries if well designed | Strong in delegation-ready environments; more complex identity ops |

**Reasonable conclusion for this example:** Reject A because it breaks enforcement at the point of execution. Either B or C can satisfy the invariants if properly implemented and verified. The choice depends on the identity platform, job duration, revocation requirements, operational capacity, and data model.

A comparison table **does not replace** evidence. Option B can still be unsafe if the job store lets callers arbitrarily modify the tenant, or if the worker uses a broad DB role whose queries omit the tenant predicate.

### 8.1. Mandatory Gates vs. Trade-Off Criteria

Separate two groups:

**Non-negotiable gates:** no cross-tenant access; no skipping permission checks on failure paths; no secret leakage; no caller self-granting permissions; deployment artifacts must follow approved pipelines.

**Trade-off criteria once all gates pass:** cost, latency, SLOs, complexity, scalability, operability, testability, and vendor dependency risk.

Never use a high performance score to compensate for lacking tenant isolation.

## 9. Traceability Matrix for the Invoice Export Example

| Principle | Invariant | Decision | Control/enforcement | Required evidence |
| --- | --- | --- | --- | --- |
| Least privilege | `INV-03` | Dedicated identity for export worker | IAM role reading allowed data; scoped storage writes; restricted egress | Test with worker credentials failing to read/write out-of-scope resources |
| Complete mediation | `INV-01`, `INV-02` | Worker verifies job before processing | Authoritative job record; PEP; tenant/scope query | Tests for forged queue messages, revoked actors, wrong tenants |
| Secure defaults | `INV-04` | Jobs lacking valid grants do not run | State machine transitions to `DENIED`/`WAITING_AUTHORIZATION` | Test jobs with missing/expired grants |
| Defense in depth | `INV-02` | Permission checks at service and restrictions at data layer | API policy + tenant filter + object ACL | Cross-tenant read/export/download tests |
| Minimize attack surface | `INV-05` | No direct public storage; remove old endpoint post-migration | Route inventory; expiring download URLs; ACLs | Endpoint scan and URL access tests |
| Fail securely | `INV-04` | When PDP or identity service fails, do not export | Timeout policy, bounded queue retries | Fault injection and test confirming no object created |
| Accountability | `INV-06` | Audit by job and real actor | Audit events from API/worker, log access controls | Verify actor, scope, outcome, no tokens present |
| Secure evolvability | `INV-07` | Controlled mixed-version support | Versioned job schema, canary, feature flag | Old–new contract tests, rollback drills |

The matrix lets reviewers inspect both sides:

- **Which rows have a principle but no decision/evidence?** Unimplemented requirements likely exist.
- **Which decisions have no invariant/risk?** Could be unnecessary complexity, or lost rationale.
- **Which evidence tests only the happy path?** Fails to prove denied paths and dependency errors.
- **Who updates the matrix when services change?** Without clear ownership, traceability quickly becomes obsolete.

## 10. Full ADR Example: "Worker Must Check Permissions at Execution Time"

Below is a **fictional** decision record. All data and IDs are for learning purposes.

```markdown
# ADR-017: Authorization Checks in Export Worker

- Status: Accepted with conditions
- Date: 2026-12-03
- Owner: Billing Platform
- Reviewers: Security, Data Owner, SRE

## Context
Invoice exports are moving from synchronous HTTP to a queue.
Files contain per-tenant data, and jobs may wait several minutes.
The worker currently connects to the database and object storage.

## Security rationale
- Principles: least privilege, complete mediation,
  defense in depth, secure defaults, fail securely.
- Invariants: INV-01, INV-02, INV-03, INV-04, INV-06.
- Risks: forged producer messages, revoked permissions,
  cross-tenant data, public objects, inaccurate audits.

## Decision
1. API authenticates actor, checks export creation permission, and writes
   the job record in a protected store.
2. Queue messages carry only job_id and correlation metadata;
   metadata does not independently prove authorization.
3. Worker authenticates producer/workload, fetches job record,
   checks status, expiry, and execution permission against policy.
4. Queries include tenant filters and approved scopes.
5. Files reside in storage with policies scoped to tenant/job.
6. Audits distinguish job accepted, started, completed,
   failed/denied; raw payloads/credentials are never logged.
7. If permissions cannot be verified, the job does not run.

## Alternatives
A. Trust gateway result: rejected for bypassing enforcement.
B. Job record and re-authorize: chosen.
C. Short-lived delegated token: feasible, deferred until the
   identity platform supports adequate revocation capabilities.

## Consequences / trade-offs
- Adds job store/state machine, increasing latency during policy checks.
- Reduces risk of worker acting as a confused deputy.
- Requires idempotent retries and handling long-queued jobs.

## Verification required
- Tenant A cannot export Tenant B data.
- Producers outside allowlist cannot create valid jobs.
- Policy timeouts produce no files.
- Stale jobs after actor permission revocation do not bypass policy.
- Object URLs are unreadable by unauthorized actors.
- Audits capture actor, workload, scope, and policy version.

## Rollout and rollback
- Canary by tenant; monitor allow/deny rates and failed exports.
- Cut old routes only after testing both flows.
- Rollback must not restore legacy endpoints lacking authz.

## Residual risk
- Permission revocation and cache sync lag during transition.
- Owner must monitor and close before expanding rollout.
```

This example structure emphasizes that an ADR is not just an **explanatory essay**, but a set of directives linking to code, tests, policies, and release decisions. Real links should point to verifiable documentation or test artifacts accessible to accountable parties, not self-reported `PASSED` labels.

## 11. Checking Principles in Code, Configuration, and Operations

### 11.1. Example PEP in the Data-Owning Service

The snippet below is **TypeScript pseudocode**, not representing a specific framework:

```typescript
type VerifiedContext = {
  actorId: string;
  workloadId: string;
  tenantId: string;
};

async function readInvoice(
  ctx: VerifiedContext,
  invoiceId: string
) {
  // ctx must originate from verified AuthN/Delegation.
  const decision = await policy.authorize({
    actor: ctx.actorId,
    caller: ctx.workloadId,
    action: "invoice:read",
    resource: invoiceId,
    tenant: ctx.tenantId
  });

  if (!decision.valid || !decision.allowed) {
    throw new PublicNotFoundError();
  }

  const invoice = await db.findInvoiceWithinTenant({
    invoiceId,
    tenantId: ctx.tenantId
  });
  if (!invoice) throw new PublicNotFoundError();

  return projectAllowedFields(invoice, decision.allowedFields);
}
```

Linkage to principles:

- **Complete mediation:** `authorize` sits on the read path, not only at the gateway.
- **Least privilege:** decision inputs cover actor, caller, action, resource, and tenant; returned fields follow an allowlist.
- **Defense in depth:** the data-layer query further constrains by tenant.
- **Fail securely:** if `decision.valid` or `allowed` is false, no data is read.
- **Minimize data exposure:** do not return the entire entity and hope the frontend hides fields.

**Limitations of the example:** If `policy.authorize` trusts a client-supplied tenant, or `findInvoiceWithinTenant` uses a database role that bypasses controls and filters incorrectly, invariants can still be violated. Reviewers must examine **data sources, enforcement mechanics, and negative tests**, not just the shape of a function.

### 11.2. Example Deployment-Level Checks

A decision stating "the service does not need administrative rights" should check all of:

- Actual IAM role of the workload in the runtime environment.
- Connectivity to secret stores, control planes, and databases.
- Network ingress/egress.
- Container/host privileges.
- Other service accounts the workload can impersonate.
- Build/deploy pipelines and debugging or break-glass permissions.

If the code does not call administrative APIs yet the credential permits calling them, **excess privilege still exists**. Negative tests must prove the service cannot execute prohibited actions using its real identity.

### 11.3. Design Evidence Is Not Just Screenshots

Diagram images and prose prove **design intent**, not that production enforces everything. Distinguish:

| Evidence type | What it proves | What it does not prove on its own |
| --- | --- | --- |
| DFD/ADR | Intent, boundaries, selection rationale | Actual runtime permissions |
| Reviewed policy-as-code | Intended configuration and described rules | Absence of overlapping policies or bypass paths |
| Unit tests | Logic within mock/test scope | Infrastructure, IAM, network integration |
| Integration tests with test identities | Cross-component behavior in the corresponding environment | Every production path and every failure state |
| Fault injection | Behavior under tested failure modes | Every dependency and every degraded mode |
| Runtime inventory/telemetry | Real observations at collection time | Absence of unmeasured bugs or unused permissions |

## 12. Evaluate Trade-Offs Without Negotiating Core Invariants

### 12.1. Every Decision Creates Benefits and Costs

For example, checking authorization inside Service B increases PDP calls. Optimization paths can include bounded decision caching, local policy distribution, batch authorization, or API design that reduces redundant checks. You should not optimize by **removing authorization checks entirely** in Service B when that path is reachable from multiple sources.

Similarly:

- **Security vs. availability:** systems need safe degraded modes, never auto-permitting sensitive transactions when decisions are missing.
- **Security vs. latency:** controlled caching is viable, but must handle permission revocation and scoping.
- **Defense in depth vs. complexity:** choose independent, verifiable layers; avoid theater layers.
- **Audit vs. privacy:** record enough to investigate, avoid logging raw tokens or unnecessary personal data.
- **Least privilege vs. operability:** use time-bounded emergency elevation instead of permanent admin roles for every service.

### 12.2. Residual Risks Must Be Transparently Recorded

A review may accept residual risk when aligned with policy, such as a defined maximum permission revocation lag with bounded impact. However, you must document:

1. **Concrete scenario:** when does the risk arise, and who can trigger it?
2. **Impact and likelihood:** based on stated data/assumptions.
3. **Existing controls:** which verified measures limit impact?
4. **Acceptance conditions:** expiration, tenant scope, data types, and owner.
5. **Re-evaluation triggers:** anomalous behavior detected, new permissions, policy changes, new vendors.
6. **Decision authority:** who is authorized to accept exceptions per organizational process.

A line saying "risk accepted" without an owner, expiration, or boundaries is not a governable security decision.

## 13. Testing and Evaluating Security Invariants Before Release

### 13.1. Build Tests per Decision

| Decision | Positive test | Negative test or fault injection | Post-release monitoring/control |
| --- | --- | --- | --- |
| Worker exports only per tenant | Actor A legitimately exports Invoice A | Actor A requests Invoice B, forged tenant message | Audit exports by actor/tenant, anomaly alerts |
| Audience-scoped token exchange | Service B accepts matching token | Token meant for A sent to B | Alert on wrong issuer/audience tokens |
| Permission-scoped cache | Cache hit matches actor/scope | Revoked permissions or cross-tenant cache access | Monitor stale decisions and cache invalidation |
| Policy error does not fail open | Valid permission, PDP available | PDP timeout/invalid response | Alert on unavailable policy and halted actions |
| Storage is non-public | Authorized user downloads file | Expired URL, different user attempts download | Monitor ACL changes, object access denied |
| Secrets stay out of telemetry | Logs contain needed correlation IDs | Use canary token in error paths to test log output | DLP/redaction monitoring, log access permissions |
| Separated deploy approvals | Approved pipeline deploys valid artifact | Low-privilege builder tries granting itself deploy admin | Audit release permissions and policy changes |

Testing "HTTP 403" alone does not guarantee data is unexposed: leaks can occur via bodies, caches, object URLs, headers, or error messages. Tests must verify data scoping and relevant indirect paths.

### 13.2. Property-Based Testing Instead of a Few Hardcoded IDs

Example of a relationship that must always hold:

> For the same verified actor, changing client-supplied `X-Tenant-ID` or `baggage: role=admin` values must never allow the actor to read another tenant's invoices.

Pseudocode:

```typescript
for (const attackerTenant of generatedTenantIds) {
  const result = await invoiceApi.read({
    token: validTenantAToken,
    invoiceId: privateInvoiceFromTenantB,
    headers: {
      "x-tenant-id": attackerTenant,
      "baggage": "role=admin"
    }
  });

  assert(result.status === 403 || result.status === 404);
  assert(!responseContainsTenantBData(result));
}
```

If policy requires hiding resource existence, compare response bodies, headers, redirects, and related observable channels; `403` or `404` in the example is purely a policy-specific choice.

### 13.3. Test Transition States

Designs must examine:

- New Service A calling old Service B.
- Old jobs in the queue processed by a new worker.
- Revoked permissions while caches still hold prior decisions.
- New schema while old replicas still write data.
- A legacy endpoint remaining public during canary rollout.
- Code rollback to a prior version after a new policy takes effect.

If an invariant holds only after every component finishes upgrading, **the deployment process may be unsafe**. ADRs must document compatibility conditions and rollback/roll-forward scenarios.

## 14. Who Participates in Reviews and Who Is Accountable?

A high-quality review needs diverse perspectives without turning into an endless meeting:

| Role | Primary responsibility |
| --- | --- |
| **Decision owner / Tech lead** | Describes context, options, rationale, trade-offs, and change plan |
| **Service/data owner** | Confirms data, tenants, business flows, and access permissions |
| **Security reviewer** | Identifies risks, invariants, bypass paths, and security evidence |
| **Platform/SRE** | Confirms IAM, network, secrets, deployment, telemetry, and recovery |
| **Privacy/compliance when relevant** | Verifies processing purpose, data classification, sharing, and lifecycle |
| **Appropriate approver** | Makes acceptance/conditional decisions and owns risk per authority |

Not every minor change requires all roles. Define **review thresholds by impact scope**: changing auth models, data classification, production permissions, trust boundaries, or external services warrants deeper review than low-risk UI tweaks.

### 14.1. Reviews Can Disagree and Remain Productive

When product teams prioritize speed and security teams want strict controls:

- First align on mandatory invariants rather than immediately debating tool names.
- Compare options meeting the invariants, stating exact latency/cost/ops impacts.
- Separate **what needs experimentation** from **what must never be violated**.
- If risk remains, assign an authorized acceptor, remediation deadline, and control signals.
- Document the final decision so others can re-evaluate it when context changes.

"Security disagrees because it's insecure" is too vague. Specify: "Option A lets the worker trust `tenant_id` from the message and use credentials reading all tenants, violating INV-02; we recommend an authoritative job record and tenant-scoped queries."

## 15. Maintain Traceability as the System Evolves

A decision correct today can become wrong after adding features.

For example, an initial ADR states "Billing Service is only called from the Gateway." Six months later, the team adds a background worker calling Billing directly. If the ADR and tests are not updated, gateway-only controls no longer cover all paths.

### 15.1. Triggers Requiring Re-Review

- Adding new services, endpoints, queues, caches, or admin routes.
- Changing identity sources, IAM, token audiences, policies, or database permissions.
- Integrating new vendors, SDKs, analytics, AI services, or storage providers.
- Changing data classification, processing purpose, tenant models, or user groups.
- Discovering incidents, vulnerabilities, excess privileges, data leaks, or audit failures.
- Schema migrations, rolling deployments, rollbacks, or decommissioning legacy paths.
- Changes in compliance requirements or organizational risk criteria.

### 15.2. Managing Drift Between Design and Reality

**Design drift** occurs when the live system no longer matches the approved decision. For instance, an ADR states "Service has no permission to delete objects," yet a new role grants wildcard rights; or an ADR states "do not log PII," yet a new SDK ships request bodies to an error tracker.

A workflow can include:

1. Every major decision has an ID and owner.
2. CI or change-request reviews link policy/schema/API changes to relevant decision IDs.
3. Negative tests and policy-as-code tests run when configurations change.
4. Runtime inventories are compared against expected permission scopes.
5. Alerts trigger on anomalous permissions, new routes, or telemetry containing sensitive data.
6. Old ADRs are marked `superseded` when replaced; historical rationale is preserved for investigations.

Do not force every small change to create a brand-new ADR. Update existing ADRs or append addenda, provided traceability and decision history remain intact.

## 16. Common Anti-Patterns When Linking Principles to Decisions

### 16.1. Principle Washing

**Symptom:** every design section repeats "least privilege/zero trust" with no permission matrix, enforcement points, or tests.

**Fix:** require at least one concrete decision and one piece of evidence for each declared critical principle; never substitute principle names for answers.

### 16.2. Tool-Driven Design

**Symptom:** "We use a service mesh so security is handled," "We use RLS so we don't need authz," "We use JWTs so identity is secure."

**Fix:** check invariants first. A service mesh verifies workload identity but does not automatically enforce business permissions; RLS can be bypassed by roles/configuration; JWTs require verifying issuer, audience, expiry, signature, and policy.

### 16.3. Gateway-Only Authorization

**Symptom:** downstream services blindly trust `X-User-ID`, `X-Tenant-ID`, `X-Role` headers sent by upstream services. Workers skip re-checking because the job "already passed the API."

**Fix:** verify delegation source and scope, place PEPs at execution points with full resource data, constrain queries, and fail safely.

### 16.4. Evidence-Free Checklists

**Symptom:** rows of boxes ticked "pass" with no test cases, environments, configs, or accountable owners.

**Fix:** every critical control has **concrete evidence, date, version, scope, and owner**; distinguish design intent from deployed configuration.

### 16.5. Flawed Risk Trade-Off Scoring

**Symptom:** an option skipping authz still wins because its latency is lower and its weighted average score is higher.

**Fix:** enforce **mandatory invariants/gates** first; compare cost/performance only among options that satisfy the gates.

### 16.6. Invariants Hold While Implementations Change Unreviewed

**Symptom:** adding a queue, cache, or CDN while running only old API tests; concluding "no business logic changed so no security review is needed."

**Fix:** review all affected trust boundaries, update the decision–control–evidence mapping, and test mixed-version and rollback paths.

## 17. Practice Exercise: Review a Report Download Feature

A multi-tenant SaaS system adds scheduled report exports. Proposed architecture:

- `Report API` authenticates users via the Gateway.
- The API writes a message containing `tenant_id`, `report_id`, `actor_id`, and `scope=all`.
- `Report Worker` uses DB credentials reading all tenants and pushes files to a shared bucket.
- Files are downloaded using URLs with long-lived access tokens; read permissions are checked only at file creation time.
- To reduce latency, the worker skips calling the policy service when processing jobs.
- If the policy engine errors during job creation, the API allows it "temporarily" so scheduled runs are not missed.
- Logs store entire messages and download URLs to aid debugging.

### 17.1. Tasks

1. List at least four affected **security principles** and state the corresponding invariants.
2. Draw the critical trust boundaries, including the exported file retrieval path.
3. Point out three decisions risking invariant violation and their consequences.
4. Propose at least two alternative options and analyze their trade-offs.
5. Build a **principle → decision → control → evidence** matrix.
6. Define the **negative tests** and fault injections required to pass before approval.
7. Write a review outcome: accept, conditional, needs revision, or reject, with rationale.

### 17.2. Reference Analysis Guide

**Principles:** least privilege (worker lacks unbounded rights); complete mediation (permissions checked on all paths); secure defaults/fail securely (missing policy never grants permissions); defense in depth (tenant queries and storage scoping); data minimization (never log URLs/tokens); secure evolvability (queued jobs and revoked permissions).

**Invariants:**

- Never export reports outside the authorized tenant or actor/grant scope.
- Never create or execute jobs without a trusted policy-backed authorization source.
- Download URLs never grant file access beyond permitted lifetime/scope.
- Tokens and sensitive data never appear in support logs/traces.

**Boundaries:** user → Gateway → Report API; API → queue; queue → worker; worker → DB/storage; downloader → storage or download gateway; each boundary has its own identity source, access policy, and anti-spoofing mechanisms.

**Options:** Use an authoritative job record with concrete scope where the worker authenticates and re-checks permissions at execution time; or short-lived delegated grants with clear audience/scope/expiry where the worker validates grants and tenant queries. Both still require storage permissions, auditing, and error-state conditions. Reject trusting self-declared `scope=all` messages.

**Tests:** Actor A requesting Tenant B data, forged producer, expired/canceled jobs, permissions revoked in queue, shared download tokens, direct storage object access, policy timeout, stale cache, message replay, logs containing URLs/tokens, and old/new mixed versions.

**Conclusion:** the initial design should receive `Needs revision` because failing open on policy and overly broad worker/storage permissions violate mandatory invariants. Reconsider for approval only after fixing these issues with corresponding test evidence.

## 18. Ready-to-Use Design Review Checklist

- [ ] Changes, assets, data, and potentially abusive actors are described.
- [ ] All trust boundaries are drawn, including caches, queues, workers, storage, vendors, and admin paths.
- [ ] Relevant principles are listed with concrete interpretations for this system.
- [ ] Security invariants are written in testable form, including scope and exceptions.
- [ ] Each critical invariant has at least one specified decision and enforcement point.
- [ ] Each critical decision documents rationale, alternatives, and trade-offs.
- [ ] Workload identities are distinguished from end-user permissions/delegated grants.
- [ ] Least privilege is checked across API, IAM, DB, network, secrets, storage, and CI/CD where relevant.
- [ ] Behavior under missing identity, invalid tokens, policy timeouts, dependency failures, and inconsistent data is safe.
- [ ] No bypass paths exist via caches, queues, exports, admin APIs, or legacy routes.
- [ ] Defense in depth uses genuinely independent or complementary layers, not repeating the same assumption.
- [ ] Negative tests, integration tests, and fault injection match the risk scope.
- [ ] Deployment/runtime evidence exists, not merely diagrams or mocked unit tests.
- [ ] Rollout/canary, mixed versions, and rollback preserve current invariants.
- [ ] Audit/telemetry suffice for investigation without exposing secrets or out-of-scope data.
- [ ] Residual risks have clear owners, review deadlines, and acceptance authority.
- [ ] ADRs or decision tables link to policies/tests/runbooks, with status and update owners.
- [ ] Mandatory release conditions are verified before production; an empty checklist is not approval.

## 19. Conclusion

**Linking principles to decisions** transforms secure design values into **traceable and verifiable** architectural arguments. Principles provide direction, security invariants state what must always hold true, decisions choose how to achieve it, controls place barriers, and evidence confirms those barriers work under tested conditions. Missing any link makes it easy for teams to mistake good intentions for implemented assurances.

A useful design review does not merely ask "do you apply least privilege?", but asks "which permissions were narrowed, where, for which actors/resources, under which failure states, and which test results prove it?". When these questions are answered consistently from trust boundaries through rollout and operations, teams can swap technologies, add services, and optimize performance while keeping the invariants of *Secure Design Principles* intact.
