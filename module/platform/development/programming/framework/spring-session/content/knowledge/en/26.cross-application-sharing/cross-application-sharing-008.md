# Tenant Isolation Through Identity, Storage, and Authorization Design

Spring Session allows multiple application instances to share a session store such as Redis or JDBC. This sharing capability enables horizontal scaling and can support certain multi-application architectures. However, when a system serves multiple tenants, sharing a datastore does not mean tenants are permitted to share session state. Each session must be bound to the exact identity and tenant; every request must enforce authorization within that tenant's scope.

Tenant boundaries must be defended across multiple layers: tenant identification, cookies or headers carrying the session ID, namespaces or repositories, session data, principals, business queries, and logout flows. Simply adding `tenantId` to a URL or session attribute without server-side verification can still leave an application vulnerable to cross-tenant access.

## 1. Distinguishing Application, Tenant, Principal, and Session

These four concepts play distinct roles:

- **Application:** a deployed system or client, such as an admin portal and a sales API.
- **Tenant:** an organization or independent data space within an application, such as Company A and Company B.
- **Principal:** an authenticated identity, typically a user or service account.
- **Session:** the login state of a specific client, identified by a session ID.

A principal may belong to one tenant or hold permissions across multiple tenants. A principal can also hold multiple sessions across different devices. A session ID is not a tenant ID and should never be used to infer a tenant by parsing the ID string.

Example:

~~~text
Application: billing-portal
  Tenant: tenant-17
    Principal: user-42
      Session: opaque-session-id-A
      Session: opaque-session-id-B
  Tenant: tenant-29
    Principal: user-88
      Session: opaque-session-id-C
~~~

A session ID should be a random, unpredictable identifier containing no username, tenant name, or business details. The server stores the relationship between session, principal, and tenant in controlled server-side data.

## 2. Tenant Isolation Principles

A secure design must guarantee:

1. The tenant is resolved from a trusted source and verified against the authenticated identity.
2. A session bound to one tenant cannot silently switch to another tenant merely because the client changes a URL or header.
3. Every business data query includes a server-side tenant predicate.
4. Repositories or namespaces never cause applications/tenants to misread each other's sessions.
5. Cookies and headers do not inadvertently send the same session ID to unrelated applications or tenants.
6. Logout and session revocation have explicit scope: single device, single principal, single tenant, or entire account.
7. Logs, backups, and administrative tools preserve tenant boundaries.

Never treat a client-supplied `tenantId` as proof of access. Headers like `X-Tenant-ID`, query parameters, subdomains, or paths are only contextual hints. The backend must map them to a valid tenant and verify that the principal is authorized for that tenant.

## 3. Resolving Tenant from Host or Access Domain

Many systems use subdomains or custom domains to identify tenants:

~~~text
tenant-17.example.com
tenant-29.example.com
customer-a.example.net
~~~

The host can be a convenient clue for locating the tenant, yet it does not by itself prove user authorization. The workflow should be:

1. Read the normalized host from the request after validating proxy/forwarded headers.
2. Look up the host in the tenant registry to obtain the internal tenant ID.
3. Authenticate the user.
4. Verify that the principal holds membership or permissions in that tenant.
5. Bind the verified tenant to the request/security context for downstream layers.

Do not accept `X-Forwarded-Host` or `X-Forwarded-Proto` from arbitrary clients. Trust forwarded headers only from properly configured reverse proxies. Otherwise, an attacker could spoof the host to select a tenant or corrupt cookie domains.

For applications using a shared host and an `X-Tenant-ID` header, the backend must verify that the tenant ID belongs to the set of tenants the principal is allowed to access. Never use the raw header value directly as the sole predicate for repositories or queries.

## 4. Binding Tenant to Principal and Session

After authenticating and selecting a valid tenant, the application can store the internal tenant ID in the `SecurityContext`/principal and in the session to enforce consistency across requests.

Example of a tenant-aware principal:

~~~java
public interface TenantAwarePrincipal {
    String getTenantId();
    String getSubjectId();
}
~~~

Upon successful login, the authentication flow can save the verified tenant into the session:

~~~java
import jakarta.servlet.http.HttpSession;
import org.springframework.security.core.Authentication;
import org.springframework.security.web.authentication.AuthenticationSuccessHandler;
import org.springframework.security.web.authentication.SavedRequestAwareAuthenticationSuccessHandler;

