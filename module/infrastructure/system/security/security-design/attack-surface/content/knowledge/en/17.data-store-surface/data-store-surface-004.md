# Query endpoint

## Learning Objectives

After this lesson, you can:

- Identify query endpoints across APIs, databases, search services, GraphQL, and data querying interfaces.
- Describe request flows from clients through authentication, authorization, and query builders to data stores and responses.
- Distinguish application query endpoints from direct database endpoints and recognize risks when data stores are exposed to networks.
- Prevent SQL injection, NoSQL injection, and query manipulation via parameterized queries, schema validation, and allowlists.
- Enforce object-, row-, tenant-, and field-level authorization before returning results.
- Limit filters, sorting, pagination, query depth, execution time, concurrency, and response sizes.
- Protect GraphQL, search DSLs, stored procedures, ORMs, and administrative endpoints.
- Design logging, monitoring, caching, and controlled query endpoint testing within approved scope.

## 1. What is a query endpoint?

A **query endpoint** is an interface that receives query requests to search, read, filter, aggregate, or retrieve data from a data store or data service. Endpoints can be HTTP APIs, GraphQL resolvers, search APIs, database listeners, RPC methods, or administrative interfaces.

Examples:

- An API returning a list of orders by status and date range.
- A GraphQL endpoint letting clients select fields and relationships to read.
- A search endpoint accepting keywords, filters, and sorting to find documents.
- A database endpoint accepting direct SQL or NoSQL connections.
- An internal query service supplying data to dashboards and reports.

Query endpoints are a key part of the data-store attack surface because they govern who can query which data, with what structure, and at what cost. An endpoint can authenticate callers yet remain vulnerable if it lacks object-level authorization, permits arbitrary queries, or returns overly broad data.

### 1.1. Two Endpoint Categories to Distinguish

An **application query endpoint** receives requests from clients or services, then the application authenticates, checks permissions, and constructs queries to the database/search engine. Example: `GET /v1/orders?status=pending`.

A **data-store endpoint** is the listener or API of the database/search engine itself, such as SQL ports, MongoDB protocol, Redis, Elasticsearch/OpenSearch, or equivalent services. If this endpoint is directly reachable from untrusted networks, it must be protected as a privileged control/data service.

Do not let public clients connect directly to a database merely because the application needs to query data. Typically, the application service is the layer enforcing business authorization and access controls.

### 1.2. Impact When Query Endpoints Are Insecure

- Reading another user's or tenant's data.
- Bulk extraction of personal data or secrets.
- Altering query logic to bypass filter conditions.
- SQL injection or NoSQL injection.
- Enumeration of accounts, resources, or schemas.
- Exhausting CPU, memory, connection pools, or I/O.
- Exposing metadata, database structures, and operational details.
- Causing cache leaks or inconsistent results across principals.

## 2. Query flow and trust boundaries

A typical query endpoint follows this flow:

~~~text
Client / Calling service
          |
          v
   API gateway / ingress
          |
          v
 Authentication + rate limit
          |
          v
 Authorization + tenant context
          |
          v
 Schema validation / query policy
          |
          v
 Parameterized query / ORM / resolver
          |
          v
 Database / Search service
          |
          v
 Result filtering + response DTO
          |
          v
        Client
~~~

Each step is a control boundary. If authorization happens after an overly broad query executes, data may already enter logs, caches, or intermediate memory. If tenant filters are added only in the frontend, clients can bypass them.

### 2.1. Trust Boundaries to Identify

- Calling clients or services.
- API gateways and reverse proxies.
- Authentication providers and token validation.
- Tenant resolvers and authorization layers.
- Query builders, ORMs, or GraphQL resolvers.
- Database/search clusters.
- Caches, replicas, reporting warehouses, and data lakes.
- Response serializers, logs, traces, and analytics.

### 2.2. Threat Modeling Questions

- Who can call the endpoint and from which networks?
- Does the endpoint read or modify data?
- Which objects is a principal permitted to query?
- Is tenant context derived from a token, session, or request field?
- Can clients choose fields, filters, sorts, joins, or query expressions?
- Can queries run long or return millions of records?
- Is there a shared cache across multiple users or tenants?
- Do database credentials hold broader privileges than needed?
- Do results contain sensitive data or internal metadata?

