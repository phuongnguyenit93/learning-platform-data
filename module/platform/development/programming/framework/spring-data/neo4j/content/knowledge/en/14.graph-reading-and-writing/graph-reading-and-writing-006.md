# Distinguishing Unloaded Properties, Null, and Empty Collections

This lesson belongs to the **Graph Reading and Writing** chapter of the **SPRING_DATA_NEO4J** module. When reading data from Neo4j, a Java property may hold `null`, an empty collection, or loaded data. These three states look similar on the surface but carry different meanings. Confusing them can cause an API to return wrong answers or cause a `save` operation to accidentally delete relationships that the application never loaded.

In Neo4j, nodes and relationships store data using the property graph model. Properties do not store `null` values; assigning `null` removes the property. Relationships likewise do not have an "empty collection" state stored on the node. A collection on an entity is Java's representation of the relationships that a query included in its result. Therefore, **unloaded is a state of the data in a given read or read model; `null` and an empty collection are states of the Java object**.

## 1. Three States to Distinguish

Suppose the `Team` entity has a name property and a list of members:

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

    @Relationship(type = "HAS_MEMBER", direction = Relationship.Direction.OUTGOING)
    private List<Person> members = new ArrayList<>();
}
```

The three concepts should be understood as follows:

| State | Meaning in Java | What Can Be Concluded About the Graph? |
|---|---|---|
| Unloaded | The query or projection did not provide data for that field | Cannot conclude whether the property/relationship exists or not |
| `null` | The Java reference does not point to any value | For scalars, the property may not exist; for relationships, nothing can be inferred if the query did not load the relation |
| Empty collection | The collection exists and has 0 elements | You can conclude there are no matching elements only if the query fully loaded the exact relationships under consideration |

For example, a `Team` might genuinely have no members. If the query loaded all `HAS_MEMBER` relationships and found no edges, an empty `members` list is an accurate result. But if a custom query returns only the `Team` node without returning relationships, a field pre-initialized as `new ArrayList<>()` may also remain empty. In the second case, an empty collection does not prove that the team has no members.

## 2. Neo4j Does Not Store Null-Valued Properties

A node or relationship property only exists when it has a valid value. Cypher does not store `null` as a standalone property. For example:

```cypher
MATCH (c:Customer {id: $id})
SET c.nickname = null;
```

This statement removes the `nickname` property from the node. When reading:

```cypher
MATCH (c:Customer {id: $id})
RETURN c.nickname AS nickname;
```

if the property does not exist, the expression `c.nickname` returns `null`. Thus, for a fully read node, a Java field `String nickname` with value `null` typically represents that the corresponding property is absent in the graph.

However, distinguish the case where the node itself does not exist. The query:

```cypher
MATCH (c:Customer {id: $id})
RETURN c;
```

returns no records if no customer is found. At the repository layer, this becomes `Optional.empty()`, which is distinct from an existing customer missing the `nickname` property.

For relationships, if there are no edges connecting to other nodes, there are no relationship objects to map. No `members = null` or `members = []` property is stored on the `Team` node; that is solely how the Java object represents the read result.

## 3. An Empty Collection Is Meaningful Only When Fully Loaded

Suppose the graph contains:

```text
(Team:Platform)-[:HAS_MEMBER]->(Person:An)
(Team:Platform)-[:HAS_MEMBER]->(Person:Binh)
```

If the query fetched all `HAS_MEMBER` relationships, `members` must contain two elements. If the team genuinely has no relationships of this type, the fully loaded collection will have zero elements.

An empty collection can express two different situations depending on the query contract:

- **Loaded with no results:** the query inspected all `HAS_MEMBER` relationships of the team, but found no matching relationships.
- **Unloaded:** the query fetched only the root node or a projection omitting `members`; the empty collection may simply be the Java field's initial value.

Additionally, a collection may be loaded with a filter. For example, a query only fetches active members. An empty collection then means "no active members match the condition," not "the team has no members at all."

Therefore, do not interpret `isEmpty()` as a fact about the entire graph unless you know which query loaded the data and what filter conditions applied.

## 4. Spring Data Neo4j Loads the Graph from Query Results

Spring Data Neo4j maps nodes and relationships based on entity metadata together with the data returned by the query. Repository-derived finders use mapping metadata to fetch the relationships declared on the entity.

With custom queries, the application is responsible for returning enough data for SDN to hydrate the entity. A query returning only the root node:

```cypher
MATCH (t:Team {id: $id})
RETURN t;
```

does not carry the `HAS_MEMBER` relationship set in the record. An unprovided collection must not be treated as proof that the graph has no members.

When you want to map a team together with its members, the custom query must return the root node, relationships, and related nodes in the same record. For example:

```cypher
MATCH (t:Team {id: $id})
OPTIONAL MATCH (t)-[r:HAS_MEMBER]->(p:Person)
RETURN t, collect(r), collect(p);
```

`OPTIONAL MATCH` preserves the team even when it has no members. `collect()` gathers the relationships and target nodes into one record per team; when there are no matches, the collected lists are empty. This result shape gives SDN sufficient information to map the relationship collection.

In a repository, this query can be declared as:

```java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface TeamRepository extends Neo4jRepository<Team, String> {

    @Query("""
        MATCH (t:Team {id: $id})
        OPTIONAL MATCH (t)-[r:HAS_MEMBER]->(p:Person)
        RETURN t, collect(r), collect(p)
        """)
    Optional<Team> findWithMembersById(@Param("id") String id);
}
```

If a query returns multiple records for the same root node, such as one record per member, mapping may create duplicate root instances or fail to aggregate relationships as expected. SDN documentation recommends collecting relationships and related nodes so there is one record per root node.

## 5. There Is No Automatic Unloaded Flag on Java Collections

A plain Java entity does not carry metadata indicating whether each relationship collection has been completely loaded. For example:

```java
@Relationship(type = "HAS_MEMBER")
private List<Person> members = new ArrayList<>();
```

Right after constructing a new object, `members` is already empty before Neo4j is even queried. If a custom query returns only the `Team` node, the field may still retain that initialized empty collection. From `members.isEmpty()` alone, code cannot tell whether the collection is empty because no relationships exist or because the query omitted relationships from its result.

Similarly, if the field is left uninitialized:

```java
@Relationship(type = "HAS_MEMBER")
private List<Person> members;
```

a `null` value only tells you the Java reference currently holds no collection. It is not a flag guaranteed by SDN to mean "unloaded." Constructors, factories, custom mappers, or application logic can all affect this value.

Therefore, determine loading state from the contract of the read method, projection, or DTO. Do not guess loading state solely from `null` or `isEmpty()`.

## 6. Using a Read Model to Explicitly Represent Loaded Data

If a use case only needs part of the graph, create a projection or DTO dedicated to the read operation. For example:

```java
import java.util.List;

