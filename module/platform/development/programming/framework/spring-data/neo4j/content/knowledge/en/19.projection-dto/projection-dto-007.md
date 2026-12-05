# Defining Entity Aggregate Boundaries in Supported Versions

When a node links to many other nodes, Spring Data Neo4j can expand mapping along the declared relationships. In some use cases, the application only needs to know which related node is referenced, without loading all of its properties and downstream relationship branches. Starting with Spring Data Neo4j 8.0, you can declare this boundary directly on the entity via the `aggregateBoundary` attribute of the `@Node` annotation.

For `SPRING_DATA_NEO4J`, aggregate boundaries help control the graph scope that an entity represents when loaded or saved. For instance, an order may reference products and a customer, while each product has a supplier, category, and other data. If the order use case only needs the IDs of the products and customer, you can set those types as aggregate boundaries so Spring Data Neo4j stops expanding the graph at those nodes.

## 1. What problem does aggregate boundary solve?

Suppose the model has `PurchaseOrder`, `Product`, `Customer`, and `Supplier` nodes:

```mermaid
flowchart LR
    O[PurchaseOrder] -->|CONTAINS| P[Product]
    O -->|PLACED_BY| C[Customer]
    P -->|SUPPLIED_BY| S[Supplier]
```

When loading a `PurchaseOrder`, the application may only need:

- The ID and status of the order.
- The list of referenced products.
- The customer who placed the order.

The application does not necessarily need to load the name, description, stock, supplier, or other relationships of each product. If mapping is allowed to expand unboundedly along the entity graph, reading an order can load far more data than the use case needs.

An aggregate boundary lets you declare that `Product` and `Customer` are stopping points when Spring Data Neo4j maps `PurchaseOrder`. These nodes are still referenced by ID; the framework does not traverse their relationships or load their other properties within that aggregate context.

## 2. Supported versions and declaration placement

`aggregateBoundary` is an attribute of `org.springframework.data.neo4j.core.schema.Node`:

```java
@Node(aggregateBoundary = {Product.class, Customer.class})
public class PurchaseOrder {
    // Entity fields
}
```

The attribute accepts a `Class<?>` array, so you can declare one or more entity types as boundaries. This is a class-level attribute placed inside `@Node`; it is neither a separate field annotation nor an attribute of `@Relationship`.

<badge color="info">Spring Data Neo4j 8.0+</badge>

Compatibility notes:

- Spring Data Neo4j 8.0, 8.1, and 8.2 APIs include `Node.aggregateBoundary()`.
- The Spring Data Neo4j 7.5 API does not have this attribute. If a project uses 7.5 or earlier, `@Node(aggregateBoundary = ...)` will not compile.
- The `@Node` annotation has existed since earlier versions; the new addition to note here is the `aggregateBoundary` attribute, not the entire annotation.

If a project has not upgraded to a supported version, you can restrict data per use case using interface projections, DTO projections, or custom Cypher queries. Do not add a custom annotation with the same name to substitute for framework behavior.

## 3. Example of declaring boundaries on PurchaseOrder

First, declare the referenced nodes:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node
public class Product {

    @Id
    private Long id;

    private String name;
    private Integer stock;

    @Relationship(type = "SUPPLIED_BY")
    private Supplier supplier;
}

@Node
public class Customer {

    @Id
    private Long id;

    private String fullName;
    private String email;
}
```

`Product` has `name`, `stock`, and the `SUPPLIED_BY` relationship; `Customer` has `fullName` and `email`. When these types are loaded independently as root entities, their properties and relationships remain part of normal mapping.

The order declares those two types as its aggregate boundary:

```java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

import java.util.Set;

@Node(aggregateBoundary = {Product.class, Customer.class})
public class PurchaseOrder {

    @Id
    @GeneratedValue
    private Long id;

    private String orderNumber;
    private String status;

    @Relationship(type = "CONTAINS")
    private Set<Product> products;

    @Relationship(type = "PLACED_BY")
    private Customer customer;
}
```

In the mapping of `PurchaseOrder`:

1. `PurchaseOrder` remains the root node and its own properties are mapped normally.
2. The `CONTAINS` and `PLACED_BY` relationships still represent links from the order to target nodes.
3. For target nodes of type `Product` or `Customer`, Spring Data Neo4j uses only `@Id` as a reference identifier.
4. The framework does not load other properties of `Product`/`Customer` and does not further expand the relationships of those nodes within that aggregate scope.

Scope diagram after applying the boundary:

```mermaid
flowchart LR
    O[PurchaseOrder\nfully loaded] -->|CONTAINS| P[Product\nID only]
    O -->|PLACED_BY| C[Customer\nID only]
    P -. boundary .-> S[Supplier\nnot expanded]
