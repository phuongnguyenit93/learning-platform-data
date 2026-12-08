# Testing Broken Function Authorization

## 1. Objective of Testing

Broken Function Level Authorization (BFLA) occurs when a principal can invoke a function they are not permitted to use. For example, a regular user calls an administrative endpoint, a partner calls an internal function, or a service granted only read access invokes a delete operation.

This vulnerability commonly arises when the system:

- Only checks that a user is authenticated without checking function permissions.
- Relies on hiding buttons or menus in the UI.
- Protects one HTTP method while omitting another method on the same route.
- Applies role checks on some controllers while forgetting new or legacy endpoints.
- Has admin routes, exports, bulk operations, or internal APIs excluded from the permission matrix.
- Relies on gateway policies while the underlying service leaves direct invocation paths open.
- Grants service accounts or partners broader permissions than required.
- Checks permissions on the initial request without re-verifying them during asynchronous job execution.

The testing objective is to prove each function can only be invoked by principals holding appropriate permissions, across the right API surfaces and in the right context. Testing must prove both sides: authorized principals can execute valid functions, while unauthorized principals are denied and cause no side effects.

In the OWASP API Security Top 10 2023, Broken Function Level Authorization is ranked as API5. It is an authorization flaw at the function level. Distinguish it from Broken Object Level Authorization (BOLA), where the caller is permitted to invoke the function yet accesses an object they do not own. A single request can suffer from both flaws simultaneously, so test suites should evaluate both dimensions independently.

## 2. Distinguishing Authentication, Function Authorization, and Object Authorization

Three questions must be tested separately:

| Layer | Question | Example |
|---|---|---|
| Authentication | Who is calling? | Token identifies user Alice |
| Function authorization | Is the principal allowed to invoke this action? | Alice holds `users:read` permission but not `users:delete` |
| Object authorization | Is the principal allowed to perform the action on this object? | Alice may view users in tenant A but may not edit users in tenant B |

A valid token only proves a user or client identity under the authentication mechanism. It does not automatically authorize invoking every endpoint.

For example:

- `GET /api/users` may require `users:read`.
- `POST /api/users` may require `users:create`.
- `DELETE /api/users/{id}` may require `users:delete`.
- `POST /api/admin/users/{id}/disable` may require `users:admin:disable`.

Do not infer permissions solely from a user holding a `USER` or `ADMIN` role or being logged in. Roles must map to concrete permissions, and policies must be enforced on the server.

## 3. Defining Test Scope and Safety Rules

Before testing, confirm:

- Hosts, environments, API versions, and services within authorized scope.
- Provisioned test principals/accounts and roles.
- Whether endpoints can create real data, send emails, issue refunds, lock accounts, or call external systems.
- Request rate limits and test volume limits.
- Fixture creation, cleanup, and side-effect monitoring procedures.
- Which endpoints are admin/internal and require isolated environment testing.
- Whether direct upstream or broker testing is permitted, or only testing through the gateway.

Prefer staging or a test tenant with synthetic data. Do not test destructive functions on production without a dedicated plan and explicit approval. For functions sending emails, processing payments, deleting data, or emitting events, use sandboxes/fake providers and verify no unintended side effects occur.

Test results must clearly record timestamp, environment, route, principal, permission set, and request ID. Do not store access tokens, passwords, API keys, or real personal data in test reports.

## 4. Building a Function Inventory Before Testing

Comprehensive testing is impossible with only a list of URLs. Build a catalog of functions/actions the API executes:

| Field | Content |
|---|---|
| Service and API version | Owning service and exposed version |
| Operation ID | Stable identifier in the contract |
| Method and route | HTTP method + path template |
| Function/action | Business meaning, not just URL name |
| Required permission | Permission needed to invoke the function |
| Allowed principal | User, admin, partner, service account, or system |
| Exposure | Public, partner, internal, admin |
| Object/tenant scope | Data scope applied after function authorization |
| Side effect | Read, write, delete, export, payment, event, or job |
| Owner | Accountable team and approver |
| Lifecycle | Active, deprecated, retired |

Example inventory:

| Operation | Method/Path | Permission | Allowed Principals |
|---|---|---|---|
| listUsers | GET /api/users | users:read | Support, Admin |
| createUser | POST /api/users | users:create | Admin |
| disableUser | POST /api/users/{id}/disable | users:disable | Admin, SecurityOperator |
| exportUsers | POST /api/users/export | users:export | ComplianceAdmin |
| viewAudit | GET /api/audit | audit:read | Auditor, SecurityAdmin |
| rotateClientSecret | POST /api/clients/{id}/rotate-secret | clients:secret:rotate | SecurityAdmin |

