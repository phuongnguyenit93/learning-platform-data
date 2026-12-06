# Controlling Auto-Mapping Behavior

Auto-mapping allows MyBatis to populate Java objects when column labels and properties can be matched by convention. This mechanism makes simple queries shorter, but also creates a dependency between SQL shape, global settings, and Java class structure.

In the **Result Mapping** chapter of MYBATIS, controlling auto-mapping means clearly defining where relying on convention is permitted, where each column–property pair must be declared, and which mismatches need early detection. This fits the approach of writing SQL explicitly with MyBatis while keeping JDBC-to-Java object conversion consistent.

This lesson uses a customer DTO example and then expands to join results with nested objects. Configuration snippets are MyBatis XML; global settings belong in the `<settings>` section of the active application configuration.

## 1. What Does Auto-Mapping Do Automatically?

With SQL:

```sql
SELECT customer_id AS id, email
FROM customer;
```

and a bean having properties `id` and `email`, MyBatis can locate the assignment targets without declaring two `<result>` elements.

This process relies on:

- Column labels or names provided by JDBC.
- Writable properties on the target class.
- Name-matching rules, including underscore removal if enabled.
- Data types and `TypeHandler`s able to read compatible values.
- The auto-mapping policy of the active configuration and `resultMap`.

It does not automatically infer every domain relationship. For example, `full_name` may formally correspond to `fullName`, but it does not automatically become `displayName` without an alias or explicit mapping.

Nor does the mechanism automatically build a relational model from a join query. A flat set of columns requires appropriate configuration if you want to construct parent objects, child objects, or collections.

## 2. Key Settings and Default Values

| Setting | Role | Default value |
|---|---|---|
| `autoMappingBehavior` | Selects the scope where auto-mapping applies | `PARTIAL` |
| `mapUnderscoreToCamelCase` | Matches names like `credit_limit` to `creditLimit` | `false` |
| `useColumnLabel` | Uses JDBC column labels, typically query aliases | `true` |
| `autoMappingUnknownColumnBehavior` | Handles unknown columns or incompatible target types during auto-mapping | `NONE` |
| `callSettersOnNulls` | Whether to call setters or add Map entries when values are `NULL` | `false` |
| `returnInstanceForEmptyRow` | Whether to return an empty instance when all row values are `NULL` | `false` |

These settings do not replace one another. Enabling camelCase rules does not force MyBatis to auto-map where the policy has disabled it. Enabling setters on `NULL` does not fix a column name pointing to the wrong property.

On a specific `resultMap`, the `autoMapping="true"` or `autoMapping="false"` attribute also allows specifying local behavior.

## 3. `NONE`, `PARTIAL`, and `FULL`

### 3.1. `NONE`: do not auto-discover column–property pairs

```xml
<settings>
    <setting name="autoMappingBehavior" value="NONE"/>
</settings>
```

Explicit mappings inside a `resultMap` still work. This setting turns off automatic mapping discovery; it does not disable MyBatis's ability to read results.

With a bean declaring only `resultType` and no explicit mapping, do not expect properties to be populated automatically when `NONE` is in effect. Depending on result shape and object construction settings, you may not get an object with the expected data.

Single-value result types with a `TypeHandler`, such as a `Long` from `COUNT(*)`, should not be conflated with auto-discovering multiple properties on a bean.

### 3.2. `PARTIAL`: auto-map results without nested mappings

```xml
<settings>
    <setting name="autoMappingBehavior" value="PARTIAL"/>
</settings>
```

This is the default mode. It allows relying on conventions for results without nested result mappings, while restricting auto-mapping when results have nested structures.

A flat DTO whose column labels match properties is a good case for understanding this behavior. A `resultMap` with `association` or `collection` using nested result mappings must be evaluated separately rather than generalizing behavior from a flat bean example.

### 3.3. `FULL`: apply auto-mapping even with nested mappings

```xml
<settings>
    <setting name="autoMappingBehavior" value="FULL"/>
</settings>
```

