# Access Control

## 1. What Is Access Control in a Query DSL?

Access control is the set of mechanisms determining who is permitted to query which data sources, read which fields, view which records, and execute which operations. In a query DSL, access permissions are part of execution semantics: a query may be syntactically and type-wise valid yet still forbidden for the current caller.

For example, a user might write:

~~~text
from Orders
where status == APPROVED
select orderId, customerId, total
~~~

The query engine must verify whether the caller is allowed to read `Orders`, view `total`, and see orders across all customers or only those belonging to an authorized tenant or region. Checking only whether the query parses is insufficient.

In production systems, DSL queries arrive from editors, dashboards, APIs, or other services. Because query text and parameters can be user-controlled, the engine must enforce policies at a trusted boundary. Hiding buttons or fields in the UI does not replace backend authorization checks.

## 2. Goals of Access Control

A sound access control model should achieve these goals:

1. Only authenticated callers can access protected features.
2. Each caller can perform only actions matching their granted permissions.
3. Permissions are enforced consistently whether queries come from IDEs, APIs, batch jobs, or dashboards.
4. Data is scoped by tenant, organization, owner, or business boundary.
5. Sensitive fields are protected at the data layer, not merely in the UI.
6. Functions and operators with side effects are capability-controlled.
7. Expensive queries are bounded by timeouts, quotas, and cost budgets.
8. Allow and deny decisions are explainable and auditable.
9. Policies can evolve without editing individual query sources.
10. Permission changes can be tested and rolled out safely.

These goals must be balanced. Overly broad policies expose data; overly rigid or hard-to-configure policies block legitimate users from completing work. A clear design identifies subjects, resources, actions, conditions, and enforcement points.

## 3. Core Concepts

Access decisions typically evaluate these components:

| Component | Meaning | Example |
|---|---|---|
| Subject / Principal | Requesting user or process | user-104, service-reporting |
| Resource | Accessed data or capability | Orders, field customer.email |
| Action | Requested operation | read, export, aggregate, execute |
| Context | Request and environment attributes | tenant, time, device, source IP |
| Policy | Rule governing access | Analysts read orders only in their tenant |
| Decision | Evaluation outcome | Permit or Deny |
| Obligation | Required constraint when permitted | Mask email, limit to 100 rows |

A conceptual model:

~~~text
authorize(
    subject,
    action,
    resource,
    context
) -> decision
~~~

Example:

~~~text
subject: user-104
action: read
resource: Orders.total
context:
  tenant: north-region
  purpose: monthly-report
decision: permit
obligations:
  rowFilter: tenantId == "north-region"
  maxRows: 10000
~~~

A `permit` decision does not necessarily grant unrestricted access to the entire resource. Policies can permit queries accompanied by row filters, field masking, result limits, or auditing obligations.

## 4. Authentication vs. Authorization

Authentication and authorization answer two distinct questions:

- **Authentication:** who is the caller?
- **Authorization:** what is that caller allowed to do?

Systems authenticate users via sessions, tokens, certificates, or identity providers. Once authenticated, the system constructs a principal carrying an identity and verified claims. The query engine evaluates policies against this principal.

Example:

~~~text
authenticated principal:
  subjectId: user-104
  tenantId: north-region
  roles:
    - analyst
  groups:
    - finance-readers
~~~

A DSL must never let users self-declare principals or roles inside a query and treat them as proof of permission. Identity attributes must originate from trusted authentication sources, never from client-editable parameters.

### 4.1. Never Trust Identity Data Embedded in Queries

A query like the following cannot grant itself permissions:

~~~text
from Orders
where tenantId == "north-region"
options {
    role: "admin"
}
~~~

A `role` value in the query is merely caller-supplied data. The server must obtain the principal from the authentication context and enforce policies accordingly. Trusting client-supplied role or tenant fields lets users forge privileges.

### 4.2. Service Identities

Not all queries come from interactive users. Batch jobs, schedulers, or microservices may submit queries using service identities. Grant least privilege per service and log which service executed each query.

When a service acts on a user's behalf, preserve both caller identity and delegated identity for auditing. Avoid running all queries under a shared service account lacking initiator metadata.

## 5. Authentication Context in Query Execution

After authentication, the system can construct an immutable execution context for each request:

~~~text
QueryExecutionContext
  principalId: user-104
  tenantId: north-region
  roles: [analyst]
  scopes: [orders:read]
  requestId: req-812
  purpose: monthly-report
  issuedAt: ...
  expiresAt: ...
~~~

The context passes cleanly through parsing, validation, planning, and execution. Query source code cannot overwrite identities or claims in the context.

Context attributes are used to:

- Check source-level permissions.
- Inject row-level filters.
- Determine readable fields.
- Restrict callable functions.
- Compute quotas and cost budgets.
- Correlate audit events with requests.

If the query engine spans distributed services, propagate the context over authenticated, integrity-protected channels. Never trust raw client headers unverified by a gateway or identity service.

## 6. Source- and Action-Based Authorization

Before reading data, the engine must check whether the caller is allowed to perform the requested action on the source.

Common actions include:

- `Discover`: view source names or schemas.
- `Read`: read data.
- `Filter`: reference fields in conditions.
- `Project`: return fields in output.
- `Aggregate`: compute summaries over fields.
- `Join`: combine sources.
- `Export`: download or export data.
- `Subscribe`: subscribe to continuous data streams.
- `Execute`: invoke functions or stored queries.
- `Administer`: alter policies or metadata.

Do not assume `read` automatically grants every other action. For instance, a user may view specific fields onscreen without permission to export full datasets or launch long-running streaming subscriptions.

### 6.1. Separating Discover from Read

Sometimes users may know a source exists without reading its rows, or may not even be permitted to see the source's name. Policies must separately govern metadata discovery.

Autocomplete and schema browsers can also expose table, field, or API names. Language servers must apply appropriate permissions when surfacing workspace or remote schema registry metadata.

### 6.2. Joins and Multiple Sources

A query can read multiple sources:

~~~text
from Orders as o
join Customers as c on o.customerId == c.id
select o.orderId, c.name
~~~

The engine must verify permissions on both `Orders` and `Customers`, plus all fields referenced in joins, filters, and projections. Permission to read `Orders` does not imply permission to read `Customers`.

If any source is denied, the entire query should generally fail rather than returning silent partial results without clear semantics. If the DSL supports partial results, policies and diagnostics must make that explicit.

## 7. Role-Based Access Control (RBAC)

RBAC grants permissions via roles. Users are assigned one or more roles, and roles carry permissions.

Example:

~~~text
Role Analyst:
  Orders.read
  Products.read
  Reports.create

Role Operator:
  Orders.read
  OrderStatus.read
  Workflow.execute

Role Administrator:
  Orders.read
  Orders.manage
  Policies.manage
~~~

A principal with `Analyst` can read data and build reports, yet cannot modify policies.

### 7.1. Advantages of RBAC

- Easy to understand and manage when organizational roles are stable.
- Permissions are centrally defined.
- Role assignments are straightforward to audit.
- Roles can be reused across applications.

### 7.2. Limitations of RBAC

RBAC suffers from role explosion when permissions depend on tenants, regions, projects, time, or data attributes. An `Analyst` role might allow reading `Orders` in tenant A but not tenant B; bare roles cannot capture that distinction cleanly.

RBAC can be paired with ABAC: roles grant baseline capabilities while attributes of the principal, resource, and context scope access dynamically.

## 8. Attribute-Based Access Control (ABAC)

ABAC evaluates permissions using attributes of the subject, resource, action, and environment.

Policy example:

~~~text
permit read Orders
when
    subject.role == "analyst"
    and subject.tenantId == resource.tenantId
    and resource.classification <= subject.clearance
~~~

Attributes can cover:

- Subject: department, role, tenant, clearance, employment status.
- Resource: owner, tenant, classification, region, data category.
- Action: read, export, aggregate, update.
- Environment: time, network zone, device trust, request purpose.

ABAC fits scenarios where access depends on dynamic factors—for instance, analysts reading only their own tenant's data and viewing financial fields only under an approved reporting purpose.

### 8.1. Policy Evaluation

A policy engine may evaluate:

~~~text
decision = policyEngine.evaluate(
    principal,
    action,
    resource,
    environment
)
~~~

Outcomes may be `Permit`, `Deny`, or `NotApplicable`. Combining rules (such as deny-overrides or permit-overrides) must be defined when multiple policies apply. For sensitive data, deny-overrides is usually safer when explicit denials exist.

