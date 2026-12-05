# Read-Only Properties with @ReadOnlyProperty

In a Spring Data Neo4j node model, there are properties that an application needs to read from Neo4j but must not write back when saving the entity. For example, a synchronization code from an external catalog system may be updated by a separate integration process. A service still needs to read that code for display or business logic, yet saving a product name change should not overwrite a value managed by another system.

Spring Data provides the **`@ReadOnlyProperty`** annotation for this case. The annotation lets Spring Data Neo4j map the property from read data while skipping that property during entity write operations performed through mapping. This lesson explains how to use the annotation, its scope of effect, and how to distinguish it from transient properties or computed data.

## 1. What Is @ReadOnlyProperty?

`@ReadOnlyProperty` is an annotation from Spring Data Commons, with the fully qualified name:

```java
import org.springframework.data.annotation.ReadOnlyProperty;
```

When placed on a mapped property of an entity, the annotation indicates that the property is **read from the datastore but not written by Spring Data's mapping mechanism**.

In Spring Data Neo4j, this means:

- When reading a node and mapping it to an entity, the property value in Neo4j can be loaded into the Java property.
- When saving an entity via a repository or corresponding mapping mechanism, Spring Data Neo4j omits the property marked `@ReadOnlyProperty` from the written data.
- Other properties of the entity continue to be mapped and written according to standard rules.

This annotation is suitable when a property is owned by another data source or process, while the current application still needs to read that value.

Remember that `@ReadOnlyProperty` controls Spring Data's mapping behavior. It does not create properties in Neo4j, compute values automatically, or enforce read-only permissions at the database level.

## 2. Example: A Catalog Code Managed by an External System

Suppose an application manages `Product` nodes with these properties:

```text
(Product {
    sku: "SKU-100",
    name: "Mechanical Keyboard",
    externalCatalogCode: "CAT-KEYBOARD"
})
```

The Spring Data Neo4j application is allowed to update `name`, while `externalCatalogCode` is updated by a catalog synchronization job. The entity can be declared as follows:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.ReadOnlyProperty;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Product")
public class Product {

    @Id
    @GeneratedValue
    private Long id;

    private String sku;

    private String name;

    @ReadOnlyProperty
    private String externalCatalogCode;

