# Threat Model Review: Reviewing Threat Models for Authorization Systems

## Learning Objectives

After this lesson, you will be able to:

1. Explain what a **threat model review** is, when it must be conducted, and how it differs from penetration testing, permission audits, or merely drawing architecture diagrams.
2. Review a threat model across **assets to protect, data flows, trust boundaries, actor goals, and security assumptions**.
3. Apply **STRIDE** and abuse cases to uncover authorization risks across **subject, action, resource, and context**—covering RBAC, ABAC, ACLs, tenants, and server-side enforcement.
4. Evaluate mitigation quality, evidence confidence, residual risk, and remediation accountability.
5. Turn review outcomes into **testable control requirements**, document findings, and define re-review triggers.

## 1. What is a threat model review?

In the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module, authentication verifies **who** is sending a request; authorization decides whether a **subject** may perform an **action** on a **resource** within a specific **context**. Someone who successfully signed in may still be forbidden from exporting another tenant's data or self-assigning an admin role.

**Threat modeling** is the process of describing the system, assets, trust boundaries, plausible abuse scenarios, and how to control them. A **threat model review** is the activity of **examining the quality and accuracy of that model**, checking it against the design and how the system actually operates.

A thorough review answers:

- **Is the system modeled accurately?** Were any APIs, service accounts, workers, exports, tokens, caches, message queues, or data-access paths omitted?
- **Are assets and boundaries complete?** For example, tenant-isolated customer data, role-grant permissions, and policies are all assets to protect.
- **Have significant abuse paths been identified?** Especially over-privileged access, IDOR/BOLA, privilege escalation, and cross-tenant access.
- **Are controls real and placed at the right points?** "The API authenticates users" does not prove server-side authorization on the exact resource.
- **How is residual risk governed?** Are evidence, owners, priorities, due dates, and properly authorized risk acceptors documented?

| Activity | Purpose | Typical output |
|---|---|---|
| Initial threat modeling | Build a picture of assets, flows, threats, and assumptions | Model/DFD, abuse cases, control list |
| **Threat model review** | Verify the model is accurate, complete, still current, and controls are provable | Identified gaps, verification questions, review decision |
| Security code review | Inspect concrete implementation | Code bugs, missing conditions, fix proposals |
| Penetration/security testing | Exercise policy-violating behaviors within authorized scope | Empirical results, PASS/FAIL evidence |
| Access/audit review | Reconcile permissions, policies, and historical decisions | Excess privileges, drift, remediation records |

A threat model review may conclude **insufficient evidence** without necessarily discovering an exploitable bug. Conversely, having a STRIDE table or polished diagram does not prove the model covers critical risks.

## 2. When is a review needed?

Reviews should occur **before deploying** a system or a change affecting permission boundaries, and be repeated whenever architecture or threats shift significantly. Triggers include:

- Adding endpoints, privileged actions, or data-export flows.
- Introducing new RBAC/ABAC models, altering role inheritance, direct grants, or object-sharing policies.
- Enabling multi-tenancy, transferring resources between tenants, or adding cross-tenant support exceptions.
- Changing sessions, tokens, impersonation, service accounts, workers, or inter-service delegation.
- Moving permission checks to a central gateway/PDP, upgrading policy engines, or adding decision caches.
- Adding external integrations, background jobs, event consumers, or admin/debug paths.
- Discovering vulnerabilities, incidents, data-regulation changes, or test results contradicting old assumptions.

Periodic cadences (e.g., quarterly or before major releases) should be set by the organization based on risk; no single interval fits every system. Change-driven reviews prevent models marked "passed" on older versions from diverging from current runtime behavior.

## 3. Inputs required before a review

Rather than reading a single diagram, reviewers should request inputs describing **protection surfaces and decision points**:

