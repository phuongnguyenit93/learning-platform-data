# When Do You Need `@RelationshipProperties`?

In Neo4j, a relationship not only connects two nodes, it can also carry properties that describe the link itself. For example, an employee belongs to a team with the `LEAD` role, an actor participates in a movie in a specific role, or an order contains a product with a quantity and unit price at the time of purchase. This data depends on each individual link, rather than being a fixed attribute of a single endpoint node alone.

When an application uses Spring Data Neo4j (SDN), `@RelationshipProperties` maps a relationship that carries its own data into a Java class. This class contains the relationship's properties and a `@TargetNode` field pointing to the node at the other end. This annotation is useful when you need to access, create, or update data on the link alongside the entity.

Not every relationship needs its own class. If a relationship only represents a connection between two nodes and has no properties, mapping directly to the target entity is usually simpler. If the link's data grows into a business concept with its own identity, lifecycle, and additional relationships, consider modeling it as an intermediate node.

## 1. Start with the Question: Who Owns the Data?

Suppose a sales system has two nodes: `Order` and `Product`. A product can appear in multiple orders; each order can contain multiple products. The business questions include:

- Which orders contain this product?
- Within an order, what is the quantity of the product?
- What was the unit price at the time the order was placed?
- Was any discount applied to this order line?

`quantity`, `unitPrice`, and `discount` do not describe the `Product` itself, because the same product can be purchased in different quantities and at different prices across different orders. Nor do they describe the `Order` alone, because each product in the order can have different values. They describe that specific occurrence of the product in the order—that is, the relationship between `Order` and `Product`.

```cypher
(:Order)-[:CONTAINS {
    quantity: 2,
    unitPrice: 850000,
    discount: 50000
}]->(:Product)
```

In this example, `CONTAINS` is the relationship type, while `quantity`, `unitPrice`, and `discount` are relationship properties.

A practical rule of thumb for deciding where data belongs:

| Question | Appropriate Place |
| --- | --- |
| What is the product's current list price? | Property of the `Product` node |
| What was the agreed product price in this order? | Property of the `CONTAINS` relationship |
| What are the customer's name and email? | Property of the `Customer` node |
| What role does the customer hold in this team? | Property of the `MEMBER_OF` relationship |
| What is the status of the order? | Property of the `Order` node |

If data varies per node pair or per individual connection, check whether it is a relationship property before placing it on either endpoint node.

## 2. When a Relationship Has No Properties: Direct Mapping

For simple links that carry no data of their own, SDN can map the relationship directly to the target entity. For example, a person may manage a team, and the relationship only needs to express the connection:

```cypher
(:Person)-[:MANAGES]->(:Team)
```

The Java entity can be declared as:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Person")
public class Person {

    @Id
    private String personId;

    @Relationship(type = "MANAGES")
    private Team team;
}
```

Here, the `team` field receives the `Team` node at the other end. There is no need to create an extra class just to represent the relationship if it has no properties or behavior that needs separate management.

A relationship can be mapped as a single node, a collection, or another collection type depending on business cardinality. Choose the type that matches the actual data and how the application consumes the result.

## 3. When a Relationship Has Its Own Data: Use `@RelationshipProperties`

When a relationship has one or more properties that need to be read/written alongside the entity, SDN allows declaring a Java class with `@RelationshipProperties`. This class requires a `@TargetNode` field to identify the node at the other end. The remaining fields represent the properties of the relationship.

For example, a team member has a specific role and join date:

```cypher
(:Person)-[:MEMBER_OF {
    role: "LEAD",
    joinedAt: date("2025-03-01"),
    active: true
}]->(:Team)
```

The relationship properties class:

```java
import java.time.LocalDate;

import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class TeamMembership {

    private String role;

    private LocalDate joinedAt;

    private boolean active;

    @TargetNode
    private Team team;
}
```

The source entity declares the relationship using the newly created class:

```java
import java.util.Set;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Person")
public class Person {

    @Id
    private String personId;

    private String name;

    @Relationship(type = "MEMBER_OF")
    private Set<TeamMembership> memberships;
}
```

`TeamMembership` is not a node entity. It is the Java model for the `MEMBER_OF` relationship. The `team` field is annotated with `@TargetNode` so SDN knows the target node; `role`, `joinedAt`, and `active` are mapped to properties on the relationship.

When iterating through `person.getMemberships()`, the application can retrieve both the team information and the details of that team membership. This keeps link data in its proper place instead of mixing it into the `Person` or `Team` node.

## 4. Practical Example: Line Items in an Order

Another classic example is the `CONTAINS` relationship between `Order` and `Product`. Each line item can store the quantity, unit price at the time of purchase, and discount amount:

```java
import java.math.BigDecimal;

