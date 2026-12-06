# Combining Explicit Mapping with Controlled autoMapping

In MYBATIS, the application writes SQL explicitly and declares how to map results back to Java objects. For some properties, column names and Java names already follow clear conventions, so automatic mapping cuts repetitive declarations. For other properties, differing names, specialized types, or roles in joins make explicit mapping much clearer.

This lesson belongs to the **resultMap** chapter and focuses on combining both mechanisms within a single read contract. The goal is knowing exactly which properties are declared, which rely on convention, and which scope allows automation—instead of turning autoMapping on broadly and only checking that the query does not throw errors.

These principles apply when using Mapper, SqlSession, dynamic SQL, and Spring Boot integrations. They also support testing and query optimization grounded in a consistent result model.

## 1. Objectives

After this lesson, you will be able to:

- Distinguish the global `autoMappingBehavior` setting from the `autoMapping` attribute on an individual resultMap.
- Write a resultMap that combines explicit mappings with convention-based mapping.
- Explain the roles of aliases, `useColumnLabel`, and `mapUnderscoreToCamelCase`.
- Constrain auto-mapping in join results using prefixes and child map settings.
- Use unknown-column warnings/errors within the right scope.
- Verify all required fields and business values that automatic configuration alone does not guarantee.

## 2. Both mechanisms can participate in one resultMap

A combined resultMap can look like:

```xml
<resultMap id="accountViewMap"
           type="com.example.account.AccountView"
           autoMapping="true">
    <id property="id" column="account_id" />
    <result property="accountNumber" column="legacy_code" />
</resultMap>
```

In this example:

- `id` receives data from `account_id` via an explicit declaration.
- `accountNumber` receives data from `legacy_code` via an explicit declaration.
- Remaining columns can be matched automatically to suitable properties according to configuration and naming rules.

You do not have to redeclare every single property with `<result>` to use a resultMap. Conversely, not every field in the Java class is guaranteed to receive data just because `autoMapping="true"` is set.

The combination should follow a readable rule:

```text
Identifiers, non-conventional names, special types → declare explicitly
Simple properties following naming conventions      → can be automatic
Nested relationships                                → define separate scope
```

This is a practical design policy suited to many projects, not a rigid rule that every simple property must use auto-mapping.

## 3. Understanding configuration levels accurately

### 3.1. Global autoMappingBehavior

| Value | General meaning |
| --- | --- |
| `NONE` | Do not apply automatic mapping globally |
| `PARTIAL` | Apply in simple scopes; do not automatically map broadly into nested result mappings |
| `FULL` | Allow automatic mapping even when processing results with nested mappings |

`PARTIAL` is a cautious starting point for many setups combining flat queries and joins. It is important to distinguish nested result mappings from the same ResultSet from a relationship loaded via nested select; do not infer overall behavior merely by checking whether the XML contains the word `association`.

### 3.2. autoMapping on each resultMap

```xml
<resultMap ... autoMapping="true">
```

or:

```xml
<resultMap ... autoMapping="false">
```

is a direct decision for that specific resultMap. When declared, it takes precedence over the global default policy within that map's scope.

| Global policy | Setting on map | Map intent |
| --- | --- | --- |
| `PARTIAL` | Omitted | Follows global policy and processing context |
| `FULL` | `autoMapping="false"` | Disables automatic mapping for this map |
| `NONE` | `autoMapping="true"` | Intentionally enables automatic mapping for this map |
| Any | `autoMapping="false"` | Relies only on mappings declared for that part |

Setting `false` on a parent map must not be assumed to decide on behalf of every referenced child map. Inspect each resultMap's configuration in the result graph.

### 3.3. Naming rules are a separate setting

```xml
<setting name="mapUnderscoreToCamelCase" value="true" />
```

enables naming rules such as pairing `display_name` with `displayName` during auto-mapping. It does not turn on auto-mapping where it has been disabled, and it does not rename physical columns in SQL.

Likewise, `useColumnLabel` controls using JDBC-supplied labels, including aliases. Align this setting with your project's SQL contracts.

## 4. Complete example: automatic for consistently named fields

### 4.1. Schema and data

```sql
CREATE TABLE user_account (
    id BIGINT PRIMARY KEY,
    legacy_code VARCHAR(40) NOT NULL UNIQUE,
    display_name VARCHAR(120) NOT NULL,
    email VARCHAR(255) NOT NULL,
    status VARCHAR(20) NOT NULL
);
```

