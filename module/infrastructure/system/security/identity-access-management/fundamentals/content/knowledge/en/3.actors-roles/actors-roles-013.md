# Policy enforcement point

A system can authenticate users strictly, manage roles thoroughly, and evaluate policies accurately, yet still expose data if authorization results are not applied where access actually occurs.

A **Policy enforcement point**, abbreviated **PEP**, is the component that controls the access path and applies authorization decisions to operations on resources.

If the permission evaluator returns “deny” yet the API still returns the invoice, the policy was not enforced. If the gateway allows calling an endpoint yet the backend fails to check the invoice’s tenant, object-level permissions may still be missed.

In IAM, the PEP connects evidence of identity, sessions, roles, attributes, and privileges to actual application behavior. Understanding the PEP helps design systems where permission decisions do not exist only in configs or logs, but genuinely constrain what users and workloads can do.

## 1. What does a PEP do?

### 1.1. Sitting on the access path that must be controlled

The PEP intercepts or gates a request before the protected operation takes effect. It gathers necessary context, obtains an authorization decision, and applies that decision.

A conceptual flow:

```text
Access request
    ↓
PEP identifies subject, action, resource, and context
    ↓
Evaluate policy locally or send to PDP
    ↓
PEP inspects and enforces the result
    ↓
Allow operation within permitted scope, or halt request
```

“Before the operation takes effect” depends on resource type:

- For reading data: before data is returned to the caller.
- For writing data: before changes are accepted at the application’s consistency boundary.
- For submitting tasks: before the task is accepted per policy; execution later may still require another decision.
- For calling external services: before making an outbound call with protected side effects.

The PEP may need to read internal metadata to know a resource’s tenant or status. That differs from already letting the caller read the entire resource.

### 1.2. Enforcing limits accompanying the decision

A decision is not always just a single boolean value.

For example, a policy may permit:

- Reading select fields while masking sensitive fields.
- Querying within the current tenant scope.
- Reading a list filtered by permissions.
- Performing an action conditioned on required audit records.
- Accessing a specific resource within a defined timeframe.

If the PEP receives a scoped permit result yet returns all data, it has expanded permissions beyond the decision.

The PEP must understand and enforce mandatory requirements returned by the policy mechanism. If unable to enforce them, the result should not be treated as unconditional access.

### 1.3. PEP is an architectural role

A PEP is not necessarily a separate product or service.

It can be:

- API middleware or filter.
- Control logic in the business processing layer.
- A gateway or proxy.
- The data access layer.
- Controls inside a database management system.
- Checks before a worker executes a task.

A system often has multiple PEPs at different boundaries. What matters is that they protect the right operations and do not leave another path bypassing the same required constraints.

## 2. Distinguishing PEP, PDP, PIP, and PAP

The names below commonly appear in authorization architectures. Specific packaging may vary across platforms.

| Component | Conceptual role | Example |
|---|---|---|
| PEP — Policy enforcement point | Controls access and applies outcomes | API stops a denied invoice read request |
| PDP — Policy decision point | Evaluates requests against policies and returns decisions | Engine determining whether Lan may read an invoice |
| PIP — Policy information point | Supplies info used for evaluation | Source of memberships, account status, or resource metadata |
| PAP — Policy administration point | Manages, updates, and distributes policies | Policy admin tool and version release workflow |

### 2.1. Deciding differs from enforcing

The PDP may conclude:

```text
Lan is not allowed to approve invoice invoice-9001.
```

The PEP must ensure no invoice approval step happens on that processing path.

The PDP cannot by itself stop a backend from skipping a permission check call. Conversely, the PEP cannot enforce accurately without understanding actions, resources, or returned outcomes.

Both roles can reside in the same process. A library called by an API to evaluate policy can serve as the PDP, while the code controlling flow execution and returned data serves as the PEP.

### 2.2. Accurate data is a prerequisite for accurate decisions

If the PEP sends the wrong resource tenant or takes an account ID from the request body as the caller’s identity, the PDP can evaluate completely consistently yet on false data.

