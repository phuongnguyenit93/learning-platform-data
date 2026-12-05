# Combining AND, OR, and Condition Groups in Spring Data Couchbase

## 1. Why Must Conditions Be Grouped?

On an order search screen, a user might request:

> Show orders belonging to the current store that are **paid or shipped**, or **new orders with high priority**; only return orders created within the selected time range.

This is not a simple chain of comparisons. It contains three layers of conditions:

1. **Mandatory scope:** orders belong to the authorized store (tenant).
2. **Business group:** orders that are paid or shipped, **or** new orders with high priority.
3. **Time boundary:** creation timestamp falls within the requested range.

Written accurately in SQL++:

```sql
WHERE o.tenantId = $tenantId
  AND (
        o.status IN ["PAID", "SHIPPED"]
        OR (o.status = "NEW" AND o.priority = "HIGH")
      )
  AND o.createdAtEpochMillis >= $fromInclusive
  AND o.createdAtEpochMillis < $toExclusive
```

In the **Dynamic Queries** chapter of **SPRING_DATA_COUCHBASE**, combining `AND`, `OR`, and parentheses forms the foundation for a Couchbase data access layer with **Spring Data**, working alongside document mapping, repositories, `CouchbaseTemplate`, and SQL++ queries. This lesson focuses on accurately expressing filtering logic, while connecting it to indexes, JSON data semantics, pagination, consistency, and reactive APIs when taking queries to production.

**Learning objectives:** read Boolean expressions accurately; combine `QueryCriteria` using `and(...)`/`or(...)`; handle optional condition groups; avoid access-scope bugs caused by missing parentheses; use parameterized SQL++ when needed to guarantee complex grouping structures; and verify results with test datasets and `EXPLAIN`.

## 2. Logical Foundations: AND, OR, and Precedence

Let `A`, `B`, and `C` denote true/false propositions:

| Expression | When does it evaluate to true? | Example |
| --- | --- | --- |
| `A AND B` | Both `A` and `B` are true | Belongs to tenant T **and** status is PAID |
| `A OR B` | At least one of the two is true | Status is PAID **or** SHIPPED |
| `NOT A` | `A` is false | Not a CANCELLED order |
| `(A OR B) AND C` | One of `A`, `B` is true **and** `C` is true | PAID/SHIPPED and within the date range |
| `A OR (B AND C)` | `A` is true, or both `B` and `C` are true | PAID regardless of date, or SHIPPED within the date range |

SQL++ applies the precedence rules: **parentheses first, `NOT` before `AND`, `AND` before `OR`**. Therefore:

```sql
-- Interpreted as A OR (B AND C)
WHERE A OR B AND C

-- Completely different from (A OR B) AND C
WHERE (A OR B) AND C
```

Given `A = TRUE`, `B = FALSE`, `C = FALSE`:

| Expression | Result |
| --- | --- |
| `(A OR B) AND C` | `FALSE` |
| `A OR (B AND C)` | `TRUE` |

This difference is especially dangerous when `A` contains a data access-control predicate. For example:

```sql
-- WRONG: PAID orders from other tenants can also pass through the OR branch.
WHERE o.status = "PAID"
   OR o.status = "SHIPPED" AND o.tenantId = $tenantId

-- RIGHT: the tenant condition wraps both branches.
WHERE o.tenantId = $tenantId
  AND (o.status = "PAID" OR o.status = "SHIPPED")
```

A practical rule of thumb: **sketch out the parentheses from the business statement before writing code**, especially for tenant boundaries, user permissions, soft-delete flags, and time ranges.

## 3. Two Ways to Express Logic: `QueryCriteria` and SQL++

Spring Data Couchbase provides:

- `QueryCriteria.where("field").is(value)`: creates a condition on a document field.
- `and("field")` / `or("field")`: chains a new condition using `AND` or `OR`.
- `and(QueryCriteria)` / `or(QueryCriteria)`: combines separately constructed criteria.
- `Query.query(criteria)`: attaches the criteria to a `Query` object.
- `CouchbaseTemplate.findByQuery(Entity.class).matching(query).all()`: executes the query and maps results into entities.

These methods belong to `org.springframework.data.couchbase.core.query.QueryCriteria`, not Spring Data MongoDB's `Criteria` or JPA. Parentheses are rendered from the final expression constructed by the library; **do not assume every chain of `and(...)` and `or(...)` calls automatically yields the intended parenthesization**. For multi-level mixed expressions, verify the generated SQL++ or choose explicit SQL++ with explicit parentheses.

### 3.1. Simple AND Conditions

