# Graph Traversal, Pattern Matching, and Depth Limiting

In the **graph database** NoSQL model, entities are represented as **nodes** and the relationships between them as **edges/relationships**. When you need to find acquaintances of acquaintances, authors of posts followed by friends, connection paths between two people, or related objects across a transaction chain, the core question is no longer simply fetching one record by key. The system must **traverse across edges** according to a set of rules.

Three essential skills for querying graphs effectively are:

1. **Graph traversal:** starting from one or more nodes and stepping across permitted edges, potentially over multiple hops.
2. **Pattern matching:** describing the shape of relationships to find using nodes, labels, edge types, edge directions, and property conditions.
3. **Depth limiting:** controlling the maximum number of edges traversed, preventing unbounded expansion and preserving exact business semantics.

This lesson uses a small collaboration network as an example, with **Neo4j-style Cypher** syntax. The concepts apply broadly to property graphs, though query syntax, path deduplication semantics, and optimization algorithms differ across Neo4j, Gremlin, openCypher-compatible engines, and other graph products. When applying these to a specific version, verify its corresponding semantics and features.

## 1. Understanding the components of a graph

A **property graph** typically includes:

| Component | Meaning | Example |
| --- | --- | --- |
| **Node** | An entity with an identifier, labels, and properties | `(:Person {id: 'u1', name: 'An'})` |
| **Label** | Categorizes a node | `Person`, `Post` |
| **Relationship** | An edge connecting two nodes, usually directed and typed | `(An)-[:FOLLOWS]->(Binh)` |
| **Relationship type** | Business meaning of the edge | `FOLLOWS`, `AUTHORED` |
| **Property** | Data on a node or edge | `name`, `createdAt`, `since` |
| **Path** | A contiguous sequence of nodes and relationships | An → Chi → Dung |
| **Hop / depth** | Number of edges traversed from the starting node | An → Chi is 1 hop, An → Chi → Dung is 2 hops |

In this lesson, `FOLLOWS` is a **directed** relationship: An following Binh does not automatically mean Binh follows An. Ignoring edge direction can produce results completely different from business requirements.

### 1.1. Sample graph

Suppose there are seven members and three posts:

~~~mermaid
flowchart LR
    An["An (u1)"] -->|FOLLOWS| Binh["Binh (u2)"]
    An -->|FOLLOWS| Chi["Chi (u3)"]
    Binh -->|FOLLOWS| Dung["Dung (u4)"]
    Chi -->|FOLLOWS| Dung
    Chi -->|FOLLOWS| Em["Em (u5)"]
    Dung -->|FOLLOWS| Giang["Giang (u6)"]
    Em -->|FOLLOWS| Giang
    Giang -->|FOLLOWS| An
    Ha["Ha (u7)"] -->|FOLLOWS| Chi
~~~

In addition to follow relationships, three members authored posts:

~~~text
Giang (u6) -[:AUTHORED]-> "NoSQL Fundamentals" (p1)
Dung  (u4) -[:AUTHORED]-> "Practical Graphs" (p2)
Em    (u5) -[:AUTHORED]-> "Query Indexing" (p3)
~~~

Notice three things in the diagram above:

- From An to Dung there are **two paths of length 2**: An → Binh → Dung and An → Chi → Dung.
- From An to Giang there are **paths of length 3**, via Dung or Em.
- There is a **cycle** Giang → An → Chi → Dung → Giang; if you keep following edges without bounds, paths can revisit earlier nodes.

These scenarios will help distinguish **path count**, **distinct target node count**, and **traversal depth**.

## 2. Initializing sample data with Cypher

You can practice in a test Neo4j database supporting Cypher. The statements below create nodes by business ID and use `MERGE` to avoid duplicating relationships when re-running the same dataset.

### 2.1. Declaring uniqueness for identifiers

~~~cypher
CREATE CONSTRAINT person_id IF NOT EXISTS
FOR (p:Person) REQUIRE p.id IS UNIQUE;

CREATE CONSTRAINT post_id IF NOT EXISTS
FOR (p:Post) REQUIRE p.id IS UNIQUE;
~~~

These statements illustrate constraint syntax in modern Neo4j. If the product or version you use has different syntax, adjust accordingly. IDs like `u1` and `p1` are **business identifiers**; never rely on engine-internal node IDs for long-term data linking.

### 2.2. Creating member nodes

~~~cypher
UNWIND [
  {id: 'u1', name: 'An'},
  {id: 'u2', name: 'Binh'},
  {id: 'u3', name: 'Chi'},
  {id: 'u4', name: 'Dung'},
  {id: 'u5', name: 'Em'},
  {id: 'u6', name: 'Giang'},
  {id: 'u7', name: 'Ha'}
] AS item
MERGE (p:Person {id: item.id})
SET p.name = item.name;
~~~

### 2.3. Creating follow relationships

~~~cypher
UNWIND [
  {from: 'u1', to: 'u2'},
  {from: 'u1', to: 'u3'},
  {from: 'u2', to: 'u4'},
  {from: 'u3', to: 'u4'},
  {from: 'u3', to: 'u5'},
  {from: 'u4', to: 'u6'},
  {from: 'u5', to: 'u6'},
  {from: 'u6', to: 'u1'},
  {from: 'u7', to: 'u3'}
] AS link
MATCH (a:Person {id: link.from})
MATCH (b:Person {id: link.to})
MERGE (a)-[:FOLLOWS]->(b);
~~~

Because edges are directed, `(a)-[:FOLLOWS]->(b)` and `(b)-[:FOLLOWS]->(a)` are two distinct relationships. `MERGE` here avoids duplicating identical edge patterns within the sample dataset, though in a real system you must define explicitly whether multiple edges of the same type are allowed between two nodes, such as when edges carry validity intervals or change history.

