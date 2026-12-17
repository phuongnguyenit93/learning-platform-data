# Roles, Permissions, and Claims in a Business Model

In APIs, role, permission, and claim are three related concepts that are not synonymous. A **role** describes the business role of a principal within an organizational or resource scope; a **permission** describes a specific action that a principal is allowed to perform; a **claim** is a structured statement about a principal, client, or context issued in a token by an authorization server (AS). A claim may carry roles, tenant, or other attributes, but the presence of a claim in a token does not automatically mean the API must allow every corresponding action.

In OAuth 2.0 and OpenID Connect (OIDC), an access token carries information so the resource server (RS) can identify the caller and the granted scope of authority. The RS needs to map that information into its business model, and then evaluate permissions on each API and resource. `scope` typically expresses API access at a relatively coarse level; roles and permissions represent finer-grained business policies; claims provide authenticated input data for authorization decisions.

## 1. Distinguishing Roles, Permissions, and Claims

| Concept | Question answered | Example | Characteristics |
|---|---|---|---|
| Role | What role does the principal hold within a scope? | `order_manager`, `support_agent`, `tenant_admin` | Groups a set of permissions by business responsibility; may depend on tenant or organization. |
| Permission | What specific action is the principal allowed to perform on what resource type? | `order.read`, `order.cancel`, `invoice.approve` | Should have clear meaning, granular enough to bind to actions and policies. |
| Claim | What does the token assert about the principal/client/context? | `sub`, `iss`, `tenant_id`, `roles`, `department` | Issuer-sourced data; must verify the token and understand semantics before use. |
| Scope | What access scope was granted to the client for the API/resource? | `orders.read`, `payments.write` | Requested and granted in an OAuth grant; RS enforces per the token contract. |

For example: the claim `roles: ["order_manager"]` may indicate that the AS issued information stating the user holds the `order_manager` role. In the application's model, this role might map to the permissions `order.read`, `order.update`, and `order.cancel`. However, the API still needs to check the tenant, order status, and business conditions before allowing a specific order to be canceled.

Role and permission should not be used interchangeably. Roles are typically how permissions are managed and assigned at the human/organizational level; permissions are the units that a policy engine or API uses to decide on an operation.

## 2. Role: Responsibility in a Business Context

A role represents a user's responsibility or position in a business domain. For example, in an order management system:

- `customer`: customer, can view their own orders and request cancellation while the order is in an allowed state.
- `order_operator`: operations staff, can view and update certain order statuses within an assigned scope.
- `order_manager`: order manager, can handle exceptions or approve operations exceeding staff authority.
- `support_agent`: support staff, can view information needed to resolve support tickets without implicitly being able to alter payments.
- `tenant_admin`: administrator of a tenant, has permission to manage members and configurations within that tenant, without implicitly having administrative rights over other tenants.

Roles can be assigned across multiple scopes:

- **Global role:** applies system-wide, such as a platform operations role with special scope.
- **Tenant role:** applies within a specific tenant/organization.
- **Resource role:** applies to a specific project, record, order, or resource, such as owner or delegate.
- **Temporary role:** valid only for a time window or an approval workflow.

Do not assume a role carries the same meaning across all tenants. One person can be `tenant_admin` in organization A while only `viewer` in organization B. Therefore, if roles are placed in a token, claims need to express or associate the applicable scope; the RS must not treat `tenant_admin` as global administrative authority before determining the tenant.

## 3. Permission: Specific Action on a Resource

A permission describes an operation a principal can perform on a resource type or data scope. A readable convention is `resource.action`, for example:

| Permission | Meaning |
|---|---|
| `order.read` | Read order information within the permitted scope. |
| `order.create` | Create an order. |
| `order.update` | Update permitted fields of an order. |
| `order.cancel` | Cancel an order when business conditions allow. |
| `invoice.approve` | Approve an invoice per limits and workflow. |
| `member.invite` | Invite a member to a tenant. |
| `role.assign` | Assign a role to a member if the actor has authority. |

Permissions should be specific enough to distinguish actions with different risk levels. An `order.update` permission may be too broad if it allows editing the shipping address, total amount, and payment status. It can be split into `order.change_address`, `order.adjust_total`, and `order.transition_status`, then additional conditions applied to sensitive actions.

Having a permission does not necessarily mean an operation is always allowed. For example, `order.cancel` might only allow cancellation when the order is in `pending` status, the caller belongs to the right tenant, and the cancellation deadline has not passed. A permission is one condition in a decision; business policy may require many other conditions.

