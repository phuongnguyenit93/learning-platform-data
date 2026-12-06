# Distinguishing Configuration Placeholders from SQL Statement Parameters

## Lesson Objectives

In MyBatis, `${...}` can appear both in connection configuration and inside Mapper content, while `#{...}` is typically used in SQL statements. Remembering only the bracket shapes is not enough: you must determine **where the variable comes from, when it is processed, and how it enters SQL**.

In the **Configuration** chapter of the **MYBATIS** module, this lesson helps you separate variables used for application initialization from input data for individual queries. Separating these two groups properly lets Java applications keep control over SQL authoring while mapping parameters and results consistently. This is the foundation before expanding into Mappers, dynamic SQL, `TypeHandler`, transactions, cache, batching, and Spring Boot integration.

After this lesson, you will be able to:

- Identify configuration placeholders and business parameters within a Mapper.
- Explain the difference between text substitution and JDBC value binding.
- Avoid concatenating untrusted input directly into SQL.
- Handle table names, column names, sorting, LIKE, and IN lists properly.
- Detect cases where a configuration variable prematurely substitutes an expression intended for Mapper runtime.

## 1. Three Mechanisms to Distinguish

The two commonly seen notations actually relate to three mechanisms:

| Mechanism | Example | Value Source | Primary Timing | Result |
| --- | --- | --- | --- | --- |
| Configuration placeholder | `${db.url}` in DataSource config | MyBatis configuration properties | When reading and building configuration | Configuration text after substitution |
| SQL parameter binding | `WHERE id = #{id}` | Mapper invocation parameter | Building and executing statement for the call | JDBC placeholder and separate bound value |
| Dynamic SQL text insertion | `ORDER BY ${sortColumn}` | Dynamic SQL parameter context, if expression remains at runtime | When building SQL for the call | SQL text directly containing the inserted value |

A common source of confusion is that `${...}` appears in both the first and last rows. Its exact meaning depends on the processing context, not just the symbol.

`#{...}` performs value binding inside MyBatis SQL. Writing `#{db.url}` in DataSource configuration does not turn it into a configuration lookup; at that location it is not processed by SQL binding.

## 2. Configuration Placeholders: Preparing the Application Before Querying

### 2.1. Example in mybatis-config.xml

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
    PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
    <properties>
        <property name="app.schema" value="app_local" />
    </properties>

    <environments default="local">
        <environment id="local">
            <transactionManager type="JDBC" />
            <dataSource type="POOLED">
                <property name="driver" value="${db.driver}" />
                <property name="url" value="${db.url}" />
                <property name="username" value="${db.username}" />
                <property name="password" value="${db.password}" />
            </dataSource>
        </environment>
    </environments>

    <mappers>
        <mapper resource="example/customer/CustomerMapper.xml" />
    </mappers>
</configuration>
```

Here `${db.url}` is a slot filled with the connection URL before the application uses the data source. It is not a parameter to a customer lookup method and is not sent to the DB via `PreparedStatement.setString()`.

Suppose the bootstrap code prepares properties as follows:

```java
Properties properties = new Properties();
properties.setProperty("db.driver", "org.postgresql.Driver");
properties.setProperty("db.url", requireEnv("DB_URL"));
properties.setProperty("db.username", requireEnv("DB_USER"));
properties.setProperty("db.password", requireEnv("DB_PASSWORD"));

