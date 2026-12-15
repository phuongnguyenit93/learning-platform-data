# Function-level access: controlling access at the function level

## Lesson objectives

After this lesson, learners can:

- Distinguish authentication, function-level authorization, and object/data-level authorization.
- Identify Broken Function Level Authorization (BFLA) flaws in APIs and applications.
- Inventory endpoints, operations, and privileged functions to build a permission matrix.
- Design server-side permission checks following default-deny and least-privilege principles.
- Test direct access paths, HTTP methods, API versions, resolvers, and background tasks.
- Record evidence, remediate findings, and maintain controls as functions or roles evolve.

## 1. What is function-level access?

Function-level access (access control at the function level) determines which actions an identity is permitted to perform in a system. A function can be viewing a report, creating an order, issuing a refund, locking an account, modifying configurations, exporting data, or managing users.

Authentication answers "who is the caller?". Function-level authorization answers "is the caller permitted to perform this action?". Object-level authorization answers "is the caller permitted to perform that action on this specific record?". These three questions are related but do not substitute for one another.

For example, a logged-in support agent authorized to view orders may still not be allowed to issue refunds. Even if the agent has refund permissions, they may be allowed to refund only orders within their assigned team or scope. Therefore, systems typically must verify both function permissions and object permissions within the same request.

Broken Function Level Authorization (BFLA) occurs when an application fails to enforce proper permission rules at the function level. Low-privilege users can directly call endpoints or operations intended for administrators, privileged staff, or another role. This flaw commonly appears when the backend merely hides UI buttons, relies on URL naming, or assumes users will not discover the endpoint.

## 2. Distinguishing BFLA from other access control flaws

| Concept | Question checked incorrectly | Example |
|---|---|---|
| Broken Function Level Authorization (BFLA) | Is this identity permitted to invoke the function? | A regular user calls `/admin/users/export` even though only admins may export data |
| Broken Object Level Authorization (BOLA/IDOR) | Is this identity permitted to act on the specific object? | An employee views another customer's order by swapping `orderId` |
| Broken Object Property Level Authorization (BOPLA) | Is this identity permitted to read or modify a specific field? | A user submits `role=admin` in a profile update request |
| Authentication failure | Is the identity properly verified? | An administrative endpoint accepts unauthenticated requests |
| Session/token weakness | Are sessions or tokens properly protected and verified? | Expired tokens remain accepted or tokens can be forged |

A single request can exhibit multiple flaws simultaneously. For example, an admin endpoint lacks function-level permission checks (BFLA), returns data across all tenants (BOLA), and permits modifying `isAdmin` (BOPLA). During analysis, record each missing control layer to choose the right mitigations.

## 3. Functional surface to inventory

Endpoints containing the word `admin` are not the only privileged functions. Sensitive functions can reside in ordinary APIs, GraphQL resolvers, RPCs, webhooks, internal interfaces, background tasks, or support flows.

Functional groups typically requiring review:

- **Identity administration:** creating, locking, unlocking, or deleting accounts; resetting MFA; modifying roles or groups.
- **Configuration administration:** modifying policies, feature flags, domains, endpoints, keys, or system parameters.
- **Financial:** issuing refunds, adjusting balances, cancelling transactions, modifying payment information.
- **Data:** exporting, downloading, bulk deleting, querying reports, or accessing sensitive data.
- **Operations:** deploying, rerunning jobs, viewing privileged logs, changing service states, or triggering maintenance tasks.
- **Customer support:** accessing profiles, impersonating support sessions, altering details, or acting on behalf of users.
- **Integrations:** managing API keys, webhooks, OAuth clients, service accounts, and third-party application permissions.
- **Security:** managing policies, allowlists, trusted devices, signing keys, and control configurations.

For each function, identify who may invoke it, under what conditions, over which data scope, and whether the action produces irreversible impacts.

## 4. Common causes of BFLA

