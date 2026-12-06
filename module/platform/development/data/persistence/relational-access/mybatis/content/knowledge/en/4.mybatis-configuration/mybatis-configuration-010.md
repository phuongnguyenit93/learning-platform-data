# Configuring Auto-Mapping and Property Naming Conventions

## 1. Objectives and Scope

In the **Configuration** chapter of the **MYBATIS** module, auto-mapping reduces repetitive declarations when SQL result column names clearly relate to Java property names. This mechanism is helpful because developers still write SQL explicitly without having to describe every column–property pair in every simple query.

For instance, a table uses `display_name` while the Java class uses `displayName`. MyBatis can connect those two names via configuration. However, it does not automatically know that `contact_address` definitely maps to `email`, nor does it automatically build every object graph accurately from a JOIN query.

This lesson focuses on SELECT results: how column names are recognized, how target properties are located, and how auto-mapping scope is selected. This forms the foundation for combining Mappers, SqlSession, resultMap, and TypeHandlers consistently before evaluating dynamic SQL, caching, batching, or Spring Boot integration.

After this lesson, you will be able to:

- Configure `mapUnderscoreToCamelCase` and `autoMappingBehavior`.
- Distinguish column labels, physical column names, and Java property names.
- Combine explicit mapping with automatic mapping.
- Identify limits when dealing with JOINs, nested properties, and `Map` types.
- Choose ways to detect unmapped columns and handle SQL NULL.

## 2. From an SQL Row to a Java Object

For a query returning objects, MyBatis must determine:

```text
Column name/label in ResultSet
    -> Target property in Java class
    -> Expected Java type
    -> Suitable TypeHandler
    -> Read value and assign to object
```

Auto-mapping mainly reduces declaring which column maps to which property. A TypeHandler is still required to convert the JDBC value into the appropriate Java type.

Example:

| Column or Result Label | Java Property | Condition for Convention-Based Mapping |
| --- | --- | --- |
| `id` | `id` | Direct name match |
| `DISPLAYNAME` | `displayName` | MyBatis can resolve properties case-insensitively |
| `display_name` | `displayName` | Enable underscore-to-camelCase rule or use SQL alias/explicit mapping |
| `email_address` | `email` | Needs SQL alias or explicit mapping because names differ semantically |

The remaining requirement is that the target class must have a way to receive the data with a compatible type. Enabling a naming rule does not create missing properties or fix incompatible Java types.

## 3. Java Property Naming Conventions

In a standard JavaBean class:

```java
public class UserRow {
    private String displayName;

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

The property name is `displayName`. It is not `getDisplayName`, `setDisplayName`, or `display_name`.

MyBatis uses reflection to locate where to populate data. Depending on class structure, it can work with accessors, fields, or constructor mapping. In this lesson, examples use JavaBeans with a no-arg constructor and getters/setters to minimize inference complexity.

For immutable objects, multi-argument constructors, or records, instantiation and constructor mapping must be evaluated separately. The underscore-renaming setting does not automatically solve parameter order, parameter names, and constructor types.

An easy-to-maintain convention is:

- Column names use `snake_case`.
- Java properties use `camelCase`.
- Semantically different names are bridged via SQL aliases or `resultMap`.
- Never define multiple properties differing only in casing expecting MyBatis to distinguish them by business intent.

## 4. mapUnderscoreToCamelCase

### 4.1. Enabling the Rule in XML

```xml
<settings>
    <setting name="mapUnderscoreToCamelCase" value="true" />
</settings>
```

In standard MyBatis 3 defaults, this setting is `false`.

When enabled, names such as:

```text
display_name -> displayName
created_at   -> createdAt
account_id   -> accountId
```

can be recognized while resolving Java properties for auto-mapping.

This is a name-matching rule, not a data conversion. It does not alter column values, rename columns in the database, or inject aliases into SQL statements.

### 4.2. Configuring via Java API

```java
Configuration configuration = new Configuration(environment);
configuration.setMapUnderscoreToCamelCase(true);
```

This snippet assumes `environment` is already created and requires importing `org.apache.ibatis.session.Configuration`. Finalize configuration when building the factory, before the application serves requests.

Do not toggle settings on a running factory per Mapper call to accommodate differing naming conventions. Use local mappings for exceptions, which are easier to control.

### 4.3. Do Not Apply This Rule Everywhere as a Universal Renamer

If a Mapper takes an object with property `displayName`, the parameter placeholder still needs that exact property name:

```xml
#{displayName}
```

Do not write `#{display_name}` expecting the result-mapping setting to rewrite it to `displayName` on parameter reads.

