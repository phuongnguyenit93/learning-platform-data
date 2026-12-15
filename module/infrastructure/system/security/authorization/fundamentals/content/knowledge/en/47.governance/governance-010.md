# Developer training: Training engineers to design, enforce, and test authorization

## 1. Why is developer training part of authorization governance?

Authorization is not merely a feature of the identity system. Permissions are decided and enforced in APIs, services, repositories, background jobs, search, exports, policy administration systems, and cloud deployment pipelines. A developer can introduce a vulnerability even after validating a JWT properly: for instance, `GET /documents/{id}` checks only that the user is logged in without verifying permission for **that specific document**, or an invoice approval API hides a button in the UI without protecting the endpoint.

**Developer training** in governance equips engineering teams with the skills, tooling, and habits to **build sound authorization decisions into every software change**. Effective training goes beyond a course or quiz. Results must appear in how permission specs are written, trust boundaries designed, PEPs/PDPs enforced, negative tests authored, pull requests reviewed, policy changes handled, and incidents investigated.

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, the focus is deciding access based on **subject, action, resource, and context**; distinguishing authentication from authorization; practicing **RBAC, ABAC, object-level authorization, and tenant isolation**, server-side enforcement, policy governance, auditing, and access vulnerability testing. Developer training must tie these concepts to the real software development lifecycle rather than teaching isolated definitions.

An example question that should become instinct during code review: **"Can this account perform this action on this exact object, within the current tenant and current context—and where has the server actually blocked unauthorized cases?"**

## 2. Observable learning outcomes

After training, developers must demonstrate these capabilities through code, designs, and tests:

| Capability | What developers must do | Assessment evidence |
|---|---|---|
| Distinguish authn/authz | Explain why a valid token is insufficient for access | Spot missing policy in a handler guarded only by `requireLogin`. |
| Model decisions | Name subject/action/resource/context and trust boundaries | Write a decision matrix and endpoint → action mapping. |
| Scoped RBAC | Bind permissions to roles scoped to tenant/org/project | Test tenant A admin denied access in tenant B. |
| ABAC | Use trusted attributes, resource state, MFA/sessions, and context | Negative tests for missing attributes, expired context, and `RESTRICTED`. |
| Object permissions | Check owner/ACL/relationships per resource | BOLA/IDOR test between two accounts in the same tenant. |
| Server enforcement | Place PEPs at every entry point and appropriate data layer | Prove `DENY`/`ERROR` creates zero side effects. |
| Policy & lifecycle | Review role/permission diffs, policy versions, rollout/rollback | Test suite demonstrating `ALLOW → DENY` and `DENY → ALLOW`. |
| Audit & ops | Log reason/version, handle caches/stale rights and fail closed | Trace a request via decision logs without exposing secrets. |
| Threat modeling | Spot confused deputy, trust-boundary bypass, BFLA | Write threat records and design mitigation tests. |

**Assessment principle:** watching videos or signing attendance proves participation, not the ability to prevent privilege bypasses. Evaluate directly on sample pull requests, buggy lab exercises, and negative integration tests.

## 3. A unified mental model for every engineering team

An authorization decision's inputs can be modeled as:

```json
{
  "subject": {
    "id": "user-17",
    "type": "user",
    "active_tenant_id": "tenant-A",
    "roles_in_tenant": ["editor"]
  },
  "action": "document:update",
  "resource": {
    "id": "doc-42",
    "tenant_id": "tenant-A",
    "owner_id": "user-17",
    "status": "DRAFT",
    "classification": "INTERNAL"
  },
  "context": {
    "mfa_level": 2,
    "request_channel": "api"
  }
}
```

This is an **illustrative server-normalized snapshot**, not a JSON body where clients self-declare identity, roles, or tenants. Subjects must come from trusted authentication and entitlement resolvers; resource metadata from repositories/authorization stores; sensitive context verified via appropriate mechanisms. Actions should be server-assigned per endpoint **business semantics**, never taken from a client-supplied `action` field.

```mermaid
flowchart TD
  A[Client request: untrusted data] --> B[Authentication: verify token/session]
  B --> C[Trusted principal + tenant membership]
  C --> D[Business service / PEP]
  E[Resource metadata + ACL from trusted source] --> D
  D --> F[PDP: subject/action/resource/context]
  F -->|ALLOW| G[Execute through guarded repository]
  F -->|DENY| H[Block; zero side effects]
  F -->|ERROR / INDETERMINATE| I[Fail closed + observe error]
  G --> J[Audit outcome + policy version]
  H --> J
  I --> J
```

