# API Authorization by Scope, Object, and Tenant

A valid access token alone is not enough to authorize every request to an API. The Resource Server (RS) must decide whether the principal is allowed to invoke that kind of API, whether the principal is allowed to act on the specific object, and whether that object belongs to a tenant the principal is permitted to access. These three layers are commonly referred to as **scope**, **object**, and **tenant** authorization.

Scopes describe the groups of actions a client is allowed to request on an API, such as `invoices.read` or `orders.cancel`. Object authorization decides whether the principal has permission on a specific record—for example, a user can read only their own invoices or projects they belong to. Tenant isolation keeps data and operations within organizational/customer boundaries; a user from Tenant A cannot access Tenant B's resources merely by changing an ID in a URL or header.

The final decision typically must satisfy multiple conditions simultaneously: the token is verified, the audience matches, the scope is sufficient, the principal has a relationship/permission on the object, and the tenant context matches the tenant owning the resource. If the system checks only scopes at an API gateway or compares only `tenant_id` in the request, it can still suffer from Broken Object Level Authorization (BOLA/IDOR) or cross-tenant data leaks.

This lesson falls within the general OAuth 2.0 and OpenID Connect (OIDC) scope for web apps, SPAs, native apps, APIs, gateways, and workloads. The content does not depend on Java, Spring, or Spring Security.

## 1. Three Authorization Layers Answer Three Different Questions

| Layer | Question | Example | Common Source of Decision |
| --- | --- | --- | --- |
| Scope/API permission | Which API types or actions may the client call? | `invoices.read`, `payments.create` | Access token issued by AS, client registration, and grant/consent. |
| Object-level authorization | Which specific objects may the principal act upon? | User may read invoice `inv-100` but not `inv-200`. | Ownership, membership, relationships, attributes, and business policy. |
| Tenant isolation | Which tenant owns the object, and may the principal operate in that tenant? | Token with Tenant A context may not access an invoice belonging to Tenant B. | Resource ownership, tenant membership/assignment, and tenant policy. |

The three layers complement one another:

- Valid scope but object not permitted for principal: deny.
- Object belongs to principal but tenant is disallowed: deny.
- Valid tenant but token lacks scope for the action: deny.
- Invalid token or token not intended for the API: stop at token validation.

### 1.1. Scope Does Not Grant Access to Every Object

`invoices.read` typically means the client is allowed to call the invoice-reading API within the scope of the grant. It does not mean the user may read every invoice of every customer. The RS must continue checking tenant, ownership, membership, and policy on each invoice.

### 1.2. Tenant Claims Are Not Membership Databases

A tenant claim in a token describes context according to the issuer's semantics. It does not necessarily reflect the latest membership state and does not prove the user has permissions on every record in the tenant. Membership may be revoked or roles may change while a JWT remains unexpired.

### 1.3. Object IDs Are Not Proof of Permission

Long UUIDs or hard-to-guess IDs only reduce resource guessability. Attackers can obtain IDs from responses, browser history, logs, or another user. APIs must check object permissions regardless of whether IDs are unpredictable.

## 2. Verify Access Tokens Before Authorizing

Before using `sub`, `scope`, `tenant_id`, `roles`, or `client_id` claims, the RS must verify the access token per its configured profile.

For JWT access tokens, checks typically include:

- Valid signature using a key from a trusted issuer.
- Signing algorithm in the allowlist; never let tokens select disallowed algorithms.
- `iss` matches the configured issuer exactly.
- `aud` contains the identifier of the API handling the request.
- `exp`, `nbf`, and time conditions are valid.
- Token type/profile matches the access token expected by the API.
- Required profile claims are present with the right data types.

For opaque tokens, the RS may use introspection or an AS-supported status mechanism. Never decode a token string and trust derived fields without verifying its status.

### 2.1. Access Tokens and ID Tokens Have Different Purposes

Access tokens are meant for Resource Servers to decide API access. OIDC ID tokens are assertions about authentication outcomes meant for OIDC clients. An RS should never accept an ID token in place of an access token simply because the ID token has a valid signature or contains `sub`.

