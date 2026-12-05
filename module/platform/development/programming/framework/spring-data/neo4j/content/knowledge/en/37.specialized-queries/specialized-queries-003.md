# Shortest Paths and Bounded Multi-Hop Queries

In a graph, a relationship is typically a single step on a path between two nodes. To find people connected to someone through friends of friends, or to find the route with the fewest legs between two locations, a query must traverse multiple relationships. Cypher supports variable-length paths, shortest paths, and bounded path patterns.

Spring Data Neo4j (SDN) lets you place these queries in a repository using `@Query` and map the results into entities, projections, or DTOs. Limiting depth and choosing the right return type makes queries predictable, reduces the volume of data sent back to the application, and avoids excessive graph expansion.

## 1. Example Model

Suppose an application has `Person` nodes connected by `KNOWS` relationships:

```text
(An)-[:KNOWS]->(Binh)-[:KNOWS]->(Chi)
  \                         /
   \------[:KNOWS]----------/
```

Each person has a unique `code`, a `name`, and a `status`. A relationship may have an `active` property indicating that the connection is still valid.

Minimal entity:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {
    @Id
    private String code;

    private String name;
    private String status;

    protected Person() {
    }

    public String getCode() { return code; }
    public String getName() { return name; }
    public String getStatus() { return status; }
}
```

A constraint helps Neo4j quickly identify the source and target nodes:

```cypher
CREATE CONSTRAINT person_code_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.code IS UNIQUE;
```

The examples use `code` as the anchor point. In a real system, choose constraints/indexes suited to your identifier properties or frequently searched properties.

## 2. Fixed-Length and Variable-Length Paths

A fixed-length path explicitly specifies the number of relationships:

```cypher
MATCH (a:Person {code: $sourceCode})-[:KNOWS]->(b:Person)
MATCH (b)-[:KNOWS]->(c:Person)
RETURN c;
```

This pattern traverses exactly two `KNOWS` hops. When the length can vary, you can use a quantified relationship:

```cypher
MATCH p = (source:Person {code: $sourceCode})
          -[:KNOWS]->{1,3}
          (target:Person)
RETURN target, p, length(p) AS hops;
```

`{1,3}` means repeating the relationship pattern from one to three times. The query returns `Person` nodes reachable from the source in up to three outgoing `KNOWS` hops.

Common quantifiers:

| Quantifier | Meaning |
|---|---|
| `+` | One or more repetitions in modern quantified relationships |
| `*` | Zero or more repetitions in modern quantified relationships |
| `{1,3}` | From one to three repetitions |
| `{2,5}` | From two to five repetitions |
| `{0,4}` | May take zero steps, or up to four steps |
| `{3}` | Exactly three repetitions |

If at least one relationship must be traversed, use a lower bound of `1`. A lower bound of `0` allows an empty path when the source node is also the target node; this can differ from the business meaning of "must be connected."

## 3. Quantified Relationships and Legacy Variable-Length Syntax

Modern Cypher supports quantified relationships, for example:

```cypher
MATCH p = (source:Person {code: $sourceCode})
          -[:KNOWS]->{1,4}
          (target:Person)
RETURN target, length(p) AS hops;
```

This is a concise syntax for a single repeated relationship pattern. Cypher also supports quantified path patterns when each step involves multiple nodes/relationships or requires conditions on intermediate nodes.

Earlier versions typically used variable-length relationships:

```cypher
MATCH p = (source:Person {code: $sourceCode})
          -[:KNOWS*1..4]->
          (target:Person)
RETURN target, length(p) AS hops;
```

`[:KNOWS*1..4]` is still supported for compatibility with older queries, but quantified relationships are the GQL-conformant syntax recommended for new queries. Quantified relationships place the repetition count after the entire relationship pattern; legacy variable-length syntax places `*` and bounds inside the square brackets. Note that an unbounded `*` in legacy variable-length relationships defaults to a lower bound of one, whereas `*` in modern quantified relationships means zero or more repetitions.

Keyword-style `SHORTEST` path selectors were introduced in Neo4j 5.21. If the application runs on an older Neo4j version, use `shortestPath()` or `allShortestPaths()` with variable-length relationships and verify syntax against the server version.

## 4. Restricting Relationship Direction and Type

Relationship direction determines which edges may be traversed:

```cypher
// Only traverse outgoing KNOWS relationships.
MATCH p = (source:Person {code: $sourceCode})-[:KNOWS]->{1,3}(target:Person)
RETURN target, p;
```

```cypher
// Only traverse incoming KNOWS relationships.
MATCH p = (source:Person {code: $sourceCode})<-[:KNOWS]-{1,3}(target:Person)
RETURN target, p;
```

```cypher
// Traverse KNOWS relationships in both directions.
MATCH p = (source:Person {code: $sourceCode})-[:KNOWS]-{1,3}(target:Person)
RETURN target, p;
```

Only omit the arrowhead when the business domain truly treats the relationship as bidirectional. If `FOLLOWS` is a directed relationship, turning it into an undirected pattern can surface invalid paths.

Multiple relationship types can be allowed:

```cypher
MATCH p = (source:Person {code: $sourceCode})
          -[:KNOWS|COLLEAGUE]-{1,3}
          (target:Person)
