# Deny for New Resources: Deny Until Explicit Permission Exists

When a system introduces a new resource, the critical question is not just **"who created it?"** but also **"who is allowed to perform which actions on it?"**. If the system automatically grants access because the resource has no policy yet, the user is logged in, or a role has overly broad permissions, a newly created record can be read or modified by unauthorized parties.

**Deny by default** requires: **until a valid allow permission has been determined for the exact subject, action, resource, and context, the final outcome is deny**. This principle is especially vital when introducing new object instances, new resource types, new endpoints, or data imported/migrated into the system.

This lesson belongs to the **Deny by default** chapter in the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. It connects the default-deny principle with RBAC, ABAC, object-level and tenant-level permissions, server-side enforcement, policy management, auditing, and access failure testing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish a **new resource instance** from a **new resource type or action**, and understand grant conditions for each case.
2. Explain why `NotApplicable` or "no matching rule found" must result in denial when no valid `Permit` exists.
3. Design resource creation operations where tenant, owner, visibility, and classification are set by the server with safe defaults.
4. Structure permission checks so only explicitly declared resource types/actions are allowed; prevent wildcard roles from automatically unlocking new features.
5. Enforce tenant boundaries, ownership, ABAC, and default deny across APIs, list queries, background jobs, and data import tasks.
6. Test and audit scenarios involving new resources without policies, missing attributes, or overly permissive grant policies.

## 2. "New Resource" Can Mean Three Different Things

| Scenario | Example | Authorization Issue |
|---|---|---|
| **New object of a known type** | Creating report `R-105` in tenant A, where type `report` already has policies | What are the new report's initial owner, tenant, visibility, status, and ACL? |
| **New resource type** | Adding type `dataset` in an app that previously only had `report` | Do existing `reader` or `admin` roles automatically gain access to datasets? |
| **New action/endpoint on an existing type** | Adding `POST /reports/:id/publish` | Is `report:update` mistakenly reused to allow `report:publish`? |

All three cases follow the same principle, yet require different control points.

- A **new object** can still be permitted under an **approved policy** for that type. For instance, a creator may read documents they own if the policy explicitly states so and ownership/tenant facts are verified. Deny by default **does not require forbidding every new object permanently**.
- A **new type** must be denied until an explicit policy or permission applies. Do not assume `report:read` is valid for `dataset:read`.
- A **new action** must have a corresponding permission and enforcement point. If an API forgets to register the action in the authorization mechanism, the request must be blocked rather than falling into an `allow` branch.

### Example of a Common Mistake

A product stores documents with a `viewer` role. When adding a `private-note` record type, a developer reuses a function:

```ts
// Wrong: a logged-in user's permission automatically opens up for an unpolicied resource.
function canRead(user: { id: string } | null, resourceType: string) {
  if (!user) return false;
  if (resourceType === "report") return hasReportReadPermission(user);
  return true; // New type falls into the default allow branch.
}
```

If someone knows the ID of a `private-note`, they can access it even though the system never defined who can view notes. Hiding the link in the UI does not fix this bug; the server-side check must return `Deny` for unsupported resource types.

## 3. Core of Default Deny in Policy Decisions

A PDP (Policy Decision Point) typically receives a request like:

```json
{
  "subject": "user-17",
  "action": "document:read",
  "resource": "document-105",
  "context": { "activeTenantId": "tenant-A" }
}
```

The PDP evaluates applicable policies. In this lesson's design, the PEP (Policy Enforcement Point) executes only when it receives a valid `Permit`:

| Evaluation Result | Meaning | Enforcement Decision |
|---|---|---|
| Valid `Permit`; no overriding `Deny` rule violated | Permission proven on this object | Allow, with required obligations |
| No matching policy (`NotApplicable`) | No grant rule exists yet | **Deny** under default deny |
| A policy actively returns `Deny` | A mandatory condition is unsatisfied | **Deny** |
| Cannot read required attributes, policy error (`Indeterminate`) | Cannot evaluate permissions reliably | **Deny** at PEP via fail closed |

Three related concepts that are not identical:

- **Default deny:** Without an allowing rule, deny.
- **Deny-overrides:** If multiple rules apply and one denies, `Deny` overrides allows under the chosen algorithm.
- **Fail closed:** If the authorization mechanism or attribute source fails, do not infer `Permit`.