try (Reader reader = Resources.getResourceAsReader("mybatis-config.xml")) {
    SqlSessionFactory factory = new SqlSessionFactoryBuilder()
        .build(reader, "local", properties);
    // Store factory in the application's lifecycle-managed component for reuse.
}
```

Imports belong to `java.util`, `java.io`, `org.apache.ibatis.io`, and `org.apache.ibatis.session`. The environment-variable helper can live in the bootstrap class:

```java
private static String requireEnv(String name) {
    String value = System.getenv(name);
    if (value == null || value.trim().isEmpty()) {
        throw new IllegalStateException("Missing environment variable: " + name);
    }
    return value;
}
```

The example uses PostgreSQL for consistency with the pagination syntax shown later; a compatible JDBC driver and DB are required. This validation helper assumes all required connection values are non-empty per the example's policy. Systems allowing empty fields must validate each key individually.

MyBatis does not automatically put all OS environment variables into properties just because they are written inside `${...}`. Java code or a configuration-management framework must supply those values.

### 2.2. Properties Precedence

If the same key exists in multiple sources, the usual processing order is:

1. Values declared inside the body of `<properties>`.
2. Values read from the `resource` or `url` attribute of that element, overriding matching keys.
3. Properties passed to the `build` method, overriding earlier sources.

For example, if XML declares `app.schema=app_local` while bootstrap code passes `app.schema=app_test`, the final configuration uses `app_test` for that key.

Do not declare both `resource` and `url` on the same properties element. If using an external properties resource, ensure it is actually loaded and exists on the classpath or configured location.

### 2.3. Impact of Configuration Changes

Values substituted while reading configuration do not change dynamically per Mapper call. Changing an environment variable after the factory is built does not make already-parsed SQL switch to a new schema.

Likewise, mutating a properties object retained by application code is not a safe mechanism to reconfigure a factory actively serving queries. Configuration should be fully prepared before publishing the factory to the application.

## 3. SQL Parameters: Data for Each Mapper Invocation

### 3.1. Mapper Receiving Business Parameters

```java
package example.customer;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    Customer findById(@Param("id") long id);

    List<Customer> findByEmailPattern(@Param("pattern") String pattern);

    List<Customer> findPage(
        @Param("sortKey") String sortKey,
        @Param("limit") int limit,
        @Param("offset") int offset
    );
}
```

In this example, `Customer` is a JavaBean with a no-arg constructor, getters/setters, and properties `Long id`, `String email`, and `String displayName`. SQL results must map clearly to these properties.

`@Param` defines the access name inside the Mapper. The name `id` here belongs to the Mapper call, unlike configuration keys such as `db.url` or `app.schema`.

### 3.2. Binding an ID

In Mapper XML:

```xml
<select id="findById" resultMap="customerResult">
    SELECT id, email, display_name
    FROM ${app.schema}.customer
    WHERE id = #{id}
</select>
```

Suppose `app.schema` was substituted with `app_local` when loading the Mapper and the application calls `findById(101L)`. The SQL used for the prepared statement has the form:

```sql
SELECT id, email, display_name
FROM app_local.customer
WHERE id = ?
```

The value `101L` is bound separately at the parameter position. Different values can share that SQL shape:

```text
Call 1: SQL has ?, parameter id = 101
Call 2: SQL has ?, parameter id = 205
```

The exact data type and JDBC setter call are coordinated by MyBatis with `TypeHandler`. `#{...}` is not simply wrapping quotes around an input string.

### 3.3. Null Parameters and JDBC Type

For a column or operation that may receive null values, the syntax can include the appropriate JDBC type:

```xml
UPDATE ${app.schema}.customer
SET display_name = #{displayName,jdbcType=VARCHAR}
WHERE id = #{id}
```

This snippet assumes the corresponding method has parameters named `displayName` and `id`; it is an isolated binding example not added to the interface above.

The declared type must match the column and driver, especially when binding `null`. Do not switch to `${displayName}` to dodge type errors: that changes data binding into raw SQL text insertion rather than fixing type mapping.

## 4. `${...}` in Dynamic SQL Is Text Insertion

### 4.1. One Symbol Change Alters the Mechanism

Compare:

```xml
<!-- Binds the input value. -->
WHERE email = #{email}
```

```xml
<!-- Do not use with untrusted input. -->
WHERE email = '${email}'
```

In the second variant, if `${email}` is evaluated as a dynamic SQL expression at Mapper invocation time, the returned text is placed directly into the SQL statement. MyBatis does not automatically turn that content into a safe JDBC value.

