# Broken Function Level Authorization

## 1. What is BFLA?

**Broken Function Level Authorization (BFLA)** occurs when an API does not adequately check permissions to invoke a function. A logged-in user can invoke functions intended for another role or permission group—for example, a regular user calling an administrative endpoint, a support agent issuing refunds on their own, or a service account invoking an operation meant only for the payment system.

For example, the UI only displays the “Disable account” button to administrators. A regular user can open Developer Tools, send a request directly to `POST /api/admin/users/42/disable`, and see whether the server executes it. If the backend only checks that the caller is logged in, the function can still be invoked even though the UI hid the button.

BFLA is an authorization flaw at the **function level**. It differs from BOLA/IDOR, which occurs when a caller is allowed to invoke a type of function but can operate on objects outside their scope. A single endpoint can suffer from both flaws: a regular user can invoke an administrative function (BFLA), and then change the ID to affect an account belonging to another tenant (BOLA).

| Question | Control type | Flaw example |
|---|---|---|
| Who is allowed to call this function? | Function-level authorization | A regular user calls `POST /admin/users`. |
| Which objects can the caller operate on? | Object-level authorization | User A reads User B's order. |
| Which fields can the caller read or modify? | Property-level authorization | A user submits `role: ADMIN` in JSON. |

Authentication only verifies the caller's identity or credentials. It does not automatically grant permission to every function. Every request must be checked for the permissions appropriate to the action the endpoint performs.

## 2. Why does BFLA commonly occur?

Common causes include:

- **Checking login only:** every authenticated principal is allowed into `/api/**`, even when there are administrative endpoints or sensitive operations.
- **Relying on the UI:** hiding buttons, routes, or menus by role, while the backend has no corresponding check.
- **Incomplete URL-based authorization:** protecting only `/admin/**`, while the same function has aliases, legacy version routes, mobile endpoints, or other RPCs.
- **Missing HTTP methods:** `GET` is protected, while `POST`, `PATCH`, `DELETE`, bulk endpoints, or export endpoints do not have the same policy applied.
- **Overly broad roles:** a role such as `USER` or `STAFF` is granted more permissions than actually needed; every internal employee has administrative privileges.
- **Trusting client-supplied data:** the server accepts `role`, `isAdmin`, `permissions`, or self-declared headers as the basis for granting permissions.
- **Forgetting checks on secondary flows:** GraphQL resolvers, WebSockets, batch jobs, file upload/download, webhooks, or internal endpoints do not pass through the main authorization filter.
- **Inconsistent policies:** a controller checks permissions, while a service is called directly from another endpoint without equivalent controls.
- **System changes without updating permissions:** new features, new routes, or new roles are deployed without corresponding policies and tests.

Attackers often do not need to guess passwords or bypass login. They use a valid account, discover endpoints, and attempt to invoke functions beyond their permissions by modifying the URL, method, body, or calling the API directly.

## 3. Cataloging functions and required permissions

Before writing rules, you need to know which actions the API provides and who is responsible for performing them. Do not classify solely by URL group or role name.

For each endpoint, record:

1. The actual business action that the endpoint triggers.
2. Which principal groups may invoke that action: users, staff, administrators, service accounts, or integrated systems.
3. The minimum required permissions and additional conditions such as tenant, business state, time, or approval steps.
4. Side effects and impact severity if the function is invoked without authorization.
5. All entry points to the function: REST routes, GraphQL mutations, RPCs, jobs, webhooks, or administrative interfaces.

Example permission catalog for an order management system:

| Permission | Meaning | Principals that may be granted it |
|---|---|---|
| `order:read` | Look up orders within permitted scope. | Customer, support, order-service. |
| `order:create` | Create an order. | Customer, checkout-service. |
| `order:cancel` | Request order cancellation. | Customer, support per policy. |
| `order:refund` | Initiate a refund. | Finance, payment-service. |
| `order:approve` | Approve an order or exception. | Supervisor. |
| `user:role:assign` | Assign or revoke a user's role. | Identity administrator. |
| `audit:read` | Query audit events. | Security auditor. |

Permissions should represent a specific action, have consistent naming, and be easy to inventory. Avoid an umbrella permission like `admin` if it bundles reading data, issuing refunds, granting permissions, and deleting accounts. Splitting permissions by function helps limit the impact when an account is compromised.

