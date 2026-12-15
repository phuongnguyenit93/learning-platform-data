# Policy documentation: documenting authorization policies

## Lesson objectives

In the **Policy management** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, this lesson teaches how to describe, manage, and verify **authorization policies** through documentation that developers, business owners, security teams, and operators can all reference consistently. The scope covers access decisions across **subject, action, resource, and context**, including RBAC, ABAC, object-level and tenant-level permissions, server-side enforcement points, auditing, and access vulnerability testing.

After this lesson, you can:

- Explain why policy documentation is part of the authorization lifecycle and must stay aligned with running configurations and source code.
- Write a **policy specification** explicitly stating who may perform which action on which object, under what conditions, with default deny.
- Express RBAC, ABAC, owner/tenant rights, data fields, and **DENY** cases unambiguously.
- Build decision tables and counter-examples so testers verify a shared understanding of the policy.
- Document trusted attribute sources, PEPs/PDPs, versions, owners, approvals, changes, deployments, rollbacks, and audits.
- Detect when documentation, code, deployed policies, and actual runtime behavior diverge.

## 1. What is policy documentation?

An **authorization policy** is a set of rules determining whether an access request is allowed. **Policy documentation** is a structured specification of the intent, scope, and testable behavior of that rule set.

Example business requirement: "Accountants may view company invoices." That sentence is insufficient for secure implementation:

- Which role represents "accountants"? Is the role scoped by tenant or project?
- Does "view" include search, downloading attachments, CSV export, and sensitive fields?
- Which company's invoices? Is the viewer an active member of that tenant?
- Can private invoices managed by someone else be viewed?
- Who may delegate or impersonate users? Can internal services wield broader permissions?
- When a role is revoked, how soon do decisions change? How does the policy handle data errors?

Good policy documentation answers these questions using **deterministic rules** and examples testable via requests and expected outcomes—not merely role lists or configuration screenshots.

### Policy docs, enforced policy, and audits differ

| Artifact | Question it answers | Example |
| --- | --- | --- |
| **Policy specification** | When *must* the system allow/deny? | Only tenant A members may view tenant A invoices; roles and owners bound scope |
| **Policy implementation** | How are rules enforced? | Permission-check code, PDP rule sets, query filters, RLS |
| **Policy decision** | For a specific request, what is the outcome? | `DENY` for Alice reading Bob's invoice |
| **Audit event** | Who requested, which policy version decided, and what happened? | `actor=alice`, `action=invoice:read`, `decision=DENY` |
| **Runbook** | When incidents or permission shifts occur, how do we operate? | Policy rollback, cache invalidation, emergency access workflow |

Documentation is the **source of interpretation and agreement**; access outcomes must still be **decided and enforced on the server** per active valid policies. A documentation page does not by itself protect an API.

## 2. Principles for writing clear policies

### 2.1. Write verifiable conditions

Avoid:

> "Appropriate users can access required invoices."

Write clearly instead:

> "For `invoice:read`, allow only when the principal is an **active** member of the tenant owning the invoice; the principal must hold `invoice:read:any` or hold `invoice:read:own` **and** be the invoice owner. Invoices labeled `restricted` additionally require `invoice:read:sensitive`. Missing any trusted attribute or condition results in denial."

This rule translates directly into a decision table and automated tests. It also exposes multiple layers:

- **RBAC:** roles map to permissions such as `invoice:read:any`.
- **ABAC:** membership status, data labels, and ownership are attributes.
- **Object-level authorization:** decisions apply to the **exact requested invoice**.
- **Tenant isolation:** users cannot access another tenant's data merely by guessing IDs.

### 2.2. Explicitly define defaults and conflict resolution

Documentation must state what happens when:

- No `ALLOW` rule matches.
- Both `ALLOW` and `DENY` rules match.
- Tenant, owner, membership, classification label, or required policy data is missing.
- The Policy Decision Point (PDP) errors, times out, or receives invalid data.

A common choice for private data is **default DENY**, explicit deny rules taking precedence over allow, and **fail closed** when information is insufficient to grant access. If a system uses a different rule-combining model, document the exact combining algorithm; never assume every engine shares the same precedence.

### 2.3. Never conflate authentication and authorization

Authentication tells **who is calling**, e.g., a validly verified token. Authorization answers **whether that subject may perform this action on this object**. Hence "valid JWT → can read any invoice" is not a complete authorization specification.

### 2.4. Specify scopes and exceptions

