# Privileged route

## Learning objectives

After this lesson, you can:

- Explain privileged routes and distinguish privileged routes from regular business routes.
- Identify routes, methods, actions, principals, and resources capable of modifying permissions or sensitive state.
- Design authentication and authorization by action, resource, tenant, and environment.
- Detect risks of vertical privilege escalation, horizontal access, and confused deputy.
- Protect middleware ordering, route matching, method handling, and API versions to prevent control bypasses.
- Apply least privilege, deny by default, separation of duties, and step-up authentication.
- Protect browser sessions, tokens, CSRF, CORS, and service-to-service privileged routes.
- Design auditing, rate limiting, error handling, and monitoring for privileged operations.
- Test routes using a role/resource/action matrix and verify that no alternate access paths exist.
- Respond when a privileged route is accessed or used without authorization.

## 1. What is a privileged route?

A **privileged route** is a route or endpoint that allows performing high-privilege actions or sensitive operations affecting the system, data, identities, or configuration. The route can be an HTTP endpoint, RPC method, GraphQL mutation, controller action, or internal service route. It typically serves administration, operations, customer support, security operations, or automation.

Examples of privileged routes:

- Modifying a user's roles, permissions, or membership.
- Creating, revoking, or rotating API keys, certificates, and service credentials.
- Viewing or exporting sensitive tenant data.
- Changing security, firewall, identity provider, or access policy configurations.
- Locking accounts, revoking sessions, or resetting authentication factors.
- Deploying, rolling back, restarting, or performing maintenance.
- Deleting data, restoring backups, or changing retention settings.
- Accessing support functionality that can impersonate users.
- Performing actions across multiple tenants or resources.

A route may have an ordinary name and still be privileged. For example, a profile update endpoint could allow modifying owner, tenant, role, or verification status if the server binds the entire request directly into an internal model. Conversely, a route prefixed with `/admin` is not automatically secure simply because its name indicates administrative intent.

Privileged routes are part of the **access control attack surface**. Risks reside in the accepted identities, applied policies, selected resources, request processing order, and alternate access paths that can bypass controls.

### 1.1. Privilege is effective permission

Do not inspect only role names or route names. You must determine the actual actions a route can execute and the effective permissions of the principal behind the route. A read-only route can still be privileged if it discloses secrets, cross-tenant data, or information that facilitates privilege takeover.

### 1.2. Why do privileged routes have a large blast radius?

A single route may modify many resources, call downstream services using a service identity stronger than the caller, or alter policies used to protect other routes. If authorization is wrong, the impact can spread across the entire system.

## 2. Classifying routes and privilege levels

Classifying routes helps determine the required level of control.

| Route group | Examples | Primary risks |
|---|---|---|
| Public | Login, public content, restricted health endpoint | Abuse, enumeration, information disclosure |
| Authenticated user | Viewing the user's own profile or data | Horizontal access, IDOR |
| Tenant operator | Managing resources within a single tenant | Cross-tenant access |
| Privileged operator | Modifying configurations or permissions | Vertical escalation, destructive action |
| Security/admin | Managing identities, policies, keys, or audit | Control-plane compromise |
| Internal service | RPC/API between workloads | Confused deputy, identity spoofing |
| Break-glass | Emergency access | Long-lived privileges, missing audit |

### 2.1. Classification by action

- Read: viewing state or data.
- Write: creating or modifying resources.
- Approve: approving changes.
- Execute: running jobs or operations.
- Grant/revoke: granting or revoking permissions.
- Export: extracting data.
- Delete/purge: deleting or destroying data.
- Impersonate: acting on behalf of another user.

The same resource can have multiple actions with different risk levels. Read permission should not automatically include modify permission, and modify permission should not automatically include granting permissions to others.

### 2.2. Route inventory

For each route, record:

- Method, path, protocol, and API version.
- Controller/handler and downstream services.
- Business action and impact level.
- Authentication mechanism.
- Authorization policy and principal type.
- Resource/tenant/environment scope.
- Inputs affecting resources or permissions.
- Middleware and execution order.
- Network exposure and gateway.
- Audit events, rate limits, and owner.

### 2.3. Discovering undeclared routes