ID tokens carry audiences meant for the login client; access tokens need audiences meant for the API. Using the wrong token type leads to token substitution and trust-boundary confusion.

### 2.2. Audience Must Match the API

An access token issued for `orders-api` is not automatically valid for `billing-api`. The RS must check the actual audience in the token/introspection response rather than inferring it from the URL, `Host` header, or client-sent parameters.

### 2.3. Scope Claims May Have Different Names Across Issuers

OAuth defines the `scope` parameter in authorization/token requests and space-delimited scope strings. Inside an access token, an issuer may use `scope`, `scp`, or a profile-specific structure. The RS must follow the issuer's contract rather than assuming all JWTs use identical claim names or formats.

Never use the scopes requested by the client in the authorization request as proof of permission. Check the actual scopes granted by the AS in the access token or introspection response.

## 3. Scope: Permissions at the API/Action Level

Scopes are permission identifiers requested by the client and optionally granted by the AS based on client registration, grant, consent, and policy. Scopes are typically broad enough to describe API action categories rather than encoding every business condition on a single record.

Examples:

| Scope | Possible Agreed API Meaning |
| --- | --- |
| `invoices.read` | Call API to read invoices. |
| `invoices.export` | Request invoice export per policy. |
| `invoices.approve` | Request invoice approval action. |
| `payments.create` | Create a payment request. |
| `payments.cancel` | Cancel a payment if policy allows. |
| `users.manage` | Call user-management APIs within granted scope. |

Names are examples only. Avoid misleading names like `admin` without stating scope. `users.manage` might represent user management within one tenant rather than platform-wide administration.

### 3.1. Requested Scopes vs. Granted Scopes

A client might request:

~~~text
scope=openid profile invoices.read invoices.export
~~~

The AS might grant only:

~~~text
scope=invoices.read
~~~

The RS must use the granted permission set, not the list requested by the client. If a request attempts an export while the token holds only `invoices.read`, the API must deny the export action.

### 3.2. Scopes and Consent

Consent authorizes the client to access a range of data/actions per the grant. Consent does not replace the user's permissions on objects or tenant memberships. A user may consent to a client calling `documents.read`, yet may still read only documents in projects and tenants where the user has access.

Nor does consent guarantee all future requests remain valid. Grants can be revoked; memberships can change; objects can transition states; policies may require step-up authentication for specific actions.

### 3.3. Overly Broad Scopes and Wildcards

Avoid issuing broad scopes like `admin`, `all`, or `*` to ordinary clients without specific need and policy. Overly broad scopes increase blast radius when tokens leak and obscure permission checks.

Overly granular per-object scopes can also bloat tokens, complicate consent, and hinder updates. Scopes should generally describe API/action levels cleanly; object-level policy is enforced at the RS.

## 4. Distinguishing Delegated Permissions and Application Permissions

An OAuth access token can represent user-delegated permissions or a workload's application permissions.

| Principal Type | Meaning | Additional Checks |
| --- | --- | --- |
| Delegated user | Client calls API on behalf of an authenticated/authorizing user. | Granted scopes, user membership, ownership, and user policy. |
| Application/workload | Service calls API using its application identity, typically via Client Credentials. | Client identity, application permissions, workload tenant assignment, and resource policy. |
| Delegated downstream actor | Backend calls another API carrying user and service/actor context. | Subject, actor/delegation semantics, audience, and permissions along the call chain. |
| Platform operator | Operations personnel holding cross-tenant support permissions under separate procedures. | Step-up, ticket/approval, target tenant, expiration, and audit. |

Never treat `client_id` as a user ID or tenant ID. Never use broad application permissions to bypass the permissions of the user who initiated the request. If a backend calls an API on a user's behalf, preserve delegated context or use token exchange/OBO per AS policy.

## 5. Object-Level Authorization

Object-level authorization decides what a principal may do to a specific object. An object can be an invoice, order, document, project, user profile, payment, or any identifiable record.

A policy can evaluate:

- Ownership: user owns the object.
- Membership: user belongs to the project/workspace containing the object.
- Relationship: object was shared with the user or user has a relationship to the owner.
- Attribute: object has an eligible status, classification, or sensitivity level.
- Role: user holds a specific role within an organization or project.
- Context: time, authentication assurance level, device, or workflow state.

### 5.1. Example: Permission to Read an Invoice

A user may call the invoice read API if:

1. The token is valid and audience is `billing-api`.
2. The token contains scope `invoices.read`.
3. The user has active membership in the tenant owning the invoice.
4. The user holds a role or relationship permitting reading that invoice.
5. The invoice is in a state that policy allows reading.

Having only the `invoices.read` scope is insufficient.

### 5.2. BOLA/IDOR

Broken Object Level Authorization (BOLA), often called IDOR in classic examples, occurs when an API verifies the caller may invoke the endpoint without verifying the caller has permission on the specified object.

Insecure example:

~~~http
GET /api/invoices/inv-2002
Authorization: Bearer TOKEN_WITH_INVOICES_READ
~~~

The API validates the token and scope, then returns invoice `inv-2002` without checking tenant or ownership. An attacker can swap the ID from their own invoice to someone else's invoice.

Mitigations:

- Load objects scoped to the verified principal/tenant context.
- Check ownership, membership, or relationship on the object.
- Enforce authorization on every individual object in bulk requests.
- Never rely on unguessable IDs.
- Protect not only GET endpoints; check update, delete, export, approve, and secondary actions.

### 5.3. Checking Permissions Per Action

Read permission does not imply update, delete, or approval permission. An object can have separate policies per action:

| Action | Example Condition |
| --- | --- |
| Read | User belongs to tenant and has a relationship permitting viewing the object. |
| Update | User is owner/editor, object is unlocked, and fields are editable. |
| Delete | User has object management rights and object state allows deletion. |
| Approve | User holds approver role and is not the transaction creator when separation-of-duties applies. |
| Export | Export scope granted, user has rights across the entire object set, and data is exportable. |

Never infer permissions mechanically from HTTP methods. For instance, POST may create an object, execute a payment, or trigger a sensitive action; policy must follow API semantics.

## 6. Tenant Isolation

A tenant is an organizational/customer/workspace boundary. In multi-tenant SaaS, APIs must prevent a principal in Tenant A from reading or modifying Tenant B's data.

Distinguish:

- **Home tenant:** where the identity is managed or signed in.
- **Active tenant / context tenant:** the tenant the user has currently selected as working context.
- **Resource tenant:** the tenant owning the object being accessed.
- **Client / workload tenant:** the tenant or organization bound to an application/service principal.
- **Platform operator context:** cross-tenant operational access governed by dedicated policy.

A claim named `tenant_id`, `tid`, `org_id`, or `organization` only carries meaning according to the issuer/profile. Never assume by default that the home tenant equals the resource tenant.

### 6.1. Tenant Claims Do Not Grant Permission on Their Own

A token might contain:

~~~json
{
  "iss": "https://identity.example.com",
  "sub": "user-1842",
  "aud": "billing-api",
  "scope": "invoices.read",
  "tenant_id": "tenant-alpha",
  "exp": 1796400000
}
~~~

The `tenant_id` claim may represent an issuer-asserted context. The RS must still determine which tenant actually owns the invoice from authoritative data and verify current membership/policy.

### 6.2. Tenant Values in Requests Are Input Only

The following values are not proof of authorization:

- `/tenants/{tenantId}/...` in the path.
- `X-Tenant-ID` in headers.
- `tenantId` in a JSON body.
- `organization` query parameter.

They may be used for routing or selecting context. The server must verify the principal is permitted to access that tenant and that the object actually belongs to that tenant.

### 6.3. Binding Resource Tenant

For simple tenant-scoped operations, policy may require:

~~~text
token.tenant_id == resource.tenant_id
~~~

However, not every system has a single tenant claim or allows simple equality only. Users may hold memberships across multiple tenants; workloads may be assigned sets of tenants; operators may hold temporary support access. Exceptions must be explicitly modeled and audited.