| Input | What to clarify | Why it matters |
|---|---|---|
| Architecture and data flows | Client, API, gateway, PDP/PEP, DB, queue, worker, third parties | Exposes paths bypassing authorization |
| Asset inventory | Customer data, secrets, policies, roles/grants, audit logs, export artifacts | Clarifies what needs protection and impact levels |
| Principal inventory | Users, admins, service accounts, OAuth clients, jobs, support agents | Ensures no requesting or executing subject is missed |
| Action & resource catalog | `read`, `update`, `delete`, `export`, `role.assign` per object | Avoids overly coarse roles missing sensitive actions |
| Authorization model | RBAC, ABAC, ACL/ownership, tenant scope, policy version | Explains actual granting conditions |
| Trust & data ownership | Authoritative sources for user ID, role, tenant, owner, status | Identifies attributes untrustworthy from clients |
| Operational behavior | Tokens/sessions, caches, revocations, fail policy, rollouts, downtime | Catches stale decisions or fail-open risks |
| Control evidence | Code/diagrams of enforcement points, tests, logs/traces, change approvals | Prevents marking "controlled" on verbal claims alone |

**Assets to protect** extend beyond raw data. They include role-grant authority, policy edits, secret keys, token-signing capabilities, audit-log integrity, and tenant boundaries. Even if an attacker cannot read data directly, altering ACLs or policies remains a severe risk.

### Writing verifiable assumptions

Instead of "all APIs enforce authentication," write testable assumptions:

> "All `invoice.export` endpoints, including internal worker calls, resolve tenant from the server-side invoice record; check initiator membership and scope; deny when facts are missing; and create no export file prior to an ALLOW decision."

Reviewers can request the endpoint inventory, PEP code, and matching tests. Without evidence, record `UNVERIFIED` rather than treating an assumption as an operational control.

## 4. Step 1: Review scope, assets, and data flows

Example model for a multi-tenant invoicing SaaS:

```mermaid
flowchart LR
  C["Browser / mobile (untrusted)"] -->|Token + request| API["Billing API / PEP"]
  API -->|Decision request| PDP["PDP / policy engine"]
  PDP -->|Role, membership, ACL| IAM["IAM / grants"]
  PDP -->|Tenant, owner, status| DB["Invoice DB"]
  API -->|Authorized read/write| DB
  API -->|Authorized enqueue| Q["Export queue"]
  Q --> WORKER["Export worker / PEP"]
  WORKER -->|Recheck authorization| PDP
  WORKER -->|Read invoice| DB
  WORKER -->|Write export| OBJ["Object storage"]
  API --> AUDIT["Audit events"]
  WORKER --> AUDIT
  ADMIN["Admin / support portal"] --> API
```

This is a **minimal** diagram for asking authorization questions; real systems may include gateways, CDNs, caches, other services, or support channels. Reviewers must mark **trust boundaries** wherever data crosses from one control domain to another:

1. **Client → API:** client-asserted roles, tenants, owners, or permissions are not authoritative facts.
2. **API → PDP/PIP:** the PDP requires authoritative resources, tenants, and fresh attributes; avoid stale facts or wrong objects.
3. **Tenant A ↔ Tenant B:** membership in A grants no access to B, even when role names match.
4. **API → queue → worker:** workers often hold broader credentials than users; bind the initiator and operational scope.
5. **Service → storage/export:** service-account bucket read access does not authorize callers to download files.
6. **Policy/cache → enforcement:** stale caches or policy versions must never resurrect expired privileges.

An **effective review question** is: "If a user guesses another tenant's invoice ID and calls the export API directly, which boundary checks rights on that ID? Inside which service? Before or after the worker writes the file?" Answers must rely on traced flows and evidence; saying "we use JWTs" does not answer it.

### Trust scopes and flows omitted from diagrams

Commonly omitted paths include:

- GraphQL resolvers, batch APIs, admin endpoints, or webhooks.
- Async tasks, cron jobs, message consumers, retries, and dead-letter replays.
- Pre-generated exports, signed URLs, CDN caches, temp files, and backups.
- Service-to-service calls with dedicated credentials, data-store access via migrations or support scripts.
- Re-authentication, tenant switching, session revocation, impersonation, SSO, and refresh tokens.

Reviewers should cross-check the architecture against the **current entry/exit point catalog**; every single helper function need not be drawn, yet no privileged or data-heavy path may be omitted.

## 5. Step 2: Review threats using STRIDE and abuse cases

STRIDE organizes questions across six threat categories rather than serving as a self-sufficient checklist. For authorization:

| Category | Review question | Example discrepancy |
|---|---|---|
| **S – Spoofing** | Are principals, token issuers/audiences, and service identities verified? | Service trusts `user_id` from client header |
| **T – Tampering** | Who can modify roles, ACLs, tenants/owners, grants, policies, or job payloads? | Member alters `is_admin` field |
| **R – Repudiation** | Can who granted rights, who approved, and enforcement outcomes be linked? | Unable to trace who granted elevated privileges |
| **I – Information disclosure** | Can unauthorized resources be read/exported, including via caches/links? | IDOR/BOLA exposes another tenant's invoices |
| **D – Denial of service** | Can PDP/PIP failures cause fail-open or corrupted permissions? | PDP times out and API defaults to ALLOW |
| **E – Elevation of privilege** | Is there a low-privilege → grant/role/owner edit → sensitive action chain? | Project member becomes tenant admin |

**Abuse cases** describe unauthorized goals with clear preconditions. Example:

> "A user holding `billing.viewer` in tenant A attempts `invoice.export` on a tenant B resource, both via direct API and export jobs. The system must reject both paths, create no artifacts, and mint no download URLs."

This is a **threat hypothesis for testing**, not proof that the current system is vulnerable. Inspect every edge, policy version, and concrete fact before confirming.

### Three authorization flaw classes to prioritize

- **BOLA/IDOR (object-level permissions):** authenticated callers access another user's object ID because the API checks only a generic role.
- **Broken function-level authorization:** regular users call data-export, role-grant, or policy-edit endpoints meant solely for higher privileges.
- **Privilege escalation via combined rights:** an action editing groups/ACLs/owners lets a user create rights for another action, or a broadly privileged service is abused as a proxy.

In multi-tenant systems, add: "At each step of the abuse case, do the tenant scopes of actor, role/grant, and resource still align?" Holding an admin role in tenant A **does not prove** admin authority in tenant B.

## 6. Step 3: Review controls for each threat

Every threat modeling finding should pair with one or more **security controls** and verification evidence. The table below lists authorization-specific checks:

| Issue to review | Expected control | How to verify |
|---|---|---|
| Authenticated yet unauthorized | PEP checks action/resource/context, default deny | API test as unprivileged user; zero side effects |
| Overly broad roles or unauthorized grants | Distinct `role.assign` by target role/scope; delegation bounds | Regular member cannot self-grant admin; valid admin still grants properly |
| Missing object-level permissions | Verify ownership/ACL/relationships on authoritative resource | Swap object ID, assert DENY/404 |
| Cross-tenant | Tenant from DB and authoritative membership across all steps | Tenant A user cannot read/edit/export tenant B |
| Spoofed ABAC facts | Attributes from server/PIP; check source, version, timestamp | Client altering department/owner has no effect on grants |
| Stale tokens/sessions | Revocation/permission freshness per contract | Tokens issued pre-revocation blocked on schedule |
| Stale decision cache | Invalidation, version binding, proper TTL | Warm ALLOW → revoke → test every replica |
| Privileged job acting for user | Worker checks initiator, action, resource, scope at execution | Unauthorized enqueued job creates no export |
| Policy error or unavailable | Explicit fail policy; sensitive actions never auto-ALLOW | Simulate PDP timeout / missing attributes |
| API executes before checking | Authorize before side effects; check at commit when needed | Tests inspect DB/files/jobs, not only HTTP status |
| Missing audit evidence | Decisions and enforcement carry request ID, policy version | Reconcile audit events with API/worker behavior |

**Inspecting control placement** matters as much as inspecting the control itself. For example, gateway middleware checking `invoice.read` does not cover an `invoice.export` workflow executed by a worker. Specify exactly which service/handler or PEP enforces the block and which facts it evaluates.

### Distinguishing effective controls from paper controls

Verification status should be recorded explicitly:

- **DESIGNED:** design or policy exists, without implementation evidence.
- **IMPLEMENTED:** code/config and enforcement points exist, without full behavioral proof.
- **VERIFIED:** tests and evidence match the reviewed version and scope.
- **PARTIALLY_VERIFIED:** only a subset of endpoints, tenants, or replicas were tested.
- **FAILED:** evidence shows the control does not block the scenario.

