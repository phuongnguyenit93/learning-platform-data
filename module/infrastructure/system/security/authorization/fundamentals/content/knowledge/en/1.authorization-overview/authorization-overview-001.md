# What Is Authorization (Supplement 2)

## Learning Objectives

After this lesson, you will be able to:

- Explain **authorization** (access control / permission granting) and distinguish authorization decisions from **authentication**.
- Analyze a request using the four components **subject – action – resource – context**; identify **tenant** boundaries and **object-level** permissions.
- Select and combine **RBAC**, **ABAC**, and **ACL/relationship-based permissions** appropriately for a scenario.
- Design server-side policy enforcement points, deny-by-default rules, policy management mechanisms, and audit logging.
- Write test cases to detect horizontal access, privilege escalation, and cross-tenant data leakage.

## 1. What Question Does Authorization Answer?

**Authorization** is the process of deciding whether a subject is allowed to perform **a specific action** on **a specific resource**, within **a specific context**. The decision is typically `PERMIT` (allow) or `DENY` (deny). A real-world system may also require additional conditions such as logging, redacting data fields, or performing additional verification; those requirements must be fully enforced by the enforcement component.

For example: two employees both log in validly to the company's document system. The first is allowed to view Project A documents, while the second is only allowed to view Project B documents. **Logging in successfully** does not indicate which user is allowed to **read, edit, delete, or share** each document.

| Question | Authentication | Authorization |
| --- | --- | --- |
| What does it need to know? | Who is sending the request? | What is that subject allowed to do with this resource? |
| Typical inputs | Password, MFA, login session, verified token | Authenticated identity, roles, attributes, ownership relationships, policies, context |
| Output | Identity/session accepted or rejected | Permit or deny a specific operation |
| Failure example | Expired token or invalid signature | Valid token, but the user lacks permission to edit the invoice |

In HTTP APIs, **`401 Unauthorized`** is commonly used when valid authentication credentials are missing (the status name is misleading); **`403 Forbidden`** is used when the subject has been identified but the operation is denied. **`404 Not Found`** may be used to avoid disclosing the existence of a resource that the requester is not allowed to view, if applied consistently as a product policy. A single status code should not be treated as a data protection mechanism on its own.

Basic flow:

```mermaid
flowchart LR
    A[Client sends request] --> B[Server authenticates identity]
    B -->|Invalid| C[401]
    B -->|Valid| D[Read trusted data and policy]
    D --> E{Authorized for this resource?}
    E -->|No| F[403 or 404 per policy]
    E -->|Yes| G[Execute action and record result]
```

**Key point:** A valid token/JWT proves that certain information has been verified by a trusted system, but it **does not implicitly grant permission** for every resource. Permissions may have been revoked, the user may have left a group, the object may have changed ownership, or the document may have been locked since the token was issued.

## 2. Decision Model: Subject, Action, Resource, Context

Represent an authorization query as a four-component tuple:

\[
\operatorname{Authorize}(subject, action, resource, context) \rightarrow \{PERMIT, DENY\}
\]

| Component | What needs to be identified | Example |
| --- | --- | --- |
| **Subject** | User, service, machine account; ID, tenant membership, roles | `user-17`, who is an `editor` of tenant `acme` |
| **Action** | Specific business operation; should have a clear name | `invoice:read`, `invoice:approve`, `document:delete` |
| **Resource** | **Specific object** along with server-verified attributes | Invoice `inv-42`, `tenantId=acme`, `ownerId=user-21` |
| **Context** | Active tenant, timestamp, workflow state, risk, access channel, etc. | Tenant `acme`, request pending approval |

For example, deciding whether `user-17` can perform `invoice:approve` on `inv-42` may simultaneously depend on whether the user belongs to the tenant that owns the invoice, has a sufficiently high role, the amount is within the approval limit, and the invoice was not created by that same user. Permission on the **type** `invoice` does not substitute for checking the **record** `inv-42`.

Rules must use verified data from the server, identity store, and database. Client-submitted fields such as `role`, `ownerId`, `isAdmin`, or `tenantId` are **untrusted inputs** until the system verifies them against an authoritative source.

### Security Invariants to Uphold

