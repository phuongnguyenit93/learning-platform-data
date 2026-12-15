# Policy review — Reviewing authorization policies

> **Chapter:** Policy management  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS` — master authorization fundamentals by **subject, action, resource, context**; distinguish authentication from authorization decisions; practice RBAC, ABAC, object-level and tenant-level permissions, server-side enforcement, policy management, auditing, and access testing.

An authorization policy may be valid when created yet become unsuitable as a product adds features, an organization restructures, resources change ownership, or new permissions are granted. **Policy review** is an evidence-backed review process to verify whether the current policy and proposed changes properly enforce security requirements, least privilege, and do not open unauthorized access paths.

Example: in a multi-tenant SaaS system, the development team proposes allowing the `analyst` role to export CSV reports. If reviewers only check that this role holds `reports:read`, the change could expand paginated reading into exporting entire reports, including rows belonging to other tenants or sensitive columns. An effective review catches the difference between `read` and `export`, questions data scope, checks server-side enforcement, and requires negative tests before approval.

## 1. Learning objectives

After this lesson, learners can:

1. Explain the purpose, scope, and outputs of policy review in the authorization management lifecycle.
2. Review policies under the **subject–action–resource–context** model, combining RBAC, ABAC, object permissions, and tenant boundaries.
3. Evaluate the correctness of `allow`/`deny`, default deny, precedence rules, conflicts, and least privilege.
4. Verify policies using permission matrices, test data, negative test cases, and impact simulations prior to release.
5. Organize workflows for proposals, independent reviews, approvals, versioning, deployment, rollback, auditing, and periodic reviews.
6. Distinguish flaws in **policy definition** from errors in **policy enforcement** at the API, database, worker, or cache layer.

## 2. What is policy review?

A **policy** is a set of rules determining who can perform which action on which resource under specific conditions. Policies may be expressed as configurations, database records, regulatory documents, or code (policy as code), and then enforced by application systems.

**Policy review** is a structured evaluation before or after a policy change to confirm:

- **Business alignment:** granted permissions serve an approved business purpose.
- **Least privilege:** no actions or data scopes broader than necessary are granted.
- **Resource isolation:** tenant, owner, project, group, row, and column boundaries are preserved.
- **Contextual conditions:** constraints such as data classification, MFA, account status, expiration, and access purpose are evaluated properly.
- **Denial rules:** behavior on missing information or conflicts is consistent, following fail-safe denial policies.
- **Enforceability and verifiability:** server-side enforcement points, tests, and audits confirm the policy actually takes effect.
- **Change governance:** an owner, approvers, version, effective timestamp, and rollback path exist.

Policy review is part of **policy management**, not merely inspecting a configuration file. An accurately written rule still fails to protect data if the API skips its authorization check.

### 2.1. Distinguishing related activities

| Activity | Core question | Example |
|---|---|---|
| **Policy design** | Which authorization rules should apply? | Designing `reports:export` separately from `reports:read` |
| **Policy review** | Are current/proposed rules accurate, tight enough, and enforceable? | Reviewing the impact of letting `analyst` export CSVs |
| **Access review / recertification** | Which users/services currently hold grants, and are they still needed? | Checking who currently holds the `tenant_admin` role |
| **Implementation review** | Does the PEP enforce the policy accurately at server, database, and worker layers? | Verifying `GET /reports/{id}` checks the tenant |
| **Audit** | Who actually requested what, and how did the system decide? | Tracing a report export decision and its policy version |

These activities complement one another: an access review can uncover overly broad role grants and trigger a policy fix; a policy review can mandate additional tests or application enforcement checks.

## 3. Unit of evaluation: subject, action, resource, context

Model each request at the Policy Enforcement Point (PEP) as:

```text
request = {
  subject: user / service identity and trusted attributes,
  action: requested operation,
  resource: resource type, ID, and metadata,
  context: active tenant, time, MFA, purpose, classification...
}
decision = policy.evaluate(request)
```

Outputs may include `allow`/`deny`, reason, policy version, and effective scope (rows/columns) or mandatory obligations. When reviewing, do not merely ask "does this role have permission?", because decisions can depend on request data and runtime context.

| Component | Examples to inspect in review | Common mistakes |
|---|---|---|
| **Subject** | User in tenant A, role `analyst`, active account | Trusting client-sent role/tenant, suspended accounts retaining access |
| **Action** | `reports:read`, `reports:export`, `roles:assign` | Using `read` permission to allow `export` |
| **Resource** | Report 42 in tenant A, owner X, label `restricted` | Comparing only IDs without checking owner or ACL |
| **Context** | Fresh MFA, export purpose, time, approval | Checking a condition once without re-evaluating when needed |
| **Effective scope** | Only South region rows, columns `id`, `amount` | Allowing full-table downloads or returning extra sensitive fields |
| **Obligation** | Event auditing, export quotas, file expiration | Decision is `allow` but attached obligations are not enforced |

### RBAC, ABAC, and object/tenant checks in review

- **RBAC:** inspect which roles hold which permissions; check for role creep over time; verify changes do not cause unintended inherited permissions.
- **ABAC:** verify subject, resource, and context attributes come from trusted sources; check whether conditions use overly broad OR logic or make unsafe defaults for missing values.
- **Object-level authorization:** check whether the user has rights on **each** resource via owner/ACL or business relations; prevent horizontal privilege escalation (BOLA/IDOR).
- **Tenant isolation:** inspect tenant relationships of subject, resource, and queries; even a tenant A admin must not automatically read tenant B.
- **Row/column scope:** if the policy returns an allowed scope, the data layer and response serializer must enforce those limits—not just hide UI buttons or columns.

An approved policy must never rely on the assumption that API clients will faithfully send the right tenant, or that hard-to-guess IDs suffice to prevent unauthorized access.

## 4. Criteria for reviewing a high-quality policy

| Criterion | Reviewer's question | Required evidence |
|---|---|---|
| **Purpose and scope** | What job does the permission serve? Which resources/actions are in scope? | Ticket, business description, owner |
| **Least privilege** | Is the scope or role broader than required? | Before–after matrix, list of affected users/clients |
| **Deny by default** | What happens if a rule or attribute is missing? | Unknown action/resource/subject tests |
| **Separation of duties** | Can the requester self-approve or self-elevate? | SoD rules, approval workflow |
| **Tenant/object boundaries** | Can any path bypass tenant, owner, or ACL checks? | Cross-tenant tests, BOLA tests, database queries |
| **Data classification** | Do `restricted` rows/columns have extra checks? | Field scope, sensitive data tests |
| **Cross-entrypoint consistency** | Do REST, GraphQL, jobs, exports, and webhooks use the same policy? | PEP inventory, integration tests |
| **Revocability** | When do revocations take effect, and how is caching handled? | TTL/version/invalidation, revocation tests |
| **Auditability** | Do decisions have reasons and versions for traceability? | Sample audit events, correlation IDs |
| **Recoverability** | Can a faulty change be rolled back safely? | Signed/approved versions, rollback runbook |

There is no single checklist for every system. A `view-public-catalog` permission can use a lighter process than `roles:assign`, `delete-tenant`, or `export-sensitive-data`. What matters is that **review rigor scales proportionally with risk**.

### 4.1. Question groups that must be answered clearly

1. **Who gains permissions?** Existing users, groups, service accounts, all members of a role, or new tenants? Does the policy apply to subjects that do not yet exist at review time?
2. **Which actions increase or decrease?** Read, update, delete, export, share, or grant permissions? Similarly named functions carry different risks.
3. **Which resources are affected?** Individual objects, datasets, projects, tenants, global system, or sensitive resources?
4. **Which contextual limits apply?** MFA, account state, purpose, expiration, IP/network, or approvals?
5. **Who can edit policies or roles?** Are privilege escalation, self-granting, approval loops, and uncontrolled "break glass" paths prevented?
6. **What if dependencies fail?** When the PDP, ACL store, or attribute provider is unavailable, does the PEP fail closed or rely on stale `allow` decisions?
7. **Could this change expand permissions accidentally?** For example, a new policy adds a rule yet drops the tenant check in an OR branch.

## 5. Permission matrix and before–after change analysis

Reviews should start with a matrix of **expected decisions**, not only policy source code. Assume a SaaS reporting platform has two tenants A and B, and roles `viewer`, `analyst`, and `tenant_admin`.

| Subject | Action | Resource/context | Expected decision |
|---|---|---|---|
| Viewer A | `reports:read` | Internal public report in tenant A, valid ACL | Allow |
| Viewer A | `reports:export` | Tenant A report | Deny |
| Analyst A | `reports:export` | Tenant A report, granted rows/columns, valid purpose | Allow within scope |
| Analyst A | `reports:export` | Tenant B report | Deny |
| Analyst A | `reports:export` | Prohibited column `customer_phone` | Deny out-of-scope request |
| Tenant admin A | `users:role:assign` | Assign role within tenant A, not exceeding own privileges | Conditional |
| Tenant admin A | `users:role:assign` | Assign `platform_admin` or assign tenant B role | Deny |
| Reporting service | `reports:generate` | Assigned tenant with a valid job | Conditional |
| Reporting service | `reports:download` | Another user's private file without delegation | Deny |

When asked to "let analysts export reports", reviewers must compare the **sets of allowed requests before and after the change**, especially those touching sensitive data:

```text
newlyAllowed = Allow(after) - Allow(before)
newlyDenied  = Allow(before) - Allow(after)
```

If the change intends to grant permissions only to tenant A analysts, any `newlyAllowed` outside `tenant_A ∩ approved_reports ∩ approved_rows ∩ approved_columns` is a signal requiring investigation.

For complex policies, enumerating infinite requests is impossible; combine representative test tables, property tests, static checks, anonymized/sanitized real data, and impact simulation across recorded decisions.

## 6. Example: review catching a broken OR condition

Suppose a policy change is proposed:

```ts
// INCORRECT EXAMPLE: the analyst role branch omits the tenant check.
function canReadReport(user: User, report: Report): boolean {
  return user.role === "analyst" ||
    (user.tenantId === report.tenantId && report.ownerId === user.id);
}
```

Whenever `user.role === "analyst"` is true, the user can view **every** report, including reports belonging to other tenants. This logic flaw is caught by reviewing subject, resource, and tenant boundaries simultaneously.

An illustrative version that is easier to review:

```ts
type Subject = {
  id: string;
  tenantId: string;
  active: boolean;
  roles: Set<"viewer" | "analyst" | "tenant_admin">;
  regionIds: Set<string>;
};

