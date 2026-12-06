# Detecting Unrecognized Columns and Omitted Fields

In MYBATIS, the application takes ownership of writing SQL and configuring how parameters and results map to Java. A query executing successfully does not guarantee the receiving object is completely populated: the result may contain a column that cannot match any property, or a required property may lack a corresponding column in the result.

This lesson belongs to the **Result Mapping** chapter and focuses on distinguishing these two situations, using MyBatis diagnostics, and verifying the data contract with concrete examples. These principles apply to XML Mappers, annotated Mappers, `SqlSession`, and Spring Boot integrations; they also help prevent masked bugs when dynamic queries alter the column list.

## 1. Objectives

After this lesson, you will be able to:

- Distinguish unrecognized SQL columns from omitted Java properties.
- Explain the scope of `autoMappingUnknownColumnBehavior`.
- Understand why `FAILING` does not catch every mapping error.
- Diagnose bad aliases, naming rule mismatches, missing columns, and valid `NULL` values.
- Write tests verifying field-level data against the query contract.
- Choose between diagnostic auto-mapping and explicit `resultMap`s.

## 2. Two Different Mismatch Directions

Suppose the Java class expects the properties:

```text
id
email
displayName
status
```

Expected read contract:

```text
SQL column/label            Java property
----------------            -------------
id                     →    id
email                  →    email
display_name           →    displayName
status                 →    status
```

### 2.1. Returned column is unrecognized

The query adds or changes a column to a label with no matching mapping target:

```sql
SELECT
    id,
    email,
    display_name AS display_label,
    status
FROM user_account;
```

If auto-mapping has no property matching `display_label`, that column goes unrecognized under the active auto-mapping contract. `displayName` may also fail to receive the value the application expects.

### 2.2. Required Java property is not supplied

The query only returns:

```sql
SELECT
    id,
    email,
    status
FROM user_account;
```

Every returned column maps cleanly, yet there is no data for `displayName`. This is missing data relative to the object or use-case requirements, not an "unknown column" in the result.

The two directions require two complementary checks:

| Check direction | Question |
| --- | --- |
| From SQL result to Java | Does every returned column have a valid handling target? |
| From Java/use-case contract to SQL | Is every required field supplied with the right data? |

An unknown-column detection setting does not by itself fully answer the second direction's question.

## 3. Sample Data and DTO

### 3.1. Illustrative schema

```sql
CREATE TABLE user_account (
    id BIGINT PRIMARY KEY,
    email VARCHAR(255) NOT NULL,
    display_name VARCHAR(120),
    status VARCHAR(20) NOT NULL
);
```

Test data:

```sql
INSERT INTO user_account (id, email, display_name, status)
VALUES (10, 'minh.nguyen@example.test', 'Nguyễn Minh', 'ACTIVE');

INSERT INTO user_account (id, email, display_name, status)
VALUES (11, 'pending@example.test', NULL, 'PENDING');
```

Row `10` has explicit values for every field to catch missing mappings. Row `11` has a valid `NULL` to avoid writing a flawed check that assumes every property must always be non-null.

### 3.2. JavaBean

```java
package com.example.account;

public class AccountView {
    private Long id;
    private String email;
    private String displayName;
    private String status;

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

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }
}
```

The DTO does not pre-fill values like `"UNKNOWN"` for fields under test. Initializer values can mask the fact that a setter never received data, making an object appear complete despite a missing mapping.

Mapper:

```java
package com.example.account;

import org.apache.ibatis.annotations.Param;

public interface AccountMapper {
    AccountView findById(@Param("id") Long id);
}
```

## 4. MyBatis Unknown-Column Diagnostic Mechanism

MyBatis provides the `autoMappingUnknownColumnBehavior` setting for situations encountered during auto-mapping.

| Value | Behavior for unrecognized cases in the auto-mapping branch |
| --- | --- |
| `NONE` | Neither warns nor throws an error via this mechanism |
| `WARNING` | Logs a warning |
| `FAILING` | Throws an error so the query operation fails |

A configuration fragment for a flat Mapper relying on naming conventions:

```xml
<settings>
    <setting name="useColumnLabel" value="true" />
    <setting name="mapUnderscoreToCamelCase" value="true" />
    <setting name="autoMappingBehavior" value="PARTIAL" />
    <setting name="autoMappingUnknownColumnBehavior" value="FAILING" />
</settings>
```

These settings handle separate responsibilities:

- `useColumnLabel` specifies using column labels, including aliases, as supplied by the driver.
- `mapUnderscoreToCamelCase` allows matching names like `display_name` with `displayName` during auto-mapping.
- `autoMappingBehavior` controls the scope of auto-mapping.
- `autoMappingUnknownColumnBehavior` controls how to react when an unrecognized situation occurs within that scope.

