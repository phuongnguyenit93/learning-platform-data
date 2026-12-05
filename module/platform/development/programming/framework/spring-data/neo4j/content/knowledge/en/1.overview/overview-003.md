# Concept Map: Node, Label, Relationship, Property, Entity, and Repository

Spring Data Neo4j (SDN) enables Java applications to work with the Neo4j graph database through Spring Data domain classes, annotations, and repositories. To use it properly, you need to distinguish between two conceptual layers: **the graph model stored by Neo4j** and **the object model used by the Java application**.

Neo4j stores data as nodes and relationships. Labels classify nodes; properties store values on nodes or relationships. In the application, SDN maps that structure into Java entities and provides repositories to read and write data. Repositories and entities are application-layer concepts; they are not physical components of the graph.

## 1. Big Picture

Consider a person participating in a project. The person and the project are two nodes; `WORKS_ON` is the relationship connecting them. Their role and start date can be stored as properties on the relationship.

```mermaid
flowchart LR
    P["Node: Person<br/>id, name, email"]
    R["Relationship: WORKS_ON<br/>role, since"]
    J["Node: Project<br/>id, name"]
    P --> R --> J
```

| Concept | Belongs To | Meaning | Typical Representation in SDN |
|---|---|---|---|
| Node | Neo4j | An entity or object in the graph | A Java class annotated with `@Node` |
| Label | Neo4j | A group or classification of nodes | Primary label declared via `@Node` |
| Relationship | Neo4j | A directed link between two nodes | A field annotated with `@Relationship` |
| Property | Neo4j | A key-value pair attached to a node or relationship | Java field; can be renamed with `@Property` |
| Entity | Spring Data / Java | A domain object mapped by SDN to graph data | Java class, usually annotated with `@Node` |
| Repository | Spring Data | A domain-oriented gateway for data operations | An interface extending `Neo4jRepository` |

## 2. Node: Objects Stored in the Graph

A **Node** is the fundamental unit of data in Neo4j. A node can represent a user, product, order, location, account, or any object that needs to be connected to other objects.

A node can contain:

- One or more labels to classify the node.
- Properties describing the node, such as `id`, `name`, `email`.
- Relationships connecting that node to other nodes.

In SDN, a Java class is annotated with `@Node` to declare that objects of that class are mapped to nodes. For example:

```java
@Node("Person")
public class Person {

    @Id
    private String id;

    private String name;

    private String email;
}
```

When SDN maps a `Person` object, the corresponding node has the primary label `Person`; the fields `id`, `name`, and `email` are mapped to properties according to mapping rules. The example above omits constructors, getters, and setters to focus on the data structure.

`@Id` identifies the identifier property that SDN uses to recognize the entity. If using a business code such as `person-1024`, the application must ensure that the code is unique. A corresponding unique constraint should be created in Neo4j to enforce uniqueness at the data layer:

```cypher
CREATE CONSTRAINT person_id IF NOT EXISTS
FOR (p:Person)
REQUIRE p.id IS UNIQUE;
```

SDN also supports identifier generation mechanisms. Regardless of which identifier type is used, distinguish Neo4j's internal identifier from business codes that the system exposes to APIs or external integrations. Stable business codes are usually better suited for long-term references across systems.

## 3. Label: Classifying Nodes

A **Label** is a tag attached to a node to indicate which group it belongs to, such as `Person`, `Project`, `Product`, or `Order`. Labels help Cypher queries identify which node types to search and help Neo4j apply indexes or constraints to a group of nodes.

In SDN, `@Node("Person")` declares the primary label for the `Person` class. If no label is specified, SDN can use the class name as the default label. A label is part of the node's structure, not a property; therefore `:Person` in Cypher is different from `{type: "Person"}`.

The following two representations are not equivalent:

```cypher
(:Person {name: "An"})
```

```cypher
(:Entity {type: "Person", name: "An"})
```

In the first example, `Person` is a label. In the second example, the node carries the label `Entity`, while `Person` is merely the value of the `type` property. Choosing between a label and a property depends on how the application classifies and queries data. If node groups have distinct structures and query rules, separate labels usually express the model more clearly.

A Neo4j node can carry multiple labels. When using multiple labels in an SDN model, declare or manage them according to the mapping mechanism appropriate for the SDN version in use; do not assume a regular property field automatically becomes a label.

## 4. Relationship: Describing Links Between Nodes

A **Relationship** is a link between two nodes. Each relationship has a type and a direction from a start node to an end node. For example:

```cypher
(person:Person)-[:WORKS_ON]->(project:Project)
```

Reading from left to right: a `Person` node has a `WORKS_ON` relationship pointing toward a `Project` node. Types are typically named after actions or domain meanings, such as `PLACED`, `CONTAINS`, `FOLLOWS`, or `MEMBER_OF`.

In an SDN entity, a field annotated with `@Relationship` declares a relationship in which the entity participates:

```java
@Node("Person")
public class Person {

    @Id
    private String id;

    @Relationship(type = "WORKS_ON", direction = Relationship.Direction.OUTGOING)
    private Set<Project> projects = new HashSet<>();
}
```

`direction` is interpreted relative to the node currently being mapped. `OUTGOING` means the relationship goes from the `Person` node to the target node; `INCOMING` means the relationship points into the `Person` node. If `direction` is omitted, SDN defaults to `OUTGOING`.

In the graph model, relationships are always directed. When you want to query in either direction in Cypher, you can write a pattern without specifying directionality:

```cypher
MATCH (a:Person)-[:KNOWS]-(b:Person)
RETURN a, b
```

The pattern above finds `KNOWS` links between two nodes regardless of stored direction. This does not turn the relationship in the database into an undirected link.

### Relationships with Properties

Not all information associated with a link belongs to the start node or the end node. For example, `role` and `since` describe a person's role and when they started participating in a project. This is information belonging to the `WORKS_ON` relationship itself.

Neo4j allows relationships to have properties. In SDN, this type of relationship can be represented using a class annotated with `@RelationshipProperties`. A `@TargetNode` field points to the relationship's target node:

```java
@RelationshipProperties
public class ProjectMembership {

    @RelationshipId
    private Long id;

    private String role;

    private LocalDate since;

    @TargetNode
    private Project project;
}
```

The source entity declares a collection of relationship properties objects:

```java
@Node("Person")
public class Person {

    @Id
    private String id;

    @Relationship(type = "WORKS_ON", direction = Relationship.Direction.OUTGOING)
    private Set<ProjectMembership> memberships = new HashSet<>();
}
```

Here, `ProjectMembership` represents the relationship along with its properties; `Project` is the target node. `@RelationshipId` is a relationship identifier managed by SDN to identify the link during mapping. This value should not be used as a public business code.

## 5. Property: Data Describing a Node or Relationship

A **Property** is a name-value pair attached to a node or relationship. For example, a `Person` node can have `name` and `email`; a `WORKS_ON` relationship can have `role` and `since`.

Properties have a data type and a value. Neo4j supports basic value types and lists of values; SDN converts between supported Java types and Neo4j data types. For custom types or complex structures, the application must choose an appropriate conversion strategy rather than assuming any Java object can be stored directly as a property.

Normally, the Java field name and the property name in Neo4j are the same. Use `@Property` when you need to map to a different name:

```java
@Node("Person")
public class Person {

    @Id
    private String id;

    @Property("display_name")
    private String name;
}
```

The Java field `name` is then stored under the `display_name` property. Property names must remain consistent with existing data and hand-written Cypher queries.

Name properties according to domain meaning, choose appropriate data types, and avoid storing the same piece of information in multiple places without clear synchronization rules. Properties frequently used for lookups or uniqueness enforcement should be considered for appropriate indexes or constraints.

## 6. Entity: Java Model Mapped to the Graph

An **Entity** is a domain object in the application. With SDN, an entity class describes a node and the relationships the application wants to map. An entity typically has an identifier, property fields, and fields referencing other entities or relationship properties classes.

For example, `Person` and `Project` are two node entities. `ProjectMembership` is a class describing a relationship with properties. Seen from Java, they are objects and reference fields; seen from Neo4j, they correspond to nodes, relationships, and properties.

| Java Model | Neo4j Model |
|---|---|
| `Person` class with `@Node("Person")` | Node carrying the `Person` label |
| `String name` field | `name` property on the node |
| `Set<Project>` field with `@Relationship` | Relationships connecting to `Project` nodes |
| `ProjectMembership` class with `@RelationshipProperties` | Relationship along with its properties |
| `Project project` field with `@TargetNode` | Target node of the relationship |
| Identifier field with `@Id` | Property used by SDN to identify the entity, or an identifier configured via an ID generation mechanism |

An entity is the application's object-oriented view, not an automatic copy of the entire graph. An entity only exposes the properties and relationships that are modeled, and the actual data loaded also depends on the query and how SDN maps the results. Therefore, do not assume that reading one entity will automatically load every node reachable from that node.

When designing entities, clearly determine which node is the primary target of the operation, which relationships are needed in the business flow, and how deep the data needs to be read. In graphs with many connections or cycles, modeling bidirectional references everywhere can make the object graph large and difficult to control.

## 7. Repository: Entity-Oriented Data Access Gateway

A **Repository** is a Spring Data abstraction enabling the application to perform data operations without rewriting common CRUD logic. With SDN, a repository typically extends `Neo4jRepository<Entity, IdType>`.

```java
public interface PersonRepository extends Neo4jRepository<Person, String> {

    Optional<Person> findByEmail(String email);

    @Query("MATCH (p:Person {id: $id}) RETURN p")
    Optional<Person> findNodeById(@Param("id") String id);
}
```

