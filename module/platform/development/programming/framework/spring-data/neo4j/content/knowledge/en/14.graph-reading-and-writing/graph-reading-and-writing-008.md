# Cycles, Multiple Branches, and Limiting the Graph to Read

## Objectives

After this lesson, you will be able to:

- Recognize cycles and self-referencing nodes in a graph model.
- Explain why a node with multiple relationship branches can dramatically increase the amount of data read.
- Limit paths using Cypher, filter conditions, and result limits.
- Use projections and aggregate boundaries to control the portion of the graph mapped by Spring Data Neo4j.
- Design multi-branch queries so each root node produces a single result record compatible with SDN's mapping mechanism.
- Avoid accidentally overwriting or deleting relationships when saving a partially read graph.

## 1. Graphs Can Contain Cycles

In simple relational models, data is often pictured as a parent-child tree or list. Neo4j graphs are more flexible: a node can connect to many nodes, and nodes can link back to previously visited nodes.

Example of a user follow network:

~~~text
(An)-[:FOLLOWS]->(Binh)
(Binh)-[:FOLLOWS]->(Chi)
(Chi)-[:FOLLOWS]->(An)
~~~

These three nodes form a cycle. A node can also have a self-referencing relationship:

~~~text
(An)-[:FOLLOWS]->(An)
~~~

In Spring Data Neo4j (SDN), the Java model can represent a relationship pointing to the same entity type:

~~~java
@Node("Person")
public class Person {

    @Id
    private String personId;

    private String fullName;

    @Relationship(
        type = "FOLLOWS",
        direction = Relationship.Direction.OUTGOING
    )
    private Set<Person> follows = new LinkedHashSet<>();

    // Constructors, getters, and setters omitted.
}
~~~

Because both ends of `FOLLOWS` are `Person`, one `Person` object can reference another `Person`, which in turn references back to the original object. This is a self-referencing relationship model.

Cycles are valid graph structures. They make sense in problems such as social networks, service dependencies, shipping routes, lineage relationships, or links between documents.

## 2. How Cycles Affect Reading with SDN

When a repository reads an entity, SDN does more than convert the root node into a Java object. The framework also maps relationships declared in the domain model and the related nodes needed to construct the object graph.

For self-referencing models or schemas that can form cycles, SDN uses data-driven query creation (cascading queries). The framework starts from the requested node, inspects the discovered nodes and relationships, and continues querying mapped relationships on related nodes until no new nodes or relationships are found.

This allows the Java model to reflect the graph structure declared by the application. However, it also means a single entity read can traverse further than expected if the domain model contains many self-referencing relationships or links to highly connected nodes.

For example, when reading An:

~~~text
An
 ├── FOLLOWS → Binh
 │              ├── FOLLOWS → Chi
 │              │              └── FOLLOWS → An
 │              └── FOLLOWS → Dung
 └── FOLLOWS → Hoa
                ├── FOLLOWS → Khoa
                └── FOLLOWS → Lan
~~~

If the requirement is only to display An's name and the number of people An follows, also loading everyone followed by Binh, Chi, Dung, Hoa, Khoa, and Lan is unnecessary.

Do not assume the mapping mechanism will automatically bound the graph to the right number of levels for every screen. Identify the exact slice of data the use case needs, and choose the corresponding query, projection, or aggregate boundary.

## 3. Multiple Branches Grow Data Volume Rapidly

A node can have several relationship types at the same time:

~~~text
                         ┌── FOLLOWS ──> Person
                         │
Person ──────────────────┼── WORKS_WITH -> Person
                         │
                         ├── MEMBER_OF -> Group
                         │
                         └── CONTRIBUTES_TO -> Project
~~~

Suppose one `Person` has:

- 20 people they follow.
- 8 colleagues.
- 5 group memberships.
- 4 projects they contribute to.

If the application continues reading relationships of each related node, the number of explored nodes can grow very quickly. When each node at the next hop also has many links, data volume grows in both depth and breadth.

Two concepts to distinguish:

- **Depth:** the number of relationship hops from the root node to the target node being read.
- **Breadth (fan-out):** the number of nodes or relationships expanded at each step.

Limiting depth alone is insufficient if each node has thousands of links. Conversely, limiting results per branch may still be insufficient if the query traverses too many levels. Combine limits on depth, relationship type, direction, filter conditions, and result counts.

## 4. Limiting Paths in Cypher

Cypher supports variable-length relationships. You can specify a hop range so the query does not traverse the entire graph.