class TenantAwareLoginSuccessHandler
        extends SavedRequestAwareAuthenticationSuccessHandler {

    @Override
    public void onAuthenticationSuccess(
            jakarta.servlet.http.HttpServletRequest request,
            jakarta.servlet.http.HttpServletResponse response,
            Authentication authentication)
            throws java.io.IOException, jakarta.servlet.ServletException {

        Object principal = authentication.getPrincipal();
        if (principal instanceof TenantAwarePrincipal tenantPrincipal) {
            HttpSession session = request.getSession();
            session.setAttribute("APP_TENANT_ID",
                tenantPrincipal.getTenantId());
        }

        super.onAuthenticationSuccess(request, response, authentication);
    }
}
~~~

This example illustrates the principal contract; the application must ensure the tenant inside the principal was verified against the membership/identity service before the success handler runs. Never write a tenant into the session by trusting an unverified form field or header.

The tenant ID in the session supports consistency checks, not standalone authorization. Each request still needs current authentication and permission checks. If a user's permissions are revoked, an old session must not continue granting access merely because `APP_TENANT_ID` remains present.

## 5. Verifying Tenant at the Start of Every Request

In Servlet applications, a filter or Spring Security authorization component can verify that the requested tenant matches the tenant in both the principal and the session.

Example verification logic:

~~~java
String requestedTenant = tenantResolver.resolveValidatedTenant(request);
Authentication authentication =
    SecurityContextHolder.getContext().getAuthentication();

if (!(authentication.getPrincipal() instanceof TenantAwarePrincipal principal)) {
    throw new AccessDeniedException("Tenant-aware principal required");
}

String authenticatedTenant = principal.getTenantId();
HttpSession session = request.getSession(false);
String sessionTenant = session == null
    ? null
    : (String) session.getAttribute("APP_TENANT_ID");

if (!authenticatedTenant.equals(requestedTenant)
        || !authenticatedTenant.equals(sessionTenant)) {
    throw new AccessDeniedException("Tenant context mismatch");
}
~~~

This illustrative logic should execute after Spring Security establishes `Authentication` and before controllers access tenant data. If the application permits one principal to access multiple tenants, do not compare rigidly against a single tenant; instead verify membership for the selected tenant and manage per-request tenant context explicitly.

Never use a session attribute as the sole source of user identity. The authenticated principal and current permissions must be authoritative. If the session is missing, expired, or the tenant attribute mismatches, reject protected requests and require re-authentication/re-selection per workflow.

## 6. Isolating Session Stores by Application and Tenant

Spring Session provides a repository abstraction, yet it does not automatically create tenant boundaries simply because an application stores `tenantId` in the session. Choose a storage model aligned with the required isolation level.

### Single Shared Repository, Namespaced per Application

Instances of the same application share a Redis namespace or JDBC schema/tables. Sessions hold the verified tenant ID; authorization checks the tenant on every request.

Advantages:

- Simple to operate and resource-efficient.
- Fits when tenants share the same trust boundary and operational policy.
- Instances can share sessions without sticky routing.

Limitations:

- Authorization bugs can expose cross-tenant data.
- Store ACLs typically grant permissions to the entire application rather than isolating per tenant.
- Backups, restores, and administrative operations have broad scope.

This is a common pattern for multi-tenant SaaS, yet it demands consistent tenant enforcement across every data layer.

### Dedicated Repository or Database per Tenant

For strict isolation requirements, you can use a dedicated Redis deployment, dedicated database, or dedicated schema/database user per tenant. Each instance or request path connects to the matching store once the tenant is resolved from a trusted source.

Advantages:

- Reduces blast radius if one tenant's credentials or data are exposed.
- Supports separate retention, backup, keys, and administrative access.
- Easier to satisfy data residency or customer contract requirements.

In return, you must manage multiple repositories, connection pools, backups, migrations, and monitoring. Selecting a repository by tenant requires determining the tenant context before loading the session. You cannot read the tenant from an unloaded session first in order to pick the store used to load that session; that dependency cycle requires explicit design.

### Do Not Assume Redis Logical Databases Are a Security Boundary

Redis logical databases or key prefixes help organize data, yet they do not replace ACLs, network isolation, and dedicated credentials. In Redis Cluster, logical databases other than 0 are not supported as in standalone Redis. When strong isolation is needed, consider separate deployments/clusters or platform-supported credential and ACL separation.

