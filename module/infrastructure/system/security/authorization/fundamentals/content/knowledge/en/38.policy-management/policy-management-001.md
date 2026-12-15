# Policy as code: managing authorization policies as source code

In a multi-tenant system, authorization rules can start very simply: "`admin` can read documents, `editor` can edit their own documents". However, as document states, group sharing, object-level permissions, and security conditions are added, `if (role === "admin")` statements often end up scattered across controllers, services, jobs, and repositories. Updating one branch makes it easy to miss another; lacking tests for cross-tenant scenarios can lead to IDOR/BOLA.

**Policy as code (PaC)** is the practice of expressing, versioning, testing, and releasing **policies** as structured code files, rather than relying on scattered rules or untraceable manual operations. For authorization, PaC helps consistently answer the question: **is the subject allowed to perform the action on the resource in this context?**

This lesson belongs to the **Policy management** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. The content focuses on RBAC, ABAC, object-level and tenant-level permissions, server-side enforcement, the policy lifecycle, auditing, and testing for privilege bypass scenarios.

## 1. What is Policy as code, and what problem does it solve?

An authorization policy is not merely a table of role names. It consists of rules mapping input data to an **access decision**. Instead of writing them in multiple places:

~~~typescript
// Controller A: missing tenant check.
if (user.role === "admin") return document;

// Controller B: checks tenant but does not consider owner.
if (document.tenantId === tenantId && user.role === "editor") {
  return updateDocument();
}

// Background job C: trusts userId and role sent from the payload.
if (job.role === "admin") return exportAll();
~~~

We extract the **policy** into a named, versioned component with a test suite, invoked from permission enforcement points. A policy can be written in Rego (OPA), Cedar, an internal DSL, or plain code packaged with a clear control process. **PaC is a management methodology, not synonymous with mandating a specific engine.**

| When rules are scattered | When managed as policy as code |
|---|---|
| Unknown which rule version is currently applied | Has a policy ID, version/hash, and change history |
| Fixed in the API but forgotten in export/jobs | All PEPs share the same policy contract and are tested |
| Permissions described verbally, hard to reproduce | Policies, input schemas, and test cases live in Git |
| Unclear who approved a rule change | Pull requests, code reviews, approvals, and audits |
| Deploying a new rule causes widespread 403 errors | Has tests, policy diffs, canary, telemetry, and rollback |
| Direct production changes are untraceable | Has a release pipeline and a controlled emergency change mechanism |

**PaC does not automatically guarantee security.** A poorly written rule, spoofed input attributes, a PEP that fails to invoke the policy, or an SQL query missing tenant scope still creates vulnerabilities. Quality depends on **policy content, trusted data sources, enforcement points, and the release lifecycle**.

## 2. Architecture: who writes policies, who makes decisions, and who enforces them?

Common components:

| Component | Name | Responsibility |
|---|---|---|
| **PAP** | Policy Administration Point | Author, approve, manage, and release policies |
| **PDP** | Policy Decision Point | Evaluate inputs against policies, return ALLOW/DENY decisions and metadata |
| **PEP** | Policy Enforcement Point | **Actually** block or allow at the API, service, repository, or job layer |
| **PIP** | Policy Information Point | Provide attributes needed for evaluation: membership, owner, tenant, status |
| **Audit/observability** | Logs, traces, reports | Record decision outcomes, policy versions, and permission changes |

~~~mermaid
flowchart TD
    A[Developer / Security: modify policy] --> B[Git + code review]
    B --> C[CI: syntax + tests + invariants]
    C --> D[Release controlled policy bundle]
    D --> E[PDP: versioned policy]
    R[API / service / background job] --> P[PEP: authenticate and identify action]
    P --> I[PIP: membership, tenant, resource, context]
    I --> E
    E -->|ALLOW + policyVersion| P
    E -->|DENY / evaluation error| P
    P -->|ALLOW| DB[Database / permission-conditioned operation]
    P -->|DENY| X[403 or 404 per policy]
    P --> L[Audit decision and requestId]
