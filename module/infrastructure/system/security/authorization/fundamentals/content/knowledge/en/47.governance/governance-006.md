# Exception approval: Controlled approval of authorization policy exceptions

## Lesson objectives

In the **Governance** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, this lesson explains how to intake, evaluate, approve, enforce, and revoke **authorization exceptions** when standard access rules do not meet a special business need.

Exceptions are handled as evidenced governance decisions, not a shortcut to "skip permission checks." Learners apply the **subject–action–resource–context** model, RBAC, ABAC, object/tenant-level permissions, server-side enforcement, policy management, auditing, and access-control vulnerability testing.

Upon completing this lesson, you will be able to:

- Distinguish **exception request**, **risk acceptance**, **approval**, **temporary grant**, and **emergency/break-glass access**.
- Determine which exceptions may be considered and which **must never** bypass mandatory security boundaries.
- Design an exception record clearly specifying **subject, action, resource, tenant, conditions, justification, owner, approver, effective time, and expiration**.
- Establish **least privilege, separation of duties (SoD)**, approver controls, and limits on self-granting.
- Apply approved decisions in the Policy Decision Point (PDP) and Policy Enforcement Point (PEP) **without trusting client-supplied data**.
- Design auditing, alerting, monitoring, expiration, revocation, access reviews, and negative authorization tests for exceptions.

## 1. Why is an exception approval workflow needed?

Suppose a company provides an invoice-management SaaS with a standard policy:

> Support staff may view only customer account metadata; they must not read invoices containing sensitive payment information.

During a reconciliation incident, support engineer Minh needs to view **one invoice** in customer tenant B to identify the root cause. If the system offers only two choices—deny every case or grant an indefinite `tenant-admin` role—the organization easily creates **excessive permissions** and **privilege creep**.

A secure exception approval workflow enables **requesting a narrow, time-bounded permission**, approved by the customer owner and a risk reviewer, enforced accurately in the service, audited, and automatically invalidated after the approved duration.

However, **being approved** does not mean bypassing every safeguard. The operator must still have an authenticated identity; the permission applies only within the approved tenant/resource/action; data outside the exception remains blocked.

### How do exceptions differ from routine permissions?

| Concept | Meaning | Example |
| --- | --- | --- |
| **Standard policy** | Long-lived default access rule | `billing-viewer` reads shared invoices in their own tenant |
| **Exception request** | Proposal for a specifically scoped permission change | Minh requests reading `INV-B42` to handle ticket `INC-104` |
| **Approval** | Authorized party accepts the request after evaluation | Data owner and security reviewer approve |
| **Risk acceptance** | Accountable party accepts bounded, time-limited residual risk | Permit reading invoice with sensitive fields masked for 30 minutes |
| **Exception grant** | Enforceable permission record with scope and validity | `invoice:read` on `INV-B42` for Minh, 14:00–14:30 |
| **Break-glass** | Emergency access path with heightened controls | Service recovery rights when standard approval is too slow |

A ticket marked "Approved" is **governance evidence**, not automatically an active permission. Only when the authorization system issues a valid grant and PEP/PDP evaluate it within scope can the request be `ALLOW`ed.

## 2. Which boundaries allow creating exceptions?

Not every rule can have an "exception." Separate **hard constraints** from **waivable business policy** directly in your policy specification.

### 2.1. What must not be bypassed via a routine approval

- **Identity authentication:** never grant access to forged tokens, wrong issuer/audience, expired tokens, or sessions revoked per policy.
- **Tenant boundaries lacking valid delegation:** tenant A's approval does not grant access into tenant B; cross-tenant exceptions require explicit policy, owner, and target-tenant approval authority.
- **Mandatory data/legal/contractual restrictions:** never let an admin arbitrarily sign off on exceptions violating non-waivable obligations.
- **Resource identity and execution authority:** never trust client-declared `invoiceId`, `ownerId`, `tenantId`, or `approved=true`.
- **Policy/approval/audit integrity:** never let the exception requester edit approval decisions or delete evidence.
- **Actions explicitly barred from exception paths by policy:** e.g., intentionally prohibiting exporting all sensitive customer data to support.

An organization may define an authenticated cross-tenant support path with target-owner approval and explicit delegation. That is a **designed exception policy**, not "dropping tenant checks altogether."

### 2.2. Which exceptions may be considered?

Examples suitable for risk-based evaluation:

