# Synchronizing Relationships from Object Graph State

In Spring Data Neo4j (SDN), an entity can declare `@Relationship` fields to represent related nodes. When saving an entity, SDN uses the object graph along with mapping metadata to write nodes and relationships within the operation's scope. Therefore, a relationship collection in Java should be understood as part of the graph state that the application intends to maintain.

The key is to distinguish saving the state of an object graph from updating a single relationship. If a collection is treated as the full state of the relationships while the entity was only partially loaded, saving can produce unintended results. This lesson covers how to synchronize additions, removals, and replacements of relationships, and how to choose explicit Cypher when you do not have the complete graph.

## 1. Stored Graph and Object Graph in Java

Suppose a project team has multiple members. In Neo4j, the graph is represented by nodes and relationships:

~~~text
(Team)-[:HAS_MEMBER]->(Person)
~~~

An SDN entity can describe the team's members:

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

import java.util.HashSet;
import java.util.Set;

@Node("Team")
public class Team {
    @Id
    private String id;

    private String name;

    @Relationship(type = "HAS_MEMBER", direction = Relationship.Direction.OUTGOING)
    private Set<Person> members = new HashSet<>();

    public void addMember(Person person) {
        members.add(person);
    }

    public void removeMember(Person person) {
        members.remove(person);
    }

    public void replaceMembers(Set<Person> newMembers) {
        members = new HashSet<>(newMembers);
    }

    // Constructors, getters, and setters omitted.
}
~~~

In the database, each member is connected to the team by a separate relationship. In Java, `members` is the collection of `Person` nodes that SDN maps from those relationships. The collection is not a list property stored as a single value on the `Team` node.

The object graph is the shape of data loaded into memory. It may contain the root node, related nodes, and relationship properties within the scope loaded by the read operation. The graph in the database can be many times larger than the current object graph.

## 2. How `save()` Synchronizes Relationship State

When saving an entity with `@Relationship` fields, SDN uses those fields to determine the relationships belonging to the mapped graph for that save operation. When a collection is fully loaded and used as the entity's relationship state, adding or removing elements and calling `save()` synchronizes the corresponding changes to Neo4j.

Example of adding a member:

~~~java
Team team = teamRepository.findById(teamId)
    .orElseThrow();
Person person = personRepository.findById(personId)
    .orElseThrow();

team.addMember(person);
Team saved = teamRepository.save(team);
~~~

After saving, the graph has a `HAS_MEMBER` relationship from `Team` to `Person`. Use the entity returned by `save()` when you need state updated by SDN, such as framework-managed IDs or versions.

The same applies when removing a member from a fully loaded collection:

~~~java
team.removeMember(person);
teamRepository.save(team);
~~~
When the collection represents the full relationship state within the mapping scope, removing an element from the collection can correspond to deleting the relationship from the graph. Therefore, removing from a collection is a meaningful persistence change, not merely a Java-side UI adjustment.

Do not call `save()` with a newly instantiated entity containing only an ID and an empty collection if the intention is just to update the team's name. Such an object lacks the existing relationships that the save operation may need to preserve. Read the entity along with its managed relationships, or use a simple property-update query if you only want to rename it.

## 3. Adding, Removing, and Replacing a Collection

These three operations have different semantics and must be expressed clearly in your business API.

| Operation | Meaning | Verify Before Saving |
| --- | --- | --- |
| Add an element | Create a new relationship if not already present per model rules | Source and target nodes exist; whether duplicate relationships are allowed |
| Remove an element | Remove the relationship connecting to that target node | The exact relationship to delete has been identified |
| Replace collection | Set the desired relationships to the entire new set | The input collection represents the full state, not a page of data |

Example of replacing the entire member list:

~~~java
import java.util.HashSet;
import java.util.Set;

import org.springframework.transaction.annotation.Transactional;