## 4. Claim: Input Data for Authorization Decisions

A claim is a name/value pair in a token or a statement provided by a trusted source. In OIDC/OAuth, common claims include:

| Claim | Common semantics | Caution in usage |
|---|---|---|
| `iss` | Issuer that issued the token. | Identifies the trusted source; must match the configured issuer. |
| `sub` | Subject within the issuer's scope. | Use together with `iss` as the external identifier; do not assume it is always an end user. |
| `aud` | Audience/resource receiving the token. | RS must only accept tokens intended for its own API. |
| `client_id` | Client that requested the token in the relevant profile. | Can be used for application-level policies; not synonymous with user. |
| `scope` | Granted scope of permissions. | Check per the API contract; does not replace business permissions. |
| `roles` or `groups` | Custom or provider-convention claim for roles/groups. | Trust only when issuer, format, scope, and role assignment source are agreed upon. |
| `tenant_id` | Tenant or organization associated with the token. | Verify source and bind tenant to the resource; do not take tenant from the request as trusted data. |
| `acr`, `amr`, `auth_time` | Authentication context, method, or time per OIDC/provider. | Use for policies requiring an authentication level or login freshness. |

A valid JWT signature protects claim integrity, yet the RS must still check issuer, audience, expiration, token type, and other conditions. Custom claims only have value when the AS and RS agree on semantics, data source, update mechanism, and applicable scope.

Do not stuff the entire user profile into an access token merely for convenience. Issue only claims needed by the API; limit personal data, sensitive data, and overly large group lists. If a policy needs rapidly changing data, query a permission system or policy service instead of relying on long-lived claims in tokens.

## 5. OAuth Scope Is Not Synonymous with Role or Permission

Scope is requested by the client in an authorization request and granted by the AS according to grant, consent, and policy. Scope usually determines which group of operations an API can perform at the integration level, such as `orders.read` or `orders.write`. However, scope does not necessarily reflect the user's organizational role.

A user may hold the `order_manager` role in tenant A, while the client was only granted the `orders.read` scope. In that case, the access token does not allow the client to write orders even though the business role may include update permissions. Conversely, a token with `orders.write` scope does not mean any user or workload is allowed to modify any order; the RS still checks principal, tenant, and resource policy.

| Information | Primarily answers | Example |
|---|---|---|
| OAuth scope | Which API group is the client allowed to call? | `orders.read` |
| Business role | What role does the principal hold in the organization? | `order_manager` |
| Permission | Which business action may be considered allowed? | `order.cancel` |
| Claim | What data does the token provide about caller/context? | `tenant_id=tenant-a` |

The same strings can be used for scopes and permissions if the contract defines this clearly, but it should not be assumed that they are automatically identical. Scope is part of the OAuth protocol; permission belongs to the application's authorization model. An API may require both the `orders.write` scope and the `order.update` permission along with other business conditions.

## 6. RBAC Model: Mapping Roles to Permissions

Role-Based Access Control (RBAC) assigns roles to subjects and maps roles to permissions. Users receive permissions through roles rather than assigning individual permissions in every case.

Example role-permission matrix:

| Role | `order.read` | `order.create` | `order.update` | `order.cancel` | `invoice.approve` |
|---|:---:|:---:|:---:|:---:|:---:|
| `customer` | Yes, own orders | Yes | By status | By status | No |
| `order_operator` | Yes, assigned orders | No | Yes, permitted fields | No | No |
| `order_manager` | Yes, within tenant | By policy | Yes | Yes, by policy | No |
| `finance_approver` | Yes, required financial data | No | No | No | Yes, within limit |
| `support_agent` | Yes, minimal data | No | Certain support fields | No | No |

A simple data model:

```text
user_role
---------
subject_issuer
subject_id
tenant_id
role_id
valid_from
valid_until

role_permission
---------------
role_id
permission_id

permission
----------
permission_id
resource_type
action
```

External principal keys should be based on the `(iss, sub)` pair after the token is verified, not just `sub`. Role relationships can be bound to `tenant_id`, expiration, and approver to prevent indefinite permissions or cross-tenant misapplication.

RBAC is straightforward to administer when the number of roles and rules is relatively stable. However, creating a role for every combination of tenant, order status, region, and limit causes the number of roles to grow rapidly. In that case, use roles as the baseline and supplement with ABAC/ReBAC conditions for specific contexts.

