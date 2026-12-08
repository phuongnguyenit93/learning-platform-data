# Method and Administrative Endpoint Authorization

An API can authenticate the caller accurately yet still allow them to perform unauthorized actions if the server only checks login or merely hides feature buttons in the UI. In particular, administrative endpoints often have the ability to read broad data, change configurations, manage accounts, grant permissions, or execute high-impact operations. Therefore, authorization controls must be enforced on both the **HTTP method/endpoint** and the **server-side business method**.

Within the scope of `SECURITY_API_SECURITY`, authorization must be designed per endpoint, data object, and business flow. A permission like `admin:access` or a role like `ADMIN` should not become a blanket license for every administrative operation. The API must clearly determine which action an actor may call, on which group of resources, in which tenant, and in which business state.

## 1. Authentication and function authorization are two distinct decisions

Authentication answers who the caller is. Function authorization answers whether the caller is allowed to perform a specific function.

For example, a logged-in employee may be allowed to view the order list but not issue refunds. A service account may call an inventory sync API but must not create administrative accounts. A tenant administrator may manage users within their own tenant but must not alter system-wide configuration.

Consequently, checking `authenticated()` only proves that the request has a valid principal. It does not replace checking permissions such as `orders:read`, `orders:refund`, `users:disable`, or `system:config:update`.

| Control layer | Question | Example |
|---|---|---|
| Authentication | Who is calling? | Authenticated user, service account, or client |
| Function authorization | Which function can be invoked? | Allowed to call `invoice:approve` |
| Object authorization | Which record can be operated on? | Only invoices belonging to the assigned tenant |
| Property authorization | Which fields can be read/modified? | Allowed to edit `displayName`, not `role` |
| Workflow authorization | When can it be performed? | Only capture payment after the order is approved |

These layers must work together. Having permission to call `invoice:approve` does not mean the actor can approve every invoice; having access to an administrative endpoint does not mean every field in the response is permitted to be viewed.

## 2. Mapping HTTP methods to business permissions

HTTP methods describe the type of operation at the protocol layer. APIs commonly use the following methods:

| HTTP method | Common meaning | Potential business permission mapping |
|---|---|---|
| `GET` | Read a representation | `resource:read` |
| `HEAD` | Read metadata/headers of a representation | Usually the same read permission as `GET` |
| `POST` | Create a resource or execute a command | `resource:create` or a specific action permission |
| `PUT` | Replace a representation | `resource:update` |
| `PATCH` | Partially update a representation | `resource:update` plus per-field permissions |
| `DELETE` | Delete or disable a resource | `resource:delete` or `resource:disable` |
| `OPTIONS` | Discover communication capabilities / CORS preflight | Not a permission to read/modify data |

This is a reference mapping, not a rigid rule. `POST` can execute many different actions such as `approve`, `refund`, `revoke`, `rotate-key`, or `export`; do not bundle all of them into `resource:create`. Similarly, `DELETE` can be a soft revocation, transaction cancellation, or permanent deletion with different risk levels.

### 2.1. Authorizing by specific action

For business APIs, permission names should reflect actions that users understand:

```text
orders:read
orders:create
orders:update
orders:cancel
orders:refund
users:read
users:disable
users:role:assign
api-keys:create
api-keys:revoke
system:config:read
system:config:update
```

An endpoint `POST /api/orders/{id}/refund` may require `orders:refund`; it should not require only `orders:write` if that permission covers multiple non-equivalent actions. The more specific the permission, the easier it is to review, audit, and grant under least privilege.

### 2.2. Do not infer permissions solely from the method

Not every `POST` is a creation and not every `GET` is harmless. For example:

- `POST /api/invoices/{id}/approve` is an approval command.
- `POST /api/payments/{id}/refund` can trigger a money transfer.
- `GET /api/admin/export` can return extensive personal data.
- `GET /api/reports/run` can launch a resource-intensive job if the API is designed with improper semantics.

Therefore, routes and methods must map to specific business permissions. Do not grant permissions solely because a request is `GET`, `POST`, or `DELETE`.

## 3. Designing an endpoint permission matrix

Before writing security matchers, build a catalog of endpoints and required permissions. A basic matrix:

| Endpoint | Method | Action | Permission | Additional checks |
|---|---|---|---|---|
| `/api/orders` | `GET` | List orders | `orders:read` | Tenant scope, pagination limit |
| `/api/orders` | `POST` | Create order | `orders:create` | Validation, quota, and owner taken from principal |
| `/api/orders/{id}` | `PATCH` | Update order | `orders:update` | Object ownership and field allowlist |
| `/api/orders/{id}/cancel` | `POST` | Cancel order | `orders:cancel` | Cancel only in permitted states |
| `/api/payments/{id}/refund` | `POST` | Refund payment | `payments:refund` | Object scope, limit, step-up, and idempotency |
| `/api/admin/users` | `GET` | List admin users | `admin:users:read` | Tenant/admin scope and field filtering |
| `/api/admin/users/{id}/disable` | `POST` | Disable user | `admin:users:disable` | Target check, separation of duties, and audit |
| `/api/admin/keys/{id}/revoke` | `POST` | Revoke API key | `admin:keys:revoke` | Owner, key state, and cache invalidation |
| `/api/admin/system-config` | `PATCH` | Modify system configuration | `admin:system-config:update` | Step-up authentication, allowlist, and audit |

The matrix must be reviewed with business owners. For each endpoint, clearly document:

- Which principals are allowed to call it: user, service account, or admin.
- Required permissions and permission source.
- Applicable object/tenant scope.
- Which fields can be read or written.
- Workflow state and preconditions before execution.
- Side effects, sensitivity level, and audit requirements.

If an endpoint is not in the matrix or lacks a clear policy, deny by default until classified. This prevents new endpoints from accidentally inheriting overly broad permissions from a catch-all matcher.

## 4. Protecting administrative endpoints

Administrative endpoints typically have a large blast radius. A small authorization flaw can allow an attacker to create a new admin, disable accounts, read data across multiple tenants, alter security configurations, or revoke workload credentials.

### 4.1. Separating administrative permissions by function

Do not use a single `ADMIN` permission for all operations. It can be divided into:

| Permission | Scope |
|---|---|
| `admin:users:read` | View account metadata within the managed scope |
| `admin:users:create` | Create accounts according to policy |
| `admin:users:disable` | Disable accounts |
| `admin:users:role:assign` | Assign or revoke roles |
| `admin:keys:create` | Issue API keys |
| `admin:keys:revoke` | Revoke API keys |
| `admin:audit:read` | View audit logs within scope |
| `admin:system-config:update` | Modify system configuration |

Permissions can be grouped into roles for convenient assignment, but the final decision at the API should still rely on specific permissions and resource scope. A `TENANT_ADMIN` role does not automatically confer rights over other tenants or system-wide configuration.

### 4.2. Separating tenant administration and platform administration

Multi-tenant systems must distinguish administering a single tenant from administering the entire platform:

- **Tenant administrator:** manages users, configurations, and data within the assigned tenant.
- **Platform administrator:** manages platform-wide operational functions under separately granted permissions.
- **Support/operator:** may view limited information to provide support, but is not allowed by default to modify customer data.
- **Service account:** calls only endpoints required for the workload; must not use user administration endpoints without a clear use case.

The tenant ID must be obtained from the principal or a trusted server context. Do not use `tenantId` in the request body as the sole basis for determining administrative scope. If a platform administrator needs cross-tenant access, that action must have an explicit permission, full audit logging, and potentially additional verification.

### 4.3. Strengthening authentication for sensitive operations

For operations such as granting admin permissions, changing signing keys, revoking API keys broadly, changing network configurations, or exporting sensitive data, you can require:

- MFA or step-up authentication close to the time of the operation.
- Re-authentication if the session has existed for a long time.
- Approval by a second person under the dual control principle.
- Limits on scope, quantity, and validity duration of the operation.
- Idempotency keys to avoid duplicate execution when clients retry.
- Audit events recording actor, target, action, reason, and outcome.

These controls supplement function authorization. Successful MFA does not mean the actor is allowed to perform every administrative function.

### 4.4. Protecting the management plane

