# Permission check

## Lesson objectives

An application can authenticate a user successfully and still allow them to view someone else's profile, modify resources outside their assigned scope, or invoke administrative functions. The root cause often lies in the permission check step: the system identifies the subject but makes the wrong decision about what that subject is allowed to do on a specific resource.

After this lesson, learners can:

- Distinguish identity authentication from access permission checking.
- Fully identify subject, action, resource, and context before making a decision.
- Design consistent permission checks across APIs, services, background jobs, and the data layer.
- Detect missing checks at the function, object, property, and tenant levels.
- Build test cases covering allowed permissions, denied permissions, and boundary scenarios.

## 1. What is a permission check?

A **permission check** is the step that determines whether a subject is permitted to perform an action on a resource within a specific context. The outcome is typically allow or deny. Decisions must be based on organization-defined access policies and the current state of the subject and resource.

For example, a user has logged into an order management system. Logging in proves only that the system authenticated the account. Before returning an order, the application must still verify whether the user is permitted to view that order, which tenant the order belongs to, whether the user holds the appropriate role, and whether the order's state permits the requested operation.

| Concept | Question to answer | Example |
|---|---|---|
| Authentication | Who is the subject? | Verify login session or token |
| Authorization (permission check) | What can the subject do on which resource? | User may view orders belonging to their assigned team |
| Session management | Is authentication evidence still valid? | Check expiration, revocation, and session state |
| Access auditing | Who requested which action and with what outcome? | Record accepted or denied permission-change requests |

Proper permission checks must execute where the action is performed. Hiding UI buttons keeps the experience clear but does not protect an API if the endpoint still accepts direct requests. Similarly, a gateway validating tokens does not automatically prove the backend service checked permissions on each individual object.

## 2. Modeling access decisions

Before writing check conditions, identify four fundamental groups of data:

1. **Subject:** the user, group, service account, workload identity, or application requesting the action.
2. **Action:** read, create, update, delete, approve, export, grant permission, or execute a business operation.
3. **Resource:** the record, order, file, project, function, API, tenant, or dataset requiring protection.
4. **Context:** tenant, resource state, timestamp, access source, authentication strength, device, environment, and relevant business conditions.

A decision can be expressed as:

```text
decision = authorize(subject, action, resource, context)
```

For example, `authorize(user-17, order.read, order-842, tenant-A)` must check whether the user has permission to read order 842, whether the order belongs to tenant A, and whether the current role's policy permits that action.

Do not rely on a single attribute such as `isAuthenticated=true` or `role=admin` to answer every request. A user may administer one project yet hold no administrative rights over another tenant. A service account may read an event queue yet be barred from modifying routing configurations.

## 3. Access control models

Models can be used individually or combined. Selection depends on how permissions and subject-resource relationships are structured.

| Model | How decisions are made | Suitable scenarios | Points to watch |
|---|---|---|---|
| DAC – Discretionary Access Control | Resource owner grants permissions to other subjects | Sharing files or documents per user | Must control re-sharing, inherited rights, and revocation |
| MAC – Mandatory Access Control | Centralized policy based on labels and classification levels | Environments with strict data classification rules | Labels and rules must be managed consistently |
| RBAC – Role-Based Access Control | Permissions bound to roles; users assigned roles | Systems with relatively stable functional groups | Overly broad roles or accumulating multiple roles can create excess privilege |
| ABAC – Attribute-Based Access Control | Decisions based on attributes of subject, resource, and context | Rules depending on tenant, department, sensitivity, or access conditions | Attributes need trusted sources, freshness, and validation |
| ReBAC – Relationship-Based Access Control | Permissions based on relationships between subject and resource | Documents, projects, collaborative groups, ownership or management ties | Must verify relationships and inheritance to avoid overly broad inferred access |

For example, RBAC might stipulate that role `order-reader` can read orders. ABAC adds the condition `resource.tenant_id == subject.tenant_id`. ReBAC might permit project managers to read orders linked to projects they oversee. Combining models expresses business policies more accurately, though overlapping rules that are difficult to verify should be avoided.