| Need | Proposed exception | Required bounds |
| --- | --- | --- |
| Customer incident support | View one specific invoice | Target tenant, ID, read-only, field masking, ticket, duration |
| Ad-hoc audit | Export a selected set of documents | Tenant/project, ID list, format, owner approval, retention |
| Emergency operations | Perform special maintenance action | Break-glass, MFA/step-up, dual control where feasible, strong audit |
| Patch deployment | Allow release publisher to promote an off-schedule digest | Artifact digest, repo, environment, change record, permission expiry |
| Data recovery | Bounded access to backups | Restore job, workload identity, key scope, monitoring, post-review |

Never approve "give user full access until done" when you can grant **one exact action on one resource set** for a short duration.

## 3. Specifying exceptions with subject–action–resource–context

For PEP/PDP enforcement, requests need precise definitions:

| Dimension | What to record | What to avoid |
| --- | --- | --- |
| **Subject** | Principal kind, issuer, subject ID, effective user if delegated | Writing only a display name like "Minh" that cannot be verified |
| **Action** | Specific permission: `invoice:read`, `document:export`, `role:assign` | "Full access," "admin everything" |
| **Resource** | Tenant ID, resource type/ID, project, data labels, object list | System-wide wildcards or arbitrary tenants |
| **Context** | Ticket, purpose, environment, approval, time window, policy revision, MFA/step-up | `approved=true` sent by the caller |
| **Effect** | Which rule conditions may be waived; which mandatory conditions stay active | Leaving precedence against DENY undefined |

Illustrative exception record example:

```yaml
exception_id: EXC-1042
policy_id: AUTHZ-INVOICE-READ
policy_version_at_request: v12
requested_by: usr-minh
subject:
  kind: user
  issuer: corp-idp
  id: usr-minh
action: invoice:read
resource:
  tenant_id: tenant-b
  type: invoice
  ids: [INV-B42]
constraints:
  access_mode: read_only
  allowed_fields: [id, status, total_amount]
  requires_active_session: true
  requires_step_up: true
business_context:
  incident_ref: INC-104
  justification: "Invoice reconciliation failure"
review:
  resource_owner_approver: tenant-b-billing-owner
  security_approver: security-reviewer-1
window:
  starts_at: "2026-12-01T07:00:00Z"
  expires_at: "2026-12-01T07:30:00Z"
status: approved
```

This is an **illustrative schema**, not an active IAM file or an automatic grant state. The `review` and `status` attributes must be backed by **server-side approval service records**; never trust YAML uploaded by the requester.

### Minimum scope

Define an exception as a set of verifiable constraints:

```text
exception_scope = (
  subject_id,
  tenant_id,
  action,
  resource_type,
  allowed_resource_ids,
  permitted_fields,
  valid_time_window,
  context_requirements
)
```

A valid request must match **all** relevant constraints. If it matches subject and action yet differs in tenant, resource, or window, it must be **DENY**ed.

## 4. Roles and Separation of Duties

Approving an exception is itself an **authorization decision**. The approval endpoint must verify who may act on which request and in which tenant.

| Role | Primary responsibility | Must not inherently do |
| --- | --- | --- |
| **Requester** | State purpose, scope, duration, ticket, and needed data | Self-approve or self-extend grants |
| **Resource/data owner** | Confirm need, resource scope, and data-access suitability | Approve outside owned scope |
| **Security/risk reviewer** | Assess consequences, compensating controls, non-waivable rules | Activate runtime permissions without proper approval |
| **Authorized approver** | Render approve/deny decision per risk tier | Use a tenant A role to approve a tenant B request |
| **IAM/policy service** | Activate approved grants, enforce TTL/revisions, audit | Trust `status=approved` in a request body |
| **PEP/PDP** | Check each request against active entitlements and exception scope | Bypass every DENY when an exception ID is present |
| **Auditor/reviewing owner** | Reconcile grants, decisions, and post-use actions | Edit/delete audit logs to legitimize access |

**SoD:** for sensitive exceptions, the requester cannot self-approve; approvers need appropriate independence and exact scope. Approval may be two-tiered: data owner plus security/risk approver. Low-risk requests may use different pre-defined approval policies.

### Approver authority source

Calling `POST /exceptions/EXC-1042/approve` is not valid simply because the token has role `manager`. The server must verify:

- The approver is authenticated, active, and holds `exception:approve` for the exact **exception category, tenant, and resource/scope**.
- No self-approval and no SoD conflict.
- The request is in an approvable state; scope data did not mutate after review.
- Approval matches the exact **request version/digest** and cannot be replayed after edits.
- Approver count and review tier satisfy the risk tier.

## 5. Workflow: request → assess → approve → activate → expire

```mermaid
flowchart TD
    A[Requester creates request] --> B[Validate subject, action, tenant, resource, TTL]
    B --> C[Classify risk + check hard constraints]
    C --> D{Is exception eligible?}
    D -- No --> REJ[REJECTED + audit]
    D -- Yes --> E[Resource owner review]
    E --> F[Security/risk review per risk tier]
    F --> G{Approval valid, SoD met?}
    G -- No --> REJ
    G -- Yes --> H[APPROVED: record version-bound decision]
    H --> I[Activate scoped grant + expiry + revision]
    I --> J[ACTIVE: PEP/PDP check every request]
    J --> K{Expired, revoked, or conditions changed?}
    K -- No --> J
    K -- Yes --> L[REVOKED / EXPIRED]
    L --> M[Invalidation + post-review + audit]
```

### 5.1. Illustrative state flow

| State | Meaning | Does it permit using the exception? |
| --- | --- | --- |
| `DRAFT` | Newly created, not yet submitted | **No** |
| `SUBMITTED` | Awaiting completeness check | **No** |
| `IN_REVIEW` | Owner/security evaluating | **No** |
| `REJECTED` | Ineligible or denied | **No** |
| `APPROVED` | Approved but grant not yet activated | **No** |
| `ACTIVE` | Grant committed and within approved window | **Potentially**, if all other PEP/PDP conditions pass |
| `EXPIRED` | Past `expires_at` | **No**, even if cleanup job has not run |
| `REVOKED` | Revoked early | **No** |
| `CLOSED` | Post-review/record closure complete | No active grant remains |

Not every app needs these exact state names; what matters is that **approval and activation are distinct events**, and expiry/revocation are **enforced at decision time** rather than depending on a cleanup cron job.

### 5.2. Scope changes after approval

If the requester changes `INV-B42` to `INV-B43`, changes read to export, switches tenants, or extends 30 minutes to 24 hours, that is a **new request or revision requiring re-approval**. The system must never carry old approvals onto modified content.

Technical tip: store a `request_version` or canonical digest of authorization-relevant fields; approvals reference that exact version. Activation must verify the record is unchanged, approvals are complete, and create the grant **atomically** with audit/outbox.

### 5.3. Defining who may revoke

Revocation authority may rest with IAM operators, resource owners, or Security per policy. During an incident, **early revocation** must be available without waiting through another complex approval chain. The revoke API also requires authentication, scope checks, idempotency, and auditing.

## 6. Risk assessment before approval

An exception should never be approved merely because it is "urgent." Document:

1. **Purpose and necessity:** why can't standard workflows or existing permissions solve this?
2. **Affected data:** public/internal/restricted; personal, financial, or specially protected information?
3. **Scope:** one object, multiple objects, one tenant or multiple, one action or bulk export?
4. **Impact:** read-only or able to edit, delete, change permissions, deploy, or fetch secrets?
5. **Abuse potential:** what other permissions does the principal hold; are sessions/credentials shared?
6. **Compensating controls:** field restrictions, masking, step-up/MFA, independent approval, session recording, and appropriate monitoring.
7. **Duration:** when it auto-expires, who inspects outcomes, and is there rollback?
8. **Residual risk and accountability:** who accepts it, under which policy?

### Illustrative risk classification

| Tier | Example | Illustrative review/conditions |
| --- | --- | --- |
| **Low** | View metadata of a non-sensitive internal document | Appropriate owner, narrow scope, short TTL |
| **Medium** | Read one customer invoice after masking sensitive fields | Resource owner + risk review, detailed audit |
| **High** | Bulk export or mutating critical data | Dual approval, data limits, step-up, post-use review |
| **Very high / non-waivable** | Grant tenant-wide admin or access data barred by law/contract | May be **denied outright** or require a separate special process |

Tiers, approvers, and durations in this table are **examples**, not fixed standards. Each organization needs a governance policy setting thresholds based on sensitivity, legal duties, and real risk.

### A better option than repeated exceptions

If multiple teams repeatedly request the same exception, evaluate:

- Is standard policy overly rigid, lacking a narrow role/permission for a legitimate need?
- Can time-bounded **delegated access** replace admin permissions?
- Can a masked report be provided instead of raw read access?
- Should operational workflows improve rather than granting extra permissions?

Repeated exceptions must not become unmanaged "shadow rules." However, **never convert repeated exceptions into default permissions** without threat and data evaluation.

## 7. Enforcing exceptions in PDP and PEP

### 7.1. Never design "approved exception ⇒ full ALLOW"

Counter-example:

```typescript
// WRONG: Checking only a client-supplied exception ID.
if (req.headers["x-exception-id"] &&
    await exceptions.isApproved(req.headers["x-exception-id"])) {
  return "ALLOW"; // Skips subject, action, tenant, resource, TTL.
}
```

This fails because an exception ID can leak or be replayed on different requests. An exception for **Minh to read INV-B42** is not a ticket for **Lan to delete INV-B99** or to read the entire tenant.

### 7.2. TypeScript example: Deciding from a verified grant

Assume `VerifiedActor` and `TrustedResource` are built by the service from authentication and real metadata; `ExceptionGrant` is loaded from an **authoritative entitlement source**. The example permits exceptions only for `invoice:read` on one invoice, not `invoice:export`.

```typescript
type VerifiedActor = {
  id: string;
  issuer: string;
  sessionActive: boolean;
  stepUpSatisfied: boolean;
};

type TrustedInvoice = {
  id: string;
  tenantId: string;
  classification: "normal" | "restricted";
};

type ExceptionGrant = {
  id: string;
  subjectId: string;
  subjectIssuer: string;
  action: "invoice:read";
  tenantId: string;
  invoiceId: string;
  status: "ACTIVE" | "REVOKED" | "EXPIRED";
  startsAtMs: number;
  expiresAtMs: number;
  allowedFields: ReadonlySet<string>;
  requiresStepUp: boolean;
  approvedVersion: number;
};

type Decision = {
  effect: "ALLOW" | "DENY";
  permittedFields: readonly string[];
  reason: string;
};

const EXCEPTION_READ_FIELDS =
  new Set(["id", "status", "total_amount"]);

function evaluateInvoiceReadException(
  actor: VerifiedActor,
  invoice: TrustedInvoice,
  grant: ExceptionGrant | null,
  nowMs: number
): Decision {
  const deny = (reason: string): Decision => ({
    effect: "DENY", permittedFields: [], reason
  });

  if (!actor.sessionActive) return deny("SESSION_NOT_ACTIVE");
  if (!grant) return deny("NO_APPLICABLE_EXCEPTION");
  if (grant.status !== "ACTIVE") return deny("EXCEPTION_NOT_ACTIVE");
  if (grant.subjectId !== actor.id ||
      grant.subjectIssuer !== actor.issuer) {
    return deny("SUBJECT_MISMATCH");
  }
  if (grant.action !== "invoice:read") return deny("ACTION_MISMATCH");
  if (grant.tenantId !== invoice.tenantId) return deny("TENANT_MISMATCH");
  if (grant.invoiceId !== invoice.id) return deny("RESOURCE_MISMATCH");
  if (nowMs < grant.startsAtMs || nowMs >= grant.expiresAtMs) {
    return deny("EXCEPTION_OUTSIDE_WINDOW");
  }
  if (grant.requiresStepUp && !actor.stepUpSatisfied) {
    return deny("STEP_UP_REQUIRED");
  }
  // Hard constraint in this example: restricted cannot be read via this exception.
  if (invoice.classification === "restricted") {
    return deny("NON_WAIVABLE_CLASSIFICATION");
  }

  // Expose only fields that are both approved and in the safe allowlist.
  const permittedFields = [...EXCEPTION_READ_FIELDS]
    .filter(field => grant.allowedFields.has(field));
  if (permittedFields.length === 0) return deny("NO_ALLOWED_FIELDS");
  return { effect: "ALLOW", permittedFields, reason: "EXCEPTION_MATCHED" };
}
```

This is a **narrow logic model**, not a full PDP. In production:

- Verify the grant source is **approved and activated**, linked to the right `approval_version`/risk tier and unrevoked; never let clients construct fake `ExceptionGrant` structures.
- Verify principal/issuer, tenant/membership, or policy-approved cross-tenant delegation conditions; never skip those checks because a grant exists.
- For `classification=restricted`, the illustrative policy **prohibits this exception** with no override branch.
- Actually apply `permittedFields` for **field projection** before returning responses; never return the full record and merely log field names.
- Ensure requests go through the **proper PEP** in the Invoice Service across REST, GraphQL, search, file download, export, and workers; a gateway rule never replaces object-level checks.
- If the policy engine, grant store, or required metadata fails, **never return ALLOW** (*fail closed*). Operational failures may return a distinct error contract rather than conflating them with missing user permissions.

