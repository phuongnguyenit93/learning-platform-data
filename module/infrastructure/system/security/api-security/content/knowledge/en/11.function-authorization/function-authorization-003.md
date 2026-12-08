# Separating User, Operator, and Administrator Functions

An API can authenticate the caller accurately yet still allow that person to perform functions beyond their assigned duties. For example, a regular user can invoke an endpoint that disables someone else's account; a support agent can change a customer's role; or an administrative account can access all personal data even when the job only requires managing configuration. This is a function-level authorization flaw (Broken Function Level Authorization – BFLA), which commonly occurs when a system only checks login or uses an overly broad role.

Secure design requires clearly separating the functions of `user`, `operator`, and `administrator`, mapping each function to specific permissions, and enforcing checks on the server for every request. Roles are merely a way to group permissions. Holding a given role does not automatically prove the user may access every data object; the API must also check object-level, tenant-level, and business-condition permissions.

## 1. What is function authorization?

Authentication answers “who is calling the API?”. Function authorization answers “which actions is this principal allowed to perform?”. Object authorization answers “is this principal allowed to perform that action on this specific object?”. These three questions are related but independent.

For example, an order management system has the endpoints:

```http
GET    /api/orders/{id}
POST   /api/orders
POST   /api/orders/{id}/cancel
POST   /api/operator/orders/{id}/refund
PATCH  /api/admin/users/{id}/roles
```

A logged-in user may be allowed to view and create their own orders. That does not mean they may invoke refund or role-modification functions. Conversely, an operator may handle support requests or issue refunds within an assigned limit, but does not have permission to grant themselves administrator rights.

Function authorization must be checked for each action, including:

- Reading, creating, updating, deleting, or exporting data.
- Performing business operations such as canceling orders, refunding payments, approving requests, or locking accounts.
- Managing identities, roles, permissions, API keys, and system configuration.
- Accessing operational, support, status-checking, or audit-log-viewing functions.
- Invoking internal functions via APIs, message consumers, scheduled jobs, or service-to-service calls.

Hiding buttons in the UI or omitting administrative paths is not an authorization control. Users can call endpoints directly with curl, Postman, or modified browser requests. The server must enforce permissions even when the client does not display that function.

## 2. Distinguishing user, operator, and administrator

These three groups serve different purposes and hold different scopes of responsibility. Role names are not complete policies; you must define the specific duties and data each group may act upon.

### 2.1. User – business end user

A `user` uses the product or service. Common functions include:

- Viewing and updating personal information within permitted scope.
- Creating orders, service requests, or transactions for themselves.
- Viewing statuses, history, and documents belonging to their own account.
- Canceling or modifying requests if business state permits.
- Managing their own devices, sessions, and preferences.

Users must not view other users' data on their own, change roles, access operational functions, or call administrative endpoints. User permissions usually need to be tied to ownership/delegation relationships with the object, not solely to the `USER` role.

### 2.2. Operator – operations or support staff

An `operator` is an employee who performs customer support, process operations, or incident handling. Functions may include:

- Searching tickets and viewing the minimum information needed to resolve requests.
- Updating ticket statuses, internal notes, or requesting additional information.
- Viewing order/transaction statuses within their assigned scope.
- Performing limited business operations, such as canceling unprocessed requests or proposing refunds.
- Escalating cases to specialized teams or requesting administrator approval.

Operators do not automatically have unrestricted access to customer data. Access may be constrained by queue, team, tenant, region, shift, ticket type, or assignment relationship. A customer support operator does not need permission to create administrators, alter authentication policies, view secrets, download all customer data, or self-approve refunds above their limit.

### 2.3. Administrator – system administrator

An `administrator` manages configuration, identities, and system controls. Functions may include:

- Managing users, account statuses, groups, and access permissions.
- Managing integration settings, security policies, and operational parameters.
- Managing service accounts, credentials, API keys, or authentication configuration through controlled workflows.
- Viewing audit logs and investigating incidents within their scope of responsibility.
- Performing high-impact administrative operations under approval and logging mechanisms.

