# Distinguishing Parameter Binding from String Substitution ${...}

## 1. Two Similar Syntaxes, Two Different Mechanisms

In the **MYBATIS** module, developers write SQL directly and use MyBatis to map parameters and results consistently. Because the application remains responsible for the SQL, how inputs are placed into statements directly affects query correctness and safety.

This lesson belongs to the **Parameters** chapter and focuses on two syntaxes:

```text
#{value} → binds a value via the JDBC parameter mechanism
${value} → substitutes the value as text directly into the SQL
```

In a mapped statement using `PreparedStatement` in the standard way, `#{...}` becomes a parameter marker such as `?`, and the Java value is bound via a `TypeHandler`. `${...}` splices text into the SQL before JDBC execution; it does not create a parameter slot.

The baseline rule is to use `#{...}` for data. When SQL structure must vary, prefer fixed SQL branches or a strictly application-controlled allowlist of structural tokens.

After this lesson, you should be able to distinguish data values from syntactic elements, explain the actual SQL generated, and design inputs for searching, sorting, and dynamic queries without arbitrary string concatenation.

## 2. Viewing the SQL Sent to JDBC

### 2.1. Parameter Binding with #{...}

Mapper XML:

```xml
<select id="findIdsByName" resultType="long">
    SELECT id
    FROM customers
    WHERE display_name = #{name}
</select>
```

When the caller passes `name = "O'Brien"`, the prepared SQL looks like:

```sql
SELECT id
FROM customers
WHERE display_name = ?
```

The value is bound separately at position 1:

```text
position 1 ← string O'Brien
```

The single quote inside the name is data; it does not terminate a SQL string literal concatenated by the application.

### 2.2. Text Substitution with ${...}

Example to avoid for user data:

```xml
<select id="findIdsByName" resultType="long">
    SELECT id
    FROM customers
    WHERE display_name = '${name}'
</select>
```

With the same input, the SQL text becomes:

```sql
SELECT id
FROM customers
WHERE display_name = 'O'Brien'
```

This SQL no longer expresses the intended name because the quote in the data became part of the SQL syntax. With crafted input, the risk goes beyond syntax errors to altering the meaning of the SQL condition.

### 2.3. Comparison Table

| Aspect | `#{...}` | `${...}` in SQL |
| --- | --- | --- |
| Typical SQL generation | Placeholder `?` and parameter mapping | Text spliced directly into SQL |
| How value reaches JDBC | Bound via an appropriate `TypeHandler` | Not bound separately once spliced |
| Single quotes in value | Handled by parameter mechanism | Can become SQL syntax |
| Numbers, strings, dates, `null` | Uses JDBC type conversion | Text must be valid syntax at that SQL spot |
| User input data | Appropriate choice for value positions | Do not use directly |
| Table/column names, sort direction | Does not substitute identifiers as intended | Can produce syntax, but needs trusted, tightly bounded source |

## 3. Why Binding Prevents Data from Becoming Syntax

Query flow with parameters:

```mermaid
flowchart TD
    A[Developer-defined SQL] --> B[SQL with placeholders]
    C[Java values] --> D[ParameterHandler and TypeHandler]
    B --> E[PreparedStatement]
    D --> E
    E --> F[Database executes SQL structure with values]
```

The caller supplies data for the slots defined in SQL. A string such as:

```text
x' OR '1'='1
```

when bound in a name comparison remains a literal string value to search for. It does not inject an `OR` operator into the SQL condition.

Using `${...}` inside a SQL string literal lets that string turn the text into a different condition than intended. Putting quotes around `${...}` does not turn text substitution into parameter binding.

Do not manually replace every `'` with `''` before passing a bound value. Doing so alters the value being searched or stored. Escaping string literals for concatenated SQL and binding parameters are two distinct mechanisms.

Safely binding one value also does not make an entire query safe if another part still uses `${...}` on arbitrary input. You must inspect every SQL structural part influenced by external data.

## 4. Values and SQL Identifiers Are Not Interchangeable

### 4.1. Positions Commonly Using Binding

```xml
WHERE id = #{id}
AND status = #{status}
AND total_amount &gt;= #{minTotal}
LIMIT #{limit}
```

`LIMIT` usage depends on the syntax and bind support of your database engine; the complete examples later use PostgreSQL.

### 4.2. A Column Name Is Not a String Value

Goal: sort by the price column:

```sql
ORDER BY price DESC
```

If you write:

```xml
ORDER BY #{columnName}
```