For example, finding people An can reach in one to three `FOLLOWS` hops:

~~~cypher
MATCH path = (start:Person {personId: $personId})
             -[:FOLLOWS*1..3]->
             (target:Person)
RETURN path
~~~

**\*1..3** means the path must contain at least one relationship and at most three relationships. If you use **\*1..** with no upper bound, the query may explore a massive number of paths in a large graph.

Common syntax patterns:

| Pattern | Meaning |
|---|---|
| **[:FOLLOWS]** | Exactly one `FOLLOWS` relationship |
| **[:FOLLOWS*1..2]** | One to two relationships |
| **[:FOLLOWS*2..4]** | Two to four relationships |
| **[:FOLLOWS*1..]** | One or more relationships, unbounded |
| **[:FOLLOWS*0..3]** | Zero to three relationships; may return the root node itself |

Choose the upper bound based on business requirements. For instance, close-friend recommendations may only need two hops; service dependency analysis may need three or four hops.

### Cycles and Path Uniqueness

Under Cypher's default rules, a relationship cannot be traversed more than once within the same result path. However, a node can reappear in a path if reached via different relationships.

Therefore, bounding path length is still necessary even though Cypher prevents repeating relationships in a single path. If the business logic requires a path with no repeated nodes, add a check on the path's node list or use a path mode supported by your Neo4j version.

Example of excluding paths that end back at the root node:

~~~cypher
MATCH path = (start:Person {personId: $personId})
             -[:FOLLOWS*1..4]->
             (target:Person)
WHERE target <> start
RETURN path
~~~

The condition **target <> start** filters out paths returning directly to the starting node. It does not guarantee all intermediate nodes are distinct. Distinguish this condition from finding a simple path with no repeated nodes anywhere.

If the business logic requires every node to appear only once in the path, check uniqueness across the node list:

~~~cypher
MATCH path = (start:Person {personId: $personId})
             -[:FOLLOWS*1..4]->
             (target:Person)
WHERE all(n IN nodes(path) WHERE single(m IN nodes(path) WHERE m = n))
RETURN path
~~~

This condition verifies each node in the path appears exactly once. It adds processing overhead, so continue bounding path length and use it only when simple paths are genuinely required.

### Filtering Relationship Types and Direction

If you only need to traverse outgoing `FOLLOWS` edges, specify that explicitly:

~~~cypher
MATCH (p:Person {personId: $personId})
      -[:FOLLOWS*1..3]->
      (target:Person)
RETURN DISTINCT target
~~~

This query avoids expanding into unrelated relationships such as `WORKS_WITH` or `MEMBER_OF`. If the business requirement needs both directions, you can use an undirected pattern, keeping in mind that the number of matched branches may increase.

### Limiting Result Counts

`LIMIT` caps the number of returned records:

~~~cypher
MATCH (p:Person {personId: $personId})-[:FOLLOWS]->(friend:Person)
RETURN friend
ORDER BY friend.fullName
LIMIT 20
~~~

However, a `LIMIT` at the end of a query does not always limit how many nodes the database must explore earlier. For queries with multi-hop paths or multiple branches, apply limits within the relevant expansion step, using filter conditions and path upper bounds. Always inspect the execution plan with `EXPLAIN` or `PROFILE` when running queries against large graphs.

## 5. Limiting Mapped Entity Data with Projections

Projections allow SDN to load only the properties and relationships a use case requires. There are two common forms:

- **Interface projection:** declares the accessors to read. SDN uses them to generate a query for only the requested data.
- **DTO projection:** maps results into a dedicated data class, useful when an API needs a different return structure from the domain entity.

Example domain entity:

~~~java
@Node("Person")
public class Person {

    @Id
    private String personId;

    private String fullName;

    @Relationship(type = "FOLLOWS")
    private Set<Person> follows = new LinkedHashSet<>();

    @Relationship(type = "WORKS_WITH")
    private Set<Person> colleagues = new LinkedHashSet<>();
}
~~~

A list view needs only the user's name and the names of people they directly follow. You can define a projection:

~~~java
public interface PersonCard {

    String getFullName();

    Set<FollowedPerson> getFollows();

    interface FollowedPerson {
        String getFullName();
    }
}
~~~

Repository:

~~~java
public interface PersonRepository
        extends Neo4jRepository<Person, String> {

    Optional<PersonCard> findProjectedByPersonId(String personId);
}
~~~

This projection requests only `fullName` of the root `Person` and `fullName` of directly followed nodes. It does not declare `follows` inside `FollowedPerson`, so the query does not continue traversing the `FOLLOWS` chain through further levels.