### 8.2. Attributes Must Come from Trusted Sources

ABAC is safe only when attributes are verified—for example, `tenantId` from verified tokens or identity services, `classification` from owner-managed metadata, and `purpose` from approved workflows.

Never accept arbitrary `clearance` or `department` claims straight from clients to drive access decisions.

## 9. Capability-Based Access Control

A capability is a scoped token granting a subject or process permission to perform an operation on a resource. Instead of relying solely on broad roles, the system passes tightly scoped capabilities.

Example:

~~~text
capability:
  action: read
  resource: Orders
  tenant: north-region
  fields:
    - orderId
    - status
    - total
  expiresAt: ...
~~~

Capabilities can be issued to a service or query session. They must be protected against forgery, unauthorized copying, or use past expiration.

Capabilities are useful when:

- A service needs narrow permissions for a single task.
- Users grant time-limited access.
- Queries run in plugin or sandbox environments.
- Callable functions must be strictly constrained.

Capabilities do not replace authentication. The system must still verify who presents the capability, its validity, expiration, audience, and scope.

## 10. Row-Level Security

Row-Level Security (RLS) restricts which records a caller can view. The same query source can return different record sets to two users.

For example, a policy restricts users to their own tenant's orders:

~~~text
policy Orders.read:
    rowFilter = Orders.tenantId == context.tenantId
~~~

User submits:

~~~text
from Orders
select orderId, total
~~~

The engine executes the equivalent of:

~~~text
from Orders
where tenantId == authenticatedContext.tenantId
select orderId, total
~~~

Security filters are injected server-side. Callers must not be able to remove or override them by altering query text.

### 10.1. Policy Filters vs. Query Filters

Query filters are conditions requested by users; policy filters are mandatory system conditions. Keep both separated in the query plan so the optimizer never strips out policies.

Example:

~~~text
userPredicate:
    status == APPROVED

securityPredicate:
    tenantId == context.tenantId

effectivePredicate:
    status == APPROVED
    and tenantId == context.tenantId
~~~

The engine can optimize the combined expression while guaranteeing that the security predicate executes on every execution path.

### 10.2. Database-Level Filtering

When backends support RLS, enforce policies directly in the database as an extra layer of defense in case the application misses a filter. Ensure database sessions receive verified identity contexts that callers cannot spoof.

Filtering solely in the application after fetching raw rows risks loading excessive sensitive data into application memory. Prefer pushing policies down to trusted data sources when semantics match.

## 11. Column-Level Security and Field Masking

Column-Level Security restricts which fields a user may read. A principal may view `orderId` and `status` while being barred from `customer.email` or `paymentCard`.

Example:

~~~text
Role Support:
  allow fields:
    - orderId
    - status
    - createdAt

  deny fields:
    - customer.email
    - payment.cardNumber
~~~

The engine must check field permissions in every position:

- Projection: can the field be returned?
- Filter: can the caller infer sensitive values via predicates?
- Join: can the field link sources?
- Grouping: can small group sizes leak values through aggregates?
- Ordering: can sort order reveal restricted field values?

Blocking a field solely in `SELECT` is insufficient. If a user cannot read `salary` yet can filter `salary > 100000` and count rows, they can still infer restricted values.

### 11.1. Masking

Masking transforms displayed values:

~~~text
customer.email = "a***@example.com"
~~~

Masking can run on outputs or via secure views. Specify whether masked fields may appear in filters, sorts, or joins—allowing raw values there can leak the unmasked data.

### 11.2. Aggregation and Inference

A user barred from individual records may still access statistics. However, single-element groups or closely overlapping queries can still leak personal records.

Controls include:

- Minimum group sizes.
- Query rate limits.
- Suppressing small groups.
- Differential privacy when statistical privacy is required.
- Auditing sequences of queries that could be combined for inference.

Never assume aggregation is automatically safe simply because direct identifiers are absent from outputs.

## 12. Tenant Isolation

In multi-tenant systems, each customer's or organization's data must remain isolated. Tenant identity must come from trusted authentication contexts and apply to every relevant query.

Example:

~~~text
context.tenantId = "tenant-A"

from Orders
where status == APPROVED
~~~

