# Paths, Traversal Hops, Cycles, and High-Degree Nodes

In Neo4j, data is organized into nodes and relationships. A query typically starts at a node, follows one or more relationships, and arrives at target nodes. When working with Spring Data Neo4j (SDN), you can model nodes and relationships with entities, while multi-hop traversals, cycle detection, and statistics on highly connected nodes are usually expressed directly in Cypher.

This lesson uses an acquaintance network as its running example. Each `Person` is a node; a `KNOWS` relationship is directed from the person who knows to the person who is known. The same approach applies to service meshes, product catalogs, component dependency graphs, or recommendation systems.

## 1. What is a path in a graph?

A path is a sequence of nodes connected by relationships. For example:

```text
(An)-[:KNOWS]->(Bình)-[:KNOWS]->(Chi)-[:KNOWS]->(Dũng)
```

The path above contains four nodes and three relationships. In path queries, the number of hops is normally counted by the number of relationships traversed, not the number of nodes visited. Thus, the path above has a length of three hops.

Create a small network to practice with:

```cypher
MERGE (an:Person {id: 'p01', name: 'An'})
MERGE (binh:Person {id: 'p02', name: 'Bình'})
MERGE (chi:Person {id: 'p03', name: 'Chi'})
MERGE (dung:Person {id: 'p04', name: 'Dũng'})
MERGE (an)-[:KNOWS]->(binh)
MERGE (binh)-[:KNOWS]->(chi)
MERGE (chi)-[:KNOWS]->(dung)
MERGE (an)-[:KNOWS]->(dung)
```

An can reach Dũng directly in one hop, or via Bình and Chi in three hops. This example helps distinguish between finding all matching paths and finding a shortest path.

## 2. Matching paths with bounded length

Cypher uses variable-length syntax to find a sequence of relationships whose hop count falls within a range. The example below finds paths from An to Dũng with between one and four hops:

```cypher
MATCH p = (start:Person {id: $startId})-[:KNOWS*1..4]->(target:Person {id: $targetId})
RETURN p,
       length(p) AS hops,
       nodes(p) AS pathNodes,
       relationships(p) AS pathRelationships
ORDER BY hops
```

In this query pattern:

- `p` is the variable holding the entire matched path.
- `[:KNOWS*1..4]` requires following directed `KNOWS` relationships for at least one and at most four hops.
- `length(p)` returns the number of relationships in the path.
- `nodes(p)` returns the list of nodes in the order they appear along the path.
- `relationships(p)` returns the list of relationships in the order they are traversed.

You can replace the range with an exact hop count, such as `[:KNOWS*3]` to find paths of exactly three hops. If you omit the upper bound, the query can expand across a very large region of the graph. Therefore, choose bounds appropriate for the problem and data scale.

Relationship direction also directly affects the results. The pattern `-[:KNOWS]->` follows only the stored direction; the pattern `-[:KNOWS]-` allows matching in either direction. Use an undirected pattern only when the business domain genuinely treats the relation as bidirectional.

## 3. Finding shortest paths and counting hops

When you need the distance in number of relationships between two nodes, you can use `shortestPath`:

```cypher
MATCH p = shortestPath(
  (start:Person {id: $startId})-[:KNOWS*1..8]->(target:Person {id: $targetId})
)
RETURN p, length(p) AS hops
```

The query returns a shortest path found within a maximum of eight hops. If you need all paths sharing the same shortest length, use `allShortestPaths` with the same path pattern:

```cypher
MATCH p = allShortestPaths(
  (start:Person {id: $startId})-[:KNOWS*1..8]->(target:Person {id: $targetId})
)
RETURN p, length(p) AS hops
```

Both functions measure length by the number of relationships. They do not automatically compute weights such as time, cost, or trust level. If a problem requires a path with the lowest total weight, you need to model the weights and choose an appropriate algorithm, such as pathfinding algorithms in Graph Data Science when that library is installed.

Receiving no results means no qualifying path was found within the query's bounds. Also distinguish an empty result from a zero-hop distance: the pattern `*1..8` requires at least one hop, so the query does not treat the starting node as a zero-length path to itself.