Avoid conflating "added middleware" with "blocked unauthorized requests." Reviews must verify **final outcomes**, including HTTP responses, returned contents, and side effects in DBs, queues, or storage.

## 7. Step 4: Challenge the model with conditional attack paths

A valuable model captures **initial state**, **action sequences**, and **resulting permission state after each step**. Do not merely write "Privilege escalation: High" without explaining how a low-privilege principal reaches a sensitive goal.

Example review scenario: user `analyst-7` in tenant A can edit collaborators in project P. Only tenant admins may grant `tenant_admin`. The API exposes a shared endpoint to invite project members and assign tenant memberships. Reviewers must check whether `project.member.manage` can be used to **assign tenant-level roles**.

```mermaid
flowchart TD
    A["S0: analyst-7 can manage collaborators on project P"] --> B["S1: sends membership request with scope=tenant"]
    B --> C{"Does PEP check role.assign + scope + requestedRole?"}
    C -->|Yes, properly DENY| D["Escalation path blocked"]
    C -->|No / overly broad check| E["S2: unauthorized tenant_admin granted"]
    E --> F{"Does new role take effect?"}
    F -->|Yes| G["S3: tenant A administrative actions"]
    F -->|No| H["Stops: path conditions unmet"]
    G --> I["Impact: privilege escalation against policy"]
```

The diagram above is a **hypothesis**, not confirmation of an existing bug. Reviewers must verify each condition:

1. Can the user actually call the endpoint?
2. Does the server obtain scope, target role, and actor tenant from authoritative sources?
3. Does policy require permission to **assign that specific role**, or check only "can invite members"?
4. Are independent approvals or anti-self-grant rules enforced?
5. Does the transaction persist the grant? Is it audited? Does the PDP honor the new grant?
6. Under the new role, do admin APIs check current tenant and action before executing?

If one step blocks reliably, record the path as **BLOCKED within tested scope**. Do not infer all escalation paths are safe; check jobs, alternate APIs, direct grants, and inherited roles.

### Distinguishing vertical, horizontal, and cross-tenant paths

| Path type | Initial state | Unauthorized goal | Key boundary |
|---|---|---|---|
| Vertical escalation | Member manages project | Become tenant admin, alter policies | Role-grant rights and approvals |
| Horizontal escalation | Viewer reads invoice A | Read invoice B in same tenant without ACL | Object ID/owner/ACL |
| Cross-tenant | Tenant A admin | Export tenant B invoice | Tenant membership and per-resource scope |
| Confused deputy | User enqueues routine task | Broad-privilege worker exports sensitive report | Propagating user permission context to worker |
| Temporal | User held rights pre-revoke | Continue action post-revocation | Cache/token/session/policy version |

Reviewers should prioritize **state-transition steps**: creating roles, editing ACLs, transferring owners, switching tenants, triggering jobs, minting scoped tokens, and altering policy rules. These transitions can unlock whole families of paths if lacking PEPs.

## 8. Step 5: Assess risk, evidence, and review conclusions

A long list of generic warnings dilutes focus. Reviewers must assess **likelihood and impact** from concrete conditions while grading evidence confidence.

| Factor | Practical question |
|---|---|
| Starting point | Requires regular user, admin, service account, or unauthenticated request? |
| Degree of control | Does the actor control IDs, attributes, roles, tenants, job payloads, or policies? |
| Dependencies | Requires approvals, another user's interaction, rare races, or infra failures? |
| Impact | Confidentiality, integrity, availability loss, role escalation, or tenant boundary breach? |
| Blast radius | Single object, single tenant, multiple tenants, or entire platform? |
| Persistence | Persistent privileges, stale tokens/caches, public paths, or single session? |
| Detectability | Do logs capture policy version, request, enforcement, and side effects? |
| Compensating controls | Are independent, verified choke points actually present? |

For instance, an everyday API allowing cross-tenant customer data reads warrants high priority, whereas a minor logging gap restricted to a small staging context may be lower priority. Severity must follow organizational risk criteria; **never automatically treat every threat hypothesis as a confirmed incident**.

### Finding conclusion statuses

