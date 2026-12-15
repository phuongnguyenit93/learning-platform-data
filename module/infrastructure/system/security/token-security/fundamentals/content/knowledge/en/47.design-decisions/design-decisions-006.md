# Choosing scope vs. role claim

> **Chapter:** Design decisions  
> **Module:** SECURITY_TOKEN_SECURITY_FUNDAMENTALS  
> **Context:** Understand trust models and secure token lifecycles; distinguish JWTs, opaque tokens, access tokens, and refresh tokens in authentication, authorization, and OAuth 2.0/OIDC; issue and verify claims, scopes, audiences, storage, revocation, and defenses against stolen or replayed tokens.

## Learning objectives

After this lesson, learners can:

1. Distinguish **OAuth scope** from **role claim** in terms of meaning, issuance source, and usage boundaries.
2. Choose an appropriate model for API authorization, internal business logic, and service-to-service communication.
3. Identify when to use scopes, roles, permission claims, or a combination of multiple types.
4. Design access tokens with audience, scope, and role claims aligned to trust boundaries.
5. Map claims to authorities in Spring Security without confusing role prefixes and scope prefixes.
6. Evaluate token size, revocation latency, tenant context, scalability, and information exposure risks.
7. Build decision matrices and tests for authorization decisions.

## 1. The problem: scope or role claim?

When an API receives an access token, it must decide which actions the subject is permitted to perform. Two common approaches are:

- **Scope:** the token carries permissions granted for a resource/API, such as reading orders or creating payments.
- **Role claim:** the token carries the subject's role within an application or business domain, such as tenant administrator, support agent, or accountant.

For example, a user has the `TENANT_ADMIN` role in an organization management system. That role may allow managing members, viewing settings, and reading reports. However, when calling the Orders API, the API may only need to know whether the token was granted `orders.read` or `orders.write` scope.

These two approaches answer related yet distinct questions:

- Scope: **which API/resource is the token granted access to, and which capabilities can it perform?**
- Role: **which position or permission group does the subject hold in the business domain?**

There is no rule that a system must use only one of the two. The decision depends on API boundaries, the business permission model, how the Authorization Server issues tokens, and where policies need to be enforced.

~~~mermaid
flowchart TD
    T["Verified access token"] --> S["Scope<br/>orders.read"]
    T --> R["Role claim<br/>TENANT_ADMIN"]
    S --> A["API capability<br/>granted for resource"]
    R --> P["Business role<br/>assigned to subject"]
    A --> D["Authorization decision"]
    P --> D
    D --> X["Check tenant, ownership,<br/>state, and policy"]
    X --> O["Allow / Deny"]
~~~

## 2. What is a scope?

In OAuth 2.0, a **scope** is a string representing the permission range a client requests and the Authorization Server can grant. Scopes are commonly used to restrict API or resource access. For example:

- `orders.read`
- `orders.write`
- `inventory.read`
- `payments.create`
- `profile.read`

The client can request scopes when asking for an access token, but the Authorization Server decides which scopes to grant based on client registration, consent, subject, resource, and policy. A requested scope does not guarantee that the scope will be granted.

### Scopes bound to resources

A scope must have a clear meaning to the resource server responsible for enforcing it. For example:

| Resource server | Scope | Meaning |
|---|---|---|
| Orders API | orders.read | Read order data per policy |
| Orders API | orders.cancel | Cancel orders per policy |
| Inventory API | inventory.read | Read inventory levels |
| Payment API | payments.create | Create a payment request |
| Profile API | profile.read | Read permitted profile |

A scope does not automatically prove access rights to every record. A token with `orders.read` may still only be permitted to read orders belonging to a specific tenant or subject. The API must check object-level authorization, tenant, and business state.

### Scopes in tokens

A JWT access token can contain scopes as a space-delimited string:

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "alice",
  "aud": ["orders-api"],
  "scope": "orders.read orders.cancel",
  "exp": 1893456000
}
~~~

Some providers use an `scp` array claim or a custom structure. The representation is not always identical; the resource server must follow the Authorization Server's contract and the token profile in use.

Scopes are typically mapped to authorities with the `SCOPE_` prefix in Spring Security, such as `SCOPE_orders.read`. This is a framework mapping convention, not mandatory content inside the OAuth scope string itself.

## 3. What is a role claim?