The query engine automatically enforces tenant constraints. Users cannot switch tenants by writing another `tenantId` predicate in the query.

### 12.1. Isolation Layers

Tenant isolation can be implemented via:

- Dedicated databases or schemas per tenant.
- Dedicated partitions or collections.
- Shared tables with tenant keys and RLS.
- Service layers enforcing policies.
- Defense-in-depth combinations.

Each approach carries distinct operational costs. Shared tables save resources yet demand that every query and index respect tenant boundaries. Separate databases provide stronger isolation at higher management overhead.

### 12.2. Propagating Tenant Context End-to-End

When queries span multiple steps or services, tenant context must propagate authentically. Intermediate steps must never drop context and query sources system-wide.

Tests must verify joins, subqueries, views, exports, caches, and background executions to prevent cross-tenant leaks.

## 13. Function and Operator Permissions

A query DSL may allow built-in function calls:

~~~text
from Orders
where geoDistance(customer.location, store.location) < kilometers(10)
select orderId
~~~

Functions can:

- Perform pure computations.
- Read data from other sources.
- Call external services.
- Create records or dispatch notifications.
- Access files or system resources.

Functions with side effects or data access require dedicated controls. Queries must never call arbitrary methods exposed in the host application.

### 13.1. Function Registry

A function registry can declare:

~~~text
Function: requireManualReview
  signature: (OrderId) -> ReviewRequest
  capability: review:create
  effect: external-write
  allowedRoles:
    - operator
    - workflow-service
~~~

During compilation or execution, the engine verifies that the function is exported and the caller holds the required capability.

### 13.2. Pure Functions vs. Side Effects

Pure functions depend solely on inputs and alter no external state, making them easier to optimize and cache. Side-effecting functions need execution policies, auditing, and often explicit confirmation or idempotency.

If a query DSL is intended for reading data, isolate writes and external actions into a separate command DSL or API, or require explicit per-action capabilities.

## 14. Parameter Binding and Preventing Injection

Never construct query DSL source by concatenating input strings:

~~~text
query = "from Users where name == '" + userInput + "'"
~~~

Inputs containing quotes or syntax fragments can alter query structure. Instead, use parameter binding:

~~~text
from Users
where name == :name
~~~

The engine parses the query structure once and passes `name` via a parameter object. Backends can use prepared statements or parameterized APIs.

Parameter binding helps:

- Separate syntax from data.
- Prevent injection.
- Reuse cached query plans.
- Keep data types explicit.
- Avoid escaping bugs.

Parameters cannot substitute source names, field names, or keywords unless permitted by the grammar. When dynamic column selection is needed, resolve identifiers via an allowlist and check permissions—never splice arbitrary strings into queries.

## 15. Controlling Access to Schemas and Metadata

Metadata itself can be sensitive. Table names, fields, relationships, and schema descriptions can reveal business models or system internals.

Language servers, schema browsers, and completion providers should enforce discovery permissions:

- Which sources are listed?
- Which fields are displayed?
- Are comments or business descriptions visible?
- Are relationships or foreign keys visible?
- Are symbols in private modules searchable?

An editor should not receive the entire sensitive schema and hide portions in the UI. If metadata is restricted, the server must never send it to the client.

When completion exposes only a subset of the schema, diagnostics must likewise avoid leaking restricted field names in suggestions or error messages.

## 16. Query Planning and Enforcement Points

Permissions must be enforced wherever execution is controlled. An illustrative pipeline:

~~~mermaid
flowchart TD
    A["Authenticated request"] --> B["Parse query"]
    B --> C["Resolve schema and symbols"]
    C --> D["Authorize sources and actions"]
    D --> E["Inject row and field policies"]
    E --> F["Build logical plan"]
    F --> G["Check cost and capabilities"]
    G --> H["Optimize with security constraints"]
    H --> I["Execute at trusted backend"]
    I --> J["Mask and validate result"]
    J --> K["Audit decision and outcome"]
~~~

Control points:

1. Before planning: verify sources, actions, and fields.
2. During planning: inject policy predicates and capability constraints.
3. Before execution: verify costs, quotas, and function permissions.
4. At the backend: enforce RLS or equivalent policies where supported.
5. Post-execution: mask outputs, bound exports, and write audit records.

