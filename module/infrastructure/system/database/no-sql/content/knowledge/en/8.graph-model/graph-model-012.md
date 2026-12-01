# Experimenting with User Relationships, Dependencies, and Connection Recommendations

## 1. Experiment objectives

The **graph database** NoSQL model fits problems where **relationships between entities** matter just as much as the attributes of individual entities. Rather than placing user IDs inside arrays or performing repeated joins, the graph model represents entities directly as **vertices/nodes** and connections as **edges/relationships**.

This lesson practices three common operation groups:

1. **Exploring user relationships:** who follows whom, and how one-hop vs. two-hop relationships differ.
2. **Connection recommendations:** suggesting unfollowed accounts from relationship paths and explaining recommendation scores.
3. **Dependency analysis:** which services depend directly or indirectly on another service, finding dependency paths, and detecting cycles.

The goal is not merely returning a list of vertices, but understanding **edge direction, traversal scope, avoiding duplicate results, measuring cost, and the limits of conclusions inferred from a graph**.

Examples use **Neo4j with Cypher** for easy reproducibility. Principles of vertices, edges, and traversal apply to many other graph databases, though query syntax, indexing, transactions, and execution limits differ.

## 2. Thinking in relationships: nodes, edges, properties, and paths

Suppose a learning platform has users, courses, and relationships among users. Questions to answer include:

- "Who is An following?"
- "Who are the friends of people An follows?"
- "Who is connected to by many people whom An follows?"
- "Is An already following the recommended account?"

A table or document holding a `followingIds` list can answer the first question. Once you need to step two or three hops and filter by each user's status, expressing connections directly as graph edges becomes much clearer.

### 2.1. Components of a directed graph

~~~text
(u1:User {name:"An"})  --[:FOLLOWS]-->  (u2:User {name:"Binh"})
       |                                       |
       +-------------[:FOLLOWS]------------> (u3:User {name:"Chi"})
~~~

In a property-graph database:

- **Node** describes an entity, such as `User` or `Service`.
- **Label** groups nodes by type, such as `:User` or `:Service`.
- **Relationship type** defines edge semantics, such as `:FOLLOWS` or `:DEPENDS_ON`.
- **Property** describes node/edge attributes, such as `userId`, `name`, `since`.
- **Path** is a sequence of connected nodes and relationships.
- **Traversal** is stepping along edges according to direction, edge type, and depth.

**Edge direction carries business meaning.** `(A)-[:FOLLOWS]->(B)` means A follows B; never assume B also follows A. Similarly, `(Web)-[:DEPENDS_ON]->(API)` means Web needs API; reverse impact when API fails must be found by stepping toward **dependent nodes**, i.e., traversing `DEPENDS_ON` in reverse.

### 2.2. Concepts to distinguish in query results

| Concept | Meaning | In this example |
|---|---|---|
| One-hop neighbor | Node connected directly by a matching edge | People An follows directly |
| Two-hop neighbor | Node reachable across two edges | People followed by people An follows |
| Path | A chain of relationships from source to target | An → Binh → Dung |
| Path length | Number of edges on the path | Two edges have length 2 |
| Shortest path | Path with the fewest edges within the examined relationship set, when unweighted | Minimum-hop dependency chain |
| In-degree / out-degree | Incoming / outgoing edge count in the defined direction | Follower count / following count |
| Cycle | Path stepping through edges back to its start | API → Catalog → Cache → API |

A graph lets you ask relationship questions, yet **does not automatically verify that a relationship is accurate or carries operational impact**. Input data quality and interpretation rules remain critical.

## 3. Preparing the environment and sample data

You can run the queries in this lesson using **Neo4j Browser** or an equivalent tool connected to a learning Neo4j database. Examples use Cypher syntax common in Neo4j 5.x; managed environments and other versions may differ in constraint permissions or tooling utilities.

**Use a dedicated test database** because this lesson creates nodes and relationships. If your environment forbids creating constraints, obtain appropriate permissions or use a pre-prepared lab database.

The scripts below use business keys `userId` and `serviceId`. They do not depend on DBMS-assigned internal IDs; internal IDs can change on rebuild, import, or data migration.

### 3.1. Two graphs used in this lesson

| Graph | Nodes | Relationships | Primary questions |
|---|---|---|---|
| User network | `:User` | `:FOLLOWS` | Direct follows, two-hop follows, and connection recommendations |
| Service dependencies | `:Service` | `:DEPENDS_ON` | Dependencies, blast-radius paths, and cycles |

Person and service names are illustrative only. Real personal data is unnecessary to practice traversal.

### 3.2. Creating uniqueness constraints for business keys

~~~cypher
CREATE CONSTRAINT user_id_unique IF NOT EXISTS
FOR (u:User)
REQUIRE u.userId IS UNIQUE;
~~~