The inventory must be gathered from contracts, gateway routes, source/runtime mappings, and business owners. Relying solely on OpenAPI risks missing undocumented routes; relying solely on the UI risks missing functions clients can invoke directly.

## 5. Building a Testable Permission Model

Permissions should clearly describe actions on resources:

~~~text
users:read
users:create
users:update
users:disable
users:delete
users:export
audit:read
clients:secret:rotate
payments:refund
roles:assign
~~~

A role is a set of permissions assigned to a principal. For example:

| Role | Typical Permissions |
|---|---|
| Viewer | `users:read` |
| Support | `users:read`, `tickets:read`, `tickets:update` |
| Admin | `users:read`, `users:create`, `users:update`, `users:disable` |
| ComplianceAdmin | `users:read`, `users:export`, `audit:read` |
| SecurityAdmin | `audit:read`, `clients:secret:rotate`, `roles:assign` |
| ServiceAccount | Only permissions dedicated to that workload |

Do not treat role names as free-form strings across multiple places while assuming identical semantics. Maintain a single policy registry or authoritative source of permission definitions. Tests must verify the role-to-permission mapping and confirm that mapping is enforced at the API.

For ABAC, permissions also depend on attributes such as tenant, environment, resource classification, approval state, or time. In such cases, test cases must fix attributes so policy decisions are reproducible.

## 6. Principal and Function Matrix

This matrix underpins negative testing:

| Principal | Read | Create | Update | Disable/Delete | Export | Admin/Secret |
|---|---:|---:|---:|---:|---:|---:|
| Anonymous | Deny | Deny | Deny | Deny | Deny | Deny |
| BasicUser | Per policy | Deny | Self only if permitted | Deny | Deny | Deny |
| Support | Limited allow | Deny | Limited ticket/profile | Deny | Deny | Deny |
| Admin | Allow | Allow | Allow | Per policy | Not by default | Not by default |
| ComplianceAdmin | Scoped allow | Deny | Deny | Deny | Allow | Audit read |
| SecurityAdmin | Per policy | Per policy | Per policy | Per policy | Per policy | Controlled allow |
| ServiceAccount A | Service functions only | Granted actions only | Granted actions only | Deny by default | Deny by default | Deny by default |

Cells marked "per policy" must be replaced with concrete permissions before testing. Never use an ambiguous matrix as a pass/fail criterion.

For each principal-function pair, define expected allow/deny. Test at minimum:

1. Principal lacking the permission.
2. Principal holding the exact permission.
3. Principal holding a similar but insufficient permission, e.g., `users:read` must not substitute for `users:delete`.
4. Authenticated principal with a different role.
5. Service account of another service.
6. Token missing the scope or carrying the wrong audience.

## 7. Creating Test Principals with Varying Privileges

Prepare dedicated test accounts/credentials:

- Anonymous: no credentials.
- Basic user: standard user permissions only.
- Support: limited support permissions.
- Admin: administrative privileges scoped to the test fixture.
- Compliance/Auditor: approved read or export permissions only.
- Service account A/B: representing two distinct workloads.
- Partner client: only permissions specified in the integration contract.
- Revoked/expired principal: expired or revoked credentials.

Do not use a single admin token for all tests and merely swap a role header. Credentials must be issued by a test identity provider or trusted test fixture. If tests self-sign JWTs, test keys must only be used in test environments and verifiers must execute the exact same code path as production.

Record synthetic principal IDs, roles, permissions, tenant fixtures, and credential status. Make tests independent so a role-granting test does not pollute subsequent tests.

## 8. Testing Admin Function Access with Regular Principals

This is the core negative test for BFLA:

1. Authenticate as `BasicUser` or `Support`.
2. Call the inventoried admin endpoint directly.
3. Exercise all HTTP methods supported by the route.
4. Observe status, body, and headers.
5. Verify the database, queues, audit records, and downstreams show no unauthorized side effects.
6. Repeat as `Admin` to prove the test endpoint works and policy permits the rightful principal.

Example:

~~~http
POST /api/admin/users/42/disable HTTP/1.1
Authorization: Bearer <basic-user-test-token>
Content-Type: application/json
~~~

