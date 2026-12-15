# User Principal — User Subjects in Authorization Systems

## Learning Objectives

In the **Subject and principal** chapter of the authorization fundamentals module, this lesson focuses on the **user principal**: how a user is represented, verified, bound to context, and fed into authorization decisions. After this lesson, you will be able to:

1. Explain what a user principal is and distinguish it from a real-world person, user account, login session, credential, role, and service principal.
2. Design a user principal model with a stable identifier, account status, and tenant-scoped permissions.
3. Describe the flow in which the server derives the user principal from a verified identity, then makes authorization decisions using **principal – action – resource – context**.
4. Use the user principal in RBAC, ABAC, object-level ownership, and multi-tenant policies without trusting client-declared data.
5. Test for user ID spoofing, improper object access (BOLA/IDOR), cross-tenant access, stale/revoked permissions, and on-behalf-of delegation bugs.

## 1. What Is a User Principal?

A **user principal** is the representation of **a human subject** that an application or authorization system can recognize and evaluate for access control. In an authenticated request, the user principal is typically linked to an internal user account through valid identity proof.

For example, when user Mai signs in to a document management application, the server constructs a subject context with internal ID `usr_105`. Mai sends a request to read document `doc_801`. An authorization decision model needs:

| Component | Example Value | Meaning |
| --- | --- | --- |
| **Principal** | User `usr_105` | The subject requesting access |
| **Action** | `document.read` | The requested operation |
| **Resource** | `doc_801` | The target object to access |
| **Context** | Tenant `team-a`, timestamp, authentication level | Conditions applied to the decision |

An authenticated user principal **does not mean** that person is allowed to read every document. Authentication answers *“Who is this?”*; authorization answers *“Is this subject allowed to perform this action on this resource in this context?”*

```text
authenticate(credential) -> verified identity
resolveUserPrincipal(verified identity) -> user principal
authorize(user principal, action, resource, context) -> ALLOW / DENY
```

These are three logical steps. A framework may combine them into middleware or distribute them across multiple services, but the responsibility of each step must remain clear.

## 2. Distinguishing a User Principal from Related Entities

| Concept | Nature | Key Difference |
| --- | --- | --- |
| **Human being** | The actual person using the software | One person can hold multiple accounts across different systems |
| **User account** | Stored account record with status and attributes | A managed entity; the user principal is the representation used in the authorization evaluation context |
| **Identity/subject** | Identifier assigned by an identity provider (e.g., an OIDC `iss` and `sub` pair) | Used to map to an account or principal; not the entire permission policy |
| **Credential** | Password, passkey, key, certificate, or token | Data used to prove identity or delegated authority, not the user principal itself |
| **Session** | A login session with its own lifetime and state | Can be revoked; multiple sessions can point to the same user principal |
| **User principal** | Representation of a user subject used for authorization decisions | Has an ID and a set of attributes/relationships verified at processing time |
| **Role/group** | Permission assignment relationship, permission set, or membership group | Policy data attached to a user principal within a scope |
| **Service principal** | Identity of an application, service, or workload | Represents a machine/service; must not be automatically treated as a human user |

Example: One person is an administrator of tenant A but only a viewer of tenant B. **The user principal still represents the same user account**, while effective permissions must be determined according to the tenant the request is operating on. Treating the string `admin` as a global role can cause the application to accidentally allow administrative access in both tenants.

In some systems, **subject** and **principal** are used nearly interchangeably. In design discussions, explicitly specify *authentication subject* (the authenticated identifier) and *authorization principal* (the subject used to evaluate access) to avoid confusion when systems must map identities.

## 3. What Should a User Principal Contain?

There is no single mandatory structure for all systems. However, fields for subject identification, permission scope, and session information should be clearly distinguished.

```json
{
  "kind": "user",
  "principalId": "usr_105",
  "accountStatus": "active",
  "identity": {
    "issuer": "https://identity.example.test",
    "subject": "idp-sub-9283"
  },
  "activeTenantId": "team-a",
  "rolesInActiveTenant": ["document_reader"],
  "authenticationContext": {
    "authenticatedAt": "2026-11-28T09:00:00Z",
    "amr": ["pwd", "mfa"]
  }
}
```

This is **an illustrative internal object**. Do not accept similar JSON sent by a browser and implicitly trust values such as `principalId`, `rolesInActiveTenant`, or `accountStatus`.

### 3.1. Stable Identifiers, Not Display Names

- `principalId`: a stable internal ID, such as `usr_105`. Suitable for referencing in ownership tables, tenant memberships, and audit logs.
- `identity.issuer` + `identity.subject`: an identifier pair issued by an identity provider and verified. In OIDC, `sub` is scoped to the issuer; comparing bare `sub` values across different issuers is unsafe.
- `email`, `displayName`, `username`: useful for display and contact, but they can change, collide, or be reused; they should not serve as long-term authorization keys.

