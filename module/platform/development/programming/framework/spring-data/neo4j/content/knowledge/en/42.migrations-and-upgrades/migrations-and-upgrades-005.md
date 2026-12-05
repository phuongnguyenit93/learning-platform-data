# Migrating from JPA: Redesigning Associations Around Business Questions

Migrating an application from JPA to Spring Data Neo4j (SDN) is not simply replacing `@ManyToOne` with `@Relationship`. JPA typically models data around tables, primary keys, foreign keys, and relational database transaction boundaries. Neo4j models data around nodes, relationships, and the paths the application needs to traverse. Therefore, a good migration must start from business questions and how the application traverses the graph.

For example, in an e-commerce system, the relational model might contain `customer`, `purchase_order`, `order_item`, and `product`. Questions such as "which products has a customer purchased?", "which customers bought the same product?", or "which products are frequently bought together?" traverse multiple foreign keys. In the graph model, `PLACED` and `CONTAINS` become meaningful direct relationships, allowing queries to express business paths clearly.

This lesson explains how to read an existing JPA model, extract key business questions, design corresponding nodes and relationships, map them with SDN, write Cypher following actual traversals, and migrate data with verification. The goal is to preserve the business meaning of the data while designing a graph tailored to how the application reads and updates it.

## 1. Differences in Modeling Mindset

In a relational model, entities typically correspond to tables; associations are represented by foreign keys or join tables. An ORM uses mapping metadata to build SQL joins, manage a persistence context, and synchronize object state with table rows.

In Neo4j, a node represents an entity or business concept; a relationship represents a named, directed connection between two nodes. Properties can reside on nodes or relationships depending on the data's meaning.

| Aspect | JPA / Relational Model | Neo4j / Graph Model |
|---|---|---|
| Entity | Row in a table | Node with one or more labels |
| Identifier | Primary key | Property chosen as a business ID or database-managed ID |
| Association | Foreign key, join table | Relationship with type and direction |
| Many-to-many | Join table | Direct relationship or relationship with properties |
| Association attributes | Columns on join table/join entity | Properties on a relationship or intermediate node |
| Querying associations | JOIN across tables | Pattern `MATCH` and relationship traversal |
| Data loading | Lazy/eager fetch, entity graphs, join fetch | Graph mapping by query and aggregate boundary |
| Write synchronization | Dirty checking in the persistence context | SDN syncs nodes/relationships from the saved entity graph |

There is no rule that one table must always become one node or one foreign key must always become one relationship. Those are starting points for analysis, not the final design.

## 2. Start from Business Questions, Not Annotations

Before writing `@Node` or `@Relationship`, gather the queries the system actually needs to support. For example, in a commerce domain:

1. Which orders has a customer placed?
2. Which products are in an order, and what were the quantity and price at purchase time?
3. Which customers bought the same product?
4. Which products are frequently bought together with items in the cart?
5. Which products can be recommended to a customer based on purchase history?
6. Which customer does an order belong to, and what line items does it have?

From these questions, identify the required paths:

```text
(Customer)-[:PLACED]->(PurchaseOrder)
                           |
                           + -[:CONTAINS {quantity, unitPriceMinor}]->(Product)
```

Each question should be expressible as a graph pattern. If queries frequently traverse from `Customer` through `PurchaseOrder` to `Product`, those relationships should be modeled directly with names expressing the domain semantics.

A good graph model lets readers look at a query and understand the business domain without inferring intent across multiple foreign key names.

## 3. Reading the Existing JPA Model

Suppose the JPA application has the following entities:

```java
import java.time.ZonedDateTime;
import java.util.ArrayList;
import java.util.List;

import jakarta.persistence.*;

@Entity
class Customer {
    @Id
    private Long id;

    private String name;

    @OneToMany(mappedBy = "customer")
    private List<PurchaseOrder> orders = new ArrayList<>();
}
```

```java
@Entity
class PurchaseOrder {
    @Id
    private Long id;

    private ZonedDateTime placedAt;
    private String status;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;

    @OneToMany(mappedBy = "order", cascade = CascadeType.ALL)
    private List<OrderItem> items = new ArrayList<>();
}
```

```java
@Entity
class OrderItem {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private PurchaseOrder order;

    @ManyToOne(fetch = FetchType.LAZY)
    private Product product;

    private int quantity;
    private long unitPriceMinor;
    private String currencyCode;
    private String lineNumber;
}
```

```java
@Entity
class Product {
    @Id
    private Long id;

    private String sku;
    private String name;
    private long currentPriceMinor;
}
```

