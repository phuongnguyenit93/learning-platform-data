# Role of SQL Provider Classes for Mappers

An SQL Provider is a Java class that supplies the SQL statement for a mapper method. Instead of placing the entire SQL inside `@Select`, `@Update`, or a long script annotation, the mapper references a provider method; that method returns the SQL appropriate for the current input.

The provider is responsible for generating the statement content. MyBatis remains responsible for binding parameters, invoking JDBC, managing result mapping, and coordinating with the session and transaction used by the application.

## 1. Why separate an SQL provider class?

A simple query can be declared directly on the mapper:

```java
@Select("SELECT display_name FROM product WHERE id = #{id}")
String findDisplayNameById(@Param("id") long id);
```

When a query has many filters or multiple conditional branches, the annotation can become long and hard to read. If the SQL generation logic fits Java constructs such as `if`, `switch`, loops, or dedicated helper methods, a provider lets you separate that logic into a class with a clear responsibility.

The division of responsibilities is then:

| Component | Question the component answers |
| --- | --- |
| Mapper method | What operation does the application call, which parameters does it pass, and what result type does it expect? |
| SQL Provider | Given this input, which SQL statement should be used? |
| MyBatis and TypeHandler | How are values bound, read, and converted between JDBC and Java? |
| Service and transaction layer | What business meaning does the operation have, and which transaction boundary does it belong to? |

A provider is not a mapper implementation written by the developer. The mapper remains an interface for which MyBatis creates a proxy as usual.

## 2. Processing flow when using a provider

```text
Application calls mapper
    -> MyBatis resolves provider method
    -> Provider reads input and returns SQL
    -> MyBatis processes placeholders and builds BoundSql
    -> Bind parameters into JDBC
    -> Execute SQL in the current session
    -> Map results according to the mapper contract
```

Example call:

```java
mapper.search(10L, new BigDecimal("100000"));
```

The provider can generate SQL:

```sql
SELECT id,
       display_name AS displayName,
       unit_price AS unitPrice
FROM product
WHERE 1 = 1
  AND category_id = #{categoryId}
  AND unit_price >= #{minPrice}
ORDER BY id
```

The provider returns a string that still contains `#{categoryId}` and `#{minPrice}`. It does not need to insert `10` or `100000` directly into the SQL. The next step in MyBatis converts the placeholders into `?` and binds the corresponding values.

This boundary is very important: the provider chooses the query structure, while data still flows through MyBatis's parameter mechanism.

## 3. Full example with @SelectProvider

### Result object

Suppose the `product` table has columns `id`, `category_id`, `display_name`, `unit_price`. JavaBean receiving the result:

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

### Mapper declaring the contract

```java
package example.persistence;

import example.model.ProductView;
import java.math.BigDecimal;
import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.SelectProvider;

public interface ProductMapper {

    @SelectProvider(type = ProductSqlProvider.class, method = "search")
    List<ProductView> search(
            @Param("categoryId") Long categoryId,
            @Param("minPrice") BigDecimal minPrice);
}
```

`type` specifies the class providing the SQL. `method` specifies the name of the SQL-providing method in that class. This explicit declaration makes it immediately clear where the statement is defined when reading the mapper.

### Provider generating SQL

```java
package example.persistence;

import java.util.Map;

public final class ProductSqlProvider {

    private ProductSqlProvider() {
    }

    public static String search(Map<String, Object> parameters) {
        StringBuilder sql = new StringBuilder();
        sql.append("SELECT id, ");
        sql.append("display_name AS displayName, ");
        sql.append("unit_price AS unitPrice ");
        sql.append("FROM product ");
        sql.append("WHERE 1 = 1 ");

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

The provider uses a `public static` method, so MyBatis does not need to instantiate this class to call the method. A private constructor prevents unnecessary instantiation from application code.

The mapper parameters are already named with `@Param`. The provider reads those names from the parameter map. The placeholder string returned by the provider also uses those exact names.

The aliases `displayName` and `unitPrice` in the projection match the properties of `ProductView`; the example does not depend on whether `mapUnderscoreToCamelCase` is enabled.

## 4. What happens with each input?

| `categoryId` | `minPrice` | Condition structure added |
| --- | --- | --- |
| `null` | `null` | No filters added beyond `1 = 1` |
| `10` | `null` | Filter by category |
| `null` | `100000` | Filter by minimum price |
| `10` | `100000` | Filter by both category and price |

`minPrice = 0` still creates the condition, because the provider checks presence using `!= null`, without excluding zero.

`WHERE 1 = 1` here is a simple way so subsequent conditions can all start with `AND`. It is not a requirement of SQL Provider. A list of conditions or an SQL builder can be used to avoid managing conjunctions this way.

If both inputs are null, the query returns all products. The API needs to decide whether that scenario is allowed and whether to limit the result set. The provider does not automatically add pagination just because the method returns `List`.

## 5. A provider generates SQL, not business execution

A good provider method typically has these characteristics:

- Reads the input needed to choose the SQL structure.
- Uses tables, columns, and syntax fragments controlled by the application.
- Returns a complete statement or a script handled by the appropriate language driver.
- Does not retain state from one call to another.

Do not place the following operations into a provider just because it sits close to data:

| Operation | More appropriate place |
| --- | --- |
| Opening `SqlSession` or acquiring a connection to run the SQL being built | MyBatis execution mechanism |
| Committing or rolling back business work | Transaction management layer |
| Sending notifications after an update | Service layer or an appropriate event mechanism |
| Converting result rows into DTOs | Result mapping and TypeHandler |
| Deciding whether a user has permission to perform the business action | Application authentication and authorization flow |

A provider can express mandatory query conditions, but it should not become a second service layer. SQL generation is also not the right place for side effects such as modifying data outside the statement managed by the mapper.

## 6. Parameter binding remains a coordinated responsibility with the mapper

In the initial example, three places must agree:

```text
@Param("categoryId")
    -> parameters.get("categoryId")
    -> #{categoryId}