A **role** is a role assigned to a principal within a business domain or application. For example:

- `TENANT_ADMIN`
- `ORDER_MANAGER`
- `FINANCE_APPROVER`
- `SUPPORT_AGENT`
- `AUDITOR`

Roles typically group several related permissions. For instance, `ORDER_MANAGER` may be permitted to view orders, update statuses, and process cancellation requests. However, role semantics are defined by the organization and application; OAuth 2.0 does not standardize a universal role claim across all Authorization Servers.

A JWT can contain a role claim:

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "alice",
  "aud": ["orders-api"],
  "roles": ["ORDER_MANAGER", "TENANT_ADMIN"],
  "tenant_id": "tenant-a",
  "exp": 1893456000
}
~~~

In this example, `roles` is a claim defined by the system's own contract. Another provider might place roles in nested claims such as `realm_access.roles` or `resource_access.orders-api.roles`. The resource server must not assume every token uses the same claim name or structure.

### Roles are usually bound to subjects and business domains

A role can be assigned:

- System-wide: `PLATFORM_AUDITOR`.
- Within a tenant: `TENANT_ADMIN` of tenant A.
- Within an application: `ORDER_MANAGER`.
- Within a resource scope: `PROJECT_MAINTAINER` of a specific project.

Roles without a clear scope easily cause privilege escalation bugs. If someone is `ADMIN` in tenant A, it must never be inferred that they are `ADMIN` in tenant B.

### Role claims are snapshots at token issuance time

If the Authorization Server writes roles into a JWT, the resource server usually observes the role state at the time the token was issued. When a role is removed, a self-contained JWT may continue carrying the old role until expiration, unless there is an additional status check or revocation mechanism.

Therefore, role claims must be designed alongside token lifetimes, refresh policies, revocation, and permission-change propagation requirements.

## 4. How do scopes and roles differ?

| Criterion | Scope | Role claim |
|---|---|---|
| Meaning | Capabilities/permission range granted to an access token | Subject's role within an application/business domain |
| Issuance source | Authorization Server based on client, subject, resource, and policy | Identity/authorization domain assigned to user or workload |
| Scope/Reach | Typically bound to API/resource and grant | Typically bound to subject, tenant, or application |
| Lifecycle | Follows access token/grant and authorization policy | Follows membership/role assignment, though claims in JWT are snapshots |
| Examples | `orders.read`, `payments.create` | `ORDER_MANAGER`, `FINANCE_APPROVER` |
| Usage | API checks capabilities granted to the token | API or service interprets the role per policy |
| Portability | Can be standardized per resource/API contract | Often depends on the organization's role model |
| Risks | Overly broad scopes or not bound to the right audience | Global roles, stale roles, or exposing internal structure |
| Common Spring authority | `SCOPE_orders.read` | `ROLE_ORDER_MANAGER` |

Do not conclude that scopes are always finer-grained than roles or that roles are always broader than scopes. A system might define very broad scopes and very specific roles. What matters is that semantics, owners, and enforcement points are clearly defined.

## 5. When to choose scopes?

Scopes are usually the right choice when permissions need to be expressed clearly in the contract between the OAuth client and the resource server.

Choose scopes when:

- The API needs to distinguish read, write, create, cancel, or approve permissions.
- Clients should only receive a specific set of capabilities per resource.
- You need to downscope tokens per call or during token exchange.
- Multiple clients have different permissions on the same API.
- You want resource servers to check permissions without understanding the entire enterprise job-title hierarchy.
- You need to control service-to-service permissions by audience/resource.

For example, a mobile client only needs `orders.read`; an internal sync service needs `orders.read` and `orders.write`; a payment worker needs `payments.create`. Scopes let the Authorization Server grant the exact capabilities per client and resource.

### Scopes should follow API capabilities

Scope names should be stable, have an owner, and be documented. Avoid vague names like `admin`, `full_access`, or `all` without clear semantics. Overly general scopes defeat the benefit of least privilege.

Some principles:

- Separate read and write permissions when risks differ.
- Separate sensitive operations like `refund`, `approve`, or `delete`.
- Do not use scopes to encode every business condition.
- Restrict scopes by audience/resource.
- Check object-level and tenant permissions after scope validation.
- Have a versioning/migration plan when changing scope semantics.

## 6. When to choose role claims?