```java
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.couchbase.core.query.QueryCriteria;

QueryCriteria criteria = QueryCriteria.where("tenantId").is(tenantId)
        .and("status").is("PAID")
        .and("total").gte(100_000);

Query query = Query.query(criteria);
```

Expected logic:

```sql
o.tenantId = $tenantId AND o.status = "PAID" AND o.total >= 100000
```

Every condition must hold true. The `tenantId` field is a mandatory scope supplied by the authentication context, never taken verbatim from user-supplied filters.

### 3.2. Simple OR Conditions

```java
QueryCriteria criteria = QueryCriteria.where("status").is("PAID")
        .or("status").is("SHIPPED");
```

Expected logic: `status = "PAID" OR status = "SHIPPED"`. For different values **on the same field**, a more concise form is:

```java
QueryCriteria statuses = QueryCriteria.where("status")
        .in("PAID", "SHIPPED");
```

This is equivalent in filtering intent to `status IN ["PAID", "SHIPPED"]`. `IN` avoids multiple `OR` branches on a single attribute and can be friendlier for index optimization; you should still check the actual execution plan.

### 3.3. Combining Separately Built `QueryCriteria`

```java
QueryCriteria activeStatuses = QueryCriteria.where("status")
        .is("PAID")
        .or("status").is("SHIPPED");

QueryCriteria scoped = QueryCriteria.where("tenantId")
        .is(tenantId)
        .and(activeStatuses);

Query query = Query.query(scoped);
```

This is an example of **criteria composition syntax** supported by the API. The intent is `tenantId = T AND (status = PAID OR status = SHIPPED)`. However, whenever you rely on a library to generate SQL++, verify how **your running Spring Data Couchbase version** groups parentheses before using it in authorization-sensitive features. You can inspect `scoped.export()` as a diagnostic aid, together with checking the final SQL++ generated by the template and running integration tests. `export()` is strictly for inspection—never use its string output as a parameter-binding mechanism.

When the requirement only involves two statuses, using `IN` reduces complexity:

```java
QueryCriteria scoped = QueryCriteria.where("tenantId").is(tenantId)
        .and("status").in("PAID", "SHIPPED");
```

When business rules require multiple mixed groups, `and(criteria)` and `or(criteria)` remain useful, but **you must verify the parentheses**; Section 5 shows how to guarantee grouping with explicit SQL++.

## 4. Designing Condition Groups from Business Rules

Suppose the `shop.sales.orders` collection has these fields:

```json
{
  "tenantId": "store-01",
  "orderNumber": "SO-2026-0142",
  "customerId": "customer-42",
  "status": "NEW",
  "priority": "HIGH",
  "total": 450000,
  "createdAtEpochMillis": 1792992000000
}
```

The diagram below illustrates the **logic tree**, showing that `tenantId` and the time range are common conditions placed outside the `OR` branch:

```mermaid
flowchart TD
    ROOT["AND: all common conditions"]
    TENANT["tenantId = authenticated tenant"]
    TIME["createdAtEpochMillis in [from, to)"]
    GROUP["OR: either branch"]
    IN["status IN [PAID, SHIPPED]"]
    BRANCH["AND: priority exception"]
    NEW["status = NEW"]
    PRIORITY["priority = HIGH"]
    ROOT --> TENANT
    ROOT --> TIME
    ROOT --> GROUP
    GROUP --> IN
    GROUP --> BRANCH
    BRANCH --> NEW
    BRANCH --> PRIORITY
```

Exact expression:

```text
AND(
    tenantId = T,
    OR(
        status IN {PAID, SHIPPED},
        AND(status = NEW, priority = HIGH)
    ),
    createdAtEpochMillis >= fromInclusive,
    createdAtEpochMillis < toExclusive
)
```

### 4.1. Verifying with a Small Dataset

Suppose the logged-in `tenantId` is `store-01`; all orders in the table fall within the requested time range.

| Order Code | Tenant | Status | Priority | Returned? | Explanation |
| --- | --- | --- | --- | --- | --- |
| O-01 | store-01 | PAID | LOW | Yes | Matches the `status IN (...)` branch |
| O-02 | store-01 | SHIPPED | NORMAL | Yes | Matches the `status IN (...)` branch |
| O-03 | store-01 | NEW | HIGH | Yes | Satisfies both `NEW AND HIGH` |
| O-04 | store-01 | NEW | LOW | No | Matches neither branch |
| O-05 | store-01 | CANCELLED | HIGH | No | HIGH alone does not satisfy a condition |
| O-06 | store-02 | PAID | HIGH | No | Different tenant, even though it matches the business group |

