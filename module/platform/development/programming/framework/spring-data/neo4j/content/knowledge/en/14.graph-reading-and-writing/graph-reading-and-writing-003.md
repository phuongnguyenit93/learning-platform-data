# Saving Shared Nodes Without Creating Unintended Duplicates

In a Neo4j graph, multiple entities can reference the same node. For example, multiple orders can contain the same product; multiple articles can reference the same author; multiple employees can work in the same department. When persisting part of a graph with Spring Data Neo4j (SDN), the application must preserve the identity of shared nodes so that new relationships point to the existing node instead of creating duplicate copies.

It is important to distinguish a **shared node** from a **link-specific relationship**. A product is a shared node, whereas the quantity and locked-in unit price for each order typically belong on the `CONTAINS` relationship. Designing clear identifiers, loading existing nodes before linking, and using constraints together with `MERGE` when writing via Cypher protect graph consistency.

## 1. Shared Nodes in the Graph

Suppose two different orders both contain the product `PRD-01`. The desired model is a single `Product` node connected to two `PurchaseOrder` nodes:

```mermaid
graph LR
    O1[PurchaseOrder ORD-01] -->|CONTAINS: quantity 2| P[Product PRD-01]
    O2[PurchaseOrder ORD-02] -->|CONTAINS: quantity 1| P
```

If the application creates a new `Product` node on every order even when it has the same `PRD-01`, the graph will accumulate duplicate nodes representing the same product. When updating the product's name or status, those copies can diverge. Reporting queries can also count the same product as multiple distinct entities.

Separate data by meaning:

- `Product` holds shared information such as SKU, name, and product description attributes.
- `PurchaseOrder` holds order-specific information.
- The `CONTAINS` relationship holds data specific to that order line, such as quantity and unit price at the time of purchase.

Do not copy shared properties into every order if that data needs to be managed centrally. Conversely, historical data such as the finalized unit price should be stored on the relationship or a separate line-item node so that changing the product's current price does not alter past order history.

## 2. Stable Identity for Shared Nodes

SDN needs an identifier to recognize an entity. For business data such as products, an application-assigned key such as `sku` can be used as `@Id`:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Product")
public class Product {

    @Id
    private String sku;

    private String name;

    @Version
    private Long version;

    protected Product() {
    }

    public Product(String sku, String name) {
        this.sku = sku;
        this.name = name;
    }

    public String getSku() {
        return sku;
    }

    public String getName() {
        return name;
    }
}
```

`sku` is a business identifier controlled by the application. `@Version` supports optimistic locking and also helps Spring Data distinguish new vs. existing entity state when using externally assigned IDs: a new entity has an unset version; a loaded entity carries the current version. Do not manually set a version on a new entity.

The database should ensure that `sku` is unique. You can create a uniqueness constraint:

```cypher
CREATE CONSTRAINT product_sku_unique IF NOT EXISTS
FOR (p:Product)
REQUIRE p.sku IS UNIQUE;
```

The constraint protects data directly in Neo4j, even when multiple application instances write concurrently. Simply declaring `@Id` in Java does not automatically create a uniqueness constraint in the database; manage constraints through migrations or your project's schema deployment workflow.

Another option is to use a Neo4j-generated internal ID with `@Id @GeneratedValue`, while storing `sku` as a business property with a uniqueness constraint on `sku`. In that case, an entity representing an existing node must retain the internal ID loaded by SDN. Do not create a new entity with a null internal ID and expect SDN to automatically recognize it as the existing product node just because `sku` matches.

## 3. Mapping Individual Relationships to a Shared Node

Each order can contain multiple line items. The `CONTAINS` relationship connects the order to the product, while the relationship properties describe that specific line item in the order:

```cypher
CREATE (o:PurchaseOrder {orderId: 'ORD-01'})
CREATE (p:Product {sku: 'PRD-01', name: 'Keyboard'})
CREATE (o)-[:CONTAINS {
    lineId: 'LINE-01',
    quantity: 2,
    unitPriceMinor: 850000
}]->(p);
```

In SDN, map relationships with properties using `@RelationshipProperties` and `@TargetNode`:

```java
import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class OrderLine {

    @RelationshipId
    private Long id;

    private String lineId;
    private int quantity;
    private long unitPriceMinor;

    @TargetNode
    private Product product;

    protected OrderLine() {
    }

    public OrderLine(String lineId, Product product,
                     int quantity, long unitPriceMinor) {
        this.lineId = lineId;
        this.product = product;
        this.quantity = quantity;
        this.unitPriceMinor = unitPriceMinor;
    }
}
```

`@RelationshipId` is the technical identifier of the relationship managed by SDN. `lineId` is the business line-item code, while `product` is the reference to the shared `Product` node. Different orders can each have their own `OrderLine` pointing to the same `Product`.

The order entity declares the relationship collection:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;
import org.springframework.data.neo4j.core.schema.Direction;

@Node("PurchaseOrder")
public class PurchaseOrder {

    @Id
    private String orderId;

    @Version
    private Long version;

    @Relationship(type = "CONTAINS", direction = Direction.OUTGOING)
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {
    }

    public void addLine(String lineId, Product product,
                        int quantity, long unitPriceMinor) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        lines.add(new OrderLine(lineId, product, quantity, unitPriceMinor));
    }
}
```

