# Distinguishing the Core SQL Builder from the MyBatis Dynamic SQL Library

`org.apache.ibatis.jdbc.SQL` and MyBatis Dynamic SQL both help generate SQL in Java, but they are two different tools. The core builder organizes clauses from SQL string fragments; the MyBatis Dynamic SQL library provides a DSL with table, column, and condition objects along with a SQL and parameter rendering step.

Distinguishing them properly helps you choose dependencies, imports, return types, and how to connect with mappers. It is also necessary to separate the MyBatis Dynamic SQL library name from the general concept of dynamic SQL, such as `<if>` and `<foreach>` tags in MyBatis XML.

## 1. Three Concepts Often Lumped Together as "Dynamic SQL"

| Concept | Example | Characteristics |
| --- | --- | --- |
| Dynamic SQL in XML or script annotations | `<if>`, `<where>`, `<foreach>` | Uses tags to generate SQL based on parameters |
| MyBatis core SQL builder | `org.apache.ibatis.jdbc.SQL` | Uses Java methods to assemble clauses and string fragments |
| MyBatis Dynamic SQL library | `SqlBuilder`, `SqlColumn`, `RenderingStrategies` | Uses a Java DSL, metadata, and a statement model with a rendering step |

Using an `if` in a provider to conditionally add `WHERE` is also building dynamic SQL in the general sense. It does not mean the project is using the library named MyBatis Dynamic SQL.

## 2. Dependencies and Imports Identify the Tool

| Tool | Maven Coordinates | Typical Imports |
| --- | --- | --- |
| Core builder | `org.mybatis:mybatis` | `org.apache.ibatis.jdbc.SQL` |
| MyBatis Dynamic SQL | `org.mybatis.dynamic-sql:mybatis-dynamic-sql` | `org.mybatis.dynamic.sql.SqlBuilder`, `org.mybatis.dynamic.sql.SqlColumn` |

The core builder is included in the MyBatis artifact. MyBatis Dynamic SQL is a separate library in the MyBatis ecosystem; when used with MyBatis mappers, the application needs the corresponding dependencies and integration configuration.

Do not look only at short class names in your IDE. Both codebases might be called "SQL builder" in conversation, yet importing `org.apache.ibatis.jdbc.SQL` is completely different from statically importing from `org.mybatis.dynamic.sql.SqlBuilder`.

The examples below demonstrate two common Java APIs; projects must select dependency versions compatible with their Java and MyBatis setup. Do not change dependency versions just to follow a different syntax style if your current goal does not call for it.

## 3. Core SQL Builder: Accepts Fragments, Returns an SQL String

Provider example using the core builder:

```java
package example.persistence;

import org.apache.ibatis.jdbc.SQL;

public final class CoreProductSqlProvider {

    private CoreProductSqlProvider() {
    }

    public static String findByName() {
        SQL sql = new SQL();
        sql.SELECT("id, display_name");
        sql.FROM("product");
        sql.WHERE("display_name = #{name}");
        sql.ORDER_BY("id");
        return sql.toString();
    }
}
```

The builder manages the placement of `SELECT`, `FROM`, `WHERE`, `ORDER BY`, and how parts are combined. However, table names, column names, and expressions are all strings.

For example, `sql.WHERE("dispay_name = #{name}")` still compiles because the compiler does not know `dispay_name` is a misspelled column name. The error only surfaces when the query meets the real schema.

The product name value is not inside the builder yet. The returned string retains the `#{name}` placeholder; MyBatis extracts the value from the mapper parameter to bind afterward.

## 4. Connecting the Core Builder to a Mapper

Result object shared by both approaches:

```java
package example.model;

public class ProductView {
    private Long id;
    private String displayName;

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
}
```

Mapper for the core provider:

```java
package example.persistence;

import example.model.ProductView;
import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.SelectProvider;

public interface CoreProductMapper {

    @SelectProvider(type = CoreProductSqlProvider.class, method = "findByName")
    @Results({
        @Result(id = true, column = "id", property = "id"),
        @Result(column = "display_name", property = "displayName")
    })
    List<ProductView> findByName(@Param("name") String name);
}
```

