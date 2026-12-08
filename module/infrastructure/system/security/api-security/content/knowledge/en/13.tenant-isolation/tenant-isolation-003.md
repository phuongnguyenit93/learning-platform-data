# Object, Property, Cache, and Event Isolation

## 1. What Is Tenant Isolation?

In a multi-tenant system, multiple organizations or customers share a single application, infrastructure, or data store. Tenant isolation ensures each tenant can access and affect only the data, resources, and business flows within its granted scope. Isolation is not merely adding a tenant_id column to the database. It must be maintained end-to-end from resolving the request's tenant through querying objects, reading/writing properties, caching, queues, events, files, reports, and background tasks.

An API can authenticate the caller properly yet still violate isolation if:

- A user in tenant A swaps an object ID to read or modify an object in tenant B.
- A query fetches an object by ID while forgetting to filter by tenant.
- A response DTO returns fields or relationships belonging to another tenant.
- A cache shares keys by URL, causing A's response to be served to B.
- An event consumer receives an event from A but processes it under B's tenant context, or ignores tenant context altogether.
- A background job stores only an object ID without a trusted tenant identity.
- File storage, search indexes, exports, or logs use paths/keys not partitioned by tenant.

The goal is to ensure every operation carries a verified tenant context, every object is accessed within the proper scope, every property is allowed by the use case, and every data replica preserves tenant boundaries.

## 2. Distinguishing Tenant Isolation, BOLA, and BOPLA

These control layers are related but do not replace one another:

| Control | Question | Example Vulnerability |
|---|---|---|
| Function authorization | Is the tenant/user allowed to invoke this function? | User calls a tenant administration endpoint |
| Object-level authorization (BOLA) | Does the principal have permission on the specific object? | User A reads B's order ID |
| Property-level authorization (BOPLA) | Which fields on the object may the principal read/modify? | User A reads internalNotes or modifies role |
| Tenant isolation | Do data and resources stay within tenant boundaries across all layers? | A's cache, event, or file is accessed by B |

Tenant isolation is a cross-cutting principle, not a single check in a controller. An object may belong to the same tenant yet still be inaccessible to a user; conversely, a multi-tenant support agent may be permitted to access certain objects across multiple tenants within their job scope. In that case, there must be a clear delegated access policy with justification and auditing.

## 3. Determining a Trusted Tenant Context

Tenant context identifies the tenant on whose behalf a request or task is executing. It may be selected via subdomain, URL, header, or token claim, but client-supplied values are merely input data, not proof of permission.

A secure tenant resolution flow typically includes:

1. Authenticate the principal from a session or access token.
2. Receive the tenant the user intends to operate in, e.g., from a subdomain or tenant selector.
3. Verify the principal has an active membership or delegated grant for that tenant.
4. Verify the tenant is active, unlocked, and compatible with the client/application.
5. Create an immutable tenant context for the request, bound to the principal, request ID, and permission scope.
6. Pass this context to application services, repositories, caches, and dependencies that need tenant awareness.

Never blindly trust X-Tenant-ID, tenantId in JSON, query strings, or custom client-sent headers. Never extract the tenant from a claim without verifying signature, issuer, audience, and expiration. Even when a token has a tenant claim, understand whether it represents the active tenant or merely a list of tenants the principal may join.

Example:

~~~text
Principal: user-42
Requested tenant: tenant-A
Membership: user-42 belongs to tenant-A, status ACTIVE
Tenant context: tenant-A / user-42 / request-abc
~~~

If the same user-42 switches to tenant-B, the server must verify membership in B and create a new context. Never reuse context A in request B or change tenant context mid-way inside a single transaction.

### 3.1 Subdomains, Paths, and Headers

Common tenant selection methods:

| Selection Method | Example | Required Controls |
|---|---|---|
| Subdomain | tenant-a.example.com | Host allowlist, verified domain-to-tenant mapping, and membership check |
| URL path | /tenants/tenant-a/orders | Cross-check tenant in path against principal and permissions |
| Header | X-Tenant-ID: tenant-a | Treat as tenant selector; verify membership server-side |
| Token claim | tenant_id=tenant-a | Full token verification, audience, and claim semantics |
| Session state | Active tenant stored in server-side session | Revalidate when membership or tenant status changes |

No method is automatically secure. Subdomains aid routing and UX, but the Host header can be spoofed if proxies/apps do not validate domains. Tenants in paths are easy to observe, yet clients can still change IDs. Headers are convenient for APIs but are not a source of trust. Permissions must be verified after resolving the tenant in every case.

### 3.2 Support Staff and Multi-Tenant Access

If support staff are allowed to access multiple tenants, do not create an unrestricted super-admin account that bypasses tenant scoping. Use scoped support permissions:

- Only assigned tenants or tenants in the support queue.
- Only the data types and actions required for the task.
- Time-bound access or break-glass procedures when necessary.
- Access justification and a referenced ticket/case.
- Dedicated auditing for tenant switching and viewing sensitive data.

Switching tenants must be a controlled action. Never let a client simply modify a header and continue using previous permissions.

## 4. Choosing a Multi-Tenant Storage Model

There are three common models. The choice affects isolation strength, operational cost, scalability, and blast radius.

| Model | Organization | Advantages | Risks/Costs |
|---|---|---|---|
| Dedicated database per tenant | Each tenant has its own database or cluster | Strong data boundary; backups/restores and keys can be separated | Higher cost, migration, connection, and operational overhead |
| Dedicated schema per tenant | Shared database, each tenant has a schema | Separate namespaces; permissions can be scoped per schema | Complex schema/migration management; search_path or DB permission bugs can cross boundaries |
| Shared tables | Multiple tenants share tables, each row has a tenant key | Easy to scale tenant count; optimizes resources and migrations | Heavily dependent on tenant scoping, constraints, RLS, and testing |

A hybrid model can be used: large tenants or those with special regulatory requirements get dedicated databases, while smaller tenants use shared tables. Regardless of the model chosen, the application still needs object-level and property-level authorization. A dedicated database does not automatically mean every user in that tenant is authorized to access every object in it.

With shared tables, every table containing tenant data must have an explicit tenant key. Relationship tables, child tables, audit tables, and state tables must also maintain tenant ownership or link to a tenant-scoped object.

## 5. Schema Design and Data Constraints

### 5.1 Attaching the Tenant Key to Objects

A shared table might look like:

~~~sql
CREATE TABLE orders (
    tenant_id UUID NOT NULL,
    order_id UUID NOT NULL,
    customer_id UUID NOT NULL,
    status TEXT NOT NULL,
    total_amount NUMERIC(18, 2) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, order_id)
);
~~~

The composite primary key (tenant_id, order_id) expresses that the object is identified within the tenant scope. Even if order IDs are guaranteed globally unique, keep the tenant key in queries and constraints to reinforce the boundary.

### 5.2 Preventing Cross-Tenant Relationships with Composite Foreign Keys

If both customer and order belong to a tenant, the relationship must ensure the order's customer resides in the same tenant:

~~~sql
CREATE TABLE customers (
    tenant_id UUID NOT NULL,
    customer_id UUID NOT NULL,
    display_name TEXT NOT NULL,
    PRIMARY KEY (tenant_id, customer_id)
);

ALTER TABLE orders
ADD CONSTRAINT fk_orders_customer_same_tenant
FOREIGN KEY (tenant_id, customer_id)
REFERENCES customers (tenant_id, customer_id);
~~~

This constraint prevents an order belonging to tenant A from referencing a customer belonging to tenant B, even if the application has a bug. Do not rely solely on code checks; use database constraints to enforce invariants that can be expressed relationally.