- `HYPOTHESIS`: suspicious path, conditions not yet fully proven.
- `CONFIRMED`: conditions and behavior proven with evidence within authorized scope.
- `BLOCKED`: control tested and shown to block the described path.
- `INCONCLUSIVE`: insufficient data, logs, test access, or coverage to conclude.
- `MITIGATED`: remediation implemented and re-tested successfully.
- `ACCEPTED_RISK`: authorized owner accepts residual risk with rationale, scope, and review deadline; does not mean the defect is fixed.

Separate **vulnerability status** from **work-item status**. A finding can be verified (`CONFIRMED`), undergoing work (`IN_PROGRESS`), and later `MITIGATED` after deployment and re-testing. Never mark "closed" simply because a ticket moved columns.

### Sample risk register

| ID | Threat | Evidence / limits | Risk | Owner | Controls and closure criteria |
|---|---|---|---|---|---|
| TM-01 | User A reads tenant B object | REST API tests DENY; export worker untested | INCONCLUSIVE, high potential impact | Billing | Test worker and confirm zero file creation |
| TM-02 | Member self-grants tenant admin | Code checks target role; tests confirm grants unchanged | BLOCKED for tested endpoint | IAM | Maintain regression tests and audits |
| TM-03 | PDP error causes API default ALLOW | Fault-injection test shows API returns data | CONFIRMED, high priority | Platform | Fix fail policy; check API/worker and side effects |
| TM-04 | Old JWT keeps scope post-revoke | No effective cutoff SLA defined | HYPOTHESIS | Identity | Agree on revocation contract; test old tokens across replicas |

Rows are **illustrative scenarios**, not reflections of a live system. Where critical evidence is missing, explicitly record "unverified" rather than marking PASS.

## 9. Step 6: Turn the review into concrete tests

Review outcomes must yield observable assertions. An authorization test suite needs both **unauthorized** and **authorized** callers to prevent "fixes" that simply reject everyone.

| ID | Scenario | Expectation at PEP and data layer |
|---|---|---|
| TR-01 | Tenant A user reads authorized tenant A invoice | ALLOW, receives exact permitted data |
| TR-02 | Same user reads tenant B invoice | DENY/404; returns zero B data |
| TR-03 | Viewer calls `invoice.export` | DENY; creates no export file |
| TR-04 | Admin A tries changing tenant B user's role | DENY; B's membership unchanged |
| TR-05 | Project member self-grants `tenant_admin` | DENY; no new grant persisted |
| TR-06 | Client spoofs `department=finance` in request | Decision uses server attributes, zero privilege increase |
| TR-07 | User shared on doc A, not shared on doc B | ALLOW for A, DENY for B |
| TR-08 | Unexpired access token used after contracted session revoke | Rejected past effective cutoff |
| TR-09 | Warm `ALLOW` cache, role/ACL revoked | All replicas DENY on schedule |
| TR-10 | Export job queued, user loses rights before worker runs | Worker rechecks per contract; creates no unauthorized file |
| TR-11 | PDP/PIP timeout or missing attribute | Never auto-ALLOW; obeys defined fail policy |
| TR-12 | Endpoint returns 403 after writing to DB | FAIL; zero side effects permitted on denial |
| TR-13 | Policy v2 tightens rules while one replica runs v1 | Detect stale revision and prevent ALLOW beyond effective window |
| TR-14 | Valid admin grants role in same tenant with approval | ALLOW; logs actor, scope, approver, change ID |

**Illustrative** TypeScript/Vitest example. `fixture`, `api`, and `db` are test-harness adapters rather than a prebuilt library:

```ts
import { expect, it } from "vitest";

it("does not export invoices across tenants via job", async () => {
  const { viewerA, invoiceB } = await fixture.crossTenantScenario();

  const response = await api.requestInvoiceExport({
    actor: viewerA,
    invoiceId: invoiceB.id
  });

  // API may return 404 to hide invoice existence.
  expect([403, 404]).toContain(response.status);

  // Assert side effects never occur, even after worker execution.
  await fixture.drainExportQueue();
  expect(await db.exportArtifactForRequest(response.requestId)).toBeNull();
  expect(await db.exportJobForRequest(response.requestId)).toBeNull();
});

it("authorized user can still export their own tenant's invoice", async () => {
  const { exporterA, invoiceA } = await fixture.sameTenantExporter();
  const response = await api.requestInvoiceExport({
    actor: exporterA,
    invoiceId: invoiceA.id
  });

  expect(response.status).toBe(202);
  await fixture.drainExportQueue();
  expect(await db.exportArtifactForRequest(response.requestId)).not.toBeNull();
});
```

