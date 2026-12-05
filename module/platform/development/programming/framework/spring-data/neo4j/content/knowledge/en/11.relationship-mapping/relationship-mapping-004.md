# Mapping multiple relationships with List or Set

This lesson belongs to the **Relationship Mapping** chapter of the **SPRING_DATA_NEO4J** module. In a graph model, a node often links to many other nodes: a team has many members, an author writes many articles, a customer places many orders. Spring Data Neo4j maps these relationships into collection properties on an entity, most commonly `List` and `Set`.

Choosing the collection type affects how the application represents and manipulates data after reading from Neo4j. `List` keeps elements in a Java list structure; `Set` represents a collection of distinct elements according to the object's `equals()` and `hashCode()` rules. Both can be used to map multiple relationships, but they do not change the direction or type of relationships in the graph, nor do they automatically create uniqueness constraints in the database.

## 1. Multi-element relationships in the graph

In Neo4j, a relationship connects a source node to a target node. A node can have multiple outgoing or incoming relationships of the same type. For example, a `Team` has many members:

```text
(Team:Platform)
   ├──[:HAS_MEMBER]──> (Person:An)
   ├──[:HAS_MEMBER]──> (Person:Bình)
   └──[:HAS_MEMBER]──> (Person:Chi)
```

When mapping from `Team`, the `members` property can be `List<Person>` or `Set<Person>`. Each element represents a target node connected by a `HAS_MEMBER` relationship.

Spring Data Neo4j identifies the relationship via `@Relationship`. The two important pieces of information are:

- `type`: the name of the relationship type in Neo4j, for example `HAS_MEMBER`.
- `direction`: the relationship direction relative to the node containing the property. `OUTGOING` means the relationship leaves the current node; `INCOMING` means the relationship enters the current node.

If `direction` is omitted, the default is `OUTGOING`. Declare it explicitly when the model has multiple relationships or when direction carries business meaning.

## 2. Mapping multiple target nodes with List

Use `List<T>` when the application needs an iterable list representation, needs index-based operations, or wants to maintain an in-memory processing order. For example:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Team")
public class Team {

    @Id
    private String id;

    private String name;

    @Relationship(
        type = "HAS_MEMBER",
        direction = Relationship.Direction.OUTGOING
    )
    private List<Person> members = new ArrayList<>();
}
```

The target node can be mapped as a separate entity:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private String id;

    private String name;
}
```

With the entity above, `team.getMembers()` returns the list of members to which the current `Team` has an outgoing `HAS_MEMBER` relationship. The application can add, remove, or iterate over elements in the collection before saving the aggregate.

`List` allows a Java object to appear multiple times in the list. However, the order of relationships in Neo4j is not guaranteed simply because the entity property is of type `List`. A graph database does not store an inherent natural order for relationships of the same type. When reading data, if business ordering matters, represent the sorting criteria explicitly and query with `ORDER BY`.

## 3. Mapping multiple target nodes with Set

Use `Set<T>` when the Java model requires each target node to appear only once in the collection. For example:

```java
import java.util.HashSet;
import java.util.Set;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Team")
public class Team {

    @Id
    private String id;

    private String name;

    @Relationship(
        type = "HAS_MEMBER",
        direction = Relationship.Direction.OUTGOING
    )
    private Set<Person> members = new HashSet<>();
}
```

`Set` eliminates elements considered duplicates according to the element class's `equals()` and `hashCode()`. Therefore, the `Person` entity must have proper equality rules. If two `Person` objects represent the same node but lack identity-based equality, `HashSet` may keep both objects. Conversely, if equality is defined by ID, two objects with the same ID are treated as one element.

You should not automatically use `Set` solely to "prevent duplicate relationships" in Neo4j. `Set` only applies set semantics in Java. It does not create a unique constraint on relationships, does not prevent another client from creating additional relationships, and does not guarantee that the graph data does not contain multiple edges of the same type between the same two nodes.

In addition, `HashSet` does not guarantee iteration order. `LinkedHashSet` can preserve insertion order in memory, but it does not make relationship order in the database persistent. When explicit ordering is needed, store a sorting property and query with `ORDER BY`.

## 4. Comparing List and Set

| Criterion | `List<T>` | `Set<T>` |
|---|---|---|
| Duplicate elements in collection | Allowed | Removes equal elements according to Java equality |
| Index-based access | Yes | No |
| In-memory ordering | Ordered by list | Depends on implementation; `HashSet` does not guarantee order |
| Suitable when | A list, positional processing, or keeping duplicate entries is needed | A unique set of target nodes based on equality rules is needed |
| Conditions to watch | Read order from the graph must be determined by the query | `equals()` and `hashCode()` must be designed properly |
| Uniqueness constraint in Neo4j | Not created | Not created |

