# `snake_case` Convention and `mapUnderscoreToCamelCase`

In databases, column names often take the form `customer_id`, `full_name`, `created_at`. In Java, the corresponding properties are typically named `customerId`, `fullName`, `createdAt`. MyBatis can bridge these two conventions when auto-mapping query results via the `mapUnderscoreToCamelCase` setting.

This lesson belongs to the **Result Mapping** chapter of the **MYBATIS** module. The goal is to write SQL explicitly while keeping the transfer of data from `ResultSet` to Java objects consistent. We will distinguish naming conventions, SQL aliases, auto-mapping, and `resultMap`, and recognize when name-conversion settings alone are insufficient to describe results.

## 1. Two Naming Conventions Serve Different Needs

`snake_case` uses underscores to separate words:

```text
customer_id
full_name
email_address
created_at
```

`camelCase` writes the first word in lowercase and capitalizes the first letter of subsequent words:

```text
customerId
fullName
emailAddress
createdAt
```

These are naming conventions. They do not carry complete information about domain relationships or data types.

For example, `customer_id` can correspond to `customerId`, but does not automatically mean it belongs in a property named `id`. Likewise, `customer_name` does not automatically turn into `fullName` simply because the two names are similar in meaning.

| Column label | Matching Java property by convention | Is another description needed if the target name differs? |
| --- | --- | --- |
| `customer_id` | `customerId` | Yes, if target is `id` |
| `full_name` | `fullName` | Yes, if target is `name` |
| `email_address` | `emailAddress` | Yes, if target is `email` |
| `created_at` | `createdAt` | Yes, if target is `creationTime` |

A consistent convention reduces repetitive configuration. It does not replace a mapping contract when names do not correspond or when the result structure is more complex than a flat object.

## 2. What Does `mapUnderscoreToCamelCase` Do?

The configuration:

```xml
<setting name="mapUnderscoreToCamelCase" value="true"/>
```

allows MyBatis's auto-mapping mechanism to match underscore-separated column labels with Java property names following the camelCase convention.

Conceptual flow:

```text
SQL returns column created_at
          |
          v
JDBC provides column label to MyBatis
          |
          v
Auto-mapping looks up matching Java property
          |
          | mapUnderscoreToCamelCase = true
          v
Assigns value to createdAt
```

With a simple JavaBean object, this allows a query like the following to use `resultType` without declaring every column in a `resultMap`:

```xml
<select id="findById"
        resultType="com.example.customer.CustomerProfile">
    SELECT customer_id, full_name, email_address, created_at
    FROM customer_profile
    WHERE customer_id = #{customerId}
</select>
```

The prerequisite is that the object has matching properties and auto-mapping is enabled.

In core MyBatis configuration, the default value of `mapUnderscoreToCamelCase` is `false`. A project or integration framework may have changed this value. Check the configuration actually in use rather than inferring it from another project's example.

## 3. Complete Example with a Flat Object

### 3.1. Schema and data

```sql
CREATE TABLE customer_profile (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email_address VARCHAR(255) NOT NULL,
    created_at TIMESTAMP NOT NULL
);

INSERT INTO customer_profile (
    customer_id,
    full_name,
    email_address,
    created_at
)
VALUES (
    101,
    'Nguyễn Linh',
    'linh@example.com',
    TIMESTAMP '2026-01-15 10:30:00'
);
```

This is an illustrative schema using SQL types and syntax supported by many database engines. When deploying on another engine, adjust sample data syntax if needed.

### 3.2. JavaBean

```java
package com.example.customer;

import java.time.LocalDateTime;

public class CustomerProfile {
    private Long customerId;
    private String fullName;
    private String emailAddress;
    private LocalDateTime createdAt;

    public CustomerProfile() {
    }

    public Long getCustomerId() {
        return customerId;
    }

    public void setCustomerId(Long customerId) {
        this.customerId = customerId;
    }

    public String getFullName() {
        return fullName;
    }

    public void setFullName(String fullName) {
        this.fullName = fullName;
    }

    public String getEmailAddress() {
        return emailAddress;
    }

    public void setEmailAddress(String emailAddress) {
        this.emailAddress = emailAddress;
    }

    public LocalDateTime getCreatedAt() {
        return createdAt;
    }

    public void setCreatedAt(LocalDateTime createdAt) {
        this.createdAt = createdAt;
    }
}
```

