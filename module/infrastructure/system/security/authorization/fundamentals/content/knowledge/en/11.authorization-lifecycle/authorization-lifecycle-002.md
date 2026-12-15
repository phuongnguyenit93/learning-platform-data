# Defining Policy — Designing Authorization Rules in the Authorization Lifecycle

## Learning Objectives

After this lesson, learners can:

1. Explain what an **authorization policy** is and how it differs from a role, permission, grant record, and ad-hoc authorization check code.
2. Translate business requirements into policies scoped by **subject – action – resource – context**, combining RBAC, ABAC, ownership, and tenant isolation.
3. Define **Permit** conditions, mandatory **Deny** cases, policy combining rules, and handling of missing data or evaluation errors.
4. Write policy specifications that can be read, reviewed, versioned, tested, and enforced server-side through PEP/PDP.
5. Understand the place of policy definition across the entire lifecycle: design → approval → deployment → testing → monitoring → change/revocation.

## 1. What Is a Policy and Where Does It Fit in the Lifecycle?

An **authorization policy** is a set of rules determining **which subject may perform which action on which resource, under what conditions**. A policy is a way to express authorization decisions so they can be verified and enforced consistently, instead of scattering arbitrary conditional statements across multiple screens or APIs.

Example business requirement:

> An employee with the editor role may edit documents they own, belonging to the organization they are currently a member of, while the document is still in draft state.

From this requirement, the system can define a policy:

~~~text
PERMIT document.update
  WHEN authenticated(subject)
   AND activeMembership(subject, resource.tenantId)
   AND role(subject, resource.tenantId) == editor
   AND resource.ownerId == subject.id
   AND resource.status == draft

OTHERWISE: DENY
~~~

This is an **authorization rule**, not proof that the caller actually is an editor or owner. Identity, membership, owner, and state must be fetched from **trusted sources** when evaluating a request.

### Distinguishing Related Concepts

| Concept | Question It Answers | Example |
| --- | --- | --- |
| **Authentication** | Who is connecting? | Caller is authenticated as Minh |
| **Role assignment** | What role is assigned to the person, and in what scope? | Minh is an `editor` of tenant `T-A` |
| **Permission/action** | Which operations does the system distinguish? | `document.read`, `document.update` |
| **Ownership/relationship** | What relationship does the person have with a specific object? | Minh is the owner of `D-101` |
| **Policy definition** | What conditions must hold for an action to be allowed? | An active editor may only edit draft documents they own |
| **Policy evaluation** | Given current data, what result does the policy produce? | `Permit` or `Deny` |
| **Policy enforcement** | Are unauthorized requests blocked right at the enforcement point? | Server does not run the SQL update without a Permit |

The `editor` role by itself does not define sufficient permissions across all documents. Similarly, adding a membership record for Minh is **granting an attribute/entitlement to a subject**, not changing the policy applied to all editors.

### The Lifecycle Seen Through Policy

~~~mermaid
flowchart TD
    A["Gather requirements and resources to protect"] --> B["Define policy and security invariants"]
    B --> C["Review and approve"]
    C --> D["Version and test"]
    D --> E["Deploy policy to PDP/PEP"]
    E --> F["Evaluate permissions on real requests"]
    F --> G["Audit, metrics, anomaly detection"]
    G --> H["Modify, revoke, or retire policy"]
    H --> B
~~~

**Policy definition** is the step that turns business intent into evaluable technical conditions. It must happen before or alongside API construction; waiting until endpoints are finished to "add an if-check for role" commonly misses ownership, tenant, state, and side-effect cases.

## 2. Start from Business Requirements, Not Role Names

Suppose a multi-tenant SaaS document management application serves multiple organizations (*tenants*):

- `T-A` and `T-B` store documents separately.
- Minh is an active `editor` in `T-A`.
- Lan is an active `viewer` in `T-A`.
- Hoa is an active `editor` in `T-B`.
- Documents have an owner, states `draft/approved/archived`, and classification levels `normal/restricted`.

Business requirements can be written as:

1. Active members of a tenant may **read** `normal` documents in that tenant.
2. `restricted` documents may only be read by an active owner in the correct tenant, unless a separate sharing policy exists.
3. Only an active `editor` who is the owner may **edit** a `draft` document; editing `restricted` documents requires additional authentication.
4. Documents that are `approved` or `archived` must not be edited via `document.update`.
5. Having edit permission must not allow transferring ownership or sharing; those actions require separate policies.
6. If authorization evidence is missing or evaluation fails, do not execute the action.

