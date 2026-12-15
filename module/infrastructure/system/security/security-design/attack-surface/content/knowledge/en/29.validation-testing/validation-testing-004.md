# Authenticated Security Testing

> Chapter: Validation and testing  
> Topic: Authenticated testing

## Learning Objectives

After this lesson, learners will be able to:

- Explain the purpose and scope of authenticated testing in assessing application, API, and service security.
- Distinguish authentication, authorization, session management, and access control.
- Prepare test accounts, roles, tokens, and test data according to a permission matrix.
- Test access permissions by object, function, tenant, and workflow.
- Detect common flaws such as BOLA/IDOR, privilege escalation, session weaknesses, and authorization bypass.
- Test APIs and UIs in an authenticated state without modifying out-of-scope data.
- Document evidence, assess impact, and verify remediation.

## 1. What is authenticated testing?

Authenticated testing is a security testing activity in which the tester uses an authenticated identity to evaluate what functions, data, and actions are accessible after logging in. The goal is to verify whether the system properly enforces each principal's permissions while also checking how the application manages sessions, tokens, roles, and boundaries between users.

Many critical functions only appear after login: viewing profiles, accessing customer data, managing orders, downloading documents, calling internal APIs, changing configurations, or performing administrative actions. Unauthenticated testing sees only part of the attack surface and can miss severe authorization flaws.

For example, a logged-in user can view their own profile. If changing `userId` in the request returns another user's profile, the application may suffer from Broken Object Level Authorization (BOLA), often referred to as IDOR in some contexts. Authentication succeeded, but object-level authorization was not enforced properly.

Authenticated testing helps verify:

- Users only access functions appropriate for their role.
- Users only act on objects within their authorized scope.
- Tokens and sessions are validated, bounded, and revoked properly.
- Tenant, project, account, and organization boundaries are protected.
- Multi-step workflows cannot be bypassed or executed out of order.
- Administrative and special privileges are not mistakenly granted.
- APIs and UIs enforce the same authorization policy on the server.

## 2. Distinguishing authentication and authorization

These concepts are related but solve different problems.

| Concept | Question | Example |
|---|---|---|
| Authentication | Who are you? | Logging in with password and MFA |
| Authorization | What are you allowed to do? | Managing only orders belonging to your own tenant |
| Session management | How is logged-in state maintained and terminated? | Session cookies, idle timeout, logout |
| Access control | Which policy decides permissions? | RBAC, ABAC, relationship-based access |
| Identity lifecycle | How are identities and credentials created, changed, and revoked? | Offboarding and token revocation |

A request may authenticate successfully yet still need to be denied because the caller lacks permission. Being logged in must never be treated as proof that every endpoint or object is accessible.

Authorization should be enforced on the server for every operation and object. Hiding buttons in the UI only improves user experience; callers can send requests directly.

## 3. Preparing test scope and environment

Authenticated testing requires a clear scope so results are reproducible and do not impact out-of-target data.

Before starting, define:

- Authorized applications, APIs, hostnames, environments, and versions.
- In-scope accounts, roles, tenants, and features.
- Critical endpoints and workflows.
- Dedicated test data and object IDs created specifically for testing.
- Testing window, request rate limits, and availability requirements.
- Permitted actions, observation-only actions, and excluded actions.
- Handling of sensitive data, logs, and evidence.
- Contacts if unintended impact occurs.
- Stop conditions and test data cleanup procedures.

Use staging or test environments whenever possible. When testing in production under approved scope, prioritize read-only requests, test objects, and non-mutating actions. Do not attempt deletions, payments, real notifications, or changes to real user permissions without dedicated controls.

Test accounts must be provisioned by the owner or identity management system. Do not use real user credentials or share tokens in unsecured documents.

## 4. Designing an identity and permission matrix

Create principals representing the permission levels to evaluate. A basic matrix may include:

| Principal | Role | Expected Permissions |
|---|---|---|
| User A | Regular user | View and edit A's own data |
| User B | Another regular user | View and edit B's own data |
| Manager | Manager | View team data within managed scope |
| Support | Support | View required metadata, cannot edit sensitive data |
| Tenant Admin | Tenant administrator | Manage users and settings within the tenant |
| Platform Admin | Platform administrator | Perform system-wide operational tasks per duty |
| Anonymous | Unauthenticated | Access public endpoints only |

This matrix supports testing both horizontal access and vertical access:

- **Horizontal access:** User A accesses data or functions of User B at the same privilege level.
- **Vertical access:** Regular user performs functions reserved for Manager or Admin.
- **Cross-tenant access:** Principal in tenant A accesses resources in tenant B.
- **Function-level access:** Principal invokes operations outside their role.
- **Object-level access:** Principal accesses objects outside their permitted scope.

Do not assume two accounts with the same role can access each other's data. Having the same role does not imply identical object ownership.

## 5. Testing authentication flows

Verify how the application identifies principals and handles login state.

Items to examine:

- Does login enforce the authentication method required by policy?
- Is MFA required for sensitive roles or operations?
- Do error messages disclose whether an account exists per the threat model?
- Do rate limiting and lockout prevent brute force without easily causing denial of service?
- Do password resets use random, time-bound, single-use tokens?
- Do recovery flows have protection commensurate with account risk?
- Is the session ID rotated after login or privilege changes?
- Does logout invalidate the server-side session?
- Can disabled accounts still log in or refresh tokens?

Test using test accounts and limited requests. Do not perform password spraying or test other people's credentials. The goal is to verify policy and behavior, not lock out-of-scope accounts.

## 6. Testing session management

Sessions maintain authentication state after login. If a session token is stolen, guessable, non-expiring, or unrevoked, an attacker can impersonate the user.

Checkpoints:

- Session IDs are sufficiently random and contain no sensitive information.
- Cookies set `Secure`, `HttpOnly`, and `SameSite` appropriately.
- Session IDs rotate after login, MFA, or privilege changes when required.
- Idle timeouts and absolute timeouts are enforced.
- Logout terminates the server-side session.
- Old sessions are invalidated after password reset or risk events per policy.
- Concurrent sessions are managed as required.
- Sessions are not exposed in URLs, referrers, or logs.
- Cookie domain/path scopes are no broader than necessary.

Test session fixation in authorized environments by observing the session ID before and after authentication. Verify old sessions become invalid when the server requires rotation. Do not include real tokens in reports; use fingerprints or redacted values.

## 7. Testing object-level access control

Object-level authorization is a critical test area in APIs and multi-user applications.

An endpoint may accept an object ID via path, query, or body. The server must verify the principal has rights to that specific object, not merely check that the ID exists.

Example endpoint:

```http
GET /api/accounts/acc-1001/transactions
Authorization: Bearer <test-token-user-a>
```

Test per plan:

1. Call the endpoint with an account owned by User A and confirm the expected response.
2. Use User A's same token to access a test account owned by User B.
3. Confirm the server denies access or returns only policy-permitted data.
4. Cross-check audit logs and responses to ensure no metadata leaks.
5. Repeat with IDs in paths, queries, bodies, and nested objects if supported by the API.

Do not blindly enumerate sequential IDs. Use two test objects created by the testing team, confirmed by the owner, and free of real data.

A 404 response may be used to avoid revealing object existence, whereas 403 indicates the caller lacks permission. The choice must align with design and must not leak data via timing, messages, or side channels.

## 8. Testing function-level authorization

Function-level authorization determines whether a principal may invoke an operation. Functions that commonly require testing include:

- Creating, editing, and deleting users.
- Changing roles and permissions.
- Viewing administrative reports.
- Bulk data exports.
- Changing security configurations.
- Managing billing or payments.
- Performing special support tasks.
- Viewing audit logs or secret metadata.