If O-01 has a creation timestamp outside the range, it is also excluded, even if its status is PAID. That is the purpose of placing the time condition **outside** the `OR` group.

## 5. Guaranteeing Parentheses in Complex Queries with Parameterized SQL++

Expressions structured like `tenant = T AND (A OR (B AND C)) AND D` should be written explicitly when absolute certainty about grouping is required. SQL++ supports parentheses and named parameters `$param`; use the Couchbase Java SDK when you need full control over the entire expression.

```java
import com.couchbase.client.java.Cluster;
import com.couchbase.client.java.json.JsonArray;
import com.couchbase.client.java.json.JsonObject;
import com.couchbase.client.java.query.QueryOptions;

import java.util.List;

public final class OrderSearchSqlService {
    private final Cluster cluster;

    public OrderSearchSqlService(Cluster cluster) {
        this.cluster = cluster;
    }

    public List<JsonObject> findMatchingOrders(
            String trustedTenantId,
            long fromInclusive,
            long toExclusive,
            int limit) {

        if (trustedTenantId == null || trustedTenantId.isBlank()) {
            throw new IllegalArgumentException("Missing authenticated tenantId");
        }
        if (fromInclusive >= toExclusive || limit < 1 || limit > 100) {
            throw new IllegalArgumentException("Invalid time range/limit");
        }

        String statement = """
            SELECT META(o).id AS documentId,
                   o.orderNumber, o.tenantId, o.status,
                   o.priority, o.total, o.createdAtEpochMillis
            FROM `shop`.`sales`.`orders` AS o
            WHERE o.tenantId = $tenantId
              AND (
                    o.status IN $activeStatuses
                    OR (
                         o.status = $newStatus
                         AND o.priority = $highPriority
                       )
                  )
              AND o.createdAtEpochMillis >= $fromInclusive
              AND o.createdAtEpochMillis < $toExclusive
            ORDER BY o.createdAtEpochMillis DESC, o.orderNumber DESC
            LIMIT $limit
            """;

        JsonObject params = JsonObject.create()
                .put("tenantId", trustedTenantId)
                .put("activeStatuses",
                        JsonArray.create().add("PAID").add("SHIPPED"))
                .put("newStatus", "NEW")
                .put("highPriority", "HIGH")
                .put("fromInclusive", fromInclusive)
                .put("toExclusive", toExclusive)
                .put("limit", limit);

        return cluster.query(
                statement,
                QueryOptions.queryOptions().parameters(params)
        ).rowsAsObject();
    }
}
```

Key points to understand:

- `tenantId` comes from the **authentication context**; placed on the outer `AND` side, both `OR` branches are constrained by the tenant.
- Values passed to `$tenantId`, `$activeStatuses`, `$fromInclusive`, etc., are **bound** as parameters. Never concatenate strings from a request directly into the SQL++ statement.
- Bucket, scope, collection, and field names are **identifiers**, which cannot be passed as value parameters. If you need dynamic collection selection, source names exclusively from configuration or an allowlist.
- This snippet calls Couchbase Java SDK's `Cluster.query(...)` directly, returning `JsonObject` **without going through `CouchbaseTemplate`'s entity converter**. If you need Spring Data entity mapping, keep the structure inside the template when it can be expressed and verified, or map the SDK rows according to a dedicated data contract.
- Keyspace names such as `shop.sales.orders`, field names, and sample tables are illustrative. In a real application, use your configured keyspace, indexes, and corresponding Query Service permissions.

### 5.1. Difference Between Logical Grouping and Pagination

`LIMIT`, `OFFSET`, and `ORDER BY` cannot fix misplaced parentheses in `WHERE`. Before paginating, ensure the result set is already constrained to the right scope. Use a deterministic sort order such as `createdAtEpochMillis DESC, orderNumber DESC`; for deep pages, consider keyset/cursor pagination to avoid large offset overhead and shifting results under concurrent mutations.

### 5.2. Composing Optional Condition Blocks

In dynamic queries, an `OR` group may exist only when the user enables the corresponding option. Distinguish clearly among:

- **Filter omitted:** omit the entire group if the API contract permits.
- **Empty selection set passed:** decide up front whether to ignore the filter or return empty results; never implicitly emit `IN []`.
- **Multiple branches enabled:** place all branches inside a single `(... OR ...)` group rather than scattering top-level `OR` branches across `WHERE`.
- **No valid branch:** typically omit the `OR` group or return empty results according to business policy; never silently widen access.

Mental model for dynamic filters:

```text
common = AND(tenantScope, deletePolicy, ...timeRange)
branches = [conditionA?, AND(conditionB?, conditionC?), ...]
if branches are present:
    final = AND(common, OR(branches))
else:
    final = common  // Only if the API permits querying by common conditions alone
```