~~~cypher
CREATE CONSTRAINT service_id_unique IF NOT EXISTS
FOR (s:Service)
REQUIRE s.serviceId IS UNIQUE;
~~~

Uniqueness constraints prevent creating multiple `User` nodes with the same `userId` or multiple `Service` nodes with the same `serviceId`. They also back key-based node lookup queries. Large graphs usually need indexes tailored to important filter predicates; not every property should be indexed.

## 4. Experiment A: building a user relationship network

### 4.1. Dataset

Use eight users:

| ID | Display name | Status |
|---|---|---|
| `u1` | An | ACTIVE |
| `u2` | Binh | ACTIVE |
| `u3` | Chi | ACTIVE |
| `u4` | Dung | ACTIVE |
| `u5` | Ha | ACTIVE |
| `u6` | Lan | ACTIVE |
| `u7` | Mai | ACTIVE |
| `u8` | Nam | ACTIVE |

Create the nodes:

~~~cypher
UNWIND [
  {id: 'u1', name: 'An'},
  {id: 'u2', name: 'Binh'},
  {id: 'u3', name: 'Chi'},
  {id: 'u4', name: 'Dung'},
  {id: 'u5', name: 'Ha'},
  {id: 'u6', name: 'Lan'},
  {id: 'u7', name: 'Mai'},
  {id: 'u8', name: 'Nam'}
] AS item
MERGE (u:User {userId: item.id})
SET u.name = item.name,
    u.status = 'ACTIVE';
~~~

`UNWIND` turns a list into rows; `MERGE` finds or creates a node matching the specified pattern; `SET` updates properties. Uniqueness constraints guarantee `userId` acts as a business identifier in this model.

### 4.2. Creating directed follow relationships

~~~cypher
UNWIND [
  {from: 'u1', to: 'u2'},
  {from: 'u1', to: 'u3'},
  {from: 'u2', to: 'u4'},
  {from: 'u2', to: 'u5'},
  {from: 'u3', to: 'u4'},
  {from: 'u3', to: 'u6'},
  {from: 'u5', to: 'u6'},
  {from: 'u4', to: 'u7'},
  {from: 'u6', to: 'u7'},
  {from: 'u8', to: 'u2'}
] AS rel
MATCH (from:User {userId: rel.from})
MATCH (target:User {userId: rel.to})
MERGE (from)-[:FOLLOWS]->(target);
~~~

The resulting graph has the logical structure:

~~~mermaid
flowchart LR
  A["u1: An"] -->|FOLLOWS| B["u2: Binh"]
  A -->|FOLLOWS| C["u3: Chi"]
  B -->|FOLLOWS| D["u4: Dung"]
  B -->|FOLLOWS| E["u5: Ha"]
  C -->|FOLLOWS| D
  C -->|FOLLOWS| F["u6: Lan"]
  E -->|FOLLOWS| F
  D -->|FOLLOWS| G["u7: Mai"]
  F -->|FOLLOWS| G
  H["u8: Nam"] -->|FOLLOWS| B
~~~

**Observations:** An follows Binh and Chi; both Binh and Chi follow Dung; only Binh follows Ha; only Chi follows Lan. Hence Dung has two two-hop paths from An, while Ha and Lan each have one path.

`MERGE (from)-[:FOLLOWS]->(target)` ensures re-running the script does not duplicate edges of the same type and direction between matched nodes. This does not replace all business constraints: if a system allows multiple relationship instances with timestamps or statuses, design explicit keys and semantics per edge.

## 5. Direct queries, two-hop queries, and edge direction

### 5.1. Who does An follow directly?

~~~cypher
MATCH (an:User {userId: 'u1'})-[:FOLLOWS]->(person:User)
RETURN person.userId AS userId,
       person.name AS name
ORDER BY userId;
~~~

Expected result:

| userId | name |
|---|---|
| u2 | Binh |
| u3 | Chi |

In `(an)-[:FOLLOWS]->(person)`, the arrow points from An to the people An follows. Reversing direction:

~~~cypher
MATCH (person:User)-[:FOLLOWS]->(an:User {userId: 'u1'})
RETURN person.userId AS userId;
~~~

On the current dataset, the reversed query returns **zero rows** because nobody is defined as following An.

**Zero results does not mean the query is broken**: in a directed graph, querying in opposite directions answers two different questions.

### 5.2. People at exactly two hops from An

~~~cypher
MATCH (an:User {userId: 'u1'})
      -[:FOLLOWS]->(bridge:User)
      -[:FOLLOWS]->(candidate:User)
RETURN bridge.userId AS via,
       candidate.userId AS candidateId,
       candidate.name AS candidateName
ORDER BY candidateId, via;
~~~

Output:

| via | candidateId | candidateName |
|---|---|---|
| u2 | u4 | Dung |
| u3 | u4 | Dung |
| u2 | u5 | Ha |
| u3 | u6 | Lan |

