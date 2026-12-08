# Tenant scoped queries: querying data within the right tenant scope

In the **Tenant Isolation** chapter, a tenant scoped query is a query bound to a server-verified tenant scope. That constraint must exist on every read, write, and data relationship path belonging to a tenant; not merely on list screens or one main endpoint.

In the business logic protection module, missing tenant scope can expose another organization's requests, allow approving the wrong object, attach a cross-tenant supplier, or execute a duplicate operation on data outside the authorized scope. Parameterized queries can still suffer from this flaw if the business partitioning condition is missing.

This lesson uses a multi-organization purchase request system. Examples assume business data is stored in shared tables with `tenant_id`; for separated schema or database models, the scope verification principle still applies at the storage selection point.

After this lesson, you will be able to:

- Obtain the tenant from a verified context instead of trusting a client-declared ID.
- Write read, write, join, and aggregation queries that always preserve the tenant condition.
- Protect cross-table relationships with same-tenant keys and constraints.
- Design repositories, transactions, and workers so they do not fall back to global queries.
- Test for leaks across lists, counts, bulk operations, caches, and reports.

## 1. Prepared statements do not automatically create tenant isolation

The following query may be safe against SQL syntax injection into the ID yet still violate scope:

```sql
SELECT id, state, amount, currency
FROM purchase_request
WHERE id = :request_id;
```

If a caller knows the ID of a request belonging to another tenant, the query can still return that record. Hard-to-guess IDs reduce guessability; they do not prove the caller has permission to read.

In a typical business endpoint, the query must be constrained:

```sql
SELECT id, state, amount, currency
FROM purchase_request
WHERE tenant_id = :authorized_tenant_id
  AND id = :request_id;
```

`authorized_tenant_id` must be a server-verified scope. If it is merely copied from the request body or an arbitrary header, the SQL condition can still allow the caller to pick another tenant.

Tenant isolation and SQL injection prevention solve two different problems. A system needs both parameter binding and data scope control.

## 2. Resolving the tenant from a trusted context

A user can belong to multiple tenants. Selecting a working tenant is a legitimate client intent, but the server must verify permission to use that tenant for the current request.

A typical flow:

```mermaid
flowchart TD
    A["Authenticate principal"] --> B["Read tenant selection per API contract"]
    B --> C["Verify membership and relevant status"]
    C --> D["Create tenant context for request"]
    D --> E["Check action permissions and object scope"]
    E --> F["Repository receives mandatory tenant scope"]
    F --> G["SQL always binds tenant and relationships"]
```

The selection source can be a route, hostname, header, or session info by design. Whichever is chosen, handle it consistently and do not let multiple layers interpret conflicting sources in different orders.

For example, user U has memberships in T1 and T2. In a request verified for scope T1, the system does not merge permissions from both tenants to access both. Switching to T2 must go through the corresponding selection and verification mechanism.

Key principles:

- Do not take the tenant from a field on the object the client wants to modify.
- Do not treat a `tenantId` string in the body as proof of membership.
- If a token contains tenant or membership info, verify it per the token contract and system freshness requirements; old claims may not reflect recent revocations.
- Missing tenant context on a required path must result in an appropriate error, not become “no filter.”
- Fix the tenant scope of a business transaction; do not silently switch tenants between statements.

## 3. Invariants to preserve across queries

For a request scoped to tenant T, the example model requires:

```text
every returned business record belongs to T
every modified or deleted record belongs to T
every newly created record carries the server-determined tenant T
every joined or assigned tenant-owned relationship is compatible with T
```

These invariants also apply to indirect data: notes, attachments, approval slips, reservations, and related outbox records.

Tenant scope is a necessary condition, not the entirety of object-level permissions. Within T1, an employee may still only be allowed to view department A or approve below a limit. Do not omit those checks just because `tenant_id` matches.

Conversely, an `APPROVER` role must not be used to cross tenants. Roles must be evaluated within the scope where they were granted, not as a global flag taken from any membership of the user.

## 4. Applying tenant conditions to detail reads, lists, and counts

Detail reads must pair tenant with ID. Lists also require tenant even when the client sends no filters:

```sql
SELECT id, state, amount, currency, created_at
FROM purchase_request
WHERE tenant_id = :authorized_tenant_id
  AND state = :requested_state
ORDER BY created_at DESC, id DESC;
```

Counts must use the same scope:

```sql
SELECT COUNT(*)
FROM purchase_request
WHERE tenant_id = :authorized_tenant_id
  AND state = :requested_state;
```