An `ALLOW` does not guarantee the entire request is safe: if permissions change between check and data use (TOCTOU), repositories still need predicates/transactions or appropriate consistency mechanisms. Conversely, a policy `DENY` means nothing if an alternate entry point calls the update function while bypassing the PEP.

### Minimum rules to remember

1. **Deny by default:** without a valid permit rule, deny.
2. **Least privilege:** grant only needed actions/resources/scope.
3. **Every request, every relevant object:** check permissions for the action and actual target object.
4. **Server-side enforcement:** frontends aid UX; the server decides and blocks.
5. **Clear tenant and trust boundaries:** never reuse roles or identities outside verified scopes.
6. **Fail closed when permissions are unknown:** policy/metadata errors never turn into `ALLOW`.

## 4. Role-tailored curriculum, not one-size-fits-all

| Learner group | Core content | Signature hands-on lab |
|---|---|---|
| Backend/API developers | PEP/PDP, action mapping, object/tenant, fail closed, repositories | Fix endpoints with BOLA and BFLA; write integration tests. |
| Frontend/mobile developers | Permission-aware UI, never trusting client state, handling 401/403/404 | Call UI-hidden APIs directly, confirm backend rejects. |
| Platform/DevOps | IAM, workload identity, secret access, policy distribution, rollback | Review overly broad cloud roles, OIDC audience/scope, CI deploys. |
| Data/search/export developers | Row-level filtering, tenant/ACL, bulk access, caches, query cost | Stop search/export cross-tenant leaks; test counts/facets. |
| Tech leads/architects | Threat modeling, domain permissions, policy governance, availability trade-offs | Draw DFDs, define trust boundaries, set freshness contracts. |
| Reviewers/security champions | Policy diff review, negative tests, exceptions, audit, risk acceptance | Review PRs with subtle bypasses, propose blocking tests. |

Teams share the **subject/action/resource/context vocabulary**, while each role exercises distinct testing scenarios. Frontend engineers learn why hiding buttons neither grants nor blocks access; worker engineers learn why strong service-account credentials cannot perform arbitrary user actions; reviewers read policy diffs to spot permission expansion across tenants or objects.

## 5. Suggested four-stage training track

The track below is an **organizational example**, scalable up or down to match product complexity and risk. Do not treat specific weeks or hours as a universal standard.

| Stage | Topics | Required deliverable |
|---|---|---|
| **1. Foundations** | Authentication vs. authorization, RBAC/ABAC, tenant/object, action mapping | Decision matrix for a real use case; distinguish BFLA/BOLA. |
| **2. Secure implementation** | Trusted principals, PEP/PDP, repository guards, fail closed | Pull request fixing a broken handler plus automated tests. |
| **3. Threat modeling & operations** | Trust boundaries, confused deputy, queues/caches, policy versions, audits | DFD + threat record + policy rollout/rollback plan. |
| **4. Review & assessment** | Security code review, integration tests, adversarial assessment | Lab bypass discovered, fixed, and verified by reviewer. |

Each stage should share **one consistent application scenario** (e.g., a multi-tenant document system) so learners trace relationships from API, DB, and workers to audits. Include short checkpoints after each stage and a capstone demonstrating end-to-end competency.

### Training governance responsibilities

- **Engineering managers/tech leads:** allocate practice time and ensure engineers building sensitive features meet competency requirements.
- **Security teams or security champions:** maintain policy templates, labs, grading criteria, and assist reviewing high-risk changes.
- **Platform teams:** provide authz libraries, test templates, audit/CI tooling, and safe sandbox practice environments.
- **Developers:** document permission assumptions in PRs, write negative tests, and update permission models when business logic changes.
- **Policy owners/business owners:** confirm who *should* have access, especially exceptions and `DENY → ALLOW` changes, rather than leaving developers to guess business intent.

## 6. Exercise 1: Spotting BFLA directly in code

The following Express example is **intentionally insecure**:

```ts
// INSECURE: valid login does not mean permitted to approve invoices.
app.post("/api/invoices/:id/approve", requireAuthenticated, async (req, res) => {
  const invoice = await invoiceRepository.findById(req.params.id);
  if (!invoice) return res.sendStatus(404);

  await invoiceRepository.updateStatus(invoice.id, "APPROVED");
  return res.sendStatus(204);
});
```