~~~

Each request typically requires:

1. **Authentication** to verify identity. Missing valid credentials usually returns 401, which is not yet an authorization result.
2. **Action identification** by business operation, e.g., `document.read`, rather than relying solely on `GET`.
3. **Collecting trusted attributes**: subject ID from a valid token/session, tenant membership from the database, and resource owner/visibility/status from the data store.
4. **Calling the PDP** with normalized input, receiving ALLOW or DENY (or an evaluation error).
5. **PEP enforcement** of the result: if not ALLOW, data must not be read, returned, or modified. For sensitive objects, 404 may be returned to avoid leaking existence.
6. **Scoped data access** and re-checking update conditions at the database when races or high-risk actions are involved.

A system can run the PDP as an in-process library or via a central service. Either approach requires controlling versions, latency, availability, and handling cases where the PDP cannot evaluate.

### A decision is not the same as enforcement

The PDP returning `ALLOW` **does not automatically update the database**. The PEP must apply that decision strictly to the **subject, action, resource, tenant, and point in time** that were evaluated. Do not use an `ALLOW document.read` decision for `document.delete`, or take a result for document A and apply it to document B.

A service with multiple entry points (REST, GraphQL, workers, admin CLI) must control all of those paths. If a repository can be called directly without passing through the corresponding PEP, any policy—no matter how well written—will be bypassed.

## 3. Input contract: data must be verified

A policy requires a clear **authorization request**. Example of reading a document in tenant A:

~~~json
{
  "subject": {
    "id": "user-Binh",
    "authenticated": true
  },
  "action": "document.read",
  "tenant": {
    "id": "tenant-A",
    "status": "active"
  },
  "membership": {
    "user_id": "user-Binh",
    "tenant_id": "tenant-A",
    "status": "active",
    "role": "reader"
  },
  "resource": {
    "id": "doc-21",
    "tenant_id": "tenant-A",
    "owner_id": "user-An",
    "visibility": "tenant",
    "status": "draft"
  }
}
~~~

Clients must not be allowed to send this entire JSON themselves and have the server trust `authenticated`, `membership.role`, or `resource.owner_id`. This is **input constructed by the server/PIP after authentication and state lookup**. The client may propose `tenantId`, `documentId`, and the desired action; only the server determines actual relationships and the attributes used to make a decision.

| Attribute | Trusted source | Common mistake |
|---|---|---|
| `subject.id` | Session/token with verified signature, issuer, audience, and expiration | Taking `userId` from body or a spoofable header |
| `tenant.id` | Requested tenant **and** verified by the server | Treating `X-Tenant-Id` as proof of permission |
| `membership.role/status` | Authoritative membership database/service | Using a stale role claim after permissions were revoked |
| `resource.tenant_id/owner_id` | Scoped repository / verified attributes | Taking the owner declared by the client |
| `resource.status/visibility` | State at evaluation time | Using stale data from a cache without invalidation |
| `context` | Server time, authentication level, trusted context data | Letting the client decide `stepUpPassed=true` |

**Missing data must result in a safe deny.** If the membership service is down, access must not be granted just because the role/tenant in the request looks reasonable. If a policy checks time, timezones and clocks must be defined consistently.

For multi-tenant data, identifiers must be normalized and tenant constraints must be bound into the **actual query**; you cannot merely compare strings in a rule and then read the resource with an unscoped `findById`.

## 4. Writing a Rego policy illustrating RBAC, ABAC, and tenants

The example uses the **Rego language of Open Policy Agent (OPA)** to express a document read/update policy. The example demonstrates Rego v1 syntax and requires an OPA environment that supports this syntax.

Business policy:

- Only authenticated subjects with an **active** membership in the matching active tenant are considered.
- The document must belong to that same tenant and must not be deleted.
- `admin` can read documents within the tenant.
- The document owner can read their own document.
- Any active member can read documents with `visibility = "tenant"`.
- `editor` or `admin` can only **update drafts they own**.
- Any unmatched action or case is **DENY by default**.

Example file `policies/document.rego`:

~~~rego
package authz.document

import rego.v1

default allow := false

valid_context if {
    input.subject.authenticated == true
    input.subject.id == input.membership.user_id
    input.membership.status == "active"

    input.tenant.status == "active"
    input.membership.tenant_id == input.tenant.id
    input.resource.tenant_id == input.tenant.id
    input.resource.status != "deleted"
}

# An active admin in the tenant may read documents belonging to the tenant.
allow if {
    valid_context
    input.action == "document.read"
    input.membership.role == "admin"
}

# Valid owner may read their own document.
allow if {
    valid_context
    input.action == "document.read"
    input.resource.owner_id == input.subject.id
}

# Tenant-wide shared document: active members may read.
allow if {
    valid_context
    input.action == "document.read"
    input.resource.visibility == "tenant"
}

# Update own draft, with sufficient role.
allow if {
    valid_context
    input.action == "document.update"
    input.membership.role in {"editor", "admin"}
    input.resource.owner_id == input.subject.id
    input.resource.status == "draft"
}
~~~

**How to read this:** each `allow if { ... }` rule is a sufficient set of conditions to grant access. If no rule is satisfied, `default allow := false` ensures a deny. Every ALLOW branch starts with `valid_context`, so no branch forgets to check the tenant or membership.

Several lessons drawn from the example:

- **RBAC:** `membership.role` defines the user's baseline capabilities.
- **ABAC:** `owner_id`, `visibility`, `status`, and the document's tenant constrain the authorization context.
- **Object-level authorization:** the policy evaluates a *specific document*, not just an endpoint name.
- **Tenant isolation:** the tenant relationship of both the membership and the resource must be consistent.
- **Default deny:** the `document.delete` action is not granted because there is no rule for it.
- **Policy as code:** rules can be reviewed, tested, and versioned together with a release.

This is an **illustrative** policy, not an authorization model suitable for every product. In particular, letting every member view `visibility=tenant` is a specific business decision; if data has classifications, groups, or security labels, those conditions must be included in the rules.

### Avoiding ambiguous allow policies

Do not put the `tenant.status="active"` condition in one ALLOW branch while omitting it in another. When multiple independent policies exist (RBAC, data classification, legal hold), **combining rules** must be defined: for example, explicit `DENY` takes precedence over `ALLOW`, or all protective conditions must hold true. Do not assume the engine name automatically provides the desired semantics; express and test them explicitly.

If a policy includes `deny_reasons` for auditing, do not rely on rule ordering to pick a "single reason" when multiple conditions fail. You can return a list of standardized reason codes or a stable reason according to a defined priority; do not let error bodies disclose tenant/resource details to unauthorized callers.

## 5. Policy testing as part of source code

A reviewed policy without a **DENY test suite** is still error-prone when multiple OR conditions exist. Testing must cover both normal cases and unauthorized states.

Example file `tests/document_test.rego` placed alongside the policy (Rego v1 syntax):

~~~rego
package authz.document_test

import rego.v1
import data.authz.document

base := {
    "subject": {"id": "user-Binh", "authenticated": true},
    "action": "document.read",
    "tenant": {"id": "tenant-A", "status": "active"},
    "membership": {
        "user_id": "user-Binh",
        "tenant_id": "tenant-A",
        "status": "active",
        "role": "reader"
    },
    "resource": {
        "id": "doc-21",
        "tenant_id": "tenant-A",
        "owner_id": "user-An",
        "visibility": "tenant",
        "status": "draft"
    }
}

test_member_reads_tenant_visible if {
    document.allow with input as base
}