@Transactional
public void replaceTeamMembers(String teamId, Set<String> personIds) {
    Team team = teamRepository.findById(teamId)
        .orElseThrow();

    Set<Person> members = new HashSet<>();
    personRepository.findAllById(personIds).forEach(members::add);

    if (members.size() != personIds.size()) {
        throw new IllegalArgumentException("One or more members do not exist");
    }

    team.replaceMembers(members);
    teamRepository.save(team);
}
~~~

This method clearly expresses that `personIds` is the complete list of desired members after the update. If `personIds` is empty, the team will have no members in the new state. This behavior is completely different from a request to add a single member.

For HTTP APIs, clearly separate commands that replace the entire collection from commands that add or remove a single element. A request containing an empty list can mean deleting all relationships if the endpoint has replace semantics; do not reuse the same payload for both meanings.

Do not rely on a `null` collection to implicitly mean "do not update relationships." Design explicit business commands such as `addMember`, `removeMember`, or `replaceMembers`, and verify whether the collection has been fully loaded before saving.

## 4. Do Not Synchronize from a Partially Read Object Graph

A read operation does not always load every relationship of a node. Mapping depth, custom queries, projections, filter conditions, and result limits can all leave the object graph with only partial data.

For example, the database has five members, but a read query only returns two members to display the first page. That two-element collection is not the full state of the team. If you use that collection to replace all relationships on save, the other three relationships can be lost.

Situations requiring special attention:

- Queries using `LIMIT`, `SKIP`, or filter conditions on relationships.
- Repositories returning projections or DTOs with only partial data.
- Entities loaded at a depth that excludes the relationships the use case intends to update.
- Objects held in memory for a long time while another transaction has modified the graph.
- The application creates a new entity with an existing ID without loading current relationship state.

Practical rule: only use a collection as replacement state when you know it was fully loaded for the relationship scope being managed. If you only need to add or remove a specific relationship, use a Cypher query targeting the exact pair of nodes and relationship.

## 5. Updating a Single Relationship with Cypher

When you do not want to load the entire collection, you can operate directly on the relationship. Example of adding a member:

~~~java
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface TeamRepository extends Neo4jRepository<Team, String> {

@Query("""
    MATCH (team:Team {id: $teamId})
    MATCH (person:Person {id: $personId})
    MERGE (team)-[:HAS_MEMBER]->(person)
    """)
void addMember(@Param("teamId") String teamId,
               @Param("personId") String personId);
}
~~~

Removing the relationship between a team and a person:

~~~java
@Query("""
    MATCH (team:Team {id: $teamId})
          -[membership:HAS_MEMBER]->
          (person:Person {id: $personId})
    DELETE membership
    """)
void removeMember(@Param("teamId") String teamId,
                  @Param("personId") String personId);
~~~

These methods can be placed in `TeamRepository` extending `Neo4jRepository<Team, String>`. Import `@Query` and `@Param` from Spring Data Neo4j / Spring Data Repository accordingly.

`MERGE` matches or creates the relationship pattern between the two nodes, so sequential calls with the same pattern reuse the existing relationship. If the model allows multiple relationships of the same type between the same two nodes, add distinguishing properties to the pattern or query condition. Do not treat `MERGE` alone as an absolute uniqueness constraint under all concurrency scenarios.

The `DELETE membership` query above deletes every `HAS_MEMBER` relationship matching the node pair. If you only want to delete one specific relationship record in a model with parallel edges, identify the relationship by a business ID or specific property.

## 6. Synchronizing Relationships with Properties

If a relationship carries its own data such as role, join date, or status, the collection should contain a class annotated with `@RelationshipProperties` rather than only target nodes.

~~~java
import java.time.LocalDate;

import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class Membership {
    @RelationshipId
    private Long id;

    private String role;

    private LocalDate joinedAt;

    private String status;

    @TargetNode
    private Person person;
}
~~~

In `Team`, declare the corresponding relationship:

Replace the `Set<Person> members` field from the opening example with the `memberships` field below:

~~~java
@Relationship(type = "HAS_MEMBER", direction = Relationship.Direction.OUTGOING)
private Set<Membership> memberships = new HashSet<>();
~~~

