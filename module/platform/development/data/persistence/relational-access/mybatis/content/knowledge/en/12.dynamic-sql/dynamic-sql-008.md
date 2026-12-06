# Building an IN Clause with Bound Parameters

In MYBATIS, the application deliberately writes SQL and maps parameters and results back to Java. When you need to fetch data matching a set of IDs, statuses, or business codes, the `IN` clause expresses the membership condition. However, a Java collection does not automatically turn into a list of SQL values through a single placeholder.

This lesson belongs to the **Dynamic SQL** chapter, focusing on using `<foreach>` to generate multiple placeholders and bind each value via JDBC. It also clarifies the contract for empty lists, null elements, result ordering, and size limits, helping write consistent Mappers across `SqlSession`, testing, or Spring Boot integration.

## 1. Objectives

After this lesson, you will be able to:

- Write `IN` using `<foreach>` with `#{item}` for each element.
- Distinguish SQL structure expansion from raw input text insertion.
- Keep the collection name aligned with `@Param` and parameter objects.
- Choose clear behavior when a list is null or empty.
- Explain the impact of null elements, duplicate values, and `NOT IN`.
- Verify returned data, tenant scope, and handle large parameter sets.

## 2. Why Does IN (#{ids}) Not Expand a List?

Suppose the caller has:

```java
List<Long> ids = List.of(10L, 20L, 30L);
```

If you write:

```xml
WHERE id IN (#{ids})
```

the SQL placeholder structure is merely:

```sql
WHERE id IN (?)
```

This is a single JDBC value slot, not three slots for three IDs. MyBatis does not automatically turn a `List<Long>` into the string `10, 20, 30` and treat it as SQL syntax.

With standard `IN` usage, you need:

```sql
WHERE id IN (?, ?, ?)
```

and bind three separate values. The placeholder count depends on the number of elements; each element's value is still passed as data.

Some database engines support array parameters or table-valued types with dedicated syntax. That is a different strategy requiring corresponding SQL and type mapping, not an automatic behavior of `IN (#{ids})`.

## 3. foreach Generates Repeated Structure, Placeholders Bind Values

A basic fragment:

```xml
p.id IN
<foreach collection="ids"
         item="id"
         open="("
         separator=","
         close=")">
    #{id}
</foreach>
```

Attributes:

| Attribute | Role |
| --- | --- |
| `collection="ids"` | Collection in the parameter object to iterate over |
| `item="id"` | Variable name representing the current element in the loop body |
| `open="("` | Opening text for the list when content is generated |
| `separator=","` | Delimiter between repeated items |
| `close=")"` | Closing text for the list |

MyBatis uses the iteration variable to create distinct parameter mappings for each element. The author does not have to number placeholders manually as `id1`, `id2`, `id3`.

With `ids = [10, 20, 30]`, the conceptual result is:

```text
SQL:     p.id IN (?, ?, ?)
Values:  10, 20, 30
```

The loop body uses `#{id}`, not `${id}`. The structure is controlled by the Mapper; the data is bound through the parameter mechanism.

## 4. Complete Example: Reading Accounts by a Set of IDs

### 4.1. Schema and Contract

```sql
CREATE TABLE user_account (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    email VARCHAR(255) NOT NULL,
    display_name VARCHAR(120) NOT NULL,
    status VARCHAR(20) NOT NULL
);
```

Example contract:

```text
tenantId is mandatory and comes from an appropriate application context.
null ids is invalid input at the service layer.
Empty ids means no accounts are selected.
null elements are not accepted.
Duplicate IDs do not cause an account to appear more than once.
Non-existent IDs or IDs belonging to another tenant are not returned.
Results are ordered by id ascending.
```

This is a "find by selected set" operation, unlike a search filter where an absent list means no ID restriction.

### 4.2. Result Element JavaBean

```java
package com.example.account;

public class AccountView {
    private Long id;
    private String email;
    private String displayName;
    private String status;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }

    public String getDisplayName() { return displayName; }
    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
}
```

### 4.3. Mapper Interface

```java
package com.example.account;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface AccountMapper {
    List<AccountView> findByIds(
        @Param("tenantId") Long tenantId,
        @Param("ids") List<Long> ids
    );
}
```

`@Param("ids")` names the collection explicitly. `collection="ids"` in XML must match this name.

