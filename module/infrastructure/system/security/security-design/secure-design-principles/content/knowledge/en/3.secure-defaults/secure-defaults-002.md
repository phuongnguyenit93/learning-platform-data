# Deny When Not Explicitly Permitted

## 1. Why Is "Deny by Default" a Foundation of Secure Design?

In secure system design, **deny by default** (also known as *default deny*) means **an action is only executed when an explicit allow rule exists and all conditions of that rule are verified successfully**. When no rule is found, authorization data is insufficient, identity is unverified, or verification encounters an error, the system never assumes the caller is permitted.

This principle is part of **secure defaults**: the initial state of a system must protect resources even when a deployer has not finished configuring everything. It pairs with **least privilege**, **defense in depth**, and **fail secure** to minimize unintended access paths.

Example: an order management service exposes `GET /orders/{id}`. A signed-in customer sends a request to view an order. The system should only return data after verifying that the user has permission to view **that exact order**, within the **right organization/customer scope**, at the **time of the request**. The existence of the endpoint, successful authentication, or a role named "user" is not enough to grant read access to all orders.

After this lesson, you can:

- Explain why the **absence of an allow policy** must result in **denial**.
- Distinguish **authentication** (who is calling) from **authorization** (what can be done to which resource).
- Identify permission enforcement points across **trust boundaries**, especially in APIs, internal services, and data stores.
- Design explicit allow rules for users, roles, operations, and resources; preserve safe defaults when new endpoints or roles are added.
- Handle missing data, dependency errors, timeouts, or corrupted configurations without accidentally **opening access**.
- Write a test suite proving default-deny behavior and evaluate decisions before deployment.

## 2. Understanding "Conditional Allow" Behavior Precisely

Suppose a system has policy set `P`, caller `S`, action `A`, resource `R`, and context `C`. From a design standpoint:

\[
\operatorname{Permit}(S,A,R,C)
=
\begin{cases}
\text{true}, & \text{when an allow rule applies and all conditions are satisfied}\\
\text{false}, & \text{in all other cases}
\end{cases}
\]

This is a **behavioral model**, not production code. When multiple policies combine, conflict resolution must be clearly defined: for instance, **explicit deny takes precedence**, allow rules apply only within their defined scope, and any "not applicable," "indeterminate," or "evaluation error" result must never be treated as permission.

| Policy Evaluation Result | Meaning | Enforcement Decision |
| --- | --- | --- |
| **Permit** | Clear allow evidence with all conditions satisfied | Execute only the authorized action |
| **Deny** | Policy actively denies | Deny |
| **Not applicable** | No rule applies | Deny |
| **Indeterminate** | Missing data, unreadable config, or evaluation error | Deny the protected operation; log the error for investigation |

**Deny by default does not mean "forbid everything."** If a public endpoint genuinely needs to allow unauthenticated users, create an **explicit public allow rule**, limiting both actions and returned data. The key is that *the system owner actively defines exceptions*, rather than treating anything unlisted as automatically open.

### Authentication Differs from Authorization

| Question | Authentication | Authorization |
| --- | --- | --- |
| What does the system determine? | Identity or origin of the request | Permission to perform a specific operation |
| Typical evidence | Valid session, verified token, workload identity | Role, permissions, ownership relation, tenant, resource state, policy |
| Enough to read an order? | No | Requires permission checks on the specific order |
| When data is missing? | Do not treat as verified identity | Do not grant permission |

Being "logged in" is only part of the decision and must never replace per-resource permission checks.

## 3. From Secure Defaults to Policy Design

A good policy specifies **who** can perform **which action**, on **which resource type and specific resource**, **under what conditions**, and **who is responsible for approving it**.

Example for a multi-tenant store platform:

| Caller | Action | Resource | Allow Conditions | Conditions Not Met |
| --- | --- | --- | --- | --- |
| Customer | View order | Customer's order | Authenticated, matching tenant, owner of the order | Deny |
| Support agent | View necessary data | Assigned order | Has support permission, matching tenant, active assignment | Deny |
| Payment processor | Record payment | Reconciled order | Verified event source, scoped service permission, valid state transition | Deny |
| Warehouse staff | Update shipment | Assigned order | Valid warehouse permission, matching warehouse/tenant, permitted state | Deny |
| Newly created account | System administration | Any admin resource | No default allow rule | Deny |

Note the difference between **role-based access** (*RBAC*: e.g., support agent has the ability to view cases) and **attribute/relationship-based access** (*ABAC* or ownership checks: e.g., only view assigned orders within the same tenant). Role alone is usually insufficient to authorize record-level access. Systems can combine multiple conditions using **all-must-pass (AND)** logic.

Several default choices should be reflected directly in the architecture:

1. **New users:** no sensitive permissions; assign only a minimal role via a controlled process.
2. **Unknown roles or permissions:** never treat them as a "standard role" or inherited permission.
3. **New endpoints:** never automatically public simply because a developer forgot to add the endpoint name to a permissions table.
4. **New resources:** assign initial ownership scope and access policies; never leave them empty and accept all callers.
5. **Service accounts:** grant only the API, data, and network permissions needed for the job; never inherit system-wide admin rights.
6. **Test environments:** demo or debug settings must not carry over intact to production.

Authorization rules must be managed as part of the **security contract** shared across design, development, testing, and operations.

## 4. Placing Permission Checks at Trust Boundaries

An authorization decision is meaningful only when **enforced where the action can actually be prevented**. Do not rely solely on hiding UI buttons, "internal" endpoint names, private IP addresses, or a reverse proxy as the sole guarantee.

```mermaid
flowchart LR
    U[User or calling service] --> G[API Gateway]
    G --> A[Application]
    A --> P{Check permission for action and resource}
    P -->|Permit, conditions met| D[(Data / business logic)]
    P -->|Deny, no rule, error| X[Deny + safe logging]
    D --> O[Return only permitted data]
```

Notable **trust boundaries**:

- **Client → API:** tokens may be forged, expired, or lack object-level permission; the server must verify and authorize.
- **API → downstream service:** user identity does not automatically become a service's permission. The target service must verify the caller and accepted action scope; if delegation is used, specify who delegates to whom, which permissions, and expiration.
- **Application → database:** query accounts need minimal permissions. Appropriate data constraints or row-level security can serve as an additional layer; never assume the DB alone replaces all business checks.
- **External system → webhook:** verify appropriate signatures or authentication methods, context, and source permissions before altering state. A cryptographically valid signature can still represent an invalid business state.

**Defense in depth** limits damage when one control is misconfigured; the primary authorization policy at the business execution layer must still be clearly defined. For example, even if the gateway mistakenly lets a request through, the API still denies access to an order belonging to a different tenant.

## 5. Implementation Approach: "Unknown" Must Also Deny

The pseudocode below illustrates a **centralized permission check**. Identity must come from a verified authentication layer; order attributes must be loaded server-side without trusting client-supplied `owner_id` or `tenant_id` values.

```python
def can_read_order(principal, order, policy_service):
    # Incomplete authentication info: do not grant permission.
    if principal is None or not principal.authenticated:
        return False
    if order is None or principal.tenant_id is None:
        return False

    # Enforce tenant scope strictly.
    if principal.tenant_id != order.tenant_id:
        return False

    # Policy service returns an explicit decision;
    # only an explicit Permit value allows proceeding.
    try:
        decision = policy_service.evaluate(
            subject=principal,
            action="orders.read",
            resource=order,
        )
    except Exception:
        # Must log the error to operational observability
        # with sensitive details stripped at the appropriate layer.
        return False

    return decision == "Permit"


def get_order(request, order_id):
    principal = authenticate_request(request)
    if principal is None:
        return response(401)

    order = order_repository.find_by_id(order_id)
    if order is None:
        return response(404)

    if not can_read_order(principal, order, policy_service):
        # Can return 404 to reduce resource-existence disclosure
        # if the API policy agrees on that behavior.
        return response(403)

    return response(200, data=serialize_permitted_fields(order))
```

