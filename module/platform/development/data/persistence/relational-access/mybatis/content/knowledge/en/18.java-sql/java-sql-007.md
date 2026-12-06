# Table and Column Modeling in MyBatis Dynamic SQL

MyBatis Dynamic SQL uses Java objects to describe tables, columns, and query components. Instead of repeating the string `app_account.id` across many places, the application can define the `app_account` table and `id` column once and reuse them across the DSL to build SELECT, INSERT, or UPDATE statements.

This model enables metadata reuse, expresses column Java types, and reduces typos when writing queries. It is not an ORM that manages entity lifecycles, does not synchronize schemas automatically, and does not eliminate the need to understand SQL.

This lesson uses Java 17, the MyBatis Dynamic SQL library, and the rendering strategy for MyBatis 3. This library is a separate dependency, not the `org.apache.ibatis.jdbc.SQL` class built into MyBatis core.

## 1. Three Foundational Components

| Component | Role |
| --- | --- |
| `SqlTable` | Describes the table name or corresponding data source in SQL |
| `SqlColumn<T>` | Describes a column, its owning table, and Java type `T`, along with metadata such as JDBC type |
| Support class | Groups table and column definitions into a shared reference point in source code |

A column definition does not hold the value of a specific row. It is metadata used to construct queries.

Example:

```text
AccountDynamicSqlSupport.account
  describes the app_account table

AccountDynamicSqlSupport.id
  describes the id column of that table, with Java type Long
```

The `account` object is not an account just read from the database. The `id` object is not an assigned ID. Real data is bound when building the statement and read back into a DTO or another result model upon execution.

```mermaid
flowchart LR
    A[SqlTable and SqlColumn] --> B[DSL builds query]
    C[Input values] --> B
    B --> D[Render for MYBATIS3]
    D --> E[SQL and parameter map]
    E --> F[Mapper via SqlProviderAdapter]
    F --> G[Result DTO]
```

## 2. Defining a Support Class for a Table

Suppose the `app_account` table has the following columns:

```text
id            BIGINT
email         VARCHAR
 display_name VARCHAR
active        BOOLEAN
manager_id    BIGINT, nullable
created_at    TIMESTAMP
```

In production schemas, there are also primary keys, unique constraints, and business constraints. The support class does not replace those constraints.

A hand-written model might look like this:

```java
package com.example.account;

import java.sql.JDBCType;
import java.time.LocalDateTime;
import org.mybatis.dynamic.sql.SqlColumn;
import org.mybatis.dynamic.sql.SqlTable;

public final class AccountDynamicSqlSupport {
    private AccountDynamicSqlSupport() {
    }

    public static final Account account = new Account();

    public static final SqlColumn<Long> id = account.id;
    public static final SqlColumn<String> email = account.email;
    public static final SqlColumn<String> displayName = account.displayName;
    public static final SqlColumn<Boolean> active = account.active;
    public static final SqlColumn<Long> managerId = account.managerId;
    public static final SqlColumn<LocalDateTime> createdAt = account.createdAt;

    public static final class Account extends SqlTable {
        public final SqlColumn<Long> id = column("id", JDBCType.BIGINT);
        public final SqlColumn<String> email = column("email", JDBCType.VARCHAR);
        public final SqlColumn<String> displayName =
                column("display_name", JDBCType.VARCHAR);
        public final SqlColumn<Boolean> active = column("active", JDBCType.BOOLEAN);
        public final SqlColumn<Long> managerId =
                column("manager_id", JDBCType.BIGINT);
        public final SqlColumn<LocalDateTime> createdAt =
                column("created_at", JDBCType.TIMESTAMP);

        public Account() {
            super("app_account");
        }
    }
}
```

The outer constants allow concise DSL code via static imports. The fields inside `Account` allow accessing columns through a specific table instance, which is especially helpful when an SQL statement uses multiple instances for a self-join.

The declaration order is also deliberate: create `account` first, then expose its column references. Do not initialize outer column fields from an uninitialized table field.

### SqlTable Does Not Inspect the Schema at Initialization

`super("app_account")` records the table name in the model. It does not open a connection and does not check whether the table exists. Similarly, `column("display_name", JDBCType.VARCHAR)` does not query metadata to verify that the column is valid.