For child tables such as order_items, documents, or comments, include the tenant key in foreign keys to the parent. For many-to-many join tables, store the tenant key and constrain both sides to the same tenant unless business rules explicitly allow cross-tenant relationships.

### 5.3 Unique Constraints and Indexes

If an email or slug only needs to be unique within a tenant, the constraint must include the tenant:

~~~sql
CREATE UNIQUE INDEX uq_tenant_customer_email
ON customers (tenant_id, lower(email));
~~~

If a unique constraint is placed globally on email alone, one tenant can unintentionally impact another and leak whether an email is already registered. Conversely, if business logic requires globally unique emails, apply the global constraint intentionally and handle error messages to avoid enumeration.

Query indexes should usually lead with the tenant key when most queries are tenant-scoped, such as (tenant_id, status, created_at). Choose indexes based on actual workloads; indexes do not replace tenant predicates in queries.

## 6. Tenant Scoping in Object Queries

A common bug pattern is fetching an object by ID and then checking the tenant—or forgetting to check altogether:

~~~java
Order order = orderRepository.findById(orderId)
    .orElseThrow(NotFoundException::new);
~~~

In shared tables, queries should restrict by tenant from the start:

~~~java
Order order = orderRepository
    .findByTenantIdAndOrderId(actor.tenantId(), orderId)
    .orElseThrow(NotFoundException::new);
~~~

Here, the tenant ID must come from the verified tenant context, never directly from the request body. After locating the object within the tenant, still check the user's permissions on the object and the requested action.

### 6.1 Tenant-Scoped Repositories

Create repository methods or data access abstractions that require passing the tenant context:

~~~java
interface OrderRepository {
    Optional<Order> findByTenantIdAndOrderId(
        TenantId tenantId,
        OrderId orderId
    );

    List<OrderSummary> findSummaries(
        TenantId tenantId,
        OrderFilter filter,
        PageRequest page
    );
}
~~~

Avoid exposing arbitrary query APIs like findById to business services if they can easily be called without a tenant. For multi-tenant administrative tasks, create a separate abstraction representing elevated privileges and requiring justification/auditing.

### 6.2 Lists, Search, Pagination, and Aggregations

It is not only single-object endpoints that need tenant filters. The following queries must also be scoped:

- Lists, search, and autocomplete.
- Counts, sums, averages, dashboards, and reports.
- Exports, bulk updates, and bulk deletes.
- Subqueries, joins, ORM relationships, and lazy loading.
- Native SQL, stored procedures, and user-configured queries.
- GraphQL resolvers and DataLoaders.

A paginated list might not return records from another tenant, yet total counts or facets can still leak data volume. All aggregations and pagination metadata must also be computed within the tenant scope.

For pagination, cursors should be bound to the tenant or query context, and signed or integrity-verified if clients can tamper with them. Do not allow a cursor from tenant A to work in tenant B. Always enforce the server-side tenant filter even if the cursor already embeds a tenant ID.

### 6.3 Bulk Operations

For requests containing multiple IDs, do not query all of them and then update whichever ones exist. Filter by tenant and define clear behavior if some IDs do not belong to the current tenant. Avoid returning detailed errors that help attackers enumerate IDs from other tenants.

Bulk exports/updates should have batch size limits, quotas, and auditing. Do not allow a request with a massive ID list to leak data or cause overload.

## 7. Database Row-Level Security

Row-Level Security (RLS) can add a defensive layer in the database. In PostgreSQL, policies can restrict rows according to the transaction's tenant context:

~~~sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders FORCE ROW LEVEL SECURITY;

CREATE POLICY orders_tenant_isolation
ON orders
USING (
    tenant_id = current_setting('app.tenant_id', true)::uuid
)
WITH CHECK (
    tenant_id = current_setting('app.tenant_id', true)::uuid
);
~~~

USING restricts existing rows that can be read/updated/deleted; WITH CHECK restricts new rows or post-update values. Variable names and setup methods are illustrative; handle unset or invalid contexts so access defaults to deny.

