# Handling Null or Empty Collections Before Building Conditions

A query by a list of IDs often takes the form `WHERE product_id IN (...)`. Yet before using `foreach` to generate what goes inside the parentheses, the application must decide what an omitted list, an empty list, and a list containing NULL elements mean.

In the **Dynamic SQL** chapter of MYBATIS, this decision belongs to the contract between Java objects, the Mapper, and the generated SQL. MyBatis binds each parameter and maps results back to objects; it does not automatically know whether an empty collection means "skip the filter", "no matching records", or "invalid input".

This lesson uses a product ID list to illustrate choosing policies, guarding conditions, and handling `IN`/`NOT IN`. Primary SQL uses PostgreSQL; notes on collections and `foreach` are presented for MyBatis XML mappers.

## 1. Three Distinct Input States

```java
List<Long> absent = null;
List<Long> empty = java.util.Collections.emptyList();
List<Long> selected = java.util.Arrays.asList(101L, 103L);
```

They can carry different meanings:

| Input | What It Can Express |
|---|---|
| `null` | Filter not passed or missing a mandatory parameter |
| Empty list | Selection requested, with zero IDs |
| List with elements | Apply condition for the selected set of values |

Additionally, there is a fourth state to handle:

```java
List<Long> containsNull = java.util.Arrays.asList(101L, null);
```

This collection is neither NULL nor empty. A guard that only checks the collection itself will not catch the NULL element inside.

Do not collapse all states upfront if business logic needs to distinguish them. For instance, converting a NULL collection into an empty list automatically can erase the distinction "the caller did not request a filter".

## 2. Choose Policy Before Writing foreach

No single rule fits every query. Decide based on intent:

| Use Case | NULL Collection | Empty Collection |
|---|---|---|
| Search with optional ID filter | Can drop filter | Can return no rows if this represents an empty selection set |
| Read selected records | Usually rejected as missing parameter | Can return empty list without querying database |
| Update selected IDs | Usually rejected | Can return 0 affected rows without running UPDATE |
| Optional exclusion list | Per contract, exclude nothing or reject | Usually no values to exclude |
| Service-computed accessible ID set | Must handle error or undetermined state properly | No permitted IDs; must not expand to all data |

This lesson uses two separate read contracts:

1. **findSelected:** the service requires an explicitly passed list; NULL is an error, empty returns empty results.
2. **searchOptionalIds:** NULL means do not filter by ID; an empty list means no records selected.

Both methods can query the same table, but must not ambiguously apply the same rule to every caller.

## 3. foreach Does Not Produce a Valid Condition When Empty

Common configuration:

```xml
AND product_id IN
<foreach collection="ids"
         item="id"
         open="(" separator="," close=")">
    #{id}
</foreach>
```

When the list has two elements, the SQL is equivalent to:

```sql
AND product_id IN (?, ?)
```

However, with an empty list, `foreach` emits no opening token, elements, or closing token as a normal list. The `AND product_id IN` outside the loop remains, leaving SQL incomplete.

Do not try to emit `IN ()` as a general solution. That syntax is not a safe way to express an empty set across all database engines; in this lesson's PostgreSQL, it is invalid.

### Putting IN Inside open Has a Different Consequence

```xml
<foreach collection="ids"
         item="id"
         open="AND product_id IN ("
         separator=","
         close=")">
    #{id}
</foreach>
```

When the collection is empty, this entire condition can disappear. The SQL may be syntactically valid yet no longer filter by ID.

If the requirement is to read the exact set of selected IDs, dropping the condition changes the meaning from an empty set to a broader scope. Where `open` is placed does not replace business policy.

## 4. Guards Must Wrap the Entire Condition

For a filter where both NULL and empty are defined as omitting the filter, you can write:

```xml
<if test="ids != null and ids.size() &gt; 0">
    AND product_id IN
    <foreach collection="ids"
             item="id"
             open="(" separator="," close=")">
        #{id}
    </foreach>
</if>
```

The guard wraps both `AND product_id IN` and the loop. Thus no stray syntax fragment is left behind when the loop produces no content.

However, this configuration is only correct if omitting the filter for both states is the intended decision. It does not fit "read selected IDs" automatically.

