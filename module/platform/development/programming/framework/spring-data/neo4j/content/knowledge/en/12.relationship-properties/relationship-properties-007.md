# INCOMING Direction and TargetNode Meaning by Mapping Side

This lesson belongs to the **Relationship Properties** chapter of the **SPRING_DATA_NEO4J** module. When Spring Data Neo4j maps a relationship with properties, the `@RelationshipProperties` class requires a `@TargetNode` field to reference the node at the other end. The meaning of this field depends on which side's entity is declaring the relationship. This is an especially easy point to confuse when using `direction = INCOMING`.

In Neo4j, a relationship always has a direction from a start node to an end node. However, when reading the graph from an entity, the application can view the relationship from the node at the head of the arrow or the node at the tail of the arrow. With `OUTGOING`, `@TargetNode` is the node the relationship goes to. With `INCOMING`, `@TargetNode` is the node the relationship comes from. In other words, `@TargetNode` points to **the node at the other end relative to the entity being mapped**, not always the node at the arrowhead in the graph.

## 1. Distinguishing Graph Relationship Direction from Mapping Perspective

Suppose An follows Bình:

```text
(An:Person) -[:FOLLOWS {since: 2024}]-> (Bình:Person)
```

In the graph:

- An is the start node (source) of the relationship.
- Bình is the end node (target) of the relationship.
- `since` is a property on the `FOLLOWS` relationship.

If the root entity being loaded is An, the relationship goes out from An. If the root entity being loaded is Bình, the relationship comes into Bình. The graph data remains the same `An → Bình` relationship in both cases; only the mapping perspective changes.

| Entity Being Mapped | `direction` | Relationship in Graph | Node Assigned to `@TargetNode` |
|---|---|---|---|
| An | `OUTGOING` | An → Bình | Bình |
| Bình | `INCOMING` | An → Bình | An |

Therefore, when reading a `@TargetNode` field, ask "which node at the other end is the current entity looking toward?" instead of assuming "this is the node at the arrowhead."

## 2. Declaring Relationship Properties with INCOMING

For example, suppose you need to load the list of followers of a `Person`. In the graph, the relationship is directed from the follower to the followed person:

```text
(An)-[:FOLLOWS {since: 2024}]->(Bình)
(Chi)-[:FOLLOWS {since: 2025}]->(Bình)
```

When the root entity is Bình, `FOLLOWS` relationships come into that node. Declare the entity as follows:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;
import org.springframework.data.neo4j.core.schema.Relationship.Direction;

@Node("Person")
public class Person {

    @Id
    private String id;

    private String name;

    @Relationship(type = "FOLLOWS", direction = Direction.INCOMING)
    private List<FollowLink> followers = new ArrayList<>();

    public List<FollowLink> getFollowers() {
        return followers;
    }
}
```

The class describing the relationship:

```java
import java.time.LocalDate;

import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class FollowLink {

    @RelationshipId
    private Long id;

    private LocalDate since;

    @TargetNode
    private Person person;

    public Person getPerson() {
        return person;
    }

    public LocalDate getSince() {
        return since;
    }
}
```

When loading Bình, each element in `followers` represents an incoming `FOLLOWS` relationship into Bình. The `FollowLink.person` field holds the node at the other end—that is, the follower such as An or Chi. Even though the annotation is named `@TargetNode`, in an `INCOMING` context this node is the source of the relationship according to how it is stored in the graph.

The resulting structure can be visualized as follows:

```text
Person(Bình)
  followers:
    - FollowLink(since=2024, person=Person(An))
    - FollowLink(since=2025, person=Person(Chi))
