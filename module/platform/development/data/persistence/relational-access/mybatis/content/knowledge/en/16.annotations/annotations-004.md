# Declaring Mappings with @Results and @Result

SQL specifies what data is read; result mapping specifies where that data goes in Java objects. In MyBatis, `@Results` and `@Result` let you describe this contract directly on a mapper method, especially when column names differ from property names or when data types and relationships must be configured explicitly.

This lesson uses product queries to clarify single-row mapping, mapping reuse, and handling differences between SQL structure and object structure.

## 1. Distinguishing SQL from Result Mapping

Suppose the `product` table has these columns:

```text
id
category_id
display_name
unit_price
```

Meanwhile, the Java object has these properties:

```text
id
displayName
unitPrice
```

The properties that actually need mapping are `id`, `displayName`, and `unitPrice`. `display_name` and `displayName` express the same piece of information but do not share the same name. Without an alias, an appropriate automatic mapping rule, or explicit configuration, the application may receive an object whose expected properties remain unset.

You can picture the mapping like this:

```text
ResultSet                          ProductView
---------                          -----------
id                ------------->  id
display_name      ------------->  displayName
unit_price        ------------->  unitPrice
```

`@Select` provides the SQL; `@Results` holds the set of rules; each `@Result` describes one rule for reading a column into a property or loading an association.

## 2. Complete Example with a JavaBean

Result-receiving object:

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

Mapper:

```java
package example.persistence;

import example.model.ProductView;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.Select;

public interface ProductMapper {

    @Select("""
        SELECT id, display_name, unit_price
        FROM product
        WHERE id = #{id}
        """)
    @Results(id = "productViewMap", value = {
        @Result(id = true, column = "id", property = "id"),
        @Result(column = "display_name", property = "displayName"),
        @Result(column = "unit_price", property = "unitPrice")
    })
    ProductView findById(@Param("id") long id);
}
```

The example uses text blocks, available since Java 15. If the project uses an older version, the SQL can be replaced by concatenated strings or a string array inside `@Select`.

When the query returns a row, MyBatis reads the `display_name` column and assigns its value to the `displayName` property. For this JavaBean, the corresponding setter is `setDisplayName`. MyBatis can access properties via reflection, yet providing a clear JavaBean makes the mapping contract and object usage easier to understand.

In this example, MyBatis can infer that `unitPrice` has type `BigDecimal` from the Java model. Not every `@Result` needs `javaType` or `jdbcType` declared again.

## 3. Two Different Kinds of id

In the same example, the word `id` appears in two places:

```java
@Results(id = "productViewMap", value = {
    @Result(id = true, column = "id", property = "id")
})
```

They have different meanings:

| Declaration | Meaning |
| --- | --- |
| `@Results(id = "productViewMap")` | Names the entire result map so it can be referenced and reused |
| `@Result(id = true, ...)` | Marks this property as an identifier component of the mapped object |
| `column = "id"` | Column name or column label in the query result |
| `property = "id"` | Java property name receiving the value |

`id = true` does not create a primary key on the table, does not add `DISTINCT`, does not limit the row count, and does not automatically deduplicate elements in a flat result list. It supplies identity metadata for the result-mapping mechanism, which is especially meaningful when MyBatis organizes objects in nested mappings.

Row uniqueness in the query is still governed by SQL and database constraints. If an object has a composite key, multiple `@Result` entries corresponding to the key components can be marked with `id = true`.

## 4. Key Attributes of @Result

| Attribute | What It Does | When to Pay Attention |
| --- | --- | --- |
| `column` | Specifies the column or alias read from `ResultSet` | Must match the actual SQL projection |
| `property` | Specifies the property on the result object | Not the column name or full setter name |
| `id` | Marks an identifier component | Should reflect the key identifying the object |
| `javaType` | Explicitly specifies the Java type for mapping | Useful when type inference is insufficient, such as certain map targets |
| `jdbcType` | Explicitly specifies the JDBC type for data-handling selection | Not a way to replace `NULL` with a default |
| `typeHandler` | Chooses the converter between JDBC and Java | Used when types or storage conventions need custom handling |
| `one` | Configures mapping of a single related object | Typically used with `@One` and a related query |
| `many` | Configures mapping of a collection of related objects | Typically used with `@Many` and a related query |

The `property` attribute typically uses a name like `displayName`, not `setDisplayName` and not `display_name` if the Java model has no such property.

Do not fill in every attribute just to make a mapping look complete. Declare what is needed to define the contract accurately, and let MyBatis infer standard data types from the model.