test_cross_tenant_denied if {
    foreign_doc := object.union(
        base,
        {"resource": object.union(base.resource, {"tenant_id": "tenant-B"})}
    )
    not document.allow with input as foreign_doc
}

test_reader_cannot_update if {
    update_request := object.union(base, {"action": "document.update"})
    not document.allow with input as update_request
}

test_editor_updates_own_draft if {
    editor_request := object.union(base, {
        "action": "document.update",
        "membership": object.union(base.membership, {"role": "editor"}),
        "resource": object.union(base.resource, {"owner_id": "user-Binh"})
    })
    document.allow with input as editor_request
}

test_inactive_membership_denied if {
    inactive := object.union(base, {
        "membership": object.union(base.membership, {"status": "suspended"})
    })
    not document.allow with input as inactive
}
~~~

Illustrative commands that can be integrated into CI when a compatible OPA tool is installed:

~~~bash
opa check --strict policies/ tests/
opa test policies/ tests/ -v
~~~

This lesson does not run these commands in the workspace; the purpose is to illustrate how to configure automated testing when using OPA.

**Special note:** testing policies with mocked JSON **does not prove the application constructs inputs safely**. Integration tests with real data are needed to ensure roles, memberships, tenants, and owners come from the server, that the real PEP calls the right entrypoint, and that repositories do not omit tenant conditions.

### Minimum test matrix

| Scenario | Expected result |
|---|---|
| Active member of tenant A reads tenant-visible document in A | ALLOW |
| Active reader updates their own document | DENY if policy only allows editor/admin to update |
| Editor updates their own draft in A | ALLOW |
| Editor updates someone else's draft | DENY |
| Admin A reads document in tenant B | DENY |
| Suspended member still having role admin | DENY |
| Deleted document or suspended tenant | DENY |
| User has a valid role but membership belongs to another tenant | DENY |
| Missing `membership`, `tenant`, `resource`, or required attribute | DENY |
| `document.delete` action with no matching rule | DENY |
| Client injects `role=admin` into the request | Server does not use unverified role |
| Permission/ACL revoked after ALLOW was cached | New decision is no longer ALLOW |
| Policy store/PDP error or timeout | PEP fails closed; action is not executed |

Add **property-based tests** for invariants such as "never ALLOW if resource tenant differs from membership tenant" or "losing membership must not increase permissions". For critical policies, differential testing can be done by comparing results between the old and new versions on a synthetic input set **containing no sensitive user data**.

## 6. Organizing a policy as code repository

A reference layout:

~~~text
authorization/
  policies/
    document.rego
    membership.rego
    tenant_admin.rego
  tests/
    document_test.rego
    membership_test.rego
    tenant_admin_test.rego
  schemas/
    authorization-input.schema.json
    decision-output.schema.json
  fixtures/
    tenant-boundary-cases.json
  docs/
    policy-owners.md
    threat-model.md
  releases/
    policy-manifest.example.json
~~~

Not every project has to use this layout. What matters is that each policy has an **owner, version, input contract, applicability scope, combining mechanism, test suite, and approval workflow**.

### Reviewing policies as security-impacting code

A pull request modifying a policy should clearly specify:

- **Business reason:** which rule needs to change and who is accountable.
- **ALLOW/DENY impact:** which actions, roles, resources, tenants, and scenarios change.
- **Privilege increase/decrease:** whose access expands and whether there is an escalation risk.
- **New tests:** a valid ALLOW test and negative DENY tests protecting boundaries.
- **Input compatibility:** whether new attributes are added; what happens to older services missing those fields.
- **Release strategy:** rollout, monitoring, rollback, and stop conditions.

For high-risk changes (expanding admin rights, allowing cross-project access, changing owner rules), require **independent review** by the policy/security owner. Do not allow authors to self-approve sensitive changes in ways that bypass controls.

**Permission to modify the policy repository is itself a security privilege.** Protect branches, control CI secrets, review who can configure pipelines, and log/audit every publish. If an attacker can alter the policy or bundle before it reaches the PDP, even a properly enforcing PEP will grant incorrect access.