```

If the provider mistakenly reads `parameters.get("category")`, the parameter map created by MyBatis from `@Param` may throw an error because that name does not exist; a misspelled name should not be treated as a valid null input. If the returned SQL uses `#{category}` while the mapper only has `categoryId`, MyBatis may fail parameter binding.

A name inside the provider does not automatically become a parameter just because a Java variable with that name was created:

```java
String pattern = "%keyboard%";
```

Having a local variable `pattern` does not mean SQL `#{pattern}` will automatically find it in the mapper's parameter context. If a new value needs to be bound, design how that value is provided in line with the parameters and language driver used, such as preparing it in the criteria object or using `<bind>` in an appropriate script.

In this lesson, the provider only decides whether to include placeholders that already exist in the mapper contract. This is an easy-to-verify approach when starting to use SQL Providers.

## 7. Do not concatenate input values into SQL syntax

Because a provider is Java code, string concatenation is very easy. However, do not write code like:

```java
sql.append("AND display_name = '")
   .append(parameters.get("displayName"))
   .append("' ");
```

Values containing quotes can break syntax; uncontrolled data can also alter the SQL structure. Instead, the statement should contain:

```java
sql.append("AND display_name = #{displayName} ");
```

with the `displayName` parameter declared appropriately on the mapper.

Using `StringBuilder`, text blocks, or `org.apache.ibatis.jdbc.SQL` does not make a statement safe by itself. What matters is whether data is bound or concatenated directly into SQL.

Table names, column names, and sort directions are not regular bind values. If an API needs sorting choices, the provider should select from fixed, allowed SQL fragments instead of inserting raw strings supplied by the request.

Conceptual example of structural selection:

```java
String orderBy;
if ("PRICE_ASC".equals(sortKey)) {
    orderBy = "unit_price ASC, id ASC";
} else if ("PRICE_DESC".equals(sortKey)) {
    orderBy = "unit_price DESC, id ASC";
} else {
    orderBy = "id ASC";
}
```

This illustrates logic for an extended provider that already has a `sortKey` input. The final SQL fragments are still defined by the developer, not an arbitrary column name verbatim from the caller.

## 8. You can use an SQL builder inside a provider

Instead of manual string concatenation, you can use the `org.apache.ibatis.jdbc.SQL` builder. This is an alternative implementation of the `search` method, not an overload to be added alongside the previous version:

```java
package example.persistence;

import java.util.Map;
import org.apache.ibatis.jdbc.SQL;

public final class ProductSqlProvider {

    private ProductSqlProvider() {
    }

    public static String search(Map<String, Object> parameters) {
        SQL sql = new SQL();
        sql.SELECT("id, display_name AS displayName, unit_price AS unitPrice");
        sql.FROM("product");

        if (parameters.get("categoryId") != null) {
            sql.WHERE("category_id = #{categoryId}");
        }
        if (parameters.get("minPrice") != null) {
            sql.WHERE("unit_price >= #{minPrice}");
        }

        sql.ORDER_BY("id");
        return sql.toString();
    }
}
```

The builder helps organize clauses and conjunctions, reducing missing-space bugs or misplaced `WHERE` clauses. It does not know the real schema, does not automatically choose indexes, and does not infer business conditions.

The strings passed to `SELECT`, `FROM`, `WHERE`, and `ORDER_BY` are still SQL fragments. Continue using placeholders for values and only build structure from controlled sources.

## 9. Types of provider annotations

| Annotation | Typical purpose |
| --- | --- |
| `@SelectProvider` | Provides SQL for reading data |
| `@InsertProvider` | Provides SQL for inserting data |
| `@UpdateProvider` | Provides SQL for updating data |
| `@DeleteProvider` | Provides SQL for deleting data |

All four share the idea of separating SQL generation from the mapper contract. However, declaring a provider for a write operation still requires configuring and verifying the proper operation semantics, affected row count, generated keys if any, and business transaction.

A provider for updating optional fields must handle the case where there are no assignments. A provider for deleting by filters must clearly define what happens when filters are absent. MyBatis does not automatically add safety conditions just because SQL is generated by a Java class.

## 10. Comparison with other places to declare SQL

