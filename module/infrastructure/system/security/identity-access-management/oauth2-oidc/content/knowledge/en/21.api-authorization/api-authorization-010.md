# Testing When Authentication Succeeds Yet Access Must Be Denied

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module, successful authentication only indicates that a request is tied to a principal identified by the system through a trusted mechanism. It does not prove that the principal is allowed to perform every action or access every piece of data. The resource server must continue evaluating permissions for each operation based on principal, action, resource, and context.

For example, an employee has a valid access token with a valid signature, matching issuer and audience, unexpired lifetime, and the **invoices.read** scope. However, the employee requests to read an invoice belonging to another tenant or an invoice to which they have no access relationship. The API must deny the request even though authentication succeeded. If the API only checks that the token is valid and returns data by the caller-sent ID, the system can suffer from Broken Object Level Authorization (BOLA), commonly known under the IDOR risk category.

OAuth 2.0 provides authorization mechanisms and access tokens; OpenID Connect adds identity authentication. The resource server must validate the access token first, then apply authorization policies at the API, function, object, tenant, and field levels. This lesson applies to web, SPA, mobile, CLI, and service-to-service architectures, independent of Java, Spring, or Spring Security.

## 1. Successful Authentication Does Not Mean Permitted Access

Authentication answers: **under which identity is the request being made, and is the authentication proof valid?**

Authorization answers: **is that principal allowed to perform this action on this resource in the current context?**

The two steps are related but serve distinct purposes:

| Step | Question | Example outcome |
|---|---|---|
| Token validation | Was the access token issued by a trusted issuer and is it still valid? | Valid signature, iss, aud, exp |
| Authentication | Which principal does the request represent? | user-482 or workload billing-worker |
| Authorization | Does the principal have permission for the specific action and resource? | Allowed to read invoices of own tenant |
| Enforcement | Will the API execute or reject the request? | Allow, 403, or 404 per policy |

A request can pass token validation and authentication yet fail authorization. This is normal security behavior and must be tested intentionally.

Do not use a single `authenticated=true` flag as the sole condition to access all endpoints. Nor should the fact that the authorization server granted a scope be treated as proof that every object of that type belongs to the principal.

## 2. Example: Valid Token, Yet the Invoice Belongs to Another Tenant

Suppose employee An belongs to tenant northwind and holds a valid access token with the **invoices.read** scope. An calls:

~~~http
GET /v1/invoices/inv-9002 HTTP/1.1
Host: api.example.com
Authorization: Bearer VALID_ACCESS_TOKEN
~~~

Invoice inv-9002 exists, but belongs to tenant contoso. An's token is still valid and the invoices.read scope may be valid for the invoices API in general. However, the tenant isolation policy forbids An from reading Contoso's invoice.

The API must deny the request. If the API only checks the scope and queries the invoice by ID without checking the tenant, a user can swap the ID in the URL to read another organization's data.

The correct result is: **authentication succeeds, authorization fails, no data is returned**.

## 3. Processing Pipeline at the Resource Server

A protected API should clearly separate these steps:

~~~mermaid
flowchart TD
    A[HTTP request] --> B{Has valid credentials?}
    B -- No --> U[401 Unauthorized]
    B -- Yes --> C[Validate access token]
    C --> D{Valid token?}
    D -- No --> U
    D -- Yes --> E[Resolve trusted principal and context]
    E --> F[Load resource and action]
    F --> G[Evaluate authorization policy]
    G --> H{Permitted?}
    H -- Yes --> I[Perform operation]
    H -- No --> J[403 or 404 per policy]
    I --> K[Audit appropriate outcome]
    J --> K
~~~

The order matters:

1. Extract credentials per the mechanism supported by the endpoint.
2. Validate the access token: signature or introspection, issuer, audience, expiration, and profile.
3. Construct the principal from verified claims; never take identity from arbitrary caller-sent headers.
4. Identify the actual action and resource.
5. Evaluate policy using trusted attributes.
6. Execute the operation only if policy allows.
7. Log an appropriate audit event without logging tokens or secrets.