`FAILING` is useful when you want test cases or queries to fail fast instead of silently skipping a column without a valid target. However, verify its impact scope before applying it system-wide, especially for Mappers with join results or complex relationship mappings.

### 4.1. What counts as unrecognized in auto-mapping?

Relevant cases can include:

- No assignable property is found for the column under the active rules.
- A property is found, yet no compatible `TypeHandler` exists in that auto-mapping branch.

Not every data-type error passes through this mechanism. Value conversion failures, JDBC errors, or invalid `resultMap` configurations may be reported via other mechanisms.

### 4.2. Warnings must actually be observed

If `WARNING` is chosen, configure logging so MyBatis warnings are recorded and seen by maintainers. A warning sitting in unread logs provides no assurance that mappings are right.

In contract tests, `FAILING` helps turn certain mistakes into clear signals. Switching from warning to failing is a contract-enforcement decision, not a fix for aliases or SQL.

## 5. Example of Catching an Unknown Column

Mapper XML following auto-mapping convention:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.account.AccountMapper">

    <select id="findById"
            resultType="com.example.account.AccountView">
        SELECT
            id,
            email,
            display_name,
            status
        FROM user_account
        WHERE id = #{id}
    </select>

</mapper>
```

With the corresponding naming config, four columns match four properties.

If `display_name` is changed to an alias with no receiving property:

```sql
SELECT
    id,
    email,
    display_name AS display_label,
    status
FROM user_account
WHERE id = ?;
```

then auto-mapping encounters `display_label`. With `FAILING`, this can be blocked when executing and processing the query result.

The fix is to restore the naming contract or declare an explicit mapping, such as:

```sql
display_name AS displayName
```

or use a `resultMap` with the proper `column`–`property` pair.

Do not add a `displayLabel` property to the DTO just to make the error go away if the use case genuinely needs `displayName`. Fix according to data semantics, not simply to silence the diagnostic.

## 6. Why Does `FAILING` Miss Omitted Fields?

Keep `FAILING` enabled, but edit the SQL to:

```sql
SELECT
    id,
    email,
    status
FROM user_account
WHERE id = ?;
```

All three returned columns have receiving properties. There is no `display_name` for auto-mapping to inspect, so unknown-column detection does not automatically know `displayName` is required on the screen.

The result can be:

```text
id = 10
email = minh.nguyen@example.test
displayName = null
status = ACTIVE
```

This is why tests must validate against the query contract. There is no universal rule that every Java property must be fetched in every `SELECT`; a DTO may serve multiple shapes, or a property may be optional.

If multiple queries routinely populate different subsets of properties on the same DTO, consider splitting DTOs by read use case. Narrow, single-purpose types make the concept of an "omitted field" much easier to define.

## 7. With Explicit `resultMap`, Understand Auto-Mapping Scope

An alternative for the `findById` statement:

```xml
<resultMap id="accountViewMap"
           type="com.example.account.AccountView"
           autoMapping="false">
    <id property="id" column="id" />
    <result property="email" column="email" />
    <result property="displayName" column="display_name" />
    <result property="status" column="status" />
</resultMap>

<select id="findById" resultMap="accountViewMap">
    SELECT
        id,
        email,
        display_name,
        status
    FROM user_account
    WHERE id = #{id}
</select>
```

This replaces the `resultType` statement; do not declare two statements with the same `id`.

`autoMapping="false"` explicitly specifies every field to map. Yet because auto-mapping is turned off for this `resultMap`, you cannot expect `autoMappingUnknownColumnBehavior` to inspect leftover columns along the auto-mapping branch.

For example, adding an undeclared column to `SELECT`:

```sql
SELECT
    id,
    email,
    display_name,
    status,
    'internal' AS debug_marker
