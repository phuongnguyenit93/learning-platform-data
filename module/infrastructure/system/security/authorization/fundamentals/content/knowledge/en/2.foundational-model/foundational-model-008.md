# Permit — Allow Decisions in Authorization Models

## Learning Objectives

After this lesson, learners can:

1. Explain what **Permit** means, when an authorization policy can return Permit, and why successful login alone is insufficient to grant access.
2. Identify the four input components of a decision: **subject**, **action**, **resource**, and **context**.
3. Distinguish Permit from Deny, NotApplicable, and Indeterminate; understand why final decisions must still **deny by default**.
4. Illustrate how RBAC, ABAC, object ownership, and tenant scope combine to shape a Permit decision.
5. Implement server-side Permit checks, handle attached obligations, and test both permitted and denied scenarios.

## 1. What Does Permit Mean?

In an **authorization** model, **Permit** means a policy or authorization evaluation engine has determined that a **subject** is allowed to perform an **action** on a **resource** within the current **context**, according to the relevant rules.

For example: Minh, an employee of company A, sends a request to update document `D-17`. The system checks:

| Component | Request Value |
| --- | --- |
| Subject | Minh (`user-12`), authenticated, active member of tenant `T-A` |
| Action | `document.update` |
| Resource | Document `D-17`, owned by Minh, belongs to tenant `T-A` |
| Context | Document is still in `draft` status; session satisfies step-up authentication requirements, if specified by policy |

If the policy explicitly states **active editors may only update their own draft documents within a tenant where they hold membership**, and Minh has the `editor` role, the proper evaluation outcome is **Permit**.

However, **Permit is not “the user is logged in”, “holds a valid role”, or “knows the document URL”**. It is a **decision for one specific request**. The same Minh may receive Permit to read `D-17`, yet receive Deny when deleting it; he may also receive Permit while the document is `draft`, yet no longer be allowed to edit once it transitions to `approved`.

### Authentication vs. Authorization

- **Authentication:** verifies who is sending the request, e.g., validating a session or token.
- **Authorization:** decides whether that subject is permitted to perform **a specific action** on **a specific resource**.

A valid token is an input to authorization, **not an automatic Permit**. This is especially critical in multi-tenant systems, where two users both log in successfully yet must never read each other's data.

## 2. Where Does Permit Fit in the Authorization Decision Model?

A common architecture separates the following responsibilities:

| Component | Responsibility | Example |
| --- | --- | --- |
| **PEP — Policy Enforcement Point** | Blocks or allows execution based on the decision; enforces attached constraints | API handler, resource-aware middleware, service |
| **PDP — Policy Decision Point** | Evaluates policies and returns outcomes | `authorize(...)` function or policy engine |
| **PAP — Policy Administration Point** | Defines, approves, and versions policies | Governed, peer-reviewed policy repository |
| **PIP — Policy Information Point** | Supplies attributes needed for evaluation | Membership, owner, tenant, document status |

The PEP sends `subject + action + resource + context` to the PDP; the PDP evaluates policies and may return **Permit**. The PEP executes the operation only when it receives a **valid final allow outcome** and all attached mandatory requirements are satisfied.

~~~mermaid
flowchart TD
    A["Client sends request"] --> B["Server authenticates subject"]
    B --> C["PEP identifies real action and resource"]
    C --> D["PIP loads owner, tenant, membership, status"]
    D --> E["PDP evaluates policy"]
    E --> F{"Final decision = Permit?"}
    F -->|No| G["PEP denies, records appropriate outcome"]
    F -->|Yes| H{"Mandatory obligations met?"}
    H -->|No| G
    H -->|Yes| I["PEP executes operation within permitted scope"]
    I --> J["Return permitted result and write audit"]
~~~

**Permit is an authorization evaluation outcome; HTTP 200/201 or a successful update is a business-execution outcome.** A request granted Permit can still fail due to validation errors, version conflicts, missing resources, or operational issues. Conversely, returning HTTP 200 does not prove the system performed proper authorization checks.

### Four Common Decision States

Some policy engines, such as XACML-style models, distinguish four outcomes:

| Outcome | Meaning | Safe Handling at the PEP |
| --- | --- | --- |
| **Permit** | Applicable policy allows the request | May execute after fulfilling all mandatory obligations |
| **Deny** | Applicable policy forbids the request | Do not execute the operation |
| **NotApplicable** | No evaluated rule applies to the request | Do not treat as permitted; deny unless a final Permit is reached |
| **Indeterminate** | Cannot evaluate reliably due to missing attributes, policy errors, or infrastructure failures | Deny **fail closed** and log the error appropriately |

