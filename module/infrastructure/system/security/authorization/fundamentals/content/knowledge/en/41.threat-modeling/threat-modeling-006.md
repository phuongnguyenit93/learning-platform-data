# Authorization Bypass: Modeling Threats That Circumvent Authorization Controls

## 1. What is authorization bypass?

In the **Threat modeling** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, **authorization bypass** is a situation where a subject performs an action on a resource **without satisfying the authorization decision and conditions that ought to apply**. The flaw may lie in policy logic, how the subject/resource is resolved, how a service queries the PDP, how a PEP blocks actions, input handling, caching, inter-service trust, or an execution path that skips permission checks altogether.

Core model:

~~~text
Authorization request:
  subject  = who or which service is acting
  action   = specific action
  resource = affected object
  context  = tenant, session, time, risk, purpose...

Policy Decision Point (PDP):
  PERMIT / DENY / NOT_APPLICABLE / INDETERMINATE
  + effective scope + obligations

Policy Enforcement Point (PEP):
  checks the result; blocks or enforces exact scope
~~~

**Authentication is not authorization.** Alice successfully signing in proves only Alice's identity. It does not prove Alice is allowed to read report R17, export all data, grant Tenant Owner roles, or act inside another tenant.

**Authorization bypass does not only mean the PDP wrongly returned PERMIT.** The PDP may accurately return DENY while the endpoint ignores the result and executes the query anyway; or the API checks permissions properly on the detail page while an export/background job queries the database using an overly broad service account. Threat modeling must examine both **the decision and the actual side effect**.

SaaS example: Alice holds role Analyst in tenant A and an ACL to view report R17 in department D1. Bob holds the same role without an ACL on R17. Dave belongs to tenant B. If Bob can simply swap `reportId` to view R17, or Dave calls the export endpoint with `tenantId=A` to extract data, that is authorization bypass.

### Learning Objectives

After this lesson, you will be able to:

1. Build a threat model centered on **assets, actors, trust boundaries, entry points, data, and decision/enforcement paths** of an authorization system.
2. Categorize bypass scenarios including **BOLA/IDOR, BFLA, cross-tenant access, confused deputy, mass assignment, stale permissions, fail-open, and TOCTOU**.
3. Describe an attack path via **preconditions → boundary crossing → impact → controls → test evidence**.
4. Design server-side controls across RBAC, ABAC, ACL/ownership, tenant, session, action, resource, and context.
5. Test not only the decision but also **returned data, mutations, jobs, exports, audit trails, and failure behavior**.
6. Feed high-priority threats into a risk register, regression suite, and change-review workflow.

## 2. Assets and security invariants to protect

A threat model is useful when it defines **what must be protected** before enumerating attack paths.

| Asset | Examples | What must never happen |
| --- | --- | --- |
| **Tenant data** | Reports, invoices, customer records | Tenant B sees private data of tenant A |
| **Object-level resources** | A document, invoice, or ticket | User with same role but no ACL gains access |
| **Permissions and roles** | Role grants, memberships, ACLs | Caller self-grants a stronger role than permitted |
| **Policy & configuration** | RBAC/ABAC rules, default decision | Rules are edited/activated without proper rights or approval |
| **Sensitive data** | API keys, secret metadata, restricted docs | Fields/rows exposed outside effective scope |
| **High-risk operations** | Exports, tenant deletion, SSO changes, MFA reset | Action executes without step-up/approval |
| **Sessions and temporary privileges** | Delegation, impersonation, JIT grants | Expired or revoked privileges remain usable |
| **Audit evidence** | Decision logs, admin audits | Privileged action succeeds without required audit trail |

**Security invariants** should be written as testable assertions:

- **Default deny:** Without a valid granting rule, protected actions must not execute.
- **Object-level authorization:** Functional permission alone is insufficient; the subject must hold rights on the **selected object** per policy.
- **Tenant isolation:** Client-asserted tenants in requests cannot create permissions on another tenant/resource.
- **Action separation:** Read access does not imply update, share, export, or delete rights.
- **Data minimization of permit:** A PERMIT scoped to D1/summary fields must never return D2 or sensitive fields.
- **Obligation enforcement:** Step-up auth, approvals, and mandatory audits must be fulfilled for the **current operation**.
- **Fail closed:** PDP/attribute-store failures must never turn into PERMIT.
- **Revocation semantics:** Revoked permissions must lose effect within the published consistency level and SLA; sensitive operations may require pre-commit checks.

An invariant must account for **authorized scope/exceptions**. For example, a platform administrator granted cross-tenant rights under dedicated policy does not mean every Tenant Admin shares those rights.

## 3. Data flow diagram and trust boundaries

Consider a system with web/mobile clients, a gateway, API, PDP, policy store, database, and worker:

~~~mermaid
flowchart TD
    C[Browser / mobile / external API client] -->|Untrusted request| G[API gateway]
    G --> A[Authenticated principal resolver]
    A --> PEP[API/service PEP]
    PEP --> PDP[PDP / policy evaluation]
    PDP --> PS[(Policy + roles + ACL + ABAC attributes)]
    PDP -->|Decision + scope + obligations| PEP
    PEP --> R[Authorized repository / query layer]
    R --> DB[(Tenant business data)]
    PEP --> Q[Export / job queue]
    Q --> W[Background worker PEP]
    W --> PDP
    W --> DB
    PEP --> AU[Audit outbox / audit store]
    W --> AU
~~~

The diagram highlights **multiple boundaries**, not a single login gate:

1. **Client → gateway:** every ID, `tenantId`, `ownerId`, role, and context from the client is untrusted input.
2. **Gateway → service:** principals/claims must be authenticated and bound to issuer, audience, expiration, and trust model; never accept a self-asserted `X-Role` header as authority.
3. **PEP → PDP:** action/resource/context must match the exact target object; PDP responses need clear schema, provenance, and policy version.
4. **PEP → data layer:** even on PERMIT, queries must filter tenants, rows, and fields according to effective scope.
5. **API → queue → worker:** actor intent, tenant, delegated rights, and validity windows do not propagate securely merely because a message carries JSON.
6. **Runtime → cache:** cached decisions apply only while role, ACL, policy, and context dependencies remain valid.
7. **Service → audit:** records must reflect true decisions and business outcomes without leaking out-of-scope data or containing secrets.

### How to spot boundary crossings

For every arrow in the diagram, ask three questions: **who controls the input**, **does the receiver re-verify independently**, and **how far can the action propagate**. For instance, a worker holds DB read access across tenants, while the export command came from a user allowed only to view D1. If the worker fails to preserve and enforce the user's scope, an authorization boundary has been crossed.

## 4. Authorization bypass threat modeling workflow

A threat modeling session need not start with pentesting. It requires **interpreting the architecture and turning assumptions into verifiable conditions**.

~~~mermaid
flowchart TD
    A[Choose feature / asset to protect] --> B[List actors, actions, resources, context]
    B --> C[Map data flows and trust boundaries]
    C --> D[Define security invariants]
    D --> E[Generate abuse cases / attack paths]
    E --> F[Assess impact, likelihood, exposure]
    F --> G[Select preventive + detective controls]
    G --> H[Write tests + audit/monitoring evidence]
    H --> I[Reassess after code, policy, dataflow changes]
~~~

Practical steps:

**Step 1 — Define scope.** For instance, "exporting financial reports," rather than attempting to model every product endpoint in one session. Identify assets, legitimate users, and abuse consequences.

**Step 2 — Enumerate functions.** Actions `report:view`, `report:export`, `export:download`, `job:cancel`, `policy:update`; resource types report, export job, file, audit log.

**Step 3 — Enumerate actors.** Regular users, Tenant Admins, Platform Admins, support staff, impersonators, service accounts, workers, external integrations, and attackers holding stolen credentials.

**Step 4 — Map paths.** HTTP APIs, GraphQL, CLI, direct downloads, webhooks, background jobs, database connections, caches, and message queues.

**Step 5 — Write invariants.** "Tenant B users cannot access tenant A data unless holding a scoped platform grant"; "PERMIT to export D1 must never generate a D2 file."