Role claims fit when the application needs to make decisions based on a subject's stable role and multiple methods/features interpret that same role.

Choose role claims when:

- The business already has a clear role model such as auditor, approver, or manager.
- Multiple operations within the same application share a permission group.
- Permissions are centrally managed by user/tenant membership.
- Services need to distinguish users and types of business responsibility.
- Roles are issued from a trusted identity/authorization source with clear update policies.

For example, `FINANCE_APPROVER` may be allowed to approve a transaction type, yet approval must still check limits, tenant, transaction state, separation of duties, and transaction creator.

### Do not use roles to replace all API controls

If you only check `TENANT_ADMIN`, a token could carry overly broad administrative privileges across many APIs. A role that is meaningful in a tenant management app does not necessarily confer rights to call the Payment API or read sensitive data across every resource.

Roles can be used to determine permission groups, then mapped to specific capabilities at the service. Under an OAuth API contract, scopes still help constrain token rights to a resource server.

## 7. Combined scope and role model

Many systems should use both, with distinct responsibilities:

- Scopes restrict the capabilities granted to the access token for an API.
- Roles provide the subject's business role context.
- Tenant/membership determines organizational boundaries.
- Object-level policies determine whether the subject can act on a specific resource.

For example, Alice has the `ORDER_MANAGER` role in tenant A. The access token for Orders API has scopes `orders.read` and `orders.cancel`. When Alice cancels `order-a1` belonging to tenant A, the API checks scope, role, tenant, ownership/workflow, and order status.

~~~mermaid
flowchart TD
    T["Access token"] --> V["Validate issuer, audience,<br/>signature/introspection, expiry"]
    V --> S["Scope check<br/>orders.cancel"]
    S --> R["Role check<br/>ORDER_MANAGER"]
    R --> N["Tenant membership<br/>tenant-a"]
    N --> O["Object/workflow policy<br/>order-a1"]
    O --> A["Allow cancel"]
    S --> D["Deny"]
    R --> D
    N --> D
    O --> D
~~~

Not every API needs every layer. Apply only the conditions that make business sense, but never skip object-level authorization merely because scope and role are valid.

## 8. Decision matrix: choosing by need

| Need | Suitable choice | Rationale |
|---|---|---|
| API only needs specific read/write permissions | Scope | Clear capabilities per resource |
| Multiple clients call the same API with different permissions | Scope | Authorization Server issues distinct permissions per client/grant |
| Business has role groups like auditor/approver | Role claim or role lookup | Reflects subject's responsibility |
| Role is meaningful only within one tenant | Role + tenant context | Prevents role from being applied cross-tenant |
| Service-to-service not representing a user | Scope with workload/client identity | Constrains workload capabilities |
| Service calling on behalf of a user | Scope + subject/actor context, optionally role | Preserves API permissions and user context |
| Permissions change very frequently | Authorization lookup/introspection or short-lived token | Reduces time old role snapshots remain valid |
| API needs per-object permission control | Scope/role combined with object policy | Claims do not replace ownership/relationship checks |
| Token must stay minimal | Minimal scopes or policy lookup | Avoids embedding the full role/permission graph |
| Multiple apps have different role semantics | Scopes per API; role mapping at each domain | Avoids coupling to internal roles across systems |

### Quick decision rules

1. If the question is "which capabilities of this API is the client allowed to call?", start with scope.
2. If the question is "what business responsibility does the subject have in this domain?", use role.
3. If both are needed, keep their semantics separate and check them independently.
4. If permissions depend on records, tenants, amounts, or workflow state, use server-side authorization policies.
5. If permission changes must take effect nearly immediately, consider introspection, online policy checks, or short token lifetimes with a revocation strategy.

## 9. Designing claims and token payloads

Example token combining scope, role, and tenant:

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "user-123",
  "aud": ["orders-api"],
  "client_id": "web-portal",
  "scope": "orders.read orders.cancel",
  "roles": ["ORDER_MANAGER"],
  "tenant_id": "tenant-a",
  "exp": 1893456000
}
~~~

Each field must be understood:

- `iss`: token issuer.
- `sub`: subject the token represents.
- `aud`: resource server permitted to accept the token.
- `client_id`: associated OAuth client per token profile.
- `scope`: capabilities granted to the access token.
- `roles`: role claim per the system's custom contract.
- `tenant_id`: tenant context verified by the issuer.
- `exp`: token expiration timestamp.

