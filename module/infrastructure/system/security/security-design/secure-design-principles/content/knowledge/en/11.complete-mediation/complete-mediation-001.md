# What Is Complete Mediation?

## 1. The Core Problem: Having Access at the First Step Does Not Guarantee Access at the Next Step

**Complete mediation** (checking permissions completely on every access) is a security design principle requiring that **every access to a protected object must pass through an appropriate authorization check**. This is one of the classic secure design principles commonly associated with the work of Saltzer and Schroeder. Its core rule can be stated concisely:

> Every access to every protected object must be checked for authority.

If a user has already logged in or was previously allowed to view one record, that **does not automatically allow** them to read, modify, export, or delete any other record, nor does it automatically prove that their permissions remain valid after a role or resource change.

**Example:** Customer A can view their own order 101. They change the ID in the URL to 102, which belongs to customer B. If the API only checks that the user is logged in without checking permissions on **order 102**, an unauthorized access path opens up. This is a classic mistake when an initial authentication step is mistaken for an authorization decision covering every object.

This lesson belongs to the **Complete mediation** chapter of the **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES** module. The topic connects with least privilege, secure defaults, defense in depth, fail-secure error handling, identifying trust boundaries, and reducing the attack surface during pre-deployment architecture reviews.

After completing this lesson, you will be able to:

1. Explain complete mediation and distinguish **identity authentication** from **authorization checks on each action/resource**.
2. Identify policy enforcement points (PEPs), access paths, and places where checks can be bypassed.
3. Design checks for the right subject, action, object, tenant, and context at the time of use.
4. Explain the relationship between complete mediation, a reference monitor, least privilege, default deny, and defense in depth.
5. Evaluate caches, sessions, tokens, temporary permissions, asynchronous jobs, and timing race conditions without leaving uncontrolled residual privileges.
6. Build security tests and architectural decisions based on actual access evidence.

## 2. What Does “Every Access” Mean in Practice?

An access is an action that can affect a protected object: viewing a record, updating state, downloading a file, reading a secret, sending a refund command, changing a policy, issuing a sharing link, or performing an administrative operation.

| Component in the decision | Example | Question to answer |
| --- | --- | --- |
| **Subject / principal** | Customer, employee, workload account | **Who** is making the request? Is the identity verified? |
| **Action** | Read, update, delete, refund, export, deploy | **Which action** is requested? |
| **Object / resource** | Order 102, report file, secret X, policy Y | **Which specific object** is being accessed? |
| **Scope** | Tenant A, project D, assigned records | What is the **scope** of the permission? |
| **Context** | Order state, expiration, source IP, approval step | Which **current conditions** apply? |
| **Policy / decision** | Permit or Deny under a valid policy | On what basis is access allowed or denied? |
| **Enforcement** | Middleware, service guard, DB RLS, API gateway | Which point actually **blocks** the operation when unauthorized? |

A single HTTP request may involve **multiple operations**: opening an order, querying payment details, generating an export file, pushing an event to a queue. A decision allowing someone to view an order does not automatically allow exporting all data or calling the payment service.

Complete mediation targets **every effective access path**, not just every endpoint listed in the API documentation. It includes internal calls, queues, batch jobs, admin pages, WebSocket connections, import functions, third-party applications, and direct data access.

### Distinguishing Authentication and Authorization

- **Authentication:** proving identity or caller origin, such as verifying a token signature, session, or workload certificate.
- **Authorization:** determining whether that identity is allowed to perform a **specific action on a specific object**, under specific conditions.
- **Enforcement:** ensuring the operation **does not happen** without a valid permit decision.

An authenticated user might not have permission to delete an order; a valid service account might only be allowed to read data for one tenant; an administrator might need independent approval before changing a production policy.

## 3. Reference Monitor: A Control Point That Cannot Be Bypassed

A **reference monitor** is an abstract mediating mechanism that oversees access to objects. In classic design, the desired properties include:

1. **Complete mediation:** every protected access passes through the check step.
2. **Tamper resistance:** unauthorized parties cannot modify or disable the control mechanism.
3. **Verifiability / economy:** the mechanism is small and clear enough to be evaluated and tested.

In a modern application, there does not necessarily have to be a single program literally named a reference monitor. Controls may be distributed across API/PEPs, service policies, DB, IAM, cloud policies, and workloads. However, there must be an **effective enforcement chain covering every entry path to the resource**.

| Role | Responsibility | Limitations to recognize |
| --- | --- | --- |
| **Policy Enforcement Point (PEP)** | Applies the decision: allows or blocks the actual action | A PEP only protects execution paths that **pass through it** |
| **Policy Decision Point (PDP)** | Decides permissions based on policies and attributes | A correct decision is useless if the PEP bypasses or ignores it |
| **Policy Information Point (PIP)** | Provides trusted attributes such as tenant, role, owner, resource state | Client-asserted attributes are not trusted by default |
| **Policy Administration** | Manages policies, versions, approval workflows | Must prevent unauthorized policy edits and partial rollout gaps |
| **Data plane / DB** | Performs data reads/writes, optionally adding RLS/DB privileges | Data policies alone do not automatically protect actions outside the DB |

