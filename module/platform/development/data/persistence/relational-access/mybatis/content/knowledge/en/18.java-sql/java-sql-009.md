# Rendering SQL Along with Parameters to Call a Mapper

In MyBatis Dynamic SQL, a query model must be rendered into SQL and parameter data before being sent to a mapper. The output of this step is not just a string: for select queries, it is a `SelectStatementProvider`, an object carrying both the statement and its corresponding parameters.

When calling a mapper, the application should pass the entire statement provider per the library's contract. `SqlProviderAdapter` extracts the SQL, while MyBatis continues to bind values and map results.

This lesson uses the separate MyBatis Dynamic SQL library under `org.mybatis.dynamic.sql.*`. The core builder `org.apache.ibatis.jdbc.SQL` has a different model: it builds a string via `toString()` and has no `render(...)` step like the DSL used here.

## 1. Three Representations of the Same Query

A query passes through three levels:

| Level | Contents | Executed via JDBC Yet? |
| --- | --- | --- |
| DSL and statement model | Table, columns, conditions, values, and ordering | No |
| Rendered statement provider | Target-strategy SQL along with parameters | No |
| MyBatis `BoundSql` and JDBC call | SQL with `?`, parameter mappings, and bound values | Only executed when the mapper calls JDBC |

Overall flow:

```text
Table/column metadata + DSL + values
    -> build()
    -> render(RenderingStrategies.MYBATIS3)
    -> SelectStatementProvider
    -> Mapper + SqlProviderAdapter
    -> MyBatis binds parameters into JDBC
    -> Result rows mapped
```

`build()` and `render()` do not open connections, run queries, or commit transactions automatically.

## 2. Declaring Table and Column Metadata

Suppose the `product` table has `id`, `category_id`, `display_name`, and `unit_price`. Support class describing the columns:

```java
package example.persistence;

import java.math.BigDecimal;
import java.sql.JDBCType;
import org.mybatis.dynamic.sql.SqlColumn;
import org.mybatis.dynamic.sql.SqlTable;

public final class ProductDynamicSqlSupport {
    public static final Product product = new Product();
    public static final SqlColumn<Long> id = product.id;
    public static final SqlColumn<Long> categoryId = product.categoryId;
    public static final SqlColumn<String> displayName = product.displayName;
    public static final SqlColumn<BigDecimal> unitPrice = product.unitPrice;

    private ProductDynamicSqlSupport() {
    }

    public static final class Product extends SqlTable {
        public final SqlColumn<Long> id = column("id", JDBCType.BIGINT);
        public final SqlColumn<Long> categoryId =
                column("category_id", JDBCType.BIGINT);
        public final SqlColumn<String> displayName =
                column("display_name", JDBCType.VARCHAR);
        public final SqlColumn<BigDecimal> unitPrice =
                column("unit_price", JDBCType.DECIMAL);

        public Product() {
            super("product");
        }
    }
}
```

Metadata supplies SQL names and type information to the DSL. It does not create tables or verify that the live schema already has those columns. Migrations and database tests must still ensure metadata matches the runtime environment.

The examples use the `org.mybatis.dynamic-sql:mybatis-dynamic-sql` artifact alongside MyBatis and an appropriate JDBC driver. These imports are not present merely by using core `org.apache.ibatis.jdbc.SQL`.

## 3. Building the Model and Rendering for MyBatis

```java
import static example.persistence.ProductDynamicSqlSupport.categoryId;
import static example.persistence.ProductDynamicSqlSupport.displayName;
import static example.persistence.ProductDynamicSqlSupport.id;
import static example.persistence.ProductDynamicSqlSupport.product;
import static example.persistence.ProductDynamicSqlSupport.unitPrice;
import static org.mybatis.dynamic.sql.SqlBuilder.isEqualTo;
import static org.mybatis.dynamic.sql.SqlBuilder.isGreaterThanOrEqualTo;
import static org.mybatis.dynamic.sql.SqlBuilder.select;

import java.math.BigDecimal;
import org.mybatis.dynamic.sql.render.RenderingStrategies;
import org.mybatis.dynamic.sql.select.render.SelectStatementProvider;

long requiredCategoryId = 10L;
BigDecimal minimumPrice = new BigDecimal("100000");

SelectStatementProvider statement = select(id, displayName, unitPrice)
        .from(product)
        .where(categoryId, isEqualTo(requiredCategoryId))
        .and(unitPrice, isGreaterThanOrEqualTo(minimumPrice))
        .orderBy(id)
        .build()
        .render(RenderingStrategies.MYBATIS3);
```