If the list is filtered properly but `totalCount` counts the whole table, the response still leaks another tenant's data. Appropriate object or department permission conditions must also be applied to both the list and the count.

Be especially careful with `OR`. The following query is wrong due to operator precedence:

```sql
-- Wrong: the priority branch is not constrained by tenant as intended.
SELECT id
FROM purchase_request
WHERE tenant_id = :authorized_tenant_id
  AND state = 'PENDING_APPROVAL'
   OR priority = 'HIGH';
```

Expressing the intent properly:

```sql
SELECT id
FROM purchase_request
WHERE tenant_id = :authorized_tenant_id
  AND (state = 'PENDING_APPROVAL' OR priority = 'HIGH');
```

The query builder must place the tenant condition in a mandatory outer layer wrapping client-proposed filters. Do not put it into an optional condition list that can be skipped when input is empty.

## 5. Joining the right tenant and parent–child relationships

Reading a request and supplier must verify a compatible relationship:

```sql
SELECT pr.id, pr.state, s.name AS supplier_name
FROM purchase_request pr
JOIN supplier s
  ON s.tenant_id = pr.tenant_id
 AND s.id = pr.supplier_id
WHERE pr.tenant_id = :authorized_tenant_id
  AND pr.id = :request_id;
```

Filtering only `pr.tenant_id` while joining supplier by ID without protecting the tenant relationship can leak related data or mask previously written mislinked data.

For notes or approval slips:

```sql
SELECT pr.id, an.id AS note_id, an.body
FROM purchase_request pr
LEFT JOIN approval_note an
  ON an.tenant_id = pr.tenant_id
 AND an.purchase_request_id = pr.id
WHERE pr.tenant_id = :authorized_tenant_id
  AND pr.id = :request_id;
```

The tenant join condition sits in `ON`, matching the goal of preserving requests without notes. Putting a mandatory condition on the child table in `WHERE` can alter the meaning of an outer join; design according to the desired business outcome.

A nested endpoint such as:

```http
GET /purchase-requests/pr-123/attachments/at-7
```

must verify that `at-7` belongs to `pr-123` within the same tenant, not merely verify individually that both IDs are readable. The parent–child relationship is part of the authorized object.

## 6. Database keys and constraints protecting same-tenant relationships

A key model can use the `(tenant_id, id)` pair:

```sql
CREATE TABLE supplier (
    tenant_id VARCHAR(36) NOT NULL,
    id VARCHAR(36) NOT NULL,
    name VARCHAR(200) NOT NULL,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE purchase_request (
    tenant_id VARCHAR(36) NOT NULL,
    id VARCHAR(36) NOT NULL,
    supplier_id VARCHAR(36),
    state VARCHAR(40) NOT NULL,
    version BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, supplier_id)
        REFERENCES supplier (tenant_id, id)
);
```

This DDL only illustrates relationships; real applications require additional fields and business constraints. If supplier is allowed to be blank on drafts, check completeness at the submission step.

Composite foreign keys prevent a request in T1 from attaching a supplier that only exists in T2. If a globally unique ID is chosen as the primary key, appropriate unique keys and composite foreign keys can still be added to protect tenant relationships.

Database constraints do not replace scoped queries. A valid foreign key does not prevent a table-wide `SELECT` from returning wrong-tenant data. Conversely, correct read conditions do not protect every write path if the database allows storing cross-tenant relationships.

For tenant-owned data, `tenant_id` generally must be required by the model. Do not use null values as an implicit backdoor to turn private records into shared data.

## 7. Java illustration: repository requiring explicit tenant scope

The following example uses JDBC and Java 16+ records. IDs are strings per the illustrative schema. `TenantScope` must be created by the security layer after verifying the principal and scope; the record itself is not proof of authentication.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;

record TenantScope(String tenantId, String principalId) {
    TenantScope {
        requireText(tenantId);
        requireText(principalId);
    }

    private static void requireText(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Verified scope is required");
        }
    }
}

record PurchaseRequestView(String id, String state, long version) {
}

final class PurchaseRequestRepository {
    private static final String FIND_BY_ID = """
            SELECT id, state, version
            FROM purchase_request
            WHERE tenant_id = ? AND id = ?
            """;