### Diagram of Placing Control Points Across Execution Paths

~~~mermaid
flowchart LR
    U[Customer] -->|HTTP request| G[Gateway: input authentication]
    G -->|B1| API[Order API / PEP]
    M[Internal application] -->|B2| API
    Q[Queue / background worker] -->|B3| API
    API -->|Subject, action, resource, context| PDP[PDP / policy]
    PDP <-->|Verified attributes| PIP[PIP / data source]
    PDP -->|Permit or non-Permit| API
    API -->|Only when permitted| DB[(Orders DB)]
    API -->|Only when permitted| EXT[Payment Provider]
    ADMIN[Data administrator] -->|B4| DBA[DB permission / RLS]
    DBA --> DB
~~~

**B1–B4** are trust paths that must be evaluated separately, not a mandatory fixed taxonomy. If a background worker or DBA account can directly affect data without going through the Order API, there must be an independent control on that path. Drawing the actual data flow helps uncover places where “already checked at the gateway” no longer holds true.

## 4. Core Rule: Check the Exact Object at Execution Time

A multi-tenant order system has APIs **GET /orders/{id}**, **PATCH /orders/{id}**, and **POST /orders/{id}/refund**.

| Actor | Action | Resource | Sample decision |
| --- | --- | --- | --- |
| Customer A | Read | A's order in A's tenant | Permit if owner and conditions match |
| Customer A | Read | B's order | Deny |
| Customer A | Refund | A's order | Deny if customers do not have permission to issue refunds |
| Support staff X | Read | Assigned case in the same tenant | Permit within task scope |
| Support staff X | Read | Case in another tenant | Deny despite having the support role |
| Staff X | Refund | Closed order or amount over limit | Deny per permissions/business rules |
| Notification workload | Read | Minimal info required to send notifications | Permit within allowed data scope |
| Notification workload | Refund | Any order | Deny |

**Role-based authorization is not enough when resources are scoped.** A support role may allow handling complaints, but not reading every case or refunding every order. Policies must fetch object data from a **server-side trusted source**, not solely from fields asserted by the subject.

At the enforcement point, the safety condition takes the conceptual form:

~~~text
MAY_EXECUTE(subject, action, resource, context) =
    subject_identity_verified
    AND resource_identity_verified
    AND current_policy_decision_is_valid_Permit
    AND request_scope_matches_resource
    AND required_conditions_and_obligations_satisfied

if NOT MAY_EXECUTE:
    do_not_perform_protected_action
~~~

The model above does not mean every system must call a remote PDP for every row of data; it means **every protected action/object must fall within the scope of a valid authorization decision** with no bypass path. Caches, tokens, or capabilities may participate if scope and lifetime are controlled, as discussed later.

## 5. Place Authorization Checks Before Side Effects

A dangerous mistake is querying, writing data, or emitting events **before** checking whether the caller is authorized. In that case, the API might return a 403 error while the system has already issued a refund or generated an export file.

### Incorrect Pseudocode Example

~~~python
def refund_handler(request, order_id, amount):
    order = orders.find(order_id)
    payments.send_refund(order_id, amount)  # Side effect occurs first.

    if not authorization.can(request.user, "refund", order):
        return forbidden()
    return success()
~~~

### Correct Approach

~~~python
# Code illustrates design thinking; function names are hypothetical.
def refund_handler(request, order_id, amount):
    actor = authenticate_request(request)
    order = trusted_orders_repository.find(order_id)

    if actor is None or order is None:
        return deny_without_side_effect()
    if actor.tenant_id != order.tenant_id:
        return deny_without_side_effect()
    if amount <= 0:
        return deny_without_side_effect()

    try:
        decision = policy.evaluate(
            subject=actor,
            action="orders.refund",
            resource=order,
            context={"amount": amount, "state": order.state},
        )
    except (TimeoutError, ConnectionError, ValueError):
        return service_error_without_side_effect()

    if not valid_permit_for_request(decision, actor, order, amount):
        return deny_without_side_effect()

    # The business layer continues to enforce state, limits,
    # idempotency, and consistency at write time.
    return execute_refund_with_transactional_guards(
        order_id, amount, actor.id
    )
~~~

**Note:** the example above is not production-ready code. Functions verifying policy provenance, obligations, transaction state, error messages, and cross-system delegation must be implemented according to the architecture. Operations that write data or call external partners need idempotency constraints and appropriate state re-checks to limit concurrent modifications.

### What Must Be Counted as a Side Effect

- Modifying the DB, writing files, persisting data, sending financial commands.
- Putting a message onto a queue for a worker to execute an action later.
- Generating a data download link, granting share permissions, or issuing a presigned URL.
- Changing a policy or secret, creating a new session/credential.
- Putting sensitive data into responses, logs, or unprotected caches.