Never load or return sensitive data before completing permission checks. If the policy service is unavailable, decisions must follow fail-closed policy for sensitive resources rather than allowing by default.

## 4. Identifying the Right Principal

The principal is the entity whose permissions the system is evaluating. Depending on grant and token profile, the principal may be a user, a client/workload, or an actor performing an action on behalf of a user.

The resource server must extract the principal from the verified token and map it per the issuer contract:

- With delegated user access, subject typically represents the user or delegated principal.
- With the Client Credentials Grant, the token represents the client/workload, not automatically an end user.
- With token exchange or delegation, the system may have both subject and actor; understand the semantics of each claim per the agreed profile.

Never infer user ID from client ID. Never trust X-User-ID, X-Tenant-ID, X-Role, or similar headers if callers can send them themselves. If a gateway provides internal identity context, the backend may trust it only when the connection and gateway reside within a verified trust boundary and the gateway strips and overwrites client-sent values.

## 5. Token Validation Is the First Layer, Not the Final Decision

Before authorization, the resource server must validate the access token per issuer and token profile. Depending on format, this can include:

- JWT signature using trusted keys or introspection for opaque tokens.
- Exact issuer iss match.
- Audience aud intended for the API/resource server.
- Expiration exp, nbf, and required temporal claims.
- Algorithm and token type matching the profile.
- Scopes and permission claims from trusted sources.

Only afterward does the API use the verified principal and claims to evaluate permissions. If the token has the wrong audience, is expired, or has an invalid signature, that is a credential error and typically returns 401. If the token is valid yet the principal lacks permission on the resource, that is an authorization error and typically returns 403 or 404 per existence-hiding policy.

Never parse a JWT payload and treat role or tenant claims as trustworthy before verifying the signature. Never use an ID token in place of an access token for APIs.

## 6. Scope Does Not Replace Per-Object Authorization

Scope describes the permission group granted to a client for a resource server. For example:

~~~text
invoices.read
invoices.create
invoices.approve
invoices.export
~~~

Scope can indicate the client is allowed to invoke invoice-reading functionality in general. It usually does not fully express whether the user is allowed to read invoice number 9002, which tenant's invoices, or which fields may be viewed.

Permission layers can be visualized as:

| Layer | Example |
|---|---|
| OAuth scope | invoices.read |
| API/function permission | Allowed to call the invoice-reading endpoint |
| Object-level permission | Allowed to read invoice inv-9002 |
| Tenant boundary | Invoice belongs to the principal's tenant |
| Field-level permission | Allowed to view total amount but not bank account details |
| Contextual policy | Allowed to download data only when device satisfies policy |

Scope is one signal in an authorization decision, not the complete decision. The API must combine scopes with internal permissions, data relationships, and request context.

## 7. RBAC: Role-Based Access Control

Role-Based Access Control (RBAC) assigns users or workloads to roles; roles map to sets of permissions. For example:

| Role | Illustrative permissions |
|---|---|
| invoice-reader | Read invoices within assigned scope |
| invoice-approver | Approve invoices within limits |
| finance-admin | Administer financial configurations within tenant |
| support-agent | View restricted support information |

RBAC helps manage permissions by functional group, yet roles do not solve every condition on their own. Two people holding the same invoice-reader role may still only be allowed to read data belonging to different tenants or projects.

Check roles from trusted sources, determine the scope of role assignment, and avoid global roles in multi-tenant applications. Never grant admin privileges simply because of a role name or claim self-asserted by the client.

## 8. ABAC: Attribute-Based Access Control

Attribute-Based Access Control (ABAC) evaluates permissions based on attributes of the principal, resource, action, and environment.

Example invoice-reading policy:

~~~text
ALLOW read invoice WHEN
  principal.status == "active"
  AND principal.tenant_id == resource.tenant_id
  AND action == "read"
  AND resource.classification <= principal.clearance
  AND environment.request_time within allowed_hours