Choosing the collection type should derive from domain semantics. If a team has many members and each person should only appear once in the member list, `Set<Person>` can express that intent cleanly. If the application needs to keep individual references or process by position, `List` is more convenient, though position must be explicitly modeled if it has to persist across writes and reads.

## 5. Distinguishing between target nodes and relationships

A collection of type `List<Person>` or `Set<Person>` primarily represents the target nodes associated with the current node. If the relationship only serves as a link and carries no data of its own, this mapping is usually sufficient.

In many business domains, the relationship itself also has properties: join date, role, status, score, or position. In that case, map the relationship as a dedicated class using `@RelationshipProperties`. Each collection element then represents a specific relationship rather than just the target node.

For example, a team may have multiple records of a person joining across different phases or roles:

```text
(Team)-[:HAS_MEMBER {role: 'LEAD', joinedAt: 2024-01-10}]->(Person:An)
(Team)-[:HAS_MEMBER {role: 'REVIEWER', joinedAt: 2025-03-01}]->(Person:An)
```

Both relationships connect `Team` with `Person:An`, yet carry different meanings and properties. A `Set<Person>` cannot fully represent these two memberships because it only retains target nodes based on `Person` equality.

## 6. Using List or Set with RelationshipProperties

Declare the class representing the relationship:

```java
import java.time.LocalDate;

import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class Membership {

    @RelationshipId
    private Long relationshipId;

    private String role;

    private LocalDate joinedAt;

    @TargetNode
    private Person person;
}
```

`@RelationshipProperties` marks the class holding the relationship's properties. `@TargetNode` identifies the node at the other end of the relationship. `@RelationshipId` is persistence-managed relationship identity metadata; do not assign this value manually or use it as a public business ID.

In `Team`, map the collection of relationships:

```java
@Relationship(
    type = "HAS_MEMBER",
    direction = Relationship.Direction.OUTGOING
)
private List<Membership> memberships = new ArrayList<>();
```

Then each `Membership` element holds a target `Person` along with the `role` and `joinedAt` of that specific relationship. `List<Membership>` is suitable if you need to retain each individual relationship, even when multiple relationships connect the same pair of nodes.

`Set<Membership>` can be used when the domain truly requires a unique set of relationships. However, `Membership`'s `equals`/`hashCode` must be defined using a stable business key. Do not rely on the Neo4j-assigned `relationshipId` if it does not exist yet on creation or may change during persistence. When no clear equality rule exists, `List<Membership>` is usually the more straightforward choice.

## 7. When to use List, Set, or a relationship entity?

| Domain requirement | Mapping to consider | Reason |
|---|---|---|
| A team has members, no properties on the edge | `Set<Person>` | Represents a unique set of members based on node equality |
| An article has multiple tags and needs list operations | `List<Tag>` or `Set<Tag>` depending on domain rules | Choose based on whether duplicates are allowed and ordering is needed |
| An order has multiple line items, each with quantity and price | `List<OrderLine>` with `@RelationshipProperties`, or model line items as nodes if they have an independent lifecycle | Properties belong to each link/line item |
| The same pair of nodes has multiple distinct relationships | `List<RelationshipProperties>` | Each element represents an independent relationship |
| Persistent order is needed, such as playlist position | Relationship properties with `position`, queried with `ORDER BY position` | Order is business data stored explicitly |

Do not choose `Set` solely because it is assumed to perform better than `List`. Collection size, how equality is defined, the number of relationships, and actual queries are the factors to evaluate. Measure performance with representative data instead of assuming one collection interface is always faster.

## 8. Querying collections with repositories and Cypher

Spring Data Neo4j can map collections via the entity graph when a repository loads the root node. If you need to filter or sort related nodes based on specific conditions, you can use `@Query` with Cypher.

Example fetching active members of a team, sorted by name:

```java
import java.util.List;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (team:Team {id: $teamId})-[:HAS_MEMBER]->(person:Person)
        WHERE person.active = true
        RETURN person
        ORDER BY person.name
        """)
    List<Person> findActiveMembers(
        @Param("teamId") String teamId
    );
}
```

Here, `ORDER BY person.name` determines the result order of the query. If `ORDER BY` is omitted, Neo4j makes no guarantee about the returned order. Having the method return `List<Person>` is only the Java-side collection type; it does not automatically sort results by name.