`Neo4jRepository<Person, String>` declares a repository managing the `Person` entity with identifier type `String`. The repository inherits operations such as save, find by ID, and delete. The `findByEmail` method illustrates a derived query: Spring Data derives the query from the method name and entity properties. `@Query` is used when you need to write Cypher directly.

The Cypher example in `@Query` only returns node `p`. If a method needs to map additional relationships or related nodes, the query must return the graph structure required for that result. The mere appearance of a node in the result does not mean all of its relationships will automatically be present.

Repositories are well suited for entity-based operations and common domain queries. When fine-grained Cypher control, aggregated data returns, or custom projection mapping are needed, `@Query` or `Neo4jClient` can be used depending on the required level of control.

## 8. Putting the Concepts Together into a Complete Model

The code below brings together the concepts from the person-participating-in-project example. The classes omit constructors, getters, setters, and imports to highlight the role of the annotations.

```java
@Node("Person")
public class Person {

    @Id
    private String id;

    private String name;

    @Property("email_address")
    private String email;

    @Relationship(type = "WORKS_ON", direction = Relationship.Direction.OUTGOING)
    private Set<ProjectMembership> memberships = new HashSet<>();
}

@Node("Project")
public class Project {

    @Id
    private String id;

    private String name;
}

@RelationshipProperties
public class ProjectMembership {

    @RelationshipId
    private Long id;

    private String role;

    private LocalDate since;

    @TargetNode
    private Project project;
}

public interface PersonRepository extends Neo4jRepository<Person, String> {
    Optional<Person> findByEmail(String email);
}
```

The corresponding Neo4j data can be visualized as follows:

```cypher
CREATE (p:Person {
    id: 'person-1024',
    name: 'An',
    email_address: 'an@example.com'
})
CREATE (pr:Project {
    id: 'project-42',
    name: 'Graph Platform'
})
CREATE (p)-[:WORKS_ON {
    role: 'Developer',
    since: date('2026-01-15')
}]->(pr)
```

Querying the relationship and properties with Cypher:

```cypher
MATCH (p:Person {id: 'person-1024'})-[r:WORKS_ON]->(pr:Project)
RETURN p.name AS person,
       r.role AS role,
       r.since AS startDate,
       pr.name AS project
```

Comparing the two perspectives:

- `Person` and `Project` are nodes in Neo4j, represented by two `@Node` classes in Java.
- `Person` and `Project` are labels; `id`, `name`, and `email_address` are node properties.
- `WORKS_ON` is the relationship type; `role` and `since` are relationship properties.
- `ProjectMembership` is the Java class that helps SDN map a relationship with properties.
- `PersonRepository` provides the interface for the application to operate on the `Person` entity.

## 9. Workflow and Control Points

A typical data flow in a Spring application consists of the following steps:

1. **Design the graph:** identify node types, labels, relationships, link directions, and properties based on business requirements.
2. **Declare entities:** create `@Node` classes, identify them with `@Id`, map properties, and declare relationships with `@Relationship`.
3. **Declare repositories:** extend `Neo4jRepository` for common operations; add derived queries or `@Query` for specific queries.
4. **Execute business logic:** services call the appropriate repository or client. Operations requiring consistency can be placed in a `@Transactional` method so they participate in the same Neo4j transaction.
5. **Verify queries:** confirm that returned data has the right shape for mapping, then inspect execution plans with `EXPLAIN` or `PROFILE` when optimization is needed.

Several principles help keep the model maintainable and queries efficient:

- Choose labels and relationship types using domain terminology; use consistent names across entities and Cypher.
- Define relationship direction from the entity owning the relationship field. Only declare references on multiple sides once you understand how SDN maps and updates those links.
- Put link-descriptive data into relationship properties when that data depends on the link itself, such as role, join date, or quantity.
- Use `@Id` with stable identifiers and enforce uniqueness with appropriate constraints in Neo4j.
- Load only the nodes and relationships needed for the use case. Avoid unbounded path queries or returning a large graph when the screen only needs a few attributes.
- Create indexes for properties frequently used for searching; use constraints when uniqueness or validity must be enforced.
- Use transactions for groups of operations that must succeed or fail together. Do not split interdependent steps into separate independent transactions if doing so violates business rules.

## 10. Self-Check Your Understanding

1. Is `Person` in `@Node("Person")` a label or a property? Why?
2. In `(p:Person)-[:WORKS_ON]->(pr:Project)`, which node is the source node and which direction does `WORKS_ON` point?
3. If `role` describes a person's role in a project, should this property be placed on the `Person` node, the `Project` node, or the `WORKS_ON` relationship?
4. Which part of the graph do `@RelationshipProperties` and `@TargetNode` work together to represent?
5. What information does `Neo4jRepository<Person, String>` convey about the entity and its identifier?
6. Why might a Cypher query returning a `Person` node not necessarily provide enough data for every relationship declared in the entity?

Once you can answer these questions, you can read an SDN model and trace the correspondence from Java classes to their matching nodes, labels, properties, relationships, and repositories in Neo4j.