### 2.4. Creating posts and linking authors

~~~cypher
UNWIND [
  {id: 'p1', title: 'NoSQL Fundamentals', authorId: 'u6'},
  {id: 'p2', title: 'Practical Graphs', authorId: 'u4'},
  {id: 'p3', title: 'Query Indexing', authorId: 'u5'}
] AS item
MERGE (post:Post {id: item.id})
SET post.title = item.title
WITH item, post
MATCH (author:Person {id: item.authorId})
MERGE (author)-[:AUTHORED]->(post);
~~~

After running this, the dataset supports a compact set of queries to observe how the graph expands by step count:

| Question | Query needed |
| --- | --- |
| Who is directly followed by An? | 1 `FOLLOWS` edge |
| Who is followed by people An follows? | 2 `FOLLOWS` edges |
| Who is reachable within at most 3 hops from An? | Variable-length path traversal |
| Which posts were authored by people reachable within 3 hops? | Pattern matching `FOLLOWS` then `AUTHORED` |
| Shortest connection path from An to Giang? | Hop-count path search |

## 3. Pattern matching: how to read MATCH syntax

Cypher expresses a graph pattern in a diagram-like shape:

~~~cypher
MATCH (a:Person {id: 'u1'})-[:FOLLOWS]->(b:Person)
RETURN b.id, b.name;
~~~

Reading piece by piece:

- `(a:Person {id: 'u1'})`: find the node with label `Person` and ID `u1`, bind to variable `a`.
- `-[:FOLLOWS]->`: follow **one outgoing FOLLOWS edge** from `a`.
- `(b:Person)`: target node must have label `Person`, bind to variable `b`.
- `RETURN`: project the fields to return.

With the sample data, the result is **Binh and Chi**.

### 3.1. Edge direction changes the question

The following three patterns are not equivalent:

~~~cypher
// Who does An follow?
MATCH (:Person {id: 'u1'})-[:FOLLOWS]->(p:Person)
RETURN p.name;
~~~

~~~cypher
// Who is following An?
MATCH (:Person {id: 'u1'})<-[:FOLLOWS]-(p:Person)
RETURN p.name;
~~~

~~~cypher
// Who has any FOLLOWS edge connected to An, regardless of direction?
MATCH (:Person {id: 'u1'})-[:FOLLOWS]-(p:Person)
RETURN DISTINCT p.name;
~~~

In the current data, the person following An is **Giang**; An follows **Binh and Chi**. The third query fetches adjacent nodes in either direction, so it can return all three people.

**Never omit edge direction just to get more results.** In authorization, payment, or approval chains, reversing direction can completely corrupt the meaning of the relationship.

### 3.2. Fixed multi-relationship patterns

To find people followed by **people An follows**:

~~~cypher
MATCH (an:Person {id: 'u1'})-[:FOLLOWS]->(middle:Person)
      -[:FOLLOWS]->(candidate:Person)
RETURN candidate.id AS id,
       candidate.name AS name,
       count(DISTINCT middle) AS viaPeople
ORDER BY id;
~~~

Expected result:

| id | name | viaPeople |
| --- | --- | ---: |
| u4 | Dung | 2 |
| u5 | Em | 1 |

Dung appears via two intermediate nodes, Binh and Chi; `count(DISTINCT middle)` reports the number of distinct intermediate people. **One target node can match the same pattern through multiple paths.**

### 3.3. Combining pattern matching with properties

You can add predicates on nodes:

~~~cypher
MATCH (an:Person {id: 'u1'})-[:FOLLOWS]->(p:Person)
WHERE p.name STARTS WITH 'B'
RETURN p.id, p.name;
~~~

The result is Binh. Property predicates can filter results, yet actual cost depends on **where the predicate is applied in the execution plan**, selectivity, and indexes. Do not assume every `WHERE` placed after a long pattern reduces upfront traversal work.

### 3.4. Patterns requiring multiple simultaneous relationships

Suppose you want people who are both followed by An and have authored a post:

~~~cypher
MATCH (an:Person {id: 'u1'})-[:FOLLOWS]->(author:Person)
MATCH (author)-[:AUTHORED]->(post:Post)
RETURN author.name, post.title;
~~~

With the sample dataset, An directly follows Binh and Chi; neither has authored a post, so the query returns no rows. This is **accurate according to the pattern**, not a bug. If the requirement is "posts by people reachable within three hops", the traversal part must change, as shown in the next sections.

## 4. What is graph traversal?

A **traversal** query starts at a known node, inspects eligible outgoing or incoming edges, and expands to newly reached nodes. Stepping across one edge counts as **one hop**.

Starting from An in the sample graph:

~~~text
Depth 0: An
Depth 1: Binh, Chi
Depth 2: Dung, Em
Depth 3: Giang
Depth 4: Can loop back to An via edge Giang -> An
~~~

This lists **unique nodes by minimum hop distance**. If counting **all paths**, Dung has two paths of length 2, Giang has multiple paths of length 3, and the count can grow much larger.

### 4.1. BFS: breadth-first search

**Breadth-first search (BFS)** visits nodes 1 hop from the start first, then 2 hops, 3 hops, and so on. On an unweighted graph, BFS is well suited to finding the **minimum number of edges** from one node to others.

~~~text
Initial queue:   [An]
Process An:      add Binh, Chi (depth=1)
Process Binh:    add Dung (depth=2)
Process Chi:     add Em; Dung already discovered
Process Dung:    add Giang (depth=3)
Process Em:      Giang already discovered
Process Giang:   An already discovered; do not re-expand
~~~

