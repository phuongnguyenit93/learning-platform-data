# `@RelationshipId` and Identifying Existing Relationships

In Neo4j, a relationship is an independent graph element connecting a source node to a target node. A relationship has a type, a direction, and can carry its own properties. When mapping a relationship with properties into a Java object with Spring Data Neo4j (SDN), the framework needs to identify the specific relationship read from the database so it can update or delete the right edge when saving the entity.

`@RelationshipId` marks the field holding the internal identifier of the relationship in a `@RelationshipProperties` model. SDN uses this identifier to track existing relationships during mapping and persistence. This is metadata for the data layer; the application should not treat this value as a business code or assign it manually.

## 1. Why Does a Relationship Need an Identifier?

A relationship in Neo4j can be described by its source node, target node, type, and properties. However, two nodes can be connected by multiple relationships of the same type, and even in the same direction. For example, two people can have multiple interactions or multiple contexts of a `KNOWS` relationship.

By looking only at the source node and target node, SDN cannot always distinguish two separate relationships between the same pair of nodes. Each relationship has its own internal identifier in Neo4j. When SDN reads a relationship into an object, `@RelationshipId` preserves that identifier so the framework recognizes which edge is being modified.

This is especially important for relationships with properties. When an attribute such as `note` or `since` changes, SDN needs to know which existing relationship must be updated. When a relationship is removed from a collection, the framework needs to identify which edge to delete according to the persistence model.

## 2. Distinguishing `@Id`, `@RelationshipId`, and `@TargetNode`

These three annotations serve different roles:

| Annotation | Where Used | Meaning |
|---|---|---|
| `@Id` | Node entity annotated with `@Node` | Identifies the node entity in the SDN model |
| `@RelationshipId` | Field of a `@RelationshipProperties` class | Internal identifier of the mapped relationship |
| `@TargetNode` | Field inside a `@RelationshipProperties` class | The target node that the relationship points to |

`@RelationshipId` does not replace `@TargetNode`: one field indicates which specific relationship is being tracked, while the other holds the entity at the target end. Nor does it replace `@Relationship` on the source node, because `@Relationship` specifies the type and direction of the relationship in the model.

## 3. Declaring a Relationship with Properties

When a relationship carries its own data, declare a class annotated with `@RelationshipProperties`. This class has a `@RelationshipId` field and a `@TargetNode` field.

Example modeling two people with a `KNOWS` relationship, where the edge stores when they met and a note:

```java
import java.time.LocalDate;

import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class Friendship {

    @RelationshipId
    private Long id;

    @TargetNode
    private Person person;

    private LocalDate since;
    private String note;

    protected Friendship() {
    }

    public Friendship(Person person, LocalDate since, String note) {
        this.person = person;
        this.since = since;
        this.note = note;
    }

    public Long getId() {
        return id;
    }

    public Person getPerson() {
        return person;
    }

    public LocalDate getSince() {
        return since;
    }

    public String getNote() {
        return note;
    }

    public void setNote(String note) {
        this.note = note;
    }
}
```

The source node declares the relationship collection using `@Relationship`:

```java
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Person")
public class Person {

    @Id
    @GeneratedValue
    private Long id;

    private String name;

    @Relationship(type = "KNOWS", direction = Relationship.Direction.OUTGOING)
    private List<Friendship> friendships = new ArrayList<>();

    protected Person() {
    }

    public Person(String name) {
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public List<Friendship> getFriendships() {
        return friendships;
    }

    public void addFriendship(Person person, LocalDate since, String note) {
        friendships.add(new Friendship(person, since, note));
    }
}
```

In this example, each `Friendship` element represents a `KNOWS` relationship going from the current `Person` to another `Person`. `since` and `note` are relationship properties. `person` is the target node. `id` is the internal identifier managed by Neo4j/SDN when the relationship is saved.

When using this code, the `Person` class needs to import `java.time.LocalDate` just like `Friendship`. In a real project, each public class can be placed in its own Java file.

## 4. New Relationships and Existing Relationships

Before saving, a new `Friendship` object does not yet have a relationship identifier assigned by Neo4j. After saving and reading back from the graph, SDN can populate the internal identifier into the `id` field annotated with `@RelationshipId`.

The process can be visualized as follows:

```mermaid
flowchart TD
    A[Create new Friendship] --> B[id not yet assigned]
    B --> C[Save Person via repository]
    C --> D[Neo4j creates relationship]
    D --> E[SDN reads saved relationship]
    E --> F[Relationship has @RelationshipId]
    F --> G[Track existing edge on update]
```

When SDN reads an existing relationship, the `@RelationshipId` field holds the identifier that the framework uses to recognize that exact relationship. When modifying a property on the relationship object and saving the source entity again, SDN has the identity needed to update the relationship that was read.

Do not manually assign a value to the `@RelationshipId` field when creating a new relationship. Let SDN and Neo4j manage this field. If the application needs a relationship code with business meaning, declare a separate property, such as `referenceCode` or `externalKey`, with appropriate generation and uniqueness rules.

## 5. Updating Properties of an Existing Relationship

