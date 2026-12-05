# When Should You Switch to Custom Mapping with Neo4jClient?

Spring Data Neo4j (SDN) can map repository query results into entities, projections, or simple result types. For many use cases, this built-in mapping is clear and easy to maintain. However, some queries return aggregated data, computed values, nested structures, or data types that require conversion using custom rules. In those situations, `Neo4jClient` lets the application control how each Cypher record is converted into a Java object.

The decision to switch to custom mapping should be based on the output data shape and conversion requirements. `Neo4jClient` does not automatically make queries faster; its main benefit is control over the result, avoiding loading unnecessary entity graphs and mapping the exact data the use case requires.

## 1. Start with Default Repository Mapping

When a query returns nodes matching a declared entity, a repository method with `@Query` is usually the simplest choice:

```java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface ProductRepository extends Neo4jRepository<Product, String> {

    @Query("""
        MATCH (p:Product {sku: $sku})
        RETURN p
        """)
    Optional<Product> findProduct(@Param("sku") String sku);
}
```

The query returns the `Product` node, so SDN can use the entity's metadata to map its declared properties and relationships. If the result is a simple set of fields, a projection can also work:

```java
public interface ProductNameView {
    String getSku();
    String getName();
}
```

```java
@Query("""
    MATCH (p:Product {sku: $sku})
    RETURN p.sku AS sku, p.name AS name
    """)
Optional<ProductNameView> findName(@Param("sku") String sku);
```

When aliases in `RETURN` match projection accessors and data types are compatible, default mapping keeps the repository concise. There is no need to introduce `Neo4jClient` just to rename a couple of columns or read an ordinary entity.

## 2. Signs That Custom Mapping Is Needed

Consider `Neo4jClient` when the Cypher result differs significantly from an entity structure or requires custom conversion logic:

1. **Aggregated results:** the query returns `count`, `sum`, `collect`, distances, or ranking scores rather than a single entity node.
2. **Multiple data shapes in one record:** a row combines node information, relationship properties, value lists, and computed metrics.
3. **Nested structures:** the result contains lists of maps, subgroups, or data grouped by a key.
4. **Specialized type conversion:** you need to handle `null`, temporal types, points, durations, or custom Java types.
5. **Application-rule mapping:** you need to normalize values, convert units, apply fallbacks, or combine multiple fields into a value object.
6. **Specialized read-only data:** you do not want to load an entire entity graph just to render a report or screen.

If you only need an entity or a simple projection, prefer repository mapping. If you find yourself writing complex conversion logic in a service after receiving `Map<String, Object>`, moving that logic into an explicit mapper via `Neo4jClient` can make the intent clearer.

## 3. `Neo4jClient` Controls Mapping at the Record Level

`Neo4jClient` is SDN's API built on top of the Neo4j Java Driver. The application can write Cypher, bind parameters, and specify how each record is converted into a Java type:

```java
neo4jClient.query("RETURN 1 AS value")
        .fetchAs(Long.class)
        .mappedBy((typeSystem, record) -> record.get("value").asLong())
        .one();
```

Key steps:

- `query(...)` declares the Cypher statement.
- `bind(value).to("name")` passes data into the `$name` placeholder.
- `fetchAs(Target.class)` declares the Java target type of the result.
- `mappedBy(...)` accepts a callback for each record, allowing you to read columns and construct the target object.
- `one()` expects the query to return at most one record and returns `Optional<T>`; if multiple records exist, the API throws a result-size error. Use `all()` when the query is allowed to return multiple records.

The callback receives `TypeSystem` and `Record`. `Record` holds the returned values by alias; each value is read via `record.get("alias")` and converted using methods such as `asString()`, `asLong()`, `asBoolean()`, or `asLocalDate()`.

## 4. Example: Mapping Aggregated Results into a DTO

Suppose a catalog screen needs a product SKU, name, price, and a list of category names. This result does not need a full entity graph—it is a DTO tailored for a read use case.

Define a Java record:

```java
import java.util.List;

public record ProductSummary(
        String sku,
        String name,
        Long priceMinor,
        List<String> categories) {
}
```

Repository or read component using `Neo4jClient`:

```java
import java.util.Optional;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Repository;

@Repository
public class ProductSummaryReader {

    private final Neo4jClient neo4jClient;

    public ProductSummaryReader(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public Optional<ProductSummary> findSummary(String sku) {
        return neo4jClient.query("""
                MATCH (p:Product {sku: $sku})
                OPTIONAL MATCH (p)-[:IN_CATEGORY]->(c:Category)
                RETURN p.sku AS sku,
                       p.name AS name,
                       p.priceMinor AS priceMinor,
                       collect(DISTINCT c.name) AS categories
                """)
                .bind(sku).to("sku")
                .fetchAs(ProductSummary.class)
                .mappedBy((typeSystem, record) -> {
                    var priceValue = record.get("priceMinor");
                    Long priceMinor = priceValue.isNull()
                            ? null
                            : priceValue.asLong();

                    return new ProductSummary(
                            record.get("sku").asString(),
                            record.get("name").asString(),
                            priceMinor,
                            record.get("categories").asList(value -> value.asString())
                    );
                })
                .one();
    }
}
```