Administrators also need least privilege. Administering accounts does not mean permission to read all private customer content. If access to sensitive data is needed to investigate an issue, require a separate permission, access justification, time limit, audit logging, and appropriate approval.

### 2.4. Do not bundle all privileged rights into one role

An overly broad `ADMIN` role often becomes a shortcut in code: any function that is hard to classify gets assigned to administrators. This increases damage when an admin account is compromised and makes auditing harder.

Split administrative duties into distinct permissions, such as `user:read`, `user:disable`, `role:assign`, `security-policy:update`, `audit-log:read`, and `credential:rotate`. One person may need certain permissions without needing full administrative control. For high-risk actions, use approval workflows or separation of duties rather than merely adding permissions to a role.

## 3. Function and permission matrix

Before writing code, build a matrix showing which role may call which function. The matrix below is an example for an order management system; adapt it to actual business requirements.

| Function | User | Operator | Administrator |
|---|---|---|---|
| View own profile | Allowed | Not by default | Not by default |
| Update own profile | Allowed by field | Not by default | Under separate admin permission |
| View own orders | Allowed | Per ticket/assigned scope | Only with need and separate permission |
| View arbitrary order | Denied | Assigned scope only | Only with permission and valid reason |
| Create order | Allowed per business rules | Not by default | Not by default |
| Cancel order | Own order, if state permits | Per task/limit | Under separate permission |
| Refund | Denied | Within limit or requires approval | Per permission and separation-of-duties controls |
| Manage support tickets | No | Assigned tickets/queues | Manage queues per permission |
| Disable account | No | May request or temporarily lock per workflow | Separate permission and audit |
| Assign role to user | No | No | Separate permission; sensitive changes may require approval |
| Change security policy | No | No | Authorized security administration group only |
| View audit logs | No | Task-related events if permitted | Separate permission, controlled |

The matrix should represent all three states: allow, deny, and allow when conditions are met. For instance, an operator may view an order when the ticket is assigned to them and belongs to a queue they oversee. Writing only “operator can view orders” is not specific enough.

### 3.1. From role to permission

A basic RBAC model maps users to roles and roles to permissions:

```mermaid
flowchart TD
    U[Authenticated principal] --> R[Assigned role]
    R --> P[Specific permission]
    P --> F[Function / endpoint]
    F --> O[Object permission check]
    O --> C[Business condition check]
    C --> A[Allow or deny]
```

Mapping example:

| Role | Illustrative permissions |
|---|---|
| `USER` | `profile:read:self`, `profile:update:self`, `order:create`, `order:read:self`, `order:cancel:self` |
| `OPERATOR` | `ticket:read:assigned`, `ticket:update:assigned`, `order:read:support-scope`, `refund:request` |
| `REFUND_APPROVER` | `refund:approve:within-limit` |
| `USER_ADMIN` | `user:read`, `user:disable`, `role:assign:non-privileged` |
| `SECURITY_ADMIN` | `security-policy:read`, `security-policy:update`, `credential:revoke` |
| `AUDITOR` | `audit-log:read`, `access-review:read` |

Permission names should express the action and resource. Avoid vague permissions like `manage`, `full_access`, or `isAdmin` without clear scope definitions. Specify whether a permission applies to all objects or only objects within the principal's scope.

## 4. Combining RBAC with conditions and attributes

RBAC (Role-Based Access Control) works well for managing function groups by role. However, roles are often insufficient to express data scope and dynamic conditions. ABAC (Attribute-Based Access Control) enables decisions based on attributes of the principal, object, action, and environment.

For example, an operator may view a ticket only when:

- The ticket belongs to a queue assigned to the operator.
- The ticket belongs to the tenant or region the operator oversees.
- The ticket is in a processable state.
- The operator has an active shift or valid assignment.
- The request does not exceed the allowed data visibility level.

A policy can be expressed as:

```text
ALLOW ticket:read IF
    principal.role includes OPERATOR
    AND principal is assigned to ticket.queue
    AND principal.tenantId == ticket.tenantId
    AND ticket.status in [OPEN, IN_PROGRESS]
```