In each transaction, the application sets the tenant context using a transaction-local mechanism, such as SET LOCAL or set_config:

~~~sql
SELECT set_config('app.tenant_id', :tenant_id, true);
~~~

The true parameter scopes the value to the current transaction. This is critical when using connection pools: if tenant context is set at the session level and never reset, reused connections may retain the prior request's context.

Important considerations:

- Use a database role that is not a superuser and lacks the BYPASSRLS attribute.
- Table owners may bypass RLS depending on configuration; FORCE ROW LEVEL SECURITY helps apply policies to owners in many cases, though it does not replace privilege management.
- Never allow the application role to arbitrarily switch tenant context to client-supplied values. Set it only after server-side membership verification.
- Set the context and run queries within the same transaction/connection.
- Handle missing, null, or malformed contexts or reused transactions; fail closed.
- RLS does not protect tables without policies enabled, views/functions executing with elevated privileges, or other access paths if misconfigured.
- Keep tenant filters in repositories and authorization in the application; RLS is an additional defense layer.

Custom configuration variables like app.tenant_id are application-set context, not unforgeable credentials. If an attacker exploits SQL injection and can execute SQL under the same database role, they can attempt to change the context and query other tenants. Therefore, still use parameterized queries, minimize database privileges, prevent SQL injection, and test policies using the exact runtime role. RLS mitigates the impact of ordinary query mistakes; it should not be treated as a boundary against a fully compromised application role.

RLS is especially valuable with shared databases and multiple services accessing the same data. However, policies must be tested under the actual application database role, not solely under a DBA account.

## 8. Property Isolation Within a Tenant

Tenant scoping an object does not mean a principal can read every property. For example, user A in tenant A may be allowed to view an employee profile in tenant A, but must not read salary, disciplinaryNotes, or internalRiskScore if their role forbids it.

Property classification:

| Category | Examples | Control |
|---|---|---|
| Tenant public | Organization display name, public logo | Visible to anyone authorized to view the tenant |
| Tenant internal | Operational settings, internal notes | Appropriate groups/roles within the tenant only |
| Personal | Email, address, phone number | Subject or authorized delegates |
| Highly sensitive | Salary, national identifiers, payment details | Narrow permissions, auditing, and possibly step-up authentication |
| System-managed | tenantId, ownerId, createdBy, plan state | Server-managed; client cannot write directly |
| Security/admin | role, permission, policy, integration secret | Authorized administrative flows only |

### 8.1 Response Projection

Never serialize full entities and hope the frontend hides fields. Use per-use-case response DTOs and map only allowed properties. If an API returns the same object to multiple roles, policy must decide which fields appear in the current representation.

Example employee endpoint:

~~~java
EmployeeResponse getEmployee(
    TenantContext tenant,
    Principal actor,
    EmployeeId employeeId
) {
    Employee employee = employees
        .findByTenantAndId(tenant.id(), employeeId)
        .orElseThrow(NotFoundException::new);

    policy.requireCanReadEmployee(actor, employee);

    return new EmployeeResponse(
        employee.id(),
        employee.displayName(),
        employee.email(),
        policy.canReadSalary(actor, employee)
            ? employee.salary()
            : null
    );
}
~~~

Clearly define the semantics of hidden fields. Consider separate DTOs or omitting fields from the response instead of returning null if null can be confused with empty data. Never place sensitive properties into caches or intermediate serializers before policy evaluation.

### 8.2 Request Allowlists and Mass Assignment

Request DTOs should contain only fields that tenant members are allowed to edit in that use case. Never bind JSON directly to entities containing tenantId, ownerId, role, billingPlan, creditLimit, or securitySettings.

When creating an object, the server reads the tenant from the context and assigns it to the entity. When updating, the server loads the object scoped by tenant and applies domain methods. If the client sends a different tenantId, reject or ignore it per an explicit contract; never change ownership solely because the payload contains that field.