```

`Product` and `Customer` are not deleted from the graph. The relationships connecting the order to them are preserved in the model. The boundary only limits expansion and mapping of those target nodes within the context of the declaring entity.

## 4. Impact on reading and saving entities

Spring Data Neo4j documentation describes an aggregate boundary as a mechanism defining both a loading boundary and a persisting boundary at the entity definition level. Therefore, when working with `PurchaseOrder`, treat `Product` and `Customer` as ID references.

### When reading PurchaseOrder

Example repository:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PurchaseOrderRepository
        extends Neo4jRepository<PurchaseOrder, Long> {
}
```

When calling:

```java
PurchaseOrder order = purchaseOrderRepository.findById(orderId)
    .orElseThrow(() -> new OrderNotFoundException(orderId));
```

`order` may hold `Product` and `Customer` references with mapped IDs. Do not assume `product.getName()`, `product.getStock()`, or `product.getSupplier()` have been loaded during this aggregate read. That data lies outside the boundary of `PurchaseOrder`.

If a use case needs the product name, choose a specific projection that declares `Product.name`, or load `Product` via its own repository. A boundary does not mean that data can never be queried in any scenario; it restricts the default mapping of the aggregate in question.

### When saving PurchaseOrder

When saving the `PurchaseOrder` aggregate, entities on the far side of the boundary are treated as identity references. Do not rely on saving the order to update internal properties or relationships of `Product` and `Customer`.

For example, if product stock needs to change, perform the `Product` update use case through the repository or service managing products. Meanwhile, operations on `PurchaseOrder` only manage the order's status and relationships within its scope.

This clarifies the responsibility of each aggregate and prevents a root entity from unintentionally rewriting data across parts of the graph it merely references.

## 5. What an aggregate boundary is not

Do not interpret `aggregateBoundary` as a mechanism that automatically enforces business constraints.

| Concept | Meaning |
|---|---|
| `@Node(aggregateBoundary = ...)` | Restricts loading and saving of listed entity types when referenced from the boundary-declaring entity |
| DDD aggregate root | The root object of an aggregate according to the domain model and business consistency rules |
| Neo4j relationship | An actual edge between two nodes in the graph |
| Transaction | The commit/rollback boundary of a unit of work |

`aggregateBoundary` does not automatically:

- Create new nodes, labels, or relationships in Neo4j.
- Create unique constraints or indexes.
- Validate business invariants of the aggregate.
- Prevent another service from calling a repository to update boundary nodes directly.
- Start a separate transaction or lock data to ensure concurrent consistency.
- Replace designing aggregate roots and transaction boundaries in the domain.

It is Spring Data Neo4j metadata for controlling mapping scope and persistence operations. Business rules still need to be enforced in appropriate services/domain models and transactions.

## 6. Aggregate boundaries and projections

Aggregate boundaries and projections address two related but distinct needs:

- **Aggregate boundary:** declared on the entity, used to limit mapping when another entity type is referenced within an aggregate.
- **Projection:** declared as the result type of a specific query or operation, selecting the properties and relationships to read or write.

Spring Data Neo4j supports interface-based projections and DTO-based projections. An interface projection is a proxy over a domain type; accessors must match properties present in the domain type. DTO projections are more flexible with custom queries because they can accept additional values returned in the record. Multi-level projections can describe the exact substructure a use case needs.

Example projection displaying an order along with product names:

```java
import java.util.List;

public interface PurchaseOrderView {

    String getOrderNumber();

    List<ProductView> getProducts();

    interface ProductView {
        String getName();
    }
}
```

The repository can declare a method returning the projection:

```java
import java.util.Optional;
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PurchaseOrderViewRepository
        extends Neo4jRepository<PurchaseOrder, Long> {

    Optional<PurchaseOrderView> findOrderViewById(Long id);
}
```

Spring Data Neo4j documentation explicitly notes that an interface projection can still be broader than a declared aggregate boundary and include properties or relationships of the boundary entity. Therefore, if a screen also needs `Product.name`, express that requirement in a projection rather than removing the boundary across all use cases.

When a DTO projection with computed data or extra fields is needed, you can write `@Query` and return aliases matching the DTO properties. With custom queries, design the `RETURN` clause for the exact desired data shape; do not assume the aggregate boundary annotation will automatically alter a hand-written Cypher query to return only selected columns.

## 7. Which boundary to choose and when?

Only add a type to `aggregateBoundary` when the root entity frequently references that type without needing to manage its full state in the same operation.

