# Writing Dynamic SQL with script in Annotations

A search query often has optional filters: product category, price range, keyword, or a list of IDs. Writing a separate SQL query for every combination quickly produces many nearly identical methods. MyBatis lets you place dynamic SQL inside annotations using the `<script>` tag and conditional tags to build the right SQL for each call.

Values are still bound via `#{...}`. The dynamic portion decides the SQL structure, while input data passes through the same JDBC parameter mechanism as in static queries.

## 1. How Does script Work Inside Annotations?

With MyBatis's default XML language driver, a SQL string starting with `<script>` is processed as dynamic SQL content:

```java
@Select("""
    <script>
    SELECT id, display_name
    FROM product
    <where>
      <if test="categoryId != null">
        AND category_id = #{categoryId}
      </if>
    </where>
    ORDER BY id
    </script>
    """)
```

On each mapper call, MyBatis evaluates expressions in `test`, constructs the final SQL, and builds the parameters to bind.

```text
Mapper parameters
    -> Evaluate script branches
    -> Build SQL with ? placeholders
    -> Bind values for chosen branches
    -> Run via JDBC
    -> Map results
```

For example, if `categoryId = 10`, the query includes `WHERE category_id = ?`. If `categoryId = null`, that condition is omitted from the SQL.

Do not put a full XML mapper document inside an annotation. Inside `<script>` belong SQL and dynamic SQL tags supported by the language driver, not `<mapper>` or a nested `<select>` element. Nor should `<sql>` declarations and `<include>` usage from XML mapper files be assumed copy-pasteable directly into script annotations.

## 2. Complete Example: Searching Products with Optional Filters

Suppose the `product` table has columns `id`, `category_id`, `display_name`, and `unit_price`. The result object is a JavaBean:

```java
package example.model;

import java.math.BigDecimal;

public class ProductView {
    private Long id;
    private String displayName;
    private BigDecimal unitPrice;

    public ProductView() {
    }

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

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }

    public void setUnitPrice(BigDecimal unitPrice) {
        this.unitPrice = unitPrice;
    }
}
```

The mapper uses explicit parameter names:

```java
package example.persistence;

import example.model.ProductView;
import java.math.BigDecimal;
import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface ProductMapper {

    @Select("""
        <script>
        SELECT id,
               display_name AS displayName,
               unit_price AS unitPrice
        FROM product
        <where>
          <if test="categoryId != null">
            AND category_id = #{categoryId}
          </if>
          <if test="minPrice != null">
            AND unit_price &gt;= #{minPrice}
          </if>
          <if test="maxPrice != null">
            AND unit_price &lt;= #{maxPrice}
          </if>
          <if test="keyword != null and keyword.trim().length() > 0">
            <bind name="namePattern" value="'%' + keyword.trim() + '%'"/>
            AND display_name LIKE #{namePattern}
          </if>
        </where>
        ORDER BY id
        </script>
        """)
    List<ProductView> search(
            @Param("categoryId") Long categoryId,
            @Param("minPrice") BigDecimal minPrice,
            @Param("maxPrice") BigDecimal maxPrice,
            @Param("keyword") String keyword);
}
```

The example uses text blocks, available since Java 15. SQL aliases match `displayName` and `unitPrice` to Java property names without depending on whether underscore-to-camel-case conversion is enabled.

Sample calls:

```java
mapper.search(10L, null, null, null);
mapper.search(null, new BigDecimal("100000"), null, null);
mapper.search(10L, null, new BigDecimal("500000"), "keyboard");
```

For the third call, the SQL takes the shape:

```sql
SELECT id,
       display_name AS displayName,
       unit_price AS unitPrice
FROM product
WHERE category_id = ?
  AND unit_price <= ?
  AND display_name LIKE ?
ORDER BY id
```

The bound values are `10`, `500000`, and `%keyboard%`. MyBatis does not need to splice these values directly into the SQL string.

When all filters are absent, the example query reads all products ordered by `id`. That must be an intentional API decision. With large datasets, the service layer may require at least one filter or apply pagination per system design.

## 3. <if>: Adding Individual Conditions Independently

Each `<if>` is evaluated independently. If three conditions are true, all three SQL fragments are included in the output.

```xml
<if test="minPrice != null">
  AND unit_price &gt;= #{minPrice}
</if>
<if test="maxPrice != null">
  AND unit_price &lt;= #{maxPrice}
</if>
```

Checking `!= null` fits optional numeric filters because `0` is still a meaningful value. Do not write conditions that add the filter only when a value is truthy or non-zero if zero is valid input.

Similarly, an optional `Boolean` parameter has three states: unfiltered, filter `true`, and filter `false`. Presence checks must distinguish `null` from `false` rather than testing truthiness alone.