`isEqualTo(requiredCategoryId)` and `isGreaterThanOrEqualTo(minimumPrice)` receive Java values. The renderer produces a parameter representation compatible with MyBatis instead of turning values into literals concatenated into SQL.

`RenderingStrategies.MYBATIS3` is part of the integration contract. A strategy that emits named parameters for another engine, such as Spring JDBC, must not be substituted arbitrarily while continuing to call a MyBatis mapper expecting placeholders to work identically.

## 4. What Does the Statement Provider Contain?

For select, two components can be inspected:

```java
String renderedSql = statement.getSelectStatement();
java.util.Map<String, Object> parameters = statement.getParameters();
```

SQL typically takes a shape like:

```sql
SELECT id, display_name, unit_price
FROM product
WHERE category_id = #{parameters.p1,jdbcType=BIGINT}
  AND unit_price >= #{parameters.p2,jdbcType=DECIMAL}
ORDER BY id
```

The corresponding parameter map can be represented as:

```text
p1 -> 10L
p2 -> BigDecimal("100000")
```

Names such as `p1` and `p2`, whitespace formatting, and certain rendering details are managed by the library. Do not write business code assuming "the category parameter is always named p1" across every query.

What must remain intact is that the SQL and parameter map belong to the same rendering pass. Taking the SQL from one query and pairing it with the map from another can cause placeholders to point to wrong values or missing values.

Do not use `statement.toString()` as a default substitute for the SQL getter API. Use the getter or pass the statement provider directly to the mapper per the designed API.

## 5. Result Object

Example using a JavaBean to separate SQL rendering from constructor mapping:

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

The statement provider is not `ProductView` and does not contain rows read from the table. It is solely the input for executing the query; result objects are created during the subsequent mapping step.

## 6. Mapper Receiving the Entire SelectStatementProvider

```java
package example.persistence;

import example.model.ProductView;
import java.util.List;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.SelectProvider;
import org.mybatis.dynamic.sql.select.render.SelectStatementProvider;
import org.mybatis.dynamic.sql.util.SqlProviderAdapter;

public interface ProductMapper {

    @SelectProvider(type = SqlProviderAdapter.class, method = "select")
    @Results({
        @Result(id = true, column = "id", property = "id"),
        @Result(column = "display_name", property = "displayName"),
        @Result(column = "unit_price", property = "unitPrice")
    })
    List<ProductView> selectMany(SelectStatementProvider statement);
}
```

Invocation:

```java
List<ProductView> products = mapper.selectMany(statement);
```

There are three distinct responsibilities:

| Component | Responsibility |
| --- | --- |
| `SelectStatementProvider` | Carries rendered SQL along with parameter values |
| `SqlProviderAdapter.select` | Supplies SQL to MyBatis's provider mechanism |
| MyBatis | Resolves parameter paths, binds JDBC, reads and maps results |

The mapper receives a statement provider, not a standalone `String`. Do not alter the signature to `selectMany(String sql)` while keeping the adapter above.

Nor should you add `@Param("query")` or alter the parameter structure without verifying the adapter contract. Rendered placeholders may use paths such as `parameters.p1` from the root parameter object; wrapping the input under a different name can break path resolution.

## 7. Why Not Split the SQL String from the Map When Calling the Mapper?

A common temptation is extracting:

```java
statement.getSelectStatement();
statement.getParameters();
```

and designing a custom mapper with two parameters for SQL and map. That approach requires a precisely designed custom provider and binding paths; it is no longer the standard `SqlProviderAdapter` mapper contract for statement providers.