## 7. CI/CD pipeline and versioned releases

A policy release should pass through control gates rather than relying on direct edits in production.

~~~mermaid
flowchart LR
    A[Policy pull request] --> B[Format/schema/lint]
    B --> C[Policy unit tests]
    C --> D[Invariant + integration tests]
    D --> E[Security review]
    E --> F[Build signed/versioned artifact]
    F --> G[Staging + shadow evaluation]
    G --> H[Canary]
    H --> I[Promote / rollback]
~~~

A practical pipeline may include:

1. **Validate:** parsing/syntax, input/output schemas, checking policy/entrypoint names.
2. **Test:** valid cases, negative cases, cross-tenant, object-level boundaries, missing data.
3. **Diff:** compare old vs. new decisions on fixtures; flag DENY → ALLOW changes for closer review.
4. **Build:** create an immutable artifact/bundle tagged with Git commit SHA, policy ID, and version/hash.
5. **Sign/publish:** protect the artifact distribution channel (signatures/source attestation if used), lock down publish permissions, and verify integrity on receipt.
6. **Stage:** test on synthetic data or data sanitized in accordance with privacy requirements.
7. **Canary:** deploy to a small controlled scope; monitor DENY/ALLOW ratios and PDP errors.
8. **Promote:** expand scope once criteria are met; maintain the ability to roll back to a known-safe version.

**Do not auto-approve all PRs just because tests are green.** Tests cannot cover infinite states and can be written incorrectly. Reviews grounded in threat modeling and actual impact remain necessary.

### Illustrative release manifest

~~~json
{
  "policySet": "tenant-documents",
  "version": "2026.11.28-rc2",
  "gitCommit": "f3e7a21",
  "bundleDigest": "sha256:<digest-of-built-artifact>",
  "entrypoints": ["data.authz.document.allow"],
  "inputSchemaVersion": "2",
  "decisionSchemaVersion": "1",
  "reviewedBy": ["security-reviewer", "service-owner"],
  "status": "candidate"
}
~~~

The digest here is a placeholder, not an actual checksum. The version aids auditing and reconciliation; **do not use a self-declared version string as proof that an artifact is safe**. For signed bundles, verify the signature and distribution source using trusted keys.

When multiple PDP instances run concurrently, deployments typically have a **mixed versions** phase. Log the version in every decision and measure the percentage of instances that have received the new bundle; do not assume all requests immediately use the same policy.

## 8. Policy changes must not invalidate database-level controls

PaC defines **authorization rules**, while data in the database must be manipulated within the proper scope. For example, a policy allows an `editor` to update a draft they own in tenant A. If the service merely calls the PDP and then executes:

~~~sql
-- DANGEROUS: update condition lacks tenant, owner, and status.
UPDATE documents
SET title = $1
WHERE id = $2;
~~~

then if the resource changes after policy evaluation, or if an ID collides or is chosen incorrectly, the operation can escape its scope. Conditions must be constrained at write time:

~~~sql
UPDATE documents AS d
SET title = $1,
    version = version + 1
FROM tenant_memberships AS m
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.owner_id = $4
  AND d.status = 'draft'
  AND d.version = $5
  AND m.tenant_id = d.tenant_id
  AND m.user_id = $4
  AND m.status = 'active'
  AND m.role IN ('editor', 'admin')
RETURNING d.id, d.version;
~~~

Parameter `$3` is the verified tenant, `$4` is the authenticated actor, and `$5` is the target version at the time the policy was evaluated. This SQL predicate only reflects the example policy in section 4; real systems must ensure **PEP/PDP logic and repository logic remain compatible**, and update both when the policy changes. A query hard-coded to an old policy can nullify new permissions or grant unintended access.