FROM user_account
WHERE id = ?;
```

`debug_marker` does not automatically cause this configuration to fail just because `FAILING` is set globally. Explicit contracts and automatic unknown-column detection have different scopes.

Similarly, if `resultMap` declares `column="display_name"` while the SQL does not return that label, the DTO still being created does not prove the field was populated. Data tests must verify the expected values.

### 7.1. Mixing explicit and auto-mapping intentionally

A `resultMap` can enable `autoMapping="true"` to handle remaining fields while declaring some properties explicitly. Then unknown-column detection can apply to columns entering the auto-mapping branch.

Use this only when readers clearly understand which parts are explicitly declared and which rely on convention. Do not enable it merely to create the impression that all errors are being checked.

### 7.2. Watch out for relationship mappings

With joins and nested `resultMap`s, the same set of columns may contain data intended for multiple objects. Overly broad auto-mapping, especially `FULL`, can trigger unwanted matches or warnings in an inappropriate scope.

Assign aliases/prefixes by role, configure each `resultMap` clearly, and test with data having distinct IDs and names. Do not switch from `FAILING` to `NONE` as a knee-jerk reaction before determining whether the warning reflects a real bug or an inappropriate configuration scope.

## 8. Distinguishing Missing Mappings from Valid `NULL`s

A `null` property can stem from several causes:

| Symptom | Possible cause |
| --- | --- |
| SQL does not return column | Property was not supplied |
| SQL returns column but label mismatches | Missing or wrong mapping |
| SQL returns column and true value is `NULL` | Valid optional data or business data issue |
| `LEFT JOIN` finds no related row | Columns on the joined side can be `NULL` |
| SQL returns an unexpected expression | Semantic contract changed |

To tell them apart, cross-check:

1. Expression list and aliases in `SELECT`.
2. `resultMap` or auto-mapping rules.
3. Input fixture data for the test case.
4. Actual values returned by the SQL query.

Do not apply a blanket check stating "every field must be non-null" to every DTO. For row `11` in the example, `displayName = null` is the expected outcome.

### 8.1. Primitive types can hide missing data

If the DTO uses:

```java
private int retryCount;
```

its initial value is `0`. When the field goes unpopulated, `0` can be mistaken for real data.

For results where `NULL` or an absent state needs representation, consider `Integer` alongside a clear contract. Do not change types mechanically; the choice must fit the data domain.

### 8.2. Initializer values and `callSettersOnNulls`

Suppose the DTO has:

```java
private String displayName = "Chưa có tên";
```

If the setter is not called, this value persists and easily hides an omission. Moreover, how MyBatis handles calling setters when a SQL value is `NULL` relates to the `callSettersOnNulls` setting.

By default, this setting does not require calling setters for every `NULL` value; enabling it also does not let a primitive property accept `null`, nor does it turn an absent column into a present one.

`callSettersOnNulls` is a `NULL`-assignment policy, not an omitted-field detector. Use test data and explicit assertions to distinguish states.

## 9. Testing Contracts Field by Field

The snippets below are practical application guidelines, assuming the test framework, data, and Mapper are configured.

### 9.1. Fully populated row to catch missing fields

```java
AccountView account = mapper.findById(10L);

assertNotNull(account);
assertEquals(Long.valueOf(10L), account.getId());
assertEquals("minh.nguyen@example.test", account.getEmail());
assertEquals("Nguyễn Minh", account.getDisplayName());
assertEquals("ACTIVE", account.getStatus());
```

If SQL omits `display_name`, the name assertion fails even though the query still runs and `account` is still non-null.

### 9.2. Row with valid `NULL`

```java
AccountView account = mapper.findById(11L);

assertNotNull(account);
assertEquals(Long.valueOf(11L), account.getId());
assertEquals("pending@example.test", account.getEmail());
assertNull(account.getDisplayName());
assertEquals("PENDING", account.getStatus());
```

These two cases complement each other. With only the `NULL` case, forgetting to map `displayName` could accidentally still pass the check.

### 9.3. Distinct data helps catch swapped fields

When testing joins, use distinct IDs and names for different roles. If buyer and seller happen to share the same name, a column-swapping bug may remain hidden.

`FAILING` also cannot detect a valid alias paired with the wrong source expression:

```sql
seller.full_name AS buyer_display_name
```

This label maps successfully into `buyerDisplayName`, yet the data has the wrong meaning. Concrete value assertions are required to catch it.

### 9.4. Dynamic SQL needs data covering every shape

If a dynamic SQL branch adds or drops a column, evaluate the contract for every result shape actually used. Testing one branch does not guarantee other branches still return complete data.

A DTO with stable required fields should pair with a stable projection. If a use case requires different shapes, splitting queries/DTOs is usually easier to control than leaving many fields "potentially unread" without convention.

## 10. When You Need to Verify the Column Label List Itself

DTO value tests confirm used data is correct, but do not always detect an extra column ignored by an explicit `resultMap`. If a query has strict requirements on the exact set of result labels, you can add metadata checks in an appropriate JDBC test.

A metadata inspection snippet could be:

```java
java.sql.ResultSetMetaData metadata = resultSet.getMetaData();

java.util.Set<String> labels = new java.util.LinkedHashSet<>();

for (int index = 1; index <= metadata.getColumnCount(); index++) {
    String label = metadata.getColumnLabel(index)
        .toLowerCase(java.util.Locale.ROOT);

    assertTrue(labels.add(label), "Duplicate column label: " + label);
}

