# Reviewing Impact When Modifying a SQL Segment Used by Multiple Statements

A change inside `<sql>` may add only a single line yet alter many statements. Direct callers, intermediate fragments, count queries, reports, and write operations can all receive the new content when the mapper is built.

Therefore, editing a shared fragment is not just editing a snippet of text. It is changing a contract that multiple SQL queries depend on.

In the **Reusable SQL** chapter of the **MYBATIS** module, this lesson covers how to determine the blast radius and verify behavior before accepting a change. The goal is to preserve full control over SQL, keep parameter and result mappings consistent, and spot callers that have differing needs.

## 1. One small change, multiple different outcomes

Suppose there is a fragment:

```xml
<mapper namespace="com.example.order.sql.OrderFragments">

    <sql id="baseOrderScope">
        o.tenant_id = #{tenantId}
        AND o.deleted = FALSE
    </sql>

</mapper>
```

Four statements use it:

| Statement | Purpose |
| --- | --- |
| `OrderReadMapper.searchOrders` | Display the order list. |
| `OrderReadMapper.countOrders` | Count records for the same screen. |
| `OrderAuditMapper.exportOrders` | Export data, including archived orders. |
| `OrderMaintenanceMapper.unarchiveById` | Unarchive a specific order. |

A new requirement asks the list screen to display only unarchived orders. The author adds:

```xml
<sql id="baseOrderScope">
    o.tenant_id = #{tenantId}
    AND o.deleted = FALSE
    AND o.archived = FALSE
</sql>
```

The two statements serving the screen may satisfy the new requirement. However:

- Export no longer fetches archived orders even though its contract still requires them.
- The unarchive operation may fail to find the order it needs to update.
- An extra predicate like `AND o.archived = TRUE` on a caller becomes contradictory with the new fragment.

The SQL may remain syntactically valid. The bug lies in the semantics of the shared callers.

This is why you must compile the list of affected statements before deciding to edit a fragment directly.

## 2. Identifying the fragment by full name

Before finding callers, identify the exact fragment:

```text
com.example.order.sql.OrderFragments.baseOrderScope
```

The full name consists of namespace and id. Searching only for the string `baseOrderScope` and treating every match as the same definition can mislead if other namespaces have fragments with the same short name.

Record:

- Declaring namespace.
- Fragment ID.
- XML resource containing it.
- Configuration or `SqlSessionFactory` using that resource.
- Database-specific or configuration variants if any.
- Current content and planned change.

If the application has multiple `SqlSessionFactory` instances, the same XML may be loaded into multiple configurations. Impact scope must be evaluated across the configurations actually using the fragment, not just from a file search result.

## 3. Finding both direct callers and indirect dependents

### Direct caller

```xml
<select id="searchOrders" resultMap="orderSummaryResult">
    SELECT ...
    FROM orders o
    WHERE
        <include refid="com.example.order.sql.OrderFragments.baseOrderScope"/>
</select>
```

The statement directly includes the target fragment.

### Caller via an intermediate fragment

```xml
<sql id="searchableOrderScope">
    <include refid="com.example.order.sql.OrderFragments.baseOrderScope"/>
    AND o.searchable = TRUE
</sql>
```

Another statement only includes `searchableOrderScope`, yet is still impacted when `baseOrderScope` changes.

Dependency relationship:

```mermaid
flowchart LR
    S[searchOrders] --> B[baseOrderScope]
    C[countOrders] --> B
    E[exportOrders] --> B
    X[anotherSearch] --> M[searchableOrderScope]
    M --> B
```

Trace backward from the target fragment to every site using it, continuing through intermediate fragments all the way to executable statements.

Do not stop at the count of direct `<include>` elements.

### Searching is a starting point

In a real project, you can start with commands such as:

```powershell
rg -n --glob '*.xml' 'baseOrderScope' src/main/resources
```

Then expand to examine includes and how refids are configured:

```powershell
rg -n --glob '*.xml' 'refid=' src/main/resources
```

These are examples of repository inspection commands, not a complete dependency analyzer.

Some refids may be constructed via configuration properties. Thus, searching for an exact literal string does not guarantee finding every reference. Check properties that can choose fragment names and the supported runtime configurations.

