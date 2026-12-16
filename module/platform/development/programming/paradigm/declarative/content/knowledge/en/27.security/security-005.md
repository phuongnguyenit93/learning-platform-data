# Least Privilege for Reading Data, Writing Data, and Managing Resources

A declarative program can describe a query, a transformation, a rule set, or a desired resource state. Yet the ability to express an operation does not equate to permission to perform it. The engine must determine who is making the request, which resources are affected, which actions are allowed, and what data scope is visible.

The principle of least privilege requires that each user, service, connector, and runtime component receive only the permissions needed for its specific task, within the necessary scope and duration. A read-only reporting component does not need write access to source tables; a worker updating order statuses does not need permission to drop schemas; a controller managing one namespace does not need cluster-wide administrative rights.

In declarative systems, this boundary is especially critical because a concise description can trigger many underlying operations. A single query can read multiple tables; a DSL can invoke functions; a desired-state document can cause a controller to create, modify, or delete resources. If permissions are checked only in the UI or at parse time, the engine can be abused to access out-of-scope data or perform unauthorized side effects.

This lesson builds a privilege model for data reading, data writing, and resource administration; applies it to SQL, Java Stream, logic/constraints, DSLs, and desired-state controllers; and covers testing, auditing, and operating permission policies.

## 1. The Principle of Least Privilege

Least privilege grants permissions according to actual need rather than granting broad rights upfront and hoping code uses only what it requires.

A permission policy must answer four questions:

1. **Principal:** Who or what component is making the request?
2. **Action:** Is it requesting read, write, execute, create, modify, delete, or administration?
3. **Resource:** Which specific resource is being accessed?
4. **Scope/condition:** Within which tenant, namespace, rows, columns, time window, or condition does the permission apply?

Example:

~~~text
principal: reporting-service
action: read
resource: reporting.orders
scope:
  columns: [order_id, created_at, total]
  tenant: tenant-42
  environment: production
~~~

This policy permits the service to read selected columns of a reporting table within a specific tenant. It does not grant permission to read the entire schema, modify orders, or create tables.

### Principles to Uphold

- **Deny by default:** if a permission is not explicitly granted, deny it.
- **Specific grants:** grant by action and resource, avoiding broad wildcards.
- **Narrow scope:** restrict by tenant, namespace, row, column, or project.
- **Separation of duties:** data reading, data writing, and administration may belong to different principals.
- **Time-bounded rights:** temporary permissions must expire or be revoked after the task completes.
- **Never trust client input:** tenant, role, or resource scope must be authenticated from trusted sources.
- **Enforce at execution points:** authorization must apply before data or side effects are accessed.
- **Explainable and auditable:** allow/deny decisions need policy versions and reasons sufficient for investigation.

Least privilege does not mean fragmenting permissions into thousands of unmanageable pieces. The goal is creating roles and policies with clear boundaries that are easy to review and revoke.

## 2. Authentication and Authorization

These two concepts solve different problems:

- **Authentication:** verifying the identity of the principal.
- **Authorization:** deciding what that principal may do on which resources.

Successful login does not mean a user can read every table. A service holding a valid certificate is still permitted to call only the APIs granted to its identity.

### Types of Principals

| Principal | Example | Typical Permissions Needed |
|---|---|---|
| Human user | Analyst, developer, operator | Read reports, run queries, administer within role scope |
| Application identity | Backend API | Read/write business data through services |
| Connector identity | Database connector | Read exact required schemas/tables |
| Worker identity | Job or stream processor | Read inputs, write designated outputs |
| Controller identity | Desired-state reconciler | Read and update resources inside managed namespaces |
| Administrator | DBA or platform operator | DDL, policy, role, and resource administration |

Never share a single account across users, APIs, connectors, and controllers. When all components share one credential, audits cannot tell who performed an action, and one compromised component gains all privileges of the others.

### Dedicated Service Identities

Each workload should have its own identity or a well-bounded group identity. Credentials should be provisioned via a secret manager, workload identity, or platform authentication mechanism; avoid embedding passwords/tokens in source code, DSLs, YAML, or plan caches.

