# Separating SQL Structure from Bound Parameter Values

When writing an SQL Provider, the application can use Java to choose conditions, joins, and sort orders. However, generating SQL structure does not mean putting every input value into the SQL string. Structure is controlled by the application; data values should be bound using `#{...}` so MyBatis and JDBC handle them.

This boundary keeps statements syntactically valid, preserves data types, and prevents external data from being interpreted as part of the SQL statement.

## 1. Structure and values are two different kinds of input

Consider the query:

```sql
SELECT id
FROM product
WHERE category_id = #{categoryId}
  AND unit_price >= #{minPrice}
ORDER BY unit_price ASC, id ASC
```

| Part | Which category? | How it is controlled |
| --- | --- | --- |
| `product` | Table name in SQL structure | Defined in code or selected from an allowed set |
| `category_id`, `unit_price` | Column names | Defined in query structure |
| `>=`, `AND` | Operators and conjunctions | Selected by SQL-building logic |
| `ASC` | Sort direction | Selected from fixed syntax fragments |
| Value of `categoryId` | Data | Bound via `#{categoryId}` |
| Value of `minPrice` | Data | Bound via `#{minPrice}` |

A JDBC placeholder represents a value, not an arbitrary SQL grammar fragment. You cannot handle every kind of input simply by placing it inside `#{...}`.

For example, `ORDER BY #{columnName}` does not mean substituting a column name. It binds a value at an expression position and may sort by a constant or be rejected by the database engine. Column names need to be chosen via separate structural logic.

## 2. Pipeline from provider to JDBC

A provider should return SQL still containing MyBatis placeholders:

```java
return "SELECT id FROM product WHERE category_id = #{categoryId}";
```

MyBatis processes it next:

```text
SQL from provider:
    WHERE category_id = #{categoryId}

SQL sent to PreparedStatement:
    WHERE category_id = ?

Bound value:
    categoryId = 10L
```

The provider does not need to call `PreparedStatement.setLong` itself. Nor does it need to open a connection itself to execute the statement being built. The Mapper, MyBatis, TypeHandler, and JDBC coordinate those steps.

Do not simply return SQL containing `?` and expect MyBatis to automatically know which parameter each question mark corresponds to. With the standard placeholder mechanism, `#{...}` creates parameter mapping metadata so MyBatis binds the right values.

## 3. Complete example: optional conditions, IN, and sorting

This example uses Java 17, with table `product` having `id`, `category_id`, and `unit_price`. The method returns only a list of IDs to stay focused on structure and bound values.

### Allowed sort set

```java
package example.persistence;

public enum ProductSort {
    ID_ASC,
    PRICE_ASC,
    PRICE_DESC
}
```

### Mapper

```java
package example.persistence;

import java.math.BigDecimal;
import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.SelectProvider;

public interface ProductMapper {

    @SelectProvider(type = ProductSqlProvider.class, method = "findIds")
    List<Long> findIds(
            @Param("categoryId") Long categoryId,
            @Param("minPrice") BigDecimal minPrice,
            @Param("ids") List<Long> ids,
            @Param("sort") ProductSort sort);
}
```

### Provider

```java
package example.persistence;

import java.util.List;
import java.util.Map;

public final class ProductSqlProvider {

    private ProductSqlProvider() {
    }

    public static String findIds(Map<String, Object> parameters) {
        StringBuilder sql = new StringBuilder();
        sql.append("SELECT id FROM product WHERE 1 = 1 ");

        if (parameters.get("categoryId") != null) {
            sql.append("AND category_id = #{categoryId} ");
        }
        if (parameters.get("minPrice") != null) {
            sql.append("AND unit_price >= #{minPrice} ");
        }

        List<?> ids = (List<?>) parameters.get("ids");
        if (ids != null) {
            if (ids.isEmpty()) {
                sql.append("AND 1 = 0 ");
            } else {
                sql.append("AND id IN (");
                for (int index = 0; index < ids.size(); index++) {
                    if (index > 0) {
                        sql.append(", ");
                    }
                    sql.append("#{ids[").append(index).append("]}");
                }
                sql.append(") ");
            }
        }

        ProductSort sort = (ProductSort) parameters.get("sort");
        if (sort == null) {
            sort = ProductSort.ID_ASC;
        }

        switch (sort) {
            case PRICE_ASC:
                sql.append("ORDER BY unit_price ASC, id ASC");
                break;
            case PRICE_DESC:
                sql.append("ORDER BY unit_price DESC, id ASC");
                break;
            default:
                sql.append("ORDER BY id ASC");
        }

        return sql.toString();
    }
}
```