Test endpoints directly, not merely through UI menus. A function may be hidden in the UI while the backend endpoint still processes requests.

For example, a regular user must not be allowed to call:

```http
POST /api/admin/users/user-test-02/disable
Authorization: Bearer <test-token-user-a>
Content-Type: application/json

{"reason":"test"}
```

The expected result is rejection per policy with no state change on the test account. If an endpoint has side effects, test only in a test environment using authorized test objects.

## 9. Testing vertical privilege escalation

Privilege escalation occurs when a principal can perform actions exceeding their granted role.

Cases to check:

- Regular user accessing admin endpoints.
- User modifying their own role or group membership.
- User submitting `isAdmin`, `role`, `permissions`, or `tenantId` fields in requests.
- Service accounts calling administrative APIs outside their duties.
- Managers acting across a broader organizational scope than granted.
- Old tokens retaining elevated privileges after role downgrade.
- Support functions bypassing approvals or separation of duties.

Check both API requests and permission-update flows. The server must derive sensitive attributes from trusted sources and enforce separate authorization. Never trust client-supplied roles.

After a role change, verify sessions/tokens are updated or old permissions are invalidated per policy. For self-contained JWTs, evaluate token lifetimes, refresh policies, and revocation mechanisms.

## 10. Testing tenant and organizational boundaries

Multi-tenant applications must isolate data across tenants. Bugs can arise in APIs, search, exports, reports, caches, background jobs, and storage.

Test design:

- Create Tenant A and Tenant B with separate test data.
- Create users within each tenant.
- Call APIs using a Tenant A token with objects belonging to Tenant B.
- Test search, pagination, filtering, exports, and downloads.
- Verify background jobs or webhooks validate tenant context.
- Verify cache keys differentiate tenants.
- Verify object storage paths and signed URLs.
- Verify tenant admin actions cannot exceed tenant scope.
- Verify audit logs attribute the correct tenant and principal.

Do not test only detail endpoints. A list API may filter by tenant incorrectly; an export may return multi-tenant data; a cache may serve a response generated for another tenant.

A client-supplied tenant ID is not proof of permission. The server must resolve tenant context from the authenticated principal and verify its relationship to the object.

## 11. Testing authenticated APIs

API testing must cover headers, tokens, paths, queries, bodies, and responses.

Questions:

- Does the endpoint enforce authentication per policy?
- Are token issuer, audience, signature, expiry, and scopes verified?
- Are tokens from another service mistakenly accepted?
- Are expired or revoked tokens rejected?
- Is authorization checked on every object and operation?
- Does the API return sensitive fields beyond the caller's permissions?
- Do pagination, filters, and bulk endpoints preserve tenant boundaries?
- Are rate limits enforced per appropriate principal or client?
- Do error responses expose internal details?
- Do legacy API versions still bypass newer controls?

Example negative test with a token missing scope:

```http
GET /api/reports/export
Authorization: Bearer <test-token-without-export-scope>
Accept: application/json
```

The expected result is rejection per policy without creating an export job. If the API returns 202 or enqueues a task before checking scopes, assess side effects and fix authorization ordering.

Do not inspect only HTTP status codes. Verify response bodies, database state, queues, audit logs, and downstream requests to confirm the operation did not execute.

## 12. Testing multi-step workflows

Some actions require multiple steps, such as submitting a request, approving it, and executing it. Testing must verify permissions and state at every step.

Example refund workflow:

1. User submits a refund request for an in-scope order.
2. Manager reviews and approves the request per permissions.
3. Payment service executes after valid approval exists.
4. Audit log records principal, timestamp, and status.

Tests to try:

- User self-approving their own request when policy requires separation of duties.
- Manager approving a request from another tenant.
- Calling the execution step directly without prior approval.
- Replaying an approval request.
- Modifying the amount or destination after approval.
- Sending concurrent requests to check for race conditions.
- Re-executing an already completed operation.

Workflows must enforce state transitions and authorization on the server. Do not rely on the client displaying buttons step-by-step.

