# Scope Mapping — Mapping Access Scopes

## Learning objectives

An order management application may receive an access token with the scope **orders:read**. This scope indicates that the client was granted permission to read order data under the API contract. However, it does not mean the user may view every order across every tenant, nor does it mean the client may edit, cancel, or refund orders. The backend must still identify the principal, action, resource, tenant, and business conditions before allowing access.

**Scope mapping** is the process of translating scopes granted in a credential or request into meaningful business permissions within the system, and then enforcing those permissions at protective boundaries. Mapping must define which scope permits which action, on which resource type, in which audience/tenant, and under which conditions. It must also specify how unknown scopes, stale scopes, broad scopes, and revoked permissions are handled.

Scopes are typically a coarse-grained permission signal. In OAuth 2.0, the authorization server issues an access token with a set of scopes to the client; the resource server validates the token and decides whether the request falls within the granted scope. Scopes do not by themselves replace roles, permissions, ownership checks, or context-aware authorization policies.

This lesson belongs to the **Authorization boundary** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. The module explores identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery. Scope mapping connects authentication results and tokens to concrete access permissions, helping systems maintain trust boundaries between clients, principals, APIs, and resources.

After this lesson, you can:

- Distinguish scope, role, permission, claim, audience, resource, and authorization policy.
- Explain scopes in OAuth 2.0 and how OIDC scopes serve claim requests.
- Design clear scope namespaces by resource and action.
- Map external scopes to internal permissions without granting permissions exceeding policy.
- Combine scopes with subject, tenant, ownership, role, and resource attributes.
- Validate tokens at resource servers and identify proper enforcement points.
- Prevent scope escalation, wildcard abuse, confused deputy, and cross-tenant access.
- Manage scope versioning, consent, delegation, service-to-service calls, and revocation.
- Build a Java policy model, mapping tables, and an authorization test suite.

## 1. What problem does scope mapping solve?

An access token may carry a set of scopes such as **orders:read payments:approve**. These strings must be interpreted consistently across the authorization server, client, API gateway, and backend. If each service interprets scopes in its own ad-hoc way, a scope may accidentally grant broader permissions than intended or be rejected inconsistently.

Scope mapping answers these questions:

- Which issuer granted this scope and for which audience?
- Which action does the scope permit: read, create, update, delete, approve, or export?
- Which resource type does the action apply to?
- Is the permission restricted by tenant, account, project, or owner?
- Are additional roles, relationships, or attributes required?
- Was the requested scope actually granted by the authorization server?
- How will unknown or deprecated scopes be handled?
- When a permission is revoked, how long can existing tokens/sessions still be accepted?

### Example: scope to read orders

Suppose an access token has the scope **orders:read**.

Mapping may grant the internal permission **ORDER_READ**, yet policy still requires:

- The token was issued by a trusted issuer.
- The audience includes the orders API.
- The subject is a valid user or service principal.
- The subject belongs to the queried tenant.
- The user has permission to view the order by role or owner relationship.
- The order is not in a restricted state under business rules.

Thus, scope is only one input to the decision. A scope string must never be converted directly into permission to view every record in the database.

### Trust boundaries

Scope mapping typically spans multiple components:

```text
Client -> Authorization Server -> Access Token -> API Gateway / Resource Server
      -> Internal Permission -> Resource Policy -> Data
```

Every boundary must verify that data comes from an authoritative source. Browsers must not self-assert scopes; APIs must not trust roles sent in the request body; backends must not treat a token valid for API A as valid for API B.

## 2. Distinguishing scope, role, permission, claim, and audience

These terms often appear together yet carry distinct meanings.

| Concept | Meaning | Example |
| --- | --- | --- |
| **Scope** | Range of access granted to a client or token under a contract | orders:read |
| **Permission** | Concrete right in the internal authorization model | ORDER_READ on an order |
| **Role** | Set of permissions bound to users or groups in a domain | ORDER_SUPPORT_AGENT |
| **Claim** | Attribute asserted by an issuer about a subject or token | sub, tenant_id, email |
| **Audience (aud)** | Intended recipient permitted to use the token | https://api.example.test/orders |
| **Resource** | Object or data operated upon by an action | Order ord-42 |
| **Policy** | Rules combining principal, action, resource, and context to reach a decision | Agent views only orders in their assigned queue |
| **Relationship** | Link between principal and resource | Creator is the owner of the order |

### Scope is not a role

Roles typically describe a principal's function within an organization or application. Scopes typically describe permissions a client/token is allowed to exercise in a protocol or API.