Routes can be created by framework conventions, plugins, automatic routers, GraphQL resolvers, RPC registrations, or legacy controllers. Compare the route inventory against the runtime route map and gateway configuration. Do not merely search for `/admin` strings in source code.

## 3. Privilege boundaries and trust model

A privileged route often sits at the boundary between a caller and a higher-privilege system.

~~~text
Human / Service caller
          |
          v
Gateway / Router
          |
          v
Authentication
          |
          v
Authorization policy
          |
          v
Action + resource validation
          |
          v
Privileged handler
          |
          v
Service identity / Control plane
          |
          v
Audit + result
~~~

### 3.1. Caller and execution identity

The caller can be a user, support agent, administrator, scheduled job, or service. The handler may use a service account to call a database, cloud API, or identity provider. If the route does not verify the caller's permissions on the specific resource, it can become a confused deputy: using the service's strong privileges to execute requests the caller is not permitted to perform.

### 3.2. Trust boundaries to identify

- Browser/mobile client and API gateway.
- Gateway and application router.
- Authentication provider and session/token validation.
- Authorization engine and resource service.
- Privileged handler and downstream service identity.
- Tenant context and data store.
- Human operator and support tooling.
- Internal network and service-to-service routes.
- Audit pipeline and log storage.

### 3.3. Threat modeling questions

- Who can call the route?
- Which principal is used to execute the underlying action?
- Does the route modify permissions or security controls?
- Can the caller select the user, tenant, resource, or environment?
- Does authorization verify permissions on the specific resource?
- Can the same action be invoked via another route, method, or API version?
- Which middleware executes before the handler?
- Can requests be sent from a browser without CSRF protection?
- If the policy service fails, does the route deny or allow?
- Is auditing sufficient to identify the actor and impact?

## 4. Authentication for privileged routes

Authentication verifies the caller's identity. Privileged routes require strong, context-appropriate identity verification.

### 4.1. Human identity

Prefer centralized identity providers, SSO, and MFA aligned with risk levels. For operations modifying permissions, credentials, policies, or broad datasets, consider step-up authentication or phishing-resistant methods.

### 4.2. Token validation

For bearer tokens or JWTs, verify:

- Signature using a trusted algorithm and key.
- Issuer and audience.
- Expiration and not-before.
- Subject/principal.
- Required scopes and claims.
- Token revocation/session status per architecture.
- Verified tenant or organization context.

Do not accept a token simply because its payload can be decoded. Do not blindly trust an algorithm or key identifier chosen by the request.

### 4.3. Session assurance

A long-authenticated session is not necessarily sufficient for current sensitive operations. Step-up should be bound to the action, resource, and a short lifetime. When an account is locked, a role is revoked, or signs of compromise appear, related sessions and refresh tokens must be handled according to policy.

### 4.4. Authentication does not replace authorization

A logged-in administrator must still be restricted to their assigned scope. Strong authentication does not legitimize access across all tenants or all resources.

## 5. Authorization by action and resource

Authorization must check the specific action on the specific resource.

### 5.1. Action-level policy

Policies should state which principal is permitted to perform which action. Avoid checking only a generic role such as `admin` and allowing every handler. Permissions such as `view-audit`, `export-data`, `rotate-key`, `grant-role`, and `delete-resource` should be separated.

### 5.2. Resource-level policy

Verify permissions on the requested object. Do not assume that knowing an ID or being able to guess an ID implies permission. For routes accepting a resource ID, the server must resolve the resource and verify the corresponding ownership, tenant, project, or scope.

### 5.3. Tenant boundary

Tenant context must come from a verified session/token or server-side mapping. Do not trust client-sent tenant IDs. If an operator holds cross-tenant permissions, those permissions must be explicitly represented in policy, scoped to the purpose, and audited.

### 5.4. Deny by default

If a policy is missing, the resource owner cannot be determined, or the authorization engine is unresponsive, privileged actions must fail safely by denying. Do not fall back to a broad default role.

### 5.5. Centralized and testable policy

Use a unified policy engine or authorization layer where appropriate. Avoid writing different role checks manually in each route. Policies need allow/deny tests, versioning, an owner, and auditing upon modification.

## 6. Vertical and horizontal privilege escalation

Two common escalation patterns in privileged routes.

### 6.1. Vertical privilege escalation