| Cause | Symptom | Risk |
|---|---|---|
| Hiding functions only in the UI | Admin buttons hidden while endpoint still accepts requests | Users call APIs directly, bypassing the UI |
| Missing server-side permission checks | Backend verifies only token or login state | Any authenticated account can invoke the function |
| Relying on names or paths | Backend assumes `/admin/` is solely for admins | Aliases, new routes, or old endpoints remain unprotected |
| Inconsistent permission checks | One controller checks roles while another forgets | Gaps in new features or secondary branches |
| Uncontrolled HTTP methods | GET is protected while POST, PUT, PATCH, or DELETE lack matching policies | Same function can be invoked via another method |
| Forgotten legacy API versions | V2 is protected while V1 remains active | Old endpoints become bypass paths |
| Overly broad default permissions | New users or service accounts receive privileged default roles | Privileges exceed actual needs |
| Confusing roles with permissions | Checking only role name without scope and conditions | Staff with the right role name access out-of-duty functions |
| Background tasks lacking verification | Jobs or message handlers trust user-supplied data | Callers indirectly trigger privileged actions |
| Incorrect permission-decision caching | Cache shared across users or tenants | One user's permissions apply to another |

## 5. Permission models at the function level

### 5.1. Roles and granular permissions

Role-Based Access Control (RBAC) assigns permissions through roles. For example, `support_agent` holds `order.read.assigned`, `finance_operator` holds `payment.refund`, and `platform_admin` holds privileges to administer certain platform settings.

Do not let bare role names serve as vague rules everywhere. Define granular permissions by action and resource, for example:

- `user.read.basic`
- `user.disable`
- `order.read.assigned`
- `order.cancel`
- `payment.refund`
- `report.export.sensitive`
- `security.policy.update`

A role may bundle multiple permissions. Each permission needs a documented meaning, owner, applicability conditions, and approval process. When constraints must evaluate attributes such as tenant, group, region, transaction limit, or time, combine Attribute-Based Access Control (ABAC) or equivalent policies.

### 5.2. Function and role matrix

Abbreviated matrix example:

| Function | Customer | Support agent | Finance operator | Platform admin |
|---|---:|---:|---:|---:|
| View own profile | Allow | Not by default | Not by default | Per duty |
| View assigned orders | No | Allow | As needed | Per duty |
| Cancel pending order | Conditional | Per procedure | Not by default | Per duty |
| Issue refund | No | No by default | Allow within limit | Per approval |
| Export sensitive report | No | No | Within scope | Per duty and audit |
| Modify security policy | No | No | No | Allow via privileged workflow |
| Manage admin accounts | No | No | No | Separated duties and approval |

The matrix must reflect actual business rules. "Per duty" or "conditional" must be concretized in policies: data scope, limits, state, dual approval, duration, or access reason. Avoid using one omnipotent admin role for all operations.

### 5.3. Access decision rules

An allow decision should evaluate at a minimum:

1. Authenticated and currently valid identity.
2. Specific permission for the requested action.
3. Data or object scope the caller is permitted to act upon.
4. Business conditions such as state, limits, tenant, time, or approval.
5. Risk context when required, such as device, network, MFA, or sensitivity level.

If policies cannot be determined or the authorization service errors, the system must fail safely by denying. Never default to allow merely because permission lists failed to load.

## 6. Inventory and review procedure for function-level access

### Step 1 — Gather the list of functions and endpoints

Combine API specifications, routes/controllers, gateways, GraphQL schemas, RPC definitions, UIs, job schedulers, and message consumers. Cross-check documentation against code and deployed configurations.

For each entry point, record:

- Method and path, or operation/resolver name.
- API version, service, and environment.
- Business function and sensitivity level.
- Required identity: user, service account, client, or webhook.
- Specific required permissions and object scope.
- Technical owner and business owner.
- Impact of the action: read, write, delete, export, transfer funds, or change configuration.

Do not look solely for routes prefixed `/admin`. Sensitive functions can carry ordinary names such as `/users/{id}/status`, `POST /reports/export`, or mutation `approvePayment`.

### Step 2 — Classify functions

Group by impact and data: public, regular user, personal data, financial, operational, administrative, and security. Flag privileged actions, bulk operations, irreversible actions, and actions capable of granting additional permissions.