For example, a string containing quotes and SQL expressions can break out of the intended condition. Wrapping single quotes around `${email}` does not create the data boundary of a prepared statement.

With `#{email}`, the same input string is bound as a search value. The content of the value never becomes SQL operators or structure.

### 4.2. Do Not Wrap Quotes Around Bound Placeholders

Correct:

```xml
WHERE email = #{email}
```

Incorrect:

```xml
WHERE email = '#{email}'
```

MyBatis processes `#{email}` into a JDBC placeholder, but the quotes in the second statement turn the question mark into an SQL string literal. That can cause parameter-count mismatches or binding errors; it is not how you pass a string.

Similarly, write `WHERE id = #{id}` for numbers. You do not choose different manual quoting styles based on data type.

### 4.3. Parameter Binding Does Not Replace Business Validation

A query `WHERE tenant_id = #{tenantId}` can still access unauthorized data if the application lets users arbitrarily choose any tenant. Prepared statements protect the syntactic boundary between data and SQL; authentication, authorization, and value validation still belong to the application.

For pagination, validate that `limit` is within allowed bounds and `offset` is non-negative. Proper binding does not stop a request from intentionally fetching excessive amounts of data.

## 5. Same `${...}` Syntax, Two Processing Times

### 5.1. Configuration Placeholders Can Also Appear in Mapper XML

The following SQL legitimately combines both mechanisms:

```xml
SELECT id, email, display_name
FROM ${app.schema}.customer
WHERE id = #{id}
```

Processing flow:

```mermaid
flowchart TD
    A[Properties: app.schema = app_local] --> B[Load Mapper XML]
    B --> C[Substitute configuration placeholders]
    C --> D[SQL retains WHERE id = # id in bind syntax]
    E[Mapper call: id = 101] --> F[Build SQL for invocation]
    D --> F
    F --> G[SQL with question mark and parameter mappings]
    G --> H[Bind 101 via JDBC]
    H --> I[DB executes]
```

Diagram labels illustrate the mechanism; the actual bind syntax remains `#{id}` as in the code. The schema is a fixed deployment choice, whereas the ID is data that varies per invocation.

If schema configuration is allowed, accept only controlled names appropriate for the DB. Configuration substitution is still text replacement; it does not automatically quote or validate an SQL identifier.

### 5.2. Variable Name Collisions Can Cause Early Substitution

Suppose properties contain:

```properties
sortColumn=id
```

While Mapper XML has:

```xml
ORDER BY ${sortColumn}
```

If this property is applied while parsing the Mapper, the expression may already be replaced with `ORDER BY id` before the first Mapper call. A `sortColumn` parameter passed from Java afterward no longer has a `${sortColumn}` slot to influence as the author intended.

This is why you must not share short, ambiguous names between configuration variables and dynamic SQL variables. An easy-to-follow convention is:

- Configuration: `db.url`, `db.username`, `app.schema`.
- Mapper input: `id`, `pattern`, `sortKey`, `limit`, `offset`.

Naming conventions only reduce confusion. Business data should still be bound with `#{...}`, and SQL structure should still be chosen in a controlled manner.

### 5.3. An Unresolved Placeholder Is Not Proof It Became a Parameter

If `db.url` is missing, do not assume MyBatis will look up a Mapper parameter with that name. The DataSource location does not go through Mapper dynamic SQL; an invalid configuration value can cause initialization or connection-acquisition errors.

In Mapper XML, a `${...}` not substituted during parsing may pass through to dynamic SQL and be evaluated against the input context, depending on location and how SQL is built. Do not rely on intentionally omitting a property as a mechanism to choose substitution timing.

Validate all required configuration keys before building, and use explicit syntax for business parameters.

## 6. Table Names, Column Names, and ORDER BY Are Not Bound Values

### 6.1. Why Not Write FROM #{tableName}?