RETURN target, p;
```

Restricting relationship types keeps graph traversal from passing through relationships outside the domain of the query.

## 5. Finding a Shortest Path with SHORTEST

The `SHORTEST k` path selector chooses up to `k` shortest paths by relationship count for each source-target node pair:

```cypher
MATCH p = SHORTEST 1
          (source:Person {code: $sourceCode})
          -[:KNOWS]-{1,8}
          (target:Person {code: $targetCode})
RETURN p, length(p) AS hops;
```

In this example, `SHORTEST 1` returns one path with the fewest relationships from source person to target person, bounded to a maximum of eight hops. If no matching path exists, the query returns no rows.

Path length is measured by the number of relationships, not the sum of relationship weights. If multiple paths share the shortest length, `SHORTEST 1` picks one of them; do not rely on a stable tie-breaking order among tied paths.

## 6. Selecting All Tied Shortest Paths

If you need all paths that share the shortest length, use `ALL SHORTEST`:

```cypher
MATCH p = ALL SHORTEST
          (source:Person {code: $sourceCode})
          -[:KNOWS]-{1,8}
          (target:Person {code: $targetCode})
RETURN p, length(p) AS hops;
```

For example, there may be two paths that both consist of three relationships. `ALL SHORTEST` returns both. The number of tied paths can grow rapidly in highly branching graphs, so only use it when the application truly needs all results.

Related selectors:

| Selector | Meaning |
|---|---|
| `SHORTEST 1` | One shortest path |
| `SHORTEST k` | Up to the first k paths by length; selection among tied paths has no guaranteed order |
| `ALL SHORTEST` | All tied shortest paths |
| `SHORTEST k GROUPS` | Paths belonging to the k shortest length groups; each group contains paths of the same length |
| `ANY` or `ANY k` | Any one or k paths, with no guarantee of being shortest |

`SHORTEST 2 GROUPS` does not mean returning only two paths. It returns paths belonging to the two shortest length groups; each group may contain multiple paths.

## 7. Differences Between SHORTEST and shortestPath()

Before keyword-style path selectors, Cypher used two functions:

- `shortestPath(pattern)`, analogous to `SHORTEST 1`.
- `allShortestPaths(pattern)`, analogous to `ALL SHORTEST`.

Example of legacy syntax:

```cypher
MATCH p = shortestPath(
    (source:Person {code: $sourceCode})
    -[:KNOWS*1..8]-
    (target:Person {code: $targetCode})
)
RETURN p, length(p) AS hops;
```

The two legacy functions are still supported, though they are not GQL-conformant. The pattern passed to the function is restricted to a single variable-length relationship pattern; the lower bound should be `0` or `1`. Do not pass a quantified path pattern or append a second relationship pattern inside the function.

For new queries on Neo4j versions supporting path selectors, prefer `SHORTEST` and `ALL SHORTEST`. When compatibility with older servers is required, use the legacy functions and restrict the pattern according to their rules.

## 8. Filtering Edges Before Selecting the Shortest Path

A common pitfall is the placement of the `WHERE` clause. With path selectors, predicates placed inside the graph pattern can be applied before selecting paths; predicates in a `MATCH`-level `WHERE` clause are applied after path selection.

For example, finding the shortest path using only active relationships:

```cypher
MATCH p = SHORTEST 1
          (source:Person {code: $sourceCode})
          ((a:Person)-[r:KNOWS]->(b:Person) WHERE r.active = true){1,8}
          (target:Person {code: $targetCode})
RETURN p, length(p) AS hops;
```

The condition `r.active = true` sits inside the quantified path pattern, so each repetition only accepts active relationships; inactive edges are excluded before selecting the shortest path.

If the condition is placed in the graph `WHERE` clause:

```cypher
MATCH p = SHORTEST 1
          (source:Person {code: $sourceCode})
          -[:KNOWS]-{1,8}
          (target:Person {code: $targetCode})
