# Choosing Mapping Direction by Use Case Instead of Mirroring Every Relationship

## Lesson objectives

A Neo4j graph can contain many relationship types between nodes. However, a single screen or business operation typically only needs to traverse a small slice of the graph. When using Spring Data Neo4j (SDN), adding every relationship to every entity can bloat the object graph, slow down queries, and make updates hard to control.

This lesson explains how to choose which relationships to map based on the use case, determine direction from the perspective of the entity being mapped, and choose among entity mapping, relationship properties, or projection-returning queries. The goal is to build a graph data layer aligned with how the application reads and writes data while preserving the meaning of the Neo4j model.

## 1. The graph model and the object graph serve different purposes

Suppose a sales system has the following graph:

```mermaid
graph LR
    C[Customer] -->|PLACED| O1[Order]
    C -->|PLACED| O2[Order]
    O1 -->|CONTAINS| P1[Product]
    O2 -->|CONTAINS| P2[Product]
    C -->|FOLLOWS| C2[Customer]
    C -->|MEMBER_OF| G[Group]
```

The graph can represent all of the links above. Yet each use case has a different scope:

- The customer profile page needs customer details and possibly a list of recent orders.
- The order detail page needs the order, the products in the order, and possibly the customer's name.
- A revenue report only needs a few order properties, without loading full customer or product entities.
- A community page needs the groups a customer belongs to, without traversing orders.

Entity mapping describes how SDN maps nodes and the relationships the application wants to access via entities. It is not a mandatory mirror of the entire graph. If you add every relationship to every entity just because it exists in Neo4j, the application creates a larger object graph than it actually needs.

A useful principle is: **map the path the use case genuinely needs, and use dedicated queries for the remaining perspectives**. A relationship still exists and can be queried with Cypher even if the current entity does not declare a corresponding field.

## 2. Choosing relationship direction from the entity's perspective

Relationships in Neo4j are directed from a start node to an end node. In SDN, the `direction` attribute on `@Relationship` describes the direction from the perspective of the entity holding the relationship field:

- `Direction.OUTGOING`: the relationship goes from the current node to the target node.
- `Direction.INCOMING`: the relationship comes from another source node into the current node.

For example, the graph has the edge:

```cypher
(:Customer)-[:PLACED]->(:Order)
```

If the root entity is `Customer`, the order list field is an outgoing relationship. If the root entity is `Order`, the customer field is an incoming relationship. The direction in the graph does not change; only the mapping perspective changes.

### Use case: fetching orders from a customer

When business workflows typically start from a customer and inspect their orders, you can map along the outgoing direction:

```java
@Node("Customer")
public class Customer {

    @Id
    private String id;

    private String name;

    @Relationship(type = "PLACED", direction = Direction.OUTGOING)
    private Set<Order> orders = new LinkedHashSet<>();

    // Constructors, getters, and setters omitted.
}

@Node("Order")
public class Order {

    @Id
    private String id;

    private String number;

    private BigDecimal total;

    private LocalDateTime createdAt;

    // Constructors, getters, and setters omitted.
}
```

The `orders` field represents the `Order` nodes created by the current customer. Use `Set` if the link collection should deduplicate elements by entity equality rules; use `List` when ordering or preserving duplicates matters. Result ordering should still be specified explicitly in the query if the business requires sorting.

### Use case: starting from an order

If the application primarily opens the order detail page and needs to know which customer placed that order, you can choose the `Order` entity as the mapping starting point:

```java
@Node("Order")
public class Order {

    @Id
    private String id;

    private String number;

    @Relationship(type = "PLACED", direction = Direction.INCOMING)
    private Customer customer;

    // Other properties and methods omitted.
}
```

With this declaration, SDN finds the `Customer` node that has a `PLACED` relationship pointing into the current `Order`. The example above is a modeling choice from the order's perspective. There is no need to declare a reciprocal relationship field on `Customer` just to duplicate the same link if the use case does not need it.

If an application has multiple business flows needing both perspectives, consider keeping one consistent entity model and using custom queries for the other perspective. Map bidirectionally only when the object model truly requires navigation from both sides and the team has saving, loading, and serialization of the object graph under control.

## 3. When should a relationship be mapped as an entity property?

Declare `@Relationship` when the entity needs to navigate across that link in frequent read or write operations. Do not add a relationship field simply because the corresponding edge exists in the graph.