A typo can still survive until SQL execution time. The benefit of the model is centralizing names in one place and reusing them across Java, not automatically validating the entire schema.

## 3. Understanding Generic Types and JDBCType Properly

In the definition:

```java
SqlColumn<Long> id = column("id", JDBCType.BIGINT);
```

there are two distinct pieces of information:

- `Long` is the Java type the DSL uses to represent the column's value.
- `JDBCType.BIGINT` is the column's JDBC type metadata when rendering or binding accordingly.

`JDBCType` here belongs to `java.sql`. It differs from the `org.apache.ibatis.type.JdbcType` enum commonly seen in MyBatis configuration or annotations. The two names look similar, but they are not directly interchangeable types in Java.

| Example Column | Illustrative Java Type | Illustrative JDBCType |
| --- | --- | --- |
| BIGINT key | `Long` | `BIGINT` |
| VARCHAR string | `String` | `VARCHAR` |
| DECIMAL amount | `BigDecimal` | `DECIMAL` |
| Boolean flag | `Boolean` | `BOOLEAN` |
| Timestamp without time zone in chosen model | `LocalDateTime` | `TIMESTAMP` |

This table is an illustrative modeling choice. Physical types and driver capabilities must be verified on your target database management system, especially for booleans and temporal types.

### What Generic Types Do Not Guarantee

`SqlColumn<Long>` does not guarantee that the database column is `BIGINT`, does not automatically create new `TypeHandler`s, and does not prevent every semantically invalid business comparison.

Nor does it fully encode nullability constraints, string lengths, decimal scale/precision, or valid value domains. A `SqlColumn<String>` can still be passed a string exceeding a `VARCHAR` limit if the application does not validate it, and the database will enforce its constraints accordingly.

For enums, JSON, or specialized types, appropriate conversion configuration or a `TypeHandler` may be needed. Defining the Java type is one part of the contract, not the entire JDBC conversion pipeline.

## 4. Using Tables and Columns in a SELECT

Primary imports:

```java
import static com.example.account.AccountDynamicSqlSupport.*;
import static org.mybatis.dynamic.sql.SqlBuilder.*;

import org.mybatis.dynamic.sql.render.RenderingStrategies;
import org.mybatis.dynamic.sql.select.render.SelectStatementProvider;
```

Building the statement:

```java
SelectStatementProvider statement = select(id, email, displayName)
        .from(account)
        .where(id, isEqualTo(42L))
        .build()
        .render(RenderingStrategies.MYBATIS3);
```

Each part has a clear role:

- `select(...)` selects the column objects.
- `from(account)` selects the modeled table.
- `where(id, isEqualTo(42L))` attaches a condition along with the value to bind.
- `build()` creates the complete statement model.
- `render(...)` generates the SQL and parameter structure according to the MyBatis strategy.

`SelectStatementProvider` provides:

```java
String sql = statement.getSelectStatement();
Map<String, Object> parameters = statement.getParameters();
```

The SQL takes an equivalent form:

```sql
SELECT id, email, display_name
FROM app_account
WHERE id = #{parameters.p1,jdbcType=BIGINT}
```

Rendered parameter names and representation details depend on the library version, strategy, and metadata. Do not concatenate `42` into a string and do not tie business code to internal names like `p1` unnecessarily.

### Changing Java Field Names Differs from Renaming Columns

The Java field `displayName` still describes the physical column `display_name`. Renaming the Java variable does not alter the schema, whereas changing the string inside `column(...)` points SQL to a different column name.

The support class centralizes physical name declarations, though migrations and result-mapping updates still need to be managed in sync.

## 5. Connecting Rendered Statements to a Mapper

MyBatis Dynamic SQL provides `SqlProviderAdapter` to integrate with provider annotations:

```java
package com.example.account;

import java.util.List;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.SelectProvider;
import org.mybatis.dynamic.sql.select.render.SelectStatementProvider;
import org.mybatis.dynamic.sql.util.SqlProviderAdapter;

public interface AccountMapper {
    @SelectProvider(type = SqlProviderAdapter.class, method = "select")
    @Results(id = "accountRowMap", value = {
        @Result(id = true, column = "id", property = "id"),
        @Result(column = "email", property = "email"),
        @Result(column = "display_name", property = "displayName")
    })
    List<AccountRow> selectMany(SelectStatementProvider statement);
}
```