With a global `visited` set, each node is enqueued only on first discovery. In standard BFS, that first visit yields the shortest hop distance in an unweighted graph.

### 4.2. DFS: depth-first search

**Depth-first search (DFS)** advances down one branch until hitting a limit or running out of eligible edges, then backtracks to try other branches.

One possible order is:

~~~text
An -> Binh -> Dung -> Giang
               backtrack
An -> Chi -> Em -> Giang
~~~

DFS order depends on edge iteration order and does not guarantee the first path found has the **fewest hops**. DFS fits connectivity checks, cycle detection, or backtracking search; for shortest-hop requirements, BFS is usually a better starting point.

### 4.3. Not every Cypher MATCH "runs BFS" or "runs DFS"

When writing Cypher, you typically describe the **result pattern to match**, while the engine chooses execution operators via its query planner. A multi-edge pattern does not force the engine to run a naive BFS or DFS like a hand-written program.

Distinguish:

- **Algorithmic model:** BFS/DFS explain how expansion and visited tracking behave.
- **Query language:** `MATCH` describes the nodes/edges/paths to find.
- **Engine:** picks index seeks, node expansions, joins, filters, or specialized path operators.

To see what the engine actually does, use **EXPLAIN** and **PROFILE** on representative queries and data.

## 5. Matching variable-length paths

In practical problems, you often do not know upfront the exact number of edges to cross. For instance, "find people An can reach via at most three follow steps".

A familiar Cypher form:

~~~cypher
MATCH path = (an:Person {id: 'u1'})-[:FOLLOWS*1..3]->(p:Person)
WHERE p <> an
RETURN p.id AS id, p.name AS name,
       min(length(path)) AS minHops
ORDER BY minHops, id;
~~~

`*1..3` denotes **paths containing 1 to 3 outgoing `FOLLOWS` edges** from An. `length(path)` is the edge count of the matched path; `min(...)` groups paths sharing the same target node to take the minimum hop count.

Result on the sample data:

| id | name | minHops |
| --- | --- | ---: |
| u2 | Binh | 1 |
| u3 | Chi | 1 |
| u4 | Dung | 2 |
| u5 | Em | 2 |
| u6 | Giang | 3 |

### 5.1. Comparing length bounds

| Illustrative syntax | Meaning |
| --- | --- |
| `-[:FOLLOWS]->` | Exactly 1 edge |
| `-[:FOLLOWS*2..2]->` | Exactly 2 edges |
| `-[:FOLLOWS*1..3]->` | From 1 to 3 edges |
| `-[:FOLLOWS*0..3]->` | From 0 to 3 edges, may include the start node |
| `-[:FOLLOWS*..3]->` | Up to 3 edges per Cypher version semantics |

Some newer Cypher versions also provide **quantified path patterns** and **quantified relationships** with different syntax. The examples here intentionally use the classic variable-length form so learners clearly see min/max hop semantics; check supported syntax for your specific product.

A **zero-length path** is a special case: zero edges are traversed, so the start node can also be the end node. If the business requirement says "people other than An", exclude An explicitly.

### 5.2. Paths differ from target nodes

Query:

~~~cypher
MATCH path = (an:Person {id: 'u1'})-[:FOLLOWS*2..2]->(p:Person)
RETURN p.id AS id,
       [n IN nodes(path) | n.name] AS route
ORDER BY id, route;
~~~

Returns **paths**, not just a list of people:

~~~text
u4 | ["An", "Binh", "Dung"]
u4 | ["An", "Chi", "Dung"]
u5 | ["An", "Chi", "Em"]
~~~

If you only want **distinct target people**, use:

~~~cypher
MATCH (:Person {id: 'u1'})-[:FOLLOWS*2..2]->(p:Person)
RETURN DISTINCT p.id, p.name;
~~~

If you want to **count paths**, use `count(path)`, but verify the engine's exact definition of a valid path: whether revisiting nodes, repeating relationships, or traversing parallel edges is permitted. Counting paths is not the same as counting nodes, and the two serve different purposes.

### 5.3. Depth limiting is a business condition

Suppose the application defines an "acquaintance" as someone within **at most two hops** of An. Then Giang (at 3 hops) is **not a valid result**, even though a connection path exists.

Therefore:

~~~cypher
MATCH (:Person {id: 'u1'})-[:FOLLOWS*1..2]->(p:Person)
RETURN DISTINCT p.id, p.name;
~~~

cannot blindly be replaced by a 1–5 hop query with `LIMIT 5`. A **depth bound** restricts the length of each path; **LIMIT** restricts the number of output rows after processing. They serve completely different purposes.

## 6. Combining traversal with pattern matching: post recommendations

Requirement: "Find posts authored by people An can reach through at most three `FOLLOWS` edges".

The pattern has two parts:

~~~text
(An)-[:FOLLOWS*1..3]->(Author)-[:AUTHORED]->(Post)
~~~

Query:

~~~cypher
MATCH (an:Person {id: 'u1'})-[:FOLLOWS*1..3]->(author:Person)
MATCH (author)-[:AUTHORED]->(post:Post)
WHERE author <> an
RETURN DISTINCT post.id AS postId,
       post.title AS title,
       author.name AS author
ORDER BY postId;
~~~

With the sample data, the result includes:

| postId | title | author |
| --- | --- | --- |
| p1 | NoSQL Fundamentals | Giang |
| p2 | Practical Graphs | Dung |
| p3 | Query Indexing | Em |

Giang can be reached via multiple 3-hop paths. Without `DISTINCT`, a post by Giang could appear multiple times because multiple paths match the same author.