Similarly, `<result property="...">` should write the exact Java property name. Auto-mapping configuration is no reason to use nonexistent property names in explicit mappings.

## 5. autoMappingBehavior: How Automatic Should It Be?

This setting determines the auto-mapping scope when a `resultMap` has no local override.

| Value | Primary Meaning |
| --- | --- |
| `NONE` | Disables auto-mapping under the global policy |
| `PARTIAL` | Auto-maps result maps that do not contain nested result mappings |
| `FULL` | Permits auto-mapping even when nested result mappings are present |

The standard default is `PARTIAL`.

Configuration example:

```xml
<settings>
    <setting name="mapUnderscoreToCamelCase" value="true" />
    <setting name="autoMappingBehavior" value="PARTIAL" />
</settings>
```

### 5.1. PARTIAL Does Not Mean Randomly Reading Only Some Columns

The name `PARTIAL` refers to limiting auto-mapping scope when nested mappings exist, not MyBatis picking a few random columns and dropping the rest.

For a flat object using `resultType`, `PARTIAL` still auto-maps all columns whose names and types match.

### 5.2. FULL Does Not Mean Understanding Full Business Semantics

`FULL` widens auto-mapping scope. It does not know whether an `id` column in a JOIN row belongs to the user or the department if column design and mappings do not distinguish them.

Consequently, flipping on `FULL` just to stop a query from missing fields can mask `resultMap` design flaws. With nested results, prefer unique column labels and intentional mappings.

### 5.3. NONE Can Still Be Overridden per resultMap

You can control behavior locally:

```xml
<resultMap id="userMap" type="example.persistence.UserRow"
           autoMapping="true">
    <id property="id" column="user_id" />
</resultMap>
```

`autoMapping` on `resultMap` sets behavior directly for that result map. It toggles behavior within a narrow scope rather than changing the global setting for every query.

Conversely, `autoMapping="false"` is useful when you want a mapping to rely solely on explicitly declared elements.

## 6. Complete Example: Flat Object and snake_case Convention

Suppose table `app_user` has columns `id`, `display_name`, `email`, and `status`. The query selects only the first three columns to populate a read model.

### 6.1. Result Class

```java
package example.persistence;

public class UserRow {
    private Long id;
    private String displayName;
    private String email;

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
}
```

### 6.2. Mapper Interface

```java
package example.persistence;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface UserMapper {
    List<UserRow> findByStatus(@Param("status") String status);
}
```

### 6.3. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.persistence.UserMapper">
    <select id="findByStatus" resultType="example.persistence.UserRow">
        SELECT id, display_name, email
        FROM app_user
        WHERE status = #{status}
        ORDER BY id
    </select>
