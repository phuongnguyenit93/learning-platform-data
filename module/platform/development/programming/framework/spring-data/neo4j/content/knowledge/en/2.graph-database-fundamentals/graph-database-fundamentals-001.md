# The Property Graph Model and Representing Connected Data

In Neo4j, data is organized into **nodes** and **relationships**. Each node and relationship can carry properties as key–value pairs. This organization is called a **property graph**. It fits business domains where much of the data's meaning lies in how entities are connected to one another—such as customers buying products, employees working in departments, or accounts transferring money to other accounts.

Spring Data Neo4j (SDN) maps that model to Java classes: a class annotated with **@Node** represents a node; a field annotated with **@Relationship** represents a connection; and a **@RelationshipProperties** class describes properties that live on the relationship itself. Understanding the graph model before writing entities helps you design clear data structures, avoid creating redundant nodes, and ensure Cypher queries follow the exact connection paths of the domain.

After this lesson, you will be able to:

- Distinguish between a node, label, property, relationship, relationship direction, and path in a property graph.
- Decide which data should be modeled as a node, a node property, or a relationship property.
- Read a graph model and relate it to entities and relationship mappings in Spring Data Neo4j.
- Write basic Cypher to create and traverse connected data while recognizing key considerations around identity and performance.

## 1. Why model data as a graph?

A sales management system might store customers, products, and orders. In a relational model, tables typically link to one another through foreign keys. When you need to find the products a customer has purchased, the query must join the customer, order, and order-detail tables.

In a graph model, entities are represented directly as nodes, and connections between them are represented as relationships. When querying, the application starts from a node and follows the relevant relationships. The link structure becomes part of the data itself, rather than foreign-key values that must be interpreted through multiple joins.

This is useful when business questions frequently center on paths: which products a customer has bought, what connections users share, which accounts may be involved in a transaction, or which devices belong to the same network. A graph does not automatically make every query faster; the benefit appears when the structure and query patterns genuinely exploit relationships among entities.

## 2. Components of a property graph

### Nodes and labels

A node represents an identifiable entity in the business domain—for example, a customer, product, employee, or city. A node can carry one or more **labels** to classify it. Labels usually use nouns naming the entity type, such as **Customer**, **Product**, or **City**.

Example:

~~~cypher
(:Customer {customerCode: 'C-100', name: 'An'})
~~~

The expression above describes a node with the **Customer** label and two properties, **customerCode** and **name**. Parentheses represent a node; the part after the label inside curly braces contains the properties.

Labels help queries narrow down the type of node to look up. A node can carry multiple labels if it belongs to multiple classifications at the same time. However, you should not create labels merely to replace an ordinary property—for example, there is no need to create a separate label for every order status if status is simply a mutable value.

### Properties

A property is data describing a node or a relationship. For instance, a customer has a code, name, and registration date; a product has a SKU, name, and list price. Neo4j supports property value types such as strings, numbers, booleans, date/time values, and lists of supported values.

Place each property where it reflects its true meaning. A customer's **name** belongs on the **Customer** node; **sku** belongs on the **Product** node; and the **quantity** of a customer's purchase of a product can belong on the relationship between the customer and the product if the model only needs to store aggregate information for that link.

A property is not an independent node. If a value needs its own identity, has its own lifecycle, or participates in multiple other relationships, consider modeling it as a node.

### Relationships, types, and direction

A relationship connects two nodes and always has a **type** describing the meaning of the connection, typically using a verb or verb phrase such as **PURCHASED**, **WORKS_IN**, or **FOLLOWS**. A relationship has a direction from a start node to an end (target) node. In Cypher, a directed relationship is written with an arrow:

~~~cypher
(customer:Customer)-[:PURCHASED]->(product:Product)
~~~

In this example, **Customer** is the start node, **Product** is the target node, and **PURCHASED** is the relationship type. Direction helps express business meaning consistently. When querying, the pattern **(a)-[:TYPE]->(b)** matches only in the direction from **a** to **b**; the pattern **(a)-[:TYPE]-(b)** can match in either direction.

