# Diagnosing Provider Method Lookup Errors and Invalid SQL Output

A mapper command using an SQL Provider passes through multiple stages: resolving the provider method, invoking the method to get SQL, building parameter binding metadata, executing JDBC, and mapping results. Errors at each stage need to be addressed at the corresponding contract.

An effective diagnostic approach is to identify which step succeeded, take a small reproducible input sample, and cross-check the annotation, provider signature, and actual SQL together. Do not edit SQL when MyBatis cannot even find the method yet, and do not rename the provider when the real error is database syntax.

## 1. Categorizing errors by stage

```text
Register mapper
    -> Resolve provider class and method
    -> Invoke provider with input
    -> Receive SQL and process language driver
    -> Build BoundSql, bind parameters
    -> JDBC execution
    -> Map results
```

| Stage | Example error | Evidence to collect |
| --- | --- | --- |
| Provider linking | Wrong `method`, non-public method, multiple candidates with same name | Annotation and actual method signatures |
| Invoking provider | Cannot instantiate, wrong parameters, exception in method body | Cause chain and minimal input |
| Generating SQL | Returns null/empty, invalid XML script | Exact SQL value returned by provider for that input |
| Parameter binding | Misnamed placeholder, quotes around placeholder | `BoundSql`, parameter mappings, and mapper parameters |
| JDBC | Wrong dialect, invalid table/column name, invalid SQL clause | Final SQL, error from driver/database |
| Result mapping | Wrong return type, missing result mapping | Projection and target object type |

Outermost exceptions may be MyBatis exceptions or exceptions translated by Spring. Specific names and wrapping vary by integration layer; read inner causes rather than relying solely on the first line of the stack trace.

## 2. A working example as a baseline

The following example returns a list of product IDs, keeping the focus on the provider without DTO complexity.

Mapper:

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
            @Param("minPrice") BigDecimal minPrice);
}
```

Provider:

```java
package example.persistence;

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

        sql.append("ORDER BY id");
        return sql.toString();
    }
}
```

Three contracts are present together:

1. `type` and `method` point to a single public static SQL-providing method.
2. The names `categoryId` and `minPrice` align across `@Param`, the map in the provider, and placeholders.
3. The SQL has a complete base statement, even when no filters are added.

In the example, all-null filters mean reading all IDs. If the application does not permit that scope, reject the input or add limits per contract; do not silently change policy just to avoid an SQL error.

## 3. Provider method not found

Suppose the annotation says:

```java
@SelectProvider(type = ProductSqlProvider.class, method = "searchProducts")
```

while the class only has:

```java
public static String findIds(Map<String, Object> parameters) {
    // SQL-building part.
    return "SELECT id FROM product";
}
```

This is a linking error. Java can still compile because `method` is a string; the compiler does not verify whether that string matches a method name in the provider. MyBatis performs the method lookup when building statement configuration.

Points to check:

| Checkpoint | Right example |
| --- | --- |
| Class in `type` | `ProductSqlProvider.class` |
| Method exists in class | `findIds` |
| Name in annotation | `method = "findIds"` |
| Visibility | `public` |
| SQL return type | `String` is the clearest choice |

Do not put the fully qualified class name into `method`:

```java
method = "example.persistence.ProductSqlProvider.findIds"
```

`type` already specifies the class; `method` normally takes only the method name to look up inside that class.

A `private static String findIds(...)` method does not satisfy the contract for locating a public provider method. Also ensure the provider class is present on the deployed application's classpath; code existing in the project does not guarantee the final artifact packaged it properly.

## 4. Method exists but is not a valid candidate

### Incompatible return type

The provider needs to supply SQL in text form. Use:

```java
public static String findIds(Map<String, Object> parameters)
```

Do not use:

```java
public static ProductView findIds(Map<String, Object> parameters)
```

The provider does not return mapped query results. Those results are only constructed after SQL executes.

Declaring a method returning `Object` that happens to return a `String` at runtime is also not a good declaration: method selection checks the declared signature, not just the runtime value a method might return. `String` directly satisfies the text SQL contract and makes intent clearest.

### Multiple overloads with the same name

If the class has two public methods with the same name that are both SQL-providing candidates:

```java
public static String findIds() {
    return "SELECT id FROM product";
}