Moving an object from one tenant to another is a special administrative operation requiring dual-sided permission checks, dependency validation, handling of related data, and auditing. Never perform it via an ordinary PATCH.

## 9. Cache Isolation

Caching is one of the easiest places to break tenant boundaries because a cache hit can bypass application services. If cache keys fail to distinguish tenant, user, or policies affecting the response, A's data can be returned to B.

### 9.1 Designing Cache Keys

For tenant-scoped data, cache keys must at minimum partition by tenant. Depending on the response, they may also need user, role/policy version, locale, feature configuration, and data version:

~~~text
tenant:{tenantId}:order:{orderId}:view:{representationVersion}
tenant:{tenantId}:catalog:{locale}:{catalogVersion}
tenant:{tenantId}:dashboard:{roleScope}:{period}
~~~

These are illustrative examples. Do not mechanically dump every claim into the key; determine precisely which factors cause the response to vary. For personalized or sensitive responses, avoiding shared caches is often safer and easier to control.

Never take the tenant ID in a cache key from an unverified header. Keys must be built from a trusted tenant context after membership verification. Never use raw bearer tokens as part of cache keys or logs.

### 9.2 Cache Values and Cache Metadata

The tenant ID should be attached to the cache entry or metadata to detect key/value mismatches. If objects are cached by a global ID, still verify the object's tenant on read before returning it. Do not treat a cache hit as proof that an object belongs to the current tenant.

For list/query caches, keys must reflect the tenant, filters, sorting, pagination, and any policy scopes affecting results. Avoid reusing cache entries from a broad query to serve a narrower query without safe re-filtering.

### 9.3 Invalidation

When data or permissions change, invalidation must match the tenant scope:

- Object updates: delete or update the object's key and dependent lists/aggregates.
- Permission revocation: invalidate representations containing data the principal may no longer view.
- Tenant deletion or closure: invalidate the tenant's cache namespace.
- Configuration or feature flag changes: invalidate configuration-dependent keys.
- Moving an object between tenants: purge both the old and new namespaces and handle related caches.

Short TTLs do not replace invalidation when permission changes must take effect immediately. For sensitive data, consider Cache-Control: private or no-store and configure CDNs/reverse proxies to honor these policies.

## 10. Isolating Events, Messages, and Queues

Events are often emitted after objects change. If payloads lack explicit tenant identity or consumers fail to check the tenant, data can cross boundaries even when the initial API enforced strict checks.

An event should have an explicit envelope:

~~~json
{
  "eventId": "evt-7f3a",
  "eventType": "order.updated",
  "tenantId": "tenant-A",
  "aggregateType": "order",
  "aggregateId": "order-123",
  "occurredAt": "2026-11-18T10:30:00Z",
  "schemaVersion": 2,
  "data": {
    "status": "SHIPPED"
  }
}
~~~

tenantId in the event is metadata produced by a trusted producer from a verified tenant context. Consumers must not treat the payload's tenant ID as a credential; they must authenticate the event source, validate the schema, and use the tenant ID to scope corresponding data processing.

### 10.1 Minimal Event Payloads

Do not serialize entire entities into events. Include only the data consumers genuinely need. Internal events can carry IDs and changed states; consumers fetch the object via a tenant-scoped repository if additional data is needed. External webhooks require dedicated DTOs rather than full internal payloads.

Never place password hashes, tokens, payment secrets, internal risk details, or unnecessary personal data into events. Event logs and dead-letter queues often persist for long periods and are accessible to many operators.

### 10.2 Consumers Must Reconstruct Tenant Context

When processing a message:

1. Authenticate the broker/source or message signature according to the architecture.
2. Validate the event schema, event ID, event type, and tenant ID.
3. Verify the producer/service is authorized to emit events for that tenant/resource type.
4. Create a fresh tenant context for the message; never reuse leftover context from a thread or previous message.
5. Perform data reads and writes with tenant scoping.
6. Check consumer/service permissions and allowed properties.
7. Record idempotency/deduplication keyed by tenant and event ID.
8. Clear the context from thread-local or execution context when the transaction ends.