Suppose a person already has a `KNOWS` relationship with another person and the application needs to update the note on the relationship. A service can read the source entity, modify the corresponding relationship object, and save the entity again:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class FriendshipService {

    private final PersonRepository people;

    public FriendshipService(PersonRepository people) {
        this.people = people;
    }

    @Transactional
    public void updateNote(Long personId, Long friendId, String note) {
        Person person = people.findById(personId)
            .orElseThrow(() -> new IllegalArgumentException("Person not found"));

        Friendship friendship = person.getFriendships().stream()
            .filter(link -> link.getPerson().getId().equals(friendId))
            .findFirst()
            .orElseThrow(() -> new IllegalArgumentException("Friendship not found"));

        friendship.setNote(note);
        people.save(person);
    }
}
```

Here, the service works with the relationship object mapped by SDN from existing data. The `@RelationshipId` field on that object is preserved during the update so SDN identifies the edge to write.

The example filtering by `friendId` assumes there is only one matching relationship between the two people. If the model allows multiple `KNOWS` relationships between the same pair of nodes, add business criteria to select the right relationship object, such as interaction type or reference code. Do not use `@RelationshipId` as a business criterion to select a relationship.

## 6. Deleting One Relationship While Keeping Others

When relationships are managed in a collection on the source entity, removing a relationship object from the collection and saving the source entity is one way to express a graph change through SDN. The framework relies on metadata and the read relationship identifier to determine which edge to remove.

```java
@Transactional
public void removeFriendship(Long personId, Long friendId) {
    Person person = people.findById(personId)
        .orElseThrow(() -> new IllegalArgumentException("Person not found"));

    person.getFriendships().removeIf(
        link -> link.getPerson().getId().equals(friendId)
    );

    people.save(person);
}
```

The snippet above also assumes you want to remove all relationships in the collection whose target ID equals `friendId`. If there are multiple edges between the same two nodes and you only want to delete one edge, identify the specific relationship object using an appropriate business property before removing it.

Deleting a relationship does not mean deleting the target node. The referenced `Person` node can still exist and remain connected to other nodes. This is an important point when working with graphs: relationships and nodes have independent lifecycles.

## 7. Multiple Relationships Between the Same Pair of Nodes

Neo4j allows multiple relationships connecting the same pair of nodes. For example, two people can have multiple `KNOWS` edges created in different contexts. If the application stores multiple `Friendship` objects, each object is tracked by SDN as a separate relationship.

```cypher
MATCH (a:Person {name: 'An'}), (b:Person {name: 'Binh'})
CREATE (a)-[:KNOWS {context: 'work'}]->(b)
CREATE (a)-[:KNOWS {context: 'community'}]->(b)
RETURN a, b;
```

The two edges above have the same source, target, and type, but different `context` properties. When modeling with relationship properties, each edge needs a corresponding object and its own identifier. `@RelationshipId` helps SDN distinguish existing relationships when mapping and writing back to the graph.

If the business needs to find a specific edge, use a business-meaningful property such as `context`, `since`, or `referenceCode` to select it. The internal relationship ID is only a persistence detail.

## 8. Limitations and Notes When Using `@RelationshipId`

- Only declare `@RelationshipId` in a relationship properties class managed by SDN; do not use it in place of `@Id` on a node entity.
- Do not generate or modify the internal ID value yourself. Let the framework manage this value during reads and writes.
- Do not expose the internal relationship ID in public URLs, API contracts, or data synchronized between systems.
- Do not assume the internal ID is a durable business identifier across exports/imports, deleting and recreating relationships, or data migrations between environments.
- If you need a stable relationship code, declare a separate property on the `@RelationshipProperties` class and clearly define rules for generation, lookup, and uniqueness.
- `@RelationshipId` does not define type or direction. Those two details belong to the `@Relationship` declaration on the source node.
- For relationships without their own properties, you can model a collection of target nodes directly with `@Relationship`; there is no need to create a relationship properties class just to hold an internal ID.

## 9. Common Pitfalls

| Mistake | Consequence | How to Handle |
|---|---|---|
| Using `@Id` in a relationship properties class instead of `@RelationshipId` | Identifier metadata does not match the relationship's role | Use `@RelationshipId` for relationship identification |
| Assigning an ID manually when creating a new relationship | Interferes with persistence metadata managed by SDN | Leave the ID field unassigned when creating a new relationship |
| Using the relationship ID as a business code | Couples to Neo4j internal details | Create a separate business property |
| Relying only on source and target to identify an edge | May pick the wrong one when multiple edges exist between the same two nodes | Filter by business attributes or the context of the relationship |
| Deleting the target node when only intending to remove a relationship | Removes the node and may affect other relationships | Only remove the relationship from the collection or delete the edge with an appropriate operation |
| Forgetting `@TargetNode` in a relationship properties class | SDN does not know the entity at the target end of the relationship | Declare the target field with `@TargetNode` |

## 10. Self-Check

1. Why does SDN need an identifier for a relationship read from Neo4j?
2. How does `@RelationshipId` differ from `@Id` and `@TargetNode`?
3. When creating a new relationship, should the application manually assign a value to the `@RelationshipId` field?
4. If two nodes have multiple relationships of the same type and direction, what information should be used to select the right edge for business logic?
5. When removing a relationship object from a collection and saving the source entity, is the target node deleted as well?
6. If a stable relationship code is needed for integration with external systems, what kind of property should be designed?

`@RelationshipId` helps SDN recognize existing relationships in the graph so it can manage updates and deletions on the right edge. Keep it in the persistence layer, use `@TargetNode` to represent the target node, and use separate properties for any identifiers with business meaning.