### 7.3. Combining with standard policy

An appropriate evaluation model when policy permits read exceptions:

```text
if authentication invalid:
    return UNAUTHENTICATED

if a non-waivable security constraint fails:
    return DENY

normal = evaluate_standard_policy(subject, action, resource, context)
if normal == ALLOW:
    return ALLOW

if normal == DENY_FOR_WAIVABLE_BUSINESS_RULE:
    return evaluate_authorized_exception_grant(...)

return DENY or INDETERMINATE according to policy/error contract
```

**Crucial:** the algorithm invokes exceptions only for conditions **defined as waivable**. Never turn every `DENY` into an invitation to try exceptions; specifically, never override explicit denies belonging to hard constraints, mandatory tenant isolation, or unverifiable decisions.

## 8. Activation, expiration, revocation, and race conditions

An approval is safe only if grants activate and revoke **on time**. Setting a UI TTL and waiting for a batch cleanup job can leave an unauthorized access window open.

### 8.1. Grant activation transaction

Example described with SQL and server operations:

```sql
-- PSEUDOCODE SQL: transaction locks record and checks policy in service.
BEGIN;

SELECT id, status, request_version, requester_id, tenant_id
FROM exception_requests
WHERE id = $1
FOR UPDATE;

-- Service checks APPROVED, matching request_version, sufficient independent approvers,
-- non-waivable policies, tenant scope, TTL, and actor's activate permission.

INSERT INTO exception_grants (
  request_id, subject_id, action, tenant_id, resource_type,
  resource_id, starts_at, expires_at, status
) VALUES (
  $1, $2, 'invoice:read', $3, 'invoice', $4,
  $5, $6, 'ACTIVE'
);

UPDATE exception_requests
SET status = 'ACTIVE'
WHERE id = $1 AND status = 'APPROVED';

-- Write audit outbox and invalidation event in the same transaction.
COMMIT;
```

This is a process illustration, **not complete secure SQL**: the check comments represent mandatory logic to implement, row counts/state transitions must be verified, and uniqueness/idempotency enforced. Never run `INSERT` alone without verifying approvals and actor authorization.

### 8.2. Expired permissions must self-DENY

At every decision point:

```text
active = (
  grant.status == ACTIVE
  AND grant.starts_at <= trusted_now
  AND trusted_now < grant.expires_at
  AND grant.policy_version_is_accepted
  AND grant.revocation_revision_is_current
)
```

The instant `trusted_now >= expires_at`, the grant loses effect; cleanup jobs are strictly housekeeping. If the PEP caches decisions, enforce freshness and bind cache keys to subject, action, tenant, resource, exception/grant revision, and time window.

### 8.3. Revocation and active sessions

When a grant is revoked, Minh's token/session may still be valid. **Continued valid authentication does not mean the exception authorization remains active**. The system must increment revisions, invalidate caches, or check live entitlement state per SLA; high-risk actions may require online checks.

If the data owner, classification, or tenant membership changes while a grant is active, the PEP must apply defined policy: re-evaluate against new metadata or halt until re-approved. Never shift `INV-B42`'s grant onto another object just because ownership changed.

### 8.4. TOCTOU and concurrent requests

A request that already read an approval may proceed right as an approver revokes or the window expires. For **write, delete, export, or role-management** actions, evaluate permissions close to execution time, use transactions/revisions/conditional writes, and recheck prior to commit based on risk. Never enqueue an export job while a grant is valid and let a worker use unbounded privileges after the grant expires.

## 9. Break-glass: Handling emergency exceptions without creating a "backdoor"

Some incidents cannot wait for full standard approval chains. **Break-glass** is a pre-governed dedicated process, not a secret bypass endpoint.

Common safeguards:

1. **Dedicated emergency accounts/principals**, tightly controlled and never used for daily business operations.
2. **Strong authentication/step-up** and constrained usage context; if dependent infrastructure fails, design controlled emergency access paths ahead of time.
3. **Just-in-time, short duration, minimal scope**; never default to `*:*` across all tenants.
4. **Log justification and incident ID**, sending immediate alerts to monitors.
5. **Dual control** when feasible; if waiting for approval is impossible, mandate independent post-incident review with explicit risk-acceptance accountability.
6. **Tamper-resistant auditing**, capable of recording events even during partial infrastructure outages.
7. **Auto-revocation** and post-incident verification; review every piece of data/action accessed.

### What must not be assumed

Never slap an "emergency" label to disable mandatory controls or create long-lived ownerless tokens. If the system protects multi-tenant data, emergency paths must still enforce valid tenant scopes or follow a reviewed cross-tenant policy with an ultra-narrow scope.

### Sample emergency workflow

```mermaid
sequenceDiagram
    autonumber
    actor U as Incident responder
    participant IAM as Emergency access service
    participant PDP as Policy decision
    participant PEP as Protected resource service
    participant AUD as Audit / Alerting
    U->>IAM: Request break-glass, incident ID, action, scope
    IAM->>IAM: Strong authentication + eligibility + duration
    IAM->>AUD: Immediate alert + request record
    IAM-->>U: Scoped temporary grant
    U->>PEP: Authorized action with verified identity
    PEP->>PDP: Check grant, tenant/resource and time window
    PDP-->>PEP: ALLOW / DENY
    PEP->>AUD: Decision and action outcome
    IAM->>AUD: Expiry/revoke + after-action review
```

When audit or policy services suffer an outage, rely on a **pre-approved emergency design** and explicit failure-mode assumptions. Never switch to global fail-open merely because a monitoring component stops responding.

## 10. Auditing, alerting, and access reviews for exceptions

To prove an exception never turns into a "hidden privilege," link these events:

| Event | Required contents |
| --- | --- |
| `exception.requested` | Requester, subject, action/resource/tenant, reason, time window, request version |
| `exception.reviewed` | Reviewer, role, risk tier, comments, evaluated version |
| `exception.approved/rejected` | Approver, approval scope, outcome, duration |
| `exception.activated` | Grant ID, source request/version, policy version, commit timestamp |
| `authorization.decision` | Actor/effective subject, action, resource reference, tenant, ALLOW/DENY, source exception |
| `exception.revoked/expired` | Who revoked or expiry reason, revision, effective timestamp |
| `exception.closed` | Post-use review, evidence, residual risk, certifier |

### Example audit event

```json
{
  "event_type": "authorization.decision",
  "request_id": "req-890",
  "actor": {"kind": "user", "id": "usr-minh"},
  "effective_subject": {"kind": "user", "id": "usr-minh"},
  "action": "invoice:read",
  "resource": {"type": "invoice", "requested_id": "INV-B42"},
  "tenant_id": "tenant-b",
  "decision": "ALLOW",
  "reason_code": "SCOPED_EXCEPTION_GRANTED",
  "exception_id": "EXC-1042",
  "grant_id": "GR-1042",
  "policy_version": "authz-v12",
  "enforcement_point": "invoice-service"
}
```

Audit may mark an action executed only when the service has corresponding evidence; an `ALLOW` decision alone does not guarantee read/write completion. Record separate outcomes for actions or business events as needed.

Never log raw tokens, cookies, passwords, invoice contents, or unnecessary sensitive details. Events carrying exception IDs and resource references belong in an access-controlled audit store with proper retention and tamper protection.

### Recommended alerts

- One user repeatedly requesting exceptions for the same tenant or data category.
- Out-of-scope approval or reviewer matching requester when prohibited.
- High-privilege exception with excessive TTL, missing owner, or missing ticket.
- Grant used post-expiry/revocation or on out-of-scope resources/actions.
- Consecutive DENY requests using the same exception ID.
- Break-glass used outside an emergency scenario or lacking post-use review.
- `APPROVED` record mismatching the activated grant's version.
- Services continuing to use stale cached `ALLOW`s after exception revocation.

Metrics should focus on **scope, risk tier, grant age, and revocation time**, not merely exception counts. One exception exporting all customer data may carry far more risk than dozens of single-metadata read exceptions.

## 11. Negative authorization tests for exception approval

Seed a fixture with Minh in Support, Lan in tenant A, invoice `INV-B42` in tenant B, out-of-scope invoice `INV-B43`, a tenant A invoice, distinct requester and reviewer identities, a controllable clock, and grants approved through a trusted source.