## 13. Testing tokens and API credentials

Tokens may represent users, client applications, or workloads. Test the exact token types and usage contexts.

For access tokens:

- Signature and algorithm are verified per policy.
- Issuer and audience are valid.
- Expiry and not-before are checked.
- Scopes/roles are restricted.
- Tokens are not accepted by other APIs or resource servers outside the audience.
- Revoked tokens or disabled principals are handled per policy.

For refresh tokens:

- Rotation or reuse detection exists where supported by the platform.
- Token family is revoked upon compromise detection.
- Tokens are protected in client storage.
- Logout or password reset behaves consistently with policy.

For API keys and service credentials:

- Keys have scopes and owners.
- Expired or revoked keys are rejected.
- Keys do not appear in URLs, logs, or errors.
- Test-environment credentials do not work in production.
- A key issued for one service is not accepted by another service.

Do not place real tokens in screenshots, tickets, or reports. Use short-lived test tokens and record fingerprints/IDs.

## 14. Testing MFA and step-up authentication

MFA increases authentication assurance but must be verified against policies and sensitive operations.

Scenarios:

- Is MFA mandatory for administrative accounts?
- Is MFA required when logging in from new devices or contexts?
- Do sensitive actions require step-up authentication?
- Are recovery flows weaker than the primary MFA flow?
- Is the session rotated or tagged with assurance level after MFA?
- Does MFA reset require identity verification and auditing?
- Are backup codes single-use and protected?
- Do APIs or mobile clients bypass MFA requirements due to differing flows?

Do not merely verify the UI shows a prompt. Verify the backend rejects the operation when assurance level is insufficient. If policy requires re-authentication before changing payment details, direct requests without step-up proof must be rejected.

## 15. Testing logout, timeouts, and account state changes

Sessions may remain valid after a user logs out, is disabled, or has a role changed.

Check:

- Logout terminates the server-side session.
- Old sessions cannot be reused.
- Idle timeouts and absolute timeouts work.
- Password resets revoke sessions per policy.
- Disabled accounts cannot refresh tokens.
- Downgraded roles do not retain higher privileges through old sessions/tokens beyond policy limits.
- Account locks or risk events are enforced consistently.
- Revoked devices no longer hold valid sessions.

For systems using self-contained JWTs, recognize that client-side logout only deletes the token locally; resource servers may continue accepting the token until expiration unless a revocation mechanism exists. Evaluate token lifetimes and compensating controls.

## 16. Testing permissions for files, exports, and object storage

Download/upload/export features frequently handle sensitive data and require multi-layer authorization.

Check:

- Are download URLs bound to user, tenant, and object?
- Are signed URLs short-lived, narrowly scoped, and non-reusable outside policy?
- Does upload check permissions to create objects in the right folder/tenant?
- Can client-supplied object keys overwrite other objects?
- Do background export jobs preserve tenant context and roles?
- Are temporary files and export outputs deleted per retention?
- Can shared links be guessed or accessed unauthenticated?
- Do CDN/cache permissions leak private content?

Signed URLs are bearer capabilities: anyone holding the URL can use it within its granted duration and scope. Do not put tokenized URLs in logs or reports; verify expiration, method, resource, and revocation capabilities.

## 17. Testing error behavior and information leakage

Authenticated testing must also inspect responses when authorization fails.

Information that should not leak:

- Whether an object exists when policy requires hiding existence.
- Other people's emails, phone numbers, or personal data.
- Out-of-scope internal roles and permissions.
- Stack traces, SQL, file paths, and internal service names.
- Tokens, secrets, or sensitive headers.
- Cross-tenant data in error messages or pagination metadata.

Errors should use consistent codes and correlation IDs. Internal logs may capture needed details but must be protected and never log plaintext tokens.

## 18. Authenticated testing matrix

A test suite should include principal, object, operation, expected result, and evidence.