The expected result is rejection per contract, typically `403`, or `404` if the system enforces a function/resource concealment policy. More importantly, user 42 must not be disabled, no job may be created, and no business event may be published.

Do not test only endpoints containing "admin" in the path. Privileged functions may reside at ordinary routes such as `POST /api/users/{id}/reset-password` or `PATCH /api/settings`.

## 9. Testing Each HTTP Method on the Same Route

A single route can expose multiple methods with distinct permissions:

~~~text
GET    /api/users/{id}       -> users:read
PATCH  /api/users/{id}       -> users:update
DELETE /api/users/{id}       -> users:delete
POST   /api/users/{id}/reset -> users:password:reset
~~~

Test each method independently. Do not assume protecting `GET` means `PATCH`/`DELETE` are protected. Nor should you assume undocumented methods are automatically rejected if the framework or proxy falls back across routes.

Scenarios to test:

- Permitted method without required permission.
- Privileged method invoked by a regular principal.
- Undocumented methods.
- `HEAD`/`OPTIONS` and CORS preflight per policy.
- Method override via headers/query parameters if supported by the stack.
- `Content-Type` or route rewrites causing requests to hit a different handler.

Verify unsupported methods cause no side effects. `405` is a common response when a path exists but the method is disallowed; `404` may be used per contract to conceal routes. Never judge solely by status if the body or state reveals the handler still executed.

## 10. Testing Aliases, Route Variants, and Route Precedence

A single function may be exposed over multiple routes:

- `/admin/users` and `/api/users/admin`.
- `/v1/users/{id}/disable` and `/v2/users/{id}/status`.
- Legacy routes, aliases, or compatibility endpoints.
- Internal routes via ingress/service mesh.
- Routes with trailing slashes, case variations, or percent-encoded paths.

Locate all paths reaching the same function and verify equivalent policies. If a legacy alias lacks an authorization annotation or gateway rule, attackers can bypass the newer route.

Check:

- Do static paths and parameterized paths collide?
- Do trailing slashes/case/percent encoding map to a different handler?
- Do route rewrites strip prefixes or change methods?
- Do the gateway and application canonicalize paths identically?
- Are deprecated/legacy routes still callable?

Do not fuzz production arbitrarily. Use staging, route inventories, and rate-limited requests to verify identified variants.

## 11. Testing Permissions on Functions Hidden from the UI

Hiding menus or buttons in the UI is not an authorization control. Clients can invoke APIs via `curl`, Postman, scripts, mobile proxies, or modified JavaScript.

Test:

1. Capture a valid request from the browser/app using a regular principal.
2. Call the hidden function endpoint directly.
3. Try modifying method, path, and body to trigger actions.
4. Invoke the endpoint from a non-UI client.
5. Verify the server denies the request and produces no side effects.

Commonly overlooked functions include:

- User/role administration.
- Bulk data exports/downloads.
- Impersonate or switch account.
- Password resets, session revocation, secret rotation.
- Approve/reject/refund/close transactions.
- Restore/archive/delete.
- Feature flag or configuration management.
- Audit logs and security reports.

The UI may continue hiding functions to improve UX, but permissions must be enforced server-side for every request.

## 12. Testing Bulk Operations and Exports

Bulk endpoints often carry broader privileges than single-item endpoints:

~~~http
POST /api/users/bulk-disable
POST /api/reports/export
POST /api/payments/bulk-refund
~~~

Do not infer bulk permissions from single-object permissions. Exports can expose large datasets; bulk disable can impact many accounts; bulk refunds can create major financial side effects.

Test:

- Principal with `users:read` but without `users:export`.
- Principal with narrowly scoped `users:disable` but without bulk-disable permission.
- Requests containing an ID list extending beyond permitted scope.
- A single unauthorized element inside a batch.
- Large batches or batches spanning multiple tenants.
- Retries of the same request or job.

Clarify all-or-nothing vs. partial-success semantics. If partial, the response must indicate which items were denied without leaking out-of-scope objects; denied items must remain unchanged. If all-or-nothing, no items may commit when authorization fails for any item.

## 13. Testing Business State-Transition Functions

A function may require both permission and a prior state:

~~~text
Draft -> Submitted -> Approved -> Paid
                  \-> Rejected
~~~

For example, a user may be permitted to create requests but not approve them. An approver may approve requests yet must not self-approve their own request when separation-of-duties policy applies.

Test:

- Regular principal calling approve/reject.
- Approver calling the function on an out-of-scope object.
- Request creator attempting self-approval.
- Approver invoking the action in an invalid state.
- Principal whose role was revoked while an old token/session remains active.
- Two concurrent requests executing the same action.

Authorization must be evaluated at transition execution time, not only when rendering buttons or creating drafts. For sensitive approvals, also test rules by amount, tenant, risk tier, and delegated authority.

## 14. Testing Functions in GraphQL, RPC, and WebSocket

Functions are not always REST endpoints:

| API Type | What to Test |
|---|---|
| GraphQL | Query fields, mutations, nested resolvers, batching/aliases, and introspection per policy |
| gRPC | Service/method authorization, metadata, and interceptors |
| WebSocket | Handshake authentication and per-message/action authorization |
| JSON-RPC | Method names, parameters, and per-method permissions |
| Webhook receiver | Sender identity, signatures, and authority to trigger actions |

For GraphQL, do not merely protect the `/graphql` route. An endpoint may allow all requests to that single path while mutation resolvers require different permissions from query fields. Test each resolver/action directly, including calls via nested fields or aliases.

For WebSockets, permissions checked at handshake do not automatically authorize every subsequent message. Check session expiry/revocation, subscription scopes, and every state-changing action.

For gRPC, test every method in the service definition and interceptors—not just a single representative gateway route.

## 15. Testing Asynchronous Functions and Background Jobs

A request may enqueue a job for later worker execution:

~~~text
HTTP request
   |
   v
Authenticate + authorize command
   |
   v
Create job/outbox record
   |
   v
Queue
   |
   v
Worker executes privileged action
~~~

If authorization is checked only at job submission while jobs can be modified, replayed, or executed after permissions are revoked, establish clear policy:

- Are permissions evaluated at submission, execution, or both?
- Does the job carry the verified actor, tenant, requested action, and authorization context?
- Does the worker maintain a job-type allowlist and dedicated queues?
- Can the client choose the job type or queue arbitrarily?
- Can job IDs be guessed to trigger other functions?
- Does the job verify object/tenant/state before side effects?
- How are pending jobs handled when permissions are revoked?

Test a regular user submitting an admin job, tampering with job payloads, replaying jobs, calling job-execution endpoints directly, and accessing another tenant's jobs. Verify workers perform no unauthorized actions and audit logs retain both the initiating actor and executing workload.

## 16. Testing Internal Endpoints and Gateway Bypass Paths

Endpoints labeled internal can still be reached by other workloads, SSRF, compromised pods, or misconfigured networks.

Test within authorized environments:

- Calling upstream directly while bypassing the gateway.
- Calling via ingress/service mesh using a different service account.
- Calling admin/debug/actuator endpoints.
- Using credentials from an unrelated service.
- Probing internal routes absent from public API specs.

Expected behavior is that network policies and service authentication restrict callers while the application still enforces function authorization. Do not rely on private IPs or gateway-injected headers as sole proof that a caller is authorized.

## 17. Testing Principals and Credentials with Varying Scopes

A client may be authenticated yet hold insufficient scope. Test these cases:

- Valid token with right issuer/audience but missing required permission.
- Token with `users:read` scope calling `users:delete`.
- Token intended for service A calling service B's API.
- Expired, revoked tokens, or logged-out sessions.
- Partner API key invoking an admin-only function.
- Service account with publish/read rights attempting to call an admin function.
- Token holding stale roles after role revocation.

Do not test roles alone. Verify actual permissions resolved from tokens, databases, policy engines, or identity providers. If the system caches permissions, test propagation delay upon revocation against acceptable bounds.

## 18. Testing with Java and Spring Security

Request-level integration tests can traverse the security filter chain to verify actual endpoints:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class AdminFunctionAuthorizationTest {

    @Autowired
    MockMvc mvc;

    @Test
    void basicUserCannotDisableAnotherUser() throws Exception {
        mvc.perform(post("/api/admin/users/{id}/disable", 42)
                .with(user("basic-user")
                    .authorities(new SimpleGrantedAuthority("users:read")))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"reason\":\"test\"}"))
            .andExpect(status().isForbidden());

        // Also verify database/jobs/events were not modified.
    }

    @Test
    void adminWithPermissionCanDisableUser() throws Exception {
        mvc.perform(post("/api/admin/users/{id}/disable", 42)
                .with(user("admin")
                    .authorities(new SimpleGrantedAuthority("users:disable")))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"reason\":\"approved test\"}"))
            .andExpect(status().isNoContent());
    }
}
~~~