### 6.1. Why does edge direction matter?

`(an)-[:FOLLOWS*1..3]->(author)` means **An directly or indirectly follows the author** through a chain of followed users.

If you write:

~~~cypher
MATCH (an:Person {id: 'u1'})-[:FOLLOWS*1..3]-(author:Person)
~~~

then the query can step both forward and backward, unintentionally pulling in people who follow An or unrelated connections. That might match an "undirected social connection" problem, but it is wrong for a "follow network" requirement.

### 6.2. Filter early and anchor queries on concrete nodes

Two principles are generally helpful:

1. **Start from a high-selectivity node**, such as `Person{id:'u1'}` backed by a constraint/index.
2. **Constrain edge types, labels, and properties** as specifically as possible for the target access pattern.

Compare:

~~~cypher
// Start from one known person.
MATCH (an:Person {id: 'u1'})-[:FOLLOWS*1..3]->(p:Person)
RETURN DISTINCT p.id;
~~~

against:

~~~cypher
// No specific anchor: may have to evaluate huge numbers of starting points.
MATCH (a:Person)-[:FOLLOWS*1..3]->(b:Person)
RETURN DISTINCT a.id, b.id;
~~~

The second query answers a different question: finding **every pair** of people connected within 1–3 hops. It can generate vastly larger intermediate result sets despite having the exact same maximum depth.

## 7. Shortest paths and length limits

A frequent problem is: "Can An reach Giang, and what is the minimum number of follow steps required?".

In an **unweighted** graph, the shortest path is the one with the **fewest edges**. In the example, the following paths all have length three:

~~~text
An -> Binh -> Dung -> Giang
An -> Chi  -> Dung -> Giang
An -> Chi  -> Em   -> Giang
~~~

An illustrative query:

~~~cypher
MATCH (an:Person {id: 'u1'})
MATCH (giang:Person {id: 'u6'})
MATCH path = shortestPath((an)-[:FOLLOWS*..4]->(giang))
RETURN [n IN nodes(path) | n.name] AS people,
       length(path) AS hops;
~~~

`shortestPath` in classic syntax finds **one minimum-hop path** satisfying the pattern. When multiple shortest paths of equal length exist, do not expect it to always pick the exact same path across runs or execution plans.

If the domain needs **all shortest paths** (and your Cypher version supports the corresponding syntax), consider:

~~~cypher
MATCH (a:Person {id: 'u1'})
MATCH (b:Person {id: 'u6'})
MATCH path = allShortestPaths((a)-[:FOLLOWS*..4]->(b))
RETURN [n IN nodes(path) | n.id] AS route, length(path) AS hops;
~~~

In practice, the number of shortest paths can be large. Returning "all" paths should be bounded according to application intent; some problems only need the **distance** or **one explanation route**.

### 7.1. Length limits and not finding a path

If you search for a path An → Giang with a limit of **at most 2 hops**, the result is empty. That **does not prove the two people are disconnected in the entire graph**; it only proves no qualifying path exists within the examined bound.

In APIs, distinguish:

- `FOUND`: a path was found within the query scope.
- `NOT_FOUND_WITHIN_LIMIT`: no path satisfied the condition and bound.
- `TIMED_OUT` or `RESOURCE_LIMIT`: the query did not finish, so the answer is unknown.

Confusing a timeout with "no path exists" can corrupt authorization, recommendation, or risk analysis outcomes.

### 7.2. Fewest hops is not lowest cost

If edges carry weights such as `cost`, `distance`, `risk`, or `travelTime`, the fewest-hop path can differ from the **lowest total-weight** path.

Example:

~~~text
A -> B -> D      2 hops, total cost = 100
A -> C -> E -> D 3 hops, total cost = 15
~~~

To find the **minimum-weight** path, use an appropriate algorithm such as Dijkstra (for non-negative weights) or the product's graph algorithms library rather than shortest-hop search alone. Depth can still be an independent constraint: "minimum cost within at most 4 steps" differs from "fewest steps".

## 8. Cycles and repetition semantics in paths

The sample graph contains a cycle:

~~~text
An -> Chi -> Dung -> Giang -> An
~~~

If we kept expanding from An without bounds, we could conceptually loop around the cycle arbitrarily many times. On large datasets, a dense relationship network can generate an enormous number of paths.

### 8.1. Nodes and relationships do not share the same "already visited" rule

There are three common path definitions:

| Rule | Meaning | Consequence |
| --- | --- | --- |
| **Walk** | Can revisit nodes and edges mathematically | Infinite number of walks on a graph with cycles |
| **Trail** | Does not repeat the same relationship in one path | Can revisit an earlier node via a different edge |
| **Simple path** | Does not repeat any node in a path | Excludes paths returning to an earlier node |

In Cypher, relationship-uniqueness semantics for path matching depend on the syntax and supported mode; **never assume a variable-length pattern automatically enforces unique nodes only**.

Example finding 4-hop cycles starting from An:

~~~cypher
MATCH path = (start:Person {id: 'u1'})
             -[:FOLLOWS*4..4]->
             (finish:Person {id: 'u1'})
RETURN [n IN nodes(path) | n.name] AS route;
~~~

This can find An → Binh → Dung → Giang → An and An → Chi → Dung → Giang → An; they return to **the same node An** without needing to reuse any relationship.

### 8.2. When must revisiting nodes be avoided?

If the task is "recommend unseen people in the connection network", returning to An makes no sense. You can exclude the start node from results:

~~~cypher
MATCH (an:Person {id: 'u1'})-[:FOLLOWS*1..4]->(candidate:Person)
WHERE candidate <> an
RETURN DISTINCT candidate.id, candidate.name;
~~~