The provider uses inputs to decide whether to add each condition. ID and price values are not concatenated into SQL. The loop only concatenates program-generated indices to form placeholder paths such as `#{ids[0]}`.

The name `ids` comes from `@Param("ids")`; each value in the list is retrieved by MyBatis by index during binding.

For the call:

```java
mapper.findIds(
        10L,
        new java.math.BigDecimal("100000"),
        java.util.List.of(3L, 7L),
        ProductSort.PRICE_ASC);
```

the provider's SQL looks like:

```sql
SELECT id FROM product WHERE 1 = 1
AND category_id = #{categoryId}
AND unit_price >= #{minPrice}
AND id IN (#{ids[0]}, #{ids[1]})
ORDER BY unit_price ASC, id ASC
```

Corresponding JDBC SQL:

```sql
SELECT id FROM product WHERE 1 = 1
AND category_id = ?
AND unit_price >= ?
AND id IN (?, ?)
ORDER BY unit_price ASC, id ASC
```

The bound values in order are `10L`, `100000`, `3L`, and `7L`, matching the placeholder order in the statement.

## 4. Collection policy is part of the contract

In the example:

| Value of `ids` | Chosen meaning |
| --- | --- |
| `null` | Do not apply the ID filter |
| Empty list | No IDs were requested; result must be empty |
| Non-empty | Restrict to the provided IDs |

The empty-list branch generates `AND 1 = 0`. Simply omitting the `IN` condition could accidentally turn an empty input into reading all products. Generating `IN ()` may be invalid SQL for the database.

This is an illustrative policy; another API might reject an empty list in the service layer. What matters is that the behavior is decided intentionally, rather than emerging accidentally from string concatenation.

The service layer should also decide whether null elements are accepted. Usually, for an ID list used in filtering, all elements should be required to be valid IDs. Large numbers of elements can also hit the bind parameter limit of the DBMS or driver, requiring a more suitable query strategy.

A safely bound list can still be unsuitable for performance or semantics. Parameter binding solves how values are passed, not input design.

## 5. Why not concatenate values directly?

The following mixes data into syntax:

```java
sql.append("AND display_name = '")
   .append(parameters.get("displayName"))
   .append("' ");
```

A name such as `Bàn phím O'Key` already contains a single quote. Manually adding quotes around strings is not enough to guarantee valid SQL, and injected data can alter the query structure.

The proper way is:

```java
sql.append("AND display_name = #{displayName} ");
```

with `displayName` as an appropriately named mapper parameter.

Manually replacing quotes with `replace` is not a general substitute for parameter binding. It easily depends on dialect, data types, and SQL context. For regular data, let the driver handle values via JDBC.

The same applies to decimals, dates/times, Unicode strings, and binary data. Turning everything into SQL strings can also lose type information or produce inappropriate formatting.

## 6. ${...} is still text substitution when using providers

Do not return SQL like:

```java
return "SELECT id FROM product WHERE display_name = '${name}'";
```

A provider does not disable MyBatis's `${...}` mechanism. It remains text substitution, not parameter binding. Surrounding single quotes do not make it a safe JDBC placeholder.

Use instead:

```java
return "SELECT id FROM product WHERE display_name = #{name}";
```

Also do not use `${sort}` with request data just because column names cannot be bound. The column-name problem must be solved by structural selection from an allowed set, such as the `ProductSort` enum and fixed `ORDER BY` fragments in the example.