public static String findIds(Map<String, Object> parameters) {
    return "SELECT id FROM product";
}
```

MyBatis may report that it cannot uniquely identify the method to use. Do not assume it resolves overloads like the Java compiler based on the mapper method signature.

Use distinct names such as `findAllIds` and `findIdsByFilter` and update annotations for each purpose. If using a custom resolver mechanism, inspect that resolver's exact rules instead of guessing from names.

## 5. Provider or resolver instantiation errors

With instance methods, MyBatis needs to instantiate the provider object using its active mechanism. A public no-argument constructor is a clear structure for ordinary instance providers.

Situations to check:

- The class only has constructors taking services or a `DataSource`.
- The constructor is not accessible.
- The constructor itself throws an exception.
- The provider is a non-static inner class needing an enclosing instance.

Do not assume `type = SomeProvider.class` will fetch a Spring bean with dependency injection applied. Default providers do not share the same lifecycle contract as a Spring-managed service.

A simple option when no state is needed is using a `public static` method and declaring `method` explicitly, as in the opening example. Then MyBatis does not need to instantiate an instance to call the static method.

However, if you omit `method` and use a provider implementing `ProviderMethodResolver`, MyBatis may still need to instantiate the resolver object first to pick the method. In that case, having a static final SQL method does not mean a private constructor is always suitable.

## 6. Omitting method and naming-convention errors

When using the default `ProviderMethodResolver` to pick a method by the mapper method's name, a rename can break the link:

```text
Before:
    Mapper.findIds
    Provider.findIds

After renaming only the mapper:
    Mapper.searchIds
    Provider.findIds
```

If the mapper does not explicitly declare `method`, name-based resolution may no longer find a matching method. A unit test calling `Provider.findIds(...)` directly still passes because it bypasses the resolver.

The fix is restoring convention consistency or declaring `method` explicitly. Do not simply add near-duplicate overloads hoping the error goes away.

## 7. Provider is called, but its body throws an exception

A "provider invocation failed" error can originate from the Java logic itself:

```java
parameters.get("minPrice").toString();
```

If the value is null, this line fails before returning SQL. Similarly, wrong casts can throw `ClassCastException`, and out-of-bounds list access causes index errors.

With a parameter map built from `@Param` annotations, use the exact keys. MyBatis's internal map may throw an error when accessing a non-existent key; a misspelled key should not be treated as a valid parameter with a null value.

Example:

```text
Mapper has @Param("categoryId")
Provider reads parameters.get("category")
```

A unit test creating its own `HashMap` might simply get null for the wrong key and skip the filter. When running the real mapper, MyBatis's parameter map may throw a parameter-lookup error. This is why testing through the mapper is needed in addition to calling the provider directly.

Capture the exact reproducing input, set a breakpoint at the corresponding Java branch, or call the provider method with minimal data. Once the error in the method body is clear, fix that logic before analyzing SQL syntax.

## 8. Provider returns null, empty string, or only a fragment

Every allowed branch of a provider must return a complete SQL statement or explicitly reject the input. The following return values do not validly mean "run nothing":

```java
return null;
```

```java
return "";
```

```java
return "WHERE category_id = #{categoryId}";
```

Null SQL can cause SQL-source construction to fail; empty strings or incomplete fragments can fail when preparing or executing the statement. The exact timing and exception class depend on the processing path, but the root cause remains that the return-value contract was not met.

If a required input is missing, reject it explicitly:

```java
if (parameters.get("categoryId") == null) {
    throw new IllegalArgumentException("categoryId is required");
}
```

If the input is valid and the query should return nothing, build a complete SQL statement with a non-matching condition per policy, such as `WHERE 1 = 0`. Do not use an empty string as a substitute signal for an empty result.

## 9. SQL breaks only for certain combinations of conditions

A dynamic provider may work when all filters have values yet break when one branch is omitted.

| Generated SQL | Common bug |
| --- | --- |
| `SELECT id FROM product WHERE` | Always appends `WHERE` with no conditions |
| `SELECT id FROM product WHERE AND category_id = ?` | Appends wrong conjunction on the first condition |
| `SELECT id FROM productAND category_id = ?` | Missing space during string concatenation |
| `... id IN ()` | No empty-collection policy |
| `... id IN` | Skips loop body while keeping outer structure |
| `UPDATE product SET WHERE id = ?` | No fields updated |
| `UPDATE product SET name = ?, WHERE id = ?` | Trailing comma before `WHERE` |

To fix this, build an input matrix and inspect the statement for every branch instead of testing only a "full" case. You can use an SQL builder or `<where>`, `<set>`, `<foreach>` constructs in an appropriate script to manage conjunctions and delimiters, though empty-input policies still need to be defined.

For write commands, an omitted filter can also produce valid SQL that affects too wide a scope. Therefore, beyond syntax, verify that mandatory identifying conditions are always preserved per the operation contract.

## 10. Distinguishing XML errors from SQL errors

A provider can return plain SQL or a script for an appropriate language driver. The two forms have different rules.

### Plain SQL

```java
return "SELECT id FROM product WHERE unit_price <= #{maxPrice}";
```

Here there is no XML script, so the `<=` operator is plain SQL.

### XML script

```java
return "<script>"
        + "SELECT id FROM product "
        + "<where>"
        + "<if test='maxPrice != null'>"
        + "AND unit_price &lt;= #{maxPrice} "
        + "</if>"
        + "</where>"
        + "</script>";