Fixtures must configure exact roles, tenants, ACLs, invoice states, and job data; if export also depends on ABAC, the positive control must satisfy those attributes. Exact HTTP statuses or async semantics must match your real API contract; this code illustrates **translating threats into assertions**.

### Evaluating test evidence

For each reviewed threat, collect at minimum:

- `test_id`, API/policy versions, role/grant/ACL states, and actor/resource tenants.
- Execution path: endpoint, worker, queue, gateway, or internal service.
- Expected decision and HTTP outcome, response body, `request_id`, PEP/PDP logs.
- Side-effect evidence: records, role grants, export files, jobs created or absent.
- Permission-change timestamps and effective cutoffs, especially for stale token/cache tests.
- Limitations: untested instances, missing logs, or conditions impossible to simulate.

Testing only that the UI hides a button or the response returns 403 **does not prove** there are no alternate escalation paths or pre-check side effects.

## 10. How a threat model review session should run

High-quality reviews pair people who understand the **business domain** with people who know the **execution paths**. Participants may include system owners, API/worker implementers, IAM/policy leads, security reviewers, and data/tenant owners where relevant. Synchronous meetings are not always mandatory; asynchronous review docs work well when accountable owners challenge and sign off.

### Before the review

Prepare architecture versions, data flow diagrams, principal/action/resource catalogs, active policies, controls, and recent test evidence. Define clear scope: which services, tenants, sensitive actions, and versions. Record missing details as open questions.

### During the review

Walk **each critical data path**, asking verifiable questions:

1. **Who** initiates the request and how is that identity verified?
2. Which **actions** occur, including role/ACL/owner edits and deferred jobs?
3. Where are **resources** loaded from? Are tenant, owner, and status server-verified or client-asserted?
4. Which **context** and permission attributes remain valid; could stale tokens/caches exist?
5. **Who** decides, **where** is enforcement, and can any path bypass the PEP?
6. If policies error, workers lag, or revocation events drop, what does the system do?
7. **What evidence** proves each answer—code, config, tests, audits, or mere assumption?

Prioritize high-impact paths rather than attempting to catalog every theoretical possibility. Turn every unanswered question into an owned verification task with a target date.

### After the review

Record decisions against a **model revision** linked to the evaluated architecture or policy version. Never declare "system-wide security" after reviewing a single endpoint. Review conclusions should summarize **covered scope**, **assumptions/limitations**, **findings**, **risk decisions**, and **re-review triggers**.

Compact report template:

```yaml
review_id: AUTH-TMR-2026-011
system: billing-saas
model_revision: "arch-17"
scope:
  services: [billing-api, export-worker]
  actions: [invoice.read, invoice.export, tenant.role.assign]
  tenants: [tenant-a, tenant-b]
assumptions:
  - "Resource tenant is read by the server from the invoice store"
  - "Workers re-check initiator permissions before export"
open_evidence:
  - "No fault-injection result yet for PDP timeout in worker"
findings:
  - id: TM-01
    status: INCONCLUSIVE
    owner: billing-team
    next_action: "Verify cross-tenant export path and side effects"
review_decision: "Conditional acceptance pending TM-01 verification"
next_review_trigger: "Change to export worker, grant policy, or tenant boundary"
```

This is an **illustrative documentation format**, not a rigid mandatory schema. "Conditional acceptance" is appropriate only when an authorized owner accepts the condition and tracks follow-up; unacceptable risks must block release per organizational policy.