Therefore, the PEP’s responsibilities typically include constructing or using accurate authorization requests from trusted sources.

PIPs can supply attributes, yet the system still must define which source is authoritative, what freshness is acceptable, and how missing data is handled.

### 2.3. Overall relationship

```mermaid
flowchart LR
    U[User or workload] --> E[PEP on access path]
    E --> D[PDP evaluates permissions]
    I[PIP supplies information] --> D
    A[PAP manages policies] --> D
    D --> E
    E --> R[Protected resource]
```

The diagram represents responsibilities; it does not mandate every PEP call a remote PDP for every request. Policies can be evaluated locally or cached, provided semantics and update bounds are preserved per design.

## 3. How does a PEP differ from authentication?

### 3.1. Authentication establishes identity; PEP enforces permissions

Authentication answers questions about evidence and identity of the accessing party.

Authorization answers whether that party is permitted to perform a specific action on a specific resource.

The PEP is where authorization decisions turn into allowing, denying, or restricting outcomes.

Example:

```text
Valid token
    → basis to identify the caller

Valid token and holds invoice.read permission in tenant A
    → can read eligible invoices in tenant A

Valid token yet requests an invoice belonging to tenant B
    → not automatically permitted merely because the token is valid
```

Middleware may both authenticate and enforce part of authorization. The two functions still must be separated when designing and testing.

### 3.2. Scopes or roles do not enforce themselves

Having the `invoice_viewer` role in request context has no effect if the endpoint does not check the corresponding permission.

Similarly, an access token with a read scope does not stop an API from performing a delete operation on its own. The resource server must interpret scopes and enforce constraints per policy.

SSO, MFA, and token signatures supply foundational security context. They do not replace checking actions, resources, and scope at enforcement points.

### 3.3. The UI is not a sufficient enforcement boundary for APIs

Hiding the “Approve invoice” button tailors the UI to permissions, yet callers can still send direct requests.

If the API is where state changes, the API needs a corresponding PEP. UI permission checks are for user experience, not a sole basis for the backend to skip checks.

## 4. Where should PEPs be placed?

| Location | Usually controls well | Limits to note |
|---|---|---|
| Gateway | API routes, service identities, coarse-grained access limits | May not know tenant or real state of individual objects |
| API middleware | Permissions per endpoint and request context | Must avoid checking only role names while ignoring resources |
| Business layer | Permissions by object, state, and operation rules | Must ensure all call paths pass through controls |
| Data layer | Row scope, queries, and certain data restrictions | Must preserve accurate identity context and understand mechanism limits |
| Worker | Permissions at task execution time | Must distinguish requester from executing subject |
| Data export gateway | Fields, scope, and target destinations | Must control before data is emitted |

### 4.1. Gateway and service can enforce together

A gateway may deny requests lacking permission to call the invoice API. Afterward, the service checks whether Lan is permitted to read the specific requested invoice.

These are complementary scopes. Do not infer that once a gateway lets traffic through, every backend resource is permitted.

If the backend has direct, internal, or alternate-gateway access paths, those paths must also satisfy required constraints. An “internal” label does not create permission to read all data.

### 4.2. One state change can have multiple control points

For example, updating user roles might go through an API, an admin tool, and a sync job.

If only the public API is protected while the job accepts roles from an untrusted source, the system still has an unintended permission-granting path.

All ways of producing the same effect must be examined, not just the most common URL.

## 5. Building accurate authorization requests

### 5.1. Four groups of information

A request to an evaluator typically has four groups:

```text
Subject: entity being evaluated
Action: operation to perform
Resource: actual resource
Context: relevant request conditions
```

Illustrative example:

```json
{
  "subject": {
    "type": "human",
    "account_id": "account-2048"
  },
  "actor": {
    "client_id": "invoice-web"
  },
  "action": "invoice.approve",
  "resource": {
    "id": "invoice-9001",
    "tenant_id": "tenant-a",
    "status": "submitted",
    "version": 12
  },
  "context": {
    "authentication_profile": "application-step-up",
    "request_id": "request-71f"
  }
}
```

