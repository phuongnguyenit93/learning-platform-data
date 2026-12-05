# OPTIONAL MATCH and Empty Collections in Graph Results

When querying a node along with optional relationships, the root node may exist while having no related nodes. In Cypher, `OPTIONAL MATCH` preserves the result row of the root node and sets unmatched variables to `null`. When combined with `collect()`, `null` values are skipped, so the resulting collection is an empty list `[]`.

This is an important technique when using Spring Data Neo4j to map Cypher results into entities with relationship collections. The framework processes query results record by record; to construct an entity graph properly, a custom query should return the root node together with its relationships and related nodes in the same record. This lesson uses a `Person` example with a list of friends to explain how to preserve the root node, produce empty collections, and avoid duplicating data.

## 1. Distinguishing a Missing Root Node from a Node Without Relationships

Suppose a person can know other people via a `KNOWS` relationship:

```mermaid
flowchart LR
    A[Person: An] -->|KNOWS| B[Person: Bình]
    A -->|KNOWS| C[Person: Chi]
    D[Person: Dũng<br/>no KNOWS] 
```

There are two different situations:

1. **The root node exists but has no relationships:** `Person` must still appear in the result; its `friends` collection must be empty.
2. **The root node does not exist:** there is no entity to map; the repository returns no result, such as `Optional.empty()`.

`OPTIONAL MATCH` handles the first situation. It does not fabricate a root node when the initial `MATCH` fails to find one.

Example root node query:

```cypher
MATCH (p:Person {id: $personId})
RETURN p;
```

If no `Person` has that ID, the query returns 0 records. If the person exists without `KNOWS` relationships, the query above still returns node `p`; however, it does not query the relationship collection yet. We need `OPTIONAL MATCH` to fetch the optional branch.

## 2. OPTIONAL MATCH Preserves the Result Row

`MATCH` requires the pattern to match. If a pattern fails to match, the corresponding row is excluded from the result. `OPTIONAL MATCH` works similarly to a left outer join: when the pattern does not match, the variables in that pattern are set to `null`, while variables bound earlier are kept.

The following query finds a person and their outgoing friends:

```cypher
MATCH (p:Person {id: $personId})
OPTIONAL MATCH (p)-[r:KNOWS]->(friend:Person)
RETURN p, r, friend;
```

If that person has two friends, the query produces two records. If they have no friends, the query still produces one record with `p` preserved and both `r` and `friend` set to `null`:

| Case | `p` | `r` | `friend` | Record Count |
|---|---|---|---|---:|
| Has two friends | `Person` node | `KNOWS` relationship | Friend node | 2 |
| Has no friends | `Person` node | `null` | `null` | 1 |
| Missing root node | No value | No value | No value | 0 |

A single-row result containing `null` is not yet an empty collection. It simply indicates that no elements matched in the optional branch. The next step is collecting the relationships and related nodes with `collect()`.

## 3. collect() Turns Unmatched Branches into Empty Collections

In Cypher, `collect(expression)` ignores `null` values. If there are no non-`null` values to collect, the result is an empty list `[]`.

```cypher
MATCH (p:Person {id: $personId})
OPTIONAL MATCH (p)-[r:KNOWS]->(friend:Person)
RETURN p,
       collect(r) AS relationships,
       collect(friend) AS friends;
```

Meaningful results:

| Case | `p` | `relationships` | `friends` |
|---|---|---|---|
| Has two friends | `Person` node | `[r1, r2]` | `[friend1, friend2]` |
| Has no friends | `Person` node | `[]` | `[]` |
| Missing root node | No record | No record | No record |

The two expressions `collect(r)` and `collect(friend)` play different roles:

- `collect(r)` provides the relationships so Spring Data Neo4j knows which edges connect the root node to the target nodes.
- `collect(friend)` provides the nodes at the other end so the converter can construct the related entities.

Returning only `p` and a list of friend names might suffice for a display DTO, but it does not provide enough graph structure to hydrate an entity relationship collection. When the goal is mapping `Person` with `Set<Person> friends`, return both nodes and relationships.

There is no need to wrap it in `coalesce(collect(r), [])` just to turn an empty match into an empty list: `collect()` already returns `[]` when it encounters only `null`. `coalesce` can be useful for other expressions, but it does not replace `OPTIONAL MATCH`, nor does it recreate a root node that failed to `MATCH`.