With multiple mapper parameters, use `@Param` and keep names consistent across `test` and `#{...}`:

```text
@Param("minPrice")
    -> test="minPrice != null"
    -> #{minPrice}
```

If a criteria object is named `filter`, the corresponding path becomes `filter.minPrice`, not `minPrice` by default.

Expressions in `test` use MyBatis's OGNL expression language for dynamic SQL; they are not Java code checked by the Java compiler like method bodies. Property-name typos may only appear when the script is evaluated.

## 4. <where>: Managing WHERE and Leading AND/OR

Manual concatenation like this causes problems:

```xml
WHERE
<if test="categoryId != null">
  AND category_id = #{categoryId}
</if>
```

If there are no filters, the SQL ends with a dangling `WHERE`. If a filter applies, the SQL can become `WHERE AND ...`.

`<where>` handles this structural issue:

```xml
<where>
  <if test="categoryId != null">
    AND category_id = #{categoryId}
  </if>
  <if test="minPrice != null">
    AND unit_price &gt;= #{minPrice}
  </if>
</where>
```

It inserts `WHERE` only when inner content produces output and strips leading `AND` or `OR` connectors according to its rules. As a result, branches can consistently start with `AND`.

`<where>` does not fix every logical mistake. For example:

```sql
category_id = ? AND display_name LIKE ? OR sku LIKE ?
```

does not mean the same thing as:

```sql
category_id = ? AND (display_name LIKE ? OR sku LIKE ?)
```

When combining `AND` and `OR` conditions, authors must place parentheses according to business logic. Dynamic tags handle string assembly, not intended operator precedence.

## 5. <choose>: Picking One Branch Instead of Accumulating All Branches

`<choose>`, `<when>`, and `<otherwise>` suit mutually exclusive choices. For example, picking a sort order from an allowlist:

```xml
ORDER BY
<choose>
  <when test="sortKey == 'PRICE_ASC'">
    unit_price ASC, id ASC
  </when>
  <when test="sortKey == 'PRICE_DESC'">
    unit_price DESC, id ASC
  </when>
  <otherwise>
    id ASC
  </otherwise>
</choose>
```

To use this snippet, add `@Param("sortKey") String sortKey` to the mapper method and replace `ORDER BY id` in the script with the block above.

`<choose>` picks the first `<when>` whose condition holds; if none match, it falls back to `<otherwise>`. This differs from multiple independent `<if>` blocks, where several branches can all be appended.

Column names and sort directions here are hardcoded by the developer. Never interpolate a request value directly with `${sortKey}`. Column names cannot be bound with `#{sortKey}`, so a fixed set of SQL choices is clear and auditable.

The `id` column is added as a tie-breaker when products share the same price. If the ordering of SQL `NULL` values affects the UI or pagination, define additional rules appropriate for the database in use.

## 6. <foreach>: Building IN Conditions

A list of IDs must expand into multiple placeholders, not a single placeholder:

```java
@Select("""
    <script>
    SELECT id,
           display_name AS displayName,
           unit_price AS unitPrice
    FROM product
    <where>
      <choose>
        <when test="ids != null and ids.size() > 0">
          id IN
          <foreach collection="ids" item="itemId"
                   open="(" separator="," close=")">
            #{itemId}
          </foreach>
        </when>
        <otherwise>
          1 = 0
        </otherwise>
      </choose>
    </where>
    ORDER BY id
    </script>
    """)
List<ProductView> findByIds(@Param("ids") List<Long> ids);
```

This method snippet is added to `ProductMapper` from the first example.

With `ids = [3, 7, 9]`, the condition becomes:

```sql
WHERE id IN (?, ?, ?)
```

Key parts:

| Attribute | Meaning |
| --- | --- |
| `collection="ids"` | Name of the list fetched from the parameter context |
| `item="itemId"` | Variable representing each element |
| `open="("`, `close=")"` | Delimiters surrounding the list |
| `separator=","` | Separator between elements |
| `#{itemId}` | Binds each value independently |

### Decide explicitly how empty lists behave

In this example, a null or empty list means no IDs were requested, so the query uses `1 = 0` and returns an empty list.

Do not simply drop the entire `IN` condition when the collection is empty if doing so accidentally turns the query into reading all products. Nor should SQL become `id IN ()` or leave a dangling `id IN`.

Any option allowing `<foreach>` to tolerate a null collection does not itself define the business meaning of an empty collection and does not fix SQL outside the loop. Handling at the enclosing branch must still be designed explicitly.