This is an illustrative internal structure, not a mandatory standard schema. The label `application-step-up` has meaning under the example’s application policy.

### 5.2. The source of each value is part of security

The PEP must distinguish:

| Value | Appropriate source in example |
|---|---|
| Caller’s account | Context established from trusted authentication and mapping |
| Actor/client | Supported authentication or delegation mechanisms |
| Action | Operation the handler will actually execute |
| Invoice tenant and status | Resource metadata from authoritative source |
| Membership and roles | Scoped relationship/permission management system |
| Authentication level | Verified authentication result or context |
| Export destination | Permitted configuration or input that passed corresponding validation |

Do not take `subject_id`, `role`, or `mfa=true` from the request body and treat them as trusted data.

Do not take a client-declared tenant as the invoice’s tenant without verifying against the real resource.

### 5.3. Action must match the actual effect

If an endpoint is checked as a read action yet subsequently performs a delete or role change, the decision was misapplied.

Routes, HTTP methods, and business operations must be mapped explicitly. For generic endpoints accepting multiple command types, the action must be determined for each actually accepted command.

Example:

```text
invoice.read
invoice.update
invoice.approve
invoice.delete
```

These four actions can have different permission sets and conditions. Permission to update certain fields does not automatically include permission to approve invoices.

### 5.4. Updates must evaluate what can be changed

Someone permitted to edit their display name is not implicitly permitted to edit department, tenant, or roles.

The PEP or business layer must control allowed fields and valid state transitions. If policy depends on resource state, both current state and proposed changes must be examined when needed.

For example, allowing editing “one’s own account” and accepting all fields can let a user self-escalate roles. Checking the right owner is insufficient for every update type.

## 6. Receiving and enforcing PDP outcomes

### 6.1. Understanding decision states accurately

Some policy engines have outcomes such as:

| Outcome | Conceptual meaning | How PEP must handle per contract |
|---|---|---|
| Permit | Request is allowed under evaluated conditions | Execute only within exact scope and mandatory accompanying requirements |
| Deny | Request is denied | Halt the protected operation |
| Not applicable | No matching policy for the request under engine semantics | Do not infer into unlimited permissions |
| Indeterminate or error | Outcome could not be determined, e.g. missing data or evaluation error | Handle error per safe policy; do not treat as Permit |

Not every engine uses the same names or outcome sets. The PEP must explicitly map outcomes of the actual mechanism.

An appropriate default for protected resources is permitting only when there is a valid permit decision and enforcement conditions are satisfied. Timeouts, unexpected responses, or incomplete data must not become unintended permission-opening paths.

### 6.2. Decisions must belong to the right request

If the PDP is remote, the PEP must communicate with the right decision source via appropriately protected and authenticated mechanisms.

Beyond reading `decision=PERMIT`, confusing responses across requests or reusing them across scopes must be avoided. Contracts may include:

- Request identifier or correlation.
- Evaluated subject, action, and resource.
- Policy version.
- Time limits or validity conditions.
- Mandatory enforcement requirements.

Do not use a decision “Lan may read invoice A” to let Minh delete invoice B.

A request ID aids correlation, yet does not authenticate the response on its own. Trust relationships with the PDP and communication correctness still must be protected.

### 6.3. Mandatory requirements accompanying decisions

Some models call mandatory actions or limits **obligations**. Example:

```json
{
  "decision": "PERMIT",
  "request_ref": "request-71f",
  "requirements": {
    "allowed_fields": ["id", "status", "total"],
    "resource_scope": {
      "tenant_id": "tenant-a"
    },
    "audit_required": true
  },
  "policy_version": "invoice-policy-18"
}
```

This is an illustrative contract, not a standard format.

The PEP needs to know how to apply each requirement. If it does not know how to mask fields, it cannot substitute returning the entire document. If it cannot enforce scope, it must not drop scope and run a broad query.