Questions learners must answer:

- What action is this feature performing? How does `invoice:approve` differ from `invoice:read`?
- Is the `approver` role scoped to the invoice's tenant? Can a `viewer` call this URL directly?
- If policy bars creators from self-approving, where is that checked?
- What if the invoice belongs to another tenant, is already approved, or is locked?
- If status changes between load and update, is there a TOCTOU or double-approval risk?

**Technical answer:** add a server-side PEP checking exact permissions and object/tenant/context, plus repository state protection at update time. Never "fix" it by adding `if (req.body.role === 'admin')`; clients control the body. User roles must come from trusted sources and be evaluated within tenant/resource scope.

## 7. Safer implementation pattern: Separating policy and enforcement

The TypeScript below illustrates the **contract** connecting authentication, business service, PDP, data access, and audit. The `policyEngine`, `invoiceRepository`, `authorizationAudit`, and exception adapters are unimplemented placeholders requiring production error/transaction handling.

```ts
type Principal = {
  subjectId: string;
  activeTenantId: string; // from server, verified membership
};

type InvoiceSnapshot = {
  id: string;
  tenantId: string;
  createdBy: string;
  status: "PENDING" | "APPROVED" | "CANCELLED";
  authzVersion: number;
};

type Decision = {
  effect: "ALLOW" | "DENY" | "ERROR";
  reasonCode: string;
  policyVersion: string;
};

async function approveInvoice(
  principal: Principal,
  invoiceIdFromRoute: string,
  requestId: string
) {
  // Resource ID comes from client; metadata must come from trusted source.
  const invoice: InvoiceSnapshot | null =
    await invoiceRepository.readAuthorizationSnapshot(invoiceIdFromRoute);
  if (!invoice) throw new NotFoundError();

  let decision: Decision;
  try {
    decision = await policyEngine.evaluate({
      subject: principal,
      action: "invoice:approve", // never taken from request body
      resource: invoice,
      context: { operation: "approval" }
    });
  } catch {
    decision = {
      effect: "ERROR",
      reasonCode: "POLICY_UNAVAILABLE",
      policyVersion: "unknown"
    };
  }

  await authorizationAudit.recordDecision({
    requestId,
    actorId: principal.subjectId,
    action: "invoice:approve",
    invoiceId: invoice.id,
    tenantId: invoice.tenantId,
    effect: decision.effect,
    reasonCode: decision.reasonCode,
    policyVersion: decision.policyVersion
  });

  // PEP blocks both DENY and ERROR before any side effects.
  if (decision.effect === "ERROR") throw new ServiceUnavailableError();
  if (decision.effect !== "ALLOW") throw new ForbiddenError();

  // Snapshot may go stale; conditional DB update prevents races.
  const updated = await invoiceRepository.approveIfCurrent({
    id: invoice.id,
    tenantId: principal.activeTenantId,
    status: "PENDING",
    authzVersion: invoice.authzVersion,
    creatorNotEqualTo: principal.subjectId
  });
  if (!updated) throw new ConflictOrForbiddenError();
  return updated;
}
```

For this pattern to **genuinely** protect the business process, `policyEngine.evaluate` must check `invoice:approve` role/permission **in the exact tenant**, resource status, self-approval prohibition, applicable ABAC attributes, and explicit denies. `approveIfCurrent` must enforce passed predicates **within the same operation/transaction**, verify affected row counts, and cause no side effects before permissions hold. If policy depends on owner/ACL or membership data that may change concurrently, the repository/transaction must also ensure those authorization conditions remain valid at update time.

Example SQL for state and tenant conditions:

```sql
UPDATE invoices
SET status = 'APPROVED', authz_version = authz_version + 1
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant_id
  AND status = 'PENDING'
  AND authz_version = :checked_authz_version
  AND created_by <> :verified_subject_id;
```

This SQL **does not check the `invoice:approve` permission itself**; that belongs to the PDP/PEP prior to the update. Emphasize this in code reviews to counter the fallacy "having `tenant_id` in WHERE is complete authorization." Exception and error mapping (`403`, `404`, `409`, `503`) must follow the API contract while concealing resource existence where required.

## 8. Exercise 2: Decision matrices and negative tests

