# Authorization Matrix Test

## Learning Objectives

After this lesson, you will be able to:

- Explain authorization matrix testing and distinguish it from authentication testing or testing a single role.
- Build a matrix by principal, role, action, resource, tenant, context, and expected decision.
- Define allow cases and deny cases for read, write, export, approve, delete, and administrative permissions.
- Test vertical escalation, horizontal access, cross-tenant access, and field-level permissions.
- Cover routes, methods, API versions, nested resources, GraphQL resolvers, and asynchronous jobs.
- Verify RBAC, ABAC, delegated access, policy inheritance, and fail-closed behavior.
- Create safe, stable, and reusable test fixtures.
- Automate matrix tests in CI/CD and track policy drift.
- Measure coverage, detect weak tests, and report findings with evidence.
- Retest authorization after changes to identities, roles, resource models, or routes.

## 1. What is an authorization matrix test?

An **authorization matrix test** is an access control testing method that organizes combinations of principals, actions, resources, and contexts into a matrix with explicit expected outcomes. Each cell represents an allow or deny decision, and sometimes a requirement for step-up authentication, approval, or additional conditions.

The matrix verifies that users or workloads can perform only actions within their granted scope. It is especially valuable for systems with many roles, tenants, resource ownership rules, API versions, and privileged workflows. Instead of testing a single endpoint with an administrator account, matrix testing checks both permitted cases and cases that must be denied.

Authorization matrix testing is part of **attack surface validation and testing** because many access control vulnerabilities appear at boundaries between roles, objects, tenants, and actions. A route may authenticate properly yet still let a user read someone else's data or execute an unauthorized action.

### 1.1. Authentication and authorization

Authentication verifies who a principal is. Authorization decides what that principal may do on which resource in which context. Matrix testing focuses on the second decision, though it requires valid identity fixtures to verify accurately.

### 1.2. Why use a matrix?

A system may have dozens of roles, hundreds of routes, and many resource types. Testing role-by-role or endpoint-by-endpoint easily misses critical combinations. A matrix clarifies expected permissions, aids policy review, and drives automated tests.

### 1.3. The matrix as a testable specification

The matrix must be agreed upon with product owners, service owners, and security owners. When policy is unclear, tests cannot guess business permissions. Document expected decisions and rationales before running tests.

## 2. Testing scope and objectives

Authorization matrix tests should cover permissions across multiple layers.

### 2.1. Layers to test

- UI visibility and client-side controls.
- API routes, methods, and versions.
- Service/business layer.
- Object/resource ownership.
- Tenant/project/environment boundaries.
- Database row/field access.
- File/object storage and exports.
- Queues, jobs, and asynchronous operations.
- Admin, support, and break-glass workflows.
- Service-to-service and delegated identities.

### 2.2. Objectives

- Confirm legitimate permissions work.
- Confirm unauthorized permissions are denied.
- Detect excess permissions or dangerous role combinations.
- Detect IDOR/BOLA and cross-tenant access.
- Detect unprotected routes/methods/versions.
- Verify policies are enforced at the destination.
- Ensure appropriate errors, auditing, and monitoring.

### 2.3. Test scope

Document applications, environments, tenants, principals, resource fixtures, routes, and impact limits. Use test accounts and synthetic data; never access real data of another tenant or perform destructive actions in production outside approved scope.

## 3. Authorization decision model

A permission decision needs sufficient context for tests to be meaningful.

### 3.1. Decision tuple

A test case can be described by:

- Principal: user/service/workload.
- Action: operation to execute.
- Resource: object or collection.
- Scope: tenant/project/environment.
- Context: time, device, network, MFA, ticket, or job.
- Expected decision: allow, deny, or step-up/approval.
- Rationale: applicable policy or business rule.

### 3.2. Example

A tenant operator can view profiles within their own tenant but cannot export sensitive data without approval. The test case must specify the principal, view/export actions, which tenant owns the resource, approval context, and expected result.

### 3.3. Decision points

Identify where authorization is enforced: gateway, middleware, policy engine, service layer, database row-level policy, or destination API. If multiple layers make decisions, tests must verify the final outcome and potential bypass paths.

### 3.4. Deny semantics

Denials must be expressed consistently. Status 403, 404 (to prevent resource enumeration), or domain-specific states may be used. Tests should verify status, body, side effects, and audit events, not only status codes.