In OGNL, checking `ids != null` first keeps the subsequent expression from calling `size()` on a NULL collection.

Do not write:

```xml
<if test="ids">
    ...
</if>
```

assuming it checks whether a list has elements. A non-NULL collection object is not treated as "size greater than 0" just because the author expects it.

## 5. Practice Data

```sql
CREATE TABLE product (
    product_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    category_id BIGINT,
    product_name VARCHAR(150) NOT NULL,
    active BOOLEAN NOT NULL
);

INSERT INTO product (
    product_id, tenant_id, category_id, product_name, active
)
VALUES
    (101, 1, 10, 'Sổ tay', TRUE),
    (102, 1, 20, 'Bút máy', TRUE),
    (103, 1, NULL, 'Sản phẩm chưa phân loại', FALSE),
    (201, 2, 10, 'Sổ tenant khác', TRUE);
```

The tenant condition is kept independent of the ID list. An ID appearing in input does not prove that record belongs to the scope the caller is permitted to read or modify.

`category_id` allows NULL to further illustrate the difference between a NULL element in a list and the SQL `IS NULL` condition.

## 6. JavaBean and Mapper Interface

### 6.1. ProductView

```java
package example.products;

public class ProductView {
    private Long id;
    private Long categoryId;
    private String name;
    private Boolean active;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public Long getCategoryId() {
        return categoryId;
    }

    public void setCategoryId(Long categoryId) {
        this.categoryId = categoryId;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public Boolean getActive() {
        return active;
    }

    public void setActive(Boolean active) {
        this.active = active;
    }
}
```

### 6.2. ProductMapper

```java
package example.products;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    List<ProductView> findSelected(
        @Param("tenantId") Long tenantId,
        @Param("ids") List<Long> ids
    );

    List<ProductView> searchOptionalIds(
        @Param("tenantId") Long tenantId,
        @Param("ids") List<Long> ids
    );

    int disableSelected(
        @Param("tenantId") Long tenantId,
        @Param("ids") List<Long> ids
    );
}
```

Using `@Param("ids")` makes the collection name explicit. If the parameter name changes, both the guard expression and `collection="..."` must be updated.

Naming conventions like `list` or `collection` in certain signatures do not substitute for understanding the actual name used by the mapper. A wrong name is not a valid empty list to ignore casually.

## 7. Mapping a Selected ID Set: No Elements Means No Rows

The lesson's XML declarations are placed inside:

```xml
<mapper namespace="example.products.ProductMapper">
    <!-- ResultMap and statements go here. -->
</mapper>
```

Result declaration:

```xml
<resultMap id="productViewMap"
           type="example.products.ProductView"
           autoMapping="false">
    <id property="id" column="product_id"/>
    <result property="categoryId" column="category_id"/>
    <result property="name" column="product_name"/>
    <result property="active" column="active"/>
</resultMap>
```

Statement:

```xml
<select id="findSelected" resultMap="productViewMap">
    SELECT product_id, category_id, product_name, active
    FROM product
    WHERE tenant_id = #{tenantId}
    <choose>
        <when test="ids != null and ids.size() &gt; 0">
            AND product_id IN
            <foreach collection="ids"
                     item="id"
                     open="(" separator="," close=")">
                #{id}
            </foreach>
        </when>
        <otherwise>
            AND 1 = 0
        </otherwise>
    </choose>
    ORDER BY product_id
</select>
```

In the service, NULL is treated as invalid input and an empty collection can be returned immediately. The default branch in XML preserves the "do not widen query" property if the mapper is called directly with NULL or empty.

`AND 1 = 0` is an explicit false condition. There is no need to use a magic ID like `-1` and assume the system will never contain that ID.

Both approaches yield the same result set semantics with different costs:

| Empty-List Handling | Result | Executes SQL? |
|---|---|---|
| Service returns empty list immediately | No elements | No |
| Mapper uses `AND 1 = 0` branch | No rows | Yes, one SQL query |

The branch in the mapper does not perform service-layer validation on its own. Keep each layer's responsibilities distinct.

## 8. NULL Drops Filter, Empty Returns No Rows

For an optional search contract, you can use:

```xml
<select id="searchOptionalIds" resultMap="productViewMap">
    SELECT product_id, category_id, product_name, active
    FROM product
    WHERE tenant_id = #{tenantId}

    <if test="ids != null">
        <choose>
            <when test="ids.size() &gt; 0">
                AND product_id IN
                <foreach collection="ids"
                         item="id"
                         open="(" separator="," close=")">
                    #{id}
                </foreach>
            </when>
            <otherwise>
                AND 1 = 0
            </otherwise>
        </choose>
    </if>

    ORDER BY product_id
</select>
```

Three outcomes for tenant 1:

| ids | Added Condition | Sample Result |
|---|---|---|
| NULL | No ID filter added | `101`, `102`, `103` |
| `[]` | `AND 1 = 0` | No rows |
| `[101, 103]` | `AND product_id IN (?, ?)` | `101`, `103` |

Do not automatically convert NULL to `Collections.emptyList()` before calling this method if the two distinct meanings must be preserved. Conversely, another API may intentionally merge the two states; what matters is making the contract explicit.

The example omits pagination to focus on collection policy. In a large listing feature, limits and ordering must be added per the query contract, especially for the NULL branch where the ID filter is dropped.

## 9. Normalizing the List in the Service

For a query by selected ID set, you can define the policy:

- NULL: reject.
- Empty: return empty result.
- NULL element or invalid ID: reject.
- Duplicate IDs: deduplicate since `IN` has set semantics.

An illustrative helper:

```java
private static java.util.List<Long> normalizeSelectedIds(
        java.util.List<Long> ids) {
    if (ids == null) {
        throw new IllegalArgumentException("ID list must be explicitly provided");
    }

    java.util.List<Long> snapshot = new java.util.ArrayList<>(ids);
    for (Long id : snapshot) {
        if (id == null || id <= 0) {
            throw new IllegalArgumentException("ID must be a positive non-null number");
        }
    }

    return new java.util.ArrayList<>(
        new java.util.LinkedHashSet<>(snapshot)
    );
}
```

The positive-ID rule is a choice of this example, not a general MyBatis requirement. Apply it only if your actual ID domain enforces that rule.

Making a snapshot copy also prevents the caller from mutating the same list while the mapper is building SQL and parameters. Never share a concurrently mutated collection with the binding process.

Deduplicating here reduces redundant placeholders and keeps encounter order in the normalized list. However, SQL still returns rows per `ORDER BY product_id`; it does not automatically preserve the `IN` list order.

## 10. Calling the Mapper After Handling an Empty Collection

The snippet below sits inside a method that already has `SqlSessionFactory sqlSessionFactory` and matching tenant data:

```java
java.util.List<Long> requestedIds =
    java.util.Arrays.asList(103L, 101L, 101L);
java.util.List<Long> ids = normalizeSelectedIds(requestedIds);

java.util.List<ProductView> result;
if (ids.isEmpty()) {
    result = java.util.Collections.emptyList();
} else {
    try (org.apache.ibatis.session.SqlSession session =
             sqlSessionFactory.openSession()) {
        ProductMapper mapper = session.getMapper(ProductMapper.class);
        result = mapper.findSelected(1L, ids);
    }
}
```

With the sample data, the result includes products `101` and `103` in SQL order. Duplicate IDs in input do not produce two copies of the same product under the `IN` condition itself.

If input contains non-existent IDs or IDs from another tenant, results may be fewer than the distinct IDs. Do not treat a row count lower than the list length as an automatic mapping error.

When the service must distinguish non-existent IDs from out-of-scope IDs, apply an appropriate business rule; never drop the tenant condition to make the result count match the input.

## 11. For UPDATE, Never Let an Empty List Widen the Scope

A mapper updating a selected set can keep the structure:

```xml
<update id="disableSelected">
    UPDATE product
    SET active = FALSE
    WHERE tenant_id = #{tenantId}
    <choose>
        <when test="ids != null and ids.size() &gt; 0">
            AND product_id IN
            <foreach collection="ids"
                     item="id"
                     open="(" separator="," close=")">
                #{id}
            </foreach>
        </when>
        <otherwise>
            AND 1 = 0
        </otherwise>
    </choose>
</update>
```