For administrators, policies may require specific permissions, recent MFA, and an access justification for sensitive data. For users, policies typically verify ownership or delegation between the user and the object.

RBAC and ABAC can work together: roles determine which group of functions can be performed; attributes and relationships define object scope and request-time conditions. When no explicit allow policy applies, deny by default.

## 5. Preventing function-level privilege escalation

Broken Function Level Authorization happens when a caller accesses a function not meant for them. Flaws can appear in administrative endpoints, exposed internal endpoints, rarely tested HTTP methods, or newly added functions whose policies were omitted.

### 5.1. Vertical privilege escalation

Vertical privilege escalation occurs when a lower-privileged principal invokes a function intended for a higher role or privilege level. Example:

```http
PATCH /api/admin/users/U-100/roles HTTP/1.1
Authorization: Bearer <user-access-token>
Content-Type: application/json

{
  "roles": ["ADMIN"]
}
```

If the endpoint only checks for a valid token or logged-in user, a regular user can grant themselves the admin role. The server must check the `role:assign` permission, restrict which roles can be assigned, verify the actor's authority over the target object, and require approval for privileged changes.

### 5.2. Calling administrative endpoints directly

Omitting an admin button in the UI does not stop users from calling `/api/admin/...`. Every admin/operator route must enforce server-side authorization. Paths like `/admin` or subdomains like `internal` are not security boundaries; endpoints can still be reached externally if gateway or routing rules change.

### 5.3. Omitting HTTP methods or secondary routes

A development team might protect `GET /users/{id}` while forgetting `PATCH`, `DELETE`, `POST /users/{id}/disable`, or bulk export endpoints. Inventory by both method and route, including:

- Bulk, batch, and import/export endpoints.
- Legacy API versions or aliases.
- Support/debug endpoints, detailed health checks, or internal admin endpoints.
- GraphQL mutations, RPC methods, message consumers, and scheduled jobs.
- Functions invoked indirectly from other services.

### 5.4. Inherited or misassigned permissions

If roles use inheritance or a user holds multiple roles, define how permissions merge and how conflicts are resolved. Do not allow a low-privilege role to accidentally grant higher privileges, or old claims to remain valid after a user is downgraded. When roles/permissions change, update caches, tokens/sessions, or permission versions within an acceptable timeframe.

### 5.5. Mass assignment is not function authorization

A user profile update endpoint can be abused if it binds the request body directly to an entity and permits fields like `role`, `status`, `isAdmin`, or `tenantId`. This is an input field control / mass assignment issue that can lead to privilege escalation. Use allowlisted request DTOs and check every privilege-modifying operation separately.

## 6. Designing endpoints by role and action

Permissions should be defined at the specific function level rather than merely dividing URLs into `/user`, `/operator`, and `/admin`. Namespaces can help organize APIs, but they do not replace policies.

An example design table:

| Endpoint | Required permission | Additional checks |
|---|---|---|
| `GET /api/me` | `profile:read:self` | Principal obtained from token/session |
| `PATCH /api/me` | `profile:update:self` | DTO permits only self-editable fields |
| `GET /api/orders/{id}` | `order:read:self` or `order:read:support-scope` | Verify owner, tenant, or ticket assignment |
| `POST /api/orders/{id}/cancel` | `order:cancel:self` or separate operator permission | Order state, cancellation window, limits |
| `GET /api/operator/tickets/{id}` | `ticket:read:assigned` | Queue, tenant, assignment, and state |
| `POST /api/operator/tickets/{id}/refund-request` | `refund:request` | Order in scope; valid amount and reason |
| `POST /api/operator/refunds/{id}/approve` | `refund:approve:within-limit` | Creator cannot self-approve; limit and state |
| `PATCH /api/admin/users/{id}/roles` | `role:assign` | Cannot grant higher privileges than self; audit/approval |
| `PATCH /api/admin/security-policy` | `security-policy:update` | Recent MFA, change approval, audit |

### 6.1. Checking per HTTP method