### 6.4. Determining Tenant from Authoritative Data

Do not derive resource tenant solely from the path. Load the object and determine ownership from the record or protected relationships. A tenant filter can be included directly in the query:

~~~sql
SELECT id, tenant_id, status, total
FROM invoices
WHERE id = :invoice_id
  AND tenant_id = :authorized_tenant_id;
~~~

`:authorized_tenant_id` must be a server-verified context per policy, never an unchecked header or body value. For objects that do not exist or fall outside the caller's permissions, APIs may return 404 to avoid disclosing existence, depending on policy.

## 7. Combining Scope, Object, and Tenant in One Decision

An allow decision can be expressed logically as:

~~~text
ALLOW =
    token_is_valid
    AND token_audience_matches_api
    AND required_scope_is_granted
    AND principal_is_active
    AND tenant_context_allows_resource_tenant
    AND principal_has_relationship_or_permission_on_object
    AND action_is_allowed_for_object_state
~~~

Every mandatory condition must pass. If data required for the decision is missing, deny by default rather than assuming allow.

### 7.1. Invoice Policy Example

~~~text
function canReadInvoice(principal, token, invoice):
    if not token.hasScope("invoices.read"):
        return DENY

    if not principal.isActive:
        return DENY

    resourceTenant = invoice.tenantId

    if not tenantMembership.isActive(principal.subject, resourceTenant):
        return DENY

    if not tenantPolicy.allows(principal, resourceTenant):
        return DENY

    if not relationshipPolicy.canRead(principal, invoice):
        return DENY

    if invoice.status == "sealed" and not principal.hasRole(resourceTenant, "auditor"):
        return DENY

    return ALLOW
~~~

This is illustrative pseudocode. Real systems must specify membership data sources, cache freshness, scope semantics, and concrete policy evaluators.

### 7.2. Decision Flow at the RS

~~~mermaid
flowchart TD
    A[API request] --> B[Verify access token]
    B -->|Invalid signature, issuer, audience, or expired| X[401 Unauthorized]
    B -->|Valid| C[Check API scope/action]
    C -->|Missing scope| Y[403 Forbidden]
    C -->|Sufficient scope| D[Load object from trusted data source]
    D --> E[Determine resource tenant]
    E --> F[Check tenant membership/context]
    F -->|Not permitted| Z[Deny per policy]
    F -->|Permitted| G[Check ownership/relationship/attributes]
    G -->|Not permitted| Z
    G -->|Permitted| H[Check state/action policy]
    H -->|Not permitted| Z
    H -->|Permitted| I[Execute within tenant scope and audit]
~~~

## 8. Designing Scopes for APIs

Scopes should be clear enough for clients and RSs to understand permissions without trying to replace all business policies.

### 8.1. Scopes by Resource and Action

A readable naming convention:

~~~text
orders.read
orders.create
orders.update
orders.cancel
invoices.read
invoices.export
payments.create
payments.approve
users.read
users.manage
~~~

Names are examples only. Avoid misleading names like `admin` without specifying scope. `users.manage` may signify managing users within one tenant rather than platform-wide administration.

### 8.2. Endpoint-to-Scope Mapping Table

| API | Method/action | Minimum Scope | Additional Object/Tenant Checks |
| --- | --- | --- | --- |
| `/invoices` | GET list | `invoices.read` | Return only invoices in the tenant and object set the caller may view. |
| `/invoices/{id}` | GET | `invoices.read` | Check invoice ownership, membership, and status. |
| `/invoices/{id}` | PATCH | `invoices.update` | Check editor/owner, field allowlist, and status. |
| `/invoices/{id}/export` | POST | `invoices.export` | Check export permission on each invoice and data limits. |
| `/payments` | POST | `payments.create` | Check source account, limits, tenant, and workflow. |
| `/payments/{id}/approve` | POST | `payments.approve` | Check approver, separation-of-duties, and payment state. |
| `/users/{id}` | GET | `users.read` | Check tenant membership and profile view rights. |
| `/users/{id}` | PATCH | `users.manage` | Check tenant admin and modifiable fields. |