`FULL` extends auto-mapping scope to nested results. That also widens the risk that a parent object's column gets assigned into a same-named property on a child object if column namespaces are unclear.

Do not view `FULL` as "highest accuracy" or a mode that automatically fixes missing properties. It only changes the scope within which MyBatis is allowed to auto-discover mappings.

| Mode | Core meaning | What to control |
|---|---|---|
| `NONE` | Do not rely on auto-discovering mappings | Must provide all required mappings |
| `PARTIAL` | Auto-map results without nested result mappings | Do not extrapolate to nested join structures |
| `FULL` | Auto-map nested results as well | Avoid column labels that can accidentally match multiple objects |

## 4. Example of a `resultMap` Mixing Explicit and Auto-Mapping

### 4.1. Practice table

```sql
CREATE TABLE customer (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(200),
    credit_limit DECIMAL(15, 2),
    active BOOLEAN
);

INSERT INTO customer (
    customer_id, full_name, email, credit_limit, active
)
VALUES (
    101, 'Nguyễn An', 'an@example.test', 5000000.00, TRUE
);
```

### 4.2. Java class

```java
package example.customers;

import java.math.BigDecimal;

public class CustomerView {
    private Long id;
    private String displayName;
    private String email;
    private BigDecimal creditLimit;
    private Boolean active;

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

    public Boolean getActive() {
        return active;
    }

    public void setActive(Boolean active) {
        this.active = active;
    }
}
```

### 4.3. Naming convention configuration

```xml
<settings>
    <setting name="useColumnLabel" value="true"/>
    <setting name="mapUnderscoreToCamelCase" value="true"/>
    <setting name="autoMappingBehavior" value="PARTIAL"/>
</settings>
```

`credit_limit` can match `creditLimit`. `customer_id` and `full_name` still need explicit mappings because the class uses `id` and `displayName`.

### 4.4. Local Mapper enabling auto-mapping

Interface:

```java
package example.customers;

import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    CustomerView findMixed(@Param("id") Long id);

    CustomerView findExplicit(@Param("id") Long id);
}
```

XML:

```xml
<mapper namespace="example.customers.CustomerMapper">
    <resultMap id="customerMixedMap"
               type="example.customers.CustomerView"
               autoMapping="true">
        <id property="id" column="customer_id"/>
        <result property="displayName" column="full_name"/>
    </resultMap>

    <select id="findMixed" resultMap="customerMixedMap">
        SELECT customer_id, full_name, email, credit_limit, active
        FROM customer
        WHERE customer_id = #{id}
    </select>
</mapper>
```

In the example:

| Property | How it is populated |
|---|---|
| `id` | Explicit mapping from `customer_id` |
| `displayName` | Explicit mapping from `full_name` |
| `email` | Auto-mapped by matching name |
| `creditLimit` | Auto-mapped by underscore rule |
| `active` | Auto-mapped by matching name |

Properties with explicit mappings declared do not need a second auto-mapping. This mixed approach is useful when most names follow convention and only a few fields have different domain names.

## 5. Local `autoMapping` Attribute Has Its Own Precedence

With `autoMapping="true"`, that `resultMap` actively enables auto-mapping even if the global setting is `NONE`.

Conversely, `autoMapping="false"` disables auto-mapping on that `resultMap` even if the global setting is `FULL`.

| Global | Local on `resultMap` | Behavior on that `resultMap` |
|---|---|---|
| `NONE` | Not specified | No auto-mapping |
| `NONE` | `true` | Auto-mapping allowed |
| `PARTIAL` | `false` | No auto-mapping |
| `FULL` | `false` | No auto-mapping |
| Any | Not specified | Follows global policy and mapping context |

Local scope must be checked on the exact `resultMap` being applied. If a child object uses a separate `resultMap`, inspect the child `resultMap`'s own configuration. Do not assume an attribute on the parent fully dictates every child mapping.

