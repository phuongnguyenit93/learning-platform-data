# Enforcing Authorization and Tenant Isolation Conditions

In multi-tenant applications, a properly parameterized SQL statement can still return data belonging to another tenant if scoping conditions are missing. Similarly, an authenticated user is not automatically permitted to read or modify every record within their tenant.

With MyBatis, authorization and tenant predicates must be built into mapper, SQL, transaction, and cache designs. The goal is for every data-access path to enforce the exact defined scope, including list queries, updates by ID, batch operations, and sub-queries.

This article uses a shared-table model with a `tenant_id` column as the primary example. A tenant is an organization or customer unit whose data must remain isolated according to the application's contract.

## 1. Distinguish authentication, action permissions, and record scope

| Control layer | Question |
|---|---|
| Authentication | Who is the calling principal? |
| Functional permission | Is the principal permitted to invoke read, edit, export, or admin operations? |
| Tenant | Which tenant does the operation apply to, and is the principal permitted into it? |
| Record-level permission | Within that tenant, which records may the principal act upon? |
| Field-level permission | Which columns or attributes may be read/modified? |

For example, a user may have permission to view orders, yet only orders they are responsible for. A manager may view all orders within one tenant, yet still must not view another tenant.

These layers must work together. Checking a role solely at the controller does not replace record conditions in queries, especially when the same service is called from jobs, message handlers, or another API.

## 2. Tenant must come from a verified context

Clients may send the chosen tenant in the path, header, or request body. That value is a context selection request, not proof of authorization.

A sound flow:

```text
Authentication credentials
  -> identify actor
  -> obtain requested tenant
  -> verify actor still has access to the tenant
  -> build internal access context
  -> service checks operation
  -> mapper receives verified tenant/actor
```

Never accept a request DTO and pass its `tenantId`, `actorId`, or `isAdmin` straight down to the mapper as a trusted authorization source.

The internal context should represent all needed information and remain stable throughout an operation. If a mandatory context is missing, reject the operation; never fall back to a default tenant, the first tenant, or drop the tenant condition.

An authenticated identity also does not guarantee membership has not been revoked. Permission checks and permission caches must meet the system's freshness requirements.

## 3. A mandatory tenant condition in a basic query

Mapper reading an order belonging to the assignee:

```java
public interface OrderQueryMapper {
    OrderDetailView findOwnedOrder(
        @Param("tenantId") long tenantId,
        @Param("actorId") long actorId,
        @Param("orderId") long orderId
    );
}
```

SQL:

```xml
<select id="findOwnedOrder" resultMap="orderDetailMap">
  SELECT
    o.id,
    o.order_code,
    o.state,
    o.total_amount
  FROM purchase_order o
  WHERE o.tenant_id = #{tenantId}
    AND o.owner_id = #{actorId}
    AND o.id = #{orderId}
    AND o.deleted_at IS NULL
</select>
```

Here:

- Tenant bounds the data partition.
- Owner bounds records within the tenant.
- ID selects the target object to read.
- `deleted_at` is a separate visibility rule, not a substitute for tenant or owner.

Use `#{...}` to bind values. Binding prevents data from becoming SQL syntax, while the predicates present in the query enforce the designed scope.

Never rely on assumptions like "IDs are hard to guess" or "IDs are globally unique" to omit authorization conditions. A valid ID belonging to another tenant is still unauthorized data.

## 4. Tenant-wide read access should have an explicit call path

Two methods can be separated:

```text
findOwnedOrder(tenantId, actorId, orderId)
findOrderInTenant(tenantId, orderId)
```

The service calls the second method only after confirming tenant-wide read permission. Even for tenant-wide access, the query retains `tenant_id`.

An alternative is an internal criteria object representing scope with a finite enum/value set. If using dynamic SQL, any unrecognized value must be rejected or lead to no access, rather than falling back to the broadest branch.

Avoid conventions such as:

```text
actorId = null  -> view all owners
 tenantId = null -> view all tenants
```

in a widely used mapper. A parameter-passing bug can turn into privilege escalation. Separating admin paths or explicit scope types makes it clear where privileges are elevated.