~~~

Attributes can include:

- Principal: tenant, department, employment status, clearance.
- Resource: owner, tenant, classification, status, amount.
- Action: read, update, approve, export.
- Environment: time, network zone, device posture, risk level.

ABAC is more flexible than roles alone, but depends on attribute data quality. Attributes must come from trusted sources, be updated, and be validated. Never use IP or user-agent as sole proof of identity or device.

## 9. ReBAC: Relationship-Based Access Control

Relationship-Based Access Control (ReBAC) evaluates permissions based on relationships between the principal and resource. Examples:

- A project creator has permission to manage that project.
- Group members can read the group's documents.
- Assigned reviewers can view records pending approval.
- An employee's manager can view certain work information per policy.

Relationships must be retrieved from authoritative data and checked when needed. Never trust relationships sent by the client in the request. A user ID present in a URL does not prove the current user is the owner.

RBAC, ABAC, and ReBAC can be combined. Roles determine action categories, attributes restrict tenants or states, and relationships determine whether the principal has a connection to the specific object.

## 10. Object-Level Authorization and BOLA

Object-level authorization checks permissions on each individual data object. This layer is required for APIs accepting IDs in path, query, or body.

Example endpoint:

~~~http
GET /v1/projects/project-73/documents/doc-18
~~~

Before returning the document, the API must verify:

1. The principal is authenticated and the token targets the API.
2. The principal has document-reading permission per scope/role.
3. The document exists within the exact project.
4. The project belongs to a tenant the principal is permitted to access.
5. The principal is a member, owner, or holds a policy-permitted relationship.
6. The document's state does not prohibit access.

Never rely on unpredictable IDs. UUIDs, random numbers, or long IDs do not replace authorization. BOLA occurs when a caller can change an ID to access an object they are not permitted to view or modify.

A safe implementation pattern is querying the resource with tenant/ownership predicates bound, or loading the resource and invoking the policy engine before returning data. Either way, ensure no alternative code path bypasses the check.

## 11. Function-Level Authorization and BFLA

Function-level authorization checks whether the principal is permitted to invoke a function. For example, an administrative endpoint may require a special role or permission:

~~~http
POST /v1/admin/users/user-82/disable
Authorization: Bearer VALID_ACCESS_TOKEN
~~~

An employee with a valid token and the users.read scope must not automatically be able to call the disable-user function. The API must verify functional permissions, administrative scope, and tenant.

Broken Function Level Authorization (BFLA) occurs when an API protects some routes while overlooking administrative routes, internal endpoints, or other HTTP methods. Catalog all routes/actions and enforce permissions consistently across every entry point, including REST, GraphQL, RPC, batch, and background operations.

Never merely hide admin buttons in the frontend. Clients can call endpoints directly; enforcement must reside on the server.

## 12. Tenant Isolation Is an Authorization Condition

In multi-tenant applications, a principal is usually permitted to access data only in one or a few granted tenants. Tenant context must come from verified tokens, trusted sessions, or server-side mappings; never trust caller-chosen tenant IDs.

Example:

~~~text
principal.tenant_id = "northwind"
resource.tenant_id  = "contoso"

decision = DENY
~~~

Tenant checks must apply across every access path:

- Direct queries by object ID.
- Search, filter, export, and report.
- Batch updates or bulk deletes.
- File downloads and object storage.
- GraphQL nested resolvers.
- Background jobs and event consumers.
- Cache keys and materialized data.

If tenant checks exist only on the list page while missing on the detail endpoint, an attacker can call the detail endpoint directly with another tenant's ID. Tenant isolation must be enforced consistently across the API and appropriate data layers.

## 13. Field-Level Authorization and Sensitive Data

A principal may be allowed to read an object without being allowed to view every field of that object. For instance, support staff may view invoice status and transaction ID, while being barred from viewing bank account details or sensitive identity data.