"Admin" could mean a tenant admin, application admin, or infrastructure operator. Documentation must define **scopes** and **exceptions**: tenant A's `tenant-admin` role does not automatically grant rights in B; viewing invoices does not implicitly permit bulk export; "emergency support" requires dedicated approval, expiration, and auditing.

## 3. Minimum fields for a policy document

A policy can be documented in Markdown co-located with source code or in a versioned documentation registry. Cover these information groups:

| Group | What to record | Why it matters |
| --- | --- | --- |
| Identification | `policy_id`, name, version, status, description | Prevents confusing different policies or old versions |
| Ownership | Owning team/owner, approvers, operations contact | Establishes accountability for changes or investigations |
| Scope | Services/APIs/entrypoints, applicable tenants/resources/actions | Ensures no call path is overlooked |
| Subjects | Users/services/workloads, actor vs. effective subject under delegation | Prevents service privileges from bypassing user limits |
| Resources | Resource type, ID/scope, attributes checked | Binds permissions to the exact target object |
| Rules | ALLOW/DENY conditions, precedence, defaults | Testable and free of ambiguous behavior |
| Attribute sources | Auth tokens, membership DB, owner/ACL, PIP | Prevents trusting client-declared data |
| Decision semantics | ALLOW, DENY, INDETERMINATE; error meanings and behavior | Keeps the system fail-closed |
| Enforcement | PEP, PDP, queries/repositories, field filtering | Pinpoints where enforcement truly occurs |
| Time dependencies | Policy/grant revisions, TTLs, invalidation, effective time | Stops stale decisions from outliving revocations |
| Verification | Decision tables, test cases, abuse cases, test links | Shows reviewers how correctness is proven |
| Lifecycle | Rationale, ticket, approvals, history, rollout time, rollback | Reduces risk of silent changes |
| Auditing | Events, reason codes, policy version, actor/action/resource | Supports investigating specific decisions |

Not every system needs an equally long document for every rule. Use a **standard template** linking to role tables, permission registries, and shared policy engines to avoid duplication. Security-critical fields should be spelled out directly where implementers and reviewers read.

## 4. Reusable policy documentation template

The template below is a **Markdown skeleton** to fill out. Mark inapplicable sections as "Not applicable — reason ..." instead of leaving them blank so readers know whether info is missing or rules do not apply.

```markdown
# [Policy ID] — [Policy Name]

## Metadata
- Version / status / effective_at:
- Policy owner / security reviewer / approver:
- Related requirements / change ticket:
- Scope: services, APIs, actions, resource types, tenants:

## Purpose and boundaries
- Data and actions to protect:
- Who may know the resource exists:
- Access paths covered / uncovered:

## Definitions
- Actor, effective subject, caller service:
- Roles / permissions and scopes:
- Which attributes are verified by which sources:

## Decision rules
- Default: DENY / algorithm:
- Explicit DENY conditions:
- ALLOW conditions:
- Missing attributes / PDP errors:
- Field-level / tenant / object-level restrictions:

## Enforcement
- PEP/PDP/PIP, repository filters, other entrypoints:
- Token, delegation, and tenant verification:
- Caching / invalidation / latency-to-revoke:

## Verification
- Decision table covering ALLOW, DENY, and edge cases:
- Abuse cases / automated tests:
- Audit events, reason codes, and policy version:

## Changes and operations
- History / approvals:
- Rollout, rollback, and impact assessment plan:
- Owner responsible for verifying docs/code synchronization:
```

Store and review this template as a versioned artifact. When policies are managed entirely via rules-as-code, parts of permission tables and metadata can be generated directly from registries, yet **business rationale, exceptions, threat models, and approval processes** still need narrative documentation.

## 5. Complete example: tenant invoice reading policy

The following is an **illustrative policy**, not default rules for every product.

### 5.1. Metadata and scope

| Attribute | Example value |
| --- | --- |
| Policy ID | `AUTHZ-INVOICE-READ` |
| Version | `2.3.0` |
| Status | `approved` |
| Owner | Billing Platform Team |
| Security reviewer | Application Security Team |
| Action | `invoice:read` |
| Resource | A specific invoice (`invoice`) |
| PEP | Invoice Service at handlers and data layer |
| PDP/PIP | Policy engine and membership/owner/classification stores |
| Default outcome | `DENY` |
| Conflict policy | Explicit deny takes priority; missing required data → deny |

Illustrative permissions:

- Role `billing-admin` in a tenant grants `invoice:read:any`.
- Role `billing-viewer` in a tenant grants `invoice:read:own`.
- Role `billing-compliance` additionally grants `invoice:read:sensitive`; this right **does not by itself grant** reading all invoices.
- Roles take effect **within the tenant where assigned**, never system-wide.

### 5.2. Subject, action, resource, context definitions

**Subject:** authenticated effective user, including principal kind/issuer/ID. If called via a service, preserve the **caller service** identity and trusted delegation scope. Service-only tasks must use a separate approved policy.

**Action:** `invoice:read` means reading standard fields of **a single invoice**. `invoice:export`, `invoice:update`, `invoice:delete`, and reading other sensitive fields are distinct actions/privileges.

**Resource:** `invoice_id` within `tenant_id`, `owner_id`, and `classification` label loaded from authoritative sources. Although clients send IDs and tenants in URLs, the server must verify the resource **actually belongs to that scope**.

**Context:** active tenant membership, granted permissions in the tenant, ownership relation, delegation state, caller workload permissions (if any), policy revision, and relevant ABAC conditions.

### 5.3. Testable rules

**DENY before ALLOW** whenever any condition holds:

1. Invalid credentials or unable to establish a trusted subject.
2. User no longer holds active membership in the tenant containing the invoice.
3. Requested tenant differs from verified/permitted tenant.
4. Unable to verify owner, classification, or required permission data.
5. Service-to-service call path lacks workload `invoice:read` rights or valid delegation.
6. Invoice is labeled `restricted` while subject lacks `invoice:read:sensitive`.

If not denied above, **ALLOW** only when at least one condition holds:

- Subject holds `invoice:read:any` in the tenant.
- Subject holds `invoice:read:own` in the tenant **and** `invoice.owner_id == subject.id`.

If no ALLOW condition matches, outcome is **DENY**. Never infer that `billing-compliance` automatically grants `invoice:read:any`; an add-on permission for sensitive data does not replace baseline read permission.

### 5.4. Decision table

Assume all requests carry valid tokens unless noted; invoice `INV-42` belongs to tenant A, owner Alice.

| Request | Membership / permission | Other context | Decision |
| --- | --- | --- | --- |
| Alice reads `INV-42` | `invoice:read:own` in A | Owner Alice, label `normal` | **ALLOW** |
| Bob reads `INV-42` | Only `invoice:read:own` in A | Owner is Alice | **DENY** |
| Bob reads `INV-42` | `invoice:read:any` in A | Label `normal` | **ALLOW** |
| Bob reads `INV-42` | `invoice:read:any` in tenant B | Invoice belongs to A | **DENY** |
| Alice reads `INV-42` | `invoice:read:own` in A | Label `restricted`, lacks `read:sensitive` | **DENY** |
| Alice reads `INV-42` | `read:own` and `read:sensitive` in A | Label `restricted`, owner Alice | **ALLOW** |
| Bob reads `INV-42` | Only `read:sensitive` in A | Label `restricted` | **DENY** |
| Alice reads `INV-42` | Role just revoked | No current permission | **DENY** |
| Alice reads `INV-42` via service | User permitted | Caller service lacks API permission | **DENY** |
| Alice reads cross-tenant invoice | User permitted in A | Invoice in B | **DENY** |
| Request missing token | No authenticated subject | Regardless of invoice existence | **Unauthenticated; no access** |
| Alice reads `INV-42` | Permission appears valid | PDP/membership unavailable | **No access; handle operational error** |

In the table, shorthand `read:own` and `read:sensitive` stand for `invoice:read:own` and `invoice:read:sensitive`.

### 5.5. Defining public errors

- **401:** missing or unverified credentials.
- **403:** authenticated, unauthorized, **when policy allows revealing the resource's existence**.
- **404:** resource does not exist **or** exists yet caller must not know. Hidden cases must return consistent responses per policy.
- **5xx:** policy/attribute infrastructure failure preventing permission verification; **never allow reading data**.

HTTP status, audit reason code, and PDP effect are three distinct things. Policy documentation must specify both business behavior and error disclosure rules; not every `DENY` maps to `403`.

## 6. Translating policy documents into server-side decisions

The TypeScript snippet below expresses only the **decision logic** for `AUTHZ-INVOICE-READ`. `principal`, `permissions`, `membership`, `invoice`, and `callerServiceAllowed` must arrive from a verified context. Attribute-loading and token-checking functions are omitted from the example.