The service can reuse the same helper for the selected-set contract and return `0` immediately on an empty list. The branch in XML still prevents an empty list from turning into a tenant-wide update if called directly.

Writing only:

```xml
<if test="ids != null and ids.size() &gt; 0">
    AND product_id IN ...
</if>
```

drops the entire ID condition when the list is empty. If the UPDATE retains only the tenant condition, the scope diverges from "update selected IDs".

Validation and SQL conditions must agree. Do not treat an empty query succeeding without error as proof that the mapper preserved the right scope.

If an update is split into multiple chunks, transactions must reflect the all-or-nothing requirement of the business operation. Affected row counts also depend on actually matched rows and the environment's update-counting semantics, not simply the input list length.

## 12. foreach nullable Does Not Decide Filter Semantics

Since MyBatis 3.5.9, `foreach` has a `nullable` attribute; global settings include `nullableOnForEach`. Example:

```xml
<foreach collection="ids"
         item="id"
         nullable="true"
         open="AND product_id IN ("
         separator=","
         close=")">
    #{id}
</foreach>
```

`nullable="true"` allows skipping the loop when the `collection` expression evaluates to NULL instead of treating it as a NULL-collection error under a disallowing policy.

When the local attribute is omitted, the global setting may apply. The default of `nullableOnForEach` is `false`; verify your actual version and application configuration before relying on this attribute.

Distinctions to keep clear:

| Mechanism | What It Solves |
|---|---|
| `nullable` | How `foreach` handles a collection expression evaluating to NULL |
| `size`/`isEmpty` check | Whether there are elements to iterate |
| `choose`/`if` or service handling | Whether filter should be dropped, return empty set, or be rejected |
| Per-element check | Whether values inside the list are valid |

`nullable` does not add `AND 1 = 0`, create a business empty set, or validate elements. Nor does it fix a wrong parameter name or nested property access errors in the `collection` expression.

If `AND product_id IN` sits outside `foreach`, allowing a NULL loop to be skipped can still leave incomplete SQL. If the whole condition sits inside `open`, skipping the loop can make the condition vanish. Choose the policy first, then pick the structure.

## 13. NULL Elements and Three-Valued SQL Logic

Suppose a category list is:

```text
[10, NULL]
```

It is not equivalent to:

```sql
category_id = 10 OR category_id IS NULL
```

The SQL:

```sql
category_id IN (10, NULL)
```

does not treat NULL as a value matching NULL via equality. A row with `category_id IS NULL` is not selected just because the list contains a NULL element.

If business logic needs "category in set or uncategorized", model it with two explicit inputs:

```text
categoryIds = [10]
includeUncategorized = true
```

Then build a parenthesized condition group when needed. When `categoryIds` is empty, the `IS NULL` branch can still be valid if the flag is enabled; that is a policy table to decide separately rather than copying the `productIds` guard mechanically.

For the example's mandatory non-NULL IDs, rejecting NULL elements in the service keeps the contract simpler than letting the driver bind a NULL value and relying on SQL evaluation.

## 14. NOT IN Needs Its Own Policy for Empty Sets and NULL

With an exclusion condition:

```sql
product_id NOT IN (101, NULL)
```

IDs other than 101 will not necessarily all be selected. The comparison against NULL can make the expression UNKNOWN; `WHERE` keeps only rows evaluating to TRUE. Results can differ drastically from ordinary list-exclusion intuition.

Do not reuse an unvalidated list blindly across `IN` and `NOT IN`.

If the contract is "exclude the passed IDs", then:

- An empty exclusion list usually means exclude no records by that list.
- A NULL exclusion list must be defined as no exclusion requested or an error.
- NULL elements must be rejected or translated into an explicit SQL policy.

For nullable columns, even a `NOT IN` containing only non-NULL values will not automatically select rows where the column is NULL. If you want to keep them, an expression like `... OR category_id IS NULL` properly grouped with global conditions is required.

Do not replace an empty `NOT IN` with the false condition of an empty `IN`. The two operations have different set semantics:

```text
x in empty set     → no matching elements
x not in empty set → do not exclude x because of that set
```

SQL NULL states must still be considered separately alongside those set semantics.