A developer is assigned `document:update`. Before coding, they must specify the business policy, e.g.:

```text
Update permitted when:
  subject.active == true
  AND subject.tenant == resource.tenant
  AND (subject.id == resource.owner OR role_in_tenant == editor)
  AND action == "document:update"
  AND resource.status == DRAFT
  AND (resource.classification != RESTRICTED OR mfa_level >= 2)
```

This policy is an **educational example**, not a universal rule for every product. Next, build contrast cases:

| Case | Change from valid request | Expected |
|---|---|---|
| Owner in right tenant, `DRAFT` doc, no role | Owner branch permits | `ALLOW` |
| Editor in right tenant, non-owner | Role branch permits | `ALLOW` |
| Viewer, non-owner | Lacks update permission | `DENY` |
| Owner in wrong tenant | Tenant condition fails | `DENY` |
| Editor in right tenant, action `document:delete` | Action mismatch | `DENY` |
| Owner on `ARCHIVED` resource | Invalid status | `DENY` |
| Owner on `RESTRICTED` doc, MFA level 1 | ABAC context unmet | `DENY` |
| Owner on `RESTRICTED` doc, MFA level 2 | MFA threshold met | `ALLOW` |
| Entitlement resolver timeout | Permission unverifiable | `ERROR`/fail closed |
| Role just revoked or owner just changed | Old snapshot no longer valid | Do not continue unauthorized update |

**Best practice:** each `DENY` case changes **only one condition** from a valid case. If a test fails tenant, role, and status simultaneously, it keeps passing even if one guard gets deleted. That weakens security regression coverage.

### Vitest: Testing policy logic independent of HTTP

```ts
import { describe, it, expect } from "vitest";
import { evaluateDocumentUpdate } from "./document-update-policy";

const validInput = () => ({
  subject: {
    id: "user-1", tenantId: "tenant-A", active: true,
    rolesInTenant: ["editor"], mfaLevel: 2
  },
  action: "document:update",
  resource: {
    id: "doc-42", tenantId: "tenant-A", ownerId: "user-2",
    status: "DRAFT", classification: "INTERNAL"
  }
});

describe("document:update authorization", () => {
  it("allows valid editor to update document", () => {
    expect(evaluateDocumentUpdate(validInput()).effect).toBe("ALLOW");
  });

  it("blocks tenant A editor on tenant B resource", () => {
    const input = validInput();
    input.resource.tenantId = "tenant-B";
    expect(evaluateDocumentUpdate(input).effect).toBe("DENY");
  });

  it("blocks viewer when not owner", () => {
    const input = validInput();
    input.subject.rolesInTenant = ["viewer"];
    expect(evaluateDocumentUpdate(input).effect).toBe("DENY");
  });

  it("blocks RESTRICTED document update without sufficient MFA", () => {
    const input = validInput();
    input.resource.classification = "RESTRICTED";
    input.subject.mfaLevel = 1;
    expect(evaluateDocumentUpdate(input).effect).toBe("DENY");
  });
});
```

`evaluateDocumentUpdate` is a lab interface, not a pre-built library. Unit tests prove **the PDP returns the right decision**; integration tests must also prove endpoints **invoke the PEP** and `DENY` creates no records, events, or files. Assert more than HTTP `403`: inspect DB state, audits, and outboxes.

## 9. Exercise 3: Identifying vulnerabilities at trust boundaries

A practical lab should use a sandbox and synthetic data with at least **two users in one tenant, two tenants, one service account, and one worker**. Learners find and fix these seeded bugs:

| Seeded flaw | Illustrative attack path | Expected mitigation |
|---|---|---|
| **BOLA/IDOR** | User A swaps `documentId` to read user B's object | Server-side owner/ACL/tenant check; negative integration tests. |
| **BFLA** | Viewer directly calls UI-hidden `invoice:approve` endpoint | Action-specific permissions and service-level PEP. |
| **Cross-tenant RBAC** | Tenant A admin accesses tenant B resource | Tenant-bound roles; check trusted resource tenant. |
| **Client-controlled role** | JSON body claims `role=admin` or `isAdmin=true` | Never derive permissions from unverified inputs. |
| **Confused deputy** | Export worker uses broad credentials for user-sent tenant ID | Authorize requester, bind job/action/resource/tenant, recheck in worker. |
| **Stale authorization cache** | Role revoked while cached `ALLOW` not invalidated | Permission versioning/revocation mechanics, post-revoke tests. |
| **Fail-open** | PDP times out and code returns `true` to prevent errors | Fail closed, observe `ERROR` separately from `DENY`. |
| **Policy drift** | One service runs stale policy allowing a newly banned action | Version/distribution contract, detect mismatch and block sensitive paths. |

