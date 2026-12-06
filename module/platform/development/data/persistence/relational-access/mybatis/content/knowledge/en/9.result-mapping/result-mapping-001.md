# Mapping SQL Columns to Java Properties

When a `SELECT` statement runs successfully, the database returns rows and columns, not yet the application's domain objects. MyBatis needs to determine which column goes into which Java property, convert the value to the appropriate data type, and construct the result object.

In the **Result Mapping** chapter of MYBATIS, this is the fundamental contract between SQL and Java. The application takes ownership of writing queries; MyBatis helps transfer JDBC data into objects consistently. A SQL query that is valid in SQL can still return objects missing data if column names, result labels, or mapping configurations do not match.

This lesson focuses on a flat result row. The SQL examples use PostgreSQL to clearly show case-sensitive alias syntax. The principles of `resultType`, `resultMap`, and property mapping still apply when switching database engines, though SQL syntax and type conversion capabilities must fit the target environment.

## 1. From ResultSet to Java Objects

Suppose the database returns a row:

```text
customer_id | full_name     | email_address
------------+---------------+----------------------
101         | Nguyễn An     | an@example.test
```

The application wants to receive:

```text
CustomerView {
    id          = 101
    displayName = "Nguyễn An"
    email       = "an@example.test"
}
```

Humans can easily see the corresponding fields, but the names on the two sides differ. MyBatis does not automatically infer that `full_name` carries the domain meaning of `displayName`.

The processing flow can be visualized as follows:

```text
SQL is executed
    → JDBC returns ResultSet with column metadata
    → MyBatis selects mapping and target Java type
    → TypeHandler reads and converts values
    → Java object receives data
    → mapper returns one object or a result collection
```

There are two separate questions:

1. **Name mapping:** which column corresponds to which property?
2. **Type mapping:** how is the JDBC value read and converted into which Java type?

Changing an alias only resolves the name relationship. It does not automatically turn every string into a date or every code into an enum according to business rules.

## 2. Original Column Names and Result Column Labels

In the SQL statement:

```sql
SELECT customer_id AS id
FROM customer;
```

`customer_id` is the column name in the table. `id` is the column label in the query result.

Under the typical configuration with `useColumnLabel=true`, MyBatis uses the column label provided by JDBC. Therefore, if an alias is specified, result mapping needs to target that alias, not just the physical table column name.

| SQL | Expected result label | Property that can be auto-mapped |
|---|---|---|
| `customer_id AS id` | `id` | `id` |
| `full_name AS "displayName"` | `displayName` | `displayName` |
| `credit_limit` | `credit_limit` | `creditLimit` if underscore-to-camelCase rule is enabled |
| `COUNT(*) AS customer_count` | `customer_count` | Depends on the result type or declared mapping |

In PostgreSQL, double quotes in `AS "displayName"` preserve the casing of the alias. Other database engines may have different identifier quoting rules. Do not treat single quotes used for string literals as a portable column naming syntax across all databases.

`useColumnLabel` is a global setting that affects how metadata is read. Before diagnosing a configuration that uses aliases, check whether the application has changed this setting.

## 3. Practice Data and Target Class

### 3.1. The customer table

```sql
CREATE TABLE customer (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email_address VARCHAR(200),
    credit_limit DECIMAL(15, 2),
    is_active BOOLEAN,
    registered_at TIMESTAMP
);

INSERT INTO customer (
    customer_id, full_name, email_address,
    credit_limit, is_active, registered_at
)
VALUES (
    101, 'Nguyễn An', 'an@example.test',
    5000000.00, TRUE, TIMESTAMP '2026-01-15 09:30:00'
);

INSERT INTO customer (
    customer_id, full_name, email_address,
    credit_limit, is_active, registered_at
)
VALUES (
    102, 'Trần Bình', NULL,
    NULL, NULL, TIMESTAMP '2026-01-16 10:00:00'
);
```