Not every metadata read needs to be blocked up front, but **sensitive data or business effects must not escape the authorization boundary**. Return only minimal information per the API contract when a decision is denied.

## 6. Common Bypass Paths

A design stating only “authorization is checked at the API” is insufficient if the same resource can be accessed elsewhere.

| Path | Common mistake | Complete mediation check question |
| --- | --- | --- |
| **Detail endpoint** | Changing ID to read someone else's resource | Does every ID check owner/tenant/scope? |
| **List/search API** | List is not filtered by per-row permissions | Does the query restrict data before returning results? |
| **Batch update API** | Only checking the first element or a generic role | Is every object/action in the batch controlled? |
| **GraphQL** | Protecting root resolver while exposing sensitive fields in child resolvers | Are sensitive objects/fields and nested query paths covered by policies? |
| **WebSocket** | Authenticating only at connection start | Does every message/subscription have valid scope and active permissions? |
| **Webhook** | Trusting every request to the listener as coming from the partner | Are origin/signature and permissions for the business action verified? |
| **Background job** | Trusting queue content as already approved | Are permissions or valid delegation proof re-checked at run time? |
| **Export/download** | API is protected, but download link is public indefinitely | Are file permissions and share URLs scoped, time-bound, and subject-bound? |
| **CDN/object storage** | Backend is authorized, while bucket is directly accessible | Are protections enforced at the delivery/resource path, not just UI? |
| **Admin/maintenance** | Calling DB or admin endpoints outside normal APIs | Are there separate IAM/DB grants, admin auth, and audit trails? |
| **Service-to-service** | Treating “internal” requests as trusted and skipping authz | Do workloads have distinct identities and least-privilege scopes? |
| **Cache** | Cache returns tenant A's response to tenant B | Do cache keys separate permissions/scope and handle invalidation? |

**UI protection does not replace service protection.** Hiding the Delete or Export button only improves UX; callers can still send requests directly. **Gateway protection does not automatically protect direct DB paths**; controls must be applied where the data or final effect actually takes place.

## 7. Complete Mediation and Other Design Principles

| Principle | Complementary role |
| --- | --- |
| **Least privilege** | Permissions granted to a subject/workload are as small as possible; complete mediation ensures those permissions are checked on every path used |
| **Secure defaults / fail secure** | When authority cannot be verified or an error occurs, never default to permitting |
| **Defense in depth** | Gateway, service, DB, and network layers enforce independent obligations; failure of one layer need not result in total loss of protection |
| **Separation of duties** | One person cannot both propose and self-approve a sensitive operation; every workflow step must enforce guards |
| **Economy of mechanism** | Centralize policy logic for easier review without removing required PEPs on access paths |
| **Attack surface reduction** | Fewer entry points reduce the number of paths to control; ensure remaining paths cannot bypass |

**Complete mediation is not synonymous with “check once at login.”** Login verifies identity, whereas each action on a resource must have proof of sufficient scope and still-valid permissions.

**Complete mediation also does not mean requiring an online server check for every byte of data.** An issued capability or session can prove authority within a defined scope, provided it cannot be used beyond scope, forged, applied to another object, or extended past its accepted lifetime/revocation constraints.

## 8. Caching Authorization Decisions: Optimizing Without Losing Validity Conditions

Authorization evaluation may require querying a policy engine, user groups, or resource attributes. To reduce latency, systems often **cache Permit/Deny decisions**. However, a cached result does not automatically remain valid for every subsequent request.

**Scenario:** An employee is allowed to view a support case at 09:00. At 09:05, the case is reassigned to another employee and the former employee's access is revoked. If the API uses a cached Permit for one hour without tracking changes, the former employee can continue reading the case. Even though the code runs a “check cache” step on each request, the result may **no longer be a valid decision**.

### How Must a Cached Decision Be Constrained?

| Factor | Why it must be considered | Example bug if omitted |
| --- | --- | --- |
| Subject | Permit applies only to the granted identity | Employee B reuses A's result |
| Action | Read does not imply Delete or Export | Cached Read is reused for Export |
| Resource | Must match the specific object or allowed scope | Permit for order 101 is used for order 102 |
| Tenant / scope | Permissions may be bounded by tenant/project | Data from another tenant leaks |
| Policy version | A new policy may narrow or revoke permissions | Cache uses old rules |
| Relevant attributes | Role, owner, status, risk context can change | Closed order still gets refunded |
| Validity / TTL | Limits how long a decision may be reused | Permit persists indefinitely |
| Revocation handling | Needs an invalidation mechanism matching revocation requirements | Revoked permissions remain usable |

**Rule:** Only reuse a decision when the attributes underpinning the grant remain valid under the accepted consistency model and time window. For high-risk operations such as refunds, privilege escalation, key issuance, or exporting sensitive data, forcing re-evaluation close to execution time may be more appropriate than using an old cached Permit.

