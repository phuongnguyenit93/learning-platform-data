# Who Is Allowed to Do What?

> **Chapter: What Is Authorization?**  
> Foundational topic: determining **which subject** is allowed to perform **which action** on **which resource**, in **which context**.

An application can know exactly who is logged in and still leak data if it fails to check what that user is **allowed to do**. For example, an employee with a valid account is not automatically allowed to view payroll for every department; an administrator of one company is not automatically allowed to modify another company's data on the same platform.

**Authorization (access control / permission granting)** is the process of making and enforcing a decision to allow or deny an action on a specific resource. The central question is:

> **Who** wants to **do what**, **on which object**, **under which conditions** — and **does the system allow it**?

After this lesson, learners will be able to:

- Distinguish **authentication** (verifying identity) from **authorization** (deciding access permissions).
- Describe an access request using four components: **subject, action, resource, context**.
- Read and design **RBAC**, **ABAC**, **object-level**, and **tenant** permission rules.
- Place permission checks on the server side, identify cross-object/cross-tenant access bugs, and know how to test and audit authorization decisions.

## 1. Authentication Answers "Who Are You?"; Authorization Answers "What Are You Allowed to Do?"

| Aspect | Authentication | Authorization |
|---|---|---|
| Question | Who is this request from? | Is this subject allowed to perform this action? |
| Common evidence | Login session, password, MFA, verified access token | Roles, permissions, ownership relations, tenant membership, resource state, policy |
| Result | Identity established or not | `ALLOW` or `DENY` for a specific access request |
| Example | A valid token indicates this is user `u17` | Is `u17` allowed to edit document `d42` in tenant `t1`? |

Typically, a system performs **authentication first, authorization second**. However, a successful login does **not** mean having permission to access every API, every record, or every operation. A valid token is only one input to the authorization decision; information such as membership, account status, or ownership can change after the token was issued.

In HTTP APIs, a common convention is:

- **`401 Unauthorized`**: there is no valid identity for the request (for example, missing or invalid token).
- **`403 Forbidden`**: the subject has been identified, but the policy does not permit the operation.
- **`404 Not Found`**: the resource does not exist within the scope the subject is allowed to query; this can also be chosen intentionally to avoid disclosing the existence of resources in another tenant.

Response codes must follow the API contract and the system's anti-information-disclosure policy; differences between error codes should not leak sensitive data.

## 2. Four Components of an Authorization Decision

A useful representation is:

```text
decision = policy(subject, action, resource, context)
decision ∈ {ALLOW, DENY}
```

| Component | Meaning | Example in a document management app |
|---|---|---|
| **Subject** | The user or service requesting the action; has a trusted identity and attributes | `u17`, currently an `editor` of tenant `t1` |
| **Action** | A business-meaningful operation, not just an HTTP method name | `document.read`, `document.update`, `document.delete` |
| **Resource** | The specific object to be accessed, including its identity, owner, and scope | Document `d42`, belonging to `t1`, created by `u17` |
| **Context** | Conditions affecting permission at request time | Active membership, unlocked document, time, approval state |

For example, the request "`u17` edits `d42`" is still **not enough** to grant access. We need to know whether `u17` belongs to the tenant containing the document, what their role is, whether they own the document, and whether the document is locked.

A policy often combines multiple conditions:

```text
ALLOW when:
  identity is authenticated
  AND tenant membership is active
  AND resource belongs to the right tenant
  AND role/object relationship permits the action
  AND all context conditions are satisfied
Otherwise: DENY
```

**Deny by default** means that when required data is missing, no matching authorization rule exists, or the policy cannot be evaluated reliably, the system does not implicitly infer permission.

## 3. A Running Scenario: A Multi-Tenant Document Application

Suppose a platform serves two organizations, `Acme` (tenant `t1`) and `Beta` (tenant `t2`). Each organization manages its own documents. A user can be a member of one or more tenants; **the same person's role can differ across tenants**.

Within each tenant there are three roles:

- **`viewer`**: reads documents in the tenant.
- **`editor`**: reads documents; edits only unlocked documents that they own.
- **`admin`**: reads all documents in the tenant; edits and deletes unlocked documents.

These rules apply simultaneously: **the subject must be a valid active member**, **the document must belong to the right tenant**, and **the account must not be suspended**. Even an `admin` of `t1` has no privileges in `t2` merely because they are an administrator in `t1`.

