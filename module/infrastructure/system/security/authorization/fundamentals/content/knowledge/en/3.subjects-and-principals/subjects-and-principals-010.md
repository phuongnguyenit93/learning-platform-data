# Principal Attributes in Authorization

In the **Subjects and Principals** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, a common question is: once the system knows *who is calling the API*, what else does it need to know **about that identity** to make an authorization decision? The answer lies in **principal attributes** — attributes describing the principal's identity, status, relationships, and authentication conditions.

Principal attributes are crucial inputs for RBAC, ABAC, object-level permissions, and tenant boundaries. However, **possessing an attribute does not equal having permission**: the server must still combine principal attributes with the action, resource, context, and active policies.

## 1. What Are Principal and Principal Attributes?

A **principal** is typically an identity or entity verified by a security mechanism, such as a logged-in user, a service account authenticated via certificate, or a workload with a machine identity. In many frameworks, `principal` is the object providing the verified identity and claims for server-side code to use.

**Principal attributes** are attributes attached to the principal or enriched by the system from trusted data sources to support identification and permission evaluation. For example:

```json
{
  "principalId": "usr_42",
  "kind": "user",
  "accountStatus": "active",
  "memberships": [
    { "tenantId": "org_a", "role": "invoice_approver", "active": true },
    { "tenantId": "org_b", "role": "viewer", "active": true }
  ],
  "authentication": {
    "method": "oidc",
    "mfaVerifiedAt": "2026-11-28T09:00:00Z"
  }
}
```

This is an **illustrative model after the server constructs the principal**, not payload self-submitted by the caller or a standard JWT structure. Fields like `accountStatus`, `memberships`, `role`, and MFA details must come from trusted sources; the MFA timestamp is meaningful only when tied to authentication proof accepted by the system.

### Distinguishing Principal, Subject, and Resource

| Term | Answers the Question | Example |
| --- | --- | --- |
| **Principal** | Which entity did the system identify and authenticate? | `usr_42`, service `svc_report` |
| **Principal attribute** | What does the system know about that entity, from which source, and in what scope? | Active status, role in tenant A, authentication assurance level |
| **Subject** | Who or what entity is being evaluated for access in this request? | `usr_42` requesting invoice approval; may differ from actor in delegation flows |
| **Action** | What operation is requested? | `invoice:approve` |
| **Resource** | Which specific object is being accessed? | Invoice `inv_17` belonging to tenant `org_a` |
| **Context** | What are the conditions of the request? | Timestamp, verified IP, device type, request state |

In a simple system, the authenticated principal and the evaluated subject may be the same entity. When a service acts on behalf of a user, the **executing actor**, the **represented identity**, and the **subject evaluated by policy** may differ. Recording them separately avoids confusion and makes decisions traceable.

> **Distinguishing authentication and authorization:** Authentication verifies identity proof and constructs a trusted principal. Authorization uses principal details alongside action, resource, and context to produce a **Permit/Deny** decision. A logged-in user can still be denied access to a specific resource.

## 2. Common Groups of Principal Attributes

| Group | Example Attributes | Meaning in Authorization Decisions |
| --- | --- | --- |
| **Identity** | `id`, `kind`, `issuer`, `externalSubject` | Distinguishes users, services, issuers, and external identities |
| **Account status** | `active`, `disabled`, `suspended` | Denies access if the account is locked or inactive |
| **Roles and groups** | `role`, `groupIds` | Basis for RBAC; must consider assignment scope and validity |
| **Scoped relationships** | `tenantMemberships`, `projectMemberships` | Determines which tenants/projects the principal may participate in |
| **Business attributes** | `department`, `clearance`, `employmentType` | Inputs for ABAC when policies genuinely require them |
| **Authentication attributes** | `authMethod`, `authTime`, `mfaVerifiedAt`, `assuranceLevel` | Proves strong or step-up authentication for sensitive operations |
| **Delegated authority** | `scopes`, `delegationId`, `actorId`, `expiresAt` | Bounds permissions of apps, services, or acting-on-behalf sessions |
| **Operational metadata** | `policyVersion`, `membershipVersion` (if used) | Helps detect stale permissions, auditing, and policy management |

Not every system needs all of the attributes above. Good design collects and passes only data that is **truly necessary**, while clearly defining the source, scope, validity lifetime, and revocation mechanism for each attribute.

### Identity Is Not Permission

`principal.id = "usr_42"` only identifies the caller; it **does not state what that caller may do**. Similarly, an email address under a corporate domain does not prove the user is an employee with administrative privileges. Permissions must originate from policies and authorization data managed by the system.