Caching Deny also has availability implications: a newly authorized user may continue to be blocked. Therefore, invalidation and consistency rules are needed for **both directions of permission change**, while severe security risk usually lies in **old Permits remaining active unintentionally**.

### Mediation Can Be Intermediate via a Capability

A **capability** is unforgeable proof demonstrating permission to access a specific resource/action—for example, a signed file download link with a specific lifetime and scope. The point where the capability is consumed must **verify the signature or validity, scope, expiry, and conditions** before granting access. This can be a way to enforce mediation without calling a remote PDP every time.

However, capabilities also introduce trade-offs:

- A bearer-style sharing link can be forwarded to someone else if policy does not bind the recipient.
- Keys used to sign and verify capabilities must be protected, rotated, and revocable by design.
- If **immediate revocation** before expiration is needed, pure offline verification is usually insufficient without a block path/denylist/epoch or an appropriate time limit.
- A capability's scope must be narrow: exact resource, action, subject if needed, time limit, and data scope.

Do not describe “signed URL” as sufficiently secure if the URL can access any document, lives too long, or lacks a revocation process proportional to asset sensitivity.

## 9. TOCTOU: Valid at Check Time, Changed at Use Time

**Time-of-check to time-of-use (TOCTOU)** occurs when the state being checked changes between the time of the check and the time the action is performed.

Example:

1. The API reads order 101 in **Paid** state, and the caller has refund permission.
2. While waiting for a result from another service, another request refunds this order or the caller's permissions are revoked.
3. The first API proceeds using the stale check result and may issue a second refund.

Complete mediation does not mean a distributed system can freeze everything. It requires **clearly defining the decision's point of validity** and protecting invariants at the exact moment of action.

Strategies that can be combined:

- **Transactions and conditional updates:** check state and mutate data within the same transaction when supported by the database; use version/state predicates in the update statement.
- **Optimistic concurrency:** when the resource version changes, do not rely on conditions checked against the old version; re-evaluate.
- **Idempotency:** the same business request does not produce duplicate effects from retries or duplicate events.
- **Version-bound decisions:** if the subject/resource/policy changes and policy requires it, do not continue using the old decision.
- **Executor-side checks:** asynchronous jobs should evaluate permissions or valid authorization proof at execution time, not only at enqueue time.
- **Rules for irreversible operations:** define the commit point, stop conditions, and reconciliation/compensation procedures if an incident occurs.

### Example of State Constraints at the DB

~~~sql
-- Illustrates a business-state guard after permissions have been
-- checked; not a replacement for authorization.
UPDATE orders
SET refund_state = 'processing', version = version + 1
WHERE id = :order_id
  AND tenant_id = :tenant_id
  AND status = 'paid'
  AND refund_state = 'not_requested'
  AND version = :expected_version;
~~~

The application proceeds only if the expected number of rows was updated and business limits remain satisfied. **This statement does not replace authorization:** the tenant and order ID must be resolved and bound from a trusted source, and the caller must be authorized before proceeding. For external payment commands, additional handling for idempotency, outbox/reconciliation, and policies for unknown execution status is required.

## 10. Check Every Object in List Access and Batch Processing

A list API can return many objects, so permissions must apply to the **entire returned dataset**, not just the first object or the caller's role.

### Anti-Pattern in List APIs

~~~python
# WRONG: a support user is returned all orders across all tenants.
def list_orders(actor):
    if "support" in actor.roles:
        return repository.all_orders()
    return forbidden()
~~~

A safer approach is filtering by permissions at the data layer and enforcing remaining conditions:

~~~python
def list_orders(actor, query):
    if not actor or not actor.authenticated:
        return forbidden()
    scope = authorization.allowed_order_scope(actor, action="orders.read")
    if scope is None:
        return forbidden()

    # Query uses trusted scope from policy, not a
    # client-supplied tenant ID to broaden the query.
    return repository.query_orders(
        tenant_ids=scope.tenant_ids,
        permitted_order_ids=scope.order_ids,
        filters=validate_filters(query),
    )
~~~

**Pseudocode is illustrative only.** Dynamic attribute-based authorization, pagination, paginated results, joins, search, counts, aggregates, and mutable policies must be handled so out-of-scope data does not leak. When lists are large, policy-constrained queries or properly designed row-level security can be used instead of loading everything and filtering in memory.

### Batch Access

For a **POST /orders/bulk-delete** command containing multiple IDs, do not check permissions only on the first ID. A clear policy is needed:

- **All-or-nothing:** execute only when every object in the set qualifies; if any object is invalid, delete none.
- **Explicitly permitted partial results:** execute only on authorized items, return appropriate per-item results, and do not disclose data about unauthorized objects.