A very large list produces many placeholders and can hit driver or database parameter limits. In those cases, batch the requests or choose a different query strategy for your DBMS rather than letting collection sizes grow unbounded.

`ORDER BY id` in the example sorts ascending by ID and does not preserve the input order of `ids`. If the API requires preserving input order, that is an additional requirement to implement separately.

## 7. <bind>: Creating Intermediate Values and Still Binding Them as Data

In the search query, the block:

```xml
<bind name="namePattern" value="'%' + keyword.trim() + '%'"/>
AND display_name LIKE #{namePattern}
```

creates a variable named `namePattern` inside the dynamic SQL context. The resulting value still passes through `#{namePattern}`, so it is bound via JDBC rather than spliced into SQL syntax.

`<bind>` helps avoid repeating the same value-building expression across places, yet it is not a business-validation layer. The service layer must still enforce keyword length, search scope, and whether overly broad queries are allowed.

Furthermore, parameter binding does not strip `%` and `_` of their wildcard meaning in `LIKE`. If a user inputs `%`, the pattern query can match broadly. If the API requires literal matching, design wildcard escaping and an `ESCAPE` clause supported by the database. That is a search-semantics requirement, distinct from preventing SQL syntax injection.

## 8. <set>: Updating Provided Fields

Scripts are not limited to `@Select`. With `@Update`, `<set>` adds `SET` and trims trailing commas from assignments:

```java
import org.apache.ibatis.annotations.Update;

@Update("""
    <script>
    UPDATE product
    <set>
      <if test="displayName != null">
        display_name = #{displayName},
      </if>
      <if test="unitPrice != null">
        unit_price = #{unitPrice},
      </if>
    </set>
    WHERE id = #{id}
    </script>
    """)
int updateFields(
        @Param("id") long id,
        @Param("displayName") String displayName,
        @Param("unitPrice") BigDecimal unitPrice);
```

This method sits in the mapper that already has the imports from the first example, with `Update` imported at the top of the file.

Protect the input contract at the service layer before calling the mapper:

```java
if (displayName == null && unitPrice == null) {
    throw new IllegalArgumentException("At least one field must be supplied");
}
if (displayName != null && displayName.isBlank()) {
    throw new IllegalArgumentException("displayName must not be blank");
}
if (unitPrice != null && unitPrice.signum() < 0) {
    throw new IllegalArgumentException("unitPrice must not be negative");
}

int affectedRows = mapper.updateFields(id, displayName, unitPrice);
```

If every branch inside `<set>` is skipped, `<set>` cannot invent a valid assignment. The SQL will lack the required update assignments. You can reject the input or skip the operation per API contract, rather than letting that happen accidentally in the database.

`WHERE id = #{id}` is kept fixed in the example so the update scope is always bounded. Do not place a unique identifier condition inside an optional branch if omitting it could update the entire table.

### Does null mean skip or set to NULL?

In the script above, `displayName = null` means do not update the name. It does not mean setting the column to SQL `NULL`.

If the API must distinguish "field omitted" from "field sent to clear the value", use a patch model with explicit presence tracking. A single nullable reference cannot express both meanings without an additional convention.

## 9. <trim> for Custom Trimming Rules

`<where>` and `<set>` cover common patterns. `<trim>` gives finer control over prefixes, suffixes, and strings to strip:

```xml
<trim prefix="WHERE" prefixOverrides="AND |OR ">
  <if test="categoryId != null">
    AND category_id = #{categoryId}
  </if>
  <if test="minPrice != null">
    AND unit_price &gt;= #{minPrice}
  </if>
</trim>
```

An equivalent form for updates can use:

```xml
<trim prefix="SET" suffixOverrides=",">
  <if test="displayName != null">
    display_name = #{displayName},
  </if>
  <if test="unitPrice != null">
    unit_price = #{unitPrice},
  </if>
</trim>
```

Whitespace in override patterns matters for matching what gets stripped. When `<where>` or `<set>` already expresses the intent, using them is usually clearer than a custom trim configuration.

## 10. XML Escaping Inside Java Strings

Scripts pass through two syntax layers: Java strings and the language driver's XML parser. Text blocks reduce double-quote escaping in Java, yet they do not remove XML validity requirements.

| Content to Express | Common Syntax Inside Script |
| --- | --- |
| Less-than `<` | `&lt;` |
| Less-than-or-equal `<=` | `&lt;=` |
| Greater-than `>` | `>` or `&gt;` in appropriate content |
| Ampersand `&` | `&amp;` when appearing as text in XML |

Example:

```xml
AND unit_price &lt;= #{maxPrice}
```

Once XML is parsed, the actual SQL contains `<=`, not the literal `&lt;=`.

