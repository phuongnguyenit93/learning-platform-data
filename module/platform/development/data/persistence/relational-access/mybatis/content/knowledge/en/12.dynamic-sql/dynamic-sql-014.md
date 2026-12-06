# Testing Branch Combinations to Prevent Missing or Extra SQL Components

In MYBATIS, the application deliberately writes SQL and maps parameters and results back to Java. With dynamic SQL, a single mapped statement can produce many statement shapes depending on input. A query that runs fine when all filters are populated can still produce an empty `WHERE`, trailing commas, or dropped conditions when only a few branches participate.

This lesson belongs to the **Dynamic SQL** chapter, focusing on testing branch combinations against input contracts, SQL structure, and returned data. The content connects Mappers, `SqlSession`, dynamic elements, and integration testing; when using Spring Boot, Mapper loading or transaction management does not replace verifying each query shape that must be supported.

## 1. Objectives

After this lesson, you will be able to:

- Enumerate branches and the SQL components each branch produces.
- Distinguish valid inputs, boundary inputs, and inputs that must be rejected.
- Choose test combinations to catch missing/extra components and logic errors.
- Inspect `BoundSql`, parameter mapping counts, and executed SQL.
- Verify expected data rather than merely checking that no exception is thrown.
- Protect mandatory conditions, `AND`/`OR` groups, `IN` lists, and dynamic update lists.

## 2. A Dynamic Statement Is a Family of SQL Statements

Example:

```xml
<if test="filter.status != null">
    AND p.status = #{filter.status}
</if>

<if test="filter.minPrice != null">
    AND p.price &gt;= #{filter.minPrice}
</if>
```

Two independent branches create four present/absent combinations. As more filters are added, combinations grow quickly. Just looking at the boolean states of `n` independent branches yields up to `2^n` combinations before considering empty strings or multi-element collections.

Not every combination needs its own test with a large fixture. However, you must know:

1. Which combinations are valid under the API?
2. Which branches depend on other branches?
3. Which components could lose separators, lack operands, or widen scope?
4. Which distinct values produce the same SQL shape?
5. Which inputs must be blocked before reaching the Mapper?

A deliberate matrix answers these questions better than picking a few random inputs.

## 3. Three Complementary Layers of Verification

| Layer | What Must Be Verified | What Remains Unverified? |
| --- | --- | --- |
| Input contract | Null, empty, value domains, conflicting combinations handled right | SQL syntax and JDBC value binding |
| Generated SQL | Correct branches, separators, placeholders, and structural scope | Business meaning of data and full DB compatibility |
| Execution via Mapper | Database accepts SQL and returns/writes right data | Any other combinations without test coverage |

Loading XML successfully only verifies part of the configuration. SQL fragments generated at runtime can still fail for a specific combination.

Likewise, SQL without syntax errors might omit a tenant condition, misgroup an `OR`, or swap two values of the same type. Thus, "no exception thrown" is not sufficient criteria for a data test.

## 4. Example: Searching Products with Multiple Interacting Branches

### 4.1. Input Contract

We need to find product IDs under these rules:

```text
Tenant is always mandatory.
null filter means no optional filters added.
status if present is combined with AND.
sku and namePattern if both present are combined in an OR group.
null ids means do not filter by id.
Empty ids means zero items selected, return empty.
Null elements in ids are not accepted.
minPrice/maxPrice if present are inclusive.
Input where minPrice > maxPrice is rejected.
Results are ordered by id ascending.
```

Strings are normalized and validated at the application boundary. The example assumes whitespace strings have already been converted to null or rejected per policy before the Mapper; do not leave XML and validation with two different interpretations.

### 4.2. Filter JavaBean

```java
package com.example.product;

import java.math.BigDecimal;
import java.util.List;

public class ProductFilter {
    private String status;
    private String sku;
    private String namePattern;
    private List<Long> ids;
    private BigDecimal minPrice;
    private BigDecimal maxPrice;

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public String getSku() { return sku; }
    public void setSku(String sku) { this.sku = sku; }

    public String getNamePattern() { return namePattern; }
    public void setNamePattern(String namePattern) {
        this.namePattern = namePattern;
    }

    public List<Long> getIds() { return ids; }
    public void setIds(List<Long> ids) { this.ids = ids; }

    public BigDecimal getMinPrice() { return minPrice; }
    public void setMinPrice(BigDecimal minPrice) {
        this.minPrice = minPrice;
    }

    public BigDecimal getMaxPrice() { return maxPrice; }
    public void setMaxPrice(BigDecimal maxPrice) {
        this.maxPrice = maxPrice;
    }
}
```

