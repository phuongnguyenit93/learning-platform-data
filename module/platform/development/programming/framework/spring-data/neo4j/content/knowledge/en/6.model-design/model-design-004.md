# Aggregate Boundaries and Read–Write Scope in a Connected Graph

A Neo4j graph can connect thousands of nodes across many relationship types, yet that does not mean a write operation should load and update the entire connected subgraph. When designing a Spring Data Neo4j (SDN) application, you need to distinguish query scope from aggregate boundaries: read queries can span multiple aggregates, while a write command should focus on the aggregate root responsible for protecting its consistency rules.

This boundary helps define what data must be read to process a command, what data is allowed to change together, and how far a transaction needs to reach. It also prevents turning a richly connected graph into an oversized object graph in application memory.

## 1. An aggregate is a consistency boundary

In Domain-Driven Design (DDD), an aggregate is a cluster of domain objects managed as a single consistency unit. Each aggregate has an **aggregate root** serving as its primary external entry point. Business rules that must hold immediately within the aggregate are checked through the root before changes are persisted.

For example, in a sales system:

- `PurchaseOrder` is the aggregate root for an order.
- Order line items along with their quantity and unit price at order time belong to the order's consistency scope.
- `Product` is a separate aggregate with its own lifecycle and update rules.
- `Customer` can also be a separate aggregate.

In Neo4j, these entities can be connected into a graph:

```mermaid
graph LR
    C[Customer] -->|PLACED| O[PurchaseOrder]
    O -->|HAS_LINE: quantity, unitPriceMinor| P[Product]
    O -->|SHIPPED_TO| A[Address]
```

The diagram depicts the connections in the graph. Aggregate boundaries are a business modeling decision, not something automatically determined by whether nodes share a relationship. `PurchaseOrder` can be the root managing its line items, while `Product`, `Customer`, and `Address` remain independent entities.

Some key principles:

- The aggregate root is the entry point for performing business state changes on the aggregate.
- Invariants that must hold immediately after each command must be validated within the relevant aggregate scope.
- Other aggregates are typically referenced by identifier; they do not automatically become part of the object graph modified at the same time.
- A relationship can carry its own business data, but having properties on a relationship does not by itself determine aggregate ownership.
- A Neo4j transaction can update multiple nodes, but bundling multiple aggregates into a single write command widens the consistency scope that needs coordination.

## 2. Do not equate a graph region with an aggregate

Graphs are designed to express relationships. A `Customer` node can connect to many `PurchaseOrder` nodes, each order connects to many `Product` nodes, and a product may be used across thousands of orders. If you treat the entire set of nodes reachable from `Customer` as one aggregate, a small change like adding a line item could pull in large amounts of unrelated data.

Distinguish three concepts:

| Concept | Question to answer | Example |
|---|---|---|
| Connected graph | Which entities have relationships with one another? | Customer places orders; orders contain products |
| Aggregate | Which data must be validated and changed as one consistency unit? | An order and its order line items |
| Query scope | Which nodes and relationships does a use case need to traverse when reading? | Revenue report across customers, products, and orders |

A reporting query can traverse across multiple aggregates to aggregate data. That does not merge those aggregates into a single write unit. Conversely, a command to add a line item only needs to read the order, check the order's status and line-item rules, and update the data belonging to the order aggregate.

## 3. Designing the aggregate root and relationship properties

Suppose an order has multiple line items. Each line item needs to store quantity and unit price at the time the order was placed. This unit price is historical transaction data and should not depend on the product's current price.

In Neo4j, you can model line items using a relationship with properties:

```cypher
CREATE (o:PurchaseOrder {orderId: 'ORD-1001', status: 'DRAFT'})
CREATE (p:Product {productId: 'PRD-01', name: 'Keyboard'})
CREATE (o)-[:HAS_LINE {quantity: 2, unitPriceMinor: 850000}]->(p);
```

Here, `PurchaseOrder` is the root node. The `HAS_LINE` relationship stores the quantity and unit price locked in when the order was created. `Product` is referenced from the order and can belong to another aggregate.

SDN supports mapping relationships with properties using `@RelationshipProperties` and `@TargetNode`:

```java
import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class OrderLine {

    @RelationshipId
    private Long id;

    private int quantity;
    private long unitPriceMinor;

    @TargetNode
    private Product product;

    protected OrderLine() {
    }

    public OrderLine(Product product, int quantity, long unitPriceMinor) {
        this.product = product;
        this.quantity = quantity;
        this.unitPriceMinor = unitPriceMinor;
    }
}
```

The aggregate root can map the collection of line items:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("PurchaseOrder")
public class PurchaseOrder {

    @Id
    private String orderId;

    @Version
    private Long version;

    private String status;

    @Relationship(type = "HAS_LINE")
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {
    }