### Roles and Groups Are Not Always Global Attributes

A principal may hold role `admin` in one tenant and `viewer` in another. Groups may also be scoped to a project. Thus, a simple value like `principal.role = "admin"` is usually insufficient in multi-tenant applications; you need a relational model capturing **who has which role, where, since when, and whether it is still valid**.

### Authentication Attributes Do Not Replace Permission Checks

MFA may be a prerequisite for approving large payments. Yet “completed MFA” does not allow a principal to approve every payment: they still need the right role, tenant, approval limit, and eligible resource. Authentication mechanisms also vary in assurance; evaluate real signals supported by the IdP/application rather than inferring meaning from claim names.

## 3. Provenance and Trustworthiness of Attributes

An attribute is useful for security decisions only when the system knows **who asserted the value and how it was verified**. Data can be categorized by source:

| Source | Examples | Safe Usage |
| --- | --- | --- |
| **Verified authentication proof** | Verified JWT/OIDC tokens, server sessions, mTLS certificates | Use identity after verifying signature, issuer, audience, expiration, and applicable bindings |
| **Server-managed authorization source** | Membership tables, role assignments, ownership records, policy stores | Obtain effective attributes per tenant/resource; define revocation and update rules |
| **Trusted IdP or directory system** | User groups, department, employment status | Map claims per issuer and semantics; handle synchronization lag |
| **Server-determined context** | Server clock, resource state from DB, verified connection metadata | Evaluate as context; do not mix with immutable principal traits |
| **Client self-asserted values** | `req.body.userId`, `role`, `isAdmin`, `tenantId` | Treat strictly as selection parameters/requests; **never** treat as granted permissions or verified identity |

The following API is **unsafe**:

```ts
// Wrong: client can tamper with userId and role in JSON.
if (req.body.role === "admin") {
  await deleteDocument(req.body.documentId);
}
```

The proper approach is to have authentication middleware build the principal server-side, load effective relationships/roles from an authoritative source, and evaluate permissions **against the actual retrieved document**. A client-selected `tenantId` indicates only the tenant the caller **wishes** to operate in; the server must verify the principal holds permissions within the resource's tenant.

### Claims in Tokens: How Trustworthy Are They?

Even a validly signed JWT may be unsuitable for the current API. The server must verify at least the token constraints: valid algorithm/signature per allowed configuration, `iss` (issuer), `aud` (audience), `exp` (expiration), `nbf` (not before) when present, and token type/issuance flow per the protocol in use. Never assume an access token meant for another API grants permissions at this API.

- `sub` is typically the subject identifier **within the issuer's scope**. With multiple IdPs, the right mapping key is usually `(issuer, sub)`, not `sub` alone as a global ID.
- `email`, `name`, or `preferred_username` are for display/contact; these fields can change and are not stable authorization keys. `email_verified`, when present and protocol-appropriate, only confirms email verification semantics published by the IdP—it does not turn an email into a role.
- `roles`, `groups`, and `permissions` are often **custom claims** or provider-specific claims. You must know who issued them, for which app/tenant, and how fresh the data is.
- `auth_time`, `amr`, and `acr` can help determine authentication time or method/assurance level if the IdP genuinely supplies and documents their semantics; **never** infer “strong MFA” from an arbitrary string.

In designs with sensitive permissions or immediate revocation needs, relying solely on roles embedded inside long-lived access tokens can allow revoked privileges to persist until token expiration. Consider live membership lookups, short-lived caches, short sessions, or event/version-based revocation mechanisms depending on security requirements and operational scale.

## 4. Modeling Scoped and Time-Bounded Attributes

Suppose employee `usr_42` works across two tenants:

```json
{
  "id": "usr_42",
  "memberships": [
    {
      "tenantId": "org_a",
      "role": "invoice_approver",
      "status": "active",
      "approvalLimitMinor": 5000000
    },
    {
      "tenantId": "org_b",
      "role": "viewer",
      "status": "active",
      "approvalLimitMinor": 0
    }
  ]
}
```

`approvalLimitMinor` expresses the limit in the **smallest currency unit** (such as cents when supported), avoiding floating-point numbers for money. Values in the example are **server-managed**. Currency units and foreign-exchange rules must be normalized before applying limits in a real system.

Observations:

1. The principal may approve invoices in `org_a` **only when** all other policy conditions are satisfied.
2. The principal must not use `org_a`'s `invoice_approver` role to approve `org_b` resources.
3. If membership is deactivated, permissions must be revoked according to the chosen validity policy and refresh strategy.
4. A principal may hold multiple roles in the same tenant; in that case, the system needs clear permission/deny combining rules rather than arbitrarily picking the first item.

