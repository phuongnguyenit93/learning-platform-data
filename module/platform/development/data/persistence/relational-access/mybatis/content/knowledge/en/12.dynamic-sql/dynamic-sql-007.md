# Iterating Collections with foreach

In MyBatis, a Mapper parameter can hold multiple values: a list of IDs to look up, a set of allowed statuses, or rows to insert. The `<foreach>` element builds a repeated SQL fragment from those elements while mapping each value to a JDBC parameter.

For example, a list of three IDs can generate:

```sql
WHERE id IN (?, ?, ?)
```

`<foreach>` generates SQL statement structure during dynamic SQL processing. It does not invoke the Mapper once per element, nor does it turn the operation into a JDBC batch.

In the **Dynamic SQL** chapter of the **MYBATIS** module, using `<foreach>` properly helps write SQL for set-based data deliberately, keeps parameter binding consistent, and handles cases such as empty collections, `null` elements, or oversized lists.

## 1. Basic Example: Finding by a List of IDs

### Mapper Method

```java
public interface ProductMapper {
    List<Product> findByIds(@Param("ids") List<Long> ids);
}
```

`@Param("ids")` provides a clear name for XML to reference. The first example assumes the list has already been validated as non-empty and free of `null` elements.

### Mapper XML

```xml
<select id="findByIds"
        resultType="com.example.product.Product">
    SELECT id, name, price
    FROM products
    WHERE id IN
    <foreach collection="ids"
             item="productId"
             open="("
             separator=","
             close=")">
        #{productId}
    </foreach>
    ORDER BY id
</select>
```

With:

```java
List<Long> ids = List.of(12L, 25L, 40L);
List<Product> products = mapper.findByIds(ids);
```

The generated SQL takes the form:

```sql
SELECT id, name, price
FROM products
WHERE id IN (?, ?, ?)
ORDER BY id
```

The values bound in iteration order are `12`, `25`, `40`.

Using the same name `productId` inside the body does not cause all three placeholders to receive the last value. MyBatis maintains a mapping per iteration so each corresponding element binds accurately.

There is no need to concatenate `"12,25,40"` as a string in Java and inject it into SQL.

## 2. Attribute Meanings

| Attribute | Role |
| --- | --- |
| `collection` | Expression identifying the collection, array, or Map to iterate over. |
| `item` | Variable name representing the current element; for a Map, the entry value. |
| `index` | Variable name representing the index or key; meaning depends on data type. |
| `open` | Text placed before the repeated part when the loop produces output. |
| `close` | Text placed after the repeated part. |
| `separator` | Text separating each generated body iteration. |
| `nullable` | In supported versions, lets you specify handling when the `collection` expression evaluates to `null`. |

In the `IN` example:

```xml
open="("
separator=","
close=")"
```

creates the structure:

```text
( element-1 , element-2 , element-3 )
```

Commas appear only between elements, with no need to strip a trailing comma manually.

### Do Not Write the Separator Twice

The following can produce an extra comma:

```xml
<foreach collection="ids" item="id" separator=",">
    #{id},
</foreach>
```

A comma is already inside the body and is also added by `separator`. Let one place manage it:

```xml
<foreach collection="ids"
         item="id"
         open="("
         separator=","
         close=")">
    #{id}
</foreach>
```

For Boolean expressions, the separator can also be ` OR ` or ` AND `. In that case, spaces keep SQL tokens cleanly separated.

## 3. What Name Does collection Reference?

The name in `collection` must match how the parameter is placed into the MyBatis context.

### 3.1. A Single Named Parameter

```java
List<Product> findByIds(@Param("ids") List<Long> ids);
```

```xml
<foreach collection="ids" item="id" ...>
    #{id}
</foreach>
```

In abbreviated snippets containing `...`, replace them with actual attributes and body content when putting them into a mapper.

### 3.2. Multiple Parameters

```java
List<Product> findForShop(
    @Param("shopId") long shopId,
    @Param("ids") List<Long> ids
);
```