With JDBC, separate schemas or databases can establish stronger boundaries when DB privileges are configured properly. Merely changing a table prefix while all tenants share a single account able to read all tables does not create strong isolation.

## 7. Redis Namespaces and JDBC Schemas

With the Redis repository, namespaces separate application sessions:

~~~yaml
spring:
  session:
    redis:
      namespace: billing-portal:session
~~~

All instances of `billing-portal` must use the exact same namespace. Another application should use its own namespace, such as `inventory-api:session`. Never let two applications with different principal models, serializers, or security contexts share a namespace just because they connect to the same Redis server.

Namespaces separate applications; they do not automatically isolate tenants within an application. If tenant-level storage isolation is required, design additional repository/database separation or a supported, tested partitioning mechanism.

With JDBC, schemas or databases can be separated per application/tenant. If sharing a schema and standard Spring Session tables, inspect how the repository accesses the schema, SQL privileges, and migrations. Do not assume simply adding a `tenant_id` column to the standard table causes the repository to filter automatically; default Spring Session JDBC is not a general row-level tenant policy engine.

## 8. Cookies and Domains Can Widen Tenant Boundaries

Cookies are sent based on domain and path. If all tenants use subdomains under a single domain, setting `Domain=.example.com` can cause cookies to be sent across multiple subdomains. This can cause tenant A's session ID to appear in requests to tenant B's host if cookie conditions match.

To reduce risk:

- Prefer host-only cookies when each tenant has its own host.
- Omit `Domain` on the parent domain unless sharing cookies across subdomains is necessary.
- Use distinct cookie names across applications sharing a host/path.
- Consider the `__Host-` prefix for security-sensitive cookies: requires `Secure`, `Path=/`, and no `Domain` attribute.
- Keep `HttpOnly`, `Secure`, and `SameSite` appropriately configured.
- Inspect actual `Set-Cookie` and `Cookie` headers across reverse proxies.

Example of a host-only cookie with a distinct name:

~~~java
DefaultCookieSerializer serializer = new DefaultCookieSerializer();
serializer.setCookieName("__Host-BILLING_SESSION");
serializer.setCookiePath("/");
serializer.setUseHttpOnlyCookie(true);
serializer.setUseSecureCookie(true);
serializer.setSameSite("Lax");
// Do not call setDomainName(): cookie remains scoped to the current host.
~~~

The `__Host-` prefix requires the cookie to be `Secure`, `Path=/`, and have no `Domain`. Confirm browser support and that application configuration satisfies every requirement. If a cross-subdomain cookie is needed for a shared login flow, treat that as a trust boundary decision; do not enable it broadly just to skip re-authentication.

`Path` is not a strong security boundary. Another application on the same host may share paths and collide on cookie names; use separate cookie names or isolate hosts whenever possible.

## 9. Is Cross-Application Session Sharing Truly Necessary?

Two applications sharing Redis does not mean they should share the same session ID and all session attributes. If applications A and B have different privileges, lifecycles, serializers, or trust levels, sharing sessions can cause:

- Application B reading `SecurityContext` or attributes created by A.
- Class/serializer changes in A breaking session deserialization in B.
- Logout in one application unexpectedly affecting the other.
- An authorization flaw in the weaker application escalating access in the other.
- Shared cookies being sent to multiple applications on the same domain.

For independent applications, the safer option is usually giving each application its own session while centralizing authentication via OpenID Connect/OAuth 2.0 or an Identity Provider. Users sign in once at the Identity Provider; each application creates its own session after verifying tokens/identity assertions. Global logout is handled through proper logout/token revocation mechanisms rather than directly sharing serialized `HttpSession` state.

Only share a single Spring Session when applications sit inside the same trust boundary, share compatible security models, use the same data structures, and have an explicit requirement. Limit session data to a minimal shared contract and prevent one application from writing attributes that another application interprets as elevated privileges.

## 10. Session Identification Does Not Replace Authorization

A valid session proves that the request holds the corresponding login state; it does not prove that the user is authorized to access every tenant or every resource.

Every data operation must check:

- Who is the current principal?
- Which tenant does the principal belong to or hold membership in?
- Which tenant owns the requested resource?
- Is the principal authorized to perform the specific action on that resource?

Example repository query enforcing tenant binding:

~~~java
Optional<Invoice> findByTenantIdAndId(
    String tenantId,
    UUID invoiceId
);
~~~