A large system might store assignments as relations `(principalId, tenantId, roleId, validFrom, validUntil)` rather than embedding a memberships array in the principal. **The storage format does not alter security requirements:** every decision must check exact scope and current validity.

### Distinguishing Durable Attributes from Changing Context

`principal.id` and `principal.kind` are relatively stable; `role`, `group`, and `tenantMembership` can change between two requests. Current timestamp, client IP, and invoice status are **context/resource attributes**. Separating these data categories prevents caching authorization decisions for too long or assuming a principal retains traits from an earlier request.

## 5. Principal Attributes in RBAC, ABAC, and Object-Level Permissions

**RBAC** uses principal attributes such as roles and role assignments to select permissions. Still, the role must be checked **within the scope** granted, then matched against the request's action.

**ABAC** evaluates multiple attributes together. For example, a policy allows reading a report only if the principal holds membership in the report's tenant, their department matches the document's department, and their clearance is sufficient:

```text
allow if
    principal.accountStatus == "active"
    AND principal.membership(resource.tenantId).active
    AND principal.department == resource.department
    AND principal.clearance >= resource.requiredClearance
    AND action == "report:read"
```

This is **policy pseudocode**, not executable syntax for a specific engine. The `department` and `clearance` attributes must come from trusted sources; if decision data is missing, the mechanism must handle it safely rather than assuming favorable defaults.

**Object-level permissions** also check relationships between principal and resource, such as `resource.ownerId === principal.id` or server-stored sharing relationships. Two principals with the same role may receive different decisions on two different documents.

```mermaid
flowchart TD
    A[Client calls API] --> B[Server verifies token or session]
    B -->|Invalid| U[401: Not validly authenticated]
    B --> C[Principal with verified identity]
    C --> D[Enrich membership, role, status from trusted source]
    D --> E[Load resource and actual attributes]
    E --> F[PDP evaluates principal + action + resource + context]
    F -->|Permit| G[PEP allows operation to execute]
    F -->|Deny / error / not applicable| H[PEP denies per safe default policy]
    G --> I[Audit decision]
    H --> I
```

The diagram emphasizes the difference between **building a principal after authentication** and **evaluating resource permissions on the server**. Hiding UI buttons does not replace API or service checks. When needing to conceal resource existence, an API can return `404` instead of `403` using a consistent strategy evaluated beforehand for information leakage.

## 6. TypeScript Example: Using Principal Attributes to Approve Invoices

Consider an `invoice:approve` operation with an illustrative business policy:

- The principal must be an active user holding an active membership in the **invoice's tenant**.
- The role in that tenant must be `invoice_approver`.
- The invoice must be in `submitted` state and not submitted by the approver (separation of duties).
- The amount must not exceed the server-managed approval limit for that membership.
- The principal must hold proof of **recent MFA** supplied by a trusted authentication mechanism, within 10 minutes on the server clock; this rule is a choice of the example, not a universal default for every API.

```ts
type Role = "viewer" | "invoice_approver";

type TenantMembership = {
  tenantId: string;
  role: Role;
  active: boolean;
  approvalLimitMinor: number;
};

type UserPrincipal = {
  kind: "user";
  id: string; // internal identifier, mapped from verified identity
  accountStatus: "active" | "disabled";
  memberships: readonly TenantMembership[]; // from server-managed source
  authentication: {
    // Populated only from verified MFA proof; null means unsatisfied.
    mfaVerifiedAtMs: number | null;
  };
};

type Invoice = {
  id: string;
  tenantId: string;
  submittedBy: string;
  state: "submitted" | "approved" | "cancelled";
  amountMinor: number;
};

type Decision =
  | { allow: true; reason: "APPROVER_POLICY" }
  | {
      allow: false;
      reason:
        | "ACCOUNT_DISABLED"
        | "NO_MEMBERSHIP"
        | "WRONG_ROLE"
        | "NOT_SUBMITTED"
        | "SELF_APPROVAL"
        | "LIMIT_EXCEEDED"
        | "STEP_UP_REQUIRED";
    };

const MFA_MAX_AGE_MS = 10 * 60 * 1000;

function canApproveInvoice(
  principal: UserPrincipal,
  invoice: Invoice,
  nowMs: number
): Decision {
  if (principal.accountStatus !== "active") {
    return { allow: false, reason: "ACCOUNT_DISABLED" };
  }

  const membership = principal.memberships.find(
    (m) => m.tenantId === invoice.tenantId && m.active
  );
  if (!membership) return { allow: false, reason: "NO_MEMBERSHIP" };
  if (membership.role !== "invoice_approver") {
    return { allow: false, reason: "WRONG_ROLE" };
  }
  if (invoice.state !== "submitted") {
    return { allow: false, reason: "NOT_SUBMITTED" };
  }
  if (invoice.submittedBy === principal.id) {
    return { allow: false, reason: "SELF_APPROVAL" };
  }
  if (invoice.amountMinor > membership.approvalLimitMinor) {
    return { allow: false, reason: "LIMIT_EXCEEDED" };
  }

  const mfaAt = principal.authentication.mfaVerifiedAtMs;
  if (
    mfaAt === null ||
    !Number.isFinite(mfaAt) ||
    mfaAt > nowMs ||
    nowMs - mfaAt > MFA_MAX_AGE_MS
  ) {
    return { allow: false, reason: "STEP_UP_REQUIRED" };
  }

  return { allow: true, reason: "APPROVER_POLICY" };
}
```