## 5. column References the Column Label of the Query Result

A mapping is defined for the shape of the result, not just the underlying base table.

Example query using aliases to avoid name collisions in a join:

```java
@Select("""
    SELECT p.id AS product_id,
           p.display_name AS product_name,
           p.unit_price AS product_price
    FROM product p
    JOIN category c ON c.id = p.category_id
    WHERE c.code = #{categoryCode}
    ORDER BY p.id
    """)
@Results(id = "aliasedProductMap", value = {
    @Result(id = true, column = "product_id", property = "id"),
    @Result(column = "product_name", property = "displayName"),
    @Result(column = "product_price", property = "unitPrice")
})
java.util.List<ProductView> findByCategoryCode(
        @Param("categoryCode") String categoryCode);
```

Under typical MyBatis configuration using column labels, `column` must take `product_id`, `product_name`, `product_price`. Do not use `p.id`, because that is a SQL expression rather than the column label produced in the result.

When joining, list columns explicitly and assign unique aliases rather than using `SELECT *`. Two tables both having `id` or `name` columns can make reading results ambiguous. `@Result` does not guess the source table of a duplicate label.

If the `useColumnLabel` setting has been changed from its default, verify actual driver and projection behavior. In most typical mappers, keeping column labels clear and consistent is easy to control.

## 6. Reusing Mappings with @ResultMap

After naming `productViewMap`, another method in the same mapper can reuse it:

```java
import java.util.List;
import org.apache.ibatis.annotations.ResultMap;

@Select("""
    SELECT id, display_name, unit_price
    FROM product
    WHERE category_id = #{categoryId}
    ORDER BY id
    """)
@ResultMap("productViewMap")
List<ProductView> findByCategoryId(
        @Param("categoryId") long categoryId);
```

This method snippet is added to the `ProductMapper` that already has the mapping above; the imports belong at the top of the interface file.

The full name of a result map includes the mapper's namespace:

```java
@ResultMap("example.persistence.ProductMapper.productViewMap")
```

The fully qualified form is useful when referencing from another mapper. That result map must be configured and registered in the same `Configuration` that the query uses.

Reuse is valid only when all queries return the columns or aliases the mapping expects:

```text
productViewMap requires:
    id
    display_name
    unit_price
```

If a new query changes the alias to `product_name` while still using the mapping that reads `display_name`, the contract is broken. Simply returning `ProductView` in both methods is not enough to guarantee two projections can share the mapping.

`@ResultMap` can also reference a result map defined in XML if it is properly registered. A project may choose annotations for short SQL and XML for complex mapping structures, as long as identifiers and definition locations are managed consistently.

## 7. Explicit Mapping and Auto-Mapping Can Work Together

Declaring a few `@Result` entries does not mean MyBatis is restricted to assigning only those properties. Unmapped columns can still participate in auto-mapping depending on `autoMappingBehavior` and the result map structure.

For instance, a mapping that only lists:

```java
@Results({
    @Result(column = "display_name", property = "displayName")
})
```

can still populate `id` via auto-mapping when conditions apply. Therefore, do not treat the `@Result` list as an exposure allowlist or a barrier preventing other properties from being set.

If you want to control what data is exposed to an API, design projections and DTOs clearly. Select only the columns genuinely needed in SQL, rather than querying everything and expecting the annotation list to filter out the rest.

For `snake_case`, there are three common choices:

| Option | Example |
| --- | --- |
| Alias in SQL | `display_name AS displayName` |
| `@Result` | `column = "display_name", property = "displayName"` |
| Automatic setting | Enable `mapUnderscoreToCamelCase` when aligned with project conventions |

Do not rely on a global setting without knowing whether the project enables it. With explicit `@Result`, readers can see the rule directly on the mapper. When mixing approaches, stay consistent to avoid mappings with conflicting aliases and column names.

## 8. Java Types, JDBC Types, and NULL Values

Types can be declared more explicitly when needed:

```java
@Result(
    column = "unit_price",
    property = "unitPrice",
    javaType = java.math.BigDecimal.class,
    jdbcType = org.apache.ibatis.type.JdbcType.DECIMAL
)
```

For a JavaBean that already has `BigDecimal unitPrice` and a standard decimal column, this configuration is usually unnecessary. It makes the intended type explicit but does not change business values.

In particular, `jdbcType = DECIMAL` does not mean SQL `NULL` becomes `BigDecimal.ZERO`. A missing value still needs a policy: allow `null`, reject missing data, or use a business-approved fallback value.