## 3. Inventorying query endpoints and data stores

Inventory public, internal, and administrative endpoints alike. Rarely used or dashboard-only endpoints may still be reachable and become data extraction paths.

### 3.1. Endpoint Categories

| Category | Examples | Risks to Evaluate |
|---|---|---|
| REST query APIs | List, detail, search, export | BOLA, mass data exposure, injection |
| GraphQL | Queries, resolvers, nested relations | Depth/cost abuse, field authorization |
| Search services | Search DSL, filters, aggregations | Query DSL injection, data scope bypass |
| Database listeners | SQL/NoSQL protocols | Direct access, weak authentication, excessive privilege |
| Reporting/analytics | Dashboards, query builders | Arbitrary queries, sensitive aggregated data |
| Internal RPC | gRPC query methods | Service identity and authorization |
| Admin endpoints | Consoles, query editors, diagnostics | Administrative privileges and schema exposure |
| Metadata endpoints | Schema, explain, health, metrics | Exposing data store structure and state |

### 3.2. Minimum Inventory

For each endpoint, record:

- Method, path, protocol, and listener/port.
- Owner, service, environment, and target data store.
- Public/internal/admin exposure.
- Authentication and authorization mechanisms.
- Principals, tenants, and data classification.
- Query language, ORM, driver, and version.
- Filter, sort, field selection, and pagination policies.
- Timeouts, quotas, concurrency, and response size limits.
- Cache behavior and logging policy.
- Network paths, database credentials, and effective privileges.

### 3.3. Do Not Overlook Auxiliary Endpoints

Export, autocomplete, lookup, count, report, debug, explain, and schema introspection endpoints can return more data or metadata than main endpoints. Also inventory endpoints enabled by feature flags, plugins, or environments.

## 4. Authentication and authorization for queries

Authentication establishes who the caller is. Authorization determines what data the caller can read and which actions they can perform. Query endpoints need both.

### 4.1. Object-Level Authorization

A user may call a valid endpoint yet swap IDs to read another user's object. Check permissions on each object or query objects within the principal's authorized scope.

Do not treat hard-to-guess IDs, UUIDs, or database keys as authorization mechanisms. Both detail and list endpoints require appropriate policies.

### 4.2. Tenant Isolation

In multi-tenant systems, tenant context should come from verified identity or trusted server-side context. Never treat a `tenant_id` in query parameters as authoritative.

- Constrain queries to the verified tenant.
- Ensure relations and joins do not cross tenant boundaries.
- Enforce scoping across list, detail, count, export, and search endpoints.
- Verify cache keys include tenant/principal where required.
- Use database row-level security where appropriate, without dropping application-layer authorization.

### 4.3. Row-Level and Field-Level Authorization

Permission to read a table or object does not imply viewing every row or every field. For example, a support agent may view order status without viewing payment details or private notes.

Use response DTOs or projections tailored by role/use case. Do not query all sensitive fields and rely on the frontend to hide them.

### 4.4. Authorization on Relations

When queries include nested relations, joins, or includes, verify permissions on each related resource. Permission to read a customer does not automatically grant permission to read every invoice, payment method, or support note attached to that customer.

## 5. Query construction and SQL injection

SQL injection occurs when untrusted input is interpreted as part of SQL syntax. The common cause is concatenating input strings into queries.

### 5.1. Parameterized Queries

Use parameter binding to separate data from SQL structure:

~~~python
# Illustrative example: parameters are bound separately from the SQL statement.
cursor.execute(
    "SELECT id, status FROM orders WHERE customer_id = %s AND status = %s",
    (customer_id, status)
)
~~~

Placeholder and binding syntax depend on the driver/database. Use the library's official parameterized query API. Never write custom string escaping and treat it as equivalent.

### 5.2. Identifiers and Sort Directions

Parameter binding typically applies to values, not automatically to table names, column names, or keywords. If clients can select a sort field, use an allowlist:

~~~python
allowed_sort = {
    "created": "created_at",
    "total": "total_amount",
    "status": "status"
}
sort_column = allowed_sort.get(requested_sort, "created_at")
direction = "DESC" if requested_direction == "desc" else "ASC"

query = (
    "SELECT id, status FROM orders "
    "WHERE customer_id = %s "
    f"ORDER BY {sort_column} {direction}"
)
cursor.execute(query, (customer_id,))
~~~

In this example, identifiers and directions are chosen solely from server-side fixed values; values remain bound. Never interpolate identifiers directly from requests.

### 5.3. ORMs Do Not Automatically Eliminate Injection

ORMs generally parameterize queries when used properly, but can still expose dangerous raw queries, string interpolation, dynamic filters, or expression builders.

Review:

- Raw SQL and native queries.
- Query fragments built from input.
- Dynamic table/column names.
- ORM methods accepting expressions or strings.
- Stored procedures called with safe parameters.
- Migration and reporting queries taking runtime inputs.

### 5.4. Stored Procedures

Stored procedures are not inherently safe. If a procedure constructs dynamic SQL from inputs, injection can still occur. Check parameter binding, dynamic SQL, execute permissions, and the privileges of the database principal running the procedure.

## 6. NoSQL and query operator injection

NoSQL databases typically use documents or query objects rather than SQL strings. Risks arise when applications accept client-supplied query structures directly or let clients control operators.

### 6.1. Do Not Pass Raw Query Objects From Clients

Never accept an arbitrary object and pass it straight to the database driver as a filter. Clients could supply operators, nested conditions, or expressions outside the API contract.

Instead, define a simple request schema, validate types, and construct the query object from permitted fields.

### 6.2. Operator and Field Allowlists

- Allow filtering only on published fields.
- Validate data types against a schema.
- Do not let clients choose arbitrary operators.
- Bound nested objects and arrays.
- Separate search values from query expressions.
- Never let input determine collection or database names without an allowlist.

### 6.3. Regex and Expensive Expressions

Regex filters or complex patterns can consume heavy CPU. Limit pattern length, operators, timeouts, and record counts; consider full-text indexes instead of arbitrary regex.

### 6.4. Type Confusion

When a field is expected to be a string, a client sending an object or array can alter query builder semantics. Strictly validate types server-side and reject non-conforming inputs.

## 7. GraphQL query endpoints

GraphQL lets clients pick fields and relations inside queries. This flexibility requires schema, authorization, and cost policies.

### 7.1. Field-Level Authorization

Every resolver or data access layer must check appropriate permissions. Hiding a field in a UI or omitting it from one client is not authorization.

### 7.2. Query Depth and Complexity

Deeply nested queries or wide branching can generate massive backend queries. Use:

- Depth limits.
- Complexity/cost analysis.
- Field resolver budgets.
- Maximum aliases and operation counts.
- Timeouts and concurrency limits.
- DataLoader/batching with caches properly scoped to principal and tenant.

### 7.3. Batching and Alias Abuse

A single request can contain multiple operations or aliases to run many queries in one call. Rate limiting strictly by HTTP request count may not reflect actual cost. Cap operations, aliases, and total query cost.

### 7.4. Introspection and Schema Exposure

Introspection can help development and tooling. For production, decide whether to enable or disable it based on threat model and need. Even with introspection disabled, authorization must still protect fields and resolvers; hiding a schema does not protect data.

### 7.5. Persisted Queries

Persisted/allowlisted queries can restrict the set of operations clients may send. Control who can register queries, versioning, and caching. Never treat persisted queries as a substitute for authorization or rate limiting.

## 8. Search endpoints and query DSLs

Search engines often provide expressive DSLs with filters, aggregations, scripts, sorting, and nested queries. Allowing clients to submit arbitrary DSL turns the endpoint into an overly broad query interface.

### 8.1. Search Request Model

Design search APIs with explicit fields:

- Query text with length limits.
- Filters limited to permitted fields.
- Sorting via allowlist.
- Bounded page sizes and cursors.
- Predefined aggregations.
- Server-injected tenant/user scopes.

Do not accept full DSLs from clients unless building a dedicated query product with its own sandbox, authorization, and quotas.

### 8.2. Document-Level Security

Search indexes may store documents from multiple tenants or classification levels. Frontend tenant filtering is insufficient. Apply document-level/field-level security or server-side filters and verify all aggregations.

Aggregations can reveal counts or attributes of data groups even when individual documents are hidden.

### 8.3. Scripts and Plugins

Disable or restrict unnecessary scripting, runtime fields, and plugins. If scripts are supported, enforce allowlists, sandboxing, and resource budgets. Never turn arbitrary input into scripts or expressions.

## 9. Filtering, sorting, field selection, and pagination

Seemingly simple query parameters can introduce risks without clear contracts and limits.

### 9.1. Filtering

- Publish allowed fields and operators.
- Validate types, formats, ranges, and filter counts.
- Limit complexity of AND/OR conditions.
- Never allow filters to bypass tenant/ownership scope.
- Handle null and empty values consistently.

### 9.2. Sorting

Use allowlists for fields and directions. Never interpolate column names or expressions directly from requests. Limit the number of sort keys and ensure supporting indexes exist to prevent expensive queries.

### 9.3. Field Selection

If an API lets clients choose fields, enforce an allowlist by role and use case. Prevent access to internal properties or sensitive fields simply by guessing names.

### 9.4. Offset Pagination

Large offsets can be expensive because the database must skip many records. Enforce a maximum page size and offset cap. For large datasets, consider cursor pagination.

### 9.5. Cursor Pagination

Generate cursors server-side and bind them to sort/filter, tenant, and principal as appropriate. Use opaque tokens or signatures to detect tampering. Cursors do not replace authorization; each request must still check current permissions.

## 10. Query cost and denial of service

Query endpoints can be abused to exhaust database CPU, memory, connections, disk I/O, or capacity.

### 10.1. Load Sources

- Full table scans or missing indexes.
- Multi-table joins and large nested relations.
- Complex regex/patterns.
- Aggregations over large datasets.
- Excessive query depth or aliases.
- Sorting on unindexed fields.
- Unbounded page sizes and exports.
- Concurrent requests and retry storms.
- Overly long or missing query timeouts.

### 10.2. Multi-Layer Limits

- Rate limits per principal, tenant, endpoint, and cost.
- Query/statement timeouts.
- Connection pool and concurrency limits.
- Maximum page size, row count, and response bytes.
- GraphQL depth/complexity.
- Search timeouts and aggregation budgets.
- Export job quotas and runtime limits.
- Circuit breakers and retry budgets.

Request-count rate limiting alone may be insufficient when query costs vary dramatically. Consider cost-based quotas and per-operation limits.

### 10.3. Database-Side Controls

Use statement timeouts, resource groups, workload management, or database equivalents. Separate transactional workloads from heavy reporting; use read replicas or analytics stores when appropriate.

### 10.4. Explain Plans and Query Governance

Query plans help identify full scans, costly joins, and missing indexes. Do not expose explain endpoints publicly if they reveal schemas or create load. Use appropriate environments and administrative privileges to analyze query plans.

## 11. Database endpoints and network exposure

A query API can be secure at the application layer while the database listener remains directly open to untrusted networks. Review both application endpoints and data stores.

### 11.1. Private-by-Default

- Databases, caches, and search clusters should not have public listeners without approved justification.
- Use private subnets, private endpoints, or controlled network peering.
- Restrict sources via security groups, firewalls, workload identities, or private networks.
- Never open database ports to `0.0.0.0/0` or `::/0`.
- Protect management ports, admin consoles, and metrics endpoints.

### 11.2. Database Authentication

Use per-workload credentials, TLS, and least privilege. Never use shared administrative accounts for applications. Prefer short-lived credentials or identity integrations when supported by the database/provider.

### 11.3. Direct Access and Bypass

Check developer tools, BI connectors, debug endpoints, bastions, VPNs, public IPs, and alternate ports. An endpoint private by design may still be reachable via a side path.