Identities require a lifecycle: creation, rotation, revocation, expiration detection, and cleanup when a service is decommissioned.

## 3. Authorization Model: Principal, Action, and Resource

An authorization decision can be represented as:

~~~text
authorize(principal, action, resource, context) -> allow | deny
~~~

Context may contain the authenticated tenant, environment, time, request purpose, data classification, and approval state.

### Actions Must Be Distinguished

Common actions:

- discover/list metadata.
- read/query/execute.
- insert/create data.
- update/patch.
- delete.
- execute function/procedure.
- create/alter/drop schema or resource.
- grant/revoke permission.
- administer connection, secret, quota, or policy.

Do not lump everything into a single "access" right. A principal might be allowed to read a table without viewing sensitive metadata; update one column without deleting records; or create jobs without modifying the cluster.

### Resources Have Multiple Granularities

Resources can include:

- Database, schema, table, view, column, row.
- Object storage bucket, folder, object.
- API, endpoint, method, record.
- Stream, topic, consumer group, partition.
- DSL function, module, package, or execution plan.
- Cluster, namespace, workload, secret, quota.

Policies must specify how permissions inherit from parent levels to child levels. A database-level permission must not inadvertently grant full DDL rights when the intent was only connecting and reading one schema.

## 4. RBAC, ABAC, and Capability-Based Access

### Role-Based Access Control (RBAC)

RBAC assigns permissions to roles, then assigns roles to principals.

Example:

~~~text
role: report_reader
  - read reporting.daily_sales
  - read reporting.region_summary

role: order_writer
  - read sales.orders
  - update sales.orders.status

role: schema_admin
  - create/alter/drop objects in staging
~~~

RBAC is straightforward to manage when job duties are relatively stable. Avoid creating overly broad catch-all roles just to unblock a request quickly.

### Attribute-Based Access Control (ABAC)

ABAC makes decisions based on attributes of the principal, resource, and context:

~~~text
allow read if
  principal.department == resource.owner_department
  AND principal.clearance >= resource.classification
  AND context.environment == "production"
~~~

ABAC works well for tenants, data classifications, regions, or time constraints. However, complex policies require thorough testing and decision-explanation tooling.

### Capability-Based Access

A capability is a specific right conveyed via a scoped handle/token. For instance, a worker receives a handle permitting it only to read one object or update a specific resource issued by a controller.

Capabilities reduce reliance on global permissions, yet tokens must be unguessable with proper scopes, expirations, audiences, and revocation support. Never write capabilities to logs or place them in DSL source.

### Combining Models

A system may use RBAC for job roles, ABAC to scope tenants/classifications, and capabilities to grant temporary authority for a single operation. Regardless of model, policies must remain deny-by-default and be enforced at runtime.

## 5. Data Reading Permissions

Read permission is more than `SELECT` on a table. A query may touch schemas, metadata, views, functions, sequences, external sources, and data via connectors.

### Separating Metadata Discovery and Content Reading

An analyst might need to view table and schema names to write reports without reading tables containing personal identifiers. A service might need schema details to map fields without permission to list the entire database.

Distinguish separately:

- Permission to list databases/schemas/tables.
- Permission to view column names, types, and comments.
- Permission to read row data.
- Permission to read sensitive columns.
- Permission to inspect query history or execution plans.
- Permission to invoke functions that access data.

Metadata itself can be sensitive: table names, customer names, internal structures, and query history can reveal information.

### Column-Level Access

If a report requires only `order_id`, `created_at`, and `total`, the connector should be granted only those columns. Never grant full-table `SELECT` when columns hold emails, addresses, or tokens the service does not need.

### Row-Level Access

Row-level security restricts which records a principal can read, such as by tenant or management region. Predicates must rely on authenticated tenant/principal identity; never trust an arbitrary `tenant_id` sent by the client.

### Views and Derived Data

Views can expose a restricted surface of columns and rows. Verify the view's security mode and underlying object privileges according to the specific database. A view running with owner/definer privileges executes under the owner's authority; if misconfigured, it can become a privilege-escalation bypass.