The predicate above only excludes **An as the end node**; it **does not guarantee all intermediate nodes along the path are distinct**.

If the requirement genuinely demands a *simple path*, one way to express it in some Cypher versions is constraining the path's nodes:

~~~cypher
MATCH path = (a:Person {id: 'u1'})-[:FOLLOWS*1..4]->(b:Person)
WITH path, nodes(path) AS ns
WHERE all(n IN ns WHERE single(m IN ns WHERE m = n))
RETURN [n IN ns | n.id] AS route;
~~~

This illustrative predicate requires **every node in the list to appear exactly once**. However, if the engine first enumerates vast numbers of candidate paths before filtering, the cost can be high. For complex traversals, evaluate whether the engine or algorithm supports a **uniqueness policy** during expansion itself.

### 8.3. Visited set in application algorithms

If you only need **which nodes are reachable within 3 hops** or **minimum distance**, a visited set prevents revisiting the same node. Yet if the goal is **enumerating all paths**, a global visited set can wrongly prune valid paths reaching the same node through different intermediates.

Example:

~~~text
An -> Binh -> Dung
An -> Chi  -> Dung
~~~

If DFS marks Dung as globally "visited" after the first path, it will skip the second path. That is right when only **distinct target nodes** matter, but wrong when **counting possible routes**.

## 9. Why must depth be limited?

Suppose a node has **10 outgoing edges** on average. In the simple case ignoring node collisions where every edge reaches a new node:

| Depth | New nodes potentially examined at that level | Cumulative nodes from level 0 to that level |
| ---: | ---: | ---: |
| 0 | 1 | 1 |
| 1 | 10 | 11 |
| 2 | 100 | 111 |
| 3 | 1,000 | 1,111 |
| 4 | 10,000 | 11,111 |
| 5 | 100,000 | 111,111 |

With average branching factor `b` and depth `d`, tree-structured candidate paths can grow roughly like `b^d`. This is an **illustrative estimate to visualize combinatorial explosion**, not an exact formula for all graphs: converging edges, cycles, filters, and uniqueness rules alter actual counts.

### 9.1. What does excessive depth cause?

- **Expanding huge numbers of edges:** heavy CPU, memory, and storage access.
- **Duplicate results:** many paths lead to the same node, requiring `DISTINCT` or aggregation.
- **High-degree nodes (supernodes):** a single account or entity with millions of edges can make even one hop expensive.
- **Unpredictable latency:** two starting nodes with the same depth limit but very different edge counts lead to vastly different costs.
- **Low-signal results:** connections 8–10 hops away may carry no value for social recommendations even if a query returns millions of objects.

**Depth limiting is both a technical decision and a business decision.** Depending on the problem, 2 hops may suffice for friends-of-friends and 3–4 hops for connection recommendations, yet there is no universal default threshold for every graph.

### 9.2. Depth, result count, and execution time

These are three distinct limits:

| Limit | Question | Example |
| --- | --- | --- |
| **Depth / hop limit** | How long can each path be at most? | `*1..3` |
| **Result limit** | How many result rows should the client receive? | `LIMIT 20` |
| **Execution budget** | How much time/resource may the query consume? | Timeout, quota, memory cap |

If you write:

~~~cypher
MATCH (a:Person {id: 'u1'})-[:FOLLOWS*1..10]->(p:Person)
RETURN DISTINCT p.id
LIMIT 20;
~~~

then **`LIMIT 20` is not a guarantee that traversal inspects only 20 nodes or 20 edges**. The query may generate or inspect huge numbers of intermediate matches, especially when filtering, `DISTINCT`, sorting, or aggregation is involved.

For production safety, combine reasonable depth limits with high-selectivity starting nodes, edge/node filters, output limits, and execution budgets supported by the DBMS.

## 10. Breadth-first traversal in Java: understanding visited and maxDepth

A small BFS implementation clarifies the idea independently of any engine:

~~~java
import java.util.*;

public class GraphTraversalDemo {
    public static Map<String, Integer> reachableWithin(
            Map<String, List<String>> adjacency,
            String start,
            int maxDepth) {

        if (maxDepth < 0) {
            throw new IllegalArgumentException("maxDepth must be >= 0");
        }

        Map<String, Integer> distance = new LinkedHashMap<>();
        Queue<String> queue = new ArrayDeque<>();

        distance.put(start, 0);
        queue.add(start);

        while (!queue.isEmpty()) {
            String current = queue.remove();
            int depth = distance.get(current);
            if (depth >= maxDepth) {
                continue;
            }

            for (String next : adjacency.getOrDefault(current, List.of())) {
                if (!distance.containsKey(next)) {
                    distance.put(next, depth + 1);
                    queue.add(next);
                }
            }
        }

        // Return only nodes other than start; remove this line if depth=0 is needed.
        distance.remove(start);
        return distance;
    }

    public static void main(String[] args) {
        Map<String, List<String>> graph = Map.of(
            "u1", List.of("u2", "u3"),
            "u2", List.of("u4"),
            "u3", List.of("u4", "u5"),
            "u4", List.of("u6"),
            "u5", List.of("u6"),
            "u6", List.of("u1"),
            "u7", List.of("u3")
        );

        System.out.println(reachableWithin(graph, "u1", 3));
    }
}
~~~

Expected BFS distance output:

~~~text
{u2=1, u3=1, u4=2, u5=2, u6=3}
~~~

The program uses `distance` as both a distance map and a **visited set**. Each node is enqueued once at its minimum hop count; later longer routes do not re-expand it.

### 10.1. Why is there the check `depth >= maxDepth`?