Invocation:

```java
List<ProductView> products = coreMapper.findByName("Bàn phím");
```

The flow is:

```text
Core builder
    -> String with #{name}
    -> MyBatis reads name from mapper parameter
    -> PreparedStatement and result mapping
```

The provider does not have to take `name` if the SQL structure is always identical. When conditions need to be added or omitted, the provider can accept appropriate parameters and use Java `if` statements, yet it still returns an SQL string.

## 5. MyBatis Dynamic SQL: Modeling Tables and Columns as Objects

With the MyBatis Dynamic SQL library, there is typically a support class containing table and column metadata:

```java
package example.persistence;

import java.sql.JDBCType;
import org.mybatis.dynamic.sql.SqlColumn;
import org.mybatis.dynamic.sql.SqlTable;

public final class ProductDynamicSqlSupport {
    public static final Product product = new Product();
    public static final SqlColumn<Long> id = product.id;
    public static final SqlColumn<String> displayName = product.displayName;

    private ProductDynamicSqlSupport() {
    }

    public static final class Product extends SqlTable {
        public final SqlColumn<Long> id = column("id", JDBCType.BIGINT);
        public final SqlColumn<String> displayName =
                column("display_name", JDBCType.VARCHAR);

        public Product() {
            super("product");
        }
    }
}
```

Here `id` is not merely the string `"id"`; it is a `SqlColumn<Long>` belonging to the `product` table model. `displayName` is a `SqlColumn<String>` describing the `display_name` column.

Metadata lets the DSL express relationships between columns, Java types, and conditions. It can be written by hand or generated by a code generator configured for the project.

Metadata does not read and verify the schema on every compile. If a column name is mistyped or the metadata has drifted out of date with migrations, errors can still occur when executing SQL against the database.

## 6. Building and Rendering a SELECT with the DSL

```java
import static example.persistence.ProductDynamicSqlSupport.displayName;
import static example.persistence.ProductDynamicSqlSupport.id;
import static example.persistence.ProductDynamicSqlSupport.product;
import static org.mybatis.dynamic.sql.SqlBuilder.isEqualTo;
import static org.mybatis.dynamic.sql.SqlBuilder.select;

import org.mybatis.dynamic.sql.render.RenderingStrategies;
import org.mybatis.dynamic.sql.select.render.SelectStatementProvider;

SelectStatementProvider statement = select(id, displayName)
        .from(product)
        .where(displayName, isEqualTo("Bàn phím"))
        .orderBy(id)
        .build()
        .render(RenderingStrategies.MYBATIS3);
```

Three levels must be distinguished:

1. The DSL describes column selection, table, conditions, and ordering.
2. `build()` constructs the statement model.
3. `render(...)` produces an object containing SQL along with parameters according to the target strategy.

The `SelectStatementProvider` object can supply the SQL and parameter map, for instance via `getSelectStatement()` and `getParameters()`. Placeholders rendered for MyBatis typically take the form of paths into the parameter map, such as `#{parameters.p1,jdbcType=VARCHAR}`; specific naming details are managed by the renderer.

The value `"Bàn phím"` is passed into the DSL condition and managed within the parameter model, rather than concatenated into a quoted SQL literal.

`build()` and `render()` do not execute the query yet. Execution still requires a mapper or an integration mechanism supported by the library.

## 7. Mapper Using Statement Provider and Adapter

```java
package example.persistence;

import example.model.ProductView;
import java.util.List;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.SelectProvider;
import org.mybatis.dynamic.sql.select.render.SelectStatementProvider;
import org.mybatis.dynamic.sql.util.SqlProviderAdapter;

public interface DynamicProductMapper {

    @SelectProvider(type = SqlProviderAdapter.class, method = "select")
    @Results({
        @Result(id = true, column = "id", property = "id"),
        @Result(column = "display_name", property = "displayName")
    })
    List<ProductView> selectMany(SelectStatementProvider statement);
}
```