## 7. Combining RBAC, ABAC, and ReBAC

Not every authorization decision can be solved by roles alone.

- **RBAC (Role-Based Access Control):** permissions are derived from roles assigned to the subject. For example, `finance_approver` can approve invoices.
- **ABAC (Attribute-Based Access Control):** decisions are based on attributes of the subject, resource, action, and environment. For example, an approver can only approve invoices below a threshold and during business hours.
- **ReBAC (Relationship-Based Access Control):** decisions are based on relationships between the subject and resource. For example, a customer only views orders they created; a team lead views records of members in their team.

Example combined policy:

```text
allow invoice.approve when:
    subject has role "finance_approver" in resource.tenant
    AND subject.tenant_id == resource.tenant_id
    AND resource.status == "pending_approval"
    AND resource.amount <= subject.approval_limit
    AND subject is not resource.requested_by
```

In this example, role is a baseline condition; tenant, status, limit, and separation of duties are additional conditions. A `roles=["finance_approver"]` claim is not enough to allow approval if the invoice belongs to another tenant or if the approver is the requester themselves.

Claims in a token can provide subject or context attributes. Resource attributes typically must come from server-side data because the client is not authorized to self-assert resource state. Environment attributes such as time, risk level, or device also need to come from trusted sources.

## 8. Putting Roles and Claims into Access Tokens in a Controlled Way

An AS may issue roles or custom claims in an access token when the RS needs them and both sides have a clear contract. Before adding a claim, answer:

1. Which system manages the claim and who has permission to change it?
2. Does the claim apply globally, per tenant, or per resource?
3. How rapidly can the claim change?
4. How long does the token live and what is the acceptable delay when a role is removed?
5. How does the RS verify issuer, audience, token type, and claim format?
6. Is an online permission lookup needed for sensitive operations?

Illustrative payload example:

```json
{
  "iss": "https://id.example.com",
  "sub": "user-2481",
  "aud": ["orders-api"],
  "client_id": "orders-web",
  "scope": "orders.read orders.write",
  "https://claims.example.com/tenant_id": "tenant-a",
  "https://claims.example.com/roles": ["order_manager"],
  "exp": 1796400000
}
```

URI-formatted claim names help reduce the risk of colliding with standard claims or claims defined by other providers. This is an example of a private convention; the AS and RS must agree on the exact name, data type, semantics, and scope. Do not rely on a generic `roles` claim if multiple issuers might issue it with different meanings.

The RS only uses claims from an access token verified per the contract. Do not take roles from query parameters, request bodies, arbitrary cookies, or client-supplied headers. Do not use roles in an ID token to grant API permissions; ID tokens are for client authentication, whereas the RS evaluates access tokens against its own audience.

### When Should Roles Not Be Embedded in Tokens?

Do not put full roles/permissions into tokens when:

- The user has a very large number of permissions or group memberships that bloat the token size.
- Roles change frequently and accepting stale permissions until token expiration is unacceptable.
- Permissions depend heavily on resource state or dynamic relationships.
- Claims expose organizational structure or personal data unnecessary for the RS.
- Multiple RS instances interpret roles differently.

In these cases, the token can carry only minimal identifiers and scopes; the RS looks up policies/permissions from a controlled permission management source.

## 9. Permission Changes, Stale Tokens, and Revocation

Claims in an access token are a snapshot of data at the time the token was issued. If a user has a role removed afterward, an already-issued JWT may still contain the old role until it expires, unless the RS has a mechanism to detect changes or revocations.

Common strategies:

- **Short access token lifetime:** reduces the window during which stale roles appear in a token.
- **Introspection:** the RS asks the AS whether the token is still active and related attributes remain valid, per the deployment contract.
- **Denylist or token/session version:** blocks specific tokens or tokens issued prior to a change watermark.
- **Online policy lookup:** queries the current permission source for sensitive operations.
- **Permission change events:** the permission management system emits events so the RS clears caches or updates policy state.

Not every system needs online permission queries for every request. Choose based on sensitivity, rate of permission change, scale, and availability requirements. High-risk financial or administrative operations may require the latest permission state; less sensitive data may suit short-lived tokens and caching.

When caching roles/permissions, have a TTL, an invalidation mechanism, and handling for when the policy source is unavailable. Do not cache permissions indefinitely. If permissions cannot be determined for a sensitive operation under a fail-closed policy, deny the operation rather than allowing by default.

