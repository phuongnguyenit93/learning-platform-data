# Using bind to Prepare Values in the Dynamic SQL Context

When writing dynamic SQL with MyBatis, input parameters do not always have the exact shape the SQL statement needs. A search keyword might need whitespace trimmed and `%` characters added; a long condition might need to be evaluated into a reusable flag.

The `<bind>` element evaluates an OGNL expression, stores the result in the dynamic SQL context under a name, and allows referencing that name in subsequent parts of the mapper.

In the **Dynamic SQL** chapter of the **MYBATIS** module, `<bind>` helps prepare small values closely tied to the query while keeping value mapping to JDBC parameters clear. It does not generate an SQL fragment, does not mutate the input object by default, and does not replace `#{...}` parameter binding.

## 1. Syntax and Role of Each Part

Basic syntax:

```xml
<bind name="keywordPattern"
      value="'%' + query.keyword + '%'"/>
```

| Component | Meaning |
| --- | --- |
| `bind` | MyBatis processing element within a dynamic SQL script. |
| `name` | Name used to store the result in the context. |
| `value` | OGNL expression evaluated to produce the result. |
| `keywordPattern` | Example name chosen by the mapper author; can be referenced later. |

If `query.keyword` is `"keyboard"`, the generated value is:

```text
%keyboard%
```

This value can be used as a parameter:

```xml
AND name LIKE #{keywordPattern}
```

The SQL sent via JDBC takes the form:

```sql
AND name LIKE ?
```

The placeholder value is `"%keyboard%"`. The `%` characters reside inside the bound value, not as raw text injected directly into the SQL statement.

### Two Different Actions Both Called "bind"

Distinguish between:

1. `<bind>` evaluates an expression and gives the result a name in the MyBatis context.
2. `#{keywordPattern}` creates a parameter mapping so JDBC receives that value.

`<bind>` does not create a placeholder on its own. Conversely, a named value already in the context can still be used unsafely if injected with `${...}`.

## 2. Timeline from Java Parameters to SQL

Example Mapper:

```java
public interface ProductMapper {
    List<Product> search(
        @Param("query") ProductSearch query
    );
}
```

Suppose `ProductSearch` is a JavaBean with a `keyword` property.

```xml
<select id="search"
        resultType="com.example.product.Product">
    <bind name="keywordPattern"
          value="'%' + query.keyword + '%'"/>

    SELECT id, name, price
    FROM products
    WHERE name LIKE #{keywordPattern}
</select>
```

This example assumes `query` and `query.keyword` have already been validated as non-`null`.

Processing flow:

```text
Parameter query.keyword = "keyboard"
                   |
                   v
     OGNL evaluates expression in bind
                   |
                   v
 Context has keywordPattern = "%keyboard%"
                   |
                   v
     Generate SQL with name LIKE ?
                   |
                   v
  JDBC binds "%keyboard%" and executes
```

The expression in `<bind>` is computed on the Java side when MyBatis constructs the dynamic SQL. It is not sent to the database to run for every row.

If a query returns 1,000 rows, that does not mean the `<bind>` expression is evaluated 1,000 times for each returned row. It belongs to the statement preparation phase, not an SQL expression evaluated per record by the database.

## 3. Parameter Names Must Match the Mapper Signature

The expression in `value` uses the same parameter context as other OGNL expressions in the script.

### With @Param

With:

```java
List<Product> search(
    @Param("query") ProductSearch query
);
```

the path is:

```xml
<bind name="keywordPattern"
      value="'%' + query.keyword + '%'"/>
```

Do not write `keyword` alone and assume MyBatis will search inside `query` automatically.

### A Single JavaBean as Root Parameter

With:

```java
List<Product> search(ProductSearch query);
```

mappers typically access JavaBean properties directly:

```xml
<bind name="keywordPattern"
      value="'%' + keyword + '%'"/>
```

The variable name `query` in Java source does not mean XML always has a root element named `query`.

### When Using _parameter

`_parameter` references the root parameter object currently used by MyBatis. It is not always the search JavaBean:

- With a direct single JavaBean, the JavaBean's properties sit on the root object.
- With named parameters or multiple parameters, the root object may be a structure holding those parameters.

Therefore, do not copy an expression using `_parameter.keyword` into a mapper using `@Param("query")` while keeping the same path.

Naming with `@Param` and using explicit paths usually makes mappers easier to maintain when method signatures evolve.

## 4. Preparing Values Safely with null or Whitespace Strings

The simple snippet:

```xml
<bind name="keywordPattern"
      value="'%' + query.keyword.trim() + '%'"/>
```

will not work if `query` or `keyword` can be `null`. Additionally, a whitespace-only keyword can become the pattern `"%%"`, making the filter largely meaningless.

You can separate normalization and pattern creation:

```xml
<bind name="normalizedKeyword"
      value="(query == null or query.keyword == null)
             ? null
             : query.keyword.trim()"/>

<bind name="keywordPattern"
      value="(normalizedKeyword == null
              or normalizedKeyword.length() == 0)
             ? null
             : '%' + normalizedKeyword + '%'"/>
```

Then add the condition only when a pattern exists:

```xml
<where>
    <if test="keywordPattern != null">
        AND name LIKE #{keywordPattern}
    </if>
</where>
```

Cases:

| Input | `normalizedKeyword` | `keywordPattern` | Filter |
| --- | --- | --- | --- |
| `query=null` | `null` | `null` | Not added. |
| `keyword=null` | `null` | `null` | Not added. |
| `keyword=""` | Empty string | `null` | Not added. |
| `keyword="   "` | Empty string | `null` | Not added. |
| `keyword="  cable  "` | `"cable"` | `"%cable%"` | Condition added. |

The conditional operator `? :` belongs to OGNL expressions. It selects the value on the Java side.

Dropping the filter when the keyword is blank must fit the search contract. If the application requires a keyword, validate and reject blank input instead of silently turning it into an unfiltered query.

### Normalization Does Not Mutate the Input Object

`normalizedKeyword` is a new value in the context. The bind snippet above does not call setters to overwrite `query.keyword`.

Consequently:

```xml
AND name LIKE #{keywordPattern}
```

and:

```xml
AND name LIKE #{query.keyword}
```

still read two different values. Once you prepare a new value, reference its bound name consistently.

## 5. Reusing One Value Across Multiple Conditions

Suppose the user searches for a keyword in either product name or description:

```xml
<if test="keywordPattern != null">
    AND (
        name LIKE #{keywordPattern}
        OR description LIKE #{keywordPattern}
    )
</if>
```

There is no need to repeat the string-concatenation expression in each branch. `keywordPattern` is computed once and used in two places.

The SQL still has two placeholders:

```sql
AND (
    name LIKE ?
    OR description LIKE ?
)
```

Both receive the same value. `<bind>` enables value reuse; it does not merge multiple placeholders into one placeholder.

Parentheses are critical when an `OR` group is combined with other filters:

```sql
WHERE active = ?
  AND (name LIKE ? OR description LIKE ?)
```

`<bind>` does not add parentheses or fix `AND` and `OR` precedence.

## 6. Complete Example: Searching Products with Multiple Filters

### Java Parameters

```java
public class ProductSearch {
    private String keyword;
    private BigDecimal minPrice;
    private Boolean active;

    // Standard getters and setters.
}
```

Mapper:

```java
public interface ProductMapper {
    List<Product> search(
        @Param("query") ProductSearch query
    );
}
```

`Product` has properties matching columns `id`, `name`, `price`, and `active`.

### Mapper XML

```xml
<mapper namespace="com.example.product.ProductMapper">

    <select id="search"
            resultType="com.example.product.Product">

        <bind name="normalizedKeyword"
              value="(query == null or query.keyword == null)
                     ? null
                     : query.keyword.trim()"/>

        <bind name="keywordPattern"
              value="(normalizedKeyword == null
                      or normalizedKeyword.length() == 0)
                     ? null
                     : '%' + normalizedKeyword + '%'"/>

        SELECT id,
               name,
               price,
               active
        FROM products
        <where>
            <if test="keywordPattern != null">
                AND (
                    name LIKE #{keywordPattern}
                    OR description LIKE #{keywordPattern}
                )
            </if>

            <if test="query != null and query.minPrice != null">
                AND price >= #{query.minPrice}
            </if>

            <if test="query != null and query.active != null">
                AND active = #{query.active}
            </if>
        </where>
        ORDER BY id

    </select>

</mapper>
```

With:

```text
keyword = "  cable  "
minPrice = 0
active = false
```

The SQL takes the form:

```sql
SELECT id, name, price, active
FROM products
WHERE (
    name LIKE ?
    OR description LIKE ?
)
AND price >= ?
AND active = ?
ORDER BY id
```

The parameters in order are:

```text
["%cable%", "%cable%", 0, false]
```

Responsibilities are clearly separated:

- `<bind>` prepares two named values.
- `<if>` decides which filters appear.
- `<where>` handles the `WHERE` keyword and leading operators.
- `#{...}` maps values to JDBC parameters.

Price 0 and Boolean `false` are still used because the conditions check `!= null` rather than treating them as "no filter".

If all filters are absent, this example generates no `WHERE`. In a real application, define unfiltered search behavior, pagination, and result limits per use case.

## 7. bind Can Also Create Conditional Flags

A bound value does not have to be a String. It can be a Boolean or another value produced by an OGNL expression.

Suppose the search object also has a `categoryIds` collection:

```xml
<bind name="hasCategoryFilter"
      value="query != null
             and query.categoryIds != null
             and !query.categoryIds.isEmpty()"/>
```