public record PersonSummary(String id, String name) {
}

public record TeamMembersView(
    String id,
    String name,
    List<PersonSummary> members,
    boolean membersLoaded
) {
}
```

A service can use `Neo4jClient` to return a read model with a loaded member list:

```java
import java.util.Optional;

import org.springframework.data.neo4j.core.Neo4jClient;

public Optional<TeamMembersView> findTeamWithMembers(String teamId) {
    return neo4jClient.query("""
            MATCH (t:Team {id: $id})
            OPTIONAL MATCH (t)-[:HAS_MEMBER]->(p:Person)
            RETURN t.id AS id,
                   t.name AS name,
                   collect(p{.id, .name}) AS members
            """)
        .bind(teamId).to("id")
        .fetchAs(TeamMembersView.class)
        .mappedBy((typeSystem, record) -> new TeamMembersView(
            record.get("id").asString(),
            record.get("name").asString(),
            record.get("members").asList(member -> new PersonSummary(
                member.get("id").asString(),
                member.get("name").asString()
            )),
            true
        ))
        .one();
}
```

With this method:

- `Optional.empty()` means the team was not found.
- A present `Optional` with an empty `members` list means the team exists, the query checked `HAS_MEMBER` relationships, and there are no matching members.
- `membersLoaded = true` explicitly indicates that this read model loaded the member list according to the query contract.

If another use case only needs basic team details, use a separate DTO without `members`, or include an explicit loaded flag. Avoid reusing a single write entity for every read shape if different queries load different parts of the graph.

## 7. Using @ReadOnlyProperty for Read-Only Associations

If an entity needs to display a relationship but the application does not want persisting that entity to write that collection, you can annotate it with `@ReadOnlyProperty`:

```java
import org.springframework.data.annotation.ReadOnlyProperty;
import org.springframework.data.neo4j.core.schema.Relationship;

@ReadOnlyProperty
@Relationship(type = "HAS_MEMBER")
private List<Person> members = new ArrayList<>();
```

`@ReadOnlyProperty` allows the property to be hydrated on read while excluding it from writes like a normal property. When applied to a relationship, note that related nodes in the collection will not be persisted through this association if they are not linked elsewhere.

This annotation is suited for associations used for display or reporting. It is not a lazy-loading marker and does not track whether the collection was loaded. If a use case needs to update members, use a separate write model or an explicit Cypher statement.

## 8. Why Saving a Partially Loaded Entity Can Lose Relationships

Repository or `Neo4jTemplate` `save()` persists the entity along with the relationships described by the object graph. If an entity is read via a custom query that does not load all relationships, and the application modifies a field and calls `save()` on that object, the unloaded collection may be treated as the collection state the object intends to write.

Dangerous example:

```java
Team team = teamRepository.findSummaryById(teamId)
    .orElseThrow(); // Query returns only the Team node, without loading HAS_MEMBER