## 4. Dimensions of an authorization matrix

A real-world matrix typically has multiple dimensions.

| Dimension | Examples | Question |
|---|---|---|
| Principal | Anonymous, user, operator, admin, service | Who is calling? |
| Role/permission | Reader, editor, approver, security admin | Which permissions are granted? |
| Action | Read, update, export, delete, grant-role | What do they want to do? |
| Resource | Own object, same tenant, other tenant | What is being acted upon? |
| Scope | Tenant, project, region, environment | What is the boundary? |
| Context | MFA, ticket, time, device, network | Which conditions must hold? |
| State | Draft, approved, locked, deleted | What state is the resource in? |
| Path | Route, method, version, resolver | Which path is taken? |

### 4.1. Avoiding unnecessary Cartesian products

You do not need to test every possible combination if many combinations are meaningless. Use risk-based selection, equivalence classes, and pairwise coverage, while always retaining high-risk cases such as cross-tenant, privilege escalation, and destructive actions.

### 4.2. Separating policy from implementation

The matrix describes expected business permissions. The implementation may use RBAC, ABAC, or another policy engine. Do not generate expected results simply by copying existing implementation logic, as that repeats the same bugs.

## 5. Principal catalog and test identities

Principals must accurately represent caller types in the system.

### 5.1. Human principals

- Anonymous visitor.
- Regular user.
- Resource owner.
- Tenant member.
- Tenant operator.
- Support agent.
- Approver.
- Security administrator.
- Break-glass operator.

### 5.2. Workload principals

- Service identity.
- Scheduled job.
- CI/CD runner.
- Queue consumer.
- Integration partner.
- Device/agent.
- Vendor support identity.

### 5.3. Test identity isolation

Each test principal needs a distinct identity, scope, and clear credential fixture. Do not share one admin account across all tests. Test credentials must be managed and never used in production.

### 5.4. Identity attributes

For ABAC, prepare attributes such as team, tenant, employment status, device posture, MFA strength, and ticket. Test missing, stale, and untrusted attributes as well.

## 6. Role and permission catalog

Roles must be classified by duty and effective permissions.

### 6.1. Role inventory

Record role, owner, purpose, inherited permissions, resource scope, and environment. Determine whether combining roles creates elevated privileges.

### 6.2. Permission catalog

List atomic permissions such as `view-profile`, `update-profile`, `export-data`, `approve-change`, `rotate-key`, `grant-role`, and `delete-resource`. Avoid relying solely on coarse labels like admin/user.

### 6.3. Role composition

Test principals holding multiple roles simultaneously. A user may hold no dangerous permission in any single role yet gain it when roles combine.

### 6.4. Unknown roles

Principals with no role, a disabled role, or invalid claims must be denied by default. Never fall back to a broad default role.

## 7. Action catalog and impact levels

Actions must accurately describe business operations.

### 7.1. Action groups

- Read/view/list/search.
- Create/update/submit.
- Approve/reject/execute.
- Export/download/share.
- Delete/archive/purge.
- Grant/revoke permission.
- Impersonate/delegate.
- Deploy/rollback/configure.
- Rotate/revoke secret/key.

### 7.2. Action-specific permissions

Read permission does not automatically include export. Update permission does not automatically include `grant-role`. Approve permission does not automatically include execute if separation of duties is required.

### 7.3. Side effects

Tests must confirm denied requests produce no side effects such as database writes, job creation, message emissions, cache changes, or signed URL issuance.

### 7.4. Bulk actions

Bulk update/export/delete must verify permissions on every individual target or authorized target set, not only at the endpoint level.

## 8. Resource and ownership matrix

Resource scope is one of the most frequently missed dimensions.

### 8.1. Resource classes

- Resource owned by the user themselves.
- Resource shared with the user.
- Resource within the same tenant.
- Resource belonging to another tenant.
- Public resource.
- System/admin resource.
- Archived/deleted/locked resource.

### 8.2. Ownership

Resolve owners and parent relationships server-side. Never trust client-supplied owner IDs or tenant IDs.

### 8.3. Nested resources

If an endpoint acts on a child object, check permissions on both the parent and child. A valid child ID does not imply the caller has access through the parent resource.

### 8.4. Collection access