| Request in the target tenant | Read | Edit | Delete |
|---|:---:|:---:|:---:|
| `viewer`, valid member | Yes | No | No |
| `editor`, someone else's document | Yes | No | No |
| `editor`, own document, unlocked | Yes | Yes | No |
| `admin`, unlocked document | Yes | Yes | Yes |
| `admin`, locked document | Yes | No | No |
| Not a member of the document's tenant | No | No | No |
| Suspended account or inactive membership | No | No | No |

The matrix above represents **business rules expressed as access permissions**. When designing a real system, other distinct actions such as `document.share`, `document.publish`, or `membership.changeRole` also need their own rules; they should not be lumped into a generic "edit" permission.

### Authorization Models Being Combined

| Model | Decision primarily based on | Best suited when | Key consideration |
|---|---|---|---|
| **RBAC** — Role-Based Access Control | Which permissions a role has (`viewer`, `editor`, `admin`) | The system has relatively stable responsibility groups | Roles alone cannot express "may only edit own documents" |
| **ABAC** — Attribute-Based Access Control | Attributes of the subject, resource, and context | Permissions depend on owner, status, time, organizational unit, etc. | Requires trusted attribute sources and testing of combined conditions |
| **Object-level permissions** (object-level ACL / relationship) | What permission a subject has on a **specific object** | Sharing a single document with a specific person or group | Must check the exact `resourceId`, not just resource-type permission |
| **Tenant scope** | Whether the subject belongs to the organizational scope containing the resource | Multi-organization SaaS applications | An `admin` in one tenant does not automatically become an `admin` in another |

For example, a system might use **RBAC** to grant `editor` the `document.update` permission, **ABAC** to require `ownerId == user.id` and `locked == false`, and then check **tenant** scope to prevent cross-organization access. If per-document sharing is supported, add a relation such as `canRead(documentId, userId)` or an ACL to the policy. In larger systems, this relationship-based model is also commonly called **ReBAC (Relationship-Based Access Control)**.

No single model solves every problem out of the box. What matters is that the model expresses the **true business permissions** and is enforced on every access path to the data.

## 4. Permission Decisions Must Be Enforced on the Server

Hiding the **Delete** button in the UI helps users understand their permissions, but it does not stop them from sending `DELETE /documents/d42` directly. Access control rules must exist in the **backend/API**, before returning data or causing any state-changing side effect.

```mermaid
flowchart TD
    A[Client sends request] --> B{Authenticated?}
    B -- No --> C[401]
    B -- Yes --> D[Load membership and resource by tenant]
    D --> E{Exists within allowed lookup scope?}
    E -- No --> F[404]
    E -- Yes --> G{Policy allows?}
    G -- No --> H[403]
    G -- Yes --> I[Perform operation with protective guards]
```

The **PEP (Policy Enforcement Point)** intercepts and enforces the decision, typically in a controller, service, or data access layer. The **PDP (Policy Decision Point)** evaluates the policy and returns `ALLOW`/`DENY`, for example a `can(...)` function or a centralized policy service. Separating these two responsibilities promotes policy reuse and reduces cases where each API implements checks inconsistently; the policy still must be invoked at every appropriate enforcement point.

### Policy Example in TypeScript

The following snippet illustrates **one** policy from the scenario above. `User`, `Membership`, and `Document` must be loaded from the authenticated session and trusted server data, never taking `role`, `ownerId`, or `locked` directly from the request body.

```ts
type Action = "document.read" | "document.update" | "document.delete";
type Role = "viewer" | "editor" | "admin";

type User = { id: string; suspended: boolean };
type Membership = { tenantId: string; role: Role; active: boolean };
type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  locked: boolean;
};

function can(
  user: User,
  membership: Membership | null,
  action: Action,
  document: Document
): boolean {
  // Common blocking conditions are always evaluated first.
  if (user.suspended || !membership?.active) return false;
  if (membership.tenantId !== document.tenantId) return false;

  if (action === "document.read") return true;

  // Locked documents cannot be updated or deleted.
  if (document.locked) return false;

  if (action === "document.update") {
    return (
      membership.role === "admin" ||
      (membership.role === "editor" && document.ownerId === user.id)
    );
  }

  if (action === "document.delete") {
    return membership.role === "admin";
  }

  return false; // Deny if no policy grants access.
}
```

Notably, `can` takes a **specific document**, because two documents in the same tenant can still yield different decisions. Checking `role === "editor"` while ignoring `ownerId` would inadvertently allow an editor to edit every colleague's documents.

### Wiring the Policy into an Endpoint

The pseudocode below shows the server-side check order (repository functions are simplified to focus on the authorization flow):