**Assumptions and limitations:** each user has at most one active membership per tenant. Amounts and limits are normalized to the same currency unit, inputs have been validated on ingestion/storage, and the current time is provided by the server. The code presents a **pure policy function**; session verification, attribute loading, consistency checks, and DB updates are responsibilities of the enforcement layer.

Server invocation example (integration-point pseudocode):

```ts
const principal = await authenticatedUserPrincipal(request);
if (!principal) return reply.status(401).send({ error: "UNAUTHENTICATED" });

const invoice = await loadInvoiceFromDatabase(request.params.invoiceId);
if (!invoice) return reply.status(404).send({ error: "NOT_FOUND" });

const decision = canApproveInvoice(principal, invoice, Date.now());
if (!decision.allow) {
  await auditAuthorizationDecision(principal.id, invoice.id, decision);
  return reply.status(403).send({ error: "ACCESS_DENIED" });
}

// Must check conditions and update atomically in a transaction/DB to avoid
// invoice state or membership changing between check and write.
await approveInvoiceWithGuards(invoice.id, principal.id);
```

`authenticatedUserPrincipal`, `loadInvoiceFromDatabase`, `auditAuthorizationDecision`, and `approveInvoiceWithGuards` are **illustrative integration points**, not built-in language functions. Token verification and membership loading must happen server-side, and concurrency checks must follow business consistency guarantees. Audits should log the internal `reason` while avoiding returning sensitive role or resource details to the client.

### Why Can the Same Principal Still Be Denied?

| Scenario | Outcome | Deciding Attribute / Rule |
| --- | --- | --- |
| `invoice_approver` in `org_a`, approving `org_a` invoice, fresh MFA, within limit | **Permit** | Role matches scope and all conditions met |
| Same user approves `org_b` invoice where only `viewer` | **Deny** | Roles are assigned per tenant |
| Admin from `org_a` operates on `org_b` invoice without membership in B | **Deny** | Cannot apply another tenant's role |
| User has right role but approves invoice they submitted | **Deny** | Resource-level separation-of-duties rule |
| User has right role, MFA expired per policy | **Deny** | Authentication/context attribute no longer satisfied |
| User has right role, but membership was just deactivated | **Deny** | Permission relationship is no longer valid |

## 7. Service Principals and Delegation Cases

Not every principal is a user with a UI login session. For a **service principal / workload identity**, relevant attributes may include:

- Stable service identifier, workload identity issuer, or verified certificate identity.
- `audience`, granted permissions/scopes, and list of permitted tenants/projects.
- Lock status, credential validity period, and revocation mechanism.
- Task purpose and verified operational constraints.

For instance, a service `svc_export` with scope `report:export` in tenant A must not export reports of tenant B, nor assume permission to delete reports. Scopes must be interpreted against **audience, resource, and tenant**; a self-sent scope string from a client can never grant additional privileges to a workload.

In **delegation / acting-on-behalf** scenarios, distinguish:

| Field | Example | Purpose |
| --- | --- | --- |
| `actor` | Service `svc_assistant` | Who is actually executing the request |
| `onBehalfOf` or delegated subject | `usr_42` | Whom the service is authorized to act on behalf of |
| `delegationScope` | `document:read` in `org_a` | Bounds the delegated actions |
| `delegationExpiresAt` | Validity end timestamp | Prevents using expired delegations |

When evaluating permissions, the server must verify **both the actor's permissions and the validity of the delegation**, per the specific policy model. Never overwrite the actor's ID with the user's ID and discard provenance. Audits must record the actor, related principals/subjects, scope, tenant, action, and decision, while avoiding logging raw tokens or unnecessary sensitive data.

## 8. Common Design Mistakes and Mitigations