An API may require multiple scopes or permissions; contracts must specify AND/OR logic. Never let individual services interpret the same scope differently.

### 8.3. Scopes Are Not Roles

Scopes generally describe API permissions granted to a client. Roles describe a principal's function within an organization, tenant, or business domain. A role such as `billing-admin` may map to multiple API permissions, yet the RS still needs to know which tenant the role applies to and whether it remains active.

Avoid stuffing every business role into access tokens if roles are numerous or change frequently. Tokens can carry essential claims while fine-grained policies query server-side sources.

## 9. List APIs, Search, Exports, and Bulk Operations

Object-level authorization applies not only to single-ID endpoints. Endpoints returning lists or processing multiple objects must also filter by principal and tenant.

### 9.1. List and Search

A common flaw is protecting `GET /invoices/{id}` while letting `GET /invoices` return all invoices and filtering on the frontend. That still leaks data.

List/search must apply tenant and object filters directly in server-side queries. Pagination counts, facets, autocomplete, and search snippets can also leak cross-tenant data.

### 9.2. Bulk Operations

For requests carrying multiple IDs:

~~~json
{
  "invoice_ids": ["inv-100", "inv-101", "inv-900"]
}
~~~

The API must verify every object or run a query constrained by tenant/relationship across the entire set. Never check permission on the first object and assume the rest are valid.

If some objects are disallowed, the API needs explicit semantics: reject the entire batch (atomic) or return per-item results without disclosing the existence of unauthorized objects. Avoid responses that distinguish too specifically between "does not exist" and "exists in another tenant" when the threat model requires hiding existence.

### 9.3. Exports and Reports

Exports often aggregate data across many objects. Apply the same policy as list/read, enforce tenant boundaries, and prevent generating files containing unauthorized data. Signed download URLs must be generated after authorization checks, with short lifetimes and specific object scopes.

## 10. Updates, Mass Assignment, and Field-Level Authorization

Permission to update an object does not mean permission to update every field. APIs must allowlist fields by role, object state, and policy.

Dangerous request example:

~~~json
{
  "display_name": "New name",
  "tenant_id": "tenant-beta",
  "owner_id": "user-admin",
  "role": "tenant-admin",
  "status": "approved"
}
~~~

If the API binds the entire body to the persisted object, the caller can change their own tenant, owner, role, or approval status. That is a mass assignment / property-level authorization failure.

Mitigations:

- Accept only fields permitted for the current action.
- Exclude server-managed tenant/owner/role/state fields from general update inputs.
- Separate sensitive business actions into dedicated endpoints/commands with dedicated policies.
- Verify object state both before and after updates.
- Never trust `tenant_id` or `owner_id` in the body to determine permissions.

## 11. Tenant Switching and Multi-Tenant Permissions

A user may belong to multiple tenants with different roles. Selecting an active tenant changes the authorization context, not merely a UI label.

When a user switches from Tenant A to Tenant B:

1. Server verifies the user's membership in B is still active.
2. Client is permitted to request context/resource B per policy.
3. If needed, the AS issues a new token/context or performs token exchange per profile.
4. Client binds session and caches to context B.
5. Every subsequent request still verifies resource tenant and object policy.

Never allow switching tenants merely by altering `X-Tenant-ID`. If access tokens are tenant-specific, obtain an appropriate token from the AS. If a token allows multiple tenants, the RS must still verify membership for the selected tenant.

### 11.1. Cross-Tenant Operators

Platform operators may need to support customers across multiple tenants. This requires a separate principal and policy, never an automatic exception for tenant admin users.

Support access should include:

- Ticket/case reference and justification.
- Explicitly selected target tenant.
- Minimal scopes/actions, preferring read-only.
- Step-up authentication/MFA.
- Short duration with automatic expiration.
- Secondary approval for high-risk actions.
- Immutable auditing and post-incident review.

## 12. Service-to-Service Calls and Preserving User Context

