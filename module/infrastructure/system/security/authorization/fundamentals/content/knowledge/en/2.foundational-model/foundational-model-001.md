# Subject — The Subject in Authorization Decisions

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, every access-control decision begins with the question: **who or what entity is requesting to perform an action?** That entity is called the **subject**. Understanding the subject accurately helps distinguish authentication from authorization, while enabling the design of safe RBAC, ABAC, object-level permission, and tenant-boundary policies.

## 1. What Is a Subject?

A **subject** is the entity whose permissions the system evaluates when processing an access request. A subject may be a user, a service account, a process, or a delegated entity. A subject is not necessarily a human directly clicking a button in the UI.

An authorization request is typically modeled using four components:

```text
Decision = evaluate(subject, action, resource, context)
```

| Component | Question | Example |
| --- | --- | --- |
| **Subject** | Who is requesting access? | User `usr_42`, service `svc_export` |
| **Action** | What do they want to do? | `document:read`, `document:update`, `invoice:approve` |
| **Resource** | On which object? | Document `doc_17` belonging to tenant `org_a` |
| **Context** | Which conditions are relevant? | Active tenant, timestamp, environment, risk level |

For example: user `usr_42` wants to edit document `doc_17`. The authorization question is not merely “is `usr_42` logged in?”, but “is this subject allowed to **edit that specific document**, within the **corresponding tenant**, in its **current state**?”.

> **Principle:** A valid identity does not automatically grant access. Authentication verifies identity; authorization decides whether that identity may perform a specific action on a specific resource.

## 2. Distinguishing Subject from Easily Confused Concepts

| Concept | Meaning | Relationship to Subject |
| --- | --- | --- |
| **Identity** | Identifier of an entity, such as `usr_42` | A piece of data used to identify the subject |
| **Principal** | An identity authenticated by the system within a security context | Usually the trusted input used to construct the subject; the term may be used almost synonymously with subject depending on the platform |
| **Session / token** | Authentication proof or session for an access attempt | Carries/represents the identity and certain claims; does not by itself define all effective permissions |
| **Role** | A set of permissions assigned by policy, e.g., `editor` | An **attribute or relationship** of the subject, typically scoped to a tenant/project |
| **Owner** | A subject that has an ownership relationship with a resource | Meaningful only when evaluated together with a resource; not synonymous with every subject |
| **Actor** | The entity actually sending/executing the operation, especially in delegation scenarios | May differ from the subject whose permissions apply; both should be recorded clearly |

Suppose Alice has successfully logged in and has the `editor` role in tenant A. The system **must still** check whether Alice is allowed to edit `doc_17`: whether the document belongs to tenant A, whether Alice is the owner, and whether the document is locked. Checking only `loggedIn === true` or `role === 'editor'` is not sufficient.

**Note on identifiers:** The `sub` claim in a JWT typically identifies a subject within the scope of the token issuer (`iss`). When using multiple identity providers, you must map the `(issuer, subjectId)` pair to an internal identifier; do not assume two tokens with the same `sub` string represent the same person.

## 3. Common Types of Subjects

| Subject Type | Example | Points to Verify |
| --- | --- | --- |
| **User** | Employee, customer, tenant administrator | Account is still active, membership status, roles, and object-level permissions |
| **Service / workload** | Report-export worker, integration API | Machine identity, least-privilege scopes, allowed tenants |
| **Delegated subject** | A service acting on behalf of a user | Who granted permission, delegated scopes, expiration, executing actor |
| **Anonymous / guest** | Unauthenticated visitor viewing public pages | Allowed only if explicitly permitted by policy; deny protected resources by default |

A service account should not implicitly inherit the permissions of the administrator who deployed the service. Similarly, when a system supports “impersonation” or support staff acting on a customer's behalf, it must identify and verify **who is acting** and **on whose behalf they are acting**. These are two separate pieces of information used for authorization decisions and auditing, and should not be collapsed into a single ID that loses the audit trail.

## 4. What Data Should a Subject Contain?

There is no single mandatory subject structure for every system. A model typically needs the following groups of information:

1. **Stable identifier:** `subjectId`, `kind` (user/service), and identity-provider mapping information if needed.
2. **Validity state:** whether the account is active, locked/revoked, and whether the session satisfies additional authentication requirements.
3. **Scoped membership relationships:** which tenants, groups, or projects the subject belongs to; whether those relationships are active or expired.
4. **Policy-relevant attributes:** role, department, clearance level, account type, or other verified attributes.
5. **Delegation information:** actor, represented entity, delegated permissions, time bounds, and granting source when delegation is present.

Example illustrating a user belonging to **two tenants with two different roles**:

```json
{
  "kind": "user",
  "id": "usr_42",
  "memberships": [
    { "tenantId": "org_a", "role": "editor", "active": true },
    { "tenantId": "org_b", "role": "viewer", "active": true }
  ]
}
```

You cannot conclude that `usr_42` is an `editor` across all tenants. A role may only be valid in `org_a`; the same person may be read-only in `org_b` and have no permissions at all in `org_c`.

### Origin and Trustworthiness of Attributes

- **Trustworthy after verification:** identity attached to the request by authentication middleware after validating token signature, issuer, audience, expiration, and related constraints; membership/role state fetched from a server-managed source.
- **Not automatically trustworthy:** `userId`, `role`, `tenantId`, `isAdmin` sent by the client in JSON, query strings, or arbitrary headers. A client may propose which tenant it wants to work in, but the server must verify permissions within that tenant.
- **Data can become stale:** a role claim inside a token may still have a valid signature even after the role was revoked. For sensitive permissions, use update/revocation mechanisms, short-lived sessions, or authoritative lookups of effective relationships.

Minimize data inside the subject: load only the attributes needed for the current decision; avoid placing unrelated sensitive data into tokens, logs, or policies.

## 5. Where Does Subject Enter the Processing Flow?

```mermaid
flowchart TD
    A[Client sends request] --> B[Authenticate at server]
    B -->|Invalid| X[401 Unauthorized]
    B -->|Valid| C[Resolve principal]
    C --> D[Load trusted attributes and memberships]
    D --> E[Build subject for request]
    E --> F[Load resource from server data source]
    F --> G{Evaluate policy: subject, action, resource, context}
    G -->|Deny| H[403 Forbidden or resource-hiding response]
    G -->|Allow| I[Execute operation]
    H --> J[Record decision for audit]
    I --> J
```

In practice, some systems populate the subject from verified claims, while others query a database or authorization service. The core principle is that **the enforcement point is on the server** and authorization checks run against the actual retrieved resource right before the protected operation. Hiding an “Edit” button in the UI only improves user experience; it does not replace API-level checks.

Distinguishing HTTP results: `401` typically indicates missing or invalid authentication credentials; `403` indicates the caller is authenticated but lacks sufficient permissions. For resources whose existence must not be disclosed, a system may intentionally return `404` under a consistent policy.

## 6. How Subject Is Used in RBAC, ABAC, and Object-Level Permissions

### RBAC — Permissions from the Subject's Roles

In **Role-Based Access Control**, a subject can be assigned roles such as `viewer`, `editor`, or `tenant_admin`. Policies map roles to allowed actions. In multi-tenant systems, role assignments typically take the form:

```text
(subjectId, tenantId, role)
```

For example, `editor` can create and edit certain documents in tenant A; `viewer` is read-only. You must check the role **within the document's tenant**, rather than picking any arbitrary role held by the subject.

### ABAC — Permissions from Subject Attributes and Other Factors

In **Attribute-Based Access Control**, decisions can depend on attributes of the subject, resource, and context:

```text
allow read when
    subject.department == resource.department
    and subject.clearance >= resource.requiredClearance
    and subject.membership(resource.tenantId).active
```

Here, `department` and `clearance` must be issued and managed by an authoritative source; client-asserted values do not grant permissions. Context—such as requiring multi-factor authentication for sensitive operations—must likewise be evaluated by the server.

### Object-Level Permissions — What Relationship Does the Subject Have with the Resource?

Even when two people are both `editor` in a tenant, policy may state that only the **document creator** or shared collaborators may edit that document. In that case, the system must verify `document.ownerId === subject.id` or a server-stored sharing relationship. This is why a subject does not have a single fixed set of permissions applicable to every resource.

## 7. End-to-End Example: Editing a Document in a Multi-Tenant SaaS

Suppose a document management system has the following rules:

- The subject must be an **authenticated user** with an active membership in the document's tenant.
- `tenant_admin` may edit any **non-archived** document in their own tenant.
- `editor` may edit only documents **they own** that are not archived.
- `viewer` has no edit permission; `archived` documents cannot be edited by anyone through this action.
- Deny if no condition matches; service accounts require a separate policy if the product allows automated document editing.

### Scenario Table

| Subject | Resource / Context | Result | Why? |
| --- | --- | --- | --- |
| `usr_42`, `editor` at `org_a` | Document in `org_a`, owner `usr_42`, not archived | **Allow** | Active membership and is the owner |
| `usr_42`, `editor` at `org_a` | Document in `org_a`, owner `usr_99` | **Deny** | `editor` role does not allow editing others' documents |
| `usr_42`, `viewer` at `org_b` | Document in `org_b` | **Deny** | `viewer` is not allowed to edit |
| `usr_42`, `editor` at `org_a` | Document in `org_c` | **Deny** | No membership in `org_c` |
| `usr_77`, `tenant_admin` at `org_a` | Archived document in `org_a` | **Deny** | Document state rule applies even to admins |