At depth `maxDepth`, we **still accept the current node as a valid result**, but **do not step out along any further edges**. If depth is checked carelessly after adding neighbors, the program could enqueue nodes beyond the bound.

### 10.2. Complexity

For standard BFS on an adjacency-list graph traversing the reachable subgraph:

\[
O(V + E)
\]

where `V` is the number of visited nodes and `E` is the number of inspected edges. With `maxDepth`, the algorithm expands only within the bound; cost depends on the nodes/edges actually visited, not necessarily the entire graph.

For queries **enumerating all paths**, cost can be much higher because the same node is reached along many different paths. Therefore, never mechanically apply node-unique BFS complexity to every variable-length Cypher query.

### 10.3. Expanding by node or by state?

The algorithm above tracks only `nodeId`. If a problem requires:

- Crossing at most two `FOLLOWS` edges, then one `AUTHORED` edge.
- Never reusing the same relationship within a path.
- Stepping only through non-blocked nodes that have not appeared **within that specific path**.
- Bounding total weight or following a state-transition rule set.

then traversal state may need to include **node + step count + traversed edge types + cost + path history**. A simple node-level visited set can prune valid branches and is no longer sufficient to model the problem accurately.

## 11. Comparing pattern matching with manual traversal

| Dimension | Declarative Cypher MATCH | Manual traversal in application code |
| --- | --- | --- |
| Expression | State node/edge patterns and predicates to match | Write loops, queue/stack, visited set, and filters |
| Strengths | Clear expression of relationships; engine can optimize with indexes and storage | Flexible for custom rules, early stopping, and specialized state |
| Risks | Overly broad patterns can expand huge numbers of paths; syntax/engine dependent | Many network round trips if fetching node/edge via API; easy to introduce concurrency or cycle bugs |
| Depth | Expressed directly in variable-length/quantified patterns | Checked with a `depth` variable |
| Duplicate nodes | Use `DISTINCT`, aggregation, or appropriate path semantics | Use visited set when unique nodes are required |
| Performance inspection | `EXPLAIN`, `PROFILE`, DB metrics | Tracing, query counts, caches, and application profiling |

If you already use a graph database for traversal, pulling millions of edges into Java before traversing usually causes heavy data transfer overhead. Conversely, specialized algorithms or batch processing in the application layer can be justified in certain cases. The choice depends on query style and engine capabilities.

## 12. Advanced pattern matching: multiple conditions and combined relationships

### 12.1. Finding a post's author, then the author's followers

~~~cypher
MATCH (author:Person)-[:AUTHORED]->(post:Post {id: 'p2'})
MATCH (follower:Person)-[:FOLLOWS]->(author)
RETURN follower.name AS followerName,
       author.name AS authorName,
       post.title AS postTitle;
~~~

In the sample data, post `p2` was authored by Dung; Dung's followers are Binh and Chi. This query starts from a **specific postId**, then traces back to the author and follow relationships.

Starting without `Post{id:'p2'}` and matching all posts and all followers answers a different question with a much larger scope.

### 12.2. Requiring two relationship branches simultaneously

For example, "people followed by both Binh and Chi":

~~~cypher
MATCH (binh:Person {id: 'u2'})-[:FOLLOWS]->(p:Person)
MATCH (chi:Person {id: 'u3'})-[:FOLLOWS]->(p)
RETURN DISTINCT p.id, p.name;
~~~

The result is Dung. Here, `p` is the **same node variable** appearing in both patterns; hence it must satisfy both relationships, analogous to intersecting two neighbor sets.

### 12.3. When to use OPTIONAL MATCH?

If you want to return everyone An follows, **including people who have not written any posts**, a mandatory pattern connecting to Post will filter out anyone without posts.

~~~cypher
MATCH (an:Person {id: 'u1'})-[:FOLLOWS]->(p:Person)
OPTIONAL MATCH (p)-[:AUTHORED]->(post:Post)
RETURN p.name, collect(post.title) AS titles
ORDER BY p.name;
~~~

`OPTIONAL MATCH` keeps matched people even when no Post node matches, similar in concept to a left outer join. Note that placing `WHERE` inside versus after an optional pattern can affect whether unmatched rows are preserved.

### 12.4. Business patterns cannot be replaced by arbitrary path finding

Suppose document authorization follows:

~~~text
(User)-[:MEMBER_OF]->(Team)-[:CAN_READ]->(Document)
~~~

This is a **fixed pattern of two edge types in exact order**. Never replace it with:

~~~text
(User)-[*1..5]-(Document)
~~~

because an arbitrary path through other relationship types does not mean the user is allowed to read the document. Even when two nodes are connected in the graph, access rights must be determined by **permitted relationship rules, direction, effective timestamps, and policy status**. Depth limits do not substitute for authorization checks.

## 13. Controlling queries on large graphs

### 13.1. Anchor with an indexed ID

When an API receives `userId = u1`, a query starting at `(:Person {id:'u1'})` generally has a far better anchor than one scanning all Person nodes. Placing appropriate constraints/indexes on IDs helps the engine locate the source node.

~~~cypher
EXPLAIN
MATCH (an:Person {id: 'u1'})-[:FOLLOWS*1..3]->(p:Person)
RETURN DISTINCT p.id;
~~~

`EXPLAIN` shows the planned execution strategy without actually executing the query the way `PROFILE` does. Output format, operator names, and metric details vary by Neo4j version.

### 13.2. Use PROFILE to observe expansion counts

~~~cypher
PROFILE
MATCH (an:Person {id: 'u1'})-[:FOLLOWS*1..3]->(p:Person)
RETURN DISTINCT p.id;
~~~

