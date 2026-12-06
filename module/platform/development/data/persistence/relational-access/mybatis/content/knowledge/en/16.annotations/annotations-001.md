# Declaring Queries with @Select

`@Select` lets you place a data-reading SQL statement directly on a Java mapper method. When the application calls that method, MyBatis takes the parameters, binds them into the SQL, runs the query via JDBC, and maps the result to the declared return type.

This approach suits short queries with a clear structure that are easy to read directly in Java code. The developer remains in full control of writing the SQL; MyBatis handles the wiring between the method call, JDBC parameters, and result objects.

## 1. Visualizing the Execution Flow

Suppose the application needs to find a product name by its identifier:

```java
package example.persistence;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface ProductMapper {

    @Select("SELECT display_name FROM product WHERE id = #{id}")
    String findDisplayNameById(@Param("id") long id);
}
```

Call:

```java
String name = mapper.findDisplayNameById(42L);
```

Corresponding processing flow:

```text
Call ProductMapper.findDisplayNameById(42L)
    -> Mapper proxy looks up the method's SQL statement
    -> Replaces #{id} with JDBC placeholder ?
    -> Binds value 42L into PreparedStatement
    -> Executes SELECT
    -> Reads column display_name
    -> Returns String or null if there is no result
```

A mapper is an interface; the application does not have to write a `ProductMapperImpl` class manually. MyBatis creates a proxy implementing the interface once the mapper has been registered in the configuration.

Distinguish `org.apache.ibatis.annotations.Select` from similarly named annotations in other libraries. `@Select` belongs to MyBatis and must be placed on a mapper method managed by MyBatis.

## 2. Basic Structure of a @Select Method

A method consists of three interrelated contracts:

```java
@Select("SELECT id FROM product WHERE sku = #{sku}")
Long findIdBySku(@Param("sku") String sku);
```

| Component | Role |
| --- | --- |
| SQL in `@Select` | Specifies tables, columns, conditions, sorting, and expressions |
| Java parameters and `@Param` | Supply data for placeholders in the SQL |
| Return type `Long` | Tells MyBatis what type the result should be converted into |

The annotation does not automatically generate conditions from the method name. The name `findIdBySku` helps readers understand the intent, while the SQL actually executed is the string declared in `@Select`.

A method named `findBySku` whose SQL has `WHERE id = #{sku}` still runs according to that SQL. Therefore, code reviews must check the method name, parameters, and SQL content together.

## 3. Complete Example: Reading a Product into an Object

The following examples assume the `product` table has these columns:

| Column | Meaning |
| --- | --- |
| `id` | Product identifier |
| `category_id` | Product category |
| `display_name` | Display name |
| `unit_price` | Unit price as a decimal number |

The result-receiving object uses a JavaBean so property mapping is easy to observe:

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

The mapper declares the SQL and maps column names to property names:

```java
package example.persistence;

import example.model.ProductView;
import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.ResultMap;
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

    @Select("""
        SELECT id, display_name, unit_price
        FROM product
        WHERE category_id = #{categoryId}
        ORDER BY id
        """)
    @ResultMap("productViewMap")
    List<ProductView> findByCategoryId(
            @Param("categoryId") long categoryId);

    @Select("""
        SELECT COUNT(*)
        FROM product
        WHERE category_id = #{categoryId}
        """)
    long countByCategoryId(@Param("categoryId") long categoryId);
}
```

The example uses text blocks, a standard feature since Java 15. For projects on older Java versions, string concatenation or a string array can be used as shown in the next section.

`@Results` defines how columns are read into properties. `@ResultMap("productViewMap")` reuses that mapping for another method in the same mapper. The full identifier of a result map is scoped under the mapper's namespace, so when referencing it from another mapper, an appropriate fully qualified name must be used.

`@Result(id = true, ...)` marks an identifier property for the mapping. It does not create a primary key in the database and does not make the SQL automatically return a single row. Query uniqueness still depends on conditions and data constraints.

## 4. Writing Multi-line SQL in Annotations

### Using a text block

```java
@Select("""
    SELECT id, display_name, unit_price
    FROM product
    WHERE category_id = #{categoryId}
    ORDER BY id
    """)
```

A text block keeps the SQL close to the formatting commonly used in query tools. This is a convenient option when the project's Java version supports it.

### Using a string array

```java
@Select({
    "SELECT id, display_name, unit_price",
    "FROM product",
    "WHERE category_id = #{categoryId}",
    "ORDER BY id"
})
```

MyBatis combines the elements into a single SQL statement with spaces between them. Each element is not an independent query statement.

### Using constant string concatenation