| Use case need | Appropriate representation |
|---|---|
| Reading a customer and their list of orders | `@Relationship` field on `Customer` |
| Opening an order and finding the customer who placed it | Incoming `PLACED` relationship on `Order`, if this is a frequent path |
| Fetching only order ID, order number, and total for a report table | Cypher with a projection or DTO |
| Filtering orders by status or time without needing the full object graph | Dedicated Cypher query returning the needed fields |
| Storing member role or join timestamp on the link itself | `@RelationshipProperties` |
| Rarely used relationship appearing only in one specialized query | Does not necessarily need to be in the entity mapping |

A `@Relationship` field may require SDN to load additional nodes and relationships according to the mapping structure. If an entity contains other entities that also have many relationship fields, the object graph scope can expand across many hops. Consider link counts, depth, and how many nodes might be loaded when designing.

### Relationships with their own properties

If data describes the link itself—for example, a customer's role in a group—use a relationship properties class. The `role` value can differ per group, so it does not belong as a shared property on `Customer`:

```java
@Node("Customer")
public class Customer {

    @Id
    private String id;

    @Relationship(type = "MEMBER_OF", direction = Direction.OUTGOING)
    private Set<Membership> memberships = new LinkedHashSet<>();

    // Constructors, getters, and setters omitted.
}

@Node("Group")
public class Group {

    @Id
    private String id;

    private String name;

    // Constructors, getters, and setters omitted.
}

@RelationshipProperties
public class Membership {

    @RelationshipId
    private Long relationshipId;

    private String role;

    private LocalDate joinedAt;

    @TargetNode
    private Group group;

    // Constructors, getters, and setters omitted.
}
```

In this example, `Membership` describes the `MEMBER_OF` relationship. `@TargetNode` marks the target node as `Group`; the `role` and `joinedAt` fields are properties of the relationship. `@RelationshipId` is an internal identifier managed by SDN, not a business membership code.

If the use case only needs the list of groups a customer belongs to and needs no properties on the link, a collection pointing directly to `Group` is simpler. Choose a relationship properties class when edge metadata is genuinely used in domain logic or queries.

## 4. Use projections when a use case only needs one data view

Entity mapping fits well when the application needs to work with domain objects and their links. List pages, reports, and read APIs typically only need a small subset of fields. In those cases, a Cypher query returning a projection avoids loading the entire object graph.

For example, a purchase history screen only needs the order ID, order number, and total amount:

```java
public interface OrderSummary {
    String getOrderId();
    String getOrderNumber();
    BigDecimal getTotal();
}
```

The repository can declare a dedicated query:

```java
public interface CustomerRepository
        extends Neo4jRepository<Customer, String> {

    @Query("MATCH (c:Customer)-[:PLACED]->(o:Order) " +
           "WHERE c.id = $customerId " +
           "RETURN o.id AS orderId, " +
           "o.number AS orderNumber, " +
           "o.total AS total " +
           "ORDER BY o.createdAt DESC")
    List<OrderSummary> findOrderSummaries(
            @Param("customerId") String customerId);
}
```

The query starts from `Customer`, follows `PLACED` to `Order`, and returns only the three fields the screen needs. Aliases in `RETURN` must match the projection's getters. If you need to cap the number of recent orders, add a limit parameter and a `LIMIT` clause suited to the application's pagination rules.

The key point is that the query can still traverse the `PLACED` relationship even if the `Customer` entity does not declare an `orders` field. Cypher describes paths in the graph; entity mapping describes the object graph SDN maps. The two mechanisms complement each other without having to be identical.

Projections are also helpful when querying from the opposite direction. For example, finding the customer who placed a specific order:

```cypher
MATCH (c:Customer)-[:PLACED]->(o:Order {id: $orderId})
RETURN c.id AS customerId, c.name AS customerName
```

This query does not require the `Order` entity to have a `customer` field. When a view serves a single endpoint or report, projections generally keep entities lean and make returned data explicit.

## 5. Choosing a model for write operations

When writing data, identify which entity is the aggregate root and which relationships fall within the business update scope. For example, an order creation flow might start from a customer, create an `Order` node, and connect them with a `PLACED` relationship. Steps that must succeed or fail together should sit inside one service-layer transaction:

```java
@Service
public class OrderService {

    private final CustomerRepository customerRepository;

    public OrderService(CustomerRepository customerRepository) {
        this.customerRepository = customerRepository;
    }

    @Transactional
    public void placeOrder(String customerId, Order order) {
        Customer customer = customerRepository.findById(customerId)
                .orElseThrow(() -> new IllegalArgumentException(
                        "Customer not found"));

        // Validate order data and business rules.
        // Attach order to the aggregate according to the chosen model.
        // customer.addOrder(order);
        // customerRepository.save(customer);
    }
}
```