The relational schema typically has these foreign keys:

```text
customer
  id (PK)
  name

purchase_order
  id (PK)
  customer_id (FK -> customer.id)
  placed_at
  status

order_item
  id (PK)
  order_id (FK -> purchase_order.id)
  product_id (FK -> product.id)
  quantity
  unit_price_minor
  currency_code
  line_number

product
  id (PK)
  sku
  name
  current_price_minor
```

`OrderItem` is a separate entity because it holds business data `quantity` and `unitPriceMinor`, and may have its own identity or lifecycle. In the graph, it can be represented as a `CONTAINS` relationship between `PurchaseOrder` and `Product`, carrying those two properties. This is a classic example of turning a join entity into relationship properties.

However, if `OrderItem` has an independent lifecycle, is referenced by multiple aggregates, has multiple states, or has its own associations, keeping it as an `OrderLine` node may be more appropriate. The decision depends on the business questions and how the data is managed.

## 4. Building a Mapping Table Before Writing Code

A mapping table helps the migration team align on the meaning of the data:

| Relational Source | Graph Target | Reason |
|---|---|---|
| `customer` | `(:Customer)` | Customer is an entity with its own identity and attributes |
| `purchase_order` | `(:PurchaseOrder)` | Order has its own status, timestamp, and lifecycle |
| `product` | `(:Product)` | Product is shared and referenced by many orders |
| `purchase_order.customer_id` | `(:Customer)-[:PLACED]->(:PurchaseOrder)` | Expresses the customer placing an order |
| `order_item.order_id` + `product_id` | `(:PurchaseOrder)-[:CONTAINS]->(:Product)` | Expresses an order containing a product |
| `order_item.quantity` | `CONTAINS.quantity` | Quantity belongs to this product's occurrence in the order |
| `order_item.unit_price_minor` | `CONTAINS.unitPriceMinor` | Historical price belongs to the line item, not the current price of `Product` |
| `order_item.currency_code` | `CONTAINS.currencyCode` | Currency of the price at purchase time |
| `order_item.id` | `CONTAINS.legacyOrderItemId` (if needed) | Preserves the source key for reconciliation or sync during transition |

Keeping `unitPriceMinor` on the relationship is an important business decision. A product's current price can change; the price at purchase time must stay fixed per order. Placing historical prices on the `Product` node would allow later purchases to corrupt the history of earlier orders.

Monetary values in minor units should be accompanied by a currency code, such as `unitPriceMinor = 125000` and `currencyCode = "VND"`. If the entire system uses a single currency, document that convention explicitly; if multiple currencies are supported, you cannot compare or sum amounts based solely on the integer values.

Do not copy all `order_item` columns onto `Product`. Place each property on the element that truly owns it.

## 5. A Foreign Key Does Not Always Become a Relationship

When migrating from JPA, you can start with these guidelines:

- A foreign key pointing to a business entity usually becomes a relationship.
- A join table containing only two foreign keys usually becomes a direct relationship.
- A join table with attributes describing the link can become relationship properties.
- A join table with its own lifecycle, state, identity, or separate links can become an intermediate node.
- A technical table serving only uniqueness, auditing, or ORM mapping does not necessarily need to become a node.

For example, `user_role` can become `(:User)-[:HAS_ROLE]->(:Role)` if it only represents membership. If membership has an expiration date, granter, approval status, or change history, you may use relationship properties or a `RoleAssignment` node depending on query and lifecycle needs.

Do not turn a join table into a relationship solely because it has two foreign keys. Ask: "Is this record an event or entity that the business needs to access independently?" If yes, an intermediate node may fit better.

## 6. Choosing a Node vs. Relationship Properties for Link Data

A relationship can carry properties when the data describes the link itself:

```text
(PurchaseOrder)-[:CONTAINS {
    quantity: 2,
    unitPriceMinor: 125000,
    currencyCode: "VND",
    lineNumber: 1
}]->(Product)
```

This is a natural representation when a line item only has meaning in the link between an order and a product.

Use an intermediate node when the record must be queried or managed independently:

```text
(PurchaseOrder)-[:HAS_LINE]->(OrderLine)
                                  |
                                  + -[:FOR_PRODUCT]->(Product)
```

Choose relationship properties when:

- Data belongs strictly to a single link between two nodes.
- There is no need to reference the relationship as an independent node.
- The data's lifecycle depends on both endpoints.
- Queries typically traverse across that relationship.

Choose an intermediate node when:

- The record has an independent state or lifecycle.
- The record is referenced by multiple other entities.
- Multiple relationships enter or leave the record.
- Separate auditing or a distinct business identifier is needed for the record.
- The record participates in multiple different business questions as an entity.

## 7. Cardinality in a Graph Must Be Managed Explicitly

A relational database can use a unique constraint on a foreign key to enforce one-to-one or one-to-many. Neo4j relationships do not automatically enforce cardinality that way. A node can have multiple relationships of the same type, and the graph can hold multiple edges between the same two nodes.

For example, if business rules require a `PurchaseOrder` to belong to only one `Customer`, the application must enforce that rule on write. You can use unique constraints for node IDs, but a unique constraint will not prevent two `PLACED` relationships from two different customers to the same order.

Clarify explicitly:

- Can one order have multiple customers?
- How many orders can one customer place?
- Can one order contain the same product multiple times?
- Can two nodes have multiple relationships of the same type?
- Can a relationship be deleted or only transitioned to an inactive state?

If `OrderItem` allows multiple lines for the same product in one order, the `CONTAINS` relationship must be distinguished by `lineNumber` or an appropriate business key. Do not collapse them into a `Set<Product>` if doing so loses multi-line item information.

## 8. Choosing Relationship Direction Based on Semantics and Queries

Neo4j relationships are directed. Direction should reflect a consistent convention, usually following the direction of action or from subject to object:

```text
(Customer)-[:PLACED]->(PurchaseOrder)
(PurchaseOrder)-[:CONTAINS]->(Product)
```

This makes Cypher read naturally:

```cypher
MATCH (customer:Customer)-[:PLACED]->(order:PurchaseOrder)
      -[:CONTAINS]->(product:Product)
RETURN customer, order, product;
```

If a query frequently traverses in the reverse direction, Cypher can still match incoming relationships:

```cypher
MATCH (product:Product)<-[:CONTAINS]-(order:PurchaseOrder)
      <-[:PLACED]-(customer:Customer)
WHERE product.sku = $sku
RETURN customer, order;
```

Do not create two opposing relationships just to support bidirectional queries if they represent the same event. Two edges can drift out of sync during updates. Create separate relationships only when they carry distinct business semantics.

In SDN, you also do not need to declare the same association on both entities simply because JPA previously had two fields referencing each other. A bidirectional mapping can cause SDN-generated queries to eagerly pull in further graph branches via metadata on both sides. Start with a unidirectional mapping on the aggregate that owns the relationship; Cypher can still match the edge in the incoming direction when a use case needs reverse queries.

## 9. Designing the Graph for the Workload Rather Than Rebuilding the SQL Schema

One way to test a design is to write representative Cypher queries for your use cases upfront. If a query still has to hop through multiple intermediate nodes just to express a simple business concept, reconsider the graph model.

Example question "Which products has a customer purchased?":

```cypher
MATCH (customer:Customer {customerId: $customerId})
      -[:PLACED]->(:PurchaseOrder)
      -[line:CONTAINS]->(product:Product)
RETURN product.sku AS sku,
       product.name AS name,
       sum(line.quantity) AS totalQuantity
ORDER BY name;
```

Question "Who bought the same product as this customer?":

```cypher
MATCH (customer:Customer {customerId: $customerId})
      -[:PLACED]->(:PurchaseOrder)
      -[:CONTAINS]->(product:Product)
      <-[:CONTAINS]-(:PurchaseOrder)
      <-[:PLACED]-(other:Customer)
WHERE other <> customer
RETURN DISTINCT other.customerId AS customerId,
       other.name AS name;
```

Question "Recommend products the customer has not bought yet based on customers with similar history":

```cypher
MATCH (customer:Customer {customerId: $customerId})
      -[:PLACED]->(:PurchaseOrder)
      -[:CONTAINS]->(knownProduct:Product)
      <-[:CONTAINS]-(:PurchaseOrder)
      <-[:PLACED]-(similarCustomer:Customer)
      -[:PLACED]->(:PurchaseOrder)
      -[:CONTAINS]->(candidate:Product)
WHERE similarCustomer <> customer
  AND NOT EXISTS {
      MATCH (customer)-[:PLACED]->(:PurchaseOrder)-[:CONTAINS]->(candidate)
  }
RETURN candidate.sku AS sku,
       candidate.name AS name,
       count(DISTINCT similarCustomer) AS evidence
ORDER BY evidence DESC, name
LIMIT $limit;
```

These queries express business relationships directly. On large datasets, inspect `PROFILE`, limit results, and verify indexes on anchor properties such as `customerId` and `sku`.

## 10. Designing SDN Entities from the Graph Model