    Optional<PurchaseRequestView> findById(
            Connection connection,
            TenantScope scope,
            String requestId) throws SQLException {
        Objects.requireNonNull(connection);
        Objects.requireNonNull(scope);
        Objects.requireNonNull(requestId);

        try (PreparedStatement statement =
                connection.prepareStatement(FIND_BY_ID)) {
            statement.setString(1, scope.tenantId());
            statement.setString(2, requestId);

            try (ResultSet rows = statement.executeQuery()) {
                if (!rows.next()) {
                    return Optional.empty();
                }
                return Optional.of(new PurchaseRequestView(
                        rows.getString("id"),
                        rows.getString("state"),
                        rows.getLong("version")));
            }
        }
    }
}
```

The repository does not provide a business overload that omits the tenant when scope is missing. `Connection` is passed from an appropriate transaction boundary, avoiding situations where each step accidentally reads or writes in a different context.

If no record is found in scope, the endpoint can return not found per contract. Do not retry with `WHERE id = ?` “just to be sure,” because that fallback drops the tenant constraint. Reporting `403` or `404` must follow resource existence disclosure policy and does not require an unauthorized global query.

The example only protects tenant scope and returns a small projection. Department permissions, field-level read permissions, state, and action permissions still need to be checked in the service or added to the appropriate query.

## 8. Inserts, updates, and deletes must all preserve scope

### Creating data

When creating a request, take `tenant_id` from the verified scope. Related IDs such as supplier, department, or attachments must be verified in the same scope.

```sql
INSERT INTO purchase_request
    (tenant_id, id, supplier_id, state, version)
VALUES
    (:authorized_tenant_id, :server_generated_id,
     :verified_supplier_id, 'DRAFT', 0);
```

Do not take `tenant_id` from the body and allow it to overwrite the scope value through a generic mapper.

### Conditional updates

```sql
UPDATE purchase_request
SET state = 'PENDING_APPROVAL',
    version = version + 1
WHERE tenant_id = :authorized_tenant_id
  AND id = :request_id
  AND state = 'DRAFT'
  AND version = :expected_version;
```

This statement only illustrates tenant, state, and version constraints. Prior to it, submission permission, object ownership, and mandatory business data must still be checked. The server determines the target state from the action, rather than accepting it arbitrarily from the client.

Affected row count must be checked. Zero rows updated is not success; nor does it by itself prove the object belongs to another tenant, since it may not exist or may have changed state.

### Deleting data

Deletes also require tenant and appropriate guards. Avoid global `deleteById(id)` on multi-tenant business paths. For objects with incurred obligations or transaction evidence, policy may require cancellation or retaining history rather than physical deletion.

An object's `tenant_id` should not be a freely editable field. If data transfer between tenants exists, it is a separate workflow handling all relationships and obligations, not a routine patch command.

## 9. Transactions and batch processing

An approve or issue command may touch multiple tables. All queries in the transaction must use the same verified scope:

```text
BEGIN
  load request by tenant and ID
  check object permissions, state, and version
  load snapshot, approval decision, and resource reservation in same tenant
  verify relationships match the request
  conditionally update state
  create order, audit, and outbox with same tenant
COMMIT
```

Locking a row does not automatically scope by tenant. `SELECT ... FOR UPDATE WHERE id = ...` can still lock out-of-scope data if the mandatory condition is missing.

For a list of IDs containing data from T1 and T2, the query must preserve scope:

```sql
SELECT id, state, version
FROM purchase_request
WHERE tenant_id = :authorized_tenant_id
  AND id IN (:bound_request_ids);