`AccountRow` is a DTO with `id`, `email`, and `displayName` properties along with appropriate getters and setters. It holds fetched data; the support class holds table and column metadata.

Invocation:

```java
List<AccountRow> rows = mapper.selectMany(statement);
```

The adapter method accepts the rendered statement and supplies SQL to MyBatis. There is no need to write a custom provider just to reassemble the same columns and value map.

This example keeps `SelectStatementProvider` as a direct parameter per the standard integration contract. Do not wrap it in `@Param` or alter placeholder paths expecting the rendered structure to keep working without adjustments.

The Mapper must still be registered in `Configuration` or via MyBatis-Spring mapper scanning. Rendering a statement does not create a mapper proxy, open a transaction, or execute the query.

## 6. Table Aliases and Column Aliases Are Two Different Things

### 6.1. Table Aliases Identify Columns in a Query

```java
SelectStatementProvider statement = select(account.id, account.email)
        .from(account, "a")
        .where(account.id, isEqualTo(42L))
        .build()
        .render(RenderingStrategies.MYBATIS3);
```

The alias `a` attaches to the table instance in the query. The renderer uses the association between `SqlColumn` and its owning table to qualify columns appropriately in context.

Do not change the physical table name to the string `app_account a` in the support class just because one `SELECT` needs an alias. The physical name is shared metadata; the alias belongs to a single query build.

### 6.2. Column Aliases Change Labels in the ResultSet

```java
SelectStatementProvider statement = select(
            account.id.as("account_id"),
            account.email,
            account.displayName.as("account_name"))
        .from(account, "a")
        .where(account.id, isEqualTo(42L))
        .build()
        .render(RenderingStrategies.MYBATIS3);
```

At this point, the result map must read the labels `account_id`, `email`, and `account_name`. The map in the previous section expected `id`, `email`, and `display_name`, so it cannot be reused unchanged by default.

A column alias does not rename the column in the table, does not create a new Java property, and does not automatically update `@Results`. It only specifies the result label emitted by the `SELECT`.

## 7. Multiple Tables and Self-Joins

In multi-table joins, accessing columns through table instances helps avoid confusion when tables share fields like `id` or `name`.

A special case is a self-join: `app_account` plays both the employee role and the manager role. Two table model instances are needed to keep the two roles independent.

```java
AccountDynamicSqlSupport.Account employee =
        new AccountDynamicSqlSupport.Account();
AccountDynamicSqlSupport.Account manager =
        new AccountDynamicSqlSupport.Account();

SelectStatementProvider statement = select(
            employee.id.as("employee_id"),
            employee.email.as("employee_email"),
            manager.email.as("manager_email"))
        .from(employee, "e")
        .leftJoin(manager, "m")
        .on(employee.managerId, equalTo(manager.id))
        .build()
        .render(RenderingStrategies.MYBATIS3);
```

Both instances share the physical name `app_account`, yet their columns are bound to two distinct table roles. Do not reuse the same instance for both roles and assume the renderer always distinguishes the two aliases.

Modern versions of the library also include `AliasableSqlTable` to support alias-related operations and table-name variants under its API model. In generated code, you may see support classes extending that type instead of `SqlTable`. Use the pattern matching your project's library version and generated code rather than mixing constructor signatures across versions.

The `ResultSet` of the self-join above is a different projection. You need a DTO and result mapping matching `employee_id`, `employee_email`, and `manager_email`; the table model does not automatically build nested objects for the manager relationship.

## 8. Sharing Column Lists

If multiple `SELECT` queries need the same set of columns, you can create a function providing the list:

```java
public static org.mybatis.dynamic.sql.BasicColumn[] accountSummaryColumns() {
    return org.mybatis.dynamic.sql.BasicColumn.columnList(
            id, email, displayName, active);
}
```

Usage:

```java
SelectStatementProvider statement = select(accountSummaryColumns())
        .from(account)
        .where(active, isEqualTo(true))
        .build()
        .render(RenderingStrategies.MYBATIS3);
```