Dung appears **twice** because there are two valid paths: An → Binh → Dung and An → Chi → Dung. That is an important traversal property: one target node can appear through multiple distinct paths.

If you only need a list of target nodes:

~~~cypher
MATCH (:User {userId: 'u1'})-[:FOLLOWS]->(:User)
      -[:FOLLOWS]->(candidate:User)
RETURN DISTINCT candidate.userId AS candidateId,
                candidate.name AS name
ORDER BY candidateId;
~~~

`DISTINCT` removes duplicate target rows in output. However, **do not apply `DISTINCT` too early** when the problem requires counting paths or intermediaries: doing so discards scoring information.

### 5.3. Using parameters when querying from applications

In application code, pass `userId` as a **parameter** instead of concatenating user input directly into Cypher strings:

~~~cypher
MATCH (me:User {userId: $viewerId})-[:FOLLOWS]->(target:User)
RETURN target.userId AS userId, target.name AS name
ORDER BY userId;
~~~

For example, pass parameter `viewerId = 'u1'` via the driver or query interface. Parameterization separates input data from query syntax, improves query reuse, and prevents risks from string concatenation with untrusted inputs.

## 6. Experiment B: connection recommendations via intermediaries

Now ask:

> "Who is An not yet following, yet is followed by many people whom An currently follows?"

This is a recommendation rule based on **directed two-hop paths**, often called *follow-of-follow recommendation*. In undirected friend networks, this resembles "friends of friends"; with directed follow edges, preserve exact arrow semantics.

### 6.1. Recommendation rules

A `candidate` node qualifies if:

1. Path `An -[:FOLLOWS]-> bridge -[:FOLLOWS]-> candidate` exists.
2. `candidate` is **not An**.
3. An **does not already directly follow** `candidate`.
4. Target account is in `ACTIVE` status.
5. A candidate with more distinct `bridge` users scores higher.

Illustrative score:

\[
\operatorname{score}(u,c)
= \left|\{b \mid u \rightarrow b \land b \rightarrow c\}\right|.
\]

The score is the **number of distinct intermediaries**, not a probability that two people will connect. A score of 2 means two intermediaries, not "2% connection probability" or "twice as likely" in a statistical sense.

### 6.2. Cypher query

~~~cypher
MATCH (me:User {userId: 'u1'})
      -[:FOLLOWS]->(bridge:User)
      -[:FOLLOWS]->(candidate:User)
WHERE candidate <> me
  AND candidate.status = 'ACTIVE'
  AND NOT EXISTS {
    MATCH (me)-[:FOLLOWS]->(candidate)
  }
WITH candidate,
     collect(DISTINCT bridge.userId) AS viaUsers
RETURN candidate.userId AS candidateId,
       candidate.name AS name,
       size(viaUsers) AS score,
       viaUsers
ORDER BY score DESC, candidateId ASC
LIMIT 10;
~~~

Expected result:

| candidateId | name | score | Intermediaries |
|---|---|---:|---|
| u4 | Dung | 2 | u2 and u3 |
| u5 | Ha | 1 | u2 |
| u6 | Lan | 1 | u3 |

Element order inside `viaUsers` is not guaranteed without explicit sorting. The table shows the intermediary set without requiring a specific array order.

**Line-by-line explanation:**

- `MATCH` finds two-edge paths from An through a followed user to a candidate.
- `candidate <> me` excludes An if cycles appear later.
- `candidate.status = 'ACTIVE'` excludes inactive accounts.
- `NOT EXISTS { MATCH (me)-[:FOLLOWS]->(candidate) }` excludes users An already follows directly.
- `collect(DISTINCT bridge.userId)` retains each intermediary once.
- `size(viaUsers)` scores by number of distinct intermediaries.
- `ORDER BY score DESC, candidateId ASC` prioritizes higher scores and breaks ties deterministically by ID.
- `LIMIT 10` caps returned rows; **it does not necessarily bound earlier traversal and grouping costs**.

On this dataset, Dung ranks first with two distinct paths; Ha and Lan tie on score and are ordered by `candidateId`.

### 6.3. What happens once a recommended user is followed?

Try adding an edge:

~~~cypher
MATCH (an:User {userId: 'u1'})
MATCH (dung:User {userId: 'u4'})
MERGE (an)-[:FOLLOWS]->(dung);
~~~

Re-run the recommendation query. Dung **no longer qualifies** because An now follows him directly. Ha and Lan remain valid recommendations.

To restore the environment to its original dataset after testing:

~~~cypher
MATCH (an:User {userId: 'u1'})
      -[r:FOLLOWS]->
      (dung:User {userId: 'u4'})
DELETE r;
~~~

This deletes only the **specific edge just added**, leaving nodes and other edges intact. On any shared database, run intentional modifications only inside a test environment and ensure sample data stays scoped to the lab.

## 7. Same data, two different recommendation definitions

Graph databases help query many relationship structures, yet **recommendation logic is a business choice**, not an automatic property of graphs.