</mapper>
```

With `mapUnderscoreToCamelCase=true` and `autoMappingBehavior=PARTIAL`, MyBatis maps `display_name` to `displayName`.

`resultType` specifies the type of a single result element, not `java.util.List`. The Mapper returns `List<UserRow>` because multiple rows may return, and each row maps to one `UserRow`.

To execute, the project still needs a DataSource, JDBC driver, schema and data, Mapper registration, and XML loading. The SQL and Java classes above do not create tables or factories on their own.

### 6.4. When the Underscore Rule Is Disabled

Without a `resultMap` or alias and with `mapUnderscoreToCamelCase=false`, column `display_name` will not map to property `displayName` just because the two names look similar to a human.

Properties `id` and `email` may still populate normally. Thus, a naming-convention bug can produce "partially populated" objects rather than failing the whole query.

Verify the values of each key property in tests, not just the returned list size.

## 7. Column Labels, Aliases, and useColumnLabel

JDBC distinguishes column names from column labels. MyBatis has the `useColumnLabel` setting, normally `true` by default, to use column labels supplied by `ResultSet`.

Example:

```sql
SELECT id, display_name AS displayName, email
FROM app_user
```

When the driver returns the alias as the column label and MyBatis uses column labels, `displayName` matches the Java property directly, even when underscore-to-camelCase is off.

An alias also bridges semantic differences:

```sql
SELECT contact_address AS email
FROM legacy_user
```

No underscore rule will infer that `contact_address` means `email`. The alias expresses the SQL author's decision.

### 7.1. Choosing Alias or resultMap?

| Scenario | Usually Clearer Approach |
| --- | --- |
| Column names follow `snake_case` consistently | Enable underscore mapping for flat objects |
| A few differing names in one specific query | SQL alias or local `resultMap` |
| Multiple queries share custom mapping rules | Reusable `resultMap` |
| JOIN results with nested relationships | Unique aliases and explicit `resultMap` |
| One property needs custom type conversion | Mapping specifying the appropriate TypeHandler |

Drivers may normalize casing for unquoted identifiers and aliases. MyBatis looks up properties case-insensitively, yet when working with special names or `Map` results, verify the exact labels returned by your driver.

Flipping `useColumnLabel=false` just to work around one mapping can break aliases relied upon by other queries. Verify driver behavior and column labels before changing global settings.

## 8. Combining Explicit resultMap with Auto-Mapping

Suppose a legacy query returns `user_id`, `display_name`, and `email`. Java properties remain `id`, `displayName`, and `email`.

```xml
<resultMap id="userMap" type="example.persistence.UserRow"
           autoMapping="true">
    <id property="id" column="user_id" />
</resultMap>

<select id="findLegacyUsers" resultMap="userMap">
    SELECT user_id, display_name, email
    FROM legacy_user
    ORDER BY user_id
</select>
```

Here:

- `user_id` is explicitly mapped to `id`.
- `display_name` can auto-map to `displayName` if underscore mapping is enabled.
- `email` matches directly.

MyBatis does not auto-map columns already covered by explicit mappings. This combination cuts boilerplate while explicitly declaring important exceptions.

If every column must be declared explicitly:

```xml
<resultMap id="strictUserMap" type="example.persistence.UserRow"
           autoMapping="false">
    <id property="id" column="user_id" />
    <result property="displayName" column="display_name" />
    <result property="email" column="email" />
</resultMap>
```

With `autoMapping=false`, do not expect a newly added column to populate automatically just because its name matches a property. You must update the mapping whenever the result contract changes.

## 9. JOINs and Nested Properties: When Naming Conventions Are Not Enough

Suppose each user can belong to a department. The Java result structure is:

```text
UserView
    id
    displayName
    department
        id
        name
```

An SQL query like this is hard to control:

```sql
SELECT u.id, u.display_name, d.id, d.name
FROM app_user u
LEFT JOIN department d ON d.id = u.department_id
```

There are two columns named `id`. CamelCase rules cannot tell which column goes to `UserView.id` and which goes to `department.id`.

Assign explicit labels:

```sql
SELECT u.id AS user_id,
       u.display_name,
       d.id AS dept_id,
       d.name AS dept_name
FROM app_user u
LEFT JOIN department d ON d.id = u.department_id
ORDER BY u.id
```

Illustrative mapping:

```xml
<resultMap id="departmentMap"
           type="example.persistence.DepartmentRow"
           autoMapping="false">
    <id property="id" column="id" />
    <result property="name" column="name" />
</resultMap>

<resultMap id="userViewMap"
           type="example.persistence.UserView"
           autoMapping="false">
    <id property="id" column="user_id" />
    <result property="displayName" column="display_name" />
    <association property="department"
                 resultMap="departmentMap"
                 columnPrefix="dept_"
                 notNullColumn="id" />