WHERE all(r IN relationships(p) WHERE r.active = true)
RETURN p;
```

This acts as a post-filter. Cypher selects the shortest path first and then checks whether all relationships are active. If the shortest path contains an inactive edge, the query may return no results even though a longer path using only active edges exists.

When the business requirement is "the shortest path satisfying a condition," place the condition inside the node/relationship pattern or parenthesized path pattern so it acts as a pre-filter. Do not assume every `WHERE` clause is evaluated before shortest-path selection.

## 9. Filtering Intermediate Nodes in a Quantified Path Pattern

When conditions are needed on intermediate nodes, a quantified path pattern lets you place predicates on the repeated node pattern:

```cypher
MATCH p = SHORTEST 1
          (source:Person {code: $sourceCode})
          ((a:Person)-[:KNOWS]->(b:Person WHERE b.status = 'ACTIVE')){1,6}
          (target:Person {code: $targetCode})
RETURN p, length(p) AS hops;
```

The predicate `b.status = 'ACTIVE'` belongs to the repeated pattern, so only paths where the target node of each step is `ACTIVE` are considered. This suits cases where every intermediate node must satisfy a rule, such as an unlocked account or an open location.

A quantified path pattern can represent a step consisting of multiple nodes and relationships. A quantified relationship is more concise when only a single relationship pattern is repeated. Choose the simplest syntax that accurately expresses the required graph traversal.

## 10. Querying All Nodes Within N Hops

Not every problem requires a shortest path. Sometimes you simply need to find everyone reachable within up to three hops:

```cypher
MATCH (source:Person {code: $sourceCode})
      -[:KNOWS]->{1,3}
      (target:Person)
WHERE target.status = 'ACTIVE'
RETURN DISTINCT target.code AS code,
       target.name AS name
ORDER BY name;
```

This query returns target nodes at a distance of one, two, or three relationships. `DISTINCT` deduplicates people who can be reached via multiple paths.

If you need to know the minimum number of hops to reach each node, you can use a path selector partitioned per source/target pair:

```cypher
MATCH p = SHORTEST 1
          (source:Person {code: $sourceCode})
          -[:KNOWS]-{1,3}
          (target:Person)
RETURN target.code AS code,
       target.name AS name,
       length(p) AS minHops
ORDER BY minHops, name;
```

Path selection is partitioned per start-end node pair. When multiple target nodes match, the query can return a shortest path for each source/target pair rather than just one global path to an arbitrary target node. `ORDER BY` can then sort the nodes by distance.

## 11. Combining Multiple Graph Steps in One Query

A query can perform a bounded traversal and then continue to another node type. For example, finding companies where people in a three-hop network work:

```cypher
MATCH (source:Person {code: $sourceCode})
      -[:KNOWS]->{1,3}
      (candidate:Person)
WHERE candidate.status = 'ACTIVE'
WITH DISTINCT candidate
MATCH (candidate)-[:WORKS_AT]->(company:Company)
RETURN DISTINCT company.code AS code,
       company.name AS name