For example, an employee has the **FINANCE_APPROVER** role, but a mobile client is only granted the **payments:read** scope. That client cannot approve payments simply because the user holds the approver role. Conversely, a token with the **payments:approve** scope does not by itself prove the user holds the approver role for a specific payment.

A decision may simultaneously require:

- Token has scope **payments:approve**.
- Principal holds role **FINANCE_APPROVER**.
- Principal belongs to the tenant owning the payment.
- Payment is in **PENDING_APPROVAL** status.
- Principal is not the creator of the payment if policy requires separation of duties.
- Step-up authentication is fresh if the action is sensitive.

### Scope is not a claim

Scope expresses granted access boundaries; claims describe attributes. For example, **tenant_id** is a claim that can help restrict data by tenant. Do not put **admin=true** in a claim and treat it as a permission without verifying issuing source, audience, freshness, and policy.

### Scope is not audience

A token may carry an appropriate scope yet be issued for a different API. Resource servers must validate audience. The **orders:read** scope in a token intended for the analytics API is not automatically valid at the order management API.

### Scope is not consent

A user consenting to grant permissions to a client is part of an authorization grant. Consent does not replace checking scopes inside tokens or policies at the resource server. When consent is revoked, the authorization server must apply appropriate revocation/expiry mechanisms so granted permissions do not persist beyond policy.

## 3. Scopes in OAuth 2.0 and OpenID Connect

OAuth 2.0 uses scopes to represent the access boundary a client requests and an authorization server grants. Scope values are space-delimited strings per protocol rules; the meaning of each scope depends on what the authorization server and resource server have agreed upon.

### Requested scope and granted scope

A client may request:

```text
scope=orders:read orders:write payments:approve
```

The authorization server may grant only a subset, such as **orders:read**. Resource servers must check the scopes actually granted in the access token, rather than relying on scopes the client requested or scopes stored on the frontend.

Some authorization servers may deny requests, require consent, apply policy, or narrow scopes. Clients must handle the actual result. Never assume every requested scope was granted.

### OIDC scopes

OpenID Connect defines scopes such as **openid**, **profile**, **email**, **address**, and **phone** to request identity information/claims per profile. They are not automatically permissions for business APIs.

- **openid** indicates the authorization request is an OIDC authentication request.
- **profile** requests profile claims defined in OIDC.
- **email** requests email-related claims.
- **address** and **phone** request corresponding claims when supported.

An application should not infer the **orders:read** permission merely because an ID token has **profile** or **email**. Business APIs require an access token and permissions/scopes per the resource server contract.

### Access token and ID token

- Access tokens are issued to call resource servers per matching audience/scope.
- ID tokens are assertions intended for the OIDC client regarding authentication outcome and subject.
- Do not use an ID token as a bearer token to call APIs merely because it is a JWT.
- Verify **iss**, **aud**, signature, lifetime, and required claims per token type.
- If an access token is opaque, the resource server may need introspection or a checking mechanism defined by the authorization server.

### Scope format and namespace

A scope should have a stable, readable name tied to a business domain. For example:

| Scope | Intended meaning |
| --- | --- |
| orders:read | Read order information |
| orders:create | Create orders |
| orders:update | Update allowed fields |
| orders:cancel | Cancel orders per policy |
| payments:read | View payments |
| payments:approve | Approve payments |
| users:profile:read | Read user profile within granted scope |
| audit:events:read | Read permitted audit events |
| keys:rotate | Initiate key rotation within granted scope |

Scope names are a contract between the issuer and resource server. Do not change the meaning of an old scope while old tokens remain valid. When semantics change, create a new scope or version the mapping, then perform a controlled migration.

## 4. Designing a scope taxonomy

A taxonomy is the system of naming and hierarchical rules for scopes. A good taxonomy helps clients understand permissions, reviewers evaluate consent, and resource servers map consistently.

### Scope name components

You can use a structure such as:

```text
<resource-domain>:<action>
<resource-domain>:<subresource>:<action>
```

Examples:

- **orders:read**
- **orders:items:read**
- **payments:approve**
- **identity:credentials:revoke**
- **projects:members:invite**

Scopes should describe meaningful actions. Avoid vague names like **manage**, **full**, **power**, or **user** unless precisely defined. When broad scopes are needed, state their exact bounds and limits.

### Naming rules

- Namespace by resource domain.
- Use action verbs with stable semantics.
- Distinguish read, create, update, delete, approve, export, and administer.
- Do not bundle multiple sensitive permissions into one generic scope if clients do not need all of them.
- Do not name scopes after UI screens; APIs and policies are the real boundaries.
- Avoid implementation-coupled scopes such as **db:select**.
- Clearly define whether a scope applies to collections, objects, tenants, or the entire organization.
- Assign an owner and version to the taxonomy.
- Use consistent naming across the authorization server, API docs, gateway, and services.