This is the foundation for policies. Writing only "editors can manage documents" makes **manage** too broad to test: does it include deleting, sharing outside the tenant, transferring ownership, or approving?

### Clarifying the Action Catalog

| Business Action | Target | Typical Conditions |
| --- | --- | --- |
| `document.read` | Specific document | Active membership, same tenant, meets classification/owner rules |
| `document.update` | Document contents | Editor, owner, draft, step-up if restricted |
| `document.create` | Target tenant/project | Create permission on parent resource and verified tenant |
| `document.delete` | Specific document | Dedicated deletion rules, considering retention/legal hold if any |
| `document.share` | Document and recipient | Sharing permission and granted permission scope |
| `document.transferOwnership` | Document and new owner | Transfer permission, valid recipient, approval workflow |
| `attachment.download` | Attachment file | File download permission, relationship to parent document |
| `report.export` | Resource set | Data scope, export permission, and job execution conditions |

An HTTP method name is not an action name. Two `POST` endpoints could respectively be `document.share` and `document.transferOwnership`, with different consequences and policies.

**Core lesson:** define policies by the **business semantics of the action**, not mechanically by UI buttons or generic CRUD operations.

## 3. What Must a Complete Policy Answer?

A practical specification template should include these fields:

| Spec Field | Content to Define |
| --- | --- |
| **Policy ID** | Stable name, e.g., `document.update-owned-draft` |
| **Version** | Active rule revision, e.g., `v1` |
| **Purpose** | Protect documents from unauthorized or invalid-state modification |
| **Applies to** | Resource types and action set controlled by the policy |
| **Subject requirements** | Authentication, role, membership, or valid delegation |
| **Resource relationships** | Owner, tenant, parent project, sharing relationships |
| **Context requirements** | State, classification, expiration, step-up, limits |
| **Permit condition** | Expression that is **necessary and sufficient per policy** to allow |
| **Deny/default** | No explicit Permit → do not execute |
| **Combining/priority** | Rules for combining with other policies, especially mandatory Denies |
| **Obligations/advice** | Mandatory actions when permitting, e.g., data masking or audit |
| **Attribute sources** | Which systems provide role, owner, tenant, and state |
| **Policy owner** | Business/engineering team responsible for approving changes |
| **Tests** | Permit, Deny, cross-tenant, missing attributes, and PDP/PIP failure cases |

Self-contained specification example, **not the syntax of any specific policy engine**:

~~~yaml
policyId: document.update-owned-draft
version: 1
appliesTo:
  actions: [document.update]
  resourceTypes: [document]
effect: Permit
when:
  all:
    - subject.authenticated == true
    - membership.tenantId == resource.tenantId
    - membership.status == active
    - membership.role == editor
    - resource.ownerId == subject.id
    - resource.status == draft
    - resource.classification != restricted OR context.stepUpSatisfied == true
defaultEffect: Deny
attributeSources:
  subject: verified_authentication
  membership: trusted_membership_store
  resource: trusted_document_repository
  context: server_verified_request_context
~~~

The YAML snippet illustrates **specification content**, and cannot simply be copied into any PDP and expected to run. When translating to Rego, Cedar, another policy language, or TypeScript code, expression semantics must be preserved and tested against a standard test dataset.

### A Policy Is a "Contract" Between Business and Engineering

Syntactic correctness alone is not enough. A rule must answer:

- "Can a suspended owner still edit their document?" → No, because membership must be active.
- "Can an editor from another tenant who knows a document ID edit it?" → No, because membership must match the resource's tenant.
- "After transferring ownership, does the original creator still have edit rights?" → No if the policy checks current owner rather than `createdBy`.
- "Do admins automatically bypass role/owner checks?" → No, unless the specification includes a controlled **dedicated admin rule**.
- "What if the document status is missing?" → Do not guess `draft`; missing required data must block or report an evaluation error.

These questions should surface during policy review **before implementation**.

## 4. Defining Attributes and Trust Boundaries

A policy is only accurate if its input attributes reflect data verified by an authoritative system.