### 11.4. Database Authorization

Application authorization and database authorization should work together. Database principals should hold privileges only on required schemas/tables/operations. Row-level security adds another layer of protection, provided context cannot be spoofed and connection pools do not leak tenant context across requests.

## 12. ORMs, views, stored procedures, and row-level security

### 12.1. ORMs

ORMs abstract querying but do not replace understanding SQL, privileges, and cost. Review raw queries, lazy loading, N+1 queries, dynamic filters, and relation serialization.

### 12.2. Database Views

Views can restrict fields or provide reporting abstractions. However, underlying table privileges, definer/invoker semantics, and view security must be verified per database engine.

### 12.3. Stored Procedures

Stored procedures can encapsulate business logic and limit operations, yet dynamic SQL inside them remains vulnerable to injection. Execute permissions should not bundle broad administrative rights unnecessarily.

### 12.4. Row-Level Security

RLS can enforce row conditions inside the database. Verify how context is set, who can change context, owner/bypass privileges, and connection pool behavior. Test cases where context is missing, stale, or reused from a prior request.

## 13. Caches, replicas, and consistency

Query results may be cached at the application, API gateway, CDN, search cache, or database cache.

### 13.1. Cache Keys

Cache keys must reflect all factors affecting the output, such as tenant, principal, role, filter, sort, locale, and schema version where needed. Never share a cache for private responses unless isolation is provable.

### 13.2. Authorization Before Cache

Verify permissions before returning cached results. Never let a cache hit bypass authorization or serve another principal's data. Provide invalidation mechanisms when permissions are revoked.

### 13.3. Read Replicas and Stale Data

Replicas can lag behind primary writes. Never use stale data to make current authorization or entitlement decisions if that opens an unauthorized access window. For sensitive queries, define consistency requirements and authoritative sources.

### 13.4. Cache Poisoning and Query Variation

If a cache ignores query parameters or headers that alter results, an attacker can cause incorrect responses to be cached and served to others. Define cache variations, canonicalization, and relevant `Vary` headers explicitly.

## 14. Error handling and metadata exposure

Query errors can expose database structure, query fragments, indexes, tables, collections, drivers, and versions.

### 14.1. Information Not to Return to Clients

- SQL statements or raw query DSLs.
- Stack traces and exception classes.
- Database hostnames, IPs, and ports.
- Internal schemas, tables, collections, or indexes.
- Connection strings and credentials.
- Query plans and internal paths.
- Data from rows the caller is unauthorized to view.

### 14.2. Error Contracts

Return stable error codes and appropriate client messages. You may provide a correlation ID for support log lookup. Never reflect raw input in error messages if frontends might render it in an unsafe context.

Distinguish validation, authentication, authorization, rate limit, and server failures without revealing resource existence when policy requires concealment.

### 14.3. Enumeration

Differences in response body, status, or timing can reveal whether a user, order, email, or record exists. Assess sensitive lookup and search endpoints; apply consistent response policies where appropriate.

## 15. Logging, monitoring, and auditing

### 15.1. Events to Record

- Endpoint, method, operation name, and correlation ID.
- Principal, tenant, and authorization outcome.
- Query template/operation ID instead of raw queries containing sensitive data.
- Redacted filter/sort metadata.
- Row count, response size, and execution duration.
- Timeouts, cancellations, error categories, and rate limit events.
- Database role, target service, and query cost bucket.
- Schema, policy, index, or endpoint exposure changes.

Never log passwords, tokens, full query parameters containing PII, or complete query results. If queries must be stored for investigation, design redaction and access controls upfront.

### 15.2. Signals That Should Alert

- A principal reads record volumes above baseline.
- Sequential IDs or multiple tenants queried rapidly.
- Sudden spikes in query duration, timeouts, or database CPU.
- Increased filter counts, aliases, aggregations, or query depth.
- Unusual spikes in authorization denials.
- Query endpoints called from unexpected networks or services.
- Database listeners or admin endpoints becoming public.
- Cache hits returning cross-tenant data.
- Repeated syntax errors or anomalous query operators.