1. **Deny by default:** If there is no explicit rule allowing access, or if required data for safe evaluation is missing, return `DENY`.
2. **Least privilege:** Each subject should only hold the permissions needed for their job and only for the required duration.
3. **Complete mediation:** Every sensitive read/write operation goes through permission checks, including internal APIs, background jobs, exports, and search queries.
4. **Separation of duties:** For sensitive workflows, the creator and the approver can be required to be two different subjects.
5. **Never trust the client:** Hiding UI buttons improves user experience, but does not replace server-side checks.

## 3. How Do RBAC, ABAC, and Object-Level Permissions Differ?

### RBAC: Role-Based Access Control

**RBAC** assigns permissions to roles, then assigns roles to subjects. For example:

| Role in tenant | `document:read` | `document:update` | `document:delete` |
| --- | --- | --- | --- |
| `viewer` | According to granted read scope | No | No |
| `editor` | According to granted read scope | Editable documents | No |
| `admin` | According to tenant admin policy | According to tenant admin policy | According to tenant admin policy |

RBAC is convenient when permissions align with stable responsibilities. However, **roles alone do not determine which documents belong to a user**. Two `editor`s may only be allowed to edit documents they own; an `admin` of tenant A does not automatically have permissions in tenant B. Therefore, roles typically must be **scoped** such as `(userId, tenantId, role)` rather than a system-wide `isAdmin` flag.

### ABAC: Attribute-Based Access Control

**ABAC** evaluates **attributes** of the subject, resource, action, and context. Example policy:

> Only allow invoice approval when the subject has the `approver` role in the tenant that owns the invoice, the invoice is in `pending` status, the amount does not exceed the approval limit, and the approver is different from the creator.

ABAC expresses rules that vary by business logic well. In return, it requires managing attribute sources, data freshness, rule precedence, and the ability to explain denial reasons. The `approvalLimit` field should be retrieved from a server-controlled permission profile, not from the request payload.

### ACL and Object-Level Relationships

An **ACL (Access Control List)** lists which users or groups have permissions on **a specific object**. For example, `document-9` allows `user-17` to read it even though the document is private. Relationship-based authorization (**ReBAC**) can express rules such as "creator", "member of the document's group", or "manager of the project containing the document".

In most business systems, these approaches are **combined**:

- **RBAC:** Does the subject have the capability required to perform the action?
- **ABAC:** Do the current state, limits, and context allow it?
- **ACL/Relationships:** Does the subject have permission on the **requested object**?
- **Tenant boundary:** Do the subject and object belong to the data space permitted for this operation?

For example, `document:update` might require: `role == editor` **and** `document.ownerId == subject.id` **and** `document.tenantId == activeTenantId` **and** `document.status != locked`. Failing even a single condition results in denial.

## 4. Tenant Isolation and Record-Level Permissions

In a **multi-tenant** system, a tenant may be an organization, company, or workspace. A single user can belong to multiple tenants with **different roles**. An `admin` privilege in tenant A must be evaluated separately from a `viewer` role in tenant B.

Suppose the system stores:

```text
tenant A: document A-101 (owner = user-1)
tenant B: document B-202 (owner = user-2)
user-1: admin tenant A, viewer tenant B
```

If `user-1` sends `GET /tenants/B/documents/B-202`, the server must use their permissions **in B** and the read policy for `B-202`, and must not use the `admin` role from A. If they replace `B-202` with `A-101` in the URL under tenant B, the query should deny it because the record does not belong to B. Knowing or guessing a valid ID does not create access permission.

A control strategy can be applied in two layers:

1. **Scope queries by tenant**: `WHERE id = :documentId AND tenant_id = :activeTenantId`; verify valid membership in the selected tenant.
2. **Check object permissions**: Based on owner, ACL, status, and applicable rules after loading the record.

These two layers complement each other. In databases that support **row-level security (RLS)**, constraints can also be added at the DB layer; however, the tenant context must be configured and passed accurately, and business-level checks in the service are still required. If cross-tenant sharing exists, it must be a **separate, explicit, and tested** policy, not an implicit exception to general queries.

A common vulnerability is **IDOR/BOLA (Insecure Direct Object Reference/Broken Object Level Authorization)**: the API checks that the user is logged in, but returns a resource by user-supplied ID without checking whether they have permission on that specific record. Changing `GET /documents/123` to `GET /documents/124` can expose another user's document if object-level checks are missing.