Here:

- `sku` identifies the product; a uniqueness constraint is required if business rules mandate only one node per SKU.
- `OPTIONAL MATCH` allows products without assigned categories to still appear in the result.
- `collect(DISTINCT c.name)` gathers category names into a list and removes duplicates.
- `priceMinor` is checked for `null` before reading as a `long`, avoiding calling a conversion method on an empty value.
- The callback constructs `ProductSummary` from the exact aliases returned by Cypher.

This DTO is not an entity and is not saved back to Neo4j by SDN. It represents a read result tailored to the screen's needs. The price is kept in minor currency units by application convention to avoid rounding issues during conversion.

## 5. Mapping Multiple Records into a Collection

If the query returns multiple rows, the callback in `mappedBy` still converts each record into an object. Use `all()` to collect the results:

```java
import java.util.Collection;

public Collection<ProductSummary> findAllSummaries() {
    return neo4jClient.query("""
            MATCH (p:Product)
            OPTIONAL MATCH (p)-[:IN_CATEGORY]->(c:Category)
            RETURN p.sku AS sku,
                   p.name AS name,
                   p.priceMinor AS priceMinor,
                   collect(DISTINCT c.name) AS categories
            ORDER BY p.name
            """)
            .fetchAs(ProductSummary.class)
            .mappedBy((typeSystem, record) -> {
                var priceValue = record.get("priceMinor");
                Long priceMinor = priceValue.isNull() ? null : priceValue.asLong();

                return new ProductSummary(
                        record.get("sku").asString(),
                        record.get("name").asString(),
                        priceMinor,
                        record.get("categories").asList(value -> value.asString())
                );
            })
            .all();
}
```

If the mapping logic is reused in multiple places, extract the callback into a separate method or mapper component to avoid code duplication. Also specify result ordering in Cypher using `ORDER BY`; do not rely on arbitrary graph order.

## 6. Mapping Null Values and Specialized Data Types

The Neo4j Driver represents returned data with `Value`. Not every column has a value in every record, especially when using `OPTIONAL MATCH`. Before calling `asString()`, `asLong()`, or other conversion methods, determine whether the column can be null.

Example with dates:

```java
var dateValue = record.get("createdOn");
LocalDate createdOn = dateValue.isNull()
        ? null
        : dateValue.asLocalDate();
```

With booleans:

```java
var activeValue = record.get("active");
Boolean active = activeValue.isNull()
        ? null
        : activeValue.asBoolean();
```

For spatial points, the Neo4j Driver provides `org.neo4j.driver.types.Point`. You can read it with `asPoint()` after checking for null, then convert the coordinates into your application's value object:

```java
var locationValue = record.get("location");
Point location = locationValue.isNull()
        ? null
        : locationValue.asPoint();
```

Temporal and spatial types should be converted deliberately. Do not convert every value into a string if the application needs to perform date/time math, distance calculations, or coordinate comparisons after mapping.

## 7. Mapping Nested Structures

When Cypher returns a map or a list of maps, `Neo4jClient` lets you read each element and convert it into an appropriate Java structure. For example, a customer along with a list of recent orders:

```cypher
MATCH (c:Customer {customerId: $customerId})
OPTIONAL MATCH (c)-[:PLACED]->(o:PurchaseOrder)
RETURN c.customerId AS customerId,
       c.name AS customerName,
       collect({
           orderId: o.orderId,
           status: o.status
       }) AS orders;
```

Because `OPTIONAL MATCH` might not find any orders, the collected map can contain null values. You can filter out elements missing `orderId` directly in Cypher using a list comprehension:

```cypher
MATCH (c:Customer {customerId: $customerId})
OPTIONAL MATCH (c)-[:PLACED]->(o:PurchaseOrder)
RETURN c.customerId AS customerId,
       c.name AS customerName,
       [x IN collect({orderId: o.orderId, status: o.status})
        WHERE x.orderId IS NOT NULL] AS orders;
```

When receiving the result, you can read `orders` as a list of maps and convert each map into a child DTO. For deeply nested structures, split mapping functions by level to simplify testing and null handling.

Avoid collecting an overly large graph into a single map if the use case only needs a few fields. `collect()` can increase memory usage in both the database and the application when item counts are large. Limit counts, paginate, or split queries as needed.

## 8. Keeping Mapping in a Dedicated Class

When a mapping callback has many branches, keeping all the logic inside a repository or service makes that class harder to read. You can create a dedicated mapper:

```java
import org.neo4j.driver.Record;
import org.springframework.stereotype.Component;

@Component
public class ProductSummaryMapper {

    public ProductSummary map(Record record) {
        var priceValue = record.get("priceMinor");
        Long priceMinor = priceValue.isNull() ? null : priceValue.asLong();

        return new ProductSummary(
                record.get("sku").asString(),
                record.get("name").asString(),
                priceMinor,
                record.get("categories").asList(value -> value.asString())
        );
    }
}
```