## 4. Detecting cycles

A cycle is a path that starts and ends at the same node. For example, dependency relationships `A -> B -> C -> A` form a cycle. Cycles can indicate anomalous data in a hierarchy, circular service dependencies, or a closed group of relationships.

For a specific person, the following query finds cycles of length two to six hops starting and ending at that person:

```cypher
MATCH p = (start:Person {id: $personId})-[:KNOWS*2..6]->(start)
RETURN p, length(p) AS hops
ORDER BY hops
```

Reusing the variable `start` at the end of the pattern means the final node must be the same as the starting node. The bound `2..6` skips single-hop self-loops and limits the search scope. If the domain allows a relationship from a node to itself, you can adjust the lower bound to one.

To check only whether a cycle exists, there is no need to return the entire path:

```cypher
MATCH p = (start:Person {id: $personId})-[:KNOWS*2..6]->(start)
RETURN count(p) > 0 AS hasCycle
```

In validation problems, clearly define which relationship types form a cycle and what direction is meaningful. For example, dependency cycles usually need to be checked along `DEPENDS_ON`; if the query is undirected, a chain of relationships lacking a business-meaningful direction could inadvertently be flagged as a cycle.

## 5. High-degree nodes: degree

The degree of a node is the number of relationships connected to that node. A node with a high degree is often called a highly connected node or a hub. In a social network, this might be a person with many connections; in a service graph, it might be a component depended on by many other components.

The `degree(node)` function returns the total number of relationships attached to a node, counting both incoming and outgoing directions across all relationship types. You can rank nodes by this value:

```cypher
MATCH (person:Person)
RETURN person.id AS personId,
       person.name AS name,
       degree(person) AS degree
ORDER BY degree DESC
LIMIT 10
```

If you only care about `KNOWS` relationships, you can count that type specifically:

```cypher
MATCH (person:Person)
OPTIONAL MATCH (person)-[r:KNOWS]-()
RETURN person.id AS personId,
       person.name AS name,
       count(r) AS knowsDegree
ORDER BY knowsDegree DESC
```

The `OPTIONAL MATCH` pattern preserves people who do not yet have any `KNOWS` relationships; for them, `count(r)` evaluates to zero. The dashes without arrowheads in this pattern count relationships in both directions.

When you need to separate outgoing and incoming counts, count them in two separate steps:

```cypher
MATCH (person:Person)
OPTIONAL MATCH (person)-[outgoing:KNOWS]->()
WITH person, count(outgoing) AS outgoingCount
OPTIONAL MATCH (person)<-[incoming:KNOWS]-()
RETURN person.id AS personId,
       person.name AS name,
       outgoingCount,
       count(incoming) AS incomingCount
ORDER BY outgoingCount + incomingCount DESC
```

`WITH` aggregates the outgoing relationship count before matching incoming relationships, preventing the two counts from multiplying rows against each other. Degree only reflects the number of direct connections; by itself, it does not express influence, quality, or importance. Those questions may require additional business properties or other centrality measures.

## 6. Mapping nodes and querying with Spring Data Neo4j

SDN maps nodes to classes annotated with `@Node`, while relationship fields can be declared with `@Relationship`. A minimal example:

```java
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

    @Relationship(type = "KNOWS", direction = Relationship.Direction.OUTGOING)
    private Set<Person> knows = new HashSet<>();

    // Constructors, getters, and setters omitted.
}
```

`@Relationship` describes the relationship SDN maps when reading or writing the entity. For multi-hop path queries, we commonly write explicit Cypher to bound traversal depth and return only the required data. It is unnecessary to load the entire relationship network into the Java object graph.

A repository can declare a query to find people reachable within up to four hops:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

