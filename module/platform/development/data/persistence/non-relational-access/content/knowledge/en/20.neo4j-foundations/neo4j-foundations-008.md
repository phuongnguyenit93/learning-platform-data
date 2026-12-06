# Bounding Traversal Depth to Prevent Unbounded Result Explosion

## 1. The Problem: Graph Queries Can Expand Very Quickly

Neo4j lets queries follow relationships between nodes. That is a major strength of the graph model: instead of performing multiple application-side joins, one Cypher query can trace paths across warehouses, sorting hubs, users, or devices. However, omitting a hop limit can turn a query meant to show "nearby transfer hubs" into one traversing tens of thousands of paths, buffering huge intermediate sets, and blowing past HTTP API latency budgets.

Business example:

> Starting from hub `HCM-01`, find hubs reachable in **at most 3 hops** along active routes, strictly within the logged-in tenant's logistics network.

If you write an unbounded traversal:

```cypher
MATCH p = (start:Hub {hubId: $hubId})-[:NEXT_HOP*1..]->(dest)
RETURN p
```

the engine can explore paths of ever-increasing length across the connected component. When the graph contains cycles, many distinct paths can lead to the same destination, causing **evaluated paths** to surge even when **unique destination nodes** do not grow proportionally.

This lesson, **"Bounding Traversal Depth to Prevent Unbounded Result Explosion"**, belongs to the **Neo4j Foundations** chapter in module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. The module teaches Java applications to access NoSQL stores—MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph)—while designing reads/writes and evaluating indexes, transactions, consistency, scaling, and error handling. This lesson focuses strictly on **bounding traversal steps on a graph**, not designing general-purpose pagination across all stores.

After this lesson, you will be able to:

1. Distinguish **node**, **relationship**, **path**, **hop/depth**, and Cypher result row count.
2. Write bounded traversals like `*1..3` instead of unbounded variable-length paths.
3. Explain why **`LIMIT` does not replace depth bounds**, and why `DISTINCT` does not prevent path-generation cost.
4. Anchor the starting node via indexes/constraints, relationship direction, relationship type, and tenant predicates.
5. Distinguish "returning reachable nodes", "listing paths", and "finding a shortest path".
6. Guard against result explosion caused by branching factors, cycles, multiple paths to the same node, and `OPTIONAL MATCH` expansion.
7. Build a Java adapter with the Neo4j Java Driver featuring depth allowlisting, row caps, deadlines, and error mapping.
8. Inspect `EXPLAIN`/`PROFILE`, build counterexample tests, and decide when a dedicated read model is required.

## 2. Concepts to Separate Before Writing Cypher

A path is a sequence of nodes connected by relationships, for example:

```text
(HCM-01) -[NEXT_HOP]-> (HCM-02) -[NEXT_HOP]-> (DNG-01)
   node           node                   node

             2 relationships = 2 hops
                  1 path
```

| Concept | In the Example | Performance Significance |
| --- | --- | --- |
| Node | Hubs HCM-01, HCM-02, DNG-01 | Unique node count does not equal path count |
| Relationship | Each `NEXT_HOP` edge | Multiple edges/configs may connect the same pair |
| Path | A chain from start to end | Multiple paths can end at **the same destination** |
| Hop / depth | Number of traversed relationships | Larger depth bounds rapidly expand candidates |
| Branching factor | Average outgoing edges per step | Real graphs have skew and supernodes with huge edge counts |
| Result row | One Cypher `RETURN` record | May represent a path, node, node pair, or aggregate |
| Memory / time budget | Resources allocated to a query | Path construction cost can dwarf final row counts |

Always clarify **what unit the caller actually needs**: a list of reachable hubs, a list of concrete routes, or a single shortest path to a target hub? Three APIs can share nearly identical `MATCH` clauses yet differ dramatically in row counts, cost, and return contracts.

### 2.1. Estimating Expansion Growth by Branching Factor

In an idealized tree where every node has roughly `b` outgoing edges and all branches visit new nodes, candidate paths across depths 1 to `d` are roughly:

\[
P(d) \approx \sum_{k=1}^{d} b^k
\]

With `b = 4`:

| Max Depth | Approximate Candidate Paths |
| --- | ---: |
| 1 | 4 |
| 2 | 4 + 16 = 20 |
| 3 | 4 + 16 + 64 = 84 |
| 4 | 4 + 16 + 64 + 256 = 340 |
| 6 | 5,460 |
| 8 | 87,380 |

This is an **illustrative model**, not a guaranteed Neo4j count: real graphs repeat nodes, carry parallel edges, have uneven degrees, and filter branches or inactive edges. Still, it shows why doubling depth from 4 to 8 is far more than "twice the work".

At a supernode with tens of thousands of relationships, even one hop can be heavy. Small depth bounds are **necessary yet insufficient** to protect a query.

## 3. Sample Graph Setup: Logistics Hub Network

Create `Hub` nodes and directed `NEXT_HOP` relationships. Examples assume Neo4j/Cypher syntax typical of Neo4j 5.x; real projects must verify against the exact deployed database and Java Driver versions.

```cypher
CREATE CONSTRAINT hub_identity IF NOT EXISTS
FOR (h:Hub)
REQUIRE (h.tenantId, h.hubId) IS UNIQUE;
```

This constraint protects hub identity per tenant and enables fast starting-node lookups when queries provide both properties. It **does not prevent** cross-tenant relationships; the application must enforce that invariant on writes.

Seed test data:

```cypher
MERGE (a:Hub {tenantId: 'SHOP-A', hubId: 'A'})
SET a.city = 'Ho Chi Minh City'
MERGE (b:Hub {tenantId: 'SHOP-A', hubId: 'B'})
SET b.city = 'Binh Duong'
MERGE (c:Hub {tenantId: 'SHOP-A', hubId: 'C'})
SET c.city = 'Dong Nai'
MERGE (d:Hub {tenantId: 'SHOP-A', hubId: 'D'})
SET d.city = 'Da Nang'
MERGE (e:Hub {tenantId: 'SHOP-A', hubId: 'E'})
SET e.city = 'Hanoi'
MERGE (a)-[:NEXT_HOP {active: true}]->(b)
MERGE (a)-[:NEXT_HOP {active: true}]->(c)
MERGE (b)-[:NEXT_HOP {active: true}]->(d)
MERGE (c)-[:NEXT_HOP {active: true}]->(d)
MERGE (d)-[:NEXT_HOP {active: true}]->(e)
MERGE (e)-[:NEXT_HOP {active: true}]->(a);
```

Diagram:

```mermaid
flowchart LR
    A((A)) --> B((B))
    A --> C((C))
    B --> D((D))
    C --> D
    D --> E((E))
    E --> A
```

There are **two distinct paths** from A to D:

- `A → B → D`
- `A → C → D`

D is a single destination node yet appears in two path results under `RETURN p`. Meanwhile `E → A` creates a **cycle**, illustrating why depth bounds and node-repetition rules matter.

### 3.1. Verify Sample Data with a Single-Hop Query