Functions that grant permissions, export data, issue refunds, perform bulk deletions, or alter security configurations usually warrant deeper review due to broad impact or low reversibility.

### Step 3 — Define expected policies

For each function, answer:

- Who is permitted to call it and for what business reason?
- Which permissions are mandatory? Are roles, permissions, attributes, or approvals required?
- On what scope may the caller operate: self, group, tenant, region, or system-wide?
- Are there conditions on object state, limits, time, or MFA?
- Is separation of duties between requester and approver required?
- If information is missing or the policy service errors, how does the system respond?

Document expected policies clearly before testing. Never infer expected permissions from the application's current behavior, as that behavior may be the exact flaw to uncover.

### Step 4 — Inspect every entry path

Inspect primary routes, aliases, legacy routes, API versions, alternate methods, internal endpoints, GraphQL resolvers, RPC methods, webhooks, and background tasks. Verify middleware or policies apply at the proper server-side execution point.

Test scenarios:

- Unauthenticated user.
- Authenticated user lacking permission.
- User with permission belonging to another tenant or group.
- Service account with read permission attempting write operations.
- Permission recently revoked while old tokens or caches remain active.
- Function called via legacy API or internal path.
- Request using a different method, content type, or encoding for the same operation.

### Step 5 — Check object-level and property-level permissions

After verifying function permissions, separately check permissions on individual records and data fields. A caller with `order.read` may not view every order; a caller with `user.update` may not edit `role`, `isAdmin`, or `accountStatus`.

Do not let endpoint role checks replace tenant, owner, assignment, or field-level policies. Both layers must be enforced server-side and tested separately.

### Step 6 — Inspect asynchronous tasks and indirect privileges

If an API enqueues a message or job, record the initiating identity and required permissions for downstream execution. Workers must not trust client-passed fields such as `requestedByRole=admin`. Message data must have authenticated provenance, integrity checks, and linkage to an authorized request.

For privileged tasks, consider issuing a signed command or server-stored request record binding actor, scope, timestamp, reason, and approval. Workers verify permissions and state before executing, rather than trusting a message solely because it sits in a queue.

### Step 7 — Verify auditing and traceability

For sensitive functions, record actor, action, target, outcome, timestamp, correlation ID, source, and business reason when needed. Log denials as well to detect probing of privileged functions. Logs must not contain tokens, passwords, card data, or unnecessary sensitive payloads.

### Step 8 — Document, remediate, and retest

Each finding must record endpoint/operation, tested role, expected policy, sanitized request, response, server-side evidence, impact, severity, owner, and remediation deadline. After fixing, rerun both allow and deny cases, checking related versions and alternate call paths as well.

## 7. Server-side controls

### 7.1. Enforce policy at trusted points

Every request must undergo permission checks at the backend or an authoritative policy layer. The UI may hide or disable buttons to improve usability, but it is never a security boundary.

Pseudocode example:

```text
function refundPayment(request, actor):
    requireAuthenticated(actor)
    requirePermission(actor, "payment.refund")

    payment = loadPayment(request.paymentId)
    requireCanAccessPayment(actor, payment)
    require(payment.status == "captured")
    require(payment.amount <= actor.refundLimit)
    requireApprovalIfRequired(actor, payment)

    recordAudit(actor, "payment.refund.requested", payment.id)
    return executeRefund(payment)
```

This illustrates the logic only. Production applications must handle transactions, duplicate submission prevention, concurrency, provider errors, and intermediate states to prevent double refunds or inconsistent state writes.

### 7.2. Least privilege and deny by default

- Grant permissions strictly matching needed functions; avoid broad roles just to clear access errors.
- Separate read, create, update, delete, approve, and admin permissions.
- Scope by tenant, team, assignment, or resource.
- Default to deny when no matching policy exists.
- Revoke permissions promptly upon job changes, group transfers, or account state changes.
- Restrict service accounts and workers strictly to their tasks.
- For high-risk operations, require step-up authentication, dual approval, or short-lived grants.

### 7.3. Consistency across methods and routes

A single function may be reachable through multiple methods or endpoints. For example, `GET /users/export`, `POST /users/export`, `POST /reports/generate`, or a GraphQL mutation may trigger the same data export. All entry points must enforce matching policies.