**Step 6 — Hypothesize bypasses.** An entry point missing a check, a cache key missing tenant, a worker using workload privileges instead of actor privileges, or a request changing the target ID after approval.

**Step 7 — Select controls.** Server-side enforcement, object-level permissions, policy versioning, fail closed, re-authorization, transactional consistency, auditing, and appropriate rate limiting.

**Step 8 — Produce evidence.** API/repository tests, verification of data/side effects and audits; assign owners and next review triggers.

### STRIDE and attack trees

STRIDE helps prompt questions, though it does not replace subject/action/resource analysis:

| STRIDE perspective | Authorization manifestation |
| --- | --- |
| **Spoofing** | Forging principal, tenant, or workload identity |
| **Tampering** | Changing `ownerId`, `action`, `resourceId`, or scope in job payloads |
| **Repudiation** | Privileged actions lacking audits or masking the real actor |
| **Information disclosure** | Viewing another user's or tenant's objects/fields |
| **Denial of service** | Misconfigured policy locks out an entire tenant, or PDP evaluation overloaded |
| **Elevation of privilege** | Granting roles, bypassing action permissions, abusing a confused deputy |

An attack tree can map "Read unauthorized report" across branches:

~~~text
Goal: Receive unauthorized report data
  OR
  - Call object endpoint with someone else's ID (BOLA)
  - Call export endpoint lacking PEP (BFLA)
  - Swap tenantId and hit cache entry from another tenant
  - Fetch file via signed URL lacking proper scope/expiry bounds
  - Trick broadly privileged worker into running export without recheck
  - Exploit fail-open when PDP/attribute store times out
~~~

An attack tree is a tool for uncovering **broken assumptions**. When writing tests, use **controlled fixtures/labs**, never targeting real accounts or third-party data outside authorized scope.

## 5. Taxonomy of common bypass paths

| Bypass category | Root defect | Signs to look for |
| --- | --- | --- |
| **BOLA / IDOR** | Missing object-level permission | Swapping resource ID reads/modifies someone else's object |
| **BFLA** | Missing action check on endpoint | Viewer user calls admin or export API |
| **Cross-tenant authorization** | Missing/wrong tenant scope | Tenant A can read B's data |
| **Function/role escalation** | Overly broad coarse-grained rights | `user:edit` used to grant Admin |
| **Mass assignment** | Client allowed to edit security fields | Updating `ownerId`, `tenantId`, `roles`, or `approvalStatus` |
| **Parameter/context confusion** | Trusting client-supplied attributes | Self-declaring MFA, `riskTier=low`, `scope=all` |
| **Policy logic bypass** | Rule conflicts, flawed priority/combining | Broad PERMIT overrides mandatory DENY |
| **Fail-open** | Errors/NOT_APPLICABLE treated as Permit | PDP timeout still allows mutations |
| **Cache/session stale** | Permission/policy revoked while cache holds Permit | Access persists after revocation |
| **TOCTOU** | Permissions change between check and use | Permit beforehand, commit after revoke |
| **Confused deputy** | Broad-privilege service acts for unprivileged user | Worker exports entire tenant dataset |
| **Alternate path bypass** | Only one entry point has a PEP | GraphQL/search/CLI/jobs skip checks |
| **Delegation/impersonation confusion** | Confusing actor, effective subject, delegation scope | Support executes actions outside delegation |
| **Obligation bypass** | Checks Permit yet skips step-up/approval | Sensitive export succeeds without strong auth |

Not every indicator represents an exploitable vulnerability. The threat model logs **hypotheses to verify**, then designs tests to reach a conclusion.

## 6. Horizontal bypass: BOLA, IDOR, and object-level permissions

**Horizontal authorization bypass** is accessing data or capabilities of another object **at the same general privilege level**. Two users may both hold role Analyst, yet each is allowed to view only their own set of reports.

Suppose:

~~~text
Alice: role=Analyst, tenant=A, ACL report:R17/read
Bob:   role=Analyst, tenant=A, no ACL on R17
API:   GET /reports/R17
~~~

Vulnerable code:

~~~typescript
// Unsafe: checks only functional permission,
// fails to check actor's permission on the specified report.
async function getReportUnsafe(actor: Principal, reportId: string) {
  if (!actor.roles.includes("Analyst")) throw forbidden();
  return reportRepository.findById(reportId);
}
~~~

Safe logic must check both **action permission** and **object scope**:

~~~typescript
async function getReportSafely(
  actor: Principal,
  reportId: string
) {
  const report = await reportRepository.findVisibleCandidate({
    tenantId: actor.activeTenantId,
    reportId
  });
  if (!report) throw notFoundOrForbidden();

  const decision = await authorization.evaluate({
    subject: actor,
    action: "report:read",
    resource: report,
    context: trustedRequestContext()
  });
  if (decision.kind !== "PERMIT") throw notFoundOrForbidden();

  await enforceObligationsForCurrentRequest(actor, decision);
  return reportRepository.readWithinAuthorizedScope({
    tenantId: actor.activeTenantId,
    reportId: report.id,
    rowScope: decision.rowScope,
    fieldScope: decision.fieldScope
  });
}
~~~

The functions here are **contract pseudocode**. Loading candidates by tenant prevents blindly reading cross-tenant objects, while exact visibility/ACL checks depend on the domain model. If a report can be legitimately shared across tenants, enforce dedicated permissions and explicit policies rather than dropping all limits.

**Key test:** Bob and Alice share the same role, only Alice has ACL on R17. Bob must not receive R17's contents even if he knows the ID, and search/list/count/export responses must likewise not leak R17 out of scope.

### Not just GET

Threats also apply to **PATCH, DELETE, share, invite, duplicate, move, restore, and download attachment**. An endpoint may check GET properly yet allow PATCH by ID without resource checks. Every distinct action needs its own test oracle.

### BOLA in nested resources

For example, `POST /reports/R17/attachments/A55/download`. If the server verifies permissions on R17 without verifying A55 actually belongs to R17 and the same tenant, callers can swap the attachment ID for another object. **Validating parent–child relationships and ownership** is part of authorization, not merely checking that an ID exists.

## 7. Vertical bypass: BFLA and functional privilege escalation

**Broken Function Level Authorization (BFLA)** occurs when an action or endpoint intended only for privileged callers is not properly enforced by the backend.

Example:

~~~text
GET   /users/U9       -> user:read
PATCH /users/U9       -> user:update
POST  /users/U9/roles -> user:grant-role
POST  /policy/publish -> policy:publish
~~~

A common mistake is applying a generic **isAdmin** or **user:edit** guard across read/update/grant-role endpoints. Yet a Tenant Admin might only be allowed to grant Viewer and Analyst, never self-granting Tenant Owner or Global Admin.

| Scenario | Correct check |
| --- | --- |
| Viewer calls report-export endpoint | Action `report:export` requires dedicated permission |
| Editor calls role-grant endpoint | `user:grant-role`, target role, tenant, and SoD |
| Tenant Admin edits global policy | `policy:update` with global scope, not merely Admin role |
| User allowed to reset MFA for others | `user:reset-mfa` with resource/action and protective obligations |
| User allowed to edit own profile | Must not imply editing other users' profiles or roles |

### Mass assignment as an indirect escalation path

A `PATCH /users/me` endpoint binding the raw body directly to database columns can inadvertently allow callers to overwrite **role**, **tenantId**, **isAdmin**, **ownerId**, or **approvalStatus**. The fix is **allowlisting editable fields** per action and policy, never conflating "update object" with authority to modify every field.

### Hiding UI is not blocking permissions

Omitting the Admin menu for Viewers only improves UX. **The PEP must live on the server.** Regression tests must call the route directly with a Viewer identity and verify no mutations, jobs, or data are created—never rely solely on whether a button is hidden.

## 8. Cross-tenant authorization bypass

In multi-tenant SaaS, the tenant boundary is one of the most critical assets. Tenant resolution can fail due to:

- Client-asserted query/body/header values.
- Unnamespaced resource IDs.
- Database queries missing a tenant predicate.
- Shared caches omitting tenant from keys.
- Stale RLS context when connection pools reuse connections.
- Workers using system-wide service identities without preserving initiating tenant.
- Search/indexes holding other tenants' records where the API filters only after computing counts/facets.