A low-privilege user calls a route or modifies a request to perform an action reserved for a higher role. For example, a regular user calls an endpoint to grant roles or modify MFA policy.

Mitigations:

- Check permissions per action on the server side.
- Do not rely on hidden buttons or menus in the frontend.
- Do not trust roles in request bodies or client-set headers.
- Enforce authorization at both handler and service boundaries.
- Test low-privilege roles against privileged routes.

### 6.2. Horizontal privilege escalation

A user with valid privileges accesses resources belonging to another user/tenant at the same role level. For example, a support operator for tenant A reads credential metadata for tenant B.

Mitigations:

- Verify object ownership and tenant scope.
- Use server-side query scoping.
- Check nested relations and bulk operations.
- Do not rely on UUIDs or hard-to-guess IDs.
- Test modifying IDs, tenant contexts, and parent resources.

### 6.3. Privilege chaining

A route may not be dangerous in isolation, but combining it with another route creates an escalation path. For example, an API key creation route combined with a role assignment route can create a new credential with broad permissions. Threat modeling must examine action chains and cumulative privileges.

## 7. Middleware order and route guards

Request processing order can determine whether authorization is enforced.

### 7.1. Recommended processing chain

~~~text
Request
  |
  v
TLS / trusted proxy handling
  |
  v
Route resolution + method validation
  |
  v
Authentication
  |
  v
CSRF validation (browser session)
  |
  v
Authorization
  |
  v
Input + resource validation
  |
  v
Privileged handler
  |
  v
Audit + response
~~~

Exact ordering depends on the framework, but the route must not execute before authentication and authorization. Auditing should also record denied requests at an appropriate level.

### 7.2. Fail-open middleware

Errors in middleware, policy lookups, or dependencies can cause a handler to be invoked without a valid permission decision. Inspect exception paths, timeouts, missing claims, and null principals. For privileged actions, policy failures must result in denial or a safe pending state.

### 7.3. Consistent route guards

Do not attach guards solely to parent routers if child routes, route aliases, or handlers registered outside the group can exist. Use automated checks to detect sensitive routes missing mandatory guards.

### 7.4. Authorization at the service layer

If the same service method is called from an HTTP route, job, or message consumer, critical policies should be protected at the service boundary or a shared layer. However, the service layer must still receive a trusted actor/context and must not bypass route-specific controls.

## 8. Route matching, HTTP methods, and bypasses

Frameworks and proxies may interpret routes differently. This discrepancy creates unintended bypass paths.

### 8.1. Path normalization

Check how the gateway and application handle:

- Case sensitivity.
- Double slashes or trailing slashes.
- URL encoding and percent-encoding.
- Dot segments and path traversal normalization.
- Unicode or equivalent characters.
- Prefix rewrites and base paths.
- Duplicate routes or route aliases.

The gateway and application should canonicalize paths consistently. Never let the gateway protect one path while the backend receives another equivalent path.

### 8.2. HTTP methods

Authorization must be tied to the method/action. A GET route should not inadvertently mutate state; HEAD, OPTIONS, PUT, PATCH, DELETE, and method overrides must be controlled. Disallow method override headers unless both the gateway and application enforce the corresponding policies.

### 8.3. Content negotiation and alternate handlers

The same path may dispatch to different handlers depending on content type, API version, or headers. Check every corresponding handler and ensure policies are identical or explicitly defined.

### 8.4. Route fallbacks

Fallback routes, wildcard routes, or static file handlers must not expose administrative endpoints. Do not place catch-all routes ahead of route guards.

## 9. API versions, legacy routes, and alternate paths

Old routes often remain active long after new functionality is released. If new policies apply only to new versions, attackers can use legacy routes.

### 9.1. Inventory every version

Inventory versioned URLs, unversioned URLs, internal aliases, beta routes, deprecated routes, and gateway-rewritten routes. Check whether routes remain reachable in production.

### 9.2. Policy parity

Older routes must enforce equivalent authorization or be disabled. Do not leave legacy endpoints with overly broad privileges because old clients have not migrated yet.

### 9.3. Deprecation and removal

Establish an owner, deadline, usage telemetry, and client migration plan. After disabling a route, verify the gateway, backend, and caches no longer serve that route.

### 9.4. Shadow endpoints