### 7.1. Method A: people followed by people I follow

This is `An → Binh → Dung`. The previous query returned Dung, Ha, and Lan.

### 7.2. Method B: people who follow the same accounts I follow

Another approach finds accounts that **also follow the same accounts** as An:

~~~cypher
MATCH (me:User {userId: 'u1'})
      -[:FOLLOWS]->(shared:User)
      <-[:FOLLOWS]-(candidate:User)
WHERE candidate <> me
  AND candidate.status = 'ACTIVE'
  AND NOT EXISTS {
    MATCH (me)-[:FOLLOWS]->(candidate)
  }
WITH candidate,
     collect(DISTINCT shared.userId) AS sharedFollowees
RETURN candidate.userId AS candidateId,
       candidate.name AS name,
       size(sharedFollowees) AS score,
       sharedFollowees
ORDER BY score DESC, candidateId ASC;
~~~

On the sample data, the result is **Nam (`u8`)**, who shares one followed account with An: Binh (`u2`).

The two recommendation approaches return different results:

| Recommendation method | Relationship pattern sought | Example returned for An |
|---|---|---|
| Follow-of-follow | An follows B; B follows C | Dung, Ha, Lan |
| Shared followees | An and C both follow B | Nam |

Method A relies on **chained continuation**; Method B relies on **overlap in followed-account sets**. Never lump both under "mutual friends" and assume they mean the same thing.

### 7.3. From intermediary counts to normalized scores

Raw intermediary counts can bias toward accounts that follow huge numbers of users. On large graphs, consider:

- **Jaccard similarity** over appropriate relationship sets: intersection size divided by union size; bounded in [0, 1] when both sets are well-defined.
- **Adamic–Adar:** weights rarer shared neighbors more heavily; commonly used in link prediction.
- **Temporal weighting:** decays older or less relevant connections per business rules.
- **Composite scoring:** combines relationship signals, interests, context, and exclusion rules.

Clearly define **which edge direction** forms the sets for Jaccard; directed graphs can use outgoing sets, incoming sets, or both, producing different answers. A "reasonable" score must be evaluated against product objectives, not merely by eyeballing results on a few sample users.

### 7.4. Privacy constraints and recommendation validity

When moving from sample data to real users, you usually must exclude:

- Accounts blocked by or blocking the viewer.
- Private or non-discoverable accounts.
- Disabled, restricted, or unauthorized accounts.
- Expired relationships or data pending deletion.

Suppose the system has `BLOCKS` edges; you can add logic conditions:

~~~cypher
AND NOT EXISTS {
  MATCH (me)-[:BLOCKS]->(candidate)
}
AND NOT EXISTS {
  MATCH (candidate)-[:BLOCKS]->(me)
}
~~~

This is an **illustrative condition fragment** to insert into the `WHERE` clause of a full query, not a standalone Cypher statement. Our sample script did not create `BLOCKS` edges, so these conditions do not alter the sample output. Real applications must also enforce authorization in APIs and data-access layers, not merely filter post-recommendation.

## 8. Experiment C: modeling dependencies between services

Graphs are not only for user networks. In software architectures, services routinely depend on other services; "if the DB fails, which components can be impacted?" is a **reverse-direction** graph traversal.

### 8.1. Edge-direction convention

We define:

~~~text
(A)-[:DEPENDS_ON]->(B)
means A requires B to perform one or more functions.
~~~

For example: `Web → API`, `API → Auth`, `Auth → DB`.

To find all **dependencies of Web**, follow the arrow direction. To find **components potentially impacted if DB fails**, traverse against the arrow direction starting from DB.

### 8.2. Creating service nodes

~~~cypher
UNWIND [
  {id: 'svc-web', name: 'Web'},
  {id: 'svc-api', name: 'API'},
  {id: 'svc-auth', name: 'Auth'},
  {id: 'svc-catalog', name: 'Catalog'},
  {id: 'svc-order', name: 'Orders'},
  {id: 'svc-db', name: 'DB'},
  {id: 'svc-cache', name: 'Cache'},
  {id: 'svc-notify', name: 'Notifications'},
  {id: 'svc-metrics', name: 'Metrics'}
] AS item
MERGE (s:Service {serviceId: item.id})
SET s.name = item.name;
~~~

### 8.3. Creating dependency relationships

~~~cypher
UNWIND [
  {from: 'svc-web', to: 'svc-api'},
  {from: 'svc-api', to: 'svc-auth'},
  {from: 'svc-api', to: 'svc-catalog'},
  {from: 'svc-api', to: 'svc-order'},
  {from: 'svc-auth', to: 'svc-db'},
  {from: 'svc-catalog', to: 'svc-db'},
  {from: 'svc-catalog', to: 'svc-cache'},
  {from: 'svc-order', to: 'svc-db'},
  {from: 'svc-order', to: 'svc-notify'},
  {from: 'svc-notify', to: 'svc-cache'}
] AS dep
MATCH (a:Service {serviceId: dep.from})
MATCH (b:Service {serviceId: dep.to})
MERGE (a)-[:DEPENDS_ON]->(b);
~~~