Field-level authorization can be implemented via:

- Response projections selecting only permitted fields.
- Masking or redaction of sensitive fields.
- Separate endpoints or views per permission group.
- Policies checking each field for a specific action.
- Disallowing mass assignment on privileged fields.

Never return the entire object and rely on the frontend to hide certain fields. Data sent to the client can be read through developer tools or direct requests.

## 14. Deny by Default and the Principle of Least Privilege

Authorization should follow **deny by default**: if no explicit allow policy applies, the request is denied. Missing roles, policy service errors, missing attributes, or indeterminate relationship data must never turn into default access.

Principles:

- Grant only the minimum permissions needed for the action and resource.
- Separate read, create, update, delete, approve, and export permissions.
- Avoid wildcard or admin scopes unless necessary.
- Every new endpoint must have an explicit policy before exposure.
- Non-matching policies or missing attributes must resolve to denial.
- Admin and break-glass accounts require dedicated controls, audits, and time bounds.

When multiple rules exist, define a clear precedence order. A common pattern is that explicit deny overrides allow; if there is no valid allow, deny. Avoid ambiguous additive logic where a broad rule accidentally overrides a specific restriction.

## 15. PEP, PDP, and Attribute Sources

In systems with many APIs and complex policies, roles can be separated:

- **Policy Enforcement Point (PEP):** enforcement point at the API/gateway where requests are allowed or denied.
- **Policy Decision Point (PDP):** component evaluating policies and returning decisions.
- **Policy Administration Point (PAP):** place where policies are managed, versioned, and distributed.
- **Policy Information Point (PIP):** source providing principal, resource, and context attributes.

~~~mermaid
flowchart LR
    C[Client request] --> PEP[PEP at API]
    PEP -->|principal, action, resource, context| PDP[PDP]
    PDP <--> PIP[PIP: trusted attribute data]
    PAP[PAP: managed policy] --> PDP
    PDP -->|allow / deny| PEP
    PEP -->|allow| R[Execute operation]
    PEP -->|deny| E[401/403/404 per policy]
~~~

Not every system is required to deploy a standalone policy engine. Small APIs can implement policies inside the application. Regardless of architecture, clearly identify where permission decisions are made and ensure every access path passes through the enforcement point.

If the PDP or attribute source is unavailable, policy must specify behavior explicitly. For sensitive data, failing closed is usually preferable to permitting access for availability.

## 16. Checking Permissions Before Returning Data or Executing Side Effects

Authorization must happen before sensitive data is returned or an action is executed. Do not check only on the screen, parent route, or first step of a workflow.

Example for an approval operation:

1. Validate access token.
2. Identify principal and tenant.
3. Load record to approve within tenant scope.
4. Check principal holds invoices.approve permission.
5. Check principal has approver relationship to the record.
6. Check invoice status is pending approval.
7. Check approval limit or separation-of-duties rules.
8. Perform update inside a transaction.
9. Record an audit event.

If any policy step fails, never execute partial side effects before returning an error. For batch operations, define all-or-nothing vs. partial-result semantics clearly and prevent responses from disclosing data of denied objects.

## 17. TOCTOU and Race Conditions in Authorization

Time-of-check to time-of-use (TOCTOU) occurs when permissions or resource state change between the check and the action execution. For instance, the API checks that the user is an approver, yet membership is revoked before the update; or invoice status changes concurrently.

For sensitive operations:

- Perform checks and updates within the same transaction when possible.
- Use row-level locks, optimistic concurrency, or appropriate version checks.
- Re-verify critical state at commit time.
- Do not cache decisions too long if memberships or tenant mappings can change rapidly.
- Ensure asynchronous jobs re-check permissions or use authorization contexts issued with explicit lifetimes and scopes.

Never rely on stale authorization results indefinitely. Permissions can be revoked, users can switch tenants, or resources can change owners.

## 18. Authorization for Background Jobs and Service-to-Service