| Mistake | Risk | Mitigation |
| --- | --- | --- |
| Trusting client-sent `role`, `userId`, `isAdmin` | Principal spoofing, privilege escalation | Construct principal from verified session/token and server permission store |
| Treating roles as global | Permissions from tenant A used in tenant B | Scoped role assignment model and resource tenant checks |
| Using email as an immutable permission key | Permissions misassigned on email change/reuse | Use stable internal IDs mapped by issuer/subject |
| Equating any validly signed JWT with access | Wrong-audience or expired tokens accepted | Verify full token constraints and API policies |
| Trusting stale roles in long-lived tokens | Revoked permissions continue working | Effective permission checks, session refresh, or appropriate revocation |
| Checking only role, omitting owner/resource/tenant | IDOR/BOLA or editing others' resources | Evaluate action on specific object and relevant context |
| Trusting MFA claims without checking semantics or freshness | Bypassing re-authentication requirements | Use verified signals and explicit step-up policies |
| Letting a service inherit full user permissions | Service holds excess privileges beyond purpose | Least privilege, scope limits, and delegation evaluation |
| Logging all principal attributes | Leakage of identities, tokens, personal data | Log minimal identifiers, reason codes, and policy versions as needed |

For complex policies, centralize evaluation at a **Policy Decision Point (PDP)** or consistent policy layer and enforce at the **Policy Enforcement Point (PEP)** on the server. A **Policy Administration Point (PAP)** manages policy changes; a **Policy Information Point (PIP)** supplies trusted attributes. Control who can edit roles/policies, audit permission grants and revocations, and prevent attribute edits from becoming a backdoor to broaden privileges.

## 9. Testing Principal Attributes in Authorization

Testing must cover both **granted** cases and numerous **denied** cases. For the invoice approval example, a minimum test table is:

| Test | Expected |
| --- | --- |
| No valid authentication proof | `401` or equivalent unauthenticated response before policy evaluation |
| Token with wrong `aud` or expired | No valid principal constructed; no access granted |
| Client tampers with `userId`, `role`, `tenantId` in payload | Decision does not change based on spoofed values |
| Principal `disabled` even though token is unexpired | Denied based on effective account status |
| `invoice_approver` role in right tenant, valid invoice, fresh MFA | Permitted if all conditions are satisfied |
| Same role but different tenant from the invoice | Denied; no metadata of other tenant leaked |
| Expired/revoked membership | Denied per effective permission source |
| User lacks approval role | Denied |
| User approves invoice they submitted | Denied |
| Amount exceeds limit or invoice not in `submitted` state | Denied |
| MFA missing, stale, or invalid timestamp | Denied with step-up required via secure auth mechanism |
| User holds multiple roles in one tenant | Apply defined role-combining rules; independent of array order |
| Actor/service self-declares `onBehalfOf` without delegation | Denied; log attempted delegation misuse |

A critical test to detect **Broken Object Level Authorization (BOLA/IDOR)** is keeping the same principal while changing the resource ID to another object, including one from another tenant. If an API checks only “logged in” or “holds an appropriate role somewhere,” this test commonly uncovers the vulnerability.

### Self-Assessment Questions

**Scenario 1.** An access token contains `role: "admin"` issued by a valid IdP, but that role was issued for a different application. Should administrative actions be permitted at the current API?

**Answer:** No. You must verify audience, scope, and permission semantics for the current API/tenant; a bare role label is not enough.

**Scenario 2.** `usr_42` holds role `editor` in tenant A. They change `tenantId` in the request to tenant B and call the API to delete a document in B. Does changing that field grant additional permissions?

**Answer:** No. Client-supplied `tenantId` is only a scope selection input; the server must cross-check the resource's tenant and actual assignments.

**Scenario 3.** An employee's approval permission was just revoked, yet a token carrying the old role is still valid. Where must this be addressed?

**Answer:** In the permission source design and attribute refresh/revocation strategy. For sensitive operations, the PDP needs sufficiently fresh permission data to avoid honoring revoked roles.

## 10. Key Principles to Remember

**Principal attributes describe a verified identity and its relevant properties, but they are not an independent access pass.** A sound authorization decision must verify attribute provenance and freshness, tenant/project scope, per-resource permissions, the requested action, and current context.

Construct principals from server-trusted data, distinguish identity from roles and memberships, manage permissions within scope, inspect actual resources, and deny by default when decision data is missing. For services or delegated actions, maintain a clear actor–subject boundary. Auditing and testing multiple denial scenarios are essential to uncover misassigned permissions, cross-tenant flaws, and object-level authorization bugs.