Then use the mapper inside `mappedBy`:

```java
.fetchAs(ProductSummary.class)
.mappedBy((typeSystem, record) -> productSummaryMapper.map(record))
.all();
```

The mapper receives a `Record` and is responsible for converting already-queried data into a DTO. It should not execute additional database queries per record; doing so easily causes N+1 queries and makes response time grow linearly with row count.

## 9. `Neo4jClient` and Transactions

`Neo4jClient` is managed by Spring and integrated with the application's Neo4j infrastructure. If a read or write query needs to participate in the same transaction as other repositories, invoke them within the same service method annotated with `@Transactional` and using the configured Neo4j transaction manager.

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductReadService {

    private final ProductSummaryReader summaries;

    public ProductReadService(ProductSummaryReader summaries) {
        this.summaries = summaries;
    }

    @Transactional(readOnly = true)
    public ProductSummary getSummary(String sku) {
        return summaries.findSummary(sku)
                .orElseThrow(() -> new IllegalArgumentException("Product not found"));
    }
}
```

This example shows the transaction boundary at the service layer. Depending on configuration and Spring version, `readOnly = true` may serve as a transaction hint; do not treat it as an automatic optimizer for every query. For write operations, use an appropriate transaction and do not mark it read-only.

## 10. Cases Where Switching to Neo4jClient Is Not Necessary

Keep default mapping when:

- The query returns an entity or entity collection with clear mapping.
- An interface projection or DTO projection already covers the exact result shape.
- No special type conversion or custom per-column logic is needed.
- The query is simple and adding a mapping callback would just make the code longer.

Switch to `Neo4jClient` when a mapping callback solves a concrete requirement: aggregated results, nested structures, Driver types, null handling, or non-entity read data. Do not pick `Neo4jClient` solely because you want custom Cypher; repository `@Query` also supports custom Cypher.

## 11. Common Mistakes

| Mistake | Consequence | How to Handle |
|---|---|---|
| Using an entity to receive a result with only a few columns | Incomplete mapping or mismatch with the entity graph | Use a projection or DTO |
| Alias in `RETURN` does not match the name read in the mapper | `Record` lacks the expected key | Align aliases between Cypher and the callback |
| Calling `asLong()` or `asString()` when a value is null | Runtime conversion error | Check `Value.isNull()` first |
| Using `collect()` on a very large dataset | Increases memory and processing time | Limit, paginate, or split queries |
| Issuing a new query inside the callback for each record | Causes N+1 queries | Return all needed data in the initial query or batch by group |
| Assuming custom mapping automatically speeds up Cypher | Query performance stays unchanged if the execution plan is the same | Optimize Cypher, indexes, and inspect `PROFILE` |
| Failing to bind parameters | Injection risk and escaping bugs | Use `.bind(value).to("name")` |
| Putting complex business logic into a mapper | Hard to test and hard to reuse | Mappers only transform data; keep business logic in the service/domain layer |

## 12. Decision Process

Before moving a repository query to `Neo4jClient`, ask yourself:

1. Is the result an entity managed by SDN?
2. Can a default projection receive all required columns with clear aliases?
3. Do you need custom type conversion, null handling, or nested structure construction?
4. Can you return the exact needed data in one query without loading the whole graph?
5. Can the mapper stay pure—converting each record without making extra database calls?
6. Is the query parameterized and backed by a suitable execution plan?

If default mapping is already clear and accurate, keep using the repository. If the result requires fine-grained control at the record level, use `Neo4jClient` with a named, independently testable mapper.

## 13. Practice Exercises

Create a query returning product details along with a list of categories:

```cypher
MATCH (p:Product {sku: $sku})
OPTIONAL MATCH (p)-[:IN_CATEGORY]->(c:Category)
RETURN p.sku AS sku,
       p.name AS name,
       p.priceMinor AS priceMinor,
       collect(DISTINCT c.name) AS categories;
```

Complete the following tasks:

1. Write `ProductSummary` as a Java record.
2. Write a corresponding repository projection and try mapping it with default mapping.
3. Rewrite it using `Neo4jClient.fetchAs(ProductSummary.class).mappedBy(...)`.
4. Handle the case where `priceMinor` is null and the product has no categories yet.
5. Change the query to return multiple products and use `.all()`.
6. Extract the callback into `ProductSummaryMapper` and unit-test the mapper with both complete records and nullable fields.
7. Compare the amount of data returned between an entity graph and a DTO projection; use `PROFILE` if needed to evaluate the Cypher plan.

After the exercise, you should be able to explain when a repository projection is sufficient, when custom mapping is needed, how to handle nullable `Value` instances, and why a mapper should never issue separate queries per record.

## Conclusion

Default repository mapping is the right choice for entities and simple projections. Switch to custom mapping with `Neo4jClient` when Cypher results require aggregation, nested structures, specialized data types, or per-record conversion logic. `fetchAs(...).mappedBy(...)` gives you control over reading aliases and converting `Value` objects into DTOs. Bind parameters, handle nulls, bound collected data, and keep mappers pure so results remain testable, safe, and tailored to the use case.