type Report = {
  id: string;
  tenantId: string;
  ownerId: string;
  regionId: string;
  classification: "internal" | "restricted";
  allowedReaders: Set<string>;
};

type Context = { mfaFresh: boolean };

type Decision =
  | { allow: false; reason: string }
  | { allow: true; allowedColumns: readonly string[] };

function reviewableReadPolicy(
  subject: Subject,
  report: Report,
  context: Context
): Decision {
  // Blocking conditions always take effect before allow branches.
  if (!subject.active) {
    return { allow: false, reason: "inactive_subject" };
  }
  if (subject.tenantId !== report.tenantId) {
    return { allow: false, reason: "cross_tenant" };
  }
  if (report.classification === "restricted" && !context.mfaFresh) {
    return { allow: false, reason: "mfa_required" };
  }

  const ownsReport = report.ownerId === subject.id;
  const hasReaderGrant = report.allowedReaders.has(subject.id);
  const analystInRegion =
    subject.roles.has("analyst") &&
    subject.regionIds.has(report.regionId);

  const permitted = ownsReport || hasReaderGrant || analystInRegion;
  if (!permitted) return { allow: false, reason: "no_object_permission" };

  return {
    allow: true,
    // The decision must also be applied when building responses/queries.
    allowedColumns: ["id", "title", "summary"]
  };
}
```

The snippet above is a **policy example**, not a complete implementation: applications must load `subject`, `report`, ACLs, and context from trusted sources; handle clock skew, revoked grants, and actual column-classification mechanisms. Notably, `ownsReport` and `allowedReaders` are valid grounds only if the business policy defines them as such. Not every owner is allowed to view `restricted` resources.

Reviewers must verify core *invariants*:

- No `allow` ever crosses tenant boundaries.
- Disabled users are always denied.
- Sensitive objects require matching contextual conditions.
- The `analyst` role only receives its assigned regional scope.
- Prohibited fields are never included in responses or exports.
- When role, ACL, tenant, or policy data is missing, the application **never defaults to allow**.

**Note on deny overrides:** In a multi-rule policy engine, clearly define the decision-combining rule (e.g., deny overrides, permit overrides, or first applicable). Never assume every engine shares the same strategy. When a `deny` rule exists for sensitive data, reviews must confirm no other `allow` branch unintentionally overrides it.

## 7. Checking policies at enforcement points

Policies may be evaluated at a Policy Decision Point (PDP) and then applied across multiple Policy Enforcement Points (PEPs). Reviewers must know **which data flows through which PEP**, especially when the system has multiple access paths.

```mermaid
flowchart TD
    A[User or service calls API] --> B[API authenticates identity and token]
    B --> C[PEP builds request: subject action resource context]
    C --> D[PDP evaluates active policy version]
    D --> E{Decision}
    E -->|Deny/indeterminate| F[Reject and write audit]
    E -->|Allow with scope| G[PEP enforces tenant, ACL, row/column scope]
    G --> H[Database or object store]
    H --> I[Return response strictly within granted scope]
    D --> J[Log decision/policy version]