### A `resultMap` receiving only declared columns

Add the following inside the example's mapper:

```xml
<resultMap id="customerExplicitMap"
           type="example.customers.CustomerView"
           autoMapping="false">
    <id property="id" column="customer_id"/>
    <result property="displayName" column="full_name"/>
    <result property="email" column="email"/>
    <result property="creditLimit" column="credit_limit"/>
    <result property="active" column="active"/>
</resultMap>

<select id="findExplicit" resultMap="customerExplicitMap">
    SELECT customer_id, full_name, email, credit_limit, active
    FROM customer
    WHERE customer_id = #{id}
</select>
```

This option does not need `mapUnderscoreToCamelCase` to populate `creditLimit`, because the pair `credit_limit`–`creditLimit` is explicitly specified.

If you merely change `autoMapping` on `customerMixedMap` to `false` while keeping only the original two mappings, only `id` and `displayName` are declared to receive data. The remaining properties are not automatically filled just because the class has setters.

## 6. Controlling Column Labels and the camelCase Rule

A common source of confusion is editing SQL and configuration independently.

```sql
SELECT customer_id AS id, full_name AS display_name
FROM customer;
```

With the resulting column labels:

- `id` can match `id`.
- `display_name` can match `displayName` if the underscore rule is enabled.
- A `resultMap` still declaring `column="full_name"` no longer describes the chosen label accurately.

Aliases and `resultMap.column` are two sides of the same result contract. If an alias changes, review every mapping using that query.

`mapUnderscoreToCamelCase` is strictly a name-matching rule. It does not:

- Turn auto-mapping on where it is disabled.
- Convert `full_name` into an arbitrary domain name.
- Convert all `Map` keys to camelCase.
- Create child object structures from an underscore-separated column name.
- Fix a data type that lacks an appropriate conversion path.

Java property names must match the model accurately. A class lacking an appropriate assignment path or a constructor needing dedicated mapping must still be designed with the corresponding mechanism.

## 7. Detecting Unknown Columns: `NONE`, `WARNING`, and `FAILING`

The `autoMappingUnknownColumnBehavior` setting takes effect when MyBatis evaluates auto-mapping and encounters a column with no matching target, or cases lacking an appropriate type handler for that target.

```xml
<settings>
    <setting name="autoMappingUnknownColumnBehavior" value="WARNING"/>
</settings>
```

Options:

| Value | Behavior |
|---|---|
| `NONE` | No additional action from unknown-column detection |
| `WARNING` | Logs a warning |
| `FAILING` | Throws an exception |

`NONE` here is a value of the **unknown-column policy**, distinct from `NONE` in the **auto-mapping scope**. The name is the same, but the role is different.

### Extra column example in a result

Keep `customerMixedMap` with `autoMapping="true"`, then select an extra column:

```sql
SELECT
    customer_id,
    full_name,
    email,
    credit_limit,
    active,
    'migration-v2' AS migration_tag
FROM customer
WHERE customer_id = ?;
```

The `CustomerView` class has no property matching `migration_tag` or `migrationTag`.

- With `NONE`, this column is unpopulated and produces no warning from that policy.
- With `WARNING`, a warning can be observed if logging configuration allows displaying it.
- With `FAILING`, mapping fails instead of silently skipping.

If using `WARNING`, ensure the relevant logger actually displays warning-level messages. A configuration capable of logging whose logs are filtered out still fails to deliver the signal operators expect.

### This policy does not catch every kind of missing data

It is not a general schema validator. Distinguish carefully:

| Situation | Can you rely on the unknown-column policy? |
|---|---|
| SQL returns a column with no target during auto-mapping | This is the case the policy can detect |
| DTO has a property, but SQL selects no column for it | Detection is not guaranteed |
| `autoMapping="false"` and query adds an undeclared column | There is no corresponding auto-mapping step for this policy to check |
| Alias change breaks an explicit mapping | Does not replace verifying the mapping contract |
| Result is a Map accepting flexible keys | Does not create a fixed property contract like a bean |
| Actual value fails type conversion | Also depends on data reading errors and `TypeHandler`, not just unknown-column policy |

