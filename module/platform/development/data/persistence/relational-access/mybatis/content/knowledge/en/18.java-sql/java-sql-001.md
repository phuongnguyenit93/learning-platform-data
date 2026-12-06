# Building Statements with the org.apache.ibatis.jdbc.SQL Class

`org.apache.ibatis.jdbc.SQL` is a builder class included with MyBatis that helps construct SQL statements using Java calls such as `SELECT`, `FROM`, `WHERE`, `SET`, and `VALUES`. It manages how the parts of a statement are assembled so developers can focus on query structure instead of manually concatenating commas, keywords, and whitespace in every branch.

This builder produces SQL text. It does not execute JDBC, automatically map results, validate schemas, or sanitize values that have been concatenated directly into strings. When used with MyBatis, data should still be represented with `#{...}` placeholders and bound at the subsequent execution step.

This lesson uses Java 17. Pagination examples using `LIMIT` and `OFFSET` target dialects such as PostgreSQL; check your MyBatis version and database management system when using the corresponding pagination APIs.

## 1. Distinguishing Similarly Named Components

| Component | Role |
| --- | --- |
| `org.apache.ibatis.jdbc.SQL` | Builds SQL text using a builder in the MyBatis library |
| `java.sql.Connection`, `PreparedStatement`, `ResultSet` | JDBC APIs for connecting and executing against the driver |
| MyBatis SQL provider | A Java method that supplies SQL for a mapped statement |
| MyBatis Dynamic SQL | A separate library with its own SQL building model and rendering |

A provider can use the `SQL` class, though it is not required to. Conversely, a Java method using `SQL` only creates a string; for MyBatis to execute it, that string must be passed into a provider mechanism or an appropriate SQL source configuration.

```mermaid
flowchart LR
    A[Input conditions] --> B[SQL builder]
    B --> C[SQL string with placeholders]
    C --> D[Provider or SQL source]
    D --> E[MyBatis binds parameters]
    E --> F[JDBC executes]
```

## 2. Building a Basic SELECT

Import the right class:

```java
import org.apache.ibatis.jdbc.SQL;
```

Example:

```java
SQL sql = new SQL()
        .SELECT("a.id, a.email, a.display_name")
        .FROM("app_account a")
        .WHERE("a.id = #{id}");

String statement = sql.toString();
```

Equivalent output:

```sql
SELECT a.id, a.email, a.display_name
FROM app_account a
WHERE (a.id = #{id})
```

The builder may add line breaks or parentheses in the final representation. Those formatting differences do not change the principle: `#{id}` is still a placeholder, not an ID inserted directly into the statement.

### Calling a Clause Multiple Times

```java
SQL sql = new SQL()
        .SELECT("a.id")
        .SELECT("a.email")
        .FROM("app_account a")
        .WHERE("a.status = #{status}")
        .WHERE("a.id > #{afterId}")
        .ORDER_BY("a.id ASC");
```

Multiple `SELECT` parts are joined with commas. Regular `WHERE` conditions are joined with `AND`. This calling style is useful when each condition is added in a different Java branch.

Only call `toString()` to retrieve the SQL after all required parts for that build are complete. Do not retain the builder and modify it in another thread after returning the string to MyBatis.

## 3. Dynamic SQL with Java Conditions

Suppose a method accepts two optional filters:

```java
public static String buildSearchSql(String status, String namePattern) {
    SQL sql = new SQL()
            .SELECT("id, email, display_name")
            .FROM("app_account");

    if (status != null) {
        sql.WHERE("status = #{status}");
    }
    if (namePattern != null) {
        sql.WHERE("display_name LIKE #{namePattern}");
    }

    sql.ORDER_BY("id ASC");
    return sql.toString();
}
```

When there are no filters, the builder does not emit an empty `WHERE`. When there are two filters, it joins the two conditions with `AND`.

The Java parameters here are used to choose the SQL shape. The returned SQL string still requires runtime parameters named `status` and `namePattern`. A helper that generates a string does not automatically register those names with MyBatis; the Mapper must provide the corresponding contract, such as via `@Param`.

