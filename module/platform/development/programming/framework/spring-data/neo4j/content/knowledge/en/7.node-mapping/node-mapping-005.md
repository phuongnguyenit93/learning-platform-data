# Excluding Non-Persisted Data with @Transient

A Spring Data Neo4j entity can hold both data stored in the graph and data used only for in-application processing. For example, a `Product` has a code, name, and price that must be stored on the node, yet it may also have a concatenated display label, a temporary search string, or a cached value computed at runtime. The `@Transient` annotation tells Spring Data that a property does not belong to the data mapped to Neo4j.

Understanding `@Transient` properly lets an entity retain helpful Java utilities without creating unnecessary properties in the graph. At the same time, you must recognize which data genuinely needs to be queried, indexed, or preserved across restarts so you do not accidentally exclude it from the persistence model.

## 1. What Is `@Transient` Used For?

`@Transient` is a Spring Data annotation located in the `org.springframework.data.annotation` package. When placed on an entity property, that property is excluded from Spring Data Neo4j's persistence mapping metadata.

For example, a `Product` node needs to store `productId`, `name`, and `priceMinor`. The `displayLabel` property is only auxiliary data for display in the application:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Transient;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Product")
public class Product {

    @Id
    private String productId;

    private String name;
    private long priceMinor;

    @Transient
    private String displayLabel;

    protected Product() {
    }

    public String getDisplayLabel() {
        if (displayLabel == null) {
            displayLabel = name + " - " + priceMinor;
        }
        return displayLabel;
    }

    public void rename(String newName) {
        this.name = newName;
        this.displayLabel = null;
    }
}
```

In this example:

- `productId`, `name`, and `priceMinor` are data mapped by SDN onto the `Product` node.
- `displayLabel` is a Java property annotated with `@Transient`, and is neither read nor written by SDN as a node property.
- `getDisplayLabel()` computes the value when the application needs to display it. The cached value is reset whenever the product name changes.

`@Transient` does not make the entire entity transient. The entity is still persisted normally; only the annotated property is excluded from mapping.

## 2. Importing the Right Annotation

For Spring Data Neo4j, use the annotation:

```java
import org.springframework.data.annotation.Transient;
```

This is a Spring Data Commons annotation used within Spring Data's mapping system. Do not confuse it with Java's `transient` keyword. Java's `transient` keyword relates to Java Serialization; the Spring Data annotation explicitly expresses the intent to exclude a property from persistence mapping.

Example usage on a field:

```java
@Transient
private String calculatedSummary;
```

Keep imports clear and consistent across entities. In particular, if the project includes multiple persistence libraries, verify the annotation's package to be sure you are using the Spring Data annotation recognized by SDN.

## 3. When Should a Property Be Marked Transient?

A property is a good fit for `@Transient` when its value only serves the in-application processing lifecycle and does not need to exist as graph data.

Common cases include:

1. **Computed values:** concatenated display strings from name and price, or subtotals calculated from loaded data.
2. **In-memory entity caches:** expensive calculation results that can be recomputed from stored properties.
3. **UI presentation data:** labels, presentation states, or content formatted for the current locale.
4. **Temporary workflow data:** flags or intermediate values needed only while handling a single request.
5. **Auxiliary information outside the storage domain:** values derived from application configuration or another service after the entity is loaded.

For example, the total amount of an order can be calculated from its loaded line items:

```java
@Node("PurchaseOrder")
public class PurchaseOrder {

    @Id
    private String orderId;

    @Relationship(type = "HAS_LINE")
    private List<OrderLine> lines = new ArrayList<>();

    @Transient
    private Long cachedTotalMinor;

    public long totalMinor() {
        if (cachedTotalMinor == null) {
            cachedTotalMinor = lines.stream()
                    .mapToLong(line -> line.getQuantity() * line.getUnitPriceMinor())
                    .sum();
        }
        return cachedTotalMinor;
    }
}
```

This is a concise example; an actual entity requires appropriate imports, constructors, and accessors. When adding, removing, or modifying an order line, `cachedTotalMinor` must be invalidated to avoid returning a stale total. If the total amount is finalized business data, persist it intentionally as a property rather than treating it as a temporary cache.

## 4. Transient Data Is Neither Saved Nor Reloaded

When saving an entity, SDN maps only persistent properties. The value of `displayLabel` in the example is not written as a property on the node. When reading an entity from Neo4j, SDN also does not take a property with the same name to populate the transient field.

For example, after saving a product, the node may look like:

```cypher
(:Product {
    productId: 'PRD-01',
    name: 'Keyboard',
    priceMinor: 850000
})
```

The node does not need a `displayLabel` property. If the entity is reloaded, `displayLabel` starts uninitialized, and the getter can recompute it from `name` and `priceMinor`.

You can inspect the properties actually stored on the node with Cypher:

```cypher
MATCH (p:Product {productId: 'PRD-01'})
RETURN properties(p) AS storedProperties;
```

The result shows the data currently stored in the graph. Having a field in a Java class does not mean it becomes a property; mapping metadata decides that.

## 5. `@Transient` Is Not a Way to Rename Properties

`@Transient` excludes a property from persistence mapping. If a property must be persisted but its name in the graph differs from the Java field name, use `@Property` to map the property name.

For example:

```java
import org.springframework.data.neo4j.core.schema.Property;