## 5. Implementation Example: A Server-Side Authorization Decision Function

The TypeScript example below presents an **illustrative policy** for internal documents. In this example, `admin` administers **within their own tenant** and can read private tenant documents; `editor` can only edit documents they own; regular readers can only view documents shared with the tenant or explicitly shared with them. Locked documents cannot be edited or deleted. This is a business choice for the example, not a default rule for every system.

```ts
type Role = "viewer" | "editor" | "admin";
type Action = "document:read" | "document:update" | "document:delete";

type Principal = {
  id: string;
  // Loaded from trusted server-side membership data.
  rolesByTenant: Record<string, Role | undefined>;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "private" | "tenant";
  sharedWith: string[];
  status: "active" | "locked";
};

type Context = { activeTenantId: string };
type Decision = { allowed: boolean; reason: string };

const allow = (reason: string): Decision => ({ allowed: true, reason });
const deny = (reason: string): Decision => ({ allowed: false, reason });

function authorize(
  subject: Principal | undefined,
  action: Action,
  document: Document,
  context: Context
): Decision {
  if (!subject) return deny("UNAUTHENTICATED");
  if (document.tenantId !== context.activeTenantId) {
    return deny("TENANT_MISMATCH");
  }

  const role = subject.rolesByTenant[context.activeTenantId];
  if (!role) return deny("NOT_A_TENANT_MEMBER");

  if (action === "document:read") {
    const canRead =
      role === "admin" ||
      document.ownerId === subject.id ||
      document.visibility === "tenant" ||
      document.sharedWith.includes(subject.id);
    return canRead ? allow("READ_ALLOWED") : deny("READ_DENIED");
  }

  if (document.status === "locked") return deny("DOCUMENT_LOCKED");

  if (action === "document:update") {
    const canUpdate =
      role === "admin" ||
      (role === "editor" && document.ownerId === subject.id);
    return canUpdate ? allow("UPDATE_ALLOWED") : deny("UPDATE_DENIED");
  }

  if (action === "document:delete") {
    return role === "admin" ? allow("DELETE_ALLOWED") : deny("DELETE_DENIED");
  }

  return deny("UNKNOWN_ACTION"); // Safeguard when runtime input bypasses TS types.
}
```

The function above illustrates a **Policy Decision Point (PDP)**. For the decision to take effect, the API must authenticate the subject, verify the tenant, load the right document, and call the function **before returning data or writing changes**. Example processing flow (pseudocode):

```ts
async function updateDocument(request) {
  const subjectId = verifySession(request); // Do not take userId from body.
  if (!subjectId) return http(401);

  const subject = await loadPrincipalAndTenantRoles(subjectId);
  const tenantId = request.params.tenantId; // Chosen by client, must be verified.
  const doc = await db.documents.findFirst({
    where: { id: request.params.documentId, tenantId },
  });
  if (!doc) return http(404);

  const decision = authorize(subject, "document:update", doc, {
    activeTenantId: tenantId,
  });
  recordAuthorizationDecision({ subjectId, action: "document:update", doc, decision });
  if (!decision.allowed) return http(403);

  const safeChanges = validateEditableFields(request.body);
  // In a transaction/conditional write, re-verify status,
  // version, and preconditions that must hold at update time.
  return updateWithConcurrencyAndPolicyGuards(doc, safeChanges, subject);
}
```

This is **design-oriented pseudocode**, not a standalone runnable endpoint: `verifySession`, `loadPrincipalAndTenantRoles`, `validateEditableFields`, and `updateWithConcurrencyAndPolicyGuards` must be implemented in the actual application. The list of editable fields must not include `ownerId`, `tenantId`, roles, or security attributes simply because the client sent them in JSON (**mass assignment**).

A single permission check before writing is insufficient if concurrent changes can occur: for example, an administrator revokes permissions, or a document is locked or changes state between read and update. For sensitive operations, use transactions, record locking/versioning, or conditional DB updates to protect preconditions that must remain true at write time (**TOCTOU – time of check to time of use**). Requirements for immediate permission revocation need designs that re-read or enforce permissions at commit time.

## 6. Enforcement Architecture and Policy Management

A large system should clearly separate responsibilities:

| Component | Role | Example |
| --- | --- | --- |
| **PEP – Policy Enforcement Point** | Intercepts actions, requests permission decisions, and enforces the result | Middleware/controller, service method, data access layer |
| **PDP – Policy Decision Point** | Evaluates policies and returns a decision | `authorize` function or dedicated policy service |
| **PIP – Policy Information Point** | Provides trusted attributes for decisions | Tenant role store, document status, owner/ACL |
| **PAP – Policy Administration Point** | Where policies are defined, reviewed, published, and versioned | Policy configurations with review, testing, and change history |

```mermaid
sequenceDiagram
    participant C as Client
    participant PEP as API / PEP
    participant PIP as DB / PIP
    participant PDP as Policy / PDP
    C->>PEP: Request action on resource
    PEP->>PEP: Authenticate subject
    PEP->>PIP: Load role, tenant, resource, status
    PIP-->>PEP: Verified attributes
    PEP->>PDP: subject, action, resource, context
    PDP-->>PEP: PERMIT / DENY + internal reason
    alt PERMIT
        PEP->>PIP: Execute operation with safe constraints
        PEP-->>C: Permitted result
    else DENY
        PEP-->>C: 403 / 404 per policy
    end
```

Implementation notes:

- **Place checks at non-bypassable points:** An API gateway can block coarse-grained permissions, but services that understand objects and business rules must still perform fine-grained checks. The same applies to GraphQL resolvers, bulk exports, background workers, scheduled jobs, and service-to-service APIs.
- **Standardize permission names:** Use business-meaningful action names like `invoice:approve` rather than relying solely on HTTP verbs. `GET /report/export` can still be a sensitive operation.
- **Return minimal data:** Authorization to read a resource does not mean authorization to read all fields; fields or list scopes may need to be filtered directly in queries. List permissions and detail view permissions must be consistent.
- **Policies must have owners and versions:** All changes to roles, permission mappings, or ABAC rules should be reviewed, regression tested, and have a rollback plan. Handle conflicts consistently; if deny rules take precedence, document this clearly.
- **Data and caches must be fresh:** When leaving a tenant, having permissions revoked, or changing an ACL or state, cache policies need appropriate TTL/invalidation aligned with security requirements. JWTs containing long-lived roles can retain stale information.
- **Fail safely:** PIP/PDP errors or missing data must not automatically become `PERMIT`. Ensure timeouts are bounded and handle cases where the policy service is unavailable.

### Authorization Decision Audit Logs

Logs are useful for investigating anomalous behavior, supporting compliance, and analyzing policy errors. An audit record can include: timestamp, `requestId`, `subjectId`, `tenantId`, action, resource type/ID, `PERMIT`/`DENY` outcome, reason code, policy version, and caller source. For write operations, correlate the authorization decision with the **execution outcome** to avoid mistakenly treating `PERMIT` as meaning the transaction succeeded.

Avoid logging raw access tokens, passwords, sensitive content, or full request bodies. Only authorized personnel should be able to read logs; maintain appropriate retention, traceability, and tamper-resistance policies. Do not return overly detailed internal reasons such as "document belongs to tenant B" to the client if doing so could leak information; detailed reason codes are for internal logs.

## 7. Frequently Exploited Authorization Bugs

| Scenario | What went wrong? | Prevention |
| --- | --- | --- |
| **IDOR/BOLA**: changing an ID in the URL to read another record | Only checked login, lacked per-object check | Tenant scoping + owner/ACL/attribute check for every record |
| **Broken Function Level Authorization**: `viewer` calls an admin-only API | UI hid the button, but endpoint did not check action | Server-side PEP, action-based policy, and scoped roles |
| **Cross-tenant access**: admin A views B's data | Role or query was not bound to tenant | Verify membership and resource's tenant ID; isolate queries |
| **Mass assignment**: client sends new `ownerId`/`role` | Trusted security fields in request body | Allowlist updatable fields; separate permission-transfer operations |
| **Stale permission**: user with revoked permission can still act | Trusted stale claims/cache | Appropriate permission refresh policies and lifetimes |
| **TOCTOU**: authorized at read, lost permission before write | Did not protect conditions at commit | Conditional update/transaction, re-check when necessary |
| **Confused deputy**: a broad-privilege service acts on behalf of the wrong user | Did not carry the source request's subject/tenant/action | Constrain delegation scope, pass trusted context, control service-to-service calls |