## 4. Mapping Results into a Spring Data Neo4j Entity

The entity can declare the relationship collection as follows:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

import java.util.LinkedHashSet;
import java.util.Set;

@Node("Person")
public class Person {

    @Id
    private String id;

    private String name;

    @Relationship(type = "KNOWS", direction = Relationship.Direction.OUTGOING)
    private Set<Person> friends = new LinkedHashSet<>();

    protected Person() {
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public Set<Person> getFriends() {
        return friends;
    }
}
```

Because the repository looks up nodes by `id`, the application should ensure this property is unique under the `Person` label:

```cypher
CREATE CONSTRAINT person_id_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.id IS UNIQUE;
```

The `friends` field describes `KNOWS` relationships going from the current node to `Person` nodes at the other end. Initializing the collection gives new entities predictable Java state even before being saved.

Repository using a custom query:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

import java.util.Optional;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (p:Person {id: $personId})
        OPTIONAL MATCH (p)-[r:KNOWS]->(friend:Person)
        RETURN p,
               collect(r) AS relationships,
               collect(friend) AS friends
        """)
    Optional<Person> findWithFriends(@Param("personId") String personId);
}
```

The query produces one record for the root node, collects the relationships and target nodes into collections, and returns them. For a person with friends, the collections contain the corresponding items. For a person with no friends, both collections are returned empty while `p` remains present so Spring Data Neo4j maps it to `Person`.

The result of `findWithFriends` has two possibilities at the repository level:

- `Optional.of(person)`: the root node exists; `friends` contains the related nodes or is an empty collection.
- `Optional.empty()`: no `Person` node matched `personId` in the root `MATCH`.

This is why an empty collection must be distinguished from a nonexistent entity. A person with no friends is still a valid `Person`.

## 5. Why Does Spring Data Neo4j Need One Record per Root Node?

Spring Data Neo4j maps query results record by record. If a query returns multiple records repeating the same root node, each record may contain only a subset of its relationships. This easily leads to incomplete results or duplicate collections during mapping.

An example you should not use as the final result for an entity graph with multiple friends:

```cypher
MATCH (p:Person {id: $personId})-[r:KNOWS]->(friend:Person)
RETURN p, r, friend;
```

With three friends, the query returns three records with the same `p`. The proper approach is to collect relationships and target nodes so there is one record for `p`:

```cypher
MATCH (p:Person {id: $personId})-[r:KNOWS]->(friend:Person)
RETURN p, collect(r), collect(friend);
```

When you also need to keep people without friends, replace the relationship branch `MATCH` with `OPTIONAL MATCH`:

```cypher
MATCH (p:Person {id: $personId})
OPTIONAL MATCH (p)-[r:KNOWS]->(friend:Person)
RETURN p, collect(r), collect(friend);
```

Rule of thumb: one record per root entity; within that record, return the root node along with the collected relationships and nodes. This is the result shape suited to Spring Data Neo4j's graph mapping mechanism.

## 6. Placing the WHERE Clause in the Right Position

With `OPTIONAL MATCH`, the placement of `WHERE` directly affects whether the root node is kept or filtered out.

### WHERE Attached to OPTIONAL MATCH

If `WHERE` appears immediately after `OPTIONAL MATCH`, the condition is treated as part of the optional pattern:

```cypher
MATCH (p:Person {id: $personId})
OPTIONAL MATCH (p)-[r:KNOWS]->(friend:Person)
WHERE friend.active = true
RETURN p, collect(r), collect(friend);
```

If there are no active friends, `p` is still preserved and both collections are empty. The filter condition only decides which relationship branch qualifies as a match.

### WHERE Filtering After WITH

If you move the condition into a separate `WITH` step, it filters the rows already produced:

```cypher
MATCH (p:Person {id: $personId})
OPTIONAL MATCH (p)-[r:KNOWS]->(friend:Person)
WITH p, r, friend
WHERE friend.active = true
RETURN p, collect(r), collect(friend);
```

When there are no friends or no active friends, `friend` is `null`; the condition `friend.active = true` does not evaluate to true, so the row is dropped. The result may now exclude the root node, contrary to the intent of keeping a person with an empty collection.

If you want to filter the optional branch while keeping the root, place the condition right after `OPTIONAL MATCH`. If you intentionally want to exclude roots without matching elements, filtering after `WITH` or after aggregation is a deliberate choice.

## 7. Avoiding Dummy Elements When Collecting Maps or Scalars

`collect()` ignores `null` values, but it does not automatically discard a map whose inner fields are `null`. For example:

```cypher
MATCH (p:Person {id: $personId})
OPTIONAL MATCH (p)-[:KNOWS]->(friend:Person)
RETURN p,
       collect({id: friend.id, name: friend.name}) AS friendSummaries;
```

When there is no `friend`, the map expression still constructs a map containing `null` values; the result may hold an essentially empty map element instead of `[]`. If you truly need to collect maps, turn the entire expression into `null` when the target node does not exist:

```cypher
MATCH (p:Person {id: $personId})
OPTIONAL MATCH (p)-[:KNOWS]->(friend:Person)
RETURN p,
       collect(
           CASE WHEN friend IS NULL THEN null
                ELSE {id: friend.id, name: friend.name}
           END
       ) AS friendSummaries;
```

Similarly, `collect(friend.name)` skips `null` name values. If a `friend` node exists without a `name` property, that element will also be omitted from the scalar collection. When you need to preserve correspondence between nodes and properties, collect nodes or conditional maps instead of collecting a single nullable property.

When the goal is hydrating an entity graph, prefer `collect(r)` and `collect(friend)` to return Neo4j elements that Spring Data Neo4j can map. Only collect maps or scalars when the return type is an appropriate DTO/projection.

## 8. Multiple OPTIONAL MATCH Branches and Cartesian Products

A node can have multiple relationship collections, such as friends and joined groups:

```cypher
MATCH (p:Person {id: $personId})
OPTIONAL MATCH (p)-[knows:KNOWS]->(friend:Person)
OPTIONAL MATCH (p)-[membership:MEMBER_OF]->(group:Group)
RETURN p,
       collect(knows), collect(friend),
       collect(membership), collect(group);
```

If a person has 3 friends and 2 groups, the two branches can produce 3 × 2 = 6 rows before aggregation. In that case, each `KNOWS` relationship can appear multiple times in `collect(knows)`, and each `MEMBER_OF` can also be duplicated.

`collect(DISTINCT ...)` can remove duplicate elements in the result:

```cypher
MATCH (p:Person {id: $personId})
OPTIONAL MATCH (p)-[knows:KNOWS]->(friend:Person)
OPTIONAL MATCH (p)-[membership:MEMBER_OF]->(group:Group)
RETURN p,
       collect(DISTINCT knows),
       collect(DISTINCT friend),
       collect(DISTINCT membership),
       collect(DISTINCT group);
```

However, `DISTINCT` only deduplicates at the aggregation step; it does not eliminate the cost of generating combined rows in the database. With multiple independent branches, correlated subqueries let you collect each branch separately before combining them:

```cypher
MATCH (p:Person {id: $personId})
CALL {
    WITH p
    OPTIONAL MATCH (p)-[r:KNOWS]->(friend:Person)
    RETURN collect(r) AS knowsRelationships,
           collect(friend) AS friends
}
CALL {
    WITH p
    OPTIONAL MATCH (p)-[m:MEMBER_OF]->(group:Group)
    RETURN collect(m) AS membershipRelationships,
           collect(group) AS groups
}
RETURN p,
       knowsRelationships,
       friends,
       membershipRelationships,
       groups;
```

Each subquery receives the same root node `p`, processes an independent branch, and returns the collected lists. When a branch has no matches, `collect()` returns an empty collection. This avoids multiplying row counts across independent branches and provides better control over results.

Choose between `collect(DISTINCT ...)` and subqueries based on the number of branches, graph size, and execution plan. For a single simple branch, one `OPTIONAL MATCH` with `collect()` is usually enough.

## 9. When You Only Need a DTO Instead of an Entity Graph

Not every use case needs to hydrate entities and relationships. If a screen only displays a person's name along with a list of friend names, you can return a projection:

```java
import java.util.List;

public interface PersonFriendsView {
    String getPersonName();
    List<String> getFriendNames();
}
```

```java
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

@Query("""
    MATCH (p:Person {id: $personId})
    OPTIONAL MATCH (p)-[:KNOWS]->(friend:Person)
    RETURN p.name AS personName,
           collect(friend.name) AS friendNames
    """)
Optional<PersonFriendsView> findFriendsView(@Param("personId") String personId);
```

Because `collect()` ignores `null`, `friendNames` is an empty list when that person has no named friends. However, this projection does not contain relationships or entity nodes; it is meant for presentation data. If `name` can be null and you still need to represent each node, return IDs as well or use a conditional map to retain sufficient information.

Selection guidelines:

- **Need an entity graph:** return the root node, `collect(relationship)`, and `collect(relatedNode)`.
- **Only need presentation data:** return scalars or a map projection with aliases matching DTO properties.
- **Need multiple graph branches:** collect each branch separately or use `collect(DISTINCT ...)` after weighing Cartesian product effects.

## 10. Common Mistakes

| Symptom | Cause | How to Handle |
|---|---|---|
| A person with no friends disappears from results | Using mandatory `MATCH` for the relationship | Use `OPTIONAL MATCH` for branches that may not exist |
| Entity exists but collection is not fully mapped | Returning only the root node or only target nodes without relationships | Return the root node along with `collect(r)` and `collect(relatedNode)` |
| Result contains multiple duplicate root entities | One root produces multiple records per relationship | Collect relationships and target nodes to have one record per root |
| Collection contains a map with only null values | `collect({ ... })` creates a non-null map even when optional node does not exist | Use `CASE WHEN node IS NULL THEN null ELSE map END` before `collect()` |
| Person with no matching items is excluded after adding a filter | `WHERE` filters out null rows after `WITH` | Place `WHERE` immediately after `OPTIONAL MATCH` if you want to keep the root |
| Collection contains duplicate elements | Multiple OPTIONAL MATCH branches create a Cartesian product | Use subqueries to collect each branch; or `collect(DISTINCT ...)` when appropriate |
| Confusing `Optional.empty()` with an empty collection | Root node does not exist, yet code expects an entity with an empty list | Distinguish 0 records for the root from one record with an empty `[]` collection |
| DTO drops some elements | `collect(property)` also skips null property values | Collect nodes or conditional maps if every element must be kept |

When debugging, inspect the raw Cypher output first: whether the root node exists, whether `OPTIONAL MATCH` produces null rows, what list `collect()` returns, and how many records appear per root. Only then check the Java return type and how Spring Data Neo4j maps the collections.

## 11. Self-Check

1. If a `Person` node exists but has no `KNOWS` relationships, what values does `OPTIONAL MATCH` return?
2. Why does `collect(r)` return `[]` when `r` is `null`?
3. What is the difference between a nonexistent root node and a root node with an empty relationship collection?
4. Why should a Spring Data Neo4j custom query return one record per root entity?
5. To hydrate `Set<Person> friends`, why must you return both `collect(r)` and `collect(friend)`?
6. What changes if you place `WHERE friend.active = true` after `WITH` instead of right after `OPTIONAL MATCH`?
7. Why can `collect({id: friend.id})` produce a map element containing null when there is no friend?
8. How can multiple independent OPTIONAL MATCH branches cause a Cartesian product, and how do subqueries help?

`OPTIONAL MATCH` preserves the root node when a relationship branch does not match; `collect()` skips null values and produces an empty collection. When mapping an entity graph with Spring Data Neo4j, collect relationships together with target nodes so each root has one complete record. Clearly distinguish between a missing root, an empty collection, and a populated collection; place filter conditions in the right position and control query branches so results are neither lost nor duplicated.

## References

- [Spring Data Neo4j — Custom queries: queries with relationships and one record per root node](https://docs.spring.io/spring-data/neo4j/reference/appendix/custom-queries.html)
- [Neo4j Cypher Manual — OPTIONAL MATCH](https://neo4j.com/docs/cypher-manual/current/clauses/optional-match/)
- [Neo4j Cypher Manual — Aggregating functions: collect()](https://neo4j.com/docs/cypher-manual/current/functions/aggregating/)