If the UI lets users build custom nested filter groups (`AND`/`OR` across multiple levels), model them as a tree of `Group(operator, children)` and `Condition(field, operator, value)`. When compiling the tree to SQL++, always wrap each `Group` in parentheses, allowlist every field/operator, bind all values, and cap tree depth and branch count. The tenant policy is attached at the **root**, independent of the user-defined tree.

## 6. Common SQL++ Edge Cases on JSON Documents

### 6.1. AND/OR with `NULL` or `MISSING`

SQL++ operates on JSON data, so a logical expression can evaluate to four outcomes: `TRUE`, `FALSE`, `NULL`, or `MISSING`. This differs from the two-valued truth tables in the earlier examples.

| Expression | Result |
| --- | --- |
| `TRUE OR MISSING` | `TRUE` |
| `FALSE OR MISSING` | `MISSING` |
| `FALSE AND MISSING` | `FALSE` |
| `TRUE AND MISSING` | `MISSING` |
| `NOT NULL` | `NULL` |
| `NOT MISSING` | `MISSING` |

In `WHERE`, a comparison yielding `NULL` or `MISSING` does not pass the filter like `TRUE`. For example:

```sql
-- Lacking the priority field is NOT equivalent to priority != "LOW".
WHERE o.priority != "LOW"

-- When business rules want both unvalued fields and values other than LOW,
-- describe each case explicitly.
WHERE o.priority IS NOT VALUED OR o.priority != "LOW"
```

`IS NOT VALUED` matches fields that are either `NULL` or `MISSING`. If you only want fields that are completely absent, use `IS MISSING`; for JSON fields explicitly holding `null`, use `IS NULL`. When using Spring Data, look up the corresponding `isNull()`, `isMissing()`, and `isNotValued()` operators on `QueryCriteria`.

### 6.2. Distinguishing `IN` from `OR`

```sql
-- Two equivalent ways of expressing conditions on the same field:
WHERE o.status = "PAID" OR o.status = "SHIPPED"
WHERE o.status IN ["PAID", "SHIPPED"]
```

When the `OR` branches involve **different fields** or separate internal `AND` conditions, you cannot mechanically collapse the whole expression into a single `IN`:

```sql
-- Two distinct logical branches requiring grouping:
WHERE o.status = "PAID"
   OR (o.status = "NEW" AND o.priority = "HIGH")
```

### 6.3. Negation Conditions

`NOT (A OR B)` is equivalent to `NOT A AND NOT B` in classical Boolean logic, but be careful when `A` or `B` can be `NULL` or `MISSING`. Never assume `!=` or `NOT` automatically includes documents that omit the field.

If you need to exclude specific statuses, you can use `NOT IN` on a field, while still defining how documents with a missing field, a different type, or `NULL` should be handled.

## 7. Verifying Grouping and Query Correctness

### 7.1. Two-Layer Verification

**Layer 1 — Business logic:** write the expression as a tree or with explicit parentheses as in Section 4, and build a small dataset containing:

- A document matching the first `OR` branch, not the second.
- A document matching the second `OR` branch, not the first.
- A document matching neither branch, even though it satisfies all common conditions.
- A document matching one branch but belonging to the **wrong tenant**.
- A document matching one branch but **outside the time range**.

**Layer 2 — Execution:** verify that the generated SQL++ actually has the designed parentheses, parameters are bound properly, `WHERE` never escapes the tenant scope, and Couchbase results match the expected table. When using `QueryCriteria`, `export()` helps inspect the expression, but final verification must rely on the actual executed query and integration tests, because the template may append entity-discriminator criteria.

Example business-intent test matrix:

| Correct Tenant? | Status | Priority | Within Time Range? | Result |
| --- | --- | --- | --- | --- |
| Yes | PAID | LOW | Yes | Returned |
| Yes | SHIPPED | NORMAL | Yes | Returned |
| Yes | NEW | HIGH | Yes | Returned |
| Yes | NEW | LOW | Yes | Excluded |
| Yes | PAID | LOW | No | Excluded |
| No | PAID | HIGH | Yes | Excluded |
| No | NEW | HIGH | Yes | Excluded |

A test using data from only one tenant **will fail to catch** a misplaced `tenantId` parenthesis bug. Always include data from a second tenant in your test suite.

### 7.2. Evaluating Query Cost

Adding `OR` can cause the optimizer to union or combine multiple data access paths. For common search patterns, consider indexes aligned with the leading filter predicates:

```sql
-- Initial suggestions only; verify with EXPLAIN against real data.
CREATE INDEX ix_orders_tenant_status_created
ON `shop`.`sales`.`orders`(
    tenantId, status, createdAtEpochMillis, orderNumber
);

CREATE INDEX ix_orders_tenant_priority_created
ON `shop`.`sales`.`orders`(
    tenantId, priority, createdAtEpochMillis, orderNumber
);
```

Run `EXPLAIN` on the actual SQL++ statement to inspect IndexScan steps, how `OR` is handled, Fetch, Sort, and index usage. Tune based on data volume, selectivity, frequently hit `OR` branches, and document mutation rates. Never trade away **fixing broken parentheses** for a query that merely appears faster.

Related operational considerations:

| Topic | Connection to Grouped Queries |
| --- | --- |
| Bucket / scope / collection | Must resolve the right keyspace; never let HTTP requests pick arbitrary keyspace names |
| Indexes | Each `OR` branch may use a different access path; verify with `EXPLAIN` |
| TTL | Expired documents may vanish between paginated requests; do not assume permanent presence |
| CAS | Protects concurrent updates on the write path; does not replace search `WHERE` logic |
| Transactions | Queries inside transactions have specific semantics; do not assume multiple reads see the same snapshot |
| Scan consistency | Indexes may lag behind mutations; choose consistency levels according to business needs |
| Reactive | `ReactiveCouchbaseTemplate` can be used to receive `Flux`/`Mono`; filter grouping must still be exact |

## 8. Project Adoption Checklist

Before shipping a dynamic `AND`/`OR` query:

1. **Rewrite the business rule as a parenthesized expression**; identify which branches must hold simultaneously and which are alternatives.
2. **Place mandatory access conditions at the outermost `AND` level**. Never allow an `OR` branch to bypass tenant or authorization checks.
3. **Use `IN` when `OR` only compares one field against multiple values**, after checking for an empty list.
4. **Add optional conditions only when actually supplied**, without confusing DTO `null` with JSON `NULL`.
5. **Inspect the executed SQL++ statement**, especially when combining multiple `QueryCriteria` and nested `OR` branches.
6. **Bind values through the API**, control field and bucket/scope/collection names, and cap complexity if users can build filter trees.
7. **Test both matching and non-matching branches**, including other tenants, missing fields, time boundaries, and pagination.
8. **Measure `EXPLAIN` with representative data** before choosing or modifying indexes.

## 9. Practice Exercises

**Exercise 1 — Fix the parentheses:** Given the query:

```sql
WHERE tenantId = $tenantId
  AND status = "PAID"
  OR status = "SHIPPED"
  AND priority = "HIGH"
```

Rewrite it so that every order belongs to the right tenant, and an order is selected when it is `PAID` **or** both `SHIPPED` and `HIGH`.

**Reference answer:**

```sql
WHERE tenantId = $tenantId
  AND (
        status = "PAID"
        OR (status = "SHIPPED" AND priority = "HIGH")
      )
```

**Exercise 2 — Replace OR with IN:** Write `QueryCriteria` for `tenantId = T AND (status = PAID OR status = SHIPPED OR status = DELIVERED)`. You can use `where("tenantId").is(T).and("status").in("PAID", "SHIPPED", "DELIVERED")`.

**Exercise 3 — Test a tenant leak bug:** Create two documents with status PAID belonging to two different tenants, plus a NEW/HIGH document belonging to the second tenant. Prove that the fixed query returns only the current tenant's data.

**Exercise 4 — Empty filter set:** An API accepts `statuses=[]`. Explicitly specify whether the result should be all orders in the tenant or no orders at all, then implement and test according to that decision.

## 10. Key Takeaways and References

Read a complex query as **a logic tree**: `AND` represents constraints that must all hold, `OR` represents alternative branches, and parentheses define scope. In Spring Data Couchbase, `QueryCriteria` helps assemble conditions in Java code; when multi-level nesting is hard to verify, parameterized SQL++ with explicit parentheses captures the business intent reliably. Access-control correctness must always be tested alongside performance.

Official documentation:

- [Spring Data Couchbase — `QueryCriteria` API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/query/QueryCriteria.html).
- [Spring Data Couchbase — `Query` API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/core/query/Query.html).
- [Spring Data Couchbase — Repository query methods](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html).
- [Couchbase SQL++ — Operator precedence](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/operators.html).
- [Couchbase SQL++ — Logical operators and four-valued logic](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/logicalops.html).
- [Couchbase SQL++ — Parameterized queries](https://docs.couchbase.com/server/current/n1ql/n1ql-intro/queriesandresults.html).