When analyzing:

- Does it **seek Person by ID** or scan many nodes?
- How many intermediate rows does each expand step produce?
- How do **DB hits** and intermediate memory grow when depth increases from 2 to 3?
- Must `DISTINCT` or aggregation process huge numbers of duplicate paths?
- Does the query spend time finding the start node, expanding relationships, or sorting/aggregating?

Never use runtime on a seven-person toy dataset to conclude latency for a system with millions of nodes and billions of edges.

### 13.3. Specify concrete direction and edge types

If the business requirement only follows `FOLLOWS`, state it explicitly:

~~~cypher
-[:FOLLOWS*1..3]->
~~~

instead of:

~~~cypher
rel_1_to_3 = -[*1..3]-
~~~

The second line merely illustrates an untyped undirected traversal pattern, not complete Cypher code. It can expand across unrelated types like `AUTHORED`, `LIKED`, and `MEMBER_OF`, blowing up the search space and corrupting result semantics.

### 13.4. Guard against supernodes

A node representing a famous account can have millions of followers. Traversing **incoming** edges into that node can be massive even at **one hop**.

Approaches depending on the domain:

- Filter early by label, edge type, status, or selective conditions.
- Never expand relationship types irrelevant to the question.
- Limit result counts and use appropriate pagination.
- Precompute counts or recommendation sets for hot, repeated queries.
- Use dedicated algorithms when analyzing massive networks.
- Measure **degree distribution** per node, not just average degree.

**Depth = 2** is not guaranteed to be cheap if the first node has 2 million edges. Depth is only one of several factors determining cost.

### 13.5. Pagination and result stability

`LIMIT` caps returned rows, yet stable pagination usually also requires a **deterministic sort order**:

~~~cypher
MATCH (an:Person {id: 'u1'})-[:FOLLOWS*1..3]->(p:Person)
WHERE p <> an
RETURN DISTINCT p.id AS id, p.name AS name
ORDER BY id
LIMIT 20;
~~~

For large lists, offset pagination (`SKIP`/`LIMIT`) grows more expensive on deeper pages and risks duplicates or skipped items if the graph changes between pages. Consider keyset cursors on the sort key, checkpointed recommendation runs, or precomputed result sets based on API consistency requirements.

## 14. Common misconceptions when querying graphs

| Misconception | What to understand accurately |
| --- | --- |
| "If a path exists, access is granted." | Only paths with the valid edge types, directions, and policies grant access. |
| "Each person appears once in MATCH." | One person can appear in multiple rows via different paths. |
| "`LIMIT 10` means only 10 edges are traversed." | LIMIT caps output rows; it does not guarantee bounding all intermediate expansions. |
| "`*1..3` only returns paths of length 3." | It allows paths of length 1, 2, or 3. |
| "`*0..3` cannot return the start node." | A 0-hop path can return the start node itself. |
| "A previously seen node is always forbidden in a path." | Uniqueness policy depends on path type and query semantics. |
| "The shortest path always has the lowest cost." | Fewest hops matches optimal weight only when appropriate, e.g., uniform edge weights. |
| "BFS and DFS always return the same results under a time limit." | When stopped early, discovery order and partial results differ; DFS does not guarantee shortest hops. |
| "Increasing maxDepth only increases runtime linearly." | Branching and path counts can grow rapidly with depth. |
| "Indexing every property speeds up all traversals." | Indexes help locate/filter by conditions; relationship expansion cost still depends on degree and path patterns. |

## 15. Hands-on verification on the sample graph

### Practice 1 — One hop, two hops, and three hops

Run sequentially:

~~~cypher
MATCH (:Person {id: 'u1'})-[:FOLLOWS*1..1]->(p:Person)
RETURN DISTINCT p.name ORDER BY p.name;
~~~

~~~cypher
MATCH (:Person {id: 'u1'})-[:FOLLOWS*2..2]->(p:Person)
RETURN DISTINCT p.name ORDER BY p.name;
~~~

~~~cypher
MATCH (:Person {id: 'u1'})-[:FOLLOWS*1..3]->(p:Person)
RETURN DISTINCT p.name ORDER BY p.name;
~~~

Expected:

- **1 hop:** Binh, Chi.
- **2 hops:** Dung, Em.
- **1–3 hops:** Binh, Chi, Dung, Em, Giang.

Explain why `1..3` returns the union across multiple depths and why `DISTINCT` is needed when two paths reach Dung or Giang.

### Practice 2 — Count paths of exact length 3

~~~cypher
MATCH path = (:Person {id: 'u1'})
             -[:FOLLOWS*3..3]->
             (:Person {id: 'u6'})
RETURN [n IN nodes(path) | n.id] AS route;
~~~

Trace each route passing through Binh, Chi, Dung, and Em. Count **paths**, without confusing them with target node count; all lead to Giang, yet through different intermediates.

### Practice 3 — Try reversing edge direction

~~~cypher
MATCH (:Person {id: 'u1'})<-[:FOLLOWS]-(p:Person)
RETURN p.name;
~~~

Explain why the output differs from `-[:FOLLOWS]->`. Try removing the arrowhead to inspect neighbors in both directions.

### Practice 4 — Finding cycles

~~~cypher
MATCH path = (start:Person {id: 'u1'})
             -[:FOLLOWS*4..4]->
             (finish:Person {id: 'u1'})
RETURN [n IN nodes(path) | n.id] AS route;
~~~

Find routes returning to An in exactly four hops. Try `*1..3` and explain why no path returns to An within that bound.

### Practice 5 — Adding a high-degree node

