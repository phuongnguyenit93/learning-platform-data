# Building Conditions, JOINs, and Write Operations with the DSL

In this lesson, DSL refers to the **MyBatis Dynamic SQL** library API: tables, columns, conditions, and statements are represented as Java objects. This library differs from the `org.apache.ibatis.jdbc.SQL` string builder in MyBatis core. Projects must declare the MyBatis Dynamic SQL dependency and pick a version compatible with their JDK and MyBatis versions.

The DSL helps assemble queries from structured components and renders them into SQL with MyBatis-compatible parameters. It does not execute queries automatically, create tables, or replace designing keys, indexes, transactions, or result mappings. This lesson progresses from table/column modeling to conditions, JOINs, and `INSERT`, `UPDATE`, and `DELETE` operations.

## 1. Flow from DSL to Mapper

```text
Table/column objects + business values
    -> DSL builds statement model
    -> build()
    -> render(RenderingStrategies.MYBATIS3)
    -> StatementProvider containing SQL and bind data
    -> Mapper using SqlProviderAdapter
    -> MyBatis executes and maps results
```

Common statement output types:

| Operation | Rendered Statement Type |
|---|---|
| SELECT | `SelectStatementProvider` |
| Single-row INSERT | `InsertStatementProvider<T>` |
| UPDATE | `UpdateStatementProvider` |
| DELETE | `DeleteStatementProvider` |

Do not extract only the SQL string from the statement and discard the parameter object. Rendered placeholders require the accompanying data for MyBatis to bind correctly.

DSL functions in the examples are imported via:

```java
import static org.mybatis.dynamic.sql.SqlBuilder.*;
```

The examples choose explicit Java syntax and avoid pre-generated CRUD helpers so readers can directly observe each query component.

## 2. Modeling Tables and Columns

Suppose there are two tables:

```text
purchase_order
  tenant_id, id, customer_id, status, note, total, version

customer
  tenant_id, id, name
```

Order and customer identifiers are scoped within a tenant. Joining them requires keeping both tenant and customer IDs.

```java
package com.example.orders;

import java.math.BigDecimal;
import java.sql.JDBCType;
import org.mybatis.dynamic.sql.AliasableSqlTable;
import org.mybatis.dynamic.sql.SqlColumn;

public final class OrderSqlSupport {
    public static final Orders orders = new Orders();
    public static final Customers customers = new Customers();

    private OrderSqlSupport() {}

    public static final class Orders extends AliasableSqlTable<Orders> {
        public final SqlColumn<Long> tenantId = column("tenant_id", JDBCType.BIGINT);
        public final SqlColumn<Long> id = column("id", JDBCType.BIGINT);
        public final SqlColumn<Long> customerId = column("customer_id", JDBCType.BIGINT);
        public final SqlColumn<String> status = column("status", JDBCType.VARCHAR);
        public final SqlColumn<String> note = column("note", JDBCType.VARCHAR);
        public final SqlColumn<BigDecimal> total = column("total", JDBCType.DECIMAL);
        public final SqlColumn<Long> version = column("version", JDBCType.BIGINT);

        public Orders() {
            super("purchase_order", Orders::new);
        }
    }

    public static final class Customers extends AliasableSqlTable<Customers> {
        public final SqlColumn<Long> tenantId = column("tenant_id", JDBCType.BIGINT);
        public final SqlColumn<Long> id = column("id", JDBCType.BIGINT);
        public final SqlColumn<String> name = column("name", JDBCType.VARCHAR);

        public Customers() {
            super("customer", Customers::new);
        }
    }
}
```

`SqlColumn<Long>` carries the column's Java type, SQL column name, and JDBC metadata. These objects avoid repeating column names in every query, but do not check whether the real database already has the matching columns. Mistyped names or types still need to be caught by integration testing.

