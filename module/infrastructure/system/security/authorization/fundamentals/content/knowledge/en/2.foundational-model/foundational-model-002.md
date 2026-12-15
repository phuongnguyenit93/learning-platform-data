# Principal — The Subject in Authorization Models

## Learning Objectives

After this lesson, learners will be able to:

1. Explain what a **principal** is and distinguish it from an account, identity, role, group, and resource.
2. Identify the principal in an access request from a user, service, or automated task; recognize the boundary between **authentication** and **authorization**.
3. Represent a principal using a stable identifier, subject type, tenant scope, and attributes required by RBAC/ABAC policies.
4. Derive the principal from trustworthy identity evidence, enforce authorization on the server, and preserve context during delegation or impersonation.
5. Design test scenarios to detect cross-tenant access, unauthorized object access, and privilege escalation.

## 1. What Is a Principal?

In an authorization system, a **principal** is **the entity whose access permissions the system is evaluating**. A principal can be a logged-in user, a service account, an automated process, or an unauthenticated (anonymous) entity, depending on system policy.

An authorization request is typically described by four elements:

| Component | Question to Answer | Example |
| --- | --- | --- |
| **Principal** | Who or what is making the request? | User `user-42` |
| **Action** | Which operation do they want to perform? | `invoice.read` |
| **Resource** | Which object do they want to act on? | Invoice `inv-900` |
| **Context** | Which conditions apply to the request? | Active tenant, time, authentication assurance level |

Authorization can be conceptualized as a function:

```text
authorize(principal, action, resource, context)
    -> ALLOW | DENY
```

Example: An logs in successfully and opens invoice `inv-900`. The system already knows **who An is**, yet it must still determine whether An is allowed to **read that specific invoice**. If the invoice belongs to another tenant, successful login alone is not enough to permit access.

> **Core Principle:** Authentication establishes or verifies evidence of a principal's identity; authorization decides whether that principal may perform a specific action on a specific resource within the current context.

## 2. How Does Principal Differ from Related Concepts?

| Concept | Meaning | Relationship to Principal |
| --- | --- | --- |
| **Identity** | Identifying information managed by the system or an identity provider | Provides evidence used to identify the principal |
| **Account** | A record managing a user or service, its state, and settings | Usually mapped to an internal principal |
| **Credential** | Password, key, certificate, token, or authentication factor | Used to prove/verify identity; does not by itself decide all permissions |
| **Principal** | The entity being evaluated for permissions in a request | Input to the authorization decision |
| **Role** | A set of responsibilities/permissions assigned within a scope | An attribute or permission assignment of the principal, not synonymous with principal |
| **Group** | A collection of members used to manage permissions | Can indirectly grant permissions to principals who are members |
| **Resource** | The object affected by the action | The target object the principal requests to access |
| **Session** | Context of a login or working session | Bound to a principal and may carry authentication metadata, expiration, and active tenant |

Suppose Lan belongs to group `finance`, has role `viewer` in tenant A, and has role `admin` in tenant B. **The principal is still Lan**; the roles and scope used to evaluate permissions change by tenant. You must not infer that because Lan is `admin` in B, Lan has administrative permissions in A.

In some literature, *subject* is used nearly synonymously with *principal*. When discussing delegation or acting on someone's behalf, express it explicitly: the **actor** is the entity actually initiating the operation, while the **effective principal** is the entity whose permissions are used to make the decision. These two entities may differ.

## 3. Common Types of Principals

| Type | Example | Authorization Considerations |
| --- | --- | --- |
| **Human principal** | Employee viewing a report | Roles, groups, tenant, object ownership, account status |
| **Service principal** | Billing service calling invoice service | Dedicated service identity, least privilege, allowed API scope |
| **Workload principal** | Background job, container, or serverless function | Identity bound to the workload and its lifecycle; avoid sharing admin keys |
| **Anonymous principal** | Unauthenticated visitor viewing public pages | Permitted only for operations explicitly marked public |
| **Delegated principal** | App calling an API on behalf of a user | Distinguish the user, the acting application, and the delegated scopes |

Common pitfall: a display name `scheduler`, a bot email address, or a `SYSTEM` label does not inherently prove a task's identity. For services, the system must still authenticate via an appropriate mechanism such as workload identity, verified tokens, or mTLS.