Never assume `OPTIONS`, `HEAD`, method overrides, route aliases, or internal endpoints carry no security impact. Determine actual framework and gateway behavior; ensure no unintended method accidentally invokes the function.

### 7.4. Authorization in GraphQL and RPC

GraphQL usually exposes a single shared endpoint, making protection on `/graphql` alone insufficient. Check permissions at resolvers, mutations, and sensitive fields. A single query can invoke many resolvers; each resolver must verify required permissions and scopes.

For gRPC or RPC, check permissions per method and message resource. Verify interceptors apply uniformly while keeping business-level checks inside service methods. Never infer permissions from package or service names.

## 8. Illustrative permission configuration example

A policy may describe permissions by function and scope. Exact structure depends on the framework or policy engine:

```yaml
permissions:
  - name: order.read.assigned
    description: Read orders assigned to the support agent
    resource: order
    action: read
    scope: assigned

  - name: payment.refund
    description: Request a refund within the operator limit
    resource: payment
    action: refund
    scope: approved-merchant
    conditions:
      - payment.status == captured
      - payment.amount <= actor.refund_limit

  - name: security.policy.update
    description: Update security policy after privileged approval
    resource: security-policy
    action: update
    scope: platform
    conditions:
      - actor.has_mfa == true
      - approval.required == true
```

Do not use this illustrative configuration directly as a policy engine. Verify how your system parses, evaluates, and tests each condition; if a policy is unrecognized or lacks attributes, the outcome must fail closed by denying.

## 9. Testing strategy for function-level access

### 9.1. Test matrix

Create test accounts for each role and several scopes. For each function, test at least:

| Scenario | Identity / context | Expected outcome |
|---|---|---|
| Unauthenticated | No valid session or token | Denied; typically 401 or appropriate challenge mechanism |
| Authenticated without permission | Regular user calls administrative function | Denied; typically 403 or 404 per resource disclosure policy |
| Function permission with wrong scope | Support agent accesses unassigned order | Denied per object/scope policy |
| Permission and valid scope | Finance operator refunds valid transaction within limit | Allowed and audited |
| Permission with unmet condition | Transaction not captured or exceeds limit | Denied with appropriate reason logged |
| Revoked permission | Stale token or cache after role removal | Denied within committed revocation window |
| Alternate call path | Legacy API version, alias, other method, or resolver | Identical policy; no bypass path |
| Asynchronous task | Forged message or request lacking approval | Worker denies and logs event |

Exact HTTP status codes may depend on design. What matters is preventing unauthorized execution and preventing data leaks in responses. Avoid returning 404 arbitrarily if doing so blinds monitoring or masks misconfigurations; apply a consistent policy.

### 9.2. Negative testing

Negative testing verifies unauthorized users are truly denied. On an administrative endpoint, use a regular user account and send requests directly to the backend without relying on the UI. Then check logs and data state to confirm no operation occurred.

Illustrative example in a test environment:

```bash
curl -i \
  -H "Authorization: Bearer $USER_TOKEN" \
  -H "Content-Type: application/json" \
  -X POST \
  https://test.example.invalid/api/admin/users/export \
  -d '{"format":"csv"}'
```

`USER_TOKEN` is a variable holding a low-privilege test account token; never record real tokens in shell history, logs, or documentation. The `.invalid` hostname is illustrative. Send requests only to authorized test systems within scope.

After the request, verify:

- The backend denied it due to missing appropriate permissions.
- No export file, job, message, or side effect was created.
- No sensitive data was returned in body, headers, or error messages.
- Logs recorded actor, function, denial outcome, and correlation ID without containing the token.
- Accounts with appropriate permissions can still use the function per policy.

### 9.3. Regression testing

When adding endpoints or altering routes, add permission test cases to the pipeline. Test primary roles, scopes, object states, API versions, and resolvers. Use dedicated policy tests to detect routes lacking declared permissions or unused permissions.

## 10. Prioritizing findings for remediation

