# Avoiding Bidirectional Relationships That Over-Expand the Object Graph

Neo4j stores data as nodes and relationships. A relationship is directed in the graph, yet Cypher can find it from either end by reversing the query pattern direction. Therefore, the application does not need to declare Java fields on both sides of every relationship merely to access data in both directions.

In Spring Data Neo4j (SDN), fields annotated with `@Relationship` determine which connections the mapper uses to build the object graph in Java. If a model declares both an outgoing relationship and an inverse incoming relationship on the target node, entities can reference one another. When loading multiple relationship levels, the object graph can grow rapidly, contain cycles, and become difficult to serialize into JSON or DTOs.

This lesson focuses on choosing a single appropriate mapping direction, querying the reverse direction with Cypher, bounding the depth of loaded data, and returning lean projections for each feature.

## 1. Distinguishing the Neo4j graph from the Java object graph

Suppose the graph has two `Person` nodes and a relationship:

~~~text
(An)-[:FOLLOWS]->(Bình)
~~~

In Neo4j, the `FOLLOWS` relationship is stored in the direction from An to Bình. Nevertheless, the following query still finds An when starting from Bình and traversing the relationship in reverse:

~~~cypher
MATCH (person:Person {id: $personId})<-[:FOLLOWS]-(follower:Person)
RETURN follower
~~~

This does not require creating an extra reverse relationship from Bình to An. The arrow in the Cypher pattern simply describes the match direction over the existing relationship.

The Java object graph is a set of objects and references among them. If the `Person` entity has both `follows` and `followers`, two nodes can hold references to each other. When the application loads multiple relationship levels, each level expands further into related objects. If the data contains cycles—such as An following Bình and Bình following An—the object graph can also contain circular references.

Two concepts should be kept distinct:

- **Stored graph:** the actual nodes and relationships residing in Neo4j; it can be queried in whichever direction fits the business need.
- **Mapped object graph:** the entities and relationships SDN brings into memory based on mapping fields and fetch depth.

A Neo4j graph can contain rich connections and cycles without forcing every Java entity to hold references to that entire region of the graph.

## 2. Choosing one mapping direction for a relationship

For example, the application needs to display the list of people a user is following. We can map the outgoing relationship on `Person`:

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

import java.util.HashSet;
import java.util.Set;

@Node("Person")
public class Person {

    @Id
    private String id;

    private String name;

    @Relationship(type = "FOLLOWS", direction = Relationship.Direction.OUTGOING)
    private Set<Person> follows = new HashSet<>();

    // Constructors, getters, and setters omitted.
}
~~~

The `follows` field represents relationships going out from the current `Person` node. In SDN, `Relationship.Direction.OUTGOING` explicitly specifies this direction; this is also the default direction when `direction` is omitted.

With the model above, there is no need to add a `followers` field to the same entity just to access who is following a person. The reverse direction can be queried directly:

~~~cypher
MATCH (person:Person {id: $personId})<-[:FOLLOWS]-(follower:Person)
RETURN follower.id AS id, follower.name AS name
ORDER BY name
~~~

If the primary business flow instead revolves around a person receiving follows, you can choose to map the `FOLLOWS` relationship in the `INCOMING` direction on an appropriate read model. What matters is clearly defining the meaning of the relationship and the direction the Java field represents.

`@Relationship(direction = INCOMING)` does not create an extra reverse relationship in Neo4j. It only declares how SDN reads or writes the relationship relative to the entity being mapped. When changing mapping direction, double-check Cypher queries and write conventions so two parts of the application do not interpret the same relationship differently.

## 3. Why can bidirectional mapping bloat the object graph?

Suppose the model has two fields:

~~~java
@Relationship(type = "FOLLOWS", direction = Relationship.Direction.OUTGOING)
private Set<Person> follows;

@Relationship(type = "FOLLOWS", direction = Relationship.Direction.INCOMING)
private Set<Person> followers;
~~~

When both sides are mapped, one entity can reference another through `follows`, while the other entity references back through `followers`. If a query loads multiple levels deep, mapping can pull into memory a network of objects far larger than the screen or business workflow needs.

For example, if each person has an average of `b` connections and the application loads to depth `d`, the number of objects or relationship branches to inspect can grow roughly exponentially in a wide-branching graph. This is only an intuitive estimate; the actual object count also depends on shared nodes, cycles, how the mapper handles identity, and the shape of the query result.

Common consequences:

- Increases the amount of data read from Neo4j and the number of objects allocated in memory.
- Consumes memory and processing time when a node has many relationships or a graph region has high branching factor.
- Entities contain circular references, which can cause JSON serializers to recurse infinitely if both sides are serialized directly.
- APIs return more data than requested, enlarging payloads and making contracts hard to keep stable as the data model grows.
- Updating entities becomes confusing because multiple fields can represent the same relationship from two angles.

A bounded fetch depth helps control how many levels are mapped, but it does not replace designing the right data shape for each feature. A node with thousands of direct relationships can still produce a very large collection at the very first hop.

## 4. Querying the reverse direction without an inverse Java field

A repository can provide follower lookup for an account using Cypher. If the API only needs ID and name, return a projection instead of the entire entity:

~~~java
public interface PersonSummary {
    String getId();
    String getName();
}
~~~