### 15.3. Incident Response

1. Identify the endpoint, principal, tenant, data store, and time window.
2. Preserve redacted audit events, query templates/operation IDs, timings, and row counts.
3. Restrict or disable the abused endpoint/query operation.
4. Revoke credentials or sessions if compromise is indicated.
5. Identify potentially accessed records/fields/tenants.
6. Check caches, replicas, exports, and downstream consumers.
7. Fix authorization, query builders, network exposure, or resource limits.
8. Rotate database credentials if potentially exposed.
9. Retest and verify no bypass paths remain.
10. Update the inventory and detection rules.

## 16. Scoped testing of query endpoints

Testing must clearly define endpoints, data stores, roles, tenants, environments, test data, and load limits. Never run heavy queries, large extractions, or fuzzing on production outside an approved plan.

| Category | Cases to Verify | Expected Outcome |
|---|---|---|
| Authentication | Requests with missing/invalid credentials | Rejected |
| Object authorization | Swapping IDs to out-of-scope objects | Cannot read object |
| Tenant isolation | Changing tenant/filters or nested relations | No cross-tenant access |
| Field authorization | Requesting sensitive fields | Fields omitted or rejected |
| SQL construction | Input with special characters | Bound as value, structure unchanged |
| Dynamic identifiers | Sort/table/column outside allowlist | Rejected or safe fallback |
| NoSQL queries | Out-of-schema objects/operators | Rejected |
| GraphQL | Depth, alias, batching above limits | Restricted per cost policy |
| Search DSL | Disallowed scripts/aggregations/filters | Blocked |
| Pagination | Unusual page sizes/offsets/cursors | Capped and validated |
| Resource limits | Slow queries or large responses | Timeouts/quotas trigger |
| Database network | Listener access from out-of-scope networks | Blocked |
| Cache | Shared queries across tenants/principals | No data leakage |
| Error handling | Query errors or non-existent objects | No schema/stack trace leaked |
| Logging | Queries with PII/tokens | Redacted |
| Rate limits | Repeated requests or high concurrency | Throttled |
| Replicas | Stale data affecting authorization | Permissions verified against proper context |

### 16.1. Post-Change Testing

Re-evaluate when:

- Adding endpoints, fields, filters, or operations.
- Changing ORMs, drivers, query builders, or database versions.
- Adding GraphQL resolvers, search DSLs, or aggregations.
- Changing tenant/role/row-level policies.
- Changing pagination, caching, or replica routing.
- Changing database network exposure, credentials, or TLS.
- Changing timeouts, quotas, connection pools, or concurrency.
- Adding exports, reports, or admin query interfaces.

Link each finding to its endpoint, operation, principal, tenant, data store, policy, evidence, and retest result.

## 17. Example: multi-tenant order list query

A SaaS application provides an endpoint to search orders by status, creation date, and sort order. Each tenant may view only its own orders.

### 17.1. Risky Design

- Client supplies `tenant_id`, filters, and sort expression.
- Server concatenates values into a SQL string.
- Endpoint returns all fields of the ORM entity.
- Unlimited page size.
- Cache key based solely on URL without tenant/principal.
- Database credential holds read rights across all schemas.
- Error responses return raw SQL and stack traces.

These flaws can combine into SQL injection, cross-tenant data exposure, and query denial of service.

### 17.2. Safer Design

- Authenticate principal and derive tenant from identity context.
- Verify role and order read permissions.
- Accept only status/date filters per published schema.
- Use parameterized queries for all values.
- Choose sort fields from a server-side allowlist.
- Enforce tenant predicates server-side or via tested RLS.
- Project only allowed fields into response DTOs.
- Cap page size, query timeout, and response bytes.
- Include tenant/principal in cache keys or disable caching for private data.
- Restrict database role to reading only needed tables/schemas.
- Return stable error codes with redacted internal logs.

### 17.3. Query Flow

~~~text
Authenticated request
        |
        v
Resolve principal + tenant
        |
        v
Authorize order access
        |
        v