### 4.3. Schema and Data Capable of Exposing Bugs

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    sku VARCHAR(80) NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL,
    price DECIMAL(12, 2) NOT NULL,
    UNIQUE (tenant_id, sku)
);

INSERT INTO product (id, tenant_id, sku, product_name, status, price)
VALUES (10, 7, 'KB-001', 'Alpha keyboard', 'ACTIVE', 100);

INSERT INTO product (id, tenant_id, sku, product_name, status, price)
VALUES (20, 7, 'MS-001', 'Beta mouse', 'INACTIVE', 200);

INSERT INTO product (id, tenant_id, sku, product_name, status, price)
VALUES (30, 7, 'CB-001', 'Alpha cable', 'ACTIVE', 0);

INSERT INTO product (id, tenant_id, sku, product_name, status, price)
VALUES (40, 8, 'KB-001', 'Alpha keyboard', 'ACTIVE', 100);
```

The dataset includes a matching product in another tenant, SKU and name matches sitting on different rows, a zero price, and a price sitting right on the boundary. These differences help surface bugs that overly uniform fixtures hide.

### 4.4. Mapper Interface

```java
package com.example.product;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    List<Long> searchIds(
        @Param("tenantId") Long tenantId,
        @Param("filter") ProductFilter filter
    );
}
```

The query fetches only IDs to focus on query logic. When adding a multi-field DTO, also verify the mapping contract for each property.

### 4.5. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.product.ProductMapper">

    <select id="searchIds" resultType="java.lang.Long">
        SELECT p.id
        FROM product p
        WHERE p.tenant_id = #{tenantId}

        <if test="filter != null and filter.status != null">
            AND p.status = #{filter.status}
        </if>

        <if test="filter != null
                  and (filter.sku != null or filter.namePattern != null)">
            <trim prefix="AND (" suffix=")" prefixOverrides="OR ">
                <if test="filter.sku != null">
                    OR p.sku = #{filter.sku}
                </if>
                <if test="filter.namePattern != null">
                    OR p.product_name LIKE #{filter.namePattern}
                </if>
            </trim>
        </if>

        <if test="filter != null and filter.ids != null">
            <choose>
                <when test="filter.ids.size() > 0">
                    AND p.id IN
                    <foreach collection="filter.ids"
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
        </if>

        <if test="filter != null and filter.minPrice != null">
            AND p.price &gt;= #{filter.minPrice}
        </if>

        <if test="filter != null and filter.maxPrice != null">
            AND p.price &lt;= #{filter.maxPrice}
        </if>

        ORDER BY p.id
    </select>

</mapper>
```

Structural decisions are visible immediately:

- Tenant cannot be omitted by optional branches.
- The `OR` group has parentheses and is generated only when non-empty.
- The first element of the group has no leftover `OR`.
- Empty `ids` generates a false condition rather than dropping the filter.
- Each element of `ids` uses `#{id}`, not raw text injection into SQL.
- Price comparisons are XML-escaped.

## 5. Inventorying Branches by the SQL Components They Produce

An inventory table for the statement above:

| Branch | Important States | Generated Component |
| --- | --- | --- |
| `filter` | null, object present | Can omit all optional parts |
| `status` | null, value present | One `AND` and one placeholder |
| `sku`/`namePattern` | Neither, SKU only, name only, both | No group, or group with one/two operands |
| `ids` | null, empty, one, many | No filter, false condition, or `IN` with varying placeholders |
| `minPrice` | null, value present | One lower bound |
| `maxPrice` | null, value present | One upper bound |
| `min`/`max` both present | Ordered, inverted | Range query or rejected input |

These are the states with structural or semantic impact. Do not lump all non-null collections into a single "present" state, because empty collections and multi-element collections produce different SQL requirements.

## 6. Building a Matrix of Baseline and Interaction Cases

### 6.1. OR Group Needs All Four States

| SKU | Name Pattern | Expected SQL |
| --- | --- | --- |
| Absent | Absent | Group omitted |
| Present | Absent | `AND (p.sku = ?)` |
| Absent | Present | `AND (p.product_name LIKE ?)` |
| Present | Present | `AND (p.sku = ? OR p.product_name LIKE ?)` |