Create a new member and make them follow many nodes (or add many small nodes in test data). Observe execution time and intermediate row counts at depths 1, 2, and 3 using `PROFILE`. Huge data is unnecessary; the goal is observing **intermediate row counts grow with edge count and depth**.

### Practice 6 — Design your own match pattern

Given the requirement:

> "Find posts written by people whom Chi follows directly or through at most one intermediary; do not list duplicate posts."

Write the pattern `(Chi)-[:FOLLOWS*1..2]->(Author)-[:AUTHORED]->(Post)`, add `DISTINCT`, and explain which filters change the results. If you want only posts on the topic NoSQL, add a topic property or relationship in the sample data rather than relying implicitly on title text.

## 16. Advanced problem: bounding by multiple rules simultaneously

Suppose the collaboration platform has the requirement:

> "Recommend up to 10 people reachable from An within at most 3 follow steps, not already directly followed by An, prioritizing fewer hops."

This requirement combines multiple constraints:

1. Starting point is `Person{id:'u1'}`.
2. Follow only **outgoing `FOLLOWS` edges**.
3. Depth lies in `2..3`, since directly followed people at depth 1 are excluded from recommendations.
4. Results include only nodes other than An.
5. Each person appears once, prioritized by minimum hop count.
6. Return at most 10 people.

An illustrative query:

~~~cypher
MATCH path = (an:Person {id: 'u1'})-[:FOLLOWS*2..3]->(p:Person)
WHERE p <> an
WITH p, min(length(path)) AS distance
RETURN p.id AS id, p.name AS name, distance
ORDER BY distance ASC, id ASC
LIMIT 10;
~~~

In the sample data, Dung and Em sit at distance 2, and Giang at distance 3. That matches "not directly followed" in the sample graph. However, in real data where **both a direct edge and a 2–3 hop path exist to the same person**, the query above could still return that person because it only inspects 2–3 hop paths.

To genuinely **exclude everyone An already directly follows**, add a check on the existence of a direct edge:

~~~cypher
MATCH path = (an:Person {id: 'u1'})-[:FOLLOWS*2..3]->(p:Person)
WHERE p <> an
  AND NOT EXISTS {
    MATCH (an)-[:FOLLOWS]->(p)
  }
WITH p, min(length(path)) AS distance
RETURN p.id AS id, p.name AS name, distance
ORDER BY distance ASC, id ASC
LIMIT 10;
~~~

This is a classic illustration of the difference between **bounding the depth of a matched path** and **excluding an existing relationship anywhere in the graph**. A syntactically valid depth bound alone may still fall short of capturing every business rule.

### 16.1. When data changes continuously

If Binh unfollows Dung right while the query runs, whether results reflect the state before or after the change depends on the database's transaction/isolation semantics. A fast query works well for recommendations, whereas decisions like authorization or money transfers require stricter state-check boundaries.

For social recommendations, slightly stale or precomputed results may be acceptable. For access control, evaluate consistency policies, permission revocation, and re-checking at action execution time.

## 17. Workflow for designing traversal queries in a project

When a graph-related requirement arises, you can follow this workflow:

1. **Write the question in business terms:** who are we finding, from where, across which relationship types, within how many steps?
2. **Identify anchor points:** userId, documentId, productId, or known node. Verify required constraints/indexes.
3. **Sketch the graph pattern:** start node, intermediate nodes, target node, specific edge types, and directions.
4. **Define valid paths:** are repeated nodes/edges allowed; distinct target nodes or all paths; exact N hops or at most N hops?
5. **Set bounds:** depth, node/edge types, result limit, timeout, and resource budget.
6. **Define sort criteria:** fewest hops, shared-connection count, recency, recommendation score, or weight.
7. **Test on sample data with convergence and cycles:** verify cases producing duplicate targets or looping back to the source node.
8. **Observe under realistic load:** use query plans and metrics for expanded row counts, latency, memory, and supernodes.
9. **Handle data churn:** pagination, transactions, freshness, and change detection per business requirements.

Short decision flowchart:

~~~mermaid
flowchart TD
    A["What needs to be found in the graph?"] --> B{"Single edge or multiple edges?"}
    B -->|Single edge| C["MATCH by specific type and direction"]
    B -->|Multiple edges| D{"Exact step count known?"}
    D -->|Yes| E["Fixed-length edge pattern"]
    D -->|No| F["Variable-length path + maxDepth"]
    E --> G{"Need nodes or all paths?"}
    F --> G
    G -->|Distinct nodes| H["DISTINCT / BFS / group by node"]
    G -->|Paths| I["Path uniqueness rules and result limits"]
    H --> J["EXPLAIN, PROFILE, and measure under real load"]
    I --> J
    C --> J
~~~

## Conclusion

**Graph traversal** defines how to move from starting nodes to related nodes. **Pattern matching** specifies exact entity types, directions, and permitted relationship chains. **Depth limiting** keeps paths within business-meaningful bounds and prevents uncontrolled expansion.

To design correct, production-ready NoSQL graph queries:

- Identify **indexed/ID-anchored starting nodes**, clear edge types, and explicit directions.
- Distinguish **unique target nodes** from **all paths**, because one node can be reached along many routes.
- Use **hop limits** to bound path length while also controlling output limits and execution budgets.
- Understand **cycles, duplicate nodes, and visited/uniqueness rules** before interpreting results.
- Use **shortest hop** when fewest edges is desired; use weighted algorithms when "shortest" means lowest cost.
- Validate on datasets containing **converging paths, cycles, and high-degree nodes**, then inspect query plans under realistic load.

A graph query is valuable when it accurately answers the **relationship pattern defined by the business**, within **controlled depth and resources**.