A relationship can also carry properties. For example, **PURCHASED** can store **quantity** and **purchasedAt**. These properties describe the specific connection between the customer and the product, rather than fixed attributes of the customer or product alone.

### Paths

A path is a sequence of nodes connected by relationships. For example, going from a customer to an order and then to a product forms a path. Many graph queries are essentially searches for paths that satisfy conditions on labels, relationship types, direction, or length.

The simple model below represents a customer who purchased a product:

~~~mermaid
flowchart LR
    C["Customer<br/>customerCode: C-100<br/>name: An"]
    P["Product<br/>sku: KB-01<br/>name: Keyboard"]
    C -->|PURCHASED, quantity=2| P
~~~

A **Customer** node and a **Product** node can participate in many different relationships. A product does not need to be duplicated into multiple nodes just because many customers buy it. Each customer can connect to the same product node with its own relationship.

## 3. Choosing the right structure to represent connected data

When designing a property graph, start from the nouns and verbs in the domain. Nouns often suggest entities that can become nodes; verbs often suggest relationships. Then examine the lifecycle, identity, and attributes of each element.

**Use a node for an entity with its own identity.** Customers and products can be referenced from many places, have attributes that change independently, and usually have their own identifiers. Therefore, they are well suited to be nodes.

**Use a property for a value that describes an entity.** Product names, customer email addresses, or current statuses are usually properties if they do not need to be queried as independent entities.

**Use a relationship for a connection with business meaning.** **PURCHASED** expresses the relationship of a customer buying a product; **WORKS_IN** expresses an employee working in a department. A relationship should have a clear type that is easy to read in both queries and data diagrams.

**Use relationship properties for information belonging to the connection.** Purchase quantity, a user's rating for a movie, or the timestamp when one person started following another are examples of data attached to a relationship. Putting them on the source or target node distorts the meaning if the value varies per connection.

**Create a separate node when an event or connection has an independent lifecycle.** For example, **PURCHASED** with **quantity** may fit if the system only needs to represent an aggregate relationship between a customer and a product. However, if each purchase is a separate order with an order code, placement timestamp, payment, delivery, and multiple products, you should model **Order** as a node:

~~~cypher
(customer:Customer)-[:PLACED]->(order:Order)
(order)-[:CONTAINS {quantity: 2}]->(product:Product)
~~~

This way, each order has its own identity, can carry status, and links to multiple products. Event-based modeling helps avoid collapsing multiple distinct purchases into a single relationship.

**Choose relationship direction based on business meaning.** A relationship's direction does not necessarily dictate the only direction users are allowed to navigate. It is how the relationship is stored and interpreted. Cypher can traverse in the reverse direction when needed, but entity mapping in SDN should declare a clear direction so readers understand where the relationship originates.

Finally, define a stable identifier for each node type. If a customer code is unique and immutable, it can serve as the identifier. If no suitable business key exists, use an identifier generated in the data layer. For important business data, establish a uniqueness constraint so the database prevents duplicate node codes.

## 4. Mapping a property graph with Spring Data Neo4j

Spring Data Neo4j provides annotations to describe how Java classes correspond to the graph structure. An entity class typically represents a node; fields in the class hold properties or mapped relationships.

### Mapping a node with @Node

For example, **Customer** is a node with the **Customer** label. A generated identifier is used along with a business code:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

import java.util.ArrayList;
import java.util.List;

@Node("Customer")
public class Customer {

    @Id
    @GeneratedValue
    private Long id;

    private String customerCode;
    private String name;

    @Relationship(
        type = "PURCHASED",
        direction = Relationship.Direction.OUTGOING
    )
    private List<Purchase> purchases = new ArrayList<>();

    // Constructors and getters/setters omitted.
}
~~~

**@Node("Customer")** declares the node's primary label. **@Id** marks the identifier property that SDN uses to identify the entity; **@GeneratedValue** instructs SDN to generate a value for the **id** field. **customerCode** is still stored as a business code for lookups and integration with external systems, and can also be protected with a uniqueness constraint.