## 15. Collections in DTOs, Arrays, and Maps

When a mapper receives:

```java
search(@Param("filter") SearchFilter filter)
```

and the list is at `filter.ids`, the guard must also protect the enclosing object if it is allowed to be NULL:

```xml
<when test="filter != null and filter.ids != null and filter.ids.size() &gt; 0">
    ...
</when>
```

A guard on `ids` does not protect a different path. Placeholders and `collection` must also use the matching path.

Different Java structures have appropriate checks:

| Data | Example Pre-Loop Check |
|---|---|
| `List` or `Set` | Non-NULL and `size() > 0` or not `isEmpty()` |
| Array | Non-NULL and `length > 0` |
| Map | Non-NULL and not `isEmpty()`, while clarifying whether keys or values are iterated |

Do not pass a string `"101,103"` in place of `List<Long>` and expect `foreach` to split it. Binding a string into a single `IN` placeholder does not create two integer parameters either.

Parse and validate input data into the right Java type. Never inject raw lists into SQL with `${...}` to bypass the collection model.

## 16. Large Lists and Chunking Must Not Alter Empty Policy

Lists with thousands of IDs can hit parameter-count limits, SQL size limits, or query-plan costs depending on the database engine and driver. After handling NULL, empty, elements, and deduplication, an API limit or an appropriate loading strategy may be needed.

If splitting into multiple groups within one expression:

```text
IN group 1 OR IN group 2
```

parentheses are required so common conditions still apply across all groups.

For exclusion, the corresponding combination is:

```text
NOT IN group 1 AND NOT IN group 2
```

when elements are non-NULL and the contract permits. Using `OR` like `IN` alters exclusion semantics.

If splitting into multiple queries, merging must preserve uniqueness, ordering, and global pagination. Running `LIMIT` separately on each chunk and concatenating results does not automatically produce a valid page across the whole set.

Some databases offer ways to pass value sets via arrays, temporary tables, or other mechanisms. Whichever approach is chosen, NULL and empty sets still require explicit policy; parameter-passing technology does not replace input semantics.

## 17. Behavior Observation Matrix

With tenant 1 and the lesson's mappers:

| Input | findSelected via Service | searchOptionalIds per Contract |
|---|---|---|
| NULL | Reports missing list | Drops ID filter |
| `[]` | Returns empty list immediately | SQL has false condition, no rows |
| `[101]` | Product 101 | Product 101 |
| `[101, 103]` | Both matching products | Both matching products |
| `[101, 101]` | One ID after normalization, one record | Does not duplicate rows just because `IN` has repeats |
| `[9999]` | No rows | No rows |
| `[201]` | No rows in tenant 1 | No rows in tenant 1 |
| `[101, NULL]` | Rejected per element policy | Must apply element policy defined before mapper |

When calling the `findSelected` mapper directly, NULL or empty enters the `AND 1 = 0` branch. That differs from the service rejecting NULL or skipping SQL for an empty list; know which layer you are observing.

Cross-check final SQL, placeholder counts, bound values, and result sets. An SQL statement without syntax errors that drops the ID condition can still have the wrong scope.

## 18. Practice Exercises

Using the lesson's data and mappers:

1. Run the selected-ID flow with NULL, empty, single, and multiple IDs; describe which layer handles each state.
2. Compare NULL and empty in the optional search method; explain why the two states must not be normalized identically under this contract.
3. Analyze placing `AND product_id IN` in two positions: outside `foreach` and inside `open`; identify syntax errors or scope changes when the collection is empty.
4. Observe a list with duplicate IDs and an out-of-tenant ID; compare row count against `IN` semantics and common filters.
5. Design a category filter with `includeUncategorized` instead of putting NULL into the list.
6. Analyze `NOT IN` with a NULL element and propose an explicit exclusion policy.
7. Design a selected-set update so NULL is rejected, empty modifies no data, and the mapper cannot accidentally drop the ID condition.
8. Construct a large-list case requiring chunking; show how to preserve parentheses, common conditions, and result ordering.

Proper collection handling starts with defining the meaning of NULL, empty sets, and individual elements. Once that policy is clear, the service can normalize or return early, while the mapper builds a complete condition and preserves the required data scope.