Stored procedures and functions also require separate `EXECUTE` rights. In particular, routines executing with definer rights can access data the caller cannot read directly. Constrain inputs, schema resolution, dynamic SQL, and accessible resources; avoid letting callers pass arbitrary object names into privileged routines.

### Do Not Infer Permission from Query Validity

Parsers and type checkers confirm only syntax, names, and types. They do not prove the principal holds read rights for every source referenced in the plan. Authorization must run after resources are resolved and before the executor opens connectors.

## 6. Data Writing Permissions

Write privileges generally carry greater impact than read privileges because they alter state and can cause data loss.

Distinguish:

- Inserting new records.
- Updating allowed fields.
- Deleting records.
- Upsert/merge.
- Bulk loading.
- Executing stored procedures or functions with side effects.
- Writing output to topics, files, or object storage.

### Column-Level Restrictions

A service that only updates an order's `status` does not need permission to alter `customer_id`, `total`, or `created_at`. Granting column-scoped updates limits impact if the query or service is exploited.

### Row-Level Restrictions

If a service manages `tenant-42`, every write must be constrained to that tenant. Checking tenant in application code is insufficient if queries can omit predicates or use another connector. Enforce database policies/row-level security or a centralized enforcing data-access layer.

### Deletion Requires Explicit Policy

Delete rights should be separated from update rights. Policies may require soft deletes, retention windows, approvals, or staging-only deletions. An unpredicated bulk delete can cause severe damage.

### Transactions and Atomicity

Authorization must apply to every operation inside a transaction. If one statement in a transaction is denied, the engine must handle the transaction according to contract without leaving unintended partial side effects.

Do not assume database transactions span HTTP APIs, file storage, and message brokers. Multi-system workflows require idempotency, outbox/saga patterns, or appropriate compensation.

## 7. Resource Administration Permissions

Resource administration covers privileges that can alter the structure, accessibility, or operational cost of the entire system.

Operations to distinguish:

- Creating/altering/dropping databases, schemas, tables, views, and indexes.
- Creating/modifying/deleting streams, topics, and consumer groups.
- Creating jobs, schedules, or pipelines.
- Modifying clusters, namespaces, node pools, or workloads.
- Managing connections, credentials, and secrets.
- Granting/revoking roles and permissions.
- Modifying quotas, resource limits, or network policies.
- Editing policies, admission rules, or controller configurations.

A query writer does not need DDL rights. A pipeline deployer does not need role-granting rights. A controller managing resources in namespace A does not need permission to delete namespace B.

### Separation of Administrative Duties

| Role | Responsibility | Recommended Permissions |
|---|---|---|
| Data reader | Reporting, analytics | `SELECT` on designated views/tables |
| Data writer | Business updates | Specific `INSERT`/`UPDATE`, no DDL |
| Job operator | Running declared jobs | Submit/cancel jobs within a project |
| Resource operator | Managing workloads in scope | Create/update/delete designated resources |
| Security administrator | Managing identities and policies | Grant/revoke, secrets, policies |
| Database administrator | Schemas and storage | Scoped DDL/maintenance |

In small environments, one person might hold multiple roles, yet activating sensitive privileges should still be controlled and audited.

## 8. SQL Privilege Example

The following example illustrates PostgreSQL-style role grants. Exact syntax and default privilege details must be confirmed against the target database version.

~~~sql
CREATE ROLE report_reader NOLOGIN;

GRANT CONNECT ON DATABASE analytics TO report_reader;
GRANT USAGE ON SCHEMA reporting TO report_reader;

GRANT SELECT (order_id, created_at, total)
ON TABLE reporting.orders
TO report_reader;
~~~

This role has permission to read the listed columns. It has no permission to update or drop the table.

A separate writer role:

~~~sql
CREATE ROLE order_status_writer NOLOGIN;

GRANT CONNECT ON DATABASE sales TO order_status_writer;
GRANT USAGE ON SCHEMA sales TO order_status_writer;
GRANT SELECT (order_id, status, tenant_id)
ON TABLE sales.orders
TO order_status_writer;

