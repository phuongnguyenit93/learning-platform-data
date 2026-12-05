# Multi-Step Queries, Paths, and Hop Limits

In Neo4j, a query typically follows relationships from a starting node to related nodes. When a business requirement needs data across multiple hops, Cypher lets you describe a path made of multiple nodes and relationships, or use a variable-length relationship pattern to traverse a bounded number of steps. Knowing how to limit traversal depth ensures queries express the exact requirement and avoid generating unnecessary paths.

With Spring Data Neo4j (SDN), these query patterns are often placed in a repository via `@Query`. Therefore, it is important to understand Cypher semantics before mapping results to entities or projections in Java.

## 1. Describing Paths Across Multiple Relationships

A path in Neo4j is a sequence of nodes connected by relationships. In Cypher, a pattern represents nodes with parentheses and relationships with dashes, arrows, or relationship expressions inside square brackets.

For example, a customer places an order and the order contains products:

```cypher
MATCH (c:Customer {customerId: $customerId})
      -[:PLACED]->(o:Order)
      -[:CONTAINS]->(p:Product)
RETURN c, o, p;
```

The pattern above describes two consecutive hops:

1. From `Customer`, follow the directed `PLACED` relationship to `Order`.
2. From `Order`, follow the directed `CONTAINS` relationship to `Product`.

The variables `c`, `o`, and `p` are reused in `RETURN` to retrieve data for each node. Explicitly specifying labels, relationship types, and direction makes the query express the exact graph structure to match.

You can also split the pattern across multiple `MATCH` clauses. The clauses are linked through shared variables:

```cypher
MATCH (c:Customer {customerId: $customerId})-[:PLACED]->(o:Order)
MATCH (o)-[:CONTAINS]->(p:Product)
RETURN DISTINCT p;
```

Here, the `o` variable joins the two pattern segments. If patterns do not share a variable and have no joining condition, the query can produce a Cartesian product of their matches. When chaining traversal steps, reuse the appropriate node or relationship variable.

## 2. Capturing an Entire Path in a Variable

Cypher lets you assign a path to a variable using `pathVariable = pathPattern`. You can then return the path or apply path functions to it.

```cypher
MATCH p = (c:Customer {customerId: $customerId})
          -[:PLACED]->(o:Order)
          -[:CONTAINS]->(product:Product)
RETURN p;
```

In this example, `p` is a path variable. Commonly used functions include:

| Function | Return value | Purpose |
|---|---|---|
| `length(p)` | Number of relationships in the path | Counts the number of hops |
| `nodes(p)` | List of nodes along the path | Inspects the entities traversed |
| `relationships(p)` | List of relationships along the path | Inspects link types or properties |

Example retrieving the hop count and node labels:

```cypher
MATCH p = (c:Customer {customerId: $customerId})
          -[:PLACED]->(o:Order)
          -[:CONTAINS]->(product:Product)
RETURN length(p) AS hops,
       [n IN nodes(p) | labels(n)] AS nodeLabels;
```

`length(p)` counts relationships, not nodes. A path with two relationships typically passes through three nodes. `nodes(p)` includes both the start and end nodes.

## 3. Traversing Variable-Length Relationships

In many problems, the number of hops is not fixed. For example, one person may connect to another through one, two, or three `KNOWS` relationships. Cypher supports variable-length relationship patterns using `*` and hop bounds:

```cypher
MATCH p = (start:Person {employeeId: $employeeId})
          -[:KNOWS*1..3]->(target:Person)
RETURN p, target, length(p) AS hops;
```

`*1..3` means the path contains at least one and at most three `KNOWS` relationships. Common variations include:

| Pattern | Meaning |
|---|---|
| `[:KNOWS*1]` | Exactly one `KNOWS` relationship |
| `[:KNOWS*2..4]` | From two to four relationships |
| `[:KNOWS*..4]` | From one to four relationships |
| `[:KNOWS*1..]` | One or more relationships, with no explicit upper bound |
| `[:KNOWS*0..3]` | From zero to three relationships |