The service pulls `tenantId` from the verified tenant context, never directly from the request body:

~~~java
Invoice loadInvoice(UUID invoiceId, TenantContext tenantContext) {
    return invoiceRepository
        .findByTenantIdAndId(tenantContext.tenantId(), invoiceId)
        .orElseThrow(ResourceNotFoundException::new);
}
~~~

If a query uses only `invoiceId` without constraining the tenant, a user in tenant A can probe resource IDs belonging to tenant B. That is an IDOR/cross-tenant access vulnerability even though A's session is completely valid.

Apply the same principle to cache keys, object storage paths, message queues, scheduled jobs, exports, search indexes, and WebSocket destinations. Tenant boundaries must be preserved across every layer, not only inside the session.

## 11. Switching Tenants Within the Same Account

A user may belong to multiple tenants. Switching from tenant A to tenant B must be an authenticated, controlled operation:

1. The user requests a tenant switch.
2. The backend verifies the principal's membership and permissions in the target tenant.
3. The backend updates the tenant context through an intentional workflow.
4. Rotate the session ID or create a fresh session to reduce session fixation and stale-state confusion risks.
5. Clear previous tenant-specific attributes or initialize a clean session for the new tenant.
6. Emit an audit event containing principal, old tenant, new tenant, and outcome—never the session ID.

Do not merely overwrite `APP_TENANT_ID` based on a header and keep reusing old attributes. Shopping carts, permissions, workflows, or cache keys from tenant A could accidentally bleed into tenant B.

Where high isolation is required, consider one session per tenant or require re-authentication when switching tenants. When a principal holds multiple memberships, permissions must be re-evaluated for the target tenant on every request.

## 12. Logout and Tenant-Scoped Session Revocation

Define logout scope explicitly:

- Current device logout: invalidate the current session.
- Logout all devices for a principal within one tenant: locate and revoke sessions matching that principal/tenant.
- Logout across all tenants for a principal: revoke all sessions tied to the principal across every tenant.
- Account lock: block new authentication and revoke sessions per system-wide policy.

Do not delete all sessions sharing a username if usernames can collide across tenants or are not globally unique identifiers. Principal keys should include the tenant ID or an unambiguous global subject ID.

With indexed repositories, principal names can follow a tenant-qualified convention such as `tenant-17:user-42`. This convention must be stable, free of sensitive data, and applied consistently by resolvers. If using a global subject ID, still enforce tenant membership during authorization.

Multi-session revocation must handle races with concurrent new logins. If strict logout everywhere is required, use an authentication version/session generation or account-level revocation state outside the current session snapshot.

## 13. Serializers and Session Data Across Applications

When multiple applications read the same repository, the serializer is part of the data contract. Sessions may contain classes from application A's internal packages that application B lacks or runs at a different version. This can cause deserialization failures or incompatible data interpretation.

Principles:

- Do not share serialized sessions across independent applications just because they share Redis/JDBC.
- If sharing is unavoidable, define a small, stable, versioned DTO/attribute contract.
- Never store ORM entities, request objects, or internal object graphs directly.
- Never reuse the same attribute name for different meanings across applications.
- Test serializer compatibility during rolling deployments.
- Never allow one application to write attributes that another application treats as permissions or authentication status.

Per-application namespaces should be the default choice. When identity needs to be exchanged across applications, use signed tokens/assertions or a standard SSO protocol rather than using session attributes as an informal shared API.

## 14. Testing Tenant Isolation

Tests must prove that tenant A cannot read or modify tenant B's data even with A's own valid session.

| Scenario | Action | Expected verification |
| --- | --- | --- |
| Valid tenant | Log in user A on tenant A and read A's resource | Request permitted per authorization rules |
| Spoofed tenant header | User A sends B's `X-Tenant-ID` | Rejected if A lacks membership in B |
| Spoofed host/forwarded host | Send unmapped host or forged forwarded header | Cannot arbitrarily select a tenant |
| Cross-subdomain cookie | Send tenant A's cookie to host B | Host B does not accept A's session when host isolation is required |
| Repository namespace | Create session in app A then access app B | B cannot read A's session when namespaces are separated |
| Duplicate username across tenants | Two tenants share the same username | No principal confusion or cross-tenant session revocation |
| IDOR | User A requests resource ID belonging to B | Query includes tenant predicate and denies access |
| Tenant switch | User with A/B membership switches to B | Permissions are re-checked, session ID rotates, and A's state does not leak to B |
| Tenant-scoped logout | Revoke A's sessions | B's sessions are not accidentally deleted |
| Backup restore | Restore an older snapshot | Revoked sessions and tenant mappings are reconciled before serving traffic |
| Rolling deployment | Mixed versions reading the same session contract | Serializers and tenant contexts remain compatible |
| Cache/message isolation | Query cache or subscribe to another tenant's destination | Cannot read out-of-tenant data or messages |