| Severity | Examples | Action |
|---|---|---|
| Critical | Regular users can alter roles, access platform admin, issue bulk refunds, or export broad sensitive data | Restrict function, preserve logs, assess impact, and address related permissions/sessions immediately |
| High | Lower roles can invoke administrative functions or out-of-limit financial actions | Block call path, fix server-side policy, audit similar endpoints, and retest |
| Medium | An old API version or secondary route lacks permission checks with limited data scope | Remove or protect route, add regression tests, and update inventory |
| Low | Incomplete permission matrix or owner docs with no evidence of privilege bypass | Complete policy, owner, and verification plan |

Evaluate based on exploitability, data scope, reachable privileges, and business impact. If logs or test coverage are missing, note the uncertainty rather than assuming zero impact.

## 11. Maintaining controls across the development lifecycle

- Every new API, resolver, RPC method, and job must declare expected permissions.
- Review permission changes alongside code and API contract reviews.
- Maintain a role-permission matrix with owners and approval workflows.
- Automatically detect routes or operations missing policies.
- Run negative tests in CI for sensitive functions.
- Monitor changes to roles, permissions, scopes, and privileged rights.
- Review permissions periodically and revoke unneeded access.
- Maintain procedures for temporary access, expiration deadlines, and auditing.
- Verify permission caching and sync delays upon permission changes.
- Place legacy endpoints on deprecation schedules and confirm shutdown.

## 12. Mistakes to avoid

**Hiding only UI buttons.** Users can send requests directly. Permissions must be checked on the server.

**Authenticating without authorizing.** A valid token proves identity, not permission to call every function.

**Checking roles at only one layer.** Gateways, controllers, resolvers, workers, and internal services can have different call paths. Protect at authoritative execution points and verify all entry points.

**Confusing BFLA with BOLA.** Someone may hold permission to call a function yet lack permission on a specific object. Check both layers.

**Believing routes containing `admin` protect themselves.** Path names are not authorization mechanisms. Any endpoint can execute privileged actions.

**Overlooking background tasks.** Workers can perform broadly privileged operations from user-triggered messages. Verify actor, scope, approval, and request integrity.

**Allowing when the policy service fails.** Systems must not fail open when unable to evaluate policies. Fail closed and emit operational alerts.

## 13. Function-level access review checklist

- [ ] Inventory of endpoints, methods, routes, resolvers, RPCs, and jobs is established.
- [ ] Each function has an owner, purpose, sensitivity level, and specific permissions.
- [ ] Role-permission matrix and scope conditions are approved.
- [ ] Backend enforces permission checks; UI supports only user experience.
- [ ] All API versions, aliases, methods, and alternate call paths are checked.
- [ ] GraphQL resolvers, RPC methods, webhooks, and workers have matching policies.
- [ ] Function permissions are separated from object and property permissions.
- [ ] Default deny applies when policies are missing or policy services fail.
- [ ] Least privilege, limits, MFA, and dual approval apply to high-risk functions.
- [ ] Negative tests confirm no side effects or data leaks occur.
- [ ] Audit logs capture actor, action, target, outcome, and correlation ID.
- [ ] Permission revocation, caching, and legacy APIs are tested.
- [ ] Findings record evidence, owner, deadline, and retest results.

## 14. Self-check

1. How does BFLA differ from BOLA? Can a single request exhibit both flaws?
2. Why does hiding administrative buttons in the UI fail to prevent unauthorized access?
3. Which sources must be cross-referenced to compile a complete function inventory?
4. If a finance operator holds `payment.refund` permission yet exceeds their limit, how should the system respond?
5. Why must GraphQL check permissions at resolvers or mutations rather than only at `/graphql`?
6. When an API enqueues an asynchronous refund job, what details must the worker verify before executing?
7. What evidence proves that negative testing genuinely prevented side effects?

## Conclusion

Function-level access ensures each identity invokes only functions aligned with its duties and business conditions. Preventing BFLA requires inventorying all entry points, defining clear permissions, enforcing policies server-side, checking scope and objects, protecting asynchronous tasks, and testing alternate call paths. Permission matrices, audit logs, and regression testing keep controls accurate as APIs and roles evolve.