When nested includes cross namespaces, using full names makes tracing dependencies clearer.

## 4. Tracing from statements to use cases

The list of statements only shows where SQL is composed. To know whether a change is right, determine who calls each statement and what they expect.

You can build a table:

| Statement | Use case | Read or write | Contract to preserve |
| --- | --- | --- | --- |
| `searchOrders` | Business list | Read | Exclude archived orders per new requirement. |
| `countOrders` | Total record count | Read | Same logical set as list before pagination. |
| `exportOrders` | Audit export | Read | Still includes archived orders. |
| `unarchiveById` | Unarchive | Write | Finds order with `archived=true` within valid tenant. |

If it is unclear whether a statement allows archived records, clarify that before changing its policy.

Do not infer from generic mapper names like `findAll` or `baseQuery`. Contracts must be verified via callers, output data, and business rules.

Also look for infrequently executed paths such as background jobs, exports, admin endpoints, or maintenance jobs. They may not show up when simply testing the main screen.

## 5. Identifying which contract aspect is changing

A fragment has multiple contract dimensions:

| Change type | What to review |
| --- | --- |
| Adding, removing, or renaming columns | ResultMap, constructor mapping, column labels, and data read volume. |
| Changing table alias | FROM, JOIN, and every expression using the alias. |
| Adding a parameter | `@Param` name, DTO, nullability, and all callers. |
| Changing predicates | Row set, access control, tenant and soft-delete conditions. |
| Changing AND/OR or parentheses | Precedence and logic scope. |
| Adding a JOIN | Cardinality, records without related rows, and duplicate row counts. |
| Changing ORDER BY | Stable ordering and pagination. |
| Adding dynamic SQL | New parameter combinations and empty branches. |
| Changing numeric or temporal expressions | JDBC type, precision, scale, timezone, or time boundaries. |
| Reusing in UPDATE/DELETE | Affected scope and expected row count. |

Do not ask only "does the statement still run?" A change can keep valid syntax while producing wrong results, dropping fields in responses, or widening write scope.

## 6. Comparing final SQL before and after

A fragment is not executed independently by the database. Inspect the SQL of each statement after includes and dynamic SQL are processed.

Before example:

```sql
SELECT o.id, o.order_number
FROM orders o
WHERE o.tenant_id = ?
  AND o.deleted = FALSE
ORDER BY o.id
```

After editing the fragment directly:

```sql
SELECT o.id, o.order_number
FROM orders o
WHERE o.tenant_id = ?
  AND o.deleted = FALSE
  AND o.archived = FALSE
ORDER BY o.id
```

For the unarchive statement, the change can produce:

```sql
WHERE o.tenant_id = ?
  AND o.deleted = FALSE
  AND o.archived = FALSE
  AND o.id = ?
  AND o.archived = TRUE
```

The two `archived` conditions contradict each other. Adding a "stricter filter" line does not mean it is safer for every use case.

### Check both placeholders and values

When a fragment adds a parameter:

```xml
AND o.created_at >= #{query.createdFrom}
```

check:

- Does the caller have a parameter named `query`?
- Does the object have property `createdFrom`?
- Can it be `null`?
- Are Java and JDBC types compatible?
- Is the predicate mandatory or optional?
- When the timestamp is absent, must the mapper reject or omit the condition?

A statement having the right number of placeholders does not guarantee it binds the right matching values.

## 7. Reviewing projections and result mappings

Suppose a column fragment has:

```xml
<sql id="summaryColumns">
    o.id AS order_id,
    o.order_number AS order_number,
    o.total AS total
</sql>
```

An edit changes `order_id` to `id`. Statements using resultMap:

```xml
<id property="id" column="order_id"/>
```

may no longer map as expected.

Check:

- Column labels returned by JDBC.
- Direct resultMaps and inherited resultMaps if any.
- Constructor mapping.
- Auto-mapping by name.
- Duplicate column names after JOINs.
- Different DTOs or result types sharing the projection.

Adding columns also has impact. A large text column or binary data can increase I/O, memory, and transfer time across all callers even if no caller suffers a mapping error.

Do not use `SELECT *` as a way to avoid managing column contracts. It allows schema changes to alter query results unintentionally.