Not every library uses all four names. Many custom applications simply return a boolean `true/false`. Regardless of API representation, the safety rule remains: **allow only upon an explicit, valid, complete Permit decision**.

## 3. Conditions Required to Produce a Valid Permit

### 3.1. Prove the Subject Holds Authority

A subject can be a human user, internal service, or background job. Attributes such as `userId`, membership, role, and account status must come from trusted sources. Under RBAC, a policy might grant `editor` permission to invoke `document.update`. Yet holding the `editor` role alone is insufficient if the system also enforces object-level or tenant-level restrictions.

For example:

- Minh is an `editor` in `T-A`: eligible **for further evaluation** of the update action.
- Lan is a `viewer` in `T-A`: will not receive Permit for updating.
- Hoa is an `editor` in `T-B`: cannot edit documents in `T-A` merely because the role name matches.
- Minh was an `editor` whose membership is now `suspended`: will not receive Permit even if the login session has not expired.

A role carries meaning only within **the scope where that role applies**.

### 3.2. Identify the Exact Action

Operations with different risk profiles should carry distinct action identifiers:

| Action | Effect | Notes |
| --- | --- | --- |
| `document.read` | View content | Distinct from viewing metadata or document title |
| `document.update` | Modify content | May depend on owner and `draft` state |
| `document.delete` | Delete document | May be restricted to owners or appropriately scoped admins |
| `document.share` | Grant access to others | Carries privilege-escalation risk |
| `attachment.download` | Download file | Not automatically implied by `document.read` for sensitive data |
| `export.create` and `export.download` | Export and retrieve data | Requires checking both data scope and download entitlement |

Avoid creating a vague permission like `document.manage` and implicitly assuming it covers every operation when the business requires separate boundaries.

### 3.3. Resolve the Authoritative Resource, Owner, and Tenant

**The resource must be resolved by the server from trusted data.** A client may send `documentId` or `tenantId` to indicate the target object, but must never dictate the object's owner or tenant.

For example, `PATCH /tenants/T-A/documents/D-17` must not receive Permit simply because the URL contains `T-A`. The server must load `D-17` from the database, verify which tenant it **actually** belongs to, and verify that the caller holds a valid membership in that tenant.

If the policy lets editors update their own documents, the server must compare `document.ownerId` against the authenticated subject rather than trusting an `ownerId` field in the request body. Unpredictable IDs or UUIDs do not replace object-level access control; even if an ID leaks or is guessed, authorization must still prevent unauthorized access.

### 3.4. Evaluate Context at Decision Time

ABAC incorporates attributes of the subject, resource, action, or environment. For example:

- `document.status === "draft"` is required to allow updates;
- `document.classification === "restricted"` requires the reader to be the owner or in a designated group;
- a sensitive action receives Permit only when step-up authentication satisfies policy requirements;
- time windows or approval states may constrain execution;
- the policy uses **current** membership status, never a previously revoked grant.

Add conditions only when backed by **explicit business rules**. Never assume “internal IP always gets Permit”, “admins hold all rights across all tenants”, or “read permission grants downloading every file”.

## 4. Permit from a Single Rule vs. Final Permit

In multi-policy systems, a single rule returning Permit does not guarantee **the overall request** is allowed.

Suppose two rules exist:

1. `R1`: tenant editors are allowed to update documents.
2. `R2`: `approved` documents are forbidden from being updated.

Minh has the `editor` role and the document is `approved`. `R1` can return Permit while `R2` returns Deny. The final outcome depends on the chosen **policy combining algorithm**:

| Combining Mode | Simplified Principle | When Caution Is Needed |
| --- | --- | --- |
| **Deny-overrides** | An applicable Deny beats an applicable Permit, subject to engine-defined error/Indeterminate handling | Suits explicit guardrails such as cross-tenant or locked-state blocks |
| **Permit-overrides** | An applicable Permit can override a Deny per engine rules | Risky if grant policies are overly broad; requires tight design |
| **First-applicable** | Uses the decision of the first matching rule | Rule order becomes part of the policy itself |
| **Only-one-applicable** | Only one policy may apply; multiple matches can raise an error | Requires clearly partitioned policy scopes |