If events can be replayed, consumers must handle duplicates safely. Never use a global eventId as a substitute for tenant validation; a unique key may be (tenant_id, event_id) depending on the model.

### 10.3 Queues and Partitions

Topics or queues can be partitioned by tenant to support ordering, quotas, and operations. However, a partition key is not an authorization mechanism: consumers must still verify tenant context. Shared queues require producer/consumer permission controls, subscription filters, dead-letter queues, and retention policies.

For high-volume tenants, consider fairness and per-tenant limits so one tenant cannot starve workers. Never allow clients to select arbitrary queues or routing keys to inject messages into another namespace.

### 10.4 Transactional Outbox

If an application writes to the database and publishes events separately, the database may commit without sending the event, or the event may be sent despite a transaction rollback. A transactional outbox stores events in the same transaction as business data; a publisher reads the outbox and dispatches to the broker.

Outbox rows need tenant ID, aggregate ID, event ID, and filtered payloads. Publishers and consumers must support retries/idempotency. When reading the outbox, always authorize by service and tenant; never let a publisher worker read the wrong namespace or send events to another tenant.

## 11. Background Jobs and Asynchronous Tasks

Jobs are often created during a request but executed later, after the request context has ended. If only an object ID is stored and the worker looks it up globally, the tenant boundary can be lost.

Job payloads should include:

- Server-verified tenant ID at creation time.
- Actor/service identity and business purpose.
- Object ID and operation type.
- Correlation ID, idempotency key, and schema version.
- Validated parameters, never arbitrary URLs or commands.

Workers must authenticate the job source, construct a fresh tenant context, and check that the tenant is still active and current permissions remain valid if required by business logic. Do not assume permissions at enqueue time remain valid when the job runs. For operations with side effects, use idempotency and verify object state before executing.

Never pass tenant context through ThreadLocal and forget to clear it when threads are reused by a pool. Use controlled context propagation; set context for the processing scope and always clean up in finally.

## 12. Files, Object Storage, and Exports

Tenant isolation must also apply to files and artifacts:

- Use separate buckets/containers or prefix namespaces containing a server-generated tenant ID.
- Never construct paths from arbitrary client-supplied tenant IDs.
- Verify object permissions before issuing signed URLs.
- Signed URLs must have short lifetimes, least privilege, and exact object and method scope; avoid logging full URLs or leaking them via referrers.
- Disallow swapping keys/paths to access another tenant's files.
- Scan for malware and process files inside workers carrying tenant context; temporary files must also be partitioned.
- Exports must contain only allowed properties; resulting files require ACLs, TTLs, encryption, and auditing.
- When a tenant is deleted or migrated, delete copies in caches, object storage, and backups per retention policies.

Filenames or unpredictable UUIDs are not authorization mechanisms. Every download still requires permission checks or securely issued capability URLs.

## 13. Search, Analytics, and Derived Data

Search indexes, vector databases, data warehouses, and dashboards are often built asynchronously from primary data. They can break tenant boundaries if documents omit tenant IDs or query filters are skipped.

Principles:

- Every derived document/record must retain tenant identity and necessary object ownership.
- Search queries must always attach a server-side tenant filter; never let clients dictate the sole filter.
- For vector search, tenant filters must be applied before or during the query as supported by the engine; do not merely filter results after returning internal matches to the application.
- Dashboards and aggregates must be computed within tenant scope; counts/facets can also disclose information.
- Exports/data pipelines require dedicated service permissions, tenant partitioning, and auditing.
- When deleting or moving objects, update search indexes, vector stores, analytics, and related caches.

If a data model is shared across multiple tenants, evaluate leaks via rankings, recommendations, autocomplete, and similar results as well. Even when final content is filtered, ordering or scores can reveal the presence of another tenant's data.