```sql
INSERT INTO user_account (id, legacy_code, display_name, email, status)
VALUES (
    10,
    'ACC-010',
    'Nguyễn Minh',
    'minh.nguyen@example.test',
    'ACTIVE'
);
```

`legacy_code` is a legacy physical column name; Java prefers the meaningful name `accountNumber`.

### 4.2. JavaBean

```java
package com.example.account;

public class AccountView {
    private Long id;
    private String accountNumber;
    private String displayName;
    private String email;
    private String status;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getAccountNumber() {
        return accountNumber;
    }

    public void setAccountNumber(String accountNumber) {
        this.accountNumber = accountNumber;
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

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }
}
```

### 4.3. Mapper interface

```java
package com.example.account;

import org.apache.ibatis.annotations.Param;

public interface AccountMapper {
    AccountView findById(@Param("id") Long id);
}
```

### 4.4. Convention configuration

The fragment below belongs in MyBatis configuration, not inside `<mapper>`:

```xml
<settings>
    <setting name="useColumnLabel" value="true" />
    <setting name="mapUnderscoreToCamelCase" value="true" />
    <setting name="autoMappingBehavior" value="PARTIAL" />
    <setting name="autoMappingUnknownColumnBehavior" value="FAILING" />
</settings>
```

The example chooses `FAILING` so unrecognized columns along the auto-mapping branch surface as clear errors. Real project settings should be applied deliberately, especially when multiple existing Mappers are present.

### 4.5. Mapper XML combining both mechanisms

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.account.AccountMapper">

    <resultMap id="accountViewMap"
               type="com.example.account.AccountView"
               autoMapping="true">
        <id property="id" column="account_id" />
        <result property="accountNumber" column="legacy_code" />
    </resultMap>

    <select id="findById" resultMap="accountViewMap">
        SELECT
            ua.id AS account_id,
            ua.legacy_code,
            ua.display_name,
            ua.email,
            ua.status
        FROM user_account ua
        WHERE ua.id = #{id}
    </select>

</mapper>
```

The mapping contract can be read as a table:

| Column label | Java property | Handling |
| --- | --- | --- |
| `account_id` | `id` | Explicit `<id>` |
| `legacy_code` | `accountNumber` | Explicit `<result>` |
| `display_name` | `displayName` | Automatic via underscore-to-camelCase rule |
| `email` | `email` | Automatic by name |
| `status` | `status` | Automatic by name |

Explicit declarations advertise relationships that cannot be inferred from names alone while keeping object identity clear. Automatic mapping is bounded to properties following recognizable conventions.

## 5. Explicitly declared properties do not need re-automapping

When a property already has an explicit mapping, MyBatis follows that contract instead of needing to infer the same property from another column name.

For example:

```xml
<result property="accountNumber" column="legacy_code" />
```

already designates the source of `accountNumber`. Avoid simultaneously returning another column named `account_number` and expecting auto-mapping to arbitrate which value is right.

Even if processing skips an auto-mapping entry for a property already explicitly declared, SQL is still publishing a confusing contract. Each property should have one unambiguous source per result shape.

Similarly, `autoMappingUnknownColumnBehavior=FAILING` is not a universal validator forbidding every extra column or every mapping path. It reacts to situations routed to unknown-column detection on the auto-mapping branch; it does not replace reviewing the result design.

## 6. Choosing what to declare explicitly

A practical decision table:

| Situation | Usually clearer configuration |
| --- | --- |
| Column and property follow the same convention, simple types | Can use auto-mapping |
| Legacy physical name differs from Java name | Explicit `<result>` |
| Object-identifying property | Explicit `<id>` to declare role |
| Custom TypeHandler carrying business semantics | Declare explicitly where TypeHandler applies |
| Nested relationship in a join | Define separate resultMap, prefix, and auto scope |
| DTO for a contract requiring an exact field inventory | Can be completely explicit |

There is no mandate to mix both mechanisms in every resultMap. For a map with only three fields, declaring all three can be simpler than creating exceptions and explaining conventions. For a flat DTO with many consistently named fields, combining them keeps XML concise yet readable.

The criterion is that a maintainer can identify the source of every property without trial runs or guesswork.

## 7. Why exercise caution with join results?

A join ResultSet holds data meant for multiple objects. If automation is too broad, a column whose name matches a child object's property could be read into the wrong scope.

Illustrative example:

```sql
SELECT
    b.id,
    b.title,
    a.username
FROM blog b
JOIN author a
    ON a.id = b.author_id;