assertEquals(
    java.util.Set.of("id", "email", "display_name", "status"),
    labels
);
```

This snippet assumes `resultSet` was produced from the exact SQL under test and is currently open. Lowercase normalization is a test policy choice; if the receiver requires exact casing on labels, compare according to that requirement.

This check adds two guarantees:

- No duplicate labels are masked by the result structure.
- The label set contains the exact columns published by the contract.

Do not maintain a duplicate copy of SQL and test only the copy if it can drift from the Mapper. Ensure the test actually observes the SQL statement used by the application. For most simple domain DTOs, verifying values through the Mapper takes priority; metadata checks should be added when the column-set contract carries dedicated significance.

## 11. Diagnostic Workflow When a Field Has No Data

### Step 1: Confirm expectations

Is that field required for this query? Could it be `NULL` per schema or `LEFT JOIN`? Until this is determined, you cannot conclude every `null` is a mapping bug.

### Step 2: Inspect the `SELECT` list and aliases

Is the column present? Does the returned label match the name in `resultMap` or auto-mapping rules? A table qualifier like `ua.display_name` does not mean `resultMap.column` should include the table prefix string.

### Step 3: Check the mapping mechanism

Does the statement use `resultType` or `resultMap`? Is auto-mapping enabled in that scope? Is underscore conversion active? Are column labels used as expected?

### Step 4: Inspect properties and types

Does the object have a compatible writable property? Can the Java type receive the value and does it have the necessary `TypeHandler`? A property with the right name yet incompatible type is still an incomplete contract.

### Step 5: Check actual data and timing of the read

When diagnosing after application data updates, rule out observing stale results due to session/cache lifecycle. Use an integration case with clearly prepared data and a deterministic query point.

Do not toggle caching on/off as an alias fix. First confirm whether the query executed and which result is being observed.

### Step 6: Add assertions capable of catching the bug

Write a concrete value check for the missing field and a valid `NULL` case if applicable. When fixing the Mapper, these two cases protect both completeness and optional-data representation.

## 12. Workarounds That Easily Mask Bugs

| Workaround | Why it fails to solve the contract |
| --- | --- |
| Change all DTO fields to `Object` | Loses type control, fixes neither column names nor meanings |
| Fill default values for every null field | Can hide the fact that SQL forgot to fetch the field |
| Disable `FAILING` so the query runs | Silences the signal without finding the root cause |
| Add `SELECT *` to "ensure enough columns" | Increases schema coupling, duplicate-column risk, and excess data |
| Check only that the object is non-null | Does not verify individual properties |
| Require every field to be non-null | False positives on valid optional data |
| Assume a complete `resultMap` guarantees complete data | SQL can still lack labels or return wrong values |

The right approach is to define the query's contract, update SQL/aliases/mappings to match that contract, and verify data at the required level.

## 13. Practice Exercises

### Exercise 1: Classify errors

With the `AccountView` DTO, classify these scenarios:

1. SQL also returns `last_login_time`; the DTO has no matching property and no mapping handles it.
2. SQL omits `display_name` even though the screen requires the name.
3. SQL selects `display_name AS display_label` without updating the mapping.
4. SQL returns `display_name = NULL` for an account that has not set a name.
5. SQL reads the seller's name while aliasing it as the buyer's name.

Which scenarios can the unknown-column mechanism detect? Which ones require value checks or domain contract checks?

### Exercise 2: Verify `FAILING` limits

Prepare two versions of an auto-mapped query:

- Version A adds a column with a label that has no receiving property.
- Version B drops `display_name` from the return list.

Enable `FAILING`, then add a value check for `displayName`. Explain why these two verification layers complement each other.

### Exercise 3: `resultMap` with auto-mapping disabled

Declare all four fields in `resultMap` with `autoMapping="false"`, then:

1. Add `debug_marker` to `SELECT`.
2. Remove `display_name` from `SELECT`.
3. Identify the checks needed to detect each change against the intended contract.

### Exercise 4: Intentional `NULL`

Write two test cases: one row with a display name and one row with a `NULL` name. Assert all fields for both, ensuring the populated-name case fails if the `displayName` mapping is removed.

## 14. Key Takeaways

Unrecognized columns and omitted fields are two opposite sides of a result contract. `autoMappingUnknownColumnBehavior` helps detect issues within the scope of auto-mapping; it does not verify that every required field was fetched and populated correctly.

Combine explicit column lists, consistent aliases, intentional mapping configurations, and use-case-specific value checks. A successfully instantiated object is only the starting point; the data inside reveals whether the contract was fulfilled.