This is **behavioral illustrative code**, not a complete library. Production implementations must standardize error types, observability, data access scoping, write concurrency handling, and permission decision caching. When updating resources, never authorize against stale state and write against new state without protecting consistency; use appropriate transactions, constraints, or concurrency controls.

### Avoiding Grants Caused by Data Types or Default Values

A common anti-pattern:

```python
# WRONG: If status is not "blocked", open access.
if user.status != "blocked":
    allow_access()

# WRONG: When policy service returns None, default to "pass".
decision = policy_service.evaluate(...) or "Permit"
```

If `user.status` is `None`, `pending`, missing, or a new value the code does not yet recognize, the code above can grant access erroneously. A stricter design is:

```python
# PRINCIPLED: permit only when all valid states hold.
if (
    user.status == "active"
    and session_is_valid(user)
    and has_explicit_permission(user, "orders.read", order)
):
    allow_access()
else:
    deny_access()
```

Additional checks such as tenant verification, resource status, and data scoping belong inside `has_explicit_permission` or equivalent control components. **Never use a condition meaning "not forbidden" in place of "explicitly permitted."**

### Public Access Must Also Be Explicit

Suppose an API exposes `GET /catalog/public` for unauthenticated visitors. Do not define "all GET requests are public"; instead, enumerate permitted public routes/methods and limit data:

```yaml
# Illustrates policy intent; actual syntax depends on framework.
default_decision: deny
public_routes:
  - method: GET
    path: /catalog/public
    response_scope: published_items_only
protected_routes:
  - method: GET
    path: /orders/{id}
    permission: orders.read
    resource_scope: same_tenant_and_owner_or_assignment
```

When adding `POST /catalog/public` or `GET /orders/export`, the new route **must not inherit public access** from similarly named routes. Proper configuration also depends on each framework's path matching, rule precedence, and HTTP method controls.

## 6. Safe Defaults When Components Fail

**Fail secure** is the behavior of preserving security conditions when errors occur. Denials caused by errors may require a different message than denials due to missing permissions: operations must know an outage occurred, while users do not need internal details.

| Situation | Dangerous Behavior | Secure Behavior |
| --- | --- | --- |
| Policies not loaded after deploy | Temporarily let all requests pass | Refuse protected operations; report config error |
| Authorization service timeout | Treat timeout as Permit | Do not grant access; handle error and alert |
| Token missing tenant claim | Assume system-wide default tenant | Deny requests requiring a tenant |
| New rule does not match route | Apply nearest public rule | Deny because no rule matches |
| Permission cache unreadable | Fall back to broader permissions to continue | Deny or use only still-valid permission evidence per approved policy |
| Account revoked while cache holds Permit | Continue granting indefinitely | Design TTL, refresh, cache invalidation, and bounded revocation windows |
| Webhook event unverifiable | Accept to avoid "losing transactions" | Do not change state; hold pending verification or reject per workflow |
| Record owner undetermined | Any logged-in user can view | Deny and route to data remediation |

During an outage, an API may return **503 Service Unavailable** instead of **403 Forbidden** to indicate the authorization dependency is down; the business decision remains **not executing the operation**. When unauthenticated, **401 Unauthorized** is usually appropriate. When authenticated with insufficient permission, **403 Forbidden** is usually appropriate; **404 Not Found** may be used per policy to reduce leaking resource existence. Choose error codes consistently without leaking sensitive data.

Approved public operations may continue when a separate authorization engine fails, **only if an independent public policy is explicitly defined and verifiable**. That differs from automatically allowing all operations when authorization loses connectivity.

## 7. Special Cases: Exceptions, Temporary Access, and "Break-Glass"