```java
@Select("SELECT id, display_name, unit_price "
        + "FROM product "
        + "WHERE category_id = #{categoryId} "
        + "ORDER BY id")
```

When concatenating strings manually, preserve the required whitespace. Missing spaces can produce SQL like `unit_priceFROM product`, which is only detected during SQL parsing or execution.

An annotation value must be a valid constant expression according to Java rules. You cannot read an environment variable, call an arbitrary method, or splice a request value into the annotation at runtime. Data that varies per call must pass through mapper parameters and appropriate placeholders.

## 5. Binding Parameters with #{...}

### Single parameter with an explicit name

```java
@Select("SELECT display_name FROM product WHERE id = #{id}")
String findDisplayNameById(@Param("id") long id);
```

`@Param("id")` creates the parameter name used by the SQL. For certain simple single-parameter forms, MyBatis can bind without `@Param`; however, declaring an explicit name makes the code easier to read and less dependent on name inference.

### Multiple parameters

```java
@Select("""
    SELECT id, display_name, unit_price
    FROM product
    WHERE category_id = #{categoryId}
      AND unit_price >= #{minPrice}
    ORDER BY id
    """)
@ResultMap("productViewMap")
List<ProductView> findByCategoryAndMinPrice(
        @Param("categoryId") long categoryId,
        @Param("minPrice") java.math.BigDecimal minPrice);
```

This example is placed in the same mapper that already defines `productViewMap`. The two names inside `#{...}` match the two values in `@Param`, regardless of whether variable names are preserved in bytecode.

If the SQL writes `#{price}` while only `@Param("minPrice")` is declared, MyBatis cannot resolve the expected parameter and typically throws a parameter-binding error before producing any query result.

Furthermore, passing `minPrice = null` into the comparison `unit_price >= ?` does not automatically mean omitting the condition. Under SQL semantics, comparing with `NULL` does not select rows the way a normal condition does. If a parameter is an optional filter, dynamic SQL or a deliberate alternative query design is required.

### An object holding filter criteria

You can use a JavaBean, such as `ProductFilter`, with getters `getCategoryId()` and `getMinPrice()`:

```java
@Select("""
    SELECT id, display_name, unit_price
    FROM product
    WHERE category_id = #{filter.categoryId}
      AND unit_price >= #{filter.minPrice}
    ORDER BY id
    """)
@ResultMap("productViewMap")
List<ProductView> findByFilter(@Param("filter") ProductFilter filter);
```

The `filter` prefix comes from `@Param("filter")`. Once this name is set, the SQL should use the corresponding `filter.categoryId` and `filter.minPrice` paths rather than mixing in unprefixed references.

## 6. Distinguishing #{...} and ${...}

For data conditions, use bind parameters:

```java
@Select("SELECT id FROM product WHERE display_name = #{name}")
Long findIdByName(@Param("name") String name);
```

MyBatis passes the value into a `PreparedStatement`. A name containing a single quote is still treated as data rather than being concatenated directly into SQL syntax.

Do not replace it with:

```java
@Select("SELECT id FROM product WHERE display_name = '${name}'")
```

`${name}` is text substitution. If the value comes from an external source and is not properly controlled, it can alter the SQL structure. Wrapping `${...}` in single quotes does not turn it into a safe bind parameter.

Conversely, a bind placeholder does not represent a table name, column name, or sort keyword. For example:

```sql
ORDER BY #{sortColumn}
```

does not mean sorting by the column name passed in by the caller. It binds a value into an expression position, which can yield unintended results or be rejected by the database engine. If multiple sort options are needed, choose from fixed SQL branches or a clearly designed allowlist.

## 7. Result Mapping: SQL Annotations Alone Are Not Enough for All Column Names

`@Select` specifies the SQL; turning a row into an object also depends on mapping rules.

There are three common approaches for `snake_case` columns and `camelCase` Java properties:

| Approach | Example | Considerations |
| --- | --- | --- |
| SQL alias | `display_name AS displayName` | The rule lives directly in the projection |
| `@Results` | `column = "display_name", property = "displayName"` | Explicit and reusable via `@ResultMap` |
| `mapUnderscoreToCamelCase` | MyBatis setting to match `display_name` with `displayName` | Affects related automatic mappings in the configuration |

Example using aliases and automatic mapping into a JavaBean:

```java
@Select("""
    SELECT id,
           display_name AS displayName,
           unit_price AS unitPrice
    FROM product
    WHERE id = #{id}
    """)
ProductView findAliasedById(@Param("id") long id);
```