Enabling `FAILING` does not prove all required properties were populated. You still need to verify values actually used by business logic.

## 8. Why Is `FULL` Error-Prone in Join Results?

Suppose there are two classes:

```text
PostView:   id, title, author
AuthorView: id, name
```

A query selects:

```sql
SELECT
    p.id AS id,
    p.title AS title,
    a.id AS author_id,
    a.name AS author_name
FROM post p
LEFT JOIN author a ON a.id = p.author_id;
```

Incomplete mapping:

```xml
<resultMap id="postLooseMap" type="example.posts.PostView">
    <id property="id" column="id"/>
    <result property="title" column="title"/>

    <association property="author"
                 javaType="example.posts.AuthorView">
        <result property="name" column="author_name"/>
    </association>
</resultMap>
```

`AuthorView` has an `id` property, yet lacks an explicit mapping for `author_id`. Under `FULL` mode, the post's result column labeled `id` can be auto-mapped into `author.id` because the property name matches.

For example, if the post has ID `20` and the author has ID `7`, the object may wrongly receive:

```text
post.id        = 20
post.author.id = 20  // Value belonging to the post went into the author.
```

This is a dangerous bug because the data type is still valid. There is no number-to-string conversion error to halt the program.

If strict unknown-column policy is enabled, `FULL` may also generate warnings or errors on columns not belonging to the object currently under inspection. Interpret signals in the context of nested mapping rather than expecting every column of a joined row to belong to every class.

## 9. Clarifying Joins with Aliases, Prefixes, and Explicit Mapping

You can assign separate labels for each side:

```sql
SELECT
    p.id AS post_id,
    p.title AS post_title,
    a.id AS author_id,
    a.name AS author_name
FROM post p
LEFT JOIN author a ON a.id = p.author_id;
```

Author mapping configuration:

```xml
<resultMap id="authorMap"
           type="example.posts.AuthorView"
           autoMapping="false">
    <id property="id" column="id"/>
    <result property="name" column="name"/>
</resultMap>
```

Post mapping configuration:

```xml
<resultMap id="postMap"
           type="example.posts.PostView"
           autoMapping="false">
    <id property="id" column="post_id"/>
    <result property="title" column="post_title"/>

    <association property="author"
                 resultMap="authorMap"
                 columnPrefix="author_"
                 notNullColumn="id"/>
</resultMap>
```

Inside `authorMap`, the names `id` and `name` are used with prefix `author_`, thus matching labels `author_id` and `author_name` from this query. `notNullColumn="id"` is also evaluated with the prefix, expressing the author's existence condition via column `author_id`.

This clarifies three things:

- The post receives values from the specified `post_...` columns.
- The author receives values within the `author_...` column namespace.
- Neither `resultMap` relies on auto-discovering missing properties.

`columnPrefix` lets you reuse a child configuration when multiple queries apply different prefixes. It does not replace aliases in SQL: actual column labels must still match the declared prefix and column names.

The `PostView` and `AuthorView` classes here illustrate the join structure; when implementing, declare beans with matching properties and assignment paths. What must be controlled is the source of every property, especially common names like `id`, `name`, and `status`.

## 10. `NULL` and Empty Rows Are Two Separate Behavior Classes

### 10.1. `callSettersOnNulls` does not decide which columns match

If `email` already matches the right property but the SQL value is `NULL`:

- Under typical configuration, the setter is not necessarily called with `null`.
- If the bean has a custom initializer value, that value may remain.
- When `callSettersOnNulls` is enabled, MyBatis can call setters for `NULL` values on reference-type properties; `NULL` cannot be assigned to primitives.

For maps, this setting also governs whether an entry with value `null` is inserted.

Do not use a Java initial value to conclude SQL returned that value. For example, `active = false` in an object does not prove the SQL column was `FALSE` if the property was never assigned.

