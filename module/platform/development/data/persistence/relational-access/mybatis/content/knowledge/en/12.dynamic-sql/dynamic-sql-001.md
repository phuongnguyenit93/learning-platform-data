# The Role of OGNL in Conditional Expressions

When writing dynamic SQL with MyBatis, an application often needs to include or omit a condition based on input parameters: filtering by name only when a keyword is provided, filtering by price only when a limit is specified, or generating an `IN` clause only when an ID list has elements.

OGNL (*Object-Graph Navigation Language*) is the expression language MyBatis uses to read data from the parameter context and evaluate those conditions. OGNL helps MyBatis decide **which SQL fragments are included in the statement** before the SQL statement is sent to the database.

In the **Dynamic SQL** chapter of the **MYBATIS** module, understanding OGNL is a foundational step to writing conditional SQL deliberately and mapping Java parameters consistently. This lesson focuses on expressions in XML mappers; XML scripts used via `<script>` in annotations share this same set of concepts.

## 1. Where Does OGNL Fit in the Execution Flow?

Consider the XML mapper:

```xml
<select id="findProducts"
        resultType="com.example.product.Product">
    SELECT id, name, price
    FROM products
    <where>
        <if test="name != null and name != ''">
            AND name = #{name}
        </if>
    </where>
</select>
```

Assuming the parameter has a `name` property, MyBatis processes it in sequence:

1. Create a context based on the Mapper call parameter.
2. Use OGNL to evaluate the expression `name != null and name != ''`.
3. If the condition is true, keep the SQL fragment inside `<if>`; if false, discard that fragment.
4. `<where>` handles the `WHERE` keyword and any appropriate leading `AND` or `OR` prefix.
5. Generate the statement with `?` placeholders and parameter mappings for JDBC.
6. Bind parameter values and execute the query.

With `name = "Keyboard"`, the SQL statement takes the form:

```sql
SELECT id, name, price
FROM products
WHERE name = ?
```

With `name = null`, the condition is omitted:

```sql
SELECT id, name, price
FROM products
```

OGNL is evaluated on the Java side. The database does not receive the expression `name != null and name != ''` from the `test` attribute.

### Distinguishing OGNL Conditions from SQL Conditions

```xml
<if test="minPrice != null">
    AND price >= #{minPrice}
</if>
```

There are two different questions here:

| Component | Where Evaluated | Question Answered |
| --- | --- | --- |
| `minPrice != null` | MyBatis, based on Java parameters | Should the price filter be added? |
| `price >= ?` | Database, on each row | Does the current row satisfy the price limit? |

You cannot use table column names as if OGNL were iterating over every row of the database. Names in `test` must be meaningful within the Mapper parameter context.

## 2. Where Does OGNL Read Data From?

The root object depends on how the Mapper method parameters are declared. Therefore, before writing an expression, determine which names can be accessed.

### 2.1. A Single JavaBean Without `@Param`

```java
public interface ProductMapper {
    List<Product> findProducts(ProductSearch query);
}
```

Assuming `ProductSearch` has `getKeyword()` and `getMinPrice()`, the mapper can access the properties directly:

```xml
<if test="keyword != null and keyword.trim().length() > 0">
    AND name LIKE #{keyword}
</if>

<if test="minPrice != null">
    AND price >= #{minPrice}
</if>
```

The Java parameter variable name `query` in the method signature does not automatically become a mandatory prefix in XML. With a single JavaBean as the root parameter, paths normally start from the properties of the JavaBean.

The example above only illustrates property access; `LIKE #{keyword}` does not automatically add `%` wildcards.

### 2.2. Naming Parameters with `@Param`

To make names in the mapper explicit, you can declare:

```java
public interface ProductMapper {
    List<Product> findProducts(
        @Param("query") ProductSearch query
    );
}
```

Then expressions use the `query` prefix:

```xml
<if test="query != null and query.minPrice != null">
    AND price >= #{query.minPrice}
</if>
```

If there are multiple parameters, name each one:

```java
List<Product> findProducts(
    @Param("shopId") long shopId,
    @Param("query") ProductSearch query
);
```

```xml
SELECT id, name, price
FROM products
<where>
    shop_id = #{shopId}
    <if test="query != null and query.minPrice != null">
        AND price >= #{query.minPrice}
    </if>
</where>
```

`shopId` and `query` are the names placed into the parameter context. Do not rely on Java source variable names always being available, as that behavior depends on compile-time parameter metadata and related configuration.