The name-only case tests stripping the leading `OR` on the second branch. The both-present case tests the separator and parentheses. The neither-present case verifies `AND ()` is not generated.

### 6.2. IN List Needs Testing by Size

| ids | Expectation |
| --- | --- |
| null | No ID condition added per example contract |
| Empty | `AND 1 = 0`, no empty `IN` |
| One element | `IN` with one placeholder |
| Multiple elements | Right placeholder count and separators |
| Contains null element | Rejected by validation |

### 6.3. Combining with Mandatory Scope

Include at least one case with the `OR` group and matching data in another tenant. If parentheses are dropped:

```sql
WHERE p.tenant_id = ?
  AND p.sku = ?
   OR p.product_name LIKE ?
```

the name branch can widen scope outside the tenant due to operator precedence. The SQL remains syntactically valid and superficial structural tests may miss it.

### 6.4. Selecting Risk-Based Interactions

Worthwhile interactions to test in this example:

- `OR` combined with tenant.
- `OR` combined with `status` to ensure `status` applies across the whole group.
- Empty `ids` combined with remaining conditions to ensure empty results still hold.
- Equal lower and upper price bounds to confirm inclusive comparison.
- Price equal to `0` so it is not treated as missing data.
- All branches populated to observe parameter ordering and total placeholder count.

Pairwise testing can reduce case counts for branches with many combinations, but does not guarantee three-way or higher dependencies are covered. Combinations capable of breaking parentheses, scope, or lists must be chosen directly from the Mapper structure.

With few branches, enumerating all valid combinations may be simpler than optimizing a matrix. With many hard-to-explain branches, splitting query contracts may be preferable to simply adding more tests.

## 7. Testing Inputs That Must Be Blocked

Validation should not wait for the database to raise a cryptic SQL error on combinations already known to be invalid.

A service-layer validation snippet:

```java
if (tenantId == null) {
    throw new IllegalArgumentException("Missing tenantId");
}

if (filter != null) {
    if (filter.getIds() != null
            && filter.getIds().stream().anyMatch(java.util.Objects::isNull)) {
        throw new IllegalArgumentException("id list contains null");
    }

    if (filter.getMinPrice() != null
            && filter.getMaxPrice() != null
            && filter.getMinPrice().compareTo(filter.getMaxPrice()) > 0) {
        throw new IllegalArgumentException("Invalid price range");
    }
}
```

This snippet assumes placement before the Mapper call inside a service method. String normalization, status domain checks, list size caps, and tenant authorization must be added per application contract.

Separating validation cases from SQL-execution cases clarifies whether the expectation is a rejected request or a valid generated statement. Do not pass every invalid input down to the Mapper and count any thrown exception as a passing test.

## 8. Inspecting BoundSql for Each Shape

You can obtain the generated SQL from a `MappedStatement` without executing the query:

```java
java.util.Map<String, Object> parameters = new java.util.HashMap<>();
parameters.put("tenantId", 7L);
parameters.put("filter", filter);

org.apache.ibatis.mapping.MappedStatement statement =
    configuration.getMappedStatement(
        "com.example.product.ProductMapper.searchIds"
    );

org.apache.ibatis.mapping.BoundSql boundSql =
    statement.getBoundSql(parameters);

String sql = boundSql.getSql();
int mappingCount = boundSql.getParameterMappings().size();
```

The example assumes `configuration` is loaded with the Mapper and `filter` is the test-case input. The Map uses keys matching `@Param` on the interface.

### 8.1. What Can Be Verified

With `filter = null`:

```text
Tenant condition present.
No status, SKU/name group, IN, or price bounds.
One parameter mapping for tenant.
```

With all branches populated and `ids` having two elements:

```text
tenant: 1
status: 1
sku: 1
namePattern: 1
ids: 2
minPrice: 1
maxPrice: 1
Total: 8 parameter mappings.
```

This count applies to this lesson's specific statement. If the SQL structure changes, expectations must be updated per the new contract.

### 8.2. Structural Comparisons Should Avoid Over-Reliance on Whitespace

A normalization helper for small checks can be:

```java
String normalized = boundSql.getSql()
    .replaceAll("\\s+", " ")
    .trim()
    .toUpperCase(java.util.Locale.ROOT);

assertFalse(normalized.contains("WHERE AND"));
assertFalse(normalized.contains("AND ()"));
assertFalse(normalized.contains("IN ()"));
```

These are diagnostic signals for known patterns, not an SQL parser or general proof that the statement is valid. Missing parentheses, wrong scope conditions, or undeclared aliases may slip past substring checks.

Verbatim full-SQL string comparison is also brittle due to insignificant formatting. If snapshots are used, understand which structural contracts the snapshot protects rather than just storing whitespace.

### 8.3. Matching Placeholder Count Does Not Prove Values Are Right

Two strings can be bound backward to SKU and `namePattern` while total placeholder count stays identical. A test that only counts parameters will not catch it.

With `<foreach>`, MyBatis also creates additional parameters for loop variables. When inspecting value resolution closely, do not assume every name in `ParameterMapping` is a direct property on the input Map; inspect `BoundSql`'s additional parameters per MyBatis's mechanism.

A straightforward way to verify the full binding path is running through the real Mapper with data that distinguishes values. Do not build a custom copy of the binding algorithm just to test a simple `IN` query.

## 9. Matrix Data Testing with JUnit

The snippets below provide guidance for writing test cases in an application. They assume Mapper, fixtures, and JUnit Jupiter are already configured, rather than forming a standalone runnable test file via simple copy-paste.

A filter builder helper:

```java
private static ProductFilter criteria(
    String status,
    String sku,
    String namePattern,
    java.util.List<Long> ids,
    String minPrice,
    String maxPrice
) {
    ProductFilter filter = new ProductFilter();
    filter.setStatus(status);
    filter.setSku(sku);
    filter.setNamePattern(namePattern);
    filter.setIds(ids);
    filter.setMinPrice(
        minPrice == null ? null : new java.math.BigDecimal(minPrice)
    );
    filter.setMaxPrice(
        maxPrice == null ? null : new java.math.BigDecimal(maxPrice)
    );
    return filter;
}
```

A named case suite expressing what each case protects:

```java
static java.util.stream.Stream<org.junit.jupiter.params.provider.Arguments>
searchCases() {
    return java.util.stream.Stream.of(
        org.junit.jupiter.params.provider.Arguments.of(
            "no filter",
            null,
            java.util.List.of(10L, 20L, 30L)
        ),
        org.junit.jupiter.params.provider.Arguments.of(
            "status only",
            criteria("ACTIVE", null, null, null, null, null),
            java.util.List.of(10L, 30L)
        ),
        org.junit.jupiter.params.provider.Arguments.of(
            "SKU only in OR group",
            criteria(null, "MS-001", null, null, null, null),
            java.util.List.of(20L)
        ),
        org.junit.jupiter.params.provider.Arguments.of(
            "name only in OR group",
            criteria(null, null, "Alpha%", null, null, null),
            java.util.List.of(10L, 30L)
        ),
        org.junit.jupiter.params.provider.Arguments.of(
            "SKU or name stays within tenant",
            criteria(null, "MS-001", "Alpha%", null, null, null),
            java.util.List.of(10L, 20L, 30L)
        ),
        org.junit.jupiter.params.provider.Arguments.of(
            "empty ids means nothing selected",
            criteria(null, null, null, java.util.List.of(), null, null),
            java.util.List.of()
        ),
        org.junit.jupiter.params.provider.Arguments.of(
            "single id",
            criteria(null, null, null, java.util.List.of(20L), null, null),
            java.util.List.of(20L)
        ),
        org.junit.jupiter.params.provider.Arguments.of(
            "multiple ids, ordered by ORDER BY",
            criteria(null, null, null, java.util.List.of(20L, 10L), null, null),
            java.util.List.of(10L, 20L)
        ),
        org.junit.jupiter.params.provider.Arguments.of(
            "zero price and inclusive upper bound",
            criteria(null, null, null, null, "0", "100"),
            java.util.List.of(10L, 30L)
        ),
        org.junit.jupiter.params.provider.Arguments.of(
            "all condition groups participate together",
            criteria("ACTIVE", "MS-001", "Alpha%",
                     java.util.List.of(30L, 10L), "0", "100"),
            java.util.List.of(10L, 30L)
        )
    );
}
```

Test method:

```java
@org.junit.jupiter.params.ParameterizedTest(name = "{0}")
@org.junit.jupiter.params.provider.MethodSource("searchCases")
void returnsExpectedIds(
    String caseName,
    ProductFilter filter,
    java.util.List<Long> expected
) {
    java.util.List<Long> actual = mapper.searchIds(7L, filter);
    org.junit.jupiter.api.Assertions.assertEquals(expected, actual);
}
```

The `mapper` field must be a real Mapper within the test's `SqlSession` lifecycle or Spring context. Fixtures must be in a controlled state, independent of previous test outcomes.

The cases above are an illustrative starting set. Add lower-bound-only, upper-bound-only, equal-bounds range, empty `ids` while all other filters are populated, and application-specific validation cases.

Do not check only list size: two sets with different IDs can have the same element count. Comparing exact IDs and published order catches logic or scope bugs much more reliably.

## 10. Checking Missing and Extra Components in Dynamic UPDATE

An update statement might use:

```xml
<set>
    <if test="patch.email != null">
        email = #{patch.email},
    </if>
    <if test="patch.displayName != null">
        display_name = #{patch.displayName},
    </if>
    <if test="patch.enabled != null">
        enabled = #{patch.enabled},
    </if>
</set>
```

Examples in this section assume a matching Mapper, JavaBean, and table; they illustrate structural combinations to test rather than extending the product Mapper above directly.

With three assignments, useful boundaries include:

| Combination | What to Protect |
| --- | --- |
| First field only | No trailing comma before `WHERE` |
| Middle field only | Does not depend on the first branch producing content |
| Last field only | Does not lose the `SET` prefix |
| Two non-adjacent fields | Separator exists between assignments |
| All fields | Right assignment count and parameters |
| No fields | Blocked or Mapper not called per policy |
| `enabled` false | Branch still participates when null means omitted |

`<set>` handles list structure, yet does not invent a fallback assignment when all branches are absent. If `updated_at = CURRENT_TIMESTAMP` or a version increment is always present, an empty patch can still produce valid SQL and still perform a write. Verify business behavior, not just syntax.

After `UPDATE`, re-read both modified fields and fields that should remain untouched. A test checking only affected row count will miss unselected columns being overwritten accidentally.

## 11. Dynamic INSERT Must Cross-Check Two Lists

An `INSERT` where both column list and value list vary:

```xml
INSERT INTO example_profile
<trim prefix="(" suffix=")" suffixOverrides=",">
    <if test="name != null">display_name,</if>
    <if test="email != null">email,</if>
</trim>
VALUES
<trim prefix="(" suffix=")" suffixOverrides=",">
    <if test="name != null">#{name},</if>
    <if test="email != null">#{email},</if>
</trim>
```

This example describes structure only, assuming an appropriate table and input. Ensure at least one valid field exists or handle default insertion per dialect; do not treat empty column and value lists as automatically valid.

Things to verify:

1. Both sides use the exact same presence rule.
2. Column count equals value-expression count.
3. Column–value pairing order is consistent.
4. Commas and parentheses are valid for every supported combination.
5. Omitted columns use defaults or are rejected as required by the schema.

Two string columns swapped by mistake can still insert without error. Use distinct values and re-read each field to catch swaps rather than just checking that one row was affected.

## 12. Checking Branches That Generate JOIN, ORDER BY, and Pagination

Dynamic SQL is not confined to `WHERE` or `SET`.

### 12.1. JOIN and Aliases Must Appear Together with Using Conditions

If one branch drops a `JOIN` to alias `c` while another branch still emits `c.name = ?`, the SQL lacks that table source. The matrix must include combinations where conditions using the alias toggle independently of the join fragment.

A more maintainable design often groups dependent components together or keeps the join static when appropriate, rather than letting multiple independent flags produce invalid combinations.

### 12.2. ORDER BY Must Be a Single Valid Clause

Multiple independent sort branches can produce two `ORDER BY` keywords or stray commas. When only one sort mode may be active, `choose` or a validated selection usually expresses it better.

Do not pass raw user strings into `${sort}` just to reduce branch count. Allowed sort options must map to controlled SQL structures.

### 12.3. Valid Pagination Syntax Is Not Enough

Verify both limit placement and count queries. If a query has a one-to-many join, adding an outer `LIMIT` can truncate child collections or return fewer parent entities than `pageSize` even though the statement is completely valid.