```

`since` resides on the relationship, while `person` is the related node at the other end. Do not put `since` onto `Person` when that timestamp specifically describes when An started following Bình.

## 3. Why Does TargetNode Change Depending on the Mapping Side?

`@RelationshipProperties` describes the data sitting on the edge and provides a reference to the other node of the edge. It is used from a specific root node. When the relationship direction changes relative to the root node, the node at the other end is also determined from that perspective.

In the `An -[:FOLLOWS]-> Bình` example:

- From An, the relationship is `OUTGOING`; `@TargetNode` points to Bình.
- From Bình, the relationship is `INCOMING`; `@TargetNode` points to An.

`@TargetNode` is not an annotation for declaring a fixed start node or end node in the database. It does not replace the two physical endpoints of the relationship and does not flip the arrow. In Spring Data Neo4j, this annotation indicates the node entity on the opposite side of the node that owns the relationship field.

This is also why the same relationship properties class can be used from entities with different perspectives, as long as the `@TargetNode` type matches the node at the other end. The field name should reflect its domain role or use a neutral name like `otherPerson` if the class is used from multiple sides.

## 4. Comparing OUTGOING and INCOMING

If the root entity is An and you need to fetch the people An follows, use `OUTGOING`:

```java
@Relationship(type = "FOLLOWS", direction = Direction.OUTGOING)
private List<FollowLink> followees = new ArrayList<>();
```

With the same `FollowLink` class, each element's `@TargetNode` is now the followed person, such as Bình. The relationship still stores `since` on the edge.

| Aspect | `OUTGOING` | `INCOMING` |
|---|---|---|
| Perspective | Traverses from the root node following the arrow | Traverses from the root node back toward the source |
| Cypher Pattern | `(root)-[:FOLLOWS]->(other)` | `(root)<-[:FOLLOWS]-(other)` |
| `@TargetNode` | Target node of the relationship in the graph | Source node of the relationship in the graph |
| Example when root is Bình | People Bình follows via relationships outgoing from Bình | People following Bình via relationships incoming to Bình |

The default direction of `@Relationship` is `OUTGOING`. Fields that need to map incoming relationships must explicitly declare `direction = Direction.INCOMING`; if forgotten, SDN will look for the relationship in the default direction and may fail to load the expected nodes.

## 5. Equivalent Cypher Queries

When the root entity is Bình, the Cypher pattern to find Bình's followers is:

```cypher
MATCH (person:Person {id: $id})<-[r:FOLLOWS]-(follower:Person)
RETURN person, r, follower;
```

In the pattern above:

- `person` is the root node found by ID, corresponding to Bình.
- `r` is the `FOLLOWS` relationship, with property `since`.
- `follower` is the source node of the relationship, corresponding to An or Chi.

This pattern reads from Bình backward against the arrow to the follower. It does not mean the relationship is stored as `Bình → An`.

If you want only followers since a certain date, you can filter on the relationship property:

```cypher
MATCH (person:Person {id: $id})<-[r:FOLLOWS]-(follower:Person)
WHERE r.since >= date('2025-01-01')
RETURN follower, r.since AS since
ORDER BY since;
```

Filtering and `ORDER BY` are executed in Cypher. A Java collection type like `List<FollowLink>` does not define a persistent order for relationships in Neo4j; if ordering matters, specify the order in the query or store an ordering property on the relationship.

## 6. The Role of RelationshipId

A `@RelationshipProperties` class needs a `@RelationshipId` field so Spring Data Neo4j can recognize existing relationships when writing back the entity graph. This ID is an internal identifier managed by persistence, not a business key of the edge.

Example:

```java
@RelationshipProperties
public class FollowLink {

    @RelationshipId
    private Long id;

    private LocalDate since;

    @TargetNode
    private Person person;
}
```

Once a relationship has been loaded, SDN can use that internal ID to identify the corresponding edge during updates and avoid overwriting the wrong relationship properties. For new relationships, the application does not manually assign the internal ID. Let the framework and Neo4j manage this value.

If the business needs a public code for the follow event, such as an event code or subscription code, declare a separate property such as `followEventId` and create an appropriate uniqueness constraint. Do not use `@RelationshipId` as a public ID or a durable reference from another system.

## 7. A Relationship Properties Class Needs Exactly One TargetNode

Each `@RelationshipProperties` class must declare exactly one `@TargetNode` field pointing to the node at the other end. Valid example:

```java
@RelationshipProperties
public class FollowLink {

    @RelationshipId
    private Long id;

    private LocalDate since;

    private boolean notificationsEnabled;