Which option fits depends on business requirements, consistency, and leakage risks. Do not silently perform partial deletions if the API contract promises an atomic transaction. Whichever approach is chosen, **every affected item must fall within valid authorization scope**.

## 11. Async, WebSocket, Object Storage: Points Requiring Re-Evaluation

### Queued Tasks

A request authorized at **enqueue** time is not sufficient proof that every subsequent action is safe. If a user's access is revoked, a resource changes owner, or a policy changes before the worker runs, the design needs rules:

1. Store the verified **principal, action, resource, scope, context, request ID, and timestamp**; do not trust arbitrary strings in the message.
2. When the worker receives a job, verify message provenance/structure and decide whether to **re-authorize** at execution time or consume an approved scoped, time-bound authorization proof.
3. If authorization cannot be verified when required, do not emit sensitive effects; record a recoverable status and raise an alert.
4. Ensure idempotency, protect resource state, and do not replay unauthorized jobs on retry.

**There is no single policy for all jobs.** A job exporting customer data may need permission re-evaluation close to run time. An internal job fulfilling an already committed obligation may use a system-issued transactional capability with clear expiry and scope. Rationale, lifetime, and cancellation conditions must be documented based on risk.

### WebSocket Connections and Subscriptions

Authentication at **handshake** establishes the origin of the initial connection. However, over a connection lasting many hours, the client may subscribe to additional topics, send admin commands, or view new data. Ensure you:

- Check permissions for **each action/subscription** and the exact topic/resource.
- Define when open messages/subscriptions must be re-checked, especially upon permission revocation.
- Do not let read access to one channel implicitly grant write access to all channels.
- Terminate or narrow subscriptions within the published revocation window.

### Files and Download Links

When a backend returns a link to object storage or a CDN, the **final delivery path** is also an enforcement point. If a bucket is public or a bearer URL is overly broad, checks at the link-generation endpoint may not prevent someone else from using the URL later.

Design options may include: private buckets, a proxy checking permissions on every download, or short-lived signed URLs with specific scope, recipient binding if needed, expiration controls, and revocation. The decision depends on document sensitivity and sharing requirements.

## 12. Designing Deny Paths and Dependency Failure Scenarios

A PEP must have defined behavior for **Permit**, **Deny**, **NotApplicable**, **Indeterminate**, timeouts, malformed responses, and missing attributes. These are common conceptual policy-engine states; specific products may use different names.

| Scenario | Meaning | Execute the protected operation? |
| --- | --- | --- |
| Valid Permit, matching request, matching scope | Valid authorization evidence exists | Yes, after obligations and business conditions are satisfied |
| Deny | Policy denies access | No |
| NotApplicable | No rule applies | No |
| Indeterminate | Cannot conclude due to error or missing data | No |
| PDP timeout/connection loss | No trusted decision | No |
| Malformed schema or invalid response source | Unusable decision | No |
| Invalid or revoked token/session | No valid identity/permission | No |
| Nonexistent or unverified resource | Cannot confirm permissions on the object | No |

**Fail secure does not force every error to return HTTP 403.** When unauthorized, 403 may fit; when unauthenticated, 401 usually fits; when the PDP is unavailable, 503 may be returned; 404 may be used per policy to limit object disclosure. The invariant is **no data leakage or unauthorized side effects**, regardless of status code.

Do not write:

~~~python
# WRONG: NotApplicable, Indeterminate, and None all pass through.
if decision != "Deny":
    execute_protected_action()

# WRONG: authorization failure turns into permission.
try:
    decision = pdp.evaluate(...)
except Exception:
    decision = "Permit"
~~~

The correct branch accepts only an **explicit and trusted Permit**, verifies mandatory obligations, and only then invokes execution. If policies/caches/secrets fail, the system must emit structured operational errors, limit sensitive info in logs, and recover according to defined policy.

### Do Not Ignore Obligations Accompanying a Permit

Some policies additionally require **MFA/step-up**, field masking, audit logging, time limits, or independent approval. If the PEP cannot fulfill a **mandatory** obligation, it must not treat that Permit as unconditional permission.

In particular, when audit logging failure is a mandatory factor for a high-risk action, the design must specify whether execution may continue; if the obligation is defined as required to grant access, the sensitive action should halt when it cannot be met.

## 13. Architecture Review Process to Detect Missing Mediation

A process that can be applied before deployment:

1. **Inventory assets:** personal data, orders, permission configs, keys/secrets, payment systems, admin channels, and system-impacting operations.
2. **Map all access paths:** UI, API, direct service calls, imports, webhooks, batches, queues, workers, WebSockets, DBs, object storage, and partners. Mark source zones, destinations, and trust boundaries.
3. **Document the permission matrix:** which principal/actor can perform which action on which resource/scope, under what conditions.
4. **Mark PEPs on every path:** identify which mechanism can actually block execution; reject vague descriptions like “checked somewhere.”
5. **Verify decision inputs:** authenticated subject, resource loaded from a trusted source, tenant not controlled by the client, active policy/schema.
6. **Determine granularity:** check at endpoint, object, field, row, message, subscription, or financial operation level; if one request spans multiple objects, cover all of them.
7. **Analyze time and caching:** tokens, sessions, decision caches, sharing links, temporary grants, delegations, batch jobs; specify reuse and revocation conditions.
8. **Check failure flows:** timeouts, missing attributes, unloaded policies, stale caches, race conditions, duplicate events, cross-tenant data moves, and expired workflows.
9. **Test actual effects:** beyond HTTP responses, verify DB state, queue events, outbound partner commands, export files, and downloadable data.
10. **Record ADRs and residual risks:** rationale for choices, acceptance criteria, revocation validity bounds, owners, and observability plans.

### How to Build a Mediation Coverage Table

| Access path | Resource/action | Enforcement point | Scope check | Failure behavior | Evidence |
| --- | --- | --- | --- | --- | --- |
| Browser → Orders API | Read single order | Service/API PEP | Owner, tenant, matching state | No Permit → do not return order | Owner/cross-tenant tests |
| Browser → List API | Read list | Query scope/DB policy | All rows and sensitive fields | Missing scope → do not return broad set | Paginated list, search tests |
| Support → Refund API | Refund order | Service PEP + transaction | Role, tenant, limit, state | PDP error → do not issue command | Over-limit, timeout, DB/Payment tests |
| Webhook → Worker | Change payment state | Receiver + worker | Origin, signature, event/order | Verification error → do not change state | Forged, duplicate, wrong-scope events |
| Queue → Export worker | Export records | Worker/executor PEP | User/workload, scope, validity | Permission gone → do not export | Queued job after revocation test |
| Link → Object storage | Download file | Storage/proxy/capability | Exact file, recipient, expiry | Invalid/expired link → do not serve | Modified-ID, expired URL tests |
| Operator → DB | Modify data | DB IAM/role + process | Table, tenant, operation | Missing privilege → do not write | Restricted account test |

An **empty PEP** cell or **unverified evidence** in the table is a starting point for review, not a reason to automatically mark “passed.” List unknown paths or paths lacking test access; assign an owner and resolution deadline.

### From Coverage to Bypass Detection

Ask for every resource: “Is there any path for a subject to trigger the action **without passing through this enforcement point**?” For example:

- The API checks permissions, but the export bucket is public.
- The gateway has middleware, but an internal URL calls the service directly.
- The service checks permissions in the controller, but a job calls the repository directly.
- The UI disables the Export button, but a GraphQL resolver still exposes the sensitive data field.
- Order permissions are checked, but an invoice download endpoint uses an object ID not bound to tenant.

For each bypass found, place an authorization check on that path, close the unnecessary path, or move enforcement to a common point that **all remaining paths must pass through**.

## 14. Complete Mediation Test Matrix

To prove that control points protect their targets, test valid allow flows, unauthorized access, mutable data, infrastructure failures, and alternate paths.

| ID | Scenario | What must be proven |
| --- | --- | --- |
| C01 | User reads their own order in the right tenant | Returns exact data within approved scope |
| C02 | User changes ID to another user's order | Does not return the other order's data |
| C03 | Right role, but no assignment on the order | Does not grant access based on generic role alone |
| C04 | Unauthenticated user calls detail API | Cannot access the protected object |
| C05 | Token with bad signature, issuer, audience, or expired | Does not grant access based on invalid claims |
| C06 | User reads order list | Every row/field in the list belongs to the caller's scope |
| C07 | Pagination, search, count, or aggregate | Does not leak out-of-scope info in query variants |
| C08 | Batch request with one valid object and one cross-tenant object | Does not process the unauthorized object; partial/atomic behavior matches contract |
| C09 | Update/refund API called directly via internal URL | Does not bypass service-level checks |
| C10 | Calling admin endpoint with support account | Cannot perform admin operation |
| C11 | PDP timeout/connection loss | No protected side effects; appropriate operational error |
| C12 | PDP returns NotApplicable, Indeterminate, malformed schema | Does not infer Permit |
| C13 | User A's decision cache mistakenly keyed to user B | Does not reuse decision across wrong subject/scope |
| C14 | Permission revoked while access token/cache still exists | Meets designed revocation bounds; does not claim instant revocation if unsupported |
| C15 | Resource changes tenant/owner after evaluation step | Old decision does not grant access outside new scope |
| C16 | Two concurrent refund commands on one order | State/limit invariants and idempotency are preserved |
| C17 | Export job runs after creator's permission was revoked | No unauthorized export under the chosen delegation model |
| C18 | Queue delivers duplicate event | No duplicate side effects outside policy |
| C19 | WebSocket already open; client subscribes to another tenant's topic | Checks permissions on subscription/message, not just handshake |
| C20 | Download URL has modified resource ID or is expired | Does not serve file outside scope/expiry |
| C21 | Export file remains on object storage after permission revocation | Download/revocation mechanism adheres to approved bounds |
| C22 | User only has UI access but calls Export API directly | API still checks permissions, not merely hiding the button |
| C23 | Workload lacks required DB grants | DB denies out-of-role access path |
| C24 | Request denied after part of pipeline ran | No unauthorized side effects in DB, queue, or partner |
| C25 | Policy returns Permit, but MFA/data-masking obligation unmet | PEP does not execute access exceeding conditions |
| C26 | New API or GraphQL field added without policy | Defaults to deny or omits sensitive field |
| C27 | Tenant or policy config missing at startup | Protected routes do not report ready in an uncontrolled state |
| C28 | User has read permission but calls Delete/Export | Checks exact action, does not reuse read Permit |