| Scenario | Should a boundary be set? | Reason |
|---|---|---|
| Order references products, only product ID is needed | Likely suitable | Avoids loading stock, supplier, and other branches when reading orders |
| Order references customer, only identity is needed | Likely suitable | Avoids expanding into the customer's profile and relationships |
| Use case needs product name right in the default result | Consider projection | A projection can fetch the exact needed property |
| Service needs to update stock in the same product use case | Do not rely on order's boundary | Load and update `Product` in the appropriate use case/aggregate |
| Target node is a small value-like entity whose full properties are always needed | Boundary may be unnecessary | Graph expansion is small and intentional |
| Entity has many relationship branches unrelated to the root use case | Likely suitable | Boundary prevents loading unneeded branches |

Before choosing a boundary, answer three questions:

1. Which information of the target node does the root entity need: only the ID, a few properties, or the entire graph?
2. Does the use case need to update the target node's state when saving the root entity?
3. Can use cases needing broader data use projections or separate repositories?

A good boundary reflects the data boundary that use cases routinely require, rather than mechanically annotating every relationship just to shrink queries.

## 8. Notes when using multiple boundary classes

You can declare multiple types at once:

```java
@Node(aggregateBoundary = {
    Product.class,
    Customer.class,
    ShippingAddress.class
})
public class PurchaseOrder {
    // ...
}
```

Each type in the list is then treated as a boundary when referenced from the `PurchaseOrder` aggregate. Other entity types not in the list still follow regular mapping and can be expanded through relationships.

A few points to watch:

- Declare proper class literals, such as `Product.class`; do not pass class names as strings.
- Boundary types must have valid mapping metadata and an `@Id` identifier so SDN can recognize the referenced node.
- The boundary applies per entity declaring `@Node`; the same `Product` type can still be loaded in full when it is the root entity in its own repository.
- If you modify the boundary list, review read and write use cases that previously relied on the expanded graph.
- When using projections, inspect the actual projection and generated query to ensure the result contains the properties the screen requires.

## 9. Common errors

| Symptom | Cause | Resolution |
|---|---|---|
| Does not compile with `aggregateBoundary` | Project uses Spring Data Neo4j 7.5 or earlier | Check dependencies; this attribute is in the API starting from 8.0 |
| `Product.name` is `null` after loading an order | `Product` was declared as an aggregate boundary | Read only the ID in that context; use a projection or Product repository if name is needed |
| `Product.supplier` is not loaded | SDN stops graph expansion at the `Product` boundary | Load `Product` separately or declare a projection including the needed branch |
| Stock changes are not persisted when saving an order | `Product` is outside the persistence scope of the Order aggregate | Update `Product` via the use case and repository managing Product |
| Assuming boundary creates a separate transaction | Confusing mapping metadata with a transaction boundary | Design `@Transactional` in the service according to business rules |
| Projection is missing expected fields | Accessor does not match property or custom query is missing aliases | Check property names and query `RETURN` clause |
| Changing boundary alters query results unexpectedly | Graph mapping has been narrowed or widened | Review `@Node` metadata and related projections |

When debugging, check the Spring Data Neo4j version first, then inspect `aggregateBoundary` on the root entity, the target node types, and the repository return type. If using projections or custom queries, verify separately which properties and relationships the query actually returns.

## 10. Self-check

1. On which annotation is `aggregateBoundary` declared and what value type does it accept?
2. Why can a `Product` listed in `PurchaseOrder`'s boundary still be loaded in full when calling `ProductRepository.findById()`?
3. When `Product` is an aggregate boundary, does Spring Data Neo4j still load the `name` property and `SUPPLIED_BY` relationship when mapping `PurchaseOrder`?
4. Why is `aggregateBoundary` not synonymous with a DDD aggregate root or transaction boundary?
5. Does Spring Data Neo4j 7.5 support the `Node.aggregateBoundary()` attribute?
6. If a screen needs `Product.name` even though `Product` is a boundary of `PurchaseOrder`, what solution should be considered?
7. Why should you not rely on saving `PurchaseOrder` to update `Product` stock?

`@Node(aggregateBoundary = ...)` lets you declare graph mapping stopping points directly on an entity in Spring Data Neo4j 8.0 and later. Listed types remain referenced by ID, while properties and relationships beyond them are not expanded within that aggregate. Use boundaries to keep read/write scopes clear, combine with projections for screens needing broader data, and keep business rules in services with appropriate transactions.

## References

- [Spring Data Neo4j 8.2 — Projections and aggregate boundaries](https://docs.spring.io/spring-data/neo4j/reference/projections/sdn-projections.html)
- [Spring Data Neo4j 8.0 — `@Node` API, including `aggregateBoundary`](https://docs.spring.io/spring-data/neo4j/reference/8.0/api/java/org/springframework/data/neo4j/core/schema/Node.html)
- [Spring Data Neo4j 7.5 — `@Node` API without `aggregateBoundary`](https://docs.spring.io/spring-data/neo4j/reference/7.5/api/java/org/springframework/data/neo4j/core/schema/Node.html)