### 2.3. Nested Properties

OGNL can traverse object graphs:

```xml
<if test="query != null
          and query.supplier != null
          and query.supplier.countryCode != null">
    AND supplier_country = #{query.supplier.countryCode}
</if>
```

`query.supplier` and `query.supplier.countryCode` access JavaBean properties, typically through getters.

The deeper the path, the more carefully `null` values must be guarded. With expressions using `and`, subsequent conditions only need to be evaluated when preceding conditions are true. Therefore, the check order above protects child object access.

If `query` can be `null`, writing `query.supplier.countryCode != null` immediately can cause SQL generation to fail before JDBC is invoked.

### 2.4. Maps, Lists, and Context Variables

With a Map, you can read by key:

```xml
<if test="filters['status'] != null">
    AND status = #{filters.status}
</if>
```

This example assumes the Mapper has a parameter `@Param("filters") Map<String, Object> filters` and the Map is not `null`. Bracket notation is useful when you want to explicitly indicate lookup by key, especially when a key might be confused with a property on the Map object itself.

With collections, common operations are checking `null`, `isEmpty()`, or `size()`:

```xml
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
```

The example assumes the parameter is named `@Param("ids")`. Inside the `foreach` loop, the name `id` is bound to the current element.

MyBatis also provides reserved context names:

| Name | Role |
| --- | --- |
| `_parameter` | The root parameter object currently used by the MyBatis context. With multiple parameters or named parameters, this may be a structure containing the named parameters. |
| `_databaseId` | The database identifier when a configured `databaseIdProvider` supplies this value. |
| Names from `<bind>` | An additional value computed and placed into the dynamic SQL context. |
| `item`, `index` in `<foreach>` | Variables representing the element and index or key within that loop scope. |

You do not need to use `_parameter` for every expression. Short, clear paths consistent with `@Param` are usually easier to read.

## 3. Common Syntax in Conditions

OGNL supports more expressions than a typical mapper needs. For dynamic SQL, prefer small, self-explanatory expressions.

| Need | OGNL Example |
| --- | --- |
| Check for a value | `query.minPrice != null` |
| Equality comparison | `query.status == "ACTIVE"` or `query.status eq "ACTIVE"` |
| Inequality comparison | `query.status != null` or `query.status ne null` |
| Combine conditions | `query != null and query.active != null` |
| Either condition | `query.keyword != null or query.categoryId != null` |
| Negation | `!ids.isEmpty()` or `not ids.isEmpty()` |
| Numeric comparison | `query.minPrice >= 0` or `query.minPrice ge 0` |
| Method call | `query.keyword.trim().length() > 0` |
| Read nested property | `query.supplier.countryCode` |
| Access element by index | `ids[0]`, after verifying the list has elements |

This is OGNL expression syntax, not full Java syntax. In particular, OGNL has its own type-conversion rules; do not infer every outcome from how Java compares types.

### Writing Operators in XML

A valid OGNL expression must still be valid XML syntax. Characters like `<` and `&` cannot be placed arbitrarily inside attribute values.

Two common ways to write them:

```xml
<if test="query != null and query.quantity &lt; 10">
    AND quantity &lt; 10
</if>
```

```xml
<if test="query != null and query.quantity lt 10">
    AND quantity &lt; 10
</if>
```

In `test`, `lt` is an OGNL operator. In the SQL body, `&lt;` is converted to `<` by the XML parser before the SQL is sent.

Using `and` instead of `&&` usually makes mappers easier to read and avoids writing `&amp;&amp;`.

## 4. Truthiness of Conditions and Type-Conversion Pitfalls

### 4.1. State Explicitly What You Want to Check

MyBatis converts the evaluated expression result into a true/false decision. For Boolean results, it uses the Boolean value; for Number results, `0` is treated as false and non-zero numbers as true; for other results, being non-`null` is decisive.

Therefore, writing the following can be misleading:

```xml
<if test="query.keyword">
    AND name = #{query.keyword}
</if>
```

Do not use this to express "the string has content". An empty string is still a non-`null` object.

Write the condition according to the requirement:

```xml
<if test="query != null
          and query.keyword != null
          and query.keyword.trim().length() > 0">
    AND name = #{query.keyword}
</if>
```

The condition above checks that the string has positive length after trimming leading and trailing whitespace. If business logic requires normalizing whitespace before using the value, normalize the parameter or create the appropriate value using `<bind>`; checking with `trim()` does not itself alter the content passed in `#{query.keyword}`.