```

The ID list must be bound via appropriate parameterization, never concatenated directly. Fine-grained permissions are then applied to each object.

If the contract requires all-or-nothing batches, reconcile the normalized requested ID set, verify completely, and commit atomically. If row counts do not match or an item is forbidden, roll back per contract. Do not partially update and report the entire batch succeeded.

If the contract yields per-item results, each item still needs permissions and error semantics that do not leak out-of-scope data. Do not run a global query to distinguish “does not exist” from “belongs to another tenant” for callers not authorized to know.

## 10. Search, aggregation, and pagination queries

Tenant conditions must appear in every query branch, including subqueries and aggregated datasets.

```sql
SELECT state, COUNT(*) AS request_count
FROM purchase_request
WHERE tenant_id = :authorized_tenant_id
GROUP BY state;
```

A common mistake is applying the right tenant in the outer query while a subquery pulls tenant-unrelated data, or a `UNION` branch lacks the corresponding condition. Evaluate the entire data path, not just searching for one `tenant_id` string in SQL.

Business filters must also not drop permission scope. For instance, an empty set of permitted departments must mean zero matching objects, not dropping the department condition and returning all of the tenant's data.

For pagination:

- Filter by tenant and appropriate permissions before limiting results.
- Do not load globally and filter in the application after `LIMIT`; this produces wrong results and can leak side information.
- Cursors must be bound to the tenant, filters, and context per contract.
- Do not use a cursor from T1 in T2 to globally look up a pagination checkpoint.
- Check totals, search suggestions, and auxiliary statistics under the same scope.

If a cursor is signed, the signature only protects the integrity of signed content. The server must still match it against the current tenant and applicable conditions.

## 11. ORM, row-level security, and connection pools

### Automatic ORM filters

Automatic tenant filters can reduce repetitive predicates, but you must verify which paths they cover: relationship reads, lazy loading, native SQL, bulk updates, deletes, and reporting queries.

Do not assume an annotation or interceptor covers every statement. Repositories and integration tests must prove scope on the actual execution paths.

### Database-level policies

Row-level security, if supported by the DBMS and deployment model, can add a database-layer defense. Check how tenant context is passed, behavior when context is missing, and which account types can bypass policies in the DBMS in use.

Do not run with an application account capable of bypassing policies and assume every query is restricted. The application tier must still enforce object-, field-, and business-state permissions.

### Context on reused connections

Connection pools can reuse a connection that just served T1 for a request from T2. If the tenant is stored in a database session variable or similar context, set and clear it properly across the transaction lifecycle, including on exceptions.

Missing scope must not inherit the previous request's tenant. For thread or async contexts in the application, also prevent thread-pool leaks and do not default the tenant when context is lost.

Explicit scope parameters make dependencies visible in code; they do not substitute for proper connection configuration if another enforcement layer relies on session state.

## 12. Workers, messages, and multi-tenant processing

A message having a `tenantId` field is not enough to be trusted. The receiving service must authenticate the sender, verify the sender is permitted to dispatch that job type and tenant scope, and match against business data.

A job can reference:

```text
tenantId
resourceId and required relationships
operationId
actor or appropriate authority basis
snapshot/version if action depends on content
eventId and sender source
```

The worker builds a scope for each verified job and uses that scope for all queries. Do not treat broad service credentials as permission for messages to pick any tenant arbitrarily.

```text
receive authenticated job
  → verify tenant and allowed operation class
  → load operation in the right tenant
  → verify object, version, and state
  → apply changes in same tenant
  → record results and events with same identifier