The system must also control **defaults in new configurations**: adding a new endpoint, action, or role without updating policies must result in denial rather than opening access to all authenticated users.

## 8. Systematic Authorization Testing

Testing must verify **both permitted and denied cases**. For the document policy in section 5, you can start with the following table:

| Subject and context | Resource | Action | Expected |
| --- | --- | --- | --- |
| `viewer` tenant A | `visibility=tenant` document in A | `read` | `PERMIT` |
| `viewer` tenant A | Another user's `private` document, not shared | `read` | `DENY` |
| `viewer` tenant A explicitly shared | `private` document in A | `read` | `PERMIT` |
| `editor` tenant A, owner | `active` document in A | `update` | `PERMIT` |
| `editor` tenant A, not owner | Another user's `active` document in A | `update` | `DENY` |
| `admin` tenant A | `active` document in A | `delete` | `PERMIT` |
| `admin` tenant A | Tenant B document | `read`/`delete` | `DENY` |
| `admin` tenant A | `locked` document in A | `update`/`delete` | `DENY` |
| Authenticated user, not a member of A | Document in A | `read` | `DENY` |
| No authenticated session | Document in A | `read` | `DENY` (`401` at API) |

Beyond the basic table, test these additional dimensions:

1. **Horizontal access:** Create two users with the same role; sequentially swap `documentId`, `ownerId`, IDs in payload, IDs via query parameters, and nested IDs in GraphQL to verify they cannot read/edit each other's objects.
2. **Function-level privilege escalation:** Use a `viewer` to directly call update/delete, export, approve, and admin endpoints; change HTTP methods and call internal service APIs directly if present.
3. **Tenant switching:** A user belonging to A and B with different roles; test a non-member tenant, a record ID mismatching the tenant in the URL, and list queries with client-supplied filters.
4. **Revocation and concurrency:** Change roles, revoke ACLs, or lock documents between two requests or mid-update; verify when revocation takes effect as designed.
5. **Deny by default:** Unrecognized actions, missing membership, PIP errors, nonexistent resources, and non-matching policies must all never yield `PERMIT`.
6. **Property-based testing:** For every object belonging to tenant B, a subject with permissions only in tenant A must always be denied, regardless of the ID or role in A. This is a stronger invariant than testing only a few fixed IDs.

Combine unit tests for the decision function, integration tests at the API/DB layer, and end-to-end tests for business flows. Testing only in the UI will not catch endpoints missing checks. When policies change, update the expected permission matrix together with business review to avoid turning tests into validation of an erroneous permission grant.

## 9. Practice Exercise

A record management platform has two tenants, `North` and `South`:

- Lan is an `admin` of `North` and a `viewer` of `South`.
- Minh is an `editor` of `South` and owns `doc-S1`; `doc-S1` is `locked`.
- `doc-S2` belongs to `South`, is `active` and `private`, is owned by Huy, and is not shared with Lan.

Predict the decision for four requests under the policy in section 5: (a) Lan reads `doc-S2` in the `South` context; (b) Lan deletes `doc-S2` in the `South` context; (c) Minh updates `doc-S1`; (d) Lan calls the `North` tenant API passing the ID of `doc-S2`.

**Reference Answers:**

- (a) `DENY`: in `South`, Lan is only a `viewer`; the document is private to someone else and not shared.
- (b) `DENY`: `viewer` permission in `South` does not allow deletion; `admin` in `North` does not apply.
- (c) `DENY`: the document is locked even though Minh is an `editor` and owner.
- (d) `DENY`: `doc-S2.tenantId` is not `North`; if the query is scoped by tenant, the API can return `404` right at the object-loading step.

## 10. System Design Takeaways

Authorization is a **conditional decision for each action on each resource**, enforced on the server. Identity authentication is an input condition, not proof that all permissions are valid. A resilient mechanism combines scoped roles, business attributes, object-level relationships, and tenant boundaries; denies by default; maintains controlled policies; records decisions; and tests forbidden access cases as well. When evaluating an endpoint, always ask: **who**, **doing what**, **to which record**, **in what tenant and context**, and **where is that decision enforced**?