### Writing a concise threat record per flaw

```yaml
threat_id: AUTHZ-TRAIN-01
asset: customer document data
entry_point: GET /documents/{id}
attacker: authenticated user of tenant-A
trust_boundary: client-supplied document ID -> server repository
failure: endpoint checks login but not object/tenant permission
impact: unauthorized disclosure via BOLA/IDOR
mitigation:
  - resolve trusted principal and resource metadata
  - authorize document:read for exact resource and tenant
  - enforce repository guard and default deny
verification:
  - same-tenant other-owner negative test
  - cross-tenant negative test
  - no body/data leakage and audit evidence
```

This is a **training fixture**, not a report on a live system. Labs should conclude with learners **proving the fix via tests** rather than merely proposing code snippets.

## 10. Code review checklist and PR input contract

To keep training alive after class, embed authorization questions into PR templates for changes affecting identity, routes, data, tenants, roles/permissions, policies, or jobs:

```markdown
### Authorization impact
- [ ] Business action and resource type identified.
- [ ] Subject/tenant/context come from trusted sources.
- [ ] Server-side PEP present at every entry point (API, worker, batch, export).
- [ ] RBAC/ABAC policies and object/tenant checks applied.
- [ ] DENY/ERROR produce zero side effects; default deny preserved.
- [ ] Repository protects permissions at data-use time (TOCTOU where needed).
- [ ] Positive/negative tests included, covering cross-tenant and BOLA/BFLA.
- [ ] Role/policy changes include behavior diffs and proper approvals.
- [ ] Caches/audits/secrets create no leaks or stale ALLOWs.
```

Checklists are **reminders**, not automatic proof that security is right. Reviewers must trace the actual flow: request → identity → policy → service → DB → event/response. Especially for privileged features, read the `ALLOW` conditions, explicit `DENY`s, tenant bounds, and object permissions—not just an `authorize()` middleware name.

### Distinguishing "code works" from "business policy is right"

An evaluator returning `ALLOW` faithfully per code may still be business-wrong if the business owner intended `viewer` not to export or approvers not to self-approve. Developers must attach **product/security-confirmed decision matrices** to PRs rather than deriving expected test outputs solely from existing implementation.

## 11. Training on policy and entitlement change management

Editing a policy is not just editing an expression. Moving `documents.read@v4` to `v5` can widen or narrow permitted subjects. Developers must know at least these steps:

1. **Document business rationale:** which action/resource/tenant rights change, who requested, and who approved.
2. **Compare behavior:** detect `DENY → ALLOW` (privilege expansion) and `ALLOW → DENY` (revocation/blocking).
3. **Preserve immutable artifacts:** policy ID/version, hashes, and activation revisions enable tracing decisions.
4. **Validate and test:** unit tests, integration tests, policy-specific deny invariants, tenant isolation.
5. **Controlled rollout:** stage/shadow/canary where suitable, watching decision diffs and error rates.
6. **Audit and safe rollback:** rolling back to an old version may reopen vulnerabilities; assess risk with new revisions/approvals.
7. **Update caches/entitlements:** role/ACL/owner/tenant changes without policy version changes can still stale old `ALLOW`s.

Developers must also distinguish **policy logic versions** from **entitlement/resource authorization versions**. For instance, `user-17` loses `editor` in tenant A while the policy version stays unchanged. A cache key containing only `policy_version` fails to reflect updated entitlements. Sensitive operations may require fresh lookups or confirmed invalidation.

## 12. Performance and availability must still respect permissions

A developer under latency pressure may want to skip the PDP on list paths or "temporarily allow on authorization service timeouts." Those are unsafe optimizations.