If multiple identity providers are linked to a single internal account, linking requires a verified workflow. Never automatically merge two accounts solely because they declare the same email address.

### 3.2. Account Status and Validity

The user principal must reflect or be checked against the current user state: active, locked, disabled, or deleted. If an account is locked after a token was issued, policies for sensitive APIs must account for data **freshness** and permission revocation mechanisms.

### 3.3. Roles, Groups, and Attributes

Examples of decision-supporting attributes include `department`, `employmentStatus`, project groups, tenant-scoped roles, authentication level, and delegated scopes. These fields require an authoritative source. Data inside an access token may be stale; never assume roles embedded in a token always reflect immediate permission changes in the database.

**Data minimization principle:** include in the principal context only the fields needed for the current operation and its applicable policies. Do not copy sensitive personal data into every request or log without a clear purpose.

## 4. Constructing the User Principal at the Trust Boundary

For APIs using session cookies or access tokens, the server typically performs these steps:

```mermaid
flowchart TD
    A[Request from client] --> B[Validate session or access token]
    B -->|Invalid or missing| U[401 Unauthorized]
    B -->|Valid| C[Extract verified identity]
    C --> D[Map identity to internal account]
    D --> E[Check account status]
    E -->|Invalid| X[Deny access]
    E -->|Valid| F[Verify membership and active tenant]
    F -->|Not permitted| Y[403 Forbidden]
    F -->|Valid| G[Create trusted user principal for request]
    G --> H[Load resource and evaluate action/context]
    H -->|DENY| Y
    H -->|ALLOW| I[Execute operation]
```

**When using JWTs:** the validation step must verify the signature and allowed algorithms, issuer (`iss`), audience (`aud`), expiration time (`exp`), and other protocol-appropriate conditions. Simply Base64-decoding a JWT payload is not token verification. Also distinguish an **ID token** (used to describe client login) from an **access token** (issued to call an API); the API must validate the exact token type it is designed to accept.

**When using session cookies:** verify that the session is still valid, legitimately issued, and bound to the right account; apply cookie protection settings and CSRF defenses for state-changing requests when the authentication model carries CSRF risk.

The following values from a request are **not proof** of a user principal or privileges:

```http
POST /api/tenants/team-a/documents/doc_801/share HTTP/1.1
Authorization: Bearer <access-token>
X-User-Id: usr_admin
X-Tenant-Id: team-a
Content-Type: application/json

{"actorId":"usr_admin","role":"owner","targetUserId":"usr_207"}
```

Paths, headers, and bodies may carry business parameters, but client-supplied `X-User-Id`, `actorId`, and `role` must not determine who is making the request. The server must derive the user principal from verified proof and server-side permission relationships. `targetUserId` may designate the share recipient, but the server must still check whether the caller has permission to share the document with that user.

## 5. User Principals in Multi-Tenant Systems

A SaaS application may allow one user to belong to multiple organizations. You should model **membership** between a principal and a tenant rather than assigning a single permanent role across the entire user.

| principalId | tenantId | role | Membership Status |
| --- | --- | --- | --- |
| `usr_105` | `team-a` | `document_editor` | active |
| `usr_105` | `team-b` | `document_reader` | active |
| `usr_207` | `team-b` | `tenant_admin` | active |

If `usr_105` switches from `team-a` to `team-b`, the system must verify an active membership in `team-b` before computing the principal's permissions in that tenant. Never apply `team-a`'s `document_editor` role when processing `team-b` resources.

The **selected tenant** (e.g., `/tenants/team-b/...` or `X-Tenant-Id`) is only an input parameter. The **permitted tenant** must be confirmed by the server via membership and policy. The **actual tenant of the resource** must come from an authoritative data source, not inferred from a client-supplied ID.

Allowing a request to perform an action on a specific object typically requires satisfying all of the following simultaneously:

1. A valid user principal with an active, permitted account.
2. The principal is authorized to operate within the corresponding tenant.
3. The resource actually belongs to the tenant under evaluation.
4. The principal is permitted to perform the **action** on the resource according to RBAC, ABAC, or object-level relationships.
5. Any additional context conditions (if applicable) are also satisfied.

## 6. Applying RBAC, ABAC, and Object-Level Authorization

**RBAC** (*Role-Based Access Control*) uses roles assigned to a user principal within a specific scope. For example, the `document_reader` role in `team-b` grants `document.read` on resources that policy identifies as belonging to that tenant.

**ABAC** (*Attribute-Based Access Control*) relies on trusted attributes of the user principal, resource, action, and context. For example, only employees in `finance` who are active and have completed MFA may view sensitive financial data.