import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class OrderLine {

    private int quantity;

    private BigDecimal unitPrice;

    private BigDecimal discount;

    @TargetNode
    private Product product;
}
```

The `Order` node holds the list of line items:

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
    private List<OrderLine> lines;
}
```

When saving `PurchaseOrder` through a repository or `Neo4jTemplate`, SDN uses relationship metadata to persist the links and corresponding properties within the managed aggregate boundary. Mapping and transaction boundaries must be configured appropriately for how the application mutates the graph; do not assume a single entity save operation will automatically manage every node outside that aggregate.

Cypher query to create an order line:

```cypher
MATCH (o:Order {orderNumber: $orderNumber})
MATCH (p:Product {sku: $sku})
CREATE (o)-[:CONTAINS {
    quantity: $quantity,
    unitPrice: $unitPrice,
    discount: $discount
}]->(p)
```

Cypher query to read data on the relationship:

```cypher
MATCH (o:Order {orderNumber: $orderNumber})
      -[line:CONTAINS]->(p:Product)
RETURN p.sku AS sku,
       p.name AS productName,
       line.quantity AS quantity,
       line.unitPrice AS unitPrice,
       line.discount AS discount
```

The order total can be calculated from the properties on each relationship:

```cypher
MATCH (o:Order {orderNumber: $orderNumber})
      -[line:CONTAINS]->(:Product)
RETURN sum(line.quantity * line.unitPrice - coalesce(line.discount, 0))
       AS total
```

This example shows that relationship properties are useful not only for Java mapping, but also for filtering, sorting, and computing directly in Cypher.

## 5. Distinguishing Relationship Properties from Intermediate Nodes

Just because a relationship has multiple properties does not automatically mean it should be converted into a node. You need to evaluate whether the link has truly become an independent business entity.

| Criterion | `@RelationshipProperties` | Intermediate Node |
| --- | --- | --- |
| Meaning | Data describing a single link between two nodes | A business concept with its own identity |
| Identity | No separate business ID needed in most cases | Usually requires an ID or business key |
| Lifecycle | Depends on the link and the two endpoint nodes | Can exist, change, or be referenced independently |
| Further Relationships | Primarily connects the two endpoint nodes | Can connect to many other node types |
| Examples | Member role, quantity in an order line | Membership contract, delivery note, assignment record |

For example, if `MEMBER_OF` only needs `role`, `joinedAt`, and `active`, relationship properties are sufficient. However, if each team membership has a record code, an approval workflow, a change history, an approver, and multiple attached documents, `Membership` can be a separate node:

```cypher
(:Person)-[:HAS_MEMBERSHIP]->(:Membership)
(:Membership)-[:IN_TEAM]->(:Team)
(:Membership)-[:APPROVED_BY]->(:Person)
```

In that case, `Membership` can be queried, updated, and linked independently. The intermediate node model helps express the lifecycle and extended relationships of the membership itself.

Do not turn a relationship into a node just to hold a few simple fields. Each intermediate node adds an extra traversal step and another entity type to manage. Conversely, if a link has its own identity, lifecycle, or relationships, keeping everything in relationship properties will make the model hard to evolve.

## 6. Relationship Properties Can Appear Multiple Times Between the Same Two Nodes

Neo4j allows multiple relationships of the same type between the same pair of nodes. This is useful when links represent distinct events—for example, a person participating in multiple projects across different phases, or the same product appearing on multiple line items of an order.

```cypher
MATCH (p:Person {personId: $personId})
MATCH (t:Team {teamId: $teamId})
CREATE (p)-[:MEMBER_OF {
    role: "MEMBER",
    joinedAt: date("2024-01-01"),
    leftAt: date("2024-12-31")
}]->(t)
CREATE (p)-[:MEMBER_OF {
    role: "LEAD",
    joinedAt: date("2025-02-01"),
    leftAt: null
}]->(t)
```

If you need to store multi-phase history, relationship properties can contain `joinedAt`, `leftAt`, or `role` for each link. When mapping into Java, choose a collection that can represent multiple relationships, such as `Set<TeamMembership>` or `List<TeamMembership>`.

Define the business rule for whether two duplicate links are allowed. Neo4j does not automatically enforce uniqueness on relationships simply because they share the same type and endpoint nodes. If only one active membership is allowed, the application must check and enforce that rule within a transaction or through appropriate data design.

## 7. Notes When Mapping with SDN