```ts
async function handleUpdateDocument(request: Request) {
  const user = request.authenticatedUser; // Provided by authentication middleware.
  if (!user) return response(401);

  const { tenantId, documentId } = request.params;
  const membership = await memberships.findActive(user.id, tenantId);
  const document = await documents.findWithinTenant(documentId, tenantId);

  // Do not let cross-tenant requests disclose whether an object exists.
  if (!membership || !document) return response(404);
  if (!can(user, membership, "document.update", document)) {
    return response(403);
  }

  const title = validateTitle(request.body.title); // Extract only allowed editable fields.
  const updated = await documents.updateTitleWithPolicyGuard({
    documentId, tenantId, userId: user.id, title
  });

  // Guard re-checks conditions during the write: document/membership may have changed.
  return updated ? response(204) : response(409);
}
```

`updateTitleWithPolicyGuard` is a descriptive name for a data-store operation that **must protect itself**: re-checking membership, tenant, ownership, role, and lock status inside the same update operation/transaction. Checking permission before a write command is insufficient if state can change between the check and the write (*time-of-check to time-of-use*, TOCTOU bug).

Here is an example of enforcing the critical parts directly inside a parameterized SQL statement (table and column names simplified):

```sql
UPDATE documents AS d
SET title = :new_title
FROM tenant_memberships AS m, users AS u
WHERE d.id = :document_id
  AND d.tenant_id = :tenant_id
  AND d.locked = FALSE
  AND m.tenant_id = d.tenant_id
  AND m.user_id = :authenticated_user_id
  AND m.active = TRUE
  AND u.id = m.user_id
  AND u.suspended = FALSE
  AND (
    m.role = 'admin'
    OR (m.role = 'editor' AND d.owner_id = m.user_id)
  )
RETURNING d.id;
```

The parameters `:authenticated_user_id` and `:tenant_id` must be bound via **query parameters** after authentication and the corresponding membership check; never concatenate SQL strings from input. The statement updates no rows if the conditions are no longer true at write time. An updated row count of `0` can have multiple causes (non-existent, insufficient permission, locked document); the API should choose an error response consistent with its information-disclosure policy.

## 5. Common Mistakes When Answering "Who Is Allowed to Do What?"

### Mistake 1: Checking Only Login, Ignoring Object-Level Permissions (BOLA/IDOR)

```http
GET /api/documents/d42
Authorization: Bearer <valid-token-of-u18>
```

If `u18` guesses or knows `d42` but has no permission on that document, the API must deny the request. Simply swapping `d42` for someone else's ID to view or modify content is a classic sign of **Broken Object Level Authorization (BOLA)**, often referred to as **Insecure Direct Object Reference (IDOR)**. Hard-to-guess UUIDs do not replace permission checks either.

### Mistake 2: Trusting Client-Supplied `tenantId`, `role`, or `ownerId`

```json
{
  "tenantId": "t2",
  "role": "admin",
  "ownerId": "u18",
  "title": "Edited version"
}
```

Clients may **request** a tenant in a URL or UI selector, but the server must verify the caller's membership in that tenant. Roles and owners must be established from a trusted system. Never allow a request body to arbitrarily overwrite `tenantId`, `role`, `ownerId`, or admin flags (*mass assignment*).

### Mistake 3: Having Permission on the Resource Type, Not the Specific Record

A generic `document.update` permission is not enough. An `editor` may only edit documents **they own** under the example policy. Every read/write query must bind to the actual record and check tenant, owner, and state conditions. Checking only "is editor" in middleware easily leads to *horizontal privilege escalation*.

### Mistake 4: Forgetting Tenant Scope or Secondary APIs

An administrator of `t1` calling `/tenants/t2/documents/d99` must be denied even though they hold `admin` in `t1`. The same rule applies to exports, search, file downloads, background jobs, WebSockets, GraphQL, internal APIs, and bulk-operation endpoints. Missing a check on even one endpoint can leak an entire tenant's data.

### Mistake 5: Relying on the UI or Stale Permission Caches

Hiding UI buttons, restricting mobile screens, or having a gateway validate tokens does not guarantee individual resource security. A user's permissions may be revoked while a token or cache entry is still valid. For sensitive operations, you need expiration/re-validation strategies, session invalidation where appropriate, and caches that never serve data to the wrong subject or tenant.

## 6. Designing Maintainable and Auditable Policies

An effective policy must be both **correct** and **traceable** when changed or during an incident:

1. **Name actions after business operations**: such as `document.read`, `document.update`, `document.delete`, `membership.invite`. Do not implicitly assume `GET/POST/PATCH/DELETE` always map one-to-one to a permission type.
2. **Define clear scopes**: which tenant each role belongs to, which permissions apply tenant-wide, and which require object-level or field-level checks.
3. **Apply the principle of least privilege**: grant only the permissions needed to perform the job; have review and revocation workflows.
4. **Centralize policy logic where sensible**: define a shared `can(...)` / policy service entry point and ensure all data-access paths call it or enforce equivalent policy logic. Avoid diverging copies across controllers.
5. **Manage changes**: version policies, review role changes, run regression tests, and plan for in-flight data/sessions under older policies.
6. **Keep selective audit logs**: record permission changes, sensitive operations, and notable denials with investigative trails, without logging tokens, passwords, or sensitive document contents.

Example of an audit log record:

```json
{
  "time": "2026-11-28T10:00:00Z",
  "actorId": "u17",
  "tenantId": "t1",
  "action": "document.update",
  "resourceType": "document",
  "resourceId": "d42",
  "decision": "DENY",
  "reasonCode": "DOCUMENT_LOCKED",
  "policyVersion": "v3",
  "requestId": "req-7f2"
}
```

`reasonCode` helps operations diagnose failures, though messages returned to the client need not reveal the same level of detail. Logs require read-access controls, retention limits, and appropriate handling of personal data.

## 7. Testing Authorization: Test Both Allowed and Denied Cases

Pure policy unit tests verify `can(...)`; integration/API tests verify that endpoints **actually invoke the policy**, fetch trusted attributes, and restrict data queries. You also need to test lists, search, exports, and background jobs that can return equivalent data.

| Test scenario | Action | Expected outcome |
|---|---|---|
| Unauthenticated | Read `d42` | Authentication rejected (`401`) |
| Valid `viewer` of `t1` | Read `t1` document | Allowed |
| Valid `viewer` of `t1` | Edit `t1` document | Denied |
| `editor` of `t1`, owner, document unlocked | Edit `t1` document | Allowed |
| `editor` of `t1`, not owner | Edit `t1` document | Denied |
| `editor` of `t1`, owner, document locked | Edit `t1` document | Denied |
| `admin` of `t1` | Read/delete `t2` document | Denied, no `t2` data disclosed |
| Suspended account or revoked membership | Read or edit document | Denied |
| Client modifies `role`, `ownerId`, or `tenantId` in body | Edit document | Cannot escalate privileges; server ignores/rejects disallowed fields |
| Permission or lock state changes right before write | Edit document | Final write does not bypass guard conditions |

In particular, create **two independent users and two independent tenants**, and test by swapping IDs across requests. This is a practical way to catch BOLA/IDOR and mis-scoped data filtering bugs. Test both **vertical privilege escalation** (for example, a viewer calling an admin API) and **horizontal privilege escalation** (an editor modifying another editor's document).

## 8. Practice Exercises

Keep the example policy unchanged. Decide `ALLOW` or `DENY` for each case yourself before checking the answers:

1. `u17` is an `editor` in `t1` and owns unlocked document `d42`. `u17` sends a request to update `d42`'s title.
2. `u17` is an `editor` in `t1` and owns `d42`, but the document was just locked by an approval workflow.
3. `u18` is an `admin` in `t2`, holds a valid token, and knows the ID of a document belonging to `t1`. `u18` wants to read that document.
4. `u19` is a `viewer` in `t1`, sends a body containing `role: "admin"`, and calls the API to delete an unlocked `t1` document.
5. `u20` used to be an `admin` in `t1`, but their membership was revoked while their login token has not yet expired.

**Answers and rationale:** (1) `ALLOW` because tenant, role, owner, and status match; (2) `DENY` because the `locked` context changed; (3) `DENY` because there is no cross-tenant permission; (4) `DENY` because self-asserted roles are untrusted and the actual role is `viewer`; (5) `DENY` because current membership is no longer active.

### Self-Check Questions

**Is a valid JWT enough to return data?** No. You must check permissions for the action, record, tenant, and current conditions.

**Can one person be an `admin` in tenant A and a `viewer` in tenant B?** Yes. A role is an attribute of the **tenant membership relationship**, not necessarily a global account attribute.

**Why must permissions be re-checked when writing data?** Because membership, ownership, or resource state can change after the initial check; the final operation must obey the currently effective policy.

**Key takeaway:** Every access request must be decided over **subject + action + specific resource + context**, under a **deny-by-default** policy, enforced on the server, and tested including intentional privilege-escalation attempts.