| Attribute | Appropriate Source | Must Not Trust |
| --- | --- | --- |
| `subject.id` | Session/token with verified signature, audience, expiration, or equivalent | Self-reported `userId` in request body |
| `membership.role` | Membership/role store for the corresponding tenant | `role=admin` sent from the browser |
| `membership.status` | Authoritative membership management source | Cache without revocation rules |
| `resource.ownerId` | Resource loaded from database | Client-supplied `ownerId` |
| `resource.tenantId` | Server-verified resource record/parent relationship | Arbitrary tenant in URL |
| `resource.status` | True business state | `status=draft` assumed from UI |
| `context.stepUpSatisfied` | Server-verified additional authentication proof | Client-sent "verified" checkbox |
| `context.now` | Server-accepted clock and context | Browser timestamp used to extend access |

In particular, **tenant** is a security boundary, not just a UI filter. If Minh is granted a role in `T-A`, it must not apply to documents in `T-B` merely because Minh holds a role with the same name elsewhere or because the client modifies `tenantId` in the request.

### Object-Level Permissions and Parent–Child Relationships

A document may belong to a project, a project to a workspace, and a workspace to a tenant. The policy must define whether permissions stem from **document owner**, **project member**, or **shared recipient**. Permissions on a project do not automatically extend to restricted attachments without an explicit inheritance rule.

When using ReBAC or `owner/editor/viewer` relationships, also define the source of truth and permission to **write relationships**; if clients can arbitrarily add an `owner` relationship, even the best policy cannot save the system.

### Creating New Resources Is a Different Case

For `document.create`, the new object does not yet have an `ownerId`, so a condition like "user is owner of the non-existent document" cannot be applied directly. A creation policy must inspect the **target tenant/project** and creation permission on the parent resource; after Permit, the server sets initial owner and tenant per business rules.

For `document.transferOwnership`, changing `ownerId` alters the basis of future authorization; it requires a dedicated action, valid recipient membership, state constraints, and auditing.

## 5. Clearly Defining Outcomes and Default Conditions

Some policy engines support:

| Effect | Meaning | PEP Must Handle |
| --- | --- | --- |
| **Permit** | Final rule/policy confirms request is allowed | Proceed only if decision is trustworthy and mandatory obligations are satisfied |
| **Deny** | Policy actively denies | Do not execute |
| **NotApplicable** | No matching policy within evaluation scope | Do not execute without a final Permit |
| **Indeterminate** | Unable to evaluate due to error, missing attribute, or unavailable dependency | Fail closed; log incident instead of granting access |

If a system only returns `Allow/Deny`, explicitly define that **Allow occurs only when explicit justification is satisfied**. Never write:

~~~ts
// Unsafe: allowing by default when no deny rule matches.
return !matchedDenyRule;
~~~

Instead:

~~~text
Final Permit = an applicable allow rule exists
               AND all required conditions are true
               AND combining rules do not block
               AND result remains valid for the current request

All other cases: DO NOT execute.
~~~

### Combining: Multiple Applicable Policies

For example:

- RBAC rule: editors may request to edit documents → Permit at the role layer.
- Isolation rule: document belongs to another tenant → Deny.
- State rule: document is already approved → Deny.

If the policy engine uses **deny-overrides**, an applicable Deny can take precedence over a Permit per the engine's exact semantics. With **permit-overrides**, an applicable Permit can shadow a Deny — dangerous if tenant and ownership prohibitions are separate policies combined incorrectly. With **first-applicable**, policy ordering becomes part of security.

Therefore, the policy definition document must state the **exact combining algorithm**, ordering or precedence, and how `Indeterminate` is handled per the chosen engine. For small rule sets, it is easier to verify when writing **a single Permit condition as the intersection of all mandatory constraints**, rather than taking a union of role, owner, and tenant permissions.

### Obligations and Advice

A Permit may come with mandatory obligations such as `mask_sensitive_fields`, `require_fresh_step_up`, or `audit_access`. You must define **which PEP enforces them**, what happens on failure, and whether the action may run before the obligation completes.

*Advice* is optional guidance per the corresponding contract; never swap mandatory obligations for advice to skip controls. A reason code explaining Permit/Deny also **does not replace an obligation**.

## 6. TypeScript Example: Implementing a Clear Policy

The example below supports two actions: `document.read` and `document.update`. Conditions:

1. Caller must be authenticated and have an active membership in the resource's tenant.
2. For `document.read`, `normal` documents can be read by active members; `restricted` documents can only be read by the owner.
3. For `document.update`, requires `editor` role, ownership, `draft` status; if `restricted`, valid step-up is required.
4. All other actions have **no explicit allow**.

~~~ts
type Subject = { id: string; authenticated: boolean };

type Membership = {
  userId: string;
  tenantId: string;
  role: "viewer" | "editor" | "admin";
  status: "active" | "suspended";
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  classification: "normal" | "restricted";
  status: "draft" | "approved" | "archived";
  version: number;
};

type Context = { stepUpSatisfied: boolean };

type Decision =
  | { effect: "Permit"; policyId: string; ruleId: string }
  | { effect: "Deny"; policyId: string; reason: string };

type EvaluationInput = {
  subject: Subject;
  action: string;
  document: Document;
  membership: Membership | null;
  context: Context;
};

function evaluateDocumentPolicy(input: EvaluationInput): Decision {
  const { subject, action, document, membership, context } = input;
  const policyId = "document.access.v1";
  const deny = (reason: string): Decision => ({
    effect: "Deny", policyId, reason
  });

  if (!subject.authenticated) return deny("UNAUTHENTICATED");
  if (!membership ||
      membership.userId !== subject.id ||
      membership.tenantId !== document.tenantId ||
      membership.status !== "active") {
    return deny("INVALID_TENANT_MEMBERSHIP");
  }

  if (action === "document.read") {
    if (document.classification === "normal" ||
        document.ownerId === subject.id) {
      return {
        effect: "Permit",
        policyId,
        ruleId: "read-normal-or-owned-restricted"
      };
    }
    return deny("READ_NOT_ALLOWED");
  }

  if (action === "document.update") {
    if (membership.role !== "editor") {
      return deny("EDITOR_ROLE_REQUIRED");
    }
    if (document.ownerId !== subject.id) {
      return deny("NOT_RESOURCE_OWNER");
    }
    if (document.status !== "draft") {
      return deny("NOT_EDITABLE_STATUS");
    }
    if (document.classification === "restricted" &&
        !context.stepUpSatisfied) {
      return deny("STEP_UP_REQUIRED");
    }
    return {
      effect: "Permit",
      policyId,
      ruleId: "update-owned-draft"
    };
  }

  // New actions can be added after defining, reviewing, and testing rules.
  return deny("NO_EXPLICIT_ALLOW_FOR_ACTION");
}
~~~

**This is an illustrative policy, not a complete permission framework.** The `admin` role does not automatically bypass ownership without a dedicated admin rule. `context.stepUpSatisfied` must be verified by the server, not read from a client-supplied flag. TypeScript types do not validate runtime data; the data-loading layer and adapters must validate schemas.

A pure function makes review and unit testing easy, but **does not block APIs by itself** if endpoints ignore the result or call repositories directly.

### Where Is a Policy Called From?

In authorization architecture:

- **PAP:** where policies are authored, approved, versioned, and published.
- **PIP:** where trusted attributes about subject, resource, and context are provided.
- **PDP:** where rules are evaluated (in this example, `evaluateDocumentPolicy`).
- **PEP:** where decisions are enforced at the API/service before data is read or modified.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant E as Server API / PEP
    participant I as PIP / Database
    participant D as PDP
    C->>E: PATCH /documents/D-101
    E->>E: Authenticate subject + determine action
    E->>I: Load document and membership for real tenant
    I-->>E: Owner, tenant, role, status
    E->>D: evaluate(subject, action, document, context)
    D-->>E: Permit or Deny, policyId, reason
    alt Permit and write conditions still hold
        E->>I: Conditional UPDATE and transaction
        I-->>E: New changes/version
        E-->>C: Success result
    else Conditions not met
        E-->>C: Appropriate 403/404/409/503
    end
~~~

## 7. Bringing Policies to the Server: Never Trust Client Data

Below is a simplified TypeScript handler illustrating how a PEP **resolves the resource**, loads membership for the real tenant, calls the policy, and enforces the result. The repository, audit, and response functions are illustrative interfaces:

~~~ts
async function patchDocument(request: Request, documentId: string) {
  const actor = await requireAuthenticatedSubject(request);

  let document: Document | null;
  let membership: Membership | null;
  try {
    document = await repository.findDocumentById(documentId);
    if (!document) return notFound();
    membership = await repository.findMembership(
      actor.id,
      document.tenantId // Tenant taken from real resource, not from body.
    );
  } catch {
    // Missing required data due to PIP/DB error => no Permit.
    return serviceUnavailable();
  }

  const context: Context = await verifiedStepUpContext(request, actor);
  const decision = evaluateDocumentPolicy({
    subject: { id: actor.id, authenticated: true },
    action: "document.update",
    document,
    membership,
    context
  });

  await recordAuthorizationAudit({
    actorId: actor.id,
    action: "document.update",
    resourceId: document.id,
    tenantId: document.tenantId,
    effect: decision.effect,
    policyId: decision.policyId
  });

  if (decision.effect !== "Permit") {
    // May use 404 to avoid leaking document existence.
    return forbidden();
  }

  // Only valid content fields; do not modify owner/tenant/status.
  const changes = validateEditableDocumentFields(request);

  const updated = await repository.updateAuthorizedDraft({
    id: document.id,
    verifiedTenantId: document.tenantId,
    expectedOwnerId: actor.id,
    expectedVersion: document.version,
    changes
  });
  if (!updated) return conflictOrNotFound();
  return ok(toAuthorizedDocumentView(updated));
}
~~~

`verifiedStepUpContext` can also fail; production handlers must handle it **fail closed**, never setting `stepUpSatisfied=true` on exception. If audit logging is a mandatory policy obligation, the system must ensure it is recorded before sensitive actions proceed, or use an appropriate transaction/outbox mechanism.

### Re-Constraining at Write Time to Prevent TOCTOU

A Permit decision can become invalid if owner, membership, or status changes before the SQL statement runs. For example:

~~~sql
UPDATE documents AS d
SET title = :validated_title,
    version = version + 1
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.owner_id = :authenticated_subject_id
  AND d.status = 'draft'
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.user_id = :authenticated_subject_id
      AND m.tenant_id = d.tenant_id
      AND m.role = 'editor'
      AND m.status = 'active'
  )
RETURNING d.id, d.version;
~~~

This query enforces invariant constraints; step-up and classification conditions remain evaluated in the policy/handler and must preserve validity until write time. If membership can be revoked concurrently in another transaction, appropriate isolation levels/locks or synchronization mechanisms must be specified. **A single SQL statement does not solve all distributed consistency issues.**

If the update returns 0 rows, the action is not confirmed as successful. **Permit + Conflict** is different from **Deny**; do not falsely audit "authorized and executed successfully".

### Preventing Mass Assignment

A policy may only allow `document.update` to edit content, while the request body contains:

~~~json
{
  "title": "New Plan",
  "ownerId": "other-user",
  "tenantId": "T-B",
  "status": "approved"
}
~~~

If the handler uses the entire body for `UPDATE`, a user can abuse content edit access to transfer ownership, switch tenants, or approve documents. **Policies must bind to the scope of modifiable fields**, and APIs must use an allowlist such as `title`/`body`; changing ownership or approval state must go through dedicated actions.

## 8. Testing Policies Right When Defining Them

Do not wait until production to discover that a policy behaves differently from expectations. Every policy needs an **expected-outcome example set**, covering Permit, Deny, and error cases.

### Sample Dataset

- Minh: active editor of `T-A`; step-up satisfied.
- Lan: active viewer of `T-A`.
- Hoa: active editor of `T-B`.
- `D-1`: tenant `T-A`, owner Minh, normal, draft.
- `D-2`: tenant `T-A`, owner Lan, restricted, draft.
- `D-3`: tenant `T-A`, owner Minh, normal, approved.
- `D-4`: tenant `T-B`, owner Hoa, normal, draft.
- `D-5`: tenant `T-A`, owner Minh, restricted, draft.

| Subject + Action + Resource/Context | Expectation | Condition Proven |
| --- | --- | --- |
| Minh reads `D-1` | **Permit** | Active membership, normal in same tenant |
| Lan reads `D-1` | **Permit** | Active viewer may read normal |
| Minh reads `D-2` | **Deny** | Restricted, Minh is not owner |
| Lan reads `D-2` | **Permit** | Active owner may read restricted |
| Minh edits `D-1` | **Permit** | Editor, owner, draft |
| Lan edits `D-2` | **Deny** | Lacks editor role |
| Minh edits `D-2` | **Deny** | Not owner |
| Minh edits `D-3` | **Deny** | Approved is no longer editable |
| Hoa reads `D-1` | **Deny** | No membership in tenant `T-A` |
| Minh edits `D-5`, valid step-up | **Permit** | Restricted and additional auth satisfied |
| Minh edits `D-5`, no step-up | **Deny** | Missing required context |
| Minh calls `document.transferOwnership` on `D-1` | **Deny** | Action has no allowing policy |
| Minh's membership is suspended | **Deny** | Invalid membership status |
| PIP timeout loading membership | **Do not execute** | No trustworthy decision |

