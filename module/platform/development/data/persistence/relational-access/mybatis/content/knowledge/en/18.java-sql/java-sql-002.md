# Creating SELECT, JOIN, WHERE, and ORDER BY with the SQL Builder

MyBatis's `org.apache.ibatis.jdbc.SQL` class helps build an SQL statement piece by piece. Instead of manually concatenating commas, adding the `WHERE` keyword, or joining `AND`, the application calls methods such as `SELECT`, `LEFT_OUTER_JOIN`, `WHERE`, and `ORDER_BY`, then obtains the final string with `toString()`.

The builder organizes **SQL structure**; it does not open connections, read schemas, or bind parameters. The generated statement still must be parsed and executed by MyBatis or an appropriate execution mechanism. This lesson uses the builder inside a SQL Provider to keep the relationship clear between the Java query, placeholders, and result objects.

## 1. Starting with a Simple SELECT

```java
import org.apache.ibatis.jdbc.SQL;

String sql = new SQL()
        .SELECT("o.id", "o.status", "o.total")
        .FROM("purchase_order o")
        .WHERE("o.tenant_id = #{tenantId}")
        .ORDER_BY("o.id ASC")
        .toString();
```

Equivalent result:

```sql
SELECT o.id, o.status, o.total
FROM purchase_order o
WHERE o.tenant_id = #{tenantId}
ORDER BY o.id ASC
```

At this step, `#{tenantId}` is still a MyBatis placeholder. Only when the statement is processed by MyBatis does it become `?` along with a bound value in a prepared statement.

Do not send a string still containing `#{...}` directly to JDBC and expect the driver to understand MyBatis syntax. If using plain JDBC, you need a `?` contract and separate parameter binding.