```cypher
MATCH (a:Hub {tenantId: 'SHOP-A', hubId: 'A'})
      -[:NEXT_HOP]->(neighbor:Hub)
RETURN neighbor.hubId AS hubId
ORDER BY hubId;
```

Expected output: B and C. This is the right read path when UI needs only "direct adjacent hubs"—never turn it into a variable-length traversal.

**Never use `*1..10` just to fetch one-hop neighbors.** The closer a query matches the exact task, the easier it is to index and bound costs.

## 4. Cypher Variable-Length Relationships: Put Bounds Inside the Pattern

The common Cypher syntax for bounded multi-hop traversal is:

```cypher
MATCH p = (start:Hub {tenantId: 'SHOP-A', hubId: 'A'})
          -[:NEXT_HOP*1..3]->(dest:Hub)
RETURN
    dest.hubId AS destination,
    length(p) AS hops,
    [n IN nodes(p) | n.hubId] AS route
ORDER BY hops, destination;
```

`*1..3` specifies **1 to 3 relationships** of type `NEXT_HOP` in the indicated direction.

- `*1..1`: exactly one hop; normally written as a plain single relationship.
- `*1..3`: one to three hops.
- `*2..4`: two to four hops; excludes direct one-hop neighbors.
- `*0..3`: includes zero-length paths, so **start can match end**.
- `*1..`: sets a lower bound yet **no upper bound**—avoid in endpoints lacking dedicated resource budgets.

Newer Cypher quantified path pattern syntax offers additional expressiveness and cleaner per-hop predicates. This lesson uses classic variable-length syntax to focus on depth semantics; when using another Cypher release, consult its release docs rather than guessing untested syntax.

### 4.1. Depth Always Counts Relationships, Not Nodes

For `A → B → D`, `length(p)` is **2**, while `size(nodes(p))` is **3**. If stakeholders say "at most three transit hubs", clarify whether the origin/destination count. For an API stating **at most three hops**, define hop = one `NEXT_HOP` edge.

Never mechanically translate "3 hubs" into `*1..3` if hub counts differ from hop counts.

### 4.2. Relationship Direction Is Part of the Scope

Compare:

```cypher
// Follows only the defined direction.
MATCH (a:Hub)-[:NEXT_HOP*1..3]->(b:Hub)
RETURN count(*) AS directedPaths;
```

with:

```cypher
// Traverses either direction at every step.
MATCH (a:Hub)-[:NEXT_HOP*1..3]-(b:Hub)
RETURN count(*) AS undirectedPaths;
```

An undirected query expands far more branches and produces **wrong** answers if routes allow one-way transit only. Model genuine two-way routes explicitly rather than dropping arrowheads for convenience.

### 4.3. Restrict Relationship Types Explicitly

```cypher
MATCH p = (a:Hub {tenantId: $tenantId, hubId: $hubId})
          -[:NEXT_HOP*1..3]->(dest:Hub)
RETURN p;
```

This traverses only `NEXT_HOP`. Replacing it with:

```cypher
MATCH p = (a:Hub {tenantId: $tenantId, hubId: $hubId})
          -[*1..3]->(dest)
RETURN p;
```

allows traversal across **every outgoing relationship type**, including `AUDITED_BY`, `OWNED_BY`, `RELATED_TO`, or admin/security edges if present. Depth remains 3, yet expansion explodes and semantics become untrustworthy.

**Constrain depth, direction, and relationship types together.** When traversing Hub → Hub, also enforce intermediate node labels/tenants rather than labeling only `:Hub` at the endpoints.

## 5. `LIMIT` and `DISTINCT` Do Not Replace Depth Bounds

An anti-pattern:

```cypher
MATCH p = (a:Hub {tenantId: $tenantId, hubId: $hubId})
          -[:NEXT_HOP*1..]->(b)
RETURN p
LIMIT 20;
```

Developers often think `LIMIT 20` makes it safe because at most 20 rows return. In reality:

- `LIMIT` caps **final output rows** at that clause, imposing no guaranteed ceiling on explored paths.
- With `DISTINCT`, `ORDER BY`, or `aggregation` preceding `LIMIT`, the engine may explore vast numbers of paths to deduplicate or sort.
- Optimizers can apply early stopping in specific plans, yet there is **no general promise** that `LIMIT` makes an unbounded traversal safe.
- Path lengths have no structural cap under `*1..`, letting long chains produce abnormally deep paths.

A properly bounded form:

```cypher
MATCH p = (a:Hub {tenantId: $tenantId, hubId: $hubId})
          -[:NEXT_HOP*1..3]->(b:Hub)
RETURN p
LIMIT $maxRows;
```

Here `*1..3` caps **maximum depth**, while `LIMIT $maxRows` caps **returned rows**. They mitigate two separate risks, and still do not guarantee bounded intermediate work if sorting precedes `LIMIT`.

### 5.1. Post-Filtering `WHERE length(p) <= 3` Is Not Equivalent to Structural Bounds

Never write:

```cypher
MATCH p = (a:Hub)-[:NEXT_HOP*1..]->(b)
WHERE length(p) <= 3
RETURN p;
```

expecting the planner to always convert the predicate into a traversal bound. Safe queries **express depth bounds directly in the pattern**:

```cypher
MATCH p = (a:Hub)-[:NEXT_HOP*1..3]->(b)
RETURN p;
```

The optimizer may fold certain predicates into operators, yet that is a plan-specific optimization, not a guarantee for enforcing business limits.

### 5.2. `RETURN DISTINCT b` Does Not Prevent Expanding Multiple Paths

```cypher
MATCH p = (a:Hub {tenantId: $tenantId, hubId: $hubId})
          -[:NEXT_HOP*1..3]->(b:Hub)
RETURN DISTINCT b.hubId AS hubId;
```

The query returns each destination once, yet the engine may explore multiple paths reaching that destination. In our sample data, `A → B → D` and `A → C → D` are **two paths** reaching **one destination D**. Deduplicating outputs tidies the API response without guaranteeing cheap expansion.

When only **unique reachable hubs** are needed rather than paths, choose query forms/operators and read models suited to that goal—such as bounded frontier traversal with visited-set deduplication (discussed later) instead of enumerating all paths and applying `DISTINCT` at the end on dense graphs.

## 6. Counting Paths Differs from Counting Reachable Nodes

Compare three queries:

```cypher
// (1) Each row is one path.
MATCH p = (a:Hub {tenantId: 'SHOP-A', hubId: 'A'})
          -[:NEXT_HOP*1..3]->(b:Hub)
RETURN [n IN nodes(p) | n.hubId] AS route;
```

```cypher
// (2) Distinct destination nodes only.
MATCH p = (a:Hub {tenantId: 'SHOP-A', hubId: 'A'})
          -[:NEXT_HOP*1..3]->(b:Hub)
RETURN DISTINCT b.hubId AS destination
ORDER BY destination;
```

```cypher
// (3) Minimum hop count among explored paths.
MATCH p = (a:Hub {tenantId: 'SHOP-A', hubId: 'A'})
          -[:NEXT_HOP*1..3]->(b:Hub)
WITH b, min(length(p)) AS minimumHops
RETURN b.hubId AS destination, minimumHops
ORDER BY minimumHops, destination;
```