GRANT UPDATE (status)
ON TABLE sales.orders
TO order_status_writer;
~~~

This establishes column-level privileges. To restrict rows by tenant, additional policies are needed while ensuring the tenant context comes from a trusted source.

### Never Grant Administrative Privileges by Default

Avoid granting `ALL PRIVILEGES` on a database/schema to an application role merely to make queries run. Never use superuser or database owner credentials as runtime service credentials.

Verify inherited privileges via role membership, `PUBLIC`, default privileges, schema ownership, and function execution. A narrow table grant is meaningless if the principal inherits broad rights through another role.

## 9. Authorization in Query Engines

Query engines typically operate in multiple stages:

~~~mermaid
flowchart TD
    A[Request + authenticated principal] --> B[Parse DSL / SQL]
    B --> C[Resolve names and resources]
    C --> D[Build logical plan]
    D --> E[Authorize plan and scopes]
    E -->|Allowed| F[Optimize and plan]
    E -->|Denied| X[Reject with audit event]
    F --> G[Executor]
    G --> H[Connector authorization / data source]
    H --> I[Read or write data]
~~~

Authorization must know which resources the plan actually references. Checking at the parser is too early because names may not yet be resolved; checking only inside the connector is too late if the engine has already exposed metadata or triggered side effects.

### Authorize the Entire Plan

The engine must traverse every source, sink, function, and resource in the plan. If a query joins three tables and the principal may read only two, the entire query must be rejected or rewritten according to an explicit policy.

Never silently omit a forbidden source and return incomplete results without notice, as that can produce wrong outputs and mask permission violations.

Optimizers may inline views, expand functions, push down predicates, or swap connectors. Therefore, the engine must ensure every rewrite preserves security scopes and resource provenance. Re-check the physical plan after optimization or allow only rewrites proven to preserve authorization. Authorizing a logical plan and blindly trusting every physical rewrite is insufficient.

### Re-Check at the Connector

Connectors should use least-privileged service identities at the backend. Engine authorization and backend permissions are complementary layers:

- The engine checks permissions for the end principal and application policy.
- The backend verifies the connector credential has permission to access the requested resource.

If a connector uses a very broad account, the engine must serve as a trusted reference monitor and every access path must pass through it. A secondary endpoint, debug console, or alternate connector could inadvertently bypass enforcement.

## 10. Java Stream Does Not Create a Security Boundary by Itself

Java Stream describes transformations over data the program has already fetched. `filter`, `map`, and `collect` do not replace authorization.

Example:

~~~java
List<OrderView> visibleOrders = orderRepository
    .findByTenantId(authenticatedTenantId)
    .stream()
    .map(order -> new OrderView(
        order.id(),
        order.createdAt(),
        order.total()
    ))
    .toList();
~~~

In this example:

- `authenticatedTenantId` must come from the authenticated principal.
- The repository must enforce the tenant restriction at the data-access boundary.
- `OrderView` contains only fields the caller is permitted to see.
- The query backend still requires appropriate restricted credentials and policies.

### In-Memory Filtering Is Not Enough

Do not read an entire table and filter tenants in a Stream. Out-of-scope data has already entered the process and can surface in heap dumps, logs, exceptions, or side channels.

Pushing predicates down to the database reduces read volume, yet authorization must be enforced by a trusted backend or data-access layer; client-passed predicates are not a security boundary.

### Projection Minimizes Sensitive Data

Mapping entities to DTOs containing only permitted fields implements data minimization. Never return full entities and rely on the UI to hide columns. Ensure serializers, debug outputs, and exceptions do not accidentally expose extra fields.

## 11. Permissions in Logic Engines and Constraint Solvers

Facts, rules, and constraints can hold sensitive information. A user might be permitted to run rules over a fact set without being permitted to view all facts or internal models.

### Separating Fact Reading and Rule Execution

A principal might:

- Be allowed to evaluate rules over a fact namespace.
- Not be allowed to enumerate all facts.
- Be allowed to view only aggregated or redacted results.
- Not be allowed to edit production rules.
- Not be allowed to load facts from other sources.

### Rules Can Trigger Side Effects

