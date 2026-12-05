# Declaring @Relationship with type and direction

In Neo4j, a node represents an entity while a relationship represents a directed link between nodes. When mapping a graph to Java using Spring Data Neo4j (SDN), the `@Relationship` annotation specifies which relationship type a node entity property corresponds to and which direction the relationship goes. Declaring `type` and `direction` correctly helps SDN read and write the proper graph structure, while also helping readers understand the meaning of the Java property.

This lesson belongs to the **SPRING_DATA_NEO4J** module, focusing on building the graph data layer through node entities, relationships, repositories, and Cypher. The examples use `Person`, `Movie`, and the `ACTED_IN`, `DIRECTED` relationships to illustrate the direction from a person to a movie and how the same link is viewed from the target node's perspective.

## 1. Relationships in a Neo4j Graph

A relationship in Neo4j always connects two nodes and has a defined direction. A relationship has a type, such as `ACTED_IN` or `DIRECTED`, and may have its own properties.

```mermaid
flowchart LR
    P[Person: Keanu Reeves] -->|ACTED_IN| M[Movie: The Matrix]
    D[Person: Lana Wachowski] -->|DIRECTED| M
```

In the graph above:

- `Person` and `Movie` are node labels.
- `ACTED_IN` and `DIRECTED` are relationship types.
- The arrow indicates the direction of the relationship: from `Person` to `Movie`.

Direction is part of the graph data, not just a diagram presentation convention. The pattern `(p:Person)-[:ACTED_IN]->(m:Movie)` is different from the pattern `(p:Person)<-[:ACTED_IN]-(m:Movie)`. When writing Cypher or configuring mappings, you must use the exact direction that was modeled.

## 2. What is @Relationship used for?

`@Relationship` is a Spring Data Neo4j annotation located in the package:

```java
import org.springframework.data.neo4j.core.schema.Relationship;
import org.springframework.data.neo4j.core.schema.Direction;
```

This annotation is placed on a property of a `@Node` class. The two most important attributes are:

| Attribute | Meaning |
|---|---|
| `type` | The name of the relationship type mapped in Neo4j, e.g., `ACTED_IN` |
| `direction` | The direction of the relationship when viewed from the node containing the Java property |

`direction` usually uses `Direction.OUTGOING` or `Direction.INCOMING`. If omitted, the default direction is `OUTGOING`. Even so, it should be declared explicitly in important models to avoid misunderstandings when reading the code.

`type` must match the relationship type stored in Neo4j. The common convention is uppercase with underscores, such as `ACTED_IN`, `DIRECTED`, `FOLLOWS`. Neo4j type names are case-sensitive; `ACTED_IN` and `acted_in` should not be treated as the same name.

## 3. OUTGOING: relationships leaving the current node

Suppose a person acts in multiple movies. The graph model stores the relationship from `Person` to `Movie`:

```cypher
MATCH (p:Person {name: 'Keanu Reeves'})
MATCH (m:Movie {title: 'The Matrix'})
MERGE (p)-[:ACTED_IN]->(m);
```

In the `Person` entity, use `Direction.OUTGOING` to map the relationships going from that person to movies:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.annotation.Id;
import org.springframework.data.neo4j.core.schema.Direction;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Person")
public class Person {

    @Id
    @GeneratedValue
    private Long id;

    private String name;
    private Integer born;

    @Relationship(type = "ACTED_IN", direction = Direction.OUTGOING)
    private List<Movie> actedIn = new ArrayList<>();
}
```

The `actedIn` property represents the list of `Movie` nodes at the target end of the `ACTED_IN` relationships leaving `Person`. The Java property name can be chosen according to the domain language; `type = "ACTED_IN"` is what defines the actual relationship type name in Neo4j.

A person can also direct multiple movies. We can map another relationship type on a different property:

```java
@Relationship(type = "DIRECTED", direction = Direction.OUTGOING)
private List<Movie> directedMovies = new ArrayList<>();
```

Both properties point to `Movie` but represent two different business meanings. You should not share a single list if the application needs to distinguish between movies the person acted in and movies the person directed.

## 4. INCOMING: relationships entering the current node

The same `ACTED_IN` relationship can be viewed from the `Movie` side. If the current node is a movie, the actors are at the start end of the relationship, so the direction viewed from the movie is `INCOMING`:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.annotation.Id;
import org.springframework.data.neo4j.core.schema.Direction;
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Movie")
public class Movie {

    @Id
    @GeneratedValue
    private Long id;

    private String title;
    private Integer released;

    @Relationship(type = "ACTED_IN", direction = Direction.INCOMING)
    private List<Person> actors = new ArrayList<>();
}
```