| Question Type | Result Meaning | Cost to Consider |
| --- | --- | --- |
| List paths | Potentially many rows per `b` | Grows rapidly with edge combinations |
| Distinct destinations | One row per destination node | May still enumerate many paths to deduplicate |
| Minimum hops within depth D | Fewest steps across bounded paths | May traverse and group many paths |

Query (3) **is not an optimal shortest-path algorithm**. It explores valid paths within three hops and takes `min`. If you only need distance/shortest path to **a known destination node**, use a dedicated shortest-path operator (covered below) rather than enumerating all paths and grouping.

### 6.1. Complexity Intuition with Overlapping Routes

In the sample data:
- `A → B`, `A → C`: two depth-1 paths.
- `A → B → D`, `A → C → D`: two depth-2 paths sharing destination D.
- `A → B → D → E`, `A → C → D → E`: two depth-3 paths sharing destination E.

Returning **all paths** yields 6 results for depth 1..3. Returning **destinations** yields only B, C, D, E. In larger graphs, that gap becomes orders of magnitude.

## 7. Constrain the Starting Node Before Expanding

Good read paths start from **a single node with a stable identity**, looked up via index/constraint:

```cypher
MATCH (start:Hub {
    tenantId: $tenantId,
    hubId: $hubId
})
MATCH p = (start)-[:NEXT_HOP*1..3]->(dest:Hub)
RETURN dest.hubId AS destination,
       length(p) AS hops
LIMIT $maxRows;
```

The starting node is fixed by `(tenantId, hubId)` constrained in Section 3. Conversely:

```cypher
MATCH p = (start:Hub)-[:NEXT_HOP*1..3]->(dest:Hub)
WHERE dest.city = $city
RETURN p;
```

can expand from **vast numbers of starting nodes** before filtering, depending on planner and indexes. When the use case starts from a known hub or shipment, enforce that scope immediately.

### 7.1. Indexes Locate the Starting Point; They Do Not Cap Fan-Out

The composite constraint on `(:Hub {tenantId, hubId})` locates `start`. Once found, expansion cost depends on **outgoing degree near `start`**, depth, and predicates. A hub with 50,000 outgoing edges still generates huge candidates at depth 1 even though finding `start` took a single index seek.

Measure two things independently:

1. Cost to locate the starting node (seek vs. scan).
2. Edges and paths expanded beyond that node (`Expand` / `Expand(Into)` / `VarLengthExpand`).

Never add extra indexes on target node properties assuming they automatically accelerate traversing millions of edges. The planner might even invert direction to start from the target if selective enough; verify with `EXPLAIN`.

## 8. Filter Tenant, Labels, and Active Status at the Right Scope

Multi-tenant graphs must block traversals from stepping through unauthorized nodes or edges. Filtering **only at start and end** fails if intermediate paths cross tenants:

```text
Hub A [tenant SHOP-A]
  -> Hub X [tenant SHOP-B]
  -> Hub D [tenant SHOP-A]
```

If a query checks only `start.tenantId = SHOP-A` and `end.tenantId = SHOP-A`, it accepts `A → X → D` even though it **traversed another tenant**.

### 8.1. Checking All Nodes and Relationships Along a Path

```cypher
MATCH p = (start:Hub {
    tenantId: $tenantId,
    hubId: $hubId
})-[:NEXT_HOP*1..3]->(dest:Hub)
WHERE all(n IN nodes(p)
          WHERE n:Hub AND n.tenantId = $tenantId)
  AND all(r IN relationships(p)
          WHERE r.active = true)
RETURN dest.hubId AS destination,
       length(p) AS hops
LIMIT $maxRows;
```

These predicates express clearly:

- Every node on the path carries label `Hub` and matching `tenantId`.
- Every relationship on the path is active.
- Path length is 1 to 3 hops.

This ensures **correctness**, yet do not assume `all(...)` over a constructed path always pushes down optimally into every expansion step. Newer Cypher versions support inline predicates / quantified path patterns for early pruning; inspect the execution plan and choose relationship types suited to hot read paths.

### 8.2. Protect the Graph on Writes

Even stronger prevention rejects creating cross-tenant links for tenant-internal edge types:

- Verify both endpoints belong to the same tenant inside the relationship-creation transaction.
- Never accept `tenantId` blindly from request bodies as authentication.
- Keep node constraints and identities immutable.
- Write tests intentionally seeding cross-tenant edges and asserting readers do not traverse them.
- If legitimate cross-tenant links exist (e.g., public network bridges), model **separate relationship types and permissions** rather than mixing them into `NEXT_HOP`.

Neo4j does not enforce automatic row-level security merely because nodes carry a `tenantId` property. Enforcing query/write scoping and database privileges is an architectural responsibility.

### 8.3. Active Status and Graph Versions

When routes change, edges may be deactivated or updated. Finding three edges marked active at read time **does not automatically prove a shipment schedule is executable**: time windows, weight limits, hub capacity, and business rules still apply. Real routing engines must model those constraints in dedicated read contracts with version control.

## 9. Cycles and Path Uniqueness

Graphs differ from trees by allowing **cycles** and multiple paths to the same node.

In our sample data, `A → B → D → E → A` forms a cycle. At depth 4, `A` can reappear as a destination.

### 9.1. Default Relationship Uniqueness Does Not Mean Node Uniqueness

In classic Cypher `MATCH` variable-length relationships, the same relationship cannot be traversed twice **within a single path** under default trail semantics. This **does not prevent revisiting a node**: a cycle can return to `start` via distinct relationships.

Distinguish clearly:

- **Walk:** may repeat both nodes and relationships mathematically.
- **Trail:** never repeats a relationship within one path.
- **Simple path:** never repeats a node within one path.

Never write code assuming every variable-length match yields simple paths. If routes must not revisit a hub, enforce explicit constraints or use traversal APIs/algorithms specifying node uniqueness.

### 9.2. Enforcing Unique Nodes Along a Path

An illustrative built-in Cypher predicate:

```cypher
MATCH p = (start:Hub {tenantId: $tenantId, hubId: $hubId})
          -[:NEXT_HOP*1..4]->(dest:Hub)
WHERE all(n IN nodes(p)
          WHERE single(m IN nodes(p) WHERE m = n))
RETURN [n IN nodes(p) | n.hubId] AS route,
       length(p) AS hops
LIMIT $maxRows;
```

`single(...)` requires each node in `nodes(p)` to appear once. However, this can run as a **post-filter after path generation**, scaling poorly with path length; it never substitutes for depth caps or early pruning.

Never use `DISTINCT dest` to assume paths are cycle-free: deduplicating endpoints is completely unrelated to whether individual paths loop.

### 9.3. When Cycles Force Tighter Depth Limits

In dense graphs with many cycles, expanding depth from 3 to 6 explodes path counts. If the business asks only "is there any link within 3 hops?", cap API and query depth at 3. When long or optimal routes are genuinely required, use the right algorithm rather than setting depth to 100 and hoping `LIMIT` stops fast enough.