```

With the default XML language driver, script content must be valid XML. The `<` in the operator is escaped as `&lt;` so the parser recognizes it properly.

If returning plain SQL with `&lt;=` left intact, the database will not automatically understand it as `<=`. Conversely, if returning an XML script with an unescaped `<` in the wrong place, an error may occur during XML parsing before JDBC runs.

When seeing parser errors about tags, characters, or XML structure, check the script layer. When the driver reports a syntax error at an SQL token, inspect the final SQL after language-driver processing. Do not conflate the two syntax layers into the same issue.

## 11. SQL looks valid but binds wrongly

### Misnamed placeholder

```text
Mapper: @Param("minPrice")
SQL:    unit_price >= #{price}
```

The converted SQL may look fine with `?`, yet MyBatis has no parameter named `price` to bind. Fix the name consistency instead of replacing `?` with a directly concatenated value.

### Quotes around placeholder

Do not write:

```sql
WHERE display_name = '#{name}'
```

MyBatis builds a parameter mapping for the placeholder, yet the SQL can become a literal `'?'` instead of a bind position recognized by JDBC. Consequences can include parameter-index errors or wrong results depending on driver handling.

Proper form:

```sql
WHERE display_name = #{name}
```

Similarly, do not write `LIKE '%#{keyword}%'`. Prepare a pattern as a parameter, or use an explicitly designed pattern-building approach, and bind with `LIKE #{namePattern}`.

### Placeholder pointing to a local variable

A variable created solely inside the provider does not automatically exist in mapper parameters:

```java
String normalizedName = "keyboard";
return "SELECT id FROM product WHERE display_name = #{normalizedName}";
```

Provide the value through an appropriate parameter contract; do not expect MyBatis to read Java local variables from the provider.

## 12. Using BoundSql to inspect at the right point

Once you have a `Configuration` containing the mapper, you can extract SQL and parameter mappings without running JDBC yet:

```java
java.util.Map<String, Object> parameters = new java.util.HashMap<>();
parameters.put("categoryId", 10L);
parameters.put("minPrice", new java.math.BigDecimal("100000"));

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

Expected output for the opening example:

```sql
SELECT id FROM product WHERE 1 = 1
AND category_id = ?
AND unit_price >= ?
ORDER BY id
```

Properties to bind in order:

```text
categoryId
minPrice
```

If an error occurs during mapper registration before obtaining `MappedStatement`, resolve provider linking first. If `getBoundSql` fails, check the provider, language driver, and parameter names. If `BoundSql` is valid but execution fails, move on to driver, schema, binding types, and SQL dialect.

Test with a configuration matching the application, especially when custom language drivers or TypeHandlers are present. A minimal `Configuration` may not reproduce all real-environment behaviors.

## 13. Structurally valid SQL can still be invalid for the database

The following errors are not fixed by renaming the provider method:

- Table or column name does not exist in the connected schema.
- Pagination syntax does not match the current database engine.
- A name used as an identifier is a reserved keyword needing dialect handling.
- Comparison or bound value is incompatible with column type.
- Connection points to a different schema than the one used when testing queries manually.

Verify the connection URL, schema, and actual SQL used by the application. If testing in an SQL tool, use the same database engine and properly typed representative values. A query running on a different DBMS does not prove the SQL is valid in the deployment environment.

Do not "fix" a binding error by concatenating data into SQL as a quick workaround and leaving it there. That alters the very mechanism under test and can introduce new issues.

## 14. Workflow for reproducing and fixing errors

1. Record the exact mapper method, inputs, and timing of the error.
2. Read the cause chain to identify the earliest failing stage.
3. Check the provider's `type`, `method`, visibility, and return type.
4. If using an instance or resolver, verify instantiation requirements.
5. Capture the SQL returned by the provider for the exact failing input.
6. Inspect `BoundSql`, bound parameter names, and order.
7. Run mapper tests against an appropriate database.
8. Add a regression test for the branch that failed.

Keep evidence small enough to expose the cause: one annotation, one provider method, one parameter set, and one final SQL statement. Only widen investigation to plugins or other configuration when these parts are verified right and the error persists.

## 15. Regression test matrix

| Group | Cases to cover |
| --- | --- |
| Linking | Mapper registers cleanly and calls the right provider method |
| No filters | Complete SQL and scope matching contract |
| Single filter | No missing spaces or misplaced leading `AND` |
| Multiple filters | Conditions combine cleanly, placeholders complete and in order |
| Boundary values | `0`, strings with quotes, null values per policy |
| Collections | Null, empty, single element, and multiple elements |
| Write operations | No updated fields, mandatory identifying conditions, and affected row count |
| Naming conventions | Renaming mapper/provider keeps resolver or annotation synchronized |

Direct provider tests verify SQL-building branches. Tests through the mapper verify linking, parameter passing, and JDBC coordination. Pick both according to what changed, rather than checking only that Java compiles.

Diagnosing providers is a process of narrowing errors down at each boundary: which method was chosen, what SQL was returned, which values were bound, and how the database responded. Keeping that evidence separate turns method-lookup errors and invalid-SQL errors into concrete issues that can be reproduced and fixed in the right place.