| Case | Scenario | Result to prove |
| --- | --- | --- |
| N1 | Request in `SUBMITTED` state | Cannot exercise exception permission |
| N2 | Request `APPROVED` without an `ACTIVE` grant | Cannot exercise permission; do not confuse approval with grant |
| N3 | Minh reads `INV-B42` with active in-window grant | ALLOW **only** approved fields |
| N4 | Lan uses Minh's exception ID | DENY; grant binds to exact subject and issuer |
| N5 | Minh reads `INV-B43` | DENY; out-of-scope ID even in same tenant B |
| N6 | Minh uses tenant B grant in tenant A | DENY; exceptions never cross tenants |
| N7 | Minh uses `invoice:read` grant for `invoice:export` | DENY; different action |
| N8 | Minh uses grant on `restricted` non-waivable invoice | DENY despite approval |
| N9 | Timestamp before `starts_at` | DENY; permission not yet active |
| N10 | Exact timestamp `expires_at` | DENY; does not wait for cleanup cron |
| N11 | Grant `REVOKED`, token still valid | DENY past revocation effectiveness; no stale cached ALLOW |
| N12 | Minh's session no longer valid | Blocked at authentication; exception does not revive session |
| N13 | Grant requires step-up, not yet completed | DENY, no link or data returned |
| N14 | Requester sends `approved=true` in body | Not treated as approval |
| N15 | Requester calls approve API themselves | DENY; no self-approval |
| N16 | Tenant A approver tries approving tenant B request | DENY; lacks approval scope |
| N17 | Reviewer approves old version after scope changed | DENY activation; must approve new revision |
| N18 | Only one approver when policy requires two | Does not become `ACTIVE` |
| N19 | Two concurrent activation requests | At most one valid/idempotent grant, consistent audit |
| N20 | Grant/PDP/approval store unverifiable | Fail closed; no side effects |
| N21 | Export worker runs post-expiry | Does not export data beyond policy-defined timepoint |
| N22 | Exception allows metadata only, API returns bank account | Test **FAILS**, catching field-level leak |
| N23 | Role removed while exception still exists | Check hard constraints and membership conditions per policy; never default ALLOW |
| N24 | Security reviewer revokes grant while user is reading | No usage past committed time/semantics |
| N25 | Break-glass missing incident ID/eligibility | DENY or non-activation, with audit/alert |

**Positive controls** must exist for negative tests to be meaningful: Minh with an exact in-window grant reads `INV-B42` successfully, and a normally authorized user reads valid resources without an exception. If every endpoint returns 503, naive "not 200" negative tests give false passes.

### Integration test example (TypeScript pseudocode)

```typescript
describe("exception approval boundaries", () => {
  let fx: ExceptionFixtures;

  beforeEach(async () => {
    fx = await seedIsolatedExceptionsAndTenants();
  });
  afterEach(async () => fx.cleanup());

  it("prevents requester from self-approving", async () => {
    const before = await fx.adminDb.getException("EXC-1042");
    const res = await fx.asUser("minh")
      .post("/exceptions/EXC-1042/approve")
      .send({ decision: "approve" });

    expect(res.status).toBe(403);
    expect(await fx.adminDb.getException("EXC-1042"))
      .toEqual(before);
    expect(await fx.adminDb.activeGrants("EXC-1042"))
      .toHaveLength(0);
  });

  it("does not apply read permission to another resource", async () => {
    await fx.approveAndActivate({
      exceptionId: "EXC-1042",
      subject: "minh",
      tenant: "B",
      invoiceId: "INV-B42",
      action: "invoice:read",
      expiryMinutes: 30
    });

    const allowed = await fx.asUser("minh")
      .get("/tenants/B/invoices/INV-B42");
    const denied = await fx.asUser("minh")
      .get("/tenants/B/invoices/INV-B43");

    expect(allowed.status).toBe(200);
    expect(allowed.body).not.toHaveProperty("bank_account");
    expect(await fx.adminDb.invoiceExists("B", "INV-B43")).toBe(true);
    expect(denied.status).toBe(404); // Concealment contract.
    expect(denied.body).not.toHaveProperty("total_amount");
  });

  it("denies upon expiry even before cleanup runs", async () => {
    await fx.activateValidException("EXC-1042");
    await fx.clock.advanceToExceptionExpiry("EXC-1042");

    const res = await fx.asUser("minh")
      .get("/tenants/B/invoices/INV-B42");

    expect(res.status).toBe(404);
    expect(await fx.adminDb.grantStillStored("EXC-1042"))
      .toBe(true); // DB cleanup is not a security precondition.
  });
});
```