**Object-level authorization** checks the relationship to an individual resource: creator, owner, project member, or explicit share recipient. Being logged in or owning one document does not imply access to all other documents.

All three mechanisms can be combined. For instance, a document read rule may require the same tenant, then allow access if the user has the `document_reader` role or an `owner`/`reader` relationship with the document. Another rule may require MFA for `document.delete` even if the user holds the appropriate role.

### TypeScript Example: Resolving the Principal and Checking Permissions on the Server

The following example uses two separate steps: (1) mapping a **verified identity** to a user principal in a valid tenant; (2) evaluating permissions on a server-loaded document. Repository functions are illustrative interfaces and omit token signature verification logic.

```ts
type VerifiedIdentity = {
  issuer: string;
  subject: string;
}; // Created only after a trusted token/session authentication step.

type UserAccount = { id: string; status: "active" | "disabled" };
type Membership = {
  tenantId: string;
  role: "document_reader" | "document_editor" | "tenant_admin";
  active: boolean;
};
type UserPrincipal = {
  kind: "user";
  id: string;
  tenantId: string;
  membershipRole: Membership["role"];
};
type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  sharedReaderIds: string[];
};

interface UserDirectory {
  findByIdentity(identity: VerifiedIdentity): Promise<UserAccount | null>;
  findMembership(userId: string, tenantId: string): Promise<Membership | null>;
}

async function resolveUserPrincipal(
  verified: VerifiedIdentity,
  requestedTenantId: string,
  directory: UserDirectory
): Promise<UserPrincipal | null> {
  const account = await directory.findByIdentity(verified);
  if (!account || account.status !== "active") return null;

  const membership = await directory.findMembership(account.id, requestedTenantId);
  if (!membership || !membership.active) return null;

  return {
    kind: "user",
    id: account.id,
    tenantId: membership.tenantId,
    membershipRole: membership.role,
  };
}

function canReadDocument(principal: UserPrincipal, doc: Document): boolean {
  // Deny by default. Do not let owner rules cross tenant boundaries.
  if (principal.tenantId !== doc.tenantId) return false;

  const roleAllowsRead = [
    "document_reader",
    "document_editor",
    "tenant_admin",
  ].includes(principal.membershipRole);
  const isOwner = doc.ownerId === principal.id;
  const hasExplicitShare = doc.sharedReaderIds.includes(principal.id);

  return roleAllowsRead || isOwner || hasExplicitShare;
}
```

To use this example safely in a real API, the route handler must validate the session/token before creating `VerifiedIdentity`, treat the client-selected tenant only as a **scope proposal**, load `Document` from the database, and call `canReadDocument` before returning data. For list endpoints, database queries must filter by tenant and relevant permissions. For write operations, place authorization checks close to the data mutation point and manage concurrency to prevent permission/resource changes between check and write (*time-of-check to time-of-use*).

**Scope of the illustrative policy:** the `document_reader` role is permitted to read every document in the tenant. If business requirements allow reading only shared documents, adjust the rule so this role does not automatically grant tenant-wide read access. Do not copy examples into production without defining an explicit permission matrix.

## 7. User Principals and Acting on Behalf of Others

In a normal request, the **actor** (the party actually making the call) and the **effective principal** (the subject whose permissions are evaluated) are usually the same user. However, they can differ when an intermediary service acts on a user's behalf or when an administrator is authorized to provide support via user impersonation.

For example, a report-export service calling an API on behalf of `usr_105`:

```json
{
  "actorPrincipalId": "service:report-exporter",
  "effectiveUserPrincipalId": "usr_105",
  "tenantId": "team-b",
  "delegatedScopes": ["report.read"]
}
```

This is the context **after the server has verified delegation**, not a request body that any client may send to gain privileges. The server must verify that the service is allowed to use delegation, the user still has permission to read reports, the tenant is valid, and the granted scope permits only `report.read`. The service must not automatically receive `report.delete` simply because the user has that permission. Retain both the actor and effective user principal so audit logs can trace the actual action.

If an *impersonation* feature allows support staff to view the system with a user's permissions, restrict who may perform it, the reason, duration, target subjects, allowed actions, and logging. Never completely overwrite the real actor's trace with the impersonated user's ID.

## 8. Common Access Control Bugs Related to User Principals