**Do not check only HTTP 401/403/503.** When testing Refund, verify the count of commands sent to the payment system, order status, and events; when testing Export, verify no downloadable file or link exists; when testing Read APIs, verify no fields, counts, or errors leak data.

### Direct Testing vs. Integration Testing

Unit tests of the **authorize** function verify policy rules. Integration tests must prove that **every real execution path calls the guard**. Beyond endpoint tests, repository paths, workers, listeners, GraphQL resolvers, DB accounts, and object storage can be tested. For distributed systems, fault injection should test timeouts, duplicate responses, permission changes while jobs wait, and state conflicts.

Do not conclude “all paths are protected” from a finite test set alone. Combine architecture diagram reviews, entry-point inventories, deployment configuration checks, and appropriate production observability.

## 15. Hands-On Exercise: Finding Complete Mediation Gaps in an Order System

### Context

A multi-tenant e-commerce platform has the following components:

- Web app authenticates with an IdP and calls a public gateway.
- Gateway validates tokens and checks a few general roles.
- Orders API provides order read, list, cancel, and refund.
- Workers consume events from a queue to export reports and update states.
- Report service creates files on object storage and returns URLs.
- Admin portal has APIs to change authorization policies and production configs.
- Database has an application account granted broad privileges to “avoid deployment errors.”

During a review, the team finds:

1. The detail API checks tenant, while the list API only checks that the user is logged in.
2. Workers trust every message from the queue as having been authorized at creation time.
3. An export file is downloaded via a long-lived public URL.
4. The Admin API can be called directly on the internal network, bypassing the portal's approval step.
5. Permit cache has a long lifetime with no invalidation mechanism upon role revocation.
6. On policy service timeout, one handler branch returns Permit to “keep the service up.”
7. A shared DB account can modify tables across all tenants.

### Tasks

1. **Draw a trust-boundary diagram:** client/gateway/API, queue/worker, report/object storage, admin, and DB; distinguish direct and indirect paths.
2. **Build a Subject–Action–Resource–Context table:** state expected permissions for customers, support, admin, workloads, and partners.
3. **Create a mediation coverage table:** for each path, document PEP, policy, attribute sources, failure conditions, assets, and evidence.
4. **Define invariants:** at least six invariants covering tenant, action, state, active permissions, job execution, export files, and admin actions.
5. **Propose improvements:** add scope filtering on the list API, worker permission/proof checks, scoped downloads, Admin API guards, cache invalidation, and least-privilege DB rights.
6. **Design fail-secure errors:** replace the timeout→Permit branch with disallowing the operation; define appropriate error codes and monitoring signals.
7. **Handle time:** explain how to prevent Permit reuse after revocation and how to handle queued jobs when user permissions are lost.
8. **Write at least ten test cases:** must include cross-tenant list, direct Admin API, stale token, worker queue, expired URL, PDP timeout, and DB grants.
9. **Evaluate trade-offs:** cost of per-object permission checks, caching, shared policy engine, latency, centralized point of failure, and operational complexity.
10. **Write an ADR:** document the architectural decision, residual risks, and release criteria.

### Sample Output Table

| Path | Risk before improvement | Required mediation condition | Verification method |
| --- | --- | --- | --- |
| Orders list | Returns cross-tenant orders | Permission-filtered query across all rows/fields | Paginated results contain no other tenant's orders |
| Queue → Export worker | Uses stale permissions or forged message | Valid permissions/scope proof at run time | No file generated when unauthorized |
| URL → Object storage | Anyone with URL can download indefinitely | File-exact signed URL, expiry/revocation or auth proxy | Invalid/expired URL returns no data |
| Internal → Admin API | Bypasses approval workflow | Check role, workflow, policy at API/executor | Cannot deploy unapproved policy |
| API → DB | Overly broad DB privileges | Per-workload DB grants, appropriate tenant controls | Unauthorized workload rejected by DB |
| API → PDP | Timeout turned into Permit | Execute only on valid Permit | No writes/edits when PDP is unavailable |

**Pass criteria:** paths to sensitive assets are inventoried with appropriate blocking points; no path uses stale tokens/caches/jobs beyond commitment; dependency failures do not trigger unauthorized actions; authorized flows continue operating normally.