### 4.4. Mapper XML with Empty-List Branch

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.account.AccountMapper">

    <resultMap id="accountViewMap"
               type="com.example.account.AccountView"
               autoMapping="false">
        <id property="id" column="id" />
        <result property="email" column="email" />
        <result property="displayName" column="display_name" />
        <result property="status" column="status" />
    </resultMap>

    <select id="findByIds" resultMap="accountViewMap">
        SELECT
            a.id,
            a.email,
            a.display_name,
            a.status
        FROM user_account a
        WHERE a.tenant_id = #{tenantId}
        <choose>
            <when test="ids != null and ids.size() > 0">
                AND a.id IN
                <foreach collection="ids"
                         item="id"
                         open="("
                         separator=","
                         close=")">
                    #{id}
                </foreach>
            </when>
            <otherwise>
                AND 1 = 0
            </otherwise>
        </choose>
        ORDER BY a.id
    </select>

</mapper>
```

The `AND 1 = 0` branch preserves "no selected elements means no results" if the statement directly receives an empty or null list. It does not replace rejecting null as an error in the service layer; the two layers serve separate purposes.

The tenant condition is not inside an optional branch. Selecting an ID does not prove the caller has permission to access an arbitrary tenant; tenant values and access permissions must be controlled in the application.

### 4.5. Preparing Input in the Service Layer

```java
package com.example.account;

import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;

public class AccountService {
    private final AccountMapper mapper;

    public AccountService(AccountMapper mapper) {
        this.mapper = mapper;
    }

    public List<AccountView> findSelected(
        Long tenantId,
        List<Long> ids
    ) {
        if (tenantId == null) {
            throw new IllegalArgumentException("Missing tenantId");
        }
        if (ids == null) {
            throw new IllegalArgumentException("Missing id list");
        }
        if (ids.stream().anyMatch(java.util.Objects::isNull)) {
            throw new IllegalArgumentException("List contains null id");
        }
        if (ids.isEmpty()) {
            return List.of();
        }

        List<Long> normalized = new ArrayList<>(new LinkedHashSet<>(ids));
        return mapper.findByIds(tenantId, normalized);
    }
}
```

Deduplicating IDs avoids unnecessary placeholders. `LinkedHashSet` preserves encounter order during normalization, though it does not make SQL return rows in input order; the statement still declares `ORDER BY a.id`.

The example uses `List.of()` and assumes a Java version supporting it. It can be replaced with an empty-list factory suited to the project's Java version.

## 5. Do Not Concatenate Comma-Separated Input Strings into SQL

Approach to avoid:

```xml
WHERE a.id IN (${idsCsv})
```

if `idsCsv` is text from a request, such as `"10,20,30"`. `${...}` injects text directly into SQL; it does not create separate JDBC parameter values.

Likewise:

```xml
<foreach collection="ids" item="id" separator=",">
    ${id}
</foreach>
```

uses a loop yet still injects text instead of binding values.

Proper approach for the example:

```xml
<foreach collection="ids" item="id" open="(" separator="," close=")">
    #{id}
</foreach>
```

If an API accepts a CSV string, parse and validate it into a `List<Long>` at the application boundary, then pass the typed collection to the Mapper. Do not use SQL as a text-list parser.

Also do not wrap placeholders in quotes:

```xml
IN ('#{id}')
```

For string parameters, still use `#{value}`; JDBC handles passing the value with the proper type. Manual quotes around placeholders are not how valid bound values are created.

## 6. Collection Names and Element Types

### 6.1. Collection Named with @Param

```java
List<AccountView> findByIds(@Param("ids") List<Long> ids);
```

means XML uses `collection="ids"`, regardless of whether the Java variable is renamed to `accountIds`. The annotation name is the declared contract with XML.

### 6.2. Collection Inside a JavaBean

If the Mapper directly accepts a JavaBean:

```java
class AccountSearch {
    private List<Long> accountIds;
    // Corresponding getter/setter
}
```

you can use `collection="accountIds"`. If the JavaBean is wrapped with `@Param("search")`, the path becomes `search.accountIds`.

Default names like `list`, `collection`, and `array` appear in corresponding MyBatis parameter shapes. For readable or multi-parameter Mappers, naming explicitly with `@Param` avoids forcing maintainers to memorize each wrapping rule.

### 6.3. Object Elements

Loops are not limited to scalar values:

```xml
<foreach collection="accounts"
         item="account"
         open="("
         separator=","
         close=")">
    #{account.id}
</foreach>
```