A backend may receive a token from a frontend and call downstream APIs. If the backend swaps the user's token for a broad service token without passing or checking caller permissions, it can become a confused deputy.

### 12.1. Distinguishing Subject and Actor

In delegated flows, keep distinct:

- Subject: the user or principal on whose behalf the action runs.
- Actor/client: the service actually sending the downstream request.
- Audience/resource: the target API permitted to receive the token.
- Scope/permission: permissions granted for the downstream operation.

If the AS supports Token Exchange/OBO, the backend can exchange the incoming token for a token scoped to the downstream API per policy. The AS must validate the subject token, actor/client, target audience, scopes, and delegation rules.

### 12.2. Never Forward Tokens with Wrong Audience

A token intended for `orders-api` should not be forwarded verbatim to `billing-api`. The backend needs a token scoped to the target audience. Billing API must still check subject/actor semantics, scopes, tenant, and invoice ownership.

### 12.3. Workloads Without Users

With Client Credentials, the principal is a workload/service. The RS verifies client identity, application permissions, and tenant assignments. Never assume `sub` is always an end user or that a workload may access all tenants.

## 13. Policy Enforcement, Gateways, and Services

API gateways can enforce coarse-grained checks:

- Is the token valid?
- Does the audience match the gateway/API group?
- Are scopes sufficient to invoke the route?
- Are rate limits and quotas respected?

Services owning the data must enforce object/tenant authorization:

- Does the object belong to the right tenant?
- Does the principal have relationship/membership?
- Is the action permitted for the object's state?
- Which fields may be read/written?

A gateway cannot replace all business policies if it lacks object data and relationships. If a service trusts internal assertions from a gateway, authenticate the trust boundary, audience, signature/lifetime, and block external clients from spoofing internal headers.

### 13.1. PEP and PDP

- Policy Enforcement Point (PEP) is where requests are blocked or allowed through—such as API middleware, gateway, or service.
- Policy Decision Point (PDP) evaluates policies based on principal, action, resource, and context.

The PDP may be a policy library, centralized service, or domain logic inside a service. Whichever model is used, ensure PEPs enforce decisions across every access path and no secondary endpoint bypasses policy.

### 13.2. Deny by Default

If policy, required claims, membership, or resource ownership cannot be determined, deny. Never default to allow when the PDP times out or tenant membership cannot be read, unless a specifically evaluated and approved degradation policy applies to that case.

## 14. Caching Authorization Decisions

Caching can reduce load when membership and relationship lookups are expensive. Yet improper authorization caching can preserve stale access after a user is removed from a tenant or an object changes owner.

Authorization cache keys must include sufficient context, potentially:

- Issuer and subject/principal.
- Client/actor identity.
- Audience/resource API.
- Granted scopes/permissions.
- Tenant context and resource tenant.
- Resource ID and action.
- Policy version, membership version, or object version.

Never cache `allow` results solely by resource ID. Apply appropriate TTLs, invalidation when membership/role/object changes, and bounds on stale authorization. For sensitive actions, read current state or check versions before executing.

### 14.1. TOCTOU

Time-of-check to time-of-use bugs occur when permissions are checked and then object/membership state changes before the operation completes. For payments, approvals, or deletions, verify state and execute within a transaction or use appropriate versioning/locking.

## 15. Error Responses and Preventing Information Leaks

Typically:

- `401 Unauthorized`: token missing, invalid, expired, unverifiable, or not intended for the API.
- `403 Forbidden`: valid token lacking scope or principal lacking permission per policy.
- `404 Not Found`: may hide the existence of objects the caller is not allowed to know about.

API contracts must stay consistent. Never return details such as "invoice exists but belongs to Tenant Beta" if that discloses data. Internal audits should still record enough rationale for investigation without exposing raw tokens or sensitive data in responses.

## 16. Auditing and Observing Authorization Decisions

For sensitive decisions, audits should record:

- Issuer, client/application identity, and principal reference.
- Verified tenant context and resource tenant.
- Resource type/ID and action.
- Scope/permission decision.
- Policy version or decision reference.
- Allow/deny outcome and high-level reason.
- Request/correlation ID and timestamp.

Never log raw access tokens, refresh tokens, ID tokens, or cookies. Avoid logging full object bodies containing unnecessary PII or sensitive data.

Signals worth monitoring:

- A principal repeatedly probing unauthorized object IDs.
- A Tenant A token requesting Tenant B resources.
- Repeated missing-scope errors across a group of endpoints.
- Workloads accessing tenants outside their assignment.
- Unusual spikes in 403/404 rates after policy changes.
- List/export endpoints returning anomalous record counts.

Do not automatically treat every 403 as an attack; it may stem from a UI bug or ungranted permission. Correlate principal, client, tenant, resource, and frequency before alerting.

## 17. End-to-End Example: Reading an Invoice

Suppose user `user-1842` holds an access token with audience `billing-api`, scope `invoices.read`, and tenant context `tenant-alpha`. Request:

~~~http
GET /tenants/tenant-alpha/invoices/inv-9001 HTTP/1.1
Host: api.example.com
Authorization: Bearer ACCESS_TOKEN
~~~

The RS performs:

1. Verify token, issuer, audience, expiration, and token profile.
2. Verify actually granted scopes include `invoices.read`.
3. Load invoice `inv-9001` and determine resource tenant from the record.
4. Verify the path tenant matches the invoice's tenant.
5. Check the user's active membership in the tenant.
6. Check the user's relationship/role permits reading the invoice.
7. Check invoice state permits reading.
8. Return minimal required data and write an audit entry.

If an attacker changes the path to `tenant-beta` or swaps the invoice ID to an invoice in Beta, the request must be rejected. The token may still have a valid signature and scope; that does not make a cross-tenant request valid.

## 18. Scope, Object, and Tenant Test Matrix

| # | Scenario | Expected Result |
| --- | --- | --- |
| 1 | Valid token, right audience, sufficient scope, permitted object and tenant | Allow. |
| 2 | Expired token or invalid signature | 401; do not use claims for authorization. |
| 3 | Token has `invoices.read` scope while requesting export | Reject due to missing `invoices.export`. |
| 4 | Client requests broad scope while AS grants narrow scope | RS uses only actually granted scopes. |
| 5 | Valid scope but user lacks ownership/relationship on invoice | Reject. |
| 6 | Tenant Alpha token accesses invoice belonging to Beta | Reject; return no Beta data. |
| 7 | Path specifies Tenant Alpha while resource ID belongs to Beta | Reject or 404 per policy. |
| 8 | Client alters `X-Tenant-ID` from Alpha to Beta | Does not change authorization context. |
| 9 | User has viewer membership yet invokes approve action | Reject per role/action policy. |
| 10 | User removed from tenant after token issuance | Reject per membership freshness/revocation policy. |
| 11 | Token has right audience but is an ID token | RS rejects wrong token type/profile. |
| 12 | Token has sufficient scope but audience belongs to another API | 401/invalid token per contract. |
| 13 | List API has valid scope but query omits tenant filter | Test must catch cross-tenant data exposure. |
| 14 | Bulk request includes permitted and unpermitted objects | Handle per batch semantics; never leak unauthorized objects. |
| 15 | Update body includes `tenant_id`, `owner_id`, or `role` | Server ignores/rejects protected fields. |
| 16 | Export builds a file from multiple objects | Every object is checked for scope, object, and tenant. |
| 17 | Backend uses broad service token and drops caller permissions | Test must reject confused-deputy path. |
| 18 | Token exchange to downstream API with out-of-policy scope/audience | AS rejects or restricts granted permissions. |
| 19 | Cached allow created prior to membership revocation | Cache invalidation/TTL prevents stale access past bounds. |
| 20 | Object transfers tenant between check and update | Transaction/version check prevents cross-tenant mutation. |
| 21 | Platform operator holds valid ticket, step-up, and temporary right-tenant access | Allowed strictly within scope/duration and audited. |
| 22 | Principal probes multiple unauthorized IDs | Denied, audited, and anomalous behavior detected. |