Never check permissions solely once in the UI or at parse time. Access decisions must travel with the execution context and hold throughout execution.

### 16.1. Policy-Aware Optimizers

Optimizers may push filters down or reorder joins. They must preserve security predicates and never emit a plan that bypasses policies.

One approach tags policy nodes in the logical plan and requires every rewrite to preserve them. Another compiles policies into restricted backend views or sources.

### 16.2. Time-of-Check vs. Time-of-Use

Permissions can change between initial checks and actual execution. For long-running queries or background jobs, decide whether policies snapshot at start time or re-evaluate over time.

For sensitive operations, re-check permissions immediately before side effects or exports. Tokens and capabilities need appropriate lifetimes.

## 17. Query Costs, Quotas, and Resource Limits

Data access control goes beyond read permissions. An authorized user can still submit a query that exhausts system resources.

Common limits include:

- Maximum execution time.
- Maximum rows scanned.
- Maximum result rows.
- Maximum bytes returned.
- Maximum joins or subquery depth.
- Concurrent query limits.
- Per-user or per-tenant quotas.
- API rate limits.
- Memory and CPU budgets.

Example:

~~~text
queryOptions {
    timeout: 10s
    maxRows: 5000
    maxBytes: 20MB
}
~~~

Limits must be actively enforced by the engine—never merely accepted in query options without runtime enforcement.

### 17.1. Cost-Based Authorization

Policies can permit small queries while requiring approval or rejecting queries whose estimated cost exceeds thresholds. For example, analysts may query at most a specific date range or partition count.

Cost estimates are imperfect, so runtime guards remain essential to abort queries exceeding budgets.

### 17.2. Cancellation

When a client closes a page or aborts a request, the engine should cancel the query and release resources. Queries left running after clients disconnect waste quotas and degrade service for other users.

## 18. Auditing and Accountability

Auditing records who requested a query, what type of query ran, which policies applied, and the outcome.

An audit event may include:

~~~json
{
  "eventType": "query.authorization",
  "requestId": "req-812",
  "principalId": "user-104",
  "tenantId": "north-region",
  "action": "read",
  "resource": "Orders",
  "decision": "PERMIT",
  "policyId": "orders-tenant-read",
  "timestamp": "2026-11-15T03:00:00Z"
}
~~~

Audit fields can include:

- Principal and tenant.
- Resource and action.
- Policy version.
- Decision and reason.
- Query ID or normalized query hash.
- Duration, rows, and bytes returned.
- Execution outcome or error.
- Request/correlation ID.

### 18.1. Avoid Logging Unnecessary Sensitive Data

Audit logs should not store full query results or sensitive literals unless explicitly justified and protected. Log normalized query templates or hashes alongside redacted metadata.

Audit stores require dedicated access controls, retention policies, and tamper-evidence if used for compliance or investigations.

### 18.2. Audit Denials Too

Denials can signal misconfigurations or probing attempts. Log deny events with enough detail for investigation, without exposing restricted resource details back to unauthorized callers.

## 19. Policy Administration and Change Management

Policies can be managed in config files, a policy service, or a dedicated DSL. Example:

~~~text
policy orders-read {
    allow action read on Orders
    when principal.role in ["analyst", "operator"]
      and principal.tenantId == resource.tenantId
}
~~~

If written as a DSL, the policy language needs clear semantics, a parser, and a validator. Prevent policies from granting themselves privileges or allowing unauthorized users to edit policies.

### 19.1. Separation of Duties

Query authors need not be policy administrators. Role managers need not hold read rights to all data. Separating duties reduces the risk of one individual altering policies to access unauthorized data.

### 19.2. Policy Versioning

Policies need versions, owners, statuses, and change histories. Audit records should identify which policy version produced a permit or deny decision.

### 19.3. Policy Rollouts

Major policy changes can run first in shadow or dry-run mode:

- Evaluate the new policy without enforcing it.
- Compare new vs. old decisions.
- Measure affected request volume.
- Promote to enforcement after review.

This catches overly permissive or overly restrictive rules before disrupting users.

## 20. Fail-Open vs. Fail-Closed

If the policy service becomes unavailable, the system must decide whether queries proceed.

- **Fail-closed:** without a valid permit decision, deny access.
- **Fail-open:** allow access when policy checks cannot run.