import java.util.List;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (start:Person {id: $startId})-[:KNOWS*1..4]->(target:Person)
        RETURN DISTINCT target
        """)
    List<Person> findReachableWithinFourHops(@Param("startId") String startId);
}
```

SDN maps the returned `target` nodes into `Person`. `DISTINCT` eliminates duplicates when the same person is reached via multiple paths. The parameter name `$startId` in Cypher must match the Java parameter passed in.

If the UI needs to display the shortest hop count to each person, you can return a projection containing only the necessary values:

```java
public interface ReachabilityView {
    String getTargetId();
    Long getHops();
}
```

```java
@Query("""
    MATCH p = (start:Person {id: $startId})-[:KNOWS*1..5]->(target:Person)
    RETURN target.id AS targetId, min(length(p)) AS hops
    ORDER BY hops, targetId
    """)
List<ReachabilityView> findReachableWithDistance(@Param("startId") String startId);
```

The aliases `targetId` and `hops` in the Cypher result match the projection property names. `min(length(p))` aggregates multiple paths to the same target into the smallest hop count. Projections let the application layer receive just the display data without loading full paths.

A similar approach can be used to return degree:

```java
public interface PersonDegreeView {
    String getPersonId();
    String getName();
    Long getDegree();
}
```

```java
@Query("""
    MATCH (person:Person)
    RETURN person.id AS personId,
           person.name AS name,
           degree(person) AS degree
    ORDER BY degree DESC
    LIMIT $limit
    """)
List<PersonDegreeView> findMostConnected(@Param("limit") int limit);
```

When a query is part of a business flow consisting of multiple reads and writes, place the transaction boundary at the service layer with `@Transactional` so the operations participate in the same Spring-managed transaction. For read-only flows, you can mark `readOnly = true` when appropriate for your application's configuration and data-access pattern. Do not treat this attribute as an authorization mechanism or a guarantee that the query cannot write data.

## 7. Optimizing path queries and connectivity statistics

Path queries can expand rapidly because each node can connect to many others. A few practical guidelines help keep costs under control:

1. **Start from a clearly identified node.** Use labels and an identifier property such as `Person.id` to narrow down the starting node. Create a uniqueness constraint on frequently used identifiers:

   ```cypher
   CREATE CONSTRAINT person_id IF NOT EXISTS
   FOR (person:Person)
   REQUIRE person.id IS UNIQUE
   ```

2. **Bound traversal depth.** Choose a hop range according to business requirements, such as `*1..4`. Avoid unbounded expansion without a clear reason.

3. **Traverse only the necessary relationship types.** `[:KNOWS*1..4]` typically narrows the search space better than traversing every relationship type.

4. **Return only the data you need.** If the UI only needs the target node and hop count, return those properties instead of the full `p`, `nodes(p)`, and `relationships(p)`.

5. **Limit results and deduplicate where appropriate.** `LIMIT` reduces the number of returned records; `DISTINCT` helps when multiple paths lead to the same node. However, `LIMIT` is no substitute for bounding traversal depth in the graph pattern.

6. **Measure the execution plan.** Use `EXPLAIN` to view the planned execution plan and `PROFILE` to run the query and observe row counts, DB hits, and expansion steps. Test queries with data close to production scale because node connectivity can dramatically alter cost.

In particular, `allShortestPaths` can return many paths if there are multiple routes with the same shortest length. Use it only when the application truly needs all of those routes. If you only need the distance, return the length or a compact projection.

## 8. Self-check exercises

Using the An, Bình, Chi, and Dũng network from the beginning, try answering the following questions in Cypher:

1. Find all paths from An to Dũng with at most three hops and return `length(p)`.
2. Find the shortest path from An to Dũng. How many hops does the result have?
3. Add a `Dũng -> An` relationship, then check for cycles starting from An.
4. Rank the four people by the number of `KNOWS` relationships connected to each person.
5. Write a repository method that returns only `Person` entities reachable within at most two hops from a `startId` passed as a parameter.

When finished, verify three points: hop count is measured by relationships; relationship direction in the Cypher pattern matches the data's meaning; and the SDN query returns the exact data type expected by the Java layer. This forms the foundation for building features such as connection recommendations, dependency cycle detection, and hub-node analysis on Neo4j.