| Scenario | Risky choice | Training guidance |
| --- | --- | --- |
| Listing 10,000 objects | Load all then filter in frontend, or `LIMIT` before authz | Exact query pushdown preserving semantics, or hybrid candidate + batch PDP; leak no counts/facets. |
| Remote PDP slow | Default `ALLOW` to avoid outage | Fail closed, tune timeouts/retries; measure latency and cache safely. |
| Role just revoked | Keep using cached `ALLOW` until long TTL expires | Invalidation/versioning/freshness contract meeting revocation requirements. |
| New policy distributes slowly | Nodes run old policy indefinitely | Policy distribution/activation revision, strict or bounded freshness by risk. |
| Shared permissions across services | Check only at API gateway, skip in workers | Clear trust boundaries and PEPs on every protected execution path. |

Training should have learners measure **both latency and correctness**; a fast API leaking cross-tenant data is a security flaw, not a performance win. On `ERROR`, systems may return service errors (`503`) rather than misreporting lack of user permission (`403`) for operational clarity, yet must **never execute unauthorized actions**.

## 13. Auditing, observability, and incident response for developers

When investigating a denied request, developers must trace **permission decisions** without logging (and being barred from logging) tokens or sensitive data. Illustrative event:

```json
{
  "event_type": "AUTHORIZATION_DECISION",
  "request_id": "req-82",
  "subject_id": "user-17",
  "action": "document:update",
  "resource": { "type": "document", "id": "doc-42" },
  "tenant_id": "tenant-A",
  "policy_id": "documents.update",
  "policy_version": "v5",
  "decision": "DENY",
  "reason_code": "TENANT_MISMATCH",
  "enforcement_point": "DocumentService.update",
  "result": "BLOCKED"
}
```

In an incident-review exercise, learners must answer: are actor/subject accurate? Was the action server-assigned? Where did resource/tenant come from? Which policy version was active? Did `DENY` block DB/events? Do search/export/job paths execute the same action without a PEP? A single `DENY` event **does not** prove an attack; cross-check context and recent permission changes.

Similarly, on anomalous `ALLOW`s, inspect entitlement/resource/policy snapshots and data-access timestamps. Logs must omit raw JWTs, cookies, secrets, document contents, or personal attributes unneeded for investigation. Read access to audit logs must also be governed by appropriate RBAC/tenant policies.

## 14. Competency assessment: Never measure by training hours alone

Assessments should publish a **rubric** upfront reflecting risks developers actually manage. Example:

| Level | Observable behavior | Sample assessment |
|---|---|---|
| **Awareness** | Accurately explains authn vs. authz, BOLA vs. BFLA, default deny | Spots bugs in sample code reviews. |
| **Guided practice** | Writes decision matrices, adds PEPs and simple negative tests | Fixes `GET /documents/{id}` missing owner/tenant checks. |
| **Independent implementation** | Protects multiple entry points, handles entitlements/ACLs, TOCTOU, errors, audits | Completes secure update/export PR in sandbox. |
| **Review/design** | Finds policy ambiguities, races/stale rights, confused deputies, rollout risks | Reviews threat models and challenges `DENY → ALLOW` diffs. |

A final practical assessment should enforce **mandatory** pass criteria: no cross-tenant privilege leaks, no BOLA/BFLA on main paths, PEP blocks `DENY` and `ERROR`, negative tests pass, and zero side effects after denial. Secondary criteria can score audit quality, performance, maintainability, and documentation.

Aggregate scores **must not offset** a critical vulnerability: a learner with great code style must still fix their submission if an endpoint lets regular users approve invoices. Specific passing thresholds are set by the organization per system and role rather than assuming one universal cutoff fits every project.

### Evidence to retain

- Pull requests/lab submissions and policy versions used.
- Test matrices, unit/integration test results, negative cases.
- Review comments explaining root cause and fix, not just "approved."
- Remediation and retest results after bugs are found.
- Lists of unmet competencies for targeted coaching.

Retain only necessary evidence with proper access control and retention periods; never build an archive of live tokens or production data as training material.

## 15. Measuring program effectiveness and refresher training

A governance program can track metrics **that discourage gaming**:

| Metric | What it reflects | Interpretation caveat |
|---|---|---|
| Mandatory lab completion rate | Learners practiced | Does not prove production apps are secure. |
| % sensitive PRs with decision matrices/negative tests | Controls entering SDLC | Checklists/tests can still encode wrong business policy. |
| Pre-release BOLA/BFLA defects caught | Early detection capability | Initial spikes may reflect better reviews, not worse quality. |
| Time to fix confirmed authz bugs | Remediation capacity | Depends on risk/resources; never hide unreported bugs. |
| % sensitive actions covered by PEP/audit | Enforcement coverage | Must inspect workers, exports, search, and legacy paths. |
| Revoke/fail-closed drill outcomes | Behavior under state/system changes | One passing run does not prove every region/tenant is covered. |