Timing of fulfillment also matters. Data restrictions must be applied before data is emitted. If policy requires a durable trail before the operation, the architecture must support satisfying that; logging afterward and returning an error cannot undo an already-occurred side effect.

Some systems distinguish mandatory requirements from optional advice. The PEP must understand the difference per contract, rather than treating all metadata as ignorable.

### 6.4. Additional authentication requirements do not yet permit the operation

If the outcome requires the user to re-authenticate or complete MFA, the PEP must not yet execute the sensitive operation.

The application initiates the appropriate additional step, verifies the outcome, and re-evaluates in the new context.

Do not receive a “needs MFA” label, let the operation proceed first, and prompt for authentication afterward. Nor take an account having MFA enrolled as proof the current session satisfied it.

## 7. Example PEP in the invoice approval API

The pseudocode below uses a permission evaluator and resource-version-based change control:

```text
function approveInvoice(request, invoiceId):
    authentication = authenticateRequest(request)
    if authentication is not valid:
        rejectUnauthenticatedAndStop()

    subject = resolveSubject(authentication.trustedIdentity)
    if subject is missing or subject is disabled:
        denyAndStop()

    invoice = loadInvoiceMetadata(invoiceId)
    membership = loadMembership(subject.id, invoice.tenantId)

    authorizationRequest = buildTrustedAuthorizationRequest(
        subject = subject,
        actor = authentication.trustedActor,
        delegation = authentication.trustedDelegation,
        membership = membership,
        action = "invoice.approve",
        resource = invoice,
        context = trustedAuthenticationContext(authentication)
    )

    decision = policyDecisionPoint.evaluate(authorizationRequest)

    if decision is not a valid matching PERMIT:
        recordDecisionFailureOrDenial(decision)
        stopAccordingToEndpointContract()

    if requiredControlsCannotBeSatisfied(decision):
        recordEnforcementFailure()
        denyAndStop()

    prepareRequiredControls(decision)

    result = approveInvoiceIfVersionMatches(
        invoiceId = invoice.id,
        expectedVersion = invoice.version,
        allowedTransition = "submitted_to_approved"
    )

    if result indicates changed resource:
        stopWithConflictAndRequireFreshEvaluation()

    recordOperationResult(subject, invoice, result)
    return allowedResponse(result, decision)
```

Function names express responsibilities, not actual library APIs.

### 7.1. Check before impact

The decision is applied before the invoice is approved. Do not update first and ask the PDP afterward, nor merely log “unauthorized” after already mutating state.

Side effects such as sending notifications, creating jobs, or calling external services must also sit properly in the flow. Do not let a denied request still trigger work the caller was not allowed to create.

### 7.2. Avoid using decisions on changed state

If policy was evaluated when the invoice was at version 12 yet another request altered it, the old decision may no longer fit.

Checking version or conditional updates binds the operation to the evaluated state. When no longer matching, stop or re-evaluate per the application’s consistency mechanism.

This is the **time of check to time of use (TOCTOU)** problem: state can change between check time and result usage time.

An invoice lock or version does not solve all external changes on its own, such as membership having just been revoked in another system. Consistency and staleness bounds for related sources must be defined according to operation risk.

### 7.3. Error responses should reflect operational causes

A policy-denied request and a request unable to be evaluated because the PDP failed are two different situations, even though both may not execute.

Endpoints must define appropriate responses, avoiding leaking out-of-scope resource info while letting logs distinguish policy errors, system errors, and enforcement errors.

Do not turn every infrastructure error into a “user lacks permissions” event and lose investigation capability.

## 8. PEP for lists, data exports, and batch processing

### 8.1. Permission to call an endpoint does not mean seeing all rows

Someone allowed to call `invoice.list` may still only be allowed to see data within a specific tenant or scope.

Enforcement can be implemented by:

- Constructing queries constrained by permitted scope.
- Using data filtering mechanisms with appropriate semantics.
- Checking objects before including them in results.
- Combining the above per architecture.