Exact names and semantics, especially `Indeterminate` handling, vary across policy engines. In this example, under deny-overrides with `R2` returning Deny, **the final outcome is Deny** even though `R1` returned Permit.

**Default deny** is the backstop: if no policy yields a final Permit or insufficient data exists to evaluate safely, the PEP denies. Avoid writing logic like “if no Deny is found, allow”; **absence of prohibition does not equal permission**.

### Conditional Permit / Obligations

A policy engine may return Permit **with mandatory obligations**, for example:

- return only the fields permitted for viewing;
- mask sensitive information before sending the response;
- require additional authentication before privileged actions;
- write specific audit records mandated by policy.

If the PEP cannot fulfill a mandatory obligation, **it must not proceed as though Permit alone were enough**. Distinguish mandatory obligations from advisory guidance (*advice*) if the engine supports that concept. An obligation to “strip salary fields” must run **before** data leaves the server; logging an error after leaking the data does not undo the breach.

## 5. Practical Example: Evaluating Permit on the Server

Consider a multi-tenant document management system with the following policy:

1. Only authenticated users who are `active` members of the document's tenant may receive Permit.
2. Any active `viewer`, `editor`, or `admin` may read `normal` documents in their tenant.
3. `restricted` documents may be read only by their owner, regardless of role (per this example's business assumption).
4. Only an active `editor` may update documents they own when the document is `draft` and step-up authentication is satisfied.
5. All other actions and cases are Denied. There is no “admin implicitly has all permissions” exception.

### Separating Authorization Evaluation from Business Logic

The TypeScript example below illustrates a **pure** decision function whose inputs are server-verified/resolved data. Neither roles nor `ownerId` are taken from client claims.

~~~ts
type Action = "document.read" | "document.update";
type Role = "viewer" | "editor" | "admin";

type Subject = {
  id: string;
  authenticated: boolean;
};

type Membership = {
  tenantId: string;
  role: Role;
  status: "active" | "suspended";
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  classification: "normal" | "restricted";
  status: "draft" | "approved";
};

type AuthzContext = {
  stepUpSatisfied: boolean;
};

type Decision =
  | { effect: "Permit"; policyId: string }
  | { effect: "Deny"; reason: string };

type Input = {
  subject: Subject;
  action: Action;
  resource: Document;
  membership: Membership | null;
  context: AuthzContext;
};

function decideDocumentPermission(input: Input): Decision {
  const { subject, action, resource, membership, context } = input;

  if (!subject.authenticated) {
    return { effect: "Deny", reason: "UNAUTHENTICATED" };
  }

  if (!membership || membership.status !== "active") {
    return { effect: "Deny", reason: "NO_ACTIVE_MEMBERSHIP" };
  }

  // Tenant scope comes from the server-resolved resource.
  if (membership.tenantId !== resource.tenantId) {
    return { effect: "Deny", reason: "CROSS_TENANT" };
  }

  if (action === "document.read") {
    const isRestricted = resource.classification === "restricted";
    if (isRestricted && resource.ownerId !== subject.id) {
      return { effect: "Deny", reason: "RESTRICTED_DOCUMENT" };
    }
    return { effect: "Permit", policyId: "document.read.v1" };
  }

  if (action === "document.update") {
    const canEdit =
      membership.role === "editor" &&
      resource.ownerId === subject.id &&
      resource.status === "draft" &&
      context.stepUpSatisfied;

    return canEdit
      ? { effect: "Permit", policyId: "document.update.v1" }
      : { effect: "Deny", reason: "UPDATE_CONDITIONS_NOT_MET" };
  }

  // Defensive fallback for any undeclared branch.
  return { effect: "Deny", reason: "UNSUPPORTED_ACTION" };
}
~~~

This function deliberately returns two outcomes (`Permit`/`Deny`) for a known set of actions. A general-purpose policy engine may also emit `NotApplicable` and `Indeterminate`; the PEP must translate anything other than a final Permit into a safe denial. In production systems, `reason` codes are for internal/audit use and need not be returned verbatim to clients.

### Invoking Policy in the API Handler

~~~ts
async function updateDocument(request: Request, documentId: string) {
  // requireAuthenticatedSubject, repository, response helpers are illustrative.
  const subject = await requireAuthenticatedSubject(request);
  const document = await repository.findDocumentById(documentId);
  if (!document) return notFound();

  const membership = await repository.findMembership(
    subject.id,
    document.tenantId
  );
  const context = await trustedAuthorizationContext(request, subject);

  const decision = decideDocumentPermission({
    subject: { id: subject.id, authenticated: true },
    action: "document.update",
    resource: document,
    membership,
    context
  });

  await auditAuthorization({
    subjectId: subject.id,
    action: "document.update",
    resourceId: document.id,
    tenantId: document.tenantId,
    decision: decision.effect
  });

  if (decision.effect !== "Permit") return forbidden();

  // Still validate and constrain updated fields from the request body.
  const changes = validateAllowedDocumentChanges(request);

  // Enforce owner, tenant, and status directly in the write operation.
  const result = await repository.updateOwnedDraft({
    documentId: document.id,
    tenantId: document.tenantId,
    ownerId: subject.id,
    changes
  });

  if (!result) return conflictOrNotFound();
  return ok(result);
}
~~~

In real code, fetching membership and resource may require transactions, version checks, or re-evaluating critical attributes at write time. For example, owner or document status could change **after** Permit is issued but **before** the update commits; checking first and then performing an unconditional write introduces a *time-of-check/time-of-use* (TOCTOU) bug. Operations like `updateOwnedDraft` must constrain attributes inside the write itself, and if memberships can be revoked concurrently, the design must provide matching consistency guarantees.

Likewise, when issuing signed URLs for file downloads, the PEP must check `attachment.download` against the real file and document **before issuing the URL**. Never sign arbitrary paths sent by the client.

## 6. Matrix of Permit and Deny Cases

Suppose:

- Minh is an active `editor` in `T-A` and has completed step-up authentication;
- Lan is an active `viewer` in `T-A`;
- Hoa is an active `editor` in `T-B`;
- `D-1`: tenant `T-A`, owner Minh, normal, draft;
- `D-2`: tenant `T-A`, owner Lan, restricted, draft;
- `D-3`: tenant `T-B`, owner Hoa, normal, draft;
- `D-4`: tenant `T-A`, owner Minh, normal, approved.

| Request | Outcome | Why |
| --- | --- | --- |
| Minh reads `D-1` | **Permit** | Active member in matching tenant, normal document |
| Lan reads `D-1` | **Permit** | Viewers may read normal documents in the tenant |
| Minh updates `D-1` | **Permit** | Editor, owner, draft, step-up auth satisfied |
| Minh reads `D-2` | **Deny** | Restricted, Minh is not the owner |
| Lan reads `D-2` | **Permit** | Owner of the restricted document in the same tenant |
| Lan updates `D-2` | **Deny** | Viewer lacks update rights |
| Minh updates `D-4` | **Deny** | Document is already approved |
| Hoa reads `D-1` | **Deny** | Membership exists only in another tenant |
| Minh updates `D-1` with `stepUpSatisfied=false` | **Deny** | Step-up authentication condition unmet |
| Minh updates `D-1` after membership becomes `suspended` | **Deny** | Membership is no longer active |

Key point: **the same subject can receive Permit or Deny depending on action, resource, and context**. Receiving Permit for `D-1` creates no automatic right over `D-2`, `D-3`, related files, or future states of `D-1`.

## 7. Design Mistakes That Turn Permit Into a Vulnerability

### 7.1. Checking Role While Ignoring Resource

~~~ts
// Wrong: any editor can update any documentId once logged in.
if (user.role === "editor") {
  return repository.update(documentId, changes);
}
~~~

This is a classic flaw leading to **Broken Object Level Authorization (BOLA/IDOR)**. Swapping `documentId` for someone else's document suffices to cross owner/tenant boundaries if the backend fails to check. Always resolve the document and verify rights against that exact object.

### 7.2. Trusting Client-Supplied Scope

~~~ts
// Wrong: tenantId comes from body, proving nothing about the resource's tenant.
const { tenantId, documentId } = await request.json();
if (session.tenantId === tenantId) {
  return repository.getDocument(documentId);
}
~~~

Comparing those two values does not guarantee `documentId` actually belongs to `tenantId`. A malicious client can pass their own tenant alongside a document ID from another tenant. Always verify the record's tenant **from the database**.

### 7.3. Treating NotApplicable or Errors as Permit

~~~ts
// Wrong: "no Deny seen" is not equivalent to Permit.
if (decision.effect !== "Deny") {
  executeSensitiveAction();
}

// Correct gating condition: only a final Permit proceeds.
if (decision.effect === "Permit") {
  executeSensitiveAction();
}
~~~

The second snippet assumes the engine has fully combined the decision and all mandatory obligations have been enforced. If policy evaluation times out, membership is missing, an exception occurs, or no matching rule exists, the server must deny (*fail closed*) rather than falling through to allow.

### 7.4. Permit on Detail Routes While Leaking Lists and Exports

Guarding `GET /documents/:id` is not enough if `GET /documents` returns the full list, `/documents/search` matches restricted documents, or CSV export jobs run under broad technical privileges. For collections, queries must **filter to permitted scope before pagination, counting, or aggregation**. For exports, check permission at job creation, scope the exported dataset accurately, and verify download permission when fetching the result.

### 7.5. UI-Only Permit or Caching Decisions Too Long

Hiding an “Edit” button in the UI only improves user experience. Clients can still call the API directly; the **server-side PEP** must enforce decisions. Cached Permit outcomes must be keyed by subject, action, resource, tenant, policy/version, and influencing attributes, with expiration or invalidation rules whenever permissions or states change. Never reuse person A's Permit for person B simply because the route is the same.

## 8. Testing Permit Decisions

Do not write only “editor calls API and succeeds” tests. Testing must confirm both **valid Permit cases** and **non-Permit cases** across every decision dimension:

| Test Group | Suggested Cases | Expectation |
| --- | --- | --- |
| Subject / RBAC | active editor; viewer; suspended membership; under-privileged service account | Only valid roles/memberships receive Permit |
| Action | read, update, delete, share, download | Permit granted strictly for defined actions |
| Resource / ownership | own object, someone else's object, non-existent object | No access granted when resource is outside scope |
| Tenant | same tenant, cross-tenant, tampered `tenantId` in URL/body | No cross-tenant access |
| Context / ABAC | draft→approved, step-up passed/failed, owner changed | Decision shifts properly with context |
| Policy evaluation | NotApplicable, policy error, PIP returns nothing, timeout | Fail closed; no action executed |
| Policy combination | One Permit rule, one Deny rule | Result matches published combining algorithm |
| Obligations | Field masking succeeds/fails; mandatory audit fails | No data returned if mandatory obligation fails |
| Secondary paths | List, search, GraphQL, bulk update, file download, export | No scope expansion beyond Permit |
| Concurrent changes | Permission revoked or document state changes near write time | No update violating enforced constraints |

You can build a test table with `subjectId`, `action`, `resourceId`, `tenantId`, `context`, and `expectedEffect`, verifying both HTTP responses and **real data effects**. For instance, on `403`, verify the record remains unmodified; on denied export, verify no file containing unauthorized data is created. For valid cases, verify only permitted fields and records are returned.

### Reasoning Exercise

A record management system has two policies:

- `P1`: tenant `manager` role may read records in the tenant.
- `P2`: records labeled `secret` may be read only by the owner.

An has the `manager` role in `T-A`. Record `F-8` belongs to `T-A`, is owned by Bình, and is labeled `secret`. Questions:

1. If `P1` returns Permit while `P2` returns Deny, what final result does the **deny-overrides** algorithm return?
2. If the engine finds only `P1` because `classification` data is missing, should it grant access immediately?
3. If An can download `F-8` through an export API even though the detail-read API denies it, where is the bug?
4. If An is later explicitly granted read sharing on `F-8` specifically, how should the exception be modeled without accidentally letting An read all secret records?

**Suggested answers:**

1. **Deny** overrides Permit under deny-overrides when both rule outcomes are determined.
2. **No.** When a missing required attribute prevents reliable policy evaluation, deny and log the error rather than defaulting to allow.
3. The PEP/policy on the export path is not enforcing the same resource boundary; scope filtering at export generation and download permission checks are required.
4. Create an explicit permission relationship scoped strictly to **subject–action–resource**, with expiration and required conditions; update policy logic in the right order and test rule interactions. Never convert an object-level exception into a blanket tenant permission.

## 9. Key Takeaways

**Permit is a conditional allow decision for one specific request**, derived from subject, action, resource, context, and applicable policies. It is not synonymous with successful authentication, a “high enough” role, or a visible UI button. A Permit from one rule can be overridden by another policy; only **a valid final Permit, with all mandatory obligations enforced**, allows the PEP to proceed. When evidence of authority is missing, no policy applies, or evaluation fails, the system must **deny by default** and enforce boundaries server-side across direct APIs, lists, exports, and file downloads.