When synchronizing this collection, the application manages not only whether a person belongs to the team, but also the state of each membership. Changing `role` on an element updates the relationship property; removing an element from the collection can mean deleting the relationship; adding a new element can create a new relationship.

`@RelationshipId` is an internal identifier used by SDN to recognize a mapped relationship. If the business domain needs to preserve membership history or stable identifiers, add a separate business property and design explicit lifecycle rules. Do not delete and recreate a relationship if doing so would lose historical data that must be preserved.

## 7. Transactions and Concurrent Updates

Reading entities, checking conditions, modifying collections, and saving should generally reside in a single transaction if they form an atomic business operation:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TeamService {
    private final TeamRepository teamRepository;
    private final PersonRepository personRepository;

    public TeamService(TeamRepository teamRepository,
                      PersonRepository personRepository) {
        this.teamRepository = teamRepository;
        this.personRepository = personRepository;
    }

    @Transactional
    public void addMember(String teamId, String personId) {
        Team team = teamRepository.findById(teamId)
            .orElseThrow();
        Person person = personRepository.findById(personId)
            .orElseThrow();

        team.addMember(person);
        teamRepository.save(team);
    }
}
~~~

Transactions ensure persistence operations participate in the same unit of work, but they do not automatically resolve all logical conflicts. Two requests can read the same stale collection and write different states. For entities with `@Version`, SDN can apply optimistic locking on mapping-managed entity saves. With custom Cypher, you must explicitly include version conditions or concurrency control mechanisms in the query if the business domain requires it.

In particular, `@Version` on a node does not automatically turn custom relationship-writing Cypher queries into optimistic-locking operations. If a query updates relationships directly, define how to check versions or appropriate business locks.

## 8. Distinguishing Graph State Saves from Business Commands

Some use cases fit loading an entity, modifying its collection, and calling `save()`. For example, an admin screen lets users edit the entire member list of a team and the backend has loaded that full list.

Other use cases fit explicit business commands better:

- Adding a member to a team that has thousands of members.
- Removing a membership identified by its own code.
- Changing the status of a single relationship without loading the entire team.
- Counting members or checking existence without constructing an object graph.

In these cases, targeted Cypher updates usually reduce the amount of data read and make the scope of change explicit. You can use `Neo4jClient` or repository `@Query` methods depending on the needs of the operation.

## 9. Testing Object Graph Synchronization

You should verify both the Java state after saving and the actual graph in Neo4j:

1. **Create relationship:** add a `Person` to `Team.members`, save, and confirm the `HAS_MEMBER` relationship exists.
2. **Delete relationship:** remove a member from a full collection, save, and confirm the corresponding relationship is gone.
3. **Replace collection:** supply a complete new set of members and confirm the graph contains only the expected relationships.
4. **Incomplete collection:** read a partial list, then verify the application does not use that partial list to replace all relationships.
5. **Relationship properties:** change `role` or `status` and confirm the property on the right relationship is updated.
6. **Concurrency:** simulate two transactions modifying relationships concurrently and confirm conflict rules are enforced.

You can inspect the graph with a query:

~~~cypher
MATCH (team:Team {id: $teamId})-[r:HAS_MEMBER]->(person:Person)
RETURN count(r) AS membershipCount,
       collect(person.id) AS memberIds
~~~

When comparing lists, sort the results or compare as sets of IDs rather than relying on Neo4j's default ordering.

## 10. Self-Check Exercises

1. What does `Team.members` represent in the object graph, and how does Neo4j store that data?
2. When can removing an element from a collection lead to deleting a relationship in the database?
3. Why should you not replace a full collection with a paginated result that used `LIMIT`?
4. When should you use `save(team)` versus Cypher to add or remove a single relationship?
5. How does `@RelationshipProperties` change the way a collection represents relationships?
6. Why does `@Version` on an entity not automatically protect all custom Cypher queries?

After completing this lesson, you should understand how SDN synchronizes relationships from the object graph, how to distinguish updating full relationship state from a narrowly scoped write command, and how to protect the graph when an entity is partially loaded or updated concurrently by multiple transactions.