### Pure Policy Implementation in TypeScript

The function below receives a **subject built by the server from trusted data**, together with a resource loaded from the database. It does not validate tokens itself or trust client-supplied data.

```ts
type Role = "viewer" | "editor" | "tenant_admin";

type Membership = {
  tenantId: string;
  role: Role;
  active: boolean;
};

type UserSubject = {
  kind: "user";
  id: string;
  memberships: readonly Membership[];
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  archived: boolean;
};

type Decision =
  | { allow: true; reason: "tenant_admin" | "owner_editor" }
  | {
      allow: false;
      reason: "archived" | "no_membership" | "insufficient_permission";
    };

function canUpdateDocument(subject: UserSubject, doc: Document): Decision {
  if (doc.archived) return { allow: false, reason: "archived" };

  // Get the role in the document's own tenant, not a global role.
  const membership = subject.memberships.find(
    (m) => m.tenantId === doc.tenantId && m.active
  );
  if (!membership) return { allow: false, reason: "no_membership" };

  if (membership.role === "tenant_admin") {
    return { allow: true, reason: "tenant_admin" };
  }
  if (membership.role === "editor" && doc.ownerId === subject.id) {
    return { allow: true, reason: "owner_editor" };
  }

  return { allow: false, reason: "insufficient_permission" };
}
```

**Example assumption:** each user has at most one active membership per tenant. If the model allows multiple roles, you need explicit permission-merging and deny-handling rules; do not arbitrarily pick the first role. For service subjects, define service-specific permissions and scopes rather than forcing them into `UserSubject`.

In the API layer, the processing order should be: authenticate request → build subject from server-side principal/memberships → look up document by ID → run `canUpdateDocument` → update only when `allow` is true. The `ownerId`, `tenantId`, and `archived` fields used for the decision must come from server-managed resource data. For operations where permissions or ownership can change concurrently, checks and updates should use appropriate consistency safeguards (such as a database transaction or conditional update) to avoid deciding based on stale state.

## 8. Subject-Related Vulnerabilities

| Unsafe Practice | Consequence | Mitigation |
| --- | --- | --- |
| Taking `subject.id` from `req.body.userId` | Caller swaps ID to act as someone else | Derive principal from server-side authentication |
| Trusting `req.body.role = "tenant_admin"` | Privilege escalation | Look up effective roles/assignments from an authoritative source |
| Checking only “is logged in” | Unauthorized access to others' resources (IDOR/BOLA) | Evaluate subject–action–resource–context for every request |
| Treating tenant-scoped roles as global | Permissions in tenant A used against tenant B | Always bind roles and memberships to the resource's tenant |
| Trusting roles in long-lived tokens after revocation | Continued use of revoked permissions | Apply session/token lifecycles, revocation, and permission refresh suited to sensitivity |
| Letting a service inherit the caller's full permissions | Service holds overly broad privileges | Grant minimal scopes; define actor/delegation explicitly |
| Only hiding buttons in the UI | Direct API calls still succeed | Enforce at API/service level and data access controls |

## 9. Auditing and Testing Subject-Based Decisions

A useful audit record typically includes `actorId` (if different), `subjectId`, `action`, `resourceId`, `tenantId`, timestamp, allow/deny decision, and reason code. Do not log raw tokens, passwords, or unnecessary personal data. When a subject acts on someone else's behalf, record the delegation chain needed for traceability.

To test the policy above, cover at least these cases: unauthenticated subject; missing or inactive membership; `viewer` attempting to edit; `editor` editing someone else's document; `editor` editing their own document; `tenant_admin` in the right tenant; `tenant_admin` from another tenant; `archived` document; client tampering with `userId`/`role` in the payload; permissions revoked after login. In particular, test swapping the **document ID** to another object to detect IDOR/BOLA.

Test cases must not only prove “who is allowed” but also prove **who is definitely denied**. Deny by default when information is missing, the subject is ambiguous, or no policy matches.

## 10. Principles to Remember

**Subject answers “who is requesting access?”; the subject does not by itself decide “what are they allowed to do?”.** Effective permissions emerge when policy combines the subject with action, resource, and context. An authenticated identity is the starting point; a subject's roles, attributes, and relationships must come from a trusted source, carry the right scope, and remain valid.

In multi-tenant systems, always evaluate memberships and roles within the **resource's tenant**. For object-level permissions, verify the relationship between the **subject and the exact resource being accessed**. Enforce decisions on the server, apply least privilege and deny-by-default, and retain an audit trail sufficient to explain every allow/deny decision.