`Customer` node:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;
import org.springframework.data.neo4j.core.schema.Version;

@Node("Customer")
public class Customer {

    @Id
    private String customerId;

    @Version
    private Long version;

    private String name;

    @Relationship(type = "PLACED", direction = Relationship.Direction.OUTGOING)
    private List<PurchaseOrder> orders = new ArrayList<>();

    protected Customer() {
    }

    public String getCustomerId() { return customerId; }
    public String getName() { return name; }
    public List<PurchaseOrder> getOrders() { return orders; }
}
```

`PurchaseOrder` node:

```java
import java.time.ZonedDateTime;
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;
import org.springframework.data.neo4j.core.schema.Version;

@Node("PurchaseOrder")
public class PurchaseOrder {

    @Id
    private String orderId;

    @Version
    private Long version;

    private ZonedDateTime placedAt;
    private String status;

    @Relationship(type = "CONTAINS", direction = Relationship.Direction.OUTGOING)
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {
    }

    public String getOrderId() { return orderId; }
    public ZonedDateTime getPlacedAt() { return placedAt; }
    public String getStatus() { return status; }
    public List<OrderLine> getLines() { return lines; }
}
```

`OrderLine` relationship properties:

```java
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class OrderLine {

    @RelationshipId
    private Long id;

    private String lineNumber;
    private Long legacyOrderItemId;
    private Integer quantity;
    private Long unitPriceMinor;
    private String currencyCode;

    @TargetNode
    private Product product;

    protected OrderLine() {
    }

    public String getLineNumber() { return lineNumber; }
    public Long getLegacyOrderItemId() { return legacyOrderItemId; }
    public Integer getQuantity() { return quantity; }
    public Long getUnitPriceMinor() { return unitPriceMinor; }
    public String getCurrencyCode() { return currencyCode; }
    public Product getProduct() { return product; }
}
```

`Product` node:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Version;

@Node("Product")
public class Product {

    @Id
    private String sku;

    @Version
    private Long version;

    private String name;
    private Long currentPriceMinor;

    protected Product() {
    }

    public String getSku() { return sku; }
    public String getName() { return name; }
    public Long getCurrentPriceMinor() { return currentPriceMinor; }
}
```

These examples use business IDs assigned from the source system and declare `@Version` so SDN can detect new/existing state and support optimistic locking. When creating new nodes via SDN, let the framework manage the version; do not manually increment the version in business logic.

`@RelationshipProperties` describes a relationship's properties and requires exactly one `@TargetNode` field pointing to the node at the other end. Do not place `quantity` or `unitPriceMinor` on `Product`, because they belong to a specific order line.

`@RelationshipId` is a technical identifier used by Neo4j/SDN to identify the mapped relationship during updates. Do not use this value as a business key or expose it in an API; `lineNumber` is the business attribute in this example.

## 11. Why Not Keep `OrderItem` as a Node?

Both representations can be valid, but they serve different purposes.

Relationship properties:

```text
(PurchaseOrder)-[:CONTAINS {quantity: 2, unitPriceMinor: 125000}]->(Product)
```

Intermediate node:

```text
(PurchaseOrder)-[:HAS_LINE]->(OrderLine)
(OrderLine)-[:FOR_PRODUCT]->(Product)
```

Choose relationship properties if the line item only holds information about the link between order and product. Choose an `OrderLine` node if you need a separate identifier, auditing, per-line delivery status, or multiple other relationships pointing directly to the line item.

Do not mechanically convert every join table into relationship properties. A join entity may carry more complex domain responsibilities than a single edge.

## 12. Identifiers When Migrating from Primary Keys to Business IDs

JPA commonly uses numeric surrogate keys such as `customer.id = 1001`. In the graph model, you can keep using source IDs or choose business keys such as `customerId`, `orderId`, and `sku`.

Criteria:

- Is the ID stable throughout its lifecycle?
- Is it unique across the entire graph/database?
- Can it be reused after deletion?
- Can it be composed from tenant and source ID?
- Does the source ID need to be kept for reconciliation and synchronization?

If `id=42` can exist in both the `customer` and `product` tables, do not put them under the same label and same ID namespace without differentiation. Different labels can share the same ID property name, provided application lookups specify the label. For multi-tenancy, you can use a composite business key or keep `tenantId` as a property with an appropriate unique constraint.

In the JPA example, the primary keys are `Long`, whereas the graph entities use `String customerId`, `String orderId`, and `String sku` as IDs. This is an intentional switch to business keys, not an automatic conversion. The CSV must supply corresponding stable keys; if only numeric surrogate keys exist, you can convert them into stable strings or store them separately as `legacyCustomerId` while generating business IDs. Keep the ID type consistent across the `@Id` field, the repository generic parameter, and the imported data.