### Unit Tests for Policy Function

A few test cases using `node:test` (placed alongside valid TypeScript function definitions/imports):

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

const minh = { id: "minh", authenticated: true };
const editor: Membership = {
  userId: "minh", tenantId: "T-A",
  role: "editor", status: "active"
};
const draft: Document = {
  id: "D-1", tenantId: "T-A", ownerId: "minh",
  classification: "normal", status: "draft", version: 1
};

const decisionFor = (input: Partial<EvaluationInput> = {}) =>
  evaluateDocumentPolicy({
    subject: minh,
    membership: editor,
    action: "document.update",
    document: draft,
    context: { stepUpSatisfied: false },
    ...input
  });

test("active editor edits owned draft document: Permit", () => {
  assert.equal(decisionFor().effect, "Permit");
});

test("different owner or tenant: Deny", () => {
  assert.equal(
    decisionFor({ document: { ...draft, ownerId: "lan" } }).effect,
    "Deny"
  );
  assert.equal(
    decisionFor({ document: { ...draft, tenantId: "T-B" } }).effect,
    "Deny"
  );
});

test("approved document or suspended membership: Deny", () => {
  assert.equal(
    decisionFor({ document: { ...draft, status: "approved" } }).effect,
    "Deny"
  );
  assert.equal(
    decisionFor({ membership: { ...editor, status: "suspended" } }).effect,
    "Deny"
  );
});

test("restricted only updates with valid step-up", () => {
  const restricted = {
    ...draft, classification: "restricted" as const
  };
  assert.equal(
    decisionFor({ document: restricted }).effect, "Deny"
  );
  assert.equal(
    decisionFor({
      document: restricted,
      context: { stepUpSatisfied: true }
    }).effect,
    "Permit"
  );
});

test("new undefined action: Deny", () => {
  assert.equal(
    decisionFor({ action: "document.transferOwnership" }).effect,
    "Deny"
  );
});
~~~

Unit tests verify **policy semantics**, but do not prove that the real API does not bypass the PEP, does not leak list data, or that repositories use safe transactions. Integration tests are needed for enforcement flows and consistency of attributes used in policies.

## 9. Reviewing Before Policy Release

### Who Needs to Participate?

Policy review should include people who understand:

- **Business:** which actions are truly allowed and who is accountable for approving exceptions.
- **Engineering:** enforcement points, attribute data, protocols, transactions, and API/job paths.
- **Security:** least privilege, tenant boundaries, privilege escalation risks, fail-closed design.
- **Operations/Audit:** auditing, monitoring, incident response, and rollback procedures.

A readable, testable policy should include `policyId`, version, a changelog explaining reasons, and approvers. Do not give production policy edit permissions to every developer or service account merely because they have write access to the application repository.

### Attack-Scenario Review

| Review Question | Vulnerability Prevented |
| --- | --- |
| What if an editor swaps the document ID to another user's document? | **BOLA/IDOR**, missing ownership check |
| What if a user has the same role in a different tenant? | Cross-tenant access |
| What if the client sends fake `ownerId`/`role`? | Trusting non-authoritative data |
| What if a new action is added without declaring a rule? | Default allow |
| Does admin implicitly bypass all rules? | Privilege escalation, scope bypass |
| What if PIP/PDP times out or policy errors? | Fail-open on failure |
| Do list/search/export apply the same policy as detail reads? | Data leakage via side channels |
| What if owner or status changes between check and write? | TOCTOU |
| What if a bulk request includes one out-of-scope resource? | Execution over out-of-scope set |
| Does a job running under a service account drop user permissions? | Confused deputy |

### Policy Document Lifecycle States

You can manage a workflow `Draft → In review → Approved → Published → Deprecated`. This is the governance state of the **policy definition**, not the Permit/Deny effect of an individual request.