the placeholder represents a bound value. It does not tell JDBC to turn the string `price` into a column name. Depending on the database and position, the statement may be rejected or take a different meaning, such as sorting by a constant expression.

Similarly, these are not ways to bind table names or sort directions:

```xml
FROM #{tableName}
ORDER BY price #{direction}
```

### 4.3. Appropriate Solution

Use fixed SQL branches:

```xml
<choose>
    <when test="sortCode == 'PRICE_ASC'">
        ORDER BY price ASC, id ASC
    </when>
    <when test="sortCode == 'PRICE_DESC'">
        ORDER BY price DESC, id ASC
    </when>
    <otherwise>
        ORDER BY id ASC
    </otherwise>
</choose>
```

The caller picks a business code from a supported set. The application itself defines the exact SQL fragments allowed to appear.

Do not treat a regex allowing only letters and underscores as a complete control: a syntactically valid table name can still be a resource the caller has no permission to access. Both an allowlist and proper authorization rules are needed.

## 5. Parameter Binding Does Not Replace Validation

A value can be bound properly in technical terms yet remain invalid for business logic:

- `quantity = -10` is not a valid purchase quantity.
- `limit = 100000000` can cause massive load even without SQL injection.
- A `tenantId` outside the caller's permissions is still out-of-scope data.
- A status outside the supported set can cause unexpected behavior.

Therefore, combine:

```text
validate and normalize input
    → choose permitted SQL structure
        → bind values
            → verify results and data scope
```

MyBatis does not infer those rules from parameter names. Transactions, caching, or Spring Boot do not automatically supply missing validation either.

## 6. Complete Example: Controlled Product Search and Sorting

This example uses PostgreSQL and returns product IDs to stay focused on parameters rather than complex object models.

### 6.1. Schema and Test Data

```sql
CREATE TABLE product_catalog (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    price NUMERIC(12, 2) NOT NULL CHECK (price >= 0)
);

INSERT INTO product_catalog (id, tenant_id, product_name, price)
VALUES
    (101, 10, '50% off', 99000.00),
    (102, 10, 'O''Brien notebook', 120000.00),
    (201, 20, '50% off', 88000.00);
```

Use an isolated test database; the script assumes the table does not yet exist. The doubled quote in the SQL literal `O''Brien` follows SQL script syntax. When passing the string via binding, the caller passes the natural Java value `O'Brien`, without manually adding another quote.

### 6.2. Mapper Interface

```java
package example.mybatis;

import java.math.BigDecimal;
import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductSearchMapper {
    List<Long> findIds(
            @Param("tenantId") long tenantId,
            @Param("namePattern") String namePattern,
            @Param("minPrice") BigDecimal minPrice,
            @Param("sortCode") String sortCode,
            @Param("limit") int limit);
}
```

### 6.3. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.mybatis.ProductSearchMapper">
    <select id="findIds" resultType="long">
        SELECT id
        FROM product_catalog
        WHERE tenant_id = #{tenantId,jdbcType=BIGINT}
        <if test="namePattern != null">
            AND product_name LIKE #{namePattern,jdbcType=VARCHAR} ESCAPE '!'
        </if>
        <if test="minPrice != null">
            AND price &gt;= #{minPrice,jdbcType=NUMERIC}
        </if>
        <choose>
            <when test="sortCode == 'PRICE_ASC'">
                ORDER BY price ASC, id ASC
            </when>
            <when test="sortCode == 'PRICE_DESC'">
                ORDER BY price DESC, id ASC
            </when>
            <otherwise>
                ORDER BY id ASC
            </otherwise>
        </choose>
        LIMIT #{limit,jdbcType=INTEGER}
    </select>
</mapper>
```

Conditions receiving values use binding. Sort branches only insert keywords/columns hardcoded in the XML. The tenant condition is not placed inside an optional branch.

### 6.4. Caller Validating Input and Building the LIKE Pattern

```java
package example.mybatis;