This is a structural example; imports, fixtures, and status codes must match the real API. If production uses JWT/OAuth2, include integration tests with `JwtDecoder`/test issuers to verify scope mapping and the real filter chain.

### 18.1 Testing Method-Level Authorization

Service methods can be protected by permissions:

~~~java
@PreAuthorize("hasAuthority('users:disable')")
public void disableUser(UserId id, DisableReason reason) {
    // Load object within tenant scope and verify object policy.
}
~~~

Verify method security is enabled in the application context and tests invoke through the Spring proxy. Direct instance calls or self-invocation can bypass proxy-based method security, producing misleading test results.

### 18.2 Testing Request Matchers and Method Security Together

Request matchers in `SecurityFilterChain` can block routes before controllers; method security can guard service functions. Both require tests:

- Anonymous requests blocked at the filter chain.
- Authenticated principals lacking required authorities blocked.
- Principals with sufficient authorities pass function checks.
- Object/tenant policies still deny out-of-scope access.

Do not rely exclusively on `@WithMockUser` or test request post-processors to conclude JWT verification works. Those helpers typically construct an `Authentication` directly, bypassing token parsing, signatures, issuers, and audiences. Test authentication separately through the actual filter/`JwtDecoder`.

## 19. Verifying Side Effects When Authorization Is Denied

A `403` response is insufficient proof that a request is safe. Code may execute partial actions before discovering insufficient permissions.

For every negative test, verify:

- Database rows and aggregate state remain unchanged.
- No new export files or object storage artifacts are created.
- No jobs, outbox rows, or events are created.
- No emails, webhooks, payments, or downstream calls occur.
- No unintended cache invalidations or permission updates take place.
- Audit logs record the deny decision without logging secrets.

For multi-step operations, place assertions both immediately after the request and after workers/jobs complete or test timeouts elapse. Use fake clocks, fake brokers, or test containers where appropriate to observe side effects accurately.

## 20. Status Codes and Responses Are Not the Only Evidence

Typically:

- `401`: missing or invalid credentials.
- `403`: authenticated but lacking permission.
- `404`: may be used per policy to conceal functions/resources.
- `405`: unsupported HTTP method for the route.

Contracts may choose different status codes to conceal resources or standardize errors. Therefore, tests must verify all of:

1. Status and error codes.
2. Response body/headers do not disclose internal policies.
3. Handler/side effects did not execute.
4. Audit decisions accurately record principal and permissions.

Do not accept `200` responses containing authorization errors in the body. Do not treat redirects to login as passing if the endpoint can still execute side effects before redirecting.

## 21. Automating Tests from the API Inventory

A test matrix can be generated from an operation registry:

~~~text
for each operation:
    required_permissions = policy(operation)
    for each test_principal:
        expected = permission_model(
            test_principal,
            operation,
            fixed_attributes
        )
        response = invoke(operation, test_principal)
        assert response matches expected
        assert side_effects match expected
~~~

The test generator needs:

- Method/path/operation ID.
- Required permissions.
- Principal fixtures and permission sets.
- Tenant/object attributes.
- Valid request fixtures.
- Observable side effects.
- Expected status/error codes.

Do not automatically infer permissions from endpoint names or tags and treat that as authoritative. A policy registry or owner review must supply expected decisions.

## 22. Coverage and Completion Criteria

Measure coverage by function and permission, not merely line coverage:

| Coverage | Question |
|---|---|
| Endpoint coverage | Have all routes/operations been tested? |
| Method coverage | Have all exposed HTTP methods been checked? |
| Function coverage | Do all sensitive business actions have negative tests? |
| Principal coverage | Are anonymous, user, admin, partner, and service account represented? |
| Permission coverage | Have exact, missing, and near-match permissions been tested? |
| Alternate path coverage | Have aliases, legacy routes, internal paths, GraphQL/RPC, and async paths been checked? |
| Side-effect coverage | Do negative requests prove no mutations occurred? |
| Lifecycle coverage | Have revoked/expired roles and legacy versions been tested? |

Useful metrics:

- Percentage of functions with assigned owners and required permissions.
- Percentage of operations with both allow and deny tests.
- Count of routes lacking permission mappings.
- Count of admin/internal functions lacking negative tests.
- Count of tests proving no side effects occurred.
- Count of authorization regressions caught in CI.

High line coverage does not guarantee function authorization is protected. A controller may reach 100% coverage without ever being invoked by an unauthorized principal.