| ID | Principal | Test | Expected Result |
|---|---|---|---|
| A01 | Anonymous | Call login-required endpoint | Denied |
| A02 | User A | Read A's object | Allowed |
| A03 | User A | Read B's object | Denied |
| A04 | User A | Edit B's object | Denied, no side effects |
| A05 | Regular user | Call admin operation | Denied |
| A06 | Manager | Access out-of-team data | Denied |
| A07 | Tenant A | Access Tenant B object | Denied |
| A08 | Token missing scope | Call export API | Denied |
| A09 | Expired/revoked token | Call resource | Denied |
| A10 | Old session | Use after logout | Denied |
| A11 | Disabled user | Refresh token | Denied |
| A12 | User without step-up | Modify sensitive operation | Denied |
| A13 | User A | Search/export | Returns only permitted data |
| A14 | User A | Access out-of-scope signed URL | Denied or expired |
| A15 | Workflow actor | Skip approval step | Denied |

Each test must record test account ID, role, tenant, request ID, endpoint, timestamp, expected result, and actual result. Do not store real passwords or tokens.

## 19. Execution workflow and finding documentation

Reference workflow:

1. Confirm scope, environment, and test accounts.
2. Log in with each role and record session context.
3. Inventory in-scope endpoints, functions, and objects.
4. Build the expected permission matrix.
5. Run positive cases to confirm valid functionality.
6. Run negative cases for horizontal, vertical, tenant, and function-level access.
7. Test sessions, tokens, MFA, and logout.
8. Test workflows, files, and exports.
9. Record minimal evidence and assess impact.
10. Report findings per process, avoiding out-of-scope changes.
11. Verify remediation using matching test cases.
12. Revoke test accounts and tokens, and clean up test data per policy.

A finding should include:

- Title and flaw type.
- Asset, endpoint, operation, and environment.
- Principal/role used to reproduce.
- Test object and tenant context.
- Redacted request/response.
- Expected behavior and actual behavior.
- Exploitation preconditions and impact.
- Evidence without unintended side effects.
- Server-side remediation recommendations.
- Owner, severity, and retest status.

## 20. Illustrative scenario: BOLA in an orders API

An application exposes `GET /api/orders/{orderId}`. User A and User B can each view their own orders. Testing shows User A's token can access a test order ID belonging to User B.

**Controlled reproduction**

- Create two test accounts and two test orders.
- Call the endpoint with User A's token and A's order ID.
- Confirm the response contains only A's data.
- Call the endpoint with User A's token and B's order ID.
- Record the response, status, and request ID without modifying any data.
- Verify audit logs record the relevant principal and object ID.

**Analysis**

The application may authenticate tokens properly while lacking a relationship check between the caller and the order. If IDs are guessable or exposed via another API, users could access out-of-scope order data.

**Remediation**

- Identify the principal from the verified token.
- Query objects strictly within the authorized tenant/owner scope.
- Enforce authorization for all read, update, delete, and export operations.
- Do not rely on client-supplied IDs to determine ownership.
- Add regression tests covering two users and multiple tenants.
- Check detail, list, search, export endpoints, and background jobs.

**Verification**

After the fix, User A's token cannot read or modify B's orders. User A can still access their own orders. Audit logs record the denied request without disclosing B's data.

## 21. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Testing only anonymously | Misses post-login features and permission bugs | Build a role matrix and test authenticated |
| Assuming login success means authorized | BOLA and privilege escalation | Authorize at each operation/object |
| Hiding features only in the UI | APIs can still be called directly | Enforce checks server-side |
| Using one test account for all roles | Fails to detect permission boundaries | Use independent principals |
| Lacking dedicated test data | Risk of affecting real data | Create test objects and tenants |
| Testing only object detail | Misses list, search, export, cache | Test all access paths |
| Not testing old tokens | Old permissions remain valid | Check expiry, revocation, and role changes |
| Ignoring workflows | Sensitive steps may be called directly | Test state transitions and approvals |
| Trusting client `tenantId` | Cross-tenant access | Derive tenant from principal and policy |
| Checking only status codes | Side effects may still occur | Verify DB, queues, audit, and downstream |
| Putting tokens in reports | Leaks test credentials | Mask tokens, use IDs/fingerprints |
| Not retesting after fixes | Fix is not proven complete | Re-run test cases and regression tests |