## 7. Allowlists control structure

An API might receive the string `PRICE_ASC`. The request-mapping layer should map it to a known choice, after which the provider picks the corresponding SQL fragment.

```text
API input
    -> Validated value / enum
    -> A fixed branch in provider
    -> Application-defined ORDER BY
```

Do not allow arbitrary strings to become table names, column names, operators, or condition snippets. Overly flexible structure is hard to guarantee even when individual values are bound.

If the system needs to select tables by a rule such as partitioning or tenant, the mapping rule must be controlled by the application with a clear set of valid names. Never put raw table names supplied by a request into SQL.

The `id` column as a secondary criterion in price sorting makes order deterministic when multiple rows have the same price. How SQL `NULL` values are ordered can vary across database systems; if it affects the API, define it explicitly per dialect in use.

## 8. Values computed inside a provider do not automatically become bound parameters

Consider the Java snippet:

```java
String namePattern = "%" + keyword + "%";
return "SELECT id FROM product WHERE display_name LIKE #{namePattern}";
```

If `namePattern` is only a local variable in the provider and is not in the parameter object used by MyBatis, the placeholder will not automatically find that variable. MyBatis does not read local variables on the provider's Java stack.

You can prepare the pattern in the calling layer and pass it as a mapper parameter:

```java
@SelectProvider(type = NameSqlProvider.class, method = "findIdsByName")
java.util.List<Long> findIdsByName(
        @Param("namePattern") String namePattern);
```

Corresponding provider:

```java
public static String findIdsByName() {
    return "SELECT id FROM product "
            + "WHERE display_name LIKE #{namePattern} ORDER BY id";
}
```

In this example, `NameSqlProvider` is an application-defined class containing the method above. The service layer builds `namePattern` and calls the mapper with that value. Another approach is using `<bind>` in a script processed by an appropriate language driver; the source of the bound variable should be clearly designed.

Parameter binding keeps the pattern as data, but `%` and `_` still act as wildcards in `LIKE`. If the API requires matching literal characters, apply wildcard escaping rules per the database system rather than just binding the string and assuming exact search.

## 9. NULL requires a structural decision

The following two clauses do not mean the same thing:

```sql
unit_price = #{price}
```

```sql
unit_price IS NULL
```

If you bind `price = null` into an `=` comparison, SQL does not automatically convert that comparison to `IS NULL`. In SQL's three-valued logic, comparing against `NULL` does not behave like a regular equality check for selecting rows.

The provider needs to choose according to the contract:

| Input meaning | Structure to generate |
| --- | --- |
| Do not filter by price | Omit the price condition |
| Find price equal to a specific number | `unit_price = #{price}` |
| Find rows without a price | `unit_price IS NULL` |

Therefore, a single nullable variable is not always enough to represent every choice. A mode field or filter that clearly distinguishes all three states may be needed.

Specifying `#{price,jdbcType=DECIMAL}` helps identify the JDBC type when binding in the relevant context; it does not change the `=` operator into `IS NULL` and does not turn `NULL` into `0`.

## 10. SQL builder does not replace binding boundaries

You can use `org.apache.ibatis.jdbc.SQL` to organize structure:

```java
org.apache.ibatis.jdbc.SQL sql = new org.apache.ibatis.jdbc.SQL();
sql.SELECT("id");
sql.FROM("product");
sql.WHERE("category_id = #{categoryId}");
sql.ORDER_BY("id");
return sql.toString();
```

The builder manages clauses and conjunctions. If you replace the `WHERE` line with a string that concatenates user data, the problem still exists. The builder does not parse every fragment to separate structure from data needing binding.

Conversely, using `StringBuilder` is not inherently wrong. The full example earlier still keeps values in placeholders and only appends controlled syntax fragments. Evaluate how the statement is constructed rather than looking solely at the name of the string-building tool.

## 11. Inspecting SQL and parameter mappings with BoundSql