```xml
SELECT id, name, price
FROM products
WHERE shop_id = #{shopId}
  AND id IN
<foreach collection="ids"
         item="id"
         open="("
         separator=","
         close=")">
    #{id}
</foreach>
```

`ids` is the name from `@Param`, not an SQL table or column name.

### 3.3. Collection Inside a Search Object

```java
List<Product> search(
    @Param("query") ProductSearch query
);
```

If `ProductSearch` has a `categoryIds` property:

```xml
<foreach collection="query.categoryIds"
         item="categoryId"
         open="("
         separator=","
         close=")">
    #{categoryId}
</foreach>
```

The path `query.categoryIds` is evaluated on the Java object. If `query` can be `null`, guard it before accessing child properties.

### 3.4. Parameter Without @Param

For certain single-parameter types, MyBatis has conventional names such as `list`, `collection`, or `array`. Do not assume every collection is named `list`, or that Java source variable names always work in XML.

Using `@Param` for collections makes mappers stable and readable, especially when another parameter is added to the method later.

If you encounter a "parameter not found" error, check the name in `collection` against the actual parameter structure before editing the SQL.

## 4. item and index by Data Type

### List, Set, Iterable, and Array

For element-based iteration, `item` is the current element and `index` is typically the 0-based iteration index.

```xml
<foreach collection="ids"
         item="id"
         index="position"
         open="("
         separator=","
         close=")">
    #{id}
</foreach>
```

`position` is the element's index during iteration. It is not a database primary key.

If you only need the ID value, omit `index`.

MyBatis can iterate over input types such as `Iterable`, Map, and array. The order in which placeholders are generated depends on the object's iteration order:

- List preserves list element order.
- Array preserves index order.
- Set does not carry the same ordering guarantee across all implementations.
- For Map, order depends on the Map implementation.

Do not let business semantics depend on the iteration order of an unordered collection.

### Map: index Is Key, item Is Value

Suppose we need to look up inventory by per-product minimum thresholds:

```java
List<StockRow> findByMinimums(
    @Param("minimums") Map<Long, Integer> minimums
);
```

Where:

```text
key 12 -> threshold 5
key 25 -> threshold 10
```

With a non-empty Map:

```xml
<select id="findByMinimums"
        resultType="com.example.stock.StockRow">
    SELECT product_id AS productId, quantity
    FROM stock
    WHERE
    <foreach collection="minimums"
             index="productId"
             item="minimumQuantity"
             open="("
             separator=" OR "
             close=")">
        (
            product_id = #{productId}
            AND quantity >= #{minimumQuantity}
        )
    </foreach>
</select>
```

The SQL takes the form:

```sql
WHERE (
    (product_id = ? AND quantity >= ?)
    OR
    (product_id = ? AND quantity >= ?)
)
```

Here, the Map key is also bound as a value. It is not turned into an SQL column name.

An empty or `null` Map must be handled per contract before running the statement, just like a List. Do not assume a Map with `Long` keys always has at least one entry.

## 5. Iterating Over a List of Objects

Elements do not have to be single scalar values. They can be JavaBeans with multiple properties.

Suppose each order key consists of a shop ID and an order number:

```java
public class OrderKey {
    private Long shopId;
    private String orderNumber;

    // Getters and setters.
}
```

Mapper:

```java
List<OrderRow> findByKeys(
    @Param("keys") List<OrderKey> keys
);
```

With a validated list:

```xml
<select id="findByKeys"
        resultType="com.example.order.OrderRow">
    SELECT id,
           shop_id AS shopId,
           order_number AS orderNumber
    FROM orders
    WHERE
    <foreach collection="keys"
             item="key"
             open="("
             separator=" OR "
             close=")">
        (
            shop_id = #{key.shopId}
            AND order_number = #{key.orderNumber}
        )
    </foreach>
</select>
```

Each iteration produces a parenthesized condition pair. Parentheses preserve the relationship between elements, especially when combined with mandatory outer conditions.