If the UPDATE returns no rows, the server must treat the execution as unsuccessful and handle the conflict/deny per policy; **do not report success based on a previously evaluated ALLOW**. For multi-step workflows, use transactions, row locking, or optimistic concurrency to mitigate TOCTOU.

For read/list/search/count/export operations, tenant and object filters must also be pushed into the protected query. Fetching all data and filtering in the controller is bad practice: data can be logged, cached, paginated, or accidentally exported before filtering. PostgreSQL Row-Level Security can act as an additional defense layer, but RLS policies and the connection's tenant context must also be managed and tested; RLS alone does not replace authentication and action checks in the service.

## 9. Policy data, caching, and permission revocation

Alongside policy files, the PDP requires dynamic data: roles, memberships, ACLs, owners, resource states, or approvals. **The version of policy code is not synonymous with the version of current permissions.**

Example:

~~~text
T0: policy v7 allows editor to read shared documents.
T1: user Binh has active membership → ALLOW.
T2: admin revokes Binh's membership.
T3: policy code is still v7.
T4: if PDP fetches role/membership from a stale cache → false ALLOW.
~~~

You must identify authoritative sources of truth and refresh strategies:

| Data | Mutability | Notes |
|---|---|---|
| Policy code / bundle | Per release | Explicit hash/version, staged rollout |
| Role definition | When administrators edit policies | Revisions and audit/change review workflow |
| Membership/role assignment | Can be revoked at any time | Cache/invalidation must meet revocation SLA |
| ACL/ownership | Changes with object updates | Check current object or a trusted version |
| Time context / step-up | Can change on every request | Do not reuse a decision computed in an old context long-term |
| Decision cache | Depends on all attributes above | Keys include subject–action–resource–context and required versions |

For high-risk actions such as granting admin, deleting a tenant, or transferring funds, **never rely on a stale cached ALLOW**. Evaluate permissions at execution time and guard UPDATE preconditions inside a transaction.

If an attribute service fails, do not fall back to reading roles from the request body or an unbounded cache just to preserve availability. **Fail closed**: prevent unverified operations, record an evaluation error, and return an appropriate error without leaking data.

## 10. Shadow evaluation, canary, and rollback

A policy change does not only deny some users; it can also **allow operations that were previously denied**. This is the type of change requiring the closest scrutiny.

**Shadow evaluation** runs the new policy on representative inputs to compare outcomes **without using the shadow decision to grant access**. For instance, production uses v7 while v8 is evaluated on a shadow channel:

| Case | v7 | v8 | Assessment |
|---|---|---|---|
| Reader reads tenant-visible document | ALLOW | ALLOW | Unchanged |
| Editor updates someone else's document | DENY | DENY | Unchanged |
| Admin reads document outside tenant | DENY | DENY | Boundary preserved |
| Editor reads new confidential document | DENY | ALLOW | Needs permission-expansion review |
| Suspended member reads tenant-visible document | DENY | ALLOW | **Indicator of a serious bug** |

Shadow evaluation requires appropriate data access controls and protection for inputs containing PII; do not log raw tokens or full documents. If the new policy introduces new PIP requirements, shadow evaluation must reflect real data without compromising security or causing side effects.

**Canary** shifts a selected percentage of traffic or specific tenants to the new version, with clear stop criteria. Signals to monitor include: ALLOW/DENY decision rates by action, evaluation error counts, latency, integration test outcomes, and blocked cross-tenant events. Significant policy changes must be audited with the approver, version, timestamp, and rollout outcome.

**Rollback** switches back to a known artifact/version; it does not automatically undo business operations **that were already permitted by the new policy** during the rollout window. Therefore, limit canary blast radius and prepare investigation/remediation plans for cases where a new policy grants unintended permissions.

## 11. Policy lifecycle: who is allowed to change rules?

The policy lifecycle involves multiple permission types:

- **Drafting:** authors edit rules and tests on a separate branch.
- **Review/approve:** authorized personnel inspect impact and approve.
- **Publish:** CI/CD with scoped credentials creates the release.
- **Activate/rollout:** authorized personnel or automation switches the active PDP version.
- **Rollback:** a controlled, audited recovery procedure.
- **Emergency change:** an emergency fix path with dedicated permissions, expiration, logging, and retrospective review.

One person should not be able to edit a policy, bypass tests, and deploy to production without controls in systems holding sensitive data. This is where **separation of duties** and **least privilege** apply to the authorization system itself.

Metadata to record in audit logs for policy changes:

~~~json
{
  "eventType": "policy.activated",
  "policySet": "tenant-documents",
  "previousVersion": "2026.11.14",
  "newVersion": "2026.11.28-rc2",
  "changeRequestId": "CR-882",
  "initiatedBy": "deploy-service",
  "approvedBy": ["service-owner", "security-reviewer"],
  "activatedAt": "2026-11-28T13:00:00Z",
  "deploymentId": "deploy-7a2",
  "outcome": "succeeded"
}
~~~

Data is illustrative only. `initiatedBy` and `approvedBy` must come from an authenticated approval control system, not client-declared fields. Beyond policy-change audits, individual sensitive authorization decisions should include `policyId`, `policyVersion`, `decisionId`, verified subject/action/resource/tenant, `effect`, an appropriate `reasonCode`, and request correlation.

**Do not log raw access tokens, cookies, secrets, OTPs, or bodies containing PII** into policy logs. If the policy returns 404 to hide a resource, the HTTP response must not leak internal reasons; a restricted audit store may record the exact verified reason.

## 12. Common mistakes when implementing PaC

| Mistake | Consequence | Mitigation |
|---|---|---|
| Policy has an ALLOW rule missing tenant check in one branch | Cross-tenant read/write | Mandatory shared invariant helper in every branch, negative tests |
| Input role/owner taken from request body | Client spoofs role/owner | Server-side PIP and authentication |
| PDP returns ALLOW, PEP does not enforce | API can be called directly to bypass permissions | Enforcement at every entrypoint and read/write point |
| Adding a new rule without checking DENY → ALLOW diff | Unintended permission expansion | Negative tests, diffs, security review |
| New policy version incompatible with old input schema | Mass denials or runtime errors | Versioned schemas, compatibility tests, staged rollout |
| PDP timeout defaults to ALLOW | Failure turns into granting access | Fail closed and monitor evaluation errors |
| Caching ALLOW decisions without role/membership revision | Revoked permissions remain usable | Invalidate/recheck against authoritative source |
| Editing policies directly in production without Git | Untraceable and impossible to roll back | Immutable artifacts, audits, controlled deployment |
| Every endpoint maintains its own policy copy | Drift between API, jobs, GraphQL, and SQL | Shared policy contract and integration tests per PEP |
| Policy admin can edit their own permissions | Privilege escalation | Separate author/review/publish roles and independent approval |
| Using role names to decide all permissions | Misses owner, ACL, tenant, and ABAC | Subject–action–resource–context, deny by default |
| Using signed bundles without protecting key sources | Bundles/trusted keys can be replaced | Protect the supply chain and CI/CD access rights |

## 13. System-wide testing matrix

To verify that a policy-as-code system actually works—not just that a policy file passes unit tests—set up tenants A/B; subjects `reader/editor/admin` in active/suspended states; private/tenant-visible and draft/deleted documents; and real APIs, workers, and repositories.