Do not return all data down to the browser and hide unauthorized rows there.

Pagination, total counts, and aggregations must also be considered. A list hiding contents while still revealing counts of unauthorized resources may fail requirements.

### 8.2. Filters need a safe execution contract

If the PDP returns filter conditions, the PEP or data layer must understand and apply them with accurate semantics.

Controlled condition structures or languages safely compiled via supported mechanisms should be used. Do not accept an arbitrary string and execute it as uncontrolled code or queries.

If a condition cannot be expressed in the target data store, the system must have an alternate way to enforce preserving permissions or deny, rather than silently dropping the condition.

### 8.3. Batch operations need explicit per-item scope

A request to approve 100 invoices may encounter objects with different permissions.

The application must decide all-or-nothing or partial processing, and evaluate corresponding actions/resources. Do not check only the first invoice and apply that permission to the remaining 99.

If partial execution is allowed, responses and effects must accurately reflect which objects were actually processed, without leaking unauthorized data.

### 8.4. Data exports and long-running streams

For large reports or long streams, an initial decision may remain in use over a significant timespan.

Lifetimes, re-check points, and how to stop when conditions are no longer met must be defined. Once data has been sent out, it cannot be recalled merely by changing a decision later.

The PEP must control data and destinations before emission per functional boundaries, while adhering to permission-change policies during execution.

## 9. Decision caches, freshness, and system failures

### 9.1. Cache is part of effective policy

Caching can reduce latency and network dependency, yet also extends how long a stale result is used.

A cache key with only `account_id` is usually insufficient. Decisions may also depend on:

- Identity domain and subject type.
- Actor or delegation relationship.
- Action.
- Resource and resource version.
- Scoped tenant, membership, and roles.
- Authentication level or timestamp.
- Policy version.
- Relevant attributes and conditions.

Do not reuse one Permit for another request merely because it is the same user.

If caches store results with field masking or scope restriction requirements, all such requirements must be retained and enforced. Storing only a boolean `true` can lose necessary restrictions.

### 9.2. Lifetimes and revocation must be explainable

When an account is locked or a role revoked, you must know which cached decisions may still be used.

Designs can use lifetimes, invalidation events, versions, or re-checks per architecture. There is no single right TTL for every operation.

Reading low-sensitivity content and modifying IAM configurations may need different freshness requirements. Choices should reflect impact scope while explicitly stating staleness tolerance limits.

Caching deny results also has effects: someone newly granted permissions may stay blocked until caches update. Grant latency and revocation latency must be examined separately.

### 9.3. Timeouts must not become unintended Permits

If the PDP does not respond, the PEP must have predefined behavior.

For protected resources, there should never be a branch like:

```text
If calling PDP fails:
    allow request to proceed
```

That branch turns incidents or induced failures into control-bypass paths.

A cached decision still valid under contract may be used if the design permits and has sufficient basis. Public policies evaluated locally may also continue serving public scope. Those cases need explicit conditions and bounds, rather than opening all permissions when the system fails.

If no valid allow basis exists, stop the operation and return an error matching the endpoint’s contract.

### 9.4. Designing availability without dropping controls

Availability can be improved by:

- Local policy evaluation with managed versions.
- Deploying PDPs with appropriate resilience.
- Caches with clear scope, lifetimes, and conditions.
- Bounded timeouts with controlled retries.
- Monitoring attribute sources and policy distribution failures.
- Separating public traffic from operations needing sensitive decisions.

The PEP must be able to observe which results came from fresh evaluation, cache, or valid fallback mechanisms. Otherwise, it is difficult to explain why a revoked permission was still accepted.

## 10. PEP in workload, delegation, and background task flows

### 10.1. Service identity does not replace user permissions

A backend may call an API using workload credentials. The API recognizes the service yet may not know which user is represented.

If business logic requires the user’s permissions, the PEP must have trusted evidence for that subject along with delegation scope. Do not take a caller-declared `user_id` inside a message as proof.