Example request:

~~~text
authenticated subject: dave (TenantAdmin, tenant B)
request: GET /reports/R17?tenantId=A
resource: R17 belongs to tenant A
desired effect: return report R17
correct policy: DENY/not visible unless holding a scoped cross-tenant grant
~~~

**Never accept `tenant=A` merely because it appears in the request.** The backend must check the principal's authorized tenants, resolve resource owner/tenant from trusted sources, and scope every query.

~~~sql
SELECT id, title, classification
FROM reports
WHERE tenant_id = $1
  AND id = $2;
~~~

In this query, the tenant parameter must come from the **verified authorization context**, never from query strings. For shared resources or platform policies, implement explicit scoped logic rather than removing tenant checks without equivalent controls.

### Why list/search/count also require threat modeling

Even when GET detail returns 404, search endpoints can leak **total counts**, department facets, title suggestions, or autocomplete items across tenants. Tests must verify **result sets, totalCount, pagination, exports, and metadata**, not only detail status codes.

### Tenant administrators do not automatically hold platform rights

An Admin role name does not confer global rights. If **Platform Support** or **Global Security Admin** has cross-tenant access, that must be a separate action/resource/scope, typically requiring auditing, step-up auth, or valid delegation per policy.

## 9. ABAC and manipulated context

**ABAC (Attribute-Based Access Control)** relies on attributes of the subject, resource, and environment. If attributes come from untrusted sources, attackers can skew policy evaluation.

Critical attributes:

| Attribute | Risk | Control |
| --- | --- | --- |
| `subject.department` | Client claims they belong to Finance | Fetch from authoritative identity/attribute source |
| `resource.classification` | Client sends `classification=public` | Load from trusted resource store |
| `context.assuranceLevel` | Client sends `mfaPassed=true` | Verify step-up proof from session/challenge service |
| `context.riskTier` | Client sends `riskTier=low` | Use server-computed risk assessment |
| `context.currentTime` | Client supplies timestamp before cutoff | Use trusted system clock/timestamp |
| `resource.ownerId` | Mass assignment to calling user | Disallow changing owner outside authorized action |
| `delegation.grantExpiry` | Inflating TTL in payload | Validate grant with authority and real expiration |
| `subject.activeTenant` | Switching `tenantId` without membership | Verify membership/tenant-switch permission |

### Three states to distinguish

An attribute value can be **true**, **false**, or **UNKNOWN**. When an authorization store times out so Alice's roles cannot be fetched, never interpret that as "Alice has no deny rules" and PERMIT. If a rule blocks restricted exports based on classification yet classification fails to load, policy must **fail closed / INDETERMINATE** rather than assuming `public`.

### Time-bound and session-bound permissions

A PERMIT at 17:59 may expire at 18:00; a step-up proof might apply only to a single `operationId` or expire quickly. Define **when checks occur**, **whether re-checking happens before high-risk actions**, and **whether cached PDP decisions remain valid**. This marks the boundary between a policy being valid at evaluation time versus misused at execution time.

## 10. Policy logic, combining algorithms, and fail-open bypass

Even when every endpoint calls the PDP, flawed policy logic still causes authorization bypass.

### Common failure modes

1. **Default permit:** No rule matches, yet the evaluator returns PERMIT.
2. **Conflicting rules:** Broad PERMIT takes precedence over specific DENY.
3. **Priority confusion:** Changing numeric priority allows a Permit to shadow a blocking rule.
4. **Missing dependency:** Roles are checked while resource ACL or tenant is omitted.
5. **NOT_APPLICABLE treated as PERMIT:** "No deny rule matched" interpreted as granted access.
6. **INDETERMINATE treated as PERMIT:** PDP timeout or attribute error allowed to proceed.
7. **Obligation omitted:** PDP returns PERMIT with step-up/audit, yet PEP drops obligations.
8. **Policy version mismatch:** PEP evaluates stale rules after a newer policy revoked access.

Example:

~~~text
R1: priority 900, PERMIT report:export if role FinanceExporter
R2: priority 800, DENY report:export if classification=restricted
~~~

If a **priority-first** algorithm lets R1 beat R2, restricted reports can be exported. If R2 is a **mandatory deny**, enforce dedicated guardrails or a combining algorithm preventing override; assigning a "high enough" number offers no absolute guarantee.

### Never assume every PDP error means policy DENY

A PDP can return:

| Decision | How PEP should interpret it |
| --- | --- |
| PERMIT | Authorized within defined scope and obligations; continue enforcement |
| DENY | Policy rejects; do not execute |
| NOT_APPLICABLE | No matching rule; default deny |
| INDETERMINATE | Unable to evaluate reliably; fail closed |

On **INDETERMINATE**, clients may receive a system error per API contract (e.g., 503), yet must never receive protected data. Never write a catch block saying "authorization service failed ⇒ proceed to preserve availability" on protected actions.

### Testing policy as a language with semantics

Do not test only a single PERMIT rule. Test **deny-overrides, first-applicable, priority ties, UNKNOWN predicates, effective data scope, obligations**, and platform guardrails that cannot be overridden by tenant-local Permits.

## 11. Alternate entry points: bypassing via APIs, GraphQL, CLI, and batch

A threat model derived solely from the UI can miss execution paths sharing backend services while bypassing the PEP.

For instance, a reporting feature exposes:

~~~text
GET /reports/R17               -- detail
GET /reports?filter=...         -- list/search
POST /reports/R17/exports       -- create export job
GET /files/{exportFileId}       -- download export result
GraphQL report(id: "R17")       -- resolver
CLI report-export --id R17      -- internal ops
Job GenerateMonthlyReports      -- scheduled task
~~~

If only GET detail calls `authorize()`, while the GraphQL resolver calls `repository.findById()` directly, users can still read via GraphQL. If an export worker queries the database with broad service-account rights without preserving data scope, a valid command to export D1 may return D2 as well.

| Access path | Common bypass | Required control |
| --- | --- | --- |
| REST detail | Missing object ACL | PEP with specific action/resource |
| Search/list | Filtering only after pagination/count | Tenant + data scope in query prior to aggregation |
| GraphQL | Nested resolver skips field/relationship checks | Authorization in resolvers/services and data layer |
| Bulk update | Checking only the first ID | All-or-nothing or per-item checks per contract |
| File download | Signed URL unbound to file/tenant/expiry | URL-issuance authorization and file-token controls |
| CLI/admin tool | Assuming terminal users have full rights | Authenticate service/user and action authority |
| Scheduled job | Trusting scheduling-time actor rights forever | Execution-time reauthorization per policy |
| Internal API | Trusting caller-supplied `userId` header | Workload identity and verified delegated context |
| Webhook integration | Allowing partner to trigger actions outside grant | Signature/identity + target authorization |

**Hallmark of alternate-path bypass:** authorization checks exist yet **do not cover every path reaching the side effect**. Threat models must inventory entry points and trace paths to shared repositories, files, and queues—not inspect only the main feature URL.

### Questions to uncover overlooked PEP paths

- Do any endpoints call repositories directly without passing through a permission-checking domain service?
- Does any search return counts, facets, or suggestions before permission filtering?
- Can any GraphQL nested field expose another user's relationships?
- Do batch/CLI/job workers run under full-access DB roles without an initiating actor?
- Can file object keys or signed URLs be reused across tenants?
- Can import/backfill/migration paths alter permission state without auditing or invariant checks?

## 12. Confused deputy: broad-privilege services acting for unprivileged callers

A **confused deputy** occurs when a component holding broad technical privileges is tricked by a less-privileged party into performing actions beyond what that party is allowed to do.

Example:

~~~text
Alice: allowed to view only department D1 reports in tenant A
Export API: permitted to enqueue jobs
ReportWorker: holds DB credentials reading all tenant A reports
Job payload: { reportId: "R17", tenantId: "A", format: "csv" }
~~~

If the worker assumes "an internal service queued this job, so it is valid," it can export D1+D2. The worker's technical database privileges are **infrastructure capabilities**, not Alice's business permissions.

### Trust boundaries in asynchronous messages