Debug, diagnostics, internal callbacks, or experimental endpoints may be unexpectedly exposed. Enable them only in required environments, authenticate them explicitly, and include no bypass flags toggleable via requests.

## 10. Browser sessions, cookies, and CSRF

Privileged routes invoked from browsers using cookie sessions can be exploited via Cross-Site Request Forgery (CSRF) because browsers automatically attach cookies.

### 10.1. CSRF protection

- Use anti-CSRF tokens for state-changing requests.
- Validate `Origin`/`Referer` per policy where appropriate.
- Use `Secure`, `HttpOnly`, and appropriate `SameSite` cookies.
- Do not use GET for state-changing actions.
- Do not rely on CORS as a CSRF defense.
- Apply step-up authentication for sensitive actions.

### 10.2. SameSite is not the sole control

`SameSite` can mitigate certain cross-site requests but does not replace CSRF tokens and server-side checks. Evaluate subdomains, browser behavior, and SSO flows.

### 10.3. Confirmation and intent binding

For deletions or permission grants, confirmation flows should bind to the specific action, target, and parameters. A confirmation page can be tricked into submitting if CSRF protection or request context is missing.

## 11. CORS, browser origins, and trusted proxies

CORS governs whether browser JavaScript can read cross-origin responses under certain conditions. It does not replace authentication or authorization and does not prevent cross-site requests from being sent.

### 11.1. CORS policy

- Allowlist necessary origins.
- Do not reflect arbitrary `Origin` values.
- Do not use wildcards alongside credentialed requests.
- Restrict methods and headers.
- Handle preflight requests consistently.
- Do not treat CORS denials as authorization denials.

### 11.2. Origin and Host validation

For sensitive routes, verify host/origin per architecture and protect against host header injection or incorrect URL generation. Do not trust forwarded hosts from unauthenticated proxies.

### 11.3. Trusted proxy headers

Accept forwarded identity, client IP, or scheme only from verified proxies. Proxies must strip client-sent headers and re-set them. If the backend is directly reachable, forged headers can bypass IP-based policies or audit attribution.

## 12. Service-to-service privileged routes

Internal routes still require authentication and authorization. An "internal network" does not prove a service caller is trustworthy.

### 12.1. Workload identity

Use distinct identities for each service, workload, or environment. Prefer mTLS or token federation suited to the architecture. Verify issuer, audience, subject, and trust conditions.

### 12.2. Service authorization

Service A being permitted to call Service B's API does not mean it may execute all of B's actions. B must check the service principal, action, and resource scope. Do not trust service names in client-supplied headers.

### 12.3. Confused deputy

If a service holds broad privileges on behalf of callers, it must preserve caller context and verify delegated permissions. Do not allow callers to use the service identity to access resources beyond the caller's permissions.

### 12.4. Network segmentation

Restrict administrative routes by network and workload identity. Network controls are an additional layer; they do not replace application-level authorization.

## 13. Delegation, impersonation, and support access

Some systems allow support agents or administrators to act on behalf of another user. This is a high-privilege capability.

### 13.1. Delegation scope

- Define who can delegate and for what purpose.
- Restrict tenant, user, action, and duration.
- Disallow self-escalation via delegation.
- Distinguish view-as from act-as.
- Require approval or a ticket for sensitive operations.
- Clearly display both the original identity and the impersonated identity.

### 13.2. Impersonation auditing

Audits must record the original operator, impersonated subject, action, resource, reason, and session/job ID. Do not record actions as if the end user performed them directly.

### 13.3. Never issue user credentials

Impersonation should use a controlled delegated context without reading or exposing the user's password, refresh token, or private key.

## 14. Input binding and mass assignment

A privileged route can be abused if the request body is bound directly into domain models containing internal fields.

### 14.1. Field allowlisting

Create dedicated request DTOs/commands for actions. Accept only required fields. Fields such as `role`, `owner`, `tenant`, `approved`, `isAdmin`, `securityLevel`, or `credentialState` must not be modifiable unless the caller holds specific permissions.

### 14.2. Server-owned fields

The server determines actor, tenant context, approval status, timestamps, and resource owner. Never take these values from arbitrary request bodies or headers.

### 14.3. Transition validation

Do not validate only data types. Validate legal state transitions—for example, a locked account cannot re-enable itself through a profile route; a revoked credential cannot be reactivated through a standard update.

