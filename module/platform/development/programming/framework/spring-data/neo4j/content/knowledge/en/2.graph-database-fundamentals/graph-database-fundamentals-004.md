# Distinguishing Stored Relationship Direction from Graph Traversal Direction

This lesson belongs to the **Graph Database Fundamentals** chapter of the **SPRING_DATA_NEO4J** module. The module focuses on building the graph data layer with Spring Data Neo4j through node entities, relationships, repositories, and Cypher queries, while practicing relationship modeling, data mapping, transaction management, and query optimization in applications using Neo4j.

When working with a graph database, we frequently see arrows on a relationship and also use arrows in Cypher statements. These two usages are related, yet they do not mean the same thing: **stored relationship direction** describes the orientation of the relationship in the graph model, whereas **graph traversal direction** describes the direction in which a query walks across relationships to find data. Understanding this distinction helps you model the domain accurately and write correct queries and entity mappings.

## 1. Directed relationships in the graph model

In Neo4j's property graph model, data is organized around core components:

- **Node**: represents an entity, such as `Person`, `Product`, or `Order`.
- **Relationship**: represents a connection between two nodes. A relationship has a type, a start node, an end node, and can carry properties.
- **Property**: stores values describing a node or relationship, such as name, creation timestamp, or status.

A relationship is directed from its start node to its end node. For example:

```cypher
CREATE (an:Person {name: 'An'})
       -[:FOLLOWS {since: 2024}]->
       (binh:Person {name: 'Bình'});
```

After creation, the graph can be read as:

```text
(An:Person) -[:FOLLOWS {since: 2024}]-> (Bình:Person)
```

The `FOLLOWS` relationship starts at node An and ends at node Bình. This expresses that An follows Bình. If a business requirement asks “who follows Bình?”, we need to look for `FOLLOWS` relationships incoming to node Bình.

In this lesson, **stored relationship direction** is shorthand for the start-to-end orientation defined when a relationship is created and represented in the graph model. This is the logical meaning of the relationship. Do not infer that the arrow in the model indicates the exact byte layout Neo4j uses on storage devices; physical storage layout is an internal database implementation detail.

A relationship's direction carries business meaning. For asymmetric relations such as `FOLLOWS`, `OWNS`, `PLACED`, or `REPORTS_TO`, reversing the arrow changes the meaning. For instance, `An -[:OWNS]-> Laptop` means An owns the Laptop; `Laptop -[:OWNS]-> An` expresses a different relationship and usually does not match the intended model.

## 2. Traversal direction is a query choice

Graph traversal direction is the direction in which a query crosses a relationship from the node under consideration. A query can follow the relationship's direction, go against the relationship's direction, or accept both directions. Choosing a traversal direction does not alter the stored relationship.

Suppose the graph contains the relationship:

```text
(An) -[:FOLLOWS]-> (Bình)
```

### Traversing along the relationship direction

To find the people An follows, the query starts from An and follows the arrow:

```cypher
MATCH (an:Person {name: 'An'})-[:FOLLOWS]->(person:Person)
RETURN person;
```

The pattern `(an)-[:FOLLOWS]->(person)` requires the relationship to leave `an` and enter `person`. With the example data, the result is Bình.

### Traversing against the relationship direction

To find the people who follow Bình, the query starts at Bình and traverses against the arrow:

```cypher
MATCH (binh:Person {name: 'Bình'})<-[:FOLLOWS]-(follower:Person)
RETURN follower;
```

The pattern `(binh)<-[:FOLLOWS]-(follower)` still describes a relationship starting at `follower` and ending at `binh`. It merely asks the query to look from node Bình back toward source nodes. With the example data, the result is An.

The two patterns below describe the exact same relationship direction; only the node placed at the start of the query pattern differs:

```cypher
MATCH (an)-[:FOLLOWS]->(binh)
RETURN an, binh;

MATCH (binh)<-[:FOLLOWS]-(an)
RETURN an, binh;
```

### Traversing without specifying a direction

If a business question only needs nodes connected to another node regardless of whether the relationship is incoming or outgoing, Cypher lets you omit the arrowheads on both ends:

```cypher
MATCH (person:Person {name: 'An'})-[:FOLLOWS]-(connected:Person)
RETURN connected;
```

This undirected pattern can match relationships in either direction. However, the relationship in the graph still has a start node and an end node. An undirected query syntax **does not turn the relationship into an undirected relation**, nor does it create an additional reversed relationship.

### Traversing across multiple relationships

With variable-length relationship patterns, arrows continue to specify the path direction. For example, to find nodes reachable from An through one to three `FOLLOWS` hops:

```cypher
MATCH path = (an:Person {name: 'An'})-[:FOLLOWS*1..3]->(person:Person)
RETURN path;
```

If you omit the arrow in a variable-length pattern, the query can traverse in both directions. Choose the direction based on the business question to avoid fetching unnecessary paths.

## 3. Comparing the two concepts

| Aspect | Stored relationship direction | Graph traversal direction |
|---|---|---|
| Question answered | From which node to which node does the relationship go? | From which node and in which direction does the query cross the relationship? |
| When is it determined? | When modeling and creating the relationship | When writing a query pattern or executing a traversal |
| Scope of impact | Meaning of the relational data in the graph | Which paths the query considers |
| Does it modify data? | Yes, if a relationship is created in a different direction | No, it only selects how data is read/traversed |
| Example | `(An)-[:FOLLOWS]->(Bình)` | Outgoing from An, incoming to Bình, or matching both directions |

A quick sanity check is to ask yourself: “Am I deciding which node-to-node meaning the relationship carries, or am I only deciding which way the query should step across the relationship?” The first question belongs to data modeling; the second belongs to querying.

## 4. Mapping relationship direction in Spring Data Neo4j

Spring Data Neo4j maps nodes to classes annotated with `@Node` and relationships to fields annotated with `@Relationship`. The `direction` attribute indicates the relationship direction **relative to the node holding that field**.

For example, a `Person` class has a list of people that person follows:

```java
import java.util.List;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Person")
public class Person {

    @Id
    private String id;

    private String name;

    @Relationship(
        type = "FOLLOWS",
        direction = Relationship.Direction.OUTGOING
    )
    private List<Person> follows;
}
```

With `direction = OUTGOING`, each element in `follows` is connected outward from the current `Person` node. If An has Bình in the `follows` list, the relationship is interpreted as:

```text
(An:Person) -[:FOLLOWS]-> (Bình:Person)
```

If you want to map nodes whose `FOLLOWS` relationship points into the current node, declare `direction = INCOMING`:

```java
@Relationship(
    type = "FOLLOWS",
    direction = Relationship.Direction.INCOMING
)
private List<Person> followers;
```

When the `followers` field is on node Bình, the elements in the list are source nodes such as An. The relationship itself still runs from An to Bình. `INCOMING` simply describes the relationship's orientation relative to node Bình being mapped.

If `direction` is omitted, Spring Data Neo4j defaults to `OUTGOING`. Even so, declare it explicitly when direction matters to the domain so readers of the entity can immediately distinguish source and target nodes.

### Mapping properties on a relationship

A relationship can hold its own data, such as when a follow began. When you need to map those properties, use `@RelationshipProperties` and `@TargetNode`:

```java
import java.time.LocalDate;
import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class Follow {

    @RelationshipId
    private Long relationshipId;

    private LocalDate since;

    @TargetNode
    private Person person;
}
```

The field on the source node can use `Follow` instead of `List<Person>`:

```java
@Relationship(
    type = "FOLLOWS",
    direction = Relationship.Direction.OUTGOING
)
private List<Follow> follows;
```

In this mapping, `person` is the target node of the relationship and `since` is a property of the relationship itself. Using a relationship class does not change the direction rule: `OUTGOING` is still evaluated from the node containing the `follows` field.

## 5. Combining traversal direction with repositories and Cypher

A Spring Data Neo4j repository can use derived methods or Cypher queries depending on requirements. When a business requirement calls for a specific direction, the Cypher pattern in `@Query` should show the arrow explicitly.

For example, the following repository finds the users currently following a person with a given `id`:

```java
import java.util.List;
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (person:Person {id: $id})<-[:FOLLOWS]-(follower:Person)
        RETURN follower
        """)
    List<Person> findFollowers(@Param("id") String id);
}
```