This example assumes `accounts` is a collection of objects with a clearly defined `id` property. Both non-null elements and non-null `id` properties must be validated per contract.

If only IDs are needed for the query, passing `List<Long>` usually keeps the input narrower and easier to validate than passing the full account model.

## 7. Empty Lists Must Have a Predetermined Meaning

A loop with zero elements does not produce a valid placeholder list for every SQL statement. Writing `AND a.id IN` outside the loop and omitting the inner content can leave SQL missing an operand; writing `IN ()` manually is also not syntax supported uniformly across all databases.

Three common contracts:

| Need | How Should an Empty List Be Interpreted? |
| --- | --- |
| Read selected accounts | No accounts; return empty or use an always-false condition |
| Optional ID filter in search | May mean do not apply filter, if API clearly declares it |
| Update/delete selected set | Reject or do not execute, per the operation contract |

Do not copy a fragment from an optional search into a delete command without reviewing empty-list behavior.

Dangerous contract example:

```xml
DELETE FROM user_account
WHERE tenant_id = #{tenantId}
<if test="ids != null and ids.size() > 0">
    AND id IN
    <foreach collection="ids" item="id" open="(" separator="," close=")">
        #{id}
    </foreach>
</if>
```

If the list is empty, the ID condition disappears and the statement has tenant-wide scope. That is not the normal meaning of "delete the selected rows".

### 7.1. foreach nullable Does Not Define Business Contract

In MyBatis versions supporting the `nullable` attribute on `<foreach>`, it governs how a null `collection` expression is handled. Allowing a null collection to be skipped does not automatically mean return empty, does not generate `1 = 0`, and does not guarantee the surrounding `IN` clause remains valid.

Handle null/empty at the proper contract and statement-structure level rather than using a loop option in place of that decision.

## 8. Null Elements and Three-Valued SQL Logic

With:

```sql
WHERE category_id IN (5, NULL)
```

a row with `category_id = 5` can match, but a row with `category_id IS NULL` is not considered a match just because the list contains `NULL`.

To match both category 5 and uncategorized rows, express it explicitly:

```sql
WHERE (
    category_id IN (?)
    OR category_id IS NULL
)
```

Non-null values in the list and the "include null" option should be prepared explicitly in the input. If there are tenant or status conditions outside the group, parentheses are required to keep scope over the entire `OR`.

In the example fetching accounts by primary key, there is no business reason for a null ID, so the service layer rejects it. Merely adding `jdbcType=BIGINT` for a null element does not alter SQL comparison semantics; parameter type and null semantics are two separate things.

## 9. NOT IN Requires Separate Caution

Example:

```sql
WHERE id NOT IN (10, NULL)
```

can prevent rows you expected to keep from satisfying the condition because the comparison result can evaluate to UNKNOWN. Do not extend the intuition "not in the selected IDs" to a list containing null while ignoring SQL logic.

Questions to answer before using `NOT IN`:

1. Are null elements allowed in the list?
2. Can the compared column be null, and should those rows be kept?
3. Does an empty list mean exclude no rows or an invalid operation?
4. If this is a write statement, is the remaining scope when the condition is dropped what you want?

When excluding against another table or query, `NOT EXISTS` may express the requirement better, though correlation conditions and null handling must still be designed explicitly. Do not swap one operator for another without checking its semantics.

## 10. Duplicates, Missing IDs, and Result Ordering

### 10.1. IN Does Not Multiply Rows by Value Repetition

In a simple query on a primary-key table:

```sql
WHERE id IN (10, 10, 20)
```

does not cause row ID 10 to appear twice because 10 appears twice in the list. `IN` is a membership condition.

If the query also performs a one-to-many join, multiple rows for the same account can come from the join. Do not use input deduplication to mask result-shape issues or `resultMap` grouping problems.

### 10.2. Results Do Not Have to Match Input Count

`ids = [10, 20, 999]` may return only two rows because 999 does not exist. An ID belonging to another tenant is also excluded by the example's condition.

If business logic requires every ID to be found, compare the valid input ID set with the returned ID set within the same data scope. Do not assume `result.size() == ids.size()` when input can contain duplicates or when the contract permits missing items.

### 10.3. IN Does Not Guarantee List Order

```sql
WHERE id IN (30, 10, 20)
```

does not force results to come back in the order 30, 10, 20. The main example uses `ORDER BY id`, so results come back in ascending order.