In operations, emergency access (*break-glass*) is sometimes needed—for example, to recover from an incident locking regular admins out. This is a **pre-designed exception**, not a branch that skips authorization on errors.

A controlled approach typically includes: pre-defined eligible activators, strong authentication, minimal scope and duration, recorded justification, monitoring of sensitive actions, and post-use review. Never turn emergency access into a permanent shared account or open access to all requests on error.

For **temporary delegation**, specify expiration, data scope, specific actions, revocation mechanisms, and handling when expiration info is missing. Expired rights or rights with unverifiable validity must be denied.

## 8. Tests Proving the System Denies by Default

A test suite that only exercises authorized users is insufficient. You must test **missing permissions**, **missing data**, **new access paths**, and **policy evaluation failures**. Below are suitable cases for an order management API:

| Test Case | Input / Scenario | Expected Result |
| --- | --- | --- |
| 1. No session | Call protected endpoint without valid identity | No read/write; 401 or per API contract |
| 2. Valid owner | Customer A reads A's order in same tenant with permission | Permit; return only allowed fields |
| 3. Swap order ID | Customer A tries to read B's order | Deny, do not leak order details |
| 4. Cross-tenant | Staff has right role but order belongs to another tenant | Deny |
| 5. New/unknown role | Caller has undeclared role | Deny |
| 6. Missing permission | Policy has no rule for `orders.export` | Deny |
| 7. New endpoint/method | Add `DELETE /orders/{id}` without defining permission | Deny |
| 8. Undetermined resource state | Order missing `owner_id` or `tenant_id` needed for evaluation | Deny |
| 9. Policy timeout | Authorization service unresponsive | Operation not executed; incident detected |
| 10. Undetermined decision | Policy returns `NotApplicable`/`Indeterminate` | Deny |
| 11. Permission revocation | Staff loses permission while holding active session | Deny once revocation propagates per system SLA |
| 12. Valid public path | Unauthenticated user reads defined `GET /catalog/public` | Return only public data |
| 13. Public route abuse | Unauthenticated user tries `POST /catalog/public` | Deny if no rule permits that action |
| 14. Direct access | Call API via script bypassing UI | Permission checks still enforce normally |

A valuable test confirms **business side effects**, not just HTTP status codes: whether data was returned, records altered, events emitted, or content accidentally leaked in error messages/logs.

### Regression Control When Developing New Features

Whenever modifying endpoints, roles, or policies, follow the same process:

1. Define assets, actions, and who is authorized on the resource.
2. Write explicit allow rules, including tenant, ownership, and business-state conditions.
3. Write **valid allow** cases and **unauthorized deny** cases, including missing/indeterminate permissions.
4. Check rule composition, inherited permissions, per-environment settings, and impacts on existing permissions.
5. Review policies in code/config alongside API changes; prevent new permissions from being granted implicitly outside the process.
6. Verify observability detects spikes in denials and policy evaluation errors.

If denial rates spike after deployment, it may signal an attack **or** a misconfiguration. Investigate the root cause rather than opening all permissions as a "quick fix" for the outage.

## 9. Common Mistakes and Fixes

| Mistake | Why It Is Dangerous | Fix |
| --- | --- | --- |
| "Logged-in users can view it" | Lacks per-resource permission checks | Authenticate **and** authorize every action and object |
| Using a blocklist of forbidden roles | New roles are permitted unintentionally | Use an explicit allowlist of granted permissions |
| Checking only in the frontend | API can still be called directly | Enforce authorization in backend and appropriate data stores |
| Allowing when policy service errors | Infrastructure outage becomes a vulnerability | Maintain denial state, alert, and recover |
| Trusting client-supplied `tenant_id`/owner | Caller can alter parameters | Bind to verified identity and server-side data |
| Using a full-privilege DB account for all services | A bug in one service exposes all data | Give each workload least-privilege access |
| Overly broad wildcard rule | New routes/resources inherit permissions automatically | Use narrow scopes, check inheritance, and review periodically |
| Missing rule while tests only check happy path | Fails to detect default allow | Test missing rules, unknown roles, timeouts, and unauthorized access |
| Returning 403 after writing data | "Denial" happens after side effect | Check permission before acting and ensure write consistency |