When the lower bound is omitted, traditional variable-length relationship syntax defaults to starting at one hop. If zero-length paths should be allowed, explicitly specify `0` as the lower bound.

### Meaning of a Zero-Hop Path

`*0..3` allows results with paths of length zero. In that case, the start node can also be the end node without traversing any relationship. This can make sense when business rules treat an entity as reaching itself.

If the requirement strictly requires traversing at least one relationship, use `*1..3`. Choosing the lower bound prevents unexpectedly returning zero-hop matches.

### Filtering Nodes or Relationships Along a Path

Once a path variable is bound, you can use `nodes(p)` or `relationships(p)` to inspect each element:

```cypher
MATCH p = (start:Person {employeeId: $employeeId})
          -[:KNOWS*1..3]->(target:Person)
WHERE all(n IN nodes(p) WHERE n.active = true)
RETURN p, target;
```

The `all()` predicate requires every node on the path, including the start and end nodes, to have `active = true`. If you only need to check the target node, write the condition directly on `target`, such as `WHERE target.active = true`.

Relationship properties can be filtered the same way:

```cypher
MATCH p = (start:Person {employeeId: $employeeId})
          -[:KNOWS*1..3]->(target:Person)
WHERE all(r IN relationships(p) WHERE r.confirmed = true)
RETURN p;
```

This query keeps only paths where every relationship along the path has `confirmed = true`. If the property is missing or does not satisfy the condition, the path fails the `all()` predicate.

## 4. Finding the Shortest Path

Some business cases need the path with the fewest relationships between two nodes, such as finding the minimum number of intermediate connections between two people. Cypher provides `shortestPath()` to find a single shortest path and `allShortestPaths()` to retrieve all paths tied for the shortest length.

```cypher
MATCH (source:Person {employeeId: $sourceId})
MATCH (target:Person {employeeId: $targetId})
MATCH p = shortestPath((source)-[:KNOWS*1..6]->(target))
RETURN p, length(p) AS hops;
```

The path is searched within the specified pattern scope: following only `KNOWS`, in the arrow's direction, and up to six relationships. If multiple paths share the shortest length, `shortestPath()` returns one of them; use `allShortestPaths()` when you need all shortest paths.

Do not use shortest path merely to reduce result volume. Use it when the business requirement specifically asks for the fewest-hop path. If all qualifying paths are needed, use a normal pattern with an appropriate depth limit.

## 5. Limiting Depth to Control Queries

Traversal depth is the maximum number of relationships crossed from the start node. With variable-length syntax, the upper bound goes after `..`, for example `*1..4` allows up to four hops.

Depth limits have a pronounced impact when nodes have many relationships. Each additional hop can fan out to many more nodes; the number of paths to evaluate can therefore grow rapidly with depth and average branching factor per node.

Key principles when designing traversal queries:

1. Anchor the start node using a selective label and property, such as `Person` with `employeeId`.
2. Traverse only the needed relationship types and specify the right direction.
3. Set an upper bound matching the business scope, such as searching within three or four hops.
4. Return only the data you need. If only the target node is required, return `target` rather than the entire path `p`.
5. Use `DISTINCT` when you want to deduplicate target nodes reached via multiple distinct paths.
6. Verify the execution plan and metrics with `EXPLAIN` or `PROFILE` against realistic data.

For example, the following query restricts searching to people within at most three connections from a given person:

```cypher
MATCH (start:Person {employeeId: $employeeId})
      -[:KNOWS*1..3]->(target:Person)
RETURN DISTINCT target.employeeId, target.name;
```

`DISTINCT` here removes duplicate rows when a person can be reached through multiple paths. If the goal is to analyze each path individually, omit `DISTINCT` and return the path variable `p`.

`LIMIT` is no substitute for a depth limit. `LIMIT 20` caps the number of returned rows, not the traversal depth—Cypher may still explore beyond 20 relationships or nodes. To control hop count, place the bound directly in the relationship pattern, such as `*1..3`.

## 6. Combining Multi-Step Traversals in Spring Data Neo4j

SDN lets you declare custom Cypher with `@Query` in repositories. For example, the repository below finds people reachable from an employee within at most three `KNOWS` relationships:

```java
import java.util.List;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    @Query("""
        MATCH (start:Person {employeeId: $employeeId})
              -[:KNOWS*1..3]->(target:Person)
        RETURN DISTINCT target
        """)
    List<Person> findPeopleWithinThreeConnections(
            @Param("employeeId") String employeeId);
}
```

The query uses the `employeeId` parameter to locate the start node. `RETURN DISTINCT target` lets SDN map target nodes into a `Person` list without duplicating someone reachable via multiple paths.

If a service needs to execute multiple read/write queries as one business unit, place the repository calls inside a service method managed with `@Transactional`. For read-only traversal queries like the example above, setting depth limits and returning only the required data remains a query design responsibility.

## 7. Common Mistakes

| Mistake | Consequence | How to fix |
|---|---|---|
| Using `*` without specifying a depth range | Can generate huge numbers of paths and consume heavy resources | Set an upper bound matching business requirements |
| Using `*0..N` when at least one link is required | Can return zero-length paths | Use `*1..N` |
| Confusing `LIMIT` with hop count limits | Returned rows are capped, but traversal scope can still be huge | Bound hops directly inside the relationship pattern |
| Ignoring relationship direction | Query may fail to find paths matching stored data direction | Check stored direction and use the proper arrow; use undirected patterns when business rules allow both directions |
| Using multiple `MATCH` clauses with no shared variable | Can produce a Cartesian product and spike result counts | Share a node or relationship variable across pattern clauses |
| Returning the full path when only the end node is needed | Increases network transfer and application processing | Return only `target` or the needed properties |
| Using `shortestPath()` when all paths are needed | Drops other paths that may matter to business logic | Use a standard pattern or `allShortestPaths()` as appropriate |

## 8. Hands-On Practice: Finding People Within Three Connections

Create a small graph simulating an acquaintance network:

```cypher
CREATE
  (lan:Person {employeeId: 'P-01', name: 'Lan', active: true}),
  (minh:Person {employeeId: 'P-02', name: 'Minh', active: true}),
  (hoa:Person {employeeId: 'P-03', name: 'Hoa', active: true}),
  (nam:Person {employeeId: 'P-04', name: 'Nam', active: false}),
  (lan)-[:KNOWS]->(minh),
  (minh)-[:KNOWS]->(hoa),
  (hoa)-[:KNOWS]->(nam),
  (lan)-[:KNOWS]->(hoa);
```

Try the following queries:

```cypher
// A. Find people directly connected to Lan
MATCH (lan:Person {employeeId: 'P-01'})-[:KNOWS*1]->(target:Person)
RETURN target.name;

// B. Find people within at most two hops from Lan
MATCH p = (lan:Person {employeeId: 'P-01'})-[:KNOWS*1..2]->(target:Person)
RETURN target.name, length(p) AS hops;

// C. Keep only paths where every node is active
MATCH p = (lan:Person {employeeId: 'P-01'})-[:KNOWS*1..3]->(target:Person)
WHERE all(n IN nodes(p) WHERE n.active = true)
RETURN target.name, length(p) AS hops;

// D. Find a shortest path to Hoa
MATCH (lan:Person {employeeId: 'P-01'}),
      (hoa:Person {employeeId: 'P-03'})
MATCH p = shortestPath((lan)-[:KNOWS*1..3]->(hoa))
RETURN p, length(p) AS hops;
```

Explain why query A finds Minh and Hoa, query B can reach Hoa in one or two hops, and query C drops paths containing an inactive node. Query D selects one shortest path within at most three relationships. From those results, try changing the upper bound and observing how the number of paths or target nodes returned changes.

## Summary

Cypher expresses multi-step queries by chaining nodes and relationships inside patterns. Path variables let you access the full path, count relationships, and inspect nodes or relationships along the path. For variable-length relationships, `*min..max` syntax controls traversal depth; `shortestPath()` fits cases needing the shortest path. When integrating with Spring Data Neo4j, anchor the query on an appropriate start node, bound traversal depth, return only the data you need, and verify performance using execution plans.