CDATA can be used for an operator or SQL text snippet when appropriate, but never wrap dynamic tags themselves inside CDATA. If `<if>` sits inside CDATA, it becomes plain text instead of a dynamic element.

For static annotation SQL without `<script>`, do not mechanically apply XML escaping rules. Know how the language driver processes the string.

### Using string arrays with older Java versions

```java
@Select({
    "<script>",
    "SELECT id, display_name AS displayName, unit_price AS unitPrice",
    "FROM product",
    "<where>",
    "  <if test='categoryId != null'>",
    "    AND category_id = #{categoryId}",
    "  </if>",
    "</where>",
    "ORDER BY id",
    "</script>"
})
```

Each element is a piece of the same script, not a separate query. Place `<script>` at the very beginning of the script string passed to the language driver; avoid unintended leading characters or whitespace that prevent the string from being recognized as expected.

## 11. Keep Input Data Separate from SQL Structure

Dynamic SQL does not mean concatenating all values into strings. In this example:

```xml
<if test="categoryId != null">
  AND category_id = #{categoryId}
</if>
```

the developer controls the structure `AND category_id = ...`; the caller supplies only the bound value.

Do not change it to:

```xml
AND category_id = ${categoryId}
```

`${...}` performs text substitution and creates no JDBC parameter. With improperly controlled data, it can alter SQL syntax. Wrapping `${...}` in single quotes does not convert text substitution into parameter binding.

For structural elements like sort columns or certain condition types, write fixed SQL branches. OGNL expressions should also be declared in the mapper by developers, rather than building an arbitrary query language out of request strings.

## 12. Inspecting Generated SQL and Execution Results

Verify both the generated structure and database behavior. A Java interface compiling successfully does not prove every script branch emits valid SQL.

A test matrix for the search example:

| Input | What to Verify |
| --- | --- |
| All filters null | No empty `WHERE`; query scope matches contract |
| Only `categoryId` | One condition and one bound parameter |
| Only `minPrice = 0` | Filter is still added because 0 is a valid value |
| Both min and max | Two conditions in expected order and bound values |
| Null or blank keyword | No `LIKE` condition added |
| Keyword with single quote | Bound as data |
| Null or empty ID list | Returns empty result per policy, does not scan full table |
| Multi-ID list | Enough placeholders, no missing separators |
| Update one field | No trailing comma before `WHERE` |
| Update zero fields | Handled per policy before reaching SQL |

You can use `MappedStatement.getBoundSql(...)` to inspect the SQL shape and parameter mappings for each branch without executing the query. When constructing a parameter map manually for such checks, keys must match the names the script uses.

Inspecting `BoundSql` does not replace integration testing: it does not prove SQL is valid for your dialect, JDBC types, or real schema. For critical branches, call the mapper against an appropriate database and assert returned data or affected row counts.

When logging is enabled, read both the SQL and parameter values together when diagnosing. Do not infer an error merely from seeing `?` in SQL logs; placeholders are the normal output of parameter binding.

## 13. Common Errors

| Symptom | What to Check |
| --- | --- |
| `<if>` not processed as expected | Missing or misplaced opening `<script>`, or different language driver in use |
| XML parse error | Unescaped `<` or `&`, unclosed tag, invalid XML attribute |
| Parameter not found | Name in OGNL or `#{...}` mismatches `@Param` and property paths |
| `WHERE AND ...` | Manual condition concatenation or malformed `<where>` structure |
| `IN ()` or dangling `IN` | Empty collection not handled at the right structural level |
| `UPDATE` without assignments | All `<set>` branches skipped with no input guard |
| Query returns too much data | Filter accidentally skipped or default scope too broad |
| SQL valid, logic wrong | Missing `AND`/`OR` parentheses, wrong NULL comparisons, or unclear wildcard semantics |

If `minPrice` exceeds `maxPrice`, the script can still generate valid SQL that returns empty results. The service layer should decide whether to reject inverted ranges or allow empty sets; the language driver does not enforce that rule automatically.

## 14. When Should You Move Out of Annotation Scripts?

Annotation scripts work well while the SQL and branches stay short enough to read alongside the mapper method. Once you must trace many nested `<choose>`, `<foreach>`, condition groups, and complex mappings, putting everything inside annotations hurts reviewability.

At that stage, move to XML mappers to organize SQL fragments and result maps, or use a SQL provider when generating SQL in Java fits the project. Regardless of format, the same requirements apply: clear parameter names, defined SQL `NULL` semantics, explicit policies for empty collections, guarded update scopes, and proper data binding.

A good script emits valid SQL for every permitted input branch while keeping a crisp boundary between application-controlled query structure and caller-supplied data values.