Pay special attention to **attack surface growth when introducing new routes, integrations, roles, or data flows**. Every new entry point requires an explicit authorization decision; until approved, the default behavior must be deny.

## 10. Practice Exercise: Designing Policy for a Document-Sharing API

Suppose an application stores organizational documents. Accounts may be `member`, `editor`, or `org_admin`. A document has attributes `organization_id`, `owner_id`, `classification`, and `status`. Actions include `documents.read`, `documents.edit`, `documents.share`, and `documents.delete`.

**Business requirements:**

- `member` reads documents shared with them within the same organization.
- `editor` edits assigned documents, provided they remain in an editable state.
- `org_admin` manages permissions for their organization within approved policy scope.
- Sensitive documents must not be shared outside the organization without a separate approval workflow.
- A new `auditor` role is about to be introduced, but has no active policy yet.

**Tasks:**

1. Build a matrix of who can do what, on which resources, and under what conditions. Leave every undefined cell as **Deny**.
2. Identify at least three trust boundaries, including client → API and API → document store.
3. Write pseudocode for `can_access_document(principal, action, document)`, ensuring documents missing `organization_id`, unknown roles, undeclared actions, and policy errors are all denied.
4. Create six test cases: one allowed case; cross-organization document access; swapping `document_id`; unauthenticated user; undeclared `auditor` role; policy timeout.
5. Propose at least two additional defense layers and one way to shrink the attack surface around sharing.
6. Write a brief Architecture Decision Record (ADR) noting trade-offs (e.g., policy complexity, check overhead), residual risks, and pre-release verification steps.

**Evaluation criteria:** unauthorized or indeterminate cases must be denied; granted permissions must have specific resource scope; no unauthorized side effects; decisions backed by test evidence and error-state descriptions. At the same time, legitimate cases must continue working properly.

## 11. Pre-Deployment Checklist

Use this checklist when designing or reviewing a new feature:

- [ ] Every endpoint, action, and resource type is identified; undeclared actions default to Deny.
- [ ] Public routes are explicitly listed and scoped, never inherited by new methods or routes.
- [ ] All authorization decisions rely on verified identity and resource attributes from trusted sources.
- [ ] The API checks tenant, ownership/assignment, and business state where needed.
- [ ] New users, new roles, and service accounts have minimal initial permissions.
- [ ] `Deny`, `NotApplicable`, `Indeterminate`, and policy errors never convert to Permit.
- [ ] Dependency failures cause no unauthorized side effects; error messages do not leak sensitive data.
- [ ] Complementary layers such as DB permissions, network protection, logging, and alerts are reviewed.
- [ ] Tests cover legitimate allow, unauthorized access, missing policy, and failure scenarios.
- [ ] Emergency exceptions, if any, are approved, bounded, logged, and revoked.
- [ ] Architectural decisions identify an owner, trade-offs, residual risks, and acceptance criteria.

## 12. Self-Check Questions

1. Why do two users with the same `customer` role not necessarily have permission to view the same order?
2. When the authorization system returns no result, what is the difference between **Deny** and **returning an operational error notice**? Can both happen simultaneously?
3. How does a "all GET requests are public" rule increase the attack surface when a new endpoint is added?
4. Why is removing the "Delete" button from the UI insufficient to protect `DELETE /documents/{id}`?
5. Under what circumstances is an unauthenticated endpoint still compatible with deny by default?
6. A developer adds an unknown role or a policy returns `NotApplicable`. What must the security decision be?

**Remember:** a secure policy starts from **no permissions**, then grants access per confirmed business needs. Enforce permissions where the action executes, against specific resources, and maintain denial when allow evidence is missing. This is where **secure defaults**, **least privilege**, **defense in depth**, and **fail secure** meet in every architectural decision.