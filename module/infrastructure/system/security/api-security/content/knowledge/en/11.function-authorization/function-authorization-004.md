# Do Not Use Hard-to-Guess URLs as Access Control

A system might host an admin page at `/internal/console-9f81a7` or generate report download URLs using a long random string. Hard-to-guess URLs can reduce the likelihood of outsiders discovering a resource, but they do not prove that the visitor is authorized to use that function.

If an API returns data or executes an operation simply because the caller knows the right URL, the system is relying on path secrecy instead of authorization. URLs can be shared, stored in browser history, recorded in access logs, sent via referrer headers, appear in screenshots, or leak from another source. A logged-in user can also invoke an endpoint directly with `curl`, Postman, or another client without going through the official UI.

**Function-level authorization must be enforced on the server for every request:** whether the authenticated principal is permitted to invoke this specific function in the current context. Hiding menus, choosing obscure routes, using UUIDs, or disclosing endpoints only to select people cannot replace that check.

## 1. A URL identifies a destination, not proof of permission

A URL lets a client specify the resource or function it wants to access. A URL can contain a path, query, fragment, and routing segments. These components are routing data; by themselves, they are not evidence that the caller is authorized to perform the operation.

For example:

```http
POST /admin/users/user-42/disable
```

The `/admin/` path indicates that the endpoint appears to belong to an administrative area. It does not indicate whether the sender is an administrator. The API must verify the principal and a permission such as `user:disable` before disabling the account.

Similarly, the following paths do not inherently grant permission:

```text
/secret-dashboard
/reports/7f83d5a9c4
/api/v1/maintenance/rebuild-index
/ops/rotate-keys
```

Even when a path contains a UUID, a long random string, or an unpublished name, the endpoint must still enforce policy. If a route can cause significant impact, the safe assumption is that others can discover or obtain that route.

### 1.1. Security by obscurity is not authorization

Security by obscurity relies on keeping implementation details hard to know or guess in the expectation that the system will remain safe. Keeping admin URLs unpublished can reduce casual scanning noise, but it provides no control over anyone who already knows the URL.

A hard-to-guess URL may be useful as a noise-reduction or discovery-reduction layer. However, if access control vanishes the moment the URL is exposed, the system does not yet have true authorization.

| Practice | What can it help with? | Does it replace function authorization? |
|---|---|---|
| Renaming `/admin` to `/hidden-admin-83x` | Reduces route guessability | No |
| Using UUIDs instead of sequential IDs | Reduces ID enumeration | No |
| Hiding admin buttons in the UI | Reduces inappropriate actions in the interface | No |
| Blocking menus in JavaScript | Improves navigation | No |
| Omitting endpoints from public docs | Reduces discoverability | No |
| Checking permissions on the server per request | Determines whether the principal may invoke the function | Yes, this is a core part of authorization |

You do not need to discard discovery-reduction measures. Simply understand their proper role and do not treat them as security boundaries.

## 2. What does function-level authorization control?

Function-level authorization answers the question: **is this principal allowed to perform this type of operation?** It applies to functions, actions, or endpoints, such as:

- Viewing an administrative dashboard.
- Creating, locking, or deleting user accounts.
- Refunding or canceling transactions.
- Exporting customer data.
- Changing security configurations or API keys.
- Running maintenance, synchronization, or index-rebuild tasks.
- Managing roles, permissions, and tenant members.

For example, only someone with the `user:disable` permission may call the account-disabling endpoint. A logged-in user holding only `profile:read` cannot call this function, even if they know the exact URL.

### 2.1. Distinguishing function-level and object-level authorization

These two checks often appear together but answer different questions:

| Control type | Question | Example |
|---|---|---|
| Function-level authorization | May the principal call this function? | Regular staff cannot call `POST /admin/users/{id}/disable` |
| Object-level authorization | May the principal operate on this specific object? | Tenant A's admin cannot disable a user in Tenant B |
| Property-level authorization | Which fields may the principal read or change? | A manager can change status but cannot edit `isSuperAdmin` |