Do not put the entire role, group, and permission graph into a JWT. Tokens can bloat, leak organizational structure, and create hard-to-revoke permission snapshots. Signed JWTs usually guarantee only integrity, not payload encryption; anyone holding the token can read claims.

### Role claims in access token or ID token?

API authorization should rely on the access token issued for the API. Do not extract roles from an ID token and use it as a credential to call APIs. ID tokens serve OIDC clients; their audience and purpose differ from access tokens.

If a client needs to render UI based on roles, it can use identity information appropriate for the OIDC client, but final security decisions must still be enforced by the API using the access token and server-side policies.

### Never trust client-supplied claims

Do not accept roles, scopes, or tenants from headers/bodies and load them straight into the SecurityContext. Claims must be issued by a trusted issuer, the token must be verified, and mappings must follow a registered schema.

## 10. Token size, privacy, and least privilege

Embedding many roles and permissions into tokens brings trade-offs:

- **Token size:** larger HTTP headers, impacting proxies, gateways, cookies, and request limits.
- **Privacy:** roles/groups can reveal job titles, projects, tenants, or internal relationships.
- **Staleness:** JWTs can hold stale roles until expiration.
- **Revocation:** role changes do not automatically modify already-issued JWTs.
- **Coupling:** resource servers become coupled to the Identity Provider's role structure.
- **Policy drift:** multiple services interpret roles inconsistently.

Scopes can also become too numerous or too broad. Do not solve the problem by stuffing all permissions into access tokens.

Prefer:

- Tokens containing only claims required by the resource server.
- Narrow audiences per API.
- Minimal scopes for operations.
- Role claims only when consumers genuinely need role semantics.
- Role-to-permission mappings managed in the authoritative domain.
- Token lifetimes matched to permission sensitivity.
- Introspection/online authorization for permissions requiring fast updates.
- Pseudonymization and log redaction for subject/role metadata.

## 11. Scopes, roles, and tenants in multi-tenant systems

A role like `TENANT_ADMIN` is not safely meaningful without tenant context. A user might be an admin in tenant A while only a member in tenant B.

Example:

~~~json
{
  "sub": "alice",
  "aud": ["orders-api"],
  "scope": "orders.read orders.cancel",
  "tenant_id": "tenant-a",
  "roles": ["TENANT_ADMIN"]
}
~~~

The API must verify that the role is bound to `tenant-a` and membership remains valid per policy. Do not accept an `X-Tenant-Id=tenant-b` header to override the tenant claim without a tenant-switching flow and membership verification.

If a user belongs to multiple tenants, you can use separate tenant-bound tokens per tenant context or online membership/policy checks. Avoid issuing a single token containing hundreds of tenants and all the user's roles if the API only needs one tenant at a time.

## 12. Service-to-service and client credentials

With the client credentials grant, the subject usually represents a client/workload rather than a user. In this case, scope is usually the natural way to restrict workload capabilities:

- `orders.read`
- `inventory.reserve`
- `reporting.export`

A workload might have a role claim such as `BATCH_PROCESSOR` or `BILLING_WORKER` if the role carries distinct domain semantics. However, do not add roles merely to duplicate scopes.

If a service calls on behalf of a user, token exchange can preserve the subject and express the actor. Then:
- Scope restricts target API permissions.
- Subject retains the identity of the user being represented.
- Actor indicates the service performing the action.
- Tenant/resource policy restricts data.
- Role claims are used only if downstream policies genuinely require those roles.

Do not forward a bearer token whose audience is service A directly to service B. Token exchange or a dedicated workload token must issue the appropriate audience and scope.

## 13. Mapping scopes and roles in Spring Security

Spring Security typically maps scopes to authorities with the `SCOPE_` prefix. Roles can be mapped with `ROLE_` if the application uses that convention.

Example checking scope:

~~~java
@PreAuthorize("hasAuthority('SCOPE_orders.read')")
public Order getOrder(String id) {
    return orderRepository.findById(id).orElseThrow();
}
~~~

Example checking role:

~~~java
@PreAuthorize("hasRole('ORDER_MANAGER')")
public void cancelOrder(String id) {
    orderWorkflow.cancel(id);
}
~~~

