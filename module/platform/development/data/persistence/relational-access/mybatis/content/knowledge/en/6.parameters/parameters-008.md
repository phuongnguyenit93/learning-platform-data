# Binding Values with #{...} Placeholders

## Lesson Objectives

When passing an email address, ID, or monetary amount from Java into SQL, you need to pass it as **data** rather than splicing it into the statement's syntax. The `#{...}` placeholder is the mechanism MyBatis normally uses to bind that value via JDBC.

In the **Parameters** chapter of the **MYBATIS** module, this lesson explains how to write and verify placeholders so SQL stays under deliberate control while parameters and results map consistently to Java objects. This knowledge applies throughout Mappers, `SqlSession`, `resultMap`, dynamic SQL, `TypeHandler`, transactions, caching, batching, and Spring Boot integration.

After this lesson, you will be able to:

- Explain how `#{...}` translates into a JDBC placeholder and bound value.
- Use placeholders with named parameters, JavaBeans, and nested properties.
- Choose `jdbcType` or `javaType` when type mapping needs clarification.
- Distinguish `null` binding from SQL `NULL` checks.
- Avoid errors involving quotes, string concatenation, and using placeholders for identifiers.
- Test both the SQL structure and data semantics after binding.

## 1. `#{...}` Is a Value Parameter, Not String Concatenation

Consider Mapper XML:

```xml
SELECT id, email, display_name
FROM customer
WHERE email = #{email}
```

On the standard prepared-statement execution path, MyBatis generates SQL shaped like:

```sql
SELECT id, email, display_name
FROM customer
WHERE email = ?
```

The email value is then passed separately to the parameter slot via JDBC. Conceptually, the equivalent operation is:

```java
PreparedStatement statement = connection.prepareStatement(sql);
statement.setString(1, email);
```

MyBatis also manages parameter mappings, `TypeHandler` selection, and related resource lifecycles. The JDBC snippet simply illustrates the boundary between **SQL structure** and **input values**.

If `email` is `o'hara@example.test`, the quote inside does not terminate a SQL literal concatenated by the application. It belongs to the bound value.

`#{email}` does not mean replacing that token with `'o''hara@example.test'` and concatenating it into SQL in Java code. A logging tool might format a display string like that, but that is not an accurate description of prepared-statement execution.

## 2. Processing Flow from Mapper to DB

```mermaid
flowchart TD
    A[Mapper method call] --> B[Resolve parameter object]
    B --> C[Process dynamic SQL structure if present]
    C --> D[SQL with question marks and parameter mappings]
    D --> E[Read each input value]
    E --> F[TypeHandler binds via JDBC]
    F --> G[DB executes statement]
    G --> H[Map results or return affected row count]
```

With dynamic SQL, not every placeholder in XML source necessarily appears on a given call. An unselected `<if>` branch contributes neither its SQL fragment nor its parameter.

For example:

```xml
SELECT id, email, display_name
FROM customer
WHERE id = #{id}
<if test="email != null">
    AND email = #{email}
</if>
```

If `email` is `null`, the SQL has one bind position. If `email` has a value, the SQL has two bind positions. MyBatis tracks positions according to the generated SQL rather than requiring you to count indices and call JDBC setters manually.

In this lesson's examples, statements use normal prepared-statement execution. If you change `statementType` to `STATEMENT`, do not assume all binding syntax behaves the same. `CALLABLE` has its own requirements for stored procedures and `IN`/`OUT` parameters.

## 3. Where Do Names Inside Placeholders Come From?

### 3.1. Parameters Named with @Param

```java
Customer findByEmail(@Param("email") String email);
```

XML uses:

```xml
WHERE email = #{email}
```

The name in `@Param` is an explicit contract with SQL. If the annotation changes to `@Param("address")`, the corresponding placeholder must change to `#{address}`.

With multiple parameters, explicit naming avoids depending on compiler parameter-name retention or generic positional names:

```java
int updateDisplayName(
    @Param("id") long id,
    @Param("displayName") String displayName
);
```

```xml
UPDATE customer
SET display_name = #{displayName,jdbcType=VARCHAR}
WHERE id = #{id}
```

### 3.2. A JavaBean as the Root Object

```java
int insert(Customer customer);
```

With a single ordinary bean and no `@Param`, access its properties directly:

```xml
VALUES (#{id}, #{email}, #{displayName,jdbcType=VARCHAR})
```