## 5. Group `AND`/`OR` properly to avoid escaping tenant scope

When read access means "is owner or holds a grant", tenant must apply to the entire permission group:

```xml
WHERE o.tenant_id = #{tenantId}
  AND (
    o.owner_id = #{actorId}
    OR EXISTS (
      SELECT 1
      FROM order_access_grant g
      WHERE g.tenant_id = o.tenant_id
        AND g.order_id = o.id
        AND g.actor_id = #{actorId}
        AND g.permission_code = 'ORDER_READ'
    )
  )
```

Never write logic resembling:

```text
 tenant matches AND is owner OR has grant
```

and hope SQL applies tenant to both branches. Parentheses must express the exact permission structure.

If grants have expiration, status, or revocation, the query or permission mechanism must check those attributes as well. Do not merely check that a grant row ever existed.

`EXISTS` usually expresses permission checks cleanly and avoids multiplying one order row into many rows when multiple matching grants exist. However, still inspect indexes and execution plans against realistic data.

## 6. Joins and sub-queries must preserve tenant relationships

Reading an order along with items:

```xml
SELECT
  o.id AS order_id,
  o.order_code,
  i.id AS item_id,
  i.product_name_snapshot,
  i.quantity
FROM purchase_order o
LEFT JOIN order_item i
  ON i.tenant_id = o.tenant_id
 AND i.order_id = o.id
WHERE o.tenant_id = #{tenantId}
  AND o.owner_id = #{actorId}
  AND o.id = #{orderId}
```

Never check only the parent table and then join child rows on an ID that might collide across tenants. Join conditions must reflect the actual keys and data model.

When querying children separately, tenant is still required:

```xml
WHERE i.tenant_id = #{tenantId}
  AND i.order_id IN
  <foreach collection="authorizedOrderIds"
           item="orderId"
           open="(" separator="," close=")">
    #{orderId}
  </foreach>
```

The parent list must originate from a step that verified authorization by design, not merely renaming a request list to `authorizedOrderIds`.

When the list is empty, the service returns immediately or the mapper uses a branch returning no rows. Never drop the ID condition and unintentionally read all children of the tenant.

## 7. Lists, counts, aggregations, and exports must share the same policy

An API might keep the data query correct while its count query omits the owner predicate. Even without returning detailed records, totals can leak out-of-scope information.

Paths to review together:

| Read path | What to preserve |
|---|---|
| List | Only authorized records, proper sort/pagination |
| Detail | Never read by single ID omitting permissions |
| Count | Count the exact same authorized dataset |
| Aggregation | Sum/group only authorized data |
| Export | Never use a broader mapper because pagination was removed |
| Autocomplete | Never expose names or codes of other tenants/records |
| Sub-queries | Preserve correct tenant and related scope |

A SQL fragment can be reused when alias context and permissions genuinely match. Fragments must have explicit contracts and never become an arbitrary injection mechanism that hides whether the final query includes tenant filters.

When permissions differ across use cases, express those differences explicitly instead of forcing every query onto an overly generic fragment.

## 8. Enforce conditions directly inside `UPDATE` or `DELETE`

A flow that only does "SELECT to check permissions, then UPDATE by ID" leaves a gap if owner, state, or relevant permissions change between the two steps.

When permissions can be expressed as data predicates, place the needed conditions directly in the write statement:

```xml
<update id="updateOwnedDraftNote">
  UPDATE purchase_order
  SET internal_note = #{note},
      version = version + 1
  WHERE tenant_id = #{tenantId}
    AND id = #{orderId}
    AND owner_id = #{actorId}
    AND state = 'DRAFT'
    AND version = #{expectedVersion}
</update>
```

The service still checks functional permissions beforehand. Predicates in the `UPDATE` ensure only rows still matching tenant, owner, state, and version at execution time are modified under the database's concurrency semantics.

If the affected row count does not meet expectations, never report success as if data were updated. Zero matches could mean non-existent, unauthorized, wrong state, or a version conflict.

Response classification must follow the API contract. Never run a broader query just to tell the client whether another tenant's ID actually exists solely to distinguish error messages.