## 4. Checking permissions at the right level

A request may traverse multiple check layers. Each layer answers a different question.

### 4.1. Function-level

Checks whether the subject may invoke the function or endpoint. For instance, only users with `report.export` may call the report export function; only operations groups may access administrative endpoints.

Do not rely solely on route names or the user interface. Every path reaching the same function—including legacy APIs, internal endpoints, and gateway-routed tasks—must enforce equivalent policies.

### 4.2. Object-level

Checks whether the subject holds permission on the exact requested record or object. For instance, `order.read` does not mean a user can read every order in the system. Permissions must be verified on the specific order ID.

This is where Insecure Direct Object Reference / Broken Object Level Authorization (BOLA/IDOR) flaws frequently arise. Hard-to-guess IDs or UUIDs do not replace permission checks. API callers can swap IDs in URLs, queries, payloads, or bulk operation parameters.

### 4.3. Property-level

Checks which data fields the subject may view or modify. An employee may view customer contact details without being allowed to read internal notes, payment information, or sensitive identifiers. On updates, accept only an allowlist of modifiable fields; never bind entire payloads directly into business domain objects.

Filtering output data is just as critical as checking write permissions. APIs should construct responses containing only fields the subject is permitted to see, rather than returning full objects and expecting the UI to hide fields.

### 4.4. Tenant and data scope level

In multi-tenant applications, every query and operation must be scoped to a tenant verified from identity or trusted context. Never accept `tenant_id` from a request and treat it as valid by default. If a user may work across multiple tenants, verify membership and tenant-selection authority on every request.

Tenant constraints should apply consistently across APIs, services, data queries, caches, background jobs, attachments, exports, and reports. A query reading the right tenant while caching under keys missing the tenant can still leak data between customers.

## 5. Placing checks at the point of execution

A sound design may include multiple check layers, yet the final decision must be enforced at the component holding access to the resource or executing the action.

- **UI:** hide or disable unauthorized operations to prevent confusion. This is solely a user experience aid.
- **API gateway:** verify tokens, constrain routes, broad scopes, quotas, and edge policies.
- **Application or service:** verify function, object, property, and tenant permissions before executing actions.
- **Data layer:** constrain queries by tenant or owner; row-level security may serve as an additional defensive layer.
- **Workers and background jobs:** verify service identity, task origin, resource scope, and permissions at execution time.

Do not pass stale authorization decisions through a queue and assume they remain valid when a worker runs. A user's permissions may have been revoked between task creation and execution. Workers must verify service identity and appropriate business conditions while preserving provenance of the initiating subject.

## 6. Permission checking flow within a request

A processing flow may include these steps:

1. Verify token or session and establish a trusted subject context.
2. Identify the specific action the request intends to perform.
3. Load the resource from a valid data scope, avoiding global lookups followed by UI filtering.
4. Resolve tenant, ownership relationships, roles, and required attributes from trusted sources.
5. Evaluate policy; if critical data is missing or the policy service is unavailable, fail closed by denying.
6. Execute the action after checks succeed, within an appropriate transaction boundary to prevent state changes between check and use.
7. Log decisions at the necessary level, including subject, action, resource, outcome, and correlation ID.

Pseudocode example:

```typescript
async function readOrder(request, principal) {
  const order = await orders.findById(request.params.orderId);
  if (!order) {
    return notFound();
  }

  const context = {
    tenantId: principal.activeTenantId,
    authenticationLevel: principal.authenticationLevel
  };

  const allowed = await policy.authorize({
    subject: principal,
    action: "order.read",
    resource: order,
    context
  });

  if (!allowed) {
    return forbidden();
  }

  return orderPresenter.forPrincipal(order, principal);
}
```

This code illustrates the flow only. In multi-tenant applications, queries fetching objects should be tenant-scoped from the outset or paired with explicit tenant checks before returning data. `orderPresenter` must also filter properties by permission. Never use status codes or error formats to reveal the existence of out-of-scope resources.

Tenant-scoped query example:

```sql
SELECT order_id, status, created_at, total
FROM orders
WHERE order_id = :order_id
  AND tenant_id = :trusted_tenant_id;
```