If the architecture has a separate management plane, separate administrative endpoints from public APIs using an appropriate host, gateway, network segment, or security chain. You can supplement this with private networks, VPNs, mTLS, IP allowlists, or workload identities.

Network controls are only an additional layer. A request arriving from an internal network still requires authentication and authorization. Do not assume every request from an internal IP is an admin; cloud environments, proxies, NAT, and compromised workloads can all defeat this false sense of trust.

## 5. Authorization at the HTTP request layer

The HTTP layer is the first place where requests can be blocked by route and method. It is the appropriate layer for applying broad permissions before a request reaches a controller.

Illustrative example with Spring Security:

```java
@Configuration
@EnableWebSecurity
class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/admin/**")
                    .hasAuthority("admin:read")
                .requestMatchers(HttpMethod.HEAD, "/api/admin/**")
                    .hasAuthority("admin:read")
                .requestMatchers(HttpMethod.POST, "/api/admin/**")
                    .hasAuthority("admin:command")
                .requestMatchers(HttpMethod.PUT, "/api/admin/**")
                    .hasAuthority("admin:update")
                .requestMatchers(HttpMethod.PATCH, "/api/admin/**")
                    .hasAuthority("admin:update")
                .requestMatchers(HttpMethod.DELETE, "/api/admin/**")
                    .hasAuthority("admin:delete")
                .requestMatchers("/api/admin/**").denyAll()
                .requestMatchers("/api/public/**").permitAll()
                .anyRequest().authenticated()
            )
            .build();
    }
}
```

This is an example of organizing matchers by method. In production systems, use more specific permissions per endpoint group rather than a generic permission like `admin:command`. Specific matchers must be placed before fallback matchers; `/api/admin/**` at the end uses `denyAll()` so that undeclared methods or routes are not automatically permitted simply because the caller is logged in.

This example also requires configuring the authentication mechanism, CORS, CSRF, and sessions according to the application's client types. Do not copy this configuration verbatim into production without determining those factors.

### 5.1. Why is a denyAll fallback needed for admin routes?

Suppose today there are matchers for GET and POST. Next month a developer adds `PATCH /api/admin/tenants/{id}/limits` but forgets to add a rule. If the final configuration is only `anyRequest().authenticated()`, any logged-in user can pass through the request authorization layer.

A `denyAll()` fallback within the admin area ensures unclassified endpoints/methods are rejected. When adding new features, developers must explicitly declare permissions before the endpoint becomes active.

### 5.2. HEAD, OPTIONS, and method override

Do not overlook less-noticed methods:

- `HEAD` is typically equivalent to `GET` but returns only headers. If headers contain sensitive metadata, the corresponding read permission is still required.
- `OPTIONS` is typically used for CORS preflight. CORS configuration must allow valid preflights without inadvertently allowing data reads or modifications.
- Some frameworks/proxies support `X-HTTP-Method-Override` or `_method`. If enabled, determine the effective method before authorization; if unneeded, disable it to reduce discrepancies between the method the gateway checks and the method the application executes.
- WebDAV or extended methods must be clearly classified; do not let unfamiliar methods hit handlers with broad permissions.

CORS is not authorization. CORS primarily controls whether browsers allow JavaScript on another origin to read responses; curl, mobile apps, or other servers are not restricted by CORS. A request blocked by CORS in a browser can still be sent directly to the API.

### 5.3. HTTP methods do not replace checks inside services

Request matchers can check broad permissions by route, but services must check object permissions and business conditions. For example, `orders:update` does not prove the actor can modify a specific order; `admin:users:disable` does not allow disabling an account belonging to another platform.

Separating these two layers reduces risk when the same service method is called from a REST controller, GraphQL resolver, scheduled job, or message consumer. Each call path needs an appropriate principal/service identity and policy.

## 6. Authorization at business methods

Method-level authorization protects functions where business logic executes. It is useful when multiple controllers or entry points invoke a shared service method.

Example:

```java
@Service
public class AdminUserService {

    @PreAuthorize("hasAuthority('admin:users:disable')")
    @Transactional
    public void disableUser(UUID targetUserId, CurrentActor actor) {
        User target = userRepository.findByIdAndTenantId(
                targetUserId,
                actor.tenantId())
            .orElseThrow(UserNotFoundException::new);

        adminPolicy.requireCanDisable(actor, target);
        target.disable(actor.userId());
    }
}
```