In this example, `PurchaseOrder` is the root node, `OrderLine` models the relationship, and `Product` is the shared target node. Line items from two different orders can reference the same product object identified by `sku`.

## 4. Load the Shared Node Before Creating the Link

When creating or updating an order, look up the product by its stable identifier through the repository. If the product does not exist, handle it according to business rules: fail with an error or create the new product through a catalog management use case. Then attach the loaded entity to the order's relationship.

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface ProductRepository extends Neo4jRepository<Product, String> {
}

public interface PurchaseOrderRepository
        extends Neo4jRepository<PurchaseOrder, String> {
}
```

The service coordinates order updates:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final ProductRepository products;
    private final PurchaseOrderRepository orders;

    public OrderService(ProductRepository products,
                        PurchaseOrderRepository orders) {
        this.products = products;
        this.orders = orders;
    }

    @Transactional
    public void addProduct(
            PurchaseOrder order,
            String sku,
            String lineId,
            int quantity,
            long unitPriceMinor) {

        Product product = products.findById(sku)
                .orElseThrow(() -> new IllegalArgumentException("Product not found"));

        order.addLine(lineId, product, quantity, unitPriceMinor);
        orders.save(order);
    }
}
```

The key point is that `product` is loaded from the repository and carries the identifier and version of the existing node. When saving the order, SDN can recognize that target node as an existing entity and maintain the relationship to the right node. If you instantiate `new Product(sku, name)` every time you add a line item, the application creates a new entity with an unset version, which is not equivalent to referencing an existing node.

In this example, `order` is passed into the service to focus on adding a line item. In a real application, the service typically loads `PurchaseOrder` via `orders.findById(orderId)` inside the transaction and updates that root. Ensure the root and the relationships to be saved are fully loaded before calling `save`.

## 5. Distinguishing the Shared Node from New Relationships

When one product is added to two orders, the expected structure is:

- Only one `Product` node exists for that `sku`.
- Each order has its own `CONTAINS` relationship to the product node.
- `quantity`, `unitPriceMinor`, and `lineId` belong to each individual line item and do not overwrite data in other orders.

Example graph after creating two orders:

```cypher
MATCH (p:Product {sku: 'PRD-01'})
MATCH (o1:PurchaseOrder {orderId: 'ORD-01'})
MATCH (o2:PurchaseOrder {orderId: 'ORD-02'})
CREATE (o1)-[:CONTAINS {
    lineId: 'LINE-01', quantity: 2, unitPriceMinor: 850000
}]->(p)
CREATE (o2)-[:CONTAINS {
    lineId: 'LINE-07', quantity: 1, unitPriceMinor: 850000
}]->(p);
```