## 22. Authenticated testing checklist

### Preparation

- [ ] Scope, environment, and timeframe are defined.
- [ ] Test accounts exist for each role and tenant.
- [ ] Dedicated test objects/data exist.
- [ ] Expected permission matrix exists.
- [ ] Request limits and stop conditions exist.
- [ ] Secure evidence storage is available.

### Testing

- [ ] Authentication, MFA, and recovery flows.
- [ ] Session rotation, logout, and timeouts.
- [ ] Object-level authorization.
- [ ] Function-level authorization.
- [ ] Horizontal and vertical privilege escalation.
- [ ] Tenant isolation.
- [ ] API tokens, scopes, expiry, and revocation.
- [ ] Workflows and approvals.
- [ ] File upload/download/export and signed URLs.
- [ ] Error responses and information leakage.
- [ ] Side effects and audit logs.

### Wrap-up

- [ ] Findings include redacted requests/responses.
- [ ] Owners, severities, and remediation recommendations exist.
- [ ] Test data is cleaned up per policy.
- [ ] Test tokens and accounts are revoked/disabled when no longer needed.
- [ ] Retest and regression evidence exist.
- [ ] Report distinguishes confirmed, suspected, and not reproduced.

## 23. Hands-on exercises

**Exercise 1: Role matrix**

Design a permission matrix for User, Manager, Tenant Admin, and Platform Admin. Select at least five operations and three object types. Specify positive and negative tests for each relationship.

**Exercise 2: BOLA testing**

In a test application, create two users and two objects. Test cross-access using the other object's ID. Record the request, response, expected result, and server-side fix.

**Exercise 3: Session testing**

Inspect session IDs before/after login, logout, password reset, and role change. Verify old sessions become invalid per policy. Do not record real tokens in evidence.

**Exercise 4: API scope testing**

Create test tokens with different scopes. Test export, read, and admin endpoints. Verify the resource server rejects tokens lacking scopes or having wrong audiences.

**Exercise 5: Tenant isolation testing**

Create two tenants with separate data. Test detail, list, search, export, cache, and signed URLs. Prove no cross-tenant data exposure exists.

**Completion criteria**

Learners complete the module when they can build an identity/permission matrix, execute controlled positive and negative tests, detect or rule out object/function/tenant authorization flaws, verify sessions/tokens, and preserve sufficient evidence for reproduction.

## Glossary

- **Authenticated testing:** Security testing using an authenticated principal.
- **Authentication:** Verifying the identity of a caller.
- **Authorization:** Determining which actions a caller may perform on which resources.
- **BOLA:** Broken Object Level Authorization, failing to verify object-level access permissions.
- **IDOR:** Insecure Direct Object Reference, accessing objects via direct references without permission checks.
- **Privilege escalation:** Elevating permissions beyond granted scope.
- **Horizontal access:** Accessing resources of another principal at the same privilege level.
- **Vertical access:** Accessing functions or resources requiring a higher role.
- **Tenant isolation:** Separating data and permissions across tenants.
- **Session fixation:** A situation where an attacker causes a victim to use a known or attacker-controlled session ID.
- **Step-up authentication:** Requiring stronger authentication before sensitive operations.
- **Bearer token:** A token whose holder can use it to access resources within the token's granted scope.

Authenticated testing reveals how a system protects data and functionality after a caller logs in. By testing across a matrix of roles, objects, tenants, tokens, and workflows, teams can uncover authorization flaws invisible to public-surface checks. Results must be linked to evidence, owners, and regression tests to confirm permissions are enforced consistently across the entire application and API.