JDBC placeholders represent values in SQL positions where values are allowed. They do not arbitrarily replace table names, column names, keywords, or sort directions.

```xml
<!-- Not how you parameterize a table selection. -->
SELECT id FROM #{tableName}
```

This produces SQL with a question mark in the table-name position, which is normally invalid.

Similarly:

```xml
ORDER BY #{sortColumn}
```

Does not mean "sort by the column whose name is in the parameter." Depending on the DB, the statement may be rejected or treated as a constant value expression, failing to select an identifier.

### 6.2. Choosing from Fixed SQL Fragments

For a few sort options, use `<choose>` so the application only produces prewritten SQL fragments:

```xml
ORDER BY
<choose>
    <when test="sortKey == 'name'">
        display_name ASC, id ASC
    </when>
    <otherwise>
        id ASC
    </otherwise>
</choose>
```

`sortKey` is control data selecting a branch, not text inserted into SQL. Inputs not matching a declared branch fall into the default choice in the example.

If business requirements demand rejecting unknown keys, validate in the service before calling the Mapper instead of silently taking a default. When allowing ascending/descending direction, likewise choose from fixed keywords.

### 6.3. If You Truly Need to Insert an Identifier

Some situations require dynamic table or column names where enumerating every branch is impractical. In those cases, the inserted value must be mapped from an application-controlled allowlist, such as an enum or a map from keys to fixed identifiers.

```java
String column;
switch (requestedSort) {
    case "name":
        column = "display_name";
        break;
    case "id":
        column = "id";
        break;
    default:
        throw new IllegalArgumentException("Invalid sort key");
}
```

Only the `column` value chosen from the fixed set may be considered for a `${sortColumn}` slot in a Mapper designed for it. Do not pass raw `requestedSort` to the Mapper, do not merely check "not null," and do not treat stripping a few characters as a general solution.

For the configuration schema name in this lesson, control it similarly with an allowed set of deployment schemas, such as `app_local` and `app_test`. Do not use request parameters to override the schema at bootstrap.

## 7. Complete Mapper XML Example

The example below uses a PostgreSQL table with columns `id BIGINT`, `email VARCHAR`, and `display_name VARCHAR` in schema `app_local`. The schema and sample data must be created in the test DB before querying.

```sql
CREATE SCHEMA app_local;

CREATE TABLE app_local.customer (
    id BIGINT PRIMARY KEY,
    email VARCHAR(200) NOT NULL,
    display_name VARCHAR(200) NOT NULL
);

INSERT INTO app_local.customer (id, email, display_name)
VALUES (101, 'an@example.test', 'An');
```

Resource `example/customer/CustomerMapper.xml` using the interface already introduced:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.customer.CustomerMapper">
    <resultMap id="customerResult" type="example.customer.Customer">
        <id property="id" column="id" />
        <result property="email" column="email" />
        <result property="displayName" column="display_name" />
    </resultMap>

    <select id="findById" resultMap="customerResult">
        SELECT id, email, display_name
        FROM ${app.schema}.customer
        WHERE id = #{id}
    </select>

    <select id="findByEmailPattern" resultMap="customerResult">
        SELECT id, email, display_name
        FROM ${app.schema}.customer
        WHERE email LIKE #{pattern}
        ORDER BY id
    </select>

    <select id="findPage" resultMap="customerResult">
        SELECT id, email, display_name
        FROM ${app.schema}.customer
        ORDER BY
        <choose>
            <when test="sortKey == 'name'">
                display_name ASC, id ASC
            </when>
            <otherwise>
                id ASC
            </otherwise>
        </choose>
        LIMIT #{limit} OFFSET #{offset}
    </select>
</mapper>
```

Each mechanism has a clear role:

- `${app.schema}` is a deployment configuration choice substituted when loading Mapper XML.
- `#{id}`, `#{pattern}`, `#{limit}`, and `#{offset}` are values bound per invocation.
- `<choose>` selects the ORDER BY structure from fixed SQL branches.
- `resultMap` maps returned data; it does not determine how inputs are bound.