The column names reflect the SQL underscore convention. The Java class below uses property names tailored for a screen view, with several names quite different from the column names.

### 3.2. The CustomerView class

```java
package example.customers;

import java.math.BigDecimal;
import java.time.LocalDateTime;

public class CustomerView {
    private Long id;
    private String displayName;
    private String email;
    private BigDecimal creditLimit;
    private Boolean enabled;
    private LocalDateTime registeredAt;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public BigDecimal getCreditLimit() {
        return creditLimit;
    }

    public void setCreditLimit(BigDecimal creditLimit) {
        this.creditLimit = creditLimit;
    }

    public Boolean getEnabled() {
        return enabled;
    }

    public void setEnabled(Boolean enabled) {
        this.enabled = enabled;
    }

    public LocalDateTime getRegisteredAt() {
        return registeredAt;
    }

    public void setRegisteredAt(LocalDateTime registeredAt) {
        this.registeredAt = registeredAt;
    }
}
```

This is a JavaBean with a default no-arg constructor and explicit setters. MyBatis can also map via constructors or other access mechanisms, but a simple bean makes it easy to observe the column-to-property relationship before moving to immutable models.

Nullable fields use reference types such as `Long`, `Boolean`, and `BigDecimal`. This makes it possible to represent the difference between `NULL`, `0`, and `false`.

## 4. Approach 1: `resultType` Combined with Explicit Aliases

`resultType` specifies the class of a single result object. If column labels match property names, MyBatis can automatically populate data without declaring each pair in XML.

Interface:

```java
package example.customers;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    CustomerView findByIdWithAliases(@Param("id") Long id);

    List<CustomerView> findAllWithAliases();

    CustomerView findByIdWithResultMap(@Param("id") Long id);
}
```

First mapped statement:

```xml
<select id="findByIdWithAliases"
        resultType="example.customers.CustomerView">
    SELECT
        customer_id AS id,
        full_name AS "displayName",
        email_address AS email,
        credit_limit AS "creditLimit",
        is_active AS enabled,
        registered_at AS "registeredAt"
    FROM customer
    WHERE customer_id = #{id}
</select>
```

The mapper elements in this lesson are placed inside a root element with the corresponding namespace:

```xml
<mapper namespace="example.customers.CustomerMapper">
    <!-- resultMaps and mapped statements are placed in this element. -->
</mapper>
```

In the alias approach, the mapping contract sits directly in the query's column list:

```text
customer_id  AS id             → setId(...)
full_name    AS "displayName"  → setDisplayName(...)
email_address AS email         → setEmail(...)
```

You do not need to enable `mapUnderscoreToCamelCase` to handle columns that already have aliases matching Java properties.

### `resultType` is the type of each row

A method returning a list uses the same element type:

```xml
<select id="findAllWithAliases"
        resultType="example.customers.CustomerView">
    SELECT
        customer_id AS id,
        full_name AS "displayName",
        email_address AS email,
        credit_limit AS "creditLimit",
        is_active AS enabled,
        registered_at AS "registeredAt"
    FROM customer
    ORDER BY customer_id
</select>
```

Even though the interface returns `List<CustomerView>`, `resultType` is still `CustomerView`. Do not declare `resultType="java.util.List"` expecting MyBatis to infer that each element must be `CustomerView`.

## 5. Approach 2: Underscore-to-camelCase Convention

A common convention is for a column name like `credit_limit` to correspond to the property `creditLimit`. You can enable this rule in MyBatis configuration:

```xml
<settings>
    <setting name="mapUnderscoreToCamelCase" value="true"/>
</settings>
```

When auto-mapping is active, the rule helps locate the corresponding property:

```text
credit_limit   → creditLimit
registered_at  → registeredAt
customer_id    → customerId
full_name      → fullName
```

The last two lines show an important limitation. The `CustomerView` class in this lesson has `id` and `displayName`, not `customerId` and `fullName`. Enabling the naming rule does not make MyBatis automatically deduce that domain relationship.