If an API needs to preserve selection order, you can fetch rows, index them by ID, and build the output in input-list order while defining policy for missing and duplicate IDs. You can also use a dialect-specific SQL construct that carries order; design and bind parameters accordingly.

Do not rely on incidental ordering from a single run to define a contract.

## 11. IN with Composite Keys Must Preserve Each Pair

Suppose the identifier is `(tenant_id, account_number)` and you want to select two keys:

```text
(1, 10)
(2, 20)
```

Writing:

```sql
tenant_id IN (1, 2)
AND account_number IN (10, 20)
```

also allows the combinations `(1, 20)` and `(2, 10)`. That is not the same key set.

In dialects supporting tuple comparison, you can build:

```xml
(tenant_id, account_number) IN
<foreach collection="keys" item="key" open="(" separator="," close=")">
    (#{key.tenantId}, #{key.accountNumber})
</foreach>
```

This extended example assumes `keys` is a non-empty collection of key objects with matching non-null properties.

Tuple syntax and optimizer support depend on the database engine. Another option is grouping pairs with `OR`, or joining with a structured key source. Whichever method is chosen, keep components of each key paired rather than splitting them into two independent sets.

## 12. Large Parameter Sets and Environment Limits

Each element adds a placeholder. The database or driver may impose limits on parameters per statement, elements in an `IN` expression, SQL length, or network packet size.

Do not pick one universal limit for all database engines. Consider dialect, version, driver, other parameters in the statement, and active configuration.

Approaches include:

- Bounding input size at the API contract.
- Splitting the query into chunks suited to the environment and merging results deliberately.
- Placing the key set into a table/temporary-table source and joining, if appropriate.
- Using array parameters or specialized mechanisms supported by the database and driver.
- Keeping the data as a subquery if the key set already resides in the database, instead of pulling everything to Java and sending it back.

A statement with varying placeholder counts also creates distinct SQL shapes. Parse overhead, execution plans, and statement caching must be observed under realistic workloads, not just whether the statement is valid.

### 12.1. Splitting into Multiple Groups in One SQL Does Not Reduce Total Parameters

Writing:

```sql
WHERE tenant_id = ?
  AND (
      id IN (?, ?, ?)
      OR id IN (?, ?, ?)
  )
```

may work around a per-`IN`-expression limit in some environments, but the total statement still has all placeholders. It does not solve a total parameter limit on its own.

For `IN` groups, the connector matching set union is `OR`, and parentheses are required so the tenant condition applies to all groups.

For `NOT IN` across multiple non-null groups, exclusion logic generally requires `AND` between groups. Do not copy `IN`'s `OR` structure verbatim for exclusion.

### 12.2. Splitting into Multiple Statements Changes Data Observation

When reading across multiple chunks:

- Each ID should be handled once per the chosen duplicate policy.
- Results from chunks must be merged and re-sorted per the global contract.
- Applying `LIMIT` independently to each chunk does not automatically produce a valid global page.
- Queries may observe intervening data changes if consistency/isolation is not designed properly.

When writing in multiple chunks, transaction boundaries decide whether all chunks must succeed together or partial success is allowed. Splitting a list does not turn the operation into a batch executor or automatically make all chunks atomic.

## 13. Testing SQL and Result Sets

The snippets below are practical guidance assuming a testing framework, Mapper, and fixtures are prepared.

Baseline data:

```sql
INSERT INTO user_account (id, tenant_id, email, display_name, status)
VALUES (10, 7, 'an@example.test', 'Nguyễn An', 'ACTIVE');

INSERT INTO user_account (id, tenant_id, email, display_name, status)
VALUES (20, 7, 'binh@example.test', 'Trần Bình', 'ACTIVE');

INSERT INTO user_account (id, tenant_id, email, display_name, status)
VALUES (30, 8, 'chi@example.test', 'Lê Chi', 'ACTIVE');
```

### 13.1. Multiple IDs, Including Out-of-Scope and Non-Existent IDs

```java
List<AccountView> accounts = service.findSelected(
    7L,
    List.of(20L, 10L, 30L, 999L)
);

assertEquals(2, accounts.size());
assertEquals(Long.valueOf(10L), accounts.get(0).getId());
assertEquals(Long.valueOf(20L), accounts.get(1).getId());
assertEquals("Nguyễn An", accounts.get(0).getDisplayName());
assertEquals("Trần Bình", accounts.get(1).getDisplayName());
```