Checking an admin role alone is insufficient if the function is further constrained by tenant or object. Conversely, checking only that the object belongs to the current tenant is also insufficient if the endpoint performs a function restricted to a specialized operations team.

For example, someone may be allowed to view user profiles within a tenant but not call the account-disable function. A tenant admin may disable members of their own tenant but not call a function that modifies global system configuration.

## 3. Why can hard-to-guess endpoints still be called?

There are many ways an unpublished URL can reach unauthorized hands:

- An employee sends an admin link to a colleague or accidentally pastes it into an inappropriate chat channel.
- The URL appears in browser history, bookmarks, proxy logs, analytics, tickets, or screenshots.
- A route leaks via JavaScript bundles, source maps, mobile applications, API documentation, or error messages.
- A low-privileged account accesses another page and infers the endpoint from network requests.
- The endpoint is found via route enumeration, crawlers, gateway configs, or another API's response.
- A legacy endpoint remains live after the UI removes links to it.
- A user modifies requests or calls the endpoint directly without using the UI.

Even if a URL has never leaked, a system cannot rely on the assumption that “nobody knows the route.” An endpoint can be called by a legitimate client that has been compromised, or by an internal user who has no duty to perform that function.

### 3.1. Hiding UI elements only changes the user experience

Suppose the admin menu is shown only to `ADMIN`:

```javascript
if (currentUser.role === "ADMIN") {
  showAdminMenu();
}
```

This code controls only what the browser renders. Users can edit JavaScript, enter URLs manually, or replay requests observed from another account. Therefore, the API must enforce permissions independently:

```http
POST /api/admin/users/user-42/disable
Authorization: Bearer <user-access-token>
```

If the server relies only on the UI having hidden the menu, users can still typically invoke the function via an HTTP client.

## 4. Server-side permission checks on every request

Requests should be processed in a clear sequence:

1. Authenticate credentials and build a trusted principal.
2. Determine the route, HTTP method, and actual business action.
3. Verify the principal has permission for that action in the current context.
4. If the operation targets a specific object, verify object and tenant permissions.
5. Validate input, business state, and remaining conditions.
6. Perform side effects only after all required checks succeed.

```mermaid
flowchart TD
    R[HTTP request] --> A{Valid authentication?}
    A -->|No| U[401 Unauthorized]
    A -->|Yes| P[Build principal]
    P --> F{Permission for function/action?}
    F -->|No| D[403 or 404 per policy]
    F -->|Yes| O{Specific object?}
    O -->|Yes| OA[Check object/tenant/relationship]
    O -->|No| V[Validation and business rules]
    OA --> V
    V -->|Invalid| X[Reject request]
    V -->|Valid| S[Execute business logic]
```

The enforcement point should sit where it cannot be bypassed when a new call path is introduced. Depending on the architecture, this can be in controllers/middleware, a policy layer, or the service layer. For sensitive functions, the business service must ensure every caller passes through permission checks, whether invoked from a REST controller, GraphQL resolver, message consumer, or internal job.

### 4.1. Deny by default

If the system finds no matching permission, deny by default. Do not allow by default and then enumerate a few prohibited roles.

```pseudo
function authorizeFunction(principal, action, context):
    permission = policy.findPermission(principal, action, context)
    if permission is missing:
        return DENY
    if permission.isExplicitlyDenied:
        return DENY
    return ALLOW
```

In practice, policies may have precedence rules between deny and allow, role inheritance, or ABAC conditions. Rules must be defined consistently; failing to load a policy or resolve a principal must never turn into an allow.

### 4.2. Permissions should describe specific actions

Permission names like `admin` or `access` are often too broad. Describe the action instead:

```text
user:read
user:disable
user:invite
invoice:refund
report:export
security-policy:update
maintenance:index-rebuild
```

This distinguishes someone who can view a dashboard from someone allowed to run dangerous tasks. Multiple permissions can be assigned to one role, but the endpoint policy should verify the exact permission the function requires.

## 5. Example: hard-to-guess admin URL lacking function authorization

Suppose a system exposes an endpoint:

```http
POST /ops-console-7f3a/users/user-42/disable
```