**`@TargetNode` is mandatory for a relationship properties class.** This field points to the node at the other end of the relationship from the perspective of the entity declaring the collection. Do not put `@Node` on a relationship properties class as if it were an independent node entity.

**Place `@Relationship` on the source entity's field.** The type must match the relationship type in Neo4j; the direction must match the stored direction. The default direction is `OUTGOING`, so explicitly declare `INCOMING` if the field is placed on the target side.

**Properties in a relationship properties class must be data belonging to the link.** Fields such as `role`, `quantity`, `joinedAt`, or `unitPrice` are appropriate examples. The target node's name, description, or status should reside in its corresponding node entity.

**Choose compatible Java types.** Use `BigDecimal` for monetary values in the Java domain when decimal precision is needed; use `LocalDate` for dates without a time component. Verify converters and the actual property types in Neo4j.

**Do not confuse a relationship ID with a business ID.** If `@RelationshipId` is used in your project's SDN version, it is a technical identifier managed by Neo4j for relationship mapping. It does not replace a business code such as `membershipNumber` or `orderLineCode`. If the link needs an independent business key, consider an intermediate node model.

**Pay attention to updating and deleting links.** When saving an aggregate with a relationship collection, SDN reconciles the entity state with the managed links. Read the documentation for the SDN version in use and test adding, updating, and removing relationships to ensure data changes as expected. If multiple applications write to the same graph, clearly define ownership of relationships to avoid overwriting changes from another system.

## 8. Inspecting and Querying Relationship Properties

Before mapping, you can inspect existing relationships and properties:

```cypher
MATCH (source)-[r:MEMBER_OF]->(target)
RETURN source.personId AS personId,
       target.teamId AS teamId,
       properties(r) AS membership
LIMIT 20
```

This query helps confirm the type, direction, and property names. If the relationship stores `joined_at` while the Java field is `joinedAt`, declare an alias mapping using `@Property("joined_at")` on the corresponding field in the relationship properties class if the schema requires a different name.

Example of filtering members with the lead role:

```cypher
MATCH (p:Person)-[membership:MEMBER_OF]->(t:Team)
WHERE membership.role = "LEAD"
RETURN p.name AS personName,
       t.name AS teamName,
       membership.joinedAt AS joinedAt
ORDER BY joinedAt DESC
```

For queries needing custom results, `Neo4jClient` can be used to map records to DTOs. When you need an entity graph, return nodes and relationships with the proper structure rather than returning only scalars and expecting SDN to construct full objects.

## 9. Common Pitfalls

| Symptom | Possible Cause | How to Handle |
| --- | --- | --- |
| Unable to read relationship properties | Mapped directly to the target entity | Use `@RelationshipProperties` and `@TargetNode` |
| Relationship collection is always empty | Wrong type or direction | Check the Cypher pattern `(source)-[r:TYPE]->(target)` |
| Properties appear on the wrong node | Link-dependent data placed on an endpoint entity | Move it to a relationship properties class |
| Only one link is read when multiple exist | Using a single field instead of a collection or incorrect cardinality model | Choose `Set`/`List` according to business requirements |
| Unable to manage complex link history | The relationship is carrying the lifecycle of an independent entity | Create an intermediate node with an identity |
| Modifying the collection loses updates from another system | Multiple applications manage the relationship without agreed write ownership | Define aggregate ownership and an update process |
| Date/monetary values have the wrong type | Incompatible Java and Neo4j types or unconfigured converter | Choose an appropriate domain type and converter |

## 10. Decision Process

When designing a link, follow these steps:

1. Identify the two endpoint nodes and the meaning of the relationship between them.
2. Check whether the link carries its own data.
3. If there are no properties, map directly to the target entity with `@Relationship`.
4. If there are link-dependent properties, create a `@RelationshipProperties` class and mark the target node with `@TargetNode`.
5. If the link has a business ID, lifecycle, or multiple own relationships, consider converting it into an intermediate node.
6. Define cardinality, direction, whether multiple relationships of the same type are allowed, and update/delete rules.
7. Verify the mapping with Cypher queries and read/write operations inside appropriate transactions.

## Conclusion

Use `@RelationshipProperties` when a relationship needs to carry its own business-meaningful data, such as a role, join timestamp, quantity, or unit price for a single link. This class describes the relationship's properties and uses `@TargetNode` to reference the node at the other end. If the link has no data of its own, direct mapping with `@Relationship` is simpler; if the link becomes an entity with an independent identity and lifecycle, use an intermediate node. Deciding the right place for data keeps the graph clear and makes SDN entities easy to read, write, and query.