Using the rendered statement:

```java
List<ProductView> products = dynamicMapper.selectMany(statement);
```

Corresponding flow:

```text
Metadata + DSL + values
    -> Statement model
    -> Rendered to SQL and parameter map
    -> SelectStatementProvider
    -> SqlProviderAdapter
    -> MyBatis / JDBC / result mapping
```

Do not change this mapper to `findByName(@Param("name") String name)` while keeping the adapter and expect everything to be equivalent automatically. The adapter works with the input shape specified by the MyBatis Dynamic SQL API.

Nor should you arbitrarily add or change `@Param` around the statement provider object: doing so can alter the parameter paths used by the rendered SQL. Keep the mapper signature aligned with the library's adapter and statement type.

## 8. Three Roles Containing the Word "Provider"

| Name | Role |
| --- | --- |
| `CoreProductSqlProvider` in the example | An application-written class with methods returning `String` |
| `SelectStatementProvider` | A MyBatis Dynamic SQL object carrying rendered SQL and parameters |
| `SqlProviderAdapter` | The library's integration class allowing MyBatis provider annotations to consume that statement |

These are not three ways of naming the same class. In the core example, the application itself supplies a method returning SQL. In the DSL example, the application builds the statement while the adapter handles connecting to MyBatis's provider mechanism.

This distinction is especially helpful when diagnosing errors. An error about a missing method in `CoreProductSqlProvider` differs from an error passing the wrong input type into a mapper using `SqlProviderAdapter`.

## 9. Comparing by Responsibility

| Criterion | Core Builder `SQL` | MyBatis Dynamic SQL |
| --- | --- | --- |
| Where provided | MyBatis core artifact | Separate library |
| Query-building unit | SQL string fragments | Column/table metadata and DSL components |
| Typical build output | `String` | Statement model, then statement provider after rendering |
| Input values | Usually in mapper parameters; SQL holds author-written placeholders | DSL conditions capture values; renderer generates matching parameters |
| Column names | Strings managed by the developer | Usually grouped in `SqlColumn` and support classes |
| Type checking | Minimal constraints between string expressions and Java types | Type checking across many DSL operations via generics |
| Mapper integration | Application-written provider or suitable SQL declaration | Library's adapter and statement providers |
| Result mapping | Still required | Still required |

The DSL helps the compiler catch certain invalid type combinations, such as using a condition incompatible with the declared column type. However, do not interpret "typed" as "every SQL statement is valid".

Actual schema, data constraints, join semantics, dialect, and custom fragments still need testing. Both tools can be misused if SQL structure and data contracts are unclear.

## 10. Dynamic SQL with Optional Conditions

With the core builder, an optional condition is typically expressed using `if`:

```java
if (name != null) {
    sql.WHERE("display_name = #{name}");
}
```

With MyBatis Dynamic SQL, the library provides conditions that handle presence, such as:

```java
.where(displayName,
       org.mybatis.dynamic.sql.SqlBuilder.isEqualToWhenPresent(name))
```

Do not convert one syntax to the other merely by renaming methods. Verify the policy when `name` is null, when all conditions are omitted, and when an input is an empty collection.

The library includes protective checks in certain statement-building scenarios, including situations where conditions do not render. Specific behavior must be verified against your project's API version and configuration; do not treat the library's presence as a guarantee that every update/delete always has the intended conditions.

With both tools, define clearly what "do not filter", "no results", and "invalid input" mean. These three meanings must not be conflated simply because a value is null or a list is empty.

## 11. INSERT, UPDATE, and DELETE Also Have Two API Models

The core builder uses methods such as:

```java
new org.apache.ibatis.jdbc.SQL()
        .INSERT_INTO("product")
        .VALUES("display_name", "#{displayName}")
        .toString();
```

Or:

```java
new org.apache.ibatis.jdbc.SQL()
        .UPDATE("product")
        .SET("display_name = #{displayName}")
        .WHERE("id = #{id}")
        .toString();
```