If a task runs under the service’s own permissions, the PEP must check the right service-specific policy rather than attaching a fabricated user.

### 10.2. Controls at task creation time and runtime may differ

Lan requests a report export. The API checks whether Lan may create the job, then a worker runs minutes later.

Two PEPs may be needed:

1. An intake PEP checking permission to create the task and requested scope.
2. A worker PEP checking execution permissions under the chosen model.

Context can distinguish:

```text
requested_by: Lan
executing_subject: reporting workload
represented_subject: present only when a valid delegation model exists
target_scope: accepted tenant and resources
```

If policy demands Lan’s permissions remain valid at runtime, the worker must re-check. If the service is allowed to finish accepted tasks under its own permissions, explicit limits are needed on service permissions and job content.

Copying all user roles into a message and using them indefinitely can keep stale permissions alive unintentionally.

### 10.3. Messages and contexts must be protected

The PEP at a worker needs to know where messages came from and which data may be used for authorization.

Permissions to write to queues, alter payloads, choose tenants, or pick export destinations can affect what the worker performs. Authenticating the broker does not automatically turn every field inside a message into trusted identity.

Workers must verify message contracts, allowed sources, and resource constraints under the trust model. Those checks are especially critical when workers hold broader permissions than requesters.

## 11. Auditing and operating PEPs

### 11.1. Recording both decision and enforcement

An illustrative event:

```json
{
  "event": "authorization_enforced",
  "subject_type": "human",
  "subject_account_id": "account-2048",
  "actor_client_id": "invoice-web",
  "action": "invoice.approve",
  "resource_id": "invoice-9001",
  "target_tenant_id": "tenant-a",
  "evaluated_resource_version": 12,
  "policy_version": "invoice-policy-18",
  "decision": "PERMIT",
  "enforcement_result": "APPLIED",
  "operation_result": "SUCCESS",
  "decision_source": "fresh_evaluation",
  "request_id": "request-71f",
  "occurred_at": "2026-10-01T08:00:00Z"
}
```

This is an illustrative schema.

Three outcomes must be distinguished:

- **Decision:** what did the evaluator conclude?
- **Enforcement result:** did the PEP accurately apply the decision and mandatory requirements?
- **Operation result:** did the final business operation succeed or fail?

The PDP returning Permit yet the PEP failing to enforce mandatory limits is an enforcement failure, not a successful access.

Conversely, the PEP enforcing permissions accurately while the database fails is an operation failure; it should not be logged as the user being denied by policy.

### 11.2. Sufficient info without logging credentials

Logs typically need stable identifiers, scope, action, resource, relevant versions, and actor info when delegation is involved.

Do not log passwords, private keys, session cookies, access tokens, or full user profiles just to prove permissions were checked.

If explaining attribute sources is needed, appropriate references or versions may be used instead of copying all sensitive data into every event. References can still enable activity correlation and must be protected.

### 11.3. Monitoring actual enforcement capability

Useful signals can include:

- Permit, Deny, and evaluation error rates.
- PDP and attribute-source latency.
- Decisions from cache and freshness of related data.
- Counts of inability to apply mandatory requirements.
- Version or changed-state errors.
- Access paths not going through intended controls.
- Divergence between decisions and actual operations.

A system counting only PDP calls does not prove the PEP blocked accurately. Behavior after obtaining decisions must also be observed.

### 11.4. Protecting enforcement configuration

Permission to alter gateway, middleware, action mapping, or check-mode configs can change effective access permissions.

It is necessary to control who can:

- Disable or bypass the PEP.
- Select another PDP or policy source.
- Change failure rules to permit.
- Change identity or attribute sources.
- Label resources as public.
- Change endpoint-to-action mappings.

A temporary flag to skip checks can become a long-lived access path if unmanaged. Changes to enforcement configurations must be treated as security changes with owners and appropriate trails.

## 12. Scenarios illustrating PEP boundaries

### 12.1. Gateway permits yet invoice belongs to another tenant