You can combine aliases for names with different meanings and the convention for names that only differ in formatting:

```sql
SELECT
    customer_id AS id,
    full_name AS "displayName",
    email_address AS email,
    credit_limit,
    is_active AS enabled,
    registered_at
FROM customer
WHERE customer_id = ?;
```

In this example:

- `id`, `displayName`, `email`, and `enabled` are clarified with aliases.
- `credit_limit` and `registered_at` rely on the underscore rule.

The `mapUnderscoreToCamelCase` setting is not enabled by default. Do not assume every MyBatis application shares the same behavior just because another project has it enabled.

This is also a global setting that can affect multiple mappers. If only one query has special naming, local aliases or a `resultMap` may express the requirement more clearly.

## 6. Approach 3: `resultMap` Declaring Each Column–Property Pair

When you want an explicit mapping relationship, different names, or configuration reused across multiple queries, you can use a `resultMap`.

```xml
<resultMap id="customerViewMap"
           type="example.customers.CustomerView"
           autoMapping="false">
    <id property="id" column="customer_id"/>
    <result property="displayName" column="full_name"/>
    <result property="email" column="email_address"/>
    <result property="creditLimit" column="credit_limit"/>
    <result property="enabled" column="is_active"/>
    <result property="registeredAt" column="registered_at"/>
</resultMap>
```

Query using this map:

```xml
<select id="findByIdWithResultMap" resultMap="customerViewMap">
    SELECT
        customer_id,
        full_name,
        email_address,
        credit_limit,
        is_active,
        registered_at
    FROM customer
    WHERE customer_id = #{id}
</select>
```

Meaning of the names:

| Location | What does it point to? |
|---|---|
| `id="customerViewMap"` | Identifier name of the mapping configuration in the mapper |
| `type="example.customers.CustomerView"` | Target Java class |
| `property="displayName"` | Java property |
| `column="full_name"` | Column label MyBatis reads from the query result under typical configuration |
| `resultMap="customerViewMap"` | Reference to the mapping configuration used by the statement |

`autoMapping="false"` ensures the example relies strictly on the declared pairs. If the query adds a new column, that column will not automatically populate another property outside this list.

Do not set both `resultType` and `resultMap` on the same statement expecting the two configurations to complement each other. Choose one way to describe the result for that statement.

### `id` in `resultMap` does not create a table key

The `<id>` element represents an identifier property in the mapping model and is especially useful when handling nested result structures. It does not create a `PRIMARY KEY`, generate new values, or replace database constraints.

In a flat result, declaring `<id>` also does not mean MyBatis will automatically add `DISTINCT` or arbitrarily merge rows with the same ID. Row count and result structure come first from the SQL query and the designed mapping.

### If SQL uses an alias, `resultMap` must use the exact label

Suppose you change the query to:

```sql
SELECT customer_id AS customer_key
FROM customer;
```

When using column labels, the corresponding mapping is:

```xml
<id property="id" column="customer_key"/>
```

Keeping `column="customer_id"` while the result set only provides the label `customer_key` can break the mapping match. Do not modify SQL alone and ignore the result contract.

## 7. How Are Data Types Converted?

After resolving the name relationship, MyBatis uses type information and a `TypeHandler` to read the value from JDBC and assign it in Java.

In the example:

| SQL column | Java property | Reason for choice |
|---|---|---|
| `BIGINT` | `Long` | Represents integer values and an absent state if needed |
| `VARCHAR` | `String` | Character string |
| `DECIMAL(15, 2)` | `BigDecimal` | Preserves decimal precision required for credit limits |
| `BOOLEAN` | `Boolean` | Represents `true`, `false`, and `NULL` |
| `TIMESTAMP` without time zone | `LocalDateTime` | Fits date-time data without an offset in the example |

Usually MyBatis can infer the target type from the bean property. When clarification is needed, a mapping can declare an appropriate `javaType` or `typeHandler`. There is no need to add every configuration attribute to every column just to make the XML longer.