Logical graph:

~~~mermaid
flowchart TD
  Web["Web"] --> API["API"]
  API --> Auth["Auth"]
  API --> Catalog["Catalog"]
  API --> Orders["Orders"]
  Auth --> DB["DB"]
  Catalog --> DB
  Catalog --> Cache["Cache"]
  Orders --> DB
  Orders --> Notify["Notifications"]
  Notify --> Cache
  Metrics["Metrics: independent"]
~~~

Each arrow is a `DEPENDS_ON` edge pointing from consumer service to required service. The isolated `Metrics` node illustrates a service **outside the impact set under this model**.

## 9. Querying direct and indirect dependencies

### 9.1. Which services does API depend on directly?

~~~cypher
MATCH (:Service {serviceId: 'svc-api'})
      -[:DEPENDS_ON]->(dep:Service)
RETURN dep.serviceId AS serviceId,
       dep.name AS name
ORDER BY serviceId;
~~~

Direct output:

| serviceId | name |
|---|---|
| svc-auth | Auth |
| svc-catalog | Catalog |
| svc-order | Orders |

A **direct dependency** has exactly one edge from source to target.

### 9.2. Which services does Web depend on within at most five hops?

~~~cypher
MATCH p = (root:Service {serviceId: 'svc-web'})
          -[:DEPENDS_ON*1..5]->(dep:Service)
WITH dep, min(length(p)) AS minHops
RETURN dep.serviceId AS serviceId,
       dep.name AS name,
       minHops
ORDER BY minHops ASC, serviceId ASC;
~~~

`*1..5` means traversing **one to five edges**. `length(p)` is the path's edge count, and `min(length(p))` picks the minimum hop distance across matching paths.

Expected output:

| serviceId | minHops | One explanatory path |
|---|---:|---|
| svc-api | 1 | Web → API |
| svc-auth | 2 | Web → API → Auth |
| svc-catalog | 2 | Web → API → Catalog |
| svc-order | 2 | Web → API → Orders |
| svc-cache | 3 | Web → API → Catalog → Cache |
| svc-db | 3 | Web → API → Auth → DB |
| svc-notify | 3 | Web → API → Orders → Notifications |

There are multiple paths to DB and Cache; the table shows one example per result. `svc-metrics` does not appear because no `DEPENDS_ON` path connects Web to it.

**Depth limits must be chosen deliberately.** On large graphs, unbounded traversals can generate huge numbers of paths. Bounding hops limits depth, without guaranteeing few paths if intermediate nodes have high degree.

### 9.3. Finding one shortest dependency path

~~~cypher
MATCH (root:Service {serviceId: 'svc-web'})
MATCH (target:Service {serviceId: 'svc-db'})
MATCH p = shortestPath(
  (root)-[:DEPENDS_ON*..5]->(target)
)
RETURN [n IN nodes(p) | n.serviceId] AS path,
       length(p) AS hops;
~~~

One possible output:

~~~text
[svc-web, svc-api, svc-auth, svc-db] | 3
~~~

Other three-edge shortest paths also exist, such as via `svc-catalog` or `svc-order`. `shortestPath` here selects **one** minimum-edge path; do not assume a deterministic tie-breaker when multiple paths share equal length. To list all shortest paths, use the query construct supported by your DBMS version and requirements.

## 10. Impact analysis when a service fails

Suppose `svc-db` goes down. Which services have a direct or indirect dependency path to DB?

Start from the DB node and **traverse `DEPENDS_ON` in reverse**:

~~~cypher
MATCH p = (failed:Service {serviceId: 'svc-db'})
          <-[:DEPENDS_ON*1..5]-(affected:Service)
WITH affected, min(length(p)) AS dependencyHops
RETURN affected.serviceId AS serviceId,
       affected.name AS name,
       dependencyHops
ORDER BY dependencyHops ASC, serviceId ASC;
~~~

Expected output:

| serviceId | dependencyHops | Reason |
|---|---:|---|
| svc-auth | 1 | Auth needs DB |
| svc-catalog | 1 | Catalog needs DB |
| svc-order | 1 | Orders needs DB |
| svc-api | 2 | API needs Auth/Catalog/Orders |
| svc-web | 3 | Web needs API |

Thus DB has **three direct dependents** and **two indirect dependents** in the sample graph.

This lets an operations tool answer: "When DB fails, which components should we inspect first?"

### 10.1. "A dependency path exists" does not prove "guaranteed outage"

The result above is the **potential blast radius**. A service may have fallbacks, caches, read-only modes, or features independent of the DB on some requests. Conversely, a missing edge in the graph can hide a component that actually goes down.