Positional assertions rely on `ORDER BY a.id`, not on input list order.

### 13.2. Empty List and Duplicate Values

```java
assertTrue(service.findSelected(7L, List.of()).isEmpty());

List<AccountView> accounts = service.findSelected(
    7L,
    List.of(10L, 10L, 20L)
);
assertEquals(2, accounts.size());
```

The empty-list service case confirms no statement needs to execute when there are no elements. If you want to test the defensive branch in XML, call the Mapper directly with an empty list in a separate integration test and assert empty results.

### 13.3. null Must Not Be Confused with Empty

```java
assertThrows(
    IllegalArgumentException.class,
    () -> service.findSelected(7L, null)
);

assertThrows(
    IllegalArgumentException.class,
    () -> service.findSelected(
        7L,
        java.util.Arrays.asList(10L, null)
    )
);
```

Use a collection that permits null elements to test the null-element case; `List.of(...)` rejects null elements.

### 13.4. Valuable Case Matrix

| Case | What to Verify |
| --- | --- |
| Single ID | One placeholder and right row |
| Multiple IDs | Every value bound, right result set |
| Empty | No incomplete `IN` SQL and no scope widening |
| Null collection | Behavior matches caller/Mapper contract |
| Null element | Handled per published policy |
| Duplicate IDs | Does not skew output set or expected count |
| ID from another tenant | Does not bypass mandatory scope |
| String with quotes in a string query | Still handled as parameter data |
| Large set near supported limit | Does not exceed environment statement limits |
| Composite key | Unselected cross-combinations do not appear |

Mocking the Mapper does not verify placeholder counts, JDBC type passing, or actual `IN` syntax. Those require integration tests with an appropriate database and driver.

You can inspect `BoundSql`/SQL logs to diagnose structure and parameter lists. Do not log unnecessary sensitive values merely to count placeholders.

## 14. Common Mistakes

| Symptom | Cause to Inspect |
| --- | --- |
| `IN (?)` receives an entire List | Not expanded into one placeholder per element |
| SQL contains raw CSV string | Using text substitution or passing wrong input type |
| Collection cannot be found | Name does not match `@Param`/JavaBean |
| Extra commas, missing parentheses | Manual concatenation instead of consistent `separator`/`open`/`close` |
| Empty list causes overly broad read/write | ID condition dropped without deciding empty contract |
| List contains null yet null rows are missed | Confusing `IN` with null with `IS NULL` |
| `NOT IN` returns unexpected set | SQL null logic not accounted for |
| Results not in `ids` order | Missing `ORDER BY`/reordering contract |
| Large input set fails | Environment element/parameter/SQL length limit |
| Composite key returns extra rows | Key components split into two independent `IN` sets |

Fixes should keep structure in the Mapper and data in placeholders. Do not swap `#{...}` for `${...}` to make a type or parameter-name error go away.

## 15. Practice Exercises

### Exercise 1: Finding by a Set of Statuses

Write a Mapper taking `tenantId` and `List<String> statuses`. Use `foreach` to bind each status, explicitly choose whether an empty list means no results or no filter, and test against that contract.

### Exercise 2: Comparing Three Inputs

Explain the differences between `IN (#{ids})`, `IN (${idsCsv})`, and `foreach` with `#{id}`. Given a three-element list, show the SQL structure and value-passing mechanism of the intended approach.

### Exercise 3: Delete Command Scope

Design a command to delete selected IDs within a tenant. Reject null/empty per your policy and ensure the ID condition cannot silently disappear into a tenant-wide delete.

### Exercise 4: null and NOT IN

Use a nullable column to contrast `IN (5, NULL)`, `NOT IN (5, NULL)`, and an explicit condition with `IS NULL`. Write a contract for rows with no value rather than inferring from Java collections.

### Exercise 5: Composite Keys and Large Sets

Select `(tenant=1, number=10)` and `(tenant=2, number=20)`. Preserve exact pairs in a query suited to your dialect, then explain how to handle the case where the key set exceeds the statement size supported by the environment.

## 16. Summary

For standard `IN` clauses, `<foreach>` generates the right number of placeholders while `#{item}` binds each value. A collection does not become multiple parameters just by placing it inside a single placeholder.

Define the contract for null and empty sets, validate elements, preserve mandatory scope, and specify output ordering explicitly. With large datasets or multi-part keys, continue preserving key-set semantics rather than merely producing longer, harder-to-verify SQL.