Constraint examples:

```cypher
CREATE CONSTRAINT customer_id_unique IF NOT EXISTS
FOR (c:Customer)
REQUIRE c.customerId IS UNIQUE;

CREATE CONSTRAINT order_id_unique IF NOT EXISTS
FOR (o:PurchaseOrder)
REQUIRE o.orderId IS UNIQUE;

CREATE CONSTRAINT product_sku_unique IF NOT EXISTS
FOR (p:Product)
REQUIRE p.sku IS UNIQUE;
```

Constraints prevent duplicate nodes during repeated imports or when two requests concurrently create the same business entity. `MERGE` does not replace a unique constraint in concurrent environments; the constraint is the database-level guarantee of uniqueness.

## 13. Mapping Repositories and Custom Cypher

A repository for a node can be declared as follows:

```java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface CustomerRepository extends Neo4jRepository<Customer, String> {
    Optional<Customer> findByCustomerId(String customerId);
}
```

SDN generates derived queries from properties and mapping metadata. When a specific traversal is needed, use `@Query`:

```java
import java.util.List;

import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

@Query("""
    MATCH (c:Customer {customerId: $customerId})
          -[:PLACED]->(o:PurchaseOrder)
          -[line:CONTAINS]->(p:Product)
    RETURN p.sku AS sku,
           p.name AS name,
           sum(line.quantity) AS totalQuantity
    ORDER BY name
    """)
List<ProductPurchaseSummary> findPurchasedProducts(
    @Param("customerId") String customerId
);
```

Projection:

```java
public record ProductPurchaseSummary(
    String sku,
    String name,
    Long totalQuantity
) {
}
```

Aliases in `RETURN` must match the property or constructor parameter names used by the projection. For custom queries returning DTOs, return only the fields needed for the use case.

If a custom query returns a domain entity, it must return the full graph structure needed for SDN to hydrate that entity. Do not take a partially mapped entity and call `save()` as if it were the full aggregate; relationships missing from the object may be deleted when SDN synchronizes the graph. Use DTOs for read-only queries, reload the full aggregate before writing, or use persistence projections to explicitly scope the fields to update.

## 14. Do Not Mechanically Carry Lazy-Loading Habits into Graphs

In JPA, `FetchType.LAZY` is often used to avoid joins or defer loading associations until code accesses them. However, if a service iterates over a lazy collection, it can trigger N+1 queries or lazy initialization errors once the persistence context closes.

In SDN, graph mapping executes according to queries and mapping metadata. Repository-generated queries fetch the relationships required by the mapping; custom Cypher explicitly decides which part of the graph is returned. A bidirectional mapping or one with many association branches can cause a wider graph to be hydrated than intended. Do not assume a relationship field will load on demand whenever a getter is called like a Hibernate lazy proxy.

Instead of translating every `FetchType.LAZY` into a similar annotation, define a read model per use case:

- List page: needs only ID, name, and status; use a projection.
- Detail page: load only the associations actually displayed.
- Reports: use aggregation Cypher returning a DTO.
- Recommendations: use bounded traversals without hydrating the entire entity graph.
- Command updates: load the full aggregate/relationships to be managed before calling save.

## 15. Aggregate Boundaries and Save Scope

In JPA, cascades and orphan removal typically govern the lifecycle of related entities. In SDN, `save()` synchronizes the node along with the relationships mapped in the entity graph. If an association is declared but the submitted object contains only partial state, saving can delete relationships absent from that object.

Define aggregate boundaries clearly: which portion of the graph does a command service manage as one consistent unit? Not every part of the graph reachable from a root belongs to the same aggregate.

Principles:

1. Load all relationships within the command's update scope.
2. Do not save an object partially hydrated from a custom query as a full aggregate.
3. Use DTOs for read paths.
4. Use `Neo4jTemplate.saveAs` with a persistence projection or targeted Cypher when updating only a subset.
5. Place transactions at the business boundary requiring atomic updates.

## 16. Separating Read Models and Write Models During Migration

A JPA application might use the same entity classes for reading, editing, and writing. When moving to a graph, you can keep the service organization while clearly separating queries that return data from commands that mutate the graph.

Read model example:

```java
public record CustomerOrderRow(
    String orderId,
    String status,
    String productSku,
    String productName,
    Integer quantity
) {
}
```

Read query example:

```cypher
MATCH (c:Customer {customerId: $customerId})
      -[:PLACED]->(o:PurchaseOrder)
      -[line:CONTAINS]->(p:Product)
RETURN o.orderId AS orderId,
       o.status AS status,
       p.sku AS productSku,
       p.name AS productName,
       line.quantity AS quantity
ORDER BY orderId, productSku;
```

A command service should accept a command object such as `ChangeOrderStatus`, validate allowed state transitions, load the order along with required associations, and then apply updates. Do not pass a query-result DTO directly as an entity to save.

## 17. Migrating Data from a Relational Database to Neo4j

Data migration should be split into repeatable, reconcilable steps:

1. Finalize table/column/FK mappings to labels/properties/relationships.
2. Finalize ID strategies and node constraints.
3. Import nodes first: `Customer`, `PurchaseOrder`, `Product`.
4. Import relationships after endpoint nodes exist.
5. Transform join table data into relationship properties or intermediate nodes as designed.
6. Verify counts, orphan references, duplicate keys, and null/formatted properties.
7. Run batch reconciliation and save discrepancy reports.
8. Trial business queries against the imported graph.
9. Choose a cutover and rollback strategy before shifting production traffic.

Example importing nodes from CSV:

```cypher
LOAD CSV WITH HEADERS FROM 'file:///customers.csv' AS row
CALL {
    WITH row
    MERGE (c:Customer {customerId: row.customer_id})
    ON CREATE SET c.version = 0
    SET c.name = row.name
} IN TRANSACTIONS OF 1000 ROWS;
```

Example importing `PurchaseOrder`:

```cypher
LOAD CSV WITH HEADERS FROM 'file:///orders.csv' AS row
CALL {
    WITH row
    MERGE (o:PurchaseOrder {orderId: row.order_id})
    ON CREATE SET o.version = 0
    SET o.status = row.status,
        o.placedAt = datetime(row.placed_at)
} IN TRANSACTIONS OF 1000 ROWS;
```

Example importing `Product` nodes:

```cypher
LOAD CSV WITH HEADERS FROM 'file:///products.csv' AS row
CALL {
    WITH row
    MERGE (p:Product {sku: row.sku})
    ON CREATE SET p.version = 0
    SET p.name = row.name,
        p.currentPriceMinor = toInteger(row.current_price_minor)
} IN TRANSACTIONS OF 1000 ROWS;
```

Example importing relationships after `Customer` and `PurchaseOrder` exist:

```cypher
LOAD CSV WITH HEADERS FROM 'file:///orders.csv' AS row
CALL {
    WITH row
    MATCH (c:Customer {customerId: row.customer_id})
    MATCH (o:PurchaseOrder {orderId: row.order_id})
    MERGE (c)-[:PLACED]->(o)
} IN TRANSACTIONS OF 1000 ROWS;
```

Example importing `CONTAINS` relationships with properties:

```cypher
LOAD CSV WITH HEADERS FROM 'file:///order_items.csv' AS row
CALL {
    WITH row
    MATCH (o:PurchaseOrder {orderId: row.order_id})
    MATCH (p:Product {sku: row.product_sku})
    MERGE (o)-[line:CONTAINS {lineNumber: row.line_number}]->(p)
        SET line.legacyOrderItemId = toInteger(row.order_item_id),
        line.quantity = toInteger(row.quantity),
        line.unitPriceMinor = toInteger(row.unit_price_minor),
        line.currencyCode = row.currency_code
} IN TRANSACTIONS OF 1000 ROWS;
```

In the last example, `lineNumber` distinguishes lines for the same product within an order. Confirm this business key is unique per order; otherwise choose a different key or use an `OrderLine` node.

The example nodes have `@Version`, so direct Cypher imports must initialize `version` when creating nodes. `ON CREATE SET` prevents resetting `version` back to `0` on migration reruns after the application has already updated entities. Only rerun backfills during locked windows or in explicit coordination with active writers. `row.line_number` must be non-null and stable; if null or duplicated within the same order, `MERGE` may fail to create the expected relationships.

`LOAD CSV` requires files to reside in Neo4j's permitted import directory or use a properly configured URL source. `CALL { ... } IN TRANSACTIONS` executes batched transactions and must run in a context supporting transactional subqueries; do not run it by default inside an already-open client transaction. For large data sources, consider an ETL tool or batch application rather than a single statement.

## 18. Migrations Must Be Idempotent and Reconcilable

A migration job may be rerun after a timeout or restart. Use business keys and `MERGE` to recreate nodes without duplicating data. For relationships, `MERGE` must use keys that uniquely identify a single business link; do not use all mutable properties in the identifying pattern.