Validate filters and sort allowlist
        |
        v
Build parameterized query
        |
        v
Apply tenant/row scope
        |
        v
Execute with timeout + page limit
        |
        v
Project allowed response fields
        |
        v
Return JSON with safe cache policy
~~~

### 17.4. Layered Controls

| Layer | Control |
|---|---|
| Identity | Verified principal and tenant |
| API | Schema, filter, and sort allowlists |
| Authorization | Object/tenant/field-level policies |
| Query | Parameter binding and query templates |
| Database | Least privilege, RLS, and statement timeouts |
| Performance | Pagination, quotas, and concurrency |
| Cache | Isolation by tenant/principal |
| Operations | Redacted logs, alerts, and audits |

## 18. Common mistakes

- **Believing login is enough:** authenticated callers can still access out-of-scope objects.
- **Trusting tenant IDs from requests:** clients can tamper with context unless verified server-side.
- **Concatenating SQL strings:** inputs can become syntax.
- **Assuming ORMs handle everything:** raw queries and dynamic expressions can still be unsafe.
- **Accepting raw NoSQL filter objects:** clients can manipulate operators.
- **Rate limiting only by HTTP request:** a single GraphQL or search query can be extremely costly.
- **Allowing arbitrary sorts/filters:** identifiers and expressions can cause injection or heavy queries.
- **Unbounded pagination:** endpoints can become data extraction tools.
- **Hiding fields in the frontend:** data has already crossed the network.
- **Filtering tenants only on list endpoints:** detail, count, export, and nested relations may be missed.
- **Using shared caches:** one tenant's results can be served to another tenant.
- **Exposing database listeners:** bypasses application authorization layers.
- **Returning raw database errors:** leaks schemas, queries, and infrastructure details.
- **Not monitoring query costs:** abuse can exhaust connection pools and databases.
- **Treating RLS as replacing every layer:** wrong context or bypass privileges can nullify policies.

## 19. Query endpoint review checklist

- [ ] Application query endpoints and data-store listeners inventoried separately.
- [ ] Endpoints have owners, purposes, data classifications, and network scopes.
- [ ] Authentication and authorization enforced on the server.
- [ ] Object-, row-, tenant-, and field-level authorization applied.
- [ ] Tenant context derived from verified sources, never trusted from request fields.
- [ ] SQL values use parameterized queries.
- [ ] Dynamic identifiers, sorts, and query operators use allowlists.
- [ ] ORM raw queries and stored procedures reviewed.
- [ ] NoSQL filters do not accept arbitrary client query objects.
- [ ] GraphQL enforces depth, complexity, alias, batching, and timeout limits.
- [ ] Search DSLs restrict fields, aggregations, scripts, and tenant scope.
- [ ] Filters, sorts, field selection, and pagination have explicit schemas/limits.
- [ ] Cursors are generated/verified server-side and bound to required context.
- [ ] Query timeouts, rates, concurrency, row counts, and response sizes are bounded.
- [ ] Database listeners/admin endpoints are not public without approval.
- [ ] Database credentials are dedicated, use TLS, and follow least privilege.
- [ ] RLS/views/procedures tested with connection pools and role semantics.
- [ ] Cache keys and authorization prevent cross-principal/cross-tenant leaks.
- [ ] Error responses do not leak raw queries, schemas, stack traces, or credentials.
- [ ] Logs/traces redact PII, tokens, and sensitive query parameters.
- [ ] Alerts configured for query spikes, enumeration, timeouts, and authorization denials.
- [ ] Testing conducted within approved scope and after changes.

## Conclusion

Query endpoints form the boundary between callers and data stored in databases or search services. Protecting these endpoints requires caller authentication, object/row/tenant/field-level authorization, safe query construction, and execution cost limits. Parameterized queries do not replace identifier allowlists; ORMs do not eliminate all injection; GraphQL and search APIs require cost controls; and database listeners require network isolation and least privilege. When endpoint inventories, query policies, caching, logging, and testing are managed together, organizations can reduce injection, data exposure, and denial of service across the data-store surface.