The query starts at `person` and looks for relationships entering that node. The `<-` arrow indicates traversing backward from `person` to the source node `follower`; the relationship in the data still runs `follower -[:FOLLOWS]-> person`.

When querying with `Neo4jClient` or using Cypher directly elsewhere in the data layer, the same principle holds: the relationship pattern controls the matching direction, while the stored relationship data preserves its direction.

## 6. Choosing the right modeling direction

Start from the business meaning of the relationship:

1. **Determine whether the relationship is asymmetric.** `FOLLOWS`, `OWNS`, and `PLACED` usually have a clear direction. `KNOWS` or `CONNECTED_TO` may be viewed as symmetric in the domain, yet Neo4j relationships are still stored with a specific direction.
2. **Adopt a consistent direction convention.** For instance, always create `(:Person)-[:FOLLOWS]->(:Person)` from the follower to the followed user. This convention makes data, entities, and queries easier to read.
3. **Choose traversal direction based on the question.** Finding who An follows uses `OUTGOING`; finding who follows An uses `INCOMING`; finding connected users regardless of direction calls for considering an undirected pattern.
4. **Map from the declaring node's perspective.** With `@Relationship`, read `OUTGOING` or `INCOMING` relative to the node declaring the field—not relative to the whole application or the node queried first.
5. **Measure performance on realistic queries.** When paths are long or graphs are large, evaluate the starting point, filter predicates, and number of expanded relationships. Use `EXPLAIN` to view the execution plan and `PROFILE` to measure the query on representative data.

For semantically symmetric relationships, you do not have to create two opposing relationships just to query from both sides. You can use an undirected pattern when appropriate for the requirement. Only create relationships in both directions when both directions genuinely represent two independent events or business meanings, and maintain clear consistency rules for them.

## 7. Common misconceptions

**Assuming reverse traversal flips stored data.** The pattern `(b)<-[:FOLLOWS]-(a)` only matches relationships running from `a` to `b`. It does not modify the relationship into `b -> a`.

**Assuming omitting arrows makes a relationship undirected.** The pattern `(a)-[:FOLLOWS]-(b)` lets the query match in either direction. The relationship itself still has a start node and an end node.

**Creating two opposing relationships for every relation.** For a symmetric relation, storing two copies can increase duplicate data and make updating, deleting, or counting relationships more complicated. Clarify whether both directions are two distinct events or just two viewpoints of the same relationship.

**Misreading `direction` on an entity.** `OUTGOING` does not mean “leaving the application” or “following query order.” It is always evaluated from the node to which the `@Relationship` field belongs.

**Using field names that hide roles.** Names like `relatedPeople` rarely tell you which node is the source or target. Names like `follows`, `followers`, `manager`, or `reports` clarify the field's perspective, provided they stay consistent with the domain model.

## 8. Self-check

Given the relationship:

```text
(Mai:Person) -[:REPORTS_TO]-> (Lan:Person)
```

- To find whom Mai reports to, the query goes from Mai in the `OUTGOING` direction.
- To find who reports to Lan, the query starts at Lan and matches relationships in the `INCOMING` direction.
- To find nodes related to Lan via `REPORTS_TO` without caring about direction yet, you can use an undirected pattern; however, the results must be interpreted according to the true direction of the relationship.

Three illustrative queries:

```cypher
// Whom Mai reports to
MATCH (mai:Person {name: 'Mai'})-[:REPORTS_TO]->(manager:Person)
RETURN manager;

// People reporting to Lan
MATCH (lan:Person {name: 'Lan'})<-[:REPORTS_TO]-(report:Person)
RETURN report;

// Nodes connected to Lan in either direction
MATCH (lan:Person {name: 'Lan'})-[:REPORTS_TO]-(person:Person)
RETURN person;
```

The key takeaway is that the arrow when creating a relationship defines the data's meaning and direction. Arrows in Cypher and `direction` in Spring Data Neo4j describe how to query or map the relationship from the perspective of the node under consideration. Distinguishing these two layers is foundational for designing consistent graphs and using Neo4j accurately.