### 14.4. Nested objects and bulk updates

Nested relations or bulk payloads can embed sensitive fields deeply inside. Validate each object and each target rather than checking only top-level schemas.

## 15. Privileged actions, approvals, and step-up

Some actions require controls beyond standard roles.

### 15.1. When is step-up needed?

Consider requiring re-authentication or step-up for:

- Granting administrator or security roles.
- Creating or exporting credentials.
- Modifying MFA/identity providers.
- Deleting data or backups.
- Changing trust roots, signing keys, or policies.
- Opening broad network access.
- Impersonating users or performing cross-tenant actions.

### 15.2. Approval binding

Approvals must be bound to the actor, action, resource, parameters, environment, and expiration. If the request changes after approval, the approval is no longer valid.

### 15.3. Separation of duties

Requesters should not self-approve high-impact actions. Separate request, approve, and execute roles where appropriate. Audits must record all steps.

### 15.4. Break-glass

Emergency routes require dedicated identities, MFA, expiration, narrow scope, alerting, and post-review. Never allow break-glass paths to bypass auditing or become routine operational routes.

## 16. Rate limiting, abuse, and availability

Privileged routes can be abused to mass-lock accounts, generate credentials, export data, or trigger heavy jobs.

### 16.1. Rate and concurrency

Limit by principal, action, resource, tenant, and environment. Do not rely solely on IP because multiple operators may share a gateway or attackers may distribute sources.

### 16.2. Action-specific quotas

Set dedicated quotas for exports, role changes, key rotations, password resets, account locks, purges, and bulk operations. Sensitive actions may require low quotas or approval.

### 16.3. Idempotency

For side-effecting actions, support idempotency keys or request IDs. Retries must not create duplicate credentials, jobs, or repeated mutations.

### 16.4. Abuse detection

Monitor for off-baseline actions, unusually many targets, consecutive role escalations, export spikes, and access from unfamiliar networks/devices. Combine rate limiting with alerting and investigation procedures.

## 17. Error handling and information disclosure

Error responses from privileged routes should not disclose information helping attackers enumerate roles, resources, or topology.

### 17.1. Error contract

- Return stable error codes and appropriate messages.
- Never return stack traces, raw SQL, commands, or secrets.
- Do not reveal whether a resource exists if the caller is unauthorized to know.
- Provide a correlation ID for support lookup.
- Distinguish validation, authentication, authorization, conflict, and server errors.

### 17.2. Enumeration

Differences in status, body, or timing can reveal whether a user, tenant, key, or resource exists. Apply a response policy aligned with sensitivity. Do not obscure errors to the point of losing operability; internal logs should retain sufficient detail with access controls and redaction.

### 17.3. Fail closed

If authorization, approval, or the identity provider is unavailable, privileged actions must be denied or placed in a safe pending state. Never allow an action because a policy lookup timed out.

## 18. Auditing, monitoring, and alerting

Privileged routes require auditing traceable from caller to actual action.

### 18.1. Audit fields

- Actor/principal and authentication context.
- Role, scope, and policy decision.
- Method, route, API version, and action.
- Resource ID, tenant, and environment.
- Request/correlation ID.
- Approval, ticket, or incident reference.
- Redacted/canonicalized parameters.
- Timestamp, outcome, and error category.
- Downstream service identity or job ID.

### 18.2. Protecting the audit trail

Separate log writing permissions from log modification/deletion permissions. Use centralized or tamper-resistant storage where appropriate. Protect retention, integrity, time synchronization, and access control. Never log tokens, passwords, or private keys.

### 18.3. Alerting indicators

- Regular users calling privileged routes.
- Role or permission changes outside change windows.
- One principal accessing multiple tenants.
- Repeated denied access attempts to sensitive routes.
- Unusual token audience/issuer.
- Break-glass or impersonation outside recorded incidents.
- Admin routes called from public networks or direct backend paths.
- Audit pipeline disruptions.
- One request generating multiple side effects or large exports.

### 18.4. Correlation

Link API requests with approvals, jobs, downstream audit events, and resource changes. This makes it possible to determine who made the request, which policy permitted it, and which service identity executed it.

## 19. Scoped testing of privileged routes