MyBatis Dynamic SQL has dedicated DSLs and statement providers for insert, update, and delete, with corresponding value mapping, conditions, and rendering. Do not pass a library statement object into a core provider expecting an arbitrary parameter `Map` and treat them as directly interchangeable.

When migrating a write operation from one tool to the other, re-verify generated keys if any, parameter names/paths, nullability, identifying conditions, and affected row counts. Transactions remain managed by the application and its MyBatis integration layer.

## 12. What Neither Tool Does Automatically

Neither the core builder's `.toString()` nor the DSL's `.render(...)` commits data automatically. Both create a statement representation for another component to execute.

Neither tool automatically decides:

- Which data the caller is authorized to read or modify.
- Whether null means skip, search for null, or clear content.
- Whether a data row satisfies business validity constraints.
- Whether the query uses indexes effectively and returns sufficiently little data.
- Whether a list screen needs pagination or batch loading of relationships.

MyBatis Dynamic SQL does not replace `SqlSessionFactory`, mappers, and result mapping just because it provides a DSL. Similarly, the core builder does not gain schema metadata or type safety just because SQL is built with Java methods.

## 13. Choosing a Tool Based on Actual Needs

The core builder fits when the project already uses MyBatis, the number of Java-built queries is modest, and the team wants direct control over SQL fragments without adding a DSL library.

MyBatis Dynamic SQL is worth considering when the project benefits from reusable table/column models, many queries are composed in Java, and the gains from metadata and type checking outweigh the cost of learning the API and maintaining support classes.

| Need | Direction to Consider |
| --- | --- |
| A small provider with a few conditions | The core builder is usually sufficient to organize the statement |
| Many repetitive operations over the same column metadata | A DSL can help centralize definitions |
| Well-understood, long specialized SQL | XML or directly written SQL may still be easier to read |
| Project already has generated code for MyBatis Dynamic SQL | Continue following the generated statement provider and mapper contract |
| Only want to avoid manually joining `AND`/commas | Does not necessarily require changing the entire query model |

Do not add a dependency merely because the two tool names sound similar or out of a belief that a DSL automatically makes SQL run faster. Performance primarily depends on the final SQL, bound values, schema, and data.

## 14. Controlled Testing and Migration

With the core builder, you can verify the SQL string returned by the provider, then call the real mapper to confirm binding and mapping.

With MyBatis Dynamic SQL, you can verify the rendered SQL along with the parameter map, then call the adapter-backed mapper to verify the full flow.

When migrating, pick one small query and compare:

1. Which columns are projected and which aliases are used.
2. The condition set, grouping parentheses, and null handling.
3. Sort order, limits, and pagination if applicable.
4. Bound values and important JDBC types.
5. Objects or row counts received from the real mapper.

Renderer-generated parameter names may differ from legacy placeholder names; this is not necessarily a bug if the statement and bound data remain equivalent. Conversely, nearly identical SQL that drops a mandatory condition is a behavioral change that must be caught.

## 15. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| Using `<if>` means using the MyBatis Dynamic SQL library | That may simply be core/XML language driver dynamic SQL |
| Importing `SQL` is enough to use `SqlColumn` and `RenderingStrategies` | DSL types belong to a separate dependency |
| `SQL.toString()` also returns the value map | The core builder returns a string; mapper parameters are managed separately |
| A rendered statement provider is the query result | It describes SQL and parameters, not rows read from a table |
| Because the DSL is typed, the schema is always accurate | Metadata can still be wrong or out of date relative to the database |
| Using the DSL removes the need for result mapping | MyBatis still needs to map columns to Java objects |
| Having a builder removes concerns about parameter binding | Custom fragments must still keep structure separate from data |

The practical distinction lies in inspecting what is produced after statement construction. The core builder yields an SQL string with application-managed placeholders. MyBatis Dynamic SQL yields a model that renders into SQL and parameters according to the library API. From there, choose the mapper, adapter, and testing approach matching the tool in use.