Do not prepend the Java variable name as `#{customer.email}` unless the root object actually has a `customer` wrapper or property.

If you change the method to:

```java
int insert(@Param("customer") Customer customer);
```

then the explicitly named paths become:

```xml
VALUES (
    #{customer.id},
    #{customer.email},
    #{customer.displayName,jdbcType=VARCHAR}
)
```

### 3.3. Nested Properties

If the root bean has a `contact` object with an `email` property, you can bind:

```xml
WHERE email = #{contact.email,jdbcType=VARCHAR}
```

Paths must reflect the actual input model. When optional groups may be absent, define the `null` contract and guard parent objects in related dynamic SQL expressions.

SQL column names and Java property names belong to two different sides. `display_name = #{displayName}` is valid; do not change the placeholder to `#{display_name}` just because the DB uses `snake_case`.

### 3.4. Names Are Not Arbitrary Computational Expressions

Do not write `#{price * quantity}` expecting to run arbitrary Java business expressions. The main body of a standard placeholder is a value name/path along with supported mapping options.

If you need a computed value, prepare it in Java or use an appropriate dynamic SQL mechanism, then bind it by a clear name. If you want the DB to perform arithmetic, write the arithmetic in SQL, such as `stock = stock - #{quantity}`.

## 4. Syntax and Common Options

Basic form:

```text
#{propertyPath}
```

Form with mapping metadata:

```xml
#{displayName,javaType=java.lang.String,jdbcType=VARCHAR}
```

| Component | Role |
| --- | --- |
| Property path | Selects the value from the parameter structure |
| `javaType` | Clarifies the Java type when needed |
| `jdbcType` | Clarifies the JDBC type, especially useful when binding `null` |
| `typeHandler` | Picks a custom handler for that specific parameter mapping |

Not every placeholder needs to list every option. When the property has a clear type and suitable handler, the short form is usually enough.

With `Map<String, Object>`, nullable values, or inputs lacking static type info, declaring types at key positions avoids ambiguous inference.

`jdbcType=VARCHAR` must be a valid JDBC type name; it is not a Java class name, a column name, or a request for the driver to convert arbitrary data into a string. Java type, handler, and column type must be compatible.

When specifying `typeHandler`, ensure the handler accepts the right Java type and binds appropriately. Adding a custom handler will not make syntactically invalid SQL valid.

## 5. Complete Example: Saving and Finding Customers

### 5.1. Table

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    email VARCHAR(200) NOT NULL UNIQUE,
    display_name VARCHAR(200)
);
```

IDs in this example are provided by the application to keep the focus on parameter binding. `display_name` allows `NULL`; `email` is required and unique per the declared constraint.

### 5.2. JavaBean

```java
package vn.example.customer;

public class Customer {
    private Long id;
    private String email;
    private String displayName;

    public Customer() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

### 5.3. Mapper Interface

```java
package vn.example.customer;

import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    int insert(Customer customer);

    Customer findByEmail(@Param("email") String email);

    int updateDisplayName(
        @Param("id") long id,
        @Param("displayName") String displayName
    );
}
```

### 5.4. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="vn.example.customer.CustomerMapper">
    <resultMap id="customerResult" type="vn.example.customer.Customer">
        <id property="id" column="id" />
        <result property="email" column="email" />
        <result property="displayName" column="display_name" />
    </resultMap>

    <insert id="insert" parameterType="vn.example.customer.Customer">
        INSERT INTO customer (id, email, display_name)
        VALUES (
            #{id,jdbcType=BIGINT},
            #{email,jdbcType=VARCHAR},
            #{displayName,jdbcType=VARCHAR}
        )
    </insert>

    <select id="findByEmail" resultMap="customerResult">
        SELECT id, email, display_name
        FROM customer
        WHERE email = #{email,jdbcType=VARCHAR}
    </select>