A user-initiated request may enqueue a background job. When the job runs later, the system must know whom the job represents and what it is permitted to do.

Two common models:

- **Workload action:** the job runs under a service principal's permissions, e.g., invoice-worker processing batches per workload scope.
- **Delegated action:** the job executes on behalf of a user; must retain verified actor/subject context, purpose, resource, and time bounds.

Never store a caller-sent user ID and treat it as proof of authorization for a job. Never turn a user's access token into a shared credential for long-running workers. Use appropriate delegation or token exchange mechanisms if supported; otherwise, design server-side authorization records with explicit origin, scope, and expiry.

The resource server must distinguish workload principals from end-user principals. A Client Credentials token does not by itself prove a user requested or consented to an operation.

## 19. 401, 403, and 404 When Denying Access

HTTP status codes should reflect the exact error type:

| Status | Common use case | Meaning |
|---|---|---|
| 401 Unauthorized | Missing credentials, invalid/expired token, or unverifiable token | Request has not been authenticated with valid credentials |
| 403 Forbidden | Valid token, yet principal lacks permission | Principal identified, but policy denies |
| 404 Not Found | Resource does not exist or policy intentionally conceals existence | Caller receives no information about the object |

The name 401 includes "Unauthorized", yet in HTTP semantics it generally indicates an authentication error. 403 fits when authentication succeeds but authorization is denied.

Some systems return 404 for objects whose existence the caller is not allowed to know, to prevent enumeration. This must be consistent; never return 404 for cross-tenant objects while returning 403 for in-tenant objects in a way that leaks sensitive information.

For Bearer tokens, if the error is an invalid token, WWW-Authenticate with error=invalid_token can be used. If the token is valid but lacks scope, RFC 6750 defines insufficient_scope alongside a 403 response. For object-level or tenant-level policies, return a generic message without exposing detailed reasons to the caller.

## 20. Error Messages and Audits Without Data Leakage

Client-facing messages should be sufficient for handling without exposing internal details:

~~~json
{
  "error": "access_denied",
  "message": "You do not have permission to perform this operation.",
  "request_id": "req-7f91"
}
~~~

Never return details such as:

- "This invoice belongs to tenant Contoso" if the caller is not permitted to know that tenant exists.
- The name or email of the denied object's owner.
- Internal role lists or policy expressions.
- Sensitive claims inside access tokens.
- Table names, queries, stack traces, or internal paths.

Server-side audit logs may record principal reference, action, resource reference, policy version, decision, reason code, request ID, and timestamp. Never log access tokens, refresh tokens, or secrets. Protect audit logs against unauthorized tampering and restrict read access.

## 21. Caching Authorization Decisions Safely

Caching can improve performance when policy engines or membership stores are remote. However, cache keys must include factors affecting the decision, such as principal, action, resource, tenant, and policy version.

Risks:

- Sharing user A's decision with user B.
- Caching allow after membership or role revocation.
- Omitting tenant from the cache key.
- Failing to invalidate when owner/resource state changes.
- Caching decisions solely by route without object ID.
- Using stale decisions for sensitive operations.

Use short TTLs, versioned policies, event invalidation, or bypass caching for sensitive operations. On cache misses or indeterminate policy state, apply deny-by-default per policy.

## 22. Negative Test Suite: Authentication Succeeds Yet Must Be Denied

Authorization testing should focus on cases with valid tokens yet insufficient permissions. Example matrix:

| Principal | Token | Resource/action | Expected result |
|---|---|---|---|
| User A | Valid, invoices.read | Read invoice in tenant A | Allow if policy permits |
| User A | Valid, invoices.read | Read invoice in tenant B | Deny |
| User A | Valid, invoices.read | Cancel invoice | Deny |
| User A | Valid, invoices.approve | Approve unassigned invoice | Deny |
| User B | Valid, same role | Read User A's private document | Deny if no relationship |
| Workload X | Valid client token | Call user-only endpoint | Deny |
| User A | Valid token | Call admin endpoint | Deny without admin permission |
| User A | Valid token | Read sensitive data field | Deny or mask per policy |
| User A | Valid token | Access resource after membership revoked | Deny |
| User A | Valid token | Call endpoint lacking explicit policy | Deny |