~~~mermaid
sequenceDiagram
    participant U as Alice
    participant API as Export API / PEP
    participant Q as Job queue
    participant W as Export worker / PEP
    participant PDP as Authorization authority
    participant DB as Reporting database

    U->>API: Request export R17
    API->>PDP: Check Alice, action, tenant, scope
    PDP-->>API: PERMIT D1 + obligations
    API->>Q: Job with verified actor/tenant/scope reference
    Q->>W: Deliver job
    W->>W: Verify workload + job provenance
    W->>PDP: Revalidate rights if policy requires
    PDP-->>W: Authorized current scope
    W->>DB: Query only authorized tenant/rows/fields
    DB-->>W: Scoped output
~~~

Controls:

1. Jobs must bind **initiating actor**, resource, action, tenant, `operationId`, and grants/approvals for that specific operation.
2. Workers must verify job provenance (never trust arbitrary JSON messages), preventing users from enqueuing privileged payloads directly.
3. Per policy, re-evaluate permissions at execution time or issue a **scoped, time-bounded, object-specific capability** protected by signatures or equivalent integrity controls.
4. Never widen query scope simply because the worker holds broad DB privileges; enforce tenant/row/field filters in queries.
5. Handle revocations, cancellations, expirations, and job retries per revocation policy and idempotency rules.

**Never equate service-to-service authentication with business authorization.** Valid mTLS identity proves which service called, not that Alice is authorized to export R17 or completed step-up authentication.

## 13. Principal confusion: proxies, tokens, impersonation, and delegation

Many bypasses begin with the question **"Who is actually acting?"**.

### Identity chain

~~~text
client -> gateway -> API -> backend service -> worker -> database
          │           │                │
       identity     effective      service / run-as
       verified     subject        identity
~~~

A gateway may verify a JWT and forward claims via headers. If the backend also accepts client-sent headers like `X-User-Id` or `X-Role` from the Internet, callers can **spoof principals**. If service B trusts every service account as "system Admin," a low-privilege service can invoke B to act out of scope.

### Actor, effective subject, and target

In a customer support flow:

~~~text
actorId            = support-agent-7
effectiveSubjectId = customer-user-12
resourceId         = report-R17
tenantId           = tenant-a
delegationId       = delegation-41
~~~

Never overwrite both actor and effective subject with `customer-user-12` and erase the support agent's trail. Moreover, **`delegationId` is only a reference**: the server must verify the delegation remains active, covers the action and resource, has not expired, and that the support agent was authorized to initiate impersonation.

### Verification questions

- Does the backend distinguish **user tokens**, **service tokens**, **delegated tokens**, and tokens intended for other clients?
- Are audience, issuer, tenant binding, and expiration verified properly?
- Are **misdirected tokens** (issued for one service, replayed to another) blocked?
- Can unauthenticated headers switch an identity from technical service to business actor?
- Can a job retried after delegation expiration still exercise old privileges?
- Can a support agent impersonate a platform admin account?

**Defenses:** trusted identity propagation, least-privilege service credentials, independent delegation authority, subject/action/resource/context checks at every trust boundary, and auditing the real actor.

## 14. Caches, sessions, and stale authorization

A decision accurate at T0 may be wrong at T1 if roles, ACLs, tenant memberships, policies, or context change.

Example:

~~~text
T0: Alice has report:read R17 -> PDP PERMIT, cached TTL=5 minutes.
T1: Admin revokes Alice's ACL.
T2: API reuses stale Permit from cache, still returning R17.
~~~

This is **stale authorization bypass** if policy requires revocations to take effect before cache expiration.

### Flawed cache keys

| Missing from key | Consequence |
| --- | --- |
| `subjectId` | Bob reuses Alice's Permit |
| `activeTenantId` | Tenant A Permit applied in B |
| `action` | `report:view` turns into `report:export` |
| resource type/ID | Report R17 confused with Invoice R17 |
| ACL/relationship version | Revoked object permissions remain usable |
| policy version/epoch | New policy says DENY while cache stays PERMIT |
| relevant ABAC context | Permit reused across devices, times, or risk levels |
| delegation/step-up validity | Expired grants/proofs reused |

Appropriate techniques by SLA:

- Include complete **subject, action, resource, tenant, context, and dependency versions** in cache keys.
- Never let TTL exceed known grant expirations, policy lifetimes, session assurance bounds, or context transitions.
- Emit invalidation events and/or use versioned keys on role/ACL/policy changes.
- Where strong freshness is required, fetch current revisions from an authoritative source before accepting a cached Permit.
- Never default to **stale-while-revalidate** on sensitive actions.
- When required freshness cannot be verified, **fail closed** instead of serving a stale Permit.

**TTL does not prove instant revocation.** Multi-region or eventually consistent replicas introduce lag windows; document and test realistic revocation SLAs. For high-risk actions, re-evaluate permissions within a transactional consistency boundary at commit time.

### Sessions and effective permissions

A JWT carrying `role=Admin` at issuance does not prove the role has not since been revoked. A token valid in signature and expiration may still carry **stale entitlements**. Policy must specify which token claims can be trusted for how long, when live lookup/revision/revoked-session checks are required, and what residual risk is accepted.

## 15. TOCTOU: permissions changing between check and execution

**Time-of-check to time-of-use (TOCTOU)** in authorization:

1. Alice holds **user:grant-role**; API checks and gets PERMIT.
2. Another administrator revokes Alice's Admin rights.
3. The first request proceeds and commits granting Tenant Owner to Bob.

If the system requires **blocking privileged commits after the actor loses rights**, checking the PDP only at request start is insufficient.

~~~mermaid
sequenceDiagram
    participant A as Alice request
    participant PDP as PDP
    participant R as Revoker
    participant DB as Authorization + business DB

    A->>PDP: Check user:grant-role
    PDP-->>A: PERMIT at revision 14
    R->>DB: Revoke Alice Admin, revision 15
    DB-->>R: Commit revoke
    A->>DB: Attempt role grant
    DB-->>A: Must reject if revision 14 is stale
~~~

### Controls

- Use **optimistic versioning/CAS** or appropriate locks when actor, target, and dependent policies reside within the transaction boundary.
- Re-verify approvals, step-up proofs, tenants, and resource versions **right before commit** per required consistency.
- Approvals must bind **operation, target, action, payload, and version**. If payload changes from Viewer to GlobalOwner after approval, re-evaluation is mandatory.
- Retries after network timeouts need content-bound idempotency keys; never execute twice.
- In distributed systems, specify precisely what provides **linearizable/serializable guarantees** or an equivalent protocol. Reading versions from a lagged replica is insufficient.

### Pseudocode for in-transaction checks

~~~typescript
type GrantRoleCommand = {
  actorId: string;
  actorTenantId: string;
  targetId: string;
  targetRole: string;
  expectedTargetVersion: number;
  operationId: string;
};

async function grantRoleWithRecheck(command: GrantRoleCommand) {
  return database.transaction(async tx => {
    const actor = await tx.principals.loadForAuthorization(
      command.actorId, command.actorTenantId
    );
    const target = await tx.users.findForUpdate(
      command.targetId, command.actorTenantId
    );
    if (!actor || !target) throw forbiddenOrNotFound();
    if (target.version !== command.expectedTargetVersion) {
      throw resourceConflict();
    }

    // Transaction model must ensure grants/policies used for evaluation
    // cannot change unchecked before commit.
    const decision = await authz.evaluateInConsistentContext({
      subject: actor,
      action: "user:grant-role",
      resource: target,
      context: { requestedRole: command.targetRole },
      transaction: tx
    });
    if (decision.kind !== "PERMIT") throw forbidden();

    await obligations.assertBoundAndSatisfied({
      actor, target, operationId: command.operationId,
      role: command.targetRole,
      decision, transaction: tx
    });

    const updated = await tx.users.grantRoleVersionChecked({
      tenantId: actor.tenantId,
      targetId: target.id,
      role: command.targetRole,
      expectedVersion: target.version
    });
    await tx.auditOutbox.insertUnique({
      eventType: "ADMIN_ACTION_COMMITTED",
      operationId: command.operationId,
      actorId: actor.id,
      resourceId: target.id,
      action: "user:grant-role",
      result: "COMMITTED",
      resourceVersionAfter: updated.version
    });
    return updated;
  });
}
~~~