## 23. Common Testing Mistakes

1. **Testing only the UI:** overlooks direct API invocation.
2. **Testing only anonymous requests:** fails to catch authenticated users lacking permissions.
3. **Testing only the Admin role:** lacks negative matrices for regular roles and service accounts.
4. **Testing only one method:** misses `DELETE`/`PATCH`/`POST` on the same route.
5. **Testing only new routes:** misses aliases, legacy routes, and internal paths.
6. **Asserting only 403:** omits checking databases, jobs, events, or downstream side effects.
7. **Over-mocking security:** bypasses filter chains, JWT mapping, or method proxies.
8. **Using roles instead of permissions:** tests fail to catch overly broad scopes or incorrect mappings.
9. **Skipping bulk/export tests:** misses functions with large blast radii.
10. **Skipping async workers:** request-time permissions are not enforced when jobs execute.
11. **Trusting private networks:** overlooks direct upstream access and service identities.
12. **Not testing revocation:** principals stripped of permissions still succeed via cached tokens/state.
13. **Sharing mutable fixtures:** test execution order alters roles or state for subsequent tests.
14. **Not updating the inventory:** new endpoints ship without authorization tests.

## 24. Triaging Findings and Remediation

When tests discover unauthorized function access, record:

- Function/operation and route/method/version.
- Actual principal/role/permissions.
- Permissions that should be required.
- Minimal reproduction request and response.
- Side effects that occurred or proof none occurred.
- Affected object/tenant/data classifications.
- Other aliases/routes exposing the same function.
- Gateway and direct-upstream behavior.
- Impact severity, exploitation preconditions, and owner.

Severity depends on the function:

| Unauthorized Function | Potential Impact |
|---|---|
| Read public metadata | Lower, depending on data |
| Export user/customer data | Large-scale data exposure |
| Assign roles or grant permissions | Privilege escalation |
| Disable/revoke accounts | Service disruption or user lockout |
| Rotate/reveal secrets | Credential compromise |
| Refund/approve/payment | Financial loss |
| Delete/restore/configure system | Data loss or system takeover |

Remediation:

1. Define explicit permissions for every function.
2. Enforce deny-by-default on the server.
3. Protect every route/method/alias leading to the function.
4. Enforce permissions in the service layer for sensitive actions.
5. Keep object/tenant authorization separate.
6. Block direct upstream access or authenticate service callers.
7. Rotate credentials/revoke permissions if abuse may have occurred.
8. Add allow and deny regression tests with side-effect assertions.
9. Review audit logs and already-modified data.
10. Monitor post-deployment to catch route or policy drift.

## 25. Broken Function Authorization Testing Checklist

- [ ] Is there a complete inventory of operations/functions, methods, routes, versions, and owners?
- [ ] Does every sensitive function define clear required permissions?
- [ ] Is there a principal-role-permission matrix with concrete expected allow/deny outcomes?
- [ ] Are there tests for anonymous and authenticated principals lacking permissions?
- [ ] Are there tests for similar but insufficient permissions?
- [ ] Do admin, support, auditor, partner, and service accounts have separate fixtures?
- [ ] Is every HTTP method on the same route tested independently?
- [ ] Have aliases, legacy routes, route rewrites, and older versions been checked?
- [ ] Are functions hidden from the UI still protected on the server?
- [ ] Do bulk, export, approval, delete, secret, and admin functions have negative tests?
- [ ] Are GraphQL/RPC/WebSocket/webhook/async functions tested per action?
- [ ] Are internal endpoints and direct upstream paths tested within authorized scope?
- [ ] Are token scopes, audiences, expiries, revocations, and permission propagation tested?
- [ ] Do negative tests verify no database/job/event/file/payment side effects occur?
- [ ] Do tests traverse real filter chains and method security, using mocks deliberately?
- [ ] Are there allow tests proving valid principals can still execute functions?
- [ ] Are audit evidence and request IDs captured for deny decisions?
- [ ] Does CI detect new operations lacking policies or authorization tests?
- [ ] Do reports clearly state function, principal, permission, impact, and remediation?

Testing broken function authorization must prove permissions are enforced server-side for every action, independent of UI visibility or whether the caller is authenticated. When a function inventory is paired with a permission matrix, negative tests across diverse principals, coverage of all invocation paths, and side-effect assertions, engineering teams can detect privilege escalation early and prevent privileged endpoints from being used outside authorized bounds.