Include integration tests against real Redis/JDBC and multiple applications or instances. Mocking `SecurityContext` is insufficient to prove cookie domains, namespaces, serializers, and repository isolation work properly.

## 15. Monitoring and Operations

Track metrics capable of surfacing cross-tenant access attempts:

- Requests rejected due to tenant context mismatch.
- Rate of tenant IDs from hosts/headers failing lookup.
- Session lookup misses broken down by namespace.
- Deserialization or serializer version mismatch errors.
- Frequency of principals holding multiple tenant memberships.
- Counts of tenant switches and session revocations.
- Queries missing a tenant predicate where detectable.
- Cookie, namespace, and repository configuration consistency across replicas.

Logs should include internal tenant IDs and request correlation IDs when permitted by policy, while omitting session IDs, cookies, tokens, or serialized attributes. With multi-tenant data, restrict dashboard and log access so one tenant cannot view another tenant's private telemetry if sensitive.

Backups and restores must preserve tenant boundaries. Never restore one tenant's snapshot into another tenant's namespace or database. If restoring could resurrect logged-out sessions, run post-restore revocation procedures before opening traffic.

## 16. Common Pitfalls

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Tenant A user reads B's data | Query lacks tenant predicate or trusts client tenant ID | Read tenant from verified context and add tenant predicate |
| Session cookie works on another subdomain | Cookie `Domain` set too broadly on parent domain | Switch to host-only cookies or separate domains/cookies by trust boundary |
| Application B reads A's session | Both applications share namespace and serializer | Separate namespaces; use standard SSO instead of sharing `HttpSession` |
| Two tenants with the same username collide | Principal name is not tenant-qualified or subject is not global | Use stable subjects and tenant-aware identity mapping |
| Switching tenants still shows old cart | Old tenant session attributes were not cleared or isolated | Rotate ID/create new session and clear tenant-scoped state |
| Spoofed tenant header is accepted | Backend treats header as authorization source | Check membership from `Authentication` and tenant registry |
| Wrong dedicated repository selected | Tenant routing relies on unverified input or config drift | Resolve tenant from a trusted source before selecting repository |
| Logging out one tenant logs out another | Revocation by username lacks sufficient scope | Qualify principal and tenant scope explicitly |
| Cross-application deserialization failure | Session holds incompatible classes/serializers | Separate namespaces or use a versioned DTO contract |

## 17. Design Checklist

- [ ] Clearly define application ID, tenant ID, subject/principal, and session ID.
- [ ] Use random session IDs; never embed tenant or personal info in the ID.
- [ ] Resolve tenant from verified host/registry or membership; never trust a standalone header.
- [ ] Bind the verified tenant to the principal and verify consistency on every request.
- [ ] Add tenant predicates to all data queries and cache keys.
- [ ] Separate namespaces per application; consider dedicated repositories/databases for tenants needing strong isolation.
- [ ] Never treat Redis key prefixes or logical DBs as the sole security boundary.
- [ ] Use host-only cookies and distinct cookie names when domain/app isolation is required.
- [ ] Never share the same `HttpSession` across independent applications; prefer OIDC/SSO with separate sessions.
- [ ] Design tenant switching, session rotation, and logout with explicit scopes.
- [ ] Test spoofed tenant headers, cookie reuse, IDOR, serializers, backup/restore, and multiple instances.
- [ ] Monitor tenant mismatches and keep session credentials out of logs and backups.

Tenant isolation in Spring Session is an end-to-end concern spanning identity, storage, and authorization. A session ID only identifies a session; the tenant must be verified from a trusted source and bound to the principal. Namespaces/repositories must be separated per application or tenant according to required isolation, cookies must have appropriate scope, and every business query must enforce the tenant constraint server-side. When these layers are designed consistently, sharing a session store across multiple instances or applications does not compromise data boundaries between tenants.