If a query returns relationship properties, it must return the columns and structure that Spring Data Neo4j's mapping can map into the corresponding relationship class. For complex queries, verify the mapping with integration tests rather than assuming every `RETURN` shape is automatically converted into an entity graph.

## 9. Updating collections and aggregate boundaries

When saving a root entity through a repository or template, Spring Data Neo4j processes the relationships represented in the entity graph according to its mapping metadata. Therefore, determine whether the collection holds all relationships to be managed or only a filtered subset of results.

For example, if a service only loads active members via a custom query and assigns that list to `team.members`, do not assume that list represents all `HAS_MEMBER` relationships. Saving the aggregate after a filtered query can cause unintended relationship changes if the collection is treated as the full aggregate state.

Some helpful principles:

1. Choose a root node (aggregate root) responsible for managing the lifecycle of the relationship collection.
2. When loading an aggregate for updates, fetch all relationships within the scope that the operation will modify.
3. Do not use a collection containing only paginated or filtered results as the complete state for saving the aggregate.
4. For adding/removing individual relationships, consider dedicated parameterized Cypher statements instead of loading and rewriting the entire graph.
5. Wrap multi-step update operations in a transaction when they must succeed or roll back together.

Example adding a member with Cypher:

```java
neo4jClient.query("""
        MATCH (team:Team {id: $teamId})
        MATCH (person:Person {id: $personId})
        MERGE (team)-[:HAS_MEMBER]->(person)
        """)
    .bind(teamId).to("teamId")
    .bind(personId).to("personId")
    .run();
```

`MERGE` in this example ensures no extra relationship matching the specified pattern is created if that pattern already exists at execution time. It is not a general uniqueness constraint for all concurrent operations; if uniqueness is a critical rule, design appropriate data constraints and control transactions/concurrency.

## 10. Equality, hashCode, and object graph cycles

With `Set`, deduplication behavior depends directly on `equals()` and `hashCode()`. An entity should have stable equality rules for as long as it resides in a collection. Avoid using mutable fields such as `name`, `status`, or other relationship collections as part of the hash code.

Do not let `equals()` or `hashCode()` traverse full bidirectional relationships. For example, `Team` holds `Person`, and `Person` holds `Team`; if both classes' equality methods traverse each other, this can cause recursion, stack overflow, or poor performance. Annotations like Lombok's `@Data` that generate `equals`/`hashCode` from many fields may be unsuitable for entity graphs with bidirectional relationships.

One approach is to define equality by an immutable application ID. If the ID is only generated after saving, establish rules for new entities without an ID yet, or choose `List` until a stable business key is available. Do not use Neo4j's internal ID as a public identity solely for convenience in implementing equality.

## 11. Testing collection mappings

Test both the graph structure and the entity results using integration tests with the Neo4j test harness or Testcontainers. A basic test suite may include:

1. Create a `Team` with multiple `Person` entities and save via the repository.
2. Read the `Team` back and verify the element count in the `List` or `Set`.
3. Inspect the relationship direction with Cypher to ensure relationships go from the root node to the target node as designed.
4. For `Set`, test `equals`/`hashCode` of objects representing the same node.
5. Create two relationships connecting the same pair of nodes with different properties; verify `List<Membership>` preserves each relationship.
6. If order is required, verify that a query with `ORDER BY` returns the expected order.
7. Test collection update operations within a transaction, especially when the collection was previously loaded via a filtered query.

## 12. Selection guidelines

- Use `List<T>` when a Java list is needed, equal elements may occur, or positional operations are required.
- Use `Set<T>` when the domain clearly defines a unique set of target nodes and `equals`/`hashCode` are implemented stably.
- Do not infer storage order from `List`; use a sort property and `ORDER BY` when order matters.
- Use `@RelationshipProperties` when each relationship has its own properties or when multiple relationships between the same pair of nodes must be distinguished.
- Do not treat `Set` or `MERGE` as a substitute for database uniqueness constraints and concurrency strategies.
- Only save aggregates from complete collections; treat filtered/paginated collections as read-only projections.

`List` and `Set` are Java-layer choices for representing multiple relationships. To map accurately, start by asking whether the domain needs a set of target nodes or a set of independent relationships. When an edge has properties, can repeat between the same two nodes, or has its own lifecycle, represent the edge with a `@RelationshipProperties` class; when order matters, store the order as data and query it explicitly.