If a rule engine supports actions such as sending messages, calling APIs, or updating records, evaluation permissions and action-execution permissions must be separated. A rule should not elevate itself above the invoking principal's rights.

### Constraint Models and Outputs

Models can reveal personnel data, operational schedules, or resource constraints. Restrict:

- Who can view variables/domains/constraints.
- Who can submit instances.
- Who can read solution witnesses.
- Who can enumerate all solutions.
- Who can modify models or solver configurations.

Enumerating many solutions can consume CPU/memory and leak information across the solution set. Authorization and resource budgets must apply to enumeration as well.

## 12. DSL and Function Security

A DSL can offer a constrained vocabulary for users to describe queries or desired state. Yet a DSL is not automatically safe merely because it is not a general-purpose programming language.

### Allowlisting Functions and Operators

Expose only required functions:

- Pure computational functions.
- Functions reading from authorized sources.
- Data-writing functions only when the principal holds write permission.
- Administrative functions only in permitted environments/roles.

Disallow arbitrary DSL access to reflection, filesystems, shells, class loading, or networks without a clear use case and appropriate sandbox.

### Check Permissions After Name Resolution

Function names must resolve to function identities with explicit owners, capabilities, and resource dependencies. Never base permission decisions on raw name strings sent by the client.

### SQL/DSL Injection

Do not concatenate input strings to build SQL or DSL expressions. Use parameter binding for values and allowlists/AST construction for dynamic identifiers or operators.

~~~java
String sql = "SELECT order_id, total FROM sales.orders "
    + "WHERE tenant_id = ? AND status = ?";

PreparedStatement statement = connection.prepareStatement(sql);
statement.setString(1, authenticatedTenantId);
statement.setString(2, requestedStatus);
~~~

Parameter binding protects values from being interpreted as syntax. It does not authorize the tenant or ensure the status is valid; those require separate policies and validation.

### Do Not Let Optimizers Bypass Permissions

Rewrites, predicate pushdown, view expansion, and function inlining must preserve authorization semantics. Optimizers must not replace an authorized source with a broader one or drop row-level predicates.

## 13. Connectors and Service Identities

Each connector should use a distinct identity per workload type or scope:

- Read-only reporting connector.
- Order writer connector.
- Metadata/catalog connector.
- Object storage reader/writer.
- Message consumer/producer.

Do not share one omnipotent credential across all connectors merely for configuration convenience.

### Credential Handling

- Retrieve secrets from a secret manager or workload identity.
- Never place secrets in DSLs, query text, plans, logs, or benchmark artifacts.
- Restrict which humans and services can read secrets.
- Rotate and revoke credentials according to lifecycle.
- Use TLS and server verification where supported by the protocol.
- Restrict token audience and scope.

### Connector Capability Differs from Permission

Capability states which operations a connector supports; permission states which operations a principal may perform. That a connector supports `DELETE` does not mean every query is allowed to `DELETE`.

The planner must check both:

1. Is the operation supported by the backend?
2. Does the principal have permission to perform the operation on that resource?

## 14. Desired-State Controllers and Reconcile Permissions

Desired-state controllers compare desired state with observed state and invoke APIs to create, modify, or delete resources. Controller privileges are often broader than manifest submitters' privileges because controllers act on their behalf.

### Namespace/Resource Scoping

A controller managing deployments in namespace `team-a` might need:

- List/watch deployments, services, and configs in that namespace.
- Create/update/patch allowlisted resources.
- Read specific secrets if needed by the workload.
- Update the `status` subresource of controller-owned resources.

By default it does not need to:

- Delete namespaces.
- Read every secret in the cluster.
- Create cluster roles.
- Modify admission policies.
- Manage workloads in other namespaces.

### Separating Spec and Status Permissions

A controller might be allowed to update `status` without modifying user-managed `spec`. Conversely, a deployment operator might update certain `spec` fields without arbitrarily altering owner references or security contexts.

### Field Ownership

When multiple controllers manage the same object, define field ownership and conflict policies. If one controller overwrites a field managed by a security controller, it can disable policies even with only patch privileges.

### Deletion and Finalizers