### Wildcards and broad scopes

Values like **admin:\***, **\***, **all**, or **resource:manage** may seem convenient, but easily create excessive permissions. If wildcards are supported, precisely define:

- Which actions does the wildcard expand to?
- Does it include newly added future actions?
- Does it include sensitive or cross-tenant resources?
- Who is permitted to grant wildcards?
- Is approval/step-up required?
- Do tokens granted wildcards have shorter lifetimes?

A dynamic wildcard can cause clients to automatically inherit new permissions without fresh consent. For sensitive systems, prefer explicit scopes and versioned mappings.

## 5. From external scopes to internal permissions

Scopes inside an access token belong to the external protocol. Applications should map them to internal permissions with clear semantics rather than having every service compare raw scope strings ad hoc.

### Mapping table

Example for orders and payments APIs:

| External scope | Internal permission | Action | Resource type | Additional conditions |
| --- | --- | --- | --- | --- |
| orders:read | ORDER_READ | READ | Order | Tenant match and ownership/role |
| orders:create | ORDER_CREATE | CREATE | Order | Active customer account |
| orders:update | ORDER_UPDATE | UPDATE | Order | Allowed fields only, valid status |
| orders:cancel | ORDER_CANCEL | CANCEL | Order | Order not yet shipped or per policy |
| payments:read | PAYMENT_READ | READ | Payment | Tenant and data classification |
| payments:approve | PAYMENT_APPROVE | APPROVE | Payment | Approver role, separation of duties, step-up |
| audit:events:read | AUDIT_READ | READ | AuditEvent | Security/audit role and retention limits |

Mapping is an intentional relationship. A scope can map to a coarse-grained permission; internal policies then apply further conditions. An internal permission may require multiple scopes or roles; never assume mappings are always one-to-one.

### Map toward least privilege

If a token has scope **orders:read**, do not infer **orders:update**. If a token has **payments:read**, do not infer **payments:approve**. Do not use prefix matching like checking whether a string starts with **orders**, as it could treat **orders:admin** or **orders:read-all** as unintended valid permissions.

Ideally, parse scopes into exact tokens, match against an allowlist mapping, and reject unknown scopes in permission-affecting decisions. Unknown scopes must never automatically map to broad permissions.

### One scope may not be enough

Scope **orders:read** may permit calling the read-orders endpoint, yet policy must still restrict individual records. For example:

- Customers read only their own orders.
- Support agents read orders in their assigned queue.
- Auditors read data within their granted tenant.
- Analytics services read filtered or anonymized data.

Mapping determines candidate permissions only. Policy decides whether a candidate applies to a concrete resource.

## 6. Decision model: principal, action, resource, and context

Authorization can typically be expressed as:

```text
Decision = Policy(Principal, Action, Resource, Context)
```

Where:

- **Principal:** authenticated user, service, workload, or delegated actor.
- **Action:** requested operation, e.g., READ, APPROVE, EXPORT.
- **Resource:** concrete object and resource type.
- **Context:** tenant, ownership, state, time, risk, device, assurance, or transaction state.
- **Policy:** rule deciding ALLOW or DENY.

Scope can be an attribute of the authorization context. Roles, relationships, and resource attributes are other inputs.

### Decision example

A read-order request may be permitted when:

1. Access token is valid with matching issuer and audience.
2. Token contains scope **orders:read**.
3. Subject has permission to access the requested tenant.
4. Order belongs to that tenant.
5. Subject is the owner or has a permitted support role.
6. Order is not restricted by security policy.
7. No account suspension or deny rule applies.

If any mandatory condition fails, deny. Never skip the tenant check simply because the token has a matching scope.

### Deny by default

Every action/resource without an explicit mapping or policy must be denied. Unknown scopes, unknown actions, missing tenants, or missing resource contexts must never turn into default access. When the policy engine fails or mandatory data cannot be retrieved, sensitive actions should fail closed per the threat model.

## 7. Combining scope with RBAC and ABAC

Scope mapping is usually combined with other authorization models.

### RBAC — Role-Based Access Control

RBAC assigns roles to principals and maps roles to permissions.

For example:

- **ORDER_CUSTOMER** has **ORDER_READ_OWN**, **ORDER_CREATE**.
- **ORDER_SUPPORT** has **ORDER_READ_ASSIGNED**, **ORDER_UPDATE_CASE**.
- **FINANCE_APPROVER** has **PAYMENT_READ**, **PAYMENT_APPROVE**.