Example calls in an open session:

```java
CustomerMapper mapper = session.getMapper(CustomerMapper.class);

Customer customer = mapper.findById(101L);
List<Customer> matches = mapper.findByEmailPattern("an%");
List<Customer> page = mapper.findPage("name", 20, 0);
```

At the service layer, validate `limit`, `offset`, sort keys, and search inputs per the application contract. This example focuses on configuration and parameters rather than implementing the entire service or session management.

## 8. Two Error-Prone Scenarios: LIKE and IN

### 8.1. LIKE Requires the Pattern as a Single Value

Do not write:

```xml
WHERE email LIKE '%#{keyword}%'
```

Quotes wrapping a bound placeholder prevent the statement from meaning what you expect. The simple approach is to build the pattern in Java and bind the whole string:

```java
String pattern = keyword + "%";
List<Customer> customers = mapper.findByEmailPattern(pattern);
```

`keyword` must be checked for null and length policies before this step. Because `pattern` is still passed via `#{pattern}`, quotes inside its content do not become SQL syntax.

However, `%` and `_` characters inside the pattern still carry LIKE wildcard meaning. If the requirement is a literal prefix search, escape wildcards according to the rules and `ESCAPE` clause appropriate for the DB. Parameter binding does not automatically turn wildcard search into literal search.

### 8.2. IN Requires Multiple Bind Positions

Do not use a CSV string as a single parameter list:

```xml
WHERE id IN (#{ids})
```

If `ids` is the string `"101,102,103"`, a single placeholder does not turn into three numeric values. For a collection, use `<foreach>`:

```xml
<select id="findByIds" resultMap="customerResult">
    SELECT id, email, display_name
    FROM ${app.schema}.customer
    WHERE id IN
    <foreach collection="ids" item="item" open="(" separator="," close=")">
        #{item}
    </foreach>
    ORDER BY id
</select>
```

Corresponding additional method:

```java
List<Customer> findByIds(@Param("ids") List<Long> ids);
```

This is an optional extension to the main Mapper. With three IDs, the SQL has three question marks, each ID bound individually. Do not replace it with `${ids}` using a caller-concatenated string.

Define behavior for null or empty lists before running the Mapper. One option is returning an empty list directly in the service; another is generating an always-false condition. Do not let an omitted condition accidentally turn the query into a full-table scan, and do not assume `IN ()` is valid on every DB.

## 9. Combining with Spring Boot and Other Configuration Mechanisms

Spring also uses `${...}` placeholder syntax and has its own configuration system. An expression processed by Spring is not automatically part of MyBatis's properties processing.

Identify who actually loads the configuration:

- Spring can create and configure the DataSource from the application environment.
- MyBatis receives the DataSource and necessary properties through the integration mechanism.
- SQL Mappers still need to distinguish `#{...}` binding from `${...}` text insertion.

Do not assume a key existing in Spring configuration will be substituted by MyBatis in Mapper XML unless a mechanism passes that key into MyBatis configuration. Likewise, do not mix framework expressions with Mapper method parameters.

When there are multiple factories or multiple data sources, check which factory a Mapper belongs to and which properties set that factory receives. Fixing a key name in one file is not enough if that file is not the configuration source being used.

## 10. Diagnosing via SQL and Parameters

A query using binding is typically observed in two parts:

```text
SQL: SELECT id, email FROM app_local.customer WHERE id = ?
Parameter: 101, appropriate integer type
```

Exact log output depends on the logging implementation. Some tools display SQL with values interpolated for readability, so you cannot rely solely on the appearance of a single log line to conclude whether a prepared statement was used.

When diagnosing, separate three layers:

| Question | Data to Inspect |
| --- | --- |
| Was configuration resolved properly? | Environment, loaded resources, non-sensitive values after merging properties |
| Does the concrete SQL have the right structure? | Schema, table/column names, dynamic SQL branches, and placeholder count |
| Are the bound values right? | Parameter names, Java/JDBC types, order, and test-appropriate values |