    <update id="updateDisplayName">
        UPDATE customer
        SET display_name = #{displayName,jdbcType=VARCHAR}
        WHERE id = #{id,jdbcType=BIGINT}
    </update>
</mapper>
```

`parameterType` in `insert` describes the input bean; it does not create a variable named `customer`. The two statements using `@Param` rely on their named parameter structures; they do not need `parameterType` just for SQL to read their values.

`resultMap` handles reading data back to Java. It does not rename input placeholders and does not replace `@Param`.

### 5.5. Call Using Quotes in Data

The snippet below assumes `factory` is connected to the DB, has loaded the Mapper, and uses an executor mode allowing immediate row-count checks, such as `SIMPLE`:

```java
Customer customer = new Customer();
customer.setId(101L);
customer.setEmail("o'hara@example.test");
customer.setDisplayName("O'Hara");

try (SqlSession session = factory.openSession(false)) {
    try {
        CustomerMapper mapper = session.getMapper(CustomerMapper.class);

        if (mapper.insert(customer) != 1) {
            throw new IllegalStateException("Failed to insert customer");
        }

        Customer found = mapper.findByEmail("o'hara@example.test");
        if (found == null || !customer.getEmail().equals(found.getEmail())) {
            throw new IllegalStateException("Incorrect search result");
        }

        if (mapper.updateDisplayName(101L, null) != 1) {
            throw new IllegalStateException("Failed to update customer");
        }

        session.commit();
    } catch (RuntimeException ex) {
        session.rollback();
        throw ex;
    }
}
```

`SqlSession` is imported from `org.apache.ibatis.session`; the other types are from the example package. In a real system, validate inputs properly before calling the Mapper.

There is no manual quoting or email escaping in Java. The `null` value when updating `displayName` is bound as `VARCHAR`, and the column permits `NULL`.

The example uses plain MyBatis with application-managed transactions. Under Spring integration, use the integration's session and transaction manager instead of manually committing inside a Mapper participating in a Spring transaction.

## 6. Null: Data Binding and SQL Conditions Are Separate Concerns

### 6.1. Binding Null for a Column

```xml
SET display_name = #{displayName,jdbcType=VARCHAR}
```

If `displayName` is `null`, MyBatis takes the appropriate `null`-binding path. With handlers built on `BaseTypeHandler`, the `null` path is separate from `setNonNullParameter` used for non-null values.

Declaring `jdbcType` on a nullable parameter provides an explicit JDBC type. However, a `NOT NULL` column will still reject the data; a valid bind type does not bypass database constraints.

Do not replace `null` with the string `"null"` unless business logic genuinely wants to store those four characters. SQL `NULL`, an empty string, and `"null"` are distinct states.

### 6.2. Binding Null Does Not Turn Equality into IS NULL

```xml
WHERE display_name = #{displayName,jdbcType=VARCHAR}
```

When the parameter is `null`, this remains an equality comparison against a parameter holding SQL `NULL`; it does not automatically become `display_name IS NULL`. In an ordinary `WHERE` clause, that comparison will not select `NULL` rows as a developer might intend.

If the contract requires `null` to match `NULL` columns, construct the appropriate SQL structure:

```xml
<choose>
    <when test="displayName == null">
        WHERE display_name IS NULL
    </when>
    <otherwise>
        WHERE display_name = #{displayName,jdbcType=VARCHAR}
    </otherwise>
</choose>
```

This snippet is for a statement searching by `displayName` with that parameter; it is not a replacement for `findByEmail` in the main Mapper.

A different contract might specify that `null` omits the filter condition. Two contracts yield two different queries, so decide before writing dynamic SQL.

## 7. Do Not Wrap Binding Placeholders in Quotes

Right:

```xml
WHERE email = #{email}
```

Wrong for ordinary string binding:

```xml
WHERE email = '#{email}'
```

MyBatis still parses the placeholder expression, but the surrounding quotes place `?` inside a SQL string literal. The driver may not recognize it as a parameter marker, causing parameter index/count errors or unexpected results.

Similarly, do not write:

```xml
WHERE display_name LIKE '%#{keyword}%'
```

The straightforward approach is preparing the full pattern and binding it:

```java
String pattern = keyword + "%";
```

```xml
WHERE display_name LIKE #{pattern,jdbcType=VARCHAR}
```

This is a standalone snippet requiring a parameter named `pattern`. Validate `keyword` for `null` and search policy before constructing the pattern.

Binding does not strip wildcard meaning from `%` and `_` in `LIKE`. If literal character matching is required, escape them per DB rules and use an appropriate `ESCAPE` clause. That is a search-semantics issue, distinct from protecting SQL syntax boundaries.

## 8. Placeholders Do Not Replace Table Names, Column Names, or Keywords

`#{...}` represents a value in SQL positions that accept parameters. It is not a mechanism for substituting arbitrary parts of the SQL language.

| Syntax | Why It Does Not Achieve the Intent |
| --- | --- |
| `FROM #{tableName}` | A placeholder is not a table name |
| `ORDER BY #{columnName}` | Binding a value does not select a column by that name |
| `ORDER BY id #{direction}` | A placeholder cannot replace `ASC` or `DESC` keywords |
| `WHERE #{condition}` | A bound value does not become a conditional expression |

For sorting options, build predefined SQL structural branches:

```xml
ORDER BY
<choose>
    <when test="sortKey == 'email'">
        email ASC, id ASC
    </when>
    <otherwise>
        id ASC
    </otherwise>
</choose>
```

If you truly must inject an identifier with `${...}`, map the choice from a tightly controlled allowlist of identifiers rather than passing untrusted input verbatim. Do not convert the entire query to `${...}` just because one structural slot cannot be bound.

In value positions such as `WHERE id = #{id}` or `SET display_name = #{displayName}`, continue using normal parameter binding.

## 9. One Placeholder Does Not Represent an Entire IN List

Suppose you need to search by IDs `101`, `102`, `103`. Do not pass a CSV string and expect:

```xml
WHERE id IN (#{ids})
```

to expand into three numeric values. A standard placeholder represents one bound value, not a list of SQL syntax items.

For collections, use `<foreach>` to produce the right number of placeholders:

```xml
WHERE id IN
<foreach collection="ids" item="item" open="(" separator="," close=")">
    #{item,jdbcType=BIGINT}
</foreach>
```

The method for this scenario can accept:

```java
List<Customer> findByIds(@Param("ids") List<Long> ids);
```

This is a separate extension requiring its own statement, result mapping, and `List` import. With three IDs, the SQL looks like `WHERE id IN (?, ?, ?)` with three bound values.

You must define behavior for empty or `null` lists. You can return an empty list before calling the Mapper; do not let dropping the `IN` condition accidentally turn into a full-table query. For very large lists, consider parameter limits and database query strategies as well.

## 10. Reusing the Same Value and Binding Order

One parameter can appear in multiple places:

```xml
WHERE email = #{text}
   OR display_name = #{text}
```

The corresponding SQL has two question marks:

```sql
WHERE email = ? OR display_name = ?
```

The `text` value is bound at each slot. There is no need to create two separate Java fields just because the SQL references the same data twice.

Conversely, field order in a JavaBean or parameter declaration order in an interface is not how JDBC positions are determined. Parameter mappings are constructed according to the concrete SQL of the invocation.

When troubleshooting, inspect the generated SQL and the named parameter structure. Do not manually add question marks in XML to compensate for a misspelled placeholder without providing a corresponding mapping.

## 11. TypeHandler, Prepared Statements, and What Is Not Guaranteed Automatically

### 11.1. Type Conversion Is Part of Binding

MyBatis picks a handler based on type metadata and mapping configuration. An enum stored by code, a domain type, or specialized date/time values may need a custom handler or explicit configuration.

When a type error occurs, check the Java property type, `jdbcType`, handler, and column type. Using `${...}` to dodge a bind error changes the execution mechanism and can introduce new bugs rather than fixing the underlying conversion issue.

### 11.2. Binding Does Not Guarantee the Same Physical Statement Is Reused Forever

Keeping SQL shape stable across varying values creates favorable conditions for statement reuse. However, how far statements, server-side prepared statements, or execution plans are reused depends on the Executor, driver, connection pool, and DB.

Do not conclude `#{...}` alone guarantees one prepare across the entire application. Nor should you conclude every call produces the same SQL when dynamic SQL, `IN` lists, or optional clauses are present.

### 11.3. Binding Does Not Determine Commit or Valid Row Counts

A properly bound update can still affect `0` rows if the condition matches nothing. That is not necessarily a JDBC error, though it may be a business failure you need to handle.

With `BATCH`, the immediate return value from an update call is not the final per-statement row count. Process results after flush according to your batch strategy and driver behavior. Binding mechanics do not erase that distinction.

Binding and execution also do not create business transaction boundaries on their own. Commit, rollback, and coordinating multiple writes must be managed through the application's transaction mechanism.

### 11.4. Binding Does Not Replace Authentication and Authorization

`WHERE tenant_id = #{tenantId}` can still read unauthorized data if a service accepts an arbitrary tenant from the user. Placeholders protect how values are passed into SQL syntax; the application still needs to verify whether the caller is authorized to use that value.

## 12. Observation and Testing

### 12.1. Reading SQL Alongside Parameter Info

A conceptual view of what to inspect:

```text
SQL: SELECT id, email, display_name FROM customer WHERE email = ?
Parameter: o'hara@example.test, string type
```

Actual log formatting depends on the logging library and driver/proxy. Some tools render SQL with values spliced in for readability, so do not use a single display line as sole proof of the binding mechanism.

Do not log passwords, tokens, or unnecessary personal data. In practice exercises, choose deliberate sample data to trace parameters.

### 12.2. Meaningful Test Cases

| Scenario | What to Verify |
| --- | --- |
| Normal string | Reads/writes data properly |
| String with quotes | Remains a value; does not alter condition structure |
| Unicode string | Stored and retrieved intact per DB/driver/encoding |
| `displayName` `null` | SQL `NULL` bound cleanly when column permits |
| Equality condition with `null` | `IS NULL` or omit-filter contract handled explicitly |
| Wrong `@Param` name | Error identified as a parameter-naming contract mismatch |
| Empty ID list | Does not generate invalid SQL or fetch unintended rows |
| Update matching no ID | `0` affected rows interpreted properly by business logic |

Testing against an appropriate DB/driver verifies SQL syntax, bind types, and actual stored data. Mocking the Mapper does not prove XML placeholders were processed properly by MyBatis.

For write operations, verify state after commit using an independent session or connection, and test rollback on errors. A Java object still holding the expected value does not prove the data was persisted.

## 13. Common Errors

| Symptom | What to Check |
| --- | --- |
| Parameter `email` not found | Does `@Param` or bean/map structure use the right name? |
| No property named `customer` | Was the Java variable prefix wrongly added for a root bean? |
| JDBC parameter index error | Were quotes placed around placeholders, or did generated SQL mismatch mappings? |
| Type error when passing `null` | `jdbcType`, handler, and column constraints |
| Query misses `NULL` rows | Using equality `=` instead of `IS NULL` per intended contract |
| `ORDER BY` fails to sort by the intended column | Using value binding for an identifier |
| `IN` receives one string instead of multiple IDs | Need a collection and `foreach` instead of CSV in one placeholder |
| Right in source, wrong at runtime | Actual loaded XML, resource filtering, and active factory |

Read the root cause of exceptions and inspect the exact SQL for the call. A parameter-name bug, a JDBC type bug, and a SQL syntax error each require different fixes.

## 14. Self-Check Exercises

### Exercise 1 — Explaining Binding

A Mapper has `WHERE email = #{email}` and the input contains a quote. Why is there no need to wrap the placeholder in quotes or escape the quote in Java?

**Suggested Answer:** The value is bound separately via JDBC. The quote stays inside the data and is not concatenated into SQL syntax by application code.

### Exercise 2 — Fixing a String Error

Fix `WHERE display_name = '#{name}'` for a method with `@Param("name") String value`.

**Suggested Answer:** Use `WHERE display_name = #{name}`. The placeholder takes its name from `@Param`, not the variable name `value`, and needs no outer quotes.

### Exercise 3 — Determining Null Semantics

A feature wants to find customers without a display name. Will passing `null` into `WHERE display_name = #{displayName}` automatically match those rows?

**Suggested Answer:** No. You need `display_name IS NULL` when the search contract requires it; binding `null` does not change the SQL operator.

### Exercise 4 — Choosing a Sort Column

Why is `ORDER BY #{column}` not a safe or meaningful way to choose a column name?

**Suggested Answer:** Binding represents a value, not an identifier. Use fixed SQL branches or map from a controlled set of choices to valid identifiers.

### Exercise 5 — Counting Parameter Positions

SQL has `WHERE email = #{text} OR display_name = #{text}`. How many bind positions are there, and how many differently named Java properties are needed?

**Suggested Answer:** Two bind positions, but only one value named `text` reused in both places.

## 15. Key Takeaways

`#{...}` expresses a value for MyBatis to retrieve from the parameter structure and bind into a JDBC statement. It keeps data separate from SQL syntax, cooperates with `TypeHandler`s for type conversion, and does not need single quotes around it.

Use placeholders for **values**, keep table/column names and structural branches under tight control, and define `null` and data-type semantics explicitly. Reading parameter names accurately and checking both the SQL and bound values gives you a solid foundation for writing consistent Mappers and meaningful data-access tests.