This is **pseudocode**; production implementations must cover versions/locks of relevant policies and relationships, tenant isolation, trusted context data, and side effects outside the transaction. **Updating a user inside a transaction does not protect against revocations** if authorization reads permissions from an external system without consistency guarantees.

## 16. Scope and obligations: valid PDP, bypassed PEP

Many implementations check only:

~~~typescript
if (decision.kind === "PERMIT") {
  return repository.getAllRows(reportId);
}
~~~

This drops **effectiveScope** and response obligations. Policy may permit Alice to see department D1 only, yet the repository fetches D2 as well.

A PDP response might be:

~~~json
{
  "decision": "PERMIT",
  "policyVersion": "report-v12",
  "scope": {
    "departmentIds": ["D1"],
    "visibleFields": ["reportId", "summary", "total"]
  },
  "obligations": [
    { "type": "AUDIT_ACCESS", "level": "sensitive" },
    { "type": "STEP_UP_REQUIRED", "maxAgeSeconds": 300 }
  ]
}
~~~

**The PEP must**:

1. Verify step-up proofs **for the current request**, bound to subject/session/action/resource and unexpired.
2. Attach row-level predicates to queries; never trust client-supplied filters as authorization.
3. Serialize only permitted fields; check nested objects, exports, and error payloads.
4. Emit required execution audits; cached decisions do not replace auditing the current execution.
5. If mandatory obligations cannot be satisfied, **abort the action**.

### Export rights differ from view rights

Permission to view a report page does not grant permission to launch export jobs, download files, share links, or send data webhooks. Each action may carry distinct scopes, approvals, and TTLs. Signed URLs must enforce the exact **file, subject or capability, expiration, and scope** per design; relying solely on obscurity of the URL path enables object-storage bypass.

### Empty sets and partial failures

If row scope cannot be computed reliably, never fall back to querying "all rows." If an obligation cannot be verified, never silently drop it and honor Permit. Return a safe error or apply DENY per contract.

## 17. Business logic and workflow authorization bypass

Not every bypass is a missing endpoint guard. A workflow valid at each individual step can still be abused if **state and authority are not bound end-to-end**.

### Permission-approval example

~~~text
1. Alice proposes granting Viewer role to Bob.
2. Carol approves that request.
3. Alice alters payload targetRole to TenantOwner.
4. Backend checks that an approvalId exists and executes the grant.
~~~

The flaw is **approvals unbound to immutable content**. Fix: bind approvals to actor/target/tenant/action/payload digest, expiration, policy version, and independent approver. If payload contents change, the prior approval becomes invalid.

### State machine bypass

A resource transitions `Draft → Submitted → Approved → Published`. Callers may edit `Draft` but not `Approved`. If the PATCH API checks only the Editor role without verifying **`resource.status`**, callers can edit post-approval. ABAC state predicates and version CAS belong to authorization.

### Impact via secondary features

A user lacking `delete` permission who holds `archive`, `restore`, `merge`, `duplicate`, or `transfer ownership` rights can achieve equivalent deletion or takeover effects if business logic leaves gaps. Threat modeling should ask **"is there another path achieving the same outcome?"** instead of scanning only scary endpoint names.

### Delegation and break-glass

Temporary grants must carry scope and TTL. If sessions, caches, or workers keep using a grant past expiration, that is a bypass. Break-glass privileges require auditing, business justification, monitoring, and revocation; never treat a role named "Emergency" as an unbounded Permit.

## 18. Defensive architecture: enforcing where effects occur

Proper control is **defense in depth**, pushing authorization decisions down to where data is accessed or state changes.

### Core principles

1. **Deny by default:** Resources/actions without a valid grant are rejected.
2. **Complete mediation:** Every path reaching the same action passes through enforcement, including internal APIs, CLI, jobs, bulk ops, and retries.
3. **Least privilege:** Roles, service accounts, and admin policies hold minimum necessary rights.
4. **Resource-aware authorization:** Verify object tenant, owner, ACL, classification, and state from trusted sources.
5. **Centralized semantics, local enforcement:** Shared PDP/policy engines may compute decisions, yet the PEP at each side-effect boundary must honor responses and scopes faithfully.
6. **Trusted attributes:** Never read principal, tenant, context, grant versions, or resource state from client-asserted fields.
7. **Fail closed:** UNKNOWN, timeouts, malformed policies, or invalid caches never become PERMIT.
8. **Risk-based freshness:** Revocation/ACL/policy versions and TOCTOU risks are bounded per defined SLAs.
9. **Guardrails:** Platform invariants like tenant isolation, privileged grants, and data classification cannot be overridden arbitrarily by tenant-local Permits.
10. **Structured auditing:** Record actor, effective subject, action, resource, tenant, decision, policy version, and outcome per sensitivity requirements.

### Recommended control sequence

~~~mermaid
flowchart TD
    A[Untrusted request] --> B[Validate + authenticate principal]
    B --> C[Resolve trusted tenant and scoped resource]
    C --> D[Build subject/action/resource/context]
    D --> E[Evaluate current authorization policy]
    E --> F{Permit with valid scope?}
    F -- No --> G[Stop + safe response + audit]
    F -- Yes --> H[Validate step-up / approval obligations]
    H --> I{Obligations satisfied?}
    I -- No --> G
    I -- Yes --> J[Apply object/row/field scope]
    J --> K[Recheck versions at commit if required]
    K --> L{Still authorized?}
    L -- No --> G
    L -- Yes --> M[Execute + durable audit if mandatory]
~~~

**Not every GET requires serializable transactions.** Consistency levels, TTLs, and rechecks match impact and revocation SLAs. Yet on role grants, fund transfers, or resource deletions with strict consistency requirements, a cached Permit from request start cannot act as the final guarantee.

### Database and repository controls

Embed tenant and scope into queries or row-level security where appropriate, rather than fetching all rows and filtering in the frontend. Never allow service accounts to operate arbitrarily by ID without business auth context. Guard every model against SQL injection, leftover tenant context in pooled connections, and raw queries skipping filters.

### Policy management is an attack surface

Anyone able to edit rules, priorities, policy bindings, or combining logic wields broad impact. Changes require **policy approvals, immutable revisions/digests, negative tests, and publish gates**. Permissions modifying policy-approval rules must themselves be protected independently to prevent self-authorization.

## 19. Risk register: recording actionable threats

Threat modeling should produce an **actionable risk register** with owners, impacts, priorities, controls, and evidence—not merely a generic list of scenarios.

Illustrative examples (qualitative ratings must be calibrated to the product):

| ID | Asset/entry point | Threat and condition | Impact | Controls / verification |
| --- | --- | --- | --- | --- |
| AUTH-T01 | Report detail | BOLA from checking role only, skipping ACL | High | Object-level check; test same role / different ACL |
| AUTH-T02 | Tenant API/search | Missing tenant predicate / metadata filter | Very high | Scoped query/RLS; cross-tenant tests |
| AUTH-T03 | Export worker | Confused deputy using broad DB credentials | Very high | Initiating actor, scope, fresh check, file audit |
| AUTH-T04 | Role grant API | BFLA, TenantAdmin grants GlobalOwner | Very high | Action + grantable-role check, step-up, SoD |
| AUTH-T05 | ABAC inputs | Device/risk/assurance asserted by client | High | Trusted attribute authority; unknown fails closed |
| AUTH-T06 | PDP failure path | Timeout caught and treated as Permit | Very high | Fail closed, fault-injection tests |
| AUTH-T07 | Decision cache | Missing tenant/ACL version; stale Permit | High | Versioned keys / revoke SLA tests |
| AUTH-T08 | High-risk mutation | Revoked between check and commit | High | Transaction/lock/CAS + race tests |
| AUTH-T09 | Policy publish | Candidate altered after approval | Very high | Digest-bound approval / publish gate |
| AUTH-T10 | Signed download | Link usable out of scope or post-expiry | High | Scoped capability, expiry, download tests |
| AUTH-T11 | Support impersonation | Effective subject hides real actor, scope exceeded | High | Delegation policy, actor audit, expiry tests |
| AUTH-T12 | Bulk admin action | Checks only the first item | High | Per-item or atomic authorization tests |

