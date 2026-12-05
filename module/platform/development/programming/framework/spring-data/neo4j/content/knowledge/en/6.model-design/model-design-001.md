# From Business Questions to Nodes, Relationships, and Properties

Neo4j model design should start from the questions the application needs to answer, and only then decide which data becomes a node, which data becomes a relationship, and which data only needs to be stored as a property. This approach helps the graph accurately reflect the business domain, while creating natural paths for Cypher queries and entity mapping with Spring Data Neo4j (SDN).

In a graph data layer using SDN, nodes are typically mapped to `@Node` classes, relationships are described using `@Relationship` or `@RelationshipProperties` classes, and simple values are mapped as properties. Each choice affects how data is stored, how it is queried, transaction boundaries, and how easily the model can evolve later.

## 1. Start with business questions

Suppose you are building a sales system. Instead of starting with a list of tables or Java classes, write down the specific questions users and the business need answered:

- Which orders has a customer placed?
- Which products are in an order, and what is the quantity of each product?
- Which products are frequently bought together?
- What is the revenue per product over a given time period?
- Which customers have bought a product in the same category as product X?

These questions reveal the paths needed in the graph. For example, to answer the question about products in an order, the application needs to traverse from `Customer` through `Order` to `Product`. Quantity and unit price belong to a product's occurrence in a specific order, so they describe the link between `Order` and `Product`.

You should classify questions into three groups:

| Question group | What to look for in the model |
| --- | --- |
| Find an object by identifier or attribute | Node and properties used for identification and filtering |
| Find connections between objects | Relationship, type, and direction |
| Find information meaningful only within a connection | Relationship properties |

Prioritize queries that are important, frequent, and have clear performance requirements. A good model must represent the business domain, while also allowing key queries to traverse a reasonable number of hops without scanning unrelated data.

## 2. Decide what becomes a node

A business concept is usually a good fit for a node when it has its own identifier, has its own lifecycle or state, is referenced by many other objects, or needs to connect with multiple types of objects.

In the sales example:

- `Customer` has a customer ID, contact details, and its own activity history.
- `Order` has an order number, placement timestamp, status, and its own processing lifecycle.
- `Product` has an SKU, name, list price, and can appear in many orders.

These three concepts should be three node types. They have independent identities and can be queried or linked from many different contexts.

Conversely, not every noun in the requirements needs a node. A simple `phoneNumber` can be a property on `Customer` if it is just a contact value. A `quantity` is not an independent object; it is an attribute of a product line item in an order.

A helpful check is to ask these questions:

1. Does this concept need its own ID or need to be referenced from multiple places?
2. Does it have an independent state or lifecycle?
3. Does it participate in multiple types of relationships or multiple path queries?
4. When deleting or modifying it, do you need to handle it as a separate business object?

If most of the answers are yes, a node is likely the right choice. Otherwise, a property or relationship property is usually simpler. These are guiding principles, not rigid rules: the final decision should still be based on semantics and actual queries.

## 3. Use relationships to describe connections

A relationship represents a meaningful event or link between two nodes. For example:

```cypher
(:Customer)-[:PLACED]->(:Order)
(:Order)-[:CONTAINS]->(:Product)
```

`PLACED` expresses that a customer placed an order; `CONTAINS` expresses that an order contains a product. Relationships have a type and a direction. The direction should be consistent with how the business expresses it, so paths in Cypher are easy to read and less error-prone.

Neo4j stores directed relationships. When querying, Cypher can match along the specified direction or use an undirected pattern if the business only cares whether a connection exists. However, when designing the schema and SDN mapping, you should still pick one canonical direction. Do not create two opposite-direction relationships merely for the convenience of two query patterns; you can traverse the same relationship in reverse in Cypher.

Questions that help decide whether a separate relationship is needed:

- Do the two objects have a direct business association?
- Does that association have its own name and meaning, such as `PLACED`, `MANAGES`, or `BELONGS_TO`?
- Does the application need to traverse through that association to find related objects?
- Can the association carry its own data, such as a start time, role, quantity, or rating?

Name relationships after actions or business meanings, typically using uppercase with underscores such as `PLACED`, `REPORTS_TO`, and `CONTAINS`. Maintain the same convention across the entire graph so queries and Java code remain readable.

## 4. Use properties for descriptive data

A property is a value that describes a node or relationship. A property is appropriate when the value does not need an independent identity and does not need to be traversed as an object in the graph.

For example, a `Product` node can store `sku`, `name`, `brand`, `active`, and `listPrice`. An `Order` node can store `orderNumber`, `placedAt`, and `status`. This data describes the object itself.

```cypher
CREATE (p:Product {
    sku: "KB-204",
    name: "Mechanical Keyboard",
    brand: "KeyWorks",
    active: true
})
```