team.setName("Platform Engineering");
teamRepository.save(team); // Do not assume unloaded relationships are preserved
```

The problem is that the `team` object does not represent the full graph yet is used as a full write entity. Spring Data Neo4j documentation warns that reusing partially hydrated entities for subsequent save operations can cause data loss.

Appropriate ways to handle this:

1. **Load the full aggregate before writing.** Use a finder or custom query returning all relationships within the managed scope, then modify and save.
2. **Use a dedicated read model.** Keep DTOs/projections read-only; do not convert them back into entities and call `save()`.
3. **Update the target property directly with Cypher.** This avoids rewriting unrelated associations.
4. **Use `@ReadOnlyProperty` for read-only associations.** Apply only when the collection is not managed by the entity's save operation.
5. **Use deliberate projections when saving.** `saveAs` and `saveAllAs` allow restricting which part of the graph is written; understand the projection clearly and do not reuse the returned instance as a fully hydrated aggregate.

Example of updating only the team name with Cypher:

```java
neo4jClient.query("""
        MATCH (t:Team {id: $id})
        SET t.name = $name
        """)
    .bind(teamId).to("id")
    .bind("Platform Engineering").to("name")
    .run();
```

For updates involving multiple nodes or relationships that must succeed together, place the statements inside an appropriate transaction.

## 9. Filtered Collections Do Not Represent All Relationships

A query might load only active members:

```cypher
MATCH (t:Team {id: $id})
OPTIONAL MATCH (t)-[:HAS_MEMBER]->(p:Person)
WHERE p.active = true
RETURN t, collect(p) AS activeMembers;
```

The resulting collection describes members satisfying `active = true`. If the list is empty, inactive members may still exist. Therefore, do not use a filtered list as the complete collection to replace the `HAS_MEMBER` relationships on an entity and save it.

Pagination creates the same issue. A first page contains only a subset of relationships; it is not the entire collection. If you need to edit the aggregate, load the full managed relationship scope or issue a write command targeting the specific relationship to change.

## 10. Distinguishing States in Services and APIs

Define a clear contract for each method:

| Contract | Result When No Related Data Exists | Meaning |
|---|---|---|
| `findTeamById` loads full `members` | `members = []` | The team exists and has no members |
| `findTeamSummary` does not load `members` | No `members` field in the DTO | The use case does not request loading members |
| `findActiveMembers` loads with active filter | Empty list | No members match the filter; does not claim no other members exist |
| `findTeamById` finds no root | `Optional.empty()` | The team does not exist |
| Scalar property `nickname` absent on loaded node | `nickname = null` | The node exists, but the property is not stored |

If an API needs to distinguish "loading not requested" from "loaded and empty," express that in the response type or metadata. Avoid letting clients infer this implicitly from `null` if the API contract does not specify it clearly.

## 11. Verifying Behavior with Integration Tests

Write separate test cases instead of only asserting that a collection is non-null:

1. **Team with no members:** create a `Team` node without `HAS_MEMBER`, run the full-load query, and verify the collection is empty.
2. **Team with members:** create two relationships, load fully, and verify the collection has two elements.
3. **Root node only:** use a custom query that does not return relationships and verify the read model does not claim the list was fully loaded.
4. **Filtered collection:** query only active members and verify the result is not used to conclude total member count.
5. **Absent scalar property:** read a node without `nickname` and verify the field reference is `null` in a full mapping.
6. **Node not found:** verify the repository returns `Optional.empty()` rather than an entity with null fields.
7. **Preserving relationships on update:** read a compact read model, update a scalar via Cypher or load the full aggregate before saving, and verify relationships remain intact.

For custom queries with relationships, verify the record shape. Spring Data Neo4j operates per record; queries should return one record per root node and gather relationships together with related nodes using `collect()` when mapping collections.

## 12. Key Principles to Remember

- Neo4j does not store properties with a `null` value; setting `null` deletes the property.
- Relationships are not stored as collection properties on nodes; Java collections represent mapped relationships.
- `null` is a Java reference state, not an unloaded flag guaranteed by SDN.
- An empty collection proves there are no results only when the query fully loaded the right relationships and filter conditions are understood.
- Custom queries must return sufficient data to hydrate the entity; for multiple relationships, `collect()` is typically needed to yield one record per root.
- Do not save a partially hydrated entity as if it were the entire aggregate.
- Use DTOs/projections for read models, `@ReadOnlyProperty` for read-only associations, and targeted Cypher for local updates.

Whenever you see `null` or an empty collection, check the query contract before drawing conclusions about the graph. Only when you know the field was fully loaded, the filter scope, and the root node identity can the application translate Java state into accurate data meaning.

## References

- [Spring Data Neo4j – Custom queries](https://docs.spring.io/spring-data/neo4j/reference/appendix/custom-queries.html)
- [Spring Data Neo4j – Metadata-based mapping](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html)
- [Neo4jOperations API – save and saveAs](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/Neo4jOperations.html)