@Property("db_property_name")
private String displayName;
```

In this example, `displayName` is still persisted, but the property name in Neo4j is `display_name`. If you annotate the same field with `@Transient`, the goal of persisting the data is defeated. Choose the annotation according to the actual semantics of the data:

| Requirement | Mapping Approach |
|---|---|
| Do not persist the property in the graph | `@Transient` |
| Persist the property under a different name | `@Property("db_property_name")` |
| Persist a node entity | `@Node` |
| Map a relationship with properties | `@RelationshipProperties` |

Do not use `@Transient` merely to bypass a mapping error or to hide a field that holds business data that needs to be saved.

## 6. Do Not Use Transient for Data That Needs to Be Queried

A property should be stored in Neo4j if the business logic needs to search, filter, sort, enforce constraints, build indexes, or preserve its value across entity loads. A transient property does not exist as a node property, so Cypher cannot read it as stored data.

For example, if `normalizedName` needs to be used to search products case-insensitively or without accents, there are two design options:

- Compute the value in the application when needed and compare in memory if the dataset is small and well-bounded.
- Store a normalized property in the graph if efficient querying, indexing, or reuse across multiple use cases is required.

If you choose to store it, do not annotate that property with `@Transient`. Clearly define the rule for keeping the normalized value in sync whenever the original name changes.

Similarly, do not mark the following data as transient if it is business data that needs long-term persistence:

- Identifiers, business statuses, or effective dates.
- Finalized selling prices, inventory quantities, or balances requiring control.
- Values needed in `MATCH`, `WHERE`, `ORDER BY`, or constraints.
- Data that must be shared across multiple services or sessions.

## 7. `@Transient` and Repository Queries

Repository queries execute against data in Neo4j. Because a transient field is not mapped to a property, you cannot rely on it to create derived query methods or Cypher conditions as if it existed on the node.

For example, if `displayLabel` is marked transient, a query such as:

```cypher
MATCH (p:Product)
WHERE p.displayLabel CONTAINS $keyword
RETURN p;
```

will not find data based on the value computed by the Java getter, because Cypher only sees properties actually present on the node. Filter using persistent properties, or compute the expression directly in Cypher if it can be evaluated from stored data.

If a query needs to return a computed value solely for display, use a projection or DTO instead of trying to populate a transient field on the entity:

```java
public interface ProductView {
    String getProductId();
    String getName();
    String getDisplayLabel();
}
```

```java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface ProductRepository extends Neo4jRepository<Product, String> {

@Query("""
    MATCH (p:Product {productId: $productId})
    RETURN p.productId AS productId,
           p.name AS name,
           p.name + ' - ' + toString(p.priceMinor) AS displayLabel
    """)
    Optional<ProductView> findProductView(@Param("productId") String productId);
}
```

A projection represents the output of a read use case. It does not turn `displayLabel` into a property stored on the node.

## 8. When the Graph Already Has an Old Property with the Same Name

Adding `@Transient` to an entity only changes how Spring Data maps the property. The annotation is not a migration command to actively delete old properties previously written by Cypher or an earlier application version.

If you need to clean up legacy data, perform a controlled migration. For example, after confirming `displayLabel` is no longer used by any application:

```cypher
MATCH (p:Product)
REMOVE p.displayLabel;
```

The command above removes the property from matched `Product` nodes. Before running it in an environment with real data, determine the affected node scope, back up data or prepare a rollback plan, and check whether any running application versions still read that property.

## 9. Common Mistakes

| Mistake | Consequence | How to Fix |
|---|---|---|
| Using `@Transient` on a property that needs to be saved | SDN does not write the value to the node | Remove the annotation or make it a persistent property |
| Expecting a transient field to be restored on load | Runtime values are not loaded from the graph | Recompute after loading or use an appropriate projection |
| Using a transient field in a Cypher `WHERE` clause | Cypher cannot see values produced by Java getters | Filter by stored properties or evaluate the expression in the query |
| Forgetting to clear a transient cache when source data changes | The getter can return stale values | Invalidate the cache in update methods or compute directly |
| Confusing `@Transient` with `@Property` | The property is excluded from mapping instead of renamed | Use `@Property` if it needs to be stored under a different name |
| Assuming the annotation deletes old properties in the graph | Legacy data may remain on nodes | Write a separate Cypher migration after assessing impact |
| Using transient for business state | State is lost after the entity is reloaded | Store business state as a persistent property |

## 10. Decision Process for Marking a Field Transient

Before adding `@Transient`, answer the following questions:

1. Does the value need to survive application restarts or entity reloads?
2. Is there any use case that needs to search, filter, sort, or index by this value in Neo4j?
3. Can the value be fully recomputed from persistent properties?
4. If caching inside the entity, can you reliably identify and invalidate the cache whenever source data changes?
5. Is there legacy data with the same name in the graph that needs migration?

If the value only serves in-memory computation or display and can be regenerated from persistent data, `@Transient` is an appropriate choice. If the value is part of business state or needs to be queried in the graph, model it as a persistent property.

## Conclusion

Spring Data's `@Transient` (`org.springframework.data.annotation.Transient`) marks a Java property as excluded from Spring Data Neo4j's persistence mapping. The annotation fits caches, derived values, and auxiliary data that exist only while the application runs. Properties that need to be queried, indexed, or preserved across entity loads must continue to be stored as node properties. Clearly distinguish runtime data from business domain data so your entities stay convenient in Java while accurately reflecting the stored graph.