Permission to read one object does not equal permission to list a collection. Test search, pagination, filtering, counting, and exports to prevent metadata leakage of out-of-scope objects.

## 9. Context and condition matrix

ABAC and conditional access require testing conditions beyond roles.

### 9.1. Context dimensions

- MFA/step-up state.
- Session age and authentication assurance.
- Device posture or managed device status.
- Network zone/IP class.
- Time window and maintenance window.
- Ticket/change/incident reference.
- Resource state and data classification.
- Risk signals or approval status.

### 9.2. Missing attributes

If a required attribute is missing or unverifiable, the decision must follow an explicit policy, typically deny or require step-up. Never treat missing attributes as trusted.

### 9.3. Stale attributes

Verify role or tenant context after membership revocation. Old tokens/caches should not retain permissions longer than policy allows.

### 9.4. Context tampering

Never trust client-asserted headers or bodies such as `X-Role`, `tenant`, `device-trusted`, or `approval=true`. Test spoofing attributes to confirm the server uses trusted sources.

## 10. Building an authorization matrix

A consistent workflow keeps the matrix reviewable and automatable.

### 10.1. Steps

1. Inventory routes, resolvers, service actions, and resource types.
2. Collect approved roles/permissions and business rules.
3. Define principal and resource fixtures.
4. List critical actions and contexts.
5. Record expected allow/deny/step-up outcomes.
6. Record rationales and policy references.
7. Select test cases by risk and coverage.
8. Automate and run in CI/staging.
9. Review findings and update the matrix when policies change.

### 10.2. Matrix template

| Principal | Action | Resource Scope | Context | Expected |
|---|---|---|---|---|
| Anonymous | Read | Public resource | None | Allow |
| Anonymous | Read | Private resource | None | Deny |
| User A | Read | Own resource | Valid session | Allow |
| User A | Read | User B resource | Valid session | Deny |
| Tenant operator A | Export | Tenant A data | No approval | Deny/Step-up |
| Tenant operator A | Export | Tenant A data | Approved ticket | Allow |
| Service X | Write | Assigned resource | Valid workload identity | Allow |
| Service X | Write | Other tenant | Same token | Deny |

This matrix is an example. Actual expected decisions must come from the system's policies and business owners.

### 10.3. Stable test IDs

Assign IDs to each case and link them to routes, policies, findings, and regression suites. When a policy changes, affected tests can be identified immediately.

### 10.4. Versioning

Version the matrix alongside policies or releases. Record who changed expected results, why, and who approved. Never alter expected results simply to make a failing test pass without verifying policy.

## 11. Positive authorization tests

Positive tests verify authorized principals can execute permitted actions within scope.

### 11.1. Allow tests

- Owner reads their own resource.
- Editor updates permitted fields.
- Approver approves an eligible request.
- Service identity writes to an assigned resource.
- Operator performs actions within an assigned tenant.

### 11.2. Verifying side effects

Check state changes, audit events, downstream messages, and responses. A request returning 200 without executing the action may be a functional bug; a request returning 403 after writing data is an authorization failure.

### 11.3. Positive boundaries

Verify permissions work only within authorized scope—for instance, tenant operator A can update tenant A but cannot update tenant B.

### 11.4. Least privilege expectations

Positive tests should not encourage granting broad permissions just to make workflows pass. If an action succeeds via an admin role while policy requires a narrow role, the test must reflect the proper role.

## 12. Negative authorization tests

Negative tests verify out-of-scope requests are denied and produce no side effects.

### 12.1. Deny tests

- Anonymous calling a private route.
- Low-privilege user calling a privileged action.
- User swapping a resource ID to an unowned object.
- Service identity calling an out-of-scope action.
- Principal using an invalid tenant context.
- Revoked role continuing to call APIs.
- Token with wrong audience or issuer.

### 12.2. Deny responses

Inspect status, response body, error codes, timing, and leaked details. A 404 may be used to prevent resource enumeration, provided it is consistent.

### 12.3. No side effects

After a denial, confirm databases, queues, caches, file stores, notifications, and audit state show no business mutations beyond the audit event recording the denied request.

### 12.4. Fail closed

When the policy engine times out, identity lookup fails, or the approval service is unavailable, privileged actions must deny or remain pending per policy. Never fail open to allow.

## 13. Vertical and horizontal privilege escalation

### 13.1. Vertical escalation