Test REST, GraphQL, RPC, batch, export, file downloads, and background jobs alike. Test directly with an HTTP client, not only via the frontend UI.

## 23. End-to-End Example: API Denies a User Holding a Valid Token

An signed in via OIDC and obtained a valid access token for billing-api with the invoices.read scope. An calls the endpoint to read invoice inv-9002. The resource server successfully validates signature, issuer, audience, and expiration. The principal is mapped to user-482, tenant northwind.

The API loads the invoice and sees the record belongs to tenant contoso. Policy requires principal and resource to share the same tenant, so the PDP returns deny. The PEP returns no data, logs an audit event with reason code TENANT_MISMATCH, and returns 404 per object-hiding policy.

If An calls the invoice approval endpoint, the invoices.read scope is insufficient for the approve action; the API returns 403. If An sends an expired token, the API returns 401 before running authorization policy. The three scenarios produce different outcomes because the failures occur at different layers.

## 24. API Authorization Implementation Checklist

Before deploying an API to production, confirm:

- [ ] Token validation and authorization are two separate steps.
- [ ] Principal is derived from verified tokens or internal context with a clear trust boundary.
- [ ] User principals, client/workload principals, and delegated actors are distinguished.
- [ ] Every endpoint, method, GraphQL resolver, RPC, and batch operation has a policy.
- [ ] Both function-level and object-level authorization are enforced.
- [ ] Scope is never used in place of ownership, tenant, or relationship checks.
- [ ] Tenant context comes from a trusted source; caller-asserted tenant IDs are never trusted.
- [ ] Sensitive fields are filtered/masked on the server before returning responses.
- [ ] Authorization uses deny-by-default and handles policy/attribute service unavailability explicitly.
- [ ] RBAC, ABAC, or ReBAC is chosen per requirements and uses trusted-source attributes.
- [ ] Permission checks occur before reading/returning sensitive data or executing side effects.
- [ ] Sensitive operations handle TOCTOU and race conditions.
- [ ] Background jobs retain accurate verified workload or delegated contexts.
- [ ] 401, 403, and 404 are used consistently without leaking resource existence.
- [ ] Audit logs record decisions and reason codes without logging tokens or secrets.
- [ ] Cache keys include principal, action, resource, tenant, and policy version when needed.
- [ ] Negative tests cover valid tokens with wrong tenant, wrong owner, wrong action, missing role/scope, and sensitive field access.

## 25. Key Takeaways

- Successful authentication only identifies the principal; authorization must still decide permissions for each action and resource.
- A valid token with the right issuer and audience does not mean the principal can access every object.
- Scopes are typically API/resource-level permissions; object-level, tenant-level, and field-level checks are also required.
- RBAC, ABAC, and ReBAC can be combined to express roles, attributes, and relationships.
- BOLA/IDOR occurs when callers swap object IDs and the API fails to check permissions on the actual object.
- BFLA occurs when sensitive endpoints/functions lack full enforcement.
- Deny by default: missing policies, missing attributes, or policy engine errors must never turn into allow.
- Never trust caller-sent user IDs, roles, tenants, or ownership.
- 401 is for invalid credentials; 403 is for recognized principals lacking permission; 404 can conceal resources per policy.
- Permission checks must cover APIs, batch, exports, files, background jobs, and asynchronous operations.
- Intentional negative tests with valid tokens and wrong permissions are essential.

When designing APIs, test two questions separately: whether the token is valid and who the principal is; then whether the principal is allowed to perform the action on the specific resource within the current tenant and context. Keeping the two decisions independent, enforcing them on the server, and testing denied cases will prevent a valid identity from unintentionally turning into overly broad access.