### 4.2. Numeric Value 0 Can Be a Valid Filter

```xml
<if test="query.minPrice">
    AND price >= #{query.minPrice}
</if>
```

If the minimum price is 0, the condition above may omit the SQL fragment because numeric 0 is treated as false.

The right expression for an optional filter is:

```xml
<if test="query != null and query.minPrice != null">
    AND price >= #{query.minPrice}
</if>
```

Whether negative prices are accepted is an input validation rule. Do not rely on a condition being skipped to silently handle an invalid input value.

### 4.3. Boolean `false` Differs from Having No Filter

Suppose `active` has type `Boolean`:

| Value | Example Meaning |
| --- | --- |
| `null` | Do not filter by active status. |
| `true` | Fetch only active products. |
| `false` | Fetch only inactive products. |

If you write:

```xml
<if test="query.active">
    AND active = #{query.active}
</if>
```

This branch is not added when `active=false`, dropping a valid filter.

The appropriate way to write it is:

```xml
<if test="query != null and query.active != null">
    AND active = #{query.active}
</if>
```

The wrapper type `Boolean` represents three states. The primitive type `boolean` only has `true` and `false`, so it cannot represent "the user did not send a filter" on its own.

### 4.4. Do Not Compare Numbers with Empty Strings

Avoid the expression:

```xml
<if test="query.statusCode != null and query.statusCode != ''">
    AND status_code = #{query.statusCode}
</if>
```

If `statusCode` is numeric, comparing it with an empty string triggers OGNL's type-coercion rules and can yield unexpected results, especially with the value 0.

For numeric properties, use numeric and `null` checks. For string properties, use string checks. Keeping types consistent makes conditions clearer and avoids relying on implicit coercion.

### 4.5. Single-Character Strings Must Be Written Carefully

In OGNL, a single-quoted literal containing exactly one character can be interpreted as a `Character`. If the Java property is a `String`, the following expression does not clearly express a string comparison:

```xml
<if test="query.status == 'A'">
    AND status = #{query.status}
</if>
```

A clear way to express a string type is to use double quotes for the OGNL literal:

```xml
<if test='query != null and query.status == "A"'>
    AND status = #{query.status}
</if>
```

Or keep double quotes around the XML attribute and escape the inner quotes:

```xml
<if test="query != null and query.status == &quot;A&quot;">
    AND status = #{query.status}
</if>
```

Distinguish the two syntax layers: XML attribute quotes and OGNL expression quotes.

## 5. How OGNL Works with Dynamic SQL Elements

### `<if>`: Decide Whether to Include an SQL Fragment

Each `<if>` is evaluated independently. Multiple true conditions can produce multiple filters:

```xml
<where>
    <if test="query != null and query.minPrice != null">
        AND price >= #{query.minPrice}
    </if>
    <if test="query != null and query.maxPrice != null">
        AND price &lt;= #{query.maxPrice}
    </if>
</where>
```

OGNL decides which branches are kept. `<where>` manages the `WHERE` structure, avoiding SQL that has only `WHERE` or starts with `WHERE AND`.

### `<choose>`: Select One Branch in Order

```xml
<choose>
    <when test="query != null and query.id != null">
        AND id = #{query.id}
    </when>
    <when test="query != null and query.sku != null">
        AND sku = #{query.sku}
    </when>
    <otherwise>
        AND active = TRUE
    </otherwise>
</choose>
```

`<choose>` selects the first `<when>` branch whose condition is true; it does not combine all true branches. If no branch is true, it uses `<otherwise>` when declared.

This example is only appropriate if business logic genuinely specifies searching by ID before SKU. Avoid using branch order to accidentally mask conflicting parameters that should be rejected at the validation layer.

### `<bind>`: Create a Reusable Value in the Context

```xml
<if test="query != null
          and query.keyword != null
          and query.keyword.trim().length() > 0">
    <bind name="namePattern"
          value="'%' + query.keyword.trim() + '%'"/>
    AND name LIKE #{namePattern}
</if>
```

The `value` attribute of `<bind>` is also an OGNL expression. The value `namePattern` is computed on the Java side and placed into the context. `#{namePattern}` is then processed as a JDBC parameter.

Characters `%` and `_` in the keyword still carry `LIKE` pattern meaning. If the requirement is to match literal characters, an escape convention suited to the database is required; using a JDBC parameter does not strip wildcard meaning.