## 8. Reviewing JOINs, cardinality, and counts

A shared JOIN fragment can change the number of rows callers receive.

For example, adding:

```sql
LEFT JOIN order_items i ON i.order_id = o.id
```

An order with three line items can produce three JDBC rows. That affects:

- Order lists if not grouped properly.
- `COUNT(*)`.
- SUM over order-level columns.
- DISTINCT.
- LIMIT/OFFSET.
- ResultMaps with collections.

Also check predicates after LEFT JOIN:

```sql
LEFT JOIN customers c ON c.id = o.customer_id
WHERE c.active = TRUE
```

A condition in WHERE can drop orders without a matching customer. Its effect differs from merely changing a group of columns.

Sharing a fragment does not prove the data query and count query share the same logical unit. You must determine whether you are counting orders, line items, or result groups.

For pagination, check whether ordering is stable and whether row multiplication from JOINs skews pages.

## 9. Using data capable of distinguishing behavior

To verify the archived requirement, a small dataset might be:

| ID | Tenant | Deleted | Archived |
| --- | --- | --- | --- |
| 101 | 7 | false | false |
| 102 | 7 | false | true |
| 103 | 7 | true | false |
| 201 | 9 | false | false |

Expectations after selective changes:

| Use case in tenant 7 | Result to preserve |
| --- | --- |
| New list | Only 101. |
| Total count for list | 1. |
| Export including archived data | 101 and 102. |
| Unarchive ID 102 | Still selects 102 if other rules hold. |
| All operations restricted to tenant 7 | Do not affect or return 201. |
| Reading non-soft-deleted data | Excludes 103. |

If the dataset contains only ID 101, adding the archived predicate might not change any test outcome. It is insufficient to distinguish old and new behavior.

The rule of thumb is to create data on both sides of the modified condition, plus out-of-scope data for mandatory rules.

### Confirm both allowed and disallowed parts

For reads, verify both the returned ID set and key properties.

For updates or deletes, verify both target rows and rows that must remain untouched. Checking only affected row counts can miss updating the wrong row.

## 10. Dynamic SQL needs an appropriate parameter matrix

If a fragment contains `<if>`, `<choose>`, `<foreach>`, or `<bind>`, a statement can generate multiple SQL shapes.

States to check include:

| Group | Typical cases |
| --- | --- |
| Optional filters | None, each filter individually, key combinations. |
| Boolean | null, false, true. |
| Numbers | null, 0, relevant boundary values. |
| Strings | null, empty, whitespace, non-empty content. |
| Collections | null, empty, single element, multiple elements. |
| `choose` branches | Each `when` branch and `otherwise`. |
| Nested properties | Parent null, child null, complete data. |

You do not need to generate every mathematical combination if the count is too large. Choose cases that test new branches, interactions between conditions, and scope boundaries.

Specifically check what happens when all optional branches are omitted:

- Does WHERE disappear?
- Does the tenant predicate remain?
- Can UPDATE/DELETE affect a larger set?
- Does IN end up empty?
- Do commas or joining operators remain valid?

A modification that only works when every parameter is present has not satisfied the dynamic SQL contract.

## 11. Choosing between editing the old fragment or creating a new one

In the archived scenario, not every caller needs the new policy.

You can keep the base fragment and create a more specific one:

```xml
<sql id="baseOrderScope">
    o.tenant_id = #{tenantId}
    AND o.deleted = FALSE
</sql>

<sql id="currentOrderScope">
    <include refid="com.example.order.sql.OrderFragments.baseOrderScope"/>
    AND o.archived = FALSE
</sql>
```

Then:

- `searchOrders` and `countOrders` switch to `currentOrderScope`.
- `exportOrders` and `unarchiveById` continue using `baseOrderScope`.

This is a change that explicitly expresses two distinct contracts.

Do not simply add multiple flags like `includeArchived`, `ignoreDeleted`, `skipTenant` to one fragment so callers can disable individual pieces. The more flags there are, the more combinations must be understood and verified; mandatory conditions also easily become optional.

If the new policy truly applies to all callers, editing the old fragment may be the right choice. Base the decision on the reviewed contract list, not solely on having fewer lines changed.