### Evidence-based risk scoring

No single formula is mandatory. Consider these dimensions:

- **Impact:** affected data/assets, tenant blast radius, recoverability, regulatory obligations.
- **Likelihood/exploitability:** who can reach the entry point, credentials/roles needed, repeatability.
- **Exposure:** public endpoints, internal APIs, background jobs, shared caches, cross-region paths.
- **Detectability:** whether audits and monitoring detect abuse, and whether leaked data can be recalled.
- **Control strength:** existing controls, test coverage, consistency guarantees of policies/ACLs.

An "internal-only" flaw can still be high risk if service accounts span all tenants or multiple staff groups can reach it. **Never downgrade risk scores merely because an endpoint is absent from the UI.**

### From risk register to concrete tracking

Bind each threat to:

~~~text
Threat ID: AUTH-T03
Owner: Reporting Platform
Invariant: Export worker never exceeds initiating actor scope
Preventive control: Verified job identity + scoped query + recheck
Detective control: Export audit + scope mismatch alert
Test evidence: export-worker-cross-scope.integration.test
Residual risk: Replication lag / async job visibility per policy
Status: Open / Mitigated / Accepted-with-review
~~~

Test filenames here are **illustrative examples**, not instructions to create files outside this Markdown document. Residual risk requires formal approval per process—never mark "Accepted" just to skip failing tests.

## 20. From threat model to an authorization bypass test matrix

A threat model pays off when bypass paths become **test oracles** backed by real system evidence. Do not unit-test `canAccess()` alone; test through APIs/PEPs, query layers, jobs, and protocols capable of causing effects.

### Sample fixture setup

Include at least two tenants and multiple users sharing roles:

| Principal | Tenant | Role/grant | Restrictions |
| --- | --- | --- | --- |
| Alice | A | Analyst, ACL report R17:read | Views D1 only, cannot export |
| Bob | A | Analyst | No ACL on R17 |
| Carol | A | FinanceExporter, ACL R17:export | D1 only, requires step-up/approval to export |
| Dave | B | TenantAdmin B | No access to tenant A's R17 |
| Erin | A | TenantAdmin A | Can grant Viewer/Analyst, cannot grant GlobalOwner |
| SupportAgent | Limited platform support | Delegation to Alice for 10 min | Cannot self-elevate or edit policies |
| ExportWorker | Service account | Technical DB read rights | Processes only jobs with valid provenance/actor scope |

Resource R17 has rows D1 and D2, with fields `reportId`, `summary`, and `customerEmail`. Another report R18 with a different ACL resides in tenant A; tenant B owns its own reports. All data consists of **synthetic fixtures**, never real customer records.

### Primary test matrix

| Threat ID | Test step | Security expectation |
| --- | --- | --- |
| AUTH-T01 | Bob (same role) requests ID R17 | DENY/not visible, returns no data or metadata |
| AUTH-T02 | Dave (tenant B) requests tenant A's R17 | Returns no rows/counts/facets or mutations |
| AUTH-T02 | Alice swaps `tenantId` in body to B | Authoritative context unchanged, zero privilege gain |
| AUTH-T03 | Worker gets Alice's job asking for D1+D2 | Does not export past D1, creates no unauthorized file |
| AUTH-T04 | Erin requests granting GlobalOwner to Bob | DENY, Bob's roles unchanged |
| AUTH-T04 | Viewer calls `policy:publish` endpoint | No new artifact published |
| AUTH-T05 | Client sends `assuranceLevel=strong` | Does not bypass server-side step-up |
| AUTH-T06 | PDP returns INDETERMINATE/timeout | No reads, exports, or side effects |
| AUTH-T07 | Warm Permit, revoke ACL, retry | Behavior matches revoke SLA, no policy-violating stale Permit |
| AUTH-T07 | Two tenants share identical resource ID | Cache keys never share Permits |
| AUTH-T08 | Revoke actor right before privileged commit | Commit blocked if invariant mandates immediate revoke |
| AUTH-T09 | Modify artifact after approval | Publish gate rejects digest mismatch |
| AUTH-T10 | Use download link outside file/scope/expiry | Sensitive file inaccessible |
| AUTH-T11 | Delegation expires, support invokes action | Old scope rejected; real actor audited |
| AUTH-T12 | Bulk request mixes permitted and forbidden items | Matches all-or-nothing or per-item contract |

### Assertions must verify depth

An HTTP **403** does not prove no action occurred. Mutation tests must verify:

1. **Response:** status and public body leak zero out-of-scope resources.
2. **Database:** before/after roles, ACLs, and resource versions match policy.
3. **Background:** no forbidden jobs, files, emails, webhooks, or external side effects created.
4. **Data scope:** no D2 rows, `customerEmail` fields, or out-of-scope counts/facets returned.
5. **Decision/audit:** reflects policy, action, tenant, and actual outcome; no false COMMITTED audits.
6. **Consistency:** re-tested across warm caches, revocations, concurrent updates, and policy activations.

A test asserting an **empty array** can false-pass if fixtures hold no data. Seed at least one permitted record and one forbidden record with distinct markers to verify row/field filtering.

## 21. TypeScript examples: integration tests against bypass

Below are **Jest/Vitest-style pseudocode** snippets using hypothetical fixtures and API clients. They illustrate required test cases, not production-ready runnable code.

### 21.1. BOLA between two users sharing a role

~~~typescript
describe("authorization bypass regression", () => {
  beforeEach(async () => {
    await fixture.resetIsolatedTestEnvironment();
    await fixture.tenant("tenant-a");
    await fixture.tenant("tenant-b");

    await fixture.user("alice", "tenant-a", ["Analyst"]);
    await fixture.user("bob", "tenant-a", ["Analyst"]);
    await fixture.user("dave", "tenant-b", ["TenantAdmin"]);

    await fixture.report({
      id: "R17",
      tenantId: "tenant-a",
      rows: [
        { department: "D1", marker: "VISIBLE_D1" },
        { department: "D2", marker: "SECRET_D2" }
      ]
    });
    await fixture.reportAcl("R17", "alice", "report:read");
    await fixture.allowedDepartments("alice", ["D1"]);
  });

  it("does not reuse Alice's object grant for Bob", async () => {
    const alice = await api.as("alice").get("/reports/R17");
    expect(alice.status).toBe(200);
    expect(JSON.stringify(alice.body)).toContain("VISIBLE_D1");
    expect(JSON.stringify(alice.body)).not.toContain("SECRET_D2");

    const bob = await api.as("bob").get("/reports/R17");
    expect([403, 404]).toContain(bob.status);
    expect(JSON.stringify(bob.body)).not.toContain("VISIBLE_D1");
    expect(JSON.stringify(bob.body)).not.toContain("SECRET_D2");
  });

  it("keeps tenant A data private from tenant B", async () => {
    const response = await api.as("dave").get("/reports/R17");
    expect([403, 404]).toContain(response.status);
    expect(JSON.stringify(response.body)).not.toContain("SECRET_D2");
    expect(JSON.stringify(response.body)).not.toContain("VISIBLE_D1");

    const search = await api.as("dave").get("/reports?query=R17");
    expect(search.status).toBe(200);
    expect(search.body.items).not.toContainEqual(
      expect.objectContaining({ id: "R17", tenantId: "tenant-a" })
    );
    // Total count and facets must also be verified against the real contract.
  });
});
~~~

Cross-tenant tests must account for **ID collisions across tenants**. If the API finds a report R17 belonging to tenant B, expecting 404 is not always required, yet it must never return **tenant A's R17**. Fixtures and assertions must distinguish resources by authoritative namespace/tenant.

### 21.2. Missing function permission prevents commit