    public void addLine(Product product, int quantity, long priceAtOrderMinor) {
        if (!"DRAFT".equals(status)) {
            throw new IllegalStateException("Only draft orders can be changed");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        lines.add(new OrderLine(product, quantity, priceAtOrderMinor));
    }
}
```

This is a condensed example of the mapping structure; a real project should add constructors, getters, setters, or domain methods suited to how SDN instantiates and hydrates entities. `orderId` is an application-assigned identifier. `@Version` enables optimistic locking to detect updates based on a stale version. `@Id` and `@Version` are imported from `org.springframework.data.annotation`; the relationship annotations belong to SDN's schema package.

In this model, `PurchaseOrder` controls adding line items and order status. `OrderLine` is link data within the order's scope, while `Product` is referenced as a separate node. When a product's price changes, the price stored on `HAS_LINE` preserves the order's history.

Not every relationship needs a `@RelationshipProperties` class. If a relationship has no properties and no distinct domain behavior, a simple relationship mapping may be sufficient. If the relationship carries data such as quantity, sequence, role, effective period, or status, relationship properties usually express the model more clearly.

## 4. Defining read scope per use case

Read scope is determined by the data a screen, API, or workflow needs to return. It can span multiple aggregates and does not need to match the write scope.

For example, an order detail screen needs the order ID, status, product name, quantity, and locked unit price. You can query the graph directly and return a projection containing only the needed fields:

```java
public interface OrderLineView {
    String getOrderId();
    String getProductId();
    String getProductName();
    Integer getQuantity();
    Long getUnitPriceMinor();
}
```

```java
import java.util.List;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PurchaseOrderRepository
        extends Neo4jRepository<PurchaseOrder, String> {

    @Query("""
        MATCH (o:PurchaseOrder {orderId: $orderId})
              -[line:HAS_LINE]->(p:Product)
        RETURN o.orderId AS orderId,
               p.productId AS productId,
               p.name AS productName,
               line.quantity AS quantity,
               line.unitPriceMinor AS unitPriceMinor
        ORDER BY p.name
        """)
    List<OrderLineView> findOrderLines(@Param("orderId") String orderId);
}
```

The read query traverses from the order to the product to fetch the product's current name along with the historical quantity and unit price from the relationship. The result is a projection, requiring no loading of the full entity graph into memory. Depending on the SDN version and how the projection is declared, ensure that aliases in `RETURN` match the property or accessor names expected by the projection.

Some choices when designing read scope:

1. Query only the nodes and relationships actually needed for the use case.
2. Use projections or DTOs when only a small set of fields is needed.
3. Use `DISTINCT` when multiple paths can produce duplicate rows and the business logic requires deduplication.
4. Use `OPTIONAL MATCH` when a link may not exist yet and results should still be returned.
5. Place filter predicates near the appropriate pattern and inspect plans with `EXPLAIN` or `PROFILE` when a query has multiple hops.

Do not load a large aggregate just to display a single count or a few fields. Likewise, do not force every read query through the aggregate root if a Cypher projection can answer the use case directly and clearly.

## 5. Defining write scope and protecting invariants

A command should start from the aggregate root it needs to modify. The root checks business conditions before mutating state. For example, adding a line item needs to check that the order is still in `DRAFT` status, that the quantity is positive, and any product-related rules.

A service can coordinate the operation within a Spring transaction:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderCommandService {

    private final PurchaseOrderRepository orders;
    private final ProductRepository products;

    public OrderCommandService(
            PurchaseOrderRepository orders,
            ProductRepository products) {
        this.orders = orders;
        this.products = products;
    }

    @Transactional
    public void addLine(
            String orderId,
            String productId,
            int quantity,
            long priceAtOrderMinor) {

        PurchaseOrder order = orders.findById(orderId)
                .orElseThrow(() -> new IllegalArgumentException("Order not found"));
        Product product = products.findById(productId)
                .orElseThrow(() -> new IllegalArgumentException("Product not found"));

        order.addLine(product, quantity, priceAtOrderMinor);
        orders.save(order);
    }
}
```

The service loads the root to be modified, obtains a reference to the product, and invokes the domain method on the root. `@Transactional` defines the transaction boundary for repository operations in the service. Configure the application's Neo4j transaction manager and invoke the method through a Spring proxy so the transaction is applied properly.

This example assumes `findById` loads all line items required for `addLine` to check its rules. In a real application, clearly define which relationship data must be loaded to enforce invariants; if a collection is bounded or incomplete, use an appropriate loading query or a dedicated verification query before saving.

Do not take a partial projection with only a few fields, convert it into an entity with empty collections, and call `save` as if it were the complete aggregate. When SDN saves an entity with mapped relationships, the relationship set in the object graph can affect the synchronized relationship state. Ensure that entities used for write commands carry the required relationship data, and understand the save semantics of the SDN version in use.

## 6. Transactions and updating multiple aggregates

Neo4j transactions let you group multiple read/write operations to commit or roll back together. In SDN, `@Transactional` at the service layer is typically where the transaction boundary of a use case is expressed.

However, database transactions and aggregate boundaries solve two different problems:

- A transaction defines which database operations commit or roll back together.
- An aggregate defines which group of data must protect invariants as a single business unit.

A command updating `PurchaseOrder` should not arbitrarily modify descriptive data on `Product` just because the two nodes are connected. If the business requires modifying multiple aggregates with immediate atomicity, you can consider a Neo4j transaction spanning those changes, but you must control its scope, lock contention, and the risk of tight coupling across domain areas.

If steps can complete independently or span multiple systems, consider an event-driven workflow or saga. For example, confirming an order may trigger inventory reservation, payment, and shipping requests; each part manages its own state and the orchestration workflow handles completion or compensation when a step fails.

### Detecting concurrent updates

When two requests read the same aggregate and then update it nearly simultaneously, optimistic locking helps detect requests based on a stale version. In SDN, you can declare a `@Version` field on the entity:

```java
@Version
private Long version;
```

SDN uses the version value to validate updates. If one request writes a new version ahead of the other, the stale request can fail with an optimistic locking error rather than silently overwriting changes. The application should handle conflict cases by reloading data, re-checking business conditions, and asking for a retry when appropriate.

Optimistic locking does not replace transactions, nor does it automatically protect invariants spanning multiple aggregates. It helps detect update conflicts on versioned entities.

## 7. Choosing read and write strategies by need

A well-designed model can use different access patterns over the same graph:

| Need | Suitable scope | Recommended implementation |
|---|---|---|
| Add a line item to an order | `PurchaseOrder` aggregate | Load the root and data needed for invariants, call domain behavior on the root, save in a transaction |
| Rename a product | `Product` aggregate | Load and update `Product` via its own repository |
| Display order details | Order, line-item relationships, and product | Cypher projection/DTO selecting only required fields |
| Revenue report by customer | Multiple customers, orders, and line items | Aggregation query across the graph, optionally using a projection or read model |
| Confirm order and reserve inventory | Multiple aggregates and business workflow | Short transaction if atomic within one database; events/saga if multiple independent steps |

When read queries become complex or run frequently, you can build a read model tailored to the screen or report. A read model can be computed from the source graph or updated via events. It optimizes reads without forcing the write model to mirror the UI structure.

## 8. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating every reachable node as one aggregate | Oversized aggregate, loading and updating unnecessary data | Define boundaries by invariants and business lifecycle |
| Treating every relationship as an ownership link | Easy to accidentally alter shared nodes when saving an aggregate | Distinguish aggregate-owned relationships from references to other aggregates |
| Using the write entity graph for every read query | Loads excessive data and increases mapping overhead | Use projections or DTOs for read use cases |
| Saving an entity with incomplete relationship collections | May unintentionally drop or alter links depending on mapping and save semantics | Load the exact data required for writes; never convert projections into aggregates for saving |
| Placing invariants in controllers or scattered repository queries | Business rules are fragmented and easily bypassed | Move behavior and validation into the aggregate root or an appropriate domain service |
| Bundling multiple aggregates into one transaction out of habit | Increases contention and tight coupling between use cases | Use broad transactions only when immediate atomicity is truly required |
| Assuming `@Version` replaces transactions | Multi-step operations may lose atomicity | Combine optimistic locking with proper transactions |

## 9. Design workflow for a use case

Before writing repositories or Cypher, describe the use case using these questions:

1. **Command or query?** Does the use case mutate state or only read data?
2. **Which root is responsible?** Which aggregate root protects the invariants to be checked?
3. **What needs to be loaded?** Load only the nodes, relationships, and properties required to enforce business rules.
4. **Are other aggregates modified?** If yes, clearly state why immediate consistency is required and define the transaction scope.
5. **What result needs to be returned?** Entity, projection, or DTO? For read queries, prefer only the fields actually used.
6. **Is there update contention?** Consider `@Version` and optimistic locking handling.
7. **Does the query expand too broadly?** Add filter predicates, limit traversal where appropriate, and inspect with `PROFILE`.

Applying this to adding a product to an order: this is a command; `PurchaseOrder` is the root; load the order and required product data; changes stay within the order aggregate; persist within a transaction; check versioning under concurrent updates. For an order display screen, the query can traverse from the order across the relationship to the product and return a projection. Both use cases share the same graph while maintaining distinct read–write scopes.

## Conclusion

Aggregate boundaries are the consistency boundaries of the business model, whereas graph traversal is how you access the nodes and relationships needed for a use case. In Spring Data Neo4j, let the aggregate root guard changes within its scope, use transactions for units of work that must commit or roll back together, and use Cypher projections or DTOs for read queries spanning multiple aggregates. Clearly separating these two scopes lets the graph model preserve rich connectivity while keeping write operations bounded and controllable.