In production, enrich edges with metadata such as:

- `criticality`: hard vs. optional dependency.
- `feature`: which capability requires this dependency.
- `environment`: dev, staging, or production.
- `updatedAt`: when the link was last verified.
- `owner` or discovery source: owning team or service-discovery tool.

Alongside the graph, real observability must consult **traces, logs, metrics, and health checks** to determine true impact.

### 10.2. Difference between upstream and downstream

Under the convention `A DEPENDS_ON B`:

- **Downstream dependencies of A** (what A needs) follow `A → B`.
- **Upstream consumers of B** (who depends on B) follow the reverse `B ← A`.

Teams sometimes use "upstream/downstream" with opposite conventions. In documentation and queries, always state the **explicit edge direction** to prevent misinterpretation.

## 11. Detecting dependency cycles

A system with dependencies:

~~~text
API → Catalog → Cache → API
~~~

contains a **cycle**, meaning API indirectly depends back on itself. Such cycles can complicate startup ordering, incident response, architectural layering, and dependency reasoning. Not every cycle breaks a system; distinguish whether edges represent **startup dependencies**, **runtime request calls**, or another interaction.

### 11.1. Finding cycles in existing data

On the original dataset without any cycle-inducing edge:

~~~cypher
MATCH p = (s:Service)-[:DEPENDS_ON*1..6]->(s)
RETURN [n IN nodes(p) | n.serviceId] AS cycle
LIMIT 10;
~~~

Because the initial dataset is acyclic, it returns zero rows.

**Explanation:** the pattern starts and ends at the same node `s`, traversing one to six `DEPENDS_ON` edges. If a cycle longer than six edges exists, this bounded query will miss it. Large graphs require cycle-detection methods suited to their scale and requirements.

### 11.2. Intentionally creating a test cycle

~~~cypher
MATCH (cache:Service {serviceId: 'svc-cache'})
MATCH (api:Service {serviceId: 'svc-api'})
MERGE (cache)-[:DEPENDS_ON]->(api);
~~~

Re-run the cycle-detection query. One cycle found is:

~~~text
[svc-api, svc-catalog, svc-cache, svc-api]
~~~

Another cycle involves API → Orders → Notifications → Cache → API. When a query returns rotated variants of the same cycle starting from different nodes, canonicalize results before counting unique cycles.

### 11.3. Restoring the graph to its initial state

~~~cypher
MATCH (cache:Service {serviceId: 'svc-cache'})
      -[r:DEPENDS_ON]->
      (api:Service {serviceId: 'svc-api'})
DELETE r;
~~~

This deletes only the experimental edge. Original nodes and dependencies remain intact.

## 12. What problems are these basic graph queries solving?

| Need | Query pattern | Application |
|---|---|---|
| Find direct neighbors | One edge from start node | Following list; direct dependencies |
| Find connections via intermediaries | Two-edge path | Follow-of-follow; shared connections |
| Exclude known nodes | `NOT EXISTS` on direct edge | Suppress already-connected suggestions |
| Score by intermediary count | `count(DISTINCT ...)` or intermediary set | Explainable recommendation ranking |
| Find paths to target | Variable-length path | Dependency chain analysis |
| Shortest path | Shortest path | Minimum-hop connection |
| Reverse traversal | Arrow from consumer toward failing node | Incident blast radius |
| Cycle detection | Path returning to start node | Dependency cycles |
| Bound output | `ORDER BY`, `LIMIT`, pagination | Prevent oversized API payloads |

Select every pattern based on **edge semantics and edge direction**. Without specifying those clearly, a query can execute cleanly while returning the wrong business answer.

## 13. Measuring performance and understanding traversal limits

### 13.1. Hop count and path count are not the same

Suppose each user follows 100 accounts on average. A two-hop traversal can inspect up to roughly 10,000 path combinations in the naive case before deduplication and filters. Three hops can grow vastly larger.

That is **branching explosion**. Even a three-hop query can become very heavy if it passes through high-degree nodes.

Cost factors include:

- In-degree and out-degree of traversed nodes.
- Traversal hop count.
- Edge direction and type choices.
- Indexes locating starting nodes.
- Whether filters apply early or late.
- Number of duplicate paths reaching the same node.
- Aggregation, sorting, and pagination overhead.
- Data partitioning if the graph database runs across multiple machines.

### 13.2. EXPLAIN and PROFILE

In Neo4j, use `EXPLAIN` to view the planned execution strategy, or `PROFILE` to execute the query and inspect runtime metrics. Examples:

~~~cypher
EXPLAIN
MATCH (me:User {userId: 'u1'})
      -[:FOLLOWS]->(bridge:User)
      -[:FOLLOWS]->(candidate:User)
WHERE candidate <> me
RETURN candidate.userId;
~~~