A custom `TypeHandler` is useful when data follows a custom convention, such as string status codes that need to be converted into an enum. In that situation, giving an alias matching the property name only solves finding the target; the code conversion rule still needs to be designed.

Do not use `double` for a monetary value just because JDBC can convert a number to that type. Types must be chosen based on the data domain and calculation requirements, not merely on assignment compatibility.

## 8. `NULL` and Missing Data Have Different Meanings

For customer `102` in the sample data:

```text
email_address = NULL
credit_limit  = NULL
is_active     = NULL
```

A Java object can receive:

```text
email       = null
creditLimit = null
enabled     = null
```

If `boolean enabled` is used, the object cannot represent the third state. The default value `false` when a property has not been populated can be mistaken for an actual `FALSE` value in the table.

Similarly, an `id == null` property can arise from several causes:

- The source column is actually `NULL` in a result such as an outer join.
- The column was not selected in the query.
- The column label does not match the mapping.
- The property is unmapped or did not receive a value.

Do not immediately conclude that the database stores `NULL` just from looking at the Java object.

### Are setters always called for `NULL`?

Under typical configuration, `callSettersOnNulls` is off, so do not assume the setter is always called with `null`. With the bean in this lesson having no custom initializers, reference properties remain `null` by default.

If a class pre-initializes a value such as `enabled = true`, a column returning `NULL` without the setter being called can leave that initial value in place. Establish the `NULL` policy for the model and configuration rather than using Java default values to mask an unclear mapping.

Also distinguish **no rows** from **a row where a column is NULL**. A method finding one object by key returns `null` when the query returns no rows; whereas a valid customer row can still have a `NULL` email.

## 9. Mapper Return Types Express Result Multiplicity

For a query returning an object:

```java
CustomerView findByIdWithResultMap(@Param("id") Long id);
```

The typical contract is:

- No rows: returns `null`.
- One row: returns one `CustomerView`.
- More than one row: raises a result count error rather than picking the first row automatically.

For:

```java
List<CustomerView> findAllWithAliases();
```

Each row is mapped into one element. When there are no rows, an empty list is returned.

If only a single aggregate value is needed, a scalar type can be used:

```java
Long countAll();
```

```xml
<select id="countAll" resultType="java.lang.Long">
    SELECT COUNT(*) FROM customer
</select>
```

There is no need to create a six-property bean for a query that only returns a count. Conversely, a query returning multiple business columns should have an appropriate target structure rather than using a scalar type and expecting the remaining columns to be stored somewhere.

## 10. Can Returning a `Map` Replace a Bean?

A flexible alternative is returning a row as `Map<String, Object>`:

```java
java.util.Map<String, Object> findAsMap(
    @Param("id") Long id
);
```

```xml
<select id="findAsMap" resultType="map">
    SELECT customer_id, full_name, credit_limit
    FROM customer
    WHERE customer_id = #{id}
</select>
```

Here, map keys are based on the column names or labels used by the mapping mechanism; value types depend on JDBC data and how the result is read. There is no target class with a `setCreditLimit` setter to verify the contract as clearly as with a bean.

`mapUnderscoreToCamelCase` is not a tool that converts every `Map` key from `credit_limit` to `creditLimit`. If you want specific map keys, control the column labels and verify the result shape instead of inferring it from bean property lookup rules.

A `Map` can fit reporting data with changing structures. For stable data used across multiple layers, a typed DTO or bean usually makes SQL changes, typo detection, and data usage much clearer.

## 11. Joins Need Unambiguous Result Column Names

Suppose there is another table:

```text
account(account_id, customer_id, account_name)
```

A join query should explicitly select and name columns with clear intent:

```sql
SELECT
    c.customer_id AS customer_id,
    c.full_name AS customer_name,
    a.account_id AS account_id,
    a.account_name AS account_name
FROM customer c
JOIN account a ON a.customer_id = c.customer_id;
```