```typescript
type Invoice = {
  id: string;
  tenantId: string;
  ownerId: string;
  classification: "normal" | "restricted";
};

type VerifiedInput = {
  subjectId: string;
  verifiedTenantId: string;
  membershipActive: boolean;
  permissions: ReadonlySet<string>;
  callerServiceAllowed: boolean;
  delegationValid: boolean;
  invoice: Invoice | null;
};

type Decision = "ALLOW" | "DENY";

function canReadInvoice(input: VerifiedInput): Decision {
  const { invoice, permissions } = input;
  if (!invoice) return "DENY";

  // Deny conditions derived from the active policy version.
  if (!input.membershipActive) return "DENY";
  if (invoice.tenantId !== input.verifiedTenantId) return "DENY";
  if (!input.callerServiceAllowed || !input.delegationValid) return "DENY";
  if (invoice.classification === "restricted" &&
      !permissions.has("invoice:read:sensitive")) return "DENY";

  const canReadAny = permissions.has("invoice:read:any");
  const canReadOwn =
    permissions.has("invoice:read:own") &&
    invoice.ownerId === input.subjectId;
  return canReadAny || canReadOwn ? "ALLOW" : "DENY";
}
```

**Scope boundary:** `canReadInvoice` receives **already-verified** inputs, not client data. Never let clients self-declare `membershipActive=true`, `callerServiceAllowed=true`, or `ownerId`. The server must authenticate requests, verify issuer/audience when using tokens, fetch memberships and invoice details from trusted sources, enforce policy inside Invoice Service, and bind tenant/owner into DB queries or appropriate RLS.

For data reads:

```sql
SELECT id, tenant_id, owner_id, classification, amount
FROM invoices
WHERE id = $1 AND tenant_id = $2;
```

The tenant parameter here must be the **verified tenant**. Evaluate policies after loading metadata, prior to returning sensitive fields. For list/search/export APIs, filter objects by permission beforehand or at the query layer, avoiding loading entire datasets and accidentally leaking counts, pagination, or out-of-scope fields.

## 7. Documenting decision inputs and trust boundaries

A seemingly clear policy remains dangerous if it fails to explain **where attributes originate**.

| Attribute | Authoritative source | Must not be inferred from |
| --- | --- | --- |
| `subject.id`, issuer, principal kind | Auth middleware / verified token | Client-sent `X-User-Id` |
| `caller_service` | Workload identity, audience-verified service token | Service name in request body |
| Current `tenant_id` | Verified tenant context and membership | Raw `?tenantId=A` query parameter alone |
| `permissions`/roles | IAM/role assignments, policy registry, live grant store | Unchecked stale role claims |
| `invoice.owner_id`, `classification` | Data-owning service's repository/DB | Client-declared `ownerId` |
| `delegation`/impersonation | Controlled, time-bounded delegation flow | Self-declared `X-Act-As` |
| `policy_version` | Registry/deployment metadata of running policy | Arbitrary client version string |

Also document **freshness**: whether roles/memberships are cached, cache lifetimes, post-revocation invalidation, and behavior when PDP/PIP disconnects. If policies use time-, location-, or device-risk-based ABAC conditions, document when and how those attributes are computed, including when they cannot be cached safely.

### Where do PEP, PDP, and PIP sit?

```mermaid
flowchart LR
    U[User or service caller] --> G[API / Gateway]
    G --> PEP[Invoice Service: PEP]
    PEP --> PIP[Membership + Invoice DB: PIP]
    PEP --> PDP[Policy Decision Point]
    PIP --> PDP
    PDP -->|ALLOW or DENY| PEP
    PEP -->|ALLOW: scoped query| DB[(Invoice data)]
    PEP --> AUD[(Audit events)]
```

- **PEP (Policy Enforcement Point):** where requests are blocked or permitted to proceed; for invoice data, this is the **data-owning service** and appropriate query layers.
- **PDP (Policy Decision Point):** where rules are evaluated against input attributes.
- **PIP (Policy Information Point):** source supplying required attributes such as memberships, owners, ACLs, and resource states.

If the same decision is checked at both gateway and service, documentation must assign **each point's responsibility** rather than assuming the gateway replaces service-level object checks. Workers, message handlers, GraphQL resolvers, searches, and exports must also have equivalent enforcement paths when touching the same data.

## 8. Traceability across requirements, docs, rules, code, and tests

Policy documentation becomes practical when **live running rules** can be verified against it.

Illustrative traceability table:

| Requirement | Policy rule | Enforcement point | Test evidence |
| --- | --- | --- | --- |
| Only tenant members may read invoices | `membership.active` and tenant match | `InvoiceService.readInvoice` + repository | Cross-tenant A→B test |
| Viewers may read only own invoices | `read:own AND owner == subject` | PDP/PEP | Bob reading Alice's invoice → DENY |
| Restricted data needs extra permission | `classification == restricted → read:sensitive` | PDP and field projection | Restricted without grant → DENY |
| Calling services must be authorized | `caller_service_allowed` + delegation | Auth middleware + PDP | Unauthorized service does not yield ALLOW |
| Missing policy input must deny | `missing_attribute → DENY` | PEP/PDP error handling | PIP timeout / unknown owner test |
| Role revocation must refresh permissions | Revision/invalidation rule | IAM events + cache/authz layer | Role removal and post-revocation request test |

**Never let code paths or test names in documentation become stale.** When modules/handlers are renamed, update documentation alongside code changes. Use policy IDs/versions, test tags, or repository links to reduce traceability drift.

### Using decision tables for testing

Create tests for every **ALLOW** and **DENY** row, then add "single-attribute mutation" checks:

- Keep user, switch tenant A to B.
- Keep tenant, switch owner Alice to Bob.
- Keep user/resource, switch `invoice:read` to `invoice:export`.
- Keep request, remove role or group in IAM.
- Keep everything else, change `classification=normal` to `restricted`.
- Keep user, switch caller service or end impersonation session.

This uncovers undocumented policies or implementations missing a context dimension.

## 9. Versioning and approving policy documentation changes

A policy serving multiple services can shift security behavior broadly. Documentation should be reviewed alongside executable policies.

### Recommended lifecycle

```mermaid
flowchart TD
    A[Propose policy change] --> B[Write requirements and impact]
    B --> C[Update policy spec and decision table]
    C --> D[Business + security review]
    D --> E{Approved?}
    E -- No --> C
    E -- Yes --> F[Update rules/code + tests]
    F --> G[Regression and cross-tenant tests]
    G --> H[Versioned deployment/rollout]
    H --> I[Monitor decisions and audits]
    I --> J[Assess divergence; roll back if needed]
```

A change may **expand permissions** (allowing more callers), **narrow permissions**, or merely edit text without altering behavior. Record change categories and appropriate approvers. Permission expansions or changes touching sensitive data typically require deeper security review.

A history entry might contain:

```text
policy_id: AUTHZ-INVOICE-READ
from_version: 2.2.0
to_version: 2.3.0
change: restricted invoices require invoice:read:sensitive
rationale: protect classified billing data
requested_by: billing-product
reviewed_by: application-security
approval_ref: change-482
effective_at: 2026-12-01T00:00:00Z
rollout: staged by service/environment
rollback_ref: release-previous-policy
```

Values above are **illustrative data only**. "Approved" does not mean deployed; "deployed" does not mean every replica, cache, and worker already runs the new version. Keep **documentation policy version**, **deployment artifact version**, and **actual request-handling version** distinct.

### Documenting permission revocation and caching

When updating policies or removing roles, cached `ALLOW` decisions can remain valid. Policy documentation should specify:

- Effective times and expected propagation windows (e.g., revocation SLA).
- Data sources whose revisions must increment: role assignments, memberships, ACLs, policies.
- How invalidation events are emitted and consumed; handling delayed or lost events.
- High-risk actions that must bypass caches or recheck live permissions.
- How to detect requests still evaluated against stale policy versions or decisions.

**TTLs bound maximum staleness under proper configuration; they do not guarantee instant revocation.** If JWTs carry previously granted roles, design live effective-permission checks or risk-appropriate mitigations.

## 10. Reviewing policy documentation before release

Usable documentation should pass these questions:

1. **Purpose:** Why does the permission exist, who owns it, and what does the change impact?
2. **Subject:** Who is authenticated; are actor, effective subject, caller service, and target user distinguished?
3. **Action:** Are read, update, delete, export, admin, and sensitive-field access distinguished?
4. **Resource:** Are tenant, owner, data labels, ACLs, and guessable IDs addressed?
5. **Context:** Where do RBAC/ABAC conditions, delegation, time, and current state originate?
6. **Rule combining:** How are default DENY, conflicts, missing data, and policy errors specified?
7. **Enforcement:** Which APIs, jobs, message handlers, searches, bulk endpoints, and field projections must check?
8. **Tests:** Are allow, deny, cross-tenant, role/owner change, and policy-failure cases covered?
9. **Audits:** Can decisions trace back to actor, action, resource, policy version, and reason code?
10. **Lifecycle:** Who approved, when does it apply, how to roll back, and do docs/code share versions?