Scopes from the token restrict which permissions the client may exercise. The final decision is the intersection of mandatory conditions: granted scope, principal's role, and resource policy.

### ABAC — Attribute-Based Access Control

ABAC uses attributes of the subject, resource, action, and environment.

Policy examples:

- Subject tenant equals resource tenant.
- Subject department equals resource department.
- Payment amount is below the threshold the role is allowed to approve.
- Resource status is PENDING.
- Authentication assurance is sufficiently strong and fresh.
- Request originates from a workload identity issued to a specific service.

Scopes should not embed all these attributes into their names. Use scopes to express coarse-grained permissions; use policies/attributes to enforce contextual constraints.

### Relationship-based access

Some systems require relationships such as owner, member, manager, assigned agent, or parent-child. Scope **documents:read** only indicates the client may request to read documents; relationship checks determine whether the principal has a valid relationship with a specific document.

### Intersection of constraints

An inspectable model:

```text
ALLOW =
    valid_token
    AND correct_audience
    AND required_scope
    AND principal_permission
    AND resource_policy
    AND tenant_boundary
    AND account_active
```

This is an illustrative formula. A policy may include additional conditions or overriding deny rules. Evaluation order and trusted data sources for each condition must be explicitly documented.

## 8. Validating access tokens at the resource server

Scope mapping is trustworthy only if the resource server properly validates the token. Never read scopes from arbitrary headers or unverified JWT payloads.

### For JWT access tokens

The resource server must verify per profile:

- Signature using a trusted key/issuer.
- **iss** matches the configured issuer.
- **aud** contains the current resource server/API.
- **exp**, **nbf**, and validity times considering bounded clock skew.
- **scope** or **scp** in the format agreed upon with the issuer.
- **client_id**/**azp** or client info if required by policy.
- **sub** and tenant/actor claims from trusted sources.
- Correct token type/profile; do not use ID tokens instead of access tokens.
- Required claims are present and have expected data types.

Never accept token-chosen signing algorithms outside an allowlist. Never fetch JWKS URLs taken from the token; use trusted issuer metadata/configuration.

### For opaque access tokens

The resource server can use an introspection endpoint or another server-side mechanism to verify that the token is active, along with its audience, scope, and subject. Introspection responses must also be authenticated per configuration and sent over protected channels.

### Scope parsing

Some issuers place scopes in a **scope** claim as a space-delimited string; some profiles may use **scp** or another structure. The resource server needs a per-issuer adapter rather than guessing via ad-hoc parsing.

Do not accept duplicate/ambiguous scope tokens if the parser and issuer do not define semantics. Normalize encoding, whitespace, and case per contract; do not automatically change casing if scopes are case-sensitive.

### A valid token does not mean the request is permitted

A token may be valid in signature and lifetime yet lack scope, target the wrong tenant, or represent a subject lacking permission on the resource. Authentication/token validation and authorization must remain distinct steps with appropriate reason-code logging that avoids leaking data.

## 9. Audience, resource indicators, and confused deputy

Tokens are issued for specific resource servers. If API A accepts a token intended for API B, the token can be misused across trust boundaries if audience is not checked.

### Audience

- Issuer identifies who issued the token.
- Audience identifies who the token is intended for.
- Scope identifies the boundary of permissions granted in that context.
- Subject/actor identifies whom or which workload the token represents.

Never use scope as a substitute for audience. **orders:read** in a token meant for the reporting API is not automatically valid at the payment API.

### Confused deputy

Confused deputy occurs when a broadly privileged service is tricked by a client into exercising the service's own privileges beyond what the client was granted.

For example, an API gateway holds internal credentials to call the billing service. A client has only **invoices:read** scope, yet the gateway receives a refund request and uses its service-level credentials to execute it without checking the caller's permissions. Billing sees the gateway has refund rights and does not know the original caller lacked permission.

Controls:

- Propagate verified identity/delegation context.
- Use token exchange/on-behalf-of per profile when needed.
- Keep separate audiences and scopes for each service.
- Backends check both actor and subject, not just service identity.
- Do not forward tokens to unrelated audiences.
- Scope service credentials to minimal actions.
- Audit both the original caller and the executing service.

## 10. Tenant boundaries and resource-level scope

In multi-tenant SaaS, scopes are generally insufficient to determine which tenant's data may be accessed.

### Tenant binding

Tenants can be obtained from claims issued by a trusted issuer, from a membership store, or from a verified context. Never trust a browser-sent tenant ID without checking membership and resource ownership.

When handling a request:

1. Identify the subject from the verified token.
2. Determine the tenant context from a trusted source.
3. Verify the subject has valid membership/relationship in the tenant.
4. Verify the resource belongs to that tenant.
5. Apply scope and permissions.
6. Deny if tenant path, claim, and resource ownership disagree.

### Do not arbitrarily embed tenants into scopes

Scopes like **tenant:t1:orders:read** can cause scope explosion and become hard to manage when memberships change. Use tenant-scoped scopes only if the protocol/architecture truly requires it; typically scopes describe actions, while tenant context is verified separately.

### Resource-level authorization

A scope may open an endpoint without granting access to every object. For example, **documents:read** allows the client to call the read-document API; policy must still verify whether the document ID belongs to a workspace the principal is a member of. Prevent IDOR by not merely checking scope in the controller and querying objects by ID without tenant binding.

## 11. Scope, delegation, and service-to-service

A client may act on behalf of a user, or a service may call another service. Always keep clear who is the actor and who is the subject.

### Delegated access

When a client calls an API on behalf of a user:

- The token needs the audience matching the resource server.
- Scopes reflect delegated permissions granted to the client.
- The subject claim identifies the user if supported by the token profile.
- Client identity identifies the calling application.
- Policy can constrain permissions by both user and client.
- Never grant scopes broader than what the user is permitted to delegate per policy.

For example: a user can read and edit orders, but the mobile app only received consent for **orders:read**. The mobile token must not receive **orders:update**.

### Client credentials / workload identity

For service-to-service calls, the subject may be a workload/service principal rather than a human user. Scopes must bind to the workload identity, audience, and specific purpose.

For example, invoice-worker only needs **invoices:read** and **invoices:mark-paid** in a controlled workflow. Never grant **admin:\*** just because the worker runs in a private network.

### Token exchange and on-behalf-of

When a service must call another service, token exchange can create a new token with a narrower audience/scope. The receiving service must verify issuer, audience, subject, actor/delegation chain, and scope. Do not simply forward the initial token across every microservice.

### Delegation chain

Audits should distinguish:

- Initiating user/subject.
- Initial calling client/application.
- Intermediate services.
- Final executing workload.
- Granted and exercised scopes/permissions.
- Affected resource/tenant.

This helps investigate confused deputy incidents and determine which service exceeded the caller's scope.

## 12. Consent, scope reduction, and least privilege

Authorization servers can often grant fewer scopes than a client requested. Scope reduction is a key measure for limiting privileges.

### Scope issuance principles

- Clients request only scopes needed for the feature currently in use.
- Authorization server checks client registration, user consent, and policy.
- Granted scopes are the intersection of request, consent, client permissions, and policy.
- Sensitive scopes require explicit consent, admin approval, or step-up depending on the use case.
- Unused scopes should be removed from client registrations.
- Tokens have appropriate lifetimes and audiences.
- When consent or a grant is revoked, apply the corresponding revocation/session policy.

### Incremental authorization

An application may request only **orders:read** when a user views orders. When they enable payment approvals, the application then requests **payments:approve** with additional consent/approval.

Do not request all scopes at initial sign-in if the user does not need them yet. This reduces granted permissions, limits exposure if a token leaks, and helps users understand why the app needs access.

### Do not rely on scope as the sole permission UI

Consent screens must describe actual operations in user-friendly language rather than displaying only technical strings like **payments:approve**. However, displayed descriptions must match mapping and policy semantics. Do not say "read-only" if the scope allows exporting or modifying data.

## 13. Versioning, deprecation, and migration

Scopes are long-term contracts between issuers and resource servers. Changing a scope's meaning can cause existing tokens to carry unintended permissions.

### When changes are needed

- Adding new actions or resource types.
- Narrowing an existing scope's reach.
- Splitting a broad scope into finer scopes.
- Renaming a namespace.
- Separating user-facing and service-to-service permissions.
- Changing consent or policy semantics.

### Migration strategy

1. Define the new scope with clear semantics.
2. Update the authorization server to issue the new scope.
3. Update clients to request the new scope via incremental authorization.
4. Update resource server mappings and tests.
5. During the transition period, handle the old scope under a frozen old mapping.
6. Monitor usage of the old scope.
7. Stop issuing the old scope.
8. Wait for old tokens to expire or revoke grants per policy.
9. Remove old mappings once no tokens/clients depend on them.
10. Update documentation and consent UI.

Never silently map an old scope to broader new permissions. If semantics change substantially, create a new scope and require a new grant.

### Unknown scopes

Unknown scopes can appear due to typos, issuer mismatches, version drift, or attackers attempting to inject unfamiliar values. Resource servers must not infer permissions from prefixes or similar-looking names. Log a reason code and deny unmapped permissions.

## 14. Enforcement points and authorization architecture

Scope mapping may occur at the API gateway, service, or authorization service. Choose clear enforcement points and avoid gaps between layers.

### API gateway

Gateways are suitable for:

- Basic token verification.
- Checking audience and coarse-grained scopes.
- Rate limiting and request routing.
- Stripping client-supplied identity headers.
- Propagating verified context to backends over trusted channels.

Gateways typically lack sufficient data to decide per-object ownership or business state. Do not stop authorization at the gateway when backends access resources by ID.

### Service layer

Services understand concrete actions and resources, allowing them to enforce policies such as owner, tenant, workflow state, separation of duties, and amount thresholds. For sensitive data, services should check critical conditions at execution time.

### Central policy decision point

A Policy Decision Point (PDP) can evaluate policies centrally; Policy Enforcement Points (PEPs) at gateways/services enforce ALLOW/DENY. Even with a centralized PDP, services must provide verified context and fail safely when policy decisions are unavailable.

### Do not trust internal headers from clients

Headers like **X-User-Role**, **X-Tenant-Id**, and **X-Permissions** can be forged by clients unless the gateway strips and regenerates them from trusted sources. Only authenticated backend-to-backend channels may pass context; even better, use signed tokens/assertions or metadata from trusted middleware.

## 15. Java: mapping scopes to internal permissions

The following example illustrates allowlist mapping. Scopes must come from an already-verified access token; this code does not perform JWT, issuer, audience, or signature verification itself.

```java
import java.util.Arrays;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

enum Permission {
    ORDER_READ,
    ORDER_CREATE,
    ORDER_UPDATE,
    ORDER_CANCEL,
    PAYMENT_READ,
    PAYMENT_APPROVE
}

final class ScopeMapper {
    private static final Map<String, Set<Permission>> MAPPING = Map.of(
            "orders:read", Set.of(Permission.ORDER_READ),
            "orders:create", Set.of(Permission.ORDER_CREATE),
            "orders:update", Set.of(Permission.ORDER_UPDATE),
            "orders:cancel", Set.of(Permission.ORDER_CANCEL),
            "payments:read", Set.of(Permission.PAYMENT_READ),
            "payments:approve", Set.of(Permission.PAYMENT_APPROVE)
    );

    private ScopeMapper() {}

    static Set<Permission> mapGrantedScopes(String scopeClaim) {
        if (scopeClaim == null || scopeClaim.isBlank()) {
            return Set.of();
        }

        Set<String> granted = Arrays.stream(scopeClaim.trim().split("\\s+"))
                .collect(Collectors.toUnmodifiableSet());

        Set<String> unknown = granted.stream()
                .filter(scope -> !MAPPING.containsKey(scope))
                .collect(Collectors.toUnmodifiableSet());
        if (!unknown.isEmpty()) {
            throw new IllegalArgumentException("Unknown scope: " + unknown);
        }

        return granted.stream()
                .flatMap(scope -> MAPPING.get(scope).stream())
                .collect(Collectors.toUnmodifiableSet());
    }

    static boolean hasPermission(
            Set<Permission> permissions,
            Permission required) {
        return permissions != null && permissions.contains(required);
    }
}
```

This is an illustrative mapper. In production, detect and log unknown scopes rather than silently ignoring them without telemetry; never turn unknown scopes into permissions. Mappings must be versioned and bound to issuer/audience because the same scope string can carry different semantics across two authorization servers.

### Checking resource and tenant

```java
record PrincipalContext(
        String subjectId,
        String tenantId,
        Set<Permission> permissions,
        Set<String> roles,
        boolean accountActive
) {}

record OrderResource(
        String orderId,
        String tenantId,
        String ownerSubjectId,
        String status
) {}

final class OrderAuthorization {

    static boolean canRead(
            PrincipalContext principal,
            OrderResource order) {

        if (principal == null || order == null
                || principal.subjectId() == null
                || principal.tenantId() == null
                || order.tenantId() == null
                || !principal.accountActive()
                || principal.permissions() == null
                || !principal.permissions().contains(Permission.ORDER_READ)) {
            return false;
        }

        if (!principal.tenantId().equals(order.tenantId())) {
            return false;
        }

        boolean isOwner = order.ownerSubjectId() != null
                && principal.subjectId().equals(order.ownerSubjectId());

        boolean isSupport = principal.roles() != null
                && principal.roles().contains("ORDER_SUPPORT");

        return isOwner || isSupport;
    }
}
```

This example illustrates scope-derived permission, tenant, and relationship checks. Production code needs full null/identifier validation, role checks from trusted sources, restricting support by assignment/tenant, and avoiding loading objects before applying tenant filters. Never use role or tenant data sent by the client to construct `PrincipalContext`.

### Illustrative mapping configuration

```yaml
mappingVersion: "2026-01"
issuer: "https://identity.example.test"
audience: "https://api.example.test/orders"
scopes:
  orders:read:
    permissions:
      - ORDER_READ
    constraints:
      - tenant_membership
      - resource_ownership_or_support_assignment
  orders:create:
    permissions:
      - ORDER_CREATE
    constraints:
      - tenant_membership
      - account_active
  payments:approve:
    permissions:
      - PAYMENT_APPROVE
    constraints:
      - finance_approver_role
      - payment_pending
      - separation_of_duties
      - recent_step_up
unknownScopePolicy: "DENY_AND_AUDIT"
```

This is an illustrative schema, not a standard OAuth configuration. Parsers must validate schema, issuer/audience, and policy version at startup; invalid configs or missing mappings for sensitive actions must prevent the service from starting in a fail-open state.

## 16. Common implementation mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Treating scope as role | Client holding scope is mistaken for user holding business role | Check scope and role independently |
| Trusting client-requested scopes | Ungranted permissions are exercised | Read only granted scopes from verified access tokens |
| Skipping audience validation | Token meant for another API is misused | Validate aud per resource server |
| Using ID tokens to call APIs | Confusing client assertion with access token | Use access tokens with proper audience |
| Prefix matching scopes | orders:admin accidentally accepted as orders:read | Parse and exact-match against allowlist |
| Dynamic wildcard expansion | Old scopes gain new permissions without consent | Explicit wildcards, versioning, and approval |
| Read scope allows all objects | IDOR or cross-tenant data exposure | Ownership, relationship, and tenant checks |
| Trusting tenant from request body | Attacker alters tenant ID | Obtain tenant from trusted context and check membership |
| Inconsistent scope mappings across services | Inconsistent permissions | Mapping registry/versioning and shared tests |
| Default-mapping unknown scopes | Excessive unintended permissions | Deny unknown scopes and audit |
| Changing meaning of old scopes | Existing tokens gain new rights | Freeze semantics, version, and migrate |
| Gateway checks without backend resource checks | Requests use object IDs from other tenants | Enforce at the service accessing resources |
| Service using broad credentials in place of caller rights | Confused deputy | Delegation context, token exchange, and least privilege |
| Client-sent role/permission headers | Principal forges permissions | Strip headers and build context from trusted tokens/IdP |
| Not separating user and workload subjects | Services gain user rights or vice versa | Separate principal types and policies |
| Unreflected consent revocation | Client retains permissions no longer wanted | Incremental authorization and grant revocation |
| Token refresh increases scopes | Permissions escalate without new grant/policy | Issue scopes strictly per authorization server policy |
| PDP outage yet service allows | Authorization bypass on policy failure | Fail closed for sensitive actions |
| Logging full tokens | Bearer credential leakage | Log reason codes, token references, and minimal metadata |

## 17. Scope mapping test matrix

| Case | Input/action | Expected result |
| --- | --- | --- |
| Exact granted scope | Token has orders:read, matching audience | Maps to ORDER_READ |
| Requested-only scope | Client requested orders:update but token only has read | Update denied |
| Unknown scope | Token has unmapped orders:root | No permission created; audited |
| Similar prefix | orders:reader instead of orders:read | Exact match fails |
| Scope with wrong audience | Valid scope but aud meant for another API | Resource server rejects |
| ID token used as access token | Send ID token to orders API | Rejected per token profile/audience |
| Wrong issuer | Token issued by untrusted issuer | Rejected |
| Expired token | exp has passed | Rejected |
| Missing scope | Token lacks required scope for action | 403/deny per API contract |
| Read does not imply update | Token has only orders:read | Update denied |
| Scope and role mismatch | Has payments:approve without finance role | Denied |
| Role without scope | User is finance approver, client only has payments:read | Approve denied |
| Tenant mismatch | Token/subject belongs to tenant A, resource belongs to B | Denied, no data leakage |
| Ownership mismatch | Customer reads another user's order in the same tenant | Denied |
| Support assignment | Support reads order outside assigned queue | Denied |
| Invalid payment state | Approve payment already SETTLED | Denied |
| Separation of duties | Payment creator attempts self-approval | Denied |
| Stale step-up | Token scope valid but assurance too old | Require step-up or deny |
| Wildcard scope | Token has orders:* when policy disallows wildcards | Denied |
| Scope deprecation | Old token uses deprecated scope | Behavior follows migration policy, no privilege expansion |
| Consent revoked | Grant revoked | Token/session handled per revocation policy |
| Client delegation | Client only granted read despite user having update | Token receives only read |
| Confused deputy | Gateway uses broad service credentials for unpermitted caller action | Backend denies |
| Forged header | Client sends X-User-Role: ADMIN | Header stripped/untrusted |
| Workload scope | Worker calls API outside audience or purpose | Denied |
| Broken mapping config | Missing permission mapping for sensitive action | Service fails startup or denies |
| PDP unavailable | Policy engine unresponsive | Fail closed per risk policy |
| Cross-service consistency | Two services process the same scope | Same mapping version and semantics |
| Audit review | Inspect authorization logs | Contains subject/client/action/resource/reason, no raw tokens |

Beyond unit tests, integration tests are needed with the authorization server, API gateway, resource server, token introspection/JWKS, tenant store, role directory, PDP, and multiple services. Test both positive and negative cases; tests for cross-tenant access, scope escalation, confused deputy, and IDOR must be release gates.

## 18. Scope mapping design checklist

Before releasing an API or changing scopes, answer:

1. **Contract:** Which issuer and audience does this scope belong to? Are semantics documented?
2. **Action:** Which operations does it allow? Are read/create/update/delete/approve/export separated?
3. **Resource:** Does it apply to collections or objects? Are resource types bounded?
4. **Principal:** Does the token represent a user, client, or workload? How is the actor/delegation chain preserved?
5. **Grant:** Was the scope merely requested or actually granted? Where are consent and client policies checked?
6. **Mapping:** Which internal permissions does the external scope map to? Is the mapping exact-match and versioned?
7. **Constraints:** Are roles, ownership, relationships, tenants, status, or step-up required?
8. **Audience:** Does the resource server verify the right aud and token profile?
9. **Enforcement:** How do the gateway and service divide responsibilities? Where are object-level checks enforced?
10. **Unknown values:** How are unknown scopes/actions/claims handled?
11. **Wildcard:** Are wildcards allowed? Who grants them and what permissions do they expand to?
12. **Delegation:** Can an intermediate service exercise privileges exceeding the caller?
13. **Lifecycle:** How are scope deprecation, grant revocation, and token expiry managed?
14. **Failure:** If the PDP, introspection, or role store fails, which actions fail closed?
15. **Audit:** Do logs capture principal/client/action/resource/tenant/reason without exposing tokens?
16. **Testing:** Are scope escalation, IDOR, cross-tenant access, role mismatch, and confused deputy tested?

## 19. Practical exercise

A SaaS platform provides orders, payments, and user profile APIs. The authorization server issues tokens to a mobile app with scopes **orders:read**, **orders:write**, **payments:read**, and **profile**. The backend currently checks whether scope starts with **orders** to permit GET, PUT, and DELETE. Some endpoints check only roles from the **X-User-Role** header forwarded by the gateway. Tenant ID is taken from a query parameter. The gateway holds a service credential for the payment API with broad approve permissions.

**Tasks:**

1. Identify the scope mapping, audience, tenant, and trust boundary flaws in the current design.
2. Define a scope taxonomy separating read/create/update/cancel and payment approval.
3. Build a mapping table from scopes to internal permissions and policy constraints.
4. Design token validation covering issuer, audience, expiry, scope, and principal type.
5. Describe how to combine scope with role, ownership, tenant membership, and resource status.
6. Design delegation so the gateway does not use its own approve rights on behalf of callers.
7. Propose a migration away from prefix matching and untrusted role headers.
8. Write test cases for unknown scope, requested-only scope, cross-tenant access, role mismatch, IDOR, and confused deputy.
9. Propose audit events to trace client, user, gateway, and service performing actions.

**Self-assessment hints:** orders:read must not imply update or delete. OIDC profile is a scope for requesting claims, not permission to read everyone's profile. Tenant ID from query parameters must be checked against membership and resources. A gateway with broad service credentials must preserve delegation context and verify caller permissions before execution.

---

**Key takeaways:** Scope mapping is the step of translating **granted scopes** into internal permissions within a defined trust boundary. Scopes do not replace roles, ownership, tenants, audiences, or policies. A safe decision requires verifying the token, performing exact-match mapping per issuer/audience/version, combining principal and resource context, and enforcing deny-by-default at the service actually accessing the data.