| Bug | Example | Prevention |
| --- | --- | --- |
| User ID spoofing | Changing `X-User-Id: usr_105` to `usr_1` | Never trust client-declared user IDs; derive the principal from server-verified proof |
| Trusting client-sent roles | Body contains `"role":"admin"` | Attach roles from an authoritative policy source within tenant scope |
| Using an ID token as an access token | API accepts an ID token issued to another client | Verify the supported token type, audience, issuer, and applicable constraints |
| Cross-tenant access | Admin in `team-a` accesses a `team-b` document | Verify membership and the resource's actual tenant |
| BOLA/IDOR | Changing `/documents/doc_801` to `/documents/doc_802` to read another user's file | Enforce object-level authorization rather than relying on login state alone |
| Stale permissions remaining active | Role is revoked, but the session/token still carries old claims | Apply refresh/revocation policies commensurate with business sensitivity |
| Ignoring account status | Disabled account can still call APIs | Check account and session/token against current policy |
| Confusing actor and represented user | Service logs audit entries as if the user called directly | Record actor, effective principal, delegated scopes, and decision source |

**Fail closed** means denying access when proof or attributes required to allow it are missing. **Deny by default** means denying a request unless an explicit `ALLOW` rule matches. For APIs, return `401 Unauthorized` when the request is not validly authenticated; once authenticated, insufficient permission typically returns `403 Forbidden`. Returning `404 Not Found` may be used to conceal resource existence under a consistent policy without leaking sensitive details.

## 9. Auditing and Testing

An audit record for an authorization check should store at minimum the data needed for traceability: timestamp, request/correlation ID, principal ID, actual actor if different, tenant, action, resource type/ID, `ALLOW`/`DENY` decision, and policy ID or policy version where appropriate. Avoid logging raw tokens, cookies, passwords, or unnecessary personal data.

For testing, prepare at least **two users, two tenants, and two documents** with different memberships and ownership relationships. Test the following scenarios on the **backend**:

| Scenario | Expected Outcome |
| --- | --- |
| Request without a valid session/token | No authenticated user principal is constructed; access denied |
| User has the right role in the tenant and the document belongs to that tenant | `ALLOW` if all relevant conditions are satisfied |
| Same user requests a document in another tenant | `DENY` |
| User changes the resource ID to someone else's document without permission | `DENY` |
| User alters `actorId`, `userId`, `role`, or `X-Tenant-Id` | No privilege escalation occurs |
| User is locked or membership is revoked | Request is denied according to the defined validity/revocation policy |
| User granted `document.read` calls `document.delete` | `DENY` unless independent delete permission exists |
| Service delegated only read access sends a delete request | `DENY`; audit still identifies both the service actor and the represented user |

Also test less obvious access paths: list endpoints, attachment downloads, previews, report exports, GraphQL queries, asynchronous jobs, and internal endpoints. UI-level permission checks are only for display experience; real enforcement must reside on the server or a trusted enforcement layer.

## 10. Scenario Exercise: One User, Two Roles

**Context:** Huy has internal user principal `usr_300`. Huy is a `document_editor` in tenant `alpha` and a `document_reader` in tenant `beta`. Document `doc_alpha_7` belongs to `alpha`, and document `doc_beta_9` belongs to `beta`. Policy allows editors to read/edit documents in their tenant and readers only to read. The API is protected by verified access tokens.

**Questions:**

1. Huy sends `PATCH /tenants/alpha/documents/doc_alpha_7`. What is the expected result?
2. Huy sends `PATCH /tenants/beta/documents/doc_beta_9`. Does the `document_editor` role in `alpha` permit the request?
3. Huy sends `GET /tenants/alpha/documents/doc_beta_9`. Even though Huy is a member of both tenants, how should the server decide?
4. Huy sends `X-User-Id: usr_1` and `role: tenant_admin` in the request. Where should the server obtain the effective ID and role?
5. An administrator revokes Huy's membership in `beta` after the access token was issued. What must the system consider?

**Suggested Answers:**

1. `ALLOW` if the account, membership, resource, and secondary conditions remain valid; `document_editor` in `alpha` has permission to update `alpha` documents under the scenario policy.
2. `DENY`: editor permissions in `alpha` do not apply in `beta`, where Huy is only a reader.
3. `DENY`: the tenant in the request does not match the actual tenant of `doc_beta_9`. Tenant boundaries must not be bypassed via document IDs.
4. From the verified identity and server-side authorization sources; ignore client-declared values as proof of user principal or privileges.
5. The policy must define when revocation takes effect and provide mechanisms to re-check membership or invalidate sessions/tokens/cached permissions accordingly. Do not assume that an unexpired token guarantees permissions remain valid.

## Summary

**A user principal is the human subject recognized by the system for authorization evaluation**, carrying a stable identifier and trusted relationships and attributes at request execution time. A successful user login is only the start of the check: the server must still evaluate **action**, **resource**, **tenant**, and **context**. A secure model keeps identity separate from permissions, scopes roles by tenant, enforces object-level authorization, controls on-behalf-of delegation, and records sufficient audit data to trace actions.