Checks to include:

| Check | Goal |
|---|---|
| Source/target node counts | Detect missing or duplicate entities |
| Relationship counts by type | Detect missing associations |
| Orphan FKs | Find rows referencing non-existent endpoints |
| Duplicate business keys | Ensure `MERGE` does not match multiple nodes |
| Relationship properties | Verify quantities, historical prices, timestamps |
| Null/type conversions | Detect improperly converted values |
| Query result sampling | Compare business query results between JPA and graph |
| Migration rerun | Confirm job idempotency |

Do not compare only total node and relationship counts. Two graphs with identical counts can still connect the wrong endpoints or lose properties. Reconcile by business key and sample by use case.

## 19. Dual Read, Dual Write, and Cutover

For live systems, a period of running the relational database and Neo4j in parallel may be needed. Clearly define the primary source of truth during each stage.

A common roadmap:

```text
JPA database is the source of truth
        |
        v
Backfill existing data to Neo4j
        |
        v
Emit change events / outbox for incoming changes
        |
        v
Reconcile counts and query results
        |
        v
Shadow read: compare results without serving graph data to users
        |
        v
Shift read traffic use case by use case
        |
        v
Transfer write ownership per the cutover plan
```

Do not write synchronously to two databases with two independent commands and assume both will always commit together. If the JPA transaction commits while the Neo4j write fails, the two sources will drift. Use a transactional outbox/CDC to emit retryable change events, idempotent consumers, and periodic reconciliation.

Before cutover, align on:

- Which source is the source of truth?
- Which events must be emitted when a row changes?
- How do you guarantee events are not lost when a relational transaction rolls back/commits?
- Are consumers idempotent?
- From which checkpoint can events be replayed?
- Which queries will shadow reads compare?
- When rolling back cutover, how will data written in Neo4j be handled?

## 20. Keeping Source Data for Traceability and Sync

During the transition phase, keep source IDs or source keys on nodes for reconciliation. For example, `legacyCustomerId` can be stored alongside `customerId` if links to the relational system are needed during dual-run periods.

You do not necessarily need to keep all technical columns from the old schema forever. After cutover and once the sync window ends, migration-only properties can be removed in a separate migration. However, retain traceability if audit, replay, or historical reconciliation requirements remain.

If source IDs are not unique across tenants or tables, store an explicit namespace such as `sourceSystem`, `sourceTable`, or a composite key. Do not use Neo4j internal IDs as sync keys with the source system; internal IDs can change and are not stable business identifiers.

## 21. Performance: Graph Traversal Is Not Automatically Faster Than JOINs

Neo4j excels when queries traverse multiple connections and those connections are central to the domain. However, a graph model performs poorly if the design creates excessive unnecessary nodes/relationships or if traversal queries are unbounded.

Principles:

1. Create indexes/unique constraints on traversal starting points such as `customerId`, `orderId`, `sku`.
2. Use semantically clear relationship types and appropriate directions.
3. Avoid unbounded-depth traversals in public endpoints.
4. Return only necessary properties using DTOs/projections.
5. Use `PROFILE` to inspect row counts, DB hits, and operators.
6. Do not hydrate an entire graph when a screen only needs a few fields.
7. Check degree distribution; a node with millions of relationships can become a hotspot.
8. Add pagination/limits to list and recommendation queries.

Do not translate a multi-JOIN SQL query into a long graph pattern without checking the workload. Evaluate the graph design against business questions, cardinality, degree distribution, and actual execution plans.

## 22. Parts of JPA Without a One-to-One Mapping

Some ORM concepts must be redesigned:

| JPA Concept | What to Consider When Migrating to SDN |
|---|---|
| `@ManyToOne` / `@OneToMany` | Relationship type, direction, and application-enforced cardinality rules |
| `@ManyToMany` | Direct relationship vs. relationship properties/intermediate node |
| `@JoinTable` | What the graph relation means; whether join table attributes belong on an edge or node |
| `FetchType.LAZY` | Which query/read model loads the graph; do not assume lazy proxies like Hibernate |
| `CascadeType` / `orphanRemoval` | Aggregate boundaries and semantics when SDN syncs relationships |
| `@Embedded` / `@Embeddable` | Flat properties, `@CompositeProperty` to flatten a map, or a separate node; Neo4j does not store nested maps as property values |
| `@Inheritance` | Label hierarchy, multiple labels on a node, or separate node models |
| `@Version` | Optimistic locking for nodes when concurrent transactions update them |
| `@EntityGraph` | Graph queries or projections expressing the exact subset of data to read |
| `@Formula` / native SQL | Cypher expressions, projections, or service-level calculations |