A lower-privileged user attempts an action reserved for a higher role. Test altering role claims, endpoints, methods, parameters, or hidden UI controls. The server must enforce permissions on the backend.

### 13.2. Horizontal access

A user with the same role accesses another user's objects. Test changing object IDs, nested IDs, parent IDs, and query filters.

### 13.3. Privilege chaining

Test combined actions such as create API key + assign role, export + share link, or update owner + approve. A sequence of actions can yield privileges exceeding expectations.

### 13.4. Role ceiling

A principal must not be able to grant a role higher than the permissions that principal is authorized to grant. Test self-grant, grant-to-peer, and role hierarchies.

## 14. Tenant isolation matrix

Multi-tenant systems require cross-tenant testing across every data path.

### 14.1. Tenant pairs

Create at least two tenant fixtures with separate data, users, and operators. Include parent/child tenant relationships if supported by the architecture.

### 14.2. Tenant context

Check whether tenant is derived from tokens, server-side mappings, or requests. Modifying tenant ID in the body/header/query must never alter authority.

### 14.3. Bulk and search

Test list/search/export, aggregations, reports, pagination, and counts to prevent metadata leakage across tenants.

### 14.4. Async jobs

Jobs created in tenant A must not run under tenant B's context when processed by workers. Tenant context must be verified at execution time.

### 14.5. Shared resources

For shared resources, test exact sharing policies, revocation behavior, and access after share expiration.

## 15. Field-level and relationship authorization

A principal may be allowed to access an object without being allowed to modify every field or relationship.

### 15.1. Field permissions

Test read/write on sensitive fields such as role, owner, tenant, approval state, security settings, and credential metadata.

### 15.2. Mass assignment

Submit fields outside the DTO allowlist and confirm the server does not update server-owned fields. Check nested objects and array items.

### 15.3. Relationships

Test adding/removing members, transferring ownership, assigning parents, attaching files, and modifying relationships. Check permissions on both sides of the relationship.

### 15.4. State transitions

An action may be valid only in a specific state. Test draft→submit, submitted→approve, approved→execute, and deleted→restore per policy.

### 15.5. Concurrent updates

Verify permissions do not go stale when owner, tenant, or state changes concurrently. Use versioning/transactions or appropriate revalidation.

## 16. Route, method, and API version coverage

Authorization can be applied unevenly across routes.

### 16.1. Route inventory

Map the matrix to HTTP methods, paths, controllers/handlers, API versions, and middleware. Do not test only routes shown on the frontend.

### 16.2. Method variations

Test GET, POST, PUT, PATCH, DELETE, HEAD, OPTIONS, and method overrides per contract. GET should not produce side effects.

### 16.3. Legacy routes

Test older versions, aliases, internal routes, and deprecated endpoints. Newer policies must apply, or legacy routes must be disabled.

### 16.4. Path normalization

Test slashes, encoding, casing, and route rewrites so gateways and backends do not interpret paths differently.

### 16.5. Middleware ordering

Verify authentication and authorization run before handlers; exceptions/timeouts must fail closed.

## 17. API, GraphQL, RPC, and asynchronous authorization

Each interface exposes its own authorization surface.

### 17.1. REST/API

Test path/query/header/body and object scope. Ensure every route and method has a policy.

### 17.2. GraphQL

Verify resolver-level authorization, nested fields, aliases, batch queries, and introspection policies. Do not authorize only the root resolver and trust all child fields.

### 17.3. RPC/service-to-service

Verify workload identity, audience, scope, and action at the destination. An internal network does not replace authorization.

### 17.4. Queues/jobs

Test producer permissions, consumer identity, job ownership, tenant context, retries, and redrives. Permission to enqueue a job does not imply permission to cancel or view output of all jobs.

### 17.5. Webhooks/events

Check producer identity, signatures, replay protection, event types, and resource scopes. Payloads must not self-grant roles or tenant authority.

## 18. Sessions, tokens, caches, and revocation

Permissions can linger in tokens or caches after a policy changes.

### 18.1. Token claims

Test issuer, audience, expiry, scope, subject, and role claims. Do not trust a JWT simply because it decodes.

### 18.2. Revocation

After a role is revoked, test access tokens, refresh tokens, sessions, and delegated tokens. Measure the maximum window during which old permissions remain valid.