### 10.2. `returnInstanceForEmptyRow` does not fabricate missing data

When all columns of a row are `NULL`, default configuration may prevent MyBatis from returning an empty object for that row. `returnInstanceForEmptyRow` controls the related behavior.

Enabling it does not make an unselected column appear in the result, does not fix a broken mapping, and does not prove a left-joined child object actually exists.

For optional relationships, explicitly design the child identifier column, aliases, mappings, and conditions like `notNullColumn` when needed. Do not replace relationship existence logic with a global empty-row instantiation setting.

## 11. Choosing Convention Scope Intentionally

You can rely on these guidelines when designing mappers:

| Query type | How to keep the contract clear |
|---|---|
| Flat bean, consistent column names | `resultType` with aliases or an established naming convention |
| A few names outside convention | Explicit mapping for differing names, remaining fields auto-mapped per chosen policy |
| DTO with a tightly constrained contract | `resultMap autoMapping="false"` with explicit mapping list |
| Join creating nested objects | Unambiguous aliases, prefixes where appropriate, complete identity and property mappings |
| Need to detect unexpected columns | Use unknown-column policy where auto-mapping applies and understand its limits |

Do not switch to `FULL` just because a nested field is unpopulated. First trace the source column, result label, child `resultMap`, and target property. A missing mapping should generally be made explicit right on that relationship.

Nor should you disable auto-mapping application-wide just for one complex join query. Local configuration lets you bound the policy where needed, provided that scope is consistently documented and tested.

Whichever approach you choose, list required columns instead of using `SELECT *` in stable contracts. Adding a column to a table can inadvertently alter auto-mapped results if the Java class happens to have a matching property name.

## 12. Verifying Behavior at the Mapper Call Site

The following snippet uses the example customer mapper with a configured `SqlSessionFactory sqlSessionFactory`:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    CustomerMapper mapper = session.getMapper(CustomerMapper.class);

    CustomerView mixed = mapper.findMixed(101L);
    CustomerView explicit = mapper.findExplicit(101L);

    System.out.println(mixed.getCreditLimit());
    System.out.println(explicit.getCreditLimit());
}
```

With the presented configurations and sample data, both receive the credit limit. Yet their guarantees come from different sources:

```text
mixed.creditLimit
    → relies on auto-mapping and the rule credit_limit → creditLimit

explicit.creditLimit
    → relies on the pair column="credit_limit", property="creditLimit"
```

If the camelCase rule is turned off, the explicit mapping still accurately describes the name relationship. With the mixed mapping, the auto-mapped portion's outcome may change or trigger warnings/errors depending on the unknown-column policy.

Do not only verify that the method returns a non-NULL object. Inspect every required field, child object identities, and absent-relationship cases to catch mapping bugs that still produce seemingly valid objects.

## 13. Practice Exercises

Perform the configuration changes in separate practice runs to see clearly which factor drives each behavior:

1. Read `CustomerView` using mixed mapping and explicit mapping; compare all five properties.
2. Disable `mapUnderscoreToCamelCase` and observe `creditLimit` under both options.
3. Set the global setting to `NONE` while keeping `autoMapping="true"` on the mixed mapping, then explain why the local setting still takes effect.
4. Change the mixed mapping to `autoMapping="false"` without adding the missing elements; identify which properties stop getting populated.
5. Add a `migration_tag` column to the result and observe the difference among `NONE`, `WARNING`, and `FAILING` policies while auto-mapping runs.
6. Analyze the post–author example: pinpoint where the `id` column can go wrong under `FULL`, then compare with the prefixed version.
7. Test data containing `NULL` columns and distinguish mapping name errors from the setter-calling policy on `NULL`.

An auto-mapping configuration is under control when readers can point out the auto-mapping scope, naming rules, unknown-column policy, and local mappings that take precedence. Whenever joins or schema changes occur, re-verify this contract against the SQL and Java model actually in use.