# RBAC in applications — From business roles to backend access control

## 1. RBAC must become application behavior

An application having a `role` column in its user table does not mean it enforces Role-Based Access Control, abbreviated RBAC. What must be determined is which permissions a role confers, in which scope it is granted, and where the backend uses that information to control operations.

In the RBAC model, permissions are linked to roles, and users are linked to roles. Applications can add constraints and resource-relationship checks to satisfy business requirements. Foundational source: [NIST RBAC — FAQs](https://csrc.nist.gov/projects/role-based-access-control/faqs).

This lesson uses a multi-tenant customer support system as an example. Each tenant is an organization with its own ticket data. The system has requesters, support agents, support managers, and access administrators.

An implementation must be able to answer:

- Which tenant is Lan operating in, and which roles are currently effective for her there?
- Which permissions do those roles provide?
- Does the permission apply to the specific ticket being requested?
- If permissions change, within what timeframe do subsequent requests observe the change?
- Who is allowed to grant or revoke roles, and how are changes audited?

Signing in, SSO, or verifying an access token establishes identity. They do not by themselves answer all of the questions above.

## 2. Designing roles and permissions from business operations

### 2.1. Roles group responsibilities; permissions express operations

For the illustrative product, the development team agrees on these roles:

| Role | Responsibility |
| --- | --- |
| REQUESTER | Submit requests and track tickets they created |
| SUPPORT_AGENT | Read and handle assigned tickets |
| SUPPORT_MANAGER | View tickets in the tenant, assign and close tickets |
| ACCESS_ADMIN | Manage role assignments within delegated scope |

This is the example's design, not a standard role set for every system. Titles on an org chart can help discover responsibilities, yet should not automatically turn every title into a broad role.

Permissions are named after product capabilities:

```text
ticket:create
ticket:read:own
ticket:read:assigned
ticket:read:tenant
ticket:update:assigned
ticket:assign
ticket:close
access:role:assign
access:role:revoke
```

The suffixes `own`, `assigned`, and `tenant` are application conventions expressing scope. Colons carry no automatic security semantics; code must enforce the defined meaning.

For example, `ticket:read:assigned` only permits reading tickets where the current user is the assignee. You cannot merely check the permission string and ignore the ticket's assignment relationship.

### 2.2. Role–permission matrix

A small matrix serves as a contract between business owners, backend engineers, and testing:

| Permission | REQUESTER | SUPPORT_AGENT | SUPPORT_MANAGER | ACCESS_ADMIN |
| --- | --- | --- | --- | --- |
| ticket:create | Yes | No | No | No |
| ticket:read:own | Yes | No | No | No |
| ticket:read:assigned | No | Yes | No | No |
| ticket:read:tenant | No | No | Yes | No |
| ticket:update:assigned | No | Yes | No | No |
| ticket:assign | No | No | Yes | No |
| ticket:close | No | No | Yes | No |
| access:role:assign | No | No | No | Yes |
| access:role:revoke | No | No | No | Yes |

In this matrix, ACCESS_ADMIN cannot automatically view ticket contents. If the same person needs to perform both access administration and support, the product can assign the additional appropriate role.

The example also does not assume SUPPORT_MANAGER inherits SUPPORT_AGENT. Manager permissions are specified explicitly by the matrix. If inheritance is actually desired, declare and test the hierarchy deliberately.

### 2.3. Avoid scattering role names across business logic

An easy-to-write but hard-to-maintain pattern is:

```text
if user.role == "SUPPORT_MANAGER":
    allow assigning tickets
```

When the organization renames a role or adds another role allowed to assign tickets, many code locations must change.

With the matrix above, business services can check `ticket:assign`, while RBAC configuration determines which roles carry that permission. This remains RBAC because permissions are derived through roles, not granted arbitrarily per user.

Not every role-name check is wrong. An administrative governance rule might need to speak precisely about which roles may be granted. What to avoid is using role names as shortcuts for every business condition.

## 3. Role assignments must be scoped

### 3.1. Same person, different tenants, different permissions

Suppose:

```text
Lan:
    tenant-a -> SUPPORT_MANAGER
    tenant-b -> REQUESTER
```

Lan can view tickets across tenant A per manager permissions, yet must not use that permission to view all tickets in tenant B.

Therefore, a role assignment usually requires at least this tuple:

```text
principal + role + scope + validity status
```

In the example, scope is the tenant. Another application might use projects, warehouses, or business units. Never merge permissions across all scopes into one global permission set and apply it to every resource.

OWASP guides establishing trusted tenant context and enforcing data isolation across all application layers. Source: [OWASP Multi-Tenant Security](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html).

### 3.2. Tenant from the request is a choice to verify

A URL might look like:

```text
GET /api/tenants/tenant-b/tickets/ticket-204
```

`tenant-b` in the URL indicates the tenant the client wants to access. The backend must verify that the user is permitted to operate in that tenant and that the ticket actually belongs to the corresponding scope.

Do not treat an `X-Tenant-Id` header as proof of permission merely because the header name looks internal. Headers can be used inside architectures with established trust boundaries, yet origin and relationship to the principal must still be verified.

In the example model, tenant selection is resolved before creating the permission context used for the request. That context binds strictly to that tenant and must not be reused for another tenant.

## 4. RBAC data model for the example

### 4.1. Key relationships

A simple logical schema:

```text
app_users
    id, status

tenant_memberships
    user_id, tenant_id, status
    unique key: (user_id, tenant_id)

roles
    id, code, enabled

permissions
    code, enabled

role_permissions
    role_id, permission_code
    unique key: (role_id, permission_code)

role_assignments
    user_id, tenant_id, role_id
    status, valid_from, valid_until
    unique key in example: (user_id, tenant_id, role_id)

tickets
    id, tenant_id, requester_id, assignee_id
    status, version
```

This is a logical schema explaining relationships, not a complete database migration. Appropriate data types, foreign keys, indexes, and constraints must be added during implementation.

In this design, role definitions and the permission catalog are centrally managed. Tenants receive assignments referencing existing roles. If each tenant can create custom roles, the model must add role ownership and control which roles can be used in which tenants.

A role assignment should reference an existing membership and role. Renewals or revocations need separate history if business rules require auditing; do not infer history solely from the current row.

### 4.2. Computing effective permissions

Illustrative query for a model not yet using session-based role activation:

```sql
SELECT DISTINCT p.code
FROM role_assignments a
JOIN tenant_memberships m
  ON m.user_id = a.user_id
 AND m.tenant_id = a.tenant_id
JOIN app_users u
  ON u.id = a.user_id
JOIN roles r
  ON r.id = a.role_id
JOIN role_permissions rp
  ON rp.role_id = r.id
JOIN permissions p
  ON p.code = rp.permission_code
WHERE a.user_id = :authenticated_user_id
  AND a.tenant_id = :requested_tenant_id
  AND u.status = 'ACTIVE'
  AND m.status = 'ACTIVE'
  AND a.status = 'ACTIVE'
  AND r.enabled = TRUE
  AND p.enabled = TRUE
  AND a.valid_from <= :evaluation_time
  AND (
      a.valid_until IS NULL
      OR :evaluation_time < a.valid_until
  );
```

The user ID must be mapped from the authenticated identity. The requested tenant is a query parameter, while memberships and assignments in authoritative data determine effective permissions. Evaluation time is controlled by the backend.

The example assumes the current tenant was already verified as active. If tenant status affects permissions, it must participate in the context or corresponding lookup conditions.

Permissions from multiple assignments are unioned per the example matrix. This model does not define explicit deny. If adding deny, define precedence and combining rules explicitly rather than assuming all RBAC libraries share the same semantics.

### 4.3. Know where permissions come from

Returning only a set of strings suffices for some basic checks, yet investigations may need to know:

```text
ticket:read:tenant
    comes from role SUPPORT_MANAGER
    via Lan's assignment in tenant-a
    effective from approved time
```

Grant provenance can be stored or queried to explain decisions. It is not necessary to stuff all evidence into every request's token or log.

If the product supports session-based active role selection, permission calculation must restrict to accepted active roles. Never union all assigned roles and assume a UI role selector enforced dynamic constraints.

## 5. Request processing flow in the application

```mermaid
flowchart TD
    A["Client sends request"] --> B["Authenticate credential or session"]
    B --> C["Map to internal principal"]
    C --> D["Verify tenant and retrieve effective permissions"]
    D --> E["Check action at backend boundary"]
    E --> F["Read resource within right scope"]
    F --> G["Check relationships, state, and data fields"]
    G --> H{"Permitted?"}
    H -->|No| I["Stop and return appropriate error"]
    H -->|Yes| J["Execute, return allowed data, and record trail"]
```

This flow depicts responsibilities; it does not force every application to use the exact same number of layers. A scoped query can combine locating the resource with enforcing the allowed resource set.

### 5.1. Authentication and identity mapping

Applications may use server-side sessions or access tokens from an IdP. For federated identities, map issuer and subject to an internal user under trust contracts.

Never use a client-sent email as the user ID for authorization decisions. Emails can change, and different issuers can supply colliding subject strings.

After SSO, a user may be validly identified yet hold no membership or role in the requested tenant. In that case, never auto-grant SUPPORT_AGENT just to avoid an empty screen.

### 5.2. Backend enforcement points

The backend must make authorization decisions before returning sensitive data or causing protected side effects. REST endpoints, message handlers, admin tools, and background jobs must enforce controls matching how they invoke business logic.

OWASP recommends deny by default and checking permissions on every request. Source: [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

In the example, adding an endpoint to download all tickets as CSV requires a separately defined permission and data scope. Never assume reading one ticket automatically authorizes every form of bulk export.

### 5.3. Action permission is necessary, not the entire decision

Someone holding `ticket:update:assigned` may only update tickets assigned to them per product rules. If the ticket is locked or the operation only allows editing specific fields, the backend must check those conditions too.

Combining roles with requester, assignee, and object-state checks means the system is using RBAC alongside resource-level constraints. This is usually needed to express business rules accurately; never claim a single role label solves all object-level authorization.

## 6. Java example: checking permission to read the right ticket

### 6.1. Context created from trusted sources

The following Java snippet illustrates the read-authorization decision. It uses a permission snapshot already resolved for the right user and tenant. The snapshot must satisfy validity requirements designed by the application.

```java
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

public final class TicketReadPolicy {

    // Construct only after verifying user, tenant, and permission source.
    public record Context(
            UUID userId,
            UUID tenantId,
            Set<String> permissions) {

        public Context {
            Objects.requireNonNull(userId, "userId");
            Objects.requireNonNull(tenantId, "tenantId");
            permissions = Set.copyOf(permissions);
        }
    }

    // Metadata loaded from authoritative resource store.
    public record Ticket(
            UUID id,
            UUID tenantId,
            UUID requesterId,
            UUID assigneeId) {
    }

    public static boolean canRead(Context context, Ticket ticket) {
        if (context == null || ticket == null) {
            return false;
        }

        if (!context.tenantId().equals(ticket.tenantId())) {
            return false;
        }

        Set<String> permissions = context.permissions();

        if (permissions.contains("ticket:read:tenant")) {
            return true;
        }

        if (permissions.contains("ticket:read:own")
                && context.userId().equals(ticket.requesterId())) {
            return true;
        }

        return permissions.contains("ticket:read:assigned")
                && context.userId().equals(ticket.assigneeId());
    }
}
```

The code uses Java 17 records. It does not implement authentication, role queries, sessions, or HTTP error mapping.

Records do not make client data trustworthy. Never deserialize client-sent JSON directly into `Context` and treat it as proof of permission.

### 6.2. Outcomes per example matrix

| Context and ticket | Expected outcome |
| --- | --- |
| Lan has ticket:read:own, ticket created by Lan in current tenant | Allow |
| Lan has ticket:read:own, Minh's ticket in the same tenant | Deny |
| Minh has ticket:read:assigned, ticket currently assigned to Minh | Allow |
| Minh has ticket:read:assigned, ticket reassigned to someone else | Deny per evaluated metadata |
| Huy has ticket:read:tenant, ticket in same tenant | Allow |
| Huy has ticket:read:tenant in tenant A, ticket belongs to tenant B | Deny |
| An has only access:role:assign | Does not automatically get ticket read rights |

Returning allow only resolves object-level read permission in the stated model. The response must still include only fields permitted for that user type.

### 6.3. Placing policy calls inside services

An illustrative Java/Spring snippet:

```java
@Service
public class TicketService {

    private final TrustedContexts contexts;
    private final TicketRepository repository;

    public TicketService(
            TrustedContexts contexts,
            TicketRepository repository) {
        this.contexts = contexts;
        this.repository = repository;
    }

    @PreAuthorize("isAuthenticated()")
    public TicketView read(UUID tenantId, UUID ticketId) {
        var context = contexts.requireForTenant(tenantId);

        var ticket = repository
                .findByIdAndTenantId(ticketId, context.tenantId())
                .orElseThrow(TicketNotAccessibleException::new);

        if (!TicketReadPolicy.canRead(context, ticket)) {
            throw new AccessDeniedException("Access denied");
        }

        return TicketView.from(ticket);
    }
}
```

`TrustedContexts`, `TicketRepository`, `TicketView`, and domain exceptions are application components to provide. The repository in the example returns metadata matching `TicketReadPolicy.Ticket`; full persistence entities and mappings are omitted for brevity.

`requireForTenant` must verify user, membership, scope, and permission data meeting validity requirements. It must not merely copy the tenant ID from the URL.

The annotation here only requires an authenticated identity. The scoped RBAC and ticket-level decision sit in the context and policy. Omitting the policy check would leave the method short of the matrix's read requirements.

## 7. Integrating with Spring Security

### 7.1. Method security must be enabled

For method-protection annotations to be processed, the application must configure method security:

```java
@Configuration
@EnableMethodSecurity
public class MethodSecurityConfig {
}
```

Corresponding annotations belong to Spring Framework and Spring Security. Protected methods must sit on Spring-managed beans and be invoked through the appropriate protection mechanism. Spring Boot Starter Security does not enable method authorization automatically. Source: [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html).

The `TicketService` example above assumes this condition is met. Instantiating a service object via `new` on another execution path does not attach security interceptors to it.

In proxy-based Spring AOP configurations, calls from one method to another on the same object via `this` bypass the proxy. Do not treat self-invocation as evidence that annotations were enforced. Source: [Spring Framework — Proxying Mechanisms](https://docs.spring.io/spring-framework/reference/core/aop/proxying.html).

### 7.2. Distinguishing role, authority, and application permission

Spring Security represents granted permissions via `GrantedAuthority`. By default, `hasRole("SUPPORT_MANAGER")` looks for an authority prefixed with `ROLE_`; `hasAuthority` checks the exact specified authority string. Source: [Spring Security — Authorization Architecture](https://docs.spring.io/spring-security/reference/servlet/authorization/architecture.html).

| Expression | Meaning under related default configuration |
| --- | --- |
| hasRole("SUPPORT_MANAGER") | Looks for ROLE_SUPPORT_MANAGER |
| hasAuthority("ROLE_SUPPORT_MANAGER") | Looks for exact string ROLE_SUPPORT_MANAGER |
| hasAuthority("ticket:assign") | Looks for exact string ticket:assign |

If the application maps domain permissions into authorities, `hasAuthority("ticket:assign")` can serve as part of control. However, the authority set must preserve exact scope, or a dedicated guard must check scope before side effects.

An authority named SUPPORT_MANAGER does not carry tenant information on its own. If tenant A's manager role was flattened onto a global principal, a bare role expression can evaluate too broadly when an endpoint processes tenant B.

The lesson example keeps scoped permission decisions inside `TrustedContexts` and policy to highlight that boundary.

### 7.3. JWT scopes do not automatically become internal permissions

Spring Security's Resource Server maps OAuth scopes to authorities prefixed with `SCOPE_` by default. Custom claims like `roles` do not automatically carry internal permission-matrix semantics without configuring corresponding mappings. Source: [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html#oauth2resourceserver-jwt-authorization).

Options include:

- IdP issues roles or permissions under a trusted contract and the application maps them under control.
- Application receives the verified identity and looks up internal role assignments locally.
- A hybrid model, with clear sources of truth and consistency rules for each entitlement type.

These are architectural choices, not reasons to trust arbitrary claims presented by a client. Verification of access tokens, issuer, audience, and profile conditions must still be configured properly.

SSO answers who signed in. An IdP group named "Support" turns into a support role only if that mapping relationship is governed and accepted by the system.

### 7.4. HTTP rules must cover endpoints

Request authorization configuration should declare public endpoints, protected endpoints, and behavior for unmatched paths. HTTP controls guard the perimeter; services hold scoped and object-level business conditions.

Do not protect only `GET /tickets/{id}` while forgetting attachments, search APIs, exports, or legacy API versions. Role-administration endpoints are also resources needing authorization, not exempt merely because they live inside an admin portal.

## 8. Data queries, updates, and the UI

### 8.1. Lists must reflect exact scope

For REQUESTER, lists show tickets created by that user in the permitted tenant. For SUPPORT_AGENT, lists show assigned tickets. For SUPPORT_MANAGER, lists can include all tickets in the tenant per the matrix.

The backend should determine the permitted dataset before computing counts, pagination, and exports. Fetching all data and only hiding rows in the UI leaks data or metadata.

A conceptual scope predicate:

```text
tenant_id = authorizedTenant
AND (
    has ticket:read:tenant
    OR (has ticket:read:own AND requester_id = actor)
    OR (has ticket:read:assigned AND assignee_id = actor)
)
```

The "has permission" predicates must be computed by the backend from a trusted context. Never pass a `canReadTenant=true` flag from the request into queries.

If sharing relationships become more complex, adjust the predicate accordingly. Never broaden to "all tickets in the same tenant" merely because relationship queries are harder to write.

### 8.2. Updates must enforce conditions at the write boundary

Permission `ticket:update:assigned` must not turn into permission to modify all fields of the entity. For example, a content-update DTO should not also permit altering `tenant_id`, requester, or assignee.

Suppose a ticket was reassigned after a request read its metadata. An update statement needs to handle concurrency conditions appropriately:

```sql
UPDATE tickets
SET response_draft = :new_draft,
    version = version + 1
WHERE id = :ticket_id
  AND tenant_id = :authorized_tenant_id
  AND assignee_id = :authenticated_user_id
  AND status = 'IN_PROGRESS'
  AND version = :expected_version;
```

This illustrative statement assumes drafts can only be edited while the ticket is in progress. It does not replace checking `ticket:update:assigned` or account status.

Ticket `version` does not automatically detect that a role was revoked elsewhere. The system must handle permission data freshness with its own appropriate mechanism.

### 8.3. UI uses capabilities to assist users

The frontend can ask the backend which operations the user can perform in the current tenant, and then hide or disable inapplicable buttons.

Illustrative example response:

```json
{
  "tenantId": "tenant-a",
  "capabilities": [
    "ticket:read:assigned",
    "ticket:update:assigned"
  ]
}
```

This list aids navigation and user experience. It does not replace decisions at action-request time, nor prove permissions on every ticket.

When switching tenants, the frontend must refresh capabilities and related data. The backend must still verify scope even if the frontend has a bug or a client calls APIs directly.

## 9. Role administration and lifecycle

### 9.1. Assigning roles is also a privileged operation

Holding `access:role:assign` must not be interpreted as ability to grant every role to anyone in any tenant.

In the example, administrative policy must define:

```text
Who may assign?
Which roles may be assigned?
To which principals?
In which tenant or scope?
For what time window?
Is someone else's approval required?
```

The grantable role list can be bounded by the administrator's responsibility. Never let clients self-declare new role names or add permissions to a role and then use assignment rights to escalate their own privileges.

Separating role-definition editing from role assignment is helpful when impact levels differ. Editing a role held by many users can expand access for all linked assignments.

### 9.2. Illustrative grant and revocation workflow

A role assignment flow:

1. Verify actor and administrative scope.
2. Check target principal and valid membership.
3. Check target role is in the assignable list.
4. Apply approval or separation-of-duties rules if applicable.
5. Persist assignment with effective timestamps.
6. Update or invalidate derived permission data.
7. Write an audit event with actor, target, scope, reason, and outcome.

Revocation must update the source of truth and make enforcement points aware within the chosen validity target. Removing a role on an admin screen does not prove tokens or caches in services have dropped the permission.

### 9.3. Onboarding, transfers, and offboarding

When a new user joins, assign roles based on confirmed duties. Do not copy an existing employee's roles as a template along with all their historical exceptions.

When transferring teams, review both new and old permissions. Only adding new roles accumulates privileges over time.

When a user leaves the organization, handle sign-in capability, memberships, role assignments, sessions, and related grants. Disabling login does not automatically delete previously granted entitlements; revoking roles also does not close every credential across every architecture.

Workloads have their own lifecycle. A service account processing tickets should not share credentials with staff or receive SUPPORT_MANAGER merely for convenience. Define the exact operations, scope, and delegation relationships the workload needs.

## 10. Caches, tokens, and revocation latency

### 10.1. Where permissions are stored is a consequential decision

| Provisioning approach | Benefit | What must be designed |
| --- | --- | --- |
| Live lookup from authoritative source at evaluation | Easy to correlate with current state | Latency, availability, and true source freshness |
| Cache or local replica | Reduces lookup cost | Properly scoped keys, invalidation, latency monitoring |
| Roles or permissions in access tokens | Carries snapshot to services | Lifetimes, revocation, and stale-claim limits |
| Server-side session context | More centralized state control | Multi-instance sync, context updates, and failure behavior |

Availability does not equal freshness. OWASP recommends defining sources of truth, freshness requirements, and behavior when trustworthy decision data is unavailable. Source: [Authorization Policy and Data Distribution](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Policy_And_Data_Distribution_Cheat_Sheet.html).

### 10.2. A practical scenario from the example

```text
09:00  Lan holds SUPPORT_MANAGER in tenant-a.
09:05  Service caches Lan's permissions.
09:10  SUPPORT_MANAGER permission is revoked.
09:11  Lan sends request to list all tickets.
```

If the stale cache is still used, the 09:11 request can be permitted under the pre-revocation snapshot. Every request calling a permission-check function does not prove permissions were refreshed.

Products need target validity limits and mechanisms to meet them. Event-driven updates, supplemental live lookups for sensitive actions, permission versions, or other fitting options can be used.

Never renew a stale allow result indefinitely when the permission store fails. If data fails mandatory freshness requirements, affected operations must follow the designed failure policy.

### 10.3. Cache keys must bind to the right person and scope

A permission cache keyed only by user ID can pull tenant A's manager rights into tenant B. A decision cache keyed only by ticket ID can reuse Lan's outcome for Minh.

Design must include dimensions that actually determine the outcome, such as principal, tenant, action, resource, and relevant data versions. Keys, invalidation, or bypassing cache for certain decisions can be used, as long as the freshness contract holds.

Do not overlook response caching. Ticket contents allowed for a manager must not be served to someone else just because the URL matches.

## 11. Limits of RBAC and controlled extensions

### 11.1. Roles do not replace resource relationships

In the example, SUPPORT_AGENT reads only assigned tickets. Creating a separate role for every ticket to express that relationship causes role counts to grow with resources and become unmanageable.

Keep roles representing stable responsibilities, while treating assignee relations as resource data checked by policy. For products needing sharing, project teams, or rich context attributes, combine relationship-based or attribute-based controls.

That is extending policy for concrete needs. You neither have to turn every condition into a role nor replace the entire system just because one endpoint needs a relationship check.

### 11.2. Hierarchies must be reviewed by effective permissions

If MANAGER is declared to inherit AGENT, permissions added to AGENT can appear on MANAGER. Permission changes are no longer confined to one row of the matrix.

Specify inheritance direction, detect cycles per model, and verify effective permission sets. Never assume a role higher in organizational naming should always hold every permission of another role.

### 11.3. Separation of duties is a distinct constraint

If administrators cannot self-approve role assignments for themselves, model that condition in the assignment workflow. A user holding two differently named roles does not guarantee two independent humans participated.

Similarly, if a product uses session-based role activation and forbids certain active role combinations, enforcement points must evaluate the exact activated set. This is an extra condition on top of the example model, not implied automatically by the role–permission matrix.

## 12. Auditing and implementation verification

### 12.1. Role-grant audit trail

An illustrative event:

```text
event_type: ROLE_ASSIGNMENT_GRANTED
actor_id: internal-admin-reference
target_principal_id: internal-user-reference
tenant_id: tenant-a
role_code: SUPPORT_AGENT
valid_from: approved-effective-time
valid_until: approved-expiry-or-none
reason_code: APPROVED_SUPPORT_ASSIGNMENT
result: SUCCESS
correlation_id: request-reference
```

Distinguish requester, approver, and executing system if workflows involve different actors. Never log tokens, cookies, or passwords in events.

When investigating a request, distinguish an allow decision from successful business execution. A request permitted to update can still fail due to a changed ticket version.

### 12.2. Scenario matrix

The table below sets verification criteria for an implementation, not a test report from a running application:

| Scenario | What to prove |
| --- | --- |
| REQUESTER reads a ticket they created | Permitted for defined data fields |
| REQUESTER swaps ID to another's ticket | Cannot read outside allowed relationship |
| AGENT reads an assigned ticket | Permitted in right tenant |
| Ticket reassigned to another AGENT | New relationship applies per freshness requirements |
| MANAGER of tenant A accesses tenant B ticket | Cannot bypass scope by changing URL or header |
| ACCESS_ADMIN calls ticket read API | Does not gain read rights from admin role name |
| Expired assignment or locked membership | Stops providing permissions per policy |
| Client sends extra role or canReadTenant in JSON | Does not alter trusted permission context |
| User holds multiple roles in one tenant | Result reflects published combination rules |
| Role definition edited | Impact on related users is understood and verified |
| Export endpoints, attachments, or legacy APIs | Have matching permission enforcement |
| Batch contains resources from multiple tenants | Does not leak across boundaries via one batch element |
| Method called via self-invocation or object created with new | Do not assume annotations still execute |
| Token carries scope yet lacks needed internal permission | Do not equate the two concepts |
| Cache retains stale rights after revocation | Behavior meets committed freshness limits |
| Permission store fails | Does not auto-grant default roles or widen allows |
| Admin tries granting roles outside managed scope | Blocked per administrative policy |
| Job runs on behalf of a user | Preserves necessary scope and delegated identity |

Testing policy functions catches logic bugs in conditions. Integration tests through APIs and persistence catch missing policy calls, bad authority mappings, or queries lacking tenant filters.

Both positive and negative cases are needed. A system that blocks every request fails the business matrix even if it leaks no data.

## 13. Implementation exercise

A system currently stores `role = ADMIN` on users and checks that role in the frontend. The API reads `tenantId` from a header, then calls `findById(ticketId)` to return tickets. Staff changing departments only receive new roles while old permissions remain.

Propose a redesigned architecture to meet these requirements:

1. A user can hold different roles in two tenants.
2. Agents read only assigned tickets; requesters read only their own tickets.
3. Role administrators cannot automatically view ticket contents.
4. Role revocation has explicit freshness bounds.
5. Admin APIs, exports, and background jobs all obey allowed scopes.

A solution needs a role–permission matrix, scoped role assignments, trusted identity context, backend enforcement points, scoped data queries, and an audited grant/revocation workflow.

For each requirement, specify which data serves as evidence and which processing step enforces the decision. Designs that only add role names or hide UI buttons do not prove RBAC is operating in the application.