Do not log passwords, tokens, or full personal data just to observe binding. Choose test data and appropriate log levels during testing.

Common symptoms:

| Symptom | Cause to Check |
| --- | --- |
| JDBC URL still contains `${db.url}` | Property not supplied or not loaded as intended |
| Table name at DB contains `?` or SQL fails at FROM | Used `#{...}` for an identifier |
| Parameter position or count error | Placed `#{...}` inside quotes; generated SQL mismatches parameter mappings |
| Query misbehaves when input contains quotes | Interpolating raw text instead of binding values |
| Changing sort parameter does not change SQL | May have been substituted at configuration time or dynamic SQL branch is wrong |
| Parameter not found | `@Param`, property name, and parameter path do not match |
| `null` causes type error | Column type, TypeHandler, and jdbcType need inspection |

## 11. Testing Key Behaviors

A small but meaningful test suite should include:

1. **Two ID values:** the same method accepts two different IDs and returns matching data without changing connection config.
2. **String containing quotes:** input is searched as data without altering the SQL condition structure.
3. **Invalid sort key:** service rejects it or Mapper takes the default branch per contract.
4. **Pattern with wildcards:** results reflect the chosen wildcard or literal search policy.
5. **Empty ID list:** does not produce invalid SQL or accidentally drop the condition.
6. **Missing required property:** bootstrap fails clearly instead of connecting elsewhere via an unintended default.
7. **Schema override in test environment:** Mapper uses the configured schema properly while ID values remain bound per call.

Testing against an appropriate DB/driver verifies both SQL and binding. Mocking the Mapper only verifies how the service calls the method; it does not prove placeholders are handled properly at JDBC level.

## 12. Self-Check Exercises

### Exercise 1 — Classify Expressions

Classify the cases:

```text
A. DataSource URL: ${db.url}
B. WHERE id = #{id}
C. ORDER BY ${sortColumn}
D. FROM ${app.schema}.customer
```

**Suggested Answer:** A is configuration. B is value binding. C may be dynamic SQL insertion if not already substituted by properties; requires identifier control. D is designed as configuration schema replacement in this lesson, not binding. For C and D, you must identify the variable source and processing timing, not just look at the symbols.

### Exercise 2 — Fix an Email Lookup Query

Fix `WHERE email = '${email}'` so it treats strings containing quotes as data.

**Suggested Answer:** use `WHERE email = #{email}` and set the parameter name properly with `@Param` or an object property. Do not wrap quotes around bound placeholders and do not manually escape strings instead of binding.

### Exercise 3 — Explain a Column Selection Bug

A developer writes `ORDER BY #{sortColumn}` to prevent SQL injection. Why is the security intent right while the SQL fails to sort by the intended column?

**Suggested Answer:** JDBC placeholders represent values, not identifiers. Use fixed SQL branches or an allowlist mapping to controlled column names.

### Exercise 4 — Find the Cause of Early Substitution

Properties contain `tableName=customer_archive`; the Mapper has `FROM ${tableName}` and the service passes `tableName=customer_current`. Why might passing it from the service fail to switch the table?

**Suggested Answer:** the expression may already have been substituted by the property when loading the Mapper. Separate variable names, check configuration timing, and avoid designs that accept arbitrary table names from input.

## 13. Key Takeaways

Configuration placeholders prepare values for the application when building configuration. SQL parameters carry data for each Mapper invocation. In SQL, `#{...}` sets up value binding, whereas `${...}` can insert raw text directly into the statement if processed as dynamic SQL.

For every expression, identify **the value source, substitution timing, and position in SQL**. Use binding for business values, choose SQL structure from a controlled set, and validate configuration before publishing the factory. Making this distinction keeps queries clear, mappings consistent, and data behavior easier to test.