## 10. Safe Principles for Designing Roles and Permissions

### Least Privilege and Deny by Default

Grant only the roles and permissions needed for the job. Any operation without an explicit allow rule must be denied. Do not use an `admin` role as a default workaround for missing-permission errors.

### Separation of Duties

Separate conflicting responsibilities. For example, the person who creates a payment order must not be allowed to approve it themselves; a role administrator does not necessarily get to read sensitive business data. Policies can check `requested_by`, `approved_by`, and workflow state.

### Tenant and Resource Scope

Every decision needs to determine the tenant/resource from trusted server-side data. Do not merely check the `tenant_admin` role; confirm the role belongs to the resource's exact tenant. Do not trust a `tenant_id` sent by the client without checking it against the principal and resource.

### Avoiding Role Explosion and Privilege Creep

Do not create a dedicated role for every minor case; use permissions and policy conditions. Periodically review granted permissions, temporary permissions, and unused roles. Log audit events for role assignments/removals, permission changes, and privileged actions.

### Per-Request and Per-Resource Checks

Do not enforce permissions only in the UI. The API must validate the access token and check permissions on the server for every endpoint, method, and resource. Prevent IDOR by verifying the caller has a relationship or permission on the exact requested resource ID.

## 11. API Authorization Decision Example

Suppose the API `POST /tenants/{tenantId}/orders/{orderId}/cancel` allows canceling an order. A decision may consist of:

1. Validate the access token: signature/opaque status, issuer, audience, expiration, and token type.
2. Check that the token has the `orders.write` scope per the contract.
3. Identify the principal via issuer and subject/client appropriate to the grant.
4. Load the tenant and order from server-side data stores.
5. Check that the principal holds the appropriate role/permission in that tenant, e.g., `order_manager` mapped to `order.cancel`.
6. Check that the order is in a cancelable state, not yet handed over, and does not violate the payment workflow.
7. Record an audit entry for the principal, resource, action, decision, and policy version.

Pseudocode:

```text
authorize_cancel_order(request, token):
    principal = validate_access_token(token, audience="orders-api")
    require_scope(principal, "orders.write")

    order = load_order_from_server(request.order_id)
    require order.tenant_id == request.tenant_id

    permissions = resolve_permissions(
        principal.subject,
        tenant = order.tenant_id,
        resource = order
    )

    require "order.cancel" in permissions
    require order.status in ["pending", "confirmed"]
    require separation_of_duties_allows(principal, order)

    record_authorization_audit(principal, order, "order.cancel", "allow")
    perform_cancellation(order)
```

This is conceptual logic, not a specific implementation. In a real system, loading the resource, checking the tenant, and performing the update need to reside within an appropriate transaction or consistency mechanism to prevent race conditions between check and update.

## 12. Design Checklist

Before deploying a role, permission, and claim model to production, confirm:

1. Role, permission, scope, and claim are defined separately with clear semantics.
2. Roles with global, tenant, resource, or temporal scope are explicitly modeled.
3. Permissions describe specific actions and are checked at the API, not only in the UI.
4. Claims are trusted only after token validation; issuer, audience, token type, and expiration are all valid.
5. Custom claims have a namespace/convention, data type, authoritative source, and scope agreed upon between AS and RS.
6. ID tokens are not used as access tokens; client-asserted roles/tenants in requests are not treated as trusted data.
7. OAuth scopes are checked separately from business permissions; a token with a scope does not implicitly authorize every resource.
8. Policies combine RBAC with ABAC/ReBAC when tenant, ownership, status, limits, or relationships are needed.
9. Deny-by-default, least privilege, and separation of duties are enforced for sensitive actions.
10. A strategy exists for updating/revoking roles and permissions, cache TTLs, and handling stale tokens.
11. Access tokens are not overloaded with excessive roles/claims or sensitive data.
12. Role/permission changes and critical authorization decisions are audited; tokens and secrets are never logged.
13. Tests cover cross-tenant access, IDOR, removed roles, stale tokens, missing scopes, expired temporary permissions, and conflicting-duty actions.

Roles describe responsibilities, permissions describe actions that may be considered allowed, and claims provide issuer-sourced data for policy evaluation. OAuth scope defines the client's permission boundary against the API and must be checked independently. By combining these concepts with tenant/resource context, business conditions, and permission update mechanisms, a resource server can make accurate per-request decisions rather than granting access based solely on a role label in a token.