Establish a **learning loop**: real issue or pentest finding → root-cause analysis → update shared rules/code templates/labs → coach affected teams → re-verify with regression tests. Run refresher sessions when introducing new policy engines, multi-tenant models, delegation workflows, permission incidents, or major architectural shifts.

When a flaw is found, prioritize **fixing systems and tooling** (shared authz libraries, linters, CI tests, review templates) alongside training, rather than merely telling individuals to "be more careful." Governance succeeds when the secure workflow is also the easiest workflow to follow correctly.

## 16. Capstone lab: An export feature with three vulnerabilities

A SaaS system exposes `POST /reports/{id}/export`. User `user-A` holds role `viewer` in `tenant-A` with no export permission. The API checks a valid session and puts `{ tenantId: req.body.tenantId, reportId: req.params.id, requestedBy: req.body.userId }` onto a queue. A worker runs under a service account permitted to read all tenants, loads data, builds a CSV, and stores a download URL on the job record. The download endpoint checks only whether the user is logged in.

**Learner tasks:**

1. Identify at least **three distinct authorization vulnerabilities** and the trust boundaries involved.
2. Define actions and policies using subject/action/resource/context for **job creation**, **job execution**, and **file download**.
3. Propose safeguards ensuring privileges do not escalate when the worker uses service credentials.
4. Write at least six negative tests; verify no CSV with unauthorized data and no valid download URL are produced on denials.
5. Design auditing across requester, worker actor, resource/tenant, policy version, decision, and execution outcome.

### Suggested answers and review criteria

- **BFLA:** export creation API checks login only, failing to check `report:export` permission.
- **BOLA/cross-tenant:** client-supplied `reportId` and `tenantId` can target another user's or tenant's report.
- **Identity spoofing:** `requestedBy` in the body does not prove who initiated the job.
- **Confused deputy:** the worker uses broad technical privileges to act on operations the requester is barred from; queue payloads are not self-proving authorization.
- **Broken download authorization:** any logged-in user can download someone else's export file if they guess or obtain the URL/ID.
- **Stale rights/TOCTOU:** permissions may be revoked after job creation yet before the worker accesses data.

Sound design: the API uses verified principal/tenant, checks `report:export` on the real report, and creates a server-side job binding requester/action/tenant/report and policy/authorization context. The worker authenticates the job source, checks permission validity at execution time per business contract, and constrains DB queries; files stay private, downloads run through a dedicated PEP, and URLs are appropriately bounded. Test cases: viewer calling export, modifying `tenantId`, swapping report IDs same/cross-tenant, spoofing `requestedBy`, replaying jobs, revoking roles pre-execution, PDP outage, and another user downloading files. **In every denied case, verify zero unauthorized side effects**, not just HTTP status.

## 17. Checklist for sustainable developer training

1. **Mandatory baseline:** authn vs. authz; subject/action/resource/context; RBAC/ABAC/object/tenant; default deny and server-side enforcement.
2. **Learn via real code with synthetic data:** labs on BOLA/BFLA, workers/queues, caches, policy changes, audits, and PDP failures.
3. **Role-based tracks:** backend, frontend, platform, data, architects, and reviewers have tailored goals/labs.
4. **Embed in workflow:** PR templates, route-to-action maps, decision matrices, and CI negative integration tests.
5. **Clear ownership:** business/policy owners confirm permissions; tech leads and security champions maintain guides and reviews.
6. **Evidence-based competency:** code fixes, tests, threat records, impact explanations—never attendance sheets for skills.
7. **Include operational realities:** policy versioning/distribution, entitlement freshness, fail closed, caches, audits, and incident response.
8. **Continuous updates:** feed bug/incident/pentest lessons into shared libraries, pipelines, and risk-based refreshers.

**Developer training** is a governance measure that turns authorization knowledge into **the team's ability to design, write, review, and verify behavior**. The end goal is not memorizing RBAC or ABAC labels, but ensuring every sensitive function and object is checked by explicit policy against trusted data, at the right trust boundary, via a server-side PEP, backed by test evidence proving unauthorized access is truly blocked.