`@PreAuthorize` checks the permission to invoke the function. Querying by tenant and `adminPolicy` verify object scope and specific rules. The service does not accept an arbitrary tenant from the client. If an actor can disable certain user types but cannot disable a platform owner, the policy must explicitly express that exception.

### 6.1. Enabling method security

With Spring Security, method security must be enabled with `@EnableMethodSecurity` in the appropriate configuration:

```java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
```

If method security is not enabled, `@PreAuthorize` annotations may not be enforced as expected. Integration tests are needed to prove that a caller lacking the authority is actually blocked when calling the service through the Spring proxy.

### 6.2. Limitations of proxy-based method security

In standard Spring proxy configurations, method security is applied when calls pass through the proxy. Common pitfalls include:

- **Self-invocation:** a method in the same object directly calls another method annotated with `@PreAuthorize`; internal calls may not go through the proxy, so the annotation does not execute.
- **Visibility:** private methods or invocation styles unsupported by the proxy may not be protected as expected, depending on proxy type and framework version.
- **Manual object instantiation:** services created with `new` instead of dependency injection lack a security proxy.
- **Async/background:** work running on another thread may not carry the `SecurityContext`; do not assume the original request's principal automatically appears in workers.
- **Tests calling directly:** unit tests instantiating services via constructors can bypass method security entirely.

The solution is to organize clear service boundaries, call through managed beans, check principal/context when switching to async, and test through the application context. Do not rely on annotations if execution paths can bypass the proxy.

### 6.3. Do not rely solely on high-level roles

`hasRole('ADMIN')` usually checks only a general authority. For administrative endpoints, specific permissions make separating responsibilities easier:

```java
@PreAuthorize("hasAuthority('admin:keys:revoke')")
public void revokeApiKey(UUID keyId, CurrentActor actor) {
    // Check tenant/owner, key status, audit, and cache invalidation.
}
```

If the organization still uses roles, map roles to permissions in a single governed and tested location. Avoid scattering `role == ADMIN` conditions across multiple controllers/services because policies become hard to synchronize and audit.

## 7. Protecting administrative actions with side effects

Some administrative endpoints have greater impact than routine CRUD operations. You must model separate actions and check conditions before creating side effects.

| Action | Risk | Additional control |
|---|---|---|
| Assign admin role or permissions | Privilege escalation | Dual control, step-up, prohibit self-escalation if policy requires |
| Disable user | Accidental lockout or service disruption | Target validation, reason, audit, and recovery workflow |
| Revoke API key | Integration disruption | Determine owner, key scope, and cache invalidation SLA |
| Rotate signing key | Valid tokens rejected or opening door to forged keys | Key management process, overlap, and approval |
| Export data | Broad data leakage | Scope, field filtering, quota, and watermark/audit where appropriate |
| Update system config | Platform-wide security changes | Field allowlist, validation, versioning, and rollback |
| Refund payment | Financial loss | Object permission, limit, idempotency, and workflow state |

Action permissions must be checked before side effects. If an operation calls an external service or publishes a message, ensure the authorization decision and state update have appropriate consistency. A `403` response after already sending a payment instruction cannot undo that side effect.

### 7.1. Separation of duties and dual control

For high-risk operations, the requester and approver may need to be two different actors. The policy must verify both identities and the approval state; do not check only that the approver has an admin role.

For example, signing key rotation might transition through `REQUESTED`, `APPROVED`, `SCHEDULED`, `APPLIED`, and `VERIFIED`. Each state transition has its own permission and audit event. Do not allow calling an `apply` endpoint directly to bypass the `approve` step.

### 7.2. CSRF and cookie-based administrative endpoints

If browsers automatically send session cookies, administrative endpoints may face CSRF risk. Configure appropriate CSRF protection, `SameSite` cookies, origin/referer checks per architecture, and avoid using `GET` for state-changing operations.

If the API uses bearer tokens actively attached in headers by the client, the CSRF model differs from automatic cookies, though tokens must still be protected from XSS and leakage. Do not mechanically disable CSRF merely because endpoints return JSON or have an `/api` prefix.