For sensitive data, fail-closed is normally safer. Fail-open may be considered for low-risk public data under explicitly approved policies.

Never let an authorization timeout default to granted access. Implement timeouts, bounded retries, circuit breakers, and distinct diagnostics for policy service errors.

## 21. Caching and Access Control

Caching speeds up queries yet risks leaking data if cache keys omit security context.

Cache keys may need to include:

- Query plan or normalized query.
- Parameter values or secure hashes.
- Principal or security scope.
- Tenant ID.
- Policy version.
- Schema version.
- Data snapshot/version.

Returning tenant A's cached output to tenant B simply because query texts match leaks data. Partition caches by tenant or scope cached results strictly to matching security contexts.

When policies change, invalidate affected caches. If policy version is missing from cache keys, previously permitted results can continue serving after access is revoked.

## 22. Permissions in Subqueries, Views, and Stored Queries

Query DSLs often support nested queries, views, or named queries:

~~~text
view ActiveOrders {
    from Orders
    where status == APPROVED
}

from ActiveOrders
select orderId, total
~~~

The engine must define whether permissions evaluate under the caller or the view owner.

Two common models:

- **Invoker rights:** the query executes under the caller's permissions.
- **Definer rights:** the query executes under the permissions of the view's owner or service.

Definer rights work well for curated views, provided tight bounds prevent privilege-escalation bypasses. A view must never accidentally grant read access to underlying sources barred to the caller unless intentionally designed to do so.

Subqueries must never bypass row policies on inner sources. Policies must apply across every query nesting level.

## 23. Exporting and Sharing Results

Permission to view results in an editor does not imply permission to export or share data. Exporting moves data outside initial system controls.

Actions can be separated into:

- `query:execute`.
- `result:view`.
- `result:download`.
- `result:share`.
- `result:schedule`.
- `result:publish`.

Export policies can restrict:

- Row counts or file sizes.
- File formats.
- Sensitive fields.
- Target storage destinations.
- Share link lifetimes.
- Recipients.
- Watermarking or auditing requirements.

When exports land in object storage, enforce access control on direct file downloads as well—not solely on the export-creation endpoint.

## 24. Testing Access Control

Testing must verify both allowed and denied cases. Testing only happy paths misses data leaks.

### 24.1. Authentication Tests

Verify unauthenticated requests, expired tokens, wrong audiences, and invalid principals are handled properly.

### 24.2. Source Authorization Tests

Verify which sources each role or principal can and cannot read, and ensure aliases or subqueries cannot bypass policies.

### 24.3. Row-Level Tests

Populate multi-tenant data. Run identical queries as two principals and confirm each sees only records in their own scope.

### 24.4. Column-Level Tests

Verify restricted fields cannot be extracted via projections, filters, joins, grouping, sorting, or aggregates if inference is prohibited.

### 24.5. Function Capability Tests

Test pure and side-effecting functions. Principals lacking required capabilities must be blocked from sensitive actions.

### 24.6. Injection Tests

Pass parameters containing quotes, delimiters, and syntax fragments. Confirm values cannot alter query structure.

### 24.7. Tenant Isolation Tests

Verify joins, views, subqueries, exports, caches, and background jobs never leak data across tenants.

### 24.8. Policy Failure Tests

Simulate policy service timeouts and errors. Verify fail-open/fail-closed matches the configured policy.

### 24.9. Audit Tests

Verify both permits and denies record principal, resource, policy version, and request ID without leaking restricted sensitive values.

### 24.10. Concurrency and Revocation Tests

Revoke permissions mid-flight during long queries or exports. Confirm the system obeys documented semantics: permission snapshot, re-evaluation, or task cancellation.

## 25. Common Design Pitfalls

### Only Hiding Fields in the UI

Clients can still send queries directly to the backend. Enforce policies on the server and data source.

### Trusting Client-Sent Tenant or Role Claims

Users can forge context values. Obtain identities and claims from trusted authentication providers.

### Checking Fields Only in Projections

Restricted fields can still be inferred through filters, sorts, or aggregates. Check every field usage.

### Expecting Queries to Add Their Own Security Filters

Callers can delete or edit conditions. Inject policy predicates server-side and protect them through the optimizer.