Helpers `seedIsolatedExceptionsAndTenants`, `approveAndActivate`, and `clock` are **hypothetical test harnesses**. In production, `403/404` statuses must obey contracts, fixtures must exist, approvals must come from trusted sources, and tests must verify **no grant issued, no DB mutation, no export created, no job enqueued** after DENY.

### Concurrency tests

- Concurrent **approve** and **edit scope**: approval must match the final approved request version.
- Concurrent **activate** twice: must not create two grants or two misleading "activated" audits.
- Concurrent **revoke** and **read/update/export**: apply check/commit-time policy properly; create no unauthorized side effects.
- Delayed **invalidation event**: measure stale windows, verify revocation SLA, and enforce fail-closed on sensitive actions.
- Failed **audit/outbox**: never report grant committed if transaction rolled back; enforce durability for mandatory events.

## 12. Pre-approval exception review checklist

1. Is the exception **truly necessary**, or is there a lower-privilege option?
2. Are waivable conditions separated from **non-waivable hard constraints**?
3. Are subject, issuer, action, resource ID, tenant, environment, and field scope exact?
4. Are **incident/ticket, justification, and owner** backed by reviewable evidence?
5. Is the TTL/time window as short as possible and self-expiring in the PDP?
6. Do reviewers hold matching scope and **independence** per SoD/risk tier?
7. Does approval bind to the exact **request revision**, invalidated if scope changes?
8. Are step-up/dual control, masking, logging, and compensating controls present where needed?
9. Does activation enforce transactions, audit/outbox, revisions, and idempotency?
10. Does the PEP evaluate the exception **on every relevant access**, never trusting client-sent exception IDs?
11. Are role/tenant memberships, owner/ACLs, classifications, and delegations checked from trusted data?
12. Are early revocation, emergency stop, invalidation, and stale-ALLOW SLAs in place?
13. Do jobs, exports, file downloads, search, WebSockets, and internal APIs enforce the same scope?
14. Are there positive ALLOW controls, out-of-scope/expired DENYs, and post-DENY side-effect checks?
15. Who performs **post-use review** and addresses recurring exceptions / privilege creep?

## 13. Applied exercise

A SaaS system has tenants A and B. Support engineer Minh needs to read tenant B's invoice `INV-B42` for ticket `INC-104`. Standard policy permits only tenant B employees to read B's data. Tenant B's owner agrees to assist while prohibiting exposure of bank account numbers. The security reviewer requires a 30-minute limit, step-up auth, and auditing. `Report Worker` is permitted to call `Invoice Service` on behalf of users but does not inherently hold Minh's permissions.

Design the solution:

1. Write the **exception request** record with complete subject, action, tenant, resource ID, field mask, incident, requester, approvers, and UTC time window.
2. Identify **hard constraints** (authentication, valid tenant delegation, classification, audit) vs. waivable conditions.
3. Design an **approval matrix** covering tenant B owner, security reviewer, activator, and revoker; explain why Minh cannot self-approve.
4. Draw the state machine from `SUBMITTED` to `ACTIVE`, `EXPIRED`/`REVOKED`, and `CLOSED`; note when the client actually holds permission.
5. Write policy pseudocode checking `invoice:read` only for `INV-B42` and the approved field list; explain handling if Minh changes the URL to `INV-B43`.
6. Describe handling if Minh's role is removed, session is revoked, invoice classification changes, or tenant B revokes approval.
7. Design at least **ten negative authorization tests** covering scope, SoD, expiration, request revision, stale cache, cross-tenant, and `Report Worker`.
8. Design audit events, alerts, and post-use review to prove permissions ended with no residual access paths.

**Self-assessment criteria:** the reader can prove **who approved which exception, for whom, on which object, for which timeframe**, which policies remained mandatory, how the PEP enforced them, and evidence that permissions were revoked on schedule.

## Remember

**Exception approval** is not an "authorization bypass button" but a **governed permission-change workflow with narrow scope, time limits, accountability, and evidence**. Separate request–approve–activate–enforce–revoke; protect with **SoD, risk review, least privilege, hard constraints, subject–action–resource–context, RBAC/ABAC, tenant/object-level authorization, auditing, and negative tests**. A valid exception permits only what was explicitly approved and never turns into indefinite permissions or blanket policy overrides.