The example uses the reference type `Long` so an unpopulated state can be observed. A primitive property holding `0` could hide an incorrect mapping if tests only check for object existence.

Temporal types also require the driver and MyBatis to convert JDBC data to `LocalDateTime` properly. Name-conversion settings do not determine time zone semantics or the full temporal mapping policy.

### 3.3. Mapper interface

```java
package com.example.customer;

import org.apache.ibatis.annotations.Param;

public interface CustomerProfileMapper {
    CustomerProfile findById(@Param("customerId") Long customerId);
}
```

### 3.4. XML Mapper

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.customer.CustomerProfileMapper">
    <select id="findById"
            resultType="com.example.customer.CustomerProfile">
        SELECT customer_id, full_name, email_address, created_at
        FROM customer_profile
        WHERE customer_id = #{customerId}
    </select>
</mapper>
```

`resultType` is the type of a single result element. If a method returns `List<CustomerProfile>`, still use `resultType="com.example.customer.CustomerProfile"`, not `java.util.List`, as the row mapping type.

### 3.5. Configuration and expected output

In MyBatis configuration:

```xml
<configuration>
    <settings>
        <setting name="mapUnderscoreToCamelCase" value="true"/>
    </settings>
</configuration>
```

This is the configuration portion relevant to the lesson; DataSource, transaction environment, and Mapper registration must be added in a complete application configuration.

After calling within a configured `SqlSession`:

```java
CustomerProfile profile = mapper.findById(101L);

System.out.println(profile.getCustomerId());
System.out.println(profile.getFullName());
System.out.println(profile.getEmailAddress());
System.out.println(profile.getCreatedAt());
```

The expected properties correspond to customer `101`'s data. Omitting aliases in the SQL query still works because column names and property names follow the naming conversion rule.

If the feature is turned off, underscore-separated names do not automatically match those camelCase properties via this rule. Unassigned properties may keep default values; in some cases where no values are mapped at all, the object result also depends on MyBatis's empty-row handling settings. Therefore, check specific field values rather than assuming the query always produces a fully populated object.

## 4. Ways to Configure the Setting

### 4.1. MyBatis XML

```xml
<settings>
    <setting name="mapUnderscoreToCamelCase" value="true"/>
</settings>
```

This belongs in the `<settings>` section of the MyBatis configuration file. It cannot be placed arbitrarily inside a Mapper XML file containing `<select>` or `<insert>`.

### 4.2. Java configuration

```java
org.apache.ibatis.session.Configuration configuration =
    new org.apache.ibatis.session.Configuration();

configuration.setMapUnderscoreToCamelCase(true);
```

This `Configuration` object must actually be used to build the application's `SqlSessionFactory`. Creating an instance without attaching it to the active factory does not change mapping behavior.

If an application has multiple `SqlSessionFactory` instances, each factory has its own configuration. Setting the right value on one DataSource's factory does not change another DataSource's factory.

### 4.3. Spring Boot with MyBatis Spring Boot Starter

When using the starter's configuration properties:

```yaml
mybatis:
  configuration:
    map-underscore-to-camel-case: true
```

Equivalent properties form:

```properties
mybatis.configuration.map-underscore-to-camel-case=true
```

If the application selects a MyBatis configuration file via `config-location`, manage settings on that appropriate configuration path. Do not configure both a `configuration` object and a `config-location` simultaneously without checking the starter's precedence/conflict rules.

This is a MyBatis setting. Naming strategy settings of another ORM tool do not automatically apply to MyBatis Mappers.

## 5. Auto-Mapping Must Be Active

`mapUnderscoreToCamelCase` governs name matching during auto-mapping. If auto-mapping is not applied to that result, enabling name conversion alone is not enough to trigger property assignment.

The related setting is `autoMappingBehavior`:

| Value | General behavior when not overridden on `resultMap` |
| --- | --- |
| `NONE` | Disables auto-mapping under this default behavior |
| `PARTIAL` | Auto-maps eligible results, while being cautious in nested mapping contexts |
| `FULL` | Allows broader auto-mapping, including nested contexts |

The core default is `PARTIAL`. For flat queries like the `CustomerProfile` example, this is typically sufficient for the naming rule to apply.

Do not turn on `FULL` just because a field is `null`. Join queries and nested structures may contain names that accidentally match the wrong object. First check column labels, property names, and the result contract.

A `resultMap` can specify its own `autoMapping` attribute. When reading configuration, inspect both the global setting and the attribute on the specific `resultMap`.

## 6. SQL Aliases Are an Independent Option

You can set column labels directly to Java property names right in SQL:

```xml
<select id="findByIdWithAliases"
        resultType="com.example.customer.CustomerProfile">
    SELECT customer_id AS customerId,
           full_name AS fullName,
           email_address AS emailAddress,
           created_at AS createdAt
    FROM customer_profile
    WHERE customer_id = #{customerId}