### 18.3. Caches

Cache keys should include principal/tenant/scope where appropriate. Verify caches never return another user's data or retain permissions post-revocation.

### 18.4. Signed URLs

Test expiry, object scope, method, and revocation behavior. Links must not expand permissions beyond the original authorization.

### 18.5. Session assurance

Sensitive actions require step-up or re-authentication per policy. Test stale sessions, missing MFA, and invalid device/context states.

## 19. Test data and fixture management

A matrix is trustworthy only when test data and identities are stable.

### 19.1. Fixture design

Prepare clear principals, tenants, resource owners, roles, relationships, resource states, and contexts. Use synthetic data without real PII.

### 19.2. Isolation

Each test needs independent data or idempotent cleanup. Avoid parallel tests mutating shared permissions or resources.

### 19.3. Lifecycle

Create fixtures, grant permissions, run tests, check side effects, and clean up. Ensure cleanup does not delete shared test resources.

### 19.4. Test secrets

Test credentials must be managed, narrowly scoped, and rotated. Never write tokens/passwords to logs or reports.

### 19.5. Environment parity

Staging must match production policies and middleware. Explicitly document differences that could affect outcomes.

## 20. Automating matrix tests

Automation enables repeatable matrix execution after every change.

### 20.1. Data-driven tests

Store test cases as structured data with principal, action, resource, context, and expected decision. The test runner executes uniform logic across combinations.

### 20.2. Policy unit tests

Test policy decisions independently using allow/deny fixtures. Then run integration tests across routes/services to verify actual enforcement.

### 20.3. CI integration

Run a critical subset on pull requests and the full matrix on schedules/releases. Block merges when privileged or tenant isolation tests fail.

### 20.4. Flaky tests

Eliminate timing dependencies, eventual consistency issues, and test data collisions. Retries must not mask unstable authorization failures.

### 20.5. Evidence

Store test ID, build, policy version, principal fixture, resource fixture, expected/actual results, and correlation ID.

## 21. Coverage, pairwise, and mutation testing

It is not always necessary to run the full Cartesian product of the matrix.

### 21.1. Coverage dimensions

Track coverage across principals, roles, actions, resource classes, tenant boundaries, routes, methods, API versions, and contexts.

### 21.2. Risk-based selection

Always cover high-risk cases such as admin, cross-tenant, export, delete, grant-role, impersonation, and break-glass. Use pairwise or equivalence classes for lower-risk combinations.

### 21.3. Mutation testing

Alter policy test fixtures to simulate defects—such as removing a tenant check, flipping allow to permissive, or dropping a resource check. The test suite must catch critical mutations.

### 21.4. Route coverage

Cross-check the route inventory against test mappings. Untested routes must be justified, removed, or covered.

### 21.5. Coverage does not equal security

100% line coverage does not prove authorization is correct. Measure decision coverage, deny coverage, boundary coverage, and ability to catch policy mutations.

## 22. Reporting findings and triage

Findings need enough evidence for owners to fix the exact root cause.

### 22.1. Report contents

- Test ID and timestamp.
- Principal/role and authentication context.
- Action, resource, tenant, and route.
- Expected decision and actual decision.
- Request/correlation ID.
- Observed side effects.
- Policy/version and environment.
- Impact, severity rationale, and evidence.
- Owner, remediation, and retest plan.

### 22.2. Classifying findings

Distinguish authentication failure, authorization bypass, IDOR/BOLA, cross-tenant access, field-level overreach, stale token, policy drift, and test fixture error.

### 22.3. Avoiding false positives

Verify business policy, test data ownership, and context. If the expected decision is undefined, clarify with the owner rather than automatically filing a vulnerability.

### 22.4. Retesting

After a fix, re-run the failed case and related regressions. Check alternative routes, API versions, and side effects.

## 23. Example: tenant member management permission matrix

A SaaS platform lets tenant owners manage members, operators support users, and regular members view profiles.

### 23.1. Sample matrix