**Do not share one “super-privileged” principal** across all jobs. When multiple services use the same administrative account, revoking access, tracing actions, and containing blast radius upon credential compromise all become harder.

## 4. Representing a Principal in an Application

A minimal principal model should clearly separate **identity** from **attributes used for authorization decisions**:

```json
{
  "principalId": "usr_42",
  "principalType": "human",
  "identityProvider": "https://id.example.test",
  "externalSubject": "00u8example",
  "activeTenantId": "tenant-a",
  "rolesInActiveTenant": ["invoice_viewer"],
  "authentication": {
    "method": "oidc",
    "assuranceLevel": "mfa",
    "authenticatedAt": "2026-11-28T08:00:00Z"
  }
}
```

This is an **illustrative internal object** constructed from authentication and server-verified data—not JSON sent by the client and trusted immediately by the server.

### 4.1. Stable Identifier

- Use an immutable internal identifier such as `usr_42` or a normalized identifier pair from the identity provider; do not use mutable display names or email addresses as long-term permission keys.
- With multiple identity providers, `sub` is meaningful only within the namespace of its respective **issuer**. The `(issuer, subject)` pair usually needs to be mapped to a controlled internal principal.
- Separate user ID from tenant ID. One user may belong to multiple tenants; never assume a resource's tenant is the only tenant associated with the user.

### 4.2. Principal Attributes

Beyond principal ID and type, the system may need active tenant, group memberships, roles, delegation scopes, account status, and authentication assurance level. In ABAC (*Attribute-Based Access Control*), attributes like `department` or `employmentStatus` may participate in access rules.

You must determine the **authoritative source** and **freshness** for each attribute. For instance, roles embedded in an access token may persist until token expiration even after a user's permissions have been revoked. Sensitive actions may require re-querying permissions from a current source or applying appropriate revocation mechanisms.

### 4.3. Tenant Scope

`activeTenantId` is the context used for the current request; it does not by itself prove the principal belongs to that tenant. The server must verify membership before using roles or attributes within that tenant. An `X-Tenant-Id` header, a `/tenants/{id}` path segment, or a body field may represent a **client-proposed tenant selection**, but not proof of authorization.

## 5. From Authentication to Authorization Decision

A secure server-side processing flow can be described as follows:

```mermaid
flowchart TD
    A[Receive HTTP request] --> B[Verify credential or token]
    B -->|Invalid or missing| X[401 Unauthorized]
    B -->|Valid| C[Map identity to internal principal]
    C --> D[Check account status and tenant scope]
    D -->|Invalid| Y[403 Forbidden]
    D -->|Valid| E[Load resource from trusted source]
    E --> F[Evaluate principal, action, resource, context]
    F -->|DENY| G[Block access and record appropriate audit]
    F -->|ALLOW| H[Execute action and record appropriate audit]
```

For a JWT access token, verification typically includes validating the signature with a trusted key, allowed algorithms, issuer (`iss`), audience (`aud`), expiration (`exp`), and applicable security constraints. Only then does the system map `sub` to the corresponding principal. Never merely *decode* the payload and treat it as trusted data.

Fields such as `userId`, `role`, or `isAdmin` sent by the client in the request body are not sufficient to build a principal. Clients can modify them. The principal and trusted permissions must be derived or looked up at the server's authentication boundary.

Example of client-supplied data:

```http
GET /api/tenants/tenant-a/invoices/inv-900 HTTP/1.1
Authorization: Bearer <access-token>
X-Tenant-Id: tenant-a
```

The server must identify the subject from the verified token, validate usage of `tenant-a`, and then load `inv-900` to verify the **invoice's actual tenant**. That the client supplied matching path or header values does not prove the invoice belongs to an authorized tenant.

## 6. Principal in RBAC, ABAC, and Object-Level Permissions

Three approaches can work together:

- **RBAC:** Assign roles to a principal within a scope; roles map to allowed actions. For example, role `invoice_viewer` in tenant A permits reading invoices within a defined scope.
- **ABAC:** Make decisions from attributes of the principal, resource, and context. For example, only active employees in the `finance` department may export sensitive reports.
- **Object-level permissions:** Check relationships to a specific resource such as owner, shared recipient, or project member; do not infer permissions across all invoices solely from being logged in.