Do not assume every project has `mapUnderscoreToCamelCase` enabled. In core MyBatis configuration, this option defaults to `false`; the application or integration framework may reconfigure it. If the configuration has not been confirmed and you want the mapper contract to be clearly visible, use aliases or explicit `@Results`.

When joining multiple tables with duplicate column names such as `id`, select specific columns and give them distinct aliases. `SELECT *` can make results hard to map and cause schema changes to affect DTOs unintentionally.

For immutable objects or records, design appropriate constructor mapping; the JavaBean example in this lesson does not mean all object types are constructed via setters.

## 8. Choosing the Return Type Based on Row Count and Data Semantics

### Single object

```java
ProductView findById(@Param("id") long id);
```

With standard mapper behavior, a method returning a single object uses single-result semantics:

- Zero rows: returns `null`.
- One row: returns the mapped object.
- More than one row: throws a too-many-results error, typically `TooManyResultsException`.

Declaring the return type as `ProductView` does not automatically add `LIMIT 1`. If the SQL does not guarantee uniqueness, the error is a signal to re-check the query contract or the data.

Adding a one-row limit just to suppress the error can hide duplicate data. If the business requirement truly asks for the "latest product", the query must have a deterministic ordering and a limit syntax appropriate for the database in use.

### List of objects

```java
List<ProductView> findByCategoryId(
        @Param("categoryId") long categoryId);
```

When there are no rows, a list result is normally an empty list. Each row is mapped to one element. `ORDER BY` is needed if the caller relies on order; physical storage order of data is not a SQL guarantee.

Lists are not automatically paginated. For queries that may return large datasets, design filtering conditions, pagination, or an appropriate reading mechanism instead of loading everything simply because the method returns `List`.

### Scalar value

```java
@Select("SELECT COUNT(*) FROM product WHERE category_id = #{categoryId}")
long countByCategoryId(@Param("categoryId") long categoryId);
```

`COUNT(*)` without `GROUP BY` still returns one row with value `0` when no rows match. Therefore, `long` fits this example.

For an aggregate that can return SQL `NULL`, a reference type is usually needed to preserve that state:

```java
@Select("SELECT SUM(unit_price) FROM product WHERE category_id = #{categoryId}")
java.math.BigDecimal sumPriceByCategoryId(
        @Param("categoryId") long categoryId);
```

Do not use primitives if a query can return no rows or return `NULL` without a conversion policy. A mapper method returning a primitive cannot return Java `null`.

## 9. Registering the Mapper Before Calling It

### Using MyBatis directly

The following example assumes the application already has a `javax.sql.DataSource` configured for the database:

```java
import example.persistence.ProductMapper;
import javax.sql.DataSource;
import org.apache.ibatis.mapping.Environment;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;
import org.apache.ibatis.transaction.jdbc.JdbcTransactionFactory;

public final class ProductQueryExample {

    public static void run(DataSource dataSource) {
        Environment environment = new Environment(
                "development",
                new JdbcTransactionFactory(),
                dataSource);

        Configuration configuration = new Configuration(environment);
        configuration.addMapper(ProductMapper.class);

        SqlSessionFactory factory =
                new SqlSessionFactoryBuilder().build(configuration);

        try (SqlSession session = factory.openSession()) {
            ProductMapper mapper = session.getMapper(ProductMapper.class);
            System.out.println(mapper.countByCategoryId(10L));
        }
    }
}
```

`addMapper` registers the interface and its annotated statements. `getMapper` retrieves a proxy bound to the current session. The try-with-resources block ensures the session is closed after use.

The example builds the factory inside one method to illustrate configuration relationships. In a real application, one `SqlSessionFactory` is typically built and reused for the application lifecycle, rather than rebuilt for every query. Do not manually share the same `SqlSession` across multiple threads.

### Using Spring Boot integration

In an application with MyBatis Spring Boot configured, mappers are typically discovered via `@Mapper` on the interface or `@MapperScan` on a configuration class. The application then injects the mapper and lets the integration layer manage sessions.

```java
import org.apache.ibatis.annotations.Mapper;

@Mapper
public interface ProductMapper {
    // @Select methods.
}
```

It is not necessary to use both `@Mapper` and `@MapperScan` simultaneously; choose a registration style consistent with the project configuration. Nor does the `@Mapper` annotation replace `DataSource` configuration and the required integration dependencies.

In a Spring flow that already injects the mapper, do not manually open another separate session just to call the same method. That can create connection and transaction boundaries different from those managed by the application.

## 10. One Optional Filter with <script>

`@Select` can contain dynamic SQL when using the `<script>` tag with MyBatis's default XML language driver. The following example is placed in the same mapper that has `productViewMap`:

```java
@Select("""
    <script>
    SELECT id, display_name, unit_price
    FROM product
    WHERE category_id = #{categoryId}
    <if test="maxPrice != null">
      AND unit_price &lt;= #{maxPrice}
    </if>
    ORDER BY id
    </script>
    """)
@ResultMap("productViewMap")
List<ProductView> findWithOptionalMaxPrice(
        @Param("categoryId") long categoryId,
        @Param("maxPrice") java.math.BigDecimal maxPrice);
```

When `maxPrice` is `null`, the price ceiling condition is omitted from the SQL. When a value is present, MyBatis adds the condition and binds the parameter as usual.

Inside a script parsed as XML, the `<` character of the `<=` operator is written as `&lt;`. This is a rule imposed by the XML script layer, not because Java or SQL inherently requires every `<` operator to be written as an entity. For static SQL not wrapped in `<script>`, do not mechanically apply this XML escaping.

If dynamic conditions start dominating most of the method, reading the annotation, conditional expressions, and SQL together becomes harder. In that case, you can move the statement to an XML mapper or use an appropriate SQL provider; the Java interface still retains its role as the query invocation contract.

## 11. Common Errors

| Symptom | Cause to Check | Resolution |
| --- | --- | --- |
| Cannot retrieve mapper | Interface not registered or package not scanned | Check MyBatis or Spring integration configuration |
| Parameter not found in SQL | `#{...}` name does not match `@Param` or property path | Cross-check parameter names and prefixes |
| Object has `null` fields even though SQL returns data | Column and property names mismatch, missing alias or mapping | Check projection, `@Results`, and auto-mapping settings |
| Too many results error | Method returns a single object but SQL returns multiple rows | Fix query uniqueness or change contract to a list |
| SQL syntax error | String concatenation missing whitespace, wrong SQL dialect | Inspect the executed SQL and check syntax against the target DBMS |
| List order varies across runs | Missing `ORDER BY` or non-deterministic sort order | Add appropriate sort criteria, including a tie-breaker column |
| Configuration reports duplicate statement | Same statement ID declared in multiple places | Choose a single place to define SQL for each method |

Two situations that easily cause duplicate identifiers are declaring the same statement in both an annotation and XML, or overloading mapper methods with the same name expecting them to act as independent SQL statements. Statement identifiers are based on namespace and method name, not distinguished by parameter type lists as in Java overloading. Use distinct method names for each statement.

If a project already has XML mappers, annotation methods and XML methods can be combined within the same system, but do not create two competing definitions for the same statement.

## 12. @Select Does Not Automatically Optimize or Change Transactions

Placing SQL in an annotation does not make the database execute faster than the same SQL declared in XML. Performance still depends on filter predicates, indexes, row counts, execution plans, amount of transferred data, and how the application invokes the mapper.

Nor does `@Select` automatically establish a read-only transaction or resolve business transaction boundaries. When multiple reads require a specific consistency level, transactions and isolation must be managed at the appropriate layer.

If the method is called within an existing Spring transaction, transaction participation depends on the MyBatis-Spring configuration and transaction manager, not merely on the method having `@Select`.

When a query is slow, inspect the SQL with its actual parameters and the database execution plan. Do not switch from annotations to XML expecting the SQL storage location itself to fix the problem.

## 13. Testing a @Select Mapper

A small integration test should prepare intentional data and assert both row counts and mapped values:

1. Create a product whose name contains a single quote, such as `Bàn phím O'Key`, to verify data parameter binding.
2. Verify finding by an existing `id` returns the expected `id`, `displayName`, and `unitPrice`.
3. Verify a non-existent `id` returns the absent result per contract.
4. Verify a category with no products returns an empty list and `COUNT(*) = 0`.
5. Verify list queries return the declared sort order.
6. If there is an optional filter, test both `null` and concrete values.

These checks must go through the real mapper against an appropriate database. Mocking `ProductMapper` and configuring it to return pre-built objects only tests the caller code; it does not verify SQL annotations, parameter names, or result mappings.

## 14. Choosing @Select for a Specific Query

`@Select` is convenient when a reader can grasp the entire query and method contract in one short block. It is especially well suited for lookups by key, retrieving a list with clear conditions, reading a small projection, and simple counts.

For long SQL, many dynamic branches, complex joins, or nested mappings needing broad reuse, consider an XML mapper or a provider to keep code readable. This is a SQL organization decision; the principles of parameter binding, row-count correctness, and result mapping remain the same.

A good `@Select` method makes clear what data is read, which parameters are bound, how many rows the result may have, and where each column lands in the Java object. When those four points align, the annotation becomes a concise, verifiable way to declare queries in a MyBatis application.