Once the mapper is registered, you can inspect the statement MyBatis prepares without running JDBC yet:

```java
org.apache.ibatis.session.Configuration configuration =
        new org.apache.ibatis.session.Configuration();
configuration.addMapper(ProductMapper.class);

java.util.Map<String, Object> parameters = new java.util.HashMap<>();
parameters.put("categoryId", 10L);
parameters.put("minPrice", new java.math.BigDecimal("100000"));
parameters.put("ids", java.util.List.of(3L, 7L));
parameters.put("sort", ProductSort.PRICE_ASC);

org.apache.ibatis.mapping.MappedStatement statement =
        configuration.getMappedStatement(
                "example.persistence.ProductMapper.findIds");
org.apache.ibatis.mapping.BoundSql boundSql =
        statement.getBoundSql(parameters);

System.out.println(boundSql.getSql());
for (org.apache.ibatis.mapping.ParameterMapping mapping
        : boundSql.getParameterMappings()) {
    System.out.println(mapping.getProperty());
}
```

With the inputs above, the properties in parameter mappings in order are:

```text
categoryId
minPrice
ids[0]
ids[1]
```

The SQL in `BoundSql` contains `?`, while the property paths show where MyBatis will retrieve values from. This is concrete evidence that values are not merely concatenated as SQL text.

This check uses a map whose keys match the mapper parameter names to evaluate the statement. An integration test is still needed to call the real mapper to confirm mapper parameter forwarding, driver type binding, and database behavior.

## 12. Tests you should have

| Case | What to verify |
| --- | --- |
| Name with single quote | Value is handled as data, does not break syntax |
| String resembling an SQL snippet | Remains an ordinary search value |
| Minimum price equals 0 | Filter is not dropped by truthiness checks |
| Null list | Does not apply ID filter per contract |
| Empty list | Does not turn into a full-table scan |
| Multi-ID list | Each element has its own placeholder, in order |
| Sort choice | Generates only defined `ORDER BY` fragments |
| Request to find SQL NULL | Uses `IS NULL` per filter mode, does not rely on `= NULL` |

For the same query shape, changing the `categoryId` value should preserve the SQL structure and change only the bound value. When the number of `IN` elements or an optional branch changes, the SQL structure can legitimately change.

Stable structure can support prepared statement usage and driver/database plan caching, though it does not automatically guarantee an optimal plan. You still need to measure real queries, examine indexes, and check data distribution.

## 13. Common mistakes

| Practice | Problem |
| --- | --- |
| Concatenating numbers or strings into SQL merely after superficial validation | Easily mixes structure and data; loses benefits of typed binding |
| Manually escaping quotes for all data | Not a general solution across types and dialects |
| Using `#{columnName}` for a column name | Placeholders are values, not identifiers |
| Using `${sort}` with request strings | Substitutes text into SQL structure outside controlled set |
| Returning `IN (#{ids})` with a plain `List` | Does not auto-expand into one placeholder per element |
| Creating local `namePattern` and using `#{namePattern}` | Local variables are not automatically in mapper parameters |
| Binding null to `= #{value}` to find null columns | Wrong SQL NULL semantics |
| Testing only the SQL string returned by provider | Does not confirm parameter mapping and actual binding |

When binding errors occur, check `@Param` names, placeholder paths, and the parameter object used by MyBatis. When a query returns wrong results even though binding succeeds, review condition logic, null policies, and the set of structural choices.

## 14. Applying the principles to existing providers

For every piece appended to SQL, identify whether it is a syntax fragment chosen by the application or a data value. Keep syntax fragments in explicit choices; move data values to placeholders whose names match the mapper.

Next, verify cases that easily alter scope: empty collections, absent filters, null-lookup requests, and invalid sort choices. Finally, verify both `BoundSql` and results from the real mapper.

A properly organized SQL Provider does not need to do JDBC's job itself. It builds intentional statement structure, while values flow through MyBatis's parameter contract to be bound with the right types in the right positions.