```

Checklist of paths to inspect:

| Access path | Issues reviewers must inspect |
|---|---|
| REST/GraphQL API | Is there a PEP on every endpoint, field, mutation, and object? |
| Database queries | Do all queries apply tenant/ACL/row scope at the data layer? |
| Search/index | Are results and total record counts filtered by permissions? |
| Export/report | Is `export` separated from `read`, with row/column scope, quotas, and download permissions? |
| Background jobs | Are job creators' permissions held too long; do workers re-check at execution time? |
| Cache | Do cache hits bypass the PEP; do stale `allow` decisions survive permission revocation? |
| Object storage/CDN | Are download/file URLs private, expiring, and controlled by owner/tenant? |
| Service-to-service | Can service accounts bypass business permissions; do tokens enforce the right audience? |
| Admin API | Are self-elevation, cross-scope role grants, and approval bypasses prevented? |

A policy review cannot be considered complete solely from unit tests calling `policy.evaluate` if major execution paths still lack corresponding enforcement points.

## 8. Policy review workflow in a development team

A practical workflow consists of these steps:

### Step 1 — Open request and identify owner

Record: policy ID, current version, change goal, affected systems/APIs, business owner, proposer, data sensitivity level, and justification for new permissions. Identify affected tenants and roles. If an owner is missing or business requirements are ambiguous, return the request for clarification before reviewing.

### Step 2 — Map impact

List added/modified/deleted rules, roles gaining permissions, affected resources and endpoints, paths to databases/workers/caches, and changes in action rights or data scope. Categorize the change:

- **Permission expansion:** requires extra scrutiny because it widens the `allow` request set.
- **Permission narrowing:** verify operational impact and consistency of stale caches/tokens.
- **Condition/attribute change:** check behavior for `null`, missing attributes, corrupt sources, or delayed data.
- **Combining mechanism change:** inspect `allow`/`deny` conflicts.

### Step 3 — Evaluate security logic

Use the subject–action–resource–context matrix and established invariants. Verify default deny, tenant consistency, ACL limits, ABAC attributes, separation of duties, administrative actions, anti-self-elevation, and fail-closed behavior.

### Step 4 — Test with representative data

Run policy tests and server-side integration tests. Create at least two tenants, multiple roles, resources with identical IDs in different tenants, sensitive fields, and cases where ACLs change. Diff before/after decision sets to catch unintended grants outside the approved scope.

### Step 5 — Independent review and approval

Reviewers must have sufficient domain and authorization knowledge, ideally not being the sole author self-approving sensitive changes. High-risk changes may require additional approval from the data owner or security team per organizational policy.

### Step 6 — Controlled deployment

Assign an explicit policy version, retain diffs, tests, and approvals. Deploy to staging, measure decision diffs, and consider canary or shadow evaluation where supported. Never turn unapproved policies into live production permissions.

### Step 7 — Monitor, remediate, and re-review

Monitor shifts in deny/allow ratios, authorization errors, cross-tenant events, business impact, cache/invalidation, and audits. Set rollback triggers if permissions expand unexpectedly. Schedule periodic reviews and trigger early reviews upon critical changes.

**Do not treat merging config as completing the review:** you must prove the new policy is enforced at PEPs on the expected version.

## 9. Policy as code: turning review requirements into verifiable changes

Storing policies as version-controlled code or configuration enables viewing diffs, running tests, and logging approval history. Illustrative manifest for a change:

```yaml
policyId: reports-export
version: 8
owner: data-platform
changeReason: "Allow analysts to export approved data"
appliesTo:
  actions: [reports:export]
  resources: [report]