Testing must define routes, methods, API versions, roles, tenants, resources, and environments. Use test accounts/resources; never perform destructive actions or access production data outside the approved scope.

| Category | Case to verify | Expected result |
|---|---|---|
| Authentication | Missing/invalid token | Denied |
| Token | Wrong issuer/audience/expiry | Denied |
| Vertical access | Low-privilege user invokes privileged action | Denied |
| Horizontal access | User swaps resource ID to another owner | Denied |
| Tenant boundary | Swapping tenant context | No cross-tenant access |
| Action scope | Read-only role invokes write/export | Denied |
| Route alias | Calling via alias or old API version | Equivalent policy or route disabled |
| Method | Using method override or another method | No authorization bypass |
| Middleware | Policy service timeout/exception | Fail closed |
| Path normalization | Encoded path, slash, or case variation | No route guard bypass |
| CSRF | Browser session sends cross-site state-changing request | Blocked |
| CORS | Disallowed origin | Not granted read access; auth still mandatory |
| Proxy header | Spoofing forwarded identity/IP | Ignored or denied |
| Mass assignment | Sending role/owner/tenant fields outside schema | Rejected or stripped |
| Delegation | Impersonating outside scope/expiry | Denied and audited |
| Approval | Modifying target/parameters after approval | Approval invalidated |
| Rate limit | Repeating sensitive actions | Throttling/quotas activate |
| Idempotency | Retrying identical request | No duplicate side effects |
| Audit | Privileged action succeeds/fails | Actor, scope, action, and result recorded |
| Error | Out-of-scope resource or handler error | No internal data leaked |
| Network | Direct access bypassing gateway | Blocked |

### 19.1. Role/action matrix

Build a test matrix per route:

| Principal | Read | Update | Grant role | Export | Delete |
|---|---:|---:|---:|---:|---:|
| Anonymous | Deny | Deny | Deny | Deny | Deny |
| Regular user | Own scope | Own fields | Deny | Own data if permitted | Deny |
| Tenant operator | Tenant scope | Tenant scope | Per policy | Tenant scope/approval | Per policy |
| Security admin | Per duty | Per duty | Per duty | Approval if sensitive | Dual control if needed |
| Automation | Job scope | Job scope | Only if granted | Job scope | Explicit allowlist |

The matrix must reflect actual policy; never assume every security admin or automation principal is permitted every action.

### 19.2. Testing after changes

Re-evaluate when:

- Adding routes, methods, resolvers, or API versions.
- Changing routers, gateways, reverse proxies, or middleware order.
- Changing identity providers, token claims, or session policies.
- Changing RBAC/ABAC, role mappings, or tenant models.
- Adding support impersonation or delegation.
- Changing privileged actions, approvals, or break-glass flows.
- Changing request DTOs, resource selectors, or bulk endpoints.
- Changing auditing, rate limits, network exposure, or policy engines.

Each finding must record route, method, principal, action, resource, tenant, policy, evidence, and retest results.

## 20. Example: route granting administrative privileges to a tenant member

A SaaS application has a route allowing a tenant owner to grant roles to members. The route accepts a member ID and a new role.

### 20.1. Risky design

- The server only checks that the caller is logged in.
- The request body can supply any tenant ID, member ID, and role.
- Model binding directly updates the `role` field.
- Does not verify that the caller is an owner of that tenant.
- Does not restrict which roles can be granted.
- Legacy routes use different middleware.
- No auditing or approval for sensitive roles.

An attacker can modify tenant/member IDs, grant roles higher than their own permissions, or invoke a legacy route to bypass policy.

### 20.2. Safer design

- Authenticate the caller and require step-up for privileged roles.
- Derive tenant context from the verified identity.
- Resolve the member within the tenant on the server side.
- Verify the caller holds `grant-role` permission on that member.
- Allowlist roles the caller is permitted to grant; disallow self-granting higher roles.
- Use a command DTO accepting only valid member IDs and roles.
- Validate state transitions and separation of duties.
- Disable legacy routes or apply equivalent policies.
- Audit actor, tenant, member, old/new role, approval, and outcome.
- Alert when sensitive roles are granted or repeated denials occur.

### 20.3. Reference flow

~~~text
Authenticated tenant owner
          |
          v
Step-up authentication
          |
          v