ORDER BY name
LIMIT $limit;
```

`WITH DISTINCT candidate` deduplicates traversal results before continuing to match the `WORKS_AT` relationship. This avoids duplicate work when a company has multiple employees in the network.

You can chain multiple patterns via `WITH`, using aggregation, filtering, and sorting at each stage. However, each graph expansion should have a clear purpose, appropriate relationship types, and suitable depth bounds.

## 12. Integrating Queries into a Spring Data Neo4j Repository

SDN supports custom Cypher via `@Query`. For queries returning full entities, the repository can return `Person`. For queries returning only a few properties or computed fields such as hop count, use a DTO projection.

Repository:

```java
import java.util.List;
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (source:Person {code: $sourceCode})
              -[:KNOWS]->{1,3}
              (target:Person)
        WHERE target.status = 'ACTIVE'
        RETURN DISTINCT target.code AS code,
               target.name AS name
        ORDER BY name
        """)
    List<ReachablePerson> findActivePeopleWithinThreeHops(
        @Param("sourceCode") String sourceCode
    );

    @Query("""
        MATCH p = SHORTEST 1
                  (source:Person {code: $sourceCode})
                  -[:KNOWS]-{1,8}
                  (target:Person {code: $targetCode})
        RETURN target.code AS targetCode,
               target.name AS targetName,
               length(p) AS hops
        """)
    Optional<PathSummary> findShortestPath(
        @Param("sourceCode") String sourceCode,
        @Param("targetCode") String targetCode
    );
}
```

DTO projection for the list of reachable nodes:

```java
public record ReachablePerson(String code, String name) {
}
```

DTO projection for the shortest path:

```java
public record PathSummary(
    String targetCode,
    String targetName,
    Long hops
) {
}
```

The aliases in `RETURN` must match the DTO property names. When no path exists, the method returns `Optional.empty()`. The numeric type of `length(p)` can be converted to `Long` in the DTO.

SDN supports interface-based and DTO-based projections. For custom queries, DTOs are more flexible when computed attributes like `hops` are needed. Avoid returning a domain entity containing only partial properties/relationships and then passing that object to a full save operation; SDN treats domain mapping as a complete model, and missing data may be overwritten or deleted when saved back.

## 13. Returning the List of Node Codes Along a Path

If the UI only needs to display a route, you can return a list of codes instead of full graph entities:

```cypher
MATCH p = SHORTEST 1
          (source:Person {code: $sourceCode})
          -[:KNOWS]-{1,8}
          (target:Person {code: $targetCode})
RETURN [n IN nodes(p) | n.code] AS route,
       length(p) AS hops;
```

DTO:

```java
import java.util.List;

public record PathCodes(List<String> route, Long hops) {
}
```

The `nodes(p)` list contains both the start node and the end node. If a path has three relationships, the node list typically has four elements. `relationships(p)` returns the relationships in order along the path; it can be used to retrieve relationship types or per-leg properties.

## 14. Shortest Path Does Not Mean Lowest Cost

Cypher's `SHORTEST` path selector optimizes by the number of relationships. It does not automatically sum edge properties such as `cost`, `distance`, or `travelTime`.

For example, consider two paths:

| Path | Relationships | Total Time |
|---|---:|---:|
| A → B → D | 2 | 90 minutes |
| A → C → E → D | 3 | 25 minutes |

`SHORTEST 1` picks the two-hop path A → B → D, even though the three-hop path is faster in travel time.

If you need to optimize by positive weights such as distance, time, or cost, consider Neo4j Graph Data Science (GDS), such as Dijkstra or A*. GDS algorithms support configuring a relationship weight property. They require a graph projection and a GDS library compatible with your deployed Neo4j version.

Conceptual example with Dijkstra over a projected named graph:

```cypher
MATCH (source:Station {code: $sourceCode}),
      (target:Station {code: $targetCode})
CALL gds.shortestPath.dijkstra.stream('transportGraph', {
    sourceNode: id(source),
    targetNode: id(target),
    relationshipWeightProperty: 'travelTime'
})
YIELD totalCost, path
RETURN totalCost, path;
```

`transportGraph` must be created beforehand and contain the exact nodes/relationships needed for computation. `travelTime` is the weight property on relationships in the named graph. Choose the algorithm based on weight semantics, graph scale, and path requirements; do not use `SHORTEST` when the business asks for minimum total cost.

## 15. Optimizing Multi-Hop Query Performance

Traversals can expand very quickly. If each node has an average of 10 matching relationships, the number of candidate paths can grow exponentially with depth. Several principles help keep this under control:

1. Anchor source and target nodes using labels and properties backed by indexes or unique constraints.
2. Specify explicit hop bounds rather than using unbounded lengths.
3. Choose the right relationship direction and types.
4. Place predicates inside the pattern when you want to filter out nodes/relationships before path selection.
5. Return only the properties or nodes needed; avoid returning entire paths if the UI only needs a DTO.
6. Use `DISTINCT` after traversal when a node can be reached through multiple paths.
7. Consider `SHORTEST 1` instead of `ALL SHORTEST` if only one route is needed.
8. Limit target count and result size; avoid finding all paths in large graphs.
9. Use `PROFILE` to inspect row counts, DB hits, and actual operators.

The Cypher planner can often use bidirectional breadth-first search effectively when a specific source/target node pair is identified. If a query produces many candidate source/target pairs, the planner may have to search paths for many pairs, increasing cost. Anchor start/end nodes as early as possible and inspect the query plan instead of guessing.

Example plan check:

```cypher
PROFILE
MATCH p = SHORTEST 1
          (source:Person {code: $sourceCode})
          -[:KNOWS]-{1,8}
          (target:Person {code: $targetCode})
RETURN length(p) AS hops;
```

Check for index seeks on the start/end nodes, the number of rows before the shortest-path operator runs, and DB hits. If the planner scans many nodes, review your constraints/indexes and the selectivity of input predicates.

## 16. Rules on Repeated Nodes and Relationships

In standard path matching, Cypher does not allow the same relationship to appear more than once in the same path. However, nodes may appear multiple times; thus, a path can contain cycles if the pattern allows it.

Bounding the number of hops remains important even when relationships cannot repeat. A highly branching graph can still generate a vast number of paths. If the business requires node-unique (simple) paths, choose the syntax and path semantics appropriate for your Cypher version and test thoroughly; do not confuse the default relationship-uniqueness rule with an acyclic path guarantee.

## 17. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Query returns too many results | Unbounded hop count or unfiltered relationship types | Use `{min,max}`, appropriate direction, and relationship types |
| No path found | Wrong relationship direction or lower bound too high | Check graph direction and actual data |
| Query returns shortest path violating business condition | Predicate placed in post-filter `WHERE` | Move condition into the node/relationship pattern before path selection |
| Only receives one of multiple tied paths | Using `SHORTEST 1` | Use `ALL SHORTEST` if all tied paths are needed |
| Results change across runs when ties occur | `SHORTEST k` does not guarantee order among tied paths | Use `ALL SHORTEST` or define an additional business criterion |
| Used `SHORTEST 2 GROUPS` but got more than two paths | `GROUPS` counts length groups, not paths | Use `SHORTEST k` to limit path count |
| Using shortest path but not minimizing time/cost | `SHORTEST` only counts relationships | Use GDS Dijkstra/A* with a weight property |
| Repository DTO mapping error | Cypher aliases do not match DTO names | Align aliases with constructor components |
| Returned entity missing relationships | Custom query only returns part of the graph | Use a DTO/projection for read models or load fully before writing |
| Slow query when finding one path | Source/target not anchored by index or too many candidate pairs | Use unique keys, filter endpoints, and inspect `PROFILE` |

## 18. Path Query Design Workflow

1. Determine whether the problem needs one shortest path, all tied shortest paths, or all nodes within N hops.
2. Identify relationship types and traversal direction.
3. Choose lower and upper bounds for the hop count.
4. Anchor source and target nodes by labels and indexed properties.
5. Place predicates inside the pattern if conditions must apply before path selection.
6. Choose `SHORTEST`, `ALL SHORTEST`, `SHORTEST k GROUPS`, or an appropriate bounded traversal query.
7. Choose entity, projection, or DTO return types based on what the caller needs.
8. If weights are required, switch to an appropriate GDS algorithm.
9. Run `EXPLAIN`/`PROFILE` and test graphs with branching, cycles, missing nodes, and tied paths.
10. Set result limits and monitor performance on production-like data.

## 19. Self-Check

1. What is the difference between a fixed-length path and a quantified relationship?
2. What does `-[:KNOWS]->{1,3}` mean?
3. Why can a lower bound of `0` return an empty path?
4. How do `SHORTEST 1` and `ALL SHORTEST` differ?
5. Does `SHORTEST 2 GROUPS` limit the number of paths or the number of length groups?
6. Why can a graph-pattern-level `WHERE` eliminate the shortest path without finding an alternative path?
7. When should you use a quantified path pattern instead of a quantified relationship?
8. Why is Cypher `SHORTEST` unsuitable for optimizing total relationship cost?
9. When should you use GDS Dijkstra or A*?
10. Why is a DTO projection more suitable than an entity when a custom query returns only part of the graph?
11. Why should source and target nodes be anchored with indexes/constraints?
12. Does Cypher's default prevention of repeated relationships in a path mean nodes cannot repeat?

## References

- [Neo4j Cypher Manual — Shortest paths](https://neo4j.com/docs/cypher-manual/current/patterns/shortest-paths/)
- [Neo4j Cypher Manual — Variable-length paths](https://neo4j.com/docs/cypher-manual/current/patterns/variable-length-paths/)
- [Neo4j Cypher Manual — Path selectors reference](https://neo4j.com/docs/cypher-manual/current/patterns/reference/shortest-paths/)
- [Neo4j Cypher Manual — Query plans and PROFILE](https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/execution-plans/)
- [Spring Data Neo4j — Projections](https://docs.spring.io/spring-data/neo4j/reference/repositories/projections.html)
- [Spring Data Neo4j — FAQ: Custom queries](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Neo4j Graph Data Science — Dijkstra Source-Target Shortest Path](https://neo4j.com/docs/graph-data-science/current/algorithms/dijkstra-source-target/)
- [Neo4j Graph Data Science — A* Shortest Path](https://neo4j.com/docs/graph-data-science/current/algorithms/astar/)