    public Product() {
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public void setSku(String sku) {
        this.sku = sku;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public String getExternalCatalogCode() {
        return externalCatalogCode;
    }
}
```

In this example, `externalCatalogCode` has a getter so services or APIs can read its value. We omit a public setter to express the intent that normal update flows should not modify this field. Omitting the setter is a Java design choice; the annotation itself is the metadata telling Spring Data to skip the property on write.

The repository can be declared in the usual way:

```java
public interface ProductRepository extends Neo4jRepository<Product, Long> {
    Optional<Product> findBySku(String sku);
}
```

When calling `findBySku`, Spring Data Neo4j reads the `Product` node and maps `externalCatalogCode` if that property exists on the node.

## 3. Values Are Read but Not Written via Entity Mapping

Suppose the node already contains data:

```cypher
CREATE (p:Product {
    sku: 'SKU-100',
    name: 'Mechanical Keyboard',
    externalCatalogCode: 'CAT-KEYBOARD'
})
```

Then the repository reads the node:

```java
Product product = productRepository.findBySku("SKU-100")
    .orElseThrow();

System.out.println(product.getExternalCatalogCode());
// CAT-KEYBOARD
```

The value `CAT-KEYBOARD` is loaded into the entity even though the field is annotated with `@ReadOnlyProperty`.

When the service only renames the product and saves:

```java
@Service
public class ProductService {

    private final ProductRepository productRepository;

    public ProductService(ProductRepository productRepository) {
        this.productRepository = productRepository;
    }

    @Transactional
    public Product rename(String sku, String newName) {
        Product product = productRepository.findBySku(sku)
            .orElseThrow();

        product.setName(newName);
        return productRepository.save(product);
    }
}
```

Spring Data Neo4j writes the change to `name` via standard mapping and skips `externalCatalogCode`. The catalog code currently stored in Neo4j is preserved by this entity save operation.

If you create a new entity and assign a value to the read-only field through a constructor or internal mechanism, `save` via mapping also does not use that value to write the property. Therefore, do not rely on setting a Java field to update a property annotated with `@ReadOnlyProperty`.

## 4. Which Source Updates the Read-Only Property?

`@ReadOnlyProperty` does not create an update mechanism by itself. The property must be written to Neo4j by another source, such as:

- A product catalog synchronization process.
- A data import job from a legacy system.
- A dedicated Cypher workflow updating centrally managed fields.
- Another application that owns that property.

For example, a synchronization job can update the catalog code using Cypher:

```cypher
MATCH (p:Product {sku: $sku})
SET p.externalCatalogCode = $externalCode
```

If this operation is performed from Spring Data Neo4j, you can use `Neo4jClient`:

```java
neo4jClient.query("""
    MATCH (p:Product {sku: $sku})
    SET p.externalCatalogCode = $externalCode
    """)
    .bind(sku).to("sku")
    .bind(externalCode).to("externalCode")
    .run();
```

This is an explicitly written Cypher query containing a direct `SET` clause. `@ReadOnlyProperty` is not a security filter and does not block such a custom Cypher query. If the application invokes `Neo4jClient` or the Driver and deliberately writes the property, the query can still update it.

Therefore, organize property ownership at the architectural layer: define which components are permitted to update it, restrict write APIs, and configure appropriate database permissions. The annotation helps prevent accidental writes via entity mapping, but it does not replace Neo4j access control.

## 5. Distinguishing @ReadOnlyProperty, @Transient, and Regular Properties

The three declarations below serve different purposes:

| Declaration | Read from Neo4j via Mapping | Written to Neo4j via Mapping | Purpose |
|---|---|---|---|
| Regular property | Yes | Yes | Entity data read and updated by the application |
| `@ReadOnlyProperty` | Yes | No | Data that must be read but is managed by another source |
| `@Transient` | No | No | Field existing only in Java objects, outside the persistence model |

Example:

```java
import org.springframework.data.annotation.Transient;

@Node("Product")
public class Product {
    @Id
    @GeneratedValue
    private Long id;

    private String name;

    @ReadOnlyProperty
    private String externalCatalogCode;

    @Transient
    private String displayLabel;
}
```

`externalCatalogCode` can be loaded from the property of the same name on the node, but is not written by mapping. `displayLabel` is not mapped to any Neo4j property; the application can compute this value from other Java fields.

Do not use `@Transient` if you still need to read a property already stored in Neo4j. Conversely, do not use `@ReadOnlyProperty` for a value that exists only in memory with no corresponding property in the database.

## 6. When Should You Use @ReadOnlyProperty?

The annotation fits when a property is meaningful on the entity, yet the current application is not the owner of that data.

Typical scenarios include:

- **Sync codes from external systems:** classification codes or partner codes updated by a master system; the application only looks them up.
- **Metadata managed by an ingestion pipeline:** such as timestamps or batch IDs written by a dedicated import pipeline.
- **Properties maintained by a specialized job:** a scheduled job updates status or metadata on nodes; regular services only read it.
- **Backward-compatibility data:** nodes carry legacy properties that the application still needs to read, without rewriting them on every entity save.

Before using the annotation, clarify:

1. Does the property actually exist on the node in Neo4j?
2. Which source creates and updates that property?
3. In which flows does the application need to read the value?
4. Is any operation using direct Cypher to write the property?
5. When the data source changes, should the application reflect the new value on the next read, or does it need a separate caching/invalidation mechanism?

If no owning source can be identified, the property risks becoming stale data that nobody is responsible for updating.

## 7. When Should You Not Use @ReadOnlyProperty?

Not every infrequently changed field should be marked read-only. If the application is the authoritative source and services need to update the property, use a regular property with appropriate business rules.

In particular, do not use `@ReadOnlyProperty` as a substitute for:

- **Computed values used only for a query:** use a DTO or projection to return query results.
- **Fields that do not need to be stored:** use `@Transient` or compute the value in Java.
- **Write authorization:** use proper Neo4j accounts and roles, control service/API boundaries, and restrict executable queries.
- **Auditing:** annotations such as `@CreatedDate` or `@LastModifiedDate` belong to Spring Data auditing and have their own write lifecycle; they are not equivalent to `@ReadOnlyProperty`.
- **Auto-generated values:** configure value generation or updates in the database or application. `@ReadOnlyProperty` only controls mapping on write; it does not generate values.

## 8. Using Projections for Read-Time Computed Data

A common source of confusion involves relationship counts, total inventory, or rating scores. If a value is only calculated at query time and is not stored as a node property, `@ReadOnlyProperty` does not automatically map that computed result onto the entity.

For example, suppose you need to compute the total stock quantity linked to a product:

```java
public interface ProductAvailability {
    String getSku();
    Long getAvailableQuantity();
}
```

The repository can use Cypher to return a projection:

```java
public interface ProductRepository extends Neo4jRepository<Product, Long> {

    @Query("""
        MATCH (p:Product {sku: $sku})
        OPTIONAL MATCH (s:Stock)-[:FOR_PRODUCT]->(p)
        RETURN p.sku AS sku,
               coalesce(sum(s.quantity), 0) AS availableQuantity
        """)
    Optional<ProductAvailability> findAvailability(
        @Param("sku") String sku
    );
}
```

Here, `availableQuantity` is an aggregated result returned to the projection, not necessarily a property stored on the `Product` node. This is the right approach when a value depends on multiple nodes or relationships and must be calculated from data state at query time.

If you want to pre-store the total inventory on the `Product` node, you need a process that updates that property. When the application only reads the stored property and is not allowed to write it through the repository, `@ReadOnlyProperty` may then be appropriate.

## 9. Testing Read-Only Behavior

Write integration tests against a real Neo4j instance or an isolated Neo4j environment to verify both read and write paths. A test can follow these steps:

1. Create a `Product` node with `sku`, `name`, and `externalCatalogCode` using Cypher.
2. Load the node via `ProductRepository` and assert that `getExternalCatalogCode()` returns the stored value.
3. Modify `name` on the entity and call `save`.
4. Re-read the node using Cypher or the repository.
5. Assert that `name` changed while `externalCatalogCode` stayed unchanged.
6. Create a new entity with the read-only field populated in the test fixture, save the entity, and verify that mapping did not write that field.

Example verification query after saving:

```cypher
MATCH (p:Product {sku: $sku})
RETURN p.name AS name,
       p.externalCatalogCode AS externalCatalogCode
```

The result should show the new name and the original catalog code. If the read-only value is lost or altered, check the entity mapping, the Spring Data Neo4j version in use, and other write operations within the same transaction.

Integration tests should also cover the dedicated update path: intentional Cypher can still modify a read-only property. This confirms the boundary between entity mapping behavior and direct database writes.

## 10. Common Mistakes

| Symptom | Possible Cause | How to Fix |
|---|---|---|
| Java value is always `null` | Node lacks the property, property name does not match, or query does not return the full node | Inspect data with Cypher and verify mapping metadata. |
| Setting value in Java and saving does not update Neo4j | Property is marked `@ReadOnlyProperty` | Update via the owning source or dedicated Cypher. |
| Assuming the annotation blocks all write operations | Confusing mapping metadata with database permissions | Control direct Cypher, services, and Neo4j privileges. |
| Using the annotation for unstored aggregated values | Confusing node properties with query-computed columns | Use a DTO/interface projection or `Neo4jClient`. |
| Using `@Transient` while expecting to read an existing property | `@Transient` excludes the field from mapping | Switch to `@ReadOnlyProperty` if the field should be read but not written. |

## 11. Key Takeaways

`@ReadOnlyProperty` lets Spring Data Neo4j read a property from a node while skipping that property when writing the entity through mapping. It fits data managed by another source or process when the application still needs to read the value.

The annotation does not create data, compute properties automatically, block custom Cypher from writing to the database, or replace access control. Distinguish it from `@Transient` and projections: `@Transient` excludes a field from mapping, while a projection represents read results computed or selected specifically for a query. When you clearly identify property ownership and test both read and write behavior, your node model becomes clearer and services avoid accidentally overwriting data managed by other components.