`actors` is the list of `Person` entities that have an `ACTED_IN` relationship entering the `Movie` node. This direction does not mean Neo4j stores a new relationship in the opposite direction. It simply describes how SDN finds and maps existing relationships when traversing from the `Movie` node.

If you need to map directors from the movie side, you can declare:

```java
@Relationship(type = "DIRECTED", direction = Direction.INCOMING)
private List<Person> directors = new ArrayList<>();
```

## 5. Understanding direction from the perspective of the property-owning node

An easy rule to remember is to read the direction from the node entity where `@Relationship` is declared:

| Node being mapped | Relationship type | Node at the other end | Direction |
|---|---|---|---|
| `Person` | `ACTED_IN` | `Movie` | `OUTGOING` |
| `Movie` | `ACTED_IN` | `Person` | `INCOMING` |
| `Person` | `DIRECTED` | `Movie` | `OUTGOING` |
| `Movie` | `DIRECTED` | `Person` | `INCOMING` |

You can visualize this as two ways of traversing the same edge:

```mermaid
flowchart LR
    P[Person] -->|ACTED_IN| M[Movie]
    P -. "From Person: OUTGOING" .-> M
    M -. "From Movie: INCOMING" .-> P
```

`OUTGOING` and `INCOMING` are determined relative to the node containing the field, not by the field name or the API consumer's perspective. If `actors` is declared in `Movie`, the direction is `INCOMING` because the actual edge goes from `Person` to `Movie`.

## 6. Comparing mappings with Cypher

When writing Cypher, the relationship pattern must have the same type and direction as the mapping. With `Person -[:ACTED_IN]-> Movie` data, the following queries illustrate traversing from both ends:

```cypher
// Traverse from Person to Movie: OUTGOING
MATCH (p:Person)-[:ACTED_IN]->(m:Movie)
RETURN p.name AS actor, m.title AS movie;

// Traverse from Movie to Person: traverse against the relationship direction
MATCH (m:Movie)<-[:ACTED_IN]-(p:Person)
RETURN m.title AS movie, p.name AS actor;
```

The two queries answer two different perspectives while describing the same relationship type in the graph. The second query does not change the stored direction; it simply writes the pattern starting from the movie node and follows the arrow pointing into the movie.

Cypher also allows omitting the direction when a question only needs to find connected nodes in either direction:

```cypher
MATCH (a)-[:ACTED_IN]-(b)
RETURN a, b;
```

An undirected pattern is suitable for certain exploratory queries. However, relationships in the database still have a direction. You should not use an undirected pattern to hide the direction rules of the domain model or as a substitute for configuring `direction` in an SDN entity.

## 7. Relationship type is not the Java property name

The Java property name expresses the intended purpose in code, whereas `type` identifies the relationship name in Neo4j. These two names do not have to be identical:

```java
@Relationship(type = "ACTED_IN", direction = Direction.OUTGOING)
private List<Movie> filmography;
```

Here `filmography` is the Java property name; `ACTED_IN` is the relationship type in the database. This is useful when the domain model wants a more readable name or when the database already follows a type naming convention shared across multiple applications.

If `type` is omitted, SDN can derive the type from the property name according to the framework's mapping rules. For models that need to remain stable across refactoring, you should declare `type` explicitly so that renaming a Java field does not accidentally change the data contract.

A relationship type should be a stable constant. You cannot pass an arbitrary value from a request into an annotation because annotation values must be determined at compile time. If you need to query multiple relationship types based on runtime conditions, use safely constructed dynamic Cypher or separate queries instead of trying to alter annotation metadata.

## 8. One-to-one and one-to-many relationships in Java properties

The Java property type represents the number of nodes the application wants to map from the relationship:

```java
// A movie has one main director node in this domain model.
@Relationship(type = "DIRECTED", direction = Direction.INCOMING)
private Person director;

// A movie can have multiple actors.
@Relationship(type = "ACTED_IN", direction = Direction.INCOMING)
private List<Person> actors = new ArrayList<>();
```

The `Person` type represents a single linked node; `List<Person>` represents multiple nodes. This is the object model shape the application wants to use, not an automatic cardinality constraint in Neo4j. Neo4j allows multiple relationships of the same type between nodes if the model and data create them; if business rules require a single unique director, that rule must be enforced in write logic, constraints, or an appropriate data pipeline.