Wrapper types like `Long`, `Integer`, and `Boolean` can hold Java `null`; primitives like `long`, `int`, and `boolean` cannot. When mapping into a JavaBean with primitive properties, failing to assign null may leave initial default values like `0` or `false` intact. Hence, do not choose primitives for fields that can be missing just to avoid seeing `null`.

`callSettersOnNulls` affects whether setters are invoked with null values during property mapping; it does not invent business meaning for missing data and does not make primitives capable of holding null.

When a query uses `LEFT JOIN`, columns from the unmatched side can be `NULL` even if the corresponding column in the base table has a `NOT NULL` constraint. Always assess nullability based on the SQL result, not just individual table definitions.

## 9. When to Specify a TypeHandler

A `TypeHandler` converts representations between JDBC and Java. For example, a column stores status codes `A` or `I`, while Java uses a business enum whose names do not match those codes. In that case, a custom conversion rule is needed rather than expecting `@Result` to infer the meaning of the codes.

You can specify the handler on the exact property that needs it:

```java
@Result(
    column = "status_code",
    property = "status",
    javaType = ProductStatus.class,
    typeHandler = ProductStatusTypeHandler.class
)
```

This is configuration for an extended model having a `status` property; `ProductStatus` and `ProductStatusTypeHandler` are application-defined types, not built-in MyBatis classes. Add this mapping only when those types are implemented and the query returns a `status_code` column.

The handler should clearly handle three cases: valid values, SQL `NULL`, and unrecognized codes. Do not silently convert every unknown code into a valid status, as doing so can mask data errors.

Specifying the handler on a single `@Result` scopes the rule to that mapping. Registering a handler globally by Java type has broader impact and must suit every place using that type.

If a handler reads using `ResultSet.getInt()` or a similar primitive JDBC getter, it must check `wasNull()` when distinguishing SQL `NULL` from `0`. Explicit mapping cannot recover information lost by a custom handler.

## 10. Mapping a Single Related Object with @One

A product may belong to a category. With a nested select, the product query retrieves `category_id` and then passes that value as a parameter to another mapper.

Category object:

```java
package example.model;

public class CategoryView {
    private Long id;
    private String name;

    public CategoryView() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
```

A detail DTO extending `ProductView` from the main example:

```java
package example.model;

public class ProductDetails extends ProductView {
    private CategoryView category;

    public CategoryView getCategory() {
        return category;
    }

    public void setCategory(CategoryView category) {
        this.category = category;
    }
}
```

Mapper reading the category:

```java
package example.persistence;

import example.model.CategoryView;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.Select;

public interface CategoryMapper {

    @Select("SELECT id, name FROM category WHERE id = #{id}")
    @Results({
        @Result(id = true, column = "id", property = "id"),
        @Result(column = "name", property = "name")
    })
    CategoryView findById(@Param("id") long id);
}
```

In the product mapper, add the following method along with the corresponding imports:

```java
import example.model.ProductDetails;
import org.apache.ibatis.annotations.One;
import org.apache.ibatis.mapping.FetchType;

@Select("""
    SELECT id, display_name, unit_price, category_id
    FROM product
    WHERE id = #{id}
    """)
@Results(id = "productDetailsMap", value = {
    @Result(id = true, column = "id", property = "id"),
    @Result(column = "display_name", property = "displayName"),
    @Result(column = "unit_price", property = "unitPrice"),
    @Result(
        column = "category_id",
        property = "category",
        one = @One(
            select = "example.persistence.CategoryMapper.findById",
            fetchType = FetchType.EAGER
        )
    )
})
ProductDetails findDetailsById(@Param("id") long id);
```

In the last `@Result`, `column` is not assigned directly to a `Long category`. The column value serves as input to the query specified in `@One`, and the object returned by that query is assigned to `category`.

Both mappers must be registered. The name in `select` is a statement identifier combining mapper namespace and method name, not a SQL query written directly inside `@One`.

`FetchType.EAGER` makes immediate loading of the relationship explicit in the example. If switching to lazy loading, understand proxy configuration, access timing, and session lifecycle; changing the annotation does not eliminate query cost.

## 11. Mapping Object Collections with @Many and the N+1 Cost

When a category has many products, a nested select mapping can look like:

```java
@Result(
    column = "id",
    property = "products",
    many = @org.apache.ibatis.annotations.Many(
        select = "example.persistence.ProductMapper.findByCategoryId",
        fetchType = org.apache.ibatis.mapping.FetchType.EAGER
    )
)
```

