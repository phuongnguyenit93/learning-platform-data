# Distributing Graphs Across Machines and Cross-Region Relationship Costs

A graph database models entities as **vertices/nodes** and relationships as **edges/relationships**. The strength of this model is that applications can follow relationships directly: from a user to friends, from an account to login devices, or from a product to related products. When the entire graph fits on a single machine, relationship traversal can exploit nearby adjacency structures. Once the graph outgrows a single machine, harder questions emerge: **where are vertices and edges placed, does a traversal step require calling another machine, and what happens if that machine sits in another geographic region?**

Distributing a graph can increase storage capacity, throughput, and availability; in exchange, it introduces **routing, data transfer, update coordination, replica maintenance, and fault-handling costs**. Two queries traversing the exact same number of edges can still show wildly different latencies if the first stays mostly within one partition while the second must cross multiple partitions or data centers.

This lesson uses a social network and a fraud-detection network as running examples. Diagrams, pseudocode, and figures are provided for explanation and experiment design; **they are not executed benchmarks**. Terms such as *shard*, *partition*, and *region*, along with ACID guarantees, edge distribution schemes, and distributed traversal features, vary across graph products. Never infer from a product's Cypher/Gremlin support that it automatically distributes relationships across multiple machines at uniform cost.

## 1. From graph modeling to the distribution problem

In a social network, we have:

- `User` vertices containing user attributes.
- Directed `FOLLOWS` edges connecting a user to someone they follow.
- `Post` vertices representing posts.
- `AUTHORED` edges connecting users to posts they created.
- `LIKED` edges connecting users to liked posts.

A subgraph snippet:

~~~text
     FOLLOWS          FOLLOWS
  (Alice) ------> (Binh) ------> (Chi)
     |                              ^
     +----------- FOLLOWS ----------+
     |
     +--- AUTHORED ---> (Post P1)
                            ^
                            |
                        LIKED
                            |
                          (Dung)
~~~

Business queries vary:

| Code | Question | Traversal pattern |
|---|---|---|
| G1 | Who is Alice following? | 1-hop from Alice along `FOLLOWS` |
| G2 | Friends of friends to recommend to Alice? | 2-hop, deduplicated and excluding already-followed users |
| G3 | Which connections do Alice and Chi share? | Intersection of two neighbor sets |
| G4 | Which accounts share devices with a suspicious account? | 2–3 hops via `Device` |
| G5 | Is there a short connection path between two accounts? | Depth- and vertex-bounded graph traversal |
| G6 | Compute importance scores for all vertices | Iterative or whole-graph analytics algorithm |

G1 can be very cheap if Alice's neighbors reside near where Alice is stored. G2 can expand to hundreds or millions of candidates. G5 requires multiple communication rounds across different parts of the graph; G6 is an analytical workload, fundamentally different from short interactive traversals.

**You cannot choose a distribution strategy from vertex and edge counts alone.** You must know which keys queries start from, typical hop counts, vertex degree distributions, which relationships are traversed together, and which queries demand immediate consistency.

## 2. "Region" can carry multiple meanings

In distributed graph engineering, separate three scopes so costs are never confused:

| Scope | Meaning | Examples of incurred costs |
|---|---|---|
| **Logical partition (partition/shard)** | A subset of vertices/edges assigned to an ownership group | Owner lookup, a traversal needing to cross shards |
| **Machine or fault domain (node/rack/availability zone)** | Where one or more shards/replicas actually run | Internal RPCs, cross-rack/zone hops, replica lag, network faults |
| **Geographic region** | Data centers separated by significant geographic distance | WAN RTT, egress fees, cross-region sync lag, data residency compliance |

An edge connecting two vertices in **two shards** on the same machine has a very different cost from an edge crossing from Hanoi to Frankfurt. A shard may have replicas across multiple machines or regions; "vertex belongs to shard S2" does not automatically mean every read must hit one fixed machine.

In the rest of this lesson:

- **Cross-partition edge** is an edge whose two endpoints belong to different partitions under the current ownership scheme.
- **Cross-region edge** is a case where reading/writing along an edge must fetch data or coordinate across distinct geographic regions.
- **Locality** is the degree to which the data a query typically needs resides within a scope handleable with minimal network coordination.

These two costs are related yet not identical: a cross-partition edge can still be served locally via replicas or caches; conversely, a single partition whose replica sits in another region still incurs WAN cost.

## 3. When a graph grows large, where does the system store vertices and edges?

A logical graph model:

~~~text
Vertex A --FOLLOWS--> Vertex B --FOLLOWS--> Vertex C
~~~

can be split across multiple physical owners:

~~~mermaid
flowchart LR
    subgraph S1["Shard S1 / machine 1"]
      A["Vertex A"]
      AX["Outgoing edge list from A"]
    end
    subgraph S2["Shard S2 / machine 2"]
      B["Vertex B"]
      BX["Outgoing edge list from B"]
    end
    subgraph S3["Shard S3 / machine 3"]
      C["Vertex C"]
    end
    A -->|"FOLLOWS"| B
    B -->|"FOLLOWS"| C
    A -.-> AX
    B -.-> BX
~~~

This diagram is only a visualization. How a real product stores edges can include:

1. Storing edges alongside the **source vertex**, speeding up outgoing edge traversal.
2. Storing edges alongside the **target vertex**, speeding up incoming edge traversal.
3. Storing both directions or **adjacency copies**, improving read speed at higher sync cost.
4. Partitioning edges separately or relying on an indexing/routing service.
5. Partitioning data by workload and caching/distributing partial neighborhoods.

Therefore, do not assume every distributed graph query must touch the machine holding **all** of both endpoints. Inspect the **engine's actual access path**: where neighbor IDs come from, when neighbor properties are needed, when shards must be crossed, and how data is cached or replicated.