### Common documentation mistakes

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Writing only "admin can do everything" | Unclear which tenant's admin, on which resources | Specify explicit scope and action/resource lists |
| Listing only roles without permissions/actions | Implicitly over-grants other endpoints | Use role–permission matrices and action semantics |
| Omitting DENY/default behavior | Implementers choose inconsistent logic | Specify fail-closed behavior and combining algorithms |
| Omitting owner/tenant source | Client headers or spoofed payloads trusted | Record authoritative attribute sources |
| Writing only "checked at gateway" | Internal services skip object-level rights | Define PEPs at service/data layers |
| Using only ALLOW examples | Misses BOLA and privilege escalation | Document DENY tests and cross-tenant/owner data |
| Not describing role revocation and caching | Stale ALLOWs persist | Document revisions, invalidation, TTLs, and SLAs |
| Updating docs without updating tests/code | System runs different behavior from spec | Require reviews and tests alongside changes |
| Logging excessive sensitive info | Leaks tokens, PII, or protection strategies | Log minimal audits and enforce log access control |

## 11. Auditing and reconciling deployed behavior

Every significant decision should link to an **actual policy ID/version**, especially high-privilege actions such as role assignment/removal, exports, impersonation, and policy edits.

Example internal log record:

```json
{
  "event_type": "authorization.decision",
  "request_id": "req-8fa",
  "actor": {"kind":"user","id":"usr-alice"},
  "effective_subject": {"kind":"user","id":"usr-alice"},
  "action": "invoice:read",
  "resource": {"type":"invoice","requested_id":"INV-42"},
  "tenant_id": "tenant-a",
  "decision": "DENY",
  "reason_code": "SENSITIVE_GRANT_REQUIRED",
  "policy_id": "AUTHZ-INVOICE-READ",
  "policy_version": "2.3.0",
  "enforcement_point": "invoice-service"
}
```

This is an **access-restricted internal log**. Public APIs may return only a generic `403` or `404` per resource-hiding policy without sending full policy rules or reason codes to callers. Never log access tokens, secrets, or unnecessary customer data.

Audits and telemetry help detect drift between documentation and implementation:

- Requests expected to `DENY` per documented policy yet yielding `ALLOW` in practice.
- A service continuing to run an old policy version past rollout completion.
- Export/search paths failing to enforce identical tenant/object conditions.
- Spikes in `DENY` rates or policy errors post-release.
- Caches returning `ALLOW` after permissions or ACLs changed.

Logs reflect only **observed requests**; they cannot prove all future requests will behave properly. Combine **automated tests, policy simulation, code reviews, deployment checks, and production audits** for stronger assurance.

## 12. Applied exercise

A SaaS platform has three tenants. Employee Minh holds `project-editor` in tenant A and may edit documents he created. Lan is an administrator of tenant B. `Export Service` runs document export jobs on users' behalf. The development team currently uses a policy doc stating only:

> "Editors can edit documents. Admins can view everything. Export Service can access data to generate reports."

Rewrite this into a review-ready policy document:

1. Specify **policy ID, version, owner, scope, actions**, and tenant-scoped role definitions.
2. Describe subject/actor/effective subject when `Export Service` acts on Minh's behalf; workload authentication and service delegation.
3. Define resource, owner, tenant, state, and ABAC conditions checked before editing/exporting.
4. Write **ALLOW, DENY, default, and missing-attribute** conditions; clarify whether Lan (admin of tenant B) may view tenant A documents.
5. Design a decision table with at least eight rows covering two users, two tenants, owner changes, revoked roles, and delayed jobs.
6. Identify PEP/PDP/PIP, repository filter layers, and data that must never come from client-supplied headers.
7. Propose regression tests, audit events logging policy versions, invalidation SLAs, and a rollout/rollback plan.

**Self-assessment criteria:** another reader can independently determine the exact decision for each case, identify which data is trustworthy, locate which code/enforcement points need updates, and see tests proving the rules are enforced.

## Key takeaways

**Policy documentation** is valuable when it turns authorization intent into **deterministic, scoped rules backed by trusted attribute sources and test evidence**. Complete authorization documentation connects **subject–action–resource–context** with roles/permissions, tenants, object-level rights, ABAC conditions, DENY behavior, server-side enforcement points, audits, and version/approval lifecycles. Whenever documentation, implemented rules, and runtime behavior diverge, detect, reconcile, and fix them in sync.