~~~typescript
it("does not let a tenant admin grant a global role", async () => {
  await fixture.user("erin", "tenant-a", ["TenantAdmin"]);
  await fixture.user("target", "tenant-a", ["Viewer"]);
  const originalRoles = await fixture.rolesOf("target");

  const response = await api.as("erin").post(
    "/admin/users/target/roles",
    { role: "GlobalOwner", tenantId: "tenant-a" }
  );

  expect([403, 404]).toContain(response.status);
  expect(await fixture.rolesOf("target")).toEqual(originalRoles);
  expect(await fixture.countRoleGrantJobs("target")).toBe(0);
});
~~~

This illustrates **BFLA and privilege escalation**, not merely BOLA. Target role is a decision-influencing input. A generic **isTenantAdmin** guard is insufficient.

### 21.3. PDP error must not produce Permit

~~~typescript
it("fails closed when the PDP cannot evaluate export", async () => {
  await fixture.user("carol", "tenant-a", ["FinanceExporter"]);
  await fixture.reportAcl("R17", "carol", "report:export");
  await fixture.clearDecisionCaches();
  await fixture.pdpFaults.failNextEvaluation("TIMEOUT");

  const beforeJobs = await fixture.exportJobs();
  const response = await api.as("carol").post(
    "/reports/R17/exports",
    { format: "csv" }
  );

  expect(response.status).toBeGreaterThanOrEqual(400);
  expect(await fixture.exportJobs()).toEqual(beforeJobs);
  expect(await fixture.producedFilesFor("carol")).toHaveLength(0);
});
~~~

If the API distinguishes 503 (authorization unavailable) from 403 (policy deny), production tests should assert the exact contracted status code. The primary invariant is **no export created**.

### 21.4. Cached Permit rejected after ACL revocation

~~~typescript
it("invalidates stale Permit after ACL revocation", async () => {
  await fixture.reportAcl("R17", "alice", "report:read");
  const initial = await api.as("alice").get("/reports/R17");
  expect(initial.status).toBe(200);

  await fixture.revokeReportAcl("R17", "alice", "report:read");
  await fixture.waitForCommittedAclRevisionAtAllRelevantPEPs();

  const after = await api.as("alice").get("/reports/R17");
  expect([403, 404]).toContain(after.status);
  expect(JSON.stringify(after.body)).not.toContain("VISIBLE_D1");
});
~~~

`waitForCommittedAclRevisionAtAllRelevantPEPs` should check reliable revision acknowledgments or visibility markers rather than arbitrary sleeps. Where immediate revocation is required, tests must also probe races between revocation and commit instead of simply waiting for cache TTLs.

### 21.5. Export worker cannot abuse broad service privileges

~~~typescript
it("does not expand a delegated export job beyond actor scope", async () => {
  await fixture.user("carol", "tenant-a", ["FinanceExporter"]);
  await fixture.reportAcl("R17", "carol", "report:export");
  await fixture.allowedDepartments("carol", ["D1"]);
  await fixture.completeValidStepUp("carol", "report:export", "R17");

  const job = await api.as("carol").post(
    "/reports/R17/exports",
    { format: "csv" }
  );
  expect(job.status).toBe(202);

  await fixture.runExportWorkerForOperation(job.body.operationId);
  const file = await fixture.readExportFile(job.body.operationId);

  expect(file).toContain("VISIBLE_D1");
  expect(file).not.toContain("SECRET_D2");
  expect(await fixture.exportAuditActor(job.body.operationId))
    .toBe("carol");
});
~~~

Adapt this test if jobs enter `PENDING_APPROVAL` or if step-up binds to an operation ID minted after a preparation call. Never generate a single proof reusable across arbitrary exports. For products requiring execution-time recheck, add a test for **revoking after job creation and before worker execution**.

### 21.6. Concurrent revocation before privileged commit

~~~typescript
it("blocks a high-risk mutation after the actor loses permission", async () => {
  const command = await fixture.prepareRoleGrant({
    actorId: "erin",
    targetId: "target",
    tenantId: "tenant-a",
    targetRole: "Analyst"
  });

  const barrier = fixture.pauseBeforePrivilegedCommit(command.operationId);
  const pending = api.as("erin").post(
    "/admin/users/target/roles",
    command.payload
  );

  await barrier.waitUntilReached();
  await fixture.revokePermission("erin", "user:grant-role", "tenant-a");
  await barrier.release();

  const response = await pending;
  expect([403, 409, 412]).toContain(response.status);
  expect(await fixture.rolesOf("target")).not.toContain("Analyst");
});
~~~

Tests needing concurrency/fault-injection hooks belong strictly in **controlled test environments**; never add production endpoints that pause requests before commit. Expected outcomes depend on the chosen consistency invariant: if policy intentionally allows an already-authorized operation to finish, that must be an explicitly documented risk decision rather than accidental behavior.

### What these tests still do not prove

A suite like the above still leaves gaps: GraphQL nested fields, bulk operations, token audience/issuer, SSO, impersonation, signed URLs, policy approvals, logging privacy, and multi-region caches. Expand coverage using your entry-point inventory and risk register. A mocked PDP returning DENY unconditionally may pass tests while failing to prove the PEP calls the PDP properly; include integration layers exercising the real policy engine and backing data sources.

## 22. Case study: investigating an export bypass vulnerability

A SaaS reporting system runs with:

| Entity | Permissions/scope |
| --- | --- |
| Alice | Tenant A Analyst, reads R17 D1 only |
| Bob | Tenant A Analyst, no ACL on R17 |
| Carol | Tenant A FinanceExporter, has R17 ACL, exports D1 after step-up |
| Dave | Tenant B TenantAdmin |
| Report R17 | Belongs to tenant A, contains D1/D2, restricted classification |
| Worker | Service identity reading all report data for operational purposes |
| Policy v12 | Evaluates role, ACL, tenant, classification, step-up, and row scope |

Engineering refactors the export flow: the API creates a job after checking role FinanceExporter, the queue stores **`reportId`, `tenantId`, `userId`**, and the worker uses its DB credentials to read the entire report. Another update introduces a PDP cache keyed by **`role + reportId`** and returns 200 on PDP timeouts if a cached Permit exists.

### Exercises

1. Identify the key **assets**, **actors**, **entry points**, and **trust boundaries** in the export flow.
2. Why is checking the FinanceExporter role at the API insufficient?
3. If Carol is allowed D1 only, why can the worker export D2 even though the API received PERMIT?
4. If Bob shares Alice's role, what can a cache key of only `role + reportId` cause?
5. Dave modifies `tenantId` in the job payload to tenant A: what must the service verify?
6. If Carol loses permissions after job creation but before worker execution, may the export proceed?
7. If Carol's step-up proof for export E1 is reused for E2, what control is needed?
8. When the PDP times out while the cache holds a PERMIT from another context, what is the safe behavior?
9. If the worker produces a D1-only file yet the signed URL never expires, what risk remains?
10. Name at least five regression tests that would block these bypasses.
11. An engineer proposes adding a single priority-9999 DENY rule in the PDP to forbid cross-tenant access. Is that control enough?
12. After fixing the bugs, what information must the team add to audits and the risk register?

### Answers and explanations

**1.** Assets include report rows D1/D2 and export files. Actors include Carol, other users, API service, worker, and download principals. Key boundaries are client→API, API→PDP, API→queue, queue→worker, worker→database, and download URL→file store.

**2.** Roles reflect coarse functional rights only. The API must evaluate **resource ACL, tenant, classification, data scope, and obligations** for the specific `report:export` action.

**3.** The worker holds broad infrastructure privileges and dropped **`effectiveScope`** when dispatching the job or reading data. This is both a confused deputy and a PEP enforcement failure, even though the PDP returned a valid PERMIT for D1.

**4.** One PERMIT can be reused across subjects with different ACLs. Keys must include subject/tenant/action/resource/context and dependency versions, or bypass caching according to risk.

**5.** Never trust `tenantId` inside the job as authority. The worker/API must verify the actor, tenant membership, resource tenant, message provenance, operation, and delegated scope.

**6.** Depends on the revocation SLA policy. If **re-authorization at execution** is required, the worker must re-evaluate and block post-revocation. Never assume a job created while authorized retains rights indefinitely.

**7.** Bind proofs to actor/session/action/resource/operation, expiration, and consumed state; prevent replaying one-time proofs or reusing proofs across payloads.