Do not create a copy of `Product` per order. If the current product price changes, older order lines still retain their locked-in `unitPriceMinor`. This illustrates sharing a node while keeping per-link data on the relationship.

If the domain allows the same product to appear multiple times within a single order, each line item needs its own `lineId` key. Do not assume the pair `orderId` and `sku` is always unique if the model allows multiple lines for the same product with different prices, batches, or conditions.

## 6. Using MERGE and Uniqueness Constraints When Writing with Cypher

For direct Cypher write statements, `MERGE` finds a node by key or creates it when absent. Combine it with uniqueness constraints to protect shared keys:

```cypher
CREATE CONSTRAINT product_sku_unique IF NOT EXISTS
FOR (p:Product)
REQUIRE p.sku IS UNIQUE;

CREATE CONSTRAINT purchase_order_id_unique IF NOT EXISTS
FOR (o:PurchaseOrder)
REQUIRE o.orderId IS UNIQUE;
```

You can then match or create nodes by their business keys:

```cypher
MERGE (p:Product {sku: $sku})
ON CREATE SET p.name = $productName,
              p.createdAt = datetime()
MERGE (o:PurchaseOrder {orderId: $orderId})
ON CREATE SET o.createdAt = datetime()
MERGE (o)-[line:CONTAINS {lineId: $lineId}]->(p)
SET line.quantity = $quantity,
    line.unitPriceMinor = $unitPriceMinor
RETURN p, o, line;
```

`ON CREATE SET` only initializes product properties when a new node is created. When the product already exists, the statement does not overwrite `p.name` with an input value that might be stale. If a use case has authority to update catalog information, perform that change in a dedicated business command.

`MERGE` on the relationship with `lineId` prevents recreating the same line item when the command is re-run with identical keys and endpoints. If the business logic has a different uniqueness rule, adjust the pattern to match the actual key. Uniqueness constraints on `Product.sku` and `PurchaseOrder.orderId` protect node uniqueness; do not rely on `MERGE` alone under concurrent writes.

## 7. Avoiding Patterns That Create Unintended Duplicates

Several common pitfalls cause duplicate nodes to appear in the graph:

1. **Creating a new entity on every reference:** `new Product(...)` with an identity state that SDN does not recognize as an existing node.
2. **Using a name instead of a key:** two products can share a name, or a name can change.
3. **Missing uniqueness constraints:** two concurrent requests can both check that a node does not exist and then create nodes with the same business key.
4. **Not loading the shared node:** an object graph constructed from input payloads lacks sufficient identity or version information for SDN to recognize the existing entity.
5. **Misusing technical IDs:** internal IDs and business keys have different lifecycles and purposes.

Use stable keys, enforce uniqueness constraints, and load existing entities from the repository before linking them. If using a generated internal ID, preserve the loaded ID; if using an application-assigned ID, consider `@Version` to manage newness and optimistic locking.

## 8. Reading Data Without Saving the Entire Object Graph

Not every use case needs to load entities and call `save`. If you only need to display orders alongside products, use a Cypher projection to read the required fields:

```java
public interface OrderProductView {
    String getOrderId();
    String getSku();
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

public interface OrderReadRepository
        extends Neo4jRepository<PurchaseOrder, String> {

    @Query("""
        MATCH (o:PurchaseOrder {orderId: $orderId})
              -[line:CONTAINS]->(p:Product)
        RETURN o.orderId AS orderId,
               p.sku AS sku,
               p.name AS productName,
               line.quantity AS quantity,
               line.unitPriceMinor AS unitPriceMinor
        ORDER BY p.name
        """)
    List<OrderProductView> findProducts(
            @Param("orderId") String orderId);
}
```

Projections only read data from the graph; they do not instantiate new `Product` entities and do not require saving the object graph back. This is typically the right choice for screens or reports that only need a subset of fields.

## 9. Verifying Shared Nodes After Writing

After creating multiple orders, you can verify the number of product nodes sharing the same SKU:

```cypher
MATCH (p:Product {sku: 'PRD-01'})
OPTIONAL MATCH (o:PurchaseOrder)-[line:CONTAINS]->(p)
RETURN count(DISTINCT p) AS productCount,
       count(line) AS lineCount,
       collect({orderId: o.orderId, lineId: line.lineId,
                quantity: line.quantity}) AS orderLines;
```

With the example data, `productCount` must be `1`, and `lineCount` equals the number of order lines referencing the product. If `productCount` is greater than one, locate duplicate nodes by SKU:

```cypher
MATCH (p:Product)
WITH p.sku AS sku, collect(elementId(p)) AS nodeIds, count(*) AS copies
WHERE copies > 1
RETURN sku, copies, nodeIds
ORDER BY copies DESC;
```

Verification queries help detect existing duplicate data. Before merging duplicate nodes, identify the canonical node, move relationships over to the canonical node, and resolve property conflicts according to business rules. Never delete duplicate nodes before handling the relationships still referencing them.

## 10. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Creating `new Product(...)` every time an item is added to an order | May create a new product node instead of referencing the existing one | Load the product via repository using a stable identifier |
| Relying solely on product name | Names are not guaranteed unique and can change | Use SKU or a stable business key |
| Omitting uniqueness constraints | Duplicate data can appear under concurrent writes | Create constraints for business keys |
| Placing order quantity and unit price on the Product node | One order can overwrite another order's data | Store per-line data on the relationship or an OrderLine node |
| Replacing a relationship collection with a partial list | During synchronization, relationships absent from the object graph may be removed | Load the full managed collection before saving or use a scoped write query |
| Using `MERGE` without specifying a relationship key | May merge distinct business order lines into one | Specify `lineId` or an appropriate line-item key |
| Using `ON MATCH SET` to update all shared properties | Stale input data can overwrite a node shared across many places | Update shared properties only through a use case with clear ownership |
| Assuming `@Id` automatically creates a constraint | The database can still accept duplicate nodes without a constraint | Manage uniqueness constraints in Neo4j |

## 11. Practice Exercises

Create one shared product and two orders:

```cypher
CREATE CONSTRAINT product_sku_unique IF NOT EXISTS
FOR (p:Product) REQUIRE p.sku IS UNIQUE;

MERGE (p:Product {sku: 'PRD-100'})
ON CREATE SET p.name = 'Monitor';

CREATE (:PurchaseOrder {orderId: 'ORD-100'});
CREATE (:PurchaseOrder {orderId: 'ORD-200'});
```

Complete the following tasks:

1. Write the `Product` entity with `sku` as `@Id` and a `@Version` field.
2. Write `OrderLine` using `@RelationshipProperties`, with `@RelationshipId`, `lineId`, `quantity`, `unitPriceMinor`, and `@TargetNode Product`.
3. Write the `PurchaseOrder` entity with a `List<OrderLine>` collection.
4. Use a service to load the same `PRD-100` product via `ProductRepository`, then add that product to both orders.
5. Save both orders and query the database to confirm there is only one `Product` node but two `CONTAINS` relationships.
6. Try creating a new product entity with only the same SKU and observe the role of version and the uniqueness constraint.
7. Write a `MERGE` query to add an order line by `lineId`, then re-run it with the same key and verify no duplicate line is created.

After completing the exercises, you should be able to explain why the product node is shared, why line-item data belongs on the relationship, how SDN recognizes existing entities, and the role of uniqueness constraints under concurrent writes.

## Conclusion

To save shared nodes without creating duplicates, identify nodes with stable keys, enforce uniqueness constraints in Neo4j, and load existing entities before attaching them to another aggregate's relationships. In SDN, `@Id` combined with `@Version` or a loaded generated ID distinguishes new from existing entities, while `@RelationshipProperties` holds link-specific data. When writing with Cypher, use `MERGE` on business keys and deliberately control `ON CREATE`/`ON MATCH`. This design maintains a single shared node across multiple aggregates while preserving per-relationship data.