</select>
```

When MyBatis uses column labels and auto-mapping is applied, matching aliases enable mapping without relying on underscore removal.

JDBC may normalize the casing of unquoted aliases according to database engine rules. MyBatis supports case-insensitive property matching in its standard property lookup, though keeping clear conventions and checking actual column labels remains good practice when troubleshooting.

`useColumnLabel` is the setting governing the use of driver-provided column labels; by default MyBatis uses column labels. If a project changes this setting, do not assume aliases continue to have the same effect.

Comparing the three options:

| Mapping approach | Where it fits | What to manage |
| --- | --- | --- |
| `snake_case` names + name conversion enabled | Flat objects following the same convention | Auto-mapping configuration and name consistency |
| Aliases matching Java names | Projections with names differing from schema or to clarify SQL contract | Alias list in each query |
| Explicit `resultMap` | Non-conventional names, custom type conversion, or complex structures | Declaring each needed mapping |

You do not need all three for every column. Choose the level of description appropriate for the query while avoiding critical mappings that depend on untested assumptions.

## 7. When Names Do Not Correspond, Use `resultMap`

Suppose you want the DTO to have `id` and `name`, while the table still uses `customer_id` and `full_name`. Snake-case conversion targets `customerId` and `fullName`, not these new names.

An illustrative target type:

```java
public class CustomerSummary {
    private Long id;
    private String name;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
```

Explicit mapping:

```xml
<resultMap id="customerSummaryResult"
           type="com.example.customer.CustomerSummary"
           autoMapping="false">
    <id column="customer_id" property="id"/>
    <result column="full_name" property="name"/>
</resultMap>

<select id="findSummary"
        resultMap="customerSummaryResult">
    SELECT customer_id, full_name
    FROM customer_profile
    WHERE customer_id = #{customerId}
</select>
```

The example assumes the class is placed in package `com.example.customer` and the Mapper has a matching method.

`autoMapping="false"` makes it clear that this result uses only the declared mappings. The `column` and `property` pairs already describe the relationship directly, so snake-case conversion is not needed to guess.

If auto-mapping is not disabled, MyBatis may combine declared mappings with auto-mapping the remaining columns where eligible. Having a `resultMap` does not automatically mean all auto-mapping is disabled.

## 8. Join Queries: Naming Conventions Do Not Resolve Ambiguity

A query like the following easily produces duplicate column labels:

```sql
SELECT c.id, c.name, a.id, a.city
FROM customer c
LEFT JOIN address a ON a.customer_id = c.id;
```

Here there are two `id` columns. Enabling name conversion does not tell MyBatis which one is the customer ID and which one is the address ID.

You should proactively assign distinct labels in the projection:

```sql
SELECT c.id AS customer_id,
       c.name AS customer_name,
       a.id AS address_id,
       a.city AS address_city
FROM customer c
LEFT JOIN address a ON a.customer_id = c.id;
```

This join example uses two separate illustrative tables to highlight the column label issue.

If the flat target type has properties:

```text
customerId
customerName
addressId
addressCity
```

then the snake-case convention can help map those four labels.

However, if the target type is:

```text
Customer
└── address
    ├── id
    └── city
```

then `address_id` does not automatically create a nested `Address` just because the column name contains the word `address`. Relationship structure must be described using `association`, `collection`, constructor mapping, or an appropriate projection design.

In particular, do not enable broader auto-mapping and treat it as a substitute for designing a `resultMap` for an object graph. Naming conventions only assist name matching; they do not completely infer one-to-one or one-to-many relationships or how joined rows merge.

## 9. What This Feature Does Not Do

### 9.1. Does not rename tables and columns in SQL

If a table has a `customer_id` column, SQL still needs to reference that exact column:

```sql
WHERE customer_id = ?
```

Do not write `WHERE customerId = ?` expecting MyBatis to translate it to the database column name. MyBatis does not interpret arbitrary SQL identifiers according to this Java naming rule.

### 9.2. Does not change input parameter paths

For a POJO with property `fullName`, the placeholder reading the property is still:

```xml
#{fullName}
```

not:

```xml
#{full_name}
```

If the Mapper uses `@Param("profile")`, the path can be:

```xml
#{profile.fullName}
```

`mapUnderscoreToCamelCase` serves result auto-mapping; it does not add snake_case aliases for Java input properties.

### 9.3. Does not automatically rename keys in `Map`

If a query returns `Map<String, Object>` instead of a POJO, keys usually follow the column names or labels used by MyBatis/JDBC for the result. Enabling name conversion does not mean `customer_id` keys will be converted to `customerId` as a blanket Map key renamer.

If an explicit key naming contract is required, use appropriate aliases, a concrete DTO, or an explicit transformation step. When inspecting a `Map`, also pay attention to how the driver provides column label casing.

### 9.4. Does not convert JSON property names

JSON property names in API responses belong to the serialization layer and its configuration. `mapUnderscoreToCamelCase` does not define JSON field names.

### 9.5. Does not decide every type conversion

`created_at -> createdAt` is name matching. Converting `TIMESTAMP` to `LocalDateTime`, a string to an enum, or a specialized column to a domain type also depends on data types, the JDBC driver, and `TypeHandler`.

A field with the right name can still fail type conversion. Conversely, having the right `TypeHandler` will not help a column with a mismatched label find its target property.

### 9.6. Does not automatically choose how immutable objects are constructed

Core examples use JavaBeans with a no-arg constructor and setters. With records or constructor-only types, you must also consider constructor mapping, argument names/order, and related configuration.

Enabling name conversion does not guarantee MyBatis chooses the right constructor or knows the full meaning of each argument.

## 10. Handling Similar Names That Do Not Actually Correspond

Subtle bugs often come from names that look close in meaning:

```text
user_name       -> userName
username        -> username
user_full_name  -> userFullName
full_name       -> fullName
```

Do not rely on convention to bridge lexical differences such as `first_name -> givenName` or `amount -> totalAmount`.

Similarly, expression columns need an explicit label:

```sql
SELECT COUNT(*) AS order_count
FROM purchase_order;
```

If the DTO has `orderCount`, the label `order_count` describes an appropriate contract. Do not rely on the driver-supplied expression name `COUNT(*)` for MyBatis to guess the property.

With multi-column aggregation:

```sql
SELECT customer_id,
       COUNT(*) AS order_count,
       SUM(total_amount) AS total_spent
FROM purchase_order
GROUP BY customer_id;
```

A flat DTO with `customerId`, `orderCount`, and `totalSpent` can follow the same convention. The types of `COUNT` and `SUM`, along with the possibility of `SUM` returning `NULL`, must still be chosen based on the query and driver.

## 11. Diagnosing `null` or Default-Valued Fields

Follow the data flow:

```text
Did SQL return that column?
       |
       v
What is the actual column label?
       |
       v
Is auto-mapping allowed on this result?
       |
       v
Is the underscore matching rule enabled?
       |
       v
Are the property name and writability compatible?
       |
       v
Are the data type and TypeHandler compatible?
```

| Symptom | What to check |
| --- | --- |
| Snake-case columns do not populate camelCase properties | Actual factory configuration, `mapUnderscoreToCamelCase`, auto-mapping |
| One column misses its property while others work | Alias, typo, lexical mismatch |
| `resultMap` exists but property is not assigned | `column`, `property`, `autoMapping`, and whether column is in projection |
| Fails only on one DataSource | Which `SqlSessionFactory` the Mapper uses and that factory's config |
| Map returns underscore keys | Do not treat this feature as a Map key renamer |
| Join assigns the wrong ID | Duplicate column labels, overly broad auto-mapping; need clear aliases or `resultMap` |
| Type conversion error despite matching names | Java type, JDBC type, and `TypeHandler` |
| SQL reports camelCase column does not exist | Java name used instead of real column name in SQL |

You can inspect the setting on the actual factory:

```java
boolean enabled = sqlSessionFactory
    .getConfiguration()
    .isMapUnderscoreToCamelCase();

System.out.println(enabled);
```

This value is more useful than looking only at a configuration file that might not have been loaded by the application.

### Detecting unmapped columns

MyBatis has a related setting:

```xml
<setting name="autoMappingUnknownColumnBehavior" value="FAILING"/>
```

In an auto-mapping context, this can help detect unmapped columns or properties instead of silently ignoring them. Configuration values include `NONE`, `WARNING`, and `FAILING`.

This is not a check for every data requirement of a DTO. An important property omitted from the `SELECT` list still needs its own test. With complex queries and broad auto-mapping, evaluate intentionally unmapped columns to avoid unintended failures.

## 12. Keeping Projections and DTO Contracts Stable

`SELECT *` ties the column set directly to schema changes. A column added later can trigger new auto-mappings, unknown-column warnings, or join ambiguity.

For Mappers returning concrete DTOs, list the required columns:

```sql
SELECT customer_id,
       full_name,
       email_address,
       created_at
FROM customer_profile
WHERE customer_id = ?;
```

This lets readers compare the projection directly against `CustomerProfile`. It also clarifies contract changes when the query is edited.

Enabling name conversion does not create new queries, govern lazy loading, or alter transaction boundaries. Caching also does not fix a broken mapping; the cache may simply retain results already mapped under the active configuration.

When adjusting a Mapper, read back the results of a real query rather than only renaming on the Java class and assuming every read path updates automatically.

## 13. Testing Mapping Behavior

Mocking a Mapper cannot test `mapUnderscoreToCamelCase`. You need an integration test running the real statement against the real configuration and known data.

With the lesson's sample data, a JUnit assertion block could be:

```java
CustomerProfile profile = mapper.findById(101L);

assertNotNull(profile);
assertEquals(Long.valueOf(101L), profile.getCustomerId());
assertEquals("Nguyễn Linh", profile.getFullName());
assertEquals("linh@example.com", profile.getEmailAddress());
assertEquals(
    LocalDateTime.of(2026, 1, 15, 10, 30),
    profile.getCreatedAt()
);
```

This snippet requires the test suite's database fixture, Mapper, `SqlSession`, or Spring context. When testing timestamps on another database engine, use types and precision matching the actual schema.

Useful test cases when a project uses this feature:

- Snake-case columns mapping to a camelCase JavaBean.
- Aliases differing from original column names while matching property names.
- A DTO with non-conventional names mapped explicitly.
- A join projection with distinct column labels.
- A nullable field, to distinguish valid `NULL` data from unmapped-field bugs.
- Another factory in a multi-DataSource application, if the project has multiple configurations.

Do not only assert that the result is non-null or that a list has the expected size. An object can exist while missing a critical field. Verify the representative values of the query's contract.

## 14. Practice Exercises

Using the `customer_profile` table and JavaBean from this lesson:

1. Create a Mapper returning `CustomerProfile` via `resultType`.
2. Enable `mapUnderscoreToCamelCase` on the active factory and confirm all four properties are assigned.
3. Write an equivalent query using aliases matching the Java names.
4. Create `CustomerSummary` with `id` and `name`; write a `resultMap` mapping from `customer_id` and `full_name`.
5. Try an expression query with alias `order_count` and explain the corresponding Java property.
6. If returning a `Map`, observe the actual keys and compare with a POJO.
7. Write an illustrative join query with two ID columns, assign distinct aliases, and explain why enabling name conversion does not automatically create nested relationships.

You have mastered the exercise when you can distinguish three things: real column names, column labels returned by the query, and Java property names. You should also be able to explain when conventions suffice and when the result contract should be declared explicitly.

## 15. Key Takeaways

- `mapUnderscoreToCamelCase` assists name matching during auto-mapping, such as `created_at` to `createdAt`.
- It does not alter SQL, input placeholders, JSON names, or automatically rename all `Map` keys.
- Auto-mapping must be active; both the global setting and `autoMapping` on individual `resultMap`s can affect it.
- Aliases and `resultMap` are ways to describe the result contract when names do not follow convention.
- Duplicate column labels in joins and nested relationships must be designed separately.
- Matching names do not guarantee matching types; the JDBC driver and `TypeHandler` still play essential roles.
- Verify individual critical field values on a real Mapper using the actual factory configuration in use.