Never edit production policies directly without review or via an unversioned configuration UI. If **break-glass** or temporary customer support access exists, define a dedicated policy scoped by time/tenant/action and audit the real human actor; do not arbitrarily broaden a default `admin` rule.

## 10. Deploying, Monitoring, and Changing Policies

A policy defined accurately on paper can still cause incidents if the PAP distributes the wrong version or PEPs fail to enforce checks at all entry points.

### Controlled Release

1. **Version** policy sources and permission-affecting changes.
2. **Automate testing** with Permit/Deny matrices, tenant boundaries, and fault injection.
3. **Check compatibility** with PIP data: which fields are required, which may be missing, and how missing data is handled.
4. **Phased deployment** or simulated evaluation (*shadow evaluation*) where appropriate.
5. **Observe** Permit/Deny/Indeterminate rates, PDP latency, dependency errors, and cross-version discrepancies.
6. **Have a rollback plan** to an approved policy if rollout fails; rollback must not drop mandatory security constraints.

In shadow evaluation, the new policy only **logs intended decisions** without using its results to allow real actions. Use it to compare against the active policy and catch over-permissive changes before switching to enforcement.

### When Policy Changes, Do Old Permissions Disappear Automatically?

Not necessarily. If the system caches Permit decisions or tokens carry entitlements for long periods, a more restrictive new policy may not take effect immediately. You must define:

- Cache TTL and cache key components (subject/action/resource/tenant/context/policy version).
- Invalidation mechanisms when role, membership, owner, status, or policy changes.
- Minimum allowed policy version for local/sidecar PDPs or replicas.
- Handling of queued-but-unexecuted jobs when permissions are revoked.
- Maximum allowed staleness window for policies; sensitive actions may forbid Permit caching.

**Rollback does not mean "temporarily fail-open".** If no trustworthy policy is available, the PEP must block the action or fall back to a local/offline option proven to meet integrity and freshness requirements.

## 11. Auditing, Reasons, and Explainability

A policy decision should be traceable to the **basis and version** used, with sufficient internal metadata:

~~~json
{
  "event": "authorization.decision",
  "requestId": "req-203",
  "actorId": "user-minh",
  "action": "document.update",
  "resourceType": "document",
  "resourceId": "D-101",
  "tenantId": "T-A",
  "effect": "Permit",
  "policyId": "document.access.v1",
  "matchedRule": "update-owned-draft",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

IDs and timestamps are illustrative. When impersonation/delegation is involved, audits must separately record the **real actor** and the **effective subject**. When denied, internal reasons like `NOT_RESOURCE_OWNER`, `INVALID_TENANT_MEMBERSHIP`, or `STEP_UP_REQUIRED` may be logged.

**Do not expose full internal reasons to unauthorized callers.** For example, replying "You are not the owner of document `D-101` in tenant `T-B`" leaks document existence and ownership. Public responses should typically return `403` or `404` with a request ID, per the API contract.

Audits must distinguish:

- **Authorization effect:** Permit, Deny, or unable to evaluate.
- **Execution outcome:** Succeeded, NotExecuted, Conflict, or Failed.

A valid Permit whose SQL statement affects 0 rows because the document version changed is **Permit + Conflict**, not Deny. If a mandatory audit obligation exists, failure to persist the audit must be handled per policy and must never allow unauthorized side effects.

## 12. Common Mistakes When Defining Policy

| Mistake | Consequence | Better Design |
| --- | --- | --- |
| "Logged-in users are allowed" | Confuses authentication with authorization | Action/resource/context-based policy |
| "Role editor can edit any document" | BOLA and cross-tenant exposure | Add tenant membership and owner checks |
| Allow when no Deny rule matches | New endpoints open permissions by default | Explicit allow + deny by default |
| Reading owner/tenant from body | Attribute spoofing, cross-tenant bypass | Trusted data from server/PIP |
| Merging `read/update/share/delete` into `manage` | Over-privileged access | Separate actions by impact |
| Not defining editable fields | Mass assignment, owner/status tampering | Attribute-level policy and allowlist |
| RBAC Permit overrides tenant Deny | Bypasses organizational boundary | Clear combining rules, test conflicting rules |
| Missing PIP/PDP error definition | Fail-open or inconsistent responses | Indeterminate/fail closed |
| Checking only detail-read API | Leaks via list, export, signed URLs | Authorize every access path |
| No version/rollout management | PDPs running divergent policies | Managed PAP, version pinning, telemetry |
| Checking only before writing | TOCTOU when owner/status/role changes | Conditional write, transaction/isolation |
| Auditing only effective user | Cannot trace actor during impersonation | Log actor + effective subject |

## 13. Practice Exercise: Define a Policy Yourself

Suppose an expense management system has tenant-scoped roles `employee`, `manager`, and `finance_approver`:

- Employees may create expense claims for themselves in projects they belong to.
- Managers may approve `pending` claims of their team **except claims they created themselves**.
- Finance approvers may approve claims in `manager_approved` state within currency limits.
- No role may operate across tenants.
- If an account/membership is suspended or critical data cannot be fetched, there is no Permit.

### Tasks

1. List concrete actions instead of a generic `expense.manage` permission.
2. Define an `expense.managerApprove` policy specifying subject, action, resource, context, and default outcome.
3. Identify trusted sources for `managerId`, `createdBy`, `tenantId`, `status`, and team relationships.
4. Propose at least six tests: same team, different team, self-approval, different tenant, wrong state, and PDP/PIP timeout.
5. Point out what must be protected in the write statement and in the audit log.

### Solution Hints

**The action catalog** can include `expense.create`, `expense.read`, `expense.updateDraft`, `expense.submit`, `expense.managerApprove`, `expense.financeApprove`, `expense.reject`, and `expense.export`.

Illustrative `expense.managerApprove` policy:

~~~text
PERMIT expense.managerApprove
  WHEN authenticated(subject)
   AND activeMembership(subject, expense.tenantId)
   AND role(subject, expense.tenantId) == manager
   AND expense.teamId IN teams managed by subject
   AND expense.createdBy != subject.id
   AND expense.status == pending
   AND expense.tenantId == verifiedTenantForMembership

DEFAULT: DENY
~~~

| Test | Outcome |
| --- | --- |
| Active manager, same tenant, manages team, created by someone else, pending | **Permit** |
| Active manager who does not manage the claim's team | **Deny** |
| Manager attempts to approve their own claim | **Deny** |
| Manager from another tenant | **Deny** |
| Claim already approved/rejected | **Deny** |
| Suspended membership | **Deny** |
| PIP fails to load team relationships | **Do not execute** |
| PDP timeout or no matching policy rule | **Do not execute** |

At enforcement time, the state-transition statement must constrain `tenantId`, `status=pending`, record version, and team relationship under an appropriate consistency mechanism; audit logs capture actor, resource, tenant, policy, and outcome. Granting the `manager` role must not automatically confer `financeApprove` or approval rights in another tenant.

## 14. Checklist for Completing Policy Definition

- [ ] Clearly stated the resources, actions, and real-world effects to protect.
- [ ] Distinguished authentication, assignment/grant, policy definition, and enforcement.
- [ ] Every action has explicit Permit conditions on subject/resource/context.
- [ ] Roles, memberships, owners, and tenants have explicitly documented trusted data sources.
- [ ] Object-level, multi-tenant, and business-state boundaries are covered.
- [ ] No matching rule, PDP/PIP failure, or missing required attribute **never** opens access.
- [ ] Policy combining rules, ordering/precedence, obligations, and valid exceptions are defined.
- [ ] Includes policy ID, version, owner, changelog, and approval workflow.
- [ ] Includes tests for Permit, Deny, NotApplicable/Indeterminate (if engine-supported), cross-tenant, and ownership.
- [ ] Includes tests for create, update, share/transfer, list/export, bulk, and background jobs if used by the application.
- [ ] Includes server-side enforcement points and anti-TOCTOU update conditions.
- [ ] Includes auditing/tracing and plans for rollout, rollback, revocation, and cache invalidation.

## 15. Key Takeaways

**Defining policy is turning business permission requirements into verifiable and enforceable rules.** A good policy explicitly specifies **who** (subject) may do **what** (action), on **which object** (resource), under **what conditions** (context), grounded in RBAC, ABAC, ownership, and tenant data from trusted sources. Only a **valid final Permit** allows the PEP to execute an action; missing rules or evaluation errors must **deny by default / fail closed**. Policies must also be reviewed, versioned, tested, deployed, audited, and adjusted throughout their lifecycle — never just an `if` statement inside a handler.