This mapping assumes the category DTO has a `List<ProductView> products` property with getter/setter, and `findByCategoryId` is the mapper method declared in the mapping-reuse section. The category row's `id` becomes the parameter for querying the product list.

Do not declare both `one` and `many` on the same property. Choose according to the shape of the relationship and what the related query returns.

Nested selects are readable for a single object but can cause N+1 queries:

```text
1 query fetching N products
+ queries fetching corresponding categories
```

When related keys differ and are not served from cache, the total number of queries can reach `1 + N`. Local cache may avoid repeated queries for identical keys within the same session, but you should not rely on it to ignore data-loading design.

For list screens, consider a join projection fetching just the needed display data or loading associations in batches. Complex nested object mapping from join results can be organized more clearly with XML result maps. Measure actual SQL counts; a Java method returning a list does not mean the system runs only one SQL query.

## 12. Immutable Objects Require an Explicit Constructor Contract

`@Result(property = "...")` describes a target property. It does not declare constructor parameter order and types the way constructor-mapping annotations do.

If a DTO is a record or immutable class, design constructor mapping with `@ConstructorArgs` and `@Arg`, or a configured and verified constructor-mapping mechanism. Do not turn an object mutable just to keep a mapping written for JavaBeans.

Distinguish two responsibilities:

| Responsibility | Typical Tool |
| --- | --- |
| Which column maps to which property | `@Results`, `@Result` |
| Which column goes into which constructor parameter | `@ConstructorArgs`, `@Arg` |
| Which values are considered valid | Constructor, value object, or business conversion step |

Either way, mapping annotations do not automatically enforce non-empty names, non-negative prices, or required relationships. Business invariants must be expressed at the appropriate place in the model.

## 13. Diagnosing Mapping Errors by Contract

When results are wrong, check in the following order:

1. Run the exact SQL with matching parameters and inspect actual column labels.
2. Check each `column` against the projection, especially after changing aliases or adding joins.
3. Check each `property` against the actual return type and properties of the object.
4. Check Java types, TypeHandlers, and SQL `NULL` values.
5. Check whether any referenced result map has the right namespace and is registered.
6. If relationships exist, check child statements, parameter types, and generated SQL counts.

Common symptoms:

| Symptom | What to Check |
| --- | --- |
| Property unexpectedly `null` | Wrong column name, missing mapping, data actually null, or handler returning null |
| Setter/property not found error | Wrong `property`, wrong object type, or using JavaBean mapping for an incompatible model |
| Column read error | `column` missing from result or wrong alias |
| Type conversion error | Incompatible Java type and JDBC data, or unsuitable handler |
| Result map not found | Wrong identifier or mapper/XML containing the definition not registered |
| List runs slowly despite fast main SQL | Nested select spawning many extra queries |

Do not blindly toggle global settings to cure an undiagnosed error. A wrong column name in a mapping must be fixed at the column contract, whereas missing data needs a data-handling policy; those two issues are not solved by the same option.

## 14. Scenarios Worth Testing

A mapper integration test should assert actual values in the object, not just that the method throws no exception:

| Case | Expectation to Verify |
| --- | --- |
| Column name differs from property name | `display_name` goes properly into `displayName` |
| Decimal price | `unitPrice` preserves exact value and `BigDecimal` type |
| SQL `NULL` present | Result obeys nullability policy |
| Result map reuse | All related queries return the columns required by the mapping |
| Join with duplicate column names | Unique aliases and each value enters the right object |
| Missing relationship or null foreign key | Absent state handled per contract |
| List with many relationships | Query count matches design, no unexpected N+1 |

With `BigDecimal`, when the goal is numeric comparison, note that `equals` also compares scale. For example, `10.0` and `10.00` are numerically equal but not equal under `BigDecimal.equals`. Choose assertions matching the data contract to avoid treating an irrelevant scale difference as a mapping bug.

Mocking a mapper cannot test `@Results` or `@Result` because it bypasses reading `ResultSet`. Mapping tests must go through MyBatis and a database whose behavior matches the deployment environment.

## 15. Practical Rules

Treat the SQL projection and the result map as two halves of the same contract. When changing aliases, column types, or DTO types, check the mappings and all methods reusing them.

Use `@Results` and `@Result` to clarify genuine differences between relational data and Java objects. Name result maps when reuse is needed, mark identifier components accurately, handle `NULL` according to data semantics, and evaluate the cost of nested select relationships. Under those conditions, annotation-based mapping stays concise while remaining explicit enough to inspect in source code.