    @TargetNode
    private Person otherPerson;
}
```

Do not declare two `@TargetNode` fields in the same class to try to store both ends of the relationship. The root node is already identified by the entity containing the `@Relationship` field; `@TargetNode` identifies the other end. If you need independent access to both ends or the relationship has a complex business lifecycle, consider modeling the relation as an intermediate node with an application ID.

## 8. Notes on Bidirectional Mapping

It is possible to declare the relation on both entities—for example, An has a `followees` list with `OUTGOING`, and Bình has a `followers` list with `INCOMING`. However, these two fields describe the same set of relationships from two opposing perspectives.

Bidirectional mapping can make the entity graph more complex. When SDN loads a node, it may continue loading relationships declared on related nodes. If multiple classes reference each other bidirectionally, the scope of the graph to map can expand considerably. Therefore:

- Only declare both directions when the use case genuinely requires navigating from both sides.
- Ensure the type and direction describe the same physical relationship from two opposing perspectives.
- Avoid letting `equals()`, `hashCode()`, or `toString()` recurse across a bidirectional graph.
- Use projections or dedicated queries when only part of the data is needed.
- Write integration tests to confirm that saving from one side does not create unintended duplicate relationships.

If you only need to load a person's followers, a single `INCOMING` field on the root entity may suffice. There is no need to add a reverse field on every entity just for in-memory convenience.

## 9. Common Pitfalls

| Mistake | Cause | How to Handle |
|---|---|---|
| `@TargetNode` contains the wrong node | Assuming target is always the arrowhead of the graph | Identify the root node; with `INCOMING`, the mapping's target node is the relationship's source node |
| Unable to load incoming relationships | Omitting `direction`, causing SDN to default to `OUTGOING` | Declare `direction = Direction.INCOMING` |
| Placing edge properties on a node | Not using `@RelationshipProperties` | Create a relationship class and annotate it with `@RelationshipProperties` |
| Missing `@RelationshipId` | SDN cannot identify existing relationships when updating the graph | Add a `@RelationshipId` field as required by mapping |
| Multiple `@TargetNode` fields | Trying to represent both ends in the relationship properties class | Keep only one field for the node at the other end |
| Using the relationship ID as a business code | Confusing a persistence ID with a public ID | Create a separate business property and appropriate constraint |
| Loading too broad a graph | Declaring bidirectional relationships across many entities | Limit graph scope, use projections, or use dedicated queries |

## 10. Testing INCOMING Mapping

With the data:

```cypher
CREATE (an:Person {id: 'p-an', name: 'An'})
CREATE (binh:Person {id: 'p-binh', name: 'Bình'})
CREATE (an)-[:FOLLOWS {since: date('2024-01-01')}]->(binh);
```

Verify the following points with an integration test:

1. Load the Bình entity by ID `p-binh`.
2. Verify that the `followers` field has one element.
3. Verify that `followers.get(0).getPerson()` is An (`p-an`), i.e., the node at the other end of the relationship.
4. Verify that the `since` property belongs to the relationship and holds the exact date.
5. Verify with direct Cypher that the relationship still starts at An and ends at Bình.
6. Modify the relationship property, save the aggregate within the proper managed scope, and verify that the property on the edge is updated.
7. Remove an element from the full collection and verify relationship deletion behavior according to the application's mapping and transaction setup.

These checks verify two things at once: the arrow in the graph is not reversed, and `@TargetNode` is mapped relative to the root node under consideration.

## 11. Key Rules to Remember

- A relationship in Neo4j always has a fixed start node and end node according to its stored direction.
- `direction = INCOMING` means the relationship enters the entity being mapped.
- `@TargetNode` points to the node at the other end relative to the root entity.
- With `OUTGOING`, the node at the other end is the target node in the graph; with `INCOMING`, the node at the other end is the source node in the graph.
- A `@RelationshipProperties` class requires exactly one `@TargetNode` and one `@RelationshipId` field per Spring Data Neo4j mapping.
- Do not use the internal relationship ID as a business code or public ID.
- Only map bidirectionally when necessary and inspect the scope of the loaded graph.

When reading a relationship properties object, always identify which entity owns the relationship field. For `INCOMING`, `@TargetNode` is the node from which the relationship originates. Mastering this perspective lets you map incoming relationships accurately, preserve the meaning of graph data, and avoid reversing the roles of the two nodes.

## References

- [Spring Data Neo4j 8.1 – Metadata-based Mapping: Map relationship properties](https://docs.spring.io/spring-data/neo4j/reference/8.1/object-mapping/metadata-based-mapping.html)
- [Spring Data Neo4j – Metadata-based Mapping](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html)