## 19. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Checking only token validity | Valid tokens can still access other objects/tenants. | Check scope, object, and tenant independently. |
| Treating scopes as ownership | User can call API without having rights to the record. | Check relationship/attributes on every object. |
| Using generic tenant-less roles | Tenant admin may be treated as platform admin. | Define role semantics and tenant context. |
| Trusting tenant IDs in URL/header/body | Caller can switch tenants by editing the request. | Verify tenant context and resource ownership server-side. |
| Protecting only GET detail endpoints | List/search/export/bulk still leak data. | Enforce policies across every data access path. |
| Relying on UUIDs instead of authorization | Attackers can still obtain IDs from other sources. | Check permissions regardless of ID predictability. |
| Substituting application permissions for user permissions | Backend becomes a confused deputy. | Preserve delegated subject/actor or policy-governed token exchange. |
| Omitting tenant filters in DB/cache/search | Cross-tenant data may be returned accidentally. | Tenant-aware queries and namespacing across all data layers. |
| Caching allow decisions too long | Revoked memberships/roles remain effective. | TTLs, versioning, and invalidation. |
| Updating sensitive fields from request body | Caller alters owner, tenant, role, or status. | Field allowlists and field-level authorization. |
| Skipping per-item checks in bulk requests | One valid object opens the door to unauthorized ones. | Authorize each object or run constrained queries. |
| Returning overly verbose errors | Discloses existence of objects/tenants. | Standardize 403/404 per threat model; audit internally. |

## 20. Implementation Checklist

**Tokens and scopes**

- [ ] Verify signature/active status, issuer, audience, expiration, and token type before reading claims.
- [ ] Accept only access tokens meant for the API; reject ID tokens used as access tokens.
- [ ] Check actual scopes granted by the AS, not merely scopes requested by the client.
- [ ] Document scope semantics and endpoint/action mappings.
- [ ] Distinguish delegated user, application/workload, and operator principals.

**Object authorization**

- [ ] Verify ownership, relationships, memberships, attributes, and object state.
- [ ] Check permissions per action: read, update, delete, approve, export.
- [ ] Protect detail, list, search, bulk, export, and background jobs.
- [ ] Protect tenant/owner/role/state fields against mass assignment.
- [ ] Never rely on UUIDs or hard-to-guess IDs as authorization.

**Tenant isolation**

- [ ] Distinguish home tenant, active tenant, resource tenant, and workload assignment.
- [ ] Resolve resource tenant from authoritative server-side data.
- [ ] Bind tenant context to resource tenant per policy.
- [ ] Verify current membership and object permissions.
- [ ] Enforce tenant filters in databases, caches, search, storage, queues, and exports.
- [ ] Give cross-tenant operators dedicated principals, approvals, expirations, and audits.

**Operations**

- [ ] Gateway enforces coarse-grained checks; data-owning services enforce object/tenant checks.
- [ ] Deny by default when data is missing or policy is indeterminate.
- [ ] Authorization caches include full context, TTLs, and invalidation.
- [ ] Handle TOCTOU for transactions and sensitive operations.
- [ ] Audits include principal, client, tenant, resource, action, and decision reference; never log raw tokens.
- [ ] Maintain negative tests for BOLA/IDOR and cross-tenant access.

## 21. Conclusion

Secure API authorization combines three questions: which APIs/actions the token lets the client call, which specific objects the principal may operate on, and which tenant owns the object. Scopes form the API permission layer; ownership/relationships/attributes form the object layer; tenant memberships and resource ownership preserve boundaries between customers. No single layer replaces another.

The RS must verify the access token first, check audience and actually granted scopes, resolve resource tenant from trusted data, and apply object and action policies. Tenant IDs in URLs/headers/bodies are inputs only; consent does not replace membership; application permissions do not replace delegated user permissions. Test valid tokens missing scopes, objects not belonging to the principal, and resources in other tenants to prove the API not only authenticates credentials but protects the right data and actions.