For example: a new object without a trusted `ownerId` must not be treated as an "unowned resource readable by everyone". If owner is a required policy attribute, missing data means **permission cannot yet be safely granted**.

## 4. Creating New Objects in a Safe Permission State

Suppose Alice is an `editor` in tenant `alpha` and calls `POST /documents` to create a document. **Permission to create a document** and **permission to read/edit the document after creation** are two separate decisions:

1. The PEP checks `document:create` on the **target collection or tenant** before the document exists.
2. The server verifies Alice still belongs to `alpha`, obtains the active tenant from the session, and establishes the true identity.
3. The server sets `tenantId`, `ownerId`, `visibility`, classification, and initial status itself; the client may supply only allowlisted business fields.
4. The database creates the resource and initial attributes/ACLs consistently.
5. Subsequent requests evaluate `document:read`, `document:update`, etc., against the **created object**, not the prior `document:create` permission.

### Initialization Values That Must Be Controlled

| Attribute | Safe Value / Determination | Dangerous Practice |
|---|---|---|
| `tenantId` | Derived from verified tenant in session/membership | Trusting client-supplied `tenantId` |
| `ownerId` | Derived from authenticated subject or designated by an authorized workflow | Letting the client assign an arbitrary owner |
| `visibility` | Initialize as `private` when business logic has no reason to share; escalate via a separate action | Defaulting to `public` merely because no value was provided |
| `classification` | Computed from authoritative classification rules; hold pending classification if undetermined | Using `public` when the classification source fails |
| `status` | E.g., `draft`; only authorized workflows may transition to other states | Letting the client create directly in `approved` |
| ACL / sharing | Do not auto-generate permissions outside approved policies | Inheriting broad, unchecked shares |

Example record creation statement with sensitive values set by the server:

```sql
INSERT INTO documents (
  id, tenant_id, owner_id, visibility, classification, status, title
) VALUES (
  :newId,
  :verifiedTenantId,
  :verifiedSubjectId,
  'private',
  :trustedClassification,
  'draft',
  :validatedTitle
);
```

`trustedClassification` must be determined by trusted classification rules **before being used as an authorization basis**. If classification cannot be determined yet, reject creation or store in a `pending_classification` state with a policy disallowing data access until resolved; never default to `public`. A system may configure stricter defaults, provided they are documented and tested against business requirements.

**Never include `owner_id`, `tenant_id`, or `visibility` in the accepted request body fields** simply because the table schema has those columns. Even if the database sets a default of `visibility='private'`, a client can pass a different value if the server mass-assigns the entire body.

### Creating and Sharing Are Separate Actions

A new document that defaults to private must not automatically become shared just because Alice holds `document:create`. To share, the API uses a separate action such as `document:share` and verifies:

- Alice has permission to share **this exact document**, in the right tenant.
- The recipient user or group exists within the allowed sharing scope.
- Status and classification allow sharing.
- The granted permission is created with minimal scope and audited.

Sharing may require a different role than content editing; separating them prevents adding a new feature from loosening existing permissions.

## 5. Prevent New Resource Types and Actions From Inheriting Permissions

Each supported resource type and action needs an **explicit grant rule**. A permission registry can be structured as follows:

| Policy Key | Allow Conditions |
|---|---|
| `document:read` | Role has read permission, document is in same tenant, and visibility/ownership matches |
| `document:update` | `editor` owns the document and document is in `draft` status |
| `document:share` | **Unregistered** → deny by default |
| `dataset:read` | **Unregistered** → deny by default |
| `report:export` | **Unregistered** → deny by default |

Avoid uncontrolled wildcards like `resource:*` or interpreting an `admin` role as permission over **every resource type added in the future**. If the application requires system-wide administration, define boundaries and policies for each risky action group, including tenant scope and approval workflows.

### TypeScript Example: Explicit Registry, Default Deny Branch

This code illustrates a small PDP. `Subject` data is retrieved by the server from the identity/session/role service; `Resource` is loaded by the server from the object store. The integration layer must validate runtime schemas and handle PIP errors before calling this function, never trusting client-asserted data.