If you only define the name `filter` for a criteria object, the placeholders must change to `#{filter.status}` and `#{filter.namePattern}`. The builder does not know MyBatis parameter names to rewrite paths automatically.

### Do Not Equate Empty Inputs

`null`, an empty string, and an empty collection can carry different meanings. Specify clearly which input means skipping a filter, which input is rejected, and which input must produce an empty result.

For example, an empty ID list should usually not cause an `IN` condition to be omitted entirely and return the whole table. The builder only assembles what is requested; contract logic still belongs to the author.

## 4. Binding Values Instead of Concatenating Data

Correct approach:

```java
sql.WHERE("email = #{email}");
```

Problematic approach:

```java
sql.WHERE("email = '" + email + "'");
```

The `WHERE` call does not escape values and does not turn a string with concatenated data into a bound parameter. The second approach still carries quoting errors and SQL injection risks just like direct SQL string concatenation.

Do not add quotes around placeholders:

```java
// Correct
sql.WHERE("email = #{email}");

// Incorrect
sql.WHERE("email = '#{email}'");
```

The `#{...}` placeholder is only parsed by MyBatis when the string goes through the appropriate SQL source mechanism. If you pass this string directly to a JDBC `Statement`, JDBC does not understand MyBatis's `#{...}` syntax.

Table names and column names cannot be bound like values. When you need to change sort order, map an application choice to a fixed SQL fragment:

```java
switch (sort) {
    case NAME -> sql.ORDER_BY("display_name ASC, id ASC");
    case NEWEST -> sql.ORDER_BY("created_at DESC, id DESC");
}
```

Do not pass an arbitrary user-supplied column name string into `ORDER_BY`. The builder does not check the origin or validity of an identifier.

## 5. Grouping AND and OR Conditions with the Intended Meaning

Multiple `WHERE` calls normally correspond to an `AND` conjunction. The builder also has methods to assist logical joining such as `OR()` and `AND()`, but they do not understand business rules to group expressions according to the author's intent automatically.

Suppose you need:

```sql
(status = firstStatus OR status = secondStatus)
AND deleted = FALSE
```

This can be expressed clearly with an already parenthesized fragment:

```java
SQL sql = new SQL()
        .SELECT("id, email")
        .FROM("app_account")
        .WHERE("(status = #{firstStatus} OR status = #{secondStatus})")
        .WHERE("deleted = FALSE");
```

If you instead produce an equivalent condition string:

```sql
status = firstStatus OR status = secondStatus AND deleted = FALSE
```

then SQL gives `AND` higher precedence than `OR`. The result no longer matches the original contract: one status branch might not be constrained by the `deleted` condition as intended.

Parentheses added by the builder around the entire `WHERE` clause do not replace inner grouping parentheses. When combining operators, test with data where the two groupings produce different results.

## 6. JOIN, GROUP BY, and HAVING

### 6.1. JOIN Using Explicit SQL Fragments

```java
String statement = new SQL()
        .SELECT("a.id AS account_id, a.email, p.city AS profile_city")
        .FROM("app_account a")
        .LEFT_OUTER_JOIN("account_profile p ON p.account_id = a.id")
        .WHERE("a.id = #{id}")
        .toString();
```

The `ON` condition is written inside the `JOIN` fragment. The builder does not infer relationships from foreign keys and does not automatically add join conditions when two tables share columns with the same name.

Using explicit aliases helps result mapping distinguish parent and child columns. However, a `JOIN` query can return multiple rows for the same account if the profile table does not have an actual one-to-one relationship. The builder does not deduplicate rows or assemble an object graph; that is the responsibility of SQL and result mapping.

Other `JOIN` methods can be used depending on the required join type, such as `JOIN`, `INNER_JOIN`, or `RIGHT_OUTER_JOIN`. Actual support still belongs to the database management system, not simply to the builder having a method of the same name.

### 6.2. Aggregating with GROUP BY and HAVING

```java
String statement = new SQL()
        .SELECT("a.status, COUNT(*) AS account_count")
        .FROM("app_account a")
        .WHERE("a.created_at >= #{createdFrom}")
        .GROUP_BY("a.status")
        .HAVING("COUNT(*) >= #{minimumCount}")
        .ORDER_BY("account_count DESC, a.status ASC")
        .toString();
```