Deleting a resource can trigger cascades or cleanup. Delete rights should be scoped by owner/reference and namespace. Finalizers must have idempotent logic, timeouts, and auditing; prevent a controller from pinning resources indefinitely or deleting out-of-scope data.

## 15. Confused Deputy and Delegated Privileges

A confused deputy occurs when a higher-privileged service is tricked by a lower-privileged caller into performing actions on the caller's behalf.

Examples:

- An API accepts `tenant_id` from a request and uses a service credential to read that tenant.
- A DSL user requests a function accessing a file readable by the connector identity.
- A controller uses cluster-wide rights to create resources from an unvalidated manifest.
- A job runner accepts a user-provided URL and uses an internal network identity to call a sensitive endpoint.

### Prevention

- Bind the authenticated principal and scope into the execution context.
- Never take tenant or owner from unauthenticated input.
- Authorize every resource after resolution.
- Restrict connector identities.
- Disallow users from passing arbitrary credential or connection names.
- Bind delegation tokens to audience, resource, and action.
- Log both caller and service identity in audits.

### Preserving Caller Identity

If an API calls the engine on a user's behalf, the engine needs to know both the actual caller and the service identity. Seeing only the service account loses the context needed to enforce row/tenant policies.

## 16. Multi-Tenant Isolation

Tenant isolation must be enforced end-to-end:

- Authentication establishes tenant membership.
- Authorization restricts resources and actions.
- Query plans preserve tenant scope.
- Connectors forbid out-of-scope access.
- Cache keys include tenant and authorization context.
- Logs/metrics do not leak other tenants' data.
- Background jobs preserve the right tenant across retries or replays.

### Never Trust `tenant_id` from a Query

If users can write `tenant_id` directly in a query, they can change the value to read another tenant. Tenant scope must be bound from authenticated context or enforced by database policies.

### Cache Isolation

Result caches or plan caches can leak data if keys omit tenant, role, row policies, or data classification. A plan might be reusable when query shapes match while data visibility differs; the engine must ensure authorization applies per request or that cache keys carry complete security context.

### Background Execution

Jobs running after a user's session ends need explicit policies on permissions at submission time versus execution time. Either snapshot authorization or re-check at runtime; the choice must be explicit and audited.

## 17. Resource Limits Are Part of Security

Even a read-only query can exhaust CPU, memory, connection pools, or storage. Least privilege must pair with quotas and execution budgets.

Common limits:

- Query timeouts and deadlines.
- CPU/memory budgets.
- Maximum rows/bytes scanned.
- Maximum result size.
- Maximum concurrent queries/jobs.
- Rate limits per principal/tenant.
- Solver time/memory limits.
- Maximum rule recursion or evaluation steps.
- Maximum resource counts and reconcile rates.
- API call budgets and retry budgets.

### Distinguishing Permissions and Quotas

Permissions answer "what may be done"; quotas answer "how much resource may be consumed." A principal permitted to run queries still needs budgets to prevent a single query from causing denial of service.

### Timeouts Do Not Replace Cancellation

On timeout, the executor must propagate cancellation down to operators and connectors, close resources, and resolve transactions. Merely returning an error to the client while the query keeps running in the background still consumes resources.

## 18. Policy Enforcement and TOCTOU

TOCTOU (time-of-check to time-of-use) occurs when permissions or resource state change between verification and execution.

Example:

1. The engine checks that the user may update an order.
2. The role is revoked or the order moves to another tenant.
3. The executor performs the write using the stale context.

### Mitigation

- Perform authorization close to the data-access point.
- Use transactions/snapshots when consistency is required.
- Pass policy versions or authorization contexts.
- Re-check before long-running sensitive operations.
- Enforce permissions in the backend as well.
- Bound the lifetime of jobs and tokens.

For long-running jobs, specify whether permissions are snapshotted at submission or re-evaluated at each step. Never let behavior depend accidentally on role cache state.

## 19. Auditing and Observing Permission Decisions

Audit events should answer:

- Who made the request?
- Which service executed it?
- Which action was requested?
- Which resource/scope was affected?
- Which policy version produced the allow/deny decision?
- Which reason or rule drove the decision?
- Which request/job/trace ID applies?
- What was the outcome and how many records/resources were affected?

### Do Not Write Sensitive Data to Audits

Do not record passwords, tokens, secrets, full query literals, or sensitive row payloads unless necessary. Record query fingerprints, normalized resource identifiers, and policy decision metadata.

### Auditing Reads and Writes

Read access also requires auditing when data is sensitive or compliance demands it. Writes, deletes, grants/revokes, and resource administration usually need finer-grained audit detail.

### Distinguishing Audit Logs and Application Logs

Application logs support debugging; audit logs provide evidence of actions and decisions. Audits require dedicated integrity, retention, and access policies. Anyone authorized to modify the application should not be able to freely erase their own audit trail.

## 20. Testing Permission Policies

Security tests must verify more than authorized access. Unauthorized principals must be proven denied along every path.

### Authorization Matrix

Build a principal × action × resource matrix:

| Principal | Read orders | Update status | Delete orders | Alter schema |
|---|---:|---:|---:|---:|
| report_reader | Allow | Deny | Deny | Deny |
| order_writer | Allow scoped | Allow scoped | Deny | Deny |
| job_operator | Scoped | Scoped | Deny | Deny |
| schema_admin | Per duty | Per duty | Per duty | Scoped |

"Scoped" must be made concrete with tenant/schema/environment in tests. Never let this label devolve into a global allow.

### Negative Tests

- Reading tables outside the allowlist.
- Reading sensitive columns.
- Reading another tenant.
- Updating ungranted columns.
- Unscoped deletes.
- Calling side-effecting functions with read-only rights.
- Creating resources outside the namespace.
- Reading out-of-scope secrets.
- Using revoked roles.
- Using expired or wrong-audience tokens.

### Bypass Testing

Exercise different access paths:

- Direct queries and queries through views.
- Queries via DSL and queries via API.
- Primary connectors and secondary connectors.
- Synchronous requests and background jobs.
- Sequential and parallel execution.
- Cache hits and cache misses.
- `EXPLAIN` and `EXPLAIN ANALYZE`.

Every access path to a resource must share the same enforcement contract.

### Policy Change Tests

Test role revocations, policy updates, tenant transfers, and resource ownership changes. Verify when changes take effect and which caches must be invalidated.

## 21. Policy Example for a DSL Engine

Suppose a DSL can read tables, aggregate data, and write results to a sink.

~~~text
query "daily-revenue"
  from reporting.orders
  where created_at >= parameter.start
  group by region
  select region, sum(total)
  into reporting.daily_revenue
~~~

Before executing, the engine must verify:

1. Is the principal permitted to run queries in this project?
2. Is read permission granted on `reporting.orders`?
3. Is read permission granted on `created_at`, `region`, and `total`?
4. Has tenant/row scope been applied?
5. Is write permission granted on sink `reporting.daily_revenue`?
6. Is write permission granted on the target sink columns?
7. Are scan, memory, output, and concurrency quotas sufficient?
8. Are connector identities properly scoped?

If the principal holds read-only rights, the engine must reject the sink write before starting any side effects. If permitted to write only to staging, the sink must not be swappable to production through an unauthorized parameter or alias.

## 22. Managing Privileges Across the Lifecycle

Privileges must be managed from principal creation until workload retirement:

1. Provision a dedicated identity for the workload.
2. Assign minimal roles/policies.
3. Deliver credentials over secure channels.
4. Verify permissions with policy tests.
5. Monitor usage and denied attempts.
6. Review privileges periodically and when duties change.
7. Rotate secrets and tokens.
8. Revoke roles/credentials when the service or user no longer needs them.
9. Verify old jobs, caches, and sessions cannot continue using revoked permissions outside policy.

### Just-in-Time Privilege

Some administrative operations need elevated privileges only briefly. Use temporary privileges with approval, expiration, and auditing. Do not keep always-active admin accounts in runtime.

### Break-Glass Access

Emergency access needs its own workflow: justification, duration, approver, audit, and post-incident review. Never turn break-glass accounts into daily-use roles.