### Skipping Policies in Subqueries or Views

Nested queries can become bypass paths. Enforce policies on every source node.

### Caches Ignoring Tenant Boundaries

One user's results can be served to another. Partition caches by security context and policy version.

### Allowing Arbitrary Functions

Queries can trigger uncontrolled APIs or side effects. Enforce a function registry and capability allowlists.

### Failing Open on Policy Service Errors

Infrastructure outages become unintended access grants. Pick fail behavior by data sensitivity and document clearly.

### Over-Logging in Audits

Logs can become a new leak vector. Log required metadata and mask sensitive parameters and results.

### Failing to Test Bypass Paths

Tests limited to simple queries miss joins, aliases, views, exports, and caches. Test every execution path.

## 26. Process for Designing Access Control in a Query DSL

Implement access control in this sequence:

1. **Identify principals.** How are users, services, and workloads authenticated?
2. **Inventory resources.** Which sources, fields, views, functions, and artifacts require protection?
3. **Define actions.** Which distinct permissions govern discover, read, filter, export, execute, subscribe, and administer?
4. **Select a policy model.** RBAC, ABAC, capability-based, or hybrid.
5. **Define trusted context.** Where do tenant, role, clearance, and purpose originate?
6. **Design row and field policies.** Specify filters, masking, and inference protections.
7. **Classify function effects.** Separate pure functions from side-effecting operations.
8. **Pick enforcement points.** Query planner, runtime, backend RLS, and output layers.
9. **Enforce resource limits.** Timeouts, quotas, scan budgets, and result sizes.
10. **Design auditing.** Record permits/denies, policy versions, and execution metadata.
11. **Manage caches and revocation.** Partition by security context and handle permission changes.
12. **Test positive and negative cases.** Cover tenants, subqueries, exports, caches, and policy failures.

Enforce least privilege: grant strictly the permissions required for the task and narrow scope when no longer needed.

## 27. End-to-End Example: Analyst Querying Orders

Suppose an analyst may read orders only within their tenant, view `orderId`, `status`, and `total`, must not view customer emails, and cannot export results—with a read cap of 5,000 rows.

Query submitted by user:

~~~text
from Orders
where status == APPROVED
select orderId, customerEmail, total
order by total descending
limit 10000
~~~

Execution context from identity provider:

~~~text
principalId: user-104
tenantId: tenant-A
roles: [analyst]
~~~

Policy:

~~~text
allow read Orders
when role == analyst

rowFilter:
  Orders.tenantId == context.tenantId

allowedFields:
  orderId, status, total

maxRows:
  5000

export:
  denied
~~~

Query engine steps:

1. Authenticate principal and build execution context.
2. Parse query and resolve `Orders`.
3. Authorize `read` action on the source.
4. Detect that `customerEmail` is outside `allowedFields` and reject the query or report a field-access error per policy.
5. Once the caller removes `customerEmail`, the engine still injects the tenant row filter.
6. Clamp effective `limit` to at most 5,000 rows.
7. Build a plan with protected policy predicates.
8. Execute against a backend enforcing RLS where available.
9. Record an audit event with principal, policy version, and outcome.

Revised user query:

~~~text
from Orders
where status == APPROVED
select orderId, status, total
order by total descending
limit 10000
~~~

The query returns only `tenant-A` data. Policy limits cap returned rows at 5,000. The user can inspect results within scope, while export requests remain denied.

This illustrates how access control operates across sources, fields, rows, result sizes, and actions regardless of whether the user writes filters themselves.

## 28. Conclusion

Access control in a query DSL determines which principals may discover, read, filter, join, export, or execute against each resource. A secure design pairs trusted authentication contexts with authorization policies across sources, actions, rows, fields, functions, and tenants.

RBAC suits stable role groups; ABAC expresses attribute-driven access; capabilities scope permissions to concrete tasks. Together with row-level security, column-level security, masking, quotas, and auditing, policies must be enforced on trusted servers and backends and preserved across subqueries, views, optimizers, caches, and exports.

When building, apply least privilege, parameter binding, policy-aware planning, resource limits, and controlled auditing. Test both permit and deny paths—especially tenant isolation, field inference, caching, and function side effects—so your query DSL delivers flexible querying while keeping data and resources strictly within authorized boundaries.