</resultMap>
```

The example assumes `DepartmentRow` has `id` and `name`, and `UserView` has `id`, `displayName`, and `department` with suitable instantiation and assignment accessors.

`columnPrefix="dept_"` causes `id` and `name` inside the department mapping to read from `dept_id` and `dept_name` in this query. `notNullColumn="id"` combines with that prefix to detect whether the related object has data based on the ID column.

This configuration cleanly models a `LEFT JOIN` with no department instead of letting auto-mapping guess from user-side columns.

With nested mappings, enabling `FULL` can cause undescribed columns to populate unintended objects if property names overlap. Dedicated aliases, `columnPrefix`, and narrowly scoped mappings prevent that risk. `FULL` is no substitute for proper JOIN result design.

## 10. Detecting Unmapped Columns

`autoMappingUnknownColumnBehavior` controls how MyBatis reacts when auto-mapping encounters a column with no matching property or suitable type mapping within that processing scope.

| Value | General Behavior |
| --- | --- |
| `NONE` | Takes no warning/error action under this setting |
| `WARNING` | Logs a warning through the configured logging mechanism |
| `FAILING` | Throws an error upon detecting an unknown column in auto-mapping |

The standard default is `NONE`.

Example configuration for early detection in a test environment:

```xml
<settings>
    <setting name="mapUnderscoreToCamelCase" value="true" />
    <setting name="autoMappingBehavior" value="PARTIAL" />
    <setting name="autoMappingUnknownColumnBehavior" value="FAILING" />