## 23. Common Anti-Patterns

**Using a superuser for the application.** A single query bug can alter the entire system. Create dedicated service roles with narrow grants.

**Sharing credentials across all connectors.** Hinders auditing and expands blast radius. Separate identities by source and workload.

**Filtering tenants after reading data.** Out-of-scope data has already entered the process. Enforce at data sources and authorization boundaries.

**Trusting client-sent `tenant_id` or roles.** Clients can tamper with input. Derive context from the authenticated principal.

**Granting DDL rights to query writers.** One query injection can destroy schemas. Separate data writes from resource administration.

**Using hidden UI buttons as authorization.** APIs can still be invoked directly. Enforce at servers/engines/connectors.

**Giving DSL functions arbitrary access.** The DSL becomes a gateway to filesystem/network/secrets. Allowlist functions and capabilities.

**Caching without tenant/policy awareness.** Can return another principal's data. Tie security context into caching strategies and re-authorize.

**Failing to audit sensitive reads.** Hinders data-exposure investigations. Record controlled audit metadata.

**Timeouts that only return errors to clients.** Background operations keep running. Propagate cancellation and clean up.

**Policies with broad wildcards.** Obscures inherited privileges. Review effective permissions and role memberships.

## 24. Process for Designing Least Privilege

When deploying a declarative workload to a real environment:

1. List principals: users, APIs, workers, connectors, controllers.
2. List resources: sources, sinks, functions, secrets, compute, and metadata.
3. List distinct actions: discover, read, write, execute, administer.
4. Define scope by tenant, row, column, namespace, and environment.
5. Create small duty-based roles and separate administrative privileges.
6. Design enforcement in both the engine and the backend.
7. Bind identity/scope from trusted sources into the execution context.
8. Verify query plans, functions, and connectors stay within scope.
9. Add quotas, timeouts, cancellation, and auditing.
10. Write allow/deny tests and probe bypass paths.
11. Check inherited privileges, caches, and background jobs.
12. Review, rotate, and revoke across the lifecycle.

## 25. Pre-Deployment Checklist

- Each workload has its own service identity.
- Authentication is separated from authorization.
- Default is deny.
- Read, write, execute, and administer are explicitly separated.
- Read privileges are restricted by schema/table/column/row as needed.
- Write privileges are restricted by action, column, row, and tenant.
- DDL, grant, secret, and cluster administration belong to separate roles.
- DSL functions and connectors are allowlisted.
- Query plans are authorized after resource resolution.
- Backend credentials also follow least privilege.
- Tenant scope never comes from unauthenticated input.
- Caches and background jobs account for security context.
- Resource quotas, timeouts, and cancellation are enforced.
- Audits record principal, action, resource, decision, and policy version.
- Negative tests cover every critical bypass path.
- Privileges have review, expiration, rotation, and revocation processes.

## 26. Self-Check Questions

1. How does least privilege differ from merely hiding features in the UI?
2. Why does successful authentication not entitle reading every table?
3. Contrast RBAC, ABAC, and capability-based access.
4. Why can metadata and query history also be sensitive?
5. How do you restrict read permissions by column and by tenant?
6. Why should `UPDATE` rights be separated from `DELETE` and DDL?
7. Is filtering in memory with Java Stream a security boundary?
8. Why do functions in a DSL need explicit capabilities?
9. How can confused deputy occur between an API and a connector?
10. Does a controller reconciling within a namespace need cluster-admin?
11. How must plan/result caches account for authorization context?
12. Distinguish permission, quota, and execution budget.
13. How does TOCTOU affect long-running jobs?
14. What information should be audited without leaking secrets?
15. Which negative test proves a principal cannot cross tenant scope?

Least privilege must be enforced end-to-end from principals, query/DSL plans, and executors down to connectors and resource controllers. Separate read, write, and administrative privileges; restrict by resource and scope; check at execution points; and test denied cases too. When every workload holds only the exact permissions required, a bug in a query, rule, or controller has a smaller blast radius, and the system is easier to audit, revoke, and operate safely.