The examples use the instance-based `SQL` class rather than the deprecated `SqlBuilder`/`SelectBuilder` APIs. See the [MyBatis SQL Builder documentation](https://mybatis.org/mybatis-3/statement-builders.html).

## 2. SELECT Adds Columns, Does Not Map Objects Automatically

You can add column lists in one call or across multiple calls:

```java
SQL sql = new SQL()
        .SELECT("o.id AS order_id", "o.status AS order_status")
        .SELECT("o.total AS order_total")
        .FROM("purchase_order o");
```

Subsequent `SELECT` calls append to the existing list rather than replacing it. Do not add trailing commas to fragments just to prepare for the next call; the builder manages item separators.

Column aliases help establish a clear result contract:

```text
order_id     -> orderId
order_status -> status
order_total  -> total
```

The builder does not automatically know the Java names on the right-hand side. If returning a DTO, the Mapper still needs compatible auto-mapping or explicit result mapping.

For multi-table queries, list the required columns explicitly instead of `SELECT *`. This avoids column name collisions and reduces coupling to schema changes. Computed expressions can also be placed in `SELECT`, though the expression's semantics and syntax remain the author's responsibility.

If `DISTINCT` is needed, you can use `SELECT_DISTINCT`. However, adding `DISTINCT` to hide multiplied rows caused by an incorrect join does not substitute for understanding the query's relationships and cardinality.

## 3. JOIN Must Explicitly Declare Tables and ON Conditions

Suppose data belongs to multiple tenants:

```text
purchase_order
  tenant_id, id, customer_id, status, total, created_at

customer
  tenant_id, id, name
```

In this example, customer identifiers are scoped within each tenant. The join condition must include both tenant and customer ID:

```java
SQL sql = new SQL()
        .SELECT("o.id AS order_id", "c.name AS customer_name")
        .FROM("purchase_order o")
        .LEFT_OUTER_JOIN(
            "customer c ON c.tenant_id = o.tenant_id "
            + "AND c.id = o.customer_id")
        .WHERE("o.tenant_id = #{tenantId}");
```

If you only write `c.id = o.customer_id`, a customer with the same ID in another tenant could corrupt the result or multiply rows. The builder does not infer foreign key constraints to fill in missing parts.

| Method | Generated Relationship Fragment |
|---|---|
| `JOIN(...)` | Standard `JOIN` |
| `INNER_JOIN(...)` | `INNER JOIN` |
| `LEFT_OUTER_JOIN(...)` | `LEFT OUTER JOIN` |
| `RIGHT_OUTER_JOIN(...)` | `RIGHT OUTER JOIN` |

The argument holds the part after the join keyword, such as `customer c ON ...`; do not prepend `LEFT OUTER JOIN` inside the argument to `LEFT_OUTER_JOIN`.

Choose the join type according to data semantics:

- `INNER_JOIN` keeps only orders with a matching customer record.
- `LEFT_OUTER_JOIN` keeps orders even when no customer matches, and customer columns may be null.

The join syntax must also be supported by the target database. The builder does not rewrite a join type into an equivalent form for a database management system that does not support it.

### Does a Condition on the Right Table Belong in ON or WHERE?

These two statements do not have the same meaning:

```sql
-- Keep orders; only match customers with the matching name.
LEFT JOIN customer c
  ON c.tenant_id = o.tenant_id
 AND c.id = o.customer_id
 AND c.name = ?
```

```sql
-- Filter results after the join; orders without a matching c.name are excluded.
LEFT JOIN customer c
  ON c.tenant_id = o.tenant_id
 AND c.id = o.customer_id
WHERE c.name = ?
```

Do not move a condition from `ON` to `WHERE` just to put every filter into the same builder method. Condition placement is part of SQL logic.

## 4. Consecutive WHERE Calls Combine with AND

```java
SQL sql = new SQL()
        .SELECT("o.id")
        .FROM("purchase_order o")
        .WHERE("o.tenant_id = #{tenantId}")
        .WHERE("o.status = #{status}")
        .WHERE("o.total >= #{minimumTotal}");
```

Meaning:

```sql
WHERE o.tenant_id = ?
  AND o.status = ?
  AND o.total >= ?
```

Do not start fragments with `WHERE` or `AND` in individual calls:

```java
// Avoid: the builder already manages keywords and conjunctions.
sql.WHERE("AND o.status = #{status}");
```

To add dynamic conditions, use Java logic:

```java
if (query.getStatus() != null) {
    sql.WHERE("o.status = #{query.status}");
}
if (query.getMinimumTotal() != null) {
    sql.WHERE("o.total >= #{query.minimumTotal}");
}
```

Checking for null decides whether the condition appears. It does not mean an SQL `= NULL` comparison. If business logic requires finding rows where a column is null, generate the corresponding `IS NULL` condition with an input that explicitly expresses that requirement.

For scope conditions such as tenant, do not make them optional filters. Invalid tenant inputs must be rejected rather than generating a query missing the condition.

## 5. AND/OR Grouping Must Match Business Intent

The builder provides `OR()` to separate condition groups, but it does not automatically know which groups belong inside parentheses.

Suppose you need to find a tenant's orders with status `NEW` or `PAID`. The intent is:

```sql
WHERE o.tenant_id = ?
  AND (o.status = 'NEW' OR o.status = 'PAID')
```

Clear form for a fixed group:

```java
sql.WHERE("o.tenant_id = #{tenantId}");
sql.WHERE("(o.status = 'NEW' OR o.status = 'PAID')");
```

An error-prone approach is adding the tenant and first status, calling `OR()`, and then adding the second status:

```java
sql.WHERE("o.tenant_id = #{tenantId}");
sql.WHERE("o.status = 'NEW'");
sql.OR();
sql.WHERE("o.status = 'PAID'");
```

That grouping carries a meaning like:

```sql
WHERE (o.tenant_id = ? AND o.status = 'NEW')
   OR (o.status = 'PAID')
```

It can include `PAID` orders from other tenants. This is a logic bug, not a comma or keyword issue that the builder can fix automatically.

For small groups, a parenthesized fragment with placeholders is easy to verify:

```java
sql.WHERE("(o.status = #{firstStatus} OR o.status = #{secondStatus})");
```

Do not concatenate status values directly from input into the fragment. For more complex Boolean logic, verify results across data combinations and consider alternative expressions if nested parentheses become hard to follow.

## 6. ORDER BY Appends Sort Items, Does Not Bind Column Names

```java
sql.ORDER_BY("o.created_at DESC");
sql.ORDER_BY("o.id DESC");
```

The two calls generate a sort list equivalent to:

```sql
ORDER BY o.created_at DESC, o.id DESC
```

The `id` column acts as a tie-breaker when multiple records share the same creation timestamp. This is especially useful when deterministic result ordering is required or when preparing pagination.

Do not use a value placeholder as a column name:

```java
// Do not build ORDER BY from a caller-supplied identifier.
sql.ORDER_BY("#{sortColumn}");
```

Nor should you pass an arbitrary sort string from a request straight into `ORDER_BY`. The builder accepts an SQL fragment; it does not check whether that is an allowed column name.

An enum provides an easily controlled contract:

```java
package com.example.orders;

public enum OrderSort {
    NEWEST,
    TOTAL_DESC,
    CUSTOMER_NAME
}
```

The provider translates this choice into fixed fragments. If you also want an optional ascending/descending direction, map that choice to code-controlled `ASC`/`DESC` rather than concatenating raw strings from the request.

Null ordering varies across databases. When sorting by a customer name that may be missing after a `LEFT JOIN`, choose an explicit policy, such as using a fixed `CASE` expression to place nulls last as shown in the full example below.

## 7. Complete Example: Searching Orders with Join, Filters, and Sorting

### 7.1. Input Object

```java
package com.example.orders;

import java.math.BigDecimal;

public final class OrderSearch {
    private final Long tenantId;
    private final String status;
    private final BigDecimal minimumTotal;
    private final OrderSort sort;

    public OrderSearch(Long tenantId, String status,
                       BigDecimal minimumTotal, OrderSort sort) {
        if (tenantId == null || tenantId <= 0) {
            throw new IllegalArgumentException("Tenant không hợp lệ");
        }
        if (minimumTotal != null && minimumTotal.signum() < 0) {
            throw new IllegalArgumentException("Tổng tiền tối thiểu không hợp lệ");
        }
        this.tenantId = tenantId;
        this.status = status;
        this.minimumTotal = minimumTotal;
        this.sort = sort == null ? OrderSort.NEWEST : sort;
    }

    public Long getTenantId() { return tenantId; }
    public String getStatus() { return status; }
    public BigDecimal getMinimumTotal() { return minimumTotal; }
    public OrderSort getSort() { return sort; }
}
```

### 7.2. Provider

```java
package com.example.orders;

import java.util.Objects;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.jdbc.SQL;

public final class OrderSqlProvider {
    private OrderSqlProvider() {}

    public static String search(@Param("query") OrderSearch query) {
        Objects.requireNonNull(query, "Thiếu điều kiện tìm kiếm");

        SQL sql = new SQL()
                .SELECT("o.id AS order_id")
                .SELECT("o.status AS order_status")
                .SELECT("o.total AS order_total")
                .SELECT("c.name AS customer_name")
                .FROM("purchase_order o")
                .LEFT_OUTER_JOIN(
                    "customer c ON c.tenant_id = o.tenant_id "
                    + "AND c.id = o.customer_id")
                .WHERE("o.tenant_id = #{query.tenantId}");

        if (query.getStatus() != null) {
            sql.WHERE("o.status = #{query.status}");
        }
        if (query.getMinimumTotal() != null) {
            sql.WHERE("o.total >= #{query.minimumTotal}");
        }

        switch (query.getSort()) {
            case TOTAL_DESC:
                sql.ORDER_BY("o.total DESC", "o.id DESC");
                break;
            case CUSTOMER_NAME:
                sql.ORDER_BY(
                    "CASE WHEN c.name IS NULL THEN 1 ELSE 0 END",
                    "c.name ASC",
                    "o.id ASC");
                break;
            case NEWEST:
                sql.ORDER_BY("o.created_at DESC", "o.id DESC");
                break;
            default:
                throw new IllegalArgumentException("Cách sắp xếp chưa được hỗ trợ");
        }
        return sql.toString();
    }
}
```

In this method, user input only determines whether filter branches appear and which sort option is used. Filter values remain inside placeholders. Table names, column names, and `ORDER BY` fragments are all determined by source code.

### 7.3. Result Model

```java
package com.example.orders;

import java.math.BigDecimal;

public class OrderRow {
    private Long orderId;
    private String status;
    private BigDecimal total;
    private String customerName;

    public OrderRow() {}

    public Long getOrderId() { return orderId; }
    public void setOrderId(Long orderId) { this.orderId = orderId; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public BigDecimal getTotal() { return total; }
    public void setTotal(BigDecimal total) { this.total = total; }
    public String getCustomerName() { return customerName; }
    public void setCustomerName(String customerName) { this.customerName = customerName; }
}
```

`customerName` is allowed to be null because the query retains orders without a matching customer.

### 7.4. Mapper

```java
package com.example.orders;

import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.SelectProvider;

public interface OrderMapper {
    @SelectProvider(type = OrderSqlProvider.class, method = "search")
    @Results(id = "orderRowMap", value = {
        @Result(column = "order_id", property = "orderId", id = true),
        @Result(column = "order_status", property = "status"),
        @Result(column = "order_total", property = "total"),
        @Result(column = "customer_name", property = "customerName")
    })
    List<OrderRow> search(@Param("query") OrderSearch query);
}
```

The provider receives the object under the name `query`, and placeholders use `query.tenantId`, `query.status`, and `query.minimumTotal`. Names must match the Mapper parameter structure. The builder does not add or remove this prefix automatically.

Invocation:

```java
OrderSearch query = new OrderSearch(
        10L, "PAID", new BigDecimal("500000"), OrderSort.TOTAL_DESC);
List<OrderRow> rows = orderMapper.search(query);
```

After MyBatis parses it, the SQL takes the form:

```sql
SELECT o.id AS order_id,
       o.status AS order_status,
       o.total AS order_total,
       c.name AS customer_name
FROM purchase_order o
LEFT OUTER JOIN customer c
  ON c.tenant_id = o.tenant_id AND c.id = o.customer_id
WHERE o.tenant_id = ?
  AND o.status = ?
  AND o.total >= ?
ORDER BY o.total DESC, o.id DESC
```

## 8. The Builder Does Not Resolve JOIN Cardinality Automatically

The main example assumes an order matches at most one customer by the tenant/id key pair. If you switch to joining `order_line`, an order with three line items can appear three times in the SQL result set.

`SELECT` and `JOIN` do not automatically collapse those three rows into a single `OrderRow` with a child list. You may need:

- A projection tailored to each result row.
- Aggregation matching business semantics.
- A nested result map with parent/child identifiers.
- Querying by a set of keys and grouping results in the application layer.

Do not add `DISTINCT` mechanically. If child columns differ, rows may still differ; if you drop child columns to make `DISTINCT` work, the query takes on a different contract.

Similarly, if you add a row limit to a one-to-many join query, the SQL row count does not inherently equal the number of parent objects to return. Pagination must be designed around the right data unit.

## 9. Limits to Remember When Using the Builder

| Builder Assists With | Application Must Still Decide |
|---|---|
| Assembling SELECT columns | Which columns to fetch and which aliases match the mapping |
| Generating JOIN fragments | Join type, join keys, and cardinality |
| Joining WHERE conditions | Null rules, mandatory conditions, and AND/OR grouping |
| Building the ORDER BY list | Allowed sort options and tie-breaker ordering |
| Returning an SQL string | Binding, execution, transactions, and result mapping |

The `SQL` class is not an ORM that infers relationships, nor is it a schema validator. Mistyping `o.totla` instead of `o.total` still compiles in Java and fails only when the database executes the statement.

This core builder also differs from the MyBatis Dynamic SQL library, which has its own DSL. Do not expect every string fragment written in `org.apache.ibatis.jdbc.SQL` to be type-checked like a structured column model.

Do not use a mutable builder as a shared field or reuse it after adding conditions for a previous request. Creating a local instance ensures each query keeps only the columns, joins, conditions, and sorting for that invocation.

## 10. Verifying with Real Data and SQL

Scenarios that should be verified against a real registered Mapper:

| Scenario | What to Verify |
|---|---|
| No optional filters | Tenant remains present, default sort applies |
| Status only | No unintended minimum total condition added |
| minimumTotal only | Correct `>=` operator and decimal type used |
| Both filters | Combined with AND as contracted |
| Two tenants with customers sharing an ID | JOIN does not match across tenants |
| Order without a matching customer | LEFT JOIN keeps the row, customerName is null |
| Two orders with equal total | Tie-breaker `id` keeps ordering deterministic |
| CUSTOMER_NAME selected | Nulls follow chosen policy, equal names have tie-breaker |
| NEW or PAID group | Does not match orders from other tenants due to wrong OR grouping |
| Alias changed | Mapping test detects property not populated properly |

You can inspect the SQL string returned by the Provider to verify structure, then inspect `BoundSql` to confirm placeholders were parsed by MyBatis. However, string comparison alone does not prove join semantics or result ordering are correct. Test data needs other tenants, tied values, and missing relationships to expose bugs.

For performance, examine the execution plan, indexes on join/filter columns, rows scanned, and amount of data returned. The builder helps write structured statements, but it does not select indexes or make an improper join efficient.

The goal of using the SQL builder is to make query structure explicit: which columns are selected, which tables are joined, which conditions always apply, and which order is enforced. When those decisions are clear, MyBatis can handle binding and mapping consistently while the author retains full control over the SQL.