Then:

```xml
<if test="hasCategoryFilter">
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

A named flag avoids repeating a long check expression. However, you do not need to create a bind for every short expression. If a simple condition appears once, writing it directly in `test` is usually clearer.

Also distinguish a flag used to decide SQL structure from a value stored or compared in the database. Placing `hasCategoryFilter` into the context does not emit any SQL condition on its own.

Whether an empty category list means "do not filter" or "no results" remains a business decision. A Boolean flag does not resolve that difference automatically.

## 8. Declaration Order and Lifecycle of Bound Values

### Declare Before Use

Elements are processed in the dynamic SQL generation flow. If one value depends on another, declare them in order:

```xml
<bind name="trimmedKeyword"
      value="query.keyword.trim()"/>

<bind name="keywordPattern"
      value="'%' + trimmedKeyword + '%'"/>
```

This example requires the parameter to have already been validated as non-`null`.

Do not reference a name assuming it will be created by a `<bind>` located later. Placing value preparation before the branches that use it makes both OGNL expressions and SQL easier to trace.

### Bind Inside a Branch Only Runs When That Branch Runs

```xml
<if test="query != null and query.keyword != null">
    <bind name="keywordPattern"
          value="'%' + query.keyword + '%'"/>
    AND name LIKE #{keywordPattern}
</if>
```

When the condition is false, the inner bind is not executed. Keep usage inside the same branch or declare a nullable value before the branch.

Do not treat XML indentation or structure like Java block-scoped local variables. What you should rely on is a dynamic SQL context with a clear evaluation order, not lexical name isolation from formatting.

### Lifecycle Belongs to One Dynamic SQL Build

A bind name does not become a Mapper field, global variable, or cached value shared across requests.

When another dynamic SQL build occurs, MyBatis creates a context for that invocation. Do not treat `bind` as state storage across calls.

At the same time, avoid mutating input objects while the mapper is reading them. The bound value is the result at the moment the expression is evaluated, not a reactive formula updating whenever the root object's getter changes.

## 9. Naming to Avoid Shadowing Data

Pick names that clearly describe the created value:

```xml
<bind name="normalizedKeyword" .../>
<bind name="keywordPattern" .../>
<bind name="hasCategoryFilter" .../>
```

Snippets with `...` illustrate names; in real usage, supply valid `value` expressions.

Avoid colliding with:

- Existing Mapper parameters, such as `query` or `tenantId`.
- `item` or `index` variables in a `foreach` loop.
- Special context names like `_parameter` or `_databaseId`.
- Another bind with a different meaning in the same script.

The following makes data sources hard to read:

```xml
<bind name="query" value="query.keyword.trim()"/>
```

The name `query` initially represented the search object, but is subsequently reassigned to a String value in the context. Subsequent references such as `query.minPrice` no longer refer cleanly to the same object.

With a `foreach` loop, avoid creating a repeated bind with the same name and assuming every placeholder outside the element path retains an independent per-block copy. A more predictable approach is to prepare the needed property on each element and bind via a path like `#{row.keywordPattern}`.

That also avoids depending on context and parameter-handling details across versions.

## 10. bind Does Not Escape LIKE Wildcards

A value bound via JDBC is safe from being interpreted as SQL syntax. However, characters inside the value still carry meaning for SQL operators.

With `LIKE`:

- `%` normally represents a sequence of characters.
- `_` normally represents a single character.

If a user enters `50%`, the pattern `"%50%%"` may match more broadly than searching for the literal percent character.

Distinguish two contracts:

| Need | How to Handle |
| --- | --- |
| Allow users to enter wildcards | Keep `%` and `_` semantics per search policy. |
| Search keyword as literal text | Escape wildcards and the escape character before building the pattern. |

If `!` is chosen as the escape character, a Java preparation step can look like:

```java
public static String toContainsPattern(String keyword) {
    if (keyword == null) {
        return null;
    }

    String normalized = keyword.trim();
    if (normalized.isEmpty()) {
        return null;
    }

    String escaped = normalized
        .replace("!", "!!")
        .replace("%", "!%")
        .replace("_", "!_");

    return "%" + escaped + "%";
}
```

Then pass the prepared property, such as `query.keywordPattern`, and use matching SQL:

```xml
AND name LIKE #{query.keywordPattern} ESCAPE '!'
```

Verify `ESCAPE` syntax and actual behavior on your application's database. Escape order also matters: escape the `!` character itself before inserting new `!` characters to escape wildcards.

This example shows that when preparation rules are more complex than simple concatenation, Java can be a better place than XML. Do not force every transformation into `<bind>`.

Beyond wildcards, case sensitivity, accents/diacritics, and string comparison depend on database collation and design; `bind` does not normalize those rules on its own.

## 11. Do Not Use bind to Inject Arbitrary SQL