Do not assign a single blanket permission across an entire resource if methods have different impacts. `GET` may only read; `POST` creates a resource; `PATCH` updates data; `DELETE` deletes; and action endpoints like `/approve` or `/refund` can carry higher business impact than routine updates.

For example, `order:read` must not automatically allow `order:cancel`. `user:read` does not include `user:disable`, and `role:read` does not include `role:assign`. Permissions must reflect actual impact.

### 6.2. Do not trust client-sent roles or user IDs

Roles, subjects, and tenants must come from verified tokens/sessions or server-side data bound to the principal. Do not accept payloads such as:

```json
{
  "userId": "U-100",
  "role": "ADMIN",
  "isOperator": true
}
```

as proof of identity or permissions. Request bodies should contain only the business data the client is allowed to provide. The server determines the active principal and permissions itself.

## 7. Implementing with Spring Security

Spring Security provides request-level authorization via `authorizeHttpRequests` and method-level authorization via method security. Both can be used together: request-level policies serve as an entry boundary, while method/service-level policies protect business logic even when services are invoked from other paths.

### 7.1. Configuring permissions by route

Example configuration:

```java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
            .authorizeHttpRequests(auth -> auth
                    .requestMatchers("/api/public/**").permitAll()
                    .requestMatchers(HttpMethod.GET, "/api/me/**")
                        .hasAuthority("profile:read:self")
                    .requestMatchers(HttpMethod.PATCH, "/api/me/**")
                        .hasAuthority("profile:update:self")
                    .requestMatchers("/api/operator/**")
                        .hasAuthority("operator:access")
                    .requestMatchers("/api/admin/security-policy/**")
                        .hasAuthority("security-policy:update")
                    .requestMatchers("/api/admin/**")
                        .hasAuthority("admin:access")
                    .anyRequest().authenticated())
            .oauth2ResourceServer(oauth -> oauth.jwt())
            .build();
}
```

Matcher order is critical: specific rules must precede broad rules. If a broad matcher is placed first, it can intercept requests before detailed rules are evaluated. This configuration only illustrates route partitioning; `operator:access` or `admin:access` is not sufficient to allow every action inside those namespaces. Sensitive endpoints still require specific permissions and object checks in the service layer.

In production applications, keep permissions consistent in authority mapping. When using `hasRole("ADMIN")`, Spring adds the `ROLE_` prefix by default; when using `hasAuthority`, the string must match the granted authority exactly. Avoid mixing both conventions unintentionally.

### 7.2. Enabling method security and function checks

```java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
```

Example service allowing only principals with the required permission to create a refund request:

```java
@Service
class RefundService {

    @PreAuthorize("hasAuthority('refund:request')")
    public RefundRequest requestRefund(
            UUID orderId,
            BigDecimal amount,
            String reason,
            AuthenticatedPrincipal principal) {

        Order order = orderRepository
                .findByIdAndTenantId(orderId, principal.tenantId())
                .orElseThrow(NotFoundException::new);

        authorizationService.requirePermission(
                principal, "refund:request", order);

        refundPolicy.validateRequest(order, amount, reason, principal);
        return refundRepository.save(
                RefundRequest.create(order, amount, reason, principal.subjectId()));
    }
}
```

`@PreAuthorize` checks function permission before invoking the method. `authorizationService` further verifies object/tenant access; `refundPolicy` validates business conditions such as order state, amount, and limit. This example illustrates the structure; adapt transaction boundaries, idempotency, and error handling to your application.

Do not rely solely on method annotations if a method can be called via self-invocation within the same bean or through a path that bypasses the Spring proxy. Place policies at appropriate service boundaries and test both HTTP and internal call paths. For operations with side effects, never use post-execution checks after changes are made as a substitute for pre-action authorization.

### 7.3. Responses on denial

- `401 Unauthorized`: request lacks valid credentials or credentials cannot be authenticated.
- `403 Forbidden`: principal is authenticated but lacks permission to perform the function.
- `404 Not Found`: can be used when policy requires avoiding disclosure of out-of-scope objects; must remain consistent with API design.