Some databases support tuple syntax such as `(shop_id, order_number) IN ((?, ?), (?, ?))`. If using that syntax, check the dialect and execution plan on the actual database.

Avoid giving `item` the same name as an outer parameter if it makes data hard to distinguish in the mapper. Names like `key`, `row`, or `categoryId` usually convey intent better.

## 6. Empty Collections Are a Business Decision

This is the most critical case when using `<foreach>`.

With:

```xml
WHERE id IN
<foreach collection="ids"
         item="id"
         open="("
         separator=","
         close=")">
    #{id}
</foreach>
```

if the collection has no elements, the loop produces neither `open`, `close`, nor body. The SQL written outside remains:

```sql
WHERE id IN
```

This is not a valid SQL statement.

### 6.1. The List Is an Optional Filter

If the convention is that `ids=null` or empty means no ID filter is applied:

```xml
<where>
    shop_id = #{shopId}

    <if test="ids != null and !ids.isEmpty()">
        AND id IN
        <foreach collection="ids"
                 item="id"
                 open="("
                 separator=","
                 close=")">
            #{id}
        </foreach>
    </if>
</where>
```

When the list is empty, the query still filters by `shopId`.

Only use this if a broader query matches the requirement. Adding an `<if>` solely to prevent a syntax error can inadvertently alter the data scope.

### 6.2. The List Defines the Exact Set to Fetch

If `findByIds(emptyList)` must return an empty list, you can skip calling the Mapper:

```java
public List<Product> findProducts(List<Long> ids) {
    if (ids == null) {
        throw new IllegalArgumentException("ids must not be null");
    }

    if (ids.isEmpty()) {
        return List.of();
    }

    return productMapper.findByIds(ids);
}
```

The example separates `null` as invalid input from an empty list as a request for zero IDs. A different contract can be chosen, as long as it is consistent.

If you want the statement itself to express an empty result:

```xml
<select id="findByIds"
        resultType="com.example.product.Product">
    SELECT id, name, price
    FROM products
    <where>
        <choose>
            <when test="ids != null and !ids.isEmpty()">
                AND id IN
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
    </where>
    ORDER BY id
</select>
```

In this design, both `null` and empty yield zero rows. If the contract treats `null` as an error, Java validation is still needed.

### 6.3. nullable Does Not Define Empty-Set Semantics

In MyBatis versions that support it, you may encounter:

```xml
<foreach collection="ids"
         item="id"
         nullable="true"
         open="("
         separator=","
         close=")">
    #{id}
</foreach>
```

`nullable="true"` allows the loop to be skipped when the `collection` expression evaluates to `null`, rather than throwing an error for that case. The global setting `nullableOnForEach` also relates to this option when supported by the version in use.

That configuration does not automatically:

- Remove `id IN` written outside the loop.
- Generate `1 = 0`.
- Decide whether to drop the filter or return empty results.
- Filter out `null` elements inside the collection.
- Protect update or delete queries from overly broad scope.

Check version support and keep business rules explicit using validation or appropriate SQL branches.

## 7. Filtering Elements Inside foreach Needs Careful Consideration

You can place `<if>` inside the loop:

```xml
<foreach collection="ids"
         item="id"
         open="("
         separator=","
         close=")">
    <if test="id != null">
        #{id}
    </if>
</foreach>
```

MyBatis manages separators based on generated body content, so you do not have to calculate the last item manually to avoid trailing commas.

However, a non-empty list where every element is filtered out can still leave empty parentheses, such as `()`. Thus, checking that the collection is non-empty before the loop is not enough if the body discards all elements.

It is usually better to prepare a valid collection in Java before calling the Mapper:

1. Define whether `null` elements are accepted.
2. If stripping them is allowed, build a sanitized list.
3. Re-evaluate the case where the sanitized list becomes empty.
4. Call the statement with a dataset that has a clear contract.

Do not silently drop invalid rows in a business operation that is supposed to process the entire input set.

## 8. Inserting Multiple Rows with foreach

`<foreach>` can also generate value tuples in an `INSERT` statement.