### `<foreach>`: Select a Collection and Iterate

```xml
<if test="query != null
          and query.categoryIds != null
          and !query.categoryIds.isEmpty()">
    AND category_id IN
    <foreach collection="query.categoryIds"
             item="categoryId"
             open="("
             separator=","
             close=")">
        #{categoryId}
    </foreach>
</if>
```

The `collection` expression identifies the collection to iterate over. The outer condition determines when the entire `IN` clause should be generated.

You must define the meaning of an empty list. If an empty list means "no products are allowed to be viewed", omitting the `IN` condition will make the query broader than required. Under that rule, you can return an empty list from the service or deliberately generate an always-false SQL branch.

## 6. Complete Example: Product Search Filters

### Java Parameters

Suppose `ProductSearch` is a JavaBean with getters and setters for the following fields:

```java
public class ProductSearch {
    private String keyword;
    private BigDecimal minPrice;
    private BigDecimal maxPrice;
    private Boolean active;
    private List<Long> categoryIds;

    // Standard getters and setters for each field.
}
```

The Mapper declares parameter names explicitly:

```java
public interface ProductMapper {
    List<Product> search(@Param("query") ProductSearch query);
}
```

The example uses `BigDecimal` for prices to fit decimal data, `Boolean` to represent an optional filter, and `List<Long>` for the category set.

### Mapper XML

```xml
<mapper namespace="com.example.product.ProductMapper">

    <select id="search"
            resultType="com.example.product.Product">
        SELECT id,
               name,
               price,
               active
        FROM products
        <where>
            <if test="query != null
                      and query.keyword != null
                      and query.keyword.trim().length() > 0">
                <bind name="namePattern"
                      value="'%' + query.keyword.trim() + '%'"/>
                AND name LIKE #{namePattern}
            </if>

            <if test="query != null and query.minPrice != null">
                AND price >= #{query.minPrice}
            </if>

            <if test="query != null and query.maxPrice != null">
                AND price &lt;= #{query.maxPrice}
            </if>

            <if test="query != null and query.active != null">
                AND active = #{query.active}
            </if>

            <if test="query != null
                      and query.categoryIds != null
                      and !query.categoryIds.isEmpty()">
                AND category_id IN
                <foreach collection="query.categoryIds"
                         item="categoryId"
                         open="("
                         separator=","
                         close=")">
                    #{categoryId}
                </foreach>
            </if>
        </where>
        ORDER BY id
    </select>

</mapper>
```

`Product` has properties matching the selected columns. With parameters:

```text
keyword = "  mouse  "
minPrice = 0
maxPrice = null
active = false
categoryIds = [10, 20]
```

The SQL statement takes the form:

```sql
SELECT id, name, price, active
FROM products
WHERE name LIKE ?
  AND price >= ?
  AND active = ?
  AND category_id IN (?, ?)
ORDER BY id
```

The corresponding bound parameter values are:

```text
["%mouse%", 0, false, 10, 20]
```

The example highlights three key points:

- Price 0 still produces a condition because it checks for `null`, not numeric truthiness.
- `active=false` still produces a condition because `false` is an intentional filter.
- The search string is normalized when building `namePattern`, not merely checked with `trim()`.

If all filters are absent, this example produces a query without `WHERE`. Only use that behavior when business logic permits it. With large datasets, add appropriate pagination and query limit policies rather than letting a search mapper scan the full table by default.

## 7. Distinguishing `test`, `#{...}`, and `${...}`

These three syntaxes appear close together but perform different jobs:

| Syntax | Role | Example |
| --- | --- | --- |
| `test="..."` | Evaluate an expression to select an SQL fragment | `test="query.active != null"` |
| `#{...}` | Declare a value parameter bound via JDBC | `active = #{query.active}` |
| `${...}` | Evaluate and insert the result as raw text directly into SQL | `ORDER BY ${columnName}` |

Do not treat `#{...}` as a place to write arbitrary OGNL expressions. For example, if you need to transform a keyword, compute the value in Java or via `<bind>`, then reference that value inside `#{...}`.

### Value Parameters Do Not Substitute for Column Names

```xml
ORDER BY #{sortColumn}
```

The line above is not a way to dynamically choose a column name. A JDBC placeholder represents a value; it does not turn that value into an SQL identifier.

Nor should you switch directly to:

```xml
ORDER BY ${sortColumn}
```

if `sortColumn` comes directly from a request. Text substitution is not protected by parameter binding and can introduce SQL injection.

One way to control column names is to choose among fixed SQL fragments:

```xml
ORDER BY
<choose>
    <when test='sortBy == "price"'>
        price
    </when>
    <when test='sortBy == "name"'>
        name
    </when>
    <otherwise>
        id
    </otherwise>
</choose>
```

The example assumes the Mapper has a parameter `@Param("sortBy") String sortBy`. OGNL only picks the branch; the column name in each branch is controlled by the mapper author. If dynamic sort direction is allowed, `ASC` or `DESC` must likewise be selected from accepted values.

### Expressions Must Be Controlled by the Application

Request values such as `query.keyword` are data fed into a pre-written expression. Never take a user-supplied string and execute it as an OGNL expression or mapper content.

This rule keeps a clear boundary between expression code, parameter data, and SQL text.

## 8. Keep Expressions Small and Predictable

OGNL allows method calls. However, getters and methods called in a mapper should return existing data with simple behavior and no side effects.

Avoid putting the following inside expressions:

- External service calls or database access.
- Mutating the state of parameter objects.
- Complex business calculations.
- Access-control checks implemented via long, hard-to-observe condition chains.
- Relying on values that may change across getter invocations.

An expression may be evaluated in multiple places within a script. Do not treat the number of times a getter is called as part of the business contract.

If a condition becomes hard to read:

```text
query != null
and query.customer != null
and query.customer.level != null
and query.customer.level.code ...
```

consider preparing a simpler search parameter in Java, such as `customerLevelCode`, or pre-computing a validated query option.

Rules such as `minPrice <= maxPrice`, ID count limits, and permission to use a search mode are usually easier to handle in the service or input validation layer. The Mapper receives valid data and decides how to assemble the SQL.

Mandatory data-scope conditions, such as `tenant_id` or `shop_id`, should not be placed inside an `<if>` that lets them disappear when a parameter is missing. Validate mandatory parameters and keep mandatory scope conditions in the SQL statement.

## 9. Diagnosing Errors Layer by Layer

A dynamic SQL statement passes through multiple layers, so pinpoint where an error occurs:

| Symptom | Where to Check |
| --- | --- |
| Mapper XML fails to load | Check valid XML, quotes, and escaping of special characters. |
| Expression evaluation error | Check OGNL syntax, parameter names, and property paths. |
| Parameter not found error | Cross-check `@Param` against names used in XML. |
| Property access on `null` object | Add parent-before-child checks in short-circuit order. |
| Filter disappears for 0 or `false` | Change implicit truthy condition to a properly typed `!= null` check. |
| Single-character status comparison behaves oddly | Check `Character` vs. `String` and literal quoting. |
| SQL contains `WHERE AND`, trailing commas, or `IN ()` | Check `where`, `trim`, `set`, `foreach` structure, and empty branches. |
| Valid SQL returns wrong data | Check SQL condition semantics, bound values, and business rules. |

When inspecting, examine all four together:

1. Actual Java parameters and the type of each value.
2. OGNL branches expected to be true or false.
3. Generated SQL.
4. List of bound JDBC parameters.

If SQL was not generated because OGNL failed, fixing the query in a database tool will not resolve the root cause. Conversely, a valid OGNL expression does not guarantee that the generated SQL is syntactically valid or meets business requirements.

## 10. Scenarios to Verify

A mapper with optional filters should be verified across meaningful states rather than only a "full data" case:

| Parameter Group | States to Cover |
| --- | --- |
| Search object | Present, `null` if the contract permits. |
| String | `null`, empty, whitespace-only, non-empty content. |
| Number | `null`, 0, positive number, business-disallowed values. |
| Boolean | `null`, `false`, `true`. |
| List | `null`, empty, single element, multiple elements. |
| Nested property | Parent absent, child absent, full data. |
| Multiple filters | Each filter individually and genuinely meaningful combinations. |

Verification should confirm the generated SQL, bound parameters, and resulting data. For an `active=false` filter, for instance, merely checking "no exception thrown" will not catch that the condition was dropped.

OGNL bridges the shape of Java parameters and the structure of dynamic SQL. When parameter names are clear, expressions are properly typed, conditions are short, and values are bound with `#{...}`, anyone reading the mapper can accurately predict why an SQL fragment appears and what data is sent to the database.