```

If `AuthorView` also has an `id` property, lacks label partitioning, and is auto-mapped in nested results, the post's `id` column can be considered a candidate for the author id. A query does not even need two duplicate `id` labels for this scoping issue to occur.

An alias like `author_id` and a clear child resultMap keep the relationship understandable. Do not turn on `FULL` just to "auto-fill everything" in a join graph and assume the data is right.

Control all four simultaneously:

1. Column labels by role.
2. Identifier properties of each object.
3. Which maps are auto-mapped.
4. Which prefix scopes data belonging to each object.

## 8. Controlling auto-mapping on a child map with prefix

Suppose an account read model has property `DepartmentView department`. `DepartmentView` has `id`, `name`, `status` with getters/setters; the outer model has `id`, `email`, `department`.

You can make the outer map explicit and auto-map the child map within its own label namespace:

```xml
<resultMap id="departmentMap"
           type="com.example.account.DepartmentView"
           autoMapping="true">
    <id property="id" column="id" />
</resultMap>

<resultMap id="accountWithDepartmentMap"
           type="com.example.account.AccountWithDepartmentView"
           autoMapping="false">
    <id property="id" column="account_id" />
    <result property="email" column="account_email" />

    <association property="department"
                 resultMap="departmentMap"
                 columnPrefix="dept_"
                 notNullColumn="id" />
</resultMap>
```

A compatible SQL query, assuming the schema has matching tables and foreign keys:

```sql
SELECT
    ua.id AS account_id,
    ua.email AS account_email,
    d.id AS dept_id,
    d.department_name AS dept_name,
    d.status AS dept_status
FROM user_account ua
LEFT JOIN department d
    ON d.id = ua.department_id
WHERE ua.id = ?;
```

How to read it:

```text
Outer map autoMapping=false
    account_id    → id, explicitly declared
    account_email → email, explicitly declared

Child map autoMapping=true, prefix dept_
    dept_id       → id, explicitly declared in child map
    dept_name     → name, automatic inside dept_ scope
    dept_status   → status, automatic inside dept_ scope
```

This is an intentional exception for the child map, not enabling automation across the entire graph. `notNullColumn="id"` works with the prefix to detect whether the department relationship is present.

If the child map's structure or naming rules grow less straightforward, move `name` and `status` to `<result>` elements and set `autoMapping="false"`. Do not cling to auto-mapping at all costs just because it was chosen initially.

## 9. Unknown-column warnings and errors

`autoMappingUnknownColumnBehavior` has these options:

| Value | Reaction within automatic scope |
| --- | --- |
| `NONE` | No warning or error via this mechanism |
| `WARNING` | Logs a warning |
| `FAILING` | Throws an error |

With the partially automatic `AccountView` map, adding a column to the result that matches no property can be caught:

```sql
SELECT
    ua.id AS account_id,
    ua.legacy_code,
    ua.display_name,
    ua.email,
    ua.status,
    'extra' AS unrecognized_marker
FROM user_account ua
WHERE ua.id = ?;
```

Keep its limitations in mind:

- A map with auto-mapping disabled is not turned into an extra-column validator by this setting.
- A column omitted from SQL is not an "unrecognized column."
- A property with a matching label reading from the wrong expression will still map successfully.
- Prefixes and explicit declarations affect which columns enter the auto-mapping branch.
- Not all type-conversion errors are reported through this mechanism.

If choosing `WARNING`, configure and monitor logging. If choosing `FAILING`, ensure Mappers using automation maintain compatible contracts rather than disabling errors whenever a query starts failing.

## 10. Missing fields still require data verification

With this lesson's main DTO, suppose SQL accidentally omits `display_name`:

```sql
SELECT
    ua.id AS account_id,
    ua.legacy_code,
    ua.email,
    ua.status
FROM user_account ua
WHERE ua.id = ?;
```

There is no unrecognized column among the four remaining columns. `FAILING` does not know the screen requires a display name, so `displayName` can remain `null`.

A contract test must assert specific values:

```java
AccountView account = mapper.findById(10L);

assertNotNull(account);
assertEquals(Long.valueOf(10L), account.getId());
assertEquals("ACC-010", account.getAccountNumber());
assertEquals("Nguyễn Minh", account.getDisplayName());
assertEquals("minh.nguyen@example.test", account.getEmail());
assertEquals("ACTIVE", account.getStatus());
```

Assert functions come from the application's test framework; data is prepared as in the example.

This test verifies both mechanisms:

```text
Explicit mapping accurate:
    id, accountNumber

Automatic mapping accurate:
    displayName, email, status