~~~java
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

import java.util.List;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (person:Person {id: $personId})<-[:FOLLOWS]-(follower:Person)
        RETURN follower.id AS id, follower.name AS name
        ORDER BY name
        LIMIT $limit
        """)
    List<PersonSummary> findFollowers(
        @Param("personId") String personId,
        @Param("limit") int limit
    );
}
~~~

The query starts at the specified person and traverses `FOLLOWS` in reverse to find followers. The aliases `id` and `name` match the projection's getters. The method returns only the two properties the feature needs; there is no need to construct the full `Person` object graph.

If only the follower count is needed, use aggregation:

~~~cypher
MATCH (person:Person {id: $personId})
OPTIONAL MATCH (person)<-[:FOLLOWS]-(follower:Person)
RETURN person.id AS id,
       person.name AS name,
       count(DISTINCT follower) AS followerCount
~~~

The result can be mapped to another projection:

~~~java
public interface FollowerCountView {
    String getId();
    String getName();
    Long getFollowerCount();
}
~~~

`OPTIONAL MATCH` still returns the target person even if there are no followers yet; in that case, `count` is zero. Aggregation avoids loading an entire list of entities just to count them.

For queries returning large lists, filter by business conditions, sort deterministically, and limit the result count. Parameterizing input values like `$personId` and `$limit` keeps queries clean and avoids concatenating user input into Cypher strings.

## 5. Bounding depth when loading entities

SDN provides mechanisms to control the depth of mapped relationships. The greater the depth, the more related nodes the mapper can pull into the object graph. Choose the depth based on the operation being performed rather than loading an entire graph region by default.

When using `Neo4jTemplate`, you can specify depth directly on the read operation. For example:

~~~java
import org.springframework.data.neo4j.core.Neo4jTemplate;

import java.util.Optional;

public class PersonQueryService {

    private final Neo4jTemplate neo4jTemplate;

    public PersonQueryService(Neo4jTemplate neo4jTemplate) {
        this.neo4jTemplate = neo4jTemplate;
    }

    public Optional<Person> findPersonWithDirectConnections(String personId) {
        return neo4jTemplate.findById(personId, Person.class, 1);
    }
}
~~~

A depth of `1` fits an example that needs to read the node and its directly mapped relationships. Verify the exact API and default behavior for the Spring Data Neo4j version your project uses; repository methods, template methods, and custom queries determine result shape differently.

Do not raise the depth merely to give one screen enough data. If a screen needs a sublist, a counter, or a few summary fields, write a dedicated query and return the corresponding projection. That clearly bounds the fetched data and avoids coupling to internal entity structure.

## 6. Using separate read models for each need

A persistence entity may hold relationships needed for write workflows, while a read screen only needs a small slice of information. You can keep the entity as the persistence model and create projections or DTOs per query.

For example, a profile page needs only the user's name and follower count, without loading the follower list:

~~~java
public interface PersonProfileView {
    String getId();
    String getName();
    Long getFollowerCount();
}
~~~

~~~java
@Query("""
    MATCH (person:Person {id: $personId})
    OPTIONAL MATCH (person)<-[:FOLLOWS]-(follower:Person)
    RETURN person.id AS id,
           person.name AS name,
           count(DISTINCT follower) AS followerCount
    """)
Optional<PersonProfileView> findProfile(@Param("personId") String personId);
~~~

For the follower list page, use the `PersonSummary` projection from earlier. For the statistics page, use `FollowerCountView`. Each query returns only the fields matching the feature's contract.

Do not return persistence entities straight from an API simply because the repository returned them. DTOs control which fields are exposed, avoid leaking internal properties, and prevent serializers from chasing bidirectional references. JSON library annotations can handle some reference cycles at the presentation layer, but they do not reduce the amount of data SDN already loaded into memory.

## 7. When should bidirectional relationships be used?

Bidirectional mapping is not always wrong. It can be appropriate when both sides are genuinely part of the business model, relationship counts are bounded, and the application routinely needs to navigate from both ends within the same use case.

Before adding an inverse field, consider:

1. Do both sides need to exist in the object graph of the same operation?
2. How large can the number of direct relationships grow?
3. Do relationships need to be updated from both sides, or is only reverse querying needed?
4. Is read depth clearly defined?
5. Does the API return entities directly and risk serializing circular references?

If only one feature needs the reverse direction, a Cypher query or dedicated projection is usually the simpler choice. If bidirectional mapping is genuinely needed, clearly designate which side owns relationship updates, bound the read depth, and test cyclic graph cases as well.

## 8. Design checklist

Before finalizing an entity with relationships, verify:

- Every `@Relationship` field has a clear access purpose and matches the direction in the data model.
- No inverse field is declared solely for the convenience of a single query.
- Read operations use a fetch depth aligned with the amount of data required.
- Reverse-direction queries use explicit directed Cypher patterns with parameterized inputs.
- Large lists are filtered, bounded, and return only needed fields.
- APIs use projections or DTOs when the full entity is not needed.
- Tests cover nodes with zero relationships, nodes with many relationships, and cyclic graphs.

Designing relationships intentionally helps SDN map the exact slice of the graph a use case needs. Neo4j retains the flexibility to query from either side of a relationship, while the Java application loads and returns only the data suited to the feature at hand.