`BasicColumn` is an interface representing elements that can appear in valid column positions in the DSL; not every `SELECT` element has to be a plain `SqlColumn`, since expressions or functions are also possible.

The example returns a fresh array each time to prevent callers from mutating elements of a shared array. If generator code exposes a static column array, treat it as read-only by convention; `final` on an array reference does not make array elements immutable.

Sharing column lists should go hand in hand with the result-mapping contract. Adding or changing an alias in a shared list can affect multiple read methods.

## 9. What the Table Model Does Not Do Automatically

| Common Misconception | Actual Behavior |
| --- | --- |
| Defining the table creates the table in the DB | This is Java metadata; migrations must still be executed separately |
| Right generic column means DB compatibility is guaranteed | Physical types, drivers, and handlers still need verification |
| Having a `managerId` column implies JOINs are inferred automatically | JOIN relationships must still be described in the DSL |
| Selecting a column renames the Java property automatically | Result mapping or mapping rules still govern it |
| Nullable columns are fully protected by Java types | Nullability and invariants must be designed explicitly |
| Having a table model automatically makes queries faster | Performance still depends on SQL, indexes, data, and execution plans |
| A table alias changes the underlying table name | The alias belongs to the query; the physical name remains defined by the table model |

The model also does not manage entity lifecycles, dirty checking, or an ORM-style unit of work. To update data, the application still must construct the corresponding statement and decide which columns to write.

## 10. Hand-Writing or Generating Support Classes?

You can write support classes by hand for a few tables or use a tool such as MyBatis Generator with an appropriate configuration to generate code.

| Approach | When Useful | What to Keep Consistent |
| --- | --- | --- |
| Hand-written | Small scope, want control over naming and organization | Schema, JDBC type, Java type, and result mapping |
| Code generation | Many tables, need uniform declaration patterns | Generator configuration, version, overwrite rules, and custom extensions |

Do not make ad-hoc edits to generated code and re-run the generator without a strategy to preserve changes. Business queries or helpers can live outside the generated code region, depending on project conventions.

Whether hand-written or generated, maintain a single authoritative definition for a table within the same usage scope. Multiple independent support classes for the same table easily drift in types or column names over time. Separate instances for self-joins represent query roles of one definition, unlike maintaining conflicting metadata copies.

## 11. Testing at Metadata, Rendering, and Execution Boundaries

### Metadata and Rendering

You can build statements with the support class and verify:

- Table names and columns match expectations.
- Table aliases and column aliases reflect the right query roles.
- Values appear in the parameter structure rather than being embedded directly in SQL.
- Self-joins preserve two table roles with columns belonging to the right instances.

For example, a bind-value check can inspect the parameter contents:

```java
SelectStatementProvider statement = select(id, email)
        .from(account)
        .where(id, isEqualTo(42L))
        .build()
        .render(RenderingStrategies.MYBATIS3);

assertTrue(statement.getParameters().containsValue(42L));
```

This check does not need to depend on internal names like `p1`. If specific placeholders must be verified for a particular integration, restrict assertions to contracts that actually need to hold.

### Mapper and Database

Integration tests should verify:

| Case | Expectation |
| --- | --- |
| SELECT by key | Right row, all properties populated |
| Column with renamed Java field | `display_name` maps properly to `displayName` |
| Boolean false | Not omitted or misinterpreted |
| Missing manager | LEFT JOIN returns missing-child state as designed |
| Self-join | Employee email and manager email are not mixed up |
| Temporal values | Java type, column, and driver follow application time conventions |
| Schema after migration | Support class does not point to stale names or types |

Successful rendering only proves the DSL built a statement from the declared metadata. It does not prove the database actually has those tables and columns.

## 12. Key Takeaways

In MyBatis Dynamic SQL, `SqlTable` and `SqlColumn<T>` model SQL structure, whereas DTOs model fetched data. Support classes centralize table names, column names, Java types, and JDBC types for reuse across queries.

Keep a clear boundary between physical names, Java field names, and result aliases. Use appropriate table instances for each `JOIN` role, render with the MyBatis 3 strategy, and pass through the adapter and mapper according to contract. Tests should cover both rendered metadata and real execution and mapping against the database.