### Sample permission matrix

| Function | Customer | Support | Supervisor | Finance | Security admin |
|---|---:|---:|---:|---:|---:|
| Read own order | Yes | Yes, per task | Yes, per task | Yes, per task | Per audit policy |
| Create order | Yes | No by default | No by default | No by default | No by default |
| Cancel order | Yes, under conditions | Yes, within support scope | Yes | No by default | No by default |
| Refund | No | No by default | Within limit | Yes | No by default |
| Approve exception | No | No | Yes | Per workflow | No by default |
| Assign role | No | No | No | No | Yes |

The matrix is only an example. Actual permissions must come from business workflows, separation of duties, limits, and the responsibilities of each group. You may require two different people to create and approve a high-value transaction.

## 4. Choosing an appropriate authorization model

### RBAC: Role-Based Access Control

Role-Based Access Control (RBAC) assigns permissions to roles, then assigns roles to principals. For example, the `FINANCE_OPERATOR` role has `payment:read` and `payment:refund`; the `SUPPORT_AGENT` role has `order:read` and `order:cancel` within work scope.

RBAC is easy to manage when an organization has stable job groups. However, roles can bloat if every exception creates a new role. Name roles by responsibility, keep permissions granular, and review role assignments periodically.

### ABAC: Attribute-Based Access Control

Attribute-Based Access Control (ABAC) evaluates attributes of the principal, request, resource, and environment. For example, an employee can only issue a refund when:

- They have the `payment:refund` permission.
- The order belongs to the region/unit the employee is responsible for.
- The amount does not exceed the assigned limit.
- The order is in a state that allows refunds.
- The request comes from a session or device meeting the assurance level required by policy.

ABAC fits conditional rules well, but policies must be centrally managed, tested, and able to explain why access was allowed or denied.

### ReBAC: Relationship-Based Access Control

Relationship-Based Access Control (ReBAC) relies on relationships between a principal and a resource or group of resources. For example, a user is a project member, workspace owner, or an authorized delegate managing an account. ReBAC is typically combined with RBAC/ABAC rather than replacing everything.

### Combining models

A decision can involve multiple conditions: the principal has the functional permission, has a valid relationship with the tenant, the resource is in an appropriate state, and the transaction is within limits. Deny by default if information is missing, no policy is found, or the policy engine encounters an error. Do not turn an authorization check failure into a “temporary allow” state.

## 5. Designing backend authorization checks

### Protect by function, not by UI

Every sensitive endpoint must have server-side checks. The UI may hide functions to improve user experience, but the backend must still reject unauthorized callers. Do not trust roles, permissions, or `isAdmin` flags in query parameters, request bodies, unprotected cookies, or client-supplied headers.

If permissions are placed inside a JWT, only use claims after verifying the signature, issuer, audience, expiration, and required attributes. Consider permission revocation delay: long-lived tokens can retain old permissions after a user is downgraded. For sensitive actions, you can look up the current policy or use short-lived tokens with appropriate revocation mechanisms.

### Checking permissions by specific action

Example with Spring Security:

```java
@Configuration
@EnableMethodSecurity
public class SecurityConfig {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers("/api/**").authenticated()
                .anyRequest().denyAll())
            .build();
    }
}
```

The filter chain rule requires an identity for the API and denies undeclared routes. Detailed function-level permission checks are placed on the corresponding method/service:

```java
@RestController
@RequestMapping("/api/users")
public class UserAdminController {
    private final UserAdminService userAdminService;

    public UserAdminController(UserAdminService userAdminService) {
        this.userAdminService = userAdminService;
    }

    @PostMapping("/{userId}/disable")
    @PreAuthorize("hasAuthority('user:account:disable')")
    public void disableUser(@PathVariable UUID userId) {
        userAdminService.disable(userId);
    }
}
```

`hasAuthority` matches a specific permission. `hasRole("ADMIN")` in Spring usually applies the `ROLE_` prefix; standardize how roles and authorities are represented to avoid confusion. In large systems, you can call a policy service instead of writing many role expressions directly.

Do not protect only the controller if the same service can be called from multiple entry points. You can place method-level checks on the application service to protect internal call paths, but you must understand Spring's proxy mechanism: self-invocation (one method in the same bean directly calling a protected method) may bypass the proxy and fail to trigger method security as expected. Design clear service boundaries and test real call paths.