`trusted_tenant_id` must come from verified context and membership policies, never directly from an unchecked request field.

## 7. Default policy and error handling

A core principle is **deny by default**: permit an action only when an explicit rule allows it. If no policy is found, required attributes cannot be read, relationships are undetermined, or the authorization service errors, the system must deny safely and log appropriate technical reasons.

Distinguish outcomes:

- **Allow:** policy permits the action and all mandatory conditions are met.
- **Deny:** a deny rule applies or the subject fails conditions.
- **Indeterminate/error:** unable to decide due to missing data or service failure; must be treated as deny for protected operations.

If both allow and deny rules apply, define a deterministic precedence order. A common approach is explicit deny taking precedence, though the system must document and test actual evaluation behavior. Never let outcomes depend on arbitrary policy list ordering.

Never let permission-check errors default to allow. For example, if a policy service times out and the application proceeds because it "received no deny command," that is a fail-open bug. For sensitive operations such as exporting data, granting permissions, or deleting resources, check failures must block the action until re-evaluation succeeds.

## 8. Scenarios that commonly distort decisions

### 8.1. Inherited permissions and role accumulation

A user can acquire permissions from direct roles, groups, projects, tenants, or parent groups. Define how permissions combine, how conflicts resolve, and when updates take effect upon leaving a group. Checking only a single direct role can miss inherited privileges.

### 8.2. Resource state transitions

Permissions can depend on state. A draft author can edit before submitting for review; after approval, only another group may make edits. Permission checks must incorporate business state and enforce state transitions per defined rules.

### 8.3. Race conditions and TOCTOU

If permissions are checked and execution is delayed, ownership or permissions may change in the meantime. For sensitive operations, check and update within the same transaction or use version conditions to detect concurrent modifications. Never rely on stale object copies after permissions are revoked.

### 8.4. Caches and policy versions

Caching permission decisions improves performance but introduces risk if cache keys omit subject, action, resource, tenant, or policy version. When permissions are revoked, stale caches can continue granting access. Set appropriate TTLs, invalidation mechanisms, and test post-change behavior.

### 8.5. Service identities and acting on behalf of users

A broadly privileged service account can become a confused deputy if it receives user requests and exercises its own privileges without verifying the caller's permissions. Services must distinguish workload permissions from user-delegated permissions, constrain token scopes, and propagate subject context verifiably.

## 9. Example: checking permissions to update an order

A retail system defines three roles: sales associate, store manager, and platform administrator. Sales associates may view and update certain fields of orders assigned to their store. Store managers may approve order cancellations within their store's scope. Platform administrators manage system configuration without automatically holding rights to view all customer data.

A `PATCH /orders/{id}` request must check:

1. Token is valid and identity is verified.
2. Subject holds `order.update` permission per role or work relationship.
3. Order belongs to a tenant and store the subject is authorized to access.
4. Modified fields lie within the role's allowlist; fields such as `tenant_id`, `approved_by`, and `payment_state` cannot be altered arbitrarily.
5. Order state allows the requested transition.
6. If the change is an approval or cancellation, the subject satisfies additional conditions and may require step-up authentication.
7. Outcome is audited with order ID, action, subject, result, and request ID, avoiding unnecessary sensitive content.

Test cases should cover an associate editing their own store's order, an associate attempting to edit another store's order, a manager approving within scope, a manager approving out of scope, a user modifying prohibited fields, and a user sending requests after permission revocation.

## 10. Testing permission checks

Testing must verify both allowed and denied cases. Do not test solely that an administrative account succeeds.