### 3.1. Data ownership and replicas

An **Owner** is the location designated by the system as primarily responsible or authoritative for writes to a piece of data. A **Replica** is a copy improving availability or serving reads. A vertex may have multiple replicas, requiring clear rules on where updates land, how conflicts resolve, and how fresh each replica is.

A mandatory design question:

> If edge A→B is stored near A while B's status lives on another shard, can a query needing B's exact latest name/status be answered solely from A's local adjacency copy?

If adjacency entries store only IDs, the system must still fetch B's properties or maintain a projection/cache with explicit refresh rules.

## 4. Distributing by vertex: vertex partitioning and edge cuts

The most intuitive strategy assigns each vertex to one shard. Edges connecting two vertices in the same shard are **internal edges**; edges connecting vertices in different shards are **cut edges**.

~~~text
Shard S1                    Shard S2
  (A) -----> (B)            (D) -----> (E)
   |           |              ^
   v           +--------------+
  (C)                cut edge B -> D
~~~

Let `p(v)` denote the shard owning vertex `v`. For an illustrative undirected edge count, `(u, v)` is a cut edge if `p(u) != p(v)`. For directed graphs, cut edges can be counted per traversal direction and weighted by workload.

Simple cut ratio:

\[
\text{Cut ratio} =
\frac{\#\{(u,v)\in E:p(u)\ne p(v)\}}{|E|}
\]

For example, with 100,000 edges and 8,000 crossing between shards, the cut ratio is 8%. This indicates how heavily the graph structure is split, yet **does not directly equal network RPC rate**: a query might never traverse those cut edges, multiple edges might batch into one RPC, or local replicas might already hold the data.

For skewed query workloads, consider the **access-weighted cut ratio**:

\[
\text{Weighted cut ratio} =
\frac{\sum_{e\in E}w(e)\cdot I[p(u_e)\ne p(v_e)]}
     {\sum_{e\in E}w(e)}
\]

where `w(e)` is the frequency or importance of traversing edge `e` over an observation window. This is an analytical model for designers; calculating it accurately requires runtime telemetry, not static graph data alone.

### 4.1. Competing goals: few cuts vs. balanced load

An ideal partitioning algorithm keeps frequently co-traversed edges in the same shard. Yet packing an entire massive community onto one shard can overload that shard or exceed its memory capacity.

Two goals frequently conflict:

- **Minimize cross-shard communication:** keep tightly connected vertices close together.
- **Balance resources:** distribute vertex counts, edge counts, read/write load, RAM, and CPU so no shard runs hot.

Putting all vertices on a single shard gives a cut ratio of 0 without solving distribution at all. Any partitioning evaluation must measure **load and size skew** alongside cut ratio.

## 5. Distributing by edge and the high-degree vertex problem

In real graphs, degree distributions are often highly skewed. A celebrity account may have millions of followers while typical users have a few dozen. A vertex with extraordinarily many edges is commonly called a **supernode** or **hub**.

Assigning every edge incident to a hub onto a single shard can overwhelm that shard with read traffic, giant adjacency lists, or concentrated write load.

An alternative is **edge partitioning / vertex cut**: spreading a hub's edges across multiple shards, accepting that one logical vertex has multiple replicas or proxy parts in several places.

~~~text
                 (Hub H) — logical vertex
                      |
          +-----------+-----------+
          |           |           |
       Shard 1     Shard 2     Shard 3
       edges H-*   edges H-*   edges H-*
          |           |           |
       A, B, C      D, E, F     G, H, I
~~~

Potential benefits include spreading adjacency read/write load and avoiding huge edge concentration on one machine. In return, an operation reading **all** of a hub's neighbors must merge parts across shards; hub properties may require syncing across replicas; and updates/deletes incur extra coordination overhead.

| Strategy | Primary division unit | Potential benefit | Trade-off |
|---|---|---|---|
| Vertex partitioning / edge cut | Vertices assigned to shards; edges may cross boundaries | Easy to locate vertex owner | Hubs can overload; traversals cross cut edges |
| Edge partitioning / vertex cut | Edges distributed across shards; vertices may have proxies | Spreads hub adjacency load | Must merge neighbors, sync vertex state |
| Hybrid | Normal vertices by owner; hubs or special edges split further | Balances locality and skew | Complex routing and recovery rules |
| Replicated neighborhood | Replicate hot neighborhood portions | Cuts remote reads | Costs RAM/storage and freshness maintenance |

These names represent families of strategies; each product may support only a subset or use different internal mechanisms. Never restructure application data around "vertex cut" terminology if your DBMS does not support that placement model.

## 6. Which machines does a two-hop traversal touch?

Suppose Alice is on shard S1, and two people Alice follows live on S2 and S3. To recommend friends-of-friends, the system must inspect neighbors of those intermediate vertices.

~~~mermaid
flowchart LR
    subgraph P1["S1"]
      A["Alice"]
    end
    subgraph P2["S2"]
      B["Binh"]
      D["Dung"]
    end
    subgraph P3["S3"]
      C["Chi"]
      E["Em"]
    end
    A --> B
    A --> C
    B --> D
    C --> E
~~~

Logical steps:

1. Look up Alice's direct neighbor list.
2. Collect IDs of vertices in the hop-1 frontier.
3. Determine the shard owning each frontier vertex.
4. Read adjacency lists of those vertices, potentially sending RPCs to S2 and S3.
5. Merge, deduplicate candidates, and filter out Alice and already-followed users.
6. Rank results and return only the requested count.

Step 4 makes a major difference. If Alice's neighbors reside on shard S1, traversal stays relatively local. If the frontier spans many shards, the coordinator must fan out; if data spans distant geographic regions, each frontier round also pays WAN latency.

### 6.1. Frontier growth by hop count

With average neighbor count `d`, an unbounded traversal can generate roughly `d^k` paths of length `k` in a naive model ignoring collisions:

\[
\text{Potential paths after }k\text{ hops}\approx d^k
\]

If each vertex averages 100 neighbors:

| Depth | Potential paths under naive model | Risk |
|---|---:|---|
| 1 hop | 100 | Usually small |
| 2 hops | 10,000 | Needs filtering and intermediate caps |
| 3 hops | 1,000,000 | Large fan-out; often too expensive for interactive APIs |
| 4 hops | 100,000,000 | Hard to meet latency SLAs if traversed freely |

These are **potential paths**, not unique vertices; real graphs have cycles and collisions, and algorithms can prune, deduplicate, and cap. Conversely, a supernode with millions of edges makes expansion counts far larger than an average-degree model predicts. Thus limits like `maxDepth`, `maxVisitedVertices`, `maxEdges`, and time budgets serve not only optimization but also resource protection.

### 6.2. Batching and fan-out

If a frontier contains 1,000 vertices spread across 8 shards, the system does not necessarily need **1,000 RPCs**. Requests can be grouped by shard, sent as 8 parallel batches, and merged.

Still, reducing round trips does not eliminate total bytes transferred; you must manage oversized responses, per-shard queues, and **stragglers** (one slow shard stalling the whole query). When many concurrent traversals send batches to the same hot shard, p99 latency spikes even if p50 looks fine.

## 7. Calculating the cost of a cross-region relationship

Network cost has at least two distinct parts: **fixed round-trip latency** and **byte transfer time**. A qualitative estimate:

\[
T_{\text{remote}}\approx T_{\text{RTT}}+
\frac{\text{bytes transferred}}{\text{effective bandwidth}}+
T_{\text{queue}}+T_{\text{server}}
\]

For a multi-round dependent traversal:

\[
T_{\text{traversal}}\approx
\sum_{\text{frontier rounds}}\max_{\text{parallel RPCs in round}}T_{\text{RPC}}
+T_{\text{merge}}+T_{\text{application}}
\]

These equations are **not exact performance models** for every engine; they distinguish latency, throughput, queuing, and sequential round dependencies. If round 2 only learns which neighbors to query after round 1 completes, the rounds cannot overlap completely, even though RPCs **within one round** run in parallel.

### 7.1. Illustrative latency example

Suppose a test environment has the following **hypothetical** measurements/values:

- One intra-region RPC with small payload: 1–3 ms.
- One cross-region RPC to a distant geography: 40–70 ms.
- A traversal requiring three sequential frontier-expansion rounds.
- Each round runs parallel RPCs, waiting for results needed by the next round.

In an idealized case considering RTT alone, three remote rounds already contribute **120–210 ms** before counting queuing, CPU, response payloads, timeouts, and retries. If the same rounds execute locally, fixed network overhead is vastly smaller. This is not a claim that every cross-region request takes those exact times; RTT, round count, prefetching, and caching depend on implementation.

A query taking **just one step from A to B** can still be expensive if B resides in a distant region and B's properties have no local replica. Conversely, hundreds of cross-partition edges within the same data center can sometimes be batched faster than three sequential WAN round trips.

### 7.2. Cost is more than latency

Cross-region data transfer also creates:

- **Bandwidth and egress:** monetary cost or quota per byte leaving a region/VPC/provider.
- **Serialization:** encoding IDs, properties, and neighbor lists into requests/responses.
- **Tail latency:** a single slow shard delays the entire merge step.
- **Backpressure:** large frontiers push heavy request bursts onto a subset of nodes.
- **Retry amplification:** network errors cause the same traversal path to be invoked repeatedly.
- **Replication and sync:** updating an edge/vertex may require propagating changes remotely.
- **Data residency constraints:** certain attributes may be legally barred from replication to other regions.

Thus "reducing cross-region edges" is only part of the objective. Measure **remote RPCs per query, remote bytes, accessed regions, p95/p99 latency, timeout rates, and synchronization overhead**.

## 8. Comparing ways to partition a graph

There is no single universal partition key suitable for all graphs. Several strategy families can be evaluated against your workload:

| Strategy | How it works | Strengths | Limitations to check |
|---|---|---|---|
| Hash by vertex ID | `shard = hash(vertexId) % N` or equivalent routing | Simple, typically balances vertex counts well | Community relationships get heavily cut |
| Range by ID/key | Key ranges assigned to specific shards | Good when queries/ranges align with splits | Load skew if data is uneven or IDs increase monotonically |
| By tenant | Keep most of one tenant's graph in the same region/shard | Effective for isolated multi-tenant graphs | Giant tenants cause imbalance; weak for cross-tenant links |
| By community | Place densely connected vertices on the same shard | Can cut cross-shard traversal | Partitioning overhead; must update as graph evolves |
| By geography | Place vertices near frequent access or required residency | Cuts WAN traffic for local queries | Cross-region links and mobile users create trade-offs |
| By hot vertex / edge | Spread hub adjacency across multiple shards | Relieves hot-spot concentration | Full-hub reads and consistency grow complex |
| Hybrid / workload-aware | Combine tenant, community, heat, and replicas | Closely tailored to real queries | Harder routing, rebalancing, and operations |

Hashing makes starting simple, yet the probability of an intra-shard edge when vertices are assigned nearly independently across `N` balanced shards is roughly `1/N`. Most edges get cut when communities are ignored. This probabilistic intuition assumes independent assignment; it does not reflect every hash function or graph topology.

Conversely, community placement can keep most edges inside one shard, yet must handle communities that outgrow one machine or pairs of communities frequently queried together while sitting in separate regions.

## 9. Place data by query pattern, not by edges alone

If 80% of queries start from a user and traverse 1–2 hops within a community, community co-location works very well. Yet if 80% of queries trace paths from suspicious accounts to any shared devices system-wide, placing by tenant or country can incur heavy edge cuts because fraud routinely crosses boundaries.

Fraud-detection example:

~~~text
(Account A) --USES--> (Device X) <--USES-- (Account B)
     |                                         |
     +-- TRANSFER_TO --> (Account C) <---------+
                           |
                          USES
                           v
                        (Device Y)
~~~

Q1: "How many accounts currently use Device X?" starts from `Device X`.

Q2: "Do accounts within two hops of Account A share devices?" starts from `Account A` and expands to `Device`.

Q3: "Is there a transfer chain connecting A to C within at most four hops?" is a typed, directed traversal.

Placing Account by tenant and Device by ID might optimize one query type while penalizing another. Moreover, a popular device shared by thousands of accounts can become a **supernode**.

Document these trade-offs in an **access-pattern matrix**:

| Query | Starting vertex | Traversed edges | Depth | Filters | Desired limit / latency |
|---|---|---|---|---|---|
| F1 | Device ID | `USED_BY` | 1 | Active accounts | Return 100 most recent |
| F2 | Account ID | `USES` then `USED_BY` | 2 | Device type, time range | Target p95 |
| F3 | Account ID | `TRANSFER_TO` | ≤4 | Risk and timestamp | Max visited vertex cap |
| F4 | Tenant ID | Full tenant graph | Whole graph | Aggregations | Run as analytics job |

No technical trick guarantees one vertex/edge layout is optimal for all of F1–F4. Optimize for the critical online path and design separate execution paths for analytical queries.

## 10. Is an edge stored once or multiple times?

If building a graph layer atop a key–value or document store, you might store adjacency lists by source vertex:

~~~text
out:A -> [B, C, D]
out:B -> [C]
out:C -> [E]
~~~

Edge `A -> B` is easy to read from `out:A`. Finding all vertices with an edge **incoming to** B requires a reverse index or wide scan. One option is storing both directions:

~~~text
out:A -> [B, C, D]
in:B  -> [A, ...]
~~~

This speeds up bidirectional reads while creating **two write paths**. Adding edge `A -> B` requires keeping `out:A` and `in:B` synchronized per business requirements. If they sit on different shards or regions, updates are no longer a simple single-record write.

A model with stable edge IDs:

~~~json
{
  "edgeId": "follows:a:b",
  "source": "a",
  "target": "b",
  "type": "FOLLOWS",
  "createdAt": "2026-11-14T09:00:00Z",
  "version": 3
}
~~~

You can designate **one authoritative edge record** and derive `out`/`in` projections, or use database-supported transactions when atomic updates are required. Under eventual consistency, APIs must tolerate and handle windows where one side sees the edge before the other does.

### 10.1. Adding and deleting relationships

Correctness questions:

1. If a user successfully follows B, must B see the new follower immediately?
2. If A unfollows B, may recommendation outputs temporarily see the stale edge?
3. If A is deleted, must all incident edges vanish in one transaction or via a background job?
4. If the outgoing update succeeds while the incoming update fails, which retry mechanism avoids duplicate edges?
5. If two regions concurrently update the same edge's state, what versioning or conflict-resolution rule applies?

For sensitive decisions such as blocking accounts, transferring money, or checking access rights, relationship sync lag may be unacceptable. Never use recommendation freshness tolerances as the standard for every edge type.

## 11. Replication, caching, and neighborhood locality

There are three ways to cut network hops:

1. **Colocation:** place vertices frequently traversed together in the same shard or region.
2. **Replication:** keep data copies in regions where reads occur.
3. **Caching results/adjacency:** cache hot neighborhoods or frequent query results close to request origins.

Each cuts one cost while introducing a trade-off.

| Approach | What does it save? | What must be managed? |
|---|---|---|
| Community placement | Cuts remote traversals within communities | Repartitioning as communities shift, load balancing |
| Local region read replicas | Cuts WAN RTT on certain read paths | Replication lag, consistency, regional access rules |
| Adjacency caching | Cuts repeated edge lookups | TTL/invalidation, cache stampedes, memory |
| Caching 2-hop results | Avoids recomputing expensive traversals | Invalidation when many edges change |
| Materialized projections | Serves precomputed common result sets | Build pipelines, replay, reconciliation, freshness |
| Prefetch/batch frontiers | Reduces small RPC round trips | Higher speculative data transfer and transient memory |

A list of 20 popular friends is easy to cache. A result for "all paths up to four hops from this account" can change whenever any of thousands of edges change, making caching and invalidation vastly harder.

**Caching does not solve correctness on its own.** For access control, account blocks, or fraud checks, stale results cause business failures. Explicitly define which relationship types permit stale reads and for how long.

## 12. When edges cross distant geographic regions

Suppose a system spans two geographic regions:

~~~text
Region VN                      Region EU
  Shard A                         Shard B
  (User V1) --- FOLLOWS -------> (User E1)
  (User V2)                       (User E2)
~~~

If V1's request executes in VN and needs E1's metadata or incident edges stored in EU, the system may trigger a WAN RPC. Approaches include:

- **Direct remote call to EU:** fewer copies, yet bound to WAN latency and availability.
- **Read E1's replica in VN:** faster when a valid copy exists, at the cost of accepting or bounding lag.
- **Cache partial E1 adjacency in VN:** saves repeated remote reads, requiring eviction policies.
- **Co-locate frequent relationship groups:** reduces cross-region calls for primary workloads, constrained by operational/legal data placement rules.
- **Split the query:** return local results rapidly and augment cross-region data asynchronously if UI/business allows.

Geographic factors to evaluate include cross-region latency, egress fees, recovery objectives, data residency regulations, request routing, operational permissions, and full-region outages.

### 12.1. Read near the user or near the data?

Placing the API in the user's region does not guarantee fast queries if most required vertices/edges live in another region. Conversely, routing the whole request to the data's region reduces internal graph RPCs while increasing client-to-API latency. Measure **end-to-end latency** from client to response, not merely graph-engine-to-storage time.

For complex routing, a coordinator may choose an execution site close to **the majority of the frontier** or primary data owners rather than always pinning to one fixed gateway.

### 12.2. What does a cross-region write require?

If a relationship written in VN must become visible in EU, contracts vary:

- **Local write, async replication:** faster writes, accepting replication lag and temporary divergence.
- **Multi-replica/multi-region acknowledged writes:** higher coordination and latency; exact guarantees depend on system and configuration.
- **Single primary write region:** routes writes to the owner, simplifying conflicts while incurring WAN latency and owner-region dependency.
- **Multi-region writable:** improves write availability/locality while requiring conflict resolution and invariant design.

Never assign labels like "strong consistency", "linearizable", or "exactly once" based solely on replica count. Read official product guarantees, configure read/write consistency levels, and test real fault scenarios.

## 13. When partitions and replicas fail

A traversal may succeed at S1 and fail at S3. The system must decide whether to error out, return partial results, or try another replica.

~~~mermaid
flowchart TD
    A["2-hop traversal request"] --> B["Read frontier from S1"]
    B --> C["Call S2 and S3"]
    C --> D{"S3 timed out?"}
    D -->|No| E["Merge complete results"]
    D -->|Yes| F{"Replica / retry policy available?"}
    F -->|Yes| G["Try fallback path with bounded timeout"]
    F -->|No| H["Return error or clearly labeled partial result"]
    G --> I{"Sufficient trusted results?"}
    I -->|Yes| E
    I -->|No| H
~~~

Never silently return "no connection path" when a shard holding relevant vertices failed to respond. In fraud detection, **missing data** must be distinguished from **no path exists**. For friend suggestions, partial results may be acceptable if allowed by the product, clearly flagged, and handled properly.

Timeouts and retries must fit within the **overall request budget**—for example, with a 300 ms deadline, each hop cannot retry three times with a 300 ms timeout. Retries also amplify load on already struggling shards; apply appropriate backpressure, retry budgets, and circuit breakers.

## 14. Practicing neighborhood and multi-hop graph queries

To use a concrete syntax, we express the logical social network model in **Cypher**. The statements below illustrate query expressions; actual distributed execution capabilities must be verified on your chosen graph engine. Being able to write Cypher does not mean the engine automatically distributes vertices across machines.

### 14.1. Finding who Alice follows

~~~cypher
MATCH (u:User {id: $userId})-[:FOLLOWS]->(friend:User)
RETURN friend.id AS friendId
LIMIT 50;
~~~

Desired access path: locate Alice by `User.id`, read outgoing adjacency edges, and retrieve required friend attributes. If friend IDs sit inside edge records or adjacency projections, part of the read can be served locally; if full friend profiles live elsewhere, remote owner calls may be needed.

### 14.2. Friend-of-friend recommendations

~~~cypher
MATCH (u:User {id: $userId})-[:FOLLOWS]->(f:User)
      -[:FOLLOWS]->(candidate:User)
WHERE candidate <> u
  AND NOT EXISTS {
    MATCH (u)-[:FOLLOWS]->(candidate)
  }
RETURN candidate.id AS candidateId,
       count(DISTINCT f) AS mutualFollowees
ORDER BY mutualFollowees DESC
LIMIT 20;
~~~

The query performs two expansion hops plus an exclusion check for already-followed candidates. Inspect the **frontier size** at every step. If Alice follows 5,000 accounts including a supernode, intermediate results can be massive even though only 20 people are returned.

`LIMIT 20` at the end **does not automatically limit the engine to inspecting 20 candidates**; bounding actual work requires understanding the execution plan, indexes, expansion order, pushable filters, and top-k operators.

### 14.3. Depth-bounded traversal in fraud detection

Query illustrating accounts sharing a device:

~~~cypher
MATCH (a:Account {id: $accountId})-[:USES]->(d:Device)
      <-[:USES]-(other:Account)
WHERE other <> a
RETURN DISTINCT other.id AS relatedAccountId
LIMIT 100;
~~~

Logically this is 2 hops. If `Device` is a supernode, intermediate results can explode. Add filters on timestamp, device type, risk criteria, and traversal budgets from business rules. In a distributed setup, reading `Device` adjacency can become a bottleneck or fan out across many shards.

### 14.4. Optimization capabilities depend on the engine

Products differ in starting-point indexes, query planners, cardinality statistics, distributed traversal, locality-aware execution, caching, and projections. Never compare two graph DBs solely by shorter query syntax. Measure **expanded vertices/edges, remote requests, transferred bytes, dependent round trips, and real latency**.

## 15. Avoiding N+1 calls and overly wide frontiers

A common implementation mistake:

~~~text
Read 500 users whom Alice follows.
for each user:
    call remote API to fetch who they follow.
Then merge.
~~~

If each network call takes tens of milliseconds, a serial loop becomes painfully slow. Firing 500 parallel requests does not fully solve the problem either, as it pressures connection pools and hot shards.

Better approach:

1. **Fetch the frontier in one query**, bounded per requirements.
2. **Group IDs by shard owner** when the API/engine layer exposes routing.
3. **Batch** neighbor lookups with a capped concurrency level.
4. **Filter early** by edge type, time, properties, and access scope.
5. **Deduplicate early** to avoid re-expanding the same vertices unnecessarily.
6. **Guard against supernodes** or route them to specialized handling when branching explodes.
7. **Stop on budget** for visited vertices/edges, returned bytes, and deadlines.
8. **Measure discarded work**: intermediate elements expanded prior to `LIMIT 20`.

If a query demands computing all paths across millions of nodes, it belongs in **offline analytics** rather than a synchronous API. For interactive queries, require business rules to define depth, edge types, and pruning clearly.

## 16. Correctness when relationships mutate concurrently

A distributed graph is not frozen during traversal. Suppose while reading G2, Alice unfollows Binh and Chi adds a new edge. Results may mix different snapshots if the engine does not guarantee a consistent view across the entire traversal.

Ask:

- Can the query use **eventual consistency**, or does it need a point-in-time snapshot?
- Is **read-your-writes** required immediately after adding/removing an edge?
- When deleting a vertex, must all incident edges vanish before any subsequent query returns?
- When two regions update the same edge concurrently, what ordering and conflict resolution apply?
- May a query confirming "no relationship exists" return that conclusion if one shard timed out?

For recommendations, a few seconds of staleness may be fine. For access control, blocks, or transactions, stricter consistency is needed. Document guarantees as a **per-access-path business contract**, rather than picking one global setting blindly.

### 16.1. Identifier keys and uniqueness constraints

If `FOLLOWS` forbids duplicates for the same source–target pair, a custom model can use a stable ID such as `follows:<sourceId>:<targetId>`. However, a per-shard unique key does not automatically guarantee cluster-wide uniqueness if the same edge is written in two regions without coordination.

When deleting/canceling a relationship, define how replicas, caches, projections, and late-arriving events behave. An out-of-order "add edge" event arriving after "delete edge" can resurrect a deleted link unless versioning, event ordering, or conflict guards are in place.

## 17. Multi-tenant data and access boundaries

Multi-tenant graphs often have **intra-tenant** links and occasionally **cross-tenant** links. Placing data by tenant cuts cross-shard traffic for internal queries, yet partitioning must never be mistaken for authorization.

Example:

~~~text
Tenant A: Account A1 -> Device Shared
Tenant B: Account B1 -> Device Shared
~~~

A fraud engine may need links through `Device Shared`, yet Tenant A's app should not automatically see Tenant B's accounts. Cross-tenant queries require an explicit data contract: which fields are shared, whether outputs are anonymized or risk-scored only, who may invoke them, and audit trails.

Data residency rules matter just as much. If personal data must stay in one region by policy, **replicating full vertices or properties** to another region for locality can violate compliance. You may need minimal projections, tokenized IDs, or distributed execution returning restricted summaries. Such constraints directly shape query capabilities and must be considered from day one.

## 18. Rebalancing shards as the graph grows

A distribution strategy that worked well initially can degrade over time:

- One community grows rapidly and overloads its shard.
- A regular user turns into a supernode.
- Query patterns shift from 1-hop to 3-hop.
- User traffic shifts to another geographic region.
- Tenants are added or shard count scales from 4 to 16.
- Vertex/edge attributes and retention cause uneven storage growth.

**Repartitioning** transfers storage/access ownership across shards. It is not merely copying vertices: edges or adjacency lists must move, routing metadata must update, ongoing writes must be handled, and stale/split answers during cutover must be avoided.

A typical migration workflow:

~~~text
Compute new partition map
   |
   v
Identify vertices/edges to move
   |
   v
Copy snapshot and sync ongoing mutations
   |
   v
Reconcile data, relationships, and versions
   |
   v
Shift routing under controlled cutover
   |
   v
Monitor errors, latency, and clean up old copies
~~~

Exact mechanisms depend on the engine: some rebalance automatically while others require application orchestration. Always support rollback or recovery so queries during migration never observe a vertex without its edges.

**Maintaining locality carries ongoing cost.** Graph communities shift as users make friends, relocate, or transact; aggressively chasing minimal edge cuts can trigger constant data movement. Weigh query savings against migration overhead and write impact.

## 19. Graph OLTP and graph analytics differ

Not every graph workload benefits from the same distribution layout.

**Online traversal (OLTP):** reads a few hops from one or a few starting vertices under tight deadlines; usually relies on selective starting indexes and neighborhood locality.

**Graph analytics:** PageRank, connected components, label propagation, community detection, or centrality; typically iterates over massive edge sets across many passes, fitting batch/message-passing/snapshot distributed engines.

For example, PageRank runs repeated score-propagation rounds across neighbors. Even without per-edge RPCs, **total message volume crossing cut edges** per round can be huge.

If an app only serves recommendations from precomputed scores, reading from a projection beats running PageRank on every page load. Conversely, ad-hoc path discovery for fresh events requires online traversal when precomputed answers do not exist.

| Need | Key characteristic | Design direction |
|---|---|---|
| Fetch 20 followers | 1-hop, low latency | Vertex-keyed adjacency, paging, caching |
| Friend-of-friend suggestions | 2-hop, wide frontier | Locality, candidate caps, batching, top-k |
| Detect risky connections | 2–4 hops, edge-type filters | Bounds, freshness, result completeness |
| System-wide PageRank | Many passes over many edges | Graph analytics engine, partition messaging, checkpoints |
| Regional relationship counts | Aggregations or histograms | Materialized aggregates / columnar analytics |
| Event-driven traversal | Graph mutating continuously | Streaming updates, index/adjacency maintenance |

Before buying or architecting a distributed graph database, clarify whether it must serve interactive OLTP, whole-graph analytics, or both via separate components.

## 20. Simulating partitioning before deploying a real cluster

You can study **edge cut** impact with a small standard-library Python simulation without needing a cluster. This simulation measures cross-shard edge ratio and vertex/edge skew; **it does not measure real network latency**.

Synthetic dataset:

- 10,000 vertices across 20 communities.
- 8 shards.
- Each vertex has outgoing edges; a small fraction are hubs.
- Most edges connect to vertices in the same community.
- Compare **hashing by ID** against **placing each community on one shard**.

Save as `graph_partition_lab.py`:

~~~python
from collections import Counter
from random import Random

SEED = 20261114
N = 10_000
COMMUNITIES = 20
SHARDS = 8
GROUP_SIZE = N // COMMUNITIES

rng = Random(SEED)

def community(v):
    return min(v // GROUP_SIZE, COMMUNITIES - 1)

def hash_shard(v):
    # Deterministic illustrative mapping; avoid Python hash() which varies across processes.
    return (v * 2654435761) % SHARDS

def community_shard(v):
    return community(v) % SHARDS

def random_vertex_in_community(group):
    begin = group * GROUP_SIZE
    end = min(begin + GROUP_SIZE, N)
    return rng.randrange(begin, end)

edges = []

for source in range(N):
    # 1% of vertices are hubs: each hub has many more relationships.
    degree = rng.randint(100, 250) if source % 100 == 0 else rng.randint(3, 12)

    for _ in range(degree):
        if rng.random() < 0.85:
            target_group = community(source)
        else:
            target_group = rng.randrange(COMMUNITIES)

        target = random_vertex_in_community(target_group)

        if target == source:
            continue

        edges.append((source, target))

def inspect(name, shard_of):
    vertex_counts = Counter(shard_of(v) for v in range(N))
    cut_edges = 0
    edge_load = Counter()

    for source, target in edges:
        s = shard_of(source)
        t = shard_of(target)
        edge_load[s] += 1
        if s != t:
            cut_edges += 1

    ratio = cut_edges / len(edges)
    print(f"\n{name}")
    print(f"edges={len(edges)}, cut_edges={cut_edges}, cut_ratio={ratio:.3%}")
    print("vertex_count_per_shard:", sorted(vertex_counts.items()))
    print("outgoing_edge_load:", sorted(edge_load.items()))
    print("max/min edge load:", max(edge_load.values()) / min(edge_load.values()))

inspect("hash by vertex", hash_shard)
inspect("community placement", community_shard)
~~~

Run:

~~~bash
python graph_partition_lab.py
~~~

### How to interpret

With synthetic data where 85% of edges stay within the same community, community placement **predictably** produces far fewer cut edges than independent ID hashing. However, 20 communities cannot divide evenly across 8 shards; communities and hubs create edge-load skew. The printed metrics illustrate both goals simultaneously: **locality and load balance**.

Changing `0.85` to `0.20` increases cross-community traffic, shrinking community placement's advantage. Adding more hubs or making one community 20x larger can break balance under community placement.

Simulation limits:

- Does not simulate replicas, caching, networking, consistency, persistence, or CPU.
- Treats every cut edge as unit cost, whereas real RPCs can batch.
- Omits traversal frequency weights: rare edges and hot edges count equally.
- Does not model write hotspots, temporal graph churn, or cross-region shard placement.

Use it to **build intuition about partitioning**, then benchmark on your actual target engine before making production decisions.

## 21. Cluster experiments: measure traversal, not just edge counts

Once running a distributed graph engine, design a controlled benchmark covering data, queries, and configuration.

### 21.1. Dataset

Hypothetical plan:

| Component | Initial setup to prepare |
|---|---|
| Vertices | 1 million Users and 200 thousand Devices |
| Edges | 10 million FOLLOWS, 2 million USES |
| Communities | 100 groups with skewed sizes |
| Hubs | 0.1% high-degree vertices |
| Partitioning | 4, 8, then 16 shards |
| Geography | Single region first, then two regions if infrastructure permits |
| Data churn | 5% of edges added/deleted per day during simulation |

These numbers describe test data to prepare, not target SLAs for any graph database. In smaller learning environments, scale down counts while preserving **degree skew, communities, and cross-community edges**.

### 21.2. Test queries

| Workload | Access path | What to observe |
|---|---|---|
| W1 | G1 1-hop from normal user | Baseline locality and read latency |
| W2 | G1 from supernode | Adjacency size, hot shard |
| W3 | G2 2-hop within community | Frontier, merge, edge cuts |
| W4 | G2 2-hop across communities | Cross-shard RPCs and remote bytes |
| W5 | G4 2–3 hops via Device | Hot Devices and result correctness |
| W6 | Add/remove FOLLOWS/USES | Write latency, lag, update fan-out |
| W7 | Same query from remote region | RTT, egress, timeouts, read consistency |
| W8 | Loss of one shard/replica mid-traversal | Availability and partial-result handling |

### 21.3. Metrics to collect

Do not stop at "how many ms did the query take". A measurement table should capture:

| Group | Metrics |
|---|---|
| Results | Vertices/edges matched, post-filter count, completeness |
| Latency | p50, p95, p99, timeouts, error rate, client end-to-end |
| Expansion | Actual hops, frontier counts, visited vertices/edges, deduplications |
| Network | Remote RPCs/query, RPCs per shard/region, transferred bytes, egress |
| Balance | Vertex/edge counts, CPU, RAM, queues, hot shards |
| Consistency | Replication lag, stale reads, projection update failures |
| Operations | Rebalance duration, recovery time, consumed resources |
| Economics | Storage, replicas, cross-region transfer, maintenance cost |

**Counting cut edges does not replace query-level metrics.** A partition layout with a 5% cut ratio where every cut edge sits on the hot G2 path can perform worse than a 15% cut-ratio layout whose cut edges are rarely traversed.

### 21.4. Fair comparison rules

1. Fix engine version, machine types, topology, dataset, replication/consistency, and client configuration.
2. Warm up caches, then measure over a sufficiently long window with defined concurrency and query mix.
3. Record both **offered request rate** and **achieved throughput**; if the load generator saturates, do not mistake that for system limits.
4. Test partitioning policies while keeping workloads and data as identical as possible.
5. Increase concurrency and edge scale; track p99 and slowest shards rather than averages alone.
6. Test hot nodes, cross-community hops, cold/warm caches, and controlled replica failures.
7. Measure write and rebalance impact, because read-optimized layouts can make writes very expensive.
8. Frame conclusions within test bounds and trade-offs rather than treating one run as universal truth.

## 22. A complete cost-analysis example

Suppose a friend-recommendation request triggers three frontier rounds and touches two regions. Two options exist:

**Option A — Hash by ID:**

- Vertices spread fairly evenly across 8 shards.
- Many intra-community relationships are cut.
- Each 2-hop query typically sends batches to 6–8 shards.
- Writes rarely move communities; routing stays simple.

**Option B — Community placement:**

- Most intra-community relationships resolve within 1–2 shards.
- Cross-community queries still require remote calls.
- An oversized community risks creating a hot shard.
- As the graph mutates, relocating vertices/edges and balancing load costs extra work.

Suppose measurements yield the following **illustrative** numbers:

| Hypothetical metric | A: Hash | B: Community |
|---|---:|---:|
| Cut ratio | 76% | 14% |
| Average remote RPCs for G2 | 9 | 3 |
| G2 p95 | 180 ms | 90 ms |
| G2 p99 | 390 ms | 310 ms |
| Hottest shard CPU | 63% | 92% |
| Edge-insert p95 latency | 22 ms | 27 ms |
| Periodic rebalance time | Lower | Higher |

**This is a hypothetical table for practicing interpretation, not real benchmark results.** B clearly looks better on average G2 performance, yet its hottest shard already sits near saturation, risking severe p99 degradation under higher concurrency. Looking only at cut ratio and p95 hides the operational risk of an oversized community.

A sound conclusion states: B wins for this tested workload and setup, yet requires supernode mitigation and peak-load validation before production rollout. Hybrid placement or splitting giant communities into sub-partitions can then be tested and re-measured.

## 23. When should you change the model or queries?

Warning signs to revisit the design:

- Interactive traversals routinely cross many shards on every hop.
- Only the top 20 results are needed, yet the engine expands millions of edges before filtering.
- One supernode saturates a shard while other shards sit mostly idle.
- Cache/replica sync lag exceeds business tolerances.
- One relationship update triggers too many projection writes, spiking write latency.
- APIs call multiple regions just to fetch a few properties that a projection could serve locally.
- Rebalancing continuously shuffles data because communities shift rapidly.
- Whole-graph analytics jobs starve user-facing OLTP graph queries.

Remedies include reducing hop depth, filtering earlier by edge type/time, changing partitioning, adding bounded replication, introducing query-serving projections, or isolating analytics on a separate engine. Every change must preserve **authoritative sources of truth, sync rules, and correctness criteria**.

## 24. Capstone exercise

**Prompt:** A fraud-detection app has 2 million accounts, 300 thousand devices, and `USES` and `TRANSFERS_TO` edges. Accounts are scoped by tenant and region, yet a device can link to multiple accounts across tenants. The product requires finding accounts sharing devices within two hops at p95 under 200 ms under your team's target load.

Tasks:

1. **Model:** sketch both vertex types and both directed edge types; identify which edges need reverse lookups and which attributes must always stay fresh.
2. **Write query patterns:** one 1-hop query, one 2-hop query, and one time-filtered 3-hop query. Bound max vertices/edges and result counts.
3. **Partition data:** compare hashing by Account ID, placing by tenant/region, and placing by community. Highlight edge cuts and hot-shard risks for each.
4. **Analyze supernodes:** one device connects to 100,000 accounts. Propose handling strategies and neighborhood merge costs.
5. **Estimate WAN cost:** assuming 50 ms cross-region RTT and two dependent remote rounds, estimate minimum network cost without caching, excluding CPU/queuing.
6. **Evaluate correctness:** if a new `USES` edge was written only in region A, may region B return "no connection" as a definitive answer? Propose a freshness contract.
7. **Design resilience:** one shard times out at hop 2. In a fraud-detection context, should the API fail, return partial results, or retry? Explain.
8. **Design a benchmark:** specify skewed data, query mix, 4/8 shards, 1/2 regions, and required metrics.
9. **Choose a model:** state your decision based on expected measurements and the triggers that would require re-benchmarking later.

### Self-check questions

- Why does a low cut ratio not guarantee low p99 latency?
- How do vertex partitioning and edge partitioning differ in spreading a supernode?
- Why can three sequential remote rounds cost more than ten parallel RPCs in a single round?
- When a graph contains large communities, what do ID hashing and community placement typically trade off?
- Under what scenario can a user-local adjacency replica return wrong results?
- Why does placing `LIMIT 20` at the end of a 2-hop query not bound intermediate edge expansions?
- How must repartitioning handle concurrent updates occurring while data is moving?
- When one shard becomes unreachable, why must "no path found" and "undetermined" be kept distinct?
- Why do 1-hop traversals and whole-graph PageRank require different execution strategies?
- How do regional data residency rules constrain replicating vertices/edges to another region?

## 25. Connecting graph design to distributed operations

Graph distribution balances **relationships**, **load**, **data locality**, and **correctness** simultaneously. Effective partitioning co-locates data commonly traversed together while preserving resource balance. Cross-shard edges trigger RPCs and merge steps; when those RPCs cross geographic regions, WAN latency, egress cost, and replica state grow critical. Supernodes, deep hops, and wide frontiers amplify all of these costs rapidly.

When designing, start from **business queries and depth bounds**, examine degree and community distributions, pick an appropriate placement strategy, and validate empirically via **remote hops, bytes, p95/p99 latency, hot shards, write latency, replication lag, and rebalance cost**. Good engineering is not just getting a fast query in a lab—it is knowing **why it is fast, when it will slow down, how to detect degradation, and how to preserve correctness when machines or regions become unavailable**.