~~~cypher
PROFILE
MATCH (me:User {userId: 'u1'})
      -[:FOLLOWS]->(bridge:User)
      -[:FOLLOWS]->(candidate:User)
WHERE candidate <> me
RETURN DISTINCT candidate.userId;
~~~

When inspecting a plan, check:

- Does the query locate the starting node via index/constraint or perform a broad scan?
- Which operators expand relationships repeatedly?
- Do intermediate row counts spike relative to final output?
- Are there expensive aggregations, sorts, or deduplications?
- How do latency and memory scale as data grows?

`PROFILE` executes the real query. Here we use read queries, which are convenient to observe; when profiling write queries, remember mutations actually execute. **Never treat timings on an eight-user toy dataset as a benchmark for millions of users.**

### 13.3. Designing meaningful load tests

A follow-up experiment can generate synthetic datasets at multiple scales:

| Dataset scale | Questions to measure |
|---|---|
| 100 users, a few hundred edges | Do traversal outputs match ground truth on an inspectable graph? |
| 10,000 users, hundreds of thousands of edges | How do scores, intermediate rows, p95, and index usage change? |
| 1 million users, skewed degree distribution | Do nodes with hundreds of thousands of followers cause traversal blow-up? |
| Multi-tier service graph | Are bounded dependency and blast-radius queries stable? |

These scales are **test scenarios**, not claims that any Neo4j version or graph engine hits specific latencies on fixed hardware. Use data with **realistic degree skew**, because uniform-degree synthetic graphs hide hot spots on popular accounts or core services.

## 14. Graph databases vs. document or relational databases

Connection recommendations can be built across multiple models, with different design and query trade-offs.

### 14.1. Document storing reference lists

~~~json
{
  "_id": "u1",
  "name": "An",
  "followingIds": ["u2", "u3"]
}
~~~

Reading who An directly follows is straightforward. Yet two-hop recommendations require fetching documents for `u2` and `u3`, merging following lists, excluding already-followed users, and counting intermediaries. At small scale this works fine; as hop counts and fan-out grow, applications must coordinate multiple query rounds or heavy DBMS aggregations.

### 14.2. Relational model

You can use a `users` table and an edge table `follows(from_user_id, to_user_id)`. Two-hop queries use self-joins, and multi-hop paths use recursive CTEs where supported by the DBMS.

### 14.3. Property graph

A property graph models relationships as first-class queryable elements, letting you write patterns like:

~~~cypher
(me)-[:FOLLOWS]->(bridge)-[:FOLLOWS]->(candidate)
~~~

or:

~~~cypher
(failed)<-[:DEPENDS_ON*1..5]-(affected)
~~~

Concise path expression helps when relationships vary across multiple hops. Still, **graph databases are not automatically faster than every document/relational DBMS**. Single-record ID lookups, tabular aggregations, or huge analytical scans can favor other models. Base your choice on queries, indexes, data volume, transactions, and operational cost.

| Operation class | Document | Relational | Graph |
|---|---|---|---|
| Fetch one entity by ID | Very natural | Very natural | Very natural |
| Property filtering & simple aggregation | Depends on engine/index | Strong with SQL/indexes | Possible, engine-dependent |
| 1- or 2-hop connections | Via references/aggregation | Via JOINs | Natural with relationships |
| Variable-length multi-hop traversal | Can get complex | Recursive queries | Direct query model |
| Counting/explaining connection paths | Needs careful design | Appropriate CTEs/JOINs | Clear path patterns |
| High-volume multi-entity transactions | Engine-dependent | Widely battle-tested SQL transactions | Engine- and config-dependent |

## 15. Advanced experiment: evaluating recommendation quality

A syntactically valid query is only the starting point. A real recommendation system needs **measurable objectives**.

### 15.1. Relevant metrics

- **Precision@K:** among the top K recommendations, how many are relevant per ground-truth labels or observed behavior.
- **Recall@K:** among all relevant connections that could be suggested, how many appear in the top K.
- **CTR (click-through rate):** fraction of impressions clicked under defined display rules.
- **Acceptance/follow rate:** fraction of recommendations resulting in an actual follow/connection.
- **Coverage:** how many users have sufficient data to receive suggestions; is it skewed toward hyper-active users?
- **Diversity:** are recommendations overly concentrated in one tight cluster?
- **Latency p95/p99:** time to build recommendation lists under realistic load.

Engagement signals like CTR do not automatically reflect long-term quality. Account for privacy, content filtering, user safety, and opt-out preferences.

### 15.2. Separating recommendation generation from evaluation labels

When using future connections as evaluation labels, avoid **temporal leakage**: use only edges that existed prior to the recommendation cutoff timestamp. Otherwise, the algorithm peeks at the future connections it is supposed to predict.

An offline evaluation experiment can:

1. Pick a cutoff timestamp `T0`.
2. Build the graph strictly from edges valid up to `T0`.
3. Generate user recommendations from the `T0` graph.
4. Compare against new connections formed during `T0 → T1`.
5. Compute metrics segmented by user cohort, node degree, account age, or activity level.