A multi-level projection can explicitly declare how many levels to read:

~~~java
public interface PersonNetworkCard {

    String getFullName();

    Set<LevelOnePerson> getFollows();

    interface LevelOnePerson {
        String getFullName();

        Set<LevelTwoPerson> getFollows();
    }

    interface LevelTwoPerson {
        String getFullName();
    }
}
~~~

Multi-level projections are bounded by their declared structure. Even if the domain graph has cycles, projection logic does not follow cycles infinitely; SDN generates an acyclic query matching the projection structure.

### DTO Projections for Aggregated Results

If the UI only needs a name and the count of followed people, there is no need to return all related nodes:

~~~java
public record PersonSummary(
    String personId,
    String fullName,
    Long followedCount
) {
}
~~~

The repository can return a DTO from a custom query:

~~~java
public interface PersonRepository
        extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (p:Person {personId: $personId})
        OPTIONAL MATCH (p)-[:FOLLOWS]->(friend:Person)
        RETURN p.personId AS personId,
               p.fullName AS fullName,
               count(friend) AS followedCount
        """)
    Optional<PersonSummary> findSummary(String personId);
}
~~~

The query returns only two properties of the root node and one aggregated value. `friend` nodes do not need to be hydrated into Java entities.

With DTO projections, property names in the returned record must match the DTO's field or accessor names. Custom queries can supply aggregated values not declared on the domain entity. Collections of simple types or persistent entities are supported in projections; `Map` is not supported as a projection collection type in this way.

## 6. Setting Graph Boundaries with @Node aggregateBoundary

Projections fit cases where each use case needs a different data shape. If a node type always represents an aggregate boundary, SDN also supports declaring the boundary directly on `@Node` via the `aggregateBoundary` attribute.

For example, `Movie` links to many `Person` nodes. When reading the `Movie` graph, the application only wants the identifiers of related `Person` nodes without reading `Person` properties or relationships further:

~~~java
@Node(value = "Movie", aggregateBoundary = Person.class)
public class Movie {

    @Id
    private String movieId;

    private String title;

    @Relationship(type = "ACTED_IN", direction = Relationship.Direction.INCOMING)
    private Set<Person> actors = new LinkedHashSet<>();
}
~~~

When `Person` is declared as an aggregate boundary, SDN populates only the `@Id` field of `Person` nodes at that boundary; the framework does not traverse `Person`'s relationships or load other `Person` properties during this graph read.

Aggregate boundaries are useful when:

- A node type is shared across multiple aggregates.
- An entity has wide back-references or self-referencing links.
- You want to avoid loading all data of related nodes in every query.
- Business boundaries between aggregates are well defined.

Choose boundaries according to real domain boundaries. If a specific use case needs full `Person` information, a dedicated projection can be used for that use case. Do not place boundaries arbitrarily if the application frequently needs data on the other side.

Older examples using `@Depth` belong to the Neo4j-OGM generation of Spring Data Neo4j. In modern SDN, verify your version and prefer projections, aggregate boundaries, or custom Cypher with bounded paths instead of copying depth configurations from legacy documentation.

## 7. Multiple Branches in Custom Queries and Cartesian Product Bugs

Spring Data Neo4j processes query results record by record. When mapping a root entity with multiple relationships, you typically need one record containing the root node along with the corresponding sets of relationships and related nodes.

Suppose An has three friends and four colleagues. A naive query joining two independent branches:

~~~cypher
MATCH (p:Person {personId: $personId})
      -[knows:KNOWS]->(friend:Person)
MATCH (p)-[works:WORKS_WITH]->(colleague:Person)
RETURN p, knows, friend, works, colleague
~~~

With 3 friends and 4 colleagues, the result can produce 12 records for the same root `Person`. Each friend is repeated for every colleague and vice versa. When SDN maps these records into entities, duplicated rows can make results awkward or inconsistent with the intended structure.

### Aggregating Each Branch with collect

You can collect the relationships and nodes of the first branch before expanding the next branch:

~~~cypher
MATCH (p:Person {personId: $personId})
OPTIONAL MATCH (p)-[knows:KNOWS]->(friend:Person)
WITH p,
     collect(DISTINCT knows) AS knowsRelationships,
     collect(DISTINCT friend) AS friends
OPTIONAL MATCH (p)-[works:WORKS_WITH]->(colleague:Person)
RETURN p,
       knowsRelationships,
       friends,
       collect(DISTINCT works) AS workRelationships,
       collect(DISTINCT colleague) AS colleagues
~~~

The query gathers the `KNOWS` branch into collections first, then matches the `WORKS_WITH` branch. The result has one record for the root `Person` and collections holding each branch's elements. `DISTINCT` removes duplicate elements from the collections.

When using a custom query to return entities, returned relationships and nodes must match the domain class mapping. If the query only needs a summary, a DTO projection is usually cleaner than hydrating a full graph.

### Using Subqueries to Limit Each Branch Independently

If each branch requires its own item limit, correlated subqueries let you apply independent conditions per branch:

~~~cypher
MATCH (p:Person {personId: $personId})
CALL {
    WITH p
    OPTIONAL MATCH (p)-[:FOLLOWS]->(friend:Person)
    WITH friend
    ORDER BY friend.fullName
    LIMIT 10
    RETURN collect(friend.fullName) AS topFriends
}
CALL {
    WITH p
    OPTIONAL MATCH (p)-[:WORKS_WITH]->(colleague:Person)
    WITH colleague
    ORDER BY colleague.fullName
    LIMIT 5
    RETURN collect(colleague.fullName) AS closeColleagues
}
RETURN p.personId AS personId,
       p.fullName AS fullName,
       topFriends,
       closeColleagues
~~~

Each subquery executes for the current `p` node with its own limit: at most 10 followed names and 5 colleagues. Because the returned result is aggregated data, it can be mapped into a DTO rather than a full entity graph.

Correlated subqueries with `CALL { ... }` require a Neo4j version supporting this syntax. Check your database version before using it in production.

## 8. Reading Paths While Keeping One Record per Root

When querying multiple paths from the same root node, `MATCH path = ... RETURN path` normally produces multiple records, one per path. SDN does not automatically interpret a `path` variable as a complete entity graph to hydrate.

Returning `path` is useful when inspecting paths in Neo4j Browser or processing paths manually in the application. If you want SDN to map them into an entity graph, extract nodes and relationships into collections within the record rather than returning only the `path` variable.

If you need to map a root entity along with nodes and relationships across multiple paths, extract `nodes(path)` and `relationships(path)`, then aggregate them into one record for the root. You can use `collect` and `reduce` in the database to deduplicate overlapping elements.

Conceptual example:

~~~cypher
MATCH path = (root:Person {personId: $personId})
             -[:FOLLOWS*1..3]->
             (target:Person)
WITH root, collect(path) AS paths
WITH root,
     reduce(allNodes = [],
            path IN paths | allNodes + nodes(path)) AS nodeCandidates,
     reduce(allRelationships = [],
            path IN paths | allRelationships + relationships(path)) AS relationshipCandidates
RETURN root,
       reduce(uniqueNodes = [],
              n IN nodeCandidates |
              CASE
                  WHEN n IN uniqueNodes THEN uniqueNodes
                  ELSE uniqueNodes + n
              END) AS graphNodes,
       reduce(uniqueRelationships = [],
              r IN relationshipCandidates |
              CASE
                  WHEN r IN uniqueRelationships THEN uniqueRelationships
                  ELSE uniqueRelationships + r
              END) AS graphRelationships
~~~

This query illustrates:

1. Bounding paths from one to three hops.
2. Collecting paths for the same root.
3. Extracting nodes and relationships from each path.
4. Deduplicating repeated nodes and relationships.
5. Returning a single record for the root with merged collections.

Merging in the database reduces network transfer to the application, though paths still have to be generated and processed in database memory. For graphs with heavy branching, consider path limits and filters before running `collect`/`reduce` over large numbers of paths.

## 9. Choosing the Right Limiting Tool

| Need | Suitable Approach | Result |
|---|---|---|
| Only a few properties of a node | Interface or DTO projection | Skips undeclared properties and relationships |
| A fixed number of relationship levels | Multi-level projection | Reads graph matching the projection shape |
| A node type always marks an aggregate boundary | `@Node(aggregateBoundary = ...)` | Boundary nodes return only their ID |
| Traversing variable-depth relationships | Bounded Cypher variable-length path | Limits traversal hops |
| Independent max count per branch | Correlated subquery with `ORDER BY`/`LIMIT` | Bounds each branch separately |
| Multiple branches in one entity graph | `collect` and merge per branch | One record per root |
| Aggregated data for an API | Custom query returning DTO | Avoids hydrating the entire entity graph |

No single limit fits every situation. Start from the shape of data the use case needs to return, then choose the tool at the appropriate layer.

## 10. Caution When Saving a Partially Read Graph

A dangerous bug occurs when reading part of a graph for display, modifying a property, and then saving the entity as if the whole graph had been loaded.

For example, An has 20 `FOLLOWS` relationships, but a projection only reads the first 5 people. If the application converts that projection into a `Person` entity and calls `save`, SDN may synchronize relationships according to the current Java state. Relationships missing from the entity may be treated as removed from the model to be saved.

Therefore:

- Use projections/DTOs for read-only or display use cases.
- If you need to update an entity, load all properties and relationships that the business operation intends to persist.
- When an intentional partial save is needed, consider `Neo4jTemplate` projection APIs such as `saveAs` to update only fields and relationships present in the projection.
- Never take a truncated graph and use it as the complete data source for a `save` operation.

A projection can act as a blueprint for a save operation. However, if the goal is to preserve existing relationships, ensure the data to keep is loaded before saving.

## 11. Practice Exercises

Create a follow network with cycles and multiple branches:

~~~cypher
CREATE (an:Person {personId: "p-1", fullName: "An"})
CREATE (binh:Person {personId: "p-2", fullName: "Binh"})
CREATE (chi:Person {personId: "p-3", fullName: "Chi"})
CREATE (dung:Person {personId: "p-4", fullName: "Dung"})
CREATE (hoa:Person {personId: "p-5", fullName: "Hoa"})
CREATE (an)-[:FOLLOWS]->(binh)
CREATE (an)-[:FOLLOWS]->(chi)
CREATE (binh)-[:FOLLOWS]->(dung)
CREATE (chi)-[:FOLLOWS]->(hoa)
CREATE (dung)-[:FOLLOWS]->(an)
CREATE (hoa)-[:FOLLOWS]->(an)
~~~

Complete the following tasks:

1. Find people An follows directly via one relationship.
2. Find nodes reachable within at most two hops.
3. Find paths from An back to An and explain why that forms a cycle.
4. Write a projection fetching only An's name and the names of people An follows directly.
5. Write a DTO query returning An's name along with the count of followed people.
6. Add a `WORKS_WITH` branch and write a query collecting both branches without producing a Cartesian product.
7. Compare the number of nodes/relationships returned when reading the root entity versus using a projection.

Verification queries:

~~~cypher
MATCH (p:Person {personId: "p-1"})-[:FOLLOWS*1..2]->(target:Person)
RETURN DISTINCT target.personId, target.fullName
ORDER BY target.personId
~~~

~~~cypher
MATCH path = (p:Person {personId: "p-1"})
             -[:FOLLOWS*1..4]->
             (p)
RETURN path
~~~

~~~cypher
MATCH (p:Person {personId: "p-1"})-[r:FOLLOWS]->(target:Person)
RETURN p.personId,
       collect(DISTINCT r) AS relationships,
       collect(DISTINCT target) AS targets
~~~

After running them, answer:

- Which query generates multiple records for the same root?
- What happens if you omit the upper bound of a variable-length path?
- Why doesn't a projection follow a cycle declared in the domain entity?
- When should you use an aggregate boundary instead of a projection?
- Why shouldn't you save an entity read without its relationships?

## Conclusion

Cycles and multiple branches are natural graph structures, but they can cause read volume to grow rapidly. SDN supports self-referencing models via data-driven query creation; therefore, applications must actively define graph boundaries for each use case.

Bound paths with upper limits and Cypher filters, use projections to select needed properties/relationships, use aggregate boundaries for stable domain borders, and collect branches in custom queries so each root produces one record suitable for mapping. When saving data, only persist a graph that was fully loaded for the scope being updated to avoid unintentionally removing existing relationships.

## References

- [Spring Data Neo4j: Projections and aggregate boundaries](https://docs.spring.io/spring-data/neo4j/reference/projections/sdn-projections.html)
- [Spring Data Neo4j: Custom queries and mapping multiple relationships](https://docs.spring.io/spring-data/neo4j/reference/appendix/custom-queries.html)
- [Spring Data Neo4j: Query creation and graph handling on read](https://docs.spring.io/spring-data/neo4j/reference/appendix/query-creation.html)
- [Neo4j Cypher Manual: Variable-length paths](https://neo4j.com/docs/cypher-manual/current/patterns/variable-length-paths/)
- [Neo4j Cypher Manual: Paths with unique relationships](https://neo4j.com/docs/cypher-manual/current/patterns/unique-relationship-paths/)