```ts
type Role = "viewer" | "editor";
type Decision = { effect: "Permit" | "Deny" | "Indeterminate"; reason: string };

type Subject = {
  id: string;
  active: boolean;
  activeTenantId: string;
  memberTenantIds: string[];
  rolesByTenant: Record<string, Role[]>;
  clearance: "internal" | "restricted";
};

type Resource = {
  id: string;
  kind: string;               // fetched from real resource type in DB
  tenantId: string;
  ownerId: string;
  visibility: "private" | "tenant";
  classification: "internal" | "restricted";
  status: "draft" | "published" | "locked";
};

type Context = { sessionValid: boolean };
type AllowRule = (subject: Subject, resource: Resource) => boolean;

// Only approved resource-type + action pairs have an AllowRule.
const allowRules = new Map<string, AllowRule>([
  ["document:read", (subject, resource) => {
    const roles = subject.rolesByTenant[subject.activeTenantId];
    const canRead = roles.includes("viewer") || roles.includes("editor");
    return canRead && (
      resource.ownerId === subject.id || resource.visibility === "tenant"
    );
  }],
  ["document:update", (subject, resource) => {
    const roles = subject.rolesByTenant[subject.activeTenantId];
    return roles.includes("editor") &&
      resource.ownerId === subject.id &&
      resource.status === "draft";
  }],
]);

function decide(
  subject: Subject,
  action: string,             // action mapped from route on server
  resource: Resource | null,
  context: Context,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "Deny", reason });
  if (!context.sessionValid || !subject.active) return deny("invalid_session");
  if (!resource) return deny("resource_unavailable");

  // Common guard checked before every Allow rule.
  const tenant = subject.activeTenantId;
  if (!subject.memberTenantIds.includes(tenant) || resource.tenantId !== tenant) {
    return deny("tenant_boundary");
  }

  const roles = subject.rolesByTenant[tenant];
  if (!Array.isArray(roles)) {
    return { effect: "Indeterminate", reason: "missing_role_attribute" };
  }
  if (!["private", "tenant"].includes(resource.visibility) ||
      !["internal", "restricted"].includes(resource.classification) ||
      !["draft", "published", "locked"].includes(resource.status)) {
    return { effect: "Indeterminate", reason: "invalid_resource_attribute" };
  }

  if (resource.classification === "restricted" &&
      subject.clearance !== "restricted") {
    return deny("insufficient_clearance");
  }

  // New type/action => no grant rule => Deny.
  const policyKey = [resource.kind, action].join(":");
  const allowRule = allowRules.get(policyKey);
  if (!allowRule) return deny("no_explicit_policy");

  try {
    return allowRule(subject, resource)
      ? { effect: "Permit", reason: "explicit_grant" }
      : deny("policy_conditions_not_met");
  } catch {
    return { effect: "Indeterminate", reason: "policy_evaluation_error" };
  }
}
```

Key points to note:

1. `allowRules` is a **closed list of allow rules**. Adding a `dataset` resource in the database or adding a `share` action on an endpoint does not automatically generate a corresponding entry.
2. A new document with `kind="document"`, `visibility="private"` can only be read when the subject satisfies the `document:read` policy (has a read role, same tenant, and is the owner). New documents are not permanently banned; they use the published policy for documents.
3. `resource.tenantId` and membership are checked even before `viewer`/`editor` roles; a user in tenant A cannot leverage their role to read tenant B's documents.
4. Missing or corrupted `classification`, `status`, or `rolesByTenant[tenant]` turns the decision into `Indeterminate` so the **PEP refuses execution**. The outcome must never become `Permit`.
5. The `Map` looks up the exact type-action key; there is no `else return Permit` branch. In systems using policy combining such as deny-overrides, explicit `Deny` rules must still be evaluated before granting access.

This is **educational sample code**, not a complete production PDP. A real system must validate `kind`, membership/roles, classification, and status at runtime; bound caching; support group/ACL permissions if required by business logic; and ensure every endpoint calls the PEP.

## 6. Protecting Creation and Query Paths on the Server

A new resource type usually brings more access paths than just a detail-read endpoint: **listing, search, counting, exporting, background jobs, webhooks, admin APIs, and bulk updates**. Every path must have proper policies and filtering.

### 6.1. PEP Checks the Action, PDP Checks the Object