| Approach | Best suited when | Considerations |
| --- | --- | --- |
| Static SQL in annotation | Short statement, few branches | Read directly alongside the method, though long strings can be hard to maintain |
| `<script>` in annotation | Short dynamic conditions easily expressed with tags | Adds a mix of Java and XML syntax |
| XML mapper | Long SQL, many fragments, or result maps to organize | Separate from the interface; identifiers must stay in sync |
| SQL Provider | SQL generation logic suits Java and needs separation into a class | Must control strings, parameters, and SQL generation branches |

There is no requirement that every SQL statement in a project must use a provider. A short lookup by key may be clearest directly in `@Select`, while a set of queries with many branches is better organized using a provider or XML.

The same SQL with the same parameters does not become faster just by moving from XML to a provider. Optimization still requires looking at the actual query, data, indexes, execution plan, and result size.

A provider is a way to organize SQL-generating code, not an ORM that infers every query from a Java model.

## 11. Mapper registration and provider lifecycle

The application still registers the mapper normally: using `Configuration.addMapper(ProductMapper.class)` when configuring MyBatis directly, or via mapper scanning in Spring integration.

You do not register `ProductSqlProvider` as a separate mapper. MyBatis locates it via the annotation's `type` attribute.

Usage example once you have a `SqlSessionFactory`:

```java
try (org.apache.ibatis.session.SqlSession session = factory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    java.util.List<ProductView> products = mapper.search(
            10L, new java.math.BigDecimal("100000"));

    for (ProductView product : products) {
        System.out.println(product.getDisplayName());
    }
}
```

In a Spring application with an injected mapper, the integration component manages sessions according to configuration. There is no need to create another session inside the provider.

A provider can use instance methods in suitable configurations, provided it meets how MyBatis instantiates the class. Do not assume that a provider referenced by class in an annotation becomes a Spring bean with dependency injection like a regular service. The example uses a static method to avoid depending on that lifecycle assumption.

Do not store `StringBuilder`, condition lists, or parameter maps in mutable static variables. Each call should have its own SQL construction data so requests do not mix each other's conditions.

## 12. Testing a provider at two levels

### Testing SQL generation logic

With the static method in the example, the provider can be called directly:

```java
java.util.Map<String, Object> parameters = new java.util.HashMap<>();
parameters.put("categoryId", 10L);
parameters.put("minPrice", null);

String sql = ProductSqlProvider.search(parameters);
```

Verify that the SQL contains the category condition, does not contain the price condition, and still contains the placeholder `#{categoryId}`. Use `HashMap` when inputs contain null; common immutable map factories such as `Map.of` do not accept null values.

Branches worth testing:

| Input | What to verify |
| --- | --- |
| No filters | SQL remains complete and scope matches policy |
| Category only | Adds the category condition properly |
| Minimum price only | Adds the price condition properly |
| Both present | Conditions combine properly with no missing conjunctions |
| Minimum price equals 0 | Does not drop a valid filter |

Do not force tests to depend on exact newline characters if formatting is not a contract to protect. Focus on meaningful structure or normalize whitespace before making appropriate comparisons.

### Mapper integration testing

Calling the provider directly does not prove that MyBatis locates the right method, passes the right parameters, binds placeholders, and maps `ProductView`.

Integration tests need to go through the real mapper with intentional test data to verify:

- Each filter actually changes the result set as intended.
- Values are bound with the right names and types.
- Aliases or result maps populate the right properties.
- Empty results and SQL `NULL` values are handled according to the contract.

For write-operation providers, also verify affected row counts and data state within the test's transaction boundary.

## 13. Common mistakes when getting started

| Error or symptom | Cause to check |
| --- | --- |
| MyBatis cannot resolve provider method | Wrong `type`, wrong `method`, or incompatible method signature |
| Provider access or instantiation error | Method is not public or instance configuration does not match instantiation |
| Parameter error or missing filter | Map key does not match contract or condition check is wrong |
| Cannot bind placeholder | Name in SQL does not exist in mapper parameters |
| SQL string-concatenation error | Missing spaces, conjunctions, parentheses, or required clauses |
| Some requests mix up conditions | Provider uses shared mutable state |
| SQL runs but DTO is missing data | Aliases, result mapping, or target types do not match |

Because the provider method name is a string in the annotation, manually renaming the Java method requires updating the annotation as well. Also avoid overloading multiple provider methods with the same name if doing so prevents MyBatis from uniquely identifying the method to call.

When an error occurs, separate three questions to investigate: was the provider called properly, is the returned SQL valid, and was that SQL bound/mapped properly? This helps locate the root cause in the right responsibility layer.

## 14. Using a provider with a single clear responsibility

A class like `ProductSqlProvider` should focus on SQL statements related to products or a well-defined group of projections. If a provider accumulates unrelated query rules, it can become a block as hard to test as an overly long annotation file.

Keep inputs small and clearly named; build SQL along controlled branches; let placeholders represent data; and let the mapper continue expressing the result type. Within those boundaries, SQL Provider helps organize query generation in Java while preserving how MyBatis coordinates SQL, JDBC, and application objects.