The development team assumes this URL is safe enough because nobody knows the route name. The server checks only for a valid token before executing the operation.

### 5.1. Insecure implementation

```pseudo
function disableUser(request):
    principal = authenticate(request.token)
    if principal is invalid:
        return 401

    user = userRepository.findById(request.userId)
    if user is missing:
        return 404

    user.status = DISABLED
    userRepository.save(user)
    return 200
```

This handler only authenticates the caller. Any user with a valid token who knows the URL can disable an account. Changing the URL to a longer string does not alter this outcome.

### 5.2. Implementation with function authorization

```pseudo
function disableUser(request):
    principal = authenticate(request.authorization)
    if principal is invalid:
        return 401

    if not authorization.can(principal, "user:disable", context):
        return 403

    user = userRepository.findById(request.userId)
    if user is missing:
        return 404

    if not authorization.can(principal, "user:disable", user, context):
        return 404  // if policy requires hiding the object

    validateDisableTransition(user)
    user.status = DISABLED
    userRepository.save(user)
    audit.record(principal, "user:disable", user.id)
    return 200
```

This example enforces two authorization layers: the principal must be allowed to use the user-disabling function; then the principal must be allowed to perform that function on the specific user. Holding a global `user:disable` permission does not automatically permit disabling users across all tenants.

## 6. Protecting all paths to the same function

A single function may be exposed through multiple endpoints or protocols. If only one route is protected, callers can find another path to perform the same action.

For example, a report export function might have:

```text
POST /api/reports/export
POST /api/v2/reports/download
POST /graphql  (mutation exportReport)
POST /internal/jobs/report-export
```

Endpoints may differ in transport, yet they must follow the same business policy. Define the action in the service/policy layer and invoke it from every entry point. Avoid duplicating a subset of role conditions in one controller while letting a resolver or background job skip them.

### 6.1. HTTP methods and method override

Do not assume only one HTTP method can cause side effects. Inspect all methods supported by a route and any method-override configuration in the framework/proxy. For example, if an endpoint allows both `POST` and `DELETE`, the policy must protect both. If middleware translates `X-HTTP-Method-Override` into another method, authorization must evaluate the normalized method.

Do not skip permission checks simply because a path is normally called with `GET`. `GET` can also return sensitive data or trigger side effects if the API is poorly designed. State-changing operations should use appropriate HTTP methods and semantics while receiving the same protection as other actions.

### 6.2. Route aliases, legacy versions, and internal endpoints

Aliases, legacy API versions, debug routes, maintenance endpoints, and internal endpoints are also functional surfaces. They require the same baseline authorization or must be disabled if no longer used.

A route reachable only from the internal network can still be invoked by a compromised workload, a user with network access, or a misconfigured proxy. Network segmentation is a supplemental layer, not a replacement for permission checks on sensitive functions.

## 7. Combining roles, scopes, and context

Function authorization commonly uses roles, permissions, or scopes from the authenticated principal. However, their origin and boundaries must be properly understood.

- **Role:** a group of responsibilities such as `SUPPORT_AGENT`, `TENANT_ADMIN`, or `PLATFORM_OPERATOR`.
- **Permission:** a specific granted action, such as `report:export`.
- **Scope:** privileges granted to a client/token within an OAuth context, such as `reports.export`.
- **Context:** current tenant, environment, authentication assurance level, time, request state, or relationship to the object.

Policy example:

```pseudo
allow report:export when:
    principal has permission "report:export"
    AND principal.tenantId == request.tenantId
    AND principal.authenticationLevel >= REQUIRED_LEVEL
    AND exportJob.size <= principal.exportLimit
```

Scopes in an access token indicate the privilege level granted to the token; they do not automatically replace internal policies. The API must verify the token first, then check permissions/scopes alongside business conditions. If an endpoint requires `reports.export` and the token holds only `reports.read`, deny the request.

Do not read roles or scopes from self-declared client headers. Use only claims from verified credentials matching the configured issuer, audience, and token profile.

## 8. Paying special attention to administrative and dangerous functions

Administrative functions typically carry broad impact, so permissions should be granular and may require additional conditions:

| Function | Example permission | Additional controls possibly needed |
|---|---|---|
| List users | `user:list` | Tenant and data field restrictions |
| Disable user | `user:disable` | Tenant, state, and audit checks |
| Assign role | `user:role:assign` | Assign only within allowed scope; no self-escalation above own privileges |
| Export data | `data:export` | Step-up authentication, quota, approval, or audit |
| Refund payment | `payment:refund` | Transaction, limit, and state checks |
| Rotate signing key | `security:key:rotate` | Change control workflow, strong confirmation, and immutable audit |
| Run maintenance task | `maintenance:execute` | Specific service/operator only, allowed environments, and time limits |

High-risk operations may require re-authentication, MFA/step-up, two-person approval, or break-glass workflows. These measures add conditions for allowing access; they do not replace baseline permissions.

## 9. URL tokens and signed URLs are a different case

Not every credential appearing in a URL is equivalent to a hard-to-guess path. A signed URL or capability URL is intentionally designed so the holder can perform a bounded action. For example, after verifying file download permissions, the server generates a signed URL allowing `GET` on an object for a few minutes.

This is a **bearer capability**: authorization is represented by a token with cryptographic entropy/signature, scope, and expiration, rather than merely a secret path. Even so, anyone who obtains the URL can use it while valid. Therefore:

- The server must verify permissions before issuing the signed URL.
- The signature must be verified cryptographically and bound to the object key, HTTP method, and required conditions.
- Constrain validity duration, permitted operations, object scope, and reusability.
- Do not mint URLs broader than the caller's permissions; disallow altering the object key or method outside the signed scope.
- Avoid logging full URLs in logs, analytics, tickets, or referrers; apply an appropriate `Referrer-Policy` on pages containing sensitive links.
- When immediate revocation is needed, understand provider limitations; you may need proxied downloads, object deletion, signing key rotation, or another revocation mechanism.

A signed URL is thus an intentional credential and must be managed as a credential. An unsigned URL like `/private-file/8d92f...` without pre-issuance permission checks and relying only on being hard to guess is not equivalent to a signed URL.

## 10. Do not rely solely on CORS, IP, or internal networks for function access

Some systems only allow calling administrative endpoints from specific origins or IPs. Such restrictions help reduce attack surface, but they do not prove the principal holds permission.

- **CORS** is a browser mechanism controlling whether JavaScript from another origin can read responses. Non-browser clients can still call the API directly; CORS is neither authentication nor authorization.
- **IP allowlists** restrict network sources, but IPs can be shared, changed, or spoofed/compromised. They do not identify which user is calling.
- **VPN/private networks** restrict network reachability, but do not ensure every workload inside the network is authorized to run every function.
- **UI route guards** improve navigation experience, but do not protect the API from crafted requests.

These layers can be combined with authentication and function authorization. For example, an administrative endpoint may accept requests only from the operations network while still requiring the principal to hold `security-policy:update`.

## 11. Testing function authorization

Tests must call the API directly rather than going only through the UI. For each function, create a matrix of principals, permissions, contexts, and expected results.

| Principal | Permission | Endpoint | Expected result |
|---|---|---|---|
| Anonymous | None | `POST /admin/users/{id}/disable` | `401` |
| Regular user | `profile:read` | `POST /admin/users/{id}/disable` | Denied |
| Support agent | `user:read` | `POST /admin/users/{id}/disable` | Denied |
| Support agent granted `user:disable` | Correct tenant and object | `POST /admin/users/{id}/disable` | Allowed per policy |
| Tenant admin A | `user:disable` | Disable user in Tenant B | Denied by object/tenant policy |
| Platform operator | `security-policy:update` | Update policy in allowed environment | Allowed per operational conditions |
| Token missing scope | Only `reports.read` | `POST /reports/export` | Denied |

Recommended test groups:

1. Call the endpoint with no credentials.
2. Call with a valid token lacking the required permission or scope.
3. Call with a role having read access but no write or administrative permission.
4. Call the exact hard-to-guess URL using an unauthorized principal.
5. Call the same function via route aliases, legacy API versions, GraphQL, or RPC.
6. Test different HTTP methods, method overrides, and path variants normalized by the gateway.
7. Attempt changing the tenant/object to verify additional object authorization.
8. Verify behavior when the policy service fails or roles fail to load: sensitive endpoints must fail closed.
9. Verify sensitive functions require MFA/step-up or approval if mandated by policy.
10. Verify rejected requests produce no side effects, events, jobs, or data changes.

Specifically, tests must prove that knowing the URL is insufficient. Keep the URL constant while switching from an authorized principal to an unauthorized one; the second request must be rejected. Then repeat across alternative endpoints to confirm there is no bypass path.

## 12. Logging and monitoring function access

Logs should record:

- Authenticated principal and principal type.
- Requested action or permission.
- Route template, HTTP method, and API version.
- `ALLOW`/`DENY` outcome along with a reason code.
- Tenant/object context needed for investigation, sanitized per data policy.
- Request ID, trace ID, timestamp, and client.

Do not log access tokens, API keys, session cookies, or full signed URLs. Logs must be tamper-protected, access-restricted, and have defined retention periods.

Signals worth alerting on:

- Regular users repeatedly calling `/admin`, `/ops`, `/internal`, or administrative routes.
- Repeated `403` errors on the same function from a principal or client.
- A client invoking the same action across multiple aliases/versions.
- Successful requests to sensitive endpoints from a principal that does not normally perform that action.
- Permission or role changes immediately preceding an important administrative operation.
- Unpublished endpoints called from unregistered sources or clients.

Access to an unpublished URL can serve as an investigative signal, but it should not be the sole basis for concluding an attack occurred. Correlate principal, permission, call origin, change history, and business outcome.

## 13. Pre-release feature checklist

- [ ] Each endpoint/action has a specific permission and clear business owner.
- [ ] Authentication establishes a trusted principal before authorization runs.
- [ ] The server checks permissions on every request without relying on menus, route guards, or hard-to-guess URLs.
- [ ] Policies default to deny when no matching rule exists or the policy service errors.
- [ ] Object-level and property-level authorization are additionally enforced when functions act on specific data.
- [ ] All aliases, API versions, GraphQL resolvers, RPCs, jobs, and internal routes enforce the same policy.
- [ ] Roles, scopes, and contexts come from verified sources, never arbitrary headers/bodies.
- [ ] Administrative/dangerous functions enforce granular permissions, limits, and step-up/approval if needed.
- [ ] Signed URLs are treated as bearer capabilities, issued only after authorization with appropriate scope/expiration.
- [ ] CORS, IP allowlists, and private networks serve only as supplemental layers.
- [ ] Tests call endpoints directly using unauthorized principals who know the exact URL.
- [ ] Tests confirm no side effects occur when requests are denied.
- [ ] Logs and alerts capture action, principal, route, outcome, and reason code without exposing credentials.

## 14. Key takeaways

A URL only tells the server where the client wants to go. Hard-to-guess URLs may reduce discovery, but they do not prove the caller has permission to invoke a function. Every endpoint must authenticate the principal and check function permissions on the server for each request under a deny-by-default model.

Hiding buttons, renaming routes, using UUIDs, restricting CORS, or placing endpoints on an internal network cannot replace function-level authorization. Protect every path leading to the same function, including route aliases, legacy versions, GraphQL, RPC, and background jobs. When a function targets a specific object, verify object and tenant access; when returning sensitive fields, enforce property-level permissions.

Signed URLs are a distinct case: they can act as bearer capabilities protected by signatures, scope, and expiration, but they must be issued only after the server verifies permissions. A random path lacking cryptographic verification and permission checks cannot be considered a signed capability.

## References

- OWASP API Security Top 10 (2023) — API5:2023 Broken Function Level Authorization.
- OWASP Authorization Cheat Sheet — deny by default and server-side permission checks.
- OWASP REST Security Cheat Sheet — access control and endpoint protection.
- OWASP Access Control Cheat Sheet — permission design and access control testing.
- RFC 9110 — HTTP Semantics: HTTP methods and status codes.