```

Checking only that the object is non-`null` leaves the automatic portion unprotected. Checking only the two properties declared in XML skips the convention-based part of the contract.

If a field can validly be `NULL`, include both a populated case and a `NULL` case. Asserting every field is always non-`null` does not fit models with optional properties.

## 11. What must be evaluated when config or schema changes?

### 11.1. Changing the underscore rule

Disabling `mapUnderscoreToCamelCase` can prevent `display_name` from matching `displayName` in the example. Explicit mappings still show their column–property pairs directly, while the automatic part must be rechecked.

Do not fix one Mapper by changing a global naming rule without checking other Mappers depending on it.

### 11.2. Changing the alias of an auto-mapped column

Renaming `display_name` to `label` without updating the model or mapping breaks name matching. If intentional, the new declaration must publish the relationship; if done merely to shorten SQL, keep the contract stable.

### 11.3. Renaming a Java property

Renaming `displayName` to `name` does not make `display_name` know it should map to `name`. Either update the alias or add `<result property="name" column="display_name" />` per project decision.

Review `property`, `column` strings in XML, and inferred mappings together during renames.

### 11.4. Adding a column to a table

If a Mapper uses an explicit column list, adding an unselected column does not automatically introduce it into results. If using `SELECT *`, the result shape can change and auto-mapping may populate extra data or report an unrecognized column.

Do not use `SELECT *` as a way to guarantee a DTO automatically stays "complete." Select columns for the read purpose and verify the contract.

## 12. Process for choosing automation level on a resultMap

A short process:

1. Identify the DTO and the fields the query must supply.
2. List the SQL column labels actually returned.
3. Mark identifiers and non-conventional fields for explicit declaration.
4. Assess whether the remainder is simple and consistent enough to automate.
5. For nested relationships, assign prefixes and decide per map.
6. Pick an appropriate warning/error policy for the automatic branch.
7. Test values of both explicit and automatic fields.

A good map can be described in one plain sentence, such as:

```text
"Id and account code are explicit; remaining descriptive fields follow snake_case."
```

or:

```text
"Outer map is completely explicit; department map auto-maps within dept_ prefix."
```

If you need many hard-to-remember exceptions to explain where each field comes from, switching more of it to explicit mapping is usually easier to maintain.

## 13. Combinations to avoid

| Practice | Problem |
| --- | --- |
| Enabling `FULL` to skip explicit relationship declarations | Easy to auto-map join data into the wrong scope |
| Disabling auto on parent map and assuming all child maps follow | Misses per-map settings on referenced maps |
| Having multiple competing column sources for one property | Confusing and hard to verify contract |
| Adding defaults to mask unpopulated fields | Does not fix missing columns or mismatched names |
| Treating `FAILING` as validation for the entire DTO | Fails to catch omitted fields or semantically wrong data |
| Testing only fields written in XML | Leaves auto-mapped fields unverified |
| Changing global policy for a single query | Can impact unrelated Mappers |

Combining both mechanisms should make the contract shorter and clearer. If it makes data sources hard to trace, choose fully explicit mapping for that part.

## 14. Practice exercises

### Exercise 1: splitting explicit and automatic parts

Given a DTO with `id`, `accountNumber`, `displayName`, `email`, and `status`. SQL returns `account_id`, `legacy_code`, `display_name`, `email`, and `status`. Write the combined resultMap, specifying which properties rely on naming rules and which settings are required.

### Exercise 2: checking configuration precedence

Explain the expected behavior of each pair:

1. Global `NONE`, map sets `autoMapping="true"`.
2. Global `FULL`, map sets `autoMapping="false"`.
3. Outer map sets `false`, referenced child map sets `true` with a prefix.

Do not answer merely "yes" or "no"; specify which scope is being discussed.

### Exercise 3: unknown column vs. missing field

With `FAILING`, compare:

- Adding `unrecognized_marker` to `SELECT` on an auto-mapped map.
- Removing `display_name` from `SELECT`.

Write the checks required to detect both kinds of changes against the query contract.

### Exercise 4: controlled child map

Design `DepartmentView` with `id`, `name`, `status`. Use an explicit outer map and an auto-mapped child map within prefix `dept_`, with `<id>` declared explicitly. Write the SQL alias list and test data with distinct account vs. department ids/statuses to detect scope leaks.

## 15. Takeaways

Explicit mappings declare relationships that need stating; autoMapping can handle simple convention-based parts. Decide the scope per resultMap and keep aliases, prefixes, and Java types consistent.

Diagnostic settings help catch certain errors along the automatic branch. Testing the values of every field in the read contract is what confirms explicit and automatic parts together produce the right result.
