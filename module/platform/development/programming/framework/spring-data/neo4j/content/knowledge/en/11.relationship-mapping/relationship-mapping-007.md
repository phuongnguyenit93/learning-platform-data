# Adding, removing, or replacing links in a collection

In a graph model, a node often has multiple relationships of the same type. For example, a person can follow many other people, a team has many members, or an order contains many products. In Spring Data Neo4j, these links are typically mapped to a collection on the entity such as `List`, `Set`, or a collection of relationship properties classes.

When business state changes, the application needs to add a new link, remove a link, or replace the entire set of links. To perform these operations properly, you need to understand how a Java collection represents relationship state, how `save` synchronizes that state to Neo4j, and the risks of saving a partially loaded entity.

## 1. Mapping multiple links to a collection

Suppose a social network application has a follow relationship between users. A person can follow many other people, represented by a directed `FOLLOWS` relationship:

```text
(Person)-[:FOLLOWS]->(Person)
```

In the entity, declare the collection using `@Relationship`:

```java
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

    private String personKey;
    private String name;

    @Relationship(type = "FOLLOWS", direction = Relationship.Direction.OUTGOING)
    private List<Person> following = new ArrayList<>();

    public Long getId() {
        return id;
    }

    public String getPersonKey() {
        return personKey;
    }

    public String getName() {
        return name;
    }

    public List<Person> getFollowing() {
        return following;
    }
}
```

The `following` field maps outgoing relationships from the current `Person` node. Each element in the collection is the target node of a `FOLLOWS` relationship. For example, if An follows Bình and Chi, the graph has two edges:

```text
(An)-[:FOLLOWS]->(Bình)
(An)-[:FOLLOWS]->(Chi)
```

`direction = OUTGOING` describes the direction from the current entity to the elements in the collection. If you want to map relationships entering the current node, use `Relationship.Direction.INCOMING`. This direction is the relationship direction in the graph, not the insertion order of elements in the collection.

## 2. Adding a link

Suppose An needs to follow a new person. The service reads both entities, adds the target node to the collection, and saves the source entity:

```java
public interface PersonRepository extends Neo4jRepository<Person, Long> {
    Optional<Person> findByPersonKey(String personKey);
}
```

```java
@Service
public class FollowService {

    private final PersonRepository personRepository;

    public FollowService(PersonRepository personRepository) {
        this.personRepository = personRepository;
    }

    @Transactional
    public void follow(String sourceKey, String targetKey) {
        Person source = personRepository.findByPersonKey(sourceKey)
            .orElseThrow(() -> new IllegalArgumentException("Follower not found"));

        Person target = personRepository.findByPersonKey(targetKey)
            .orElseThrow(() -> new IllegalArgumentException("Target user not found"));

        boolean alreadyFollowing = source.getFollowing().stream()
            .anyMatch(person -> targetKey.equals(person.getPersonKey()));

        if (!alreadyFollowing) {
            source.getFollowing().add(target);
            personRepository.save(source);
        }
    }
}
```

When saving `source`, Spring Data Neo4j maps the `following` collection into `FOLLOWS` relationships. Checking before adding allows the service to clearly enforce the rule against creating duplicate links by business key. `@Transactional` groups the read and write operations into one unit of work.

Semantically equivalent Cypher example:

```cypher
MATCH (source:Person {personKey: $sourceKey})
MATCH (target:Person {personKey: $targetKey})
MERGE (source)-[:FOLLOWS]->(target)
```

`MERGE` is suitable when you want to create a link if it does not exist yet. If using a collection and `save`, ensure Java logic does not add duplicate elements and the collection state accurately reflects the links to be maintained.

## 3. Removing a link

For An to stop following Bình, remove Bình from the collection and save An again:

```java
@Transactional
public void unfollow(String sourceKey, String targetKey) {
    Person source = personRepository.findByPersonKey(sourceKey)
        .orElseThrow(() -> new IllegalArgumentException("Follower not found"));

    boolean removed = source.getFollowing().removeIf(
        person -> targetKey.equals(person.getPersonKey())
    );

    if (removed) {
        personRepository.save(source);
    }
}
```

After saving, the corresponding link in the collection is synchronized according to the entity state. This operation only removes the `FOLLOWS` relationship between the two nodes. The `Person` node representing Bình still exists and Bình's other relationships remain intact.

You can visualize the operation at the Cypher level:

```cypher
MATCH (source:Person {personKey: $sourceKey})
      -[r:FOLLOWS]->
      (target:Person {personKey: $targetKey})
DELETE r
```

`DELETE r` deletes the matched relationship. Do not use `DETACH DELETE target` when you only want to remove a link, because that command deletes the target node along with all relationships attached to it.

## 4. Replacing the entire collection

Some business operations need to replace the entire set of links, such as an administrator updating a team's member list or a user re-selecting their entire list of interests. In that case, the new collection must represent the final desired state.

Example adding a method to replace the list by business key:

```java
public void replaceFollowing(List<Person> newFollowing) {
    following.clear();

    if (newFollowing != null) {
        for (Person candidate : newFollowing) {
            boolean exists = following.stream()
                .anyMatch(person -> person.getPersonKey().equals(candidate.getPersonKey()));

            if (!exists) {
                following.add(candidate);
            }
        }
    }
}
```

The service calls the method and then saves the entity:

```java
@Transactional
public void replaceFollowing(String sourceKey, List<String> targetKeys) {
    Person source = personRepository.findByPersonKey(sourceKey)
        .orElseThrow(() -> new IllegalArgumentException("User not found"));

    List<Person> targets = personRepository.findAllByPersonKeyIn(targetKeys);

    if (targets.size() != targetKeys.stream().distinct().count()) {
        throw new IllegalArgumentException("List contains non-existent users");
    }

    source.replaceFollowing(targets);
    personRepository.save(source);
}
```

In the example, declare the appropriate query method on the repository:

```java
List<Person> findAllByPersonKeyIn(Collection<String> personKeys);
```

Upon replacement, old links no longer in the target collection are removed from the persisted relationship state; new links are created. A user node is not deleted merely because it is no longer present in the collection.

Do not call a replace method when the intent is only to add one element. Clearly distinguish the three business commands: add a link, remove a link, and replace the entire list. A clear API prevents accidentally deleting many relationships.

## 5. Considerations for collections and entity state

A Java collection is the state representation that the application hands to Spring Data Neo4j when saving an entity. Therefore, collections must be managed intentionally.

### Avoid saving a partially loaded entity

When working with a relationship collection, you must know whether the current collection has been fully loaded or is only a partial result. If an entity is manually constructed, derived from a projection, or loaded by a custom query returning only a subset of relationships, saving that entity can leave relationship state in the database in an unintended condition.

Risk example: An follows 100 people, but a custom query only loads the first 5 into `following`. If that partial entity is treated as the complete state and saved, the remaining 95 links may be dropped from the synchronized relationship set.

To update safely:

- Load the entity together with the relationship collection to be modified using an appropriate fetch strategy.
- Only use a partial collection for read purposes when there is no intent to save that entity back.
- Use projections/DTOs for queries returning trimmed data, instead of converting DTOs into entities and calling `save`.
- If you only need to add or delete a single edge in a large graph, consider a dedicated Cypher statement to manipulate that specific relationship.

### Choosing List or Set

| Collection | Characteristics | Points to watch |
|---|---|---|
| `List<T>` | Preserves in-memory order and allows duplicate elements | Must check for duplicates manually; Java list order does not automatically become relationship order in Neo4j. |
| `Set<T>` | Represents a unique set of elements by `equals`/`hashCode` | Needs a stable equality implementation; new entities without an ID yet can cause issues if relying on auto-generated IDs. |

Neo4j does not guarantee a natural ordering of relationships. If business rules require ordering such as member position, workflow step order, or product order, store a `position` on the relationship or an appropriate property and query with `ORDER BY`.

If using `Set`, avoid relying on a `hashCode` that changes after an entity receives an auto-generated ID. A stable business key can serve as the basis for `equals`/`hashCode`, provided that key is guaranteed unique and immutable.

## 6. Relationships with their own properties in a collection

When a link carries its own data, such as member role or follow timestamp, do not simply use a collection of target nodes because there will be no explicit place to map properties on the relationship. Spring Data Neo4j supports `@RelationshipProperties` and `@TargetNode`.

For example, a team has many members, and each `HAS_MEMBER` relationship carries a role and join date:

```java
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@Node("Team")
public class Team {
    @Id
    private String teamKey;

    @Relationship(type = "HAS_MEMBER", direction = Relationship.Direction.OUTGOING)
    private List<TeamMembership> memberships = new ArrayList<>();
}

@RelationshipProperties
public class TeamMembership {
    @TargetNode
    private Person member;

    private String role;
    private LocalDate joinedOn;
}
```

The `memberships` collection holds relationship objects rather than `Person` nodes directly. Each element identifies the target node via `@TargetNode` and the relationship properties such as `role` and `joinedOn`.

Adding a member now requires creating a `TeamMembership` object with the target node and relationship properties. Removing a member means removing the corresponding membership object from the collection. Replacing the collection replaces the set of memberships, including role and join date data.

If an individual identifier for the relationship is needed in complex operations, you can use the relationship ID mechanism supported by your Spring Data Neo4j version. Add it only when actually needed; for a simple relationship with properties, `@RelationshipProperties` and `@TargetNode` already express the model.

## 7. When should you update with direct Cypher?

Collection mapping is convenient when business logic works with an aggregate having a moderate number of relationships and needs to save entity state. However, if a node has hundreds of thousands of relationships, loading the entire collection just to add or remove a single edge can consume significant memory and time.

In that case, you can use dedicated Cypher via `Neo4jClient`:

```java
neo4jClient.query("""
    MATCH (source:Person {personKey: $sourceKey})
    MATCH (target:Person {personKey: $targetKey})
    MERGE (source)-[:FOLLOWS]->(target)
    """)
    .bind(sourceKey).to("sourceKey")
    .bind(targetKey).to("targetKey")
    .run();
```

To remove an edge:

```java
neo4jClient.query("""
    MATCH (source:Person {personKey: $sourceKey})
          -[r:FOLLOWS]->
          (target:Person {personKey: $targetKey})
    DELETE r
    """)
    .bind(sourceKey).to("sourceKey")
    .bind(targetKey).to("targetKey")
    .run();
```

Direct Cypher only affects the matched relationship. However, an entity residing in the persistence context or read beforehand may not automatically reflect this change in memory. After the operation, re-read the data when fresh state is needed; avoid saving an old entity with an outdated collection.

When using direct Cypher to add or delete relationships, verify that the source and target nodes exist, handle unmatched cases, and place the operation inside an appropriate transaction. Use named parameters instead of concatenating input strings into the Cypher query.

## 8. Business rules and consistency

Adding or removing relationships often comes with business rules. For example, a person must not follow themselves; a member cannot be added twice to the same team; a locked user cannot create new links.

Validate these rules in the service before saving:

```java
if (sourceKey.equals(targetKey)) {
    throw new IllegalArgumentException("Cannot follow yourself");
}
```

If multiple concurrent requests add the same link simultaneously, checking in Java may not be enough to prevent race conditions. You can use `MERGE` in Cypher for edge creation and/or design appropriate constraints, business locks, and transactions. Neo4j allows multiple relationships of the same type between the same two nodes, so uniqueness of the start-end pair must be guaranteed by operation design or data modeling.

For relationships with properties, determine the business key of the link. For example, if a member can join the same team across multiple different periods, identifying solely by the `(Team, Person)` pair may not suffice; you may need to explicitly model membership periods or status.

## 9. Testing adding, removing, and replacing links

Integration tests should verify the graph state after each operation, not just the collection in memory.

A test scenario for `FOLLOWS`:

1. Create three user nodes An, Bình, and Chi.
2. Add Bình to An's `following` and save; query with Cypher to verify one `FOLLOWS` relationship exists.
3. Call the add Bình operation again; verify no duplicate link is created according to application rules.
4. Add Chi; verify An has two followed users.
5. Remove Bình; verify the An → Bình edge is gone, while Bình's node and the An → Chi edge still exist.
6. Replace the collection with a list containing only Bình; verify the final state has only the An → Bình edge.

Verification queries you can use:

```cypher
MATCH (source:Person {personKey: $sourceKey})-[r:FOLLOWS]->(target:Person)
RETURN target.personKey AS targetKey, count(r) AS relationshipCount
ORDER BY targetKey
```

To verify the target node still exists after removing the relationship:

```cypher
MATCH (target:Person {personKey: $targetKey})
RETURN count(target) AS targetStillExists
```

Tests should run against an isolated database and clean up data after each case. When testing collection replacement logic, verify both the removed links and the retained links.

## 10. Common mistakes

| Symptom | Possible cause | How to fix |
|---|---|---|
| Element added but no new relationship appears | `save` not called, wrong relationship direction, or target node not recognized | Check repository save, `direction`, and target node. |
| A person appears multiple times in the collection | List allows duplicates or equality check is incorrect | Check by a stable business key before adding. |
| Link removed but target node disappears from other results | Confused deleting a relationship with deleting a node, or used `DETACH DELETE` | Delete only the relationship to be removed; keep the target node intact. |
| Replacing list drops more links than expected | Saved an entity with an incompletely loaded collection | Load the full collection to be modified or use dedicated Cypher. |
| Relationship order changes after reading | Neo4j does not guarantee a natural order of relationships | Store an ordering property and use `ORDER BY`. |
| Duplicate edges added under concurrent requests | Duplicate check performed only in Java | Use `MERGE` and design appropriate transactions/constraints. |
| Relationship has a role but entity does not store the role | Mapped target node directly, ignoring data on the edge | Use `@RelationshipProperties` and `@TargetNode`. |

## 11. Key takeaways

A collection mapped with `@Relationship` represents nodes linked to the entity by a specific relationship type and direction. To add, remove, or replace links, update the collection according to business intent and save the entity within an appropriate transaction. Removing an element from the collection only removes the corresponding link; the target node still exists.

Ensure the collection is fully loaded before saving, and avoid using partially loaded entities or projections as write state. For relationships with their own properties, use `@RelationshipProperties` and `@TargetNode`. When the number of links is large or only a single edge needs changing, direct Cypher via `Neo4jClient` may be more appropriate, provided you reload state to avoid overwriting with a stale entity. These practices keep relationship mapping in Spring Data Neo4j clear, safe, and consistent with the graph model.