## 11. Common review mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Reviewing only gateway and API diagrams | Misses workers, jobs, exports, and internal services | Review every path accessing sensitive resources |
| Confusing authentication with authorization | Valid token treated as full access | Verify subject/action/resource/context server-side |
| Inspecting only role names | Misses direct grants, ACLs, ABAC, tenants, inheritance | Expand entitlements across scope and time |
| Checking permissions only at present instant | Misses stale tokens/caches or post-revoke access | Define effective cutoffs and test permission changes |
| Treating every threat as a confirmed bug | Distorts reporting and prioritization | Separate hypothesis, confirmed, blocked, inconclusive |
| Recording "middleware exists" as safe | Lacks proof of actual enforcement | Correlate decisions, HTTP responses, and side effects |
| Overlooking approvers and owners | Self-granting or self-approval goes unnoticed | Review separation of duties and approvals |
| Leaving findings without owners or closure criteria | Lingering risk without proof of fix | Attach actions, deadlines, tests, and independent verification |
| Failing to update reviews after architecture changes | Stale diagrams no longer reflect runtime | Track triggers and model revisions |

## 12. Case study: reviewing a multi-tenant data export flow

A SaaS platform hosts two tenants `alpha` and `beta`. Users in `alpha` hold `invoice.viewer`, lacking export rights. Admins may grant `invoice.exporter` within their tenant. The API accepts an invoice ID, checks the bearer token, and queries the PDP for the role. If the role permits, the API enqueues a job; a worker uses a service account to read invoices from DB and write CSVs to object storage. A download URL is returned upon job completion.

The existing threat model states: "JWT authenticates users; PDP uses RBAC; worker is trusted, therefore export is safe." It omits resource tenant, initiator checks at the worker, ACLs/objects, revocation behavior, and side-effect evidence.

**Tasks:**

1. Name at least **four unverified assumptions** in the model.
2. Identify **three trust boundaries** and one abuse case structured as `subject-action-resource-context`.
3. Propose **four tests** (including at least one valid ALLOW case) and the evidence to retain.
4. If the worker continues getting cached ALLOW after export rights are revoked, determine the finding status and remediation criteria.

**Suggested answers:**

- A valid JWT does not prove current roles; PDP checking only role may omit tenant/resource; API enqueuing does not prove the worker checks initiator permissions; the service account may read all tenants; download URLs may leak or lack recipient limits; side effects may precede denials.
- Boundaries: client/API; API/PDP and attribute sources; API/queue/worker; worker/storage; tenant alpha/beta. Abuse case: an `alpha` viewer submits `invoice.export` on a `beta` invoice; both API and worker must block via authoritative tenant/resource checks.
- Tests: viewer lacking exporter → DENY with no job/file; `alpha` exporter on `beta` invoice → DENY with no file; `alpha` exporter on authorized `alpha` invoice → ALLOW and downloads proper file; revoke exporter after enqueue before worker executes → worker enforces contracted revocation policy. Retain policy revision, revoke timestamp, request ID, decision logs, job/file outcomes, and replica coverage.
- Without post-revoke ALLOW evidence, mark HYPOTHESIS or INCONCLUSIVE and verify effective cutoffs. If tests show the worker creates unauthorized CSVs past the cutoff, mark CONFIRMED and prioritize by impact. Move to MITIGATED only after fixes deploy and tests with old tokens/caches on the real worker path deny on time with zero unauthorized artifacts.

## 13. Checklist for completing a threat model review

1. Scope, architecture version, assets, principals, actions, resources, and context are clear.
2. All sensitive access paths (APIs, workers, jobs, exports, admin, internal services) have been reviewed.
3. Trust boundaries and authoritative sources for users, roles, tenants, ACLs, and resources are documented.
4. STRIDE/abuse cases cover IDOR/BOLA, privilege escalation, cross-tenant access, direct grants, ABAC, and confused deputies.
5. Controls sit at the right PEPs with evidence spanning both responses and side effects.
6. Token/session, cache, policy version, revocation, infrastructure failure, and long-running request behaviors are defined.
7. Every finding records evidence status, impact, owner, remediation plan, priority, and retest criteria.
8. Residual risks are reviewed by authorized owners; conclusions specify limitations and next review triggers.

**Key takeaway:** A threat model review is a systematic check of **whether the system is accurately understood, which abuse paths could occur, and which controls truly block them**. For authorization, prove that server-side decisions match subject, action, resource, and context, while preserving object and tenant boundaries across the entire execution flow.