With a flat DTO having properties `customerId`, `customerName`, `accountId`, and `accountName`, you can rely on the enabled naming rule or a `resultMap` explicitly declaring each pair.

Avoid `SELECT *` across multiple tables and expecting MyBatis to distinguish columns with duplicate labels. If the result contains two columns both named `id` or `name`, reading by label may retrieve unexpected values.

A one-to-many join also introduces another issue: one customer can appear across multiple rows because they have multiple accounts. That is a data shape issue, not merely a column naming issue. Building one customer containing a list of accounts requires an appropriate model and relationship mapping; changing aliases or adding a single `<id>` does not automatically transform every flat result into that structure.

## 12. Reading Configuration in Both Input and Output Directions

The same statement can contain both:

```xml
WHERE customer_id = #{id}
```

and:

```xml
<id property="id" column="customer_id"/>
```

Both snippets use the word `id`, but they operate in opposite directions:

| Component | Data direction |
|---|---|
| `#{id}` | Takes a Java parameter value to pass into SQL |
| `column="customer_id"` | Selects a column in the JDBC result |
| `property="id"` | Selects the Java property receiving the result data |

Passing a parameter value correctly does not prove the result is mapped correctly. Conversely, a correct `resultMap` does not fix a SQL condition that fetches the wrong record.

Do not use value placeholders like `#{...}` in place of declaring result column names or column-to-property relationships. Parameter binding and result mapping are two separate responsibilities of a mapper.

## 13. How to Diagnose Missing Property Values

When `displayName` is `null` even though the table has the customer's name, trace the data path:

1. Check whether the query selects `full_name` and whether the condition retrieves the right record.
2. Identify the column label returned by the query, especially when aliases or expressions are present.
3. Check which `resultType` or `resultMap` the statement is using.
4. Compare actual property names and the Java class's value assignment path.
5. Check data types, `NULL` values, and conversion rules if the names already match.

Common scenarios:

| Symptom | Possible cause | Fix direction |
|---|---|---|
| All fields are missing data | Target type or column labels do not match; auto-mapping configuration differs from expected | Review `resultType`, aliases, and mapping configuration |
| Only `displayName` is `null` | Expecting the camelCase rule to map `full_name` to `displayName` automatically | Use an alias or explicit mapping |
| `creditLimit` is missing | Underscore rule is not enabled and no mapping exists | Add an alias, `resultMap`, or appropriate convention |
| Changing an alias breaks old mapper | `resultMap.column` still uses the old label | Update the result contract alongside the SQL |
| Numeric or date/time conversion error | Java type and JDBC value are incompatible | Choose the right type or design a `TypeHandler` |
| Join returns the wrong ID | Multiple columns share the same label | Select columns and aliases that distinguish them clearly |
| Query returns multiple rows but interface returns one bean | Multiplicity contract mismatch | Adjust the query or the return type |

Unmapped columns do not always throw an exception under default configuration. An object that looks valid yet is missing fields can be the result of a skipped mapping. Therefore, verification must inspect actual values of key fields, not merely check that the mapper does not throw an error.

## 14. Practice with the Same Data Contract

Use the sample data to perform the following:

1. Read customer `101` using the alias approach and the `resultMap` approach. Compare all six properties in both objects.
2. Read customer `102` and distinguish `enabled == null` from `enabled == false`.
3. Try a non-existent key and observe the difference between no result object and an object with a `NULL` email.
4. Remove the alias on `full_name` in the `resultType` approach, then explain why enabling the camelCase rule is not enough to populate `displayName`.
5. Change the alias of one column in a query using `resultMap` and identify which mapping entry must be updated.
6. Call the list-returning method and explain why `resultType` remains the type of each individual row.

For each property you need to use, be able to point out the source column label, JDBC data type, target Java type, and how MyBatis locates the assignment target. When these four elements are clear, developing Mappers, `resultMap`s, `TypeHandler`s, and more complex queries will have a consistent foundation.