| Test case | Objective |
|---|---|
| Unauthenticated API call | Appropriate 401/challenge; unverified claims are not used |
| Reader A reads shared document in A | ALLOW and only permitted data is returned |
| Reader A reads private document in B | DENY; no metadata from B is leaked |
| Admin A tries to read tenant B document | DENY regardless of role name |
| Membership A suspended while role is still admin | DENY |
| Editor A updates a draft they own | ALLOW and UPDATE enforces tenant/owner/version |
| Editor A updates someone else's draft | DENY; no DB write |
| Admin A sends `document.delete` when policy has no rule | Default DENY |
| Missing membership/resource attribute from PIP | Safe DENY, does not crash into granting access |
| PDP error/timeout | PEP fails closed, emits evaluation error event |
| Worker runs export without checking service principal/tenant | Test must catch the bypass path |
| Old/new versions across two PDP instances | Version logged in decisions, behavior matches rollout |
| New policy omits `resource.tenant_id` | Negative/invariant test must fail |
| Role/ACL changed after ALLOW was cached | Stops granting access from stale snapshot |
| Two concurrent updates when resource version changes | Conflict/TOCTOU controlled at DB |
| Pull request expands admin rights without mandatory review | Pipeline blocks publishing |
| Artifact bundle modified after build | Integrity/signature validation blocks activation |
| Rollback to a safe version | PEP uses the right version, rollback event is audited |

### Comprehensive checks to maintain

1. **Policy unit tests:** allow/deny for each action, tenant, role, attribute, and missing field.
2. **Integration tests:** PEP builds valid inputs, PDP returns decisions, and repositories enforce proper scope.
3. **Contract tests:** input/output schemas, entrypoints, nullable fields, and version compatibility.
4. **Property/invariant tests:** tenant invariants, active membership, and never granting access when trusted conditions are removed.
5. **Regression tests:** retain previously discovered bypass scenarios and run them on every release.
6. **Rollout tests:** mixed policy versions, caching/invalidation, PDP failures, failed releases, and rollbacks.
7. **Audit checks:** decisions and versions are traceable without leaking tokens/PII or unauthorized tenant data.

## 14. Checklist for operating policy as code

- [ ] Precisely define every action, subject, resource, context, and **default deny behavior**.
- [ ] Standardize the input contract; all security attributes must come from a trusted server/PIP.
- [ ] Separate policy from business logic **without separating it from enforcement**: every access path must have a PEP.
- [ ] Every ALLOW rule checks tenant boundaries, role/membership, owner/ACL, and required ABAC conditions.
- [ ] Maintain clear policy IDs, versions/hashes, owners, input schemas, and test fixtures in Git.
- [ ] Automatically run syntax/schema checks, unit/negative tests, and integration tests before release.
- [ ] Require independent review for **permission-expanding** changes and protect publish/activate rights.
- [ ] Distribute artifacts with integrity verification, release by version, observe mixed versions, and support rollback.
- [ ] Fail closed on PDP errors; caches must not retain ALLOW past revocation requirements.
- [ ] Protect database updates with tenant/owner/version preconditions to mitigate TOCTOU.
- [ ] Audit policy changes and sensitive decisions; protect logs from data exposure.
- [ ] Test cross-tenant access, object-level access, API/job/repository paths, rollout, and actual rollback.

### Self-check

1. Why is moving `if role == admin` into a Rego file **insufficient** to guarantee secure authorization?
2. How do PAP, PDP, PEP, and PIP differ in their responsibilities?
3. How can taking `resource.owner_id` from the request body break a policy even if the Rego rules are written correctly?
4. Why are both **DENY tests** and DENY → ALLOW diff checks needed before releasing?
5. When an admin revokes a membership while the policy code remains at the same version, which component must ensure revoked permissions are no longer used?
6. Why does `ALLOW` at check time not guarantee a database UPDATE is safe if the document's state changes afterward?
7. If a new policy bundle is applied erroneously and rolled back, are actions committed during the rollout window automatically reverted?
8. Which fields must be stored to explain an authorization decision that occurred while multiple policy versions were running concurrently?

**Key takeaway:** Policy as code turns authorization policies into an engineering artifact with **source code, testing, change control, versioning, deployment, and auditing**. However, security is complete only when **inputs are verified, PEPs enforce decisions on the server, queries maintain tenant/object boundaries, evaluation errors fail safely, and all permission changes are tested before release**.