Proper usage for data:

```xml
<bind name="keywordPattern"
      value="'%' + query.keyword + '%'"/>

AND name LIKE #{keywordPattern}
```

The following still injects raw text directly:

```xml
<bind name="sortClause"
      value="'ORDER BY ' + query.sortBy"/>

${sortClause}
```

If `query.sortBy` is user-supplied, `bind` does not make it safe text. It merely computes and names the string; `${sortClause}` can still introduce untrusted content into SQL.

When selecting a sort column is needed, use fixed SQL branches:

```xml
ORDER BY
<choose>
    <when test='query != null and query.sortBy == "price"'>
        price
    </when>
    <when test='query != null and query.sortBy == "name"'>
        name
    </when>
    <otherwise>
        id
    </otherwise>
</choose>
```

The example assumes the search object has a `sortBy` property.

`#{sortColumn}` likewise does not swap a column name dynamically as intended, because JDBC placeholders represent values, not SQL identifiers.

Similarly, never take an OGNL expression string from a request and execute it. The expression in `value` must be controlled by the application author; request data is only the data read by that pre-defined expression.

## 12. When Should Preparation Happen in Java?

Use `<bind>` when the calculation is:

- Short and easy to understand right at the mapper.
- Directly tied to forming a parameter for this query.
- Clearly typed and free of side effects.
- Useful for avoiding significant repetition of an expression.

Preparing in Java is usually a better fit when you need to:

- Validate business rules.
- Escape strings under complex policies.
- Compute time ranges with time zones.
- Check numeric overflow or pagination limits.
- Share the same transformation across multiple Mappers.
- Unit-test independently and raise meaningful input errors.

Do not use methods called from OGNL to mutate objects, call external services, or run other queries. Such side effects turn SQL construction time into a hard-to-observe part of the business flow.

Getters used in expressions should simply return existing data with predictable behavior.

## 13. Verifying Bound Values and Generated SQL

Do not only verify that the SQL contains the `LIKE` keyword. Inspect the prepared values as well.

For the product search example, cover:

| Input | What to Verify |
| --- | --- |
| `null` search object | No property access on `null` object. |
| `null`, empty, or whitespace-only keyword | No unintended pattern generated; behavior matches contract. |
| Keyword with leading/trailing spaces | Value used in SQL is normalized as expected. |
| Keyword with `%` or `_` | Wildcard behavior matches policy. |
| Pattern used twice | Both placeholders receive the same prepared value. |
| Filters with `0` or `false` | Valid values are not accidentally dropped. |
| Characters like single quotes | Passed as parameter data via JDBC without altering SQL structure. |

You can inspect the context of a dynamic SQL statement with `BoundSql`:

```java
Configuration configuration =
    sqlSessionFactory.getConfiguration();

MappedStatement statement = configuration.getMappedStatement(
    "com.example.product.ProductMapper.search"
);

Map<String, Object> parameters = new HashMap<>();
parameters.put("query", query);

BoundSql boundSql = statement.getBoundSql(parameters);

String sql = boundSql.getSql();

boolean hasPattern =
    boundSql.hasAdditionalParameter("keywordPattern");

Object pattern =
    boundSql.getAdditionalParameter("keywordPattern");
```

With the mapper and parameters in the complete example, you can check `pattern` against `"%cable%"`, alongside inspecting the SQL and parameter mapping list.

The input Map in this snippet reflects the `query` name used in XML. If a statement references other parameters, supply them according to its structure.

`BoundSql` helps observe SQL build output; testing against a real database is still required to confirm string comparison, escaping, and returned data.

## 14. Common Mistakes

| Symptom | Cause to Check |
| --- | --- |
| Error during SQL build before JDBC is called | Invalid OGNL expression, non-existent path, or method call on `null`. |
| Search value still has whitespace | SQL uses original parameter instead of the normalized bound value. |
| Whitespace keyword causes huge broad query | Pattern became `%%` or filter was dropped against contract. |
| Bind name not found | Bind sits in an unexecuted branch or is declared after its dependent usage. |
| Same name is sometimes an object, sometimes a string | Bind shadows a parameter name or another context name. |
| Searching for `%` matches too much data | Parameter binding confused with wildcard escaping. |
| Bind is used yet SQL injection still exists | Value inserted via `${...}` instead of bound via `#{...}`. |
| String concatenation written inside `#{...}` fails | Using parameter placeholder slot as an arbitrary expression slot. |

If you need to compute `'%' + keyword + '%'`, use Java or `<bind>`, then reference the result name inside `#{...}`. Do not treat `#{...}` as a general replacement for OGNL expressions.

`<bind>` works best when doing one small job: preparing a clearly named value for the current dynamic SQL build. Combining it with properly typed conditions, consistent parameter names, and JDBC placeholders helps mappers express both query structure and data sent to the database clearly.