An internal identifier generated for mapping purposes should not be treated as a stable business code for exchanging with external systems. If you choose a business code as an application-assigned ID, configure version/optimistic locking appropriate for the version of SDN in use.

Simple properties such as **name** are mapped as node properties. The **purchases** field represents outgoing **PURCHASED** relationships from the customer node. Declaring the direction explicitly helps prevent misunderstandings when reading the model.

### Mapping the target node

A product is also an independent node:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Product")
public class Product {

    @Id
    @GeneratedValue
    private Long id;

    private String sku;
    private String name;

    // Constructors and getters/setters omitted.
}
~~~

A **Product** node can be connected to many customers. Each relationship represents a specific link, while shared product details are stored once on the product node.

### Mapping relationship properties

When a relationship has properties, SDN lets you describe it with a separate class annotated with **@RelationshipProperties**:

~~~java
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.TargetNode;

import java.time.LocalDate;

@RelationshipProperties
public class Purchase {

    @RelationshipId
    private Long id;

    @TargetNode
    private Product product;

    private int quantity;

    private LocalDate purchasedAt;

    // Constructors and getters/setters omitted.
}
~~~

**Purchase** is not a node. It is a class describing the **PURCHASED** relationship. **@RelationshipId** holds the internal identifier so SDN can recognize an existing relationship during updates; **@TargetNode** indicates the target node of the relationship; **quantity** and **purchasedAt** are properties stored on the relationship. In **Customer**, the **List<Purchase>** collection therefore holds relationship objects, each pointing to a **Product**.

If a relationship has no properties of its own, the relationship field can reference the target entity directly, such as **List<Product>**. When you need to attach data to the link, using a **@RelationshipProperties** class expresses the model more accurately.

SDN maps the graph structure into an object graph so the application can work with it in Java. Object graphs can contain cycles because nodes can connect back and forth along multiple paths. Therefore, declare only the relationship directions the application actually needs, and avoid unnecessary bidirectional models that make reading, updating, or serializing the object graph hard to control.

## 5. Representing and querying data with Cypher

Cypher is Neo4j's declarative query language. Its syntax visually represents nodes with parentheses, relationships with square brackets, and direction with arrows.

You can create or update the customer and product example using **MERGE**:

~~~cypher
MERGE (c:Customer {customerCode: 'C-100'})
SET c.name = 'An'

MERGE (p:Product {sku: 'KB-01'})
SET p.name = 'Keyboard'

MERGE (c)-[r:PURCHASED]->(p)
SET r.quantity = 2,
    r.purchasedAt = date('2026-11-01')
~~~

**MERGE** matches an existing pattern or creates it if it does not exist yet. In this example, it prevents recreating nodes with the same code or a relationship of the same type between those exact two nodes. However, this relationship **MERGE** pattern fits an aggregate one-customer–one-product relationship. If a customer can buy the same product across multiple different orders, model each order as its own node as shown earlier; otherwise, multiple events could be collapsed into the same relationship.

To find the products a customer has purchased:

~~~cypher
MATCH (c:Customer {customerCode: $customerCode})
      -[r:PURCHASED]->(p:Product)
RETURN p.sku AS sku,
       p.name AS productName,
       r.quantity AS quantity,
       r.purchasedAt AS purchasedAt
~~~

**$customerCode** is a query parameter. Using parameters enables statement reuse and avoids concatenating input data directly into Cypher strings. **MATCH** describes the graph pattern to find; **RETURN** selects the data to return.

In repositories, SDN supports both derived query methods from method names and custom Cypher queries using **@Query**. When returning a projection, the aliases in **RETURN** must match the property or getter names of the projection:

~~~java
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

import java.util.List;

public interface PurchaseSummary {
    String getSku();
    String getProductName();
    Integer getQuantity();
}

public interface CustomerRepository
        extends Neo4jRepository<Customer, Long> {

    @Query("""
        MATCH (c:Customer {customerCode: $customerCode})
              -[r:PURCHASED]->(p:Product)
        RETURN p.sku AS sku,
               p.name AS productName,
               r.quantity AS quantity
        """)
    List<PurchaseSummary> findPurchaseSummary(
        @Param("customerCode") String customerCode
    );
}
~~~