Do not return internal details such as policy names, privileged roles, stack traces, or lists of authorized users. Log denial events with a request ID, sanitized principal ID, required permission, and endpoint; do not log tokens or secrets.

## 8. Controlled operator access and administrator access

Operators and administrators generally require higher privileges than regular users, so clear workflows for granting, using, reviewing, and revoking access are essential.

### 8.1. Task-scoped operator permissions

Operators should see only the minimum data required to complete their tasks. For example:

- Tickets assigned to the operator or queues they manage.
- Masked customer information displaying only necessary fields.
- Disallowing bulk downloads of customer data when a task requires only one record.
- Prohibiting self-modification of roles, policies, or credentials.
- Requiring limits and valid states for refunds, transaction cancellations, or account unlocks.

If acting on behalf of a customer (impersonation) is required, implement a dedicated mechanism: justification, linked ticket, consent or valid authorization basis, short duration, a support session banner/log indicator, and complete auditing. Do not use customer passwords or share customer sessions/tokens with operators. Impersonation must never bypass data policies or execute operations the operator is not permitted to perform.

### 8.2. Administrators by specialized responsibility

Separate administrators by domain of responsibility, such as `USER_ADMIN`, `SECURITY_ADMIN`, `BILLING_ADMIN`, and `AUDITOR`. Managing roles does not grant permission to read payment data; managing billing does not grant permission to modify security policies.

Privileged accounts should:

- Use strong MFA, preferring phishing-resistant methods.
- Avoid shared accounts; identify each person and each workload individually.
- Use standard accounts for daily work, activating privileged permissions only when needed.
- Grant Just-in-Time (JIT) access with expiration, justification, and an approver when appropriate.
- Restrict administrative sessions, devices, and access networks per policy.
- Record immutable or tamper-evident audit logs for privileged operations.

### 8.3. Break-glass access

During severe incidents, emergency permissions may be needed to restore service. Break-glass access must be pre-designed, have an accountable owner, very short expiration, immediate alerts upon use, and mandatory auditing and post-incident review. Never leave a secret endpoint or permanent API key as an uncontrolled emergency backdoor.

### 8.4. Separation of duties and two-person approval

For administrative permission changes, large payments, beneficiary changes, or hard-to-reverse actions, enforce separation of duties: the initiator cannot self-approve. Policies may require two distinct principals, each holding their own permission, with both actions linked to the same request/change ID.

## 9. Managing the lifecycle of roles and permissions

Authorization does not end once roles are created. Permissions must be granted accurately, reviewed periodically, updated when job duties change, and revoked promptly when users leave the organization or switch roles.

### Granting permissions

- Identify business owners for every role/permission.
- Use task-specific roles and small permission groups; avoid a `SUPER_ADMIN` role for routine operations.
- Require approval for sensitive permissions and record the grant justification.
- Never allow users to edit their own claims, roles, or permissions.

### Changes and revocation

- When downgrading permissions or locking accounts, revoke sessions/tokens or bump permission versions so changes take effect within SLA.
- Remove expired assignments and temporary privileges once a task concludes.
- Check inherited permissions and overlapping roles to prevent unintended privilege grants.
- Review service accounts, API clients, and operator/admin privileges just like human accounts.

### Periodic reviews

Periodically reconcile the list of principals, roles, permissions, owners, last used timestamps, and business justifications. Identify unused permissions, overly broad roles, orphaned accounts, operators with excessive scope, and administrators whose duties have changed.

If permissions are embedded in JWTs, consider token lifetimes, token versioning, introspection, or appropriate revocation mechanisms. A role removed from the database while an old JWT remains valid can leave old privileges active until token expiration if the resource server does not verify current state.

## 10. Auditing, monitoring, and abuse detection

Authorization logs should answer who performed which action, on which object, when, under which permission, and with what outcome. For privileged operations, also record justification, ticket/change ID, approver, and step-up status if applicable.

Events worth monitoring:

- Users calling operator/admin endpoints or probing multiple privileged routes.
- Operators accessing objects outside their queue/tenant or querying numerous records unrelated to tickets.
- Administrators granting themselves higher roles, altering policies, disabling MFA, or creating new credentials.
- A principal suddenly invoking bulk/export endpoints or performing many sensitive operations.
- Spikes in `403` rates, sequential ID probing, or HTTP method tampering to discover functions.
- JIT, break-glass, or impersonation access activated outside normal workflows.

Logs should include principal ID, relevant role/permission, action, resource type/ID, verified tenant, request ID, outcome, and timestamp. Do not log access tokens, session cookies, passwords, or full sensitive payloads unnecessarily. Restrict audit log viewers and protect logs from modification or deletion.

## 11. Testing function authorization

Tests must cover every endpoint and every role, including denied scenarios. Do not test only authorized happy paths.

| Test category | Scenario | Expected result |
|---|---|---|
| Anonymous | Unauthenticated call to user/operator/admin endpoint | Rejected for authentication |
| User calling admin | User calls role assignment or security policy endpoint | `403` or resource-hiding response per policy |
| User calling operator | User calls ticket handling or refund endpoint | Denied |
| Out-of-scope operator | Operator A accesses ticket in queue/tenant B | Denied |
| Operator self-approval | Refund request creator calls approve | Denied per separation of duties |
| Admin missing specialized permission | `USER_ADMIN` calls security policy update | Denied if lacking that permission |
| Privilege downgrade | User stripped of role uses old JWT/session | Old privileges revoked per design SLA |
| Different methods | Test GET, POST, PATCH, DELETE, and action endpoints | Each action enforces its own permission |
| Secondary/bulk routes | Call export, batch, legacy versions, and internal endpoints | No path bypasses policy |
| Mass assignment | User sends `role`, `isAdmin`, or `tenantId` in body | Disallowed fields ignored or rejected |
| UI bypass | Direct endpoint call even though UI button is hidden | Server still rejects if lacking permission |
| JIT/break-glass | Permission expires or emergency session ends | Privileges revoked with audit and alerts |
| Audit | Privileged operation succeeds/fails | Traceable log recorded without secrets |

Build a test matrix from the permission matrix and automate critical role/endpoint pairs. When adding a new endpoint, require declaring permissions and testing at least one allowed case and one denied case. Integration tests must traverse the real security filter chain; unit tests on policy helper functions alone are insufficient to detect misordered matcher configurations.

## 12. Pre-release design checklist

- [ ] Every function has a clear permission and business owner.
- [ ] `USER`, `OPERATOR`, and `ADMIN` roles are separated by actual duties without bundling all privileged rights into one role.
- [ ] All routes and HTTP methods enforce server-side authorization; no reliance on hidden UI or URL namespaces.
- [ ] Function permissions and object/tenant permissions are checked separately.
- [ ] Users operate only on their own or delegated data.
- [ ] Operators access only their assigned queues, tenants, tickets, and minimum required data.
- [ ] Administrators are split by domain; privileged actions enforce MFA, JIT, auditing, or approvals as needed.
- [ ] Client-supplied roles, user IDs, tenant IDs, or owners are never trusted.
- [ ] Request DTOs restrict fields, preventing mass assignment and self-privilege assignment.
- [ ] Deny-by-default is enforced with consistent `401`/`403` handling and no internal disclosure.
- [ ] Roles/permissions have granting, review, change, and revocation workflows.
- [ ] Old JWTs/sessions do not retain privileges beyond acceptable timeframes after downgrades.
- [ ] Auditing and alerts cover privileged access, impersonation, JIT, and break-glass events.
- [ ] A test matrix covers user/operator/admin, endpoints, HTTP methods, objects, and denied cases.

Separating user, operator, and administrator functions means defining clear server-side responsibilities, permissions, and action scopes. Roles help manage permission groups; attribute- and relationship-based policies constrain data scope; object checks ensure principals act only on permitted resources; and auditing, MFA, JIT, and approvals keep privileged access under control. When every endpoint is designed with these layers, a successful login no longer implies permission to call every function in the system.