import java.math.BigDecimal;
import java.util.List;
import java.util.Objects;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class ProductSearchService {
    public enum SortOrder {
        ID_ASC, PRICE_ASC, PRICE_DESC
    }

    private final SqlSessionFactory factory;

    public ProductSearchService(SqlSessionFactory factory) {
        this.factory = Objects.requireNonNull(factory, "factory");
    }

    public List<Long> searchIds(
            long tenantId,
            String keyword,
            BigDecimal minPrice,
            SortOrder sortOrder,
            int limit) {
        if (tenantId <= 0) {
            throw new IllegalArgumentException("tenantId must be positive");
        }
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit must be between 1 and 100");
        }
        if (minPrice != null && minPrice.signum() < 0) {
            throw new IllegalArgumentException("minPrice cannot be negative");
        }
        Objects.requireNonNull(sortOrder, "sortOrder");
        String pattern = literalContainsPattern(keyword);
        try (SqlSession session = factory.openSession()) {
            ProductSearchMapper mapper =
                    session.getMapper(ProductSearchMapper.class);
            return mapper.findIds(
                    tenantId, pattern, minPrice, sortOrder.name(), limit);
        }
    }

    private static String literalContainsPattern(String keyword) {
        if (keyword == null) {
            return null;
        }
        if (keyword.isEmpty()) {
            throw new IllegalArgumentException("Keyword must not be empty");
        }
        String escaped = keyword
                .replace("!", "!!")
                .replace("%", "!%")
                .replace("_", "!_");
        return "%" + escaped + "%";
    }
}
```

The factory must be configured with an appropriate `DataSource` and have the Mapper XML registered on the classpath. The limit of `100` is an example contract, not a MyBatis default.

`tenantId` must come from a trusted application context. Checking that it is positive does not replace checking authorization to access that tenant.

### 6.5. SQL and Parameters for a Single Search

With tenant `10`, keyword `50%`, no minimum price, sort `ID_ASC`, and limit `20`:

```sql
SELECT id
FROM product_catalog
WHERE tenant_id = ?
  AND product_name LIKE ? ESCAPE '!'
ORDER BY id ASC
LIMIT ?
```

```text
parameter 1 = 10
parameter 2 = %50!%%
parameter 3 = 20
```

`!%` in the pattern denotes a literal percent sign because the SQL declared `!` as the escape character; the outer two `%` signs provide substring-contains semantics. With the sample data, the result for tenant `10` is ID `101`, excluding ID `201` belonging to tenant `20`.

## 7. LIKE: Safe Binding Does Not Disable Wildcards

These are two distinct issues:

1. **SQL injection:** does data become SQL syntax?
2. **LIKE pattern semantics:** are `%` and `_` inside the value treated as wildcards?

If you write:

```xml
AND product_name LIKE #{pattern}
```

and bind `pattern = "%"`, the query may match a vast number of rows. It can still be safely bound against SQL injection; the broad result comes from `LIKE` semantics.

### Application-Permitted Wildcard Search

An application may intentionally allow callers to supply wildcard patterns. In that case, publish the contract clearly and bound query cost appropriately.

### Literal Substring Search

If a user types `%` and wants to match a literal percent sign, escape wildcards per database syntax. The previous example uses `!` as the escape character and runs replacements in order so the newly inserted escape characters are not double-escaped incorrectly.

Do not fix wildcard issues by switching to:

```xml
LIKE '%${keyword}%'
```

That reverts to SQL text substitution and introduces injection risk.

### Do Not Place Binding Placeholders Inside SQL String Literals

This does not work as intended for pattern concatenation:

```xml
LIKE '%#{keyword}%'
```

Placeholders processed by MyBatis must not be enclosed inside string literals to build patterns this way. Construct the full pattern in Java, with `<bind>`, or using an appropriate SQL expression, then bind the data cleanly.

A search pattern starting with `%` may prevent normal index usage. Proper binding does not guarantee fast queries; still measure on representative data and inspect execution plans.

## 8. Dynamic SQL and Binding Are Two Consecutive Steps

For example:

```xml
<if test="minPrice != null">
    AND price &gt;= #{minPrice}
</if>
```

`test` is an expression that decides whether to emit the SQL fragment. It does not use `#{...}` syntax to evaluate that condition.

Once branches are selected, MyBatis has the SQL and its corresponding parameter mappings. `ParameterHandler` and `TypeHandler` bind values for those positions.

```text
Select dynamic SQL branches
    → produce SQL and parameter list
        → bind values
            → execute
```

You can build a pattern variable with `<bind>` in dynamic SQL—for example, in a feature that intentionally allows wildcards:

```xml
<bind name="pattern" value="'%' + keyword + '%'"/>
SELECT id
FROM product_catalog
WHERE product_name LIKE #{pattern}
```

This example assumes `keyword` is non-null per contract and keeps any wildcards present in the input. If literal matching is needed, apply an escaping strategy like the one earlier.

Naming the variable `pattern` does not make `${pattern}` safe. The generated variable must still go through binding when it represents data.