```

A worker looping across multiple tenants must isolate transactions and contexts for each iteration. An exception in the previous tenant must not cause the next tenant to inherit stale context or drop filters.

Callbacks from external systems must also match an operation created and stored by the server in the corresponding tenant. Do not trust a self-declared `tenantId` in a callback and update objects by global ID.

## 13. Caches, files, and reports must maintain the same scope

### Caches and data loaders

Keys with only `requestId` can return wrong data if IDs are only unique per tenant. Even with globally unique IDs, results and read permissions can differ by tenant, principal, or policy.

Keys must carry appropriate context, such as tenant and ID along with needed authorization dimensions. For request-scoped relationship caches or batch loaders, do not reuse data loaded under another scope as if the same object were readable.

### Attachments

Before returning a file or generating a download path, verify that file metadata belongs to the right tenant and right parent object. Object storage having a path containing the tenant name does not replace permission, relationship, and URL-generation checks.

Do not let clients swap buckets, keys, or out-of-scope attachment IDs to read via privileged service credentials.

### Reports and export jobs

File-generation queries require tenant and appropriate field permissions. Job records, output files, and download endpoints must also be scoped. Do not check permission at job creation and then let anyone knowing the URL download another tenant's report.

Specify clearly when permissions are checked—at creation, execution, and download—per freshness requirements. If permissions change, handling must align with that contract.

## 14. Scoped uniqueness, idempotency, and deduplication

Not only read queries need tenant scope. Keys governing uniqueness must also match business semantics.

For example, per-tenant request numbers can use:

```sql
UNIQUE (tenant_id, request_number)
```

A global constraint on request numbers can block one tenant from creating data just because another tenant used the same number, while leaking partial existence info via conflict errors.

Do not add tenant mechanically to every key. A truly global external system identifier may require global uniqueness for deduplication. Determine the meaning and conflict-read permission scope rather than choosing keys out of habit.

For idempotency, a scope can consist of:

```text
(tenantId, actorId, operationType, idempotencyKey)
```

The fingerprint must also bind the exact object and command content. The same key in T1 must not return T2's result; different users in the same tenant must not automatically see each other's results either.

For inboxes or event deduplication, source identity, tenant, and event must be modeled per protocol. A deduplication mechanism must not mark T2's event as processed merely because T1 used the same local code.

Deduplication constraints do not replace tenant scoping on side-effecting operations. Processing a command only once—but on the wrong tenant—is still a severe bug.

## 15. Global data and cross-tenant administrative queries

Some data is genuinely shared, such as country catalogs or system-wide product configurations. Distinguish them clearly from tenant-owned data.

Do not design an implicit rule “no tenant means shared data” for a table containing private data. There should be explicit models, repositories, and policies representing data permitted for global access.

For cross-tenant administration or support:

- Use dedicated administrative actions and permissions.
- Verify the permitted tenant scope or an approved set of tenants.
- Apply necessary field-level permissions and data limits.
- Audit the reason, actor, scope, and outcome.
- Separate this access path from ordinary business endpoints.

Do not use `tenantId = null`, the string `*`, or an easily manipulated header to disable filters in shared repositories. A support engineer with access to T1 is not implicitly allowed to query every tenant.

With per-tenant databases or schemas, look up connection mappings from authoritative configuration data. Do not concatenate database or schema names directly from arbitrary input and do not fall back to another database when a mapping is missing.

## 16. Tenant query test matrix

Prepare at least two tenants with similar data. If the model allows local IDs, intentionally use the same ID in both tenants to catch places querying solely by `id`.

| Test case | Expected invariant |
| --- | --- |
| Read detail of T1 in scope T1 | Returns only permitted data and fields |
| Use ID of T2 in scope T1 | Does not return or update T2 data |
| User belongs to both T1 and T2, request is in T1 | Does not merge data from both tenants |
| Client alters tenant in body or unverified header | Does not alter authoritative scope |
| Missing scope at business repository | Does not run global query |
| List using OR filter | Every result branch still belongs to authorized tenant |
| Count, aggregation, subquery, or UNION | No branch or metric outside scope |
| Read attachment of another request | Does not bypass parent–child relation even in same tenant |
| Attach T2 supplier to T1 request | Blocked at service and appropriate data constraints |
| Send batch of IDs mixing multiple tenants | Outcome obeys contract without modifying out-of-scope data |
| Cache already holds data with same ID in another tenant | Does not return wrong data |
| Export report or download file | Preserves tenant and appropriate read permissions |

Do not check only HTTP codes. Verify stored data, affected row counts, response bodies, metadata, and auxiliary resources such as outbox, files, or success audits.

A foreign key error does not prove an API is safe if the response leaks cross-tenant info or side effects were already produced beforehand.

## 17. Testing context, concurrency, and operational observability

Important integration cases:

- Reuse the same connection sequentially for T1 then T2, even when T1's request throws an exception.
- Lose tenant context in an async task: the task must stop per contract, not use a default tenant.
- Worker processes a message from a source unauthorized to assert a tenant: do not query with broad credentials on its behalf.
- Request changes state during update: tenant scope must still accompany state and version guards.
- Newly added child tables or relationships: joins and lazy-loaded queries must not drop same-tenant conditions.
- Native SQL, bulk updates, imports, and data-fix jobs: must not bypass filters present only in the ORM.
- Membership revoked: behavior matches the published validity boundary, rather than relying indefinitely on stale context.
- Export jobs and download URLs surviving permission changes: results match policy at execution and download time.

Audits should log the actor, verified tenant, action, object, and operation identifier. Distinguish the input tenant from the server-established scope when investigating boundary-crossing attempts; do not dump full private data or credentials into logs.

Track scope-missing requests, out-of-scope ID counts, cross-tenant relationship errors blocked by foreign keys, and cross-tenant admin operations. Use this internal telemetry for investigation without returning resource existence details to unauthorized callers.

Appropriate indexes, such as leading with `tenant_id` followed by state and common query orderings, can aid performance. Indexes are not an authorization mechanism; specific choices should be based on actual queries and data distribution.

## 18. Applying tenant scoped queries to your system

1. Classify tenant-owned data and genuinely global data.
2. Define how tenants are selected, memberships verified, and authoritative scopes constructed.
3. Require scope in business repository APIs; eliminate global fallbacks when context is missing.
4. Constrain tenant in SELECT, INSERT, UPDATE, DELETE, joins, subqueries, and aggregations.
5. Protect same-tenant relationships with appropriate keys and constraints.
6. Combine scope with object-, field-, state-, and version-level permissions inside transactions.
7. Propagate scope across workers, messages, caches, files, and reports using verified data.
8. Separate global access or cross-tenant administration into explicitly authorized paths.
9. Test multiple tenants, colliding local IDs, mixed batches, lost context, and reused connections.

Tenant scoped queries are effective when the verified scope is preserved intact from request ingress to every affected datum and side effect. A properly sourced tenant predicate, protected same-tenant relationships, and complete business guards ensure that a valid ID never becomes permission to access another organization's data.