## 10. Shortest Path vs. "All Paths" Are Different Questions

A request to "find a route from Hub A to Hub E" rarely needs every path up to 10 hops. When needing one fewest-hop route between two known endpoints, consider `shortestPath` or newer Cypher shortest-path syntax in your deployed release.

Bounded shortest path example:

```cypher
MATCH (src:Hub {tenantId: $tenantId, hubId: $fromId}),
      (dst:Hub {tenantId: $tenantId, hubId: $toId})
MATCH p = shortestPath(
    (src)-[:NEXT_HOP*1..4]->(dst)
)
RETURN [n IN nodes(p) | n.hubId] AS route,
       length(p) AS hops;
```

The `*1..4` bound still matters so search does not wander beyond business limits. This query targets one endpoint pair rather than traversing **all reachable destinations** from `start`.

**Warnings:**

- `shortestPath` optimizes **hop count** per pattern semantics, **not edge weights** like transit time, distance, or shipping cost.
- When all relationships must be active and single-tenant, verify how predicates apply so shortest-path search **traverses only valid subgraphs**. Filtering out invalid paths after finding a hop-shortest path can miss a slightly longer valid route.
- Multiple equal-length shortest paths may exist; returning one path vs. all shortest paths is an explicit API contract choice.
- Returning zero rows within the bound means no path exists within that depth—not necessarily that the two hubs are disconnected at any depth.
- Predicate pushdown and planner fallback rules differ across Cypher releases: check `EXPLAIN/PROFILE` rather than guessing.

### 10.1. Why Shortest Path Does Not Fit Every Traversal

To find **every hub within 3 hops of A**, running separate shortest-path queries for every `(A, hub)` pair wastes work. Conversely, to offer **all valid carrier routes**, a single hop-shortest path misses alternatives. Match the operator to the business question rather than forcing one operator everywhere.

## 11. Designing a "Traversal Budget" Before Exposing Depth Options

Any API accepting `maxDepth` must enforce server-side limits rather than trusting clients sending `1000`.

Example policy:

| Parameter | Illustrative Value | Rationale |
| --- | --- | --- |
| `maxDepth` | 1–3, hard cap 4 for special endpoints | Limits exponential hop growth |
| `maxRows` | Up to 100 destination cards | Bounds response size and Java heap |
| `maxTime` | Aligned with API SLO, e.g., a few hundred ms | Bounds long-running queries |
| `tenantId` | From authenticated principal | Prevents unauthorized cross-tenant traversal |
| `startId` | Validated string/ID, bounded length | Prevents malformed queries and collisions |
| `relationshipTypes` | Server allowlist, never raw Cypher | Preserves graph semantics |
| `queryVariant` | One of the pre-tested templates | Prevents arbitrary Cypher generation |
| `resultKind` | `NODE_SUMMARY`, `ROUTE_SAMPLE`, `SHORTEST` | Avoids enumerating paths when only nodes are needed |
| `concurrentQueries` | Per-service / per-tenant quota | Prevents concurrent deep queries from saturating cluster |

These numbers are **illustrative only**. Real limits must be measured against degree distributions, graph size, hardware, memory/CPU, p95/p99, and traffic.

### 11.1. The "Shortest Necessary" Strategy

If a screen displays directly adjacent hubs, query exactly one hop. If it asks "reachable within 3 hops", bound depth at 3. If it asks "are these two hubs connected?" without needing route lists, use an **existence or bounded shortest-path** query. Never bump depth to 20 just to "avoid missing anything", because completeness must be balanced against cost and scope.

### 11.2. Never Let `maxDepth` Become Cypher Injection

In `*1..3`, depth bounds are normally **syntax literals in the pattern**; do not assume `*1..$depth` binds like property parameters across all Cypher versions and drivers. Never splice raw user strings:

```java
// DO NOT do this when depth comes from untrusted requests:
String cypher = "MATCH p=(a)-[:NEXT_HOP*1.." +
    rawDepthFromHttp +
    "]->(b) RETURN p";
```

A simple, safe technique for 1–4 hops **allowlists query variants** with fixed depths while binding all other values as parameters. The Java section below uses this pattern.

**Structural query limits must be enforced by the server, never solely in frontend UI controls.**

## 12. Neo4j Java Driver: Safe Bounded Traversal from Java

Applications should use the **Neo4j Java Driver** to manage Bolt connections, sessions, transactions, retries, and results. Examples use standard Neo4j Java Driver 5.x APIs; verify dependency/BOM versions against your project.

### 12.1. Long-Lived Driver, Short-Lived Sessions

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

final class Neo4jBootstrap {
    static void example(
        String uri,
        String username,
        String password
    ) {
        try (Driver driver = GraphDatabase.driver(
                uri, AuthTokens.basic(username, password))) {

            try (Session session = driver.session(
                    SessionConfig.forDatabase("neo4j"))) {

                String result = session.executeRead(tx ->
                    tx.run("RETURN 'ready' AS message")
                      .single()
                      .get("message")
                      .asString()
                );
                System.out.println(result);
            }
        }
    }
}
```

In long-running services, manage `Driver` as a shared application resource to leverage connection pooling and routing, opening short-lived `Session`s per unit of work without sharing sessions across threads. Closing `Driver` at the end of `example` merely illustrates lifecycle. URIs, credentials, TLS, and database names must come from configuration and secret management.

### 12.2. Select Depth from an Allowlist—Never Concatenate HTTP Input

An endpoint accepting `maxDepth` must never interpolate raw input into Cypher. Use static fragments:

```java
import java.util.Map;

final class BoundedHubCypher {
    private static final Map<Integer, String> PATTERNS =
        Map.of(
            1, "*1..1",
            2, "*1..2",
            3, "*1..3",
            4, "*1..4"
        );

    static String queryFor(int requestedDepth) {
        String pattern = PATTERNS.get(requestedDepth);

        if (pattern == null) {
            throw new IllegalArgumentException(
                "maxDepth must be in 1..4");
        }

        return """
            MATCH (start:Hub {
                tenantId: $tenantId,
                hubId: $hubId
            })
            MATCH p = (start)-[:NEXT_HOP%s]->(dest:Hub)
            WHERE all(n IN nodes(p)
                      WHERE n:Hub AND n.tenantId = $tenantId)
              AND all(r IN relationships(p)
                      WHERE coalesce(r.active, false) = true)
            WITH dest, min(length(p)) AS hops
            RETURN dest.hubId AS hubId, hops
            ORDER BY hops ASC, hubId ASC
            LIMIT $rowLimit
            """.formatted(pattern);
    }
}
```

`%s` is substituted strictly from **server-owned constants** mapped from integers 1–4, never raw request text. `tenantId`, `hubId`, and `rowLimit` remain bound as parameters. Newer Cypher versions support quantified path patterns with distinct syntax; never assume arbitrary pattern positions accept value parameters.

### 12.3. Adapter Enforcing Row Limits, Timeouts, and DTO Shaping

```java
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import org.neo4j.driver.Driver;
import org.neo4j.driver.Record;
import org.neo4j.driver.Result;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.TransactionConfig;