When ordering has no business meaning and duplicate nodes in the collection must be avoided, consider `Set<Person>`. Choose `List` or `Set` based on domain requirements and how the application processes data; do not rely on the collection type to assume the database guarantees uniqueness.

## 9. Relationships with their own properties

A relationship can carry properties. For example, `ACTED_IN` can store the list of `roles` an actor played in a movie. When you need to map these properties, use a `@RelationshipProperties` class and declare the entity field as a collection of that relationship properties type:

```java
import java.util.List;

import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class ActingCredit {

    @RelationshipId
    private Long id;

    private List<String> roles;

    @TargetNode
    private Movie movie;
}
```

In `Person`, declare:

```java
@Relationship(type = "ACTED_IN", direction = Direction.OUTGOING)
private List<ActingCredit> actingCredits = new ArrayList<>();
```

`@Relationship` still defines the type and direction. `ActingCredit` adds the place to store the edge's properties; `@TargetNode` points to the `Movie` node at the other end. `@RelationshipId` is internal metadata for SDN to identify the relationship and should not be used as a public business identifier.

Example Cypher to create a relationship with properties:

```cypher
MATCH (p:Person {name: 'Keanu Reeves'})
MATCH (m:Movie {title: 'The Matrix'})
MERGE (p)-[credit:ACTED_IN]->(m)
SET credit.roles = ['Neo'];
```

## 10. Common mistakes when declaring type and direction

| Mistake | Consequence | How to check |
|---|---|---|
| Using `INCOMING` on `Person` while the edge goes from `Person` to `Movie` | SDN looks for the relationship in the opposite direction of stored data | Draw the arrow and identify the node containing the field |
| Mistyping `type`, e.g., `ACT_IN` instead of `ACTED_IN` | Mapping does not match the actual relationship type | Compare against Cypher and database data |
| Thinking `INCOMING` creates a new relationship in the reverse direction | Misunderstanding graph data and query results | Remember direction is the view from the node being mapped |
| Renaming a field and expecting the database type to stay the same automatically | The derived type may change if not explicitly declared | Declare `type` explicitly |
| Using `List<Movie>` when needing to read `roles` on the edge | There is no Java class to hold the relationship properties | Use `@RelationshipProperties` and `@TargetNode` |
| Assuming `List<Person>` guarantees only one director | The object model does not create cardinality constraints in Neo4j | Enforce business rules when writing data |

When a mapping returns an empty collection, check in this order: node label, relationship type, direction, actual data in the database, and the query loading the relationship. A single `type` or `direction` error often prevents SDN from finding the expected edge even when the target node exists.

## 11. Workflow for designing @Relationship

Before writing the annotation, determine:

1. What are the two node types at both ends of the relationship?
2. What is the exact relationship type in Neo4j?
3. Which node does the stored edge go from and to?
4. Is the Java property located on the start entity or the end entity?
5. Does the application need a single linked node or a collection?
6. Does the relationship have its own properties such as `roles`, `since`, or `rating`?
7. Does the Cypher used to create and read the relationship use the same type and direction as the mapping?

Example with `ACTED_IN`:

```text
Person --ACTED_IN--> Movie
  |                    ^
  | OUTGOING           | INCOMING
  v                    |
Person.actingCredits   Movie.actors
```

Use this diagram as a verification step before adding `@Relationship` to an entity.

## 12. Practice Exercises

1. Declare `Person.actedIn` with type `ACTED_IN` and direction `OUTGOING`.
2. Declare `Movie.actors` with the same type but direction `INCOMING`; explain why the two directions differ.
3. Add the `DIRECTED` relationship from `Person` to `Movie`, then map the list of directors from the `Movie` side.
4. Write two Cypher queries to find actors from a movie and movies from an actor; keep the data direction unchanged.
5. Rename the Java property from `actedIn` to `filmography` while keeping `type = "ACTED_IN"`; explain the benefit of explicit type declaration.
6. Extend `ACTED_IN` to store `roles` using `@RelationshipProperties`, `@TargetNode`, and verify read/write results.
7. Create a relationship with the opposite direction to the current convention in test data, observe the mapping, and fix either the data or the annotation for consistency.

Upon completion, you should be able to determine the relationship type and direction from the entity's perspective, match annotations against Cypher patterns, and know when a relationship properties class is needed. This is the foundation for accurately mapping links in Spring Data Neo4j and keeping the Java model consistent with the Neo4j graph.