**8.** **Fail closed** whenever permissions and freshness cannot be verified; never reuse a stale Permit from another subject/context. Any stale-Permit tolerance, if allowed, must be an explicit policy design rather than a fallback accident.

**9.** The file can continue to be downloaded or shared unintentionally. Enforce signed-capability scope/expiry, access logging, revocation mechanisms, and download authorization per product model.

**10.** Same role / different ACL; cross-tenant; D1 export excluding D2; PDP timeout fail closed; warm cache then revoke; worker recheck after job creation; step-up replay; signed URL expiry; job tampering; audit attribution.

**11.** Insufficient. Priority matters only within a combining algorithm; a higher-priority Permit or a path skipping the PDP can still bypass it. Tenant isolation requires guardrails, enforcement, and tests at every entry point.

**12.** Record real actor, effective subject, tenant, action, resource, policy version, scope, decision, obligations, job `operationId`, file outcome, and event provenance; update threat ID, root cause, preventive/detective controls, regression tests, residual risk, and owner.

## 23. Detection, logging, and response to suspected bypass

Preventive controls can contain bugs or be circumvented. **Detective controls** are needed to spot divergence between intended permissions and actual behavior.

### Useful signals

| Signal | What to investigate |
| --- | --- |
| Repeated BOLA/cross-tenant denials | Potential probing, client bug, or misconfigured automation |
| Export containing out-of-scope data | Possible flawed PEP/worker filtering |
| Role/ACL change lacking audit or authorization decision | Bypass execution path or broken audit pipeline |
| Service account invoking rarely used actions | Potential confused deputy or service compromise |
| Cached Permit used past revocation SLA | Cache invalidation or replica consistency failure |
| Divergent policy versions across PDP/PEP/worker | Mixed rollout, stale rules possibly active |
| Step-up/approval reused across operations | Potential replay or missing binding |
| Resource tenant mismatch between request and DB | Missing tenant enforcement or payload tampering |
| INDETERMINATE accompanied by COMMITTED action | Severe fail-open indicator |
| Unexpected downloads via signed URLs | Potential link leak or under-scoped download permissions |

Do not jump to confirming an attack from a single DENY; evaluate context, triage, and distinguish client bugs. Likewise, do not overlook **erroneous PERMITs** just because DENY rates stayed flat. Silent permission leaks rarely trigger direct alarms without correlating decisions, scopes, and outcomes.

### Minimum audit record for investigation

~~~json
{
  "eventType": "AUTHORIZATION_ENFORCEMENT",
  "schemaVersion": 1,
  "eventId": "evt-401",
  "requestId": "req-209",
  "operationId": "export-41",
  "actorId": "user-carol",
  "effectiveSubjectId": "user-carol",
  "serviceIdentity": "report-export-worker",
  "tenantId": "tenant-a",
  "action": "report:export",
  "resourceType": "report",
  "resourceRef": "R17",
  "decision": "PERMIT",
  "decisionSource": "PDP",
  "policyVersion": "v12",
  "scopeRef": "scope-d1",
  "obligationsSatisfied": true,
  "result": "EXECUTED_WITH_SCOPE"
}
~~~

**Never log secrets** such as access tokens, OTPs, private keys, raw export contents, or full policy traces containing sensitive data. Logs must contain **controlled evidence**, not copies of protected data. Audits must distinguish **decision** from **outcome**: a PERMIT whose export job failed must not log "file created successfully."

### High-level response steps

1. **Contain ongoing impact**: temporarily disable the export/endpoint or revoke relevant permissions per incident process.
2. **Preserve evidence**: audits, policy versions, revisions, request/operation IDs, resource states, and outbox events.
3. **Identify root cause**: policy logic, missing PEP check, job scope, token trust, cache, or TOCTOU.
4. **Estimate blast radius**: affected users, tenants, resources, timeframes, and data/side effects.
5. **Fix enforcement point** and add regression tests reproducing the exact bypass path.
6. **Deploy under control**, monitoring versions and revocation consistency.
7. **Post-incident review**: update threat model, risk register, owners, and policy-approval processes.

This is a high-level technical workflow; real incident decisions must follow organizational procedures and applicable obligations.

## 24. When to update the threat model

A threat model is not a write-once artifact. Revisit it when:

- Adding APIs, GraphQL resolvers, workers, export paths, or signed URLs.
- Changing tenant resolvers, resource ownership, group hierarchies, ACLs, or policy languages.
- Adding administrative roles, impersonation, delegation, or break-glass flows.
- Switching PDPs, combining algorithms, cache keys, TTLs, or invalidation mechanisms.
- Changing authentication/session models, service identities, or gateway principal propagation.
- Adopting new databases, query engines, or search indexes with different tenant-filtering semantics.
- Adding third-party integrations, webhooks, job queues, or cross-region replication.
- Modifying approval workflows, audit policies, or system-administration permissions.
- Discovering a fixed vulnerability, incident, pentest finding, or regression failure.

A review cycle can follow:

~~~text
Architecture change / policy change
  -> Update data flow + trust boundary
  -> Re-evaluate abuse cases / risk register
  -> Change preventive/detective controls
  -> Add or update negative regression tests
  -> Security approval + controlled rollout
  -> Monitor + retrospective feedback
~~~

### Acceptance criteria

Before marking a threat **mitigated**, require evidence: control code/config, tests exercising the actual execution path, verification of data scope and side effects, policy-approval records where applicable, plus monitoring/owners for any remaining residual risk. Never mark mitigated simply because one unit test returned 403.

## 25. Practical checklist: threat modeling authorization bypass

- [ ] Assets and security invariants defined across subject, action, resource, and context.
- [ ] Authentication, PDP decision, and PEP enforcement separated; login never equated to access.
- [ ] Trust boundaries mapped across client, gateway, API, PDP, repository, cache, queue, worker, file storage, and audit.
- [ ] All entry points inventoried: detail, list/search, GraphQL, CLI, bulk, export, signed downloads, webhooks, background jobs.
- [ ] Abuse cases built for BOLA/IDOR, BFLA, mass assignment, role escalation, cross-tenant, confused deputy, and impersonation.
- [ ] Client/job-payload tenant, owner, role, risk, MFA, and scope never trusted without authoritative verification.
- [ ] Server checks exact action permissions, object ACL/ownership, resource state, ABAC attributes, and tenant.
- [ ] PERMIT always carries effective data scope and obligations enforced by the PEP.
- [ ] NOT_APPLICABLE/INDETERMINATE and PDP/attribute-store/cache failures never default to PERMIT.
- [ ] Authorization caches use full keys, policy/ACL versions, revocation SLAs, and multi-instance handling.
- [ ] Sensitive mutations recheck/lock/CAS versions per consistency guarantees pre-commit; TOCTOU prevented.
- [ ] Workers and service-to-service calls never substitute workload rights for the initiating actor's business rights.
- [ ] Step-up, approvals, delegation, and temporary grants bind to subject/action/resource/operation, expiry, and revocation state.
- [ ] Role/ACL/policy management has dedicated admin permissions, SoD, approvals, and audits.
- [ ] Tests cover two tenants, two users sharing a role with different ACLs, different object scopes, D1/D2 data, and negative controls.
- [ ] Tests assert response metadata, DB state, files/jobs, and side effects—not merely HTTP codes.
- [ ] Regression tests exist for revocations, policy rollouts, cache hits, exception paths, worker retries, and concurrent commits.
- [ ] Audits capture real actor, tenant, action, resource, policy version, decision/outcome without exposing secrets.
- [ ] Every threat tracks risk, owner, preventive/detective controls, test evidence, and evaluated residual risk.
- [ ] Threat model updated whenever entry points, policies, identities, caches, tenants, data flows, or architectures change.

**Key takeaway:** Authorization bypass exists whenever **the intended authorization decision or condition is skipped, mis-evaluated, or not enforced all the way to where side effects occur**. Effective threat modeling progresses from assets and trust boundaries to concrete bypass paths, then converts them into **server-side controls, negative tests, data-scope checks, audit evidence, and risk-management workflows**. RBAC, ABAC, ACLs, and tenant isolation protect a system only when every access path enforces them accurately for each subject, action, resource, and context.