Suppose `NewProduct` has properties `sku`, `name`, `price`:

```java
int insertMany(@Param("rows") List<NewProduct> rows);
```

```xml
<insert id="insertMany">
    INSERT INTO products (sku, name, price)
    VALUES
    <foreach collection="rows"
             item="row"
             separator=",">
        (
            #{row.sku},
            #{row.name},
            #{row.price}
        )
    </foreach>
</insert>
```

With two elements, the SQL looks like:

```sql
INSERT INTO products (sku, name, price)
VALUES (?, ?, ?),
       (?, ?, ?)
```

This is a single SQL statement containing multiple value rows. Syntax, size limits, and generated-key return behavior must be verified against the database, JDBC driver, and MyBatis configuration in use.

The method must not be called with an empty `rows` list because the `INSERT ... VALUES` outside the loop would have no values following it. The service can return 0 or reject the input, depending on the contract.

### foreach Is Not Equivalent to ExecutorType.BATCH

| Approach | Characteristics |
| --- | --- |
| One `INSERT ... VALUES` with `foreach` | Generates one statement containing multiple value tuples. |
| Calling statements repeatedly with batch executor | Groups JDBC operations via the executor and driver batch mechanism. |
| Looping in Java with a simple executor | Can execute separately multiple times, depending on configuration and invocation. |

Do not write:

```xml
<foreach collection="rows" item="row" separator=";">
    UPDATE products
    SET price = #{row.price}
    WHERE id = #{row.id}
</foreach>
```

and assume it is a batch. It builds text containing multiple statements separated by semicolons. Execution depends on driver and configuration multi-statement support and does not share the same contract as JDBC batching.

Choosing a multi-row write strategy should be based on data volume, dialect, generated-key retrieval, transaction needs, and error handling.

## 9. Binding Values with #{...}

Recommended approach:

```xml
<foreach collection="ids"
         item="id"
         open="("
         separator=","
         close=")">
    #{id}
</foreach>
```

Each value is bound via JDBC.

Approach to avoid with untrusted data:

```xml
<foreach collection="ids"
         item="id"
         open="("
         separator=","
         close=")">
    ${id}
</foreach>
```

`${id}` injects text directly into SQL, bypassing value binding and potentially creating SQL injection.

Similarly, do not accept a pre-formatted string list from a request and write:

```xml
WHERE id IN (${rawIds})
```

Parse the input into a properly typed collection, validate it, and then use `foreach` with `#{...}`.

Column names, table names, and keywords cannot be turned into SQL values merely by using placeholders. If selecting identifiers is needed, use fixed SQL branches or an application-controlled allowlist; never use an arbitrary collection from a request as a column list.

## 10. Nulls, Duplicates, and Result Ordering

### A null Element Does Not Mean IS NULL

```sql
WHERE id IN (?, ?)
```

if one placeholder is bound to `NULL`, it is not equivalent to adding `id IS NULL`. SQL follows three-valued logic when comparing against `NULL`.

If business logic needs rows where the column is `NULL`, write an explicit `IS NULL` branch deliberately.

With `NOT IN`, a `NULL` element is especially prone to making the result set differ from expectations because comparisons can become UNKNOWN. Validate or normalize the input set per contract rather than letting `NULL` slip into the list accidentally.

### Duplicate IDs Do Not Dictate Order or Return Multiplicity

```text
ids = [25, 12, 25]
```

A query `WHERE id IN (...)` does not mean "return row 25, then row 12, then row 25 again". If `id` is a unique key and the query only reads that table, each matching row still appears once.

You can deduplicate IDs before generating SQL if doing so does not alter requirements. That reduces placeholder count and statement length.

### Input Order Does Not Determine Output Order

Databases do not guarantee returning results in the order of values in `IN`. If deterministic ordering is needed, use `ORDER BY`.

If you must preserve exact input order, design for it explicitly—for instance, fetching results into a Map and reordering in Java while defining how missing and duplicate IDs are handled. Do not infer ordering simply from how MyBatis iterates a List.