`WHERE` filters rows before aggregation. `HAVING` filters groups after aggregation. The builder places them in their respective sections, but it does not check whether an expression is valid under the dialect's `GROUP BY` rules.

If you need to eliminate duplicate rows in `SELECT`, the builder provides `SELECT_DISTINCT`. Do not use `DISTINCT` merely to hide an incorrect `JOIN` or missing identity keys in nested mapping.

## 7. Building INSERT

```java
String statement = new SQL()
        .INSERT_INTO("app_account")
        .VALUES("email", "#{account.email}")
        .VALUES("display_name", "#{account.displayName}")
        .VALUES("version", "0")
        .toString();
```

Equivalent output:

```sql
INSERT INTO app_account (email, display_name, version)
VALUES (#{account.email}, #{account.displayName}, 0)
```

`VALUES` takes a column and value expression pair. The expression can be a placeholder or a fixed SQL literal controlled by the application, such as `0` in the example.

Two responsibilities must be distinguished:

- The builder decides which columns are written and their corresponding SQL value expressions.
- MyBatis together with the JDBC driver executes the `INSERT`, retrieves the affected row count, and handles generated keys if configured.

Using `SQL` does not automatically enable key retrieval. For an `INSERT` provider, you still need configuration such as `@Options(useGeneratedKeys = true, keyProperty = "account.id", keyColumn = "id")` when that is the application's key-retrieval strategy.

If columns are added dynamically based on values, understand the difference between omitting a column so the database uses its default and explicitly writing `NULL` to the column. The two behaviors can produce different results.

## 8. Building UPDATE and DELETE

### 8.1. UPDATE with Version Control

```java
String statement = new SQL()
        .UPDATE("app_account")
        .SET("display_name = #{command.displayName}")
        .SET("version = version + 1")
        .WHERE("id = #{command.id}")
        .WHERE("version = #{command.expectedVersion}")
        .toString();
```

`SET` parts are joined with commas; `WHERE` conditions are joined accordingly. At runtime, the application checks the affected row count to handle the case where no row still matches the expected version.

The builder does not automatically increment the `version` field on the Java object and does not automatically throw an exception when `UPDATE` affects 0 rows. Those are parts of the DML execution contract that must be implemented separately.

For dynamic patches, ensure there is at least one valid assignment. An `UPDATE` with a table name but no `SET` does not become valid just because it was built with a builder.

### 8.2. DELETE by Key

```java
String statement = new SQL()
        .DELETE_FROM("app_account")
        .WHERE("id = #{id}")
        .toString();
```

The builder also allows creating a `DELETE` without a `WHERE` if the author does not add a condition. It is not a built-in write-scope protection mechanism.

For an operation designed to affect a single entity, validate required inputs and add the key condition unconditionally. Do not attach the ID condition inside a branch that can be skipped on a null value and accidentally generate a full-table delete statement.

## 9. Pagination and Version Limits

Modern MyBatis versions include pagination APIs in the builder. Example using placeholder expressions:

```java
SQL sql = new SQL()
        .SELECT("id, email")
        .FROM("app_account")
        .ORDER_BY("id ASC")
        .LIMIT("#{limit}")
        .OFFSET("#{offset}");
```

These pagination APIs were added in MyBatis 3.5.x versions; check your project version if a method is missing or behaves differently from the documentation in use. Expressing them with placeholder strings keeps value binding in MyBatis instead of embedding raw numbers into SQL.

The builder also has APIs for forms such as `OFFSET ... ROWS` or `FETCH FIRST ... ROWS ONLY` in supported versions. Choose syntax compatible with your database management system; the builder does not detect the dialect and translate every pagination style into compatible syntax.

Whichever API you use, make sure to:

- Bound page size according to the application contract.
- Reject negative offsets.
- Have a stable `ORDER BY` with a tie-breaker when sort values match.
- Evaluate large offsets or choose keyset pagination when appropriate.

Paginating a joined row set must also consider aggregate boundaries. Limiting ten joined rows does not necessarily equal ten parent objects with complete child collections.

## 10. Combining with @SelectProvider