requirements:
  subjectActive: true
  sameTenant: true
  rolesAny: [analyst]
  approvedPurpose: true
  restrictedColumnsAllowed: false
obligations:
  audit: true
  maxRows: 100000
```

This is a **business-descriptive manifest**, not standard syntax for a policy engine, and enforces nothing by itself. Specifically, `sameTenant: true` is safe only if the engine pulls tenants from trusted identity/resource sources and applies filters to actual queries.

A policy-change pull request should include:

1. **Problem:** which users cannot perform which task and why the change is needed.
2. **Behavioral diff:** which requests flip from deny to allow (and vice versa), and where scope remains constrained.
3. **Impact:** roles, tenants, clients, APIs, resources, sensitive data, and revocability.
4. **Evidence:** decision table, automated tests, staging/shadow/canary outputs, and PEP code review if modified.
5. **Operations:** policy version, approvers, release plan, monitoring, rollback, and next review date.

Never put real tokens, sensitive customer data, or secrets into policy test fixtures or PR descriptions.

### 9.1. Keeping rules clear and explainable

Hard-to-understand policies often contain multiple negations, nested OR conditions, or broad wildcards. During review:

- Prefer small, clearly named rules per action and condition.
- Define precedence if rules conflict; document the rationale behind each decision.
- Avoid omnipotent roles that accidentally inherit every future capability.
- Constrain temporary privileges with expiration dates and revocation mechanisms.
- Ensure role/attribute updates in the identity service propagate to the PDP as required.
- Separate tenant administrative permissions from platform administrative permissions.

## 10. Policy testing: from happy path to security invariants

### 10.1. Minimum testing matrix

| Scenario | Expectation | Bug it can catch |
|---|---|---|
| User with valid role and ACL, same tenant | Allow within granted scope | Rule mistakenly denies valid access |
| User with role but different tenant | Deny | Cross-tenant leak |
| User in same tenant lacking object permission | Deny | BOLA/IDOR |
| Disabled user | Deny | Trusting role while ignoring account status |
| `restricted` object without fresh MFA | Deny | Missing ABAC condition |
| Token scope grants only `read`, request asks `export` | Deny | Over-inferring permissions from `read` |
| Analyst scoped to South region requests North region | Deny | Ignored row scope |
| Prohibited field requested in export | Deny or strip per defined contract | Data leak via column scope |
| Tenant admin grants self `platform_admin` | Deny | Privilege escalation |
| Service account has machine auth but lacks tenant grant | Deny | Bypassing business authorization |
| Resource owner transferred / ACL revoked | Deny starting at policy-required time | Stale permissions/cache |
| Policy or attribute missing/errored | Fail-closed | Unsafe default allow |
| Access via job, search, CDN, or cache hit | Same permission boundary as direct API | PEP bypass |
| Two rules yield conflicting decisions | Follows chosen combining algorithm | Unhandled conflict granting access |

### 10.2. Illustrative policy test example

```ts
describe("reports.read policy", () => {
  const tenantA = "tenant_A";
  const analyst = {
    id: "user_42",
    tenantId: tenantA,
    active: true,
    roles: new Set(["analyst"] as const),
    regionIds: new Set(["VN-SOUTH"])
  };

  const report = {
    id: "report_57",
    tenantId: tenantA,
    ownerId: "owner_9",
    regionId: "VN-SOUTH",
    classification: "internal" as const,
    allowedReaders: new Set<string>()
  };

  it("allows analyst within their region and tenant", () => {
    expect(reviewableReadPolicy(analyst, report, { mfaFresh: false }).allow)
      .toBe(true);
  });

  it("denies even with same role when tenant differs", () => {
    const otherTenant = { ...report, tenantId: "tenant_B" };
    expect(reviewableReadPolicy(analyst, otherTenant, { mfaFresh: true }).allow)
      .toBe(false);
  });

  it("denies restricted resource if fresh MFA is missing", () => {
    const restricted = { ...report, classification: "restricted" as const };
    expect(reviewableReadPolicy(analyst, restricted, { mfaFresh: false }).allow)
      .toBe(false);
  });

  it("denies analyst viewing report outside assigned region", () => {
    const north = { ...report, regionId: "VN-NORTH" };
    expect(reviewableReadPolicy(analyst, north, { mfaFresh: true }).allow)
      .toBe(false);
  });

  it("denies inactive subject", () => {
    const inactive = { ...analyst, active: false };
    expect(reviewableReadPolicy(inactive, report, { mfaFresh: true }).allow)
      .toBe(false);
  });
});
```

This snippet illustrates unit tests for the function in section 6. The `roles` field must be typed compatibly in an actual project. **Policy unit tests do not verify that the API calls the PEP**; add integration tests exercising real APIs/workers and inspecting responses and side effects. For large policies, property-based tests can generate many subjects/resources to verify invariants like "no cross-tenant access", "no access when inactive", and "roles never bypass ACLs" per the approved policy model.

### 10.3. Reviewing policies with a policy engine

When using engines like OPA, Cedar, or an internal engine, verify the **actual semantics** of the language and rule-combining algorithm. Function names or YAML structures across systems may look superficially similar while yielding different decisions.

Test suites should invoke the actual engine to verify decisions, rather than rewriting logic in tests with the same algorithm and assuming the engine works. Beyond allow/deny outcomes, verify the passing of subject/action/resource/context, attribute data, scope, and obligations to the PEP.

## 11. Approvals, separation of duties, and emergency changes

Policies are a central control point over many users' permissions. A tiny change can affect thousands of requests, so reviews require clearly separated responsibilities:

| Workflow role | Responsibility |
|---|---|
| Proposer | State business rationale, scope, and expected outcome |
| Policy owner | Accountable for rule semantics, validity, and lifecycle |
| Independent reviewer | Inspect permission logic, impact, and test evidence |
| Data/resource owner | Confirm sensitive data constraints and object scope |
| Operations/release team | Apply exact version, monitor, and execute rollback |
| Audit/security team as needed | Inspect evidence, high-risk changes, and privilege controls |

**Separation of duties (SoD)**: someone requesting permissions for themselves should not act as the sole approver. Adding a role capable of granting broad rights requires evaluating whether holders of that role can subsequently grant new permissions, edit policies, or disable auditing.

Occasionally systems need emergency access (*break glass*). If permitted by the organization, this must be a well-defined path: time-bounded, accountable subject and owner, justification, additional verification where appropriate, detailed auditing, alerts, and post-incident review. Never insert a permanent `allow all` rule into the main policy just to handle a temporary incident.

## 12. Policy versioning, rollout, and rollback

Every decision should be traceable to a policy version. Example:

```json
{
  "decision": "deny",
  "subjectId": "user_42",
  "action": "reports:export",
  "resourceId": "report_57",
  "tenantId": "tenant_A",
  "reasonCode": "column_scope_exceeded",
  "policyId": "reports-export",
  "policyVersion": 8,
  "correlationId": "req_7a1f"
}
```

Before rollout, confirm:

1. Required enforcement points use the right policy or compatible version.
2. Caches of `allow` decisions, attributes, and responses do not retain old policies beyond committed SLAs.
3. Newly allowed decisions match expectations from the impact matrix.
4. Metrics, audits, and alerts can detect anomalous `allow` spikes or cross-scope access.
5. A stable policy version exists for rollback, along with procedures ensuring rollout/rollback across all services and regions.

**Shadow evaluation** runs a new policy version in parallel to log expected decisions while continuing to enforce the active version. It helps with complex changes, provided shadow decisions never become live permissions, cause side effects, or log sensitive data.

**Canary** applies the new version to an approved small cohort of tenants/clients, expanding if metrics stabilize. A permission-narrowing change can sometimes deny valid requests, requiring business impact verification before wide rollout. Conversely, observing low error rates alone does not prove a new policy is safe; verify granted permissions against approved goals.

When rolling back, do not assume caches automatically revert to the right state. Perform invalidation/versioning, resynchronize all PEPs, and run regression tests including cache hits.

## 13. Periodic reviews and event-driven reviews

Policies should not be checked only during pull requests. Certain events should trigger reviews:

- Adding new products, endpoints, sensitive data, or tenants.
- Role/department restructuring, tenant mergers, or data ownership changes.
- Adding third-party integrations or service accounts with new privileges.
- Discovering IDOR/BOLA, cross-tenant leaks, or authorization bypasses.
- Revoked permissions still accepted by tokens, caches, or workers.
- Policies accumulating too many exceptions or overdue emergency grants.
- Audits showing `allow` events lacking corresponding business justification.
- Changes in internal standards or regulations governing managed data types.

Periodic review frequency should be chosen by the organization based on risk and rate of change. Sensitive actions or high-privilege roles may require more frequent reviews. Avoid assuming a single fixed cadence fits every policy.

### What can review outcomes be?

| Outcome | Meaning | Next action |
|---|---|---|
| **Approved** | Meets criteria with complete evidence | Deploy via standard workflow |
| **Approved with conditions** | Approved subject to specific controlled conditions | Satisfy conditions before taking effect, if required |
| **Changes requested** | Logic errors or insufficient evidence | Fix rules, add tests, and re-review |
| **Rejected** | Proposal exceeds privileges or poses unacceptable risk | Redesign the business solution |
| **Retire/deprecate** | Legacy rule no longer needed | Plan removal, check impact, revoke permissions |

A valid decision must record **rationale, approver, version, timestamp, and evidence**; merely marking "reviewed" without substance is insufficient for traceability.

## 14. Audits and evidence for policy reviews

Systems should store evidence answering:

- Which policy changed, from which version to which version, who proposed it, and who approved it?
- Which resources, tenants, roles, and APIs are affected?
- Which tests ran and what were the results; were cross-tenant/object privilege-bypass tests included?
- Upon release, which PEPs adopted the new version and did caches require invalidation?
- Which policy version produced allow/deny decisions in operations?
- Are there exceptions, temporary approvals, or incidents requiring re-review?

Separate audits of the **policy change process** from audits of **policy-governed requests**. When analyzing incidents, correlate both event streams via policy version, timestamp, and correlation ID. Never log raw access tokens, secrets, sensitive personal data, or report payloads; audit logs themselves must have proper read restrictions and retention periods.

## 15. Practical exercise: reviewing a data export request

**Context:** A SaaS platform has tenants `alpha` and `beta`. The `analyst` role currently reads regional reports. The product team proposes a new rule:

```yaml
if:
  role: analyst
  action: reports:export