Do not try to preserve every Hibernate semantic if it no longer fits. Rewrite command/query contracts around the graph and new transaction model.

## 23. Common Mistakes When Migrating from JPA

| Mistake | Consequence | How to Handle It |
|---|---|---|
| Turning every table into a node without examining use cases | The graph is merely a relational schema in disguise | Design from business questions and traversal paths |
| Turning every FK into a relationship with a technical name | Hard-to-read queries lacking semantics | Name relationship types with domain verbs |
| Turning every join table into a relationship | Loses lifecycle or identity of the join entity | Choose relationship properties or an intermediate node |
| Placing historical prices on `Product` | Past orders change with the current price | Store prices on the order's relationship/line item |
| Assuming Neo4j auto-enforces one-to-one | Graph can contain multiple rule-violating relationships | Validate in commands and check graph consistency |
| Creating bidirectional relationships for the same event | Two edges can drift out of sync on updates | Use one directed edge and match bidirectionally when needed |
| Hydrating a partial domain entity and calling `save` | Unloaded relationships may be deleted | Use DTOs, full aggregates, or `saveAs` projections |
| Using `Set` and losing multiple lines for the same product | Order line details get collapsed | Use keyed relationship properties or an `OrderLine` node |
| Using Neo4j internal IDs as source keys | Unstable synchronization | Keep business IDs/source IDs and unique constraints |
| Dual write without an outbox | Databases drift when one write fails | Use outbox/CDC, retries, and reconciliation |
| Allowing unbounded traversals | Queries expand excessively | Bound depth, endpoints, and results |

## 24. Use-Case-Driven Migration Process

1. List business questions and critical queries in the JPA application.
2. Identify tables, foreign keys, and join entities involved in each query.
3. Choose nodes for entities with independent identity/lifecycle.
4. Choose relationship types from domain verbs, and define direction and cardinality.
5. Decide whether join table data becomes relationship properties or an intermediate node.
6. Choose business IDs and create unique constraints before importing.
7. Write Cypher for critical queries before finalizing entity mappings.
8. Create SDN entities with `@Node`, `@Relationship`, `@RelationshipProperties`, and `@TargetNode`.
9. Separate read DTOs/projections from write aggregates.
10. Import nodes first, relationships second; use `MERGE` and batched transactions.
11. Reconcile endpoints, relationship properties, and business query results.
12. Run shadow reads, cut over use case by use case, and keep a rollback plan ready.

## 25. Self-Check

1. Why is migrating from JPA to SDN not just swapping annotations?
2. What does a foreign key usually become in a graph model, and when should it not become a relationship?
3. When does a join table fit relationship properties, and when should it become an intermediate node?
4. Why should a line item's `unitPriceMinor` live on the relationship rather than the `Product` node?
5. What principle guides choosing relationship direction?
6. Does Neo4j automatically enforce one-to-one or one-to-many cardinality?
7. Why shouldn't you create two opposing edges for the same event?
8. What do `@RelationshipProperties` and `@TargetNode` represent?
9. Why are business IDs and unique constraints important when importing data?
10. Why shouldn't a custom query returning a partial entity be passed directly to `save`?
11. How do aggregate boundaries differ from Hibernate lazy loading?
12. How do you verify a migration did not connect the wrong endpoints even when total node/relationship counts match?
13. Why does dual write require an outbox or CDC?
14. When might a graph traversal not be faster than a JOIN?

## References

- [Spring Data Neo4j — Object Mapping](https://docs.spring.io/spring-data/neo4j/reference/object-mapping.html)
- [Spring Data Neo4j — Mapping Relationships](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html)
- [Spring Data Neo4j — Projections](https://docs.spring.io/spring-data/neo4j/reference/projections/sdn-projections.html)
- [Spring Data Neo4j — FAQ: Custom Queries and Partial Mapping](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Neo4j — Graph Data Modeling Guidelines](https://neo4j.com/docs/getting-started/data-modeling/guide-data-modeling/)
- [Neo4j — Data Modeling: Relational to Graph](https://neo4j.com/docs/getting-started/data-modeling/tutorial-data-modeling/)
- [Neo4j Cypher Manual — MERGE](https://neo4j.com/docs/cypher-manual/current/clauses/merge/)
- [Neo4j Cypher Manual — LOAD CSV](https://neo4j.com/docs/cypher-manual/current/clauses/load-csv/)