## 14. Transactions, Concurrency, and Tenant Changes

Tenant context must remain stable throughout a transaction. Never allow a request to change tenants after loading objects or opening a transaction. If an operation genuinely needs to interact across two tenants, design it as an explicit cross-tenant workflow with clear permissions, auditing, states, and error handling.

Invariants to protect:

- Child objects and parent objects belong to the same tenant.
- Owner/customer/project relationships do not point across tenants unless explicitly permitted.
- Caches/events/jobs carry the tenant ID matching the object.
- When transferring an object, update all relationships, permissions, indexes, and replicas in a recoverable workflow.
- Check permissions and write changes atomically inside transactions or use versioning/optimistic locking to prevent race conditions.

If tenant membership is revoked while a request is in flight, define the effective enforcement point: membership can be checked at request start or re-checked before sensitive actions. For long-running tasks, re-verify current permissions before critical side effects.

## 15. Testing Tenant Isolation

Tests require at least two independent tenants, each with its own users, objects, properties, cache entries, and events. Testing with only one tenant cannot prove the absence of cross-tenant leaks.

| Test Group | Scenario | Expected Result |
|---|---|---|
| Tenant selector | User A changes header/path to tenant B | Rejected without membership/grant |
| Object read | A uses B's object ID | Cannot read |
| Object write | A updates B's object | No data modified |
| List/search | A searches or aggregates while B has matching data | No rows/counts/facets from B |
| Relationship | Create order in A referencing customer in B | Database constraint rejects |
| Property | A reads internal fields or modifies tenantId/ownerId | Fields hidden or update rejected |
| Cache | A calls first, then B calls same URL/resource ID | B does not receive A's cache entry |
| Cache invalidation | Revoke permissions or delete A's object | Properly scoped cache entries invalidated |
| Event consumer | Emit tenant A event and process with tenant B consumer context | No cross-tenant processing |
| Queue replay | Replay job/event after membership revocation | Current permission policy enforced |
| File | B tries A's signed URL or object key | Rejected |
| RLS | Query under application database role with wrong/missing context | Cannot read or write out-of-tenant rows |
| Connection pool | Reuse connection after tenant A request for tenant B | No leftover A context |
| Bulk operation | Mix A and B IDs in one payload | Out-of-scope objects unchanged |
| Race condition | Membership or tenant state changes while job runs | Side effects obey permission checkpoint |

### 15.1 Negative Testing and Fuzzing

Test empty, null, malformed, nonexistent, and locked tenant IDs, duplicate headers, path encoding tricks, another tenant's IDs, and payloads with deeply nested tenant IDs. Inspect response bodies, statuses, response timing, counts, and logs to prevent side channels.

Automate tests for critical repositories/queries: every query under tenant A must return zero rows from B even with valid object IDs. Test constraints by attempting cross-tenant relationships. Test caches in both A-before-B and B-before-A orders to catch order-dependent bugs.

## 16. Monitoring and Auditing

Monitor:

- Requests with invalid tenant selectors or denied memberships.
- Object lookups failing due to tenant mismatches.
- Requests attempting to modify tenantId, ownerId, or cross-tenant relationships.
- Cache hits on unexpected tenant namespaces.
- Events/jobs with missing tenant context or object mismatches.
- Consumer retries, dead-letter queues, and schema errors per tenant.
- RLS policy violations, queries without tenant context, and anomalous database privileges.
- Exports, file downloads, or searches exceeding normal volume.

Audit events should record principal/service, tenant ID, object ID, action, policy decision, request/event/job ID, and timestamp. Avoid logging sensitive content or tokens. Use internal tenant IDs in access-controlled logs; avoid high-cardinality metric labels if they would overload the monitoring backend.

Alert when a principal probes multiple tenant selectors, a cache namespace experiences mismatches, a consumer processes events without tenant context, or a service reads out-of-scope tenant data. When a leak is detected, pause consumers, disable cache routes, lock integrations, or revoke credentials within the incident scope.