`hasRole('ORDER_MANAGER')` typically checks the `ROLE_ORDER_MANAGER` authority under the default role prefix. `hasAuthority` compares the exact authority string. Do not write `hasRole('ROLE_ORDER_MANAGER')` if the framework automatically prepends `ROLE_`.

### Mapping `scope` and `roles` claims

Example converter for a JWT with a string `scope` and a list `roles`:

~~~java
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;

import org.springframework.core.convert.converter.Converter;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;

public final class TokenAuthoritiesConverter
        implements Converter<Jwt, Collection<GrantedAuthority>> {

    private final JwtGrantedAuthoritiesConverter scopeConverter =
        new JwtGrantedAuthoritiesConverter();

    public TokenAuthoritiesConverter() {
        scopeConverter.setAuthoritiesClaimName("scope");
        scopeConverter.setAuthorityPrefix("SCOPE_");
    }

    @Override
    public Collection<GrantedAuthority> convert(Jwt jwt) {
        List<GrantedAuthority> result = new ArrayList<>();

        Collection<GrantedAuthority> scopes =
            scopeConverter.convert(jwt);

        if (scopes != null) {
            result.addAll(scopes);
        }

        List<String> roles = jwt.getClaimAsStringList("roles");
        if (roles != null) {
            roles.stream()
                .map(role -> new SimpleGrantedAuthority("ROLE_" + role))
                .forEach(result::add);
        }

        return result;
    }
}
~~~

Register the converter with the JWT authentication converter:

~~~java
@Bean
JwtAuthenticationConverter jwtAuthenticationConverter() {
    JwtAuthenticationConverter converter =
        new JwtAuthenticationConverter();

    converter.setJwtGrantedAuthoritiesConverter(
        new TokenAuthoritiesConverter()
    );

    return converter;
}
~~~

This example assumes the role claim is a top-level string list named `roles`. If the Identity Provider emits roles in a nested claim or uses `scp` instead of `scope`, write the converter to match that contract. Do not blindly trust any role claim just because it is present in the JWT; issuer, audience, signature, timestamps, and token profile must still be verified first.

### Combining scope and role in method policy

~~~java
@PreAuthorize(
    "hasAuthority('SCOPE_orders.cancel') " +
    "and hasRole('ORDER_MANAGER')"
)
public void cancelOrder(String orderId) {
    orderWorkflow.cancel(orderId);
}
~~~

This checks only capability and role. The service must still check tenant, ownership, order state, limits, and separation of duties if required by business rules.

## 14. Do not turn roles into global permissions

Names like `ADMIN`, `SUPERUSER`, or `SUPPORT` can be interpreted too broadly when multiple APIs share tokens.

Define:

- Which application does the role belong to?
- Which tenant does the role belong to?
- Which actions does the role permit?
- What time limits or conditions apply to the role?
- Which APIs are permitted to interpret that role?
- Which issuer issued the role?
- Does the role claim need to be in the access token, or can the service query policy?
- How quickly do role changes take effect?

You can namespace roles by domain, such as `ORDERS_MANAGER` or `BILLING_AUDITOR`. If a role is defined across multiple applications, do not assume identical names share identical meanings.

For privileged access such as platform admin or support access, require dedicated policies, specific resource scopes, time bounds, auditing, and revocation mechanisms.

## 15. Testing scope and role claims

A test suite must prove both allowed and denied cases.

### Test matrix

| Subject | Scope | Role | Resource | Expected result |
|---|---|---|---|---|
| Alice, tenant A | orders.read | ORDER_MANAGER | order A | Allow read |
| Alice, tenant A | orders.read | None | order A | Allow read if role not required |
| Alice, tenant A | orders.cancel | ORDER_MANAGER | order A | Allow if workflow valid |
| Alice, tenant A | orders.cancel | None | order A | Deny if policy requires role |
| Bob, tenant B | orders.read | B's ORDER_MANAGER | order A | Deny cross-tenant |
| Alice | profile.read | ORDER_MANAGER | Orders API | Deny due to missing scope |
| Service A | inventory.read | BATCH_PROCESSOR | Inventory API | Allow read per policy |
| Service A | inventory.read | BATCH_PROCESSOR | Payment API | Deny wrong audience |
| Alice | orders.cancel | Old ORDER_MANAGER | order A | Deny after revocation per SLA |
| Alice | orders.read | Forged role claim in header | order A | Ignore self-asserted claim |

### Testing mapping bugs