Lan has permission to call the invoice API, yet the identifier she sends points to tenant B’s invoice.

**Analysis:** the gateway may have enforced coarse API call permissions properly. The PEP at the service still must check permissions on the actual invoice. A Permit at the gateway must not be treated as permission to read all invoices.

### 12.2. PDP grants read with a restricted field list

The PDP permits reading `id`, `status`, and `total`, yet the default serializer returns additional internal info.

**Analysis:** the decision was enforced wrongly. The PEP or rendering layer must ensure only permitted fields leave. If unable to ensure this, do not return a broad response and treat logging as sufficient.

### 12.3. Policy changes yet an old Permit stays in cache

A role is revoked, yet the endpoint continues using a Permit cached by account ID.

**Analysis:** cache keys, lifetimes, versions, and update mechanisms must be examined. Decisions cannot be reused outside designed scope and timeframe. If revocation needs faster effectiveness, caching and update architecture must meet that bound.

### 12.4. Checking permissions after sending an email

An endpoint emails a document and checks the caller’s read permission on the document afterward.

**Analysis:** a PEP placed after the side effect did not protect the controlled operation. Rejecting the HTTP response afterward cannot retrieve sent data. Source permissions, send action, and target destination must be checked before triggering side effects.

## 13. Common design mistakes

| Mistake | Consequence | Appropriate design |
|---|---|---|
| Querying PDP yet not blocking the operation | Policy has no real effect | Bind decisions directly to execution flow |
| Checking after side effect already occurred | Data or state changed outside permissions | Enforce before the boundary needing protection |
| Trusting self-declared identity or tenant | Decisions based on wrong subject/resource | Use context and metadata from trusted sources |
| Gateway Permit makes backend allow any object | Cross-resource or cross-tenant access | Enforce permissions at needed granularity at service |
| Holding read role allows write endpoint | Wrong action | Map accurately to actual operation |
| Ignoring field-masking or scope-filtering requirements | Returning more data than permitted | Enforce full decision contract |
| PDP timeout permits traffic | Outages create control-bypass paths | Have safe failure policy and clear allow bases |
| Caching solely by username | Misusing decisions for other actions/resources | Retain full scope and validity conditions |
| Ignoring state changes before writing | Using permissions on stale state | Apply appropriate consistency mechanisms |
| Checking only at job creation time | Worker may execute outside policy at runtime | Define PEPs and subjects for each stage |
| Filtering in UI after sending all data | Data exposed even if not displayed | Filter before leaving the protection boundary |

## 14. Design questions you must be able to answer

1. Which operations and resources are protected, and which side effect does the PEP stand in front of?
2. Do all paths producing the same effect pass through necessary controls?
3. From which sources are subject, actor, action, resource, and context obtained?
4. Does the PEP use a local PDP, remote PDP, or another mechanism, and how are responses trusted?
5. How are non-Permit results, timeouts, or missing attributes handled?
6. Where are mandatory requirements such as scope, fields, and auditing enforced?
7. Do caches retain exact conditions, time bounds, and revocation impacts?
8. By what mechanism are write operations bound to evaluated state?
9. Do lists, exports, streams, and batches preserve the same permission semantics?
10. Do background jobs use requester permissions or workload permissions, and when are they re-checked?
11. Do logs distinguish decision, enforcement, and business outcome?
12. Who can change or bypass PEP configuration?

## 15. Key takeaways

The PEP is where authorization decisions become real access control. The PDP evaluates permissions; the PEP ensures only the right operations and right data are allowed, denied, or restricted.

An effective PEP needs trusted inputs, clear action mapping, actual resource control, and full enforcement of mandatory requirements. Successful authentication, valid tokens, or passing a gateway are insufficient to prove per-object permissions.

Identity lifecycles, role changes, caching, PDP errors, and asynchronous processing all affect enforcement results. Designs must preserve scope and freshness of decisions, place controls before side effects, and maintain auditing that explains what actually occurred.