then: allow
```

This rule is purely an illustrative snippet. It specifies no tenant, ACL, rows/columns, data classification, or business conditions.

**Learner tasks:**

1. Write the review request: business objective, tenant scope, roles and data types, owner, and approvers.
2. Identify at least five risks in the rule above, necessarily including cross-tenant access, BOLA, sensitive column export, and revoked users.
3. Build a decision matrix covering at least two tenants, three roles, and cases with/without approval.
4. Propose a revised rule structured by subject–action–resource–context, including effective scope and audit/volume-limit obligations.
5. Design negative tests where a user alters report ID, tenant ID, region, columns, calls APIs directly, downloads another user's file, or has their ACL revoked.
6. Identify PEPs at the export request API, file-generation worker, and download endpoint; describe permission checks while a job is running.
7. Prepare a release plan covering version, before–after diff results, approval, monitoring, rollback, and invalidation.

**Completion criteria:** the learner demonstrates that no `allow` request exists outside granted tenant, ACL, region, and columns; users lacking `export` permission cannot use `read` permission to obtain exports; and the change is audited and recoverable.

## 16. Core principles to remember

1. **Policy reviews must inspect actual decisions for subject, action, resource, and context**, not merely role names or a single `allow` line.
2. **RBAC, ABAC, object-level, and tenant permissions must all be examined**, especially when policies expand access.
3. **Deny by default, least privilege, and anti-self-elevation** are foundational review criteria.
4. **Evidence matters more than intuition:** require permission matrices, negative tests, before–after diffs, PEP checks, and real data scoping.
5. **Approved policies must be enforced consistently** across APIs, databases, caches, workers, exports, and related services.
6. **Approvals, versioning, rollouts, rollbacks, and audits** establish accountability and incident response when policies change.
7. **Policy review is a continuous activity**, triggered by business changes, system changes, and security signals alike.