For standard flows, passing the rendered object intact keeps SQL and parameters synchronized while using the exact adapter provided by the library.

Do not substitute values from the map into placeholders to construct a "complete" SQL string and execute it. MyBatis must keep data separate from syntax and bind by JDBC type. A name containing single quotes, a decimal number, or a timestamp should not be manually formatted into SQL just because the renderer produced a string.

## 8. Registering the Mapper and Executing in a Session

With direct MyBatis, the mapper still needs to be registered in `Configuration`:

```java
configuration.addMapper(ProductMapper.class);
```

Do not register `ProductDynamicSqlSupport` as a mapper. It only contains table/column metadata. Nor do you need to register `SqlProviderAdapter` itself as an application mapper.

Once an appropriate `SqlSessionFactory` is ready:

```java
try (org.apache.ibatis.session.SqlSession session = factory.openSession()) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    java.util.List<ProductView> products = mapper.selectMany(statement);

    for (ProductView item : products) {
        System.out.println(item.getDisplayName());
    }
}
```

In Spring Boot configured with MyBatis, you can inject the mapper and let the integration layer manage sessions. Building and rendering a statement does not create a separate transaction or alter the current transaction boundary.

## 9. Optional Conditions and Post-Render Parameters

Suppose minimum price can be absent. You can use the matching DSL condition:

```java
.and(unitPrice,
     org.mybatis.dynamic.sql.SqlBuilder
         .isGreaterThanOrEqualToWhenPresent(minimumPrice))
```

If `minimumPrice` is null, this condition is not rendered. The mandatory category condition remains in the example, so the query does not become unfiltered merely because minimum price is missing.

Consequently, the parameter map and placeholder count can differ between two renders. Do not reuse an old map with new SQL and do not hard-code parameter counts across branches.

For empty ID lists or when all optional conditions are absent, define an input policy and verify your library API's behavior. Library safeguards in certain cases do not replace business decisions about query scope.

`0` is still a present value. If a minimum price of zero is valid input, the condition should be kept rather than dropped by an arbitrary truthiness check in the calling layer.

## 10. Inspecting BoundSql Before Execution

To verify how MyBatis interprets the rendered statement, use the configuration containing the mapper:

```java
org.apache.ibatis.mapping.MappedStatement mappedStatement =
        configuration.getMappedStatement(
                "example.persistence.ProductMapper.selectMany");

org.apache.ibatis.mapping.BoundSql boundSql =
        mappedStatement.getBoundSql(statement);

System.out.println(boundSql.getSql());
for (org.apache.ibatis.mapping.ParameterMapping mapping
        : boundSql.getParameterMappings()) {
    System.out.println(mapping.getProperty());
}
```

At this point, the SQL may look like:

```sql
SELECT id, display_name, unit_price
FROM product
WHERE category_id = ?
  AND unit_price >= ?
ORDER BY id
```

Parameter mappings point into the statement provider's structure, such as `parameters.p1` and `parameters.p2` according to the rendered result.

This shows the difference between inspection layers:

| Inspection | What It Confirms |
| --- | --- |
| SQL and map from statement provider | Which structure and data the DSL rendered |
| `BoundSql` | How MyBatis converted placeholders into parameter mappings |
| Real mapper call result | Whether JDBC, schema, and result mapping work together properly |

Do not look at an SQL string containing `?` and conclude values were lost. `?` is the normal result of parameter binding; values are transmitted separately via the driver.

## 11. Same Pattern for UPDATE, Using the Matching Statement Type

Other operations have corresponding statement provider types and adapter methods:

| Operation | Common Type | Adapter Method |
| --- | --- | --- |
| Select | `SelectStatementProvider` | `select` |
| Update | `UpdateStatementProvider` | `update` |
| Delete | `DeleteStatementProvider` | `delete` |
| Single-object insert | `InsertStatementProvider<T>` | `insert` |

Example of an update with a mandatory identifying condition:

```java
org.mybatis.dynamic.sql.update.render.UpdateStatementProvider updateStatement =
        org.mybatis.dynamic.sql.SqlBuilder.update(product)
                .set(displayName).equalTo("Bàn phím cơ")
                .where(id, isEqualTo(42L))
                .build()
                .render(RenderingStrategies.MYBATIS3);
```

Mapper adds the matching method:

```java
@org.apache.ibatis.annotations.UpdateProvider(
    type = SqlProviderAdapter.class,
    method = "update"
)
int update(
    org.mybatis.dynamic.sql.update.render.UpdateStatementProvider statement);
```

Then call `mapper.update(updateStatement)`. Do not pass an `UpdateStatementProvider` into a mapper method declared to accept `SelectStatementProvider`.

Do not generalize that every statement type shares the exact same map structure and getters as select. Insert has its own row data model and related configuration; generated keys must be configured according to the mapper, driver, and database contract rather than appearing automatically upon rendering.

For write operations, affected row counts and commit/rollback must still be handled within proper application transaction boundaries.

## 12. Results Still Require Separate Mapping

Properly rendered SQL does not mean `ProductView` automatically gets every value. The `display_name` column still differs from the `displayName` property, which is why the mapper example declared `@Results`.

Other valid approaches include alias projections or an appropriate auto-mapping configuration. For records and immutable classes, an appropriate constructor mapping contract is required.

If a mapper returns a single object instead of a list, valid row multiplicity must still be established. The statement provider does not automatically append a one-row limit just because the Java return type is a single object.

If a list needs deterministic ordering, keep an appropriate `ORDER BY`. If the result set is large, design pagination or limits for actual needs; rendering does not apply pagination automatically.

## 13. Common Mistakes

| Symptom | What to Cross-Check |
| --- | --- |
| `render` not found on builder | Using core `SQL` builder instead of MyBatis Dynamic SQL API, or wrong DSL stage |
| Adapter not found | Missing dependency or wrong package import |
| SQL contains placeholder syntax incompatible with MyBatis | Using a rendering strategy meant for a different execution engine |
| Parameter lookup failure | Mapper signature, `@Param`, or root object altered placeholder paths |
| SQL has parameters but binds wrong values | SQL and map are not from the same render pass or were edited manually |
| Mismatched provider method | Adapter method does not match the statement provider type |
| SQL runs but DTO is missing fields | Result mapping or projection mismatch |
| Written data is not durably saved | Check transactions and commits, not only the rendering step |

When an error occurs, capture a minimal reproduction containing the DSL, rendered SQL, required parameter types/values, and mapper signature. Then isolate whether the failure occurred during rendering, adapter dispatch, JDBC binding, or result mapping.

## 14. Testing the Rendering and Mapper Flow

A meaningful test should cover both sides:

1. Verify rendered SQL contains the expected columns, conditions, and ordering, and the map contains the right input values.
2. Call the real mapper with that statement and check result data against a suitable database.

Scenarios to include:

| Input | Expectation |
| --- | --- |
| Valid category and minimum price | Both conditions rendered, values bound with right types |
| Optional price filter null | Price condition absent, category condition retained |
| Minimum price equal to 0 | Value 0 preserved as a real condition |
| No matching rows | Empty result list |
| Name or string containing quotes in an extended query | Still bound as data |
| Changed projection | Result mapping remains accurate for new columns/aliases |

Do not force tests to depend on specific auto-generated parameter names if that is not a contract requiring protection. Verify meaningful values, types, and structure; use `BoundSql` when inspecting how MyBatis connects to the renderer.

A mocked mapper can verify the service layer passes a statement, but it does not prove the adapter and JDBC coordinated properly. Integration tests provide evidence for that part.

## 15. Keeping the Statement as a Synchronized Unit

After rendering, treat the SQL and parameters as a single unit and pass the matching statement provider type into the corresponding mapper. Let the adapter supply SQL, MyBatis bind data, and result mapping construct target objects.

This keeps boundaries clear: the DSL expresses query intent, the renderer emits MyBatis-compatible syntax, the statement provider carries execution data, and the mapper remains the application's data-access contract.