record ReachableHub(String hubId, long minimumHops) {}

record ReachableHubWindow(
    List<ReachableHub> items,
    boolean truncated
) {}

final class HubTraversalReader {
    private static final int MAX_ROWS = 100;

    private final Driver driver;
    private final String database;

    HubTraversalReader(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    ReachableHubWindow findReachable(
        String authenticatedTenantId,
        String fromHubId,
        int requestedDepth,
        int requestedRows
    ) {
        if (requestedRows < 1 || requestedRows > MAX_ROWS) {
            throw new IllegalArgumentException(
                "requestedRows must be in 1..100");
        }
        if (authenticatedTenantId == null
            || authenticatedTenantId.isBlank()
            || fromHubId == null || fromHubId.isBlank()) {
            throw new IllegalArgumentException(
                "tenant and hub must be present");
        }

        String cypher =
            BoundedHubCypher.queryFor(requestedDepth);

        Map<String, Object> params = Map.of(
            "tenantId", authenticatedTenantId,
            "hubId", fromHubId,
            // One extra row detects truncation.
            "rowLimit", requestedRows + 1
        );

        TransactionConfig txConfig = TransactionConfig
            .builder()
            .withTimeout(Duration.ofMillis(500))
            .build();

        try (Session session = driver.session(
                SessionConfig.forDatabase(database))) {

            return session.executeRead(tx -> {
                Result result = tx.run(cypher, params);
                List<ReachableHub> rows = new ArrayList<>();

                while (result.hasNext()) {
                    Record record = result.next();
                    rows.add(new ReachableHub(
                        record.get("hubId").asString(),
                        record.get("hops").asLong()
                    ));
                }

                boolean more = rows.size() > requestedRows;
                if (more) {
                    rows.remove(rows.size() - 1);
                }

                return new ReachableHubWindow(
                    List.copyOf(rows), more
                );
            }, txConfig);
        }
    }
}
```

What this enforces:
- Depth restricted to **1–4** with fixed relationship type and direction.
- Starting node scoped by tenant and ID; all path nodes match tenant/label; all edges must be active.
- Results grouped by destination with minimum hops rather than returning bloated `Path` objects.
- At most `MAX_ROWS + 1` rows reach the application, using the extra row to set `truncated`.
- Illustrative transaction timeout and **in-transaction consumption**, never leaking `Result` past session close.

**Limitation:** the query may still expand, group, and sort huge path counts before `LIMIT`. `requestedRows=20` does not prove the database evaluated only 21 paths. Inspect plans and control graph width/degrees if SLOs fail.

### 12.4. `truncated` Is Not a Stable Continuation Cursor

`truncated=true` reports only that **in this execution** more destinations existed beyond the row cap. It is not a page cursor. If UI demands thousands of results, deep `SKIP` forces repeated traversal and sorting while remaining vulnerable to graph edits between HTTP calls.

When exporting large neighborhoods is mandatory, design dedicated read models, graph versions/watermarks, or batch checkpoints.

### 12.5. `executeRead` Callbacks May Retry

Neo4j managed read transactions like `executeRead` may retry on transient errors per driver settings. Keep callbacks strictly **read-only and mapping-only**; never send emails, charge payments, or write to MongoDB/Redis inside the callback unless those external actions are protected by idempotency. Re-running a callback can trigger external side effects twice.

## 13. Driver Streaming / Fetch Size vs. Graph Traversal Bounds

Limits operate at different layers:

| Mechanism | What It Bounds | What It Does Not Bound |
| --- | --- | --- |
| `*1..3` in Cypher | Relationships per path | Edges expanded at a supernode |
| `LIMIT $rowLimit` | Output rows after respective operators | Prior grouping/sorting/path enumeration cost |
| Driver fetch size | Record batch size over Bolt | Paths examined by the database |
| Row-by-row Java mapping | Retained objects if not accumulated | Query plan or total network bytes |
| Transaction timeout | Execution time per database/driver support | Guaranteeing completion with full results |
| API concurrency quota | Concurrent heavy requests | Per-query cost if the model is flawed |

Calling `result.list()` on an unbounded query still buffers huge results on the JVM heap. Never treat driver fetch size as a substitute for bounded traversal.

### 13.1. Return Minimal DTOs Rather Than Driver Objects

Public APIs should emit:

```json
{
  "fromHubId": "A",
  "maxDepth": 3,
  "items": [
    {"hubId": "B", "minimumHops": 1},
    {"hubId": "C", "minimumHops": 1},
    {"hubId": "D", "minimumHops": 2},
    {"hubId": "E", "minimumHops": 3}
  ],
  "truncated": false
}
```

Never serialize raw `Node`, `Relationship`, or `Path` objects to JSON, risking internal property leaks and huge payloads. In the sample graph, D and E each have two routes, yet each destination appears once in the read model.

### 13.2. Timeouts Are Only Part of the Overall Budget

`withTimeout(Duration.ofMillis(500))` is illustrative and does not guarantee exact 500 ms cancellation given network and cancellation latency. Align HTTP deadlines, driver retry windows, connection acquisition timeouts, concurrency quotas, and monitoring.

## 14. `EXPLAIN` and `PROFILE` Reveal Intermediate Result Explosion

Use `EXPLAIN` to inspect the plan **without executing** the query:

```cypher
EXPLAIN
MATCH p = (start:Hub {
    tenantId: $tenantId, hubId: $hubId
})-[:NEXT_HOP*1..3]->(dest:Hub)
WHERE all(n IN nodes(p)
          WHERE n.tenantId = $tenantId)
RETURN dest.hubId AS hubId,
       length(p) AS hops
LIMIT $rowLimit;
```

`PROFILE` executes the query and collects runtime numbers; run it only with bounded queries in test/staging or budgeted environments:

```cypher
PROFILE
MATCH p = (start:Hub {
    tenantId: $tenantId, hubId: $hubId
})-[:NEXT_HOP*1..3]->(dest:Hub)
WHERE all(n IN nodes(p)
          WHERE n.tenantId = $tenantId)
RETURN dest.hubId AS hubId,
       length(p) AS hops
LIMIT $rowLimit;
```

### 14.1. How to Read the Plan

| Operator / Signal | Diagnostic Question |
| --- | --- |
| Index seek or equivalent | Is `start` located via constraint/index rather than broad scan? |
| `NodeByLabelScan` | Why scan many nodes? |
| `VarLengthExpand` / `Expand` | How many paths/edges are actually expanded? |
| Estimated vs. actual rows | Are cardinality estimates severely off? |
| DB Hits | Which operator accesses storage the most? |
| Sort / Top | Can `ORDER BY`/`LIMIT` short-circuit, or does it buffer many rows? |
| Distinct / Aggregation | Is it holding huge path sets to group/deduplicate? |
| Memory | Does the query require heavy intermediate memory? |
| p95 / p99 | Does latency under concurrent load meet SLOs? |

Operator names vary across Neo4j releases and runtimes. Never judge solely from one operator—check **intermediate rows** prior to `LIMIT` and total DB hits.

### 14.2. Benchmark Comparison Suite

On representative datasets, compare:

1. Depths 1, 2, 3, and 4 from the same start node.
2. Specified relationship type vs. wildcard relationship type.
3. Directed `->` vs. undirected `-`.
4. Returning paths vs. distinct destinations vs. minimum hops.
5. Anchoring by unique key vs. scanning all starting nodes.
6. With and without active, tenant, and intermediate label filters.
7. Low-degree node vs. supernode.
8. Graphs with cycles, diamonds, and parallel edges.
9. Queries with grouping/sorting and `LIMIT`.
10. Bounded shortest path to a fixed target.

Beyond `PROFILE`, measure Java heap, CPU/GC, connection pool waits, payload bytes, and end-to-end latency. A clean plan on a 5-node toy graph proves nothing for a multi-million-edge graph.

## 15. Supernodes: Even Depth 1 Can Overload a Service

Bounding depth does not guarantee small breadth. In real logistics graphs, a central hub may have 50,000 outgoing edges; by depth 2, candidates can reach hundreds of thousands or millions of paths.

```text
depth 1: 50,000 neighbors
depth 2: each neighbor has outgoing edges of its own
depth 3: path counts outgrow unique node counts rapidly
```

Controls:
- Narrow relationship type, direction, service tier, and time windows in business rules.
- Avoid enumerating paths when only reachable nodes are needed.
- Enforce quotas by node degree/tenant or require stricter filters on supernodes.
- Maintain precomputed **read models** for hot neighborhoods when staleness is acceptable.
- Run frontier BFS with a visited set and an explicit **edge/node budget** when the use case fits.
- Cap concurrent queries, deadlines, and memory; monitor p50/p95/p99 degrees.

A query with `LIMIT 20` after `ORDER BY` can still enumerate and group massive paths. Real edge-expansion budgets require the right algorithm or traversal structure, not just smaller final `LIMIT`s.

### 15.1. Frontier BFS When Only Distinct Reachable Nodes Are Needed

Idea:

```text
visited = {start}
frontier = {start}
for hop in 1..maxDepth:
    next = unique neighbors of frontier under policy
    next = next minus visited
    enforce edge/node/time budget
    visited += next
    frontier = next
    if frontier empty: break
return visited - {start}
```

This is a **conceptual algorithm**, not a turnkey production implementation. Driving frontier steps from Java over multiple queries requires bounding round trips, `IN` list sizes, visited-set RAM, and inspected edges before triggering quotas—never implement naive unbounded N+1 queries.

## 16. APOC and GDS Are Optional Utilities, Not Default Neo4j Core

Plugins/libraries such as APOC and Graph Data Science (GDS) provide path expansion, BFS/DFS, uniqueness policies, and graph algorithms.

Keep in mind:
- Deployments may lack the plugin or restrict procedures via ACLs.
- APOC/GDS versions must match your Neo4j release and edition.
- Graph projections and algorithms carry memory and lifecycle overhead.
- Never assume a procedure's `limit`, `maxLevel`, and `uniqueness` automatically enforce a hard edge-expansion budget.
- `NODE_GLOBAL` results differ from enumerating **all paths**.

Example **only if APOC is deployed and permitted**:

```cypher
MATCH (start:Hub {
    tenantId: $tenantId,
    hubId: $hubId
})
CALL apoc.path.expandConfig(start, {
    relationshipFilter: 'NEXT_HOP>',
    minLevel: 1,
    maxLevel: 3,
    uniqueness: 'NODE_GLOBAL',
    bfs: true,
    limit: 100
}) YIELD path
RETURN last(nodes(path)).hubId AS destination,
       length(path) AS hops;
```

Tenant and active-route predicates must be protected inside the graph model/traversal path; **filtering only at the end** after expansion wastes work and can invalidate global-uniqueness path discovery. Production deployments must test real flags, ACLs, and tenant isolation rather than copying examples verbatim.

GDS fits large-scale analytics, yet in-memory graph projections and data synchronization carry cost. Never treat GDS as a zero-cost realtime endpoint guaranteed to reflect every source update instantly.

## 17. "All Paths" vs. "One Illustrative Route" Are Different Contracts

| API Contract | Output | Caveats |
| --- | --- | --- |
| Reachable hub summary | One row per hub, minimum hops | Returns no concrete routes |
| One shortest path | One route between two endpoints | Minimizes hops, not edge weights |
| All shortest paths | All tied shortest routes | Can still be numerous |
| Top-K routes | At most K ranked routes | Needs algorithm/budget and ranking rules |
| Sample routes | Illustrative subset of routes | Cannot claim "exhaustive" |
| Reachability boolean | Path exists within depth D? | Optimize via existence/shortest queries |

Avoid:

```cypher
MATCH p = (a:Hub {tenantId: $tenantId, hubId: $hubId})
          -[:NEXT_HOP*1..4]->(dest:Hub)
WITH dest, collect(p) AS allPaths
RETURN dest.hubId AS destination, allPaths;
```

`collect(p)` buffers **every path** per destination in memory. Returning bloated lists or `UNWIND`ing them back out inflates intermediate cost. If only one sample route is needed, specify clear selection criteria instead of calling `head(collect(p))` and pretending it is optimal.

## 18. Pagination While the Graph Changes Across HTTP Requests

A query with `ORDER BY hops, hubId LIMIT 20` provides no built-in continuation token. `SKIP 20` or `SKIP 40` forces Neo4j to re-enumerate, group, and sort many paths only to discard leading rows.

While the user scrolls:
- A new hub connects.
- A relationship is deactivated.
- A shorter route appears, changing `minimumHops`.
- A hub is deleted or changes status.

Result positions and sort keys shift. Offset pagination causes **duplicates or skipped destinations**. Keyset pagination on `(minimumHops, hubId)` also does not freeze a snapshot when `minimumHops` is recomputed from a mutating graph.

### 18.1. When Products Must Traverse Very Large Reachable Sets

Options to evaluate:

1. Scope exports by region, hub type, or explicit depth levels.
2. Build a reachable-set read model tied to a graph version/watermark with an appropriate TTL.
3. Run a background batch job with checkpoints, deduplication, and resource budgets.
4. Use traversal algorithms enforcing visited sets and bounds.
5. Compute asynchronously for a recorded snapshot state and return a job ID.

If using Redis to store job cursors/checkpoints, never place critical sole-copy state under an `allkeys-lru` eviction cache without recovery mechanisms. Eviction and TTL expiration form part of the cursor contract.

### 18.2. Do Not Confuse Truncated with Timeout

Distinguish these states clearly:

| State | Evidence | Required Response |
| --- | --- | --- |
| No path within 3 hops | Query succeeds with 0 rows | `items=[]`, clear depth scope |
| Returned row cap reached | Query succeeds and extra rows exist | `truncated=true`, never claim exhaustive |
| Timeout | Database fails to finish within budget | Retryable/narrowing error; **never** return `[]` |
| Unauthorized hub access | Identity/auth rejects | Forbidden/Not-Found per security policy |
| Depth outside allowlist | Validation rejects upfront | Bad request |
| Graph projection lagging | Projection below required version | Report lag or query authoritative source |

Returning fewer than `maxRows` on one run does not freeze the graph; future runs may exceed the cap after edits.

## 19. Consistency, Transactions, and Freshness from Other Stores

The Neo4j Java Driver runs queries inside transactions. One read transaction sees consistent Neo4j semantics, yet **separate HTTP requests** do not automatically share an immutable graph snapshot.

### 19.1. Bookmarks Differ from Cross-Store Projection Watermarks

The Neo4j Driver supports bookmarks/causal chaining per deployment topology to ensure read sessions observe prior Neo4j commits. However, when Neo4j is a **graph projection** built from MongoDB/Cassandra events:

- MongoDB may already have committed new order state.
- Event/outbox consumers may still be catching up.
- The Neo4j projection may not yet contain the new/deleted edge.
- A Neo4j bookmark does not prove the projection reached the required **source version**.

To enforce cross-store freshness, track source versions/watermarks and consumer progress. Eventual consistency often fits route-exploration UIs; never rely solely on a lagging graph projection for operations demanding real-time confirmation of active routes.

### 19.2. Write-Path Validation Matters as Much as Bounded Queries

A buggy import adding 10,000 `NEXT_HOP` edges to one hub instantly degrades every depth 2–4 query. Write paths should:
- Validate tenant on both endpoints.
- Prevent unintended duplicate relationships.
- Maintain active flags and validity windows cleanly.
- Protect node identities with constraints.
- Track degree distributions and alert on outliers.
- Keep the graph model aligned with defined read paths.

No timeout bump or driver fetch-size tweak can fix flawed graph modeling.

## 20. Security, Validation, and Error Handling in Java APIs

### 20.1. Never Accept Arbitrary Cypher from Clients

Request DTOs should capture only approved parameters:

```java
record ReachabilityRequest(
    String fromHubId,
    int maxDepth,
    int maxRows
) {}
```

The server authenticates user and tenant, checks permission on the starting hub, validates depth/limit/ID, selects an allowlisted template, binds values, applies deadlines/concurrency caps, and returns minimal public DTOs.

Never let clients pick arbitrary relationship types by splicing strings into Cypher. Even an innocent-looking label name is **query structure**, never a plain value parameter.

### 20.2. Read Failures Are Not Empty Results

Anti-pattern:

```java
// WRONG: swallows timeouts and mapping errors.
List<ReachableHub> unsafeRead() {
    try {
        return queryNeo4j();
    } catch (Exception ignored) {
        return List.of();
    }
}
```

A swallowed timeout reports "no route", potentially canceling valid shipments. Classify properly:

| Condition | Meaning | Handling |
| --- | --- | --- |
| Query succeeds, 0 rows | No path within **query bounds** | Return empty success |
| Missing start node / access denied | Not permitted to view graph | Not-found / forbidden per policy |
| Invalid depth / limit | Out-of-contract input | Validation error |
| Timeout / resource exceeded | Query unfinished | Controlled retry or narrower query |
| Transient connection / topology error | Temporary infra failure | Retry budget, backoff, alerts |
| Auth / DB privilege error | Missing database privileges | Fix policy; never escalate to superuser |
| Record decode / schema error | Graph violates expected shape | Report data error; do not skip nodes |

When `executeRead` retries, keep callbacks free of external side effects. If Redis or MongoDB must update after path discovery, do so in a separate workflow with idempotency/operation IDs.

### 20.3. Timeouts Protect Services—They Do Not Fix Bad Queries

Even a depth-4 query can generate millions of candidates at a supernode. Timeouts merely abort runaway work; true fixes come from **data modeling and traversal bounds**, not raising timeouts. Enforce per-tenant/per-use-case concurrency quotas so one burst of heavy queries does not starve shared capacity.

## 21. Test Matrix to Catch Unexpected Result Explosion

Use a Neo4j test instance/container containing diamonds, cycles, and supernodes. Never run heavy load tests against production.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| G01 | Start A, depth 1 | Only B, C with `minimumHops=1` |
| G02 | Start A, depth 2 | B, C, D; D appears once as destination |
| G03 | Start A, depth 3 | B, C, D, E; E has 3 hops |
| G04 | Return all paths from A, depth 1..3 | 6 path rows on sample graph |
| G05 | `DISTINCT dest` | Neither D nor E appears twice |
| G06 | `*0..3` | Includes 0-hop path to A |
| G07 | Cycle `E → A` at depth 4 | Path loops back to start A |
| G08 | Add `AUDITED_BY` relationship | `NEXT_HOP` query ignores it |
| G09 | Remove direction arrow in query | Different results; test catches wrong semantics |
| G10 | Non-existent start ID | Result and status per contract |
| G11 | Depth 100 from HTTP | Rejected by Java allowlist before Cypher |
| G12 | Row limit 2 | At most 2 hubs and `truncated=true` when more remain |
| G13 | High-branching graph with `LIMIT 2` | `PROFILE` still reveals intermediate work |
| G14 | Multiple paths to same target | `min(length(p))` accurate |
| G15 | High-degree supernode | Track DB Hits, latency, and timeouts |
| G16 | Path crossing another tenant's node | Filtered out; never crosses tenant boundary |
| G17 | Edge with `active=false` | Inactive route excluded |
| G18 | Intermediate node lacks `Hub` label | Filtered per schema policy |
| G19 | Simple-path predicate on cyclic graph | No repeated nodes when required |
| G20 | Shortest A→E at depths 2 and 3 | Empty at depth 2, found at depth 3 |
| G21 | Multiple equal-length shortest paths | One vs. all shortest contract respected |
| G22 | Graph edits between two API pages | No false snapshot assumption |
| G23 | Driver timeout | Error never collapsed into `items=[]` |
| G24 | Managed transaction callback retry | External effects not duplicated |
| G25 | Unindexed starting node | `EXPLAIN` flags poor scan plan |
| G26 | APOC missing or blocked by ACL | Optional feature failure reported clearly |
| G27 | Lagging projection after MongoDB commit | Neo4j bookmark not mistaken for source watermark |
| G28 | Bulk import creates duplicate edges | Alerts on degree spike / degraded plan |
| G29 | Two tenants share `hubId` | Zero cross-tenant access |
| G30 | API returns DTO instead of `Path` | No internal property leakage |

### 21.1. Plain Java BFS Oracle for Small Test Graphs

```java
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

final class ReachabilityOracle {
    static Map<String, Integer> minimumHops(
        String source,
        Map<String, Set<String>> outgoing,
        int maxDepth
    ) {
        Map<String, Integer> found = new HashMap<>();
        Set<String> visited = new HashSet<>();
        Set<String> frontier = Set.of(source);
        visited.add(source);

        for (int depth = 1; depth <= maxDepth; depth++) {
            Set<String> next = new HashSet<>();

            for (String node : frontier) {
                for (String neighbor : outgoing.getOrDefault(
                    node, Set.of()
                )) {
                    if (visited.add(neighbor)) {
                        next.add(neighbor);
                        found.put(neighbor, depth);
                    }
                }
            }

            frontier = next;
            if (frontier.isEmpty()) {
                break;
            }
        }

        return found;
    }
}
```

The BFS oracle returns **each reachable non-start node once** with its minimum hop count. On our sample graph at depth 3: B=1, C=1, D=2, E=3.

**Difference to test:** Cypher `*1..4` can return `start` A via a cycle; the oracle pre-marks `source` as visited and excludes A. If the API excludes `start`, add `dest <> start` in Cypher and compare against the oracle under identical semantics—never mistake this difference for a driver bug.

### 21.2. Real Integration Tests vs. Mocks

A mocked driver returns stubbed rows without verifying:
- Cypher generates the expected 6 paths on the sample graph.
- `*1..3` behaves accurately with cycles and parallel edges.
- Composite uniqueness constraints exist.
- Shortest path applies predicates and costs as expected.
- Tenant filters block intermediate cross-tenant hops.
- `EXPLAIN` actually chooses an index seek at `start`.
- APOC exists and passes ACLs in deployment.
- Driver timeouts and managed retries map cleanly.

Run integration tests against a version-matched database containing branches, cycles, and high-degree hubs. A 5-node fixture verifies correctness, not production performance.

## 22. Capstone Lab: Finding Hubs Within Three Hops Under Tight Budgets

A Java service uses MongoDB as the order source of truth, Cassandra for scan history, Redis for tracking caches, and Neo4j for a **logistics route graph projection**. UI requirement: list hubs reachable from the current hub within **at most three hops**, alongside a separate API finding a **shortest path** to a specified target hub.

Constraints:
- Multi-tenant graph; all intermediate nodes must match the tenant.
- Traverse only active `NEXT_HOP` edges in the stored direction.
- Callers choose `maxDepth` in `1..3`; depth 4 requires a privileged use case.
- Return at most 100 destination cards with `minimumHops` and `truncated`.
- Enforce deadlines, monitoring, and concurrency quotas.
- Never return full path objects or internal fields.
- Neo4j projections may lag behind MongoDB commits.

**Tasks:**

1. Build a graph with a diamond and cycle; explain why path count differs from unique destination count.
2. Declare the `(tenantId, hubId)` identity constraint and directed edges.
3. Write Cypher for depths 1, 2, and 3; explain `*0..3` and `*1..`.
4. Provide a counterexample proving `LIMIT` does not protect traversal depth.
5. Write a query returning each hub once with `minimumHops` while enforcing tenant and active checks along the entire path.
6. Seed a faulty cross-tenant edge; verify the reader refuses to traverse it.
7. Implement a Java depth allowlist and bind `tenantId`, `hubId`, and `rowLimit`.
8. Build a Neo4j Driver adapter using `executeRead`, DTOs, timeouts, and row caps.
9. Write a bounded shortest-path query between two known endpoints; compare with enumerating all paths.
10. Run `EXPLAIN`/`PROFILE` on a supernode graph to inspect index seeks, expansion rows, DB hits, and sorting/aggregation cost.
11. Implement 10+ integration tests covering depth, direction, cycles, tenant scope, active flags, timeouts, truncation, and schema.
12. If returning 10,000 reachable destinations is needed, propose a materialized read model or batch checkpoint instead of deep `SKIP`.
13. Explain how source watermarks/versions surface Neo4j projection lag.
14. Design four distinct HTTP responses for no route found, truncated, timeout, and forbidden.

**Grading criteria:** answers must separate **hub sets** from **path sets**, put depth bounds inside the query, cap cardinality and time across layers, test cycles/supernodes/tenants, and never rely on `LIMIT` to limit traversed edges.

## 23. Checklist Before Deploying Bounded Neo4j Traversals

1. **Clear output unit:** target nodes, one route, all paths, shortest path, or reachability boolean?
2. **Anchored start:** starts from a constrained/indexed node rather than scanning the graph?
3. **Pattern depth bound:** uses `*1..D` with `D` server-controlled?
4. **Hop definition:** counts relationships rather than nodes; zero-hop self-matches handled?
5. **Type and direction limits:** allowlisted per business semantics?
6. **Tenant protection:** start, intermediate nodes, end, and request authorization verified?
7. **Validity checks:** active flags, validity windows, and route versions enforced?
8. **Cycle/uniqueness awareness:** trails vs. simple paths, `DISTINCT end` vs. path dedup understood?
9. **Never confuse `LIMIT` with work budget:** row caps, deadlines, concurrency quotas, supernode policies active?
10. **No unbounded collections:** avoids `collect(p)` or `result.list()` on large sets?
11. **Minimal DTOs:** raw Neo4j nodes, relationships, and path metadata hidden?
12. **Verified plans:** `EXPLAIN`/`PROFILE` run safely and fan-out benchmarked?
13. **No blind reliance on indexes:** starting index does not reduce degree at downstream steps?
14. **Explicit truncation:** capped rows never advertised as complete?
15. **No cross-request snapshot promises:** graph mutations between pages accounted for?
16. **Right shortest-path goal:** min hops vs. weighted routes and inline validity predicates aligned?
17. **Plugins treated as optional:** APOC/GDS availability and ACLs verified?
18. **Bounded timeouts and retries:** timeouts never disguised as empty lists?
19. **Counterexample tests:** diamonds, cycles, supernodes, tenant bridges, inactive edges, graph drift tested?
20. **Cross-store freshness understood:** Neo4j bookmarks separated from source projection watermarks?
21. **Clean write paths:** duplicates/cross-tenant edges blocked and degree growth monitored?
22. **Fallback strategy:** precomputed reachability, bounded BFS, or dedicated read models ready when queries exceed limits?

### 23.1. Technical References

- [Neo4j Cypher Manual](https://neo4j.com/docs/cypher-manual/current/): variable-length patterns, quantified path patterns, shortest paths, planner, and performance.
- [Neo4j Java Driver Manual](https://neo4j.com/docs/java-manual/current/): sessions, managed transactions, parameters, retries, and result consumption.
- [Neo4j Operations Manual](https://neo4j.com/docs/operations-manual/current/): security, query timeouts, resource limits, and monitoring.
- [APOC Documentation](https://neo4j.com/docs/apoc/current/): path expansion, uniqueness, and optional procedures.
- [Neo4j Graph Data Science](https://neo4j.com/docs/graph-data-science/current/): graph algorithms and in-memory projections for suitable workloads.

Cypher syntax and planner/driver behavior evolve across releases. Always verify against documentation **for your deployed version** plus integration tests, and never assume optional plugins exist in every environment.

**Conclusion:** bounding traversal depth is both a **correctness constraint and a cost control** in graph queries. Safe bounded traversal combines an indexed starting anchor, explicit relationship types/directions, pattern-level hop limits, clear cycle and duplicate-path policies, plus row, time, and concurrency limits. `LIMIT` and `DISTINCT` only shape final output; they **never replace** traversal bounds. In Java, enforce allowlisted Cypher templates, minimal DTOs, `EXPLAIN/PROFILE` verification, and multi-branch graph tests before production release.