The following example uses **TypeScript to illustrate server-side authorization checks**. Fields on the principal have been retrieved from an authoritative source; `invoice` has been loaded from the database. Assumed policy: users with role `invoice_viewer` may read invoices in the same tenant; owners may also read their own invoices within the tenant; all other cases are denied.

```ts
type Principal = {
  id: string;
  type: "human" | "service" | "anonymous";
  activeTenantId: string | null;
  rolesInActiveTenant: string[];
};

type Invoice = {
  id: string;
  tenantId: string;
  ownerPrincipalId: string;
};

function canReadInvoice(principal: Principal, invoice: Invoice): boolean {
  // Default policy: deny unless an explicit allow condition is met.
  if (principal.type === "anonymous") return false;
  if (principal.activeTenantId === null) return false;
  if (principal.activeTenantId !== invoice.tenantId) return false;

  const hasViewerRole = principal.rolesInActiveTenant.includes("invoice_viewer");
  const ownsInvoice = invoice.ownerPrincipalId === principal.id;

  return hasViewerRole || ownsInvoice;
}
```

Because **the tenant condition is checked first**, an owner or role holder in tenant A cannot use the `ownsInvoice` or `invoice_viewer` branch to read an invoice belonging to tenant B. However, this snippet is only a policy function; a real system must also verify that `rolesInActiveTenant` comes from valid membership and safely handle data loading, audit logging, and action execution.

Policy example expressed as a table:

| Principal | Active Tenant | Resource | Result | Reason |
| --- | --- | --- | --- | --- |
| `usr_42` with `invoice_viewer` in A | A | Invoice in A | `ALLOW` | Has role in the matching tenant |
| `usr_42` with `invoice_viewer` in A | A | Invoice in B | `DENY` | Tenant mismatch |
| `usr_77` without role, is owner | A | `usr_77`'s invoice in A | `ALLOW` | Policy allows the owner |
| `usr_77` is owner | B | `usr_77`'s invoice in A | `DENY` | Active tenant does not match |
| `anonymous` | None | Internal invoice | `DENY` | No public access permission |

**Note on enforcement order:** Authorization must be enforced as the server processes each operation and each resource; hiding buttons in the UI only helps user experience. For list queries, restrict the record set at the data layer using the appropriate tenant/permission scope rather than filtering only after sending unauthorized records toward the client.

## 7. Principals When Acting on Behalf of Others

In multi-service architectures, record both **who actually makes the call** and **whose permissions are used**.

Example: user `usr_42` authorizes application `analytics-app` to read reports. When the app calls the API on the user's behalf, a context record might contain:

```json
{
  "actorPrincipalId": "service:analytics-app",
  "effectivePrincipalId": "usr_42",
  "delegatedScopes": ["report.read"],
  "activeTenantId": "tenant-a"
}
```

Authorization decisions **must not automatically inherit all permissions of `usr_42`**. Policies must check the user's permissions, the permissions the application is allowed to use, and the delegated scopes; effective permissions are typically constrained to the intersection of these conditions. Specific token exchange, on-behalf-of, or delegation mechanisms depend on the identity system in use.

Distinguish two further scenarios:

- **Delegation:** A principal is granted specific scopes to perform actions on behalf of another principal, with verification and revocation mechanisms.
- **Impersonation:** Support staff temporarily view the system as another user under a controlled workflow. Ensure only specially authorized personnel can do so, with restricted scope and duration, and that audit logs record both the real operator and the impersonated user.

If only `effectivePrincipalId` is logged and `actorPrincipalId` is dropped, logs cannot answer who actually performed the operation. Conversely, checking only the intermediary service's role can introduce a **confused deputy** vulnerability: a broadly privileged service inadvertently performs actions that its calling user is not authorized to perform.

## 8. Common Design Mistakes