Mapper example:

```java
public interface AccountMapper {
    @SelectProvider(type = AccountSqlProvider.class, method = "search")
    List<AccountRow> search(
            @Param("status") String status,
            @Param("limit") int limit,
            @Param("offset") long offset);
}
```

`AccountRow` has `id` and `email` properties matching the result. Provider:

```java
public final class AccountSqlProvider {
    private AccountSqlProvider() {
    }

    public static String search(Map<String, Object> parameters) {
        String status = (String) parameters.get("status");
        int limit = (Integer) parameters.get("limit");
        long offset = (Long) parameters.get("offset");
        if (limit < 1 || limit > 200 || offset < 0) {
            throw new IllegalArgumentException("Invalid pagination");
        }

        SQL sql = new SQL()
                .SELECT("id, email")
                .FROM("app_account");
        if (status != null) {
            sql.WHERE("status = #{status}");
        }
        return sql.ORDER_BY("id ASC")
                .LIMIT("#{limit}")
                .OFFSET("#{offset}")
                .toString();
    }
}
```

Required imports include `java.util.List`, `java.util.Map`, `org.apache.ibatis.jdbc.SQL`, `org.apache.ibatis.annotations.Param`, and `org.apache.ibatis.annotations.SelectProvider` in their respective files.

Because the mapper declares `offset` as `long`, the value in the map is `Long`. Do not cast an `Integer` to `Long` just because both are numbers; Java types in the contract still matter.

In this example, when `status` is null, the query returns a page of data without filtering by status. That behavior must match business requirements. The provider only reads parameters, creates a new builder, and returns a string; it does not mutate the map or call the database.

## 11. Avoiding Double-Brace Initialization and Shared State

Some examples use the form:

```java
new SQL() {{
    SELECT("id, email");
    FROM("app_account");
}}.toString();
```

This syntax creates an anonymous subclass and runs an instance initializer. It can make reference retention and debugging harder to follow than necessary for simple SQL construction.

The standard builder style or a local variable is usually clearer:

```java
SQL sql = new SQL();
sql.SELECT("id, email");
sql.FROM("app_account");
return sql.toString();
```

Do not store a mutable builder in a static field to reuse across requests. Clauses will accumulate or be modified concurrently by multiple threads. String constants can be shared, whereas a builder should belong exclusively to a single SQL build.

## 12. Testing the Builder at the Right Level

### Structural Testing

You can call the SQL-building method directly to verify:

- Absent filters do not produce empty clauses.
- Co-occurring conditions are joined properly.
- `OR` is grouped properly with `AND`.
- Placeholders preserve the right parameter paths.
- Input values do not appear directly in the SQL.
- `UPDATE` has `SET` and write operations always keep required conditions.

You do not need every comparison to fail just because the builder changes line breaks. You can normalize whitespace, while preserving meaningful parentheses and operators.

### MyBatis and Database Testing

String tests do not verify that placeholders bind, result maps match, or the dialect accepts the SQL. You need to run through the real mapper to check those boundaries.

| Case | Key Expectation |
| --- | --- |
| SELECT without and with filters | Returned rows match the exact scope |
| OR combined with AND | No rows leak through due to missing parentheses |
| LIKE containing quotes | Value is still bound as data |
| INSERT using generated keys | Key is assigned to the right property when configured |
| UPDATE with stale version | Newer data is not overwritten |
| DELETE by ID | Only the target row is deleted |
| Pagination | Stable ordering, accurate limit and offset |
| Repeated provider calls | No condition leakage across invocations |

Performance also requires evaluating the final SQL, execution plan, and number of data accesses. The builder only helps structure statement construction; it does not add indexes or optimize an expensive `JOIN`.

## 13. Key Takeaways

`org.apache.ibatis.jdbc.SQL` helps organize the parts of an SQL statement in Java, especially when a provider must add conditions based on inputs. Use the APIs according to their roles, keep placeholders for data, and explicitly control parameter names.

The builder does not replace business validation, transaction management, result mapping, or dialect knowledge. Good practice is to create a local builder per call, express condition groups clearly, define empty-input behavior, and test both the generated string and the real MyBatis execution path.