</settings>
```

For example, a SELECT returning `temporary_note` when the target class lacks a matching property can surface an error under this policy if that column goes through auto-mapping.

Two limitations to understand:

1. This is not a complete schema matcher. If a query omits a column expected by a Java property, this setting does not prove all required properties received values.
2. With `FULL` and nested results, columns meant for another object may trigger false warnings or errors if mappings are not cleanly bounded.

When using `WARNING`, configure logging so warnings are actually visible. When using `autoMapping=false`, columns intentionally skipped do not necessarily trigger this detector the way auto-mapped columns do.

## 11. SQL NULL and Property Default Values

### 11.1. callSettersOnNulls

`callSettersOnNulls` is normally `false` by default. It affects assigning null values through the mapping mechanism, including inserting null values into a `Map`.

Example class with a default field value:

```java
public class ContactRow {
    private String email = "not updated";

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
```

If column `email` is SQL NULL and null assignment is skipped, the initialized default value may remain. The Java object then fails to reflect SQL NULL directly as you might expect.

Configuring:

```xml
<setting name="callSettersOnNulls" value="true" />
```

allows eligible null assignments to run, though it cannot make primitive types like `int` or `boolean` accept Java null.

If data must distinguish `0` from absent values, consider wrapper types like `Integer` or `Long`, and verify that TypeHandlers preserve NULL semantics.

### 11.2. All-NULL Rows and returnInstanceForEmptyRow

`returnInstanceForEmptyRow` is a separate setting, normally `false` by default. It controls whether an empty object instance or null is returned when every mapped column value in a row is empty under the corresponding mechanism.

Do not confuse the two questions:

```text
Should null be assigned to individual properties?
    -> callSettersOnNulls

Should an object be created/kept for an all-null row result?
    -> returnInstanceForEmptyRow and result mapping structure
```

For `LEFT JOIN` relationships, also consider `notNullColumn`, identity columns, and nested mappings. Do not enable a global setting just to patch one misconfigured relationship.

## 12. When the Result Type Is a Map

Example:

```xml
<select id="findRawUser" resultType="map">
    SELECT id, display_name
    FROM app_user
    WHERE id = #{id}
</select>
```

`Map` has no JavaBean property named `displayName` for MyBatis to look up like `UserRow`. Keys normally follow the column names or labels returned by the driver.

Therefore, do not expect `mapUnderscoreToCamelCase=true` to convert every `display_name` key into `displayName` inside a `Map` result.

If an API needs a stable key set:

- Use explicit aliases and verify how the driver returns labels.
- Transform the `Map` into a data model following an explicit contract.
- Use a DTO when the result shape is known and tighter control over names and types is desired.

Additionally, a column with a NULL value may determine whether the key is inserted into the `Map` depending on null-setter configuration. Checking key counts does not replace checking actual values and API contracts.

## 13. Combining Settings into a Consistent Policy

For a project using `snake_case` columns and `camelCase` JavaBean DTOs, a starting point could be:

```xml
<settings>
    <setting name="mapUnderscoreToCamelCase" value="true" />
    <setting name="autoMappingBehavior" value="PARTIAL" />
    <setting name="autoMappingUnknownColumnBehavior" value="WARNING" />
</settings>
```

This is one policy option, not the optimal configuration for every project. Agree on:

- Flat queries use `resultType` when names and types are clear.
- Naming or type exceptions use explicit aliases, `resultMap`, or `TypeHandler`.
- JOIN results use unique column labels and separately reviewed nested mappings.
- NULL handling aligns with Java models and business contracts.
- Mapping warnings are monitored rather than enabled and ignored.

In plain MyBatis, configure via XML or the Java API. In Spring Boot, configure through the path actually received by the active `SqlSessionFactory`. With multiple factories, never assume editing one configuration applies automatically to all data sources.

Finalize these settings when building configuration. Never mutate runtime settings to handle individual Mappers differently.

## 14. Verification and Diagnostics

| Symptom | What to Check |
| --- | --- |
| `id` and `email` populated, `displayName` is null | Column names, underscore mapping, aliases, and Java properties |
| SQL alias has no effect as expected | `useColumnLabel` and driver-returned metadata |
| Extra column silently ignored | Unknown-column policy and auto-mapping scope |
| Enabling FULL causes JOIN to populate wrong fields | Duplicate labels, overlapping properties, and nested `resultMap` |
| SQL NULL yet Java keeps initialized value | `callSettersOnNulls`, property type, and setter |
| `Map` lacks camelCase keys | Misapplying JavaBean rules to `Map` keys |
| Names match yet reading value fails | Java type, JDBC type, and `TypeHandler` |
| Configuration edited yet behavior unchanged | Active factory, config lifecycle, and integration environment |

A useful integration test inspects each key property's contents, not just row count. Cover at least:

1. `snake_case` columns map to `camelCase` properties.
2. Aliases resolve semantically different names.
3. SQL NULL is represented per contract.
4. A column without a matching property triggers the configured policy.
5. A `LEFT JOIN` with no child record does not instantiate an object with bogus data.
6. Custom data types convert via the intended handler.

Mocking Mappers helps test services, yet proves nothing about actual mapping configuration. Run queries against a representative configuration, driver, and schema to verify the JDBC–Java boundary.

The test cases above guide project adoption; they are not claims that the lesson's snippets were executed in the current environment.

## 15. Self-Check

1. Does enabling `mapUnderscoreToCamelCase` rename columns in the database?
2. Why might `email_address` fail to map automatically to property `email`?
3. Does `PARTIAL` mean only a random subset of columns are mapped?
4. When should you use `autoMapping=false` on a `resultMap`?
5. Why does `FULL` require caution with JOINs and nested objects?
6. Does enabling unknown-column detection prove every required property received data?
7. Why might a returned `Map` lack key `displayName` even with underscore mapping enabled?
8. Does `callSettersOnNulls=true` allow assigning null to an `int` property?

**Suggested Answers:**

1. No. It only participates in matching Java property names during auto-mapping.
2. The two names differ semantically, not merely by underscores; an alias or explicit mapping is required.
3. No. It limits auto-mapping scope when nested result mappings are present.
4. When you want full control over mapped column–property pairs, especially for complex results or strict contracts.
5. Multiple columns can collide with property names across objects; broader automation does not understand relationships.
6. No. It primarily reacts to unrecognized columns on the auto-mapping path, without verifying properties missing a source column.
7. `Map` keys come from result metadata under a separate path; JavaBean property lookup rules do not rewrite all keys.
8. No. Primitive types cannot hold Java null; use appropriate types and data policies.

Auto-mapping shines when column names and result shapes follow clear conventions. When queries introduce naming, type, or relational exceptions, use aliases and `resultMap` to turn those decisions into visible configuration rather than leaving the auto-mapper to guess the data contract.