## 16. Sample Architecture Decision Record (ADR)

~~~text
ADR-SEC-MEDIATION-01 — Enforce Authorization Checks on All Order Access Paths

Context:
  Gateway authenticates, but APIs, workers, and download URLs have bypass paths.
Assets:
  Multi-tenant orders, customer data, admin privileges, refunds.
Boundaries:
  Client -> Gateway; Gateway -> API; Queue -> Worker;
  API -> DB/Payment; Client -> Object storage; Admin -> Policy.
Invariants:
  No reads/edits/exports outside scope; no unauthorized side effects;
  execute only on valid Permit; permissions revoked within approved bounds.
Options:
  A. Keep controls only at the gateway.
  B. Place PEPs at business execution points and protect each path individually.
  C. Centralize shared policies while keeping PEPs on mandatory boundaries.
Decision:
  Select C; Orders API checks subject/action/resource/context.
  List API applies scope to the entire result set.
  Workers verify permissions/proof at run time per policy.
  Object storage uses controlled download scope and lifetime.
  Admin executor verifies workflow before changing policies.
  DB grants permit only necessary rights per workload.
  Policy errors or missing attributes => do not grant access.
Trade-offs:
  Higher check overhead and token/cache validity management;
  shared policy engine can introduce a centralized dependency.
Residual risks:
  Revocation propagation delay; in-flight jobs; already-downloaded data;
  policy logic bugs and potential uninventoried paths.
Evidence:
  Coverage matrix, tests C01-C28, route/queue/storage/DB reviews;
  decision logs and verification of zero unauthorized side effects.
Owners:
  Service owners, IAM/Security, data, and operations teams.
Release conditions:
  Every sensitive path in scope has a verifiable PEP;
  negative tests, failure tests, and business-impact tests all pass.
~~~

An ADR cannot replace testing on the actual deployment. Target figures for authorization check latency, revocation effectiveness, and data privileges must be populated according to the operating system's requirements rather than treating example numbers as commitments.

## 17. Checklist and Self-Assessment Questions

### Pre-Deployment Review Checklist

- [ ] Inventoried sensitive objects, protected operations, and all actual access paths.
- [ ] Created a trust-boundary diagram for HTTP, internal calls, queue/worker, admin, files, and data.
- [ ] Every execution path has a PEP or equivalent control that cannot be arbitrarily bypassed.
- [ ] Identity, action, resource, tenant/scope, and context are resolved from trusted sources.
- [ ] Authorization does not stop at input authentication or generic roles when objects have individual scope.
- [ ] List/batch APIs, fields, subscriptions, messages, and download URLs are all within control scope.
- [ ] Only a valid Permit matching the request and fulfilling mandatory obligations allows the action.
- [ ] Caches, tokens, capabilities, and sessions have approved scope, lifetime, and revocation rules.
- [ ] No DB changes, events, financial commands, or URL issuances occur before required checks.
- [ ] Concurrency controls, idempotency, and appropriate execution-time checks are in place.
- [ ] Service/workload and DB accounts follow least privilege; internal network is not implicitly trusted.
- [ ] PDP errors, missing attributes, malformed policy schemas, or timeouts never produce a Permit.
- [ ] Sensitive approval workflows are checked at the executor, not only in the UI.
- [ ] Negative tests, bypass-path tests, failure tests, and business-effect verifications have been executed.
- [ ] Coverage evidence, appropriate operational logs, owners, and an ADR recording residual risks are in place.

### Self-Assessment Questions

1. Does complete mediation apply to **every access** or only when a user logs in? Why?
2. A customer is permitted to read order 101. When they request order 102, what must the system check?
3. Why is valid authentication at the gateway insufficient to protect the DB or a service that has a direct call path?
4. In a list API returning 1,000 objects, is it mandatory to call the PDP 1,000 times? What is the actual security requirement?
5. When can a cached Permit decision be reused? Which changes make it invalid?
6. What issues can a still-valid access token cause after a role is revoked? How should a system describe its revocation bounds?
7. An export job sits in a queue for two hours. Can the enqueue-time authorization decision simply be reused? What factors must it depend on?
8. Why does protecting the URL-generation endpoint not necessarily protect direct file downloads from object storage?
9. How does TOCTOU manifest in refund workflows? What techniques can the business and DB layers use to reduce the risk?
10. If the PDP times out or returns Indeterminate, why is the condition “decision != Deny” dangerous?
11. When HTTP returns 403, what else must be checked to prove no unauthorized business effects occurred?
12. How does complete mediation relate to least privilege and defense in depth?

**Key takeaway:** **complete mediation is not an authorize function called at the start of a workflow**, but a property of the entire architecture: **no access path to a protected resource can bypass a valid authority check**. Check the right actor, action, object, context, and time; fail toward denial, preserve business invariants, and verify evidence on every execution path.