The example above illustrates a query returning concise read data through a projection. When a query returns entities instead of projections, design the **RETURN** clause to match SDN's mapping rules and ensure the result includes the nodes and relationships needed to construct the entity graph. Do not assume that returning just a node in Cypher will automatically load all of that node's relationships.

## 6. Data constraints and query performance

Property graphs are structurally flexible, yet applications still need clear data rules. For a unique customer code, you can create a uniqueness constraint:

~~~cypher
CREATE CONSTRAINT customer_code_unique IF NOT EXISTS
FOR (c:Customer)
REQUIRE c.customerCode IS UNIQUE
~~~

Similarly, you can create a constraint for **Product.sku**. Constraints let the database enforce uniqueness even when multiple threads or applications write data concurrently. Indexes on properties commonly used for lookups can also help Neo4j locate nodes more efficiently; choose indexes based on actual query predicates and the Neo4j version in use.

Some guidelines when writing queries:

- Start from labels and properties with strong selectivity, especially when looking up nodes by an identifier.
- Specify the relationship type and direction explicitly if the domain requires a particular direction.
- Bound path length and result count when traversing large connected networks.
- Return only the nodes or properties the application needs, rather than returning the entire graph.
- Use parameters for input data; use **EXPLAIN** to inspect the planned execution plan and **PROFILE** to measure execution steps when tuning queries.

In a Spring application, writes across multiple related nodes and relationships should be placed within an appropriate transaction boundary, typically at the service layer. Transactions ensure that changes belonging to the same business operation commit or roll back consistently; choosing the right nodes and relationships remains the responsibility of model design.

## 7. Common modeling mistakes

**Creating a node for every attribute.** If every name, color, or status becomes a node, the graph ends up with many elements that lack their own identity. Only create a node when the data needs to be referenced, managed, or connected independently.

**Placing link attributes on a node.** If **quantity** is stored on **Product**, the system cannot represent different quantities per customer or per order. Determine whether a property belongs to an entity or a relationship before mapping.

**Using a single relationship to represent multiple events.** A customer–product pair can have multiple purchases. If each purchase must be stored, queried, or updated separately, create an **Order** node or an appropriate event node.

**Inconsistent relationship types and directions.** Names like **PURCHASED**, **BOUGHT**, and **HAS_PURCHASE** may express the same meaning, yet make the model harder to read and queries inconsistent. Pick one naming convention and maintain it across the entire module.

**Relying on internal IDs as business codes.** Internal IDs serve storage and mapping purposes. For integration across systems, use a stable business code and enforce uniqueness on it.

**Declaring bidirectional relationships just because objects can cross-reference.** Relationships in Neo4j can already be traversed in either direction in Cypher. Declare both sides in the entity model only when the application needs object access in both directions and you have controlled the data-loading scope.

## 8. Self-check

1. In the expression **(:Customer)-[:PURCHASED {quantity: 2}]->(:Product)**, which parts are the nodes, the relationship type, and the relationship property?
2. If a customer can buy the same product across multiple orders and each order has its own payment status, why should you consider creating an **Order** node?
3. In SDN, which annotation marks a node entity, which describes a relationship with properties, and which indicates the target node of a relationship?
4. Why should you use a uniqueness constraint for **customerCode** instead of only checking for duplicate codes in Java?

**Hands-on exercise:** Design a graph for an online learning system consisting of **Student**, **Course**, and course enrollments. Identify the nodes, labels, properties, and relationship types. If each enrollment has an enrollment date, status, and final grade, explain whether to place those data items on the relationship or create an **Enrollment** node. Then write a Cypher pattern to find the courses a student has enrolled in and sketch the corresponding entities using **@Node** and **@Relationship**.

When you finish the model, read the diagram in both directions: from each node, outgoing relationships show which entity types it connects to; from each relationship, its type, direction, and properties show the exact business action being represented. If someone reading the diagram for the first time can understand the connections without guessing, the model provides a solid foundation for implementing with Spring Data Neo4j.