- Scope claim is a string while converter expects an array.
- Token uses `scp` while converter only reads `scope`.
- Role claim is missing or wrong type.
- Role claim is inside a nested object while converter reads top-level.
- Authority prefix is prepended twice.
- Role in tenant A is used for tenant B.
- ID token has roles while API accepts only access tokens.
- Token from another issuer has the same `roles` claim name.
- JWT role snapshot remains stale after membership revocation.
- Token exchange accidentally retains scopes or roles beyond needed permissions.

### Integration tests

Use JWTs signed with test keys or a test Authorization Server to verify:
- Issuer and audience.
- Signature and algorithm.
- Scope mapping.
- Role claim mapping.
- Tenant context and membership.
- Revocation/introspection if supported by the architecture.
- HTTP 401 for invalid tokens and 403 for valid tokens lacking permissions.

Tests that only construct a fake `Authentication` can check method authorization, but do not prove that the real JWT decoder or claim mapping works.

## 16. Anti-patterns to avoid

| Anti-pattern | Issue | Remediation |
|---|---|---|
| Using only `ADMIN` for every API | Overly broad permissions, breaks least privilege | Dedicated scopes per resource and action |
| Stuffing all permissions into JWT | Token bloat, staleness, hard to revoke | Include only needed permissions or use policy lookup |
| Using scopes instead of tenant/object policies | Risk of reading another tenant's data | Check tenant and resource ownership |
| Using role claims from ID tokens at APIs | Wrong token purpose/audience | Use access tokens for APIs |
| Trusting roles from headers/bodies | Clients can escalate their own privileges | Only use claims from verified tokens |
| Using identical role names across all domains | Inconsistent semantics | Namespace and document roles |
| Ignoring token lifetime when roles change | Stale permissions remain valid | TTL, revocation, or online policy |
| Mapping every group to a role | Token bloat and unintended permissions | Allowlist required groups/roles |
| Using roles as scopes | Mixes responsibility with API capability | Keep the two concepts separate |
| Granting every scope based on role without policy | Clients can receive broader access than needed | Scope per client/resource/consent |

## 17. Decision workflow for a new API

When designing API authorization, follow this sequence:

1. Identify the resource server and its dedicated audience.
2. List capabilities to protect: read, create, update, delete, approve, refund.
3. Identify which clients are permitted to request each capability.
4. Design minimal scopes and scope-issuance policies.
5. Determine whether any business roles are genuinely needed at the API.
6. Identify which tenant/app/domain owns the role and who issues it.
7. Decide whether roles reside in the access token or are looked up online.
8. Define tenant, actor, ownership, and workflow conditions.
9. Set token lifetimes/revocation suited to permission sensitivity.
10. Write negative tests for wrong audience, missing scope, wrong role, wrong tenant, and revoked permissions.

### Decision example: Orders API

Requirements:
- Web client reads the user's orders.
- Order manager can cancel orders within their tenant.
- Payment service must not call the order cancellation function.
- Platform support accesses only via a break-glass workflow.

The design can be:
- Audience: `orders-api`.
- Scopes: `orders.read`, `orders.cancel`.
- Role claim: `ORDER_MANAGER` only when business responsibility must be identified.
- Tenant: verified tenant context.
- Object policy: order belongs to the tenant and workflow permits.
- Support access: separate policy, short duration, audit, and approval.

The web client does not need `orders.cancel` just because the user is `ORDER_MANAGER` if that client only has read functionality. The Authorization Server issues scopes per client/resource and policy, while the API checks roles and object-level rules for sensitive operations.

## 18. Summary

**Scopes** represent capabilities granted by the Authorization Server to an access token and are typically bound to resources/APIs. **Role claims** represent the subject's role in an application or business domain; role structure and semantics are usually system-specific contracts rather than a universal OAuth 2.0 standard claim.

Prefer scopes to restrict client/API permissions by audience, and use roles when business logic genuinely needs to know the subject's responsibility. Both can be combined: scopes restrict capabilities, roles provide business context, and tenant and object-level policies decide whether a specific resource can be accessed.

The decision must account for token lifetime, permission changes, revocation, token size, privacy, multi-tenancy, and authority mapping at the resource server. **Choose claims by the authorization question they answer, keep semantics clear, and enforce permissions at the API; never let a broad role or scope become system-wide access.**