## 17. Common Design Mistakes

1. **Trusting client-supplied tenant ID:** users switch tenants via headers or body.
2. **Checking tenant only in controllers:** other services/repositories can skip context checks.
3. **Querying by standalone object ID:** an object ID does not prove permission or tenant ownership.
4. **Missing composite constraints:** child objects can reference another tenant's parent objects.
5. **Filtering records while forgetting counts/facets/exports:** aggregate data still leaks.
6. **Cache keys lacking tenant:** one tenant's response is served to another.
7. **Cache keys built from unverified headers:** attackers spoof namespaces.
8. **Serializing full entities or events:** internal properties leak externally.
9. **Consumers failing to construct tenant context:** messages execute under leftover or default contexts.
10. **Background jobs containing only object IDs:** tenant identity is lost once the request ends.
11. **Using connection pools without resetting tenant context:** later requests inherit previous contexts.
12. **Treating RLS as the sole defense:** owners, superusers, or unprotected tables can bypass it.
13. **Unrestricted signed URLs:** URLs are shared or live too long.
14. **Failing to update search/caches on tenant deletion or transfer:** stale data persists in replicas.

## 18. Isolation Design Workflow for an API Flow

For each endpoint or business flow:

1. Identify the principal and tenant selection method; verify memberships/delegated grants server-side.
2. Create an immutable tenant context and pass it through request/service/repository layers.
3. Identify tenant-owned objects, relationships, and properties; build a read/write matrix.
4. Design the schema with tenant keys, composite foreign keys, unique constraints, and proper indexes.
5. Enforce tenant filters across all queries, lists, searches, aggregations, exports, and bulk operations.
6. Use DTO/projection allowlists and domain policies; never serialize entities directly.
7. Partition cache keys/values and define invalidation rules when permissions/data change.
8. Design event/job envelopes with tenant identity; consumers construct fresh contexts and process idempotently.
9. Isolate files, search indexes, analytics, webhooks, and all data replicas.
10. Consider RLS as an extra database protection layer; test with the application role and connection pool.
11. Write cross-tenant tests covering reads, writes, properties, caches, events, queues, files, and RLS.
12. Establish auditing/monitoring and a response runbook when data crosses tenant boundaries.

## 19. Review Checklist

- [ ] Tenant context is created from an authenticated principal and verified membership/grant.
- [ ] Tenant IDs in headers, paths, or bodies are never trusted without server-side verification.
- [ ] Tenant context is immutable within requests/transactions and cleaned up on completion.
- [ ] Every object query, list, search, count, aggregation, export, and bulk operation is tenant-scoped.
- [ ] Schema includes tenant keys and constraints preventing cross-tenant relationships.
- [ ] Object and property permissions are checked separately within the right tenant.
- [ ] Request/response DTOs contain only allowed properties; server manages tenantId/ownerId.
- [ ] Cache keys/values are partitioned by tenant and never built from unverified selectors.
- [ ] Invalidation covers data, permissions, tenant transfers, and tenant deletions.
- [ ] Events/jobs carry tenant metadata produced by trusted producers; consumers build fresh contexts.
- [ ] Queues, dead-letter queues, webhooks, files, exports, search, and analytics preserve tenant boundaries.
- [ ] If RLS is used, it is tested with the real application role, transactions, and connection pool.
- [ ] Tests use at least two tenants, including negative tests and race conditions.
- [ ] Auditing/alerting suffices to detect cross-tenant access without logging secrets.

Tenant isolation is effective only when the same boundary is upheld across every replica and every data processing path. Trusted tenant contexts, tenant-scoped queries, database constraints, property policies, dedicated cache keys, and context-aware events/jobs form mutually reinforcing layers of defense. Cross-tenant testing must cover objects, properties, caches, events, files, and background tasks to catch leak paths that single-endpoint testing routinely misses.