| Test category | Test case | Expected outcome |
|---|---|---|
| Unauthenticated | Call login-required endpoint without session or token | Denied; no protected data returned |
| Function | Regular user calls administrative endpoint | Denied |
| Object | User swaps ID to someone else's resource | Denied or non-disclosing response for out-of-scope resources |
| Property | Submit additional unmodifiable fields | Fields rejected/stripped or request denied per policy |
| Tenant | User alters tenant ID in request | Access limited to verified and authorized tenants |
| Inherited role | User holds permissions via group or project | Result matches defined inheritance policy |
| Revocation | Revoke role or relationship then resend request | New request denied within published effective window |
| Policy error | Policy service timeout or missing required attribute | Fail closed; operational log recorded |
| Cache | Change permissions while old decision is cached | Cache invalidated or expires within deadline |
| Background task | Worker processes task after initiator's permissions changed | Handled per defined execution-time policy |
| Bulk access | Export, search, report, or bulk update | Every record in result set lies within permission scope |

Use a subject–action–resource–context matrix to generate test cases. Each critical rule should have at least one allow case, one deny case, and one boundary case. For multi-tenant apps, always maintain test data across two distinct tenants to detect cross-tenant access.

Abbreviated matrix example:

| Subject | Action | Resource | Context | Outcome |
|---|---|---|---|---|
| Store A employee | `order.read` | Order A-10 | Tenant A | Allow |
| Store A employee | `order.read` | Order B-20 | Tenant B | Deny |
| Store A manager | `order.cancel` | Order A-10 | Order in cancellable state | Allow |
| Store A manager | `order.cancel` | Order B-20 | Tenant B | Deny |
| Store A employee | `order.approve` | Order A-10 | Lacks approval permission | Deny |

## 11. Logging and monitoring permission decisions

Authorization logs help investigate privilege abuse and detect policy bugs. Depending on sensitivity and system load, record these minimum fields:

- Timestamp and request correlation ID.
- Internal subject ID or workload identity.
- Action and resource type; include resource ID when traceability is required.
- Related tenant or access scope.
- Allow/deny/error outcome and safe rule code or reason.
- Policy version and decision-enforcing component.

Never log access tokens, passwords, session cookies, secrets, or full resource data. Restrict log read access and protect audit data integrity. Monitor indicators such as repeated denials across many resources, unusual role changes, cross-tenant attempts, bulk exports, and spikes in policy errors.

## 12. Illustrative policy example

The YAML below describes a simple rule for reading orders. This is illustrative data; actual syntax must match your system's policy engine.

```yaml
policy_id: order-read-same-tenant
action: order.read
resource_type: order
effect: allow
conditions:
  - subject.authenticated == true
  - subject.status == active
  - subject.tenant_id == resource.tenant_id
  - subject.permissions contains order.read
default_effect: deny
audit:
  log_decision: true
  include:
    - subject_id
    - action
    - resource_id
    - tenant_id
    - decision
    - policy_id
```

This rule is only part of a complete policy. The system still needs to verify the origin of `tenant_id`, how `permissions` are computed, account status, per-object permissions, output property filtering, and error handling when conditions cannot be evaluated.

## 13. Review checklist

Before releasing a feature or API to production, confirm:

- [ ] Subject, action, resource, and required context are identified.
- [ ] Authentication and authorization are separated; successful login does not grant access automatically.
- [ ] Permission checks exist at function, object, property, and tenant levels where appropriate.
- [ ] Permissions come from trusted sources; client-declared roles, owners, or tenant IDs are never trusted.
- [ ] Policies default to deny and handle errors fail-closed.
- [ ] All call paths, including legacy APIs, background tasks, and bulk operations, are protected.
- [ ] Inherited permissions, relationships, conflicts, and revocation are clearly defined.
- [ ] Caches and transactions do not permit stale permission decisions.
- [ ] Data queries and caches are scoped by tenant or appropriate boundary.
- [ ] Tests cover allow, deny, cross-object, cross-tenant, and boundary scenarios.
- [ ] Decision logs are sufficient for investigation without containing secrets or excessive data.
- [ ] Policy owners, review processes, and periodic verification evidence exist.

## 14. Conclusion

Permission checks ensure an identity executes only appropriate actions on resources within its granted scope. Checks must evaluate subject, action, resource, and context together; span function, object, property, and tenant levels; and execute on the server and at action-performing components. Default-deny policies, testing both allow and deny cases, handling inheritance and revocation, and controlled decision logging reduce unauthorized access risks and preserve system trust boundaries.