```mermaid
flowchart TD
    A[Request arrives at API] --> B{Subject authenticated?}
    B -- No --> X[Do not execute]
    B -- Yes --> C[PEP maps action, resource ID]
    C --> D[PDP/PIP reads resource and trusted attributes]
    D --> E{Complete attributes and right tenant?}
    E -- No --> X
    E -- Yes --> F{Explicit policy for type and action?}
    F -- No --> X
    F -- Yes --> G{Allow conditions met and no Deny?}
    G -- No --> X
    G -- Yes --> H[Permit and enforce obligations]
```

Example document handler:

```ts
// Pseudocode; session, DB, and response helpers depend on the application.
async function readDocumentHandler(req: HttpRequest) {
  const subject = await loadVerifiedSubject(req);       // fetched from server
  const resource = await loadDocument(req.params.id);   // real attributes from DB
  const decision = decide(subject, "read", resource, {
    sessionValid: subject.sessionValid,
  });

  await recordAuthorizationAudit({
    subjectId: subject.id, resourceId: req.params.id,
    action: "read", decision,
  });

  if (decision.effect !== "Permit") return concealOrForbidResponse();
  return sanitizedDocumentResponse(resource);
}
```

These helpers only illustrate the integration pattern. The `read` action name comes from the approved handler; `resource.kind`, `tenantId`, and `ownerId` are read from the database. For secure APIs, `404` can be used to avoid revealing the existence of another tenant's document; the choice between `403` and `404` must be consistent. Never return sensitive attributes in error messages.

### 6.2. Filtering Lists and Aggregated Data

Under the example policy, readers may see only documents they own or documents shared at the `tenant` level:

```sql
SELECT id, title, visibility, status
FROM documents
WHERE tenant_id = :verifiedTenantId
  AND (owner_id = :verifiedSubjectId OR visibility = 'tenant')
ORDER BY created_at DESC
LIMIT :pageSize OFFSET :offset;
```

This query is **only one part** of authorization: beforehand, verify the subject has `document:read`; if `restricted` classification exists, filter or check clearance accordingly, and return only fields the subject is permitted to view. A new document with `visibility='private'` will not appear to others. Never run `SELECT *` and filter only on the frontend. Count, export, and search endpoints must apply the same scope.

### 6.3. Protecting Data During Mutations

A newly created resource can have its owner, tenant, or status changed right between check and write. For updates, pair server-side decisions with consistent conditional updates:

```sql
UPDATE documents
SET title = :validatedTitle, version = version + 1
WHERE id = :documentId
  AND tenant_id = :verifiedTenantId
  AND owner_id = :verifiedSubjectId
  AND status = 'draft'
  AND version = :expectedVersion;
```

If zero rows are updated, do not return a false success. This mitigates **TOCTOU** (permissions checked, then state changed before write). If roles or memberships come from another service, add synchronization or permission validity checks appropriate to the risk level; SQL conditions cannot automatically turn distributed systems into a single transaction.

## 7. Imported Legacy Objects, Caching, and Inherited Permissions

### 7.1. Imports/Migrations Can Create Resources With Missing Attributes

During data migration, a legacy record might lack `tenantId`, `ownerId`, or `classification`. Do not default to `public` or treat `ownerId = null` as readable by everyone. Mark incomplete records in a restricted state, re-establish owner/tenant from authoritative sources, and publish only after passing the new access policy.

Every migration step should test the count of records missing metadata, tenant mappings, inherited ACLs, and accessibility by ordinary roles. When introducing an entirely new resource type, an old type's policy may be reused only as an explicit design decision.

### 7.2. Inherited Permissions Must Be Explicitly Specified

An application storing documents in folders may want new documents to inherit ACLs from their parent folder. Inherited permissions **do not contradict deny by default** if an approved rule exists—such as "`internal` documents inside folder `team-A` are readable by members with `folder:read`"—while still checking tenant, classification, and other constraints.

Conversely, never interpret "no object-specific ACL" as "automatically allow the whole tenant", or let a new object inherit an ACL from a folder in the wrong tenant. With multi-level inheritance, define explicit deny precedence, scope bounds, and handling for parentless objects.

### 7.3. Decision Caching Must Know the Resource and Policy Version