This is a skeleton illustrating the transaction boundary; attaching and saving the relationship should be implemented according to your application's constructors, domain methods, and aggregate rules. Do not treat an entity object holding only partial properties or a partial relationship collection as an automatic patch. When calling `save`, understand the scope of relational data represented by the object graph and how your project's SDN version synchronizes those links.

For small updates like changing a role on a relationship, a parameterized Cypher statement can be clearer than loading and re-saving the entire aggregate:

```cypher
MATCH (c:Customer {id: $customerId})-[r:MEMBER_OF]->(g:Group {id: $groupId})
SET r.role = $role
RETURN c.id AS customerId, g.id AS groupId, r.role AS role
```

Place the statement in a repository or appropriate data access component, and call it from a transactional service if the workflow spans multiple operations requiring atomicity. Custom queries should return the exact data expected by the caller; do not assume a Cypher update automatically synchronizes every object already held in memory.

## 6. Avoiding oversized object graphs and circular references

Mapping relationships on both sides can create circular reference structures in Java. For example, `Customer` holds a list of `Order`s while each `Order` holds `Customer`. When serializing entities directly to JSON, this structure can cause recursion or unexpectedly large payloads.

Several principles help keep the model manageable:

- Pick one side as the primary navigation path for each aggregate or use case.
- Use projections or DTOs for APIs instead of directly returning entities with many relationships.
- Map only relationships that domain logic genuinely needs to access.
- Use filtered queries, limit results, and return only required fields.
- Avoid unbounded relationship collections on nodes that can accumulate very large numbers of links.
- Separate reporting queries from aggregate load-and-save operations when the two needs have different data scopes.

A graph can have many edges and traversal directions, but that does not mean every Java object must hold references to all neighboring nodes. Cypher queries let the application exploit the graph on demand without expanding entity mappings for every scenario.

## 7. Checking query efficiency

After selecting which relationships to map, inspect the queries SDN executes or your custom Cypher statements. Several points to examine:

1. **Starting point:** Does the query locate the source node using an indexed label and property?
2. **Traversal direction:** Does the relationship pattern follow the right business direction and type?
3. **Expansion scope:** Does the query traverse into branches the use case does not need?
4. **Result shape:** Does the application need an entity graph or just a few fields in a projection?
5. **Cardinality:** Can a collection grow unbounded, or does it need pagination, limits, or a separate query?
6. **Execution plan:** Use `EXPLAIN` to view the planned execution and `PROFILE` to measure operators, row counts, and actual data volume.

If an entity is used across many screens with different data needs, do not keep adding relationship fields to the entity by default until it becomes a giant object graph. Determine which use cases need domain entities, which need projections, and measure queries on representative data volumes.

## 8. Common design mistakes

| Practice | Problem | Adjustment |
|---|---|---|
| Mapping every relationship in the graph onto entities | Large object graph and unpredictable loading scope | Map only links needed by domain logic |
| Choosing `OUTGOING` or `INCOMING` based on Java field name | Direction does not match the edge direction in the graph | Identify source and target nodes before declaring |
| Declaring reciprocal relationships on every entity | Can create circular references and make save operations hard to control | Choose a primary navigation direction; use queries for other views |
| Using full entities for report tables | Loads unnecessary properties and relationships | Use `@Query` and projections |
| Putting relationship properties on a node | Data attached to the wrong scope, e.g., a member role limited to one value across all groups | Use `@RelationshipProperties` |
| Saving an object constructed with missing relationships as a patch | Risks leaving graph state different from the intended update | Load the proper aggregate or use a narrowly scoped Cypher update |
| Returning entities directly from APIs | Large payloads or circular reference errors | Switch to DTOs tailored to the endpoint |

## 9. Self-check

1. The graph has `(:Customer)-[:PLACED]->(:Order)`. If the root entity is `Customer` and you need the list of orders, which direction should you choose?
2. If the root entity is `Order` and you need to navigate to the customer who placed the order, how does the mapping direction change?
3. A report only needs the order ID and total amount. Is it necessary to load the `Customer` entity along with its relationships?
4. When a `MEMBER_OF` relationship has a `role` property, where should `role` be placed?
5. Why should you be careful when calling `save` on an entity constructed from partial data?
6. If Cypher can query an edge in either direction, does that force entities to declare the relationship on both sides?

Pick a specific endpoint in your application, write down the starting node, the relationships to traverse, and the fields to return. From there, decide whether the endpoint should use entity mapping or a projection. Compare both approaches with `EXPLAIN` or `PROFILE` on data sized close to a realistic environment.