### Multi-layer checks

- **Gateway/filter chain:** block unauthenticated requests, restrict routes, and apply general policies.
- **Controller/application service:** check permissions for the specific action.
- **Domain service:** enforce business rules, state, and separation of duties.
- **Data access:** enforce tenant/object scope when operating on data; do not rely on a check in a single controller branch.

There is no need to duplicate every rule at every layer. Each layer must have clear responsibilities, and there must be no alternative entry point bypassing core checks.

## 6. Protecting administrative endpoints and sensitive functions

Administrative endpoints often have high impact: creating/deleting users, assigning roles, changing configuration, viewing audit logs, exporting data, issuing refunds, adjusting balances, or unlocking accounts. You should:

- Split permissions by action such as `user:read`, `user:disable`, `user:role:assign`, and `config:update` instead of granting a broad administrative permission.
- Use strong authentication and strengthened authentication for high-consequence actions; consider step-up authentication or independent approval.
- Apply limits, dual control, and separation of duties for large transactions or sensitive permission changes.
- Restrict service accounts to their exact functions and audience; do not grant interactive user permissions if the workload does not need them.
- Optionally separate admin APIs onto a dedicated network/hostname to reduce attack surface, while still enforcing server-side authentication and authorization.
- Record audit events for administrative actions, actor, target, outcome, and reason; do not log tokens or secrets.

Do not use changing a URL to `/internal`, an IP allowlist, or a VPN as the sole authorization mechanism. Network layers can provide supplemental controls, but endpoints still need to check the principal and permissions.

## 7. Checking all entry points to the same function

BFLA often exists because the same action is exposed across multiple protocols or routes. Inventory and apply the same policy to:

- REST endpoints across every HTTP method and API version.
- GraphQL queries/mutations and individual resolvers; do not protect the `/graphql` endpoint only at login level.
- gRPC/RPC methods and message handlers.
- WebSocket messages/actions after the connection is established; handshake authentication does not replace per-action authorization.
- Bulk endpoints, import/export, file upload/download, and asynchronous operations.
- Webhooks, callbacks, scheduled jobs, and message consumers.
- Mobile/legacy endpoints or backward-compatibility routes that are still maintained.

For example, if `POST /api/users/{id}/disable` is protected but the GraphQL mutation `disableUser(id)` does not check the equivalent permission, an attacker can still invoke the function via GraphQL. Preferably, all entry points call the same application service with a unified guard.

For background jobs, the principal may be a service identity or workload identity rather than a user. Dedicated permissions for the job, tenant and action limits, message source verification, and avoiding a single global-privilege system account for every task are still necessary.

## 8. Implementation anti-patterns to avoid

| Anti-pattern | Why it is dangerous | Remediation |
|---|---|---|
| Checking only `authenticated()` | Any logged-in user can invoke sensitive functions. | Check permissions per action. |
| Hiding admin buttons on the frontend | Direct requests still reach the backend. | Protect endpoints on the server. |
| Using a single `ADMIN` role for all permissions | Overly broad privileges, increasing blast radius on account compromise. | Split permissions and scope roles by responsibility. |
| Reading roles from request body/headers | Callers can escalate their own privileges. | Obtain the principal from a verified security context or identity provider. |
| Protecting only one route | Aliases, legacy versions, or other protocols can bypass it. | Inventory all entry points and apply a shared policy. |
| Checking only at the gateway | Services can be called directly or from internal jobs. | Enforce checks at the application/service boundary and restrict network paths. |
| Allowing access when the policy engine fails | Infrastructure errors become authorization bypasses. | Fail closed and monitor policy errors. |
| Not testing denied permissions | Regressions can reopen functions to regular users. | Write negative tests for every permission/endpoint. |
| Granting long-lived roles without review | Privileges accumulate over time and after role transfers. | Enforce expiration, recertification, and role revocation workflows. |

## 9. Testing for BFLA

Tests must call the API directly using principals with different permissions. Do not verify only whether the UI hides/shows buttons. For each endpoint, build a matrix covering anonymous, regular user, relevant roles, supervisor, admin, and service accounts.

Example negative test with Spring Security MockMvc:

```java
@WebMvcTest(UserAdminController.class)
@Import(SecurityConfig.class)
class UserAdminAuthorizationTest {
    @Autowired
    MockMvc mockMvc;

    @MockBean
    UserAdminService userAdminService;

    @Test
    @WithMockUser(authorities = "user:read")
    void regularUserCannotDisableAccount() throws Exception {
        mockMvc.perform(post("/api/users/{id}/disable",
                "7a9d9bb0-b7c0-4c90-a51c-89c5e8c0b3c1"))
            .andExpect(status().isForbidden());

        verifyNoInteractions(userAdminService);
    }
}
```

This is an illustrative example; configure test slices, beans, and security filters according to the project's Spring Security version. Checking `verifyNoInteractions` confirms the request is rejected before the service produces side effects.

Suggested test matrix:

| Principal | `GET /api/admin/audit` | `POST /api/users/{id}/disable` | `POST /api/payments/{id}/refund` |
|---|---:|---:|---:|
| Anonymous | 401 | 401 | 401 |
| Customer | 403 | 403 | 403 |
| Support | Per policy | 403 | 403 |
| Security auditor | Yes | 403 | 403 |
| Identity administrator | Per policy | Yes | 403 |
| Finance operator | Per policy | 403 | Yes within limit |

The status codes in the table are examples for APIs that distinguish unauthenticated (`401`) from authenticated without permission (`403`). Some systems return `404` for resources/functions whose existence should be hidden; remain consistent and ensure responses do not inadvertently leak data.

Beyond the role matrix, test:

- Calling the same function via route aliases, legacy API versions, different HTTP methods, and bulk endpoints.
- Modifying the body, query, headers, `X-HTTP-Method-Override` if supported, and role/permission fields.
- Calling equivalent GraphQL mutations, RPC methods, WebSocket actions, or jobs.
- Using tokens missing scopes, expired tokens, and tokens retaining old permissions after role revocation.
- Calling the service directly bypassing the gateway in an authorized test environment.
- Verifying rejected requests produce no erroneous audit side effects, send no emails, issue no refunds, and alter no state.
- Verifying that when the policy engine or identity provider is unavailable, the system denies access safely.

## 10. Monitoring and permission governance

Audit logs should record the principal, principal type, required permission, endpoint/action, appropriate-level resource identifier, tenant, allow/deny decision, policy version, request ID, timestamp, and controlled denial reason. Do not log access tokens, API keys, passwords, or unnecessary sensitive data.

Signals to monitor:

- A user frequently calling administrative endpoints or receiving consecutive `403` responses.
- A principal invoking rarely used functions, outside business hours, or from unusual sources.
- A service account calling endpoints outside its declared function list.
- Spikes in refunds, exports, role assignments, user lockouts, or configuration changes.
- Newly granted permissions/roles, privilege escalations, long-unused permissions, or roles not revoked when staff change duties.
- A new route deployed without corresponding policy or permission tests.

Permission governance requires processes for granting, approving, reviewing, and revoking access. Apply least privilege, time-bound special permissions (just-in-time access), and periodic recertification. When users change roles or leave the organization, revoke roles, sessions/tokens, and related credentials within defined SLAs.

## 11. Checklist for each API function

- [ ] Are the business action and sensitivity level of the function clearly described?
- [ ] Are authorized principals and specific required permissions identified?
- [ ] Does the server check permissions on every request without relying on the frontend or network location?
- [ ] Are permissions derived from a verified identity rather than client-declared body/headers?
- [ ] Have REST, HTTP methods, API versions, GraphQL/RPC, WebSockets, jobs, and alternative routes been inventoried?
- [ ] Do all entry points use a unified policy with no service call paths bypassing guards?
- [ ] Are separate object/tenant/property checks enforced when the function acts on specific data?
- [ ] Does the policy deny by default and handle policy errors fail-closed?
- [ ] Do sensitive functions enforce limits, step-up authentication, or dual control where needed?
- [ ] Are there tests for anonymous, regular user, valid role, wrong role, service account, and revoked permissions?
- [ ] Do rejected requests produce no side effects?
- [ ] Are audit logs, alerts, and permission review/revocation processes in place?

BFLA is prevented when each function has clear permissions and the backend enforces policies across all entry points. Roles are merely a way to group permissions; the final decision must consider the action, verified identity, and business conditions. Combining function-level authorization with object/property checks, least privilege, negative tests, and auditing reduces the risk of a valid account using functions beyond its assigned responsibilities.