Resolve tenant from trusted identity
          |
          v
Resolve member within tenant
          |
          v
Authorize grant-role action
          |
          v
Validate allowed role transition
          |
          v
Approval if privileged role
          |
          v
Update membership + audit
~~~

### 20.4. Layered controls

| Layer | Controls |
|---|---|
| Identity | SSO, MFA, and session assurance |
| Route | Method/path canonicalization and middleware guard |
| Authorization | Action, resource, tenant, and role ceiling |
| Input | DTO allowlist and server-owned context |
| Workflow | Step-up, approval, and separation |
| Service | Recheck policy and atomic state transitions |
| Operations | Auditing, alerting, rate limiting, and incident response |

## 21. Common mistakes

- **Hiding routes only in the frontend:** attackers can still call endpoints directly.
- **Checking login only:** authenticated does not mean authorized.
- **Relying on `/admin` naming:** routes with administrative names can still lack policies.
- **Checking only generic roles:** ignores action and resource scope.
- **Trusting client-supplied resource IDs or tenant IDs:** can lead to horizontal escalation.
- **Using overly broad service identities:** turns the route into a confused deputy.
- **Fail-open middleware:** policy service errors allow the handler to run anyway.
- **Protecting only new API versions:** legacy routes become bypass paths.
- **Allowing GET to mutate state:** increases CSRF and cache side-effect risks.
- **Treating CORS as authorization:** CORS does not decide business permissions.
- **Trusting forwarded headers:** clients can spoof identity/IP if proxies do not sanitize them.
- **Binding domain models directly:** mass assignment can alter roles or owners.
- **Approvals without parameter binding:** targets can be swapped after approval.
- **Not auditing reads/exports:** misses data exfiltration activity.
- **Missing rate limits:** a single route can lock users or mass-export data.
- **Not testing alternate routes:** aliases, method overrides, or path normalization can bypass guards.

## 22. Privileged route review checklist

- [ ] Privileged routes are inventoried by method, path, action, version, and owner.
- [ ] Routes are classified by impact level and data type.
- [ ] Authentication verifies identity, issuer, audience, expiry, and session state.
- [ ] MFA/step-up is applied to high-impact actions.
- [ ] Authorization checks the specific action and resource.
- [ ] Tenant/environment context is derived from trusted server-side sources.
- [ ] Vertical and horizontal privilege escalation are tested.
- [ ] Service-to-service routes verify workload identity and delegated scope.
- [ ] Middleware runs in a safe order and fails closed.
- [ ] Route matching, path normalization, and HTTP methods create no bypasses.
- [ ] Legacy/API versions/aliases enforce equivalent policies or are disabled.
- [ ] Browser sessions have CSRF protection for state-changing actions.
- [ ] CORS is not used in place of authentication/authorization.
- [ ] Trusted proxy headers are sanitized and accepted only from trusted proxies.
- [ ] Request DTO allowlists, server-owned fields, and state transitions are controlled.
- [ ] Delegation/impersonation has scope, expiry, and auditing.
- [ ] Privileged actions have step-up, approval, or dual control where needed.
- [ ] Break-glass has a dedicated identity, expiry, alerting, and post-review.
- [ ] Rate limits, quotas, and idempotency are configured.
- [ ] Error responses do not leak secrets, stack traces, or sensitive resources.
- [ ] Audits record actor, action, resource, tenant, approval, and outcome.
- [ ] Audit logs have integrity, retention, and separate access controls.
- [ ] Alerts exist for escalation, cross-tenant access, exports, and policy drift.
- [ ] Runbooks exist to revoke sessions/tokens, disable routes, and investigate incidents.
- [ ] Testing is conducted within approved scope and after changes.

## Conclusion

Privileged routes are access paths capable of changing permissions, data, or system state with high impact. Protecting them requires strong authentication, authorization by action and resource, tenant isolation, middleware controls, and eliminating bypasses via aliases, methods, or legacy API versions. Service identities, delegation, approvals, and break-glass mechanisms must have clear scopes and expirations. Auditing, rate limiting, error handling, and testing against a role/action matrix help detect misconfigured permissions or unauthorized route usage. When every request is bound to a specific principal, action, resource, and policy decision, organizations can reduce privilege escalation risk and limit control-plane blast radius.