## 9. Null, jdbcType, and TypeHandler

### 9.1. Null Needs Proper SQL Semantics

```xml
WHERE category_code = #{categoryCode,jdbcType=VARCHAR}
```

Declaring the JDBC type helps bind `null` as required by the driver, but it does not turn the condition into `category_code IS NULL`.

If `null` means "omit the filter," use dynamic SQL to omit the clause. If `null` means "find rows where the column is `NULL`," write an explicit `IS NULL` branch.

### 9.2. Do Not Use ${...} to Work Around Type Errors

If binding a value causes a type error, check:

- The parameter's actual Java type.
- The column type and driver conversions.
- `jdbcType`, `javaType`, and `TypeHandler` if configured.
- Parsing/validation rules at the input layer.

Switching to `${...}` may make the SQL happen to run because the value became a literal or different syntax, but it alters the contract and introduces risks. It is not a sound fix for a type conversion bug.

### 9.3. Data Is Not Always a String

Use `BigDecimal` for monetary amounts per appropriate data contracts, use meaningful date/time types, and design `TypeHandler`s for custom domain types when needed.

Binding does not require callers to format every value as a SQL string. Coercing everything into `String` discards type information and pushes guesswork onto the driver and database.

## 10. When Can Text Substitution Be Used in a Controlled Way?

`${...}` can play a role when inserting a syntactic element from a trusted source into SQL. The critical requirement is that the value source is constrained by the application, never arbitrary SQL text supplied by users.

For example, an internal enum containing only fixed sort clauses:

```java
public enum TrustedSort {
    ID_ASC("id ASC"),
    NAME_ASC("product_name ASC, id ASC");

    private final String sql;

    TrustedSort(String sql) {
        this.sql = sql;
    }

    public String getSql() {
        return sql;
    }
}
```

Assuming the Mapper accepts `@Param("sort") TrustedSort sort`, checks that `sort` is non-null, and SQL uses:

```xml
ORDER BY ${sort.sql}
```

the substituted text can only come from enum constants defined in application code. If an HTTP input is a code like `NAME_ASC`, the input layer maps that code to the enum or rejects unknown codes; never create a DTO with a `sql` field populated freely by the client.

Even though that works, for a few simple choices `<choose>` usually keeps the permitted SQL fragments directly visible in the Mapper and easier to audit.

For dynamic table or schema names, validate both valid names and resource authorization. When queries serve distinct business scopes, separate statements are often clearer than one statement accepting an external table name.

## 11. ${...} in Configuration vs. in SQL Have Different Contexts

In MyBatis configuration you may see:

```xml
<property name="url" value="${db.url}"/>
<property name="username" value="${db.username}"/>
```

This is configuration property substitution from property sources supplied at startup. It is not query parameter binding and is not inherently a SQL injection vulnerability.

In SQL:

```xml
WHERE product_name = '${name}'
```

`${name}` participates in constructing statement text and must be evaluated by its data source and syntactic position.

Additionally, some reusable SQL fragments use fixed alias properties during `<include>`. If aliases are declared by the developer in SQL templates, that is a different source from free-form request input.

When auditing `${...}`, ask:

1. Is it in configuration, a SQL fragment, or per-call SQL?
2. Where does the value come from?
3. Who can modify that value?
4. If it becomes SQL syntax, how are the allowed values and access scope bounded?

Do not judge by syntax symbol alone while ignoring context. However, `${...}` receiving direct user data inside SQL is an immediate design flaw to fix.

## 12. PreparedStatement Does Not Guarantee Every Optimization Automatically

Binding can keep SQL shape consistent when only values vary. That helps preparation and reuse across layers, yet you must not infer that:

- Every driver creates a server-side prepared statement on the first call.
- Every statement with the same shape uses a single execution plan.
- `SIMPLE`, `REUSE`, and `BATCH` share the same statement lifecycle.
- Every bound query is fast.

Preparation, plan caching, batching, and optimization depend on the driver, configuration, and database. Choose binding primarily to express the right data contract and keep values from turning into syntax.

Dynamic SQL can still yield multiple statement shapes, such as with or without a filter. Using `#{...}` does not collapse all branches into one identical SQL string.

MyBatis result caching also does not depend solely on SQL having the same placeholders. Parameter values are a crucial part of the query cache key; never assume two tenants can share cached results just because the SQL template matches.

## 13. Protection Limits and Bugs Outside Binding

A query using parameter binding can still be wrong because of:

- Missing tenant or authorization conditions.
- Overly broad `WHERE` clauses from dropped dynamic SQL branches.
- Incorrect `JOIN`s causing duplicate or missing rows.
- Multi-step updates lacking proper transaction boundaries.
- Allowing excessively large page sizes or input lists.
- Passing previously stored data into concatenated SQL in another execution path.

In particular, previously stored data does not automatically become trusted for splicing with `${...}`. If a string originally came from a user, the fact that it sits in the database does not change its nature.

Nor does MyBatis make `#{...}` behave like positional binding for every statement type regardless of settings. The examples here use the standard `PREPARED` path. Do not switch to `statementType="STATEMENT"` and expect `PreparedStatement` positional binding to keep working untouched.

## 14. Testing with Tricky Data and Real SQL

Test matrix for the product example:

| Input | What to Verify |
| --- | --- |
| Name with quotes such as `O'Brien` | Bound properly without manually doubling quotes in Java |
| String resembling SQL syntax | Treated as data, does not expand conditions |
| Keyword containing `%`, `_`, `!` | Literal semantics of the helper and `ESCAPE` |
| `null` keyword | Name filter omitted per contract |
| Empty keyword | Rejected per example rules |
| Sort code outside allowed set | Rejected at input conversion layer |
| Different tenant | Cannot read rows outside the query's tenant condition |
| Negative `minPrice` | Rejected before calling the Mapper |
| No matching rows | Returns empty list per standard list-query contract |

You can inspect `BoundSql` or test-environment logs to compare:

```text
SQL with placeholders
    + parameter mapping names/order
    + test types and values permitted to be logged
```

A log line showing SQL with values spliced in is only a display representation. It does not prove the driver executed that exact spliced string. To evaluate binding, look at both the SQL and parameter metadata.

Do not log sensitive data just to prove prepared statements work. Use a known test dataset and verify concrete results.

Tests that only mock the Mapper cannot check `${...}` in XML or real binding behavior. Integration tests against MyBatis and an appropriate database are required, especially for `LIKE`, `ESCAPE`, and pagination syntax.

## 15. Process for Fixing a Query Using String Substitution

1. Identify all `${...}` occurrences and the source of each value.
2. If the slot is a data value, switch to `#{...}` and remove inappropriate quoting/concatenation.
3. Restore proper Java types, validation, and any needed `TypeHandler`s.
4. If the slot is a column name, table name, or sort direction, switch to fixed branches or map through an allowlist.
5. Check `LIKE`, `IN`, `NULL` semantics, and related dynamic SQL separately.
6. Verify data-scope conditions, not merely the absence of syntax errors.
7. Test data with quotes, wildcards, and invalid inputs.
8. Verify results and re-measure when changes alter SQL shape or execution plans.

With `IN`, a bound string `"1,2,3"` does not become three elements. Use a list with `<foreach>` to create the right number of placeholders, and define `null`/empty list semantics explicitly.

Do not use string substitution as a quick workaround for a parameter-name error. If SQL expects `#{filters.status}` while the caller provides a different structure, fix the naming contract and input shape.

## 16. Practice Exercises and Self-Check Questions

In a separate practice project:

1. Complete the name-search query using binding and verify a name with quotes.
2. Contrast placeholder SQL with the text-substitution example; never put unsafe queries into real environments.
3. Add sorting via fixed branches and reject unknown sort codes.
4. Try searching for literal `%`, `_`, and `!` with PostgreSQL and the example pattern helper.
5. Test tenant isolation, `null`, and row limits.
6. If using an enum for structural text substitution, verify the SQL text can only come from internal constants.

Be able to answer these questions before finishing:

- Besides the SQL string with question marks, what metadata does `#{...}` produce?
- Why does putting quotes around `${...}` fail to prevent SQL injection?
- Why is `ORDER BY #{columnName}` not equivalent to selecting a column by name?
- How does safe binding differ from escaping `LIKE` wildcards?
- Does `jdbcType` turn a `null` equality comparison into `IS NULL`?
- When does a configuration `${...}` differ from a SQL `${...}` receiving request data?
- Why does a prepared statement not replace validation or authorization conditions?
- Which test proves data remained data instead of becoming SQL structure?

The contract to uphold is binding values and keeping SQL structure under application control. Combining that principle with clear Java types, intentional dynamic SQL, and data-driven tests lets MyBatis map parameters consistently as you expand to `resultMap`, `TypeHandler`, transactions, caching, batching, and Spring Boot.