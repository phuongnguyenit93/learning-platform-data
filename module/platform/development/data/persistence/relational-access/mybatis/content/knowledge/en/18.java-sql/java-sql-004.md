# Coordinating the SQL Builder with Provider Methods

The SQL builder and SQL provider solve two different tasks. `org.apache.ibatis.jdbc.SQL` helps build SQL clauses in Java. A provider method is the entry point MyBatis calls to obtain the SQL string for a mapped statement. When coordinated properly, the builder creates structure, the provider connects that structure to Mapper parameters, and MyBatis binds values and maps results.

This lesson builds a product search query with filtering, sorting, and pagination, then reuses the filter logic for a `COUNT` query. The goal is a complete, easily verifiable flow from Java call to executed SQL.

Examples use Java 17 and a MyBatis version with `LIMIT(String)` and `OFFSET(String)` APIs on the builder. Pagination SQL targets PostgreSQL; adjust it if your target database management system uses different syntax.

## 1. Responsibility Boundaries

```mermaid
flowchart LR
    A[Service calls Mapper] --> B[MyBatis names parameters]
    B --> C[Provider receives parameters]
    C --> D[SQL builder builds statement]
    D --> E[Provider returns String]
    E --> F[MyBatis creates BoundSql]
    B --> F
    F --> G[JDBC binds and executes]
    G --> H[Result mapping]
```

| Component | Responsibility |
| --- | --- |
| Service or request-handling layer | Prepares valid criteria, decides unit of work |
| Mapper interface | Declares parameter names, return type, and provider used |
| Provider | Extracts the right parameters and coordinates SQL construction |
| SQL builder | Assembles clauses according to the specified structure |
| MyBatis and JDBC | Resolves placeholders, binds values, executes, and converts results |

The builder does not register statements automatically. The provider does not open sessions automatically. A string containing `#{...}` is not yet SQL understood by JDBC until it passes through the appropriate MyBatis processing mechanism.

## 2. Problem Statement and Input Model

Suppose the `product` table has the following columns:

```text
id
name
category_id
unit_price
active
```

The API supports filtering by category, minimum price, and active status. Callers can choose sorting by ID or by ascending price.

### 2.1. Sort Options

```java
package com.example.catalog;

public enum ProductSort {
    ID_ASC,
    PRICE_ASC
}
```

### 2.2. Search Criteria

```java
package com.example.catalog;

import java.math.BigDecimal;
import java.util.Objects;

public final class ProductQuery {
    private final Long categoryId;
    private final BigDecimal minPrice;
    private final Boolean active;
    private final ProductSort sort;

    public ProductQuery(
            Long categoryId,
            BigDecimal minPrice,
            Boolean active,
            ProductSort sort) {
        if (minPrice != null && minPrice.signum() < 0) {
            throw new IllegalArgumentException("minPrice must not be negative");
        }
        this.categoryId = categoryId;
        this.minPrice = minPrice;
        this.active = active;
        this.sort = Objects.requireNonNull(sort, "sort");
    }

    public Long getCategoryId() {
        return categoryId;
    }

    public BigDecimal getMinPrice() {
        return minPrice;
    }

    public Boolean getActive() {
        return active;
    }

    public ProductSort getSort() {
        return sort;
    }
}
```

The contract uses `null` to represent not applying a filter. Specifically, `Boolean active` has three meaningful states:

| Value | Meaning |
| --- | --- |
| `null` | Do not filter by active status |
| `true` | Only active products |
| `false` | Only inactive products |

Therefore, the SQL-building branch must check `active != null`, not just whether the value equals `true`.

## 3. Result Object

```java
package com.example.catalog;

import java.math.BigDecimal;

public class ProductSummary {
    private Long id;
    private String name;
    private BigDecimal price;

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

    public BigDecimal getPrice() {
        return price;
    }

    public void setPrice(BigDecimal price) {
        this.price = price;
    }
}
```

The `unit_price` column will be explicitly mapped to the `price` property. This decouples SQL construction from assuming column names must match Java names identically.

## 4. Mapper Declares Provider and Parameter Contract