Caching permissions solely by `subjectId` or `role` can cause a `Permit` from an old document to be reused for a new one. Cache keys must capture subject, action, resource, tenant, permission-affecting attributes, and policy version as designed. In particular, changing `visibility` from `private` to `tenant`, revoking an ACL, or adding a new resource type requires an appropriate invalidation strategy.

When the PIP/PDP times out, never fall back to an expired `Permit` as a default grant. Bounding TTLs, versioning, and controlling attribute sources reduce the risk of unintended permission expansion. For high-impact actions, query the authoritative source directly instead of using a stale cache.

## 8. Shipping a New Resource Type to Production Without Accidental Exposure

Suppose the development team adds `dataset` to the document system. Minimum steps to complete before the feature can be used:

| Step | Question to Answer | Completion Criteria |
|---|---|---|
| 1. Describe new type | What are a dataset's tenant, owner, classification, state, and lifecycle? | Clear schema and authoritative attribute sources |
| 2. Enumerate actions | Do we need `dataset:create/read/update/share/export/delete` or only a subset? | Each action has a name and business scope |
| 3. Define permissions | Who may perform each action, on which datasets, in what context? | Explicit policy, including tenant boundaries and any exceptions |
| 4. Attach PEPs | Which routes, workers, event handlers, and queries access datasets? | All entry points enforce checks and default to deny |
| 5. Safe initialization | What are a new dataset's default privacy/classification/ACL? | Accepts no client-asserted authorization info |
| 6. Test | Do legacy roles, legacy resources, cross-tenant, missing attributes, and PDP/PIP errors behave properly? | Negative tests and regression tests pass |
| 7. Controlled rollout | When are new actions enabled, under which policy version? | Rollout, audit observation, rollback plan ready |

**Shadow evaluation** can be used to compare decisions before enabling permissions, but observation-only results must never accidentally replace real blocking decisions. When deploying a new resource type, an approved policy version must exist; if the policy is not ready, the endpoint should continue denying safely.

### Prevent APIs From "Forgetting" Authorization Checks When Adding Routes

A useful mechanism is requiring every resource-accessing route to declare its `action` and `resourceType`. If a route is registered without corresponding metadata, the application can refuse to start or middleware can deny all requests to that route. Combining this with tests comparing the **actual route list** against the policy registry catches new endpoints missing a PEP.

Note: a closed permission registry still cannot protect an API if a new endpoint completely **skips calling it**. Route/service conventions, coverage checks, and integration tests are all needed.

## 9. Testing Commonly Missed "New Resource" Cases

Using the `decide` example from Section 5, suppose Alice is an `editor` in tenant A with appropriate clearance; Bob is a `viewer` in the same tenant. New documents default to `visibility='private'`.

| Test Case | Scenario | Expected Result |
|---|---|---|
| New object owner | Alice creates `document D1` in tenant A and reads per `document:read` policy | `Permit` if common conditions are valid |
| Other user in same tenant | Bob reads `D1` owned by Alice, `visibility='private'` | `Deny` |
| Approved sharing | Server changes `D1.visibility` to `tenant` via an authorized action; Bob reads | `Permit` if Bob has read role and other conditions hold |
| New type | Alice reads `dataset X1` when registry lacks `dataset:read` | `Deny` due to `no_explicit_policy` |
| New action | Alice calls `document:share`, unregistered in registry | `Deny` |
| Cross-tenant | Alice swaps ID to a document in tenant B | `Deny` |
| Missing classification | Imported record lacks mandatory `classification` | `Indeterminate`; PEP denies |
| Missing trusted role | PIP fails to provide `rolesByTenant[A]` | `Indeterminate`; PEP denies |
| Locked resource | Alice tries to edit a `locked` document despite being owner | `Deny` |
| List API | Bob calls `GET /documents` after Alice creates private `D1` | Result omits `D1` |
| Forged creation metadata | Client sends `visibility=tenant`, `ownerId=bob`, `tenantId=B` in POST | Not used as permission or initial metadata |
| Feature rollout | `export` route added without declared policy/PEP | Request denied, caught by coverage test |

Illustrative unit tests for the policy itself:

```ts
const alice: Subject = {
  id: "alice",
  active: true,
  activeTenantId: "A",
  memberTenantIds: ["A"],
  rolesByTenant: { A: ["editor"] },
  clearance: "internal",
};
const doc: Resource = {
  id: "D1",
  kind: "document",
  tenantId: "A",
  ownerId: "alice",
  visibility: "private",
  classification: "internal",
  status: "draft",
};
const context: Context = { sessionValid: true };

expect(decide(alice, "read", doc, context).effect).toBe("Permit");
expect(decide({ ...alice, id: "bob", rolesByTenant: { A: ["viewer"] } },
  "read", doc, context).effect).toBe("Deny");
expect(decide(alice, "read", { ...doc, kind: "dataset" }, context).effect)
  .toBe("Deny");
expect(decide(alice, "share", doc, context).effect).toBe("Deny");
expect(decide(alice, "read", { ...doc, tenantId: "B" }, context).effect)
  .toBe("Deny");
expect(decide(alice, "update", { ...doc, status: "locked" }, context).effect)
  .toBe("Deny");
```

These `expect` calls assume a runner like Jest/Vitest. Unit tests only check the function against mock data; **integration tests** must verify that the API fetches real server metadata, ignores body tampering, never bypasses the PEP, returns properly scoped lists, and behaves correctly after resource permissions change. In multi-tenant systems, also test IDs from other tenants and potential cache key collisions.

### Design Checklist for Thorough Testing

Test across the **subject × action × resource × context** matrix. For each new resource type/action, test at least one valid `Permit` case and multiple denial cases: no role, wrong tenant, wrong owner, private visibility, metadata errors, expired tokens/sessions, and revoked permissions. Check response bodies, caches, exports, search, and logs. When testing new resources, do not only check "can the creator read it?"; prove that **unauthorized users remain blocked**.

## 10. Auditing and Operating Default Deny Rules

To diagnose denied access without leaking data, audits should record:

- Timestamp and `requestId`/correlation ID.
- Verified subject, active tenant, action, resource ID, and resource type.
- Final `Permit`/`Deny` decision and reason code: `no_explicit_policy`, `tenant_boundary`, `missing_attribute`, `invalid_session`, etc.
- Policy version, attribute source/version where applicable, and PEP enforcement status.
- Creation operations, visibility/ACL changes, classification changes, and approved exceptions.

Avoid logging document contents, tokens, full sensitive attributes, or detailed policy conditions in client responses. A high volume of `no_explicit_policy` after deployment may indicate an unconfigured endpoint or new type; do not "quick-fix" it by allowing by default. Review these alongside test results and policy versions to decide on controlled permission additions.

For sensitive permissions, policy reviews should involve the resource type owner, action description, grant rationale, tenant scope, ABAC conditions, test suite, and revocation plan. A new resource or type must never silently expand the meaning of previously granted roles.

## 11. Scenario Exercise

An application currently has the `document` type and the `editor` role. The product team adds an `invoice` type for storing invoices. Legacy code has `if (user.role === "editor") return true` shared across all resources. At the same time, the system imports 10,000 invoices from a legacy store, some lacking a tenant or owner.

Answer the following:

1. Why does reusing `editor` to immediately allow reading `invoice` violate default deny?
2. Which `invoice` actions need separate permissions? Who should be allowed to perform each action?
3. For imported invoices missing `tenantId` or `classification`, what should the PDP/PEP do before allowing reads?
4. Which endpoints besides `GET /invoices/:id` would you inspect to prevent data leaks?
5. If Alice creates a new invoice in tenant A, how do you set owner, tenant, and visibility without trusting the client? When may Alice read that invoice?

**Hints:** Default deny `invoice:read` until a policy exists. Design separate permissions for `create/read/update/approve/export/delete` per real needs; publish only objects with valid tenant, classification, and ownership. List, export, search, analytics APIs, and background jobs must enforce equivalent checks. Create records using the verified subject/tenant, initialize with restricted scope, and grant access only under an approved policy for that specific object.

## 12. Key Takeaways

**Deny for new resources** means adding a record, object type, or endpoint never automatically creates access permissions. New object instances can use an **approved grant policy** for their type, provided they carry trusted tenant, owner, visibility, classification, and status attributes from creation time. New types or actions without a `Permit` rule must be denied; missing required attributes or PIP failures must fail safely at enforcement time. Server-side PEPs, explicit policies, properly scoped data queries, negative testing, and auditing are the mechanisms that keep this principle intact as the application grows.