Avoid creating a node just to hold a simple value like `name`, `status`, or `createdAt` if that value has no independent lifecycle, identifier, or relationships. Creating too many tiny nodes forces queries to traverse many relationships without adding semantic value to the model.

However, a value can start as a property and later become a node when business requirements evolve. For example, `Category` may just be a string in the initial version, but once you need category hierarchies, dedicated descriptions, owners, and relationships between categories, it becomes a better fit as a node.

## 5. When does data belong to a relationship?

A key question is whether a piece of data describes a node or describes the relationship itself between two nodes. For orders, `quantity` and `unitPrice` are not fixed attributes of `Product`: the same product can have different quantities and selling prices across different orders. Therefore, they belong to the `CONTAINS` relationship between `Order` and `Product`.

```cypher
MATCH (o:Order {orderNumber: "SO-1008"})
MATCH (p:Product {sku: "KB-204"})
CREATE (o)-[:CONTAINS {
    quantity: 2,
    unitPrice: 850000
}]->(p)
```

In this example:

- `Order` and `Product` are nodes because each object has its own identifier and lifecycle.
- `CONTAINS` is a relationship because it describes a product appearing in an order.
- `quantity` and `unitPrice` are relationship properties because they depend on that specific occurrence.

If you place `quantity` on the `Product` node, the quantity for one order gets confused with a global product attribute. If you place `unitPrice` on the `Product` node, the price history at the time of ordering also loses its meaning. Modeling data in the right place prevents these semantic bugs.

### Mapping relationship properties in SDN

SDN supports `@RelationshipProperties` classes to map relationships with attributes. `@TargetNode` points to the node at the other end of the relationship; `@RelationshipId` can be used to store the Neo4j-managed relationship identifier.

```java
import java.math.BigDecimal;

import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class OrderItem {

    @RelationshipId
    private Long id;

    private int quantity;

    private BigDecimal unitPrice;

    @TargetNode
    private Product product;
}
```

The `PurchaseOrder` node declares a collection of relationship properties:

```java
import java.util.List;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Order")
public class PurchaseOrder {

    @Id
    private String orderNumber;

    private String status;

    @Relationship(type = "CONTAINS")
    private List<OrderItem> items;
}
```

`OrderItem` is not a node entity. It is a class describing the `CONTAINS` relationship, containing the target product, quantity, and unit price at order time. With this model, each entry in `items` corresponds to one relationship from the order to the product.

If an order line needs its own business identifier, needs to be referenced from multiple places, has its own processing state, or has multiple separate relationships, consider modeling it as an `OrderLine` node. Then the path can be `Order -[:HAS_LINE]-> OrderLine -[:FOR_PRODUCT]-> Product`. Do not create an intermediate node just to replace a simple relationship property.

## 6. Combining the parts into a graph model

From the decisions above, the sales model can be represented as follows:

```mermaid
flowchart LR
    C[Customer] -->|PLACED| O[Order]
    O -->|CONTAINS quantity, unitPrice| P[Product]
```

| Element | Kind | Typical data |
| --- | --- | --- |
| `Customer` | Node | `customerId`, `name`, `email` |
| `Order` | Node | `orderNumber`, `placedAt`, `status` |
| `Product` | Node | `sku`, `name`, `listPrice` |
| `PLACED` | Relationship | May include `channel` or `source` if they describe the order placement event |
| `CONTAINS` | Relationship | `quantity`, `unitPrice` |

Example query to find products in a customer's orders:

```cypher
MATCH (c:Customer {customerId: $customerId})
      -[:PLACED]->(o:Order)
      -[line:CONTAINS]->(p:Product)
RETURN o.orderNumber AS orderNumber,
       p.sku AS sku,
       p.name AS productName,
       line.quantity AS quantity,
       line.unitPrice AS unitPrice
ORDER BY orderNumber, sku
```

The query directly expresses the business question: start from the customer, follow the placed orders, and retrieve the product and line-item data. The `$customerId` parameter separates input data from the Cypher statement.

Example calculating revenue by SKU within a time range:

```cypher
MATCH (:Customer)-[:PLACED]->(o:Order)
      -[line:CONTAINS]->(p:Product)
WHERE o.placedAt >= $from AND o.placedAt < $to
RETURN p.sku AS sku,
       sum(line.quantity * line.unitPrice) AS revenue
ORDER BY revenue DESC
```

When a business question cannot be expressed as an understandable path, review the model: is an intermediate node missing, is a relationship missing, or is a property placed in the wrong location? Conversely, if a simple question requires too many hops just to fetch a few values, the model may be over-fragmented.

## 7. Choosing identifiers, constraints, and indexes

Nodes need a stable way to be identified. For business data, it is usually best to choose a business key such as `customerId`, `orderNumber`, or `sku`. Business keys make queries and system integrations easier to understand. Do not use a display name or email as an identifier if it can change or is not guaranteed to be unique.

In SDN, a business key can be marked with `@Id`:

```java
@Node("Customer")
public class Customer {

    @Id
    private String customerId;

    private String name;
}
```

Defining `@Id` on an entity does not replace a database constraint. Create a uniqueness constraint for the business key to prevent duplicate data when multiple write threads or multiple applications access Neo4j concurrently. Example using Neo4j 5 syntax:

```cypher
CREATE CONSTRAINT customer_id_unique IF NOT EXISTS
FOR (c:Customer)
REQUIRE c.customerId IS UNIQUE
```

Create indexes for properties frequently used to look up nodes or filter results, after examining actual queries. Avoid indexing every property; indexes increase storage and update overhead. For important queries, use `EXPLAIN` or `PROFILE` to inspect the execution plan and confirm that indexes are used as expected.

## 8. Checking cardinality and edge cases

Before finalizing the model, determine the valid connection multiplicities in the business domain:

- A customer can place many orders; does an order belong to one customer, or can it have multiple co-buyers?
- An order can contain many products; can a product appear in many orders?
- Can the same product appear multiple times in the same order as separate line items?
- Does an employee report to one manager or to multiple managers across different periods?

Neo4j does not enforce one-to-many or many-to-many relationships the way some relational databases do. The model and business layer must enforce the required cardinality rules. If the business requires a node to have only one relationship in a given context, enforce that in the service, transaction, or with schema-appropriate constraints.

Consider missing data, duplicate data, deleted nodes, expired relationships, and state changes as well. For example, if an employee transfers departments, does the business need to retain transfer history or only know the current department? If history is needed, a `WORKED_IN` relationship can carry `startDate` and `endDate`; if only the current state is needed, a single current relationship may suffice.

## 9. Mapping the model into Spring Data Neo4j

Once the graph model is clear, map it to SDN following these principles:

- Use `@Node` for node types and declare stable labels.
- Use `@Id` for the entity identifier; choose a business key or ID strategy that fits the system.
- Use `@Property` when the Neo4j property name differs from the Java field name.
- Use `@Relationship` to declare the type, direction, and required relationship attributes.
- Use `@RelationshipProperties` with `@TargetNode` when a relationship carries its own data.
- Use repositories for standard entity operations; use `Neo4jClient` or `@Query` when Cypher queries need to explicitly express business paths.

Example of a customer node and order-placement relationship:

```java
import java.util.Set;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Customer")
public class Customer {

    @Id
    private String customerId;

    private String name;

    @Relationship(type = "PLACED")
    private Set<PurchaseOrder> orders;
}
```

This is an entity-oriented view of the same graph model. When designing relationship collections, consider whether the number of links could grow large and how the application actually needs to read them. Avoid loading a huge relationship set if the API only needs a small subset; use custom queries or projections to fetch only the necessary data.

Operations that modify multiple nodes and relationships belonging to the same business action should be placed within an appropriate transaction boundary, typically in a Spring service. That way, if creating an order, linking the customer, and adding product line items fails partway through, the transaction can roll back all changes instead of leaving an incomplete graph.

## 10. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Creating a node for every attribute | Overly fragmented graph; queries must traverse many unnecessary hops | Keep simple descriptive values as properties |
| Placing relationship data on an endpoint node | Data is shared with wrong semantics, e.g., product list price confused with per-order price | Move link-dependent data to relationship properties |
| Using a string property to store a list of related IDs | Hard to traverse relationships, hard to enforce integrity, and hard to run path queries | Represent links with real relationships |
| Creating two opposite-direction relationships for the same event | Duplicate data that must be kept synchronized on both sides | Choose one canonical direction and query in the direction needed |
| No business key or uniqueness constraint | Duplicate nodes can be created during concurrent writes | Choose a stable identifier and create a constraint |
| Designing solely around the current Java class structure | Model struggles to answer new business questions | Validate the model against key queries and edge cases |
| Loading an entire large neighborhood for every operation | Wastes memory and time; API returns excess data | Use scoped queries or projections |

## 11. Practical workflow

When starting a new feature, you can follow this sequence:

1. Write down the business questions to answer, prioritizing frequent and critical ones.
2. Identify concepts with their own identity or lifecycle to create nodes.
3. Identify meaningful actions or links between nodes to create relationships and choose canonical directions.
4. Classify the remaining data: node property or relationship property.
5. Document cardinality, identifiers, constraints, and missing or duplicate data edge cases.
6. Write a few representative Cypher queries for the initial questions to test the paths.
7. Map nodes and relationships into SDN, then verify how repositories or custom queries return data.
8. Measure critical queries with near-production data; add indexes or refine the model based on evidence.

A graph model does not need to be perfect from day one. It needs to accurately reflect the current business domain, support key queries, and evolve in a controlled way as new requirements emerge. Let business questions guide the structure of nodes, relationships, and properties; then use Cypher and Spring Data Neo4j mapping to verify that model in the application.