```java
package com.example.catalog;

import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.SelectProvider;

public interface ProductMapper {

    @SelectProvider(type = ProductSqlProvider.class, method = "search")
    @Results(id = "productSummaryMap", value = {
        @Result(id = true, column = "id", property = "id"),
        @Result(column = "name", property = "name"),
        @Result(column = "unit_price", property = "price")
    })
    List<ProductSummary> search(
            @Param("query") ProductQuery query,
            @Param("limit") int limit,
            @Param("offset") long offset);

    @SelectProvider(type = ProductSqlProvider.class, method = "count")
    long count(@Param("query") ProductQuery query);
}
```

The names `query`, `limit`, and `offset` form the contract for the provider and placeholders. They are not inferred from column names.

The two methods have different return types:

- `search` needs a result map for each product.
- `count` returns a numeric value and does not use `ProductSummary`'s map.

Do not attach the list result map to `COUNT` just because both share a filter set.

## 5. Provider Uses the Builder and a Shared Filter Helper

```java
package com.example.catalog;

import java.util.Map;
import org.apache.ibatis.jdbc.SQL;

public final class ProductSqlProvider {
    private ProductSqlProvider() {
    }

    public static String search(Map<String, Object> parameters) {
        ProductQuery query = requireQuery(parameters);
        int limit = (Integer) parameters.get("limit");
        long offset = (Long) parameters.get("offset");
        if (limit < 1 || limit > 200 || offset < 0) {
            throw new IllegalArgumentException("Invalid pagination");
        }

        SQL sql = new SQL()
                .SELECT("p.id, p.name, p.unit_price")
                .FROM("product p");
        applyFilters(sql, query);
        applyOrder(sql, query.getSort());

        return sql.LIMIT("#{limit}")
                .OFFSET("#{offset}")
                .toString();
    }

    public static String count(Map<String, Object> parameters) {
        ProductQuery query = requireQuery(parameters);
        SQL sql = new SQL()
                .SELECT("COUNT(*)")
                .FROM("product p");
        applyFilters(sql, query);
        return sql.toString();
    }

    private static ProductQuery requireQuery(Map<String, Object> parameters) {
        Object value = parameters.get("query");
        if (!(value instanceof ProductQuery query)) {
            throw new IllegalArgumentException("query is required");
        }
        return query;
    }

    private static void applyFilters(SQL sql, ProductQuery query) {
        if (query.getCategoryId() != null) {
            sql.WHERE("p.category_id = #{query.categoryId}");
        }
        if (query.getMinPrice() != null) {
            sql.WHERE("p.unit_price >= #{query.minPrice}");
        }
        if (query.getActive() != null) {
            sql.WHERE("p.active = #{query.active}");
        }
    }

    private static void applyOrder(SQL sql, ProductSort sort) {
        switch (sort) {
            case ID_ASC -> sql.ORDER_BY("p.id ASC");
            case PRICE_ASC -> sql.ORDER_BY("p.unit_price ASC, p.id ASC");
        }
    }
}
```

The helpers mutate the local builder owned by the current method. They do not retain the builder for reuse on another call and do not mutate input data.

`applyFilters` has a specific contract: the base table is aliased as `p`, and the parameter object is named `query` by the mapper. Sharing the helper is valid only as long as both statements maintain that contract. If a query changes the alias or parameter name, update or split the helper accordingly.

`COUNT` has no `ORDER BY` and no pagination. It shares the filter conditions rather than copying the entire paged query SQL and trying to strip clauses via string manipulation.

### Why Are Numbers in the Map Cast Differently?

The Mapper declares `limit` as `int`, so the parameter map contains `Integer`. The Mapper declares `offset` as `long`, so the map contains `Long`. Do not cast one numeric wrapper to another just because both are numbers.

If a provider is designed to receive data of uncertain type, perform explicit type checks or intentional conversions. In this example, the Mapper signature establishes a strict contract for these two values.

## 6. From Builder to Bindable SQL

Suppose you call:

```java
ProductQuery query = new ProductQuery(
        10L,
        new BigDecimal("50.00"),
        Boolean.TRUE,
        ProductSort.PRICE_ASC);

List<ProductSummary> page = mapper.search(query, 20, 0L);
```

The provider generates SQL shaped like:

```sql
SELECT p.id, p.name, p.unit_price
FROM product p
WHERE p.category_id = #{query.categoryId}
  AND p.unit_price >= #{query.minPrice}
  AND p.active = #{query.active}
ORDER BY p.unit_price ASC, p.id ASC
LIMIT #{limit} OFFSET #{offset}
```