Pagination tests need parents with multiple children, parents with zero children, and records straddling page boundaries; a fixture with one child per parent hides pagination-unit bugs.

## 13. Avoiding Tests That Give False Coverage While Missing the Contract

| Testing Approach | What Is Easily Missed |
| --- | --- |
| Loading XML only | Errors occurring only when runtime branches participate |
| Populating all filters at once | Missing first/last branch causing stray prefixes or separators |
| Checking only no-exception | Valid SQL that drops tenant scope or filters wrong |
| Counting placeholders only | Right count of parameters bound in the wrong positions |
| Checking result size only | Right count but wrong IDs or mixed tenants |
| Using data where every row differs completely | Fails to expose misidentification or duplicate child descriptions |
| Using only `true` and positive numbers | Misses `false`, `0`, and range boundaries |
| Mocking Mapper with canned data | Bypasses dynamic SQL and JDBC entirely |
| Comparing every whitespace character in SQL | Fragile to formatting without protecting semantics |
| Copying SQL to another file to test | Test copy may diverge from the statement the app runs |

Test the real Mapper source and pick data that separates right behavior from wrong behavior. A case whose data causes every branch to return the same result set does not prove the condition was added properly.

## 14. Test Environment and Lifecycle

Integration tests must clearly establish:

- Which schema and migrations are active.
- Database, driver, and dialect matching the environment being verified.
- MyBatis configuration, Mappers, and any interceptors that may rewrite SQL.
- How fixtures are prepared/reset and each case's transaction scope.
- Caching/session state that might prevent a call from re-executing SQL as expected.

Do not assume results from a substitute database prove every syntax detail and parameter type in production. Nor should you disable caching randomly as a workaround for a wrong XML condition; understand which execution a test case is observing.

With batch writes, the immediate return value after queuing a batch call is not the final completion result of each statement. Inspect results at flush time and after appropriate commit/rollback. Different branch combinations can yield different SQL shapes, so one mapped statement does not necessarily map to a single batch group.

## 15. Repeatable Workflow When Adding or Editing a Branch

A repeatable process:

1. Write down the exact meaning of `null`, empty, and populated inputs.
2. Identify every component the branch adds or removes: alias, operator, group, placeholder, list.
3. Find other branches depending on the same component or scope.
4. Pick cases with only the new branch, without the new branch, and risky interactions.
5. Inspect SQL/`BoundSql` when needed to diagnose structure.
6. Verify actual returned/stored data and invariants that must always hold.
7. Update the test matrix so maintainers know which contract is protected.

When editing a shared fragment, inspect every statement including it in other contexts. A fragment starting with `AND` that fits inside an existing `WHERE` may not fit when included in another group or clause.

You do not have to re-run every expensive test when a change affects only a clear local scope, but you must cover actual dependencies and new boundary cases introduced by the change.

## 16. Practice Exercises

### Exercise 1: Building a Four-State Matrix

A search group filters by email or name. Write the four present/absent combinations, expected SQL, and data distinguishing `OR` from `AND`. Add an account in another tenant with a matching name to verify parentheses.

### Exercise 2: Empty Lists

Design two different APIs: optional ID filter and fetching selected IDs. Show how the same empty list requires two different behaviors and write test cases protecting each contract.

### Exercise 3: Three-Field UPDATE

Given email, name, and enabled, choose a case set catching trailing commas, empty `SET`, and `false` skipping its branch. Re-read both modified fields and fields that must remain unchanged.

### Exercise 4: Right Placeholder Count, Wrong Data

An `INSERT` has two string columns that were bound with swapped values. Explain why placeholder-count checks and affected-row checks can both pass, then propose a re-read assertion that catches the bug.

### Exercise 5: Reducing Combinations Deliberately

A query has eight independent filters and a three-field `OR` group. Categorize states, choose boundaries and interactions to test directly, and explain why testing each branch in isolation is insufficient.

## 17. Summary

Each branch combination forms an SQL contract that must preserve structure, parameters, and semantics. Test the zero-branch state, single branches, boundaries, and interactions capable of omitting or duplicating components.

`BoundSql` helps observe statement shapes; testing through the Mapper with discriminating data confirms actual results. Keep mandatory conditions, null/empty policies, and query units clear to avoid statements that are syntactically valid yet violate requirements.