## 8. Rules for designing secure administrative endpoints

### 8.1. Define clear routes; do not rely on route names for protection

The `/admin` prefix aids classification and review, but by itself provides no security. `POST /api/admin/users/{id}/disable` must still have authentication, permissions, object scope, validation, and auditing.

Avoid ambiguous routes such as:

```text
POST /api/users/{id}/action?action=disable
POST /api/system/execute
GET  /api/admin/run?command=export
```

Generic command routes tend to bundle multiple actions of varying risk under one policy. Express specific actions in the route or an allowlisted command type, then map each to a distinct permission.

### 8.2. Do not trust permission data from the request

Do not accept `role`, `isAdmin`, `permission`, `tenantId`, or `actorId` from the body and use them directly to grant permissions. Identity and authorities must come from the authenticated security context or a trusted administrative source. Target IDs in the request are only references to be verified.

Request DTOs must allowlist modifiable fields. For example, an endpoint updating display names must not bind the entire JSON directly onto a user entity containing `role`, `enabled`, `tenantId`, and `passwordHash`.

### 8.3. Pagination, export, and bulk actions

Administrative endpoints often return many records or affect multiple objects. Constrain:

- Maximum items per page or bulk request.
- Number of objects an actor can process within a time window.
- Exportable fields and tenant/data scope.
- Execution duration, file size, and concurrent job count.
- Permission to read operation status and result files after an asynchronous job completes.

For bulk requests, verify permissions for each object or run a scoped query ensuring the entire set of items falls within scope. Do not check only the first item and trust the rest of the list.

## 9. Combining with gateways and service-to-service controls

An API gateway can block certain administrative routes, verify tokens, apply rate limits, or restrict networks. However, gateways typically lack full context regarding objects, fields, and workflows. Target services must still enforce business authorization.

For service-to-service communication:

- Use workload identity, mTLS, or appropriate OAuth client credentials instead of sharing one admin API key across multiple services.
- Issue audience and scopes tailored to the target service.
- Verify service identity at the resource server.
- If user context must be propagated, verify the issuer and integrity of the delegated context; do not trust arbitrary client-sent `X-User-Id` headers.
- Distinguish service permissions from delegated user permissions; record both in audit logs.
- Message-consuming workers must verify the producer, command type, tenant, and execution permissions at processing time.

Do not assume internal requests are inherently trustworthy. A compromised service or misconfigured queue producer can issue requests to administrative endpoints if target services do not protect themselves.

## 10. HTTP responses and auditing on denial

Responses should reflect the accurate reason at the level of detail the caller is allowed to know:

- `401 Unauthorized`: missing or invalid credentials.
- `403 Forbidden`: valid principal lacking the corresponding permission/action.
- `404 Not Found`: can be used to hide the existence of out-of-scope objects.
- `405 Method Not Allowed`: route exists, but the method is unsupported; do not use in place of permission errors.

Do not return stack traces, policy expressions, admin lists, secrets, or detailed internal reasons. Meanwhile, internal logs must contain sufficient data for investigation:

- Actor/service identity and tenant.
- Route, method, action, and target object in appropriate form.
- Required permission and allow/deny decision outcome.
- Correlation ID, timestamp, business reason, and side effect result.
- Requester and approver if dual control applies.

Do not log access tokens, API keys, passwords, payment data, or sensitive payloads. Audit logs require restricted read access, clear retention, and tamper-detection capabilities.

## 11. Testing method and administrative endpoint authorization

Testing must cover both allowed and denied permissions. Build a matrix across principal, permission, tenant, HTTP method, endpoint, object, and state.

| Scenario | Expected result |
|---|---|
| Unauthenticated call to admin endpoint | `401` |
| Logged-in user without admin permission | `403` or `404` per hiding policy |
| User with `admin:users:read` calls DELETE user | Denied |
| User with read permission calls sensitive data export | Denied if missing export permission |
| Undeclared method on `/api/admin/**` | Fallback deny; not automatically allowed just for being logged in |
| HEAD on sensitive endpoint | Applies corresponding read permission |
| OPTIONS preflight | Handled per CORS policy only; grants no permission for actual requests |
| Method override changing POST to DELETE | Denied or handled per controlled effective method |
| Tenant admin accesses another tenant's user | Denied or object hidden |
| Admin lacks field permission | Field cannot be read/modified |
| Calling service method via controller | Method security is enforced |
| Self-invocation or async worker | No policy bypass paths; context propagated/verified explicitly |
| Denied request | No database write, message, email, or side effect |
| Same actor approves their own action | Dual control invariant still holds |
| Bulk request containing an out-of-scope object | That object is not processed unlawfully; whole-request semantics clearly defined |