MyBatis parses the paths and creates the equivalent JDBC statement:

```sql
SELECT p.id, p.name, p.unit_price
FROM product p
WHERE p.category_id = ?
  AND p.unit_price >= ?
  AND p.active = ?
ORDER BY p.unit_price ASC, p.id ASC
LIMIT ? OFFSET ?
```

Category, minimum price, active status, and pagination values are passed separately to the driver. The provider does not need to escape or quote each value manually.

The builder does not resolve `#{query.minPrice}` itself. It keeps the expression as text for MyBatis to process afterward. This is why you cannot take the raw string returned by a provider, send it straight to a JDBC `Statement`, and expect MyBatis placeholders to work.

## 7. Structural Choices Must Be Controlled by the Application

Filter data is bound; SQL identifiers and structural fragments must be chosen from a valid set.

The example uses an enum to choose one of two fixed `ORDER BY` clauses. Do not replace it with:

```java
sql.ORDER_BY(userSuppliedColumn);
```

and also do not use:

```java
sql.ORDER_BY("#{sortColumn}");
```

The first inserts raw text directly into SQL. The second binds a value rather than interpreting that value as a column name for sorting.

Similarly, `sql.WHERE("p.name = '" + userInput + "'")` still concatenates data into SQL. Passing the string to a builder adds no protection mechanism. Return a fragment containing a placeholder and keep the value in the parameter object.

## 8. Reusing Filters Does Not Mean Every COUNT Is Simple

In this example, each row of the `product` table corresponds to one product, so `COUNT(*)` counts matching products accurately.

If you add a `JOIN` to a table with multiple child rows per product, a single product may appear multiple times. In that case:

- `COUNT` may need to count distinct product keys or use an appropriate subquery.
- The paged query needs to paginate the root entity rather than slicing across joined rows of the same aggregate.
- A filter placed in `JOIN` or `HAVING` may not be reusable verbatim like flat `WHERE` conditions.

Do not force a shared helper just to reduce line count if two statements no longer share the same semantics. You can isolate identifying the set of matching product IDs and base both the page and `COUNT` on that set, depending on the actual query.

Data can also change between calls to `count` and `search`. If the API requires the total count and page to reflect the same snapshot, design the transaction with an isolation level suited to the database management system. Having two methods share a provider does not create that consistency.

## 9. Organizing Dialect-Dependent Parts

The `SQL` builder does not automatically detect PostgreSQL, MySQL, SQL Server, or Oracle to translate all syntax. Pagination methods emit their respective SQL forms and do not guarantee that every database accepts them.

When a module supports multiple dialects, you can:

- Separate providers or methods by meaningful query variants.
- Use `ProviderContext` together with the configured database ID to select dialect-dependent SQL parts.
- Use a dedicated pagination helper if the remaining parts are genuinely shared.

There is no need to build multi-layered abstractions for an application using a single database management system. What matters is making clear which parts depend on the dialect and in which environment they are tested.

Beyond syntax, the driver determines support for parameter binding in specific positions. Even though the builder allows passing a placeholder string to `LIMIT`, confirm that your target driver and database handle that usage correctly.

## 10. Testing the Provider with Contract-Compliant Parameter Data

You can test the generated SQL without opening a connection:

```java
Map<String, Object> parameters = Map.of(
        "query", new ProductQuery(
                10L, new BigDecimal("50.00"), false, ProductSort.ID_ASC),
        "limit", 20,
        "offset", 0L);

String sql = ProductSqlProvider.search(parameters);

assertTrue(sql.contains("#{query.categoryId}"));
assertTrue(sql.contains("#{query.minPrice}"));
assertTrue(sql.contains("#{query.active}"));
assertTrue(sql.contains("#{limit}"));
assertTrue(sql.contains("#{offset}"));
```

The value `false` in the example checks an important boundary: the filter must still appear. If the code wrote `if (Boolean.TRUE.equals(query.getActive()))`, querying inactive products would lose the condition.

Verify `COUNT` has no pagination and uses the required filters. Do not just check for the existence of a `WHERE` string; verify that input branches affect the SQL according to contract.

## 11. Inspecting BoundSql of the Mapped Statement

The next layer of verification lets MyBatis resolve the provider and placeholders itself:

```java
Configuration configuration = new Configuration();
configuration.addMapper(ProductMapper.class);

MappedStatement statement = configuration.getMappedStatement(
        "com.example.catalog.ProductMapper.search");
BoundSql boundSql = statement.getBoundSql(parameters);

List<String> propertyPaths = boundSql.getParameterMappings().stream()
        .map(ParameterMapping::getProperty)
        .toList();

assertEquals(List.of(
        "query.categoryId",
        "query.minPrice",
        "query.active",
        "limit",
        "offset"), propertyPaths);
```

Imports belong to:

```java
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.mapping.BoundSql;
import org.apache.ibatis.mapping.ParameterMapping;
```

`parameters` is the map constructed in the previous section. This check demonstrates that MyBatis finds the right provider method and parses the paths correctly. It does not execute SQL and does not prove JDBC values or result mappings are right.

If `@Param("query")` is renamed to something else, `BoundSql` checks together with real mapper tests help catch unupdated placeholders.

## 12. Integration Testing by Search Behavior

A small dataset makes boundaries easy to observe:

| id | name | category_id | unit_price | active |
| --- | --- | --- | --- | --- |
| 1 | Sách | 10 | 100.00 | true |
| 2 | Bút | 10 | 20.00 | false |
| 3 | Túi | 20 | 200.00 | true |
| 4 | Cốc | 10 | 80.00 | true |

With category 10, minimum price 50, and `active = true`, the matching results are ID 4 then ID 1 when sorted by price. `COUNT` must be 2. Pages of size 1 return the two products sequentially at offsets 0 and 1.

Additional cases to confirm:

| Case | Expectation |
| --- | --- |
| All filters null | Queries the entire eligible set with bounded pagination |
| `active = false` | Only inactive products, not skipping the filter |
| A filter with no match | Empty list and `COUNT` equals 0 |
| Two products with same price | `ID` criterion preserves deterministic order |
| Out-of-range limit or negative offset | Rejected according to provider contract |
| Consecutive calls with different criteria | No condition from a previous call is retained |
| Price column | `unit_price` maps accurately to `price` |

Tests must run through the real Mapper on a configuration matching the database management system. A mock returning a hardcoded `List<ProductSummary>` cannot verify the provider, placeholders, or mapping.

## 13. Applying the Same Pattern to Write Providers

This coordination also works with `@InsertProvider`, `@UpdateProvider`, and `@DeleteProvider`:

- The provider accepts clearly named parameters.
- The builder uses `INSERT_INTO` and `VALUES`, `UPDATE` and `SET`, or `DELETE_FROM`.
- The SQL retains placeholders for data.
- The Mapper declares the DML return type and required options.

However, write providers need additional control over impact scope. A branch that omits `WHERE` can turn an ID-based operation into a full-table update or delete. A patch that omits `SET` can produce invalid SQL.

Generated keys, affected row counts, batching, and rollbacks are not handled by the builder. When migrating a fixed `INSERT` statement to a provider, preserve its key-retrieval configuration and transaction contract rather than just moving the SQL string.

## 14. Common Mistakes When Combining Both Mechanisms

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Provider returns builder instead of string as contracted | MyBatis does not receive SQL of the expected type | Return `sql.toString()` |
| Placeholders follow helper variable names | Binding cannot find Mapper parameter | Use names from `@Param` and right property paths |
| Using a static builder | Condition leakage or concurrency bugs | Create a local builder each time |
| COUNT copies ORDER BY and LIMIT | Wrong counting purpose or incompatible syntax | Share conditions, build SELECT and pagination separately |
| Boolean false treated as absent | Result broader than requested | Distinguish `null` from `false` |
| Concatenating values into WHERE | Data becomes SQL structure | Use placeholders |
| Assuming builder understands dialect | Statement fails on another database | Separate dialect-dependent parts and test |
| Testing SQL only by string checks | Misses binding, JDBC, and mapping | Add `BoundSql` and boundary integration tests |

## 15. Key Takeaways

The provider is the bridge between the Mapper contract and the SQL-building method. The builder structures the statement; MyBatis continues to own placeholder parsing, binding, and mapping.

A maintainable design keeps parameter names consistent, uses a fresh builder on each invocation, and shares only parts that truly share semantics. For paged queries and `COUNT`, reusing filters reduces divergence, but you must still account for `JOIN` cardinality, root-entity pagination, and business snapshot requirements.