## 11. Element Count Limits and SQL Size

The larger a collection is, the longer the generated SQL becomes and the more JDBC parameters are required.

If each inserted row binds three columns, a list of 1,000 rows creates around 3,000 placeholders, excluding other parameters.

Practical limits can come from:

- Maximum number of parameters per statement.
- Maximum elements allowed inside `IN`.
- SQL statement or network packet size.
- Parsing and query-planning overhead.
- Memory on the application, driver, and database sides.
- Connection and transaction hold duration.

There is no universal chunk size fitting all database engines and schemas. Measure on your actual system.

For large datasets, consider:

- Splitting input into bounded batches/chunks.
- Using JDBC batching for appropriate write patterns.
- Using temporary tables or set-passing mechanisms supported by the database.
- Putting the filter set into a joinable structure, if the contract and infrastructure permit.

When splitting a read query into multiple chunks, handle result merging, duplicates, ordering, and consistency. Do not apply independent pagination to each chunk and assume the combined results match a single global paginated query.

For multi-chunk writes, transaction boundaries decide whether chunks commit together or can partially succeed. `<foreach>` does not define that boundary.

## 12. Updates or Deletes by a Set of IDs

A delete-by-list mapper typically has the structure:

```xml
<delete id="deleteByIds">
    DELETE FROM products
    WHERE shop_id = #{shopId}
      AND id IN
    <foreach collection="ids"
             item="id"
             open="("
             separator=","
             close=")">
        #{id}
    </foreach>
</delete>
```

The contract must require `ids` to be non-empty and `shopId` valid before calling.

Do not fix the empty-set case in this operation by arbitrarily omitting the entire `AND id IN (...)`. Doing so would make the delete affect every product in the shop.

If the mapper itself needs to guard against zero IDs, use `<choose>` with an `AND 1 = 0` branch, or return 0 at the service layer per the defined contract.

Shop scope, tenant scope, or access permissions must be preserved explicitly. A client-supplied list of IDs does not prove the caller is authorized to operate on all those rows.

## 13. Verifying Mappers That Use foreach

Cases to cover:

| Input | What to Verify |
| --- | --- |
| `null` collection | Rejected, skipped, or returns empty results per contract. |
| Empty collection | Does not generate incomplete `IN` or unintended broad operation. |
| Single element | One placeholder, no trailing comma. |
| Multiple elements | Placeholder count and bound values match. |
| Contains `null` element | Handled per chosen rule. |
| Contains duplicates | Results and cost meet expectations. |
| List of objects | Each property binds from the right element. |
| Map | `index` receives key, `item` receives value. |
| Large collection | Within system limits; chunking strategy works correctly. |
| Some IDs not found | Representation of missing items is defined. |

When inspecting SQL, distinguish:

1. SQL text after `foreach` expansion.
2. Placeholder count.
3. Values and types of bound parameters.
4. Number of times the statement actually executes.
5. Results or affected row counts.

For example, three elements in `IN` typically produce three placeholders in one statement, not three `SELECT` statements. Conversely, a Java loop calling a Mapper three times still causes three executions even if each statement has only one placeholder.

Inspecting SQL shape helps catch structural bugs. Testing against a real database is still needed to confirm dialect, binding behavior, `NULL` semantics, parameter limits, and write behavior.

## 14. Consistent Usage Conventions

A mapper using `foreach` stays readable when following these conventions:

- Name collections clearly with `@Param` or JavaBean paths.
- Name `item` after the element's meaning and use `index` only when needed.
- Let `separator` manage delimiters.
- Bind data with `#{...}`.
- Define rules for `null`, empty, and `null` elements before writing SQL.
- Keep mandatory scope conditions in the query.
- Bound input sizes and choose an appropriate set-processing strategy.
- Distinguish generating multi-value SQL from JDBC batch execution.

`<foreach>` turns Java collection structures into parameterized SQL structures. Its value lies in generating clear, consistent statements; decisions regarding empty sets, access control, result ordering, and transactions still need to be designed per use case.