### 11.1. Recommended test layers

- **Policy unit tests:** test permissions, tenant, object relationships, fields, and state.
- **Request matcher integration tests:** invoke through the Spring Security filter chain to verify method/route mapping.
- **Method security integration tests:** invoke services through the Spring application context with principals holding and lacking authorities.
- **Endpoint inventory tests:** reconcile actual routes against the permission matrix to catch newly added unclassified endpoints.
- **Negative tests:** vary HTTP methods, path variants, method overrides, IDs, tenants, and payloads.
- **Concurrency tests:** test dual control, idempotency, and state transitions under concurrent requests.
- **End-to-end tests:** verify gateway, application, and internal services consistently enforce policies.

Tests should verify status codes, response schemas, audit events, and absence of side effects on denial. A unit test on a `hasAuthority` expression alone is insufficient to prove the entire administrative endpoint is protected.

## 12. Common implementation mistakes

| Mistake | Consequence | Mitigation |
|---|---|---|
| Checking only `authenticated()` | Any logged-in user can call admin functions | Specific permissions per action |
| Hiding admin buttons on the frontend | Attackers call endpoints directly | Server-side authorization |
| Using one `ADMIN` role for everything | Overly broad permissions, hard to audit | Split permissions and tenant scope |
| Protecting only GET/POST while forgetting PATCH/DELETE/HEAD | Other methods can bypass controls | Full matrix and fallback deny |
| Broad matcher placed before specific matcher | Specific rule never gets applied | Order matchers by specificity and test |
| No fallback deny for admin routes | New endpoints can be unintentionally exposed | Deny-by-default |
| Relying on CORS to protect APIs | Non-browser clients can still call them | Server-side authorization |
| `@PreAuthorize` not enabled or bypassed by self-invocation | Business methods remain unprotected | Enable method security, control proxy boundaries, and run integration tests |
| Trusting only the gateway/internal network | Compromised internal requests can escalate privileges | Target services authenticate and authorize independently |
| Checking permissions after side effects | Unauthorized action already occurred | Authorize first and enforce transaction/workflow invariants |

## 13. Review checklist for method authorization and admin endpoints

- [ ] Every endpoint is inventoried and mapped to a specific action/permission.
- [ ] Authentication is separated from function authorization.
- [ ] HTTP methods are thoroughly checked, including HEAD, OPTIONS, extended methods, and method overrides if present.
- [ ] Admin routes have a deny-by-default fallback for undeclared methods/endpoints.
- [ ] Administrative permissions are split by action, tenant, and data scope.
- [ ] Tenant administrators and platform administrators have clear boundaries.
- [ ] Object, field, and workflow rules are still checked in the service layer.
- [ ] Method security is enabled and proxy/async call paths are tested.
- [ ] Sensitive operations use step-up, dual control, idempotency, or auditing as required.
- [ ] Management plane / network restrictions are supplemental layers only, not replacements for authorization.
- [ ] CSRF is configured appropriately for browser client credential mechanisms.
- [ ] Bulk/export operations enforce limits on objects, fields, size, quota, and duration.
- [ ] Service-to-service calls and workers have distinct identities, audiences/scopes, and policies.
- [ ] Denial responses do not leak internal details; audit logs support investigation without storing secrets.
- [ ] Tests cover methods, endpoints, principals, tenants, objects, fields, workflows, and side effects.

Method and administrative endpoint authorization works effectively when each action has clear permissions, all entry points are protected on the server, and services still verify objects alongside business conditions. Combining an endpoint matrix, deny-by-default, method security, separated administrative privileges, and full-path testing reduces the risk of privilege escalation and unauthorized access to sensitive functions.