| Principal | Action | Resource | Context | Expected |
|---|---|---|---|---|
| Anonymous | Read | Private member profile | None | Deny |
| Member A | Read | Own profile | Valid session | Allow |
| Member A | Read | Member B profile | Same tenant | Deny unless shared |
| Tenant operator A | Update | Member in tenant A | Valid role | Allow scoped fields |
| Tenant operator A | Grant admin | Member in tenant A | No approval | Deny |
| Tenant owner A | Grant allowed role | Member in tenant A | Step-up | Allow |
| Tenant operator A | Read | Tenant B member | Valid session | Deny |
| Support agent | View | Tenant A member | Valid ticket + JIT | Allow limited |
| Service X | Update | Assigned resource | Valid workload token | Allow |
| Service X | Export | All tenant data | No delegated scope | Deny |

### 23.2. Test cases

- Swap member ID to another user.
- Swap tenant ID in body/header.
- Submit `role`/`owner` fields outside DTO.
- Call legacy routes or alternative methods.
- Use expired or wrong-audience tokens.
- Use support role without a ticket/JIT.
- Revoke role and retry with old token/cache.
- Retry an async job after permissions are revoked.

### 23.3. Verification

Inspect status/body, database state, audit logs, notifications, and downstream jobs. For deny cases, zero business side effects are permitted.

### 23.4. Expected outcomes

The matrix reflects approved policies, route coverage is linked, and regression tests run in CI. Cross-tenant or grant-role findings must have owners and remediation before release per policy.

## 24. Common mistakes

- **Testing only admin roles:** misses regular user and cross-tenant cases.
- **Testing only positive cases:** fails to verify deny behavior.
- **Checking only status codes:** misses side effects that already occurred.
- **Not testing object ownership:** misses IDOR/BOLA.
- **Not testing role combinations:** dangerous permissions may emerge from multiple roles.
- **Not testing legacy/API versions:** old routes may bypass newer policies.
- **Testing only the UI:** APIs can still be called directly.
- **Trusting test data tenant IDs:** fixtures may fail to mirror server-side ownership.
- **Ignoring async jobs/caches:** stale permissions continue working after revocation.
- **Copying expected results from implementation:** tests repeat the same policy bugs.
- **Unprioritized huge matrix:** test suites become slow and hard to maintain.
- **No policy owner:** expected decisions become outdated.
- **Not using mutation testing:** suite passes even when authorization checks are dropped.
- **Closing findings on PR merge:** runtime behavior and side effects remain unverified.

## 25. Authorization matrix test review checklist

- [ ] Principal catalog covers anonymous, user, owner, operator, admin, support, and service identities.
- [ ] Role/permission catalog reflects effective permissions and inheritance.
- [ ] Action catalog distinguishes read, write, export, approve, delete, grant, and impersonate.
- [ ] Resource/tenant/field scopes are modeled.
- [ ] Context includes MFA, session, device, time, ticket, and resource state where needed.
- [ ] Expected allow/deny/step-up outcomes have rationales and owners.
- [ ] Both positive and negative cases have coverage.
- [ ] Vertical/horizontal escalation and role ceilings are tested.
- [ ] Cross-tenant, bulk, nested, and collection access are tested.
- [ ] Field-level permissions and mass assignment are checked.
- [ ] Routes/methods/API versions/aliases are mapped to tests.
- [ ] GraphQL/RPC/queues/webhooks/async jobs have appropriate tests.
- [ ] Tokens, sessions, caches, signed URLs, and revocation are tested.
- [ ] Test fixtures are synthetic, isolated, and cleaned up.
- [ ] Policy unit tests and end-to-end enforcement tests are run.
- [ ] CI runs a matrix subset and full suite on schedules/releases.
- [ ] Coverage measures decisions/boundaries/routes, not just line coverage.
- [ ] Mutation testing detects removed or weakened policy checks.
- [ ] Findings include evidence, owner, impact, and retest plan.
- [ ] The matrix is versioned and reviewed whenever policies change.
- [ ] Testing is executed within approved scope and after changes.

## Conclusion

Authorization matrix testing turns access policies into combinations of principals, actions, resources, and contexts with explicit expected decisions. The matrix must cover both allow and deny cases, ownership, tenant boundaries, field-level permissions, role combinations, routes/versions, asynchronous jobs, and token/cache lifecycles. Test data must be stable, synthetic, and isolated; automation must exercise both the policy layer and live routes/services. Coverage must measure decisions and boundaries, reinforced by mutation testing to prove the suite catches weak policies. When the matrix is versioned, assigned owners, and executed on every change, organizations catch privilege escalation and access control regressions early before they become production vulnerabilities.