With a batch executor, early return values from mapper calls are not necessarily actual written row counts. Handle flush results and transactions appropriately before concluding the operation succeeded.

## 9. `INSERT` also has permission scope

Reads and updates are not the only operations needing tenant scoping. When creating an order:

- `tenant_id` comes from the verified context.
- Owner is assigned per operation permissions, never trusting request values by default.
- Related keys such as customer, project, or parent must belong to the permitted scope.
- Never allow requests to set extra permission/status columns outside the contract.

When creating child records, verify the parent within the same transaction or use an `INSERT` structure selecting from eligible parents, depending on design. Importantly, a type-valid parent ID does not mean the parent belongs to the tenant and is authorized for use.

Avoid passing a model containing every database column straight from the request into `insert`/`update` unchecked. Explicitly specify writable columns and system-owned values.

This is a field-level assignment authorization issue; `#{...}` will still safely bind a wrong `tenantId` if the application supplies it.

## 10. Database constraints help keep data in the right tenant

When IDs are scoped within a tenant, composite keys can be used. Condensed structural example:

```sql
CREATE TABLE purchase_order (
    tenant_id BIGINT NOT NULL,
    id BIGINT NOT NULL,
    order_code VARCHAR(64) NOT NULL,
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, order_code)
);

CREATE TABLE order_item (
    tenant_id BIGINT NOT NULL,
    id BIGINT NOT NULL,
    order_id BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, order_id)
        REFERENCES purchase_order (tenant_id, id)
);
```

Composite foreign keys prevent a child claiming tenant A from referencing a parent that exists only in tenant B through that relation.

They do not replace actor authorization and do not automatically add tenant predicates to `SELECT`. Database constraints enforce data invariants; mappers and authorization mechanisms govern which rows can be accessed.

If parent IDs are globally unique, still evaluate what constraint guarantees `tenant_id` on the child matches the parent. Global ID uniqueness and tenant consistency are two distinct properties.

## 11. Batch operations must define "all-or-nothing" versus "permitted subset"

Suppose a client sends ten IDs, one of which is unauthorized. The API must specify:

- Reject the entire request and keep no changes?
- Process only permitted rows and return partial results?
- Or apply another explicitly documented rule?

Never silently update nine rows and return overall success if the contract requires all ten to succeed together.

Statements still need tenant and permission conditions. If checking and writing occur across multiple steps, design matching transaction and concurrency controls.

Do not mechanically compare `affectedRows == ids.size()` in every case: the list might contain duplicates, matched-vs-changed row counts can depend on operation type and driver, or batches may not have flushed yet. Normalize inputs and verify row-count contracts against the real environment.

When all-or-nothing is required, detecting a shortfall must trigger rollback per design, not merely log a warning and commit the rest.

## 12. Do not trust caches merely because SQL contains tenant somewhere

Caches are a critical data boundary. Results for different tenants or permission scopes must never be mistakenly reused.

When tenant/actor are real query parameters, the relevant values must be accurately reflected in the execution path's cache keys. However, the following patterns easily introduce bugs:

- A plugin appends predicates after the relevant cache key has already been computed without maintaining consistency.
- Tenant sits only in `ThreadLocal` or connection state while the SQL and parameters used to compute cache keys remain identical.
- Adding tenant into a parameter map without it participating in the SQL/mapping and assuming cache keys distinguish it automatically.
- A service-layer cache keyed solely by `orderId` across multiple tenants.
- Permission data caches failing to meet permission-revocation freshness requirements.

`useCache="false"` on a select does not mean all caches across all layers are disabled; distinguish namespace-level cache from session local cache and application caches.

Never reuse a `SqlSession` across different permission/tenant contexts in an uncontrolled way. For permission-dependent cached data, define clear key structures, invalidation, and freshness policies. Simple TTLs do not satisfy immediate revocation if the contract requires it.

## 13. Tenant plugins reduce repetition but do not prove authorization

An interceptor adding tenant predicates can help, but must be verified:

| Question | Why does it matter? |
|---|---|
| Where does it intercept? | Cache hits may bypass a low-level JDBC interception point |
| Which statements are covered? | New mappers or sub-queries might be missed |
| Which SQL forms are supported? | Joins, CTEs, UNIONs, and subqueries require accurate structural parsing |
| Does it alter SQL before/after cache key creation? | SQL, parameters, and caches must stay consistent |
| How does it coordinate pagination/counts? | Data queries and count queries need identical scope |
| What happens when tenant is missing? | Must never drop the condition |
| How are admin paths identified? | Never rely on a client-toggleable flag |

Appending `AND tenant_id = ...` via regex or string replacement is insufficient to handle all SQL and aliases. Plugins must also keep parameter mappings and dynamic SQL additional parameters accurate.

Even when a tenant plugin is correct, owner, grant, or field-level permissions still require dedicated design. Tenant isolation and authorization are related, not a single identical rule.

## 14. Thread context and asynchronous work

If the application uses a `ThreadLocal` holding tenant or actor, it must have a strict lifecycle:

```text
Set verified context
  -> execute operation
  -> restore or clear in finally
```

Thread pools reuse threads. Missing cleanup after an error can cause subsequent work to inherit the prior context.

Nested calls must restore the previous context upon exit rather than blindly clearing it. Asynchronous tasks do not automatically inherit the submitting thread's context; use controlled internal context propagation and define permission re-evaluation policies at execution time.

Jobs without an HTTP request still require a service principal and explicit tenant/scope. Never establish a default rule like "no request means access everything".

If a message carries a tenant, evaluate the message source, publisher permissions, and consumer handling. Changing transport channels does not automatically turn a tenant value into valid authorization.

## 15. Separate schemas/databases also require proper routing

Common models:

| Model | Boundaries to maintain |
|---|---|
| Shared tables with `tenant_id` | Predicates, keys/joins, and caches distinguish tenants |
| Separate schemas | Choose schema from verified config; avoid session state leaking across pool |
| Separate databases/datasources | Choose matching datasource/factory and transaction |

With datasource routing, the tenant must be determined before a connection/transaction is bound to the target datasource. Changing a tenant variable mid-transaction does not switch the current connection to another database.

Never inject a request schema directly with `${schema}`. Map from an authorized tenant to system-managed configuration/identifiers.

Separating databases can increase isolation, yet does not automatically solve actor permissions inside each database, misrouting, or stale contexts carried over from prior requests.

## 16. Row-level security must coordinate with connection pools and caches

Some databases support row-level security (RLS) to enforce per-row policies. Depending on architecture, this can be an extra defense layer or part of the central policy.

If policies rely on context set on the connection, ensure:

- Context is set on the exact physical connection serving the SQL.
- Context lifecycle matches the transaction/operation.
- Connections never return to the pool with stale authorization state.
- Error, timeout, and cancellation paths are all properly handled.
- The actual database account does not inadvertently bypass policies via superuser or table-owner privileges.

For instance, PostgreSQL offers transaction-scoped configuration settings. If using that mechanism, ensure an actual transaction and the same connection are used; under autocommit, a setting command forms its own transaction and can finish before the next query.

RLS does not automatically make MyBatis or service caches tenant-aware. A cached result may never hit the database for the policy to be re-evaluated. Design caches around permission scope and test using the real database role.

If the application has privileges to set tenant in the database session, that mechanism still relies on the correctness of the application's context verification; it cannot protect against all cases where database credentials themselves are misused.

## 17. Cross-tenant admin paths must be separated and controlled

Some systems need support or operational tasks reading across tenants. Express them as explicit capabilities and execution paths:

- Define which user or service principal is permitted.
- Limit actions and scope strictly to what is needed.
- Record appropriate access context without over-logging sensitive data.
- Use dedicated mappers/repositories or configurations when that helps prevent accidental calls.
- Test that normal request parameters cannot activate those paths.

Never use `tenantId = 0`, `tenantId = null`, or a magic tenant ID to silently signify "bypass all restrictions" in a shared business mapper.

An admin of tenant A is not automatically a system-wide admin. The permission model must distinguish those two roles where authorization decisions happen, not just in UI button names.

## 18. Test with data that exposes cross-tenant reads easily

Test fixtures should include:

```text
Tenant A:
  order id 100, owner A1, content exclusive to A
  order id 101, owner A2

Tenant B:
  order id 100, owner B1, content distinct from A
  child rows containing B-specific data
```

Even if the model uses globally unique IDs, create records across distinct tenants with easily distinguishable values. The aim is to catch missing tenant filters or faulty joins/caches.

Key test matrix:

| Scenario | Expected outcome |
|---|---|
| A1 reads own order in A | Correct data |
| A1 reads A2's order without grant | No out-of-scope data returned |
| A1 submits tenant B | Rejected at context verification or no access per contract |
| Admin A reads tenant B | Not elevated to system-wide admin |
| Parent/child join | No child rows from another tenant |
| Count/aggregation/export | Identical permission scope as the corresponding use case |
| `UPDATE` with wrong owner/tenant/version | Modifies no out-of-condition rows |
| `INSERT` child referencing parent in other tenant | Does not create cross-tenant relation |
| Empty ID list | Does not widen operation |
| Missing context | Rejected or empty under fail-closed design |

Inspect database state after write operations, not solely service responses.

## 19. Test caching, permission revocation, and concurrency

Authorization tests should include sequential scenarios:

```text
Read as tenant A to warm cache.
Read as tenant B with a colliding business key.
Read again as tenant A.
Verify zero data cross-contamination across all three reads.
```

Run tests under the actual session and cache scopes used by the application. If a namespace-level cache exists, ensure conditions exercise it; running everything in one session does not prove cross-session behavior.

For revocable permissions:

```text
Actor has grant -> read succeeds.
Revoke grant through application workflow.
After effective boundary defined by contract -> read no longer succeeds.
```

Verify both data caches and permission caches. Decisions around revocation latency must be explicit rather than assuming caches expire at the right moment on their own.

For concurrency, vary owner or version around update operations. Verify row counts, rollbacks, and final state under real isolation/locking settings. Sequential tests do not prove check-then-write race gaps are closed.

## 20. Responses and observability must keep information boundaries

The API needs rules for not-found versus unauthorized responses. Depending on the contract, returning the same external result can avoid disclosing the existence of an out-of-scope record.

Internal logs may record statement ID, tenant, actor, and operation type per the system's data handling policy. Logging entire records or secrets is unnecessary to prove authorization checks ran.

Distinguish events clearly:

- Authorization denied before calling the mapper.
- Query found no rows within scope.
- `UPDATE` failed condition/version checks.
- Database or transaction error.

Do not treat every zero row count as an infrastructure error, nor treat it as an unexamined success.

## 21. Common design mistakes

| Mistake | Fix |
|---|---|
| Trusting `tenantId` in request body | Verify membership and build internal context |
| Checking permissions only in controller | Enforce controls along service/use-case paths and needed SQL |
| Querying by ID then filtering in Java | Scope data directly in appropriate queries |
| Missing parentheses around `OR` branches | Apply tenant to the entire permission expression |
| Joining child rows by ID alone | Join on proper keys and tenant relation |
| Broad mapper for count/export | Apply identical policy per use-case contract |
| `SELECT` permission check then `UPDATE` by ID only | Keep required permission/state/version conditions in the write statement |
| Dropping filter when tenant is null | Fail closed and reject invalid contexts |
| Assuming RLS eliminates tenant-aware caching | Design caches separately around data/permission scope |
| Using `ThreadLocal` without cleanup | Restore/clear across lifecycle, including errors |
| Equating tenant admin with system admin | Separate capabilities and call paths clearly |

When fixing a mapper missing tenant checks, review sibling methods in the same use case: list, count, detail, children, and writes. Adding a predicate to only the primary path does not isolate the entire feature.

## 22. Practical guiding rules

Obtain tenant and principal from a verified context, verify action permissions, and express record scope in relevant SQL statements. Keep tenant conditions mandatory, group permission logic clearly, and enforce required conditions directly inside write statements.

Design joins, constraints, caches, plugins, and connection lifecycles around a single consistent data boundary. Verify with at least two tenants, multiple permission levels, cache paths, and concurrent operations to prove the application not only works for authorized users, but accurately denies out-of-scope access.