| Mistake | Why It Is Dangerous | Remediation |
| --- | --- | --- |
| Trusting `userId` or `role` from client-sent JSON | Attackers self-assert privileged principals | Derive principal from authenticated session/token and server data |
| Treating “logged in” as “authorized” | Skips checks for specific action and resource | Check permissions for every operation and object |
| Applying global roles across all tenants | Privilege escalation into other tenants | Bind roles explicitly to memberships and tenant scopes |
| Using email or display name as permission keys | Values can change, collide, or be recycled | Use stable IDs, namespaced when necessary |
| Using unverified tokens or skipping audience checks | Accepts untrusted claims or tokens issued for other systems | Validate tokens and check issuer/audience/expiration |
| Looking up resources by ID without checking ownership/scope | Leads to BOLA/IDOR: changing IDs reads others' objects | Verify principal, tenant, and relationship for every resource |
| Ignoring membership changes and revoked permissions | Stale permissions remain active unexpectedly | Design TTLs, invalidation, or live permission checks for sensitive actions |
| Overwriting principal during impersonation | Loses traceability of the real actor | Preserve `actor`, `effective principal`, and authorization evidence |

When no explicit `ALLOW` condition matches, apply **deny by default**. If required attributes are unavailable or cannot be verified, **fail closed** rather than granting access.

## 9. Principal-Based Auditing and Testing

An audit record for an authorization decision typically requires fields such as: `requestId`, `timestamp`, `actorPrincipalId`, `effectivePrincipalId` (if different), `tenantId`, `action`, `resourceType`, `resourceId`, `decision`, `policyVersion`, and an appropriate decision reason. Log data must be access-controlled and avoid recording tokens, credentials, or unnecessary sensitive data.

For testing, do not test only with an `admin` account. Create at least two tenants, two users with different permissions, and two resources with different IDs. Verify the following cases at the **API server**:

| Test Case | Expected Outcome |
| --- | --- |
| Missing, expired, or invalid token | No authenticated principal established; return appropriate auth error (typically `401`) |
| Principal with valid role reading resource in matching tenant | `ALLOW`, provided other conditions hold |
| Same principal changing resource ID to someone else's unshared object | `DENY` |
| Principal is `admin` in tenant B calling API for resource in tenant A | `DENY` unless granted corresponding permission in A |
| Client changes `role` to `admin`, modifies `X-Tenant-Id` header or body `userId` | Does not increase privileges because server ignores self-asserted values |
| Role or membership revoked | No longer allowed after the effective time defined by revocation policy |
| Service calling on user's behalf with `report.read` scope attempts `report.delete` | `DENY` |
| Customer support impersonating a user | Allowed only when authorized and properly scoped; audit still identifies the support agent |

Depending on resource-enumeration prevention policy, the API may return `403 Forbidden` or hide an object's existence with `404 Not Found`. What matters is **no data leakage** and consistent response behavior. These rules must be tested across list queries, file downloads, update/delete operations, and asynchronous jobs.

## 10. Practical Scenario

**Context:** An invoice management system has tenants `north` and `south`. Mai (`usr_15`) is `invoice_viewer` in `north` and `tenant_admin` in `south`. Service `export-worker` exports reports upon user request.

Answer these yourself before checking the hints:

1. Mai logs in, selects tenant `north`, and opens an invoice from `south`. What determines the outcome?
2. Mai changes the `X-Tenant-Id` header to `south` while still requesting an export of `north` invoices. What should the server do?
3. `export-worker` receives `userId=usr_15` in the request body. Is this value enough for the service to export all of Mai's invoices?
4. If `export-worker` acts on Mai's behalf, which principals should the audit log record?

**Suggested Answers:**

1. The server must check the resource's tenant, the valid tenant for the request, and Mai's permissions in the evaluated tenant; successful login is not enough for `ALLOW`.
2. Verify whether Mai is allowed to use tenant `south`, yet still deny access to invoices belonging to `north` if the request violates scope conditions; never trust headers as proof of permission.
3. No. The service must authenticate the caller, verify the delegation context, check permissions/scopes and tenant scope, and export only genuinely authorized data.
4. Record both `actorPrincipalId` for `export-worker` and `effectivePrincipalId` for Mai, along with action, tenant, resource, decision, and request trace.

## Key Takeaways

**Principal answers “who or what is being evaluated for permissions”.** Roles, groups, tenant, ownership relationships, and authentication assurance level are supporting data for **making decisions on specific actions and resources**. The principal must originate at the server's trust boundary; permissions must be checked on every request even when the subject is already logged in. In multi-tenant and multi-service environments, take special care to enforce permission scopes and distinguish the acting entity from the represented principal.