This is an offline evaluation design, not causal proof that the model increases user engagement. Measuring true product impact requires controlled experiments such as A/B tests with clear metrics and safety guardrails.

## 16. Common mistakes when experimenting with graphs

| Mistake | Consequence | How to avoid |
|---|---|---|
| Reversing `FOLLOWS` edge direction | Returns followers instead of followed accounts | Define direction and write explicit arrowheads |
| Counting raw path rows directly | One candidate gets counted multiple times across duplicate paths | Apply `DISTINCT` on the exact counting unit |
| Applying `DISTINCT` too early | Loses intermediary counts needed for scoring | Group and count before deduplicating output |
| Failing to exclude existing edges | Recommends accounts already followed | Check direct edges with `NOT EXISTS` |
| Failing to exclude the viewer | Self-recommendation when cycles exist | Condition `candidate <> me` |
| Reusing one edge type for multiple semantics | Cannot separate follows, blocks, or dependencies | Use distinct, explicit relationship types |
| Unbounded traversal on large graphs | Path and resource explosion | Bound depth, filter early, monitor cardinality |
| Treating `LIMIT 10` as inspecting only 10 nodes | May still process huge intermediate sets | Inspect execution plans and apply early bounding |
| Reversing dependency direction | Wrong blast-radius conclusions | Traverse backward from the failed node along `DEPENDS_ON` |
| Relying on stale graphs | Recommendations and incident analyses reflect outdated state | Sync sources, track `updatedAt`/origin, monitor freshness |
| Assuming a dependency path guarantees outage | False-alarm over-alerting | Combine criticality, fallbacks, and telemetry |
| Lacking stable business identifiers | Re-imports create duplicate nodes or broken links | Use `userId`, `serviceId`, and uniqueness constraints |

## 17. Self-practice exercises on the dataset above

### Exercise 1: Count directly followed users

Write a query returning each `userId` and the number of accounts they currently follow. Users following nobody must still appear with count 0.

Hint: use `OPTIONAL MATCH` to retain nodes with zero outgoing edges.

~~~cypher
MATCH (u:User)
OPTIONAL MATCH (u)-[:FOLLOWS]->(target:User)
RETURN u.userId AS userId,
       u.name AS name,
       count(DISTINCT target) AS followingCount
ORDER BY userId;
~~~

In the sample data, `u1` follows 2 users; `u7` follows 0 users. This illustrates **out-degree on the FOLLOWS edge type**.

### Exercise 2: Find users reachable from An within at most three steps

~~~cypher
MATCH p = (:User {userId: 'u1'})
          -[:FOLLOWS*1..3]->(target:User)
RETURN target.userId AS userId,
       min(length(p)) AS minHops
ORDER BY minHops, userId;
~~~

Distinguish users at **exactly three hops** from users whose **shortest path is three hops**. A node can be reached by multiple paths; adding a direct edge can shorten its minimum hop distance.

### Exercise 3: Recommend by two criteria

Build two recommendation tables for An:

- Table A: people followed by people An follows, scored by intermediary count.
- Table B: people following the same accounts An follows, scored by shared followee count.

Compare both lists and explain why **Dung** appears in A while **Nam** appears in B.

### Exercise 4: Dependencies of Catalog

Find services that Catalog depends on directly and indirectly. The sample graph shows Catalog needs `svc-db` and `svc-cache` directly, so a one-hop bound already captures all of them.

### Exercise 5: Blast radius when Cache fails

Traverse `DEPENDS_ON` in reverse from `svc-cache`. In the sample graph, services with a dependency path to Cache are **Catalog, Notifications, Orders, API, and Web**. Use `DISTINCT` or grouping so each service appears once even when multiple paths reach it.

### Exercise 6: Detecting circular dependencies

Add `Cache → API` in your test database, run the cycle query, and explain why a cycle appears. Then delete the exact edge you added. Discuss: is this cycle merely an architectural warning, or does it prevent the system from booting? What extra metadata is needed to decide?

## 18. Conclusion

Experiments with user relationships, service dependencies, and connection recommendations highlight the strength of the **graph model in expressing and exploiting relationships**:

- **One-hop relationships** answer who connects directly to whom.
- **Two-hop paths and intermediary counts** provide simple, explainable recommendations.
- **Different relationship definitions** yield different recommendation outputs even on identical data.
- **Dependency-directed traversal** identifies related services, shortest paths, and potential incident blast radius.
- **Cycle detection** supports architectural analysis and dependency model validation.

When moving to production systems, also safeguard **edge identity and correctness, privacy, data freshness, traversal depth bounds, anomalous node degrees, score stability, and operational cost**. A graph database expresses and queries connections clearly; real-world value comes from **choosing the right relationship semantics, asking the right questions, and validating results under representative workloads**.