## 12. Checking configuration and BoundSql

Ensure all namespaces and dependent resources are loaded in the configuration actually used.

Example of inspecting SQL:

```java
Configuration configuration =
    sqlSessionFactory.getConfiguration();

MappedStatement statement = configuration.getMappedStatement(
    "com.example.order.OrderReadMapper.searchOrders"
);

Map<String, Object> parameters = new HashMap<>();
parameters.put("tenantId", 7L);

BoundSql boundSql = statement.getBoundSql(parameters);

String sql = boundSql.getSql();
List<ParameterMapping> mappings =
    boundSql.getParameterMappings();
```

The Map must contain the names actually used by the statement. If the mapper also uses `query`, pagination, or other parameters, provide that exact structure.

To compare before and after, build separate configurations for the two versions in a verification environment. Do not mutate a `Configuration` serving multiple threads and treat it as a stable comparison.

When comparing SQL, insignificant formatting differences may be ignored, but do not normalize to the point of altering literals or masking important tokens.

`BoundSql` shows SQL shape and placeholder mappings. It does not prove SQL is accepted by the database, binds the right types, or returns the right data. Those require integration testing.

## 13. Performance is also part of the impact scope

Adding a filter condition may return fewer rows, yet does not guarantee the query runs faster.

The database may choose a different execution plan due to:

- Selectivity of the new predicate.
- Index column order and structure.
- New JOINs.
- Expressions on columns changing index usability.
- Data volume or status distribution.
- Larger projection.
- ORDER BY or DISTINCT.

For critical callers, examine execution plans and measure on representative data with realistic parameters. A test with only a handful of rows rarely reflects large-table costs.

Count queries, exports, and background jobs can have different performance sensitivities than paginated screens. Do not benchmark one endpoint and assume all callers are fine.

When verifying actual SQL execution, avoid letting caches obscure measurements. Use controlled measurement scopes and cache states. Shared includes do not automatically cause namespaces to share a result cache.

## 14. Special care for write callers

If the fragment is used in UPDATE or DELETE, also review:

- Do row-selection conditions remain mandatory?
- Can an empty branch widen the scope?
- Can a new predicate cause a valid operation to affect 0 rows?
- Does the expected row count change?
- Do pre-update version or status checks remain valid?
- Does a transaction cover execution and result checking?

Row-count checks happen after the SQL. If rollback is needed when the row count differs from expected, a transaction must be active and the error must trigger an appropriate rollback.

With a batch executor, final row counts usually need to be inspected on flush rather than mechanically applying each call's immediate return value.

A fragment originally meant only for searches with optional filters should not be placed into a delete command without redefining the scope contract.

## 15. Documenting review findings so others can evaluate

A useful change summary should show:

1. The specific problem and behavior to change.
2. The fragment and affected statements.
3. Which callers change behavior and which keep the current contract.
4. Which parameters, aliases, or column labels change.
5. Verifications performed along with their results.
6. Limitations or areas to monitor upon rollout.

Example short summary:

```text
Order screen excludes records with archived=true.
Created currentOrderScope and switched searchOrders/countOrders to it.
Export and unarchive operation continue using baseOrderScope.

Verified returned ID set, total count, other tenant, and soft-deleted records.
Verified unarchiveById still selects archived orders.
```

Do not write only "refactor shared SQL" if the change actually alters result sets.

If columns are added or schema changes, also check compatibility between application versions and schema during deployment. Editing a fragment does not run migrations or make already-running instances pick up the new configuration.

## 16. Review workflow you can apply

```text
Identify fragment and planned change
                  |
                  v
Find direct and indirect callers
                  |
                  v
Map each use case's contract
                  |
                  v
Compare SQL, parameters, and mappings
                  |
                  v
Verify data, writes, performance
                  |
                  v
Choose shared edit or split new contract
                  |
                  v
Document behavior and verification evidence
```

A shared fragment has value when callers genuinely share the same rule. When a rule changes, re-evaluate that condition rather than assuming every caller wants the new version.

Reviewing by statement and use case turns a centralized XML edit into a predictable outcome: valid final SQL, accurate parameters and mappings, and each operation preserving its business scope.