This modeling style follows the [MyBatis Dynamic SQL database objects documentation](https://mybatis.org/mybatis-dynamic-sql/docs/databaseObjects.html).

Subsequent DSL snippets also use:

```java
import static com.example.orders.OrderSqlSupport.orders;
import static com.example.orders.OrderSqlSupport.customers;
import org.mybatis.dynamic.sql.render.RenderingStrategies;
```

## 3. Structured Conditions and Optional Conditions

A query by tenant and status:

```java
SelectStatementProvider statement = select(orders.id, orders.status, orders.total)
        .from(orders)
        .where(orders.tenantId, isEqualTo(tenantId))
        .and(orders.status, isEqualTo("PAID"))
        .build()
        .render(RenderingStrategies.MYBATIS3);
```

Here `tenantId` is a value already validated as non-null and valid. The DSL distinguishes the column object `orders.tenantId` from the value `tenantId`, and the renderer generates placeholders.

Common conditions:

| Requirement | Expression |
|---|---|
| Equal to a value | `isEqualTo(value)` |
| Greater than or equal to | `isGreaterThanOrEqualTo(value)` |
| Within a range | `isBetween(from).and(to)` |
| In a set | `isIn(values)` |
| Pattern match | `isLike(pattern)` |
| Column is null | `isNull()` |
| Column is not null | `isNotNull()` |

For optional filters, use `WhenPresent` functions matching the contract:

```java
SelectStatementProvider statement = select(orders.id, orders.status, orders.total)
        .from(orders)
        .where(orders.tenantId, isEqualTo(tenantId))
        .and(orders.status, isEqualToWhenPresent(statusFilter))
        .and(orders.total, isGreaterThanOrEqualToWhenPresent(minimumTotal))
        .build()
        .render(RenderingStrategies.MYBATIS3);
```

If `statusFilter` is null, the status condition does not render. That differs from finding rows with `status IS NULL`. The tenant condition must not use `WhenPresent`, because it is a mandatory scope.

`isLike` does not automatically add `%` according to search intent. You can pass a prepared pattern or use the condition's `map` operation to build the pattern per your search policy. If `%` and `_` need to be treated as literal characters, handle wildcard escaping appropriately.

Details on conditions and optionality are described in the [Where Conditions documentation](https://mybatis.org/mybatis-dynamic-sql/docs/conditions.html).

## 4. Grouping AND/OR to Avoid Widening Query Scope

Finding a tenant's orders with status `NEW` or `PAID` requires grouping:

```sql
WHERE tenant_id = ?
  AND (status = ? OR status = ?)
```

The DSL can express that grouping using sub-criteria:

```java
SelectStatementProvider statement = select(orders.id, orders.status)
        .from(orders)
        .where(orders.tenantId, isEqualTo(tenantId))
        .and(orders.status, isEqualTo("NEW"),
                or(orders.status, isEqualTo("PAID")))
        .build()
        .render(RenderingStrategies.MYBATIS3);
```

Do not turn this into an outer `OR` branch that lets `PAID` orders from other tenants match as well. The DSL helps describe grouping structure, while the author remains responsible for Boolean logic.

When verifying, include data from another tenant with matching statuses to catch improper grouping. A single-tenant test dataset will not expose this bug.

Combined condition structures are covered in the [WHERE clause documentation](https://mybatis.org/mybatis-dynamic-sql/docs/whereClauses.html).

## 5. JOIN: Comparing Column to Column and Preserving Composite Keys

Querying orders along with customer names:

```java
SelectStatementProvider statement = select(
            orders.id.as("order_id"),
            orders.status.as("order_status"),
            orders.total.as("order_total"),
            customers.name.as("customer_name"))
        .from(orders, "o")
        .leftJoin(customers, "c")
        .on(orders.customerId, isEqualTo(customers.id))
        .and(orders.tenantId, isEqualTo(customers.tenantId))
        .where(orders.tenantId, isEqualTo(tenantId))
        .and(orders.status, isEqualToWhenPresent(statusFilter))
        .orderBy(sortColumn("order_id").descending())
        .build()
        .render(RenderingStrategies.MYBATIS3);
```

There are two kinds of comparisons in one query:

```text
ON    : column customer_id = column id
WHERE : column tenant_id = value tenantId
```

Columns used in `JOIN` do not become bound values. Business values in `WHERE` are still bound. The renderer applies aliases `o` and `c` according to each column's owning table.

`leftJoin` retains orders even without a matching customer. If you only want orders with a customer, use `join` (i.e., `INNER JOIN`). Adding a condition on customer name inside `WHERE` can exclude orders without a matching customer; `ON`/`WHERE` placement retains standard SQL semantics.

The alias `order_id` is used for sorting to avoid ambiguity because both tables have an `id` column. For other sort options, choose from source-controlled columns/aliases rather than accepting raw fragments from a request.

DSL-generated JOINs do not automatically group multiple SQL rows into a Java graph. Joining a one-to-many child table can multiply parent rows; obtaining collections requires an appropriate result mapping or grouping step. See the [SELECT and JOIN documentation](https://mybatis.org/mybatis-dynamic-sql/docs/select.html).

## 6. Connecting Rendered Statements to a MyBatis Mapper

A simple read DTO:

```java
package com.example.orders;

import java.math.BigDecimal;

public class OrderSummary {
    private Long id;
    private String status;
    private BigDecimal total;
    private String customerName;

    public OrderSummary() {}

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public BigDecimal getTotal() { return total; }
    public void setTotal(BigDecimal total) { this.total = total; }
    public String getCustomerName() { return customerName; }
    public void setCustomerName(String customerName) { this.customerName = customerName; }
}
```

Read and write Mapper:

```java
package com.example.orders;

import java.util.List;
import org.apache.ibatis.annotations.DeleteProvider;
import org.apache.ibatis.annotations.InsertProvider;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.SelectProvider;
import org.apache.ibatis.annotations.UpdateProvider;
import org.mybatis.dynamic.sql.delete.render.DeleteStatementProvider;
import org.mybatis.dynamic.sql.insert.render.InsertStatementProvider;
import org.mybatis.dynamic.sql.select.render.SelectStatementProvider;
import org.mybatis.dynamic.sql.update.render.UpdateStatementProvider;
import org.mybatis.dynamic.sql.util.SqlProviderAdapter;

public interface OrderDslMapper {
    @SelectProvider(type = SqlProviderAdapter.class, method = "select")
    @Results(id = "orderSummaryMap", value = {
        @Result(column = "order_id", property = "id", id = true),
        @Result(column = "order_status", property = "status"),
        @Result(column = "order_total", property = "total"),
        @Result(column = "customer_name", property = "customerName")
    })
    List<OrderSummary> selectMany(SelectStatementProvider statement);

    @InsertProvider(type = SqlProviderAdapter.class, method = "insert")
    int insert(InsertStatementProvider<OrderRecord> statement);

    @UpdateProvider(type = SqlProviderAdapter.class, method = "update")
    int update(UpdateStatementProvider statement);

    @DeleteProvider(type = SqlProviderAdapter.class, method = "delete")
    int delete(DeleteStatementProvider statement);
}
```

`SqlProviderAdapter` is the library's adapter for feeding rendered SQL into MyBatis. Methods receive statement providers directly, not arbitrary SQL strings sent by callers outside the application.

Do not add `@Param` prefixes arbitrarily to these signatures without adjusting the corresponding mechanism. Statement providers already carry the library's parameter contract; wrapping them differently can cause placeholders to stop resolving.

Result mapping remains a separate responsibility. For complex object graphs, you can reference an XML result map via `@ResultMap`; choosing the DSL to generate SQL does not require placing every result structure in annotations.

## 7. INSERT: Mapping Columns to Record Properties

Example using Java 17 and an immutable record for input that already includes its key:

```java
package com.example.orders;

import java.math.BigDecimal;

public record OrderRecord(
        Long tenantId,
        Long id,
        Long customerId,
        String status,
        String note,
        BigDecimal total,
        Long version) {
}
```

Building a single-row insert statement:

```java
OrderRecord row = new OrderRecord(
        10L, 1001L, 200L, "DRAFT", null,
        new BigDecimal("450000"), 0L);

InsertStatementProvider<OrderRecord> statement = insert(row)
        .into(orders)
        .map(orders.tenantId).toProperty("tenantId")
        .map(orders.id).toProperty("id")
        .map(orders.customerId).toProperty("customerId")
        .map(orders.status).toProperty("status")
        .map(orders.note).toProperty("note")
        .map(orders.total).toProperty("total")
        .map(orders.version).toProperty("version")
        .build()
        .render(RenderingStrategies.MYBATIS3);

int rows = mapper.insert(statement);
```

Here the key is supplied by the application; do not expect the framework to mutate the record to assign a new key. If the schema uses auto-generated keys and needs to populate the input back, choose a model capable of receiving the key along with appropriate generated-key configuration, typically with a path like `row.id` on a single-row insert provider.

`toProperty("note")` binds the property's value, including null if the schema allows it. If you want to omit the column when null so the database applies its default, use conditional mapping such as `toPropertyWhenPresent("note", row::note)`. Those two approaches do not have the same meaning.

Property names in `toProperty` are still strings that must match the record model. The DSL reduces repeated column names, not all Java naming mistakes. See the [INSERT documentation](https://mybatis.org/mybatis-dynamic-sql/docs/insert.html).

## 8. UPDATE: Setting Bound Values and Preserving Identifying Conditions

Suppose the following inputs have been validated: `tenantId` and `orderId` are non-null and valid; `expectedVersion` is non-negative; `nextStatus` is a business-accepted status.

```java
UpdateStatementProvider statement = update(orders)
        .set(orders.status).equalTo(nextStatus)
        .set(orders.version).equalToConstant("version + 1")
        .where(orders.tenantId, isEqualTo(tenantId))
        .and(orders.id, isEqualTo(orderId))
        .and(orders.version, isEqualTo(expectedVersion))
        .build()
        .render(RenderingStrategies.MYBATIS3);

int rows = mapper.update(statement);
```

`equalTo(nextStatus)` binds data. `equalToConstant("version + 1")` inserts a fixed SQL expression defined in source code. Do not replace a constant expression with an arbitrary string from a request, because constant methods are not a value-binding mechanism.

SQL meaning:

```sql
UPDATE purchase_order
SET status = ?, version = version + 1
WHERE tenant_id = ? AND id = ? AND version = ?
```

Under standard execution, `rows == 1` indicates one matching row was updated. `rows == 0` may mean the record does not exist, belongs to a different tenant, or the version changed; the service must choose how to respond per business rules.

Different `SET` options:

| Value-Setting Method | Meaning |
|---|---|
| `equalTo(value)` | Assigns value via a bound parameter |
| `equalToWhenPresent(value)` | Only adds assignment when value is non-null |
| `equalToNull()` | Explicitly writes SQL NULL |
| `equalToConstant(fragment)` | Inserts a fixed SQL fragment |

`equalToWhenPresent(null)` does not clear the column's value. For a three-state PATCH, distinguish absent field, valued field, and explicitly cleared field. Also reject empty update requests if the contract disallows them, even when the statement still has a version increment.

Update details are covered in the [Update Statements documentation](https://mybatis.org/mybatis-dynamic-sql/docs/update.html).

## 9. DELETE: Always Specify the Operation's Scope of Impact

Example deleting an order still in `DRAFT` at the exact version:

```java
DeleteStatementProvider statement = deleteFrom(orders)
        .where(orders.tenantId, isEqualTo(tenantId))
        .and(orders.id, isEqualTo(orderId))
        .and(orders.version, isEqualTo(expectedVersion))
        .and(orders.status, isEqualTo("DRAFT"))
        .build()
        .render(RenderingStrategies.MYBATIS3);

int rows = mapper.delete(statement);
```

Mandatory identifiers must be validated beforehand. Do not replace `isEqualTo(orderId)` with `isEqualToWhenPresent(orderId)` just to avoid handling null input: if the ID condition is omitted while tenant remains, the statement could affect every eligible record in that tenant.

The library has a mechanism that detects when a `WHERE` clause was declared yet none of its conditions rendered, typically throwing `NonRenderingWhereClauseException` under default configuration. However, that does not prove the remaining conditions narrow the scope enough for business rules. If only the ID condition is dropped while the tenant `WHERE` remains, do not expect this mechanism to block it for you.

A statement that declares no `WHERE` clause at all can also be an intentional full-table operation. Therefore, do not treat the DSL as an automatic guard for all write operations. See the library's [exceptions documentation](https://mybatis.org/mybatis-dynamic-sql/docs/exceptions.html) and [DELETE](https://mybatis.org/mybatis-dynamic-sql/docs/delete.html).

Constraints, cascades, and permissions are still governed by the schema and business workflows. Calling `delete` does not traverse a Java object graph to delete child objects automatically.

## 10. Empty Lists, Nulls, and Non-Rendering Conditions

For `IN` conditions, distinguish the contract clearly:

```java
.where(orders.id, isIn(orderIds))
```

versus:

```java
.where(orders.id, isInWhenPresent(orderIds))
```

In modern versions, an empty collection passed to a standard `IN` condition is rejected rather than generating `IN ()`. A `WhenPresent` condition can skip rendering when input is null or empty. Skipping the condition may fit optional search filters, whereas it is wrong for the target record set of a write operation.

If an empty list means "no records to process", return an empty result or skip calling the Mapper in the application layer. Do not silently reinterpret it as "do not filter by id".

For null, choose explicitly one of these meanings:

- Null is invalid input: reject before building the statement.
- Null means no filter requested: use a `WhenPresent` condition.
- Null is the value to search for: use `isNull()`.
- Null is the value to write: use an appropriate null assignment.

These decisions belong to the data contract and cannot be inferred solely from column types or DSL method names.

## 11. Retaining Control Over SQL, Transactions, and Results

The DSL provides a typed model for many operations, yet still has boundaries:

- It does not prove a `JOIN` has the right cardinality for the return model.
- It does not automatically inject tenant, version, or caller-permission conditions.
- It does not create indexes or choose execution plans.
- It does not guarantee every rendered syntax is supported by the target database.
- It does not replace Spring's transaction manager or the `SqlSession` lifecycle.

Write statements belonging to the same use case must be coordinated within an appropriate transaction. With `ExecutorType.BATCH`, execution and result retrieval timing may shift to flush; do not apply single-row count checks immediately after each call as with the normal executor.

When querying a one-to-many join, paginating by SQL rows can differ from paginating by parent objects. If an object graph is needed, result maps or key-set fetching strategies must be designed alongside the SQL.

## 12. Verifying DSL Statements Before and After Execution

Check at two layers:

```text
Rendered statement
  -> SQL structure, parameters, column set, and conditions match intent.

Real Mapper execution
  -> Database accepts syntax, binds right types, returns/writes right data.
```

Meaningful test scenarios:

| Scenario | Outcome to Verify |
|---|---|
| Optional filter null | Matching condition omitted, tenant remains |
| NEW or PAID group | Does not fetch orders from another tenant |
| Two tenants with customers sharing an ID | JOIN only matches within the same tenant |
| No matching customer | LEFT JOIN keeps the order with null customer name |
| INSERT with null note | Distinguishes binding null vs omitting column for default |
| UPDATE with matching version | Updates the right row, version increments |
| UPDATE with stale version | Newer data is not overwritten |
| DELETE missing id | Rejected before building a broader operation |
| Empty IN list | Behavior follows use-case policy |
| Value containing quotes | Remains bound data |
| Rolled-back transaction | No unintended committed changes |

Do not depend on auto-generated parameter names like `p1` or `p2` from a specific example. Verify the correspondence between values and placeholders in the statement provider, and verify behavior on a real database. Simply seeing plausible-looking SQL text does not guarantee binding and result mapping are right.

The DSL is valuable when tables, columns, and joins can be expressed as reusable Java components. Practical value comes from preserving the exact meaning of conditions, join keys, and write scopes, then connecting rendered statements with MyBatis's consistent parameter, transaction, and mapping mechanisms.